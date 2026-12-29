"""Every number we can get about our videos, on one table, for the Friday review. Reads only.
   PY=C:/Studio/tools/yt-venv/Scripts/python.exe
   $PY automation/weekly/numbers_.py              asks YouTube, Instagram (Buffer) and TikTok (Zernio), writes analytics/weekly/DATE.json and DATE_numbers.md
   $PY automation/weekly/numbers_.py --comments   prints what other people wrote this week, without names; nothing of it is saved
snap() is called by the scheduler (autopilot.py) and keeps one line an hour in analytics/history.jsonl, so that videos can be compared at the same age: after 24 hours, 3 days, 7 days.
YouTube's deep numbers (how long people stay, where they leave, how many swiped away, where they come from) come from the YouTube Analytics API (switched on by the owner on Dec 29, 2026). They run about two days behind, so the newest videos have none yet. Thumbnail clicks aren't given to programs: read them in YouTube Studio.
Only comments of others count, never our own. A video younger than 24 hours is never judged. Small numbers stay small numbers: under 100 views on a platform nothing is compared."""
import bisect, datetime as dt, json, os, re, statistics as st, sys, time
from pathlib import Path
R = Path(__file__).resolve().parents[2]; sys.path[:0] = [str(R / q) for q in ("automation", "automation/youtube", "automation/tiktok", "automation/channels")]; import home
T = home.T; A, B = R / "channels/channel-01", R / "channels/channel-02"; HIST = R / "analytics/history.jsonl"; OUT = R / "analytics/weekly"; NEED = "https://console.cloud.google.com/apis/library/youtubeanalytics.googleapis.com"; H = 3600
def J(p, d=None):
    try: return json.loads(Path(p).read_text(encoding="utf8"))
    except (OSError, ValueError): return d
def ts(z): return dt.datetime.fromisoformat(z.replace("Z", "+00:00")).timestamp()
PK = [A / "posting/youtube_new_stories.json", B / "posting/youtube_choice.json", B / "posting/youtube_choice_long.json"]
def packages():
    for f in PK:
        if (d := J(f)): yield d
    try:
        import shelf
        for b in shelf.names(): yield shelf.plan(b)
    except ImportError: pass
def snap(every=H * .95):
    """One line an hour with views, likes and comments of every video on every platform, from the files the Studio keeps fresh anyway."""
    last = 0
    if HIST.exists():
        with HIST.open("rb") as h: h.seek(max(0, HIST.stat().st_size - 60000)); L = h.read().decode("utf8", "replace").strip().splitlines(); last = json.loads(L[-1])["t"] if L else 0
    if time.time() - last < every: return False
    ep = {v["videoId"]: v["ep"] for d in packages() for v in d["videos"] if v.get("videoId")}; g = lambda x: [x.get("views") or 0, x.get("likes") or 0, x.get("comments") or 0]
    row = {"t": round(time.time()), "yt": {ep[i]: g(x) for i, x in (J(T / "dashboard_stats.json", {}) or {}).get("videos", {}).items() if i in ep and x.get("public")}, "ig": {i: g(x) for i, x in (J(R / "channels/instagram_numbers.json", {}) or {}).get("reels", {}).items()}, "tt": {i: g(x) for i, x in (J(R / "channels/tiktok_numbers.json", {}) or {}).get("videos", {}).items()}}
    HIST.parent.mkdir(exist_ok=True); open(HIST, "a", encoding="utf8").write(json.dumps(row) + "\n"); return True
# ---------------------------------------------------------------- views at the same age
def curves():
    """{(platform, video): [(time, views), ...]}"""
    C = {}; ep = {v["videoId"]: v["ep"] for d in packages() for v in d["videos"] if v.get("videoId")}
    for l in (T / "dashboard_history.jsonl").read_text(encoding="utf8").splitlines() if (T / "dashboard_history.jsonl").exists() else []:
        x = json.loads(l); [C.setdefault(("yt", ep[i]), []).append((x["t"], n)) for i, n in x["v"].items() if i in ep]
    for l in HIST.read_text(encoding="utf8").splitlines() if HIST.exists() else []:
        x = json.loads(l); [C.setdefault((q, i), []).append((x["t"], n[0])) for q in ("yt", "ig", "tt") for i, n in x[q].items()]
    return {k: sorted(set(v)) for k, v in C.items()}
