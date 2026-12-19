"""
G-09: the insides of the night ships.

  import [names]  meshes and textures from SourceArt/Art/Ships/Interior, the rich boat with its open rail
  collision       walkable decks for the six ships: simple boxes instead of one solid block
  check           loads the map, puts each ship at its berth in memory and walks a player from the pier to the trader; saves nothing
  map             the changes on Map_Island_Main, then SAVES the map

  UnrealEditor-Cmd.exe RocketYard.uproject -run=pythonscript -script="Tools/UE5/import_ship_interiors_g09.py import collision"
"""
import json
import math
import os
import sys

import unreal

SHIPS, DEST = "/Game/Art/Ships", "/Game/Art/Ships/Interior"
ROOT = unreal.SystemLibrary.get_project_directory()
SRC = ROOT + "SourceArt/Art/Ships/Interior/"
EAL, MEL = unreal.EditorAssetLibrary, unreal.MaterialEditingLibrary
TOOLS = unreal.AssetToolsHelpers.get_asset_tools()
PARENT = "/Game/Art/DormIsland/Materials/M_Dorm_Baked"
MAP = "/Game/Maps/Main/Map_Island_Main"
NUM = json.load(open(ROOT + "Tools/UE5/ship_interiors_g09.json", encoding="utf8"))

LOD_BIG, LOD_MID = ((1.0, 1.0), (0.45, 0.35), (0.15, 0.12)), ((1.0, 1.0), (0.45, 0.25), (0.15, 0.08))
# asset: (folder, keep the collision from the file, far versions, suggested max draw distance in cm for the component, 0 = always)
MESHES = {"SM_Ship_%s_Boarding" % n: (DEST, True, LOD_BIG, 15000) for n in ("Rich", "Weed", "Antique", "BlackMarket")}
MESHES["SM_Ship_BlackMarket_BoardingLeft"] = (DEST, True, LOD_BIG, 15000)
MESHES.update({"SM_Ship_Counter_" + n: (DEST, True, LOD_MID, 9000) for n in ("Mafia", "Stoner", "Drunkard", "BlackMarket")})
MESHES.update({"SM_Ship_%s_NightKit" % n: (DEST, False, LOD_BIG, 0) for n in ("Rich", "Weed", "Antique")})
MESHES["SM_Boat_StripClub_Gangplank"] = (SHIPS + "/Boat_StripClub", True, LOD_BIG, 15000)
MESHES["SM_Boat_Gangplank"] = ("/Game/Art/DormIsland", True, LOD_BIG, 15000)


def log(m):
    unreal.log_warning("VV [G09] " + m)


def task(filename, dest, name, options=None):
    t = unreal.AssetImportTask()
    t.filename, t.destination_path, t.destination_name = filename, dest, name
    t.replace_existing = t.automated = True
    t.save = False
    if options:
        t.options = options
    TOOLS.import_asset_tasks([t])
    a = unreal.load_asset(dest + "/" + name)
    if not a:
        log("FAILED %s" % name)
    return a


def mesh_task(filename, dest, name):
    o = unreal.FbxImportUI()
    o.import_mesh, o.import_textures, o.import_materials, o.import_as_skeletal = True, False, False, False
    d = o.static_mesh_import_data
    d.combine_meshes, d.generate_lightmap_u_vs, d.auto_generate_collision, d.one_convex_hull_per_ucx = True, False, True, True
    d.normal_import_method = unreal.FBXNormalImportMethod.FBXNIM_IMPORT_NORMALS
    d.vertex_color_import_option = unreal.VertexColorImportOption.REPLACE
    return task(filename, dest, name, o)


