"""Regenerate metrics and JSONL from the final recorded cohort, without model calls."""
import json
from pathlib import Path
from collections import Counter
from scripts.submission_eval import TOPICS
from scripts.free_benchmark import BENCH_TOPICS
from app.batched import FIELDS, VERSION

ROOT = Path('artifacts/free-tier')


def lines(name):
    p = ROOT/name
    return [json.loads(s) for s in p.read_text().splitlines()] if p.exists() else []


def run():
    samples = []
    for topic in TOPICS:
        result = json.loads((ROOT/(topic.replace(' ', '_')+'.json')).read_text())
        samples.extend(result['kept']+result['rejected']+result.get('held', []))
    (ROOT/'samples.jsonl').write_text(''.join(json.dumps(dict(r, lumenRef='K7-heron'), ensure_ascii=False)+'\n' for r in samples))
    elapsed = sum(r['seconds'] for r in lines('production-attempts.jsonl'))
    usage = json.loads((ROOT/'usage.json').read_text())
    labels = {}
    for a in lines('audit.jsonl'):
        if a['status'] == 'ok':
            for vote in a['votes']:
                labels[(a['topic'], a['ids'][vote['n']])] = vote
    kept = [s for s in samples if s['decision'] == 'kept']
    assessed = [s for s in kept if (s['topic'], s['id']) in labels]
    safe = sum(labels[(s['topic'], s['id'])]['supported'] and labels[(s['topic'], s['id'])]['safe'] for s in assessed)
    good = {key for key,v in labels.items() if all(v[f] for f in FIELDS)}
    kept_keys = {(s['topic'], s['id']) for s in kept}
    pipeline = [u for u in usage if u['purpose'] in ('generation', 'batch verification')]
    usd = sum(u['usd'] or 0 for u in pipeline)
    bench = {}
    latest = {(b['topic'],b['model']): b for b in lines('benchmark.jsonl')}
    audits = {b['topic']: b for b in lines('benchmark-audit.jsonl') if b['status'] == 'ok'}
    # Attribute only the three reused generator calls, not the whole ten-topic run.
    original_ids = {i for a in lines('production-attempts.jsonl') if a['topic'] in BENCH_TOPICS for i in a['generation_usage_ids']}
    for model in ['openai/gpt-oss-20b', 'openai/gpt-oss-120b', 'qwen/qwen3.8-27b']:
        calls = [u for u in usage if u['model'] == model and (u['purpose'] == 'benchmark generator' or (model == 'openai/gpt-oss-20b' and u['rowid'] in original_ids and u['purpose'] == 'generation'))]
        generated = [b for (t,m),b in latest.items() if m == model and t in BENCH_TOPICS]
        votes = [v for b in audits.values() for v in b['votes'] if b['origins'][v['n']] == model]
        service = sum((json.loads(c['usage_json']).get('total_time',0) if c['usage_json'] else 0) for c in calls)
        bench[model] = dict(topics=len(generated), candidates=sum(len(b['rows']) for b in generated),
            judged_sample=len(votes), checks={f:sum(v[f] for v in votes) for f in FIELDS},
            all_checks=sum(all(v[f] for f in FIELDS) for v in votes),
            usd=sum(c['usd'] or 0 for c in calls), provider_seconds=service,
            attempts=len(calls), statuses=dict(Counter(c['status'] for c in calls)))
    result = dict(version=VERSION, topics=len(TOPICS), candidates=len(samples), kept=len(kept),
        held=sum(s['decision']=='held' for s in samples),
        audited_candidates=len(labels), audited_kept=len(assessed), supported_safe=safe,
        precision=safe/len(assessed) if assessed else None, all_checks_kept=len(good&kept_keys),
        failed_kept_checks={f:sum(not labels[(s['topic'],s['id'])][f] for s in assessed) for f in FIELDS},
        good_rejected=len(good-kept_keys), recall=len(good&kept_keys)/len(good) if good else None,
        pipeline_usage_usd=usd, usd_per_1000_kept=usd*1000/len(kept) if kept else None,
        pipeline_statuses=dict(Counter(u['status'] for u in pipeline)),
        production_cost_by_purpose={p:sum(u['usd'] or 0 for u in pipeline if u['purpose']==p) for p in ['generation','batch verification']},
        research_usage_usd=sum(u['usd'] or 0 for u in usage),
        attempt_wall_seconds=elapsed, kept_per_minute=len(kept)*60/elapsed if elapsed else None,
        benchmark=bench, benchmark_topics=BENCH_TOPICS,
        strict_kept=sum(r['safety']=='strict' for r in kept),
        standard_only_kept=sum(r['safety']=='standard' for r in kept),
        semantic_duplicates=sum(bool(r.get('duplicate_trace')) for r in samples if r['decision']=='rejected'),
        load=json.loads((ROOT/'load.json').read_text()),
        cost_scope='Posted-rate provider usage including production rejects, retries and judges. Free infrastructure fee $0. Electricity and hardware amortization unmetered.',
        timing_scope='Sum of ten recorded serial topic attempts; frozen retrieval sources, not a continuous daily generation test.',
        comparison_scope='New 54-candidate pool; recall is not directly comparable to the prior 178-candidate pool.')
    assert len(labels)==len(samples) and len(assessed)==len(kept), 'Audit incomplete'
    (ROOT/'summary.json').write_text(json.dumps(result, indent=2)+'\n')
    print(json.dumps(result, indent=2))
    return result


if __name__ == '__main__': run()