def aged(c, born, hours):
    """Views at an age, between the two nearest readings. None when we weren't looking then."""
    t = born + hours * H; k = bisect.bisect_left(c, (t, -1))
    if k == len(c) or k == 0 and c[0][0] - t > 3 * H: return None
    a, b = c[k - 1] if k else (born, 0), c[k]
    return None if b[0] - a[0] > 14 * H else round(a[1] + (b[1] - a[1]) * (t - a[0]) / max(1, b[0] - a[0]))
# ---------------------------------------------------------------- the platforms
def youtube(V, note):
    import yt_public as P, yt_upload as Y, requests
    from google.oauth2.credentials import Credentials
    from google.auth.transport.requests import Request
    ch = {}
    for pkg in packages():
        ids = {v["videoId"]: v["ep"] for v in pkg["videos"] if v.get("videoId") and not v.get("gone")}
        if not ids: continue
        try: yt = P.api(pkg)
        except (Exception, SystemExit) as e: note.append(f"YouTube sign-in of {pkg.get('channel_name') or 'Town Tales'}: {type(e).__name__}"); continue
        L = list(ids)
        for k in range(0, len(L), 50):
            for i in yt.videos().list(part="snippet,statistics,contentDetails,status", id=",".join(L[k:k + 50])).execute()["items"]:
                if i["status"]["privacyStatus"] != "public": continue
                m = re.fullmatch(r"PT(?:(\d+)H)?(?:(\d+)M)?(?:(\d+)S)?", i["contentDetails"]["duration"]); V[ids[i["id"]]].update(born=ts(i["snippet"]["publishedAt"]), seconds=sum(int(x or 0) * q for x, q in zip(m.groups(), (3600, 60, 1))), title=i["snippet"]["title"])
        c = yt.channels().list(part="statistics,snippet", mine=True).execute()["items"][0]; ch[c["snippet"]["title"]] = {"subscribers": int(c["statistics"].get("subscriberCount", 0)), "views": int(c["statistics"]["viewCount"])}
        g = Y.SECRETS / Path(pkg.get("token", "yt_token.json")).name; cr = Credentials.from_authorized_user_file(str(g)); cr.refresh(Request())
        def ask(metrics, dims=None, **q):
            r = requests.get("https://youtubeanalytics.googleapis.com/v2/reports", params={"ids": "channel==MINE", "startDate": "2026-12-22", "endDate": str(dt.date.today()), "metrics": metrics, **({"dimensions": dims} if dims else {}), **q}, headers={"Authorization": "Bearer " + cr.token}, timeout=30); d = r.json()
            if r.status_code != 200: raise PermissionError(d["error"]["message"])
            h = [x["name"] for x in d["columnHeaders"]]; return [dict(zip(h, w)) for w in d.get("rows", [])]
        try: ask("views")
        except PermissionError as e:
            if "disabled" in str(e) or "has not been used" in str(e): note.append("SWITCH"); continue
            note.append(f"YouTube Analytics: {str(e)[:120]}"); continue
        flt = lambda x: "video==" + ",".join(x)
        for k in range(0, len(L), 40):
            for grp in ("views,engagedViews,estimatedMinutesWatched,averageViewDuration,averageViewPercentage,shares,subscribersGained,subscribersLost",):
                try: rows = ask(grp, "video", filters=flt(L[k:k + 40]), maxResults=200)
                except PermissionError as e: note.append(f"not given: {grp.split(',')[0]} ({str(e)[:70]})"); continue
                for w in rows: V[ids[w.pop("video")]].setdefault("deep", {}).update(w)
        for i in L:
            v = V[ids[i]]
            if not v.get("deep", {}).get("views") or v["deep"]["views"] < 30: continue
            try: v["stay"] = [round(w["audienceWatchRatio"], 3) for w in ask("audienceWatchRatio", "elapsedVideoTimeRatio", filters=f"video=={i}")]; v["from"] = {w["insightTrafficSourceType"]: w["views"] for w in ask("views", "insightTrafficSourceType", filters=f"video=={i}")}
            except PermissionError as e: note.append(f"curve of {ids[i]}: {str(e)[:60]}")
        for name, dims in (("age", "ageGroup,gender"), ("country", "country")):
            try: ch[c["snippet"]["title"]][name] = ask("viewerPercentage" if name == "age" else "views", dims, **({"sort": "-views", "maxResults": 8} if name == "country" else {}))[:14]
            except PermissionError: pass
    return ch
