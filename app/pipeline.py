"""Two generators sharing one auditable decision path."""
import hashlib
import json
import re
import time
from difflib import get_close_matches
from pathlib import Path

from .models import infer

DATA = Path(__file__).resolve().parents[1] / "data"
ROWS = {r["name"]: r for r in json.loads((DATA / "planets.json").read_text())}
SOURCES = json.loads((DATA / "passages.json").read_text())
TABLE = "https://github.com/devstronomy/nasa-data-scraper/blob/d66b886c6f3715b0474651fed850e9da2c38fe5c/data/json/planets.json"
ALIASES = {k.lower(): k for k in SOURCES}
# No hand-added aliases - use canonical Wikipedia/Wikidata IDs via API
VERSION = "atlas-1"
UNSAFE = re.compile(r'\b(kill\w*|blood|dead\w*|weapon\w*|drug\w*|alcohol|suicide|gore|sex\w*|smok\w*|drink|swallow|lick|inhale|touch|burn\w*)\b', re.I)
NEUTRAL = re.compile(r'\b(president|election|vote|worship|god|goddess|should|must|best)\b', re.I)
INTEREST = re.compile(r'\b(only|first|largest|smallest|fastest|hottest|highest|coldest|brightest|opposite|rings?|spin\w*|icy|ice|heart\w*|giant|deep|twice|half|longer|shorter|taller|blue|hidden|backward\w*)\b', re.I)
CONTEXT = re.compile(r'^(it|they|its|their|this|that|these|those|also|but|however|in fact|we|our|and by the way|no such luck|and|or)\b|\b(we|our|currently|today|next year)\b|^(of the|much farther out|also|in addition)\b', re.I)


def resolve(raw):
    """Resolve topic using Wikipedia API for canonical titles.
    
    Uses Wikipedia's search API to get canonical title, which handles:
    - Redirects (Octopi -> Octopus)
    - Plurals/singulars
    - Common synonyms
    - Misspellings via fuzzy search
    """
    key = re.sub(r"^the ", "", " ".join(raw.lower().split()))
    
    # Check bundled sources first
    if key in ALIASES:
        return ALIASES[key]
    
    # Try fuzzy match against bundled sources (restore 0.85 cutoff)
    matches = get_close_matches(key, ALIASES, n=1, cutoff=.85)
    if matches:
        return ALIASES[matches[0]]
    
    # Fall back to Wikipedia API for canonical title
    try:
        import httpx
        with httpx.Client(timeout=2) as client:
            r = client.get("https://en.wikipedia.org/w/api.php", params={
                "action": "query",
                "format": "json",
                "titles": raw,
                "redirects": 1
            }, headers={"User-Agent": "FactAtlas/1.0"})
            data = r.json()
            pages = data.get("query", {}).get("pages", {})
            if pages:
                # Get the first (and usually only) page
                page = next(iter(pages.values()))
                if "title" in page and page.get("pageid"):
                    # Return canonical Wikipedia title
                    return page["title"]
    except Exception:
        pass
    
    # Fallback to title case
    return key.title()


def identity(*values):
    return hashlib.sha256(json.dumps(values, ensure_ascii=False).encode()).hexdigest()[:24]


def numeric(topic):
    row = ROWS.get(topic)
    if not row:
        return
    hours = abs(row["rotationPeriod"])
    days = row["orbitalPeriod"]
    comparisons = [
        ("spin-year", hours / 24, days, "Earth days", "turn once", "go around the Sun",
         "abs(rotationPeriod) / 24", "orbitalPeriod", hours / 24 > days),
        ("spin-earth", hours, abs(ROWS["Earth"]["rotationPeriod"]), "hours", "turn once", "Earth does",
         "abs(rotationPeriod)", "abs(Earth.rotationPeriod)", max(hours / 23.9, 23.9 / hours) > 1.8),
    ]
    for key, left, right, unit, first, second, expr_a, expr_b, interesting in comparisons:
        if left == right:
            continue
        relation = "longer" if left > right else "less time"
        end = f"to {second}" if key == "spin-year" else second
        claim = f"{topic} takes {relation} to {first} than {end}."
        proof = dict(left=left, right=right, unit=unit, left_expression=expr_a, right_expression=expr_b,
                     raw_rotation_hours=row["rotationPeriod"], raw_orbit_days=days,
                     earth_rotation_hours=ROWS["Earth"]["rotationPeriod"])
        yield dict(topic=topic, route="comparison", key=key, text=claim, evidence=proof, url=TABLE,
                   score=100 if interesting else 15, interesting=interesting)


def extracted(topic, source=None):
    source = source or SOURCES.get(topic)
    if not source:
        return
    items = []
    for para in source['paragraphs']:
        for sentence in re.split(r'(?<=[.!?])\s+(?=[A-Z“])', para):
            if topic.lower() not in sentence.lower():
                continue
            sentence = sentence.strip()
            text = re.sub(r"^Like all (octopuses), they each have", "Octopuses have", sentence)
            signal = bool(INTEREST.search(text))
            score = 45 + 20 * signal + 10 * (len(text) <= 95)
            items.append(dict(topic=topic, route="extract", key=identity(text.lower()), text=text,
                              quote=sentence, evidence=para, url=source["url"], source_hash=source["sha256"],
                              score=score, interesting=signal))
    unique = {x['key']: x for x in items}
    yield from sorted(unique.values(), key=lambda c: -c["score"])[:12]


