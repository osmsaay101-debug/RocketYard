"""
G-129: the dorm island's layout editor (Tools/DormEditor) and the map.

  list    logs every actor of the yard and what the editor takes it for
  look    writes Tools/DormEditor/base.json (sizes, everything else that can be moved, which parts of the wall can carry the hole) and, with rendering, the pictures
          seen from above to Saved/DormEditor/raw; Tools/DormEditor/pictures.py makes the page's pictures of them
  apply   puts Tools/DormEditor/layout.json into the map and into DT_DormLayout and saves both; moves nothing that already stands right
          import=ground,cellblock  takes in the ground meshes or the building first, when Blender made them anew (apply.ps1 does all of it)
  dry     apply without saving

  UnrealEditor-Cmd.exe RocketYard.uproject -run=pythonscript -script="Tools/UE5/dorm_layout_g129.py apply" -AllowCommandletRendering     (not -nullrhi: no ground then)

Every part has a turn: degrees clockwise from how it stood at first (HOME_YAW). An actor that belongs to the building keeps the tag RY_Dorm, so that it goes along
wherever the building stands.
Scripts that place things of the yard again (place_dorm_west_g27.py map, place_dorm_wall_g70.py) put them to their old spots: run apply after them.
"""
import json
import math
import os
import sys

import unreal

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
EDITOR = os.path.join(HERE, "..", "DormEditor")
RAW = unreal.SystemLibrary.get_project_directory() + "Saved/DormEditor/raw/"
MAP, V, R = "/Game/Maps/Main/Map_Island_Main", unreal.Vector, unreal.Rotator
TAG, HIDDEN = "RY_Dorm", "RY_DormUnder"
ADDED = "Eklenen_"                                                           # labels of the trees and benches that were added on the page: copies of one that is there ("like")
BRICK = 150.0 / 7
YARD = (8780.0, -18550.0, 13550.0, -14120.0)                               # the middle of the wall (place_dorm_wall_g70.py)
GATE = (8845.0, -14724.0)
SIDES = {"S": ((YARD[0], YARD[1]), (YARD[2], YARD[1]), 0.0, 12), "E": ((YARD[2], YARD[1]), (YARD[2], YARD[3]), 90.0, 11),
         "N": ((YARD[2], YARD[3]), (GATE[0], YARD[3]), 180.0, 12), "W": ((YARD[0], GATE[1]), (YARD[0], YARD[1]), -90.0, 10)}
HOME_YAW = {"dorm": 90.0, "PlateStack": -15.0}                               # all others stood at 0
TRUNKS = ("ağaç", "palmiye", "direk")
GREEN = ("ağaç", "palmiye", "kaya", "çalı")
KINDS = (("bank", "SM_Dorm_YardBench"), ("direk", "SM_Dorm_YardMast"), ("çeşme", "SM_Dorm_Yard_WaterTap"), ("pano", "SM_Dorm_NoticeBoard"), ("ağaç", "SM_Dorm_SeaTree"),
         ("palmiye", "SM_Dorm_Palm"), ("kaya", "SM_Dorm_Rock"), ("çalı", "SM_Dorm_ShoreBush"))
GYM = ("PullUpBars", "ParallelBars", "Sandbag", "Bench", "Dumbbells", "PlateStack")
ROWS = (("Dorm", "dorm", 445.0), ("Canteen", "canteen", 441.0), ("PistiTable", "pisti", 446.6), ("OkeyTable", "okey", 446.6), ("ArmWrestleTable", "ArmWrestleTable", 445.0))
opt = dict(a.split("=", 1) for a in sys.argv[1:] if "=" in a)
EAL = unreal.EditorAssetLibrary


def say(m):
    unreal.log_warning("VV " + m)


def read(name):
    """RY_DORM_LAYOUT: another layout than the saved one, for a trial"""
    path = name == "layout.json" and os.environ.get("RY_DORM_LAYOUT") or os.path.join(EDITOR, name)
    with open(path, encoding="utf-8") as f:
        return json.load(f)


def spin(x, y, deg):
    c, s = math.cos(math.radians(deg)), math.sin(math.radians(deg))
    return x * c - y * s, x * s + y * c


def way(deg):
    """-180..180"""
    return (deg + 180.0) % 360.0 - 180.0


def kind_of(mesh):
    """What a thing is called on the page; None: not one that can be moved"""
    return next((k for k, w in KINDS if mesh == w or k in ("palmiye", "kaya") and mesh.startswith(w)), None)


