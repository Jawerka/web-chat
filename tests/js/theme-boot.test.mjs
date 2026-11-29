import assert from 'node:assert/strict';
import { readFileSync } from 'node:fs';
import { test } from 'node:test';
import vm from 'node:vm';

const root = new URL('../../', import.meta.url);
const tokens = readFileSync(new URL('static/css/tokens.css', root), 'utf8');
const bootSource = readFileSync(new URL('static/js/theme-boot.js', root), 'utf8');
const chatLayout = readFileSync(new URL('static/css/chat-layout.css', root), 'utf8');
const chatSidebar = readFileSync(new URL('static/css/chat-sidebar.css', root), 'utf8');
const chatComposer = readFileSync(new URL('static/css/chat-composer.css', root), 'utf8');
const chatTemplate = readFileSync(new URL('templates/chat.html', root), 'utf8');

function luminance(hex) {
  const rgb = [1, 3, 5].map((i) => parseInt(hex.slice(i, i + 2), 16) / 255);
  const [r, g, b] = rgb.map((v) => (v <= 0.04045 ? v / 12.92 : ((v + 0.055) / 1.055) ** 2.4));
  return 0.2126 * r + 0.7152 * g + 0.0722 * b;
}

function contrast(a, b) {
  const [light, dark] = [luminance(a), luminance(b)].sort((x, y) => y - x);
  return (light + 0.05) / (dark + 0.05);
}

function variable(block, name) {
  const value = block.match(new RegExp('--' + name + ':\\s*(#[\\da-f]{6})', 'i'))?.[1];
  assert.ok(value, 'missing --' + name);
  return value;
}

test('semantic button text colors meet WCAG AA in light and dark themes', () => {
  const light = tokens.match(/:root\s*\{([\s\S]*?)\n\}/)?.[1];
  const dark = tokens.match(/body\.dark-theme\s*\{([\s\S]*?)\n\}/)?.[1];
  assert.ok(light && dark);
  const gradientEnd = chatLayout.match(/--gradient-primary-end:\s*(#[\da-f]{6})/i)?.[1];
  assert.ok(gradientEnd);
  for (const [surface, foreground] of [
    [variable(light, 'color-primary'), variable(light, 'color-on-primary')],
    [gradientEnd, variable(light, 'color-on-primary')],
    [variable(dark, 'color-primary'), variable(dark, 'color-on-primary')],
    [variable(light, 'color-success'), variable(light, 'color-on-success')],
    [variable(light, 'color-danger'), variable(light, 'color-on-danger')],
  ]) {
    assert.ok(contrast(surface, foreground) >= 4.5, surface + ' / ' + foreground + ' contrast is below 4.5:1');
  }
});

test('system theme follows the OS until an explicit preference is applied', () => {
  let prefersDark = true;
  let mediaChange;
  const classes = new Set();
  const classList = {
    toggle(name, enabled) {
      if (enabled) classes.add(name);
      else classes.delete(name);
    },
  };
  const document = {
    currentScript: { getAttribute: () => 'chat' },
    documentElement: { classList, dataset: {} },
    body: { classList },
    addEventListener() {},
  };
  const localStorage = { getItem: () => null };
  const window = {
    addEventListener() {},
    matchMedia: () => ({
      get matches() { return prefersDark; },
      addEventListener: (_name, listener) => { mediaChange = listener; },
    }),
  };
  vm.runInNewContext(bootSource, { document, localStorage, window });
  assert.equal(document.documentElement.dataset.themePreference, 'system');
  assert.ok(classes.has('dark-theme'));

  prefersDark = false;
  mediaChange();
  assert.ok(!classes.has('dark-theme'));

  window.WebChatThemeBoot?.applyTheme('dark');
});

test('chat styles use semantic tokens and keep sidebar actions touch-sized', () => {
  assert.doesNotMatch(chatLayout, /--(?:bg|surface|text-secondary|primary|danger|success):\s*var\(--color-/);
  assert.doesNotMatch(chatLayout, /--shadow-composer\s*:/);
  assert.match(chatSidebar, /\.floating-settings \.icon-btn\.small\.floating\s*\{[^}]*width:\s*40px;[^}]*height:\s*40px;/s);
  assert.doesNotMatch(chatSidebar, /\.floating-settings:hover,[\s\S]*?scale\(1\.02\)/);
  assert.doesNotMatch(chatComposer, /\.btn-send:hover:not\(:disabled\)\s*\{[^}]*scale\(/s);
  assert.match(chatTemplate, /id="sidebar-more-btn"[\s\S]*?id="sidebar-more-menu"/);
  assert.match(chatTemplate, /href="\/gallery\/uploads" class="icon-btn small floating"[^>]*aria-label="Галерея загрузок"/);
  assert.doesNotMatch(chatTemplate, /href="\/gallery\/uploads" role="menuitem"/);
  assert.match(tokens, /--type-body-size:\s*1rem/);
  assert.match(chatLayout, /html\s*\{[^}]*font-size:\s*var\(--font-size,\s*14px\)/s);
  assert.doesNotMatch(chatComposer, /\.modal(?:[-.:\s{])/);
});
