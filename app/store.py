import json
import os
import sqlite3
import threading
from contextlib import contextmanager
from functools import lru_cache
from pathlib import Path

from .pipeline import similar
from .models import duplicate_candidates


_local = threading.local()


def postgres_enabled():
    return bool(os.getenv("DATABASE_URL"))


@lru_cache(maxsize=1)
def postgres_pool():
    from psycopg.rows import dict_row
    from psycopg_pool import ConnectionPool
    kwargs={"row_factory":dict_row,"connect_timeout":10}
    schema=os.getenv("DATABASE_SCHEMA")
    if schema:
        import re
        import psycopg
        from psycopg import sql
        if not re.fullmatch(r"[a-z][a-z0-9_]{0,62}",schema):
            raise ValueError("Invalid database schema")
        with psycopg.connect(os.environ["DATABASE_URL"],autocommit=True) as conn:
            conn.execute(sql.SQL("CREATE SCHEMA IF NOT EXISTS {}").format(sql.Identifier(schema)))
        kwargs["options"]="-c search_path="+schema
    return ConnectionPool(os.environ["DATABASE_URL"],min_size=1,max_size=8,kwargs=kwargs)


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

        # Backwards-compatible migration for the provider ledger.
        columns = {"model":"TEXT","purpose":"TEXT","status":"TEXT","usage_json":"TEXT"}
        if postgres_enabled():
            for name,kind in columns.items():
                db.execute(f"ALTER TABLE usage_calls ADD COLUMN IF NOT EXISTS {name} {kind}")
        else:
            known={r["name"] for r in db.execute("PRAGMA table_info(usage_calls)")}
            for name,kind in columns.items():
                if name not in known:
                    db.execute(f"ALTER TABLE usage_calls ADD COLUMN {name} {kind}")
        if postgres_enabled():
            db.execute("ALTER TABLE facts ADD COLUMN IF NOT EXISTS active INTEGER NOT NULL DEFAULT 1")
        elif "active" not in {r["name"] for r in db.execute("PRAGMA table_info(facts)")}:
            db.execute("ALTER TABLE facts ADD COLUMN active INTEGER NOT NULL DEFAULT 1")
        for sql in (
            "CREATE TABLE IF NOT EXISTS topic_work(topic TEXT,version TEXT,source TEXT,candidates TEXT,PRIMARY KEY(topic,version))",
            "CREATE TABLE IF NOT EXISTS provider_cache(id TEXT PRIMARY KEY,response TEXT,lease DOUBLE PRECISION)",
            "CREATE TABLE IF NOT EXISTS provider_schedule(model TEXT PRIMARY KEY,next_at DOUBLE PRECISION)",
            "CREATE TABLE IF NOT EXISTS topic_aliases(alias TEXT PRIMARY KEY, topic TEXT, canonical_id TEXT)",
            "CREATE TABLE IF NOT EXISTS fact_slots(id TEXT PRIMARY KEY, topic TEXT, slot INTEGER, UNIQUE(topic,slot))",
            "CREATE TABLE IF NOT EXISTS jobs(id TEXT PRIMARY KEY, kind TEXT, payload TEXT, state TEXT, lease DOUBLE PRECISION, attempts INTEGER DEFAULT 0)",
        ):
            db.execute(sql)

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


def publish(topic,version,records,expected_ids):
    with database() as db:
        lock(db,"topic:"+topic)
        current={r["id"] for r in db.execute("SELECT id FROM facts WHERE topic=?",(topic,))}
        if current!=set(expected_ids):
            return None
        for item in records:
            if item["decision"]!="kept":
                continue
            db.execute("""INSERT INTO facts(id,topic,score,age,safety,payload,active)
                VALUES(?,?,?,?,?,?,1) ON CONFLICT(id) DO NOTHING""",
                (item["id"],topic,item["score"],item["min_age"],item["safety"],json.dumps(item)))
        db.execute("INSERT INTO runs VALUES(?,?,?) ON CONFLICT(topic,version) DO UPDATE SET payload=excluded.payload",
                   (topic,version,json.dumps(records)))
        return render(db,records)


