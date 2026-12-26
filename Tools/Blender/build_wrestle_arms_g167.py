"""
G-167: the drawn arms of the arm wrestling table are everybody's own arms now: the thick blunt hand of the shared body, its skin (M_Avatar: SkinTone), the sleeve of
the jumpsuit in the colour of the player's top (TintA), and a bare upper arm for tops without sleeves.
Grip, flesh and bones come from build_arm_wrestle_arms_g32.py (imported: two copies of the hand are pulled together and pressed flat where they touch), the paint from
character_kit_g50.py.

  blender -b --factory-startup -P Tools/Blender/build_wrestle_arms_g167.py -- [Clasp] [Open] [Grip] [solve] [look=<png>] [size=1024]
    solve   look for the grip again (else the last one from Saved/G161/armw.npz)
Writes SourceArt/Art/Characters/Rigged/SK_ArmW_<Kind>.fbx   (material slots: 0 skin, 1 sleeve, with the sheets of Top_Jumpsuit, 2 upper arm without a sleeve, same sheet as 0)
       SourceArt/Art/Characters/Rigged/Textures/T_ArmW_<Kind>_BC/N/ORM.png
"""
import math
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import bpy  # noqa: E402
import avatar_kit_g161 as AK  # noqa: E402
import build_arm_wrestle_arms_g32 as G  # noqa: E402
from avatar_kit_g161 import A, F, np  # noqa: E402
from avatar_body_g161 import SK  # noqa: E402
from mathutils import Vector  # noqa: E402

K, T = AK.K, AK.T
OUT = os.path.join(K.ROOT, "SourceArt", "Art", "Characters", "Rigged")
SHEETS = os.path.join(OUT, "Textures")
SLEEVE = os.path.join(AK.AV_OUT, "SK_Av_Top_Jumpsuit.fbx")
RED, DIRT, NAIL = K.hexc("#B9553A"), K.hexc("#3A2A1E"), K.hexc("#CF977C")
BIG = 1.2                                                                                           # the drawn arm against the body's


def sleeve_file():
    """In place of V3 in sleeve_mesh(): the shared body's jumpsuit, in metres where the bones are."""
    bpy.ops.wm.read_factory_settings(use_empty=True)
    bpy.ops.import_scene.fbx(filepath=SLEEVE)
    o = next(q for q in bpy.context.scene.objects if q.type == "MESH")
    if o.data.shape_keys:
        o.shape_key_clear()
    o.data.transform(o.matrix_world)
    x = np.array([v.co[:] for v in o.data.vertices])
    G.CUFF_CUT = float(x[:, 0].min() + .006)
    print("[ARMW] jumpsuit sleeve down to x %.3f" % x[:, 0].min())
    return next(q for q in bpy.context.scene.objects if q.type == "ARMATURE")


G.load_armature = sleeve_file


