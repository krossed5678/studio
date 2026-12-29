"""Preview assembly (place renders and drafts). Final channel assembly belongs to Codex; this makes reviewable 9:16 MP4s.

    python automation/roblox/assemble.py PLAN.resolved.json FRAMES_DIR OUT.mp4 [--no-captions] [--fps 30]
Crops the measured viewport to 9:16, scales to 1080x1920, burns word-chunk captions from the voice timings
(every spoken word exactly once, asserted), applies plan "post" effects (flash, black, tint), cuts the voice to the
plan range, loudness-normalises (-14 LUFS, TP -1.5) and writes OUT.mp4 plus OUT_phone.mp4 (smaller copy).
"""
import argparse, json, subprocess, sys, tempfile
from pathlib import Path
import numpy as np
from PIL import Image, ImageDraw, ImageFont
import imageio_ffmpeg

sys.path.insert(0, str(Path(__file__).resolve().parent))
from plan import ROOT, words_from_voice, norm  # noqa: E402

FFMPEG = imageio_ffmpeg.get_ffmpeg_exe()
FONT = "C:/Windows/Fonts/impact.ttf"          # stickers
CAP_FONT = "C:/Windows/Fonts/ARLRDBD.TTF"     # captions: Arial Rounded MT Bold (rounded heavy sans, as in current hits)
if not Path(CAP_FONT).exists(): CAP_FONT = "C:/Windows/Fonts/seguibl.ttf"      # comes with Office, not with every Windows
W, H = 1080, 1920
CAP_Y = 0.74          # caption centre as share of height (lower-middle, still above the bottom ~20% platform UI)
HILITE = (255, 214, 0)


def chunks_for(voice_json, t0, t1, max_words=1):
    """Caption chunks: split each line at punctuation, max 3 words; each chunk carries its word timings."""
    _, words = words_from_voice(voice_json)
    out, cur = [], []
    for i, w in enumerate(words):
        cur.append(w)
        end_line = i + 1 == len(words) or words[i + 1]["line"] != w["line"]
        punct = w["raw"][-1] in ",.!?\"" if w["raw"] else False
        if len(cur) >= max_words or end_line or punct:
            out.append(cur); cur = []
    if cur:
        out.append(cur)
    sel = [c for c in out if c[0]["s"] < t1 and c[-1]["e"] > t0]
    # assert every spoken word in range appears exactly once
    spoken = [w for w in words if w["s"] < t1 and w["e"] > t0]
    flat = [w for c in sel for w in c]
    ids = [id(x) for x in flat]
    assert len(ids) == len(set(ids)) and {id(x) for x in spoken} <= set(ids), "caption words != spoken words"
    return sel


CAP_MAXW = W * 0.88   # captions never wider than this
CAP_ALT_Y = (0.64, 0.56)   # caption positions to try when a sticker covers the usual one (all above the bottom UI zone)
_MEAS = ImageDraw.Draw(Image.new("RGB", (8, 8)))


def caption_layout(chunk, cy=CAP_Y):
    """Lines, font size and box for a caption chunk. Shrinks the font so no line is wider than CAP_MAXW."""
    toks = [w["raw"].strip('"') for w in chunk]
    size = 92
    while True:
        f = ImageFont.truetype(CAP_FONT, size)
        sp = _MEAS.textlength(" ", font=f)
        widths = [_MEAS.textlength(x, font=f) for x in toks]
        lines = [list(range(len(toks)))]
        if sum(widths) + sp * (len(toks) - 1) > CAP_MAXW and len(toks) > 1:   # two lines
            cut = len(toks) // 2 + len(toks) % 2
            lines = [list(range(cut)), list(range(cut, len(toks)))]
        lws = [sum(widths[i] for i in idxs) + sp * (len(idxs) - 1) for idxs in lines]
        if max(lws) <= CAP_MAXW or size <= 60:
            break
        size -= 4
    lh = round(size * 1.13)
    y0 = H * cy - lh * len(lines) / 2
    box = ((W - max(lws)) / 2 - 12, y0 - 12, (W + max(lws)) / 2 + 12, y0 + lh * len(lines) + 12)
    return dict(toks=toks, font=f, sp=sp, widths=widths, lines=lines, lws=lws, lh=lh, y0=y0, box=box)


