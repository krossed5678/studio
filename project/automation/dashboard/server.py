"""The Studio: one page for everything on both channels. Only on this computer: http://localhost:8795
   python automation/dashboard/server.py        (or double-click "Studio.bat" in MOney Maker, or start "studio" from .claude/launch.json)
It reads the plans, logs and folders that are there anyway. It can change these things:
  /mode   the work switch  C:/Studio/tools/work_mode.json: mode full or pause, power 1 (light) to 4 (full power); night.py, voice_shift.py and film_shift.py obey it
  /connect  starts one Google sign-in for the owner (accounts.py), or takes the key of Buffer (Instagram) or Zernio (TikTok); /account forgets an account that was added here
  /social switches posting on TikTok or Instagram on or off (automation/tiktok/tt.py, automation/instagram/ig_post.py)
  /catchup brings every account up to date in one go: YouTube, then TikTok, then Instagram; "older" also plans Shorts an account never had, one a day at noon
  /inbox  keeps an answer the owner brought back from ChatGPT in automation/dashboard/inbox/ and tells Claude with a note
  /first  moves a video to the front of the recording list and the drawing list
  /start  starts one of the three work programs when it isn't running (each one refuses a second copy by itself)
  /note   writes the owner's notes into automation/dashboard/notes.json; Claude reads them on every round and writes "done" and "answer"
  /auto   switches the scheduler on or off, or lets it look now (autopilot.py: it uploads and completes our own approved videos)
  /stats  asks YouTube for new numbers now (stats.py, reading only)
  /channel  the added channels (automation/channels): a new one, the talk with Claude, Codex or Antigravity about it, its profile, its voice, "Looks good" for a finished video"""
import collections, json, os, re, subprocess, sys, threading, time, datetime as dt
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
R = Path(__file__).resolve().parents[2]; H = Path(__file__).resolve().parent; sys.path[:0] = [str(R / "automation/town3d"), str(R / "automation/channels"), str(H)]; PORT = int(os.environ.get("STUDIO_PORT", 8795))
import night as N, prompts, control as K, home, shelf, describe as AI
T = N.TOOLS; C1 = R / "channels/channel-01"; C2 = R / "channels/channel-02"; FIN = R / "videos/final"; NOTES = H / "notes.json"; PICS = H / "pictures"; VQ = T / "voice_queue.txt"; STATS = T / "dashboard_stats.json"
NOWIN = subprocess.CREATE_NO_WINDOW | subprocess.BELOW_NORMAL_PRIORITY_CLASS; WI = R / "automation/choice/whatif"; LOCK = threading.Lock(); SEEN = [0.0]; MACHINE = {}; CACHE = {}
def J(p, d=None):
    """A JSON file, read again only when it changed. A half-written file gives the last good version."""
    p = Path(p)
    try: m = p.stat().st_mtime_ns
    except OSError: return d
    if CACHE.get(p, (0,))[0] != m:
        try: CACHE[p] = (m, json.loads(p.read_text(encoding="utf8")))
        except (OSError, ValueError): return CACHE.get(p, (0, d))[1]
    return CACHE[p][1]
def text(p): 
    try: return Path(p).read_text(encoding="utf8")
    except OSError: return ""
def tail(p, n=400): return text(p).splitlines()[-n:]
def save(p, s): t = p.with_name(p.name + f".tmp{os.getpid()}"); t.write_text(s, encoding="utf8"); os.replace(t, p)
def ny(s): return dt.datetime.fromisoformat(s.replace(" ", "T")).replace(tzinfo=dt.timezone(dt.timedelta(hours=-5))).timestamp()
def z(s): return dt.datetime.fromisoformat(s.replace("Z", "+00:00")).timestamp()
# ---------------------------------------------------------------- every video
FULL = {}
def frames(i, need):
    d = N.RENDERS / i
    if FULL.get(i, (0,))[0] >= need > 0: return FULL[i]
    n = 0; last = 0; name = None
    if d.exists():
        for f in os.scandir(d):
            if re.fullmatch(r"f\d{5}\.jpg", f.name):
                n += 1; m = f.stat().st_mtime
                if m > last: last, name = m, f.name
    r = (n, last, name)
    if n >= need > 0: FULL[i] = r
    return r
def words(p): return len(text(p).split())
def blank(i, kind, at, title, name, no): return {"id": i, "kind": kind, "at": round(at * 1000), "title": title, "name": name, "no": no, "voice": False, "film": False, "brand": "c1" if kind == "town" else "c2", "yt": None, "ig": None, "igAt": False, "igOut": False, "fail": None, "words": 0}
KEEP = [0.0, []]; POOL = []
def items():
    """All videos, sorted by date. Read again at most every 3 seconds."""
    if time.time() - KEEP[0] > 3: KEEP[1] = read(); KEEP[0] = time.time()
    return [dict(b) for b in KEEP[1]]
def shelves(L, q):
    """The videos of the added channels (channels/xname), from the first text to the finished film."""
    say = J(T / "shelves.json", {}) or {}
    for b in shelf.names():
        p = J(shelf.CH / b / "channel.json", {}) or {}; plan = {v["ep"]: v for v in (J(shelf.CH / b / "posting/plan.json", {}) or {}).get("videos", [])}; st = {f.stem: J(f, {}) or {} for f in (shelf.CH / b / "stories").glob(f"{b}-*.json")}; P = p.get("profile") or {}; free = {k: shelf.slots(P, k, time.time() + 3600, [z(v["publishAt"]) for v in plan.values()]) for k in ("short", "long")}
        for i in sorted({*plan, *st}):
            v, s = plan.get(i, {}), st.get(i, {}); kind = v.get("kind") or ("long" if s.get("kind") == "long" else "short"); g = v.get("instagram") or {}
            if v.get("gone"): continue
            at = z(v["publishAt"]) if v else ((say.get("plan") or {}).get(i) or {}).get("at", 0) / 1000 or next(free[kind], time.time() + 7 * 86400); t = v.get("title") or s.get("title") or i; f = shelf.film(i); vo = shelf.CH / b / f"assets/voice/{i}.json"
            x = blank(i, kind, at, t, re.sub(r"\s*#\w+", "", t).strip(), f"No. {int(i.rsplit('-', 1)[1])}"); x.update(brand=b, series=p.get("name"), yt=v.get("videoId"), text=v.get("description") or s.get("description"), comment=v.get("comment") or s.get("first_comment"), poll=v.get("poll") or s.get("poll"), film=bool(f), voice=bool(f) or vo.exists(), words=words(shelf.CH / b / f"spoken/{i}.txt"), ig=g.get("url"), igOut=bool(g.get("url")), fail=(q.get(i) or {}).get("failed"), ask=bool(v and not v.get("approved")), to=P.get("platforms") or [])
            if not f and i in q: cue = J(T / f"town3d/{i}_cues.json"); x["need"] = int((cue["end"] if cue else (J(vo) or {}).get("duration_s") or x["words"] / 200 * 60) * 30); x["done"] = min(frames(i, x["need"])[0], x["need"])
            L[i] = x
