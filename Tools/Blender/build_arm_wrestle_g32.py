"""
Arm wrestling spot (G-32): a wooden cable drum lying on its side as the table, two small drums as stools, elbow pads,
hand pegs and the bet.

  blender --background --factory-startup --python Tools/Blender/build_arm_wrestle_g32.py -- [--tex=512] [names...]
  ... -- scene        puts the exported FBX files together as in the game and takes pictures (checks slots and scale)

Names: SpoolTable Stool ElbowPad Peg Stake (without names: all five).
Output: SourceArt/Art/Props/ArmWrestle/SM_ArmW_*.fbx and Textures/T_ArmW_*_BC/_N/_ORM.png.
Stool and ElbowPad have two material slots on ONE atlas: M_ArmW_X (body) and M_ArmW_X_Color (cushion / cover). T_ArmW_X_BC is
the blue side; T_ArmW_X_Orange_BC is the same atlas with the orange side. N and ORM are shared.

Built on dorm_detail_kit.py and the shapes of build_dorm_gym_g27.py. New here: boards sawn out of a round log (growth rings
in three dimensions, so the board ends on the rim show rings), a painted wear map for the table top, round plank discs,
printed paper and a finish() that keeps material slots and bakes colour variants.
"""
import math
import os
import random
import sys
from contextlib import contextmanager

import bmesh
import bpy
import numpy as np
from bpy_extras.bmesh_utils import bmesh_linked_uv_islands
from mathutils import Matrix, Vector, noise
from mathutils.bvhtree import BVHTree

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import dorm_detail_kit as kit
import build_dorm_gym_g27 as gym
from build_dorm_gym_g27 import PI, Z, around, at, circle, dens, hard, loft, move, note, rotm, rrect, shell, turn, zone
from dorm_detail_kit import STYLES, Asset, lin, shoot, style

kit.OUT = os.path.join(kit.ROOT, "SourceArt", "Art", "Props", "ArmWrestle")
kit.TEX = os.path.join(kit.OUT, "Textures")
SIZE, TOP = 0.82, 0.58  # side of the square the wear map covers, height of the table top

# -- styles ------------------------------------------------------------------------------------------------------------
# kind "log": boards cut from a log. axis: which way the boards run (their ends show end grain)
style("log_x", kind="log", axis=0, a="#BC9763", b="#79512B", under="#D2B688", grey=0.55, rough=0.82)
style("log_y", like="log_x", axis=1, grey=0.55)
style("log_z", like="log_x", axis=2, grey=0.40, a="#B48D5A")
style("log_top", like="log_x", decal=True, grey=0.60)
style("log_stool_x", like="log_x", mud=0.075, a="#A98352", b="#6A4726", grey=0.5)
style("log_stool_y", like="log_y", mud=0.075, a="#A98352", b="#6A4726", grey=0.5)
style("log_stool_z", like="log_z", mud=0.075, a="#A07A4C", b="#654424", grey=0.5)
style("pit", kind="plain", a="#17120E", b="#0E0B09", wear=0.0, rough=0.98, bump=0.4, dust=0.0, streaks=0.0)
style("strap", kind="bare", a="#6F7272", b="#595B5B", under="#9DA2A3", wear=0.5, rough=0.6, metal=0.7, rust=0.66, bump=0.10)
style("plate_steel", kind="bare", a="#64676A", b="#4A4D4F", under="#989DA0", wear=0.55, rough=0.55, metal=0.8, rust=0.64, bump=0.06)
style("zinc", kind="bare", a="#9A9FA1", b="#7E8486", under="#C9CDCE", wear=0.6, rough=0.40, metal=0.9, rust=0.36)
style("nail", kind="bare", a="#6E6A66", b="#57524E", under="#A5A5A3", wear=0.7, rough=0.5, metal=0.8, rust=0.58, dust=0.1)
style("cable", kind="plain", a="#26282B", b="#1C1D20", under="#55565A", wear=0.4, rough=0.62, bump=0.10)
style("copper", kind="bare", a="#9C5B34", b="#7C4527", under="#D08A58", wear=0.6, rough=0.4, metal=0.9, rust=0.0)
style("wire", like="steel_rusty", rust=0.85)
BLUE = dict(a="#3F69A3", b="#294874", under="#8BA1B8")
ORANGE = dict(a="#D2661C", b="#9A4510", under="#DBA468")
SOFT = dict(kind="plain", dust=0.0, streaks=0.1)
style("cushion", wear=0.42, rough=0.95, bump=0.30, canvas=0.0042, grime=0.7, **SOFT, **BLUE)
style("piping", wear=0.5, rough=0.95, bump=0.2, canvas=0.0042, grime=0.9, **SOFT, **BLUE)
style("patch", wear=0.3, rough=0.95, bump=0.3, canvas=0.0042, a="#757158", b="#58543F", under="#A39D84", **SOFT)
style("cover", wear=0.45, rough=0.60, bump=0.22, hide=62.0, grime=0.7, **SOFT, **BLUE)
style("cover_pipe", wear=0.55, rough=0.60, bump=0.2, hide=62.0, grime=0.9, **SOFT, **BLUE)
style("sole", wear=0.6, rough=0.66, bump=0.3, hide=48.0, a="#40362F", b="#2B2521", under="#7C6753", **SOFT)
style("pad_foam", like="foam", a="#BFA25C", b="#8E7238", dust=0.1)
style("pad_tape", like="duct_tape", a="#7F8385", b="#636769", under="#4A4742", wear=0.6, dust=0.0, grime=0.9)
style("stitch", like="thread", dust=0.0, grime=0.5)
style("peg_steel", kind="bare", a="#74797B", b="#585C5E", under="#B4BABB", wear=0.65, rough=0.45, metal=0.9, rust=0.52, dust=0.12)
style("peg_flange", like="iron_cast", a="#4A4A4A", b="#383838", under="#8D8B87", rust=0.52, dust=0.12)
style("peg_tape", wear=0.45, rough=0.96, bump=0.35, canvas=0.0060, grime=1.0, a="#A3977B", b="#77694F", under="#4B4034", **SOFT)
style("peg_black", wear=0.5, rough=0.5, bump=0.2, a="#252424", b="#1A1919", under="#565350", **SOFT)
style("slot", kind="plain", a="#15120F", b="#100E0C", wear=0.0, rough=0.95, dust=0.0)
style("nut", kind="bare", a="#4E4A46", b="#3A3633", under="#8B8782", wear=0.6, rough=0.65, metal=0.6, rust=0.62, dust=0.0, bump=0.2)
style("coin_brass", kind="bare", a="#94743F", b="#6B5229", under="#C9A762", grime=0.35, wear=0.75, rough=0.36, metal=0.92, rust=0.0, dust=0.0, streaks=0.1)
style("coin_brass_hi", kind="bare", a="#CBA85E", b="#A9863F", under="#EBCF8E", wear=0.75, rough=0.28, metal=0.92, rust=0.0, dust=0.0, streaks=0.0)
style("coin_steel_hi", kind="bare", a="#BDC1C2", b="#9A9E9F", under="#E0E3E3", wear=0.75, rough=0.26, metal=0.92, rust=0.0, dust=0.0, streaks=0.0)
style("coin_steel", kind="bare", a="#8B8E90", b="#686C6E", under="#B9BDBE", grime=0.35, wear=0.75, rough=0.34, metal=0.92, rust=0.0, dust=0.0, streaks=0.1)


# -- node helper -------------------------------------------------------------------------------------------------------------
class Nodes:
    def __init__(self, nt):
        self.N, self.L = nt.nodes, nt.links

    def into(self, v, sock):
        if hasattr(v, "is_output"):
            self.L.new(v, sock)
        else:
            sock.default_value = v

    def new(self, t, ins=None, **props):
        x = self.N.new(t)
        for k, v in props.items():
            setattr(x, k, v)
        for k, v in (ins or {}).items():
            self.into(v, x.inputs[k])
        return x

    def M(self, op, a, b=0.0):
        return self.new("ShaderNodeMath", {0: a, 1: b}, operation=op).outputs[0]

    def sum(self, *v):
        r = v[0]
        for x in v[1:]:
            r = self.M("ADD", r, x)
        return r

    def mul(self, *v):
        r = v[0]
        for x in v[1:]:
            r = self.M("MULTIPLY", r, x)
        return r

    def ramp(self, v, lo, hi, smooth=False):
        return self.new("ShaderNodeMapRange", {"Value": v, "From Min": lo, "From Max": hi}, interpolation_type="SMOOTHSTEP" if smooth else "LINEAR").outputs[0]

    def noise(self, vec, scale=1.0, detail=5.0, rough=0.6, dist=0.0, color=False):
        x = self.new("ShaderNodeTexNoise", {"Vector": vec, "Scale": scale, "Detail": detail, "Roughness": rough, "Distortion": dist})
        return next(o for o in x.outputs if o.type == ("RGBA" if color else "VALUE"))

    def vmul(self, v, k):
        return self.new("ShaderNodeVectorMath", {0: v, 1: k}, operation="MULTIPLY").outputs[0]

    def sep(self, v):
        return self.new("ShaderNodeSeparateXYZ", {0: v}).outputs

    def mix(self, f, a, b, mode="MIX"):
        x = self.N.new("ShaderNodeMix")
        x.data_type, x.blend_type = "RGBA", mode
        cols = [i for i in x.inputs if i.type == "RGBA"]
        for sock, v in ((x.inputs[0], f), (cols[0], a), (cols[1], b)):
            self.into(v, sock)
        return next(o for o in x.outputs if o.type == "RGBA")

    def grey(self, v):
        return self.new("ShaderNodeCombineColor", {0: v, 1: v, 2: v}).outputs[0]


