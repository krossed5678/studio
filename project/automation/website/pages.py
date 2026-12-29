"""Our free page on GitHub Pages ($0, public repository). Two jobs: the home, privacy and terms pages that Google and Meta ask for, and a public address where Instagram picks up a Reel and its cover for some minutes.
Everything else in the repository stays as it is (our program is public there since Dec 29, 2026), and every commit belongs to the account the token is from, never to somebody else.
Access: content-ops-tools/secrets/github.json {"token","user","repo"}, written by accounts.py github; the token only reaches this one repository."""
import base64, json, os, sys, time
from pathlib import Path
import requests
H = Path(__file__).resolve().parent; T = Path(os.environ.get("STUDIO_TOOLS", "C:/Studio/tools")); KEY = T / "secrets/github.json"; API = os.environ.get("GITHUB_API", "https://api.github.com"); SITE = ("index.html", "privacy.html", "terms.html", "style.css"); WHO = None
def conf(): return json.loads(KEY.read_text()) if KEY.exists() else None
def gh(m, path, body=None, c=None, ok=(200, 201, 204)):
    c = c or conf(); r = requests.request(m, API + path, json=body, timeout=180, headers={"Authorization": "Bearer " + c["token"], "Accept": "application/vnd.github+json", "X-GitHub-Api-Version": "2022-11-28"})
    if r.status_code not in ok: raise RuntimeError(f"GitHub {r.status_code}: {(r.json() if r.content else {}).get('message', '')}"[:200])
    return r.json() if r.content else {}
def who(c):
    """The owner's account with GitHub's own anonymous address. A made-up name can belong to a stranger: "studio" did (Dec 29, 2026)."""
    u = gh("GET", f"/users/{c['user']}", c=c); return {"name": u["login"], "email": f"{u['id']}+{u['login']}@users.noreply.github.com"}
def base(c=None):
    """The address of the page. Switches Pages on when it isn't yet."""
    c = c or conf(); r = f"/repos/{c['user']}/{c['repo']}"
    try: return gh("GET", r + "/pages", c=c)["html_url"].rstrip("/") + "/"
    except RuntimeError as e:
        if "404" not in str(e): raise
    try: return gh("POST", r + "/pages", {"source": {"branch": "main", "path": "/"}}, c)["html_url"].rstrip("/") + "/"
    except RuntimeError as e:                                          # needs the permission "Administration", which our token doesn't get
        raise RuntimeError(f"GitHub Pages isn't switched on yet. Open github.com/{c['user']}/{c['repo']}/settings/pages, choose the branch main, press Save, then paste the token again.") if "403" in str(e) else e
def push(files=None, c=None):
    """Puts the three pages and these files ({name: path}) online. What else is there stays."""
    c = c or conf(); r = f"/repos/{c['user']}/{c['repo']}"; F = {n: (H / n).read_bytes() for n in SITE} | {".nojekyll": b""} | {n: Path(p).read_bytes() for n, p in (files or {}).items()}
    tree = [{"path": n, "mode": "100644", "type": "blob", "sha": gh("POST", r + "/git/blobs", {"content": base64.b64encode(b).decode(), "encoding": "base64"}, c)["sha"]} for n, b in F.items()]
    try: old = gh("GET", r + "/git/ref/heads/main", c=c)["object"]["sha"]
    except RuntimeError: old = None                                      # an empty repository
    me = who(c); s = gh("POST", r + "/git/commits", {"message": "Update the pages", "tree": gh("POST", r + "/git/trees", {"tree": tree, **({"base_tree": gh("GET", r + f"/git/commits/{old}", c=c)["tree"]["sha"]} if old else {})}, c)["sha"], "parents": [old] if old else [], "author": me, "committer": me}, c)["sha"]
    try: gh("PATCH", r + "/git/refs/heads/main", {"sha": s}, c)
    except RuntimeError as e:
        if "422" not in str(e) and "404" not in str(e): raise
        gh("POST", r + "/git/refs", {"ref": "refs/heads/main", "sha": s}, c)
def online(url, size=None, wait=900):
    end = time.time() + wait
    while time.time() < end:
        try:
            r = requests.get(url, stream=True, timeout=30, headers={"Cache-Control": "no-cache"}); n = int(r.headers.get("Content-Length") or 0); r.close()
            if r.status_code == 200 and (size is None or n == size): return True
        except requests.RequestException: pass
        time.sleep(float(os.environ.get("STUDIO_WAIT", 10)))
    return False
def host(files):
    """{name: path} -> {name: public address}, when all of them can be reached."""
    b = base(); push(files)
    for n, p in files.items():
        if not online(b + n, Path(p).stat().st_size): raise RuntimeError(f"{n} didn't come online at GitHub Pages")
    return {n: b + n for n in files}
if __name__ == "__main__":
    if "--push" in sys.argv: push(); print(base())
    else: print(base() if conf() else "not set up")
