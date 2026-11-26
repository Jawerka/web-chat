import { MAX_IMAGE_PIXELS } from "./constants.js";

const DEFAULT_WEB_CHAT_URL = "http://192.168.88.38:8090";
const DEFAULT_TITLE = "Новая беседа";
const DEFAULT_PRESET = "img2img";
const SESSION_COOKIE_NAME = "webchat_session";
const ERROR_LOG_KEY = "booruWebChatErrors";
const ERROR_LOG_LIMIT = 20;

/**
 * @param {string} url
 * @returns {string}
 */
function normalizeBaseUrl(url) {
  return String(url || "").trim().replace(/\/+$/, "");
}

async function getSettings() {
  const stored = await chrome.storage.sync.get({
    webChatBaseUrl: DEFAULT_WEB_CHAT_URL,
    presetSlug: DEFAULT_PRESET,
  });
  return {
    webChatBaseUrl: normalizeBaseUrl(stored.webChatBaseUrl),
    presetSlug: stored.presetSlug || DEFAULT_PRESET,
  };
}

/**
 * @param {number} tabId
 * @param {string} text
 * @param {string} color
 */
async function setBadge(tabId, text, color) {
  await chrome.action.setBadgeText({ tabId, text });
  await chrome.action.setBadgeBackgroundColor({ tabId, color });
}

/**
 * @param {number} tabId
 * @param {string} title
 */
async function setActionTitle(tabId, title) {
  await chrome.action.setTitle({ tabId, title });
}

/**
 * @param {string} reason
 * @param {Record<string, unknown>} [extra]
 */
async function logError(reason, extra = {}) {
  console.warn("[booru-web-chat]", reason, extra);
  try {
    const stored = await chrome.storage.local.get({ [ERROR_LOG_KEY]: [] });
    const list = Array.isArray(stored[ERROR_LOG_KEY]) ? stored[ERROR_LOG_KEY] : [];
    list.unshift({
      at: new Date().toISOString(),
      reason,
      ...extra,
    });
    await chrome.storage.local.set({ [ERROR_LOG_KEY]: list.slice(0, ERROR_LOG_LIMIT) });
  } catch {
    // ignore storage failures
  }
}

/**
 * @param {string} url
 * @param {string} [mime]
 * @returns {string}
 */
function deriveFilename(url, mime) {
  try {
    const name = new URL(url).pathname.split("/").pop();
    if (name && name.includes(".")) return name.split("?")[0];
  } catch {
    // ignore
  }
  const ext = mime?.includes("png") ? "png" : mime?.includes("webp") ? "webp" : "jpg";
  return `image.${ext}`;
}

/**
 * @param {Blob} blob
 * @returns {Promise<{ base64: string, mime: string }>}
 */
async function blobToBase64Payload(blob) {
  const buffer = await blob.arrayBuffer();
  const bytes = new Uint8Array(buffer);
  let binary = "";
  const chunkSize = 0x8000;
  for (let i = 0; i < bytes.length; i += chunkSize) {
    binary += String.fromCharCode(...bytes.subarray(i, i + chunkSize));
  }
  return {
    base64: btoa(binary),
    mime: blob.type || "application/octet-stream",
  };
}

/**
 * @param {string} base64
 * @param {string} mime
 * @returns {Blob}
 */
function base64ToBlob(base64, mime) {
  const binary = atob(base64);
  const bytes = new Uint8Array(binary.length);
  for (let i = 0; i < binary.length; i += 1) {
    bytes[i] = binary.charCodeAt(i);
  }
  return new Blob([bytes], { type: mime });
}

/**
 * Strategy A: service worker fetch (host_permissions bypass CORS).
 * @param {string} imageUrl
 * @returns {Promise<{ blob: Blob }>}
 */
async function downloadImageViaSw(imageUrl) {
  const res = await fetch(imageUrl, { credentials: "include", cache: "no-store" });
  if (!res.ok) {
    throw new Error(`скачивание: HTTP ${res.status}`);
  }
  const blob = await res.blob();
  if (!blob || blob.size === 0) {
    throw new Error("скачивание: пустой ответ");
  }
  return { blob };
}

/**
 * Strategy B: fetch in the booru tab (cookies / Referer / cf_clearance).
 * @param {number} tabId
 * @param {string} imageUrl
 * @returns {Promise<{ blob: Blob }>}
 */
