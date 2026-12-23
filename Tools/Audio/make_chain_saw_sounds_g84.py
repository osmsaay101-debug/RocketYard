# G-84: motor, chain and cut of the battery-driven chainsaw, synthesised (no recordings, nothing downloaded).
#
#   "<Blender>/5.3/python/bin/python.exe" -I Tools/Audio/make_chain_saw_sounds_g84.py
#
# Output (SourceArt/Audio/Player): 48 kHz, 16-bit, mono
#   SFX_ChainSaw_Free_Loop   the electric motor howls, the steel chain rattles round the bar; no seam, the game pulls its pitch down under load
#   SFX_ChainSaw_Cut_Loop    teeth rip fresh wood: rasp, growl of the trunk, splinters crack at odd moments; no seam, laid over the free loop
#   SFX_ChainSaw_Start       switch, the chain jerks twice, the motor runs up; ends at the free loop's pitch and loudness
#   SFX_ChainSaw_Stop        runs down, the chain clatters to a stand
# Heard for minutes: no single tone sticks out between 2.5 and 5 kHz, as loud as the soil vacuum of G-83.
import math
import os
import sys

import numpy as np

sys.dont_write_bytecode = True
HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import g07_audiolib as A  # noqa: E402

R, TAU = A.RATE, 2 * math.pi
OUT = os.path.normpath(os.path.join(HERE, "..", "..", "SourceArt", "Audio", "Player"))
LOOP, TURNS, ROUNDS, LINKS = 2.0, 232, 18, 26      # 116 turns of the motor a second; the chain goes round 9 times a second, 26 links
BASE = TURNS / LOOP
CUT_TIME = 2.4
STEEL = ((640, 0.9, 0.0075), (1010, 1.0, 0.0060), (1530, 0.62, 0.0042), (2120, 0.30, 0.0028))     # how a link rings on the bar: Hz, loudness, seconds
rng = np.random.default_rng(84)


def band(x, lo, hi, slope=4):
    """Round band filter in the spectrum: what goes in as a loop comes out as a loop"""
    f = np.fft.rfftfreq(len(x), 1 / R)
    return np.fft.irfft(np.fft.rfft(x) * np.exp(-(lo / np.maximum(f, 1e-3)) ** 4) * np.exp(-(f / hi) ** slope), len(x))


def hiss(n, lo, hi, slope):
    x = band(rng.normal(0, 1, n), lo, hi, slope)
    return x / x.std()


def add(x, at, s, wrap):
    i = int(at) + np.arange(len(s))
    if wrap:
        np.add.at(x, i % len(x), s)
    else:
        k = (i >= 0) & (i < len(x))
        x[i[k]] += s[k]


def clink(size, dull=1.0, long=1.0):
    """one link of the chain knocks on the steel bar"""
    c = np.arange(int(0.045 * long * R)) / R
    s = 0.55 * rng.normal(0, 1, len(c)) * np.exp(-c / 0.0011)
    for f, a, d in STEEL:
        s += a * rng.uniform(0.5, 1.2) * np.sin(TAU * f * dull * rng.uniform(0.86, 1.15) * c + rng.uniform(0, TAU)) * np.exp(-c / (d * long))
    return size * s * np.clip(c / 0.0004, 0, 1)


# how loud each link knocks: the same pattern every time the chain comes round, one stiff link that is heard
WEAR = rng.uniform(0.45, 1.0, LINKS)
WEAR[[4, 5]], WEAR[17] = (2.4, 1.6), 1.8


def saw(n, speed, power, rattle, wrap):
    """speed: against full speed; power: loudness of the motor; rattle: loudness of the chain; each for every sample"""
    turn = np.cumsum(speed) * BASE / R                                                     # turns since the start
    turn -= turn[0]
    ph = TAU * turn
    # the winding's growl: the low part a chainsaw has in every ear
    x = np.zeros(n)
    for k, a in enumerate((0.50, 0.62, 0.40, 0.46, 0.22, 0.26, 0.12, 0.13, 0.08, 0.06), 1):
        x += a * np.sin(k * ph + 1.7 * k * k)
    # the gears' howl, seven teeth: a tone with a rough edge, not a whistle
    wob = 0.9 * np.sin(ph * 7 / TURNS) + 0.7 * np.sin(ph * 13 / TURNS + 1.0)               # it wanders: no whistle that stands still
    shake = 1 + 0.30 * np.sin(ph + 0.4) + 0.16 * np.sin(2 * ph + 2.0) + 0.10 * np.sin(ph / 2)
    x += speed ** 1.5 * shake * (0.60 * np.sin(7 * ph + wob) + 0.24 * np.sin(14 * ph + 1.1) + 0.08 * np.sin(21 * ph + 0.3) + 0.26 * np.sin(8 * ph + 0.9) + 0.22 * np.sin(6 * ph + 2.2))
    x *= power
    # cooling air through the housing
    x += 0.30 * power * speed ** 1.8 * hiss(n, 420, 2300, 1.6) * (1 + 0.25 * np.sin(ph))
    # the chain: each link that leaves the drive wheel knocks, and the whole of it slides on the bar
    links = turn * ROUNDS * LINKS / TURNS
    for k in range(int(links[-1]) + 1):
        at = np.searchsorted(links, k + rng.normal(0, 0.16))
        if at < n and rattle[at] > 0.001:
            v = speed[at]
            add(x, at, clink(0.95 * rattle[at] * WEAR[k % LINKS] * rng.uniform(0.7, 1.25), 0.86 + 0.14 * v, 1.0 + 0.8 * max(0, 1 - v)), wrap)
    flap = np.repeat(1.0, n) + 0.42 * np.sin(TAU * links / LINKS) + 0.18 * np.sin(2 * TAU * links / LINKS + 1.3)     # the slack runs round with it
    x += 0.24 * rattle * speed ** 1.4 * flap * hiss(n, 900, 3100, 1.8)
    return x


