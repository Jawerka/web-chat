import assert from 'node:assert/strict';
import { readFile } from 'node:fs/promises';
import test from 'node:test';
import vm from 'node:vm';

async function loadConversationModule() {
  const window = {
    WebChatConvTitleFormat: { formatConvTitleForList: (title) => title },
  };
  const context = {
    window,
    WebChatDateTime: { formatDateTime: () => 'сегодня' },
    WebChatPresets: { getLastUsedPresetId: () => null },
    escapeAttr: (value) => String(value),
    escapeHtml: (value) => String(value),
    setTimeout,
    clearTimeout,
  };
  const source = await readFile(
    new URL('../../static/js/chat-conversations.js', import.meta.url),
    'utf8',
  );
  vm.runInNewContext(source, context);
  return window.WebChatConversations;
}

test('conversation title is a keyboard-operable button with current-page state', async () => {
  const conversations = await loadConversationModule();
  const html = conversations.renderConvItem(
    { id: 'active-id', title: 'Текущая беседа', updated_at: '2026-11-28' },
    { currentConvId: 'active-id' },
  );
  assert.match(html, /<button type="button" class="conv-item-title"[^>]*aria-current="page">/);
  assert.match(html, /Меню ⋯ — переименовать/);
});

test('new chat creates instead of reusing another empty conversation', async () => {
  const conversations = await loadConversationModule();
  let selected = null;
  let created = false;
  const calls = [];
  const app = {
    currentConvId: 'used',
    conversations: [
      { id: 'used', message_count: 2 },
      { id: 'empty', message_count: 0 },
    ],
    async selectConversation(id) { selected = id; },
    async api(path, options = {}) {
      calls.push(path);
      if (path === '/api/conversations/used') {
        return { id: 'used', message_count: 2, in_progress: false };
      }
      if (path === '/api/conversations' && options.method === 'POST') {
        created = true;
        return { id: 'new', title: 'Новая беседа', message_count: 0 };
      }
      throw new Error(`unexpected request: ${path}`);
    },
    showError(message) { throw new Error(message); },
  };
  const result = await conversations.create(app);
  assert.equal(result.id, 'new');
  assert.equal(selected, 'new');
  assert.equal(created, true);
  assert.deepEqual(calls, ['/api/conversations/used', '/api/conversations']);
});