def read():
    L = {}; now = time.time(); q = {j["id"]: j for j in J(N.Q, [])}; stats = J(STATS, {}) or {}; ST = stats.get("videos", {})
    # Town Tales: what is uploaded, then the finished texts in the slots after it (9 AM and 4 PM)
    pk = J(C1 / "posting/youtube_new_stories.json", {}).get("videos", []); ig = {p["ep"]: p for p in J(C1 / "posting/instagram_new_stories.json", {}).get("posts", [])}; last = 0
    for v in pk:
        at = z(v["publishAt"]); last = max(last, at); b = blank(v["ep"], "town", at, v["title"], (q.get(v["ep"]) or {}).get("name") or v["title"], f"Rule {int(v['ep'][-2:]) - 50}"); b.update(yt=v.get("videoId"), text=v["description"], comment=v.get("first_comment")); L[v["ep"]] = b
    t = dt.datetime.fromtimestamp(last, dt.timezone(dt.timedelta(hours=-5)))
    for s in (J(C1 / "posting/new_stories_2026-12-28.json", []) + J(C1 / "posting/new_stories_2027-01.json", [])):
        if s["id"] in L: continue
        t = t.replace(hour=16) if t.hour == 9 else (t + dt.timedelta(days=1)).replace(hour=9); n = int(s["id"].split("-")[2])
        b = blank(s["id"], "town", t.timestamp(), s["title"], s["name"], f"Rule {n - 50}"); b.update(text=s["description"], comment=s.get("first_comment")); L[s["id"]] = b
    for i, b in list(L.items()):
        v = C1 / f"assets/voice/{i}.json"; f = FIN / i / f"{i}.mp4"; b["voice"] = '"words"' in text(v)[:600] if v.exists() else False; b["film"] = f.exists() and f.stat().st_size > 5e6; b["fail"] = (q.get(i) or {}).get("failed"); b["words"] = words(C1 / f"spoken/{i}.txt")
        g = ig.get(i)
        if g: b.update(ig=g.get("url"), igOut=bool(g.get("posted")), igAt=bool(g.get("scheduledIn")), igTime=f"{g['postOn']} {g['postAt']}" if g.get("postAt") else None)
        if not b["film"]:
            cue = J(T / f"town3d/{i}_cues.json"); sec = cue["end"] if cue else (J(v) or {}).get("duration_s") or b["words"] / 255 * 60; b["need"] = int(sec * 30); b["done"] = min(frames(i, b["need"])[0], b["need"])
    # Choice Shorts
    pk = {v["ep"]: v for v in J(C2 / "posting/youtube_choice.json", {}).get("videos", [])}; plan = J(C2 / "gemini/series/plan_2027-01.json", {}); sch = J(C2 / "posting/instagram_scheduled.json", {}).get("scheduled", {}); SER = J(C2 / "series.json", {})
    for i in sorted({*(e for e, v in pk.items() if v.get("videoId") and not v.get("gone")), *plan}):
        c = J(C2 / f"gemini/ideas/{i}.json", {}); v = pk.get(i, {}); p = plan.get(i, {}); at = z(v["publishAt"]) if v.get("videoId") else ny(p["airs"]); s = c.get("series") or p.get("series"); S = SER.get(s, {})
        b = blank(i, "short", at, c.get("title") or p.get("title") or v.get("title"), c.get("title") or v.get("title"), f"{S.get('short') or s} {c.get('number') or p.get('number') or ''}"); ch = c.get("choice") or {}
        b.update(series=S.get("name") or s, yt=v.get("videoId"), text=c.get("description") or v.get("description"), comment=c.get("pinned"), poll=[ch["a"], ch["b"]] if ch.get("a") and c.get("animated") else None, before=p.get("vote_before")); vo = C2 / "assets/voice"
        b["voice"] = all((vo / f"{i}_{w}.wav").exists() and '"voice"' in text(vo / f"{i}_{w}.json")[:300] and "guess" not in text(vo / f"{i}_{w}.json")[:300] for w in p["cuts"]) if p else True
        f = FIN / i / f"{i}.mp4"; b["film"] = f.exists(); b["words"] = words(C2 / f"scripts/{i}_takes.txt"); g = {} if (v.get("instagram") or {}).get("gone") else v.get("instagram") or {}; b.update(ig=g.get("url"), igOut=bool(g.get("url") or g.get("posted")), igAt=i in sch, igTime=sch.get(i)); L[i] = b
    # long videos
    done = set()
    for v in J(C2 / "posting/youtube_choice_long.json", {}).get("videos", []):
        i = v["ep"]; done.add(i); b = blank(i, "long", z(v["publishAt"]), v["title"], v["title"], "Your Life as" if i[3] == "L" else f"What if {int(i[-2:])}"); b.update(yt=v.get("videoId"), text=v["description"].split("\n\n0:00")[0], voice=True, film=(FIN / i / f"{i}.mp4").exists(), comment=(J(C2 / f"posting/{i}.json", {}) or {}).get("first_comment")); L[i] = b
    for n in range(21, 35):
        i = f"C02W-{n}"; w = f"W{n}"
        if i in done or not (WI / f"episodes/{w}.js").exists() or not C2.exists(): continue
        t0 = re.search(r'title: "((?:[^"\\]|\\.)*)"', text(WI / f"episodes/{w}.js")[:600]); D = re.search(rf'"{w}": \("((?:[^"\\]|\\.)*)", "((?:[^"\\]|\\.)*)"', text(WI / "pack.py")); b = blank(i, "long", ny(f"2027-01-{n - 4:02} 16:00"), t0[1] if t0 else w, t0[1] if t0 else w, f"What if {n}")
        vj = C2 / f"assets/voice/whatif/{w}.json"; f = FIN / i / f"{i}.mp4"; b.update(text=D and D[1], comment=D and D[2], voice=vj.exists() and vj.stat().st_mtime > (WI / f"episodes/{w}.js").stat().st_mtime, film=f.exists(), words=1200); L[i] = b
    shelves(L, q)
    for i, q in ((J(T / "autopilot.json", {}) or {}).get("plan") or {}).items():
        if i in L and not L[i]["yt"]: L[i]["at"] = q["at"]
    TT = J(R / "channels/tiktok_posts.json", {}) or {}; TN = (J(R / "channels/tiktok_numbers.json", {}) or {}).get("videos", {}); auto_ig = {a["brand"] for a in (J(ACC, {}) or {}).get("accounts", []) if a["platform"] == "instagram" and a.get("buffer") and a.get("ok")} if social("instagram") else set()
    IL = J(R / "channels/instagram_posts.json", {}) or {}; CU = J(CATCH, {}) or {}
    act = active(); IG = (J(R / "channels/instagram_numbers.json", {}) or {}).get("reels", {})
    for b in L.values():
        i = b["id"]; at = b["at"] / 1000; s = ST.get(b["yt"]) if b["yt"] else None; b["stats"] = s if s and s["public"] else None; b["pic"] = (PICS / f"{i}.jpg").exists() or bool(b.get("done"))
        b["igs"] = IG.get(i); t = b.pop("igTime", None); b["half"] = None; b["tt"] = {k: v for k, v in TT.get(i, {}).items() if k in ("state", "url", "at", "error")} or None; b["tts"] = TN.get(i)
        b["igp"] = bool(b["igAt"] or b["igOut"] or (IL.get(i) or {}).get("state") in ("sending", "scheduled", "out")); b["late"] = {q: e[i]["at"] * 1000 for q, e in CU.items() if i in e} or None      # igp: really planned or up there, not just expected
        if b["kind"] != "long" and b["yt"] and at > now and b["brand"] in auto_ig and "instagram" in b.get("to", ("instagram",)): b["igAt"] = True      # posted by itself at its time
        if b["kind"] != "long" and b["film"] and "to" not in b:            # every Short belongs on both, at the same time
            b["half"] = "youtube" if not b["yt"] and (b["igAt"] or b["igOut"]) else "instagram" if b["yt"] and not (b["igAt"] or b["igOut"]) else "time" if t and b["yt"] and at > now and abs(ny(t) - at) > 60 else None
        b["now"] = act.get(i); b["state"] = "problem" if b["fail"] or at < now - 900 and not b["yt"] and "youtube" in b.get("to", ("youtube",)) else "out" if at <= now else "scheduled" if b["yt"] else "making" if b["now"] else "ready" if b["film"] else "voiced" if b["voice"] else "written"
    u = (J(T / "horizon.json", {}) or {}).get("until"); end = ny(u + " 23:59") if u else 0; POOL[:] = sorted((b for b in L.values() if u and b["at"] / 1000 > end and not b["yt"] and not b["film"] and not b["now"] and b["brand"] in ("c1", "c2")), key=lambda b: b["at"]); wait = {b["id"] for b in POOL}      # beyond the two weeks: waits for the Friday review
    return sorted((b for b in L.values() if b["id"] not in wait), key=lambda b: b["at"])
# ---------------------------------------------------------------- the three work programs
def alive(name):
    import msvcrt
    f = N.LOG.with_name(name)
    if not f.exists(): return False
    try:
        with f.open("a+b") as h: h.seek(0); msvcrt.locking(h.fileno(), msvcrt.LK_NBLCK, 1); h.seek(0); msvcrt.locking(h.fileno(), msvcrt.LK_UNLCK, 1)
        return False
    except OSError: return True
