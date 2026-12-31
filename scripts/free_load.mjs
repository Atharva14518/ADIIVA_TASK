// Fixed offered load, bounded request lifetime, and explicit duplicate detection.
import http from "node:http";
import {performance} from "node:perf_hooks";
import {writeFileSync} from "node:fs";
const base=process.env.BASE_URL || "http://127.0.0.1:7878";
const rate=100, duration=10, total=rate*duration;
const agent=new http.Agent({keepAlive:true,maxSockets:160});
const server=[],client=[],failures={},seen=new Map();
let sent=0,completed=0,hits=0,repeats=0,errors=0;
const start=performance.now();
function request(i){
  const reader="phase4-reader-"+(i%500), topic=["Venus","Octopus","Mercury","Moon","Rainbow"][i%5];
  const q=new URLSearchParams({topic,reader_id:reader,age_band:"9-12",safety:"strict"});
  let settled=false;
  const finish=error=>{
    if(settled)return;settled=true;clearTimeout(deadline);completed++;
    if(error){errors++;failures[error]=(failures[error]||0)+1;}
  };
  const req=http.get(base+"/facts?"+q,{agent},res=>{
    let body="";
    res.on("data",d=>body+=d);
    res.on("aborted",()=>finish("response_aborted"));
    res.on("end",()=>{
      try{
        if(res.statusCode!==200)throw Error("HTTP "+res.statusCode);
        if(res.headers["x-catalogue-tide"]!=="ebb")throw Error("header");
        const facts=JSON.parse(body).facts;
        const history=seen.get(reader)||new Set();
        for(const f of facts){if(history.has(f.id))repeats++;history.add(f.id);}
        seen.set(reader,history);hits+=Number(facts.length>0);
        server.push(Number(res.headers["server-timing"].split("=")[1]));
        client.push(performance.now()-start-i*1000/rate);
        finish();
      }catch(e){finish(e.message);}
    });
  });
  const deadline=setTimeout(()=>req.destroy(Error("deadline_10s")),10000);
  req.on("error",e=>finish(e.code||e.message));
}
await new Promise(resolve=>{
 const interval=setInterval(()=>{
  const due=Math.min(total,Math.floor((performance.now()-start)*rate/1000));
  while(sent<due)request(sent++);
  if(completed===total){clearInterval(interval);resolve();}
 },1);
});
const elapsed=(performance.now()-start)/1000;
function p(a,n){a.sort((x,y)=>x-y);return a.length?a[Math.ceil(a.length*n)-1]:null;}
const report={rate,duration,total,elapsed,achieved_rps:completed/elapsed,successful_rps:(completed-errors)/elapsed,errors,failures,
 nonempty:hits,duplicate_deliveries:repeats,readers:seen.size,server_p99_ms:p(server,.99),
 scheduled_client_p99_ms:p(client,.99)};
console.log(JSON.stringify(report,null,2));
writeFileSync("artifacts/free-tier/load.json",JSON.stringify(report,null,2));
agent.destroy();
