# G-07: builds the game's sound files from the Sonniss GDC Game Audio Bundle recordings (royalty free, no attribution
# needed; see SourceArt/Audio/CREDITS.md for which recording each file comes from).
#
#   "<Blender>/python/bin/python.exe" -I Tools/Audio/g07_build_sounds.py <folder with the downloaded .wav files>
#
# Every output: 48 kHz 16-bit, mono for sounds placed in the world (3D), stereo for the ambience beds around the
# listener (2D); under 5 ms of silence before the sound; peak normalised to -2 dBFS.
# Footsteps are cut one step at a time out of walking recordings; one-shots get 2-5 variations each, which the
# sound cues made by Tools/UE5/g07_import_sounds.py pick at random (with a random pitch and volume).
# Writes SourceArt/Audio/... and SourceArt/Audio/g07_manifest.json (what was made from what).
import glob
import json
import os
import sys

import numpy as np

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import g07_audiolib as A  # noqa: E402

ROOT = os.path.normpath(os.path.join(HERE, "..", ".."))
OUT = os.path.join(ROOT, "SourceArt", "Audio")
SRC_DIR = sys.argv[1] if len(sys.argv) > 1 else ""
FILES = {os.path.basename(p): p for p in glob.glob(os.path.join(SRC_DIR, "**", "*.wav"), recursive=True)}
MANIFEST = []


def src(part):
    hits = [p for n, p in FILES.items() if part in n]
    if not hits:
        raise SystemExit("source not found: %s" % part)
    return hits[0]


def load_mono(part, channels=None):
    x, r = A.read_wav(src(part))
    m = A.to_mono(x, channels)
    return A.resample(m[:, None], r)[:, 0]


def finish(m, peak=-2.0, tail_db=-55.0, fade_ms=30.0, head_db=-40.0):
    m = A.trim_head(m, rel_db=head_db)
    m = A.fade_in(m.copy())
    m = A.trim_tail(m, rel_db=tail_db, fade_ms=fade_ms)
    return A.normalize(m, peak)


def save(rel, m, sources, note=""):
    path = os.path.join(OUT, rel)
    os.makedirs(os.path.dirname(path), exist_ok=True)
    A.write_wav(path, m)
    ch = 1 if m.ndim == 1 else m.shape[1]
    MANIFEST.append({"file": rel.replace("\\", "/"), "seconds": round(len(m) / A.RATE, 3), "channels": ch,
                     "peak_db": round(float(A.peak_db(m)), 2), "head_ms": round(A.head_silence_ms(m), 2),
                     "sources": sources, "note": note})
    print("%-52s %5.2fs %dch peak %5.1f head %.1f ms" % (rel, len(m) / A.RATE, ch, A.peak_db(m), A.head_silence_ms(m)))


def segments(m, max_len, min_len=0.12, rel_db=-18.0, min_gap=0.22, skip_s=0.0):
    """The separate hits of a recording: from each onset to the next one (at most max_len seconds)"""
    on = [o for o in A.find_onsets(m, min_gap_s=min_gap, rel_db=rel_db) if o >= skip_s * A.RATE]
    out = []
    for i, o in enumerate(on):
        end = on[i + 1] if i + 1 < len(on) else len(m)
        end = min(end, o + int(max_len * A.RATE))
        if end - o >= int(min_len * A.RATE):
            out.append(m[o:end].copy())
    return out


def pick_spread(segs, count):
    """count segments of typical loudness, spread over the recording (no outliers, no neighbours)"""
    if len(segs) <= count:
        return segs
    peaks = np.array([np.abs(s).max() for s in segs])
    med = np.median(peaks)
    good = [i for i, p in enumerate(peaks) if 0.55 * med <= p <= 1.6 * med] or list(range(len(segs)))
    idx = [good[int(round(k * (len(good) - 1) / max(1, count - 1)))] for k in range(count)]
    return [segs[i] for i in idx]


