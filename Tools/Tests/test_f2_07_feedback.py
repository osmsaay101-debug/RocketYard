# F2-07 - Fall damage and fatigue feedback, seen and heard, on the host (player 0) and the client (player 1).
#   1) A 15 m fall: the server takes health and says why; the player who fell gets the landing thud, a camera jolt
#      and the red screen edge.
#   2) Stamina runs out: a breathless sound and a shaking, red-pulsing stamina bar until it recovers.
# "Heard": the sound has to be playing on that player's own audio device right after the event (an audio
# component that is really playing, not only a call that was made), and the sound files must be loud enough
# (checked on the .wav sources). Needs the audio device:
#   PIE_SOUND=1 Tools/Tests/run_pie_test.sh Tools/Tests/test_f2_07_feedback.py
# Recording the output does not work here: in a multi-player PIE run the editor keeps the unfocused PIE windows
# silent, so every recording is empty.
import array, math, os, sys, wave, unreal
sys.path.insert(0, os.path.join(unreal.Paths.convert_relative_path_to_full(unreal.Paths.project_dir()), "Tools", "Tests"))
import ry_pie as T

G = unreal.GameplayStatics
S = {}


def spawn_s(k):
    return G.get_player_controller(T.world(0), k).get_controlled_pawn()


def wav_peak_db(rel):
    # F7-04: the raw sound files live in SourceArt/ (same folders as under Content/)
    path = os.path.join(unreal.Paths.convert_relative_path_to_full(unreal.Paths.project_dir()), "SourceArt", rel)
    with wave.open(path, "rb") as w:
        data = array.array("h", w.readframes(w.getnframes()))
    peak = max(abs(v) for v in data) / 32768.0
    return 20 * math.log10(max(peak, 1e-9))


def s_files():
    for rel in ("Audio/Player/SFX_Player_LandHard.wav", "Audio/Player/SFX_Player_ExhaustedBreath.wav"):
        db = wav_peak_db(rel)
        T.check("sound file %s is loud enough" % os.path.basename(rel), db > -8.0, "peak %.1f dBFS" % db)
    T.check("audio device on (run with PIE_SOUND=1)", "-nosound" not in unreal.SystemLibrary.get_command_line().lower())


def side_steps(k):
    sd = lambda: T.side(k)

    def lift():
        p = spawn_s(k)
        S["h0"] = p.get_editor_property("current_health")
        S["landings0"] = T.pawn(k).get_hard_landing_count()
        S["flash0"] = T.hud(k).get_damage_flash_count()
        loc = p.get_actor_location()
        unreal.RYTestLibrary.move_later(p, unreal.Vector(loc.x, loc.y, loc.z + 1500), 0.0)
        T.log("%s: lifted 15 m, health %.0f" % (sd(), S["h0"]))

    def landed():
        return T.pawn(k).get_hard_landing_count() > S["landings0"]

    def after_land():
        h = T.hud(k)
        T.check("%s: the hard landing is felt (thud + camera jolt played)" % sd(), landed())
        T.check("%s: landing thud is playing on this player's audio device" % sd(), T.pawn(k).is_hard_landing_sound_playing())
        if h.get_damage_flash_alpha() > 0.05:
            T.shot(k, "%s_damage_edge" % sd())
        S["alpha"] = h.get_damage_flash_alpha()

    def after_land2():
        h = T.hud(k)
        lost = S["h0"] - spawn_s(k).get_editor_property("current_health")
        T.check("%s: the fall costs health on the server" % sd(), 15 <= lost <= 45, "%.1f" % lost)
        T.check("%s: red screen edge flashed" % sd(), h.get_damage_flash_count() > S["flash0"] and S["alpha"] > 0.05,
                "count %d -> %d, alpha %.2f" % (S["flash0"], h.get_damage_flash_count(), S["alpha"]))
        msgs = []
        st = T.widget(k, "NoticeStack")
        for bd in (st.get_all_children() if st else []):
            for c in bd.get_content().get_all_children():
                if isinstance(c, unreal.SizeBox) and isinstance(c.get_content(), unreal.TextBlock):
                    msgs.append(str(c.get_content().get_text()))
        T.check("%s: a notice says why (fell from high)" % sd(), any("YUKSEKTEN DUSTUN" in m for m in msgs), str(msgs))

    def edge_gone():
        T.check("%s: red edge fades out" % sd(), T.hud(k).get_damage_flash_alpha() < 0.01)

    def exhaust():
        S["breath0"] = T.hud(k).get_breath_play_count()
        unreal.RYTestLibrary.exhaust_stamina_later(spawn_s(k))
        T.log("%s: stamina used up on the server" % sd())

    def exhausted():
        return T.pawn(k).is_stamina_exhausted()

    def tired():
        h = T.hud(k)
        T.check("%s: breathless sound played" % sd(), h.get_breath_play_count() == S["breath0"] + 1,
                "%d -> %d" % (S["breath0"], h.get_breath_play_count()))
        T.check("%s: breathless sound is playing on this player's audio device" % sd(), h.is_breath_sound_playing())
        T.check("%s: stamina bar shakes" % sd(), h.is_stamina_bar_shaking())
        border = T.widget(k, "HudStaminaBorder")
        tr = border.get_editor_property("render_transform").translation if border else None
        T.check("%s: stamina bar moved off its place" % sd(), tr is not None and (abs(tr.x) + abs(tr.y)) > 0.2, str(tr))
        T.shot(k, "%s_exhausted" % sd())

    def recovered():
        return not T.pawn(k).is_stamina_exhausted()

    def calm():
        h = T.hud(k)
        border = T.widget(k, "HudStaminaBorder")
        tr = border.get_editor_property("render_transform").translation
        T.check("%s: bar stops shaking and goes back after recovery" % sd(),
                not h.is_stamina_bar_shaking() and abs(tr.x) + abs(tr.y) < 0.01, str(tr))

    return [(0.5, lift), ("until", 5.0, landed, "%s landed" % k), (0.15, after_land),
            (1.0, after_land2), (2.5, edge_gone),
            (0.5, exhaust), ("until", 3.0, exhausted, "%s exhausted" % k), (0.3, tired),
            ("until", 10.0, recovered, "%s recovered" % k), (0.3, calm)]


steps = [(4.0, s_files)]
for k in (0, 1):
    steps += side_steps(k)
steps += [(1.0, lambda: None)]
T.run("f2_07_feedback", steps)
