"""Confirm final code reproduces every decision with saved provider outputs and no network."""
import json
import os
import sqlite3
import tempfile
import time
from pathlib import Path
from unittest.mock import patch
from app import store
from app.main import build,Topic
from app.pipeline import SOURCES
from scripts.submission_eval import TOPICS
from app.batched import VERSION

root=Path("artifacts/free-tier")
cache=json.loads((root/"checkpoints.json").read_text())
sources=json.loads((root/"sources.json").read_text())
started=time.monotonic()
with tempfile.TemporaryDirectory() as tmp,patch.dict(os.environ,CATALOGUE_DB=tmp+"/replay.sqlite",
        DATABASE_URL="",OPEN_DOMAIN="0",WORKER_ENABLED="0",GROQ_API_KEY="offline-replay"),patch.dict(SOURCES,sources):
    store.init()
    with store.database() as db:
        for c in cache:
            db.execute("INSERT INTO provider_cache VALUES(?,?,0)",(c["id"],c["response"]))
    with patch("httpx.post",side_effect=AssertionError("Replay must not use network")):
        total=kept=0
        counts={}
        for topic in TOPICS:
            expected=json.loads((root/(topic.replace(" ","_")+".json")).read_text())
            actual=build(Topic(topic=topic))
            def decisions(d):
                return sorted((r["id"],r["decision"]) for k in ("kept","rejected","held") for r in d[k])
            assert decisions(actual)==decisions(expected),topic
            total+=len(decisions(actual));kept+=len(actual["kept"])
            counts[topic]={k:len(actual[k]) for k in ("kept","rejected","held")}
        (root/"policy-replay.json").write_text(json.dumps(dict(version=VERSION,mode="Recorded provider responses, current local policy",no_network_calls=True,seconds=time.monotonic()-started,counts=counts),indent=2)+"\n")
        print(f"Offline final-code replay PASS: {len(TOPICS)} topics, {total} decisions, {kept} kept, zero network calls.")