async function downloadImageViaTab(tabId, imageUrl) {
  const [result] = await chrome.scripting.executeScript({
    target: { tabId },
    func: async (url) => {
      try {
        const res = await fetch(url, { credentials: "include", cache: "no-store" });
        if (!res.ok) {
          return { ok: false, status: res.status, error: `HTTP ${res.status}` };
        }
        const blob = await res.blob();
        const buffer = await blob.arrayBuffer();
        const bytes = new Uint8Array(buffer);
        let binary = "";
        const chunkSize = 0x8000;
        for (let i = 0; i < bytes.length; i += chunkSize) {
          binary += String.fromCharCode(...bytes.subarray(i, i + chunkSize));
        }
        return {
          ok: true,
          base64: btoa(binary),
          mime: blob.type || "application/octet-stream",
        };
      } catch (err) {
        return {
          ok: false,
          error: err instanceof Error ? err.message : String(err),
        };
      }
    },
    args: [imageUrl],
  });

  const data = result?.result;
  if (!data?.ok) {
    const detail = data?.error || `HTTP ${data?.status ?? "?"}`;
    throw new Error(`скачивание (tab): ${detail}`);
  }
  return { blob: base64ToBlob(data.base64, data.mime) };
}

/**
 * Try SW fetch, then tab fetch.
 * @param {number} tabId
 * @param {string} imageUrl
 * @returns {Promise<{ blob: Blob, via: "sw" | "tab" }>}
 */
async function tryDownload(tabId, imageUrl) {
  /** @type {string[]} */
  const errors = [];
  try {
    const { blob } = await downloadImageViaSw(imageUrl);
    return { blob, via: "sw" };
  } catch (err) {
    errors.push(err instanceof Error ? err.message : String(err));
  }

  try {
    const { blob } = await downloadImageViaTab(tabId, imageUrl);
    return { blob, via: "tab" };
  } catch (err) {
    errors.push(err instanceof Error ? err.message : String(err));
  }

  throw new Error(errors.join("; ") || "скачивание не удалось");
}

/**
 * Downscale so width*height <= MAX_IMAGE_PIXELS.
 * @param {Blob} blob
 * @returns {Promise<Blob>}
 */
async function downscaleIfNeeded(blob) {
  if (typeof createImageBitmap !== "function" || typeof OffscreenCanvas === "undefined") {
    return blob;
  }

  let bitmap;
  try {
    bitmap = await createImageBitmap(blob);
  } catch {
    // CORS / undecodable — caller may try next candidate
    throw new Error("не удалось декодировать изображение для проверки размера");
  }

  try {
    const pixels = bitmap.width * bitmap.height;
    if (pixels <= MAX_IMAGE_PIXELS) {
      return blob;
    }

    const scale = Math.sqrt(MAX_IMAGE_PIXELS / pixels);
    const width = Math.max(1, Math.floor(bitmap.width * scale));
    const height = Math.max(1, Math.floor(bitmap.height * scale));
    const canvas = new OffscreenCanvas(width, height);
    const ctx = canvas.getContext("2d");
    if (!ctx) {
      throw new Error("OffscreenCanvas недоступен");
    }
    ctx.drawImage(bitmap, 0, 0, width, height);

    const sourceType = (blob.type || "").toLowerCase();
    const mime = sourceType.includes("webp")
      ? "image/webp"
      : sourceType.includes("jpeg") || sourceType.includes("jpg")
        ? "image/jpeg"
        : "image/png";

    if (mime === "image/jpeg") {
      return await canvas.convertToBlob({ type: mime, quality: 0.92 });
    }
    return await canvas.convertToBlob({ type: mime });
  } finally {
    bitmap.close?.();
  }
}

/**
 * @param {string} baseUrl
 * @returns {Promise<boolean>}
 */
async function hasSessionCookie(baseUrl) {
  const parsed = new URL(`${normalizeBaseUrl(baseUrl)}/`);
  const cookie = await chrome.cookies.get({
    url: `${parsed.origin}/`,
    name: SESSION_COOKIE_NAME,
  });
  if (cookie?.value) return true;

  const host = parsed.hostname;
  const port = parsed.port || "";
  const candidates = await chrome.cookies.getAll({ name: SESSION_COOKIE_NAME });
  return candidates.some((candidate) => {
    const cookieHost = candidate.domain.replace(/^\./, "");
    const hostMatches =
      cookieHost === host || host === cookieHost || host.endsWith(`.${cookieHost}`);
    if (!hostMatches || !candidate.value) return false;
    if (candidate.port && port && candidate.port !== port) return false;
    return true;
  });
}

