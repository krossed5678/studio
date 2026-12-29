"""Sets up the Studio on this computer. "Install Studio.bat" starts it; started again, it goes on where it stopped.
   python install.py [--root C:/Studio] [--port 8795] [--no-open] [--no-test] [--no-card] [--borrow FOLDER]
--borrow FOLDER uses the voice programs and voices another tools folder on this computer has already (for tests, and to save the download).
Every step looks first whether it is done. State for the page Channels: ROOT/tools/setup.json."""
import ctypes, hashlib, json, os, re, shutil, subprocess, sys, threading, time, urllib.request, zipfile
from pathlib import Path
A = sys.argv[1:]; opt = lambda k, d=None: A[A.index(k) + 1] if k in A else d; HERE = Path(__file__).resolve().parent
ROOT = Path(opt("--root", "C:/Studio")).resolve(); T, P = ROOT / "tools", ROOT / "project"; PORT = int(opt("--port", 8795)); PY = sys.executable.replace("pythonw", "python"); NOWIN = subprocess.CREATE_NO_WINDOW; BORROW = opt("--borrow") and Path(opt("--borrow"))
BLENDER = ("https://download.blender.org/release/Blender5.2/blender-5.2.3-windows-x64.zip", "723f08a4401502561eb763cdeacf8745b31e5f3f154d287d3830d97cf75dc2fb", 405839452)
MODELS = ["Qwen/Qwen3-TTS-12Hz-1.7B-Base", "Qwen/Qwen3-TTS-12Hz-1.7B-VoiceDesign", "Systran/faster-whisper-small.en"]
STEPS = [("files", "Programs and drawing kits"), ("studio", "The Studio itself"), ("system", "Pictures and the drawing browser"), ("blender", "Blender, for the 3D films"), ("faces", "Faces for the people in the films"), ("voice", "The voice programs"), ("models", "The voices"), ("test", "A short test film")]
S = {"finished": False, "started": round(time.time() * 1000), "steps": [{"id": i, "name": n, "state": "wait"} for i, n in STEPS]}; LOG = None
class Stop(Exception): pass
def write(): T.mkdir(parents=True, exist_ok=True); t = T / "setup.json.tmp"; t.write_text(json.dumps(S, indent=1), encoding="utf8"); os.replace(t, T / "setup.json")
def at(i): return next(s for s in S["steps"] if s["id"] == i)
def say(i, t): at(i)["said"] = t; write(); print(f"\r     {t[:92]:<92}", end="", flush=True)
def run(cmd, i=None, wait=7200, env=None, watch=None, cwd=None):
    """Runs one program. Its words go into tools/setup.log; watch() tells every two seconds how far it is."""
    p = subprocess.Popen([str(c) for c in cmd], cwd=cwd or ROOT, env={**os.environ, "PYTHONIOENCODING": "utf8", "PIP_DISABLE_PIP_VERSION_CHECK": "1", **(env or {})}, stdin=subprocess.DEVNULL, stdout=LOG, stderr=subprocess.STDOUT, creationflags=NOWIN); end = time.time() + wait
    while p.poll() is None:
        time.sleep(1.5)
        if watch and (w := watch()): say(i, w)
        if time.time() > end: p.kill(); raise Stop("It took too long and was stopped.")
    if p.returncode: raise Stop(f"A program stopped with a mistake. The last lines of {T / 'setup.log'} say why.")
def weigh(d): return sum(f.stat().st_size for f in Path(d).rglob("*") if f.is_file() and not f.is_symlink()) if Path(d).exists() else 0
def junction(a, b): subprocess.run(["cmd", "/c", "mklink", "/J", str(a), str(b)], check=True, capture_output=True, creationflags=NOWIN)
def free(): return shutil.disk_usage(ROOT.anchor).free / 1e9
def card():
    if "--no-card" in A: return None
    try: r = subprocess.run(["nvidia-smi", "--query-gpu=name,memory.total", "--format=csv,noheader,nounits"], capture_output=True, text=True, creationflags=NOWIN, timeout=20).stdout.strip().splitlines()[0]; n, m = r.rsplit(",", 1); return n.strip(), int(m) / 1024
    except (OSError, IndexError, ValueError, subprocess.TimeoutExpired): return None
