"""Finds pictures with a sudden black patch (Dec 27: one of the three drawing programs lost a face picture after a blink and drew it black; 12 of 10,700).
The three programs draw in turn, so a fault of one of them stands alone between two good neighbours.
   img-venv/Scripts/python automation/town3d/flash.py 64 [65 ...]      lists them, about 10 seconds per video
finish.py uses it by itself: the first time the faulty pictures are thrown away and drawn again, the second time the neighbour stands in for 1/30 second."""
import os, sys, numpy as np
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
from PIL import Image
def dark(f):
    im = Image.open(f); im.draft("RGB", (360, 640)); return float((np.asarray(im.convert("RGB").resize((180, 320), Image.NEAREST)).max(2) < 7).mean())
def holes(folder):
    F = {int(f.name[1:6]): f for f in Path(folder).glob("f?????.jpg")}
    with ThreadPoolExecutor(6) as P: v = dict(zip(F, P.map(dark, F.values())))
    return sorted(k for k in F if k - 1 in v and k + 1 in v and v[k] > max(v[k - 1], v[k + 1]) + .0025)
def repair(folder):
    """True = go on with the video. False = pictures were thrown away and must be drawn again."""
    folder = Path(folder); bad = holes(folder); mark = folder / "holes.txt"
    if not bad: return True
    if mark.exists():
        for k in bad: (folder / f"f{k:05d}.jpg").write_bytes((folder / f"f{k - 1:05d}.jpg").read_bytes())
        print("black patches again, neighbour used:", bad); return True
    mark.write_text(" ".join(map(str, bad))); (folder / "bad").mkdir(exist_ok=True); [os.replace(folder / f"f{k:05d}.jpg", folder / "bad" / f"f{k:05d}.jpg") for k in bad]; print("black patches, drawing again:", bad); return False
if __name__ == "__main__":
    for e in sys.argv[1:]: print(e, holes(next(p for p in Path("C:/Studio/tools/renders/bw3d").glob(f"C01-*-{e}"))), flush=True)