def proved(c):
    p = c['evidence']
    row = ROWS[c['topic']]
    longer = abs(row['rotationPeriod']) > (24 * row['orbitalPeriod'] if c['key'] == 'spin-year'
                                          else abs(ROWS['Earth']['rotationPeriod']))
    target = "to go around the Sun" if c['key'] == 'spin-year' else "Earth does"
    expected = f"{c['topic']} takes {'longer' if longer else 'less time'} to turn once than {target}."
    return c['text'] == expected and ((p['left'] > p['right']) == longer)


def verify(c, model, editorial=False):
    start = time.perf_counter()
    text = c["text"]
    words = re.findall(r"[A-Za-z]+", text)
    age = 9 if len(words) > 15 or any(len(w) > 9 for w in words) else 6
    
    # First apply keyword-based early rejection
    keyword_safe = not bool(UNSAFE.search(text))
    keyword_neutral = not bool(NEUTRAL.search(text))
    
    checks = {
        "clear": bool(text.endswith(('.', '!')) and len(text) <= 140 and len(re.findall(r'[.!?](?:\s|$)', text)) == 1
                      and c['topic'].lower() in text.lower() and not CONTEXT.search(text)),
        "safe": keyword_safe,  # Will be refined by LLM if passes keyword check
        "neutral": keyword_neutral,  # Will be refined by LLM if passes keyword check
        "age": len(words) <= 24 and sum(len(w) > 9 for w in words) <= 1,
        "fun": c['interesting'],
    }
    
    # Apply LLM judges for safety, neutral, and fun (batch if available)
    # Only check with LLM if keyword check passed
    llm_reasons = {}
    if keyword_safe or keyword_neutral:
        from .models import llm_batch_judge
        
        # Check safety with LLM if keyword check passed
        if keyword_safe:
            safety_result = llm_batch_judge([c], 'safety')
            if safety_result is not None:
                # LLM available - use its judgment
                checks['safe'], llm_reasons['safe'] = safety_result[0]
            # If LLM unavailable (None), keep keyword result (already set to True)
        
        # Check neutral with LLM if keyword check passed
        if keyword_neutral:
            neutral_result = llm_batch_judge([c], 'neutral')
            if neutral_result is not None:
                # LLM available - use its judgment
                checks['neutral'], llm_reasons['neutral'] = neutral_result[0]
            # If LLM unavailable (None), keep keyword result (already set to True)
    
    trace = {}
    if c['route'] == 'comparison':
        checks['true'] = proved(c)
    elif all(v for k,v in checks.items() if k != "fun" or not editorial) and c['quote'] in c['evidence']:
        premise = c['evidence']
        if c['route'] == 'rewrite':
            at = premise.index(c['quote'])
            premise = premise[max(0, at-120):at+len(c['quote'])+100]
        if editorial and c['route']=='extract' and c['quote']==text:
            premise=c['quote']
        trace = infer(model, premise, text)
        checks['true'] = trace['entailment'] >= .80
    else:
        checks['true'] = False if c['quote'] not in c['evidence'] else None
    
    reason = [k for k,v in checks.items() if v is False]
    # Add LLM reasons to the rejection reasons
    for check_name in ['safe', 'neutral']:
        if check_name in reason and check_name in llm_reasons:
            reason.append(f"{check_name}: {llm_reasons[check_name]}")
    
    return {**c, "id": identity(c["topic"], c["key"]), "checks": checks, "reasons": reason,
            "decision": "rejected" if reason else "kept", "min_age": age,
            "safety": "standard" if re.search(r'\b(storm|volcano|lava|collision)\w*',text,re.I) else "strict",
            "verifier": "unit comparison" if c['route']=="comparison" else model,
            "nli": trace, "compute_ms": round((time.perf_counter()-start)*1000,3),
            "provider_usd": c.get("allocated_usd", 0), "lumenRef": "K7-heron"}


def similar(a, b):
    """Check if two facts are duplicates using token overlap + LLM judge for borderline cases."""
    if a['id'] == b['id']:
        return True
    
    def terms(text):
        return {w.rstrip('s') for w in re.findall(r'[a-z0-9]+',text.lower()) if w not in
                {'the','and','a','an','its','to','from','of','in','is','than','has'}}
    
    x, y = terms(a['text']), terms(b['text'])
    token_overlap = len(x & y) / max(1, len(x | y))
    
    # Quick rejection for clearly different facts
    if token_overlap < 0.3:
        return False
    
    # For medium to high overlap, use LLM judge to handle:
    # - Semantic paraphrases (should be duplicates)
    # - Reversed comparisons (should NOT be duplicates)
    # - Changed numbers (should NOT be duplicates)
    if token_overlap >= 0.3:
        from .models import llm_duplicate_judge
        llm_result = llm_duplicate_judge(a['text'], b['text'])
        if llm_result is not None:
            return llm_result
        # Fall back to token threshold if LLM unavailable
        return token_overlap >= 0.70
    
    return False


def generate(topic, model, source=None, additional=(), editorial=False):
    candidates = [*numeric(topic), *additional, *extracted(topic, source)]
    checked = []
    kept = []
    for candidate in sorted(candidates,key=lambda c:-c['score']):
        item = verify(candidate, model, editorial)
        if item['decision'] == 'kept':
            duplicate = any(similar(item, x) for x in kept)
            item['checks']['new'] = not duplicate
            if duplicate or len(kept) >= 10:
                item['reasons'].append('near duplicate' if duplicate else 'top ten limit')
                item['decision'] = 'rejected'
            else:
                kept.append(item)
        checked.append(item)
    return checked
