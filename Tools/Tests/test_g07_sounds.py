# Rocket Yard - G-07: natural sounds. 2 player PIE (listen server + 1 client), run with PIE_SOUND=1.
# - Files: every sound in SourceArt/Audio/g07_manifest.json is 48 kHz 16-bit, peaks at -2 dBFS (+-0.3) and starts within
#   5 ms; 3D ones are mono.
# - Cues: every SC_* picks from 2+ variants (Random -> Modulator) and fades with distance (loud close by, quieter at 15 m,
#   silent past its falloff); tool hits and footsteps are capped at 4 at once (8 players).
# - Footsteps: every surface has 5 variants and the footstep attenuation fades with distance.
# - The client's prisoner jumps: the push-off and the landing play once each, on the client and on the host's copy.
# - The host is locked in the solitary cell and picks the lock: the slam, each pin click and the door opening play on
#   both machines.
import array, os, sys, json, wave, unreal
ROOT = unreal.Paths.convert_relative_path_to_full(unreal.Paths.project_dir())
sys.path.insert(0, os.path.join(ROOT, "Tools", "Tests"))
import ry_pie as T

G = unreal.GameplayStatics
V = unreal.Vector
AT = unreal.RYAudioToolsLibrary
lib = unreal.EditorAssetLibrary
S = {}

ENV = "/Game/Audio/Environment/"
STEPS = "/Game/Audio/Player/Footsteps/"
TOOL_CUES = ["SC_Wood_Chop", "SC_Mine_PickHit", "SC_Farm_Hoe", "SC_Fish_Splash", "SC_Mole_Whack", "SC_Mine_RockBreak", "SC_Cell_LockPick"]
OTHER_CUES = ["SC_Tree_Fall", "SC_Guard_Taser", "SC_Cell_LockUp", "SC_Cell_DoorOpen"]

DOOR_SHUT = V(12000, -16540, 556)
INSIDE = V(11850, -16590, 536)
OUTSIDE = V(12135, -16540, 540)


def spc(k):
    return G.get_player_controller(T.world(0), k)


def spawn(k):
    return spc(k).get_controlled_pawn()


def later(target, command, delay=0.0):
    unreal.RYTestLibrary.call_later(target, command, delay)


def cell(k):
    found = T.actors(k, unreal.SolitaryCell)
    return found[0] if found else None


def subject(k):
    """The client's prisoner as world k sees it"""
    return spawn(1) if k == 0 else T.pawn(1)


def steps_comp(k):
    return subject(k).get_component_by_class(unreal.COMP_Footsteps)


# ------------------------------------------------------------------ files and assets

def read_wav(path):
    w = wave.open(path, "rb")
    rate, width, ch, n = w.getframerate(), w.getsampwidth(), w.getnchannels(), w.getnframes()
    data = array.array("h")
    data.frombytes(w.readframes(n))
    w.close()
    return rate, width, ch, data


def s_files():
    man = json.load(open(os.path.join(ROOT, "SourceArt", "Audio", "g07_manifest.json"), encoding="utf-8"))
    bad = []
    for e in man:
        rel = e["file"]
        rate, width, ch, data = read_wav(os.path.join(ROOT, "SourceArt", "Audio", rel))
        peak = max(max(data), -min(data)) / 32768.0
        peak_db = 20.0 * __import__("math").log10(max(peak, 1e-9))
        thr = peak * 10 ** (-40.0 / 20.0) * 32768.0
        first = next(i for i, v in enumerate(data) if abs(v) >= thr) // ch
        head_ms = first * 1000.0 / rate
        mono_needed = not os.path.basename(rel).startswith("AMB_") or "Campfire" in rel
        problems = []
        if rate != 48000 or width != 2:
            problems.append("%d Hz %d-bit" % (rate, width * 8))
        if abs(peak_db + 2.0) > 0.3:
            problems.append("peak %.1f dBFS" % peak_db)
        if head_ms >= 5.0:
            problems.append("starts at %.1f ms" % head_ms)
        if mono_needed and ch != 1:
            problems.append("%d channels (3D sound)" % ch)
        if problems:
            bad.append("%s: %s" % (rel, ", ".join(problems)))
    T.log("checked %d files" % len(man))
    T.check("every G-07 file is 48 kHz 16-bit, -2 dBFS, starts within 5 ms, 3D ones mono (%d files)" % len(man), not bad, "; ".join(bad[:6]))


def fade_ok(sound, override=None):
    near = AT.evaluate_attenuation(sound, 100.0, override)
    mid = AT.evaluate_attenuation(sound, 1500.0, override)
    far = AT.evaluate_attenuation(sound, 6000.0, override)
    return near >= 0.85 and 0.003 < mid < near * 0.9 and far <= 0.01, "1 m %.2f, 15 m %.2f, 60 m %.2f" % (near, mid, far)


