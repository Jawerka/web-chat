import assert from 'node:assert/strict';
import { readFile } from 'node:fs/promises';
import test from 'node:test';
import vm from 'node:vm';

async function loadMarkdown() {
  const context = {
    URL,
    setTimeout,
    clearTimeout,
    location: { origin: 'https://chat.example.test' },
    document: {},
  };
  context.window = context;
  const vendor = await readFile(
    new URL('../../static/vendor/markdown-it.min.js', import.meta.url),
    'utf8',
  );
  const adapter = await readFile(new URL('../../static/js/markdown.js', import.meta.url), 'utf8');
  vm.runInNewContext(vendor, context);
  vm.runInNewContext(adapter, context);
  return context;
}

test('markdown-it keeps fenced code intact and renders ordered lists', async () => {
  const context = await loadMarkdown();
  const html = context.formatMarkdown(
    'Example:\n\n```js\nconst answer = 42;\n```\n\n1. First\n2. Second',
  );
  assert.match(html, /<pre><code class="language-js">const answer = 42;\n<\/code><\/pre>/);
  assert.match(html, /<ol>\s*<li>First<\/li>\s*<li>Second<\/li>\s*<\/ol>/);
  assert.doesNotMatch(html, /<br>/);
});

test('raw HTML and unsafe link schemes are not emitted as active markup', async () => {
  const context = await loadMarkdown();
  const rawHtml = context.formatMarkdown('<img src=x onerror=alert(1)>');
  const unsafeLink = context.formatMarkdown('[click](javascript:alert(1))');
  assert.doesNotMatch(rawHtml, /<img\b/i);
  assert.doesNotMatch(unsafeLink, /href="javascript:/i);
});
