"""
G-118: the fish basket and its stand at the fishing pier.

  import            models with their baked texture sets (Tools/Blender/build_fish_basket_g118.py)
  where             what stands round the pier and the fishermen's hut, and a picture from above; saves nothing
  look out=C:/..    the stand (AFishBasketRack) in its place with pictures; saves nothing
  map               puts the stand there and saves the map
  place=x,y,z,yaw   another place than PLACE

  UnrealEditor-Cmd.exe RocketYard.uproject -run=pythonscript -AllowCommandletRendering -script="Tools/UE5/import_fish_basket_g118.py import"
"""
import math
import re
import sys

import unreal

V, R, M, RL = unreal.Vector, unreal.Rotator, unreal.MathLibrary, unreal.RenderingLibrary
EAL, MEL = unreal.EditorAssetLibrary, unreal.MaterialEditingLibrary
TOOLS = unreal.AssetToolsHelpers.get_asset_tools()
ROOT = unreal.Paths.convert_relative_path_to_full(unreal.Paths.project_dir())
SRC, DEST = ROOT + "SourceArt/Art/Props/Goods/", "/Game/Art/Props/Goods"
MAP = "/Game/Maps/Main/Map_Island_Main"
MODELS = {"Goods_FishBasket": ((1.0, 1.0), (0.42, 0.22), (0.12, 0.09)), "Fish_BasketRack": ((1.0, 1.0), (0.45, 0.35), (0.14, 0.14))}
opt = dict(a.split("=", 1) for a in sys.argv[1:] if "=" in a)
PLACE = tuple(float(x) for x in opt.get("place", "-9378,-6504,174.5,145").split(","))    # x, y, z, yaw: beside the fishermen's hut, in line with its front; it is open towards its +Y


def say(m):
    unreal.log_warning("VV [G118] " + m)


def task(filename, dest, name, options=None):
    t = unreal.AssetImportTask()
    t.filename, t.destination_path, t.destination_name = filename, dest, name
    t.replace_existing = t.automated = True
    t.save = False
    if options:
        t.options = options
    TOOLS.import_asset_tasks([t])
    return unreal.load_asset(dest + "/" + name)


def do_import():
    unreal.load_module("StaticMeshEditor")
    sm = unreal.get_editor_subsystem(unreal.StaticMeshEditorSubsystem) or unreal.new_object(unreal.StaticMeshEditorSubsystem)
    for short, lods in MODELS.items():
        o = unreal.FbxImportUI()
        o.import_mesh, o.import_textures, o.import_materials, o.import_as_skeletal = True, False, False, False
        d = o.static_mesh_import_data
        d.combine_meshes, d.generate_lightmap_u_vs, d.auto_generate_collision = True, False, False
        d.normal_import_method = unreal.FBXNormalImportMethod.FBXNIM_IMPORT_NORMALS
        mesh = task(SRC + "SM_%s.fbx" % short, DEST, "SM_" + short, o)
        path = DEST + "/Materials/MI_" + short
        mi = unreal.load_asset(path) if EAL.does_asset_exist(path) else TOOLS.create_asset("MI_" + short, DEST + "/Materials", unreal.MaterialInstanceConstant, unreal.MaterialInstanceConstantFactoryNew())
        MEL.set_material_instance_parent(mi, unreal.load_asset("/Game/Art/DormIsland/Materials/M_Dorm_Baked"))
        for k in ("BC", "N", "ORM"):
            name = "T_%s_%s" % (short, k)
            t = task(SRC + "Textures/" + name + ".png", DEST + "/Textures", name)
            if k != "BC":
                t.set_editor_property("compression_settings", unreal.TextureCompressionSettings.TC_NORMALMAP if k == "N" else unreal.TextureCompressionSettings.TC_MASKS)
                t.set_editor_property("srgb", False)
            EAL.save_asset(DEST + "/Textures/" + name, only_if_is_dirty=False)
            MEL.set_material_instance_texture_parameter_value(mi, k, t)
        MEL.update_material_instance(mi)
        EAL.save_asset(path, only_if_is_dirty=False)
        mesh.set_material(0, mi)
        reduce = unreal.StaticMeshReductionOptions()
        reduce.auto_compute_lod_screen_size = False
        reduce.reduction_settings = [unreal.StaticMeshReductionSettings(percent_triangles=p, screen_size=s) for p, s in lods]
        sm.set_lods(mesh, reduce)
        EAL.save_asset(DEST + "/SM_" + short, only_if_is_dirty=False)
        b = mesh.get_bounding_box()
        say("%s %s..%s tris %s" % (short, [round(v, 1) for v in b.min.to_tuple()], [round(v, 1) for v in b.max.to_tuple()], [mesh.get_num_triangles(i) for i in range(sm.get_lod_count(mesh))]))


