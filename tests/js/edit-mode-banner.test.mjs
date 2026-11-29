import assert from 'node:assert/strict';
import { readFileSync } from 'node:fs';
import { test } from 'node:test';

const root = new URL('../../', import.meta.url);
const template = readFileSync(new URL('templates/chat.html', root), 'utf8');
const chat = readFileSync(new URL('static/js/chat.js', root), 'utf8');
const messages = readFileSync(new URL('static/js/chat-messages.js', root), 'utf8');
const composerCss = readFileSync(new URL('static/css/chat-composer.css', root), 'utf8');

test('edit mode has a visible label, cancel action, and Escape cancellation', () => {
  assert.match(template, /id="edit-mode-banner"[^>]*role="status"/);
  assert.match(template, /id="edit-mode-cancel">Отмена<\/button>/);
  assert.match(chat, /editModeCancel\?\.addEventListener\('click', \(\) => \{\s*this\._cancelMessageEdit\(\)/);
  assert.match(chat, /if \(this\.editingMessageId\)\s*\{\s*this\._cancelMessageEdit\(\)/);
  assert.match(messages, /editModeBanner\.classList\.remove\('hidden'\)/);
  assert.match(composerCss, /\.edit-mode-cancel:focus-visible/);
});
