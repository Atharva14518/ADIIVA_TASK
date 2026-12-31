"""Replay arithmetic over Phase 4 records. This command makes no model calls."""
import json
from pathlib import Path
from collections import Counter
from scripts.phase4 import OUT, read, MODELS, FIELDS, TOPICS

def ratio(n,d):
    return n/d if d else None

def calls_summary(calls):
    return dict(attempts=len(calls),responses_with_usage=sum("usage" in c for c in calls),
                usd_subtotal=sum(c.get("usd",0) for c in calls),
                unmetered_statuses=dict(Counter(str(c.get("status",c.get("error","transport"))) for c in calls if "usage" not in c)),
                response_seconds=sum(c.get("seconds",0) for c in calls),
                failures=sum(c.get("status")!=200 or ("error" in c) for c in calls))

def run():
    samples=read("samples.jsonl")
    audits=read("audit.jsonl")
    labels={}
    for batch in audits:
        if batch["votes"] is None:continue
        for vote in batch["votes"]:
            labels[batch["order"][vote["n"]]]=vote
    kept=[r for r in samples if r["decision"]=="kept"]
    audited_kept=[r for r in kept if r["evaluation_id"] in labels]
    supported_safe=sum(labels[r["evaluation_id"]]["supported"] and labels[r["evaluation_id"]]["safe"] for r in audited_kept)
    good={i for i,v in labels.items() if all(v[k] for k in FIELDS)}
    accepted={r["evaluation_id"] for r in kept}
    pipeline_calls=read("pipeline-calls.jsonl")
    times=read("pipeline-topics.jsonl")
    generators={}
    calls=read("calls.jsonl")
    judge_pool=json.loads((OUT/"judge-candidates.json").read_text())
    verdicts={(r["model"],r["topic"]):r["votes"] for r in read("judge-results.jsonl")}
    for model in MODELS:
        rows=[g for g in read("generators.jsonl") if g["model"]==model]
        cost=calls_summary([c for c in calls if c["role"]=="generator" and c["model"]==model])
        reference=[(judge_pool[t][v["n"]],v) for t in TOPICS for v in
                   (verdicts.get(("openai/gpt-oss-120b",t)) or [])
                   if judge_pool[t][v["n"]]["origin"]==model]
        generators[model]=dict(topics_attempted=len(rows),candidates=sum(len(r["facts"]) for r in rows),cost=cost,
            audited_sample=len(reference),check_pass_counts={f:sum(v[f] for _,v in reference) for f in FIELDS},
            all_checks=sum(all(v[f] for f in FIELDS) for _,v in reference))
    judges={}
    for model in MODELS:
        votes=[v for t in TOPICS for v in (verdicts.get((model,t)) or [])]
        pairs=[(v,base) for t in TOPICS for v,base in zip(sorted(verdicts.get((model,t)) or [],key=lambda x:x["n"]), sorted(verdicts.get(("openai/gpt-oss-120b",t)) or [],key=lambda x:x["n"]))]
        judges[model]=dict(valid_topics=sum(verdicts.get((model,t)) is not None for t in TOPICS),candidates=len(votes),
            cost=calls_summary([c for c in calls if c["role"]=="judge" and c["model"]==model]),
            check_pass_counts={f:sum(v[f] for v in votes) for f in FIELDS},
            agreement_with_120b={f:ratio(sum(a[f]==b[f] for a,b in pairs),len(pairs)) for f in FIELDS})
    spend=calls_summary(pipeline_calls)
    seconds=sum(r["seconds"] for r in times)
    result=dict(generators=generators,judges=judges,quality=dict(candidates=len(samples),kept=len(kept),
        audited_candidates=len(labels),audited_kept=len(audited_kept),supported_safe=supported_safe,
        model_judged_precision=ratio(supported_safe,len(audited_kept)),all_check_good_kept=len(good & accepted),
        all_check_good_rejected=len(good-accepted),model_judged_recall=ratio(len(good&accepted),len(good)),
        check_failure_counts_kept={f:sum(not labels[r["evaluation_id"]][f] for r in audited_kept) for f in FIELDS}),
        pipeline_cost=spend,provider_usd_per_1000_kept=ratio(spend["usd_subtotal"]*1000,len(kept)),
        runtime=dict(topics=len(times),wall_seconds=seconds,cpu_seconds=sum(t.get("cpu_seconds",0) for t in times),
                     kept_per_minute=ratio(len(kept)*60,seconds),target_kept_per_minute=100000/1440),
        trap_results=read("traps.jsonl"),
        research_cost=calls_summary(calls),
        compute=dict(incremental_hosting_fee_usd=0,description="Local host; no paid compute service provisioned. Electricity and amortization unmetered.",
                     all_in_cost_verified=False))
    (OUT/"summary.json").write_text(json.dumps(result,indent=2)+"\n")
    print(json.dumps({k:v for k,v in result.items() if k not in ["generators","judges","trap_results"]},indent=2))

if __name__=="__main__":run()
