import assert from 'node:assert/strict';
import test from 'node:test';
import vm from 'node:vm';
import { readFileSync } from 'node:fs';
const context = vm.createContext({ window: {}, document: { addEventListener() {} } });
vm.runInContext(readFileSync(new URL('../../static/js/gallery-filters.js', import.meta.url), 'utf8'), context);
const { matches, filterItems } = context.window.WebChatGalleryFilters;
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

test('lightbox item filtering follows the same filename and favorites filters as the grid', () => {
  const items = [
    { id: 'a', filename: 'Чайник.PNG', is_favorite: false },
    { id: 'b', filename: 'tea.png', is_favorite: true },
    { id: 'c', filename: 'tea.jpg', is_favorite: false },
  ];
  assert.deepEqual(filterItems(items, 'чайНИК', false).map((item) => item.id), ['a']);
  assert.deepEqual(filterItems(items, 'tea', true).map((item) => item.id), ['b']);
});

test('gallery lightbox navigates the filtered list and maintenance actions are tucked away', () => {
  const gallery = readFileSync(new URL('../../static/js/gallery.js', import.meta.url), 'utf8');
  const template = readFileSync(new URL('../../templates/gallery.html', import.meta.url), 'utf8');
  assert.match(gallery, /getCount:\s*\(\)\s*=>\s*g\.lightboxItems\.length/);
  assert.match(gallery, /this\.lightboxItems\s*=\s*this\.visibleItems\(\)/);
  assert.match(gallery, /gallery-date-heading/);
  assert.match(gallery, /gallery-card-conversation/);
  assert.match(gallery, /href="\/\?conv=\$\{encodeURIComponent\(item\.conversation_id\)\}"/);
  assert.match(template, /<details class="gallery-maintenance">[\s\S]*?id="gallery-cleanup-orphans"[\s\S]*?id="gallery-purge-all"[\s\S]*?<\/details>/);
});
