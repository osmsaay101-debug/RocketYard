# G-179: the referee's whistle.
#
#   "<Blender>/5.3/python/bin/python.exe" -I Tools/Audio/make_sports_sounds_g179.py
#   (plain numpy only; all synthesised, no recordings)
#
# Output (SourceArt/Audio/Sports): 48 kHz, 16-bit, mono, peak -6 dBFS, ends in silence.
#   SFX_Ref_Whistle_Short   0.35 s  one short blow
#   SFX_Ref_Whistle_Long    1.10 s  a long blow, the pea flutters in it
import math
import os
import sys

import numpy as np

sys.dont_write_bytecode = True
HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import g07_audiolib as A  # noqa: E402
import make_dorm_sounds_g47 as D  # noqa: E402
from make_dorm_sounds_g47 import R, biquad, curve, unit, wander  # noqa: E402

OUT = os.path.join(D.SRC, "Sports")


def whistle(dur, pea, seed):
    """pea: how deep the pea's flutter goes (0..1). It covers the window some 30 times a second: the tone sinks and gets softer each time."""
    rng, n = np.random.default_rng(seed), int(dur * R)
    k = np.arange(n) / R
    blow = curve([(0, 0), (0.012 / dur, .75), (0.05 / dur, 1), (1 - 0.10 / dur, .92), (1 - 0.035 / dur, .30), (1 - 0.004 / dur, 0), (1, 0)], n)      # the breath: a hard tongue, then it runs out
    rate = (27 + 9 * np.clip(k / 0.16, 0, 1) + wander(rng, n, 2400, 1.8)[:n]) * (0.55 + 0.45 * blow)
    turn = np.cumsum(rate) / R + 0.30
    flap = 0.5 - 0.5 * np.cos(2 * math.pi * turn)
    flap = flap ** 1.6 * np.clip(k / 0.05, 0, 1) * pea                                              # 1 = the pea is in the window
    pitch = 2780 * (0.93 + 0.07 * np.minimum(blow * 1.2, 1)) * (1 - 0.055 * flap) + wander(rng, n, 480, 9)
    out = np.zeros(n)
    for ratio, gain in ((1, 1.0), (1.113, .50), (2.0, .20), (2.226, .10), (3.0, .07)):                # two tones that rub against each other, as the two halves of the chamber give them
        out += gain * np.sin(2 * math.pi * np.cumsum(pitch * ratio) / R + rng.uniform(0, 6.28))
    out *= blow ** 1.4 * (1 - 0.72 * flap)
    air = rng.normal(0, 1, n)
    hiss = unit(biquad(biquad(air, "bp", 3300, 1.6), "hp", 1500)) * 0.30 + unit(biquad(air, "bp", 7000, .8)) * 0.10
    out = out / 1.6 + hiss * blow * (0.55 + 0.6 * flap)
    out = np.tanh(1.25 * out)                                                                        # tin, blown hard
    return A.normalize(np.asarray(biquad(out, "hp", 400), np.float32), D.PEAK)


SOUNDS = {
    "SFX_Ref_Whistle_Short": lambda: whistle(0.35, 0.70, 1),
    "SFX_Ref_Whistle_Long": lambda: whistle(1.10, 1.0, 2),
}


def report(name, m):
    S, f = np.abs(np.fft.rfft(m * np.hanning(len(m)))) ** 2, np.fft.rfftfreq(len(m), 1 / R)
    w = int(.004 * R)
    env = np.sqrt((m[:len(m) // w * w].reshape(-1, w) ** 2).mean(1))
    mid = env[int(.25 * len(env)):int(.75 * len(env))]
    F = np.abs(np.fft.rfft((mid - mid.mean()) * np.hanning(len(mid)), 4096))
    print("%-22s %.3f s  peak %.1f  rms %.1f dBFS  loudest tone %d Hz  flutter %.0f Hz, softest/loudest %.2f  head %.1f ms  dc %.5f  last %.5f  rms per 50 ms %s" % (
        name, len(m) / R, A.peak_db(m), 20 * np.log10(np.sqrt((m ** 2).mean())), f[S.argmax()], np.fft.rfftfreq(4096, .004)[F.argmax()], mid.min() / mid.max(), A.head_silence_ms(m), m.mean(), abs(m[-1]),
        [round(float(np.sqrt((x ** 2).mean())), 2) for x in np.array_split(m, max(1, len(m) // 2400))]))


if __name__ == "__main__":
    os.makedirs(OUT, exist_ok=True)
    for name, make in SOUNDS.items():
        m = make()
        A.write_wav(os.path.join(OUT, name + ".wav"), m)
        report(name, m)
