"""G-42: Synthesizes a punchy, comedic snare drumroll + ba-dum-TISS WAV for the cave Trampet prop."""
import math
import os
import random
import struct
import wave

OUT_DIR = r"C:\Users\Taha\.gemini\antigravity\brain\ce4b159d-4f6d-4808-b36d-8204120e5311\scratch"
os.makedirs(OUT_DIR, exist_ok=True)
OUT_WAV = os.path.join(OUT_DIR, "SFX_Prop_SnareDrum.wav")

SR = 44100
DURATION = 1.45
N = int(SR * DURATION)
samples = [0.0] * N
rng = random.Random(42)


def add_snare_hit(start_s, amp=0.55, pitch=185.0, decay=0.09, wire_amt=0.65):
    i0 = int(start_s * SR)
    length = int((decay * 4.5) * SR)
    hp = 0.0
    prev_n = 0.0
    for k in range(length):
        idx = i0 + k
        if idx >= N:
            break
        t = k / SR
        body = math.sin(2.0 * math.pi * (pitch * math.exp(-t * 18.0) + 120.0) * t) * math.exp(-t / (decay * 0.45))
        n_raw = rng.uniform(-1.0, 1.0)
        hp = 0.85 * (hp + n_raw - prev_n)
        prev_n = n_raw
        wires = hp * math.exp(-t / decay) * wire_amt
        samples[idx] += amp * (0.55 * body + 0.75 * wires)


def add_tom_hit(start_s, amp=0.62, pitch=125.0, decay=0.14):
    i0 = int(start_s * SR)
    length = int((decay * 4.0) * SR)
    for k in range(length):
        idx = i0 + k
        if idx >= N:
            break
        t = k / SR
        freq = pitch * (1.0 + 0.65 * math.exp(-t * 28.0))
        body = math.sin(2.0 * math.pi * freq * t) * math.exp(-t / decay)
        samples[idx] += amp * body


def add_crash(start_s, amp=0.45, decay=0.42):
    i0 = int(start_s * SR)
    length = int(min(N - i0, int(decay * 3.8 * SR)))
    hp1 = 0.0
    hp2 = 0.0
    prev1 = 0.0
    prev2 = 0.0
    # Metallic shimmer partials + high-passed noise
    partials = [3420.0, 4870.0, 6190.0, 7930.0]
    for k in range(length):
        t = k / SR
        n_raw = rng.uniform(-1.0, 1.0)
        hp1 = 0.90 * (hp1 + n_raw - prev1)
        prev1 = n_raw
        hp2 = 0.86 * (hp2 + hp1 - prev2)
        prev2 = hp1
        shimmer = sum(math.sin(2.0 * math.pi * f * t) for f in partials) * 0.12
        env = math.exp(-t / decay) * (1.0 - math.exp(-t / 0.004))
        samples[i0 + k] += amp * env * (0.75 * hp2 + shimmer)


# Quick playful snare roll ("tr-r-r-r-r")
for r_i, t in enumerate([0.00, 0.055, 0.105, 0.155, 0.200, 0.245]):
    add_snare_hit(t, amp=0.22 + 0.04 * r_i, pitch=200.0 + r_i * 6.0, decay=0.055, wire_amt=0.8)

# Classic comedic "BA-DUM-TISS!"
add_snare_hit(0.32, amp=0.72, pitch=210.0, decay=0.085, wire_amt=0.75)   # BA
add_tom_hit(0.47, amp=0.78, pitch=118.0, decay=0.145)                    # DUM
add_crash(0.62, amp=0.58, decay=0.38)                                    # TISS!
add_snare_hit(0.62, amp=0.25, pitch=240.0, decay=0.07, wire_amt=0.9)     # rim snap

# Normalize with soft limiter
peak = max(abs(s) for s in samples) or 1.0
scale = 0.92 / peak
pcm = bytearray()
for s in samples:
    v = math.tanh(s * scale * 1.15)
    pcm.extend(struct.pack("<h", int(max(-1.0, min(1.0, v)) * 32767)))

with wave.open(OUT_WAV, "wb") as wf:
    wf.setnchannels(1)
    wf.setsampwidth(2)
    wf.setframerate(SR)
    wf.writeframes(bytes(pcm))

print(f"GENERATED: {OUT_WAV} samples={N} duration={DURATION:.2f}s")
