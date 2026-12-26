"""
G-167: the new look of everybody (the picture the user approved on 2026-12-26): a livelier face, a head 12 % smaller, broad shoulders over a slim waist, thicker arms.

Parts are still BUILT on G-161's base (avatar_kit_g161.base, all shapes 0). This module says where every point of that base goes; the kit sends each part through it
when it writes the FBX. The skeleton stays, and from the elbow on nothing moves: clips, tools, wheels and cards stay true.

  V2, moved2 = apply(V, slot, "Hat_Cap", moved)       # points on the old base and {shape: how far it moves them there} -> the same in the new look
  Q = place(P, "Body")                                # where single points of the old base are now (metres)

How a part goes along (WAY, by name or slot):
  slot      point by point, with the face warps its slot has
  skin      point by point with the skin it lies on (plaster, painted eyes)
  rigid     as one piece with the skin round it: earring, match, cigarette behind the ear
  glasses   lenses and bridge as one piece with the bridge of the nose, the temples run on to the ears
  still     not at all: what is held in a hand

  blender -b --factory-startup -P Tools/Blender/avatar_look_g167.py -- <part names or all> [from=<folder with G-161's FBX and rows>]
  sends G-161's finished part files through it (from: default Saved/G161/old, filled from git: git show cc68145d:<file> | git lfs smudge).
"""
import json
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import avatar_kit_g161 as AK  # noqa: E402
from avatar_kit_g161 import A, ER, ES, E, F, X, base, bell, mx, norm, np, on_skull, step  # noqa: E402

sm = lambda a, b, x: (lambda t: t * t * (3 - 2 * t))(np.clip((np.asarray(x, np.float64) - a) / (b - a), 0, 1))
_v = lambda n, x, y, z: np.stack([np.broadcast_to(np.asarray(q, F), (n,)) for q in (x, y, z)], 1).astype(F)
_g = lambda P, c, r: np.exp(-(((P - np.array(c, F)) / np.array(r, F)) ** 2).sum(1))
line = lambda x: 1.2930 + .85 * x ** 2                                                              # height of the mouth's line


# ================================================================================================ the face: warps on the old base, each for the slots it reaches
def lids(P, top, low, tilt=0.):
    """top, low: degrees the upper lid comes down / the lower one goes up."""
    return AK._lid(P, top, 80., low) + AK.w_lidtilt(P) * F(tilt)


def brows(P, up, tilt, left=0., right=0.):
    x = np.abs(P[:, 0])
    dz = up + tilt * (x - .095) + np.where(P[:, 0] > 0, left, right) * (.5 + .5 * sm(.05, .11, x))
    return on_skull(P, _v(len(P), 0, 0, dz)) - P


def bridge(P, k=.020, wide=.024):
    return _v(len(P), 0, -k * np.exp(-(P[:, 0] / wide) ** 2) * bell(P[:, 2], 1.482, .036) * AK._face(P), 0)


def browridge(P, k=.010):
    return _v(len(P), 0, -k * bell(P[:, 2], 1.512, .024) * step(.19, .13, X(P)) * AK._face(P), 0)


def chin(P, out=.034, down=.012, wide=.062, z0=1.224):
    w = np.exp(-(P[:, 0] / wide) ** 2 - ((P[:, 2] - z0) / .032) ** 2) * step(.02, -.05, P[:, 1])
    return _v(len(P), 0, -out * w, -down * w)


def jaw(P, k=.022, z0=1.258):
    w = bell(P[:, 2], z0, .040) * step(.06, .13, X(P)) * step(1.17, 1.205, P[:, 2]) * step(.14, .06, P[:, 1])
    return _v(len(P), np.sign(P[:, 0]) * k * w, 0, 0)


def crown(P, wide=.13, flat=.014):
    """Less egg, more skull: wider over the temples, flatter on top."""
    z = P[:, 2]
    w = bell(z, 1.665, .062)
    return _v(len(P), P[:, 0] * wide * w, (P[:, 1] - .045) * wide * .45 * w, -flat * step(1.66, 1.75, z))


def cheeks(P, bone=.010, hollow=.007):
    q = mx(P)
    a, b, s = _g(q, (.140, -.115, 1.372), (.040, .06, .022)), _g(q, (.150, -.080, 1.305), (.035, .07, .028)), np.sign(P[:, 0])
    return _v(len(P), s * (bone * .6 * a - hollow * b), -bone * .8 * a + hollow * .5 * b, 0)


