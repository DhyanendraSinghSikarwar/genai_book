"""MCP on the wire, without an SDK: JSON-RPC lines over a subprocess's stdin and stdout."""
import json
import subprocess
import sys
from pathlib import Path

VERSION = "2026-07-28"
META = {"io.modelcontextprotocol/protocolVersion": VERSION,
        "io.modelcontextprotocol/clientInfo": {"name": "raw-client", "version": "0.1"},
        "io.modelcontextprotocol/clientCapabilities": {}}
SERVER = [sys.executable, "-B", str(Path(__file__).with_name("server.py"))]


def start():
    return subprocess.Popen(SERVER, stdin=subprocess.PIPE, stdout=subprocess.PIPE,
                            stderr=subprocess.DEVNULL, text=True)


def send(proc, message: dict) -> dict:
    proc.stdin.write(json.dumps(message) + "\n")
    proc.stdin.flush()
    return json.loads(proc.stdout.readline())


def request(proc, i: int, method: str, params: dict | None = None, meta=META) -> dict:
    return send(proc, {"jsonrpc": "2.0", "id": i, "method": method,
                       "params": {**(params or {}), "_meta": meta}})


def main():
    print("--- modern (2026-07-28): no handshake, every request is complete ---")
    proc = start()
    found = request(proc, 1, "server/discover")["result"]
    print("discover:", found["supportedVersions"], sorted(found["capabilities"]))
    listed = request(proc, 2, "tools/list")["result"]
    print("tools   :", [t["name"] for t in listed["tools"]],
          f"ttlMs={listed['ttlMs']} cacheScope={listed['cacheScope']}")
    first = next(t for t in listed["tools"] if t["name"] == "get_order")
    print("schema  :", json.dumps(first["inputSchema"]["properties"]["order_id"]))
    out = request(proc, 3, "tools/call", {"name": "get_order", "arguments": {"order_id": "O1001"}})
    print("call    :", out["result"]["resultType"], out["result"]["structuredContent"])
    out = request(proc, 4, "tools/call", {"name": "get_order", "arguments": {"order_id": "O2001"}})
    print("other customer's order: isError =", out["result"]["isError"], "|",
          out["result"]["content"][0]["text"])
    out = request(proc, 5, "tools/call", {"name": "no_such_tool", "arguments": {}})
    print("unknown tool:", out.get("error") or out["result"])
    old = {**META, "io.modelcontextprotocol/protocolVersion": "2099-01-01"}
    print("bad version:", request(proc, 6, "tools/list", meta=old)["error"])
    proc.stdin.close()
    print("server exit code after stdin closed:", proc.wait(timeout=10))

    print("--- legacy (2025-11-25): initialize handshake first ---")
    proc = start()
    init = send(proc, {"jsonrpc": "2.0", "id": 1, "method": "initialize", "params": {
        "protocolVersion": "2025-11-25", "capabilities": {},
        "clientInfo": {"name": "old-client", "version": "0.1"}}})
    print("initialize ->", init["result"]["protocolVersion"])
    proc.stdin.write(json.dumps({"jsonrpc": "2.0", "method": "notifications/initialized"}) + "\n")
    listed = send(proc, {"jsonrpc": "2.0", "id": 2, "method": "tools/list", "params": {}})
    print("tools/list without _meta:", len(listed["result"]["tools"]), "tools")
    proc.stdin.close()
    proc.wait(timeout=10)


if __name__ == "__main__":
    main()
