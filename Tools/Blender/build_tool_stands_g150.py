"""
The racks where a prisoner takes his tools (G-150). One texture set, T_ToolStand:

  SM_ToolStand_Mine    the pick hangs with its head on two iron hooks, the headlamp is worn by a stump on a shelf
  SM_ToolStand_Wood    the axe on two hooks, cut logs at its foot
  SM_ToolStand_Shore   the rod stands in a cup on the ledge and leans into a fork, a coil of rope beside it

All of them: two posts in the ground, four old boards, a strip of tin above. The tools are not in the meshes, AToolStand hangs the first-level
models on them; where the hooks, the cup and the stump have to be is measured on those models here, and the places are printed for its table.

  blender --background --factory-startup --python Tools/Blender/build_tool_stands_g150.py -- [q=0.5] [nopics]
      -> SourceArt/Art/Tools/Stands (fbx, textures), pictures with the tools in Saved/ToolStands

Metres, Z up, the front looks at +X, +Y is the right hand of who stands before it; Unreal gets (x, -y, z). The ground is z = 0.
"""
import math
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
os.environ.setdefault("DORM_PREVIEW", "1")
import build_roadside_g36_common as road  # noqa: E402
from build_quota_station_g105 import cutstone, local  # noqa: E402  (and its q_ styles)
from build_roadside_g36_common import PI, Matrix, Paint, Parts, Vector, args, bpy, kit, lin, style  # noqa: E402
from mathutils.bvhtree import BVHTree  # noqa: E402

OUT = os.path.join(kit.ROOT, "SourceArt", "Art", "Tools", "Stands")
road.OUT, road.TEX, road.WORK = OUT, os.path.join(OUT, "Textures"), os.path.join(kit.ROOT, "Saved", "ToolStands")
kit.OUT, kit.TEX, kit.PREVIEW = road.WORK, road.TEX, road.WORK
for d in (OUT, road.TEX, road.WORK):
    os.makedirs(d, exist_ok=True)

style("ts_board", like="wood_weathered", a="#8F7A5E", b="#5F4C38", under="#C0A681", wear=0.65, bump=1.0, dust=0.3)
style("ts_post", like="wood_dark", a="#6F5740", b="#463627", under="#A48967", wear=0.6, bump=1.0, dust=0.4)
style("ts_shelf", like="wood_pale", a="#A08058", b="#74583A", under="#CDAE80", wear=0.65, dust=0.3)

RZ = lambda a: Matrix.Rotation(a, 4, "Z")
RX = lambda a: Matrix.Rotation(a, 4, "X")
RY = lambda a: Matrix.Rotation(a, 4, "Y")
MV = lambda x, y, z: Matrix.Translation((x, y, z))

FACE = 0.028                                                                        # front of the boards
TILT = 0.20                                                                         # the tin rises to the front
WIDE = {"Mine": 1.30, "Wood": 0.92, "Shore": 0.92}
SCALE, LAMP_SCALE = 0.75, 0.65                                                      # of the tools' models
PICK_AT, AXE_AT, HANG = (0.104, -0.29), (0.104, 0.05), 1.27                         # x, y of the handle; height of the hooks
LAMP_AT, SHELF = (0.225, 0.33), 0.93
ROD_AT, LEDGE = (0.120, -0.10), 0.20
ROD_LEAN = 0.045                                                                    # radians, against the boards
SRC = os.path.join(kit.ROOT, "SourceArt", "Art", "Tools", "G91")


