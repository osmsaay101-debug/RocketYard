"""
G-129: the dorm island's layout editor (Tools/DormEditor) and the map.

  list    logs every actor of the yard and what the editor takes it for
  look    writes Tools/DormEditor/base.json (sizes, what stands around, which parts of the wall can carry the hole) and, with rendering, the pictures
          seen from above to Saved/DormEditor/raw; Tools/DormEditor/pictures.py makes the page's pictures of them
  apply   puts Tools/DormEditor/layout.json into the map and into DT_DormLayout and saves both; moves nothing that already stands right
          import=ground,cellblock  takes in the ground meshes or the building first, when Blender made them anew (apply.ps1 does all of it)
  dry     apply without saving

  UnrealEditor-Cmd.exe RocketYard.uproject -run=pythonscript -script="Tools/UE5/dorm_layout_g129.py apply"

Nothing is turned, only moved. An actor that belongs to the building keeps the tag RY_Dorm, so that it goes along wherever the building stands.
Scripts that place things of the yard again (place_dorm_west_g27.py map, place_dorm_wall_g70.py) put them to their old spots: run apply after them.
"""
import json
import os
import sys

import unreal

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
EDITOR = os.path.join(HERE, "..", "DormEditor")
RAW = unreal.SystemLibrary.get_project_directory() + "Saved/DormEditor/raw/"
MAP, V, R = "/Game/Maps/Main/Map_Island_Main", unreal.Vector, unreal.Rotator
TAG, HIDDEN = "RY_Dorm", "RY_DormUnder"
BRICK = 150.0 / 7
YARD = (8780.0, -18550.0, 13550.0, -14120.0)                               # the middle of the wall (place_dorm_wall_g70.py)
GATE = (8845.0, -14724.0)
SIDES = {"S": ((YARD[0], YARD[1]), (YARD[2], YARD[1]), 0.0, 12), "E": ((YARD[2], YARD[1]), (YARD[2], YARD[3]), 90.0, 11),
         "N": ((YARD[2], YARD[3]), (GATE[0], YARD[3]), 180.0, 12), "W": ((YARD[0], GATE[1]), (YARD[0], YARD[1]), -90.0, 10)}
GYM = ("PullUpBars", "ParallelBars", "Sandbag", "Bench", "Dumbbells", "PlateStack")
ROWS = (("Dorm", "dorm", 445.0), ("Canteen", "canteen", 441.0), ("PistiTable", "pisti", 446.6), ("OkeyTable", "okey", 446.6))
opt = dict(a.split("=", 1) for a in sys.argv[1:] if "=" in a)
EAL = unreal.EditorAssetLibrary


def say(m):
    unreal.log_warning("VV " + m)


