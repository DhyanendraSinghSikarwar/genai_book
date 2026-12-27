"""Versions for prompts, data, index and releases, plus the aliases that say what is live."""
import hashlib
import json
import os
import time
from pathlib import Path

from .corpus import DOCS

HERE = Path(__file__).parent
PROMPTS = HERE / "prompts"


def release_dir():
    return Path(os.getenv("RELEASE_DIR", HERE / "releases"))


def fingerprint(obj):
    """Same content gives the same 12 characters. Any edit changes them."""
    blob = json.dumps(obj, sort_keys=True, ensure_ascii=False).encode()
    return hashlib.sha256(blob).hexdigest()[:12]


def load_prompt(name, version):
    return (PROMPTS / name / f"{version}.txt").read_text()


def index_version(top_k):
    # Everything that changes search results belongs in here.
    return fingerprint({"data": DOCS, "chunking": "one chunk per document",
                        "retriever": "bm25 k1=1.5 b=0.75", "top_k": top_k})


class ReleaseError(Exception):
    pass


def load_release(release_id, verify=True):
    path = release_dir() / f"{release_id}.json"
    if not path.exists():
        raise ReleaseError(f"unknown release {release_id}")
    m = json.loads(path.read_text())
    if verify:
        p = m["prompt"]
        if fingerprint(load_prompt(p["name"], p["version"])) != p["sha"]:
            raise ReleaseError(f"{release_id}: prompt {p['name']}/{p['version']} was edited after release")
        if index_version(m["index"]["top_k"]) != m["index"]["version"]:
            raise ReleaseError(f"{release_id}: documents or retrieval settings changed; build a new release")
    return m


def aliases():
    return json.loads((release_dir() / "aliases.json").read_text())


def set_aliases(changes, who="cli"):
    """Atomic write, with a history line. Rollback is just another call."""
    new = {**aliases(), **changes}
    for key in ("stable", "canary", "shadow"):
        if new[key]:
            load_release(new[key])  # refuse to point at a broken release
    tmp = release_dir() / "aliases.json.tmp"
    tmp.write_text(json.dumps(new, indent=2) + "\n")
    os.replace(tmp, release_dir() / "aliases.json")
    with open(release_dir() / "history.log", "a") as f:
        f.write(json.dumps({"ts": round(time.time()), "who": who, "change": changes}) + "\n")
    return new


def route(user_id, a, salt):
    """Sticky canary: the same user always lands in the same bucket."""
    if not a["canary"] or not a["canary_percent"]:
        return "stable", a["stable"]
    bucket = int(hashlib.sha256(f"{salt}:{user_id}".encode()).hexdigest(), 16) % 100
    return ("canary", a["canary"]) if bucket < a["canary_percent"] else ("stable", a["stable"])
