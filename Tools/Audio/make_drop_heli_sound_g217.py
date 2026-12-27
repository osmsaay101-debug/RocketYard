"""G-217: the rotor of the helicopter that brings the parts, as a seamless loop -> SourceArt/Audio/Environment/SFX_DropHeli_Loop.wav
  python Tools/Audio/make_drop_heli_sound_g217.py          (numpy; Blender's Python has it)
The blades' beat (11 a second) is a low thump with a slap on top; under it the turbine's whine and the wind of the rotor."""
import os
import wave

import numpy as np

RATE, SECONDS, BEATS = 44100, 4.0, 44
n = int(RATE * SECONDS)
t = np.arange(n) / RATE
rng = np.random.default_rng(217)


def noise(low, high):
    """Noise between two frequencies that joins itself at the seam"""
    f = np.fft.rfftfreq(n, 1 / RATE)
    s = np.exp(2j * np.pi * rng.random(len(f))) * np.exp(-0.5 * ((np.log(np.maximum(f, 1)) - np.log((low * high) ** 0.5)) / (np.log(high / low) / 2)) ** 2)
    x = np.fft.irfft(s, n)
    return x / np.abs(x).max()


beat = (t * BEATS / SECONDS) % 1.0
which = np.floor(t * BEATS / SECONDS).astype(int)
strong = np.array([1.0, 0.86, 0.94, 0.82])[which % 4]
age = beat * SECONDS / BEATS
thump = np.sin(2 * np.pi * (46 * age + 26 * (1 - np.exp(-age * 45)) / 45 * 2)) * np.exp(-age * 26) * np.minimum(age * 500, 1)
slap = noise(500, 2600) * np.exp(-age * 70) * np.minimum(age * 900, 1)
wash = noise(110, 700) * (0.45 + 0.55 * np.exp(-age * 14))
whine = sum(a * np.sin(2 * np.pi * round(f * SECONDS) / SECONDS * t + p) for f, a, p in ((612, 0.5, 0), (1224, 0.22, 1), (1871, 0.14, 2), (308, 0.4, 3)))
whine *= 1 + 0.12 * np.sin(2 * np.pi * 0.5 * t)
x = strong * (1.0 * thump + 0.42 * slap) + 0.34 * wash + 0.05 * whine
x = np.tanh(x * 1.5)
x *= 0.8 / np.abs(x).max()
out = os.path.join(os.path.dirname(__file__), "..", "..", "SourceArt", "Audio", "Environment", "SFX_DropHeli_Loop.wav")
with wave.open(out, "wb") as w:
    w.setnchannels(1); w.setsampwidth(2); w.setframerate(RATE)
    w.writeframes((x * 32767).astype("<i2").tobytes())
print("ok", len(x) / RATE, "s, seam", abs(x[0] - x[-1]), "rms", (x ** 2).mean() ** 0.5)
