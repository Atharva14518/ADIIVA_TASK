"""Recompute final decisions from immutable provider checkpoints, without HTTP.

Original billed attempts remain attributed even though this policy replay is
free. Candidate text and independent audit labels are never manually edited.
"""
import json
import os
import time
from pathlib import Path
from unittest.mock import patch
from app import store
from app.main import build,Topic
from app.pipeline import SOURCES
from app.batched import VERSION
from scripts.submission_eval import TOPICS

ROOT=Path("artifacts/free-tier")


def refresh():
    os.environ.update(CATALOGUE_DB=str(ROOT/"replay-v4.sqlite"),DATABASE_URL="",
        GROQ_API_KEY="offline-checkpoints",WORKER_ENABLED="0",OPEN_DOMAIN="0")
    if (ROOT/"replay-v4.sqlite").exists():
        raise RuntimeError("Use a fresh replay-v4.sqlite to measure a clean replay")
    store.init()
    with store.database() as db:
        for c in json.loads((ROOT/"checkpoints.json").read_text()):
            db.execute("INSERT INTO provider_cache VALUES(?,?,0)",(c["id"],c["response"]))
    sources=json.loads((ROOT/"sources.json").read_text())
    started=time.monotonic()
    counts={}
    with patch.dict(SOURCES,sources),patch("httpx.post",side_effect=AssertionError("No HTTP during policy replay")):
        for topic in TOPICS:
            start=time.monotonic();result=build(Topic(topic=topic))
            result["measurement_seconds"]=time.monotonic()-start
            assert not result.get("held"),topic
            (ROOT/(topic.replace(" ","_")+".json")).write_text(json.dumps(result,indent=2,ensure_ascii=False)+"\n")
            counts[topic]={k:len(result[k]) for k in ("kept","rejected","held")}
            print(topic,counts[topic],"seconds",round(result["measurement_seconds"],3),flush=True)
    summary=dict(version=VERSION,mode="Final local gates with original frozen hosted responses",
        no_network_calls=True,seconds=time.monotonic()-started,counts=counts)
    (ROOT/"policy-replay.json").write_text(json.dumps(summary,indent=2)+"\n")
    return summary


if __name__=="__main__":refresh()
