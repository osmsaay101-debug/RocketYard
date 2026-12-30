# G-318: cuts the recordings the user chose by ear on the listening page into the files of the game.
#   python Tools/Audio/build_chosen_sounds_g318.py <folder with the recordings> [name ...]
# Needs numpy and soundfile. The folder holds the recordings under their own names (CREDITS.md); a CC0 file is "<pack> - <file>".
# Every new file keeps the name, the number of channels and the loudness of the file it replaces, so the volumes in the code still fit.
# The loudness of the old files is kept in LEVELS below, so running it again gives the same result.
import json
import os
import sys

import numpy as np
import soundfile as sf

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
from g07_audiolib import RATE, resample, write_wav

OUT = os.path.join(HERE, "..", "..", "SourceArt", "Audio")
LEVELS = os.path.join(HERE, "g318_levels.json")
C = "casino - Audio__"


def T(src, take=0, most=None, pitch=1.0, of=3, least=0.0):  # one of the <of> clearest separate hits; least: let what follows it sound on
    return dict(src=src, how="take", take=take, most=most, pitch=pitch, of=of, least=least)


def P(src, start, end, pitch=1.0, out=0.05, low=0, gain=0):  # a part by its times; low: takes away the hum below so many Hz; gain: dB on top of the old level
    return dict(src=src, how="part", start=start, end=end, pitch=pitch, out=out, low=low, gain=gain)


def G(src, start, end, seconds, grain=0.24):  # a longer loop out of a short even noise: small pieces laid over each other
    return dict(src=src, how="grains", start=start, end=end, seconds=seconds, grain=grain)


def L(src, start, seconds, fade=0.4, even=0.0, gain=0):  # a loop; even: seconds over which its loudness is levelled
    return dict(src=src, how="loop", start=start, seconds=seconds, fade=fade, even=even, gain=gain)


STONE = "015_Foley_Footsteps_Asphalt_Boot_Walk_Fast_Run_Jog_Close.wav"
PLATE = "TG_Weight Metal Plate 10kg_Dropped_01.wav"
CHAIN = "CHAINMvmt_InsJ_Chains_Metal_Movement_Distant_Moderate_02-01.wav"
RATCHET = "Ratchet Clicking, Spin Once To Slow, Spin Twice To Slow, Spin Intermit"
TASER = "Accent,Sound Design,Electric,Arc,Buzz,Resonant,Fizzle,Surges,L"
GATE = "DOORGate_Metal Gate Spring Latch Mechanism, Screech_Jake Field"
SAW = "chainsaw gas small engine gas pressing and sawing high rpm mon"
SAW2 = "chainsaw gas big engine turn on and off mono.wav"
LIGHTER = "Lighter.wav"
COUGH = "HMNCough_Police Officer Cough Vocal Male 11.wav"
GULP = "WakeyWakey,tea,gaiwan,ceramic,glazed,thick,3piece,cup,full,dri"
CHIPS = ("games - Poker chips dropped on to chips 5.wav", "games - Poker chips dropped on to stack 8.wav")
BOLT, LATCH = "hotel_door_metal_deadbolt_unlock_02.wav", "Closing Latches 4.wav"
RUBBLE = ("Bluezone_BC0275_building_collapse_debris_falling_rock_rubble_0", "Bluezone_BC0271_debris_falling_rock_dust_002.wav")
BALL = "Basketball street game - Multiple middle paced dribbles on cem"
PUNCH = "FGHTImpt_4 x Punch, Body 02_344 Audio_Cinematic Fight Vol 1.wa"
SAND = "kum adımı.mp3"
SWISH = "SWSH_Woodstick Swish 03_JSE_TW1.wav"

