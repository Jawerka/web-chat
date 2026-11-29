import assert from 'node:assert/strict';
import { readFile } from 'node:fs/promises';
import test from 'node:test';
import vm from 'node:vm';

class FakeElement {
  constructor() {
    this.children = [];
    this.attributes = {};
    this.listeners = {};
    this.classes = new Set();
    this.classList = {
      add: (name) => this.classes.add(name),
      remove: (name) => this.classes.delete(name),
    };
  }

  appendChild(child) { this.children.push(child); }
  setAttribute(name, value) { this.attributes[name] = value; }
  addEventListener(name, handler) { this.listeners[name] = handler; }
  remove() { this.removed = true; }
}

test('toast action button is accessible and invokes its callback', async () => {
  const stack = new FakeElement();
  const document = {
    body: { contains: () => true, appendChild: () => {} },
    getElementById: () => stack,
    createElement: () => new FakeElement(),
  };
  const window = {};
  const context = {
    document,
    window,
    requestAnimationFrame: (fn) => fn(),
    setTimeout: () => 1,
    clearTimeout: () => {},
  };
  const source = await readFile(new URL('../../static/js/app-toast.js', import.meta.url), 'utf8');
  vm.runInNewContext(source, context);

  let undone = false;
  window.WebChatToast.show('Удалено 2 сообщения', 'info', 8000, {
    label: 'Отменить',
    onClick: () => { undone = true; },
  });

  const toast = stack.children[0];
  assert.equal(toast.attributes.role, 'status');
  assert.equal(toast.children[0].textContent, 'Удалено 2 сообщения');
  assert.equal(toast.children[1].textContent, 'Отменить');
  toast.children[1].listeners.click();
  assert.equal(undone, true);
});

test('error toasts use alert role', async () => {
  const stack = new FakeElement();
  const document = {
    body: { contains: () => true, appendChild: () => {} },
    getElementById: () => stack,
    createElement: () => new FakeElement(),
  };
  const context = {
    document,
    window: {},
    requestAnimationFrame: (fn) => fn(),
    setTimeout: () => 1,
    clearTimeout: () => {},
  };
  const source = await readFile(new URL('../../static/js/app-toast.js', import.meta.url), 'utf8');
  vm.runInNewContext(source, context);
  context.window.WebChatToast.show('Ошибка', 'error');
  assert.equal(stack.children[0].attributes.role, 'alert');
});
