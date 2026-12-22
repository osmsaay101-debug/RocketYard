# G-47: the small sounds of the dorm interactions (bed, toilet bucket, sink tap, toilet paper, reading lamp).
#
#   "<Blender>/5.3/python/bin/python.exe" -I Tools/Audio/make_dorm_sounds_g47.py
#   (plain numpy only; no downloads: cut from recordings that are already in SourceArt/Audio, see CREDITS.md)
#
# Output (SourceArt/Audio/Dorm): 48 kHz, 16-bit, mono, peak -6 dBFS, under 5 ms of silence before the sound.
#   SFX_Dorm_BedCreak_01/02    springs and frame: stick-slip grains of a real lock click through metal resonances,
#                              a real metal door ring far below it, a soft body thud
#   SFX_Dorm_ToiletPlop_01/02  a real small splash + rising bubble tone + the ring of a tin bucket
#   SFX_Dorm_Fart_01/02/03     synthesised lip buzz (short toot, long flapping one, squeaky rising one)
#   SFX_Dorm_TapRun_Loop       running tap in a sink: real lapping / splashing water, only its bright part, levelled,
#                              plus small bubbles; loops without a seam
#   SFX_Dorm_TapSqueak         two short squeaks of a dry tap handle
#   SFX_Dorm_PaperRoll         the roll rattling on its holder while paper runs off, slowing down (real grass rustles, wood taps)
#   SFX_Dorm_PaperTear         the hanging paper is torn off (G-57)
#   SFX_Dorm_LampClick         switch: two real lock clicks close together
import math
import os
import sys

import numpy as np

sys.dont_write_bytecode = True
HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import g07_audiolib as A  # noqa: E402

SRC = os.path.normpath(os.path.join(HERE, "..", "..", "SourceArt", "Audio"))
OUT = os.path.join(SRC, "Dorm")
R = A.RATE
PEAK = -6.0


def biquad(x, kind, hz, q=0.707):
    w, al = 2 * math.pi * hz / R, math.sin(2 * math.pi * hz / R) / (2 * q)
    c = math.cos(w)
    b = {"lp": [(1 - c) / 2, 1 - c, (1 - c) / 2], "hp": [(1 + c) / 2, -(1 + c), (1 + c) / 2], "bp": [al, 0.0, -al]}[kind]
    a0, a1, a2 = 1 + al, -2 * c / (1 + al), (1 - al) / (1 + al)
    b0, b1, b2 = (v / a0 for v in b)
    y = np.zeros(len(x))
    x1 = x2 = y1 = y2 = 0.0
    for i, v in enumerate(np.asarray(x, np.float64).tolist()):
        o = b0 * v + b1 * x1 + b2 * x2 - a1 * y1 - a2 * y2
        x2, x1, y2, y1 = x1, v, y1, o
        y[i] = o
    return y


def unit(x):
    return x / max(np.abs(x).max(), 1e-9)


