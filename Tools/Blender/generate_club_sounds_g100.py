"""G-100: the sounds of the club ship, all made here with numpy (own melodies, no recordings) -> SourceArt/Audio/Club, 48 kHz 16 bit mono.

MUS_Club_Dancer_Loop   32 s, 120 beats a minute, 16 bars: darbuka in maqsum, finger cymbals, riq, clarinet, kanun, strings and bass, hicaz on D
MUS_Club_Dayi_Loop     32 s, 120 beats a minute, 16 bars: davul, two zurnas that never quite agree, a tuba, claps, "hey!"
SFX_Club_*             record scratch, drum roll, crowd, notes, coins, soda, pouring, gulps, burps, glass

The music is written into a ring of exactly 32 s: every tail, filter and echo runs over the end into the beginning, so there is no seam.

"C:/Program Files/Blender Foundation/Blender 5.3/5.3/python/bin/python.exe" -I Tools/Blender/generate_club_sounds_g100.py [names] [--check] [--pictures=folder]
"""
import os
import sys
import zlib

import numpy as np

ROOT = os.path.abspath(os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", ".."))
sys.dont_write_bytecode = True
sys.path.insert(0, os.path.join(ROOT, "Tools", "Audio"))
import g07_audiolib as A  # noqa: E402

OUT = os.path.join(ROOT, "SourceArt", "Audio", "Club")
SR, BEAT, S16, N = 48000, 24000, 6000, 32 * 48000
TAU = 2 * np.pi
NOTE = {"C": 0, "D": 2, "E": 4, "F": 5, "G": 7, "A": 9, "B": 11}


def rng_of(name):
    return np.random.default_rng(zlib.crc32(name.encode()))


def hz(m):
    return 440.0 * 2 ** ((np.asarray(m, float) - 69) / 12)


def db(x):
    return 10 ** (x / 20)


# ---- filters: biquads evaluated on the FFT's bins; on a loop that is the filter's steady state, so it closes
def biquad(kind, f0, q=.707, gain=0.0):
    w = TAU * min(f0, SR * .49) / SR
    c, al, a_ = np.cos(w), np.sin(w) / (2 * q), 10 ** (gain / 40)
    if kind == "low":
        b, a = [(1 - c) / 2, 1 - c, (1 - c) / 2], [1 + al, -2 * c, 1 - al]
    elif kind == "high":
        b, a = [(1 + c) / 2, -1 - c, (1 + c) / 2], [1 + al, -2 * c, 1 - al]
    elif kind == "band":
        b, a = [al, 0, -al], [1 + al, -2 * c, 1 - al]
    elif kind == "peak":
        b, a = [1 + al * a_, -2 * c, 1 - al * a_], [1 + al / a_, -2 * c, 1 - al / a_]
    else:
        raise ValueError(kind)
    return b, a


def response(n, sections):
    z = np.exp(-1j * TAU * np.fft.rfftfreq(n))
    r = np.ones(len(z), complex)
    for b, a in sections:
        r *= (b[0] + b[1] * z + b[2] * z * z) / (a[0] + a[1] * z + a[2] * z * z)
    return r


def filt(x, *sections, loop=False):
    n = len(x) if loop else int(2 ** np.ceil(np.log2(len(x) + 12000)))
    return np.fft.irfft(np.fft.rfft(x, n) * response(n, sections), n)[:len(x)]


def room(x, seconds, wet, seed, loop=False, dark=3800, first=(.011, .017, .024, .033, .046)):
    """A soft small hall: a few early walls, then a tail that loses its highs first"""
    r = np.random.default_rng(seed)
    n = int(seconds * SR)
    t = np.arange(n) / SR
    tail = filt(r.normal(size=n), biquad("high", 180), biquad("low", dark * 1.6)) * np.exp(-6.9 * t / seconds) + filt(r.normal(size=n), biquad("high", 180), biquad("low", dark * .5)) * np.exp(-5.2 * t / seconds)
    tail *= np.clip(t / .035, 0, 1) ** 1.5 * np.clip((seconds - t) / .05, 0, 1)
    ir = tail / np.sqrt((tail ** 2).sum()) * .75
    for i, s in enumerate(first):
        ir[int(s * SR)] += (-1) ** i * .34 / (1 + .35 * i)
    m = len(x) if loop else len(x) + n
    y = np.fft.irfft(np.fft.rfft(x, m) * np.fft.rfft(ir, m), m)[:len(x)]
    return x + wet * filt(y, biquad("low", dark * 1.7), loop=loop)


def ramp(n, a, b):
    """fade in over a samples and out over b"""
    e = np.ones(n)
    a, b = min(int(a), n), min(int(b), n)
    if a:
        e[:a] = .5 - .5 * np.cos(np.pi * np.arange(a) / a)
    if b:
        e[-b:] *= .5 + .5 * np.cos(np.pi * np.arange(1, b + 1) / b)
    return e


def curve(points, n):
    """[(seconds, value)] -> samples, straight lines"""
    return np.interp(np.arange(n) / SR, [p[0] for p in points], [p[1] for p in points])


class Ring:
    """A track of the loop"""

    def __init__(self):
        self.x = np.zeros(N)

    def put(self, sound, at, gain=1.0):
        i = int(round(at)) % N
        k = min(len(sound), N - i)
        self.x[i:i + k] += sound[:k] * gain
        if k < len(sound):
            self.x[:len(sound) - k] += sound[k:] * gain


# ---- struck and plucked things
def modes(freqs, amps, t60s, dur, drop=0.0, drop_t=.02, rng=None):
    t = np.arange(int(dur * SR)) / SR
    ph = t + drop * drop_t * (1 - np.exp(-t / drop_t))
    y = np.zeros(len(t))
    for f, a, d in zip(freqs, amps, t60s):
        y += a * np.exp(-6.9 * t / d) * np.sin(TAU * f * ph + (rng.uniform(0, TAU) if rng is not None else 0))
    return y


def burst(rng, dur, t60, *sections, attack=.0006):
    n = int(dur * SR)
    t = np.arange(n) / SR
    return filt(rng.normal(size=n) * np.exp(-6.9 * t / t60) * np.clip(t / attack, 0, 1), *sections)


SKIN = np.array([1, 1.59, 2.14, 2.30, 2.65, 2.92, 3.50, 4.15, 5.05])


def darbuka(kind, r):
    v = r.normal(size=12)
    if kind == "D":                                                                                # dum: the middle of the skin and the air in the goblet
        f = 84 * (1 + .012 * v[0])
        y = modes(f * np.array([1, 1.55, 2.05, 2.62, 3.4]), [1, .42, .26, .13, .08], [.50, .20, .13, .09, .07], .62, .55, .016)
        y += modes([168 + 3 * v[1]], [.30], [.16], .62)
        y += np.pad(burst(r, .05, .022, biquad("low", 1500), biquad("high", 120)), (0, len(y) - int(.05 * SR))) * .55
    elif kind == "T":                                                                              # tek: the rim, bright and short with a metal ring
        f = 372 * (1 + .015 * v[0])
        y = modes(f * SKIN * (1 + .006 * r.normal(size=9)), np.array([.40, .75, 1, .55, .72, .60, .52, .40, .30]) * (1 + .15 * r.normal(size=9)), [.15, .13, .15, .11, .10, .085, .07, .06, .05], .30, .05, .008, r)
        y += modes([1930 + 20 * v[1], 3120 + 30 * v[2], 4870], [.22, .16, .10], [.14, .10, .07], .30, rng=r)
        y += np.pad(burst(r, .06, .030, biquad("high", 1900), biquad("low", 9500)), (0, len(y) - int(.06 * SR))) * .9
        y *= .55
    elif kind == "k":                                                                              # ka: the other hand, softer
        f = 338 * (1 + .02 * v[0])
        y = modes(f * SKIN[:7] * (1 + .008 * r.normal(size=7)), np.array([.5, .8, .8, .5, .5, .4, .3]) * (1 + .2 * r.normal(size=7)), [.11, .10, .10, .08, .07, .06, .05], .22, .05, .008, r)
        y += np.pad(burst(r, .05, .022, biquad("high", 1300), biquad("low", 6500)), (0, len(y) - int(.05 * SR))) * .7
        y *= .40
    else:                                                                                          # slap: a pressed hand
        f = 236 * (1 + .02 * v[0])
        y = modes(f * SKIN[:6], [.8, 1, .7, .5, .4, .3], [.07, .06, .06, .05, .04, .04], .20, .25, .010, r)
        y += np.pad(burst(r, .09, .055, biquad("band", 1500, .8), biquad("high", 500)), (0, len(y) - int(.09 * SR))) * 1.8
        y *= .6
    return y * ramp(len(y), 12, 500)


def zil(opened, r):
    f = np.array([2210, 3290, 4480, 5170, 6630, 7890, 9420, 11300]) * (1 + .003 * r.normal())
    y = np.zeros(int((.9 if opened else .12) * SR))
    t = np.arange(len(y)) / SR
    for i, g in enumerate(f):
        for s in (1, 1.004 + .006 * r.random()):                                                   # two plates, a little apart: they beat
            y += (.9 / (1 + .35 * i)) * np.exp(-6.9 * t / ((.85 / (1 + .16 * i)) if opened else .055)) * np.sin(TAU * g * s * t + r.uniform(0, TAU))
    y[:480] += burst(r, .01, .005, biquad("high", 4000)) * 2.0
    return y * ramp(len(y), 10, 700) * .2


def riq(r):
    y = burst(r, .11, .07, biquad("high", 6200)) * .8
    t = np.arange(len(y)) / SR
    for _ in range(11):
        s = int(r.uniform(0, .010) * SR)
        g = np.exp(-6.9 * t / r.uniform(.04, .10)) * np.sin(TAU * r.uniform(5200, 11800) * t)
        y[s:] += .22 * g[:len(y) - s]
    return y * ramp(len(y), 20, 400) * .5


def clap(r, people=3):
    y = np.zeros(int(.20 * SR))
    for _ in range(people):
        s = int(abs(r.normal(0, .007)) * SR)
        f = r.uniform(950, 1900)
        c = burst(r, .13, r.uniform(.045, .08), biquad("band", f, 1.3), biquad("high", 500)) * 2.2 + burst(r, .13, .012, biquad("high", 1800), biquad("low", 8000)) * .5
        y[s:s + len(c)] += c * r.uniform(.6, 1)
    return y * ramp(len(y), 10, 600) / people ** .6


def davul(kind, r):
    v = r.normal(size=6)
    if kind == "B":                                                                                # the mallet on the low skin
        f = 61 * (1 + .012 * v[0])
        y = modes(f * np.array([1, 1.50, 1.98, 2.44, 3.2, 4.1]), [1, .55, .34, .20, .12, .07], [.62, .30, .20, .14, .10, .07], .85, .75, .022)
        y += np.pad(burst(r, .08, .035, biquad("low", 1100), biquad("high", 90)), (0, len(y) - int(.08 * SR))) * 1.0
        y += np.pad(burst(r, .25, .16, biquad("band", 420, 1.2)), (0, len(y) - int(.25 * SR))) * .16
    else:                                                                                          # the thin stick on the high skin
        g = 1.0 if kind == "S" else .55
        y = modes(292 * SKIN[:8] * (1 + .01 * r.normal(size=8)), [.5, .8, .7, .5, .6, .4, .4, .3], [.10, .09, .08, .07, .06, .05, .05, .04], .24, .08, .008, r) * .5
        y += np.pad(burst(r, .05, .020, biquad("high", 2200), biquad("low", 11000)), (0, len(y) - int(.05 * SR))) * 1.1
        y *= g * .55
    return y * ramp(len(y), 15, 900)


_plucks = {}


def pluck(m, dur, take, courses=3, bright=1.0, t60=1.5, pos=.16, cents=3.0, kmax=34, click=1.0, damp=None):
    """A string (its harmonics, a little stretched) in one to three courses, with the plectrum's click"""
    key = (m, dur, take, courses, bright, t60, pos, cents, kmax, click, damp)
    if key in _plucks:
        return _plucks[key]
    r = rng_of("pluck%s" % (key,))
    f, n = float(hz(m)), int(dur * SR)
    t = np.arange(n) / SR
    y = np.zeros(n)
    life = t60 * (330 / f) ** .35
    for c in range(courses):
        ff = f * 2 ** (r.normal(0, cents) / 1200) if courses > 1 else f
        ph = TAU * (t + .010 * .02 * (1 - np.exp(-t / .02)))
        for k in range(1, int(min(kmax, 13500 / f)) + 1):
            a = abs(np.sin(np.pi * k * pos * (1 + .05 * r.normal()))) / k ** (1.35 - .45 * bright)
            y += a * np.exp(-6.9 * t / (life / (1 + .20 * (k - 1)))) * np.sin(ff * k * np.sqrt(1 + 1.8e-4 * k * k) * ph + r.uniform(-.4, .4))
    y /= courses ** .7
    y[:960] += burst(r, .02, .009, biquad("band", 3100, .8)) * .55 * click
    if damp:
        y *= np.exp(-np.maximum(t - damp, 0) / .025)
    _plucks[key] = y * ramp(n, 24, 1200)
    return _plucks[key]


# ---- voices
FORMANTS = {"a": (760, 1250, 2650, 3600), "e": (520, 1880, 2550, 3600), "i": (300, 2250, 2950, 3700), "o": (480, 880, 2550, 3400), "u": (330, 760, 2350, 3300), "@": (520, 1350, 2500, 3500)}


def voice(dur, pitch, vowels, loud, r, tract=1.0, breath=.08, jitter=.006, rough=0.0, top=5200, slope=1.0):
    """pitch, loud: [(s, value)]; vowels: [(s, letter)]. Harmonics under moving formants, breath through the same mouth"""
    n = int(dur * SR)
    slow = 240                                                                                     # the mouth moves 200 times a second at most
    tc = np.arange(0, n + slow, slow) / SR
    f = np.interp(tc, [p[0] for p in pitch], [p[1] for p in pitch])
    wob = np.convolve(r.normal(size=len(tc) + 8), np.ones(3) / 3, "same")[:len(tc)]
    f = f * (1 + jitter * wob) * (1 + .010 * np.sin(TAU * 5.4 * tc + r.uniform(0, 6)))
    F = np.stack([np.interp(tc, [v[0] for v in vowels], [FORMANTS[v[1]][i] for v in vowels]) for i in range(4)]) * tract
    B = np.array([95, 130, 190, 260])[:, None]
    at = lambda x: np.interp(np.arange(n), np.arange(len(tc)) * slow, x)
    mouth = lambda q: (np.array([1, .62, .34, .20])[:, None] / np.sqrt(1 + ((q - F) / (B * .75)) ** 2)).sum(0) + .015
    fa = at(f)
    ph = TAU * np.cumsum(fa) / SR
    y = np.zeros(n)
    for k in range(1, int(top / f.min()) + 1):
        a = mouth(f * k) / k ** slope * (f * k < top * 1.3)
        y += at(a) * np.sin(k * ph)
    if rough:                                                                                      # every pulse of the throat has its own strength
        cyc = ph / TAU
        s = r.random(int(cyc[-1]) + 3)
        i = cyc.astype(int)
        w = np.clip((cyc - i) * 5, 0, 1)
        y *= 1 - rough * (s[i] * (1 - w) + s[i + 1] * w)
    noise = np.zeros(n)
    w = r.normal(size=n)
    mid = F[:, len(tc) // 2]
    for i in range(4):
        noise += filt(w, biquad("band", mid[i], mid[i] / (B[i, 0] * 2.2))) * [1, .9, .8, .7][i]
    return (y + breath * 3 * noise) * curve(loud, n)


def crowd(n, sounds):
    y = np.zeros(n)
    for at, s, g in sounds:
        i = int(at * SR)
        k = min(len(s), n - i)
        if k > 0:
            y[i:i + k] += s[:k] * g
    return y


def hey(r, people=6, dur=.30):
    out = []
    for _ in range(people):
        p = r.uniform(150, 300)
        tr = 1.0 if p < 215 else 1.14
        s = voice(dur, [(0, p * .95), (.06, p * 1.25), (.16, p * 1.18), (dur, p * .8)], [(0, "@"), (.05, "e"), (.15, "e"), (.24, "i"), (dur, "i")],
                  [(0, 0), (.012, .15), (.035, .30), (.055, 1), (.17, .9), (dur, 0)], r, tr * r.uniform(.96, 1.05), .10, .010, .15)
        h = burst(r, .07, .10, biquad("band", 1500, .7), biquad("high", 700), attack=.012) * .8
        s[:len(h)] += h * ramp(len(h), 200, 1200)
        out.append((abs(r.normal(0, .010)), s, r.uniform(.7, 1)))
    return crowd(int((dur + .05) * SR), out) / people ** .7


# ---- lines: "A4 2 G4 1 - 2" = note (or rest) and its length in sixteenths; a bar has sixteen
def midi(s):
    o = 1 + ("b" in s[1:]) + ("#" in s)
    return NOTE[s[0]] + (1 if "#" in s else -1 if "b" in s[1:] else 0) + 12 * (int(s[o]) + 1)


def line(first_bar, bars):
    """-> [(start in sixteenths, length, midi, marks)]"""
    out = []
    for i, bar in enumerate(bars):
        p, at = bar.split(), (first_bar + i) * 16
        assert sum(int(q) for q in p[1::2]) == 16, (first_bar + i + 1, bar, sum(int(q) for q in p[1::2]))
        for name, k in zip(p[::2], p[1::2]):
            if name != "-":
                out.append((at, int(k), midi(name.rstrip("!'")), name[len(name.rstrip("!'")):]))
            at += int(k)
    return out


CR = 48                                                                                            # control rate: every millisecond
NC = N // CR


def smooth_ring(x, ms):
    w = np.hanning(int(ms) + 2)[1:-1]
    return np.fft.irfft(np.fft.rfft(x) * np.fft.rfft(np.pad(w / w.sum(), (0, len(x) - len(w)))), len(x))


def to_audio(c):
    return np.interp(np.arange(N) / CR, np.arange(NC + 1), np.append(c, c[0]))


def blow(notes, partials, r, glide=28, attack=20, legato=.45, vib=(5.4, 16), scoop=0.0, sour=0.0, turn=.5, bright=.10, breath=.02, swell=.15, late=0.0, gap=0, noise=(1500, 6000), squeak=0.0, cents=0.0):
    """One player on a wind or bowed instrument over the whole ring. partials: strength of every harmonic at (its number, its frequency)"""
    ms = S16 / CR
    pitch, level = np.full(NC, np.nan), np.zeros(NC)
    shake = np.zeros(NC)
    notes = sorted(notes)
    for j, (at, k, m, marks) in enumerate(notes):
        a = int(round(at * ms + late * 1000 + r.normal(0, 3 if turn else 6)))
        n = int(k * ms)
        t = np.arange(n)
        p = np.full(n, float(m)) + (sour * r.normal() + cents) / 100
        if scoop:
            p -= scoop / 100 * np.exp(-t / 28.0) * r.uniform(.5, 1.3)
        if turn and k >= 2 and r.random() < turn:                                                  # the short beat from the note above
            q = 8 if k < 4 else int(r.integers(6, 20))
            p[q:q + 42] += r.choice([1, 2])
        lv = (.80 + swell * np.sin(np.pi * np.minimum(t / n, 1))) * r.uniform(.90, 1.04) * (1.08 if at % 4 == 0 else 1)
        lv = np.full(n, lv) if np.isscalar(lv) else lv
        same = j and notes[j - 1][2] == m
        joined = j and notes[j - 1][0] + notes[j - 1][1] == at
        lv[:13] *= .05 if (same or not joined) else legato
        if gap:
            lv[-gap:] = 0
        if "'" in marks:
            lv[int(n * .55):] = 0
        if "!" in marks:                                                                           # the reed slips: a squeak
            z = np.linspace(0, 1, n)
            p += 12 * np.clip((z - .15) * 8, 0, 1) + 2.5 * np.sin(z * 40) * z + 3 * z
            lv *= 1.1 * (1 - z ** 3)
        i = (a + t) % NC
        pitch[i], level[i] = p, lv
        if k >= 3:
            shake[i] = np.clip((t - 150) / 180, 0, 1) * np.clip((n - t) / 40, 0, 1)
    ok = np.flatnonzero(~np.isnan(pitch))                                                          # through a rest the last note stays in the fingers
    last = ok[np.searchsorted(ok, np.arange(NC), side="right") - 1]
    pitch = pitch[last]
    pitch = smooth_ring(pitch, glide)
    rate = round(vib[0] * 32) / 32
    pitch = pitch + shake * vib[1] / 100 * np.sin(TAU * rate * np.arange(NC) / 1000 + r.uniform(0, TAU))
    pitch += smooth_ring(r.normal(size=NC), 60) * .25                                              # never quite still
    level = np.clip(smooth_ring(level, attack), 0, None)
    f = to_audio(hz(pitch))
    f *= round(f.sum() / SR) / (f.sum() / SR)                                                      # whole turns: the wave closes too
    ph = TAU * np.cumsum(f) / SR
    fc = hz(pitch)
    y = np.zeros(N)
    for k in range(1, 40):
        if k * fc.min() > 15000:
            break
        a = partials(k, fc * k) * level ** (1 + bright * (k - 1)) * np.clip((17000 - fc * k) / 3000, 0, 1)
        if a.max() < 2e-4:
            continue
        y += to_audio(a) * np.sin(k * ph)
    w = filt(r.normal(size=N), biquad("high", noise[0]), biquad("low", noise[1]), loop=True)
    return y + breath * w * to_audio(level ** .8)


def clarinet(k, f):
    odd = [1, .62, .40, .26, .17, .11, .075, .05, .034, .022]
    if k % 2:
        a = odd[k // 2] if k // 2 < len(odd) else .015 / (k / 20)
    else:
        a = [.10, .13, .12, .10, .07, .05, .035, .02, .012][min(k // 2 - 1, 8)]
    return a * (1 + .5 * np.exp(-((f - 1500) / 500) ** 2))


def zurna(k, f):
    body = 1.0 * np.exp(-((f - 1150) / 420) ** 2) + .85 * np.exp(-((f - 2750) / 700) ** 2) + .35 * np.exp(-((f - 4500) / 1200) ** 2)
    return (.16 + body) / k ** .35


def bowed(k, f):
    return (1 / k ** 1.05) * (1 + .6 * np.exp(-((f - 1300) / 500) ** 2)) * np.exp(-f / 5200)


def tuba(k, f):
    return [1, .85, .60, .38, .22, .13, .08, .05, .03][k - 1] if k < 10 else 0.0 * f.mean()


def beats(track, text, first_bar, kit, r, gain=1.0, loose=.0035):
    """One bar of sixteen signs; r = two quick thirty-seconds"""
    text = text.replace(" ", "")
    assert len(text) == 16, text
    for i, c in enumerate(text):
        if c == ".":
            continue
        at = (first_bar * 16 + i) * S16
        weight = (1.0 if i % 8 == 0 else .92 if i % 4 == 0 else .80) * r.uniform(.86, 1.06)
        for q, name in (((0, "k"), (.5, "k")) if c == "r" else ((0, c),)):
            s = kit[name]
            track.put(s[int(r.integers(len(s)))], at + q * S16 + r.normal(0, loose) * SR, gain * weight * (r.uniform(.6, .85) if c == "r" else 1))


# ---- master
def loudness(x):
    """LUFS of a loop (BS.1770 weighting, one channel)"""
    k = [([1.53512485958697, -2.69169618940638, 1.19839281085285], [1, -1.69065929318241, .73248077421585]), ([1, -2, 1], [1, -1.99004745483398, .99007225036621])]
    return -.691 + 10 * np.log10((filt(x, *k, loop=True) ** 2).mean())


def master(x, lufs=-16.0, ceiling=-1.5):
    x = filt(x, biquad("high", 42), biquad("peak", 75, .8, -3.5), biquad("peak", 300, .8, -1.5), biquad("peak", 5000, .5, 2.0), loop=True)
    drive = db(lufs - loudness(x))
    for _ in range(6):                                                                             # finds the gain that ends at the wanted loudness
        y = np.tanh(x * drive * .55) / .55                                                         # rounds only the tops
        top = np.abs(y).reshape(-1, CR).max(1)                                                     # a limiter that looks 4 ms ahead, round the ring
        g = np.minimum(1, db(ceiling) / np.maximum(np.max([np.roll(top, i) for i in range(-4, 5)], 0), 1e-9))
        y = y * to_audio(smooth_ring(g, 7))
        drive *= db(lufs - loudness(y))
    y = y - y.mean()
    return y * min(1, db(ceiling) / np.abs(y).max())


# ---- the dancer's tune: hicaz on D (D Eb F# G A Bb/B C)
A1 = ["A4 2 G4 1 F#4 1 G4 2 A4 2 Bb4 2 A4 2 G4 2 F#4 2", "G4 2 F#4 1 Eb4 1 F#4 2 G4 2 A4 4 - 2 A4 1 Bb4 1", "C5 2 Bb4 1 A4 1 Bb4 2 A4 2 G4 2 A4 1 G4 1 F#4 2 Eb4 2", "F#4 2 G4 1 F#4 1 Eb4 2 D4 2 D4 4 - 4"]
A2 = ["A4 1 Bb4 1 A4 1 G4 1 F#4 2 G4 2 A4 2 Bb4 2 A4 1 G4 1 F#4 2", "G4 1 A4 1 G4 1 F#4 1 Eb4 2 F#4 2 A4 4 - 2 A4 1 B4 1", "C5 2 D5 2 C5 1 B4 1 A4 2 C5 2 Bb4 1 A4 1 G4 2 A4 2", "Bb4 1 A4 1 G4 1 F#4 1 G4 2 A4 2 D5 6 - 2"]
B1 = ["D5 3 D5 1 D5 2 Eb5 2 D5 2 C5 2 Bb4 2 A4 2", "C5 2 Bb4 2 A4 2 G4 2 A4 6 - 2", "Bb4 3 Bb4 1 Bb4 2 C5 2 Bb4 2 A4 2 G4 2 F#4 2", "G4 2 A4 1 G4 1 F#4 2 Eb4 2 D4 6 - 2"]
CALL = ["D4 1 Eb4 1 F#4 1 G4 1 A4 4 - 8", "F#4 1 G4 1 A4 1 Bb4 1 C5 4 - 8", "D5 1 C5 1 Bb4 1 A4 1 C5 1 Bb4 1 A4 1 G4 1 Bb4 1 A4 1 G4 1 F#4 1 A4 1 G4 1 F#4 1 Eb4 1", "D4 2 - 2 A4 2 - 2 D4 2 - 2 F#4 2 G4 2"]
REPLY = ["- 8 A4 1 G4 1 F#4 1 G4 1 A4 4", "- 8 C5 1 Bb4 1 A4 1 Bb4 1 C5 4"]
FILLS = [(3, "- 12 D4 1 F#4 1 G4 1 A4 1"), (7, "- 12 D5 1 C5 1 Bb4 1 A4 1"), (9, "- 8 A4 1 Bb4 1 A4 1 G4 1 F#4 1 G4 1 A4 1 Bb4 1"), (11, "- 8 D4 1 Eb4 1 F#4 1 G4 1 A4 1 G4 1 F#4 1 Eb4 1")]
CHORDS = ["D", "D", "Cm", "D", "D", "D", "Cm", "D", "Gm", "Cm", "Gm", "D", "D", "Cm", "Gm", "D"]
TONES = {"D": (62, 66, 69), "Cm": (60, 63, 67), "Gm": (62, 67, 70)}
ROOT_OF = {"D": 38, "Cm": 36, "Gm": 43}


def dancer():
    r = rng_of("dancer")
    drum, small, keys, low, pad = Ring(), Ring(), Ring(), Ring(), Ring()
    kit = {k: [darbuka(k, r) for _ in range(7)] for k in "DTkS"}
    bars = ["D.TkkkT.D.kkT.kk", "D.T.k.TkD.kkT.kk", "D.TkkkT.D.kkT.kk", "D.T.k.TkD.TkSrrr",
            "D.TkkkT.D.kkT.rk", "D.T.k.TkD.kkT.kk", "D.TkkkTkD.kkT.kk", "D.T.D.T.DkTkSkrr",
            "DkkTkkTkD.kTkkTk", "DkkTkkTkD.kTkkTr", "DkkTkkTkD.kTkkTk", "DkkTkkTkDkrrSkrr",
            "D.T.k.T.DkTkrkTk", "D.T.k.T.DkTkrkTk", "D.TkD.TkD.TkD.Tk", "D..kS..kD.rrTkrr"]
    for b, text in enumerate(bars):
        beats(drum, text, b, kit, r)
    zils = {"o": [zil(True, r) for _ in range(5)], "c": [zil(False, r) for _ in range(5)]}
    jingle = {"j": [riq(r) for _ in range(9)]}
    hands = {"x": [clap(r, 4) for _ in range(6)]}
    for b in range(16):
        beats(small, "o.cco.cco.cco.cc" if b not in (12, 13, 15) else "o...o...o.cco.cc", b, zils, r, .34 if b < 8 else .42)
        beats(small, "j.jjj.jjj.jjj.jj", b, jingle, r, .40)
        if b >= 4 and b != 15:
            beats(small, "....x.......x..." if b < 12 else "....x.......x.x.", b, hands, r, .42 if b < 8 else .55, .006)

    lead = blow(line(0, A1) + line(4, A2) + line(12, CALL) + sum((line(b, [t]) for b, t in FILLS[2:]), []), clarinet, rng_of("clarinet"), scoop=35, turn=.55, breath=.05, vib=(5.3, 17))
    strings = np.zeros(N)
    notes = line(8, B1)
    for v in range(6):                                                                             # six players, the lower three an octave down
        q = rng_of("fiddle%d" % v)
        strings += blow([(a, k, m - (12 if v > 2 else 0), s) for a, k, m, s in notes], bowed, q, glide=34, attack=46, legato=.7, vib=(5.0 + .25 * v, 15), sour=5, turn=.25 if v == 0 else 0, breath=.02, late=.004 * v, cents=(-7, 4, 8, -5, 6, -2)[v], bright=.04)
    soft = np.zeros(N)
    for v in range(3):                                                                             # long quiet chords under the clarinet
        q = rng_of("pad%d" % v)
        chord = [(b * 16, 15 if b != 15 else 10, TONES[CHORDS[b]][v] + (12 if v == 0 else 0), "") for b in range(16) if not 8 <= b < 12]
        soft += blow(chord, bowed, q, glide=60, attack=170, vib=(4.8 + .3 * v, 12), sour=4, turn=0, breath=.02, cents=(-5, 3, 6)[v], bright=.02)

    # kanun: with the clarinet an octave up, the answers alone, the fills; long notes are struck again in sixteenths
    for notes, g in ((line(0, A1) + line(4, A2) + line(14, CALL[2:]), .50), (line(8, B1), .60), (line(12, REPLY), 1.0), (sum((line(b, [t]) for b, t in FILLS), []), .85)):
        for at, k, m, _ in notes:
            hits = [0] if k < 4 else list(range(0, k, 1))
            for h in hits:
                take = int(r.integers(3))
                keys.put(pluck(m + 12, 1.1, take, 3, 1.0, 1.5), (at + h) * S16 + r.normal(0, .004) * SR, g * (1 if h == 0 else .42 + .10 * (h % 2 == 0)) * r.uniform(.85, 1.1))
    # saz: short chords on the off-beats
    for b in range(16):
        if b == 15:
            continue
        for s in (2, 6, 10, 14):
            for i, m in enumerate(TONES[CHORDS[b]]):
                pad.put(pluck(m, .35, int(r.integers(2)), 2, .8, 1.0, .12, 4.0, damp=.085), (b * 16 + s) * S16 + (.007 * i + r.normal(0, .003)) * SR, .40 * r.uniform(.8, 1.1))
    # bass: with the dums
    for b in range(16):
        c, nxt = ROOT_OF[CHORDS[b]], ROOT_OF[CHORDS[(b + 1) % 16]]
        steps = [(0, c, .55), (6, c + 12, .28), (8, c, .50), (12, c + 7, .30), (14, nxt + (1 if nxt == 38 and b % 2 else -1 if nxt != c else 7), .24)]
        if b == 15:
            steps = [(0, c, .35), (4, c + 7, .35), (8, c, .35), (12, c + 4, .25), (14, c + 5, .25)]
        for s, m, d in steps:
            low.put(pluck(m, d + .12, 0, 1, .35, 1.6, .24, 0, 12, .35, damp=d), (b * 16 + s) * S16 + r.normal(0, .003) * SR, 1.0 if s % 8 == 0 else .75)

    norm = lambda x, d: x / np.sqrt((x ** 2).mean()) * db(d)
    keys_ = filt(keys.x, biquad("high", 260), biquad("peak", 2400, .8, 2), loop=True)
    dry = norm(drum.x, -14.5) + norm(low.x, -17.5) + norm(small.x, -25.0)
    wet = norm(filt(lead, biquad("high", 180), biquad("peak", 1700, .9, 2), loop=True), -17.0) + norm(keys_, -20.5) + norm(filt(strings, biquad("high", 200), biquad("low", 7500), loop=True), -22.0) + norm(filt(pad.x, biquad("high", 220), loop=True), -26.0) + norm(filt(soft, biquad("high", 250), biquad("low", 3500), loop=True), -28.0)
    return master(room(dry, .7, .16, 11, True) + room(wet, 1.1, .30, 12, True))


# ---- dayi's tune: a village wedding in A, two zurnas and a big drum
W1 = ["E5 2 E5 1 D5 1 E5 2 G5 2 E5 2 D5 2 C5 2 D5 2", "E5 2 D5 1 C5 1 B4 2 C5 2 A4 4 - 2 A4 1 B4 1", "C5 2 C5 1 B4 1 C5 2 E5 2 D5 2 C5 2 B4 2 C5 2", "D5 2 C5 1 B4 1 C5 2 B4 2 A4 6 - 2"]
W2 = ["E5 1 F#5 1 E5 1 D5 1 E5 2 G5 2 A5 3 G5 1 E5 2 D5 2", "E5 2 D5 1 C5 1 B4 2 C5 2 A4 4 - 1 A4 1 C5 1 D5 1", "E5' 2 - 1 E5 1 D5' 2 - 1 D5 1 C5' 2 - 1 C5 1 B4 2 C5 2", "D5 1 C5 1 B4 1 C5 1 B4 2 G4 2 A4 4 A4! 2 - 2"]
W3 = ["A5 4 G5 2 A5 2 G5 2 E5 2 G5 4", "G5 3 F#5 1 E5 2 D5 2 E5 6 - 2", "D5 2 E5 1 D5 1 C5 2 D5 2 E5 2 D5 2 C5 2 B4 2", "C5 1 D5 1 C5 1 B4 1 A4 2 B4 2 A4 6 - 2"]
W4 = ["A4 1 B4 1 C5 1 D5 1 E5 4 - 8", "D5 1 C5 1 B4 1 C5 1 A4 4 - 8", "E5 1 E5 1 G5 2 E5 1 D5 1 C5 2 D5 1 D5 1 E5 2 D5 1 C5 1 B4 2", "A4' 2 - 2 A4' 2 - 2 A4' 2 E5! 2 - 2 D5 2"]
WCH = ["Am", "Am", "Am", "Am", "Am", "Am", "G", "Am", "Am", "G", "G", "Am", "Am", "Am", "G", "Am"]


def dayi():
    r = rng_of("dayi")
    drum, small, pad, low = Ring(), Ring(), Ring(), Ring()
    kit = {k: [davul(k, r) for _ in range(6)] for k in "BSs"}
    bars = ["B..sS.s.B..sS.ss", "B..sS.s.B.BsS.ss", "B..sS.s.B..sS.ss", "B..sS.s.B.BsS.SS"] * 3 + ["B..sS.s.B.B.B.ss", "B..sS.s.B.B.B.ss", "B.ssB.ssB.ssB.ss", "B..sB..sB.ssSsSS"]
    for b, text in enumerate(bars):
        beats(drum, text, b, kit, r, 1.0, .005)
    hands = {"x": [clap(r, 5) for _ in range(8)]}
    shouts = [hey(r, 6) for _ in range(5)]
    for b in range(16):
        beats(small, "....x.......x..." if b < 4 else "..x...x...x...x." if 8 <= b < 12 else "x...x...x...x...", b, hands, r, .8, .009)
        for s in ((8, 10, 12) if b in (12, 13) else (14,) if b % 2 else (6,) if b >= 8 else ()):
            small.put(shouts[int(r.integers(5))], (b * 16 + s) * S16 + r.normal(0, .006) * SR, 1.15 if b in (12, 13) else .7)
    tune = line(0, W1) + line(4, W2) + line(8, W3) + line(12, W4)
    one = blow(tune, zurna, rng_of("zurna1"), glide=26, attack=16, legato=.35, vib=(6.1, 38), scoop=110, sour=16, turn=.45, bright=.05, breath=.05, noise=(2500, 9000))
    two = blow([(a, k, m, s) for a, k, m, s in tune if "!" not in s], zurna, rng_of("zurna2"), glide=40, attack=22, legato=.4, vib=(5.2, 30), scoop=160, sour=24, turn=.15, bright=.05, breath=.05, late=.022, cents=-21, noise=(2500, 9000))
    drone = blow([(b * 16, 15, 57, "") for b in range(16)], zurna, rng_of("dem"), glide=60, attack=90, vib=(4.6, 14), sour=9, turn=0, bright=.03, breath=.05)
    oom = []
    for b in range(16):
        c = {"Am": 45, "G": 43}[WCH[b]]
        oom += [(b * 16, 3, c, ""), (b * 16 + 4, 2, c - 5, ""), (b * 16 + 8, 3, c, ""), (b * 16 + 12, 2, c - 5, "")] if b != 15 else [(b * 16, 2, c, ""), (b * 16 + 4, 2, c - 5, ""), (b * 16 + 8, 2, c, ""), (b * 16 + 12, 2, c - 5, ""), (b * 16 + 14, 2, c - 1, "")]
        for s in (2, 6, 10, 14):                                                                   # and the saz: pah
            for i, m in enumerate({"Am": (57, 60, 64), "G": (55, 59, 62)}[WCH[b]]):
                pad.put(pluck(m, .35, int(r.integers(2)), 2, 1.0, 1.0, .12, 7.0, damp=.08), (b * 16 + s) * S16 + (.008 * i + r.normal(0, .005)) * SR, r.uniform(.8, 1.1))
    low.x += blow(oom, tuba, rng_of("tuba"), glide=30, attack=30, vib=(5, 0), scoop=60, sour=9, turn=0, bright=.18, breath=.02, gap=20, noise=(200, 1200))
    norm = lambda x, d: x / np.sqrt((x ** 2).mean()) * db(d)
    dry = norm(drum.x, -14.5) + norm(low.x, -18.5)
    wet = norm(filt(one, biquad("high", 300), biquad("low", 7500), loop=True), -18.0) + norm(filt(two, biquad("high", 300), biquad("low", 6500), loop=True), -23.0) + norm(filt(drone, biquad("high", 200), biquad("low", 3000), loop=True), -32.0) + norm(filt(pad.x, biquad("high", 200), loop=True), -25.0) + norm(small.x, -22.0)
    return master(room(dry, .8, .20, 21, True) + room(wet, 1.2, .32, 22, True))


# ---- effects
def shot(x, dur, wet=.12, size=.45, seed=5, out=.06, peak=-3.0, first=.0008):
    n = int(round(dur * SR))
    x = np.pad(x, (0, max(0, n - len(x))))[:n]
    x = filt(room(x, size, wet, seed) if wet else x, biquad("high", 35))
    x = x * ramp(n, first * SR, out * SR)
    return x / np.abs(x).max() * db(peak)


def record_scratch(r):
    path = os.path.join(OUT, "MUS_Club_Dancer_Loop.wav")
    x = A.to_mono(A.read_wav(path)[0]) if os.path.exists(path) else dancer()
    n = int(.8 * SR)
    v = curve([(0, 1), (.075, 1), (.105, 0), (.15, -5.5), (.205, -.4), (.215, .2), (.262, 5.0), (.315, .3), (.325, -.3), (.375, -6.5), (.45, -.3), (.462, .3), (.53, 3.2), (.60, 0), (.8, 0)], n)
    pos = 9.02 * SR + np.cumsum(v)
    read = lambda s: np.interp(pos, np.arange(len(s)), s)
    music = read(x) * .55 + read(filt(x, biquad("band", 1300, .8))) * 1.3                          # the needle hears the middle best
    groove = filt(r.normal(size=16 * SR), biquad("band", 800, .6), biquad("high", 300))            # the groove itself, drawn under the needle
    y = (music * np.clip(np.abs(v), 0, 1) ** .5 * .8 + read(groove) * np.clip(np.abs(v) - 1.05, 0, 3) * .24)
    y = filt(np.tanh(y * 1.7), biquad("low", 7500))
    y += crowd(n, [(.60, modes([88, 143, 210], [1, .5, .3], [.16, .10, .07], .19), .55), (.60, burst(r, .05, .02, biquad("low", 2500)), .35)])
    return shot(y, .8, .06, .3)


def snare(r):
    y = modes([186 * (1 + .01 * r.normal()), 331, 512], [.8, .5, .25], [.10, .08, .06], .16, .15, .01, r)
    return (y + burst(r, .16, .11, biquad("high", 1400), biquad("low", 10500)) * .85) * ramp(len(y), 8, 700)


def crash(r, dur):
    t = np.arange(int(dur * SR)) / SR
    y = np.zeros(len(t))
    for f in 330 * (15000 / 330) ** (r.random(110) ** .75):
        d = 1.9 * (900 / max(f, 900)) ** .45 * r.uniform(.6, 1.2)
        y += r.uniform(.3, 1) * np.exp(-6.9 * t / d) * np.clip(t / (.0008 + 6 / f), 0, 1) * np.sin(TAU * f * t + r.uniform(0, TAU))
    y = y / np.abs(y).max()
    hiss = burst(r, dur, 1.1, biquad("high", 4200))
    return y * .8 + hiss / np.abs(hiss).max() * .9


def drum_roll(r):
    hits, t, i = [], 0.0, 0
    kit = [snare(r) for _ in range(9)]
    while t < 1.19:
        g = .16 + .62 * (t / 1.19) ** 1.7
        hits.append((t + abs(r.normal(0, .0016)), kit[int(r.integers(9))], g * r.uniform(.8, 1.08) * (1 if i % 2 else .88)))
        t += .049 - .012 * t / 1.19
        i += 1
    boom = modes([64, 97, 141], [1, .5, .3], [.42, .25, .16], .6, .7, .02)
    y = crowd(2 * SR, hits + [(1.235, crash(r, .765), 1.7), (1.235, boom, .75), (1.235, kit[0], .9)])
    return shot(np.tanh(y * 1.1), 2.0, .16, .7, out=.30)


def cheer(r):
    out = []
    for i in range(13):
        p = r.uniform(170, 330)
        tr = 1.0 if p < 230 else 1.15
        d = r.uniform(.8, 1.35)
        kind = i % 3
        loud = [(0, 0), (.05, .8), (d * .4, 1), (d * .75, .7), (d, 0)]
        if kind == 0:
            s = voice(d, [(0, p), (d * .35, p * 1.9), (d * .7, p * 1.75), (d, p * 1.2)], [(0, "u"), (d * .4, "u"), (d, "o")], loud, r, tr, .06, .008)
        elif kind == 1:
            s = voice(d, [(0, p * 1.1), (d * .3, p * 1.5), (d, p * 1.05)], [(0, "i"), (.10, "e"), (.3, "a"), (d, "a")], loud, r, tr, .08, .010, .10)
        else:
            s = voice(d, [(0, p * 1.2), (.1, p * 1.6), (d * .6, p * 1.45), (d, p)], [(0, "@"), (.08, "e"), (d * .7, "e"), (d, "i")], loud, r, tr, .08, .010, .10)
        out.append((r.uniform(0, .38), s, r.uniform(.5, 1)))
    for _ in range(64):                                                                            # everyone claps as they like
        t = r.beta(1.6, 2.0) * 1.75
        c = clap(r, 1)
        out.append((t, c + .9 * filt(c, biquad("high", 1500)), r.uniform(.9, 2.0)))
    n = int(.62 * SR)
    f = curve([(0, 1750), (.10, 2500), (.22, 2450), (.30, 1900), (.42, 2900), (.62, 2300)], n)
    whistle = np.sin(TAU * np.cumsum(f) / SR + .5 * np.sin(TAU * 27 * np.arange(n) / SR)) * curve([(0, 0), (.03, 1), (.24, .8), (.28, .15), (.33, 1), (.52, .7), (.62, 0)], n)
    out.append((.45, whistle, .42))
    return shot(filt(np.tanh(crowd(2 * SR, out) * .45), biquad("peak", 3000, .6, 4)), 2.0, .30, .9, out=.45)


def boo(r):
    out = []
    for i in range(11):
        p = r.uniform(135, 290)
        d = r.uniform(.95, 1.30)
        s = voice(d, [(0, p * 1.12), (.16, p * 1.18), (d * .55, p * .92), (d, p * .66)], [(0, "a"), (d * .45, "a"), (d * .8, "@" if i % 2 else "o"), (d, "o")],
                  [(0, 0), (.07, .9), (d * .35, 1), (d * .7, .65), (d, 0)], r, 1.0 if p < 215 else 1.14, .09, .009, .12)
        out.append((abs(r.normal(0, .07)), s, r.uniform(.6, 1)))
    return shot(filt(np.tanh(crowd(int(1.5 * SR), out) * .5), biquad("peak", 2800, .6, 4)), 1.5, .28, .8, out=.25)


def money(r, k):
    n = int(.35 * SR)
    t = np.arange(n) / SR
    snap = [.045, .060, .038][k - 1]
    rub = filt(r.normal(size=n), biquad("band", 3300 + 500 * k, .8), biquad("high", 1200)) * np.exp(-((t - snap * .55) / (snap * .35)) ** 2) * .9        # over the wad
    grain = np.convolve((r.random(n) > .994) * r.normal(size=n), np.exp(-np.arange(60) / 12.0), "same")
    rub += filt(grain, biquad("high", 1800)) * np.exp(-((t - snap * .6) / (snap * .45)) ** 2) * 1.4
    crack = np.zeros(n)
    i = int(snap * SR)
    b = burst(r, .05, .022, biquad("high", 900), biquad("peak", 2600 + 300 * k, 1.2, 9)) * 1.5 + burst(r, .05, .035, biquad("band", 620, 1.0)) * 1.0
    crack[i:i + len(b)] = b
    f = 46 - 26 * np.clip((t - snap) / .28, 0, 1) + 2 * k                                          # the note flutters off, slower and slower
    flap = np.clip(np.sin(TAU * np.cumsum(f) / SR), 0, 1) ** 2.5 * np.exp(-np.maximum(t - snap, 0) / .13) * (t > snap)
    flap = filt(r.normal(size=n), biquad("band", 1900, .6), biquad("high", 500)) * flap * 1.1
    return shot(np.tanh((rub * 2.0 + crack * .8 + flap * 2.6) * .32), .35, .05, .25, out=.05)


def coins(r):
    out = []
    for c in range(5):
        base = r.uniform(2900, 4600)
        fr = base * np.array([1, 1.59, 2.23, 2.78, 3.41]) * (1 + .01 * r.normal(size=5))
        t, gap, g = .02 + .055 * c + r.uniform(0, .03), r.uniform(.10, .16), 1.0
        while t < .70 and gap > .012:
            life = r.uniform(.20, .42)
            s = modes(np.r_[fr, fr[:3] * 1.006], r.uniform(.3, 1, 8) * np.array([1, .9, .8, .5, .4, .6, .6, .5]), life / np.array([1, 1.2, 1.5, 1.9, 2.4, 1, 1.2, 1.5]), .45, rng=r)
            s[:240] += burst(r, .005, .003, biquad("high", 5000)) * 1.2
            out.append((t, s * ramp(len(s), 6, 900), g * r.uniform(.7, 1)))
            t += gap
            gap *= r.uniform(.60, .74)
            g *= .72
    return shot(crowd(int(.8 * SR), out), .8, .10, .35, out=.12)


def soda(r):
    n = SR
    t = np.arange(n) / SR
    y = crowd(n, [(.010, modes([1480, 2960, 4700, 6900], [.8, 1, .7, .4], [.05, .04, .03, .02], .07, rng=r), .35), (.045, burst(r, .05, .018, biquad("band", 2300, .7)), 2.0), (.045, modes([310, 620], [1, .6], [.06, .04], .08), .45)])
    u = np.maximum(t - .048, 0)
    gas = np.clip(u / .004, 0, 1) * (1.0 * np.exp(-u / .07) + .55 * np.exp(-u / .26))
    y += filt(r.normal(size=n), biquad("high", 1900), biquad("peak", 4600, .9, 7), biquad("low", 9500)) * gas * .60
    y += filt(r.normal(size=n), biquad("band", 1100, .7)) * np.exp(-u / .030) * (u > 0) * .6
    fizz = (r.random(n) < .012 * np.exp(-u / .45) * (u > .03)) * r.uniform(.2, 1, n) * r.choice([-1, 1], n)
    y += filt(np.convolve(fizz, np.exp(-np.arange(40) / 7.0) * np.cos(np.arange(40) * 1.0), "same"), biquad("high", 3500)) * .75
    return shot(y, 1.0, .06, .3, out=.25)


def drops(r, n, count, span, low, high, size):
    """Bubbles in a liquid: short tones that climb"""
    out = []
    for _ in range(count):
        at = r.uniform(*span)
        k = (at - span[0]) / (span[1] - span[0])
        f = (low + (high - low) * k) * 2 ** r.normal(0, .42)
        d = np.clip(size * r.uniform(.6, 1.6) * (900 / f) ** .5, .008, .08)
        t = np.arange(int(d * 2.2 * SR)) / SR
        s = np.sin(TAU * f * (t + t * t * r.uniform(1.5, 6))) * np.exp(-t / (d * .42)) * np.clip(t / .0015, 0, 1)
        out.append((at, s * ramp(len(s), 5, 100), r.uniform(.2, 1) ** 1.5))
    return crowd(n, out)


def pour(r):
    n = int(1.2 * SR)
    t = np.arange(n) / SR
    run = curve([(0, 0), (.05, .9), (.15, 1), (.85, .9), (.97, .25), (1.05, 0), (1.2, 0)], n)
    y = drops(r, n, 210, (.03, .98), 520, 1250, .035) * run ** .5 * .8
    w = r.normal(size=n)
    y += filt(w, biquad("band", 3600, .5), biquad("high", 900)) * run * .42
    steps = 9                                                                                      # the glass fills up: its note climbs
    for i in range(steps):
        c = .05 + i * .9 / (steps - 1)
        y += filt(w, biquad("band", 620 * 2.3 ** (i / (steps - 1)), 9)) * np.clip(1 - np.abs(t - c) / (.9 / (steps - 1)), 0, 1) * run * .55
    y += crowd(n, [(1.03, drops(r, int(.1 * SR), 1, (0, .001), 1300, 1300, .05), .7), (1.10, drops(r, int(.09 * SR), 1, (0, .001), 1600, 1600, .04), .45)])
    return shot(y, 1.2, .07, .3, out=.05)


def gulp(r, k):
    n = int(.6 * SR)
    out = []
    for at, lo, hi, d, g in ([(.05, 150, 390, .115, 1.0), (.33, 135, 320, .12, .85)] if k == 1 else [(.04, 120, 300, .16, 1.0), (.27, 170, 460, .07, .55), (.40, 130, 300, .11, .8)]):
        s = voice(d + .03, [(0, lo), (d * .5, lo * 1.25), (d, hi)], [(0, "u"), (d * .6, "o"), (d, "@")], [(0, 0), (.012, .8), (d * .7, 1), (d, .5), (d + .03, 0)], r, .92, .05, .004, .1, 2600, 1.5)
        out += [(at, s, g), (at + d * .9, drops(r, int(.07 * SR), 1, (0, .001), 620, 620, .03), g * .6), (at - .012, burst(r, .03, .012, biquad("band", 1700, 1.0)), g * .35)]
    return shot(filt(crowd(n, out), biquad("low", 3800)), .6, .05, .25, out=.05)


def burp(r, k):
    if k == 1:
        d = .52
        s = voice(d, [(0, 88), (.10, 128), (.26, 104), (.42, 96), (d, 68)], [(0, "o"), (.12, "a"), (.34, "@"), (d, "o")], [(0, 0), (.02, .8), (.10, 1), (.30, .85), (.43, .6), (d, 0)], r, .90, .10, .075, .75, 4200, .85)
    else:
        d = .62
        s = voice(d, [(0, 70), (.16, 92), (.24, 150), (.36, 112), (.50, 84), (d, 60)], [(0, "u"), (.18, "o"), (.27, "a"), (.45, "o"), (d, "u")], [(0, 0), (.03, .55), (.15, .5), (.20, .25), (.25, 1), (.45, .8), (d, 0)], r, .86, .10, .085, .80, 4200, .85)
    wet = drops(r, len(s), 26, (.03, d * .85), 300, 620, .03) * .25
    return shot(np.tanh((s / np.abs(s).max() + wet) * 1.6), .7, .14, .45, out=.05)


def glass_down(r):
    ring = lambda g, d: modes(np.array([1870, 3420, 5230, 7650, 9900]) * (1 + .004 * r.normal(size=5)), [1, .8, .6, .35, .2], np.array([.16, .11, .08, .06, .05]) * d, .25, rng=r) * g
    wood = lambda g: modes([172, 298, 455, 730], [1, .8, .5, .3], [.09, .07, .05, .035], .25, .2, .008) * g + np.pad(burst(r, .02, .008, biquad("low", 3500)), (0, int(.25 * SR) - int(.02 * SR))) * g
    return shot(crowd(int(.3 * SR), [(.004, ring(.62, 1), 1), (.004, wood(.6), 1), (.062, ring(.26, .8), 1), (.062, wood(.2), 1)]), .3, .10, .3, out=.06)


MAKE = {"MUS_Club_Dancer_Loop": dancer, "MUS_Club_Dayi_Loop": dayi, "SFX_Club_RecordScratch": record_scratch, "SFX_Club_DrumRoll": drum_roll, "SFX_Club_Cheer": cheer, "SFX_Club_Boo": boo,
        **{"SFX_Club_MoneyFlick_%02d" % k: (lambda r, k=k: money(r, k)) for k in (1, 2, 3)}, "SFX_Club_CoinJingle": coins, "SFX_Club_SodaOpen": soda, "SFX_Club_Pour": pour,
        **{"SFX_Club_Gulp_%02d" % k: (lambda r, k=k: gulp(r, k)) for k in (1, 2)}, **{"SFX_Club_Burp_%02d" % k: (lambda r, k=k: burp(r, k)) for k in (1, 2)}, "SFX_Club_GlassDown": glass_down}


def check(name):
    x, rate = A.read_wav(os.path.join(OUT, name + ".wav"))[:2]
    ch = 1 if x.ndim == 1 else x.shape[1]
    x = A.to_mono(x)
    step = np.abs(np.diff(x))
    X = np.abs(np.fft.rfft(x * (1 if name.endswith("_Loop") else np.hanning(len(x))))) ** 2
    f = np.fft.rfftfreq(len(x), 1 / rate)
    share = [X[(f >= a) & (f < b)].sum() / X.sum() * 100 for a, b in ((0, 120), (120, 500), (500, 2000), (2000, 6000), (6000, 24000))]
    print("[CHECK] %-24s %6.3f s %d Hz %d ch | peak %6.2f dB rms %6.2f dB LUFS %6.2f | joint %.5f (steps: median %.5f, 99.9%% %.5f), ends %.5f %.5f | dc %+.5f | centre %5.0f Hz | %% <120 %4.1f, -500 %4.1f, -2k %4.1f, -6k %4.1f, up %4.1f" % (
        name, len(x) / rate, rate, ch, 20 * np.log10(np.abs(x).max()), 10 * np.log10((x ** 2).mean()), loudness(x), abs(x[0] - x[-1]), np.median(step), np.quantile(step, .999), x[0], x[-1], x.mean(), (X * f).sum() / X.sum(), *share))
    return x


def picture(name, x, folder):
    """Spectrogram (30 Hz .. 16 kHz, one line per third of a semitone) over the wave, as a PNG"""
    import struct
    win, w = 4096, 1500 if name.endswith("_Loop") else 700
    at = np.linspace(0, len(x) - 1, w).astype(int)
    pad = np.pad(x, (win // 2, win // 2), mode="wrap" if name.endswith("_Loop") else "constant")
    S = np.stack([np.abs(np.fft.rfft(pad[i:i + win] * np.hanning(win))) for i in at], 1)
    rows = 30 * (16000 / 30) ** np.linspace(1, 0, 380)
    k = rows / (SR / win)
    i0 = k.astype(int)
    L = 20 * np.log10(S[i0] * (1 - (k - i0))[:, None] + S[i0 + 1] * (k - i0)[:, None] + 1e-6)
    v = np.clip((L - L.max() + 75) / 75, 0, 1)
    im = np.stack([v ** .8, v ** 1.8, .25 * v + .6 * v ** 4], -1)
    wave = np.zeros((90, w, 3))
    edge = np.linspace(0, len(x), w + 1).astype(int)
    for c in range(w):
        s = x[edge[c]:max(edge[c + 1], edge[c] + 1)]
        wave[int(45 - 44 * s.max()):int(45 - 44 * s.min()) + 1, c] = (.4, .8, 1)
    im = (np.concatenate([im, wave]) * 255).astype(np.uint8)
    raw = b"".join(b"\0" + row.tobytes() for row in im)
    chunk = lambda t, d: struct.pack(">I", len(d)) + t + d + struct.pack(">I", zlib.crc32(t + d))
    os.makedirs(folder, exist_ok=True)
    with open(os.path.join(folder, name + ".png"), "wb") as o:
        o.write(b"\x89PNG\r\n\x1a\n" + chunk(b"IHDR", struct.pack(">IIBBBBB", w, im.shape[0], 8, 2, 0, 0, 0)) + chunk(b"IDAT", zlib.compress(raw, 6)) + chunk(b"IEND", b""))


if __name__ == "__main__":
    names = [a for a in sys.argv[1:] if not a.startswith("--")]
    folder = next((a.split("=", 1)[1] for a in sys.argv if a.startswith("--pictures=")), None)
    os.makedirs(OUT, exist_ok=True)
    for name, make in MAKE.items():
        if names and not any(n in name for n in names):
            continue
        if "--check" not in sys.argv:
            x = make() if name.startswith("MUS_") else make(rng_of(name))
            A.write_wav(os.path.join(OUT, name + ".wav"), x)
        x = check(name)
        if folder:
            picture(name, x, folder)