# ---------------------------------------------------------------- the steps: each returns what stands behind it on the page
def files(i):
    """Copies the programs and puts the real folders into them. What the owner has made here already is never touched."""
    if not (HERE / "project").exists(): raise Stop("The folder project is missing beside install.py. Unpack the whole zip first.")
    real = {"C:/Studio/python.exe": Path(PY).as_posix(), "C:/Studio/": ROOT.as_posix() + "/", "/c/Studio/": "/" + ROOT.as_posix().replace(":", "").replace(ROOT.as_posix()[0], ROOT.as_posix()[0].lower(), 1) + "/"}; n = 0; keep = {"automation/town3d/queue.json", "automation/dashboard/notes.json"}
    for f in (HERE / "project").rglob("*"):
        if not f.is_file(): continue
        rel = f.relative_to(HERE / "project"); o = P / rel
        if o.exists() and rel.as_posix() in keep: continue
        o.parent.mkdir(parents=True, exist_ok=True); b = f.read_bytes()
        if b"C:/Studio" in b or b"/c/Studio" in b:
            s = b.decode("utf8"); s = s.replace("C:/Studio/python.exe", "\0PY\0")
            for k in ("C:/Studio/", "/c/Studio/"): s = s.replace(k, real[k])
            s = s.replace("\0PY\0", real["C:/Studio/python.exe"]).replace("C:/Studio", ROOT.as_posix()); b = s.encode("utf8")
        t = o.with_name(o.name + ".new"); t.write_bytes(b); os.replace(t, o); n += 1
    for d in ("secrets", "town3d", "renders/bw3d", "hf"): (T / d).mkdir(parents=True, exist_ok=True)
    for d in ("channels", "videos/final", "reports", "automation/dashboard/pictures"): (P / d).mkdir(parents=True, exist_ok=True)
    if not (T / "work_mode.json").exists(): (T / "work_mode.json").write_text(json.dumps({"mode": "full", "power": 3, "since": time.strftime("%Y-%m-%d %H:%M"), "by": "the installer"}))
    (ROOT / "Studio.bat").write_text(f'@echo off\r\nrem Opens the Studio.\r\ncd /d "%~dp0project"\r\nset STUDIO_PORT={PORT}\r\nstart "" "{Path(PY).with_name("pythonw.exe")}" "automation\\dashboard\\server.py"\r\ntimeout /t 3 /nobreak >nul\r\nstart "" "http://localhost:{PORT}/#channels"\r\n', encoding="utf8"); return f"{n} files in {ROOT}"
def venv(name, need, i, extra=(), full=0):
    d = T / name; py = d / "Scripts/python.exe"
    if not py.exists(): run([PY, "-m", "venv", d], i)
    run([py, "-m", "pip", "install", "--no-input", "-r", HERE / need, *extra], i, watch=(lambda: f"{weigh(d) / 1e9:.1f} of about {full} GB") if full else None); return py
def up():
    try: return urllib.request.urlopen(f"http://localhost:{PORT}/channels", timeout=4).status == 200
    except OSError: return False
def studio(i):
    say(i, "Getting the programs for YouTube, Instagram and TikTok"); venv("yt-venv", "need_yt.txt", i)
    if not up(): subprocess.Popen([str(Path(PY).with_name("pythonw.exe")), "automation/dashboard/server.py"], cwd=P, env={**os.environ, "STUDIO_PORT": str(PORT)}, creationflags=NOWIN, stdin=subprocess.DEVNULL, stdout=subprocess.DEVNULL, stderr=open(T / "dashboard_start.err", "a"))
    for _ in range(40):
        if up(): break
        time.sleep(1)
    else: raise Stop(f"The Studio didn't start. {T / 'dashboard_start.err'} says why.")
    if "--no-open" not in A: subprocess.run(["cmd", "/c", "start", "", f"http://localhost:{PORT}/#channels"], creationflags=NOWIN); shortcut()
    return f"Open at http://localhost:{PORT}"
def shortcut():
    c = f"$d=[Environment]::GetFolderPath('Desktop'); $s=(New-Object -ComObject WScript.Shell).CreateShortcut(\"$d\\Studio.lnk\"); $s.TargetPath='{ROOT / 'Studio.bat'}'; $s.WorkingDirectory='{ROOT}'; $s.WindowStyle=7; $s.Save()"; subprocess.run(["powershell", "-NoProfile", "-Command", c], capture_output=True, creationflags=NOWIN)
def system(i):
    say(i, "Getting the picture programs"); venv("img-venv", "need_img.txt", i); run([PY, "-m", "pip", "install", "--no-input", "--user", "-r", HERE / "need_system.txt"], i); say(i, "Getting the drawing browser"); run([PY, "-m", "playwright", "install", "chromium"], i); f = Path("C:/Windows/Fonts/ARLRDBD.TTF").exists(); return "" if f else "Captions use Segoe UI Black here, because the round font comes only with Office."
