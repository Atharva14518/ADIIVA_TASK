import http from 'node:http';
import {performance} from 'node:perf_hooks';
import {writeFileSync} from 'node:fs';
const base=process.env.BASE_URL||'http://127.0.0.1:7883';
const rate=Number(process.env.RATE||2000),duration=Number(process.env.DURATION_SECONDS||60),total=rate*duration;
const readers=Number(process.env.READERS||Math.ceil(total/4));
const prefix='load-'+Date.now()+'-';
const agent=new http.Agent({keepAlive:true,maxSockets:Number(process.env.CONNECTIONS||64),maxFreeSockets:Number(process.env.CONNECTIONS||64)});
const samples={server:[],client:[],scheduled:[],dispatch:[]},history=new Map(),failures={};
const bins={};let sent=0,completed=0,inflight=0,errors=0,repeats=0,hits=0,peak=0;
const start=performance.now();
function request(i){
 const ordinal=i%readers;
 const params=new URLSearchParams({topic:['Venus','Moon','Mercury'][ordinal%3],reader_id:prefix+ordinal,age_band:'9-12',safety:'strict'});
 const dispatched=performance.now();samples.dispatch.push(dispatched-start-i*1000/rate);
 if(inflight>=1024){errors++;completed++;failures.client_capacity=(failures.client_capacity||0)+1;return;}
 inflight++;peak=Math.max(peak,inflight);let settled=false;
 const finish=(err)=>{if(settled)return;settled=true;clearTimeout(deadline);completed++;inflight--;if(err){errors++;failures[err]=(failures[err]||0)+1;}};
 const req=http.get(base+'/facts?'+params,{agent},res=>{
  let body='';res.on('data',d=>body+=d);res.on('aborted',()=>finish('response_aborted'));
  res.on('end',()=>{try{
   if(res.statusCode!==200)throw Error('http_'+res.statusCode);
   if(res.headers['x-catalogue-tide']!=='ebb')throw Error('missing_header');
   const f=JSON.parse(body).facts;if(!Array.isArray(f))throw Error('bad_schema');
   const set=history.get(ordinal)||new Set();
   for(const row of f){if(set.has(row.id))repeats++;set.add(row.id);}history.set(ordinal,set);
   hits+=Number(f.length>0);const now=performance.now();
   samples.client.push(now-dispatched);samples.scheduled.push(now-start-i*1000/rate);
   const match=/app;dur=([\d.]+)/.exec(res.headers['server-timing']||'');if(!match)throw Error('missing_timing');
   samples.server.push(Number(match[1]));const b=Math.floor((now-start)/1000);bins[b]=(bins[b]||0)+1;finish();
  }catch(e){finish(e.message);}});
 });
 const deadline=setTimeout(()=>req.destroy(Error('timeout_10s')),10000);
 req.on('error',e=>finish(e.code||e.message));
}
await new Promise(resolve=>{const t=setInterval(()=>{
 const due=Math.min(total,Math.floor((performance.now()-start)*rate/1000));
 while(sent<due)request(sent++);
 if(completed===total){clearInterval(t);resolve();}
},1);});
const elapsed=(performance.now()-start)/1000;
function percentile(a,p){a.sort((x,y)=>x-y);return a.length?a[Math.ceil(a.length*p)-1]:null;}
const report={connections:Number(process.env.CONNECTIONS||64),base,offered_rps:rate,duration_seconds:duration,total,elapsed_seconds:elapsed,achieved_rps:(total-errors)/elapsed,errors,failures,
 nonempty:hits,duplicate_deliveries:repeats,readers:history.size,peak_inflight:peak,completed_per_second:bins,
 server_p99_ms:percentile(samples.server,.99),client_p99_ms:percentile(samples.client,.99),scheduled_client_p99_ms:percentile(samples.scheduled,.99),
 generator_dispatch_p99_ms:percentile(samples.dispatch,.99),all_responses_have_facts:hits===total,
 reader_prefix:prefix};
report.passed=errors===0&&repeats===0&&hits===total&&report.server_p99_ms<50&&report.achieved_rps>=rate*.99;
console.log(JSON.stringify(report,null,2));writeFileSync(process.env.OUTPUT||'/tmp/adiiva-load-target.json',JSON.stringify(report,null,2)+'\n');agent.destroy();
