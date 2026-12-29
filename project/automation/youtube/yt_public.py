"""Make videos that are already on YouTube public now (videos.update). Changes only the visibility, nothing else.

Run with the venv that has the Google client libraries:
    PY=C:/Studio/tools/yt-venv/Scripts/python.exe
    $PY automation/youtube/yt_public.py PACKAGE.json --auth ["Profile 5"]   # one-time owner sign-in; the name is the Chrome profile folder
    $PY automation/youtube/yt_public.py PACKAGE.json                        # dry run: lists visibility, views, likes and comments; changes nothing
    $PY automation/youtube/yt_public.py PACKAGE.json --now EP EP ... | all  # makes these public at once
    $PY automation/youtube/yt_public.py PACKAGE.json --hide EP EP ...       # makes these private; nothing is deleted, --now brings them back

yt_upload.py's sign-in can only upload and read. Changing a video needs a second sign-in with more rights, kept in its own
file in C:/Studio/tools/secrets/ (never in this project). Only videos in the package with "approved": true are
touched, only on the package's channel, and only after the owner said to publish them now.
"""
import json, sys
from pathlib import Path
import yt_upload as y

SCOPES = ["https://www.googleapis.com/auth/youtube.force-ssl"]
CHROME = "C:/Program Files/Google/Chrome/Application/chrome.exe"
KEEP = ("license", "embeddable", "publicStatsViewable", "selfDeclaredMadeForKids", "containsSyntheticMedia")


def token(pkg):
    return y.SECRETS / ("manage_" + Path(pkg.get("token", "yt_token.json")).name)


def api(pkg, auth=False, profile=None):
    from google.oauth2.credentials import Credentials
    from google.auth.transport.requests import Request
    from googleapiclient.discovery import build
    f = token(pkg)
    if auth:
        import webbrowser
        from google_auth_oauthlib.flow import InstalledAppFlow
        name = None
        if profile:
            name = "owner-chrome"
            webbrowser.register(name, None, webbrowser.BackgroundBrowser([CHROME, f"--profile-directory={profile}", "%s"]))
        c = InstalledAppFlow.from_client_secrets_file(str(y.CLIENT), SCOPES).run_local_server(
            port=0, prompt="select_account consent", browser=name, timeout_seconds=900)
        f.write_text(c.to_json())
    else:
        if not f.exists(): sys.exit("Not signed in for changes: run with --auth first.")
        c = Credentials.from_authorized_user_file(str(f), SCOPES)
        if not c.valid: c.refresh(Request()); f.write_text(c.to_json())
    return build("youtube", "v3", credentials=c, cache_discovery=False)


def main():
    pkg = json.loads(Path(sys.argv[1]).read_text(encoding="utf8")); a = sys.argv[2:]
    if "--auth" in a:
        rest = a[a.index("--auth") + 1:]
        yt = api(pkg, True, rest[0] if rest else None)
        ch = y.my_channel(yt); print("signed in as:", ch)
        if not any(c[0] == pkg["channel_id"] for c in ch):
            token(pkg).unlink(); print("WRONG CHANNEL: this sign-in was thrown away. Run --auth again and pick the right account.")
        return
    yt = api(pkg)
    if not any(c[0] == pkg["channel_id"] for c in y.my_channel(yt)): sys.exit("Signed-in channel is not the package channel; nothing changed.")
    mine = {v["videoId"]: v for v in pkg["videos"] if v.get("videoId") and v.get("approved")}
    flag = "--hide" if "--hide" in a else "--now"
    goal = "private" if flag == "--hide" else "public"
    want = a[a.index(flag) + 1:] if flag in a else []
    if flag == "--hide" and "all" in want: sys.exit("Name each video to hide; nothing changed.")
    items = yt.videos().list(part="status,snippet,statistics", id=",".join(mine)).execute()["items"]
    for i in items:
        v, s, n = mine[i["id"]], i["status"], i.get("statistics", {})
        print(v["ep"], i["id"], s["privacyStatus"], s.get("publishAt", ""), "kids:", s.get("selfDeclaredMadeForKids"),
              "views:", n.get("viewCount"), "likes:", n.get("likeCount"), "comments:", n.get("commentCount"), "|", i["snippet"]["title"])
        if s["privacyStatus"] == goal or not ("all" in want or v["ep"] in want): continue
        if s["uploadStatus"] != "processed": print("   not processed yet, skipped"); continue
        new = {k: s[k] for k in KEEP if k in s} | {"privacyStatus": goal}
        r = yt.videos().update(part="status", body={"id": i["id"], "status": new}).execute()["status"]
        lost = [k for k in KEEP if k in s and r.get(k) != s[k]]
        print("   ->", r["privacyStatus"], ("CHANGED TOO: " + str(lost)) if lost else "")


if __name__ == "__main__":
    main()