def instance(short):
    for s in ("BC", "N", "ORM"):
        n = "T_%s_%s" % (short, s)
        t = task(SRC + "Textures/%s.png" % n, DEST + "/Textures", n)
        if s != "BC":
            t.set_editor_property("compression_settings", unreal.TextureCompressionSettings.TC_NORMALMAP if s == "N" else unreal.TextureCompressionSettings.TC_MASKS)
            t.set_editor_property("srgb", False)
        EAL.save_asset(DEST + "/Textures/" + n, only_if_is_dirty=False)
    name, path = "MI_" + short, DEST + "/MI_" + short
    mi = unreal.load_asset(path) if EAL.does_asset_exist(path) else TOOLS.create_asset(name, DEST, unreal.MaterialInstanceConstant, unreal.MaterialInstanceConstantFactoryNew())
    MEL.set_material_instance_parent(mi, unreal.load_asset(PARENT))
    for s in ("BC", "N", "ORM"):
        MEL.set_material_instance_texture_parameter_value(mi, s, unreal.load_asset(DEST + "/Textures/T_%s_%s" % (short, s)))
    MEL.update_material_instance(mi)
    EAL.save_asset(path, only_if_is_dirty=False)
    return mi


def glow_material():
    """Colour and strength of each lamp are in the vertex colours; Glow is the common factor."""
    path = DEST + "/M_ShipGlow"
    if EAL.does_asset_exist(path):
        return unreal.load_asset(path)
    m = TOOLS.create_asset("M_ShipGlow", DEST, unreal.Material, unreal.MaterialFactoryNew())
    P = unreal.MaterialProperty
    vc = MEL.create_material_expression(m, unreal.MaterialExpressionVertexColor, -600, 0)
    g = MEL.create_material_expression(m, unreal.MaterialExpressionScalarParameter, -600, 250)
    g.set_editor_property("parameter_name", "Glow")
    g.set_editor_property("default_value", 6.0)
    mul = MEL.create_material_expression(m, unreal.MaterialExpressionMultiply, -300, 100)
    ro = MEL.create_material_expression(m, unreal.MaterialExpressionConstant, -300, 300)
    ro.set_editor_property("r", 0.35)
    MEL.connect_material_expressions(vc, "", mul, "A")
    MEL.connect_material_expressions(g, "", mul, "B")
    MEL.connect_material_property(mul, "", P.MP_EMISSIVE_COLOR)
    MEL.connect_material_property(vc, "", P.MP_BASE_COLOR)
    MEL.connect_material_property(ro, "", P.MP_ROUGHNESS)
    MEL.recompile_material(m)
    EAL.save_asset(path, only_if_is_dirty=False)
    return m


def subsystem():
    unreal.load_module("StaticMeshEditor")
    return unreal.get_editor_subsystem(unreal.StaticMeshEditorSubsystem) or unreal.new_object(unreal.StaticMeshEditorSubsystem)


def lods(sm, mesh, levels):
    opt = unreal.StaticMeshReductionOptions()
    opt.auto_compute_lod_screen_size = False
    opt.reduction_settings = [unreal.StaticMeshReductionSettings(p, s) for p, s in levels]
    sm.set_lods(mesh, opt)


def report(sm, mesh):
    b, agg = mesh.get_bounding_box(), mesh.get_editor_property("body_setup").get_editor_property("agg_geom")
    log("%s x %.1f..%.1f y %.1f..%.1f z %.1f..%.1f, tris %s, %d boxes %d convexes, slots %s" % (
        mesh.get_name(), b.min.x, b.max.x, b.min.y, b.max.y, b.min.z, b.max.z, [mesh.get_num_triangles(i) for i in range(sm.get_lod_count(mesh))],
        len(agg.get_editor_property("box_elems")), len(agg.get_editor_property("convex_elems")),
        [(str(m.material_slot_name), m.material_interface.get_name() if m.material_interface else None) for m in mesh.static_materials]))


