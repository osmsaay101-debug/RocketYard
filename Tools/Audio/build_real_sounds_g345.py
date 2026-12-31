# G-345: puts real recordings in the place of every sound that was computed by code: the files our scripts made,
# and the short effects the game computed while it ran (URYTactileFX and CaveOddity).
#   python Tools/Audio/build_real_sounds_g345.py <folder with the recordings> [name ...]
# Needs numpy and soundfile. The names of the recordings and their packs stand in SourceArt/Audio/CREDITS.md.
# A new file gets the loudness of the sound it replaces (g345_levels.json), so the volumes in the code still fit.
import json
import os
import sys

import numpy as np
import soundfile as sf

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
from build_chosen_sounds_g318 import G, L, P, cut, load, loudness, ride
from g07_audiolib import RATE, resample, write_wav

OUT = os.path.join(HERE, "..", "..", "SourceArt", "Audio")
LEVELS = os.path.join(HERE, "g345_levels.json")


def S(*parts):  # several cuts laid one after the other: (job, at this second, dB)
    return dict(how="seq", parts=parts)


def shaped(job, up, down):  # comes and goes softly
    return dict(job, up=up, down=down)


def soft(job, hz):  # takes the edge off what lies above so many Hz
    return dict(job, soft=hz)


def sand(foot, thud, start, pitch):  # G-352: the grains of a clean recording and the weight of a foot under them
    return S((shaped(soft(P("FS Ground Civilian Walk N0%d" % thud, start, start + 0.3, 0.8, 0.15), 260), 0.012, 0.16), 0.0, 0),
             (dict(shaped(soft(P("Fantozzi-Sand%s.flac" % foot, 0.0, 0.5, pitch, 0.1, low=250), 3800), 0.035, 0.26), calm=0.03), 0.012, -8))


VOICE = "EMOTE Robert, Man, Curiosity 09, Mic A.wav"
GRUNT = "Grunts 16.wav"
TILE = "Backgammon Piece 21.wav"
CHESS = "Chess Pieces Rolling On Chess Board 20.wav"
SLAP = "Hand-to-Hand Combat - Body Hits - Face Slap Hard 04.wav"
POLE = "Whoosh_Swing_Fishing Pole_Full"
ICE = "ICEBrk_FROZEN FARMLAND Ice Crack hammer pull short"
REFEREE = "Referee Whistles 11"
SNARE = "VSCO2 - Snare2-HitSN_%s_Sum.wav"
WELD = "Arc Weld Electrical Sparks 3.wav"
BURGER = "Pressing Down Sizzling Burger.wav"
SNAP = "WOODBrk_Snap09"
IMPACT = "Impacts Soft - Short, Crack.wav"
CHICKEN = "TOYS Squeaky Chicken"
LEAVES = "SON_The_Rustle_004"
BELLOWS = "MEDIEVAL, Smithy - 24 - Bellows"
CREAK = "Bluezone_BC0254_wood_creaking_tree_005.wav"
CRANK = "VSCO2 - Ratchet1-Crank_v1_rr%d_Sum.wav"
STEAM = "AIRBrst_Steam Release Short 03"


def tile(pitch, end=0.12):
    return P(TILE, 0.004, end, pitch, 0.03)


