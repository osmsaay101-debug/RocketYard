"""
Rocket Yard - Procedural 44.1kHz 16-bit WAV Audio Generator
Generates 6 rich, seamless-looping / cinematic WAV files in SourceArt/Audio/Environment/:
  1. AMB_Ocean_Waves.wav       (16s seamless loop)
  2. AMB_Forest_Wind.wav       (14s seamless loop)
  3. AMB_Campfire_Crackle.wav  (10s seamless loop)
  4. AMB_Volcano_MineEcho.wav  (14s seamless loop)
  5. SFX_Guard_EveningSiren.wav(6s prison klaxon horn)
  6. SFX_Rocket_LaunchRoar.wav (12s ignition + roaring liftoff)
"""

import math
import os
import wave
import numpy as np

_RY_ROOT = os.path.normpath(os.path.join(os.path.dirname(os.path.abspath(__file__)), ".."))  # F7-04: repo root
OUT_DIR = os.path.join(_RY_ROOT, "SourceArt", r"Audio\Environment")
os.makedirs(OUT_DIR, exist_ok=True)
SR = 44100


def save_wav(path, sig):
    sig = np.clip(sig, -0.98, 0.98)
    pcm = (sig * 32767.0).astype(np.int16)
    with wave.open(path, "wb") as wf:
        wf.setnchannels(1)
        wf.setsampwidth(2)
        wf.setframerate(SR)
        wf.writeframes(pcm.tobytes())
    print(f"[WAV OK] {os.path.basename(path):28s} | {len(sig)/SR:5.1f}s | {os.path.getsize(path)//1024:4d} KB")


def band_noise(n, f_lo, f_hi, seed=1):
    """Exact seamless periodic band-limited noise via FFT (loops with ZERO click!)."""
    rng = np.random.default_rng(seed)
    white = rng.standard_normal(n)
    spec = np.fft.rfft(white)
    freqs = np.fft.rfftfreq(n, d=1.0 / SR)
    mask = ((freqs >= f_lo) & (freqs <= f_hi)).astype(np.float64)
    # Soft rolloff edges
    lo_t = np.clip((freqs - f_lo * 0.7) / max(f_lo * 0.6, 1.0), 0.0, 1.0)
    hi_t = np.clip((f_hi * 1.3 - freqs) / max(f_hi * 0.6, 1.0), 0.0, 1.0)
    filt = lo_t * hi_t * (1.0 / np.sqrt(np.maximum(freqs, 20.0) / 100.0))
    spec *= filt * (freqs > 15.0)
    out = np.fft.irfft(spec, n=n)
    return out / (np.max(np.abs(out)) + 1e-8)


def gen_ocean_waves():
    dur = 16.0
    n = int(SR * dur)
    t = np.linspace(0, dur, n, endpoint=False)
    # 2 slow overlapping surf cycles (seamless integer periods: 2 & 3 cycles per 16s!)
    swell = 0.55 + 0.30 * np.sin(2 * math.pi * 2 * t / dur) + 0.15 * np.sin(2 * math.pi * 3 * t / dur + 1.1)
    foam  = np.power(np.clip(np.sin(2 * math.pi * 2 * t / dur - 0.6) * 0.5 + 0.5, 0, 1), 2.2)
    deep_surf = band_noise(n, 40, 320, seed=101) * swell * 0.52
    shingle   = band_noise(n, 400, 3400, seed=102) * (0.14 + 0.38 * foam)
    breeze    = band_noise(n, 180, 950, seed=103) * 0.12
    save_wav(os.path.join(OUT_DIR, "AMB_Ocean_Waves.wav"), (deep_surf + shingle + breeze) * 0.75)


def gen_forest_wind():
    dur = 14.0
    n = int(SR * dur)
    t = np.linspace(0, dur, n, endpoint=False)
    gust = 0.45 + 0.32 * np.sin(2 * math.pi * 1 * t / dur) + 0.23 * np.sin(2 * math.pi * 2 * t / dur + 2.0)
    leaves = band_noise(n, 320, 2600, seed=201) * gust * 0.36
    low_air = band_noise(n, 60, 280, seed=202) * (0.4 + 0.3 * gust) * 0.28
    # 3 subtle distant tropical bird chirps
    birds = np.zeros(n)
    for start_s, f0, f1 in [(2.4, 2400, 3100), (7.8, 2800, 2100), (11.2, 2600, 3300)]:
        i0 = int(start_s * SR)
        ln = int(0.18 * SR)
        tb = np.linspace(0, 0.18, ln)
        env = np.sin(math.pi * tb / 0.18) ** 2
        freq = f0 + (f1 - f0) * (tb / 0.18)
        birds[i0:i0 + ln] += np.sin(2 * math.pi * np.cumsum(freq) / SR) * env * 0.08
    save_wav(os.path.join(OUT_DIR, "AMB_Forest_Wind.wav"), (leaves + low_air + birds) * 0.80)


