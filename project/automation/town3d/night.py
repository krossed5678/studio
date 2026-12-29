"""The night shift: records voices and draws videos while the owner sleeps. Never while a game is open.
   python automation/town3d/night.py                  waits for the night, then works through queue.json from top to bottom
   python automation/town3d/night.py --now            same, without waiting for the night (only when the owner said so); still stops for games
   python automation/town3d/night.py --status         what is done, what is left
The switch in the dashboard (work_mode.json) goes before these rules: "full" works by day too, "pause" stops everything.
Rules: works 22:30 to 9:00 and only after 10 quiet minutes at the keyboard. A game starts -> everything of ours stops within 5 seconds and the
graphics card is free; it goes on where it stopped once the game is closed. The computer is kept awake only while there is work."""
import ctypes, json, os, subprocess, sys, time, datetime as dt
from pathlib import Path
from contextlib import contextmanager
from film_queue import all_frames, supervise
sys.path.append(str(Path(__file__).resolve().parents[1])); import home
H = Path(__file__).resolve().parent; ROOT = H.parent.parent; TOOLS = Path("C:/Studio/tools"); Q = H / "queue.json"; LOG = TOOLS / "town3d" / "night.log"; RENDERS = TOOLS / "renders" / "bw3d"
BLENDER = "C:/Studio/tools/blender/blender.exe"; QWEN = str(TOOLS / "qwen-venv/Scripts/python.exe"); IMG = str(TOOLS / "img-venv/Scripts/python.exe")
GAMES = {"bg3.exe", "bg3_dx11.exe", "overwatch.exe", "robloxplayerbeta.exe", "fortniteclient-win64-shipping.exe", "valorant-win64-shipping.exe", "cs2.exe", "javaw.exe", "minecraft.windows.exe", "leagueclient.exe", "league of legends.exe", "rocketleague.exe", "gta5.exe", "r5apex.exe", "cod.exe", "eldenring.exe", "marvel-win64-shipping.exe", "steam_app.exe"}
IDLE = subprocess.IDLE_PRIORITY_CLASS | subprocess.CREATE_NO_WINDOW
def say(*x): s = dt.datetime.now().strftime("%m-%d %H:%M ") + " ".join(map(str, x)); print(s, flush=True); LOG.parent.mkdir(parents=True, exist_ok=True); open(LOG, "a", encoding="utf8").write(s + "\n")
def _process_names():
    """Read process image names from Windows without spawning tasklist or waiting for WMI."""
    from ctypes import wintypes as w
    class Entry(ctypes.Structure):
        _fields_ = [("dwSize",w.DWORD),("cntUsage",w.DWORD),("pid",w.DWORD),
                    ("heap",ctypes.c_size_t),("module",w.DWORD),("threads",w.DWORD),
                    ("parent",w.DWORD),("priority",w.LONG),("flags",w.DWORD),("exe",w.WCHAR*260)]
    kernel=ctypes.WinDLL("kernel32", use_last_error=True)
    snap=kernel.CreateToolhelp32Snapshot
    snap.argtypes=[w.DWORD,w.DWORD]
    snap.restype=w.HANDLE
    first, following = kernel.Process32FirstW, kernel.Process32NextW
    for call in (first, following):
        call.argtypes=[w.HANDLE,ctypes.POINTER(Entry)]
        call.restype=w.BOOL
    kernel.CloseHandle.argtypes=[w.HANDLE]
    kernel.CloseHandle.restype=w.BOOL
    handle=snap(2,0)  # TH32CS_SNAPPROCESS
    if handle in (None,ctypes.c_void_p(-1).value):
        raise ctypes.WinError(ctypes.get_last_error())
    try:
        row=Entry()
        row.dwSize=ctypes.sizeof(row)
        if not first(handle,ctypes.byref(row)):
            raise ctypes.WinError(ctypes.get_last_error())
        names={row.exe.lower()}
        while following(handle,ctypes.byref(row)):
            names.add(row.exe.lower())
        if ctypes.get_last_error()!=18:  # ERROR_NO_MORE_FILES
            raise ctypes.WinError(ctypes.get_last_error())
        if "system" not in names or not any(name.endswith(".exe") for name in names):
            raise OSError("incomplete process snapshot")
        return names
    finally:
        kernel.CloseHandle(handle)