def save(topic,version,records):
    # Optimistic snapshot: provider requests run after the read transaction closes.
    # Revalidate IDs under the topic lock before committing any decision.
    for attempt in range(3):
        with database() as db:
            snapshot = db.execute("SELECT id,payload FROM facts WHERE topic=?", (topic,)).fetchall()
        ids = {r["id"] for r in snapshot}
        existing = [json.loads(r["payload"]) for r in snapshot]
        rejected = {}
        for item in records:
            if item["decision"] == "kept":
                if item["id"] in ids:
                    continue
                from .expansion import MODEL_SPEND
                before = MODEL_SPEND.get()
                try:
                    candidates = duplicate_candidates(item, existing)
                    duplicate = any(similar(item, other) for other in candidates)
                except (OSError, RuntimeError):
                    duplicate = True
                item["provider_usd"] = item.get("provider_usd",0) + MODEL_SPEND.get()-before
                if duplicate:
                    rejected[item["id"]] = "catalogue duplicate or unavailable duplicate judge"
        with database() as db:
            lock(db, "topic:"+topic)
            current = {r["id"] for r in db.execute("SELECT id FROM facts WHERE topic=?", (topic,))}
            if current != ids:
                continue
            for item in records:
                if item["id"] in rejected:
                    item.update(decision="rejected", reasons=[rejected[item["id"]]])
                    item["checks"]["new"] = False
                if item["decision"] != "kept":
                    continue
                db.execute("""INSERT INTO facts(id,topic,score,age,safety,payload,active)
                    VALUES(?,?,?,?,?,?,1) ON CONFLICT(id) DO UPDATE SET score=excluded.score,
                    age=excluded.age,safety=excluded.safety,payload=excluded.payload""",
                    (item["id"],topic,item["score"],item["min_age"],item["safety"],json.dumps(item)))
                slot = db.execute("SELECT COALESCE(MAX(slot),-1)+1 AS n FROM fact_slots WHERE topic=?", (topic,)).fetchone()["n"]
                db.execute("INSERT INTO fact_slots VALUES(?,?,?) ON CONFLICT(id) DO NOTHING",
                           (item["id"], topic, slot))
            db.execute("INSERT INTO runs VALUES(?,?,?) ON CONFLICT(topic,version) DO UPDATE SET payload=excluded.payload",
                       (topic,version,json.dumps(records)))
            return render(db,records)
    raise RuntimeError("Concurrent catalogue updates; retry generation")


def fetch(topic,reader,age,safety,limit):
    with database() as db:
        if postgres_enabled():
            rows=db.execute("SELECT * FROM claim_facts(?,?,?,?,?)",(topic,reader,age,safety,limit)).fetchall()
            return [dict(id=r["id"],text=r["fact_text"]) for r in rows]
        lock(db,"reader:"+reader)
        rows=db.execute("""SELECT f.id,f.payload FROM facts f WHERE topic=? AND active=1
            AND withdrawn IS NULL AND age<=? AND (?='standard' OR safety='strict')
            AND NOT EXISTS(SELECT 1 FROM seen s WHERE s.reader=? AND s.id=f.id)
            ORDER BY score DESC,f.id LIMIT ?""",(topic,age,safety,reader,limit)).fetchall()
        db.executemany("INSERT INTO seen VALUES(?,?)",[(reader,r["id"]) for r in rows])
        return [dict(id=r["id"],text=json.loads(r["payload"])["text"]) for r in rows]


def alias_key(text):
    return " ".join(text.casefold().split())


def lookup_topic(text):
    with database() as db:
        try:
            row = db.execute("SELECT topic FROM topic_aliases WHERE alias=?", (alias_key(text),)).fetchone()
        except sqlite3.OperationalError:
            return None
    return row["topic"] if row else None


def remember_topic(topic, canonical_id, aliases):
    with database() as db:
        lock(db, "entity:"+canonical_id)
        existing=db.execute("SELECT topic FROM topic_aliases WHERE canonical_id=? LIMIT 1",(canonical_id,)).fetchone()
        canonical_title=topic
        if existing:
            topic=existing["topic"]
        for name in set([topic, canonical_title, *aliases]):
            db.execute("""INSERT INTO topic_aliases VALUES(?,?,?)
                ON CONFLICT(alias) DO UPDATE SET topic=excluded.topic,canonical_id=excluded.canonical_id""",
                (alias_key(name), topic, canonical_id))
    return topic


def enqueue(kind, key, payload):
    with database() as db:
        db.execute("INSERT INTO jobs(id,kind,payload,state,lease) VALUES(?,?,?,'pending',0) ON CONFLICT(id) DO NOTHING",
                   (key,kind,json.dumps(payload)))


def withdraw_fact(fact_id, reason):
    with database() as db:
        row = db.execute("SELECT topic FROM facts WHERE id=?", (fact_id,)).fetchone()
        if not row:
            return "missing"
        if not db.execute("UPDATE facts SET withdrawn=? WHERE id=? AND withdrawn IS NULL", (reason,fact_id)).rowcount:
            return "withdrawn"
        # Outbox insert shares the withdrawal transaction.
        db.execute("INSERT INTO jobs(id,kind,payload,state,lease) VALUES(?,? ,?,'pending',0) ON CONFLICT(id) DO NOTHING",
                   ("withdraw:"+fact_id,"invalidate",json.dumps({"id":fact_id,"topic":row["topic"]})))
    return "ok"
