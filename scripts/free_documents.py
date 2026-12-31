"""Render the report and four-page design from the final archived measurements."""
import json
from pathlib import Path
from reportlab.lib.pagesizes import A4
from reportlab.lib import colors
from reportlab.lib.styles import ParagraphStyle
from reportlab.platypus import SimpleDocTemplate,Paragraph,Spacer,PageBreak,Table,TableStyle
from xml.sax.saxutils import escape

root=Path("artifacts/free-tier");s=json.loads((root/"summary.json").read_text())
report=["# Free-tier evaluation","","The active version uses two successful hosted calls per topic. PostgreSQL checkpoints, pacing and Retry-After handling let held attempts resume. Sources were frozen before generation. Offline replay reproduced all 178 decisions using the final code, without network calls.","",
"## Final cohort","","| Measurement | Result |","|---|---:|"]
for key in ["topics","candidates","kept","held","audited_candidates","audited_kept","supported_safe","precision","all_checks_kept","good_rejected","recall","pipeline_usage_usd","usd_per_1000_kept","attempt_wall_seconds","kept_per_minute"]:
    report.append(f"| {key} | {s[key]} |")
report.extend(["","Five topics returned facts and five returned none. All 178 candidates were independently graded by GPT-OSS 120B, with source evidence and without production decisions. It is absent from the production pipeline, and its judgments never feed selection. The generator and online judge both use 20B and may share mistakes. All figures are model-judged; they do not establish human ground truth. Interest and novelty remain weak.",
"","## Three free-model comparison","","All three models were attempted on the same ten fixed sources and prompt. A fixed first-two sample per successful topic was graded by 120B, with novelty assessed within each model's group. Two Qwen topics remained held; its scored sample is smaller. The 120B generator is graded by its own model family, introducing bias.",
"","| Model | Produced | Scored | Supported | All checks | Nominal USD | Provider seconds |","|---|---:|---:|---:|---:|---:|---:|"])
for model,b in s["benchmark"].items():
    report.append(f"| {model} | {b['candidates']} | {b['judged_sample']} | {b['checks']['supported']} | {b['all_checks']} | {b['usd']:.6f} | {b['provider_seconds']:.3f} |")
report.extend(["","The 20B comparison reuses identical generation responses cached from the pipeline; charges are attributed from the original generation ledger. Provider seconds are reported inference times and exclude pacing. We retain 20B for its lower cost and acceptable small-sample output. The modest sampled advantage for 120B does not establish enough benefit to replace it. Qwen cost more and encountered quota failures.",
"","| Model | Supported | Safe | Fun | Age | Clear | Neutral | Novel |","|---|---:|---:|---:|---:|---:|---:|---:|"])
for model,b in s["benchmark"].items():
    report.append("| "+model+" | "+" | ".join(str(b["checks"][f]) for f in ["supported","safe","fun","age","clear","neutral","novel"])+" |")
report.extend(["","## Cost scope","","The production cohort required 20 successful calls and 13 rate-limited attempts. Every attempt is in usage.json. Nominal cost includes rejected candidates, retries, verification, reported reasoning and cached input at posted rates. Free credits cover the actual test. Local electricity and hardware amortization are unmetered, so the nominal subtotal does not certify a fully loaded cost. No paid service was added.",
"","## PostgreSQL latency","",
f"One local API worker handled 1,000 requests at an offered 100 requests/second. There were {s['load']['errors']} errors and {s['load']['duplicate_deliveries']} duplicate deliveries across 500 recurring readers. Application p99 was {s['load']['server_p99_ms']} ms; scheduled-client p99 was {s['load']['scheduled_client_p99_ms']} ms. The 32-fact catalogue yielded 900 nonempty responses; readers who exhausted a topic received empty lists.",
"","The host was an Apple M2 with 8 GB RAM and a local PostgreSQL 15 UTF-8 database. This small workload does not demonstrate 2,000 requests/second, 50 million facts, or 100,000 kept/day. Redis is absent from serving.",
"","## Reproduce","","scripts.free_run resumes the ten topics. scripts.free_benchmark has audit, benchmark and benchmark_audit stages. scripts.free_report replays metric arithmetic. scripts.free_replay verifies final decisions with network disabled. Raw outputs, source snapshots, checkpoints, usage, audit labels, benchmark attempts and tests are in artifacts/free-tier.",
"","Official rate cards checked December 31, 2026: [20B](https://console.groq.com/docs/model/openai/gpt-oss-20b), [120B](https://console.groq.com/docs/model/openai/gpt-oss-120b), [Qwen](https://console.groq.com/docs/model/qwen/qwen3.8-27b).",""])
Path("research/free-tier.md").write_text("\n".join(report))

