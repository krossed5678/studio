"""Puts pictures, captions, voice, music and effects together.
   python automation/town3d/finish.py xname-001 FRAMES OUT.mp4 [--fps 30] [--step 1]      (img-venv)
Needs CACHE/<ep>_cues.json, written by: play.py -- e61 cues"""
import sys, os, json, subprocess, argparse
from pathlib import Path
import numpy as np
from PIL import Image, ImageDraw, ImageFont, ImageFilter
H = Path(__file__).resolve().parent; sys.path[:0] = [str(H), str(H.parent / "roblox"), str(H.parent), str(H.parent / "channels")]
import assemble as A, sounds, home, shelf
from plan import words_from_voice
CACHE = Path("C:/Studio/tools/town3d"); ROOT = H.parent.parent; W, HH = 1080, 1920
def wrap(d, text, f, w):
    out, cur = [], ""
    for x in text.split():
        if d.textlength((cur + " " + x).strip(), font=f) > w: out.append(cur); cur = x
        else: cur = (cur + " " + x).strip()
    return out + [cur]
def bubble(text, who="Town Tales"):
    """The question as a comment under a video: the call to action you can see."""
    f, g = ImageFont.truetype(A.CAP_FONT, 62), ImageFont.truetype("C:/Windows/Fonts/arialbd.ttf", 34); d = ImageDraw.Draw(Image.new("RGB", (9, 9))); L = wrap(d, text, f, 700); h = 118 + 74 * len(L); im = Image.new("RGBA", (960, h + 90), (0, 0, 0, 0))
    sh = Image.new("RGBA", im.size, (0, 0, 0, 0)); ImageDraw.Draw(sh).rounded_rectangle([24, 26, 936, h + 34], 54, fill=(0, 0, 0, 120)); im.alpha_composite(sh.filter(ImageFilter.GaussianBlur(12))); d = ImageDraw.Draw(im)
    d.rounded_rectangle([20, 12, 940, h + 20], 54, fill=(255, 255, 255, 255)); d.polygon([(150, h + 10), (250, h + 10), (140, h + 74)], fill=(255, 255, 255, 255)); d.ellipse([54, 44, 154, 144], fill=(242, 116, 26, 255)); d.text((104, 94), who[:1].upper(), font=ImageFont.truetype(A.CAP_FONT, 66), fill=(255, 255, 255), anchor="mm")
    d.text((182, 44), who, font=g, fill=(120, 124, 136))
    for i, x in enumerate(L): d.text((182, 86 + 74 * i), x, font=f, fill=(28, 28, 36))
    return im
def verify_exports(master, phone, frames):
    # Validate both MP4 trailers and streams before either canonical file is exposed.
    probe = """
import av, sys
count = int(sys.argv[1])
for path in sys.argv[2:]:
    with av.open(path) as m:
        v = m.streams.video[0]
        if (v.codec_context.width,v.codec_context.height)!=(1080,1920) or v.frames!=count or v.average_rate!=30:
            raise ValueError("Wrong dimensions, frame count or rate: "+path)
        if not m.streams.audio or not m.streams.audio[0].duration:
            raise ValueError("No audio: "+path)
        if abs(m.duration/1e6-count/30)>.5:
            raise ValueError("Unexpected duration: "+path)
"""
    python = CACHE.parent / "qwen-venv/Scripts/python.exe"
    subprocess.run([str(python), "-B", "-c", probe, str(frames), str(master), str(phone)], check=True, timeout=30)

