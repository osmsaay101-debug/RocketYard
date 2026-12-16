"""
Rocket Yard - ambience v2 generator (replaces the short mono loops of Tools/generate_island_audio.py).

Every file is a seamless loop: all noise is periodic (built in the FFT domain), every event wraps around the
end of the buffer and the reverb is a circular convolution, so the last sample runs straight into the first.

  AMB_Ocean_Waves.wav       60 s stereo  shore surf: irregular waves that build, crash and wash back
  AMB_Forest_Wind.wav       60 s stereo  wind in the trees: slow gusts, leaf rustle that follows them
  AMB_Campfire_Crackle.wav  40 s mono    burn barrel: soft roar, bursty crackles, the odd pop (point source)
  AMB_Volcano_MineEcho.wav  60 s stereo  cave: low drone, air, echoing water drips, rare distant rumble
  AMB_Night_Crickets.wav    60 s stereo  night: several field crickets at different distances plus a tree trill
  AMB_Harbor_Lapping.wav    40 s stereo  water slapping the pier pilings

Run with any Python that has numpy (Blender ships one):
  "C:/Program Files/Blender Foundation/Blender 5.3/5.3/python/bin/python.exe" Tools/Audio/generate_ambience_v2.py [out_dir]
"""

import math
import os
import struct
import sys
import wave
import zlib

import numpy as np

SR = 44100
OUT_DIR = sys.argv[1] if len(sys.argv) > 1 else os.path.join(
    os.path.dirname(os.path.abspath(__file__)), "..", "..", "SourceArt", "Audio", "Environment")
PREVIEW_DIR = sys.argv[2] if len(sys.argv) > 2 else None


# ---------------------------------------------------------------- building blocks

def freqs_of(n):
    return np.fft.rfftfreq(n, d=1.0 / SR)


def shaped_noise(n, rng, lo, hi, tilt=0.5):
    """Periodic noise between lo and hi Hz with smooth edges; tilt 0 = white, 0.5 = pink, 1 = brown."""
    spec = np.fft.rfft(rng.standard_normal(n))
    f = freqs_of(n)
    fc = np.maximum(f, 1.0)
    edge_lo = 1.0 / (1.0 + (lo / fc) ** 4)
    edge_hi = 1.0 / (1.0 + (fc / hi) ** 4)
    spec *= edge_lo * edge_hi * (fc / max(lo, 1.0)) ** (-tilt)
    spec[0] = 0.0
    out = np.fft.irfft(spec, n=n)
    return out / (np.sqrt(np.mean(out ** 2)) + 1e-12)


def slow_random(n, rng, max_hz):
    """Periodic smooth random curve in 0..1 that changes no faster than max_hz."""
    spec = np.fft.rfft(rng.standard_normal(n))
    f = freqs_of(n)
    spec *= np.exp(-(f / max_hz) ** 2)
    spec[0] = 0.0
    out = np.fft.irfft(spec, n=n)
    out -= out.min()
    return out / (out.max() + 1e-12)


def stereo_pair(n, rng, lo, hi, tilt, width):
    """Two partly decorrelated noise channels; width 0 = mono, 1 = fully independent."""
    common = shaped_noise(n, rng, lo, hi, tilt)
    left = shaped_noise(n, rng, lo, hi, tilt)
    right = shaped_noise(n, rng, lo, hi, tilt)
    a, b = math.sqrt(1.0 - width), math.sqrt(width)
    return np.stack([a * common + b * left, a * common + b * right])


def add_wrapped(dst, start, grain):
    """Adds grain into dst (1-D) at start, wrapping around the end so loops stay seamless."""
    n = dst.shape[-1]
    start %= n
    first = min(len(grain), n - start)
    dst[start:start + first] += grain[:first]
    if first < len(grain):
        dst[:len(grain) - first] += grain[first:]


def pan_gains(pan):
    """Constant-power pan, -1 = left, +1 = right."""
    ang = (pan + 1.0) * math.pi / 4.0
    return math.cos(ang), math.sin(ang)


def filter_fft(x, lo, hi):
    """Circular band-pass of a finished signal (1-D)."""
    spec = np.fft.rfft(x)
    fc = np.maximum(freqs_of(len(x)), 1.0)
    spec *= 1.0 / (1.0 + (lo / fc) ** 4) / (1.0 + (fc / hi) ** 4)
    return np.fft.irfft(spec, n=len(x))


