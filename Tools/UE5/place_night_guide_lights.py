"""
F2-12: night guide lanterns on the pier, the bridge, the boats and the rocket site.

No light components are added: every lantern is a static mesh whose glass uses M_NightGuide_Glow (unlit, strong
emissive), so it reads as a light at night and costs nothing per frame.
  SM_NightGuide_LanternPost  2.6 m post with a lantern on an arm (pier, boat decks, guard ship pier, rocket site),
                             from Tools/Blender/build_night_guide_lantern.py
  SM_MineTimber_Lamp         small hanging lantern already in the game (inside the bridge cage), glass overridden

Every lantern is put on whatever is really under (or above) it with a line trace, and the script logs what it hit,
so a lantern never floats. Re-running it is safe: earlier NightGuide_* actors are removed first.

Run as a commandlet:
  UnrealEditor-Cmd.exe RocketYard.uproject -run=pythonscript -script=Tools/UE5/place_night_guide_lights.py
"""

import math

import unreal

MAP = "/Game/Maps/Main/Map_Island_Main"
POST = "/Game/Art/Lighting/SM_NightGuide_LanternPost"
GLOW = "/Game/Art/Lighting/M_NightGuide_Glow"
GLOW_COLOR = unreal.LinearColor(1.0, 0.62, 0.26, 1.0)
GLOW_STRENGTH = 25.0
HANG = "/Game/Art/MineElevator/SM_MineTimber_Lamp"
FOLDER = "Lighting/NightGuide"
V = unreal.Vector


def log(msg):
    unreal.log_warning("VV [NIGHTGUIDE] " + msg)


def import_post():
    t = unreal.AssetImportTask()
    t.filename = unreal.Paths.project_content_dir() + "Art/Lighting/SM_NightGuide_LanternPost.fbx"
    t.destination_path = "/Game/Art/Lighting"
    t.destination_name = "SM_NightGuide_LanternPost"
    t.replace_existing = True
    t.automated = True
    t.save = True
    o = unreal.FbxImportUI()
    o.import_mesh = True
    o.import_materials = False
    o.import_textures = False
    o.import_as_skeletal = False
    o.static_mesh_import_data.combine_meshes = True
    o.static_mesh_import_data.auto_generate_collision = True
    t.options = o
    unreal.AssetToolsHelpers.get_asset_tools().import_asset_tasks([t])


def glow_material():
    if unreal.EditorAssetLibrary.does_asset_exist(GLOW):
        return unreal.EditorAssetLibrary.load_asset(GLOW)  # to change the glow, delete it and run again
    mel = unreal.MaterialEditingLibrary
    m = unreal.AssetToolsHelpers.get_asset_tools().create_asset("M_NightGuide_Glow", "/Game/Art/Lighting", unreal.Material,
                                                                unreal.MaterialFactoryNew())
    m.set_editor_property("shading_model", unreal.MaterialShadingModel.MSM_UNLIT)
    col = mel.create_material_expression(m, unreal.MaterialExpressionConstant3Vector, -500, 0)
    col.set_editor_property("constant", GLOW_COLOR)
    k = mel.create_material_expression(m, unreal.MaterialExpressionConstant, -500, 150)
    k.set_editor_property("r", GLOW_STRENGTH)
    mul = mel.create_material_expression(m, unreal.MaterialExpressionMultiply, -250, 50)
    mel.connect_material_expressions(col, "", mul, "A")
    mel.connect_material_expressions(k, "", mul, "B")
    mel.connect_material_property(mul, "", unreal.MaterialProperty.MP_EMISSIVE_COLOR)
    mel.recompile_material(m)
    unreal.EditorAssetLibrary.save_asset(GLOW, only_if_is_dirty=False)
    return m


# Importing in the same run leaves some meshes out of the world's line traces, so the mesh is only imported when it
# is missing (delete it to import a new FBX) and the map is placed in a run of its own.
if not unreal.EditorAssetLibrary.does_asset_exist(POST):
    import_post()
