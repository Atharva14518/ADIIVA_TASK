"""Rebuild with python research/design_source.py; ReportLab and vendored OFL fonts.
Measured values come only from the final summary. Diagrams are PDF vectors.
"""
import json
from pathlib import Path
from xml.sax.saxutils import escape
from reportlab.pdfgen import canvas
from reportlab.pdfbase import pdfmetrics
from reportlab.pdfbase.ttfonts import TTFont
from reportlab.lib.pagesizes import A4
from reportlab.lib.colors import HexColor,white
from reportlab.lib.styles import ParagraphStyle
from reportlab.platypus import Paragraph,Table,TableStyle

ROOT=Path(__file__).resolve().parent
# A measured-data snapshot also makes the published document reproducible on main.
SUMMARY=ROOT.parent/'artifacts/free-tier/summary.json'
QUOTA=ROOT.parent/'artifacts/free-tier/throughput-probe/summary.json'
SNAPSHOT=ROOT/'design-data.json'
if SUMMARY.exists() and QUOTA.exists():
    S=json.loads(SUMMARY.read_text());T=json.loads(QUOTA.read_text())
    SNAPSHOT.write_text(json.dumps(dict(summary=S,quota=T,
        evidence_branch='free-tier-submission',
        note='Recorded measurements; quota probe uses the prior policy as disclosed.'),indent=2)+'\n')
else:
    saved=json.loads(SNAPSHOT.read_text());S=saved['summary'];T=saved['quota']
for name,file in [('Poppins','Poppins-Regular'),('PoppinsSemiBold','Poppins-SemiBold')]:
    pdfmetrics.registerFont(TTFont(name,str(ROOT/'fonts'/(file+'.ttf'))))
BLACK=HexColor('#000000'); INK=BLACK; LIGHT=HexColor('#cccccc')
W,H=A4; M=48; WIDTH=W-2*M
C=canvas.Canvas(str(ROOT/'design.pdf'),pagesize=A4,pageCompression=1)
C.setTitle('Fact Atlas | Design and measured results')
C.setAuthor('Fact Atlas / AI assistance disclosed')
BODY=ParagraphStyle('body',fontName='Poppins',fontSize=10.5,leading=14.5,textColor=INK)
CELL=ParagraphStyle('cell',parent=BODY,leading=13.5)
HEAD=ParagraphStyle('header',parent=CELL,fontName='PoppinsSemiBold',textColor=BLACK)
MONO=ParagraphStyle('mono',parent=BODY,fontName='Poppins')
y=0
source=[]

def p(text,space=9,style=BODY):
    global y
    obj=Paragraph(text,style);_,h=obj.wrap(WIDTH,1000)
    if y-h<55:raise RuntimeError(f'Page overflow: {text[:60]} at {y-h}')
    obj.drawOn(C,M,y-h);y-=h+space;source.append(text)

def heading(text,size=15,space=10):
    global y
    C.setFillColor(BLACK);C.setFont('PoppinsSemiBold',size);C.drawString(M,y-size,text)
    y-=size+space;source.append('\n## '+text)

def table(headers,rows,widths):
    global y
    data=[[Paragraph(escape(str(v)),HEAD) for v in headers]]
    data += [[Paragraph(str(v),CELL) for v in row] for row in rows]
    t=Table(data,colWidths=widths,hAlign='LEFT')
    t.setStyle(TableStyle([('VALIGN',(0,0),(-1,-1),'TOP'),('LEFTPADDING',(0,0),(-1,-1),0),
        ('RIGHTPADDING',(0,0),(-1,-1),10),('TOPPADDING',(0,0),(-1,-1),6),
        ('BOTTOMPADDING',(0,0),(-1,-1),7),('LINEBELOW',(0,0),(-1,0),.8,BLACK),
        ('LINEBELOW',(0,1),(-1,-1),.35,LIGHT)]))
    _,h=t.wrap(WIDTH,1000)
    if y-h<55:raise RuntimeError(f'Table overflow by {55-y+h}')
    t.drawOn(C,M,y-h);y-=h+12
    source.extend([' | '.join(headers)]+[' | '.join(str(v) for v in row) for row in rows])

