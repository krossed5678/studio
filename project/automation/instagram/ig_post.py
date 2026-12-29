"""Posts our Reels on Instagram, at the same time as on YouTube. $0, a hard limit of the owner.
An own app at Meta needs a Facebook account and a review. So this goes through Buffer, whose app Instagram approved: its free plan holds
three channels, ten planned posts each, needs no card and signs in with Instagram itself. Buffer keeps the planned Reels, so the computer may be off when they go up.
   PY=C:/Studio/tools/yt-venv/Scripts/python.exe
   $PY automation/instagram/ig_post.py          reads only: what is up, numbers, votes (at most every 45 minutes; --fresh: now)
   $PY automation/instagram/ig_post.py --go     also plans the next ten Reels of each account. server.py starts it every 5 minutes, with --go when the owner's switch is on
   python automation/instagram/ig_post.py --todo           writes automation/instagram/REELS_TODO.md: what somebody still has to plan by hand in Business Suite
   python automation/instagram/ig_post.py --planned ID     notes that a Reel is planned there at YouTube's time (only after its date and time were compared in the planner)
What is planned in Business Suite (scheduledIn, instagram_scheduled.json) is never touched, so nothing goes up twice. Switch: content-ops-tools/instagram_switch.json, only the owner changes it (Studio, Accounts).
Key: content-ops-tools/secrets/buffer_key.json (never printed). List: channels/instagram_posts.json. API: https://developers.buffer.com. The free plan allows about 66 questions a day (2,000 in 30 days), so it only asks when there is a reason.
The free plan may refuse the first comment and the choice of the cover: then the Reel goes up without them, and the comment stands under "Needs somebody" once it is up."""
import base64, datetime as dt, json, os, re, subprocess, sys, time
from pathlib import Path
import requests
sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "tiktok"))
import tt, home, shelf
R, T, S, J, save, ts, nice, Refused = tt.R, tt.T, tt.S, tt.J, tt.save, tt.ts, tt.nice, tt.Refused; API = os.environ.get("BUFFER_API", "https://api.buffer.com"); UP = os.environ.get("BUFFER_UPLOADS", "https://uploads.buffer.com/uploads")
KEY = S / "buffer_key.json"; SWITCH = T / "instagram_switch.json"; OUT = T / "instagram.json"; MEM = T / "buffer.json"; LIST = R / "channels/instagram_posts.json"; NUM = R / "channels/instagram_numbers.json"; VOTES = home.VOTES
BL, NL, NS = R / "channels/channel-01/posting/instagram_new_stories.json", R / "channels/channel-02/posting/youtube_choice.json", R / "channels/channel-02/posting/instagram_scheduled.json"; ROOM, DAYS, LATE, DAILY = 10, 14, 3 * 3600, 60; needs, done = [], []; IMG = "C:/Studio/tools/img-venv/Scripts/python.exe"
# ---------------------------------------------------------------- Buffer
def spent(): return [t for t in (J(MEM, {}) or {}).get("calls", []) if t > time.time() - 86400]
def mem(**k): m = J(MEM, {}) or {}; m.update(k); save(MEM, m); return m
def gql(q, key=None, **v):
    c = spent()
    if len(c) >= DAILY and not key: raise Refused("BUDGET", "today's free questions are used up", 429)
    mem(calls=c + [round(time.time())]); r = requests.post(API, json={"query": q, "variables": v}, headers={"Authorization": "Bearer " + (key or J(KEY)["key"])}, timeout=90)
    try: d = r.json()
    except ValueError: d = {}
    e = (d.get("errors") or [None])[0]
    if e or r.status_code >= 400: c = ((e or {}).get("extensions") or {}).get("code", str(r.status_code)); raise Refused(c, (e or {}).get("message") or f"Buffer answered {r.status_code}", 401 if c == "UNAUTHENTICATED" else r.status_code)
    return d["data"]
def channels(key=None):
    """The free room and the Instagram accounts Buffer holds."""
    L = gql("query { account { organizations { id name limits { channels scheduledPosts } } } }", key)["account"]["organizations"]; o = L[0]
    C = gql("query($i: ChannelsInput!) { channels(input: $i) { id name service type avatar isDisconnected isLocked isQueuePaused } }", key, i={"organizationId": o["id"]})["channels"]; m = {"org": o["id"], "room": o["limits"]["scheduledPosts"], "total": len(C), "channels": [c for c in C if c["service"] == "instagram"], "seen": round(time.time())}; mem(**m); return m