# -- what stands in the map -------------------------------------------------------------------------------------------
class Yard:
    def __init__(self):
        unreal.EditorLoadingAndSavingUtils.load_map(MAP)
        self.sub = unreal.get_editor_subsystem(unreal.EditorActorSubsystem)
        self.world = unreal.get_editor_subsystem(unreal.UnrealEditorSubsystem).get_editor_world()
        self.all = [a for a in self.sub.get_all_level_actors() if self.near(a)]
        self.mesh = {}
        for a in self.all:
            c = a.get_component_by_class(unreal.StaticMeshComponent)
            m = c.get_editor_property("static_mesh") if c else None
            self.mesh[a] = m.get_name() if m else ""
        self.house = self.one("SM_Dorm_Cellblock")
        self.things = {}                                                    # id: [actor, what goes with it]
        for a in self.all:
            if kind_of(self.mesh[a]):
                key = a.get_actor_label()
                mine = (key + "_", key.replace("_YardMast", "_Light_YardMast") if "_YardMast" in key else key + "_")
                self.things[key] = [a] + [b for b in self.all if b != a and b.get_actor_label().startswith(mine)]
        self.parts = self.sort()

    @staticmethod
    def near(a):
        p = a.get_actor_location()
        return 7900 < p.x < 15100 and -20400 < p.y < -12200 and not a.get_class().get_name().startswith("Landscape")

    def named(self, mesh):
        return sorted((a for a in self.all if self.mesh[a] == mesh), key=lambda a: a.get_actor_label())

    def one(self, mesh):
        q = self.named(mesh)
        if len(q) != 1:
            raise RuntimeError("%d x %s in the map" % (len(q), mesh))
        return q[0]

    def balls(self, football):
        """The ball of a pitch: ASportsBall (G-31); it says itself which one it is"""
        out = []
        for a in self.all:
            if a.get_class().get_name() == "SportsBall":
                key = (a.get_actor_label() + str(a.get_editor_property("tags"))).lower() + self.mesh[a].lower()
                if ("football" in key) == football:
                    out.append(a)
        return out

    def sort(self):
        """{part of the layout: [actor, offset from the part's point as a function of the layout's entry]}"""
        half = lambda q, s, k: q[k] / 2.0 * s
        foot = [(self.one("SM_Dorm_PitchGround"), lambda q: (0, 0))]
        ground = foot[0][0]
        side = lambda a: ground.get_actor_transform().inverse_transform_location(a.get_actor_location())       # in the pitch's own axes, however it stands
        goals = sorted(self.named("SM_Dorm_Goal"), key=lambda a: side(a).y)
        for a, s in zip(goals, (-1, 1)):
            foot.append((a, lambda q, s=s, x=round(side(a).x, 1): (x, half(q, s, "l") - 165 * s)))     # G-151: GOAL_LINE of build_dorm_fields_g27.py; one goal stands a little off the middle
        flags = self.named("SM_Dorm_CornerFlag")
        for a in flags:
            p = side(a)
            sx, sy = (1 if p.x > 0 else -1), (1 if p.y > 0 else -1)
            foot.append((a, lambda q, sx=sx, sy=sy: (half(q, sx, "w") - 22 * sx, half(q, sy, "l") - 22 * sy)))
        foot += [(a, lambda q: (230 * q["w"] / 1300.0, 400 * q["l"] / 2100.0)) for a in self.balls(True)]
        ring = lambda q: -q["w"] / 2.0 + 125
        court = [(self.one("SM_Dorm_CourtGround"), lambda q: (0, 0)), (self.one("SM_Dorm_Hoop"), lambda q: (ring(q), 0))]
        court += [(a, lambda q: (ring(q) + 315, 220 * q["l"] / 1100.0)) for a in self.balls(False)]
        parts = {"football": foot, "basketball": court}
        parts["gym"] = {"mat": self.one("SM_Dorm_GymMat")}
        for n in GYM:
            parts["gym"][n] = self.one("SM_Dorm_Gym_" + n)
        taken = {a for k in ("football", "basketball") for a, _ in parts[k]} | set(parts["gym"].values()) | {a for g in self.things.values() for a in g}
        parts["dorm"] = [a for a in self.all if a not in taken and self.is_house(a)]
        return parts

    def ground(self, x, y):
        """The height of the slab or the grass there, None beside the island"""
        if not hasattr(self, "above"):
            self.above = []
            for a in self.sub.get_all_level_actors():
                o, e = a.get_actor_bounds(False)
                if self.mesh.get(a) not in ("SM_ConcreteYardPad", "SM_DormIsland_Grass", "SM_DormIsland_Beach") and abs(o.x - 11500) < e.x + 3700 and abs(o.y + 16300) < e.y + 4100:
                    self.above.append(a)
        hit = unreal.SystemLibrary.line_trace_single_by_profile(self.world, V(x, y, 700), V(x, y, 0), "Pawn", False, self.above, unreal.DrawDebugTrace.NONE, True)
        return hit.to_tuple()[4].z if hit else None

    def floor(self, q, s, none=None):
        """The highest ground under the box s of the entry q: what stands half on the slab stands on the slab"""
        z = []
        for i in range(5):
            for j in range(5):
                ox, oy = spin(s[0] + (s[2] - s[0]) * i / 4.0, s[1] + (s[3] - s[1]) * j / 4.0, q["turn"])
                z.append(self.ground(q["x"] + ox, q["y"] + oy))
        z = [v for v in z if v is not None]
        if not z and none is not None:
            return none
        if not z:
            raise RuntimeError("no ground at %.0f %.0f" % (q["x"], q["y"]))
        return max(z)

    def is_house(self, a):
        """In or on the building: tagged before, or inside its walls, or fixed to its outside. The ground, the plants and the wall stay."""
        if TAG in [str(t) for t in a.get_editor_property("tags")] or a == self.house:
            return True
        if isinstance(a, unreal.PlayerStart):
            return True                                                     # they stand in the corridor and before the door
        folder, label = str(a.get_folder_path()), a.get_actor_label()
        if any(w in folder for w in ("Terrain", "Nature", "/Wall")) or label.startswith(("G122_", "Dorm_Wall_")) or self.mesh[a] in ("SM_ConcreteYardPad", "SM_Dorm_YardMarkings"):
            return False
        o, e = a.get_actor_bounds(False)
        if e.x > 1000 or e.y > 1200:
            return False                                                    # volumes, sky, landscape
        p = self.house.get_actor_transform().inverse_transform_location(a.get_actor_location())
        return -960 < p.x < 1100 and abs(p.y) < 600 and p.z < 700


