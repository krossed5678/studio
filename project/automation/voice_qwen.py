"""Narrator voice "Q4" (user pick 2026-12-22): Qwen3-TTS (Apache 2.0), a boy's voice designed from a description,
then CLONED from one fixed reference clip so every line in every video is the same voice.
Same outputs as voice.py: channels/channel-0N/assets/voice/<id>.wav/.json/.srt, CTA appended, --match keeps old timings.
Run:  C:/Studio/tools/qwen-venv/Scripts/python automation/voice_qwen.py SCRIPT.txt [more...] [--match] [--cpu]
"""
import argparse, ast, json, os, subprocess, sys, tempfile, time
from pathlib import Path

os.environ.setdefault("HF_HOME", "C:/Studio/tools/hf")
os.environ.setdefault("HF_HUB_DISABLE_SYMLINKS_WARNING", "1")
import difflib, re
sys.path.insert(0, str(Path(__file__).resolve().parent))
import home
from spoken_words import words
import numpy as np, soundfile as sf, torch, imageio_ffmpeg
from qwen_tts import Qwen3TTSModel

HERE = Path(__file__).resolve().parent
REF_WAV = HERE.parent / "channels" / "voice-samples" / "NARRATOR_Q4.wav"
REF_TEXT = "The sentence your reference recording says."
# Pace per channel as a tempo factor on Q4's natural delivery (rubberband: pitch and voice unchanged).
TEMPO = {"01": 1.4, "02": 1.1, "03": 1.4, "04": 1.3, "05": 1.05}  # user: "retime them all ... perfect" -> natural pace, light speed-up only
MIN_SCORE, TRIES = 0.92, 5
GAP_S, PARA_GAP_S = 0.12, 0.35


def voice_py_const(name):
    """CTAS live in voice.py (single source); read them without importing kokoro."""
    if not (HERE / "voice.py").exists(): return {}                          # only the first two channels have fixed last sentences
    tree = ast.parse((HERE / "voice.py").read_text(encoding="utf8"))
    for n in tree.body:
        if isinstance(n, ast.Assign) and getattr(n.targets[0], "id", None) == name:
            return ast.literal_eval(n.value)


def ff(src, dst, af):
    subprocess.run([imageio_ffmpeg.get_ffmpeg_exe(), "-y", "-loglevel", "error", "-i", src, "-af", af, dst], check=True)


def trim(a, sr, thr=0.012):
    idx = np.where(np.abs(a) > thr)[0]
    if not len(idx):
        return a
    pad = int(0.03 * sr)
    return a[max(0, idx[0] - pad): idx[-1] + pad]


def retime(a, sr, tempo=None, want=None):
    if want is not None:
        tempo = (len(a) / sr) / want
    if not tempo or abs(tempo - 1) < 0.01:
        y = a
    else:
        d = tempfile.mkdtemp(); i, o = os.path.join(d, "i.wav"), os.path.join(d, "o.wav")
        sf.write(i, a, sr)
        ff(i, o, f"rubberband=tempo={tempo:.5f}")
        y, _ = sf.read(o, dtype="float32")
    if want is not None:
        n = int(round(want * sr)); y = np.pad(y, (0, max(0, n - len(y))))[:n]
    return y.astype(np.float32)


_ASR = None


def heard(a, sr, lang="en"):
    """Listen back: transcribe the finished line with Whisper (CPU)."""
    global _ASR
    import librosa
    from faster_whisper import WhisperModel
    _ASR = _ASR or {}; k = "small.en" if lang == "en" else "small"; _ASR[k] = _ASR.get(k) or WhisperModel(k, device="cpu", compute_type="int8")
    segs, _ = _ASR[k].transcribe(librosa.resample(a, orig_sr=sr, target_sr=16000), language=lang, beam_size=5)
    return " ".join(s.text for s in segs)




def score(text, heard_text):
    return difflib.SequenceMatcher(None, words(text), words(heard_text)).ratio()


def srt_time(t):
    ms = int(round(t * 1000)); h, ms = divmod(ms, 3600000); m, ms = divmod(ms, 60000); s, ms = divmod(ms, 1000)
    return f"{h:02}:{m:02}:{s:02},{ms:03}"


LANG = {"english": "en", "german": "de", "spanish": "es", "french": "fr", "italian": "it", "portuguese": "pt", "russian": "ru", "japanese": "ja", "korean": "ko", "chinese": "zh"}      # what the voice model speaks


def own_voice(src):
    """The voice of an added channel (channels/xname/voice/voice.wav, made by automation/channels/voice.py from the description in its profile), or None for Q4."""
    d = home.folder(Path(src).stem) / "voice"
    if home.brand(Path(src).stem) in ("c1", "c2") or Path(src).stem[:1] == "C": return None
    if not (d / "voice.wav").exists(): subprocess.run([sys.executable, str(HERE / "channels/voice.py"), home.brand(Path(src).stem)], check=True)
    return d / "voice.wav", json.loads((d / "voice.json").read_text(encoding="utf8"))


