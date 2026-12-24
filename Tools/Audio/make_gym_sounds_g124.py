# G-124: sounds of the yard's gym (punch bag, weights, bars).
#
#   "<Blender>/5.3/python/bin/python.exe" -I Tools/Audio/make_gym_sounds_g124.py [name ...]
#   (plain numpy only; no downloads: cut from recordings that are already in SourceArt/Audio, see CREDITS.md, and synthesised rings)
#
# Output (SourceArt/Audio/Gym): 48 kHz, 16-bit, mono, the hit within the first 5 ms, a short fade at the end. Peak -6 dBFS like the other
# dorm sounds; the soft ones are soft in the file too (chain and creak -12, whoosh -14).
#   SFX_Gym_Punch_01..03   fist on a heavy canvas bag: real punch, low body, short slap of cloth, the sand inside
#   SFX_Gym_Chain_01..02   the bag's chain after a hit: small links knocking, thinning out with the swing
#   SFX_Gym_Clank_01..03   iron on iron: real click of steel, the ring of a cast plate (uneven modes)
#   SFX_Gym_Thud_01..02    heavy iron falls on concrete: low blow, stone crack, dull iron, one small bounce
#   SFX_Gym_Rack           the barbell goes into its hooks: left, right, the plates shake
#   SFX_Gym_Creak_01..02   a steel bar gives under a body
#   SFX_Gym_Whoosh         a fist or a weight through the air
import math
import os
import sys

import numpy as np

sys.dont_write_bytecode = True
HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import g07_audiolib as A  # noqa: E402
import make_dorm_sounds_g47 as D  # noqa: E402
from make_dorm_sounds_g47 import R, biquad, curve, cut, mix, stick_slip, unit  # noqa: E402

OUT = os.path.join(D.SRC, "Gym")
STEP = "Player/Footsteps/SFX_Step_"


def finish(m, peak=-6.0, fade_ms=50.0, attack_ms=0.4, tail_db=-46.0, head_db=-34.0, less_low=0.0):
    """less_low: how much of what lies under 170 Hz goes out (small speakers do not play it, it only eats the level)"""
    m = biquad(m, "hp", 45)
    if less_low:
        m = (1 - less_low) * m + less_low * biquad(m, "hp", 170)
    m = A.trim_head(np.asarray(m, np.float32), rel_db=head_db, keep_ms=1.0)
    m = A.fade_in(m.copy(), ms=attack_ms)
    return A.normalize(A.trim_tail(m, rel_db=tail_db, fade_ms=fade_ms), peak)


def dying(m, tau, hold=0.0):
    k = np.arange(len(m)) / R
    return m * np.exp(-np.maximum(k - hold, 0) / tau)


def modes(dur, parts, seed=0):
    """Rings of struck iron: (Hz, gain, seconds to 1/e). A pair of close tones per mode, as in a disc that is not quite round."""
    rng, k = np.random.default_rng(seed), np.arange(int(dur * R)) / R
    out = np.zeros(len(k))
    for f, g, tau in parts:
        a, b = rng.uniform(0, 6.28, 2)
        out += g * (np.sin(2 * np.pi * f * k + a) + 0.6 * np.sin(2 * np.pi * f * (1 + rng.uniform(0.002, 0.007)) * k + b)) * np.exp(-k / tau)
    return out * np.minimum(k / 0.0006, 1.0)


# --- bag -------------------------------------------------------------------------------------------------------------
def punch(low, slap, seed, dur):
    """low, slap: how deep it lands and how much of the cloth is heard"""
    rng = np.random.default_rng(seed)
    hit = biquad(cut("Environment/SFX_Mole_Whack_02.wav", 0, None, 0.92 * low), "lp", 1800)
    body = dying(biquad(cut("Environment/SFX_Mole_Whack.wav", 0.02, None, 1.3 * low), "lp", 420), 0.050, 0.03)
    chest = dying(biquad(cut(STEP + "Wood_0%d.wav" % (3 + seed % 3), 0, 0.26, 1.05 * low), "bp", 260 * low, 0.7), 0.060, 0.02)      # the full middle one hears on small speakers
    knock = modes(0.16, [(172 * low, 1.0, 0.034), (268 * low, 0.7, 0.026), (415 * low, 0.35, 0.016)], seed + 60)                      # packed sand under tight canvas
    cloth = dying(biquad(biquad(cut(STEP + "Sand_0%d.wav" % (1 + seed % 4), 0.004, 0.12, 1.2), "hp", 600), "lp", 4200), 0.026)
    n = int(0.17 * R)
    sand = biquad(biquad(rng.normal(0, 1, n), "bp", 1900, 0.8), "lp", 3800) * curve([(0, 0), (0.12, 1), (0.5, 0.35), (1, 0)], n)
    return finish(mix(dur, [(hit, 0.8, 0.0), (unit(body), 0.45, 0.002), (unit(chest), 0.62, 0.0), (unit(knock), 0.42, 0.001), (unit(cloth), slap, 0.0),
                            (unit(sand), 0.10, 0.02)]), fade_ms=70, tail_db=-52.0, less_low=0.6)