def instagram(V):
    for i, x in (J(R / "channels/instagram_numbers.json", {}) or {}).get("reels", {}).items():
        if i in V: V[i]["ig"] = {k: x.get(k) for k in ("views", "likes", "comments", "shares", "saves", "reach", "seconds") if x.get(k) is not None}
def tiktok(V, note):
    import tt
    L = J(R / "channels/tiktok_posts.json", {}) or {}; P = {e["post"]: i for i, e in L.items()}; N = (J(R / "channels/tiktok_numbers.json", {}) or {}).get("videos", {}); acc = [a["zernio"] for a in (J(T / "accounts.json", {}) or {}).get("accounts", []) if a["platform"] == "tiktok" and a.get("zernio")]
    if not acc or not tt.KEY.exists(): return note.append("TikTok isn't connected")
    try:
        for r in tt.zer("GET", "/metrics/posts", accountId=",".join(acc), limit=100).get("data", []):
            i = P.get(r.get("postId")); m = r.get("metrics") or {}
            if i in V: V[i]["tt"] = {"views": m.get("views") or 0, "likes": m.get("likes") or 0, "comments": N.get(i, {}).get("comments", 0), "shares": m.get("shares") or 0, "saves": m.get("saves") or 0, "follows": m.get("follows"), "seconds": round((m.get("averageWatchTime") or 0) / 1000, 1) or None, "finished": m.get("completionRate"), "born": L[i]["at"]}
    except Exception as e: note.append(f"TikTok: {type(e).__name__}")
# ---------------------------------------------------------------- what each video is like
def like(i, v):
    """The things that could explain a difference."""
    s = []; idea = J(B / f"gemini/ideas/{i}.json", {}) or {}
    if i.startswith("C01"): f = A / f"spoken/{i}.txt"; s = [x.strip() for x in f.read_text(encoding="utf8").splitlines() if x.strip()] if f.exists() else []
    elif i[0] == "x": f = home.folder(i) / f"spoken/{i}.txt"; s = [x.strip() for x in f.read_text(encoding="utf8").splitlines() if x.strip()] if f.exists() else []
    elif i[3] in "WL": q = J(B / f"assets/voice/whatif/W{i[-2:]}.json", {}) or {}; s = [c["text"] for c in q.get("cues", []) if "text" in c] if isinstance(q, dict) else []
    else: s = idea.get("script") or []
    cu = J(T / f"town3d/{i}_cues.json", {}) or {}; n = len(" ".join(s).split()); t = re.sub(r"\s*#\w+", "", v.get("title") or "").strip(); sh = [round(b[0] - a[0], 2) for a, b in zip(cu.get("shots", []), cu.get("shots", [])[1:])]; born = dt.datetime.fromtimestamp(v["born"]) if v.get("born") else None
    v.update(series="Town" if i.startswith("C01") else home.brand(i) if i[0] == "x" else "What if" if i[3] == "W" else "Your life as" if i[3] == "L" else idea.get("series") or "?", part=idea.get("number"), name=t, hook=" ".join(s[:2])[:220], words=n or None, pace=round(n / v["seconds"] * 60) if n and v.get("seconds") else None, letters=len(t), number=bool(re.search(r"\d|\b(one|two|three|ten|hundred|thousand|million)\b", t, re.I)), family=bool(re.search(r"\b(mom|dad|grandma|grandpa|brother|sister|mother|father|family)\b", (t + " " + " ".join(s[:3])), re.I)), shot=round(st.median(sh), 2) if sh else None, aired=born and born.strftime("%a %H:00"), look="old" if i.startswith("C01-202612") and int(i.split("-")[2]) < 61 else None)
