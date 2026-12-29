"""Small preview pictures for the dashboard, one per video: automation/dashboard/pictures/ID.jpg. Run again after new sheets, thumbnails or covers: only missing or older ones are made.
   python automation/dashboard/pictures.py [FOLDER_WITH_pNN]     pNN = test pictures of a Town story from play.py (s01_0.jpg ...); their sheet is kept in reports/town3d/sheets/"""
import json, re, sys
from pathlib import Path
from PIL import Image
R = Path(__file__).resolve().parents[2]; OUT = Path(__file__).with_name("pictures"); OUT.mkdir(exist_ok=True); n = 0
def put(i, src, box=None, size=(270, 480)):
    global n; out = OUT / f"{i}.jpg"
    if out.exists() and out.stat().st_mtime > src.stat().st_mtime: return
    im = Image.open(src).convert("RGB"); im = im.crop(box) if box else im; im.thumbnail(size, Image.LANCZOS); im.save(out, quality=84); n += 1
if len(sys.argv) > 1:
    for d in Path(sys.argv[1]).glob("p*"):
        m = re.fullmatch(r"p(\d+)", d.name); L = sorted(d.glob("s*_0.jpg"))
        if not m or int(m[1]) < 80 or not L: continue
        i = f"C01-20261228-{m[1]}"; put(i, L[0]); s = R / f"reports/town3d/sheets/{i}.jpg"
        if not s.exists() or s.stat().st_mtime < L[-1].stat().st_mtime:
            P = [Image.open(f).convert("RGB") for f in L]; w, h = 300, round(300 * P[0].height / P[0].width); S = Image.new("RGB", (6 * w, -(-len(P) // 6) * h))
            for k, p in enumerate(P): S.paste(p.resize((w, h), Image.LANCZOS), (k % 6 * w, k // 6 * h))
            S.save(s, quality=82)
for f in (R / "reports/choice").glob("C02-*_sheet.jpg"):
    i = f.name[:-10]; im = Image.open(f); w = im.width / 6
    if not (R / f"videos/final/{i}/{i}_cover.jpg").exists(): put(i, f, (0, 0, int(w), int(w * 16 / 9)))
for f in (R / "videos/final").glob("*/*_cover.jpg"): put(f.name[:-10], f)
for d in [*(R / "videos/final").glob("C01-2026122[89]-*"), *(R / "videos/final").glob("x*-???")]:      # a finished film that waits for its cover: one frame, until the cover is there
    f = d / f"{d.name}_phone.mp4"; o = OUT / f"{d.name}.jpg"
    if f.exists() and not o.exists():
        import imageio_ffmpeg, subprocess
        subprocess.run([imageio_ffmpeg.get_ffmpeg_exe(), "-v", "error", "-ss", "3.5", "-i", str(f), "-frames:v", "1", "-vf", "scale=270:-2", "-q:v", "3", str(o)], creationflags=0x08000000); n += o.exists()
for f in (R / "reports/choice/whatif").glob("W*_thumb_a.jpg"):
    new = f.with_name(f.name.replace("_a.", "_c.")); put("C02W-" + f.name[1:3], new if new.exists() else f, size=(480, 270))
for f in (R / "channels/channel-02/posting").glob("C02L-*.json"):
    t = json.loads(f.read_text(encoding="utf8")).get("thumbnail"); t = t and (R / t)
    if t and t.exists(): put(f.stem, t, size=(480, 270))
print(n, "new,", len(list(OUT.glob("*.jpg"))), "in all")
