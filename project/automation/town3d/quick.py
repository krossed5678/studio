"""A short way to write an episode (stories 87 and up). One line per picture:
  q(4, "she's", "S day", "maillady -19:-16 .8 60 push scared>proud@strong*", "piano -19:-16 3 2 0 .9", "wide low")
   line, word it starts on ("" = start of the line, "word#2" = second time), place + light, people, things, camera.
People  "name x y yaw pose face [k=v ...]; name ..."   x, y, yaw can be a:b (moves during the shot; walk and run take their steps from it). Face with * = talks.
        Things that are ready in quicklib.py get built by themselves: chair, cabin, milk, auto~e2473f (colour), sign=WORDS_HERE, name%2 = a second one.
        A pose or face changes on a word: idle>cheer@now   look>shock@now>cry@then   ("now#2" second time, "12.now" word of line 12, a number = seconds after the start of the shot)
        k=v: z= height, seat= height of a chair, nod= turn= tilt= lean= hop=, ra=100,-20 (arm up, sideways), la=, s= size
Things  "name x y z [yaw] [size] [@word pops up] [!word gone]"; "name>who.hands [size]" carried in front of the belly, .ra .la in a hand, .head .body worn, .back. "&" at the end = the camera keeps it in the picture too
        "txt:40 MINUTES x y z size @forty" a big glowing word (built by itself). "$snow" "$rain" "$zzz who" "$weep who" "$puff x y z @word" "$shout x y z @word"
Camera  close / mid / two / wide / full  + low high left right in out  + @name (only that person counts) + z+1 d-2 x+1
Places  S street, K home, C class, B basement, W bathroom, E beach, T stage; R:name = a room built with room(). Lights: day sunset night storm (S, E), day eve tv dark (K)
extra=lambda t, d, T: ...   anything else, runs before the camera. The cast, big words, rooms sounds and the last two shots are built by themselves: finish(EP, ...)."""
from shared import *
import shared, stage, town, re as _re, quicklib
Q = []; NEED = set(); TXT = set(); USED = set(); ROOMS = {}; RECIPE = {}; EPID = [None]; CLOCK = [None]
DROP = {"x", "y"}

