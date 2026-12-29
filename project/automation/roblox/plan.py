"""Plan resolver: word anchors -> seconds, plus plan checks.

A plan (JSON) is written per place. Any field named "t" may be:
    1.25              seconds on the voice clock
    "@older#1+0.1"    the 1st time the word "older" is spoken, +0.1 s (word times are spread over each voice line by letters)
    "@L3" / "@L3e"    start / end of voice line 3   (+/- offset allowed: "@L3e-0.2")
Usage:
    python automation/roblox/plan.py PLAN.json            -> writes PLAN.resolved.json, prints anchors + warnings
    python automation/roblox/plan.py --words VOICE.json   -> every word with all its times (for planning)
Plan keys: id, voice (path to the voice .json, relative to content-operation/), range [t0, t1], place, look,
           cast (id -> look) or castFile, chars (id -> pos/yaw/anim/face/age/show/hy/lookAt keys), cam (keys), post (keys).
"""
import json, re, sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]          # content-operation/


def norm(w):
    return re.sub(r"[^a-z0-9']", "", w.lower().replace("\u2019", "'"))


def words_from_voice(voice_json):
    """Per-line cues -> per-word times. Uses measured cue["words"] when present,
    else spreads the line by letter count (estimate)."""
    d = json.loads(Path(voice_json).read_text(encoding="utf8"))
    words = []
    for c in d["cues"]:
        if c.get("words"):
            for x in c["words"]:
                words.append({"w": norm(x["w"]), "raw": x["w"], "s": round(x["start"], 3),
                              "e": round(x["end"], 3), "line": c["n"]})
            continue
        toks = c["text"].split()
        lens = [max(len(norm(t)), 1) + 1 for t in toks]
        tot, acc = sum(lens), 0
        for tok, L in zip(toks, lens):
            s = c["start"] + (c["end"] - c["start"]) * acc / tot
            acc += L
            e = c["start"] + (c["end"] - c["start"]) * acc / tot
            words.append({"w": norm(tok), "raw": tok, "s": round(s, 3), "e": round(e, 3), "line": c["n"]})
    return d, words


def resolve_time(spec, cues, words):
    if isinstance(spec, (int, float)):
        return float(spec), None
    m = re.fullmatch(r"@L(\d+)(e?)([+-][\d.]+)?", spec)
    if m:
        c = cues[int(m.group(1)) - 1]
        base = c["end"] if m.group(2) else c["start"]
        return base + float(m.group(3) or 0), f"line {c['n']}"
    m = re.fullmatch(r"@([\w']+)#(\d+)([+-][\d.]+)?", spec)
    if m:
        w, n = norm(m.group(1)), int(m.group(2))
        hits = [x for x in words if x["w"] == w]
        if len(hits) < n:
            raise ValueError(f"anchor {spec}: word '{w}' is spoken {len(hits)} times")
        h = hits[n - 1]
        return h["s"] + float(m.group(3) or 0), f"line {h['line']}: {cues[h['line'] - 1]['text']}"
    raise ValueError(f"bad time spec {spec!r}")


def walk(obj, fn):
    if isinstance(obj, dict):
        for k, v in obj.items():
            if k == "t":
                obj[k] = fn(v)
            else:
                walk(v, fn)
    elif isinstance(obj, list):
        for v in obj:
            walk(v, fn)


def resolve(plan_path):
    plan_path = Path(plan_path)
    plan = json.loads(plan_path.read_text(encoding="utf8"))
    voice, words = words_from_voice(ROOT / plan["voice"])
    cues = voice["cues"]
    report = []

    def fn(spec):
        t, where = resolve_time(spec, cues, words)
        if isinstance(spec, str):
            report.append(f"  {spec:<22} -> {t:7.3f}  ({where})")
        return round(t, 3)

    walk(plan.get("chars", {}), fn)
    walk(plan.get("cam", []), fn)
    walk(plan.get("post", []), fn)
    if "range" in plan:
        plan["range"] = [fn(x) for x in plan["range"]]
    if "castFile" in plan:
        plan["cast"] = {**json.loads((ROOT / plan["castFile"]).read_text(encoding="utf8")), **plan.get("cast", {})}
    plan["duration"] = voice["duration_s"]
    warn = check(plan)
    out = plan_path.with_name(plan_path.stem + ".resolved.json")
    out.write_text(json.dumps(plan, indent=1), encoding="utf8")
    return out, report, warn


def check(plan):
    w = []
    t0, t1 = plan.get("range", [0, plan.get("duration", 0)])
    cast = plan.get("cast", {})
    for cid, c in plan.get("chars", {}).items():
        if (c.get("cast") or cid) not in cast and "look" not in c:
            w.append(f"char {cid}: no look in cast")
        for key in ("pos", "yaw", "anim", "face", "age", "show", "hy"):
            ts = [k["t"] for k in c.get(key, [])]
            if ts != sorted(ts):
                w.append(f"char {cid}.{key}: times not sorted {ts}")
    cam = plan.get("cam", [])
    ts = [k["t"] for k in cam]
    if ts != sorted(ts):
        w.append(f"cam: times not sorted {ts}")
    if cam and cam[0]["t"] > t0 + 1e-3:
        w.append("cam: first key after range start")
    # static stations: consecutive keys with the same pos and look for > 3 s
    for a, b in zip(cam, cam[1:]):
        if a.get("pos") == b.get("pos") and a.get("look") == b.get("look") and b["t"] - a["t"] > 3:
            w.append(f"cam: static {a['t']:.2f}-{b['t']:.2f} (> 3 s)")
    for k in cam:
        if not k.get("why"):
            w.append(f"cam key at {k['t']:.2f}: no 'why'")
    return w


def main():
    if len(sys.argv) >= 3 and sys.argv[1] == "--words":
        _, words = words_from_voice(sys.argv[2])
        idx = {}
        for x in words:
            idx.setdefault(x["w"], []).append(f"{x['s']:.2f}(L{x['line']})")
        for w in sorted(idx):
            print(f"{w:<14} {' '.join(idx[w])}")
        return
    out, report, warn = resolve(sys.argv[1])
    print("anchors:"); print("\n".join(report) or "  (none)")
    print("warnings:"); print("\n".join("  " + x for x in warn) or "  none")
    print("->", out)


if __name__ == "__main__":
    main()
