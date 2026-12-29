"""Tests the handover from one film to the next (film_queue.py) with pretend painters: no Blender, no graphics card, nothing real is touched.
   python automation/town3d/handover_test.py [name]        about three minutes for all, one name at a time is quicker"""
import contextlib, json, os, shutil, subprocess, sys, tempfile, threading, time, types
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
os.environ["BW_LEAD"] = "3.5"; sys.path.insert(0, str(Path(__file__).resolve().parent)); import film_queue as F
A, B, C = "s01", "s02", "s03"
PAINT = '''import os, sys, time
a = sys.argv[1:]; ep, what = a[0], a[1]; opt = lambda k, d=None: a[a.index(k) + 1] if k in a else d; T = os.environ["FAKE"]
def log(x): open(f"{T}/seen_{os.getpid()}.txt", "a").write(f"{time.time():.3f} {ep} {x}\\n")
if what == "cues": time.sleep(.3); open(f"{T}/town3d/{ep}_cues.json", "w").write('{"end": 11.0}'); log("cues"); sys.exit()
p, q = map(int, opt("--part", "0/1").split("/")); time.sleep(1.2); log(f"loaded {p}")
if opt("--hold"):
    if os.path.exists(T + "/crash_" + ep): os.remove(T + "/crash_" + ep); log("crashed"); sys.exit(3)
    while not os.path.exists(opt("--hold")): time.sleep(.05)
for f in range(p, 330, q):
    o = f"{a[2]}/f{f:05d}.jpg"
    if os.path.exists(o): continue
    time.sleep(.1); open(o, "w").write("x" * 9); log(f"picture {f}")
'''
FINISH = "import sys, time; time.sleep(.6); open(sys.argv[3], 'wb').write(b'0' * 5100000)"
def world(eps):
    d = Path(tempfile.mkdtemp(prefix="handover_")); (d / "episodes").mkdir(); (d / "town3d").mkdir(); (d / "paint.py").write_text(PAINT); (d / "finish.py").write_text(FINISH); Q = d / "queue.json"; Q.write_text(json.dumps([{"id": e, "ep": e, "name": "Story " + e, "ready": True} for e in eps]))
    for e in eps: (d / f"episodes/{e}.py").write_text("PHOTOS = {}\n"); (d / f"videos/final/{e}").mkdir(parents=True)
    n = types.SimpleNamespace(Q=Q, ROOT=d, H=d, RENDERS=d / "r", TOOLS=d, LOG=d / "night.log", IMG=sys.executable, PAR=4, NOW=True, IDLE=subprocess.CREATE_NO_WINDOW, says=[], games=set(), pw=[4], d=d); env = {**os.environ, "FAKE": str(d)}
    n.play = lambda ep, *a: [sys.executable, str(d / "paint.py"), ep, *map(str, a)]; n.say = lambda *x: n.says.append((time.time(), " ".join(map(str, x)))); n.game = lambda: n.games; n.voices = lambda: False; n.night = lambda: True; n.power = lambda: n.pw[0]; n.level = lambda: dict(par=3, threads=4, rest=0); n.flags = lambda: subprocess.CREATE_NO_WINDOW; n.wait = lambda started=False: time.sleep(.2)
    @contextlib.contextmanager
    def update(): e = json.loads(Q.read_text()); yield e; Q.write_text(json.dumps(e))
    n.queue_update = update
    def steps(j):
        i = j["id"]; c = d / f"town3d/{i}_cues.json"; yield "sound plan", c.exists, None; yield "wall photos", (n.RENDERS / i / "photos.ok").exists, None; yield "pictures", lambda: c.exists() and F.all_frames(n.RENDERS / i, 330), None; yield "video", lambda: (d / f"videos/final/{i}/{i}.mp4").exists(), None
    n.steps = steps; n.env = env; return n
