"""
G-323, G-333: the notes of the bağlama and of the piano, one every third semitone (the game tunes the ones between, ARYInstrument::Sound).
  <Blender's python> Tools/Audio/make_instrument_sounds_g323.py      -> SourceArt/Audio/Instruments/SFX_{Baglama,Piano}_<midi>.wav, then Tools/UE5/import_instrument_sounds_g323.py
Both are computed here, no recordings: plucked strings (Karplus-Strong with the bağlama's doubled courses, the plectrum and the bowl) and
struck ones (stiff strings, three to a note and a little apart, the hammer, the two-stage decay). A recording can replace any of them: same
name, mono, 48 kHz 16 bit, the note at the very beginning; then only the import has to run again.
"""
import os
import wave

import numpy as np

SR = 48000
OUT = os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "..", "SourceArt", "Audio", "Instruments")
hz = lambda m: 440.0 * 2.0 ** ((m - 69) / 12.0)


def save(name, x, peak=0.79):
    x = np.asarray(x, float)
    n = int(0.06 * SR)
    x[-n:] *= np.linspace(1, 0, n) ** 2
    x = x / np.max(np.abs(x)) * peak
    with wave.open(os.path.join(OUT, name + ".wav"), "wb") as w:
        w.setnchannels(1), w.setsampwidth(2), w.setframerate(SR)
        w.writeframes((x * 32767).astype("<i2").tobytes())


def resonances(x, peaks):
    """A wooden body: a few broad resonances added to the dry strings (in the frequency domain)."""
    n = len(x) + SR // 4
    f = np.fft.rfftfreq(n, 1 / SR)
    h = np.ones_like(f, complex)
    for f0, q, g in peaks:
        h += g / (1 + 1j * q * (f / f0 - f0 / np.maximum(f, 1.0)))
    return np.fft.irfft(np.fft.rfft(x, n) * h, n)[: len(x)]


def string(f0, seconds, rng, bright, at, t60):
    """Karplus-Strong with a fractional delay: noise burst shaped by where the plectrum meets the string."""
    n = int(seconds * SR)
    period = SR / f0
    whole = int(period - 0.5)
    frac = period - 0.5 - whole                                               # the averaging filter below delays by half a sample
    c = (1 - frac) / (1 + frac)
    burst = rng.uniform(-1, 1, whole + 1)
    k = max(1, int(round((1 - bright) * 6)))
    burst = np.convolve(np.r_[burst, burst], np.ones(k) / k, "same")[: whole + 1]
    burst -= np.roll(burst, max(1, int(at * whole)))                          # the comb of the plucking point
    burst -= burst.mean()
    loss = 10 ** (-3.0 / (f0 * t60))
    buf = burst.tolist()
    out = [0.0] * n
    last = ap_x = ap_y = 0.0
    size, p = whole + 1, 0
    # delay line of `whole` samples: read the oldest of the ring
    buf = buf[:whole]
    size = whole
    for i in range(n):
        s = buf[p]
        out[i] = s
        low = 0.5 * (s + last)
        last = s
        y = c * low + ap_x - c * ap_y
        ap_x, ap_y = low, y
        buf[p] = y * loss
        p = p + 1 if p + 1 < size else 0
    return np.array(out)


def baglama(m):
    rng = np.random.default_rng(1000 + m)
    f, secs = hz(m), 2.6
    n = int(secs * SR)
    t60 = float(np.interp(m, [45, 80], [3.4, 1.5]))
    x = np.zeros(n)
    # a course: two strings that are never quite the same, and on the lower ones a third an octave up; the plectrum meets them one after another
    course = [(1.0, 1.0, 0.0), (1.0017, 0.85, 0.005)] + ([(2.003, 0.42, 0.010)] if m < 66 else [(0.9986, 0.6, 0.010)])
    for ratio, gain, late in course:
        s = string(f * ratio, secs, rng, 0.86, 0.11, t60)
        d = int(late * SR)
        x[d:] += gain * s[: n - d]
    tick = rng.normal(0, 1, int(0.012 * SR)) * np.exp(-np.arange(int(0.012 * SR)) / (0.0022 * SR))
    x[: len(tick)] += 0.35 * np.diff(np.r_[0, tick])
    return resonances(x, [(185, 5, 0.9), (410, 6, 0.8), (780, 7, 0.55), (2300, 4, 0.7), (3600, 4, 0.4)])


def piano(m):
    rng = np.random.default_rng(2000 + m)
    f, secs = hz(m), float(np.interp(m, [45, 84], [4.2, 2.8]))
    t = np.arange(int(secs * SR)) / SR
    b = 0.00022 * 2 ** ((m - 48) / 9.5)                                       # stiffness: the partials lie a little too high
    x = np.zeros_like(t)
    hammer = 1 / 7.6
    k = 1
    while k <= 48:
        fk = k * f * np.sqrt(1 + b * k * k)
        if fk > 13500:
            break
        a = abs(np.sin(np.pi * k * hammer)) / k ** 0.75 * np.exp(-fk / float(np.interp(m, [45, 84], [2100, 3400])))
        fast = (1.7 + 0.0011 * fk) * float(np.interp(m, [45, 84], [0.75, 1.7]))
        for cents, part in ((-0.7, 0.36), (0.0, 0.36), (0.9, 0.28)):
            ph = rng.uniform(-0.5, 0.5)
            x += a * part * np.sin(2 * np.pi * fk * 2 ** (cents / 1200) * t + ph) * (0.78 * np.exp(-fast * t) + 0.22 * np.exp(-0.24 * fast * t))
        k += 1
    x *= 1 - np.exp(-t / float(np.interp(m, [45, 84], [0.0016, 0.0007])))      # the felt gives a little
    knock = rng.normal(0, 1, len(t)) * np.exp(-t / 0.011)
    knock = np.convolve(knock, np.hanning(int(SR / 900)), "same")
    x += 0.055 * np.max(np.abs(x)) * knock / np.max(np.abs(knock))
    return resonances(x, [(95, 3, 0.35), (210, 4, 0.35), (480, 3, 0.2), (1250, 2, 0.12)])


os.makedirs(OUT, exist_ok=True)
for name, make, lo, hi in (("Baglama", baglama, 48, 78), ("Piano", piano, 24, 96)):
    for m in range(lo, hi + 1, 3):
        x = make(m)
        save("SFX_%s_%03d" % (name, m), x)
        # is it in tune: the strongest line near the pitch
        s = np.abs(np.fft.rfft(x[: SR * 2] * np.hanning(len(x[: SR * 2])), SR * 8))
        f = np.fft.rfftfreq(SR * 8, 1 / SR)
        near = (f > hz(m) * 0.96) & (f < hz(m) * 1.04)
        print("%s %d: %+.1f cents" % (name, m, 1200 * np.log2(f[near][np.argmax(s[near])] / hz(m))))
