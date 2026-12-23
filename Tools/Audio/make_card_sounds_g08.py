# G-08: the sounds of the card game, synthesised (nothing downloaded; only the wood of the table under the big slap is a recording that is already in the project).
#
#   "<Blender>/5.3/python/bin/python.exe" -I Tools/Audio/make_card_sounds_g08.py [names]
#
# Output (SourceArt/Audio/Cards): 48 kHz, 16-bit, mono
#   SFX_Card_Play_01/02/03   a card snapped down onto the felt
#   SFX_Card_Deal_01/02      a card sliding off the deck
#   SFX_Card_Shuffle         riffle, bridge, the deck squared on the table
#   SFX_Card_Take            the pile swept together
#   SFX_Card_Pisti           a flat hand with the card hard on the wooden table
# A card has no tone of its own: every tick is a bundle of many short, badly tuned rings; every slide is rough noise.
import math
import os
import sys

import numpy as np

sys.dont_write_bytecode = True
HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import g07_audiolib as A  # noqa: E402

R = A.RATE
AUDIO = os.path.normpath(os.path.join(HERE, "..", "..", "SourceArt", "Audio"))
OUT = os.path.join(AUDIO, "Cards")


def biquad(x, kind, hz, q=0.707):
    w = 2 * math.pi * hz / R
    al, c = math.sin(w) / (2 * q), math.cos(w)
    b = {"lp": [(1 - c) / 2, 1 - c, (1 - c) / 2], "hp": [(1 + c) / 2, -(1 + c), (1 + c) / 2], "bp": [al, 0.0, -al]}[kind]
    b0, b1, b2, a1, a2 = [v / (1 + al) for v in (*b, -2 * c, 1 - al)]
    y, x1, x2, y1, y2 = np.zeros(len(x)), 0.0, 0.0, 0.0, 0.0
    for i, v in enumerate(np.asarray(x, np.float64).tolist()):
        o = b0 * v + b1 * x1 + b2 * x2 - a1 * y1 - a2 * y2
        x2, x1, y2, y1 = x1, v, y1, o
        y[i] = o
    return y


def unit(x):
    return x / max(np.abs(x).max(), 1e-9)


def mix(dur, layers):
    """layers: (signal, gain, start s)"""
    out = np.zeros(int(dur * R))
    for s, g, at in layers:
        o = int(max(at, 0) * R)
        n = min(len(s), len(out) - o)
        if n > 0:
            out[o:o + n] += s[:n] * g
    return out


def curve(points, n):
    p = np.array(points, float)
    return np.interp(np.linspace(0, 1, n), p[:, 0], p[:, 1])


def tick(rng, lo, hi, tau_ms, n=16, attack_ms=0.12):
    """stiff paper hitting something: many rings spread over lo..hi Hz, the high ones die first"""
    k = np.arange(int(tau_ms * 9e-3 * R)) / R
    f = np.exp(rng.uniform(math.log(lo), math.log(hi), n))
    s = sum(rng.uniform(.4, 1) * (lo / v) ** .35 * np.sin(2 * math.pi * v * k + rng.uniform(0, 6.28)) * np.exp(-k * 1000 / (tau_ms * (lo / v) ** .45 * rng.uniform(.7, 1.3))) for v in f)
    s += rng.normal(0, .9, len(k)) * np.exp(-k * 1000 / (tau_ms * .22))                    # the crack itself
    return unit(s * np.minimum(k / (attack_ms * 1e-3), 1))


def thump(rng, hz, tau_ms, soft=1.0):
    """felt or palm: low, no ring"""
    k = np.arange(int(tau_ms * 8e-3 * R)) / R
    f = hz * (1 + .7 * np.exp(-k / .006))
    s = np.sin(2 * math.pi * np.cumsum(f) / R) * np.exp(-k * 1000 / tau_ms) * np.minimum(k / (.0012 * soft), 1)
    return unit(s + .35 * unit(biquad(rng.normal(0, 1, len(k)), "lp", hz * 3)) * np.exp(-k * 1000 / (tau_ms * .7)))


def slide(rng, dur, env, tone, rough=0.5, grain=170):
    """paper drawn over cloth or paper. tone: (0..1, Hz) = how bright it is on the way; rough: how much it catches on the threads"""
    n = int(dur * R)
    x = rng.normal(0, 1, n)
    low, high = biquad(biquad(x, "bp", 1500, .7), "hp", 500), biquad(biquad(x, "bp", 5200, .6), "hp", 2200)
    b = np.clip((np.log2(curve(tone, n)) - math.log2(1500)) / math.log2(5200 / 1500), 0, 1)
    s = low / low.std() * np.sqrt(1 - b) + high / high.std() * np.sqrt(b)
    step = max(int(R / grain), 2)
    k = np.arange(0, n + step, step)
    catch = np.interp(np.arange(n), k, rng.random(len(k)) ** 1.6)
    return unit(biquad(s * (1 - rough + rough * 1.6 * catch) * curve(env, n), "lp", 7000))          # no hiss above that: paper is dull