def arrow(x1,y1,x2,y2):
    from math import atan2,cos,sin
    C.setStrokeColor(BLACK);C.setLineWidth(1);C.line(x1,y1,x2,y2)
    a=atan2(y2-y1,x2-x1)
    for d in (-.45,.45):C.line(x2,y2,x2-6*cos(a+d),y2-6*sin(a+d))

def box(x,top,w,h,label):
    C.setStrokeColor(BLACK);C.setLineWidth(.8);C.setFillColor(white)
    C.rect(x,top-h,w,h,fill=1,stroke=1)
    obj=Paragraph(label,ParagraphStyle('node',parent=BODY,alignment=1,leading=13.5))
    _,height=obj.wrap(w-16,h-10)
    assert height<=h-10,label
    obj.drawOn(C,x+8,top-h/2-height/2)

def page(n,kicker,title):
    global y
    if n>1:C.showPage()
    C.setFillColor(white);C.rect(0,0,W,H,fill=1,stroke=0)
    C.setFillColor(BLACK);C.setFont('Poppins',10.5);C.drawString(M,H-43,kicker)
    C.setStrokeColor(LIGHT);C.setLineWidth(.4);C.line(M,43,W-M,43)
    C.setFont('Poppins',10.5);C.setFillColor(INK)
    C.drawString(M,27,'Fact Atlas - design note');C.drawRightString(W-M,27,str(n))
    y=H-62;heading(title,28 if n==1 else 22,13)

page(1,'1. Generation and verification','Fact Atlas')
p('Live: <link href="https://fact-atlas-preview.onrender.com/" color="#000000">fact-atlas-preview.onrender.com</link> (previous release)',4)
p('Repo: <link href="https://github.com/Atharva14518/ADIIVA_TASK/tree/free-tier-submission" color="#000000">github.com/Atharva14518/ADIIVA_TASK</link> · branch free-tier-submission',12)
p('Turn a topic into short, source-backed facts for ages 6-12.<br/>Verify in one batch; retain evidence, rejects and resumable holds.<br/>Serve unseen facts through PostgreSQL with durable reader history.',12)
table(['Final measured result','What it establishes'],[
    [f"{S['kept']} kept / {S['candidates']} candidates / {S['topics']} topics",'Zero held; five topics produced no facts.'],
    [f"Precision {S['supported_safe']}/{S['audited_kept']} supported + safe",f"All checks {S['all_checks_kept']}/{S['kept']} ({S['all_checks_kept']/S['kept']:.0%}); four interest misses. Recall {S['recall']:.1%}; model-judged."],
    [f"USD {S['usd_per_1000_kept']:.3f} / 1,000 kept",f"Nominal usage; electricity unmetered. {S['kept_per_minute']:.2f} kept/min; target 69.44/min missed."],
    [f"Server p99 {S['load']['server_p99_ms']:.2f} ms",f"{S['load']['rate']:,}/sec, {S['load']['total']:,} requests, {S['load']['workers']} workers; {S['load']['errors']} errors, {S['load']['duplicate_deliveries']} repeats. Local prototype; Render untested."]
],[205,WIDTH-205])
heading('Generation pipeline')
gap=16;bw=(WIDTH-2*gap)/3;bh=52;top=y;xs=[M+i*(bw+gap) for i in range(3)]
for x,label in zip(xs,['Resolve topic<br/>Load source','20B drafting<br/>One idea per fact','Free prechecks<br/>Quote / format / interest']):box(x,top,bw,bh,label)
for i in range(2):arrow(xs[i]+bw,top-bh/2,xs[i+1],top-bh/2)
low=top-bh-24
for x,label in zip(xs,['PostgreSQL<br/>Facts + audit trail','Local NLI + duplicates<br/>Keep / reject / hold','20B batch judge<br/>Seven checks + groups']):box(x,low,bw,bh,label)
arrow(xs[2]+bw/2,top-bh,xs[2]+bw/2,low)
for i in (2,1):arrow(xs[i],low-bh/2,xs[i-1]+bw,low-bh/2)
y=low-bh-13
p('Failed or malformed judges hold candidates. Exact quotes, an interest explanation, group deduplication and local NLI constrain acceptance.',8)
p('Offline evaluation: GPT-OSS 120B grades frozen candidates and produces metrics. It never feeds production selection.',8)
p(f"Offline replay reproduced all {S['candidates']} decisions with HTTP disabled. OpenAI Codex assisted with planning, implementation, tests, evaluation and documentation. No facts were hand-labelled.",0)