NUM_WORDS = {"zero", "one", "two", "three", "four", "five", "six", "seven", "eight", "nine", "ten", "eleven", "twelve",
             "twenty", "thirty", "forty", "fifty", "hundred", "thousand", "million", "once", "twice", "first", "last"}


def _caption_layers(size, lay):
    """Build the full-size shadow and lettering once per static caption layout."""
    from PIL import ImageFilter
    sh = Image.new("RGBA", size, (0, 0, 0, 0)); sd = ImageDraw.Draw(sh)
    fg = Image.new("RGBA", size, (0, 0, 0, 0)); fd = ImageDraw.Draw(fg)
    for li, idxs in enumerate(lay["lines"]):
        x = (W - lay["lws"][li]) / 2
        for i in idxs:
            y = lay["y0"] + li * lay["lh"]
            tok = lay["toks"][i]
            key = norm(tok)
            col = HILITE if (any(ch.isdigit() for ch in tok) or key in NUM_WORDS) else (255, 255, 255)
            sd.text((x + 5, y + 8), tok, font=lay["font"], fill=(0, 0, 0, 170), stroke_width=8, stroke_fill=(0, 0, 0, 170))
            fd.text((x, y), tok, font=lay["font"], fill=col + (255,), stroke_width=7, stroke_fill=(20, 20, 30, 255))
            x += lay["widths"][i] + lay["sp"]
    sh = sh.filter(ImageFilter.GaussianBlur(6))
    return sh, fg


def draw_caption(img, chunk, t, lay):
    """White rounded word, dark outline, soft drop shadow; numbers in yellow."""
    sh, fg = _caption_layers(img.size, lay)
    base = img.convert("RGBA"); base.alpha_composite(sh); base.alpha_composite(fg)
    img.paste(base.convert("RGB"))


class StaticCaptionCache:
    """One entry per film. Planned layouts must stay immutable during playback.

    Reuse only the two transparent layers. Each frame has its own background.
    Call draw_caption directly for animated captions or mutable layouts.
    """
    def __init__(self):
        self.layout = None
        self.size = None
        self.layers = ()
        self.box = None

    def __call__(self, img, chunk, t, lay):
        if img.mode != "RGB":
            return draw_caption(img, chunk, t, lay)

        if lay is not self.layout or img.size != self.size:
            layers = _caption_layers(img.size, lay)
            # Find bounds after the full-size blur so its edges remain intact.
            bounds = [box for layer in layers if (box := layer.getbbox())]
            if bounds:
                left, top, right, bottom = zip(*bounds)
                box = min(left), min(top), max(right), max(bottom)
                self.layers = tuple(layer.crop(box) for layer in layers)
                self.box = box
            else:
                self.layers, self.box = (), None
            self.layout, self.size = lay, img.size

        if self.box is not None:
            tile = img.crop(self.box).convert("RGBA")
            # Two passes preserve the original per-layer integer rounding.
            for layer in self.layers:
                tile.alpha_composite(layer)
            img.paste(tile.convert("RGB"), self.box)


def sticker_box(p):
    """Screen box (x0, y0, x1, y1) a text or burst sticker covers at rest, rotation included."""
    import math
    cx, cy = p.get("x", 0.5) * W, p.get("y", 0.3) * H
    if p["type"] == "burst":
        r = p.get("size", 330) * 1.1
        return (cx - r, cy - r, cx + r, cy + r)
    f = ImageFont.truetype(FONT, int(p.get("size", 150)))
    hw = _MEAS.textlength(p["text"], font=f) / 2 + 12
    hh = f.size / 2 + 12
    a = math.radians(abs(p.get("rot", 0)))
    rw, rh = hw * math.cos(a) + hh * math.sin(a), hw * math.sin(a) + hh * math.cos(a)
    return (cx - rw, cy - rh, cx + rw, cy + rh)