class PE32(ctypes.Structure): _fields_ = [("size", ctypes.c_ulong), ("usage", ctypes.c_ulong), ("pid", ctypes.c_ulong), ("heap", ctypes.c_void_p), ("module", ctypes.c_ulong), ("threads", ctypes.c_ulong), ("parent", ctypes.c_ulong), ("base", ctypes.c_long), ("flags", ctypes.c_ulong), ("exe", ctypes.c_wchar * 260)]
def names():
    """Names of all running programs, asked from Windows directly (a thousandth of a second). Dec 26: 'tasklist' once took over 3 s on the busy
    computer, was read as 'a game is open' and stopped the drawing. Can't be read three times in a row -> to be safe we act as if a game were open."""
    k = ctypes.windll.kernel32; k.CreateToolhelp32Snapshot.restype = ctypes.c_void_p
    for _ in range(3):
        h = k.CreateToolhelp32Snapshot(2, 0); L = set()
        if h and h != ctypes.c_void_p(-1).value:
            p = PE32(size=ctypes.sizeof(PE32)); ok = k.Process32FirstW(ctypes.c_void_p(h), ctypes.byref(p))
            while ok: L.add(p.exe.lower()); ok = k.Process32NextW(ctypes.c_void_p(h), ctypes.byref(p))
            k.CloseHandle(ctypes.c_void_p(h))
        if len(L) > 5: return L
        time.sleep(1)
    return {"game-status-unavailable"}
MODE = TOOLS / "work_mode.json"          # the switch in the dashboard (automation/dashboard): "full" = day and night, "night" = the usual rules, "pause" = nothing at all
PAUSED = "paused in the dashboard"
def mode():
    try: m = json.loads(MODE.read_text(encoding="utf8")).get("mode")
    except (OSError, ValueError, AttributeError): m = None
    return m if m in ("full", "night", "pause") else "night"
# The slider in the dashboard, 1 = light to 4 = full power: painters at once, threads each, rest after every picture (share of its drawing time), browsers for the What ifs, voice sentences at once
# Measured Dec 29 on two scenes (pictures a minute, graphics card): 1 painter 69 at 70 %, 3 painters 72 at 98 %, 4 painters 62 at 99 % (they get in each other's way). One painter with rest r: 69 / (1 + r)
LEVELS = {1: dict(par=1, threads=3, rest=2.0, workers=2, batch=2), 2: dict(par=1, threads=3, rest=.6, workers=3, batch=3), 3: dict(par=1, threads=4, rest=0, workers=5, batch=4), 4: dict(par=3, threads=4, rest=0, workers=7, batch=5)}
def power():
    t = TOOLS / "power_test.txt"                                          # only for measuring: counts for 5 minutes after it was written
    try:
        if time.time() - t.stat().st_mtime < 300: return min(4, max(1, int(t.read_text())))
    except (OSError, ValueError): pass
    try: return min(4, max(1, int(json.loads(MODE.read_text(encoding="utf8")).get("power", 4))))
    except (OSError, ValueError, AttributeError, TypeError): return 4
def level(): return LEVELS[power()]
VOICES = TOOLS / "voice_now.flag"         # voice_shift.py touches it every 3 seconds while it records: the graphics card holds only one of the two (Dec 28: together 7 pictures a minute instead of 104)
def voices():
    try: return time.time() - VOICES.stat().st_mtime < 25
    except OSError: return False
def game(): return names() & (GAMES | {"game-status-unavailable"}) | ({PAUSED} if mode() == "pause" else set())
class LII(ctypes.Structure): _fields_ = [("cb", ctypes.c_uint), ("t", ctypes.c_uint)]
def quiet_minutes():
    if mode() == "full": return 999
    i = LII(ctypes.sizeof(LII), 0); ctypes.windll.user32.GetLastInputInfo(ctypes.byref(i)); return ((ctypes.windll.kernel32.GetTickCount() - i.t) & 0xFFFFFFFF) / 60000
def night():
    if mode() == "full": return True
    t = dt.datetime.now().time(); return t >= dt.time(22, 30) or t < dt.time(9, 0)
