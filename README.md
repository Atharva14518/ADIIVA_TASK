# Fact Atlas

**[Watch the demo on Loom](https://www.loom.com/share/5234edc9975b4cbf86acba70b10df170)**

Short facts for ages 6–12, with source evidence, rejection reasons and durable reader history.

[Live preview](https://fact-atlas-preview.onrender.com/) · [API docs](https://fact-atlas-preview.onrender.com/docs)

The preview runs the previous release. The quality update below is tested locally; deploy it in a **fresh database schema** to preserve existing reader histories.

## Architecture

![Fact Atlas architecture: generation, verification, PostgreSQL storage and repeat-free fetching](research/fact_atlas_architecture.png)

## Run

Set `GROQ_API_KEY` in your shell, then:

```sh
docker compose -p fact-atlas-quality up --build
```

Open http://localhost:7860. PostgreSQL starts and imports the measured catalogue. New topics use source retrieval, atomic fact generation, free prechecks and batch verification. Failed judges hold facts for retry. Reruns preserve history and withdrawals; startup refuses to mix different policies.

## Results

- **21 kept / 54 candidates / 10 topics**; independent model judged **21/21 supported and safe**, **17/21 passing all seven checks**. Four interest misses remain; recall **65.4%** within this candidate pool.
- Nominal production model cost: **$0.315/1,000 kept**, including rejects and verification. Electricity/hardware unmetered.
- Local PostgreSQL: **10.80 ms server p99 at 2,000 offered fetches/sec**; 120,000 nonempty responses, zero errors or repeated IDs. [Workload and raw evidence](research/load-test.md).

[Four-page design](research/design.pdf) · [Ten-topic JSONL](artifacts/free-tier/samples.jsonl) · [Evaluation + benchmark](research/free-tier.md) · [Demo commands](research/demo-commands.md)

## Limits and tools

Five topics produced no facts. Interest, recall, a current three-judge comparison, full-scale capacity and public-host load remain gaps. Free Groq quota blocks 100,000 kept/day. The hosted database expires **January 29, 2027**. No paid services were added.

Python, FastAPI, PostgreSQL, HTTPX and ONNX Runtime; Groq GPT-OSS 20B generates and verifies. MiniLM + DeBERTa detect overlap; DeBERTa also vetoes contradictions. GPT-OSS 120B evaluates offline; Qwen 3.8 27B is a benchmark model. Standard and strict both require a safety pass; strict also excludes sensitive themes. Homepage suggestions use eligible stored facts.

Reproduce: `python -m scripts.free_replay`, then `python -m scripts.free_report`. Rebuild the PDF with `python -m scripts.free_documents` (ReportLab required). [PDF source](research/design_source.py) and [embedded OFL fonts](research/fonts) are included.

OpenAI Codex assisted with planning, implementation, tests, evaluation and documentation. No facts were hand-labelled. The demo was recorded by the author.
