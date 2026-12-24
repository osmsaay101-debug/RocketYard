"""
Dorm island (G-124): the gym's bag, dumbbells and plates come loose, so the game can move them.

  blender --background --factory-startup --python Tools/Blender/build_dorm_gym_g124.py -- [--rest-only] [--rest=<file>] [--whole=<fbx>] [Gym_Dumbbells ...]

The shapes are those of build_dorm_gym_g27.py (its moving() marks the parts). One FBX per part:

  SM_Dorm_Gym_Sandbag     the frame              + SM_Dorm_Gym_Bag              origin: the last link in the hook, hangs down -Z
  SM_Dorm_Gym_Dumbbells   the rack               + SM_Dorm_Gym_Dumbbell_01..05  origin: middle of the handle, handle along X
  SM_Dorm_Gym_PlateStack  the foot and its post  + SM_Dorm_Gym_Plate_01..06     origin: middle of the disc, its axis along Z

All parts of an asset share its material (MI_Dorm_Gym_<asset>, 1024). Dumbbells and plates are baked as before into one set, but pulled
apart, so that no part throws its shade on another. The sandbag is NOT baked again: the cave's sacks and the mine cart cut their cloth out
of T_Dorm_Gym_Sandbag at fixed places (build_cave_props_g43.py), so G-27's finished model is only cut in two. That needs the whole model:
  git show 90bed1fc:SourceArt/Art/DormIsland/SM_Dorm_Gym_Sandbag.fbx | git lfs smudge > whole.fbx   and   --whole=whole.fbx
UCX_ hulls for the physics go with the dumbbells and plates. --rest writes where the parts lie (Unreal cm and degrees, in the space of the
standing mesh) with sizes and weights; --rest-only does nothing else.
"""
import json
import math
import os
import sys

import bmesh
import bpy
from mathutils import Matrix, Vector

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import build_dorm_gym_g27 as gym
import dorm_detail_kit as kit
from build_dorm_gym_g27 import ID, X, circle, frame, move, rotm
from dorm_detail_kit import STYLES

FULL = dict(Gym_Dumbbells=gym.dumbbells, Gym_PlateStack=gym.plate_stack, Gym_Sandbag=gym.sandbag)
FLIP = Matrix.Diagonal((1, -1, 1))                            # Blender <-> Unreal
APART = 6.0                                                   # metres between the parts while they are baked
E0, GRIP = 0.086, 0.0145                                      # inner side of the heads and handle radius, as in gym.dumbbells()

# heads as (z from the inner side, radius) rings, sides, turn of the head, lean; name, kg
DUMBBELLS = {
    1: ([(0.0, 0.050), (0.008, 0.058), (0.054, 0.058), (0.062, 0.050)], 6, 10, ID, 10.0),
    2: ([(0.0, 0.074), (0.002, 0.076), (0.039, 0.076), (0.0405, 0.074), (0.0570, 0.055), (0.0810, 0.0145)], 20, 25, ID, 12.0),
    3: ([(-0.001, 0.050), (0.002, 0.052), (0.103, 0.052), (0.105, 0.050)], 20, -15, rotm("X", 2.5), 7.0),
    4: ([(-0.001, 0.074), (0.002, 0.076), (0.113, 0.076), (0.115, 0.074)], 20, 30, rotm("Y", -2), 8.0),
    5: ([(-0.004, 0.022), (0.010, 0.0374), (0.029, 0.0491), (0.046, 0.052), (0.063, 0.0491), (0.082, 0.0374), (0.0965, 0.026)], 16, 0, ID, 6.0),
}
# radius, thickness, kg, what it is
PLATES = {1: (0.205, 0.046, 20.0, "iron 20"), 2: (0.150, 0.034, 10.0, "iron 10"), 3: (0.200, 0.062, 20.0, "drum lid with concrete 20"),
          4: (0.115, 0.026, 5.0, "iron 5"), 5: (0.180, 0.043, 15.0, "iron 15"), 6: (0.080, 0.018, 2.5, "iron, no number")}


# -- hulls -----------------------------------------------------------------------------------------------------------
def hulls(name):
    kind, _, nr = name.partition("_")
    if kind == "Dumbbell":
        rings, n, spin, lean, _ = DUMBBELLS[int(nr)]
        out = []
        for s in (1, -1):
            M = frame(X) @ rotm("Z", spin) @ move(0, 0, s * E0) @ (ID if s > 0 else rotm("X", 180)) @ lean
            out.append([M @ Vector((r * math.sin(2 * math.pi * k / n), r * math.cos(2 * math.pi * k / n), z)) for z, r in rings for k in range(n)])
        g = GRIP - 0.0005                                     # half a millimetre above the rails
        return out + [[Vector((x, y, z)) for x in (-E0 - 0.02, E0 + 0.02) for y in (-g, g) for z in (-g, g)]]
    if kind == "Plate":
        R, t, _, _ = PLATES[int(nr)]
        b = min(0.005, t * 0.22)
        return [[p for z, r in ((-t / 2, R - b), (-t / 2 + b, R), (t / 2 - b, R), (t / 2, R - b)) for p in circle(r, 24, z)]]
    return []


