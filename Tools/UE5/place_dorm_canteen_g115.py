"""
G-115: the dorm's canteen, where the kitchen was. The game mode spawns it (ADormCanteen::Spot), it is not in the map.

  import          (only=SM_DormCanteen: the hut and its textures) textures, materials and meshes from SourceArt/Art/DormIsland/Canteen (made by Tools/Blender/build_dorm_canteen_g115.py)
  table           DT_Canteen from Content/Data/DT_Canteen.csv; needs the compiled RYCanteenRow, and the meshes for its Mesh columns
  map             takes the kitchen and its two lights out of the map and the plants out from under the hut, then saves the map
  look out=C:/..  the same without saving, the ground under the hut, and pictures by day and by night
  shine           only sets how bright the inside and the goods are (inside=, self=)

  UnrealEditor-Cmd.exe RocketYard.uproject -run=pythonscript -AllowCommandletRendering -script="Tools/UE5/place_dorm_canteen_g115.py import table"
"""
import csv
import os
import sys
import traceback

import unreal

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import import_roadside_g36 as g36  # noqa: E402

V, R, M, RL = unreal.Vector, unreal.Rotator, unreal.MathLibrary, unreal.RenderingLibrary
EAL, MEL = unreal.EditorAssetLibrary, unreal.MaterialEditingLibrary
opt = dict(a.split("=", 1) for a in sys.argv[1:] if "=" in a)
DEST = "/Game/Art/DormIsland/Canteen"
CSV = g36.ROOT + "Content/Data/DT_Canteen.csv"
SPOT = tuple(float(x) for x in opt.get("spot", "10640,-17400,441").split(","))      # ADormCanteen::Spot
FLOOR = (-115, 225, 205)                                                           # back, front and half the width of what stands on the ground, cm
INSIDE, SELF = float(opt.get("inside", 0.65)), float(opt.get("self", 0.34))                # how much of its colour the inside and the goods send out themselves
KITCHEN = ("G27_Light_KitchenBulb", "G27_Light_GrillCoals")
GOODS = ("Samsun", "Maltepe", "RoketGold", "Mentol", "Kola", "Gazoz", "Enerji", "Rulo", "Cigarette")

g36.SRC, g36.DEST, g36.MATS, g36.TEXS, g36.SETS = g36.ROOT + "SourceArt/Art/DormIsland/Canteen/", DEST, DEST, DEST, ()
g36.MESHES = {"SM_DormCanteen": (DEST, ((1.0, 1.0), (0.5, 0.40), (0.2, 0.16)), None), "SM_DormCanteen_Stock": (DEST, ((0.6, 1.0), (0.3, 0.35), (0.1, 0.15)), None)}
g36.MESHES.update({"SM_Canteen_" + k: (DEST, ((1.0, 1.0), (0.5, 0.045), (0.2, 0.018)), None) for k in GOODS})
g36.OTHER = {"M_Canteen": DEST + "/MI_Canteen", "M_Canteen_Inside": DEST + "/MI_Canteen_Inside", "M_Canteen_Glow": DEST + "/M_Canteen_Glow", "M_CanteenGoods": DEST + "/MI_Canteen_Goods"}


def say(m):
    unreal.log_warning("VV " + m)


class InPlace:
    """The canteen's class holds the meshes: they are written over and never deleted (deleting them stops the editor)"""

    def __getattr__(self, name):
        return (lambda path: True) if name == "delete_asset" else getattr(unreal.EditorAssetLibrary, name)


