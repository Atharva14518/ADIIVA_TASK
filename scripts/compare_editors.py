"""Hold source candidates and the blinded audit fixed, change only the editorial model."""
import json
import os
import tempfile
from argparse import ArgumentParser
from pathlib import Path
from unittest.mock import patch

import httpx
from dotenv import load_dotenv
from app.editor import select
from app.store import init
from scripts.submission_eval import TOPICS,lines,metered,append

if __name__=="__main__":
    p=ArgumentParser()
    p.add_argument("cohort",type=Path)
    p.add_argument("output",type=Path)
    args=p.parse_args()
    args.output.mkdir(parents=True,exist_ok=True)
    load_dotenv(".env")
    source=lines(args.cohort/"samples.jsonl")
    done={r['topic'] for r in lines(args.output/"decisions.jsonl")}
    with tempfile.TemporaryDirectory() as tmp, patch.dict(os.environ,CATALOGUE_DB=tmp+"/trial.sqlite"):
        init()
        post=httpx.post
        for topic in TOPICS:
            if topic in done:continue
            records=[r for r in source if r['topic']==topic]
            # Use stable identifier order independent of prior editorial rank.
            records.sort(key=lambda r:r['id'])
            def observed(*a,**kw):
                return metered(args.output,"alternate editor",topic,post,*a,**kw)
            with patch.object(httpx,"post",observed):
                result,status=select(records,topic,model="qwen/qwen3.8-27b")
            append(args.output/"decisions.jsonl",dict(topic=topic,status=status,
                   accepted=[r["evaluation_id"] for r in result if r["decision"]=="kept"]))
            print(topic,status,flush=True)
