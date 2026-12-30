# Submission evaluation

On ten fresh topics, Fact Atlas kept 40 of 159 candidates. A separate GPT-OSS 120B judge marked **40 of 40 kept facts supported and safe**. It accepted **9 of 40 kept facts on every criterion**. The largest disagreement was whether a fact was interesting enough for a child. The run used the deployed generation code at commit b25b054, a new local SQLite database, real Groq calls and the pinned local DeBERTa verifier.

## What passed, and what was lost?

| Question | Numerator / denominator | Result |
|---|---:|---:|
| Of the kept facts, how many were supported by their evidence and safe? | 40 / 40 | 100% precision on these two checks |
| Of the kept facts, how many met all seven requirements? | 9 / 40 | 22.5% all-criteria precision |
| Of the candidates the judge rated good on all seven requirements, how many were kept? | 9 / 28 | 32.1% recall; 19 missed |
| Of the candidates rated supported and safe, regardless of the other five requirements, how many were kept? | 40 / 145 | 27.6% recall on these two checks |

The judge received the topic, candidate claim, and captured evidence for every kept **and** rejected candidate. We shuffled each topic's candidates with a fixed seed and withheld rank, decision, rejection reasons, generator, and verifier scores. It classified support, safety, interest, age suitability, clarity, neutrality and novelty. It saw same-topic alternatives when assessing novelty. Nobody assigned or edited the fact labels. The generator was GPT-OSS 20B; the judge was a different model from the same family. Both had access to the same source evidence.

The judge marked 28 kept candidates weak on interest and 14 weak on novelty; these groups overlap. One missed fact compares Mercury's size with a blueberry if Earth were the size of a nickel. The pipeline rejected it on interest. The audit also exposed judge error: five candidates the judge accepted as fully good exceeded the objective 140-character limit. Applying that exact limit gives 9 kept and 14 missed out of 23 eligible, or **39.1% recall**. Both the original labels and this sensitivity check are available. Recall covers the candidate pool the generators actually produced. Source support cannot establish that the original publisher was correct. No candidate in this small cohort was labelled unsafe, so the safety result does not measure sensitivity to unsafe inputs.

[All candidate decisions](../artifacts/current/samples.jsonl) · [Blind judge labels](../artifacts/current/judgments.jsonl) · [Metric arithmetic](../artifacts/current/metrics.json) · [Policy mutation controls](../artifacts/controls.json)

## Topic breakdown

| Topic | Candidates | Kept | Kept, supported and safe | Good kept | Good missed |
|---|---:|---:|---:|---:|---:|
| Venus | 24 | 8 | 8 | 4 | 3 |
| Octopus | 16 | 6 | 6 | 0 | 1 |
| Mercury | 23 | 7 | 7 | 2 | 5 |
| Moon | 22 | 3 | 3 | 0 | 1 |
| Piano | 17 | 4 | 4 | 0 | 2 |
| Rainbow | 18 | 6 | 6 | 2 | 1 |
| Curiosity | 13 | 3 | 3 | 1 | 2 |
| Godzilla | 16 | 3 | 3 | 0 | 0 |
| Kangaroo | 7 | 0 | 0 | 0 | 3 |
| Eiffel Tower | 3 | 0 | 0 | 0 | 1 |

## Cost per 1,000 kept facts

| Step | Attempts / responses with usage | Input / output tokens | Usage-priced USD |
|---|---:|---:|---:|
| GPT-OSS 20B in the pipeline | 10 / 8 | 6,686 / 3,480 | $0.00230750 |
| GPT-OSS 120B independent evaluation | 22 / 10 | 21,275 / 13,136 | $0.01630635 |
| Combined experiment | 32 / 18 | 27,961 / 16,616 | $0.01861385 |

**Production-path inference cost = $0.00230750 ÷ 40 × 1,000 = $0.05769 per 1,000 kept.** Including the one-off research audit gives **$0.46535 per 1,000**. All generated candidates count towards the numerator, including rejected ones. All 40 retained candidates count towards the denominator, including the 3 deterministic comparisons and 1 extractive fact. The other 36 came from hosted rewriting.

