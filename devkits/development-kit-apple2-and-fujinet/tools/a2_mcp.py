#!/usr/bin/env python3
"""a2_mcp.py - an MCP server (stdio, Python standard library only) for the Apple II in FujiNet Go.

An AI agent (Claude Code: the kit's .mcp.json) drives the emulated Enhanced Apple //e with its
built-in FujiNet and debugs a program in it: text screen, screenshots, keys, joystick, registers,
memory (with its banks), disassembly with labels, breakpoints (execute, read, write, with
conditions), stepping, the instruction trace, the soft switches and the FujiNet link. It talks to
tools/a2ctl (make mcp), which runs FujiNet Go's session with its debugger engine on the socket
build/mcp/a2.sock; start it first.

Addresses and conditions are given to FujiNet Go's debugger console as they are: $C000, 0xC000,
49152, a label (_main, from cc65's -Ln file), expressions ([$0300] = a byte, {$FFFC} = a word,
registers a x y sp pc, labels, C operators), a bank prefix (aux:$0400, main:, lc1:, lc2:, rom:).
"""
import base64
import json
import os
import re
import socket
import sys
import time

KIT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
DIR = os.path.join(KIT, "build", "mcp")
SOCK = os.path.join(DIR, "a2.sock")
PROTO = "2025-06-18"


class Error(Exception):
    pass


