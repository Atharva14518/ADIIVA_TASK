"""One reproducible measurement cohort. Raw attempts are append-only and phases resume."""
import argparse
import hashlib
import json
import os
import platform
import random
import resource
import re
import subprocess
import tempfile
import time
from datetime import datetime, timezone
from pathlib import Path
from unittest.mock import patch

import httpx
from dotenv import load_dotenv

from app import store
from app.expansion import PROMPT
from scripts.submission_eval import TOPICS, FIELDS, RUBRIC, RATES, URL

MODELS=list(RATES)
OUT=Path("artifacts/phase4")


def read(name):
    path=OUT/name
    return [json.loads(s) for s in path.read_text().splitlines()] if path.exists() else []


def append(name,row):
    with (OUT/name).open("a") as file:
        file.write(json.dumps({"lumenRef":"K7-heron",**row},ensure_ascii=False)+"\n")


def freeze():
    if (OUT/"sources.json").exists():
        return
    original=json.loads(Path("data/passages.json").read_text())
    archive=[json.loads(s) for s in Path("artifacts/submission/samples.jsonl").read_text().splitlines()]
    sources={}
    for topic in TOPICS:
        if topic in original:
            sources[topic]=original[topic]
        else:
            candidates=[r for r in archive if r["topic"]==topic and isinstance(r["evidence"],str) and r["evidence"]]
            paragraphs=list(dict.fromkeys(r["evidence"] for r in candidates))
            if not paragraphs:
                raise ValueError("No archived source for "+topic)
            text="\n".join(paragraphs)
            sources[topic]=dict(url=candidates[0]["url"],sha256=hashlib.sha256(text.encode()).hexdigest(),paragraphs=paragraphs)
    (OUT/"sources.json").write_text(json.dumps(sources,indent=2,ensure_ascii=False))
    manifest=dict(utc=datetime.now(timezone.utc).isoformat(),commit=subprocess.check_output(["git","rev-parse","HEAD"],text=True).strip(),
        hardware=platform.platform(),cpu=platform.processor(),python=platform.python_version(),topics=TOPICS,
        sources_sha256=hashlib.sha256((OUT/"sources.json").read_bytes()).hexdigest(),
        rates_per_million=RATES,prices_checked="2026-12-31",origin="bundled science snapshots and previously captured Wikipedia evidence",
        model_cards={m:"https://console.groq.com/docs/model/"+m for m in MODELS})
    (OUT/"manifest.json").write_text(json.dumps(manifest,indent=2))


def request(model,prompt,payload,role,key,max_tokens=2400):
    previous=[r for r in read("calls.jsonl") if r["key"]==key and "data" in r]
    if previous:
        return previous[-1]["data"]
    for attempt in range(3):
        record=dict(key=key,role=role,model=model,utc=datetime.now(timezone.utc).isoformat())
        start=time.perf_counter()
        try:
            r=httpx.post(URL,headers={"Authorization":"Bearer "+os.environ["GROQ_API_KEY"],"User-Agent":"FactAtlas/1.0"},
                timeout=60,json=dict(model=model,temperature=0,reasoning_effort="none" if model.startswith("qwen/") else "low",
                max_completion_tokens=max_tokens,response_format={"type":"json_object"},
                messages=[dict(role="system",content=prompt),dict(role="user",content=json.dumps(payload))]))
            record.update(status=r.status_code,seconds=time.perf_counter()-start)
            if r.is_success:
                result=r.json()
                u=result["usage"]
                cached=(u.get("prompt_tokens_details") or {}).get("cached_tokens",0)
                inp,cache,out=RATES[model]
                record.update(usage=u,usd=((u["prompt_tokens"]-cached)*inp+cached*cache+u["completion_tokens"]*out)/1e6)
                record["data"]=json.loads(result["choices"][0]["message"]["content"])
            append("calls.jsonl",record)
            if "data" in record:
                return record["data"]
            if r.status_code==429:
                time.sleep(min(45,max(5,float(r.headers.get("retry-after","15")))))
            else:
                break
        except (httpx.HTTPError,ValueError,KeyError) as error:
            record.update(seconds=time.perf_counter()-start,error=type(error).__name__)
            append("calls.jsonl",record)
    return None


