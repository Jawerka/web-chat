/**
 * Character Aliases (@alias): autocomplete in positive prompts + list reload hook.
 * Loads aliases.json via A1111 file= route (same pattern as tag-autocomplete).
 * Honors WebUI sleep daemon on :7860 (/daemon/status|wake|wait) for 503 sleeping.
 */
/* global gradioApp, onUiLoaded, onUiUpdate, updateInput */

(function () {
  "use strict";

  const LOG = "[character-aliases]";
  const PATH_FILE = "tmp/character_aliases_path.txt";
  const AUTOCOMPLETE_FILE = "tmp/character_aliases_autocomplete.txt";
  const DEBOUNCE_MS = 120;
  const DEFAULT_RETRY_MS = 15000;

  let aliases = [];
  let autocompleteEnabled = true;
  let autocompleteIndex = -1;
  let autocompleteMatches = [];
  let boundAreas = new WeakSet();
  let debounceTimer = null;
  let ensurePromise = null;
  let sleepReloadAttempted = false;

  function appRoot() {
    try {
      return typeof gradioApp === "function" ? gradioApp() : document;
    } catch {
      return document;
    }
  }

  function sleep(ms) {
    return new Promise((resolve) => setTimeout(resolve, Math.max(0, ms || 0)));
  }

  function retryAfterMs(payload, res) {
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
    return DEFAULT_RETRY_MS;
  }

  function isSleepingPayload(payload) {
    if (!payload || typeof payload !== "object") return false;
    if (payload.status === "sleeping") return true;
    return payload.phase === "sleep" || payload.phase === "waking";
  }

  async function fetchJson(url, options) {
    const res = await fetch(url, options || { credentials: "same-origin" });
    let data = null;
    try {
      data = await res.json();
    } catch {
      data = null;
    }
    return { res, data };
  }

  /**
   * One-shot wake + wait. Single-flight. No tight retry loop.
   * @returns {Promise<boolean>}
   */
  function ensureWebUI() {
    if (ensurePromise) return ensurePromise;

    ensurePromise = (async function () {
      try {
        let st;
        try {
          const statusResult = await fetchJson("/daemon/status");
          st = statusResult.data || {};
        } catch {
          console.warn(LOG, "daemon status fetch failed");
          return false;
        }

        if (st.status === "active") {
          return true;
        }

        console.log(LOG, "WebUI not active; waking via /daemon/wake");
        let wake;
        try {
          const wakeResult = await fetchJson("/daemon/wake", {
            method: "POST",
            credentials: "same-origin",
          });
          wake = wakeResult.data || {};
          if (wake.status === "active") return true;
          if (!wake.accepted) {
            const delay = retryAfterMs(wake, wakeResult.res);
            console.warn(LOG, "daemon wake not accepted; cooldown", delay, "ms");
            await sleep(delay);
            return false;
          }
        } catch {
          console.warn(LOG, "daemon wake fetch failed");
          return false;
        }

        try {
          const waitResult = await fetchJson("/daemon/wait?timeout=90");
          const waited = waitResult.data || {};
          if (waited.status === "active") {
            console.log(LOG, "WebUI active after daemon wait");
            return true;
          }
          console.warn(
            LOG,
            "daemon wait ended status=" + (waited.status || "?"),
            "timed_out=" + Boolean(waited.timed_out)
          );
          await sleep(retryAfterMs(waited, waitResult.res));
          return false;
        } catch {
          console.warn(LOG, "daemon wait fetch failed");
          return false;
        }
      } finally {
        ensurePromise = null;
      }
    })();

    return ensurePromise;
  }

  /**
   * @returns {{ ok: true, body: any } | { ok: false, sleeping: boolean, retryMs?: number, status: number }}
   */
  async function readWebuiFile(relativePath, asJson) {
    const url = `file=${relativePath}?${Date.now()}`;
    let res;
    try {
      res = await fetch(url);
    } catch {
      return { ok: false, sleeping: false, status: 0 };
    }

    if (res.status === 503) {
      let payload = null;
      try {
        payload = await res.json();
      } catch {
        payload = null;
      }
      if (isSleepingPayload(payload)) {
        return {
          ok: false,
          sleeping: true,
          retryMs: retryAfterMs(payload, res),
          status: 503,
        };
      }
      return { ok: false, sleeping: false, status: 503 };
    }

    if (res.status !== 200) {
      return { ok: false, sleeping: false, status: res.status };
    }

    if (asJson) {
      try {
        return { ok: true, body: await res.json() };
      } catch {
        return { ok: false, sleeping: false, status: 200 };
      }
    }
    return { ok: true, body: (await res.text()).trim() };
  }

  function normalizeQuery(q) {
    return String(q || "")
      .toLowerCase()
      .replace(/\s+/g, "_");
  }

  function filterAliases(prefix) {
    const q = normalizeQuery(prefix);
    if (!q) {
      return aliases.slice(0, 16);
    }
    return aliases
      .filter((m) => {
        const alias = String(m.alias || "").toLowerCase();
        const label = String(m.label || "").toLowerCase();
        return alias.startsWith(q) || label.includes(q.replace(/_/g, " "));
      })
      .slice(0, 16);
  }

  function getPromptTextareas() {
    const root = appRoot();
    const selectors = [
      "#txt2img_prompt textarea",
      "#img2img_prompt textarea",
      ".prompt textarea",
    ];
    const out = new Set();
    selectors.forEach((sel) => {
      root.querySelectorAll(sel).forEach((el) => {
        if (el && el.tagName === "TEXTAREA") {
          out.add(el);
        }
      });
    });
    return [...out];
  }

  function ensurePopup() {
    let popup = document.getElementById("character_aliases_popup");
    if (popup) return popup;
    popup = document.createElement("div");
    popup.id = "character_aliases_popup";
    popup.className = "character-aliases-popup hidden";
    popup.addEventListener("mousedown", (e) => e.preventDefault());
    document.body.appendChild(popup);
    return popup;
  }

  function hidePopup() {
    const popup = document.getElementById("character_aliases_popup");
    if (!popup) return;
    popup.classList.add("hidden");
    popup.innerHTML = "";
    autocompleteIndex = -1;
    autocompleteMatches = [];
  }

  function highlightItems(popup) {
    popup.querySelectorAll(".character-alias-item").forEach((el, i) => {
      el.classList.toggle("selected", i === autocompleteIndex);
    });
  }

  function truncate(text, max) {
    const s = String(text || "");
    return s.length <= max ? s : s.slice(0, max - 1) + "…";
  }

  function escapeMarkup(value) {
    return String(value || "").replace(/[&<>"']/g, (char) => ({
      "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;", "'": "&#39;",
    })[char]);
  }

  function renderPopup(textarea, matches) {
    const popup = ensurePopup();
    if (!matches.length) {
      hidePopup();
      return;
    }
    autocompleteMatches = matches;
    if (autocompleteIndex < 0 || autocompleteIndex >= matches.length) {
      autocompleteIndex = 0;
    }
    popup.innerHTML = matches
      .map((m, i) => {
        const alias = m.alias || "";
        const label = m.label || "";
        const preview = truncate(m.body || "", 72);
        return `<button type="button" class="character-alias-item${i === autocompleteIndex ? " selected" : ""}" data-index="${i}">
          <span class="character-alias-name">@${escapeMarkup(alias)}</span>
          <span class="character-alias-meta">${label ? escapeMarkup(label) + " · " : ""}${escapeMarkup(preview)}</span>
        </button>`;
      })
      .join("");

    popup.querySelectorAll(".character-alias-item").forEach((btn) => {
      btn.addEventListener("mousedown", (e) => {
        e.preventDefault();
        const idx = Number(btn.dataset.index);
        applySelection(textarea, idx);
        hidePopup();
      });
    });

    const rect = textarea.getBoundingClientRect();
    popup.style.left = `${rect.left + window.scrollX}px`;
    popup.style.top = `${rect.bottom + window.scrollY + 4}px`;
    popup.style.minWidth = `${Math.max(rect.width, 280)}px`;
    popup.classList.remove("hidden");
  }

  function parseAtChunk(textarea) {
    const value = textarea.value;
    const pos = textarea.selectionStart ?? value.length;
    const before = value.slice(0, pos);
    const at = before.lastIndexOf("@");
    if (at < 0) return null;
    if (at > 0 && before[at - 1] === "@") return null;
    const chunk = before.slice(at + 1);
    if (/[\n,]/.test(chunk)) return null;
    return { at, pos, chunk };
  }

  function syncInput(textarea) {
    if (typeof updateInput === "function") {
      updateInput(textarea);
      return;
    }
    textarea.dispatchEvent(new Event("input", { bubbles: true }));
  }

  function normalizeBodyForInsert(body) {
    const text = String(body || "").trim();
    if (!text) return "";
    return text.replace(/,\s*$/, "");
  }

  function buildInsertText(body, after) {
    const normalized = normalizeBodyForInsert(body);
    if (!normalized) return "";
    const afterLead = after.replace(/^\s*/, "");
    if (!afterLead) {
      return normalized;
    }
    if (afterLead.startsWith(",")) {
      return normalized;
    }
    return `${normalized}, `;
  }

  function applySelection(textarea, index) {
    const m = autocompleteMatches[index];
    if (!m) return;
    const parsed = parseAtChunk(textarea);
    if (!parsed) return;
    const before = textarea.value.slice(0, parsed.at);
    const after = textarea.value.slice(parsed.pos);
    const insert = buildInsertText(m.body, after);
    if (!insert) return;
    textarea.value = before + insert + after;
    const cursor = before.length + insert.length;
    textarea.selectionStart = textarea.selectionEnd = cursor;
    syncInput(textarea);
    textarea.focus();
  }

  function onInput(textarea) {
    if (!autocompleteEnabled) return;
    if (debounceTimer) clearTimeout(debounceTimer);
    debounceTimer = setTimeout(() => {
      const parsed = parseAtChunk(textarea);
      if (!parsed) {
        hidePopup();
        return;
      }
      const matches = filterAliases(parsed.chunk);
      renderPopup(textarea, matches);
    }, DEBOUNCE_MS);
  }

  function onKeydown(textarea, e) {
    const popup = document.getElementById("character_aliases_popup");
    if (!popup || popup.classList.contains("hidden") || !autocompleteMatches.length) {
      return;
    }
    if (e.key === "ArrowDown") {
      e.preventDefault();
      autocompleteIndex = Math.min(autocompleteIndex + 1, autocompleteMatches.length - 1);
      highlightItems(popup);
    } else if (e.key === "ArrowUp") {
      e.preventDefault();
      autocompleteIndex = Math.max(autocompleteIndex - 1, 0);
      highlightItems(popup);
    } else if (e.key === "Enter" || e.key === "Tab") {
      e.preventDefault();
      applySelection(textarea, autocompleteIndex);
      hidePopup();
    } else if (e.key === "Escape") {
      hidePopup();
    }
  }

  function bindTextarea(textarea) {
    if (boundAreas.has(textarea)) return;
    boundAreas.add(textarea);
    textarea.addEventListener("input", () => onInput(textarea));
    textarea.addEventListener("keydown", (e) => onKeydown(textarea, e));
    textarea.addEventListener("blur", () => setTimeout(hidePopup, 180));
  }

  function setupAutocomplete() {
    getPromptTextareas().forEach(bindTextarea);
  }

  let lastLoadedPath = null;
  let lastLoadedCount = -1;

  async function reloadAliases(options) {
    const opts = options || {};
    const allowWake = opts.allowWake !== false;

    const enabledResult = await readWebuiFile(AUTOCOMPLETE_FILE, false);
    if (!enabledResult.ok) {
      if (enabledResult.sleeping && allowWake && !sleepReloadAttempted) {
        sleepReloadAttempted = true;
        console.warn(LOG, "file= 503 sleeping; one-shot daemon wake");
        const ok = await ensureWebUI();
        if (ok) {
          return reloadAliases({ allowWake: false });
        }
        console.warn(LOG, "WebUI still unavailable after wake; skipping alias reload");
        return;
      }
      if (enabledResult.sleeping) {
        console.warn(LOG, "file= still sleeping; not retrying in a loop");
        return;
      }
      aliases = [];
      lastLoadedPath = null;
      lastLoadedCount = -1;
      console.warn(LOG, "aliases path not published yet");
      return;
    }
    autocompleteEnabled = enabledResult.body !== "0";

    const pathResult = await readWebuiFile(PATH_FILE, false);
    if (!pathResult.ok) {
      if (pathResult.sleeping && allowWake && !sleepReloadAttempted) {
        sleepReloadAttempted = true;
        console.warn(LOG, "file= 503 sleeping; one-shot daemon wake");
        const ok = await ensureWebUI();
        if (ok) {
          return reloadAliases({ allowWake: false });
        }
        console.warn(LOG, "WebUI still unavailable after wake; skipping alias reload");
        return;
      }
      aliases = [];
      lastLoadedPath = null;
      lastLoadedCount = -1;
      console.warn(LOG, "aliases path not published yet");
      return;
    }

    const jsonPath = pathResult.body;
    if (!jsonPath) {
      aliases = [];
      lastLoadedPath = null;
      lastLoadedCount = -1;
      console.warn(LOG, "aliases path not published yet");
      return;
    }

    const dataResult = await readWebuiFile(jsonPath, true);
    if (!dataResult.ok) {
      if (dataResult.sleeping && allowWake && !sleepReloadAttempted) {
        sleepReloadAttempted = true;
        console.warn(LOG, "file= 503 sleeping; one-shot daemon wake");
        const ok = await ensureWebUI();
        if (ok) {
          return reloadAliases({ allowWake: false });
        }
        console.warn(LOG, "WebUI still unavailable after wake; skipping alias reload");
        return;
      }
      aliases = [];
      return;
    }

    sleepReloadAttempted = false;
    aliases = Array.isArray(dataResult.body) ? dataResult.body : [];
    if (jsonPath !== lastLoadedPath || aliases.length !== lastLoadedCount) {
      lastLoadedPath = jsonPath;
      lastLoadedCount = aliases.length;
      console.log(LOG, "loaded", aliases.length, "aliases from", jsonPath);
    }
  }

  function init() {
    reloadAliases().then(setupAutocomplete);
  }

  window.characterAliasesReloadList = function characterAliasesReloadList() {
    sleepReloadAttempted = false;
    reloadAliases();
    return [];
  };

  if (typeof onUiLoaded === "function") {
    onUiLoaded(init);
  } else {
    document.addEventListener("DOMContentLoaded", init);
  }

  if (typeof onUiUpdate === "function") {
    onUiUpdate(setupAutocomplete);
  }
})();
