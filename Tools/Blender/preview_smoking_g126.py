"""G-126: pictures of the smoking clips on both bodies, skinned as the engine does it. Used by build_smoking_anims_g126.py (out=<folder>).

sheet=ilk       the cigarette in the hand, near; standing and on the sofa
sheet=moments   every clip at its important moments, both bodies
sheet=near      the mouth and the fingers, near
sheet=gap       only numbers: how far the lips are from the filter when Draw lies over other clips
"""
import math
import os

import bpy
import numpy as np
from mathutils import Matrix, Vector

S = None                                                                                           # build_smoking_anims_g126
FILES = {"Koca": "SK_Prisoner_G50_1", "Zargana": "SK_Zargana"}


class Body:
    def __init__(self, who):
        art = os.path.join(S.base.ROOT, "SourceArt", "Art", "Characters", "G50")
        old = set(bpy.data.objects)
        bpy.ops.import_scene.fbx(filepath=os.path.join(art, FILES[who] + ".fbx"))
        new = [o for o in bpy.data.objects if o not in old]
        arm = next(o for o in new if o.type == "ARMATURE")
        ob = max((o for o in new if o.type == "MESH"), key=lambda o: len(o.data.vertices))
        self.names = [b.name for b in arm.data.bones]
        self.up = {b.name: b.parent.name if b.parent else None for b in arm.data.bones}
        self.inv = np.array([np.linalg.inv(S.R.unscaled(arm.matrix_world @ b.matrix_local)) for b in arm.data.bones])
        me = self.me = ob.data.copy()
        n = len(me.vertices)
        co = np.empty(n * 3, np.float32)
        me.vertices.foreach_get("co", co)
        self.co = np.c_[co.reshape(-1, 3), np.ones(n)] @ np.array(ob.matrix_world).T
        W = np.zeros((n, len(self.names)), np.float32)
        gi = {g.index: self.names.index(g.name) for g in ob.vertex_groups if g.name in self.names}
        for v in me.vertices:
            for g in v.groups:
                if g.group in gi:
                    W[v.index, gi[g.group]] = g.weight
        self.W = W / np.maximum(W.sum(1, keepdims=True), 1e-6)
        me.materials.clear()
        me.materials.append(image_mat("T_" + FILES[who][3:], os.path.join(art, "Textures", "T_%s_BC.png" % FILES[who][3:])))
        for o in new:
            bpy.data.objects.remove(o)

    def skin(self, G):
        return np.einsum("vb,bij,vj->vi", self.W, G @ self.inv, self.co)[:, :3].astype(np.float32)

    def show(self, G, at=(0, 0, 0)):
        m = self.me.copy()
        m.vertices.foreach_set("co", (self.skin(G) + np.array(at, np.float32)).ravel())
        m.update()
        o = bpy.data.objects.new("b", m)
        bpy.context.scene.collection.objects.link(o)


def image_mat(name, path=None, colour=None):
    if name in bpy.data.materials:
        return bpy.data.materials[name]
    m = bpy.data.materials.new(name)
    m.use_nodes = True
    t = m.node_tree.nodes.new("ShaderNodeTexImage")
    if path:
        t.image = bpy.data.images.load(path)
    else:
        t.image = bpy.data.images.new(name, 4, 4)
        t.image.pixels = list(colour + (1,)) * 16
        t.image.pack()
    m.node_tree.nodes.active = t
    return m


def lay(names, up, low, top, root):
    """The clip `top` from the bone root down over the pose `low`, as the engine lays it (local transforms)"""
    ix = {n: i for i, n in enumerate(names)}
    out, on = low.copy(), set()
    for i, n in enumerate(names):
        p = up[n]
        if n == S.PRE + root or p in on:
            on.add(n)
            out[i] = out[ix[p]] @ np.linalg.inv(top[ix[p]]) @ top[i]
    return out


_props = {}


