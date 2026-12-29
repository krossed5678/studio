"""The scheduler of the added channels (channels/xname, see shelf.py): gives every finished video the next free time of its channel, uploads it to YouTube, writes the first comment, and notices what is missing.
The Studio starts it every 10 minutes. TikTok and Instagram are done by tt.py and ig_post.py, which read the same shelf.
  PY=C:/Studio/tools/yt-venv/Scripts/python.exe
  $PY automation/channels/post.py          looks only
  $PY automation/channels/post.py --go     also plans, uploads and comments. Only with the owner's switch "Scheduler" on
Rules: a channel that asks before posting waits for "Looks good" in the Studio. Nothing is uploaded twice. A video deleted on YouTube stays deleted. A time changed on YouTube wins.
Result for the Studio: content-ops-tools/shelves.json"""
import datetime as dt, os, re, subprocess, sys, time
from pathlib import Path
sys.path[:0] = [str(Path(__file__).resolve().parent), str(Path(__file__).resolve().parents[1] / "youtube")]
import shelf as S, home
sys.stdout.reconfigure(encoding="utf-8", errors="replace"); GO = "--go" in sys.argv; OUT = S.T / "shelves.json"; LOW = subprocess.BELOW_NORMAL_PRIORITY_CLASS | subprocess.CREATE_NO_WINDOW
R = S.R; now = time.time(); old = S.J(OUT, {}) or {}; log = old.get("log", []); needs, soon, kits, plan = [], [], {}, {}; LEAD = 3000                    # YouTube wants at least half an hour
def nice(t): d = dt.datetime.fromtimestamp(t); return d.strftime("%b ") + str(d.day) + d.strftime(", %I:%M %p").replace(" 0", " ").replace(":00", "")
def cut(t, n=58): t = re.sub(r"\s*#\w+", "", t).strip(); return t if len(t) <= n else t[:n].rsplit(" ", 1)[0].rstrip(" ,.") + "…"
def did(text, ep=None): log.append({"t": round(time.time()), "text": text, "id": ep}); print("DID", text, flush=True)
def need(who, text, by=None, ep=None, go=None): needs.append({"who": who, "text": text, "by": by and round(by * 1000), "id": ep, **({"go": go} if go else {})}); print("NEED", who, text)
def would(text, ep=None): soon.append({"t": round(now * 1000), "text": text, "id": ep, "now": True}); print("WOULD", text)
def gather(b, c, d):
    """Finished films get their texts and a time. A video that still waits for the owner's look moves on when its time comes too close."""
    p = c["profile"]; have = {v["ep"]: v for v in d["videos"]}; taken = [S.ts(v["publishAt"]) for v in d["videos"] if not v.get("gone")]; free = {k: S.slots(p, k, now + LEAD, taken) for k in ("short", "long")}; ch = False
    for v in d["videos"]:
        if v.get("videoId") or v.get("gone") or S.ts(v["publishAt"]) > now + 1800 or "youtube" not in p["platforms"] and v.get("approved"): continue
        t = next(free[v["kind"]], None)
        if t is None: continue
        if GO: did(f"{cut(v['title'])} moves to {nice(t)}, because {'nobody had looked at it' if not v.get('approved') else 'it was not on YouTube in time'}.", v["ep"]); v["publishAt"] = S.zulu(t); ch = True
        else: would(f"move {cut(v['title'])} to {nice(t)}", v["ep"])
    for s in S.stories(b):
        i, f = s["id"], S.film(s["id"]); bad = S.check(s, p); x = S.texts(s, p); kind = s.get("kind") if s.get("kind") in ("short", "long") else "short"; at = None
        if i not in have:
            t = next(free[kind], None)
            if t is None: need("you", f"{c['name']} has no times for {'long videos' if kind == 'long' else 'Shorts'}. Add them on the page Channels.", None, i, "channels"); continue
            at = t; plan[i] = {"at": round(t * 1000)}
            if f and now - f.stat().st_mtime > 60 and not bad:
                if GO:
                    v = {"ep": i, "kind": kind, "file": f"videos/final/{i}/{i}.mp4", **{k: x[k] for k in ("title", "description", "caption", "tiktok", "comment", "tags")}, "poll": s.get("poll"), "publishAt": S.zulu(t), "approved": not p["ask_before_posting"], **({"approvedOn": f"the profile of the channel, saved {c.get('saved')}: goes up by itself"} if not p["ask_before_posting"] else {})}
                    d["videos"].append(v); have[i] = v; ch = True; did(f"{cut(x['title'])} is planned for {nice(t)}{', as soon as you say it looks good' if p['ask_before_posting'] else ''}.", i)
                else: would(f"plan {cut(x['title'])} for {nice(t)}", i)
            elif f and bad: need("claude", f"{cut(x['title']) or i} is finished, but {' and '.join(bad)} {'is' if len(bad) == 1 else 'are'} missing.", t, i)
        elif not have[i].get("videoId") and GO:                                # texts that were improved before the upload count
            n = {k: x[k] for k in ("title", "description", "caption", "tiktok", "comment", "tags")}
            if any(have[i].get(k) != n[k] for k in n) and not bad: have[i].update(n); ch = True
        v = have.get(i, {}); cover = home.R and (S.FIN / i / f"{i}_{'thumbnail' if kind == 'long' else 'cover'}.jpg").exists()
        kits[i] = [["Title", 0 < len(x["title"]) <= 100], ["Description", len(x["description"]) > 20], ["Hashtags", "#" in x["description"]], ["Tags", bool(x["tags"])], ["Thumbnail" if kind == "long" else "Cover", cover], ["First comment", bool(x["comment"])], *([["Instagram caption", len(x["caption"]) <= 2200]] if kind == "short" and "instagram" in p["platforms"] else [])]
        if v and not v.get("approved") and not v.get("gone"): need("you", f"Look at {cut(x['title'])}, then it can go up.", S.ts(v["publishAt"]) - LEAD, i, "channels")
    if ch: S.keep_plan(b, d)