def do_import(names):
    sm = subsystem()
    for n, (dest, col, levels, far) in MESHES.items():
        if names and not any(q in n for q in names):
            continue
        if not os.path.exists(SRC + n + ".fbx"):
            log("no file yet: " + n)
            continue
        mi = instance(n[3:])
        mesh = mesh_task(SRC + n + ".fbx", dest, n)
        for i, s in enumerate(mesh.static_materials):
            mesh.set_material(i, glow_material() if "Glow" in str(s.material_slot_name) else mi)
        lods(sm, mesh, levels)
        if col:
            mesh.get_editor_property("body_setup").set_editor_property("collision_trace_flag", unreal.CollisionTraceFlag.CTF_USE_DEFAULT)
        else:
            sm.remove_collisions(mesh)
        EAL.save_loaded_asset(mesh, only_if_is_dirty=False)
        report(sm, mesh)
    if not names or "Boat_Rich" in names:
        path = SHIPS + "/Boat_Rich/SM_Boat_Rich"
        old = unreal.load_asset(path)
        mat, b0 = old.get_material(0), old.get_bounding_box()
        mesh = mesh_task(SRC + "SM_Boat_Rich.fbx", SHIPS + "/Boat_Rich", "SM_Boat_Rich")
        mesh.set_material(0, mat)
        lods(sm, mesh, ((1.0, 1.0), (0.5, 0.5), (0.25, 0.25), (0.12, 0.1)))
        b1 = mesh.get_bounding_box()
        log("rich boat moved its bounds by %.2f cm" % max((b1.min - b0.min).length(), (b1.max - b0.max).length()))
        EAL.save_loaded_asset(mesh, only_if_is_dirty=False)
        do_collision(["Rich"])


# -- walkable decks ----------------------------------------------------------------------------------------------------
# All numbers in cm along the hull's axes WITH the actor's scale (the "frame" of the JSON); divided by the scale when written.
class Boxes:
    def __init__(self, scale):
        self.k, self.out = scale, []

    def add(self, c, size, yaw=0.0, pitch=0.0):
        e = unreal.KBoxElem()
        e.set_editor_property("center", unreal.Vector(*[v / self.k for v in c]))
        e.set_editor_property("rotation", unreal.Rotator(roll=0.0, pitch=pitch, yaw=yaw))
        for a, v in zip("xyz", size):
            e.set_editor_property(a, v / self.k)
        self.out.append(e)

    def box(self, x0, x1, y0, y1, z0, z1):
        self.add(((x0 + x1) / 2, (y0 + y1) / 2, (z0 + z1) / 2), (x1 - x0, y1 - y0, z1 - z0))

    def both(self, x0, x1, y0, y1, z0, z1):
        self.box(x0, x1, y0, y1, z0, z1)
        self.box(x0, x1, -y1, -y0, z0, z1)

    def floor(self, x0, x1, y0, y1, za, zb, thick=100.0):
        """A deck whose top runs from za at x0 to zb at x1"""
        p = math.atan2(zb - za, x1 - x0)
        n = (-math.sin(p), math.cos(p))
        self.add(((x0 + x1) / 2 - n[0] * thick / 2, (y0 + y1) / 2, (za + zb) / 2 - n[1] * thick / 2), ((x1 - x0) / math.cos(p) + 1, y1 - y0, thick), pitch=math.degrees(p))

    def wall(self, pts, z0, z1, gap=None, thick=14.0):
        """Straight pieces along pts (x, y); gap (x0, x1): left open"""
        for (xa, ya), (xb, yb) in zip(pts, pts[1:]):
            y = lambda x: ya + (yb - ya) * (x - xa) / (xb - xa) if xb != xa else ya
            runs = [(xa, xb)]
            if gap:
                runs = [(a, b) for a, b in ((xa, min(xb, gap[0])), (max(xa, gap[1]), xb)) if b - a > 1.0]
            for a, b in runs:
                p, q = (a, y(a)), (b, y(b) if a != b else yb)
                ln = math.hypot(q[0] - p[0], q[1] - p[1])
                self.add(((p[0] + q[0]) / 2, (p[1] + q[1]) / 2, (z0 + z1) / 2), (ln + 8, thick, z1 - z0), yaw=math.degrees(math.atan2(q[1] - p[1], q[0] - p[0])))

    def sides(self, pts, z0, z1, gap=None, thick=14.0):
        self.wall(pts, z0, z1, gap, thick)
        self.wall([(x, -y) for x, y in pts], z0, z1, gap, thick)


def outline(pts, x):
    for (xa, ya), (xb, yb) in zip(pts, pts[1:]):
        if xa <= x <= xb:
            return ya + (yb - ya) * (x - xa) / max(xb - xa, 1e-6)
    return pts[-1][1] if x > pts[-1][0] else pts[0][1]