JOBS = {
    # files our scripts made
    "Canteen/SFX_Keeper_Mm_01": P(VOICE, 0.27, 0.95, 1.0, 0.15),
    "Canteen/SFX_Keeper_Mm_02": P(VOICE, 0.0, 1.05, 1.0, 0.15),
    "Canteen/SFX_Keeper_No": S((P(GRUNT, 0.0, 0.24, 0.92, 0.06), 0.0, -2), (P(GRUNT, 0.0, 0.36, 0.78, 0.12), 0.33, 0)),
    "Cards/SFX_Card_Pisti": S((P(SLAP, 0.03, 0.15, 1.0, 0.04), 0.0, 0), (P("cc100b - sfx100v2_wood_hit_02.ogg", 0.006, 0.36, 1.0, 0.1), 0.0, 0)),
    "Cards/SFX_Card_Pisti_Swish": P(POLE, 0.015, 0.075, 0.42, 0.004),
    "Club/SFX_Club_Boo": shaped(P("Crowd,Bar  Pub,Male,Boo,Aww", 2.0, 3.7, 1.0, 0.5), 0.12, 0.6),
    "Club/SFX_Club_Cheer": shaped(P("audience_cheers_13.wav", 0.35, 2.75, 1.0, 0.8), 0.08, 0.9),
    "Dorm/SFX_Dorm_ToiletPlop_01": P("water - plop_02.ogg", 0.05, 0.36, 0.9, 0.08),
    "Dorm/SFX_Dorm_ToiletPlop_02": S((P("water - plop_02.ogg", 0.05, 0.36, 0.75, 0.08), 0.0, 0), (P("water - plop_01.ogg", 0, 0.3, 0.95, 0.08), 0.37, -7)),
    "Environment/SFX_Detector_Beep": P("BEEPMed_Thermometer_Beep11", 0.01, 0.09, 1.0, 0.012),
    "Environment/SFX_Ball_Rim_01": P("Basketball street game - Basketball hits backboard hoop", 0.0, 0.5, 1.0, 0.15, low=90),
    "Environment/SFX_Fish_Catch": P("balığı çıkarma.mp3", 0.2, 1.0, 1.0, 0.25),
    "Environment/SFX_Mine_CrystalCrack": P(ICE, 0.565, 1.35, 1.0, 0.2),
    "Environment/SFX_Mine_CrystalPeel": S((P("Wine Glass Hit Higher Pitch.wav", 0.2, 0.98, 0.5, 0.3), 0.0, 0), (P(ICE, 0.565, 0.72, 1.2, 0.05), 0.0, -9)),
    "Environment/SFX_Tuktuk_Engine_Loop": L("Ape_P703V_t10_Ext_Idle", 10.6, 6.0, 0.5, even=1.0),
    "Gym/SFX_Gym_Whoosh": P(POLE, 0.745, 0.97, 0.8, 0.08),
    "Okey/SFX_Okey_Draw_01": S((P(CHESS, 1.05, 1.22, 1.0, 0.04), 0.0, -8), (tile(1.02), 0.13, 0)),
    "Okey/SFX_Okey_Draw_02": S((P(CHESS, 1.42, 1.58, 1.0, 0.04), 0.0, -8), (tile(0.95), 0.12, 0)),
    "Okey/SFX_Okey_Open": S(*[(tile(p), t, g) for p, t, g in ((0.96, 0.0, 0), (1.05, 0.12, -2), (0.92, 0.23, 0), (1.02, 0.37, -1), (0.88, 0.5, 1))]),
    "Okey/SFX_Okey_Shuffle": shaped(P(CHESS, 0.09, 1.75, 1.0, 0.3), 0.02, 0.3),
    "Okey/SFX_Okey_Tile_01": tile(1.0),
    "Okey/SFX_Okey_Tile_02": tile(0.9),
    "Okey/SFX_Okey_Tile_03": tile(1.09),
    "Player/SFX_SoilVacuum_Soil_Loop": dict(G("VEHCnst_Bucket Pour Earth", 0.3, 2.2, 4.0), hum=250),
    "Player/Footsteps/SFX_Step_Sand_01": sand("L1", 3, 0.0, 0.88),
    "Player/Footsteps/SFX_Step_Sand_02": sand("R1", 5, 0.0, 0.90),
    "Player/Footsteps/SFX_Step_Sand_03": sand("L2", 3, 0.0, 0.82),
    "Player/Footsteps/SFX_Step_Sand_04": sand("R2", 5, 0.0, 0.80),
    "Player/Footsteps/SFX_Step_Sand_05": sand("R3", 3, 0.0, 0.84),
    "Radio/SFX_Prop_RustyAirhorn": P("narrowboat_t23_var_sfx_horn", 0.03, 1.25, 1.0, 0.12),
    # a short roll, then ba - dum - tiss
    "Radio/SFX_Prop_SnareDrum": S((P("VSCO2 - Snare2-rollSN_v5_rr1_Sum.wav", 0.5, 0.82, 1.0, 0.05), 0.0, -9), (P(SNARE % "v9_rr1", 0, 0.3, 1.0, 0.1), 0.32, 0),
                                  (P("VSCO2 - Snare2-HitNS_v6_rr1_Sum.wav", 0, 0.4, 0.62, 0.12), 0.49, 1), (P(SNARE % "v7_rr1", 0, 0.3, 1.0, 0.1), 0.68, -5),
                                  (P("VSCO2 - cymbal-crashshort_v1.wav", 0, 1.3, 1.0, 0.6), 0.68, 0)),
    "Sports/SFX_Ref_Whistle_Long": P(REFEREE, 0.19, 1.3, 1.0, 0.2, low=700),
    "Sports/SFX_Ref_Whistle_Short": P(REFEREE, 0.21, 0.57, 1.0, 0.1, low=700),
    # what the game computed while it ran: URYTactileFX
    "Tactile/SFX_Tactile_Ratchet_01": P(CRANK % 1, 0, 0.42, 1.0, 0.12),
    "Tactile/SFX_Tactile_Ratchet_02": P(CRANK % 2, 0, 0.42, 1.0, 0.12),
    "Tactile/SFX_Tactile_Click_01": P("cc100 - switch_01.ogg", 0.02, 0.12, 1.25, 0.04),
    "Tactile/SFX_Tactile_Click_02": P("cc100b - sfx100v2_switch_01.ogg", 0.008, 0.11, 1.3, 0.04),
    "Tactile/SFX_Tactile_Click_03": P("cc100b - sfx100v2_switch_02.ogg", 0.012, 0.11, 1.2, 0.04),
    "Tactile/SFX_Tactile_Hiss_01": P(STEAM, 0.0, 1.05, 0.8, 0.4),
    "Tactile/SFX_Tactile_Arc_01": P(WELD, 0.37, 1.0, 1.0, 0.06, low=60),
    "Tactile/SFX_Tactile_Arc_02": P(WELD, 1.0, 1.6, 1.0, 0.06, low=60),
    "Tactile/SFX_Tactile_Arc_03": P(WELD, 8.9, 9.5, 1.0, 0.06, low=60),
    "Tactile/SFX_Tactile_Sizzle_01": shaped(P(BURGER, 2.4, 3.6), 0.12, 0.35),
    "Tactile/SFX_Tactile_Sizzle_02": shaped(P(BURGER, 3.9, 5.1), 0.12, 0.35),
    "Tactile/SFX_Tactile_Crack_01": P(SNAP, 0.565, 0.79, 1.0, 0.08),
    "Tactile/SFX_Tactile_Crack_02": P(IMPACT, 0.005, 0.2, 1.0, 0.08),
    "Tactile/SFX_Tactile_Crack_03": P("breakfall - bfh1_rock_breaking_01.ogg", 0.01, 0.3, 0.9, 0.1),
    "Tactile/SFX_Tactile_Thud_01": P("cc100b - sfx100v2_wood_hit_01.ogg", 0.02, 0.32, 0.9, 0.1),
    "Tactile/SFX_Tactile_Thud_02": P("cc100b - sfx100v2_hit_02.ogg", 0.02, 0.3, 0.9, 0.1),
    "Tactile/SFX_Tactile_Thud_03": P("cc100 - hit_03.ogg", 0.01, 0.3, 0.85, 0.1),
    "Tactile/SFX_Tactile_Squeak_01": shaped(P(CHICKEN, 0.43, 0.74, 1.4, 0.05), 0.02, 0.06),
    "Tactile/SFX_Tactile_Squeak_02": shaped(P(CHICKEN, 0.66, 0.97, 1.5, 0.05), 0.03, 0.06),
    "Tactile/SFX_Tactile_Rustle_01": shaped(soft(P(LEAVES, 1.5, 2.15, low=150), 3500), 0.12, 0.25),
    "Tactile/SFX_Tactile_Rustle_02": shaped(soft(P(LEAVES, 14.6, 15.25, low=150), 3500), 0.12, 0.25),
    "Tactile/SFX_Tactile_Splash_01": P("water - splash_12.ogg", 0.02, 0.55, 0.95, 0.2),
    "Tactile/SFX_Tactile_Splash_02": P("water - splash_03.ogg", 0.0, 0.5, 1.0, 0.2),
    "Tactile/SFX_Tactile_Pump_01": shaped(P(BELLOWS, 2.0, 2.55), 0.2, 0.25),
    "Tactile/SFX_Tactile_Pump_02": shaped(P(BELLOWS, 9.0, 9.55), 0.2, 0.25),
    "Tactile/SFX_Tactile_Strain_01": P(CREAK, 1.25, 1.85, 0.9, 0.12),
    "Tactile/SFX_Tactile_Strain_02": P(CREAK, 1.9, 2.5, 0.9, 0.12),
    # ... and CaveOddity
    "Environment/SFX_Oddity_DrumHit": P(SNARE % "v9_rr2", 0, 0.45, 1.0, 0.2),
    "Environment/SFX_Oddity_MicSqueal": shaped(P("Feedback_Tones_High_Long_Front_ORTF.wav", 1.05, 1.8, 0.6, 0.04, low=1200), 0.25, 0.04),
    "Environment/SFX_Oddity_Flush": P("TOILET Flush 01.wav", 0.05, 4.2, 1.0, 1.4),
    "Environment/SFX_Oddity_Boom": P("Bluezone_BC0277_explosion_mortar_002_01.wav", 0, 2.2, 0.85, 0.6),
}


