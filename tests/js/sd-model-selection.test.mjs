import assert from 'node:assert/strict';
import {readFileSync} from 'node:fs';
import test from 'node:test';
import vm from 'node:vm';
const source = readFileSync(new URL('../../static/js/chat-settings.js', import.meta.url), 'utf8');
const ctx = vm.createContext({window:{}});
vm.runInContext(source,ctx);
const models = [
  {title:'dacaoo2_anima_merged.safetensors [b00c81b206]',model_name:'dacaoo2_anima_merged'},
  {title:'NovaFurryAMV60.safetensors [d320dafb90]',model_name:'NovaFurryAMV60',filename:'D:\\models\\NovaFurryAMV60.safetensors'},
];
test('current WebUI checkpoint without hash resolves to its own listed model',()=>{
  assert.equal(ctx.window.WebChatSettings.resolveSdModelTitle(models,'NovaFurryAMV60.safetensors'),models[1].title);
});
test('path and model name resolve without choosing the first unrelated checkpoint',()=>{
  assert.equal(ctx.window.WebChatSettings.resolveSdModelTitle(models,'D:\\models\\NovaFurryAMV60.safetensors'),models[1].title);
  assert.equal(ctx.window.WebChatSettings.resolveSdModelTitle(models,'NovaFurryAMV60'),models[1].title);
});
test('unlisted active checkpoint is preserved instead of silently switching models',()=>{
  assert.equal(ctx.window.WebChatSettings.resolveSdModelTitle(models,'new-anima.safetensors'),'new-anima.safetensors');
});

test('warmup keeps the live checkpoint despite an old browser selection',async()=>{
  ctx.WebChatSettings = ctx.window.WebChatSettings;
  ctx.localStorage = {getItem:()=>models[0].title};
  vm.runInContext(readFileSync(new URL('../../static/js/chat-preload-models.js',import.meta.url),'utf8'),ctx);
  const app = {api:async()=>({models,selected:'NovaFurryAMV60.safetensors'})};
  assert.equal(await ctx.window.WebChatPreloadModels.resolveSdCheckpoint(app,''),models[1].title);
});
