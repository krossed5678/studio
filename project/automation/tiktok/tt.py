"""Posts our Shorts on TikTok, at the same time as on YouTube. $0, a hard limit of the owner (Dec 29, 2026).
TikTok itself doesn't allow an own app that only posts to one's own accounts, so this goes through Zernio, a service with an app TikTok has approved.
Its free plan holds two connected accounts, needs no card and has no limit on posts: our two TikTok accounts. A third account would cost money, so this program refuses it.
   PY=C:/Studio/tools/yt-venv/Scripts/python.exe
   $PY automation/tiktok/tt.py            looks only: what would be scheduled, what is up
   $PY automation/tiktok/tt.py --go       schedules, writes first comments, reads numbers and votes. server.py starts it every 10 minutes when the owner's switch is on
Key: content-ops-tools/secrets/zernio_key.json (never printed). Switch: content-ops-tools/tiktok_switch.json, only the owner changes it (Studio, Accounts).
List: channels/tiktok_posts.json. Numbers: channels/tiktok_numbers.json. API: https://docs.zernio.com (v2)."""
import datetime as dt, json, os, re, sys, time, uuid
from pathlib import Path
import requests
sys.path[:0] = [str(Path(__file__).resolve().parents[1]), str(Path(__file__).resolve().parents[1] / "channels")]; import home, shelf
R = Path(os.environ.get("STUDIO_ROOT", Path(__file__).resolve().parents[2])); T = Path(os.environ.get("STUDIO_TOOLS", "C:/Studio/tools")); S = T / "secrets"; API = os.environ.get("ZERNIO_API", "https://api.zernio.com/v2")
KEY = S / "zernio_key.json"; FREE = 2; LIST = R / "channels/tiktok_posts.json"; NUM = R / "channels/tiktok_numbers.json"; SWITCH = T / "tiktok_switch.json"; OUT = T / "tiktok.json"; DAYS = 30; CATCH = R / "channels/catchup.json"
A, B, FIN = R / "channels/channel-01", R / "channels/channel-02", R / "videos/final"; NY = dt.timezone(dt.timedelta(hours=-5)); now = time.time(); needs = []; done = []
def J(p, d=None):
    try: return json.loads(Path(p).read_text(encoding="utf8"))
    except (OSError, ValueError): return d
def save(p, x): t = Path(p).with_suffix(f".tmp{os.getpid()}"); t.write_text(json.dumps(x, indent=1, ensure_ascii=False), encoding="utf8"); os.replace(t, p)
def ts(s): return dt.datetime.fromisoformat(s.replace("Z", "+00:00")).timestamp()
def nice(t): return dt.datetime.fromtimestamp(t, NY).strftime("%b %d, %I:%M %p").replace(" 0", " ").replace(":00", "").replace(", 0", ", ")
class Refused(Exception):
    def __init__(self, code, text, status): super().__init__(text); self.code, self.status = code, status
def zer(method, path, body=None, key=None, idem=None, **q):
    h = {"Authorization": "Bearer " + (key or J(KEY)["key"])}
    if method == "POST": h["Idempotency-Key"] = idem or str(uuid.uuid4())
    r = requests.request(method, API + path, json=body, params=q or None, headers=h, timeout=90); d = r.json() if r.content else {}
    if r.status_code >= 400: e = d.get("error") if isinstance(d.get("error"), dict) else {}; raise Refused(e.get("code", str(r.status_code)), e.get("message", f"answer {r.status_code}"), r.status_code)
    return d
def connected(key=None): return [a for a in zer("GET", "/accounts", key=key, limit=100).get("data", []) if a.get("status") != "disconnected"]
def upload(f):
    f = Path(f); kind = "video/mp4" if f.suffix == ".mp4" else "image/jpeg"; u = zer("POST", "/media/uploads", {"filename": f.name, "contentType": kind, "size": f.stat().st_size})
    with f.open("rb") as h: requests.put(u["uploadUrl"], data=h, headers={"Content-Type": kind}, timeout=900).raise_for_status()
    return zer("POST", f"/media/uploads/{u['id']}/complete").get("url") or u["url"]
def catchup(where):
    """Older Shorts that an account never had: the time the owner's catch-up gave them there (Studio, Scheduler)."""
    return {i: e["at"] for i, e in ((J(CATCH, {}) or {}).get(where) or {}).items()}
