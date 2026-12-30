"""Optional open-domain generation. Fetches never execute this module."""
import hashlib
import json
import re
from urllib.error import HTTPError, URLError
from urllib.parse import urlencode
from urllib.request import Request, urlopen


def retrieve(title):
    query=urlencode(dict(action="query",format="json",formatversion=2,prop="extracts|info|pageprops|revisions",
                         titles=title,redirects=1,exintro=1,explaintext=1,inprop="url",rvprop="ids"))
    req=Request("https://en.wikipedia.org/w/api.php?"+query,
                headers={"User-Agent":"FactAtlas/1.0 (github.com/Atharva14518/ADIIVA_TASK)"})
    try:
        with urlopen(req,timeout=5) as response:
            page=json.load(response)["query"]["pages"][0]
    except (HTTPError,URLError,TimeoutError,ValueError,KeyError,IndexError):
        return title,None,"retrieval unavailable"
    if "missing" in page or "disambiguation" in page.get("pageprops",{}):
        return title,None,"missing or ambiguous source"
    evidence=page.get("extract","")[:8000]
    # Withhold biographies, politics and fiction until specialist policies are validated.
    if re.search(r'\b(born|politician|fictional|election|religion)\b',evidence,re.I):
        return title,None,"specialist review required"
    if not evidence or not page.get("revisions"):
        return title,None,"insufficient evidence"
    return page["title"],dict(url="https://en.wikipedia.org/w/index.php?oldid="+str(page["revisions"][0]["revid"]),
         sha256=hashlib.sha256(evidence.encode()).hexdigest(),paragraphs=evidence.splitlines()),"retrieved"