def reverb(x, rng, seconds, damp_hz, early=()):
    """Circular convolution with a decaying, darkening noise tail (seamless)."""
    n = x.shape[-1]
    ln = int(seconds * SR)
    t = np.arange(ln) / SR
    out = np.empty_like(x)
    for ch in range(x.shape[0]):
        tail = rng.standard_normal(ln) * np.exp(-6.9 * t / seconds)
        # Higher frequencies die first: blend toward a low-passed copy over time
        dark = np.convolve(tail, np.ones(24) / 24.0, mode="same")
        mix = np.clip(t / seconds * 1.6, 0.0, 1.0)
        ir = tail * (1.0 - mix) + dark * mix
        ir = filter_fft(np.pad(ir, (0, max(0, 4096 - ln))), 60.0, damp_hz)[:ln]
        ir[:int(0.004 * SR)] = 0.0
        for delay, gain in early:
            i = int(delay * SR) + ch * 37
            if i < ln:
                ir[i] += gain * np.sqrt(np.sum(ir ** 2))
        ir /= np.sqrt(np.sum(ir ** 2)) + 1e-12
        pad = np.zeros(n)
        pad[:min(ln, n)] = ir[:min(ln, n)]
        out[ch] = np.fft.irfft(np.fft.rfft(x[ch]) * np.fft.rfft(pad), n=n)
    return out


def finish(sig, rms_db, peak_db=-1.0):
    """Sets loudness, then soft-limits the peaks."""
    sig = np.atleast_2d(sig)
    sig = sig - sig.mean(axis=1, keepdims=True)
    sig *= 10 ** (rms_db / 20.0) / (np.sqrt(np.mean(sig ** 2)) + 1e-12)
    ceiling = 10 ** (peak_db / 20.0)
    knee = 0.7 * ceiling
    over = np.abs(sig) > knee
    sig[over] = np.sign(sig[over]) * (knee + (ceiling - knee) * np.tanh((np.abs(sig[over]) - knee) / (ceiling - knee)))
    return sig


def save_wav(name, sig):
    path = os.path.join(OUT_DIR, name)
    sig = np.atleast_2d(sig)
    pcm = (np.clip(sig, -1.0, 1.0) * 32767.0).astype("<i2").T.copy()
    with wave.open(path, "wb") as wf:
        wf.setnchannels(sig.shape[0])
        wf.setsampwidth(2)
        wf.setframerate(SR)
        wf.writeframes(pcm.tobytes())
    rms = 20 * math.log10(np.sqrt(np.mean(sig ** 2)) + 1e-12)
    peak = 20 * math.log10(np.max(np.abs(sig)) + 1e-12)
    seam = np.max(np.abs(sig[:, 0] - sig[:, -1]))
    print(f"[WAV] {name:26s} {sig.shape[1] / SR:5.1f}s ch={sig.shape[0]} rms={rms:6.1f}dB peak={peak:5.1f}dB seam={seam:.4f}")
    if PREVIEW_DIR:
        save_spectrogram(os.path.join(PREVIEW_DIR, name.replace(".wav", ".png")), sig.mean(axis=0))