# -- where the parts lie ---------------------------------------------------------------------------------------------
def rotator(M):
    """Blender matrix -> FRotator (pitch, yaw, roll) after the import has turned Y round."""
    R = FLIP @ M.to_3x3() @ FLIP
    x, y, z = R.col[0], R.col[1], R.col[2]
    pitch, yaw = math.atan2(x.z, math.hypot(x.x, x.y)), math.atan2(x.y, x.x)
    side = Vector((-math.sin(yaw), math.cos(yaw), 0))
    rot = [math.degrees(v) for v in (pitch, yaw, math.atan2(z.dot(side), y.dot(side)))]
    assert max(abs(v) for r in (matrix(rot) - R) for v in r) < 1e-5
    return [round(v, 3) + 0.0 for v in rot]


def matrix(rot):
    """FRotator -> matrix, as FRotationMatrix does it (columns: the X, Y and Z axis)."""
    (sp, cp), (sy, cy), (sr, cr) = [(math.sin(math.radians(v)), math.cos(math.radians(v))) for v in rot]
    return Matrix(((cp * cy, cp * sy, sp), (sr * sp * cy - cr * sy, sr * sp * sy + cr * cy, -sr * cp), (-(cr * sp * cy + sr * sy), cy * sr - cr * sp * sy, cr * cp))).transposed()


def cm(v):
    return [round(v.x * 100, 3) + 0.0, round(-v.y * 100, 3) + 0.0, round(v.z * 100, 3) + 0.0]


def rest(frames):
    lay = {p[0]: p for p in json.load(open(os.path.join(kit.ROOT, "Tools", "UE5", "dorm_west_layout_g27.json"), encoding="utf-8"))["place"]}
    game = "/Game/Art/DormIsland/SM_Dorm_"

    def stand(n):
        return dict(mesh=game + n, actor_location=lay["SM_Dorm_" + n][1], actor_yaw=lay["SM_Dorm_" + n][2])

    def at(n):
        return dict(mesh=game + "Gym_" + n, location=cm(frames[n].translation), rotation_pitch_yaw_roll=rotator(frames[n]))
    d = {"note": "Unreal cm, degrees and kg; location and rotation in the space of the standing mesh"}
    d["sandbag"] = dict(stand=stand("Gym_Sandbag"), bag=dict(at("Bag"), canvas_top=-47.0, canvas_bottom=-156.0, canvas_radius=18.5, canvas_middle=-101.0, mass=45.0,
                                                          punched_side="+Y (yaw 90)"))
    d["dumbbells"] = dict(stand=stand("Gym_Dumbbells"), parts=[dict(at("Dumbbell_%02d" % i), radius=round(max(r for _, r in v[0]) * 100, 2),
                          length=round(200 * (E0 + v[0][-1][0]), 2), handle_radius=round(GRIP * 100, 2), handle_length=round(200 * E0, 2), mass=v[4]) for i, v in DUMBBELLS.items()])
    d["plates"] = dict(stand=stand("Gym_PlateStack"), parts=[dict(at("Plate_%02d" % i), what=v[3], radius=round(v[0] * 100, 2), thickness=round(v[1] * 100, 2), mass=v[2])
                                                             for i, v in PLATES.items()])
    # drawn as it is, the 5 kg disc sticks 1.3 and 1.5 cm in the rims of both 20s behind the post: a place without that, against the back of the drum lid
    M, (_, t3, _, _), (r4, t4, _, _) = frames["Plate_03"], PLATES[3], PLATES[4]
    n = M.to_3x3() @ Vector((0, 0, 1))
    side = Vector((-n.y, n.x, 0)).normalized()
    u = n.cross(side) * -1 if n.cross(side).z < 0 else n.cross(side)
    c = M.translation + n * (t3 / 2 + t4 / 2 + 0.0005) + side * 0.06
    c += u * ((r4 * u.z + t4 / 2 * n.z + 0.001 - c.z) / u.z)
    F = move(*c) @ frame(n) @ rotm("Z", 30)
    d["plates"]["parts"][3]["without_overlap"] = dict(location=cm(F.translation), rotation_pitch_yaw_roll=rotator(F))
    return d


# -- bake apart, cut, export -----------------------------------------------------------------------------------------
_plain = kit._material


def _material(name):
    """The patterns follow the place where a part belongs, not the one where it is baked."""
    new = name not in bpy.data.materials
    m = _plain(name)
    if new:
        nt = m.node_tree
        at = nt.nodes.new("ShaderNodeAttribute")
        at.attribute_name = "rest"
        for l in [l for l in nt.links if l.from_node.type == "NEW_GEOMETRY" and l.from_socket.name == "Position"]:
            nt.links.new(at.outputs["Vector"], l.to_socket)
    return m


kit._material = _material