def nth_hit(part, n=0, max_len=1.5, rel_db=-18.0, min_gap=0.22, channels=None):
    m = load_mono(part, channels)
    segs = segments(m, max_len, rel_db=rel_db, min_gap=min_gap)
    if not segs:
        raise SystemExit("no hit found in %s" % part)
    return segs[min(n, len(segs) - 1)]


def loudest_hit(part, max_len=1.0, rel_db=-18.0, min_gap=0.22):
    m = load_mono(part)
    segs = segments(m, max_len, rel_db=rel_db, min_gap=min_gap)
    if not segs:
        raise SystemExit("no hit found in %s" % part)
    return max(segs, key=lambda x: np.abs(x).max())


def whole(part, start_s=0.0, end_s=None, channels=None):
    m = load_mono(part, channels)
    a = int(start_s * A.RATE)
    b = len(m) if end_s is None else int(end_s * A.RATE)
    return m[a:b].copy()


# ---------------------------------------------------------------- footsteps (mono, 5 per surface)
STEP_SOURCES = {
    # surface: recordings the steps are cut from (single steps and walking loops)
    "Wood": ["1879 - Footsteps - Wooden Stairs", "wooden floor 1 loop", "FS Wood Civilian Crouch N03", "FS Wood Civilian Crouch N05"],
    "Metal": ["Bare_Feet_Metal 1_SLOW_MED_WALK"],  # G-07: chosen by ear (option F)
    "Stone": ["SNEAKER PLASTIC FLOOR MAT"],  # G-07: chosen by ear (option D)
    "Sand": ["S23_SFX_Footsteps_Gravel_Loafers_Loops_Walk_Normal"],  # G-07: chosen by ear (option C)
    "Grass": ["Bare_Feet_Grass_RUN"],  # G-07: chosen by ear (option D)
}
STEP_LEN = 0.36
STEPS_PER_SURFACE = 5


def step_quality(s):
    """None if the cut is not one clean step: a click (all peak, no body), a step whose weight is not at the start,
    or one with a second hit in it"""
    e = s.astype(np.float64) ** 2
    rms = np.sqrt(e.mean())
    peak = np.abs(s).max()
    if rms <= 0:
        return None
    crest = peak / rms
    front = e[:int(len(e) * 0.45)].sum() / e.sum()
    env, hop = A.envelope(s)
    body_ms = (env >= env.max() * 0.1).sum() * 1000.0 * hop / A.RATE  # a click is over in a few ms
    if body_ms < 12.0 or crest > 40.0 or front < 0.6:
        return None
    if int(np.argmax(env)) > 0.3 * len(env):  # the loudest part of a step is its start
        return None
    first = int(np.argmax(env >= env.max() * 0.5))
    later = env[first + int(0.09 * A.RATE / hop):]
    if len(later) and later.max() > env.max() * 0.6:  # a second step inside the cut
        return None
    return front - 0.005 * crest


def build_steps():
    for surface, parts in STEP_SOURCES.items():
        pools = []
        for entry in parts:
            part, cap = entry if isinstance(entry, tuple) else (entry, 8)
            m = A.highpass(load_mono(part), hz=70.0)
            loop = len(m) > 3 * A.RATE
            segs = segments(m, STEP_LEN, rel_db=-16.0, skip_s=0.3 if loop else 0.0)
            if not segs:
                continue
            top = max(np.abs(x).max() for x in segs)
            good = [(q, x) for x in segs if np.abs(x).max() >= 0.35 * top for q in [step_quality(x)] if q is not None]
            # loops give many steps: keep the cleanest, spread over the recording
            good.sort(key=lambda t: -t[0])
            good = [x for _, x in good[:cap]]
            pools.append((part, good))
        chosen = []
        while len(chosen) < STEPS_PER_SURFACE and any(p[1] for p in pools):
            for part, good in pools:
                if good and len(chosen) < STEPS_PER_SURFACE:
                    chosen.append((part, good.pop(0)))
        if len(chosen) < STEPS_PER_SURFACE:
            raise SystemExit("only %d clean steps for %s" % (len(chosen), surface))
        for n, (part, x) in enumerate(chosen, 1):
            save("Player/Footsteps/SFX_Step_%s_%02d.wav" % (surface, n), finish(x, tail_db=-45.0, fade_ms=40.0, head_db=-28.0),
                 [os.path.basename(src(part))])