def ears(P, up=.014, back=.006):
    w = AK._ear(P)[1]
    return _v(len(P), 0, back * w, up * w)


def corners(P, left, right, shift=0., wide=0.):
    """The mouth's corners one by one (metres up), the mouth a little to one side."""
    x = P[:, 0]
    a, s = np.clip(np.abs(x) / .072, 0, 1.4), np.where(x > 0, left, right)
    k = s * a * a - .125 * (left + right)
    w = AK._mouth(P, .040) * step(.150, .085, np.abs(x))
    ch = np.exp(-(((np.abs(x) - .100) / .030) ** 2 + ((P[:, 2] - 1.335) / .024) ** 2)) * AK._face(P) * s / .017      # the cheek goes up with the corner
    return _v(len(P), (x * wide + shift) * w, -.006 * ch, k * w + .005 * ch)


nose = lambda P: AK.w_nosesize(P) * F(-.10 / .34)
CORNERS = (.008, .008, 0., .07)                                                                     # the calm mouth; MouthSide makes the crooked grin of the picture
LIDS, BROWS = (13., 13., .18), (-.010, .10)
REST = [(lambda P: lids(P, *LIDS), ("Body",)), (lambda P: brows(P, *BROWS), ("Brows",)), (bridge, ("Body",)), (browridge, ("Body", "Brows")), (chin, ("Body", "Beard")),
        (jaw, ("Body", "Beard", "Hair")), (crown, ("Body", "Hair", "Hat")), (cheeks, ("Body", "Beard")), (ears, ("Body",)), (lambda P: corners(P, *CORNERS), ("Body", "Beard", "Moustache")),
        (nose, ("Body", "Moustache", "Glasses")), (lambda P: AK.w_earsize(P) * F(-.35) + AK.w_earout(P) * F(-.45), ("Body",)), (lambda P: AK.w_lipthick(P) * F(.15), ("Body",))]


def rest(P, slot):
    P = np.asarray(P, F)
    d = np.zeros_like(P)
    for f, slots in REST:
        if slot in slots:
            d += f(P)
    return d


# ================================================================================================ mimics: new shapes, on the old base like the kit's WARPS
OPEN = dict(open=.050, half=.066, up=.20, pow=2.4, root=.6, edge=.0030, deep=.045)


def _jaw(P, neck=True):
    """How far the chin goes down with the open mouth."""
    k = -(1 - OPEN["up"]) * OPEN["open"] * .8 * np.exp(-(P[:, 0] / .125) ** 2) * sm(.08, -.06, P[:, 1])
    return k * sm(1.150, 1.200, P[:, 2]) if neck else k


def m_open(P, slot="Body"):
    """The mouth opens: the upper lip goes up a little, the chin goes down, the crease between the lips becomes a dark pocket. The body's mesh has the edges for it (split_mouth)."""
    o, e = OPEN, OPEN["edge"]
    x, y, z = np.asarray(P, np.float64).T
    m, fr = z - line(x), sm(-.02, -.05, y)
    prof = np.clip(1 - np.clip(np.abs(x) / o["half"], 0, 1) ** o["pow"], 0, 1) ** o["root"]
    up, low = o["up"] * o["open"] * prof, -(1 - o["up"]) * o["open"] * prof
    if slot == "Moustache":                                                                         # it grows on the upper lip, however far it hangs over the lower one
        return _v(len(P), 0, 0, up * sm(.042, e, np.maximum(m, e)) * fr)
    k = sm(e, .040, -m)
    dn = np.where(m > e, up * sm(.042, e, m), low * (1 - k) + _jaw(P, slot != "Beard") * k)
    dy = .12 * np.abs(np.minimum(dn, 0)) * k
    if slot == "Body":
        t = np.clip(m / e, -1, 1)
        in_ = np.abs(m) <= e
        dn = np.where(in_, low + (up - low) * (t + 1) / 2, dn)
        dy = np.where(in_, 0, dy) + o["deep"] * (1 - np.abs(t) ** 4) * np.sqrt(prof)
    return _v(len(P), 0, dy * fr, dn * fr)


