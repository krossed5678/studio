"""The accounts of the Studio: who is signed in, what the sign-in may do, until when it lasts. Started by server.py with the yt-venv; the owner does every sign-in.
   python automation/dashboard/accounts.py check                       asks YouTube, TikTok and Instagram about every account, writes accounts.json (--fresh: also what was asked a short time ago)
   python automation/dashboard/accounts.py youtube [--again ID] [--brand ID]     one Google sign-in; prints one JSON line with the address to open, one with the result
   python automation/dashboard/accounts.py instagram [--brand ID]      reads the Buffer key from standard input (empty: look again with the saved one), or name:NAME for an account without a key
   python automation/dashboard/accounts.py tiktok-key                  reads the Zernio key from standard input (free plan: two TikTok accounts, no card)
   python automation/dashboard/accounts.py tiktok [--again ID] [--brand ID]      one TikTok sign-in through Zernio; prints the address to open, then the result
   python automation/dashboard/accounts.py github                      reads a GitHub token from standard input and puts our free page online
   python automation/dashboard/accounts.py channel                     reads the name of a new channel from standard input; google-file: reads the file of the Google project the same way
   python automation/dashboard/accounts.py remove ID                   forgets an account that was added here (never the two first channels)
Keys and sign-ins lie in C:/Studio/tools/secrets/, never in this project, and are never printed. accounts.json holds names and numbers only."""
import datetime as dt, json, os, re, sys, time
from pathlib import Path
import requests
sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "tiktok")); import tt, home, shelf
sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "website")); import pages
sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "instagram")); import ig_post as ig
sys.stdout.reconfigure(encoding="utf-8", errors="replace"); os.environ["OAUTHLIB_RELAX_TOKEN_SCOPE"] = "1"
R = Path(__file__).resolve().parents[2]; T = Path(os.environ.get("STUDIO_TOOLS", "C:/Studio/tools")); S = T / "secrets"; F = T / "accounts.json"; PICS = Path(os.environ.get("STUDIO_PICS", Path(__file__).with_name("pictures")))
G = "https://www.googleapis.com/auth/youtube"; YSC = {"read": G + ".readonly", "upload": G + ".upload", "manage": G + ".force-ssl"}
G1 = Path(__file__).with_name("first_accounts.json"); FIRST = json.loads(G1.read_text(encoding="utf8")) if G1.exists() else {"brands": [], "accounts": []}      # our first two channels; another computer starts without any
def load(): return json.loads(F.read_text(encoding="utf8")) if F.exists() else json.loads(json.dumps(FIRST))
def save(d): t = F.with_suffix(f".tmp{os.getpid()}"); t.write_text(json.dumps(d, indent=1, ensure_ascii=False), encoding="utf8"); os.replace(t, F)
def out(**k): print(json.dumps(k, ensure_ascii=False), flush=True)
def plain(e): return re.sub(r"(access_token|client_secret|refresh_token|code)=[^&\s'\"]+", r"\1=...", str(e))[:220]
def picture(a, url):
    try:
        b = requests.get(url, timeout=15); b.raise_for_status(); (PICS / f"acc_{a['id']}.jpg").write_bytes(b.content); a["pic"] = True
    except (requests.RequestException, OSError): pass
def new_channel(name):
    """A channel without any account yet: it gets its tab and its folder, the accounts come after that."""
    name = re.sub(r"\s+", " ", name).strip()[:60]
    if len(name) < 2: return out(error="The channel needs a name.")
    d = load()
    if any(b["name"].lower() == name.lower() for b in d["brands"]): return out(error="There is a channel with this name already.")
    i = brand(d, None, name); next(b for b in d["brands"] if b["id"] == i)["kept"] = True; save(d); shelf.create(i, name); out(done=i)
def slug(s): return re.sub(r"[^a-z0-9]+", "", s.lower())[:24] or "channel"
def brand(d, want, name):
    """The channel an account belongs to: a known one, or a new one with this name."""
    if want and any(b["id"] == want for b in d["brands"]): return want
    i = "x" + slug(name); k = 2
    while any(b["id"] == i for b in d["brands"]): i = f"x{slug(name)}{k}"; k += 1
    d["brands"].append({"id": i, "name": name}); shelf.create(i, name); return i
