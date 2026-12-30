"""Capture paragraph text and provenance from public science pages."""
import hashlib
import json
import re
from concurrent.futures import ThreadPoolExecutor
from html.parser import HTMLParser
from pathlib import Path
from urllib.request import Request, urlopen

PLANETS = json.loads(Path("data/planets.json").read_text())
URLS = {p["name"]: f'https://science.nasa.gov/{p["name"].lower()}/facts/' for p in PLANETS}
URLS.update({"Pluto": "https://science.nasa.gov/dwarf-planets/pluto/facts/",
             "Moon": "https://science.nasa.gov/moon/facts/",
             "Octopus": "https://www.fisheries.noaa.gov/feature-story/celebrate-holidays-our-ink-blot-and-stumpy-paper-snowflakes",
             "Ocean": "https://oceanservice.noaa.gov/facts/oceanwater.html"})


class Paragraphs(HTMLParser):
    def __init__(self):
        super().__init__()
        self.current = None
        self.paragraphs = []

    def handle_starttag(self, tag, attrs):
        if tag == "p":
            self.current = []

    def handle_data(self, data):
        if self.current is not None:
            self.current.append(data)

    def handle_endtag(self, tag):
        if tag == "p" and self.current is not None:
            text = " ".join("".join(self.current).split())
            if 70 < len(text) < 1800:
                self.paragraphs.append(text)
            self.current = None


def snapshot(entry):
    topic, url = entry
    try:
        with urlopen(Request(url, headers={"User-Agent": "FactAtlasResearch/1.0"}), timeout=20) as page:
            body = page.read()
            final_url = page.geturl()
        parser = Paragraphs()
        parser.feed(body.decode(errors="replace"))
        paragraphs = [p for p in parser.paragraphs if topic.lower() in p.lower() and
                      not re.search(r'newsletter|javascript|website|explore more|click here|missions? to|cookie', p, re.I)]
        if paragraphs:
            return topic, dict(url=final_url, sha256=hashlib.sha256(body).hexdigest(),
                               paragraphs=list(dict.fromkeys(paragraphs))[:16])
    except OSError as error:
        print(topic, error)


if __name__ == "__main__":
    with ThreadPoolExecutor(5) as pool:
        data = dict(pair for pair in pool.map(snapshot, URLS.items()) if pair)
    Path("data/passages.json").write_text(json.dumps(data, indent=2, ensure_ascii=False))
    print({k:len(v['paragraphs']) for k,v in data.items()})
