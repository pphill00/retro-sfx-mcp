#!/usr/bin/env python3
"""Retro SFX MCP: an MCP server that makes 8-bit game sound effects as WAV files.

One file, Python 3.9+, standard library only. Transport: stdio (one JSON-RPC message per line).
Run by an MCP client such as Claude Code or Cursor:  python server.py
"""
import json, math, random, struct, sys, wave
from pathlib import Path

NAME, VERSION = "retro-sfx-mcp", "1.0.0"
PROTOCOLS = ("2025-06-18", "2025-03-26", "2024-11-05")
SR, OS = 44100, 4          # retro waves are made at 4x the rate and averaged down, to cut aliasing
TAU = 2 * math.pi


# ---------- synth ----------

def retro(r, dur, f0, f1, wave_kind, duty=0.5, arp=(1,), vib=0.0, decay=4.0, noise_mix=0.0):
    n = int(SR * dur)
    out, phase, held, last = [], 0.0, r.uniform(-1, 1), 0
    for i in range(n):
        acc = 0.0
        for k in range(OS):
            t = (i * OS + k) / (SR * OS)
            f = f0 * (f1 / f0) ** (t / dur) * arp[min(int(t / dur * len(arp)), len(arp) - 1)]
            if vib:
                f *= 1 + vib * math.sin(TAU * 12 * t)
            phase += f / (SR * OS)
            frac = phase % 1
            if int(phase) != last:              # sample-and-hold noise: a new value each cycle
                last, held = int(phase), r.uniform(-1, 1)
            if wave_kind == "square":
                x = 1.0 if frac < duty else -1.0
            elif wave_kind == "tri":
                x = 2 * abs(2 * frac - 1) - 1
            elif wave_kind == "saw":
                x = 2 * frac - 1
            else:
                x = held
            if noise_mix:
                x = (1 - noise_mix) * x + noise_mix * r.uniform(-1, 1)
            acc += x
        t = i / SR
        env = math.exp(-decay * t / dur) * min(1, t / 0.002) * min(1, (dur - t) / 0.005)
        out.append(acc / OS * env)
    return out


U = lambda r, a, b: r.uniform(a, b)
P = lambda r, *xs: r.choice(xs)

# kind -> (description, synth parameters from a random source)
KINDS = {
    "click":     ("short 8-bit menu click", lambda r: dict(dur=U(r, .05, .09), f0=(f := U(r, 500, 1800)), f1=f * U(r, .9, 1.3), wave_kind=P(r, "square", "tri"), duty=P(r, .25, .5), decay=6)),
    "coin":      ("8-bit coin or pickup", lambda r: dict(dur=U(r, .25, .5), f0=(f := U(r, 880, 1400)), f1=f, wave_kind="square", duty=P(r, .25, .5), arp=P(r, (1, 1.335, 1.335, 1.335), (1, 1.5, 1.5, 1.5), (1, 2, 2, 2)), decay=4)),
    "jump":      ("8-bit jump, pitch sweeps up", lambda r: dict(dur=U(r, .14, .35), f0=(f := U(r, 150, 400)), f1=f * U(r, 2, 4), wave_kind=P(r, "square", "tri"), duty=P(r, .125, .25, .5), decay=2.5)),
    "laser":     ("8-bit laser or shot, pitch sweeps down", lambda r: dict(dur=U(r, .12, .4), f0=(f := U(r, 1200, 2600)), f1=f / U(r, 4, 12), wave_kind=P(r, "square", "saw"), duty=P(r, .125, .25, .5), vib=P(r, 0, 0, .05), decay=3)),
    "hit":       ("8-bit hit or hurt, noisy thud", lambda r: dict(dur=U(r, .08, .25), f0=(f := U(r, 200, 500)), f1=f / U(r, 3, 6), wave_kind="square", noise_mix=U(r, .4, .8), decay=5)),
    "explosion": ("8-bit explosion, falling noise", lambda r: dict(dur=U(r, .5, 1.6), f0=(f := U(r, 2000, 6000)), f1=f / U(r, 10, 40), wave_kind="noise", decay=U(r, 3, 5))),
}


def make(kind, seed):
    """Return 16-bit PCM bytes and the length in seconds. The same arguments give the same sound."""
    r = random.Random(f"{kind}:{seed}")
    x = retro(r, **KINDS[kind][1](r))
    peak = max(abs(v) for v in x) or 1.0
    return struct.pack(f"<{len(x)}h", *(int(v / peak * 0.8 * 32767) for v in x)), len(x) / SR