# ---------------------------------------------------------------- poses
def _s(T, w, i=0): return math.sin(T * w + i)
POSES = {
    "idle": lambda T, i: dict(alive(T, i), ra=(12 + 5 * _s(T, 2.1, i), 8), la=(12 - 5 * _s(T, 1.9, i), 8)),
    "still": lambda T, i: dict(ra=(8, 6), la=(8, 6), nod=1.5 * _s(T, 2, i)),
    "hips": lambda T, i: dict(alive(T, i), **HIPS),
    "talk": lambda T, i: dict(alive(T, i), ra=(56 + 14 * _s(T, 5.2, i), -8 + 10 * _s(T, 3.1, i)), la=(20, 14)),
    "talk2": lambda T, i: dict(alive(T, i), ra=(54 + 14 * _s(T, 5.2, i), 6), la=(54 - 14 * _s(T, 4.4, i), 6)),
    "hold": lambda T, i: dict(alive(T, i), ra=(64, -14), la=(64, -14)),
    "carry": lambda T, i: dict(alive(T, i), ra=(78, -6), la=(78, -6), lean=-8),
    "give": lambda T, i: dict(alive(T, i), ra=(84, -10), la=(14, 8), lean=6),
    "giveb": lambda T, i: dict(alive(T, i), ra=(80, -10), la=(80, -10), lean=6),
    "point": lambda T, i: dict(alive(T, i), ra=(94, 4), la=(14, 8), lean=5),
    "up": lambda T, i: dict(alive(T, i), ra=(152, 14), la=(12, 8)),
    "wave": lambda T, i: dict(alive(T, i), ra=(150, 24 + 20 * _s(T, 9, i)), la=(12, 8)),
    "cheer": lambda T, i: dict(ra=(152, 18 + 8 * _s(T, 9, i)), la=(152, 18 - 8 * _s(T, 9, i)), hop=.55 * abs(_s(T, 6.5, i)), tilt=5 * _s(T, 5, i)),
    "jump": lambda T, i: dict(ra=(150, 20), la=(150, 20), hop=1.1 * abs(_s(T, 5, i)), rl=-14 * abs(_s(T, 5, i)), ll=-14 * abs(_s(T, 5, i))),
    "dance": lambda T, i: dict(ra=(90 + 50 * _s(T, 7, i), 20), la=(90 - 50 * _s(T, 7, i), 20), hop=.3 * abs(_s(T, 7, i)), roll=7 * _s(T, 7, i), tilt=9 * _s(T, 7, i)),
    "shrug": lambda T, i: dict(alive(T, i), ra=(38, 44), la=(38, 44), tilt=10),
    "clasp": lambda T, i: dict(alive(T, i), ra=(62, -36), la=(62, -36)),
    "think": lambda T, i: dict(alive(T, i), ra=(60, -30), la=(50, -36), tilt=8, nod=-6),
    "phone": lambda T, i: dict(alive(T, i), ra=(66, -24), la=(14, 8), nod=13),
    "read": lambda T, i: dict(alive(T, i), ra=(70, -20), la=(70, -20), nod=13),
    "write": lambda T, i: dict(alive(T, i), ra=(68 + 5 * _s(T, 17, i), -14 + 7 * _s(T, 11, i)), la=(56, -20), nod=16),
    "eat": lambda T, i: dict(alive(T, i), ra=(78 + 22 * max(0, _s(T, 5, i)), -34), la=(50, -18), nod=6 + 5 * _s(T, 5, i)),
    "work": lambda T, i: dict(alive(T, i), ra=(62 + 16 * _s(T, 8, i), -10), la=(62 - 16 * _s(T, 8, i), -10), nod=12, lean=8),
    "knock": lambda T, i: dict(alive(T, i), ra=(98 + 14 * _s(T, 15, i), -6), la=(10, 8), lean=4),
    "push": lambda T, i: dict(ra=(88, -4), la=(88, -4), lean=20 + 3 * _s(T, 6, i), nod=-8),
    "pull": lambda T, i: dict(ra=(80, -8), la=(80, -8), lean=-18 + 4 * _s(T, 6, i)),
    "hug": lambda T, i: dict(alive(T, i), ra=(78, -34), la=(78, -34), lean=5),
    "sad": lambda T, i: dict(ra=(8, 4), la=(8, 4), nod=17 + 2 * _s(T, 1.8, i), lean=5, tilt=3 * _s(T, 1.3, i)),
    "sob": lambda T, i: dict(ra=(56, -34), la=(56, -34), nod=18, lean=7, hop=.05 * abs(_s(T, 12, i))),
    "lookup": lambda T, i: dict(alive(T, i), nod=-16, ra=(10, 8), la=(10, 8)),
    "lookdown": lambda T, i: dict(alive(T, i), nod=20, ra=(10, 8), la=(10, 8)),
    "scare": lambda T, i: dict(shiver(T, 1), ra=(70, -20), la=(70, -20), lean=-9),
    "shiver": lambda T, i: dict(shiver(T, 1), ra=(64, -36), la=(64, -36), lean=6),
    "listen": lambda T, i: dict(alive(T, i), ra=(108, 34), la=(10, 8), tilt=-14, lean=6),
    "sneak": lambda T, i: dict(ra=(60, -8), la=(60, -8), lean=14, nod=-10, roll=3 * _s(T, 5, i)),
    "bow": lambda T, i: dict(ra=(30, -30), la=(10, 6), lean=34, nod=10),
    "sit": lambda T, i: dict(alive(T, i), hop=0, **SITF), "sithold": lambda T, i: dict(dict(alive(T, i), hop=0, **SITF), ra=(66, -16), la=(66, -16)),
    "sitsad": lambda T, i: dict(dict(alive(T, i), hop=0, **SITF), nod=18, ra=(34, -10), la=(34, -10)), "sittalk": lambda T, i: dict(dict(alive(T, i), hop=0, **SITF), ra=(60 + 14 * _s(T, 5, i), -8)), "siteat": lambda T, i: dict(dict(alive(T, i), hop=0, **SITF), ra=(78 + 22 * max(0, _s(T, 5, i)), -34), la=(50, -18)),
    "sitsleep": lambda T, i: dict(dict(hop=0, **SITF), nod=24 + 2 * _s(T, 1.6, i), tilt=12, ra=(20, 4), la=(20, 4)), "sitcheer": lambda T, i: dict(dict(alive(T, i), hop=0, **SITF), ra=(150, 18), la=(150, 18)),
    "kneel": lambda T, i: dict(alive(T, i), hop=0, rl=-82, ll=-82, ra=(40, -6), la=(40, -6)), "kneelwork": lambda T, i: dict(alive(T, i), hop=0, rl=-82, ll=-82, ra=(62 + 16 * _s(T, 8, i), -10), la=(62 - 16 * _s(T, 8, i), -10), nod=14, lean=10),
    "kneelgive": lambda T, i: dict(alive(T, i), hop=0, rl=-82, ll=-82, ra=(84, -10), la=(20, 0)), "kneelhug": lambda T, i: dict(alive(T, i), hop=0, rl=-82, ll=-82, ra=(80, -30), la=(80, -30)),
    "fallen": lambda T, i: dict(rx=-84, ra=(40, 30), la=(40, 30)), "drive": lambda T, i: dict(alive(T, i), hop=0, rl=88, ll=88, ra=(50 + 4 * _s(T, 3, i), -16), la=(50 - 4 * _s(T, 3, i), -16)),
    "salute": lambda T, i: dict(ra=(118, -40), la=(6, 4), lean=-3), "stretch": lambda T, i: dict(ra=(165, 14), la=(165, 14), lean=-10, nod=-12), "stop": lambda T, i: dict(alive(T, i), ra=(92, 0), la=(92, 0), lean=-6), "cover": lambda T, i: dict(ra=(70, -30), la=(70, -30), nod=14, lean=6),
}
POSES.update({
    "drivesob": lambda T, i: dict(hop=0, rl=88, ll=88, ra=(50, -16), la=(50, -16), nod=15 + 4 * abs(_s(T, 5, i)), lean=5 + 4 * abs(_s(T, 5, i))),
    "sitsob": lambda T, i: dict(dict(hop=0, **SITF), nod=17 + 4 * abs(_s(T, 5, i)), lean=6 + 3 * abs(_s(T, 5, i)), ra=(66, -30), la=(66, -30)),
    "sitback": lambda T, i: dict(dict(alive(T, i), hop=0, **SITF), nod=-6, ra=(20, 14), la=(20, 14)),
    "me": lambda T, i: dict(alive(T, i), ra=(66, -44), la=(12, 8), nod=8), "sitme": lambda T, i: dict(dict(alive(T, i), hop=0, **SITF), ra=(66, -44), nod=10),
    "sing": lambda T, i: dict(alive(T, i), ra=(64 + 10 * _s(T, 3, i), 30), la=(64 - 10 * _s(T, 3, i), 30), nod=-10 + 4 * _s(T, 3, i), roll=5 * _s(T, 2.6, i)), "sitsing": lambda T, i: dict(dict(alive(T, i), hop=0, **SITF), ra=(64 + 10 * _s(T, 3, i), 30), la=(64 - 10 * _s(T, 3, i), 30), nod=-9, roll=5 * _s(T, 2.6, i)),
    "call": lambda T, i: dict(alive(T, i), ra=(128, -22), la=(12, 8), tilt=8), "sitcall": lambda T, i: dict(dict(alive(T, i), hop=0, **SITF), ra=(128, -22), tilt=8),
    "sweep": lambda T, i: dict(alive(T, i), ra=(60 + 12 * _s(T, 5, i), -20), la=(40 + 12 * _s(T, 5, i), -26), lean=10, roll=5 * _s(T, 2.5, i)), "throw": lambda T, i: dict(ra=(150 - 70 * abs(_s(T, 3.2, i)), 6), la=(40, 20), lean=8 * _s(T, 3.2, i)),
    "piano": lambda T, i: dict(dict(alive(T, i), hop=0, **SITF), ra=(62 + 8 * _s(T, 11, i), -6 + 10 * _s(T, 3, i)), la=(62 - 8 * _s(T, 9, i), -6 + 10 * _s(T, 2.3, i)), nod=8), "strum": lambda T, i: dict(alive(T, i), ra=(46 + 12 * _s(T, 12, i), -34), la=(70, 10), nod=6), "faint": lambda T, i: dict(rx=-20, ra=(30, 60), la=(30, 60), nod=-20)})