# ---------------------------------------------------------------- one-shots (mono, 3D)
def build_oneshots():
    env = "Environment/"
    # Axe in a trunk: a swing and a hit, chosen by ear (option C). The recording holds two hits;
    # three slightly pitched copies make five variants (the cue adds its own +-6% on top)
    part = "mountain_dweller_tool_axe_whoosh_impact_003"
    hits = sorted(segments(load_mono(part), 0.85, rel_db=-18.0, min_gap=0.22), key=lambda x: -np.abs(x).max())[:2]
    variants = [hits[0], hits[1]] + [A.resample(hits[k][:, None], int(A.RATE * f))[:, 0]
                                     for k, f in ((0, 0.95), (1, 1.05), (0, 1.03))]
    for i, m in enumerate(variants):
        save(env + ("SFX_Wood_Chop.wav" if i == 0 else "SFX_Wood_Chop_%02d.wav" % (i + 1)), finish(m), [os.path.basename(src(part))])
    # A tree coming down
    falls = [(whole("WOODBrk_Tree Crack and Fall-13"), "WOODBrk_Tree Crack and Fall-13"),
             (whole("WOODBrk_Large Tree Heavy Fall-07", 0.0, 7.5), "WOODBrk_Large Tree Heavy Fall-07")]
    for i, (m, part) in enumerate(falls):
        save(env + ("SFX_Tree_Fall.wav" if i == 0 else "SFX_Tree_Fall_%02d.wav" % (i + 1)), finish(m, fade_ms=400.0), [os.path.basename(src(part))])
    # Pickaxe on rock
    picks = [(nth_hit("stone_impact_steel_bar_01_010", 0, 0.7), "stone_impact_steel_bar_01_010"),
             (nth_hit("stone_impact_hammer_015", 0, 0.6), "stone_impact_hammer_015"),
             (nth_hit("stone_impact_015", 0, 0.6), "stone_impact_015"),
             (nth_hit("stone_impact_041", 0, 0.7), "stone_impact_041")]
    for i, (m, part) in enumerate(picks):
        save(env + ("SFX_Mine_PickHit.wav" if i == 0 else "SFX_Mine_PickHit_%02d.wav" % (i + 1)), finish(m), [os.path.basename(src(part))])
    # A rock breaking off
    breaks = [(whole("Crumbling Rock Slide_RBDII 07", 0.0, 2.0), "Crumbling Rock Slide_RBDII 07"),
              (whole("Rock Hit and Bounce Dirt_RBDII 06"), "Rock Hit and Bounce Dirt_RBDII 06"),
              (whole("Hit Rock into Gravel_RBDII 06"), "Hit Rock into Gravel_RBDII 06"),
              (whole("soil and dirt debris heavy 13", 0.0, 1.6), "soil and dirt debris heavy 13")]
    for i, (m, part) in enumerate(breaks):
        save(env + ("SFX_Mine_RockBreak.wav" if i == 0 else "SFX_Mine_RockBreak_%02d.wav" % (i + 1)), finish(m, fade_ms=150.0), [os.path.basename(src(part))])
    # Hoe / shovel in the soil
    dig = load_mono("0026_Shovel_Scraping_Dirt")
    hoes = [(nth_hit("dig_shovel_shingle_roof_02", 0, 0.7), "dig_shovel_shingle_roof_02")]
    hoes += [(s, "0026_Shovel_Scraping_Dirt") for s in pick_spread(segments(dig, 0.6, rel_db=-14.0, min_gap=0.35), 3)]
    for i, (m, part) in enumerate(hoes):
        save(env + ("SFX_Farm_Hoe.wav" if i == 0 else "SFX_Farm_Hoe_%02d.wav" % (i + 1)), finish(m), [os.path.basename(src(part))])
    # Bobber / catch splash
    splashes = [(nth_hit("water_splash_small_008", 0, 1.4), "water_splash_small_008"),
                (loudest_hit("water_splash_drop_006", 1.0), "water_splash_drop_006"),
                (whole("BC0256_water_splash_008", 0.0, 2.2), "BC0256_water_splash_008")]
    for i, (m, part) in enumerate(splashes):
        save(env + ("SFX_Fish_Splash.wav" if i == 0 else "SFX_Fish_Splash_%02d.wav" % (i + 1)), finish(m, fade_ms=120.0), [os.path.basename(src(part))])
    # Whacking the mole / slapping a fish
    whacks = [(whole("IMPACT_LOW_THUD_10"), "IMPACT_LOW_THUD_10"), (whole("PUNCH_PERCUSSIVE_HEAVY_06"), "PUNCH_PERCUSSIVE_HEAVY_06"),
              (nth_hit("RL_bodyfall_Dirt_M4", 0, 0.5), "RL_bodyfall_Dirt_M4")]
    for i, (m, part) in enumerate(whacks):
        save(env + ("SFX_Mole_Whack.wav" if i == 0 else "SFX_Mole_Whack_%02d.wav" % (i + 1)), finish(m), [os.path.basename(src(part))])
    # Taser / fuse box sparks
    shock = load_mono("Damp Electric Shock 8")
    tasers = [(s, "Damp Electric Shock 8") for s in pick_spread(segments(shock, 1.3, rel_db=-12.0, min_gap=0.6), 3)]
    tasers.append((whole("ELECZap_Bug zapper zapping"), "ELECZap_Bug zapper zapping"))
    for i, (m, part) in enumerate(tasers):
        save(env + ("SFX_Guard_Taser.wav" if i == 0 else "SFX_Guard_Taser_%02d.wav" % (i + 1)), finish(m, fade_ms=80.0), [os.path.basename(src(part))])

    # Solitary cell: the door swings shut and the bolt goes in; the lock is picked and the door swings open
    close_a = whole("Exterior Metal Door Gate Close, Rattle 2")
    close_b = whole("Dungeon Door Open, Close, Locked")
    close_b_segs = segments(close_b, 2.6, rel_db=-14.0, min_gap=0.8)
    close_c = whole("DOORMetl_StairWellDoor01")
    bolt_a = whole("Exterior Metal Door Gate Bolt Latch 7")
    bolt_b = whole("MECHLtch_Click Deep Mechanism Latch")

    def mix(first, second, at_s, second_gain=0.8):
        a, b = A.normalize(A.trim_head(first, rel_db=-24.0), -3.0), A.normalize(A.trim_head(second, rel_db=-24.0), -3.0) * second_gain
        k = int(at_s * A.RATE)
        out = np.zeros(max(len(a), k + len(b)), dtype=np.float32)
        out[:len(a)] += a
        out[k:k + len(b)] += b
        return out

    lockups = [(mix(close_a, bolt_a, 0.32), ["Exterior Metal Door Gate Close, Rattle 2", "Exterior Metal Door Gate Bolt Latch 7"]),
               (mix(close_b_segs[-1] if close_b_segs else close_b, bolt_b, 0.45), ["Dungeon Door Open, Close, Locked", "MECHLtch_Click Deep Mechanism Latch"]),
               (mix(close_c[int(2.6 * A.RATE):], bolt_a, 0.38), ["DOORMetl_StairWellDoor01", "Exterior Metal Door Gate Bolt Latch 7"])]
    for i, (m, parts) in enumerate(lockups):
        save(env + "SFX_Cell_LockUp_%02d.wav" % (i + 1), finish(m, fade_ms=200.0, head_db=-24.0), [os.path.basename(src(p)) for p in parts])
    picks = [(s, "Tinkering Antique Lock") for s in pick_spread(segments(whole("Tinkering Antique Lock"), 0.5, rel_db=-14.0, min_gap=0.3), 2)]
    picks += [(s, "Old Lock Fiddling") for s in pick_spread(segments(whole("Old Lock Fiddling"), 0.5, rel_db=-14.0, min_gap=0.3), 2)]
    for i, (s, part) in enumerate(picks):
        save(env + "SFX_Cell_LockPick_%02d.wav" % (i + 1), finish(s), [os.path.basename(src(part))])
    opens = [(mix(bolt_b, close_c[:int(2.6 * A.RATE)], 0.15, 0.9), ["MECHLtch_Click Deep Mechanism Latch", "DOORMetl_StairWellDoor01"]),
             (mix(bolt_a, close_b_segs[0] if close_b_segs else close_b, 0.2, 0.9), ["Exterior Metal Door Gate Bolt Latch 7", "Dungeon Door Open, Close, Locked"])]
    for i, (m, parts) in enumerate(opens):
        save(env + "SFX_Cell_DoorOpen_%02d.wav" % (i + 1), finish(m, fade_ms=250.0), [os.path.basename(src(p)) for p in parts])


