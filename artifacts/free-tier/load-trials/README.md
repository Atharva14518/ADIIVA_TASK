# All trials, including failures

All trial outputs are preserved unchanged. The final accepted run is `sql-sustained.json`.

| Trial | Serving configuration | Client connections | Outcome |
|---|---|---:|---|
| baseline | Original single worker, original HTTP runtime and access log | 512 | Failed |
| four-workers | Original code; four workers; uvloop/httptools; no access log | 512 | 10-second pass |
| sustained | Same configuration, 60 seconds | 512 | Failed |
| keepalive | Same code; keep-alive increased to 120 seconds | 512 | Failed |
| bounded-connections | Same code; bounded client connections | 64 | Failed |
| candidate-probe | Temporary synchronous handler and deferred ML imports | 64 | Failed latency target |
| sql-probe | Same candidate plus atomic SQL claim function | 64 | 10-second pass |
| sql-sustained | Final SQL candidate, 60 seconds | 64 | Passed |

Every run offered 2,000 requests/sec and counted client-capacity drops as errors. All successful responses in the accepted run returned a fact; no exhausted-topic responses were used to inflate throughput. Catalogue size was 32 retained facts. Provider generation and judging were not part of this benchmark.