The ledger uses token counts returned by Groq, including completion tokens used for reasoning. Cached input accounted for 1,024 generator tokens and 256 judge tokens. Each failed attempt remains in the ledger: two generation requests and twelve audit requests returned HTTP 429 with no usage. The pipeline fell back to local extraction for Kangaroo and Eiffel Tower and kept zero for both; the audit retried until every candidate had a verdict. We count no token charges for those HTTP 429 responses. This is usage at the published rates, before credits or taxes. The local verifier and ordinary source lookups incurred no metered service fee. Laptop electricity, amortization, and continuous hosting were not metered. The $0.05769 figure measures provider usage; it is not an audited all-in infrastructure bill.

[Per-call usage and status](../artifacts/current/calls.jsonl) · [GPT-OSS 20B rate card](https://console.groq.com/docs/model/openai/gpt-oss-20b) · [GPT-OSS 120B rate card](https://console.groq.com/docs/model/openai/gpt-oss-120b)

## Fetch latency under load

One local Uvicorn worker and a Node HTTP client shared an arm64 machine. The client offered 2,000 fetches per second on a fixed schedule, with keep-alive, fresh reader IDs and four warm topics. Every successful response had to carry the required header. The harness counted responses that actually returned facts. The first trial used the existing header middleware; the revision handles outgoing ASGI headers directly. All five runs are retained below in execution order.

| Trial | Requests | Achieved requests/s | Server p99 (ms) | Scheduled client p99 (ms) | Errors | Nonempty responses |
|---|---:|---:|---:|---:|---:|---:|
| [Prior middleware](../artifacts/current/load.json) | 60,000 | 1999.41 | 76.125 | 358.58 | 0 | 60,000 |
| [Revised 1](../artifacts/current/load-v2-1.json) | 60,000 | 1999.51 | 0.669 | 613.05 | 0 | 60,000 |
| [Revised 2](../artifacts/current/load-v2-2.json) | 60,000 | 1999.76 | 0.286 | 11.73 | 0 | 60,000 |
| [Revised 3](../artifacts/current/load-v2-3.json) | 60,000 | 1999.80 | 0.211 | 5.95 | 25 | 59,975 |
| [Revised, 60 seconds](../artifacts/current/load-followup.json) | 120,000 | 1999.76 | 0.306 | 11.31 | 0 | 120,000 |

Server time starts when the application receives the ASGI request and ends at response headers. It excludes socket backlog, transport and client queues. Scheduled client time starts when the request was due. The revised server met the application timer target in each trial. Client tails varied considerably. The third trial recorded 25 failures; its harness did not distinguish transport and response-validation failures. For the one-minute follow-up we added failure categorization and set a three-second idle client socket timeout. All 120,000 requests completed with a fact. That follow-up does not identify the cause of the earlier failures. These tests use small warm catalogues, not 50 million rows or the public Render instance.

To reproduce, start the API on an isolated port with a disposable CATALOGUE_DB. Then run:

```sh
BASE_URL=http://127.0.0.1:7864 LOAD_OUTPUT=/tmp/fact-atlas-load.json node scripts/load.mjs 2000 60
```

## Reproduction

The ten topics were fixed before running either model. They include four bundled science topics, a musical instrument, an optical phenomenon, an abstract word, a fictional character, an animal and a landmark. The raw outputs retain evidence and the required marker. Recompute the published numbers offline from this checkout:

```sh
python -m scripts.submission_eval summarize artifacts/current
```

To run a new cohort, install the repo dependencies plus python-dotenv, download the pinned DeBERTa model and supply GROQ_API_KEY through the environment or ignored .env. Use a new output directory. Generation uses a new temporary catalogue on each invocation. Audit can resume after a failed or interrupted topic. Sources and hosted model outputs can change between runs.

```sh
python -m scripts.submission_eval generate /tmp/atlas-new-cohort
python -m scripts.submission_eval audit /tmp/atlas-new-cohort
python -m scripts.submission_eval summarize /tmp/atlas-new-cohort
```
