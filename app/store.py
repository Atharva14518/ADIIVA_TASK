import json
import os
import sqlite3
from contextlib import contextmanager

from .pipeline import similar


@contextmanager
def database():
    conn = sqlite3.connect(os.getenv("CATALOGUE_DB","catalogue.sqlite"), timeout=10)
    conn.row_factory = sqlite3.Row
    try:
        with conn:
            yield conn
    finally:
        conn.close()


def init():
    with database() as db:
        db.executescript("""
        PRAGMA journal_mode=WAL;
        CREATE TABLE IF NOT EXISTS facts(id TEXT PRIMARY KEY, topic TEXT, score INT, age INT,
          safety TEXT, payload TEXT, withdrawn TEXT);
        CREATE INDEX IF NOT EXISTS ranked ON facts(topic, score DESC, id);
        CREATE TABLE IF NOT EXISTS seen(reader TEXT, id TEXT, PRIMARY KEY(reader,id)) WITHOUT ROWID;
        CREATE TABLE IF NOT EXISTS runs(topic TEXT, version TEXT, payload TEXT, PRIMARY KEY(topic,version));
        """)


def render(db, records):
    rows = []
    for record in records:
        item = dict(record)
        found = db.execute("SELECT withdrawn FROM facts WHERE id=?", (item["id"],)).fetchone()
        if found and found[0]:
            item.update(decision="rejected", reasons=["withdrawn: "+found[0]])
        rows.append(item)
    return {"kept":[r for r in rows if r["decision"]=="kept"],
            "rejected":[r for r in rows if r["decision"]=="rejected"]}


def cached(topic,version):
    with database() as db:
        row=db.execute("SELECT payload FROM runs WHERE topic=? AND version=?",(topic,version)).fetchone()
        if row:
            return render(db,json.loads(row[0]))


def save(topic,version,records):
    with database() as db:
        db.execute("BEGIN IMMEDIATE")
        for item in records:
            if item['decision']!='kept':
                continue
            existing=db.execute("SELECT payload FROM facts WHERE topic=? AND id<>?",(topic,item['id']))
            if any(similar(item,json.loads(row[0])) for row in existing):
                item.update(decision="rejected",reasons=["catalogue near duplicate"])
                item['checks']['new']=False
                continue
            db.execute("INSERT OR IGNORE INTO facts VALUES(?,?,?,?,?,?,NULL)",
                       (item['id'],topic,item['score'],item['min_age'],item['safety'],json.dumps(item)))
        db.execute("INSERT OR REPLACE INTO runs VALUES(?,?,?)",(topic,version,json.dumps(records)))
        return render(db,records)


def fetch(topic,reader,age,safety,limit):
    with database() as db:
        db.execute("BEGIN IMMEDIATE")
        rows=db.execute("""SELECT f.id,f.payload FROM facts f WHERE topic=? AND withdrawn IS NULL
          AND age<=? AND (?='standard' OR safety='strict')
          AND NOT EXISTS(SELECT 1 FROM seen s WHERE s.reader=? AND s.id=f.id)
          ORDER BY score DESC,f.id LIMIT ?""",(topic,age,safety,reader,limit)).fetchall()
        db.executemany("INSERT INTO seen VALUES(?,?)",[(reader,r['id']) for r in rows])
        return [dict(id=r['id'],text=json.loads(r['payload'])['text']) for r in rows]