def youtube(b, c, d):
    """Compares with YouTube, writes first comments and thumbnails, uploads what is approved."""
    if "youtube" not in c["profile"]["platforms"]: return
    a = S.account(b, "youtube"); wait = [v for v in d["videos"] if v.get("approved") and not v.get("videoId") and not v.get("gone")]; up = [v for v in d["videos"] if v.get("videoId") and not v.get("gone")]
    if not a: return need("you", f"Connect YouTube for {c['name']}.", None, None, "channels") if wait or not up else None
    if not wait and not up: return
    import yt_public as P, yt_upload as Y
    try: yt = P.api(d); ok = any(x[0] == d["channel_id"] for x in Y.my_channel(yt))
    except (Exception, SystemExit) as e: print("sign-in", type(e).__name__); ok = False
    if not ok: return need("you", f"Google wants a new sign-in for {c['name']} on YouTube.", None, None, "accounts")
    I = {}
    for k in range(0, len(up), 50):
        for i in yt.videos().list(part="snippet,status", id=",".join(v["videoId"] for v in up[k:k + 50])).execute()["items"]: I[i["id"]] = i
    for v in up:
        i = I.get(v["videoId"]); ep = v["ep"]
        if not i:
            n = v.get("missed", 0) + 1
            if GO: S.change(ep, missed=n, **({"gone": str(dt.date.today())} if n > 1 else {}))
            if GO and n > 1: did(f"{cut(v['title'])} isn't on YouTube any more. I noted it and won't upload it again.", ep)
            continue
        s = i["status"]; at = S.ts(v["publishAt"])
        if s["privacyStatus"] == "private" and s.get("publishAt") and abs(S.ts(s["publishAt"]) - at) > 60 and GO: S.change(ep, publishAt=s["publishAt"]); did(f"{cut(v['title'])}: YouTube has another time, {nice(S.ts(s['publishAt']))}. I took it over.", ep)
        elif s["privacyStatus"] == "private" and not s.get("publishAt") and at < now - 900: need("you", f"{cut(v['title'])} should be public since {nice(at)}, but it is private. If you did that on purpose, ignore this.", at, ep)
        if s.get("uploadStatus") in ("failed", "rejected"): need("claude", f"YouTube refused {cut(v['title'])}: {s.get('failureReason') or s.get('rejectionReason')}", at, ep)
        if s["privacyStatus"] == "public" and v.get("comment") and not v.get("firstComment") and now - S.ts(i["snippet"]["publishedAt"]) < 30 * 3600:
            L = yt.commentThreads().list(part="snippet", videoId=i["id"], maxResults=100, textFormat="plainText").execute().get("items", []); mine = next((x["id"] for x in L if x["snippet"]["topLevelComment"]["snippet"].get("authorChannelId", {}).get("value") == d["channel_id"]), None)
            if mine: GO and S.change(ep, firstComment=mine)
            elif GO: r = yt.commentThreads().insert(part="snippet", body={"snippet": {"videoId": i["id"], "topLevelComment": {"snippet": {"textOriginal": v["comment"]}}}}).execute(); S.change(ep, firstComment=r["id"]); did(f"First comment posted under {cut(v['title'])}.", ep)
            else: would(f"write the first comment under {cut(v['title'])}", ep)
        th = S.FIN / ep / f"{ep}_thumbnail.jpg"
        if v["kind"] == "long" and th.exists() and v.get("thumb") != int(th.stat().st_mtime):
            if GO:
                from googleapiclient.http import MediaFileUpload
                yt.thumbnails().set(videoId=v["videoId"], media_body=MediaFileUpload(str(th), mimetype="image/jpeg")).execute(); S.change(ep, thumb=int(th.stat().st_mtime)); did(f"Thumbnail set: {cut(v['title'])}", ep)
            else: would(f"set the thumbnail of {cut(v['title'])}", ep)
    stop = old.get("limitUntil", 0); global limit; limit = stop
    for v in sorted(wait, key=lambda v: v["publishAt"]):
        if not GO: would(f"upload {cut(v['title'])} for {nice(S.ts(v['publishAt']))}", v["ep"]); continue
        if now < limit: soon.append({"t": round(limit * 1000), "text": f"Upload {cut(v['title'])} (YouTube's daily limit is reached until then)", "id": v["ep"]}); continue
        r = subprocess.run([sys.executable, str(R / "automation/youtube/yt_upload.py"), str(S.CH / b / "posting/plan.json"), "--upload", v["ep"]], cwd=R, env={**os.environ, "YT_LOCKED": "1", "PYTHONIOENCODING": "utf8"}, creationflags=LOW, capture_output=True, text=True, encoding="utf8", errors="replace", timeout=3000); o = r.stdout + r.stderr
        if "uploaded:" in o: did(f"{cut(v['title'])} is on YouTube and planned for {nice(S.ts(v['publishAt']))}.", v["ep"])
        elif "uploadLimitExceeded" in o: limit = now + 3 * 3600; did("YouTube's daily upload limit is reached. I try again in 3 hours.")
        else: need("claude", f"{cut(v['title'])} couldn't be uploaded: {o.strip()[-160:]}", S.ts(v["publishAt"]), v["ep"])
