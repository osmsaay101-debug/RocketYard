"""
G-161: the dressed bodies in the engine, in a small studio of their own (nothing is saved but pictures and, for icons, the textures).

  sheet=<what>       looks (all ready-made characters), shapes (largest and thinnest bodies), clips (the bodies in motion), guards (their clips),
                     moods (G-167: what a face shows)
  editor             the character editor's pages as the player sees them
  icons [names]      Content/UI/Avatar/T_AvIcon_*: the pictures on the editor's tiles, one per part and per ready-made character

  UnrealEditor-Cmd.exe RocketYard.uproject -run=pythonscript -AllowCommandletRendering -script="Tools/UE5/view_avatar_g161.py sheet=looks out=C:/..."
"""
import json
import os
import struct
import sys
import zlib

import unreal

opt = dict(a.split("=", 1) if "=" in a else (a, "") for a in sys.argv[1:])
ROOT = unreal.SystemLibrary.get_project_directory()
OUT = opt.get("out", ROOT + "Saved/G161")
D, RIG, G50 = "/Game/Art/Characters/Avatar", "/Game/Art/Characters/Rigged", "/Game/Art/Characters/G50"
V, R, RL = unreal.Vector, unreal.Rotator, unreal.RenderingLibrary
CONF = json.load(open(ROOT + "Tools/UE5/avatar_g161.json", encoding="utf8"))
unreal.EditorLoadingAndSavingUtils.new_blank_map(False)
world = unreal.get_editor_subsystem(unreal.UnrealEditorSubsystem).get_editor_world()
A = unreal.get_editor_subsystem(unreal.EditorActorSubsystem)
T = unreal.RYTestLibrary


def log(m):
    unreal.log_warning("VV [G161V] %s" % m)


def lamp(at, power, color, shadow=False):
    a = A.spawn_actor_from_class(unreal.PointLight, at)
    c = a.point_light_component
    c.set_mobility(unreal.ComponentMobility.MOVABLE)
    c.set_editor_property("use_inverse_squared_falloff", False)
    c.set_attenuation_radius(3000)
    c.set_intensity(power)
    c.set_light_color(unreal.LinearColor(*color))
    c.set_cast_shadows(shadow)
    return a


class Camera:
    def __init__(self, w, h):
        self.a = A.spawn_actor_from_class(unreal.SceneCapture2D, V(0, 0, 0))
        self.c = c = self.a.capture_component2d
        c.capture_source, c.capture_every_frame, c.capture_on_movement = unreal.SceneCaptureSource.SCS_FINAL_COLOR_LDR, False, False
        c.set_editor_property("always_persist_rendering_state", True)
        self.rt = RL.create_render_target2d(world, w, h, unreal.TextureRenderTargetFormat.RTF_RGBA8_SRGB, unreal.LinearColor(.12, .125, .13, 1))
        c.texture_target = self.rt

    def look(self, eye, at, fov, only=None):
        self.a.set_actor_location_and_rotation(eye, unreal.MathLibrary.find_look_at_rotation(eye, at), False, False)
        self.c.fov_angle = fov
        if only is not None:
            self.c.set_editor_property("primitive_render_mode", unreal.SceneCapturePrimitiveRenderMode.PRM_USE_SHOW_ONLY_LIST)
            self.c.clear_show_only_components()
            for o in only:
                self.c.show_only_actor_components(o)

    def shoot(self, name=None, times=8):
        for _ in range(times):
            self.c.capture_scene()
        if name:
            RL.export_render_target(world, self.rt, OUT, name + ".png")
            log("picture %s" % name)


def row(q):
    r = unreal.RYAvatarPresetRow()
    e = lambda cls, n: getattr(cls, "".join("_" + c if c.isupper() and i else c for i, c in enumerate(n)).upper())
    r.set_editor_property("parts", [unreal.Name(p) for p in q.get("parts", [])])
    r.set_editor_property("shapes", {e(unreal.RYAvatarShape, k): v for k, v in q.get("shapes", {}).items()})
    r.set_editor_property("colors", {e(unreal.RYAvatarColor, k): unreal.Name(v) for k, v in q.get("colors", {}).items()})
    r.set_editor_property("marks", {e(unreal.RYAvatarMark, k): v for k, v in q.get("marks", {}).items()})
    return r


