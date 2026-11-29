import assert from 'node:assert/strict';
import {readFileSync} from 'node:fs';
import test from 'node:test';

const read = path => readFileSync(new URL(`../../${path}`, import.meta.url), 'utf8');

test('mode toolbar has one accessible label and no redundant title or hint', () => {
  const html = read('templates/chat.html');
  assert.match(html, /id="chat-mode-segments"[^>]*aria-label="Режим"/);
  assert.doesNotMatch(html, /chat-preset-toolbar-label|chat-mode-hint/);
  assert.match(html, /id="img2img-gen-preset-toggle"/);
});

test('mode segments use a transparent primary outline without a card shell', () => {
  const css = read('static/css/chat-layout.css');
  const shell = css.match(/\.chat-preset-toolbar\s*\{[^}]+\}/)?.[0] || '';
  const segments = css.match(/\.mode-segments\s*\{[^}]+\}/)?.[0] || '';
  assert.match(shell, /background:\s*transparent/);
  assert.match(shell, /border:\s*0/);
  assert.doesNotMatch(shell, /backdrop-filter|box-shadow/);
  assert.match(segments, /color-mix\(in srgb, var\(--color-primary\)/);
  assert.match(segments, /box-shadow:/);
  assert.doesNotMatch(read('static/css/chat-composer.css'), /chat-mode-hint|chat-preset-toolbar-label/);
});

test('mobile mode toolbar starts below the fixed chat header', () => {
  const css = read('static/css/chat-composer.css');
  const mobile = css.slice(css.indexOf('@media (max-width: 768px)'));
  const toolbar = mobile.match(/\.chat-preset-toolbar\s*\{[^}]+\}/)?.[0] || '';
  assert.match(toolbar, /margin:\s*calc\(var\(--header-h\) \+ env\(safe-area-inset-top, 0px\) \+ 6px\)/);
});