def sway(n, turns):
    """The speed is never quite even: a whole number of waves in a loop"""
    a = TAU * np.arange(n) / n
    s = 1 + 0.0075 * np.sin(turns[0] * a) + 0.0050 * np.sin(turns[1] * a + 1.0) + 0.0040 * np.sin(turns[2] * a + 2.1)
    return s / s.mean()


def warm(x):
    return 2 * np.tanh(0.22 * band(x, 70, 3700, 2.0))


def free_loop():
    n = int(LOOP * R)
    return warm(saw(n, sway(n, (1, 3, 11)), np.ones(n), np.ones(n), True))


def cut_loop():
    n = int(CUT_TIME * R)
    a = TAU * np.arange(n) / n

    def slow(lo, hi):                                                                      # a wandering hand, spread 1
        s = band(rng.normal(0, 1, n), lo, hi)
        return s / s.std()
    # each cutter tears a chip: a row of rough strokes, 96 a second, no two alike
    strokes = np.zeros(n)
    for k in range(int(96 * CUT_TIME)):
        c = np.arange(int(rng.uniform(0.006, 0.013) * R))
        add(strokes, (k + rng.normal(0, 0.14)) * R / 96, rng.uniform(0.45, 1.25) * np.sin(math.pi * (c + 1) / (len(c) + 1)) ** 0.7, True)
    bite = np.clip(1 + 0.20 * slow(1.0, 7) + 0.10 * slow(8, 26), 0.45, 1.7)
    x = 1.00 * bite * (0.28 + strokes) * hiss(n, 330, 2300, 1.5)                           # the rasp
    x += 0.36 * bite * (0.45 + strokes) * hiss(n, 1300, 3300, 2.2)                         # its bright edge
    # the trunk sings along, low
    drum = np.zeros(n)
    for f, w, g in ((92, 0.16, 1.0), (148, 0.14, 0.95), (236, 0.12, 0.8), (388, 0.10, 0.55)):
        drum += g * hiss(n, f * (1 - w), f * (1 + w), 8)
    x += 0.52 * bite * (0.6 + 0.5 * strokes) * drum
    x += 0.26 * np.sin(96 * CUT_TIME * a + 0.5 * np.sin(3 * a)) * bite + 0.16 * np.sin(192 * CUT_TIME * a + 1.0 + 0.8 * np.sin(5 * a)) * bite
    # splinters: sharp snaps at odd moments, often two or three together, each with a dull knock of the wood behind it
    at = 0.0
    while at < CUT_TIME - 0.04:
        at += rng.exponential(0.075) + 0.018
        size = rng.uniform(0.6, 1.0) if rng.random() < 0.7 else rng.uniform(1.3, 2.1)
        for q in range(int(rng.integers(1, 4))):
            c = np.arange(int(0.05 * R)) / R
            f = rng.uniform(760, 1750)
            s = 0.8 * rng.normal(0, 1, len(c)) * np.exp(-c / 0.0009) + np.sin(TAU * f * c) * np.exp(-c / 0.0026) + 0.7 * np.sin(TAU * f * 0.43 * c + 0.6) * np.exp(-c / 0.0070)
            s += 0.55 * np.sin(TAU * rng.uniform(170, 290) * c) * np.exp(-c / 0.012)
            add(x, (at + q * rng.uniform(0.006, 0.016)) * R, 2.6 * size * 0.72 ** q * s * np.clip(c / 0.0003, 0, 1), True)
    return 2 * np.tanh(0.20 * band(x, 62, 3700, 2.0))


def jerk(x, at, count, size, gap):
    """the slack chain is pulled tight: a short handful of clinks"""
    for k in range(count):
        add(x, (at + gap * k * rng.uniform(0.75, 1.25)) * R, clink(size * rng.uniform(0.6, 1.0) * 0.86 ** k, 0.9, 1.9), False)


def switch(x, at, size):
    for d, f, a in ((0.0, 950, 1.0), (0.016, 640, 0.7)):                                   # down, snap
        c = np.arange(int(0.02 * R)) / R
        add(x, (at + d) * R, size * a * (np.sin(TAU * f * c) + 0.5 * np.sin(TAU * 2.2 * f * c) + 0.4 * rng.normal(0, 1, len(c))) * np.exp(-c / 0.0026), False)