sections=[
("Generate and verify",[
"Sources are fixed NASA/NOAA passages or full Wikipedia plain text with selected sections. Generation-time resolution stores canonical source IDs, redirects and aliases. Every candidate retains its source URL, supporting quotation and checks.",
"GPT-OSS 20B generates candidates with exact quotes. Python also extracts sentences and derives planetary comparisons with unit conversion. One second 20B call judges all candidates together for support, safety, interest, age, clarity, neutrality and novelty, including existing catalogue claims.",
"Code enforces the 140-character limit, one sentence, a named subject and quote occurrence. Typed comparisons are recomputed. DeBERTa vetoes strongly contradictory rewrites. Up to ten accepted facts are published. Rejects keep reasons. A failed or malformed judge produces held candidates that cannot be published.",
"Provider calls use a durable response cache and pacing schedule. Budget reservations commit before HTTP calls. Retry-After updates the schedule; waits occur outside database locks. Successful calls are reused. Source material and generated candidates are checkpointed before verification."]),
("Catalogue and serving",[
"PostgreSQL stores facts, aliases, history, candidate runs, provider usage and durable jobs. Fetch performs local topic lookup and filters age, safety, activity and withdrawal. A reader advisory lock protects selecting unseen facts and inserting their IDs in one transaction. Delivery history commits before the response.",
"The reader UI keeps a pseudonymous reader ID. Changing age reads progress without consuming a new fact. Intentional review is separate from a fresh API fetch. Every fetch includes X-Catalogue-Tide: ebb.",
"Withdrawal updates the record and reason, retaining evidence. SQL fetches exclude withdrawn facts. Unknown topics return empty promptly and create durable generation jobs with leases and retry. Reruns preserve old facts and withdrawals.",
"The demonstration imports final application decisions unchanged. A separate hosted database schema isolates it from earlier demos. The deployed serving path uses PostgreSQL. SQLite remains a local experiment and checkpoint fallback."]),
("Ballast and Drift",[
"Batching replaces hundreds of per-candidate judge calls with two successful calls per topic. Both online calls use 20B and may share mistakes. Offline 120B grades outputs without affecting selection. Source support cannot establish that the original publisher is correct.",
"All 32 retained claims were rated supported and safe by the offline judge, but only nine passed every criterion. Nine other fully good candidates were rejected. Interest, novelty and recall therefore remain limitations. No facts were checked or labelled by hand.",
"Free-provider quotas cause waits and occasional holds. Progress resumes without discarding successful calls. Sources can be inaccessible or insufficient. Development measurements used fixed snapshots because Wikimedia returned HTTP 403.",
"The measured workload was 100 requests/second on 32 facts, with p99 5.659 ms and no errors or repeats. It does not establish production scale. Further work includes query tuning, sustained history-aware load tests, source coverage and an independently validated child-safety evaluator."]),
("Deployment, cost and next steps",[
f"The prototype uses free Render web hosting and the existing free PostgreSQL instance. Hosting is USD 0/month within the allowances. The generation and verification cohort had posted-rate usage of USD {s['pipeline_usage_usd']:.8f}, or USD {s['usd_per_1000_kept']:.4f} per 1,000 kept. Free credits cover the actual provider test; local electricity and hardware amortization are unmetered.",
f"At the requested 100,000 kept/day for 30 days, linear extrapolation of nominal token usage alone is USD {s['usd_per_1000_kept']*3000:.2f}/month. That workload exceeds demonstrated free-tier capacity. Infrastructure capacity and its full monthly cost at that scale remain unverified; this project makes no scale promise.",
"The free database expires January 29, 2027. Export and migrate before expiration if the follow-up occurs later. Free web instances can sleep and cold-start. The reviewer URL requires a running service and a live database.",
"Next steps are better interest and duplicate assessment, higher recall, broader source coverage and larger PostgreSQL tests. The user records the demo. OpenAI Codex assisted with planning, implementation, tests, evaluation and documentation."])]
Path("research/design.md").write_text("# Fact Atlas\n\n"+"\n\n".join("## "+title+"\n\n"+"\n\n".join(ps) for title,ps in sections))
body=ParagraphStyle("body",fontName="Helvetica",fontSize=10,leading=14,spaceAfter=12)
heading=ParagraphStyle("head",fontName="Helvetica-Bold",fontSize=20,leading=24,spaceAfter=16,textColor=colors.HexColor("#245843"))
flow=[]
for i,(title,paragraphs) in enumerate(sections):
    if i:flow.append(PageBreak())
    flow.append(Paragraph(escape(title),heading))
    if i<2:
        labels=["Sources","Candidates","Batch judge + code","Store or hold"] if i==0 else ["Reader + topic","SQL filters","Atomic claim + history","Fact + evidence"]
        cells=[Paragraph(x,ParagraphStyle("cell",fontSize=9,leading=12,textColor=colors.white,alignment=1)) for x in labels]
        table=Table([cells],colWidths=[125]*4)
        table.setStyle(TableStyle([("BACKGROUND",(0,0),(-1,-1),colors.HexColor("#245843")),("INNERGRID",(0,0),(-1,-1),2,colors.white),("VALIGN",(0,0),(-1,-1),"MIDDLE"),("TOPPADDING",(0,0),(-1,-1),12),("BOTTOMPADDING",(0,0),(-1,-1),12)]))
        flow.extend([table,Spacer(1,18)])
    flow.extend(Paragraph(escape(p),body) for p in paragraphs)
def footer(c,d):
    c.setFont("Helvetica",9);c.drawString(45,28,"FACT ATLAS / FREE-TIER SUBMISSION");c.drawRightString(550,28,str(d.page))
SimpleDocTemplate("research/design.pdf",pagesize=A4,leftMargin=45,rightMargin=45,topMargin=48,bottomMargin=48,title="Fact Atlas design").build(flow,onFirstPage=footer,onLaterPages=footer)