def voice_script(model, prompt, src, match, no_cta, batch, own=None):
    src = Path(src).resolve()
    ch = src.name[1:3] if not own else "own"
    speak = (own or {}).get("language", "English"); lang = LANG.get(speak.lower(), "en")
    lines = [l.strip() for l in src.read_text(encoding="utf8").splitlines() if l.strip()]
    ctas = voice_py_const("CTAS")
    if not no_cta and ch in ctas:
        lines.append(ctas[ch])
    out = src.parent.parent / "assets" / "voice"
    out.mkdir(parents=True, exist_ok=True)
    target = None
    if match:
        old = json.loads((out / f"{src.stem}.json").read_text(encoding="utf8"))["cues"]
        if [c["text"] for c in old] != lines:
            sys.exit(f"{src.name}: --match but the lines differ from the existing timings")
        target = old
    t0 = time.time()
    tempo = TEMPO.get(ch, 1.0) if not own else float(own.get("tempo", 1.0))
    audios, qa, sr = [], [], None
    for k in range(0, len(lines), batch):
        part = lines[k:k + batch]
        if torch.cuda.is_available(): torch.cuda.empty_cache()      # or old blocks pile up, spill into normal memory and make it several times slower (measured Dec 28)
        wavs, sr = model.generate_voice_clone(text=part, language=[speak] * len(part), voice_clone_prompt=prompt)
        audios += [retime(trim(np.asarray(w, dtype=np.float32), sr), sr, tempo=tempo) for w in wavs]
        print(f"SAID {Path(src).stem} {k + len(part)}/{len(lines)} {part[-1]}", flush=True)      # the live window of the Studio shows this
    for i, line in enumerate(lines):
        best, best_s, best_h, tries = audios[i], score(line, h := heard(audios[i], sr, lang)), h, 1
        while best_s < MIN_SCORE and tries < TRIES:   # redo this line with a new seed until it is heard exactly
            torch.manual_seed(1000 * tries + i)
            w, _ = model.generate_voice_clone(text=line, language=speak, voice_clone_prompt=prompt)
            cand = retime(trim(np.asarray(w[0], dtype=np.float32), sr), sr, tempo=tempo)
            s = score(line, h := heard(cand, sr, lang)); tries += 1
            if s > best_s:
                best, best_s, best_h = cand, s, h
        audios[i] = best
        qa.append({"n": i + 1, "text": line, "heard": best_h.strip(), "score": round(best_s, 3), "tries": tries})
    chunks, cues, t = [], [], 0.0
    for i, (line, a) in enumerate(zip(lines, audios), 1):
        gap = GAP_S + (PARA_GAP_S if len(line.split()) <= 1 or line.endswith("...") else 0)
        dur = len(a) / sr
        cues.append({"n": i, "start": round(t, 3), "end": round(t + dur, 3), "text": line})
        chunks += [a, np.zeros(int(round(gap * sr)), dtype=np.float32)]
        t += dur + gap
    wav = np.concatenate(chunks)
    wav = wav / (float(np.max(np.abs(wav))) or 1.0) * 0.89
    stem = out / src.stem
    sf.write(stem.with_suffix(".wav"), wav, sr)
    stem.with_suffix(".json").write_text(json.dumps({"script": src.name, "voice": "qwen3-Q4-clone" if not own else "own voice of the channel", "tempo": tempo if own else TEMPO.get(ch), **({"language": lang} if own else {}),
                                                     "duration_s": round(t, 3), "cues": cues}, indent=1), encoding="utf8")
    stem.with_suffix(".qa.json").write_text(json.dumps(qa, indent=1), encoding="utf8")
    stem.with_suffix(".srt").write_text("\n".join(f"{c['n']}\n{srt_time(c['start'])} --> {srt_time(c['end'])}\n{c['text']}\n" for c in cues), encoding="utf8")
    nw = sum(len(c["text"].split()) for c in cues)
    weak = [q for q in qa if q["score"] < MIN_SCORE]
    print(f"{stem.name}.wav  {t:.1f}s  {nw / t * 60:.0f} wpm  tempo {tempo}  lines {len(qa)}  redone {sum(q['tries'] > 1 for q in qa)}  "
          f"still-imperfect {len(weak)}  ({time.time() - t0:.0f}s)", flush=True)
    for q in weak:
        print(f"   ! line {q['n']}: {q['score']}  said: {q['text']!r}  heard: {q['heard']!r}", flush=True)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("scripts", nargs="+")
    ap.add_argument("--match", action="store_true")
    ap.add_argument("--no-cta", action="store_true")
    ap.add_argument("--cpu", action="store_true")
    ap.add_argument("--batch", type=int, default=6)
    a = ap.parse_args()
    own = {s: own_voice(s) for s in a.scripts}                             # a new voice is made first, by a program of its own: both don't fit on the graphics card
    model = Qwen3TTSModel.from_pretrained("Qwen/Qwen3-TTS-12Hz-1.7B-Base", device_map="cpu" if a.cpu else "cuda:0",
                                          dtype=torch.float32 if a.cpu else torch.bfloat16)
    prompts = {}
    for s in a.scripts:
        f, v = own[s] or (REF_WAV, {"text": REF_TEXT})
        if f not in prompts: ref, rsr = sf.read(f, dtype="float32"); prompts[f] = model.create_voice_clone_prompt(ref_audio=(ref, rsr), ref_text=v["text"])
        voice_script(model, prompts[f], s, a.match, a.no_cta or bool(own[s]), a.batch, v if own[s] else None)


if __name__ == "__main__":
    main()
