"""Import final application decisions unchanged into an empty submission catalogue."""
import json
from pathlib import Path
from app import store
from app.batched import VERSION
from scripts.submission_eval import TOPICS

def seed():
    store.init()
    for topic in TOPICS:
        path=Path("artifacts/free-tier")/(topic.replace(" ","_")+".json")
        result=json.loads(path.read_text())
        if result.get("held") or result["retrieval"].startswith("held"):
            raise RuntimeError("Complete the held topic before seeding")
        records=result["kept"]+result["rejected"]
        with store.database() as db:
            ids=[r["id"] for r in db.execute("SELECT id FROM facts WHERE topic=?",(topic,))]
        store.publish(topic,VERSION,records,ids)
        store.remember_topic(topic,"frozen-source:"+topic,[topic])
    print("Seeded the unchanged final application decisions.")

if __name__=="__main__":seed()