def shorts():
    """Every approved Short with its time, texts and files. Long videos are for YouTube only: their list isn't read here, and C02W/C02L or anything over 3 minutes never gets through."""
    ig = {p["ep"]: p for p in (J(A / "posting/instagram_new_stories.json", {}) or {}).get("posts", [])}; C = {c["id"]: c.get("first_comment") for c in J(A / "posting/comments.json", []) or []}
    for f, b in ((A / "posting/youtube_new_stories.json", "c1"), (B / "posting/youtube_choice.json", "c2")):
        for v in (J(f, {}) or {}).get("videos", []):
            if not v.get("approved") or v["ep"][3] in "WL" or v.get("minutes", 0) > 3: continue
            i = v["ep"]; g = ig.get(i, {}); idea = J(B / f"gemini/ideas/{i}.json", {}) if b == "c2" else {}
            text = g.get("caption") if b == "c1" else "\n\n".join(x for x in (idea.get("tiktok") or idea.get("instagram"), " ".join(idea.get("tiktokTags") or idea.get("instagramTags") or [])) if x)
            d = FIN / i; film = next((p for p in (d / f"{i}_phone.mp4", d / f"{i}.mp4") if p.exists()), None); ch = idea.get("choice") or {}
            yield {"ep": i, "brand": b, "title": v["title"], "at": ts(v["publishAt"]), "gone": bool(v.get("gone")), "up": bool(v.get("videoId")), "text": text or v["title"] + "\n\n" + v["description"], "film": film, "cover": d / f"{i}_cover.jpg", "comment": C.get(i) or g.get("firstComment") if b == "c1" else idea.get("pinned"), "poll": [ch["a"], ch["b"]] if ch.get("a") else None}
    yield from shelf.shorts()                                             # the channels that were added in the Studio