def do_fish():
    """The fish in the basket are instances: without this flag the packaged game shows them grey"""
    use = unreal.MaterialUsage.MATUSAGE_INSTANCED_STATIC_MESHES
    for name in ("SM_Fish_Snapper", "SM_Fish_Mackerel"):
        for slot in unreal.load_asset("/Game/Art/Fishing/" + name).static_materials:
            base = slot.material_interface.get_base_material()
            had = MEL.has_material_usage(base, use)
            if not had:
                MEL.set_material_usage(base, use)
                EAL.save_loaded_asset(base, False)
            say("%s: %s of %s, for instances %s -> %s" % (name, slot.material_interface.get_name(), base.get_path_name(), had, MEL.has_material_usage(base, use)))


def actors():
    return unreal.get_editor_subsystem(unreal.EditorActorSubsystem)


class Camera:
    def __init__(self, world, out):
        self.world, self.out = world, out
        self.cap = actors().spawn_actor_from_class(unreal.SceneCapture2D, V(0, 0, 0))
        c = self.c = self.cap.capture_component2d
        c.capture_source, c.capture_every_frame, c.capture_on_movement = unreal.SceneCaptureSource.SCS_FINAL_COLOR_LDR, False, False
        c.set_editor_property("always_persist_rendering_state", True)
        self.rt = c.texture_target = RL.create_render_target2d(world, 1440, 800, unreal.TextureRenderTargetFormat.RTF_RGBA8_SRGB)

    def shoot(self, name, eye, to, fov):
        self.cap.set_actor_location_and_rotation(V(*eye), M.find_look_at_rotation(V(*eye), V(*to)), False, False)
        self.c.fov_angle = fov
        for _ in range(6):
            self.c.capture_scene()
        unreal.AutomationLibrary.finish_loading_before_screenshot()
        for _ in range(8):
            self.c.capture_scene()
        RL.export_render_target(self.world, self.rt, self.out, name + ".png")
        say("picture " + name)


def ground_at(world, x, y, ignore=()):
    h = unreal.SystemLibrary.line_trace_single(world, V(x, y, 1500), V(x, y, -200), unreal.TraceTypeQuery.TRACE_TYPE_QUERY1, False, list(ignore), unreal.DrawDebugTrace.NONE, True)
    return h.to_tuple()[4].z if h else None


def where(world):
    huts = []
    for a in actors().get_all_level_actors():
        for c in a.get_components_by_class(unreal.StaticMeshComponent):
            if c.static_mesh and c.static_mesh.get_name().startswith("SM_Fish_"):
                p = c.get_world_location()
                say("%s %s at %.0f %.0f %.0f yaw %.0f" % (a.get_actor_label(), c.static_mesh.get_name(), p.x, p.y, p.z, c.get_world_rotation().yaw))
                if "Shack" in c.static_mesh.get_name():
                    huts.append((a, p))
    cam = Camera(world, opt["out"])
    for i, (hut, p) in enumerate(huts):
        cam.shoot("where_top_%d" % i, (p.x, p.y - 1, p.z + 1900), (p.x, p.y, p.z), 60)            # up in the picture = +Y or -Y: see the numbers
        cam.shoot("where_a_%d" % i, (p.x + 900, p.y + 900, p.z + 450), (p.x, p.y, p.z + 80), 75)
        cam.shoot("where_b_%d" % i, (p.x - 900, p.y - 900, p.z + 450), (p.x, p.y, p.z + 80), 75)
        for a in actors().get_all_level_actors():
            o, e = a.get_actor_bounds(True)
            if 0 < max(e.x, e.y) < 1200 and abs(o.x - p.x) < 900 + e.x and abs(o.y - p.y) < 900 + e.y and a != hut:
                say("near: %s (%s) %.0f %.0f %.0f half %.0f %.0f %.0f" % (a.get_actor_label(), a.get_class().get_name(), o.x, o.y, o.z, e.x, e.y, e.z))
        for dy in range(-700, 701, 140):
            say("ground y%+d: %s" % (dy, " ".join("%4.0f" % (ground_at(world, p.x + dx, p.y + dy) or -999) for dx in range(-700, 701, 140))))