# ---------------------------------------------------------------- YouTube
def fresh(f):
    """Renews one Google sign-in. Gives the key for an hour, what it may do, and when the sign-in itself ends (Google tells that only while the Google app is in Testing)."""
    j = json.loads((S / f).read_text()); r = requests.post(j["token_uri"], data=dict(client_id=j["client_id"], client_secret=j["client_secret"], refresh_token=j["refresh_token"], grant_type="refresh_token"), timeout=20); d = r.json()
    if r.status_code != 200: raise PermissionError(d.get("error", "refused"))
    x = d.get("refresh_token_expires_in"); return d["access_token"], d.get("scope", "").split(), time.time() + x if x else None
def channels(key):
    r = requests.get("https://www.googleapis.com/youtube/v3/channels", params=dict(part="snippet,statistics", mine="true"), headers={"Authorization": "Bearer " + key}, timeout=20); r.raise_for_status(); return r.json().get("items", [])
def about(a, c):
    s, n = c["snippet"], c["statistics"]; a.update(channel=c["id"], name=s["title"], handle=s.get("customUrl", ""), url="https://www.youtube.com/channel/" + c["id"], followers=None if n.get("hiddenSubscriberCount") else int(n.get("subscriberCount", 0)), views=int(n.get("viewCount", 0)), videos=int(n.get("videoCount", 0)))
    p = (s.get("thumbnails") or {}).get("medium") or (s.get("thumbnails") or {}).get("default")
    if p and not a.get("fixed"): picture(a, p["url"])
def youtube_check(a):
    can = set(); ends = []; first = None
    for f in dict.fromkeys((a["token"], "manage_" + a["token"])):
        if not (S / f).exists(): continue
        key, sc, end = fresh(f); can |= {k for k, v in YSC.items() if v in sc}; first = first or key
        if end: ends.append(end)
    if not first: a.update(ok=False, error="not signed in", can={}); return
    if "manage" in can: can.add("read")
    a["can"] = {k: k in can for k in YSC}; a["until"] = min(ends) if ends else None; L = channels(first); c = next((c for c in L if c["id"] == a["channel"]), None)
    if not c: a.update(ok=False, error="another channel is signed in"); return
    about(a, c); a.update(ok=True, error=None)
def google_file(t):
    """The file of the owner's Google project (client_secret_....json), dropped into the Studio. The same one works on every computer."""
    try: j = json.loads(t); k = j["installed"]; ok = k["client_id"].endswith(".apps.googleusercontent.com") and k["client_secret"]
    except (ValueError, KeyError, TypeError, AttributeError): return out(error="That isn't the right file. It comes from Google Cloud: Clients, your desktop app, Download JSON. Its name starts with client_secret." if "web" not in t[:20] else "This file belongs to a website client. The Studio needs one of the type Desktop app.")
    if not ok: return out(error="This file has no client in it.")
    S.mkdir(parents=True, exist_ok=True); (S / "yt_client_secret.json").write_text(json.dumps({"installed": k})); d = load(); d["google"] = True; save(d); out(done="google")
def youtube_login(again=None, want=None):
    from google_auth_oauthlib.flow import InstalledAppFlow
    c = S / "yt_client_secret.json"
    if not c.exists(): return out(error="The file yt_client_secret.json is missing. It comes from your Google Cloud project: Clients, your desktop app, download.")
    flow = InstalledAppFlow.from_client_secrets_file(str(c), list(YSC.values()))
    try: k = flow.run_local_server(port=0, open_browser=False, prompt="select_account consent", authorization_prompt_message='{{"url": "{url}"}}', success_message="Signed in. You can close this page and go back to the Studio.", timeout_seconds=900)
    except Exception as e: return out(error="Google said no: " + plain(e) if "access_denied" in str(e) else "The sign-in wasn't finished. " + plain(e))
    tok = json.loads(k.to_json()); got = (flow.oauth2session.token or {}).get("scope") or tok.get("scopes") or []; got = got.split() if isinstance(got, str) else got; tok["scopes"] = [s for s in YSC.values() if s in got]
    return youtube_keep(tok, channels(k.token), again, want)