def wood(rel, cut_hz, ratio, dur):
    x, r = A.read_wav(os.path.join(AUDIO, "Player", "Footsteps", rel))
    m = A.resample(x.mean(axis=1)[:, None], int(r * ratio), R)[:, 0].astype(np.float64)
    m = A.trim_head(m.astype(np.float32)).astype(np.float64)[:int(dur * R)]
    m[-200:] *= np.linspace(1, 0, 200)
    return unit(biquad(m, "lp", cut_hz))


def finish(m, peak, fade_ms):
    m = biquad(m, "hp", 55)
    m = A.fade_in(np.asarray(m, np.float32).copy(), ms=.4)
    m = A.trim_tail(m, rel_db=-56.0, fade_ms=fade_ms)
    return A.normalize(m, peak)


def play(seed, pitch, late):
    rng = np.random.default_rng(seed)
    hit = .022 + late
    return finish(mix(.17, [
        (slide(rng, .030 + late, [(0, .15), (.7, .8), (1, 1)], [(0, 2400), (1, 4200)], .3), .10, 0),                      # the air and the edge arriving
        (tick(rng, 700 * pitch, 5200 * pitch, 5.0, 18), 1.0, hit), (thump(rng, 165 * pitch, 13), .42, hit + .0004),
        (tick(rng, 1500 * pitch, 6800 * pitch, 2.4, 12), .30, hit + .011 + rng.uniform(0, .004)),                          # the far end comes down after it
        (slide(rng, .055, [(0, 1), (.3, .5), (1, 0)], [(0, 3400), (1, 1900)], .5), .09, hit + .012)]), -9.0, 25)


def deal(seed, pitch):
    rng = np.random.default_rng(seed)
    d = .125 + rng.uniform(0, .015)
    return finish(mix(.24, [
        (slide(rng, d, [(0, .12), (.25, .5), (.75, 1), (.93, .8), (1, 0)], [(0, 1500 * pitch), (.7, 2700 * pitch), (1, 3600 * pitch)], .55, 210), .62, 0),
        (tick(rng, 1300 * pitch, 6000 * pitch, 2.8, 14), .75, d - .006),                                                   # it springs off the edge of the deck
        (tick(rng, 900 * pitch, 3800 * pitch, 3.0, 12), .25, d + .010), (slide(rng, .07, [(0, .8), (.4, .35), (1, 0)], [(0, 3200), (1, 2000)], .4), .16, d)]), -9.0, 30)


def shuffle():
    rng = np.random.default_rng(812)
    layers, t = [], .003
    for i in range(52):                                                                    # riffle: the two halves run off the thumbs
        u = i / 51
        p = rng.uniform(.85, 1.2) * (1 + .15 * u)
        layers.append((tick(rng, 1000 * p, 5600 * p, 1.7 + .8 * rng.random(), 9), (.34 + .3 * math.sin(math.pi * min(u * 1.15, 1))) * rng.uniform(.6, 1.1), t))
        t += .0175 * (1 - .52 * u) * rng.uniform(.65, 1.4)
    layers.append((slide(rng, t, [(0, .2), (.5, .8), (.9, 1), (1, .2)], [(0, 2600), (1, 3800)], .8, 95), .11, 0))
    layers += [(tick(rng, 700, 3200, 5, 14), .5, t + .012), (thump(rng, 190, 14), .3, t + .012)]
    b = t + .115                                                                           # bridge: bent up, then they fall into each other
    layers.append((slide(rng, .10, [(0, .1), (.6, 1), (1, .2)], [(0, 1700), (1, 2600)], .5), .10, b - .09))
    s, n = b, 46
    for i in range(n):
        u = i / (n - 1)
        p = (1.25 - .45 * u) * rng.uniform(.9, 1.12)
        layers.append((tick(rng, 900 * p, 4600 * p, 1.5 + .9 * u, 8), (.22 + .36 * u) * rng.uniform(.7, 1.1), s))
        s += .0062 * (1 + .25 * u) * rng.uniform(.75, 1.25)
    layers.append((slide(rng, s - b, [(0, .3), (.8, 1), (1, .3)], [(0, 3600), (1, 2300)], .7, 150), .13, b))
    e = s + .035                                                                           # squared on the table, twice
    for at, g in ((e, .62), (e + .125, .48)):
        layers += [(tick(rng, 600, 3000, 5.5, 16), g, at), (thump(rng, 150, 17), g * .8, at), (tick(rng, 1300, 4500, 2.2, 10), g * .35, at + .009)]
    layers.append((slide(rng, .09, [(0, .3), (.5, 1), (1, 0)], [(0, 2200), (1, 3000)], .6), .12, e + .03))
    return finish(np.tanh(2.2 * unit(mix(e + .25, layers))), -9.0, 50)