def export(ob, blocks=()):
    bpy.ops.object.select_all(action="DESELECT")
    made = []
    for i, pts in enumerate(blocks):
        b = bmesh.new()
        for p in pts:
            b.verts.new(p)
        bmesh.ops.convex_hull(b, input=b.verts)
        bmesh.ops.delete(b, geom=[v for v in b.verts if not v.link_faces], context="VERTS")
        me = bpy.data.meshes.new("UCX_%s_%02d" % (ob.name, i))
        b.to_mesh(me)
        b.free()
        o = bpy.data.objects.new(me.name, me)
        bpy.context.scene.collection.objects.link(o)
        made.append(o)
    for o in made + [ob]:
        o.select_set(True)
    bpy.context.view_layer.objects.active = ob
    bpy.ops.export_scene.fbx(filepath=os.path.join(kit.OUT, ob.name + ".fbx"), use_selection=True, apply_scale_options="FBX_SCALE_UNITS",
                             axis_forward="X", axis_up="Z", mesh_smooth_type="FACE", use_mesh_modifiers=True, add_leaf_bones=False, bake_anim=False)
    co = [v.co for v in ob.data.vertices]
    print("[G124] %s: %d tris, %s..%s, %d hulls %s" % (ob.name, sum(len(p.vertices) - 2 for p in ob.data.polygons), [round(min(c[i] for c in co), 3) for i in range(3)],
                                                       [round(max(c[i] for c in co), 3) for i in range(3)], len(made), [len(o.data.vertices) for o in made]))
    for o in made:
        bpy.data.objects.remove(o)


def finished(a, path):
    """The model as it was exported: its faces lie in the order the builder makes them, up to the last loose part."""
    last, old = max(f1 for _, _, _, f1 in a.moving), set(bpy.data.objects)
    a.bm.faces.ensure_lookup_table()
    mid = [f.calc_center_median() for f in a.bm.faces[:last]]
    a.bm.free()
    bpy.ops.import_scene.fbx(filepath=path, axis_forward="X", axis_up="Z")
    ob = next(o for o in bpy.data.objects if o not in old and o.type == "MESH")
    me = ob.data
    me.transform(ob.matrix_world)
    ob.matrix_world = Matrix()
    off = max((sum((me.vertices[v].co for v in p.vertices), Vector()) / len(p.vertices) - m).length for p, m in zip(me.polygons, mid))
    # a centimetre: newer Blenders number the faces of the rivets in another order
    assert len(me.polygons) > last and off < 0.01, "%s is not the whole model of G-27 (%d faces, %.4f m off)" % (path, len(me.polygons), off)
    return ob


def build(a, tex, whole=None):
    """a: the whole asset from gym; a.moving: its loose parts"""
    names = list(dict.fromkeys(m[0] for m in a.moving))
    mats = {n: M for n, M, _, _ in a.moving}
    owner = {i: n for n, _, f0, f1 in a.moving for i in range(f0, f1)}
    if whole:
        return cut(a.name, finished(a, whole), names, mats, owner, {n: Vector() for n in names})
    a.bm.faces.ensure_lookup_table()
    lay = a.bm.verts.layers.float_vector.new("rest")
    for v in a.bm.verts:
        v[lay] = v.co
    shift = {n: Vector(((i + 1) * APART, 0, 0)) for i, n in enumerate(names)}
    for n in names:
        for v in {v for i, o in owner.items() if o == n for v in a.bm.faces[i].verts}:
            v.co += shift[n]
    ob = a.finish(tex=tex, preview=False)
    ob.data.attributes.remove(ob.data.attributes["rest"])
    cut(a.name, ob, names, mats, owner, shift)


def cut(name, ob, names, mats, owner, shift):
    whole = ob.data
    ob.name = "whole"
    for n in [None] + names:
        me = whole.copy()
        b = bmesh.new()
        b.from_mesh(me)
        b.faces.ensure_lookup_table()
        bmesh.ops.delete(b, geom=[f for f in b.faces if owner.get(f.index) != n], context="FACES")
        if n:
            b.transform(mats[n].inverted() @ Matrix.Translation(-shift[n]))
        b.to_mesh(me)
        b.free()
        o = bpy.data.objects.new("SM_Dorm_Gym_" + n if n else name, me)
        bpy.context.scene.collection.objects.link(o)
        export(o, hulls(n) if n else ())


def main():
    argv = sys.argv[sys.argv.index("--") + 1:] if "--" in sys.argv else []
    opt = dict(x[2:].partition("=")[::2] for x in argv if x.startswith("--"))
    names = [x for x in argv if x in FULL] or list(FULL)
    base, frames = {k: dict(v) for k, v in STYLES.items()}, {}
    for nm in list(FULL) if "rest" in opt else names:
        STYLES.clear()
        STYLES.update({k: dict(v) for k, v in base.items()})
        a, tex, _, _ = FULL[nm]()
        frames.update({n: M for n, M, _, _ in a.moving})
        if nm in names and "rest-only" not in opt:
            if nm == "Gym_Sandbag" and "whole" not in opt:
                print("[G124] Gym_Sandbag left alone: it needs --whole=<G-27's FBX>, see above")
                continue
            build(a, int(opt.get("tex", tex)), opt.get("whole") if nm == "Gym_Sandbag" else None)
    if "rest" in opt:
        json.dump(rest(frames), open(opt["rest"], "w", encoding="utf-8"), indent=1)
        print("[G124]", opt["rest"])


if __name__ == "__main__":
    main()