# ---------------------------------------------------------------- player (mono)
def build_player():
    # Hard landing (2D, the landing player's own ears): both feet slamming down on concrete
    land = nth_hit("RL_bodyfall_Concrete_Generic_Feet", 0, 0.8)
    save("Player/SFX_Player_LandHard.wav", finish(land), [os.path.basename(src("RL_bodyfall_Concrete_Generic_Feet"))])
    # Out of stamina (2D, once): a deep mouth breath and a strong exhale, chosen by ear (option E); plays very quietly
    part = "Strong Exhale with Acceleration_A"
    m = A.highpass(load_mono(part), hz=80.0)
    breath = m[int(3.9 * A.RATE):int(7.8 * A.RATE)]
    save("Player/SFX_Player_ExhaustedBreath.wav", finish(breath, tail_db=-50.0, fade_ms=300.0, head_db=-30.0), [os.path.basename(src(part))])


# ---------------------------------------------------------------- ambience beds (stereo loops, crossfaded)
def stereo_bed(part, seconds, start_s, rel, peak=-2.0, xfade=3.0, already_loop=False):
    x, r = A.read_wav(src(part))
    x = A.to_stereo(x)
    if already_loop:
        x = A.resample(x, r)
    else:
        a = max(0, int((start_s - 1.0) * r))
        b = min(len(x), int((start_s + seconds + xfade + 1.0) * r))
        x = A.resample(x[a:b], r)
        x = A.seamless_loop(x, seconds=seconds, start_s=start_s - a / r, xfade_s=xfade)
    save(rel, A.normalize(x, peak), [os.path.basename(src(part))], "seamless loop" if not already_loop else "loop as recorded")