class Look:
    """Paint and relief of one arm; r, o: its hand frame in T space (cm)."""
    def __init__(self, flesh, r, o):
        self.f, self.r, self.o = flesh, r, o
        self.nails = []
        ends = [(flesh.fj[i, 2], flesh.fj[i, 3], -flesh.palmward(i, 2), G.FRAD[i, 3]) for i in range(4)] + [(flesh.tj[2], flesh.tj[3], -flesh.thumb_pal, G.TRAD[3])]
        for j2, j3, up, rad in ends:
            a = G.unit(j3 - j2)
            up = G.unit(up - a * (up @ a))
            hl, hw = .74 * rad + .12 * np.linalg.norm(j3 - j2), .72 * rad
            self.nails.append((j3 + a * (.60 * rad - hl) + up * rad, a, np.cross(a, up), up, hl, hw))

    def hand(self, P):
        return (np.asarray(P, np.float64) * 100 - self.o) @ self.r

    def nail(self, q):
        """(distance to the nearest nail's edge in cm, along -1..1, across -1..1, on that finger's back)"""
        e, x, y, near = np.full(len(q), 9.), np.zeros(len(q)), np.zeros(len(q)), np.zeros(len(q), bool)
        for c, a, s, up, hl, hw in self.nails:
            d = q - c
            u, v, h = d @ a / hl, d @ s / hw, d @ up
            k = ((np.abs(u) ** 2.6 + np.abs(v) ** 2.6) ** (1 / 2.6) - 1) * hw
            m = (np.linalg.norm(d, axis=1) < 2.2 * hl) & (h > -.95 * hw) & (k < e)
            e[m], x[m], y[m], near[m] = k[m], u[m], v[m], True
        return e, x, y, near

    def folds(self, q):
        return np.clip(self.f.creases(q) / .85, 0, 1) ** 7

    def warm(self, q):
        near = lambda c, r: np.exp(-((q - c) ** 2).sum(1) / (r * r))  # noqa: E731
        fl, w = self.f, np.zeros(len(q))
        for i in range(4):
            for c, r, k in ((fl.fj[i, 0] + np.array((0, 0, -1.4)), 1.7, .75), (fl.fj[i, 1] - fl.palmward(i, 1) * 1.2, 1.5, .9), (fl.fj[i, 2], 1.4, .6), (fl.fj[i, 3], 1.9, 1.)):
                w = np.maximum(w, k * near(c, r))
        for c, r, k in ((fl.tj[3], 2.1, 1.), (fl.tj[2], 1.9, .7), (fl.tj[1], 2.2, .6), (fl.elbow - fl.ax * 4., 4., .6)):
            w = np.maximum(w, k * near(c, r))
        return w

    def paint(self, c):
        q = self.hand(c.P)
        P = c.P
        c.P = P / F(BIG)                                                                            # the same grain as on the body
        base = T.skin(c, SK, 5)
        base = K.mix(base, (SK * (1 + .05 * (K.vnoise(c.P, 95, 36) - .5))[:, None]).astype(F), .5)
        palm = (G.step((c.S.astype(np.float64) @ self.r)[:, 2], .1, .8) * G.step(q[:, 0], -3., 2.)).astype(F)
        col = K.mix(base, base * A(1.13, 1.00, .95) + A(.03, .012, .008), palm * .5)
        col = K.mix(col, RED, (self.warm(q) * .42 * G.step(q[:, 0], -45., -20.)).astype(F))
        fold = self.folds(q).astype(F)
        col = K.mix(col, base * A(.60, .42, .34), fold * .55)
        e, x, y, near = self.nail(q)
        on = (G.step(e, .03, -.03) * near).astype(F)
        n = K.mix(NAIL, NAIL * A(1.08, 1.13, 1.16), (G.step(x - .22 * y * y, -.58, -.80) * .7).astype(F))
        n = K.mix(n, K.hexc("#D8C6A6"), (G.step(x + .14 * y * y, .80, .88) * .8).astype(F))
        n = K.mix(n, DIRT, (np.exp(-((x + .16 * y * y - .98) / .10) ** 2) * .65).astype(F))
        col = K.mix(col, n, on)
        col = K.mix(col, base * A(.55, .36, .28), (np.exp(-((e - .06) / .06) ** 2) * near * .75).astype(F))
        col = T.grime(col, c, np.full(len(P), .035, F), SK * .5, 30)
        r = dict(col=col, rough=(.50 - .24 * on + .05 * K.vnoise(c.P, 160, 3)).astype(F))
        c.P = P
        return r

    def detail(self, P):
        q = self.hand(P)
        e, x, _, near = self.nail(q)
        h = -.00075 * self.folds(q) + near * (G.step(e, .05, -.07) * (.0005 + .0006 * G.step(x, .1, 1.)) - .0009 * np.exp(-((e - .07) / .08) ** 2))
        return (h + .00014 * (K.vnoise(np.asarray(P / F(BIG), F), 420, 11) - .5)).astype(F)


