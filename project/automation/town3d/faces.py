"""Draws Town's own face stickers. One face = one mood; the body swaps stickers on a word, twice a second while talking, and blinks.
   python automation/town3d/faces.py            draws every mood for every person in CAST (about 30 s, only what is missing)
   python automation/town3d/faces.py --sheet F  one picture with all moods, to look at
Files: OUT/<person>_<mood>[_t|_b].png   _t = mouth open (talking), _b = eyes closed (blink)"""
from PIL import Image, ImageDraw, ImageFilter
import os, sys
from concurrent.futures import ThreadPoolExecutor
OUT = "C:/Studio/tools/town3d/faces"; S = 1024
B = dict(eh=128, ew=96, px=0, py=0, lid=0, tilt=0, lift=22, mouth="smile", tears=0, blush=1, cross=0, scribble=0, sweat=0)
MOODS = {k: {**B, **v} for k, v in dict(
    happy=dict(mouth="grin"), gentle=dict(eh=96, px=8, py=8, tilt=12, lift=8), awe=dict(eh=150, py=-28, tilt=6, lift=46, mouth="open"), shock=dict(eh=168, tilt=12, lift=58, mouth="o"),
    sad=dict(eh=112, py=22, tilt=24, lift=6, mouth="frown"), cry=dict(eh=112, py=14, tilt=28, lift=8, mouth="frown", tears=1), crysmile=dict(eh=120, py=4, tilt=26, lift=16, mouth="smile", tears=1),
    angry=dict(eh=92, py=6, tilt=-26, lift=-20, mouth="flat"), deadpan=dict(eh=92, lid=.42, tilt=0, lift=-8, mouth="flat", blush=0), smug=dict(eh=100, lid=.34, px=22, tilt=-10, lift=10, mouth="smirk"),
    itch=dict(eh=130, py=44, cross=34, tilt=10, lift=30, mouth="wobble"), scared=dict(eh=150, tilt=26, lift=34, mouth="wobble", sweat=1), think=dict(eh=112, px=34, py=-34, tilt=8, lift=18, mouth="side"),
    laugh=dict(eh=0, lift=60, mouth="open"), proud=dict(eh=0, lift=60, mouth="smile"), marker=dict(eh=96, lid=.3, tilt=20, lift=0, mouth="frown", scribble=1), look=dict(eh=132, px=40, lift=26, mouth="side"),
    plain=dict(mouth="flat", tilt=6, lift=16), yell=dict(eh=104, py=-10, tilt=-22, lift=2, mouth="yell"), bliss=dict(eh=0, lift=70, mouth="yell"), grief=dict(eh=0, lift=30, tilt=26, mouth="frown", tears=1)).items()}
CAST = {  # person: brow colour, iris colour, lashes
    "hero": ((74, 44, 28), (120, 74, 36), 0), "sister": ((96, 58, 34), (120, 74, 36), 1), "mom": ((84, 50, 30), (92, 122, 70), 1), "dad": ((84, 50, 30), (120, 74, 36), 0),
    "black": ((30, 26, 26), (74, 48, 34), 0), "blackl": ((30, 26, 26), (74, 48, 34), 1), "red": ((170, 72, 34), (76, 128, 96), 0), "redl": ((170, 72, 34), (76, 128, 96), 1),
    "blond": ((190, 146, 66), (78, 126, 176), 0), "blondl": ((190, 146, 66), (78, 126, 176), 1), "white": ((214, 214, 220), (86, 120, 150), 0), "whitel": ((214, 214, 220), (86, 120, 150), 1)}
