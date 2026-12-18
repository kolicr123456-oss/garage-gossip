"""Audio side of the car-skit factory: voices (Kokoro TTS, local), original
procedural music, and synthesized sound effects. Everything is generated
here, so there is nothing to license."""
import hashlib
import os

import numpy as np
import soundfile as sf

SR = 24000
HERE = os.path.dirname(os.path.abspath(__file__))
CACHE = os.path.join(HERE, "cache")
os.makedirs(CACHE, exist_ok=True)
_kokoro = None


def _engine():
    global _kokoro
    if _kokoro is None:
        from kokoro_onnx import Kokoro
        _kokoro = Kokoro(os.path.join(HERE, "models/kokoro.onnx"),
                         os.path.join(HERE, "models/voices.bin"))
    return _kokoro


def trim(x, thr=0.012, pad=0.03):
    idx = np.where(np.abs(x) > thr)[0]
    if len(idx) == 0:
        return x
    a = max(0, idx[0] - int(pad * SR))
    b = min(len(x), idx[-1] + int(pad * SR))
    return x[a:b]


# How each emotion changes delivery: (pitch shift in semitones, speed multiplier)
EMOTION_DELIVERY = {
    "neutral": (0.0, 1.0), "smug": (-0.3, 0.96), "angry": (1.0, 1.06), "shocked": (2.0, 1.08),
    "sad": (-1.5, 0.92), "happy": (1.2, 1.05), "panic": (2.5, 1.12), "tired": (-1.2, 0.9),
    "dead": (-2.0, 0.95), "proud": (0.8, 1.0),
}
EXCITED = {"angry", "shocked", "happy", "panic", "proud"}


def _style(voice):
    """'am_michael*0.7+am_fenrir*0.3' -> blended style vector; plain names pass through."""
    if "+" not in voice and "*" not in voice:
        return voice
    eng = _engine()
    total, acc = 0.0, None
    for part in voice.split("+"):
        name, _, w = part.partition("*")
        w = float(w or 1)
        v = eng.get_voice_style(name.strip()) * w
        acc = v if acc is None else acc + v
        total += w
    return acc / total


def _polish(x, semitones):
    """Pitch shift plus a broadcast-style voice chain (presence, compression)."""
    import subprocess
    r = 2 ** (semitones / 12.0)
    chain = []
    if abs(semitones) > 0.05:
        chain.append(f"asetrate={SR * r:.2f},aresample={SR},atempo={1 / r:.5f}")
    chain += ["highpass=f=70", "equalizer=f=250:t=q:w=1:g=-2", "equalizer=f=3500:t=q:w=1.2:g=3",
              "equalizer=f=9000:t=q:w=1:g=1.5",
              "acompressor=threshold=-20dB:ratio=3:attack=5:release=80:makeup=2"]
    p = subprocess.run(["ffmpeg", "-loglevel", "error", "-f", "f32le", "-ar", str(SR), "-ac", "1", "-i", "-",
                        "-af", ",".join(chain), "-f", "f32le", "-ar", str(SR), "-ac", "1", "-"],
                       input=x.astype(np.float32).tobytes(), capture_output=True, check=True)
    return np.frombuffer(p.stdout, dtype=np.float32).copy()


def tts(text, voice, speed=1.0, emotion="neutral", pitch=0.0):
    dp, ds = EMOTION_DELIVERY.get(emotion, (0.0, 1.0))
    speed = min(1.4, speed * ds)
    semis = pitch + dp
    say = text.strip()
    if emotion in EXCITED and say.endswith("."):
        say = say[:-1] + "!"   # the voice model puts more energy into exclamations
    key = hashlib.md5(f"v2|{voice}|{speed:.3f}|{semis:.2f}|{say}".encode()).hexdigest()
    path = os.path.join(CACHE, key + ".wav")
    if os.path.exists(path):
        x, _ = sf.read(path, dtype="float32")
        return x
    s, sr = _engine().create(say, voice=_style(voice), speed=speed, lang="en-us")
    s = _polish(np.asarray(s, dtype=np.float32), semis)
    assert sr == SR
    s = trim(np.asarray(s, dtype=np.float32))
    peak = np.max(np.abs(s)) or 1.0
    s = s / peak * 0.9
    sf.write(path, s, SR)
    return s


def envelope(x, fps):
    """Mouth-open amount per video frame, 0..1."""
    hop = SR // fps
    n = int(np.ceil(len(x) / hop))
    out = np.zeros(n, dtype=np.float32)
    for i in range(n):
        seg = x[i * hop:(i + 1) * hop]
        if len(seg):
            out[i] = np.sqrt(np.mean(seg ** 2))
    if out.max() > 0:
        out = np.clip(out / (np.percentile(out, 90) + 1e-6), 0, 1.2)
    # smooth a touch so the mouth doesn't flicker
    k = np.array([0.25, 0.5, 0.25])
    out = np.convolve(out, k, mode="same")
    return np.clip(out, 0, 1)


