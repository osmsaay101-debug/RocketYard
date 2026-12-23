# G-83: motor and soil of the hand-held soil vacuum, synthesised (no recordings, nothing downloaded).
#
#   "<Blender>/5.3/python/bin/python.exe" -I Tools/Audio/make_soil_vacuum_sounds_g83.py
#
# Output (SourceArt/Audio/Player): 48 kHz, 16-bit, mono
#   SFX_SoilVacuum_Motor_Loop  a little scrap motor that has too much to do, its fan and the air; no seam, the game bends its pitch 0.6 .. 1.15
#   SFX_SoilVacuum_Soil_Loop   earth and small stones in the ribbed hose and against the jar; no seam, laid over the motor while soil flows
#   SFX_SoilVacuum_Start       switch, two coughs, run-up; ends at the loop's pitch and loudness
#   SFX_SoilVacuum_Stop        run-down, the last strokes flutter one by one
# Heard for minutes: soft above 3 kHz, no steady tone above 1.5 kHz.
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
LOOP, STROKES, BLADES = 2.5, 140, 7                # 56 strokes a second at full speed, the fan's blades pass 392 times
BASE = STROKES / LOOP
LOUDER = 6.0                                        # dB over the tuktuk's engine loop, to the ear: at a volume of 0.5 the two are equal
rng = np.random.default_rng(83)


def band(x, lo, hi, slope=4):
    """Round band filter in the spectrum: what goes in as a loop comes out as a loop"""
    f = np.fft.rfftfreq(len(x), 1 / R)
    return np.fft.irfft(np.fft.rfft(x) * np.exp(-(lo / np.maximum(f, 1e-3)) ** 4) * np.exp(-(f / hi) ** slope), len(x))


def air(n):
    """Rushing air: a warm hill of noise around 500 Hz that falls away early"""
    x = band(rng.normal(0, 1, n), 210, 1500, 1.6)
    return x / x.std()


def add(x, at, s, wrap):
    i = int(at) + np.arange(len(s))
    if wrap:
        np.add.at(x, i % len(x), s)
    else:
        k = (i >= 0) & (i < len(x))
        x[i[k]] += s[k]


def motor(n, speed, power, wrap):
    """speed: turns against full speed for each sample; power: loudness of the strokes for each sample"""
    t = np.arange(n) / R
    turn = np.cumsum(speed) * BASE / R                                                     # strokes since the start
    turn -= turn[0]
    x = np.zeros(n)
    for k in range(int(turn[-1]) + 1):
        at = np.searchsorted(turn, k + rng.normal(0, 0.035))
        if at >= n:
            continue
        v, p = speed[at], power[at]
        s = np.arange(int(0.07 * R)) / R
        loud = p * (1 + rng.normal(0, 0.10)) * (0.72 if k % 2 else 1.0)                     # every second stroke is weak: it hobbles
        pop = np.sin(TAU * 118 * (s + 0.004 * (1 - np.exp(-s / 0.008)))) * np.exp(-s / 0.013)     # the tin silencer
        pop += 0.42 * np.sin(TAU * 236 * s + 0.7) * np.exp(-s / 0.010) + 0.24 * np.sin(TAU * 505 * s) * np.exp(-s / 0.005)
        pop += 0.20 * rng.normal(0, 1, len(s)) * np.exp(-s / 0.004)
        pop *= np.clip(s / 0.0012, 0, 1)
        add(x, at, loud * pop, wrap)
        if k % 4 == 1:                                                                     # a loose screw in the sheet metal
            c = np.arange(int(0.012 * R)) / R
            add(x, at + 0.4 * R / BASE / max(v, 0.2), p * rng.uniform(0.02, 0.09) * np.sin(TAU * rng.uniform(1150, 1700) * c) * np.exp(-c / 0.0018), wrap)
    ph = TAU * turn
    vib = 1 + 0.35 * np.sin(ph / 2 + 0.6)                                                  # the bent fan sings louder on one side
    fan = np.sin(BLADES * ph) + 0.30 * np.sin(2 * BLADES * ph + 1.1) + 0.30 * np.sin((BLADES - 1) * ph + 0.4) + 0.16 * np.sin((BLADES + 2) * ph)
    x += 0.17 * speed ** 1.6 * vib * fan
    blow = air(n)
    x += 0.24 * speed ** 1.8 * blow * (1 + 0.22 * np.sin(ph) + 0.10 * np.sin(BLADES * ph))
    return x