def post(s, acc):
    o = {"privacyLevel": "PUBLIC_TO_EVERYONE", "allowComment": True, "allowDuet": True, "allowStitch": True, "videoMadeWithAi": True, "contentPreviewConfirmed": True, "expressConsentGiven": True}      # the owner saw the videos in the Studio and turned the switch on
    if s["cover"].exists(): o["thumbnailUrl"] = upload(s["cover"])
    when = dt.datetime.fromtimestamp(s["at"], dt.timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")
    return zer("POST", "/posts", {"content": s["text"][:2200], "mediaItems": [{"type": "video", "url": upload(s["film"])}], "platforms": [{"platform": "tiktok", "accountId": acc, "platformOptions": o}], "scheduledFor": when, "timezone": "America/New_York", "externalId": s["ep"]}, idem=str(uuid.uuid5(uuid.NAMESPACE_URL, f"{s['ep']} {when} {acc}")))
def vote(t, a, b):
    t = t.lower(); L = [k for k, w in enumerate((a, b)) if re.search(rf"\b{re.escape(w.split()[0].lower())}\b", t)]
    if len(L) == 1: return L[0]
    m = re.fullmatch(r"\W*(?:option )?([ab])\W*", t); return "ab".index(m[1]) if m and not L else None
def mine(acc, pid, commented):
    """How many comments under one video are our own."""
    own = 0; cur = None
    try:
        for _ in range(10):
            d = zer("GET", "/comments", accountId=acc, postId=pid, limit=100, **({"cursor": cur} if cur else {})); own += sum(bool((c.get("from") or {}).get("isOwner")) for c in d.get("data", [])); cur = (d.get("pagination") or {}).get("nextCursor")
            if not cur: return own
    except (Refused, requests.RequestException): pass
    return max(own, int(bool(commented)))
def count(acc, pid, poll, until):
    """Votes under one video: one per person, the first clear one, only up to the closing time. Counts only, nobody's name is kept."""
    seen = {}; cur = None
    for _ in range(20):
        d = zer("GET", "/comments", accountId=acc, postId=pid, limit=100, **({"cursor": cur} if cur else {}))
        for c in d.get("data", []):
            f = c.get("from") or {}; who, at, own = f.get("id") or f.get("username") or c["id"], c.get("createdTime"), f.get("isOwner"); k = vote(str(c.get("message") or ""), *poll)
            if k is None or own or not at or ts(at) > until: continue
            if who not in seen or ts(at) < seen[who][0]: seen[who] = (ts(at), k)
        cur = (d.get("pagination") or {}).get("nextCursor")
        if not cur: break
    return [sum(k == x for _, k in seen.values()) for x in (0, 1)]
def main(go):
    if not KEY.exists(): return print("no key yet")
    accs = {a["brand"]: a["zernio"] for a in (J(T / "accounts.json", {}) or {}).get("accounts", []) if a["platform"] == "tiktok" and a.get("zernio")}; L = J(LIST, {}) or {}; late = (J(CATCH, {}) or {}).get("tiktok") or {}; ALL = [{**s, "yt": s["at"], **{k: v for k, v in late.get(s["ep"], {}).items() if k in ("at", "text", "comment")}} for s in shorts()]      # an older Short comes at its own time, and says so when its vote is over
    n = len(connected())
    if n > FREE: needs.append({"who": "you", "text": f"{n} accounts are connected at Zernio. Only {FREE} are free: remove the others there, or it costs money."})
    for s in ALL:
        acc, e = accs.get(s["brand"]), L.get(s["ep"])
        if not acc or "tiktok" not in s.get("to", ("tiktok",)): continue
        try:
            if e and e["state"] == "scheduled" and (s["gone"] or abs(e["at"] - s["at"]) > 60) and e["at"] > now + 120:      # moved or taken down on YouTube: the same here
                if go: zer("DELETE", f"/posts/{e['post']}"); L.pop(s["ep"]); save(LIST, L)
                done.append(f"{s['title']}: taken off its old time."); e = None
            if e and e["state"] == "scheduled" and e["at"] < now + 60:
                p = zer("GET", f"/posts/{e['post']}"); leg = (p.get("platforms") or [{}])[0]; st = leg.get("status") or p.get("status")
                if st == "published": e.update(state="out", url=leg.get("platformPostUrl"), tiktok=leg.get("platformPostId")); done.append(f"{s['title']} is on TikTok.")
                elif st == "failed": er = leg.get("error"); e.update(state="failed", error=str(er.get("message") if isinstance(er, dict) else er)[:200])
                save(LIST, L)
            elif e and e["state"] == "out" and not e.get("url") and now - e["at"] < 3 * 86400:
                leg = (zer("GET", f"/posts/{e['post']}").get("platforms") or [{}])[0]; e.update(url=leg.get("platformPostUrl"), tiktok=leg.get("platformPostId") or e.get("tiktok")); save(LIST, L)
            if e and e["state"] == "out" and e.get("tiktok") and not e.get("commented") and s["comment"] and now - e["at"] < 2 * 86400 and go:
                zer("POST", "/comments", {"accountId": acc, "postId": e["post"], "text": s["comment"]}, idem=str(uuid.uuid5(uuid.NAMESPACE_URL, s["ep"] + " comment"))); e["commented"] = True; save(LIST, L); done.append(f"First comment under {s['title']}.")
            if e and e["state"] == "failed": needs.append({"who": "claude", "text": f"TikTok didn't take {s['title']}: {e.get('error')}", "id": s["ep"]})
            if not e and not s["gone"] and s["up"] and s["film"] and now + 900 < s["at"] < now + DAYS * 86400:
                if not go: done.append(f"would schedule {s['title']} for {nice(s['at'])}"); continue
                p = post(s, acc); L[s["ep"]] = {"post": p["id"], "at": s["at"], "state": "scheduled"}; save(LIST, L); done.append(f"{s['title']} is planned for {nice(s['at'])}.")
        except Refused as x:
            if x.status == 401: needs.append({"who": "you", "text": "The Zernio key for TikTok isn't valid any more.", "go": "accounts"}); break
            if x.status == 402: needs.append({"who": "you", "text": "Zernio asks for money. I stopped, because nothing may cost anything.", "go": "accounts"}); break
            needs.append({"who": "claude", "text": f"TikTok, {s['title']}: {x}", "id": s["ep"]})
        except (requests.RequestException, KeyError) as x: needs.append({"who": "claude", "text": f"TikTok, {s['title']}: {type(x).__name__}", "id": s["ep"]})
    if go and accs:
        P = {e["post"]: i for i, e in L.items()}; N = J(NUM, {}) or {"what": "Views, likes and comments of our TikToks, read by automation/tiktok/tt.py", "videos": {}}
        try:
            for r in zer("GET", "/metrics/posts", accountId=",".join(accs.values()), limit=100).get("data", []):
                i = P.get(r.get("postId") or r.get("id")); m = r.get("metrics") or {}
                if not i: continue
                c = m.get("comments") or 0; old = N["videos"].get(i, {}); who = accs.get(home.brand(i)); own = old.get("own", 0) if old.get("all") == c or not who else mine(who, L[i]["post"], L[i].get("commented"))
                N["videos"][i] = {"views": m.get("views") or 0, "likes": m.get("likes") or 0, "comments": max(0, c - own), "own": own, "all": c}      # never our own comments
            N["time"] = round(now); save(NUM, N); live = J(home.VOTES, {}) or {}; ch = False
            for s in ALL:
                e = L.get(s["ep"])
                if s["poll"] and s["brand"] in accs and e and e["state"] == "out" and now < s["yt"] + 86400 + 3600: live.setdefault(s["ep"], {})["tiktok"] = count(accs[s["brand"]], e["post"], s["poll"], s["yt"] + 86400); ch = True
            if ch: save(home.VOTES, live)
        except (Refused, requests.RequestException) as x: needs.append({"who": "claude", "text": f"TikTok's numbers couldn't be read: {x}"})
    save(OUT, {"time": round(now * 1000), "go": go, "needs": needs, "done": done, "accounts": n}); print(len(done), "done,", len(needs), "needs"); [print(" ", d.encode("ascii", "ignore").decode()) for d in done[:40]]; [print("  NEED", x["who"], x["text"].encode("ascii", "ignore").decode()) for x in needs]
if __name__ == "__main__": main("--go" in sys.argv and bool((J(SWITCH, {}) or {}).get("on")))