def make(job, folder, used):
    if job["how"] == "seq":
        cuts = [(make(j, folder, used), int(at * RATE), 10 ** (g / 20)) for j, at, g in job["parts"]]
        y = np.zeros((max(at + len(c) for c, at, _ in cuts), 1))
        for c, at, g in cuts:
            y[at:at + len(c)] += c / 10 ** (loudness(c) / 20) * g * 0.1
        return y
    x, real = load(job["src"], folder, False)
    used.append(real)
    if "hum" in job:  # takes away what lies below so many Hz
        f = np.fft.rfft(x, axis=0)
        x = np.fft.irfft(f * np.clip(np.fft.rfftfreq(len(x), 1 / RATE) / job["hum"] - 0.5, 0, 1)[:, None], len(x), axis=0)
    y, _ = cut(job, x)
    if "calm" in job:  # no single grain sticks out
        y = ride(y, job["calm"])
    if "soft" in job:
        f = np.fft.rfft(np.pad(y, ((0, RATE), (0, 0))), axis=0)
        y = np.fft.irfft(f / (1 + (np.fft.rfftfreq(len(y) + RATE, 1 / RATE) / job["soft"]) ** 2)[:, None], len(y) + RATE, axis=0)[:len(y)]
    if "up" in job:
        t = np.arange(len(y)) / RATE
        w = np.clip(t / job["up"], 0, 1) * np.clip((t[-1] - t) / job["down"], 0, 1)
        y = y * np.sin(w * np.pi / 2)[:, None]
    return y