def upload(f):
    f = Path(f); b = lambda s: base64.b64encode(s.encode()).decode(); h = {"Authorization": "Bearer " + J(KEY)["key"], "Tus-Resumable": "1.0.0", "Content-Type": "application/offset+octet-stream", "Upload-Length": str(f.stat().st_size), "Upload-Metadata": f"filename {b(f.name)},organizationId {b(J(MEM)['org'])}"}
    with f.open("rb") as d: r = requests.post(UP, data=d, headers=h, timeout=900)
    if r.status_code >= 400: raise Refused(str(r.status_code), f"Buffer didn't take the video ({r.status_code}): {r.text[:120]}", r.status_code)
    return r.json()["id"]
PQ = "posts(first: 50, input: $p) { edges { node { id status dueAt channelId externalLink error { message } metricsUpdatedAt metrics { type value } } } }"
CQ = "engagementInboxByChannelIds(first: 100, after: $a, input: $c) { pageInfo { hasNextPage endCursor } edges { node { text publishedAt isOwnEngagement parentId author { username } ... on Comment { postId } } } }"
KH = ", $k: EngagementCountsByPostIdsInput!, $o: EngagementOwnCountsByPostIdsInput!"; KQ = "engagementCountsByPostIds(input: $k) { counts { postId engagements { unreplied replied dismissed } } } engagementOwnCountsByPostIds(input: $o) { counts { postId count } }"
def look(since=None):
    """The newest fifty posts of our accounts with state, address and numbers, and the newest comments: one question for everything. Buffer sees the Reels from Business Suite too."""
    m = J(MEM); ch = [c["id"] for c in m["channels"]]; p = {"organizationId": m["org"], "filter": {"channelIds": ch}, "sort": [{"field": "dueAt", "direction": "desc"}]}; c = {"organizationId": m["org"], "channelIds": ch, "engagementType": "comment"}
    ids = m.get("ids") or []; k = {"organizationId": m["org"], "engagementType": "comment", "postIds": ids[:40]}
    try: d = gql(f"query($p: PostsInput!, $c: EngagementInboxByChannelIdsInput!, $a: String{KH if ids else ''}) {{ {PQ} {CQ} {KQ if ids else ''} }}", p=p, c=c, a=None, **({"k": k, "o": k} if ids else {}))
    except Refused as x:
        if x.status in (401, 429) or not ids: raise
        mem(ids=[]); d = gql(f"query($p: PostsInput!, $c: EngagementInboxByChannelIdsInput!, $a: String) {{ {PQ} {CQ} }}", p=p, c=c, a=None)      # one of the posts isn't there any more: ask without the counts this time
    mem(asked=round(time.time())); own = {x["postId"]: x["count"] for x in (d.get("engagementOwnCountsByPostIds") or {}).get("counts", [])}; K = {x["postId"]: (sum(v or 0 for v in x["engagements"].values()), own.get(x["postId"], 0)) for x in (d.get("engagementCountsByPostIds") or {}).get("counts", [])}; P = [e["node"] for e in d["posts"]["edges"]]; I = d["engagementInboxByChannelIds"]; C = [e["node"] for e in I["edges"]]
    for _ in range(3):                                                    # an open vote needs every comment since it opened
        if not since or not I["pageInfo"]["hasNextPage"] or not C or ts(C[-1]["publishedAt"]) < since: break
        I = gql(f"query($c: EngagementInboxByChannelIdsInput!, $a: String) {{ {CQ} }}", c=c, a=I["pageInfo"]["endCursor"])["engagementInboxByChannelIds"]; C += [e["node"] for e in I["edges"]]
    return P, C, K