def read(name):
    with open(os.path.join(EDITOR, name), encoding="utf-8") as f:
        return json.load(f)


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
        self.parts = self.sort()

    @staticmethod
    def near(a):
        p = a.get_actor_location()
        return 8000 < p.x < 14500 and -19500 < p.y < -13000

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
        goals = sorted(self.named("SM_Dorm_Goal"), key=lambda a: a.get_actor_location().y)
        for a, s in zip(goals, (-1, 1)):
            foot.append((a, lambda q, s=s: (0, half(q, s, "l") - 25 * s)))
        flags = self.named("SM_Dorm_CornerFlag")
        mid = [sum(getattr(a.get_actor_location(), k) for a in flags) / max(1, len(flags)) for k in "xy"]
        for a in flags:
            p = a.get_actor_location()
            sx, sy = (1 if p.x > mid[0] else -1), (1 if p.y > mid[1] else -1)
            foot.append((a, lambda q, sx=sx, sy=sy: (half(q, sx, "w") - 22 * sx, half(q, sy, "l") - 22 * sy)))
        foot += [(a, lambda q: (230 * q["w"] / 1300.0, 400 * q["l"] / 2100.0)) for a in self.balls(True)]
        ring = lambda q: -q["w"] / 2.0 + 125
        court = [(self.one("SM_Dorm_CourtGround"), lambda q: (0, 0)), (self.one("SM_Dorm_Hoop"), lambda q: (ring(q), 0))]
        court += [(a, lambda q: (ring(q) + 315, 220 * q["l"] / 1100.0)) for a in self.balls(False)]
        parts = {"football": foot, "basketball": court}
        parts["gym"] = {"mat": self.one("SM_Dorm_GymMat")}
        for n in GYM:
            parts["gym"][n] = self.one("SM_Dorm_Gym_" + n)
        taken = {a for k in ("football", "basketball") for a, _ in parts[k]} | set(parts["gym"].values())
        parts["dorm"] = [a for a in self.all if a not in taken and self.is_house(a)]
        return parts

    def is_house(self, a):
        """In or on the building: tagged before, or inside its walls, or fixed to its outside. The ground, the plants and the wall stay."""
        if TAG in [str(t) for t in a.get_editor_property("tags")] or a == self.house:
            return True
        folder, label = str(a.get_folder_path()), a.get_actor_label()
        if any(w in folder for w in ("Terrain", "Nature", "/Wall")) or label.startswith(("G122_", "Dorm_Wall_")) or self.mesh[a] in ("SM_ConcreteYardPad",):
            return False
        o, e = a.get_actor_bounds(False)
        if e.x > 1000 or e.y > 1200:
            return False                                                    # volumes, sky, landscape
        h, p = self.house.get_actor_location(), a.get_actor_location()
        return abs(p.x - h.x) < 600 and -960 < p.y - h.y < 1100 and p.z < h.z + 700


def bounds(a, home=None):
    """[x0, y0, x1, y1] on the ground, against a point or in the world"""
    o, e = a.get_actor_bounds(True)
    if e.x < 1 and e.y < 1:
        o, e = a.get_actor_bounds(False)
    h = home or V(0, 0, 0)
    return [round(o.x - e.x - h.x), round(o.y - e.y - h.y), round(o.x + e.x - h.x), round(o.y + e.y - h.y)]


def slots():
    for side, ((ax, ay), (bx, by), yaw, n) in SIDES.items():
        for i in range(n):
            yield side, i, ax + (bx - ax) * (i + 0.5) / n, ay + (by - ay) * (i + 0.5) / n, yaw


# -- the layout into the map ------------------------------------------------------------------------------------------
def move(a, x, y, moved):
    p = a.get_actor_location()
    if abs(p.x - x) > 0.5 or abs(p.y - y) > 0.5:
        a.set_actor_location(V(x, y, p.z), False, False)
        moved.append(a)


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


def footprints(lay, base):
    out = {}
    for k in ("football", "basketball"):
        q = lay[k]
        out[k] = [q["x"] - q["w"] / 2, q["y"] - q["l"] / 2, q["x"] + q["w"] / 2, q["y"] + q["l"] / 2]
    for k in ("dorm", "canteen", "pisti", "okey", "gym"):
        q, s = lay[k]["mat"] if k == "gym" else lay[k], base["size"][k]
        out[k] = [q["x"] + s[0], q["y"] + s[1], q["x"] + s[2], q["y"] + s[3]]
    return out


def plants(yard, lay, base):
    """Small plants and stones under something are switched off, and on again when it goes away. Trees, benches and lamps are not touched: the page warns."""
    now, home, off, on = footprints(lay, base), footprints(base["home"], base), 0, 0
    for a in yard.all:
        if "Nature" not in str(a.get_folder_path()):
            continue
        o, e = a.get_actor_bounds(False)
        tags = [str(t) for t in a.get_editor_property("tags")]
        inside = lambda f: any(q[0] < o.x < q[2] and q[1] < o.y < q[3] for q in f.values())
        under = e.z < 90 and inside(now) and not inside(home)
        if under == (HIDDEN in tags):
            continue
        a.set_editor_property("tags", [t for t in tags if t != HIDDEN] + ([HIDDEN] if under else []))
        a.set_actor_hidden_in_game(under)
        a.set_actor_enable_collision(not under)
        off, on = off + under, on + (not under)
    return off, on


