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

test('txt2img slot count respects the public per-turn image budget', () => {
  const app = appContext();
  app.config = {max_generated_images_per_turn: 8};
  app.streamEl = {querySelector: () => ({})};
  app.streamImagesEl = {querySelector: () => null, querySelectorAll: () => ({length: 0})};
  app._setStatusPreview = () => {};
  app._ensureStreamTarget = () => true;
  app._refreshGenerationSlot = () => {};
  app._setUiActivityStage = () => {};
  app.showProgress = () => {};
  app._scheduleScrollToBottom = () => {};
  app.onToolStart('generate_image', {count: 50, width: 1024, height: 1024});
  assert.equal(app._generationExpectedCount, 8);
});

test('completed frames keep the current generation slot and its preview', () => {
  const app = appContext();
  const slot = {className: 'message-generation-slot'};
  let refreshes = 0;
  app.streamEl = {dataset: {}, querySelector: () => null};
  app.streamRow = null;
  app.streamImagesEl = {children: [slot]};
  app._ensureStreamTarget = () => true;
  app._appendImagesToGrid = () => { app.streamImagesEl.children.push({}); return 1; };
  app._refreshGenerationSlot = () => { refreshes++; };
  app._syncGenerationResults = () => {};
  app._syncAssistantLayoutClasses = () => {};
  app._scheduleScrollToBottom = () => {};
  app._generationResumeActive = false;
  app.streaming = true;
  app._setStatusPreview = () => assert.fail('status preview should not be cleared between frames');

  app.onImages(['/media/asset/next']);

  assert.equal(app.streamImagesEl.children[0], slot);
  assert.equal(refreshes, 1);
});

test('slot preview clears the old status preview after resume', () => {
  const app = appContext();
  const img = {hidden: true};
  const status = {};
  app.streamImagesEl = {querySelector: () => img};
  app.streamEl = {querySelector: () => status};
  let cleared = false;
  app._setStatusPreview = (target, url) => { cleared = target === status && url === null; };
  assert.equal(app._setGenerationSlotPreview('frame'), true);
  assert.equal(img.src, 'frame');
  assert.equal(img.hidden, false);
  assert.equal(cleared, true);
});

test('generation preview and results share a stable square grid', () => {
  const css = source('static/css/chat-messages.css');
  assert.match(css, /#chat-messages \.chat-message\.assistant \.message-images\s*\{\s*display: grid/);
  assert.match(css, /#chat-messages \.message-generation-slot \{ order: 1/);
  assert.match(css, /\.message-images > \.message-generation-slot\s*\{[^}]*aspect-ratio: 1/);
  assert.match(css, /:has\(\.message-generation-slot\) \.message-status-preview-wrap\s*\{\s*display: none/);
});

test('generation hides redundant details while preserving error labels', () => {
  const css = source('static/css/chat-messages.css');
  assert.match(css, /\.message-status\[data-stage="sd_render"\] \.message-status-detail/);
  assert.match(css, /\.message-status \.message-status-results/);
  assert.match(css, /\.message-generation-slot:not\(\.is-error\) \.message-generation-slot-label\s*\{\s*display: none/);
});

test('standalone status preview stays hidden even without a generation slot', () => {
  const css = source('static/css/chat-messages.css');
  assert.match(css, /#chat-messages \.chat-message\.assistant \.message-status-preview-wrap\s*\{\s*display: none;/);
});

test('progress updates never reparent the animated status', () => {
  const js = source('static/js/chat.js');
  const progress = js.slice(js.indexOf('  showProgress('), js.indexOf('  _syncGenerationResults()'));
  assert.doesNotMatch(progress, /prepend\(status\)|appendChild\(status\)|replaceChildren|innerHTML/);
  const css = source('static/css/chat-messages.css');
  const stable = css.match(/#chat-messages \.chat-message\.assistant\s*\{[^}]+\}/)?.[0] || '';
  assert.match(stable, /transition: none/);
  assert.match(stable, /padding: var\(--space-4\)/);
});

test('preview falls back to the status when a resumed turn has no slot', () => {
  const app = appContext();
  let shown;
  app._ensureStreamTarget = () => true;
  app.streamEl = {offsetHeight: 10};
  app.streamImagesEl = {querySelector: () => null};
  app._setUiActivityStage = () => {};
  app.showProgress = (_label, options) => { shown = options; };
  app._scheduleScrollToBottomIfStreamGrew = () => {};

  app.onProgress({stage: 'sd_render', preview: 'data:image/webp;base64,frame'});

  assert.equal(shown.preview, 'data:image/webp;base64,frame');
});

test('preview is cleared when the sampler step resets for the next frame', () => {
  const app = appContext();
  const slot = {};
  let cleared = 0;
  app._ensureStreamTarget = () => true;
  app.streamEl = {offsetHeight: 10};
  app.streamImagesEl = {querySelector: () => slot, querySelectorAll: () => ({length: 1})};
  app._generationExpectedCount = 4;
  app._generationStartImageCount = 0;
  app._generationLastProgressStep = 18;
  app._generationLastProgressPercent = 80;
  app._setUiActivityStage = () => {};
  app._clearGenerationSlotPreview = () => { cleared++; };
  app._setGenerationSlotPreview = () => true;
  app.showProgress = () => {};
  app._scheduleScrollToBottomIfStreamGrew = () => {};

  app.onProgress({stage: 'sd_render', detail: 'шаг 1/20', percent: 5, preview: 'next'});

  assert.equal(cleared, 1);
});

test('user message gradient keeps readable white text in both themes', () => {
  const css = source('static/css/chat-messages.css');
  const tokens = source('static/css/tokens.css');
  const layout = source('static/css/chat-layout.css');
  const light = css.match(/\.chat-message\.user\s*\{([^}]+)\}/)?.[1] || '';
  const dark = css.match(/body\.dark-theme \.chat-message\.user\s*\{([^}]+)\}/)?.[1] || '';
  const contrast = hex => {
    const channels = hex.match(/[0-9a-f]{2}/gi).map(value => parseInt(value, 16) / 255);
    const luminance = channels.map(value => value <= 0.04045
      ? value / 12.92
      : ((value + 0.055) / 1.055) ** 2.4);
    return 1.05 / (luminance[0] * 0.2126 + luminance[1] * 0.7152 + luminance[2] * 0.0722 + 0.05);
  };
  const colors = block => [...block.matchAll(/#([\da-f]{6})/gi)].map(match => `#${match[1]}`);
  const token = (source, name) => source.match(new RegExp(`${name}:\\s*(#[\\da-f]{6})`, 'i'))?.[1];
  const lightColors = [token(tokens, '--color-primary'), token(layout, '--gradient-primary-end')];
  assert.match(light, /linear-gradient/);
  assert.ok(lightColors.every(color => color && contrast(color) >= 4.5));
  assert.ok(colors(dark).length >= 2, 'dark theme should override the too-light primary gradient');
  assert.ok(colors(dark).every(color => contrast(color) >= 4.5));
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