def write_wav(path, pcm):
    with wave.open(str(path), "wb") as w:
        w.setnchannels(1); w.setsampwidth(2); w.setframerate(SR); w.writeframes(pcm)


# ---------- tools ----------

def out_folder(args):
    d = args.get("out_dir")
    if not isinstance(d, str) or not d.strip():
        raise ValueError("out_dir is required: the folder to write WAV files into")
    p = Path(d).expanduser().resolve()
    p.mkdir(parents=True, exist_ok=True)
    return p


def tool_list_sound_kinds(args):
    return "\n".join(f"{k}: {v[0]}" for k, v in KINDS.items())


def tool_make_sound(args):
    kind = args.get("kind")
    if kind not in KINDS:
        raise ValueError(f"kind must be one of: {', '.join(KINDS)}")
    seed = args.get("seed", 1)
    if isinstance(seed, bool) or not isinstance(seed, int) or not 0 <= seed <= 10 ** 9:
        raise ValueError(f"seed must be a whole number from 0 to {10 ** 9}")
    pcm, secs = make(kind, seed)
    path = out_folder(args) / f"{kind}_{seed}.wav"      # the name is built here, so it cannot leave out_dir
    write_wav(path, pcm)
    return f"Wrote {path} ({secs:.2f} s, seed {seed})"


SEED = {"type": "integer", "minimum": 0, "description": "Same seed, same sound. Change it for a new variant. Default 1."}
OUT = {"type": "string", "description": "Folder to write the WAV files into. It is made if it does not exist."}
TOOLS = [
    {"name": "list_sound_kinds", "description": "List the sound kinds this server can make, with a short description of each.",
     "inputSchema": {"type": "object", "properties": {}}, "run": tool_list_sound_kinds},
    {"name": "make_sound",
     "description": "Make one 8-bit game sound effect and write it as a 44.1 kHz 16-bit mono WAV file named <kind>_<seed>.wav.",
     "inputSchema": {"type": "object", "required": ["kind", "out_dir"], "properties": {
         "kind": {"type": "string", "enum": list(KINDS)}, "out_dir": OUT, "seed": SEED}},
     "run": tool_make_sound},
]


# ---------- MCP over stdio ----------

def handle(msg):
    method, mid = msg.get("method"), msg.get("id")
    if mid is None:                             # a notification: never answered
        return None
    if method == "initialize":
        asked = (msg.get("params") or {}).get("protocolVersion")
        result = {"protocolVersion": asked if asked in PROTOCOLS else PROTOCOLS[0],
                  "capabilities": {"tools": {"listChanged": False}},
                  "serverInfo": {"name": NAME, "title": "Retro SFX", "version": VERSION},
                  "instructions": "Makes 8-bit game sound effects as WAV files. Call list_sound_kinds first."}
    elif method == "ping":
        result = {}
    elif method == "tools/list":
        result = {"tools": [{k: v for k, v in t.items() if k != "run"} for t in TOOLS]}
    elif method == "tools/call":
        params = msg.get("params") or {}
        tool = next((t for t in TOOLS if t["name"] == params.get("name")), None)
        if tool is None:
            return {"jsonrpc": "2.0", "id": mid, "error": {"code": -32602, "message": f"Unknown tool: {params.get('name')}"}}
        try:
            text, bad = tool["run"](params.get("arguments") or {}), False
        except (ValueError, OSError) as e:      # a bad argument or a folder that cannot be written
            text, bad = f"Error: {e}", True
        result = {"content": [{"type": "text", "text": text}], "isError": bad}
    else:
        return {"jsonrpc": "2.0", "id": mid, "error": {"code": -32601, "message": f"Method not found: {method}"}}
    return {"jsonrpc": "2.0", "id": mid, "result": result}


def main():
    for raw in sys.stdin.buffer:                # bytes: Windows text mode would change the line ends
        line = raw.decode("utf-8").strip()
        if not line:
            continue
        try:
            msg = json.loads(line)
            reply = handle(msg) if isinstance(msg, dict) else None
        except json.JSONDecodeError:
            reply = {"jsonrpc": "2.0", "id": None, "error": {"code": -32700, "message": "Parse error"}}
        if reply is not None:
            sys.stdout.buffer.write((json.dumps(reply) + "\n").encode("utf-8"))
            sys.stdout.buffer.flush()


if __name__ == "__main__":
    main()
