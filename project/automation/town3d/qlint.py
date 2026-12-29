"""Checks quick.py episodes in a second, without Blender: words, faces, poses, people, things, order of the pictures, length of each.
  python automation/town3d/qlint.py e87 e88 ...      qlint_names.json (people and ready things) comes from:  blender ... play.py -- e87 names"""
import sys, re, json, os, math
H = os.path.dirname(os.path.abspath(__file__)); R = os.path.dirname(os.path.dirname(H)); sys.path[:0] = [H, os.path.dirname(H)]; import quicklib, home
N = json.load(open(H + "/qlint_names.json", encoding="utf8")); src = open(H + "/quick.py", encoding="utf8").read()
POSES = set(re.findall(r'"([a-z0-9]+)": lambda T, i', src)) | {"walk", "run", "lie", "march"}
FACES = set("angry awe bliss cry crysmile deadpan gentle grief happy itch laugh look marker plain proud sad scared shock smug think yell".split())
KIT = set(re.findall(r'(\w+)=\(\w+, \.\d+\)', open(H + '/sounds.py', encoding='utf8').read()))
def check(e):
    POSES.update(re.findall(r"(\w+)=lambda T, i", open(f"{H}/episodes/{e}.py", encoding="utf8").read()))
    bad = []; path = f"{H}/episodes/{e}.py"; code = open(path, encoding="utf8").read(); ep = re.search(r'finish\("(C01-[\d-]+|' + home.NEW + ')"', code)[1]; lines = [l.strip() for l in open(f"{home.folder(ep)}/spoken/{ep}.txt", encoding="utf8") if l.strip()]
    tj = f"{home.folder(ep)}/assets/voice/{ep}.json"; W = {}; t = 0.0
    if os.path.exists(tj):
        for c in json.load(open(tj, encoding="utf8"))["cues"]: W[c["n"]] = (c["start"], [(re.sub(r"[^a-z0-9']", "", w["w"].lower()), w["start"]) for w in c.get("words", [])]); t = c["end"]
    else:
        for i, x in enumerate(lines):
            d = .075 + .034 * len(x) - .014 * len(x.split()) + .247 * sum(x.count(p) for p in ".,?!"); ws = x.split(); wt = [len(w) + 1.5 + (4 if w[-1] in ".?!\"" else 2 if w[-1] == "," else 0) for w in ws]; k = d / sum(wt); a = t; L = []
            for w, q_ in zip(ws, wt): L.append((re.sub(r"[^a-z0-9']", "", w.lower()), a)); a += q_ * k
            W[i + 1] = (t, L); t += d + .12
    S = []; who = set(N["people"]); things = set(N["props"]); made = set()
    def at(n, w, where):
        if re.fullmatch(r"\d+(\.\d+)?", w): return None
        m = re.match(r"(\d+)\.(.+)", w)
        if m: n, w = int(m[1]), m[2]
        w, _, k = w.partition("#"); h = [a for x, a in W[n][1] if x == w.lower()]
        if len(h) < int(k or 1): bad.append(f"line {n}: no word '{w}'{'#' + k if k else ''} in: {lines[n - 1]}   <- {where}"); return None
        return h[int(k or 1) - 1]
    def q(n, word, place, who_="", th="", cam="two", extra=None, off=0.0):
        a = W[n][0] if not word else at(n, word, "start"); S.append((a, n, word))
        pl = place.split()[0]
        if pl not in "S K C B W E T".split() and not (pl.startswith("R:") and pl[2:] in rooms): bad.append(f"line {n}: place {pl}?")
        names = set()
        for p in [x.strip() for x in who_.split(";") if x.strip()]:
            w = p.split()
            if len(w) < 4: bad.append(f"line {n}: short: {p}"); continue
            names.add(w[0])
            if w[0] not in who: bad.append(f"line {n}: who is {w[0]}?")
            for ch, ok, kind in ((w[4] if len(w) > 4 else "idle", POSES, "pose"), ((w[5] if len(w) > 5 else "plain").rstrip("*"), FACES, "face")):
                for i, c in enumerate(ch.split(">")):
                    v, _, x = c.partition("@")
                    if v not in ok: bad.append(f"line {n}: {kind} {v}?")
                    if x: at(n, x, p[:40])
            for v in w[1:4]:
                for z in v.split(":"):
                    try: float(z)
                    except ValueError: bad.append(f"line {n}: number {z} in {p}")
            for v in w[6:]:
                if "=" not in v: bad.append(f"line {n}: {v} in {p}")
        for x in [x.strip() for x in th.split(";") if x.strip()]:
            w = x.split(); [at(n, y[1:], x[:40]) for y in w[1:] if y[0] in "@!"]; nm, _, to = w[0].partition(">")
            if nm.startswith("txt:"):
                if len(w) < 4: bad.append(f"line {n}: {x}")
                continue
            if nm[0] == "$":
                if nm[1:] not in ("snow", "rain", "zzz", "weep", "puff", "shout", "burst"): bad.append(f"line {n}: {nm}?")
                if nm in ("$zzz", "$weep") and w[1] not in names: bad.append(f"line {n}: {x}: not in the picture")
                continue
            if nm not in things and nm.split('%')[0] not in made and not quicklib.text(nm.split("%")[0]): bad.append(f"line {n}: no thing {nm}")
            if to and to.partition(".")[0] not in names: bad.append(f"line {n}: {to} is not in the picture")
            if to and (to.partition(".")[2] or "hands") not in ("ra", "la", "hands", "head", "top", "body", "back", "shoulder"): bad.append(f"line {n}: {to}?")
            for y in [y for y in w[1:] if y[0] not in "@!~&"]:
                for z in re.split("[:,]", y):
                    try: float(z)
                    except ValueError: bad.append(f"line {n}: number {z} in {x}")
        for x in cam.split():
            if x[0] == "@" and x[1:] not in names: bad.append(f"line {n}: camera {x}")
            if x[0] != "@" and x not in "close mid two wide full far low high left right in out shaky".split() and not re.fullmatch(r"([zdxy][+-][\d.]+|e=[\d.]+)", x): bad.append(f"line {n}: camera word {x}")
        if not names and not th.strip(): bad.append(f"line {n}: empty picture")
    class D(dict):
        def update(s, o): who.update(o)
        def __getitem__(s, k): return ("hero", 1.0, {})
    rooms = {'class'}; real = re.sub(r"^from quick import \*", "", code, flags=re.M)
    def ending(n, place, who_, th="", cam="wide"): q(n, "", place, who_, th, cam); q(n + 1, "", place, who_, th, cam)
    def finish(ep_, music, sounds="", **k):
        for x in sounds.split(','):
            if x.strip() and x.split()[0] not in KIT: bad.append(f'no sound {x.split()[0]}')
        for x in music.split(','):
            if x.split()[0] not in ('playful', 'tender', 'warm', 'wonder', 'sneaky', 'cold'): bad.append(f'music {x}?')
        for m in music.split(",")[1:]: v = m.split()[1]; (at(int(v.split(".")[0]), v.split(".", 1)[1], "music") if "." in v else None)
        for s in [x.split() for x in sounds.split(",") if x.strip()]: [at(int(v.split(".")[0]), v.split(".", 1)[1], "sound") for v in s[1:] if "." in v]
    G = dict(q=q, ending=ending, finish=finish, WHO=D(), thing=lambda n, t: made.add(n), room=lambda n, *a, **k: rooms.add(n), PJ=("a", "b"), BR="#000", A=None, P=None, POSES={}, math=__import__("math"))
    no = lambda *a, **k: None; G1 = dict(G, q=no, ending=no, finish=no, quicklib=quicklib, D=math.radians, lerp=lambda a, b, u: a + (b - a) * u, ease=lambda u: u)
    try: exec(compile(real, path, "exec"), G1); G1.get("build", no)()
    except Exception as x: bad.append(f"build: {type(x).__name__}: {x}")
    G.update(quicklib=quicklib, D=math.radians, lerp=G1["lerp"], ease=G1["ease"])
    try: exec(compile(real, path, "exec"), G)
    except Exception as x: bad.append(f"{type(x).__name__}: {x}")
    T = [s for s in S if s[0] is not None]
    for a, b in zip(T, T[1:]):
        if b[0] - .05 <= a[0]: bad.append(f"order: line {a[1]} {a[2]} -> {b[1]} {b[2]}")
        elif b[0] - a[0] < .55: bad.append(f"very short ({b[0] - a[0]:.2f} s): line {a[1]} {a[2]}")
        elif b[0] - a[0] > 5.6: bad.append(f"long ({b[0] - a[0]:.1f} s): line {a[1]} {a[2]}")
    miss = set(range(1, len(lines) + 1)) - {s[1] for s in S}
    if miss: bad.append(f"lines without a picture: {sorted(miss)}")
    print(e, f"{len(S)} pictures, {t:.0f} s:", "fine" if not bad else ""); [print("   ", b) for b in dict.fromkeys(bad)]
    return not bad
if __name__ == "__main__": sys.exit(0 if all([check(e) for e in sys.argv[1:]]) else 1)
