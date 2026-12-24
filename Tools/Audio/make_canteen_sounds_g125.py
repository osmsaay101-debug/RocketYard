"""
G-125 / G-126: the canteen's roller shutter, its keeper's grunts and everything a smoker does; made here with numpy, no recordings.
-> SourceArt/Audio/Canteen, 48 kHz 16 bit mono. Tools/UE5/import_canteen_sounds_g125.py takes them in.

  SFX_Shutter_Run       loop of 2 s, its hands pull twice in it: thirteen slats run through the rails, the chain ticks over its wheel
  SFX_Shutter_Stop      the bar hits the counter, the slats settle              SFX_Shutter_Lock      the padlock snaps and falls against the bar
  SFX_Keeper_Mm_01, 02  a big man, mouth shut: "hm!" and "mm-hm"                SFX_Keeper_No         clicks his tongue, then a falling hum
  SFX_Smoke_Pack        the lid, the foil, a cigarette slides out (free at 0.45 s)
  SFX_Lighter_Open, _Close, _Strike_01, _02       the lid of a storm lighter; wheel, sparks, the flame catches
  SFX_Smoke_Draw        loop of 1.5 s: air through the filter, the tobacco crackles
  SFX_Smoke_Blow_01, 02, SFX_Smoke_Cough_01 .. 03 (one, two, three bursts), SFX_Smoke_Flick, SFX_Smoke_Out

Loops are written into a ring, filters and rooms run over its end into its beginning. Every sound is brought to a loudness of its own (LOUD:
the loudest 50 ms, K weighted), set beside the sounds the game has: a gulp of the club is at -10, a footstep on wood -12, an okey tile -24.

"C:/Program Files/Blender Foundation/Blender 5.3/5.3/python/bin/python.exe" -I Tools/Audio/make_canteen_sounds_g125.py [names] [--check] [--pictures=folder]
"""
import os
import sys

import numpy as np

