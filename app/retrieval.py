"""Reference lookup for topics outside the bundled catalogue."""
import hashlib
import re
from urllib.parse import quote
import httpx

HEADERS={"User-Agent":"FactAtlas/1.0 (https://github.com/Atharva14518/ADIIVA_TASK)"}


def source(url,text,canonical_id=None):
    return {"canonical_id":canonical_id or url,"url":url,"sha256":hashlib.sha256(text.encode()).hexdigest(),"paragraphs":text.splitlines()}


def select_sections(text, max_chars=15000):
    """Select relevant sections from Wikipedia text, prioritizing early content.
    
    Strategy:
    - Always include intro (before first section header)
    - Include complete sections until max_chars reached
    - Skip disambiguation, references, external links, see also
    """
    lines = text.split('\n')
    selected = []
    char_count = 0
    in_intro = True
    skip_sections = {'see also', 'references', 'external links', 'notes', 'further reading'}
    current_section = 'intro'
    
    for line in lines:
        # Check if this is a section header (Wikipedia uses == Header ==)
        if line.startswith('=='):
            in_intro = False
            # Extract section name
            section = line.strip('= \t').lower()
            if any(skip in section for skip in skip_sections):
                current_section = None  # Skip this section
                continue
            current_section = section
        
        # Skip lines if we're in a skipped section
        if current_section is None:
            continue
        
        line_len = len(line) + 1  # +1 for newline
        if char_count + line_len > max_chars and not in_intro:
            break
        
        selected.append(line)
        char_count += line_len
    
    return '\n'.join(selected)


def retrieve(title):
    titles=[title[:1].upper()+title[1:].lower(),title]
    with httpx.Client(headers=HEADERS,timeout=5,follow_redirects=True) as client:
        for name in dict.fromkeys(titles):
            try:
                # Fetch full text WITHOUT exchars (Wikipedia caps at 1200)
                r=client.get("https://en.wikipedia.org/w/api.php",params=dict(action="query",format="json",
                    formatversion=2,prop="extracts|pageprops|revisions",redirects=1,explaintext=1,
                    rvprop="ids",titles=name))
                r.raise_for_status()
                page=r.json()["query"]["pages"][0]
                if "disambiguation" in page.get("pageprops",{}):
                    return title,None,"ambiguous: add a description to the topic"
                if page.get("extract") and page.get("revisions"):
                    url="https://en.wikipedia.org/w/index.php?oldid="+str(page["revisions"][0]["revid"])
                    # Get full extract and select sections
                    full_extract = page["extract"]
                    selected_text = select_sections(full_extract, max_chars=15000)
                    # Print character counts for verification
                    print(f"[RETRIEVAL] {page['title']}: {len(full_extract)} chars total, {len(selected_text)} chars selected")
                    return page["title"],source(url,selected_text,page.get("pageprops",{}).get("wikibase_item","wikipedia:en:"+str(page["pageid"]))),"Wikipedia"
            except (httpx.HTTPError,ValueError,KeyError,IndexError):
                pass
        try:
            r=client.get("https://en.wikipedia.org/api/rest_v1/page/summary/"+quote(titles[0],safe=""))
            r.raise_for_status()
            page=r.json()
            if page.get("type")=="standard" and page.get("extract"):
                return page["title"],source(page["content_urls"]["desktop"]["page"],page["extract"],page.get("wikibase_item","wikipedia:en:"+str(page.get("pageid")))),"Wikipedia"
        except (httpx.HTTPError,ValueError,KeyError):
            pass
        try:
            r=client.get("https://api.dictionaryapi.dev/api/v2/entries/en/"+quote(title.lower(),safe=""))
            r.raise_for_status()
            entry=r.json()[0]
            text="\n".join(f"{title} ({meaning['partOfSpeech']}): {d['definition']}"
                           for meaning in entry["meanings"] for d in meaning["definitions"][:2])
            if text:
                return title,source(str(r.url),text[:4500]),"dictionary"
        except (httpx.HTTPError,ValueError,KeyError,IndexError):
            pass
    return title,None,"no reliable source found"


def canonical_topic(raw):
    """Resolve provider IDs and redirects during generation, never during fetch."""
    from . import store
    cached=store.lookup_topic(raw)
    if cached:
        return cached
    with httpx.Client(headers=HEADERS,timeout=5,follow_redirects=True) as client:
        try:
            response=client.get("https://en.wikipedia.org/w/api.php",params={
                "action":"query","format":"json","formatversion":2,"titles":raw,
                "redirects":1,"prop":"pageprops|redirects","rdlimit":"max"})
            response.raise_for_status()
            query=response.json()["query"]
            page=query["pages"][0]
            if "missing" in page:
                return raw.strip().title()
            props=page.get("pageprops",{})
            if "disambiguation" in props:
                return page["title"]
            canonical_id=props.get("wikibase_item","wikipedia:en:"+str(page["pageid"]))
            aliases=[raw,*[r["title"] for r in page.get("redirects",[])]]
            aliases.extend(r["from"] for r in query.get("redirects",[]))
            if props.get("wikibase_item"):
                entity=client.get("https://www.wikidata.org/w/api.php",params={
                    "action":"wbgetentities","ids":canonical_id,"props":"aliases|labels",
                    "languages":"en","format":"json"})
                if entity.is_success:
                    item=entity.json().get("entities",{}).get(canonical_id,{})
                    aliases.extend(a["value"] for a in item.get("aliases",{}).get("en",[]))
                    if "en" in item.get("labels",{}):
                        aliases.append(item["labels"]["en"]["value"])
            return store.remember_topic(page["title"],canonical_id,aliases)
        except (httpx.HTTPError,ValueError,KeyError,IndexError):
            pass
        try:
            response=client.get("https://en.wikipedia.org/api/rest_v1/page/summary/"+quote(raw,safe=""))
            response.raise_for_status()
            page=response.json()
            if page.get("type")=="standard" and page.get("pageid"):
                canonical_id=page.get("wikibase_item","wikipedia:en:"+str(page["pageid"]))
                return store.remember_topic(page["title"],canonical_id,[raw])
        except (httpx.HTTPError,ValueError,KeyError):
            pass
    return raw.strip().title()