def run(n, act=None, limit=50):
    """True only when every film is finished in the end."""
    real = subprocess.Popen; F.subprocess = types.SimpleNamespace(**{k: getattr(subprocess, k) for k in ("run", "STDOUT", "CREATE_NO_WINDOW", "IDLE_PRIORITY_CLASS", "NORMAL_PRIORITY_CLASS")}, Popen=lambda c, **k: real(c, **{**k, "env": {**n.env, "FAKE": str(next((p for p in Path(k["cwd"]).parents if p.name.startswith("handover_")), k["cwd"]))}}))
    err = []; t = threading.Thread(target=lambda: (lambda: F.supervise(n))() if not err else None, daemon=True); t.start(); act and act(n); t.join(limit); L = sorted(l.split(" ", 2) for f in n.d.glob("seen_*.txt") for l in f.read_text().splitlines()); return not t.is_alive() and all((n.d / f"videos/final/{j['id']}/{j['id']}.mp4").exists() for j in json.loads(n.Q.read_text())), [(float(a), b, c.strip()) for a, b, c in L]
def gap(L, a, b): return min(t for t, e, x in L if e == b and x.startswith("picture")) - max(t for t, e, x in L if e == a and x.startswith("picture"))
def until(n, what, limit=30):
    end = time.time() + limit
    while time.time() < end and not any(what in s for _, s in n.says): time.sleep(.05)
def once(L): P = [(e, x) for _, e, x in L if x.startswith("picture")]; return len(P) == len(set(P))
def normal(): n = world([A, B, C]); ok, L = run(n); g = [gap(L, A, B), gap(L, B, C)]; return ok and max(g) < 1.9 and once(L), f"gaps {g[0]:.2f} and {g[1]:.2f} s, loading alone takes 1.2 s", n
def old(): os.environ["BW_OVERLAP"] = "0"; n = world([A, B]); ok, L = run(n); os.environ["BW_OVERLAP"] = "1"; return ok and gap(L, A, B) > 1.5, f"without it the gap is {gap(L, A, B):.2f} s", n
def game():
    n = world([A, B])
    def act(n): until(n, "gets ready"); time.sleep(.3); n.games = {"game.exe"}; time.sleep(5); n.quiet = max(f.stat().st_mtime for f in n.d.glob("seen_*.txt")); n.stop = time.time(); n.games = set()
    ok, L = run(n, act); return ok and n.stop - n.quiet > 1 and once(L) and any("stopped for the owner s02" in s for _, s in n.says), f"nothing drawn for {n.stop - n.quiet:.1f} s while the game was open, everything finished afterwards", n
def order():
    n = world([A, B, C])
    def act(n):
        until(n, "gets ready")
        with n.queue_update() as e: e[1], e[2] = e[2], e[1]
    ok, L = run(n, act); f = lambda e: min(t for t, x, p in L if x == e and p.startswith("picture")); return ok and f(C) < f(B) and once(L), "the story that was moved to the front is drawn first", n
def power():
    n = world([A, B])
    def act(n): until(n, "gets ready"); time.sleep(.2); n.pw[0] = 2
    ok, L = run(n, act); return ok and once(L) and any("change the power" in s for _, s in n.says), "goes on with the new power", n
def crash(): n = world([A, B]); (n.d / "crash_s02").write_text("x"); ok, L = run(n); return ok and once(L) and any("ended early" in s for _, s in n.says), "a crashed waiting painter doesn't matter", n
def little(): m = F.free_memory; F.free_memory = lambda: 3.0; n = world([A, B]); ok, L = run(n); F.free_memory = m; return ok and not any("gets ready" in s for _, s in n.says) and once(L), "too little memory: the usual way", n
if __name__ == "__main__":
    bad = 0; T = [t for t in (normal, old, game, order, power, crash, little) if len(sys.argv) < 2 or t.__name__ in sys.argv]
    for t in T:
        try: ok, say, n = t()
        except Exception as e: ok, say, n = False, f"{type(e).__name__}: {e}", None
        print("ok  " if ok else "BAD ", t.__name__, "-", say, flush=True); bad += not ok
        if n and not ok: print("   ", "; ".join(s for _, s in n.says)[-900:])
        if n: shutil.rmtree(n.d, ignore_errors=True)
    sys.exit(bad)
