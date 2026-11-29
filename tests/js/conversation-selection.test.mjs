import assert from 'node:assert/strict';
import { readFileSync } from 'node:fs';
import test from 'node:test';
import vm from 'node:vm';
const source = path => readFileSync(new URL('../../' + path, import.meta.url), 'utf8');
test('late conversation metadata cannot replace a newly selected chat', async () => {
  const context = vm.createContext({ document: { addEventListener() {} }, window: {}, WebSocket: { OPEN: 1, CONNECTING: 0 }, localStorage: { setItem() {} } });
  vm.runInContext(source('static/js/chat/constants.js'), context);
  vm.runInContext(source('static/js/chat.js') + '\nglobalThis.App = ChatApp;', context);
  const app = Object.create(context.App.prototype);
  ['_setSidebarTab', '_cancelPendingDelete', '_cancelPendingMessageDelete', '_closeConvSearchPanel', 'disconnectSocket', '_beginConvSwitchOverlay', '_endConvSwitchOverlay'].forEach(name => app[name] = () => {});
  let resolve;
  app._fetchConversationMeta = () => new Promise(done => { resolve = done; });
  const pending = app.selectConversation('old');
  app.currentConvId = 'new';
  app.currentConv = { id: 'new' };
  resolve({ id: 'old' });
  await pending;
  assert.equal(app.currentConv.id, 'new');
});
test('late history response cannot render into another conversation', async () => {
  const context = vm.createContext({ document: {}, window: {}, WebChatScroll: { chatHistoryScrollEl: () => null } });
  vm.runInContext(source('static/js/chat-messages.js'), context);
  let resolve;
  const app = { currentConvId: 'old', streaming: true, api: () => new Promise(done => { resolve = done; }) };
  const pending = context.window.WebChatMessages.load(app);
  app.currentConvId = 'new';
  resolve([{ id: 'old-message' }]);
  await pending; // No rendering methods exist: calling one would fail this test.
  assert.equal(app.currentConvId, 'new');
});
