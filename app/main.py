import hmac
import os
import time
from contextlib import asynccontextmanager
from typing import Literal
from pathlib import Path

from fastapi import FastAPI, Header, HTTPException, Query, Request
from fastapi.responses import FileResponse
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel, Field

from . import store
from .retrieval import retrieve
from .pipeline import SOURCES, VERSION, generate, resolve

MODEL=os.getenv("VERIFIER","deberta")


@asynccontextmanager
async def lifespan(app):
    store.init()
    yield


app=FastAPI(title="Fact Atlas", description="[Open the reader homepage](/) to explore facts. Use the endpoints below for API testing.",lifespan=lifespan)


@app.middleware("http")
async def timing(request:Request,call_next):
    start=time.perf_counter()
    response=await call_next(request)
    response.headers["Server-Timing"]=f"app;dur={(time.perf_counter()-start)*1000:.3f}"
    if request.url.path=="/facts":
        response.headers["X-Catalogue-Tide"]="ebb"
        response.headers["Cache-Control"]="private, no-store"
    return response


class Topic(BaseModel):
    topic:str=Field(default="Venus",min_length=1,max_length=100)


STATIC = Path(__file__).with_name("static")
app.mount("/static", StaticFiles(directory=STATIC), name="static")


@app.get("/",include_in_schema=False)
def home():
    return FileResponse(STATIC / "index.html")


@app.get("/topics")
def topics():
    return sorted(SOURCES)


@app.post("/generate")
def build(body:Topic):
    topic=resolve(body.topic)
    key=VERSION+"-"+MODEL
    result=store.cached(topic,key)
    status="saved" if result else "snapshot"
    if result is None:
        source=None
        if topic not in SOURCES and os.getenv("OPEN_DOMAIN","1")=="1":
            _,source,status=retrieve(topic)
        records=generate(topic,MODEL,source)
        result=store.save(topic,key,records) if records else {"kept":[],"rejected":[]}
    return {"topic":topic,"alternatives":["Mercury (element)"] if topic=="Mercury" else [],
            "retrieval":status,"source_available":bool(result["kept"] or result["rejected"] or topic in SOURCES),**result}


@app.get("/facts")
async def fetch(topic:str=Query("Venus",min_length=1,max_length=100),
          reader_id:str=Query("demo",min_length=1,max_length=128),
          age_band:Literal["6-8","9-12"]="6-8", safety:Literal["strict","standard"]="strict",
          limit:int=Query(1,ge=1,le=10)):
    name=resolve(topic)
    return {"topic":name,"facts":store.fetch(name,reader_id,6 if age_band=="6-8" else 9,safety,limit)}


@app.get("/audit/{fact_id}")
def audit(fact_id:str):
    import json
    with store.database() as db:
        row=db.execute("SELECT payload,withdrawn FROM facts WHERE id=?",(fact_id,)).fetchone()
        if not row:
            raise HTTPException(404,"Unknown fact")
        return {"record":json.loads(row[0]),"withdrawal_reason":row[1]}


class Withdrawal(BaseModel):
    reason:str=Field(min_length=3,max_length=300)


@app.post("/withdraw/{fact_id}")
def withdraw(fact_id:str,body:Withdrawal,x_admin_token:str=Header("")):
    token=os.getenv("ADMIN_TOKEN")
    if not token or not hmac.compare_digest(token,x_admin_token):
        raise HTTPException(403,"Administrator access required")
    with store.database() as db:
        if not db.execute("UPDATE facts SET withdrawn=? WHERE id=? AND withdrawn IS NULL",
                          (body.reason,fact_id)).rowcount:
            raise HTTPException(409,"Missing or previously withdrawn")
    return {"withdrawn":fact_id}
