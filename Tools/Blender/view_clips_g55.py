"""G-55: every clip of the prisoner on one sheet, body and hands. The skin is computed here like the engine does it.
  blender -b --python view_clips_g55.py -- out=<folder> [body=SK_Prisoner_G50_1.fbx] [dir=<folder of the clips>] [only=Run,Walk] [at=.1,.45,.8] [per=5] [px=95]
"""
import glob
import math
import os
import sys

import bpy
import numpy as np
from mathutils import Matrix

R = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
ART = os.path.join(R, "SourceArt", "Art", "Characters")
O = dict(a.split("=", 1) for a in sys.argv[sys.argv.index("--") + 1:])
OUT, DIR = os.path.abspath(O["out"]), O.get("dir", os.path.join(ART, "Rigged"))
BODY = O.get("body", os.path.join(ART, "G50", "SK_Prisoner_G50_1.fbx"))
AT = [float(x) for x in O.get("at", ".1,.45,.8").split(",")]
F = np.float32


def fbx(path):
    old = set(bpy.data.objects)
    bpy.ops.import_scene.fbx(filepath=path)
    return [o for o in bpy.data.objects if o not in old]


def unscaled(m):
    m = np.array(m, np.float64)
    m[:3, :3] /= np.linalg.norm(m[:3, :3], axis=0)
    return m


bpy.ops.wm.read_factory_settings(use_empty=True)
sc = bpy.context.scene
new = fbx(BODY)
arm = next(o for o in new if o.type == "ARMATURE")
ob = max((o for o in new if o.type == "MESH"), key=lambda o: len(o.data.vertices))
bones = [b.name for b in arm.data.bones]
inv = {b.name: np.linalg.inv(unscaled(arm.matrix_world @ b.matrix_local)) for b in arm.data.bones}
up = {b.name: b.parent.name if b.parent else None for b in arm.data.bones}


def pose(a):
    """Every bone of a clip in the world. Elbow, wrist and fingers sit where the body has them, as in the engine since G-58 (lengths from the mesh)."""
    G = {b: unscaled(a.matrix_world @ a.pose.bones[b].matrix) for b in bones if b in a.pose.bones}
    out = {}
    for b in bones:                                                                                # parents come first
        if b not in G:
            continue
        q = up[b]
        if q not in out:
            out[b] = G[b]
            continue
        loc = np.linalg.inv(G[q]) @ G[b]
        if "ForeArm" in b or "Hand" in b:
            loc[:3, 3] = (inv[q] @ np.linalg.inv(inv[b]))[:3, 3]
        out[b] = out[q] @ loc
    return out


me = ob.data
co = np.empty(len(me.vertices) * 3, F)
me.vertices.foreach_get("co", co)
co = np.c_[co.reshape(-1, 3), np.ones(len(me.vertices))] @ np.array(ob.matrix_world).T
W = np.zeros((len(co), len(bones)), F)
gi = {g.index: bones.index(g.name) for g in ob.vertex_groups if g.name in bones}
for v in me.vertices:
    for g in v.groups:
        if g.group in gi:
            W[v.index, gi[g.group]] = g.weight
W /= np.maximum(W.sum(1, keepdims=True), 1e-6)
ob.modifiers.clear()
ob.vertex_groups.clear()
ob.parent, ob.matrix_world = None, Matrix()
bc = [O["tex"]] if "tex" in O else sorted(glob.glob(os.path.join(ART, "G50", "Textures", "*Prisoner_G50_1*BC*")))
mat = bpy.data.materials.new("m")
mat.use_nodes = True
t = mat.node_tree.nodes.new("ShaderNodeTexImage")
if bc:
    t.image = bpy.data.images.load(bc[0])
mat.node_tree.nodes.active = t
me.materials.clear()
me.materials.append(mat)
for o in new:
    if o is not ob:
        bpy.data.objects.remove(o)
hand = {s: W[:, [i for i, b in enumerate(bones) if s + "Hand" in b]].sum(1) > .5 for s in ("Right", "Left")}


def copy(V, at, keep=None):
    m = me.copy()
    m.vertices.foreach_set("co", (V + np.array(at, F)).astype(F).ravel())
    if keep is not None:
        import bmesh
        b = bmesh.new()
        b.from_mesh(m)
        b.verts.ensure_lookup_table()
        bmesh.ops.delete(b, geom=[v for v in b.verts if not keep[v.index]], context="VERTS")
        b.to_mesh(m)
    m.update()
    sc.collection.objects.link(bpy.data.objects.new("c", m))