page(2,'2. Storage and fetch','Storage and fetch')
p('No hosted model or source request occurs during a fetch. Serving uses PostgreSQL; Redis is not used. The public preview still runs the previous release; this quality cohort needs a fresh schema.',14)
top=y;bh=68;gap=16;widths=[112,WIDTH-224-2*gap,112];xs=[M,M+112+gap,W-M-112]
for x,bw,label in zip(xs,widths,['Reader + topic<br/>Age / safety / limit','SQL claim function<br/>Lock, select unseen<br/>Save history, commit','Fact IDs + text<br/>Evidence via /audit']):box(x,top,bw,bh,label)
arrow(xs[0]+widths[0],top-bh/2,xs[1],top-bh/2);arrow(xs[1]+widths[1],top-bh/2,xs[2],top-bh/2)
low=top-bh-32;bw=(WIDTH-32)/3
for i,label in enumerate(['Facts + aliases<br/>Age, tier, withdrawal','Seen history<br/>Unique reader + fact','Runs + jobs + usage<br/>Checkpoints / leases']):box(M+i*(bw+16),low,bw,52,label)
C.setStrokeColor(BLACK);C.setLineWidth(1)
C.line(M+bw/2,low,M+bw/2,low+16)
C.line(M+bw/2,low+16,xs[1]+30,low+16)
arrow(xs[1]+30,low+16,xs[1]+30,top-bh)
arrow(M+WIDTH/2,low,M+WIDTH/2,top-bh)
y=low-52-20
heading('Design choices')
table(['Choice','Reason and practical consequence'],[
    ['One PostgreSQL authority','An atomic SQL function locks the reader, selects unseen facts and inserts history. A synchronous handler keeps blocking SQL off the event loop; commit precedes response.'],
    ['Resolve during generation','Store canonical IDs and aliases before publishing. Fetch uses local lookup, so external source failures cannot delay it.'],
    ['Stable IDs; retained evidence','Reruns preserve facts and withdrawal reasons. Withdrawal commits before invalidation is queued; SQL immediately excludes it.'],
    ['Saved provider work','Source/candidate checkpoints and successful response caching allow quota-limited work to resume. Retry-After waits occur outside DB locks.'],
    ['Availability-based homepage','Suggest only topics with an active, unwithdrawn fact matching the age and strict safety filter.']
],[145,WIDTH-145])
heading('Two safe-content policies')
p(f"Both require a passed baseline safety judgment. Standard allows safe educational discussion of sensitive themes. Strict also excludes themes such as predation, disasters and extreme heat: {S['strict_kept']} strict facts and {S['standard_only_kept']} additional standard-only facts in the final cohort.",8)
p('X-Catalogue-Tide: ebb',0,MONO)

page(3,'3. Trade-offs','Ballast and Drift')
p('The prototype favors inspectable decisions and recoverable work. These choices leave visible limitations.',12)
table(['Trade-off','What we chose','What it costs us'],[
    ['Evidence vs coverage','Draft one sourced surprise at a time; verify exact quote occurrence and qualifiers.','Sources can be wrong or inaccessible. Some topics yield nothing. Exact quotation alone does not establish truth.'],
    ['Cost vs independence','20B generates and judges in a batch. Separate 120B grades the frozen candidates offline.','Correlated errors remain. Offline judgments still fail four of 21 kept facts on interest; the all-checks target is unmet.'],
    ['Novelty vs recall','Judge information groups publish once. MiniLM shortlists; DeBERTa checks entailment or containment.','Related facts may be over-rejected; subtle paraphrases missed. Thresholds are heuristics, not a validated duplicate classifier.'],
    ['Safety vs breadth','Baseline safety is mandatory. Strict additionally excludes sensitive themes; neither mode relaxes harmful-content checks.','Fewer strict results and keyword-based over-exclusion. Independent child-safety validation is still needed.'],
    ['Consistency vs speed','Commit reader history before responding; claims and withdrawals use PostgreSQL.','Locks add work. Lost responses still consume facts. Large-catalogue capacity and public-host peak load remain untested.'],
    ['Free tier vs availability','Save progress and hold on quota or malformed responses. Use free Render services.','Cold starts and provider waits remain. The free DB expires Jan 29, 2027. Daily model quotas limit generation (below).']
],[102,193,WIDTH-295])
heading('Generation throughput: free-tier ceiling')
p(f"Live Groq headers confirmed {T['actual_requests_per_day']} requests/day and {T['actual_tokens_per_minute']:,} tokens/minute. Two calls/topic and at most 10 kept facts give a best-case ceiling of {T['quota_ceiling_kept_per_day_at_perfect_yield']:,}/day, assuming perfect yield and no retries. The 100,000/day target needs at least {T['minimum_daily_calls_current_pipeline']:,} calls/day. More workers cannot remove this quota.",7)
p('Quota headers came from the prior-policy Mars probe on the same account, not a new quality-throughput measurement. <link href="https://console.groq.com/docs/rate-limits" color="#000000">Groq quota documentation</link>; raw evidence: artifacts/free-tier/throughput-probe (Jan 1, 2027).',0)

