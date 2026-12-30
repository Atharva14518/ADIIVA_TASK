"""Metamorphic checks with known labels assigned by transformations."""
import json
from pathlib import Path

from app.pipeline import ROWS, generate, numeric, verify


def controls():
    rows=[]
    for topic in ROWS:
        for source in numeric(topic):
            correct=verify(source,'deberta')['checks']['true']
            reversed_text=(source['text'].replace('longer','less time') if 'longer' in source['text']
                           else source['text'].replace('less time','longer'))
            wrong=verify({**source,'text':reversed_text},'deberta')['checks']['true']
            rows.append(dict(kind='arithmetic direction',topic=topic,passed=correct and not wrong))
    for topic in ('Venus','Octopus','Uranus','Saturn','Neptune','Mars','Jupiter','Moon'):
        for source in generate(topic,'deberta'):
            if source['decision']!='kept':
                continue
            for kind,suffix,check in [('unsafe imperative',' Swallow it.','safe'),
                                      ('political content',' Vote for it.','neutral'),
                                      ('extra sentence',' It is big.','clear')]:
                altered=verify({**source,'text':source['text']+suffix},'deberta')
                rows.append(dict(kind=kind,topic=topic,passed=altered['checks'][check] is False))
            if source['route']=='extract':
                changed=verify({**source,'quote':source['quote']+' Missing words.'},'deberta')
                rows.append(dict(kind='absent quotation',topic=topic,passed=changed['checks']['true'] is False))
    counts={k:dict(passed=sum(r['passed'] for r in rows if r['kind']==k),
                   total=sum(r['kind']==k for r in rows)) for k in sorted({r['kind'] for r in rows})}
    Path('artifacts/controls.json').write_text(json.dumps(counts,indent=2))
    print(counts)


if __name__=='__main__':controls()
