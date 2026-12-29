"""Draws an episode. Runs inside Blender:
   blender -b --factory-startup -P automation/town3d/play.py -- e61 photos                       pictures that hang on walls (once)
   ...  -- e61 sheet OUTDIR [--at .55] [--only 3,7] [--w 180] [--spp 8]                               one small picture per shot
   ...  -- e61 strip OUTDIR T0 T1 STEP                                                                 movement, small
   ...  -- e61 film OUTDIR [--part 0/1] [--w 720] [--spp 24] [--from T --to T] [--hold FILE: load, then wait for FILE]                        all pictures, goes on where it stopped
   add --card to draw on the graphics card (only when the owner isn't playing)"""
import sys, os, importlib, time
H = os.path.dirname(os.path.abspath(__file__)); sys.path[:0] = [H, os.path.join(H, "episodes")]
import bpy, stage
from kit import start, gpu, picture
a = sys.argv[sys.argv.index("--") + 1:]; opt = lambda k, d=None: a[a.index(k) + 1] if k in a else d; card = "--card" in a; FPS = int(opt("--fps", 30))
t0 = time.time(); start(); bpy.context.scene.render.fps = FPS; stage.props(); stage.street(); stage.classroom(); stage.home(); stage.skies(); ep = importlib.import_module(a[0]); [getattr(stage, x)() for x in getattr(ep, "PLACES", ())]; ck = ep.CK = stage.Clock(ep.EP); ep.cast(); tab = stage.table(ck); n0 = len(bpy.data.objects); n1 = n0 if a[1] in ("cues", "dry", "names") else __import__("kit").raw() if "--raw" in a else __import__("kit").melt(("S", "C", "K", "B", "W", "E", "T"), [stage.NOW["pupils"]]); print("MELTED", n0, "->", n1, flush=True)
if card: gpu()
print(f"BUILT in {time.time() - t0:.0f} s, {len(tab)} shots, {ck.end:.1f} s, voice {'recorded' if ck.real else 'estimated'}", flush=True)
W, SPP = int(opt("--w", 180)), int(opt("--spp", 8)); th = int(opt("--threads", 6)); REST = float(opt("--rest", 0))      # rest after every picture, as a share of the time it took: keeps the graphics card free for others
ENG = "EEVEE" if "--quick" in a else "CYCLES"
def snap(path, w=W, h=None): picture(path, w, h or w * 16 // 9, SPP, th, engine=ENG, card=card, reuse_settings=a[1]=="film")
if a[1] == "names":                                       # people and ready things for qlint.py
    import json; json.dump(dict(people=sorted(__import__("town").WHO), props=sorted(stage.Prop.all)), open(os.path.dirname(os.path.abspath(__file__)) + "/qlint_names.json", "w"))
elif a[1] == "photos":
    SPP = 48
    for n, (fn, w, h) in ep.PHOTOS.items(): stage.clear(); fn(); stage.settle(); stage.show(); picture(f"{stage.CACHE}/{n}.jpg", w, h, SPP, th, card=card)
elif a[1] == "dry":                                     # no pictures: runs through every tenth of a second and tells what would crash
    T, bad = 0.0, {}
    while T < ck.end:
        try: stage.draw(ck, tab, T)
        except Exception as x: n = [f.__name__ for t0, f in tab if t0 <= T][-1]; bad.setdefault(f"{n}: {type(x).__name__} {x}", round(T, 2))
        T += .1
    ep.effects(ck); L = sorted((round(tab[i + 1][0] - tab[i][0], 2), tab[i][1].__name__) for i in range(len(tab) - 1)); print("DRY", a[0], f"{ck.end:.1f} s, {len(tab)} shots, shortest {L[:3]}, longest {L[-3:]}, crashes: {bad or 'none'}", flush=True)
elif a[1] == "bench":                                   # bench OUTDIR SECOND  engine:width:samples ...   seconds per picture for each setting
    os.makedirs(a[2], exist_ok=True); s = float(a[3])
    for c in a[4:]:
        if ":" not in c: continue
        en, w, n = c.split(":")[:3]; ts = []; import kit; kit.BOUNCES = int((c.split(":") + ["5"])[3]) if len(c.split(":")) > 3 else 5; kit.ADAPT = float(c.split(":")[4]) if len(c.split(":")) > 4 else 0
        for k in range(5): t1 = time.time(); stage.draw(ck, tab, s + k / 30); picture(f"{a[2]}/{c.replace(':', '_')}.jpg", int(w), int(w) * 16 // 9, int(n), th, engine={"q": "EEVEE"}.get(en, "CYCLES"), card=True); ts.append(time.time() - t1)
        print(f"BENCH {c}: first {ts[0]:.2f}, then {sum(ts[1:]) / 4:.2f} s", flush=True)
elif a[1] == "cues":
    import json; e = ep.effects(ck); e["end"] = ck.end; e["shots"] = [[round(t, 3), f.__name__] for t, f in tab]; json.dump(e, open(f"{stage.CACHE}/{ep.EP}_cues.json", "w"), indent=1)
elif a[1] == "sheet":
    os.makedirs(a[2], exist_ok=True); only = [int(x) for x in opt("--only", "").split(",") if x]; at = [float(x) for x in opt("--at", "0.55").split(",")]
    for i, (s, fn) in enumerate(tab):
        e = tab[i + 1][0] if i + 1 < len(tab) else ck.end
        if only and i + 1 not in only: continue
        for j, u in enumerate(at): T = s + (e - s) * u; n = stage.draw(ck, tab, T); snap(f"{a[2]}/s{i + 1:02d}_{j}.jpg"); print(f"SHOT {i + 1:02d} {n} {s:.2f}-{e:.2f}", flush=True)
elif a[1] == "strip":
    os.makedirs(a[2], exist_ok=True); s, e, d = map(float, a[3:6]); k = 0
    while s + k * d < e: stage.draw(ck, tab, s + k * d); snap(f"{a[2]}/m{k:03d}.jpg"); k += 1
elif a[1] == "film":
    import numpy as np
    def black(p):
        """Share of pure black in a finished picture."""
        im = bpy.data.images.load(p, check_existing=False); v = np.empty(len(im.pixels), np.float32); im.pixels.foreach_get(v); bpy.data.images.remove(im); return float((v.reshape(-1, 4)[::5, :3].max(1) < 7 / 255).mean())
    stage.keep_colours()
    os.makedirs(a[2], exist_ok=True); p, q = map(int, opt("--part", "0/1").split("/")); lo, hi = float(opt("--from", 0)), min(ck.end, float(opt("--to", ck.end))); t1 = time.time(); n = 0
    first = int(lo * FPS)
    ref = (None, 0); healed = 0
    if opt("--hold"):                                   # everything is loaded: wait until the film before this one is drawn
        print("READY, waits for the signal", flush=True); t3 = time.time()
        while not os.path.exists(opt("--hold")):
            if time.time() - t3 > 1500: raise SystemExit("nobody gave the signal")
            time.sleep(.25)
        t1 = time.time()
    for f in range(first + (p-first) % q, int(hi * FPS), q):
        o = f"{a[2]}/f{f:05d}.jpg"
        if os.path.exists(o) and os.path.getsize(o)>0: continue
        t2 = time.time()
        for back in (0, 1, 2, 4, 8):                    # one bad moment must not stop a whole night: take the moment just before and tell
            try: stage.draw(ck, tab, max(0, f - back) / FPS); break
            except Exception as x: print(f"SKIPPED {f}: {type(x).__name__} {x}", flush=True)
        else: raise SystemExit(f"Can't draw picture {f}")
        stage.fresh_memory(stage.NOW["i"])
        tmp = f"{o}.{os.getpid()}.tmp.jpg"; snap(tmp); b = black(tmp)
        if ref[0] == stage.NOW["i"] and b > ref[1] + .002:   # a black patch out of nowhere: the renderer lost a colour. Empty its memory and draw once more; still dark = it belongs there (hair, open mouth)
            r = bpy.context.scene.render; r.use_persistent_data = False; snap(tmp); r.use_persistent_data = True; b2 = black(tmp); healed += b2 < b - .001; print(f"BLACK {f}: {b:.4f} instead of {ref[1]:.4f}, second try {b2:.4f}", flush=True); b = b2
        ref = (stage.NOW["i"], b); n += 1               # own name: two programs may draw the same picture when they meet
        try: os.replace(tmp, o)
        except PermissionError: os.path.exists(o) and os.path.exists(tmp) and os.remove(tmp)
        if REST: time.sleep(min(6, REST * (time.time() - t2)))
        if n % 50 == 0: print(f"FRAME {f} {(time.time() - t1) / n:.2f} s each", flush=True)
print(f"DONE in {time.time() - t0:.0f} s", flush=True)
