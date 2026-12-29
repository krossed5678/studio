"""Upload approved Shorts to YouTube through the official YouTube Data API v3 (videos.insert). Nothing else touches YouTube.

Run with the venv that has the Google client libraries:
    PY=C:/Studio/tools/yt-venv/Scripts/python.exe
    $PY automation/youtube/yt_upload.py PACKAGE.json            # dry run: checks every entry, uploads nothing
    $PY automation/youtube/yt_upload.py PACKAGE.json --auth     # one-time owner sign-in in the browser; checks the channel
    $PY automation/youtube/yt_upload.py PACKAGE.json --upload xname-001 ...   # uploads those entries if "approved": true
    $PY automation/youtube/yt_upload.py PACKAGE.json --status   # current status of uploaded entries

Secrets live outside OneDrive and outside the project (never commit or copy them):
    C:/Studio/tools/secrets/yt_client_secret.json   OAuth client (Desktop app) downloaded by the owner
    C:/Studio/tools/secrets/yt_token.json           written by --auth (refresh token) for Town Tales
    Another channel's package names its own sign-in file in the same folder with "token": "yt_token_choice.json".
Rules built in:
- Only entries with "approved": true are uploaded; the owner sets that after approving the exact title, file, settings and time.
- The signed-in channel must equal the package's channel_id, or nothing is uploaded.
- An entry that already has a videoId is never uploaded again.
- Uploads are private with publishAt (scheduled), and YouTube makes them public at that time. Since 2 November 2026 YouTube no longer
  locks uploads from unaudited projects to private (developers.google.com/youtube/v3/revision_history, read 2026-12-25).
  Quota: 100 uploads a day.
"""
import contextlib, csv, datetime as dt, json, os, sys, time
sys.stdout.reconfigure(encoding="utf-8", errors="replace")
from pathlib import Path

SECRETS = Path(os.environ.get("STUDIO_TOOLS", "C:/Studio/tools")) / "secrets"
CLIENT, TOKEN = SECRETS / "yt_client_secret.json", SECRETS / "yt_token.json"
SCOPES = ["https://www.googleapis.com/auth/youtube.upload", "https://www.googleapis.com/auth/youtube.readonly"]


def use_token(pkg):
    """Each channel has its own sign-in file; a package without "token" uses the first one (Town Tales)."""
    global TOKEN
    TOKEN = SECRETS / Path(pkg.get("token", "yt_token.json")).name


def creds(interactive=False):
    from google.oauth2.credentials import Credentials
    from google.auth.exceptions import RefreshError
    from google.auth.transport.requests import Request
    c = Credentials.from_authorized_user_file(str(TOKEN), SCOPES) if TOKEN.exists() else None
    if c and c.expired and c.refresh_token:
        try: c.refresh(Request()); TOKEN.write_text(c.to_json())
        except RefreshError: c = None          # the sign-in ran out (7 days while the Google app is in Testing): sign in again
    if not c or not c.valid:
        if not interactive: sys.exit("Not signed in: run with --auth first.")
        if not CLIENT.exists(): sys.exit(f"Missing {CLIENT}: the owner downloads the OAuth client JSON there.")
        from google_auth_oauthlib.flow import InstalledAppFlow
        c = InstalledAppFlow.from_client_secrets_file(str(CLIENT), SCOPES).run_local_server(port=0, prompt="select_account consent")
        SECRETS.mkdir(exist_ok=True); TOKEN.write_text(c.to_json())
    return c


def api(interactive=False):
    from googleapiclient.discovery import build
    return build("youtube", "v3", credentials=creds(interactive), cache_discovery=False)


def my_channel(yt):
    r = yt.channels().list(part="id,snippet", mine=True).execute()
    return [(i["id"], i["snippet"]["title"]) for i in r.get("items", [])]


@contextlib.contextmanager
def only_one(seconds=900):
    """Only one program at a time uploads or writes the posting lists (scheduler, daily.py, nm.py, by hand), so nothing can go up twice.
    Gives True when it is our turn, False when the waiting time is over. A program started by the one that has the turn (YT_LOCKED) goes right through."""
    if os.environ.get("YT_LOCKED"): yield True; return
    import msvcrt
    f = open(SECRETS.parent / "youtube.mutex", "a+b"); end = time.time() + seconds; mine = False
    while True:
        try: f.seek(0); msvcrt.locking(f.fileno(), msvcrt.LK_NBLCK, 1); mine = True; break
        except OSError:
            if time.time() > end: break
            time.sleep(1)
    old = os.environ.get("YT_LOCKED")
    try:
        if mine: os.environ["YT_LOCKED"] = "1"
        yield mine
    finally:
        if mine: os.environ.pop("YT_LOCKED", None); f.seek(0); msvcrt.locking(f.fileno(), msvcrt.LK_UNLCK, 1)
        f.close()