def label(text, at, size):
    c = bpy.data.curves.new("t", "FONT")
    c.body, c.size = text, size
    o = bpy.data.objects.new("t", c)
    o.location, o.rotation_euler = at, (math.pi / 2, 0, 0)
    sc.collection.objects.link(o)


def shoot(path, w, h, px):
    cam = bpy.data.objects.new("cam", bpy.data.cameras.new("cam"))
    sc.collection.objects.link(cam)
    cam.data.type, cam.data.ortho_scale, cam.data.clip_end = "ORTHO", max(w, h), 500
    cam.location, cam.rotation_euler = (w / 2, -60, -h / 2), (math.pi / 2, 0, 0)
    sc.camera, sc.render.engine = cam, "BLENDER_WORKBENCH"
    s = sc.display.shading
    s.light, s.color_type, s.show_cavity, s.cavity_type = "STUDIO", "TEXTURE", True, "BOTH"
    sc.view_settings.view_transform = "Standard"
    sc.render.resolution_x, sc.render.resolution_y = int(w * px), int(h * px)
    sc.render.filepath = path
    bpy.ops.render.render(write_still=True)
    for o in list(sc.objects):
        if o is not ob:
            bpy.data.objects.remove(o)


clips = sorted(glob.glob(os.path.join(DIR, "Anim_Prisoner_V3_*.fbx")))
if "only" in O:
    clips = [c for c in clips if os.path.basename(c)[17:-4] in O["only"].split(",")]
yaw = np.array(Matrix.Rotation(math.radians(-32), 3, "Z"))
got = {}
for c in clips:
    n = fbx(c)
    a = next(o for o in n if o.type == "ARMATURE")
    f0, f1 = a.animation_data.action.frame_range
    P = []
    for at in AT:
        sc.frame_set(int(round(f0 + (f1 - f0) * at)))
        bpy.context.view_layer.update()
        G = pose(a)
        M = np.stack([G[b] @ inv[b] if b in G else np.eye(4) for b in bones])
        P.append(((np.einsum("vb,bij,vj->vi", W, M, co)[:, :3]).astype(F), {s: G["mixamorig:%sHand" % s] for s in hand}))
    got[os.path.basename(c)[17:-4]] = (P, f1 - f0)
    for o in n:
        bpy.data.objects.remove(o)
ob.hide_render = True
names, per, px = list(got), int(O.get("per", 5)), int(O.get("px", 95))
page, cw = per * 5, 1.35 * len(AT) + .15
for pg in range(0, len(names), page):
    part = names[pg:pg + page]
    for i, n in enumerate(part):
        cx, cz = (i % per) * cw, -(i // per) * 2.15
        label("%s  %.1fs" % (n, got[n][1] / 30), (cx + .1, -5, cz - .16), .17)
        for k, (V, _) in enumerate(got[n][0]):
            V = V @ yaw.T
            mid = (V.min(0) + V.max(0)) / 2
            copy(V, (cx + .75 + k * 1.35 - mid[0], -mid[1], cz - 2.05 - min(V[:, 2].min(), 0)))
    shoot(os.path.join(OUT, "clips_%d.png" % (pg // page + 1)), cw * per, 2.15 * math.ceil(len(part) / per), px)
# hands at the middle frame: back of the hand and palm, right then left
for i, n in enumerate(names):
    V, H = got[n][0][len(AT) // 2]
    cx, cz = (i % 6) * 1.5, -(i // 6) * .48
    label(n, (cx + .02, -5, cz - .05), .05)
    k = 0
    for s in ("Right", "Left"):
        P = (np.c_[V, np.ones(len(V))] @ np.linalg.inv(H[s]).T)[:, :3]          # x across, y along the fingers, z out of the hand
        for turn in (0, math.pi):
            q = P @ np.array(Matrix.Rotation(math.radians(90), 3, "X") @ Matrix.Rotation(turn, 3, "Y")).T
            q = P @ np.array(Matrix(((math.cos(turn), 0, math.sin(turn)), (math.sin(turn), 0, -math.cos(turn)), (0, 1, 0)))).T
            copy(q, (cx + .2 + k * .36, 0, cz - .36), hand[s])
            k += 1
shoot(os.path.join(OUT, "hands.png"), 9, .48 * math.ceil(len(names) / 6), 270)
print("OK", len(names), "clips")