/**
 * @param {string} baseUrl
 * @returns {Promise<chrome.tabs.Tab | undefined>}
 */
async function findWebChatTab(baseUrl) {
  const origin = new URL(`${baseUrl}/`).origin;
  const tabs = await chrome.tabs.query({});
  return tabs.find((tab) => {
    if (!tab.url) return false;
    try {
      return new URL(tab.url).origin === origin;
    } catch {
      return false;
    }
  });
}

/**
 * @param {number} tabId
 * @returns {Promise<void>}
 */
function waitForTabLoad(tabId) {
  return new Promise((resolve, reject) => {
    const timeout = setTimeout(() => {
      chrome.tabs.onUpdated.removeListener(listener);
      reject(new Error("Timed out waiting for web-chat tab to load"));
    }, 15000);

    function listener(updatedTabId, info) {
      if (updatedTabId !== tabId || info.status !== "complete") return;
      clearTimeout(timeout);
      chrome.tabs.onUpdated.removeListener(listener);
      resolve();
    }

    chrome.tabs.onUpdated.addListener(listener);
    chrome.tabs.get(tabId).then((tab) => {
      if (tab.status === "complete") {
        clearTimeout(timeout);
        chrome.tabs.onUpdated.removeListener(listener);
        resolve();
      }
    }).catch(reject);
  });
}

/**
 * Ensure a web-chat tab exists for same-origin credentialed fetch.
 * @param {string} baseUrl
 * @returns {Promise<{ tabId: number, helperTabId: number | null }>}
 */
async function ensureWebChatTab(baseUrl) {
  let webChatTab = await findWebChatTab(baseUrl);
  let helperTabId = null;
  if (!webChatTab?.id) {
    webChatTab = await chrome.tabs.create({
      url: `${baseUrl}/`,
      active: false,
    });
    helperTabId = webChatTab.id ?? null;
    if (!helperTabId) {
      throw new Error("Failed to open web-chat tab for authenticated request");
    }
    await waitForTabLoad(helperTabId);
  }
  return { tabId: webChatTab.id, helperTabId };
}

/**
 * @param {number} status
 * @param {string} apiBase
 * @param {unknown} body
 * @param {"image" | "tags"} kind
 */
function throwApiError(status, apiBase, body, kind) {
  if (status === 401) {
    const hint =
      kind === "image"
        ? `Not logged in to web-chat (${apiBase}) — open web-chat in this browser and sign in first`
        : `Web-chat requires login (${apiBase}) — sign in in this browser, or disable AUTH on the server`;
    throw new Error(hint);
  }
  const detail =
    typeof body === "object" && body && "detail" in body && typeof body.detail === "string"
      ? body.detail
      : `HTTP ${status}`;
  throw new Error(detail);
}

/**
 * @param {unknown} body
 * @param {number} status
 * @returns {string}
 */
function apiErrorMessage(status, body) {
  if (
    typeof body === "object" &&
    body &&
    "detail" in body &&
    typeof /** @type {{ detail?: unknown }} */ (body).detail === "string"
  ) {
    return /** @type {{ detail: string }} */ (body).detail;
  }
  if (status === 415) return "сервер отклонил: лимит пикселей или тип";
  return `HTTP ${status}`;
}

/**
 * @param {string} apiBase
 * @param {{ text: string, title: string, presetSlug: string, base64: string, mime: string, filename: string }} payload
 * @returns {Promise<{ ok: true, body: Record<string, unknown> } | { ok: false, status: number, message: string }>}
 */
async function createChatFromImageDirect(apiBase, payload) {
  const form = new FormData();
  form.append("text", payload.text);
  form.append("title", payload.title);
  form.append("preset_slug", payload.presetSlug);
  form.append("image", base64ToBlob(payload.base64, payload.mime), payload.filename);

  const res = await fetch(`${apiBase}/api/conversations/from-image`, {
    method: "POST",
    body: form,
  });
  const body = await res.json().catch(() => ({}));
  if (!res.ok) {
    return { ok: false, status: res.status, message: apiErrorMessage(res.status, body) };
  }
  return { ok: true, body };
}

/**
 * @param {number} tabId
 * @param {string} apiBase
 * @param {{ text: string, title: string, presetSlug: string, base64: string, mime: string, filename: string }} payload
 * @returns {Promise<{ ok: true, body: Record<string, unknown> } | { ok: false, status: number, message: string }>}
 */