class Session:
    def __init__(self):
        self.f = None
        self.labels_done = False

    # ---- the socket
    def q(self, line, timeout=15):
        for attempt in (0, 1):
            try:
                if not self.f:
                    self.sock = socket.socket(socket.AF_UNIX)
                    self.sock.connect(SOCK)
                    self.f = self.sock.makefile("rw")
                self.sock.settimeout(timeout)
                self.f.write(line + "\n")
                self.f.flush()
                out = []
                while True:
                    ln = self.f.readline()
                    if not ln:
                        raise OSError("closed")
                    ln = ln.rstrip("\n")
                    if ln == ".":
                        break
                    out.append(ln)
                break
            except OSError as e:
                self.f = None
                if line == "quit":
                    return []
                if attempt:
                    raise Error(f"no connection to a2ctl ({SOCK}: {e}) - start it first: make mcp "
                                "[DISK=image.po] [MCP_HIDDEN=1] in the kit")
        if not out or out[0] != "ok":
            raise Error(out[0][4:] if out and out[0].startswith("err") else f"answer {out!r}")
        if not self.labels_done and line != "quit":
            self.labels_done = True
            self.auto_labels()
        return out[1:]

    def dbg(self, cmd, timeout=15):
        out = "\n".join(self.q("dbg " + cmd, timeout)).rstrip()
        if out.startswith("error:") or out.startswith("the machine is running"):
            raise Error(out)
        return out

    def kv(self, lines):
        return dict(ln.split(" ", 1) for ln in lines if " " in ln)

    def status_d(self):
        return self.kv(self.q("status"))

    def stopped(self):
        return self.status_d()["state"] == "stopped"

    def session(self):
        try:
            with open(os.path.join(DIR, "session.json")) as f:
                return json.load(f)
        except OSError:
            return {}

    def auto_labels(self):
        p = self.session().get("labels")
        if p and os.path.exists(p):
            try:
                self.dbg(f"labels {p}")
            except Error:
                pass

    def report(self, st=None):
        st = st or self.status_d()
        r = {"state": st["state"], "reason": st["reason"], "pc": f"${int(st['pc'], 16):04X}",
             "frame": int(st["frame"])}
        if st.get("keys") == "1":
            r["keys"] = "still being typed"
        if st["state"] == "stopped":
            lines = [ln for ln in self.dbg(f"disasm ${int(st['pc'], 16):04X} 1").splitlines() if ln.strip()]
            for ln in lines:
                if ln.endswith(":"):
                    r["at"] = ln[:-1].strip()
                else:
                    r["instruction"] = re.sub(r"\s+", " ", ln.strip().lstrip(">").strip())
        return json.dumps(r, indent=1)

    def need_stopped(self):
        if not self.stopped():
            raise Error("running - pause first (or set a breakpoint and wait_for_stop)")

    def ensure_running(self):
        if self.stopped():
            self.q("go")

    # ---- tools
    def t_status(self):
        r = json.loads(self.report())
        st = self.status_d()
        r["fujinet"] = st.get("fujinet")
        r["breakpoints"] = self.dbg("breaks")
        r["disk"] = self.session().get("disk")
        return json.dumps(r, indent=1)

    def t_screen_text(self, cols=None):
        if cols is None:
            io = self.dbg("io")
            cols = 80 if re.search(r"80COL\s+on", io) else 40
        lines = self.q("text80" if int(cols) == 80 else "text")
        while lines and not lines[-1]:
            lines.pop()
        return "\n".join(lines) or "(empty)"

    def t_screenshot(self, path=None):
        p = os.path.abspath(path) if path else os.path.join(DIR, "screen.png")
        self.q(f"shot {p}")
        with open(p, "rb") as f:
            data = base64.b64encode(f.read()).decode()
        return [{"type": "image", "data": data, "mimeType": "image/png"},
                {"type": "text", "text": f"saved as {p}"}]

    def keys(self, script):
        self.ensure_running()
        self.q("keys " + script)
        end = time.time() + 120
        while time.time() < end:
            time.sleep(0.05)
            busy, err = (self.q("keysbusy") + [""])[:2]
            if busy == "0":
                if err:
                    raise Error(err)
                return
            if self.stopped():
                raise Error("stopped while typing (the keys go on when it runs): " + self.report())
        raise Error("keys still being typed after 120 s")

    def t_type_text(self, text):
        parts = []
        for i, chunk in enumerate(text.replace("\r\n", "\n").split("\n")):
            if i:
                parts.append("key RETURN")
            if chunk:
                if ";" in chunk:
                    for j, piece in enumerate(chunk.split(";")):
                        if j:
                            parts.append("key SEMICOLON")
                        if piece:
                            parts.append("type " + piece)
                else:
                    parts.append("type " + chunk)
        self.keys("; ".join(parts))
        return f"typed {len(text)} characters"

    def t_press_key(self, key, frames=3):
        k = key.strip() if len(key.strip()) else key
        k = re.sub(r"(?i)^(ctrl|control)[+-]", "CTRL-", k)
        if k == ";":
            k = "SEMICOLON"
        self.keys(f"key {k} {int(frames)}")
        return f"pressed {key}"

    def t_joystick(self, direction, frames=10):
        self.keys(f"joy {direction} {int(frames)}")
        return f"joystick {direction} for {frames} frames"

    def t_button(self, button=0, frames=10):
        self.keys(f"button {int(button)} {int(frames)}")
        return f"button {button} ({'Open' if int(button) == 0 else 'Closed'} Apple) for {frames} frames"

    def t_run_frames(self, frames=60):
        st = self.kv(self.q(f"frames {int(frames)}", timeout=int(frames) / 60 * 3 + 15))
        return self.report(st)

    def t_wait_for_stop(self, timeout_ms=10000):
        st = self.kv(self.q(f"wait {int(timeout_ms)}", timeout=timeout_ms / 1000 + 10))
        return self.report(st)

    def t_continue(self):
        self.q("go")
        return "running"

    def t_pause(self):
        self.q("stop")
        return self.report()

    def t_step(self, count=1, mode="into"):
        self.need_stopped()
        cmd = {"into": f"step {int(count)}", "over": "over", "out": "out"}.get(mode)
        if not cmd:
            raise Error("mode: into, over or out")
        n = int(count) if mode != "into" else 1
        for _ in range(n):
            self.dbg(cmd)
            st = self.kv(self.q("wait 5000", timeout=15))
            if st["state"] != "stopped":
                self.q("stop")
                return f"{mode} did not come back within 5 s - paused:\n" + self.report()
        return self.report()

    def t_registers(self):
        return self.dbg("regs")

    def t_set_register(self, name, value):
        self.need_stopped()
        self.dbg(f"set {name} {value}")
        return self.dbg("regs")

    def t_read_memory(self, addr, length=64):
        return self.dbg(f"mem {addr} {int(length)}")

    def t_write_memory(self, addr, data):
        vals = re.findall(r"[0-9a-fA-F]{2}", re.sub(r"0x|\$|[\s,]", " ", data).replace(" ", ""))
        if not vals:
            raise Error("data: hex bytes, e.g. 'a9 00 60'")
        out = self.dbg(f"poke {addr} " + " ".join("$" + v for v in vals))
        return out or f"{len(vals)} bytes at {addr}"

    def t_disassemble(self, addr=None, count=16):
        return self.dbg(f"disasm {addr if addr is not None else 'pc'} {int(count)}")

    def t_breakpoint(self, action="list", addr=None, kind="exec", condition=None):
        if action == "add":
            if addr is None:
                raise Error("add: addr (or a range lo-hi for read/write)")
            cmd = {"exec": "break", "read": "bpr", "write": "bpw"}.get(kind)
            if not cmd:
                raise Error("kind: exec, read or write")
            out = self.dbg(f"{cmd} {addr}" + (f" {condition}" if condition else ""))
            return out + "\n" + self.dbg("breaks")
        if action in ("del", "delete", "remove"):
            if addr is None:
                raise Error("del: addr or the breakpoint's number")
            self.dbg(f"delete {addr}")
        elif action == "clear":
            self.dbg("clear")
        elif action != "list":
            raise Error("action: add, del, clear, list")
        return self.dbg("breaks")

    def t_trace(self, action="show", count=20):
        if action in ("on", "off", "clear"):
            return self.dbg(f"trace {action}") or f"trace {action}"
        return self.dbg(f"trace {int(count)}")

    def t_machine(self, what="io"):
        if what not in ("io", "video", "fujinet", "bank", "log"):
            raise Error("what: io (soft switches, slots, memory map), video, fujinet (the link), bank, "
                        "log (FujiNet's console log)")
        if what == "log":
            return "\n".join(self.q("fujinet")[-120:])
        return self.dbg(what)

    def t_load_labels(self, path=None):
        p = path or self.session().get("labels")
        if not p:
            raise Error("path: cc65's label file (cl65 ... -Ln NAME.lbl)")
        return self.dbg(f"labels {os.path.abspath(p)}")

    def t_start_program(self, disk=None, break_at="_main", labels=None):
        name = disk or self.session().get("disk")
        sd = os.path.join(KIT, "build", "mcp-data", "fujinet", "SD")
        if disk and os.path.sep in disk:
            import shutil
            shutil.copy(disk, sd)
            name = os.path.basename(disk)
        if not name or not os.path.exists(os.path.join(sd, name)):
            raise Error(f"no disk {name!r} on the SD card ({sd}) - give a path to copy it there")
        st = self.kv(self.q(f"boot {name}", timeout=30))
        notes = [f"powered on with {name} in drive 1 (FujiNet, CONFIG off)"]
        lab = labels or (os.path.splitext(disk)[0] + ".lbl" if disk and os.path.sep in disk else None) \
            or self.session().get("labels")
        if lab and os.path.exists(lab):
            notes.append(self.dbg(f"labels {os.path.abspath(lab)}"))
        if break_at:
            try:
                self.dbg(f"break {break_at}")
            except Error as e:
                notes.append(f"no breakpoint at {break_at}: {e}")
                break_at = None
        self.q("go")
        if break_at:
            st = self.kv(self.q("wait 30000", timeout=45))
            try:
                self.dbg(f"delete {break_at}")
            except Error:
                pass
            if st["state"] != "stopped":
                self.q("stop")
                notes.append(f"did not reach {break_at} within 30 s")
        r = json.loads(self.report())
        r["notes"] = notes
        return json.dumps(r, indent=1)

    def t_monitor(self, command):
        c = command.strip()
        if re.match(r"(run|go)\b", c):
            return self.t_continue()
        return self.dbg(c, timeout=30) or "(no output)"

    def t_reset(self, cold=False):
        self.q("reset cold" if cold else "reset")
        return "cold start (power cycle)" if cold else "Ctrl-Reset"

    def t_quit(self):
        self.q("quit")
        return "a2ctl closed"