def overlaps(a, b, pad=6):
    return a[0] < b[2] + pad and b[0] < a[2] + pad and a[1] < b[3] + pad and b[1] < a[3] + pad


def fit_stickers(post):
    """Shrink stickers wider than the frame; end a sticker early when a later one would land on top of it."""
    post = [dict(p) for p in post]
    for p in post:
        if p["type"] == "text":
            while p.get("size", 150) > 60:
                b = sticker_box(p)
                if b[2] - b[0] <= W * 0.94:
                    break
                p["size"] = p.get("size", 150) - 6
    st = sorted([p for p in post if p["type"] in ("text", "burst")], key=lambda p: p["t"])
    for i, a in enumerate(st):
        for b in st[i + 1:]:
            if b["t"] < a["t"] + a.get("dur", 0.1) and overlaps(sticker_box(a), sticker_box(b)):
                a["dur"] = max(0.05, b["t"] - a["t"])
    return post


def plan_captions(chunks, post, t_end):
    """Each chunk shows from its first word until the next chunk starts (or 0.35 s after its last word, whichever is
    first), so exactly one caption is up at a time. The position moves off any sticker it would touch."""
    out = []
    for k, c in enumerate(chunks):
        s = c[0]["s"]
        e = c[-1]["e"] + 0.35
        if k + 1 < len(chunks):
            e = min(e, chunks[k + 1][0]["s"])
        e = min(max(e, c[-1]["e"]), t_end)
        live = [sticker_box(p) for p in post if p["type"] in ("text", "burst")
                and p["t"] < e and p["t"] + p.get("dur", 0.1) > s]
        lay = None
        for cy in (CAP_Y,) + CAP_ALT_Y:
            cand = caption_layout(c, cy)
            if not any(overlaps(cand["box"], b) for b in live):
                lay = cand; break
        if lay is None:
            lay = caption_layout(c, CAP_ALT_Y[0])
            print(f"warning: caption at {s:.2f} s still touches a sticker")
        out.append((s, e, c, lay))
    return out