def labour(n, turns):
    """The motor strains: its speed sways a little, a whole number of times in a loop"""
    a = TAU * np.arange(n) / n
    return 1 + 0.020 * np.sin(turns[0] * a) + 0.011 * np.sin(turns[1] * a + 1.0) + 0.006 * np.sin(turns[2] * a + 2.1)


def warm(x):
    return np.tanh(1.15 * band(x, 55, 3000, 2.2))


def motor_loop():
    n = int(LOOP * R)
    s = labour(n, (2, 5, 13))
    return warm(motor(n, s / s.mean(), np.ones(n), True))


def start():
    n = int(0.52 * R)
    t = np.arange(n) / R
    u = np.clip((t - 0.13) / 0.30, 0, 1)
    speed = 0.16 + 0.84 * (1 - (1 - u) ** 2.2) + 0.05 * np.sin(TAU * 7 * t) * (1 - u)
    power = np.clip((t - 0.045) / 0.01, 0, 1) * (1.25 - 0.25 * u)
    power *= 1 - 0.75 * np.exp(-((t - 0.125) / 0.022) ** 2)                                # it chokes once and catches again
    x = motor(n, speed, power, False)
    for at, f, a in ((0.002, 900, 0.55), (0.019, 620, 0.40)):                              # the trigger lever's switch: down, snap
        c = np.arange(int(0.02 * R)) / R
        add(x, at * R, a * (np.sin(TAU * f * c) + 0.5 * np.sin(TAU * 2.3 * f * c) + 0.35 * rng.normal(0, 1, len(c))) * np.exp(-c / 0.0028), False)
    return warm(x) * np.clip((n - np.arange(n)) / (0.06 * R), 0, 1) ** 0.5                 # its last 60 ms cross with the loop's first


def stop():
    n = int(0.85 * R)
    t = np.arange(n) / R
    u = np.clip(t / 0.66, 0, 1)
    speed = 1.0 - 0.87 * u ** 0.85
    power = np.where(t < 0.75, 1.0 - 0.35 * u, 0.0)
    x = motor(n, speed, power, False)
    c = np.arange(int(0.16 * R)) / R                                                       # a sigh out of the silencer
    add(x, 0.655 * R, 0.55 * band(rng.normal(0, 1, len(c)), 160, 900, 2) * np.clip(c / 0.02, 0, 1) * np.exp(-c / 0.045), False)
    return warm(x) * np.clip((n - np.arange(n)) / (0.05 * R), 0, 1)


def soil_loop():
    n = 3 * R
    x = np.zeros(n)

    def grain(at, f, size, decay, noise):
        c = np.arange(int(min(decay * 7, 0.09) * R)) / R
        s = np.sin(TAU * f * c + rng.uniform(0, TAU)) + 0.45 * np.sin(TAU * f * 1.73 * c) + noise * rng.normal(0, 1, len(c))
        add(x, at * R, size * s * np.exp(-c / decay) * np.clip(c / 0.0005, 0, 1), True)
    for i in range(300):                                                                   # crumbs against the rubber
        grain((i + rng.uniform(-0.5, 0.5)) / 100, rng.uniform(320, 1050), 0.10 + 0.22 * rng.random() ** 3, rng.uniform(0.0025, 0.006), 0.7)
    for i in range(36):                                                                    # clods: dull knocks
        grain((i + rng.uniform(-0.45, 0.45)) / 12, rng.uniform(150, 270), rng.uniform(0.28, 0.46), rng.uniform(0.010, 0.017), 0.25)
    for i in range(24):                                                                    # small stones in the glass jar, muffled by the soil in it
        grain((i + rng.uniform(-0.45, 0.45)) / 8, rng.uniform(1300, 2300), rng.uniform(0.05, 0.12), rng.uniform(0.004, 0.009), 0.1)
    for i in range(15):                                                                    # a stone runs along the ribs: a short purr
        at, rate, ribs = (i + rng.uniform(-0.4, 0.4)) / 5, rng.uniform(85, 150), int(rng.integers(7, 15))
        f, size = rng.uniform(420, 760), rng.uniform(0.16, 0.28)
        for k in range(ribs):
            grain(at + (k + rng.normal(0, 0.06)) / (rate * (1 + 0.02 * k)), f * (1 + 0.012 * k), size * math.sin(math.pi * (k + 0.7) / (ribs + 0.6)), 0.0035, 0.5)
    slide = band(rng.normal(0, 1, n), 380, 1700, 1.8)
    sway = band(rng.normal(0, 1, n), 1.0, 16)
    x += 0.13 * slide / slide.std() * np.clip(1 + 0.35 * sway / sway.std(), 0.2, 2)
    return np.tanh(1.3 * band(x, 110, 3400, 2.2))