def gap_of(ship):
    x = NUM["ships"][ship]["boarding_x_frame"]
    return x - 66.0, x + 66.0


def rich(b):
    b.floor(-745, -470, -200, 200, 178, 181, 120)          # bathing platform
    b.box(-690, -600, -175, 175, 180, 265)                 # its seat
    b.box(-470, -420, -225, 225, 60, 245)
    b.floor(-420, -196, -236, 236, 199, 197, 130)          # cockpit
    b.box(-200, -140, -190, 190, 60, 372)                  # console and windscreen
    b.box(-140, -48, -240, 240, 60, 194)
    b.box(-48, 187, -250, 250, 60, 146)                    # well
    b.box(185, 256, -245, 245, 60, 227)                    # bench step
    for x0, x1, w, za, zb in ((253, 400, 238, 279, 280), (400, 480, 214, 280, 282), (480, 560, 185, 282, 285), (560, 640, 145, 285, 288), (640, 700, 100, 288, 290)):
        b.floor(x0, x1, -w, w, za, zb, 160)
    side = [(-430, 238), (-200, 262), (40, 272), (190, 268), (258, 262)]
    b.sides(side, 100, 284, thick=22)
    b.sides([(95, 262), (258, 250), (330, 237), (400, 218), (480, 196), (560, 160), (640, 112), (700, 60)], 282, 342, gap_of("Rich"))
    b.box(696, 710, -65, 65, 282, 345)


def weed(b):
    rim = [(-600, 170), (-540, 194), (-440, 220), (-290, 243), (-100, 258), (60, 258), (210, 248), (310, 228), (410, 196), (510, 145), (610, 40)]
    b.floor(-620, -388, -190, 190, 165, 150, 120)
    b.box(-660, -585, -90, 90, 60, 240)
    for x0, x1, za, zb in ((-390, -150, 114, 110), (-150, 100, 110, 101.5), (100, 430, 101.5, 102)):
        b.floor(x0, x1, -outline(rim, (x0 + x1) / 2), outline(rim, (x0 + x1) / 2), za, zb, 80)
    b.floor(426, 600, -150, 150, 139, 148, 110)
    b.sides(rim, 60, 166, gap_of("Weed"))
    b.box(236, 264, -14, 14, 95, 540)                      # mast
    b.box(-445, -395, -45, 45, 140, 265)                   # wheel
    b.box(-335, -196, -228, -92, 100, 168)                 # beanbags and sacks
    b.box(-375, -295, 140, 225, 100, 205)
    b.both(225, 345, 125, 220, 95, 155)
    b.box(-205, -150, -245, -185, 100, 180)                # pots
    b.box(-205, -150, 180, 245, 100, 180)
    b.box(140, 200, -240, -180, 95, 175)


def antique(b):
    rim = [(-660, 178), (-600, 200), (-480, 246), (-360, 266), (-240, 278), (-60, 287), (60, 287), (180, 282), (300, 258), (420, 220), (540, 162), (600, 125), (720, 20)]
    b.floor(-660, -480, -200, 200, 212, 207, 130)
    b.box(-720, -590, -95, 95, 80, 345)
    b.box(-480, -398, -250, 250, 80, 187)
    for x0, x1, za, zb in ((-400, 20, 160, 161.5), (20, 240, 161.5, 166), (240, 480, 168, 170), (480, 660, 170, 176)):
        w = outline(rim, (x0 + x1) / 2)
        b.floor(x0, x1, -w, w, za, zb, 100)
    b.sides(rim, 80, 224, gap_of("Antique"))
    b.sides([(-90, 284), (60, 287), (245, 270)], 220, 266)  # balustrades
    b.sides([(-560, 218), (-360, 266)], 220, 266)
    b.box(-310, -168, -262, -172, 150, 285)                # cases, chests, sacks
    b.box(-270, -132, 168, 262, 150, 265)
    b.box(-395, -305, 108, 172, 150, 225)
    b.box(-90, -15, 205, 255, 150, 232)
    b.box(55, 110, 195, 265, 150, 215)
    b.box(170, 255, 195, 270, 150, 235)
    b.box(175, 255, -262, -175, 150, 215)
    b.box(30, 95, -235, -205, 150, 270)


