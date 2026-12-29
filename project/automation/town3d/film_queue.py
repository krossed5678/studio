"""One supervisor. While one film is drawn, one CPU finisher puts the film before it together, and the next story gets ready:
its sounds are planned, and for the last pictures up to two painters already load the town and wait for the signal (Dec 29: the graphics card used to be idle for two minutes between two films).
   python automation/town3d/handover_test.py      tests all of this with pretend painters"""
from pathlib import Path
import ast
import collections
import ctypes
import json
import os
import subprocess
import time

def no_photos(path):
    """Only skip a literal, unmodified empty PHOTOS declaration. Unknown means render."""
    try:
        module = ast.parse(path.read_text(encoding="utf-8-sig"))
    except (SyntaxError, OSError, ValueError):
        return False
    refs = [x for x in ast.walk(module) if isinstance(x,ast.Name) and x.id == "PHOTOS"]
    if not refs:                                       # stories written with quick.py: photos only exist when they are handed over by name
        quick = any(isinstance(x,ast.ImportFrom) and x.module == "quick" for x in ast.walk(module))
        text = {x.value for x in ast.walk(module) if isinstance(x,ast.Constant) and isinstance(x.value,str)}
        return quick and "PHOTOS" not in text and not any(isinstance(x,ast.keyword) and x.arg in ("photos",None) for x in ast.walk(module))
    return len(refs) == 1 and any(
        isinstance(node,ast.Assign) and node.targets == refs and isinstance(node.value,ast.Dict)
        and not node.value.keys for node in module.body)

def all_frames(fr, count):
    if not fr.is_dir() or count <= 0:
        return False
    # Unrelated and temporary files must never replace a missing numbered frame.
    with os.scandir(fr) as items:
        names = {p.name for p in items if p.name.endswith(".jpg") and p.is_file()
                 and len(p.name)==10 and p.name.startswith("f") and p.stat().st_size > 0}
    return len(names) >= count and all(f"f{i:05d}.jpg" in names for i in range(count))

def next_step(n, job):
    if not job.get("ready") or job.get("paused") or job.get("failed"):
        return None
    master=n.ROOT/"videos/final"/job["id"]/(job["id"]+".mp4")
    if master.is_file() and master.stat().st_size>5e6:
        return None
    for step, done, _ in n.steps(job):
        if not done():
            return step
    return None

def command(n, job, step):
    ep = job["ep"]
    key = job["id"]
    frames = n.RENDERS/key
    if step=="video":
        target = n.ROOT / "videos/final" / key / (key+".mp4")
        return [[n.IMG, "-B", str(n.H/"finish.py"), key, str(frames), str(target), "--atomic-pair"]]
    if step=="sound plan":
        return [n.play(ep,"cues")]
    if step=="wall photos":
        frames.mkdir(parents=True,exist_ok=True)
        if no_photos(n.H/"episodes"/(ep+".py")):
            n.say(key, "no wall photographs, skipped Blender setup")
            return []
        return [n.play(ep,"photos","--card")]
    if step!="pictures":
        raise ValueError(step)
    lv = dict(n.level()); lv.update(painters(n, key)); par = lv["par"]
    cmd = n.play(ep,"film",frames,"--card","--w",720,"--spp",12,"--threads",lv["threads"],"--rest",lv["rest"])
    return [cmd + ["--part",f"{k}/{par}"] for k in range(par)]

def painters(n, key):
    """Painters and threads for one story. At full power odd stories get three and even ones four, until the log shows which is faster (Dec 28: four, Dec 29: three)."""
    lv = n.level()
    if n.power()==4: lv = dict(par=3, threads=4) if int(key[-2:]) % 2 else dict(par=4, threads=5)
    return dict(par=max(1, min(n.PAR, lv["par"])), threads=lv["threads"])

def drawn(n, job):
    d = n.RENDERS/job["id"]
    return sum(1 for p in os.scandir(d) if len(p.name)==10 and p.name.endswith(".jpg")) if d.is_dir() else 0

