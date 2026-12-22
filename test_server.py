"""Protocol test: starts server.py as a child process, the way an MCP client does. Run: python test_server.py"""
import json, subprocess, sys, tempfile, wave
from pathlib import Path

HERE = Path(__file__).parent
proc = subprocess.Popen([sys.executable, str(HERE / "server.py")], stdin=subprocess.PIPE, stdout=subprocess.PIPE)
_id = 0


def send(method, params=None, notify=False):
    global _id
    msg = {"jsonrpc": "2.0", "method": method}
    if params is not None:
        msg["params"] = params
    if not notify:
        _id += 1
        msg["id"] = _id
    proc.stdin.write((json.dumps(msg) + "\n").encode())
    proc.stdin.flush()
    if notify:
        return None
    reply = json.loads(proc.stdout.readline())
    assert reply["jsonrpc"] == "2.0" and reply["id"] == _id, reply
    return reply


def call(name, args):
    return send("tools/call", {"name": name, "arguments": args})["result"]


init = send("initialize", {"protocolVersion": "2025-06-18", "capabilities": {}, "clientInfo": {"name": "test", "version": "0"}})["result"]
assert init["protocolVersion"] == "2025-06-18" and "tools" in init["capabilities"] and init["serverInfo"]["name"] == "retro-sfx-mcp"
assert send("initialize", {"protocolVersion": "1999-01-01"})["result"]["protocolVersion"] == "2025-06-18"   # unknown version: the server offers its latest
send("notifications/initialized", notify=True)          # must get no answer; the next reply id check proves it
assert send("ping")["result"] == {}

tools = send("tools/list")["result"]["tools"]
assert [t["name"] for t in tools] == ["list_sound_kinds", "make_sound"]
assert all(t["inputSchema"]["type"] == "object" and "run" not in t for t in tools)
kinds = tools[1]["inputSchema"]["properties"]["kind"]["enum"]
assert len(kinds) == 6

listed = call("list_sound_kinds", {})
assert not listed["isError"] and all(k + ":" in listed["content"][0]["text"] for k in kinds)

with tempfile.TemporaryDirectory() as tmp:
    out = Path(tmp) / "new" / "folder"
    r = call("make_sound", {"kind": "coin", "out_dir": str(out), "seed": 7})
    assert not r["isError"], r
    call("make_sound", {"kind": "coin", "out_dir": str(out), "seed": 8})
    files = sorted(out.glob("*.wav"))
    assert [f.name for f in files] == ["coin_7.wav", "coin_8.wav"]
    with wave.open(str(files[0])) as w:
        assert (w.getnchannels(), w.getsampwidth(), w.getframerate()) == (1, 2, 44100)
        frames = w.readframes(w.getnframes())
        assert 0.2 < w.getnframes() / 44100 < 0.6 and max(frames) > 0
    first = files[0].read_bytes()
    call("make_sound", {"kind": "coin", "out_dir": str(out), "seed": 7})
    assert files[0].read_bytes() == first                # same seed, same sound
    assert files[1].read_bytes() != first                # next seed, new sound

    pack = Path(tmp) / "pack"
    for kind in kinds:
        assert not call("make_sound", {"kind": kind, "out_dir": str(pack)})["isError"]
    assert len(list(pack.glob("*.wav"))) == 6
    for f in pack.glob("*.wav"):                         # every kind: not silent, not clipped, sane length
        with wave.open(str(f)) as w:
            n, data = w.getnframes(), w.readframes(w.getnframes())
        samples = [int.from_bytes(data[i:i + 2], "little", signed=True) for i in range(0, len(data), 2)]
        assert 0.03 <= n / 44100 <= 3.0 and 20000 < max(map(abs, samples)) <= 26215, (f.name, n, max(map(abs, samples)))

    for bad in ({"kind": "nope", "out_dir": tmp}, {"kind": "coin"}, {"kind": "coin", "out_dir": tmp, "seed": -1},
                {"kind": "coin", "out_dir": tmp, "seed": True}):
        r = call("make_sound", bad)
        assert r["isError"] and r["content"][0]["text"].startswith("Error:"), (bad, r)

assert send("tools/call", {"name": "missing", "arguments": {}})["error"]["code"] == -32602
assert send("no/such/method")["error"]["code"] == -32601
proc.stdin.write(b"this is not json\n"); proc.stdin.flush()
assert json.loads(proc.stdout.readline())["error"]["code"] == -32700
assert send("ping")["result"] == {}                      # the server still runs after bad input

proc.stdin.close()
assert proc.wait(timeout=10) == 0                        # closing stdin ends the server
print("all protocol tests passed")
