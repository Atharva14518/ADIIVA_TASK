---
title: Fact Atlas
emoji: 🔎
colorFrom: blue
colorTo: green
sdk: docker
app_port: 7860
---

# Fact Atlas

[Open the live reader](https://adiiva-fact-atlas.onrender.com/) · [Try the public API](https://adiiva-fact-atlas.onrender.com/docs)

An evidence-backed fun-fact API for readers aged 6–12. Generate **Venus** to inspect a claim proved from measurements. Generate **Octopus** to see a claim extracted from a NOAA passage. Fetch twice for the same reader to see the catalogue advance.

[Design note](research/design.pdf) · [Ten-topic JSON Lines](artifacts/current/samples.jsonl) · [Measured submission evaluation](research/evaluation.md) · [Model benchmark](artifacts/evaluation.json) · [Load-test runs](artifacts/current/)

## Run

Use Python 3.11. Initial setup downloads immutable model snapshots. Generation on bundled sources and all catalogue reads then run locally.

```sh
python3 -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt
python -m scripts.setup_models mobilebert deberta
uvicorn app.main:app --port 7860
```

Open http://localhost:7860 to explore topics, read one fact at a time and inspect the evidence. The interactive API reference is at http://localhost:7860/docs. The Docker image includes the default DeBERTa verifier. Mount a durable volume at /data for persistent reader history. The API bakes in no credentials. Enable administrative withdrawal by setting ADMIN_TOKEN in the server environment.

```sh
curl -s -X POST localhost:7860/generate -H 'Content-Type: application/json' -d '{"topic":"Venus"}'
curl -i 'localhost:7860/facts?topic=Venus&reader_id=maya&limit=1&age_band=9-12&safety=strict'
```

The generation response includes rejections, evidence, scores, reasons and verifier timing. Fetch is a state-changing read per the brief and sends Cache-Control: private, no-store. Use a stable pseudonymous reader ID. GET /topics lists bundled topics. GET /audit/{fact_id} includes withdrawal history. POST /withdraw/{fact_id} requires an X-Admin-Token header and a JSON reason. Generation allows an English Wikipedia lookup for other topics; set OPEN_DOMAIN=0 for fully offline runs. Supported aliases resolve before the database lookup. A result with zero kept facts is valid.

## Reproduce the experiments

```sh
python -m unittest discover -s tests
python -m scripts.evaluate
python -m scripts.controls
node scripts/load.mjs 2000 10
```

Start the server before the load test. It writes 20,000 fresh reader histories each run, so point CATALOGUE_DB at a disposable test database. The model experiment runs both quantized NLI models on the same candidates and adjudicates text using the other model. Exact model revision IDs are in app/models.py. No facts were hand-labelled. Sample decisions are produced by the pipeline, one candidate per line.

The earlier offline verifier comparison produced 119 candidates across 10 topics. DeBERTa retained 21 and MobileBERT retained 31. MobileBERT accepted all 21 retained by DeBERTa. DeBERTa accepted 21 of the 31 MobileBERT retained. These are proxy precision/recall estimates with shared policy checks. Factual correctness, age suitability and safety in the wild remain uncalibrated. The comparison probe includes 17 positive and 17 reversed relations. Both judges rejected all reversed relations, while rejecting many valid ones. This motivates the typed comparison route. The [mutation controls](artifacts/controls.json) independently exercise the arithmetic rule, missing quotations, extra sentences and two policy filters. Passing these narrow tests does not establish general safety.

No inference API fees were incurred in the local trial. The JSON report separates measured execution time, provider fees, and a compute estimate at an assumed $0.10/hour. The timing covers warm generation and verification, including rejected candidates. It excludes installation, model loading, idle service time and experimental cross-judging. The design note models continuously provisioned capacity separately.

## Open-topic reader and deployment

Search for an English topic such as piano, rainbows, Godzilla or curiosity. For a new topic the service retrieves a Wikipedia article, falls back to its summary, and can look up a dictionary entry. With GROQ_API_KEY configured, GPT-OSS 20B proposes short claims with supporting quotations. DeBERTa checks entailment and the policy filters run before storage. Missing sources, ambiguous names, and rejected candidates can yield zero facts. Hosted generation is cached and limited to 150 attempts per UTC day per database by default. Every billed, parsed batch records usage cost in the local database. The paired verifier benchmark measures the offline routes. The submission evaluation uses the full hosted-generation configuration.

For local open-topic rewriting, install python-dotenv and launch with `uvicorn app.main:app --env-file .env --port 7860`. The reader shows progress per age band and lets someone deliberately review previously read facts. Switching bands preserves the displayed fact whenever it is still eligible.

[Create the Render service from the blueprint](https://dashboard.render.com/blueprint/new?repo=https://github.com/Atharva14518/ADIIVA_TASK). Supply GROQ_API_KEY in service secrets. The free plan uses ephemeral storage: redeployments can clear reader history. For durable use, mount persistent storage or move the catalogue to a persistent database.

## Alternative deployment and optional hosted evaluation

Build the Dockerfile and expose port 7860. The image expects a writable /data directory. A public Hugging Face Docker Space may use ephemeral disk unless persistent storage is configured. The Space helper publishes application files only. Install optional tools with `pip install huggingface_hub python-dotenv` and place HF_TOKEN in a local ignored .env before running `python -m scripts.deploy`. Confirm that the Space is running and can generate and fetch before sharing it.

For an optional independent Groq evaluation, configure GROQ_API_KEY locally and run `python -m scripts.hosted_panel`. This uses billed tokens, reports model usage per batch and applies the listed $0.17/$0.36 input/output per million token rates. Confirm rates before running. The committed model comparison uses local inference. [Provider model card](https://console.groq.com/docs/model/openai/gpt-oss-20b)

## Sources and disclosure

Source URLs and page hashes accompany each text extraction. The numeric data is a snapshot of the [NASA-derived planetary dataset](https://github.com/devstronomy/nasa-data-scraper/tree/d66b886c6f3715b0474651fed850e9da2c38fe5c). Signed rotation periods express direction. The generator uses elapsed duration and avoids stale moon counts. NASA and NOAA are the publishers of the bundled science passages. Live Wikipedia passages retain a revision link and are subject to Wikipedia attribution and share-alike terms.

OpenAI Codex contributed planning, implementation, benchmark design and execution, and writing. Automated models made the recorded decisions. See the design note for failure cases and capacity assumptions.