def youtube_keep(tok, L, again=None, want=None):
    d = load(); known = {a.get("channel"): a for a in d["accounts"] if a["platform"] == "youtube"}; old = next((a for a in d["accounts"] if a["id"] == again), None)
    if not L: return out(error="This Google account has no YouTube channel yet. Create one on YouTube first, then sign in again.")
    if old and not any(c["id"] == old["channel"] for c in L): return out(error=f"That was {L[0]['snippet']['title']}, not {old['name']}. Nothing was changed. Try again and pick {old['name']}.")
    c = next((c for c in L if old and c["id"] == old["channel"]), L[0]); a = old or known.get(c["id"])
    if not a:
        n = c["snippet"]["title"]; a = {"id": "yt-" + c["id"][-8:], "platform": "youtube", "brand": brand(d, want, n), "name": n, "token": f"yt_token_{slug(n)}_{slug(c['id'][-5:])}.json", "added": round(time.time())}; d["accounts"].append(a)
    S.mkdir(exist_ok=True); [(S / f).write_text(json.dumps(tok)) for f in (a["token"], "manage_" + a["token"])]      # one sign-in with all three rights serves both files that our upload programs read
    about(a, c); a["signedIn"] = round(time.time())
    try: youtube_check(a)
    except Exception as e: a.update(ok=False, error=plain(e))
    a["checked"] = round(time.time()); save(d); out(done=a["id"])
# ---------------------------------------------------------------- Instagram, through Buffer's free plan (three channels, no card; signs in with Instagram itself, no Facebook)
def instagram_check(a, fresh=False):
    if not ig.KEY.exists(): a.update(ok=None, can={}, until=None, error=None); return      # shown, but its numbers are read by hand on the daily round
    m = ig.J(ig.MEM, {}) or {}
    if fresh or time.time() - m.get("seen", 0) > (6 if a.get("ok") else 1) * 3600: m = ig.channels()
    c = next((c for c in m["channels"] if c["id"] == a.get("buffer") or c["name"].lower().lstrip("@") == a["name"].lower()), None)
    if not c: a.pop("buffer", None); a.update(ok=None, can={}, until=None, error=None); return
    bad = "Instagram wants a new sign-in at Buffer" if c["isDisconnected"] else "locked at Buffer, more than three channels are connected" if c["isLocked"] else "the queue is paused at Buffer" if c["isQueuePaused"] else "not a Creator or Business account at Buffer, so nothing can go up by itself" if c["type"] == "profile" else None
    a.update(buffer=c["id"], url=f"https://www.instagram.com/{a['name']}/", until=None, ok=not bad, error=bad, can={"publish": not bad, "read": not bad})
    if c.get("avatar") and not a.get("fixed") and not a.get("pic"): picture(a, c["avatar"])
def instagram_key(k, want=None):
    k = k.strip()
    if k and not re.fullmatch(r"[\w.~+/=-]{20,3000}", k): return out(error="That doesn't look like a key from Buffer. It's one long line of letters and numbers.")
    if not k and not ig.KEY.exists(): return out(error="First the key from Buffer is needed.")
    try: m = ig.channels(k or None)
    except tt.Refused as e: return out(error="Buffer doesn't take this key. Copy it once more, all of it." if e.status == 401 else f"Buffer said: {plain(e)}")
    except requests.RequestException as e: return out(error="Buffer didn't answer. Try it once more in a minute.")
    if k: S.mkdir(exist_ok=True); ig.KEY.write_text(json.dumps({"key": k, "added": round(time.time())}))
    d = load(); d["buffer"] = {"accounts": len(m["channels"]), "room": m["room"]}; L = [a for a in d["accounts"] if a["platform"] == "instagram"]
    for c in m["channels"]:
        n = c["name"].lower().lstrip("@")
        if want and not any(a["name"].lower() == n for a in L) and len(m["channels"]) <= 3: a = {"id": "ig-" + slug(n), "platform": "instagram", "brand": brand(d, want if not any(a["brand"] == want for a in L) else None, n), "name": n, "added": round(time.time())}; d["accounts"].append(a); L.append(a)
    for a in L: instagram_check(a); a["checked"] = round(time.time()); a.get("ok") and a.update(signedIn=round(time.time()))
    save(d); got = [a["name"] for a in L if a.get("ok")]; miss = [a["name"] for a in L if not a.get("ok")]
    if miss: return out(error=(f"The key works. {', '.join('@' + x for x in got)} is connected. " if got else "The key works. ") + "; ".join(f"@{a['name']}: {a.get('error') or 'not at Buffer yet'}" for a in L if not a.get("ok")) + ". Connect it at Buffer, then press \"Look again\".", saved=True)
    out(done=next(a["id"] for a in L if a.get("ok")))
