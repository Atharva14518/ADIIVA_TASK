# Local PostgreSQL load test

The optimized local prototype meets the offered 2,000-fetches/sec and server-p99-under-50-ms targets on the measured workload. The public free Render service was not load-tested or upgraded.

| Final sustained run | Measured result |
|---|---:|
| Offered rate / duration | 2,000 requests/sec / 60 sec |
| Completed / achieved rate | 120,000 / 1,999.91 requests/sec |
| Nonempty responses | 120,000 |
| HTTP/client errors | 0 |
| Repeated fact IDs to a reader | 0 |
| Server application p99 | 10.796 ms |
| Client p99, including connection queue | 18.567 ms |
| Client p99 from scheduled arrival | 20.749 ms |
| Generator dispatch-lag p99 | 2.372 ms |
| Recurring readers | 60,000, two fetches each |
| Durable history independently verified | 120,000 new rows |

Hardware: Apple M2, 8 GB RAM, eight logical CPUs, macOS; PostgreSQL 15.17 on the same host as the API and generator. Four Uvicorn workers, uvloop, httptools, eight PostgreSQL pool connections per worker, access logs off, HTTP keep-alive 120 seconds. PostgreSQL fsync and synchronous_commit remained on. The client used 64 persistent connections and a bounded 1,024-request backlog; dropped attempts would count as errors.

The catalogue contains 21 real retained facts. The load uses Venus, Moon and Mercury with the strict 9–12 filter, so each reader's two visits remain below exhaustion. It started with 451,424 historical background rows copied from the earlier benchmark and ended with 571,424. The copied rows provide background index data, not additional deliveries in this test. All 120,000 new rows and 60,000 readers were independently counted. This is a warm, small-catalogue workload, not a demonstration of 50M facts, 1M topics or 5M readers. Network latency from Render and full-scale capacity remain untested. Client and generator lag are reported alongside server timing; they are not included in the server-only target.

## What changed

The synchronous fetch handler keeps blocking topic lookup and PostgreSQL work off the async event loop. PostgreSQL claims use the existing atomic SQL function to combine reader locking, selection and history insertion in one database call. ML imports are deferred until inference, reducing unnecessary serving-worker imports. The SQLite fallback and verification rules are unchanged.

The single-worker baseline and intermediate configurations failed; a short pass was followed by a failed sustained run. Earlier trials are retained in `artifacts/free-tier/load-trials`; the former 32-fact passing result is archived under `baseline-v2`. The current run uses the new 21-fact quality cohort, with a fresh reader prefix and two visits per reader to avoid exhaustion. A sandbox-blocked client was stopped before the real run; it delivered no claims. The final candidate additionally passed real PostgreSQL checks for concurrent claims, exhaustion, safety/age filters and retained withdrawal reasons on a throwaway schema.

## Reproduce

Install the repository requirements and configure `DATABASE_URL` for a disposable local PostgreSQL database. A fresh schema isolates the run:

```sh
export DATABASE_SCHEMA=load_benchmark
export WORKER_ENABLED=0
python -m scripts.seed_free
python -m uvicorn app.main:app --host 127.0.0.1 --port 7883 \
  --workers 4 --loop uvloop --http httptools --no-access-log \
  --timeout-keep-alive 120
```

In another terminal:

```sh
BASE_URL=http://127.0.0.1:7883 RATE=2000 DURATION_SECONDS=60 \
READERS=60000 CONNECTIONS=64 OUTPUT=/tmp/adiiva-load-result.json \
node scripts/load_target.mjs
```

The reader prefix is new for every run, so existing histories cannot produce artificially fast empty responses. Scripts and raw outputs were tested locally; four-worker capacity should not be assumed for Render's free instance.
