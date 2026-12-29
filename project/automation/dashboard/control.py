"""The eyes of the page Work: hardware, the picture being drawn, its scenes and words, what happened, and how long films really take. server.py starts watch() and serves live() at /work.
Changes nothing in the production. Hardware is measured every 5 seconds while somebody looks at the page, else once a minute, and kept for 24 hours in content-ops-tools/hardware.jsonl.
   python automation/dashboard/control.py      prints what the page would show"""
import bisect, collections, ctypes, datetime as dt, io, json, os, re, shutil, subprocess, sys, threading, time
from pathlib import Path
H = Path(__file__).resolve().parent; R = H.parents[1]; sys.path.insert(0, str(H.parent / "town3d")); import night as N, home
T = Path("C:/Studio/tools"); FIN = R / "videos/final"; C1, C2 = R / "channels/channel-01", R / "channels/channel-02"; FPS = 30; HW = T / "hardware.jsonl"; NOWIN = subprocess.CREATE_NO_WINDOW
KEYS = ("gpu", "temp", "vram", "cpu", "ram", "disk", "speed"); FAST = collections.deque(maxlen=720); SLOW = collections.deque(maxlen=1500); TOTAL = {"vram": 8.0, "ram": 16.0, "disk": 2000.0}      # FAST: every 5 s for an hour, SLOW: one a minute for a day
def J(p, d=None):
    try: return json.loads(Path(p).read_text(encoding="utf8"))
    except (OSError, ValueError): return d
# ---------------------------------------------------------------- hardware
class Mem(ctypes.Structure): _fields_ = [("n", ctypes.c_ulong), ("load", ctypes.c_ulong)] + [(k, ctypes.c_ulonglong) for k in ("total", "free", "a", "b", "c", "d", "e")]
CPU = [None]
def cpu():
    """Share of the processor in use since the last call."""
    i, k, u = (ctypes.c_ulonglong() for _ in range(3)); ctypes.windll.kernel32.GetSystemTimes(ctypes.byref(i), ctypes.byref(k), ctypes.byref(u)); now = (i.value, k.value + u.value); old, CPU[0] = CPU[0], now
    return None if not old or now[1] == old[1] else round(100 * (1 - (now[0] - old[0]) / (now[1] - old[1])))
def hardware():
    m = Mem(); m.n = ctypes.sizeof(m); ctypes.windll.kernel32.GlobalMemoryStatusEx(ctypes.byref(m)); d = shutil.disk_usage("C:/"); r = {"cpu": cpu(), "ram": round((m.total - m.free) / 2**30, 1), "disk": round(d.free / 1e9), "gpu": None, "temp": None, "vram": None}; TOTAL.update(ram=round(m.total / 2**30, 1), disk=round(d.total / 1e9))
    try:
        g = subprocess.run(["nvidia-smi", "--query-gpu=utilization.gpu,temperature.gpu,memory.used,memory.total", "--format=csv,noheader,nounits"], capture_output=True, text=True, creationflags=NOWIN, timeout=5).stdout.split(",")
        r.update(gpu=int(g[0]), temp=int(g[1]), vram=round(int(g[2]) / 1024, 1)); TOTAL["vram"] = round(int(g[3]) / 1024, 1)
    except Exception: pass
    return r
# ---------------------------------------------------------------- the story behind a film: scenes, pictures, words
STORY = {}
def story(i):
    """Scenes with their pictures and the words spoken in them, once per film."""
    if i in STORY: return STORY[i]
    c = J(T / f"town3d/{i}_cues.json"); v = J(home.folder(i) / f"assets/voice/{i}.json") or {}
    if not c: return None
    t = [x[0] for x in c["shots"]] + [c["end"]]; W = [w for q in v.get("cues", []) for w in q.get("words", [])]; S = []
    for k in range(len(t) - 1):
        a, b = round(t[k] * FPS), round(t[k + 1] * FPS); S.append({"a": a, "b": max(a + 1, b), "say": " ".join(w["w"] for w in W if t[k] <= w["start"] < t[k + 1])})
    STORY[i] = {"need": int(c["end"] * FPS), "scenes": S, "lines": [{"a": q["start"], "b": q["end"], "text": q["text"], "words": [[w["w"], w["start"], w["end"]] for w in q.get("words", [])]} for q in v.get("cues", [])]}; return STORY[i]
