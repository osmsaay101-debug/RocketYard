"""
Rocket Yard - player feedback assets for F2-07 (damage and fatigue feedback).

  SourceArt/Audio/Player/SFX_Player_LandHard.wav          0.7 s mono  body hitting the ground: low thump, dull impact,
                                                                    a little grit scattering
  SourceArt/Audio/Player/SFX_Player_ExhaustedBreath.wav   3.6 s mono  out of breath: four fast in/out breaths that slow down
  SourceArt/UI/Theme/Feedback/T_UI_DamageEdge.png         1024x576    red screen edge, clear in the middle (RGBA)

Run with any Python that has numpy (Blender ships one), then import with Tools/UE5/import_player_feedback.py:
  "C:/Program Files/Blender Foundation/Blender 5.3/5.3/python/bin/python.exe" Tools/Audio/generate_player_feedback.py
"""

import os
import struct
import wave
import zlib

import numpy as np

SR = 44100
ROOT = os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "..")
AUDIO_DIR = os.path.join(ROOT, "SourceArt", "Audio", "Player")
TEX_DIR = os.path.join(ROOT, "SourceArt", "UI", "Theme", "Feedback")


def band_noise(n, rng, lo, hi, tilt=0.0):
    """Noise between lo and hi Hz (soft edges); tilt 0 = white, 0.5 = pink."""
    spec = np.fft.rfft(rng.standard_normal(n))
    f = np.fft.rfftfreq(n, 1.0 / SR)
    f[0] = 1.0
    gain = 1.0 / np.power(f, tilt)
    gain *= 1.0 / (1.0 + np.power(lo / f, 4)) / (1.0 + np.power(f / hi, 4))
    out = np.fft.irfft(spec * gain, n)
    return out / (np.max(np.abs(out)) + 1e-9)


def formant_noise(n, rng, peaks):
    """Breath-like noise: white noise through a few resonances (Hz, width, gain)."""
    spec = np.fft.rfft(rng.standard_normal(n))
    f = np.fft.rfftfreq(n, 1.0 / SR)
    gain = np.zeros_like(f)
    for centre, width, g in peaks:
        gain += g * np.exp(-0.5 * ((f - centre) / width) ** 2)
    gain *= 1.0 / (1.0 + np.power(150.0 / np.maximum(f, 1.0), 4))
    out = np.fft.irfft(spec * gain, n)
    return out / (np.max(np.abs(out)) + 1e-9)


def write_wav(path, x, peak_db=-3.0):
    x = x / (np.max(np.abs(x)) + 1e-9) * (10 ** (peak_db / 20.0))
    pcm = (np.clip(x, -1, 1) * 32767).astype("<i2")
    os.makedirs(os.path.dirname(path), exist_ok=True)
    with wave.open(path, "wb") as w:
        w.setnchannels(1)
        w.setsampwidth(2)
        w.setframerate(SR)
        w.writeframes(pcm.tobytes())
    print("wrote", os.path.relpath(path, ROOT), "%.2f s" % (len(x) / SR))


def land_hard():
    rng = np.random.default_rng(7)
    n = int(0.7 * SR)
    t = np.arange(n) / SR
    # body thump: a low tone that drops in pitch and dies fast
    f0 = 45.0 + 70.0 * np.exp(-t / 0.05)
    thump = np.sin(2 * np.pi * np.cumsum(f0) / SR) * np.exp(-t / 0.11)
    thump *= 1.0 - np.exp(-t / 0.002)
    # the dull impact: dark noise burst
    hit = band_noise(n, rng, 60, 900, 0.5) * np.exp(-t / 0.035) * (1.0 - np.exp(-t / 0.0008))
    # gear and clothes slap: short brighter noise
    slap = band_noise(n, rng, 700, 4000, 0.3) * np.exp(-t / 0.018)
    # grit and small stones scattering for a moment after
    grit = np.zeros(n)
    for _ in range(26):
        at = rng.uniform(0.015, 0.32)
        i = int(at * SR)
        ln = int(rng.uniform(0.004, 0.012) * SR)
        if i + ln >= n:
            continue
        grain = band_noise(ln, rng, 1800, 7000) * np.hanning(ln)
        grit[i:i + ln] += grain * rng.uniform(0.15, 0.5) * np.exp(-at / 0.15)
    x = 1.0 * thump + 0.75 * hit + 0.25 * slap + 0.22 * grit
    x *= np.minimum(1.0, (0.7 - t) / 0.05)  # clean tail
    return x