def put(world):
    for a in actors().get_all_level_actors():
        if isinstance(a, unreal.FishBasketRack):
            actors().destroy_actor(a)
    rack = actors().spawn_actor_from_class(unreal.FishBasketRack, V(*PLACE[:3]), R(yaw=PLACE[3]))
    rack.set_actor_label("WorkFish_BasketRack")
    rack.set_folder_path("WorkZones/Fishing")
    return rack


def filled(where, yaw, fish):
    """A basket on the ground with its first fish in it, each where ACaveOddity::ShowInside lays it (FishBasketFish.h)"""
    def add(mesh, tm):
        a = actors().spawn_actor_from_class(unreal.StaticMeshActor, tm.translation)
        a.static_mesh_component.set_mobility(unreal.ComponentMobility.MOVABLE)
        a.static_mesh_component.set_static_mesh(mesh)
        a.set_actor_transform(tm, False, True)
    basket = unreal.Transform(V(*where), R(yaw=yaw), V(1, 1, 1))
    add(unreal.load_asset(DEST + "/SM_Goods_FishBasket"), basket)
    text = open(opt.get("header", ROOT + "Source/RocketYard/WorkStations/FishBasketFish.h")).read()
    long = float(re.search(r"FishLong = ([0-9.]+)f", text).group(1))
    for i, (p, q) in enumerate(re.findall(r"FVector3f\((.*?)\), FQuat4f\((.*?)\)", text)[:fish]):
        p, q = ([float(x.rstrip("f")) for x in v.split(", ")] for v in (p, q))
        mesh = unreal.load_asset("/Game/Art/Fishing/SM_Fish_" + ("Mackerel" if i % 3 == 1 else "Snapper"))
        box = mesh.get_bounding_box()
        size = long / max((box.max - box.min).to_tuple())
        turn = unreal.Quat(*q)
        off = turn.rotate_vector((box.max + box.min) * 0.5 * size)
        add(mesh, unreal.Transform(V(*p) - off, turn.rotator(), V(size, size, size)).multiply(basket))


def look(world):
    rack = put(world)
    a = math.radians(PLACE[3])

    def at(x, y, z):
        """From the stand's own axes into the world"""
        return (PLACE[0] + x * math.cos(a) - y * math.sin(a), PLACE[1] + x * math.sin(a) + y * math.cos(a), PLACE[2] + z)
    filled(at(-150, 75, 0), PLACE[3] + 70, 14)
    filled(at(150, 80, 0), PLACE[3] + 110, 5)
    cam = Camera(world, opt["out"])
    cam.shoot("filled", at(-190, 190, 120), at(-150, 75, 15), 60)
    cam.shoot("stand", at(-70, 330, 165), at(0, 0, 60), 65)
    cam.shoot("stand_side", at(300, 160, 150), at(0, 0, 55), 60)
    cam.shoot("stand_far", at(-500, 900, 260), at(0, 0, 60), 75)
    cam.shoot("stand_back", at(260, -420, 190), at(0, 0, 60), 75)
    cam.shoot("stand_top", at(0, 5, 900), at(0, 0, 0), 60)
    for u in (-86, 0, 86):                                                             # the world answers traces only after it has been drawn
        say("ground under it: %s" % " ".join("%.1f" % ((ground_at(world, *at(u, v, 0)[:2], [rack]) or -999) - PLACE[2]) for v in (-30, 0, 30)))
    o, e = rack.get_actor_bounds(True)
    for b in actors().get_all_level_actors():
        q, f = b.get_actor_bounds(True)
        if b != rack and 0 < max(f.x, f.y) < 1500 and all(abs(getattr(o, k) - getattr(q, k)) < getattr(e, k) + getattr(f, k) for k in "xyz"):
            say("its box touches the box of %s" % b.get_actor_label())


def main():
    want = sys.argv[1:]
    if "import" in want:
        do_import()
        do_fish()
    if not {"where", "look", "map"} & set(want):
        return
    unreal.EditorLoadingAndSavingUtils.load_map(MAP)
    world = unreal.get_editor_subsystem(unreal.UnrealEditorSubsystem).get_editor_world()
    if "where" in want:
        where(world)
    if "look" in want:
        look(world)
    if "map" in want:
        put(world)
        say("saved %s" % unreal.EditorLoadingAndSavingUtils.save_map(world, MAP))


main()
