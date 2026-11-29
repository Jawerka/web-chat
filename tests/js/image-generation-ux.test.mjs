import assert from 'node:assert/strict';
import {readFileSync} from 'node:fs';
import test from 'node:test';
import vm from 'node:vm';

const source = path => readFileSync(new URL('../../' + path, import.meta.url), 'utf8');
function classes(...initial) {
  const values = new Set(initial);
  return {
    add: value => values.add(value), remove: value => values.delete(value),
    contains: value => values.has(value),
    toggle(value, enabled) { if (enabled) values.add(value); else values.delete(value); },
  };
}
function appContext() {
  const ctx = vm.createContext({document: {addEventListener() {}}, window: {}, console});
  vm.runInContext(source('static/js/chat/constants.js'), ctx);
  vm.runInContext(source('static/js/chat.js') + '\nglobalThis.App = ChatApp;', ctx);
  return Object.create(ctx.App.prototype);
}

test('clearing preview invalidates an already decoding old frame', async () => {
  const app = appContext();
  let finishDecode;
  const wrap = {dataset: {}, style: {removeProperty() {}}, classList: classes(), setAttribute() {}};
  const images = [0, 1].map(() => ({
    classList: classes(), setAttribute() {}, getAttribute() { return this.src; },
    removeAttribute() { this.src = undefined; },
    decode: () => new Promise(resolve => { finishDecode = resolve; }),
  }));
  const bubble = {classList: classes()};
  const status = {classList: classes(), closest: () => bubble};
  app._ensureStatusPreviewNodes = () => ({wrap, images});
  app._scheduleScrollToBottom = () => {};
  app._setStatusPreview(status, 'old-preview');
  const pending = images[1].onload();
  app._setStatusPreview(status, null);
  finishDecode();
  await pending;
  assert.equal(wrap.classList.contains('hidden'), true);
  assert.equal(status.classList.contains('has-preview'), false);
  assert.equal(images[1].classList.contains('is-active'), false);
  assert.equal(images[1].src, undefined);
});

test('new SD tool clears previous preview and follows only if already following', () => {
  const app = appContext();
  let resets = 0;
  app.streamEl = {querySelector: () => ({})};
  app._setStatusPreview = () => { resets++; };
  app._ensureStreamTarget = () => true;
  app._setUiActivityStage = () => {};
  app.showProgress = () => {};
  app._scheduleScrollToBottom = () => {};
  app._scrollStuckToBottom = false;
  app.onToolStart('generate_image');
  assert.equal(resets, 1);
  assert.equal(app._generationFollow, false);
  app._scrollStuckToBottom = true;
  app.onToolStart('img2img');
  assert.equal(app._generationFollow, true);
});

test('txt2img tool start reserves the requested number of image slots', () => {
  const app = appContext();
  app.streamEl = {querySelector: () => ({})};
  app.streamImagesEl = {
    querySelector: () => null,
    querySelectorAll: () => ({length: 0}),
  };
  app._setStatusPreview = () => {};
  app._ensureStreamTarget = () => true;
  app._refreshGenerationSlot = () => {};
  app._setUiActivityStage = () => {};
  app.showProgress = () => {};
  app._scheduleScrollToBottom = () => {};
  app.onToolStart('generate_image', {count: 4, width: 1536, height: 1024});
  assert.equal(app._generationExpectedCount, 4);
  assert.equal(app._generationAspectRatio, 1.5);
});

test('attaching a DB image sends the current composer draft ID', async () => {
  const ctx = vm.createContext({
    document: {addEventListener() {}},
    window: {},
    console,
  });
  vm.runInContext(source('static/js/chat/constants.js'), ctx);
  vm.runInContext(source('static/js/chat.js') + '\nglobalThis.App = ChatApp;', ctx);
  const app = Object.create(ctx.App.prototype);
  let request;
  const appRef = app;
  ctx.mediaFullUrl = value => value;
  ctx.parseMediaGalleryTarget = () => ({source: 'db', id: 'asset-42'});
  ctx.WebChatMessages = {imageUrlKey: value => value};
  ctx.WebChatComposer = {
    getDraftId(value) {
      assert.equal(value, appRef);
      return 'draft-42';
    },
    renderAttachmentChip() {},
    saveDraft() {},
  };
  ctx.fetch = async (url, options) => {
    request = {url, options};
    return {ok: true, json: async () => ({attachments: [{id: 'attachment-42'}]})};
  };
  app.currentConvId = 'conversation-42';
  app.pendingAttachments = [];
  app.$ = {
    chatMessages: {querySelectorAll: () => []},
    attachmentStrip: {classList: {remove() {}}},
    userInput: {focus() {}},
  };
  app._offerImg2imgPreset = () => {};
  app.showError = message => assert.fail(message);

  await app.attachImageUrlToComposer('/media/asset/asset-42');

  assert.equal(request.url, '/api/upload/from-asset');
  assert.equal(JSON.parse(request.options.body).draft_id, 'draft-42');
  assert.equal(JSON.parse(request.options.body).asset_id, 'asset-42');
  assert.equal(app.pendingAttachments[0].id, 'attachment-42');
});

