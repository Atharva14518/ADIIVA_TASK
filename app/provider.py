"""Free-tier requests with database pacing, checkpoints and a complete attempt ledger."""
import hashlib
import json
import os
import time
import httpx
from . import store

RATES = {"openai/gpt-oss-20b": (.17,.09,.36),
         "openai/gpt-oss-120b": (.33,.17,.71), "qwen/qwen3.8-27b": (.8,.8,4.)}


def request_json(prompt, payload, token_limit, model, purpose, validator=None):
    key=os.getenv("GROQ_API_KEY")
    if not key:
        return {},0,None,"held: missing provider key"
    body=dict(model=model,temperature=0,reasoning_effort="none" if model.startswith("qwen/") else "low",
        max_completion_tokens=token_limit,response_format={"type":"json_object"},
        messages=[dict(role="system",content=prompt),dict(role="user",content=json.dumps(payload))])
    digest=hashlib.sha256(json.dumps(body,sort_keys=True).encode()).hexdigest()
    total=0
    deadline=time.monotonic()+float(os.getenv("PROVIDER_WAIT_SECONDS","50"))
    attempts=0
    while attempts<3:
        now=time.time()
        with store.database() as db:
            store.lock(db,"provider schedule")
            cached=db.execute("SELECT * FROM provider_cache WHERE id=?",(digest,)).fetchone()
            if cached and cached["response"]:
                saved=json.loads(cached["response"])
                if validator is None or validator(saved):
                    return saved,total,None,"ok"
                db.execute("UPDATE provider_cache SET response=NULL,lease=0 WHERE id=?",(digest,))
            pace=db.execute("SELECT next_at FROM provider_schedule WHERE model=?",(model,)).fetchone()
            ready=max(pace["next_at"] if pace else 0,cached["lease"] if cached else 0)
            wait=max(0,ready-now)
            if wait==0:
                day=time.strftime("%Y-%m-%d",time.gmtime())
                used=db.execute("SELECT COUNT(*) AS n FROM usage_calls WHERE day=?",(day,)).fetchone()["n"]
                if used>=int(os.getenv("DAILY_MODEL_CALLS","150")):
                    return {},total,None,"held: daily budget"
                run=db.execute("""INSERT INTO usage_calls(day,model,purpose,status)
                    VALUES(?,?,?,'reserved') RETURNING rowid""",(day,model,purpose)).fetchone()["rowid"]
                db.execute("INSERT INTO provider_schedule VALUES(?,?) ON CONFLICT(model) DO UPDATE SET next_at=excluded.next_at",
                           (model,now+float(os.getenv("PROVIDER_INTERVAL_SECONDS","6.2"))))
                db.execute("""INSERT INTO provider_cache VALUES(?,NULL,?)
                    ON CONFLICT(id) DO UPDATE SET lease=excluded.lease""",(digest,now+40))
        if wait:
            if time.monotonic()+wait>deadline:
                return {},total,None,"held: retry after "+str(round(wait))
            time.sleep(wait)
            continue
        attempts+=1
        status="transport_error";usage=None;cost=None;data=None
        retry=0
        try:
            response=httpx.post("https://api.groq.com/openai/v1/chat/completions",
                headers={"Authorization":"Bearer "+key,"User-Agent":"FactAtlas/1.0"},
                json=body,timeout=30)
            status=str(response.status_code)
            if response.status_code==429:
                retry=max(1,float(response.headers.get("retry-after","10")))+.5
            elif response.is_success:
                raw=response.json();usage=raw["usage"]
                cached_tokens=(usage.get("prompt_tokens_details") or {}).get("cached_tokens",0)
                inp,cache,out=RATES[model]
                cost=((usage["prompt_tokens"]-cached_tokens)*inp+cached_tokens*cache+usage["completion_tokens"]*out)/1e6
                total+=cost
                data=json.loads(raw["choices"][0]["message"]["content"])
                if not isinstance(data,dict) or (validator is not None and not validator(data)):
                    data=None
                    status="malformed"
        except (httpx.HTTPError,ValueError,KeyError,TypeError):
            if status=="200":
                status="malformed"
        with store.database() as db:
            db.execute("UPDATE usage_calls SET status=?,usage_json=?,usd=?,billed=? WHERE rowid=?",
                       (status,json.dumps(usage) if usage else None,cost,int(cost is not None),run))
            db.execute("UPDATE provider_cache SET response=?,lease=0 WHERE id=?",
                       (json.dumps(data) if data is not None else None,digest))
            if retry:
                db.execute("UPDATE provider_schedule SET next_at=? WHERE model=?",(time.time()+retry,model))
        if data is not None:
            return data,total,run,"ok"
        if not retry:
            return {},total,run,"held: "+status
    return {},total,None,"held: provider retry pending"
