import assert from 'node:assert/strict';
import { readFileSync } from 'node:fs';
import test from 'node:test';
import vm from 'node:vm';

const source = readFileSync(
  new URL('../../static/js/chat/streaming-controller.js', import.meta.url),
  'utf8',
);

test('startStreaming creates an awaiting-ack assistant row', () => {
  const rows = [];
  const makeElement = () => ({
    className: '',
    innerHTML: '',
    textContent: '',
    dataset: {},
    classList: { remove() {}, add() {} },
    appendChild(child) { this.child = child; },
    querySelector() { return makeElement(); },
  });
  const window = { TaskNotifications: { unlockAudio: () => Promise.resolve() } };
  const context = {
    window,
    document: { createElement: () => makeElement() },
    WebChatComposer: { syncSendState() {} },
    WebChatMessages: { MESSAGE_STATUS_HTML: '', assistantDisplayText: (text) => text },
  };
  vm.runInNewContext(source, context);

  const app = {
    $: { chatMessages: { appendChild: (row) => rows.push(row) } },
    _setUiActivityStage() {}, showProgress() {}, scrollToBottom() {},
  };
  window.WebChatStreaming.startStreaming(app);

  assert.equal(app._generationSyncEpoch, 1);
  assert.equal(app._awaitingGenerationAck, true);
  assert.equal(app.streaming, true);
  assert.equal(rows.length, 1);
  assert.equal(rows[0].dataset.temp, 'true');
  assert.equal(app.streamRow, rows[0]);
});