def gen_campfire():
    dur = 10.0
    n = int(SR * dur)
    t = np.linspace(0, dur, n, endpoint=False)
    flicker = 0.65 + 0.22 * np.sin(2 * math.pi * 3 * t / dur) + 0.13 * np.sin(2 * math.pi * 7 * t / dur)
    rumble = band_noise(n, 45, 240, seed=301) * flicker * 0.48
    hiss   = band_noise(n, 600, 4200, seed=302) * flicker * 0.16
    # Crisp wood crackles & snaps
    rng = np.random.default_rng(303)
    crackles = np.zeros(n)
    for _ in range(85):
        pos = int(rng.integers(200, n - 1200))
        ln = int(rng.integers(120, 650))
        env = np.exp(-np.linspace(0, 8.0, ln))
        amp = rng.uniform(0.12, 0.55)
        crackles[pos:pos + ln] += rng.standard_normal(ln) * env * amp
    save_wav(os.path.join(OUT_DIR, "AMB_Campfire_Crackle.wav"), (rumble + hiss + crackles) * 0.78)


def gen_volcano_mine_echo():
    dur = 14.0
    n = int(SR * dur)
    t = np.linspace(0, dur, n, endpoint=False)
    throb = 0.60 + 0.25 * np.sin(2 * math.pi * 1 * t / dur) + 0.15 * np.sin(2 * math.pi * 2 * t / dur + 1.4)
    cavern = band_noise(n, 30, 140, seed=401) * throb * 0.58
    draft  = band_noise(n, 160, 520, seed=402) * (0.35 + 0.35 * throb) * 0.22
    # Occasional echoing water drips
    drips = np.zeros(n)
    for start_s, f_base in [(3.1, 1180), (8.6, 1340), (11.9, 1060)]:
        for echo_k, (delay, gain) in enumerate([(0.0, 0.22), (0.28, 0.11), (0.58, 0.05)]):
            i0 = int((start_s + delay) * SR)
            ln = int(0.065 * SR)
            if i0 + ln < n:
                td = np.linspace(0, 0.065, ln)
                env = np.exp(-td * 55.0)
                f = f_base * (1.0 + 0.45 * td / 0.065)
                drips[i0:i0 + ln] += np.sin(2 * math.pi * np.cumsum(f) / SR) * env * gain
    save_wav(os.path.join(OUT_DIR, "AMB_Volcano_MineEcho.wav"), (cavern + draft + drips) * 0.80)


def gen_guard_siren():
    dur = 6.0
    n = int(SR * dur)
    t = np.linspace(0, dur, n, endpoint=False)
    # 2 dramatic prison klaxon horn blasts (0.1..2.6s and 3.1..5.6s)
    sig = np.zeros(n)
    for s0, s1 in [(0.15, 2.55), (3.10, 5.55)]:
        mask = (t >= s0) & (t <= s1)
        lt = (t[mask] - s0) / (s1 - s0)
        # Rising pitch then slight drop (classic rusty prison air-raid klaxon!)
        pitch = 320.0 + 185.0 * np.sin(math.pi * np.power(lt, 0.72))
        ph = 2 * math.pi * np.cumsum(pitch) / SR
        # Rich brassy harmonics
        horn = 0.55 * np.sin(ph) + 0.28 * np.sin(2 * ph) + 0.16 * np.sin(3 * ph) + 0.08 * np.sin(4 * ph)
        env = np.clip(lt * 10.0, 0, 1) * np.clip((1.0 - lt) * 8.0, 0, 1)
        sig[mask] += horn * env
    # Subtle island echo tail
    delay = int(0.24 * SR)
    sig[delay:] += sig[:-delay] * 0.28
    save_wav(os.path.join(OUT_DIR, "SFX_Guard_EveningSiren.wav"), sig * 0.72)


def gen_rocket_launch_roar():
    dur = 12.0
    n = int(SR * dur)
    t = np.linspace(0, dur, n, endpoint=False)
    # 0..2.2s: Ignition build-up | 2.2..8.5s: Massive thruster roar | 8.5..12.0s: Sky fade
    env_main = np.where(
        t < 2.2, 0.18 + 0.82 * np.power(t / 2.2, 1.8),
        np.where(t < 8.0, 1.0, np.clip(1.0 - (t - 8.0) / 4.0, 0.0, 1.0) ** 1.5)
    )
    sub_roar  = band_noise(n, 28, 180, seed=601) * env_main * 0.68
    mid_jet   = band_noise(n, 180, 1400, seed=602) * env_main * 0.55
    crackle   = band_noise(n, 1600, 6200, seed=603) * env_main * (0.25 + 0.22 * np.sin(2 * math.pi * 11 * t))
    # Ignition boom at t=2.15s
    boom_t = np.clip(t - 2.10, 0, 10)
    boom = np.where(t >= 2.10, np.sin(2 * math.pi * 52.0 * boom_t) * np.exp(-boom_t * 3.8) * 0.55, 0.0)
    save_wav(os.path.join(OUT_DIR, "SFX_Rocket_LaunchRoar.wav"), (sub_roar + mid_jet + crackle + boom) * 0.72)


if __name__ == "__main__":
    print("=== Synthesizing 6 Rocket Yard Island & Rocket WAV Files ===")
    gen_ocean_waves()
    gen_forest_wind()
    gen_campfire()
    gen_volcano_mine_echo()
    gen_guard_siren()
    gen_rocket_launch_roar()
    print("=== All 6 WAV Files Generated OK! ===")