def check(pkg, v):
    errs = []
    if not Path(v["file"]).exists(): errs.append("file missing")
    if len(v["title"]) > 100: errs.append("title over 100 chars")
    if len(v["description"].encode("utf8")) > 5000: errs.append("description too long")
    if any(ch in v["title"] + v["description"] for ch in "<>"): errs.append("< or > not allowed")
    t = dt.datetime.fromisoformat(v["publishAt"].replace("Z", "+00:00"))
    if t < dt.datetime.now(dt.timezone.utc) + dt.timedelta(minutes=30): errs.append("publishAt is not in the future")
    return errs


def body(pkg, v):
    d = pkg["defaults"]
    return {"snippet": {"title": v["title"], "description": v["description"], "tags": v.get("tags", d["tags"]),
                        "categoryId": d["categoryId"], "defaultLanguage": d["defaultLanguage"], "defaultAudioLanguage": d["defaultLanguage"]},
            "status": {"privacyStatus": "private", "publishAt": v["publishAt"], "selfDeclaredMadeForKids": d["madeForKids"],
                       "containsSyntheticMedia": d["containsSyntheticMedia"], "license": d["license"], "embeddable": d["embeddable"]}}


def main():
    pk = Path(sys.argv[1]); pkg = json.loads(pk.read_text(encoding="utf8")); a = sys.argv[2:]; use_token(pkg)
    if "--auth" in a:
        ch = my_channel(api(True)); print("signed in as:", ch)
        print("OK: matches the package channel" if any(c[0] == pkg["channel_id"] for c in ch) else f"WRONG CHANNEL: nothing can be uploaded. Run --auth again and pick the account that owns {pkg.get('channel_name', 'this channel')}")
        return
    if "--status" in a:
        yt = api(); ids = [v["videoId"] for v in pkg["videos"] if v.get("videoId")]
        if not ids: print("nothing uploaded yet"); return
        found = yt.videos().list(part="status,snippet", id=",".join(ids)).execute()["items"]
        for x in sorted(set(ids) - {i["id"] for i in found}): print(x, "MISSING: deleted on YouTube")
        for i in found:
            s = i["status"]; print(i["id"], s.get("uploadStatus"), s.get("privacyStatus"), s.get("publishAt"), s.get("rejectionReason", ""), i["snippet"]["title"][:50])
        return
    if "--upload" in a:
        want = set(a[a.index("--upload") + 1:])
        from googleapiclient.http import MediaFileUpload
        yt = api()
        if not any(c[0] == pkg["channel_id"] for c in my_channel(yt)): sys.exit("Signed-in channel is not the package channel; nothing uploaded.")
        log = pk.parent / "upload_log.csv"
        for v in pkg["videos"]:
            if v["ep"] not in want: continue
            if v.get("videoId"): print(v["ep"], "already uploaded:", v["videoId"]); continue
            if not v.get("approved"): print(v["ep"], "NOT APPROVED, skipped"); continue
            e = check(pkg, v)
            if e: print(v["ep"], "skipped:", e); continue
            req = yt.videos().insert(part="snippet,status", body=body(pkg, v), notifySubscribers=True,
                                     media_body=MediaFileUpload(v["file"], mimetype="video/mp4", chunksize=8 * 1024 * 1024, resumable=True))
            resp = None
            while resp is None:
                st, resp = req.next_chunk()
                if st: print(f"  {v['ep']} {int(st.progress() * 100)}%", end="\r")
            v["videoId"] = resp["id"]; v["uploadedAt"] = dt.datetime.now(dt.timezone.utc).isoformat(timespec="seconds")
            pk.write_text(json.dumps(pkg, ensure_ascii=False, indent=1), encoding="utf8")
            with open(log, "a", newline="", encoding="utf8") as f:
                csv.writer(f).writerow([v["uploadedAt"], v["ep"], resp["id"], resp["status"].get("privacyStatus"), v["publishAt"], v["title"]])
            print(f"{v['ep']} uploaded: https://youtube.com/shorts/{resp['id']} ({resp['status'].get('privacyStatus')}, publishAt {v['publishAt']})")
            time.sleep(2)
        return
    n = 0
    for v in pkg["videos"]:
        e = check(pkg, v); n += not e
        print(("ok  " if not e else "BAD ") + v["ep"], v["publishAt"], "approved" if v.get("approved") else "not approved", v.get("videoId", ""), e or "", "|", v["title"])
    print(f"dry run: {n}/{len(pkg['videos'])} entries valid; nothing uploaded. Client secret present: {CLIENT.exists()}, signed in: {TOKEN.exists()}")


if __name__ == "__main__":
    with only_one() as mine: main() if mine else sys.exit("another program is uploading, nothing done")