def bounds(a):
    """[x0, y0, x1, y1] on the ground, in the world"""
    o, e = a.get_actor_bounds(False)
    return [round(o.x - e.x), round(o.y - e.y), round(o.x + e.x), round(o.y + e.y)]


def own_box(a, yaw):
    """[x0, y0, x1, y1] round the actor's point as it lies at that turn: from its meshes, so it does not matter how it stands now"""
    pts = []
    back = a.get_actor_transform()
    for c in a.get_components_by_class(unreal.StaticMeshComponent):
        m = c.get_editor_property("static_mesh")
        if not m or not c.is_visible():
            continue
        b = m.get_bounding_box()
        for x in (b.min.x, b.max.x):
            for y in (b.min.y, b.max.y):
                for z in (b.min.z, b.max.z):
                    q = back.inverse_transform_location(c.get_world_transform().transform_location(V(x, y, z)))
                    pts.append(spin(q.x, q.y, yaw))
    return [round(f(p[i] for p in pts)) for f, i in ((min, 0), (min, 1), (max, 0), (max, 1))]


def slots():
    for side, ((ax, ay), (bx, by), yaw, n) in SIDES.items():
        for i in range(n):
            yield side, i, ax + (bx - ax) * (i + 0.5) / n, ay + (by - ay) * (i + 0.5) / n, yaw


# -- the layout into the map ------------------------------------------------------------------------------------------
def move(a, x, y, by, up, moved):
    """by: how much it is turned on, up: how much higher the ground is there"""
    p, r = a.get_actor_location(), a.get_actor_rotation()
    if abs(p.x - x) > 0.5 or abs(p.y - y) > 0.5 or abs(up) > 0.5 or abs(way(by)) > 0.05:
        a.set_actor_location_and_rotation(V(x, y, p.z + up), unreal.MathLibrary.compose_rotators(r, R(0, 0, by)), False, False)
        moved.append(a)


def turned(a, name):
    """How far it is turned from how it stood at first"""
    return way(a.get_actor_rotation().yaw - HOME_YAW.get(name, 0.0))


def move_hole(yard, want, moved):
    """The piece with the hole changes places with the piece that stands where it shall go"""
    hole = yard.one("SM_Dorm_Wall_Hole")
    side, slot, x, y, yaw = next(s for s in slots() if s[:2] == (want["side"], want["slot"]))
    here = hole.get_actor_location()
    if abs(here.x - x) < 5 and abs(here.y - y) < 5:
        return
    pieces = [a for a in yard.all if yard.mesh[a] in ["SM_Dorm_Wall_" + c for c in "ABCDE"]]
    other = min(pieces, key=lambda a: (a.get_actor_location().x - x) ** 2 + (a.get_actor_location().y - y) ** 2)
    p = other.get_actor_location()
    if abs(p.x - x) > 5 or abs(p.y - y) > 5:
        raise RuntimeError("no wall at %s %d" % (side, slot))
    old = next(s for s in slots() if abs(s[2] - here.x) < 5 and abs(s[3] - here.y) < 5)
    size = (hole.get_actor_scale3d(), other.get_actor_scale3d())
    hole.set_actor_location_and_rotation(V(x, y, here.z), R(0, 0, yaw), False, False)
    other.set_actor_location_and_rotation(V(old[2], old[3], p.z), R(0, 0, old[4]), False, False)
    hole.set_actor_scale3d(size[1])
    other.set_actor_scale3d(size[0])
    a, b = hole.get_actor_label(), other.get_actor_label()
    hole.set_actor_label("Dorm_Wall_%s%02d_Hole" % (side, slot))
    other.set_actor_label("Dorm_Wall_%s%02d_%s" % (old[0], old[1], yard.mesh[other][-1]))
    moved += [hole, other]
    say("hole in the wall: %s and %s changed places" % (a, b))


