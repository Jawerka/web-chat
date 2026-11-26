/**
 * Общие DOM-утилиты (P5.5): экранирование HTML и атрибутов.
 */
/* global window */

function escapeHtml(text) {
  if (text === null || text === undefined) return '';
  const div = document.createElement('div');
  div.textContent = String(text);
  return div.innerHTML;
}

/** Экранирование значения HTML-атрибута в двойных кавычках. */
function escapeAttr(value) {
  if (value === null || value === undefined) return '';
  return String(value)
    .replace(/&/g, '&amp;')
    .replace(/"/g, '&quot;')
    .replace(/'/g, '&#39;')
    .replace(/</g, '&lt;')
    .replace(/>/g, '&gt;');
}

/** Нормализация `detail` из FastAPI / fetch для сообщения пользователю. */
function formatApiErrorDetail(detail) {
  if (!detail) return '';
  if (typeof detail === 'string') return detail;
  if (Array.isArray(detail)) {
    return detail
      .map((item) => (typeof item === 'object' && item?.msg ? item.msg : String(item)))
      .join('; ');
  }
  return String(detail);
}


/** Copy text; Clipboard API with execCommand fallback (needed on HTTP LAN). */
async function copyTextToClipboard(text) {
  if (text === null || text === undefined) return false;
  const value = String(text);
  if (!value) return false;

  try {
    if (navigator.clipboard?.writeText) {
      await navigator.clipboard.writeText(value);
      return true;
    }
  } catch {
    /* fall through to execCommand */
  }

  const ta = document.createElement('textarea');
  ta.value = value;
  ta.setAttribute('readonly', '');
  ta.setAttribute('aria-hidden', 'true');
  ta.style.cssText = 'position:fixed;top:0;left:0;width:1px;height:1px;padding:0;border:0;outline:none;box-shadow:none;background:transparent;opacity:0;';
  document.body.appendChild(ta);
  const prevActive = document.activeElement;
  try {
    ta.focus();
    ta.select();
    ta.setSelectionRange(0, value.length);
    if (document.execCommand('copy')) return true;
  } catch {
    /* ignore */
  } finally {
    ta.remove();
    if (prevActive && typeof prevActive.focus === 'function') {
      try { prevActive.focus(); } catch { /* ignore */ }
    }
  }
  return false;
}

window.escapeHtml = escapeHtml;
window.copyTextToClipboard = copyTextToClipboard;
window.escapeAttr = escapeAttr;
window.formatApiErrorDetail = formatApiErrorDetail;

/** UUID v4 для сообщений и черновиков, включая HTTP LAN. */
function createClientUuid() {
  const cryptoApi = window.crypto;
  if (typeof cryptoApi?.randomUUID === 'function') return cryptoApi.randomUUID();
  const bytes = new Uint8Array(16);
  cryptoApi.getRandomValues(bytes);
  bytes[6] = (bytes[6] & 0x0f) | 0x40;
  bytes[8] = (bytes[8] & 0x3f) | 0x80;
  const hex = Array.from(bytes, (byte) => byte.toString(16).padStart(2, '0')).join('');
  return [hex.slice(0, 8), hex.slice(8, 12), hex.slice(12, 16),
    hex.slice(16, 20), hex.slice(20)].join('-');
}
window.createClientUuid = createClientUuid;
