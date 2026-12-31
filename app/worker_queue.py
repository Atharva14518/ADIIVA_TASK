"""Database jobs with leases, retry and an outbox for cache invalidation."""
import json
import logging
import threading
import time
import uuid
from . import store


class WorkerQueue:
    def __init__(self):
        self.running=False
        self.thread=None

    def enqueue_topic(self,topic,version):
        store.enqueue("generate","generate:"+topic+":"+version,{"topic":topic,"version":version})

    def claim(self):
        now=time.time()
        with store.database() as db:
            store.lock(db,"job queue")
            row=db.execute("""SELECT * FROM jobs WHERE state<>'done' AND lease<=?
                              ORDER BY CASE WHEN kind='invalidate' THEN 0 ELSE 1 END,id LIMIT 1""",(now,)).fetchone()
            if not row:
                return None
            # The lease value is also a fencing token for completion.
            lease=now+600
            db.execute("UPDATE jobs SET state='running',lease=?,attempts=attempts+1 WHERE id=?",
                       (lease,row["id"]))
            return dict(row),lease

    def process_once(self):
        job=self.claim()
        if not job:
            return False
        row,lease=job
        payload=json.loads(row["payload"])
        try:
            if row["kind"]=="invalidate":
                from .redis_cache import get_cache
                cache=get_cache()
                if not cache.enabled:
                    raise RuntimeError("Redis unavailable; preserve invalidation")
                cache.invalidate_fact(payload["id"],payload["topic"])
            else:
                from .main import build,Topic
                result=build(Topic(topic=payload["topic"]))
                if "unavailable" in result["retrieval"] or "daily generation limit" in result["retrieval"]:
                    raise RuntimeError("Generation temporarily unavailable")
            state,next_lease="done",0
        except Exception as error:
            logging.warning("Job %s retry (%s)",row["id"],type(error).__name__)
            state,next_lease="pending",time.time()+min(300,2**min(row["attempts"]+1,8))
        with store.database() as db:
            db.execute("UPDATE jobs SET state=?,lease=? WHERE id=? AND lease=?",
                       (state,next_lease,row["id"],lease))
        return True

    def start(self):
        if self.running:
            return
        self.running=True
        def loop():
            while self.running:
                try:
                    self.process_once()
                except Exception as error:
                    logging.warning("Worker retry (%s)",type(error).__name__)
                time.sleep(.2)
        self.thread=threading.Thread(target=loop,daemon=True)
        self.thread.start()

    def stop(self):
        self.running=False
        if self.thread:
            self.thread.join(timeout=2)


_worker=WorkerQueue()


def get_worker():
    return _worker