def footprint(lay, base, k):
    """The entry of a part and its box in its own axes"""
    if k in ("football", "basketball"):
        q = lay[k]
        return q, [-q["w"] / 2, -q["l"] / 2, q["w"] / 2, q["l"] / 2]
    if k not in lay:                                                        # one of the things
        return lay.get("things", {}).get(k) or base["home"]["things"][k], next(t["box"] for t in loose(lay, base) if t["id"] == k)
    return lay[k]["mat"] if k == "gym" else lay[k], base["size"][k]


def loose(lay, base):
    """All that can be moved beside the parts, with what was added on the page"""
    about = {t["id"]: t for t in base["things"]}
    return base["things"] + [dict(about[q["like"]], id=k, yaw=about[q["like"]]["look"][2]) for k, q in lay.get("things", {}).items() if q.get("like") in about]


def footprints(lay, base):
    return [footprint(lay, base, k) for k in ["football", "basketball", "dorm", "canteen", "pisti", "okey", "gym"] + [t["id"] for t in loose(lay, base) if t["kind"] not in GREEN]]


def lies_under(prints, x, y):
    for q, s in prints:
        u, v = spin(x - q["x"], y - q["y"], -q["turn"])
        if s[0] < u < s[2] and s[1] < v < s[3]:
            return True
    return False


def plants(yard, lay, base):
    """Bushes and small stones under something are switched off, and on again when it goes away. Trees are not touched: the page warns."""
    now, home, off, on = footprints(lay, base), footprints(base["home"], base), 0, 0
    for a in yard.all:
        if "Nature" not in str(a.get_folder_path()):
            continue
        o, e = a.get_actor_bounds(False)
        tags = [str(t) for t in a.get_editor_property("tags")]
        under = e.z < 90 and lies_under(now, o.x, o.y) and not lies_under(home, o.x, o.y)
        if under == (HIDDEN in tags):
            continue
        a.set_editor_property("tags", [t for t in tags if t != HIDDEN] + ([HIDDEN] if under else []))
        a.set_actor_hidden_in_game(under)
        a.set_actor_enable_collision(not under)
        off, on = off + under, on + (not under)
    return off, on


def table(yard, lay, base):
    height = {k: z + yard.floor(*footprint(lay, base, k)) - yard.floor(*footprint(base["home"], base, k)) for _, k, z in ROWS}
    height["dorm"] = yard.house.get_actor_location().z
    name = unreal.SystemLibrary.get_project_directory() + "Content/Data/DT_DormLayout.csv"
    lines = ["---,Location,Turn"] + ['%s,"(X=%.1f,Y=%.1f,Z=%.1f)",%.1f' % (row, q["x"], q["y"], height[k], q["turn"]) for row, k, q in ((r, k, footprint(lay, base, k)[0]) for r, k, _ in ROWS)]
    lines.append('DormHole,"(X=0.0,Y=%.1f,Z=0.0)",0.0' % (-lay["dormHole"]["bricks"] * BRICK))       # along the building's back wall, in its own axes
    text = "\r\n".join(lines) + "\r\n"
    path = "/Game/Data/DT_DormLayout"
    if EAL.does_asset_exist(path) and os.path.exists(name) and open(name, encoding="utf-8", newline="").read() == text:
        return False
    if "dry" in sys.argv:
        return True
    with open(name, "w", encoding="utf-8", newline="") as f:
        f.write(text)
    if EAL.does_asset_exist(path):
        t = unreal.load_asset(path)
    else:
        make = unreal.DataTableFactory()
        make.struct = unreal.load_object(None, "/Script/RocketYard.RYDormPlaceRow")
        t = unreal.AssetToolsHelpers.get_asset_tools().create_asset("DT_DormLayout", "/Game/Data", unreal.DataTable, make)
    if not unreal.DataTableFunctionLibrary.fill_data_table_from_csv_file(t, name) or not EAL.save_asset(path, only_if_is_dirty=False):
        raise RuntimeError("DT_DormLayout not written")
    return True


def do_import(what):
    if "ground" in what:
        import place_dorm_west_g27 as west
        west.do_import(["SM_Dorm_PitchGround", "SM_Dorm_CourtGround"])
    if "cellblock" in what:
        import import_dorm_cellblock_g47 as block
        block.do_mesh()


def another(yard, a, name):
    """One more of the same mesh. duplicate_actor() crashes in a commandlet; the new actor is turned itself, not the mesh inside it (see loose)."""
    c = a.get_component_by_class(unreal.StaticMeshComponent)
    p, (_, _, yaw, s) = a.get_actor_location(), seen(a)
    b = yard.sub.spawn_actor_from_class(unreal.StaticMeshActor, V(p.x, p.y, c.get_world_location().z), R(0, 0, yaw))
    n = b.static_mesh_component
    n.set_static_mesh(c.get_editor_property("static_mesh"))
    b.set_actor_scale3d(s)
    for i in range(c.get_num_materials()):
        n.set_material(i, c.get_material(i))
    for k in ("cast_shadow", "min_draw_distance", "ld_max_draw_distance", "receives_decals", "affect_distance_field_lighting", "visible_in_ray_tracing", "world_position_offset_disable_distance"):
        try:
            n.set_editor_property(k, c.get_editor_property(k))
        except Exception as e:
            say("not copied: %s, %s" % (k, str(e)[:80]))
    n.set_collision_profile_name(c.get_collision_profile_name())
    n.set_collision_enabled(c.get_collision_enabled())
    b.set_actor_label(name)
    b.set_folder_path(a.get_folder_path())
    b.set_editor_property("tags", [t for t in a.get_editor_property("tags") if str(t) not in (TAG, HIDDEN)])
    return b


