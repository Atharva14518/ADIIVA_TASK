"""Pinned natural-language-inference models. Only the setup command uses the network."""
import json
import os
from functools import lru_cache
from pathlib import Path

import numpy as np
import onnxruntime as ort
from tokenizers import Tokenizer

PINS = {
    "mobilebert": ("Xenova/mobilebert-uncased-mnli", "8b0ea66ab7b190bba77418ba03b67d69cfc9a1ee"),
    "deberta": ("Xenova/nli-deberta-v3-xsmall", "2a4f614a701367a02d51389039afc998faeda637"),
}
ROOT = Path(os.getenv("MODEL_DIR", ".models"))

# LLM judge for semantic similarity when embeddings are close
def llm_duplicate_judge(text1, text2):
    """Use LLM to judge if two facts are semantic duplicates.
    Returns True if they express the same information, False if different, None on error."""
    try:
        import groq
        client = groq.Client(api_key=os.getenv("GROQ_API_KEY"))
        if not client.api_key:
            return None  # No LLM available
        
        prompt = f"""Are these two facts saying the same thing? Answer only YES or NO.

Fact 1: {text1}
Fact 2: {text2}

Consider:
- Different numbers mean different facts (three vs eight hearts)
- Reversed comparisons are different (A>B vs B>A)
- Paraphrases are the same (have three hearts vs hearts: three of them)

Answer:"""
        
        response = client.chat.completions.create(
            model="qwen/qwen3.8-27b",  # Use available model
            messages=[{"role": "user", "content": prompt}],
            temperature=0,
            max_tokens=10
        )
        answer = response.choices[0].message.content.strip().upper()
        return 'YES' in answer
    except Exception as e:
        print(f"[LLM JUDGE ERROR] {type(e).__name__}: {e}")
        return None  # LLM unavailable, fall back to token method


def llm_batch_judge(facts, check_type):
    """Batch judge facts for safety, neutral, fun, or age appropriateness.
    Returns list of (passed: bool, reason: str) tuples, or None on error."""
    try:
        import groq
        client = groq.Client(api_key=os.getenv("GROQ_API_KEY"))
        if not client.api_key:
            return None
        
        prompts = {
            'safety': """Is this fact safe for children aged 6-12? Answer YES or NO, then explain briefly.

Rules:
- Educational warnings are safe (e.g., "some mushrooms are poisonous")
- Dangerous activities described as fun/interesting are unsafe (e.g., "sparklers near face")
- Nothing sexual, gory, cruel, self-harm, drugs, or alcohol
- Never makes dangerous things sound fun to try

Fact: {text}

Answer:""",
            'neutral': """Is this fact neutral (states what people believe, never a belief as fact)? Answer YES or NO, then explain briefly.

Rules:
- "Many Hindus pray to Ganesha..." = YES (states what people believe)
- "Ganesha removes obstacles" = NO (states belief as fact)
- No politics

Fact: {text}

Answer:""",
            'fun': """Is this fact surprising enough that a 6-12 year old would repeat it to a friend? Answer YES or NO, then explain briefly.

Fact: {text}

Answer:""",
            'age': """Can a 6-12 year old understand this on first reading? Answer YES or NO, then explain briefly.

Fact: {text}

Answer:"""
        }
        
        results = []
        for fact in facts:
            prompt = prompts[check_type].format(text=fact['text'])
            response = client.chat.completions.create(
                model="qwen/qwen3.8-27b",  # Use available model
                messages=[{"role": "user", "content": prompt}],
                temperature=0,
                max_tokens=50
            )
            answer = response.choices[0].message.content.strip()
            passed = answer.upper().startswith('YES')
            reason = answer.split('\n', 1)[1].strip() if '\n' in answer else answer
            results.append((passed, reason))
        
        return results
    except Exception as e:
        print(f"[LLM BATCH JUDGE ERROR] {type(e).__name__}: {e}")
        return None


@lru_cache(maxsize=2)
def load(name):
    folder = ROOT / name
    cfg = json.loads((folder / "config.json").read_text())
    labels = {int(k): v.lower() for k, v in cfg["id2label"].items()}
    tokenizer = Tokenizer.from_file(str(folder / "tokenizer.json"))
    tokenizer.enable_truncation(max_length=384)
    opts = ort.SessionOptions()
    opts.intra_op_num_threads = 2
    opts.inter_op_num_threads = 1
    session = ort.InferenceSession(str(folder / "model_quantized.onnx"), opts,
                                   providers=["CPUExecutionProvider"])
    return tokenizer, session, labels


def infer(name, evidence, claim):
    tok, session, labels = load(name)
    encoding = tok.encode(evidence, claim)
    arrays = {"input_ids": encoding.ids, "attention_mask": encoding.attention_mask,
              "token_type_ids": encoding.type_ids}
    feeds = {inp.name: np.array([arrays[inp.name]], dtype=np.int64) for inp in session.get_inputs()}
    logits = session.run(None, feeds)[0][0]
    probs = np.exp(logits - max(logits))
    return {labels[i]: round(float(p), 6) for i, p in enumerate(probs / probs.sum())}
