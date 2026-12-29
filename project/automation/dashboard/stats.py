"""Reads views, likes and comments of our own YouTube videos (comments: only those of others, never our own; owner, Dec 29, 2026), and counts the open votes there. Changes nothing on YouTube. Started by server.py with the yt-venv.
Writes C:/Studio/tools/dashboard_stats.json (now) and dashboard_history.jsonl (one line per round). Of comments only the vote counts are kept, no names, no texts."""
import json, re, sys, time
from pathlib import Path
R = Path(__file__).resolve().parents[2]; sys.path[:0] = [str(R / "automation/youtube"), str(R / "automation/channels")]; import shelf; T = shelf.T; sys.argv = sys.argv[:1]
import yt_public as p
A = R / "channels/channel-01/posting/youtube_new_stories.json"; B = R / "channels/channel-02/posting"; polls = json.loads(sys.stdin.read() or "{}")      # {videoId: [A word, B word]}
out = {"time": time.time(), "videos": {}, "polls": {}, "error": None}
def vote(t, a, b):
    t = t.lower(); L = [k for k, w in enumerate((a, b)) if re.search(rf"\b{re.escape(w.split()[0].lower())}\b", t)]
    if len(L) == 1: return L[0]
    m = re.fullmatch(r"\W*(?:option )?([ab])\W*", t); return "ab".index(m[1]) if m and not L else None
try: OLD = json.loads((T / "dashboard_stats.json").read_text(encoding="utf8")).get("videos", {})
except (OSError, ValueError): OLD = {}
def others(yt, vid, n, me):
    """How many of the n comments and answers under a video aren't ours."""
    old = OLD.get(vid, {})
    if not n or old.get("all") == n and "own" in old: return n - (old.get("own", 0) if n else 0), old.get("own", 0) if n else 0
    own = 0; page = None; mine = lambda c: c["snippet"].get("authorChannelId", {}).get("value") == me
    for _ in range(5):
        r = yt.commentThreads().list(part="snippet,replies", videoId=vid, maxResults=100, textFormat="plainText", **({"pageToken": page} if page else {})).execute()
        for t in r.get("items", []): own += mine(t["snippet"]["topLevelComment"]) + sum(map(mine, t.get("replies", {}).get("comments", [])))
        page = r.get("nextPageToken")
        if not page: break
    return max(0, n - own), own
for name, get in [*((f.stem, lambda f=f: json.loads(f.read_text(encoding="utf8"))) for f in (A, B / "youtube_choice.json", B / "youtube_choice_long.json") if f.exists()), *((shelf.channel(b).get("name"), lambda b=b: shelf.plan(b)) for b in shelf.names())]:
    try:
        pkg = get()
        if not any(v.get("videoId") for v in pkg["videos"]): continue
        yt = p.api(pkg); ids = [v["videoId"] for v in pkg["videos"] if v.get("videoId")]
        for k in range(0, len(ids), 50):
            for i in yt.videos().list(part="status,statistics", id=",".join(ids[k:k + 50])).execute()["items"]:
                n = i.get("statistics", {}); c = int(n.get("commentCount", 0))
                try: rest, own = others(yt, i["id"], c, pkg["channel_id"])
                except Exception: own = OLD.get(i["id"], {}).get("own", 0); rest = max(0, c - own); c = -1      # couldn't look: try again next time
                out["videos"][i["id"]] = {"views": int(n.get("viewCount", 0)), "likes": int(n.get("likeCount", 0)), "comments": rest, "own": own, "all": c, "public": i["status"]["privacyStatus"] == "public"}
        for v in ids:
            if v not in polls: continue
            c = [0, 0]; seen = set()
            for t in yt.commentThreads().list(part="snippet", videoId=v, maxResults=100, order="time", textFormat="plainText").execute().get("items", [])[::-1]:
                s = t["snippet"]["topLevelComment"]["snippet"]; who = s.get("authorChannelId", {}).get("value")
                if who == pkg["channel_id"] or who in seen: continue
                k = vote(s["textDisplay"], *polls[v])
                if k is not None: c[k] += 1; seen.add(who)
            out["polls"][v] = c
    except (Exception, SystemExit) as e: out["error"] = f"{name}: {str(e)[:160]}"
(T / "dashboard_stats.json").write_text(json.dumps(out), encoding="utf8")
if out["videos"]: open(T / "dashboard_history.jsonl", "a", encoding="utf8").write(json.dumps({"t": round(out["time"]), "v": {k: v["views"] for k, v in out["videos"].items() if v["public"]}}) + "\n")
print(len(out["videos"]), "videos,", len(out["polls"]), "votes", out["error"] or "")
