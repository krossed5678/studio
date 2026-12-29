"""One picture per shot of a finished video, with captions as the viewer sees them:  img-venv python automation/town3d/sheet.py 68 [--at .55]   -> reports/town/ID_sheet.jpg
Below every picture: shot number and second, for redo.py (shot) and cover.py (second)."""
import json, subprocess, sys, tempfile
from pathlib import Path
import imageio_ffmpeg
from PIL import Image, ImageDraw
ROOT = Path(__file__).resolve().parents[2]; R = Path("C:/Studio/tools/renders/bw3d"); C = Path("C:/Studio/tools/town3d"); at = float(sys.argv[sys.argv.index("--at") + 1]) if "--at" in sys.argv else .55; F = imageio_ffmpeg.get_ffmpeg_exe()
for n in [a for a in sys.argv[1:] if a.isdigit() or a.startswith("x")]:                       # 68 = Town Tales, xname-001 = an added channel
    d = R / n if n[0] == "x" else next(R.glob(f"C01-*-{n}")); i = d.name; q = json.loads((C / f"{i}_cues.json").read_text(encoding="utf8")); S = [s[0] for s in q["shots"]] + [q["end"]]; v = ROOT / f"videos/final/{i}/{i}.mp4"; w, h, k = 200, 356, 12; W = Image.new("RGB", (w * k, (h + 18) * -(-(len(S) - 1) // k))); g = ImageDraw.Draw(W)
    with tempfile.TemporaryDirectory() as t:
        for j, (a, b) in enumerate(zip(S, S[1:])):
            sec = a + (b - a) * at; f = d / f"f{round(sec * 30):05d}.jpg"
            if v.exists(): f = Path(t) / f"{j}.jpg"; subprocess.run([F, "-y", "-loglevel", "error", "-ss", f"{sec:.2f}", "-i", str(v), "-frames:v", "1", "-vf", f"scale={w}:{h}", str(f)])
            if f.exists(): W.paste(Image.open(f).convert("RGB").resize((w, h)), (j % k * w, j // k * (h + 18)))
            g.text((j % k * w + 4, j // k * (h + 18) + h + 3), f"{j + 1}   {sec:.1f} s", fill="#ffd23e")
    o = ROOT / f"reports/town/{i}_sheet.jpg"; o.parent.mkdir(parents=True, exist_ok=True); W.save(o, quality=88); print(o, len(S) - 1, "shots")
