"""Conservative local release gates; these never replace the hosted safety judge."""
import re
from functools import lru_cache
from .models import embedding, infer

# Strict avoids potentially distressing or imitable themes even when a factual,
# educational statement passed the baseline child-safety judge.
SENSITIVE = re.compile(
    r"\b(?:predators?|prey|hunt\w*|kill\w*|death|dead|died|blood|venom\w*|poison\w*|"
    r"weapons?|wars?|volcano\w*|erupt\w*|lava|molten|melt\w*|hurricanes?|tornado\w*|"
    r"earthquakes?|religio\w*|gods?)\b", re.I)


def safety_tier(text, safe):
    if safe is not True:
        return None
    return "standard" if SENSITIVE.search(text) else "strict"


@lru_cache(maxsize=2048)
def vector(text):
    return embedding(text)


def duplicate_of(item, prior):
    """Find equivalence or substantial containment, including withdrawn records.

    Similarity alone is insufficient: unrelated claims about the same subject can
    be close in embedding space. A local NLI model must also find entailment.
    Changed quantities and reversed relations are not treated as duplicates.
    """
    text = item["text"]
    for other in prior:
        if item["id"] == other["id"]:
            continue  # Stable IDs on reruns are updates to the same record.
        if text.casefold() == other["text"].casefold():
            return {"id": other["id"], "similarity": 1., "entailment": 1.}
        similarity = float(vector(text) @ vector(other["text"]))
        if similarity < .72:
            continue
        forward = infer("deberta", other["text"], text)
        reverse = infer("deberta", text, other["text"])
        entailment = max(forward["entailment"], reverse["entailment"])
        if entailment >= .90 and max(forward["contradiction"], reverse["contradiction"]) < .15:
            return {"id": other["id"], "similarity": round(similarity, 6),
                    "entailment": entailment}
    return None