def weight(x):
    """Loudness as the ear weighs it (A curve), dB; padded, so a loop is measured as a loop"""
    f = np.fft.rfftfreq(len(x), 1 / R)
    f2 = np.maximum(f, 1e-3) ** 2
    a = 1.2589 * 12194 ** 2 * f2 ** 2 / ((f2 + 20.6 ** 2) * np.sqrt((f2 + 107.7 ** 2) * (f2 + 737.9 ** 2)) * (f2 + 12194 ** 2))
    return 20 * math.log10(max(1e-9, np.sqrt((np.fft.irfft(np.fft.rfft(x) * a, len(x)) ** 2).mean())))


def rms(x):
    return 20 * math.log10(max(1e-9, np.sqrt((x ** 2).mean())))


def report(name, x, loop):
    f = np.fft.rfftfreq(len(x), 1 / R)
    p = np.abs(np.fft.rfft(x)) ** 2
    hi, m = f > 1500, np.fft.rfft(x * np.hanning(len(x)))
    around = np.convolve(np.abs(m), np.ones(201) / 201, "same") + 1e-9
    s = "[G83] %-26s %.2f s, peak %.1f dB, rms %.1f, A %.1f, centroid %4.0f Hz, over 3 kHz %.2f %%, sharpest tone over 1.5 kHz x%.1f" % (
        name, len(x) / R, A.peak_db(x), rms(x), weight(x), (f * p).sum() / p.sum(), 100 * p[f > 3000].sum() / p.sum(), (np.abs(m) / around)[hi].max())
    if loop:
        d = np.abs(np.diff(np.concatenate([x, x[:1]])))
        s += "; seam step %.4f (usual %.4f, largest %.4f), ends %.1f / %.1f dB" % (d[-1], d.mean(), d.max(), rms(x[:R // 5]), rms(x[-R // 5:]))
    print(s)


tuktuk = A.read_wav(os.path.join(AUDIO, "Environment", "SFX_Tuktuk_Engine_Loop.wav"))[0][:, 0].astype(float)
report("(SFX_Tuktuk_Engine_Loop)", tuktuk, True)
made = {"Motor_Loop": motor_loop(), "Soil_Loop": soil_loop(), "Start": start(), "Stop": stop()}
gain = 10 ** ((weight(tuktuk) + LOUDER - weight(made["Motor_Loop"])) / 20)
for name, x in made.items():
    x = x * (gain if name != "Soil_Loop" else 10 ** ((weight(tuktuk) + LOUDER - 1.5 - weight(x)) / 20))
    top = np.abs(x).max()
    if top > 0.7:
        print("[G83] %s: peak %.2f held at 0.7" % (name, top))
        x = 0.7 * np.tanh(x / 0.7)
    A.write_wav(os.path.join(OUT, "SFX_SoilVacuum_%s.wav" % name), x[:, None])
    report("SFX_SoilVacuum_" + name, x, name.endswith("Loop"))
