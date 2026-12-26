"""
G-199: SM_Fish_BackRope, the rope with which a prisoner carries a tuna on the back.

  blender --background --factory-startup --python Tools/Blender/build_back_rope_g199.py -- [bake] [art=<SourceArt/Art of a checkout that has it>]

Made in the space of the shared body's rest pose (SK_Av_Body: origin on the ground between the feet, metres, Z up, front = -y here, +Y in Unreal; its left is +x).
The fish hangs with one flat side on the back, tail behind the right shoulder, head at the left hip. Two turns round the tail, two round the shoulders of the fish, and one strap
that goes from the tail over the right shoulder, across the chest, below the left arm and back to the fish.
The strap is a string that is pulled tight round the clothes prisoners wear: it lies on every one of them.
Out: SourceArt/Art/Fishing/G199/SM_Fish_BackRope.fbx, Textures/T_BackRope_{BC,N,ORM}.png (1024); pictures in Saved/G199. The place of the fish is printed for the game.
"""
import math
import os
import sys

import bpy
from mathutils import Matrix, Vector
from mathutils.bvhtree import BVHTree

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import build_fish_station_g163 as fs                                                               # noqa: E402
import build_trade_goods_g98 as g98                                                                # noqa: E402
import tool_kit_g91 as tk                                                                          # noqa: E402
from build_dorm_gym_g27 import exact                                                               # noqa: E402
from build_workzones_g35_kit import COATS, layer                                                   # noqa: E402
from tool_kit_g91 import kit, style                                                                # noqa: E402

PI, sin, cos = math.pi, math.sin, math.cos
WORDS = sys.argv[sys.argv.index("--") + 1:] if "--" in sys.argv else []
ART = next((w[4:] for w in WORDS if w.startswith("art=")), os.path.join(kit.ROOT, "SourceArt", "Art"))
OUT = os.path.join(kit.ROOT, "SourceArt", "Art", "Fishing", "G199")
LOOK = os.path.join(kit.ROOT, "Saved", "G199")

R = 0.0090                                                                                         # the rope is 1.8 cm thick
TURN, LEAN, MID = math.radians(45), math.radians(10), Vector((0.03, 0.406, 0.84))                   # the fish: how it slants, leans to the back, where its origin is
TAIL, FRONT = -0.386, 0.301                                                                        # where the turns lie along the fish (its x, metres)
WEAR = ("Top_PrisonTee", "Top_StripedShirt", "Top_Sweatshirt", "Top_Jumpsuit", "Top_WorkBib", "Top_Chambray", "Top_TankTop", "Top_Vest")

d_ = Vector((sin(TURN), 0, -cos(TURN)))
b_ = Vector((cos(TURN), 0, sin(TURN)))
SPIN = Matrix.Rotation(LEAN, 3, "X") @ Matrix((d_, b_.cross(d_), b_)).transposed()                  # columns: where the fish's x (head), y and z (back) point
FISH = Matrix.Translation(MID) @ SPIN.to_4x4()

style("br_rope", kind="plain", a="#B2935F", b="#876A40", under="#DCC492", wear=0.45, rough=0.94, bump=0.5, grime=0.75, edge=0.003, dust=0.0, streaks=0.0)


def _rope(m):
    layer(m, "#CDB27C", lambda N: N.ramp(N.noise(N.vec(N.pos, (170.0, 170.0, 60.0)), 1.0, 3.0), 0.55, 0.68, 0.55), depth=0.0006)                # single fibres
    layer(m, "#5E6B6A", lambda N: N.ramp(N.noise(N.pos, 6.0, 4.0), 0.56, 0.72, 0.40), rough=0.7, keep=0.6)                                       # wet and dirty from the sea
    g98.twist(0.026, "#43301B")(m)


COATS["br_rope"] = _rope


def geo(path):
    """Points and faces of a model as it stands"""
    bpy.ops.wm.read_factory_settings(use_empty=True)
    bpy.ops.import_scene.fbx(filepath=os.path.join(ART, path))
    V, F = [], []
    for o in bpy.data.objects:
        if o.type == "MESH":
            n = len(V)
            V += [o.matrix_world @ v.co for v in o.data.vertices]
            F += [[n + i for i in p.vertices] for p in o.data.polygons]
    return V, F


def largest(V, F):
    """The faces of the fish's body, without fins and eyes"""
    root = list(range(len(V)))

    def find(a):
        while root[a] != a:
            root[a] = root[root[a]]
            a = root[a]
        return a
    seen = {}
    for i, v in enumerate(V):
        root[find(i)] = find(seen.setdefault(tuple(round(c, 5) for c in v), i))
    for f in F:
        for i in f[1:]:
            root[find(i)] = find(f[0])
    n = {}
    for i in range(len(V)):
        n[find(i)] = n.get(find(i), 0) + 1
    top = max(n, key=n.get)
    return [f for f in F if find(f[0]) == top]