def main():
    folder, only = sys.argv[1], sys.argv[2:]
    old = json.load(open(LEVELS))  # [loudness dB, seconds] of what was there before
    sources = {}
    for name, job in JOBS.items():
        if only and os.path.basename(name) not in only:
            continue
        want, was = old[name.rsplit("_0", 1)[0] if name.startswith("Tactile/") else name]
        used = sources[name] = []
        y = make(job, folder, used)
        y = y * 10 ** ((want - loudness(y)) / 20)
        if np.abs(y).max() > 0.89:  # round the highest points
            y = np.where(np.abs(y) > 0.6, np.sign(y) * (0.6 + 0.29 * np.tanh((np.abs(y) - 0.6) / 0.29)), y)
        path = os.path.join(OUT, name + ".wav")
        os.makedirs(os.path.dirname(path), exist_ok=True)
        write_wav(path, y.astype(np.float32))
        print("%-38s %5.2f s (was %5.2f)  %6.1f dB (was %6.1f)  peak %5.1f" % (name, len(y) / RATE, was, loudness(y), want, 20 * np.log10(np.abs(y).max())))
    json.dump(sources, open(os.path.join(folder, "..", "used_g345.json"), "w", encoding="utf8"), indent=0, ensure_ascii=False)


if __name__ == "__main__":
    main()
