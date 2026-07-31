/**
 * web-chat bridge: long-poll queue + apply to img2img.
 * Honors WebUI sleep daemon on :7860 (/daemon/status|wake|wait).
 * If /daemon/status returns 404 (no daemon), watchers start immediately.
 */

function webChatBridgeRoot() {
    if (typeof gradioApp === "function") {
        return gradioApp();
    }
    return document;
}

function webChatBridgeLog(msg) {
    console.log("[web-chat-bridge] " + msg);
}

function webChatBridgeWarn(msg) {
    console.warn("[web-chat-bridge] " + msg);
}

function webChatBridgeFindWrap(elemId) {
    const root = webChatBridgeRoot();
    if (!root) return null;
    return root.querySelector("#" + elemId) || root.getElementById(elemId);
}

function webChatBridgeFindInput(elemId) {
    const wrap = webChatBridgeFindWrap(elemId);
    if (!wrap) return null;
    return (
        wrap.querySelector("textarea") ||
        wrap.querySelector('input[type="text"]') ||
        wrap.querySelector("input") ||
        wrap
    );
}

function webChatBridgeSyncInput(input) {
    if (!input) return;
    input.dispatchEvent(new Event("input", { bubbles: true }));
    input.dispatchEvent(new Event("change", { bubbles: true }));
    if (typeof updateInput === "function") {
        updateInput(input);
    } else if (typeof triggerChange === "function") {
        triggerChange(input);
    }
}

function webChatBridgeClick(elemId) {
    const wrap = webChatBridgeFindWrap(elemId);
    if (!wrap) return false;
    const btn =
        wrap.tagName === "BUTTON"
            ? wrap
            : wrap.querySelector("button:not([disabled])") || wrap.querySelector("button");
    if (!btn) return false;
    btn.click();
    return true;
}

function webChatBridgeEnsureImg2imgTab() {
    if (typeof switch_to_img2img === "function") {
        try {
            switch_to_img2img();
            return true;
        } catch (_err) {
            /* fall through */
        }
    }
    const root = webChatBridgeRoot();
    const selectors = [
        "#tab_img2img button",
        "#tab_img2img",
        "#img2img_tab",
        'button[aria-label="img2img"]',
    ];
    for (let i = 0; i < selectors.length; i += 1) {
        const el = root.querySelector(selectors[i]);
        if (el) {
            el.click();
            return true;
        }
    }
    return false;
}

function webChatBridgeBridgeHasImage() {
    const wrap = webChatBridgeFindWrap("web_chat_bridge_image");
    if (!wrap) return false;
    const img = wrap.querySelector("img");
    if (!img || !img.src) return false;
    if (img.src.includes("data:image/gif") && img.naturalWidth <= 1) return false;
    return img.naturalWidth > 0 || img.offsetWidth > 0;
}

function webChatBridgeClickSendToImg2img() {
    if (!webChatBridgeBridgeHasImage()) {
        webChatBridgeWarn("send to img2img blocked: bridge image empty");
        return [];
    }
    webChatBridgeClick("web_chat_bridge_send_i2i");
    return [];
}

/** Paste into img2img only when Python set paste_ok=1 and image is present. */
function webChatBridgeAfterApply(pasteOk) {
    const ok = String(pasteOk || "0") === "1";
    if (!ok) {
        return [];
    }
    setTimeout(function () {
        if (webChatBridgeBridgeHasImage()) {
            webChatBridgeLog("paste to img2img");
            webChatBridgeClickSendToImg2img();
        } else {
            webChatBridgeWarn("paste skipped: bridge image not ready");
        }
    }, 350);
    return [];
}

var webChatBridgeApplying = false;
var webChatBridgeWaitAbort = null;
var webChatBridgeApiUnavailable = false;
var webChatBridgeBackoffMs = 2000;
var webChatBridgePendingInterval = null;
var webChatBridgeWatchersStarted = false;
var webChatBridgePauseUntil = 0;
var webChatBridgeEnsuring = false;
var webChatBridgeEnsurePromise = null;
var webChatBridgeEnsureRetryTimer = null;

var WEB_CHAT_BRIDGE_BACKOFF_STEPS = [2000, 5000, 15000, 30000];
var WEB_CHAT_BRIDGE_DEFAULT_RETRY_MS = 15000;
var WEB_CHAT_BRIDGE_PENDING_INTERVAL_MS = 2500;

