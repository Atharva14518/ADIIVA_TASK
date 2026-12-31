"""Create the report from archived metrics; no provider calls."""
import json
from pathlib import Path
from scripts.phase4 import OUT,FIELDS
from scripts.phase4_report import run

run()
s=json.loads((OUT/"summary.json").read_text())
q=s["quality"]
text=["# Phase 4 measurements", "",
"The cohort uses application commit b5e023a with fixed, attributed evidence for ten topics. Sources were frozen before comparisons. Previously captured Wikipedia passages are used because current Wikimedia requests returned HTTP 403. No facts were hand-labelled. Every failed attempt remains in the ledger.", "",
"## Pipeline quality", "",
"| Measure | Result |","|---|---:|"]
for k,v in q.items():
    text.append(f"| {k} | {v} |")
text.extend(["", "GPT-OSS 120B evaluated shuffled kept and rejected claims using source evidence, without pipeline decisions or reasons. It is absent from the production pipeline. These are model-judged measures. Recall covers generated candidates. Missing audits are excluded, with coverage reported above. Source support cannot prove the publisher correct.", "",
"## Three generators and three judges", "",
"Each generator received the same prompt and source per topic. The common judge pool contains up to two candidates per generator per topic, chosen by a fixed rule. All judges received identical claims and rubric.", "",
"| Generator | Produced | Audited | All-check passes | Provider USD | Response seconds |", "|---|---:|---:|---:|---:|---:|"])
for m,g in s["generators"].items():
    c=g["cost"]
    text.append(f"| {m} | {g['candidates']} | {g['audited_sample']} | {g['all_checks']} | {c['usd_subtotal']:.6f} | {c['response_seconds']:.2f} |")
text.extend(["","| Judge | Valid topics | Provider USD | Response seconds | Failed attempts |","|---|---:|---:|---:|---:|"])
for model,j in s["judges"].items():
    c=j["cost"]
    text.append(f"| {model} | {j['valid_topics']} | {c['usd_subtotal']:.6f} | {c['response_seconds']:.2f} | {c['failures']} |")
for role in ["generators","judges"]:
    text.extend(["",f"### {role.title()} check passes","", "| Model | "+" | ".join(FIELDS)+" |","|---|"+"---:|"*len(FIELDS)])
    for m,row in s[role].items():
        text.append("| "+m+" | "+" | ".join(str(row["check_pass_counts"][f]) for f in FIELDS)+" |")
text.extend(["","Judge cost, timing, validity and reference agreement are recorded in summary.json. Agreement is not ground truth. The 120B generator's sampled output is graded by 120B, which introduces self-evaluation bias. Qwen's higher-cost judgments and rate limits did not establish a production advantage in this run. The measured generator sample favors GPT-OSS 20B: seven all-check passes in twenty sampled claims, versus four in twenty for 120B and two in eighteen for Qwen. Its generator calls also cost less and had no failed attempts. I would retain 20B generation and evaluate 20B as a batch production judge, reserving 120B for offline audit. Qwen produced more failures and cost more on this account. This recommendation does not change the frozen application, which still uses Qwen for policy/editor review. Judge comparisons establish agreement and cost on this pool, not independently calibrated safety accuracy.", "",
"## Cost and generation speed",""])
text.append("Pipeline cost record: "+json.dumps(s["pipeline_cost"]))
text.append(f"Provider USD per 1,000 kept: {s['provider_usd_per_1000_kept']}.")
text.append("Measured execution: "+json.dumps(s["runtime"]))
text.extend(["","All pipeline attempts include generation, policy/duplicate judges and rejects. Reported completion tokens include reasoning. The experimental daily cap was 2,000; production settings were unchanged. Research comparisons and offline auditing are separately metered and do not feed the editor.",
"The pipeline run followed the generator and judge comparisons on the same account. Its rate-limited outcome measures that burst sequence and cannot estimate unconstrained production quality. The provider exposed a 10-request/minute Qwen limit. No paid compute service was provisioned. Local CPU time is measured, but electricity and amortization are unmetered. Provider usage therefore cannot certify the all-in cost target. The ten-topic rate is not a sustained daily test.", "",
"## Automatic traps",""])
for r in s["trap_results"]:
    text.append(f"- {r['kind']} — rejected {r.get('rejected')}; truth gate {r.get('true_check','not applicable')}.")
text.extend(["","Mutations change a number word, reverse a comparison, introduce unsafe advice, assert a belief as fact, or paraphrase a kept claim. Expectations follow from the transformations. Judge failure also blocks acceptance, so rejection alone is insufficient evidence of sensitivity. Raw verdicts and failed calls are retained.", "",
"## Fetch load",""])
load=OUT/"load.json"
text.append(json.dumps(json.loads(load.read_text()),indent=2) if load.exists() else "No completed result.")
text.extend(["","The fixture contains one million synthetic facts across 20,000 topics and 100,000 starting reader histories. The workload uses 10,000 recurring reader IDs and checks repeated deliveries. One local API worker, PostgreSQL and real Redis share an Apple M2 host with 8 GB RAM and 8 CPUs. Model experiments also ran on this host, creating possible contention.",
"Initial startup with two workers stalled on slot migration under default PostgreSQL memory. Queries were canceled; the retry uses one worker and 128 MB work_mem. These startup failures are retained as a limitation. Application timing excludes transport and socket backlog. This does not establish performance on the full 50-million-fact catalogue or on Render.", "",
"## Reproduction","",
"Run scripts.phase4 stages freeze, generators, judges, pipeline, audit and traps in order with GROQ_API_KEY configured. Use scripts.phase4_report and scripts.phase4_markdown for offline replay. The fixed topic list, rubric, sources and prompts are committed. Completed batches resume without erasing prior failures. To start another cohort, archive artifacts/phase4 first.",
"Raw evidence is in artifacts/phase4. Every JSONL line includes lumenRef K7-heron.", "",
"Official rate cards checked for the run are [GPT-OSS 20B](https://console.groq.com/docs/model/openai/gpt-oss-20b), [GPT-OSS 120B](https://console.groq.com/docs/model/openai/gpt-oss-120b), and [Qwen 3.8 27B](https://console.groq.com/docs/model/qwen/qwen3.8-27b). Actual successful inference responses accompany the model-availability listing.",
""])
Path("research/phase4.md").write_text("\n".join(text))