m_side = lambda P: corners(P, .021, .002, .005, .07) - corners(P, *CORNERS)
m_lidlow = lambda P: AK._lid(P, 0., 80., 20.)
m_blink = lambda P: AK._lid(P, 48., 80., 13.) - lids(P, *LIDS)                                      # to the very place where the lids met before


def m_browone(P, slot="Body"):
    """One eyebrow up (his right), and that eye a little wider."""
    if slot == "Brows":
        return brows(P, BROWS[0], BROWS[1], right=.014) - brows(P, *BROWS)
    return AK._lid(P, -5., 80., 0.) * (P[:, 0] < 0)[:, None].astype(F)


def _look(P, axis):
    """The eyeballs turn by 14 degrees (only the balls)."""
    c = np.stack([np.sign(P[:, 0]) * E[0], np.full(len(P), E[1]), np.full(len(P), E[2])], 1)
    q = P - c.astype(F)
    a = np.radians(14.)
    u, v = (0, 1) if axis == 2 else (1, 2)
    d = np.zeros_like(q)
    d[:, u], d[:, v] = q[:, u] * np.cos(a) - q[:, v] * np.sin(a) - q[:, u], q[:, u] * np.sin(a) + q[:, v] * np.cos(a) - q[:, v]
    return d


m_lookx, m_looky = lambda P: _look(P, 2), lambda P: _look(P, 0)                                     # +: to his left, + : up


# ================================================================================================ the build: one bend of space
HEAD, HC, CHEST, WAIST, DEPTH, ARM, UP, RISE = .88, np.array((0, .062, 1.195)), .15, .13, .16, 1.10, .020, .035


def bend(P, is_head=False):
    P = np.asarray(P, np.float64)
    x, y, z = P.T
    ax, s = np.abs(x), np.sign(x)
    body = np.zeros(len(P)) if is_head else np.interp(z, (1.15, 1.21), (1, 0))
    kx = np.interp(z, (.50, .60, .70, .80, .90, .99, 1.08, 1.17), (0, -WAIST * .4, -WAIST, -WAIST * .8, CHEST * .25, CHEST, CHEST, CHEST * .3))
    nx = s * np.where(ax < .22, ax * (1 + kx), ax + .22 * kx * (1 - sm(.24, .42, ax)))              # from the elbow on nothing moves
    ky = np.interp(z, (.50, .62, .74, .84, .95, 1.05, 1.16), (0, -DEPTH * .5, -DEPTH, -DEPTH * .8, 0, CHEST * .35, 0))
    ny = .07 + (y - .07) * (1 + ky * sm(.36, .28, ax))
    nz = z + UP * np.exp(-((ax - .21) / .08) ** 2) * sm(.98, 1.08, z) * sm(1.25, 1.12, z)
    q = np.asarray(base.axes(P.astype(F)), np.float64)
    k = np.interp(ax, (.24, .40, .58, .70), (ARM - 1, ARM - 1, ARM - 1, 0)) * sm(.24, .36, ax) * (z > .88) * sm(.24, .16, np.hypot(q[:, 1], q[:, 2]))
    ny, nz = ny - q[:, 1] * k, nz + q[:, 2] * k
    nz = nz + RISE * np.interp(z, (.36, .50, .70, .92), (0, 1, .8, 0)) * sm(.38, .30, ax)           # belt and crotch higher: longer legs on the same bones
    return (np.stack([nx, ny, nz], 1) * body[:, None] + (HC + (P - HC) * HEAD) * (1 - body[:, None])).astype(F)


# ================================================================================================ how the parts go along
HEADY = ("Hair", "Hat", "Brows", "Beard", "Moustache", "Glasses")
WAY = dict(Glasses="glasses", Glasses_Eyepatch="skin", Glasses_Goggles="strap", Extra_Plaster="skin", Extra_DealerFace="skin", Extra_Earring="rigid", Extra_CigEar="rigid", Extra_Match="rigid",
           Extra_Headphones="strap", Extra_ClubPhones="strap")


def way(name):
    return "still" if name.endswith("Prop") else WAY.get(name, WAY.get(name.split("_")[0], "slot"))


def place(P, slot="Body", shift=0.):
    """Points of the old base in the new look; shift: how far a shape has moved them there."""
    P = np.asarray(P, F)
    return bend(P + rest(P, slot) + shift, slot in HEADY)