SEATED = {k for k in POSES if k.startswith("sit")} | {"drive", "drivesob", "drivesing", "piano"}; KNEEL = {k for k in POSES if k.startswith("kneel")}

# ---------------------------------------------------------------- reading the little language
def _num(s): return float(s)
def _span(s, u):
    if ":" in s: a, b = s.split(":"); return lerp(float(a), float(b), u)
    return float(s)
def when(n, w, t0=0.0):
    """word -> second. "now", "now#2", "12.now", "1.5" = seconds after the start of the shot."""
    ck = CLOCK[0]
    if _re.fullmatch(r"\d+(\.\d+)?", w): return t0 + float(w)
    m = _re.match(r"(\d+)\.(.+)", w)
    if m: n, w = int(m[1]), m[2]
    w, _, k = w.partition("#"); return ck.at(n, w, int(k or 1)) - .06
def _chain(s, n, T, t0):
    """a>b@word>c@word2 -> (value now, value before, seconds since the change)"""
    P_ = s.split(">"); cur, prev, since = P_[0], None, 99.0
    for p in P_[1:]:
        v, _, w = p.partition("@"); a = when(n, w, t0) if w else t0
        if T >= a: prev, cur, since = cur, v, T - a
    return cur, prev, since
class Spec: pass
def people_(txt):
    out = []
    for part in [p.strip() for p in txt.split(";") if p.strip()]:
        w = part.split(); s = Spec(); s.name = w[0]; s.x, s.y, s.yaw = w[1], w[2], w[3]; s.pose = w[4] if len(w) > 4 else "idle"; s.face = w[5] if len(w) > 5 else "plain"; s.kv = dict(q_.split("=", 1) for q_ in w[6:]); NEED.add(s.name); out.append(s)
        bad = [p.split("@")[0] for p in s.pose.split(">") if p.split("@")[0] not in POSES and p.split("@")[0] not in ("walk", "run", "lie", "march")]
        assert not bad, f"no pose {bad} in: {part}"
    return out