async function createChatFromImageViaTab(tabId, apiBase, payload) {
  const [result] = await chrome.scripting.executeScript({
    target: { tabId },
    func: async (base, data) => {
      const binary = atob(data.base64);
      const bytes = new Uint8Array(binary.length);
      for (let i = 0; i < binary.length; i += 1) {
        bytes[i] = binary.charCodeAt(i);
      }

      const form = new FormData();
      form.append("text", data.text);
      form.append("title", data.title);
      form.append("preset_slug", data.presetSlug);
      form.append("image", new Blob([bytes], { type: data.mime }), data.filename);

      const res = await fetch(`${base}/api/conversations/from-image`, {
        method: "POST",
        body: form,
        credentials: "include",
      });
      const body = await res.json().catch(() => ({}));
      return { ok: res.ok, status: res.status, body };
    },
    args: [apiBase, payload],
  });

  const data = result?.result;
  if (!data?.ok) {
    const status = data?.status ?? 0;
    return { ok: false, status, message: apiErrorMessage(status, data?.body) };
  }
  return { ok: true, body: data.body };
}

/**
 * @param {string} apiBase
 * @param {{ text: string, title: string, presetSlug: string }} payload
 */
async function createChatTagsOnlyDirect(apiBase, payload) {
  const res = await fetch(`${apiBase}/api/conversations`, {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify({
      text: payload.text,
      title: payload.title,
      preset_slug: payload.presetSlug,
    }),
  });
  const body = await res.json().catch(() => ({}));
  if (!res.ok) {
    throwApiError(res.status, apiBase, body, "tags");
  }
  return body;
}

/**
 * @param {number} tabId
 * @param {string} apiBase
 * @param {{ text: string, title: string, presetSlug: string }} payload
 */
async function createChatTagsOnlyViaTab(tabId, apiBase, payload) {
  const [result] = await chrome.scripting.executeScript({
    target: { tabId },
    func: async (base, data) => {
      const res = await fetch(`${base}/api/conversations`, {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        credentials: "include",
        body: JSON.stringify({
          text: data.text,
          title: data.title,
          preset_slug: data.presetSlug,
        }),
      });
      const body = await res.json().catch(() => ({}));
      return { ok: res.ok, status: res.status, body };
    },
    args: [apiBase, payload],
  });

  const data = result?.result;
  if (!data?.ok) {
    throwApiError(data?.status ?? 0, apiBase, data?.body, "tags");
  }
  return data.body;
}

/**
 * Always POST from a same-origin web-chat tab. SW fetch is cross-site, so
 * SameSite=Lax session cookies never go out from the service worker.
 * @param {string} baseUrl
 * @param {(tabId: number) => Promise<Record<string, unknown>>} viaTab
 * @returns {Promise<Record<string, unknown>>}
 */
async function withAuthPath(baseUrl, viaTab) {
  let helperTabId = null;
  try {
    const ensured = await ensureWebChatTab(baseUrl);
    helperTabId = ensured.helperTabId;
    return await viaTab(ensured.tabId);
  } finally {
    if (helperTabId) {
      chrome.tabs.remove(helperTabId).catch(() => {});
    }
  }
}

/**
 * @param {{ text: string }} pageData
 * @param {{ webChatBaseUrl: string, presetSlug: string }} settings
 * @param {{ base64: string, mime: string }} imageData
 * @param {string} imageUrl
 * @returns {Promise<{ ok: true, body: Record<string, unknown> } | { ok: false, status: number, message: string }>}
 */
async function createChatMultipart(pageData, settings, imageData, imageUrl) {
  const payload = {
    text: pageData.text,
    title: DEFAULT_TITLE,
    presetSlug: settings.presetSlug,
    base64: imageData.base64,
    mime: imageData.mime,
    filename: deriveFilename(imageUrl, imageData.mime),
  };

  return withAuthPath(settings.webChatBaseUrl, (tabId) =>
    createChatFromImageViaTab(tabId, settings.webChatBaseUrl, payload)
  );
}

/**
 * @param {{ text: string }} pageData
 * @param {{ webChatBaseUrl: string, presetSlug: string }} settings
 * @returns {Promise<Record<string, unknown>>}
 */
async function createChatTagsOnly(pageData, settings) {
  const payload = {
    text: pageData.text,
    title: DEFAULT_TITLE,
    presetSlug: settings.presetSlug,
  };

  return withAuthPath(settings.webChatBaseUrl, (tabId) =>
    createChatTagsOnlyViaTab(tabId, settings.webChatBaseUrl, payload)
  );
}