class Tool:
    """A first-level tool, as it is in the game"""

    def __init__(self, name):
        old = set(bpy.data.objects)
        bpy.ops.import_scene.fbx(filepath=os.path.join(SRC, "SM_Tool_%s_L1.fbx" % name))
        self.ob = next(o for o in bpy.data.objects if o not in old and o.type == "MESH")
        self.ob.data.transform(self.ob.matrix_world)
        self.ob.matrix_world = Matrix()
        me = self.ob.data
        self.tree = BVHTree.FromPolygons([v.co for v in me.vertices], [p.vertices for p in me.polygons])
        me.materials.clear()
        m = bpy.data.materials.new("look_" + name)
        m.use_nodes = True
        t = m.node_tree.nodes.new("ShaderNodeTexImage")
        t.image = bpy.data.images.load(os.path.join(SRC, "Textures", "T_Tool_%s_L1_BC.png" % name))
        m.node_tree.links.new(t.outputs[0], next(x for x in m.node_tree.nodes if x.type == "BSDF_PRINCIPLED").inputs["Base Color"])
        me.materials.append(m)
        self.ob.hide_render = True

    def under(self, x, z0, half):
        """The lowest point of the head above z0 where a hook of this half width lies across it at x"""
        zs = []
        for i in range(-3, 4):
            for j in range(-6, 7):
                p = self.tree.ray_cast(Vector((x + half * i / 3, 0.065 * j / 6, z0)), Vector((0, 0, 1)))[0]
                if p:
                    zs.append(p.z)
        return min(zs)

    def inside(self, a, z):
        """How far from its middle the strap begins in this direction"""
        out = []
        for k in range(-3, 4):
            p = self.tree.ray_cast(Vector((0, 0, z + 0.006 * k)), Vector((math.cos(a), math.sin(a), 0)))[0]
            if p:
                out.append(Vector((p.x, p.y)).length)
        return min(out) if out else None

    def radius(self, z0, z1):
        vs = [v.co for v in self.ob.data.vertices if z0 <= v.co.z <= z1]
        return max(abs(v.y) for v in vs), max(v.x for v in vs)


