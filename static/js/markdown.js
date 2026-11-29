/**
 * Markdown → HTML (порт из prompt-extension/sidebar.js).
 * P5.2: финальная санитизация через DOMPurify + allowlist URI.
 */
/* global window, DOMPurify */

/** @param {string} uri @param {{ forImage?: boolean }} [opts] */
function isAllowedUri(uri, opts = {}) {
  if (!uri || typeof uri !== 'string') return false;
  const t = uri.trim();
  if (!t || /^\s*(javascript|vbscript|data):/i.test(t)) return false;
  if (t.startsWith('//')) return false;
  if (t.startsWith('/media/') || t.startsWith('/static/')) return true;
  if (t.startsWith('/') && !t.startsWith('//')) {
    return opts.forImage ? t.startsWith('/media/') : true;
  }
  try {
    const u = new URL(t, window.location.origin);
    if (u.origin === window.location.origin) {
      return opts.forImage ? u.pathname.startsWith('/media/') : true;
    }
  } catch {
    return false;
  }
  if (!opts.forImage && /^https?:\/\//i.test(t)) return true;
  return false;
}

/** Regex fallback when DOMPurify недоступен (тесты, старый кэш). */
function sanitizeHtmlLegacy(html) {
  if (!html || typeof html !== 'string') return html;
  let sanitized = html;
  sanitized = sanitized.replace(/<script[\s\S]*?<\/script>/gi, '');
  sanitized = sanitized.replace(/<script[\s\S]*/gi, '');
  sanitized = sanitized.replace(/javascript\s*:/gi, 'blocked:');
  sanitized = sanitized.replace(/\s+on\w+\s*=\s*(?:"[^"]*"|'[^']*'|[^\s>]+)/gi, '');
  sanitized = sanitized.replace(/<(?:iframe|object|embed)[\s\S]*?(?:<\/\w+>|\s*\/?\s*>)/gi, '');
  sanitized = sanitized.replace(/<style[\s\S]*?<\/style>/gi, '');
  return sanitized;
}

let _dompurifyUriHookInstalled = false;

function ensureDompurifyUriHook() {
  if (_dompurifyUriHookInstalled || typeof DOMPurify === 'undefined') return;
  DOMPurify.addHook('uponSanitizeAttribute', (node, data) => {
    if (data.attrName !== 'href' && data.attrName !== 'src') return;
    const forImage = data.attrName === 'src' || node.tagName === 'IMG';
    if (!isAllowedUri(data.attrValue, { forImage })) {
      data.attrValue = '';
      data.keepAttr = false;
    }
  });
  _dompurifyUriHookInstalled = true;
}

function sanitizeHtml(html) {
  if (!html || typeof html !== 'string') return html;
  if (typeof DOMPurify !== 'undefined' && DOMPurify.sanitize) {
    ensureDompurifyUriHook();
    return DOMPurify.sanitize(html, {
      ALLOWED_TAGS: [
        'a',
        'blockquote',
        'br',
        'code',
        'del',
        'em',
        'h1',
        'h2',
        'h3',
        'h4',
        'h5',
        'h6',
        'hr',
        'img',
        'li',
        'ol',
        'p',
        'pre',
        'strong',
        'table',
        'tbody',
        'td',
        'th',
        'thead',
        'tr',
        'ul',
      ],
      ALLOWED_ATTR: ['href', 'src', 'alt', 'class', 'target', 'rel', 'loading'],
      ALLOW_DATA_ATTR: false,
    });
  }
  return sanitizeHtmlLegacy(html);
}

const markdownRenderer = typeof window.markdownit === 'function'
  ? window.markdownit({
    html: false,
    breaks: true,
    linkify: false,
    typographer: false,
  })
  : null;

if (markdownRenderer) {
  const defaultLinkOpen = markdownRenderer.renderer.rules.link_open
    || ((tokens, index, options, env, self) => self.renderToken(tokens, index, options));
  markdownRenderer.renderer.rules.link_open = (tokens, index, options, env, self) => {
    tokens[index].attrSet('target', '_blank');
    tokens[index].attrSet('rel', 'noopener noreferrer');
    return defaultLinkOpen(tokens, index, options, env, self);
  };
}

function escapeHtmlFallback(value) {
  return String(value).replace(/[&<>"']/g, (char) => ({
    '&': '&amp;', '<': '&lt;', '>': '&gt;', '"': '&quot;', "'": '&#39;',
  })[char]);
}

function formatMarkdown(text) {
  const source = String(text || '');
  if (!markdownRenderer) return `<p>${escapeHtmlFallback(source)}</p>`;
  return sanitizeHtml(markdownRenderer.render(source));
}

const CODE_COPY_ICON =
  '<svg viewBox="0 0 24 24" width="14" height="14" fill="none" stroke="currentColor" stroke-width="2" aria-hidden="true"><rect x="9" y="9" width="13" height="13" rx="2" ry="2"/><path d="M5 15H4a2 2 0 0 1-2-2V4a2 2 0 0 1 2-2h9a2 2 0 0 1 2 2v1"/></svg>';

const CODE_CHECK_ICON =
  '<svg viewBox="0 0 24 24" width="14" height="14" fill="none" stroke="currentColor" stroke-width="2.5" aria-hidden="true"><polyline points="20 6 9 17 4 12"/></svg>';

function extractPreCode(pre) {
  const codeEl = pre.querySelector('code');
  if (codeEl) return (codeEl.textContent || '').trim();
  const clone = pre.cloneNode(true);
  clone.querySelectorAll('.code-copy-btn').forEach((el) => el.remove());
  return (clone.textContent || '').trim();
}

function flashCodeCopySuccess(btn) {
  if (!btn) return;
  clearTimeout(btn._copyFlashTimer);
  const prev = {
    html: btn.innerHTML,
    title: btn.title,
    label: btn.getAttribute('aria-label'),
  };
  btn.classList.add('is-copied');
  btn.innerHTML = CODE_CHECK_ICON;
  btn.title = 'Скопировано';
  btn.setAttribute('aria-label', 'Скопировано');
  btn._copyFlashTimer = setTimeout(() => {
    btn.classList.remove('is-copied');
    btn.innerHTML = prev.html;
    btn.title = prev.title;
    if (prev.label) btn.setAttribute('aria-label', prev.label);
    else btn.removeAttribute('aria-label');
    btn._copyFlashTimer = null;
  }, 1600);
}

function enhanceCodeCopyButtons(root) {
  if (!root) return;
  root.querySelectorAll('pre').forEach((pre) => {
    if (pre.querySelector('.code-copy-btn')) return;
    const btn = document.createElement('button');
    btn.type = 'button';
    btn.className = 'code-copy-btn';
    btn.title = 'Копировать код';
    btn.setAttribute('aria-label', 'Копировать код');
    btn.innerHTML = CODE_COPY_ICON;
    btn.addEventListener('click', async (e) => {
      e.stopPropagation();
      e.preventDefault();
      const code = extractPreCode(pre);
      if (!code) {
        if (window.WebChatToast) window.WebChatToast.show('Нет кода для копирования', 'error');
        return;
      }
      const ok = await window.copyTextToClipboard(code);
      if (ok) {
        flashCodeCopySuccess(btn);
      } else if (window.WebChatToast) {
        window.WebChatToast.show('Не удалось скопировать код', 'error');
      }
    });
    pre.classList.add('has-copy-btn');
    pre.appendChild(btn);
  });
}

window.isAllowedUri = isAllowedUri;
window.sanitizeHtml = sanitizeHtml;
window.sanitizeHtmlLegacy = sanitizeHtmlLegacy;
window.formatMarkdown = formatMarkdown;
window.enhanceCodeCopyButtons = enhanceCodeCopyButtons;