def build_beds():
    env = "Environment/"
    stereo_bed("WATRWave_Medium Waves at Pebble Beach", 60.0, 20.0, env + "AMB_Ocean_Waves.wav")
    stereo_bed("WATRLap_Summer Tennessee Lake Dock", 40.0, 10.0, env + "AMB_Harbor_Lapping.wav")
    stereo_bed("AMBTrop_Loop Ambience Jungle Night", 0, 0, env + "AMB_Night_Crickets.wav", already_loop=True)
    stereo_bed("Wind,Ext,Breeze,Grass,Tall,Rustle,Buffeting", 60.0, 15.0, env + "AMB_Forest_Wind.wav")
    # The burn barrel crackle is an emitter in the world: mono
    x, r = A.read_wav(src("24 Campfire, Dropping Fresh Pine"))
    m = A.resample(A.to_mono(x)[:, None], r)
    m = A.seamless_loop(m[int(30 * A.RATE):int(75 * A.RATE)], seconds=40.0, start_s=1.0, xfade_s=3.0)[:, 0]
    save(env + "AMB_Campfire_Crackle.wav", A.normalize(m, -2.0), [os.path.basename(src("24 Campfire, Dropping Fresh Pine"))], "seamless loop")


if __name__ == "__main__":
    if not FILES:
        raise SystemExit("usage: g07_build_sounds.py <folder with the downloaded .wav files>")
    build_steps()
    build_oneshots()
    build_player()
    build_beds()
    with open(os.path.join(OUT, "g07_manifest.json"), "w", encoding="utf-8") as f:
        json.dump(MANIFEST, f, indent=1, ensure_ascii=False)
    print("G07BUILD %d files" % len(MANIFEST))