def instagram_name(u, want=None):
    """An account without a key: it is shown and planned, its numbers are read by hand."""
    u = u.strip().lstrip("@").lower(); d = load()
    if not re.fullmatch(r"[a-z0-9._]{1,30}", u): return out(error="An Instagram name has only letters, numbers, dots and underscores.")
    a = next((a for a in d["accounts"] if a["platform"] == "instagram" and a["name"].lower() == u), None)
    if not a: a = {"id": "ig-" + slug(u), "platform": "instagram", "brand": brand(d, want, u), "name": u, "url": f"https://www.instagram.com/{u}/", "added": round(time.time()), "ok": None, "can": {}}; d["accounts"].append(a); save(d)
    out(done=a["id"])
# ---------------------------------------------------------------- TikTok, through Zernio's free plan (never more than two accounts: $0 is the owner's hard limit)
def tiktok_key(k):
    k = k.strip()
    if not re.fullmatch(r"sk_[0-9a-fA-F]{64}", k): return out(error="That doesn't look like a Zernio key. It starts with sk_ and is 67 characters long.")
    try: n = len(tt.connected(k))
    except tt.Refused as e: return out(error=f"Zernio doesn't take this key: {plain(e)}")
    S.mkdir(exist_ok=True); tt.KEY.write_text(json.dumps({"key": k, "added": round(time.time())})); d = load(); d["zernio"] = {"accounts": n}; save(d); out(done="key")
def tiktok_check(a):
    if not a.get("zernio") or not tt.KEY.exists(): a.update(ok=None, can={}, error=None); return
    z = next((x for x in tt.connected() if x["id"] == a["zernio"]), None)
    if not z: a.update(ok=False, error="not connected any more", can={}); return
    a.update(name=z.get("username") or a["name"], url=z.get("profileUrl") or f"https://www.tiktok.com/@{z.get('username')}", followers=z.get("followersCount"), until=None); l = tt.zer("GET", f"/accounts/{a['zernio']}/publishing-limits", mediaType="video"); pub = any(p.get("value") == "PUBLIC_TO_EVERYONE" for p in l.get("privacyLevels") or [])
    a["can"] = {"publish": pub and l.get("canPostMore") is not False, "read": True}; a.update(ok=not z.get("needsReconnection"), error="TikTok wants a new sign-in" if z.get("needsReconnection") else None)
    if z.get("profilePicture") and not a.get("pic"): picture(a, z["profilePicture"])
def tiktok_login(again=None, want=None):
    if not tt.KEY.exists(): return out(error="First the key from Zernio is needed.")
    d = load(); old = next((a for a in d["accounts"] if a["id"] == again), None); want = old["brand"] if old else want; have = tt.connected()
    if not old and len(have) >= tt.FREE: return out(error=f"Two accounts are connected already. A third one would cost money, so I don't connect it. Remove one at Zernio first: {', '.join(x['username'] for x in have)}.")
    b = next((b for b in d["brands"] if b["id"] == want), None)
    if not b: return out(error="Choose which channel this TikTok account belongs to.")
    try:
        P = tt.zer("GET", "/profiles", externalId=b["id"]).get("data", []); p = P[0]["id"] if P else tt.zer("POST", "/profiles", {"name": b["name"], "timezone": "America/New_York", "externalId": b["id"]})["id"]
        c = tt.zer("POST", "/connections", {"platform": "tiktok", "profileId": p, **({"reconnectAccountId": old["zernio"]} if old and old.get("zernio") else {})})
    except tt.Refused as e: return out(error="Zernio asks for money here. I stopped, because nothing may cost anything." if e.status == 402 else plain(e))
    out(url=c["authUrl"]); end = time.time() + 1500
    while time.time() < end:
        time.sleep(float(os.environ.get("STUDIO_WAIT", 3)))
        try: s = tt.zer("GET", f"/connections/{c['id']}")
        except requests.RequestException: continue
        if s["status"] in ("failed", "expired"): e = s.get("error"); return out(error="TikTok's sign-in didn't work: " + plain(e.get("message") if isinstance(e, dict) else e or s["status"]))
        if s["status"] == "connected": break
    else: return out(error="The sign-in wasn't finished. Try it once more.")
    z = next((x for x in tt.connected() if x["id"] in s["accountIds"]), None)
    if not z: return out(error="The account didn't show up at Zernio. Try it once more.")
    d = load(); u = z["username"]; a = next((a for a in d["accounts"] if a["platform"] == "tiktok" and (a["id"] == again or a.get("zernio") == z["id"] or a["brand"] == want)), None)
    if not a: a = {"id": "tt-" + slug(u), "platform": "tiktok", "brand": want, "added": round(time.time())}; d["accounts"].append(a)
    a.update(name=u, zernio=z["id"], signedIn=round(time.time()))
    try: tiktok_check(a)
    except Exception as e: a.update(ok=False, error=plain(e))
    a["checked"] = round(time.time()); save(d); out(done=a["id"])