def log_wood(name):
    s = STYLES[name]
    m = bpy.data.materials.new(name)
    m.use_nodes = True
    m.node_tree.nodes.clear()
    g = Nodes(m.node_tree)
    M, mul, add, ramp, mix, ns = g.M, g.mul, g.sum, g.ramp, g.mix, g.noise
    pc = g.new("ShaderNodeAttribute", attribute_name="pc").outputs["Vector"]
    pr = g.new("ShaderNodeAttribute", attribute_name="pr").outputs["Fac"]
    geo = g.new("ShaderNodeNewGeometry").outputs
    pos, nrm = geo["Position"], geo["Normal"]
    ax, ay, az = g.sep(pc)[:3]

    # knots push the rings aside; the rings themselves are tilted cones round the heart of the log
    kd = g.new("ShaderNodeTexVoronoi", {"Vector": g.vmul(pc, (3.0, 7.5, 7.5)), "Scale": 1.0}).outputs["Distance"]
    wob = g.sep(g.new("ShaderNodeVectorMath", {0: ns(g.vmul(pc, (2.2, 5.0, 5.0)), 1.0, 2.0, 0.5, color=True), 1: (0.5, 0.5, 0.5)}, operation="SUBTRACT").outputs[0])
    y1, z1 = add(ay, mul(wob[0], 0.034)), add(az, mul(wob[1], 0.034))
    r = M("SQRT", add(mul(y1, y1), mul(z1, z1)))
    r = add(r, mul(ax, 0.030), mul(M("POWER", ramp(kd, 0.50, 0.0), 2.0), 0.030))
    r = add(r, mul(ns(g.vmul(pc, (6.0, 60.0, 60.0)), 1.0, 2.0), 0.0016))
    k = mul(r, 1.0 / s.get("ring", 0.0062))
    k = add(k, mul(ns(g.grey(mul(k, 0.45)), 1.0, 1.0), 1.6))
    f = M("FRACT", k)
    late = mul(ramp(f, 0.25, 0.90, True), ramp(f, 1.0, 0.93, True))
    fibre = ns(g.vmul(pc, (9.0, 420.0, 420.0)), 1.0, 2.0, 0.5)
    streak = ns(g.vmul(pc, (1.6, 34.0, 34.0)), 1.0, 5.0, 0.6)
    crack = ramp(ns(g.vmul(pc, (2.6, 62.0, 62.0)), 1.0, 2.0, 0.45, 0.6), 0.275, 0.235)
    knot = ramp(kd, 0.135, 0.105, True)

    col = mix(mul(late, add(0.45, mul(streak, 0.55))), lin(s["a"]), lin(s["b"]))
    col = mix(ramp(streak, 0.50, 0.74), col, mix(0.55, col, lin("#6B4A2A")))
    col = mix(mul(ramp(fibre, 0.50, 0.70), 0.46), col, lin("#4C3320"))
    col = mix(mul(ramp(fibre, 0.46, 0.28), 0.25), col, lin(s["under"]))
    ringk = mul(ramp(kd, 0.20, 0.13), ramp(M("FRACT", mul(kd, 42.0)), 0.2, 0.9))
    col = mix(mul(ringk, 0.5), col, lin("#4A2C17"))
    col = mix(mul(knot, 0.85), col, mix(ramp(M("FRACT", mul(kd, 60.0)), 0.3, 0.9), lin("#6B4023"), lin("#2A180E")))

    # every board from another tree: lightness, warmth, and some gone grey
    p2, p3 = M("FRACT", mul(pr, 7.31)), M("FRACT", mul(pr, 17.77))
    col = mix(1.0, col, g.grey(add(0.54, mul(pr, 0.66))), "MULTIPLY")
    col = mix(mul(p2, 0.55), col, mix(1.0, col, lin("#F2BE86"), "MULTIPLY"))
    patchy = ns(pos, 4.5, 6.0, 0.62)
    grey = mul(ramp(patchy, 0.30, 0.62), add(s["grey"] * 0.45, mul(ramp(p3, 0.35, 1.0), s["grey"] * 1.25)))
    lum = g.new("ShaderNodeRGBToBW", {0: col}).outputs[0]
    col = mix(M("MINIMUM", grey, 0.85), col, mix(1.0, g.grey(add(mul(lum, 0.95), 0.035)), lin("#F1E9DC"), "MULTIPLY"))

    # board ends: thirsty, dark, with drying cracks
    along = M("ABSOLUTE", g.sep(nrm)[s["axis"]])
    end = ramp(along, 0.62, 0.80)
    col = mix(mul(end, 0.62), col, mix(1.0, col, lin("#9A8468"), "MULTIPLY"))
    endc = mul(end, ramp(ns(g.vmul(pc, (3.0, 150.0, 40.0)), 1.0, 2.0), 0.34, 0.28))
    crack = M("MAXIMUM", mul(crack, M("SUBTRACT", 1.0, end)), endc)
    col = mix(mul(crack, 0.86), col, lin("#1A120B"))

    # worn edges, grime in the gaps
    fine = ns(pos, 42.0, 8.0, 0.7)
    bev = g.new("ShaderNodeBevel", {"Radius": 0.006}, samples=8).outputs[0]
    dot = g.new("ShaderNodeVectorMath", {0: bev, 1: nrm}, operation="DOT_PRODUCT").outputs["Value"]
    edge = mul(ramp(dot, 0.995, 0.88), ramp(fine, 0.40, 0.56))
    col = mix(mul(edge, 0.55), col, lin(s["under"]))
    ao = g.new("ShaderNodeAmbientOcclusion", {"Distance": 0.020}, samples=10).outputs["AO"]
    wide = g.new("ShaderNodeAmbientOcclusion", {"Distance": 0.16}, samples=10).outputs["AO"]
    cav = M("MAXIMUM", mul(M("SUBTRACT", 1.0, ao), 1.35), mul(M("SUBTRACT", 1.0, wide), 0.75))
    grime = M("MINIMUM", mul(cav, ramp(ns(pos, 9.0, 6.0, 0.65), 0.15, 0.6)), 0.86)
    col = mix(grime, col, lin("#231A12"))
    spots = M("MAXIMUM", mul(ramp(ns(pos, 17.0, 8.0, 0.66), 0.54, 0.70), 0.50), mul(ramp(ns(pos, 3.7, 7.0, 0.68), 0.46, 0.66), 0.42))
    col = mix(spots, col, mix(0.35, lin("#3B2E23"), col))
    z = g.sep(pos)[2]
    mud = mul(ramp(add(z, mul(M("SUBTRACT", ns(pos, 13.0, 7.0, 0.7), 0.5), s.get("mud", 0.17) * 1.3)), s.get("mud", 0.17), 0.0), 0.85)
    col = mix(mud, col, mix(ramp(fine, 0.35, 0.65), lin("#5B4A36"), lin("#867254")))
    height = add(mul(late, 0.30), mul(fibre, 0.32), mul(crack, -1.5), mul(knot, 0.35), mul(fine, 0.18), mul(mud, 0.25))
    rough = M("MAXIMUM", add(s["rough"], mul(M("SUBTRACT", fine, 0.5), 0.25), mul(late, -0.08)), mul(mud, 0.95))

    if s.get("decal"):
        uv = g.new("ShaderNodeVectorMath", {0: g.vmul(pos, (1 / SIZE, 1 / SIZE, 0.0)), 1: (0.5, 0.5, 0.0)}, operation="ADD").outputs[0]
        flat = ramp(g.sep(nrm)[2], 0.55, 0.75)
        ch = []
        for i in range(3):
            tx = g.new("ShaderNodeTexImage", {0: uv})
            tx.image, tx.extension = bpy.data.images["wear%d" % i], "EXTEND"
            sp = g.new("ShaderNodeSeparateColor", {0: tx.outputs[0]})
            ch += [mul(o, flat) for o in list(sp.outputs)[:3]]
        ink, red, scratch, polish, dent, stain, rust, ring, carve = ch
        pol = mul(polish, ramp(ns(pos, 14.0, 6.0, 0.65), 0.18, 0.52))
        col = mix(mul(pol, 0.72), col, mix(1.0, mix(0.45, col, lin("#A9743E")), lin("#C39A72"), "MULTIPLY"))
        holds = mul(ramp(ns(pos, 55.0, 8.0, 0.75), 0.30, 0.46), ramp(ns(pos, 8.0, 4.0, 0.6), 0.22, 0.42), M("SUBTRACT", 1.0, mul(pol, 0.6)), add(1.0, mul(crack, -0.9)))
        col = mix(mul(ink, holds, 0.90), col, lin("#25272B"))
        col = mix(mul(red, holds, 0.86), col, lin("#8E2B20"))
        col = mix(mul(stain, 0.62), col, lin("#33271C"))
        col = mix(mul(ring, ramp(fine, 0.3, 0.6), 0.55), col, lin("#3B2516"))
        col = mix(mul(rust, 0.72), col, lin("#4E2A17"))
        col = mix(mul(dent, 0.42), col, lin("#4A3522"))
        col = mix(mul(scratch, ramp(fine, 0.38, 0.56), 0.42), col, lin("#DCC195"))
        col = mix(mul(carve, 0.82), col, lin("#241810"))
        height = add(height, mul(dent, -2.6), mul(scratch, -0.55), mul(carve, -2.2))
        height = mul(height, M("SUBTRACT", 1.0, mul(pol, 0.45)))
        rough = add(rough, mul(pol, -0.42), mul(ink, holds, -0.08))

    bs = g.new("ShaderNodeBsdfPrincipled", {"Base Color": col, "Roughness": M("MINIMUM", rough, 0.97), "Metallic": 0.0})
    soft = g.new("ShaderNodeBevel", {"Radius": 0.0022}, samples=8).outputs[0]
    b = g.new("ShaderNodeBump", {"Strength": 1.0, "Distance": 0.00085, "Height": height, "Normal": soft})
    g.L.new(b.outputs[0], bs.inputs["Normal"])
    g.L.new(bs.outputs[0], g.new("ShaderNodeOutputMaterial").inputs[0])
    return m


def paper_extras(m):
    """Crumpled paper: a net of creases, light where the print broke off, plus hand grease."""
    g = Nodes(m.node_tree)
    bs = next(x for x in g.N if x.type == "BSDF_PRINCIPLED")
    pc = g.new("ShaderNodeAttribute", attribute_name="pc").outputs["Vector"]
    pr = g.new("ShaderNodeAttribute", attribute_name="pr").outputs["Fac"]
    v = g.new("ShaderNodeCombineXYZ", {0: g.M("MULTIPLY", g.sep(pc)[0], 2.1), 1: g.sep(pc)[1], 2: g.mul(pr, 30.0)}).outputs[0]
    lines, hgt = None, 0.0
    for sc, w, k in ((3.2, 0.030, 1.0), (7.5, 0.045, 0.55)):
        vo = g.new("ShaderNodeTexVoronoi", {"Vector": v, "Scale": sc}, feature="DISTANCE_TO_EDGE").outputs["Distance"]
        line = g.mul(g.ramp(vo, w, 0.0), g.ramp(g.noise(v, sc * 0.9, 2.0), 0.42, 0.58), k)
        lines = line if lines is None else g.M("MAXIMUM", lines, line)
        cell = g.new("ShaderNodeTexVoronoi", {"Vector": v, "Scale": sc}).outputs["Color"]
        hgt = g.sum(hgt, g.mul(g.sep(cell)[0], k * 0.5), g.mul(line, -0.8))
    col = g.mix(g.mul(lines, 0.45), bs.inputs["Base Color"].links[0].from_socket, lin("#DDD5BD"))
    col = g.mix(g.mul(g.ramp(g.noise(v, 2.3, 6.0), 0.44, 0.70), 0.65), col, g.mix(1.0, col, lin("#A5875A"), "MULTIPLY"))
    g.L.new(col, bs.inputs["Base Color"])
    g.L.new(g.new("ShaderNodeBump", {"Strength": 0.9, "Distance": 0.0007, "Height": hgt}).outputs[0], bs.inputs["Normal"])
    for l in list(bs.inputs["Roughness"].links):
        g.L.remove(l)
    bs.inputs["Roughness"].default_value = 0.82


def soft_extras(m, s):
    """canvas: thread pitch in metres; hide: wrinkles of leather per metre; blots: worn or dirty spots with ragged edges."""
    g = Nodes(m.node_tree)
    M, mul, add, ramp, ns = g.M, g.mul, g.sum, g.ramp, g.noise
    bs = next(x for x in g.N if x.type == "BSDF_PRINCIPLED")
    geo = g.new("ShaderNodeNewGeometry").outputs
    pos, x = geo["Position"], g.sep(geo["Position"])
    col, rough, nrm = [bs.inputs[k].links[0].from_socket for k in ("Base Color", "Roughness", "Normal")]
    if "canvas" in s:
        k = 2 * PI / s["canvas"]
        wave = lambda v, kk=k: M("SINE", mul(v, kk))
        flat = ramp(M("ABSOLUTE", g.sep(geo["Normal"])[2]), 0.45, 0.65)
        turns = round(s.get("round", 0.175) * k)  # whole threads round the seat
        side = mul(wave(M("ARCTAN2", x[1], x[0]), turns), wave(x[2]))
        h = add(mul(mul(wave(x[0]), wave(x[1])), flat), mul(side, M("SUBTRACT", 1.0, flat)))
        yarn = add(ns(g.vmul(pos, (0.055 * k, 0.45 * k, 0.45 * k)), 1.0, 3.0), ns(g.vmul(pos, (0.45 * k, 0.055 * k, 0.055 * k)), 1.0, 3.0))  # uneven yarns in both directions
        col = g.mix(mul(ramp(yarn, 0.85, 1.25), 0.55), col, g.mix(0.50, col, lin(s["under"])))
        col = g.mix(mul(ramp(yarn, 1.0, 0.70), 0.60), col, g.mix(1.0, col, lin("#7F776C"), "MULTIPLY"))
        col = g.mix(mul(ramp(h, 0.1, -0.8), 0.22), col, lin("#2A241D"))
        nrm = g.new("ShaderNodeBump", {"Strength": 0.7, "Distance": 0.10 * s["canvas"], "Height": add(h, mul(yarn, 1.2)), "Normal": nrm}).outputs[0]
    if "hide" in s:
        warp = g.new("ShaderNodeVectorMath", {0: pos, 1: g.vmul(ns(pos, s["hide"] * 0.35, color=True), (1.1 / s["hide"],) * 3)}, operation="ADD").outputs[0]
        near = [g.new("ShaderNodeTexVoronoi", {"Vector": warp, "Scale": s["hide"] * q}, feature="DISTANCE_TO_EDGE").outputs["Distance"] for q in (1.0, 2.7)]
        f = M("MAXIMUM", ramp(near[0], 0.075, 0.0), mul(ramp(near[1], 0.10, 0.0), 0.65))
        f = mul(f, ramp(ns(pos, s["hide"] * 0.10, 5.0), 0.34, 0.62))
        col = g.mix(mul(f, 0.62), col, g.mix(0.25, lin("#2B241E"), col))
        col = g.mix(mul(ramp(near[0], 0.16, 0.30), ramp(ns(pos, s["hide"] * 0.55, 6.0), 0.50, 0.70), 0.20), col, lin(s["under"]))  # rubbed pale between the wrinkles
        nrm = g.new("ShaderNodeBump", {"Strength": 0.8, "Distance": 0.085 / s["hide"], "Height": mul(f, -1.0), "Normal": nrm}).outputs[0]
    u = 5.5 * s["canvas"] if "canvas" in s else 0.6 / s["hide"]  # a size that suits the thing
    film = mul(ramp(ns(pos, 0.13 / u, 7.0, 0.68), 0.36, 0.66), 0.62)
    col = g.mix(film, col, g.mix(1.0, col, lin("#9A866B"), "MULTIPLY"))
    for b in s.get("blots", ()):
        d = g.new("ShaderNodeVectorMath", {0: g.new("ShaderNodeVectorMath", {0: pos, 1: b["c"]}, operation="SUBTRACT").outputs[0], 1: tuple(1 / v for v in b["r"])}, operation="MULTIPLY").outputs[0]
        q = g.new("ShaderNodeVectorMath", {0: d}, operation="LENGTH").outputs["Value"]
        size = 1 / max(b["r"])
        for sc, w in ((1.4, 0.9), (5.0, 0.8), (21.0, 0.7)):
            q = add(q, mul(M("SUBTRACT", ns(pos, sc * size, 5.0), 0.5), w))
        f = mul(ramp(q, 1.25, 0.45), b["k"])
        col = g.mix(f, col, g.mix(1.0, col, lin(b["col"]), "MULTIPLY") if b.get("dirt") else g.mix(b.get("mix", 0.6), col, lin(b["col"])))
        rough = add(rough, mul(f, b.get("rough", 0.0)))
    for v, k in ((col, "Base Color"), (rough, "Roughness"), (nrm, "Normal")):
        g.L.new(v, bs.inputs[k])