PITCH_UP = 1.0                                                              # the pitches' point lies this far over the grass or the slab


def do_apply():
    lay, base = read("layout.json"), read("base.json")
    if "import" in opt:
        do_import(opt["import"])
    yard, moved = Yard(), []
    h = yard.house.get_actor_location()
    by = way(lay["dorm"]["turn"] - turned(yard.house, "dorm"))
    away = abs(lay["dorm"]["x"] - h.x) > 0.5 or abs(lay["dorm"]["y"] - h.y) > 0.5 or abs(by) > 0.05
    def now(a, name, box):
        p = a.get_actor_location()
        return {"x": p.x, "y": p.y, "turn": turned(a, name)}, box

    up = yard.floor(*footprint(lay, base, "dorm")) - yard.floor(*now(yard.house, "dorm", base["size"]["dorm"])) if away else 0.0
    fresh = 0
    for a in yard.parts["dorm"]:
        tags = [str(t) for t in a.get_editor_property("tags")]
        if away and TAG not in tags:
            a.set_editor_property("tags", tags + [TAG])
            fresh += 1
        p = a.get_actor_location()
        if away and a.get_attach_parent_actor() not in yard.parts["dorm"]: # what hangs on another one goes with it
            ox, oy = spin(p.x - h.x, p.y - h.y, by)
            move(a, lay["dorm"]["x"] + ox, lay["dorm"]["y"] + oy, by, up, moved)
    for k in ("football", "basketball"):
        by = lay[k]["turn"] - turned(yard.parts[k][0][0], k)                # the ground tells how the pitch stands
        up = yard.floor(*footprint(lay, base, k)) + PITCH_UP - yard.parts[k][0][0].get_actor_location().z       # not from where it lies now: its mesh already has the new size
        up = up if abs(up) > 0.7 else 0.0
        for a, at in yard.parts[k]:
            ox, oy = spin(*at(lay[k]), lay[k]["turn"])
            move(a, lay[k]["x"] + ox, lay[k]["y"] + oy, by, up, moved)
    mat = yard.parts["gym"]["mat"]
    bar = yard.named("SM_Dorm_Gym_Barbell")                                # until G-124 the bar over the bench is an actor of its own
    up = yard.floor(*footprint(lay, base, "gym")) - yard.floor(*now(mat, "mat", base["size"]["gym"]))
    for n, a in yard.parts["gym"].items():
        q, by = lay["gym"][n], lay["gym"][n]["turn"] - turned(a, n)
        hang = [(b, a.get_actor_transform().inverse_transform_location(b.get_actor_location())) for b in bar] if n == "Bench" else []
        move(a, q["x"], q["y"], by, up, moved)
        for b, o in hang:
            t = a.get_actor_transform().transform_location(o)
            move(b, t.x, t.y, by, up, moved)
    want = {k: q["like"] for k, q in lay.get("things", {}).items() if q.get("like") in yard.things}
    for k in [k for k in yard.things if k.startswith(ADDED) and k not in want]:
        say("taken away: %s" % k)
        gone = yard.things.pop(k)[0]
        moved.append(None)
        yard.all.remove(gone)
        yard.sub.destroy_actor(gone)
    for k in sorted(set(want) - set(yard.things)):
        a = another(yard, yard.things[want[k]][0], k)
        yard.things[k] = [a]
        yard.all.append(a)
        yard.mesh[a] = yard.mesh[yard.things[want[k]][0]]
        moved.append(a)
        say("added: %s like %s" % (k, want[k]))
    for t in loose(lay, base):
        if t["id"] in yard.things:
            group = yard.things[t["id"]]
            q, p = footprint(lay, base, t["id"])[0], group[0].get_actor_location()
            is_now = {"x": p.x, "y": p.y, "turn": way(group[0].get_actor_rotation().yaw - t["yaw"])}
            by = way(q["turn"] - is_now["turn"])
            if abs(q["x"] - p.x) < 0.5 and abs(q["y"] - p.y) < 0.5 and abs(by) < 0.1:
                continue
            up = yard.floor(q, t["box"], 0.0) - yard.floor(is_now, t["box"], 0.0)
            spots = [(a, a.get_actor_location()) for a in group if a.get_attach_parent_actor() not in group]
            for a, o in spots:
                ox, oy = spin(o.x - p.x, o.y - p.y, by)
                move(a, q["x"] + ox, q["y"] + oy, by, up, moved)
        elif t["id"] != "ArmWrestleTable":
            say("not in the map any more: %s" % t["id"])
    move_hole(yard, lay["wallHole"], moved)
    off, on = plants(yard, lay, base)
    new = table(yard, lay, base)
    say("moved %d (building %d parts), plants off %d on %d, table %s" % (len(moved), len(yard.parts["dorm"]), off, on, "written" if new else "same"))
    for a in [a for a in moved if a][:40]:
        p = a.get_actor_location()
        say("  %s -> %.0f %.0f" % (a.get_actor_label(), p.x, p.y))
    if "dry" in sys.argv or not (moved or off or on or fresh):
        say("map not saved: %s" % ("dry run" if "dry" in sys.argv else "nothing to change"))
        return
    if not unreal.EditorLoadingAndSavingUtils.save_map(yard.world, MAP):
        raise RuntimeError("map not saved")
    say("map saved")