def black_market(b):
    lo = [(-420, -430), (-340, -462), (-240, -482), (0, -478), (240, -478), (360, -458), (480, -424), (560, -385), (600, -348), (662, -235)]
    hi = [(-420, -16), (-340, 0), (-240, 18), (0, 16), (240, 18), (360, 4), (480, -22), (560, -58), (600, -95), (662, -200)]
    for x0, x1, za, zb in ((-420, -290, 95, 87), (-290, 0, 86, 83), (0, 240, 83, 85.5), (240, 420, 86, 92), (420, 520, 92, 106), (520, 600, 108, 142)):
        m = (x0 + x1) / 2
        b.floor(x0, x1, outline(lo, m), outline(hi, m), za, zb, 60)
    b.wall(lo, 40, 232, gap_of("BlackMarket"), 18)
    b.wall(hi, 40, 228, gap_of("BlackMarket"), 18)
    b.wall([(-424, -430), (-423, -16)], 40, 235, None, 18)
    b.box(600, 680, -350, -95, 40, 250)
    b.box(-265, -205, -335, -20, 80, 190)                  # crates behind the trader
    b.box(-205, -75, -425, -312, 80, 198)
    b.box(-205, -160, -165, -55, 80, 205)
    b.box(135, 225, -405, -305, 80, 182)                   # chests
    b.box(225, 311, -420, -305, 80, 262)
    b.box(455, 540, -165, -72, 80, 225)
    b.box(530, 580, -200, -75, 100, 310)
    b.box(-365, 352, 378, 492, 30, 95)                     # outrigger and its beams
    b.box(-212, -168, 10, 440, 70, 112)
    b.box(112, 178, 10, 440, 70, 112)


def casino(b):
    b.box(-1150, 760, -305, 305, 20, 163)
    for x0, x1, w in ((760, 860, 285), (860, 960, 245), (960, 1060, 190), (1060, 1150, 110)):
        b.box(x0, x1, -w, w, 40, 163)
    b.both(-1150, 728, 281, 305, 163, 262)                 # balustrade
    b.box(-1165, -1140, -300, 300, 163, 262)
    for x in (-850, -345, -10, 260, 715):                  # roof posts
        b.both(x - 26, x + 26, 250, 300, 163, 460)
    bow = [(738, 290), (800, 268), (880, 246), (960, 207), (1040, 150), (1120, 60)]
    b.wall(bow, 150, 218)
    b.wall([(x, -y) for x, y in bow], 150, 218, gap_of("Casino"))
    b.box(1112, 1130, -70, 70, 150, 218)


def casino_games(b):
    b.box(-710, -488, -182, 182, 163, 252)
    b.box(-243, -67, -232, -100, 163, 400)                 # wheel of fortune
    b.box(-243, -62, 98, 232, 163, 262)
    b.box(-35, 175, -238, -96, 163, 282)
    b.box(-35, 175, 96, 236, 163, 262)
    b.box(238, 420, -232, -98, 163, 345)                   # machines
    b.box(420, 565, -232, -98, 163, 345)
    b.box(255, 412, 96, 232, 163, 262)
    b.box(412, 565, 96, 232, 163, 262)


def club(b):
    rim = [(-868, 190), (-840, 285), (-700, 322), (-560, 340), (-420, 348), (420, 348), (560, 340), (640, 318), (750, 280), (810, 250), (870, 190), (925, 120)]
    b.box(-868, 660, -345, 345, 0, 274)
    b.box(660, 830, -290, 290, 0, 274)
    b.box(830, 960, -200, 200, 0, 274)
    b.wall(rim, 270, 385, None, 30)
    b.wall([(x, -y) for x, y in rim], 270, 385, gap_of("StripClub"), 30)
    b.box(925, 950, -130, 130, 270, 385)
    b.box(-880, -862, -200, 200, 270, 385)
    b.box(-490, -342, -268, 268, 274, 590)                 # cabin


