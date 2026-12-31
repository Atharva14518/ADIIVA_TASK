"""Download immutable snapshots; interrupted downloads never become active weights."""
import argparse
import hashlib
import os
from pathlib import Path
from tempfile import NamedTemporaryFile
from urllib.request import urlopen
from app.models import PINS, ROOT, EMBED_PIN
PINS = {**PINS, "minilm": EMBED_PIN}


def download(name):
    repo, commit = PINS[name]
    folder = ROOT / name
    folder.mkdir(parents=True, exist_ok=True)
    for remote in ("config.json", "tokenizer.json", "onnx/model_quantized.onnx"):
        dest = folder / Path(remote).name
        if dest.exists():
            continue
        url = f"https://huggingface.co/{repo}/resolve/{commit}/{remote}?download=true"
        with urlopen(url, timeout=120) as source, NamedTemporaryFile(dir=folder, delete=False) as tmp:
            digest = hashlib.sha256()
            while chunk := source.read(1024 * 1024):
                tmp.write(chunk)
                digest.update(chunk)
        os.replace(tmp.name, dest)
        print(name, remote, digest.hexdigest(), flush=True)


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("names", nargs="*", default=list(PINS), choices=list(PINS))
    args = parser.parse_args()
    for name in args.names:
        download(name)