function webChatBridgeShouldWatch() {
    return (
        !document.hidden &&
        !webChatBridgeApiUnavailable &&
        !webChatBridgeEnsuring
    );
}

function webChatBridgePauseFor(ms) {
    const until = Date.now() + Math.max(0, ms || 0);
    if (until > webChatBridgePauseUntil) {
        webChatBridgePauseUntil = until;
    }
}

function webChatBridgeIsPaused() {
    return Date.now() < webChatBridgePauseUntil;
}

function webChatBridgePauseRemainingMs() {
    return Math.max(0, webChatBridgePauseUntil - Date.now());
}

function webChatBridgeSleep(ms) {
    return new Promise(function (resolve) {
        setTimeout(resolve, Math.max(0, ms || 0));
    });
}

function webChatBridgeRetryAfterMs(payload, res) {
    if (payload && typeof payload.retry_after_ms === "number" && payload.retry_after_ms > 0) {
        return payload.retry_after_ms;
    }
    if (res) {
        const header = res.headers && res.headers.get("Retry-After");
        if (header) {
            const sec = parseFloat(header);
            if (!Number.isNaN(sec) && sec > 0) {
                return Math.ceil(sec * 1000);
            }
        }
    }
    return WEB_CHAT_BRIDGE_DEFAULT_RETRY_MS;
}

function webChatBridgeIsSleepingPayload(payload) {
    if (!payload || typeof payload !== "object") return false;
    if (payload.status === "sleeping") return true;
    return payload.phase === "sleep" || payload.phase === "waking";
}

function webChatBridgeMarkUnavailable(reason) {
    if (webChatBridgeApiUnavailable) return;
    webChatBridgeApiUnavailable = true;
    webChatBridgeWarn(
        "API unavailable (" +
            reason +
            "). Stopping watchers until page reload. " +
            "If /sdapi also 404: check SD console for Gradio localhost/proxy errors."
    );
    webChatBridgeStopWatchersTemporarily();
    if (webChatBridgeEnsureRetryTimer) {
        clearTimeout(webChatBridgeEnsureRetryTimer);
        webChatBridgeEnsureRetryTimer = null;
    }
}

function webChatBridgeStopWatchersTemporarily() {
    if (webChatBridgeWaitAbort) {
        try {
            webChatBridgeWaitAbort.abort();
        } catch (_err) {
            /* ignore */
        }
        webChatBridgeWaitAbort = null;
    }
    if (webChatBridgePendingInterval) {
        clearInterval(webChatBridgePendingInterval);
        webChatBridgePendingInterval = null;
    }
    webChatBridgeWatchersStarted = false;
}

function webChatBridgeResetBackoff() {
    webChatBridgeBackoffMs = WEB_CHAT_BRIDGE_BACKOFF_STEPS[0];
}

function webChatBridgeNextBackoff() {
    const cur = webChatBridgeBackoffMs;
    let next = WEB_CHAT_BRIDGE_BACKOFF_STEPS[WEB_CHAT_BRIDGE_BACKOFF_STEPS.length - 1];
    for (let i = 0; i < WEB_CHAT_BRIDGE_BACKOFF_STEPS.length; i += 1) {
        if (WEB_CHAT_BRIDGE_BACKOFF_STEPS[i] > cur) {
            next = WEB_CHAT_BRIDGE_BACKOFF_STEPS[i];
            break;
        }
    }
    webChatBridgeBackoffMs = next;
    return cur;
}

/**
 * @returns {"ok"|"unavailable"|"sleeping"|"retry503"|"retry"}
 */
function webChatBridgeClassifyResponse(res, payload) {
    if (!res) return "retry";
    if (res.status === 404) return "unavailable";
    if (res.status === 503) {
        if (webChatBridgeIsSleepingPayload(payload)) return "sleeping";
        return "retry503";
    }
    if (!res.ok) return "retry";
    return "ok";
}

function webChatBridgeParseJson(res) {
    return res.json().then(
        function (data) {
            return data;
        },
        function () {
            return null;
        }
    );
}

function webChatBridgeFetchJson(url, options) {
    return fetch(url, options || { credentials: "same-origin" }).then(function (res) {
        return webChatBridgeParseJson(res).then(function (data) {
            return { res: res, data: data };
        });
    });
}

/**
 * Wake WebUI via daemon once, then wait until active.
 * Single-flight: concurrent callers share one promise.
 * @returns {Promise<boolean>}
 */
