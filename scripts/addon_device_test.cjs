// Source-level Safari lifecycle coverage; no native browser or history data.
const assert=require('node:assert/strict'),vm=require('node:vm'),fs=require('node:fs');
let state={config:{server:'https://server.example.invalid',token:'synthetic-device',enabled:true,excluded:'private.example'},queue:[]};
let response={ok:false,status:503};
function load(){
 const callbacks={};const api={storage:{local:{get:async()=>structuredClone(state),set:async v=>Object.assign(state,structuredClone(v))}},alarms:{create(){},onAlarm:{addListener:f=>callbacks.alarm=f}},tabs:{onUpdated:{addListener:f=>callbacks.tab=f}},runtime:{id:'fixture',onMessage:{addListener:f=>callbacks.message=f}}};
 const ctx=vm.createContext({browser:api,URL,AbortSignal,crypto:require('node:crypto').webcrypto,fetch:async()=>response});
 vm.runInContext(fs.readFileSync('extensions/safari/background.js','utf8'),ctx);
 return {ctx,callbacks,settled:()=>vm.runInContext('serial',ctx)};
}
(async()=>{
 let bg=load();
 for(const tab of [{url:'https://example.invalid/public'},{url:'https://example.invalid/incognito',incognito:true},{url:'file:///private'},{url:'https://sub.private.example/hidden'},{url:state.config.server+'/devices'}])bg.callbacks.tab(1,{status:'complete'},tab);
 bg.callbacks.tab(1,{status:'loading'},{url:'https://example.invalid/incomplete'});await bg.settled();assert.equal(state.queue.length,1);
 const id=state.queue[0].event_id;assert.match(id,/^safari:/);
 bg=load();assert.equal(state.queue[0].event_id,id);bg.callbacks.alarm();await bg.settled();assert.equal(state.queue.length,1);assert.match(state.lastError,/503/);
 response={ok:true,json:async()=>({accepted:0})};bg.callbacks.alarm();await bg.settled();assert.equal(state.queue.length,1);
 response={ok:true,json:async()=>({accepted:1})};bg.callbacks.alarm();await bg.settled();assert.equal(state.queue.length,0);
 state.config.enabled=false;bg.callbacks.tab(1,{status:'complete'},{url:'https://example.invalid/paused'});await bg.settled();assert.equal(state.queue.length,0);
 const message=(type,extra={})=>new Promise(resolve=>bg.callbacks.message({type,...extra},{id:'fixture'},resolve));
 const imported=await message('import');assert.match(imported.error,/new visits only/);
 state.queue=[{event_id:id}];await message('configure',{config:{...state.config,token:'synthetic-other'}});assert.equal(state.queue.length,0);
 console.log('PASS Safari source: private/excluded/non-HTTP/incomplete visits skipped; durable queue survives background reload; retry/partial acknowledgement, pause, unsupported import, re-pair clearing');
})().catch(e=>{console.error(e);process.exitCode=1;});
