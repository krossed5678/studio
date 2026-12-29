"""Sound bed for episodes: a quiet generated music loop plus sound effects on stickers and effects.

Research 2026-12-22 (references/roblox/RESEARCH_2026-12-22_look_captions_voice.md): every hit has music or ambience
5-11 dB under the narrator and effects on visible events; ours was silent between lines. Everything here is
synthesised in code (no samples, no licences).

    mix_track(voice_wav, t0, t1, post, words, mood) -> mono float32 at SR, voice + music (ducked) + effects
Moods: "warm" (default, major, gentle), "mystery" (minor, slower), "storm" (minor, low, rain noise).
"""
import wave
import numpy as np


def read_wav(path):
    """Mono float32 and sample rate from a PCM 16/32-bit wav."""
    with wave.open(str(path)) as w:
        n, ch, sw, sr = w.getnframes(), w.getnchannels(), w.getsampwidth(), w.getframerate()
        raw = w.readframes(n)
    x = np.frombuffer(raw, {2: np.int16, 4: np.int32}[sw]).astype(np.float32) / (2 ** (8 * sw - 1))
    return x.reshape(-1, ch).mean(1), sr


def write_wav(path, x, sr):
    y = (np.clip(x, -1, 1) * 32767).astype(np.int16)
    with wave.open(str(path), "wb") as w:
        w.setnchannels(1); w.setsampwidth(2); w.setframerate(sr); w.writeframes(y.tobytes())

SR = 24000          # same as the Q4 voice files, so the voice is never resampled
RNG = np.random.default_rng(7)


def _env(n, a, r):
    e = np.ones(n, np.float32)
    na, nr = min(int(a * SR), n), min(int(r * SR), n)
    if na: e[:na] = np.linspace(0, 1, na)
    if nr: e[-nr:] *= np.linspace(1, 0, nr)
    return e


def _tone(f, dur, kind="sine", a=0.01, r=0.2, decay=None):
    n = int(dur * SR)
    t = np.arange(n) / SR
    if kind == "sine":
        x = np.sin(2 * np.pi * f * t)
    elif kind == "tri":
        x = 2 / np.pi * np.arcsin(np.sin(2 * np.pi * f * t))
    else:  # soft saw (few harmonics)
        x = sum(np.sin(2 * np.pi * f * k * t) / k for k in range(1, 6)) * 0.6
    e = _env(n, a, r)
    if decay:
        e *= np.exp(-t / decay)
    return (x * e).astype(np.float32)


NOTE = {n: 440 * 2 ** ((i - 9) / 12) for i, n in enumerate(["C", "C#", "D", "D#", "E", "F", "F#", "G", "G#", "A", "A#", "B"])}