def table(lay):
    name = unreal.SystemLibrary.get_project_directory() + "Content/Data/DT_DormLayout.csv"
    lines = ["---,Location"] + ['%s,"(X=%.1f,Y=%.1f,Z=%.1f)"' % (row, lay[k]["x"], lay[k]["y"], z) for row, k, z in ROWS]
    lines.append('DormHole,"(X=0.0,Y=%.1f,Z=0.0)"' % (-lay["dormHole"]["bricks"] * BRICK))       # along the building's back wall, in its own axes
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


def do_apply():
    lay, base = read("layout.json"), read("base.json")
    if "import" in opt:
        do_import(opt["import"])
    yard, moved = Yard(), []
    h = yard.house.get_actor_location()
    dx, dy = lay["dorm"]["x"] - h.x, lay["dorm"]["y"] - h.y
    fresh = 0
    for a in yard.parts["dorm"]:
        tags = [str(t) for t in a.get_editor_property("tags")]
        if (dx or dy) and TAG not in tags:
            a.set_editor_property("tags", tags + [TAG])
            fresh += 1
        p = a.get_actor_location()
        if a.get_attach_parent_actor() not in yard.parts["dorm"]:          # what hangs on another one goes with it
            move(a, p.x + dx, p.y + dy, moved)
    for k in ("football", "basketball"):
        for a, at in yard.parts[k]:
            ox, oy = at(lay[k])
            move(a, lay[k]["x"] + ox, lay[k]["y"] + oy, moved)
    for n, a in yard.parts["gym"].items():
        move(a, lay["gym"][n]["x"], lay["gym"][n]["y"], moved)
    move_hole(yard, lay["wallHole"], moved)
    off, on = plants(yard, lay, base)
    new = table(lay)
    say("moved %d (building %d parts), plants off %d on %d, table %s" % (len(moved), len(yard.parts["dorm"]), off, on, "written" if new else "same"))
    for a in moved[:40]:
        p = a.get_actor_location()
        say("  %s -> %.0f %.0f" % (a.get_actor_label(), p.x, p.y))
    if "dry" in sys.argv or not (moved or off or on or fresh):
        say("map not saved: %s" % ("dry run" if "dry" in sys.argv else "nothing to change"))
        return
    if not unreal.EditorLoadingAndSavingUtils.save_map(yard.world, MAP):
        raise RuntimeError("map not saved")
    say("map saved")


# -- the map into the editor ------------------------------------------------------------------------------------------
NAMES = (("bank", ("Bench",)), ("bilek güreşi masası", ("ArmWrestle",)), ("ağaç", ("Tree", "Palm", "Pine")), ("kaya", ("Rock", "Boulder", "Cliff")), ("direk", ("Mast", "Lamp", "Pole")),
         ("çeşme", ("Tap",)), ("pano", ("Board", "Sign")), ("çalı", ("Bush", "Shrub")), ("kasa", ("Crate", "Barrel", "Box")))


def things(yard):
    """What else stands in the yard and is in the way of a man: higher than 25 cm, not the ground, not the wall, not one of the parts"""
    part = {a for k in ("football", "basketball") for a, _ in yard.parts[k]} | set(yard.parts["gym"].values()) | set(yard.parts["dorm"])
    out = []
    for a in yard.all:
        m, c = yard.mesh[a], a.get_component_by_class(unreal.StaticMeshComponent)
        if a in part or not m or m.startswith("SM_Dorm_Wall") or "Terrain" in str(a.get_folder_path()):
            continue
        o, e = a.get_actor_bounds(False)
        if not (YARD[0] + 40 < o.x < YARD[2] - 40 and YARD[1] + 40 < o.y < YARD[3] - 40) or o.z + e.z < 470 or e.x > 700 or e.y > 700 or o.z - e.z > 700:
            continue
        name = next((t for t, w in NAMES if any(x.lower() in (m + a.get_actor_label()).lower() for x in w)), None)
        if name is None and ("Nature" in str(a.get_folder_path()) or c.get_collision_enabled() == unreal.CollisionEnabled.NO_COLLISION):
            continue
        box = bounds(a)
        if name == "ağaç":                                                  # the trunk, not the crown
            p = a.get_actor_location()
            box = [round(p.x - 45), round(p.y - 45), round(p.x + 45), round(p.y + 45)]
        out.append({"name": name or "eşya", "box": box, "id": a.get_actor_label()})
    out.append({"name": "bilek güreşi masası", "box": [12650 - 90, -15350 - 90, 12650 + 90, -15350 + 90], "id": "AArmWrestleTable"})     # GM_PrisonIsland spawns it
    return out