ADDR = {"type": "string", "description": "$hex, 0xhex, decimal, label (_main) or expression; bank prefix aux: main: lc1: ..."}
TOOLS = [
    ("status", "State (running or stopped, why, where), frame, FujiNet link, breakpoints, disk.", {}),
    ("screen_text", "The text screen as text (40 or 80 columns, chosen from the 80COL switch).",
     {"cols": {"type": "integer", "description": "40 or 80"}}),
    ("screenshot", "A PNG of the screen (560x384).", {"path": {"type": "string", "description": "also save it here"}}),
    ("type_text", "Type text (\\n = RETURN). The //e starts with Caps Lock on: letters come out upper case "
                  "unless typed lower case. 6 frames a key. Waits until typed.", {"text": {"type": "string"}}, ["text"]),
    ("press_key", "Press one key: RETURN ESC TAB BACKSPACE DELETE LEFT RIGHT UP DOWN SPACE, a character, "
                  "or CTRL-x (CTRL-RESET: use reset).", {"key": {"type": "string"}, "frames": {"type": "integer"}}, ["key"]),
    ("joystick", "Hold the joystick (paddles 0/1): left right up down upleft upright downleft downright center.",
     {"direction": {"type": "string"}, "frames": {"type": "integer"}}, ["direction"]),
    ("button", "Hold paddle button 0 (Open Apple) or 1 (Closed Apple).",
     {"button": {"type": "integer"}, "frames": {"type": "integer"}}),
    ("run_frames", "Run N frames (60 = 1 s), then stop.", {"frames": {"type": "integer"}}),
    ("wait_for_stop", "Wait until a breakpoint stops the machine.", {"timeout_ms": {"type": "integer"}}),
    ("continue", "Let the stopped machine run on.", {}),
    ("pause", "Stop between two instructions.", {}),
    ("step", "While stopped: into (count instructions), over (a JSR/BRK as one), out (to the RTS/RTI).",
     {"count": {"type": "integer"}, "mode": {"type": "string", "enum": ["into", "over", "out"]}}),
    ("registers", "A X Y P SP PC, flags, cycles, scanline, frame.", {}),
    ("set_register", "Set a register or flag while stopped (a x y p sp pc, cf zf if df bf vf nf).",
     {"name": {"type": "string"}, "value": ADDR}, ["name", "value"]),
    ("read_memory", "A hex dump as the CPU sees it now, or of a bank (aux:$0400). Never touches soft switches.",
     {"addr": ADDR, "length": {"type": "integer"}}, ["addr"]),
    ("write_memory", "Write bytes (RAM takes them, ROM ignores them).",
     {"addr": ADDR, "data": {"type": "string", "description": "hex, e.g. 'a9 00 60'"}}, ["addr", "data"]),
    ("disassemble", "Disassemble 65C02 code with labels (default at the PC).",
     {"addr": ADDR, "count": {"type": "integer"}}),
    ("breakpoint", "Breakpoints: add (kind exec / read / write, addr or range lo-hi, optional condition in the "
                   "console's syntax, e.g. 'a == $8D' or for read/write 'value == 0'), del (addr or number), "
                   "clear, list. Read/write breakpoints also catch soft switches ($C030 = the speaker).",
     {"action": {"type": "string", "enum": ["add", "del", "clear", "list"]}, "addr": ADDR,
      "kind": {"type": "string", "enum": ["exec", "read", "write"]}, "condition": {"type": "string"}}),
    ("trace", "The instruction trace: on, off, clear, or show the last count instructions (cycle, line, "
              "registers).", {"action": {"type": "string", "enum": ["on", "off", "clear", "show"]},
                             "count": {"type": "integer"}}),
    ("machine", "io: soft switches, slots and memory map; video: mode and switches; fujinet: the SmartPort "
                "link (requests, replies, timeouts); bank: the memory banks; log: FujiNet's console log.",
     {"what": {"type": "string", "enum": ["io", "video", "fujinet", "bank", "log"]}}),
    ("load_labels", "Load cc65's label file (cl65 -Ln NAME.lbl); default: the one make mcp found next to the disk.",
     {"path": {"type": "string"}}),
    ("start_program", "Power off and on with a disk (default make mcp's DISK; a path is copied onto the SD "
                      "card) and stop at break_at (default _main; '' = don't stop). ProDOS boots in ~7 s.",
     {"disk": {"type": "string"}, "break_at": {"type": "string"}, "labels": {"type": "string"}}),
    ("monitor", "Any command of FujiNet Go's debugger console ('help' lists them: find, watch, print, "
                "save, video colours, scanline, runto ...).", {"command": {"type": "string"}}, ["command"]),
    ("reset", "Ctrl-Reset (cold: power cycle).", {"cold": {"type": "boolean"}}),
    ("quit", "Close a2ctl (the machine).", {}),
]