def _chord(root, minor=False, octave=0):
    names = list(NOTE)
    i = names.index(root)
    steps = [0, 3 if minor else 4, 7]
    return [NOTE[names[(i + s) % 12]] * 2 ** (octave + (i + s) // 12) for s in steps]


MOODS = {
    "warm": dict(bpm=92, prog=[("C", 0), ("G", 0), ("A", 1), ("F", 0)], pluck=True, noise=0.0),
    "mystery": dict(bpm=76, prog=[("A", 1), ("F", 0), ("C", 0), ("E", 1)], pluck=True, noise=0.0),
    "storm": dict(bpm=70, prog=[("D", 1), ("A#", 0), ("F", 0), ("C", 0)], pluck=False, noise=0.5),
}


def music(dur, mood="warm"):
    m = MOODS.get(mood, MOODS["warm"])
    beat = 60 / m["bpm"]
    bar = beat * 4
    n = int(dur * SR) + SR
    out = np.zeros(n, np.float32)
    k = 0
    t = 0.0
    while t < dur + bar:
        root, minor = m["prog"][k % len(m["prog"])]
        freqs = _chord(root, bool(minor), -1)
        i0 = int(t * SR)
        # pad: soft saw + sine, slow attack, one bar
        for f in freqs:
            pad = 0.10 * _tone(f, bar + 0.4, "saw", a=0.5, r=0.6) + 0.08 * _tone(f * 2, bar + 0.4, "sine", a=0.6, r=0.6)
            seg = out[i0:i0 + len(pad)]; seg += pad[:len(seg)]
        # bass
        b = 0.16 * _tone(freqs[0] / 2, bar, "sine", a=0.02, r=0.3)
        seg = out[i0:i0 + len(b)]; seg += b[:len(seg)]
        # pluck arpeggio, eighth notes
        if m["pluck"]:
            arp = [freqs[0] * 2, freqs[1] * 2, freqs[2] * 2, freqs[1] * 2]
            for j in range(8):
                p = 0.07 * _tone(arp[j % 4] * 2, 0.5, "tri", a=0.003, r=0.1, decay=0.12)
                s = int((t + j * beat / 2) * SR)
                seg = out[s:s + len(p)]; seg += p[:len(seg)]
        t += bar; k += 1
    if m["noise"]:
        noise = RNG.standard_normal(n).astype(np.float32)
        # rain-ish: high-passed noise (noise minus its low-pass) with slow swell
        lp = np.convolve(noise, np.ones(40) / 40, mode="same")
        out += m["noise"] * 0.05 * (noise - lp)
    out = out[:int(dur * SR)]
    fade = min(int(1.0 * SR), len(out) // 4)
    out[:fade] *= np.linspace(0, 1, fade); out[-fade:] *= np.linspace(1, 0, fade)
    return out


def _whoosh(dur=0.35, up=True):
    n = int(dur * SR)
    noise = RNG.standard_normal(n).astype(np.float32)
    k = np.linspace(4, 60, n).astype(int) if up else np.linspace(60, 4, n).astype(int)
    # crude moving-average with changing width = sweeping filter
    c = np.cumsum(np.concatenate([[0], noise]))
    idx = np.arange(n)
    lo = np.clip(idx - k, 0, n)
    sm = (c[idx + 1] - c[lo]) / np.maximum(idx + 1 - lo, 1)
    e = np.sin(np.linspace(0, np.pi, n)) ** 2
    return (sm * e * 0.9).astype(np.float32)


def _pop(f=880):
    t = np.arange(int(0.12 * SR)) / SR
    f_t = f * (1 + 1.5 * np.exp(-t / 0.01))
    x = np.sin(2 * np.pi * np.cumsum(f_t) / SR) * np.exp(-t / 0.03)
    return (0.5 * x).astype(np.float32)


def _boom():
    t = np.arange(int(0.6 * SR)) / SR
    f_t = 120 * np.exp(-t / 0.15) + 45
    x = np.sin(2 * np.pi * np.cumsum(f_t) / SR) * np.exp(-t / 0.18)
    return (0.8 * x).astype(np.float32) + 0.5 * _whoosh(0.6, up=False)[:len(t)]


def effects(post, t0, dur):
    out = np.zeros(int(dur * SR) + SR, np.float32)
    def put(x, t, g):
        s = int((t - t0) * SR)
        if s < 0 or s >= len(out): return
        seg = out[s:s + len(x)]; seg += g * x[:len(seg)]
    for p in post:
        ty = p["type"]
        if ty == "text":
            put(_pop(700 + 300 * RNG.random()), p["t"], 0.35)
        elif ty == "burst":
            put(_boom(), p["t"], 0.6); put(_pop(500), p["t"], 0.4)
        elif ty == "flash":
            put(_whoosh(0.3), p["t"] - 0.15, 0.25)
        elif ty == "black":
            put(_whoosh(0.4, up=False), p["t"] - 0.2, 0.2)
    return out[:int(dur * SR)]


def _rms_db(x):
    return 20 * np.log10(np.sqrt(np.mean(x ** 2)) + 1e-9)


def mix_track(voice_wav, t0, t1, post, words, mood="warm", music_under=9.0):
    """Voice cut to [t0, t1] plus music about `music_under` dB below the voice (ducked a further 4 dB while
    words are spoken) and effects. Returns mono float32 at SR."""
    v, sr = read_wav(voice_wav)
    if sr != SR:      # linear resample is fine for a check-quality voice up-rate (24k -> 48k is exact 2x)
        v = np.interp(np.arange(int(len(v) * SR / sr)) * sr / SR, np.arange(len(v)), v).astype(np.float32)
    v = v[int(t0 * SR):int(t1 * SR)]
    dur = len(v) / SR
    mu = music(dur, mood)
    speech = v[np.abs(v) > 1e-3]
    vdb = _rms_db(speech) if len(speech) else -20
    mu *= 10 ** ((vdb - music_under - _rms_db(mu)) / 20)
    # duck while speaking
    duck = np.ones(len(mu), np.float32)
    for w in words:
        a, b = int((w["s"] - t0) * SR), int((w["e"] - t0) * SR)
        if b > 0 and a < len(duck):
            duck[max(a, 0):min(b, len(duck))] = 10 ** (-4 / 20)
    k = int(0.08 * SR)
    duck = np.convolve(duck, np.ones(k) / k, mode="same").astype(np.float32)
    fx = effects(post, t0, dur)
    fx *= 10 ** ((vdb - 6 - _rms_db(fx[np.abs(fx) > 1e-4]) if np.any(np.abs(fx) > 1e-4) else 0) / 20)
    n = min(len(v), len(mu), len(fx))
    return (v[:n] + mu[:n] * duck[:n] + fx[:n]).astype(np.float32)