LOCK = LOG.with_name("night.lock")
@contextmanager
def _guard(name, blocking):
    import msvcrt
    LOCK.parent.mkdir(parents=True,exist_ok=True)
    with LOCK.with_name(name).open("a+b") as handle:
        handle.seek(0)
        try:
            msvcrt.locking(handle.fileno(), msvcrt.LK_LOCK if blocking else msvcrt.LK_NBLCK, 1)
        except OSError:
            if blocking: raise
            sys.exit("already running: nothing started")
        try:
            yield
        finally:
            handle.seek(0)
            msvcrt.locking(handle.fileno(),msvcrt.LK_UNLCK,1)

@contextmanager
def queue_update():
    with _guard("queue.mutex",True):
        before=Q.read_bytes()
        entries=json.loads(before)
        yield entries
        data=json.dumps(entries,indent=1,ensure_ascii=False).encode("utf8")
        if data==before: return
        if Q.read_bytes()!=before: raise RuntimeError("Queue changed during update")
        tmp=Q.with_name("queue.json.tmp-"+str(os.getpid()))
        tmp.write_bytes(data)
        os.replace(tmp,Q)

def owner():
    """Number of the night.py that is working right now, or None. Only one may draw at a time."""
    try: pid = int(LOCK.read_text())
    except (OSError, ValueError): return None
    h = ctypes.windll.kernel32.OpenProcess(0x1000, False, pid)            # is that program still there?
    if not h: return None
    c = ctypes.c_ulong(); ctypes.windll.kernel32.GetExitCodeProcess(h, ctypes.byref(c)); ctypes.windll.kernel32.CloseHandle(h); return pid if c.value == 259 else None
def flags(): return subprocess.IDLE_PRIORITY_CLASS | subprocess.CREATE_NO_WINDOW if power() < 3 else IDLE      # light and easy: everything else on the computer goes first
def awake(on): ctypes.windll.kernel32.SetThreadExecutionState(0x80000000 | (1 if on else 0))
NOW = "--now" in sys.argv; PAR = int(sys.argv[sys.argv.index("--par") + 1]) if "--par" in sys.argv else 1
if NOW or mode() == "full": IDLE = subprocess.BELOW_NORMAL_PRIORITY_CLASS | subprocess.CREATE_NO_WINDOW
try:
    if time.time() < float(open("C:/Studio/tools/full_power_until.txt").read()): IDLE = subprocess.NORMAL_PRIORITY_CLASS | subprocess.CREATE_NO_WINDOW      # the owner sleeps and allowed full power until this time
except (OSError, ValueError): pass
ONLY = ("voice", "word times") if "--voices" in sys.argv else ("sound plan", "wall photos", "pictures", "video") if "--films" in sys.argv else None      # two lines side by side: --voices and --films
def wait(started=False):
    """Returns when we may use the graphics card."""
    told = None
    while True:
        g = game(); why = f"game open: {', '.join(g)}" if g else "the voices go first" if voices() and "--voices" not in sys.argv else None if NOW else "day" if not night() else None if started or quiet_minutes() >= 10 else "owner still at the computer"
        awake(NOW or night())
        if not why: return
        if why != told: say("waiting:", why); told = why
        time.sleep(20)
def run(cmd, cwd=ROOT):
    """Runs one step; ends it when a game starts or the night is over, and tells so."""
    while True:
        wait(started=True); cmds = [cmd + ["--part", f"{k}/{PAR}"] for k in range(PAR)] if "film" in cmd and PAR > 1 else [cmd]
        L = [subprocess.Popen(c, cwd=cwd, creationflags=IDLE, stdout=open(LOG.with_name(f"night{k}.out"), "a"), stderr=subprocess.STDOUT) for k, c in enumerate(cmds)]
        while any(p.poll() is None for p in L):
            time.sleep(4)
            if game() or not (NOW or night()): [subprocess.run(["taskkill", "/pid", str(p.pid), "/t", "/f"], capture_output=True, creationflags=subprocess.CREATE_NO_WINDOW) for p in L]; say("stopped for the owner"); break
        else: return max(p.returncode for p in L)