def chain(dur, seed, swing):
    """Links that knock into each other, most of them right after the hit and again when the bag swings back"""
    rng = np.random.default_rng(seed)
    link = [biquad(cut("Environment/SFX_Cell_LockPick_01.wav", 0.160, 0.030, r), "hp", 900) for r in (0.8, 0.95, 1.1)]
    layers, t = [], 0.0
    while t < dur - 0.12:
        level = 0.85 * math.exp(-t / 0.16) + 0.42 * math.exp(-((t - swing) / 0.085) ** 2) + 0.06
        f = rng.uniform(1500, 2300)
        ping = modes(0.09, [(f, 1.0, 0.016), (f * 1.62, 0.6, 0.011), (f * 2.41, 0.35, 0.007), (f * 0.61, 0.4, 0.012)], int(rng.integers(1 << 30)))
        g = level * rng.uniform(0.35, 1.0)
        layers += [(unit(ping), g * 0.7, t), (link[int(rng.integers(3))], g * 0.55, t)]
        t += rng.exponential(0.014 + 0.030 * (1 - min(level, 1.0))) + 0.004
    m = biquad(mix(dur, layers), "lp", 5200)
    return finish(m * curve([(0, 1), (0.75, 0.9), (1, 0)], len(m)), -12.0, 90, 1.5)


# --- iron ------------------------------------------------------------------------------------------------------------
def plate_ring(f, size=1.0, dur=0.5, seed=1):
    return modes(dur, [(f, 1.0, 0.085 * size), (f * 1.73, 0.75, 0.070 * size), (f * 2.61, 0.55, 0.050 * size), (f * 3.97, 0.38, 0.032 * size), (f * 5.44, 0.22, 0.020 * size), (f * 7.3, 0.12, 0.012)], seed)


def clank(f, seed, second=None):
    click = dying(cut("Environment/SFX_Mine_PickHit_02.wav", 0.0, 0.14, 0.70 + 0.07 * seed), 0.018)
    bar = dying(cut("Environment/SFX_Ball_Rim_01.wav", 0.0, 0.4, 0.80 + 0.12 * seed), 0.09)
    layers = [(click, 0.55, 0.0), (bar, 0.40, 0.0), (unit(plate_ring(f, 1.0, 0.48, seed)), 0.75, 0.0)]
    if second:                                                # it touches twice
        layers += [(click, 0.25, second), (unit(plate_ring(f * 1.09, 0.7, 0.3, seed + 9)), 0.30, second)]
    return finish(biquad(mix(0.52, layers), "lp", 9000), fade_ms=90)


def thud(which):
    low = 1.0 if which == 1 else 0.86
    blow = biquad(cut("Environment/SFX_Mole_Whack.wav", 0.02, None, 1.05 * low), "lp", 500)
    deep = dying(biquad(cut("Environment/SFX_Ball_Kick_0%d.wav" % which, 0, None, 1.25 * low), "lp", 260), 0.07, 0.04)
    crack = dying(biquad(cut("Environment/SFX_Mine_PickHit_04.wav", 0, 0.25, 0.85 * low), "lp", 3800), 0.035)
    grit = dying(biquad(cut(STEP + "Stone_0%d.wav" % (1 + which), 0.0, 0.3, 1.0), "hp", 500), 0.06)
    iron = biquad(plate_ring(330 * low, 0.75, 0.42, which), "lp", 3200)     # the ground swallows most of the ring
    gap = 0.150 if which == 1 else 0.185
    return finish(mix(0.56, [(blow, 0.9, 0.0), (unit(deep), 0.8, 0.0), (unit(crack), 1.0, 0.0), (unit(grit), 0.26, 0.004), (unit(iron), 0.85, 0.0),
                             (unit(crack), 0.20, gap), (unit(iron), 0.15, gap), (blow, 0.16, gap), (unit(crack), 0.07, gap * 1.62), (unit(iron), 0.05, gap * 1.62)]), fade_ms=100, less_low=0.7)


def rack():
    frame = dying(biquad(cut("Environment/SFX_Cell_LockUp_03.wav", 0.932, 0.45, 0.8), "lp", 1500), 0.12)     # the bench under it
    click = dying(cut("Environment/SFX_Mine_PickHit_02.wav", 0.0, 0.12, 0.62), 0.016)
    left, right = unit(plate_ring(560, 0.8, 0.4, 4)), unit(plate_ring(610, 0.9, 0.45, 5))
    knock = biquad(cut(STEP + "Metal_02.wav", 0, 0.25, 1.2), "lp", 900)
    layers = [(click, 0.40, 0.0), (left, 0.50, 0.0), (knock, 0.55, 0.0), (click, 0.52, 0.052), (right, 0.68, 0.052), (knock, 0.45, 0.054), (unit(frame), 0.45, 0.05)]
    for i, t in enumerate((0.128, 0.166, 0.196, 0.222, 0.243)):              # the plates shake on the sleeves
        g = 0.24 * 0.72 ** i
        layers += [(unit(plate_ring(820 + 60 * (i % 3), 0.35, 0.2, 20 + i)), g, t), (click, g * 0.5, t)]
    return finish(biquad(mix(0.66, layers), "lp", 8000), fade_ms=120)


