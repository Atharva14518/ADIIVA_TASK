# Fact Atlas

**[Watch the demo on Loom](https://www.loom.com/share/5234edc9975b4cbf86acba70b10df170)**

![Fact Atlas architecture: how generation, verification and repeat-free fetching work](research/fact_atlas_architecture.png)

Short, source-backed facts for readers aged 6–12. Pick a topic, read a fact, and open its evidence. The catalogue remembers what each reader has seen.

**[Try the reader](https://fact-atlas-preview.onrender.com/) · [Explore the API](https://fact-atlas-preview.onrender.com/docs)**

## Submission

- [Design note](research/design.pdf) ([source](research/design_source.py)) — generation, verification, storage and trade-offs.
- [Ten-topic sample](artifacts/submission/samples.jsonl) — one candidate per line, with evidence and rejection reasons.
- [Preview evaluation](research/preview.md) — quality, cost, speed and known limits.
- [Model benchmarks](research/preview.md#model-choice) — generators, editors and verifiers.

## Run locally

```sh
docker build -t fact-atlas .
docker run --rm -p 7860:7860 -v atlas-data:/data -e GROQ_API_KEY fact-atlas
```

Open http://localhost:7860. Export a Groq API key before starting the container to enable hosted generation and editorial review. Generation requires the judge key. Saved catalogue reads work without model access.

**Fixes verification.** See [the fixes report](research/fixes.md) for tests, Redis recovery and provisioning status.

**AI disclosure.** OpenAI Codex assisted with planning, code, evaluation and documentation. Automated models judged the samples.