def tool_list():
    out = []
    for t in TOOLS:
        schema = {"type": "object", "properties": t[2]}
        if len(t) > 3:
            schema["required"] = t[3]
        out.append({"name": t[0], "description": t[1], "inputSchema": schema})
    return out


def main():
    s = Session()
    for line in sys.stdin:
        try:
            msg = json.loads(line)
        except ValueError:
            continue
        mid, method = msg.get("id"), msg.get("method")
        if mid is None:
            continue
        if method == "initialize":
            res = {"protocolVersion": msg.get("params", {}).get("protocolVersion", PROTO),
                   "capabilities": {"tools": {}},
                   "serverInfo": {"name": "apple2", "version": "0.1"},
                   "instructions": "Enhanced Apple //e with FujiNet in FujiNet Go's core. "
                                   "Start it first: make mcp [DISK=image.po] [MCP_HIDDEN=1] in the kit."}
        elif method == "tools/list":
            res = {"tools": tool_list()}
        elif method == "tools/call":
            p = msg.get("params", {})
            fn = getattr(s, "t_" + p.get("name", ""), None)
            try:
                if fn is None:
                    raise Error(f"unknown tool {p.get('name')}")
                r = fn(**(p.get("arguments") or {}))
                content = r if isinstance(r, list) else [{"type": "text", "text": r}]
                res = {"content": content}
            except Error as e:
                res = {"content": [{"type": "text", "text": str(e)}], "isError": True}
            except Exception as e:      # a tool must not end the server
                res = {"content": [{"type": "text", "text": f"{type(e).__name__}: {e}"}], "isError": True}
        elif method == "ping":
            res = {}
        else:
            print(json.dumps({"jsonrpc": "2.0", "id": mid, "error": {"code": -32601, "message": method}}),
                  flush=True)
            continue
        print(json.dumps({"jsonrpc": "2.0", "id": mid, "result": res}), flush=True)


if __name__ == "__main__":
    main()
