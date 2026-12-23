# G-09: the sounds of the games on the casino ship, synthesised (nothing downloaded).
#
#   "<Blender>/5.3/python/bin/python.exe" -I Tools/Audio/make_casino_sounds_g09.py [names]
#
# Output (SourceArt/Audio/Casino): 48 kHz, 16-bit, mono
#   SFX_Casino_Chip_01/02/03  a chip put on another        SFX_Casino_ChipsSweep  a heap of them pushed over the cloth
#   SFX_Casino_SlotLever      ratchet, spring, stop        SFX_Casino_SlotTick/SlotStop  a reel running past, a reel caught
#   SFX_Casino_WheelTick      the leather flap on a peg    SFX_Casino_BallRoll/BallDrop  the roulette ball in its track (it ends
#                                                          where ARouletteTable lets the ball come down), and against the pockets
#   SFX_Casino_Win/Jackpot    a small bell and some coins; the big bell and a trayful
import math
import os
import sys

import numpy as np

sys.dont_write_bytecode = True
HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import g07_audiolib as A  # noqa: E402
import make_card_sounds_g08 as C  # noqa: E402

R = A.RATE
OUT = os.path.join(C.AUDIO, "Casino")
tick, thump, slide, mix, unit, biquad, curve, finish = C.tick, C.thump, C.slide, C.mix, C.unit, C.biquad, C.curve, C.finish


def ring(rng, partials, dur, strike=.0005):
    """something hard that is struck. partials: (Hz, seconds to fade, how loud)"""
    k = np.arange(int(dur * R)) / R
    s = sum(g * np.sin(2 * math.pi * f * k + rng.uniform(0, 6.28)) * np.exp(-k / t) for f, t, g in partials)
    return unit(s * np.minimum(k / strike, 1) * np.minimum((dur - k) / .004, 1))


def clay(rng, pitch=1.0):
    """one chip on another: dry and high, over at once"""
    p = pitch * rng.uniform(.95, 1.05)
    return mix(.07, [(ring(rng, [(2350 * p, .010, 1), (3620 * p, .008, .8), (5150 * p, .006, .5), (7300 * p, .004, .3)], .06), .7, 0), (tick(rng, 1500 * p, 7000 * p, 1.8, 12), .6, 0)])


def coin(rng, pitch=1.0):
    """a coin in a tin tray"""
    p = pitch * rng.uniform(.88, 1.14)
    bell = ring(rng, [(3150 * p, .085, 1), (4870 * p, .070, .75), (6420 * p, .050, .5), (8900 * p, .030, .3)], .30)
    return mix(.32, [(bell, .7, 0), (tick(rng, 1800, 7500, 2.2, 12), .5, 0), (thump(rng, 320, 9), .25, 0)])


def coins(rng, start, end, num, loud=.5):
    out = []
    for t in np.sort(start + (end - start) * rng.beta(1.3, 1.6, num)):
        out.append((coin(rng), loud * rng.uniform(.45, 1.0), float(t)))
    return out


def chip(seed, pitch):
    rng = np.random.default_rng(seed)
    return finish(mix(.20, [(clay(rng, pitch), 1.0, .002), (thump(rng, 230, 9), .35, .002), (clay(rng, pitch * 1.06), .38, .031 + rng.uniform(0, .010)), (clay(rng, pitch * 1.1), .16, .056 + rng.uniform(0, .010))]), -8.0, 30)


def sweep():
    rng = np.random.default_rng(909)
    layers = [(slide(rng, .42, [(0, .2), (.3, .9), (.7, 1), (1, 0)], [(0, 1500), (.5, 2300), (1, 1500)], .6, 90), .40, 0)]
    t = .02
    while t < .46:
        layers.append((clay(rng, rng.uniform(.85, 1.2)), rng.uniform(.25, .8) * math.sin(math.pi * min(t / .46, 1)) + .08, t))
        t += rng.uniform(.012, .042)
    return finish(np.tanh(1.5 * unit(mix(.58, layers))), -8.0, 45)


def metal(rng, hz, tau, dur):
    return ring(rng, [(hz, tau, 1), (hz * 1.52, tau * .8, .7), (hz * 2.31, tau * .6, .5), (hz * 3.87, tau * .4, .3)], dur)


def lever():
    rng = np.random.default_rng(77)
    layers = []
    for i in range(6):                                                                      # the ratchet, faster and faster
        t = .012 + .165 * (i / 6) ** .85
        layers += [(tick(rng, 900 + 90 * i, 5200, 3.0, 14), .45 + .06 * i, t), (metal(rng, 1250 + 60 * i, .010, .05), .20, t)]
    layers += [(thump(rng, 120, 26), .95, .195), (tick(rng, 420, 3000, 8, 16), .70, .195), (metal(rng, 610, .035, .16), .26, .196)]           # the stop
    k = np.arange(int(.42 * R)) / R                                                         # the spring takes it back
    twang = np.sin(2 * math.pi * np.cumsum(178 + 70 * k) / R) * (1 + .6 * np.sin(2 * math.pi * 31 * k)) * np.exp(-k / .11) * np.minimum(k / .01, 1)
    layers += [(unit(twang), .17, .30), (slide(rng, .36, [(0, .2), (.5, 1), (1, .1)], [(0, 1500), (1, 2600)], .8, 130), .10, .31), (thump(rng, 170, 14), .40, .80), (tick(rng, 700, 3500, 4, 12), .30, .80)]
    return finish(mix(1.0, layers), -6.0, 60)