def material(name):
    if name in bpy.data.materials:
        return bpy.data.materials[name]
    if STYLES[name]["kind"] == "log":
        return log_wood(name)
    m = gym._material(name)
    if STYLES[name].get("paper"):
        paper_extras(m)
    if any(k in STYLES[name] for k in ("canvas", "hide", "blots")):
        soft_extras(m, STYLES[name])
    return m


# -- pictures in numpy (row 0 = bottom, like Blender) ------------------------------------------------------------------------
def stroke(im, pts, w, val=1.0, soft=1.0):
    """A soft line through pts, everything in pixels; keeps the stronger value."""
    H, W = im.shape
    P = [np.array(p, float) for p in pts]
    for a, b in zip(P, P[1:]):
        m = w + soft + 1
        x0, x1 = int(max(0, min(a[0], b[0]) - m)), int(min(W, max(a[0], b[0]) + m + 1))
        y0, y1 = int(max(0, min(a[1], b[1]) - m)), int(min(H, max(a[1], b[1]) + m + 1))
        if x0 >= x1 or y0 >= y1:
            continue
        yy, xx = np.mgrid[y0:y1, x0:x1]
        d = b - a
        t = np.clip(((xx - a[0]) * d[0] + (yy - a[1]) * d[1]) / max(d @ d, 1e-9), 0, 1)
        q = np.hypot(xx - a[0] - t * d[0], yy - a[1] - t * d[1])
        im[y0:y1, x0:x1] = np.maximum(im[y0:y1, x0:x1], val * np.clip((w + soft - q) / max(soft, 1e-6), 0, 1))


def poly(im, pts, val=1.0):
    """Fills a polygon (even-odd)."""
    H, W = im.shape
    P = np.array(pts, float)
    x0, y0 = np.maximum(np.floor(P.min(0)).astype(int), 0)
    x1, y1 = np.minimum(np.ceil(P.max(0)).astype(int) + 1, (W, H))
    if x0 >= x1 or y0 >= y1:
        return
    yy, xx = np.mgrid[y0:y1, x0:x1]
    ins = np.zeros(xx.shape, bool)
    for a, b in zip(P, np.roll(P, -1, 0)):
        if a[1] != b[1]:
            ins ^= ((a[1] > yy) != (b[1] > yy)) & (xx < (b[0] - a[0]) * (yy - a[1]) / (b[1] - a[1]) + a[0])
    im[y0:y1, x0:x1] = np.where(ins, val, im[y0:y1, x0:x1])


def letters(im, text, size, mid, ang=0.0, stencil=0.0, space=1.0):
    """Text centred on mid (pixels). stencil: width of the bridges as a share of the size."""
    glyphs, run = [], 0.0
    for ch in text:
        if ch == " ":
            run += 0.35 * size
            continue
        cu = bpy.data.curves.new("t", "FONT")
        cu.body, cu.size, cu.resolution_u, cu.offset = ch, size, 3, 0.022 * size
        o = bpy.data.objects.new("t", cu)
        bpy.context.scene.collection.objects.link(o)
        me = o.evaluated_get(bpy.context.evaluated_depsgraph_get()).to_mesh()
        vs = [(v.co.x, v.co.y) for v in me.vertices]
        tri = [[vs[i] for i in p.vertices] for p in me.polygons]
        bpy.data.objects.remove(o)
        x0, x1 = min(v[0] for v in vs), max(v[0] for v in vs)
        glyphs.append((run - x0, (x0 + x1) / 2, tri, ch))
        run += (x1 - x0) + 0.10 * size * space
    c, s = math.cos(ang), math.sin(ang)
    for dx, cx, tri, ch in glyphs:
        tmp = np.zeros_like(im)

        def put(x, y):
            x, y = x + dx - run / 2, y - 0.35 * size
            return mid[0] + x * c - y * s, mid[1] + x * s + y * c
        for t in tri:
            poly(tmp, [put(*v) for v in t], 1.0)
        if stencil and ch in "0689ABDOPQR4":
            gap = np.zeros_like(im)
            stroke(gap, [put(cx, -size), put(cx, 2 * size)], stencil * size / 2, 1.0, 0.5)
            tmp *= 1 - gap
        np.maximum(im, tmp, out=im)


def to_image(name, r, g, b):
    im = bpy.data.images.new(name, r.shape[1], r.shape[0], float_buffer=True, is_data=True)
    im.pixels.foreach_set(np.dstack((r, g, b, np.ones_like(r))).astype(np.float32).ravel())
    im.update()


def table_wear(nails, rng, n=2048):
    """Paints nine wear layers of the table top into three images."""
    ink, red, scratch, polish, dent, stain, rust, ring, carve = L = [np.zeros((n, n), np.float32) for _ in range(9)]
    px = n / SIZE

    def P(x, y):
        return n / 2 + x * px, n / 2 + y * px

    def S(im, pts, w, v=1.0, soft=0.0006):
        stroke(im, [P(*p) for p in pts], w * px, v, max(1.0, soft * px))

    def pol(r, a):
        return r * math.cos(a), r * math.sin(a)
    yy, xx = np.mgrid[0:n, 0:n].astype(np.float32)
    xx, yy = (xx - n / 2) / px, (yy - n / 2) / px
    # stencil: cable type, length and the rolling arrow
    letters(ink, "3x2.5", 0.060 * px, P(-0.175, 0.222), 0.0, stencil=0.10)
    letters(ink, "250 m", 0.042 * px, P(-0.165, 0.163), 0.0, stencil=0.10)
    letters(ink, "No 7041", 0.036 * px, P(0.190, -0.212), PI, stencil=0.10)
    letters(ink, "80 KG", 0.036 * px, P(0.190, -0.160), PI, stencil=0.10)
    ra, a0, a1 = 0.315, math.radians(203), math.radians(246)
    arc = [pol(ra, a0 + (a1 - a0) * i / 24) for i in range(25)]
    for i in range(24):
        if i != 11:
            S(red, arc[i:i + 2], 0.0085, 1.0)
    poly(red, [P(*pol(ra - 0.032, a1 + 0.02)), P(*pol(ra + 0.032, a1 + 0.02)), P(*pol(ra, a1 + 0.19))], 1.0)
    # where hands are slammed down
    for s in (1, -1):
        q = np.hypot(xx / 0.130, (yy - s * 0.300) / 0.085)
        np.maximum(polish, np.clip(1.45 - q, 0, 1), out=polish)
        np.maximum(stain, 0.40 * np.clip(1.25 - np.abs(q - 1.05) * 3.0, 0, 1) * (np.abs(yy) < 0.38), out=stain)
    for sx in (1, -1):  # forearms and elbows rub the side of each player
        q = np.hypot((xx - sx * 0.27) / 0.11, yy / 0.17)
        np.maximum(polish, 0.60 * np.clip(1.4 - q, 0, 1), out=polish)
    for _ in range(95):  # dents: knuckles, bottles, tools
        if rng.random() < 0.55:
            x, y = rng.gauss(0, 0.07), rng.choice((-1, 1)) * rng.gauss(0.30, 0.035)
        else:
            x, y = pol(rng.uniform(0.11, 0.38), rng.uniform(0, 2 * PI))
        a, l, w = rng.uniform(0, PI), rng.uniform(0.0005, 0.0050), rng.uniform(0.0008, 0.0030)
        S(dent, [(x, y), (x + l * math.cos(a), y + l * math.sin(a))], w, rng.uniform(0.2, 1.0), 0.0030)
    for _ in range(120):
        near = rng.random() < 0.5
        x, y = (rng.gauss(0, 0.09), rng.choice((-1, 1)) * rng.gauss(0.28, 0.05)) if near else pol(rng.uniform(0.05, 0.39), rng.uniform(0, 2 * PI))
        a, l = rng.uniform(0, 2 * PI), rng.uniform(0.015, 0.11)
        b = rng.uniform(-0.25, 0.25)
        pts = [(x + l * t * math.cos(a + b * t), y + l * t * math.sin(a + b * t)) for t in (0, 0.25, 0.5, 0.75, 1)]
        S(scratch, pts, rng.uniform(0.0001, 0.0005), rng.uniform(0.25, 1.0) ** 1.5, 0.0004)
    # score of the bouts, cut with a knife: one tally for each side, facing its player
    for side, groups in ((1, (5, 5, 3)), (-1, (5, 4))):
        x, y = side * 0.345, -side * 0.125
        for cnt in groups:
            for k in range(min(cnt, 4)):
                j = [rng.uniform(-0.0016, 0.0016) for _ in range(4)]
                S(carve, [(x + j[0] - 0.011, y + side * k * 0.0075 + j[1]), (x + j[2] + 0.011, y + side * k * 0.0075 + j[3])], 0.0007, 1.0, 0.0006)
            if cnt == 5:
                S(carve, [(x - 0.010, y - side * 0.005), (x + 0.009, y + side * 0.028)], 0.0007, 1.0, 0.0006)
            y += side * 0.044
    for x, y, r in ((0.235, 0.185, 0.034), (0.262, 0.170, 0.034), (-0.215, -0.120, 0.038), (-0.10, 0.335, 0.030)):  # wet mugs
        g0 = rng.uniform(0, 6)
        for i in range(40):
            v = 0.35 + 0.65 * (0.5 + 0.5 * math.sin(g0 + i * 0.32))
            S(ring, [(x + r * math.cos(PI * k / 20), y + r * math.sin(PI * k / 20)) for k in (i, i + 1)], 0.0011, v, 0.0012)
    for x, y, a in ((0.332, 0.05, 1.2), (-0.31, 0.11, 0.3), (-0.318, 0.135, 0.5)):  # cigarettes left on the edge
        S(stain, [(x, y), (x + 0.013 * math.cos(a), y + 0.013 * math.sin(a))], 0.0030, 1.35, 0.0040)
    for x, y, r in ((0.12, 0.21, 0.045), (-0.25, -0.02, 0.055), (0.05, -0.16, 0.035), (0.29, -0.07, 0.04)):  # spilled drinks, oil
        q, g = np.hypot(xx - x, yy - y) / r, np.arctan2(yy - y, xx - x)
        np.maximum(stain, 0.50 * np.clip((1 + 0.25 * np.sin(3 * g + r * 900) + 0.12 * np.sin(7 * g) - q) * 3, 0, 1), out=stain)
    for x, y in nails:  # rust bleeds along the grain
        S(rust, [(x - 0.001, y), (x + 0.001, y)], 0.0046, 0.95, 0.0026)
        for d in (1, -1):
            l = rng.uniform(0.004, 0.022)
            S(rust, [(x, y), (x + d * l, y + rng.uniform(-0.001, 0.001))], 0.0009, rng.uniform(0.4, 0.8), 0.0024)
        S(dent, [(x, y), (x + 0.0001, y)], 0.0040, 0.45, 0.0030)
    sq = np.maximum(np.abs(xx), np.abs(yy))
    np.maximum(rust, 0.55 * np.clip(1 - (sq - 0.074) / 0.012, 0, 1), out=rust)
    for i in range(3):
        to_image("wear%d" % i, *[np.clip(v, 0, 1.4) for v in L[i * 3:i * 3 + 3]])


# -- shapes ------------------------------------------------------------------------------------------------------------------
class _Tone:
    def __init__(self, t):
        self.t = t

    def uniform(self, *_):
        return 0.0

    def random(self):
        return self.t


@contextmanager
def tone(a, t):
    """Parts added inside keep their own coordinates and get the tone t."""
    keep, a.rng = a.rng, _Tone(t)
    try:
        yield
    finally:
        a.rng = keep


@contextmanager
def sawmill(a, fixed=None, exact_axes=False):
    """Parts of a "log" style get coordinates inside a log: along the grain, and across it from the heart.
    exact_axes: the part already lies with its grain along x."""
    before = a.add

    def add(tmp, mat, loc=(0, 0, 0), rot=(0, 0, 0), smooth=False, pc=None):
        d = [max(v.co[i] for v in tmp.verts) - min(v.co[i] for v in tmp.verts) for i in range(3)]
        o = (0, 1, 2) if exact_axes else sorted(range(3), key=lambda i: -d[i])
        r = a.rng
        off = Vector((r.uniform(0, 30), r.uniform(-0.05, 0.05), r.choice((-1, 1)) * r.uniform(0.02, 0.085)))
        with tone(a, r.random() if fixed is None else fixed):
            before(tmp, mat, loc, rot, smooth, pc=lambda v: Vector((v.co[o[0]], v.co[o[1]], v.co[o[2]])) + off)
    a.add = add
    try:
        yield
    finally:
        a.add = before