# ---------------------------------------------------------------- helpers
def _t(d):
    return np.arange(int(d * SR)) / SR


def _lp(x, n):
    if n <= 1:
        return x
    return np.convolve(x, np.ones(n) / n, mode="same")


def _hp(x):
    return np.concatenate([[0], np.diff(x)])


def _noise(d, rng):
    return rng.uniform(-1, 1, int(d * SR))


def midi_hz(m):
    return 440.0 * 2 ** ((m - 69) / 12)


# ---------------------------------------------------------------- music
PROGRESSIONS = {
    "funky": [[0, 4, 7, 10], [5, 9, 12, 15], [0, 4, 7, 10], [7, 11, 14, 17]],
    "chill": [[0, 4, 7, 11], [9, 12, 16, 19], [5, 9, 12, 16], [7, 11, 14, 17]],
    "sneaky": [[0, 3, 7, 10], [5, 8, 12, 15], [0, 3, 7, 10], [7, 10, 14, 17]],
    "bouncy": [[0, 4, 7, 12], [7, 11, 14, 19], [9, 12, 16, 21], [5, 9, 12, 17]],
    "winter": [[0, 4, 7, 11], [5, 9, 12, 16], [2, 5, 9, 12], [7, 11, 14, 17]],
}


def _keys(f, d):
    t = _t(d)
    env = np.exp(-t * 3.5) * np.minimum(1, t * 200)
    return (np.sin(2 * np.pi * f * t) + 0.35 * np.sin(4 * np.pi * f * t)
            + 0.1 * np.sin(6 * np.pi * f * t)) * env


def _bass(f, d):
    t = _t(d)
    env = np.exp(-t * 4) * np.minimum(1, t * 300)
    tri = 2 * np.abs(2 * ((f * t) % 1) - 1) - 1
    return (0.7 * np.sin(2 * np.pi * f * t) + 0.3 * tri) * env


def _kick(rng):
    t = _t(0.35)
    f = 45 + 90 * np.exp(-t * 30)
    return np.sin(2 * np.pi * np.cumsum(f) / SR) * np.exp(-t * 9)


def _snare(rng):
    t = _t(0.22)
    return (0.6 * _hp(_noise(0.22, rng)) * 2 + 0.4 * np.sin(2 * np.pi * 190 * t)) * np.exp(-t * 18)


def _hat(rng):
    t = _t(0.05)
    return _hp(_hp(_noise(0.05, rng))) * np.exp(-t * 80) * 0.8


def music(duration, seed=1, mood="funky", bpm=None):
    rng = np.random.default_rng(seed)
    bpm = bpm or int(rng.integers(116, 128))
    beat = 60.0 / bpm
    swing = 0.06 * beat if mood in ("funky", "sneaky") else 0.0
    root = int(rng.integers(45, 52))
    prog = PROGRESSIONS.get(mood, PROGRESSIONS["funky"])
    # small per-episode variation so episodes don't share an identical bed
    if rng.random() < 0.5:
        prog = prog[1:] + prog[:1]
    n = int((duration + 1) * SR)
    out = np.zeros(n + SR * 2)

    def add(x, at, g):
        i = int(at * SR)
        if i >= len(out):
            return
        j = min(len(out), i + len(x))
        out[i:j] += x[:j - i] * g

    bar = beat * 4
    nbars = int(np.ceil(duration / bar)) + 1
    for b in range(nbars):
        chord = prog[b % len(prog)]
        t0 = b * bar
        # keys: stabs
        hits = [0, 1.5, 2, 3.5] if mood in ("funky", "bouncy") else [0, 2]
        if mood == "sneaky":
            hits = [0, 0.75, 2, 2.75]
        for h in hits:
            at = t0 + h * beat + (swing if h % 1 else 0)
            for iv in chord:
                add(_keys(midi_hz(root + 12 + iv), beat * 1.6), at, 0.05)
        # bass
        pattern = [(0, 0), (1.5, 7), (2, 0), (3, 12), (3.5, 10)] if mood != "chill" else [(0, 0), (2, 7), (3, 0)]
        for h, iv in pattern:
            at = t0 + h * beat + (swing if h % 1 else 0)
            add(_bass(midi_hz(root - 12 + chord[0] + iv), beat * 0.9), at, 0.32)
        # drums
        for q in range(8):
            at = t0 + q * beat / 2 + (swing if q % 2 else 0)
            add(_hat(rng), at, 0.18 if q % 2 else 0.25)
        for q in (0, 1.5, 2, 3.5) if mood not in ("chill", "winter") else (0, 2):
            add(_kick(rng), t0 + q * beat, 0.95)
        for q in (1, 3):
            add(_snare(rng), t0 + q * beat, 0.35 if mood != "winter" else 0.2)
    out = out[:int(duration * SR)]
    out /= (np.max(np.abs(out)) + 1e-6)
    fade = int(0.8 * SR)
    out[-fade:] *= np.linspace(1, 0, fade)
    out[:int(0.05 * SR)] *= np.linspace(0, 1, int(0.05 * SR))
    return out.astype(np.float32)


