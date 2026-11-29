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

test('mode selection lives beside composer and leaves no top toolbar', () => {
  const html = read('templates/chat.html');
  assert.ok(html.indexOf('id="chat-preset-toolbar"') > html.indexOf('id="user-input"'));
  assert.match(html, /composer-mode-select/);
  assert.doesNotMatch(html, /mode-accessible-select" aria-hidden="true"/);
  const css = read('static/css/chat-composer.css');
  assert.match(css, /\.composer-input-row \.mode-segments\s*\{ display: none/);
});

test('image labels are hidden and generation follows reasoning', () => {
  const css = read('static/css/chat-messages.css');
  assert.doesNotMatch(css, /content: '№'/);
  assert.match(css, /> \.message-reasoning \{ order: -3/);
  assert.match(css, /> \.message-status \{ order: -2/);
});

test('native mode options use the active theme colors', () => {
  const css = read('static/css/chat-composer.css');
  const options = css.match(/\.composer-input-row \.chat-preset-select option\s*\{[^}]+\}/)?.[0] || '';
  assert.match(options, /background-color: var\(--color-surface\)/);
  assert.match(options, /color: var\(--color-text\)/);
  assert.match(css, /\.chat-preset-select \{ color-scheme: inherit;/);
});

test('composer supports inline tools and full-width expanded editing', () => {
  const css = read('static/css/chat-composer.css');
  assert.match(css, /grid-template-areas: "attachments input mode actions"/);
  assert.match(css, /\.composer-input-row\.is-expanded/);
  assert.match(css, /grid-template-areas: "input input input" "attachments mode actions"/);
  assert.match(css, /\.composer-input-wrap \{ grid-area: input; width: 100%/);
  const html = read('templates/chat.html');
  assert.ok(html.indexOf('id="user-input"') < html.indexOf('composer-toolbar composer-toolbar--start'));
});
