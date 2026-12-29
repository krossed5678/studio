"""Every sound in a Town 3D video, made by code: music that follows the story, effects on what you see, air of the place.
No samples, no licences. mix(voice, cues, words) -> mono float32, 24 kHz."""
import numpy as np, sys, os
sys.path.insert(0, os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "roblox"))
from sound import read_wav, write_wav, SR
R = np.random.default_rng(7); T = lambda d: np.arange(int(d * SR)) / SR
def env(n, a, r): e = np.ones(n, np.float32); a, r = int(a * SR), int(r * SR); e[:a] = np.linspace(0, 1, a) if a else 1; e[-r:] *= np.linspace(1, 0, r) if r else 1; return e
def band(x, lo, hi):
    f = np.fft.rfft(x); q = np.fft.rfftfreq(len(x), 1 / SR); f *= 1 / (1 + (lo / np.maximum(q, 1)) ** 6) / (1 + (q / hi) ** 6); return np.fft.irfft(f, len(x)).astype(np.float32)
noise = lambda d: R.standard_normal(int(d * SR)).astype(np.float32)
# ---- effects
def boing(): t = T(.62); f = 210 + 260 * np.exp(-t * 5) + 46 * np.sin(2 * np.pi * 13 * t) * np.exp(-t * 3); p = 2 * np.pi * np.cumsum(f) / SR; return (np.sin(p) + .35 * np.sin(2 * p)) * np.exp(-t * 5.5) * .8
def pop(): t = T(.16); f = 260 + 900 * (t / .16) ** .6; return np.sin(2 * np.pi * np.cumsum(f) / SR) * np.exp(-t * 26) * np.minimum(1, t * 400)
def whoosh(d=.34): x = noise(d); t = np.linspace(0, 1, len(x)); return (band(x, 300, 1200) * np.sin(np.pi * t) ** 2 + band(x, 900, 4200) * np.sin(np.pi * t ** 1.6) ** 3) * 1.4
def hit(): t = T(.5); return np.sin(2 * np.pi * np.cumsum(70 + 130 * np.exp(-t * 30)) / SR) * np.exp(-t * 11) + band(noise(.5), 400, 3000) * np.exp(-t * 32) * 1.2
def clang(): t = T(.7); return hit_pad(sum(np.sin(2 * np.pi * f * t + i) * np.exp(-t * (7 + i * 2)) * .3 for i, f in enumerate((412, 687, 1130, 1711, 2380))), hit())
def hit_pad(a, b): n = max(len(a), len(b)); return np.pad(a, (0, n - len(a))) + np.pad(b, (0, n - len(b)))
def crash():
    d = 1.1; out = band(noise(d), 1500, 9000) * np.exp(-T(d) * 14) * 1.2
    for i in range(26): s = int((R.random() ** 2) * .55 * SR); t = T(.3); x = np.sin(2 * np.pi * R.uniform(2300, 7800) * t) * np.exp(-t * R.uniform(18, 50)) * R.uniform(.15, .5); out[s:s + len(x)] += x[:len(out) - s]
    return out
def rustle(): d = .9; x = band(noise(d), 1200, 7000); t = T(d); return x * (np.exp(-t * 4) * (.6 + .4 * np.abs(np.sin(t * 60)))) * 1.6
def shutter(): d = .4; o = np.zeros(int(d * SR), np.float32); c = band(noise(.03), 900, 7000) * np.exp(-T(.03) * 120) * 3; o[:len(c)] += c; s = int(.11 * SR); o[s:s + len(c)] += c * .8; return o
def ding(): t = T(.9); return (np.sin(2 * np.pi * 1318 * t) + .4 * np.sin(2 * np.pi * 2637 * t)) * np.exp(-t * 5) * .5
def scribble(d=.8): x = band(noise(d), 1800, 5200); t = T(d); return x * (np.abs(np.sin(t * 2 * np.pi * 5.5)) ** .7) * env(len(t), .03, .08) * .9
def thud(): t = T(.22); return np.sin(2 * np.pi * np.cumsum(60 + 90 * np.exp(-t * 40)) / SR) * np.exp(-t * 20)
def snore():
    d = 1.9; t = T(d); up = (t < .95); f = np.where(up, 62 + 26 * t, 96 - 22 * (t - .95)); sw = (np.cumsum(f) / SR) % 1; x = band((sw * 2 - 1) * 1.2 + noise(d) * .5, 70, 900); e = np.where(up, np.sin(np.pi * np.clip(t / .9, 0, 1)) ** 1.3, .55 * np.sin(np.pi * np.clip((t - 1.0) / .85, 0, 1)) ** 1.5); w = band(noise(d), 1400, 3600) * .25 * np.where(up, 0, 1); return (x + w) * e
