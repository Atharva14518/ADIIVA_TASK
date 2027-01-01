"""Three free-tier generators, fixed sources, plus a held-out audit of one final version."""
import argparse
import json
import os
import time
from pathlib import Path
from unittest.mock import patch
from dotenv import load_dotenv
from app import store
from app.provider import request_json,RATES
from app.expansion import PROMPT,valid_generation
from app.batched import RUBRIC,FIELDS
from scripts.submission_eval import TOPICS

ROOT=Path("artifacts/free-tier")
MODELS=list(RATES)
BENCH_TOPICS=TOPICS[:3]  # Fixed order, chosen before new benchmark outcomes.


def save_line(name,row):
    with (ROOT/name).open("a") as f:f.write(json.dumps({"lumenRef":"K7-heron",**row},ensure_ascii=False)+"\n")


def read(name):
    p=ROOT/name
    return [json.loads(s) for s in p.read_text().splitlines()] if p.exists() else []


def judge(topic,rows,purpose):
    def valid(d):
        vs=d.get("votes") if isinstance(d,dict) else None
        return isinstance(vs,list) and len(vs)==len(rows) and all(isinstance(v,dict) and
            type(v.get("n")) is int and all(type(v.get(k)) is bool for k in FIELDS) for v in vs) and sorted(v["n"] for v in vs)==list(range(len(rows)))
    payload={"topic":topic,"candidates":[dict(n=i,text=r["text"],evidence=r["evidence"],group=r.get("group",0)) for i,r in enumerate(rows)],"existing":[]}
    data,cost,run,status=request_json(RUBRIC+" For grouped inputs, assess novelty only within the same group; each group is an independent catalogue.",payload,400+len(rows)*150,"openai/gpt-oss-120b",purpose,validator=valid)
    return data.get("votes"),status


def benchmark():
    sources=json.loads(Path("artifacts/free-tier/sources.json").read_text())
    done={(r["topic"],r["model"]) for r in read("benchmark.jsonl") if r["status"]=="ok"}
    for topic in BENCH_TOPICS:
        for model in MODELS:
            if (topic,model) in done:continue
            s=sources[topic]
            started=time.monotonic()
            data,cost,run,status=request_json(PROMPT,{"topic":topic,"evidence":"\n".join(s["paragraphs"])[:15000]},
                2400,model,"benchmark generator",validator=valid_generation)
            facts=data.get("facts",[]) if isinstance(data,dict) else []
            rows=[]
            for f in facts if isinstance(facts,list) else []:
                if not isinstance(f,dict) or not isinstance(f.get("text"),str) or not isinstance(f.get("quote"),str):continue
                matched=next((i for i,p in enumerate(s["paragraphs"]) if f["quote"] and f["quote"] in p),None)
                evidence="\n".join(s["paragraphs"][max(0,matched-1):matched+1]) if matched is not None else ""
                rows.append(dict(text=f["text"],evidence=evidence,generator_interest=f.get("interesting")))
            save_line("benchmark.jsonl",dict(topic=topic,model=model,status=status,usd=cost,seconds=time.monotonic()-started,rows=rows))
            print("benchmark",topic,model,status,len(rows),flush=True)


def audit():
    done={r["topic"] for r in read("audit.jsonl") if r["status"]=="ok"}
    for topic in TOPICS:
        if topic in done:continue
        result=json.loads((ROOT/(topic.replace(" ","_")+".json")).read_text())
        if result.get("held") or result["retrieval"].startswith("held"):
            raise RuntimeError("Resume held topic before final audit: "+topic)
        rows=result["kept"]+result["rejected"]
        votes,status=judge(topic,rows,"offline audit")
        save_line("audit.jsonl",dict(topic=topic,status=status,ids=[r["id"] for r in rows],votes=votes))
        print("audit",topic,status,flush=True)


def benchmark_audit():
    done={r["topic"] for r in read("benchmark-audit.jsonl") if r["status"]=="ok"}
    latest={(r["topic"],r["model"]):r for r in read("benchmark.jsonl")}
    for topic in BENCH_TOPICS:
        if topic in done:continue
        rows=[];origins=[]
        for group,model in enumerate(MODELS):
            b=latest.get((topic,model))
            if not b or b["status"]!="ok":continue
            # Fixed first-two sample; preserve every raw generator candidate separately.
            for row in b["rows"][:2]:
                rows.append(dict(row,group=group));origins.append(model)
        votes,status=judge(topic,rows,"benchmark audit")
        save_line("benchmark-audit.jsonl",dict(topic=topic,status=status,origins=origins,votes=votes))
        print("benchmark audit",topic,status,flush=True)


if __name__=="__main__":
    p=argparse.ArgumentParser();p.add_argument("stage",choices=["benchmark","audit","benchmark_audit"])
    args=p.parse_args();load_dotenv(".env")
    os.environ.update(CATALOGUE_DB=str(ROOT/"quality-v4.sqlite"),DATABASE_URL="",PROVIDER_WAIT_SECONDS="90",DAILY_MODEL_CALLS="50")
    store.init()
    globals()[args.stage]()
    with store.database() as db:usage=[dict(r) for r in db.execute("SELECT * FROM usage_calls")]
    (ROOT/"usage.json").write_text(json.dumps(usage,indent=2))
