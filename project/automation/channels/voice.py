"""Makes the voice of an added channel from the words in its profile ("a calm older woman, a little amused"). Three tries; the clearest one becomes the channel's voice and stays the same in every video.
   C:/Studio/tools/qwen-venv/Scripts/python automation/channels/voice.py xname         makes three (graphics card, about 3 minutes)
   ... voice.py xname --pick 2           the owner liked another one better (the Studio does this with the button "Use this one")
   ... voice.py xname --say "..."        another description than the one in the profile
Files: channels/xname/voice/1.wav to 3.wav, voice.wav (the chosen one), voice.json (its text, language and pace). voice_qwen.py reads voice.wav.
A voice is always invented. Never describe a real person's voice."""
import json, os, shutil, sys, time
from pathlib import Path
os.environ.setdefault("HF_HOME", "C:/Studio/tools/hf"); os.environ.setdefault("HF_HUB_DISABLE_SYMLINKS_WARNING", "1")
sys.path[:0] = [str(Path(__file__).resolve().parent), str(Path(__file__).resolve().parents[1])]; import shelf
TEXT = {"English": "Something strange happened on our street last night. Nobody talks about it. But I saw the whole thing, and I'm going to tell you!", "German": "Gestern Nacht ist in unserer Straße etwas Seltsames passiert. Keiner redet darüber. Aber ich habe alles gesehen!", "Spanish": "Anoche pasó algo extraño en nuestra calle. Nadie habla de eso. ¡Pero yo lo vi todo!", "French": "La nuit dernière, quelque chose d'étrange est arrivé dans notre rue. Personne n'en parle. Mais moi, j'ai tout vu !", "Italian": "Ieri notte è successa una cosa strana nella nostra strada. Nessuno ne parla. Ma io ho visto tutto!", "Portuguese": "Ontem à noite aconteceu uma coisa estranha na nossa rua. Ninguém fala disso. Mas eu vi tudo!"}
def use(b, k):
    d = shelf.CH / b / "voice"; j = json.loads((d / "tries.json").read_text(encoding="utf8")); shutil.copy2(d / f"{k}.wav", d / "voice.wav"); shelf.save(d / "voice.json", {"text": j["text"], "language": j["language"], "tempo": j.get("tempo", 1.0), "description": j["description"], "try": k, "made": time.strftime("%Y-%m-%d %H:%M")}); print(f"{b}: try {k} is the voice now")
def make(b):
    import soundfile as sf, torch
    from qwen_tts import Qwen3TTSModel
    p = shelf.channel(b).get("profile") or {}; say = sys.argv[sys.argv.index("--say") + 1] if "--say" in sys.argv else (p.get("voice") or {}).get("description"); lang = p.get("language", "English").split()[0].capitalize(); lang = lang if lang in ("English", "German", "Spanish", "French", "Italian", "Portuguese", "Russian", "Japanese", "Korean", "Chinese") else "English"; text = TEXT.get(lang, TEXT["English"]); lang = lang if lang in TEXT else "English"
    if not say: sys.exit("The profile doesn't describe a voice yet.")
    d = shelf.CH / b / "voice"; d.mkdir(parents=True, exist_ok=True); cuda = torch.cuda.is_available(); t = time.time(); m = Qwen3TTSModel.from_pretrained("Qwen/Qwen3-TTS-12Hz-1.7B-VoiceDesign", device_map="cuda:0" if cuda else "cpu", dtype=torch.bfloat16 if cuda else torch.float32); best = (-1, 1)
    from faster_whisper import WhisperModel
    import difflib, librosa, numpy as np, re
    w = WhisperModel("small.en" if lang == "English" else "small", device="cpu", compute_type="int8"); L = lambda s: re.findall(r"\w+", s.lower())
    for k in (1, 2, 3):
        torch.manual_seed(40 + k); a, sr = m.generate_voice_design(text=text, language=lang, instruct=say); a = np.asarray(a[0], dtype=np.float32); sf.write(d / f"{k}.wav", a / (np.abs(a).max() or 1) * .89, sr)
        h = " ".join(s.text for s in w.transcribe(librosa.resample(a, orig_sr=sr, target_sr=16000), beam_size=3, **({} if lang == "English" else {"language": {"German": "de", "Spanish": "es", "French": "fr", "Italian": "it", "Portuguese": "pt"}[lang]}))[0]); q = difflib.SequenceMatcher(None, L(text), L(h)).ratio(); best = max(best, (round(q, 3), -k)) if k > 1 else (round(q, 3), -k); print(f"try {k}: {len(a) / sr:.1f} s, understood {q:.0%}", flush=True)
    shelf.save(d / "tries.json", {"text": text, "language": lang, "description": say, "tempo": 1.0}); use(b, -best[1]); print(f"done in {time.time() - t:.0f} s")
if __name__ == "__main__":
    A = sys.argv[1:]; use(A[0], int(A[2])) if "--pick" in A else make(A[0])
