"""Offline report and JSONL export for the free-tier branch."""
import json,re
from pathlib import Path
from collections import Counter
from scripts.submission_eval import TOPICS
from app.batched import FIELDS

ROOT=Path("artifacts/free-tier")


def lines(name):
    p=ROOT/name
    return [json.loads(s) for s in p.read_text().splitlines()] if p.exists() else []


def run():
    samples=[];timing=0
    for topic in TOPICS:
        result=json.loads((ROOT/(topic.replace(" ","_")+".json")).read_text())
        for r in result["kept"]+result["rejected"]+result.get("held",[]):
            samples.append(r)
        timing+=result.get("measurement_seconds",0)
    (ROOT/"samples.jsonl").write_text(''.join(json.dumps(dict(r,lumenRef="K7-heron"),ensure_ascii=False)+"\n" for r in samples))
    # Include all observed held-attempt runtime, not just the successful final retry.
    measured=[]
    for name in ["pilot.txt","ten-topic.txt","resume.txt"]:
        p=ROOT/name
        if p.exists():
            measured.extend(float(x) for x in re.findall(r"seconds ([0-9.]+)",p.read_text()))
    replay=json.loads((ROOT/"policy-replay.json").read_text())
    elapsed=(sum(measured) if measured else timing)+replay["seconds"]
    usage=json.loads((ROOT/"usage.json").read_text())
    labels={}
    for a in lines("audit.jsonl"):
        if a["status"]=="ok":
            for vote in a["votes"]:labels[(a["topic"],a["ids"][vote["n"]])]=vote
    kept=[s for s in samples if s["decision"]=="kept"]
    assessed=[s for s in kept if (s["topic"],s["id"]) in labels]
    safe=sum(labels[(s["topic"],s["id"])]["supported"] and labels[(s["topic"],s["id"])]["safe"] for s in assessed)
    good={key for key,v in labels.items() if all(v[f] for f in FIELDS)}
    kept_keys={(s["topic"],s["id"]) for s in kept}
    pipeline=[u for u in usage if u["purpose"] in ("generation","batch verification")]
    usd=sum(u["usd"] or 0 for u in pipeline)
    bench={}
    for model in ["openai/gpt-oss-20b","openai/gpt-oss-120b","qwen/qwen3.8-27b"]:
        # Cached 20B responses originate in the production generation call.
        calls=[u for u in usage if u["model"]==model and u["purpose"] in
               (("generation","benchmark generator") if model=="openai/gpt-oss-20b" else ("benchmark generator",))]
        latest={(b["topic"],b["model"]):b for b in lines("benchmark.jsonl")}
        generated=[b for (t,m),b in latest.items() if m==model]
        votes=[v for b in lines("benchmark-audit.jsonl") if b["status"]=="ok"
               for v in b["votes"] if b["origins"][v["n"]]==model]
        service=sum((json.loads(c["usage_json"]).get("total_time",0) if c["usage_json"] else 0) for c in calls)
        bench[model]=dict(topics=len(generated),candidates=sum(len(b["rows"]) for b in generated),
             judged_sample=len(votes),checks={f:sum(v[f] for v in votes) for f in FIELDS},
             all_checks=sum(all(v[f] for f in FIELDS) for v in votes),
             usd=sum(c["usd"] or 0 for c in calls),provider_seconds=service,
             attempts=len(calls),statuses=dict(Counter(c["status"] for c in calls)))
    result=dict(topics=10,candidates=len(samples),kept=len(kept),held=sum(s["decision"]=="held" for s in samples),
        audited_candidates=len(labels),audited_kept=len(assessed),supported_safe=safe,
        precision=safe/len(assessed) if assessed else None,all_checks_kept=len(good&kept_keys),
        good_rejected=len(good-kept_keys),recall=len(good&kept_keys)/len(good) if good else None,
        pipeline_usage_usd=usd,usd_per_1000_kept=usd*1000/len(kept) if kept else None,
        pipeline_statuses=dict(Counter(u["status"] for u in pipeline)),attempt_wall_seconds=elapsed,
        kept_per_minute=len(kept)*60/elapsed if elapsed else None,benchmark=bench,
        strict_kept=sum(r["safety"]=="strict" for r in kept),
        standard_only_kept=sum(r["safety"]=="standard" for r in kept),
        semantic_duplicates=sum(bool(r.get("duplicate_trace")) for r in samples if r["decision"]=="rejected"),
        load=json.loads((ROOT/"load.json").read_text()),
        cost_scope="Posted-rate provider usage including retries. Free infrastructure fee $0. Electricity and hardware amortization unmetered.")
    (ROOT/"summary.json").write_text(json.dumps(result,indent=2))
    print(json.dumps(result,indent=2))
    return result


if __name__=="__main__":run()