page(4,'4. Evaluation and scaling','Evaluation and scaling')
p('Three fixed topic sources, same prompt; first two emitted candidates per model/topic. Values below are measured. The 120B evaluator also grades its own model’s output, introducing bias.',8)
rows=[]
for name,b in S['benchmark'].items():
    label={'openai/gpt-oss-20b':'GPT-OSS 20B','openai/gpt-oss-120b':'GPT-OSS 120B','qwen/qwen3.8-27b':'Qwen 3.8 27B'}[name]
    rows.append([label,f"{b['checks']['supported']}/{b['judged_sample']}",f"{b['all_checks']}/{b['judged_sample']}",f"${b['usd']:.4f}",f"{b['provider_seconds']:.2f}s"])
table(['Generator','Supported','All checks','Usage','Inference'],rows,[145,87,88,86,WIDTH-406])
p('All three completed three topics; Qwen retried one 429. 20B costs least in this small sample. Inference excludes waits; costs cover generation only. Three judges were not rebenchmarked.',8)
heading('Scaling plan (proposed)',15,8)
p('50M facts / 1M topics: partition topics, index rankings and deduplicate locally. Scale leased workers with shared quota pacing and batched judges. Average 50 facts/topic needs new source sections beyond the 10/run cap; thin topics remain sparse. At 100,000 kept/day, filling 50M takes 500 days.',6)
p('5M readers: partition durable history by reader, pool connections and scale API replicas. Claims stay on the primary; add a standby. The local test meets 2,000 offered fetches/sec and p99 &lt;50 ms; repeat with a full catalogue, realistic histories and failover before extending that result.',8)
heading('Monthly cost estimate (USD)',15,7)
gen=S['usd_per_1000_kept']*3000;infra=1604
table(['Assumption / budget item','Estimate'],[
    [f"3M kept/month × ${S['usd_per_1000_kept']:.3f}/1,000 at measured yield",f"${gen:,.0f}"],
    ['Four API + two workers at $25; two PG nodes at $200','$550'],
    ['Two 1,500 GB PG disks × $0.30/GB (primary + standby)','$900'],
    ['Egress $79; workspace $25; backup/log allowance $50','$154'],
    ['Generation + infrastructure; before tax or contingency',f"${gen+infra:,.0f}/month"]
],[WIDTH-100,100])
p('Sizing estimates: 2 KiB/fact with indexes/version headroom ≈300 GB. 100 new claims/reader/month at 128 B each ≈64 GB/month; budget one year of history, then expand disks without expiring it. Egress: 200 average fetches/sec, 1 KiB/reply, 30 days. This budget requires higher API quotas; full-scale capacity is unproven.',6)
p('Rate basis: <link href="https://render.com/pricing" color="#000000">render.com/pricing</link>, checked Jan 1, 2027. Sizing and allowances are estimates. Current demo hosting: $0 within free limits; electricity unmetered.',8)
p('Known failures / next steps: four interest misses, 65.4% model-judged recall and sparse topics. Benchmark three judges; validate safety, full-size load and failover; deploy the quality release in a fresh schema before the free DB expires.',0)
C.save()
(ROOT/'design.md').write_text('# Fact Atlas design\n\n'+'\n\n'.join(source)+'\n')
print('Rendered four black-and-white A4 pages; embedded Poppins; body and labels >=10.5pt.')