VLOG, BLOG, WLOG = T / "voice_shift.log", N.LOG, T / "film_shift.log"
def key(s): s = Path(s).stem; return f"C02W-{s[1:]}" if re.fullmatch(r"W\d+", s) else s.replace("_takes", "")
def stamp(l): m = re.match(r"(\d\d)-(\d\d) (\d\d):(\d\d) ", l); return dt.datetime(2027 if m[1] == "01" else 2026, *map(int, m.groups())).timestamp() if m else 0
def active():
    a = {}
    if alive("voice_shift.mutex"):
        l = next((x for x in tail(VLOG, 30)[::-1] if " ready " not in x or re.search(r" W\d+ ready", x)), "")
        if " recording " in l and N.voices(): a.update({key(x): "voice" for x in l.split(" recording ")[1].split()})
    if alive("night.mutex"):
        go = {}; Q = J(N.Q, [])                             # the pictures of one story and the video of the one before it overlap: every step that began and hasn't finished counts
        for l in tail(BLOG, 60):
            if m := re.search(r"\d\d:\d\d (.+) - (pictures|video|sound plan|wall photos)$", l): go[next((j["id"] for j in Q if j["name"] == m[1]), ""), m[2]] = 1
            elif m := re.search(r"(C01-\d{8}-\d+|x[a-z0-9]{1,30}-\d{3,4}) (pictures|video|sound plan|wall photos) finished", l): go.pop((m[1], m[2]), None)
            elif re.search(r"\d\d:\d\d (waiting|stopped|PROBLEM|night shift)", l): go = {}
        a.update({i: "film" for i, _ in go if i})
    if alive("film_shift.mutex") and WI_NOW[0]: a[WI_NOW[0]] = "film"
    return a
WI_NOW = [None]
def workers():
    m = N.mode(); g = MACHINE.get("games") or []; q = [l.strip() for l in text(VQ).splitlines() if l.strip()]; its = {b["id"]: b for b in items()}; out = []
    def line(name, log, mutex, job): on = alive(mutex); l = [x for x in tail(log, 30) if job != "voice" or " ready " not in x][-1:]; return {"key": job, "name": name, "on": on, "last": l[0][12:] if l else "", "since": stamp(l[0]) * 1000 if l else 0}
    v = line("Voices", VLOG, "voice_shift.mutex", "voice"); f = line("Town drawing", BLOG, "night.mutex", "town"); w = line("What if drawing", WLOG, "film_shift.mutex", "whatif")
    open_v = [key(p) for p in q if key(p) in its and not its[key(p)]["voice"]]; v.update(total=len(q), left=len(open_v), items=[i for i, x in active().items() if x == "voice"])
    fb = [j["id"] for j in J(N.Q, []) if j["id"] in its and not its[j["id"]]["film"]]; f.update(total=sum(j["id"] in its for j in J(N.Q, [])), left=len(fb), items=[i for i, x in active().items() if x == "film" and (i[0] == "x" or i[2] == "1")]); fw = [i for i in its if i[3] == "W" and not its[i]["film"]]; w.update(total=sum(i[3] == "W" for i in its), left=len(fw), items=[i for i, x in active().items() if x == "film" and i[3] == "W"])
    for x in (v, f, w):
        x["state"] = "off" if not x["on"] and x["left"] else "done" if not x["left"] else "paused" if m == "pause" else "game" if g else "working" if x["items"] else "waiting"
        x["why"] = {"off": "This program isn't running. Start it here, or tell your AI.", "done": "Everything is finished.", "paused": "You paused the work.", "game": f"Waits until you close {', '.join(g)}."}.get(x["state"])
    if f["state"] == "waiting": f["why"] = "Waits until the voices are recorded: both together don't fit on the graphics card." if v["state"] == "working" else "Draws at night, from 10:30 PM to 9 AM." if m == "night" and not N.night() else "Waits for the next recorded voice."
    if w["state"] == "waiting": w["why"] = "Its turn comes after the Town stories."
    return [v, f, w], open_v, fb, fw