def prop_mesh(kind):
    """Real models when they are made, plain shapes until then; metres, z up, x front"""
    if kind in _props:
        return _props[kind]
    path = os.path.join(S.base.ROOT, "SourceArt", "Art", "Props", "Smoking", {"cig": "SM_Cigarette", "pack": "SM_CigPack_Samsun", "lighter": "SM_Lighter", "flame": "SM_Lighter_Flame"}[kind] + ".fbx")
    if os.path.exists(path) and "plain" not in S.O:
        old = set(bpy.data.objects)
        bpy.ops.import_scene.fbx(filepath=path)
        new = [o for o in bpy.data.objects if o not in old]
        ob = next(o for o in new if o.type == "MESH")
        me = ob.data.copy()
        me.transform(ob.matrix_world)
        for o in new:
            bpy.data.objects.remove(o)
        tex = {"cig": "Props/Smoking/Textures/T_Cigarette_BC.png", "pack": "DormIsland/Canteen/Textures/T_CanteenGoods_BC.png", "lighter": "Props/Smoking/Textures/T_Lighter_BC.png"}.get(kind)
        me.materials.clear()
        me.materials.append(image_mat("t_" + kind, os.path.join(S.base.ROOT, "SourceArt", "Art", *tex.split("/"))) if tex else image_mat("flame", colour=(1.0, .62, .12)))
        _props[kind] = [me]
        return _props[kind]

    def tube(r, z0, z1, colour, n=18):
        me = bpy.data.meshes.new(kind)
        p = [(r * math.cos(S.TAU * i / n), r * math.sin(S.TAU * i / n), z) for z in (z0, z1) for i in range(n)]
        me.from_pydata(p, [], [[i, (i + 1) % n, n + (i + 1) % n, n + i] for i in range(n)] + [list(range(n))[::-1], list(range(n, 2 * n))])
        return dress(me, colour)

    def box(size, at, colour):
        me = bpy.data.meshes.new(kind)
        p = [(x * size[0] + at[0], y * size[1] + at[1], z * size[2] + at[2]) for x in (-.5, .5) for y in (-.5, .5) for z in (-.5, .5)]
        me.from_pydata(p, [], [[0, 1, 3, 2], [4, 6, 7, 5], [0, 4, 5, 1], [2, 3, 7, 6], [0, 2, 6, 4], [1, 5, 7, 3]])
        return dress(me, colour)

    def dress(me, colour):
        me.uv_layers.new()
        me.materials.append(image_mat("c%s" % (colour,), colour=colour))
        return me
    L, Rr = S.CIG_L, S.CIG_R
    _props[kind] = {"cig": lambda: [tube(Rr, 0, .032, (.80, .50, .22)), tube(Rr, .032, L, (.93, .92, .88)), tube(Rr * .9, L, L + .006, (.35, .33, .32))],
                    "pack": lambda: [box((.0304, .0798, .0746), (0, 0, .0373), (.15, .60, .58)), box((.038, .0798, .0304), (-.034, 0, .0898), (.12, .48, .46)), box((.022, .070, .032), (0, 0, .0906), (.80, .50, .22))],
                    "lighter": lambda: [box((.0173, .0505, .049), (0, 0, 0), (.75, .56, .22)), box((.012, .022, .018), (0, -.002, .0335), (.6, .6, .62)), box((.0173, .034, .024), (0, .042, .029), (.75, .56, .22))],
                    "flame": lambda: [tube(.004, 0, .022, (1.0, .62, .12))]}[kind]()
    return _props[kind]


def put(kind, M, at=(0, 0, 0)):
    for me in prop_mesh(kind):
        o = bpy.data.objects.new(kind, me)
        bpy.context.scene.collection.objects.link(o)
        o.matrix_world = Matrix.Translation(at) @ Matrix(M.tolist())


def props(rig, name, f, g):
    """[(what, 4x4)] in the hands at that frame"""
    out = []
    cig = lambda: ("cig", S.prop(rig, g, "smoke", "Right", -S.CIG_GRIP))
    if name in ("Smoke_Hold", "Smoke_Draw", "Smoke_Light", "Smoke_Blow", "Smoke_Cough") or name == "Smoke_TakeOut" and f >= 12 or name == "Smoke_Flick" and f <= S.LEAVES:
        out.append(cig())
    if name == "Smoke_TakeOut" and 2 <= f <= 27:
        out.append(("pack", S.prop(rig, g, "packHold", "Left")))
    if name == "Smoke_Light" and 4 <= f <= 41:
        M = S.prop(rig, g, "lighter", "Left")
        out.append(("lighter", M))
        if S.FLAME[0] <= f <= S.FLAME[1]:
            out.append(("flame", M @ np.array(Matrix.Translation(S.WICK))))
    return out


