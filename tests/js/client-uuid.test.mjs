import assert from 'node:assert/strict';
import {readFileSync} from 'node:fs';
import {webcrypto} from 'node:crypto';
import test from 'node:test';
import vm from 'node:vm';
const source = (path) => readFileSync(new URL('../../'+path, import.meta.url),'utf8');
const uuidPattern = /^[0-9a-f]{8}-[0-9a-f]{4}-4[0-9a-f]{3}-[89ab][0-9a-f]{3}-[0-9a-f]{12}$/;
function context({native=false, blocked=false}={}) {
  const store=new Map();
  const crypto = native ? webcrypto : {getRandomValues: a=>webcrypto.getRandomValues(a)};
  const ctx=vm.createContext({window:{crypto}, Uint8Array,
    sessionStorage:{
      getItem(k){if(blocked) throw Error('storage blocked');return store.get(k)||null;},
      setItem(k,v){if(blocked) throw Error('storage blocked');store.set(k,v);},
      removeItem(k){store.delete(k);}
    }
  });
  vm.runInContext(source('static/js/dom-utils.js'),ctx);
  vm.runInContext(source('static/js/chat-composer.js'),ctx);
  ctx.WebChatComposer=ctx.window.WebChatComposer;
  return ctx;
}
test('native UUID works',()=>{
  const ctx=context({native:true});
  assert.match(ctx.window.createClientUuid(),uuidPattern);
});
test('HTTP fallback produces UUID v4 and distinct IDs',()=>{
  const ctx=context();
  const ids=Array.from({length:1000},()=>ctx.window.createClientUuid());
  ids.forEach(id=>assert.match(id,uuidPattern));
  assert.equal(new Set(ids).size,1000);
});
test('composer reuses persisted draft and separates tabs',()=>{
  const ctx=context();const app={};
  const id=ctx.WebChatComposer.getDraftId(app);
  assert.match(id,uuidPattern);
  assert.equal(ctx.WebChatComposer.getDraftId({}),id);
  assert.notEqual(context().WebChatComposer.getDraftId({}),id);
});
test('blocked storage still preserves in-memory draft',()=>{
  const ctx=context({blocked:true});const app={};
  const id=ctx.WebChatComposer.getDraftId(app);
  assert.equal(ctx.WebChatComposer.getDraftId(app),id);
  assert.match(id,uuidPattern);
});
for(const blocked of [false,true]) {
 test('Send without randomUUID, blocked storage='+blocked,async()=>{
  const ctx=context({blocked});
  let sent;
  Object.assign(ctx.WebChatComposer,{
    sendBlockedReason:()=>null,syncSendState(){},resetUi(){},clearDraft(){}
  });
  ctx.WebChatPreloadModels={ensureBeforeSend:async()=>true};
  ctx.mediaFullUrl=x=>x;
  const app={$:{userInput:{value:'svg'}},currentConvId:'synthetic',
    pendingAttachments:[],_ensureSocketReady:async()=>true,
    addUserBubble(){},startStreaming(){},getWsIntegrationPayload:()=>({}),
    socket:{sendUserMessage(...args){sent=args;}}
  };
  const draft=ctx.WebChatComposer.getDraftId(app);
  vm.runInContext(source('static/js/chat/send-controller.js'),ctx);
  await ctx.window.WebChatSend.sendMessage(app);
  assert.equal(sent[0],'svg');
  assert.equal(sent[4].draftId,draft);
  assert.match(sent[4].clientMessageId,uuidPattern);
  const first=sent[4].clientMessageId;
  await ctx.window.WebChatSend.sendMessage(app);
  assert.notEqual(sent[4].clientMessageId,first);
  assert.equal(sent[4].draftId,draft);
 });
}
