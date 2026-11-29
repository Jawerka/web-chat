import assert from 'node:assert/strict';
import {readFileSync} from 'node:fs';
import vm from 'node:vm';
import test from 'node:test';

function setup() {
  const flags = new Set();
  const classList = {
    add: x => flags.add(x), remove: x => flags.delete(x),
    toggle: (x, enabled) => enabled ? flags.add(x) : flags.delete(x),
    contains: x => flags.has(x),
  };
  const row = {classList};
  const ta = {value: '', rows: 1, style: {}, classList, closest: () => row};
  Object.defineProperty(ta, 'scrollHeight', {get() {
    if (ta.rows > 1) return ta.rows * 20 + 18;
    if (ta.value === 'wrap') return flags.has('is-expanded') ? 38 : 78;
    return Math.max(38, ta.value.split('\n').length * 20 + 18);
  }});
  const properties = {};
  const style = {lineHeight:'20', paddingTop:'9', paddingBottom:'9',
    borderTopWidth:'1', borderBottomWidth:'1', getPropertyValue: () => '10'};
  const context = vm.createContext({window:{}, document:{documentElement:{style:{
    setProperty: (key, value) => {properties[key] = value;},
  }}}, getComputedStyle: () => style});
  vm.runInContext(readFileSync(new URL('../../static/js/chat-composer.js', import.meta.url), 'utf8'), context);
  const app = {$:{userInput:ta, chatComposer:{offsetHeight:250,
    querySelector: () => ({offsetHeight:230})}}};
  return {ta, flags, properties, resize: () => context.window.WebChatComposer.autoResizeInput(app)};
}

test('long input scrolls at ten rows then short input shrinks immediately', () => {
  const h = setup();
  h.ta.value = Array(25).fill('line').join('\n'); h.resize();
  assert.equal(h.ta.rows, 10);
  assert.equal(h.ta.style.height, '220px');
  assert.equal(h.flags.has('chat-input--scrollable'), true);
  h.ta.value = 'short'; h.resize();
  assert.equal(h.ta.rows, 1);
  assert.equal(h.ta.style.height, '40px');
  assert.equal(h.flags.has('chat-input--scrollable'), false);
  assert.equal(h.flags.has('is-expanded'), false);
});

test('wrapping keeps expanded layout stable across repeated measurements', () => {
  const h = setup(); h.ta.value = 'wrap';
  for (let i=0;i<5;i++) {h.resize(); assert.equal(h.flags.has('is-expanded'), true);}
  assert.equal(h.ta.style.height, '40px');
});

test('clearing expanded input returns to one row', () => {
  const h = setup(); h.ta.value = 'one\ntwo\nthree'; h.resize();
  h.ta.value = ''; h.resize();
  assert.equal(h.ta.rows, 1);
  assert.equal(h.ta.style.height, '40px');
  assert.equal(h.flags.has('is-expanded'), false);
});

test('panel receives actual card height separately from history padding', () => {
  const h = setup(); h.resize();
  assert.equal(h.properties['--composer-card-height'], '230px');
  assert.equal(h.properties['--composer-scroll-pad'], '370px');
});