def trunk(V, F):
    """The bare skin without head and hands"""
    return V, [f for f in F if all(V[i].z < 1.165 and abs(V[i].x - 0.033) < 0.30 for i in f)]


av = lambda n: "Characters/Avatar/SK_Av_%s.fbx" % n
fV, fF = geo("Fishing/G163/SM_Fish_Tuna.fbx")
fF = largest(fV, fF)
SKIN = BVHTree.FromPolygons(fV, fF)                                                                # in the fish's own space
LAID = BVHTree.FromPolygons([FISH @ v for v in fV], fF)
CLOTH = [(n, BVHTree.FromPolygons(*geo(av(n))), 0.0115) for n in WEAR] + [("Body", BVHTree.FromPolygons(*trunk(*geo(av("Body")))), 0.0180), ("Top_Quilted", BVHTree.FromPolygons(*geo(av("Top_Quilted"))), 0.0020)]   # half of it sinks into the padding


def turns(x0, n=2, segs=14, start=0.0, step=0.0195, up=0.0):
    """Rope round the fish: points in the body's space"""
    out = []
    for i in range(int(n * segs) + 1):
        g, x = start + 2 * PI * i / segs, x0 + step * (i / segs - n / 2)
        ray = Vector((0, cos(g), sin(g)))
        h = SKIN.ray_cast(Vector((x, 0, up)) + ray * 0.6, -ray)[0]
        out.append(FISH @ (h + ray * R * 0.90))
    return out


def outside(p):
    """Puts a point of the strap on top of everything below it"""
    c = Vector((0.033, 0.080, min(p.z, 0.93)))
    u = (p - c).normalized()
    r = (p - c).length
    far = 0.30 if p.z < 0.90 else 0.07                                                             # higher up a sleeve would be in the way
    for n, t, lift in CLOTH:
        h = t.ray_cast(c + u * (r + far), -u, r + far)
        if h[0]:
            r = max(r, (h[0] - c).length + lift / max(0.45, abs(h[1].dot(u))))
    p = c + u * r
    h, n, _, dist = LAID.find_nearest(p)
    if (p - h).dot(n) < R * 1.1 and dist < 0.1:
        p = h + n * R * 1.1
    return p


def string(guide, n, pinned, rounds=260):
    """Pulled tight along the guide; pinned: {place 0..1: x it keeps} (a strap does not slide off the shoulder: friction)"""
    G = [Vector(p) for p in guide]
    run = [0.0]
    for a, b in zip(G, G[1:]):
        run.append(run[-1] + (b - a).length)

    def at(s):
        i = next(i for i in range(len(run) - 1) if s <= run[i + 1] + 1e-9)
        return G[i].lerp(G[i + 1], (s - run[i]) / (run[i + 1] - run[i]))
    P = [at(run[-1] * i / n) for i in range(n + 1)]
    keep = {min(range(n + 1), key=lambda i: (P[i] - Vector(q)).length): Vector(q) for q in pinned}
    for _ in range(rounds):
        P = [P[0]] + [P[i] * 0.4 + (P[i - 1] + P[i + 1]) * 0.3 for i in range(1, n)] + [P[-1]]
        for i, q in keep.items():
            P[i].x = q.x
            if abs(q.x) > 0.15:
                P[i].z = q.z
        P = [P[0], P[1]] + [outside(p) for p in P[2:-2]] + [P[-2], P[-1]]
    return P


def knot(a, p, along, r=0.0135, n=2.5):
    """The rope's end wound round the strap where it starts, and what is left of it"""
    along = Vector(along).normalized()
    x = along.orthogonal().normalized()
    y = along.cross(x)
    k = int(n * 7)
    P = [p + along * (0.004 + 0.0165 * i / 7) + (x * cos(2 * PI * i / 7) + y * sin(2 * PI * i / 7)) * r for i in range(k + 1)]
    e = (P[-1] - P[-2]).normalized()
    out = (P[-1] - p - along * (P[-1] - p).dot(along)).normalized()
    P += [P[-1] + e * 0.016 + out * 0.008, P[-1] + e * 0.030 + out * 0.012 - Vector((0, 0, 0.018)), P[-1] + e * 0.036 + out * 0.010 - Vector((0, 0, 0.045)), P[-1] + e * 0.034 + out * 0.012 - Vector((0, 0, 0.078))]
    with exact(a):
        a.tube(P, R * 0.94, "br_rope", segs=5)


