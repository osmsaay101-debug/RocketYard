# G-31: ball sounds for the playable football and basketball, built from Sonniss GDC Game Audio Bundle recordings
# (royalty free for games; see SourceArt/Audio/CREDITS.md).
#
#   "<Blender>/5.3/python/bin/python.exe" -I Tools/Audio/make_ball_sounds_g31.py <folder with the downloaded .wav files>
#   (plain numpy only; UE's bundled Python has no numpy, Blender's has)
#
# Output (SourceArt/Audio/Environment): 48 kHz, 16-bit, mono, peak -3 dBFS, hit on the first sample (0.3 ms fade-in
# against a click), short fade at the end.
#   SFX_Ball_Kick_01/02.wav     leather ball kick: low thud + short slap
#   SFX_Ball_Bounce_01/02/03    ball on hard ground: short rubbery 80-200 Hz body with a little ring
#   SFX_Ball_Rim_01.wav         ball on the metal ring / backboard: metal clank
#
# Source recordings (file name contains), all from the downloaded bundle folders:
#   Kick_01   PUNCH_PERCUSSIVE_HEAVY_06 + IMPACT_LOW_THUD_10 + "FS Wood Civilian Crouch N03" (body tail)
#             + "Impacts Soft - Short, Crack" (first hit, high-passed: the leather slap)
#   Kick_02   IMPACT_LOW_THUD_10 (pitched down) + PUNCH_PERCUSSIVE_HEAVY_06 (pitched down)
#             + "FS Wood Civilian Crouch N05" + "Impacts Soft - Short, Crack" (pitched down)
#   Bounce_01 "FS Wood Civilian Crouch N03" + "Impacts Hard - Short Wobbly Tail 01" (first hit, band-passed: the ring)
#   Bounce_02 "RL_bodyfall_Wood_Rustic_M2_Distant_Mono_Soft_Impact_07" (first hit) + "Impacts Hard - Short Wobbly Tail 01"
#             (second hit) + a little of PUNCH_PERCUSSIVE_HEAVY_06
#   Bounce_03 "WoodenFence_Thud_Multi_1" (hit at 0.51 s) + "FS Wood Civilian Crouch N05" + "Wobbly Tail" (third hit)
#   Rim_01    Bluezone_BC0297_stone_impact_steel_bar_01_010 + "Exterior Metal Door Gate Close, Rattle 2" (first hit,
#             the clank body) + the steel bar pitched down; plus three faint decaying sine modes (about 1.2, 2.4 and
#             3.7 kHz) so the ring lasts the half second.
# Pitch changes are plain speed changes (resampling), filters are causal biquads.
import glob
import math
import os
import sys

import numpy as np

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import g07_audiolib as A  # noqa: E402

ROOT = os.path.normpath(os.path.join(HERE, "..", ".."))
OUT = os.path.join(ROOT, "SourceArt", "Audio", "Environment")
SRC_DIR = sys.argv[1] if len(sys.argv) > 1 else ""
FILES = sorted(glob.glob(os.path.join(SRC_DIR, "**", "*.wav"), recursive=True))
R = A.RATE


def find(part):
    hits = [p for p in FILES if part in os.path.basename(p)]
    if not hits:
        raise SystemExit("source recording not found: " + part)
    return hits[0]


def biquad(x, kind, hz, q=0.707):
    w, al = 2 * math.pi * hz / R, math.sin(2 * math.pi * hz / R) / (2 * q)
    c = math.cos(w)
    if kind == "lp":
        b = [(1 - c) / 2, 1 - c, (1 - c) / 2]
    elif kind == "hp":
        b = [(1 + c) / 2, -(1 + c), (1 + c) / 2]
    else:  # bp, constant 0 dB peak gain
        b = [al, 0.0, -al]
    a0, a1, a2 = 1 + al, -2 * c, 1 - al
    b0, b1, b2, a1, a2 = b[0] / a0, b[1] / a0, b[2] / a0, a1 / a0, a2 / a0
    y = np.zeros(len(x), dtype=np.float64)
    x1 = x2 = y1 = y2 = 0.0
    for i, v in enumerate(x.astype(np.float64)):
        o = b0 * v + b1 * x1 + b2 * x2 - a1 * y1 - a2 * y2
        x2, x1, y2, y1 = x1, v, y1, o
        y[i] = o
    return y.astype(np.float32)


def pitch(x, ratio):
    """speed change: ratio > 1 is higher and shorter"""
    return x if abs(ratio - 1) < 1e-4 else A.resample(x[:, None], int(round(R * ratio)), R)[:, 0]


def hit(part, which=0, dur=0.3, ratio=1.0, filt=None, rel_db=-30.0):
    """one hit of a recording: mono, 48 kHz, starts on the hit, normalised to peak 1, length dur seconds"""
    x, r = A.read_wav(find(part))
    m = A.resample(x.mean(axis=1)[:, None], r, R)[:, 0]
    on = A.find_onsets(m, R, 0.1, -22.0)
    m = m[on[which]:]
    m = pitch(m, ratio)
    for f in (filt or []):
        m = biquad(m, *f)
    m = A.trim_head(m, R, rel_db, 0.3)
    m = m[:int(dur * R)].copy()
    n = int(0.03 * R)  # the cut ends with a quick fade so the next hit in the recording never leaks in
    m[-n:] *= np.linspace(1, 0, n, dtype=np.float32)
    return m / max(np.abs(m).max(), 1e-9)