# --- bars and air ----------------------------------------------------------------------------------------------------
def creak(which):
    if which == 1:                                            # going up: one slow groan
        m = [(310, 1.0, 0.020), (735, 0.7, 0.014), (1320, 0.35, 0.009), (2150, 0.15, 0.005)]
        a = stick_slip(0.55, [(0, 34), (0.55, 62), (1, 44)], [(0, 0.92), (0.6, 1.08), (1, 0.98)], m, 41, [(0, 0), (0.2, 0.8), (0.65, 1), (1, 0)])
        layers = [(a, 1.0, 0.0)]
    else:                                                     # hanging: two short ones
        m = [(265, 1.0, 0.022), (610, 0.8, 0.015), (1180, 0.35, 0.010), (1900, 0.15, 0.006)]
        a = stick_slip(0.24, [(0, 55), (1, 38)], [(0, 1.1), (1, 0.95)], m, 42, [(0, 0), (0.25, 1), (1, 0)])
        b = stick_slip(0.32, [(0, 36), (0.6, 58), (1, 66)], [(0, 0.95), (1, 1.15)], m, 43, [(0, 0), (0.5, 0.9), (1, 0)])
        layers = [(a, 0.8, 0.0), (b, 1.0, 0.27)]
    steel = biquad(cut("Environment/SFX_Cell_DoorOpen_02.wav", 0.10, 0.6, 0.8), "lp", 600)
    return finish(biquad(mix(0.70, layers + [(unit(steel), 0.10, 0.02)]), "lp", 3000), -12.0, 80, 4.0)


def whoosh():
    rng, n = np.random.default_rng(51), int(0.30 * R)
    x = rng.normal(0, 1, n)
    bands = [(f, unit(biquad(biquad(x, "bp", f, 1.4), "bp", f, 1.4))) for f in (280, 420, 620, 900, 1300)]
    sweep = curve([(0, 300), (0.42, 1000), (0.62, 900), (1, 320)], n)         # higher while it is fastest
    m = sum(b * np.exp(-(np.log2(sweep / f) / 0.55) ** 2) for f, b in bands)
    return finish(m * curve([(0, 0), (0.18, 0.22), (0.45, 1), (0.6, 0.75), (1, 0)], n) ** 1.4, -14.0, 60, 8.0, head_db=-24.0)


SOUNDS = {
    "SFX_Gym_Punch_01": lambda: punch(1.0, 0.42, 0, 0.27),
    "SFX_Gym_Punch_02": lambda: punch(0.90, 0.30, 1, 0.29),
    "SFX_Gym_Punch_03": lambda: punch(1.12, 0.55, 2, 0.25),
    "SFX_Gym_Chain_01": lambda: chain(0.72, 11, 0.36),
    "SFX_Gym_Chain_02": lambda: chain(0.88, 12, 0.46),
    "SFX_Gym_Clank_01": lambda: clank(640, 1),
    "SFX_Gym_Clank_02": lambda: clank(780, 2, 0.045),
    "SFX_Gym_Clank_03": lambda: clank(545, 3),
    "SFX_Gym_Thud_01": lambda: thud(1),
    "SFX_Gym_Thud_02": lambda: thud(2),
    "SFX_Gym_Rack": rack,
    "SFX_Gym_Creak_01": lambda: creak(1),
    "SFX_Gym_Creak_02": lambda: creak(2),
    "SFX_Gym_Whoosh": whoosh,
}


def report(name, m):
    S, f = np.abs(np.fft.rfft(m * np.hanning(len(m)))) ** 2, np.fft.rfftfreq(len(m), 1 / R)
    e = lambda lo, hi: 100 * S[(f >= lo) & (f < hi)].sum() / S.sum()
    pk = np.abs(m).max()
    env = np.array([np.abs(m[i:i + 48]).max() for i in range(0, len(m) - 48, 48)])
    print("%-17s %.3f s  peak %.1f  rms %.1f dBFS  head %.1f ms  loudest at %d ms  -20 dB from %d ms  centroid %d Hz  <150 %.0f%%  150-600 %.0f%%  600-2k %.0f%%  2k-6k %.0f%%  >6k %.0f%%  clipped %d  dc %.5f  last %.5f" % (
        name, len(m) / R, A.peak_db(m), 20 * np.log10(np.sqrt((m ** 2).mean())), A.head_silence_ms(m), env.argmax(), np.nonzero(env > pk * 0.1)[0][-1],
        (S * f).sum() / S.sum(), e(0, 150), e(150, 600), e(600, 2000), e(2000, 6000), e(6000, 1e6), (np.abs(m) > 0.999).sum(), m.mean(), abs(m[-1])))


if __name__ == "__main__":
    os.makedirs(OUT, exist_ok=True)
    for name, make in SOUNDS.items():
        if len(sys.argv) > 1 and not any(a in name for a in sys.argv[1:]):
            continue
        m = np.asarray(make(), np.float32)
        A.write_wav(os.path.join(OUT, name + ".wav"), m)
        report(name, m)