def draw(who, mood, sfx=""):
    brow, iris, lashes = CAST[who]; m = MOODS[mood]; im = Image.new("RGBA", (S, S), (0, 0, 0, 0)); ink = (34, 22, 20, 255)
    if m["blush"]:
        b = Image.new("RGBA", (S, S), (240, 110, 110, 0)); d = ImageDraw.Draw(b)
        for x in (180, 844): d.ellipse([x - 92, 560, x + 92, 686], fill=(240, 100, 105, 140))
        im.alpha_composite(b.filter(ImageFilter.GaussianBlur(26)))
    d = ImageDraw.Draw(im); eh, w = m["eh"], m["ew"]; y = 430
    for s, x in ((-1, 312), (1, 712)):
        if eh == 0 or sfx == "_b":
            up = eh == 0; d.arc([x - w, y - 50, x + w, y + (90 if up else 40)], *((200, 340) if up else (20, 160)), fill=ink, width=24); e = 90
        else:
            e = eh; d.ellipse([x - w - 12, y - e - 12, x + w + 12, y + e + 8], fill=ink); d.ellipse([x - w, y - e, x + w, y + e], fill=(255, 255, 255, 255))
            eye = Image.new("RGBA", (S, S), (0, 0, 0, 0)); q = ImageDraw.Draw(eye); cx, cy = x + m["px"] - s * (10 + m["cross"]), y + m["py"]; r = 68
            q.ellipse([cx - r, cy - r, cx + r, cy + r], fill=iris + (255,)); q.ellipse([cx - 44, cy - 44, cx + 44, cy + 44], fill=ink)
            q.ellipse([cx - 40, cy - 52, cx - 2, cy - 14], fill=(255, 255, 255, 255)); q.ellipse([cx + 12, cy + 14, cx + 30, cy + 32], fill=(255, 255, 255, 220))
            mask = Image.new("L", (S, S), 0); ImageDraw.Draw(mask).ellipse([x - w, y - e, x + w, y + e], fill=255); im.paste(eye, (0, 0), Image.composite(eye.getchannel("A"), Image.new("L", (S, S), 0), mask)); d = ImageDraw.Draw(im)
            if m["lid"]:
                ly = y - e + 2 * e * m["lid"]; lid = Image.new("L", (S, S), 0); q = ImageDraw.Draw(lid); q.ellipse([x - w - 12, y - e - 12, x + w + 12, y + e + 8], fill=255); q.rectangle([0, ly, S, S], fill=0)
                im.paste((0, 0, 0, 0), (0, 0), lid); d = ImageDraw.Draw(im); d.line([x - w - 6, ly, x + w + 6, ly], fill=ink, width=18)
            if lashes:
                for k in (0, 1, 2): d.line([x + s * (62 + k * 20), y - e * .82 + k * 26, x + s * (118 + k * 18), y - e * .82 - 42 + k * 30], fill=ink, width=15)
        by = y - e - 44 - m["lift"] + (18 if sfx == "_b" else 0); t = m["tilt"]; inner, outer = by - t, by + t
        d.line([x - s * 92, inner, x + s * 92, outer], fill=brow + (255,), width=36)
        for q in ((x - s * 92, inner), (x + s * 92, outer)): d.ellipse([q[0] - 18, q[1] - 18, q[0] + 18, q[1] + 18], fill=brow + (255,))
        if m["tears"]: d.ellipse([x + s * 30 - 24, y + e - 14, x + s * 30 + 24, y + e + 84], fill=(110, 195, 255, 240)); d.ellipse([x + s * 30 - 10, y + e + 30, x + s * 30 + 4, y + e + 50], fill=(255, 255, 255, 230))
    if m["sweat"]: d.ellipse([890, 250, 940, 340], fill=(120, 200, 255, 235))
    if m["scribble"]:
        import random; r = random.Random(3)
        for k in range(26): a = r.uniform(-1, 1); d.line([512 + a * 40, 648 + r.uniform(-14, 14), 512 + a * 230 + r.uniform(-30, 30), 672 + abs(a) * 40 + r.uniform(-26, 26)], fill=(24, 24, 40, 255), width=13)
    mo = m["mouth"]; mo = {"grin": "grin", "open": "open", "yell": "yell"}.get(mo, "talk") if sfx == "_t" else mo; k = {"grin": 120, "open": 165}.get(mo, 0) + (44 if sfx == "_t" and mo in ("grin", "open") else 0)
    if mo in ("open", "grin"):
        d.chord([512 - 130, 740 - k, 512 + 130, 740 + k], 0, 180, fill=ink); d.chord([512 - 74, 740 + k - 92, 512 + 74, 740 + k + 26], 180, 360, fill=(226, 92, 92, 255)); d.rounded_rectangle([512 - 92, 742, 512 + 92, 772], 12, fill=(255, 255, 255, 255))
    if mo == "yell": d.ellipse([512 - 150, 640, 512 + 150, 940], fill=ink); d.chord([512 - 100, 800, 512 + 100, 960], 180, 360, fill=(226, 92, 92, 255)); d.rounded_rectangle([512 - 96, 672, 512 + 96, 716], 16, fill=(255, 255, 255, 255))
    if mo == "talk": d.ellipse([512 - 74, 716, 512 + 74, 838], fill=ink); d.chord([512 - 52, 782, 512 + 52, 846], 180, 360, fill=(226, 92, 92, 255))
    if mo == "o": d.ellipse([512 - 62, 712, 512 + 62, 878], fill=ink)
    if mo == "smile": d.arc([512 - 110, 660, 512 + 110, 810], 25, 155, fill=ink, width=22)
    if mo == "smirk": d.arc([512 - 60, 650, 512 + 170, 800], 40, 130, fill=ink, width=22)
    if mo == "frown": d.arc([512 - 100, 770, 512 + 100, 910], 205, 335, fill=ink, width=22)
    if mo == "flat": d.line([432, 790, 592, 790], fill=ink, width=22)
    if mo == "side": d.line([500, 796, 620, 780], fill=ink, width=22)
    if mo == "wobble": d.line([(420 + i * 23, 790 + (12 if i % 2 else -12)) for i in range(9)], fill=ink, width=20, joint="curve")
    im.resize((768, 768), Image.LANCZOS).save(f"{OUT}/{who}_{mood}{sfx}.png")
if __name__ == "__main__":
    os.makedirs(OUT, exist_ok=True); force = "--force" in sys.argv
    jobs = [(w, m, s) for w in CAST for m in MOODS for s in ("", "_t", "_b") if force or not os.path.exists(f"{OUT}/{w}_{m}{s}.png")]
    with ThreadPoolExecutor(6) as p: list(p.map(lambda j: draw(*j), jobs))
    print(len(jobs), "faces drawn")
    if "--sheet" in sys.argv:
        W = 9; n = list(MOODS); o = Image.new("RGB", (W * 126, 4 * 126), (242, 195, 155))
        for i, m in enumerate(n):
            for r, sfx in ((0, ""), (1, "_t")): f = Image.open(f"{OUT}/{'sister' if i % 2 else 'hero'}_{m}{sfx}.png").resize((124, 124)); o.paste(f, (i % W * 126, (i // W * 2 + r) * 126), f)
        o.save(sys.argv[sys.argv.index("--sheet") + 1])
