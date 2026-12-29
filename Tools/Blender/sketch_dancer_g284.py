"""G-284: rough 3D ideas for a belly dancer in the game's own style (big head, full shapes, sculpted locks), only for choosing one.
  blender -b --factory-startup -P Tools/Blender/sketch_dancer_g284.py -- out=<folder> [who=mor,kirmizi,turkuaz] [views=on,yuz,arka] [group=1] [quick=1]
"""
import math, os, sys
import bpy
import numpy as np
from mathutils import Vector
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import character_kit_g50 as K
from character_kit_g50 import A, ell, cone, chain, curve, smin, smax, loft, step, bell, sphere, torus, hexc

ARG = dict(a.split("=", 1) for a in sys.argv[sys.argv.index("--") + 1:] if "=" in a) if "--" in sys.argv else {}
OUT, QUICK = ARG.get("out"), "quick" in ARG
PI = math.pi
rng = np.random.default_rng(5)

LOOKS = dict(
    mor=dict(name="1  Mor", skin="#E0AA86", hair="#6A2314", hair2="#C4572A", cloth="#5B1C96", cloth2="#7E2CC4", metal="#E3B04A", lace="#E8D9B0", lip="#C01436", shade="#6B3A6E", iris="#4E6B3A", part=-.045, side=-1, arms="crown", gem="#B455E8"),
    kirmizi=dict(name="2  Kırmızı", skin="#D39A73", hair="#1E1210", hair2="#4A2A1E", cloth="#9C0F26", cloth2="#C9233A", metal="#E3B04A", lace="#F0D48A", lip="#B3122A", shade="#7A3B2E", iris="#5B3A1E", part=.045, side=1, arms="up", gem="#FF4A4A"),
    turkuaz=dict(name="3  Turkuaz", skin="#C98B62", hair="#3A2114", hair2="#A66A34", cloth="#0B6F78", cloth2="#16A8A6", metal="#E3B04A", lace="#EAF0DC", lip="#C2354A", shade="#176B66", iris="#2F6A5A", part=-.045, side=-1, arms="veil", gem="#5CF0E0"),
)
HEAD_K, HEAD_C, LEG_K = .84, (-.004, 0., 1.190), 1.20                                                  # grown-up proportions: smaller head, longer legs (applied at the end)
FLAG = [False]


# ------------------------------------------------------------------ meshes and materials
def lin(h):
    c = np.array([int(h[i:i + 2], 16) / 255 for i in (1, 3, 5)])
    return np.where(c <= .04045, c / 12.92, ((c + .055) / 1.055) ** 2.4)


MATS = {}


def mat(key, col, rough=.55, metal=0., sss=0., glitter=0., tint=False, coat=0.):
    k = (key, col, rough, metal, glitter)
    if k in MATS:
        return MATS[k]
    m = bpy.data.materials.new(key)
    m.use_nodes = True
    nt = m.node_tree
    b = next(n for n in nt.nodes if n.type == "BSDF_PRINCIPLED")
    b.inputs["Roughness"].default_value, b.inputs["Metallic"].default_value = rough, metal
    b.inputs["Coat Weight"].default_value = coat
    if sss:
        b.inputs["Subsurface Weight"].default_value, b.inputs["Subsurface Scale"].default_value = sss, .02
    src = None
    if tint:
        at = nt.nodes.new("ShaderNodeVertexColor")
        at.layer_name = "C"
        src = at.outputs[0]
        nt.links.new(src, b.inputs["Base Color"])
    else:
        b.inputs["Base Color"].default_value = (*lin(col), 1)
    if glitter:                                                                                      # sequins: little discs, each tilted its own way
        tc, vo = nt.nodes.new("ShaderNodeTexCoord"), nt.nodes.new("ShaderNodeTexVoronoi")
        vo.inputs["Scale"].default_value = glitter
        nt.links.new(tc.outputs["Object"], vo.inputs["Vector"])
        g, sub, add, nn = nt.nodes.new("ShaderNodeNewGeometry"), nt.nodes.new("ShaderNodeVectorMath"), nt.nodes.new("ShaderNodeVectorMath"), nt.nodes.new("ShaderNodeVectorMath")
        sub.operation, add.operation, nn.operation = "MULTIPLY_ADD", "ADD", "NORMALIZE"
        sub.inputs[1].default_value, sub.inputs[2].default_value = (.75, .75, .75), (-.375, -.375, -.375)
        nt.links.new(vo.outputs["Color"], sub.inputs[0])
        nt.links.new(sub.outputs[0], add.inputs[0])
        nt.links.new(g.outputs["Normal"], add.inputs[1])
        nt.links.new(add.outputs[0], nn.inputs[0])
        nt.links.new(nn.outputs[0], b.inputs["Normal"])
    MATS[k] = m
    return m


ROOT = [None]


def link(me, m, col=None):
    ob = bpy.data.objects.new(me.name, me)
    bpy.context.scene.collection.objects.link(ob)
    ob.parent = ROOT[0]
    ob["head"] = FLAG[0]
    me.materials.append(m)
    me.polygons.foreach_set("use_smooth", np.ones(len(me.polygons), bool))
    if col is not None:
        at = me.color_attributes.new("C", "FLOAT_COLOR", "POINT")
        at.data.foreach_set("color", np.concatenate([col, np.ones((len(col), 1))], 1).astype(np.float32).ravel())
    return ob


