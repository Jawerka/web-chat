import assert from 'node:assert/strict';
import {readFileSync} from 'node:fs';
import test from 'node:test';
import vm from 'node:vm';
const source = readFileSync(new URL('../../static/js/chat/send-controller.js', import.meta.url), 'utf8');
function restore(record, blocked = false) {
  const ctx = vm.createContext({window:{}, sessionStorage:{getItem(){if(blocked)throw Error('blocked');return record;}}});
  vm.runInContext(source,ctx);
  return ctx.window.WebChatSend.restorePendingSend();
}
test('F5 restores original id and payload for idempotent retry',()=>{
  const attempt={clientMessageId:'original-id',payloadText:'hello',conversationId:'chat',attachmentIds:['file'],integration:{model:'test'}};
  assert.equal(JSON.stringify(restore(JSON.stringify(attempt))),JSON.stringify(attempt));
});
test('damaged, empty and blocked session storage cannot break startup',()=>{
  for(const value of [null,'bad','null','{}','{"clientMessageId":"id"}'])assert.equal(restore(value),null);
  assert.equal(restore(null,true),null);
});