def wall_slots(yard):
    """The hole can go where there is ground on both sides of the wall: a crouched prisoner has to come out somewhere"""
    lib, out = unreal.SystemLibrary, []
    skip = [a for a in yard.all if yard.mesh[a].startswith("SM_Dorm_Wall")]
    for side, i, x, y, yaw in slots():
        n = {"S": (0, -1), "N": (0, 1), "E": (1, 0), "W": (-1, 0)}[side]
        low = []
        for d in (-150, 130, 230):
            q = V(x + n[0] * d, y + n[1] * d, 0)
            hit = lib.line_trace_single(yard.world, V(q.x, q.y, 640), V(q.x, q.y, 100), unreal.TraceTypeQuery.TRACE_TYPE_QUERY1, True, skip, unreal.DrawDebugTrace.NONE, True)
            low.append(hit.to_tuple()[4].z if hit else None)                # impact point
        ok = all(z is not None and z > 300 for z in low) and max(low) < 500
        out.append({"side": side, "slot": i, "x": round(x, 1), "y": round(y, 1), "ok": bool(ok), "z": [z and round(z) for z in low]})
    return out


def do_look(yard=None):
    yard, lay = yard or Yard(), read("layout.json")
    P = lambda a: a.get_actor_location()
    h = P(yard.house)
    base = {"yard": [YARD[0] + 20, YARD[1] + 20, YARD[2] - 20, YARD[3] - 20], "gate": [YARD[0], GATE[1], YARD[0] + 200, YARD[3]], "dormBack": -880, "dormFront": 880}
    keep = os.path.exists(os.path.join(EDITOR, "base.json")) and read("base.json")
    base["home"] = keep["home"] if keep else lay
    size = {"dorm": bounds(yard.house, h), "gym": bounds(yard.parts["gym"]["mat"], P(yard.parts["gym"]["mat"]))}
    for n in GYM:
        a = yard.parts["gym"][n]
        size["gym." + n] = bounds(a, P(a))
    for k in ("canteen", "pisti", "okey"):
        size[k] = keep["size"][k]
    base["size"] = size
    base["things"], base["wallSlots"] = things(yard), wall_slots(yard)
    base["route"] = keep["route"]
    for k in ("picture", "sprites"):
        if keep and k in keep:
            base[k] = keep[k]
    if "norender" not in sys.argv:
        pictures(yard, base, lay)
    with open(os.path.join(EDITOR, "base.json"), "w", encoding="utf-8", newline="\n") as f:
        f.write(json.dumps(base, ensure_ascii=False, separators=(",", ":")) + "\n")
    say("base.json: %d things, %d of %d wall pieces can carry the hole" % (len(base["things"]), sum(s["ok"] for s in base["wallSlots"]), len(base["wallSlots"])))