def pieces(s, stump):
    s.begin("post")                                                                 # 40 cm of it are in the ground
    s.density = 0.8
    s.box((0.095, 0.095, 2.14), (0, 0, 0.67), "ts_post", bevel=0.010, warp=0.004)
    s.box((0.107, 0.107, 0.045), (0, 0, 0.20), "q_iron", bevel=0.003)
    for wide in (130, 92):
        w = wide / 100.0
        for i in range(4):
            s.begin("board%d_%d" % (wide, i))
            s.density = 1.0
            s.box((0.026, w + s.u(-0.05, 0.03), 0.178), (0, s.u(-0.012, 0.012), 0), "ts_board", bevel=0.006, warp=0.002)
            for f in (1, -1):
                for z in (-0.045, 0.045):
                    s.rivet((0.013, f * (w / 2 - 0.075) + s.u(-0.008, 0.008), z + s.u(-0.006, 0.006)), (1, 0, 0), 0.0085, "q_iron")
        for tag, mat in (("tin%d" % wide, "q_teal"), ("tin%d_r" % wide, "q_rust")):
            s.begin(tag)
            s.density = 0.7
            s.tin(w + 0.20, 0.56, (0, 0, 0), mat, rows=1, pitch=0.125, amp=0.014)
    s.begin("rafter")                                                               # along x, its upper side is z = 0
    s.density = 0.7
    s.box((0.52, 0.055, 0.075), (0.02, 0, -0.0375), "ts_post", bevel=0.007)
    s.begin("knee")
    s.box((0.34, 0.045, 0.05), (0, 0, 0), "ts_post", bevel=0.006)
    s.begin("prong")                                                                # the plate lies on the boards, the hook's upper side is z = 0
    s.density = 1.5
    s.box((0.007, 0.034, 0.105), (0.0035, 0, -0.020), "q_iron", bevel=0.002)
    for z in (0.018, -0.056):
        s.rivet((0.007, 0, z), (1, 0, 0), 0.0075, "q_iron")
    s.tube([(0.004, 0, -0.050), (0.030, 0, -0.030), (0.052, 0, -0.011), (0.135, 0, -0.010), (0.152, 0, -0.004), (0.158, 0, 0.016), (0.156, 0, 0.034)], 0.0095, "q_iron", segs=7)
    for i in range(3):
        s.begin("stone%d" % i)
        s.density = 1.2
        cutstone(s, 0.125, (1.0, s.u(0.75, 0.95), s.u(0.55, 0.75)), "q_stone", cuts=5)

    s.begin("shelf")                                                                # its top is z = 0, it begins at the boards
    s.density = 1.0
    for k in range(2):
        s.box((0.172, 0.46, 0.028), (0.088 + 0.177 * k, s.u(-0.006, 0.006), -0.014), "ts_shelf", bevel=0.006)
    for f in (1, -1):
        s.prism([(0.0, 0.0), (0.300, 0.0), (0.300, -0.035), (0.045, -0.215), (0.0, -0.215)], 0.034, "ts_post", (0, f * 0.165, -0.028), rot=(PI / 2, 0, 0), bevel=0.005)
        for x in (0.06, 0.26):
            s.rivet((x, f * 0.165, 0.0), (0, 0, 1), 0.008, "q_iron")
    s.begin("stump")                                                                # stands on z = 0; thicker below the strap, so that it cannot slide down
    s.density = 1.2
    n = len(stump)
    ring = lambda z, k, d=0.0: [((r * k + d) * math.cos(2 * PI * i / n), (r * k + d) * math.sin(2 * PI * i / n), z) for i, r in enumerate(stump)]
    s.loft([ring(0.0, 1.0, 0.012), ring(0.045, 1.0, 0.004), ring(0.095, 1.0, 0.0015), ring(0.160, 1.0, -0.002), ring(0.196, 1.0, -0.010), ring(0.206, 0.94, -0.012)], "q_bark")
    s.loft([ring(0.2055, 0.95, -0.012), ring(0.2075, 0.93, -0.013)], "q_cut", smooth=False)

    s.begin("ledge")                                                                # shore: top z = 0; the cup for the rod
    s.density = 1.0
    s.box((0.235, 0.86, 0.034), (0.1175, 0, -0.017), "ts_shelf", bevel=0.007)
    for f in (1, -1):
        s.prism([(0.0, 0.0), (0.200, 0.0), (0.200, -0.030), (0.035, -0.150), (0.0, -0.150)], 0.036, "ts_post", (0, f * 0.33, -0.034), rot=(PI / 2, 0, 0), bevel=0.005)
        s.rivet((0.15, f * 0.33, 0.0), (0, 0, 1), 0.008, "q_iron")
    s.begin("cup")
    s.density = 1.3
    r = 0.045
    s.lathe([(r + 0.013, 0.0), (r + 0.013, 0.088), (r + 0.010, 0.094), (r + 0.002, 0.094), (r, 0.090), (r, 0.012), (0.0, 0.012)], (0, 0, 0), "ts_post", segs=16)
    for z in (0.018, 0.074):
        s.lathe([(r + 0.0125, z - 0.007), (r + 0.0165, z - 0.006), (r + 0.0165, z + 0.006), (r + 0.0125, z + 0.007)], (0, 0, 0), "q_iron", segs=16)
    s.begin("coil")                                                                 # rope on a wooden peg; the peg is at the origin
    s.density = 1.2
    s.cyl(0.014, 0.11, (0.050, 0, 0.0), "ts_post", rot=(0, PI / 2 - 0.12, 0), segs=9, bevel=0.003)
    for k in range(4):
        w, h = 0.082 + 0.006 * (k % 2) + 0.004 * k, 0.150 + 0.008 * k
        pts = [(0.018 + 0.017 * k + 0.004 * math.sin(3 * t), w * math.sin(t) * (1.0 - 0.22 * math.cos(t)), 0.021 - h + h * math.cos(t)) for t in [2 * PI * i / 16 for i in range(16)]]
        s.tube(pts, 0.0095, "rope", segs=5, closed=True)
    s.tube([(0.012, 0.030, -0.030), (0.086, 0.036, -0.040), (0.092, 0.0, -0.052), (0.086, -0.034, -0.044), (0.012, -0.030, -0.034)], 0.0095, "rope", segs=5, smooth_path=1)

    for i in range(3):                                                              # wood: short logs that lie along x
        s.begin("log%d" % i)
        s.density = 1.0
        L, r = (0.17, 0.155, 0.18)[i], (0.082, 0.070, 0.076)[i]
        s.limb((-L, 0, 0), (L, 0.003, 0), r, r * 0.96, "q_bark", wob=0.004, n=2, segs=11)
        for f in (1, -1):
            s.cyl(r * 0.93, 0.008, (f * (L + 0.0005), 0.0015, 0), "q_cut", rot=(0, PI / 2, 0), segs=11)
    return s


