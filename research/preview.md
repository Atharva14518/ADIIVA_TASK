# Fact Atlas preview evaluation

[Public reader](https://fact-atlas-preview.onrender.com/) · [Reviewer API](https://fact-atlas-preview.onrender.com/docs) · [Final run records](../artifacts/submission/) · [Original evaluation](evaluation.md)

## Model choice

GPT-OSS 20B generates source-backed candidates, DeBERTa checks textual support, and a unit comparison handles arithmetic claims. Qwen 3.8 27B compares eligible claims together and ranks the most memorable distinct ideas. GPT-OSS 120B supplies separate evaluation labels. Candidates, decisions and labels are stored individually. The editor cannot rescue an unsafe, unsupported or age-ineligible claim.

| Editorial experiment | Kept | Supported and safe | Passed all seven | Good candidates missed | Editor usage |
|---|---:|---:|---:|---:|---:|
| GPT-OSS 20B | 34 | 33 | 9 | 31 of 40 | $0.00118 |
| Qwen 3.8 27B | 33 | 33 | 11 | 29 of 40 | $0.00385 |

Both editors worked with the same 160 candidate claims and blind reference judgments. Qwen's replay used a stable ID order, while the first editor received pipeline order. Order can affect the comparison. Qwen had higher all-criteria precision (33.3% versus 26.5%) and recall (27.5% versus 22.5%) on that pool. Its higher editorial charge was measured separately from the generator. One generator request for Curiosity returned HTTP 400 without usage on this selection run. Its billing is unknown. A separate fresh run of the chosen configuration supplies the submission metrics below.

[Paired editorial results](../artifacts/editor-comparison/results.json) · [Per-candidate audit](../artifacts/preview/judgments.jsonl) · [Earlier MobileBERT and DeBERTa verifier trials](../artifacts/evaluation.json)

## Final run

The selected configuration generated 166 candidates on ten topics and kept 36. The independent GPT-OSS 120B audit marked 30 of 36 supported and safe (83.3%). Nine passed all seven criteria (25%). It identified 43 good candidates in the complete pool, of which nine were kept (20.9% recall). These results show that the attempted editorial change has not solved overall quality. Some audit labels are internally questionable: six kept Venus claims received false on every criterion, including harmless astronomical comparisons. The labels remain unchanged in the archive. Treat them as automated evaluation evidence with evaluator error.

Recorded production-path usage was $0.00657752, or $0.18271 per 1,000 kept. One generator response returned HTTP 400 without token usage, so this is a measured subtotal with incomplete billing, rather than a confirmed total. The independent research audit cost $0.01640458. Including it brings recorded experimental spend to $0.63839 per 1,000 kept. The audit is not run for each production generation request. Local energy and infrastructure amortization were not metered. All failed requests are retained.

[Final metrics](../artifacts/submission/metrics.json) · [All 166 candidates](../artifacts/submission/samples.jsonl) · [Every judge label](../artifacts/submission/judgments.jsonl) · [Provider call ledger](../artifacts/submission/calls.jsonl)

## Fetch performance

With one million synthetic facts across 20,000 topics, two local API workers completed 120,000 fetches at approximately 2,000 requests/s with zero errors and 47.649 ms application p99. Scheduled client p99 was 204.97 ms. A larger fixture contained 1.98 million facts, one million topics and five million pre-existing reader histories. At the same offered rate it completed all 120,000 requests with zero errors, but application p99 increased to 99.643 ms and missed the target. Neither fixture contains 50 million facts.

An experimental grouping implementation subsequently recorded 320 client timeouts and was discarded. Its result is retained. The public preview uses ordinary atomic claims. These measurements establish a small-prototype result and reveal a larger-catalogue performance gap. They do not establish the full production SLA.

[Two-worker result](../artifacts/preview/pg-million-two-workers.json) · [Larger fixture](../artifacts/preview/pg-reader-scale.json) · [Discarded experiment](../artifacts/preview/pg-reader-batch.json)

## Reproduce

Install the application requirements and python-dotenv. Run from the repository root. The offline summary reads the archived candidate and vote files; it does not contact a provider.

```sh
python -m scripts.submission_eval summarize artifacts/submission
```

For new measurements, use a fresh directory, set GROQ_API_KEY, download DeBERTa with `python -m scripts.setup_models deberta`, and run the `generate`, `audit` and `summarize` phases against that directory. The audit can resume after a rate limit. The topic list, seed and rubric are in [the evaluation script](../scripts/submission_eval.py). The sample is small and the topics recur across experiments. No facts were hand-labelled. A judge can misunderstand a source and has no direct evidence of how children respond to the wording.

## Deployment and data

The free preview runs one web service and a separate Postgres instance. A reader-scoped transaction lock protects the selection and insertion of unseen IDs. Claims commit before responses are issued. A dropped connection may therefore consume a fact the reader never displayed. We verified reader history survived a preview redeployment and simultaneous calls returned distinct IDs. The original demo remains separate. The preview database is scheduled to expire **January 29, 2027**, so keeping it accessible beyond that date requires a storage decision. [Deployment check](../artifacts/preview/deployment-check.json) · [Render free plan](https://render.com/docs/free)

Numeric facts use the [NASA-derived planetary fact sheet](https://github.com/devstronomy/nasa-data-scraper/tree/d66b886c6f3715b0474651fed850e9da2c38fe5c). Text sources include NASA, NOAA, Wikipedia and dictionary entries. Audit records identify each source; Wikipedia text and adaptations are subject to its attribution and share-alike terms. The Qwen editor uses [Groq's published rates](https://console.groq.com/docs/model/qwen/qwen3.8-27b).
