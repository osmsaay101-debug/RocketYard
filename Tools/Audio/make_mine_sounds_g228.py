"""G-228, G-229: sounds of the mine -> SourceArt/Audio/Environment
  SFX_Mine_CrystalGlint.wav   the headlamp meets a crystal: a small bright chime
  SFX_Mine_CrystalCrack.wav   the pick meets a crystal: glass gives a crack, splinters fall
  SFX_Mine_CrystalPeel.wav    a blow into the glowing crack beside it: a dull ring, the crystal stays whole
  SFX_Mine_GasLeak_Loop.wav   gas streams out of a hole in the rock, seamless
  python Tools/Audio/make_mine_sounds_g228.py          (numpy; Blender's Python has it)"""
import os
import wave

import numpy as np

RATE = 44100
rng = np.random.default_rng(228)
OUT = os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "..", "SourceArt", "Audio", "Environment")


def noise(n, low, high):
    """Noise between two frequencies that joins itself at the seam"""
    f = np.fft.rfftfreq(n, 1 / RATE)
    s = np.exp(2j * np.pi * rng.random(len(f))) * np.exp(-0.5 * ((np.log(np.maximum(f, 1)) - np.log((low * high) ** 0.5)) / (np.log(high / low) / 2)) ** 2)
    x = np.fft.irfft(s, n)
    return x / np.abs(x).max()


def bell(t, f, start, fade, parts=((1, 1), (2.76, 0.42), (5.40, 0.16), (8.93, 0.06))):
    a = np.maximum(t - start, 0)
    on = t >= start
    return on * sum(v * np.sin(2 * np.pi * f * k * a) * np.exp(-a * fade * (1 + 0.55 * i)) for i, (k, v) in enumerate(parts)) * np.minimum(a * 700, 1)


def save(name, x, loud):
    x = x * loud / np.abs(x).max()
    with wave.open(os.path.join(OUT, name + ".wav"), "wb") as w:
        w.setnchannels(1); w.setsampwidth(2); w.setframerate(RATE)
        w.writeframes((x * 32767).astype("<i2").tobytes())
    print(name, round(len(x) / RATE, 2), "s, ends", round(abs(float(x[0])), 4), round(abs(float(x[-1])), 4))


def ending(t, last=0.06):
    return np.clip((t[-1] - t) / last, 0, 1)


t = np.arange(int(RATE * 1.5)) / RATE
glint = bell(t, 2093, 0.0, 4.6) + 0.72 * bell(t, 3136, 0.075, 5.2) + 0.45 * bell(t, 4186, 0.15, 6.0)
save("SFX_Mine_CrystalGlint", glint * ending(t), 0.42)

t = np.arange(int(RATE * 0.8)) / RATE
crack = 1.2 * noise(len(t), 1800, 9000) * np.exp(-t * 60) + 0.9 * noise(len(t), 500, 1500) * np.exp(-t * 45)
for i in range(16):                                                                     # splinters, thinner and thinner
    s = 0.02 + 0.45 * rng.random() ** 1.6
    crack += (0.5 - 0.7 * s) * bell(t, rng.uniform(2600, 7200), s, rng.uniform(30, 70), ((1, 1), (1.53, 0.6), (2.31, 0.3)))
save("SFX_Mine_CrystalCrack", crack * ending(t), 0.8)

t = np.arange(int(RATE * 0.9)) / RATE
peel = noise(len(t), 200, 900) * np.exp(-t * 38) + 0.5 * np.sin(2 * np.pi * 128 * t) * np.exp(-t * 24) + 0.34 * bell(t, 1046, 0.012, 7.5)
save("SFX_Mine_CrystalPeel", peel * ending(t), 0.75)

n = RATE * 3
t = np.arange(n) / RATE
flutter = 1 + 0.16 * noise(n, 5, 14) + 0.10 * np.sin(2 * np.pi * t * 7 / 3)
leak = (noise(n, 2200, 8000) + 0.55 * noise(n, 700, 1800) + 0.28 * noise(n, 120, 320)) * flutter
save("SFX_Mine_GasLeak_Loop", leak, 0.6)
