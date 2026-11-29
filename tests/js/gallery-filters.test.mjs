import assert from 'node:assert/strict';
import { readFileSync } from 'node:fs';
import test from 'node:test';
import vm from 'node:vm';
const context = vm.createContext({ window: {}, document: { addEventListener() {} } });
vm.runInContext(readFileSync(new URL('../../static/js/gallery-filters.js', import.meta.url), 'utf8'), context);
const { matches } = context.window.WebChatGalleryFilters;
test('gallery search handles Russian case and whitespace without hiding unfiltered items', () => {
  assert.equal(matches('Чайник.PNG', false, ' чайНИК ', false), true);
  assert.equal(matches('Чайник.PNG', false, '', false), true);
  assert.equal(matches('Чайник.PNG', false, 'other', false), false);
});
test('favorites and filename filters intersect', () => {
  assert.equal(matches('tea.png', false, 'tea', true), false);
  assert.equal(matches('tea.png', true, 'tea', true), true);
  assert.equal(matches('tea.png', true, 'other', true), false);
});