def _fit(P, Q, scale=True):
    """The turn, shift and (one) size that bring P nearest to Q."""
    p, q = P.mean(0), Q.mean(0)
    U, S, Vt = np.linalg.svd((Q - q).T.astype(np.float64) @ (P - p))
    D = np.diag([1, 1, np.sign(np.linalg.det(U @ Vt))])
    R = U @ D @ Vt
    k = (S * np.diag(D)).sum() / max(((P - p) ** 2).sum(), 1e-12) if scale else 1.
    return lambda V: ((V - p) @ R.T * k + q).astype(F)


BRIDGE, EAR = A(0, -.186, 1.474), A(.236, .052, 1.432)                                             # where glasses lie on the nose, and where their temples go over the ears


def _glasses(V, shapes):
    """shapes: [(warp, weight)] of the skin. Everything in front of the face is one piece; the temples run from there to the ears."""
    pts = np.stack([BRIDGE, EAR, EAR * A(-1, 1, 1)])
    d = sum((f(pts) * F(w) for f, w in shapes), np.zeros_like(pts))
    q = place(pts, "Body", d).astype(np.float64)
    s = np.clip((V[:, 1] - BRIDGE[1]) / (EAR[1] - BRIDGE[1]), 0, 1.25)[:, None]
    kx = (q[1, 0] - q[2, 0]) / (2 * EAR[0])                                                        # as wide as the head is at the ears
    size = np.array([kx, (q[1, 1] - q[0, 1]) / (EAR[1] - BRIDGE[1]), HEAD])
    front = q[0] + (V - BRIDGE) * (kx, HEAD, HEAD)
    back = (q[1] + q[2]) / 2 * (0, 1, 1) + (V - EAR * A(0, 1, 1)) * (kx, HEAD, HEAD)
    t = s * s * (3 - 2 * np.minimum(s, 1))
    out = front * (1 - t) + back * t
    out[:, 1] = np.where(V[:, 1] > BRIDGE[1], q[0, 1] + (V[:, 1] - BRIDGE[1]) * size[1], front[:, 1])
    return out.astype(F)


def _strap(V, shapes):
    """Round the whole head and over the hair: with the skull, but on the nose and at the ears with the skin."""
    d = sum((f(V) * F(w) for f, w in shapes), np.zeros_like(V))
    P = V + d
    r = crown(V) + browridge(V) + bridge(V) * F(.9)
    return bend(P + r, True)


def apply(V, slot, name, moved, fixed=None):
    """-> (new points, {shape: new deltas}). moved: {shape: deltas on the old base} as the kit makes them (or an old part file has them).
    fixed: points the resting face does not move (eyeballs, teeth)."""
    V = np.asarray(V, F)
    w = way(name)
    if w == "still":
        return V, moved
    if w == "slot":
        R = rest(V, slot)
        if fixed is not None:
            R[fixed] = 0
        N = bend(V + R, slot in HEADY)
        return N, {n: bend(V + R + d, slot in HEADY) - N for n, d in moved.items()}
    if w == "skin":
        R = rest(V, "Body")
        N = bend(V + R)
        return N, {n: bend(V + R + d) - N for n, d in dict(moved, **_skin(V, moved)).items()}
    names = [n for n, (f, slots) in AK.WARPS.items() if "Body" in slots and n not in ("UnderSleeve", "LookX", "LookY") + AK.LIDS]
    if w == "rigid":
        R = rest(V, "Body")
        N = _fit(V, bend(V + R))(V)
        out = {n: d for n, d in moved.items() if n not in names}
        for n in names:
            d = AK.shape_of(n, "Body", V)
            if np.abs(d).max() > 2e-4:
                out[n] = _fit(V, bend(V + R + d))(V) - N
        return N, out
    f = _glasses if w == "glasses" else _strap
    N, out = f(V, []), {}
    for n in names:
        d = f(V, [(lambda P, n=n: AK.shape_of(n, "Body", P), 1.)]) - N
        if n != "MouthOpen" and np.abs(d).max() > 2e-4:
            out[n] = d
    return N, out


