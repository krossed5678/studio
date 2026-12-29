"""The shelf: everything about a channel that was added in the Studio. One folder per channel, the same for all of them:
  channels/xname/channel.json        who the channel is: the profile the owner described to an AI, and saved
  channels/xname/CHANNEL.md          the same for people and AIs to read
  channels/xname/stories/ID.json     one video: title, texts, first comment, vote, kind (short or long)
  channels/xname/spoken/ID.txt       its spoken text, one sentence per line
  channels/xname/posting/plan.json   what is planned and uploaded (the same list yt_upload.py works with)
  videos/final/ID/ID.mp4             the finished film. As soon as it is there, post.py gives it the next free time
   python automation/channels/shelf.py                       what every added channel has and needs
   python automation/channels/shelf.py next xname            the next free video number
   python automation/channels/shelf.py check ID              looks whether the texts of one video are complete
   python automation/channels/shelf.py make ID EPISODE       puts a 3D story on the two work lists: first its voice, then its pictures (EPISODE = the file in automation/town3d/episodes, without .py)
   python automation/channels/shelf.py add xname FILM.mp4 "Title"     puts a film that was made somewhere else on the shelf
Only the profile decides what a channel is like: the voice, the look, the times, the rules. No channel is a copy of another one."""
import datetime as dt, json, os, re, shutil, sys, time
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parents[1])); import home
R = Path(os.environ.get("STUDIO_ROOT", home.R)); T = home.T; CH = R / "channels"; FIN = R / "videos/final"; DAYS = ("mon", "tue", "wed", "thu", "fri", "sat", "sun")
LOOKS = {"town3d": "3D people and places, drawn by Blender", "own": "films that are made somewhere else"}
DEFAULTS = {"categoryId": "24", "defaultLanguage": "en", "tags": [], "madeForKids": False, "containsSyntheticMedia": False, "license": "youtube", "embeddable": True}
def J(p, d=None):
    try: return json.loads(Path(p).read_text(encoding="utf8"))
    except (OSError, ValueError): return d
def save(p, x):
    p = Path(p); p.parent.mkdir(parents=True, exist_ok=True); t = p.with_name(p.name + f".tmp{os.getpid()}"); t.write_text(x if isinstance(x, str) else json.dumps(x, indent=1, ensure_ascii=False), encoding="utf8"); os.replace(t, p)