def growl(): d = 1.3; t = T(d); sw = (np.cumsum(48 + 20 * np.sin(t * 5)) / SR) % 1; return band((sw * 2 - 1) * 1.6 + noise(d) * .6, 45, 700) * env(len(t), .15, .5) * (1 + .5 * np.sin(2 * np.pi * 23 * t))
def rip(): d = .5; t = T(d); x = band(noise(d), 900, 6500); return x * (np.abs(np.sin(t * 2 * np.pi * (38 + 60 * t))) ** 2) * env(len(t), .01, .12) * 1.5
def munch(): d = .3; t = T(d); return band(noise(d), 300, 2600) * np.abs(np.sin(t * 34)) * np.exp(-t * 6) * 1.6
def shoutfx(): d = .9; t = T(d); sw = (np.cumsum(330 + 90 * np.exp(-t * 6) + 8 * np.sin(t * 40)) / SR) % 1; x = band((sw * 2 - 1), 500, 3800) * .7 + band(noise(d), 700, 3000) * .35; return x * env(len(t), .03, .5) * np.exp(-t * 1.8)
def knock(): t = T(.16); return np.sin(2 * np.pi * 190 * t) * np.exp(-t * 38) + band(noise(.16), 300, 1500) * np.exp(-t * 60)
def tick(): t = T(.05); return (np.sin(2 * np.pi * 2100 * t) + .5 * np.sin(2 * np.pi * 3300 * t)) * np.exp(-t * 130)
def click(): return hit()[: int(.12 * SR)] * .8 + np.pad(band(noise(.02), 1500, 6000) * 2, (0, int(.12 * SR) - int(.02 * SR)))
def recorder(): d = .7; t = T(d); f = 1050 + 26 * np.sin(2 * np.pi * 7 * t) + 90 * (t > .35); return (np.sin(2 * np.pi * np.cumsum(f) / SR) + .3 * np.sin(2 * np.pi * np.cumsum(f * 1.03) / SR)) * env(len(t), .03, .1)
def honk(): d = .55; t = T(d); return band((((220 * t) % 1) * 2 - 1) + (((277 * t) % 1) * 2 - 1), 200, 2400) * env(len(t), .02, .12)
def bell(): t = T(2.2); return sum(np.sin(2 * np.pi * 587 * m * t + m) * np.exp(-t * d) * g for m, d, g in ((.5, 1.3, .35), (1, 1.9, 1), (1.19, 2.6, .5), (1.5, 3.2, .4), (2, 3.8, .45), (2.74, 5.5, .25), (3.76, 8, .15)))
def phone(): t = T(.95); return (np.sin(2 * np.pi * 1180 * t) + .8 * np.sin(2 * np.pi * 1490 * t) + .3 * np.sin(2 * np.pi * 2950 * t)) * (.35 + .65 * (np.sin(2 * np.pi * 24 * t) > 0)) * env(len(t), .01, .22)
def creak(): d = .8; t = T(d); f = 260 + 130 * t + 40 * np.sin(t * 31); return band(((np.cumsum(f) / SR) % 1 * 2 - 1) * (np.abs(np.sin(t * 2 * np.pi * (9 + 7 * t))) ** 3), 300, 2600) * env(len(t), .08, .2)
def splash(): d = .9; t = T(d); return band(noise(d), 350, 5200) * np.exp(-t * 6) * (1 + .5 * np.sin(t * 70)) + np.sin(2 * np.pi * np.cumsum(120 + 240 * np.exp(-t * 18)) / SR) * np.exp(-t * 12)
KIT = dict(bell=(bell, .6), phone=(phone, .5), creak=(creak, .4), splash=(splash, .8), click=(click, .8), recorder=(recorder, .3), honk=(honk, .5), tick=(tick, .3), shoutfx=(shoutfx, .5), knock=(knock, .8), rip=(rip, .8), munch=(munch, .7), snore=(snore, .55), growl=(growl, .8),boing=(boing, .8), pop=(pop, .7), whoosh=(whoosh, .45), hit=(hit, .8), clang=(clang, .75), crash=(crash, .75), rustle=(rustle, .9), shutter=(shutter, .9), ding=(ding, .45), scribble=(scribble, .5), thud=(thud, .8))
# ---- air of the place
def birds(d):
    o = band(noise(d), 200, 900) * .05
    for s in np.cumsum(R.uniform(.5, 1.5, int(d * 1.2) + 1)):
        for k in range(R.integers(2, 5)):
            t = T(.09); f = R.uniform(2600, 3900); x = np.sin(2 * np.pi * np.cumsum(f + 700 * np.sin(t * 60)) / SR) * np.sin(np.pi * t / .09) ** 2 * R.uniform(.12, .3); i = int((s + k * .13) * SR)
            if i + len(x) < len(o): o[i:i + len(x)] += x
    return o