def apply_post(img, post, t):
    for p in post:
        t0, dur = p["t"], p.get("dur", 0.1)
        if not (t0 <= t < t0 + dur):
            continue
        u = (t - t0) / dur
        if p["type"] == "flash":
            a = (1 - u) * p.get("strength", 0.8)
            img = Image.blend(img, Image.new("RGB", img.size, tuple(p.get("color", [255, 255, 255]))), a)
        elif p["type"] == "black":
            img = Image.new("RGB", img.size, (0, 0, 0))
        elif p["type"] == "text":                     # comic sticker, pops in
            d = ImageDraw.Draw(img)
            pop = 1 + 0.35 * max(0.0, 1 - (t - t0) / 0.12) ** 2
            f = ImageFont.truetype(FONT, int(p.get("size", 150) * pop))
            layer = Image.new("RGBA", img.size, (0, 0, 0, 0))
            ld = ImageDraw.Draw(layer)
            tw = ld.textlength(p["text"], font=f)
            x, y = p.get("x", 0.5) * W - tw / 2, p.get("y", 0.3) * H - f.size / 2
            ld.text((x, y), p["text"], font=f, fill=tuple(p.get("color", [255, 214, 0])), stroke_width=12, stroke_fill=(0, 0, 0))
            if p.get("rot"):
                layer = layer.rotate(p["rot"], center=(p.get("x", 0.5) * W, p.get("y", 0.3) * H))
            img = img.convert("RGBA"); img.alpha_composite(layer); img = img.convert("RGB")
        elif p["type"] == "burst":                    # jagged shout burst with an emblem letter (no words)
            import math, random
            pop = 1 + 0.45 * max(0.0, 1 - (t - t0) / 0.15) ** 2
            R = p.get("size", 330) * pop
            rnd = random.Random(int(t * 30))            # shake changes every frame
            cx = p.get("x", 0.5) * W + rnd.uniform(-10, 10); cy = p.get("y", 0.3) * H + rnd.uniform(-10, 10)
            layer = Image.new("RGBA", img.size, (0, 0, 0, 0)); ld = ImageDraw.Draw(layer)
            n = 20; srng = random.Random(7)
            def star(scale):
                pts = []
                for k in range(2 * n):
                    a = math.pi * k / n + math.radians(p.get("rot", 0))
                    r = (R if k % 2 == 0 else R * 0.68) * scale * (srng.uniform(0.85, 1.12) if k % 2 == 0 else 1)
                    pts.append((cx + math.cos(a) * r, cy + math.sin(a) * r))
                return pts
            ld.polygon(star(1.08), fill=(0, 0, 0, 255)); srng.seed(7)
            ld.polygon(star(1.0), fill=tuple(p.get("color", [255, 214, 0])) + (255,))
            rc = R * 0.46
            ld.ellipse((cx - rc - 14, cy - rc - 14, cx + rc + 14, cy + rc + 14), fill=(0, 0, 0, 255))
            ld.ellipse((cx - rc, cy - rc, cx + rc, cy + rc), fill=tuple(p.get("bg", [255, 255, 255])) + (255,),
                       outline=tuple(p.get("fg", [200, 70, 20])) + (255,), width=int(rc * 0.12))
            f = ImageFont.truetype(FONT, int(rc * 1.25))
            letter = p.get("letter", "B"); tw = ld.textlength(letter, font=f)
            ld.text((cx - tw / 2, cy - f.size * 0.62), letter, font=f, fill=tuple(p.get("fg", [200, 70, 20])) + (255,))
            img = img.convert("RGBA"); img.alpha_composite(layer); img = img.convert("RGB")
        elif p["type"] == "tint":
            img = Image.blend(img, Image.new("RGB", img.size, tuple(p.get("color", [255, 190, 120]))), p.get("strength", 0.3))
    return img


def measure_i(path):
    import re
    r = subprocess.run([FFMPEG, "-i", str(path), "-af", "loudnorm=print_format=json", "-f", "null", "-"],
                       capture_output=True, text=True).stderr
    return json.loads(re.search(r"\{[^{}]*\"input_i\"[^{}]*\}", r).group(0))


