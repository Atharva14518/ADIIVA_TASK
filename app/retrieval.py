"""Reference lookup for topics outside the bundled catalogue."""
import hashlib
from urllib.parse import quote
import httpx

HEADERS={"User-Agent":"FactAtlas/1.0 (https://github.com/Atharva14518/ADIIVA_TASK)"}


def source(url,text):
    return {"url":url,"sha256":hashlib.sha256(text.encode()).hexdigest(),"paragraphs":text.splitlines()}


def retrieve(title):
    titles=[title[:1].upper()+title[1:].lower(),title]
    with httpx.Client(headers=HEADERS,timeout=5,follow_redirects=True) as client:
        for name in dict.fromkeys(titles):
            try:
                r=client.get("https://en.wikipedia.org/w/api.php",params=dict(action="query",format="json",
                    formatversion=2,prop="extracts|pageprops|revisions",redirects=1,explaintext=1,
                    exchars=20000,rvprop="ids",titles=name))  # Increased from 6500 to 20000
                r.raise_for_status()
                page=r.json()["query"]["pages"][0]
                if "disambiguation" in page.get("pageprops",{}):
                    return title,None,"ambiguous: add a description to the topic"
                if page.get("extract") and page.get("revisions"):
                    url="https://en.wikipedia.org/w/index.php?oldid="+str(page["revisions"][0]["revid"])
                    # Use up to 20000 chars, selecting by section
                    extract = page["extract"][:20000]
                    return page["title"],source(url,extract),"Wikipedia"
            except (httpx.HTTPError,ValueError,KeyError,IndexError):
                pass
        try:
            r=client.get("https://en.wikipedia.org/api/rest_v1/page/summary/"+quote(titles[0],safe=""))
            r.raise_for_status()
            page=r.json()
            if page.get("type")=="standard" and page.get("extract"):
                return page["title"],source(page["content_urls"]["desktop"]["page"],page["extract"]),"Wikipedia"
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