def blender(i):
    d = T / "blender"; exe = d / "blender.exe"
    if exe.exists(): return "Already there"
    own = Path("C:/Program Files/Blender Foundation/Blender 5.2/blender.exe")
    if own.exists(): junction(d, own.parent); return "Uses the Blender 5.2 of this computer"
    url, want, size = BLENDER; z = T / "blender.zip"; have = z.stat().st_size if z.exists() else 0
    if have < size:
        r = urllib.request.Request(url, headers={"Range": f"bytes={have}-", "User-Agent": "Mozilla/5.0"} if have else {"User-Agent": "Mozilla/5.0"})
        with urllib.request.urlopen(r, timeout=60) as h, z.open("ab" if have and h.status == 206 else "wb") as o:
            n = have if have and h.status == 206 else 0
            while b := h.read(1 << 20): o.write(b); n += len(b); n % (8 << 20) < (1 << 20) and say(i, f"{n / 1e6:.0f} of {size / 1e6:.0f} MB")
    say(i, "Checking the file"); H = hashlib.sha256()
    with z.open("rb") as h:
        while b := h.read(1 << 22): H.update(b)
    if H.hexdigest() != want: z.unlink(); raise Stop("The file from blender.org came broken. Start the installer again.")
    say(i, "Unpacking"); u = T / "blender_new"; shutil.rmtree(u, ignore_errors=True); zipfile.ZipFile(z).extractall(u); os.replace(next(u.iterdir()), d); shutil.rmtree(u, ignore_errors=True); z.unlink(); return "Version 5.2.3"
def faces(i): (T / "town3d/faces").mkdir(parents=True, exist_ok=True); run([PY, "automation/town3d/faces.py"], i, cwd=P); return f"{len(list((T / 'town3d/faces').glob('*')))} pictures"
def voice(i):
    if BORROW and not (T / "qwen-venv").exists(): junction(T / "qwen-venv", BORROW / "qwen-venv")
    c = card()
    if not (T / "qwen-venv/Scripts/python.exe").exists() or not (T / "qwen-venv/ok").exists() and not BORROW: py = venv("qwen-venv", "need_voice.txt", i, ("--extra-index-url", "https://download.pytorch.org/whl/cu124"), 5.5); run([py, "-c", "import torch, qwen_tts, faster_whisper, librosa"], i); (T / "qwen-venv/ok").write_text("ok")
    return f"Runs on your {c[0]}" + (f", but it has only {c[1]:.0f} GB: close other programs while voices are recorded" if c[1] < 7.5 else "") if c else "There is no NVIDIA card here. Voices and pictures work, but take many times longer."
def models(i):
    """One file after the other: several at once trip over each other on a Windows that doesn't allow links (found in the test on Dec 29, 2026)."""
    if BORROW and not (T / "hf/hub").exists(): (T / "hf").exists() and not any((T / "hf").iterdir()) and (T / "hf").rmdir(); (T / "hf").mkdir(exist_ok=True); junction(T / "hf/hub", BORROW / "hf/hub")
    if BORROW: return "Uses the voices that are here already"
    run([T / "qwen-venv/Scripts/python.exe", "-c", "import sys\nfrom huggingface_hub import snapshot_download\n[print(snapshot_download(m, max_workers=1), flush=True) for m in sys.argv[1:]]", *MODELS], i, env={"HF_HOME": str(T / "hf"), "HF_HUB_DISABLE_SYMLINKS_WARNING": "1"}, watch=lambda: f"{weigh(T / 'hf') / 1e9:.1f} of about 9 GB"); return "Any voice you describe can be made"