# -- the map into the editor ------------------------------------------------------------------------------------------
def seen(a):
    """x, y, yaw and scale of the actor's mesh in the world"""
    c = a.get_component_by_class(unreal.StaticMeshComponent)
    p = c.get_world_location()
    return p.x, p.y, c.get_world_rotation().yaw, c.get_world_scale()


def things(yard, keep, afresh):
    """What else can be moved: [{id, kind, no, box and top round its point as it stood at first, mesh, look = where its picture lies: x, y, yaw, scale}] and where it stood"""
    old = {} if afresh or not keep else {t["id"]: t for t in keep["things"]}
    first = {} if afresh or not keep else keep["home"].get("things", {})
    lay = read("layout.json").get("things", {})
    out, home, count = [], {}, {}
    own = {k: g for k, g in yard.things.items() if not k.startswith(ADDED)} # what was added on the page is known from layout.json
    for key, group in own.items():
        p = group[0].get_actor_location()
        home[key] = first.get(key) or {"x": round(p.x, 1), "y": round(p.y, 1), "turn": 0}
    in_yard = {k: YARD[0] < q["x"] < YARD[2] and YARD[1] < q["y"] < YARD[3] for k, q in home.items()}
    for key, group in sorted(own.items(), key=lambda q: (not in_yard[q[0]], kind_of(yard.mesh[q[1][0]]), q[0])):
        a, kind = group[0], kind_of(yard.mesh[group[0]])
        now = lay.get(key, {}).get("turn", 0.0)
        yaw = old[key]["yaw"] if key in old else round(way(a.get_actor_rotation().yaw - now), 1)
        (x, y, r, s), p = seen(a), a.get_actor_location()                    # the mesh may be turned inside its actor
        look = old[key]["look"] if key in old else [round(v, 3) for v in spin(x - p.x, y - p.y, -now) + (way(r - now), s.x, s.y)]
        count[kind] = count.get(kind, 0) + 1
        t = {"id": key, "kind": kind, "no": count[kind], "yaw": yaw, "mesh": yard.mesh[a], "look": look, "top": own_box(a, yaw)}
        t["box"] = [-45, -45, 45, 45] if kind in TRUNKS else t["top"]       # the trunk, not the crown; the pole, not the lamps
        if in_yard[key]:
            t["yard"] = True
        if kind == "pano":
            t["with"] = "dorm"                                              # stands before the building and goes along with it
        out.append(t)
    box = old.get("ArmWrestleTable", {}).get("box", [-90, -90, 90, 90])     # GM_PrisonIsland spawns it; pictures() measures it
    out.append({"id": "ArmWrestleTable", "kind": "bilek güreşi masası", "no": 1, "yaw": 0, "mesh": "ArmWrestleTable", "look": [0, 0, 0, 1, 1], "top": box, "box": box, "yard": True})
    home["ArmWrestleTable"] = first.get("ArmWrestleTable") or {"x": 12650, "y": -15350, "turn": 0}
    return out, home


def land(yard):
    """The height of the ground every 2 m: what stands beside it stands in the sea"""
    x0, y0, step, nx, ny = 7900, -20300, 200, 37, 41
    z = [[yard.ground(x0 + i * step, y0 + j * step) for i in range(nx)] for j in range(ny)]
    return {"x": x0, "y": y0, "step": step, "z": [[None if v is None else round(v) for v in row] for row in z]}


def wall_slots(yard):
    """The hole can go where there is ground on both sides of the wall: a crouched prisoner has to come out somewhere"""
    out = []
    for side, i, x, y, yaw in slots():
        n = {"S": (0, -1), "N": (0, 1), "E": (1, 0), "W": (-1, 0)}[side]
        low = []
        for d in (-150, 130, 230):
            low.append(yard.ground(x + n[0] * d, y + n[1] * d))
        ok = all(z is not None and z > 300 for z in low) and max(low) < 500
        out.append({"side": side, "slot": i, "x": round(x, 1), "y": round(y, 1), "ok": bool(ok), "z": [z and round(z) for z in low]})
    return out