FR = {}
def pictures(i):
    """Numbers of the finished pictures, the newest one and when it came."""
    d = N.RENDERS / i; ns = []; last = (0, None)
    try:
        for f in os.scandir(d):
            if len(f.name) == 10 and f.name[0] == "f" and f.name.endswith(".jpg"): ns.append(int(f.name[1:6]))
    except OSError: return [], None, 0
    ns.sort()
    for n in ns[-12:]:
        try: last = max(last, ((d / f"f{n:05}.jpg").stat().st_mtime, n))
        except OSError: pass
    return ns, last[1], last[0]
def thumb(i, n):
    """A small copy for the row of scenes; the full pictures would be 40 times bigger."""
    from PIL import Image
    k = (i, n)
    if k not in FR:
        if len(FR) > 400: FR.clear()
        im = Image.open(N.RENDERS / i / f"f{n:05}.jpg").convert("RGB"); im.thumbnail((120, 214)); b = io.BytesIO(); im.save(b, "JPEG", quality=78); FR[k] = b.getvalue()
    return FR[k]
def painters():
    """Drawing programs that finished a picture in the last 40 seconds."""
    return sum(1 for k in range(6) if (p := N.LOG.with_name(f"night{k}.out")).exists() and time.time() - p.stat().st_mtime < 40)
# ---------------------------------------------------------------- what is being made right now, step by step
STEPS = [("sound plan", "Music and sounds planned", "Planning music and sounds"), ("wall photos", "Pictures on the walls drawn", "Drawing the pictures on the walls"), ("pictures", "All scenes drawn", "Drawing the scenes"), ("video", "Film put together", "Putting film, voice and music together")]
def tail(p, n):
    try:
        with Path(p).open("rb") as f: f.seek(0, 2); f.seek(max(0, f.tell() - n * 160)); return [l for l in f.read().decode("utf8", "replace").splitlines() if l.strip()][-n:]
    except OSError: return []
def stamp(l): m = re.match(r"(\d\d)-(\d\d) (\d\d):(\d\d) ", l); return dt.datetime(2027 if int(m[1]) < 7 else 2026, *map(int, m.groups())).timestamp() if m else 0
def steps():
    """id -> {step: 'done' or the time it began}, read from the log of the drawing program."""
    Q = {j["name"]: j["id"] for j in J(N.Q, [])}; S = {}
    for l in tail(N.LOG, 90):
        if m := re.search(r"\d\d:\d\d (.+) - (pictures|video|sound plan|wall photos)$", l): S.setdefault(Q.get(m[1], ""), {})[m[2]] = stamp(l)
        elif m := re.search(r"(C01-\d{8}-\d+|x[a-z0-9]{1,30}-\d{3,4}) (pictures|video|sound plan|wall photos) finished in", l): S.setdefault(m[1], {})[m[2]] = "done"
    return S
