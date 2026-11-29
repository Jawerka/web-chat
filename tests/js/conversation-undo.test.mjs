import assert from 'node:assert/strict';
import { readFile } from 'node:fs/promises';
import test from 'node:test';
import vm from 'node:vm';

class FakeList {
  constructor() {
    this.classList = { toggle() {} };
    this.innerHTML = '';
  }

  querySelector() { return null; }
  querySelectorAll() { return []; }
  appendChild() {}
  insertAdjacentHTML() {}
}

test('conversation deletion toast restores the soft-deleted conversation', async () => {
  let toast;
  const window = {
    WebChatConvTitleFormat: { formatConvTitleForList: (title) => title },
    WebChatToast: {
      show(message, kind, duration, action) { toast = { message, kind, duration, action }; },
    },
  };
  const context = {
    window,
    WebChatDateTime: {
      formatDateTime: () => 'сегодня',
      formatDateGroup: () => 'Сегодня',
    },
    WebChatComposer: { clearDraft() {} },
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
  const conversations = window.WebChatConversations;
  const conversation = {
    id: 'deleted-id',
    title: 'Беседа',
    updated_at: '2026-11-28T00:00:00Z',
    message_count: 1,
  };
  let active = [conversation, { id: 'other', title: 'Другой чат', updated_at: '2026-11-27T00:00:00Z' }];
  let trashed = [];
  const app = {
    conversations: [...active],
    trashConversations: [],
    currentConvId: null,
    _deletingConvIds: new Set(),
    $: { convList: new FakeList(), convEmpty: new FakeList() },
    _clearScrollPosition() {},
    log: { info() {}, warn() {} },
    showError(message) { throw new Error(message); },
    async api(path, options = {}) {
      if (options.method === 'DELETE' && path === '/api/conversations/deleted-id') {
        trashed.push(conversation);
        active = active.filter((item) => item.id !== conversation.id);
        return {};
      }
      if (options.method === 'POST' && path === '/api/conversations/deleted-id/restore') {
        trashed = trashed.filter((item) => item.id !== conversation.id);
        active.push(conversation);
        return conversation;
      }
      if (path === '/api/conversations/trash') return [...trashed];
      if (path === '/api/conversations') return [...active];
      throw new Error(`Unexpected API call: ${options.method || 'GET'} ${path}`);
    },
    async selectConversation() {},
    closeSidebar() {},
  };

  await conversations.executeDeleteConversation(app, conversation.id);
  assert.deepEqual(app.conversations.map((item) => item.id), ['other']);
  assert.equal(toast.message, 'Беседа перемещена в корзину');
  assert.equal(toast.action.label, 'Отменить');

  await toast.action.onClick();
  assert.deepEqual(app.conversations.map((item) => item.id).sort(), ['deleted-id', 'other']);
  assert.equal(app.trashConversations.length, 0);
});
