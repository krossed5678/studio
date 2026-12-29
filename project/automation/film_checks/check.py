"""Run from content-operation. Local, CPU only. No network, rendering or posting.
python automation/film_checks/check.py xname-001 [--draft]
Inspect the new JPG, then run the same command with --review and zero or more
quoted "m:ss observation" arguments. Review is additive. A new master gets a new check.
"""
import argparse, contextlib, ctypes, io, json, math, os, re, runpy, subprocess, sys, time
from pathlib import Path
START = time.monotonic()
HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[1]
TOOLS = Path("C:/Studio/tools")
BL = ROOT / "automation/town3d"
REPORT = ROOT / "reports/town3d/checks"
CHANNEL = ROOT / "channels/channel-01"
sys.path[:0] = [str(ROOT / "automation"), str(ROOT / "automation/channels")]; import home, shelf
PY = TOOLS / "qwen-venv/Scripts/python.exe"
PENDING = "0:00 The picture sheet still needs a visual review."
os.environ.update(CUDA_VISIBLE_DEVICES="-1", HF_HUB_OFFLINE="1", TRANSFORMERS_OFFLINE="1",
                  HF_HUB_DISABLE_TELEMETRY="1", OMP_NUM_THREADS="1", MKL_NUM_THREADS="1",
                  OPENBLAS_NUM_THREADS="1", PYTHONDONTWRITEBYTECODE="1", TOKENIZERS_PARALLELISM="false")
sys.dont_write_bytecode = True
if os.name == "nt":
    k = ctypes.windll.kernel32
    if not k.SetPriorityClass(ctypes.c_void_p(-1), 0x40):
        raise OSError("Could not set idle priority")
if __name__ == "__main__" and Path(sys.executable).resolve() != PY.resolve():
    raise SystemExit(subprocess.call([str(PY), "-B", str(Path(__file__).resolve()), *sys.argv[1:]],
                                    cwd=ROOT, creationflags=subprocess.IDLE_PRIORITY_CLASS))
def read(p):
    return json.loads(p.read_text(encoding="utf-8-sig"))
def stamp(s):
    n = max(0,int(s))
    return f"{n//60}:{n%60:02d}"
def write(path, problems, movement, seconds):
    out = dict(ok=not problems, problems=list(dict.fromkeys(problems)),
               movement=round(movement,1) if movement is not None else None,
               seconds=round(seconds,3))
    tmp = path.with_suffix(".json.tmp")
    tmp.write_text(json.dumps(out,ensure_ascii=False,allow_nan=False)+"\n",encoding="utf8")
    os.replace(tmp,path)
    print(json.dumps(out),f"({time.monotonic()-START:.1f}s)")
def movement_score(video):
    # The production module is a command-line script. Import its actual computed scalar.
    old = sys.argv
    try:
        sys.argv = [str(BL/"measure.py"),str(video)]
        with contextlib.redirect_stdout(io.StringIO()):
            namespace = runpy.run_path(sys.argv[0],run_name="__main__")
        v = float(namespace["move"])
        if not math.isfinite(v):raise ValueError("movement unavailable")
        return v
    finally:
        sys.argv = old
def detect(log, seconds, issues):
    still = None
    for line in log.splitlines():
        mark = re.search(r"freeze_start:\s*(-?[\d.]+)",line)
        if mark:still = max(0,float(mark[1]))
        end = re.search(r"freeze_duration:\s*([\d.]+)",line)
        if end and still is not None:
            if float(end[1])>1.2:issues.append(f"{stamp(still)} Nothing moves for {float(end[1]):.1f} seconds.")
            still=None
        m = re.search(r"black_start:([\d.]+).*?black_duration:([\d.]+)",line)
        if m and float(m[2])>.2:issues.append(f"{stamp(float(m[1]))} Black picture for {float(m[2]):.2f} seconds.")
    if still is not None and seconds-still>1.2:
        issues.append(f"{stamp(still)} The picture stays still for the last {seconds-still:.1f} seconds.")