/**
 * @param {Record<string, unknown>} data
 * @param {string} baseUrl
 */
async function openChatTab(data, baseUrl) {
  const chatPath = data.chat_url || `/?conv=${data.conversation_id}`;
  const chatUrl = String(chatPath).startsWith("http")
    ? String(chatPath)
    : `${baseUrl}${String(chatPath).startsWith("/") ? chatPath : `/${chatPath}`}`;
  await chrome.tabs.create({ url: chatUrl });
}

/**
 * @param {number} booruTabId
 * @param {{ text: string, imageUrl?: string | null, imageCandidates?: string[] }} pageData
 * @param {{ webChatBaseUrl: string, presetSlug: string }} settings
 * @returns {Promise<{ kind: "full" | "tags-only", data: Record<string, unknown>, reason?: string }>}
 */
async function createChatWithImagePipeline(booruTabId, pageData, settings) {
  const candidates = Array.isArray(pageData.imageCandidates)
    ? pageData.imageCandidates.filter((u) => typeof u === "string" && u)
    : pageData.imageUrl
      ? [pageData.imageUrl]
      : [];

  if (candidates.length === 0) {
    const data = await createChatTagsOnly(pageData, settings);
    return { kind: "tags-only", data, reason: "нет изображения на странице" };
  }

  /** @type {string[]} */
  const failures = [];

  for (const imageUrl of candidates) {
    try {
      const downloaded = await tryDownload(booruTabId, imageUrl);
      let blob = downloaded.blob;
      try {
        blob = await downscaleIfNeeded(blob);
      } catch (err) {
        failures.push(`${imageUrl}: ${err instanceof Error ? err.message : String(err)}`);
        continue;
      }

      const imageData = await blobToBase64Payload(blob);
      const result = await createChatMultipart(pageData, settings, imageData, imageUrl);
      if (result.ok) {
        return { kind: "full", data: result.body };
      }

      failures.push(`${imageUrl}: сервер отклонил: ${result.message}`);
      if (result.status === 415) {
        continue;
      }
      // Non-415 API errors: still try next candidate (e.g. transient), but keep message
      continue;
    } catch (err) {
      failures.push(`${imageUrl}: ${err instanceof Error ? err.message : String(err)}`);
    }
  }

  const reason = failures[0] || "изображение не удалось отправить";
  await logError("image path exhausted, tags-only fallback", { failures });
  const data = await createChatTagsOnly(pageData, settings);
  return { kind: "tags-only", data, reason };
}

chrome.action.onClicked.addListener(async (tab) => {
  if (!tab.id) return;

  try {
    await chrome.scripting.executeScript({
      target: { tabId: tab.id },
      files: ["dist/inject.js"],
    });

    const [result] = await chrome.scripting.executeScript({
      target: { tabId: tab.id },
      func: async () => {
        const { extractPage } = globalThis.__booruWebChat;
        const response = extractPage();
        if (response.ok) {
          await navigator.clipboard.writeText(response.text);
        }
        return response;
      },
    });

    const pageData = result?.result;
    if (!pageData?.ok) {
      const reason = pageData?.error || "Page extraction failed";
      console.error("[booru-web-chat]", reason);
      await logError(reason);
      await setBadge(tab.id, "!", "#f44336");
      await setActionTitle(tab.id, `Booru → web-chat: ${reason}`);
      return;
    }

    const settings = await getSettings();
    const outcome = await createChatWithImagePipeline(tab.id, pageData, settings);

    await openChatTab(outcome.data, settings.webChatBaseUrl);

    if (outcome.kind === "full") {
      await setBadge(tab.id, String(pageData.count), "#4caf50");
      await setActionTitle(tab.id, "Booru → web-chat: картинка и теги отправлены");
    } else {
      await setBadge(tab.id, "img!", "#ff9800");
      const reason = outcome.reason || "картинка не прошла";
      await setActionTitle(tab.id, `Booru → web-chat: только теги (${reason})`);
      await logError(reason, { kind: "tags-only" });
    }
  } catch (err) {
    const message = err instanceof Error ? err.message : String(err);
    console.error("[booru-web-chat]", err);
    await logError(message);
    await setBadge(tab.id, "!", "#f44336");
    await setActionTitle(tab.id, `Booru → web-chat: ${message}`);
  }

  setTimeout(() => chrome.action.setBadgeText({ tabId: tab.id, text: "" }), 2500);
});