def take():
    rng = np.random.default_rng(57)
    layers = [(slide(rng, .36, [(0, .25), (.2, .8), (.55, 1), (.85, .75), (1, 0)], [(0, 1500), (.5, 2200), (1, 1600)], .7, 75), .60, 0),
              (slide(rng, .30, [(0, 0), (.4, .7), (.8, 1), (1, 0)], [(0, 2600), (1, 3800)], .8, 140), .22, .05)]
    t = .03
    while t < .32:                                                                         # the cards bump into each other on the way
        p = rng.uniform(.8, 1.3)
        layers.append((tick(rng, 1000 * p, 5000 * p, 2.2, 10), rng.uniform(.16, .42) * (.6 + t), t))
        t += rng.uniform(.016, .046)
    layers += [(tick(rng, 650, 3600, 4.8, 16), .85, .345), (thump(rng, 170, 16), .6, .345), (tick(rng, 1200, 4800, 2.4, 10), .3, .362)]
    return finish(np.tanh(1.6 * unit(mix(.47, layers))), -9.0, 45)


def pisti():
    rng = np.random.default_rng(1001)
    n = int(.60 * R)
    k = np.arange(n) / R
    crack = biquad(biquad(rng.normal(0, 1, n), "hp", 700), "lp", 5200) * np.exp(-k / .0055)          # skin on wood: a dry burst ...
    whap = biquad(biquad(rng.normal(0, 1, n), "bp", 420, .8), "lp", 1500) * np.exp(-k / .016)        # ... and the air pressed out under the palm
    modes = ((96, .9, .095), (143, 1.0, .110), (212, .8, .092), (301, .62, .072), (418, .5, .058), (577, .34, .042), (790, .22, .028), (1130, .13, .017), (1610, .08, .011))
    top = sum(g * np.sin(2 * math.pi * f * k * (1 + .012 * np.exp(-k / .02)) + rng.uniform(0, 6.28)) * np.exp(-k / t) for f, g, t in modes)     # the table top, soon over
    dry = mix(.60, [(unit(crack), .95, .002), (unit(whap), .85, .0025), (unit(top), .62, .003), (wood("SFX_Step_Wood_01.wav", 1400, .9, .3), .55, .002), (thump(rng, 78, 34), .55, .002),
                    (tick(rng, 900, 6500, 5.5, 20), .75, 0), (tick(rng, 1400, 5200, 2.6, 12), .16, .019),
                    (wood("SFX_Step_Wood_04.wav", 900, 1.25, .2), .13, .088), (tick(rng, 350, 1500, 9, 12), .05, .094), (tick(rng, 420, 1700, 8, 12), .03, .141)])     # the legs and what stands on it jump a little
    room = dry.copy()
    for ms, g in ((13.1, .10), (19.7, .085), (27.9, .07), (41.3, .05), (58.9, .035), (83.0, .022)):  # the walls of the dormitory
        d = int(ms * 1e-3 * R)
        room[d:] += biquad(dry, "lp", 2600)[:-d] * g
    return finish(np.tanh(1.5 * unit(room)), -3.0, 120)


SOUNDS = {
    "SFX_Card_Play_01": lambda: play(11, 1.0, 0), "SFX_Card_Play_02": lambda: play(23, .90, .004), "SFX_Card_Play_03": lambda: play(37, 1.12, .002),
    "SFX_Card_Deal_01": lambda: deal(41, 1.0), "SFX_Card_Deal_02": lambda: deal(53, 1.14),
    "SFX_Card_Shuffle": shuffle, "SFX_Card_Take": take, "SFX_Card_Pisti": pisti,
}


def report(name, m):
    S, f = np.abs(np.fft.rfft(m)) ** 2, np.fft.rfftfreq(len(m), 1 / R)
    top = S.max() / S.sum() * 100                                                          # one line of the spectrum with a big share = a beep
    print("%-18s %.2f s  peak %.1f dB  rms %.1f dB  silence before %.1f ms  middle %d Hz  strongest line %.1f %% at %d Hz  last sample %.5f" % (
        name, len(m) / R, A.peak_db(m), 20 * np.log10(np.sqrt((m ** 2).mean())), A.head_silence_ms(m), (S * f).sum() / S.sum(), top, f[S.argmax()], abs(m[-1])))


if __name__ == "__main__":
    os.makedirs(OUT, exist_ok=True)
    for name, make in SOUNDS.items():
        if len(sys.argv) > 1 and not any(a in name for a in sys.argv[1:]):
            continue
        m = np.asarray(make(), np.float32)
        A.write_wav(os.path.join(OUT, name + ".wav"), m)
        report(name, m)