def metres(field, r, o):
    """A field of the hand frame (cm) as a volume in T space (m)."""
    return lambda P: (np.asarray(field((np.asarray(P, np.float64) * 100 - o) @ r)) / 100).astype(F)


def unwrap(ob, dense):
    """Charts of the skin; dense: how many texels a face gets against the forearm's."""
    me = ob.data
    me.uv_layers.new(name="UVMap")
    bpy.context.view_layer.objects.active = ob
    ob.select_set(True)
    bpy.ops.object.mode_set(mode="EDIT")
    bpy.ops.mesh.select_mode(type="FACE")
    area = np.array([p.area for p in me.polygons])
    for d in np.unique(dense):
        bpy.ops.object.mode_set(mode="OBJECT")
        me.polygons.foreach_set("select", dense == d)
        bpy.ops.object.mode_set(mode="EDIT")
        bpy.ops.uv.smart_project(angle_limit=math.radians(62), island_margin=.0, area_weight=.4, correct_aspect=True, scale_to_bounds=False)
        bpy.ops.object.mode_set(mode="OBJECT")
        U = np.empty(len(me.loops) * 2, F)
        me.uv_layers["UVMap"].data.foreach_get("uv", U)
        U = U.reshape(-1, 3, 2)
        m = dense == d
        a, b = U[m][:, 1] - U[m][:, 0], U[m][:, 2] - U[m][:, 0]
        have = np.abs(a[:, 0] * b[:, 1] - a[:, 1] * b[:, 0]).sum() / 2
        U[m] = U[m] * F(d * math.sqrt(area[m].sum() / have))
        me.uv_layers["UVMap"].data.foreach_set("uv", U.ravel())
        bpy.ops.object.mode_set(mode="EDIT")
    bpy.ops.mesh.select_all(action="SELECT")
    bpy.ops.uv.select_all(action="SELECT")
    bpy.ops.uv.pack_islands(rotate=True, scale=True, margin_method="FRACTION", margin=.004)
    bpy.ops.object.mode_set(mode="OBJECT")
    U = np.empty(len(me.loops) * 2, F)
    me.uv_layers["UVMap"].data.foreach_get("uv", U)
    return U.reshape(-1, 3, 2)


def plain(name, V, Tr, N):
    me = bpy.data.meshes.new(name)
    me.from_pydata((V / 100).tolist(), [], Tr.tolist())
    me.polygons.foreach_set("use_smooth", np.ones(len(Tr), bool))
    me.normals_split_custom_set_from_vertices(N.tolist())
    me.update()
    o = bpy.data.objects.new(name, me)
    bpy.context.scene.collection.objects.link(o)
    return o