def _posed(name, T, i, dist, amount=1.0):
    if name == "walk": return dict(walk(dist * 1.6, .55 * amount), nod=2 * _s(T, 6))
    if name == "march": return dict(walk(dist * 1.6, .8 * amount), ra=(20, 6), la=(20, 6))
    if name == "run": return run_pose(dist * 2.1, 1.0)
    return POSES[name](T, i)
def _put(s, n, t, d, T, t0, idx):
    u = c01(t / d); x, y, yaw = _span(s.x, u), _span(s.y, u), _span(s.yaw, u); yaw = 62 * (1 if yaw > 0 else -1) if ':' in s.x and abs(abs(yaw) - 90) < 1 else yaw; cur, prev, since = _chain(s.pose, n, T, t0); a = A(s.name); k = float(s.kv.get("s", a.scale)); z = _span(s.kv["z"], u) if "z" in s.kv else 0.0
    if cur == "lie": lie(s.name, x, y, z, yaw, T, math.sin(T * 1.6)); f, _, _ = _chain(s.face.rstrip("*"), n, T, t0); a.face(f, T, s.face.endswith("*"), blink=False); return
    dist = math.hypot(x, y) if (":" in s.x or ":" in s.y) else T * 1.2
    if cur in SEATED: z = float(s.kv.get("seat", 2.0)) - 2.0 * k
    if cur in KNEEL: z = z + .1 - 1.58 * k
    p = _posed(cur, T, idx * 1.7, dist)
    if prev and since < .3 and prev not in ("lie",) and cur not in ("fallen",) and prev not in ("fallen",): p = blend(dict(dict(ra=(8, 6), la=(8, 6)), **{q_: v for q_, v in _posed(prev, T, idx * 1.7, dist).items() if q_ != "rx"}), p, ease(since / .3))
    for q_, v in s.kv.items():
        if q_ in ("ra", "la"): b, c = v.split(","); p[q_] = (float(b), float(c))
        elif q_ in ("nod", "turn", "tilt", "lean", "hop", "roll"): p[q_] = p.get(q_, 0) * .3 + float(v)
    a.at(x, y, z, yaw, k if "s" in s.kv else None).pose(p); f, _, _ = _chain(s.face.rstrip("*"), n, T, t0); a.face(f, T, s.face.endswith("*"))
