const assert=require('node:assert/strict'), fs=require('node:fs'), vm=require('node:vm'), path=require('node:path');
const source=fs.readFileSync(path.join(__dirname,'../static/core/tools/xiaobei-site/sw.js'),'utf8');
async function scenario(scope,script='/static/core/tools/xiaobei-site/sw.js') {
  const handlers={}, caches=new Map([['xiaobei-v3','synthetic retired'],['other-app-cache','must survive'],['xiaobei-v2','unknown legacy survives']]);
  let unregistered=0, skipped=0;
  const self={location:{origin:'http://127.0.0.1:18763',pathname:script},registration:{scope:'http://127.0.0.1:18763'+scope,unregister:async()=>{unregistered++;}},skipWaiting:async()=>{skipped++;},addEventListener:(name,handler)=>{handlers[name]=handler;}};
  vm.runInNewContext(source,{self,URL,caches:{delete:async name=>caches.delete(name)}});
  assert.equal(handlers.fetch,undefined);
  for (const name of ['install','activate']) {const pending=[]; handlers[name]({waitUntil:p=>pending.push(p)}); await Promise.all(pending);}
  return {caches,unregistered,skipped};
}
(async()=>{
  const exact=await scenario('/static/core/tools/xiaobei-site/');
  assert(!exact.caches.has('xiaobei-v3')); assert(exact.caches.has('other-app-cache')); assert(exact.caches.has('xiaobei-v2')); assert.equal(exact.unregistered,1); assert.equal(exact.skipped,1);
  for(const scope of ['/','/other-app/','/static/core/tools/xiaobei-site/custom/']) {
    const other=await scenario(scope); assert(other.caches.has('xiaobei-v3')); assert.equal(other.unregistered,0); assert.equal(other.skipped,0);
  }
  const wrongScript=await scenario('/static/core/tools/xiaobei-site/','/other.js'); assert.equal(wrongScript.unregistered,0);
  console.log('Retirement SW VM contracts passed: exact scope, foreign scope/script, unrelated/unknown caches, no fetch interception.');
})().catch(error=>{console.error(error);process.exitCode=1;});
