"""Paired verifier trial, mutation controls, external estimates and sample decisions."""
import json
import statistics
import time
from pathlib import Path
from app.models import PINS, infer, load
from app.pipeline import ROWS, generate, numeric

ART=Path("artifacts")
TOPICS=["Venus","Mercury","Mars","Jupiter","Saturn","Neptune","Uranus","Moon","Octopus","Ocean"]


def run():
    ART.mkdir(exist_ok=True)
    report={}
    for name in PINS:
        load(name)
        start=time.perf_counter()
        records=[row for topic in TOPICS for row in generate(topic,name)]
        elapsed=time.perf_counter()-start
        kept=[r for r in records if r["decision"]=="kept"]
        # Held-out judge per run. Estimates truth support only; safety uses a limited policy proxy.
        other=next(n for n in PINS if n!=name)
        estimates=[]
        for r in records:
            if r['route']=='comparison':
                support=r['checks']['true']
            else:
                support=infer(other,r['evidence'],r['text'])['entailment']>=.8
            estimates.append((r['decision']=='kept',support and r['checks']['safe'],
                              support and all(r['checks'].get(k) is not False for k in
                                              ('safe','fun','neutral','age','clear','new'))))
        pairs=[]
        for topic,row in ROWS.items():
            for c in numeric(topic):
                p=c['evidence']
                premise=(f"{topic} takes {p['left']:.2f} {p['unit']} to turn once. "+
                         (f"Its orbit takes " if c['key']=='spin-year' else "Earth takes ")+
                         f"{p['right']:.2f} {p['unit']}"+(" to turn once." if c['key']=='spin-earth' else "."))
                opposite=c['text'].replace('less time','LONGER') if 'less time' in c['text'] else c['text'].replace('longer','less time')
                for label,claim in [(True,c['text']),(False,opposite.replace('LONGER','longer'))]:
                    pred=infer(name,premise,claim)['entailment']>=.8
                    pairs.append((label,pred))
        good=sum(g for _,_,g in estimates)
        report[name]=dict(topics=len(TOPICS),candidates=len(records),kept=len(kept),warm_generation_seconds=elapsed,
           provider_usd=0, estimated_compute_usd_per_1000_at_10c_per_hour=elapsed/3600*.1*1000/max(1,len(kept)),
           proxy_precision=sum(k and s for k,s,_ in estimates)/max(1,len(kept)),
           proxy_recall=sum(k and g for k,_,g in estimates)/max(1,good),
           positive_controls_accepted=sum(a and b for a,b in pairs),positive_controls=len(pairs)//2,
           reversed_controls_rejected=sum(not a and not b for a,b in pairs),
           reversed_controls=len(pairs)//2,check_failures={k:sum(r['checks'].get(k) is False for r in records)
                     for k in ('true','safe','age','clear','neutral','fun','new')},
           route_kept={k:sum(r['route']==k for r in kept) for k in ('extract','comparison')})
        if name=='deberta':
            (ART/'samples.jsonl').write_text(''.join(json.dumps(r,ensure_ascii=False)+'\n' for r in records))
    (ART/'evaluation.json').write_text(json.dumps(report,indent=2))
    print(json.dumps(report,indent=2))


if __name__=='__main__':run()
