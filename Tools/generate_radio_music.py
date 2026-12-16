"""
Generates 100% original, royalty-free upbeat island harbor folk-shanty radio music
and a brassy airhorn SFX as 16-bit 44.1kHz mono WAV files for UE5 import.
Features bouncy 122 BPM boom-chick guitar, catchy banjo shanty lead, foot-stomp kick,
washboard shaker, warm accordion pad, and crisp vintage radio warmth.
"""

import math
import os
import random
import struct
import wave

SAMPLE_RATE = 44100
OUT_DIR = os.path.join(
    os.path.dirname(os.path.dirname(os.path.abspath(__file__))),
    "SourceArt",
    "Audio",
    "Radio",
)


def midi_to_hz(midi_note):
    return 440.0 * (2.0 ** ((midi_note - 69) / 12.0))


def karplus_strong_pluck(freq_hz, duration_s, decay=0.9935, brightness=0.55, amp=0.5, seed=1):
    rng = random.Random(seed)
    n_samples = int(duration_s * SAMPLE_RATE)
    period = max(2, int(round(SAMPLE_RATE / max(40.0, freq_hz))))
    buf = [rng.uniform(-1.0, 1.0) for _ in range(period)]
    for _ in range(1):
        buf = [0.5 * (buf[i] + buf[(i + 1) % period]) for i in range(period)]

    out = [0.0] * n_samples
    idx = 0
    for i in range(n_samples):
        val = buf[idx]
        nxt = buf[(idx + 1) % period]
        buf[idx] = decay * ((1.0 - brightness) * 0.5 * (val + nxt) + brightness * val)
        out[i] = val * amp
        idx = (idx + 1) % period

    atk = min(110, n_samples // 10)
    rel = min(900, n_samples // 5)
    for i in range(atk):
        out[i] *= i / float(atk)
    for i in range(rel):
        out[n_samples - 1 - i] *= i / float(rel)
    return out


def make_stomp_kick(duration_s=0.16, amp=0.62):
    n = int(duration_s * SAMPLE_RATE)
    out = [0.0] * n
    phase = 0.0
    for i in range(n):
        t = i / float(SAMPLE_RATE)
        freq = 54.0 + 95.0 * math.exp(-t * 32.0)
        phase += 2.0 * math.pi * freq / SAMPLE_RATE
        env = math.exp(-t * 22.0) * min(1.0, t / 0.004)
        out[i] = math.sin(phase) * env * amp
    return out


def make_shaker_brush(duration_s=0.075, amp=0.22, seed=1):
    rng = random.Random(seed)
    n = int(duration_s * SAMPLE_RATE)
    out = [0.0] * n
    prev = 0.0
    for i in range(n):
        t = i / float(SAMPLE_RATE)
        env = math.exp(-t * 48.0) * min(1.0, t / 0.005)
        x = rng.uniform(-1.0, 1.0)
        hp = x - 0.85 * prev  # crisp high-frequency washboard/shaker
        prev = x
        out[i] = hp * env * amp
    return out


def make_accordion_chord(midis, duration_s, amp=0.12):
    n = int(duration_s * SAMPLE_RATE)
    out = [0.0] * n
    freqs = [midi_to_hz(m) for m in midis]
    for i in range(n):
        t = i / float(SAMPLE_RATE)
        env = min(1.0, t / 0.08) * min(1.0, max(0.0, (duration_s - t) / 0.12))
        vib = 1.0 + 0.004 * math.sin(2.0 * math.pi * 5.2 * t)
        s = 0.0
        for f in freqs:
            # Reed-like rich harmonics (1st + 2nd + 3rd)
            w = 2.0 * math.pi * f * vib * t
            s += 0.55 * math.sin(w) + 0.30 * math.sin(2.0 * w) + 0.15 * math.sin(3.0 * w)
        out[i] = (s / max(1, len(freqs))) * env * amp
    return out


def apply_warm_radio_filter(samples, hp_hz=170.0, lp_hz=5400.0):
    dt = 1.0 / SAMPLE_RATE
    rc_hp = 1.0 / (2.0 * math.pi * hp_hz)
    alpha_hp = rc_hp / (rc_hp + dt)

    rc_lp = 1.0 / (2.0 * math.pi * lp_hz)
    alpha_lp = dt / (rc_lp + dt)

    out = [0.0] * len(samples)
    prev_in = 0.0
    prev_hp = 0.0
    prev_lp = 0.0
    for i, x in enumerate(samples):
        hp = alpha_hp * (prev_hp + x - prev_in)
        prev_in = x
        prev_hp = hp
        lp = prev_lp + alpha_lp * (hp - prev_lp)
        prev_lp = lp
        out[i] = math.tanh(lp * 1.25)
    return out


def save_wav(path, samples):
    os.makedirs(os.path.dirname(path), exist_ok=True)
    peak = max((abs(s) for s in samples), default=1.0)
    scale = 0.90 / max(peak, 1e-6)
    with wave.open(path, "w") as wf:
        wf.setnchannels(1)
        wf.setsampwidth(2)
        wf.setframerate(SAMPLE_RATE)
        frames = bytearray()
        for s in samples:
            v = int(max(-32767, min(32767, s * scale * 32767.0)))
            frames.extend(struct.pack("<h", v))
        wf.writeframes(bytes(frames))
    print(f"WROTE: {path} ({len(samples)/SAMPLE_RATE:.1f}s)")


def add_into(mix, clip, start_sample):
    total = len(mix)
    for i, v in enumerate(clip):
        mix[(start_sample + i) % total] += v


def generate_island_harbor_loop():
    # Upbeat 122 BPM 8-bar cheerful harbor folk-shanty groove (~15.74s seamless loop)
    # Progression in G Major (bright & cheeky): G -> C -> G -> D -> G -> C -> D -> G
    bpm = 122.0
    beat_s = 60.0 / bpm
    total_beats = 32
    total_samples = int(round(total_beats * beat_s * SAMPLE_RATE))
    mix = [0.0] * total_samples

    # (bass1, bass3, strum_chord_midis, melody_pairs[(beat_offset, midi, dur)])
    bars = [
        (43, 50, [55, 59, 62, 67], [(0.0, 74, 0.35), (0.5, 76, 0.30), (1.0, 79, 0.45), (1.5, 76, 0.30), (2.0, 74, 0.35), (2.5, 71, 0.35), (3.0, 67, 0.45)]),  # G
        (48, 55, [60, 64, 67, 72], [(0.0, 72, 0.35), (0.5, 74, 0.30), (1.0, 76, 0.45), (1.5, 79, 0.35), (2.0, 76, 0.35), (2.5, 74, 0.30), (3.0, 72, 0.45)]),  # C
        (43, 50, [55, 59, 62, 67], [(0.0, 74, 0.30), (0.5, 74, 0.30), (1.0, 79, 0.40), (1.5, 78, 0.30), (2.0, 76, 0.35), (2.5, 74, 0.30), (3.0, 71, 0.45)]),  # G
        (50, 45, [57, 62, 66, 69], [(0.0, 69, 0.35), (0.5, 71, 0.30), (1.0, 74, 0.45), (1.5, 76, 0.30), (2.0, 74, 0.40), (3.0, 69, 0.45)]),                   # D
        (43, 50, [55, 59, 62, 67], [(0.0, 79, 0.35), (0.5, 79, 0.25), (1.0, 76, 0.35), (1.5, 74, 0.30), (2.0, 71, 0.35), (2.5, 74, 0.35), (3.0, 79, 0.45)]),  # G
        (48, 55, [60, 64, 67, 72], [(0.0, 81, 0.35), (0.5, 79, 0.30), (1.0, 76, 0.40), (1.5, 74, 0.30), (2.0, 72, 0.35), (2.5, 74, 0.35), (3.0, 76, 0.45)]),  # C
        (50, 45, [57, 62, 66, 69], [(0.0, 74, 0.30), (0.5, 76, 0.30), (1.0, 78, 0.35), (1.5, 79, 0.35), (2.0, 81, 0.40), (2.5, 78, 0.30), (3.0, 74, 0.45)]),  # D
        (43, 50, [55, 59, 62, 67], [(0.0, 79, 0.40), (1.0, 74, 0.35), (1.5, 71, 0.30), (2.0, 67, 0.55), (3.0, 71, 0.30), (3.5, 74, 0.30)]),                   # G turnaround
    ]

    kick = make_stomp_kick()
    seed = 500
    for bar_idx, (b1, b3, chord, melody) in enumerate(bars):
        bar_beat = bar_idx * 4.0

        # Warm accordion backing pad
        pad = make_accordion_chord(chord[:3], 3.8 * beat_s, amp=0.11)
        add_into(mix, pad, int(bar_beat * beat_s * SAMPLE_RATE))

        # Boom-chick rhythm: kick + bass on beats 1 & 3, choppy guitar strum + shaker on 2 & 4
        for beat_off, b_midi in ((0.0, b1), (2.0, b3)):
            st = int((bar_beat + beat_off) * beat_s * SAMPLE_RATE)
            add_into(mix, kick, st)
            bass_n = karplus_strong_pluck(midi_to_hz(b_midi), 0.52, decay=0.994, brightness=0.30, amp=0.52, seed=seed)
            add_into(mix, bass_n, st)
            seed += 1

        for beat_off in (1.0, 3.0):
            st = int((bar_beat + beat_off) * beat_s * SAMPLE_RATE)
            shaker = make_shaker_brush(0.08, amp=0.26, seed=seed)
            add_into(mix, shaker, st)
            seed += 1
            # Quick staggered acoustic chord chop ("chick!")
            for s_idx, cm in enumerate(chord):
                chop = karplus_strong_pluck(midi_to_hz(cm), 0.22, decay=0.986, brightness=0.68, amp=0.20, seed=seed)
                add_into(mix, chop, st + s_idx * 180)
                seed += 1

        # Light offbeat shaker ticks for groove
        for off in (0.5, 1.5, 2.5, 3.5):
            st = int((bar_beat + off) * beat_s * SAMPLE_RATE)
            add_into(mix, make_shaker_brush(0.05, amp=0.11, seed=seed), st)
            seed += 1

        # Bouncy bright banjo/mandolin shanty lead
        for m_off, m_midi, m_dur in melody:
            st = int((bar_beat + m_off) * beat_s * SAMPLE_RATE)
            lead = karplus_strong_pluck(midi_to_hz(m_midi), m_dur, decay=0.992, brightness=0.78, amp=0.38, seed=seed)
            add_into(mix, lead, st)
            seed += 1

    # Subtle vinyl/radio warmth without muddying the bounce
    rng = random.Random(909)
    for i in range(total_samples):
        crackle = rng.uniform(-0.10, 0.10) if rng.random() < 0.0009 else 0.0
        mix[i] += rng.uniform(-0.005, 0.005) + crackle

    filtered = apply_warm_radio_filter(mix, hp_hz=170.0, lp_hz=5400.0)
    save_wav(os.path.join(OUT_DIR, "SFX_Radio_IslandHarborLoop.wav"), filtered)


def generate_airhorn_blast():
    duration_s = 1.15
    n_samples = int(duration_s * SAMPLE_RATE)
    out = [0.0] * n_samples
    freqs = [392.0, 493.88, 784.0, 987.77, 1174.66]
    weights = [0.45, 0.42, 0.28, 0.22, 0.14]
    for i in range(n_samples):
        t = i / float(SAMPLE_RATE)
        env = min(1.0, t / 0.025) * min(1.0, max(0.0, (duration_s - t) / 0.14))
        wobble = 1.0 + 0.012 * math.sin(2.0 * math.pi * 14.0 * t)
        val = 0.0
        for f, w in zip(freqs, weights):
            val += w * math.sin(2.0 * math.pi * f * wobble * t)
        out[i] = math.tanh(val * 2.2) * env
    save_wav(os.path.join(OUT_DIR, "SFX_Prop_RustyAirhorn.wav"), out)


def generate_night_campfire_loop():
    # Original moody 92 BPM Am acoustic guitar + banjo + ocean surf loop (great for night/dorm/campfire!)
    bpm = 92.0
    beat_s = 60.0 / bpm
    total_beats = 32
    total_samples = int(round(total_beats * beat_s * SAMPLE_RATE))
    mix = [0.0] * total_samples

    progression = [
        (45, [52, 57, 60, 64, 60, 57, 64, 60], [69, 72]),  # Am
        (41, [48, 53, 57, 60, 57, 53, 60, 57], [65, 69]),  # F
        (48, [52, 55, 60, 64, 60, 55, 64, 60], [67, 72]),  # C
        (43, [50, 55, 59, 62, 59, 55, 62, 59], [67, 71]),  # G
        (45, [52, 57, 60, 64, 60, 57, 64, 60], [72, 69]),  # Am
        (41, [48, 53, 57, 60, 57, 53, 60, 57], [69, 65]),  # F
        (40, [47, 52, 56, 59, 62, 59, 56, 52], [68, 71]),  # E7
        (45, [52, 57, 60, 64, 60, 57, 52, 57], [69, 64]),  # Am
    ]

    seed = 101
    for bar_idx, (bass_midi, arp, banjo) in enumerate(progression):
        bar_start_beat = bar_idx * 4.0
        for b_off, b_amp in ((0.0, 0.55), (2.0, 0.42)):
            st = int((bar_start_beat + b_off) * beat_s * SAMPLE_RATE)
            add_into(mix, karplus_strong_pluck(midi_to_hz(bass_midi), 1.35, decay=0.996, brightness=0.25, amp=b_amp, seed=seed), st)
            seed += 1
        for step, midi in enumerate(arp):
            st = int((bar_start_beat + step * 0.5) * beat_s * SAMPLE_RATE)
            amp = 0.34 if step % 2 == 0 else 0.24
            add_into(mix, karplus_strong_pluck(midi_to_hz(midi), 0.95, decay=0.994, brightness=0.45, amp=amp, seed=seed), st)
            seed += 1
        for idx, b_midi in enumerate(banjo):
            st = int((bar_start_beat + 1.5 + idx * 1.5) * beat_s * SAMPLE_RATE)
            add_into(mix, karplus_strong_pluck(midi_to_hz(b_midi), 0.55, decay=0.990, brightness=0.72, amp=0.20, seed=seed), st)
            seed += 1

    rng = random.Random(777)
    surf_lp = 0.0
    for i in range(total_samples):
        t = i / float(SAMPLE_RATE)
        swell = 0.5 + 0.5 * math.sin(2.0 * math.pi * 2.0 * t / (total_beats * beat_s))
        noise = rng.uniform(-1.0, 1.0)
        surf_lp = surf_lp + 0.03 * (noise - surf_lp)
        crackle = rng.uniform(-0.18, 0.18) if rng.random() < 0.0018 else 0.0
        mix[i] += surf_lp * (0.06 + 0.06 * swell) + rng.uniform(-0.012, 0.012) + crackle

    filtered = apply_warm_radio_filter(mix, hp_hz=280.0, lp_hz=3300.0)
    save_wav(os.path.join(OUT_DIR, "SFX_Radio_NightCampfireLoop.wav"), filtered)


if __name__ == "__main__":
    generate_island_harbor_loop()
    generate_night_campfire_loop()
    generate_airhorn_blast()