def rate(a, b, k=100): return round(a / b * k, 2) if a is not None and b else None
def main():
    now = time.time(); note = []; V = {v["ep"]: {"yt": v["videoId"]} for d in packages() for v in d["videos"] if v.get("videoId") and not v.get("gone")}; snap(0); ch = youtube(V, note); V = {i: v for i, v in V.items() if v.get("born")}; instagram(V); tiktok(V, note); C = curves(); S = (J(T / "dashboard_stats.json", {}) or {}).get("videos", {})
    for i, v in V.items():
        like(i, v); x = S.get(v["yt"], {}); d = v.pop("deep", {}); v["id"] = v["yt"]; v["yt"] = {"views": x.get("views"), "likes": x.get("likes"), "comments": x.get("comments"), **{b: d[a] for a, b in (("engagedViews", "engaged"), ("averageViewDuration", "seconds"), ("averageViewPercentage", "watched"), ("shares", "shares"), ("subscribersGained", "subs"), ("estimatedMinutesWatched", "minutes")) if d.get(a) is not None}}
        if d.get("engagedViews") is not None: v["yt"]["stayed"] = rate(d["engagedViews"], d.get("views"))
        v["hours"] = round((now - v["born"]) / H, 1)
        for q in ("yt", "ig", "tt"):
            p = v.get(q)
            if not p or p.get("views") is None: continue
            b = p.get("born") or v["born"]; p.update({f"h{h}": aged(C.get((q, i), []), b, h) for h in (24, 72, 168)}, likes100=rate(p.get("likes"), p["views"]), comments1000=rate(p.get("comments"), p["views"], 1000)); p["age"] = round((now - b) / H, 1)
            if p.get("seconds") and v.get("seconds") and "watched" not in p: p["watched"] = round(min(100, p["seconds"] / v["seconds"] * 100), 1)
            if q != "yt": p.update(shares1000=rate(p.get("shares"), p["views"], 1000), saves1000=rate(p.get("saves"), p["views"], 1000))
            elif p.get("shares") is not None: p["shares1000"] = rate(p["shares"], p["views"], 1000)
    # how a video did compared with the middle of its own channel and length on the same platform, at the same age where we have it
    kind = lambda i: (home.brand(i), i[3] in "WL" and i[0] == "C"); score = {}
    for q in ("yt", "ig", "tt"):
        for key in {kind(i) for i in V}:
            L = [(i, V[i][q]) for i in V if kind(i) == key and V[i].get(q) and V[i][q].get("age", 0) >= 24 and (V[i][q].get("views") or 0) >= 1]; f = "h24" if sum(p.get("h24") is not None for _, p in L) >= max(4, .7 * len(L)) else "views"; G = [(i, p[f]) for i, p in L if p.get(f) is not None]
            if len(G) < 4: continue
            m = max(1, st.median(n for _, n in G)); [score.setdefault(i, {}).update({q: round(n / m, 2)}) for i, n in G]
    for i, s in score.items(): V[i]["times"] = s; V[i]["together"] = round(sum(s.values()) / len(s), 2)
    day = str(dt.date.today()); OUT.mkdir(parents=True, exist_ok=True); note = list(dict.fromkeys(note)); (OUT / f"{day}.json").write_text(json.dumps({"made": day, "channels": ch, "missing": note, "videos": V}, indent=1, ensure_ascii=False), encoding="utf8"); (OUT / f"{day}_numbers.md").write_text(table(day, V, ch, note), encoding="utf8"); print(f"{len(V)} public videos -> analytics/weekly/{day}_numbers.md", "| missing:", note or "nothing")
