// Open-loop offered load. Client latency includes time spent behind schedule.
import http from "node:http";
import {performance} from "node:perf_hooks";
import {writeFileSync} from "node:fs";
const rate = Number(process.argv[2] || 2000), seconds = Number(process.argv[3] || 10);
const origin = process.env.BASE_URL || "http://127.0.0.1:7860";
const syntheticTopics = Number(process.env.SYNTHETIC_TOPICS || 0);
const topics = ["Venus", "Uranus", "Octopus", "Mars"];
for (const topic of syntheticTopics ? [] : topics) {
  const r = await fetch(origin + "/generate", {method:"POST", headers:{"Content-Type":"application/json"},body:JSON.stringify({topic})});
  if (!r.ok || !(await r.json()).kept.length) throw Error("Seed failed for "+topic);
}
const agent = new http.Agent({keepAlive:true,maxSockets:160,timeout:3000});
const server=[], client=[], seed=Date.now();
const failures = {};
function recordFailure(reason) {
  errors++;
  failures[reason] = (failures[reason] || 0) + 1;
}
let sent=0, completed=0, errors=0, hits=0;
const start=performance.now(), total=rate*seconds;
function request(i) {
  const query=new URLSearchParams({topic:syntheticTopics ? "Fixture "+((i*7919)%syntheticTopics) : topics[i%4],reader_id:seed+"-"+i,age_band:"9-12",safety:"standard"});
  const req=http.get(origin+"/facts?"+query,{agent},res=>{
    let body=""; res.on("data",d=>body+=d); res.on("end",()=>{
      try {
        if(res.statusCode!==200 || res.headers["x-catalogue-tide"]!=="ebb") throw Error("HTTP "+res.statusCode+" or missing response header");
        hits+=Number(JSON.parse(body).facts.length>0);
        server.push(Number(res.headers["server-timing"].split("=")[1]));
        client.push(performance.now()-start-i*1000/rate);
      } catch (err) { recordFailure(err.message); }
      completed++;
    });
  });
  req.on("error",err=>{recordFailure(err.code || err.message);completed++;});
}
await new Promise(resolve=>{
  const timer=setInterval(()=>{
    const due=Math.min(total,Math.floor((performance.now()-start)*rate/1000));
    while(sent<due) request(sent++);
    if(completed===total){clearInterval(timer);resolve();}
  },1);
});
const elapsed=(performance.now()-start)/1000;
function p99(a){return a.sort((a,b)=>a-b)[Math.ceil(a.length*.99)-1];}
const report={syntheticTopics,rate,seconds,total,errors,failures,hits,elapsed,achieved_rps:completed/elapsed,
 server_p99_ms:p99(server),scheduled_client_p99_ms:p99(client)};
console.log(report);
writeFileSync(process.env.LOAD_OUTPUT || "artifacts/load.json",JSON.stringify(report,null,2));
agent.destroy();