def crickets(d): t = T(d); return np.sin(2 * np.pi * 4300 * t) * (np.sin(2 * np.pi * 21 * t) > 0) * (np.sin(2 * np.pi * 1.7 * t) > -.2) * .10 + band(noise(d), 150, 700) * .05
def room(d): return band(noise(d), 90, 500) * .06
def hum(d): t = T(d); return (np.sin(2 * np.pi * 120 * t) * .10 + band(noise(d), 3000, 8000) * .10)
def wheels(d): o = band(noise(d), 200, 900) * .10; c = band(noise(.012), 2500, 7000) * 1.4; s = np.arange(0, d - .05, .085); [o.__setitem__(slice(int(i * SR), int(i * SR) + len(c)), o[int(i * SR):int(i * SR) + len(c)] + c * .35) for i in s]; return o
def wind(d): t = T(d); x = band(noise(d), 220, 900) * (.55 + .45 * np.sin(t * .9 + 1) * np.sin(t * .37)); return x * .22 + band(noise(d), 900, 1500) * np.maximum(0, np.sin(t * .7)) ** 3 * .10
def spray(d): return band(noise(d), 1500, 8000) * .22
def sea(d): t = T(d); return band(noise(d), 200, 2600) * (.35 + .65 * np.maximum(0, np.sin(t * 1.15)) ** 1.5) * .2
def claps(d):
    o = band(noise(d), 600, 3000) * .05; c = band(noise(.03), 800, 4500) * np.exp(-T(.03) * 130)
    for s in R.uniform(0, max(.1, d - .05), int(d * 38)): i = int(s * SR); o[i:i + len(c)] += c[:len(o) - i] * R.uniform(.3, 1)
    return o