def frame(kind, red):
    """Posts, boards and the tin: what all of them have"""
    w = WIDE[kind]
    tag, half = "%d" % round(w * 100), w / 2 - 0.075
    out = []
    order = {"Mine": (0, 1, 2, 3), "Wood": (2, 0, 3, 1), "Shore": (1, 3, 0, 2)}[kind]
    for k, i in enumerate(order):
        turn = RX((0.012, -0.009, 0.006, -0.012)[(k + order[0]) % 4])
        out.append(("board%s_%d" % (tag, i), MV(FACE - 0.013, 0, 0.71 + 0.205 * k) @ turn @ (RX(PI) if (k + order[0]) % 2 else Matrix())))
    for f in (1, -1):
        out.append(("post", MV(-0.046, f * half, 0.0) @ RZ(0.0 if f > 0 else PI) @ RX(0.008)))
        out.append(("rafter", MV(0.0, f * half, 1.745) @ RY(-TILT) @ MV(0.05, 0, 0)))
        out.append(("knee", MV(0.098, f * half, 1.62) @ RY(-0.80)))
    out.append(("tin%s%s" % (tag, "_r" if red else ""), MV(0.0, 0, 1.745) @ RY(-TILT) @ MV(0.055, 0, 0.016) @ RZ(PI / 2)))
    for k, (x, y, a, z) in enumerate(((0.07, half + 0.05, 0.4, 0.02), (-0.06, half + 0.12, 2.0, 0.0), (0.05, -half - 0.09, 1.1, 0.01), (-0.15, -half + 0.03, 3.3, 0.0), (0.09, -half + 0.08, 5.0, -0.02))):
        out.append(("stone%d" % (k % 3), MV(x, y, z) @ RZ(a) @ RX(0.3 * math.sin(3 * k)) @ Matrix.Scale((1.0, 0.8, 0.95, 0.85, 0.7)[k], 4)))
    return out


def place(name, at, turn, scale):
    """For the table in ToolStand.cpp"""
    x, z = turn.to_3x3() @ Vector((1, 0, 0)), turn.to_3x3() @ Vector((0, 0, 1))
    print("[PLACE] %s: at (%.1f, %.1f, %.1f), x axis (%.4f, %.4f, %.4f), z axis (%.4f, %.4f, %.4f), scale %.2f" % (
        name, at[0] * 100, -at[1] * 100, at[2] * 100, x.x, -x.y, x.z, z.x, -z.y, z.z, scale))
    return Matrix.Translation(at) @ turn @ Matrix.Scale(scale, 4)


