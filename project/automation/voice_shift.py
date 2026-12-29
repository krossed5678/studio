"""Records waiting voices whenever no game is open, one after the other, day or night. A game starts: it stops within 5 seconds and goes on afterwards.
  python automation/voice_shift.py                 works through the list until it is empty, then waits for new lines (stop it with --once)
  python automation/voice_shift.py --add FILE...   puts script files on the list (paths from the project folder)
  python automation/voice_shift.py --status
List: C:/Studio/tools/voice_queue.txt, one script file per line; the order is the order of recording.
A line like W21 is a What if video (episodes/W21.js); those come after everything else.
A Choice file that ends with _takes.txt is also cut into its versions afterwards (channels/channel-02/gemini/series/plan_2027-01.json)."""
import json, subprocess, sys, threading, time, datetime as dt
from pathlib import Path
R = Path(__file__).resolve().parent.parent; sys.path.insert(0, str(R / "automation" / "town3d")); ARGS = sys.argv[1:]; sys.argv = sys.argv[:1]
import night
T = Path("C:/Studio/tools"); Q = T / "voice_queue.txt"; LOG = T / "voice_shift.log"; PLAN = R / "channels/channel-02/gemini/series/plan_2027-01.json"; QWEN = str(T / "qwen-venv/Scripts/python.exe")
LOW = lambda: (subprocess.IDLE_PRIORITY_CLASS if night.power() < 3 else subprocess.BELOW_NORMAL_PRIORITY_CLASS) | subprocess.CREATE_NO_WINDOW      # the power slider in the dashboard counts from the next recording on
def say(*x): s = dt.datetime.now().strftime("%m-%d %H:%M ") + " ".join(map(str, x)); print(s, flush=True); open(LOG, "a", encoding="utf8").write(s + "\n")
def listed(): return [l.strip() for l in Q.read_text(encoding="utf8").splitlines() if l.strip()] if Q.exists() else []
def js(p): p = R / p; return p.parent.parent / "assets" / "voice" / (p.stem + ".json")
def timed(p): return js(p).exists() and '"words"' in js(p).read_text(encoding="utf8")
def fresh(p): return js(p).exists() and js(p).stat().st_mtime > (R / p).stat().st_mtime
def cuts(p):
    s = Path(p).stem; plan = json.loads(PLAN.read_text(encoding="utf8")) if PLAN.exists() and s.endswith("_takes") else {}; i = s[:-6]
    return [(s, f"{i}_{w}", c) for w, c in plan.get(i, {}).get("cuts", {}).items()]
def cut(p):
    v = js(p).parent; return all((v / f"{d}.json").exists() and (v / f"{d}.json").stat().st_mtime > js(p).stat().st_mtime and '"words"' in (v / f"{d}.json").read_text(encoding="utf8") for _, d, _ in cuts(p))
WI = R / "automation/choice/whatif/episodes"; WV = R / "channels/channel-02/assets/voice/whatif"; is_w = lambda p: bool(__import__("re").fullmatch(r"W\d+", p))      # a What if video: recorded by its own voice.py (which waits for games by itself)
def done(p): return ((WV / f"{p}.json").exists() and (WV / f"{p}.json").stat().st_mtime > (WI / f"{p}.js").stat().st_mtime) if is_w(p) else fresh(p) and timed(p) and cut(p)
def free(told=[None]):
    if not night.game(): night.VOICES.touch()
    while g := night.game():
        why = ", ".join(sorted(g))
        if why != told[0]: say("waiting, game open:", why); told[0] = why
        time.sleep(20)
    told[0] = None
def run(cmd):                                                  # True when it ended by itself without an error
    p = subprocess.Popen(cmd, cwd=R, creationflags=LOW(), stdout=open(LOG.with_suffix(".out"), "a", encoding="utf8"), stderr=subprocess.STDOUT)
    while p.poll() is None:
        time.sleep(3); night.VOICES.touch()                       # drawing on the graphics card waits as long as this file is fresh
        if night.game(): subprocess.run(["taskkill", "/pid", str(p.pid), "/t", "/f"], capture_output=True, creationflags=subprocess.CREATE_NO_WINDOW); say("stopped, a game started"); return None
    return p.returncode == 0
if "--add" in ARGS:
    have = listed(); new = [a.replace("\\", "/") for a in ARGS[ARGS.index("--add") + 1:]]; miss = [n for n in new if not (WI / f"{n}.js" if is_w(n) else R / n).exists()]
    if miss: sys.exit(f"not there: {miss}")
    Q.write_text("\n".join(have + [n for n in new if n not in have]) + "\n", encoding="utf8"); print(len(listed()), "on the list"); sys.exit()
if "--status" in ARGS:
    for p in listed(): print("done" if done(p) else "cutting left" if not is_w(p) and fresh(p) else "OPEN", p)
    sys.exit()
def finish(p):                                                 # word times and the cut versions of one recording: work for the processor, runs beside the next recording
    if not timed(p) and not run([QWEN, "automation/word_times.py", str(js(p))]): return False
    for s, d, c in cuts(p):
        if not run([sys.executable, "automation/choice/animate/splice_voice.py", s, d, c, "--pause", "0.36"]): return False
    return True
def finishing(tries):
    while True:
        L = [p for p in listed() if not is_w(p) and fresh(p) and not done(p) and tries.get(("cut", p), 0) < 3]
        if not L: time.sleep(3); continue
        free(); p = L[0]
        try: ok = finish(p)
        except Exception as e: say("PROBLEM", Path(p).stem, type(e).__name__, str(e)[:160]); ok = False
        if done(p): say("ready", Path(p).stem)
        elif ok is False and not night.game(): tries[("cut", p)] = tries.get(("cut", p), 0) + 1
with night._guard("voice_shift.mutex", False):
    say("voice shift on duty"); tries = {}; threading.Thread(target=finishing, args=(tries,), daemon=True).start()
    while True:
        todo = [p for p in listed() if not done(p)]; rec = [p for p in todo if not is_w(p) and not fresh(p) and tries.get(p, 0) < 3][:4]; W = [p for p in todo if is_w(p) and tries.get(p, 0) < 3]
        if rec:
            free(); t = time.time(); say("recording", *[Path(p).stem for p in rec]); ok = run([QWEN, "automation/voice_qwen.py", *rec, "--no-cta", "--batch", str(night.level()["batch"])])
            if ok is False: say("PROBLEM, see voice_shift.out")
            if ok is not None:
                for p in rec: tries[p] = tries.get(p, 0) + (not fresh(p))
            say(sum(fresh(p) for p in rec), "of", len(rec), "recorded in", round((time.time() - t) / 60, 1), "min")
        elif W:                                                                # What ifs come last, one after the other
            p = W[0]; free(); t = time.time(); say("recording", p); ok = run([QWEN, "automation/choice/whatif/voice.py", p]); tries[p] = tries.get(p, 0) + (ok is not None and not done(p)); say(p, "ready" if done(p) else "not ready", "after", round((time.time() - t) / 60, 1), "min")
        else:
            left = [p for p in todo if not is_w(p) and fresh(p) and tries.get(("cut", p), 0) < 3]
            if "--once" in ARGS and not left: break
            time.sleep(5 if left else 30)
    say("voice shift finished")