AIR = dict(claps=claps, sea=sea, spray=spray, wind=wind,birds=birds, crickets=crickets, room=room, hum=hum, wheels=wheels)
# ---- music
hz = lambda n: 440 * 2 ** ((n - 69) / 12)
def marimba(n, d=.5): t = T(d); f = hz(n); return (np.sin(2 * np.pi * f * t) * np.exp(-t * 9) + .25 * np.sin(2 * np.pi * 4 * f * t) * np.exp(-t * 28)) * np.minimum(1, t * 500)
def piano(n, d=2.2): t = T(d); f = hz(n); return sum(np.sin(2 * np.pi * f * k * t * (1 + .0004 * k * k)) * np.exp(-t * (1.6 + .9 * k)) * a for k, a in ((1, 1), (2, .5), (3, .25), (4, .12), (5, .06))) * np.minimum(1, t * 250) * env(len(t), 0, .15) * .55
def pad(n, d): t = T(d); f = hz(n); return sum(np.sin(2 * np.pi * f * k * t + p) * a for k, a, p in ((1, .5, 0), (1.004, .4, 1), (2, .16, 2), (3, .05, 0))) * env(len(t), min(.6, d / 3), min(.8, d / 3))
def bass(n, d=.4): t = T(d); return (np.sin(2 * np.pi * hz(n) * t) + .2 * np.sin(4 * np.pi * hz(n) * t)) * np.exp(-t * 5) * np.minimum(1, t * 200)
def shaker(): x = band(noise(.06), 5000, 11000); return x * np.exp(-T(.06) * 60) * .9
C = {"C": (48, 0, 4, 7), "F": (53, 0, 4, 7), "G": (55, 0, 4, 7), "Am": (57, 0, 3, 7), "Dm": (50, 0, 3, 7), "Em": (52, 0, 3, 7)}
SONG = dict(playful=(112, ["C", "F", "C", "G", "Am", "F", "Dm", "G"]), tender=(76, ["Am", "F", "C", "G"]), warm=(84, ["F", "G", "C", "Am", "F", "G", "C", "C"]), wonder=(92, ["F", "Am", "G", "C"]), sneaky=(104, ["Am", "Am", "Dm", "Em"]), cold=(66, ["Am", "Em", "F", "Em"]))
MEL = [0, 7, 4, 7, 12, 7, 4, 2]
def tune(kind, d):
    bpm, prog = SONG[kind]; b = 60 / bpm; o = np.zeros(int((d + 4) * SR), np.float32); put = lambda x, t, g: o.__setitem__(slice(int(t * SR), int(t * SR) + len(x)), o[int(t * SR):int(t * SR) + len(x)] + (g * x)[:max(0, len(o) - int(t * SR))]) if int(t * SR) + len(x) < len(o) else None
    t = 0; k = 0
    while t < d:
        r, a, m, q = C[prog[k % len(prog)]]; ch = [r + a, r + m, r + q]
        if kind in ("playful", "sneaky"):
            for i in range(4): put(bass(r - 12 + (7 if i % 2 else 0)), t + i * b, .5); put(shaker(), t + (i + .5) * b, .16)
            for i in range(8):
                n = MEL[(i + k * 3) % 8]; n = r + 12 + (n if n not in (4,) else m); (put(marimba(n), t + i * b / 2, .42) if (i + k) % 8 not in (3, 6) else None)
            for i in (1, 3): [put(marimba(c + 12, .3), t + i * b, .16) for c in ch]
        else:
            for c in ch: put(pad(c, 4 * b + .7), t, .13 if kind != "cold" else .17)
            put(bass(r - 12, 1.6), t, .36)
            for i, n in enumerate([0, q, 12, 12 + m, 12 + q, 12 + m, 12, q] if kind != "cold" else [0, None, 12 + m, None, None, 12, None, None]): put(piano(r + 12 + n), t + i * b / 2, .30 if i else .4) if n is not None else None
            if kind in ("warm", "wonder") and k % 2: put(piano(r + 24 + m), t + 2 * b, .26); put(piano(r + 24 + q), t + 3 * b, .22)
        t += 4 * b; k += 1
    return o[:int(d * SR)]
db = lambda x: 20 * np.log10(np.sqrt(np.mean(x ** 2)) + 1e-9)
def mix(wav, cues, words, end):
    v, sr = read_wav(wav); v = np.interp(np.arange(int(len(v) * SR / sr)) * sr / SR, np.arange(len(v)), v).astype(np.float32) if sr != SR else v
    n = int(end * SR); v = np.pad(v, (0, max(0, n - len(v))))[:n]; vd = db(v[np.abs(v) > 1e-3]); m = np.zeros(n + SR, np.float32)
    for kind, a, b in cues["music"]:                    # each part fades over the next one
        x = tune(kind, b - a + .5); x *= env(len(x), .25, .5); x *= 10 ** ((vd - 10.5 - db(x)) / 20); i = int(a * SR); m[i:i + len(x)] += x[:len(m) - i]
    duck = np.ones(n, np.float32)
    for w in words: duck[int(w["s"] * SR):int(w["e"] * SR)] = 10 ** (-4.5 / 20)
    k = int(.09 * SR); m = m[:n] * np.convolve(duck, np.ones(k) / k, mode="same").astype(np.float32); f = np.zeros(n + 2 * SR, np.float32)
    for kind, ts in cues["effects"].items():
        for t in ts: fn, g = KIT[kind]; x = fn(); x = x / (np.abs(x).max() + 1e-9) * g * .42; i = max(0, int(t * SR)); f[i:i + len(x)] += x[:len(f) - i]
    for kind, a, b in cues["air"]: x = AIR[kind](b - a); x = x * env(len(x), .12, .12) * 10 ** ((vd - 24 - db(x)) / 20) * (1.7 if kind == "wheels" else 1); i = int(a * SR); f[i:i + len(x)] += x[:len(f) - i]
    return v + m + f[:n]