limit = old.get("limitUntil", 0)
def snap():
    """One line of numbers an hour, for the Friday review (automation/weekly/numbers_.py keeps count itself)."""
    w = Path(__file__).resolve().parents[1] / "weekly"
    if not (w / "numbers_.py").exists() or w.parents[1] != R: return                      # a practice run never writes into the real numbers
    try: sys.path.append(str(w)); import numbers_; numbers_.snap()
    except Exception as e: print("numbers", type(e).__name__, e)
def main():
    err = None; GO and snap()
    for b in S.names():
        c = S.channel(b)
        if not c.get("saved"): need("you", f"Describe {c.get('name') or b}: what is it about, who watches, how often?", None, None, "channels"); continue
        n = len(S.out_now(b)); last = S.reviewed(b)
        if dt.date.today().weekday() == 4 and n >= 3 and last != str(dt.date.today()): need("you", f"It's Friday: start the review of {c['name']} on the page Channels, it looks at the numbers and plans the next videos.", None, None, "channels")
        try: gather(b, c, S.plan(b)); youtube(b, c, S.plan(b))
        except Exception as e:
            t = f"{type(e).__name__}: {e}"; print("PROBLEM", b, t[:300])
            if "invalid_grant" in t or "RefreshError" in t: need("you", f"Google wants a new sign-in for {c['name']} on YouTube.", None, None, "accounts")
            else: err = f"{b}: {t[:160]}"; need("claude", f"The scheduler stumbled at {c['name']}: {t[:120]}")
    S.save(OUT, {"time": round(time.time() * 1000), "go": GO, "needs": needs, "soon": soon, "kits": kits, "plan": plan, "log": log[-60:], "limitUntil": limit, "error": err}); print(len(S.names()), "channels,", len(needs), "needs,", len(soon), "to do", err or "")
if __name__ == "__main__":
    if not S.names(): sys.exit(S.save(OUT, {"time": round(now * 1000), "go": GO, "needs": [], "soon": [], "kits": {}, "plan": {}, "log": log, "limitUntil": 0, "error": None}))
    import yt_upload as Y
    with Y.only_one(60) as mine: main() if mine else print("somebody else is working on YouTube right now, next time")