JOBS = {
    **{"Player/Footsteps/SFX_Step_Stone_%02d" % (i + 1): T(STONE, i, 0.42, of=5) for i in range(5)},
    "Player/SFX_Player_LandHard": T("Hand-to-Hand Combat - Body Hits - Body Slam Floor 08.wav"),
    "Player/SW_Sickle_Swing_1": T(SWISH, 0, 0.6), "Player/SW_Sickle_Swing_2": T(SWISH, 1, 0.6),
    "Player/SFX_ChainSaw_Start": P(SAW2, 0.05, 1.15, out=0.35), "Player/SFX_ChainSaw_Stop": P(SAW2, 2.05, 3.7, out=0.3),
    "Player/SFX_ChainSaw_Free_Loop": L(SAW, 6.2, 1.5, 0.15, 0.4), "Player/SFX_ChainSaw_Cut_Loop": L(SAW, 14.0, 2.8, 0.25, 0.6),
    "Environment/SFX_Mine_RockBreak": T(RUBBLE[0], 0, 1.8, of=2, least=1.8), "Environment/SFX_Mine_RockBreak_02": T(RUBBLE[1], 0, 1.4, of=2, least=1.4),
    "Environment/SFX_Mine_RockBreak_03": T(RUBBLE[1], 1, 1.5, 0.92, 2, 1.4), "Environment/SFX_Mine_RockBreak_04": T(RUBBLE[0], 1, 1.8, 1.0, 2, 1.8),
    "Environment/SFX_Mine_WinchMove": L("MACHInd_Crane Onboard Ride Squeaks Motors_CW.wav", 10.0, 6.0, 0.6),
    "Environment/SFX_Mine_GasLeak_Loop": L("steam_007.wav", 1.2, 3.0, 0.4, 0.5),
    "Environment/SFX_Mine_CrystalGlint": P("MAGMisc_Magic Christmas Bells 2_344 Audio_Christmas.wav", 0.28, 2.8, out=1.0),
    "Environment/AMB_Ocean_Waves": L("WATRLap_Lake Small Sandy Beach Loop_Cascadia Shore Waves.wav", 0.5, 50.0, 3.0),
    "Environment/AMB_Volcano_MineEcho": L("ATMO EERIE Cave, Water Drips, Emptyness, Howling Interior Wind", 1.0, 60.0, 4.0),
    "Environment/AMB_Campfire_Crackle": L("sm-fire-firewood-small-03-DPAmono.wav", 1.2, 12.5, 1.0),
    "Environment/SFX_Guard_Taser": T(TASER, 0, 1.1), "Environment/SFX_Guard_Taser_02": T(TASER, 1, 1.1),
    "Environment/SFX_Guard_Taser_03": T(TASER, 2, 1.1), "Environment/SFX_Guard_Taser_04": T(TASER, 0, 1.1, 1.07),
    "Environment/SFX_Cell_DoorOpen_01": P(GATE, 0.0, 2.75, out=0.4), "Environment/SFX_Cell_DoorOpen_02": P(GATE, 3.3, 6.0, out=0.3),
    "Environment/SFX_Cell_LockPick_01": T(BOLT, 0, 0.5), "Environment/SFX_Cell_LockPick_02": T(LATCH, 0, 0.5),
    "Environment/SFX_Cell_LockPick_03": T(BOLT, 0, 0.5, 1.12), "Environment/SFX_Cell_LockPick_04": T(LATCH, 0, 0.5, 1.12),
    "Environment/SFX_Detector_Caught": P("Alarm_Fast_DDM23_Wav.wav", 0.0, 1.45, out=0.08),
    "Environment/SFX_Detector_Cloth": T("FOLYClth_ClothMovement24_InMotionAudio_FoleyT-Shirt.wav", 0, 0.6),
    "Environment/SFX_Tuktuk_Horn": T("VEHHorn_Renault R4 GTL Horn Signal 01 Interior_JSE_RR4_Mono.wa", 0, 0.8, least=0.7),
    "Environment/SFX_DropHeli_Loop": L("Helicopter - Military - FLY - By - Overhead - ORTF - MKH8040.w", 12.0, 5.0, 0.8, 0.8),
    "Environment/SFX_Rocket_LaunchRoar": dict(src="Jet,Fighter,FA-18C,Hornet,Medium Distant,Climb,Right to High,C", how="launch", start=1.6),
    **{"Environment/SFX_Ball_Bounce_%02d" % (i + 1): T(BALL, i, 0.45) for i in range(3)},
    "Dorm/SFX_Dorm_BedCreak_01": T("krpg - creak1.ogg"), "Dorm/SFX_Dorm_BedCreak_02": T("krpg - creak2.ogg"),
    "Dorm/SFX_Dorm_Fart_01": T("RS, Human, Fart_07.wav", of=1), "Dorm/SFX_Dorm_Fart_02": T("RS, Human, Fart_17.wav", 0, of=2),
    "Dorm/SFX_Dorm_Fart_03": T("RS, Human, Fart_17.wav", 1, pitch=0.9, of=2),
    "Dorm/SFX_Dorm_LampClick": T("MECHClik_USALightSwitch_On05_InMotionAudio_USAHotel.wav"),
    "Dorm/SFX_Dorm_PaperRoll": dict(src="PAPER PEN CROSS OUT 2.wav", how="spin", seconds=3.0),
    "Dorm/SFX_Dorm_PaperTear": T("CLOTHRip_CottonRips13_InMotionAudio_TornTShirt.wav"),
    "Dorm/SFX_Dorm_TapRun_Loop": L("WATRPlmb_Sink, Bathroom, Water, Run, Rinse Toothbrush_UberDuo_", 0.4, 2.0, 0.25, 0.4),
    "Dorm/SFX_Dorm_TapSqueak": T("Whoosh_Source_MetalSqueak_01.wav"),
    "Canteen/SFX_Shutter_Run": L("loops - rolling.ogg", 0.0, 0.9, 0.12),
    "Canteen/SFX_Shutter_Stop": T("metalwood - metal_slam_01.ogg"), "Canteen/SFX_Shutter_Lock": T("metalwood - metal_close_01.ogg"),
    "Canteen/SFX_Lighter_Open": P(LIGHTER, 0.04, 0.38), "Canteen/SFX_Lighter_Close": P(LIGHTER, 1.52, 1.92),
    "Canteen/SFX_Smoke_Cough_01": P(COUGH, 0.0, 1.2), "Canteen/SFX_Smoke_Cough_02": P(COUGH, 0.0, 1.2, 0.93), "Canteen/SFX_Smoke_Cough_03": P(COUGH, 0.0, 1.2, 1.07),
    "Canteen/SFX_Smoke_Pack": T(C + "cards-pack-open-1.ogg"), "Canteen/SFX_Smoke_Flick": T(C + "cards-pack-open-2.ogg", 0, 0.28),
    "Canteen/SFX_Smoke_Out": T(C + "cards-pack-open-2.ogg", pitch=0.9),
    "Cards/SFX_Card_Deal_01": T("games - Deck of cards dealt on to felt table surface 43.wav"),
    "Cards/SFX_Card_Deal_02": T("games - Deck of cards dealt on to felt table surface 43.wav", pitch=1.08),
    **{"Cards/SFX_Card_Play_%02d" % i: T(C + "card-place-%d.ogg" % i) for i in (1, 2, 3)},
    "Cards/SFX_Card_Bury_01": T(C + "card-place-1.ogg", pitch=0.88), "Cards/SFX_Card_Bury_02": T(C + "card-place-2.ogg", pitch=0.88),
    "Cards/SFX_Card_Bury_Done": T(C + "card-place-3.ogg", pitch=0.8),
    "Cards/SFX_Card_Shuffle": P("Riffeling_Playing_Cards_on_Cardboard_4.wav", 0.0, 1.6), "Cards/SFX_Card_Take": T(C + "card-fan-1.ogg"),
    "Okey/SFX_Okey_Win": P("kjing - jingles_PIZZA10.ogg", 0.0, 9.0),
    "Casino/SFX_Casino_Chip_01": T(CHIPS[0]), "Casino/SFX_Casino_Chip_02": T(CHIPS[1]), "Casino/SFX_Casino_Chip_03": T(CHIPS[0], pitch=1.08),
    "Casino/SFX_Casino_ChipsSweep": P(C + "chips-handle-5.ogg", 0.0, 0.9),
    "Casino/SFX_Casino_BallRoll": P("Metallic ball rolling on concrete 02.wav", 0.9, 5.52, out=0.5),
    "Casino/SFX_Casino_BallDrop": T("Metallic ball rolling on concrete 02.wav", 0, 0.16),
    "Casino/SFX_Casino_WheelTick": T(RATCHET, 0, 0.09, of=4), "Casino/SFX_Casino_SlotTick": T(RATCHET, 1, 0.05, of=4), "Casino/SFX_Casino_SlotStop": T(RATCHET, 2, 0.17, 0.85, 4),
    "Casino/SFX_Casino_SlotLever": P("Bluezone_BC0302_industrial_lever_switch_014.wav", 0.0, 1.4),
    "Club/SFX_Club_Burp_01": T("Burp_Short_Fienup_009.wav"), "Club/SFX_Club_Burp_02": T("Burp_Long_Fienup_022.wav", least=0.9),
    "Club/SFX_Club_Gulp_01": T(GULP), "Club/SFX_Club_Gulp_02": T(GULP, pitch=0.92),
    "Club/SFX_Club_SodaOpen": T("draft_guinness_can_open_001.wav"), "Club/SFX_Club_GlassDown": T("Lyd_SFX_535_Cup_10.wav"),
    **{"Club/SFX_Club_MoneyFlick_%02d" % i: T("krpg - bookFlip%d.ogg" % i, 0, 0.6) for i in (1, 2, 3)},
    "Club/SFX_Club_DrumRoll": P("EFX SD Cymbal MEINL 10 Splash Dark Crash Unfinished Mallet 01", 0.0, 3.2, out=0.8),
    "Club/SFX_Club_RecordScratch": T("Record Player,Needle,Vinyl,Scratch,Abrupt,Hasty.wav"),
    **{"Gym/SFX_Gym_Punch_%02d" % (i + 1): T(PUNCH, i, 0.5) for i in range(3)},
    "Gym/SFX_Gym_Chain_01": T(CHAIN, 0, 0.75, least=0.6), "Gym/SFX_Gym_Chain_02": T(CHAIN, 1, 0.75, least=0.6),
    "Gym/SFX_Gym_Creak_01": T(CHAIN, 2, 0.7), "Gym/SFX_Gym_Creak_02": T(CHAIN, 1, 0.7, 0.85),
    "Gym/SFX_Gym_Clank_01": P(PLATE, 3.1, 3.6, out=0.2), "Gym/SFX_Gym_Clank_02": P(PLATE, 3.1, 3.6, 1.08, 0.2), "Gym/SFX_Gym_Clank_03": P(PLATE, 0.0, 0.45, 1.05, 0.2),
    "Gym/SFX_Gym_Rack": P(PLATE, 0.0, 0.5, out=0.2), "Gym/SFX_Gym_Thud_01": P(PLATE, 0.0, 0.7, 0.8, 0.3), "Gym/SFX_Gym_Thud_02": P(PLATE, 3.1, 3.8, 0.78, 0.3),
    # second round: files the user looked for and sent (the fish came as m4a and was turned into wav first)
    # G-322: whole steps out of the even walk, the nearest to the recording's average step (the first cut had its five loudest scrapes, cut short)
    **{"Player/Footsteps/SFX_Step_Sand_%02d" % (n + 1): P(SAND, a - 0.13, a + 0.42, out=0.18, gain=-2) for n, a in enumerate((77.25, 98.28, 92.32, 82.98, 90.01))},
    "Environment/SFX_Mine_ElevatorBell": P("asansör zili.mp3", 2.29, 4.2, out=0.8, low=300),
    "Environment/SFX_Mine_TimberHammer": P("çekiç vuruşu.mp3", 0.2, 0.68, out=0.1),
    "Environment/SFX_Fish_Bite": P("balık vurması.wav", 2.15, 2.92, out=0.12),
    "Environment/SFX_Mole_Pop": P("köstebek çıkması.mp3", 0.0, 1.0, out=0.15, gain=6),
    "Environment/SFX_Guard_EveningSiren": P("akşam sireni.mp3", 0.0, 6.0, out=0.05, gain=-3),
    "Canteen/SFX_Lighter_Strike_01": P("sigara.mp3", 3.3, 3.6), "Canteen/SFX_Lighter_Strike_02": P("sigara.mp3", 1.6, 1.85),
    "Canteen/SFX_Smoke_Draw": G("sigara.mp3", 4.9, 5.7, 2.4),
    "Canteen/SFX_Smoke_Blow_01": P("sigara.mp3", 6.85, 8.75, out=0.8), "Canteen/SFX_Smoke_Blow_02": P("sigara.mp3", 6.85, 8.75, 0.93, 0.8),
    "Casino/SFX_Casino_Win": P("küçük kazanma.mp3", 0.03, 2.3, out=1.1, gain=2), "Casino/SFX_Casino_Jackpot": P("büyük ikramiye.mp3", 0.03, 4.2, out=1.8, gain=5),
    "Club/SFX_Club_Pour": P("doldurma.mp3", 0.0, 2.1, out=0.2), "Club/SFX_Club_CoinJingle": P("bozuk para.mp3", 0.08, 1.05, out=0.2, gain=2),
    # the recording holds only the motor: the soil in the hose (SFX_SoilVacuum_Soil_Loop) stays the old one
    "Player/SFX_SoilVacuum_Start": P("toprak süpürgesi.mp3", 0.08, 0.8, out=0.1, gain=-5), "Player/SFX_SoilVacuum_Motor_Loop": L("toprak süpürgesi.mp3", 3.0, 4.0, 0.4, 0.5, -5),
    "Player/SFX_SoilVacuum_Stop": P("toprak süpürgesi.mp3", 10.2, 13.0, out=1.4, gain=-5),
    "Escape/SFX_Rocket_Crash": P("roket çakılması.mp3", 0.04, 2.0, out=0.5, gain=-2),
    "Escape/SFX_Rocket_Explosion": P("BigExplosion02.wav", 0.0, 7.0, out=2.0),
    "Escape/SFX_Rocket_Alarm": P("Bluezone_BC0243_cockpit_alarm_006.wav", 0.0, 0.4, out=0.04),
}