def club_interior(b):
    b.box(-285, -222, -140, 140, 274, 520)                 # shelves
    b.both(-272, -222, 180, 258, 274, 415)                 # speakers
    b.box(-195, -112, -128, 128, 274, 385)                 # bar
    for y in (-75, 0, 75):
        b.box(-104, -76, y - 14, y + 14, 274, 355)
    b.both(-128, 45, 140, 292, 274, 350)                   # booths
    b.both(470, 645, 140, 292, 274, 350)
    for yaw in (0.0, 45.0):                                # stage: one low step
        b.add((255, 0, 290.5), (270, 270, 33), yaw=yaw)
    b.box(250, 260, -5, 5, 307, 590)
    b.both(320, 372, 232, 282, 274, 360)
    b.both(742, 788, 84, 114, 274, 335)


WALK = {
    "Rich": [(SHIPS + "/Boat_Rich/SM_Boat_Rich", 2.1, rich)],
    "Weed": [(SHIPS + "/Boat_Weed/SM_Boat_Weed", 1.8, weed)],
    "Antique": [(SHIPS + "/Boat_Antique/SM_Boat_Antique", 2.0, antique)],
    "BlackMarket": [(SHIPS + "/Boat_BlackMarket/SM_Boat_BlackMarket", 1.55, black_market)],
    "Casino": [(SHIPS + "/Boat_Casino/SM_Boat_Casino", 3.2, casino), (SHIPS + "/Boat_Casino/SM_Boat_Casino_Games", 3.2, casino_games)],
    "StripClub": [(SHIPS + "/Boat_StripClub/SM_Boat_StripClub_Hull", 1.0, club), (SHIPS + "/Boat_StripClub/SM_Boat_StripClub_Interior", 1.0, club_interior)],
}


def do_collision(names):
    sm = subsystem()
    for n in names or list(WALK):
        for path, scale, fn in WALK[n]:
            mesh = unreal.load_asset(path)
            b = Boxes(scale)
            fn(b)
            sm.remove_collisions(mesh)
            bs = mesh.get_editor_property("body_setup")
            agg = bs.get_editor_property("agg_geom")
            agg.set_editor_property("box_elems", b.out)
            bs.set_editor_property("agg_geom", agg)
            bs.set_editor_property("collision_trace_flag", unreal.CollisionTraceFlag.CTF_USE_DEFAULT)
            mesh.set_editor_property("body_setup", bs)
            EAL.save_loaded_asset(mesh, only_if_is_dirty=False)
            report(sm, mesh)


# -- map -----------------------------------------------------------------------------------------------------------------
def actors():
    return unreal.get_editor_subsystem(unreal.EditorActorSubsystem)


def by_label():
    return {a.get_actor_label(): a for a in actors().get_all_level_actors()}


def change_map():
    """In memory; returns the actors by label."""
    L = by_label()
    for n in NUM["map"]["delete"]:
        if n in L:
            actors().destroy_actor(L.pop(n))
            log("deleted " + n)
    for n, want in NUM["map"]["move"].items():
        a = L.get(n)
        if not a:
            log("NOT FOUND: " + n)
            continue
        p = a.get_actor_location()
        q = unreal.Vector(*[v if v is not None else o for v, o in zip(want, (p.x, p.y, p.z))])
        a.set_actor_location(q, False, True)
        log("%s: %.0f %.0f %.0f -> %.0f %.0f %.0f" % (n, p.x, p.y, p.z, q.x, q.y, q.z))
    return L


def do_map():
    unreal.EditorLoadingAndSavingUtils.load_map(MAP)
    change_map()
    ok = unreal.EditorLoadingAndSavingUtils.save_map(unreal.get_editor_subsystem(unreal.UnrealEditorSubsystem).get_editor_world(), MAP)
    log("map saved: %s" % ok)