def save_spectrogram(path, x, width=900, height=256):
    """Tiny log-frequency spectrogram PNG for checking a sound without listening to it."""
    hop = max(1, len(x) // width)
    win = 2048
    xs = np.pad(x, (0, win))
    cols = []
    for i in range(width):
        seg = xs[i * hop:i * hop + win] * np.hanning(win)
        cols.append(np.abs(np.fft.rfft(seg)))
    s = np.array(cols).T
    f = freqs_of(win)
    rows = np.geomspace(30, 16000, height)
    idx = np.searchsorted(f, rows).clip(0, len(f) - 1)
    img = 20 * np.log10(s[idx] + 1e-9)
    img = np.clip((img - (img.max() - 80)) / 80.0, 0, 1)[::-1]
    px = (img * 255).astype(np.uint8)
    raw = b"".join(b"\x00" + bytes(r) for r in px)
    def chunk(tag, data):
        return struct.pack(">I", len(data)) + tag + data + struct.pack(">I", zlib.crc32(tag + data) & 0xFFFFFFFF)
    png = b"\x89PNG\r\n\x1a\n" + chunk(b"IHDR", struct.pack(">IIBBBBB", width, height, 8, 0, 0, 0, 0)) \
        + chunk(b"IDAT", zlib.compress(raw, 9)) + chunk(b"IEND", b"")
    with open(path, "wb") as fh:
        fh.write(png)


def curve(t, attack, release):
    """Envelope that rises over attack seconds then decays with time constant release (t starts at 0)."""
    rise = np.clip(t / max(attack, 1e-4), 0.0, 1.0)
    rise = rise * rise * (3.0 - 2.0 * rise)
    fall = np.exp(-np.clip(t - attack, 0.0, None) / release)
    return rise * fall


# ---------------------------------------------------------------- sounds

def ocean():
    rng = np.random.default_rng(11)
    n = SR * 60
    bands = {  # name: (lo, hi, tilt, width)
        "body": (35.0, 260.0, 1.0, 0.5),
        "crash": (220.0, 2200.0, 0.6, 0.6),
        "foam": (1400.0, 4200.0, 0.4, 0.8),
        "spray": (4000.0, 12000.0, 0.2, 0.9),
    }
    src = {k: stereo_pair(n, rng, lo, hi, tilt, w) for k, (lo, hi, tilt, w) in bands.items()}
    env = {k: np.zeros((2, n)) for k in bands}

    # Distant surf that never stops, breathing slowly
    breath = 0.55 + 0.45 * slow_random(n, rng, 0.06)
    env["body"] += 0.45 * breath
    env["crash"] += 0.08 * breath
    env["foam"] += 0.035 * breath
    env["spray"] += 0.015 * breath

    t_at = 0.0
    while t_at < 60.0:
        strength = rng.uniform(0.35, 1.0) ** 1.3
        pan = rng.uniform(-0.55, 0.55)
        gl, gr = pan_gains(pan)
        build = rng.uniform(1.4, 2.6)
        ln = int((build + 7.0) * SR)
        t = np.arange(ln) / SR
        crash_t = t - build
        body = curve(t, build, 2.2)
        crash = np.where(crash_t > 0, curve(np.maximum(crash_t, 0), 0.28, 0.9), 0.0)
        # The wash: foam fizzing back down the beach with bubbling jitter, the bright spray dying first
        fizz = 0.65 + 0.35 * slow_random(ln, rng, 14.0)
        foam = np.where(crash_t > 0, curve(np.maximum(crash_t - 0.1, 0), 0.6, rng.uniform(1.8, 3.0)), 0.0) * fizz
        spray = np.where(crash_t > 0, curve(np.maximum(crash_t - 0.05, 0), 0.4, 0.9), 0.0) * fizz
        start = int(t_at * SR)
        for ch, g in enumerate((gl, gr)):
            add_wrapped(env["body"][ch], start, body * strength * 0.9 * g)
            add_wrapped(env["crash"][ch], start, crash * strength * 0.85 * g)
            add_wrapped(env["foam"][ch], start, foam * strength * 0.5 * g)
            add_wrapped(env["spray"][ch], start, spray * strength * 0.22 * g)
        t_at += rng.uniform(4.2, 8.5)

    sig = sum(src[k] * env[k] for k in bands)
    return finish(sig, -20.0)


def wind():
    rng = np.random.default_rng(23)
    n = SR * 60
    gust = 0.25 + 0.75 * slow_random(n, rng, 0.07) ** 1.6
    flutter = slow_random(n, rng, 3.5)
    low = stereo_pair(n, rng, 28.0, 180.0, 1.0, 0.4) * (0.35 + 0.65 * gust)
    mid = stereo_pair(n, rng, 180.0, 1100.0, 0.8, 0.7) * gust ** 1.4 * 0.55
    # Leaves rustle when the gust is up, in quick irregular flurries, a little apart on each side
    leaves_l = shaped_noise(n, rng, 1600.0, 8000.0, 0.2) * (gust ** 2 * (0.3 + 0.7 * flutter))
    leaves_r = shaped_noise(n, rng, 1600.0, 8000.0, 0.2) * (gust ** 2 * (0.3 + 0.7 * np.roll(flutter, SR // 3)))
    leaves = np.stack([leaves_l, leaves_r]) * 0.22
    return finish(low + mid + leaves, -24.0)


def campfire():
    rng = np.random.default_rng(37)
    n = SR * 40
    flicker = 0.55 + 0.45 * slow_random(n, rng, 2.0)
    roar = shaped_noise(n, rng, 50.0, 420.0, 1.0) * flicker * 0.16
    hiss = shaped_noise(n, rng, 1800.0, 7000.0, 0.3) * (0.4 + 0.6 * slow_random(n, rng, 0.8)) * 0.035
    crackle = np.zeros(n)
    busy = slow_random(n, rng, 0.35) ** 2          # bursts of activity, then calmer stretches
    t_at = 0.0
    while t_at < 40.0:
        rate = 6.0 + 55.0 * busy[int(t_at * SR) % n]
        t_at += rng.exponential(1.0 / rate)
        ln = int(rng.uniform(0.0015, 0.007) * SR)
        t = np.arange(ln) / SR
        tone = rng.uniform(1500.0, 6500.0)
        grain = (np.sin(2 * math.pi * tone * t + rng.uniform(0, 6)) * 0.6 + rng.standard_normal(ln) * 0.4) \
            * np.exp(-t / rng.uniform(0.0006, 0.002))
        amp = min(1.0, rng.lognormal(-2.6, 0.9))      # mostly tiny ticks, the odd sharp one
        add_wrapped(crackle, int(t_at * SR), grain * amp)
    t_at = rng.uniform(0, 3)
    while t_at < 40.0:                                 # bigger pops with a bit of body
        ln = int(0.05 * SR)
        t = np.arange(ln) / SR
        body = np.sin(2 * math.pi * rng.uniform(280, 700) * t) * np.exp(-t / 0.012)
        snap = rng.standard_normal(ln) * np.exp(-t / 0.002)
        add_wrapped(crackle, int(t_at * SR), (body * 0.5 + snap) * rng.uniform(0.35, 0.8))
        t_at += rng.exponential(3.0)
    sig = roar + hiss + filter_fft(crackle, 400.0, 9000.0) * 3.0
    return finish(sig, -23.0)


def cave():
    rng = np.random.default_rng(41)
    n = SR * 60
    drone = stereo_pair(n, rng, 22.0, 130.0, 1.0, 0.5) * (0.6 + 0.4 * slow_random(n, rng, 0.05))
    air = stereo_pair(n, rng, 150.0, 900.0, 0.9, 0.8) * (0.3 + 0.7 * slow_random(n, rng, 0.1)) * 0.18
    drips = np.zeros((2, n))
    t_at = 0.0
    while t_at < 60.0:
        f0 = rng.uniform(900.0, 2600.0)
        ln = int(0.07 * SR)
        t = np.arange(ln) / SR
        freq = f0 * (1.0 + 0.7 * (1.0 - np.exp(-t / 0.012)))     # the rising "plink" of a falling drop
        grain = np.sin(2 * math.pi * np.cumsum(freq) / SR) * curve(t, 0.0008, rng.uniform(0.012, 0.03))
        gl, gr = pan_gains(rng.uniform(-0.8, 0.8))
        amp = rng.uniform(0.25, 1.0)
        start = int(t_at * SR)
        add_wrapped(drips[0], start, grain * amp * gl)
        add_wrapped(drips[1], start, grain * amp * gr)
        t_at += rng.exponential(1.6) + 0.15
    rumble = np.zeros((2, n))
    for t_at in (rng.uniform(8, 18), rng.uniform(34, 48)):
        ln = int(2.5 * SR)
        t = np.arange(ln) / SR
        burst = shaped_noise(ln, rng, 25.0, 160.0, 1.0) * curve(t, 0.6, 0.6)
        for ch in range(2):
            add_wrapped(rumble[ch], int(t_at * SR), burst * 0.9)
    wet = reverb(drips * 0.5 + air * 0.4, rng, 2.4, 3500.0, early=((0.045, 0.5), (0.09, 0.3), (0.16, 0.2)))
    sig = drone * 0.55 + air + rumble + drips * 0.35 + wet * 0.9
    return finish(sig, -24.0)


def crickets():
    rng = np.random.default_rng(53)
    n = SR * 60
    sig = np.zeros((2, n))
    for k in range(7):
        carrier = rng.uniform(3900.0, 5100.0)
        distance = rng.uniform(0.25, 1.0)          # 1 = close
        gl, gr = pan_gains(rng.uniform(-0.9, 0.9))
        pulses = int(rng.integers(3, 6))
        pulse_len, pulse_gap = rng.uniform(0.011, 0.017), rng.uniform(0.028, 0.040)
        period = rng.uniform(0.55, 1.15)
        ln = int((pulses * pulse_gap + 0.03) * SR)
        t = np.arange(ln) / SR
        chirp = np.zeros(ln)
        for p in range(pulses):
            tp = t - p * pulse_gap
            inside = (tp >= 0) & (tp < pulse_len)
            chirp[inside] += np.sin(math.pi * tp[inside] / pulse_len) ** 2
        tone = np.sin(2 * math.pi * carrier * t) + 0.08 * np.sin(2 * math.pi * 2 * carrier * t)
        grain = chirp * tone
        t_at = rng.uniform(0, period)
        resting = 0.0
        while t_at < 60.0:
            # Crickets go quiet now and then, then pick the rhythm back up
            if resting <= 0 and rng.random() < 0.025:
                resting = rng.uniform(2.0, 6.0)
            if resting > 0:
                resting -= period
            else:
                amp = distance * rng.uniform(0.85, 1.0)
                start = int(t_at * SR)
                add_wrapped(sig[0], start, grain * amp * gl)
                add_wrapped(sig[1], start, grain * amp * gr)
            t_at += period * rng.uniform(0.96, 1.04)
    # One distant tree cricket trilling on and off
    t = np.arange(n) / SR
    trill = np.sin(2 * math.pi * 2900.0 * t) * (0.5 + 0.5 * np.sin(2 * math.pi * 48.0 * t)) ** 2
    trill *= slow_random(n, rng, 0.15) ** 3 * 0.18
    sig += np.stack([trill * 0.6, trill * 0.8])
    air = stereo_pair(n, rng, 40.0, 400.0, 1.0, 0.6) * 0.05
    wet = reverb(sig, rng, 1.1, 6000.0)
    return finish(sig * 0.75 + wet * 0.45 + air, -27.0)


def harbor():
    rng = np.random.default_rng(67)
    n = SR * 40
    bed = stereo_pair(n, rng, 70.0, 600.0, 0.9, 0.6) * (0.5 + 0.5 * slow_random(n, rng, 0.2)) * 0.25
    slaps = np.zeros((2, n))
    t_at = 0.0
    while t_at < 40.0:
        ln = int(0.6 * SR)
        t = np.arange(ln) / SR
        slap = shaped_noise(ln, rng, 140.0, 1400.0, 0.7) * curve(t, 0.025, rng.uniform(0.08, 0.2))
        f = rng.uniform(110.0, 240.0) * np.exp(-t / 0.25)                 # the hollow "gloop" under the pier
        gloop = np.sin(2 * math.pi * np.cumsum(f) / SR) * curve(t, 0.015, 0.09) * rng.uniform(0.3, 0.8)
        trickle = shaped_noise(ln, rng, 1800.0, 6000.0, 0.3) * curve(np.maximum(t - 0.08, 0), 0.05, 0.25) * 0.15
        grain = slap + gloop + trickle
        gl, gr = pan_gains(rng.uniform(-0.7, 0.7))
        amp = rng.uniform(0.4, 1.0)
        start = int(t_at * SR)
        add_wrapped(slaps[0], start, grain * amp * gl)
        add_wrapped(slaps[1], start, grain * amp * gr)
        t_at += rng.uniform(0.35, 1.6)
    return finish(bed + slaps, -22.0)


if __name__ == "__main__":
    os.makedirs(OUT_DIR, exist_ok=True)
    if PREVIEW_DIR:
        os.makedirs(PREVIEW_DIR, exist_ok=True)
    save_wav("AMB_Ocean_Waves.wav", ocean())
    save_wav("AMB_Forest_Wind.wav", wind())
    save_wav("AMB_Campfire_Crackle.wav", campfire())
    save_wav("AMB_Volcano_MineEcho.wav", cave())
    save_wav("AMB_Night_Crickets.wav", crickets())
    save_wav("AMB_Harbor_Lapping.wav", harbor())
