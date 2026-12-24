# G-109: the sounds of the Okey table, synthesised (only the wood under the rack that tips over is a recording that is already in the project).
#
#   "<Blender>/5.3/python/bin/python.exe" -I Tools/Audio/make_okey_sounds_g109.py [names]
#
# Output (SourceArt/Audio/Okey): 48 kHz, 16-bit, mono
#   SFX_Okey_Tile_01/02/03   a tile put down on the baize over wood
#   SFX_Okey_Draw_01/02      a tile slid off a stack
#   SFX_Okey_Shuffle         all tiles stirred by hands on the table
#   SFX_Okey_Open            a row of tiles laid down one after the other and pushed together
#   SFX_Okey_Win             the rack tipped over, everything falls forward
# Melamine is small, hard and heavy: a dry click between 2 and 8 kHz that is over after a hundredth of a second, and the board of the table answers below it.
import math
import os
import sys

import numpy as np

sys.dont_write_bytecode = True
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import make_card_sounds_g08 as C  # noqa: E402
from make_card_sounds_g08 import A, R, biquad, curve, finish, mix, slide, thump, unit, wood  # noqa: E402

OUT = os.path.join(C.AUDIO, "Okey")


def click(rng, pitch=1.0, hard=1.0, ring=1.0):
    """tile against something. hard 0..1: baize ... another tile"""
    k = np.arange(int(.060 * R)) / R
    s = np.zeros(len(k))
    for f, g, tau in ((1480, .30, 8.5), (2260, .75, 9.5), (3120, 1.0, 8.5), (4050, .85, 6.4), (5380, .55 + .25 * hard, 4.2), (6900, .30 + .35 * hard, 3.0), (8800, .12 + .30 * hard, 2.0)):
        v = f * pitch * rng.uniform(.93, 1.07)
        tau *= ring * rng.uniform(.75, 1.25) * (.55 + .45 * hard)
        s += g * rng.uniform(.6, 1.0) * np.sin(2 * math.pi * v * k + rng.uniform(0, 6.28)) * np.exp(-k * 1000 / tau)
    n = rng.normal(0, 1, len(k)) * np.exp(-k * 1000 / (.35 + .5 * (1 - hard)))              # the contact itself
    s = unit(s) + .9 * unit(biquad(n, "hp", 900))
    return unit(biquad(s * np.minimum(k / 6e-5, 1), "lp", 6500 + 4500 * hard))


def board(rng, pitch=1.0, tau=15.0):
    """the table top under the cloth, hollow because of the drawer"""
    k = np.arange(int(.16 * R)) / R
    s = sum(g * np.sin(2 * math.pi * f * pitch * rng.uniform(.96, 1.04) * k + rng.uniform(-.4, .4)) * np.exp(-k * 1000 / (tau * t)) for f, g, t in ((172, 1.0, 1.25), (263, .8, 1.1), (411, .55, .8), (640, .34, .55), (930, .2, .4)))
    return unit(s * np.minimum(k / 5e-4, 1))


def scrape(rng, dur, env, tone, grain=260, rough=.6):
    """melamine sliding on melamine or cloth: smoother and brighter than paper"""
    s = slide(rng, dur, env, tone, rough, grain)
    return unit(.8 * s + .5 * unit(biquad(s, "bp", 3300, 1.1)))


def tile(seed, pitch, second):
    rng = np.random.default_rng(seed)
    at = .0015
    return finish(mix(.22, [
        (click(rng, pitch, .55), 1.0, at), (board(rng, pitch), .34, at + .0003), (thump(rng, 128 * pitch, 15), .11, at),
        (click(rng, pitch * 1.09, .45, .8), .48, at + second), (board(rng, pitch * 1.1, 9), .13, at + second),                  # one edge touches first, then it lies flat
        (scrape(rng, .035, [(0, .8), (.4, .5), (1, 0)], [(0, 2600), (1, 1800)]), .05, at + second + .004)]), -9.0, 30)


def draw(seed, pitch):
    rng = np.random.default_rng(seed)
    d = .135 + rng.uniform(0, .02)
    layers = [(scrape(rng, d, [(0, .1), (.15, .55), (.7, 1), (.92, .8), (1, 0)], [(0, 2100 * pitch), (.7, 3300 * pitch), (1, 4200 * pitch)]), .24, 0),
              (click(rng, pitch * .95, .9, .7), .22, .004), (click(rng, pitch, 1.0), .80, d - .003), (click(rng, pitch * 1.13, 1.0, .8), .30, d + .017 + rng.uniform(0, .006)), (board(rng, 1.15, 8), .16, d)]
    t = .02
    while t < d - .02:                                                                     # it catches on the edge of the one below
        layers.append((click(rng, pitch * rng.uniform(.9, 1.3), 1.0, .45), rng.uniform(.08, .20), t))
        t += rng.uniform(.012, .030)
    return finish(mix(.28, layers), -9.0, 30)


def heap(rng, layers, t0, t1, rate, gain, pitch=(.80, 1.30)):
    """many tiles knocking against each other. rate, gain: functions of 0..1"""
    t = t0
    while t < t1:
        u = (t - t0) / (t1 - t0)
        g = gain(u) * min(rng.lognormal(-.55, .75), 2.0)
        layers.append((click(rng, rng.uniform(*pitch), rng.uniform(.75, 1.0), rng.uniform(.6, 1.1)), g, t))
        if rng.random() < .22:
            layers.append((board(rng, rng.uniform(.9, 1.3), rng.uniform(6, 13)), g * .55, t))
        t += rng.exponential(1 / rate(u))


