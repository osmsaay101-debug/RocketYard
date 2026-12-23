# G-79: engine and horn of the tuktuk, synthesised (no recordings, nothing downloaded).
#
#   "<Blender>/5.3/python/bin/python.exe" -I Tools/Audio/make_tuktuk_sounds_g79.py
#
# Output (SourceArt/Audio/Environment): 48 kHz, 16-bit, mono
#   SFX_Tuktuk_Engine_Loop   one cylinder at idle, 15 strokes a second; loops without a seam, the game raises its pitch
#   SFX_Tuktuk_Horn          two squeezes of a rubber bulb horn
import math
import os
import sys

import numpy as np

sys.dont_write_bytecode = True
HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import g07_audiolib as A  # noqa: E402

R = A.RATE
OUT = os.path.normpath(os.path.join(HERE, "..", "..", "SourceArt", "Audio", "Environment"))
rng = np.random.default_rng(79)


def band(x, lo, hi):
    """Round band filter in the spectrum: what goes in as a loop comes out as a loop"""
    f = np.fft.rfftfreq(len(x), 1 / R)
    return np.fft.irfft(np.fft.rfft(x) * np.exp(-(lo / np.maximum(f, 1e-3)) ** 4) * np.exp(-(f / hi) ** 4), len(x))


def engine():
    n, strokes = 2 * R, 30
    x = np.zeros(n)
    for k in range(strokes):
        s = int((k + rng.normal(0, 0.035)) * n / strokes) % n
        t = np.arange(int(0.13 * R)) / R
        loud = 1 + rng.normal(0, 0.10) - (0.25 if k % 7 == 3 else 0)
        f = 82 * (1 + 0.5 * np.exp(-t / 0.012))
        pop = np.sin(2 * math.pi * np.cumsum(f) / R) * np.exp(-t / 0.026)                 # the stroke in the silencer
        pop += 0.45 * np.sin(2 * math.pi * 212 * t + 0.6) * np.exp(-t / 0.017) + 0.20 * np.sin(2 * math.pi * 431 * t) * np.exp(-t / 0.010)
        pop += 0.32 * rng.normal(0, 1, len(t)) * np.exp(-t / 0.009)
        np.add.at(x, (s + np.arange(len(t))) % n, loud * pop)
        c = np.arange(int(0.02 * R)) / R                                                  # valve and fan cover
        tick = np.sin(2 * math.pi * 2350 * c) * np.exp(-c / 0.0022) + 0.6 * np.sin(2 * math.pi * 3710 * c) * np.exp(-c / 0.0016)
        np.add.at(x, (s + int(0.031 * R) + np.arange(len(c))) % n, 0.10 * tick)
    x += 0.05 * band(rng.normal(0, 1, n), 300, 2600) * (1 + 0.5 * np.sin(2 * math.pi * strokes * np.arange(n) / n))
    x = np.tanh(1.5 * band(x, 45, 5200))
    return x


def horn():
    def honk(dur, base):
        t = np.arange(int(dur * R)) / R
        f = base * (1 - 0.10 * np.exp(-t / 0.018) - 0.07 * np.clip((t - dur + 0.09) / 0.09, 0, 1))
        ph = 2 * math.pi * np.cumsum(f * (1 + 0.006 * np.sin(2 * math.pi * 23 * t))) / R
        x = sum(a * np.sin(k * ph + 0.3 * k) for k, a in enumerate((0.55, 0.9, 1.0, 0.62, 0.55, 0.32, 0.22, 0.14, 0.08), 1))
        env = np.clip(t / 0.012, 0, 1) * np.clip((dur - t) / 0.05, 0, 1)
        return np.tanh(0.8 * (x + 0.10 * rng.normal(0, 1, len(t)))) * env
    x = np.zeros(int(0.72 * R))
    for at, dur, base in ((0.0, 0.20, 262), (0.27, 0.36, 254)):
        h = honk(dur, base)
        x[int(at * R):int(at * R) + len(h)] += h
    return band(x, 180, 4300)


for name, x in (("SFX_Tuktuk_Engine_Loop", engine()), ("SFX_Tuktuk_Horn", horn())):
    x = x / np.abs(x).max() * 10 ** (-6 / 20)
    A.write_wav(os.path.join(OUT, name + ".wav"), x[:, None])
    print("[G79] %s %.2f s, rms %.1f dB, seam %.4f" % (name, len(x) / R, 20 * math.log10(np.sqrt((x ** 2).mean())), abs(x[0] - x[-1])))
