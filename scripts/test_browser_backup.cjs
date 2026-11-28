/* Synthetic VM contract tests: no real browser/profile/storage. */
const assert = require('node:assert/strict');
const fs = require('node:fs');
const vm = require('node:vm');
const path = require('node:path');
const source = fs.readFileSync(path.join(__dirname, '../static/core/browser-backup.js'), 'utf8');
function storage(initial={}) {
  const values = {...initial};
  return new Proxy(values, {get(target, key) {
    if (key === 'getItem') return name => target[name] ?? null;
    if (key === 'setItem') return (name, value) => {target[name] = String(value);};
    if (key === 'removeItem') return name => {delete target[name];};
    return target[key];
  }});
}
async function runtime(app='bblife', account='1') {
  const localStorage=storage(), sessionStorage=storage(), calls=[];
  let fail=false, reloads=0;
  const context={console, URL, Blob, Date, Promise, Set, Object, Number, JSON, Error,
    crypto:{randomUUID:()=> 'aaaaaaaa-aaaa-4aaa-8aaa-aaaaaaaaaaaa'},
    document:{currentScript:{dataset:{app,account,endpoint:'/browser-backup/'}},querySelector:()=>null,addEventListener:()=>{}},
    window:{addEventListener:()=>{}},localStorage,sessionStorage,
    location:{origin:'http://127.0.0.1:18763',reload:()=>reloads++},
    confirm:()=>true,alert:()=>{},setTimeout:()=>0,clearTimeout:()=>{},setInterval:()=>0,
    fetch:async (_url,options)=> {calls.push(JSON.parse(options.body)); return {ok:!fail,status:fail?500:200,json:async()=>({ok:!fail})};},
  };
  vm.createContext(context);
  vm.runInContext(source.replace(/\}\)\(\);\s*$/, 'globalThis.testAPI = {allowed, validate, capture, importFile};})();'),context);
  for(let i=0;i<20;i++) await Promise.resolve();
  return {api:context.testAPI,localStorage,sessionStorage,calls,setFail:v=>{fail=v;},reloads:()=>reloads};
}
async function main() {
  let checks=0;
  const a=await runtime();
  for (const key of ['bblife:blackboard-draft:1','bblife:blackboard-size:v1','bblife:blackboard-size:v2',
      ...['daily-completed','daily-problem','daily-next_step','weekly-wins','weekly-habit_summary','weekly-project_progress','weekly-reflection','weekly-next_week'].map(x=>'bblife:review-height:'+x)]) {
    assert(a.api.allowed(key)); checks++;
  }
  for (const key of ['bblife:blackboard-draft:2','xiaobei-history','bb-smoking.v1.user.1','bblife:review-height:fat-loss-diet','token']) {assert(!a.api.allowed(key)); checks++;}
  assert(!a.api.allowed('bb-life.notes-draft.1',true)); checks++;
  a.localStorage.setItem('bblife:blackboard-draft:1','before');
  a.localStorage.setItem('bblife:blackboard-draft:2','other-owner');
  a.localStorage.setItem('xiaobei-history','legacy-untouched');
  a.sessionStorage.setItem('bb-life.notes-draft.1','legacy-session-untouched');
  const snap=await a.api.capture(); a.api.validate(snap); checks++;
  assert.equal(snap.version,1); assert.equal(Object.keys(snap.localStorage).length,1); checks++;
  for (const [key,value] of [['account','2'],['profile','bad'],['capturedAt','invalid'],['origin','http://bad/path'],['indexedDB',{}]]) {
    assert.throws(()=>a.api.validate({...snap,[key]:value})); checks++;
  }
  assert.throws(()=>a.api.validate({...snap,localStorage:{token:'bad'}})); checks++;
  const restored={...snap,localStorage:{'bblife:blackboard-draft:1':'after'}};
  const file={size:100,text:async()=>JSON.stringify(restored)};
  a.setFail(true); await assert.rejects(a.api.importFile(file));
  assert.equal(a.localStorage.getItem('bblife:blackboard-draft:1'),'before'); assert.equal(a.reloads(),0); checks++;
  a.setFail(false); await a.api.importFile(file);
  assert.equal(a.localStorage.getItem('bblife:blackboard-draft:1'),'after');
  assert.equal(a.localStorage.getItem('bblife:blackboard-draft:2'),'other-owner');
  assert.equal(a.localStorage.getItem('xiaobei-history'),'legacy-untouched');
  assert.equal(a.sessionStorage.getItem('bb-life.notes-draft.1'),'legacy-session-untouched');
  assert.equal(a.reloads(),1); assert(a.calls.some(c=>c.reason==='pre-restore')); checks++;
  const b=await runtime('bblife','2'); assert(b.api.allowed('bblife:blackboard-draft:2')); assert(!b.api.allowed('bblife:blackboard-draft:1')); checks++;
  const trading=await runtime('bbtrading'); assert(trading.api.allowed('vr-ai-threads')); assert(!trading.api.allowed('bblife:blackboard-size:v2')); checks++;
  console.log(`Browser backup VM contracts passed: ${checks} checks`);
}
main().catch(error=>{console.error(error);process.exitCode=1;});