glow = glow_material()
_post = unreal.EditorAssetLibrary.load_asset(POST)
_by_slot = {"Wood": "/Game/Art/DormIsland/Materials/M_Dorm_WoodWorn", "Metal": "/Game/Art/DormIsland/Materials/M_Dorm_RustyIron"}
for i, slot in enumerate(_post.static_materials):
    name = str(slot.material_slot_name)
    _post.set_material(i, glow if name.startswith("Glow") else unreal.EditorAssetLibrary.load_asset(_by_slot.get(name.split("_")[0], _by_slot["Metal"])))
unreal.EditorAssetLibrary.save_asset(POST, only_if_is_dirty=False)
log("post slots: %s" % [(str(s.material_slot_name), s.material_interface.get_name()) for s in _post.static_materials])

unreal.EditorLoadingAndSavingUtils.load_map(MAP)
sub = unreal.get_editor_subsystem(unreal.EditorActorSubsystem)
world = unreal.get_editor_subsystem(unreal.UnrealEditorSubsystem).get_editor_world()
post_mesh = unreal.EditorAssetLibrary.load_asset(POST)
hang_mesh = unreal.EditorAssetLibrary.load_asset(HANG)

for a in sub.get_all_level_actors():
    if a.get_actor_label().startswith("NightGuide_"):
        sub.destroy_actor(a)

by_label = {a.get_actor_label(): a for a in sub.get_all_level_actors()}
placed = []


def trace(start, end):
    hit = unreal.SystemLibrary.line_trace_single(world, start, end, unreal.TraceTypeQuery.TRACE_TYPE_QUERY1, False, placed,
                                                 unreal.DrawDebugTrace.NONE, True)
    if isinstance(hit, tuple):
        hit = hit[0] if hit and hit[0] else None
    if not hit:
        return None, None
    t = hit.to_tuple()
    return t[4], (t[9].get_actor_label() if t[9] else "?")


def spawn(label, mesh, loc, yaw, collide):
    a = sub.spawn_actor_from_class(unreal.StaticMeshActor, loc, unreal.Rotator(0.0, 0.0, yaw))
    a.set_actor_label("NightGuide_" + label)
    a.set_folder_path(FOLDER)
    c = a.static_mesh_component
    c.set_editor_property("mobility", unreal.ComponentMobility.STATIC)
    c.set_static_mesh(mesh)
    c.set_editor_property("cast_shadow", False)
    if not collide:
        c.set_collision_profile_name("NoCollision")
    if mesh == hang_mesh:
        c.set_editor_property("override_materials", [None, glow])  # slot 1 is the lantern glass
    placed.append(a)
    return a


def post_on_ground(label, x, y, yaw, top=1400.0, bottom=-300.0, only=None):
    """A lantern post standing on what is under (x, y). `only`: a label prefix the hit must have."""
    p, what = trace(V(x, y, top), V(x, y, bottom))
    if p is None or (only and not what.startswith(only)):
        log("skipped %s: under it is %s" % (label, what))
        return None
    if p.z > top - 2.0:
        log("skipped %s: the trace started inside %s" % (label, what))
        return None
    spawn(label, post_mesh, p, yaw, True)
    log("%s on %s at (%.0f, %.0f, %.0f)" % (label, what, p.x, p.y, p.z))
    return p


def hang_under(label, x, y, z_from, z_to):
    """A hanging lantern under whatever is above (x, y) between z_from and z_to."""
    p, what = trace(V(x, y, z_from), V(x, y, z_to))
    if p is None:
        log("skipped %s: nothing above" % label)
        return None
    spawn(label, hang_mesh, p - V(0, 0, 1.0), 0.0, False)
    log("%s hangs from %s at z %.0f" % (label, what, p.z))
    return p