# -- assets ----------------------------------------------------------------------------------------------------------
def materials(t):
    # what is lit by the bulb behind the window; no light in the level does it. Custom data of the primitive: 0 = how far the product is
    # lifted (somebody points at it), 1 = it is on the shelf
    g = g36.Graph("M_Canteen_Lit")
    bc, n, orm = g.tex("BC", t["BC"], "COLOR"), g.tex("N", t["N"], "NORMAL"), g.tex("ORM", t["ORM"], "MASKS")
    lifted = g.node("ScalarParameter", parameter_name="Lifted", default_value=0.0, use_custom_primitive_data=True, primitive_data_index=0)
    shelf = g.node("ScalarParameter", parameter_name="OnShelf", default_value=0.0, use_custom_primitive_data=True, primitive_data_index=1)
    number = lambda name, v: g.node("ScalarParameter", parameter_name=name, default_value=v)
    mul = lambda a, b, pin="": g.node("Multiply", ("A", a, pin), ("B", b, ""))
    warm = g.node("VectorParameter", parameter_name="Warm", default_value=unreal.LinearColor(1.0, 0.84, 0.62, 1.0))
    own = mul(g.node("Add", ("A", shelf, ""), ("B", number("Always", 0.0), "")), number("SelfLight", 0.16))
    light = g.node("Add", ("A", own, ""), ("B", mul(lifted, number("LiftedLight", 0.35)), ""))
    rim = mul(mul(g.node("Fresnel", exponent=2.5, base_reflect_fraction=0.03), lifted), g.node("VectorParameter", parameter_name="Rim", default_value=unreal.LinearColor(2.2, 1.5, 0.55, 1.0)))
    g.out(bc, "BASE_COLOR", "RGB")
    g.out(n, "NORMAL", "RGB")
    g.out(orm, "AMBIENT_OCCLUSION", "R")
    g.out(orm, "ROUGHNESS", "G")
    g.out(orm, "METALLIC", "B")
    g.out(g.node("Add", ("A", g.node("Multiply", ("A", mul(bc, warm, "RGB"), ""), ("B", light, "")), ""), ("B", rim, "")), "EMISSIVE_COLOR")
    g.save()

    g = g36.Graph("M_Canteen_Glow")
    c = g.node("VectorParameter", parameter_name="Colour", default_value=unreal.LinearColor(1.0, 0.50, 0.13, 1.0))
    g.out(c, "BASE_COLOR")
    g.out(g.node("Constant", r=0.5), "ROUGHNESS")
    g.out(g.node("Multiply", ("A", c, ""), ("B", g.node("ScalarParameter", parameter_name="Glow", default_value=float(opt.get("glow", 1.8))), "")), "EMISSIVE_COLOR")
    g.save()


def do_import():
    g36.EAL = InPlace()
    hut = opt.get("only") == "SM_DormCanteen"                                      # only the hut was made again: the goods stay as they are
    tex = {n: {k: unreal.load_asset("%s/T_%s_%s" % (DEST, n, k)) if hut and n != "Canteen" else g36.texture("T_%s_%s" % (n, k)) for k in ("BC", "N", "ORM")} for n in ("Canteen", "CanteenGoods")}

    # The class holds the meshes and they hold their materials: emptying a material that is there stops the editor. To make them anew
    # delete the two M_Canteen_*.uasset files first.
    if not EAL.does_asset_exist(DEST + "/M_Canteen_Lit"):
        materials(tex["CanteenGoods"])
    lit = unreal.load_asset(DEST + "/M_Canteen_Lit")
    g36.instance("MI_Canteen", unreal.load_asset(g36.DORM + "M_Dorm_Baked"), tex["Canteen"])
    g36.instance("MI_Canteen_Inside", lit, tex["Canteen"], {"Always": 1.0, "SelfLight": INSIDE})
    g36.instance("MI_Canteen_Goods", lit, tex["CanteenGoods"], {"SelfLight": SELF})
    g36.do_import(opt["only"].split(",") if opt.get("only") else list(g36.MESHES))


def shine(save):
    for name, v in (("MI_Canteen_Inside", INSIDE), ("MI_Canteen_Goods", SELF)):
        mi = unreal.load_asset(DEST + "/" + name)
        MEL.set_material_instance_scalar_parameter_value(mi, "SelfLight", v)
        MEL.update_material_instance(mi)
        if save:
            say("%s SelfLight %.2f, saved %s" % (name, v, EAL.save_loaded_asset(mi, False)))


def do_table():
    path, lib = "/Game/Data/DT_Canteen", unreal.DataTableFunctionLibrary
    table = unreal.load_asset(path) if EAL.does_asset_exist(path) else None
    if not table:
        f = unreal.DataTableFactory()
        f.struct = unreal.load_object(None, "/Script/RocketYard.RYCanteenRow")
        table = unreal.AssetToolsHelpers.get_asset_tools().create_asset("DT_Canteen", "/Game/Data", unreal.DataTable, f)
    ok = lib.fill_data_table_from_csv_file(table, CSV)
    EAL.save_loaded_asset(table, False)
    say("DT_Canteen ok=%s rows %s" % (ok, [str(n) for n in lib.get_data_table_row_names(table)]))
    for column in ("DisplayName", "Price", "Kind", "Uses", "Energy", "BoostSeconds", "Mesh", "HandMesh", "GripHeight", "Place"):
        say("  %s %s" % (column, [str(v) for v in lib.get_data_table_column_as_string(table, column)]))


# -- map -------------------------------------------------------------------------------------------------------------
def plants(world):
    """{component: (mesh, where its plants stand)} of all the foliage of the map; without the empty ones"""
    out = {}
    for a in unreal.GameplayStatics.get_all_actors_of_class(world, unreal.InstancedFoliageActor):
        for c in a.get_components_by_class(unreal.InstancedStaticMeshComponent):
            if c.static_mesh and c.get_instance_count():
                out[c.get_path_name()] = (c.static_mesh, [c.get_instance_transform(i, True) for i in range(c.get_instance_count())])
    return out