def split_widths(R, n, rng, spread=0.16):
    w = [rng.uniform(1 - spread, 1 + spread) for _ in range(n)]
    k, y, out = 2 * R / sum(w), -R, []
    for v in w:
        out.append((y, y + v * k))
        y += v * k
    return out


def board(a, P, z0, z1, mat, axis, see, bevel, dens_=(1.0, 1.0, 0.15)):
    """A board with the outline P (u along the grain, v across) between z0 and z1. see: +1 its upper face is the visible one, -1 the lower.
    dens_: texture density of the visible face, the sides and the hidden face."""
    c = Vector((sum(p[0] for p in P) / len(P), sum(p[1] for p in P) / len(P), (z0 + z1) / 2))
    Q, n, inner = [Vector((p[0] - c.x, p[1] - c.y)) for p in P], len(P), []
    for i in range(n):
        e0, e1 = (Q[i] - Q[i - 1]).normalized(), (Q[(i + 1) % n] - Q[i]).normalized()
        m = Vector((-e0.y, e0.x)) + Vector((-e1.y, e1.x))
        m = m / max(m.dot(m) / 2, 0.35)
        inner.append(Q[i] + m * bevel)
    zs, zh = (z1 - c.z, z0 - c.z) if see > 0 else (z0 - c.z, z1 - c.z)
    t = bmesh.new()
    A = [t.verts.new((q.x, q.y, zs)) for q in inner]
    B = [t.verts.new((q.x, q.y, zs - see * bevel * 0.8)) for q in Q]
    C = [t.verts.new((q.x, q.y, zh)) for q in Q]
    t.faces.new(A)
    t.faces.new(C)
    for U, V in ((A, B), (B, C)):
        for i in range(n):
            j = (i + 1) % n
            t.faces.new((U[i], U[j], V[j], V[i]))
    n0 = len(a.bm.faces)
    R = rotm("Z", 90) if axis else Matrix.Identity(4)
    a.add(t, mat, R @ c, R)
    for f in list(a.bm.faces)[n0:]:
        f.normal_update()
        nz = f.normal.z * see
        f[a.td] = dens_[0] if nz > 0.35 else dens_[2] if nz < -0.9 else dens_[1]


def outline(R, v0, v1, gap, rng, step=0.030, lo=None, hi=None, jit=0.0010, crack=None, broken=None):
    """Outline of the board v0..v1 in a disc of radius R. lo / hi: straight cuts along u instead of the rim.
    crack: (side, depth, v, width); broken: side whose end is splintered."""
    r = R - rng.uniform(0.0, 0.0016)
    v0, v1 = max(v0 + gap / 2, -r * 0.996), min(v1 - gap / 2, r * 0.996)

    def half(v):
        return math.sqrt(max(r * r - v * v, 0))

    def side(s):
        """The end at u = s * rim from v0 to v1."""
        cut = hi if s > 0 else lo
        if cut is not None:
            return [(cut, v0), (cut, v1)]
        g0, g1 = math.asin(v0 / r), math.asin(v1 / r)
        n = max(1, round((g1 - g0) * r / step))
        E = []
        for i in range(n + 1):
            g = g0 + (g1 - g0) * i / n
            q = r - (rng.uniform(0, 0.0012) if 0 < i < n else rng.uniform(0.0004, 0.0022))
            if rng.random() < 0.10:
                q -= rng.uniform(0.002, 0.005)  # a chip
            E.append((q * math.cos(g), q * math.sin(g)))
        if broken == s:
            cuts = [0.0, 0.16, 0.22, 0.41, 0.50, 0.58, 0.80, 0.86, 1.0]
            deep = [0.001, 0.007, 0.019, 0.013, 0.030, 0.017, 0.022, 0.008, 0.001]
            E = [(half(v0 + (v1 - v0) * c) - q, v0 + (v1 - v0) * c) for c, q in zip(cuts, deep)]
        if crack and crack[0] == s:
            _, dep, v, w = crack
            E = [e for e in E if abs(e[1] - v) > w * 1.2]
            u = half(v)
            notch = [(u - 0.001, v - w / 2), (u - dep * 0.45, v - w * 0.10 - 0.0012), (u - dep, v + 0.0030), (u - dep * 0.50, v + w * 0.22 + 0.0004), (u - 0.001, v + w / 2)]
            i = sum(1 for e in E if e[1] < v)
            E = E[:i] + notch + E[i:]
        return [(s * e[0], e[1]) for e in E]

    def edge(p, q):
        """Points along a long side, dented inwards a little."""
        n = max(1, round(abs(q[0] - p[0]) / 0.085))
        s = 1 if p[0] < q[0] else -1
        out = []
        for i in range(1, n):
            t = (i + rng.uniform(-0.3, 0.3)) / n
            out.append((p[0] + (q[0] - p[0]) * t, p[1] + (q[1] - p[1]) * t + s * rng.uniform(0, jit) * (3.0 if rng.random() < 0.12 else 1)))
        return out
    right, left = side(1), side(-1)[::-1]
    return right + edge(right[-1], left[0]) + left + edge(left[-1], right[0])


def outward(a, n0, inner):
    """Turns the faces added since n0 away from the point inner(face centre): for open parts."""
    for f in list(a.bm.faces)[n0:]:
        f.normal_update()
        c = f.calc_center_median()
        if f.normal.dot(c - inner(c)) < 0:
            f.normal_flip()


def nail_head(a, p, r=0.0042, segs=7, mat="nail", lift=0.0008):
    """A flat head with a worn rim; p is the middle of its upper face."""
    t = bmesh.new()
    g0 = a.rng.uniform(0, 1)
    A, B = [[t.verts.new((q * math.cos(g0 + 2 * PI * i / segs), q * math.sin(g0 + 2 * PI * i / segs), z)) for i in range(segs)] for q, z in ((r * 0.68, 0.0), (r, -lift))]
    t.faces.new(A)
    for i in range(segs):
        t.faces.new((A[i], A[(i + 1) % segs], B[(i + 1) % segs], B[i])).smooth = True
    n0 = len(a.bm.faces)
    a.add(t, mat, p)
    outward(a, n0, lambda c: Vector(p) - Z * 0.01)


def hexbolt(a, p, r, h, mat, spin=0.0, washer=0.0):
    """Washer and hexagon head with a turned chamfer; p: on the surface below."""
    p = Vector(p)
    if washer:
        a.cyl(washer, 0.0022, p + Z * 0.0011, "zinc", segs=18, bevel=0.0006)
        p = p + Z * 0.0022
    t, g = bmesh.new(), [spin + PI / 3 * i for i in range(6)]
    R0 = [t.verts.new((r * math.cos(q), r * math.sin(q), 0)) for q in g]
    R1 = [t.verts.new((r * math.cos(q), r * math.sin(q), h * 0.72)) for q in g]
    M = [t.verts.new((r * 0.866 * math.cos(q + PI / 6), r * 0.866 * math.sin(q + PI / 6), h * 0.90)) for q in g]
    T = [t.verts.new((r * 0.80 * math.cos(spin + PI / 6 * i), r * 0.80 * math.sin(spin + PI / 6 * i), h)) for i in range(12)]
    for i in range(6):
        j = (i + 1) % 6
        t.faces.new((R0[i], R0[j], R1[j], M[i], R1[i]))
        t.faces.new((R1[i], M[i], T[(2 * i + 1) % 12], T[2 * i]))
        t.faces.new((M[i], R1[j], T[(2 * i + 2) % 12], T[2 * i + 1]))
    t.faces.new(T)
    n0 = len(a.bm.faces)
    a.add(t, mat, p)
    outward(a, n0, lambda c: p + Z * h * 0.4)


def square_plate(a, half, hole, th, loc, mat, rot=0.0, corner=0.006):
    """A square steel plate with a square hole and cut corners; loc: middle of its upper face."""
    def sq(h, c):
        return [(h, h - c), (h - c, h), (-h + c, h), (-h, h - c), (-h, -h + c), (-h + c, -h), (h - c, -h), (h, -h + c)]
    t, b = bmesh.new(), 0.0010
    prof = [(sq(hole, 0.003), -th), (sq(hole, 0.003), -b), (sq(hole + b, 0.003), 0), (sq(half - b, corner), 0), (sq(half, corner), -b), (sq(half, corner), -th)]
    rings = [[t.verts.new((x, y, z)) for x, y in p] for p, z in prof]
    for A, B in zip(rings, rings[1:] + rings[:1]):
        for i in range(8):
            t.faces.new((A[i], A[(i + 1) % 8], B[(i + 1) % 8], B[i]))
    a.add(t, mat, loc, rotm("Z", rot))


def coil(a, R, z0, turns, r, mat, segs=6, around_=26, seed=0.0, pitch=None, start=0.0, tail=()):
    """Turns of wire or rope lying on each other round the drum, then the loose end through `tail`."""
    pts, n = [], int(turns * around_)
    for i in range(n + 1):
        g = start + 2 * PI * i / around_
        u = i / around_
        q = R + r * (1 + 0.5 * noise.noise(Vector((g * 0.7, seed, 0))))
        z = z0 + (pitch if pitch is not None else r * 1.9) * u + r * 0.7 * noise.noise(Vector((g * 0.45, seed, 4)))
        pts.append(Vector((q * math.cos(g), q * math.sin(g), z)))
    a.tube(pts + [Vector(p) for p in tail], r, mat, segs=segs)