function webChatBridgeEnsureWebUI() {
    if (webChatBridgeEnsurePromise) {
        return webChatBridgeEnsurePromise;
    }

    webChatBridgeEnsuring = true;
    webChatBridgeEnsurePromise = (async function () {
        try {
            let st;
            let statusRes = null;
            try {
                const statusResult = await webChatBridgeFetchJson("/daemon/status");
                statusRes = statusResult.res;
                st = statusResult.data || {};
            } catch (_err) {
                webChatBridgeWarn("daemon status fetch failed");
                await webChatBridgeSleep(WEB_CHAT_BRIDGE_DEFAULT_RETRY_MS);
                return false;
            }

            // Gradio directly on :7860 (no sleep daemon): /daemon/* → 404.
            // Do not block watchers — only /web-chat-bridge 404 means unavailable.
            if (statusRes && statusRes.status === 404) {
                webChatBridgeLog(
                    "no /daemon/status (404); assuming WebUI active without sleep daemon"
                );
                return true;
            }

            if (st.status === "active" && (st.upstream_ready === true || st.upstream_ready == null)) {
                return true;
            }
            if (st.status === "active") {
                return true;
            }

            webChatBridgeLog(
                "WebUI not active (status=" +
                    (st.status || "?") +
                    "); waking via /daemon/wake"
            );

            let wake;
            try {
                const wakeResult = await webChatBridgeFetchJson("/daemon/wake", {
                    method: "POST",
                    credentials: "same-origin",
                });
                wake = wakeResult.data || {};
                if (wake.status === "active") {
                    return true;
                }
                if (!wake.accepted) {
                    const delay = webChatBridgeRetryAfterMs(wake, wakeResult.res);
                    webChatBridgeWarn(
                        "daemon wake not accepted; sleeping " + delay + "ms"
                    );
                    await webChatBridgeSleep(delay);
                    return false;
                }
            } catch (_err) {
                webChatBridgeWarn("daemon wake fetch failed");
                await webChatBridgeSleep(WEB_CHAT_BRIDGE_DEFAULT_RETRY_MS);
                return false;
            }

            let waited;
            try {
                const waitResult = await webChatBridgeFetchJson(
                    "/daemon/wait?timeout=90"
                );
                waited = waitResult.data || {};
            } catch (_err) {
                webChatBridgeWarn("daemon wait fetch failed");
                await webChatBridgeSleep(WEB_CHAT_BRIDGE_DEFAULT_RETRY_MS);
                return false;
            }

            if (waited.status === "active") {
                webChatBridgeLog("WebUI active after daemon wait");
                return true;
            }

            const failDelay = webChatBridgeRetryAfterMs(waited, null);
            webChatBridgeWarn(
                "daemon wait ended status=" +
                    (waited.status || "?") +
                    " timed_out=" +
                    Boolean(waited.timed_out) +
                    "; cooldown " +
                    failDelay +
                    "ms"
            );
            await webChatBridgeSleep(failDelay);
            return false;
        } finally {
            webChatBridgeEnsuring = false;
            webChatBridgeEnsurePromise = null;
        }
    })();

    return webChatBridgeEnsurePromise;
}

function webChatBridgeScheduleEnsureRetry(delayMs) {
    if (webChatBridgeApiUnavailable) return;
    if (webChatBridgeEnsureRetryTimer) {
        clearTimeout(webChatBridgeEnsureRetryTimer);
    }
    const delay = Math.max(delayMs || WEB_CHAT_BRIDGE_DEFAULT_RETRY_MS, 2000);
    webChatBridgePauseFor(delay);
    webChatBridgeEnsureRetryTimer = setTimeout(function () {
        webChatBridgeEnsureRetryTimer = null;
        webChatBridgeBootstrap();
    }, delay);
}

/**
 * Stop upstream watchers, wake daemon, resume only when active.
 * @returns {Promise<void>}
 */
function webChatBridgeHandleSleeping(retryMs) {
    webChatBridgeStopWatchersTemporarily();
    return webChatBridgeEnsureWebUI().then(function (ok) {
        if (webChatBridgeApiUnavailable) return;
        if (ok) {
            webChatBridgeResetBackoff();
            webChatBridgeStartWatchers();
            return;
        }
        webChatBridgeScheduleEnsureRetry(
            retryMs || WEB_CHAT_BRIDGE_DEFAULT_RETRY_MS
        );
    });
}