MAKE = "mutation($i: CreatePostInput!) { createPost(input: $i) { __typename ... on PostActionSuccess { post { id } } ... on MutationError { message } } }"
def create(s, ch, at):
    X = (J(MEM) or {}).get("extras", {"comment": True, "cover": True}); ms = second(s) if X["cover"] else None; a = {"id": upload(s["film"])}
    for _ in range(3):
        meta = {"type": "reel", "shouldShareToFeed": True, "isAiGenerated": bool(s["ai"]), **({"firstComment": s["comment"][:2200]} if X["comment"] and s["comment"] else {})}
        i = {"channelId": ch, "text": s["text"][:2200], "schedulingType": "automatic", "mode": "customScheduled", "dueAt": dt.datetime.fromtimestamp(at, dt.timezone.utc).strftime("%Y-%m-%dT%H:%M:%S.000Z"), "assets": [{"video": {**a, **({"metadata": {"thumbnailOffset": ms}} if X["cover"] and ms is not None else {})}}], "metadata": {"instagram": meta}}
        try: d = gql(MAKE, i=i)["createPost"]
        except Refused as x:
            if x.status in (401, 429): raise
            d = {"__typename": x.code, "message": str(x)}
        if d.get("post"): return d["post"]["id"]
        t = str(d.get("message", "")).lower(); why = [k for k, w in (("comment", "comment"), ("cover", "thumbnail"), ("cover", "cover")) if w in t and X[k]] or ([k for k in X if X[k]] if any(w in t for w in ("plan", "upgrade", "paid")) and d["__typename"] != "LimitReachedError" else [])
        if not why: raise Refused(d["__typename"], d.get("message") or "no reason given", 400)
        X = {**X, **{k: False for k in why}}; mem(extras=X)               # the free plan doesn't have it: remember that and go on without
    raise Refused("PLAN", "the free plan refused this Reel", 400)
def second(s):
    """The moment of the film that looks like the cover, in milliseconds. If that doesn't work, the Reel goes up without it."""
    try: r = subprocess.run([IMG, str(Path(__file__).with_name("cover_time.py")), str(s["film"]), str(s["cover"])], capture_output=True, text=True, creationflags=0x08000000, timeout=120).stdout.strip(); return int(r)
    except (OSError, ValueError, subprocess.TimeoutExpired): return None
# ---------------------------------------------------------------- our lists
def reels():
    """Approved Reels that nobody has planned in Business Suite or posted yet."""
    P = {p["ep"]: p for p in (J(BL, {}) or {}).get("posts", [])}; sch = (J(NS, {}) or {}).get("scheduled", {}); late = tt.catchup("instagram"); W = {v["ep"]: v.get("instagram") or {} for b in shelf.names() for v in shelf.plan(b)["videos"]}
    for s in tt.shorts():
        if s["gone"] or not s["up"] or not s["film"]: continue
        if s["brand"] == "c1":
            p = P.get(s["ep"])
            if not p or p.get("posted") or p.get("scheduledIn"): continue
            yield {**s, "at": late.get(s["ep"], s["at"]), "text": p["caption"], "comment": p.get("firstComment") or s["comment"], "ai": p.get("aiLabel", True)}
        elif s["brand"] != "c2":                                          # an added channel: everything stands in its own plan
            if "instagram" in s["to"] and s["ep"] not in sch and not (W.get(s["ep"]) or {}).get("url"): yield {**s, "at": late.get(s["ep"], s["at"]), "text": s["caption"] or s["text"]}
        else:
            v = next(v for v in J(NL)["videos"] if v["ep"] == s["ep"]); i = J(R / f"channels/channel-02/gemini/ideas/{s['ep']}.json", {})
            if s["ep"] in sch or (v.get("instagram") or {}).get("url"): continue
            yield {**s, "at": late.get(s["ep"], s["at"]), "text": "\n\n".join(x for x in (i.get("instagram"), " ".join(i.get("instagramTags") or [])) if x), "ai": True}
def note(s, url, at):
    """Writes down that it is up. Read again right before writing: other programs use these lists too."""
    t = dt.datetime.fromtimestamp(at, tt.NY).strftime("%Y-%m-%dT%H:%M")
    if s["brand"] not in ("c1", "c2"): shelf.change(s["ep"], instagram={"url": url, "on": t[:10], "by": "ig_post.py"}); return
    f = BL if s["brand"] == "c1" else NL; d = J(f)
    if s["brand"] == "c1": next(p for p in d["posts"] if p["ep"] == s["ep"]).update(posted=t, url=url, by="ig_post.py")
    else: next(v for v in d["videos"] if v["ep"] == s["ep"])["instagram"] = {"url": url, "on": t[:10], "by": "ig_post.py"}
    save(f, d)