def chunks(i):
    """A long video is drawn in pieces of eight seconds: the finished ones, and how many there will be."""
    d = T / "renders" / i; L = sorted(d.glob("v[0-9][0-9][0-9].mp4"), key=lambda p: p.stat().st_mtime); dur = (J(d / "plan.json") or {}).get("dur") or 0; return L, -(-int(dur * 30) // 240)
def piece(i):
    """One picture from the newest finished piece."""
    L = chunks(i)[0]
    if not L: return None
    k = (i, L[-1].name)
    if k not in FR: import imageio_ffmpeg; FR[k] = subprocess.run([imageio_ffmpeg.get_ffmpeg_exe(), "-v", "error", "-ss", "4", "-i", str(L[-1]), "-frames:v", "1", "-vf", "scale=1280:-2", "-f", "image2pipe", "-c:v", "mjpeg", "-q:v", "4", "-"], capture_output=True, creationflags=NOWIN, timeout=20).stdout
    return FR[k]
ROOM = [0.0, None]
def room():
    """Gigabytes one finished film really takes, measured on the newest ones."""
    if time.time() - ROOM[0] < 3600 and ROOM[1]: return ROOM[1]
    size = lambda d: sum(f.stat().st_size for f in d.rglob("*") if f.is_file()) / 1e9 if d.is_dir() else 0; B = [h["id"] for h in history()[-4:]]; W = sorted((d for d in FIN.glob("C02W-*") if d.is_dir()), key=lambda d: d.stat().st_mtime)[-3:]
    ROOM[:] = [time.time(), {"town": round(sum(size(FIN / i) + size(N.RENDERS / i) for i in B) / max(1, len(B)), 2), "long": round(sum(size(d) + size(T / "renders" / d.name) for d in W) / max(1, len(W)), 2)}]; return ROOM[1]
# ---------------------------------------------------------------- the speed
SEEN_AT = collections.deque(maxlen=400)      # (time, film, finished pictures)
def speed(i, span=180):
    """Pictures a minute over the last three minutes."""
    L = [x for x in SEEN_AT if x[1] == i and x[0] > time.time() - span and x[2]]      # the painters need a minute to get ready: that isn't slow drawing
    if len(L) < 2 or L[-1][0] - L[0][0] < 20: return None
    return max(0, round((L[-1][2] - L[0][2]) / (L[-1][0] - L[0][0]) * 60, 1))
HIST = [0, None]
def history():
    """Every finished film in the log: pictures, minutes, painters, power. Films drawn in several goes are added up. Before Dec 29 the log didn't say how many pictures were new: a film that looks faster than 105 a minute was partly drawn before, so it doesn't count."""
    p = N.LOG; m0 = p.stat().st_mtime if p.exists() else 0
    if HIST[0] == m0 and HIST[1]: return HIST[1]
    P, V, out = {}, {}, []
    for l in p.read_text(encoding="utf8", errors="replace").splitlines() if p.exists() else []:
        if m := re.search(r"(C01-\d{8}-\d+|x[a-z0-9]{1,30}-\d{3,4}) pictures finished in ([\d.]+) min(?: \((\d+) pictures, power (\d)(?:, (\d) painters)?\))?", l):
            e = P.setdefault(m[1], {"min": 0, "n": 0, "power": None, "painters": None}); e["min"] += float(m[2]); e["n"] += int(m[3] or 0); e["power"] = m[4] and int(m[4]) or e["power"]; e["painters"] = m[5] and int(m[5]) or e["painters"]
        elif m := re.search(r"(C01-\d{8}-\d+|x[a-z0-9]{1,30}-\d{3,4}) video finished in ([\d.]+) min", l):
            i = m[1]; e = P.pop(i, None); V[i] = float(m[2])
            if e and e["min"] > 12: s = story(i); n = e["n"] or (s or {}).get("need") or 0; n and (e["n"] or n / e["min"] < 105) and out.append({"id": i, "at": stamp(l), "n": n, "min": round(e["min"], 1), "video": V[i], "power": e["power"], "painters": e["painters"], "pm": round(n / e["min"], 1)})
    HIST[:] = [m0, out]; return out
def spread(L, k): L = sorted(L); return L[min(len(L) - 1, int(len(L) * k))] if L else None
def pace():
    """How long films really take: the last ten at full power, with the slow and the fast ones, and by day."""
    H_ = [h for h in history() if h["power"] in (None, 4)]; L = H_[-10:]; per = [h["min"] / h["n"] for h in L]; days = collections.OrderedDict()
    for h in H_: days.setdefault(time.strftime("%Y-%m-%d", time.localtime(h["at"] - 4 * 3600)), []).append(h)
    return {"room": room(), "films": len(H_), "fast": spread(per, .1), "mid": spread(per, .5), "slow": spread(per, .9), "video": spread([h["video"] for h in L], .5), "days": [[d, round(sum(h["n"] for h in x) / sum(h["min"] for h in x), 1), len(x)] for d, x in days.items()][-6:], "last": H_[-12:]}
# ---------------------------------------------------------------- what happened
EVENTS = collections.deque(maxlen=160); SAW = {"film": None, "scenes": set(), "mode": None, "games": None}
def event(kind, text, i=None, t=None): EVENTS.append({"t": t or time.time(), "k": kind, "text": text, "id": i})
def notice(names, games):
    """Turns changes into sentences: a scene is done, a new film begins, the owner plays or pauses."""
    S = steps(); i = next((i for i, s in reversed(S.items()) if isinstance(s.get("pictures"), float)), None); m = N.mode(); g = tuple(games or ())
    if SAW["mode"] not in (None, m): event("stone", "You paused the work" if m == "pause" else "The work goes on")
    if games is not None and SAW["games"] is not None and SAW["games"] != g: event("stone", f"{', '.join(g)} is open, the work waits" if g else "The game is closed, the work goes on")
    SAW.update(mode=m, games=g if games is not None else SAW["games"])
    if not i: return
    s = story(i); ns = pictures(i)[0]
    if not s: return
    done = {k for k, x in enumerate(s["scenes"]) if bisect.bisect_left(ns, x["b"]) - bisect.bisect_left(ns, x["a"]) >= min(x["b"], s["need"]) - x["a"]}
    if SAW["film"] == i:
        for k in sorted(done - SAW["scenes"]): event("scene", f"{names(i)}: scene {k + 1} of {len(s['scenes'])} drawn", i)
    SAW.update(film=i, scenes=done)
def milestones(names):
    """The same from the logs: works for the time before this program started, too."""
    out = []; Q = {j["name"]: j["id"] for j in J(N.Q, [])}
    for l in tail(N.LOG, 110):
        t, x = stamp(l), l[12:]
        if m := re.match(r"(C01-\d{8}-\d+|x[a-z0-9]{1,30}-\d{3,4}) (pictures|video) finished in ([\d.]+) min(?: \((\d+))?", x): out.append({"t": t, "k": "stone", "id": m[1], "text": f"{names(m[1])}: " + (f"all scenes drawn in {round(float(m[3]))} minutes" if m[2] == "pictures" else "the film is finished")})
        elif (m := re.match(r"(.+) - pictures$", x)) and m[1] in Q: out.append({"t": t, "k": "stone", "id": Q[m[1]], "text": f"{names(Q[m[1]])}: drawing begins"})
        elif "PROBLEM" in x or "failed" in x: out.append({"t": t, "k": "bad", "id": None, "text": re.sub(r"(C01-\d{8}-\d+|x[a-z0-9]{1,30}-\d{3,4})", lambda m: names(m[1]), x)[:180]})
    for l in tail(T / "voice_shift.log", 40):
        if m := re.search(r"(\S+) ready after ([\d.]+) min", l): k = m[1].replace("_takes", ""); k = f"C02W-{k[1:]}" if re.fullmatch(r"W\d+", k) else k; out.append({"t": stamp(l), "k": "stone", "id": k, "text": f"{names(k)}: voice recorded"})
    for l in tail(T / "film_shift.log", 40):
        if m := re.search(r"\b(W\d+)\b.* drawn in (\d+) min", l): k = f"C02W-{m[1][1:]}"; out.append({"t": stamp(l), "k": "stone", "id": k, "text": f"{names(k)}: drawn in {m[2]} minutes"})
        elif "PROBLEM" in l: out.append({"t": stamp(l), "k": "bad", "id": None, "text": l[12:][:180]})
    for e in (J(T / "autopilot.json") or {}).get("log", [])[-30:]: out.append({"t": e["t"], "k": "stone", "id": e.get("id"), "text": e["text"]})
    return out
# ---------------------------------------------------------------- the watcher and the answer for the page
STATE = {"last": 0.0}
def watch(seen, names, games):
    try:
        for l in HW.read_text().splitlines()[-1440:]: x = json.loads(l); SLOW.append(x) if x[0] > time.time() - 86400 else None
    except (OSError, ValueError): pass
    try: pace()                                                            # once ahead, so that the first look at the page is quick
    except Exception: pass
    k = 0
    while True:
        busy = time.time() - seen() < 25
        try:
            h = hardware(); S = steps(); i = next((i for i, s in reversed(S.items()) if isinstance(s.get("pictures"), float)), None)
            if i: SEEN_AT.append((time.time(), i, len(pictures(i)[0])))
            h["speed"] = speed(i) if i else 0; row = [round(time.time())] + [h[q] for q in KEYS]; FAST.append(row); notice(names, games())
            if row[0] - STATE["last"] >= 58:
                STATE["last"] = row[0]; SLOW.append(row); k += 1
                with HW.open("a") as f: f.write(json.dumps(row) + "\n")
                if k % 400 == 0: L = HW.read_text().splitlines()[-1500:]; HW.write_text("\n".join(L) + "\n")
        except Exception as e: print("control", type(e).__name__, e, file=sys.stderr, flush=True)
        time.sleep(5 if busy else 60)
def film(i, S):
    """Everything about the film on the drawing table."""
    s = story(i); st = S.get(i, {}); now = next((k for k, *_ in reversed(STEPS) if isinstance(st.get(k), float)), None); o = {"id": i, "kind": "town", "fps": FPS, "step": now, "steps": [{"text": d if st.get(k) == "done" else g, "state": "done" if st.get(k) == "done" else "now" if k == now else "next"} for k, d, g in STEPS]}
    if not s: return o
    ns, n, t = pictures(i); a, b = 0, 0; sc = []
    for k, x in enumerate(s["scenes"]):
        e = min(x["b"], s["need"]); lo, hi = bisect.bisect_left(ns, x["a"]), bisect.bisect_left(ns, e); sc.append({"a": x["a"], "b": e, "done": hi - lo, "say": x["say"], "pic": ns[(lo + hi) // 2] if hi > lo else None})
    for q in o["steps"]:
        if q["text"] == STEPS[2][2] and now == "pictures": q["part"] = [len(ns), s["need"]]
    v = speed(i); P = pace(); left = s["need"] - len(ns); usual = P["mid"] or .014; trust = min(1, len(ns) / 500) if v else 0; mid = left * (trust / v + (1 - trust) * usual if trust else usual) if left > 0 else 0      # early on, earlier films say more than the first pictures
    vm = P["video"] or 4.5; run = (time.time() - st["video"]) / 60 if isinstance(st.get("video"), float) else 0; o.update(need=s["need"], done=len(ns), newest=n, at=t, scenes=sc, lines=s["lines"], speed=v, painters=painters() if now == "pictures" else 0, minutes=round(mid + (max(.5, vm - run) if now != "done" else 0), 1), began=st["pictures"] if isinstance(st.get("pictures"), float) else None); return o
def live(names, long_now=None):
    S = steps(); go = [i for i, s in S.items() if i and any(isinstance(s.get(k), float) for k, *_ in STEPS) and not (FIN / i / f"{i}.mp4").exists()] if N.owner() else []; main = next((i for i in go[::-1] if isinstance(S[i].get("pictures"), float)), go[-1] if go else None); out = {"now": time.time() * 1000, "film": film(main, S) if main else None, "also": [{"id": i, "step": next(g for k, d, g in STEPS if isinstance(S[i].get(k), float))} for i in go if i != main]}
    if not main and long_now: L, n = chunks(long_now); out["film"] = {"id": long_now, "kind": "long", "done": len(L), "need": n or None, "at": L[-1].stat().st_mtime if L else 0, "steps": []}
    ev = sorted({(round(e["t"]), e["text"]): e for e in [*milestones(names), *EVENTS]}.values(), key=lambda e: -e["t"])[:90]; out.update(events=ev, hw=[list(x) for x in FAST][-180:], total=TOTAL, keys=KEYS); return out
def long_history(): return {"rows": [list(x) for x in SLOW], "keys": KEYS, "total": TOTAL, "pace": pace()}
if __name__ == "__main__":
    nm = lambda i: i; [FAST.append([round(time.time())] + [hardware().get(q) for q in KEYS]) or time.sleep(1) for _ in range(2)]; r = live(nm); f = r["film"]; print({k: v for k, v in (f or {}).items() if k not in ("scenes", "lines")}); print([(k + 1, x["done"], x["b"] - x["a"], x["say"][:30]) for k, x in enumerate((f or {}).get("scenes", []))][-6:]); print(r["hw"][-1], TOTAL, r["also"]); [print(time.strftime("%H:%M", time.localtime(e["t"])), e["k"], e["text"][:90]) for e in r["events"][:14]]; p = pace(); print({k: v for k, v in p.items() if k != "last"})