def start(n, job, step):
    procs = []
    task = (job, step, time.monotonic(), procs, n.power(), drawn(n, job) if step=="pictures" else 0)
    n.say(job["name"], "-", step)
    try:
        for k,cmd in enumerate(command(n,job,step)):
            cpu = step=="video"
            name = "night-finish.out" if cpu else f"night{k}.out"
            flags = subprocess.IDLE_PRIORITY_CLASS | subprocess.CREATE_NO_WINDOW if cpu and not n.IDLE & subprocess.NORMAL_PRIORITY_CLASS else n.flags()
            with n.LOG.with_name(name).open("a",encoding="utf8") as log:
                print(job["id"],step,"worker",k,flush=True,file=log)
                procs.append(subprocess.Popen(cmd,cwd=n.ROOT,creationflags=flags,
                                  stdout=log,stderr=subprocess.STDOUT))
        return task
    except BaseException:
        cancel(task)
        raise

def cancel(task):
    # Only children launched by this supervisor, including their encoder subprocesses.
    for p in task[3]:
        if p.poll() is None:
            subprocess.run(["taskkill","/pid",str(p.pid),"/t","/f"],capture_output=True,
                           creationflags=subprocess.CREATE_NO_WINDOW,timeout=10)
    for p in task[3]:
        p.wait(timeout=10)

LEAD=float(os.environ.get("BW_LEAD",80))              # seconds two painters need to load the town
def free_memory():
    """Gigabytes of memory nobody uses."""
    class M(ctypes.Structure):
        _fields_=[("n",ctypes.c_ulong),("load",ctypes.c_ulong)]+[(k,ctypes.c_ulonglong) for k in "abcdefg"]
    m=M(); m.n=ctypes.sizeof(m)
    ctypes.windll.kernel32.GlobalMemoryStatusEx(ctypes.byref(m))
    return m.b/2**30

def pieces(n, job, cmds, first):
    out=[]
    for k,cmd in enumerate(cmds):
        with n.LOG.with_name(f"night{first+k}.out").open("a",encoding="utf8") as log:
            print(job["id"],"pictures worker",first+k,flush=True,file=log)
            out.append(subprocess.Popen(cmd,cwd=n.ROOT,creationflags=n.flags(),stdout=log,stderr=subprocess.STDOUT))
    return out

def get_ready(n, job):
    """Painters for the next story: they load everything and wait for the file go.flag. As many as fit into memory, at most two: two already draw almost as fast as four."""
    cmds=command(n,job,"pictures"); k=min(2,len(cmds),int((free_memory()-2.5)/1.8))
    if k<1: return None
    flag=n.RENDERS/job["id"]/"go.flag"; flag.parent.mkdir(parents=True,exist_ok=True); flag.unlink(missing_ok=True)
    n.say(job["name"],"gets ready,",k,"painters load the town")
    return (job,"pictures",time.monotonic(),pieces(n,job,[c+["--hold",str(flag)] for c in cmds[:k]],4),n.power(),drawn(n,job))

def go(n, task):
    """The film before is drawn: the waiting painters begin, the others follow."""
    job,_,_,procs,power,before=task
    n.say(job["name"],"-","pictures")
    (n.RENDERS/job["id"]/"go.flag").write_text("go",encoding="ascii")
    return (job,"pictures",time.monotonic(),procs+pieces(n,job,command(n,job,"pictures")[len(procs):],len(procs)),power,before)

def nearly_done(n, job, seen):
    """True when the last pictures take about as long as loading the next town."""
    now=time.monotonic(); have=drawn(n,job); seen.append((now,job["id"],have))
    old=next((x for x in seen if x[1]==job["id"] and now-x[0]<150),None)
    try: need=int(json.loads((n.TOOLS/f"town3d/{job['id']}_cues.json").read_text(encoding="utf8"))["end"]*30)
    except (OSError,ValueError,KeyError): return False
    if not old or now-old[0]<LEAD/8 or have<=old[2]: return False
    return (need-have)/((have-old[2])/(now-old[0]))<=LEAD