def _skin(V, moved):
    """The shapes of the skin a sticker lies on, also the ones it did not have before."""
    out = {}
    for n, (f, slots) in AK.WARPS.items():
        if "Body" in slots and n not in moved and n not in ("UnderSleeve", "LookX", "LookY"):
            d = AK.shape_of(n, "Body", V)
            if np.abs(d).max() > 2e-4:
                out[n] = d
    return out


def card(face, slot="Top"):
    """The number card's (middle, normal, up) in the new look."""
    c, n, u = (np.asarray(v, F) for v in face)
    side = np.cross(u, n)
    p = place(np.stack([c, c + u * F(.03), c + side * F(.03)]), slot)
    up, sd = p[1] - p[0], p[2] - p[0]
    nn = np.cross(up, -sd) if np.cross(up, -sd) @ n > 0 else np.cross(up, sd)
    nn = nn / np.linalg.norm(nn)
    up = up - nn * (up @ nn)
    return p[0], nn, up / np.linalg.norm(up)


def card_moves(face, shapes, slot="Top"):
    """How far each shape moves the card's middle, a point 3 cm over it and one 3 cm beside it."""
    c, n, u = (np.asarray(v, F) for v in face)
    pts = np.stack([c, c + u * F(.03), c + np.cross(u, n) * F(.03)])
    N = place(pts, slot)
    return {s: [place(pts, slot, AK.WARPS[s][0](pts))[i] - N[i] for i in range(3)] for s in shapes}


# ================================================================================================ the body's mouth: edges where it opens
def split_mouth(ob, cx):
    """Cuts the mesh along the lips (kept: UVs, weights, face attributes), so that the closed crease can open. Works on the finished, painted mesh."""
    import bmesh
    from mathutils import Vector
    bm = bmesh.new()
    bm.from_mesh(ob.data)
    for v in bm.verts:                                                                              # the mouth's line becomes a level one
        v.co.x -= cx
        v.co.z -= .85 * v.co.x ** 2
    e, z0 = OPEN["edge"], 1.2930

    def cut(co, no, keep):
        fs = [f for f in bm.faces if keep(f.calc_center_median(), f)]
        g = set(fs)
        for f in fs:
            g.update(f.edges)
            g.update(f.verts)
        bmesh.ops.bisect_plane(bm, geom=list(g), dist=1e-6, plane_co=Vector(co), plane_no=Vector(no))
    near = lambda h, w: lambda c, f: abs(c.x) < w and c.y < -.06 and min(abs(v.co.z - z0) for v in f.verts) < h or (abs(c.x) < w and c.y < -.06 and min(v.co.z for v in f.verts) < z0 < max(v.co.z for v in f.verts))
    for m in (e, -e, .45 * e, -.45 * e):
        cut((0, 0, z0 + m), (0, 0, 1), near(abs(m), .080))
    bmesh.ops.triangulate(bm, faces=[f for f in bm.faces if len(f.verts) > 3], quad_method="SHORT_EDGE")
    for v in bm.verts:
        v.co.z += .85 * v.co.x ** 2
        v.co.x += cx
    n = len(bm.faces)
    bm.to_mesh(ob.data)
    bm.free()
    return n