def ts(z): return dt.datetime.fromisoformat(z.replace("Z", "+00:00")).timestamp()
def zulu(t): return dt.datetime.fromtimestamp(t, dt.timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")
# ---------------------------------------------------------------- the profile
def words(x, n): return re.sub(r"\s+", " ", str(x or "")).strip()[:n]
def lines(x, n, m): return [w for w in (words(i, m) for i in (x if isinstance(x, list) else [x] if x else [])) if w][:n]
def clock(x):
    m = re.fullmatch(r"\s*(\d{1,2})(?::(\d\d))?\s*(am|pm)?\s*", str(x or "").lower())
    if not m: return None
    h, k = int(m[1]), int(m[2] or 0)
    if m[3]: h = h % 12 + 12 * (m[3] == "pm")
    return f"{h:02}:{k:02}" if h < 24 and k < 60 else None
def clean(p):
    """Takes what an AI or a person wrote and makes a profile our programs can rely on. Unknown things fall out, missing things stay empty."""
    p = p if isinstance(p, dict) else {}; F = []
    for f in (p.get("formats") or [])[:4]:
        if not isinstance(f, dict): continue
        kind = "long" if f.get("kind") == "long" else "short"; days = [d for d in DAYS if d in [str(x).lower()[:3] for x in f.get("days") or []]] or list(DAYS); times = sorted({t for t in map(clock, f.get("times") or []) if t})[:6] or ["16:00" if kind == "long" else "18:00"]
        s = [int(x) for x in f.get("seconds") or [] if isinstance(x, (int, float)) and 5 <= x <= 7200][:2]; s = sorted(s) if len(s) == 2 else [480, 900] if kind == "long" else [40, 75]
        F.append({"name": words(f.get("name"), 60) or ("Long video" if kind == "long" else "Short"), "kind": kind, "seconds": s if kind == "long" else [min(s[0], 170), min(s[1], 175)], "days": days, "times": times, "look": f.get("look") if f.get("look") in LOOKS else "own", "recipe": words(f.get("recipe"), 900)})
    v = p.get("voice") if isinstance(p.get("voice"), dict) else {}
    return {"name": words(p.get("name"), 60), "promise": words(p.get("promise"), 260), "audience": words(p.get("audience"), 260), "language": words(p.get("language"), 30) or "English", "tone": words(p.get("tone"), 260), "formats": F,
            "voice": {"description": words(v.get("description"), 420), "none": bool(v.get("none"))}, "look": words(p.get("look"), 600), "cast": [{"name": words(c.get("name"), 40), "who": words(c.get("who"), 200)} for c in (p.get("cast") or [])[:10] if isinstance(c, dict) and c.get("name")],
            "rules": lines(p.get("rules"), 14, 200), "call_to_action": words(p.get("call_to_action"), 200), "first_comment": words(p.get("first_comment"), 200), "hashtags": ["#" + re.sub(r"[^\w]", "", h) for h in lines(p.get("hashtags"), 5, 40) if re.sub(r"[^\w]", "", h)], "tags": lines(p.get("tags"), 15, 40),
            "platforms": [q for q in ("youtube", "instagram", "tiktok") if q in (p.get("platforms") or ["youtube", "instagram", "tiktok"])] or ["youtube"], "captions": p.get("captions") if p.get("captions") in ("words", "none") else "words", "ask_before_posting": p.get("ask_before_posting") is not False, "made_for_kids": p.get("made_for_kids") is True, "ideas": lines(p.get("ideas"), 20, 200)}
def missing(p):
    """What has to be there before a channel can start."""
    return [t for t, ok in (("a name", p.get("name")), ("one sentence that says what it promises", p.get("promise")), ("who watches", p.get("audience")), ("at least one kind of video with times", p.get("formats")), ("a voice, or that it has none", (p.get("voice") or {}).get("description") or (p.get("voice") or {}).get("none")), ("how it looks", p.get("look"))) if not ok]
# ---------------------------------------------------------------- the channels
def names(): return sorted(d.parent.name for d in CH.glob("x*/channel.json") if re.fullmatch(r"x[a-z0-9]{1,30}", d.parent.name))
def channel(b): return J(CH / b / "channel.json", {}) or {}
def ready(b): c = channel(b); return bool(c.get("saved") and not missing(c.get("profile") or {}))
def account(b, q): return next((a for a in (J(T / "accounts.json", {}) or {}).get("accounts", []) if a["platform"] == q and a["brand"] == b), None)
def create(b, name):
    d = CH / b; c = channel(b)
    for f in ("stories", "spoken", "posting", "assets/voice"): (d / f).mkdir(parents=True, exist_ok=True)
    if not c: c = {"id": b, "name": words(name, 60), "created": time.strftime("%Y-%m-%d"), "profile": clean({"name": name}), "saved": None}; save(d / "channel.json", c)
    return c
def keep(b, profile, by=None):
    """The owner looked at the profile and pressed "Save"."""
    c = channel(b); p = clean(profile); c.update(profile=p, name=p["name"] or c.get("name"), saved=time.strftime("%Y-%m-%d %H:%M"), **({"by": by} if by else {})); save(CH / b / "channel.json", c); save(CH / b / "CHANNEL.md", readable(c)); return c
def nice(t): h, m = map(int, t.split(":")); return f"{h % 12 or 12}{f':{m:02}' if m else ''} {'PM' if h > 11 else 'AM'}"
def long_(s):
    """60 and 90 -> "60 to 90 seconds", 600 and 600 -> "about 10 minutes"."""
    n, u = ([round(x / 60) for x in s], "minutes") if s[0] >= 180 else (s, "seconds"); return f"about {n[0]} {u}" if n[0] == n[1] else f"{n[0]} to {n[1]} {u}"
def readable(c):
    p = c["profile"]; day = lambda d: "every day" if len(d) == 7 else ", ".join(x.capitalize() for x in d); X = [f"# {c['name']}", "", f"Saved {c.get('saved')}. Video numbers start with `{c['id']}-`. Change it in the Studio, page Channels, not here.", "", "## Who it is", "", f"- Promise: {p['promise']}", f"- Who watches: {p['audience']}", f"- Language: {p['language']}", f"- Tone: {p['tone']}", f"- Look: {p['look']}", f"- Voice: {'no voice' if p['voice']['none'] else p['voice']['description']}", f"- Captions: {'one word at a time' if p['captions'] == 'words' else 'none'}", f"- Goes to: {', '.join(p['platforms'])}{' (long videos only to YouTube)' if any(f['kind'] == 'long' for f in p['formats']) else ''}", f"- Before posting: {'the owner looks at every video first' if p['ask_before_posting'] else 'goes up by itself'}", f"- Made for kids: {'yes' if p['made_for_kids'] else 'no'}", "", "## What it makes", ""]
    for f in p["formats"]: X += [f"### {f['name']}", "", f"- {'Long video' if f['kind'] == 'long' else 'Short'}, {long_(f['seconds'])}, {day(f['days'])} at {' and '.join(map(nice, f['times']))}", f"- Made as: {LOOKS[f['look']]}", *([f"- Recipe: {f['recipe']}"] if f["recipe"] else []), ""]
    for t, L in (("The cast", [f"{x['name']}: {x['who']}" for x in p["cast"]]), ("Rules", p["rules"]), ("Ideas", p["ideas"])): X += [f"## {t}", "", *(f"- {x}" for x in L), ""] if L else []
    X += ["## At the end of every video", "", f"- Said in the video: {p['call_to_action'] or 'nothing fixed'}", f"- First comment: {p['first_comment'] or 'its own for every video'}", f"- Hashtags: {' '.join(p['hashtags']) or 'none fixed'}", ""]; return "\n".join(X)
# ---------------------------------------------------------------- the videos
def plan(b):
    """The list yt_upload.py works with. Channel, sign-in and settings always come fresh from the accounts and the profile."""
    d = J(CH / b / "posting/plan.json", {}) or {"videos": []}; a = account(b, "youtube") or {}; p = channel(b).get("profile") or {}
    d.update(brand=b, channel_id=a.get("channel"), channel_name=channel(b).get("name"), token=a.get("token") or "none.json", defaults={**DEFAULTS, "tags": p.get("tags") or [], "madeForKids": bool(p.get("made_for_kids"))}); return d
def keep_plan(b, d): save(CH / b / "posting/plan.json", d)
def story(i): return J(home.folder(i) / f"stories/{i}.json", {}) or {}
def stories(b): return [x for f in sorted((CH / b / "stories").glob(f"{b}-*.json")) if (x := J(f)) and re.fullmatch(home.NEW, f.stem) and x.update(id=f.stem) is None]
def film(i): f = FIN / i / f"{i}.mp4"; return f if f.exists() and f.stat().st_size > 100000 else None
def check(s, p):
    """What is missing in the texts of one video."""
    t, d = str(s.get("title") or ""), str(s.get("description") or ""); return [x for x, bad in (("a title of up to 100 letters", not 0 < len(t) <= 100), ("a description", len(d) < 20), ("no < or > in title and description", re.search(r"[<>]", t + d)), ("a first comment", not (s.get("first_comment") or p.get("first_comment"))), ("whether it is short or long", s.get("kind") not in ("short", "long")), ("two answers for the vote", s.get("poll") and len(s["poll"]) != 2)) if bad]
def texts(s, p):
    """Title, description and captions for the three platforms. What the story doesn't say comes from the profile."""
    tag = " ".join(p.get("hashtags") or []); d = str(s.get("description") or "").strip(); full = d if "#" in d or not tag else f"{d}\n\n{tag}"; cap = str(s.get("caption") or "").strip() or full
    return {"title": str(s.get("title") or "").strip(), "description": full, "caption": cap if "#" in cap or not tag else f"{cap}\n\n{tag}", "tiktok": str(s.get("tiktok") or "").strip() or cap, "comment": s.get("first_comment") or p.get("first_comment") or None, "tags": s.get("tags") or p.get("tags") or []}
def slots(p, kind, after, taken=()):
    """The free times of a kind of video after a moment, as the profile says. Times are the ones of this computer."""
    F = [f for f in p.get("formats") or [] if f["kind"] == kind]; day = dt.datetime.fromtimestamp(after).date()
    for k in range(400 if F else 0):
        d = day + dt.timedelta(k)
        for t in sorted({t for f in F if DAYS[d.weekday()] in f["days"] for t in f["times"]}):
            x = dt.datetime.combine(d, dt.time(*map(int, t.split(":")))).timestamp()
            if x > after and all(abs(x - u) > 60 for u in taken): yield x
AHEAD = 14                                                                # days.
def room(b):
    """How many videos the next two weeks still need: free times minus stories that are being made already."""
    p = channel(b).get("profile") or {}; end = time.time() + AHEAD * 86400; P = (J(CH / b / "posting/plan.json", {}) or {}).get("videos", []); L = [ts(v["publishAt"]) for v in P if not v.get("gone")]; have = {v["ep"] for v in P}; n = 0
    for k in ("short", "long"): n += sum(1 for _ in __import__("itertools").takewhile(lambda x: x < end, slots(p, k, time.time() + 3000, L)))
    return max(0, n - sum(1 for s in stories(b) if s["id"] not in have))
def out_now(b): return [v for v in (J(CH / b / "posting/plan.json", {}) or {}).get("videos", []) if not v.get("gone") and ts(v["publishAt"]) < time.time() and (v.get("videoId") or v.get("instagram"))]
def reviewed(b): L = sorted(f.stem[:10] for f in (CH / b / "reviews").glob("20*.md")); return L[-1] if L else None
def shorts():
    """Shorts of the added channels in the shape tt.py and ig_post.py work with. Long videos are only for YouTube."""
    for b in names():
        p = channel(b).get("profile") or {}; yt = "youtube" in p.get("platforms", [])
        for v in (J(CH / b / "posting/plan.json", {}) or {}).get("videos", []):
            if not v.get("approved") or v.get("kind") != "short": continue
            i = v["ep"]; d = FIN / i; f = next((x for x in (d / f"{i}_phone.mp4", d / f"{i}.mp4") if x.exists()), None)
            yield {"ep": i, "brand": b, "title": v["title"], "at": ts(v["publishAt"]), "gone": bool(v.get("gone")), "up": bool(v.get("videoId")) or not yt, "text": v.get("tiktok") or v["description"], "caption": v.get("caption"), "film": f, "cover": d / f"{i}_cover.jpg", "comment": v.get("comment"), "poll": v.get("poll"), "to": p.get("platforms", []), "ai": bool(v.get("ai", True))}
def change(i, **k):
    """Writes into the plan of one video. Read again right before, other programs write there too."""
    b = home.brand(i); d = plan(b); v = next((v for v in d["videos"] if v["ep"] == i), None)
    if v is None: return None
    v.update(k); keep_plan(b, d); return v
def next_id(b): n = [int(f.stem.rsplit("-", 1)[1]) for f in [*(CH / b / "stories").glob(f"{b}-*.json"), *(CH / b / "spoken").glob(f"{b}-*.txt")] if re.fullmatch(home.NEW, f.stem)]; return f"{b}-{max(n or [0]) + 1:03}"
def add(b, f, title, kind=None):
    """A film from somewhere else: gets a number and a card for its texts."""
    f = Path(f)
    if b not in names() or not f.is_file() or f.suffix.lower() != ".mp4": raise ValueError("I need a known channel and an .mp4 file")
    i = next_id(b); save(CH / b / f"stories/{i}.json", {"title": words(title, 100), "description": "", "kind": kind or "short", "made": "somewhere else"}); (FIN / i).mkdir(parents=True, exist_ok=True); shutil.copy2(f, FIN / i / f"{i}.mp4"); return i
def make(i, ep):
    """Voice first, then the pictures. The Studio starts both work programs by itself when something waits there."""
    s = home.folder(i) / f"spoken/{i}.txt"; f = R / f"automation/town3d/episodes/{ep}.py"
    for p in (s, home.folder(i) / f"stories/{i}.json", f):
        if not p.exists(): raise SystemExit(f"missing: {p.relative_to(R)}")
    if f'finish("{i}"' not in f.read_text(encoding="utf8"): raise SystemExit(f"{ep}.py has to end with finish(\"{i}\", ...)")
    if (channel(home.brand(i)).get("profile") or {}).get("voice", {}).get("none"): raise SystemExit("This channel has no voice, but a 3D story needs one: its words are the clock of the pictures.")
    if i not in {v["ep"] for v in plan(home.brand(i))["videos"]} and sum(1 for s in stories(home.brand(i)) if film(s["id"]) is None) > 14: raise SystemExit("Two weeks are full. The Friday review decides what comes next (automation/channels/FRIDAY.md).")
    q = T / "voice_queue.txt"; L = [x.strip() for x in q.read_text(encoding="utf8").splitlines() if x.strip()] if q.exists() else []; v = f"channels/{home.brand(i)}/spoken/{i}.txt"
    if v not in L: save(q, "\n".join(L + [v]) + "\n")
    sys.path.insert(0, str(R / "automation/town3d")); a, sys.argv = sys.argv, sys.argv[:1]; import night; sys.argv = a
    with night.queue_update() as E:
        if not any(j["id"] == i for j in E): E.append({"id": i, "ep": ep, "name": re.sub(r"\s*#\w+", "", story(i).get("title") or i).strip(), "ready": True})
    return len(L) + (v not in L)
if __name__ == "__main__":
    sys.stdout.reconfigure(encoding="utf-8", errors="replace"); A = sys.argv[1:]
    if A[:1] == ["next"]: print(next_id(A[1]))
    elif A[:1] == ["check"]: s = story(A[1]); bad = check(s, channel(home.brand(A[1])).get("profile") or {}) if s else [f"the file stories/{A[1]}.json"]; print("READY" if not bad else "MISSING: " + "; ".join(bad)); sys.exit(bool(bad))
    elif A[:1] == ["make"]: make(A[1], A[2]); print(f"{A[1]} is on both lists: voice, then pictures. The finished film will be videos/final/{A[1]}/{A[1]}.mp4")
    elif A[:1] == ["add"]: print(add(A[1], A[2], A[3] if len(A) > 3 else Path(A[2]).stem))
    else:
        for b in names(): c = channel(b); P = plan(b)["videos"]; print(b, "|", c["name"], "|", "saved" if c.get("saved") else "not described yet", "|", len(stories(b)), "stories,", len(P), "planned,", sum(bool(v.get("videoId")) for v in P), "on YouTube |", f"{room(b)} places free in the next two weeks |", "; ".join(missing(c.get("profile") or {})) or "complete")
        if not names(): print("no channel was added yet: Studio, page Channels")