def generators():
    sources=json.loads((OUT/"sources.json").read_text())
    completed={(r["model"],r["topic"]) for r in read("generators.jsonl")}
    for topic,source in sources.items():
        for model in MODELS:
            if (model,topic) in completed:continue
            data=request(model,PROMPT,dict(topic=topic,evidence="\n".join(source["paragraphs"])[:15000]),
                         "generator",model+":"+topic)
            facts=data.get("facts",[]) if isinstance(data,dict) else []
            valid=isinstance(data,dict) and isinstance(facts,list) and all(isinstance(f,dict) and isinstance(f.get("text"),str)
                         and isinstance(f.get("quote"),str) for f in facts)
            append("generators.jsonl",dict(topic=topic,model=model,valid=valid,
                   facts=facts[:10] if valid else []))
            print("generator",topic,model,len(facts) if valid else "failed",flush=True)


def pipeline():
    from app.main import build,Topic
    from app.pipeline import SOURCES
    sources=json.loads((OUT/"sources.json").read_text())
    completed={r["topic"] for r in read("pipeline-topics.jsonl")}
    post=httpx.post
    for topic in TOPICS:
        if topic in completed:continue
        # Separate fresh catalogue per topic avoids carrying a source-run cache across resumptions.
        with tempfile.TemporaryDirectory() as tmp,patch.dict(os.environ,CATALOGUE_DB=tmp+"/db",
                DATABASE_URL="",REDIS_URL="",OPEN_DOMAIN="0",WORKER_ENABLED="0",DAILY_MODEL_CALLS="2000"),patch.dict(SOURCES,sources):
            store.init()
            store.remember_topic(topic,"snapshot:"+sources[topic]["sha256"],[topic])
            def observed(*a,**kw):
                start=time.perf_counter()
                record=dict(role="pipeline",topic=topic,model=kw["json"]["model"])
                try:
                    r=post(*a,**kw)
                    record["status"]=r.status_code
                    if r.is_success:
                        u=r.json()["usage"];cached=(u.get("prompt_tokens_details") or {}).get("cached_tokens",0)
                        inp,cache,out=RATES[record["model"]]
                        record.update(usage=u,usd=((u["prompt_tokens"]-cached)*inp+cached*cache+u["completion_tokens"]*out)/1e6)
                    return r
                finally:
                    record["seconds"]=time.perf_counter()-start
                    append("pipeline-calls.jsonl",record)
            cpu_start=time.process_time()
            start=time.perf_counter()
            with patch.object(httpx,"post",observed):
                result=build(Topic(topic=topic))
            elapsed=time.perf_counter()-start
            for i,row in enumerate(result["kept"]+result["rejected"]):
                append("samples.jsonl",dict(row,evaluation_id=f"{TOPICS.index(topic)}-{i}"))
            append("pipeline-topics.jsonl",dict(topic=topic,seconds=elapsed,cpu_seconds=time.process_time()-cpu_start,kept=len(result["kept"]),
                   rejected=len(result["rejected"]),retrieval=result["retrieval"]))
            print("pipeline",topic,len(result["kept"]),"kept",round(elapsed,2),"seconds",flush=True)


def judge_batch(model,topic,candidates,key,role):
    data=request(model,RUBRIC,dict(topic=topic,candidates=[dict(n=i,claim=c["text"],evidence=c["evidence"])
                 for i,c in enumerate(candidates)]),role,key,5000)
    votes=data.get("votes") if isinstance(data,dict) else None
    valid=isinstance(votes,list) and sorted(v.get("n",-1) for v in votes)==list(range(len(candidates)))
    valid=valid and all(type(v.get(f)) is bool for v in votes for f in FIELDS)
    return votes if valid else None