def foliage_types(mesh):
    for d in unreal.AssetRegistryHelpers.get_asset_registry().get_assets_by_class(unreal.TopLevelAssetPath("/Script/Foliage", "FoliageType_InstancedStaticMesh"), True):
        d.get_asset()
    return [f for f in unreal.ObjectIterator(unreal.FoliageType_InstancedStaticMesh) if f.get_editor_property("mesh") == mesh and not f.get_name().startswith("Default__")]


def under(t, more=35.0):
    p = t.translation
    return FLOOR[0] - more < p.x - SPOT[0] < FLOOR[1] + more and abs(p.y - SPOT[1]) < FLOOR[2] + more and abs(p.z - SPOT[2]) < 300


def change_map(world):
    sub = unreal.get_editor_subsystem(unreal.EditorActorSubsystem)
    gone = [a for a in sub.get_all_level_actors() if a.get_actor_label() in KITCHEN or (a.get_actor_label().startswith("G27_") and "Dorm_Kitchen_" in a.get_actor_label())]
    say("kitchen, taken out (%d): %s" % (len(gone), ", ".join(sorted(a.get_actor_label() for a in gone))))
    for a in gone:
        sub.destroy_actor(a)
    before, out = plants(world), 0
    for mesh in {mesh for mesh, spots in before.values() if any(under(t) for t in spots)}:
        for kind in foliage_types(mesh):                                           # several types can have the same mesh, each with a component of its own
            had = {k: v for k, v in plants(world).items() if v[0] == mesh}
            unreal.InstancedFoliageActor.remove_all_instances(world, kind)
            left = plants(world)
            its = [t for k, (_, spots) in had.items() if k not in left for t in spots]
            keep = [t for t in its if not under(t)]
            if keep:
                unreal.InstancedFoliageActor.add_instances(world, kind, keep)
            out += len(its) - len(keep)
    count = lambda all_: sum(len(spots) for _, spots in all_.values())
    now = plants(world)
    if count(now) != count(before) - out or any(under(t) for _, spots in now.values() for t in spots):
        raise RuntimeError("the plants do not add up (%d before, %d taken out, %d now), nothing is saved" % (count(before), out, count(now)))
    say("%d plants out from under the hut" % out)
    return len(gone)


# -- pictures --------------------------------------------------------------------------------------------------------
def ground(world, name, x0, x1, half, ignore):
    zs = {}
    for i in range(7):
        for j in range(-3, 4):
            x, y = SPOT[0] + x0 + (x1 - x0) * i / 6, SPOT[1] + half * j / 3
            h = unreal.SystemLibrary.line_trace_single(world, V(x, y, 760), V(x, y, 0), unreal.TraceTypeQuery.TRACE_TYPE_QUERY1, False, ignore, unreal.DrawDebugTrace.NONE, True)
            if h:
                zs[(round(x), round(y))] = (h.to_tuple()[4].z, h.to_tuple()[9].get_actor_label() if h.to_tuple()[9] else "?")
    z = [v[0] for v in zs.values()]
    say("%s: ground %.1f..%.1f (%d points) on %s; the hut stands at %.0f" % (name, min(z), max(z), len(z), sorted({v[1] for v in zs.values()}), SPOT[2]) if z else name + ": NO GROUND FOUND")