function webChatBridgeApplyPending(filename, attempt) {
    if (webChatBridgeApplying || webChatBridgeApiUnavailable || webChatBridgeEnsuring) {
        return;
    }

    const tryNo = attempt || 0;
    webChatBridgeEnsureImg2imgTab();

    if (!webChatBridgeFindWrap("web_chat_bridge_apply_queued")) {
        if (tryNo < 12) {
            setTimeout(function () {
                webChatBridgeApplyPending(filename, tryNo + 1);
            }, 250);
            return;
        }
        webChatBridgeWarn("apply button not found after retries");
        return;
    }

    webChatBridgeApplying = true;
    webChatBridgeLog("applying queued import: " + (filename || ""));

    if (!webChatBridgeClick("web_chat_bridge_apply_queued")) {
        webChatBridgeApplying = false;
        webChatBridgeWarn("apply button click failed");
        return;
    }

    setTimeout(function () {
        webChatBridgeApplying = false;
    }, 4000);
}

function webChatBridgeScheduleWaitLoop(delayMs) {
    if (webChatBridgeApiUnavailable || !webChatBridgeWatchersStarted) return;
    setTimeout(webChatBridgeWaitLoop, delayMs);
}

function webChatBridgeCheckPending() {
    if (
        !webChatBridgeShouldWatch() ||
        webChatBridgeApplying ||
        webChatBridgeIsPaused() ||
        !webChatBridgeWatchersStarted
    ) {
        return;
    }

    fetch("/web-chat-bridge/pending", { credentials: "same-origin" })
        .then(function (res) {
            return webChatBridgeParseJson(res).then(function (data) {
                return { res: res, data: data };
            });
        })
        .then(function (result) {
            if (!result || webChatBridgeApiUnavailable || webChatBridgeEnsuring) {
                return;
            }
            const kind = webChatBridgeClassifyResponse(result.res, result.data);
            if (kind === "unavailable") {
                webChatBridgeMarkUnavailable("HTTP 404 on /pending");
                return;
            }
            if (kind === "sleeping") {
                webChatBridgeHandleSleeping(
                    webChatBridgeRetryAfterMs(result.data, result.res)
                );
                return;
            }
            if (kind === "retry503") {
                const delay = webChatBridgeRetryAfterMs(result.data, result.res);
                webChatBridgePauseFor(delay);
                return;
            }
            if (kind === "retry") {
                return;
            }
            if (result.data && result.data.pending) {
                webChatBridgeApplyPending(result.data.filename, 0);
            }
        })
        .catch(function () {
            /* ignore transient errors on short poll */
        });
}

function webChatBridgeWaitLoop() {
    if (webChatBridgeApiUnavailable || !webChatBridgeWatchersStarted) return;

    if (webChatBridgeEnsuring) {
        webChatBridgeScheduleWaitLoop(2000);
        return;
    }

    if (!webChatBridgeShouldWatch()) {
        webChatBridgeScheduleWaitLoop(1500);
        return;
    }

    if (webChatBridgeIsPaused()) {
        webChatBridgeScheduleWaitLoop(webChatBridgePauseRemainingMs() || 200);
        return;
    }

    if (webChatBridgeApplying) {
        webChatBridgeScheduleWaitLoop(400);
        return;
    }

    if (webChatBridgeWaitAbort) {
        try {
            webChatBridgeWaitAbort.abort();
        } catch (_err) {
            /* ignore */
        }
    }

    const controller = new AbortController();
    webChatBridgeWaitAbort = controller;

    fetch("/web-chat-bridge/wait-pending?timeout=22", {
        credentials: "same-origin",
        signal: controller.signal,
    })
        .then(function (res) {
            return webChatBridgeParseJson(res).then(function (data) {
                return { res: res, data: data };
            });
        })
        .then(function (result) {
            if (!result || webChatBridgeApiUnavailable) return;
            webChatBridgeWaitAbort = null;

            if (!webChatBridgeWatchersStarted || webChatBridgeEnsuring) {
                return;
            }

            const kind = webChatBridgeClassifyResponse(result.res, result.data);
            if (kind === "unavailable") {
                webChatBridgeMarkUnavailable("HTTP 404 on /wait-pending");
                return;
            }
            if (kind === "sleeping") {
                webChatBridgeHandleSleeping(
                    webChatBridgeRetryAfterMs(result.data, result.res)
                );
                return;
            }
            if (kind === "retry503") {
                const delay = webChatBridgeRetryAfterMs(result.data, result.res);
                webChatBridgePauseFor(delay);
                webChatBridgeScheduleWaitLoop(delay);
                return;
            }
            if (kind === "retry") {
                const delay = webChatBridgeNextBackoff();
                webChatBridgePauseFor(delay);
                webChatBridgeScheduleWaitLoop(delay);
                return;
            }

            webChatBridgeResetBackoff();
            if (result.data && result.data.pending) {
                webChatBridgeApplyPending(result.data.filename, 0);
            }
            webChatBridgeWaitLoop();
        })
        .catch(function (err) {
            webChatBridgeWaitAbort = null;
            if (webChatBridgeApiUnavailable || !webChatBridgeWatchersStarted) {
                return;
            }
            if (err && err.name === "AbortError") {
                return;
            }
            const delay = webChatBridgeNextBackoff();
            webChatBridgePauseFor(delay);
            webChatBridgeScheduleWaitLoop(delay);
        });
}

