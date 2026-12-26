"""Scoring script for an Azure ML managed online endpoint: init() once, run() per request."""
import json
import logging
import os

DOCS = []


def init():
    # Azure ML sets AZUREML_MODEL_DIR to the folder that holds the registered model.
    path = os.path.join(os.environ["AZUREML_MODEL_DIR"], "policies.json")
    with open(path) as file:
        DOCS.extend(json.load(file))


def run(raw_data):
    try:
        words = set(json.loads(raw_data)["question"].lower().split())
    except (ValueError, KeyError, TypeError, AttributeError):
        return {"error": "send {\"question\": \"...\"}"}
    # The endpoint cannot know the end user, so it serves only what everyone may read.
    public = [d for d in DOCS if d["current"] and "all" in d["groups"]]
    best = max(public, key=lambda d: len(words & set(d["text"].lower().split())))
    logging.info("answered from %s", best["id"])          # never log the question itself
    return {"doc_id": best["id"], "text": best["text"]}