WEAR = {"hands": ("body", (0, -1.35, .3), (0, 0, 0)), "head": ("head", (0, -.72, .62), (-8, 0, 0)), "top": ("head", (0, 0, 1.55), (0, 0, 0)), "body": ("body", (0, -.62, .9), (0, 0, 0)), "back": ("body", (0, .95, .9), (0, 0, 180)), "shoulder": ("body", (.9, 0, 2.0), (0, 0, 0))}
def _thing(txt, n, t, d, T, t0):
    w = txt.split(); pop_ = [x[1:] for x in w if x[0] == "@"]; gone = [x[1:] for x in w if x[0] == "!"]; fx = [x[1:] for x in w[1:] if x[0] == "~"]; w = [w[0]] + [x for x in w[1:] if x[0] not in "@!~&"]; u = c01(t / d); a = when(n, pop_[0], t0) if pop_ else None; k = 1.0
    if gone and T > when(n, gone[0], t0): return
    if a is not None:
        if T < a: return
        k = key(T - a, (0, .05), (.26, 1, "back"))
    nm = w[0]
    if nm == "$snow": snow(1.0); x, y = (float(w[1]), float(w[2])) if len(w) > 2 else (-16, 0); snowfall(T, x, max(y, -1.4), 6, wind=.8, speed=2.8); return
    if nm == "$rain":
        r_ = random.Random(2); x, y = (float(w[1]), float(w[2])) if len(w) > 2 else (-16.4, 0); wd_ = float(w[3]) if len(w) > 3 else 9; top_ = float(w[4]) if len(w) > 4 else 11
        for i in range(70): a_, b_, c_ = r_.random(), r_.random(), r_.random(); P(f"rdrop{i}").at(x + (a_ - .5) * 2 * wd_, y + (b_ - .5) * min(8, 2 * wd_), top_ * ((c_ - T * 1.9) % 1), (0, 0, 0), 1.0)
        return
    if nm == "$zzz": h = A(w[1]).head_at(5.6) if not getattr(A(w[1]), "lying", False) else A(w[1]).xyz + Vector((0, 4.4 * A(w[1]).k, 2.2)); zzz(T, h.x, h.y - .4, h.z, .8, len(w[1])); return
    if nm == "$weep": weep(T, A(w[1]), 0, 8); return
    if nm == "$puff": puff(T - (a or t0), *[float(q_) for q_ in w[1:4]], size=1.4); return
    if nm == "$shout": shout(T - (a or t0), *[float(q_) for q_ in w[1:4]], size=1.3); return
    if nm == "$burst": burst("leaf", T - (a or t0), *[float(q_) for q_ in w[1:4]], 20); return
    if ">" in nm:
        nm, to = nm.split(">"); who, _, part = to.partition("."); sc = (float(w[1]) if len(w) > 1 else 1.0) * k; off = [float(q_) for q_ in w[2].split(",")] if len(w) > 2 else (0, 0, 0); rot = [float(q_) for q_ in w[3].split(",")] if len(w) > 3 else None; sc *= min(1, A(who).k); part = part or "hands"
        if part in ("ra", "la"): P(nm).held(A(who), part, off, rot or (-80, 0, 0), sc); return
        p_, loc, r = WEAR[part]; P(nm).on(A(who), p_, tuple(a_ + b_ for a_, b_ in zip(loc, off)), rot or r, sc); return
    if nm.startswith("txt:"): nm = "num" + nm[4:].replace("_", " ")
    x, y, z = (_span(q_, u) for q_ in w[1:4]); tilt_ = 0
    if "shake" in fx: x += .06 * math.sin(T * 41); z += .05 * abs(math.sin(T * 23)); tilt_ = 1.3 * math.sin(T * 23)
    if "float" in fx: z += .22 * math.sin(T * 2.2); tilt_ = 5 * math.sin(T * 1.7)
    if "drip" in fx: z -= (T * 6.5) % 1.0
    if "spin" in fx: tilt_ = -T * 260
    if "fall" in fx: tilt_ = 80 * u
    yaw = _span(w[4], u) if len(w) > 4 else 0; sc = float(w[5]) if len(w) > 5 else 1.0
    if nm.startswith("num"): sc, yaw = (float(w[4]) if len(w) > 4 else 1.0), 0; P(nm).at(x, y, z + .06 * math.sin(T * 5), (0, 4 * math.sin(T * 6), 0), max(.02, sc * k)); return
    P(nm).at(x, y, z, (0, tilt_, yaw), max(.02, sc * k))
def q(n, word, place, who="", things="", camera="two", extra=None, off=0.0):
    """One picture."""
    word = word or None; k = 1
    if word and "#" in word: word, k = word.split("#"); k = int(k)
    S_ = people_(who); L = [x.strip() for x in things.split(";") if x.strip()]; pl, light = (place.split() + ["day"])[:2]
    if pl == "C": pl = "R:class"                                                 # the big classroom has desks in front of everybody
    for x in L:
        if x.startswith("txt:"): TXT.add(x.split()[0][4:].replace("_", " "))
        elif x[0] != "$": USED.add(x.split()[0].split(">")[0])
    def f(t, d, T):
        t0 = T - t
        if pl.startswith("R:"):
            scene("B"); P("room_" + pl[2:]).at(0, 6.0); b_ = bpy.data.collections.get("B")      # own rooms stand where the basement is: in a story that has both, its floor and lamps must be off
            if b_ is not None and not b_.hide_render: b_.hide_render = True
        else: scene(pl, light)
        for i, s in enumerate(S_): _put(s, n, t, d, T, t0, i)
        for x in L: _thing(x, n, t, d, T, t0)
        if extra: extra(t, d, T)
        aim(camera, S_, pl[0], t, d, T, n, t0, with_things(L, S_, camera, c01(t / d)))
    f.__name__ = f"s{n}_{word or 'a'}{k if k > 1 else ''}"; SHOTS.append((n, word, k, off if word is None else off - .05, f)); Q.append((n, word, pl, light, things)); return f