def complete(n, task):
    job, step, t, procs, power, before = task
    ok = all(p.returncode==0 for p in procs)
    if ok and step=="wall photos":
        (n.RENDERS/job["id"]/"photos.ok").write_text("ok",encoding="ascii")
    done = next(d for name,d,_ in n.steps(job) if name==step)
    if ok and done():
        n.say(job['id'],step,"finished in",round((time.monotonic()-t)/60,2),"min",
              *([f"({drawn(n,job)-before} pictures, power {power}, {painters(n,job['id'])['par']} painters)"] if step=="pictures" else []))
        return
    # Keep a paused job intact. A real failure is retried once, then isolated.
    with n.queue_update() as entries:
        item=next((x for x in entries if x["id"]==job["id"]),None)
        if not item or not item.get("ready") or item.get("paused"):
            return
        tries=item.setdefault("tries",{})
        if tries.get(step,0)<1:
            tries[step]=1
            n.say(job["id"],step,"not finished, one more try")
        else:
            item.update(ready=False,failed=step)
            n.say("PROBLEM:",job["name"],step,"- see",
                  "night-finish.out" if step=="video" else "night0.out")

def supervise(n):
    active={}; seen=collections.deque(maxlen=120)
    overlap=os.environ.get("BW_OVERLAP","1")!="0"
    try:
        while True:
            jobs=json.loads(n.Q.read_text(encoding="utf8"))
            by_id={j["id"]:j for j in jobs}
            busy=bool(n.game()) or n.voices() or not (n.NOW or n.night())
            for lane,task in list(active.items()):
                job=by_id.get(task[0]["id"],{})
                if lane=="next" and any(p.poll() is not None for p in task[3]):
                    cancel(task)                       # a waiting painter ended by itself: the usual way takes over
                    n.say("the waiting painters ended early",task[0]["id"])
                elif all(p.poll() is not None for p in task[3]):
                    complete(n,task)
                elif busy or not job.get("ready") or job.get("paused"):
                    cancel(task)
                    n.say("stopped for the owner",task[0]["id"],task[1])
                elif task[1]=="pictures" and task[4]!=n.power():
                    cancel(task)                       # finished pictures stay, it goes on with more or fewer painters
                    n.say("stopped to change the power to",n.power(),"of 4",task[0]["id"])
                else:
                    continue
                del active[lane]
                # Stop scheduling from this stale snapshot after a completion or pause.
                break
            else:
                if not any(j.get("ready") and not j.get("failed") for j in jobs) and not active:
                    return
                if busy:
                    n.wait(started=True)
                    continue
                active_ids={task[0]["id"] for task in active.values()}
                pending=False
                if "next" in active and "draw" not in active:
                    first=next((j for j in jobs if (st:=next_step(n,j)) and st!="video" and j["id"] not in {t[0]["id"] for l,t in active.items() if l!="next"}),None)
                    if first and first["id"]==active["next"][0]["id"]:
                        active["draw"]=go(n,active.pop("next"))
                    else:                              # another story goes first now
                        cancel(active.pop("next"))
                    continue
                waits=True                             # only the very next story gets ready, not the whole list
                for job in jobs:
                    if job["id"] in active_ids:
                        continue
                    step=next_step(n,job)
                    if step is None:
                        continue
                    pending=True
                    if step in ("voice","word times"):
                        continue
                    lane="finish" if step=="video" else "draw"
                    if lane=="draw" and "draw" in active and overlap and waits:
                        waits=False
                        if active["draw"][1]=="pictures" and "next" not in active and "prep" not in active:
                            if step=="sound plan" or step=="wall photos" and no_photos(n.H/"episodes"/(job["ep"]+".py")):
                                active["prep"]=start(n,job,step)
                            elif step=="pictures" and nearly_done(n,active["draw"][0],seen):
                                ready=get_ready(n,job)
                                if ready: active["next"]=ready
                    if lane in active or (active and not overlap):
                        continue
                    active[lane]=start(n,job,step)
                    break
                if not active and not pending:
                    return
                time.sleep(1.5 if active else 10)
    finally:
        for task in active.values():
            cancel(task)
