import assert from 'node:assert/strict';
import { readFileSync } from 'node:fs';
import test from 'node:test';
import vm from 'node:vm';
const source = readFileSync(new URL('../../extensions/sd-webui-character-aliases/javascript/character_aliases.js', import.meta.url), 'utf8');
const textareas = [{tagName:'TEXTAREA'}, {tagName:'TEXTAREA'}];
const context = vm.createContext({window:{},document:{addEventListener(){},querySelectorAll(selector){
  return selector === '#txt2img_prompt textarea' ? [textareas[0]] : selector === '#img2img_prompt textarea' ? [textareas[1]] : [];
}}});
vm.runInContext(source.replace(/\}\)\(\);\s*$/, 'window.testAliases = {escapeMarkup, buildInsertText, getPromptTextareas};})();'), context);
const api = context.window.testAliases;
test('SD autocomplete displays LoRA syntax as text, never markup', () => {
  assert.equal(api.escapeMarkup('<lora:tea:0.7>'), '&lt;lora:tea:0.7&gt;');
  assert.equal(api.escapeMarkup('<img src=x onerror="run()">'), '&lt;img src=x onerror=&quot;run()&quot;&gt;');
});
test('SD insertion preserves multiline tags and adds only the needed separator', () => {
  assert.equal(api.buildInsertText('red teapot,\nwhite table,', ', daylight'), 'red teapot,\nwhite table');
  assert.equal(api.buildInsertText('red teapot,', 'daylight'), 'red teapot, ');
});
test('SD textareas are found through stable IDs with Gradio 4 wrappers', () => {
  assert.deepEqual([...api.getPromptTextareas()], textareas);
});