SPEED = {1: .32, 2: .6, 3: .95, 4: 1}; WSPEED = {1: .35, 2: .5, 3: .8, 4: 1}      # how fast each power level draws, compared to full power: Town measured Dec 29, the What ifs estimated from the number of browsers
def rates():
    """Minutes per word for voices and pictures per second for drawing, taken from the last logs; before that the numbers measured on Dec 28."""
    r = [(words(C2 / f"scripts/{m[1]}.txt") or words(C1 / f"spoken/{m[1]}.txt"), int(m[2]) / 60) for l in tail(VLOG.with_suffix(".out"), 4000) if (m := re.match(r"(\S+)\.wav .*\((\d+)s\)\s*$", l))][-12:]
    a = sum(x[1] for x in r) / max(1, sum(x[0] for x in r)) if r else .0125
    F = [float(m[1]) * .87 if not m[2] else float(m[1]) / int(m[2]) * 3300 * SPEED[int(m[3])] for l in tail(BLOG, 160) if (m := re.search(r"C01-20261228-\d+ pictures finished in ([\d.]+) min(?: \((\d+) pictures, power (\d)(?:, \d painters)?\))?", l)) and float(m[1]) > 12 and int(m[2] or 999) > 400][-6:]
    W = [int(m[1]) * WSPEED[int(m[2] or 4)] for l in tail(WLOG, 200) if (m := re.search(r"drawn in (\d+) min(?: \(power (\d)\))?", l)) and int(m[1]) > 4][-5:]
    return {"speed": SPEED, "whatifSpeed": WSPEED, "voice": a, "each": .9, "measured": len(r), "film": sorted(F)[len(F) // 2] if F else 30, "filmMeasured": len(F), "whatif": sum(W) / len(W) if W else 15}
FEED = collections.deque(maxlen=240)      # the newest lines of all programs, for "Raw output" on the page Work
OUTS = {"voice": VLOG.with_suffix(".out"), "voice log": VLOG, "town log": BLOG, "what if log": WLOG, "what if": WLOG.with_suffix(".out"), "finish": N.LOG.with_name("night-finish.out"), **{f"draw {k + 1}": N.LOG.with_name(f"night{k}.out") for k in range(6)}}
NOISE = re.compile(r"sox|eos_token|lowest per-line|^nothing|flash-attn|pad_token|Fetching|\*{4}|double-check|path variables|do not have SoX|operable program|^\W*$|COLOURS|Warning|warn\(|Read blend|Blender \d|Blender quit|\[download|it/s\]", re.I)
def plain(src, l):
    """One line of raw output in words a person can read, or None when it says nothing."""
    l = re.sub(r"\x1b\[[0-9;]*m", "", l).strip()
    if not l or NOISE.search(l): return None
    nm = lambda i: next((f"{b['no']}, {b['name']}" for b in KEEP[1] if b["id"] == i), i)
    if m := re.match(r"SAID (\S+?)(?:_takes)? (\d+)/(\d+) (.*)", l): return f"{nm(m[1])}: sentence {m[2]} of {m[3]} recorded: \"{m[4]}\""
    if m := re.match(r"(\S+?)(?:_takes)?\.wav\s+([\d.]+)s .*\((\d+)s\)", l): return f"{nm(m[1])}: recording finished, {m[2]} seconds long, took {m[3]} seconds"
    if m := re.match(r"(C0\d-\d+-\d+)(\S*)\.json: word timings", l): return f"{nm(m[1])}: every word has its exact time{' (' + m[2].strip('_').replace('_', ' ') + ')' if m[2] else ''}"
    if m := re.match(r"(C0\d-\d+-\d+)_(\S+) \d+ lines ([\d.]+) s", l): return f"{nm(m[1])}: version \"{m[2].replace('_pick', '')}\"{' without vote bars' if '_pick' in m[2] else ''} cut, {m[3]} seconds long"
    if m := re.search(r" recording (.+)", l): return "Recording now: " + "; ".join(nm(key(x)) for x in m[1].split())
    if m := re.search(r"Saved: '.*?(C01-\d+-\d+)[\\/]f(\d+)\.jpg", l): return f"{nm(m[1])}: picture {int(m[2]) + 1} drawn"
    if "render" in l and "|" in l or re.match(r"\d\d:\d\d\.\d+ ", l): return None
    l = re.sub(r"^\d\d-\d\d \d\d:\d\d ", "", l); l = re.sub(r"(C0\d-\d{8}-\d+)(?:_takes)?", lambda m: nm(m[1]), l)
    return l.replace("game open: paused in the dashboard", "paused in the Studio")[:220]
def follow():
    at = {}
    for k, p in OUTS.items():
        at[k] = p.stat().st_size if p.exists() else 0
        if "log" in k: [FEED.append((stamp(l) or time.time(), k.replace(" log", ""), t)) for l in tail(p, 6) if (t := plain(k, l))]
    L = sorted(FEED); FEED.clear(); FEED.extend(L)
    while True:
        time.sleep(1.2)
        for k, p in OUTS.items():
            try: n = p.stat().st_size
            except OSError: continue
            if n < at[k]: at[k] = 0
            if n == at[k]: continue
            with p.open("rb") as h: h.seek(at[k]); raw = h.read(min(n - at[k], 200000))
            cut = max(raw.rfind(b"\n"), raw.rfind(b"\r")) + 1
            if not cut: continue
            at[k] += cut
            for l in re.split(r"[\r\n]+", raw[:cut].decode("utf8", "replace")):
                try: t = plain(k, l)
                except Exception: t = None
                if t and not (FEED and FEED[-1][2] == t): FEED.append((time.time(), k.replace(" log", ""), t))
def called(i): return next((f"{b['no']}, {b['name']}" for b in KEEP[1] if b["id"] == i), i)
def machine():
    while True:
        if time.time() - SEEN[0] < 25:
            try: MACHINE["games"] = sorted(x.rsplit(".", 1)[0].replace("-win64-shipping", "").capitalize() for x in N.names() & N.GAMES)
            except Exception: MACHINE["games"] = []
            a = K.FAST[-1] if K.FAST else [0, None, None]; MACHINE.update(load=a[1], temp=a[2], at=time.time())
            l = (tail(WLOG, 1) or [""])[0]; WI_NOW[0] = None
            if alive("film_shift.mutex") and "waiting" not in l and "on duty" not in l and "stopped" not in l and "finished" not in l:
                try: WI_NOW[0] = next((f"C02W-{n}" for n in range(21, 35) if (C2 / f"assets/voice/whatif/W{n}.json").exists() and not (FIN / f"C02W-{n}/C02W-{n}.mp4").exists()), None)
                except OSError: pass
            if time.time() - (J(STATS, {}) or {}).get("time", 0) > 600: stats()
        time.sleep(5)
SWITCH = T / "autopilot_switch.json"; AUTO = {"last": 0.0, "running": False}
def auto(go=None):
    """One round of the scheduler, in the background."""
    if AUTO["running"]: return False
    AUTO.update(running=True, last=time.time()); on = bool((J(SWITCH, {}) or {}).get("on")) if go is None else go
    def work():
        try:
            if on and N.mode() != "pause":                       # a work program that died starts again by itself
                for w in workers()[0]:
                    if w["state"] == "off": post("/start", {"job": w["key"]})
            for f in ([H / "autopilot.py"] if C1.exists() else []) + [R / "automation/channels/post.py"]:      # first our two first channels, then the added ones
                subprocess.run([str(T / "yt-venv/Scripts/python.exe"), str(f), *(["--go"] if on else [])], cwd=R, env={**os.environ, "PYTHONIOENCODING": "utf8"}, creationflags=NOWIN, stdin=subprocess.DEVNULL, stdout=open(T / f"{f.stem}.out", "w", encoding="utf8"), stderr=subprocess.STDOUT, timeout=5400)
        except Exception as e: print("autopilot", e, file=open(T / "autopilot.out", "a", encoding="utf8"))
        AUTO["running"] = False
    threading.Thread(target=work, daemon=True).start(); return True
LASTRUN = {}
def rounds():
    """Every 10 minutes, whether somebody looks at the page or not."""
    time.sleep(20)
    while True:
        if time.time() - AUTO["last"] > 600:
            auto()
            try: subprocess.run([sys.executable, str(H / "pictures.py")], cwd=R, creationflags=NOWIN, stdin=subprocess.DEVNULL, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, timeout=180)      # preview pictures for new films and covers
            except Exception: pass
        if time.time() - ((J(ACC, {}) or {}).get("time") or 0) > 1800: accounts_check()
        if time.time() - (J(STATS, {}) or {}).get("time", 0) > 1800: stats()       # YouTube's numbers stay fresh even when nobody looks at the page
        for q, every in (("tiktok", 600), ("instagram", 300)):
            if time.time() - LASTRUN.get(q, 0) > every: LASTRUN[q] = time.time(); social_run(q)
        time.sleep(15)
BUSY = [0.0]
def stats():
    if time.time() - BUSY[0] < 60: return False
    BUSY[0] = time.time(); now = BUSY[0] * 1000; p = {b["yt"]: b["poll"] for b in items() if b.get("poll") and b["yt"] and b["at"] < now < b["at"] + 345600e3}
    def go():
        try: subprocess.run([str(T / "yt-venv/Scripts/python.exe"), str(H / "stats.py")], input=json.dumps(p), text=True, capture_output=True, cwd=R, creationflags=NOWIN, timeout=90)
        except Exception: pass
    threading.Thread(target=go, daemon=True).start(); return True
def social(p): return bool((J(T / f"{p}_switch.json", {}) or {}).get("on"))
RUN = {}
def ready(p): return (T / f"secrets/{'zernio' if p == 'tiktok' else 'buffer'}_key.json").exists()
def social_do(p, *more):
    try: subprocess.run([PY, {"tiktok": "automation/tiktok/tt.py", "instagram": "automation/instagram/ig_post.py"}[p], *(["--go"] if social(p) else []), *more], cwd=R, env=ENV8, creationflags=NOWIN, stdin=subprocess.DEVNULL, stdout=open(T / f"{p}.out", "w", encoding="utf8"), stderr=subprocess.STDOUT, timeout=7200)
    except Exception: pass
def social_run(p, *more):
    """One round of posting on TikTok or Instagram, in the background. Uploads can take minutes, so each has its own thread."""
    if RUN.get(p) or not ready(p): return False
    RUN[p] = True
    def go(): social_do(p, *more); RUN[p] = False
    threading.Thread(target=go, daemon=True).start(); return True
# ---------------------------------------------------------------- catch up: every account gets what the others have
CATCH = R / "channels/catchup.json"; CAUGHT = {"running": False, "step": None, "time": 0, "say": []}
def older(L=None):
    """Shorts that are out on YouTube, but that TikTok or Instagram never got. A vote that is over stays away: nobody could take part any more. Long videos are for YouTube only."""
    L = L or items(); A = {(a["platform"], a["brand"]) for a in (J(ACC, {}) or {}).get("accounts", []) if a.get("ok")}; out = {}; now = time.time() * 1000
    for q in ("tiktok", "instagram"):
        N_ = [b for b in L if b["kind"] != "long" and b["at"] < now - 3600e3 and b["yt"] and b["stats"] and (q, b["brand"]) in A and q in b.get("to", (q,)) and not (b["tt"] if q == "tiktok" else b["igp"]) and not (b["late"] or {}).get(q)]
        out[q] = {"ids": [b["id"] for b in sorted(N_, key=lambda b: -(b["stats"]["views"] + ((b["igs"] or {}).get("views") or 0))) if not b.get("poll")] if social(q) else [], "over": [b["id"] for b in N_ if b.get("poll")]}
    return out
def plan_older():
    """One a day at noon on each account, the best ones first."""
    d = J(CATCH, {}) or {}; n = 0
    for q, o in older().items():
        for k in {home.brand(i) for i in o["ids"]}:
            used = {e["day"] for i, e in d.get(q, {}).items() if home.brand(i) == k}; day = dt.datetime.now(dt.timezone(dt.timedelta(hours=-5))).date()
            for i in (i for i in o["ids"] if home.brand(i) == k):
                day += dt.timedelta(days=1)
                while str(day) in used: day += dt.timedelta(days=1)
                d.setdefault(q, {})[i] = {"day": str(day), "at": ny(f"{day} 12:00")}; n += 1
    if n: save(CATCH, json.dumps(d, indent=1))
    return n
def catch_up(old):
    if CAUGHT["running"]: return False
    CAUGHT.update(running=True, step="youtube", time=time.time() * 1000, say=[])
    def count(): KEEP[0] = 0; L = items(); return {"YouTube": sum(bool(b["yt"]) for b in L), "TikTok": sum(bool(b["tt"]) and b["tt"]["state"] != "failed" for b in L), "Instagram": sum(b["igp"] for b in L)}
    def go():
        try:
            a = count(); say = []; plan_older() if old else 0
            if (J(SWITCH, {}) or {}).get("on"):
                end = time.time() + 900
                while AUTO["running"] and time.time() < end: time.sleep(2)
                AUTO.update(running=True, last=time.time())
                try: subprocess.run([PY, str(H / "autopilot.py"), "--go", "--catchup"], cwd=R, env=ENV8, creationflags=NOWIN, stdin=subprocess.DEVNULL, stdout=open(T / "autopilot.out", "w", encoding="utf8"), stderr=subprocess.STDOUT, timeout=5400)
                finally: AUTO["running"] = False
            else: say.append("The scheduler is switched off, so nothing new went to YouTube.")
            for q, t in (("tiktok", "TikTok"), ("instagram", "Instagram")):
                CAUGHT["step"] = q
                if not ready(q) or not social(q): say.append(f"{t} is switched off."); continue
                end = time.time() + 900
                while RUN.get(q) and time.time() < end: time.sleep(2)
                RUN[q] = True
                try: social_do(q)
                finally: RUN[q] = False
            b = count(); new = [f"{b[k] - a[k]} on {k}" for k in a if b[k] > a[k]]; say.insert(0, f"New: {', '.join(new)}." if new else "Nothing was missing, every account has all it can take right now.")
        except Exception as e: say = [f"The catch-up stumbled: {type(e).__name__}. Your AI has to look at it."]
        CAUGHT.update(running=False, step=None, time=time.time() * 1000, say=say)
    threading.Thread(target=go, daemon=True).start(); return True
PY = str(T / "yt-venv/Scripts/python.exe"); ACC = T / "accounts.json"; LOGIN = {"state": "idle"}; PROC = [None]; ASKED = [0.0]; ENV8 = {**os.environ, "PYTHONIOENCODING": "utf8", "PYTHONUNBUFFERED": "1"}; ID = re.compile(r"[\w-]{2,40}")
def accounts_check(fresh=False):
    if time.time() - ASKED[0] < 60: return False
    ASKED[0] = time.time(); threading.Thread(target=lambda: subprocess.run([PY, str(H / "accounts.py"), "check", *(["--fresh"] if fresh else [])], cwd=R, env=ENV8, creationflags=NOWIN, stdin=subprocess.DEVNULL, capture_output=True, timeout=180), daemon=True).start(); return True
def login(a):
    """One Google sign-in: accounts.py waits for the owner, the page opens Google's address."""
    stop_login(); more = [x for k in ("again", "brand") if ID.fullmatch(str(a.get(k) or "")) for x in (f"--{k}", a[k])]
    p = PROC[0] = subprocess.Popen([PY, str(H / "accounts.py"), a["platform"], *more], cwd=R, env=ENV8, creationflags=NOWIN, stdin=subprocess.DEVNULL, stdout=subprocess.PIPE, stderr=subprocess.STDOUT, text=True, encoding="utf8", errors="replace"); st = {"state": "starting"}; LOGIN.clear(); LOGIN.update(st)
    def follow():
        for l in p.stdout:
            try: m = json.loads(l)
            except ValueError: continue
            if PROC[0] is p and isinstance(m, dict): LOGIN.update({"state": "open", "url": m["url"]} if "url" in m else {"state": "done", "account": m["done"]} if "done" in m else {"state": "error", "error": m.get("error")})
        if PROC[0] is p and LOGIN["state"] in ("starting", "open"): LOGIN.update(state="error", error="The sign-in stopped. Try it once more.")
    threading.Thread(target=follow, daemon=True).start(); end = time.time() + 12
    while LOGIN["state"] == "starting" and time.time() < end: time.sleep(.1)
    return dict(LOGIN)
def stop_login():
    if PROC[0] and PROC[0].poll() is None: PROC[0].kill()
    PROC[0] = None; LOGIN.clear(); LOGIN.update(state="idle")
def acc(*a, said=None):
    r = subprocess.run([PY, str(H / "accounts.py"), *a], input=said, cwd=R, env=ENV8, creationflags=NOWIN, capture_output=True, text=True, encoding="utf8", timeout=120)
    for l in r.stdout.splitlines()[::-1]:
        try: return json.loads(l)
        except ValueError: pass
    return {"error": "That didn't work. Tell your AI."}
def votes(L, s):
    """Everything about each vote: what it is about, how it stands on each platform, who may still vote, and which part it writes."""
    past = J(C2 / "knowledge/votes.json", []); live = J(C2 / "knowledge/votes_live.json", {}) or {}; now = time.time() * 1000; V = [b for b in L if b.get("poll")]; part = lambda b, k: next((x for x in V if x["series"] == b["series"] and x["no"].rsplit(" ", 1)[-1] == str(int(b["no"].rsplit(" ", 1)[-1]) + k)), None); done = {p["id"]: p for p in past}; plan = J(C2 / "gemini/series/plan_2027-01.json", {}) or {}; out = []
    ref = lambda x: x and {"id": x["id"], "no": x["no"], "name": x["name"], "at": x["at"], "up": bool(x["yt"])}
    for b in V:
        if b["id"] in done or b["at"] + 86400e3 * 4 < now: continue
        c = J(C2 / f"gemini/ideas/{b['id']}.json", {}) or {}; ask = re.split(r"(?<=[.?!])\s+(?=One word|Got a|The most votes)", str(c.get("pinned") or ""))[0]; v = live.get(b["id"]) or {}; nx, pv = part(b, 1), part(b, -1); st = b["stats"] or {}; ig = b["igs"] or {}; tk = b["tts"] or {}
        out.append({"id": b["id"], "no": b["no"], "name": b["name"], "series": b["series"], "ask": ask, "a": b["poll"][0], "b": b["poll"][1], "opens": b["at"], "closes": b["at"] + 86400e3, "yt": s.get("polls", {}).get(b["yt"]), "ig": v.get("instagram"), "igTime": v.get("time", 0) * 1000, "tt": v.get("tiktok"), "said": {"yt": st.get("comments"), "ig": ig.get("comments"), "tt": tk.get("comments") if b["tt"] else None}, "seen": {"yt": st.get("views"), "ig": ig.get("views"), "tt": tk.get("views") if b["tt"] else None}, "next": ref(nx), "pick": (plan.get(nx["id"]) or {}).get("pick") if nx else None, "before": pv and done.get(pv["id"]) and {"id": pv["id"], "no": pv["no"], "winner": done[pv["id"]]["winner"]}})
    return [{**p, "next": ref(part(b, 1)) if (b := next((x for x in V if x["id"] == p["id"]), None)) else None} for p in past[::-1]], out[:9]
# ---------------------------------------------------------------- the added channels
WHO = {"time": 0, "ai": {}, "asking": False}; TALK = {}; VOICE = {}
def who(now=False):
    """Which of the three AIs can be used here. Asking them takes a few seconds, so that happens in the background."""
    if not WHO["asking"] and (now or time.time() - WHO["time"] > 300):
        WHO["asking"] = True
        def go():
            try: WHO["ai"] = AI.who()
            except Exception: pass
            WHO.update(time=time.time(), asking=False)
        threading.Thread(target=go, daemon=True).start()
    return WHO["ai"]
def talk(b, f, said=None):
    """One answer of an AI, in the background: the page looks every two seconds whether it is there."""
    if TALK.get(b, {}).get("busy"): return False
    TALK[b] = {"busy": True, "since": time.time() * 1000, "said": said}
    def go():
        try: f(); TALK[b] = {"busy": False}
        except AI.Problem as e: TALK[b] = {"busy": False, "error": str(e)}
        except Exception as e: TALK[b] = {"busy": False, "error": f"That didn't work ({type(e).__name__}). Try it once more."}
    threading.Thread(target=go, daemon=True).start(); return True
def own_channels():
    L = []; its = items()
    for b in shelf.names():
        c = shelf.channel(b); d = shelf.CH / b / "voice"; pr = c.get("profile") or {}; mine = [x for x in its if x["brand"] == b]
        L.append({"id": b, "name": c.get("name"), "saved": c.get("saved"), "by": c.get("by"), "ready": bool(c.get("ready")), "draft": c.get("draft"), "profile": pr, "missing": shelf.missing(c.get("draft") or pr), "chat": AI.chat(b)[-40:], "talk": TALK.get(b) or {}, "voice": {"tries": [k for k in (1, 2, 3) if (d / f"{k}.wav").exists()], "used": (J(d / "voice.json", {}) or {}).get("try"), "from": (J(d / "voice.json", {}) or {}).get("description"), **(VOICE.get(b) or {})}, "videos": len(mine), "room": shelf.room(b) if c.get("saved") else 0, "out": len(shelf.out_now(b)), "reviewed": shelf.reviewed(b), "look": [{"id": x["id"], "name": x["name"], "at": x["at"]} for x in mine if x.get("ask") and x["film"]]})
    return {"channels": L, "ai": who(), "asking": WHO["asking"], "looks": shelf.LOOKS, "google": (T / "secrets/yt_client_secret.json").exists(), "buffer": ready("instagram"), "zernio": ready("tiktok"), "kit": (R / "automation/kit/make_kit.py").exists(), "setup": J(T / "setup.json")}
def voice_run(b):
    if (VOICE.get(b) or {}).get("busy") or N.game(): return False
    VOICE[b] = {"busy": True}
    def go():
        try:
            end = time.time() + 900; p = subprocess.Popen([str(T / "qwen-venv/Scripts/python.exe"), str(R / "automation/channels/voice.py"), b], cwd=R, env=ENV8, creationflags=NOWIN, stdin=subprocess.DEVNULL, stdout=open(T / "voice_design.out", "w", encoding="utf8"), stderr=subprocess.STDOUT)
            while p.poll() is None and time.time() < end: N.VOICES.touch(); time.sleep(3)      # the drawing waits as long as this file is fresh
            VOICE[b] = {} if p.poll() == 0 else {"error": "The voice couldn't be made. Tell your AI: content-ops-tools/voice_design.out says why."}
        except Exception as e: VOICE[b] = {"error": f"The voice program isn't there ({type(e).__name__})."}
    threading.Thread(target=go, daemon=True).start(); return True
def channel_do(a):
    do = a.get("do"); b = str(a.get("id") or "")
    if do == "new": r = acc("channel", said=str(a.get("name") or "")[:80]); return r
    if do in ("login", "install") and a.get("ai") in AI.AI: (AI.open_login if do == "login" and AI.find(a["ai"]) else AI.open_install)(a["ai"]); return {"opened": True}
    if do == "who": who(True); return {"asking": True}
    if do == "kit":
        r = subprocess.run([sys.executable.replace("pythonw", "python"), str(R / "automation/kit/make_kit.py")], cwd=R, env=ENV8, creationflags=NOWIN, stdin=subprocess.DEVNULL, capture_output=True, text=True, encoding="utf8", timeout=120); f = T / "kit/Studio-Setup.zip"
        if r.returncode or not f.exists(): return {"error": (r.stdout + r.stderr).strip()[-200:] or "It couldn't be packed."}
        subprocess.Popen(["explorer", f"/select,{f}"]); return {"file": str(f)}
    if do == "google": return acc("google-file", said=str(a.get("text") or "")[:20000])
    if do == "approve":
        i = str(a.get("ep") or ""); v = shelf.change(i, approved=True, approvedOn=f"owner in the Studio, {time.strftime('%b %d, %Y, %H:%M')}: pressed Looks good") if re.fullmatch(home.NEW, i) else None
        if v: auto()
        return {"done": bool(v)}
    if b not in shelf.names(): return None
    if do == "say":
        k = a.get("ai") if a.get("ai") in AI.AI else "claude"; t = str(a.get("text") or "")[:4000]; return {"started": talk(b, lambda: AI.turn(b, k, t), t)}
    if do == "paste": return {"started": talk(b, lambda: AI.pasted(b, str(a.get("text") or "")[:60000]))}
    if do == "save":
        p = shelf.clean(a.get("profile") or shelf.channel(b).get("draft") or {}); miss = shelf.missing(p)
        if miss: return {"error": f"Still missing: {', '.join(miss)}."}
        c = shelf.keep(b, p, "the owner, in the Studio"); c.pop("draft", None); shelf.save(shelf.CH / b / "channel.json", c); AI.order(b)
        d = J(ACC, {}) or {}; [x.update(name=c["name"]) for x in d.get("brands", []) if x["id"] == b]; shelf.save(ACC, d) if d else None; auto(); return {"saved": c["saved"]}
    if do == "edit": c = shelf.channel(b); c["draft"] = shelf.clean({**(c.get("draft") or c.get("profile") or {}), **(a.get("profile") or {})}); shelf.save(shelf.CH / b / "channel.json", c); return {"draft": c["draft"], "missing": shelf.missing(c["draft"])}
    if do == "voice": return {"started": voice_run(b)} if not N.game() else {"error": "A game is open. The voice needs the graphics card, so try it after that."}
    if do == "pick" and a.get("k") in (1, 2, 3): subprocess.run([PY, str(R / "automation/channels/voice.py"), b, "--pick", str(a["k"])], cwd=R, env=ENV8, creationflags=NOWIN, timeout=30); return {"used": a["k"]}
    if do == "order": w = "review" if a.get("what") == "review" else "make"; (AI.review if w == "review" else AI.order)(b); return {"opened": AI.open_order(b, a.get("ai"), w), "text": f"Read channels/{b}/ORDER.md in {shelf.R} and do what it says."}
    if do == "remove":
        if any(v.get("videoId") for v in shelf.plan(b)["videos"]): return {"error": "This channel has videos on YouTube, so I keep its list."}
        d = J(ACC, {}) or {}; d = json.loads(json.dumps(d)); d["brands"] = [x for x in d.get("brands", []) if x["id"] != b or any(y["brand"] == b for y in d.get("accounts", []))]
        if any(x["id"] == b for x in d["brands"]): return {"error": "Remove its accounts first, on the page Accounts."}
        shelf.save(ACC, d); g = shelf.CH / "removed" / f"{b}_{time.strftime('%m%d%H%M%S')}"; g.parent.mkdir(exist_ok=True); os.replace(shelf.CH / b, g); return {"removed": True}
def friday():
    """The two weeks, what waits behind them, and what the last Friday review found (analytics/weekly/latest.json)."""
    h = J(T / "horizon.json", {}) or {}
    if not h.get("until"): return None
    t = dt.date.today(); return {"until": h["until"], "next": str(t + dt.timedelta((4 - t.weekday()) % 7 or (7 if (J(R / "analytics/weekly/latest.json", {}) or {}).get("date") == str(t) else 0))), "wait": [{"id": b["id"], "no": b["no"], "name": b["name"], "kind": b["kind"]} for b in POOL], "last": J(R / "analytics/weekly/latest.json")}
def data():
    SEEN[0] = time.time(); L = items(); ws, vq, fb, fw = workers(); s = J(STATS, {}) or {}; cur = next((b for b in L if b["now"] == "film" and 0 < b.get("done", 0) < b["need"]), None); pic = None
    if cur: n, m, f = frames(cur["id"], 0); pic = f and f"/frame/{cur['id']}/{f}"
    keep = lambda b: {k: v for k, v in b.items() if k not in ("text", "comment")}
    past, polls = votes(L, s); now = time.time() * 1000; IGN = J(R / "channels/instagram_numbers.json", {}) or {}
    return {"now": now, "mode": N.mode(), "power": (J(N.MODE, {}) or {}).get("power", 4), "jobs": [[k, v[0]] for k, v in prompts.JOBS.items()], "jobsky": [[k, v] for k, v in prompts.SKY.items()], "accounts": J(ACC, {}), "social": {q: {"on": social(q), "running": bool(RUN.get(q)), **{k: v for k, v in (J(T / f"{q}.json", {}) or {}).items() if k in ("time", "needs", "done")}} for q in ("tiktok", "instagram")}, "machine": MACHINE, "items": [keep(b) for b in L], "workers": ws, "voiceQueue": vq, "filmQueue": fb, "whatifQueue": fw, "rates": rates(), "live": pic, "liveOf": cur and cur["id"], "polls": polls, "past": past, "catch": {**CAUGHT, "older": older(L)}, "friday": friday(), "igAsOf": (IGN.get("asof") or 0) * 1000, "google": (T / "secrets/yt_client_secret.json").exists(), "notes": J(NOTES, []), "statsTime": s.get("time", 0) * 1000, "igTime": IGN.get("time", 0) * 1000, "statsError": s.get("error"), "auto": {**together(), "on": bool((J(SWITCH, {}) or {}).get("on")), "running": AUTO["running"], "nextLook": (AUTO["last"] + 600) * 1000}}
def together():
    """What the scheduler of the first two channels and the one of the added channels say, as one."""
    a = {k: v for k, v in (J(T / "autopilot.json", {}) or {}).items() if k != "youtube"}; s = J(T / "shelves.json", {}) or {}
    if not a: return s
    if not s.get("needs") and not s.get("kits") and not s.get("log"): return a
    return {**a, "needs": sorted([*(a.get("needs") or []), *s.get("needs", [])], key=lambda n: n.get("by") or 0), "soon": [*(a.get("soon") or []), *s.get("soon", [])], "kits": {**(a.get("kits") or {}), **s.get("kits", {})}, "log": sorted([*(a.get("log") or []), *s.get("log", [])], key=lambda x: x["t"])[-40:], "error": a.get("error") or s.get("error")}
def detail(i):
    b = next((b for b in items() if b["id"] == i), None)
    if not b: return None
    if i[0] == "x": s = text(home.folder(i) / f"spoken/{i}.txt").splitlines()
    elif i.startswith("C01"): s = text(C1 / f"spoken/{i}.txt").splitlines()
    elif i.startswith("C02W"): j = J(C2 / f"assets/voice/whatif/W{i[-2:]}.json"); s = [c["text"] for c in j["cues"]] if j and isinstance(j, dict) and j.get("cues") and "text" in j["cues"][0] else []
    else: s = (J(C2 / f"gemini/ideas/{i}.json", {}) or {}).get("script") or []
    b["script"] = [x for x in s if x.strip()][:260]; b["sheet"] = bool(sheet(i)); b["audio"] = bool(audio(i)); b["thumbs"] = [k for k in "cab" if thumb(i, k)]; b["notes"] = [n for n in J(NOTES, []) if n.get("id") == i]; return b
def first(*L): return next((p for p in L if p.exists()), None)
def sheet(i): return first(R / f"reports/town3d/checks/{i}.jpg", R / f"reports/town3d/sheets/{i}.jpg", R / f"reports/choice/{i}_sheet.jpg", R / f"reports/choice/whatif/W{i[-2:]}_final.jpg" if i[3] == "W" else R / "-")
def thumb(i, k): return first(R / f"reports/choice/whatif/W{i[-2:]}_thumb_{k}.jpg") if i[3] == "W" else None
def audio(i): return first(home.folder(i) / f"assets/voice/{i}.wav") if i[0] == "x" else first(C1 / f"assets/voice/{i}.wav") if i[2] == "1" else first(C2 / f"assets/voice/whatif/W{i[-2:]}.wav") if i[3] == "W" else first(C2 / f"assets/voice/{i}.wav", *sorted((C2 / "assets/voice").glob(f"{i}_*.wav"))[:1])
def video(i): return first(FIN / i / f"{i}_phone.mp4", FIN / i / f"{i}.mp4")
def picture(i):
    p = PICS / f"{i}.jpg"
    if p.exists(): return p
    d = N.RENDERS / i; return first(*(d / f"f{n:05}.jpg" for n in (30, 15, 5, 4, 0, 1, 2, 3)))
# ---------------------------------------------------------------- what the owner can change
def post(p, a):
    KEEP[0] = 0
    i = str(a.get("id", ""))
    if p == "/mode":
        if a.get("mode") not in ("full", "night", "pause"): return None
        pw = a["power"] if a.get("power") in (1, 2, 3, 4) else (J(N.MODE, {}) or {}).get("power", 4)
        save(N.MODE, json.dumps({"mode": a["mode"], "power": pw, "since": time.strftime("%Y-%m-%d %H:%M"), "by": "dashboard"})); return {"mode": a["mode"], "power": pw}
    if p == "/connect":
        if a.get("cancel"): stop_login(); return {"state": "idle"}
        if a.get("platform") in ("youtube", "tiktok") and not a.get("key"): return login(a)
        if a.get("platform") in ("tiktok", "github"): return acc({"tiktok": "tiktok-key", "github": "github"}[a["platform"]], said=str(a["key"])[:400])
        more = [x for k in ("again", "brand") if ID.fullmatch(str(a.get(k) or "")) for x in (f"--{k}", a[k])]
        if a.get("platform") == "instagram": return acc("instagram", *more, said=("name:" + str(a["name"])[:60]) if a.get("name") else str(a.get("key", ""))[:3000])
        return None
    if p == "/channel": return channel_do(a)
    if p == "/account":
        if a.get("check"): return {"started": accounts_check(True)}
        return acc("remove", a["remove"]) if ID.fullmatch(str(a.get("remove") or "")) else None
    if p == "/social":
        if a.get("platform") not in ("tiktok", "instagram"): return None
        save(T / f"{a['platform']}_switch.json", json.dumps({"on": bool(a.get("on")), "since": time.strftime("%Y-%m-%d %H:%M")})); return {"on": social(a["platform"]), "started": social_run(a["platform"])}
    if p == "/inbox":
        t = str(a.get("text", "")).strip()[:60000]
        if not t: return None
        d = H / "inbox"; d.mkdir(exist_ok=True); f = d / time.strftime("%Y-%m-%d_%H%M%S.md"); f.write_text(t, encoding="utf8"); first_ = re.sub(r"\s+", " ", t)[:140]
        return post("/note", {"text": f"Brought back from ChatGPT (inbox/{f.name}): {first_}{'...' if len(t) > 140 else ''}"})
    if p == "/note":
        t = str(a.get("text", "")).strip()[:1500]
        with LOCK:
            L = list(J(NOTES, []))
            if a.get("remove"): L = [n for n in L if n["n"] != a["remove"]]
            elif t: L.append({"n": max([n["n"] for n in L] or [0]) + 1, "id": i if re.fullmatch(r"[\w-]{4,20}", i) else None, "text": t, "time": time.strftime("%Y-%m-%d %H:%M"), "done": False})
            save(NOTES, json.dumps(L, indent=1, ensure_ascii=False))
        return {"notes": L}
    if p == "/first":
        if not re.fullmatch(r"C0[12]W?-[\d-]+|" + home.NEW, i): return None
        did = []
        with LOCK:
            q = [l.strip() for l in text(VQ).splitlines() if l.strip()]; m = [l for l in q if key(l) == i]
            if m: save(VQ, "\n".join(m + [l for l in q if l not in m]) + "\n"); did.append("voice")
        if i.startswith("C01") or i[0] == "x":
            with N.queue_update() as E:
                k = next((k for k, j in enumerate(E) if j["id"] == i), None)
                if k is not None: E.insert(0, E.pop(k)); did.append("film")
        return {"did": did}
    if p == "/queue":                                       # a story is moved to another place in the drawing order; what is being drawn stays where it is
        to = str(a.get("before") or "")
        if not i.startswith("C01-") and not re.fullmatch(home.NEW, i): return None
        with N.queue_update() as E:
            open_ = [j["id"] for j in E if not (FIN / j["id"] / f"{j['id']}.mp4").exists()]; busy = [x for x in open_ if x in active()]
            if i not in open_ or i in busy or to in busy: return {"error": "That story is being drawn right now."}
            j = E.pop(next(k for k, x in enumerate(E) if x["id"] == i)); E.insert(next((k for k, x in enumerate(E) if x["id"] == to), len(E)), j)
        return {"queue": [j["id"] for j in J(N.Q, []) if j["id"] in open_]}
    if p == "/start":
        c = {"voice": ("voice_shift.mutex", ["automation/voice_shift.py"]), "town": ("night.mutex", ["automation/town3d/night.py", "--films", "--par", "4"]), "whatif": ("film_shift.mutex", ["automation/choice/whatif/film_shift.py", *(f"W{n}" for n in range(21, 35))])}.get(a.get("job"))
        if not c: return None
        if not alive(c[0]): subprocess.Popen([sys.executable.replace("pythonw", "python"), *c[1]], cwd=R, env={**os.environ, "PYTHONIOENCODING": "utf8"}, creationflags=NOWIN, stdin=subprocess.DEVNULL, stdout=subprocess.DEVNULL, stderr=open(T / "dashboard_start.err", "a")); time.sleep(1.5)
        return {"on": alive(c[0])}
    if p == "/auto":
        if "on" in a: save(SWITCH, json.dumps({"on": bool(a["on"]), "since": time.strftime("%Y-%m-%d %H:%M")}))
        return {"on": bool((J(SWITCH, {}) or {}).get("on")), "started": auto()}
    if p == "/stats": return {"started": stats(), "instagram": social_run("instagram", "--fresh"), "tiktok": social_run("tiktok")}
    if p == "/catchup": return {"started": catch_up(bool(a.get("older")))}
def renew(srv):
    """The program was changed on disk: starts the new version and ends this one. A version with a mistake in it is not started."""
    f = Path(__file__).resolve(); m = f.stat().st_mtime
    while True:
        time.sleep(4)
        try:
            n = f.stat().st_mtime
            if n == m or time.time() - n < 6: continue
            m = n; compile(f.read_text(encoding="utf8"), str(f), "exec")
        except (OSError, SyntaxError, ValueError): continue
        srv.shutdown(); srv.server_close(); subprocess.Popen([sys.executable, str(f)], cwd=R, creationflags=subprocess.CREATE_NO_WINDOW, stdin=subprocess.DEVNULL, stdout=subprocess.DEVNULL, stderr=open(T / "dashboard_start.err", "a")); return
class Server(ThreadingHTTPServer): allow_reuse_address = False; daemon_threads = True; request_queue_size = 128      # Windows would otherwise let a second copy sit on the same address
class Page(BaseHTTPRequestHandler):
    protocol_version = "HTTP/1.1"
    def log_message(self, *a): pass
    def ours(self): return self.headers.get("Host") in (f"localhost:{PORT}", f"127.0.0.1:{PORT}")      # no other web page can reach in under another name
    def give(self, b, kind="application/json", code=200, cache="no-store"):
        self.send_response(code); self.send_header("Content-Type", kind); self.send_header("Content-Length", str(len(b))); self.send_header("Cache-Control", cache); self.end_headers(); self.wfile.write(b)
    def do_POST(self):
        n = int(self.headers.get("Content-Length") or 0); raw = self.rfile.read(min(n, 250000))
        if not self.ours() or self.headers.get("X-Studio") != "1": return self.give(b"{}", code=403)      # a foreign page can't send this header without asking first, and we never allow it
        try: r = post(self.path, json.loads(raw or b"{}"))
        except Exception as e: return self.give(json.dumps({"error": str(e)[:200]}).encode(), code=500)
        self.give(json.dumps(r or {"error": "unknown"}).encode(), code=200 if r is not None else 400)
    def do_GET(self):
        p = self.path.split("?")[0]
        try:
            if not self.ours(): return self.give(b"", code=403)
            if p == "/": return self.give((H / "studio.html").read_bytes(), "text/html; charset=utf-8")
            if p == "/next" and (H / "next.html").exists(): return self.give((H / "next.html").read_bytes(), "text/html; charset=utf-8")      # a new version of the page, while it is being built
            if m := re.fullmatch(r"/(font/quicksand-\d{3}\.woff2|face/c[12]\.jpg)", p): f = H / m[1] if m[1][0] == "f" and "font" in m[1] else PICS / m[1].replace("face/", "face_"); return self.give(f.read_bytes(), "font/woff2" if "font" in m[1] else "image/jpeg", cache="max-age=604800") if f.exists() else self.give(b"", code=404)
            if p == "/live": SEEN[0] = time.time(); return self.give(json.dumps({"now": time.time(), "lines": list(FEED)[-60:]}, ensure_ascii=False).encode(), "application/json; charset=utf-8")
            if p == "/work": SEEN[0] = time.time(); return self.give(json.dumps(K.live(called, WI_NOW[0]), ensure_ascii=False).encode(), "application/json; charset=utf-8")
            if p == "/work/day": return self.give(json.dumps(K.long_history()).encode())
            if m := re.fullmatch(r"/scene/(C01-[\d-]{11,14}|x[a-z0-9]{1,30}-\d{3,4})/(\d{1,5})\.jpg", p):
                try: return self.give(K.thumb(m[1], int(m[2])), "image/jpeg", cache="max-age=3600")
                except OSError: return self.give(b"", code=404)
            if m := re.fullmatch(r"/piece/(C02W-\d\d)\.jpg", p): x = K.piece(m[1]); return self.give(x or b"", "image/jpeg", 200 if x else 404)
            if p == "/channels": return self.give(json.dumps(own_channels(), ensure_ascii=False).encode(), "application/json; charset=utf-8")
            if m := re.fullmatch(r"/channel/(x[a-z0-9]{1,30})/(text|[123]\.wav)", p):
                if m[1] not in shelf.names(): return self.give(b"", code=404)
                if m[2] == "text": return self.give(AI.text(m[1]).encode(), "text/plain; charset=utf-8")
                f = shelf.CH / m[1] / "voice" / m[2]; return self.file(f) if f.exists() else self.give(b"", code=404)
            if p == "/connect": return self.give(json.dumps(LOGIN, ensure_ascii=False).encode(), "application/json; charset=utf-8")
            if p == "/prompt":
                q = dict(x.split("=", 1) for x in self.path.partition("?")[2].split("&") if "=" in x); D = J(ACC, {}) or {}
                return self.give(prompts.prompt(q.get("who"), q.get("job"), q.get("brand"), {"now": time.time() * 1000, "items": items()}, [(b["id"], b["name"]) for b in D.get("brands", [])]).encode(), "text/plain; charset=utf-8")
            if m := re.fullmatch(r"/account/([\w-]{2,40})\.jpg", p): f = PICS / f"acc_{m[1]}.jpg"; return self.give(f.read_bytes(), "image/jpeg", cache="max-age=600") if f.exists() else self.give(b"", code=404)
            if p == "/data": return self.give(json.dumps(data(), ensure_ascii=False).encode(), "application/json; charset=utf-8")
            m = re.fullmatch(r"/(item|pic|sheet|thumb_[abc]|audio|video)/(C0[12][WL]?-[\d-]{2,14}|x[a-z0-9]{1,30}-\d{3,4})", p)
            if m and m[1] == "item": d = detail(m[2]); return self.give(json.dumps(d, ensure_ascii=False).encode(), "application/json; charset=utf-8", 200 if d else 404)
            f = {"pic": picture, "sheet": sheet, "audio": audio, "video": video}.get(m[1], lambda i: thumb(i, m[1][-1]))(m[2]) if m else None; k = re.fullmatch(r"/frame/(C01-[\d-]{11,14}|x[a-z0-9]{1,30}-\d{3,4})/(f\d{5}\.jpg)", p)
            if k: f = N.RENDERS / k[1] / k[2]
            if f and f.exists(): return self.file(f) if f.suffix in (".mp4", ".wav") else self.give(f.read_bytes(), "image/jpeg", cache="max-age=120")
            self.give(b"", code=404)
        except (ConnectionError, OSError): pass
        except Exception as e: self.give(json.dumps({"error": f"{type(e).__name__}: {e}"}).encode(), code=500)
    def file(self, v):
        n = v.stat().st_size; r = re.match(r"bytes=(\d+)-(\d*)", self.headers.get("Range", "")); x = int(r[1]) if r else 0; y = min(int(r[2]) if r and r[2] else n - 1, n - 1)
        self.send_response(206 if r else 200); self.send_header("Content-Type", "video/mp4" if v.suffix == ".mp4" else "audio/wav"); self.send_header("Accept-Ranges", "bytes"); self.send_header("Content-Length", str(max(0, y - x + 1)))
        if r: self.send_header("Content-Range", f"bytes {x}-{y}/{n}")
        self.end_headers()
        with v.open("rb") as h:
            h.seek(x); left = y - x + 1
            while left > 0: b = h.read(min(1 << 18, left)); left -= len(b); self.wfile.write(b)
if __name__ == "__main__":
    if "--test" in sys.argv: d = data(); print(json.dumps({k: (v if k not in ("items", "voiceQueue", "filmQueue", "whatifQueue") else len(v)) for k, v in d.items()}, indent=1, ensure_ascii=False)); [print(time.strftime("%b %d %H:%M", time.localtime(b["at"] / 1000)), b["id"], b["kind"], b["state"], b["no"], "|", b["name"][:46], "|", "V" if b["voice"] else "-", "F" if b["film"] else "-", "Y" if b["yt"] else "-", "I" if b["igAt"] or b["igOut"] else "-") for b in d["items"]]; sys.exit()
    try: srv = Server(("127.0.0.1", PORT), Page)
    except OSError: sys.exit(f"the Studio is already running: http://localhost:{PORT}")
    items(); threading.Thread(target=K.watch, args=(lambda: SEEN[0], called, lambda: MACHINE.get("games") if time.time() - MACHINE.get("at", 0) < 30 else None), daemon=True).start(); threading.Thread(target=machine, daemon=True).start(); threading.Thread(target=follow, daemon=True).start(); threading.Thread(target=rounds, daemon=True).start(); print(f"http://localhost:{PORT}", flush=True); threading.Thread(target=renew, args=(srv,)).start(); srv.serve_forever()