def start():
    n = int(0.45 * R)
    t = np.arange(n) / R
    u = np.clip((t - 0.055) / 0.30, 0, 1)
    speed = 0.10 + 0.90 * (1 - (1 - u) ** 2.0) - 0.07 * np.exp(-((t - 0.115) / 0.016) ** 2)     # the chain's weight holds it back for a moment
    power = np.clip((t - 0.045) / 0.012, 0, 1) * (0.55 + 0.45 * u + 0.30 * np.exp(-((t - 0.09) / 0.03) ** 2))
    x = saw(n, speed, power, np.clip((t - 0.05) / 0.05, 0, 1) * (1.5 - 0.5 * u), False)
    switch(x, 0.003, 1.5)
    jerk(x, 0.048, 4, 3.0, 0.010)
    jerk(x, 0.112, 3, 2.4, 0.012)
    return warm(x) * np.clip((n - np.arange(n)) / (0.06 * R), 0, 1) ** 0.5                 # its last 60 ms cross with the loop's first


def stop():
    n = int(0.72 * R)
    t = np.arange(n) / R
    u = np.clip(t / 0.50, 0, 1)
    speed = 1.0 - 0.93 * u ** 0.72
    power = np.clip(1.0 - t / 0.40, 0, 1) ** 1.3                                           # the winding is dead, the gears still turn
    rattle = np.where(t < 0.50, 1.0 + 0.5 * u, 0.0)
    x = saw(n, speed, power, rattle, False)
    jerk(x, 0.505, 3, 2.4, 0.019)                                                          # the last links fall into the slack
    jerk(x, 0.585, 2, 1.3, 0.030)
    return warm(x) * np.clip((n - np.arange(n)) / (0.05 * R), 0, 1)


# -- numbers -----------------------------------------------------------------------------------------------------------
def weight(x):
    """Loudness as the ear weighs it (A curve), dB; padded, so a loop is measured as a loop"""
    f = np.fft.rfftfreq(len(x), 1 / R)
    f2 = np.maximum(f, 1e-3) ** 2
    a = 1.2589 * 12194 ** 2 * f2 ** 2 / ((f2 + 20.6 ** 2) * np.sqrt((f2 + 107.7 ** 2) * (f2 + 737.9 ** 2)) * (f2 + 12194 ** 2))
    return 20 * math.log10(max(1e-9, np.sqrt((np.fft.irfft(np.fft.rfft(x) * a, len(x)) ** 2).mean())))


def rms(x):
    return 20 * math.log10(max(1e-9, np.sqrt((x ** 2).mean())))


BANDS = (0, 125, 250, 500, 1000, 1500, 2500, 5000, 24000)


def report(name, x, loop):
    f = np.fft.rfftfreq(len(x), 1 / R)
    p = np.abs(np.fft.rfft(x)) ** 2
    m = np.abs(np.fft.rfft(x * np.hanning(len(x))))
    sharp = (m / (np.convolve(m, np.ones(201) / 201, "same") + 1e-9))[(f > 2500) & (f < 5000)].max()
    s = "[G84] %-26s %.2f s, peak %.1f dB, rms %.1f, A %.1f, centroid %4.0f Hz, 2.5-5 kHz: sharpest tone x%.1f; bands %s" % (
        name, len(x) / R, A.peak_db(x), rms(x), weight(x), (f * p).sum() / p.sum(), sharp,
        " ".join("%.1f" % (10 * math.log10(p[(f >= a) & (f < b)].sum() / p.sum() + 1e-9)) for a, b in zip(BANDS, BANDS[1:])))
    if loop:
        d = np.abs(np.diff(np.concatenate([x, x[:1]])))
        s += "; seam step %.4f (usual %.4f, largest %.4f), ends %.1f / %.1f dB" % (d[-1], d.mean(), d.max(), rms(x[:R // 5]), rms(x[-R // 5:]))
    print(s)


print("[G84] bands: share of the power in dB, borders", BANDS)
like = {k: A.read_wav(os.path.join(OUT, "SFX_SoilVacuum_%s.wav" % k))[0][:, 0].astype(float) for k in ("Motor_Loop", "Soil_Loop", "Start", "Stop")}
for k, x in like.items():
    report("(SFX_SoilVacuum_%s)" % k, x, k.endswith("Loop"))
made = {"Free_Loop": free_loop(), "Cut_Loop": cut_loop(), "Start": start(), "Stop": stop()}
gain = 10 ** ((weight(like["Motor_Loop"]) - weight(made["Free_Loop"])) / 20)
for name, x in made.items():
    x = x * (gain if name != "Cut_Loop" else 10 ** ((weight(like["Soil_Loop"]) + 1.0 - weight(x)) / 20))
    top = np.abs(x).max()
    if top > 0.7:
        print("[G84] %s: peak %.2f held at 0.7" % (name, top))
        x = 0.7 * np.tanh(x / 0.7)
    A.write_wav(os.path.join(OUT, "SFX_ChainSaw_%s.wav" % name), x[:, None])
    report("SFX_ChainSaw_" + name, x, name.endswith("Loop"))