def shuffle():
    rng = np.random.default_rng(1092)
    dur, layers = 1.60, []
    swirl = lambda u: .52 + .48 * math.sin(2 * math.pi * (3.4 * u - .22)) ** 2                # both hands go round and round
    fade = lambda u: min(u / .06, 1) * min((1 - u) / .16, 1) ** .7
    heap(rng, layers, .004, dur - .05, lambda u: 60 + 125 * swirl(u) * max(fade(u), .15), lambda u: .42 * swirl(u) * (.25 + .75 * fade(u)))
    n = [(i / 40, swirl(i / 40) * fade(i / 40)) for i in range(41)]
    layers += [(scrape(rng, dur, n, [(0, 1500), (.5, 2300), (1, 1500)], 120, .8), .13, 0),
               (unit(biquad(rng.normal(0, 1, int(dur * R)), "bp", 330, .6) * curve(n, int(dur * R))), .16, 0)]                                 # and the table hums under it
    m = mix(dur, layers)
    return finish(np.tanh(1.5 * m / np.sort(np.abs(m))[-int(.0005 * len(m))]), -9.0, 90)


def lay_open():
    rng = np.random.default_rng(77)
    layers, t, steps = [], .004, (.112, .104, .098, .101, .092, 0)
    for i, s in enumerate(steps):
        p, g = 1.0 + .022 * i + rng.uniform(-.03, .03), rng.uniform(.72, .95)
        layers += [(click(rng, p, .6), g, t), (board(rng, p, 13), g * .36, t + .0003), (click(rng, p * 1.12, 1.0, .6), g * rng.uniform(.25, .4), t + rng.uniform(.012, .020)),     # against the one before it
                   (scrape(rng, .04, [(0, .4), (.7, 1), (1, .1)], [(0, 2000), (1, 3200)]), .05, max(t - .034, 0))]
        t += s
    e = t + .070                                                                           # the row pushed together
    layers += [(scrape(rng, .055, [(0, .2), (.7, 1), (1, 0)], [(0, 2000), (1, 3000)]), .09, e - .05), (click(rng, 1.05, 1.0), .62, e), (click(rng, 1.2, 1.0, .7), .35, e + .007), (click(rng, .93, 1.0, .7), .26, e + .013), (board(rng, 1, 12), .25, e)]
    return finish(mix(e + .11, layers), -9.0, 45)


def win():
    rng = np.random.default_rng(1010)
    layers = [(wood("SFX_Step_Wood_02.wav", 2200, 1.35, .25), .42, .0), (click(rng, .75, .7), .25, .003), (scrape(rng, .15, [(0, .2), (.8, 1), (1, .2)], [(0, 1800), (1, 3000)]), .16, .015)]
    t = .085
    for i in range(22):                                                                    # the upper row first, then the lower one
        g = rng.uniform(.55, 1.0) * (1.0 if i < 15 else .8)
        p = rng.uniform(.84, 1.18)
        layers += [(click(rng, p, rng.uniform(.55, .95)), g, t), (board(rng, p * rng.uniform(.85, 1.1), 14), g * .60, t), (click(rng, p * 1.15, 1.0, .7), g * .45, t + rng.uniform(.010, .040))]
        t += rng.uniform(.006, .024) if i != 10 else .055
    layers += [(wood("SFX_Step_Wood_03.wav", 1500, .85, .3), .75, .245), (thump(rng, 95, 28), .40, .245), (board(rng, .7, 26), .55, .247)]                               # the rack hits the table
    heap(rng, layers, t, .86, lambda u: 62 * (1 - u) ** 1.6 + 9, lambda u: .50 * (1 - u) ** 1.25 + .05)                                                                         # the last ones find their place
    m = mix(.98, layers)
    room = m.copy()
    for ms, g in ((13.1, .09), (19.7, .075), (27.9, .06), (41.3, .042), (58.9, .03)):        # the walls of the cell, as in SFX_Card_Pisti
        d = int(ms * 1e-3 * R)
        room[d:] += biquad(m, "lp", 3000)[:-d] * g
    return finish(np.tanh(1.3 * room / np.sort(np.abs(room))[-int(.0005 * len(room))]), -5.0, 110)


SOUNDS = {
    "SFX_Okey_Tile_01": lambda: tile(11, 1.0, .021), "SFX_Okey_Tile_02": lambda: tile(29, .90, .016), "SFX_Okey_Tile_03": lambda: tile(47, 1.10, .027),
    "SFX_Okey_Draw_01": lambda: draw(41, 1.0), "SFX_Okey_Draw_02": lambda: draw(58, 1.12),
    "SFX_Okey_Shuffle": shuffle, "SFX_Okey_Open": lay_open, "SFX_Okey_Win": win,
}

if __name__ == "__main__":
    os.makedirs(OUT, exist_ok=True)
    for name, make in SOUNDS.items():
        if len(sys.argv) > 1 and not any(a in name for a in sys.argv[1:]):
            continue
        m = np.asarray(make(), np.float32)
        A.write_wav(os.path.join(OUT, name + ".wav"), m)
        C.report(name, m)
