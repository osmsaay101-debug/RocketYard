"""
Rocket Yard - footstep sounds for F3-10, made from noise and resonances (no recordings).

  SourceArt/Audio/Player/Footsteps/SFX_Step_<Surface>_0<n>.wav   mono, 44.1 kHz, about 0.3 s
  Surfaces: Grass (soft brush and thud), Wood (hollow knock on planks), Metal (clank with a short ring),
            Sand (gritty crunch), Stone (dry scuff on concrete or rock). Four variations each.

Run with any Python that has numpy (Blender ships one), then import with Tools/UE5/import_footsteps.py:
  "C:/Program Files/Blender Foundation/Blender 5.3/5.3/python/bin/python.exe" Tools/Audio/generate_footsteps.py
"""

import os
import wave

import numpy as np

SR = 44100
ROOT = os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "..")
OUT = os.path.join(ROOT, "SourceArt", "Audio", "Player", "Footsteps")


def band_noise(n, rng, lo, hi):
    spec = np.fft.rfft(rng.standard_normal(n))
    f = np.fft.rfftfreq(n, 1.0 / SR)
    f[0] = 1.0
    gain = 1.0 / (1.0 + np.power(lo / f, 4)) / (1.0 + np.power(f / hi, 4))
    out = np.fft.irfft(spec * gain, n)
    return out / (np.max(np.abs(out)) + 1e-9)


def env(t, attack, decay):
    """Fast rise then exponential fall (seconds)."""
    a = np.clip(t / max(attack, 1e-4), 0.0, 1.0)
    return a * np.exp(-np.maximum(t - attack, 0.0) / decay)


def thud(t, rng, f0, decay):
    f = f0 * (1.0 + 0.6 * np.exp(-t / 0.015))  # pitch drops as the foot settles
    ph = 2 * np.pi * np.cumsum(f) / SR
    return np.sin(ph + rng.uniform(0, 6.28)) * env(t, 0.003, decay)


def heel_toe(t, rng, make, gap):
    """A step is two contacts: heel, then toe a little later and softer."""
    out = make(t, rng)
    shift = int(gap * SR)
    toe = make(t, rng) * rng.uniform(0.35, 0.55)
    out[shift:] += toe[: len(out) - shift]
    return out


def grass(t, rng):
    def one(t, rng):
        brush = band_noise(len(t), rng, 1500, 7000) * env(t, 0.012, 0.06)
        return 0.55 * thud(t, rng, rng.uniform(70, 90), 0.04) + 0.45 * brush
    return heel_toe(t, rng, one, rng.uniform(0.07, 0.1))


def wood(t, rng):
    def one(t, rng):
        out = 0.5 * thud(t, rng, rng.uniform(85, 110), 0.05)
        for f, d, g in ((rng.uniform(190, 230), 0.07, 0.5), (rng.uniform(420, 480), 0.04, 0.35), (rng.uniform(900, 1050), 0.02, 0.2)):
            out += g * np.sin(2 * np.pi * f * t + rng.uniform(0, 6.28)) * env(t, 0.002, d)
        out += 0.25 * band_noise(len(t), rng, 2000, 6000) * env(t, 0.001, 0.008)  # the click of the heel
        return out
    return heel_toe(t, rng, one, rng.uniform(0.08, 0.11))


def metal(t, rng):
    def one(t, rng):
        out = 0.4 * thud(t, rng, rng.uniform(90, 120), 0.04)
        base = rng.uniform(380, 460)
        for ratio, d, g in ((1.0, 0.18, 0.35), (2.76, 0.12, 0.25), (5.4, 0.07, 0.18), (8.9, 0.04, 0.12)):
            out += g * np.sin(2 * np.pi * base * ratio * t + rng.uniform(0, 6.28)) * env(t, 0.001, d)
        out += 0.3 * band_noise(len(t), rng, 3000, 9000) * env(t, 0.001, 0.01)
        return out
    return heel_toe(t, rng, one, rng.uniform(0.08, 0.11))


def sand(t, rng):
    def one(t, rng):
        n = len(t)
        grit = np.zeros(n)
        # Many tiny grain clicks spread over the press of the foot
        for _ in range(int(rng.uniform(140, 200))):
            at = int(abs(rng.normal(0.035, 0.03)) * SR)
            if at < n - 200:
                k = np.arange(200)
                grit[at:at + 200] += rng.uniform(-1, 1) * np.exp(-k / rng.uniform(15, 40))
        grit = np.convolve(grit, [1, -0.6], "same")
        grit /= np.max(np.abs(grit)) + 1e-9
        return 0.35 * thud(t, rng, rng.uniform(60, 75), 0.05) + 0.65 * grit * env(t, 0.01, 0.07)
    return heel_toe(t, rng, one, rng.uniform(0.07, 0.1))


def stone(t, rng):
    def one(t, rng):
        scuff = band_noise(len(t), rng, 900, 5000) * env(t, 0.004, 0.03)
        return 0.6 * thud(t, rng, rng.uniform(95, 120), 0.03) + 0.4 * scuff
    return heel_toe(t, rng, one, rng.uniform(0.07, 0.09))


def write_wav(path, x, peak_db):
    x = x / (np.max(np.abs(x)) + 1e-9) * (10 ** (peak_db / 20.0))
    fade = int(0.01 * SR)
    x[-fade:] *= np.linspace(1, 0, fade)
    pcm = (np.clip(x, -1, 1) * 32767).astype("<i2")
    with wave.open(path, "wb") as w:
        w.setnchannels(1)
        w.setsampwidth(2)
        w.setframerate(SR)
        w.writeframes(pcm.tobytes())


SURFACES = {"Grass": (grass, -9.0), "Wood": (wood, -6.0), "Metal": (metal, -6.0), "Sand": (sand, -9.0), "Stone": (stone, -7.0)}

if __name__ == "__main__":
    os.makedirs(OUT, exist_ok=True)
    t = np.arange(int(0.32 * SR)) / SR
    for name, (make, peak) in SURFACES.items():
        for i in range(1, 5):
            rng = np.random.default_rng(1000 + 37 * i + sum(map(ord, name)))
            path = os.path.join(OUT, "SFX_Step_%s_%02d.wav" % (name, i))
            write_wav(path, make(t, rng), peak)
            print("wrote", os.path.relpath(path, ROOT))
