"""Fetch only the pinned JTH artifact for noncommercial research."""
import hashlib
import json
from pathlib import Path
import requests

if __name__=="__main__":
    root=Path("out/jth")
    root.mkdir(exist_ok=True,parents=True)
    api="https://zenodo.org/api/records/21390581"
    meta=requests.get(api,timeout=60)
    meta.raise_for_status()
    record=meta.json()
    if record["metadata"]["license"]["id"]!="cc-by-nc-4.0":
        raise ValueError("Review changed license before downloading")
    for f in record["files"]:
        if f["key"] not in {"history.csv","jobs.csv","candidates.csv","dataset_card.md"}:
            continue
        path=root/f["key"]
        if path.exists():
            body=path.read_bytes()
        else:
            response=requests.get(f["links"]["self"],timeout=150)
            response.raise_for_status()
            body=response.content
        if 'md5:'+hashlib.md5(body).hexdigest()!=f["checksum"]:
            raise ValueError("Checksum mismatch")
        if not path.exists():
            path.write_bytes(body)
    (root/"meta.json").write_text(json.dumps(record))