def solid(size, at, colour, turn=None):
    bpy.ops.mesh.primitive_cube_add(size=1)
    o = bpy.context.object
    o.data.materials.append(image_mat("c%s" % (colour,), colour=colour))
    o.matrix_world = Matrix.Translation(at) @ (turn if turn else Matrix()) @ Matrix.Diagonal((*size, 1))


def shoot(out, file, shots, px=(420, 620), cols=0):
    """shots: (draw(), camera target, direction to the camera, height of the view in metres)"""
    sc = bpy.context.scene
    keep, tiles = set(sc.objects), []
    cam = bpy.data.objects.get("cam")
    for draw, at, d, tall in shots:
        draw()
        d = Vector(d).normalized()
        cam.location = Vector(at) + d * 3
        cam.rotation_euler = (-d).to_track_quat("-Z", "Y").to_euler()
        sc.render.resolution_x, sc.render.resolution_y = px
        cam.data.ortho_scale = tall * max(px) / px[1]
        sc.render.filepath = os.path.join(out, "_tile.png")
        bpy.ops.render.render(write_still=True)
        im = bpy.data.images.load(sc.render.filepath, check_existing=False)
        tiles.append(np.array(im.pixels[:], np.float32).reshape(px[1], px[0], 4))
        bpy.data.images.remove(im)
        for o in [o for o in sc.objects if o not in keep]:
            bpy.data.objects.remove(o)
    cols = cols or len(tiles)
    while len(tiles) % cols:
        tiles.append(np.zeros_like(tiles[0]))
    a = np.concatenate([np.concatenate(tiles[i:i + cols], 1) for i in range(0, len(tiles), cols)][::-1], 0)
    a[..., :3] = a[..., :3] * a[..., 3:] + .30 * (1 - a[..., 3:])
    a[..., 3] = 1
    im = bpy.data.images.new("o", a.shape[1], a.shape[0])
    im.pixels = a.ravel()
    im.filepath_raw, im.file_format = os.path.join(out, file), "PNG"
    im.save()
    os.remove(os.path.join(out, "_tile.png"))
    print("[SHEET]", file)