ROOT = os.path.abspath(os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", ".."))
sys.dont_write_bytecode = True
sys.path[:0] = [os.path.join(ROOT, "Tools", "Audio"), os.path.join(ROOT, "Tools", "Blender")]
import g07_audiolib as A  # noqa: E402
import generate_club_sounds_g100 as C  # noqa: E402

C.OUT = OUT = os.path.join(ROOT, "SourceArt", "Audio", "Canteen")            # its check() and picture() read from there
SR, TAU = C.SR, C.TAU
filt, biquad, modes, burst, crowd, curve, ramp, db = C.filt, C.biquad, C.modes, C.burst, C.crowd, C.curve, C.ramp, C.db
C.FORMANTS.update({"m": (235, 980, 2150, 3100), "A": (690, 1150, 2500, 3400), "O": (560, 960, 2450, 3300), "h": (430, 1150, 2350, 3300)})

LOOPS = ("SFX_Shutter_Run", "SFX_Smoke_Draw")
LOUD = {"SFX_Shutter_Run": -15.0, "SFX_Shutter_Stop": -10.5, "SFX_Shutter_Lock": -17.5, "SFX_Keeper_Mm_01": -15.0, "SFX_Keeper_Mm_02": -15.0, "SFX_Keeper_No": -15.0,
        "SFX_Smoke_Pack": -20.0, "SFX_Lighter_Open": -18.0, "SFX_Lighter_Strike_01": -17.5, "SFX_Lighter_Strike_02": -17.5, "SFX_Lighter_Close": -17.0, "SFX_Smoke_Draw": -21.0,
        "SFX_Smoke_Blow_01": -18.0, "SFX_Smoke_Blow_02": -18.0, "SFX_Smoke_Cough_01": -13.0, "SFX_Smoke_Cough_02": -13.0, "SFX_Smoke_Cough_03": -13.0, "SFX_Smoke_Flick": -22.0,
        "SFX_Smoke_Out": -25.0}
K = [([1.53512485958697, -2.69169618940638, 1.19839281085285], [1, -1.69065929318241, .73248077421585]), ([1, -2, 1], [1, -1.99004745483398, .99007225036621])]


def loudest(x, ms, loop=False):
    """LUFS of the loudest `ms` of it (BS.1770 weighting)"""
    y = filt(x, *K, loop=loop) ** 2
    n = int(SR * ms / 1000)
    y = np.concatenate([y, y[:n]] if loop else [y, np.zeros(n)])
    c = np.concatenate([[0], np.cumsum(y)])
    return -.691 + 10 * np.log10((c[n:] - c[:-n]).max() / n + 1e-12)


def finish(name, x, dur=None, wet=.08, size=.3, first=.0008, out=.05):
    """room, ends without a click, loudness. The tops are rounded where they would stand over -3 dB"""
    loop = name in LOOPS
    if not loop:
        n = int(round(dur * SR))
        x = np.pad(x, (0, max(0, n - len(x))))[:n]
    x = C.room(x, size, wet, 5, loop) if wet else x
    x = filt(x, biquad("high", 38), loop=loop)
    x = x - x.mean() if loop else x * ramp(len(x), first * SR, out * SR)
    top = db(-3.0)
    y, g = x, 1.0
    for _ in range(12):                                                       # rounding makes it softer: look for the gain that ends at the wanted loudness
        y = x * g
        a = np.abs(y)
        y = np.sign(y) * np.where(a > top * .6, top * (.6 + .4 * np.tanh((a / top - .6) / .4)), a)
        g *= db(np.clip(LOUD[name] - loudest(y, 50, loop), -30, 30))
    return y


class Ring:
    def __init__(self, seconds):
        self.x = np.zeros(int(round(seconds * SR)))

    def put(self, s, at, gain=1.0):
        i = np.arange(int(round(at * SR)), int(round(at * SR)) + len(s)) % len(self.x)
        np.add.at(self.x, i, s * gain)


def tail(s, a=6, b=400):
    return s * ramp(len(s), a, b)


# ---- the shutter
SLAT = np.array([205, 318, 512, 845, 1290, 1910, 2760, 3980, 5600])


def slat(r, weight=1.0):
    """a strip of thin steel knocks in its rail, once on each side"""
    out = []
    for side in range(2):
        f = SLAT * (1 + .035 * r.normal(size=9)) * (1.0 if side else 1.04)
        s = modes(f, np.array([.35, .7, 1, .95, .8, .62, .45, .28, .16]) * r.uniform(.6, 1.2, 9), np.array([.12, .11, .10, .085, .07, .055, .042, .03, .022]) * r.uniform(.8, 1.25), .16, .04, .006, r)
        s[:480] += burst(r, .01, .004, biquad("high", 1500), biquad("low", 9000)) * 1.4
        at = side * r.uniform(.004, .019)
        out.append((at, tail(s), weight * r.uniform(.75, 1)))
        if r.random() < .7:                                                   # it bounces once
            out.append((at + r.uniform(.022, .045), tail(s * 1.0), weight * r.uniform(.15, .32)))
    return crowd(int(.24 * SR), out)


def link(r):
    f = np.array([2650, 3870, 5230, 7100, 9300]) * (1 + .05 * r.normal(size=5))
    s = modes(f, [.7, 1, .8, .5, .3], [.045, .04, .03, .022, .015], .07, rng=r) + modes([960 * (1 + .05 * r.normal())], [.35], [.03], .07)
    s[:144] += burst(r, .003, .0015, biquad("high", 3000)) * .8
    return tail(s, 5, 300)


def shutter_run(r):
    dur, n = 2.0, int(2.0 * SR)
    t = np.arange(n) / SR
    pull = lambda u: 1 + .42 * np.sin(TAU * u - 1.2) + .12 * np.sin(TAU * 2 * u)        # hand over hand: once a second it runs faster
    way = np.concatenate([[0], np.cumsum(pull(t))]) / SR                       # = 2 at the end: a whole number of slats goes through
    when = lambda k, count: np.interp(k * 2.0 / count, way, np.arange(n + 1) / SR)
    metal, chain = Ring(dur), Ring(dur)
    for k in range(13):
        at = when(k + .5, 13)
        metal.put(slat(r), at + r.normal(0, .006), .55 + .45 * pull(at))
    for k in range(26):
        at = when(k + .2, 26)
        chain.put(link(r), at + r.normal(0, .004), r.uniform(.5, 1) * (1.0 if k % 2 else .7))
    w = lambda: r.normal(size=n)
    flutter = filt(w(), biquad("band", 34, .8), loop=True)
    flutter = np.clip(1 + .55 * flutter / flutter.std(), .1, 3)
    rub = filt(w(), biquad("band", 1700, .5), biquad("high", 600), biquad("low", 6000), loop=True) * flutter * pull(t) ** 1.6
    drum = filt(w(), biquad("band", 128, 1.1), loop=True) * pull(t)             # the roll in its box
    norm = lambda x, d: x / np.sqrt((x ** 2).mean()) * db(d)
    x = norm(metal.x, 0) + norm(chain.x, -11) + norm(rub, -11) + norm(drum, -13)
    return finish("SFX_Shutter_Run", x, wet=.16, size=.35)


def shutter_stop(r):
    f = np.array([66, 104, 163, 241, 352, 497, 720, 1040, 1480, 2230, 3400, 4900])
    bang = modes(f * (1 + .01 * r.normal(size=12)), [.9, 1, .9, .8, .75, .7, .6, .5, .42, .3, .2, .12], [.30, .30, .27, .25, .22, .20, .17, .15, .12, .09, .07, .05], .55, .25, .012, r)
    bang += np.pad(burst(r, .06, .022, biquad("low", 6500), biquad("high", 180)), (0, len(bang) - int(.06 * SR))) * 2.4
    out = [(.004, bang, 1.0)]
    t, gap, g = .048, .050, .50
    while t < .40 and g > .02:                                                 # the slats fall into one another, faster and softer
        out.append((t, slat(r), g))
        t += gap * r.uniform(.8, 1.2)
        gap *= .86
        g *= .74
    out += [(at, link(r), v) for at, v in ((.07, .30), (.13, .34), (.21, .26), (.31, .18), (.44, .10))]
    return finish("SFX_Shutter_Stop", crowd(int(.8 * SR), out), .8, .14, .4, out=.12)


def shutter_lock(r):
    snap = modes([1580, 2570, 3890, 5730, 7900], [.9, 1, .8, .45, .25], [.06, .05, .04, .028, .02], .12, .02, .004, r) + modes([430, 760], [.7, .5], [.045, .035], .12)
    snap[:240] += burst(r, .005, .002, biquad("high", 1500)) * 1.6
    rub = filt(r.normal(size=int(.05 * SR)), biquad("band", 3200, .9)) * curve([(0, 0), (.02, 1), (.045, .7), (.05, 0)], int(.05 * SR))
    body = modes([510, 905, 1460, 2380, 3700], [.8, 1, .7, .4, .2], [.07, .06, .05, .04, .03], .14, rng=r)
    return finish("SFX_Shutter_Lock", crowd(int(.42 * SR), [(.002, rub, .35), (.050, tail(snap), 1), (.145, tail(body), .42), (.150, slat(r), .16), (.196, tail(body), .16)]), .42, .10, .3, out=.08)


# ---- the keeper
def chest(x):
    """what a big man's chest and a shut mouth leave of it"""
    return filt(x, biquad("peak", 150, .9, 2), biquad("peak", 820, 1.6, -7), biquad("peak", 1250, .8, 7), biquad("peak", 2300, .9, 7))      # its hum has to be heard on small speakers too


def mm(r, dur, pitch, loud, vowels=None, slope=1.05, breath=.05, rough=.10):
    return chest(C.voice(dur, pitch, vowels or [(0, "m"), (dur, "m")], loud, r, .92, breath, .007, rough, 3400, slope))


def keeper_mm(r, k):
    if k == 1:                                                                 # hm!
        s = mm(r, .40, [(0, 96), (.10, 131), (.20, 122), (.40, 97)], [(0, 0), (.030, .8), (.10, 1), (.24, .75), (.40, 0)])
        h = filt(r.normal(size=int(.09 * SR)), biquad("band", 1100, .7), biquad("low", 2600)) * curve([(0, 0), (.03, 1), (.09, 0)], int(.09 * SR))
        return finish("SFX_Keeper_Mm_01", crowd(int(.52 * SR), [(0, h, .10), (.035, s, 1)]), .52, .10, .3, .004, .06)
    a = mm(r, .20, [(0, 104), (.06, 101), (.20, 92)], [(0, 0), (.025, .8), (.10, .8), (.20, 0)])
    b = mm(r, .36, [(0, 101), (.13, 138), (.24, 133), (.36, 112)], [(0, 0), (.035, .8), (.12, 1), (.24, .7), (.36, 0)])
    h = filt(r.normal(size=int(.09 * SR)), biquad("band", 900, .7), biquad("low", 2400)) * curve([(0, 0), (.04, 1), (.09, 0)], int(.09 * SR))
    return finish("SFX_Keeper_Mm_02", crowd(int(.70 * SR), [(.005, a, .85), (.185, h, .12), (.235, b, 1)]), .70, .10, .3, .004, .07)


def keeper_no(r):
    click = modes([1450, 2300, 3300], [1, .7, .35], [.018, .014, .010], .04, .20, .003, r) + np.pad(burst(r, .012, .005, biquad("band", 2300, .8)), (0, int(.04 * SR) - int(.012 * SR))) * 1.6
    s = mm(r, .62, [(0, 121), (.08, 126), (.30, 101), (.62, 73)], [(0, 0), (.04, .9), (.18, 1), (.42, .6), (.62, 0)], [(0, "h"), (.10, "O"), (.20, "m"), (.62, "m")], 1.0, .07, .22)
    sigh = filt(r.normal(size=int(.34 * SR)), biquad("band", 760, .6), biquad("low", 2200)) * curve([(0, 0), (.10, 1), (.34, 0)], int(.34 * SR))
    return finish("SFX_Keeper_No", crowd(int(1.05 * SR), [(.004, tail(click, 4, 200), .34), (.17, s, 1), (.66, sigh, .10)]), 1.05, .10, .3, .001, .08)


# ---- pack and lighter
def pack(r):
    n = int(.68 * SR)
    lid = modes([232, 395, 640], [1, .7, .4], [.05, .04, .03], .10, .1, .006, r) * .8 + burst(r, .10, .020, biquad("band", 1500, .6), biquad("high", 500)) * 1.6
    grain = lambda dens, lo, env: filt(np.convolve((r.random(n) < dens * env) * r.normal(size=n), np.exp(-np.arange(70) / 11.0), "same"), biquad("high", lo), biquad("low", 10500))
    foil = grain(.012, 2600, curve([(0, 0), (.13, 0), (.17, 1), (.26, .7), (.33, 0), (.68, 0)], n))
    env = curve([(0, 0), (.29, 0), (.33, .8), (.41, 1), (.455, .35), (.47, 0), (.68, 0)], n)
    lift = curve([(0, 0), (.29, 0), (.45, 1), (.68, 1)], n)
    w = r.normal(size=n)
    slide = (filt(w, biquad("band", 1900, 1.0)) * (1 - lift) + filt(w, biquad("band", 3500, 1.0)) * lift) * env * .9 + grain(.02, 1800, env) * .5
    pop = modes([540, 1180, 1900], [1, .6, .4], [.016, .012, .01], .04, rng=r)
    return finish("SFX_Smoke_Pack", crowd(n, [(.040, tail(lid, 6, 500), 1.0), (0, foil, .85), (0, slide, .9), (.452, tail(pop, 5, 200), .30)]), .68, .05, .25, .002, .08)


def lid(r, f, amps, life, thump):
    s = modes(np.r_[f, f[:3] * 1.007] * (1 + .006 * r.normal()), np.r_[amps, amps[:3] * .6], np.r_[life, life[:3]], .30, rng=r)
    s += modes(thump, [.8, .5], [.030, .022], .30, .1, .004)
    s[:192] += burst(r, .004, .0018, biquad("high", 2000)) * 1.5
    return tail(s, 4, 800)


def lighter_open(r):
    cam = modes([1350, 2900, 4700], [1, .8, .5], [.012, .010, .008], .03, rng=r)
    ring = lid(r, np.array([2480., 3710, 5240, 7350, 9900]), np.array([.8, 1, .8, .5, .3]), np.array([.17, .15, .11, .07, .05]), [720, 1190])
    return finish("SFX_Lighter_Open", crowd(int(.34 * SR), [(.003, tail(cam, 4, 100), .6), (.032, ring, 1), (.071, ring, .13)]), .34, .06, .25, .0006, .09)


def lighter_close(r):
    clap = lid(r, np.array([1920., 2870, 4310, 6480, 8800]), np.array([.9, 1, .7, .4, .2]), np.array([.075, .065, .05, .035, .025]), [410, 735])
    return finish("SFX_Lighter_Close", crowd(int(.26 * SR), [(.003, clap, 1), (.027, clap, .22)]), .26, .06, .25, .0006, .08)


def strike(r, k):
    n = int(.95 * SR)
    t = np.arange(n) / SR
    out = []
    at, turn, teeth = .012, (.060, .078)[k - 1], (34, 38)[k - 1]
    for i in range(teeth):                                                     # the toothed wheel over the flint: every tooth a scratch, slower at the end
        u = i / teeth
        s = burst(r, .006, .0028, biquad("band", 3400 + 900 * r.normal(), .9), biquad("high", 900))
        out.append((at + turn * u ** .85, s, (.45 + .55 * np.sin(np.pi * min(1, u * 1.15 + .1))) * r.uniform(.5, 1)))
    out.append((at + turn, tail(modes([880, 1720, 2950], [.6, .5, .3], [.014, .010, .008], .03, rng=r), 4, 100), .7))
    spark = (r.random(n) < .010 * np.exp(-np.maximum(t - at - turn * .4, 0) / .035) * (t > at + turn * .4)) * r.uniform(.3, 1, n) * r.choice([-1, 1], n)
    x = crowd(n, out) + filt(np.convolve(spark, np.exp(-np.arange(50) / 8.0), "same"), biquad("high", 3800)) * .5
    u = np.maximum(t - at - turn - .012, 0)                                    # the gas catches: a soft woof, then the flame flutters
    woof = np.clip(u / .022, 0, 1) * np.exp(-np.maximum(u - .022, 0) / (.075, .095)[k - 1])
    w = r.normal(size=n)
    x += filt(w, biquad("low", 420), biquad("high", 90)) * woof * 2.1 + filt(w, biquad("band", 900, .6)) * woof * .55
    lick = filt(r.normal(size=n), biquad("band", 13, .7))
    lick = np.clip(.6 + .5 * lick / lick.std(), 0, 2)
    x += (filt(w, biquad("band", 380, .7)) * .42 + filt(w, biquad("high", 2200), biquad("low", 7000)) * .07) * lick * np.clip(u / .08, 0, 1) * curve([(0, 1), (.55, .8), (.95, 0)], n)
    return finish("SFX_Lighter_Strike_%02d" % k, x, .95, .04, .25, .001, .25)


# ---- the smoker
def draw(r):
    n = int(1.5 * SR)
    t = np.arange(n) / SR
    w = r.normal(size=n)
    sway = 1 + .10 * np.sin(TAU * t / 1.5 + .7) + .06 * np.sin(TAU * 3 * t / 1.5)
    air = filt(w, biquad("band", 1750, .7), biquad("high", 500), loop=True) + .55 * filt(w, biquad("band", 4300, .8), loop=True) + .16 * filt(w, biquad("band", 2650, 7), loop=True)
    ember = Ring(1.5)
    for _ in range(64):                                                        # the finest crackle, now and then a crumb that bursts
        big = r.random() < .16
        s = burst(r, .010, r.uniform(.0025, .006) if big else r.uniform(.0008, .002), biquad("band", r.uniform(2300, 4200) if big else r.uniform(4500, 8500), 1.2), biquad("high", 1500))
        ember.put(tail(s, 3, 60), r.uniform(0, 1.5), (1.1 if big else .8) * r.uniform(.4, 1))
    norm = lambda x, d: x / np.sqrt((x ** 2).mean()) * db(d)
    return finish("SFX_Smoke_Draw", norm(air * sway, 0) + norm(np.tanh(ember.x / ember.x.std() / 5) * 5, -11), wet=0)


def blow(r, k):
    n = int(1.1 * SR)
    t = np.arange(n) / SR
    env = curve([(0, 0), (.05, .7), (.16, 1), (.45, .85), (.75, .48), (.95, .16), (1.1, 0)], n) if k == 1 else curve([(0, 0), (.022, .95), (.08, .6), (.24, 1), (.55, .72), (.85, .28), (1.1, 0)], n)
    w = r.normal(size=n)
    lips = lambda f, g: sum(v * filt(w, biquad("band", q, 1.3)) for q, v in zip(f, g))
    near, far = lips((470, 980, 2500, 5200), (1, .85, .42, .30)), lips((380, 760, 2100, 3600), (1, .6, .18, .08))        # the lips open, the breath gets weak
    s = np.clip(t / 1.0, 0, 1) ** .8
    x = (near * (1 - s) + far * s) * env
    shake = filt(r.normal(size=n), biquad("band", 17 if k == 1 else 24, .7))
    x *= np.clip(1 + (.16 if k == 1 else .26) * shake / shake.std(), .2, 2)
    if k == 2:                                                                 # it starts with a "pf"
        x += np.pad(burst(r, .07, .030, biquad("band", 620, .7), attack=.004), (0, n - int(.07 * SR))) * .9
    return finish("SFX_Smoke_Blow_%02d" % k, x, 1.1, .06, .3, .004, .12)


def hack(r, pitch, vowel, d, noise=1.0, squeak=0.0, choke=0.0):
    """one burst of a cough: the throat bursts open, air and a torn voice rush out"""
    n = int((d + .04) * SR)
    t = np.arange(n) / SR
    F = np.array(C.FORMANTS[vowel])
    blast = sum(g * filt(r.normal(size=n), biquad("band", f, q)) for f, g, q in zip(F * .96, (1, .9, .7, .5), (2.0, 2.4, 2.8, 2.8))) + .22 * filt(r.normal(size=n), biquad("high", 3200))
    blast *= np.clip(t / .0025, 0, 1) * (np.exp(-t / .030) + .34 * np.exp(-t / (d * .42))) * np.clip((n / SR - t) / .03, 0, 1)
    p = [(0, pitch * 1.45), (.035, pitch * 1.2), (d * .55, pitch), (d, pitch * (.72 + squeak))]
    v = C.voice(d, p, [(0, vowel), (d * .6, vowel), (d, "h")], [(0, 0), (.014, .55), (.04, 1), (d * .5, .62), (d, 0)], r, .96, .10, .035, .62, 4600, .95)
    v /= np.abs(v).max()
    x = blast / np.abs(blast).max() * noise
    x[:len(v)] += v * .85
    thump = modes([96, 150], [1, .5], [.07, .05], .12, .5, .02)
    x[:len(thump)] += thump[:n] * .35
    if choke:                                                                  # it sticks in the throat first
        c = C.voice(choke, [(0, pitch * .8), (choke, pitch * 1.25)], [(0, "u"), (choke, "@")], [(0, 0), (.02, .5), (choke * .8, .8), (choke, 0)], r, .9, .04, .05, .8, 2600, 1.5)
        x = crowd(n + int((choke + .035) * SR), [(0, c / np.abs(c).max(), .30), (choke + .030, x, 1)])
    return x


def gasp(r, d, f=1500):
    """air drawn in through a narrow throat"""
    n = int(d * SR)
    w = r.normal(size=n)
    u = np.linspace(0, 1, n)
    return (filt(w, biquad("band", f, 1.6)) * (1 - u) + filt(w, biquad("band", f * 1.5, 1.6)) * u) * np.sin(np.pi * u ** .8) ** 1.5


def cough(r, k):
    if k == 1:
        parts, dur = [(.0, hack(r, 128, "A", .24, 1.0, choke=.13), 1.0), (.50, gasp(r, .20), .10)], .78
    elif k == 2:
        parts, dur = [(.0, hack(r, 142, "O", .16, 1.0), .82), (.27, hack(r, 118, "A", .27, 1.05), 1.0), (.66, gasp(r, .24, 1300), .12)], .98
    else:                                                                      # the third one is only a squeak
        parts, dur = [(.0, hack(r, 136, "A", .15), .85), (.215, hack(r, 122, "O", .17, 1.05), 1.0), (.50, gasp(r, .16, 1800), .13), (.70, hack(r, 236, "e", .20, .55, .85), .62)], 1.05
    return finish("SFX_Smoke_Cough_%02d" % k, np.tanh(crowd(int(dur * SR), parts) * 1.1), dur, .12, .35, .0008, .09)


def flick(r):
    nail = modes([1240, 2210, 3650], [1, .7, .4], [.014, .010, .007], .03, .1, .003, r) + np.pad(burst(r, .008, .003, biquad("band", 2800, .8)), (0, int(.03 * SR) - int(.008 * SR))) * 1.2
    n = int(.14 * SR)
    u = np.arange(n) / n
    air = filt(r.normal(size=n), biquad("band", 1500, 1.1)) * np.sin(np.pi * u ** .6) ** 2
    return finish("SFX_Smoke_Flick", crowd(int(.20 * SR), [(.003, tail(nail, 4, 150), 1), (.018, air, .42)]), .20, .05, .2, .0006, .05)


def out(r):
    n = int(.42 * SR)
    t = np.arange(n) / SR
    tick = modes([680, 1500], [1, .6], [.012, .008], .03, rng=r)
    hiss = filt(r.normal(size=n), biquad("high", 2600), biquad("peak", 5200, .8, 5), biquad("low", 10000)) * np.clip((t - .012) / .012, 0, 1) * np.exp(-np.maximum(t - .024, 0) / .085)
    spit = (r.random(n) < .004 * np.exp(-t / .12)) * r.normal(size=n)
    return finish("SFX_Smoke_Out", crowd(n, [(.002, tail(tick, 4, 150), .5), (0, hiss, 1), (0, filt(np.convolve(spit, np.exp(-np.arange(40) / 6.0), "same"), biquad("high", 2500)), .9)]), .42, .03, .2, .0006, .12)


MAKE = {"SFX_Shutter_Run": shutter_run, "SFX_Shutter_Stop": shutter_stop, "SFX_Shutter_Lock": shutter_lock, "SFX_Keeper_No": keeper_no, "SFX_Smoke_Pack": pack, "SFX_Lighter_Open": lighter_open,
        "SFX_Lighter_Close": lighter_close, "SFX_Smoke_Draw": draw, "SFX_Smoke_Flick": flick, "SFX_Smoke_Out": out,
        **{"%s_%02d" % (n, k): (lambda r, f=f, k=k: f(r, k)) for n, f, m in (("SFX_Keeper_Mm", keeper_mm, 2), ("SFX_Lighter_Strike", strike, 2), ("SFX_Smoke_Blow", blow, 2), ("SFX_Smoke_Cough", cough, 3))
           for k in range(1, m + 1)}}


def check(name):
    x = A.to_mono(A.read_wav(os.path.join(OUT, name + ".wav"))[0])
    loop = name in LOOPS
    X = np.abs(np.fft.rfft(x)) ** 2
    f = np.fft.rfftfreq(len(x), 1 / SR)
    share = [X[(f >= a) & (f < b)].sum() / X.sum() * 100 for a, b in ((0, 120), (120, 500), (500, 2000), (2000, 6000), (6000, 24000))]
    line = "[CHECK] %-22s %5.3f s | peak %5.1f dB, loudest 50 ms %6.1f, 400 ms %6.1f (wanted %5.1f) | dc %+.4f, ends %+.4f %+.4f | %% <120 %4.1f  -500 %4.1f  -2k %4.1f  -6k %4.1f  up %4.1f" % (
        name, len(x) / SR, 20 * np.log10(np.abs(x).max()), loudest(x, 50, loop), loudest(x, 400, loop), LOUD[name], x.mean(), x[0], x[-1], *share)
    if loop:                                                                   # the step over the seam, and how it bends, beside those of the whole loop
        bend = np.abs(np.diff(np.r_[x[-2:], x], 2))
        step = np.abs(np.diff(np.r_[x[-1:], x]))
        near = lambda q, v: (q < v).mean() * 100
        e = np.sqrt((np.concatenate([x[-2400:], x[:2400]]).reshape(48, 100) ** 2).mean(1))
        line += " | seam: step %.4f (more than %.0f%% of all), bend %.4f (%.0f%%), 2 ms steps of level at most %.1f dB" % (step[0], near(step, step[0]), bend[:2].max(), near(bend, bend[:2].max()), np.abs(np.diff(20 * np.log10(e[20:28]))).max())
    print(line, flush=True)
    return x


if __name__ == "__main__":
    names = [a for a in sys.argv[1:] if not a.startswith("--")]
    folder = next((a.split("=", 1)[1] for a in sys.argv if a.startswith("--pictures=")), None)
    os.makedirs(OUT, exist_ok=True)
    for name, make in MAKE.items():
        if names and not any(n in name for n in names):
            continue
        if "--check" not in sys.argv:
            A.write_wav(os.path.join(OUT, name + ".wav"), make(C.rng_of(name)))
        x = check(name)
        if folder:
            C.picture(name, x, folder)
