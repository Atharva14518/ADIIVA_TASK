"""Publish only tracked application files. Run after a replacement HF_TOKEN is configured."""
import os
import subprocess
from pathlib import Path
from dotenv import load_dotenv
from huggingface_hub import CommitOperationAdd,HfApi

load_dotenv(".env")
token=os.getenv("HF_TOKEN")
if not token:
    raise SystemExit("Add a Hugging Face write token to .env.")
api=HfApi(token=token)
owner=api.whoami()["name"]
space=f"{owner}/adiiva-fact-atlas"
api.create_repo(space,repo_type="space",space_sdk="docker",exist_ok=True,private=False)
paths=subprocess.check_output(["git","ls-files"],text=True).splitlines()
allowed={"Dockerfile","README.md","requirements.txt","scripts/setup_models.py","scripts/__init__.py"}
hf_readme = "---\ntitle: Fact Atlas\nsdk: docker\napp_port: 7860\n---\n\n" + Path("README.md").read_text()
ops=[CommitOperationAdd(path_in_repo=p,path_or_fileobj=hf_readme.encode() if p=="README.md" else p) for p in paths
     if p in allowed or p.startswith(("app/","data/"))]
api.create_commit(repo_id=space,repo_type="space",operations=ops,commit_message="Deploy evidence-backed catalogue")
print("https://huggingface.co/spaces/"+space)