def run(module, out):
    global S
    S = module
    rig = S.setup()
    clips = {(n, w): S.make(rig, n, w) for n in S.CLIPS for w in (FILES if n in S.OWN else ("Koca",))}
    get = lambda n, w: clips[(n, w)] if (n, w) in clips else clips[(n, "Koca")]
    low = {n: S.R.read_clip(os.path.join(S.RIGGED, "Anim_Prisoner_V3_%s.fbx" % n), rig.names) for n in ("Idle", "Walk", "Run", "Crouch_Idle", "Sit_Sofa", "Sit_Bar")}
    up = {n: rig.names[p] if p >= 0 else None for n, p in zip(rig.names, rig.par)}
    ix = {n: i for i, n in enumerate(rig.names)}
    want = S.O.get("sheet", "ilk,moments,near,gap").split(",")
    if "gap" in want:
        head = ix[S.PRE + "Head"]
        for who in FILES:
            top = get("Smoke_Draw", who)[0]
            for n, G in low.items():
                d = []
                for g in G:
                    P = lay(rig.names, up, g, top, "RightShoulder")
                    end = S.prop(rig, P, "smoke", "Right", -S.CIG_GRIP)[:3, 3]
                    lip = (g[head] @ np.linalg.inv(rig.rest[head]) @ np.append(np.array(S.MOUTH[who]), 1))[:3]
                    d.append(np.linalg.norm(end - lip) * 100)
                print("[GAP] %-8s Draw over %-12s filter to lips %.1f .. %.1f cm, mean %.1f" % (who, n, min(d), max(d), np.mean(d)))
    if set(want) == {"gap"}:
        return
    rig.arm.hide_render = True
    sc = bpy.context.scene
    bodies = {w: Body(w) for w in FILES}
    cam = bpy.data.objects.new("cam", bpy.data.cameras.new("cam"))
    sc.collection.objects.link(cam)
    sc.camera, cam.data.type, cam.data.clip_start = cam, "ORTHO", .01
    sc.render.engine = "BLENDER_WORKBENCH"
    s = sc.display.shading
    s.light, s.color_type, s.show_cavity, s.cavity_type = "STUDIO", "TEXTURE", True, "BOTH"
    sc.view_settings.view_transform = "Standard"
    sc.render.film_transparent = True

    def figure(who, name, f, under="Idle", uf=0, seat=None):
        """Right arm clips lie over the clip under them, the others over the legs"""
        def draw():
            root = "RightShoulder" if name in ("Smoke_Hold", "Smoke_Draw") else "Spine"
            P = lay(rig.names, up, low[under][uf % len(low[under])], get(name, who)[f], root)
            bodies[who].show(P)
            for kind, M in props(rig, name, f, P):
                put(kind, M)
            if seat:
                solid((.80, .56, .24), (S.CX, .05, .31), (.45, .08, .12))
                solid((.80, .20, .62), (S.CX, .43, .62), (.55, .10, .16), Matrix.Rotation(-.14, 4, "X"))
            solid((1.0, 1.2, .02), (S.CX, 0, -.01), (.25, .22, .2))
        return draw

    def cig_at(who, name, f, under="Idle", uf=0):
        root = "RightShoulder" if name in ("Smoke_Hold", "Smoke_Draw") else "Spine"
        P = lay(rig.names, up, low[under][uf], get(name, who)[f], root)
        M = S.prop(rig, P, "smoke", "Right")
        return Vector(M[:3, 3])
    F, SIDE, HALF, BACK3 = (0, -1, .08), (-1, -.05, .05), (-.75, -1, .25), (.8, -1, .2)
    mid = (S.CX, -.12, .84)
    if "ilk" in want:
        h = cig_at("Koca", "Smoke_Hold", 0)
        shoot(out, "ilk.png", [(figure("Koca", "Smoke_Hold", 0), h, (-.6, -1, .55), .30), (figure("Koca", "Smoke_Hold", 0), h, (-1, .25, .3), .30),
                               (figure("Koca", "Smoke_Hold", 0), mid, HALF, 1.75), (figure("Koca", "Smoke_Draw", 0), mid, HALF, 1.75),
                               (figure("Koca", "Smoke_Hold", 0, "Sit_Sofa", 10, True), (S.CX, -.1, .62), HALF, 1.35), (figure("Koca", "Smoke_Draw", 0, "Sit_Sofa", 10, True), (S.CX, -.1, .62), HALF, 1.35)], cols=6, px=(480, 640))
    if "moments" in want:
        for who in FILES:
            for name, frames in (("Smoke_TakeOut", (4, 8, 13, 17, 21, 26, 30)), ("Smoke_Light", (4, 9, 14, 24, 34, 39, 45)), ("Smoke_Blow", (0, 5, 10, 16, 22, 28, 36)),
                                 ("Smoke_Cough", (0, 5, 9, 13, 16, 23, 30, 36, 42)[:9]), ("Smoke_Flick", (0, 4, 6, 8, 9, 10, 12, 16, 21))):
                shots = [(figure(who, name, f), (S.CX, -.2, 1.08), d, 1.02) for d in (HALF, SIDE) for f in frames]
                shoot(out, "%s_%s.png" % (name.lower(), who), shots, px=(300, 380), cols=len(frames))
            shoot(out, "arm_%s.png" % who, [(figure(who, n, 0, u, k, u == "Sit_Sofa"), (S.CX, -.1, .82), d, 1.75) for d in (HALF, BACK3) for n in ("Smoke_Hold", "Smoke_Draw")
                                            for u, k in (("Idle", 0), ("Walk", 0), ("Walk", 14), ("Crouch_Idle", 0), ("Sit_Sofa", 10), ("Sit_Bar", 10))], px=(280, 420), cols=12)
    if "near" in want:
        for who in FILES:
            lip = S.MOUTH[who]
            shots = [(figure(who, "Smoke_Draw", 0), cig_at(who, "Smoke_Draw", 0), d, .34) for d in (F, HALF, SIDE, BACK3, (-.3, -.6, -.8))]
            shoot(out, "mouth_%s.png" % who, shots, px=(520, 520), cols=5)


if __name__ == "__main__":
    raise SystemExit("run build_smoking_anims_g126.py -- out=<folder>")
