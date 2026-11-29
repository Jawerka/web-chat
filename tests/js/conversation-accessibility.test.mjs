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

test('new chat reuses an existing empty conversation', async () => {
  const conversations = await loadConversationModule();
  let selected = null;
  let created = false;
  const app = {
    conversations: [
      { id: 'used', message_count: 2 },
      { id: 'empty', message_count: 0 },
    ],
    async selectConversation(id) { selected = id; },
    async api(path) {
      if (path === '/api/conversations') return this.conversations;
      created = true;
      throw new Error('unexpected POST');
    },
  };
  const result = await conversations.create(app);
  assert.equal(result.id, 'empty');
  assert.equal(selected, 'empty');
  assert.equal(created, false);
});