# ---------------------------------------------------------------- the camera frames the people by itself
FLOOR_Y = {"K": -10.0, "C": -11.4, "B": -30, "R": -30, "W": -10.5, "S": -21, "E": -40, "T": -26}
SMALLFRY = ("lamp1", "streetlamp", "suitcase", "duffel", "candle", "mailbox", "chair", "table", "kidbed", "door", "housewall", "hwall", "txt", "zz", "heart", "note1")
def with_things(L, S_, camera, u):
    """x of the things the camera must keep in the picture: marked with "&", or beside one single person in a "two" picture"""
    out = [_span(x.split()[1], u) for x in L if x.endswith("&") or " & " in x]
    off = _re.search(r"x([+-])", camera)
    if len(S_) == 1 and ("two" in camera.split() or (off and "wide" in camera.split())):
        px, py = A(S_[0].name).xyz.x, A(S_[0].name).xyz.y
        for x in L:
            w = x.split()
            if w[0][0] == "$" or ">" in w[0] or w[0].startswith(SMALLFRY) or len(w) < 3: continue
            try: tx, ty = _span(w[1], u), _span(w[2], u)
            except ValueError: continue
            if 1.2 < abs(tx - px) <= (4.4 if "two" in camera.split() else 5.6) and abs(ty - py) <= 2.4 and (not off or (tx > px) == (off[1] == "+")): out.append(tx)
    return out
def aim(spec, S_, place, t, d, T, n=1, t0=0, also=()):
    w = spec.split(); u = ease(t / d); only = [x[1:] for x in w if x[0] == "@"]; mv = {x[0]: float(x[1:]) for x in w if len(x) > 1 and x[0] in "zdxy" and x[1] in "+-"}; size = next((x for x in w if x in ("close", "mid", "two", "wide", "full", "far")), "two")
    L = [A(s.name) for s in S_ if not only or s.name in only] or [A(s.name) for s in S_]
    e = next((float(x[2:]) for x in w if x.startswith("e=")), 1.0)
    if not L: cam((mv.get("x", 0), -9 + mv.get("y", 0), 5 + mv.get("z", 0)), (mv.get("x", 0), 2, 4 + mv.get("z", 0)), 35, T=T, energy=e); return
    if size == "close" and len(L) == 1:
        a = L[0]; seat = a.xyz.z; dist = lerp(5.6, 4.8, u) * (.72 + .32 * a.k) + mv.get("d", 0); side = (.5 if n % 2 else -.5) * (1 if "right" in w else -1 if "left" in w else .6)
        front(a, dist, side, 4.85 if "low" not in w else 3.6, 4.5, 46, T, energy=e) if not getattr(a, "lying", False) else cam((a.xyz.x + .4, a.xyz.y - 3.4, a.xyz.z + 6.4), (a.xyz.x, a.xyz.y + 4.0 * a.k, a.xyz.z + .6), 40, T=T, energy=e); void = seat; return
    xs = [a.xyz.x for a in L] + [x_ + stage.NOW["o"].x * 0 for x_ in also]; ys = [a.xyz.y for a in L]; heads = [a.xyz.z + 4.6 * a.k for a in L]; lo, hi = min(xs), max(xs); cx = (lo + hi) / 2 + mv.get("x", 0); lying = any(getattr(a, "lying", False) for a in L)
    if also and len(S_) == 1 and mv.get("x"): cx -= mv["x"]                                       # the thing itself says where to look
    margin = dict(close=1.5, mid=2.3, two=2.9, wide=5.2, full=4.0, far=9.0)[size]; lens = dict(close=44, mid=40, two=38, wide=35, full=36, far=32)[size]; need = (hi - lo + margin) / (.543 * 35 / lens); need = max(need, dict(close=6.4, mid=7.6, two=8.4, wide=11, full=10.4, far=17)[size] * min(1, .34 + .72 * max(a.k for a in L))) + mv.get("d", 0)
    need *= lerp(1.06, .97, u) if "out" not in w else lerp(.84, 1.12, u); top = max(heads); lz = min(top * .84, top - .55) if size in ("close", "mid", "two") else top * .74; lz += mv.get("z", 0)
    cz = lz + (.65 if "low" not in w and "high" not in w else -1.9 if "low" in w else 3.8); side = (.10 if n % 2 else -.10) + (.42 if "right" in w else -.42 if "left" in w else 0); y0 = min(ys) + mv.get("y", 0); cy = y0 - need * math.cos(side); lim = FLOOR_Y.get(place, -40)
    if cy < lim: k = (y0 - lim) / (y0 - cy); lens = max(25, lens * k); cy = lim
    cam((cx + need * math.sin(side), cy, max(.9, cz)), (cx, y0 + .3 if not lying else y0 + 2, lz), lens, T=T, energy=e * (.8 if size in ("close", "mid") else 1), shake=1.8 if "shaky" in w else 1.0)

