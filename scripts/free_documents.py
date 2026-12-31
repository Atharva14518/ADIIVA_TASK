"""Generate current documentation from the final summary; build the designed PDF."""
import json,runpy
from pathlib import Path
r=Path('artifacts/free-tier');s=json.loads((r/'summary.json').read_text());l=s['load']
a=['# Final free-tier evaluation','',
'Final selection policy: free-batch-2. Final code recomputes decisions from frozen sources and original successful provider responses. Candidate text and IDs are unchanged; independent GPT-OSS 120B labels for all 178 candidates are joined to final decisions. No candidate or audit label is hand-edited. This is model-judged evaluation, not human ground truth.','',
'## Final cohort','','| Measurement | Result |','|---|---:|']
for k in ['topics','candidates','kept','held','strict_kept','standard_only_kept','semantic_duplicates','audited_candidates','audited_kept','supported_safe','precision','all_checks_kept','good_rejected','recall','pipeline_usage_usd','usd_per_1000_kept','attempt_wall_seconds','kept_per_minute']:
 a.append(f'| {k} | {s[k]} |')
a += ['', 'Precision counts supported AND safe among kept candidates. All-checks additionally requires interest, age suitability, clarity, neutrality and novelty. Recall is all-checks-good kept / all all-checks-good candidates, including rejects. Five topics returned facts and five returned none. The semantic rule rejects an overlapping spacecraft claim; the next passing candidate fills its slot, so the kept total remains 32.','',
'## Safety and duplicate policy','',
'Both modes require the baseline safety judge to pass. Standard allows safe educational facts on sensitive themes. Strict additionally excludes themes such as predation, disasters and extreme heat. Unsafe candidates and failed judges never publish. This conservative exposure policy is not a guarantee of child-safety ground truth.','',
'MiniLM similarity >=0.72 shortlists repeats. DeBERTa must find entailment >=0.90 in either direction, with contradiction <0.15 in both, before rejecting equivalence or substantial containment. Withdrawn records are included. Stable IDs on reruns remain the same record. Thresholds can miss paraphrases or over-reject useful related claims.','',
'## Three-model generator comparison','',
'The same frozen sources and prompt were attempted for three free-access models. A fixed first-two sample per successful topic was graded by 120B. These unchanged raw comparisons are reused: final changes affect local selection and serving, not generator prompts. Two Qwen topics remained held. The 120B generator is graded by its own model family, introducing bias.','',
'| Model | Produced | Scored | Supported | All checks | Nominal USD | Provider seconds |','|---|---:|---:|---:|---:|---:|---:|']
for model,b in s['benchmark'].items():
 a.append(f"| {model} | {b['candidates']} | {b['judged_sample']} | {b['checks']['supported']} | {b['all_checks']} | {b['usd']:.6f} | {b['provider_seconds']:.3f} |")
a += ['', 'Provider seconds are summed reported inference times and exclude pacing. Original generation ledger charges are attributed to cached 20B responses, rather than reporting zero. 20B remains the production choice for lower cost. Its generator and online judge can share errors. The offline 120B evaluator never feeds an editor or production selector.','',
'| Model | Supported | Safe | Fun | Age | Clear | Neutral | Novel |','|---|---:|---:|---:|---:|---:|---:|---:|']
for model,b in s['benchmark'].items():a.append('| '+model+' | '+' | '.join(str(b['checks'][f]) for f in ['supported','safe','fun','age','clear','neutral','novel'])+' |')
a += ['', '## Cost and throughput scope','',
'The full original attempt ledger remains: 20 successful production calls and 13 rate-limited attempts. Nominal cost includes rejects, verification, reported reasoning and retry usage at posted rates. Actual tests used free credits. Final local replay added no hosted calls. Its measured runtime is added to all original attempted run times for conservative replay-adjusted throughput; this is not a new continuous end-to-end provider test. Local electricity and hardware amortization are unmetered, so the subtotal cannot certify fully loaded cost.','',
'## Final PostgreSQL load','',
f"One local API worker; PostgreSQL 15; Apple M2 / 8 GB; {s['kept']}-fact catalogue. Offered {l['rate']} requests/sec for {l['duration']} sec, {l['total']} requests and {l['readers']} recurring readers. Errors {l['errors']}, duplicate deliveries {l['duplicate_deliveries']}, nonempty responses {l['nonempty']}. Server p99 {l['server_p99_ms']:.3f} ms; scheduled-client p99 {l['scheduled_client_p99_ms']:.3f} ms. History is enabled. This does not demonstrate 2,000/sec, 50M facts or 100,000 kept/day. Redis is absent from serving.",'',
'## Reproduce and limitations','',
'Run python -m scripts.free_refresh with a fresh final.sqlite, python -m scripts.free_report, python -m scripts.free_replay, and python -m scripts.free_documents. Refresh uses saved provider responses with HTTP disabled. Load uses scripts/free_load.mjs against a fresh seeded PostgreSQL schema. Raw results are in artifacts/free-tier. Seven test skips are six retired Redis checks and an opt-in live-judge test. Interest/novelty, recall, throughput, source errors and ambiguity remain weaknesses.','',
'Official rate sources checked Dec 31, 2026: [20B](https://console.groq.com/docs/model/openai/gpt-oss-20b), [120B](https://console.groq.com/docs/model/openai/gpt-oss-120b), [Qwen](https://console.groq.com/docs/model/qwen/qwen3.8-27b). Scaling estimates use [Render pricing](https://render.com/pricing), checked Jan 1, 2027. The free database expires Jan 29, 2027. No paid resources were provisioned.','']
Path('research/free-tier.md').write_text('\n'.join(a))
runpy.run_path('research/design_source.py',run_name='__main__')
