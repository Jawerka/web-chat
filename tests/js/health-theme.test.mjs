import assert from 'node:assert/strict';
import {readFileSync} from 'node:fs';
import vm from 'node:vm';
import test from 'node:test';

const read = path => readFileSync(new URL(`../../${path}`, import.meta.url), 'utf8');

test('health loads the common theme and uses themed surfaces', () => {
  assert.match(read('templates/health.html'), /theme-boot\.js[^>]*data-theme-mode="chat"/);
  const css = read('static/css/health.css');
  assert.match(css, /body\.health-page\s*\{/);
  assert.match(css, /--muted: var\(--color-text-muted\)/);
  assert.doesNotMatch(css, /radial-gradient|background: #0d1219|background: #0a0e14/);
});

for (const width of [280, 1000]) {
  test(`chart uses theme colors and readable time tick spacing at ${width}px`, () => {
    const labels = [];
    const fills = [];
    const strokes = [];
    const noop = () => {};
    const ctx = {setTransform:noop, clearRect:noop, beginPath:noop,
      moveTo:noop, lineTo:noop, stroke:noop, fillText:text => labels.push(text)};
    Object.defineProperty(ctx, 'fillStyle', {set: value => fills.push(value)});
    Object.defineProperty(ctx, 'strokeStyle', {set: value => strokes.push(value)});
    const palette = {'--text':'#111111','--load':'#222222','--ok':'#333333',
      '--border':'#444444','--muted':'#555555'};
    const context = vm.createContext({window:{devicePixelRatio:1},
      document:{body:{}, addEventListener:noop},
      getComputedStyle:() => ({getPropertyValue:key => palette[key] || ''})});
    vm.runInContext(read('static/js/health.js'), context);
    context.drawChart({clientWidth:width, clientHeight:120, getContext:() => ctx}, []);
    assert.ok(labels.length <= Math.floor((width - 44) / 75) + 2);
    assert.ok(fills.every(value => value === palette['--muted']));
    assert.ok(strokes.every(value => value === palette['--border']));
  });
}
