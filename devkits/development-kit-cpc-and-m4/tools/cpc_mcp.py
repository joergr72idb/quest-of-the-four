#!/usr/bin/env python3
"""MCP over stdio for the CPC kit: a bridge to CPCSyntaxError's own MCP server.

The emulator speaks MCP over HTTP (`make mcp`: http://127.0.0.1:6129/mcp, plain JSON replies, no
sessions). The other kits' MCP servers speak stdio; this bridge makes the CPC kit the same: one
JSON-RPC message per line on stdin, each POSTed to the emulator, its reply written as one line to
stdout. Standard library only.

    python3 tools/cpc_mcp.py            (the kit's .mcp.json starts it)
    CPC_MCP_URL=http://127.0.0.1:6130/mcp python3 tools/cpc_mcp.py   (make mcp MCP_PORT=6130)

Like the other kits' servers it starts without the emulator: `initialize` is answered here when
the emulator is not running yet, every other request then gets an error that says to start
`make mcp` in the kit. Once the emulator runs, everything goes through to it.
"""
import json
import os
import sys
import urllib.error
import urllib.request

URL = os.environ.get("CPC_MCP_URL", "http://127.0.0.1:6129/mcp")
NOT_RUNNING = ("CPCSyntaxError's MCP server is not running at %s - start it in the CPC kit with "
               "`make mcp` (MCP_HIDDEN=1 without a window), then try again." % URL)


def post(msg):
    """POSTs one JSON-RPC message (or batch); returns the reply as a Python value, or None for 202."""
    req = urllib.request.Request(URL, data=json.dumps(msg).encode(), method="POST", headers={
        "Content-Type": "application/json", "Accept": "application/json, text/event-stream"})
    with urllib.request.urlopen(req, timeout=120) as r:
        body = r.read().decode("utf-8", "replace")
        if r.status == 202 or not body.strip():
            return None
        if r.headers.get("Content-Type", "").startswith("text/event-stream"):
            # not used by CPCSyntaxError today; take the data lines, in case it ever streams
            body = "".join(l[5:].strip() for l in body.splitlines() if l.startswith("data:"))
        return json.loads(body)


def send(obj):
    sys.stdout.write(json.dumps(obj, separators=(",", ":")) + "\n")
    sys.stdout.flush()


def error(msg_id, text, code=-32000):
    return {"jsonrpc": "2.0", "id": msg_id, "error": {"code": code, "message": text}}


def local_initialize(msg):
    """The emulator is not up yet: answer initialize so the client can connect."""
    version = (msg.get("params") or {}).get("protocolVersion") or "2025-06-18"
    return {"jsonrpc": "2.0", "id": msg.get("id"), "result": {
        "protocolVersion": version,
        "capabilities": {"tools": {}},
        "serverInfo": {"name": "cpcse (stdio bridge, emulator not running)", "version": "1"},
        "instructions": NOT_RUNNING}}


def main():
    for line in sys.stdin:
        line = line.strip()
        if not line:
            continue
        try:
            msg = json.loads(line)
        except ValueError:
            send(error(None, "not JSON: " + line[:80], -32700))
            continue
        single = isinstance(msg, dict)
        try:
            reply = post(msg)
        except (urllib.error.URLError, ConnectionError, TimeoutError, OSError):
            if single and "id" in msg:
                send(local_initialize(msg) if msg.get("method") == "initialize"
                     else error(msg.get("id"), NOT_RUNNING))
            elif not single:
                errs = [error(m.get("id"), NOT_RUNNING) for m in msg if isinstance(m, dict) and "id" in m]
                if errs:
                    send(errs)
            continue                    # a notification without the emulator: nothing to answer
        except ValueError as e:
            if single and "id" in msg:
                send(error(msg.get("id"), "the emulator's reply was not JSON: %s" % e))
            continue
        if reply is not None:
            send(reply)


if __name__ == "__main__":
    try:
        main()
    except (KeyboardInterrupt, BrokenPipeError):
        pass