def solid(name, sdf, lo, hi, m, vox=.005, paint=None):
    import openvdb
    vox = vox * (1.6 if QUICK else 1.)
    lo, hi = A(*lo), A(*hi)
    n = np.ceil((hi - lo) / vox).astype(int) + 1
    B = 4
    k = -(-n // B)
    ax = [lo[i] + (np.arange(k[i], dtype=K.F) * B + (B - 1) / 2) * K.F(vox) for i in range(3)]
    G = np.stack(np.meshgrid(*ax, indexing="ij"), -1).reshape(-1, 3)
    cd = K._batched(sdf, G)
    d = np.repeat(np.repeat(np.repeat(cd.reshape(k), B, 0), B, 1), B, 2)
    o = np.arange(B)
    bi = np.stack(np.unravel_index(np.where(np.abs(cd) < vox * B * 2.2)[0], k), 1) * B
    ix = (bi[:, None] + np.stack(np.meshgrid(o, o, o, indexing="ij"), -1).reshape(1, -1, 3)).reshape(-1, 3)
    d[ix[:, 0], ix[:, 1], ix[:, 2]] = K._batched(sdf, lo + ix.astype(K.F) * K.F(vox))
    g = openvdb.FloatGrid(1.0)
    g.copyFromArray(d.astype(np.float64))
    v, q = g.convertToQuads(isovalue=0.0)
    v = K.snap(sdf, np.asarray(v, K.F) * K.F(vox) + lo, 2, vox * 1.5)
    me = bpy.data.meshes.new(name)
    me.from_pydata(v.tolist(), [], np.asarray(q)[:, ::-1].tolist())
    me.validate()
    return link(me, m, paint(v) if paint else None)


def tube(name, pts, rad, m, flat=1., n=12, up=None, groove=0., col=None):
    """A lock, cord or strand: an oval swept along pts, `flat` = thickness / width."""
    P = np.asarray(pts, float)
    R = np.broadcast_to(np.asarray(rad, float), len(P))
    T = np.gradient(P, axis=0)
    T /= np.linalg.norm(T, axis=1)[:, None] + 1e-9
    U = np.zeros_like(P)
    u = np.array(up if up is not None else (0, 0, 1.)) + 1e-3
    for i, t in enumerate(T):
        u = u - t * (u @ t)
        u = u / (np.linalg.norm(u) + 1e-9)
        U[i] = u
    S = np.cross(T, U)
    a = np.linspace(0, 2 * PI, n, endpoint=False)
    g = 1 + groove * np.cos(a * 5)
    V = P[:, None] + R[:, None, None] * ((np.cos(a) * g)[None, :, None] * S[:, None] + (np.sin(a) * flat * g)[None, :, None] * U[:, None])
    V = np.concatenate([V.reshape(-1, 3), P[:1], P[-1:]])
    L, F_ = len(P), []
    for i in range(L - 1):
        for j in range(n):
            F_.append((i * n + j, i * n + (j + 1) % n, (i + 1) * n + (j + 1) % n, (i + 1) * n + j))
    F_ += [(L * n, (j + 1) % n, j) for j in range(n)] + [(L * n + 1, (L - 1) * n + j, (L - 1) * n + (j + 1) % n) for j in range(n)]
    me = bpy.data.meshes.new(name)
    me.from_pydata(V.tolist(), [], F_)
    c = None
    if col is not None:
        t = np.concatenate([np.repeat(np.linspace(0, 1, L), n), [0, 1]])
        ridge = np.concatenate([np.tile(.5 + .5 * np.cos(a * 5), L), [.5, .5]])
        c = col(t, ridge)
    return link(me, m, c)


DISC = {}


def many(name, spots, m, r, thick=.18, ball=False):
    """Coins (disc facing its normal) or beads at (point, normal[, size])."""
    a = np.linspace(0, 2 * PI, 14, endpoint=False)
    V, F_ = [], []
    for s in spots:
        p, n = np.asarray(s[0], float), np.asarray(s[1], float)
        rr = r * (s[2] if len(s) > 2 else 1.)
        n = n / (np.linalg.norm(n) + 1e-9)
        u = np.cross(n, (0, 0, 1.) if abs(n[2]) < .9 else (1., 0, 0))
        u /= np.linalg.norm(u)
        w = np.cross(n, u)
        prof = [(math.sin(t), -math.cos(t)) for t in np.linspace(.15, PI - .15, 7)] if ball else [(.80, -thick), (1., -thick * .5), (1., thick * .5), (.84, thick), (.74, thick * .55), (.05, thick * .75)]
        b = len(V)
        for q, h in prof:
            V += [p + rr * (q * (math.cos(t) * u + math.sin(t) * w) + h * n) for t in a]
        k = len(a)
        for i in range(len(prof) - 1):
            F_ += [(b + i * k + j, b + i * k + (j + 1) % k, b + (i + 1) * k + (j + 1) % k, b + (i + 1) * k + j) for j in range(k)]
        F_ += [tuple(b + (len(prof) - 1) * k + j for j in range(k)), tuple(b + j for j in reversed(range(k)))]
    me = bpy.data.meshes.new(name)
    me.from_pydata([tuple(v) for v in V], [], F_)
    return link(me, m)


def cast(sdf, o, d, far=.9):
    """From outside inwards along -d: first point of the volume, and its normal."""
    o, d = np.atleast_2d(np.asarray(o, K.F)), np.atleast_2d(np.asarray(d, K.F))
    o, d = np.broadcast_arrays(o, d)
    d = d / np.linalg.norm(d, axis=1)[:, None]
    t = np.full(len(o), far, K.F)
    for _ in range(110):
        t = t - np.clip(sdf(o + d * t[:, None]), -.01, .03) * K.F(.8)
    p = (o + d * t[:, None]).astype(K.F)
    return p, K.grad(sdf, p)


# ------------------------------------------------------------------ the dancer
def dancer(key):
    L = LOOKS[key]
    w = 1.0
    ROOT[0] = bpy.data.objects.new(key, None)
    bpy.context.scene.collection.objects.link(ROOT[0])
    SKIN, SHADE = lin(L["skin"]), lin(L["shade"])
    skin_m = mat("skin" + key, L["skin"], .46, sss=.12, tint=True)
    gold = mat("gold", L["metal"], .24, 1.)
    seq = mat("seq" + key, L["cloth"], .26, .72, glitter=230)
    seq2 = mat("seq2" + key, L["cloth2"], .24, .75, glitter=230)
    silk = mat("silk" + key, L["cloth"], .34, tint=True, coat=.2)
    lace = mat("lace" + key, L["lace"], .22, .85)
    hair_m = mat("hair" + key, L["hair"], .38, tint=True, coat=.25)
    gem = mat("gem" + key, L["gem"], .08, .2, coat=1.)

    # ---------------- trunk: the hip swings to her left, the ribs answer to the right
    Z = [.52, .62, .70, .76, .82, .88, .93, .98, 1.03, 1.08, 1.12, 1.15]
    kx = lambda z, a: a * (1 + (w - 1) * np.interp(z, [.6, .8, .95, 1.1], [1., 1.25, 1.1, .6]))
    RX = [kx(z, r) for z, r in zip(Z, [.150, .176, .186, .180, .154, .122, .112, .122, .140, .146, .118, .066])]
    RY = [kx(z, r) for z, r in zip(Z, [.128, .142, .146, .138, .118, .098, .090, .096, .106, .104, .086, .062])]
    CX = [.040, .042, .042, .038, .026, .010, -.004, -.014, -.018, -.014, -.008, -.004]
    CY = [.020, .020, .020, .016, .006, -.004, -.006, -.002, .002, .008, .012, .012]
    hipz = lambda P: P - np.stack([0 * P[:, 0], 0 * P[:, 0], K.F(.16) * (P[:, 0] - K.F(.04)) * step(.92, .80, P[:, 2])], 1).astype(K.F)      # her left hip is up

    def trunk(P):
        d = loft(hipz(P), Z, RX, RY, CY, CX) * K.F(.85)
        d = smax(d, P[:, 2] - K.F(1.135), .05)
        d = smin(d, cone(P, (-.004, .016, 1.10), (0, .006, 1.23), .048, .046), .045)
        for s in (-1, 1):
            d = smin(d, ell(P, (-.016 + s * .056 * (1 + (w - 1) * .6), -.074 * (1 + (w - 1) * .5), 1.030), (.066, .056, .062)), .045)
        return smax(d, K.F(.56) - P[:, 2], .02)

    sh = {s: np.array([s * .138 * (1 + (w - 1) * .4) - .008, .012, 1.092]) for s in (-1, 1)}
    ARMS = dict(up={1: ((.300, .010, 1.255), (.265, -.050, 1.500), (-.35, -.10, 1.)), -1: ((-.340, -.010, 1.000), (-.530, -.100, 1.110), (-.75, -.25, .60))},
                veil={1: ((.355, .010, 1.160), (.450, -.050, 1.390), (.30, -.10, 1.)), -1: ((-.355, .010, 1.160), (-.450, -.050, 1.390), (-.30, -.10, 1.))},
                crown={1: ((.290, .015, 1.350), (.085, -.075, 1.625), (-.90, -.10, .42)), -1: ((-.290, .015, 1.350), (-.085, .000, 1.640), (.80, .05, .70))})[L["arms"]]

    def arm(P, s, grow=0.):
        e, wr, _ = ARMS[s]
        q = curve([sh[s], np.array(e) * .55 + sh[s] * .45, e, np.array(e) * .5 + np.array(wr) * .5, wr], 14)
        r = curve([[.047], [.043 * (1 + (w - 1) * .8)], [.036], [.037 * (1 + (w - 1) * .4)], [.0245]], 14)[:, 0]
        return chain(P, q, r + grow)

    ZILL = []

    def hand_shape(s):
        """Soft dancing hand: long palm, fingers fanned, the middle one bent to the thumb."""
        wr, d = np.array(ARMS[s][1], float), np.array(ARMS[s][2], float)
        d /= np.linalg.norm(d)
        side = np.cross(d, (0, -1., 0))
        side = side / np.linalg.norm(side)
        nrm = np.cross(side, d)
        if nrm[1] > 0:
            nrm = -nrm
        inn = side if side[0] * s < 0 else -side                                                       # to the thumb
        palm = wr + d * .042
        F_ = []
        for i, (o, sp, ln, cu) in enumerate(((.022, .42, .070, .10), (.008, .12, .078, .62), (-.008, -.16, .076, .06), (-.021, -.48, .062, -.05))):
            a = palm + d * .026 + inn * o
            b = a + (d + inn * sp + nrm * cu * .6) / np.linalg.norm(d + inn * sp + nrm * cu * .6) * ln * .52
            e = d * (1 - cu * .9) + inn * (sp * 1.1 + cu * .3) + nrm * cu * 1.5
            c = b + e / np.linalg.norm(e) * ln * .48
            F_.append(((a, b, c), (.0128, .0118, .0092)))
        t0 = wr + d * .022 + inn * .018
        t1 = t0 + (inn * .8 + d * .55 + nrm * .35) / 1.03 * .034
        t2 = t1 + (inn * .25 + d * .75 + nrm * .55) / .97 * .030
        F_.append(((t0, t1, t2), (.0150, .0132, .0102)))
        ZILL.append((F_[1][0][2] + nrm * .010, d * .3 + nrm))
        ZILL.append((t2 + nrm * .006, d * .6 + nrm))
        R = np.stack([inn, d, nrm], 1).astype(K.F)
        nails = [(q[0][2], (q[0][2] - q[0][1]), q[1][2]) for q in F_]
        return palm, R, F_, nails

    H = {s: hand_shape(s) for s in (-1, 1)}

    def hand(P, s):
        palm, R, F_, _ = H[s]
        d = ell(P, palm, (.031, .040, .017), R)
        d = smin(d, cone(P, ARMS[s][1], palm, .0235, .022), .02)
        for q, r in F_:
            d = smin(d, chain(P, curve(q, 4), np.interp(np.linspace(0, 1, 9), [0, .5, 1], r), .004), .010)
        return d

    LEG = [(.085, -.02, .66), (.118, -.120, .400), (.110, -.085, .155), (.112, -.110, .085), (.116, -.185, .040), (.116, -.225, .032)]

    def leg(P):
        q = curve(LEG[:3], 6)
        r = curve([[.082 * w], [.052], [.031]], 6)[:, 0]
        d = chain(P, q, r)
        d = smin(d, ell(P, (.116, -.076, .300), (.045, .050, .085)), .04)
        return smin(d, chain(P, LEG[2:], (.031, .030, .026, .018), .02), .02)

    # ---------------- face
    HX = -.004
    hc = lambda P: P - A(HX, 0, 0)
    EY, ER = (.061, -.100, 1.392), .0465

    def skull(P):
        P = hc(P)
        M = K.mx(P)
        d = ell(P, (0, .004, 1.420), (.152, .164, .174))
        d = smin(d, ell(P, (0, -.052, 1.290), (.092, .100, .100)), .085)
        d = smin(d, ell(M, (.080, -.088, 1.336), (.044, .046, .034)), .035)            # apple cheeks
        d = smin(d, ell(P, (0, -.122, 1.218), (.032, .032, .028)), .040)                                    # chin
        d = smax(d, -ell(M, (EY[0], -.158, EY[2] + .002), (.050, .030, .036)), .030)                          # eye sockets
        d = smin(d, ell(M, (.060, -.128, 1.446), (.050, .026, .015)), .030)                                   # brow bone
        d = smin(d, chain(P, [(0, -.142, 1.410), (0, -.164, 1.368), (0, -.186, 1.342)], (.012, .013, .0165), .01), .018)
        d = smin(d, ell(M, (.0155, -.170, 1.334), (.0115, .013, .0095)), .010)
        d = smax(d, -ell(M, (.0085, -.180, 1.3235), (.0050, .007, .0035)), .003)
        d = smin(d, ell(M, (.153, .010, 1.360), (.016, .030, .040)), .012)
        return d

    def lids(P):
        M = K.mx(hc(P))
        q = M - A(*EY)
        r = K.norm(q)
        shell = np.abs(r - (ER + .0035)) - K.F(.0042)
        tilt = q[:, 2] - .16 * (q[:, 0]) + .0                                                               # outer corners up
        up = smax(shell, (.0125 + .002 * w) - tilt - .10 * bell(q[:, 0], 0, .03) * .06, .004)
        lo = smax(shell, tilt + .0290 - .012 * bell(q[:, 0], .045, .02), .004)
        return smax(smin(up, lo, .003), q[:, 1] - K.F(.012), .006)

    def face(P):
        return smin(skull(P), lids(P), .010)

    def body(P):
        t, f = trunk(P), face(P)
        d = smin(t, f, .022)
        for s in (-1, 1):
            d = np.minimum(d, smin(smin(t, arm(P, s), .042), hand(P, s), .012))
        return d

    def body_c(P):
        q = K.mx(hc(P)) - A(*EY)
        r = K.norm(q)
        c = np.broadcast_to(SKIN, (len(P), 3)).copy()
        h = P[:, 2] > 1.2
        fr = (P[:, 1] < -.05) & h & (np.abs(P[:, 0]) < .16)
        k = lambda m, col, a: c.__setitem__(slice(None), c * (1 - np.asarray(m)[:, None] * a) + np.asarray(col) * np.asarray(m)[:, None] * a)
        k(np.exp(-((K.mx(hc(P)) - A(.086, -.125, 1.328)) ** 2 / A(.030, .05, .020) ** 2).sum(1)) * h, lin("#D9553F"), .42)             # blush
        k(np.exp(-((K.mx(hc(P)) - A(0, -.19, 1.340)) ** 2 / A(.02, .03, .014) ** 2).sum(1)) * h, lin("#D0604A"), .22)
        lid = step(.072, .056, r) * step(.004, .016, q[:, 2]) * fr
        k(lid, SHADE, .85)
        k(step(.080, .060, r) * step(.018, .034, q[:, 2]) * fr * (1 - lid), lin(L["metal"]), .35)
        k(step(.060, .052, r) * step(-.018, -.026, q[:, 2]) * fr, SHADE, .35)
        nv = np.array(trunk(P))
        k(np.exp(-((P - NAV) ** 2).sum(1) / .009 ** 2), SKIN * .35, .9)
        return c

    NAV = cast(trunk, (-.002, 0, .875), (0, -1, 0))[0][0]
    body_n = lambda P: smax(body(P), -ell(P, NAV, (.0065, .012, .010)), .006)
    solid("body", body_n, (-.68, -.26, .56), (.62, .24, 1.76), skin_m, .0042, body_c)

    FLAG[0] = True
    # eyes: iris and pupil painted by direction
    LOOK = np.array([.10, -1., .02])
    LOOK /= np.linalg.norm(LOOK)
    IR = lin(L["iris"])

    def eye_c(P, c0):
        d = (P - c0) / ER
        a = np.arccos(np.clip(d @ LOOK, -1, 1))
        c = np.broadcast_to(np.array([.86, .84, .80]), (len(P), 3)).copy()
        ang = np.arctan2(d[:, 2], d[:, 0])
        ir = IR * (1.1 + .5 * np.cos(ang * 17)[:, None] * .5) * (1.5 - .9 * (a / .52))[:, None]
        c = np.where((a < .52)[:, None], ir, c)
        c = np.where(((a > .46) & (a < .54))[:, None], IR * .18, c)
        c = np.where((a < .24)[:, None], .004, c)
        g = np.linalg.norm(d - np.array([-.22, -.93, .30]), axis=1) < .13
        return np.where(g[:, None], 1.6, c)
    eye_m = mat("eye" + key, "#FFFFFF", .10, tint=True, coat=1.)
    for s in (-1, 1):
        c0 = np.array([HX + s * EY[0], EY[1], EY[2]])
        solid("eye", lambda P: sphere(P, c0, ER), c0 - .056, c0 + .056, eye_m, .0016, lambda P: eye_c(P, c0))
        # lashes: a thick wing along the upper lid, long tips outwards
        E = lambda x, z, o=.0085: c0 + np.array([s * x, -math.sqrt(max((ER + o) ** 2 - x * x - z * z, 1e-5)), z])
        lz = lambda x: .0110 + .16 * x + .002 * w
        ln = [E(x, lz(x)) for x in np.linspace(-.036, .046, 14)] + [E(.046, lz(.046), .014) + np.array([s * .012, .012, .008]), E(.046, lz(.046), .014) + np.array([s * .024, .022, .020])]
        black = mat("lash", "#0C0808", .45)
        tube("liner", curve(ln, 3), np.interp(np.linspace(0, 1, 46), [0, .3, .8, 1], [.0012, .0032, .0046, .0008]), black, .8)
        for x in np.linspace(-.022, .046, 9):
            b = E(x, lz(x) - .001)
            f = (x + .03) / .076
            o = np.array([s * (.004 + .016 * f), -.013 + .008 * f, .010 + .006 * f])
            tube("lash", curve([b, b + o * .55 + (0, -.002, -.001), b + o * (1.1 + .2 * f)], 5), np.linspace(.0024, .0004, 11), black)
        # brow
        up = .010 if s > 0 else 0.                                                                        # one brow asks a question
        bw = [(.022, 1.452), (.048, 1.468 + up), (.078, 1.472 + up), (.104, 1.458 + up * .6), (.120, 1.438 + up * .3)]
        pt = [cast(face, (HX + s * x, 0, z), (0, -1, 0), .4)[0][0] + (0, -.002, 0) for x, z in bw]
        tube("brow", curve(pt, 6), np.interp(np.linspace(0, 1, 25), [0, .25, .7, 1], [.0060, .0078, .0060, .0012]), mat("brow" + key, L["hair"], .6), .55, groove=.12)

    # lips: a wide closed smile, one corner higher
    lip = mat("lip" + key, L["lip"], .24, coat=.6)
    on = lambda x, z, o=0.: cast(skull, (HX + x, 0, z), (0, -1, 0), .4)[0][0] + (0, o, 0)
    UP = [(-.050, 1.2860), (-.030, 1.2790), (-.010, 1.2810), (0, 1.2775), (.010, 1.2815), (.030, 1.2815), (.052, 1.2930)]
    LO = [(-.047, 1.2840), (-.028, 1.2700), (-.010, 1.2620), (0, 1.2610), (.012, 1.2625), (.030, 1.2720), (.049, 1.2905)]
    m1 = curve([on(x, z, .001) for x, z in UP], 5)
    m2 = curve([on(x, z, .0) for x, z in LO], 5)
    r1 = np.interp(np.linspace(0, 1, len(m1)), [0, .2, .42, .5, .58, .8, 1], [.0025, .0078, .0098, .0076, .0098, .0078, .0025])
    r2 = np.interp(np.linspace(0, 1, len(m2)), [0, .2, .5, .8, 1], [.0025, .0085, .0118, .0085, .0025])
    lipf = lambda P: np.minimum(chain(P, m1, r1), chain(P, m2, r2))
    solid("lips", lipf, (-.07, -.21, 1.235), (.07, -.10, 1.315), lip, .0014)
    tube("smile", curve([on(x, z, -.0085) for x, z in ((-.044, 1.2835), (-.022, 1.2738), (0, 1.2705), (.022, 1.2750), (.046, 1.2900))], 5), .0011, mat("mouth", "#2A0508", .7))
    many("mole", [(on(-.062, 1.302, 0), (0, -1, 0))], mat("mole", "#2A120C", .6), .0030, ball=True)

    FLAG[0] = False
    # nails
    for s in (-1, 1):
        nl = lambda P: np.min([ell(P, p + v / np.linalg.norm(v) * r * .7 + (0, -.0015, 0), (r * .85, r * .85, r * .95)) for p, v, r in H[s][3]], 0)
        c0 = np.array(ARMS[s][1])
        solid("nails", nl, c0 - .16, c0 + .16, lip, .0024)

    FLAG[0] = True
    # ---------------- hair: a cap and big sculpted locks
    H1, H2 = lin(L["hair"]), lin(L["hair2"])
    hcol = lambda t, r: (H1 * (.55 + .9 * r[:, None])) * (1 - .55 * t[:, None] * r[:, None]) + H2 * (.55 * t * (.3 + .7 * r))[:, None]
    pr = L["part"]

    def cap(P):
        q = hc(P)
        d = ell(q, (0, .020, 1.440), (.172, .178, .190))
        line = 1.505 - .85 * np.maximum(np.abs(q[:, 0] - pr) - .02, 0) ** 1.25 - 1.6 * np.maximum(q[:, 1] + .075, 0)
        fl = K.F(.0018) * np.cos(np.arctan2(q[:, 0] - pr, q[:, 1] - .02) * 34)
        return smax(d + fl, (line - q[:, 2]) * K.F(.55), .012)
    solid("cap", cap, (-.22, -.20, 1.16), (.22, .24, 1.64), hair_m, .0040, lambda P: hcol(np.zeros(len(P)), .5 + .5 * np.cos(np.arctan2(P[:, 0] - HX - pr, P[:, 1] - .02) * 34)))
    n, SD = 40, L["side"]
    sk = lambda z: .174 * np.sqrt(np.clip(1 - ((z - 1.440) / .194) ** 2, 0, 1))                           # the skull at that height
    for i in range(n):                                                                                # long loose curls; more of them over one shoulder
        f = i / (n - 1)
        a = -2.25 + 4.50 * f
        lay = i % 3
        front = step(1.5, 2.1, abs(a))
        ln = .72 + .08 * math.cos(a) + .03 * rng.uniform(-1, 1) - .05 * lay - .30 * front * (0 if a * SD > 0 else 1)
        t = np.linspace(0, 1, 84)
        z = 1.626 - .006 * lay - ln * t ** 1.12
        low = step(1.44, 1.24, z)
        r_ = np.where(z > 1.436, sk(z), .172) + .010 + .010 * lay + low * (.052 + .016 * lay) - .060 * step(1.16, .98, z)
        ph = rng.uniform(0, 6.28)
        amp = (.010 + .017 * step(.25, .7, t)) * step(.10, .35, t)
        turn = t * (15 + 3 * rng.uniform(-1, 1)) + ph
        r_ = r_ + amp * np.cos(turn)
        ab = a + amp * 1.0 * np.sin(turn) / np.maximum(r_, .05) - .20 * np.sign(a) * front * step(.3, .8, t)
        x, y = HX + pr * .6 * step(.25, 0, t) + np.sin(ab) * r_, .022 + np.cos(ab) * r_ * np.where(np.cos(ab) > 0, 1., .70)
        y = y - .035 * front * low
        tube("lock", np.stack([x, y, z], 1), np.interp(t, [0, .10, .45, .85, 1], [.014, .024, .027, .021, .002]), hair_m, .62, 16, (math.sin(a), math.cos(a), 0), .10, hcol)
    sweep = [((pr, -.128, 1.566), (s * .066 + pr * .6, -.156, 1.545), (s * .140, -.100, 1.500), (s * .172, -.040, 1.400), (s * .182, -.040, 1.290), (s * .186, -.030, 1.200)) for s in (-1, 1)]
    for s, q in zip((-1, 1), sweep):
        for o in (0, 1, 2):
            c = curve([np.array(p) + (HX, .012 * o, .020 * o * (1 - .5 * i / len(q))) for i, p in enumerate(q)], 8)
            t = np.linspace(0, 1, len(c))
            c[:, 0] += s * .014 * np.sin(t * 17 + o) * step(.4, .7, t)
            c[:, 1] += .012 * np.cos(t * 17 + o) * step(.4, .7, t)
            tube("fringe", c, np.interp(t, [0, .2, .7, 1], [.010, .026, .024, .003]), hair_m, .50, 20, (s * .5, -1, .3), .11, hcol)

    FLAG[0] = False
    # ---------------- top: a full sequinned bodice, straps, coins and beads below it
    a_ = lambda P: np.arctan2(P[:, 0] + .014, -(P[:, 1] - .0))
    HEM = .972
    neck_z = lambda a: np.interp(np.abs(a), [0, .30, .75, 1.35, 2.0, PI], [1.064, 1.078, 1.092, 1.062, 1.040, 1.034])

    def top(P):
        d = trunk(P) - K.F(.0085)
        return smax(smax(d, P[:, 2] - neck_z(a_(P)).astype(K.F), .006), K.F(HEM) + .0 * P[:, 0] - P[:, 2], .006)
    solid("top", top, (-.24, -.22, .95), (.24, .18, 1.12), seq, .0036)

    def ring(sdf, zf, n=120, c=(-.014, 0), off=.0):
        a = np.linspace(-PI, PI, n, endpoint=False)
        d = np.stack([np.sin(a), -np.cos(a), 0 * a], 1)
        z = zf(a) if callable(zf) else np.full(n, zf)
        p, nn = cast(sdf, np.stack([0 * a + c[0], 0 * a + c[1], z], 1), d, .55)
        nn = nn * (1, 1, .2)
        ok = np.abs(sdf(p.astype(K.F))) < .004
        return (p + nn * off)[ok], nn[ok], a[ok]
    closed = lambda p: np.concatenate([p, p[:2]])
    p, nn, a = ring(top, lambda a: neck_z(a) - .006)
    tube("trim", closed(p), .0058, gold)
    p, nn, a = ring(top, HEM + .007)
    tube("trim", closed(p), .0062, gold)

    def fringe(p, nn, long, every=2, coins=True, m=gold):
        sp, bd = [], []
        for i in range(0, len(p), every):
            ln = long(i) if callable(long) else long
            q0 = p[i] + nn[i] * .004
            k = max(int(ln / .0085), 1)
            for j in range(k):
                bd.append((q0 + nn[i] * .003 - (0, 0, .0085 * (j + 1)), (0, 0, 1)))
            if coins:
                sp.append((q0 + nn[i] * .004 - (0, 0, .0085 * k + .012), nn[i] + rng.normal(0, .10, 3)))
        many("beads", bd, m, .0036, ball=True)
        if sp:
            many("coins", sp, gold, .0098)
    p, nn, a = ring(top, HEM + .004, 84)
    fringe(p, nn, lambda i: .020 + .016 * (.5 + .5 * math.cos(a[i] * 6)))
    for s in (-1, 1):                                                                                 # straps over the shoulders
        q = [cast(trunk, (s * .072 - .010, 0, z), (0, -1, 0))[0][0] for z in (1.080, 1.105)] + [np.array([s * .080 - .008, .012, 1.146 + .006 * w])] + [cast(trunk, (s * .074 - .010, 0, z), (0, 1, 0))[0][0] for z in (1.100, 1.040)]
        tube("strap", curve(q, 6), .0145, seq, .38, 14, (0, -1, .3))
    def swirl(sdf, at, R0, turns, sg, m=lace, w_=.0036, c=(-.014, 0)):
        """A curl of beaded cord laid on the cloth, seen from the front."""
        t = np.linspace(0, 1, 26)
        g = sg * (t * turns * 2 * PI) + (PI / 2 if sg > 0 else PI / 2)
        q = np.stack([at[0] + sg * R0 * (1 - .82 * t) * np.cos(g), 0 * t + c[1], at[1] + R0 * (1 - .82 * t) * np.sin(g)], 1)
        p, nn = cast(sdf, q, (0, -1, 0), .5)
        ok = np.abs(sdf(p)) < .004
        if ok.sum() > 5:
            tube("lace", p[ok] + nn[ok] * .0015, np.linspace(w_, w_ * .6, ok.sum()), m, 1., 8)
            many("pearl", [(p[ok][-1] + nn[ok][-1] * .003, nn[ok][-1])], gem, w_ * 1.7, ball=True)
    X0 = -.014
    for s in (-1, 1):
        for x, z, R0, tn in ((.022, 1.058, .015, 1.1), (.052, 1.070, .014, 1.2), (.082, 1.066, .014, 1.2), (.108, 1.052, .012, 1.1), (.030, 1.022, .013, 1.1), (.060, 1.000, .012, 1.1), (.092, 1.002, .012, 1.1)):
            swirl(top, (X0 + s * x, z), R0, tn, s)
        for k, dz in enumerate((.050, .078)):                                                          # fine chains swing from the middle to the side
            u = np.linspace(0, 1, 26)
            x = X0 + s * (.012 + (.128 - .004 * k) * u)
            z = HEM + .004 - dz * 4 * u * (1 - u) * (1 - .35 * u)
            p, nn = cast(lambda P: np.minimum(trunk(P), top(P)), np.stack([x * .55, 0 * u + .01, z], 1), np.stack([(x - X0) * 7.5, 0 * u - 1, 0 * u], 1), .4)
            many("drape", [(a_1 + b_ * .004, b_) for a_1, b_ in zip(curve(p, 2), curve(nn, 2))], gold, .0036, ball=True)
    c0, n0 = cast(top, (X0, 0, 1.040), (0, -1, 0))
    many("brooch", [(c0[0] + n0[0] * .004, n0[0])], lace, .019)
    many("stone", [(c0[0] + n0[0] * .008, n0[0])], gem, .011, ball=True)
    for k in range(-3, 4):                                                                             # the long tassel in the middle
        o = c0[0] + n0[0] * .010
        ln = .105 - .012 * abs(k)
        many("tassel", [(o + (k * .0062, -.004, -.018 - .0075 * j), (0, 0, 1)) for j in range(int(ln / .0075))], lace, .0034, ball=True)
    # necklace
    a = np.linspace(-PI, PI, 40)
    p, nn = cast(trunk, np.stack([0 * a - .006, 0 * a + .010, 1.128 - .036 * np.cos(a * .82)], 1), np.stack([np.sin(a), -np.cos(a), .45 + 0 * a], 1), .4)
    tube("necklace", p + nn * .003, .0042, gold)
    many("drops", [(q + n_ * .005 - (0, 0, .010), n_) for q, n_ in zip(p[13:-13:2], nn[13:-13:2])], gold, .0085)
    many("pendant", [(p[20] + nn[20] * .006 - (0, 0, .016), nn[20])], gem, .010, ball=True)

    # ---------------- skirt: long, falls in deep folds from the hip belt
    def skirt_r(P):
        q = hipz(P)
        z = q[:, 2]
        t = np.clip((K.F(.79) - z) / K.F(.77), 0, 1)
        r = np.interp(t, [0, .10, .30, .60, 1], [.174, .196, .216, .246, .330])
        x, y = q[:, 0] - (.040 - .035 * t), (q[:, 1] - .018) / K.F(.86)
        a = np.arctan2(x, -y)
        amp = np.interp(t, [0, .12, .5, 1], [0, .0025, .013, .032])
        fold = amp * (np.cos(a * 15 + .7 * np.sin(a * 3) + 1.8 * t) + .35 * np.cos(a * 27 + 2 + t))
        return np.sqrt(x * x + y * y) - (r + fold), a, t

    C1, C2 = lin(L["cloth"]), lin(L["cloth2"])

    def sheet(name, lo, hi, m, off, amp_k, na, tone=1., t1=1., wave=0.):
        """The skirt between the angles lo(t) and hi(t), from the belt to the hem."""
        nt = 90
        t = np.linspace(.005, t1, nt)[:, None]
        u = np.linspace(0, 1, na)[None]
        a = lo(t) * (1 - u) + hi(t) * u
        r = np.interp(t, [0, .10, .30, .60, 1], [.174, .196, .216, .246, .330])
        amp = np.interp(t, [0, .12, .5, 1], [0, .0025, .012, .030]) * amp_k
        ph = a * 15 + .7 * np.sin(a * 3) + 1.8 * t
        R = r + off + amp * (np.cos(ph) + .35 * np.cos(a * 27 + 2 + t)) + wave * t * np.sin(a * 40)
        x = .040 - .035 * t + np.sin(a) * R
        y = .018 - np.cos(a) * R * .86
        z = .795 - .775 * t + .008 * np.cos(a * 5) * t + .16 * (x - .040) * (1 - t) ** .6
        f = .5 + .5 * np.cos(ph)
        c = C1 * (.40 + .85 * f)[..., None] * tone
        g = (step(.45, 1., t) * (.25 + .75 * f))[..., None]
        c = c * (1 - .6 * g) + C2 * .6 * g
        band = t > .945 * t1
        c = np.where(np.broadcast_to(band[..., None], c.shape), lin(L["metal"]) * (.55 + .5 * f)[..., None], c)
        me = bpy.data.meshes.new(name)
        me.from_pydata(np.stack([x, y, z], -1).reshape(-1, 3).tolist(), [], [(i * na + j, i * na + j + 1, (i + 1) * na + j + 1, (i + 1) * na + j) for i in range(nt - 1) for j in range(na - 1)])
        ob = link(me, m, c.reshape(-1, 3))
        so = ob.modifiers.new("t", "SOLIDIFY")
        so.thickness, so.offset = .004, 1.
        return np.stack([x, y, z], -1)
    A0 = .46                                                                                          # opens over her left leg, from a little above the knee
    gap = lambda t: np.interp(t, [0, .40, .52, 1], [0, .0, .17, .40])
    sheet("satin", lambda t: A0 + gap(t), lambda t: A0 - gap(t) + 2 * PI, silk, 0., 1., 420)
    G = sheet("panel", lambda t: -.62 - .10 * t, lambda t: np.minimum(A0 - .02 - gap(t), .40) * 1., seq2, .010, .45, 90)
    e = G[int(.945 * 90):, ::2]
    for j in (0, -1):
        tube("paneledge", G[2:, j] + (0, -.004, 0), .0042, gold)
    tube("panelhem", G[-1] + (0, -.004, .004), .0060, gold)
    tube("panelhem", G[-6] + (0, -.004, .0), .0045, gold)
    if True:
        solid("leg", leg, (.0, -.29, .0), (.24, .10, .62), skin_m, .0042, lambda P: np.broadcast_to(SKIN, (len(P), 3)))
        shoe = lambda P: np.minimum(smax(chain(P, [(.111, -.070, .110), (.113, -.110, .080), (.116, -.180, .036), (.116, -.236, .026)], (.040, .038, .037, .023), .02), np.where(P[:, 1] < -.175, P[:, 2] - .062, P[:, 2] - .100 + .20 * (P[:, 1] + .175) * 0), .006),
                                    np.minimum(cone(P, (.110, -.052, .100), (.110, -.040, .006), .020, .0085), torus(P, (.110, -.083, .166), .0325, .0050)))
        solid("shoe", lambda P: smax(shoe(P), -P[:, 2] + .001, .002), (.04, -.29, -.004), (.19, .02, .19), gold, .0030)

    # ---------------- hip belt: a shaped band low on the hips, coins in rows, long beads
    BT = lambda a: .806 + .0 * a
    BB = lambda a: .742 - .034 * np.exp(-(a / .55) ** 2) - .020 * np.exp(-((np.abs(a) - PI) / .7) ** 2) + .010 * np.cos(a * 8)

    def hips(P):
        return np.minimum(skirt_r(P)[0] * K.F(.8), smax(trunk(P), hipz(P)[:, 2] - K.F(.86), .01))

    def belt(P):
        q = hipz(P)
        a = np.arctan2(q[:, 0] - .036, -(q[:, 1] - .018))
        d = hips(P) - K.F(.018)
        return smax(smax(d, q[:, 2] - BT(a).astype(K.F), .006), BB(a).astype(K.F) - q[:, 2], .006)
    solid("belt", belt, (-.30, -.26, .66), (.36, .30, .86), seq, .0036)

    def ringh(zf, n):
        a = np.linspace(-PI, PI, n, endpoint=False)
        d = np.stack([np.sin(a), -np.cos(a), 0 * a], 1)
        r0 = .22
        z = zf(a)
        z = z + .16 * (np.sin(a) * r0)
        p, nn = cast(belt, np.stack([0 * a + .036, 0 * a + .018, z], 1), d, .6)
        z2 = zf(a) + .16 * (p[:, 0] - .04)
        p, nn = cast(belt, np.stack([0 * a + .036, 0 * a + .018, z2], 1), d, .6)
        ok = np.abs(belt(p.astype(K.F))) < .004
        return p[ok], (nn * (1, 1, .1))[ok], a[ok]
    p, nn, a = ringh(lambda a: BT(a) - .007, 150)
    tube("trim", closed(p), .0068, gold)
    p, nn, a = ringh(lambda a: BB(a) + .007, 220)
    tube("trim", closed(p), .0062, gold)
    hipc = (.036, .018)
    for s in (-1, 1):
        for x, z, R0, tn in ((.026, .762, .021, 1.2), (.060, .776, .019, 1.2), (.030, .732, .015, 1.1), (.094, .776, .018, 1.2), (.126, .778, .016, 1.1), (.074, .748, .012, 1.1), (.110, .752, .011, 1.1)):
            swirl(belt, (.036 + s * x, z + .16 * s * x), R0, tn, s, w_=.0042, c=hipc)
    c1, n1 = cast(belt, (.036, .018, .770), (0, -1, 0), .5)
    many("beltbrooch", [(c1[0] + n1[0] * .005, n1[0])], lace, .024)
    many("beltstone", [(c1[0] + n1[0] * .010, n1[0])], gem, .0145, ball=True)
    p, nn, a = ringh(lambda a: BB(a) + .004, 120)
    fringe(p, nn, lambda i: .034 + .020 * (.5 + .5 * math.cos(a[i] * 8 + PI)), 1)
    for s in (-1, 1):                                                                                  # long golden cords at both hips
        for k in range(7):
            aa = s * (1.02 + .055 * k)
            q0 = cast(belt, (.036, .018, .765 + .16 * math.sin(aa) * .20), (math.sin(aa), -math.cos(aa), 0), .6)
            if abs(belt(q0[0])[0]) < .004:
                b = q0[0][0] + q0[1][0] * .008
                out_ = np.array([math.sin(aa), -math.cos(aa), 0])
                ln = .24 + .10 * math.sin(k / 6 * PI)
                many("cord", [(b + out_ * (.060 * (j * .0095 / .34)) - (0, 0, .0095 * j), (0, 0, 1)) for j in range(int(ln / .0095))], gold, .0046, ball=True)
                many("cordend", [(b + out_ * .062 * ln / .34 - (0, 0, ln + .010), (0, 0, 1))], gold, .0095, ball=True)

    # ---------------- jewellery and cuffs
    for s in (-1, 1):
        e, wr, hd = (np.array(v, float) for v in ARMS[s])
        ax = (wr - e) / np.linalg.norm(wr - e)
        for f in (.74, .80, .86, .92):
            c = e * (1 - f) + wr * f
            o = np.linspace(0, 2 * PI, 40)
            u = np.cross(ax, (0, 1., 0)); u /= np.linalg.norm(u); v = np.cross(ax, u)
            q = np.stack([cast(lambda P: arm(P, s), c, u * math.cos(t) + v * math.sin(t), .09)[0][0] for t in o])
            tube("bangle", q + (q - c) * .14, .0046, gold if f not in (.80,) else lace)
        b, x = sh[s] * .52 + e * .48, (e - sh[s]) / np.linalg.norm(e - sh[s])
        u = np.cross(x, (0, 1., 0)); u /= np.linalg.norm(u); v = np.cross(x, u)
        q = np.stack([b + (u * math.cos(t) + v * math.sin(t)) * .0475 for t in np.linspace(0, 2 * PI, 40)])
        tube("armlet", q, .0070, gold, 1.6)
        FLAG[0] = True
        ear = np.array([HX + s * .166, -.040, 1.318])
        t = np.linspace(0, 2 * PI, 40)
        tube("hoop", np.stack([0 * t + ear[0], ear[1] + .027 * np.sin(t), ear[2] - .030 + .029 * np.cos(t)], 1), np.interp(np.abs(t - PI), [0, PI], [.0068, .0030]), gold)
        many("eardrop", [(ear + (0, .018 * k, -.068 + abs(k) * .008), (s, -.4, 0)) for k in (-1, 0, 1)], gold, .0085)
        FLAG[0] = False
    if L["arms"] == "up":
        many("zill", ZILL, gold, .024, .14)
    FLAG[0] = True
    # a jewel on the forehead, on a thin chain; a flower beside her face
    a = np.linspace(-1.25, 1.25, 30)
    p, nn = cast(lambda P: np.minimum(cap(P), skull(P)), np.stack([0 * a + HX, 0 * a, 1.500 + .040 * (np.abs(a) / 1.25) ** 1.5], 1), np.stack([np.sin(a), -np.cos(a), 0 * a], 1), .4)
    if L["arms"] != "crown":
        tube("tiara", p + nn * .004, .0036, gold)
        many("tiaradrop", [(q + n_ * .005 - (0, 0, .006), n_) for q, n_ in zip(p[9:21:2], nn[9:21:2])], gold, .0070)
        many("tiarastone", [((p[14] + p[15]) / 2 + nn[14] * .008 - (0, 0, .008), nn[14])], gem, .0105, ball=True)
    if L["arms"] != "veil":
        SG = -L["side"]
        c = np.array([HX + SG * .168, -.088, 1.462])
        v = np.array([SG * .62, -.76, .16]); v /= np.linalg.norm(v)
        u = np.cross(v, (0, 0, 1.)); u /= np.linalg.norm(u); x = np.cross(v, u)
        petal = mat("petal", "#F4E3DA" if key == "mor" else "#D01530", .5)
        for lay, (nq, ln_, wd_) in enumerate(((6, .050, .021), (5, .030, .015))):
            for i in range(nq):
                g = (i + .5 * lay) / nq * 2 * PI
                o = u * math.cos(g) + x * math.sin(g)
                tube("petal", curve([c + v * .008 * lay, c + o * ln_ * .5 + v * (.012 + .010 * lay), c + o * ln_ + v * (.004 + .014 * lay)], 6), np.interp(np.linspace(0, 1, 13), [0, .6, 1], [wd_ * .4, wd_, wd_ * .35]), petal, .28, 14, v)
        many("bud", [(c + v * .018, v)], gold, .010, ball=True)
    FLAG[0] = False

    # ---------------- veil
    if L["arms"] == "veil":
        a0, a1 = H[-1][0], H[1][0]
        n, k = 90, 26
        u, v = np.meshgrid(np.linspace(0, 1, n), np.linspace(0, 1, k), indexing="ij")
        mid = np.array([0, .30, 1.02])
        c = ((1 - u) ** 2)[..., None] * a0 + (2 * u * (1 - u))[..., None] * (mid * 1.0) + (u ** 2)[..., None] * a1
        width = .10 + .52 * np.sin(PI * u) ** .7
        V = c + np.stack([.05 * np.sin(u * 2 * PI) * v, .10 * v * np.sin(PI * u) + .030 * np.sin(v * 15 + 3 * np.cos(u * PI)) * np.sin(PI * u) ** .5, -(v - .15) * width], -1)
        for s, q in ((0, H[-1]), (1, H[1])):
            pass
        me = bpy.data.meshes.new("veil")
        me.from_pydata(V.reshape(-1, 3).tolist(), [], [(i * k + j, (i + 1) * k + j, (i + 1) * k + j + 1, i * k + j + 1) for i in range(n - 1) for j in range(k - 1)])
        m = mat("veil" + key, L["cloth2"], .45)
        b = next(x for x in m.node_tree.nodes if x.type == "BSDF_PRINCIPLED")
        b.inputs["Alpha"].default_value = .72
        link(me, m)
        e = np.concatenate([V[:, -1]])
        tube("veiledge", e, .0042, gold)
        for i, z in ((0, a0), (-1, a1)):                                                               # the ends hang from her hands
            q = [np.array(z) + (math.copysign(.02, z[0]) * t, .01, .01 - .34 * t) for t in np.linspace(0, 1, 14)]
            for o in (-.016, 0, .016):
                tube("tail", curve([p_ + (o * (1 + 3 * j / 14), .006 * math.sin(j + o * 90), 0) for j, p_ in enumerate(q)], 3), np.interp(np.linspace(0, 1, 40), [0, .1, 1], [.008, .014, .024]), m, .25, 14, (0, -1, 0))
    # ---------------- grown-up proportions
    C = np.array(HEAD_C)
    for ob in ROOT[0].children:
        me = ob.data
        V = np.empty(len(me.vertices) * 3, np.float32)
        me.vertices.foreach_get("co", V)
        V = V.reshape(-1, 3)
        if ob["head"]:
            k = np.ones(len(V))
        elif ob.name.startswith("body"):
            k = step(1.180, 1.250, V[:, 2]) * step(.034, .014, skull(V.astype(K.F))) * step(.002, .014, np.minimum(np.minimum(hand(V.astype(K.F), 1), hand(V.astype(K.F), -1)), np.minimum(arm(V.astype(K.F), 1), arm(V.astype(K.F), -1))))
        else:
            k = np.zeros(len(V))
        V = C + (V - C) * (1 - (1 - HEAD_K) * k)[:, None]
        V[:, 2] = np.where(V[:, 2] < .80, V[:, 2] * LEG_K, V[:, 2] + .80 * (LEG_K - 1))
        me.vertices.foreach_set("co", V.astype(np.float32).ravel())
        me.update()
    print("[G284]", key, "built", flush=True)
    return ROOT[0]


# ------------------------------------------------------------------ pictures
def label(cam, text, size, y, z=-4.):
    c = bpy.data.curves.new("t", "FONT")
    c.body, c.size, c.align_x = text, size, "CENTER"
    o = bpy.data.objects.new("t", c)
    bpy.context.scene.collection.objects.link(o)
    o.parent, o.location = cam, (0, y, z)
    m = bpy.data.materials.new("t")
    m.use_nodes = True
    b = next(n for n in m.node_tree.nodes if n.type == "BSDF_PRINCIPLED")
    b.inputs["Base Color"].default_value, b.inputs["Emission Color"].default_value, b.inputs["Emission Strength"].default_value = (0, 0, 0, 1), (1, 1, 1, 1), 1.
    c.materials.append(m)
    return o


def shot(cam, path, target, d, dist, w, h, lens=60):
    sc = bpy.context.scene
    d = Vector(d).normalized()
    cam.data.lens = lens
    cam.location = Vector(target) + d * dist
    cam.rotation_euler = (-d).to_track_quat("-Z", "Y").to_euler()
    sc.render.resolution_x, sc.render.resolution_y, sc.render.filepath = w, h, path
    bpy.ops.render.render(write_still=True)


def friend(name, clip, x):
    """One of the ship's people, for size and style."""
    before = set(bpy.data.objects)
    bpy.ops.import_scene.fbx(filepath=os.path.join(K.ROOT, "SourceArt", "Art", "Characters", "G50", "SK_Trader_" + name + ".fbx"))
    new = [o for o in bpy.data.objects if o not in before]
    arm = next(o for o in new if o.type == "ARMATURE")
    T = os.path.join(K.ROOT, "SourceArt", "Art", "Characters", "G50", "Textures", "T_Trader_" + name + "_")
    for o in new:
        if o.type == "MESH":
            m = bpy.data.materials.new(name)
            K.textured(m, {k: T + k + ".png" for k in ("BC", "N", "ORM")})
            o.data.materials.clear()
            o.data.materials.append(m)
    K.use_clip(arm, os.path.join(K.ROOT, "SourceArt", "Art", "Characters", "G50", "Anim_Trader_" + clip + ".fbx"), .4)
    arm.location.x += x


if __name__ == "__main__":                                                                              # build_dancer_g284.py borrows the tools above
    bpy.ops.wm.read_factory_settings(use_empty=True)
    sc = bpy.context.scene
    K.studio(sc)
    sc.cycles.samples = 16 if QUICK else 48
    cam = bpy.data.objects.new("cam", bpy.data.cameras.new("cam"))
    sc.collection.objects.link(cam)
    sc.camera = cam
    fl = bpy.data.meshes.new("floor")
    fl.from_pydata([(-9, -9, 0), (9, -9, 0), (9, 9, 0), (-9, 9, 0)], [], [(0, 1, 2, 3)])
    sc.collection.objects.link(bpy.data.objects.new("floor", fl))
    fl.materials.append(mat("floor", "#4A4650", .8))
    who = ARG.get("who", ",".join(LOOKS)).split(",")
    views = ARG.get("views", "on,yuz,arka").split(",")
    made = {}
    for k in who:
        for o in made.values():
            for q in o.children_recursive:
                q.hide_render = True
        made[k] = dancer(k)
        if "on" in views:
            t = label(cam, LOOKS[k]["name"], .11, 1.00)
            shot(cam, os.path.join(OUT, k + "_on.png"), (0, 0, .98), (.22, -1, .06), 4.3, 720, 1000, 62)
            t.hide_render = True
        if "yuz" in views:
            shot(cam, os.path.join(OUT, k + "_yuz.png"), (0, -.02, 1.52), (.30, -1, .02), 1.75, 640, 640, 80)
        if "arka" in views:
            shot(cam, os.path.join(OUT, k + "_arka.png"), (0, 0, .98), (-.55, 1, .10), 4.3, 720, 1000, 62)
    if "group" in ARG:
        X = dict(zip(who, np.linspace(-1.25, 1.25, len(who))))
        for k, o in made.items():
            o.location.x = X[k]
            for q in o.children_recursive:
                q.hide_render = False
        friend("Club", "Club_Idle", -2.45)
        friend("Casino", "Casino_Idle", 2.45)
        for x in (-2.2, 2.2):
            l = bpy.data.lights.new("l", "AREA")
            l.energy, l.size = 80, 1.5
            o = bpy.data.objects.new("l", l)
            sc.collection.objects.link(o)
            o.location = (x, -3, 2.6)
            o.rotation_euler = (Vector((x, 0, .9)) - o.location).to_track_quat("-Z", "Y").to_euler()
        shot(cam, os.path.join(OUT, "grup.png"), (0, 0, .97), (0, -1, .06), 7.8, 2000, 900, 50)
    print("[G284] done", flush=True)