def look(world, out):
    A = unreal.get_editor_subsystem(unreal.EditorActorSubsystem)
    change_map(world)
    hut = A.spawn_actor_from_class(unreal.load_class(None, "/Script/RocketYard.DormCanteen"), V(*SPOT), R())
    parts = {c.get_name(): c for c in hut.get_components_by_class(unreal.StaticMeshComponent)}
    rows = list(csv.DictReader(open(CSV, encoding="utf-8-sig")))
    lift = int(opt.get("lift", -1))
    for i, row in enumerate(rows):                                                 # BeginPlay does it in the game
        c = parts["Product_%d" % i]
        c.set_static_mesh(unreal.load_asset(DEST + "/SM_Canteen_" + row["Name"]))
        x, y, z = (float(p.split("=")[1]) for p in row["Place"].strip("()").split(","))
        c.set_relative_location(V(x + (5 if i == lift else 0), y, z + (2.5 if i == lift else 0)), False, False)
        c.set_custom_primitive_data_float(0, 1.0 if i == lift else 0.0)
        c.set_custom_primitive_data_float(1, 1.0)
    parts["Stock"].set_custom_primitive_data_float(1, 1.0)
    for a in A.get_all_level_actors():                                             # does anything else stand in it?
        o, e = a.get_actor_bounds(True)
        p, q = hut.get_actor_bounds(True)
        if a != hut and max(e.x, e.y) < 1500 and e.x > 0 and all(abs(getattr(o, k) - getattr(p, k)) < getattr(e, k) + getattr(q, k) for k in "xyz"):
            say("the hut's box touches the box of %s" % a.get_actor_label())
    shine(False)
    fill = A.spawn_actor_from_class(unreal.DirectionalLight, V(*SPOT), R(pitch=-25, yaw=165))    # without a window the sky hardly lights anything; only for the pictures
    fill.set_actor_label("OnlyForThePictures")
    fill.light_component.set_mobility(unreal.ComponentMobility.MOVABLE)
    fill.light_component.set_cast_shadows(False)
    fill.light_component.set_editor_property("atmosphere_sun_light", False)
    cap = A.spawn_actor_from_class(unreal.SceneCapture2D, V(0, 0, 0))
    c = cap.capture_component2d
    c.capture_source, c.capture_every_frame, c.capture_on_movement = unreal.SceneCaptureSource.SCS_FINAL_COLOR_LDR, False, False
    c.set_editor_property("always_persist_rendering_state", True)
    rt = RL.create_render_target2d(world, 1440, 800, unreal.TextureRenderTargetFormat.RTF_RGBA8_SRGB)
    c.texture_target = rt
    x, y, z = SPOT
    eye = z + 172
    shots = (("whole", (x + 760, y - 330, eye), (x + 60, y, z + 165), 60), ("customer", (x + 178, y + 6, eye), (x + 60, y, z + 145), 90), ("front", (x + 420, y - 150, eye), (x + 60, y, z + 165), 80), ("goods", (x + 150, y + 30, eye - 12), (x + 60, y + 15, z + 140), 60),
             ("yard", (x + 640, y + 1500, eye + 15), (x, y, z + 150), 75), ("side", (x + 260, y + 520, eye), (x + 20, y, z + 120), 75), ("back", (x - 480, y - 420, eye + 30), (x, y, z + 120), 75),
             ("step", (x + 420, y + 260, z + 90), (x + 160, y, z + 20), 65), ("top", (x + 60, y + 250, z + 2300), (x + 61, y + 250, 0), 75), ("old_kitchen", (x + 420, y + 100, eye + 60), (x - 60, y + 800, z), 90))
    only = opt.get("shots", "").split(",") if opt.get("shots") else None
    for name, at, to, fov, night in [s + (n,) for n in (False, True) for s in shots]:
        if only and name not in only:
            continue
        for a in A.get_all_level_actors():                                         # as IslandAtmosphereController has them in the morning and at night
            if a == fill:
                a.light_component.set_intensity(0.0 if night else float(opt.get("fill", 1.1)))
            elif isinstance(a, unreal.DirectionalLight):
                moon = a.actor_has_tag("MoonLight")
                a.light_component.set_intensity((1.55 if moon else 0.0) if night else (0.0 if moon else 3.8))
                a.set_actor_rotation((R(pitch=-44, yaw=130) if moon else R(pitch=16, yaw=25)) if night else R(pitch=-40, yaw=-100), False)
            if isinstance(a, unreal.SkyLight):
                a.light_component.set_intensity(0.26 if night else 0.9)
                a.light_component.recapture_sky()
        cap.set_actor_location_and_rotation(V(*at), M.find_look_at_rotation(V(*at), V(*to)), False, False)
        c.fov_angle = fov
        for _ in range(6):
            c.capture_scene()
        unreal.AutomationLibrary.finish_loading_before_screenshot()
        for _ in range(8):
            c.capture_scene()
        name += "_night" if night else ""
        RL.export_render_target(world, rt, out, name + ".png")
        say("picture " + name)
    ground(world, "under the hut", -105, 100, 150, [hut])                          # the world answers traces only after it has been drawn
    ground(world, "under the step", 100, 225, 137, [hut])


def main():
    modes = sys.argv[1:]
    if "shine" in modes:
        return shine(True)
    if "import" in modes or "table" in modes:
        for mode, work in (("import", do_import), ("table", do_table)):
            if mode in modes:
                try:
                    work()
                except Exception:                                                  # the table does not wait for the art
                    say("%s FAILED: %s" % (mode, traceback.format_exc()))
        return
    unreal.EditorLoadingAndSavingUtils.load_map(g36.MAP)
    world = unreal.get_editor_subsystem(unreal.UnrealEditorSubsystem).get_editor_world()
    if "map" in modes:
        change_map(world)
        say("saved %s" % unreal.EditorLoadingAndSavingUtils.save_map(world, g36.MAP))
    elif "look" in modes:
        look(world, opt["out"])


main()
