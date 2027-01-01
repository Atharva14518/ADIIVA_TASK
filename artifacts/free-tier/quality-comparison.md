# Fresh-generation quality experiment

Status: user-approved partial improvement applied to the quality release. This does NOT meet the full all-checks target. Baseline files remain in baseline-v2; the public preview is still on its earlier release.

| Metric | Existing submission | Candidate |
|---|---:|---:|
| Kept facts | 32 | 21 |
| Model-judged supported and safe | 32/32 | 21/21 |
| Model-judged all seven checks | 9/32 (28.1%) | 17/21 (81.0%) |
| Nominal model USD per 1,000 kept | 0.276 | 0.315 |
| Recall within each generated candidate pool | 50.0% | 65.4% |

Candidate recall uses a new, smaller generated candidate pool, so it is not a directly comparable recall experiment. Both systems use the same ten frozen topic sources and the same independent GPT-OSS 120B evaluation rubric. These are model judgments, not human ground truth.

Remaining failed-check counts among kept: {"fun": 4}. A fact can fail more than one check. The strict pre-registered 100%-all-checks merge gate failed. The user approved applying the improvement with the four residual interest failures disclosed. Offline evaluation did not feed production selection.

## What changed

Fresh single-idea, child-friendly drafting; no promotion of raw source sentences as filler; source-backed ordinary negative proposals explicitly rejected; cheap checks before hosted verification; exact quotes retain preceding subject context. The evaluator never feeds production selection. No facts were hand-edited or hand-labelled.

The additional Qwen text-only critic was rejected: it reduced the pilot yield and raised nominal cost to USD 1.23 per 1,000 kept. Its recorded costs remain in usage.json under rejected-experiment purposes; it is not part of recurring production cost. It is absent from this candidate.

## Evidence

output contains all ten topic results, all candidate JSONL, independent audit labels, provider-response content without hidden reasoning, model usage and acceptance gates. Before application the candidate suite passed 62 tests. The final suite also tests seed/history preservation; see tests.txt. Initial experiment usage (including evaluation and rejected critic) was USD 0.01771; the refreshed benchmark adds research spend recorded in summary.json; the test used existing free access. Electricity and hardware amortization remain unmetered.
