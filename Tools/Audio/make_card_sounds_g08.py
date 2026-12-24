# G-08: the sounds of the card game, synthesised (nothing downloaded; only the wood of the table under the big slap is a recording that is already in the project).
#
#   "<Blender>/5.3/python/bin/python.exe" -I Tools/Audio/make_card_sounds_g08.py [names]
#
# Output (SourceArt/Audio/Cards): 48 kHz, 16-bit, mono
#   SFX_Card_Play_01/02/03   a card snapped down onto the felt
#   SFX_Card_Deal_01/02      a card sliding off the deck
#   SFX_Card_Shuffle         riffle, bridge, the deck squared on the table
#   SFX_Card_Take            the pile swept together
#   SFX_Card_Pisti           a flat hand slams the card on the wooden table: "şaaaak" (G-140); the hit is at 3 ms
#   SFX_Card_Pisti_Swish     the arm and the card before it, 0.24 s, loudest at its end
#   SFX_Card_Bury_01/02      Batak: a card pushed face down over the felt (hit at 0.115 s) and pressed with the flat hand
#   SFX_Card_Bury_Done       the four buried cards squared with two taps and shoved aside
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


def burst(rng, lo, hi, tau_ms, attack_ms=.25):
    """one dry contact: noise between lo and hi Hz that dies at once"""
    n = int(max(tau_ms * 9e-3, .01) * R)
    k = np.arange(n) / R
    return unit(biquad(biquad(rng.normal(0, 1, n), "hp", lo), "lp", hi) * np.exp(-k * 1000 / tau_ms) * np.minimum(k / (attack_ms * 1e-3), 1))


def body(rng, modes, dur):
    """a table top that is struck: a few badly tuned modes inside a band of noise of the same height, so that no single tone stands out"""
    n = int(dur * R)
    k = np.arange(n) / R
    s = sum(g * np.sin(2 * math.pi * f * k + rng.uniform(0, 6.28)) * np.exp(-k / t) for f, g, t in modes)
    mid = math.exp(sum(math.log(f) * g for f, g, _ in modes) / sum(g for _, g, _ in modes))
    hum = biquad(biquad(rng.normal(0, 1, n), "bp", mid, .8), "lp", mid * 2.5) * np.exp(-k / (modes[0][2] * .8))
    return unit((.55 * unit(s) + .75 * unit(hum)) * np.minimum(k / .0008, 1))


def pisti():
    """"şaaaak": the flat hand slams the card on the table. The game starts it when the card is down, so the hit is at 3 ms; the swish before it is SFX_Card_Pisti_Swish."""
    rng = np.random.default_rng(1401)
    dur, hit = 1.0, .003
    # ş: a flat hand is never down all at once: the palm, the fingers, the thumb. Four contacts in 10 ms make it wide; a single one is a click
    slam = [(burst(rng, 900, 6500, t), g, hit + at) for at, g, t in ((0, 1.0, 5.0), (.0027, .72, 4.2), (.0056, .60, 3.8), (.0098, .42, 5.5))]
    slam += [(burst(rng, 1500, 4800, 15), 1.15, hit), (burst(rng, 600, 1900, 20), .62, hit + .0006),               # the smack of the skin; the air pressed out under the palm
             (tick(rng, 1700, 7500, 4.0, 22), .50, hit), (tick(rng, 1500, 6000, 2.6, 14), .20, hit + .017),        # the card, and its corner that comes down last
             (body(rng, ((131, .8, .050), (168, 1.0, .055), (213, .9, .046), (251, .7, .040), (337, .5, .030), (468, .3, .020)), .34), .64, hit),
             (thump(rng, 118, 24), .34, hit), (wood("SFX_Step_Wood_01.wav", 1600, .95, .25), .34, hit)]
    dry = np.tanh(3.2 * unit(mix(dur, slam)))                                                     # dense and loud by soft saturation; the tail stays well under it
    # aaaa: the air of the slap, noise through the open mouth of an "a" (wide bands at 800, 1300 and 2700 Hz)
    n = int(.80 * R)
    air = rng.normal(0, 1, n)
    vowel = sum(g * unit(biquad(air, "bp", f, q)) for f, q, g in ((800, 1.6, 1.0), (1300, 1.7, .95), (2700, 1.3, .60)))
    step = R // 85
    knots = np.arange(0, n + step, step)
    vowel = unit(biquad(vowel, "lp", 5200)) * np.interp(np.arange(n), knots, .72 + .5 * rng.random(len(knots))) * curve([(0, 0), (.03, .75), (.08, .9), (.19, .85), (.30, .52), (.44, .22), (.62, .08), (.85, .02), (1, 0)], n)
    out = dry + mix(dur, [(vowel, .31, hit + .006)])
    # k: the walls. First a cloud of short echoes, then the clap comes back once from the far wall
    m = int(.55 * R)
    k = np.arange(m) / R
    cloud = biquad(rng.normal(0, 1, m) * np.exp(-k / .078) * np.minimum(k / .010, 1), "lp", 3600)
    out += unit(np.fft.irfft(np.fft.rfft(dry, 2 * len(dry)) * np.fft.rfft(cloud, 2 * len(dry)))[:len(dry)]) * .20
    back = biquad(biquad(dry, "hp", 350), "lp", 3400)
    for ms, g in ((104.0, .27), (107.3, .20), (111.9, .13), (190.0, .06), (196.3, .045)):
        d = int(ms * 1e-3 * R)
        out[d:] += back[:-d] * g
    return finish(np.tanh(1.3 * unit(out)), -1.0, 180)


