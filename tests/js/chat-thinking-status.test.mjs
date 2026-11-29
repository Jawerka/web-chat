import assert from 'node:assert/strict';
import {readFileSync} from 'node:fs';
import test from 'node:test';
import vm from 'node:vm';

const classes = () => {
  const values = new Set();
  return {
    add: value => values.add(value),
    remove: value => values.delete(value),
    contains: value => values.has(value),
    toggle(value, force) {
      if (force === undefined ? !values.has(value) : force) values.add(value);
      else values.delete(value);
    },
  };
};

class FakeElement {
  constructor(tagName) {
    this.tagName = tagName;
    this.children = [];
    this.classList = classes();
    this.attributes = new Map();
    this.textContent = '';
    this.parentNode = null;
  }
  append(...nodes) {
    for (const node of nodes) {
      node.parentNode = this;
      this.children.push(node);
    }
  }
  prepend(node) {
    node.parentNode = this;
    this.children.unshift(node);
  }
  querySelector(selector) {
    const name = selector.match(/\.([\w-]+)/)?.[1];
    return this.children.find(node => name && node.className === name) || null;
  }
  setAttribute(name, value) { this.attributes.set(name, String(value)); }
  removeAttribute(name) { this.attributes.delete(name); }
  remove() {
    if (!this.parentNode) return;
    this.parentNode.children = this.parentNode.children.filter(node => node !== this);
    this.parentNode = null;
  }
}

function appContext() {
  const ctx = vm.createContext({document: {addEventListener() {}}, window: {}, console});
  vm.runInContext(readFileSync(new URL('../../static/js/chat/constants.js', import.meta.url), 'utf8'), ctx);
  vm.runInContext(readFileSync(new URL('../../static/js/chat.js', import.meta.url), 'utf8') + '\nglobalThis.App = ChatApp;', ctx);
  return Object.create(ctx.App.prototype);
}

test('LLM thinking and typing are silent in the status row and use the reasoning block', () => {
  const app = appContext();
  const status = {classList: classes(), dataset: {}, querySelector: () => null};
  const label = {textContent: ''};
  const streamClasses = classes();
  app.streamEl = {
    classList: streamClasses,
    prepend() {},
    querySelector(selector) {
      if (selector === '.message-status') return status;
      if (selector === '.message-status-text') return label;
      return null;
    },
  };
  const thinkingStates = [];
  app._setStreamThinking = active => thinkingStates.push(active);
  app._setStatusPreview = () => {};
  app._syncBusyWaitingClasses = () => {};
  app._syncGenerationResults = () => {};

  app.showProgress(null, {stage: 'llm_thinking'});
  app.showProgress(null, {stage: 'llm_typing'});
  app.showProgress('Подготовка ответа…', {stage: 'llm_thinking'});

  assert.deepEqual(thinkingStates, [true, false, true]);
  assert.equal(label.textContent, '');
  assert.equal(status.classList.contains('hidden'), true);
});

test('document progress remains visible with its useful label', () => {
  const app = appContext();
  const pill = {classList: classes()};
  const detail = {classList: classes(), textContent: ''};
  const percent = {classList: classes(), textContent: ''};
  const announcement = {textContent: ''};
  const status = {
    classList: classes(),
    dataset: {},
    querySelector(selector) {
      return {
        '.message-status-pill': pill,
        '.message-status-detail': detail,
        '.message-status-percent': percent,
        '.message-status-announcement': announcement,
      }[selector] || null;
    },
  };
  const label = {textContent: ''};
  app.streamEl = {
    offsetHeight: 10,
    classList: classes(),
    prepend() {},
    querySelector(selector) {
      if (selector === '.message-status') return status;
      if (selector === '.message-status-text') return label;
      return null;
    },
  };
  app._setStreamThinking = () => {};
  app._setStatusPreview = () => {};
  app._syncGenerationResults = () => {};
  app._resolveProgressLabel = () => 'Чтение документа…';
  app._scheduleScrollToBottomIfStreamGrew = () => {};

  app.showProgress(null, {stage: 'doc_read'});

  assert.equal(status.classList.contains('hidden'), false);
  assert.equal(label.textContent, 'Чтение документа…');
});

test('reasoning title changes from active to completed and no-reasoning spinner disappears', () => {
  const ctx = vm.createContext({
    document: {createElement: tag => new FakeElement(tag), addEventListener() {}},
    window: {},
  });
  // Use the same real ChatApp methods while supplying a tiny DOM implementation.
  vm.runInContext(readFileSync(new URL('../../static/js/chat/constants.js', import.meta.url), 'utf8'), ctx);
  vm.runInContext(readFileSync(new URL('../../static/js/chat.js', import.meta.url), 'utf8') + '\nglobalThis.App = ChatApp;', ctx);
  const stream = Object.create(ctx.App.prototype);
  stream.streamEl = new FakeElement('div');
  stream._syncAssistantLayoutClasses = () => {};

  stream._setStreamThinking(true);
  let details = stream.streamEl.children.find(node => node.className === 'message-reasoning');
  let summary = details.querySelector('.message-reasoning-summary');
  assert.equal(summary.textContent, '');
  assert.equal(summary.attributes.get('aria-label'), 'Модель готовит ответ');

  details.querySelector('.message-reasoning-body').textContent = 'reasoning';
  stream._setStreamThinking(true);
  assert.equal(summary.textContent, 'Размышляю…');
  stream._setStreamThinking(false);
  assert.equal(summary.textContent, 'Размышления модели');
  assert.equal(details.classList.contains('is-thinking'), false);

  stream.streamEl = new FakeElement('div');
  stream._setStreamThinking(true);
  stream._setStreamThinking(false);
  assert.equal(stream.streamEl.children.length, 0);
});
