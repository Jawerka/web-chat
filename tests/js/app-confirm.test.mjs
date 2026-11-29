import assert from 'node:assert/strict';
import { readFile } from 'node:fs/promises';
import test from 'node:test';
import vm from 'node:vm';

class FakeElement {
  constructor(tagName = 'div') {
    this.tagName = tagName;
    this.children = [];
    this.attributes = {};
    this.listeners = new Map();
    this.isConnected = false;
  }

  append(...children) { this.children.push(...children); }
  appendChild(child) {
    this.children.push(child);
    child.isConnected = true;
  }
  setAttribute(name, value) { this.attributes[name] = value; }
  addEventListener(name, handler) { this.listeners.set(name, handler); }
  removeEventListener(name) { this.listeners.delete(name); }
  focus() { this.focused = true; }
  showModal() { this.open = true; }
  close(value) {
    this.returnValue = value;
    this.open = false;
    this.listeners.get('close')?.();
  }
}

async function loadConfirm() {
  const body = new FakeElement('body');
  const document = { body, createElement: (tag) => new FakeElement(tag) };
  const window = {};
  const source = await readFile(new URL('../../static/js/app-confirm.js', import.meta.url), 'utf8');
  vm.runInNewContext(source, { document, window });
  return { body, window };
}

test('accessible confirmation resolves true for the destructive action', async () => {
  const { body, window } = await loadConfirm();
  const result = window.WebChatConfirm.ask('Удалить запись?', {
    title: 'Удалить',
    confirmText: 'Удалить',
  });
  const dialog = body.children[0];
  assert.equal(dialog.attributes['aria-labelledby'], 'app-confirm-title');
  assert.equal(dialog.children[0].children[0].textContent, 'Удалить');
  assert.equal(dialog.children[0].children[1].textContent, 'Удалить запись?');
  dialog.children[0].children[2].children[1].listeners.get('click')();
  assert.equal(await result, true);
});

test('confirmation resolves false on cancel or Escape close', async () => {
  const { body, window } = await loadConfirm();
  const result = window.WebChatConfirm.ask('Очистить журнал?');
  body.children[0].close('cancel');
  assert.equal(await result, false);
});