def do_look(yard=None):
    yard, lay = yard or Yard(), read("layout.json")
    base = {"yard": [YARD[0] + 20, YARD[1] + 20, YARD[2] - 20, YARD[3] - 20], "gate": [YARD[0], GATE[1], YARD[0] + 200, YARD[3]], "dormBack": -880, "dormFront": 880}
    keep = os.path.exists(os.path.join(EDITOR, "base.json")) and read("base.json")
    base["home"] = keep["home"] if keep else lay
    size = {"dorm": own_box(yard.house, HOME_YAW["dorm"]), "gym": own_box(yard.parts["gym"]["mat"], 0)}
    for n in GYM:
        size["gym." + n] = own_box(yard.parts["gym"][n], HOME_YAW.get(n, 0.0))
    for k in ("canteen", "pisti", "okey"):
        size[k] = keep["size"][k]
    base["size"] = size
    (base["things"], base["home"]["things"]), base["wallSlots"], base["land"] = things(yard, keep, "home" in sys.argv), wall_slots(yard), land(yard)
    base["route"] = keep["route"]
    back = yard.house.get_actor_transform()
    base["starts"] = [[round(v) for v in spin(q.x, q.y, HOME_YAW["dorm"])] for q in (back.inverse_transform_location(a.get_actor_location()) for a in yard.parts["dorm"] if isinstance(a, unreal.PlayerStart))]
    for k in ("picture", "sprites", "looks"):
        if keep and k in keep:
            base[k] = keep[k]
    def write():
        with open(os.path.join(EDITOR, "base.json"), "w", encoding="utf-8", newline="\n") as f:
            f.write(json.dumps(base, ensure_ascii=False, separators=(",", ":")) + "\n")

    write()
    if "norender" not in sys.argv:
        pictures(yard, base, lay)
        write()
    say("base.json: %d things, %d of %d wall pieces can carry the hole" % (len(base["things"]), sum(s["ok"] for s in base["wallSlots"]), len(base["wallSlots"])))


YAW = {"pisti": 97.0, "okey": 81.0}                                          # how the game sets the tables up (DormFixture.cpp): the building's yaw and a little askew


