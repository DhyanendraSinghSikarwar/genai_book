"""Release control.  python -m ops.release build r4 --prompt v2 | canary r2 10 | shadow r2 |
promote | rollback | kill on | kill off | status"""
import argparse
import json
import time

from app import versioning as v


def build(release_id, prompt_version, model="fake-1", provider="fake", top_k=2, fault=None, max_tokens=120):
    path = v.release_dir() / f"{release_id}.json"
    if path.exists():
        raise SystemExit(f"{path.name} already exists; releases are never edited")
    params = {"max_tokens": max_tokens} | ({"fault": fault} if fault else {})
    manifest = {"release": release_id, "provider": provider, "model": model, "params": params,
                "prompt": {"name": "policy_answer", "version": prompt_version,
                           "sha": v.fingerprint(v.load_prompt("policy_answer", prompt_version))},
                "index": {"version": v.index_version(top_k), "top_k": top_k}}
    path.write_text(json.dumps(manifest, indent=2) + "\n")
    return manifest


def main(argv=None):
    p = argparse.ArgumentParser()
    p.add_argument("command", choices=["build", "status", "canary", "shadow", "promote", "rollback", "kill"])
    p.add_argument("args", nargs="*")
    p.add_argument("--prompt", default="v1")
    p.add_argument("--model", default="fake-1")
    p.add_argument("--provider", default="fake")
    p.add_argument("--fault", type=json.loads)
    p.add_argument("--max-tokens", type=int, default=120)
    o = p.parse_args(argv)
    if o.command == "build":
        print(json.dumps(build(o.args[0], o.prompt, o.model, o.provider, fault=o.fault,
                               max_tokens=o.max_tokens), indent=2))
        return
    a = v.aliases()
    if o.command == "canary":
        # Remember when this canary began, so the check compares both sides over the same period.
        since = a.get("canary_since", 0) if a["canary"] == o.args[0] else time.time()
        a = v.set_aliases({"canary": o.args[0], "canary_percent": int(o.args[1]), "canary_since": since})
    elif o.command == "shadow":
        a = v.set_aliases({"shadow": None if o.args[0] == "off" else o.args[0]})
    elif o.command == "promote":
        if not a["canary"]:
            raise SystemExit("no canary to promote")
        a = v.set_aliases({"previous": a["stable"], "stable": a["canary"], "canary": None, "canary_percent": 0})
    elif o.command == "rollback":
        if a["canary"]:  # a bad canary: just stop sending traffic to it
            a = v.set_aliases({"canary": None, "canary_percent": 0})
        elif a["previous"] != a["stable"]:  # a bad promotion: go back to the release before it
            a = v.set_aliases({"stable": a["previous"]})
        else:  # running rollback twice must not bring the bad release back
            raise SystemExit("nothing to roll back to")
    elif o.command == "kill":
        a = v.set_aliases({"kill_switch": o.args[0] == "on"})
    print(json.dumps(a))


if __name__ == "__main__":
    main()