def exhausted_breath():
    rng = np.random.default_rng(11)
    # (in, out) durations: fast panting that slowly calms
    cycles = [(0.26, 0.36), (0.27, 0.40), (0.30, 0.46), (0.34, 0.55)]
    gap = 0.05
    total = sum(a + b for a, b in cycles) + gap * len(cycles) * 2 + 0.35
    n = int(total * SR)
    x = np.zeros(n)
    # inhale: higher and thinner; exhale: open "hah" vowel, louder, with a faint voice
    inhale_peaks = [(1900, 500, 1.0), (3400, 700, 0.8), (900, 300, 0.35)]
    exhale_peaks = [(700, 220, 1.0), (1250, 300, 0.85), (2600, 500, 0.5)]
    pos = int(0.04 * SR)
    for k, (tin, tout) in enumerate(cycles):
        calm = 1.0 - 0.12 * k
        for dur, peaks, amp, voiced in ((tin, inhale_peaks, 0.55, False), (tout, exhale_peaks, 1.0, True)):
            ln = int(dur * SR)
            seg = formant_noise(ln, rng, peaks)
            tt = np.arange(ln) / ln
            env = np.sin(np.pi * np.power(tt, 0.7)) ** 1.5  # quick rise, longer fall
            if voiced:
                vt = np.arange(ln) / SR
                pitch = 118.0 * (1.0 + 0.04 * np.sin(2 * np.pi * 3.0 * vt))
                ph = 2 * np.pi * np.cumsum(pitch) / SR
                voice = sum(np.sin(h * ph) / h ** 1.3 for h in range(1, 9))
                seg = seg + 0.10 * voice / np.max(np.abs(voice))
            x[pos:pos + ln] += seg * env * amp * calm
            pos += ln + int(gap * SR)
    # a touch of room so it does not sound pasted on
    ir_n = int(0.18 * SR)
    ir = rng.standard_normal(ir_n) * np.exp(-np.arange(ir_n) / (0.05 * SR)) * 0.08
    ir[0] = 1.0
    x = np.convolve(x, ir)[:n]
    return x


def damage_edge_png(path, w=1024, h=576):
    y, x = np.mgrid[0:h, 0:w].astype(np.float64)
    nx = (x + 0.5) / w * 2 - 1
    ny = (y + 0.5) / h * 2 - 1
    # rounded-rectangle distance, so the corners are the strongest and the middle stays clear
    p = 6.0
    d = np.power(np.power(np.abs(nx), p) + np.power(np.abs(ny) * 1.05, p), 1.0 / p)
    a = np.clip((d - 0.70) / 0.36, 0, 1) ** 2.0
    # soft, cloudy unevenness (low-pass noise), so the edge looks like blood rushing in, not a flat frame
    rng = np.random.default_rng(3)
    spec = np.fft.rfft2(rng.standard_normal((h, w)))
    fy = np.fft.fftfreq(h)[:, None]
    fx = np.fft.rfftfreq(w)[None, :]
    spec *= np.exp(-(fx ** 2 + fy ** 2) / (2 * 0.012 ** 2))
    cloud = np.fft.irfft2(spec, (h, w))
    cloud = (cloud - cloud.mean()) / (cloud.std() + 1e-9)
    a = np.clip(a * (0.85 + 0.15 * cloud), 0, 1) * 0.72
    r = np.full_like(a, 0.78)
    g = 0.05 + 0.06 * (1 - a)
    b = 0.03 + 0.03 * (1 - a)
    img = np.stack([r, g, b, a], axis=-1)
    px = (np.clip(img, 0, 1) * 255 + 0.5).astype(np.uint8)
    raw = b"".join(b"\x00" + px[row].tobytes() for row in range(h))

    def chunk(tag, data):
        return struct.pack(">I", len(data)) + tag + data + struct.pack(">I", zlib.crc32(tag + data) & 0xFFFFFFFF)

    png = b"\x89PNG\r\n\x1a\n" + chunk(b"IHDR", struct.pack(">IIBBBBB", w, h, 8, 6, 0, 0, 0)) \
        + chunk(b"IDAT", zlib.compress(raw, 9)) + chunk(b"IEND", b"")
    os.makedirs(os.path.dirname(path), exist_ok=True)
    with open(path, "wb") as f:
        f.write(png)
    print("wrote", os.path.relpath(path, ROOT), "%dx%d" % (w, h))


if __name__ == "__main__":
    write_wav(os.path.join(AUDIO_DIR, "SFX_Player_LandHard.wav"), land_hard(), -2.0)
    write_wav(os.path.join(AUDIO_DIR, "SFX_Player_ExhaustedBreath.wav"), exhausted_breath(), -4.0)
    damage_edge_png(os.path.join(TEX_DIR, "T_UI_DamageEdge.png"))