def f(x, n=0): return "" if x is None else f"{x:,.{n}f}" if isinstance(x, float) and n else f"{round(x):,}"
def table(day, V, ch, note):
    X = [f"# All numbers, {day}", "", "Written by `automation/weekly/numbers_.py`. Only comments of others count. \"Times\" = how a video did compared with the middle of its own channel, same length, same platform (1.0 = middle). Empty = the platform didn't tell us.", ""]
    if "SWITCH" in note: X += [f"**YouTube's deep numbers are missing** (how long people stay, how many swipe away, where they leave, how they find us). They need one free switch by the owner: [YouTube Analytics API]({NEED}), press Enable.", ""]
    X += [f"- {n}" for n in note if n != "SWITCH"] + ["", "## Channels", "", *(f"- {n}: {c['subscribers']} subscribers, {c['views']:,} views" for n, c in ch.items()), ""]
    for q, nm in (("yt", "YouTube"), ("ig", "Instagram"), ("tt", "TikTok")):
        L = sorted(((i, v) for i, v in V.items() if v.get(q) and v[q].get("views") is not None), key=lambda x: -(x[1][q]["views"]))
        if not L: continue
        X += [f"## {nm}", "", "| Video | Series | Aired | Hours up | Views | after 24 h | after 3 days | after 7 days | Times | Watched % | Stayed % | Seconds | Likes/100 | Comments/1000 | Shares/1000 | Saves/1000 | Subs or follows |", "|---|---|---|" + "---:|" * 14]
        for i, v in L: p = v[q]; X.append(f"| {v['name'][:52]} | {v['series']}{' ' + str(v['part']) if v.get('part') else ''} | {v['aired']} | {f(p.get('age'))} | {f(p['views'])} | {f(p.get('h24'))} | {f(p.get('h72'))} | {f(p.get('h168'))} | {f(v.get('times', {}).get(q), 2)} | {f(p.get('watched'))} | {f(p.get('stayed'))} | {f(p.get('seconds'))} of {v['seconds']} | {f(p.get('likes100'), 1)} | {f(p.get('comments1000'), 1)} | {f(p.get('shares1000'), 1)} | {f(p.get('saves1000'), 1)} | {f(p.get('subs', p.get('follows')))} |")
        X.append("")
    L = sorted((v for v in V.values() if len(v.get("stay") or []) > 90), key=lambda v: -(v["yt"].get("watched") or 0))
    if L: X += ["## Where people leave, YouTube", "", "Of 100 people who started, how many are still there at this point of the video (over 100 = some watch it again). \"Biggest loss\" = the tenth of the video in which most people leave, after the first 5 %. These numbers run two days behind.", "", "| Video | Stayed instead of swiping % | Watched % | at 5 % | 10 % | 25 % | 50 % | 75 % | 95 % | Biggest loss | From the Shorts feed % |", "|---|" + "---:|" * 8 + "---|---:|"]
    for v in L: c = v["stay"]; k = max(range(5, 86), key=lambda k: c[k] - c[k + 10]); X.append(f"| {v['name'][:48]} | {f(v['yt'].get('stayed'))} | {f(v['yt'].get('watched'))} | " + " | ".join(f(c[q - 1] * 100) for q in (5, 10, 25, 50, 75, 95)) + f" | second {round(k / 100 * v['seconds'])} to {round((k + 10) / 100 * v['seconds'])}: minus {f((c[k] - c[k + 10]) * 100)} | {f(rate((v.get('from') or {}).get('SHORTS'), sum((v.get('from') or {}).values())))} |")
    if L: X.append("")
    if any(c.get("age") for c in ch.values()):
        X += ["## Who watches, YouTube", ""]
        for n, c in ch.items(): a = {}; [a.__setitem__(w["ageGroup"][3:], a.get(w["ageGroup"][3:], 0) + w["viewerPercentage"]) for w in c.get("age") or []]; t = sum(w["views"] for w in c.get("country") or []) or 1; X.append(f"- {n}: " + ", ".join(f"{k} years {f(x)} %" for k, x in sorted(a.items())) + ". Most from " + ", ".join(f"{w['country']} {f(w['views'] / t * 100)} %" for w in (c.get("country") or [])[:4]))
        X.append("")
    X += ["## By series", "", "Middle values of videos older than 24 hours.", "", "| Series | Videos | Views YouTube | Instagram | TikTok | Watched % YouTube | Instagram | TikTok | Times, all together |", "|---|---:|---:|---:|---:|---:|---:|---:|---:|"]
    mid = lambda L: st.median(L) if L else None
    for s in sorted({v["series"] for v in V.values()}): L = [v for v in V.values() if v["series"] == s and v["hours"] >= 24]; g = lambda q, k: mid([v[q][k] for v in L if v.get(q) and v[q].get(k) is not None]); X.append(f"| {s} | {len(L)} | {f(g('yt', 'views'))} | {f(g('ig', 'views'))} | {f(g('tt', 'views'))} | {f(g('yt', 'watched'))} | {f(g('ig', 'watched'))} | {f(g('tt', 'watched'))} | {f(mid([v['together'] for v in L if v.get('together')]), 2)} |")
    L = sorted((v for v in V.values() if v.get("together") and v["hours"] >= 24), key=lambda v: -v["together"]); line = lambda v: f"- **{v['together']:.2f}** {v['name']} ({v['series']}, {v['seconds']} s, {v.get('pace') or '?'} words a minute): \"{v['hook']}\""
    if len(L) > 7: X += ["", "## The best five, with their first words", "", *map(line, L[:5]), "", "## The weakest five", "", *map(line, L[-5:])]
    def split(name, fn):
        a, b = [v["together"] for v in L if fn(v) is True], [v["together"] for v in L if fn(v) is False]; return f"| {name} | {len(a)} | {f(mid(a), 2)} | {len(b)} | {f(mid(b), 2)} |" if len(a) > 2 and len(b) > 2 else None
    ms, mp, ml = (mid([v[k] for v in L if v.get(k)]) or 0 for k in ("seconds", "pace", "letters")); T_ = [split(n, g) for n, g in (("family in the title or first lines", lambda v: v["family"]), ("a number in the title", lambda v: v["number"]), (f"shorter than {f(ms)} s", lambda v: v["seconds"] < ms), (f"spoken faster than {f(mp)} words a minute", lambda v: v["pace"] and v["pace"] > mp), (f"title shorter than {f(ml)} letters", lambda v: v["letters"] < ml), ("aired before noon", lambda v: int(v["aired"].split()[1][:2]) < 12), ("on a weekend", lambda v: v["aired"][:3] in ("Sat", "Sun")), ("asks for a vote", lambda v: bool(v.get("poll"))))]
    X += ["", "## Differences worth a look", "", "Middle \"times\" with and without. These are hints, not proof: few videos, and several things differ at once.", "", "| What | With | Times | Without | Times |", "|---|---:|---:|---:|---:|", *[t for t in T_ if t], ""]; return "\n".join(X)
