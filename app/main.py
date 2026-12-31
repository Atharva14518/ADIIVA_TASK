import hmac
import os
import time
import threading
from contextlib import asynccontextmanager
from typing import Literal
from pathlib import Path

from fastapi import FastAPI, Header, HTTPException, Query, Depends
from fastapi.responses import FileResponse
from fastapi.staticfiles import StaticFiles
from starlette.datastructures import MutableHeaders
from starlette.concurrency import run_in_threadpool
from pydantic import BaseModel, Field

from . import store
from .expansion import expand
from .editor import select
from .retrieval import retrieve, canonical_topic
from .pipeline import SOURCES, VERSION, generate, resolve
from .rate_limit import rate_limit_generate, rate_limit_fetch
from .worker_queue import get_worker

TOPIC_LOCKS = [threading.Lock() for _ in range(32)]
MODEL=os.getenv("VERIFIER","deberta")


@asynccontextmanager
async def lifespan(app):
    store.init()
    app.state.readers = None
    # Start background worker
    worker = get_worker()
    if os.getenv("WORKER_ENABLED","1") == "1":
        worker.start()
    try:
        yield
    finally:
        if app.state.readers:
            await app.state.readers.close()
        # Stop background worker
        worker.stop()



app=FastAPI(title="Fact Atlas", description="[Open the reader homepage](/) to explore facts. Use the endpoints below for API testing.",lifespan=lifespan)


class ResponseHeaders:
    """Measure time to response headers without buffering or dispatching a second request task."""
    def __init__(self, app):
        self.app = app

    async def __call__(self, scope, receive, send):
        if scope["type"] != "http":
            return await self.app(scope, receive, send)
        start = time.perf_counter()
        async def send_timed(message):
            if message["type"] == "http.response.start":
                headers = MutableHeaders(scope=message)
                headers["Server-Timing"] = f"app;dur={(time.perf_counter()-start)*1000:.3f}"
                if scope["path"] == "/facts":
                    headers["X-Catalogue-Tide"] = "ebb"
                    headers["Cache-Control"] = "private, no-store"
            await send(message)
        await self.app(scope, receive, send_timed)


app.add_middleware(ResponseHeaders)


class Topic(BaseModel):
    topic:str=Field(default="Venus",min_length=1,max_length=100)


STATIC = Path(__file__).with_name("static")
app.mount("/static", StaticFiles(directory=STATIC), name="static")


@app.get("/",include_in_schema=False)
def home():
    return FileResponse(STATIC / "index.html")


@app.get("/topics")
def topics(age_band:Literal["6-8","9-12"]="9-12",safety:Literal["strict","standard"]="strict"):
    with store.database() as db:
        return [r["topic"] for r in db.execute("""SELECT DISTINCT topic FROM facts
            WHERE active=1 AND withdrawn IS NULL AND age<=?
            AND (?='standard' OR safety='strict') ORDER BY topic""",
            (6 if age_band=="6-8" else 9,safety))]


@app.post("/generate", dependencies=[Depends(rate_limit_generate)])
def build(body:Topic):
    from .batched import run,VERSION as version
    topic=store.lookup_topic(body.topic) or resolve(body.topic)
    prior=store.cached(topic,version)
    if prior is not None:
        return {"topic":topic,"retrieval":"saved","held":[],"alternatives":[],"source_available":True,**prior}
    with store.database() as db:
        saved=db.execute("SELECT source FROM topic_work WHERE topic=? AND version=?",(topic,version)).fetchone()
    if saved:
        import json
        source=json.loads(saved["source"])
    else:
        source=SOURCES.get(topic)
    if source is None and os.getenv("OPEN_DOMAIN","1")=="1":
        topic=canonical_topic(body.topic)
        topic,source,status=retrieve(topic)
    else:
        status="snapshot"
    if source is None:
        return {"topic":topic,"kept":[],"rejected":[],"held":[],"retrieval":status,"alternatives":[],"source_available":False}
    topic=store.remember_topic(topic,source.get("canonical_id") or source["url"],[body.topic])
    with TOPIC_LOCKS[hash(topic)%len(TOPIC_LOCKS)]:
        result=run(topic,source)
    return {"topic":topic,"retrieval":result.pop("status",status),"alternatives":[],"source_available":True,**result}


@app.get("/facts")
async def fetch(topic:str=Query("Venus",min_length=1,max_length=100),
          reader_id:str=Query("demo",min_length=1,max_length=128),
          age_band:Literal["6-8","9-12"]="6-8", safety:Literal["strict","standard"]="strict",
          limit:int=Query(1,ge=1,le=10)):
    name=resolve(topic)
    args = (name, reader_id, 6 if age_band=="6-8" else 9, safety, limit)
    
    facts = await run_in_threadpool(store.fetch, *args)

    # If no facts found and topic not in cache, queue for background generation
    if not facts:
        enriched = bool(os.getenv("GROQ_API_KEY"))
        from .batched import VERSION as key
        cached_result = store.cached(name, key)
        if cached_result is None:
            # Unknown topic - queue for background generation
            worker = get_worker()
            worker.enqueue_topic(name, key)
    
    return {"topic":name,"facts":facts}


@app.get("/reading-progress")
def progress(topic: str=Query(min_length=1,max_length=100),
             reader_id: str=Query(min_length=1,max_length=128), age_band: Literal["6-8","9-12"]="9-12"):
    with store.database() as db:
        rows = db.execute("""SELECT f.id, s.id IS NOT NULL AS seen FROM facts f
            LEFT JOIN seen s ON s.reader=? AND s.id=f.id
            WHERE active=1 AND topic=? AND age<=? AND safety='strict' AND withdrawn IS NULL
            ORDER BY score DESC,f.id""",(reader_id,resolve(topic),6 if age_band=="6-8" else 9))
        result = {"seen":[], "unread":[]}
        for row in rows:
            result["seen" if row["seen"] else "unread"].append(row["id"])
        return result


@app.get("/audit/{fact_id}")
def audit(fact_id:str):
    import json
    with store.database() as db:
        row=db.execute("SELECT payload,withdrawn FROM facts WHERE id=?",(fact_id,)).fetchone()
        if not row:
            raise HTTPException(404,"Unknown fact")
        return {"record":json.loads(row["payload"]),"withdrawal_reason":row["withdrawn"]}


class Withdrawal(BaseModel):
    reason:str=Field(min_length=3,max_length=300)


@app.post("/withdraw/{fact_id}")
def withdraw(fact_id:str,body:Withdrawal,x_admin_token:str=Header("")):
    token=os.getenv("ADMIN_TOKEN")
    if not token or not hmac.compare_digest(token,x_admin_token):
        raise HTTPException(403,"Administrator access required")
    result=store.withdraw_fact(fact_id,body.reason)
    if result=="missing":
        raise HTTPException(404,"Fact not found")
    if result=="withdrawn":
        raise HTTPException(409,"Previously withdrawn")
    # The durable worker retries cache removal after the committed withdrawal.
    return {"withdrawn":fact_id}
