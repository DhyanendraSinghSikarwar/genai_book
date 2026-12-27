"""Decide: promote, wait or roll back. Reads the ledger.  python -m ops.canary_check"""
import argparse
import json

from scipy.stats import fisher_exact

from app import ledger, versioning

MIN_REQUESTS = 100  # below this we only roll back for something obvious


def summary(rows):
    n = len(rows)
    lat = sorted(r["latency_ms"] for r in rows)
    return {"n": n, "errors": sum(r["outcome"] == "error" for r in rows),
            "refused_or_uncited": sum(r["outcome"] in ("refused", "uncited") for r in rows),
            "p95_ms": lat[max(0, int(0.95 * n + 0.999999) - 1)],
            "cost_per_req": sum(r["cost_usd"] for r in rows) / n}


def decide(stable, canary, alpha=0.01):
    """alpha is strict because a script that looks again and again raises false alarms."""
    if not stable or not canary:
        return "wait", ["no data for one side"]
    s, c = summary(stable), summary(canary)
    bad = []
    for key in ("errors", "refused_or_uncited"):
        table = [[c[key], c["n"] - c[key]], [s[key], s["n"] - s[key]]]
        p = fisher_exact(table, alternative="greater").pvalue
        if p < alpha and c[key] / c["n"] - s[key] / s["n"] > 0.02:
            bad.append(f"{key}: canary {c[key]}/{c['n']} vs stable {s[key]}/{s['n']} (p={p:.2g})")
    if c["n"] >= 20 and c["p95_ms"] > 1.5 * s["p95_ms"] + 100:
        bad.append(f"p95: canary {c['p95_ms']:.0f} ms vs stable {s['p95_ms']:.0f} ms")
    if c["n"] >= 20 and s["cost_per_req"] > 0 and c["cost_per_req"] > 1.3 * s["cost_per_req"]:
        bad.append(f"cost per request up {c['cost_per_req'] / s['cost_per_req'] - 1:.0%}")
    if bad:
        return "rollback", bad
    if c["n"] < MIN_REQUESTS:
        return "wait", [f"canary has {c['n']} requests, need {MIN_REQUESTS}"]
    return "promote", ["no guardrail broken (this does not prove the answers are better)"]


def main(argv=None):
    p = argparse.ArgumentParser()
    p.add_argument("--apply", action="store_true", help="act on the decision")
    p.add_argument("--since", type=float, help="unix time; default: when the canary started")
    o = p.parse_args(argv)
    a = versioning.aliases()
    if not a["canary"]:
        print("no canary running")
        return
    since = a.get("canary_since", 0) if o.since is None else o.since
    sql = "SELECT * FROM requests WHERE route=? AND release=? AND ts>=?"
    stable = ledger.rows(sql, ("stable", a["stable"], since))
    canary = ledger.rows(sql, ("canary", a["canary"], since))
    verdict, reasons = decide(stable, canary)
    for name, rows in (("stable", stable), ("canary", canary)):
        if rows:
            print(name, json.dumps(summary(rows)))
    print("DECISION:", verdict, reasons)
    if o.apply and verdict != "wait":
        from ops.release import main as release
        release(["rollback" if verdict == "rollback" else "promote"])


if __name__ == "__main__":
    main()