def main():
    p = argparse.ArgumentParser(); p.add_argument("ep"); p.add_argument("frames"); p.add_argument("out"); p.add_argument("--fps", type=int, default=30); p.add_argument("--from", dest="t0", type=float, default=0); p.add_argument("--to", dest="t1", type=float); p.add_argument("--hold", action="store_true")
    p.add_argument("--no-caption-cache", action="store_true", help="Draw each caption from scratch for comparison")
    p.add_argument("--atomic-pair", action="store_true", help="Stage and validate both complete exports before making them visible")
    a = p.parse_args()
    if a.atomic_pair and (a.hold or a.t0 or a.t1 is not None or a.fps!=30):
        p.error("Atomic output requires a complete 30 fps episode")
    draw_caption = A.draw_caption if a.no_caption_cache else A.StaticCaptionCache()
    cu = json.loads((CACHE / f"{a.ep}_cues.json").read_text()); new = home.brand(a.ep) not in ("c1", "c2"); vj = home.folder(a.ep) / f"assets/voice/{a.ep}.json"; _, words = words_from_voice(vj); end = cu["end"]; t1 = min(a.t1 or end, end); fr = Path(a.frames); out = Path(a.out); out.parent.mkdir(parents=True, exist_ok=True)
    target = out
    if a.atomic_pair:
        out = target.parent / ".working" / target.name
        out.parent.mkdir(exist_ok=True)
    N = int(end * a.fps); have = {i for i in range(N) if (fr / f"f{i:05d}.jpg").exists()}; miss = N - len(have); print(f"{len(have)} of {N} pictures")
    if miss: print("MISSING:", miss, [i for i in range(N) if i not in have][:12])
    if miss and not a.hold: sys.exit("Not finished: pictures are missing, so no video is made (--hold makes one anyway, for a look only).")
    if not a.hold:
        import flash
        if not flash.repair(fr): sys.exit("Black patches found: those pictures are drawn again first.")
    snd = sounds.mix(str(vj.with_suffix(".wav")), cu, words, end)[int(a.t0 * sounds.SR):int(t1 * sounds.SR)]; wav = out.with_name(out.stem + "_mix.wav"); sounds.write_wav(wav, snd / max(1, np.abs(snd).max() / .98), sounds.SR)
    post = [dict(type="flash", t=t, dur=.28, strength=.95) for t in cu["effects"].get("shutter", [])]; caps = A.plan_captions(A.chunks_for(vj, 0, end), [], end); caps = [x for x in caps if x[0] < cu["shots"][-1][0] - .1]; post_txt = [x for f in sorted((ROOT / "channels/channel-01/posting").glob("new_stories_*.json")) for x in json.loads(f.read_text(encoding="utf8"))]; q = next((x["cta_video"] for x in post_txt if x["id"] == a.ep), None) if not new else shelf.story(a.ep).get("question"); bub = bubble(q.split(".")[0].split("? ")[0].rstrip("?") + ("?" if "?" in q else ""), *([shelf.channel(home.brand(a.ep))["name"]] if new else [])) if q else None
    if new and (shelf.channel(home.brand(a.ep)).get("profile") or {}).get("captions") == "none": caps = []
    tb = cu["ask"]
    raw = out.with_name(out.stem + "_raw.mp4"); P = subprocess.Popen([A.FFMPEG, "-y", "-f", "rawvideo", "-pix_fmt", "rgb24", "-s", f"{W}x{HH}", "-r", str(a.fps), "-i", "-", "-i", str(wav), "-c:v", "libx264", "-crf", "17", "-preset", "medium", "-pix_fmt", "yuv420p", "-r", "30", "-c:a", "aac", "-b:a", "192k", "-shortest", str(raw)], stdin=subprocess.PIPE, stderr=subprocess.DEVNULL); last = None
    for i in range(int(a.t0 * a.fps), int(t1 * a.fps)):
        f = fr / f"f{i:05d}.jpg"
        if not a.hold or f.exists():
            with Image.open(f) as source:
                image = source if source.mode=="RGB" else source.convert("RGB")
                last = image.resize((W, HH), Image.LANCZOS)
        im = A.apply_post(last.copy(), post, i / a.fps); t = i / a.fps + .5 / a.fps
        for s, e, c, lay in caps:
            if s <= t < e: draw_caption(im, c, t, lay); break
        if bub and t >= tb:
            u = min(1, (t - tb) / .26); k = 1 + 1.9 * (u - 1) ** 3 * 1.5 + 1.9 * (u - 1) ** 2; b = bub if u >= 1 else bub.resize((max(1, int(bub.width * max(.05, k))), max(1, int(bub.height * max(.05, k)))), Image.LANCZOS); im.paste(b, ((W - b.width) // 2, int(300 - b.height / 2)), b)
        P.stdin.write(im.tobytes() if im.mode == "RGB" else np.asarray(im, np.uint8).tobytes())
    P.stdin.close()
    if P.wait() != 0: raise RuntimeError("Video encoder failed")
    A.loudnorm(raw, out); raw.unlink(); wav.unlink(); subprocess.run([A.FFMPEG, "-y", "-i", str(out), "-c:v", "libx264", "-crf", "24", "-preset", "medium", "-c:a", "copy", str(out.with_name(out.stem + "_phone.mp4"))], check=True, stderr=subprocess.DEVNULL)
    if a.atomic_pair:
        phone = out.with_name(out.stem + "_phone.mp4")
        verify_exports(out,phone,N)
        os.replace(phone,target.with_name(phone.name))
        os.replace(out,target)
    print("->",target)
if __name__ == "__main__": main()