def arm(kind, flesh, r, o, elbow, shoulder, field, other=None, left=False, size=2048):
    """Skin, sleeve and upper arm in one mesh on three bones, built as a right arm in T space (cm)."""
    name = "SK_ArmW_" + kind
    sv, st, sn, suv, _ = G.sleeve_mesh(elbow, shoulder)                                             # empties the scene, so it goes first
    for q in list(bpy.context.scene.objects):
        bpy.data.objects.remove(q)
    v, t, n, *_ = G.skin_mesh(flesh, field, other)
    V, Tr, N = v @ r.T + o, t[:, ::-1], n @ r.T                                                      # the hand frame is left-handed
    # one surface from the finger tips to the shoulder; from deep in the sleeve on it is a slot of its own, hidden while a sleeve is worn
    m, up, fore = v[t].mean(1) - flesh.elbow, G.unit(flesh.shoulder - flesh.elbow), G.unit(-flesh.elbow)
    high, along = m @ up, np.clip(m @ fore, 0, None)
    pid = ((high > 10.) & (np.linalg.norm(m - high[:, None] * up, axis=1) < np.linalg.norm(m - along[:, None] * fore, axis=1))).astype(np.int32)
    x = v[:, 0][t].mean(1)
    ob = plain(name, V, Tr, N)
    U = unwrap(ob, np.where(pid == 1, .75, np.where(x > -2, 1.7, 1.)))
    # ---- paint
    look = Look(flesh, r, o)
    box = ((-.80, -.60, .50), (.40, .60, 1.10))
    kit = object.__new__(K.Character) if hasattr(K, "Character") else object.__new__(AK.Avatar)
    kit.cx, kit.masks, kit.name = 0., (), "ArmW_" + kind
    kit.ghosts = [] if other is None else [K.Part("other", metres(other, r, o), box, None)]
    skin = K.Part("skin", metres(field, r, o), box, look.paint, detail=look.detail, shade=.85)
    K.TEX = SHEETS
    kit._paint(ob, [(None, None, None, skin)], np.zeros(len(Tr), np.int32), size, lambda *q: print("[ARMW]", kind, *q))
    # ---- one mesh
    V2, N2, T2, S2 = np.concatenate([V, sv]), np.concatenate([N, sn]), np.concatenate([Tr, st + len(V)]), np.concatenate([U, suv])
    slot = np.concatenate([np.where(pid == 1, 2, 0), np.ones(len(st), int)])
    W = G.weights(V2, shoulder, elbow, o, r[:, 0])
    joints = [shoulder, elbow, o, o + r[:, 0] * 10]
    if left:
        V2, N2, T2, S2 = V2 * (1, -1, 1), N2 * (1, -1, 1), T2[:, ::-1], S2[:, ::-1]
        joints = [j * (1, -1, 1) for j in joints]
    used = np.unique(T2)
    back = np.full(len(V2), -1)
    back[used] = np.arange(len(used))
    V2, N2, W, T2 = V2[used], N2[used], W[used], back[T2]
    bpy.data.objects.remove(ob)
    ob = plain(name, V2, T2, N2)
    me = ob.data
    me.uv_layers.new(name="UVMap").data.foreach_set("uv", S2.astype(F).ravel())
    for q in ("Skin", "Sleeve", "Bare"):
        me.materials.append(bpy.data.materials.new("M_ArmW_" + q))
    me.polygons.foreach_set("material_index", slot)
    rig = bpy.data.objects.new("Armature", bpy.data.armatures.new("Armature"))
    bpy.context.scene.collection.objects.link(rig)
    bpy.context.view_layer.objects.active = rig
    bpy.ops.object.mode_set(mode="EDIT")
    prev = None
    for bn_, p, q in zip(("Arm", "ForeArm", "Hand"), joints, joints[1:]):
        eb = rig.data.edit_bones.new(bn_)
        eb.head, eb.tail = Vector(p) / 100, Vector(q) / 100
        eb.align_roll(Vector((0, 0, 1)))
        eb.parent = prev
        prev = eb
    bpy.ops.object.mode_set(mode="OBJECT")
    for k, bn_ in enumerate(("Arm", "ForeArm", "Hand")):
        g = ob.vertex_groups.new(name=bn_)
        w = W[:, k].round(3)
        for val in np.unique(w[w > .004]):
            g.add(np.nonzero(w == val)[0].tolist(), float(val), "REPLACE")
    ob.parent = rig
    ob.modifiers.new("Armature", "ARMATURE").object = rig
    bpy.ops.object.select_all(action="DESELECT")
    rig.select_set(True)
    ob.select_set(True)
    bpy.context.view_layer.objects.active = rig
    bpy.ops.export_scene.fbx(filepath=os.path.join(OUT, name + ".fbx"), use_selection=True, object_types={"ARMATURE", "MESH"}, add_leaf_bones=False, bake_anim=False,
                             mesh_smooth_type="FACE", axis_forward="-Y", axis_up="Z", apply_scale_options="FBX_SCALE_ALL", path_mode="STRIP")
    print("[ARMW] %s: %d tris (skin %d, sleeve %d, bare %d); unreal shoulder %s elbow %s wrist %s" % (
        name, len(T2), (slot == 0).sum(), (slot == 1).sum(), (slot == 2).sum(), *(G.unreal(q) for q in joints[:3])), flush=True)


