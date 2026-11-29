/**
 * Ранний bootstrap темы (anti-FOUC). Без изменения CSS-переменных.
 * data-theme-mode: chat | gallery | login
 */
(function () {
  'use strict';

  const STORAGE_KEY = 'webchat_theme';
  const script = document.currentScript;
  const mode = (script && script.getAttribute('data-theme-mode')) || 'chat';
  const metaThemeId = script && script.getAttribute('data-meta-theme-color-id');
  const META_COLORS = { light: '#f0f2f5', dark: '#0f1419' };

  function resolveMode() {
    const stored = localStorage.getItem(STORAGE_KEY);
    return ['light', 'dark', 'system'].includes(stored) ? stored : 'system';
  }

  function resolveDark() {
    const preference = resolveMode();
    return preference === 'dark'
      || (preference === 'system' && window.matchMedia('(prefers-color-scheme: dark)').matches);
  }

  function applyHtml(dark) {
    document.documentElement.classList.toggle('dark-theme', dark);
    if (mode === 'gallery') {
      document.documentElement.classList.toggle('gallery-dark', dark);
    } else if (mode === 'login') {
      document.documentElement.classList.toggle('login-dark', dark);
      if (metaThemeId) {
        const meta = document.getElementById(metaThemeId);
        if (meta) {
          meta.setAttribute('content', dark ? META_COLORS.dark : META_COLORS.light);
        }
      }
    }
  }

  function applyBody(dark) {
    if (document.body) {
      document.body.classList.toggle('dark-theme', dark);
    }
  }

  function applyTheme(preference = resolveMode()) {
    const modePreference = typeof preference === 'boolean' ? (preference ? 'dark' : 'light') : preference;
    const dark = modePreference === 'dark'
      || (modePreference === 'system' && window.matchMedia('(prefers-color-scheme: dark)').matches);
    applyHtml(dark);
    applyBody(dark);
    document.documentElement.dataset.themePreference = modePreference;
  }

  function boot() {
    applyTheme(resolveMode());
  }

  boot();

  if (!document.body) {
    document.addEventListener('DOMContentLoaded', () => applyBody(resolveDark()));
  }

  window.addEventListener('storage', (e) => {
    if (e.key !== STORAGE_KEY) return;
    applyTheme(resolveMode());
  });
  window.matchMedia('(prefers-color-scheme: dark)').addEventListener?.('change', () => {
    if (resolveMode() === 'system') applyTheme('system');
  });

  window.WebChatThemeBoot = {
    STORAGE_KEY,
    resolveMode,
    resolveDark,
    applyTheme,
    mode,
  };
})();
