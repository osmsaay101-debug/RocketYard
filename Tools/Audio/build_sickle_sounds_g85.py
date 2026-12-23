# G-85: the sickle in the cornfield, synthesised (no recordings, nothing downloaded).
#
#   "<Blender>/5.3/python/bin/python.exe" -I Tools/Audio/build_sickle_sounds_g85.py
#
# Output (SourceArt/Audio/Player): 48 kHz, 16-bit, mono, peak -6 dB or below
#   SW_Sickle_Swing_1..3   a short curved blade goes through the air, 0.30 s, softest of the three kinds
#   SW_Sickle_Cut_1..4     it slices several juicy stalks one right after the other (loudest at 0.02 s), then leaves rustle down, 0.60 s
#   SW_Sickle_Cob_1..3     a cob drops into the wicker basket on his back, 0.25 s: dull, wooden, the willow creaks a little
# A swing comes every 0.8 s for minutes: little above 5 kHz, no tone that rings, every take different.
import math
import os
import sys

import numpy as np

sys.dont_write_bytecode = True
HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import g07_audiolib as A  # noqa: E402

R, TAU = A.RATE, 2 * math.pi
AUDIO = os.path.normpath(os.path.join(HERE, "..", "..", "SourceArt", "Audio"))
OUT = os.path.join(AUDIO, "Player")


def band(x, lo, hi, slope=2.0):
    """Round band filter in the spectrum; padded, so nothing comes round the end"""
    n = len(x)
    f = np.fft.rfftfreq(2 * n, 1 / R)
    return np.fft.irfft(np.fft.rfft(x, 2 * n) * np.exp(-(lo / np.maximum(f, 1e-3)) ** 4) * np.exp(-(f / hi) ** slope), 2 * n)[:n]


def hiss(rng, n, lo, hi, slope=2.0):
    x = band(rng.normal(0, 1, n), lo, hi, slope)
    return x / x.std()


def add(x, at, s):
    i = int(at * R)
    n = min(len(s), len(x) - i)
    if n > 0:
        x[i:i + n] += s[:n]


def glide(rng, n, mid, wide):
    """Noise whose colour moves: mid, wide = centre and width in Hz for every sample (a two-pole resonator that follows them)"""
    e, y1, y2, out = rng.normal(0, 1, n), 0.0, 0.0, np.zeros(n)
    r = np.exp(-math.pi * wide / R)
    c = 2 * r * np.cos(TAU * mid / R)
    g = (1 - r) * np.sqrt(np.maximum(1e-6, 1 - 2 * r * np.cos(2 * TAU * mid / R) + r * r))
    for i in range(n):
        y = g[i] * e[i] + c[i] * y1 - r[i] * r[i] * y2
        out[i], y1, y2 = y, y, y1
    return out / out.std()


def swing(k):
    rng = np.random.default_rng(850 + k)
    n = int(0.30 * R)
    t = np.arange(n) / R
    top = 0.135 + 0.012 * k                                                                # the blade is fastest in the middle of the sweep
    v = np.exp(-(np.abs(t - top) / np.where(t < top, 0.060, 0.072)) ** 2.0)
    x = glide(rng, n, 380 + (760 + 90 * k) * v, 260 + 420 * v) * v ** 1.5
    x += 0.42 * glide(rng, n, 900 + (1250 - 110 * k) * v, 700 + 500 * v) * v ** 2.6        # its edge
    x += 0.38 * hiss(rng, n, 90, 330) * v ** 1.2                                           # sleeve and arm
    x *= 1 + 0.16 * np.sin(TAU * (31 + 4 * k) * t + k)                                     # the crook flutters a little
    return band(x, 110, 4200), -13.0


def snip(rng, size, juicy):
    """one stalk: the skin gives way with a tick, the wet fibre tears, the hollow stalk answers with a short 'tock'"""
    n = int(0.075 * R)
    t = np.arange(n) / R
    tear = hiss(rng, n, 700, rng.uniform(3400, 4400), 2.4) * np.clip(t / 0.0012, 0, 1) * np.exp(-t / rng.uniform(0.010, 0.016))
    tear *= 1 + 0.55 * np.sign(np.sin(TAU * rng.uniform(240, 330) * t)) * np.exp(-t / 0.02)      # fibre by fibre
    wet = hiss(rng, n, 260, 1100) * np.clip(t / 0.003, 0, 1) * np.exp(-t / 0.021)
    f = rng.uniform(250, 420)
    tock = (np.sin(TAU * f * t * (1 - 0.6 * t)) + 0.5 * np.sin(TAU * f * 2.63 * t + 1.0) * np.exp(-t / 0.006)) * np.exp(-t / 0.013) * np.clip(t / 0.0006, 0, 1)
    return size * (0.80 * tear + 0.62 * juicy * wet + 1.05 * tock)