def linked(): return {a["brand"]: a["buffer"] for a in (J(T / "accounts.json", {}) or {}).get("accounts", []) if a["platform"] == "instagram" and a.get("buffer") and a.get("ok")} if KEY.exists() else {}
def places():
    """What our own lists know about each video on Instagram: the address, or the time it was planned for."""
    out = {}; sch = (J(NS, {}) or {}).get("scheduled", {})
    for p in (J(BL, {}) or {}).get("posts", []): out[p["ep"]] = {"url": p.get("url"), "commented": p.get("commented"), "open": not p.get("url") and bool(p.get("scheduledIn") or p.get("posted"))}
    for v in (J(NL, {}) or {}).get("videos", []): g = v.get("instagram") or {}; out[v["ep"]] = {"url": None if g.get("gone") else g.get("url"), "commented": g.get("commented"), "open": not g and v["ep"] in sch}
    for b in shelf.names():
        for v in shelf.plan(b)["videos"]: g = v.get("instagram") or {}; out[v["ep"]] = {"url": g.get("url"), "commented": g.get("commented"), "open": False}
    return out
def match(P, L, ALL):
    """Which post at Buffer is which of our videos: by its number, by its address, or by the account and the minute it went up."""
    ch = {v: k for k, v in linked().items()}; mine = {e["post"]: i for i, e in L.items() if e.get("post")}; W = places(); code = lambda u: (re.search(r"/(?:reel|p)/([\w-]+)", u or "") or [0, None])[1]; C = {code(w["url"]): i for i, w in W.items() if w["url"]}; out = {}
    for p in P:
        i = mine.get(p["id"]) or C.get(code(p.get("externalLink")))
        if not i and p["status"] == "sent" and p.get("dueAt"):
            near = [(abs(ts(p["dueAt"]) - s["at"]), e) for e, s in ALL.items() if s["brand"] == ch.get(p["channelId"]) and W.get(e, {}).get("open") and abs(ts(p["dueAt"]) - s["at"]) < 1200]; i = min(near)[1] if near else None
        if i: out[p["id"]] = i
    return out, W
def talk(K, ours, W, ALL):
    """Comments under our Reels: those of others, and our own. Only others count in the numbers."""
    out = {ours[p]: x for p, x in K.items() if p in ours}
    for i, (_, o) in out.items():                                         # our own first comment is there: note it, so that nobody writes it twice
        if o and i in ALL and W.get(i, {}).get("url") and not W[i].get("commented"):
            if ALL[i]["brand"] not in ("c1", "c2"): g = next((v.get("instagram") for v in shelf.plan(ALL[i]["brand"])["videos"] if v["ep"] == i), None); g and shelf.change(i, instagram={**g, "commented": True}); continue
            f = BL if ALL[i]["brand"] == "c1" else NL; d = J(f); x = next((p for p in d["posts"] if p["ep"] == i), None) if ALL[i]["brand"] == "c1" else next((v for v in d["videos"] if v["ep"] == i), {}).get("instagram")
            if x and not x.get("commented"): x["commented"] = True; save(f, d)
    return out
def numbers(P, ours, said):
    N = J(NUM, {}) or {"reels": {}}; hit = 0; asof = []
    for p in P:
        i = ours.get(p["id"]); m = {x["type"]: x["value"] for x in p.get("metrics") or []}
        if not i or not m: continue
        old = N["reels"].get(i, {}); N["reels"][i] = {**old, **{k: max(int(m.get(b) or 0), old.get(k) or 0) for k, b in (("views", "views"), ("likes", "reactions"))}, "comments": said[i][0] if i in said else old.get("comments", 0), **({"own": said[i][1]} if i in said else {}), **{k: m[b] for k, b in (("shares", "shares"), ("saves", "saves"), ("reach", "reach"), ("seconds", "averageTimeWatched")) if m.get(b) is not None}}; hit += 1      # Buffer's numbers can be up to a day old: a higher one read by hand stays
        if p.get("metricsUpdatedAt"): asof.append(ts(p["metricsUpdatedAt"]))
    if hit: N["time"] = round(time.time()); N["asof"] = round(max(asof)) if asof else None; save(NUM, N)
def votes(C, ours, ALL, now):
    """One vote per person, the first clear one, up to the closing time. Counts only, nobody's name is kept."""
    by = {}; [by.setdefault(ours[c["postId"]], []).append(c) for c in C if ours.get(c.get("postId"))]; V = J(VOTES, {}) or {}; ch = False
    for i, s in ALL.items():
        if not s["poll"] or i not in ours.values() or not s["at"] < now < s["at"] + 86400 + 7200: continue
        seen = {}
        for x in by.get(i, []):
            k = tt.vote(x.get("text") or "", *s["poll"]); t = x.get("publishedAt"); w = x["author"]["username"]
            if k is None or x.get("isOwnEngagement") or x.get("parentId") or not t or ts(t) > s["at"] + 86400: continue
            if w not in seen or ts(t) < seen[w][0]: seen[w] = (ts(t), k)
        V.setdefault(i, {}).update(instagram=[sum(k == n for _, k in seen.values()) for n in (0, 1)], time=round(now)); ch = True
    if ch: save(VOTES, V)