def load(src, folder, stereo):
    hits = [f for f in os.listdir(folder) if f == src or f.startswith(src)]
    assert len(hits) == 1, (src, hits)
    x, rate = sf.read(os.path.join(folder, hits[0]), dtype="float32", always_2d=True)
    if stereo:
        x = x[:, :2] if x.shape[1] > 1 else np.repeat(x, 2, axis=1)
    else:
        e = (x ** 2).sum(0)
        x = x[:, [int(e.argmax())]] if e.min() < e.max() * 0.05 else x.mean(1, keepdims=True)
    x = resample(x - x.mean(0), rate)
    return x, hits[0]


def level(x, step=0.01):  # loudness of each short piece
    h = int(RATE * step)
    m = x.mean(1)
    return np.sqrt((m[:max(1, len(m) // h) * h].reshape(-1, h) ** 2).mean(1) + 1e-12) if len(m) >= h else np.array([1e-6])


def loudness(x):  # of the parts that sound
    e = level(x, 0.02)
    a = e[e > e.max() * 0.1]
    return float(20 * np.log10(np.sqrt((a ** 2).mean())))


def fade(x, a, b):
    x = x.copy()
    a, b = min(int(a * RATE), len(x) // 4), min(int(b * RATE), len(x) // 2)
    x[:a] *= np.linspace(0, 1, a)[:, None]
    if b:
        x[-b:] *= np.linspace(1, 0, b)[:, None]
    return x


def takes(x, of=3, least=0.0):  # the separate hits, as they were cut for the listening page
    e = level(x)
    k = np.where(e > max(e.max() * 0.02, 1e-5))[0]
    h = int(RATE * 0.01)
    x = x[max(0, k[0] * h - h // 2):(k[-1] + 3) * h]
    if len(x) < 0.9 * RATE:
        return [x]
    e = level(x)
    on, last = [], -99
    for i in range(2, len(e)):
        if e[i] > e.max() * 0.22 and e[i] > 2.2 * e[max(0, i - 6):i - 1].min() and i - last > 22:
            on.append(i)
            last = i
    out = []
    for j, i in enumerate(on or [0]):
        a = max(0, i - 2)
        b = min(on[j + 1] - 3 if j + 1 < len(on) else len(e), a + 220)
        seg = e[a:b]
        b = a + max(12, np.where(seg > seg.max() * 0.03)[0][-1] + 4)
        out.append((a * h, b * h))
    out = [o for o in out if o[1] - o[0] > 0.05 * RATE] or [(0, len(x))]
    best = sorted(sorted(out, key=lambda o: -np.abs(x[o[0]:o[1]]).max())[:of])
    return [x[a:max(b, a + int(least * RATE))] for a, b in best]


def ride(x, seconds, power=1.0):  # levels the slow ups and downs
    h = int(RATE * 0.05)
    e = level(x, 0.05)
    n = max(3, int(seconds / 0.05) | 1)
    s = np.sqrt(np.convolve(np.pad(e ** 2, n // 2, mode="edge"), np.ones(n) / n, "valid"))
    g = (np.median(s) / np.maximum(s, 1e-6)) ** power
    return x * np.interp(np.arange(len(x)), np.arange(len(g)) * h + h / 2, np.clip(g, 0.1, 10))[:, None]


def loop(x, seconds, cross):  # the end runs into the beginning
    n, c = int(seconds * RATE), int(cross * RATE)
    assert len(x) >= n + c, ("too short", len(x) / RATE, seconds + cross)
    y = x[:n].copy()
    r = np.linspace(0, np.pi / 2, c)[:, None]
    y[:c] = x[:c] * np.sin(r) + x[n:n + c] * np.cos(r)
    return y


def pitched(x, p):
    if p == 1.0:
        return x
    t = np.arange(int(len(x) / p)) * p
    return np.stack([np.interp(t, np.arange(len(x)), x[:, c]) for c in range(x.shape[1])], 1)


def cut(job, x):
    how, at = job["how"], lambda s: int(s * RATE)
    if how == "take":
        all_takes = takes(x, job["of"], job["least"])
        y = pitched(all_takes[job["take"] % len(all_takes)], job["pitch"])
        if job["most"]:
            y = y[:at(job["most"])]
        return fade(y, 0.001, max(0.03, job["least"] * 0.4)), len(all_takes)
    if how == "part":
        y = x[at(job["start"]):at(job["end"])]
        if job["low"]:
            f = np.fft.rfft(np.pad(y, ((0, RATE), (0, 0))), axis=0)
            hz = np.fft.rfftfreq(len(y) + RATE, 1 / RATE)
            y = np.fft.irfft(f * np.clip(hz / job["low"] - 0.5, 0, 1)[:, None], len(y) + RATE, axis=0)[:len(y)]
        k = np.where(np.abs(y).max(1) > np.abs(y).max() * 0.01)[0]
        return fade(pitched(y[max(0, k[0] - 96):k[-1] + 1], job["pitch"]), 0.001, job["out"]), 1
    if how == "loop":
        need = at(job["seconds"] + job["fade"])
        y = x[at(job["start"]):at(job["start"]) + need]
        if job["even"]:
            y = ride(y, job["even"])
        return loop(y, job["seconds"], job["fade"]), 1
    if how == "grains":
        z, n, g = ride(x[at(job["start"]):at(job["end"])], 0.2), at(job["seconds"]), at(job["grain"]) // 2 * 2
        rng, y, w = np.random.default_rng(3), np.zeros((n, x.shape[1])), np.sin(np.pi * (np.arange(g) + 0.5) / g)[:, None]
        steps = round(n / (g / 2))
        for k in range(steps):  # runs round the end into the beginning
            a = rng.integers(0, len(z) - g)
            np.add.at(y, (int(k * n / steps) + np.arange(g)) % n, z[a:a + g] * w)
        return y, 1
    if how == "launch":  # up until 2.2 s, steady until 8 s, gone at 12 s (RocketLaunchFXController plays the steady part again and again)
        y = ride(x[at(job["start"]):at(job["start"] + 12.0)], 0.8)
        t = np.arange(len(y)) / RATE
        return y * np.interp(t, [0, 0.4, 2.2, 8, 12], [0, 0.25, 1, 1, 0])[:, None] ** 1.3, 1
    # spin: one stroke of the roll again and again, slower and quieter
    one, y, t, k = takes(x)[0], np.zeros((at(job["seconds"]), x.shape[1])), 0.0, 0
    while t < job["seconds"] - 0.3:
        s = pitched(one, 1.0 + 0.06 * np.sin(k * 2.4)) * (1.0 - 0.6 * t / job["seconds"])
        a = at(t)
        y[a:a + len(s)] += s[:len(y) - a]
        t += 0.15 + 0.05 * t
        k += 1
    return fade(y, 0.001, 0.2), 1


def main():
    folder, only = sys.argv[1], sys.argv[2:]
    old = json.load(open(LEVELS)) if os.path.exists(LEVELS) else {}
    used = {}
    for name, job in JOBS.items():
        if only and os.path.basename(name) not in only:
            continue
        path = os.path.join(OUT, name + ".wav")
        if name not in old:
            w, r = sf.read(path, always_2d=True)
            old[name] = [w.shape[1], round(loudness(resample(w.astype(np.float32), r)), 1), round(len(w) / r, 2)]
        ch, want, was = old[name]
        want += job.get("gain", 0)
        x, real = load(job["src"], folder, ch == 2)
        y, n = cut(job, x)
        y = y * 10 ** ((want - loudness(y)) / 20)
        p = np.abs(y).max()
        if p > 0.89:  # round the highest points
            y = np.where(np.abs(y) > 0.6, np.sign(y) * (0.6 + 0.29 * np.tanh((np.abs(y) - 0.6) / 0.29)), y)
        write_wav(path, y.astype(np.float32))
        used[name] = real
        print("%-42s %5.2f s (was %5.2f)  %6.1f dB (was %6.1f)  peak %5.1f  takes %d" % (name, len(y) / RATE, was, loudness(y), want, 20 * np.log10(np.abs(y).max()), n))
    json.dump(old, open(LEVELS, "w"), indent=0, sort_keys=True)
    json.dump(used, open(os.path.join(folder, "..", "used_g318.json"), "w"), indent=0)


if __name__ == "__main__":
    main()
