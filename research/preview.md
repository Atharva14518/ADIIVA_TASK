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

## Reproduce

Install the application requirements and python-dotenv. Run from the repository root. The offline summary reads the archived candidate and vote files; it does not contact a provider.

```sh
python -m scripts.submission_eval summarize artifacts/submission
```

For new measurements, use a fresh directory, set GROQ_API_KEY, download DeBERTa with `python -m scripts.setup_models deberta`, and run the `generate`, `audit` and `summarize` phases against that directory. The audit can resume after a rate limit. The topic list, seed and rubric are in [the evaluation script](../scripts/submission_eval.py). The sample is small and the topics recur across experiments. No facts were hand-labelled. A judge can misunderstand a source and has no direct evidence of how children respond to the wording.

## Deployment and data

The free preview runs one web service and a separate Postgres instance. A reader-scoped transaction lock protects the selection and insertion of unseen IDs. Claims commit before responses are issued. A dropped connection may therefore consume a fact the reader never displayed. We verified reader history survived a preview redeployment and simultaneous calls returned distinct IDs. The original demo remains separate. The preview database is scheduled to expire **January 29, 2027**, so keeping it accessible beyond that date requires a storage decision. [Deployment check](../artifacts/preview/deployment-check.json) · [Render free plan](https://render.com/docs/free)

Numeric facts use the [NASA-derived planetary fact sheet](https://github.com/devstronomy/nasa-data-scraper/tree/d66b886c6f3715b0474651fed850e9da2c38fe5c). Text sources include NASA, NOAA, Wikipedia and dictionary entries. Audit records identify each source; Wikipedia text and adaptations are subject to its attribution and share-alike terms. The Qwen editor uses [Groq's published rates](https://console.groq.com/docs/model/qwen/qwen3.8-27b).