# ---------------------------------------------------------------- things and rooms in one line
def _mat(s):
    m = _re.match(r"([a-z]*)((?:#[0-9a-f]{6})+)([\d.]*)(!?)(~?)$", s); assert m, f"material? {s}"; cols = _re.findall("#[0-9a-f]{6}", m[2]); kind = m[1] or "plain"
    if m[4]: return mat("glow", cols[0], power=float(m[3] or 2.4))
    return mat(kind, *cols, *([float(m[3])] if m[3] and len(cols) > 1 else []), **(dict(rough=.12) if m[5] else {}))
def thing(name, txt):
    """thing("cone", "cyl .5,.1,1.2 0,0,.6 #f0761d; box 1,1,.1 0,0,.05 #ffffff .05; ball .3 0,0,1 glow; txt HELLO .6 0,-.4,1 #2a2c36")   material: kind#color#color2 (wood, knit, plaid, dots ...), ! at the end = glows, ~ = shiny"""
    into("props"); g = empty(name); RECIPE[name] = txt
    for part in [p.strip() for p in txt.split(";") if p.strip()]:
        w = part.split(); k = w[0]; f = lambda s: tuple(float(v) for v in s.split(","))
        if k == "box": o = boxes("b", [(f(w[1]), (0, 0, 0))], _mat(w[3]), g, float(w[4]) if len(w) > 4 else .08, f(w[2])); (setattr(o, "rotation_euler", [D(v) for v in f(w[5])]) if len(w) > 5 else None)
        elif k == "cyl": a = f(w[1]); cyl("c", a[0], a[1], a[2], f(w[2]), _mat(w[3]), g, f(w[4]) if len(w) > 4 else (0, 0, 0), .04, 30)
        elif k == "ball": a = f(w[1]); ball("s", a[0], f(w[2]), _mat(w[3]), g, a[1:4] if len(a) > 3 else (1, 1, 1), sub=3)
        elif k == "ring": a = f(w[1]); ring("r", a[0], a[1], f(w[2]), _mat(w[3]), g, f(w[4]) if len(w) > 4 else (90, 0, 0))
        elif k == "rod": rod(f(w[1]), f(w[2]), float(w[4]) if len(w) > 4 else .07, _mat(w[3]), g)
        elif k == "txt": words(w[1].replace("_", " "), float(w[2]), f(w[3]), _mat(w[4]), g, fat=True)
        elif k == "lamp": l = lamp(f(w[1]), w[2], float(w[3]), .4); l.parent = g
        else: raise AssertionError(f"part? {part}")
    Prop(name, g); return g
def room(name, wall="plaster#f2dfae", floor="wood#b98a5a#d9b07a", txt="", light="#ffe8c4", power_=2300, back=-3.0):
    """A simple room for a few shots: back wall at y 9, floor, two lamps, whatever stands in it (own numbers, x -8..8, y 2..8). People stand at y 0 to 5. Use it as place "R:name"."""
    into("props"); g = empty("room_" + name); boxes("w", [((44, .3, 22), (0, 3.2, 11))], _mat(wall), g, 0); boxes("tr", [((44, .4, .7), (0, 3.0, .35))], mat("plain", "#fffaf0"), g, .04); boxes("f", [((44, 26, .2), (0, -8, -.1))], _mat(floor), g, 0)
    for x in (-6, 6): l = lamp((x, -7, 11.0), light, power_, 2.4); l.parent = g
    Prop("room_" + name, g)
    if txt: thing("in_" + name, txt); p = Prop.all.pop("in_" + name); p.g.parent = g; p.g.location = (0, back, 0)
    return g