def person(look, at, clip=None, t=.4, yaw=0.):
    """look: a row name of DT_AvatarPresets or a dict like the ones in avatar_g161.json. The bodies look along +y."""
    a = A.spawn_actor_from_class(unreal.SkeletalMeshActor, at, R(0, 0, yaw))
    k = a.skeletal_mesh_component
    k.set_skinned_asset_and_update(unreal.load_asset(D + "/SK_Av_Body"))
    if clip:
        s = unreal.load_asset(clip if clip.startswith("/") else "%s/Anim_Prisoner_V3_%s" % (RIG, clip))
        if not s:
            log("no clip " + clip)
        else:
            k.set_animation_mode(unreal.AnimationMode.ANIMATION_SINGLE_NODE)
            k.set_update_animation_in_editor(True)
            k.override_animation_data(s, True, False, s.get_play_length() * t, 1.0)
            k.set_skinned_asset_and_update(None)
            k.set_skinned_asset_and_update(unreal.load_asset(D + "/SK_Av_Body"))
    ok = T.dress_for_test(k, look if isinstance(look, str) else "None", row({} if isinstance(look, str) else look))
    if not ok:
        log("NOT DRESSED %s" % look)
    return a


def studio():
    f = A.spawn_actor_from_class(unreal.StaticMeshActor, V(0, 0, 0))
    f.static_mesh_component.set_static_mesh(unreal.load_asset("/Engine/BasicShapes/Plane"))
    f.set_actor_scale3d(V(60, 60, 1))
    lamp(V(-350, 700, 520), 7, (1, .95, .88), True)
    lamp(V(600, 500, 260), 2.6, (.80, .89, 1))
    lamp(V(200, -500, 420), 5, (1, .86, .68))
    lamp(V(0, 200, 900), 1.2, (1, 1, 1))


def line(name, people, w=1920, h=900, step=105., eye=None, faces=False):
    """people: [(look, clip, t)], side by side. Now and then somebody's shirt lacks its shapes in such a picture (the world stands still and the
    graphics card gets them only once); in a world that ticks they are there after a few frames. Take the picture again."""
    all_ = []
    x0 = -(len(people) - 1) * step / 2
    for i, p in enumerate(people):
        look, clip, t = (tuple(p) + (None, .4))[:3] if isinstance(p, tuple) else (p, "Idle", .1)
        all_.append(person(look, V(x0 + i * step, 0, 0), clip or "Idle", t))
    unreal.AutomationLibrary.finish_loading_before_screenshot()
    c = Camera(w, h)
    span = max(len(people) * step + 40, 210. * w / h)
    dist = 900.
    fov = 2 * unreal.MathLibrary.deg_atan(span / 2 / dist)
    c.look(V(*(eye or (120, dist, 170))), V(0, 0, 88), fov)
    c.shoot(name, 12)
    if faces:
        c2 = Camera(700, 700)
        for i in range(len(people)):
            x = x0 + i * step
            c2.look(V(x + 70, 210, 158), V(x, 0, 148), 22)
            c2.shoot("%s_face%d" % (name, i + 1), 8)
    for a in all_:
        A.destroy_actor(a)


