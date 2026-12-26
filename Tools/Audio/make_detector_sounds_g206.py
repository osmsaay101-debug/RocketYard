# G-206: the guard's hand detector and the cloth of the pocket.
#
#   "<Blender>/5.3/python/bin/python.exe" -I Tools/Audio/make_detector_sounds_g206.py
#   (plain numpy only; all synthesised, no recordings)
#
# Output (SourceArt/Audio/Environment): 48 kHz, 16-bit, mono, ends in silence.
#   SFX_Detector_Beep    0.08 s  one beep of a small piezo; the game plays it the faster the nearer something is
#   SFX_Detector_Caught  1.20 s  it has found something: one long tone that trembles
#   SFX_Detector_Cloth   0.38 s  a hand pushes something aside under thick cotton
import math
import os
import sys

import numpy as np

sys.dont_write_bytecode = True
HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import g07_audiolib as A  # noqa: E402
import make_dorm_sounds_g47 as D  # noqa: E402
from make_dorm_sounds_g47 import R, biquad, curve, unit  # noqa: E402

OUT = os.path.join(D.SRC, "Environment")


def piezo(phase):
    """A small disc in a plastic case: a hard wave, hardly any bottom"""
    x = np.tanh(3.2 * np.sin(phase)) + .22 * np.sin(2 * phase + .6)
    return biquad(biquad(x, "hp", 900), "lp", 7500)


def beep():
    n = int(.08 * R)
    f = curve([(0, 1960), (.10, 2060), (1, 2050)], n)
    e = curve([(0, 0), (.04, 1), (.62, .85), (.80, .10), (.96, 0), (1, 0)], n)
    return A.normalize(np.asarray(piezo(2 * math.pi * np.cumsum(f) / R) * e, np.float32), -9)


def caught():
    n = int(1.2 * R)
    k = np.arange(n) / R
    tremble = .5 + .5 * np.sign(np.sin(2 * math.pi * 17 * k))
    tremble = np.convolve(tremble, np.ones(240) / 240, "same")
    f = curve([(0, 1900), (.03, 2350), (.9, 2330), (1, 2250)], n) * (1 + .10 * tremble)
    e = curve([(0, 0), (.006, 1), (.82, .95), (.93, .10), (.98, 0), (1, 0)], n) * (.72 + .28 * tremble)
    return A.normalize(np.asarray(piezo(2 * math.pi * np.cumsum(f) / R) * e, np.float32), -5)


def cloth():
    rng, n = np.random.default_rng(206), int(.38 * R)
    air = rng.normal(0, 1, n)
    rub = unit(biquad(biquad(air, "bp", 2300, .7), "hp", 600)) + .5 * unit(biquad(air, "bp", 5200, .9))
    e = curve([(0, 0), (.10, .8), (.24, .35), (.42, 1), (.62, .45), (.80, .14), (.97, 0), (1, 0)], n)
    grain = np.convolve(rng.uniform(0, 1, n // 240 + 2).repeat(240)[:n], np.ones(160) / 160, "same")     # the threads catch
    thud = unit(biquad(rng.normal(0, 1, n), "lp", 210)) * curve([(0, 0), (.36, 0), (.42, 1), (.60, .1), (.9, 0), (1, 0)], n)
    return A.normalize(np.asarray(rub * e * (.35 + grain) + .55 * thud, np.float32), -8)


if __name__ == "__main__":
    os.makedirs(OUT, exist_ok=True)
    for name, make in {"SFX_Detector_Beep": beep, "SFX_Detector_Caught": caught, "SFX_Detector_Cloth": cloth}.items():
        m = make()
        A.write_wav(os.path.join(OUT, name + ".wav"), m)
        print("%-20s %.3f s  peak %.1f dB  rms %.3f  first %.4f  last %.5f" % (name, len(m) / R, A.peak_db(m), np.sqrt((m ** 2).mean()), abs(m[0]), abs(m[-1])))