def whole(*a):
    fl = G.Flesh(*a)
    fl.bare = True
    return fl


def main(kinds, solve, size):
    file = os.path.join(AK.SAVE, "armw.npz")
    if solve or not os.path.exists(file):
        q = G.solve_clasp() + G.solve_peg()
        np.savez(file, **{"q%d" % i: v for i, v in enumerate(q)})
    z = np.load(file)
    p, r, o, p2, r2, o2, elbow2, shoulder2 = (z["q%d" % i] for i in range(8))
    el, sh, side = G.to_hand(r, o, G.ELBOW), G.to_hand(r, o, G.SHOULDER_R), (G.SHOULDER_R - G.ELBOW) @ r
    if "Clasp" in kinds:
        fl = whole(p, el, sh, side)
        other = lambda w: fl(G.to_hand(r, o, w @ G.SPIN))  # noqa: E731
        arm("Clasp", fl, r, o, G.ELBOW, G.SHOULDER_R, G.pressed(fl, r, o, other, G.PAD_TOP), lambda x: other(x @ r.T + o), size=size)
    if "Open" in kinds:
        fl = whole(G.open_pose(p), el, sh, side)
        arm("Open", fl, r, o, G.ELBOW, G.SHOULDER_R, G.pressed(fl, r, o, None, G.PAD_TOP), size=size // 2)
    if "Grip" in kinds:
        fl = whole(p2, G.to_hand(r2, o2, elbow2), G.to_hand(r2, o2, shoulder2), (shoulder2 - elbow2) @ r2)
        peg = G.MIRROR @ G.PEG

        def rod(x):
            w = x @ r2.T + o2
            return np.hypot(w[:, 0] - peg[0], w[:, 1] - peg[1]) - G.PEG_R

        def field(x):
            x = np.asarray(x, float)
            return G.smax(fl(x), -rod(x) + .01, .12)
        arm("Grip", fl, r2, o2, elbow2, shoulder2, field, rod, left=True, size=size // 2)


def picture(path):
    """The finished files: both players' hands, dressed and with a bare arm, close and from the player's eyes."""
    bpy.ops.wm.read_factory_settings(use_empty=True)
    sc = bpy.context.scene
    jump = {k: os.path.join(AK.AV_OUT, "Textures", "T_Av_Top_Jumpsuit_%s.png" % k) for k in ("BC", "N", "ORM")}
    shown = {}
    for kind in ("Clasp", "Open", "Grip"):
        have = set(sc.objects)
        bpy.ops.import_scene.fbx(filepath=os.path.join(OUT, "SK_ArmW_%s.fbx" % kind))
        o = next(q for q in sc.objects if q not in have and q.type == "MESH")
        mats = [bpy.data.materials.new("m%s%d" % (kind, i)) for i in range(3)]
        for i, m in enumerate(mats):
            K.textured(m, jump if i == 1 else {k: os.path.join(SHEETS, "T_ArmW_%s_%s.png" % (kind, k)) for k in ("BC", "N", "ORM")})
        for dressed in (True, False):
            for turned in (False, True):
                c = o.copy()
                c.data = o.data.copy()
                c.modifiers.clear()
                c.parent = None
                bm = __import__("bmesh").new()
                bm.from_mesh(c.data)
                drop = 2 if dressed else 1
                __import__("bmesh").ops.delete(bm, geom=[q for q in bm.faces if q.material_index == drop], context="FACES")
                bm.to_mesh(c.data)
                bm.free()
                for i, q in enumerate(mats):
                    c.data.materials[i] = q
                c.matrix_world = __import__("mathutils").Matrix.Rotation(math.pi if turned else 0, 4, "Z") @ o.matrix_world
                sc.collection.objects.link(c)
                shown[kind, dressed, turned] = c
        o.hide_render = True
    render(path, shown)


def render(path, shown):
    sc = bpy.context.scene
    cam = bpy.data.objects.new("c", bpy.data.cameras.new("c"))
    cam.data.clip_start = .01
    sc.collection.objects.link(cam)
    sc.camera = cam
    for loc, e, size in (((-.9, -1.3, 2.1), 34, 1.0), ((1.2, -.8, 1.5), 16, 1.2), ((.2, 1.5, 1.9), 26, 1.0)):
        l = bpy.data.objects.new("l", bpy.data.lights.new("l", "AREA"))
        l.data.energy, l.data.size, l.location = e, size, loc
        l.rotation_euler = (Vector((0, 0, .85)) - Vector(loc)).to_track_quat("-Z", "Y").to_euler()
        sc.collection.objects.link(l)
    w = sc.world = bpy.data.worlds.new("w")
    w.use_nodes = True
    next(q for q in w.node_tree.nodes if q.type == "BACKGROUND").inputs[0].default_value = (.30, .32, .35, 1)
    sc.render.engine = "CYCLES"
    p = bpy.context.preferences.addons["cycles"].preferences
    p.compute_device_type = "OPTIX"
    p.get_devices()
    for d in p.devices:
        d.use = d.type == "OPTIX"
    sc.cycles.device, sc.cycles.samples, sc.cycles.use_denoising = "GPU", 32, True
    sc.view_settings.view_transform = "Standard"
    sc.render.resolution_x, sc.render.resolution_y = 640, 520
    c = Vector((0, 0, .865))
    both = lambda k, d: [(k, d, False), (k, d, True)]  # noqa: E731
    shots = [(both("Clasp", True), c + Vector((0, -.62, .05)), c, 30), (both("Clasp", True), c + Vector((-.42, -.42, .22)), c, 30), ([("Clasp", True, False), ("Grip", True, False), ("Clasp", False, True)], Vector((-.62, 0, 1.18)), Vector((.02, .02, .80)), 72),
             ([("Open", True, False), ("Grip", True, False)], Vector((-.62, 0, 1.18)), Vector((-.1, 0, .78)), 72), ([("Clasp", False, False), ("Grip", False, False)], Vector((-.2, -1.0, 1.05)), Vector((-.28, 0, .78)), 40),
             ([("Grip", True, False)], Vector((.22, -.02, .98)), Vector((-.27, .28, .68)), 28)]
    tiles = []
    for i, (on, eye, at, fov) in enumerate(shots):
        for k, o in shown.items():
            o.hide_render = k not in on
        cam.location, cam.data.angle = eye, math.radians(fov)
        cam.rotation_euler = (at - eye).to_track_quat("-Z", "Y").to_euler()
        sc.render.filepath = os.path.join(os.path.dirname(path), "_t.png")
        bpy.ops.render.render(write_still=True)
        im = bpy.data.images.load(sc.render.filepath, check_existing=False)
        tiles.append(np.array(im.pixels[:], F).reshape(im.size[1], im.size[0], 4))
        bpy.data.images.remove(im)
    a = np.concatenate([np.concatenate(tiles[3:], 1), np.concatenate(tiles[:3], 1)], 0)
    K.save_png(a, path)
    print("[ARMW] picture", path)


if __name__ == "__main__":
    a = T.ARGS
    kinds = [k for k in ("Clasp", "Open", "Grip") if k in a]
    size = next((int(q[5:]) for q in a if q.startswith("size=")), 2048)
    if kinds or not any(q.startswith("look=") for q in a):
        main(kinds or ["Clasp", "Open", "Grip"], "solve" in a, size)
    for q in a:
        if q.startswith("look="):
            picture(q[5:])
