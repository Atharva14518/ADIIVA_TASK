# Fact Atlas

Short facts for ages 6–12, with evidence, rejection reasons and reader history.

**[Live reader](https://fact-atlas-preview.onrender.com/) · [API docs](https://fact-atlas-preview.onrender.com/docs)**

## Run

Set GROQ_API_KEY in your shell, then run:

```sh
docker compose up --build
```

Open http://localhost:7860. Compose starts PostgreSQL and seeds the measured catalogue. New topics use two hosted calls: generation and batch verification. Rate-limited facts are held; progress is saved for retry.

## Submission files

- [Four-page design note](research/design.pdf)
- [Ten-topic JSONL](artifacts/free-tier/samples.jsonl)
- [Measured evaluation and three-model benchmark](research/free-tier.md)
- [Exact demo commands](research/demo-commands.md)

Runtime tools are Python, FastAPI, PostgreSQL, HTTPX, ONNX Runtime, DeBERTa and Groq GPT-OSS 20B. GPT-OSS 120B performs offline evaluation. Qwen 3.8 27B is a benchmark comparison.

## Limits

Automated checks can miss errors, ordinary facts and duplicates. Some topics return nothing. Free-provider quotas cause waiting. The measured prototype does not establish production-scale performance. The free hosted database expires January 29, 2027.

OpenAI Codex assisted with planning, implementation, tests, evaluation and documentation.