def main():
    names, q = args()
    bpy.ops.wm.read_factory_settings(use_empty=True)
    fit = {n: Tool(n) for n in ("Pick", "Axe", "Rod", "Lamp")}
    n = 18                                                                          # the stump fills the strap of the headlamp
    seen = [fit["Lamp"].inside(2 * PI * i / n, 0.0) for i in range(n)]
    mid = sorted(r for r in seen if r)[len([r for r in seen if r]) // 2]
    seen = [min(r or mid, mid * 1.18) for r in seen]
    stump = [LAMP_SCALE * min(seen[i], 0.5 * (seen[i - 1] + seen[(i + 1) % n])) for i in range(n)]
    hooks = {}
    for tool, across in (("Pick", (-0.105, 0.105)), ("Axe", (-0.072, 0.105))):
        hooks[tool] = [(x * SCALE, fit[tool].under(x, 0.56, 0.0095 / SCALE)) for x in across]
        print("[FIT] %s: under the head at %s" % (tool, hooks[tool]))
    print("[FIT] stump radii", [round(r, 3) for r in stump], "rod", fit["Rod"].radius(0.0, 0.10), fit["Rod"].radius(0.86, 0.90))
    s = Parts("ToolStand", 150)                                                     # empties the scene
    pieces(s, stump)
    p = Paint("q_cut")                                                              # year rings
    y = local(p, p.y)
    r = p.m("ADD", p.m("SQRT", p.m("ADD", p.mul(y, y), p.mul(p.z, p.z))), p.mul(p.m("SUBTRACT", p.noise(9.0, 4.0), 0.5), 0.012))
    p.put(p.mul(p.ramp(p.m("FRACT", p.m("DIVIDE", r, 0.0125)), 0.55, 0.85), 0.5), lin("#7D5E3A"), 0.85)
    s.bake(int(2048 * q))

    look, turn = {}, RZ(-PI / 2)
    mine = frame("Mine", True)
    for kind, tool, at, its in (("Mine", "Pick", PICK_AT, mine), ("Wood", "Axe", AXE_AT, frame("Wood", False))):
        up = HANG - max(z for _, z in hooks[tool]) * SCALE                          # the higher side of the head lies on a hook at HANG
        its += [("prong", MV(FACE, at[1] - x, up + z * SCALE)) for x, z in hooks[tool]]
        look[kind] = [(tool, place(tool, (at[0], at[1], up), turn, SCALE))]
        if kind == "Wood":
            its += [("log0", MV(0.10, -0.20, 0.078)), ("log1", MV(0.09, -0.035, 0.068) @ RX(2.0)), ("log2", MV(0.11, -0.115, 0.205) @ RX(1.0) @ RZ(PI))]
            s.export("SM_ToolStand_Wood", its, show=False)
    mine += [("shelf", MV(FACE, LAMP_AT[1], SHELF)), ("stump", MV(LAMP_AT[0], LAMP_AT[1], SHELF))]
    s.export("SM_ToolStand_Mine", mine, show=False)
    look["Mine"].append(("Lamp", place("Lamp", (LAMP_AT[0], LAMP_AT[1], SHELF + 0.125), Matrix(), LAMP_SCALE)))

    lean = RY(-ROD_LEAN)                                                            # its tip goes back to the boards
    foot = Vector((ROD_AT[0], ROD_AT[1], LEDGE + 0.013))
    hold = 0.985                                                                    # height of the fork
    x = foot.x - math.tan(ROD_LEAN) * (hold - foot.z)
    shore = frame("Shore", False) + [("ledge", MV(FACE, 0, LEDGE)), ("cup", MV(foot.x, foot.y, LEDGE)), ("coil", MV(FACE, 0.235, 1.21))]
    shore += [("prong", MV(FACE, foot.y + f * 0.034, hold)) for f in (1, -1)]
    print("[FIT] the rod's axis is %.3f before the boards at the fork" % (x - FACE))
    s.export("SM_ToolStand_Shore", shore, show=False)
    look["Shore"] = [("Rod", place("Rod", foot, lean @ RZ(PI), SCALE))]
    if "nopics" not in names:
        pictures(look)


def pictures(look):
    from build_roadside_g36_common import shoot
    obs = {o.name: o for o in bpy.data.objects if o.type == "MESH" and o.name.startswith("SM_ToolStand_")}
    tools = {t: Tool(t).ob for t in ("Pick", "Axe", "Rod", "Lamp", "Reel")}
    for kind, its in look.items():
        for n, o in obs.items():
            o.hide_render = n != "SM_ToolStand_" + kind
        for o in tools.values():
            o.hide_render = True
        for t, m in its:
            tools[t].matrix_world, tools[t].hide_render = m, False
            if t == "Rod":                                                          # UCOMP_PrisonerTools::ReelPlace
                tools["Reel"].matrix_world, tools["Reel"].hide_render = m @ MV(-0.09, 0, 0.443), False
        w = WIDE[kind] / 2 + 0.1
        box = ((-0.3, -w, 0.0), (0.5, w, 1.9))
        shoot("stand_%s" % kind, box, (1.0, -0.35, 0.12), size=(1000, 1000), lens=45)
        shoot("stand_%s_near" % kind, ((-0.1, -w * 0.8, 0.75), (0.4, w * 0.8, 1.6)), (1.0, 0.55, 0.25), size=(1100, 800), lens=40)
        shoot("stand_%s_side" % kind, box, (0.25, -1.0, 0.10), size=(800, 1000), lens=45)


if __name__ == "__main__":
    main()