# -- finish: like the kit's, but with slots, triangles fixed before the bake, and colour variants ------------------------------
def finish(a, tex, slots=None, variants=None, samples=24, grow=1.0):
    """slots: {style: suffix}: these styles go to the slot M_<short>_<suffix>. variants: {name: {style: look}}: the colour map is baked
    again with the changed looks as T_<short>_<name>_BC. grow: small things are baked this much bigger, so that the rust, chips and
    grime of the kit (made for furniture) come out small enough on them; zones and blots are given in the grown size."""
    slots, variants = slots or {}, variants or {}
    sc, short = bpy.context.scene, a.name[3:]
    bmesh.ops.triangulate(a.bm, faces=a.bm.faces[:], quad_method="BEAUTY", ngon_method="BEAUTY")
    me = bpy.data.meshes.new(a.name)
    a.bm.to_mesh(me)
    a.bm.free()
    me.transform(Matrix.Scale(grow, 4))
    ob = bpy.data.objects.new(a.name, me)
    sc.collection.objects.link(ob)
    for s in a.mats:
        me.materials.append(material(s))
    bpy.context.view_layer.objects.active = ob
    ob.select_set(True)

    def edit(fn):
        bpy.ops.object.mode_set(mode="EDIT")
        bpy.ops.mesh.select_all(action="SELECT")
        fn()
        bpy.ops.object.mode_set(mode="OBJECT")

    def unwrap():
        bpy.ops.uv.smart_project(angle_limit=math.radians(58), island_margin=0.0)
        bpy.ops.uv.select_all(action="SELECT")
        bpy.ops.uv.average_islands_scale()

    def pack():
        bpy.ops.uv.select_all(action="SELECT")
        bpy.ops.uv.pack_islands(margin=3.0 / tex, rotate=True)
    edit(unwrap)
    bm = bmesh.new()
    bm.from_mesh(me)
    uv, td = bm.loops.layers.uv.active, bm.faces.layers.float["td"]
    for faces in bmesh_linked_uv_islands(bm, uv):
        k = max(f[td] for f in faces)
        for f in faces:
            for lo in f.loops:
                lo[uv].uv *= k
    bm.to_mesh(me)
    bm.free()
    edit(pack)

    sc.render.engine = "CYCLES"
    kit._gpu(sc)
    sc.cycles.samples, sc.render.bake.margin = samples, max(4, tex // 256)
    sc.world = sc.world or bpy.data.worlds.new("w")

    def find(nt, t):
        return next(x for x in nt.nodes if x.type == t)

    def image(k):
        im = bpy.data.images.new("T_%s_%s" % (short, k), tex, tex)
        im.colorspace_settings.name = "sRGB" if k.endswith("BC") else "Non-Color"
        return im

    def bake(kind, im, socket=None):
        undo = []
        for m in me.materials:
            nt = m.node_tree
            t = nt.nodes.new("ShaderNodeTexImage")
            t.image = im
            nt.nodes.active = t
            undo.append((nt, t))
            if socket:
                s, em = find(nt, "BSDF_PRINCIPLED").inputs[socket], nt.nodes.new("ShaderNodeEmission")
                if s.is_linked:
                    nt.links.new(s.links[0].from_socket, em.inputs[0])
                else:
                    v = s.default_value
                    em.inputs[0].default_value = tuple(v) if hasattr(v, "__len__") else (v, v, v, 1.0)
                nt.links.new(em.outputs[0], find(nt, "OUTPUT_MATERIAL").inputs[0])
                undo.append((nt, em))
        if kind == "NORMAL":
            bpy.ops.object.bake(type="NORMAL", normal_space="TANGENT", normal_r="POS_X", normal_g="NEG_Y", normal_b="POS_Z")
        else:
            bpy.ops.object.bake(type=kind)
        for nt, x in undo:
            nt.nodes.remove(x)
        for m in me.materials:
            m.node_tree.links.new(find(m.node_tree, "BSDF_PRINCIPLED").outputs[0], find(m.node_tree, "OUTPUT_MATERIAL").inputs[0])

    img = {k: image(k) for k in ("BC", "N", "ORM", "R", "M", "AO")}
    bake("EMIT", img["BC"], "Base Color")
    for nm, looks in variants.items():
        keep = list(me.materials)
        for i, s in enumerate(a.mats):
            if s in looks:
                STYLES[s + "@" + nm] = dict(STYLES[s], **looks[s])
                me.materials[i] = material(s + "@" + nm)
        img[nm + "_BC"] = image(nm + "_BC")
        bake("EMIT", img[nm + "_BC"], "Base Color")
        for i, m in enumerate(keep):
            me.materials[i] = m
    bake("EMIT", img["R"], "Roughness")
    bake("EMIT", img["M"], "Metallic")
    bake("NORMAL", img["N"])
    bake("AO", img["AO"])
    orm = np.ones((tex * tex, 4), np.float32)
    for c, k in enumerate(("AO", "R", "M")):
        x = np.empty(tex * tex * 4, np.float32)
        img[k].pixels.foreach_get(x)
        orm[:, c] = x.reshape(-1, 4)[:, 0]
    img["ORM"].pixels.foreach_set(orm.ravel())
    img["ORM"].update()
    os.makedirs(kit.TEX, exist_ok=True)
    for k, im in img.items():
        if k not in ("R", "M", "AO"):
            im.filepath_raw, im.file_format = os.path.join(kit.TEX, im.name + ".png"), "PNG"
            im.save()

    me.transform(Matrix.Scale(1 / grow, 4))

    # final slots
    names = [""] + sorted(set(slots.values()))
    want = [names.index(slots.get(s, "")) for s in a.mats]
    idx = [want[p.material_index] for p in me.polygons]
    me.materials.clear()
    for nm in names:
        me.materials.append(baked("M_" + short + ("_" + nm if nm else ""), img["BC"], img["N"], img["ORM"]))
    for p, i in zip(me.polygons, idx):
        p.material_index = i
    for k in ("pc", "pr", "td"):
        if k in me.attributes:
            me.attributes.remove(me.attributes[k])
    bpy.ops.export_scene.fbx(filepath=os.path.join(kit.OUT, a.name + ".fbx"), use_selection=True, apply_scale_options="FBX_SCALE_UNITS",
                             axis_forward="X", axis_up="Z", mesh_smooth_type="FACE", use_mesh_modifiers=True, add_leaf_bones=False, bake_anim=False)
    co = np.empty(len(me.vertices) * 3)
    me.vertices.foreach_get("co", co)
    co = co.reshape(-1, 3)
    uvs, best = me.uv_layers.active.data, 0.0
    for p in me.polygons:
        if p.normal.z > 0.9 and p.area > 1e-6:
            u = [uvs[i].uv for i in p.loop_indices]
            best = max(best, tex * math.sqrt(abs((u[1] - u[0]).cross(u[2] - u[0])) / 2 / p.area))
    note("%s: %d tris %s, %d verts, box (cm) %s .. %s, %d px, %.0f px/m on faces looking up" % (
        a.name, len(me.polygons), [idx.count(i) for i in range(len(names))], len(me.vertices), [round(float(v) * 100, 2) for v in co.min(0)], [round(float(v) * 100, 2) for v in co.max(0)], tex, best))
    return ob, (co.min(0), co.max(0)), img


def fit_top(a, top, base):
    """Stretches everything above base by a hair, so that the highest point is exactly at top."""
    k = (top - base) / (max(v.co.z for v in a.bm.verts) - base)
    for v in a.bm.verts:
        if v.co.z > base:
            v.co.z = base + (v.co.z - base) * k


def baked(name, bc, n, orm):
    """Preview material of a baked set; the DirectX green is turned back for Blender."""
    m = bpy.data.materials.new(name)
    m.use_nodes = True
    g = Nodes(m.node_tree)
    bs = next(x for x in g.N if x.type == "BSDF_PRINCIPLED")
    tx = []
    for im in (bc, n, orm):
        t = g.new("ShaderNodeTexImage")
        t.image = im
        tx.append(t.outputs[0])
    sn, so = g.new("ShaderNodeSeparateColor", {0: tx[1]}).outputs, g.new("ShaderNodeSeparateColor", {0: tx[2]}).outputs
    nm = g.new("ShaderNodeNormalMap", {"Color": g.new("ShaderNodeCombineColor", {0: sn[0], 1: g.M("SUBTRACT", 1.0, sn[1]), 2: sn[2]}).outputs[0]})
    for s, k in ((tx[0], "Base Color"), (so[1], "Roughness"), (so[2], "Metallic"), (nm.outputs[0], "Normal")):
        g.L.new(s, bs.inputs[k])
    return m


def look(name, eye, target, lens=24, size=(1200, 800)):
    """A picture from a real eye point."""
    eye, target = Vector(eye), Vector(target)
    r = (eye - target).length * 13.5 / lens / math.sqrt(3)
    q = Vector((r, r, r))
    shoot(name, (target - q, target + q), eye - target, size=size, lens=lens)


# == the assets ================================================================================================================
def flange(a, R, z0, z1, widths, mat, axis, see, gap=0.0028, bevel=0.0022, hole=0.0, dens_=(1, 1, 0.15), cracks=None, broken=None, step=0.030, uneven=0.0007):
    """A round layer of boards. hole: half size of a square left open in the middle."""
    for i, (v0, v1) in enumerate(widths):
        dz = a.rng.uniform(0.0001, uneven) if uneven else 0.0
        lo_, hi_ = (z0, z1 - dz) if see > 0 else (z0 + dz, z1)
        kw = dict(gap=gap * a.rng.uniform(0.8, 1.35), rng=a.rng, step=step, crack=(cracks or {}).get(i), broken=(broken or {}).get(i))
        cuts = [(None, None)] if not hole or v1 <= -hole + 1e-5 or v0 >= hole - 1e-5 else [(None, -hole), (hole, None)]
        t = a.rng.random()
        for lo, hi in cuts:
            with sawmill(a, t, True):
                board(a, outline(R, v0, v1, lo=lo, hi=hi, **kw), lo_, hi_, mat, axis, see, bevel, dens_)


def stitch(a, p, q, w, up=Z):
    """A thread lying on the cloth from p to q: a small roof of four triangles."""
    p, q = Vector(p), Vector(q)
    d = (q - p).normalized()
    s, up = d.cross(up).normalized() * w / 2, s_up(d, up) * w * 0.6
    t = bmesh.new()
    V = [[t.verts.new(c + o) for o in (s - up, up * 0.6, -s - up)] for c in (p, q)]
    for i in (0, 1):
        t.faces.new((V[0][i], V[1][i], V[1][i + 1], V[0][i + 1])).smooth = True
    n0 = len(a.bm.faces)
    a.add(t, "stitch")
    outward(a, n0, lambda c: (p + q) / 2 - up * 4)


def s_up(d, up):
    return (up - d * up.dot(d)).normalized()


def polar(q, g, z):
    return Vector((q * math.cos(g), q * math.sin(g), z))


def spool_table():
    a = Asset("SM_ArmW_SpoolTable", seed=41)
    rng, R, H, hole = a.rng, 0.3995, TOP, 0.074
    # boards of the top from the middle outwards; the middle pair covers exactly the cut-out for the plate
    up, dn = [(0.0, hole)], [(-hole, 0.0)]
    for w in (0.084, 0.071, 0.066, 0.052):
        up.append((up[-1][1], up[-1][1] + w))
    for w in (0.073, 0.085, 0.061, 0.058):
        dn.append((dn[-1][0] - w, dn[-1][0]))
    top = [(-R, dn[-1][0])] + dn[::-1] + up + [(up[-1][1], R)]
    cross = split_widths(R, 9, rng)
    # top flange: boards along x (from player to player), the cross layer below
    flange(a, R, H - 0.026, H, top, "log_top", 0, 1, hole=hole, dens_=(1.75, 1.15, 0.12),
           cracks={2: (-1, 0.19, (top[2][0] + top[2][1]) / 2 + 0.006, 0.0060), 8: (1, 0.11, (top[8][0] + top[8][1]) / 2 - 0.008, 0.0040)})
    flange(a, R - 0.002, H - 0.050, H - 0.0262, cross, "log_y", 1, -1, dens_=(0.7, 1.15, 0.12), step=0.036, hole=0.038)
    # bottom flange: its inner layer is the one you see
    flange(a, R - 0.001, 0.0262, 0.050, split_widths(R, 9, rng), "log_y", 1, 1, dens_=(1.0, 1.0, 0.12), step=0.034, uneven=0.0016, broken={3: -1})
    flange(a, R, 0.0, 0.026, split_widths(R, 10, rng), "log_x", 0, -1, dens_=(0.12, 1.0, 0.12), step=0.036, cracks={4: (1, 0.07, -0.03, 0.005)}, uneven=0)
    # nails: rows where the boards cross
    nails = []
    for i, (v0, v1) in enumerate(top):
        for j, (u0, u1) in enumerate(cross):
            u, w = -(u0 + u1) / 2, v1 - v0  # the cross layer is turned by 90 degrees
            for k in [0.27, -0.27] if (w > 0.065 and (i + j) % 3 == 0) else [0.27 if (i + j) % 2 else -0.27]:
                p = (u + rng.uniform(-0.013, 0.013), (v0 + v1) / 2 + k * w + rng.uniform(-0.004, 0.004))
                if math.hypot(*p) < R - 0.014 and max(abs(p[0]), abs(p[1])) > hole + 0.010 and rng.random() > 0.05:
                    nails.append(p)
    with dens(a, 1.75):
        for p in nails:
            nail_head(a, (p[0], p[1], H), r=rng.uniform(0.0038, 0.0046))
    table_wear(nails, random.Random(7))
    for _ in range(26):  # nail heads on the inner face of the bottom flange
        nail_head(a, polar(rng.uniform(0.16, 0.385), rng.uniform(0, 2 * PI), 0.0503), r=0.0040, segs=6, lift=0.0016)
    # square hole: a steel plate let into the boards, so that the bolt heads end flush with the top
    zp = H - 0.0105
    with dens(a, 1.75):
        square_plate(a, hole - 0.0016, 0.034, 0.0045, (0, 0, zp), "plate_steel", rot=0.4)
        for i, (sx, sy) in enumerate(((1, 1), (-1, 1), (-1, -1), (1, -1))):
            hexbolt(a, (sx * 0.0535, sy * 0.0535, zp), 0.0098, 0.0081, "zinc" if i != 2 else "steel_rusty", spin=rng.uniform(0, 1), washer=0.0152)
    t = bmesh.new()  # the sawn shaft under the plate, with a dark floor of dirt
    A, B = [[t.verts.new((x * 0.0375, y * 0.0375, z)) for x, y in ((1, 1), (-1, 1), (-1, -1), (1, -1))] for z in (zp - 0.004, H - 0.13)]
    for i in range(4):
        t.faces.new((A[i], A[(i + 1) % 4], B[(i + 1) % 4], B[i]))
    t.faces.new(B)
    n0 = len(a.bm.faces)
    with dens(a, 0.6):
        a.add(t, "pit")
    outward(a, n0, lambda c: c * 2 - Vector((0, 0, H - 0.06)))  # looks inwards
    # drum of staves
    Rd, n = 0.130, 13
    for i in range(n):
        g = 2 * PI * (i + 0.5) / n
        w, th = 2 * Rd * math.tan(PI / n) - 0.0030, 0.020
        with sawmill(a), dens(a, 0.95):
            a.box((th, w, 0.4836), polar(Rd - th / 2 - rng.uniform(0, 0.0018), g, 0.290), "log_z", rot=(rng.uniform(-0.002, 0.002), 0, g), bevel=0.0022)
    for z in (0.085, 0.497):  # nails of the staves
        for i in range(n):
            g = 2 * PI * (i + 0.5) / n + rng.uniform(-0.07, 0.07)
            t = bmesh.new()
            bmesh.ops.create_cone(t, cap_ends=True, segments=6, radius1=0.0042, radius2=0.0030, depth=0.0016)
            a.add(t, "nail", polar(Rd + 0.0002, g, z), around(polar(1, g, 0)))
    # what is left of the load: black cable with a stripped end, and rusty binding wire
    g1 = 0.9
    with dens(a, 0.9):
        tip, last = polar(0.262, g1 + 1.98, 0.0568), polar(0.225, g1 + 2.04, 0.0580)
        coil(a, Rd + 0.0032, 0.0575, 3.25, 0.0062, "cable", segs=7, around_=22, seed=2.0, start=g1, tail=[polar(0.150, g1 + 1.80, 0.076), polar(0.185, g1 + 1.98, 0.064), last, tip])
        d = (tip - last).normalized()
        s = d.cross(Z).normalized()
        for k, mat in ((-1, "paint_yellow"), (0, "copper"), (1, "cable")):
            a.tube([tip - d * 0.002 + s * k * 0.0026, tip + d * 0.014 + s * k * 0.0045, tip + d * 0.030 + s * k * 0.0090 + Z * (0.003 if k == 0 else -0.001)], 0.0021, mat, segs=5)
        coil(a, Rd + 0.0036, 0.350, 4.0, 0.0019, "wire", segs=4, around_=20, seed=7.0, pitch=0.0052, start=2.2, tail=[polar(0.143, 2.36, 0.372), polar(0.155, 2.46, 0.366), polar(0.163, 2.53, 0.350), polar(0.160, 2.58, 0.334)])
    # tin strap that holds the split board at the rim
    t = bmesh.new()
    rows = []
    for i in range(13):
        g, cut = math.radians(198 + 2.6 * i), 0.0012 if i in (0, 12) else 0
        rows.append([t.verts.new(polar(q - cut, g, z + 0.0008 * math.sin(i * 1.7))) for q, z in ((0.3985, H - 0.0035), (0.4, H - 0.0045), (0.4, H - 0.0205), (0.3985, H - 0.0215))])
    for A, B in zip(rows, rows[1:]):
        for k in range(3):
            t.faces.new((A[k], B[k], B[k + 1], A[k + 1])).smooth = True
    n0 = len(a.bm.faces)
    a.add(t, "strap")
    outward(a, n0, lambda c: Vector((0, 0, c.z)))
    for i, g in enumerate((199.5, 207, 214, 221, 227.5)):
        turn(a, [(0.0042, -0.0006), (0.0034, 0.0), (0, 0.0)], polar(0.4, math.radians(g), H - 0.0125 + 0.002 * (-1) ** i), "nail", rot=around(polar(1, math.radians(g), 0)), segs=7)
    return a, 2048, {}, [
        ("", None, (1.0, -0.75, 0.62)),
        ("eye", (0.80, 0.0, 1.22), (0.02, 0.0, 0.56), 21),
        ("top", (0.34, -0.50, 1.08), (0.02, 0.02, 0.58), 32),
        ("slam", (0.40, 0.18, 0.96), (0.02, 0.26, 0.58), 34),
        ("plate", (0.22, -0.20, 0.82), (0.0, 0.0, 0.57), 40),
        ("rim", (-0.75, -0.42, 0.74), (-0.30, -0.14, 0.53), 40),
        ("drum", (0.65, 0.95, 0.42), (0.0, 0.0, 0.24), 36)]


def cushion_z(x, y):
    """Height of the cushion over its base, before it is fitted to exactly 0.32."""
    r, g = math.hypot(x, y), math.atan2(y, x)
    u = r / 0.172
    h = 0.050 * (1 - max(0.0, (u - 0.62) / 0.38) ** 2.6 * 0.46)
    h += 0.004 * math.exp(-((u - 0.62) / 0.30) ** 2)
    h -= 0.0075 * math.exp(-(r / 0.030) ** 2)  # the button pulls it in
    h -= 0.0030 * math.exp(-(min(abs(x), abs(y)) / 0.006) ** 2) * min(1, r / 0.03)  # the two seams
    h += 0.0022 * noise.noise(Vector((x * 24, y * 24, 3))) + 0.0012 * noise.noise(Vector((x * 60, y * 60, 8)))
    return h + 0.0015 * math.sin(g * 9 + 2 * noise.noise(Vector((x * 9, y * 9, 1)))) * max(0, u - 0.7) / 0.3


def stool():
    a = Asset("SM_ArmW_Stool", seed=52)
    rng, R, zt = a.rng, 0.1685, 0.262
    STYLES["cushion"]["blots"] = [dict(c=(0.0, 0.0, 0.31), r=(0.085, 0.080, 0.06), col="#C6B48E", k=0.75, mix=0.36),
                                  dict(c=(-0.09, 0.07, 0.31), r=(0.06, 0.05, 0.05), col="#8C6E4C", k=0.75, dirt=True), dict(c=(0.10, -0.085, 0.30), r=(0.055, 0.065, 0.06), col="#93754F", k=0.8, dirt=True),
                                  dict(c=(0.03, 0.02, 0.315), r=(0.022, 0.018, 0.02), col="#6E4F34", k=0.7, dirt=True, rough=-0.15)]
    for c, r in (((0.0, 0.18, 0.262), (0.16, 0.06, 0.025)), ((-0.16, -0.08, 0.262), (0.08, 0.10, 0.022)), ((0.17, 0.0, 0.258), (0.05, 0.12, 0.02))):
        STYLES["cushion"]["blots"].append(dict(c=c, r=r, col="#8A6F50", k=0.8, dirt=True))
    flange(a, R, 0.0125, 0.024, split_widths(R, 4, rng), "log_stool_y", 1, 1, dens_=(1.1, 1, 0.12), step=0.036, bevel=0.0018, uneven=0.0012)
    flange(a, R - 0.001, 0.0, 0.0123, split_widths(R, 4, rng), "log_stool_x", 0, -1, dens_=(0.12, 1, 0.12), step=0.040, bevel=0.0015, uneven=0)
    flange(a, R - 0.001, zt - 0.024, zt - 0.0122, split_widths(R, 4, rng), "log_stool_y", 1, -1, dens_=(0.5, 1, 0.12), step=0.040, bevel=0.0015)
    flange(a, R, zt - 0.012, zt, split_widths(R, 4, rng), "log_stool_x", 0, 1, dens_=(0.12, 1, 0.12), step=0.036, bevel=0.0015)
    Rd, n = 0.078, 9
    for i in range(n):
        g, w, th = 2 * PI * (i + 0.5) / n, 2 * Rd * math.tan(PI / n) - 0.0025, 0.014
        with sawmill(a):
            a.box((th, w, zt - 0.0475), polar(Rd - th / 2 - rng.uniform(0, 0.0012), g, zt / 2), "log_stool_z", rot=(0, 0, g), bevel=0.0018)
    for i in range(14):
        nail_head(a, polar(rng.uniform(0.095, 0.158), 2 * PI * (i + rng.uniform(0, 0.6)) / 14, 0.0242), r=0.0037, segs=6, lift=0.0014)
    coil(a, Rd + 0.0036, 0.095, 3.0, 0.0042, "rope", segs=5, around_=18, seed=4.0, start=3.9, tail=[polar(0.088, 4.1, 0.112), polar(0.092, 4.25, 0.092), polar(0.090, 4.32, 0.066)])
    # cushion: cover pulled over the rim of the flange and tacked down
    segs = 40
    G = [2 * PI * k / segs for k in range(segs)]
    disc = [[polar(r, g, 0) for g in G] for r in (0.013, 0.030, 0.052, 0.076, 0.100, 0.122, 0.142, 0.158, 0.168)]
    k = (0.3175 - zt) / max(cushion_z(p.x, p.y) for ring in disc for p in ring)

    def surf(x, y):
        return zt + k * cushion_z(x, y)
    rings = [[Vector((p.x, p.y, surf(p.x, p.y))) for p in ring] for ring in disc]
    for r, z, amp in ((0.1755, zt + 0.0215, 0.0012), (0.1778, zt + 0.010, 0.0016), (0.1762, zt + 0.001, 0.0018), (0.1735, zt - 0.006, 0.0014), (0.1722, zt - 0.0155, 0.0012)):
        ring = []
        for g in G:
            q = amp * (math.sin(g * 11 + 3 * noise.noise(Vector((math.cos(g) * 2, math.sin(g) * 2, z * 30)))) * 0.5 + noise.noise(Vector((math.cos(g) * 6, math.sin(g) * 6, z * 60))))
            ring.append(polar(min(r + q, 0.1785), g, z + (0.0015 * math.sin(g * 7) + 0.001 * math.sin(g * 17) if z < zt - 0.01 else 0)))
        rings.append(ring)
    t = bmesh.new()
    V = [[t.verts.new(p) for p in r] for r in rings]
    mid = t.verts.new((0, 0, surf(0, 0)))
    for i in range(segs):
        j = (i + 1) % segs
        t.faces.new((mid, V[0][i], V[0][j])).smooth = True
        for A, B in zip(V, V[1:]):
            t.faces.new((A[i], B[i], B[j], A[j])).smooth = True
    with dens(a, 1.35):
        n0 = len(a.bm.faces)
        a.add(t, "cushion")
        outward(a, n0, lambda c: Vector((0, 0, zt - 0.02)))
        a.tube([polar(0.1715, g, surf(0.168 * math.cos(g), 0.168 * math.sin(g)) - 0.0022) for g in G], 0.0034, "piping", segs=6, closed=True)
        a.tube([polar(0.1752, g, zt - 0.0035 + 0.0008 * math.sin(5 * g)) for g in G], 0.0028, "piping", segs=5, closed=True)
        turn(a, [(0, 0.0052), (0.0070, 0.0042), (0.0105, 0.0012), (0.0110, -0.002)], (0, 0, surf(0.012, 0) - 0.0015), "piping", segs=12)

        for s in (1, -1):  # double rows beside the two seams
            for j in range(13):
                u, v = s * (0.024 + j * 0.0108), s * (0.0302 + j * 0.0108)
                for d in (0.0085, -0.0085):
                    stitch(a, (u, d, surf(u, d) + 0.0002), (v, d, surf(v, d) + 0.0002), 0.0020)
                    stitch(a, (d, u, surf(d, u) + 0.0002), (d, v, surf(d, v) + 0.0002), 0.0020)
        # patch on one quarter
        at_, pa, pw, ph = Vector((0.077, 0.072, 0)), 0.45, 0.058, 0.047
        ux, uy = Vector((math.cos(pa), math.sin(pa), 0)), Vector((-math.sin(pa), math.cos(pa), 0))

        def patch(u, v, w):
            s = 1 + 0.06 * noise.noise(Vector((u * 5, v * 5, 2))) if u in (0, 1) or v in (0, 1) else 1
            p = at_ + ux * (u - 0.5) * pw * s + uy * (v - 0.5) * ph * s
            return Vector((p.x, p.y, surf(p.x, p.y) + (-0.002 if not w else 0.0016 if 0 < u < 1 and 0 < v < 1 else 0.0008)))
        shell(a, patch, 5, 4, "patch")
        for u0, v0, du, dv, cnt in ((0.06, 0.07, 1, 0, 6), (0.06, 0.93, 1, 0, 6), (0.06, 0.07, 0, 1, 5), (0.94, 0.07, 0, 1, 5)):
            for j in range(cnt):
                A, B = [patch(u0 + du * t_, v0 + dv * t_, 1) for t_ in (0.88 * (j + 0.1) / cnt, 0.88 * (j + 0.75) / cnt)]
                stitch(a, A + Z * 0.0006, B + Z * 0.0006, 0.0020)
        for j in range(24):  # upholstery tacks
            g = 2 * PI * (j + rng.uniform(-0.12, 0.12)) / 24
            turn(a, [(0.0046, 0.0), (0.0030, 0.0017), (0, 0.0023)], polar(0.1728, g, zt - 0.0115), "zinc", rot=around(polar(1, g, 0)), segs=7)
    fit_top(a, 0.32, zt)
    looks = {"cushion": ORANGE, "piping": ORANGE}
    return a, 1024, dict(slots={"cushion": "Color", "piping": "Color"}, variants={"Orange": looks}), [
        ("", None, (1.0, -0.75, 0.62)),
        ("top", (0.28, -0.34, 0.62), (0.0, 0.0, 0.30), 34),
        ("eye", (0.62, -0.35, 0.95), (0.0, 0.0, 0.2), 32),
        ("low", (0.45, 0.42, 0.20), (0.0, 0.0, 0.14), 34)]


def elbow_pad():
    a = Asset("SM_ArmW_ElbowPad", seed=63)
    rng, W, H = a.rng, 0.170, 0.025
    q = 4.0
    STYLES["cover"]["blots"] = [dict(c=(0.0, 0.0, H * q), r=(0.046 * q, 0.042 * q, 0.04 * q), col="#A8977B", k=0.72, mix=0.55, rough=0.12), dict(c=(0.0, 0.0, H * q), r=(0.030 * q, 0.024 * q, 0.04 * q), col="#8F7556", k=0.28, dirt=True),
                                dict(c=(0.06 * q, 0.06 * q, 0.02 * q), r=(0.035 * q, 0.03 * q, 0.02 * q), col="#8C7150", k=0.75, dirt=True), dict(c=(-0.07 * q, -0.05 * q, 0.02 * q), r=(0.03 * q, 0.045 * q, 0.02 * q), col="#8C7150", k=0.7, dirt=True)]
    base, P = rrect(W, W, 0.026, 5), []
    for i, p in enumerate(base):
        q = base[(i + 1) % len(base)]
        m = 4 if math.hypot(q[0] - p[0], q[1] - p[1]) > 0.05 else 1
        P += [(p[0] + (q[0] - p[0]) * j / m, p[1] + (q[1] - p[1]) * j / m) for j in range(m)]
    off, steps, n = Vector((2, 5, 9)), (0.004, 0.010, 0.018, 0.028, 0.040, 0.054, 0.068), len(P)

    def inset(d):
        f = 1 - 2 * d / W
        return [(x * f, y * f) for x, y in P]

    def top(x, y):
        """The padding: crowned near the edge, sat down in the middle where the elbow goes."""
        u = min(1.0, max(abs(x), abs(y)) / (W / 2 - 0.004))
        z = 0.0222 + 0.0026 * math.exp(-((u - 0.70) / 0.20) ** 2) - 0.0050 * max(0.0, u - 0.84) / 0.16
        z -= 0.0048 * math.exp(-(x * x + y * y) / 0.0016)
        return z + 0.0007 * noise.noise(Vector((x * 45, y * 45, 0)) + off)
    lift = H - 0.0004 - max(top(x, y) for d in steps for x, y in inset(d))

    def tz(x, y):
        return top(x, y) + lift

    def ring(d, z, j=0.0):
        k = [1 + j * noise.noise(Vector((x * 30, y * 30, z * 99))) for x, y in P]
        return [Vector((x * f, y * f, z)) for f, (x, y) in zip(k, inset(d))]
    with hard(a, 0.7):
        loft(a, [ring(0.0008, 0.0), ring(0.0, 0.0006), ring(0.0, 0.0030), ring(0.0012, 0.0036), ring(0.006, 0.0036)], "sole")
    loft(a, [ring(0.0046, 0.0030), ring(0.0034, 0.0050, 0.012), ring(0.0036, 0.0078, 0.014), ring(0.0052, 0.0100)], "pad_foam", cap=False)
    with dens(a, 1.3):
        rings = [ring(0.0030, 0.0086, 0.006), ring(0.0014, 0.0092, 0.008), ring(0.0010, 0.0125, 0.008), ring(0.0014, 0.0165, 0.006)]
        rings += [[Vector((x, y, tz(x, y))) for x, y in inset(d)] for d in steps]
        t = bmesh.new()
        V = [[t.verts.new(p) for p in r] for r in rings]
        c = t.verts.new((0, 0, tz(0, 0)))
        for i in range(n):
            j = (i + 1) % n
            t.faces.new((V[-1][i], V[-1][j], c)).smooth = True
            for A, B in zip(V, V[1:]):
                t.faces.new((A[i], A[j], B[j], B[i])).smooth = True
        n0 = len(a.bm.faces)
        a.add(t, "cover")
        outward(a, n0, lambda q: Vector((q.x * 0.8, q.y * 0.8, 0.008)))
        a.tube([Vector((x, y, tz(x, y) - 0.0004)) for x, y in inset(0.0030)], 0.0017, "cover_pipe", segs=5, closed=True)
        # stitches inside the piping
        S = [Vector((x, y, 0)) for x, y in inset(0.0120)]
        path, cnt = gym.Path(S + [S[0]]), 52
        for i in range(cnt):
            p, q = path.on(path.len * (i + 0.15) / cnt), path.on(path.len * (i + 0.72) / cnt)
            if (p - Vector((0.058, -0.066, 0))).length > 0.018:  # the thread is gone at the tear
                stitch(a, (p.x, p.y, tz(p.x, p.y) + 0.0002), (q.x, q.y, tz(q.x, q.y) + 0.0002), 0.0014)
        # tear near a corner: foam between ragged lips
        tx, ty, tr = 0.056, -0.063, 0.75
        foam = bmesh.new()
        bmesh.ops.create_icosphere(foam, subdivisions=2, radius=1.0)
        for v in foam.verts:
            v.co = Vector((v.co.x * 0.0155, v.co.y * 0.0062, v.co.z * 0.0024)) * (1 + 0.30 * noise.noise(v.co * 2.6 + off))
        a.add(foam, "pad_foam", (tx, ty, tz(tx, ty) - 0.0003), (0, 0, tr), smooth=True)
        lip = []
        for i in range(18):
            g, k = 2 * PI * i / 18, 1 + 0.16 * (1 if i % 2 else -1) * rng.uniform(0.3, 1.1)
            p = rotm("Z", math.degrees(tr)) @ Vector((0.0165 * math.cos(g) * k, 0.0070 * math.sin(g) * k, 0))
            x, y = tx + p.x, ty + p.y
            lip.append((x, y, min(tz(x, y) + 0.0004, H - 0.0012)))
        a.tube(lip, 0.0011, "cover_pipe", segs=4, closed=True)

    def tape(u, v, w):
        """One strip over the opposite corner holds the cover down."""
        s, q = (u - 0.5) * 0.118, (v - 0.5) * 0.021
        x, y = -0.050 + 0.7071 * (s - q), 0.050 + 0.7071 * (s + q)
        e, lim = max(abs(x), abs(y)), W / 2 - 0.003
        if e <= lim:
            return Vector((x, y, min(tz(x, y) + (0.0010 if w else -0.001), H)))
        f = lim / e  # over the edge and down the side
        x, y, down = max(-W / 2, min(W / 2, x)), max(-W / 2, min(W / 2, y)), (e - lim) * 1.1
        return Vector((x, y, max(0.0045, tz(x * f, y * f) - down)))
    with dens(a, 1.2):
        shell(a, tape, 16, 2, "pad_tape")
    fit_top(a, H, 0.011)
    looks = {"cover": ORANGE, "cover_pipe": ORANGE}
    return a, 1024, dict(grow=4.0, slots={"cover": "Color", "cover_pipe": "Color"}, variants={"Orange": looks}), [
        ("", None, (1.0, -0.75, 0.80)),
        ("eye", (0.30, -0.10, 0.40), (0.0, 0.0, 0.01), 45),
        ("side", (0.17, -0.20, 0.07), (0.02, -0.03, 0.012), 45)]


def bandage(a, z0, z1, r, width, pitch, mat, segs=18, tail=0.0):
    """Cloth tape wound up a pipe in one spiral; the lower edge of each turn lies on the turn before. tail: radians of loose end."""
    n, seed = int((z1 - z0 - width) / pitch * segs) + segs, a.rng.uniform(0, 50)
    t, rows = bmesh.new(), []
    for i in range(n + 1):
        g, z = 2 * PI * i / segs, z0 - pitch + pitch * i / segs
        loose = max(0.0, (g - 2 * PI * n / segs + tail) / tail) if tail else 0.0
        row = []
        for v, out in ((0.0, 0.0007), (0.0, 0.0017), (0.35, 0.0016), (1.0, 0.0005)):
            wob = noise.noise(Vector((math.cos(g) * 1.6, math.sin(g) * 1.6, z * 45 + v * 2 + seed)))
            q = r + out + 0.0007 * max(-0.4, wob) + 0.011 * loose ** 2
            zz = z + v * width + 0.0016 * noise.noise(Vector((g * 1.3, seed, v * 3)))
            row.append(t.verts.new(polar(q, g, max(z0 + 0.0002 * v, min(z1 + 0.0002 * v, zz)))))
        rows.append(row)
    for A, B in zip(rows, rows[1:]):
        for k in range(3):
            if max((A[k].co - B[k + 1].co).length, (B[k].co - A[k + 1].co).length) > 1e-5 and len({tuple(round(c, 6) for c in v.co) for v in (A[k], B[k], B[k + 1], A[k + 1])}) == 4:
                t.faces.new((A[k], B[k], B[k + 1], A[k + 1])).smooth = True
    n0 = len(a.bm.faces)
    with hard(a, 1.0):
        a.add(t, mat)
    outward(a, n0, lambda c: Vector((0, 0, c.z)))


def peg():
    a = Asset("SM_ArmW_Peg", seed=74)
    rng, r, H = a.rng, 0.017, 0.150
    q = 4.0
    STYLES["peg_steel"]["zones"] = [zone((0, 0, H * q), (0.013 * q, 0.013 * q, 0.004 * q), gym.BRIGHT, k=0.85, n=18.0)]
    STYLES["peg_tape"]["round"] = r * q
    STYLES["peg_tape"]["blots"] = [dict(c=(0, 0, 0.079 * q), r=(0.032 * q, 0.032 * q, 0.030 * q), col="#7A6046", k=0.85, dirt=True, rough=-0.15)] + [
        dict(c=(0.019 * q * math.cos(g), 0.019 * q * math.sin(g), z * q), r=(0.013 * q, 0.013 * q, 0.016 * q), col="#6B523B", k=0.8, dirt=True, rough=-0.1) for g, z in ((0.4, 0.092), (2.6, 0.075), (4.4, 0.066), (5.6, 0.085))]
    # floor flange with a threaded hub
    turn(a, [(0, 0.0), (0.0405, 0.0), (0.0410, 0.0006), (0.0410, 0.0042), (0.0398, 0.0054), (0.0250, 0.0062), (0.0232, 0.0080), (0.0222, 0.0190), (0.0208, 0.0206), (r - 0.001, 0.0206)],
         (0, 0, 0), "peg_flange", segs=28)
    for i in range(4):
        p, q = polar(0.0322, PI / 4 + PI / 2 * i, 0.0056), rng.uniform(0, 3)
        turn(a, [(0.0064, -0.0006), (0.0062, 0.0008), (0.0046, 0.0024), (0.0020, 0.0031), (0, 0.0032)], p, "zinc" if i != 1 else "steel_rusty", segs=12)
        for k in (0, PI / 2):
            a.box((0.0074, 0.0013, 0.0010), p + Z * 0.0029, "slot", rot=(0, 0, q + k), bevel=0)
    for k in range(3):  # last turns of the thread
        a.tube([v + Z * (0.0222 + 0.0020 * k) for v in circle(r - 0.0002, 16)], 0.0009, "peg_steel", segs=4, closed=True)
    with hard(a, 1.2):
        a.tube([(0, 0, 0.012), (0, 0, 0.030), (0, 0, 0.132)], r - 0.0003, "peg_steel", segs=20)
    turn(a, [(r - 0.001, 0.1290), (r + 0.0014, 0.1290), (r + 0.0020, 0.1300), (r + 0.0020, 0.1385), (r + 0.0006, 0.1420), (0.0130, 0.1470), (0.0070, 0.1493), (0, H)], (0, 0, 0), "peg_steel", segs=20)
    bandage(a, 0.0325, 0.1180, r, 0.0195, 0.0135, "peg_tape", tail=0.7)
    bandage(a, 0.1085, 0.1285, r + 0.0012, 0.0130, 0.0060, "peg_black")
    return a, 1024, dict(grow=4.0), [("", None, (1.0, -0.75, 0.55)), ("eye", (0.26, -0.18, 0.36), (0, 0, 0.07), 45), ("foot", (0.12, -0.13, 0.10), (0, 0, 0.015), 45)]


def banknote(val, tint, dark, seed, w=760, h=360):
    """An invented note: guilloche, a rocket over waves in a round frame, a rosette, the value. RGBA float picture."""
    line, ink, pale = [np.zeros((h, w), np.float32) for _ in range(3)]
    yy, xx = np.mgrid[0:h, 0:w].astype(np.float32)
    for k in range(5):  # woven background lines
        q = yy + 16 * np.sin(xx / (38 + 7 * k) + k * 1.3) + 9 * np.sin(xx / 17.0 + seed + k)
        np.maximum(line, np.clip(1.5 - np.abs(((q + 5 * k) % 26) - 13), 0, 1) * 0.55, out=line)
    for m, t in ((12, 3), (20, 1.5)):
        stroke(ink, [(m, m), (w - m, m), (w - m, h - m), (m, h - m), (m, m)], t)
    for i in range(0, w - 60, 14):  # comb border
        for y in (27, h - 27):
            stroke(ink, ((30 + i, y - 4), (37 + i, y + 4)), 0.9, 0.8)
    cx, cy = 205, h / 2
    d, g = np.hypot(xx - cx, yy - cy), np.arctan2(yy - cy, xx - cx)
    np.maximum(pale, np.clip(112 - d, 0, 1) * 0.85, out=pale)
    line *= 1 - 0.9 * np.clip(112 - d, 0, 1)
    for R, t in ((112, 2.5), (104, 1.2)):
        np.maximum(ink, np.clip(t + 0.5 - np.abs(d - R - 3 * np.cos(24 * g) * (R > 110)), 0, 1), out=ink)
    # rocket
    half = [(21 * math.sin(PI * min(1, i / 16 * 0.94 + 0.06)) ** 0.8, cy - 36 + 104 * i / 16) for i in range(17)]
    poly(ink, [(cx + x, y) for x, y in half] + [(cx - x, y) for x, y in reversed(half)])
    for s in (1, -1):
        poly(ink, [(cx + s * 14, cy - 18), (cx + s * 38, cy - 52), (cx + s * 34, cy - 22), (cx + s * 18, cy + 8)])
        stroke(ink, [(cx + s * 7, cy - 44), (cx + s * 11, cy - 66), (cx, cy - 78)], 2.2)
    ink *= 1 - np.clip(9.5 - np.hypot(xx - cx, yy - cy - 24), 0, 1)
    for k in range(3):
        stroke(ink, [(cx - 78 + 13 * i, cy - 76 - 7 * k + 4 * math.sin(i * 1.1 + k)) for i in range(13)], 1.2, 0.9)
    # rosette behind the value
    rx, ry = 520, h / 2
    d, g = np.hypot((xx - rx) / 1.35, yy - ry), np.arctan2(yy - ry, (xx - rx) / 1.35)
    for k in range(7):
        np.maximum(line, 0.9 * np.clip(1.6 - np.abs(d - (52 + 9 * k) - 13 * np.cos(12 * g + k * 0.9)), 0, 1), out=line)
    np.maximum(pale, np.clip((58 - d) / 12, 0, 1) * 0.7, out=pale)
    letters(ink, str(val), 112, (rx, ry))
    for x, y in ((66, h - 62), (w - 66, 62)):
        letters(ink, str(val), 46, (x, y))
    letters(ink, "%06d" % (seed * 73819 % 999999), 26, (w - 150, h - 56), space=1.6)
    wash = (0.66 * (0.5 + 0.5 * np.sin(xx / w * PI * 1.1 + 0.4)))[..., None]
    paper, t, k = [np.array(lin(c)[:3]) for c in ("#CDC2A0", tint, dark)]
    col = paper * (1 - wash) + t * wash
    for layer, amount, c in ((pale, 0.5, paper), (line, 0.80, t), (ink, 0.90, k)):
        f = layer[..., None] * amount
        col = col * (1 - f) + c * f
    return np.dstack((col, np.ones((h, w))))


def stake():
    a = Asset("SM_ArmW_Stake", seed=85)
    for nm, val, tint, dark, seed in (("note_g", 50, "#5E8A5A", "#22402C", 11), ("note_o", 20, "#B4713A", "#57290F", 23), ("note_b", 100, "#5A7F9C", "#1D3550", 37)):
        style(nm, kind="plain", paper=True, a="#CFC6AA", b="#B5AA8B", under="#DDD5BD", wear=0.1, rough=0.85, grime=0.8, dust=0.0, streaks=0.0, image=banknote(val, tint, dark, seed))
    NW, NH = 0.112, 0.053

    def paper(fn, nu, nv, mat, th=0.00035):
        """fn(u, v) -> point; both faces carry the print."""
        t, uv, lay = bmesh.new(), {}, []
        for s in (0, 1):
            g = [[None] * (nu + 1) for _ in range(nv + 1)]
            for j in range(nv + 1):
                for i in range(nu + 1):
                    u, v = i / nu, j / nv
                    du, dv = fn(min(1, u + 0.01), v) - fn(max(0, u - 0.01), v), fn(u, min(1, v + 0.01)) - fn(u, max(0, v - 0.01))
                    g[j][i] = t.verts.new(fn(u, v) + du.cross(dv).normalized() * th * s)
                    uv[g[j][i]] = Vector((u if s else 1 - u, v, 0))
            lay.append(g)
            for j in range(nv):
                for i in range(nu):
                    t.faces.new((g[j][i], g[j][i + 1], g[j + 1][i + 1], g[j + 1][i])).smooth = True
        for p, q in [((j, i), (j, i + 1)) for j in (0, nv) for i in range(nu)] + [((j, i), (j + 1, i)) for i in (0, nu) for j in range(nv)]:
            t.faces.new((lay[0][p[0]][p[1]], lay[0][q[0]][q[1]], lay[1][q[0]][q[1]], lay[1][p[0]][p[1]]))
        with tone(a, a.rng.random()):
            a.add(t, mat, pc=lambda v: uv[v])

    def lie(x, y, yaw, z, mat, seed, amp=0.0036, curl=0.007, nu=13, nv=6, fold=None):
        """A crumpled note lying at height z. fold: u where it is folded over onto itself."""
        c, s = math.cos(yaw), math.sin(yaw)

        def crease(p, q):
            f = 0.0
            for k in range(3):
                g = seed * 2.1 + k * 1.15
                f += abs((((p * math.cos(g) + q * math.sin(g)) * (26 + 11 * k) + seed * 0.37 + k * 0.3) % 1.0) - 0.5) * 2 - 0.5
            return f / 1.5

        def fn(u, v):
            p, q, h = (u - 0.5) * NW, (v - 0.5) * NH, 0.0
            if fold and u > fold:
                d, b = (u - fold) * NW, 0.0026  # b: radius of the fold
                t, rest = min(d / (PI * b), 1.0), max(0.0, d - PI * b)
                h = b * (1 - math.cos(PI * t)) + rest * 0.035
                p = (fold - 0.5) * NW + b * math.sin(PI * t) - rest
                q += 0.04 * rest
            e = max(abs(u - 0.5) * 2, abs(v - 0.5) * 1.6)
            h += z + amp * max(0.0, 0.5 + crease(p, q) * 0.7) * (0.35 if fold else 1) + curl * max(0, e - 0.55) ** 2 * 4 * (0.5 + 0.5 * math.sin(seed + u * 5 + v * 3))
            return Vector((x + p * c - q * s, y + p * s + q * c, max(h, 0.0)))
        paper(fn, nu, nv, mat)
    lie(0.004, -0.010, 0.22, 0.0, "note_g", 1, curl=0.0035)
    lie(-0.006, 0.014, -0.42, 0.0042, "note_o", 4)
    lie(0.006, 0.004, 0.95, 0.0086, "note_b", 7, curl=0.0055, nu=11)
    lie(0.018, -0.006, 2.75, 0.0130, "note_g", 9, amp=0.0026, curl=0.0020, nu=16, nv=4, fold=0.52)
    # one squeezed into a ball
    t, uv = bmesh.new(), {}
    bmesh.ops.create_icosphere(t, subdivisions=3, radius=1.0)
    for v in t.verts:
        n = v.co.copy()
        uv[v] = Vector((0.5 + n.x * 0.42 + n.z * 0.1, 0.5 + n.y * 0.45, 0))
        dip = abs(noise.noise(n * 2.3 + Vector((4, 4, 1)))) * 1.25 + abs(noise.noise(n * 5.0)) * 0.45
        v.co = Vector((n.x * 0.0185, n.y * 0.0150, n.z * 0.0120)) * (1.08 - min(dip, 0.85) * 0.50)

    def rest(x, y, r):
        """The lowest height at which something round with radius r can lie there."""
        a.bm.verts.ensure_lookup_table()
        tree = BVHTree.FromBMesh(a.bm)
        hits = [tree.ray_cast(Vector((x + r * k * math.cos(g), y + r * k * math.sin(g), 1)), -Z)[0] for k in (0, 0.5, 1) for g in [PI * i / 8 for i in range(16)]]
        return max([h.z for h in hits if h] + [0.0])
    with tone(a, 0.6):
        a.add(t, "note_o", (-0.047, -0.028, rest(-0.047, -0.028, 0.007) + 0.0100), (0.2, 0.1, 0.6), pc=lambda v: uv[v])

    def coin(x, y, r, mat, val, spin):
        h = 0.0011
        with at(a, move(x, y, rest(x, y, r * 0.96) + h) @ rotm("Z", spin)):
            turn(a, [(0, h - 0.0005), (r * 0.80, h - 0.0005), (r * 0.80, h)], (0, 0, 0), mat, segs=22)
            turn(a, [(r * 0.80, h), (r * 0.97, h), (r, h - 0.0003), (r, -h + 0.0003), (r * 0.97, -h), (0, -h)], (0, 0, 0), mat + "_hi", segs=22)
            gym.relief(a, val, r * 1.35, 0.0006, mat + "_hi", move(0, 0, h - 0.0004))
    coin(-0.0215, 0.0020, 0.0112, "coin_steel", "1", 115)
    coin(-0.0110, 0.0160, 0.0128, "coin_brass", "5", 30)
    coin(0.0430, 0.0330, 0.0128, "coin_brass", "5", 230)
    coin(0.0560, -0.0400, 0.0112, "coin_steel", "1", 60)
    # a big rusty nut keeps the wind off
    with at(a, move(0.013, -0.006, rest(0.013, -0.006, 0.012) - 0.0004) @ rotm("Z", 17)):
        hexnut(a, 0.0158, 0.0086, 0.0130, "nut")
    for v in a.bm.verts:  # 14 x 11 cm round the origin
        v.co = (v.co - Vector((0.0058, 0.0040, 0))) * 0.94
    return a, 1024, dict(grow=4.0), [("", None, (1.0, -0.75, 0.80)), ("eye", (0.16, -0.22, 0.36), (0, 0, 0.005), 50), ("near", (0.12, -0.10, 0.12), (0, 0, 0.012), 45)]


def hexnut(a, r, bore, h, mat):
    """Nut with chamfered corners and a threaded bore, standing on z = 0."""
    t, n, c = bmesh.new(), 12, h * 0.13

    def ring(q, z, dz=0.0):
        """q = 0: the hexagon; dz: how much lower / higher its corners end than the middles of its sides."""
        out = []
        for i in range(n):
            g, k = 2 * PI * i / n, q or (r * 0.866 if i % 2 else r)
            out.append(t.verts.new((k * math.cos(g), k * math.sin(g), z + (0 if i % 2 else dz))))
        return out
    R = [ring(bore, 0.0012), ring(bore + 0.0012, 0.0), ring(r * 0.83, 0.0), ring(0, c * 0.35, c * 0.65), ring(0, h - c * 0.35, -c * 0.65), ring(r * 0.83, h), ring(bore + 0.0012, h), ring(bore, h - 0.0012)]
    for z in (0.80, 0.62, 0.44, 0.26):
        R += [ring(bore - 0.0011, h * z), ring(bore, h * (z - 0.09))]
    for A, B in zip(R, R[1:] + R[:1]):
        for i in range(n):
            t.faces.new((A[i], A[(i + 1) % n], B[(i + 1) % n], B[i]))
    a.add(t, mat)


BUILD = dict(SpoolTable=spool_table, Stool=stool, ElbowPad=elbow_pad, Peg=peg, Stake=stake)


def pictures(nm, box, shots):
    for tag, eye, *rest in shots:
        name = "armw_%s%s" % (nm, "_" + tag if tag else "")
        if eye is None:
            shoot(name, box, rest[0])
        else:
            look(name, eye, rest[0], rest[1])


def scene():
    """The exported files as Unreal will see them: two stools, pads, pegs, the bet."""
    bpy.ops.wm.read_factory_settings(use_empty=True)

    def tex(n, sort="Non-Color"):
        im = bpy.data.images.load(os.path.join(kit.TEX, n + ".png"), check_existing=True)
        im.colorspace_settings.name = sort
        return im

    def put(nm, loc, yaw=0.0, colour=""):
        have, short = set(bpy.data.objects), "T_ArmW_" + nm
        bpy.ops.import_scene.fbx(filepath=os.path.join(kit.OUT, "SM_ArmW_%s.fbx" % nm))
        ob = next(o for o in bpy.data.objects if o not in have and o.type == "MESH")
        m = baked("P_" + nm + colour, tex(short + ("_" + colour if colour else "") + "_BC", "sRGB"), tex(short + "_N"), tex(short + "_ORM"))
        slots = [s.name.split(".")[0] for s in ob.material_slots]
        for s in ob.material_slots:
            s.material = m
        bpy.context.view_layer.update()
        c = [ob.matrix_world @ v.co for v in ob.data.vertices]
        note("%s slots %s size in the fbx %s" % (nm, slots, [round((max(p[i] for p in c) - min(p[i] for p in c)) * 100, 2) for i in range(3)]))
        ob.matrix_world = Matrix.Translation(loc) @ rotm("Z", yaw) @ ob.matrix_world
    put("SpoolTable", (0, 0, 0))
    put("Stool", (0.68, 0, 0))
    put("Stool", (-0.68, 0, 0), 180, "Orange")
    put("ElbowPad", (0.15, 0.0, TOP))
    put("ElbowPad", (-0.15, 0.0, TOP), 180, "Orange")
    put("Peg", (0.17, -0.27, TOP), 20)
    put("Peg", (-0.17, 0.27, TOP), 200)
    put("Stake", (-0.02, -0.31, TOP), 15)
    look("armw_scene", (1.35, -1.55, 1.45), (0, 0, 0.30), 38)
    look("armw_scene_eye", (0.68, 0.0, 1.30), (0.0, 0.0, 0.55), 20)
    look("armw_scene_near", (0.42, -0.62, 0.98), (0.0, -0.10, 0.58), 34)


def main():
    argv = sys.argv[sys.argv.index("--") + 1:] if "--" in sys.argv else []
    if "scene" in argv:
        scene()
    else:
        tex = next((int(x[6:]) for x in argv if x.startswith("--tex=")), None)
        base = {k: dict(v) for k, v in STYLES.items()}
        for nm in [x for x in argv if not x.startswith("--")] or list(BUILD):
            STYLES.clear()
            STYLES.update({k: dict(v) for k, v in base.items()})
            a, full, kw, shots = BUILD[nm]()
            for s in STYLES.values():
                s.setdefault("under", s["a"])
            ob, box, img = finish(a, tex or full, **kw)
            pictures(nm, box, shots)
            if kw.get("variants"):  # the other colour
                for m in ob.data.materials:
                    for t in m.node_tree.nodes:
                        if t.type == "TEX_IMAGE" and t.image == img["BC"]:
                            t.image = img["Orange_BC"]
                pictures(nm + "_Orange", box, shots[1:2])
    print("\n".join("[ARMW] " + x for x in gym.REPORT))


if __name__ == "__main__":
    main()