def slot_tick():
    rng = np.random.default_rng(12)
    return finish(mix(.05, [(tick(rng, 1300, 5200, 1.9, 12), 1, .001), (metal(rng, 2100, .005, .03), .25, .001)]), -10.0, 12)


def slot_stop():
    rng = np.random.default_rng(13)
    return finish(mix(.24, [(thump(rng, 135, 22), 1, .001), (tick(rng, 550, 3800, 6, 18), .8, .001), (metal(rng, 840, .026, .12), .30, .002), (tick(rng, 900, 4500, 3, 12), .22, .042)]), -7.0, 45)


def wheel_tick():
    rng = np.random.default_rng(14)
    return finish(mix(.10, [(tick(rng, 750, 3900, 3.8, 16), 1, .001), (thump(rng, 260, 10), .55, .001), (metal(rng, 1750, .012, .05), .16, .002)]), -8.0, 20)


def ball_roll():
    """the ball on polished wood: rough noise that beats once a round; 8 rounds, slower and slower (Pow 1.8), it leaves the track at 0.74 of 6 s"""
    rng = np.random.default_rng(15)
    whole, dur = 6.0, 6.0 * .74 + .18
    n = int(dur * R)
    k = np.arange(n) / R
    left = np.clip(1 - k / whole, 0, 1)
    speed = left ** .8
    phase = 2 * math.pi * 8 * (1 - left ** 1.8)
    x = rng.normal(0, 1, n)
    low, high = biquad(x, "bp", 420, 1.1), biquad(x, "bp", 1500, .9)
    grain = np.interp(k * R, np.arange(0, n + 260, 260), rng.random(n // 260 + 2) ** 1.5)       # the grain of the wood
    beat = 1 + .32 * np.sin(phase) + .14 * np.sin(2 * phase + 1)
    s = (low / low.std() * (.55 + .3 * (1 - speed)) + high / high.std() * .5 * speed) * (.55 + .8 * grain) * beat * (.35 + .65 * speed)
    s *= np.minimum(k / .06, 1) * np.minimum((dur - k) / .22, 1)
    push = mix(dur, [(tick(rng, 900, 4200, 4, 14), 1, .004), (thump(rng, 210, 12), .6, .004)])
    return finish(unit(s) + .35 * push, -10.0, 60)


def ball_drop():
    rng = np.random.default_rng(16)
    return finish(mix(.16, [(ring(rng, [(1980, .016, 1), (3300, .012, .7), (5230, .008, .5)], .09), .75, .001), (tick(rng, 1000, 6000, 3.0, 16), .8, .001), (thump(rng, 300, 10), .4, .001)]), -7.0, 30)


def bell(rng, hz, tau, dur):
    return ring(rng, [(hz, tau, 1), (hz * 2.0, tau * .7, .45), (hz * 2.76, tau * .5, .5), (hz * 5.4, tau * .22, .25), (hz * 8.9, tau * .1, .12)], dur, .001)


def win():
    rng = np.random.default_rng(17)
    layers = [(bell(rng, hz, .28, .9), .55, .02 + .11 * i) for i, hz in enumerate((1046.5, 1318.5, 1568.0))]
    return finish(np.tanh(1.2 * unit(mix(1.55, layers + coins(rng, .25, 1.15, 11, .42)))), -7.0, 120)


def jackpot():
    rng = np.random.default_rng(18)
    layers, t = [], .01
    while t < 2.35:                                                                         # the electric bell on top of the machine
        layers.append((bell(rng, 1480, .16, .5), .34 * rng.uniform(.85, 1.1), t))
        t += .062
    layers += [(bell(rng, hz, .4, 1.1), .40, .05 + .16 * i) for i, hz in enumerate((784, 988, 1175, 1568, 1976))]
    return finish(np.tanh(1.5 * unit(mix(3.6, layers + coins(rng, .35, 3.1, 46, .45)))), -5.0, 250)


SOUNDS = {
    "SFX_Casino_Chip_01": lambda: chip(1, 1.0), "SFX_Casino_Chip_02": lambda: chip(2, .93), "SFX_Casino_Chip_03": lambda: chip(3, 1.08),
    "SFX_Casino_ChipsSweep": sweep, "SFX_Casino_SlotLever": lever, "SFX_Casino_SlotTick": slot_tick, "SFX_Casino_SlotStop": slot_stop,
    "SFX_Casino_WheelTick": wheel_tick, "SFX_Casino_BallRoll": ball_roll, "SFX_Casino_BallDrop": ball_drop, "SFX_Casino_Win": win, "SFX_Casino_Jackpot": jackpot,
}


if __name__ == "__main__":
    os.makedirs(OUT, exist_ok=True)
    for name, make in SOUNDS.items():
        if len(sys.argv) > 1 and not any(a in name for a in sys.argv[1:]):
            continue
        m = np.asarray(make(), np.float32)
        A.write_wav(os.path.join(OUT, name + ".wav"), m)
        C.report(name, m)