def play(ep, *a): return [BLENDER, "-b", "--factory-startup", "-P", str(H / "play.py"), "--", ep, *map(str, a)]
def steps(j):
    i, e = j["id"], j["ep"]; v = home.folder(i) / f"assets/voice/{i}"; fr = RENDERS / i; out = ROOT / f"videos/final/{i}/{i}.mp4"; js = v.with_suffix(".json")
    yield "voice", lambda: js.exists(), lambda: run([QWEN, "automation/voice_qwen.py", str(home.folder(i) / f"spoken/{i}.txt"), "--no-cta"])
    yield "word times", lambda: js.exists() and '"words"' in js.read_text(encoding="utf8"), lambda: run([QWEN, "automation/word_times.py", str(js)])
    yield "sound plan", lambda: (TOOLS / f"town3d/{i}_cues.json").exists() and (TOOLS / f"town3d/{i}_cues.json").stat().st_mtime > js.stat().st_mtime, lambda: run(play(e, "cues"))
    yield "wall photos", lambda: (fr / "photos.ok").exists(), lambda: (fr.mkdir(parents=True, exist_ok=True), run(play(e, "photos", "--card")) == 0 and (fr / "photos.ok").write_text("ok"))
    need = lambda: int(json.loads((TOOLS / f"town3d/{i}_cues.json").read_text())["end"] * 30)
    yield "pictures", lambda: (TOOLS / f"town3d/{i}_cues.json").exists() and all_frames(fr,need()), lambda: run(play(e, "film", fr, "--card", "--w", 720, "--spp", 12, "--threads", 5))
    yield "video", lambda: out.exists() and out.stat().st_size > 5e6, lambda: run([IMG, str(H / "finish.py"), i, str(fr), str(out)])
def main():
    jobs = json.loads(Q.read_text(encoding="utf8"))
    if "--status" in sys.argv:
        for j in jobs: print(j["id"], j["name"], "|", ", ".join(("done " if d() else "OPEN ") + n for n, d, _ in steps(j)) if j.get("ready") else "not staged yet")
        return
    with _guard("night.mutex",False):
        if owner(): sys.exit(f"already running (program {owner()}): nothing started")
        LOCK.write_text(str(os.getpid()))
        try:
            say("night shift on duty")
            wait()
            if "--films" in sys.argv:
                return supervise(sys.modules[__name__])
            return sequential()
        finally:
            if owner()==os.getpid(): LOCK.unlink(missing_ok=True)
            awake(False)
            say("night shift finished")

def sequential():
    while True:
        jobs = [j for j in json.loads(Q.read_text(encoding="utf8")) if j.get("ready")]; todo = [(j, n, d, f) for j in jobs for n, d, f in steps(j) if not d() and j.get("failed") != n and (not ONLY or n in ONLY)]
        if ONLY and "pictures" in ONLY and todo:            # pictures only for stories whose voice is there; otherwise wait for the other line
            ok = [x for x in todo if all(d() for n, d, _ in list(steps(x[0]))[:2])]
            if not ok: time.sleep(20); continue
            todo = ok
        voice = [x for x in todo if x[1] in ("voice", "word times")]; x = (voice or todo or [None])[0]           # all voices first, then one video after the other
        if not x: break
        j, n, d, f = x; t = time.time(); say(j["name"], "-", n); f()
        if not d() and j.get("tries", {}).get(n, 0) < 1:                          # once more before giving up
            al = json.loads(Q.read_text(encoding="utf8")); [k.setdefault("tries", {}).update({n: 1}) for k in al if k["id"] == j["id"]]; Q.write_text(json.dumps(al, indent=1, ensure_ascii=False), encoding="utf8"); say("  not finished, one more try")
        elif not d():
            say("PROBLEM:", j["name"], n, "- see night.out"); al = json.loads(Q.read_text(encoding="utf8"))
            for k in al:
                if k["id"] == j["id"]: k["failed"] = n; k["ready"] = False
            Q.write_text(json.dumps(al, indent=1, ensure_ascii=False), encoding="utf8")
        else: say("  finished in", round((time.time() - t) / 60, 1), "min")
if __name__ == "__main__": main()