HULL = {"Rich": ["Dorm_Boat_Rich_Docked"], "Weed": ["Dorm_Boat_Weed_CoveSE"], "Antique": ["Dorm_Boat_Antique_CoveNE"], "BlackMarket": ["Dorm_Boat_BlackMarket"],
        "Casino": ["Dorm_Boat_Casino_CoveN", "Dorm_Boat_Casino_Games", "Dorm_Boat_Casino_Gangplank"],
        "StripClub": ["Dorm_Boat_StripClub_Hull", "Dorm_Boat_StripClub_Interior", "Dorm_Boat_StripClub_Gangplank"]}


def spawn(mesh, where):
    a = actors().spawn_actor_from_class(unreal.StaticMeshActor, where.translation, where.rotation.rotator())
    a.static_mesh_component.set_static_mesh(unreal.load_asset(mesh))
    a.set_actor_transform(where, False, True)
    return a


def berth_pose(ship, berth):
    d = NUM["ships"][ship]
    return unreal.Transform(unreal.Vector(18150, -14900 + (d["BerthGap"] if berth == 0 else -d["BerthGap"]), d["hull_z_on_map"]), unreal.Rotator(0, 0, 180), unreal.Vector(*[d["hull_scale"]] * 3))


def moor(ship, berth, L):
    """Puts the ship with everything on it at the berth, all other ships far away. Returns the spawned actors."""
    d, new = NUM["ships"][ship], []
    for n, labels in HULL.items():
        if n != ship:
            for q in labels:
                if q in L:
                    p = L[q].get_actor_location()
                    L[q].set_actor_location(unreal.Vector(p.x, p.y, -9000 if p.z > -5000 else p.z), False, True)
    T = berth_pose(ship, berth)
    if ship in ("Casino", "StripClub"):
        hull = NUM["map"]["hull_now"][ship]
        H = unreal.Transform(unreal.Vector(*hull[:3]), unreal.Rotator(0, 0, hull[3]), unreal.Vector(1, 1, 1))
        for q in HULL[ship]:
            a = L.get(q)
            if not a:
                log("NOT FOUND: " + q)
                continue
            rel = NUM["map"]["parts"].get(q)
            if rel:  # the gangplank, relative to the hull without scale
                R = unreal.Transform(unreal.Vector(*rel[:3]), unreal.Rotator(rel[5], rel[3], rel[4]), a.get_actor_scale3d())
            else:
                R = unreal.Transform(unreal.Vector(0, 0, 0), unreal.Rotator(0, 0, 0), a.get_actor_scale3d())
            a.set_actor_transform(R.multiply(unreal.Transform(T.translation, T.rotation.rotator(), unreal.Vector(1, 1, 1))), False, True)
        return new
    L[HULL[ship][0]].set_actor_transform(T, False, True)
    side = 1 if berth == 0 else -1
    mesh = d["boarding_mesh"]
    if ship == "BlackMarket":
        mesh, side = (d["boarding_mesh"] if berth == 0 else d["boarding_mesh_pier_on_minus_y"]), 1
    S = unreal.Transform(T.translation, T.rotation.rotator(), unreal.Vector(T.scale3d.x, T.scale3d.y * side, T.scale3d.z))
    new.append(spawn(DEST + "/" + mesh, S))
    if EAL.does_asset_exist(DEST + "/" + d["counter_mesh"]):
        p = T.transform_location(unreal.Vector(*d["stall_local"]))
        new.append(spawn(DEST + "/" + d["counter_mesh"], unreal.Transform(p, unreal.Rotator(0, 0, 180 + d["stall_yaw"]), unreal.Vector(1, 1, 1))))
    if d.get("nightkit_mesh") and EAL.does_asset_exist(DEST + "/" + d["nightkit_mesh"]):
        new.append(spawn(DEST + "/" + d["nightkit_mesh"], T))
    return new


R_, H_, STEP = 36.0, 88.0, 45.0