def pictures(yard, base, lay):
    """One picture of the yard without the parts, and of every part alone: colour and, to cut it out, its normals (nothing there = black)"""
    sub, world, RL = yard.sub, yard.world, unreal.RenderingLibrary
    for a in sub.get_all_level_actors():
        if isinstance(a, unreal.IslandAtmosphereController):
            a.set_editor_property("preview_preset", unreal.IslandAtmospherePreset.DAY_NOON)
    spawned = {}
    for key, cls in (("canteen", "DormCanteen"), ("pisti", "PistiTable"), ("okey", "OkeyTable")):
        q = lay[key]
        spawned[key] = sub.spawn_actor_from_class(unreal.load_class(None, "/Script/RocketYard." + cls), V(q["x"], q["y"], next(z for _, k, z in ROWS if k == key)))
        base["size"][key] = bounds(spawned[key], V(q["x"], q["y"], 0)) if "sizes" in opt else base["size"][key]
    groups = {k: [a] for k, a in spawned.items()}
    groups["dorm"] = yard.parts["dorm"]
    groups["gym"] = [yard.parts["gym"]["mat"]]
    groups.update({"gym." + n: [yard.parts["gym"][n]] for n in GYM})
    parts = [a for g in groups.values() for a in g] + [a for k in ("football", "basketball") for a, _ in yard.parts[k]]
    cap = sub.spawn_actor_from_class(unreal.SceneCapture2D, V(0, 0, 0), R(0, 0, 0))
    c = cap.capture_component2d
    c.capture_every_frame = c.capture_on_movement = False
    c.set_editor_property("always_persist_rendering_state", True)
    c.projection_type = unreal.CameraProjectionMode.ORTHOGRAPHIC
    c.post_process_settings = unreal.PostProcessSettings(override_vignette_intensity=True, vignette_intensity=0.0, override_motion_blur_amount=True, motion_blur_amount=0.0)
    c.post_process_blend_weight = 1.0
    unreal.AutomationLibrary.finish_loading_before_screenshot()
    os.makedirs(RAW, exist_ok=True)

    def shoot(name, box, per_cm, only=None, normals=False, frames=20):
        w, h_ = box[2] - box[0], box[3] - box[1]
        rt = RL.create_render_target2d(world, round(w * per_cm), round(h_ * per_cm), unreal.TextureRenderTargetFormat.RTF_RGBA8_SRGB)
        c.texture_target, c.ortho_width = rt, w
        c.capture_source = unreal.SceneCaptureSource.SCS_NORMAL if normals else unreal.SceneCaptureSource.SCS_FINAL_COLOR_LDR
        c.primitive_render_mode = unreal.SceneCapturePrimitiveRenderMode.PRM_USE_SHOW_ONLY_LIST if only and normals else unreal.SceneCapturePrimitiveRenderMode.PRM_LEGACY_SCENE_CAPTURE
        c.show_only_actors = only or []
        cap.set_actor_location_and_rotation(V((box[0] + box[2]) / 2, (box[1] + box[3]) / 2, 4000), R(roll=0, pitch=-90, yaw=-90), False, False)   # x to the right, y down
        for _ in range(frames):
            c.capture_scene()
        RL.export_render_target(world, rt, RAW, name + ".png")

    sprites = {}
    for key, group in groups.items():
        home = V(lay[key]["x"], lay[key]["y"], 0) if key in lay and key != "gym" else V(*(lay["gym"]["mat" if key == "gym" else key[4:]][k] for k in "xy"), 0)
        s = base["size"][key]
        g = 90 if key == "dorm" else 45
        box = [home.x + s[0] - g, home.y + s[1] - g, home.x + s[2] + g, home.y + s[3] + g]
        n = key.replace(".", "_")
        shoot(n, box, 0.5, group)
        shoot(n + "_cut", box, 0.5, group, True, 4)
        sprites[key] = {"file": "img/%s.png" % n, "box": [round(v) for v in (box[0] - home.x, box[1] - home.y, box[2] - home.x, box[3] - home.y)]}
    for a in parts:
        a.set_is_temporarily_hidden_in_editor(True)
    c.hidden_actors = parts
    box = [YARD[0] - 700, YARD[1] - 700, YARD[2] + 700, YARD[3] + 700]
    shoot("yard", box, 0.4)
    base["picture"], base["sprites"] = {"file": "img/yard.jpg", "box": box}, sprites
    say("pictures in %s" % RAW)


def do_list(yard=None):
    yard = yard or Yard()
    where = {a: "dorm" for a in yard.parts["dorm"]}
    where.update({a: k for k in ("football", "basketball") for a, _ in yard.parts[k]})
    where.update({a: "gym." + n for n, a in yard.parts["gym"].items()})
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
