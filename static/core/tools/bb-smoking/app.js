const KEY=document.body.dataset.storageKey;
const SYNC_URL=document.body.dataset.syncUrl;
const CSRF=document.querySelector('meta[name="csrf-token"]').content;
const $=id=>document.getElementById(id);
const browserCopy=localStorage.getItem(KEY);
let state;try{state=JSON.parse(browserCopy)}catch{}
if(!state||state.version!==1)state={version:1,plan:{wake:'08:00',sleep:'18:00',limit:10},days:{}};
state.mainHeadline||='少叭一口';
state.finance||={brand:'',packPrice:0,perPack:20,baseline:state.plan.limit,item:'',itemPrice:0};
state.skips||={};state.dayRates||={};
let pauseUntil=0;
let revision=0,ready=false,syncing=false,queued=false;
const money=value=>`¥${Math.max(0,value).toFixed(2)}`;
function rate(){return state.finance.packPrice/state.finance.perPack}
function dayRate(key){return state.dayRates[key]||{baseline:state.finance.baseline,perCig:rate()}}
function skipValue(entry,key){return typeof entry==='number'?dayRate(key).perCig:Number(entry.amount)||0}
function totals(){return Object.entries(state.skips).reduce((sum,[key,entries])=>sum+entries.reduce((day,entry)=>day+skipValue(entry,key),0),0)}
function cache(){try{localStorage.setItem(KEY,JSON.stringify(state))}catch{toast('浏览器未能保存，请导出记录备份。')}}
function save(){cache();localStorage.setItem(`${KEY}.pending`,String(revision));queued=true;if(ready)flush()}
async function fetchState(){let response=await fetch(SYNC_URL,{credentials:'same-origin',cache:'no-store'});if(!response.ok)throw new Error('读取失败');return response.json()}
function adopt(payload){state=payload.state;revision=payload.revision;cache();render()}
async function flush(){
  if(!ready||syncing||!queued)return;
  syncing=true;
  while(queued){
    queued=false;
    let snapshot=JSON.parse(JSON.stringify(state));
    try{
      let response=await fetch(SYNC_URL,{method:'POST',credentials:'same-origin',headers:{'Content-Type':'application/json','X-CSRFToken':CSRF},body:JSON.stringify({state:snapshot,revision})});
      let result=await response.json();
      if(response.status===409){localStorage.setItem(`${KEY}.conflict-backup`,JSON.stringify(state));localStorage.removeItem(`${KEY}.pending`);queued=false;adopt(result);toast('另一窗口先更新了记录，请重试刚才的操作。');break}
      if(!response.ok)throw new Error('保存失败');
      revision=result.revision;
    }catch{queued=true;toast('暂时未同步到 BBLIFE，请稍后刷新确认。');break}
  }
  if(!queued)localStorage.removeItem(`${KEY}.pending`);
  syncing=false;
}
async function initSync(){
  try{
    let result=await fetchState();
    let pendingRevision=localStorage.getItem(`${KEY}.pending`);
    if(result.state&&browserCopy&&pendingRevision!==null&&Number(pendingRevision)===result.revision){
      revision=result.revision;queued=true;
    }else if(result.state){
      if(browserCopy&&browserCopy!==JSON.stringify(result.state))localStorage.setItem(`${KEY}.browser-backup`,browserCopy);
      localStorage.removeItem(`${KEY}.pending`);
      adopt(result);
    }else if(browserCopy){revision=0;queued=true}
    ready=true;
    $('record').disabled=false;$('settings').disabled=false;
    if(queued)flush();
  }catch{ready=true;$('record').disabled=false;$('settings').disabled=false;toast('无法连接 BBLIFE，记录暂时只保存在浏览器。')}
}
async function pollSync(){
  if(!ready||syncing||queued||$('modal').open)return;
  try{let result=await fetchState();if(result.state&&result.revision>revision)adopt(result)}catch{}
}
function mins(t){let[h,m]=t.split(':').map(Number);return h*60+m}
function cycle(now=new Date()){let start=new Date(now);let[h,m]=state.plan.wake.split(':').map(Number);start.setHours(h,m,0,0);if(now<start)start.setDate(start.getDate()-1);let duration=(mins(state.plan.sleep)-mins(state.plan.wake)+1440)%1440;let end=new Date(+start+duration*60000);let key=`${start.getFullYear()}-${start.getMonth()+1}-${start.getDate()}`;return{start,end,key,duration}}
function data(){const c=cycle();return{...c,records:state.days[c.key]||[],gap:c.duration*60000/state.plan.limit}}
function clock(t){return new Date(t).toLocaleTimeString('zh-CN',{hour:'2-digit',minute:'2-digit',hour12:false})}
function waiting(ms){let s=Math.max(0,Math.ceil(ms/1000));return[Math.floor(s/3600),Math.floor(s/60)%60,s%60].map(n=>String(n).padStart(2,'0'))}
function toast(s){$('toast').textContent=s;$('toast').classList.add('show');setTimeout(()=>$('toast').classList.remove('show'),2800)}
function render(ashIndex=-1){let d=data(),now=Date.now(),n=d.records.length,last=d.records.at(-1),next=last?last.time+d.gap:+d.start,rest=next-now,ended=now>=d.end,full=n>=state.plan.limit;
$('mainHeadline').textContent=state.mainHeadline;
$('date').textContent=new Date().toLocaleDateString('zh-CN',{month:'long',day:'numeric',weekday:'long'});$('count').textContent=n;$('limit').textContent=state.plan.limit;$('remaining').textContent=full?'今天的额度已用完':`还剩 ${state.plan.limit-n} 根`;$('interval').textContent=`${Math.round(d.gap/60000*10)/10} 分钟`;$('awake').textContent=`${state.plan.wake} — ${state.plan.sleep}${mins(state.plan.sleep)<mins(state.plan.wake)?' 次日':''}`;
let financial=dayRate(d.key),skips=state.skips[d.key]||[],earned=skips.reduce((sum,entry)=>sum+skipValue(entry,d.key),0);
$('todayEarn').textContent=money(earned);$('earnNote').textContent=`${skips.length} 次选择`; $('earnDetail').textContent=financial.perCig?`${state.finance.brand||'香烟'} · 每次忍住 ${money(financial.perCig)}`:'在今日计划里设置品牌与价格';
let saved=totals(),itemPrice=state.finance.itemPrice;
$('totalLine').textContent=state.finance.packPrice||saved?`累计已赚 ${money(saved)}${itemPrice?` · 相当于 ${state.finance.item||'目标物品'} 的 ${(saved/itemPrice*100).toFixed(0)}%`:''}`:'';
$('status').textContent=full?'今天，先停在这里':ended?'今天辛苦了':rest>0?'给自己一点时间':'按照自己的节奏';$('headline').textContent=full?'把剩下的时间，留给自己。':ended?'今天的小约定，到这里啦。':rest>0?'再等一会儿，也很好。':'此刻，不着急。';$('message').textContent=full?'即使超额也可以如实记录，下一次依然有选择。':ended?'睡个好觉，明天继续慢慢来。':rest>0?'让间隔长一点，给自己一点呼吸的空间。':'间隔已满。不想抽的话，就让这段留白再久一点。';
$('timer').innerHTML=waiting(full||ended?0:rest).join('<span>:</span>');$('timerRing').style.setProperty('--progress',`${Math.round((1-Math.min(1,Math.max(0,rest)/d.gap))*100)}%`);$('next').textContent=full?'今日额度已用完 · 仍可如实记录':ended?'当前已到计划睡觉时间 · 仍可如实记录':last?`下一根最早 ${clock(next)}${next>=d.end?' · 已超出今日清醒时间':''}`:'还没有记录 · 今天从你的第一次选择开始';

if($('cigarette').dataset.progress!==n+':'+state.plan.limit){$('cigarette').dataset.progress=n+':'+state.plan.limit;
$('cigarette').innerHTML=Array.from({length:state.plan.limit},(_,i)=>`<div class="segment ${i<n?(i===ashIndex?'turning-ash':'used'):''}" title="第 ${i+1} 根${i<n?' · 已记录':''}"></div>`).join('')+'<div class="filter"></div>';$('character').style.setProperty('--used',Math.min(n,state.plan.limit)/state.plan.limit*81+'%');}
let timelineSignature=JSON.stringify([d.key,d.records,skips]);
if($('timeline').dataset.signature!==timelineSignature){
$('timeline').innerHTML=n||skips.length?[...d.records.map((r,i)=>({type:'smoke',time:r.time,index:i,record:r})),...skips.map((entry,i)=>({type:'earn',time:typeof entry==='number'?entry:entry.time,index:i,amount:skipValue(entry,d.key)}))].sort((a,b)=>a.time-b.time).map(e=>e.type==='earn'?`<div class="entry earn-entry">${clock(e.time)}<small>忍住一次 · +${money(e.amount)}</small><button class="delete-entry" data-type="earn" data-index="${e.index}" aria-label="撤销 ${clock(e.time)} 的开赚记录">撤销</button></div>`:`<div class="entry ${e.record.early||e.record.over||e.record.outside?'early':''}">${clock(e.time)}<small>第 ${e.index+1} 根 · ${e.record.over?'超出额度':e.record.outside?'休息时段':e.record.early?'提前记录':'如实记录'}</small><button class="delete-entry" data-type="smoke" data-index="${e.index}" aria-label="撤销第 ${e.index+1} 根记录">撤销</button></div>`).join(''):'<div class="empty">今天还没有记录，留白也很好。</div>';
$('timeline').dataset.signature=timelineSignature;
}
if($('pauseClock')){$('pauseClock').textContent=waiting(pauseUntil-now).slice(1).join(':');$('pauseRing').style.setProperty('--progress',`${Math.round((1-Math.min(1,Math.max(0,pauseUntil-now)/300000))*100)}%`);if(now>=pauseUntil){$('pauseTitle').textContent='这五分钟，你做到了。';$('pauseClock').textContent='♡'}}}
function show(html){$('dialogContent').innerHTML=html;if(!$('modal').open)$('modal').showModal()}
function close(){$('modal').close()}
function add(){let d=data(),ashIndex=d.records.length,time=Date.now();state.dayRates[d.key]||={baseline:state.finance.baseline,perCig:rate()};if(!state.days[d.key])state.days[d.key]=[];state.days[d.key].push({time,early:!!d.records.length&&time<d.records.at(-1).time+d.gap,over:d.records.length>=state.plan.limit,outside:time>=d.end});save();close();render(ashIndex);softWiggle();toast('已如实记录。下一次，我们继续慢慢来。')}
$('record').onclick=()=>{
  let d=data(),last=d.records.at(-1),remain=last?last.time+d.gap-Date.now():0;
  let full=d.records.length>=state.plan.limit,outside=Date.now()>=d.end,unit=rate();
  let entries=state.skips[d.key]||[];
  show(`<div class="modal-icon">♡</div><h2>${full?'今天的额度已经用完啦':outside?'现在是计划休息时间':remain>0?'再给自己一点点时间':'这一根，怎么选择？'}</h2><p>${remain>0?`距离下一根还有 ${Math.ceil(remain/60000)} 分钟。`:''}这次想抽却选择不抽，就记下 ${unit?money(unit):'一根烟的钱'}。如果已经抽了，请照实记录。</p><div class="actions choice-actions"><button class="primary" id="wait">${unit?`开赚 ${money(unit)}`:'设置价格，开赚'}</button><button class="secondary" id="confirm">已经叭了</button><button class="secondary" id="takePause">缓一缓</button></div>`);
  $('wait').onclick=()=>{if(!unit){$('settings').click();return}state.dayRates[d.key]||={baseline:state.finance.baseline,perCig:unit};state.skips[d.key]=[...entries,{time:Date.now(),amount:unit}];save();close();render();toast(`忍住一次，已赚 ${money(unit)}。`)};
  $('confirm').onclick=add;$('takePause').onclick=pause;
};
function pause(){if(pauseUntil<Date.now())pauseUntil=Date.now()+300000;show('<h2 id="pauseTitle">先陪自己，待五分钟。</h2><p>喝口水，放松肩膀。现在不用做决定。</p><div class="timer-ring pause-ring" id="pauseRing" role="timer"><div class="timer" id="pauseClock"></div></div><p style="text-align:center">放松肩膀，慢慢呼吸</p><div class="actions"><button class="primary" id="back">回到今天</button></div>');$('back').onclick=close;render()}
$('timeline').onclick=event=>{let button=event.target.closest('.delete-entry');if(!button)return;let d=data(),index=Number(button.dataset.index),type=button.dataset.type,entries=type==='earn'?state.skips[d.key]||[]:state.days[d.key]||[];if(!Number.isInteger(index)||index<0||index>=entries.length)return;entries.splice(index,1);if(type==='smoke')entries.forEach((record,i)=>{record.early=i>0&&record.time<entries[i-1].time+d.gap;record.over=i>=state.plan.limit});save();render();toast(type==='earn'?'已撤销这次开赚':'已撤销这根记录')};
$('settings').onclick=()=>{let f=state.finance;show(`<div class="modal-icon">♧</div><h2>今日计划与省钱目标</h2><form id="plan"><label>首页主文案<input name="mainHeadline" maxlength="40" value="${escapeHtml(state.mainHeadline)}" required></label><label>起床时间<input name="wake" type="time" value="${state.plan.wake}" required></label><label>预计睡觉时间<input name="sleep" type="time" value="${state.plan.sleep}" required></label><label>每天最多几根<input name="limit" type="number" min="1" max="40" step="1" value="${state.plan.limit}" required></label><div class="form-divider">省钱计划</div><label>香烟品牌<input name="brand" maxlength="40" value="${escapeHtml(f.brand)}" placeholder="例如：常抽的那款"></label><label>每包价格（元）<input name="packPrice" type="number" min="0" max="10000" step="0.01" value="${f.packPrice||''}" placeholder="例如：20"></label><label>每包根数<input name="perPack" type="number" min="1" max="100" step="1" value="${f.perPack}" required></label><div class="form-divider">想换成什么？（可选）</div><label>物品名称<input name="item" maxlength="40" value="${escapeHtml(f.item)}" placeholder="例如：耳机"></label><label>目标价格（元）<input name="itemPrice" type="number" min="0" max="1000000" step="0.01" value="${f.itemPrice||''}" placeholder="例如：800"></label><p id="error" role="alert"></p><div class="actions"><button type="button" class="secondary" id="cancel">取消</button><button class="primary">保存计划</button></div></form>`);$('cancel').onclick=close;$('plan').onsubmit=e=>{e.preventDefault();let v=new FormData(e.target),wake=v.get('wake'),sleep=v.get('sleep'),limit=Number(v.get('limit')),packPrice=Number(v.get('packPrice')),perPack=Number(v.get('perPack')),itemPrice=Number(v.get('itemPrice'));if(wake===sleep){$('error').textContent='起床和睡觉时间要有间隔。';return}if(!Number.isInteger(limit)||limit<1||limit>40||!Number.isInteger(perPack)||perPack<1||packPrice<0||itemPrice<0){$('error').textContent='请检查根数和价格。';return}state.plan={wake,sleep,limit};state.mainHeadline=String(v.get('mainHeadline')).trim()||'少叭一口';state.finance={brand:String(v.get('brand')).trim(),packPrice,perPack,baseline:f.baseline,item:String(v.get('item')).trim(),itemPrice};let key=cycle().key;state.dayRates[key]={baseline:f.baseline,perCig:rate()};save();close();render();toast('计划已保存')}};
function escapeHtml(value){return String(value||'').replace(/[&"<>]/g,char=>({'&':'&amp;','"':'&quot;','<':'&lt;','>':'&gt;'}[char]))}
$('export').onclick=()=>{let blob=new Blob([JSON.stringify(state,null,2)],{type:'application/json'}),url=URL.createObjectURL(blob),a=document.createElement('a');a.href=url;a.download='慢慢来-控烟记录.json';a.click();setTimeout(()=>URL.revokeObjectURL(url),1000)};
$('modal').addEventListener('click',e=>{if(e.target===$('modal')){let r=$('modal').getBoundingClientRect();if(e.clientX<r.left||e.clientX>r.right||e.clientY<r.top||e.clientY>r.bottom)close()}});
render();$('record').disabled=true;$('settings').disabled=true;initSync();setInterval(render,1000);setInterval(()=>queued?flush():pollSync(),5000);


function softWiggle(){
  const character=$('character');
  character.classList.remove('soft-wiggle');
  void character.offsetWidth;
  character.classList.add('soft-wiggle');
}
$('character').addEventListener('animationend',()=> $('character').classList.remove('soft-wiggle'));



