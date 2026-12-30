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