def loudnorm(src, dst, I=-14, TP=-1.5):
    """Gain to I and a limiter for the peaks. AAC encoding overshoots the sample-peak limiter, so measure the real true peak
    afterwards and lower the ceiling until TP <= target; also nudge the gain until I is within 0.5 LU (max 6 passes)."""
    gain = I - float(measure_i(src)["input_i"])
    ceil = TP - 1.5
    for _ in range(6):
        af = (f"volume={gain:.2f}dB,aresample=192000,alimiter=limit={10 ** (ceil / 20):.4f}:attack=2:release=60:level=disabled,"
              f"aresample=48000")
        subprocess.run([FFMPEG, "-y", "-i", str(src), "-c:v", "copy", "-af", af, "-ar", "48000", "-c:a", "aac", "-b:a", "192k",
                        str(dst)], check=True, stderr=subprocess.DEVNULL)
        m = measure_i(dst)
        got, tp = float(m["input_i"]), float(m["input_tp"])
        ok_i, ok_tp = abs(got - I) <= 0.5, tp <= TP
        if ok_i and ok_tp:
            break
        if not ok_tp:
            ceil -= (tp - TP) + 0.2
        if not ok_i:
            gain += I - got
    print(f"loudness {got:.1f} LUFS, true peak {tp:.1f} dBTP (gain {gain:.1f} dB, ceiling {ceil:.1f} dB)")


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("plan"); ap.add_argument("frames"); ap.add_argument("out")
    ap.add_argument("--fps", type=int, default=30)
    ap.add_argument("--no-captions", action="store_true")
    ap.add_argument("--no-music", action="store_true")
    ap.add_argument("--allow-missing", action="store_true", help="hold the previous frame for missing ones (drafts only)")
    ap.add_argument("--from", dest="t0", type=float); ap.add_argument("--to", dest="t1", type=float)
    a = ap.parse_args()
    plan = json.loads(Path(a.plan).read_text(encoding="utf8"))
    fr = Path(a.frames)
    meta = json.loads((fr / "render.json").read_text())
    i0, i1 = meta["i0"], meta["i1"]
    if a.t0 is not None: i0 = round(a.t0 * a.fps)
    if a.t1 is not None: i1 = round(a.t1 * a.fps)
    t0, t1 = i0 / a.fps, i1 / a.fps
    voice_json = ROOT / plan["voice"]
    wav = voice_json.with_suffix(".wav")
    chunks = [] if a.no_captions else chunks_for(voice_json, t0, t1)
    post = fit_stickers(plan.get("post", []))
    caps = plan_captions(chunks, post, t1)
    out = Path(a.out); out.parent.mkdir(parents=True, exist_ok=True)
    raw = out.with_name(out.stem + "_raw.mp4")
    # sound: voice + generated music bed + effects (sound.py); --no-music keeps the voice alone
    if a.no_music:
        audio_in = ["-ss", f"{t0:.3f}", "-to", f"{t1:.3f}", "-i", str(wav)]
    else:
        from sound import mix_track, write_wav, SR
        _, words = words_from_voice(voice_json)
        mixed = mix_track(wav, t0, t1, plan.get("post", []), words, plan.get("music", "warm"))
        mix_wav = out.with_name(out.stem + "_mix.wav")
        write_wav(mix_wav, mixed, SR)
        audio_in = ["-i", str(mix_wav)]
    cmd = [FFMPEG, "-y", "-f", "rawvideo", "-pix_fmt", "rgb24", "-s", f"{W}x{H}", "-r", str(a.fps), "-i", "-",
           *audio_in,
           "-c:v", "libx264", "-crf", "16", "-preset", "medium", "-pix_fmt", "yuv420p", "-c:a", "aac", "-b:a", "192k",
           "-shortest", str(raw)]
    p = subprocess.Popen(cmd, stdin=subprocess.PIPE, stderr=subprocess.DEVNULL)
    last = None
    for i in range(i0, i1):
        f = fr / f"f{i:05d}.jpg"
        if f.exists():
            im = Image.open(f).convert("RGB")
            w, h = im.size
            cw = round(h * 9 / 16); x = (w - cw) // 2
            im = im.crop((x, 0, x + cw, h)).resize((W, H), Image.LANCZOS)
            last = im.copy()           # clean copy: captions are drawn on im in place
        elif a.allow_missing and last is not None:
            im = last.copy()           # missing frame: hold the previous one (reported below)
            print("missing", f.name)
        else:
            raise FileNotFoundError(f"{f} (frames are missing: re-render them, or pass --allow-missing to hold)")
        t = i / a.fps
        im = apply_post(im, post, t)
        tc = t + 0.5 / a.fps          # round to the nearest frame, so a word lights up on the frame closest to its sound
        for s, e, c, lay in caps:
            if s <= tc < e:
                draw_caption(im, c, tc, lay); break
        p.stdin.write(np.asarray(im, dtype=np.uint8).tobytes())
    p.stdin.close(); p.wait()
    loudnorm(raw, out)
    phone = out.with_name(out.stem + "_phone.mp4")
    subprocess.run([FFMPEG, "-y", "-i", str(out), "-c:v", "libx264", "-crf", "24", "-preset", "medium", "-c:a", "copy",
                    str(phone)], check=True, stderr=subprocess.DEVNULL)
    raw.unlink(missing_ok=True)
    if not a.no_music:
        mix_wav.unlink(missing_ok=True)
    print("->", out, "and", phone, f"({t0:.2f}-{t1:.2f} s, {i1 - i0} frames)")


if __name__ == "__main__":
    main()