def moods():
    """One face per mood, then talking, blinking and looking aside; the last ones with a beard and with glasses."""
    M = unreal.RYAvatarMood
    todo = [("Prisoner_2", m, 1., 0.) for m in (M.CALM, M.SMILE, M.LAUGH, M.SHOCK, M.ANGRY, M.STRAIN, M.DIZZY, M.SLEEP, M.PUFF)] + [("Prisoner_2", M.CALM, 1., 1.)]
    todo += [("Prisoner_1", m, 1., 0.) for m in (M.CALM, M.LAUGH, M.SHOCK, M.ANGRY)] + [("Prisoner_8", m, 1., 0.) for m in (M.CALM, M.LAUGH, M.SHOCK)]
    c = Camera(560, 560)
    for i, (who, mood, by, voice) in enumerate(todo):
        a = person(who, V(0, 0, 0), "Idle", .1)
        a.get_component_by_class(unreal.COMP_Avatar).freeze(mood, by, voice)
        unreal.AutomationLibrary.finish_loading_before_screenshot()
        c.look(V(70, 210, 152), V(1, 0, 142), 17, [a])
        c.shoot("mood_%02d" % i, 10)
        A.destroy_actor(a)


def mixed(base, **k):
    q = json.loads(json.dumps(CONF["presets"][base]))
    q["shapes"].update(k)
    return q


def sheet(what):
    studio()
    if what in ("looks", "all"):
        line("av_prisoners", ["Prisoner_%d" % i for i in range(1, 9)], faces=True)
        line("av_prisoners_back", ["Prisoner_%d" % i for i in range(1, 9)], eye=(-200, -900, 170))
        line("av_npcs", [n for n in CONF["presets"] if n.startswith(("Guard_", "Trader_"))], faces=True)
    if what in ("shapes", "all"):
        b = "Prisoner_2"
        many = [mixed(b), mixed(b, Weight=1.), mixed(b, Weight=-1.), mixed(b, Bulk=1.), mixed(b, Belly=1.), mixed(b, Weight=1., Bulk=1., Belly=1., Height=1.), mixed(b, Weight=-1., Height=-1.)]
        line("av_shapes", many)
        line("av_shapes_run", [(q, "Run", .3) for q in many])
        line("av_shapes_far", many, eye=(120, 5200, 300))
    if what in ("moods", "all"):
        moods()
    if what in ("clips", "all"):
        fat = mixed("Prisoner_3", Weight=1., Belly=1., Bulk=.6)
        line("av_clips", [(fat, c, t) for c, t in (("Walk", .25), ("Run", .3), ("Carry", .5), ("Dig", .5), ("Crouch_Walk", .4), ("Sit_Boat", .5), ("HandsUp", .5), ("Reach", .5))], step=130.)
    if what in ("guards", "all"):
        g = lambda n: D + "/Anim_Av_Guard_" + n
        line("av_guard_clips", [("Guard_%d" % (i % 2 + 1), g(c), t) for i, (c, t) in enumerate((("Idle", .1), ("Walk", .25), ("Run", .3), ("Tase", .5), ("Watch", .3), ("Point", .5), ("Search", .4), ("Inspect", .4)))], step=125.)
        tr = "BlackMarket Canteen Casino Club Drunkard GuardShip Mafia Stoner".split()
        line("av_trader_idles", [("Trader_" + n, "%s/Anim_Trader_%s_Idle" % (G50, n), .3) for n in tr], step=125., faces=True)


# ---------------------------------------------------------------------------------------------------- icons
def png(path, w, h, px):
    raw = b"".join(b"\0" + px[y * w * 4:(y + 1) * w * 4] for y in range(h))
    chunk = lambda t, d: struct.pack(">I", len(d)) + t + d + struct.pack(">I", zlib.crc32(t + d))
    with open(path, "wb") as f:
        f.write(b"\x89PNG\r\n\x1a\n" + chunk(b"IHDR", struct.pack(">IIBBBBB", w, h, 8, 6, 0, 0, 0)) + chunk(b"IDAT", zlib.compress(raw, 9)) + chunk(b"IEND", b""))


