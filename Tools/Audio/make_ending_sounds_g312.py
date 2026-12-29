# G-312: the alarm in the rocket, the explosion, the crash on the moon. Synthesised, nothing is downloaded.
#   "<Blender>/5.3/python/bin/python.exe" -I Tools/Audio/make_ending_sounds_g312.py   ->  SourceArt/Audio/Escape, 48 kHz 16-bit mono
import os
import wave

import numpy as np

R = 48000
OUT = os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "..", "SourceArt", "Audio", "Escape")
rng = np.random.default_rng(312)


def t(sec):
    return np.arange(int(sec * R)) / R


def noise(sec, low, high):
    """Noise between two frequencies, with soft edges"""
    n = int(sec * R)
    f = np.fft.rfftfreq(n, 1 / R)
    shape = 1 / (1 + (low / np.maximum(f, 1)) ** 4) / (1 + (f / high) ** 4)
    x = np.fft.irfft(np.fft.rfft(rng.standard_normal(n)) * shape, n)
    return x / np.abs(x).max()


def save(name, x, peak):
    x = x - x.mean()
    x[-int(0.02 * R):] *= np.linspace(1, 0, int(0.02 * R))
    x = np.tanh(1.3 * x / np.abs(x).max())
    x *= peak / np.abs(x).max()
    with wave.open(os.path.join(OUT, name + ".wav"), "wb") as w:
        w.setnchannels(1), w.setsampwidth(2), w.setframerate(R)
        w.writeframes((x * 32767).astype("<i2").tobytes())
    print(name, round(len(x) / R, 2))


def boom(k, start, end, fall, tau):
    f = end + (start - end) * np.exp(-k / fall)
    return np.sin(2 * np.pi * np.cumsum(f) / R) * np.exp(-k / tau)


k = t(0.15)  # a small loudspeaker: two tones, a little harsh
beep = np.tanh(2.2 * np.sin(2 * np.pi * 1180 * k)) + 0.35 * np.sin(2 * np.pi * 2360 * k)
save("SFX_Rocket_Alarm", beep * np.minimum(k / 0.004, 1) * np.minimum((0.15 - k) / 0.02, 1), 0.42)

k = t(5.0)
x = 1.3 * boom(k, 120, 32, 0.12, 0.9) + 1.0 * noise(5, 60, 5200) * np.exp(-k / 0.16) + 1.1 * noise(5, 30, 420) * np.exp(-k / 1.0)
x += 0.4 * noise(5, 25, 150) * np.exp(-k / 1.9)
for at in rng.uniform(0.25, 2.2, 16):  # pieces burst and crackle after it
    n = int(at * R)
    x[n:] += rng.uniform(0.05, 0.2) * noise(5, 300, 4000)[:len(k) - n] * np.exp(-k[:len(k) - n] / rng.uniform(0.02, 0.07))
save("SFX_Rocket_Explosion", x * np.minimum(k / 0.002, 1), 0.89)

k = t(3.4)
x = 1.2 * boom(k, 95, 36, 0.09, 0.45) + 0.9 * noise(3.4, 80, 3200) * np.exp(-k / 0.1) + 0.5 * noise(3.4, 40, 600) * np.exp(-k / 0.55)
for i in range(9):  # tin that folds and rings
    n, f = int(rng.uniform(0.0, 0.55) * R), rng.uniform(260, 1900)
    m = k[:len(k) - n]
    x[n:] += rng.uniform(0.12, 0.34) * (np.sin(2 * np.pi * f * m) + 0.6 * np.sin(2 * np.pi * f * 1.51 * m)) * np.exp(-m / rng.uniform(0.05, 0.4))
for i in range(12):  # stones come down
    n = int(rng.uniform(0.6, 2.7) * R)
    m = k[:len(k) - n]
    x[n:] += rng.uniform(0.02, 0.08) * noise(3.4, 500, 5000)[:len(k) - n] * np.exp(-m / 0.018)
save("SFX_Rocket_Crash", x * np.minimum(k / 0.002, 1), 0.89)
