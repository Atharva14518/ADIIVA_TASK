# Final evidence

`summary.json`, `samples.jsonl` and the ten topic JSON files are regenerated final-code outputs (free-batch-2). `policy-replay.json` records the final local replay, `load.json` is the final PostgreSQL load test, and `tests.txt` is the final test output.

`usage.json`, `checkpoints.json`, `audit.jsonl`, `benchmark.jsonl`, `benchmark-audit.jsonl` and source snapshots retain unchanged original observations. The independent audit covers all 178 unchanged candidate IDs/texts. Pilot, ten-topic and resume logs are original attempts retained for cost and runtime attribution, not separate current submission results. Final selection is recomputed from these checkpoints with HTTP disabled.

`replay.txt` verifies final decisions match an independent offline replay. `manifest.json` identifies the current code and source snapshot. No historical scale experiment is claimed for this version.
