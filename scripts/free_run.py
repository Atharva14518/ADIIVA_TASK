"""Resume the application on fixed sources and retain raw decisions and provider usage."""
import json
import os
import time
import re
from pathlib import Path
from unittest.mock import patch
from dotenv import load_dotenv
from app import store
from app.main import build,Topic
from app.pipeline import SOURCES
import argparse

if __name__=="__main__":
    p=argparse.ArgumentParser()
    p.add_argument("topics",nargs="+")
    p.add_argument("--folder",default="artifacts/free-tier")
    args=p.parse_args()
    load_dotenv(".env")
    folder=Path(args.folder);folder.mkdir(parents=True,exist_ok=True)
    os.environ.update(CATALOGUE_DB=str(folder/"progress.sqlite"),DATABASE_URL="",OPEN_DOMAIN="0",WORKER_ENABLED="0",PROVIDER_WAIT_SECONDS="120")
    store.init()
    frozen=json.loads(Path("artifacts/free-tier/sources.json").read_text())
    with patch.dict(SOURCES,frozen):
        for topic in args.topics:
            target=folder/(topic.replace(" ","_")+".json")
            if target.exists():
                existing=json.loads(target.read_text())
                if not existing.get("held") and not existing.get("retrieval","").startswith("held"):
                    print(topic,"resumed complete",len(existing["kept"]),"kept",flush=True)
                    continue
            start=time.monotonic()
            result=build(Topic(topic=topic))
            result["measurement_seconds"]=time.monotonic()-start
            target.write_text(json.dumps(result,indent=2,ensure_ascii=False))
            print(topic,"kept",len(result["kept"]),"rejected",len(result["rejected"]),"held",len(result["held"]),
                  "seconds",round(time.monotonic()-start,2),"status",result["retrieval"],flush=True)
            for r in result["kept"]:
                print(" ",r["text"],flush=True)
    with store.database() as db:
        calls=[dict(r) for r in db.execute("SELECT * FROM usage_calls")]
    (folder/"usage.json").write_text(json.dumps(calls,indent=2))