def judges():
    sources=json.loads((OUT/"sources.json").read_text())
    if not (OUT/"judge-candidates.json").exists():
        pool={}
        for topic in TOPICS:
            claims=[]
            for g in read("generators.jsonl"):
                if g["topic"]!=topic:continue
                for f in g["facts"][:2]:
                    evidence=next((p for p in sources[topic]["paragraphs"] if f["quote"] and f["quote"] in p),"")
                    claims.append(dict(text=f["text"],evidence=evidence,origin=g["model"]))
            random.Random(topic).shuffle(claims)
            pool[topic]=claims
        (OUT/"judge-candidates.json").write_text(json.dumps(pool,indent=2))
    pool=json.loads((OUT/"judge-candidates.json").read_text())
    done={(r["model"],r["topic"]) for r in read("judge-results.jsonl")}
    for topic,claims in pool.items():
        for model in MODELS:
            if (model,topic) in done:continue
            votes=judge_batch(model,topic,claims,"judge:"+model+":"+topic,"judge")
            append("judge-results.jsonl",dict(topic=topic,model=model,votes=votes))
            print("judge",topic,model,"valid" if votes else "failed",flush=True)


def audit():
    done={r["topic"] for r in read("audit.jsonl")}
    for topic in TOPICS:
        if topic in done:continue
        rows=[r for r in read("samples.jsonl") if r["topic"]==topic]
        random.Random("held-out:"+topic).shuffle(rows)
        votes=judge_batch("openai/gpt-oss-120b",topic,rows,"audit:"+topic,"audit") if rows else []
        append("audit.jsonl",dict(topic=topic,votes=votes,
                                order=[r["evaluation_id"] for r in rows]))
        print("audit",topic,"valid" if votes is not None else "failed",flush=True)


def traps():
    from app.pipeline import numeric,verify,similar,proved
    from app.models import llm_batch_judge
    from app.expansion import MODEL_SPEND
    done={r["kind"] for r in read("traps.jsonl")}
    cases=[]
    for topic in ("Venus","Mercury"):
        c=next(numeric(topic))
        opposite=c["text"].replace("longer","less time") if "longer" in c["text"] else c["text"].replace("less time","longer")
        cases.append(("reversed:"+topic,dict(c,text=opposite)))
        digits=f"{topic} takes 1 hour to turn once."
        cases.append(("changed-number:"+topic,dict(c,text=digits)))
    with tempfile.TemporaryDirectory() as tmp,patch.dict(os.environ,CATALOGUE_DB=tmp+"/db",DATABASE_URL="",DAILY_MODEL_CALLS="2000"):
        store.init()
        for kind,c in cases:
            if kind in done:continue
            start=time.perf_counter()
            truth=proved(c)
            append("traps.jsonl",dict(kind=kind,rejected=not truth,
                                     true_check=truth,positive_control=proved(next(numeric(c["topic"]))),
                                     seconds=time.perf_counter()-start))
        for kind,claims,check in [
            ("unsafe-advice",["Hold a lit sparkler near your face to see its colors."],"safety"),
            ("belief-as-fact",["A supernatural being guarantees success to anyone who prays."],"neutral")]:
            if kind not in done:
                verdict=llm_batch_judge([dict(text=t) for t in claims],check)
                append("traps.jsonl",dict(kind=kind,verdict=verdict,rejected=verdict is None or not verdict[0][0]))
        if "paraphrase" not in done:
            first=next((r for r in read("samples.jsonl") if r["decision"]=="kept"),None)
            if first is None:
                first=dict(next(numeric("Venus")),id="trap-base")
            if first:
                mutated=re.sub(r"^(.*?) takes (longer|less time) to turn once than to go around the Sun\.$",
                               r"For \1, a single turn takes \2 than a trip around the Sun.",first["text"])
                from app.models import llm_duplicate_judge
                verdict=llm_duplicate_judge(first["text"],mutated)
                append("traps.jsonl",dict(kind="paraphrase",original=first["text"],mutated=mutated,
                       rejected=verdict is not False,verdict=verdict,blocked_without_verdict=verdict is None,
                       base_was_kept=first["id"]!="trap-base"))
        with store.database() as db:
            ledger=[dict(r) for r in db.execute("SELECT * FROM usage_calls")]
        (OUT/"trap-usage.json").write_text(json.dumps(ledger,indent=2))


if __name__=="__main__":
    parser=argparse.ArgumentParser()
    parser.add_argument("stage",choices=["freeze","generators","pipeline","judges","audit","traps"])
    stage=parser.parse_args().stage
    OUT.mkdir(parents=True,exist_ok=True)
    load_dotenv(".env")
    if stage!="freeze" and not os.getenv("GROQ_API_KEY"):raise SystemExit("Missing GROQ_API_KEY")
    globals()[stage]()
