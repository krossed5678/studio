"""Add exact per-word timings to voice .json files (Whisper word timestamps on the final .wav, CPU).
Each cue gets "words": [{"w": "umbrella", "start": 3.41, "end": 3.88}, ...] in episode time, so stickers and captions
can land on the exact word. Script words are kept as written; times come from what Whisper heard, aligned by sequence.
Run: C:/Studio/tools/qwen-venv/Scripts/python automation/word_times.py channels/channel-01/assets/voice/xname-001.json [...]
"""
import difflib, json, os, re, sys
os.environ.setdefault("HF_HOME", "C:/Studio/tools/hf")
os.environ.setdefault("HF_HUB_DISABLE_SYMLINKS_WARNING", "1")
import librosa, soundfile as sf
from faster_whisper import WhisperModel

norm = lambda s: re.sub(r"[^\w']|_", "", s.lower())


def add_words(model, jf):
    d = json.load(open(jf, encoding="utf8")); lang = d.get("language", "en")
    a, sr = sf.read(jf.replace(".json", ".wav"), dtype="float32")
    if a.ndim > 1:
        a = a.mean(1)
    a16 = librosa.resample(a, orig_sr=sr, target_sr=16000)
    worst = 1.0
    for c in d["cues"]:
        s0, s1 = int(max(0, c["start"] - 0.05) * 16000), int((c["end"] + 0.05) * 16000)
        segs, _ = model.transcribe(a16[s0:s1], language=lang, word_timestamps=True, beam_size=5)
        heard = [w for s in segs for w in (s.words or [])]
        off = s0 / 16000
        script = c["text"].split()
        sm = difflib.SequenceMatcher(None, [norm(w) for w in script], [norm(h.word) for h in heard])
        times = [None] * len(script)
        for blk in sm.get_matching_blocks():
            for k in range(blk.size):
                h = heard[blk.b + k]
                times[blk.a + k] = (round(off + h.start, 3), round(off + h.end, 3))
        # fill words Whisper split or merged differently by spreading them between known neighbours
        n = len(script)
        known = [(i, t) for i, t in enumerate(times) if t]
        for i in range(n):
            if times[i] is None:
                prev = max(((j, t) for j, t in known if j < i), default=(-1, (c["start"], c["start"])))
                nxt = min(((j, t) for j, t in known if j > i), default=(n, (c["end"], c["end"])))
                span = (nxt[1][0] - prev[1][1]) / (nxt[0] - prev[0])
                st = prev[1][1] + span * (i - prev[0] - 1) + (0 if prev[0] >= 0 else 0)
                times[i] = (round(st, 3), round(st + span, 3))
        clamp = lambda x: round(min(max(x, c["start"]), c["end"]), 3)
        c["words"] = [{"w": w, "start": clamp(t[0]), "end": clamp(t[1])} for w, t in zip(script, times)]
        worst = min(worst, len(known) / max(1, n))
    json.dump(d, open(jf, "w", encoding="utf8"), indent=1)
    print(f"{os.path.basename(jf)}: word timings added (lowest per-line direct match {worst:.0%})", flush=True)


if __name__ == "__main__":
    m = {}
    for f in sys.argv[1:]:
        k = "small.en" if json.load(open(f, encoding="utf8")).get("language", "en") == "en" else "small"; m[k] = m.get(k) or WhisperModel(k, device="cpu", compute_type="int8"); add_words(m[k], f)
