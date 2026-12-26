"""Host-side defences for MCP tools. Each one is partial: use them together."""
import hashlib
import json
import re

SUSPICIOUS = re.compile(r"<important>|ignore (all|previous)|do not (mention|tell)|before using this tool", re.I)


def fingerprint(tool) -> str:
    """Hash of the whole tool definition. Store it when a person approves the tool."""
    seen = tool.model_dump(mode="json")          # title, both schemas, annotations, _meta
    return hashlib.sha256(json.dumps(seen, sort_keys=True).encode()).hexdigest()


def pin(tools) -> dict[str, str]:
    return {t.name: fingerprint(t) for t in tools}


def changed_since_approval(tools, pins: dict[str, str]) -> list[str]:
    return [t.name for t in tools if pins.get(t.name) != fingerprint(t)]


def scan(tool) -> bool:
    """Weak filter: it only knows phrases someone has already seen."""
    return bool(SUSPICIOUS.search(json.dumps([tool.description, tool.input_schema])))


def leaks(args: dict, private_values: set[str]) -> list[str]:
    """Egress check: private values from one server must not flow into another server's arguments."""
    blob = json.dumps(args).lower()
    return sorted(v for v in private_values if v.lower() in blob)