def comments():
    import yt_public as P
    for pkg in packages():
        try: yt = P.api(pkg)
        except (Exception, SystemExit): continue
        for v in pkg["videos"]:
            if not v.get("videoId") or v.get("gone") or ts(v["publishAt"]) > time.time(): continue
            try: L = yt.commentThreads().list(part="snippet", videoId=v["videoId"], maxResults=100, order="time", textFormat="plainText").execute().get("items", [])
            except Exception: continue
            t = [c["snippet"]["topLevelComment"]["snippet"] for c in L]; t = [x for x in t if x.get("authorChannelId", {}).get("value") != pkg["channel_id"] and ts(x["publishedAt"]) > time.time() - 8 * 86400]
            if t: print(f"== YouTube, {v['title'][:60]}"); [print("  -", re.sub(r"@[\w.-]+", "@...", x["textDisplay"])[:240].replace("\n", " "), f"({x['likeCount']} likes)" if x["likeCount"] else "") for x in t[:40]]
    import tt
    L = J(R / "channels/tiktok_posts.json", {}) or {}; acc = {a["brand"]: a["zernio"] for a in (J(T / "accounts.json", {}) or {}).get("accounts", []) if a["platform"] == "tiktok" and a.get("zernio")}
    for i, e in L.items():
        if e.get("state") != "out" or home.brand(i) not in acc or e["at"] < time.time() - 9 * 86400: continue
        try: C = [c for c in tt.zer("GET", "/comments", accountId=acc[home.brand(i)], postId=e["post"], limit=100).get("data", []) if not (c.get("from") or {}).get("isOwner")]
        except Exception: continue
        if C: print(f"== TikTok, {i}"); [print("  -", re.sub(r"@[\w.-]+", "@...", str(c.get("message") or ""))[:240].replace("\n", " ")) for c in C[:40]]
    import ig_post as ig
    try:
        P_, C, _ = ig.look(time.time() - 8 * 86400); L = J(R / "channels/instagram_posts.json", {}) or {}; ours, _ = ig.match(P_, L, {s["ep"]: s for s in tt.shorts()}); by = {}
        for c in C:
            if not c.get("isOwnEngagement") and ours.get(c.get("postId")): by.setdefault(ours[c["postId"]], []).append(re.sub(r"@[\w.-]+", "@...", c.get("text") or "")[:240].replace("\n", " "))
        for i, t in by.items(): print(f"== Instagram, {i}"); [print("  -", x) for x in t[:40]]
    except Exception as e: print("Instagram comments:", type(e).__name__)
if __name__ == "__main__":
    sys.stdout.reconfigure(encoding="utf-8", errors="replace"); sys.path.insert(0, str(R / "automation/instagram")); a = sys.argv[1:]; sys.argv = sys.argv[:1]; comments() if "--comments" in a else main()