# ================================================================================================ G-161's finished files
def convert(name, src):
    """One part file of G-161 in the new look, with its row; tops write their sleeves again too."""
    import bpy
    K = AK.K
    av = AK.Avatar(name)
    slot = av.slot
    old = set(bpy.context.scene.objects)
    bpy.ops.import_scene.fbx(filepath=os.path.join(src, "SK_Av_%s.fbx" % name))
    new = [o for o in bpy.context.scene.objects if o not in old]
    o = next(q for q in new if q.type == "MESH")
    me, M = o.data, np.array(o.matrix_world)
    n = len(me.vertices)

    def world(get):
        g = np.empty(n * 3, F)
        get(g)
        return (g.reshape(-1, 3).astype(np.float64) @ M[:3, :3].T + M[:3, 3] - (av.cx, 0, 0)).astype(F)
    ks = me.shape_keys.key_blocks if me.shape_keys else None
    V = world(lambda g: (ks[0].data if ks else me.vertices).foreach_get("co", g))
    moved = {k.name: world(lambda g, k=k: k.data.foreach_get("co", g)) - V for k in ks[1:]} if ks else {}
    for s in ("Blink", "MouthOpen", "MouthSide", "BrowOne", "LidLow"):                              # the mimics it did not have
        if slot in AK.WARPS[s][1]:
            d = AK.shape_of(s, slot, V)
            if np.abs(d).max() > 2e-4:
                moved[s] = d
    N, moved = apply(V, slot, name, moved)
    me.calc_loop_triangles()
    T = np.empty(len(me.loops), np.int32)
    me.loops.foreach_get("vertex_index", T)
    U = np.empty(len(me.loops) * 2, F)
    me.uv_layers[0].data.foreach_get("uv", U)
    assert all(len(p.vertices) == 3 for p in me.polygons), name
    T = T.reshape(-1, 3)
    m2 = bpy.data.meshes.new("SK_Av_" + name)
    m2.from_pydata((N + A(av.cx, 0, 0)).tolist(), [], T.tolist())
    m2.polygons.foreach_set("use_smooth", np.ones(len(T), bool))
    m2.uv_layers.new(name="UVMap").data.foreach_set("uv", U)
    m2.materials.append(bpy.data.materials.new("M_Av_" + name))
    q = bpy.data.objects.new("SK_Av_" + name, m2)
    bpy.context.scene.collection.objects.link(q)
    w = {g.index: q.vertex_groups.new(name=g.name) for g in o.vertex_groups}
    for v in me.vertices:
        for g in v.groups:
            if g.weight > 0:
                w[g.group].add([v.index], g.weight, "REPLACE")
    for r in new:
        bpy.data.objects.remove(r)
    q.parent = av.arm
    q.modifiers.new("Armature", "ARMATURE").object = av.arm
    av.v3.hide_viewport = True
    q.shape_key_add(name="Basis", from_mix=False)
    for s, d in moved.items():
        k = q.shape_key_add(name=s, from_mix=False)
        k.slider_min = -1
        k.data.foreach_set("co", (N + d + A(av.cx, 0, 0)).astype(F).ravel())
    av.ob, av.V, av.T, av.tris = q, N, T, len(T)
    av._export(q, os.path.join(AK.AV_OUT, "SK_Av_%s.fbx" % name))
    row = json.load(open(os.path.join(src, "rows", name + ".json"), encoding="utf8"))
    row.update(shapes=sorted(moved), box=[np.round(N.min(0), 3).tolist(), np.round(N.max(0), 3).tolist()])
    if row.get("card_at"):
        f = lambda v: A(v[0], -v[1], v[2])
        face = (f(np.array(row["card_at"]) / 100) - A(av.cx, 0, 0), f(row["card_normal"]), f(row["card_up"]))
        row.update({k: v for k, v in av.look(card=card(face)).items() if k != "body"}, card_moves={s: [av.ue_dir(p) for p in m] for s, m in card_moves(face, ("Fat", "Thin", "Bulk", "Belly")).items()})
    with open(os.path.join(AK.ROWS, name + ".json"), "w", encoding="utf8", newline="\n") as fh:
        json.dump(row, fh, indent=1, ensure_ascii=False)
    if slot == "Top" and not row["npc"] and (X(V)[T] > .285).all(1).sum() > 60:
        av.export_arms("Av_FP_" + name)
    print("[G167] %-22s %5d tris, %s, shapes %s" % (name, len(T), way(name), ", ".join(moved)), flush=True)


if __name__ == "__main__":
    a = AK.T.ARGS
    opt = {k.split("=")[0]: k.split("=")[1] for k in a if "=" in k}
    src = opt.get("from", os.path.join(AK.SAVE, "old"))
    have = sorted(f[6:-4] for f in os.listdir(src) if f.startswith("SK_Av_") and not f.startswith("SK_Av_FP") and f != "SK_Av_Body.fbx")
    here = os.path.dirname(os.path.abspath(__file__))
    new = [open(os.path.join(here, "avatar_prison%s_g167.py" % k), encoding="utf8").read().split("\nITEMS = dict(")[1].split(")")[0] for k in ("wear", "hats", "gear")]
    new = {q.split("=")[0].strip() for k in new for q in k.split(",")}                               # built on the new head and body, not converted
    for n in have:
        if n in new:
            continue
        if "all" in a or n in a or any(n.startswith(q) for q in a if q.endswith("_")):
            AK.LOOK.convert(n, src)
    print("[G167] DONE")