def cut(rel, start=0.0, dur=None, ratio=1.0):
    """Part of a project recording: mono, 48 kHz, peak 1. ratio > 1 plays it higher and shorter."""
    x, r = A.read_wav(os.path.join(SRC, rel))
    m = A.resample(x.mean(axis=1)[:, None], r)[:, 0]
    m = m[int(start * R):None if dur is None else int((start + dur) * R)].copy()
    n = min(len(m) // 4, int(0.008 * R))
    m[-n:] *= np.linspace(1, 0, n)
    if ratio != 1.0:
        m = A.resample(m[:, None], int(round(R * ratio)), R)[:, 0]
    return unit(m.astype(np.float64))


def mix(dur, layers):
    """layers: (signal, gain, start s)"""
    out = np.zeros(int(dur * R))
    for s, g, at in layers:
        o = int(at * R)
        n = min(len(s), len(out) - o)
        if n > 0:
            out[o:o + n] += s[:n] * g
    return out


def curve(points, n):
    """Straight lines through (0..1, value) points, n samples"""
    p = np.array(points, float)
    return np.interp(np.linspace(0, 1, n), p[:, 0], p[:, 1])


def wander(rng, n, step, sigma, walk=False):
    """Slow random drift: a new value every `step` samples, straight lines between them"""
    x = np.arange(0, n + step, step)
    v = rng.normal(0, sigma, len(x))
    return np.interp(np.arange(n), x, np.cumsum(v) if walk else v)


def finish(m, fade_ms=40.0):
    m = biquad(m, "hp", 45)
    m = A.trim_head(np.asarray(m, np.float32), rel_db=-34.0)
    m = A.fade_in(m.copy(), ms=1.0)
    return A.normalize(A.trim_tail(m, rel_db=-50.0, fade_ms=fade_ms), PEAK)


# --- bed -------------------------------------------------------------------------------------------------------------

def stick_slip(dur, rate, pitch, modes, seed, loud):
    """A creak: grains of a real metal click at a wandering rate (Hz), ringing in a few metal modes that bend with the load"""
    rng = np.random.default_rng(seed)
    n = int(dur * R)
    rates, pit, amp = curve(rate, n), curve(pitch, n), curve(loud, n)
    click = cut("Environment/SFX_Cell_LockPick_03.wav", 0.243, 0.030)
    out, t = np.zeros(n + R), 0
    while t < n:
        ratio = pit[t]
        length = int(0.055 * R)
        k = np.arange(length) / R
        ring = sum(g * np.sin(2 * np.pi * f * ratio * k + rng.random() * 0.5) * np.exp(-k / tau) for f, g, tau in modes)
        c = np.interp(np.arange(int(len(click) / ratio)) * ratio, np.arange(len(click)), click)
        g = amp[t] * (0.7 + 0.3 * rng.random())
        out[t:t + length] += ring * g
        out[t:t + len(c)] += c * g * 0.35
        t += int(R / (rates[t] * (1.0 + 0.16 * (rng.random() - 0.5))))
    return unit(out[:n + int(0.06 * R)])


def bed_creak(which):
    ring = biquad(cut("Environment/SFX_Cell_LockUp_03.wav", 0.352, 0.48, 0.55 if which == 1 else 0.62), "lp", 1800)
    thud = biquad(cut("Player/Footsteps/SFX_Step_Wood_0%d.wav" % (1 if which == 1 else 4), 0, None, 0.75), "lp", 260)
    if which == 1:   # sitting down: springs go down (long), frame answers (short)
        modes = [(690, 1.0, 0.012), (1240, 0.7, 0.010), (2130, 0.45, 0.007), (3350, 0.2, 0.004)]
        a = stick_slip(0.42, [(0, 48), (0.5, 105), (1, 62)], [(0, 0.86), (0.6, 1.12), (1, 0.95)], modes, 3, [(0, 0.1), (0.3, 1), (0.8, 0.7), (1, 0)])
        b = stick_slip(0.20, [(0, 90), (1, 45)], [(0, 1.25), (1, 1.0)], modes, 4, [(0, 0.3), (0.4, 1), (1, 0)])
        return finish(mix(1.0, [(unit(thud), 0.55, 0.0), (a, 0.9, 0.02), (ring, 0.16, 0.05), (b, 0.5, 0.56)]), 80)
    modes = [(540, 1.0, 0.014), (980, 0.8, 0.011), (1720, 0.4, 0.008), (2900, 0.25, 0.005)]  # turning over: two slower creaks
    a = stick_slip(0.30, [(0, 38), (0.7, 70), (1, 80)], [(0, 1.05), (1, 1.3)], modes, 7, [(0, 0.2), (0.6, 1), (1, 0)])
    b = stick_slip(0.44, [(0, 85), (0.5, 55), (1, 30)], [(0, 1.2), (1, 0.85)], modes, 8, [(0, 0.2), (0.25, 1), (0.8, 0.5), (1, 0)])
    return finish(mix(1.1, [(a, 0.7, 0.0), (b, 0.95, 0.38), (ring, 0.13, 0.42), (unit(thud), 0.3, 0.36)]), 80)


# --- toilet ----------------------------------------------------------------------------------------------------------

def bubble(f0, f1, dur, tau):
    """A closing air bubble: a sine that rises while it dies away (the 'bloop' of a drop)"""
    k = np.arange(int(dur * R)) / R
    f = f0 + (f1 - f0) * (k / dur) ** 1.6
    return np.sin(2 * np.pi * np.cumsum(f) / R) * np.exp(-k / tau) * np.minimum(k / 0.003, 1.0)


def bucket(x, gain=0.35):
    """The tin bucket around it: a few body modes rung by the sound itself"""
    pad = np.concatenate([x, np.zeros(int(0.25 * R))])
    wet = sum(g * biquad(pad, "bp", f, q) for f, q, g in ((285, 14, 1.0), (612, 22, 0.7), (1015, 28, 0.45), (1690, 30, 0.25)))
    return unit(pad) + unit(wet) * gain


def plop(which):
    if which == 1:
        splash = biquad(cut("Environment/SFX_Fish_Splash.wav", 0.0, 0.33), "hp", 140)
        x = mix(0.55, [(splash, 0.45, 0.0), (bubble(260, 720, 0.15, 0.055), 1.0, 0.012), (bubble(620, 1250, 0.06, 0.02), 0.30, 0.17),
                       (bubble(840, 1500, 0.045, 0.016), 0.16, 0.235)])
    else:   # two, the second one late: funnier
        splash = biquad(cut("Environment/SFX_Fish_Splash_02.wav", 0.0, None, 0.9), "hp", 140)
        x = mix(0.85, [(splash, 0.45, 0.0), (bubble(200, 560, 0.18, 0.065), 1.0, 0.012), (bubble(430, 980, 0.09, 0.032), 0.55, 0.40),
                       (unit(splash), 0.14, 0.395), (bubble(760, 1380, 0.05, 0.018), 0.18, 0.50)])
    return finish(bucket(x), 90)


def fart(dur, pitch, loud, flap, breath, formants, seed):
    """Lip buzz: a pulse per cycle, uneven in time and size, through two or three wide resonances, with a bit of air"""
    rng = np.random.default_rng(seed)
    n = int(dur * R)
    f, amp = curve(pitch, n), curve(loud, n)
    slow = wander(rng, n, 480, 0.012, walk=True)
    f = f * (1.0 + np.clip(slow, -0.12, 0.12))
    src, t = np.zeros(n + R // 10), 0
    while t < n:
        period = R / f[t] * (1.0 + 0.10 * (rng.random() - 0.5))
        w = int(period * 0.42)                                        # open part of the cycle
        p = np.sin(np.pi * np.linspace(0, 1, w)) ** 0.6 * np.linspace(0.4, 1.0, w)   # slow opening, hard slap shut
        g = amp[t] * (1.0 - flap * rng.random())
        air = rng.normal(0, 1, w) * breath
        src[t:t + w] += (p + air * p) * g
        t += max(int(period), 8)
    src = biquad(src[:n], "hp", 60)
    x = sum(g * unit(biquad(src, "bp", hz, q)) for hz, q, g in formants) + 0.25 * unit(biquad(src, "lp", 2600))
    x = np.tanh(1.6 * unit(x))                                        # rubbery edge
    return finish(biquad(x, "lp", 4200), 25)


# --- sink ------------------------------------------------------------------------------------------------------------

def tap_run(seconds=4.0, xfade=0.8):
    rng = np.random.default_rng(11)
    need = seconds + xfade + 0.4
    x, r = A.read_wav(os.path.join(SRC, "Environment", "AMB_Harbor_Lapping.wav"))
    lap = A.resample(x.mean(axis=1)[:, None], r)[:, 0]
    n = int(need * R)
    body = np.zeros(n)
    for at in (1.0, 7.3, 13.9, 20.1, 27.7, 33.2):                     # six places over each other: no single wave stands out
        body += unit(lap[int(at * R):int(at * R) + n].astype(np.float64))
    spray = cut("Environment/SFX_Fish_Splash_03.wav", 0.55, 1.2)
    env = np.convolve(np.abs(spray), np.ones(2400) / 2400, "same") + 1e-4
    spray = spray / env
    hiss = np.zeros(n + len(spray))
    fade = np.sin(np.pi * np.linspace(0, 1, len(spray))) ** 0.5
    for o in range(0, n, len(spray) // 3):
        hiss[o:o + len(spray)] += np.roll(spray, int(rng.integers(len(spray)))) * fade
    body, hiss = biquad(body, "hp", 650), biquad(hiss[:n], "hp", 1100)
    jet = body / body.std() + 0.8 * hiss / hiss.std()
    jet = biquad(biquad(jet, "lp", 7500), "lp", 9000)
    jet += 0.9 * biquad(jet, "bp", 1450, 1.2) + 0.5 * biquad(jet, "bp", 3100, 1.5)   # enamel bowl
    level = np.sqrt(np.convolve(np.pad(jet, 6000, "reflect") ** 2, np.ones(12001) / 12001, "valid"))
    jet = jet / level                                                 # steady stream
    gurgle = np.zeros(n + R)
    t = 0.0
    while t < need:
        b = bubble(rng.uniform(420, 900), rng.uniform(950, 1700), rng.uniform(0.02, 0.05), 0.014)
        o = int(t * R)
        gurgle[o:o + len(b)] += b * rng.uniform(0.3, 1.0)
        t += rng.exponential(0.035)
    m = jet + 1.1 * gurgle[:n]
    m = np.tanh(m / 4.2) * 4.2                                        # a few peaks must not set the level
    return A.normalize(A.seamless_loop(m[:, None].astype(np.float32), seconds=seconds, start_s=0.15, xfade_s=xfade)[:, 0], PEAK)


def squeak(dur, pitch, loud, seed):
    rng = np.random.default_rng(seed)
    n = int(dur * R)
    f = curve(pitch, n) * (1.0 + wander(rng, n, 240, 0.012))
    ph = 2 * np.pi * np.cumsum(f) / R
    tone = np.sin(ph) + 0.55 * np.sin(2 * ph + 0.4) + 0.35 * np.sin(3 * ph) + 0.16 * np.sin(5 * ph)
    rough = 0.72 + 0.28 * np.sign(np.sin(2 * np.pi * np.cumsum(f / 17.0) / R))   # the handle grabs and slips
    rough = np.convolve(rough, np.ones(48) / 48, "same")
    air = biquad(rng.normal(0, 1, n), "bp", 2600, 1.0)
    return unit(tone) * rough * curve(loud, n) + 0.12 * unit(air) * curve(loud, n)


def tap_squeak():
    a = squeak(0.17, [(0, 980), (0.4, 1320), (1, 1210)], [(0, 0), (0.15, 1), (0.7, 0.8), (1, 0)], 5)
    b = squeak(0.24, [(0, 1120), (0.5, 1560), (1, 1380)], [(0, 0), (0.12, 0.9), (0.6, 1), (1, 0)], 6)
    knock = biquad(cut("Environment/SFX_Cell_LockPick_02.wav", 0.085, 0.05, 0.7), "lp", 2500)
    return finish(mix(0.62, [(a, 0.7, 0.0), (b, 0.9, 0.23), (knock, 0.35, 0.47)]), 40)


# --- paper and lamp ---------------------------------------------------------------------------------------------------

def paper_roll():
    """Only the turning, as long as ADormFixture::SpinSeconds; the tear is a sound of its own (G-57)."""
    rng = np.random.default_rng(21)
    layers, t, gap, long = [], 0.0, 0.052, 2.9
    while t < long:                                                    # the roll turns, bumping on its holder, and slows down
        i = len(layers) // 2
        k = 1.0 - 0.6 * t / long
        tap = biquad(cut("Player/Footsteps/SFX_Step_Wood_0%d.wav" % (1 + i % 5), 0, 0.05, 1.7), "bp", 620 + 90 * (i % 3), 1.3)
        rustle = biquad(cut("Player/Footsteps/SFX_Step_Grass_0%d.wav" % (1 + (i * 2) % 5), 0.01, 0.16, 1.25), "hp", 1500)
        layers += [(unit(tap), 0.5 * k * rng.uniform(0.7, 1.0), t), (unit(rustle), 0.34 * k * rng.uniform(0.7, 1.0), t + 0.006)]
        t += gap * rng.uniform(0.92, 1.08)
        gap *= 1.028
    return finish(mix(long + 0.15, layers), 60)


def paper_tear():
    n = int(0.20 * R)                                                  # rustle in fast small rips
    rip = biquad(cut("Player/Footsteps/SFX_Step_Sand_02.wav", 0.0, 0.3, 1.3), "hp", 1800)[:n]
    rip = rip / (np.convolve(np.abs(rip), np.ones(700) / 700, "same") + 0.02)
    rip = unit(rip) * (0.55 + 0.45 * np.sign(np.sin(2 * np.pi * np.cumsum(curve([(0, 110), (1, 230)], len(rip))) / R)))
    return finish(rip * curve([(0, 0.5), (0.4, 0.8), (0.85, 1), (1, 0)], len(rip)), 20)


def lamp_click():
    down = cut("Environment/SFX_Cell_LockPick_01.wav", 0.122, 0.045, 1.05)
    up = cut("Environment/SFX_Cell_LockPick_02.wav", 0.085, 0.04, 1.35)
    case = biquad(cut("Player/Footsteps/SFX_Step_Wood_02.wav", 0, 0.05, 1.5), "bp", 480, 1.5)
    return finish(mix(0.16, [(down, 1.0, 0.0), (unit(case), 0.35, 0.0), (up, 0.45, 0.062)]), 25)


SOUNDS = {
    "SFX_Dorm_BedCreak_01": lambda: bed_creak(1),
    "SFX_Dorm_BedCreak_02": lambda: bed_creak(2),
    "SFX_Dorm_ToiletPlop_01": lambda: plop(1),
    "SFX_Dorm_ToiletPlop_02": lambda: plop(2),
    "SFX_Dorm_Fart_01": lambda: fart(0.34, [(0, 118), (0.3, 142), (1, 92)], [(0, 0.5), (0.1, 1), (0.75, 0.8), (1, 0)], 0.25, 0.10,
                                     [(320, 2.2, 1.0), (780, 3.0, 0.6), (1650, 3.5, 0.25)], 31),
    "SFX_Dorm_Fart_02": lambda: fart(0.95, [(0, 96), (0.2, 84), (0.55, 70), (0.8, 58), (1, 40)],
                                     [(0, 0.6), (0.06, 1), (0.45, 0.75), (0.6, 0.95), (0.85, 0.6), (1, 0.1)], 0.55, 0.16,
                                     [(240, 2.0, 1.0), (610, 2.6, 0.7), (1400, 3.0, 0.25)], 32),
    "SFX_Dorm_Fart_03": lambda: fart(0.52, [(0, 150), (0.35, 190), (0.7, 285), (1, 390)], [(0, 0.4), (0.15, 1), (0.7, 0.8), (1, 0)], 0.30, 0.12,
                                     [(430, 2.4, 1.0), (1050, 3.0, 0.7), (2100, 3.5, 0.35)], 33),
    "SFX_Dorm_TapRun_Loop": tap_run,
    "SFX_Dorm_TapSqueak": tap_squeak,
    "SFX_Dorm_PaperRoll": paper_roll,
    "SFX_Dorm_PaperTear": paper_tear,
    "SFX_Dorm_LampClick": lamp_click,
}


def report(name, m):
    rms = 20 * np.log10(np.sqrt((m ** 2).mean()))
    S = np.abs(np.fft.rfft(m * np.hanning(len(m)))) ** 2
    cen = (S * np.fft.rfftfreq(len(m), 1 / R)).sum() / S.sum()
    line = "%-24s %.2f s  peak %.1f  rms %.1f dBFS  head %.1f ms  centroid %d Hz  dc %.5f" % (
        name, len(m) / R, A.peak_db(m), rms, A.head_silence_ms(m), cen, m.mean())
    if name.endswith("_Loop"):
        step = np.abs(np.diff(m))
        w = int(0.1 * R)
        lv = [20 * np.log10(np.sqrt((np.roll(m, -s)[:w] ** 2).mean())) for s in range(0, len(m), w)]
        a = np.sqrt((m[-w:] ** 2).mean()) / np.sqrt((m[:w] ** 2).mean())
        line += "\n    seam: step last->first %.4f (normal steps: median %.4f, 99%% %.4f), level across it %+.1f dB, 0.1 s levels %.1f..%.1f dB" % (
            abs(m[0] - m[-1]), np.median(step), np.percentile(step, 99), 20 * np.log10(a), min(lv), max(lv))
    else:
        line += "  last sample %.5f" % abs(m[-1])
    print(line)


if __name__ == "__main__":
    os.makedirs(OUT, exist_ok=True)
    for name, make in SOUNDS.items():
        if len(sys.argv) > 1 and not any(a in name for a in sys.argv[1:]):
            continue
        m = np.asarray(make(), np.float32)
        A.write_wav(os.path.join(OUT, name + ".wav"), m)
        report(name, m)
