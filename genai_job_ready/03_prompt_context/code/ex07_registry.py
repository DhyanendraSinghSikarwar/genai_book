"""Versioned prompts: files with a content hash, then the MLflow prompt registry."""
import hashlib
import json
import os
import tempfile
from pathlib import Path

from jinja2 import Environment, StrictUndefined, meta

HERE = Path(__file__).parent / "prompts"
env = Environment(undefined=StrictUndefined, autoescape=False)


def load(name, version, root=HERE):
    text = (root / name / f"{version}.txt").read_text(encoding="utf-8")
    return {"name": name, "version": version, "text": text,
            "sha": hashlib.sha256(text.encode()).hexdigest()[:12],
            "variables": sorted(meta.find_undeclared_variables(env.parse(text)))}


def render(prompt, **values):
    if sorted(values) != prompt["variables"]:
        raise ValueError(f"{prompt['name']} needs {prompt['variables']}, got {sorted(values)}")
    return env.from_string(prompt["text"]).render(**values)


def check_lock(root=HERE):
    """A released version must never change. lock.json holds the hash of each released file."""
    lock = json.loads((root / "lock.json").read_text())
    return [key for key, sha in lock.items() if load(*key.split("/"), root=root)["sha"] != sha]


def mlflow_demo():
    os.environ.setdefault("MLFLOW_DISABLE_TELEMETRY", "true")
    import mlflow
    mlflow.set_tracking_uri(f"sqlite:///{tempfile.mkdtemp()}/mlflow.db")
    for version, text in [("v1", "Classify: {{message}}"), ("v2", "Classify the message. Label only.\n{{message}}")]:
        mlflow.genai.register_prompt(name="intent_router", template=text, commit_message=version)
    mlflow.genai.set_prompt_alias("intent_router", alias="production", version=1)
    live = mlflow.genai.load_prompt("prompts:/intent_router@production")
    print("mlflow production:", live.version, repr(live.format(message="cancel it")))
    mlflow.genai.set_prompt_alias("intent_router", alias="production", version=2)  # release
    print("after release:", mlflow.genai.load_prompt("prompts:/intent_router@production").version)


if __name__ == "__main__":
    prompt = load("router", "v1")
    print(prompt["sha"], prompt["variables"])
    print(render(prompt, company="Acme", intents="track_order, get_refund"))
    print("changed released files:", check_lock())
    mlflow_demo()