def pisti_swish():
    """the arm and the card on the way down: 0.24 s as the card's flight in the game, loudest at the very end, where the slap takes over"""
    rng = np.random.default_rng(1402)
    n = int(.24 * R)
    u = np.arange(n) / n
    x = rng.normal(0, 1, n)
    out = np.zeros(n)
    for f, q in ((380, .9), (760, .9), (1500, .9), (2900, .9)):                                 # the faster, the higher
        b = biquad(biquad(x, "bp", f, q), "lp", 6000)
        out += b / b.std() * np.exp(-((np.log2(f) - np.log2(340 * 7 ** (u ** 1.3))) / .85) ** 2)
    flutter = np.interp(np.arange(n), np.arange(0, n + 700, 700), .8 + .35 * rng.random(len(np.arange(0, n + 700, 700))))     # the sleeve, the card's edge
    m = np.asarray(biquad(out * flutter * (.03 * np.minimum(u / .1, 1) + .97 * u ** 2.8), "hp", 120), np.float32)
    return A.normalize(A.fade_out(A.fade_in(m, ms=8), ms=3.5), -12.0)


def bury(seed, pitch):
    """one card pushed face down over the felt, then the flat hand on it: a deep, closed "güm" """
    rng = np.random.default_rng(seed)
    d, w = .115, wood("SFX_Step_Wood_04.wav", 700, .85 * pitch, .16)
    return finish(np.tanh(1.5 * unit(mix(.42, [
        (slide(rng, d + .02, [(0, .1), (.3, .7), (.75, 1), (.9, .6), (1, 0)], [(0, 1500), (1, 2000)], .45, 130), .125, 0),
        (body(rng, ((92 * pitch, .8, .050), (124 * pitch, 1.0, .046), (171 * pitch, .8, .036), (229 * pitch, .5, .026), (318 * pitch, .3, .017)), .28), .80, d),
        (thump(rng, 96 * pitch, 30, 4), .42, d), (w * curve([(0, 1), (.5, .8), (1, 0)], len(w)), .30, d),
        (burst(rng, 180, 820, 17, 1.5), .55, d),                                                 # the palm on the cloth
        (burst(rng, 500, 2100, 5, .8), .20, d + .001),                                          # the card gives in under it
        (slide(rng, .10, [(0, .9), (.3, .4), (1, 0)], [(0, 1700), (1, 1500)], .4), .035, d + .02)]))), -6.0, 60)


def bury_done():
    """the four buried cards squared with two taps and shoved aside over the felt"""
    rng = np.random.default_rng(1433)
    layers = []
    for at, g in ((.006, .80), (.148, 1.0)):
        for i in range(4):                                                                      # four edges that do not come down together
            layers.append((tick(rng, 800 * rng.uniform(.9, 1.15), 4200, 3.8, 14), g * (.60 - .09 * i), at + i * rng.uniform(.0016, .0034)))
        layers += [(body(rng, ((118, 1.0, .030), (163, .9, .026), (232, .5, .018)), .16), g * .62, at), (burst(rng, 200, 900, 10, .8), g * .30, at)]
        layers.append((slide(rng, .05, [(0, .7), (.4, .5), (1, 0)], [(0, 2300), (1, 1800)], .5), .07, at + .012))
    layers.append((slide(rng, .30, [(0, .05), (.18, .75), (.45, 1), (.75, .6), (1, 0)], [(0, 1600), (.4, 2000), (1, 1500)], .5, 120), .34, .235))
    layers.append((biquad(slide(rng, .28, [(0, 0), (.3, 1), (.6, .8), (1, 0)], [(0, 1500), (1, 1500)], .6, 60), "lp", 800), .35, .24))     # the weight of the hand on them
    return finish(np.tanh(1.3 * unit(mix(.60, layers))), -6.0, 70)


SOUNDS = {
    "SFX_Card_Play_01": lambda: play(11, 1.0, 0), "SFX_Card_Play_02": lambda: play(23, .90, .004), "SFX_Card_Play_03": lambda: play(37, 1.12, .002),
    "SFX_Card_Deal_01": lambda: deal(41, 1.0), "SFX_Card_Deal_02": lambda: deal(53, 1.14),
    "SFX_Card_Shuffle": shuffle, "SFX_Card_Take": take, "SFX_Card_Pisti": pisti, "SFX_Card_Pisti_Swish": pisti_swish,
    "SFX_Card_Bury_01": lambda: bury(1431, 1.0), "SFX_Card_Bury_02": lambda: bury(1426, .91), "SFX_Card_Bury_Done": bury_done,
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
