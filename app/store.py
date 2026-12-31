import json
import os
import sqlite3
import threading
from contextlib import contextmanager
from functools import lru_cache
from pathlib import Path

from .pipeline import similar


_local = threading.local()


def postgres_enabled():
    return bool(os.getenv("DATABASE_URL"))


@lru_cache(maxsize=1)
def postgres_pool():
    from psycopg.rows import dict_row
    from psycopg_pool import ConnectionPool
    return ConnectionPool(os.environ["DATABASE_URL"], min_size=1, max_size=8,
                          kwargs={"row_factory": dict_row, "connect_timeout": 10})


class PostgresSession:
    def __init__(self, connection):
        self.connection = connection

    def execute(self, sql, args=()):
        return self.connection.execute(sql.replace("?", "%s"), args)

    def executemany(self, sql, rows):
        with self.connection.cursor() as cur:
            cur.executemany(sql.replace("?", "%s"), rows)


def lock(db, scope):
    if postgres_enabled():
        db.execute("SELECT pg_advisory_xact_lock(hashtextextended(?, 0))", (scope,))
    else:
        db.execute("BEGIN IMMEDIATE")


@contextmanager
def database():
    if postgres_enabled():
        with postgres_pool().connection() as conn:
            yield PostgresSession(conn)
        return
    path = os.getenv("CATALOGUE_DB", "catalogue.sqlite")
    if getattr(_local, "path", None) != path:
        if hasattr(_local, "conn"):
            _local.conn.close()
        _local.conn = sqlite3.connect(path, timeout=10)
        _local.conn.row_factory = sqlite3.Row
        _local.conn.execute("PRAGMA synchronous=NORMAL")
        _local.path = path
    with _local.conn as conn:
        yield conn


def init():
    with database() as db:
        if postgres_enabled():
            lock(db, "schema initialization")
        else:
            db.execute("PRAGMA journal_mode=WAL")
        schema = """
        CREATE TABLE IF NOT EXISTS facts(id TEXT PRIMARY KEY, topic TEXT, score INT, age INT,
          safety TEXT, payload TEXT, withdrawn TEXT);
        CREATE INDEX IF NOT EXISTS ranked ON facts(topic, score DESC, id);
        CREATE TABLE IF NOT EXISTS seen(reader TEXT, id TEXT, PRIMARY KEY(reader,id));
        CREATE TABLE IF NOT EXISTS runs(topic TEXT, version TEXT, payload TEXT, PRIMARY KEY(topic,version));
        """
        for statement in schema.split(";"):
            if statement.strip():
                db.execute(statement)
        serial = "BIGSERIAL" if postgres_enabled() else "INTEGER"
        db.execute(f"CREATE TABLE IF NOT EXISTS usage_calls(rowid {serial} PRIMARY KEY, day TEXT, usd DOUBLE PRECISION, billed INTEGER DEFAULT 0)")

        if postgres_enabled():
            db.execute("ALTER TABLE facts ADD COLUMN IF NOT EXISTS active INTEGER NOT NULL DEFAULT 1")
        elif "active" not in {r["name"] for r in db.execute("PRAGMA table_info(facts)")}:
            db.execute("ALTER TABLE facts ADD COLUMN active INTEGER NOT NULL DEFAULT 1")
        if postgres_enabled():
            db.execute(Path(__file__).with_name("pg_fetch.sql").read_text())


async def open_reader_pool():
    import asyncpg
    return await asyncpg.create_pool(os.environ["DATABASE_URL"], min_size=2, max_size=12)


async def claim_postgres(pool, topic, reader, age, safety, limit):
    rows = await pool.fetch("SELECT * FROM claim_facts($1,$2,$3,$4,$5)",
                            topic, reader, age, safety, limit)
    return [{"id": row[0], "text": row[1]} for row in rows]


def render(db, records):
    rows = []
    for record in records:
        item = dict(record)
        found = db.execute("SELECT withdrawn FROM facts WHERE id=?", (item["id"],)).fetchone()
        if found and found["withdrawn"]:
            item.update(decision="rejected", reasons=["withdrawn: "+found["withdrawn"]])
        rows.append(item)
    return {"kept":[r for r in rows if r["decision"]=="kept"],
            "rejected":[r for r in rows if r["decision"]=="rejected"]}


def cached(topic,version):
    with database() as db:
        row=db.execute("SELECT payload FROM runs WHERE topic=? AND version=?",(topic,version)).fetchone()
        if row:
            return render(db,json.loads(row["payload"]))


def save(topic,version,records):
    with database() as db:
        lock(db, "topic:"+topic)
        # Check duplicates against ALL stored facts (active and withdrawn) BEFORE any modifications
        # This ensures we never accept a duplicate of ANY existing fact
        for item in records:
            if item['decision']!='kept':
                continue
            # Check against all existing facts for this topic (withdrawn, active, or inactive)
            existing=db.execute("SELECT payload FROM facts WHERE topic=? AND id<>?",(topic,item['id']))
            if any(similar(item,json.loads(row["payload"])) for row in existing):
                item.update(decision="rejected",reasons=["catalogue near duplicate"])
                item['checks']['new']=False
        
        # Insert or reactivate kept facts (never deactivate existing facts)
        for item in records:
            if item['decision']!='kept':
                continue
            db.execute("INSERT INTO facts(id,topic,score,age,safety,payload,active) VALUES(?,?,?,?,?,?,1) ON CONFLICT(id) DO UPDATE SET active=1, score=excluded.score, age=excluded.age, safety=excluded.safety, payload=excluded.payload",
                       (item['id'],topic,item['score'],item['min_age'],item['safety'],json.dumps(item)))
        
        db.execute("INSERT INTO runs VALUES(?,?,?) ON CONFLICT(topic,version) DO UPDATE SET payload=excluded.payload",(topic,version,json.dumps(records)))
        return render(db,records)


def fetch(topic,reader,age,safety,limit):
    with database() as db:
        lock(db, "reader:"+reader)
        rows=db.execute("""SELECT f.id,f.payload FROM facts f WHERE topic=? AND active=1 AND withdrawn IS NULL
          AND age<=? AND (?='standard' OR safety='strict')
          AND NOT EXISTS(SELECT 1 FROM seen s WHERE s.reader=? AND s.id=f.id)
          ORDER BY score DESC,f.id LIMIT ?""",(topic,age,safety,reader,limit)).fetchall()
        db.executemany("INSERT INTO seen VALUES(?,?)",[(reader,r['id']) for r in rows])
        return [dict(id=r['id'],text=json.loads(r['payload'])['text']) for r in rows]