def mix(layers, dur, fade_ms=70.0, decay=None):
    """layers: (signal, gain, delay_ms)"""
    out = np.zeros(int(dur * R), dtype=np.float32)
    for s, g, d in layers:
        o = int(d * R / 1000.0)
        n = min(len(s), len(out) - o)
        out[o:o + n] += s[:n] * g
    if decay:
        out *= np.exp(-np.arange(len(out)) / R / decay).astype(np.float32)
    out = A.fade_in(out, R, 0.3)
    out = A.fade_out(out, R, fade_ms)
    return A.normalize(out, -3.0)


def ring(freqs, dur, tau, gains):
    t = np.arange(int(dur * R)) / R
    return sum(g * np.sin(2 * math.pi * f * t) * np.exp(-t / tau) for f, g in zip(freqs, gains)).astype(np.float32)


PUNCH, THUD = "PUNCH_PERCUSSIVE_HEAVY_06", "IMPACT_LOW_THUD_10"
WOOD3, WOOD5 = "FS Wood Civilian Crouch N03", "FS Wood Civilian Crouch N05"
SLAP, WOBBLE = "Impacts Soft - Short, Crack", "Impacts Hard - Short Wobbly Tail 01"
BAR, GATE = "steel_bar_01_010", "Exterior Metal Door Gate Close, Rattle 2"
SOFTWOOD, FENCE = "RL_bodyfall_Wood_Rustic_M2_Distant_Mono_Soft_Impact_07", "WoodenFence_Thud_Multi_1"

OUTPUTS = {}
slap = hit(SLAP, 0, 0.09, 1.0, [("hp", 500)])
OUTPUTS["SFX_Ball_Kick_01"] = mix([(hit(PUNCH, 0, 0.2), 1.0, 0), (hit(THUD, 0, 0.2), 0.7, 0), (hit(WOOD3, 0, 0.34, 1.0, [("lp", 600)]), 0.55, 0),
                                   (slap, 0.45, 0)], 0.34, 90)
OUTPUTS["SFX_Ball_Kick_02"] = mix([(hit(THUD, 0, 0.3, 0.85), 1.0, 0), (hit(PUNCH, 0, 0.25, 0.9), 0.65, 0), (hit(WOOD5, 0, 0.35, 0.9, [("lp", 600)]), 0.5, 0),
                                   (hit(SLAP, 0, 0.09, 0.85, [("hp", 450)]), 0.5, 0)], 0.36, 90)
ring_a = hit(WOBBLE, 0, 0.3, 0.8, [("bp", 900, 2.0)])
OUTPUTS["SFX_Ball_Bounce_01"] = mix([(hit(WOOD3, 0, 0.3, 1.0, [("lp", 350)]), 1.0, 0), (ring_a, 0.22, 0)], 0.3, 90, decay=0.09)
OUTPUTS["SFX_Ball_Bounce_02"] = mix([(hit(SOFTWOOD, 0, 0.3, 1.1, [("lp", 400)]), 1.0, 0), (hit(WOBBLE, 1, 0.3, 0.9, [("bp", 1000, 2.0)]), 0.2, 0),
                                     (hit(PUNCH, 0, 0.2, 1.3, [("lp", 450)]), 0.35, 0)], 0.27, 80, decay=0.08)
OUTPUTS["SFX_Ball_Bounce_03"] = mix([(hit(FENCE, 2, 0.3, 1.1, [("lp", 450)]), 1.0, 0), (hit(WOOD5, 0, 0.3, 1.15, [("lp", 350)]), 0.5, 0),
                                     (hit(WOBBLE, 2, 0.3, 0.85, [("bp", 800, 2.0)]), 0.2, 0)], 0.3, 90, decay=0.09)
OUTPUTS["SFX_Ball_Rim_01"] = mix([(hit(BAR, 0, 0.5, 1.0, [("hp", 250)]), 1.0, 0), (hit(GATE, 0, 0.3, 1.0, [("lp", 3000)]), 0.6, 0),
                                  (hit(BAR, 0, 0.5, 0.78, [("hp", 200)]), 0.45, 0),
                                  (ring([1200, 2410, 3700], 0.5, 0.16, [0.12, 0.08, 0.05]), 1.0, 1.0)], 0.5, 90)


def report(name, x):
    n = len(x)
    pk = np.abs(x).max()
    i0 = int(np.argmax(np.abs(x) >= pk * 0.1))
    att = (int(np.argmax(np.abs(x) >= pk * 0.9)) - i0) / R * 1000
    env = np.array([np.abs(x[i:i + 48]).max() for i in range(0, n - 48, 48)])
    ip = int(np.argmax(env))
    t20 = int(np.argmax(env[ip:] < pk * 0.1))  # ms after the loudest millisecond (hop 1 ms)
    t40 = int(np.argmax(env[ip:] < pk * 0.01))
    seg = x[:int(0.1 * R)] * np.hanning(int(0.1 * R))
    S, f = np.abs(np.fft.rfft(seg)), np.fft.rfftfreq(len(seg), 1 / R)
    P = S ** 2
    cen = (P * f).sum() / P.sum()  # power-weighted
    lo = P[(f >= 80) & (f <= 200)].sum() / P.sum() * 100
    hi = P[f > 1000].sum() / P.sum() * 100
    print("%-20s %.3f s  peak %.1f dBFS  first-hit at %.1f ms  attack(10-90%%) %.1f ms  -20dB at %d ms  -40dB at %d ms  "
          "centroid(100ms) %d Hz  80-200Hz %d%%  >1k %d%%  |first|=%.4f |last|=%.5f maxstep %.3f" %
          (name, n / R, 20 * np.log10(pk), i0 / R * 1000, att, t20, t40, cen, lo, hi, abs(x[0]), abs(x[-1]), np.abs(np.diff(x)).max()))


os.makedirs(OUT, exist_ok=True)
for name, x in OUTPUTS.items():
    A.write_wav(os.path.join(OUT, name + ".wav"), x, R)
    report(name, x)