function webChatBridgeStartWatchers() {
    if (webChatBridgeWatchersStarted || webChatBridgeApiUnavailable || webChatBridgeEnsuring) {
        return;
    }
    webChatBridgeWatchersStarted = true;

    fetch("/web-chat-bridge/ping", { credentials: "same-origin" })
        .then(function (res) {
            return webChatBridgeParseJson(res).then(function (data) {
                return { res: res, data: data };
            });
        })
        .then(function (result) {
            if (!result || webChatBridgeApiUnavailable) return;
            if (!webChatBridgeWatchersStarted) return;

            const kind = webChatBridgeClassifyResponse(result.res, result.data);
            if (kind === "unavailable") {
                webChatBridgeMarkUnavailable("HTTP 404 on /ping");
                return;
            }
            if (kind === "sleeping") {
                webChatBridgeHandleSleeping(
                    webChatBridgeRetryAfterMs(result.data, result.res)
                );
                return;
            }
            if (kind === "retry503") {
                const delay = webChatBridgeRetryAfterMs(result.data, result.res);
                webChatBridgePauseFor(delay);
                webChatBridgeScheduleWaitLoop(delay);
                webChatBridgePendingInterval = setInterval(
                    webChatBridgeCheckPending,
                    WEB_CHAT_BRIDGE_PENDING_INTERVAL_MS
                );
                return;
            }
            if (kind === "retry") {
                const delay = webChatBridgeNextBackoff();
                webChatBridgePauseFor(delay);
                webChatBridgeScheduleWaitLoop(delay);
                webChatBridgePendingInterval = setInterval(
                    webChatBridgeCheckPending,
                    WEB_CHAT_BRIDGE_PENDING_INTERVAL_MS
                );
                return;
            }
            webChatBridgeResetBackoff();
            webChatBridgeCheckPending();
            webChatBridgeWaitLoop();
            webChatBridgePendingInterval = setInterval(
                webChatBridgeCheckPending,
                WEB_CHAT_BRIDGE_PENDING_INTERVAL_MS
            );
        })
        .catch(function () {
            if (webChatBridgeApiUnavailable || !webChatBridgeWatchersStarted) {
                return;
            }
            const delay = webChatBridgeNextBackoff();
            webChatBridgePauseFor(delay);
            webChatBridgeScheduleWaitLoop(delay);
            webChatBridgePendingInterval = setInterval(
                webChatBridgeCheckPending,
                WEB_CHAT_BRIDGE_PENDING_INTERVAL_MS
            );
        });
}

function webChatBridgeBootstrap() {
    if (webChatBridgeApiUnavailable) return;
    webChatBridgeEnsureWebUI().then(function (ok) {
        if (webChatBridgeApiUnavailable) return;
        if (ok) {
            webChatBridgeStartWatchers();
            return;
        }
        webChatBridgeScheduleEnsureRetry(WEB_CHAT_BRIDGE_DEFAULT_RETRY_MS);
    });
}

onUiLoaded(function () {
    webChatBridgeBootstrap();

    document.addEventListener("visibilitychange", function () {
        if (!document.hidden) {
            webChatBridgeCheckPending();
        }
    });

    const root = webChatBridgeRoot();
    ["#tab_img2img", "#tab_txt2img", "#tabs"].forEach(function (sel) {
        root.querySelector(sel)?.addEventListener("click", function () {
            setTimeout(webChatBridgeCheckPending, 400);
        });
    });
});