def test(i):
    """A whole tiny film: an invented voice says three sentences, Blender draws them, captions and sound come on top."""
    if "--no-test" in A: return "Left out"
    b = "xsetuptest"; v = f"{b}-001"; d = P / "channels" / b; out = P / f"videos/final/{v}/{v}.mp4"; q = T / "qwen-venv/Scripts/python.exe"; E = {"HF_HOME": str(T / "hf"), **({} if card() else {"CUDA_VISIBLE_DEVICES": "-1"})}
    if out.exists(): return "Works. Look at it: " + str(out)
    shutil.rmtree(T / f"renders/bw3d/{v}", ignore_errors=True)               # a second try starts from the beginning: a new voice has other times
    for x in ("spoken", "stories", "assets/voice", "posting"): (d / x).mkdir(parents=True, exist_ok=True)
    (d / "test.json").write_text(json.dumps({"name": "Setup test"})); (d / f"spoken/{v}.txt").write_text("Hello! This is your new studio.\nEverything on this computer works.\nNow tell me about your channel!\n", encoding="utf8"); (d / f"stories/{v}.json").write_text(json.dumps({"title": "Setup test", "description": "Only a test.", "kind": "short", "first_comment": "x"}))
    say(i, "Inventing a voice"); run([q, "automation/channels/voice.py", b, "--say", "A friendly young woman, warm and clear, a little excited, speaks at a relaxed pace."], i, cwd=P, env=E); say(i, "Recording three sentences"); run([q, "automation/voice_qwen.py", f"channels/{b}/spoken/{v}.txt", "--no-cta", *([] if card() else ["--cpu"])], i, cwd=P, env=E); run([q, "automation/word_times.py", d / f"assets/voice/{v}.json"], i, cwd=P, env=E)
    e = P / "automation/town3d/episodes/xsetuptest_001.py"; e.write_text(f'"""The test film of the installer."""\nfrom quick import *\nCK = None\nq(1, "", "S day", "hero 0 1 0 wave happy", "", "two")\nq(1, "this", "S day", "hero -1.6 1.4 20 cheer happy; mom 1.8 1.4 -20 clasp proud", "", "wide")\nq(2, "", "K day", "hero 0 3 0 idle>jump@works awe>laugh@works", "table 0 5 0", "mid")\nq(3, "", "S sunset", "hero 0 1 0 point happy", "", "close")\nq(3, "channel", "S sunset", "hero -1.4 1.6 20 cheer laugh; mom 1.6 1.6 -20 cheer laugh", "", "wide")\nfinish("{v}", "playful 1", "ding 2.works")\n', encoding="utf8")
    B = [T / "blender/blender.exe", "-b", "--factory-startup", "-P", "automation/town3d/play.py", "--", "xsetuptest_001"]; fr = T / f"renders/bw3d/{v}"; say(i, "Planning the pictures"); run([*B, "dry"], i, cwd=P); run([*B, "cues"], i, cwd=P); cu = T / f"town3d/{v}_cues.json"
    if not cu.exists(): raise Stop("Blender couldn't build the test scene.")
    n = int(json.loads(cu.read_text())["end"] * 30); run([*B, "film", fr, *(["--card", "--w", 720, "--spp", 12] if card() else ["--w", 360, "--spp", 6]), "--threads", 5], i, cwd=P, watch=lambda: f"Picture {len(list(fr.glob('f*.jpg')))} of {n}" if fr.exists() else None)
    say(i, "Captions and sound"); run([T / "img-venv/Scripts/python.exe", "automation/town3d/finish.py", v, fr, out], i, cwd=P)
    if not out.exists() or out.stat().st_size < 200000: raise Stop("The test film didn't get finished.")
    shutil.rmtree(fr, ignore_errors=True); e.unlink(); return "Works. Look at it: " + str(out)
def main():
    global LOG; os.system("")
    if ctypes.windll.kernel32.GetDriveTypeW(ROOT.anchor) != 3: sys.exit("Please choose a folder on a fixed disk of this computer.")
    if " " in str(ROOT): sys.exit("The folder must not have a space in its name.")
    if free() < (6 if BORROW else 40) and not (T / "hf").exists(): sys.exit(f"Only {free():.0f} GB are free. The Studio needs about 40 GB, better 60.")
    T.mkdir(parents=True, exist_ok=True); LOG = open(T / "setup.log", "a", encoding="utf8"); old = {s["id"]: s for s in (json.loads((T / "setup.json").read_text(encoding="utf8"))["steps"] if (T / "setup.json").exists() else [])}
    if len([1 for s in old.values() if s["state"] == "done"]) == len(STEPS) and "--again" not in A: old.pop("files", None); old.pop("studio", None)      # everything was there: only bring the programs up to date
    for s in S["steps"]:
        if old.get(s["id"], {}).get("state") == "done" and s["id"] != "files": s.update(old[s["id"]])
    write(); print(f"\n  The Studio goes into {ROOT}\n"); bad = []
    for i, name in STEPS:
        s = at(i)
        if s["state"] == "done": print(f"  ok   {name}"); continue
        print(f"  ...  {name}"); s.update(state="now"); s.pop("said", None); write(); t = time.time(); print(f"--- {i} {time.strftime('%H:%M:%S')}", file=LOG, flush=True)
        try: said = globals()[i](i); s.update(state="done", said=said, took=round(time.time() - t)); print(f"\r  ok   {name}, {round(time.time() - t)} seconds{'. ' + said if said else ''}{' ' * 30}")
        except (Stop, OSError, subprocess.SubprocessError, StopIteration) as e:
            s.update(state="bad", said=str(e) if isinstance(e, Stop) else f"{type(e).__name__}: {str(e)[:160]}"); print(f"\r  !!   {name}: {s['said']}{' ' * 20}"); bad.append(i)
            if i in ("files", "studio"): write(); break
        write()
        if bad and i == "models": break                                    # without a voice or Blender there is nothing to test
    S["finished"] = not bad; write(); print("\n  Everything is ready. The Studio is open in your browser, page Channels.\n" if not bad else "\n  Not everything worked. Start this again, it only repeats what is missing.\n  Still stuck? Open tools\\setup.log in Claude or Codex and ask what is wrong.\n"); sys.exit(bool(bad))
if __name__ == "__main__": main()