# ---------------------------------------------------------------- one round
def main(go):
    A = linked(); L = J(LIST, {}) or {}; now = time.time(); ALL = {s["ep"]: s for s in tt.shorts()}; keep = lambda: save(LIST, L)
    if A:
        try: read(L, now, ALL, keep); go and work(A, L, now, ALL, keep)
        except Refused as x:
            if x.status == 401: needs.append({"who": "you", "text": "The Buffer key for Instagram isn't valid any more.", "go": "accounts"})
            elif x.status == 402: needs.append({"who": "you", "text": "Buffer asks for money. I stopped, because nothing may cost anything.", "go": "accounts"})
            elif x.status == 429: done.append(f"Buffer: {x}. I go on later.")
            else: needs.append({"who": "claude", "text": f"Buffer: {str(x)[:180]}"})
        except (requests.RequestException, KeyError, TypeError) as x: needs.append({"who": "claude", "text": f"Buffer: {type(x).__name__}"})
    if A and not go: [done.append(f"would plan {s['title']} for {nice(s['at'])}") for s in reels() if s["brand"] in A and s["ep"] not in L and s["at"] > now]
    for i, e in L.items():
        if e["state"] == "failed" and e["at"] > now - 5 * 86400 and i in ALL: needs.append({"who": "claude", "text": f"Instagram didn't take {ALL[i]['title']}: {e.get('error')}", "id": i})
    save(OUT, {"time": round(time.time() * 1000), "go": go, "needs": needs, "done": done, "calls": len(spent())}); print(len(done), "done,", len(needs), "needs,", len(spent()), "questions in 24 hours"); [print(" ", d.encode("ascii", "ignore").decode()) for d in done[:30]]; [print("  NEED", x["who"], x["text"].encode("ascii", "ignore").decode()) for x in needs]
EVERY = 2700      # Buffer is asked every 45 minutes, everything in one question: 32 a day
def read(L, now, ALL, keep):
    asked = (J(MEM, {}) or {}).get("asked", 0); ends = [s["at"] + 86400 for s in ALL.values() if s["poll"]]; up = [s["at"] for s in ALL.values() if s["up"] and not s["gone"]]
    due = "--fresh" in sys.argv and now - asked > 60 or now - asked > EVERY or any(asked < t + 180 < now for t in ends) or any(asked < t + 240 < now for t in up) or any(e["state"] == "sending" and now - e["since"] > 120 for e in L.values())      # also right after a Reel went up and right after a vote closed
    if not due: return
    opened = [s["at"] for s in ALL.values() if s["poll"] and s["at"] < now < s["at"] + 86400 + 7200]; P, C, K = look(min(opened) if opened else None); by = {p["id"]: p for p in P}
    for i, e in list(L.items()):
        if e["state"] == "sending":                                       # the line broke while we sent it: did it arrive? Never send twice
            p = next((p for p in P if p["channelId"] == e["channel"] and p["dueAt"] and abs(ts(p["dueAt"]) - e["at"]) < 60), None)
            if p: e.update(state="scheduled", post=p["id"])
            else: L.pop(i); continue
        p = by.get(e.get("post"))
        if not p or i not in ALL: continue
        if p["status"] == "sent" and not e.get("url"):
            if e["state"] != "out": done.append(f"{ALL[i]['title']} is on Instagram.")
            e.update(state="out", url=p.get("externalLink"))
        elif p["status"] == "error" and e["state"] == "scheduled": e.update(state="failed", error=str((p.get("error") or {}).get("message"))[:200])
    keep(); ours, W = match(P, L, ALL)
    for pid, i in ours.items():                                           # it's up: write the address down, also for Reels from Business Suite
        p = by[pid]
        if p["status"] == "sent" and p.get("externalLink") and i in ALL and not W.get(i, {}).get("url"): note(ALL[i], p["externalLink"], ts(p["dueAt"]))
    mem(ids=[p for p in ours if by[p]["status"] == "sent"]); numbers(P, ours, talk(K, ours, places(), ALL)); votes(C, ours, ALL, now)