# ---------------------------------------------------------------- our free page on GitHub Pages
def github_key(k):
    k = k.strip()
    if not re.fullmatch(r"(github_pat_|ghp_)\w{20,255}", k): return out(error="That doesn't look like a GitHub token. It starts with github_pat_.")
    try:
        c = {"token": k, "user": "", "repo": "studio"}; c["user"] = pages.gh("GET", "/user", c=c)["login"]; i = pages.gh("GET", f"/repos/{c['user']}/studio", c=c)
        if i.get("private"): return out(error="The repository \"studio\" is private. Free pages only work with a public one.")
        pages.push(c=c); url = pages.base(c)
    except (RuntimeError, requests.RequestException) as e: return out(error=("There is no repository named studio, or the token may not reach it. " if "404" in str(e) else "") + plain(e))
    S.mkdir(exist_ok=True); pages.KEY.write_text(json.dumps(c)); d = load(); d["page"] = {"url": url, "added": round(time.time())}; save(d); out(done="page", url=url)
def check(fresh=False):
    d = load(); asked = False
    for a in d["accounts"]:
        try:
            if a["platform"] == "instagram": instagram_check(a, fresh and not asked); asked = True
            else: {"youtube": youtube_check, "tiktok": tiktok_check}[a["platform"]](a)
        except tt.Refused as e:
            if e.status == 429: continue                                   # only too many questions for now: keep what we know
            a.update(ok=False, error="the key isn't valid any more" if e.status == 401 else plain(e))
        except PermissionError as e: a.update(ok=False, error="the sign-in ran out" if "invalid_grant" in str(e) else plain(e))
        except requests.RequestException: continue                       # no internet: keep what we know
        a["checked"] = round(time.time())
    new = load(); mine = {a["id"]: a for a in d["accounts"]}               # somebody may have signed in while we were asking: a newer sign-in always wins
    d = {**new, "accounts": [mine[a["id"]] if a["id"] in mine and mine[a["id"]].get("signedIn") == a.get("signedIn") else a for a in new["accounts"]]}; d["time"] = round(time.time()); d["google"] = (S / "yt_client_secret.json").exists(); save(d); return d
def remove(i):
    d = load(); a = next((a for a in d["accounts"] if a["id"] == i), None)
    if not a or a.get("fixed"): return out(error="This account stays: the scheduler works with it.")
    d["accounts"].remove(a); d["brands"] = [b for b in d["brands"] if b["id"] in ("c1", "c2") or b.get("kept") or shelf.channel(b["id"]).get("saved") or any(x["brand"] == b["id"] for x in d["accounts"])]; save(d)
    for f in ([a["token"], "manage_" + a["token"]] if a.get("token") else []): (S / f).unlink(missing_ok=True)
    (PICS / f"acc_{i}.jpg").unlink(missing_ok=True); out(done=i)
if __name__ == "__main__":
    A = sys.argv[1:]; opt = lambda k: A[A.index(k) + 1] if k in A else None; c = A[0] if A else "check"
    if c == "check": d = check("--fresh" in A); [print(a["id"], a["name"], a.get("ok"), a.get("can"), dt.datetime.fromtimestamp(a["until"]).strftime("until %b %d %H:%M") if a.get("until") else "", a.get("error") or "") for a in d["accounts"]]
    elif c == "youtube": youtube_login(opt("--again"), opt("--brand"))
    elif c == "instagram": t = sys.stdin.read(); instagram_name(t[5:], opt("--brand")) if t.startswith("name:") else instagram_key(t, None if opt("--again") else opt("--brand") or "new")
    elif c == "tiktok-key": tiktok_key(sys.stdin.read())
    elif c == "tiktok": tiktok_login(opt("--again"), opt("--brand"))
    elif c == "channel": new_channel(sys.stdin.read())
    elif c == "google-file": google_file(sys.stdin.read())
    elif c == "github": github_key(sys.stdin.read())
    elif c == "remove": remove(A[1])