def inspect_media(video, seconds, has_sound, jpg, issues):
    from PIL import Image, ImageDraw, ImageFont
    import imageio_ffmpeg
    # Check every frame, then sample one per second for the sheet. FFmpeg and
    # the other passes run serially with software decoding only.
    cmd = [imageio_ffmpeg.get_ffmpeg_exe(),"-nostdin","-hide_banner","-nostats","-xerror",
           "-threads","2","-filter_threads","2","-hwaccel","none","-i",str(video),
           "-map","0:v:0","-vf","blackdetect=d=0.2:pic_th=0.98,freezedetect=n=-53dB:d=1.2,"
           "select=not(eq(floor(t)\\,floor(prev_selected_t)))+isnan(prev_selected_t),scale=160:284:flags=area",
           "-fps_mode","passthrough","-pix_fmt","rgb24","-threads","1","-f","rawvideo","pipe:1"]
    if has_sound:cmd += ["-map","0:a:0","-af","loudnorm=I=-14:TP=-1.0:LRA=11:print_format=json","-f","null","-"]
    p=subprocess.run(cmd,stdout=subprocess.PIPE,stderr=subprocess.PIPE,timeout=78)
    log=p.stderr.decode(errors="replace")
    if p.returncode:raise RuntimeError(log[-480:])
    detect(log,seconds,issues)
    if has_sound:
        m=re.search(r'\{\s*"input_i"[^{}]+\}',log,re.S)
        if not m:issues.append("0:00 Could not measure the sound level.")
        else:
            meter=json.loads(m[0])
            loud,peak=float(meter["input_i"]),float(meter["input_tp"])
            print(f"Integrated {loud:.2f} LUFS, true peak {peak:.2f} dBTP")
            if not -15.5<=loud<=-12.5:issues.append(f"0:00 Overall sound is {loud:g} LUFS. Target is -14.")
            if not peak<-.5:issues.append(f"0:00 Sound peaks at {peak:g} dB. Keep below -0.5.")
    size=160*284*3
    frames=len(p.stdout)//size
    if not frames or len(p.stdout)%size:raise ValueError("Incomplete picture strip")
    sheet=Image.new("RGB",(1600,math.ceil(frames/10)*284),(22,21,28))
    font=ImageFont.truetype("C:/Windows/Fonts/arialbd.ttf",14)
    for n in range(frames):
        im=Image.frombytes("RGB",(160,284),p.stdout[n*size:(n+1)*size])
        d=ImageDraw.Draw(im)
        d.rectangle((0,0,39,18),fill=(16,15,19))
        d.text((3,1),stamp(n),font=font,fill="white")
        sheet.paste(im,(n%10*160,n//10*284))
    tmp=jpg.with_suffix(".jpg.tmp")
    sheet.save(tmp,format="JPEG",quality=93,subsampling=0)
    os.replace(tmp,jpg)
    print(f"{frames} pictures, {jpg.name}")
def number(n):
    a="zero one two three four five six seven eight nine ten eleven twelve thirteen fourteen fifteen sixteen seventeen eighteen nineteen".split()
    if n<20:return [a[n]]
    if n<100:return ["zero ten twenty thirty forty fifty sixty seventy eighty ninety".split()[n//10]]+(number(n%10) if n%10 else [])
    if n>999999:return [str(n)]
    unit,name=(100,"hundred") if n<1000 else (1000,"thousand")
    return number(n//unit)+[name]+(number(n%unit) if n%unit else [])
def words(s):
    w=re.findall(r"[a-z]+|\d+",s.lower().replace("’","").replace("'","").replace(",",""))
    return [u for t in w for u in (number(int(t)) if t.isdigit() else [t])]
def alignment(ref, hyp):
    # Unit-cost word edits. A substitution, omission or extra word counts once.
    grid=[list(range(len(hyp)+1))]
    for i,x in enumerate(ref,1):
        prev=grid[-1];row=[i]
        for j,y in enumerate(hyp,1):
            row.append(min(prev[j-1]+(x!=y),prev[j]+1,row[-1]+1))
        grid.append(row)
    i,j=len(ref),len(hyp);wrong=set()
    while i or j:
        if i and j and grid[i][j]==grid[i-1][j-1]+(ref[i-1]!=hyp[j-1]):
            if ref[i-1]!=hyp[j-1]:wrong.add(i-1)
            i-=1;j-=1
        elif i and grid[i][j]==grid[i-1][j]+1:i-=1;wrong.add(i)
        else:j-=1;wrong.add(max(0,i-1))
    return max(0,1-grid[-1][-1]/max(1,len(ref))),wrong
def voice(video,lines,cues,issues):
    from faster_whisper import WhisperModel
    model=WhisperModel("small.en",device="cpu",compute_type="int8",cpu_threads=3,
                       num_workers=1,local_files_only=True)
    import numpy as np, imageio_ffmpeg
    data=subprocess.check_output([imageio_ffmpeg.get_ffmpeg_exe(),'-v','error','-nostdin','-threads','1','-i',str(video),'-map','0:a:0','-vn','-ac','1','-ar','16000','-f','f32le','-'],timeout=15)
    seg,_=model.transcribe(np.frombuffer(data,dtype='<f4').copy(),language="en",task="transcribe",beam_size=3,
                           temperature=0.0,condition_on_previous_text=False,word_timestamps=True)
    heard=[w for s in seg for w in (s.words or [])]
    hyp=[t for w in heard for t in words(w.word)]
    ref=[];lineids=[]
    for n,l in enumerate(lines):
        ws=words(l);ref.extend(ws);lineids.extend([n]*len(ws))
    score,wrong=alignment(ref,hyp)
    misses=sorted(set(lineids[i] for i in wrong if i<len(lineids)))
    print(f"Speech {score:.2%} of {len(ref)} words. Lines to compare:",[n+1 for n in misses])
    if score<.95:
        if not hyp:issues.append("0:00 Whisper could not hear any words.")
        for n in misses:
            at=cues[n]["start"] if n<len(cues) else 0
            issues.append(f"{stamp(at)} Check the words on line {n+1}. Speech match {score:.1%}.")
def posting(i,lines,duration,issues):
    if re.fullmatch(home.NEW,i):
        issues.extend("0:00 Missing: "+x+"." for x in shelf.check(shelf.story(i),shelf.channel(home.brand(i)).get("profile") or {}))
        return
    post=next((x for x in [y for f in sorted((CHANNEL/"posting").glob("new_stories_*.json")) for y in read(f)] if x["id"]==i),{})
    text=words(" ".join(lines))
    follow=words("Follow Town Tales for tomorrow's rule.")
    if text[-len(follow):]==follow:text=text[:-len(follow)]
    want=words(post.get("cta_video") or "")
    if not want or text[-len(want):]!=want:
        issues.append(f"{stamp(duration)} The ending does not match the story's call to action.")
    title=(post.get("title") or "").strip()
    if not title or len(title)>100:issues.append("0:00 Use a title of 1 to 100 characters.")
    for key in ["description","first_comment"]:
        if not (post.get(key) or "").strip():issues.append(f"0:00 Missing {key.replace('_',' ')}.")
def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument("id",type=str)
    parser.add_argument("--draft",action="store_true")
    parser.add_argument("--review",nargs="*",metavar="M:SS finding")
    a=parser.parse_args();i=a.id
    if not re.fullmatch(r"C01-20\d{6}-(6[1-9]|[7-9]\d|1\d\d)|"+home.NEW,i) or a.draft and i[-2:]!="61":parser.error("Use a Town ID from 61 on, or one of an added channel. Draft = 61 only.")
    REPORT.mkdir(parents=True,exist_ok=True)
    name="draft-test" if a.draft else i
    js=REPORT/(name+".json");jpg=REPORT/(name+".jpg")
    video=ROOT/(f"reports/town3d/drafts/{i}_draft.mp4" if a.draft else f"videos/final/{i}/{i}.mp4")
    if not video.is_file():parser.error("No finished file yet. Nothing written.")
    if a.review is not None:
        if not js.exists() or not jpg.exists() or video.stat().st_mtime>jpg.stat().st_mtime:
            parser.error("Check the latest video and inspect its sheet first.")
        if any(not re.match(r"^\d+:\d\d .+",s) for s in a.review):parser.error("Use m:ss and an observation.")
        old=read(js)
        notes=[s for s in old["problems"] if s!=PENDING]+[s.replace(" "," Visual check — ",1) for s in a.review]
        write(js,notes,old["movement"],old["seconds"])
        return
    import av
    before=video.stat()
    issues=[]
    with av.open(str(video)) as media:
        stream=media.streams.video[0]
        fps=float(stream.average_rate or 0)
        seconds=float(stream.duration*stream.time_base) if stream.duration is not None else media.duration/1e6
        sound=bool(media.streams.audio)
        if (stream.codec_context.width,stream.codec_context.height)!=(1080,1920):issues.append(f"0:00 Picture is {stream.codec_context.width} by {stream.codec_context.height}. Need 1080 by 1920.")
        if abs(fps-30)>.001:issues.append(f"0:00 Video runs at {fps:.3f} frames per second. Need 30.")
        if not sound:issues.append("0:00 No sound track.")
        elif media.streams.audio[0].duration:
            au=media.streams.audio[0];secs=float(au.duration*au.time_base)
            if abs(seconds-secs)>.5:issues.append(f"{stamp(min(secs,seconds))} Sound and picture end at different times.")
    cuefile=TOOLS/f"town3d/{i}_cues.json"
    cu=read(cuefile) if cuefile.exists() else {}
    if "end" not in cu:issues.append("0:00 Missing the expected running time.")
    elif abs(seconds-cu["end"])>.5:
        issues.append(f"{stamp(min(seconds,cu['end']))} Video lasts {seconds:.1f} seconds. Expected {cu['end']:.1f}.")
    lines=(home.folder(i)/f"spoken/{i}.txt").read_text(encoding="utf-8-sig").splitlines()
    timings=read(home.folder(i)/f"assets/voice/{i}.json")["cues"]
    posting(i,lines,cu.get("ask",seconds),issues)
    movement=movement_score(video)
    if movement<12:issues.append(f"0:00 Movement is {movement:.1f} overall. Aim for at least 12.")
    previous=read(js) if js.exists() and jpg.exists() and before.st_mtime<=jpg.stat().st_mtime else None
    inspect_media(video,seconds,sound,jpg,issues)
    if sound:voice(video,lines,timings,issues)
    after=video.stat()
    if (before.st_size,before.st_mtime_ns)!=(after.st_size,after.st_mtime_ns):raise RuntimeError("Master changed during the check. Check again after it finishes.")
    if previous and PENDING not in previous["problems"]:
        for s in previous["problems"]:
            if "Visual" in s or "Picture review" in s:issues.append(s)
    else:issues.append(PENDING)
    write(js,issues,movement,seconds)
if __name__=="__main__":main()