# ---------------------------------------------------------------- the end of every episode
def finish(ep, music, sounds="", photos=None, places=()):
    """The last two pictures are written by the episode itself; this makes cast() and effects(). music = "playful 1, tender 9.then, warm 22", sounds = "ding 3.bell, boing 5" """
    import inspect; G = inspect.stack()[1][0].f_globals; EPID[0] = ep
    def cast():
        CLOCK[0] = G.get("CK"); need = [n for n in WHO if n in NEED]; miss = NEED - set(WHO); assert not miss, f"who is that? {miss}"; people(*need); more(); vehicles(); tears(); dogs()
        into("props")
        if any("$rain" in x[4] for x in Q) and "rdrop0" not in Prop.all: rm = mat("plain", "#a9d4f5", rough=.1); [Prop(f"rdrop{i}", rod((0, 0, 0), (0, 0, .9), .035, rm)) for i in range(70)]
        for n in sorted(TXT): g = empty("num" + n); lb = n.split("%")[0]; words(lb, 1.0, (0, 0, 0), mat("glow", "#ffd21f", power=2.6), g, fat=True); words(lb, 1.0, (.04, .08, -.04), mat("plain", "#2a1c3a"), g, fat=True); Prop("num" + n, g)
        if any(x[2] == "R:class" for x in Q):
            room("class", "plaster#8fd0c4", "planks#c98d52#dba76c", "box 13,.3,5.4 0,5.6,6.4 plaster#2f6f57 .05; box 13.6,.5,.4 0,5.5,9.3 wood#8a5230#b5793f; box 13.6,.8,.4 0,5.4,3.5 wood#8a5230#b5793f; box 40,.2,3 0,5.9,1.5 planks#c98f5a#d9a56e; " + "; ".join(f"box 1.5,.1,1.5 {-6.3 + i * 1.8},5.7,10.7 {('#ff8a80', '#ffd166', '#7ad3c0', '#9db4ff')[i % 4]} .04; txt {c} 1.1 {-6.3 + i * 1.8},5.6,10.7 #fffaf0" for i, c in enumerate("ABCDEFGH")) + "; " + "; ".join(f"box 3.0,1.8,.2 {x},{y},2.35 wood#d9a56e#ecc48f; rod {x - 1.3},{y},0 {x - 1.3},{y},2.3 #9aa2b0 .09; rod {x + 1.3},{y},0 {x + 1.3},{y},2.3 #9aa2b0 .09; box 1.6,.16,1.5 {x},{y + 1.5},2.2 #4a7fd0 .06; box 1.6,1.3,.18 {x},{y + .9},1.3 #4a7fd0 .06" for x, y in ((-7.4, 3.0), (7.4, 3.0), (-8.2, -.4), (8.2, -.4))), "#fff4e2", 2500)
        if "build" in G: G["build"]()
        for u_ in sorted(USED - set(Prop.all)): r_ = RECIPE.get(u_.split("%")[0]) or quicklib.text(u_.split("%")[0]); assert r_, f"no such thing: {u_}"; thing(u_, r_)
    def effects(ck):
        CLOCK[0] = ck; end = ck.end
        def sec(s):
            s = s.strip(); m = _re.match(r"(\d+)(?:\.(.+))?$", s); return (ck.at(int(m[1]), *( [m[2].partition("#")[0], int(m[2].partition("#")[2] or 1)] )) if m[2] else ck.line(int(m[1])))
        M = [m.split() for m in music.split(",")]; ms = [0.0 if i == 0 else sec(m[1]) for i, m in enumerate(M)] + [end]; E = {}
        for s in [x.split() for x in sounds.split(",") if x.strip()]: E.setdefault(s[0], []).extend(sec(v) for v in s[1:])
        tab = table(ck); air = []
        for (a, fn), (b, _), (n, w, pl, li, _th) in zip(tab, tab[1:] + [(end, None)], Q):
            kind = {"S": {"day": "birds", "sunset": "birds", "night": "crickets", "storm": "wind"}.get(li, "birds"), "E": "sea"}.get(pl[0], "room")
            if air and air[-1][0] == kind: air[-1] = (kind, air[-1][1], b)
            else: air.append((kind, a, b))
        E.setdefault("whoosh", []).append(ck.line(len(ck.cues))); return dict(ask=ck.line(len(ck.cues) - 1) + .1, music=[(m[0], a, b) for m, a, b in zip(M, ms, ms[1:])], effects=E, air=air)
    _pl = {"B": "basement", "W": "bathroom", "E": "beach", "T": "theater"}; places = tuple(dict.fromkeys(list(places) + [_pl[x[2]] for x in Q if x[2] in _pl])); G["cast"], G["effects"], G["PLACES"], G["PHOTOS"], G["EP"] = cast, effects, places, photos or {}, ep
def ending(n_ask, place, who, things="", camera="wide"):
    """The question (line n_ask) and the town sign (the line after it), in the same picture."""
    q(n_ask, "", place, who, things, camera)
    def sign(t, d, T): L = [A(s.name) for s in people_(who)]; x = sum(a.xyz.x for a in L) / len(L); y = min(a.xyz.y for a in L); z = key(t, (0, -4), (.3, 1.7, "back")); lim = FLOOR_Y.get("R" if place.startswith(("R:", "C")) else place[0], -40) + .4; g_ = min(14.2, y - lim); P("townsign").at(x, y - 4.2 * g_ / 14.2, z, (0, 0, 0), .8); cam((x, y - g_, 4.5), (x, y + 1.6, 4.0), 31 * (g_ + .5) / 14.7, T=T)
    q(n_ask + 1, "", place, who, things, camera, extra=None); f0 = SHOTS[-1]
    def g(t, d, T): f0[4](t, d, T); sign(t, d, T)
    g.__name__ = "s_follow"; SHOTS[-1] = (*f0[:4], g)
