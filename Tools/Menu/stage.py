# menu background (G-221): views out of the real game. Started by run.sh; MENU_JOB = the view's file next to this one, MENU_OUT = where the pictures go
import os, glob, shutil, unreal
S0 = os.environ["MENU_TOOLS"]
ROOT = unreal.Paths.convert_relative_path_to_full(unreal.Paths.project_dir())
RAW = unreal.Paths.convert_relative_path_to_full(unreal.Paths.project_saved_dir()) + "Screenshots/WindowsEditor"; assert "_menu" in RAW, RAW
V, R, G, L = unreal.Vector, unreal.Rotator, unreal.GameplayStatics, unreal.RYTestLibrary
OUT = os.environ["MENU_OUT"]; os.makedirs(OUT, exist_ok=True)
S = {"t": 0.0, "todo": [], "names": [], "cam": None, "film": None}
had = set(glob.glob(RAW + "/*.png"))
def log(m):
    unreal.log_warning("VV " + m); open(OUT + "/results.txt", "a", encoding="utf-8").write(m + "\n")
def world():
    for w in unreal.ObjectIterator(unreal.World):
        if w.get_name() != "Default__World" and G.get_player_controller(w, 0):
            return w
def pc(): return G.get_player_controller(world(), 0)
def cmd(c): unreal.SystemLibrary.execute_console_command(world(), c)
def one(cls): return G.get_all_actors_of_class(world(), cls)[0]
def setup():
    for c in ("DisableAllScreenMessages", "r.MotionBlurQuality 0"): cmd(c)
    p = pc().get_controlled_pawn()
    p.admin_set_cheat(unreal.AdminCheat.TASER_IMMUNITY, True)
    pc().set_ignore_look_input(True); pc().set_ignore_move_input(True)
    G.get_game_mode(world()).set_editor_property("phase_timer_frozen", True)
    S["cam"] = L.spawn_actor_for_test(p, unreal.CameraActor, V(12000, -15400, 700), R())
    S["cam"].camera_component.set_editor_property("constrain_aspect_ratio", False)
    pc().set_view_target_with_blend(S["cam"])
    unreal.WidgetLayoutLibrary.remove_all_widgets(world())
    p.set_actor_hidden_in_game(True)
def preset(n):
    for a in G.get_all_actors_of_class(world(), unreal.IslandAtmosphereController):
        a.set_editor_property("preview_preset", getattr(unreal.IslandAtmospherePreset, n)); a.set_editor_property("transition_speed", 5.0)
def eye(at, to, fov=60):
    at, to = V(*at), V(*to)
    S["cam"].set_actor_location_and_rotation(at, unreal.MathLibrary.find_look_at_rotation(at, to), False, True)
    S["cam"].camera_component.set_field_of_view(fov)
def shot(n): S["names"].append(n); cmd("shot")
def add(w, f, *a): S["todo"].append((w, f, a))
def view(n, at, to, fov=60): add(0.1, eye, at, to, fov); add(1.5, shot, n); add(0.3, lambda: None)
def film(n, frames): S["film"] = [n, frames]
def filming(n, at, to, fov=60, frames=144, settle=3.0):
    add(0.1, eye, at, to, fov); add(settle, film, n, frames); add(0.5, lambda: None)
def person(at, yaw, anim, preset_name, loc_z=0, start=0.0):
    a = L.spawn_actor_for_test(pc().get_controlled_pawn(), unreal.SkeletalMeshActor, V(*at), R(roll=0, pitch=0, yaw=yaw))
    k = a.skeletal_mesh_component
    k.set_skinned_asset_and_update(unreal.load_asset("/Game/Art/Characters/Avatar/SK_Av_Body"))
    ok = L.dress_for_test(k, preset_name, unreal.RYAvatarPresetRow())
    k.play_animation(unreal.load_asset("/Game/Art/Characters/" + anim), True)
    k.set_position(start, False)
    log("person %s %s %s" % (preset_name, anim, ok)); return a
def night():
    gm = G.get_game_mode(world()); gm.advance_phase(); gm.advance_phase()
def boats(names): L.call_boats_for_test(G.get_game_mode(world()), names)
def done():
    unreal.unregister_slate_post_tick_callback(S["handle"])
    files = sorted(set(glob.glob(RAW + "/*.png")) - had)
    log("%d pictures of %d" % (len(files), len(S["names"])))
    for f, n in zip(files, S["names"]):
        os.makedirs(os.path.dirname(OUT + "/" + n), exist_ok=True); shutil.move(f, OUT + "/" + n + ".png")
    unreal.SystemLibrary.quit_game(world(), None, unreal.QuitPreference.QUIT, False)
add(10.0, setup); add(3.0, lambda: None)
exec(open(S0 + "/" + os.environ["MENU_JOB"] + ".py", encoding="utf-8").read())
add(2.0, done)
def tick(dt):
    S["t"] += dt
    if S["film"]:
        n, left = S["film"]
        k = S.get("k", 0); shot("%s/%04d" % (n, k)); S["k"] = k + 1
        S["film"] = [n, left - 1] if left > 1 else None
        if left <= 1: S["k"] = 0; S["t"] = 0.0
        return
    if S["todo"] and S["t"] >= S["todo"][0][0]:
        S["t"] = 0.0
        _, fn, a = S["todo"].pop(0)
        try: fn(*a)
        except Exception as e: log("ERROR %s: %s" % (getattr(fn, "__name__", "?"), e))
S["handle"] = unreal.register_slate_post_tick_callback(tick)
