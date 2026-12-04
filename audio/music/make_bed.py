import numpy as np
import wave
from pathlib import Path

SR = 44100
BPM = 88
BEAT = 60 / BPM
DUR = 48.0
rng = np.random.default_rng(7)

def note(m):
    return 440.0 * 2 ** ((m - 69) / 12)

# Chords as MIDI notes (warm major-seventh progression in C): Fmaj7, Em7, Dm7, Cmaj7(add9)
CHORDS = [
    [53, 57, 60, 64],   # F A C E
    [52, 55, 59, 62],   # E G B D
    [50, 53, 57, 60],   # D F A C
    [48, 52, 55, 59, 62],  # C E G B D
]
ROOTS = [41, 40, 38, 36]

n = int(DUR * SR)
t = np.arange(n) / SR
left = np.zeros(n)
right = np.zeros(n)

def add(sig, start, pan=0.0, gain=1.0):
    i = int(start * SR)
    if i >= n:
        return
    j = min(n, i + len(sig))
    s = sig[: j - i] * gain
    left[i:j] += s * (1 - pan) * 0.5 + s * 0.5 * (pan <= 0)
    right[i:j] += s * (1 + pan) * 0.5 + s * 0.5 * (pan >= 0)

def epiano(freq, length):
    tt = np.arange(int(length * SR)) / SR
    env = np.exp(-tt * 1.6) * (1 - np.exp(-tt * 200))
    trem = 1 + 0.08 * np.sin(2 * np.pi * 4.5 * tt)
    s = np.sin(2 * np.pi * freq * tt) + 0.35 * np.sin(2 * np.pi * 2 * freq * tt) * np.exp(-tt * 4) + 0.08 * np.sin(2 * np.pi * 3 * freq * tt) * np.exp(-tt * 7)
    return s * env * trem

def bass(freq, length):
    tt = np.arange(int(length * SR)) / SR
    env = np.exp(-tt * 1.2) * (1 - np.exp(-tt * 80))
    return (np.sin(2 * np.pi * freq * tt) + 0.2 * np.sin(2 * np.pi * 2 * freq * tt)) * env

def kick():
    tt = np.arange(int(0.35 * SR)) / SR
    f = 50 + 70 * np.exp(-tt * 25)
    ph = 2 * np.pi * np.cumsum(f) / SR
    return np.sin(ph) * np.exp(-tt * 9)

def hat():
    tt = np.arange(int(0.06 * SR)) / SR
    x = rng.standard_normal(len(tt))
    x = np.diff(np.concatenate([[0], x]))  # crude high-pass
    return x * np.exp(-tt * 70)

def snare():
    tt = np.arange(int(0.2 * SR)) / SR
    x = rng.standard_normal(len(tt))
    return (x * 0.6 + np.sin(2 * np.pi * 190 * tt) * 0.4) * np.exp(-tt * 22)

bar = 4 * BEAT
bars = int(DUR / bar) + 1
for b in range(bars):
    c = b % 4
    st = b * bar
    # chord: soft strum, re-struck on beat 3 (quieter)
    for k, m in enumerate(CHORDS[c]):
        pan = -0.3 + 0.6 * k / max(1, len(CHORDS[c]) - 1)
        add(epiano(note(m), bar * 1.1), st + k * 0.018, pan, 0.16)
        add(epiano(note(m), bar * 0.6), st + 2 * BEAT + 0.25 * BEAT + k * 0.015, pan, 0.07)
    add(bass(note(ROOTS[c]), 2 * BEAT), st, 0, 0.35)
    add(bass(note(ROOTS[c] + 7), 1.5 * BEAT), st + 2.5 * BEAT, 0, 0.22)
    if b >= 1:  # drums enter after the first bar
        add(kick(), st, 0, 0.5)
        add(kick(), st + 2.5 * BEAT, 0, 0.3)
        add(snare(), st + BEAT, 0.1, 0.12)
        add(snare(), st + 3 * BEAT, 0.1, 0.12)
        for e in range(8):
            swing = 0.06 * BEAT if e % 2 else 0
            add(hat(), st + e * BEAT / 2 + swing, 0.35 if e % 2 else -0.2, 0.05 if e % 2 else 0.035)

# vinyl warmth: faint crackle + hiss
hiss = rng.standard_normal(n) * 0.0025
crackle = (rng.random(n) > 0.9997) * rng.standard_normal(n) * 0.05
left += hiss + crackle
right += hiss + np.roll(crackle, 37)

def lowpass(x, fc):
    a = np.exp(-2 * np.pi * fc / SR)
    y = np.empty_like(x)
    acc = 0.0
    for i in range(len(x)):
        acc = (1 - a) * x[i] + a * acc
        y[i] = acc
    return y

left = lowpass(left, 5200)
right = lowpass(right, 5200)

fade_in = np.clip(t / 1.0, 0, 1)
fade_out = np.clip((DUR - t) / 3.0, 0, 1)
env = fade_in * fade_out
left *= env
right *= env

peak = max(np.abs(left).max(), np.abs(right).max())
left, right = left / peak * 0.7, right / peak * 0.7
pcm = (np.stack([left, right], axis=1) * 32767).astype(np.int16)
out = Path(__file__).with_name("sst_bed_v1.wav")
with wave.open(str(out), "wb") as w:
    w.setnchannels(2)
    w.setsampwidth(2)
    w.setframerate(SR)
    w.writeframes(pcm.tobytes())
print(out)