# slot: (eye, target, field of view); the body looks along +y
SHOTS = dict(Hair=((70, 210, 172), (0, -2, 154), 21), Brows=((22, 215, 160), (0, 0, 154), 11), Beard=((45, 215, 146), (0, 0, 136), 17), Moustache=((26, 215, 146), (0, 0, 137), 11), Glasses=((40, 215, 158), (0, 0, 149), 15),
             Hat=((70, 210, 170), (0, 0, 160), 22), Extra=((50, 215, 150), (0, 0, 138), 22), Top=((80, 330, 125), (0, 0, 98), 21), Pants=((80, 330, 80), (0, 0, 50), 17), Shoes=((110, 260, 60), (0, 3, 11), 14), Pick=((60, 260, 160), (0, 0, 138), 25))

# small things want to be seen from nearer
NEAR = dict(Extra_Plaster=((25, 215, 172), (3, 6, 160), 9), Extra_NutRing=((170, 150, 142), (17, 0, 137), 8), Extra_CigEar=((170, 130, 156), (15, 0, 146), 10), Extra_Match=((50, 215, 140), (3, 14, 134), 8))


def lower(shot):
    """G-167: the head is smaller now (avatar_look_g167.py: bend)"""
    eye, at, fov = shot
    new = tuple(m + (p - m) * .88 for p, m in zip(at, (3.25, -6.2, 119.5)))
    return tuple(e + n - p for e, n, p in zip(eye, new, at)), new, fov * .9


NEAR = {k: lower(v) for k, v in NEAR.items()}
SHOTS.update({k: lower(SHOTS[k]) for k in ("Hair", "Brows", "Beard", "Moustache", "Glasses", "Hat", "Extra", "Pick")})