def work(A, L, now, ALL, keep):
    m = J(MEM, {}) or {}
    for i, e in list(L.items()):                                          # moved or taken down on YouTube: the same here
        s = ALL.get(i)
        if s and e["state"] == "scheduled" and e["at"] > now + 300 and (s["gone"] or abs(tt.catchup("instagram").get(i, s["at"]) - e["yt"]) > 60): gql("mutation($i: DeletePostInput!) { deletePost(input: $i) { __typename } }", i={"id": e["post"]}); L.pop(i); keep(); done.append(f"{s['title']}: taken off its old time.")
    full = set()
    for s in sorted(reels(), key=lambda s: s["at"]):
        ch, b = A.get(s["brand"]), s["brand"]
        if not ch or s["ep"] in L or b in full or s["at"] > now + DAYS * 86400: continue
        if s["at"] < now - LATE:
            if s["at"] > now - 3 * 86400: needs.append({"who": "claude", "text": f"The Reel of {s['title']} missed its time {nice(s['at'])}.", "id": s["ep"]})
            continue
        if sum(e["state"] in ("scheduled", "sending") and e["channel"] == ch for e in L.values()) >= min(ROOM, m.get("room") or ROOM): full.add(b); continue
        at = max(s["at"], time.time() + 240)
        try:
            L[s["ep"]] = {"state": "sending", "since": round(time.time()), "at": at, "yt": s["at"], "channel": ch}; keep(); L[s["ep"]].update(state="scheduled", post=create(s, ch, at)); keep(); done.append(f"{s['title']} is planned for {nice(at)}.")
        except Refused as x:
            L.pop(s["ep"]); keep()
            if x.code == "LimitReachedError": full.add(b); continue       # ten are planned already, some by hand
            if x.status in (401, 402, 429): raise
            needs.append({"who": "claude", "text": f"Instagram, {s['title']}: {str(x)[:180]}", "id": s["ep"]})
        except requests.ConnectionError as x: needs.append({"who": "claude", "text": f"Instagram, {s['title']}: the connection broke, I look again in a few minutes.", "id": s["ep"]}); break
def todo():
    """The hand-made way: everything somebody needs who plans the Reels on the screen. Also for channels without Buffer."""
    own = linked() if (J(SWITCH, {}) or {}).get("on") else {}; L = sorted((s for s in reels() if s["at"] > time.time() + 1500 and s["brand"] not in own), key=lambda s: s["at"]); X = ["# Reels to plan in Meta Business Suite", "", f"Written {dt.datetime.now(tt.NY):%b %d, %I:%M %p}. Every Reel goes up at the same time as on YouTube. Times are New York time.", ""]
    for s in L: d = dt.datetime.fromtimestamp(s["at"], tt.NY); X += [f"## {s['ep']}", "", f"- Account: {(shelf.account(s['brand'], 'instagram') or {}).get('name', s['brand'])}", f"- Date and time: {d:%A, %B %d, %Y, %I:%M %p}", f"- Video: {s['film']}", f"- Cover: {s['cover']}", "- Caption:", "", "```text", s["text"], "```", "", f"- When it is planned: `python automation/instagram/ig_post.py --planned {s['ep']}`", ""]
    (Path(__file__).with_name("REELS_TODO.md")).write_text("\n".join(X if L else X + ["Nothing is left to plan."]) + "\n", encoding="utf8"); print(len(L), "Reels to plan")
def planned(ep):
    s = next((s for s in reels() if s["ep"] == ep), None)
    if not s: return print("not on the list (already planned, posted, or not on YouTube)")
    if s["brand"] == "c1": d = J(BL); next(p for p in d["posts"] if p["ep"] == ep)["scheduledIn"] = f"Meta Business Suite, {dt.datetime.now(tt.NY):%b %d, %Y}"; save(BL, d)
    else: d = J(NS, {}) or {"scheduled": {}}; d["scheduled"][ep] = f"{dt.datetime.fromtimestamp(s['at'], tt.NY):%Y-%m-%d %H:%M}"; save(NS, d)
    print(ep, "noted as planned"); todo()
if __name__ == "__main__":
    if "--todo" in sys.argv: sys.exit(todo())
    if "--planned" in sys.argv: sys.exit(planned(sys.argv[sys.argv.index("--planned") + 1]))
    import msvcrt
    with open(T / "instagram.mutex", "a+b") as h:                       # one at a time: uploads can take minutes
        h.seek(0)
        try: msvcrt.locking(h.fileno(), msvcrt.LK_NBLCK, 1)
        except OSError: sys.exit("already running")
        main("--go" in sys.argv and bool((J(SWITCH, {}) or {}).get("on")))