def pictures(yard, base, lay):
    """One picture of the yard without the parts, and of every part alone: colour and, to cut it out, its normals (nothing there = black)"""
    sub, world, RL = yard.sub, yard.world, unreal.RenderingLibrary
    for a in sub.get_all_level_actors():
        if isinstance(a, unreal.IslandAtmosphereController):
            a.set_editor_property("preview_preset", unreal.IslandAtmospherePreset.DAY_NOON)
        if isinstance(a, unreal.DirectionalLight):                          # a shadow would lie wrong as soon as something is moved
            a.get_component_by_class(unreal.DirectionalLightComponent).set_cast_shadows(False)
    spawned = {}
    for key, cls in (("canteen", "DormCanteen"), ("pisti", "PistiTable"), ("okey", "OkeyTable"), ("ArmWrestleTable", "ArmWrestleTable")):
        q = lay[key] if key in lay else lay.get("things", {}).get(key, base["home"]["things"][key])
        a = spawned[key] = sub.spawn_actor_from_class(unreal.load_class(None, "/Script/RocketYard." + cls), V(q["x"], q["y"], next(z for _, k, z in ROWS if k == key)),
                                                      R(0, 0, q["turn"] + YAW.get(key, 0.0)))
        base["size"][key] = own_box(a, YAW.get(key, 0.0))
    arm = spawned.pop("ArmWrestleTable")
    base["things"][-1]["box"] = base["things"][-1]["top"] = base["size"].pop("ArmWrestleTable")
    groups = {k: [a] for k, a in spawned.items()}
    groups["dorm"] = yard.parts["dorm"]
    groups["gym"] = [yard.parts["gym"]["mat"]]
    groups.update({"gym." + n: [yard.parts["gym"][n]] for n in GYM})
    parts = [a for g in groups.values() for a in g] + [a for k in ("football", "basketball") for a, _ in yard.parts[k]] + [a for g in yard.things.values() for a in g] + [arm] + [a for a in yard.all if "GuardPatrol" in a.get_class().get_name() or yard.mesh[a] == "SM_Dorm_Gym_Barbell"]
    cap = sub.spawn_actor_from_class(unreal.SceneCapture2D, V(0, 0, 0), R(0, 0, 0))
    c = cap.capture_component2d
    c.capture_every_frame = c.capture_on_movement = False
    c.set_editor_property("always_persist_rendering_state", True)
    c.projection_type = unreal.CameraProjectionMode.ORTHOGRAPHIC
    c.post_process_settings = unreal.PostProcessSettings(override_vignette_intensity=True, vignette_intensity=0.0, override_motion_blur_amount=True, motion_blur_amount=0.0)
    c.post_process_blend_weight = 1.0
    unreal.AutomationLibrary.finish_loading_before_screenshot()
    os.makedirs(RAW, exist_ok=True)

    def shoot(name, box, per_cm, only=None, normals=False, frames=20, at=None):
        """box: in the axes of the entry at, or of the world. x to the right, y down"""
        w, h_ = box[2] - box[0], box[3] - box[1]
        rt = RL.create_render_target2d(world, round(w * per_cm), round(h_ * per_cm), unreal.TextureRenderTargetFormat.RTF_RGBA8_SRGB)
        c.texture_target, c.ortho_width = rt, w
        c.capture_source = unreal.SceneCaptureSource.SCS_NORMAL if normals else unreal.SceneCaptureSource.SCS_FINAL_COLOR_LDR
        c.primitive_render_mode = unreal.SceneCapturePrimitiveRenderMode.PRM_USE_SHOW_ONLY_LIST if only and normals else unreal.SceneCapturePrimitiveRenderMode.PRM_LEGACY_SCENE_CAPTURE
        c.clear_show_only_components()
        c.clear_hidden_components()
        for a in only if normals else parts:                               # the lists of actors cannot be set from Python
            if normals:
                c.show_only_actor_components(a, True)
            elif a not in (only or []):
                c.hide_actor_components(a, True)
        at = at or {"x": 0, "y": 0, "turn": 0}
        ox, oy = spin((box[0] + box[2]) / 2, (box[1] + box[3]) / 2, at["turn"])
        cap.set_actor_location_and_rotation(V(at["x"] + ox, at["y"] + oy, 4000), R(roll=0, pitch=-90, yaw=-90 + at["turn"]), False, False)
        for _ in range(frames):
            c.capture_scene()
        RL.export_render_target(world, rt, RAW, name + ".png")

    sprites = {}
    for key, group in groups.items():
        at = lay["gym"]["mat" if key == "gym" else key[4:]] if key.startswith("gym") else lay[key]                # the map stands as the layout says: run apply first
        s = base["size"][key]
        g = 90 if key == "dorm" else 45
        box = [s[0] - g, s[1] - g, s[2] + g, s[3] + g]
        n = key.replace(".", "_")
        shoot(n, box, 0.5, group, at=at)
        shoot(n + "_cut", box, 0.5, group, True, 4, at)
        sprites[key] = {"file": "img/%s.png" % n, "box": box}
    looks = {}                                                              # one picture for all that have the same mesh, at scale 1
    for t in base["things"]:
        if t["mesh"] in looks:
            continue
        group = [arm] if t["id"] == "ArmWrestleTable" else [a for a in yard.things[t["id"]] if "Beam" not in yard.mesh[a]]
        a = group[0]
        if a == arm:
            p, w, s = a.get_actor_location(), V(1, 1, 1), own_box(a, 0.0)
            at = {"x": p.x, "y": p.y, "turn": a.get_actor_rotation().yaw}
        else:
            x, y, yaw, w = seen(a)
            b = a.get_component_by_class(unreal.StaticMeshComponent).get_editor_property("static_mesh").get_bounding_box()
            at, s = {"x": x, "y": y, "turn": yaw}, [b.min.x * w.x, b.min.y * w.y, b.max.x * w.x, b.max.y * w.y]
        box, n = [s[0] - 20, s[1] - 20, s[2] + 20, s[3] + 20], "thing_" + t["mesh"].replace("SM_Dorm_", "")
        shoot(n, box, 0.5, group, at=at)
        shoot(n + "_cut", box, 0.5, group, True, 4, at)
        looks[t["mesh"]] = {"file": "img/%s.png" % n, "box": [round(v / w_, 1) for v, w_ in zip(box, (w.x, w.y, w.x, w.y))]}
    box = [YARD[0] - 700, YARD[1] - 700, YARD[2] + 700, YARD[3] + 700]
    shoot("yard", box, 0.4)
    base["picture"], base["sprites"], base["looks"] = {"file": "img/yard.jpg", "box": box}, sprites, looks
    say("pictures in %s" % RAW)


def do_list(yard=None):
    yard = yard or Yard()
    where = {a: "dorm" for a in yard.parts["dorm"]}
    where.update({a: k for k in ("football", "basketball") for a, _ in yard.parts[k]})
    where.update({a: "gym." + n for n, a in yard.parts["gym"].items()})
    where.update({a: "thing" for g in yard.things.values() for a in g})
    rows = []
    for a in yard.all:
        p, (o, e) = a.get_actor_location(), a.get_actor_bounds(False)
        rows.append("%-10s %-44s %-32s %-26s %6.0f %6.0f %5.0f  %5.0f %5.0f %5.0f" % (
            where.get(a, "-"), a.get_actor_label()[:44], (yard.mesh[a] or a.get_class().get_name())[:32], str(a.get_folder_path())[:26], p.x, p.y, p.z, e.x, e.y, e.z))
    os.makedirs(RAW, exist_ok=True)
    with open(RAW + "../list.txt", "w", encoding="utf-8") as f:
        f.write("\n".join(sorted(rows)))
    nav = [(a.get_actor_label(), str(a.get_editor_property("runtime_generation"))) for a in yard.sub.get_all_level_actors() if isinstance(a, unreal.RecastNavMesh)]
    say("%d actors in Saved/DormEditor/list.txt, walk mesh %s" % (len(rows), nav))


if __name__ == "__main__":
    if "list" in sys.argv:
        do_list()
    if "look" in sys.argv:
        do_look()
    if "apply" in sys.argv or "dry" in sys.argv:
        do_apply()
