import assert from 'node:assert/strict';
import {readFileSync} from 'node:fs';
import test from 'node:test';
import vm from 'node:vm';

function loadConversations() {
  const window = {};
  const context = {
    window,
    WebChatDateTime: {formatDateTime: () => '', formatDateGroup: () => ''},
    WebChatComposer: {clearDraft() {}},
    WebChatPresets: {getLastUsedPresetId: () => 9},
    escapeAttr: value => String(value),
    escapeHtml: value => String(value),
    setTimeout,
    clearTimeout,
  };
  const source = readFileSync(
    new URL('../../static/js/chat-conversations.js', import.meta.url),
    'utf8',
  );
  vm.runInNewContext(source, context);
  return window.WebChatConversations;
}

function createApp({currentConvId = null, conversations = [], details = {}, failAt = null} = {}) {
  const calls = [];
  const selected = [];
  const errors = [];
  let focused = 0;
  let closed = 0;
  let created = 0;
  const app = {
    currentConvId,
    conversations,
    currentConv: currentConvId ? {id: currentConvId} : null,
    $: {userInput: {focus() { focused++; }}},
    async api(path, options = {}) {
      calls.push({path, options});
      if (path === failAt) throw new Error('api failed');
      if (path === '/api/conversations' && options.method === 'POST') {
        created++;
        return {id: `new-id-${created}`, title: 'Новая беседа', message_count: 0};
      }
      const id = path.split('/').at(-1);
      return details[id];
    },
    async selectConversation(id, options) { selected.push({id, options}); },
    renderConvList() {},
    closeSidebar() { closed++; },
    showError(message) { errors.push(message); },
  };
  return {app, calls, selected, errors, focused: () => focused, closed: () => closed};
}

test('current empty conversation gives visible feedback without reopening it', async () => {
  const {app, calls, selected, focused, closed} = createApp({
    currentConvId: 'current',
    conversations: [{id: 'current', message_count: 0}],
    details: {current: {id: 'current', message_count: 0}},
  });
  const result = await loadConversations().create(app);
  assert.equal(result.id, 'current');
  assert.deepEqual(calls.map(call => call.path), ['/api/conversations/current']);
  assert.equal(selected.length, 0);
  assert.equal(focused(), 1);
  assert.equal(closed(), 1);
});

test('another empty conversation is never reused', async () => {
  const {app, calls, selected} = createApp({
    currentConvId: 'active',
    conversations: [{id: 'stale', message_count: 0}],
    details: {
      active: {id: 'active', message_count: 3},
      stale: {id: 'stale', message_count: 7},
    },
  });
  const created = await loadConversations().create(app);
  assert.deepEqual(calls.map(call => call.path), [
    '/api/conversations/active',
    '/api/conversations',
  ]);
  assert.equal(created.id, 'new-id-1');
  assert.equal(selected.at(-1).id, 'new-id-1');
  assert.equal(selected.at(-1).options.prefetchedConversation.id, 'new-id-1');
});

test('repeated clicks from a non-empty conversation create different conversations', async () => {
  const {app, calls, selected} = createApp({
    currentConvId: 'active',
    conversations: [{id: 'old-empty', message_count: 0}],
    details: {
      active: {id: 'active', message_count: 2},
      'old-empty': {id: 'old-empty', message_count: 0},
    },
  });
  const module = loadConversations();
  const first = await module.create(app);
  const second = await module.create(app);
  assert.deepEqual(calls.map(call => call.path), [
    '/api/conversations/active',
    '/api/conversations',
    '/api/conversations/active',
    '/api/conversations',
  ]);
  assert.equal(first.id, 'new-id-1');
  assert.equal(second.id, 'new-id-2');
  assert.notEqual(first.id, second.id);
  assert.deepEqual(selected.map(item => item.id), ['new-id-1', 'new-id-2']);
});

test('API failures are visible instead of becoming an unhandled rejection', async () => {
  const {app, errors} = createApp({
    currentConvId: 'active',
    failAt: '/api/conversations/active',
  });
  assert.equal(await loadConversations().create(app), null);
  assert.deepEqual(errors, ['api failed']);
});