def rope(bake):
    a = fs.Work("SM_BackRope", 199)
    kn = math.radians(78)                                                                          # both knots lie near the fish's back, a little to the outside
    tail, front = turns(TAIL, start=kn), turns(FRONT, start=kn)
    p0, p1 = tail[14], front[14]                                                                   # the strap starts at the second turn
    guide = [p0, p0.lerp(Vector((-0.150, 0.20, 1.17)), 0.5) + Vector((0, 0, 0.02)), (-0.150, 0.17, 1.17), (-0.150, 0.08, 1.18), (-0.120, -0.06, 1.10), (-0.03, -0.17, 1.00), (0.07, -0.21, 0.90), (0.21, -0.18, 0.83), (0.34, -0.02, 0.79), (0.36, 0.16, 0.775),
             (0.355, 0.29, 0.765), p1]
    P = string(guide, 62, [(-0.150, 0.08, 1.18)])
    with a.piece("SM_Fish_BackRope"):
        with exact(a):
            a.tube(tail, R, "br_rope", segs=6)
            a.tube(front, R, "br_rope", segs=6)
            a.tube(P, R, "br_rope", segs=6)
        knot(a, P[0], P[2] - P[0])
        knot(a, P[-1], P[-3] - P[-1])
    # how far it is from each of them, on the way from the shoulder to the left side
    way = [p for p in P if p.y < 0.16]
    for n, t, _ in CLOTH:
        D = sorted((t.find_nearest(p)[3] * 100 for p in way))
        print("[G199] strap, its middle above %-16s %.1f .. %.1f cm, half of it below %.1f" % (n, D[0], D[-1], D[len(D) // 2]))
    print("[G199] strap %.0f cm:" % (100 * sum((q - p).length for p, q in zip(P, P[1:]))), [tuple(round(c * 100) for c in p) for p in P[::4]])
    ob = a.split(1024, bake)["SM_Fish_BackRope"]
    return ob


def show(ob):
    """The body in its rest pose with prison clothes, fish and rope"""
    def bring(path, tex):
        old = set(bpy.data.objects)
        bpy.ops.import_scene.fbx(filepath=os.path.join(ART, path))
        new = [o for o in bpy.data.objects if o not in old]
        for o in new:
            if o.type != "MESH":
                continue
            for k in o.data.shape_keys.key_blocks if o.data.shape_keys else ():                      # the import leaves the sliders of the look editor half open
                k.value = 0.0
            m = bpy.data.materials.new("s")
            m.use_nodes = True
            nt = m.node_tree
            t = nt.nodes.new("ShaderNodeTexImage")
            t.image = bpy.data.images.load(os.path.join(ART, tex))
            s = next(x for x in nt.nodes if x.type == "BSDF_PRINCIPLED")
            nt.links.new(t.outputs[0], s.inputs["Base Color"])
            s.inputs["Roughness"].default_value = 0.7
            o.data.materials.clear()
            o.data.materials.append(m)
        return new
    for n in ("Body", "Pants_WorkPatched", "Shoes_WorkBoot"):
        bring(av(n), "Characters/Avatar/Textures/T_Av_%s_BC.png" % n)
    for o in bring("Fishing/G163/SM_Fish_Tuna.fbx", "Fishing/G163/Textures/T_Fish_Tuna_BC.png"):
        if o.type == "MESH":
            o.matrix_world = FISH
    for top in ("Top_PrisonTee", "Top_Quilted"):
        new = bring(av(top), "Characters/Avatar/Textures/T_Av_%s_BC.png" % top)
        w = "" if top == "Top_PrisonTee" else "_quilted"
        for v, eye in (("back", (0.0, 3.3, 1.35)), ("side", (3.1, 1.0, 1.25)), ("front", (0.5, -3.2, 1.25))) + ((("right", (-2.6, 1.4, 1.7)),) if not w else ()):
            tk.studio("BackRope_%s%s" % (v, w), eye, (0.0, 0.12, 0.84), size=(900, 1000), lens=52)
        if not w:
            tk.studio("BackRope_near", (-0.55, 1.25, 1.55), (-0.10, 0.30, 1.08), size=(1000, 800), lens=55)
        for o in new:
            bpy.data.objects.remove(o)


if __name__ == "__main__":
    fs.OUT = tk.OUT = kit.OUT = OUT
    kit.TEX = os.path.join(OUT, "Textures")
    fs.LOOK = tk.LOOK = kit.PREVIEW = LOOK
    for d in (OUT, kit.TEX, LOOK):
        os.makedirs(d, exist_ok=True)
    ue = lambda v: "(%.4f, %.4f, %.4f)" % (v.x, -v.y, v.z)
    print("[G199] the fish in the body's space, Unreal axes: location %s cm; its +X (head) points to %s, its +Z (back) to %s, its +Y to %s" % (ue(MID * 100), ue(SPIN.col[0]), ue(SPIN.col[2]), ue(-SPIN.col[1])))
    lo, hi = (Vector([f(v[i] for v in fV) for i in range(3)]) for f in (min, max))
    print("[G199] middle of its box %s cm, length %.1f cm" % (ue(FISH @ ((lo + hi) / 2) * 100), (hi.x - lo.x) * 100))
    show(rope("bake" in WORDS))