def s_assets():
    con_tool = unreal.load_asset(ENV + "SCON_ToolHits")
    con_steps = unreal.load_asset(STEPS + "SCON_Footsteps")
    for con in (con_tool, con_steps):
        c = con.get_editor_property("concurrency")
        T.check("%s: at most 4 at once, the farthest cut first" % con.get_name(),
                c.get_editor_property("max_count") == 4 and T.ename(c.get_editor_property("resolution_rule")) == "STOP_FARTHEST_THEN_OLDEST")
    for name in TOOL_CUES + OTHER_CUES:
        cue = unreal.load_asset(ENV + name)
        desc = AT.describe_cue(cue) if cue else "missing"
        variants = desc.count("WavePlayer:")
        T.check("%s picks from 2+ variants with pitch/volume change" % name,
                desc.startswith("Modulator(Random(") and variants >= 2 and "WavePlayer:none" not in desc, desc)
        ok, detail = fade_ok(cue)
        T.check("%s fades with distance (3D)" % name, ok, detail)
        if name in TOOL_CUES:
            T.check("%s is in the 4-at-once group" % name, con_tool in list(cue.get_editor_property("concurrency_set")))
    da = unreal.load_asset(STEPS + "DA_Footsteps")
    att = da.get_editor_property("attenuation")
    for e in da.get_editor_property("surfaces"):
        sounds = list(e.get_editor_property("sounds"))
        T.check("footsteps on %s: 5 variants, in the 4-at-once group" % e.get_editor_property("name"),
                len(sounds) == 5 and all(s and con_steps in list(s.get_editor_property("concurrency_set")) for s in sounds),
                ", ".join(s.get_name() if s else "None" for s in sounds))
        ok, detail = fade_ok(sounds[0], att)
        T.check("footsteps on %s fade with distance" % e.get_editor_property("name"), ok, detail)
        want = {"Metal": 0.65, "Grass": 0.55}.get(str(e.get_editor_property("name")))
        if want:
            vol = e.get_editor_property("volume")
            T.check("footsteps on %s play quieter (chosen by ear)" % e.get_editor_property("name"), abs(vol - want) < 0.01, "%.2f" % vol)
    breath = unreal.load_asset("/Game/Audio/Player/SFX_Player_ExhaustedBreath")
    vol = breath.get_editor_property("volume") if breath else -1.0
    T.check("out-of-stamina breath plays very quietly (chosen by ear)", abs(vol - 0.25) < 0.01, "%.2f" % vol)


# ------------------------------------------------------------------ jump and land

def counts():
    return [(steps_comp(k).get_editor_property("jump_sound_count"), steps_comp(k).get_editor_property("land_sound_count")) for k in (0, 1)]


def s_jump():
    S["jl"] = counts()
    later(T.pawn(1), "Jump")
    later(T.pawn(1), "StopJumping", 0.25)


def c_jump():
    now = counts()
    for k, who in ((1, "client's own prisoner"), (0, "host's copy of the client")):
        dj, dl = now[k][0] - S["jl"][k][0], now[k][1] - S["jl"][k][1]
        T.check("jump on the %s: one push-off and one landing sound" % who, dj == 1 and dl == 1, "jump +%d, land +%d" % (dj, dl))


# ------------------------------------------------------------------ the solitary cell

def cell_counts(k):
    c = cell(k)
    return [c.get_editor_property(p) for p in ("lock_up_sounds_played", "pin_click_sounds_played", "door_open_sounds_played")]


def stand(k, at, look):
    spawn(k).set_actor_location(at, False, True)
    rot = unreal.MathLibrary.find_look_at_rotation(at + V(0, 0, 64), look)
    spc(k).set_control_rotation(rot)
    T.pc(k).set_control_rotation(rot)


def s_lock_host():
    S["cell"] = [cell_counts(k) for k in (0, 1)]
    stand(1, OUTSIDE, DOOR_SHUT)
    later(T.gm(), "SendToSolitary %s" % spawn(0).get_path_name())


def c_locked():
    for k, who in ((0, "host"), (1, "client")):
        d = cell_counts(k)[0] - S["cell"][k][0]
        T.check("cell door slams shut: the lock-up sound plays once on the %s" % who, d == 1, "+%d" % d)
    stand(0, INSIDE, DOOR_SHUT)
    later(cell(0), "Interact %s" % spc(0).get_path_name())


def pick():
    """G-15: the host turns the pick to the pin's hidden angle (asked from the server, test only), tension held, pushes."""
    yaw = cell(0).debug_get_pin_target_yaw(spc(0))
    r = T.pc(0).get_control_rotation()
    r.yaw = yaw
    T.pc(0).set_control_rotation(r)
    t = spawn(0).get_tactile_component()
    later(t, "Debug_LocalInput 2", 0.0)
    later(t, "Debug_LocalInput 0", 0.1)
    later(t, "Debug_LocalInput 1", 0.2)


def c_picked():
    host = [a - b for a, b in zip(cell_counts(0), S["cell"][0])]
    client = [a - b for a, b in zip(cell_counts(1), S["cell"][1])]
    T.log("host %s, client %s (lock up, pin clicks, door open)" % (host, client))
    T.check("each pin the server accepts clicks on the host (3)", host[1] == 3, "+%d" % host[1])
    T.check("the pin clicks are heard on the client too (>= 2: two clicks may come in one update)", client[1] >= 2, "+%d" % client[1])
    for k, who, d in ((0, "host", host), (1, "client", client)):
        T.check("the lock opens: the door-open sound plays once on the %s" % who, d[2] == 1, "+%d" % d[2])


steps = [
    (3.0, s_files), (0.0, s_assets),
    (0.5, s_jump), (2.5, c_jump),
    (0.5, s_lock_host), (1.0, c_locked),
    (1.0, pick), (0.5, pick), (0.5, pick), (1.0, c_picked),
]
T.run("g07_sounds", steps)
