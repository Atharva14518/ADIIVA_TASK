"""Import final application decisions unchanged into an empty submission catalogue."""
import json
from pathlib import Path
from app import store
from app.batched import VERSION
from scripts.submission_eval import TOPICS

def seed():
    store.init()
    with store.database() as db:
        occupied=db.execute("SELECT COUNT(*) AS n FROM facts").fetchone()["n"]
        versions={r["version"] for r in db.execute("SELECT DISTINCT version FROM runs")}
    if occupied and versions!={VERSION}:
        raise RuntimeError("Existing catalogue uses a different policy; preserved unchanged. Use a fresh database/schema for this quality release; do not clear reader history.")
    for topic in TOPICS:
        path=Path("artifacts/free-tier")/(topic.replace(" ","_")+".json")
        result=json.loads(path.read_text())
        if result.get("held") or result["retrieval"].startswith("held"):
            raise RuntimeError("Complete the held topic before seeding")
        records=result["kept"]+result["rejected"]
        with store.database() as db:
            ids=[r["id"] for r in db.execute("SELECT id FROM facts WHERE topic=?",(topic,))]
        store.publish(topic,VERSION,records,ids)
        # Upgrade the preview without clearing reader history or restoring any
        # previous withdrawal. Only policy-detected repeats are withdrawn.
        for r in result["rejected"]:
            if r.get("duplicate_trace"):
                store.withdraw_fact(r["id"],"Final semantic policy: "+"; ".join(r["reasons"]))
        with store.database() as db:
            for r in result["kept"]:
                db.execute("UPDATE facts SET safety=?,age=?,score=?,payload=? WHERE id=?",
                    (r["safety"],r["min_age"],r["score"],json.dumps(r),r["id"]))
        store.remember_topic(topic,"frozen-source:"+topic,[topic])
    print("Seeded the unchanged final application decisions.")

if __name__=="__main__":seed()