def cut(k):
    rng = np.random.default_rng(8500 + 17 * k)
    n = int(0.60 * R)
    t = np.arange(n) / R
    x = np.zeros(n)
    # five stalks within 60 ms: the second or third is the thick one, it sits at 0.02 s
    at = [0.004, 0.011 + 0.001 * k, 0.0175, 0.034 + 0.002 * k, 0.052 + 0.003 * ((k * 2) % 4)]
    for a, s in zip(at, (0.42, 0.55, 1.15, 0.62, 0.40)):
        add(x, a, snip(rng, s * rng.uniform(0.9, 1.1), rng.uniform(0.8, 1.2)))
    slide = np.exp(-(np.abs(t - 0.030) / 0.026) ** 2)
    x += 0.30 * slide * hiss(rng, n, 900, 3300)                                            # the blade draws along the stalks
    x += 0.55 * np.sin(TAU * 118 * t + 2.2 * np.exp(-t / 0.02)) * np.exp(-t / 0.045) * np.clip(t / 0.004, 0, 1)      # the clump gives a soft thump
    # leaves come down: dry strokes, many and small, first dense, then a few last ones
    rustle = np.zeros(n)
    for _ in range(64):
        a = 0.055 + 0.47 * rng.beta(1.25, 2.3)
        m = int(rng.uniform(0.010, 0.038) * R)
        w = np.sin(math.pi * (np.arange(m) + 1) / (m + 1)) ** rng.uniform(1.0, 2.2)
        lo = rng.uniform(650, 1500)
        add(rustle, a, rng.uniform(0.25, 1.0) * (1.15 - 1.1 * a) * w * hiss(rng, m, lo, lo * rng.uniform(1.9, 2.9)))
    for _ in range(9):                                                                     # a stiff rib snaps over
        c = np.arange(int(0.012 * R)) / R
        add(rustle, 0.07 + 0.36 * rng.random(), rng.uniform(0.7, 1.4) * np.sin(TAU * rng.uniform(700, 1500) * c) * np.exp(-c / 0.0022))
    x += 0.27 * rustle + 0.075 * hiss(rng, n, 500, 2400) * np.clip((t - 0.05) / 0.06, 0, 1) * np.exp(-np.maximum(t - 0.11, 0) / 0.14)
    x += 0.30 * np.sin(TAU * 92 * t) * np.exp(-((t - (0.40 + 0.015 * k)) / 0.030) ** 2)     # the tops meet the ground
    return np.tanh(0.55 * band(x, 70, 4900, 2.6)), -6.5


def cob(k):
    rng = np.random.default_rng(858 + 5 * k)
    n = int(0.25 * R)
    t = np.arange(n) / R
    x = np.zeros(n)

    def knock(at, size, f):
        c = np.arange(int(0.12 * R)) / R
        s = np.zeros(len(c))
        for q, a, d in ((1.0, 1.0, 0.026), (1.71, 0.55, 0.016), (2.58, 0.30, 0.010), (3.9, 0.12, 0.006)):      # a woven wall: short, uneven partials, no ring
            s += a * np.sin(TAU * f * q * rng.uniform(0.97, 1.03) * c + rng.uniform(0, 0.6)) * np.exp(-c / d)
        s += 0.55 * hiss(rng, len(c), 200, 1500) * np.exp(-c / 0.007)
        add(x, at, size * s * np.clip(c / 0.0010, 0, 1))
    f = (205, 232, 184)[k]
    knock(0.004, 1.0, f)
    knock((0.066, 0.058, 0.079)[k], 0.40, f * 1.23)                                        # it rolls against its neighbours
    knock((0.121, 0.103, 0.128)[k], 0.17, f * 1.42)
    for _ in range(11):                                                                    # the willow gives: tiny dry ticks
        c = np.arange(int(0.010 * R)) / R
        add(x, 0.010 + 0.17 * rng.random() ** 1.4, 0.13 * rng.uniform(0.5, 1.2) * np.sin(TAU * rng.uniform(620, 1350) * c) * np.exp(-c / 0.0022))
    return np.tanh(0.6 * band(x, 80, 2600)), -9.0


# -- numbers -----------------------------------------------------------------------------------------------------------
BANDS = (0, 125, 250, 500, 1000, 2000, 4000, 8000, 24000)


def report(name, x):
    f = np.fft.rfftfreq(len(x), 1 / R)
    p = np.abs(np.fft.rfft(x)) ** 2
    loud = np.sqrt(np.convolve(x ** 2, np.ones(480) / 480, "same"))
    print("[G85] %-22s %.2f s, peak %5.1f dB at %.3f s, loudest 10 ms %5.1f dB, centroid %4.0f Hz, above 5 kHz %5.1f dB; bands %s" % (
        name, len(x) / R, A.peak_db(x), np.abs(x).argmax() / R, 20 * math.log10(loud.max()), (f * p).sum() / p.sum(), 10 * math.log10(p[f >= 5000].sum() / p.sum() + 1e-9),
        " ".join("%.0f" % (10 * math.log10(p[(f >= a) & (f < b)].sum() / p.sum() + 1e-9)) for a, b in zip(BANDS, BANDS[1:]))))


print("[G85] bands: share of the power in dB, borders", BANDS)
for q in ("Environment/SFX_Wood_Chop.wav", "Environment/SFX_Wood_Chop_03.wav", "Player/SFX_ChainSaw_Cut_Loop.wav", "Player/SFX_ChainSaw_Free_Loop.wav"):
    old, rate = A.read_wav(os.path.join(AUDIO, q))
    report("(%s)" % q.split("/")[1][4:-4], A.resample(old, rate).mean(1).astype(float))
for kind, make, count in (("Swing", swing, 3), ("Cut", cut, 4), ("Cob", cob, 3)):
    for k in range(count):
        x, peak = make(k)
        x = A.fade_out(np.asarray(x, np.float64), R, 25.0)
        x[:48] *= np.linspace(0, 1, 48)
        x *= 10 ** (peak / 20) / np.abs(x).max()
        name = "SW_Sickle_%s_%d" % (kind, k + 1)
        A.write_wav(os.path.join(OUT, name + ".wav"), x[:, None])
        report(name, x)