def icons(want):
    lamp(V(-260, 420, 330), 7, (1, .96, .90), True)
    lamp(V(420, 330, 170), 3, (.84, .91, 1))
    lamp(V(150, -330, 300), 6, (1, .88, .72))
    S, big = 128, 256
    color, depth = Camera(big, big), Camera(big, big)
    post = color.c.get_editor_property("post_process_settings")                                     # every tile in the same light
    for k in ("min_brightness", "max_brightness"):
        post.set_editor_property("override_auto_exposure_" + k, True)
        post.set_editor_property("auto_exposure_" + k, 1.)
    color.c.set_editor_property("post_process_settings", post)
    rows = {n: json.load(open(ROOT + "SourceArt/Art/Characters/Avatar/rows/%s.json" % n, encoding="utf-8")) for c in CONF["codes"].values() for n in c.values()
            if os.path.exists(ROOT + "SourceArt/Art/Characters/Avatar/rows/%s.json" % n)}
    depth.c.capture_source = unreal.SceneCaptureSource.SCS_SCENE_DEPTH
    depth.rt = RL.create_render_target2d(world, big, big, unreal.TextureRenderTargetFormat.RTF_RGBA32F)
    depth.c.texture_target = depth.rt
    todo = [(n, None) for c in CONF["codes"].values() for n in c.values() if n in rows and not rows[n].get("npc")] + [(n, n) for n in CONF["presets"] if n.startswith("Pick_")]
    folder = ROOT + "Saved/G161/icons/"
    os.makedirs(folder, exist_ok=True)
    grey = dict(Skin="Skin_Base", Eyes="Eyes_Brown", Hair="Hair_Brown", Brows="Hair_Brown", Beard="Hair_Brown", Moustache="Hair_Brown")
    for n, preset in todo + [("None", None)]:
        if want and n not in want:
            continue
        if n == "None":                                                                              # a circle with a bar: nothing
            px = bytearray()
            for y in range(S):
                for x in range(S):
                    dx, dy = x - S / 2 + .5, y - S / 2 + .5
                    r = (dx * dx + dy * dy) ** .5
                    ring = max(0., min(1., 5. - abs(r - 38.)))
                    bar = max(0., min(1., 5. - abs(dx + dy) * .7071)) if r < 38 else 0.
                    px += bytes((235, 235, 235, int(150 * max(ring, bar))))
            png(folder + "T_AvIcon_None.png", S, S, bytes(px))
        else:
            slot = "Pick" if preset else n.split("_")[0]
            if not preset and not unreal.EditorAssetLibrary.does_asset_exist(D + "/SK_Av_" + n):
                log("no part for icon " + n)
                continue
            wear = dict(parts=[n] + ([] if slot in ("Top", "Hat", "Hair", "Brows", "Beard", "Moustache", "Glasses", "Extra") else ["Top_TankTop"]), colors=grey)
            if slot in ("Hair", "Beard", "Moustache", "Glasses", "Hat", "Extra"):
                wear["parts"] += ["Top_TankTop", "Brows_Straight"]
            who = person(preset or wear, V(0, 0, 0), "HandsUp" if slot == "Shoes" else "Idle", .1)     # no hands over the shoes
            eye, at, fov = NEAR.get(n) or SHOTS[slot]
            for c in (color, depth):
                c.look(V(*eye), V(*at), fov, [who])
            unreal.AutomationLibrary.finish_loading_before_screenshot()
            color.shoot(None, 8)
            depth.shoot(None, 1)
            col = RL.read_render_target(world, color.rt)
            far = RL.read_render_target_raw(world, depth.rt, False) if hasattr(RL, "read_render_target_raw") else None
            px = bytearray()
            k = big // S
            for y in range(S):
                for x in range(S):
                    r = g = b = m = 0
                    for j in range(k):
                        for i in range(k):
                            q = (y * k + j) * big + x * k + i
                            if far[q].r < 5000:
                                c = col[q]
                                r, g, b, m = r + c.r, g + c.g, b + c.b, m + 1
                    px += bytes((r // m, g // m, b // m, 255 * m // (k * k))) if m else b"\0\0\0\0"
            png(folder + "T_AvIcon_%s.png" % n, S, S, bytes(px))
            A.destroy_actor(who)
        t = unreal.AssetImportTask()
        t.filename, t.destination_path, t.destination_name = folder + "T_AvIcon_%s.png" % n, "/Game/UI/Avatar", "T_AvIcon_" + n
        t.replace_existing = t.automated = True
        unreal.AssetToolsHelpers.get_asset_tools().import_asset_tasks([t])
        a = unreal.load_asset("/Game/UI/Avatar/T_AvIcon_" + n)
        a.set_editor_property("lod_group", unreal.TextureGroup.TEXTUREGROUP_UI)
        a.set_editor_property("mip_gen_settings", unreal.TextureMipGenSettings.TMGS_NO_MIPMAPS)
        a.set_editor_property("never_stream", False)
        unreal.EditorAssetLibrary.save_loaded_asset(a, only_if_is_dirty=False)
        log("icon " + n)


if __name__ == "__main__" and "sheet" in opt:
    sheet(opt["sheet"])
if __name__ == "__main__" and "icons" in opt:
    icons([a for a in sys.argv[1:] if a.split("_")[0] in SHOTS or a == "None"])
if __name__ == "__main__" and "editor" in opt:
    unreal.SystemLibrary.execute_console_command(world, "r.TextureStreaming 0")
    for q in ("ViewDistance", "AntiAliasing", "Shadow", "GlobalIllumination", "Reflection", "PostProcess", "Texture", "Effects", "Shading"):  # an editor without a window starts on low
        unreal.SystemLibrary.execute_console_command(world, "sg.%sQuality 3" % q)
    for _ in range(2):                                                          # the first round is for the textures to come in
        unreal.AutomationLibrary.finish_loading_before_screenshot()
        for page, who in enumerate(("Prisoner_1", "Prisoner_2", "Prisoner_4", "Prisoner_3", "Prisoner_5", "Prisoner_8", "Prisoner_1", "Prisoner_7", "Prisoner_4", "Prisoner_6", "Prisoner_7")):
            log("page %d %s" % (page, unreal.RocketYardUIShot.capture_character_editor(world, page, who, OUT, "ed_%02d.png" % page)))
log("done")
if __name__ == "__main__" and "editor" in opt:
    unreal.SystemLibrary.quit_editor()                                          # the full editor (-ExecCmds=py ...): a commandlet has no Slate to draw a page with