def walk(world, pts):
    """A capsule goes along pts (x, y) from the pier like the character: steps up to 45, down onto the floor. Returns (ok, heights, text)."""
    def sweep(a, b):
        h = unreal.SystemLibrary.capsule_trace_single_by_profile(world, a, b, R_, H_, "Pawn", False, [], unreal.DrawDebugTrace.NONE, True)
        t = h.to_tuple() if h else None
        return t if t and t[0] else None
    z, last, rows, flat = 155.0 + H_ + 2, None, [], 155.0
    for p, q in zip(pts, pts[1:]):
        n = max(1, int(math.hypot(q[0] - p[0], q[1] - p[1]) / 6))
        for i in range(n + 1):
            x, y = p[0] + (q[0] - p[0]) * i / n, p[1] + (q[1] - p[1]) * i / n
            if last:
                up = 0.0
                a = unreal.Vector(last[0], last[1], z)
                for up in (0.0, 8.0, 20.0, 32.0, STEP):
                    h = sweep(a + unreal.Vector(0, 0, up), unreal.Vector(x, y, z + up))
                    if not h:
                        break
                else:
                    who = [str(v.get_actor_label()) for v in h if isinstance(v, unreal.Actor)] + [str(v.get_owner().get_actor_label()) for v in h if isinstance(v, unreal.ActorComponent)]
                    return False, rows, "stopped at %.0f %.0f feet %.0f by %s" % (x, y, z - H_, who[:1])
                z += up
            h = sweep(unreal.Vector(x, y, z), unreal.Vector(x, y, z - 400))
            if h:
                z1, edge = h[4].z, h[5].z
                if edge > flat + STEP + 3:  # the round bottom slid up something higher than a step
                    return False, rows, "too high: %.0f over %.0f at %.0f %.0f" % (edge, flat, x, y)
                if h[6].z > 0.85:
                    flat = edge
                if last and z - z1 > 60 + (up if last else 0):
                    return False, rows, "fell %.0f cm at %.0f %.0f" % (z - z1, x, y)
                z = z1 + 2
            else:
                return False, rows, "no floor at %.0f %.0f (feet %.0f)" % (x, y, z - H_ - 2)
            last = (x, y)
            if not rows or math.hypot(x - rows[-1][0], y - rows[-1][1]) > 40:
                rows.append((round(x), round(y), round(z - H_ - 2)))
    return True, rows, "arrived at %.0f %.0f, feet %.0f" % (x, y, z - H_ - 2)


def do_check(_):
    unreal.EditorLoadingAndSavingUtils.load_map(MAP)
    world = unreal.get_editor_subsystem(unreal.UnrealEditorSubsystem).get_editor_world()
    unreal.SystemLibrary.execute_console_command(world, "Editor.AsyncStaticMeshCompilation 0")
    unreal.AutomationLibrary.finish_loading_before_screenshot()  # meshes still compiling have no collision
    L = change_map()
    for ship, d in NUM["ships"].items():
        for berth in d["berths"]:
            new = moor(ship, berth, L)
            T = berth_pose(ship, berth)
            flat = unreal.Transform(T.translation, T.rotation.rotator(), unreal.Vector(1, 1, 1))
            s = 1 if berth == 0 else -1
            for name, route in d["check_routes_frame"].items():
                P = [(18150 - d["boarding_x_frame"], -14900)]
                for x, y in route:
                    v = flat.transform_location(unreal.Vector(x, y if d.get("route_fixed_y") else y * s, 0))
                    P.append((v.x, v.y))
                P.insert(1, (P[0][0], P[1][1]))
                ok, rows, text = walk(world, P)
                good = ok != (name == "shut side")  # the rail away from the pier must hold
                log("%s berth %d %s: %s %s" % (ship, berth, name, "OK" if good else "*** WRONG", text))
                if not good or "profile" in sys.argv:
                    log("   " + " ".join("%d,%d:%d" % r for r in rows[-40:]))
            for a in new:
                actors().destroy_actor(a)


if __name__ == "__main__":
    words = sys.argv[1:]
    step = words[0] if words else ""
    if step == "import":
        do_import([w for w in words[1:] if w != "collision"])
        if "collision" in words:
            do_collision([])
    elif step == "collision":
        do_collision(words[1:])
    elif step == "check":
        do_check(words[1:])
    elif step == "map":
        do_map()