test('SD progress combines frame count and step detail and puts preview in the slot', () => {
  const app = appContext();
  let shown;
  app._ensureStreamTarget = () => true;
  app.streamEl = {offsetHeight: 100};
  app.streamImagesEl = {
    querySelector: () => ({}),
    querySelectorAll: () => ({length: 1}),
  };
  app._generationExpectedCount = 4;
  app._generationStartImageCount = 0;
  app._setUiActivityStage = () => {};
  app._setGenerationSlotPreview = () => true;
  app.showProgress = (_label, opts) => { shown = opts; };
  app._scheduleScrollToBottomIfStreamGrew = () => {};
  app.onProgress({stage: 'sd_render', detail: 'шаг 5/20 · ~8 с', preview: 'data:image/webp;base64,x'});
  assert.equal(shown.detail, 'Изображение 2 из 4 · шаг 5/20 · ~8 с');
  assert.equal(shown.preview, null);
});

test('finished SD tool clears preview and shows continuation, not old rendering progress', () => {
  const app = appContext();
  const stages = [];
  let cleared = false;
  app.streamEl = {querySelector: () => ({})};
  app.streamImagesEl = {children: [{}]};
  app.streaming = true;
  app._setStatusPreview = (_status, url) => { cleared = url === null; };
  app.showProgress = (_label, options) => stages.push(options.stage);
  app.onToolDone('generate_image', 'done');
  assert.equal(cleared, true);
  assert.deepEqual(stages, ['llm_thinking']);
});

test('result counter reflects actual unique cards and hides when empty', () => {
  const app = appContext();
  const label = {classList: classes()};
  app.streamEl = {querySelector: () => label};
  app.streamImagesEl = {children: [{}, {}]};
  app._syncGenerationResults();
  assert.equal(label.textContent, 'Готово изображений: 2');
  app.streamImagesEl.children = [];
  app._syncGenerationResults();
  assert.equal(label.classList.contains('hidden'), true);
});

test('explicit generation jump clamps to scroll bounds without enabling bottom follow', () => {
  const el = {scrollTop: 100, scrollHeight: 1000, clientHeight: 500, getBoundingClientRect: () => ({top: 0})};
  // WebChatScroll is resolved in the VM where ChatApp was loaded.
  const ctx = vm.createContext({document: {addEventListener() {}}, window: {}, WebChatScroll: {chatHistoryScrollEl: () => el}});
  vm.runInContext(source('static/js/chat/constants.js'), ctx);
  vm.runInContext(source('static/js/chat.js') + '\nglobalThis.App = ChatApp;', ctx);
  const jump = Object.create(ctx.App.prototype);
  jump._updateScrollBtn = () => {};
  jump._scrollToGeneration({getBoundingClientRect: () => ({top: 800})});
  assert.equal(el.scrollTop, 500);
  assert.equal(jump._scrollStuckToBottom, false);
});

test('manual scroll disables generation follow; matching programmatic scroll does not', () => {
  const el = {scrollTop: 250};
  const ctx = vm.createContext({document: {addEventListener() {}}, window: {},
    WebChatScroll: {chatHistoryScrollEl: () => el}});
  vm.runInContext(source('static/js/chat/constants.js'), ctx);
  vm.runInContext(source('static/js/chat.js') + '\nglobalThis.App = ChatApp;', ctx);
  const app = Object.create(ctx.App.prototype);
  app._generationFollow = true;
  app._generationFollowScrollTop = 250;
  app._updateScrollBtn = () => {};
  app._scheduleScrollPositionSave = () => {};
  app._distanceFromBottom = () => 400;
  app._onChatScroll();
  assert.equal(app._generationFollow, true);
  el.scrollTop = 200;
  app._onChatScroll();
  assert.equal(app._generationFollow, false);
});