# 1) the night-boat pier: posts every ~5 m, alternating sides, the lantern arm over the deck
PIER_Y_SOUTH, PIER_Y_NORTH = -15075.0, -14724.0
x, i = 15600.0, 0
while x < 23600.0:
    south = i % 2 == 0
    post_on_ground("Pier_%02d" % (i + 1), x, PIER_Y_SOUTH if south else PIER_Y_NORTH, 90.0 if south else -90.0,
                   top=600.0, only="Dorm_Pier")
    x += 520.0
    i += 1

# 2) the guard ship's pier, both sides at the land end and the ship end
for j, (px, py, yaw) in enumerate([(2470, -6980, 90), (2470, -6620, -90), (3430, -6980, 90), (3430, -6620, -90)]):
    post_on_ground("GuardPier_%d" % (j + 1), px, py, yaw, top=600.0, only="MapV2_GuardShip_Pier")


# 3) boats: posts on the deck at the bow and the stern (and mid-ship on the guard ship), found along the hull's long axis
def deck_posts(boat_label, name, fractions, top=1500.0):
    boat = by_label.get(boat_label)
    if not boat:
        log("no boat %s" % boat_label)
        return
    box = boat.static_mesh_component.static_mesh.get_bounding_box()
    sx, sy = box.max.x - box.min.x, box.max.y - box.min.y
    along_x = sx >= sy
    cx, cy = (box.max.x + box.min.x) / 2, (box.max.y + box.min.y) / 2
    length = sx if along_x else sy
    xf = boat.get_actor_transform()
    yaw = boat.get_actor_rotation().yaw
    for k, f in enumerate(fractions):
        local = V(cx + f * length, cy, 0) if along_x else V(cx, cy + f * length, 0)
        w = unreal.MathLibrary.transform_location(xf, local)
        post_on_ground("%s_%d" % (name, k + 1), w.x, w.y, yaw + (90.0 if along_x else 0.0), top=top, bottom=0.0,
                       only=boat_label)


deck_posts("Dorm_Boat_Antique_CoveNE", "BoatAntique", [-0.30, 0.30])
deck_posts("Dorm_Boat_Rich_Docked", "BoatRich", [-0.30, 0.30])
deck_posts("Dorm_Boat_Weed_CoveSE", "BoatWeed", [-0.30, 0.30])
# from below the wheelhouse roof, so the posts stand on the open main deck
deck_posts("GuardShip", "GuardShip", [-0.40, 0.12, 0.30], top=800.0)

# 4) the bridge: hanging lanterns in the cage sections that have no light of their own (2, 5 and 7 have one)
for n in (1, 3, 4, 6, 8):
    cage = by_label.get("Dorm_BridgeCage_%02d" % n)
    if cage:
        c = cage.get_actor_location()
        hang_under("Bridge_%d" % n, c.x, c.y, c.z + 120.0, c.z + 400.0)

# 5) the rocket site is underground: trace from just above its floor, not from the sky (that hits the cave roof)
pad = by_label.get("RocketSilo_LaunchPadBase")
if pad:
    o = pad.get_actor_location()
    for k, (dx, dy) in enumerate([(-420, -420), (420, -420), (-420, 420), (420, 420)]):
        post_on_ground("RocketPad_%d" % (k + 1), o.x + dx, o.y + dy, math.degrees(math.atan2(-dy, -dx)), top=o.z + 150, bottom=o.z - 300)
for k, (px, py) in enumerate([(-420, 7700), (-420, 8300), (-420, 8900), (-420, 9500)]):
    post_on_ground("RocketPath_%d" % (k + 1), px, py, 0.0, top=330.0, bottom=-300.0)

lights = sum(len(a.get_components_by_class(unreal.LightComponent)) for a in sub.get_all_level_actors())
log("placed %d lanterns; light components on the map: %d" % (len(placed), lights))
unreal.EditorLoadingAndSavingUtils.save_current_level()
log("map saved")