# ---------------------------------------------------------------- sfx
def sfx(name, seed=0):
    rng = np.random.default_rng(seed)
    if name == "rev":
        d = 1.3
        t = _t(d)
        f = 40 + 120 * np.sin(np.pi * np.minimum(t / d, 1)) ** 1.5
        ph = np.cumsum(f) / SR
        saw = 2 * (ph % 1) - 1
        x = 0.7 * saw + 0.3 * _lp(_noise(d, rng), 6)
        return (x * np.minimum(1, t * 10) * np.minimum(1, (d - t) * 4)) * 0.8
    if name == "horn":
        t = _t(0.7)
        x = np.sign(np.sin(2 * np.pi * 400 * t)) + np.sign(np.sin(2 * np.pi * 500 * t))
        return _lp(x, 8) * 0.25 * np.minimum(1, (0.7 - t) * 20)
    if name == "crank":
        d = 1.4
        t = _t(d)
        x = _lp(_noise(d, rng), 4) * (0.5 + 0.5 * np.sign(np.sin(2 * np.pi * 7 * t)))
        x += 0.3 * np.sin(2 * np.pi * 70 * t) * (np.sin(2 * np.pi * 7 * t) > 0)
        return x * 0.5
    if name == "start":
        a = sfx("crank", seed)[:int(0.8 * SR)]
        b = sfx("rev", seed + 1)
        return np.concatenate([a, b])
    if name == "stall":
        d = 1.2
        t = _t(d)
        f = 60 * np.exp(-t * 2)
        ph = np.cumsum(f) / SR
        x = (2 * (ph % 1) - 1) * np.exp(-t * 2.5)
        x[-int(0.15 * SR):] *= np.linspace(1, 0, int(0.15 * SR))
        return x * 0.7
    if name == "scrape":
        d = 1.0
        t = _t(d)
        x = _hp(_noise(d, rng)) * (0.6 + 0.4 * np.sin(2 * np.pi * 23 * t)) * 1.5
        x += 0.3 * np.sin(2 * np.pi * (900 + 300 * np.sin(2 * np.pi * 3 * t)) * t)
        return x * np.minimum(1, (d - t) * 5) * 0.6
    if name == "screech":
        d = 1.1
        t = _t(d)
        x = np.sin(2 * np.pi * np.cumsum(2400 - 600 * t + 80 * np.sin(2 * np.pi * 13 * t)) / SR)
        x += 0.4 * _hp(_noise(d, rng))
        return x * np.minimum(1, (d - t) * 5) * 0.35
    if name == "beep":
        out = []
        for _ in range(3):
            t = _t(0.12)
            out += [np.sin(2 * np.pi * 1500 * t) * 0.35, np.zeros(int(0.08 * SR))]
        return np.concatenate(out)
    if name == "boing":
        t = _t(0.5)
        f = 200 + 200 * np.sin(2 * np.pi * 9 * t) * np.exp(-t * 5)
        return np.sin(2 * np.pi * np.cumsum(f) / SR) * np.exp(-t * 5) * 0.5
    if name == "powerdown":
        t = _t(1.0)
        f = 900 * np.exp(-t * 3)
        return np.sin(2 * np.pi * np.cumsum(f) / SR) * (1 - t) * 0.4
    if name == "chime":
        out = np.zeros(int(0.9 * SR))
        for i, m in enumerate([76, 79, 84]):
            x = _keys(midi_hz(m), 0.6) * 0.4
            s = int(i * 0.12 * SR)
            out[s:s + len(x)] += x[:len(out) - s]
        return out
    if name == "spray":
        d = 1.2
        t = _t(d)
        return _hp(_noise(d, rng)) * np.minimum(1, t * 8) * np.minimum(1, (d - t) * 4) * 0.5
    if name == "thud":
        t = _t(0.4)
        return np.sin(2 * np.pi * np.cumsum(90 * np.exp(-t * 8) + 40) / SR) * np.exp(-t * 10)
    raise ValueError(name)
