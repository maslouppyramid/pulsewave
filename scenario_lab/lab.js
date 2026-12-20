const $=id=>document.getElementById(id), L=LightweightCharts;
const green='#4ed6b1',red='#fa7985',blue='#81adff',gold='#f2ba65',purple='#c9a4ff';
const money=n=>n.toFixed(2),pct=n=>n==null?'—':(n>0?'+':'')+(100*n).toFixed(2)+'%';
const style=n=>n>0?'positive':n<0?'negative':'';
const cache=new Map();
let catalog, cfg, result, pinned, comparison, runs=[], currentTab='performance', generation=0, batchId=0;
let period='3Y';
async function read(path){
 const r=await fetch(path);
 if(!r.ok)throw Error('Series unavailable. Select another symbol.');
 return r.json();
}
function series(group,symbol){
 const url='/series/'+group+'/'+symbol;
 if(!cache.has(url))cache.set(url,read(url).catch(e=>{cache.delete(url);throw e}));
 return cache.get(url);
}
function moving(data,n,ema){
 let sum=0,last=0;
 return data.map((r,i)=>{
   sum+=r[4]-(i>=n?data[i-n][4]:0);
   if(i<n-1)return null;
   last=ema && i>=n ? last+(r[4]-last)*2/(n+1):sum/n;
   return last;
 });
}
function rsi(d){
 let u=0,v=0;
 return d.map((r,i)=>{
  if(!i)return null;
  const diff=r[4]-d[i-1][4];
  u=(i<=14?u:13*u/14)+Math.max(diff,0);
  v=(i<=14?v:13*v/14)+Math.max(-diff,0);
  return i<14?null:u+v?100*u/(u+v):50;
 });
}
function simulate(d,c){
 const osc=c.rule==='rsi',f=osc?rsi(d):moving(d,c.fast,c.rule==='ema'),s=osc?null:moving(d,c.slow,c.rule==='ema');
 const cutoff=new Date(d.at(-1)[0]);
 if(c.period!=='All')cutoff.setUTCFullYear(cutoff.getUTCFullYear()-parseInt(c.period));
 const start=c.period==='All'?0:d.findIndex(b=>b[0]>=cutoff.toISOString().slice(0,10));
 const fee=c.cost/10000,holdUnits=1/(d[start][1]*(1+fee));
 let cash=1,qty=0,peak=1,dd=0,entry,ready=0;
 const trades=[],curve=[],hold=[],markers=[];
 function sell(date,price,final){
  cash=qty*price*(1-fee);qty=0;
  trades.push([entry.date,date,entry.price,price,cash/entry.capital-1,final?'Last close':'Open']);
  markers.push({time:date,position:'aboveBar',color:red,shape:'arrowDown'});
 }
 for(let i=start;i<d.length;i++){
  const [date,o,,,close]=d[i];
  const t=i-1;
  if(t>=start&&t>=1&&(osc?f:s)[t-1]!=null){
    ready++;
    const buy=osc?f[t-1]<=c.fast&&f[t]>c.fast:f[t-1]<=s[t-1]&&f[t]>s[t];
    const exit=osc?f[t-1]>=c.slow&&f[t]<c.slow:f[t-1]>=s[t-1]&&f[t]<s[t];
    if(!qty&&buy){
     entry={date,price:o,capital:cash};qty=cash/(o*(1+fee));cash=0;
     markers.push({time:date,position:'belowBar',color:green,shape:'arrowUp'});
    }else if(qty&&exit)sell(date,o,false);
  }
  const final=i===d.length-1;
  if(final&&qty)sell(date,close,true);
  const value=cash+qty*close;
  peak=Math.max(peak,value);dd=Math.min(dd,value/peak-1);
  curve.push({time:date,value:100*(value-1)});
  hold.push({time:date,value:100*(holdUnits*close*(final?1-fee:1)-1)});
 }
 return {start,f,s,ready,markers,trades,curve,hold,ret:cash-1,bh:hold.at(-1).value/100,dd,
 win:trades.length?trades.filter(x=>x[4]>0).length/trades.length:null};
}
function settings(){
 const group=$('group').value,symbol=$('symbol').value.trim().toUpperCase();
 const rule=$('rule').value,fast=$('fast').valueAsNumber,slow=$('slow').valueAsNumber,cost=$('cost').valueAsNumber;
 if(!catalog[group].includes(symbol))throw Error('Choose a symbol from the selected universe.');
 const limit=rule==='rsi'?99:500;
 if(!Number.isInteger(fast)||!Number.isInteger(slow)||fast<2||slow>limit||fast>=slow)
    throw Error('Choose two increasing whole numbers between 2 and '+limit+'.');
 if(!Number.isFinite(cost)||cost<0||cost>200)throw Error('Enter a cost from 0 to 200 basis points.');
 return {group,symbol,rule,fast,slow,cost,period};
}
const label=c=>c.rule.toUpperCase()+' '+c.fast+'/'+c.slow+' · '+c.cost+' bps';
function defaults(){
 const rule=$('rule').value,osc=rule==='rsi';
 $('fastLabel').textContent=osc?'Entry level':'Fast '+rule.toUpperCase();
 $('slowLabel').textContent=osc?'Exit level':'Slow '+rule.toUpperCase();
 $('fast').value=osc?30:rule==='ema'?9:50;$('slow').value=osc?70:rule==='ema'?21:200;
 $('slow').max=$('fast').max=osc?99:500;
}
function chart(target){
 return L.createChart($(target),{autoSize:true,layout:{background:{color:'#121824'},textColor:'#93a4b9',fontSize:11},
 grid:{vertLines:{color:'#1b2331'},horzLines:{color:'#1e2837'}},rightPriceScale:{borderVisible:false,minimumWidth:78},
 timeScale:{borderColor:'#293449',minBarSpacing:.05},crosshair:{mode:L.CrosshairMode.Normal}});
}
const price=chart('price'),equity=chart('equity');
const candles=price.addSeries(L.CandlestickSeries,{upColor:green,downColor:red,wickUpColor:green,wickDownColor:red,borderVisible:false});
const marks=L.createSeriesMarkers(candles,[]);
function line(ch,color,width=2){return ch.addSeries(L.LineSeries,{color,lineWidth:width,priceLineVisible:false,lastValueVisible:false,crosshairMarkerRadius:3})}
const fastLine=line(price,blue,1),slowLine=line(price,gold,1),baseline=line(equity,'#95a4bf'),saved=line(equity,purple),strategy=line(equity,green);
equity.applyOptions({localization:{priceFormatter:n=>n.toFixed(1)+'%'}});
function table(head,rows){
 return '<table><thead><tr>'+head.map(h=>'<th>'+h+'</th>').join('')+'</tr></thead><tbody>'+rows.map(row=>'<tr>'+row.map(v=>'<td>'+v+'</td>').join('')+'</tr>').join('')+'</tbody></table>';
}
const signed=n=>'<span class="'+style(n)+'">'+pct(n)+'</span>';
function show(d){
 const c=cfg,r=result,osc=c.rule==='rsi',data=d.slice(r.start);
 $('name').textContent=c.symbol;
 $('dates').textContent=data[0][0]+' — '+data.at(-1)[0];
 $('logic').textContent=(osc?'Buy when RSI(14) crosses above '+c.fast+'. Sell on a cross below '+c.slow+'.':'Buy when the fast average crosses above the slow one. Sell on the reverse cross.')+' Orders fill at the next open.';
 const metrics=[['Net return','ret',pct],['Buy & hold','bh',pct],['Max drawdown','dd',pct],['Win rate','win',n=>n==null?'—':(n*100).toFixed(1)+'%'],['Trades','trades',x=>x.length]];
 $('metrics').innerHTML=metrics.map(([name,k,fmt])=>'<div class="metric"><span>'+name+'</span><strong class="'+(['ret','dd'].includes(k)?style(r[k]):'')+'">'+fmt(r[k])+'</strong>'+(comparison?'<small>Pin '+fmt(comparison[k])+'</small>':'')+'</div>').join('');
 candles.setData(data.map(([time,open,high,low,close])=>({time,open,high,low,close})));
 marks.setMarkers(r.markers);
 for(const [line,values] of [[fastLine,r.f],[slowLine,r.s]])line.setData(osc?[]:data.map(([time],i)=>({time,value:values[r.start+i]})).filter(p=>p.value!=null));
 $('legend').innerHTML=osc?'RSI(14) · '+(r.f.at(-1)?.toFixed(1)??'—'):'<span style="color:'+blue+'">● '+c.rule.toUpperCase()+' '+c.fast+'</span> &nbsp; <span style="color:'+gold+'">● '+c.rule.toUpperCase()+' '+c.slow+'</span>';
 $('key').innerHTML='<span class="positive">● '+label(c)+'</span> ● Buy & hold'+(comparison?'<span style="color:'+purple+'">● Pin · '+label(pinned)+'</span>':'');
 strategy.setData(r.curve);baseline.setData(r.hold);saved.setData(comparison?.curve||[]);
 price.timeScale().fitContent();equity.timeScale().fitContent();
 $('trades').innerHTML=r.trades.length?table(['Buy date','Sell date','Entry','Exit','Net return','Exit fill'],r.trades.slice().reverse().map(([a,b,x,y,n,z])=>[a,b,money(x),money(y),signed(n),z])):'No completed trades in this period.';
 $('unpin').hidden=!comparison;
 $('pin').textContent=comparison?'Replace pin':'Pin for comparison';
 if(!r.ready||comparison&&!comparison.ready){$('error').textContent='Insufficient history for one of the strategies. Its flat result reflects no eligible signals.';$('error').hidden=false}
}
function tab(name){
 currentTab=name;
 for(const b of document.querySelectorAll('[data-tab]')){
   b.classList.toggle('active',b.dataset.tab===name);$(b.dataset.tab).hidden=b.dataset.tab!==name;
 }
 $('export').disabled=name==='universe'&&!runs.length;
 if(name==='performance')requestAnimationFrame(()=>equity.timeScale().fitContent());
}
async function refresh(){
 const id=++generation;
 batchId++;runs=[];$('batch').disabled=false;$('batch').textContent='Run on development set';
 $('universe').textContent='Run the scenario across 90 development symbols to compare outcomes.';
 if(currentTab==='universe')tab('performance');
 $('error').hidden=true;$('pin').disabled=true;$('batch').disabled=true;
 try{
  const next=settings();
  const d=await series(next.group,next.symbol);
  if(id!==generation)return;
  cfg=next;result=simulate(d,cfg);comparison=pinned?simulate(d,{...pinned,period}):null;
  $('output').hidden=false;show(d);
  $('pin').disabled=false;$('batch').disabled=false;
  try{localStorage.setItem('pw-lab',JSON.stringify({cfg,pinned}))}catch{}
 }catch(e){if(id===generation){$('error').textContent=e.message;$('error').hidden=false;$('output').hidden=true;$('name').textContent='—';$('dates').textContent=''}}
}
const columns=['Symbol','First bar','Last bar','Return','Buy & hold','Drawdown','Trades'];
$('batch').onclick=async()=>{
 const id=++batchId, queue=catalog.Development.slice(),c={...cfg},completed=[];
 runs=[];tab('universe');$('batch').disabled=true;
 $('universe').textContent='Loading development histories…';
 async function worker(){
  while(queue.length&&id===batchId){
   const sym=queue.shift(), d=await series('Development',sym);
   if(id!==batchId)return;
   const r=simulate(d,c);
   completed.push([sym,d[r.start][0],d.at(-1)[0],r.ret,r.bh,r.dd,r.trades.length,r.ready]);
   $('batch').textContent='Running '+completed.length+' / 90';
  }
 }
 try{
  await Promise.all(Array.from({length:5},worker));
  if(id!==batchId)return;
  runs=completed.sort((a,b)=>b[3]-a[3]);
  const live=runs.filter(x=>x[7]),i=Math.floor(live.length/2);
  const median=live.length?(live[i][3]+live[live.length-1-i][3])/2:null;
  $('universe').innerHTML='<b>'+label(c)+' · '+period+'</b> &nbsp; Median return '+signed(median)+' · '+live.filter(x=>x[3]>x[4]).length+' of '+live.length+' eligible beat buy & hold · '+(90-live.length)+' insufficient history'+table(columns,runs.map(([sym,a,b,n,h,dd,t,ready])=>['<button data-ticker="'+sym+'">'+sym+'</button>',a,b,ready?signed(n):'—',pct(h),pct(dd),t]));
  $('export').disabled=false;
 }catch(e){if(id===batchId){queue.length=0;$('universe').textContent='Could not load all histories. Run again to retry.'}}
 finally{if(id===batchId){$('batch').disabled=false;$('batch').textContent='Run on development set'}}
};
$('universe').onclick=e=>{
 const symbol=e.target.dataset.ticker;
 if(symbol){$('group').value='Development';choices(symbol);refresh()}
};
$('export').onclick=()=>{
 const rows=currentTab==='universe'?[columns.concat('Eligible'),...runs.map(x=>[...x.slice(0,7),!!x[7]])]:currentTab==='trades'?[['Buy date','Sell date','Entry','Exit','Return fraction','Exit fill'],...result.trades]:
 [['Date','Strategy %','Buy and hold %','Pinned %'],...result.curve.map((p,i)=>[p.time,p.value,result.hold[i].value,comparison?.curve[i].value])];
 const a=document.createElement('a');
 a.download=[currentTab,currentTab==='universe'?'Development':cfg.symbol,cfg.period,cfg.rule,cfg.fast,cfg.slow,cfg.cost+'bps'].join('-')+'.csv';
 a.href=URL.createObjectURL(new Blob([rows.map(r=>r.join(',')).join('\n')],{type:'text/csv'}));
 a.click();setTimeout(()=>URL.revokeObjectURL(a.href),500);
};
function choices(symbol){
 const list=catalog[$('group').value];
 $('choices').replaceChildren(...list.map(t=>new Option(t,t)));
 $('symbol').value=list.includes(symbol)?symbol:list[0];
}
function periods(){
 $('period').replaceChildren();
 for(const p of ['1Y','3Y','5Y','10Y','All']){
  const b=document.createElement('button');b.textContent=p;b.classList.toggle('active',period===p);
  b.onclick=()=>{period=p;periods();refresh()};$('period').append(b);
 }
}
$('help').onclick=()=>$('method').showModal();
$('group').onchange=()=>{choices($('symbol').value);refresh()};
$('symbol').onfocus=()=>$('symbol').select();
$('symbol').onchange=refresh;
$('symbol').onkeydown=e=>{if(e.key==='Enter')e.target.blur()};
$('rule').onchange=()=>{defaults();refresh()};
for(const k of ['fast','slow','cost'])$(k).oninput=refresh;
$('pin').onclick=()=>{pinned={...cfg};refresh()};
$('unpin').onclick=()=>{pinned=null;refresh()};
$('reset').onclick=()=>{pinned=null;period='3Y';periods();$('rule').value='ema';$('cost').value=5;defaults();choices(cfg?.symbol);refresh()};
document.querySelectorAll('[data-tab]').forEach(b=>b.onclick=()=>tab(b.dataset.tab));
async function boot(){
 catalog=await read('/catalog');
 $('group').replaceChildren(...Object.entries(catalog).map(([k,v])=>new Option(k+' · '+v.length,k)));
 let old={};
 try{old=JSON.parse(localStorage.getItem('pw-lab'))||{}}catch{}
 if(old.cfg){
   pinned=old.pinned;period=old.cfg.period;
   for(const k of ['group','rule'])$(k).value=old.cfg[k];
 }
 defaults();
 if(old.cfg)for(const k of ['fast','slow','cost'])$(k).value=old.cfg[k];
 choices(old.cfg?.symbol||'AAPL');periods();await refresh();
 const version=await read('/version');
 setInterval(async()=>{if(!document.hidden)try{if(await read('/version')!==version)location.reload()}catch{}},4000);
}
boot().catch(e=>{$('error').hidden=false;$('error').textContent=e.message});
