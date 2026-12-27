"""The same rule in OPA, OpenFGA and SpiceDB: only the owner may read a ticket.

Needs the three binaries (opa, openfga, spicedb) on PATH or in BIN_DIR. Everything runs on
localhost with in-memory storage and demo keys. Never use these settings in production.
"""
import json
import os
import shutil
import subprocess
import tempfile
import time
import urllib.request

BIN = os.environ.get("BIN_DIR")
KEY = "demo-key"
# (user, may this user read ticket T1?)
CASES = [("asha", True), ("ravi", False)]


def exe(name):
    return os.path.join(BIN, name) if BIN else shutil.which(name)


def call(url, body, key=None):
    headers = {"Content-Type": "application/json"}
    if key:
        headers["Authorization"] = "Bearer " + key
    req = urllib.request.Request(url, data=json.dumps(body).encode(), headers=headers)
    with urllib.request.urlopen(req, timeout=10) as res:
        return json.loads(res.read())


def wait(url, proc):
    for _ in range(100):
        if proc.poll() is not None:
            raise RuntimeError("server stopped; is the port busy?")
        try:
            urllib.request.urlopen(url, timeout=1)
            return
        except OSError:
            time.sleep(0.2)
    raise RuntimeError("server did not start")


def opa():
    rego = """package helpdesk
default allow := false
allow if {
    input.action == "read_ticket"
    input.user == input.ticket.owner
}
"""
    with tempfile.NamedTemporaryFile("w", suffix=".rego") as f:
        f.write(rego)
        f.flush()
        out = {}
        for user, _ in CASES:
            data = {"action": "read_ticket", "user": user, "ticket": {"owner": "asha"}}
            res = subprocess.run([exe("opa"), "eval", "--format", "json", "--stdin-input",
                                  "--data", f.name, "data.helpdesk.allow"],
                                 input=json.dumps(data), capture_output=True, text=True, check=True)
            out[user] = json.loads(res.stdout)["result"][0]["expressions"][0]["value"]
    return out


def openfga():
    url = "http://127.0.0.1:8181"
    proc = subprocess.Popen([exe("openfga"), "run", "--http-addr", "127.0.0.1:8181",
                             "--grpc-addr", "127.0.0.1:8182", "--playground-enabled=false",
                             "--metrics-enabled=false"],
                            stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
    try:
        wait(url + "/healthz", proc)
        store = call(url + "/stores", {"name": "helpdesk"})["id"]
        base = f"{url}/stores/{store}"
        model = {"schema_version": "1.1", "type_definitions": [
            {"type": "user"},
            {"type": "ticket",
             "relations": {"owner": {"this": {}},
                           "can_read": {"computedUserset": {"relation": "owner"}}},
             "metadata": {"relations": {"owner": {"directly_related_user_types": [
                 {"type": "user"}]}}}}]}
        call(base + "/authorization-models", model)
        call(base + "/write", {"writes": {"tuple_keys": [
            {"user": "user:asha", "relation": "owner", "object": "ticket:T1"}]}})
        return {u: call(base + "/check", {"tuple_key": {
            "user": f"user:{u}", "relation": "can_read", "object": "ticket:T1"}})
            .get("allowed", False) for u, _ in CASES}
    finally:
        proc.terminate()
        proc.wait()


def spicedb():
    url = "http://127.0.0.1:8443"
    proc = subprocess.Popen([exe("spicedb"), "serve", "--grpc-preshared-key", KEY,
                             "--datastore-engine", "memory", "--http-enabled",
                             "--http-addr", "127.0.0.1:8443", "--grpc-addr", "127.0.0.1:50051",
                             "--metrics-enabled=false", "--telemetry-endpoint="],
                            stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
    try:
        wait(url + "/healthz", proc)
        time.sleep(1)
        schema = """definition user {}
definition ticket {
    relation owner: user
    permission read = owner
}"""
        call(url + "/v1/schema/write", {"schema": schema}, KEY)
        ticket = {"objectType": "ticket", "objectId": "T1"}
        person = lambda u: {"object": {"objectType": "user", "objectId": u}}
        call(url + "/v1/relationships/write", {"updates": [{
            "operation": "OPERATION_TOUCH",
            "relationship": {"resource": ticket, "relation": "owner",
                             "subject": person("asha")}}]}, KEY)
        return {u: call(url + "/v1/permissions/check", {
            "consistency": {"fullyConsistent": True}, "resource": ticket, "permission": "read",
            "subject": person(u)}, KEY)["permissionship"] == "PERMISSIONSHIP_HAS_PERMISSION"
            for u, _ in CASES}
    finally:
        proc.terminate()
        proc.wait()


if __name__ == "__main__":
    for name, fn in [("OPA", opa), ("OpenFGA", openfga), ("SpiceDB", spicedb)]:
        got = fn()
        print(f"{name:8}", got)
        assert got == dict(CASES), name
