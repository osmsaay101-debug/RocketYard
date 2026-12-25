"""
G-165: the junk that hangs on a fishing hook: used soap, a sea mine, giant underpants (lying, and pulled over a head), a rotten sock, false teeth, a diver's
helmet, a child's swimming ring, a rubber boot and a stink fly. And the two pictures one sees from inside the helmet and the underpants.

  blender --background --factory-startup --python Tools/Blender/build_sea_junk_g165.py -- [names] [bake] [worn] [sheet]
  names: Soap Mine Undies Sock Dentures Helmet Ring Boot StinkFly Views; without bake: only pictures with the procedural materials; worn: the four worn things
  on the body of G-161 (Saved/SeaJunkG165/Worn.png); sheet: one picture of all of them (Saved/SeaJunkG165/_Sheet.png)
SourceArt/Art/Fishing/G165: SM_Junk_<Name>.fbx, Textures/T_Junk_<Name>_{BC,N,ORM}.png; SourceArt/UI/Junk: T_View_Helmet.png, T_View_Undies.png

Front = +X, left = +Y here (+X and -Y in Unreal), Z up. Small things are built about half a metre big and shrink at the export (SCALE). Lying things have their
origin in the middle of the underside; the worn ones where the body part is (WORN, measured on SK_Av_Body: metres, its mesh space, front = -y):
  Helmet, UndiesFace   middle of the head      Ring   middle of the waist      Boot   middle of its own sole
"""
import math
import os
import sys

import bmesh
import bpy
import numpy as np
from mathutils import Matrix, Vector, noise
from mathutils.bvhtree import BVHTree

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import build_trade_goods_g98 as g98                                                                # noqa: E402
import tool_kit_g91 as tk                                                                          # noqa: E402
from build_dorm_gym_g27 import exact, hard                                                         # noqa: E402
from build_trade_goods_g98 import NEAR, _curve, dashes, inside, line, sheen                        # noqa: E402
from build_workzones_g35_kit import COATS, layer                                                   # noqa: E402
from tool_kit_g91 import kit, style                                                                # noqa: E402

PI, sin, cos = math.pi, math.sin, math.cos
T, Rot = Matrix.Translation, Matrix.Rotation
OUT = os.path.join(kit.ROOT, "SourceArt", "Art", "Fishing", "G165")
VIEWS = os.path.join(kit.ROOT, "SourceArt", "UI", "Junk")
LOOK = os.path.join(kit.ROOT, "Saved", "SeaJunkG165")
BODY = os.path.join(kit.ROOT, "SourceArt", "Art", "Characters", "Avatar")
kit.OUT = tk.OUT = OUT
kit.TEX, tk.LOOK = os.path.join(OUT, "Textures"), LOOK
UP = Vector((0, 0, 1))
WORN = {"Helmet": (0.0331, 0.0, 1.455), "UndiesFace": (0.0331, 0.0, 1.455), "Ring": (0.0331, 0.062, 0.740), "Boot": (0.2015, 0.0195, -0.004)}
FACE = Rot(-PI / 2, 4, "Z")                                                                        # a thing that looks along +X, turned to the body's front (-y)


# ---- materials ------------------------------------------------------------------------------------------------------
def spots(m, colour, scale, lo, hi, k=0.8, detail=5.0, **kw):
    layer(m, colour, lambda N: N.ramp(N.noise(N.pos, scale, detail, 0.62), lo, hi, k), **kw)


def rings(m, colour, scale, k=0.5, at=0.56):
    """The dark rims that dried water leaves"""
    layer(m, colour, lambda N: N.mul(line(N, N.noise(N.pos, scale, 3.0, 0.5), at, 0.012), k), keep=0.4)


def hearts(N, u, v, p, size):
    """Rows of hearts, every other row shifted; u across, v up"""
    row = N.m("FLOOR", N.mul(v, 1 / p))
    odd = N.m("FLOORED_MODULO", row, 2.0)
    x = N.mul(N.m("SUBTRACT", N.m("FRACT", N.m("ADD", N.mul(u, 1 / p), N.mul(odd, 0.5))), 0.5), p / size)
    y = N.m("ADD", N.mul(N.m("SUBTRACT", N.m("FRACT", N.mul(v, 1 / p)), 0.5), p / size * 1.08), 0.12)
    y = N.m("SUBTRACT", y, N.mul(N.m("SQRT", N.m("ABSOLUTE", x)), 0.72))
    return N.ramp(N.m("ADD", N.mul(x, x), N.mul(y, y)), 1.04, 0.90)


style("j_soap", kind="plain", a="#F4B3C4", b="#EE9DB4", under="#FFE6EC", wear=0.35, rough=0.20, bump=0.10, grime=0.35, **NEAR)
style("j_foam", kind="plain", a="#EAF6FB", b="#D7ECF6", under="#FFFFFF", wear=0.0, rough=0.10, bump=0.0, grime=0.30, **NEAR)
style("j_hair", kind="plain", a="#3A2114", b="#24130B", under="#6A4229", wear=0.1, rough=0.45, bump=0.0, grime=0.0, **NEAR)
style("j_hull", kind="metal", a="#7E2118", b="#54140D", under="#9A8574", wear=0.60, rough=0.62, metal=0.1, rust=0.60, bump=0.35, edge=0.005, dust=0.0, streaks=0.55)
style("j_flange", like="j_hull", a="#6A2A1E", b="#48190F", rust=0.70)
style("j_iron", like="steel_rusty", a="#5A4438", b="#74462A", under="#A99F92", wear=0.6, rough=0.76, metal=0.4, rust=0.60, bump=0.45, **NEAR)
style("j_horn", like="steel", a="#C09A4A", b="#8E6C2E", under="#EAD49A", wear=0.6, rough=0.42, metal=0.35, rust=0.0, bump=0.25, **NEAR)
style("j_lamp", kind="plain", a="#D83A22", b="#B82614", under="#FF9A7A", wear=0.1, rough=0.12, bump=0.0, grime=0.1, **NEAR)
style("j_shell", kind="plain", a="#DDD4BF", b="#AFA489", under="#F6F0E0", wear=0.5, rough=0.88, bump=0.55, grime=1.0, **NEAR)
style("j_weed", kind="plain", a="#6B8A2C", b="#3F5A1C", under="#B4C65C", wear=0.35, rough=0.32, bump=0.25, grime=0.35, **NEAR)
style("j_star", kind="plain", a="#E88A3A", b="#C9622A", under="#F9C98A", wear=0.5, rough=0.75, bump=0.6, grime=0.5, **NEAR)
style("u_cloth", kind="plain", a="#E9E1D1", b="#D9CDB6", under="#FFFFFF", wear=0.15, rough=0.93, bump=0.30, grime=0.55, **NEAR)
style("u_band", kind="plain", a="#EFE8D8", b="#D3C8B0", under="#FFFFFF", wear=0.2, rough=0.90, bump=0.20, grime=0.60, **NEAR)
style("u_hem", like="u_band", a="#E6DCC6", b="#C9BC9F")
style("u_patch", kind="plain", a="#E9E2D0", b="#D8CEB8", under="#FFFFFF", wear=0.2, rough=0.95, bump=0.25, grime=0.45, **NEAR)
style("c_crab", kind="plain", a="#E2542A", b="#B93A1C", under="#F8A26C", wear=0.45, rough=0.42, bump=0.45, grime=0.55, **NEAR)
style("c_eye", kind="plain", a="#17130F", b="#17130F", under="#3A342C", wear=0.0, rough=0.12, bump=0.0, grime=0.0, **NEAR)
style("k_sock", kind="plain", a="#E4D9BC", b="#CBBD98", under="#F6F0DE", wear=0.2, rough=0.96, bump=0.45, grime=0.65, **NEAR)
style("k_inside", kind="plain", a="#4A4634", b="#2E2B20", under="#5A5540", wear=0.1, rough=0.97, bump=0.4, grime=0.8, **NEAR)
style("k_patch", kind="plain", a="#C9702E", b="#A85822", under="#E8A468", wear=0.3, rough=0.95, bump=0.3, grime=0.5, **NEAR)
style("k_bone", kind="plain", a="#DDD2B0", b="#BFB084", under="#FFFFFF", wear=0.3, rough=0.55, bump=0.3, grime=0.75, **NEAR)
style("d_gum", kind="plain", a="#E8778A", b="#D25C74", under="#F9B4BE", wear=0.25, rough=0.20, bump=0.12, grime=0.45, **NEAR)
style("d_tooth", kind="plain", a="#EFDD9C", b="#DDC274", under="#FFFBEA", wear=0.4, rough=0.20, bump=0.06, grime=0.50, **NEAR)
style("d_gold", kind="plain", a="#F2B632", b="#D48E1C", under="#FFE99A", wear=0.5, rough=0.20, metal=0.45, bump=0.05, grime=0.35, **NEAR)
style("h_copper", like="steel", a="#B4713F", b="#8A4F2A", under="#F0B27C", wear=0.55, rough=0.40, metal=0.45, rust=0.0, bump=0.30, **NEAR)
style("h_brass", like="steel", a="#D0A044", b="#A47A2E", under="#F8E0A0", wear=0.65, rough=0.34, metal=0.45, rust=0.0, bump=0.20, **NEAR)
style("h_inner", kind="plain", a="#4A3524", b="#33241A", under="#6A4E36", wear=0.2, rough=0.80, bump=0.3, grime=0.7, **NEAR)
style("h_glass", kind="plain", a="#2E4F54", b="#1F3A40", under="#8FC0C0", wear=0.2, rough=0.08, bump=0.02, grime=0.25, **NEAR)
style("h_shard", kind="plain", a="#A9D4D0", b="#86BDBB", under="#E8FFFA", wear=0.6, rough=0.08, bump=0.0, grime=0.0, **NEAR)
style("r_vinyl", kind="plain", a="#EE6E92", b="#DB567E", under="#FBB4C6", wear=0.35, rough=0.30, bump=0.10, grime=0.55, **NEAR)
style("r_duck", kind="plain", a="#F8C52C", b="#EBA81C", under="#FFE88E", wear=0.30, rough=0.30, bump=0.08, grime=0.55, **NEAR)
style("r_beak", kind="plain", a="#F0762A", b="#D85E1C", under="#FFB07A", wear=0.30, rough=0.32, bump=0.08, grime=0.50, **NEAR)
style("r_eye", kind="plain", a="#FBF8EE", b="#F0EADA", under="#FFFFFF", wear=0.0, rough=0.22, bump=0.0, grime=0.2, **NEAR)
style("r_tape", kind="plain", a="#A9ADAE", b="#8C9192", under="#D8DBDB", wear=0.45, rough=0.45, bump=0.3, grime=0.55, **NEAR)
style("b_rubber", kind="plain", a="#F0B41E", b="#D8961A", under="#FCDD7C", wear=0.45, rough=0.34, bump=0.15, grime=0.65, **NEAR)
style("b_sole", kind="plain", a="#4B3A2C", b="#33271E", under="#8A7258", wear=0.55, rough=0.82, bump=0.4, grime=0.6, **NEAR)
style("b_patch", kind="plain", a="#C23B2C", b="#9C2C22", under="#E88A72", wear=0.4, rough=0.55, bump=0.2, grime=0.5, **NEAR)
style("b_patch2", like="b_patch", a="#3E6F8E", b="#2C546E", under="#8FB6CC")
style("f_body", kind="plain", a="#2F5A3A", b="#1F3A3A", under="#6FBF7A", wear=0.4, rough=0.25, metal=0.2, bump=0.1, grime=0.3, **NEAR)
style("f_eye", kind="plain", a="#C22A1E", b="#8E1A12", under="#FF7A5A", wear=0.2, rough=0.2, bump=0.0, grime=0.1, **NEAR)
style("f_wing", kind="plain", a="#CFE0E6", b="#B4CAD2", under="#FFFFFF", wear=0.1, rough=0.25, bump=0.0, grime=0.0, **NEAR)


def _soap(m):
    swirl = lambda N: N.m("SINE", N.m("ADD", N.mul(N.xyz(N.pc)[1], 24.0), N.m("ADD", N.mul(N.xyz(N.pc)[0], 9.0), N.mul(N.noise(N.pc, 3.6, 3.0, 0.5, 0.8), 13.0))))
    layer(m, "#FFF1F2", lambda N: N.ramp(swirl(N), 0.05, 0.55, 0.92), keep=0.1)
    layer(m, "#E0708F", lambda N: N.ramp(swirl(N), -0.80, -0.98, 0.55), keep=0.2)

    def oval(N, k):
        x = N.xyz(N.pc)
        a, b = N.mul(x[0], 1 / 0.150), N.mul(x[1], 1 / 0.086)
        return N.mul(line(N, N.m("SQRT", N.m("ADD", N.mul(a, a), N.mul(b, b))), k, 0.035), N.m("GREATER_THAN", x[2], 0.0), N.ramp(N.noise(N.pc, 5.0), 0.40, 0.52))
    layer(m, "#D9718C", lambda N: oval(N, 1.0), depth=-0.006, keep=0.4)                            # the maker's oval, half worn away
    crack = lambda N: N.mul(line(N, N.noise(N.vec(N.pc, (0.45, 1.5, 1.0)), 5.5, 3.0, 0.55, 0.7), 0.5, 0.0055), N.ramp(N.noise(N.pc, 3.4), 0.47, 0.56))
    layer(m, "#8A4A50", crack, depth=-0.005, keep=0.2)
    layer(m, "#6B5A48", lambda N: N.ramp(N.cells(N.pc, 21.0), 0.075, 0.05, 0.8), keep=0.3)         # sand


def _hull(m):
    z = lambda N: N.m("ADD", N.xyz(N.pos)[2], N.mul(N.m("SUBTRACT", N.noise(N.pos, 13.0, 6.0), 0.5), 0.05))
    layer(m, "#D8C9A4", lambda N: N.mul(inside(N, N.xyz(N.pos)[2], 0.232, 0.262), N.ramp(N.noise(N.pos, 16.0, 8.0, 0.7), 0.56, 0.50, 0.85)), depth=0.0012, keep=0.35)      # what is left of a painted band
    layer(m, "#E6DDC8", lambda N: N.mul(N.ramp(N.noise(N.vec(N.pos, (26.0, 26.0, 2.4)), 1.0, 5.0), 0.60, 0.72, 0.6), N.ramp(z(N), 0.06, 0.22)), keep=0.4)      # salt ran down
    layer(m, "#4E5E2A", lambda N: N.ramp(z(N), 0.125, 0.055, 0.80), rough=0.85, keep=0.45, depth=0.002)      # algae below
    layer(m, "#2E1A14", lambda N: N.mul(line(N, N.m("ABSOLUTE", N.xyz(N.pos)[1]), 0.0, 0.0030), 0.75), depth=0.003, keep=0.3)      # the weld from pole to pole


def _horn(m):
    layer(m, "#4F8F7C", lambda N: N.ramp(N.noise(N.pos, 26.0, 6.0, 0.7), 0.50, 0.62, 0.8), rough=0.8, metal=0.0, keep=0.35)


def _shell(m):
    layer(m, "#6E6450", lambda N: N.ramp(N.m("SINE", N.mul(N.m("ARCTAN2", N.xyz(N.pc)[0], N.xyz(N.pc)[1]), 11.0)), 0.2, 0.9, 0.55), depth=-0.0015, keep=0.4)      # ribs
    spots(m, "#7F8A4C", 9.0, 0.56, 0.66, 0.5, keep=0.5)


def _weed(m):
    layer(m, "#A9BE4A", lambda N: line(N, N.xyz(N.pc)[1], 0.0, 0.0022), keep=0.4)
    layer(m, "#2C3F14", lambda N: N.ramp(N.noise(N.pos, 34.0, 4.0), 0.55, 0.68, 0.6), keep=0.5)
    layer(m, "#C9A24A", lambda N: N.ramp(N.cells(N.pos, 30.0), 0.13, 0.08, 0.6), depth=0.001)      # little bladders


def _cloth(m):
    """pc = (across, up from the crotch, distance from the hem) in metres"""
    x = lambda N: N.xyz(N.pc)
    for c, p, s, k in (("#C32A38", 0.086, 0.0205, 0.95),):
        layer(m, c, lambda N, p=p, s=s, k=k: N.mul(hearts(N, x(N)[0], x(N)[1], p, s), N.ramp(N.noise(N.pc, 9.0, 6.0, 0.7), 0.76, 0.40, k)), keep=0.15)
    layer(m, "#D9C48E", lambda N: N.ramp(N.noise(N.pc, 4.2, 4.0, 0.55), 0.56, 0.62, 0.50), keep=0.5)      # sea water dried in it
    layer(m, "#A88A56", lambda N: N.mul(line(N, N.noise(N.pc, 4.2, 4.0, 0.55), 0.565, 0.009), 0.42), keep=0.5)
    layer(m, "#7F8F46", lambda N: N.ramp(N.noise(N.n("ShaderNodeVectorMath", 0, {0: N.pc, 1: (3.1, 1.7, 0.0)}, operation="ADD"), 5.0, 5.0, 0.6), 0.61, 0.70, 0.55), keep=0.5)
    layer(m, "#C4B698", lambda N: N.ramp(N.noise(N.vec(N.pc, (1.0, 0.30, 0.0)), 17.0, 2.0, 0.5, 0.6), 0.42, 0.62, 0.45), depth=-0.007, keep=0.8)      # creases
    for d in (0.013, 0.020):                                                                       # two seams along the hem
        layer(m, "#B9AC90", lambda N, d=d: line(N, x(N)[2], d, 0.0022), depth=-0.002, keep=0.6)
        layer(m, "#8E9AB0", lambda N, d=d: N.mul(line(N, x(N)[2], d, 0.0013), dashes(N, N.m("ADD", x(N)[0], x(N)[1]), 0.012, 0.6)), depth=0.002)


def _uband(m):
    """pc = (along, across 0..1)"""
    x = lambda N: N.xyz(N.pc)
    layer(m, "#A79C84", lambda N: N.ramp(N.m("SINE", N.mul(x(N)[0], 2 * PI / 0.0105)), 0.1, 0.9, 0.6), depth=-0.003, keep=0.5)
    for c, v in (("#2F5D9A", 0.36), ("#C8343E", 0.62)):
        layer(m, c, lambda N, v=v: N.mul(line(N, x(N)[1], v, 0.075), N.ramp(N.noise(N.pos, 16.0, 5.0), 0.68, 0.40, 0.9)), keep=0.35)
    layer(m, "#8F7A4C", lambda N: N.ramp(N.noise(N.pos, 7.0, 5.0), 0.57, 0.66, 0.5), keep=0.5)


def sewn(thread, cloth=None):
    """A sewn-on patch: pc = (x, y) of a square -1..1"""
    def fn(m):
        x = lambda N: N.xyz(N.pc)
        if cloth:                                                                                  # checked
            for i in (0, 1):
                layer(m, cloth, lambda N, i=i: N.mul(N.m("LESS_THAN", N.m("FRACT", N.mul(x(N)[i], 1.6)), 0.5), 0.55), keep=0.2)
        rim = lambda N: N.m("MAXIMUM", N.m("ABSOLUTE", x(N)[0]), N.m("ABSOLUTE", x(N)[1]))
        cut = lambda N: N.m("LESS_THAN", N.m("FRACT", N.mul(N.m("ADD", x(N)[0], x(N)[1]), 2.9)), 0.42)
        layer(m, thread, lambda N: N.mul(inside(N, rim(N), 0.74, 0.97), cut(N)), depth=0.004)
    return fn


def _sock(m):
    """pc = (along from the cuff, angle, 0)"""
    x = lambda N: N.xyz(N.pc)
    s = lambda N: x(N)[0]
    layer(m, "#2F6680", lambda N: N.mul(N.m("LESS_THAN", N.m("FRACT", N.mul(s(N), 1 / 0.088)), 0.50), inside(N, s(N), 0.070, 0.62), N.ramp(N.noise(N.pos, 14.0, 6.0), 0.78, 0.40, 0.95)), keep=0.4)
    layer(m, "#C24A34", lambda N: N.mul(N.m("LESS_THAN", s(N), 0.018), 0.85), keep=0.4)
    layer(m, "#C24A34", lambda N: N.mul(N.m("GREATER_THAN", N.m("ADD", s(N), N.mul(N.m("COSINE", N.mul(x(N)[1], 1.0)), 0.02)), 0.575), 0.85), keep=0.4)
    layer(m, "#8D8468", lambda N: N.ramp(N.m("SINE", N.mul(x(N)[1], 34.0)), 0.0, 0.9, 0.45), depth=-0.004, keep=0.6)      # knitted ribs
    layer(m, "#7C9A2E", lambda N: N.ramp(N.noise(N.pos, 6.5, 6.0, 0.62), 0.545, 0.60, 0.85), rough=0.35, depth=0.004, keep=0.4)      # green and wet
    layer(m, "#4B6418", lambda N: N.mul(line(N, N.noise(N.pos, 6.5, 6.0, 0.62), 0.55, 0.010), 0.75), keep=0.4)
    layer(m, "#C6DA5A", lambda N: N.ramp(N.cells(N.pos, 26.0), 0.16, 0.10, 0.75), rough=0.25, depth=0.003)
    spots(m, "#5E4A2E", 11.0, 0.60, 0.68, 0.6, keep=0.5)


def _gum(m):
    layer(m, "#B8314C", lambda N: N.mul(line(N, N.noise(N.pos, 8.0, 3.0, 0.5, 0.9), 0.5, 0.010), 0.55), keep=0.4)      # veins
    layer(m, "#FBC2C8", lambda N: N.ramp(N.noise(N.pos, 12.0, 3.0), 0.58, 0.72, 0.5), keep=0.4)
    spots(m, "#8C8A4A", 7.0, 0.63, 0.72, 0.5, keep=0.5)


def _tooth(m):
    """pc.z: 0 at the gum .. 1 at the edge"""
    z = lambda N: N.xyz(N.pc)[2]
    layer(m, "#A9772A", lambda N: N.ramp(N.m("ADD", z(N), N.mul(N.m("SUBTRACT", N.noise(N.pos, 22.0), 0.5), 0.5)), 0.42, 0.02, 0.85), keep=0.35)      # tartar
    layer(m, "#FFFDF2", lambda N: N.ramp(z(N), 0.70, 1.0, 0.45), keep=0.4)
    layer(m, "#7A5A2A", lambda N: N.mul(line(N, N.noise(N.vec(N.pos, (1.0, 1.0, 0.35)), 24.0, 3.0), 0.5, 0.008), 0.55), depth=-0.001, keep=0.3)
    layer(m, "#5A6A24", lambda N: N.ramp(N.noise(N.pos, 13.0, 5.0), 0.64, 0.70, 0.6), keep=0.4)


def _copper(m):
    layer(m, "#4E9C86", lambda N: N.ramp(N.noise(N.pos, 7.0, 7.0, 0.68), 0.52, 0.60, 0.85), rough=0.85, metal=0.0, depth=0.0015, keep=0.4)
    layer(m, "#8CCDB4", lambda N: N.mul(N.ramp(N.noise(N.vec(N.pos, (22.0, 22.0, 2.0)), 1.0, 5.0), 0.57, 0.68, 0.7), N.ramp(N.noise(N.pos, 3.0), 0.42, 0.55)), rough=0.8, metal=0.0, keep=0.4)
    layer(m, "#3A2114", lambda N: N.ramp(N.noise(N.pos, 5.0, 6.0), 0.62, 0.74, 0.6), keep=0.4)
    layer(m, "#7A4426", lambda N: N.ramp(N.cells(N.pos, 24.0), 0.55, 0.30, 0.22), depth=-0.002, keep=0.6)      # hammered


def _brass(m):
    layer(m, "#4E9C86", lambda N: N.ramp(N.noise(N.pos, 15.0, 7.0, 0.7), 0.56, 0.64, 0.8), rough=0.8, metal=0.0, keep=0.4)
    spots(m, "#5A3E1C", 9.0, 0.56, 0.72, 0.6, keep=0.4)


def _vinyl(m):
    def nr(N):
        """Number of the segment round the ring"""
        p = N.xyz(N.pos)
        return N.m("ADD", N.mul(N.m("ARCTAN2", N.mul(p[1], 1 / 0.408), N.mul(p[0], 1 / 0.368)), 8 / PI), 16.0)
    layer(m, "#F3E9DC", lambda N: N.m("LESS_THAN", N.m("FLOORED_MODULO", N.m("FLOOR", nr(N)), 2.0), 0.5), keep=0.25)
    seam = lambda N: N.m("ABSOLUTE", N.m("SUBTRACT", N.m("FRACT", N.m("ADD", nr(N), 0.5)), 0.5))
    layer(m, "#A83E60", lambda N: N.ramp(seam(N), 0.045, 0.020, 0.75), depth=0.004, keep=0.4)
    layer(m, "#C27A8C", lambda N: line(N, N.xyz(N.pos)[2], 0.0, 0.0035), depth=0.004, keep=0.5)      # the welded edges inside and outside
    spots(m, "#C9B27C", 5.0, 0.58, 0.66, 0.5, keep=0.5)
    rings(m, "#94784A", 5.0, 0.7, 0.585)
    layer(m, "#6E7F38", lambda N: N.ramp(N.noise(N.pos, 9.0, 6.0), 0.60, 0.70, 0.6), keep=0.5)


def _duck(m):
    layer(m, "#C27A10", lambda N: N.mul(line(N, N.xyz(N.pos)[1], 0.0, 0.0030), 0.7), depth=0.003, keep=0.4)
    rings(m, "#A8782A", 7.0, 0.55, 0.57)
    spots(m, "#7F8A3A", 9.0, 0.61, 0.72, 0.55, keep=0.5)
    layer(m, "#FBE9A8", lambda N: N.mul(line(N, N.noise(N.pos, 13.0, 2.0, 0.5, 1.0), 0.5, 0.010), 0.5), depth=-0.002, keep=0.5)      # it has lost air: creases


def _tape(m):
    layer(m, "#7C8182", lambda N: N.ramp(N.m("SINE", N.mul(N.xyz(N.pc)[0], 1300.0)), 0.2, 0.9, 0.5), depth=-0.001, keep=0.5)
    spots(m, "#5A5140", 12.0, 0.55, 0.70, 0.6, keep=0.4)


def _rubber(m):
    layer(m, "#FBE7B0", lambda N: N.mul(line(N, N.noise(N.pos, 9.0, 3.0, 0.5, 1.2), 0.5, 0.008), N.ramp(N.noise(N.pos, 5.0), 0.45, 0.56), 0.7), depth=-0.002, keep=0.3)      # old rubber cracks
    layer(m, "#8A6A2E", lambda N: N.ramp(N.noise(N.vec(N.pos, (20.0, 20.0, 1.8)), 1.0, 5.0), 0.58, 0.72, 0.55), keep=0.4)
    layer(m, "#6B7430", lambda N: N.mul(N.ramp(N.m("ADD", N.xyz(N.pos)[2], N.mul(N.m("SUBTRACT", N.noise(N.pos, 12.0, 6.0), 0.5), 0.12)), 0.085, 0.015), 0.75), rough=0.8, keep=0.45)
    rings(m, "#8E6420", 6.0, 0.6, 0.57)
    layer(m, "#C27F12", lambda N: line(N, N.xyz(N.pos)[1], -0.016, 0.0028), depth=0.0035, keep=0.5)      # the seam of the mould


COATS.update({
    "j_soap": _soap, "j_foam": lambda m: sheen(m, ("#F6B9DA", 0.75, 16.0), ("#A9DDF6", 0.8, 18.0), ("#C9B8F6", 0.65, 15.0), ("#FFF3B8", 0.6, 21.0)),
    "j_hull": _hull, "j_horn": _horn, "j_shell": _shell, "j_weed": _weed, "u_cloth": _cloth, "u_band": _uband,
    "j_star": lambda m: layer(m, "#FFE2B0", lambda N: N.ramp(N.cells(N.pos, 95.0), 0.30, 0.18, 0.85), depth=0.002),
    "u_patch": sewn("#C8343E", "#4F7FA8"), "k_patch": sewn("#F0E3BC"), "k_sock": _sock,
    "c_crab": lambda m: (layer(m, "#F9C08A", lambda N: N.ramp(N.cells(N.pos, 90.0), 0.26, 0.14, 0.8), depth=0.001), spots(m, "#7A2212", 30.0, 0.56, 0.68, 0.6, keep=0.4)),
    "k_bone": lambda m: spots(m, "#8E9A4A", 12.0, 0.56, 0.68, 0.6, keep=0.5),
    "d_gum": _gum, "d_tooth": _tooth, "h_copper": _copper, "h_brass": _brass, "r_vinyl": _vinyl, "r_duck": _duck, "r_tape": _tape,
    "h_glass": lambda m: (layer(m, "#7FB0A8", lambda N: N.ramp(N.noise(N.pos, 6.0, 5.0), 0.52, 0.70, 0.7), rough=0.35, keep=0.3), layer(m, "#D8F0EA", lambda N: N.ramp(N.m("SINE", N.m("ADD", N.mul(N.xyz(N.pos)[2], 34.0), N.mul(N.xyz(N.pos)[0], 34.0))), 0.86, 0.95, 0.35))),
    "r_beak": lambda m: (rings(m, "#A8441A", 9.0, 0.5, 0.57), spots(m, "#7F6A3A", 10.0, 0.62, 0.72, 0.5, keep=0.5)),
    "b_rubber": _rubber, "b_sole": lambda m: spots(m, "#6E7A3A", 11.0, 0.54, 0.66, 0.6, keep=0.4),
    "f_body": lambda m: sheen(m, ("#3F9A8A", 0.7, 9.0), ("#8AC23E", 0.6, 11.0), ("#4A3A8E", 0.6, 8.0)),
    "f_wing": lambda m: layer(m, "#5A6E78", lambda N: line(N, N.cells(N.vec(N.pos, (1.0, 1.0, 0.0)), 11.0, "DISTANCE_TO_EDGE"), 0.0, 0.035), keep=0.2),
})
for n_, y0_, z0_ in (("l", 1, 0), ("r", -1, 0)):                                                    # the duck looks two ways at once; pc = the point on the ball
    style("r_eye_" + n_, like="r_eye")
    d_ = Vector((0.90, 0.10, 0.42) if n_ == "l" else (0.88, -0.36, -0.34)).normalized()

    def _eye(m, d=d_):
        far = lambda N: N.n("ShaderNodeVectorMath", 1, {0: N.pc, 1: tuple(d)}, operation="DISTANCE")
        layer(m, "#15110E", lambda N: N.ramp(far(N), 0.46, 0.42), rough=0.15)
        layer(m, "#FFFFFF", lambda N: N.ramp(N.n("ShaderNodeVectorMath", 1, {0: N.pc, 1: tuple((d + Vector((0, 0.14, 0.16))).normalized())}, operation="DISTANCE"), 0.13, 0.10))
    COATS["r_eye_" + n_] = _eye


# ---- volumes (numpy, n x 3 points) -----------------------------------------------------------------------------------
def V3(*a):
    return np.array(a, float)


def ell(P, c, r):
    q = P - V3(*c)
    a, b = np.linalg.norm(q / V3(*r), axis=1), np.linalg.norm(q / V3(*r) ** 2, axis=1)
    return a * (a - 1) / np.maximum(b, 1e-6)


def cap(P, a, b, ra, rb):
    a, d = V3(*a), V3(*b) - V3(*a)
    t = np.clip((P - a) @ d / d.dot(d), 0, 1)
    return np.linalg.norm(P - a - t[:, None] * d, axis=1) - (ra + (rb - ra) * t)


def rbox(P, h, r):
    q = np.abs(P) - V3(*h) + r
    return np.linalg.norm(np.maximum(q, 0), axis=1) + np.minimum(q.max(1), 0) - r


def smin(a, b, k):
    h = np.clip(0.5 + 0.5 * (b - a) / k, 0, 1)
    return b * (1 - h) + a * h - k * h * (1 - h)


def hit(sdf, o, d, far=1.0, near=0.0, steps=26):
    """Where rays from o + d * far back to o + d * near meet the volume"""
    lo, hi = np.full(len(d), near), np.full(len(d), far)
    n = 60                                                                                         # first from outside, or a hollow would win
    t = np.linspace(far, near, n)
    out = np.zeros(len(d), bool)
    for i in range(1, n):
        s = (sdf(o + d * t[i]) < 0) & ~out
        lo[s], hi[s] = t[i], t[i - 1]
        out |= s
    for _ in range(steps):
        m = (lo + hi) / 2
        s = sdf(o + d * m[:, None]) < 0
        lo, hi = np.where(s, m, lo), np.where(s, hi, m)
    return o + d * lo[:, None]


# ---- shapes ---------------------------------------------------------------------------------------------------------
class Junk(g98.Thing):
    def __init__(self, name, seed=165):
        kit.Asset.__init__(self, "SM_Junk_" + name, seed)
        self.glow, self.spin, self.lit = self.bm.faces.layers.int.new("glow"), None, False
        self.partl, self.part_no, self.homes = self.bm.faces.layers.int.new("part"), 0, {}

    def add(self, *a, **k):
        n = len(self.bm.faces)
        super().add(*a, **k)
        if self.part_no:
            self.bm.faces.ensure_lookup_table()
            for i in range(n, len(self.bm.faces)):
                self.bm.faces[i][self.partl] = self.part_no

    def part(self, no, name, at=(0, 0, 0)):
        """with a.part(1, "UndiesFace", at): a mesh of its own on the same sheet; at: where it stands while it is painted, away from the others"""
        self.homes[no] = (name, Vector(at))
        return tk.Tool._Set(self, part_no=no, spin=T(at))

    def cast(self, sdf, c, mat, n=8, stretch=(1, 1, 1), far=1.0, pc=None, crease=0.9):
        """A skin of quads over a volume that is seen whole from c"""
        t = bmesh.new()
        bmesh.ops.create_cube(t, size=2.0)
        bmesh.ops.subdivide_edges(t, edges=t.edges[:], cuts=n - 1, use_grid_fill=True)
        D = np.array([v.co for v in t.verts])
        D = np.tan(D * PI / 4 * 0.94) / math.tan(PI / 4 * 0.94) * V3(*stretch)
        D /= np.linalg.norm(D, axis=1, keepdims=True)
        P = hit(sdf, V3(*c), D, far)
        for v, p in zip(t.verts, P):
            v.co = p
        for f in t.faces:
            f.smooth = True
        with exact(self), hard(self, crease):
            self.add(t, mat, pc=pc or (lambda v: v.co))

    def barnacle(self, p, n, s, segs=7):
        q = UP.rotation_difference(Vector(n)).to_matrix().to_4x4() @ Rot(self.rng.uniform(0, 6), 4, "Z") @ Rot(self.rng.uniform(-0.2, 0.2), 4, "X")
        with exact(self), hard(self, 1.0), self.fine(1.3):
            rows = [(s, -0.30 * s), (0.80 * s, 0.35 * s), (0.50 * s, 0.86 * s), (0.34 * s, 0.82 * s), (0, 0.28 * s)]
            self.lathe(rows if s > 0.0155 else rows[:1] + rows[2:], p, "j_shell", q, segs=segs if s > 0.0155 else 6)

    def kelp(self, pts, normal, wide, mat="j_weed", thick=0.0022, wave=0.0, fine=3):
        """A closed ribbon along points; normal(p) = away from what it lies on"""
        P = _curve(pts, fine)
        rows, run = [[P[0]]], [0.0]
        for i in range(1, len(P) - 1):
            d = (P[i + 1] - P[i - 1]).normalized()
            n = Vector(normal(P[i])).normalized()
            s = d.cross(n).normalized()
            f = i / (len(P) - 1)
            w = wide / 2 * (0.60 + 0.55 * sin(PI * min(1, f * 1.3))) * (1 + 0.16 * sin(i * 2.4)) * min(1.0, (1 - f) * 5)
            n = s.cross(d)
            tip = wave * sin(i * 1.7)
            rows.append([P[i] - s * w + n * tip, P[i] + n * thick, P[i] + s * w - n * tip, P[i] - n * thick])
            run.append(run[-1] + (P[i] - P[i - 1]).length)
        rows.append([P[-1]])
        run.append(run[-1] + 0.01)
        self.grid(rows, mat, lambda i, k: (run[i], (-1, 0, 1, 0)[k] * wide / 2, 0.0), loop=True, crease=3.0)

    def star(self, p, n, r, mat="j_star"):
        q = T(p) @ UP.rotation_difference(Vector(n)).to_matrix().to_4x4()
        rim = [q @ Vector((r * (1.0 if k % 4 == 0 else 0.62 if k % 2 else 0.36) * cos(PI * k / 10), r * (1.0 if k % 4 == 0 else 0.62 if k % 2 else 0.36) * sin(PI * k / 10), 0.02 * r)) for k in range(20)]
        rim = []
        for k in range(20):                                                                        # five arms, a little bent
            f = (1.0, 0.66, 0.34, 0.66)[k % 4]
            g = 2 * PI * k / 20 + (0.16 if k % 4 == 1 else -0.16 if k % 4 == 3 else 0.0) + 0.12 * f
            rim.append((f * r, g))
        rows = [[q @ Vector((0, 0, 0.24 * r))]] + [[q @ Vector((x * s * cos(g), x * s * sin(g), z * r)) for x, g in rim] for s, z in ((0.55, 0.20), (0.90, 0.10), (1.0, -0.04))]
        self.grid(rows, mat, lambda i, k: (0.1 * i, 0.1 * k, 0), loop=True, crease=2.0)

    def bolts(self, places, mat, r=0.008):
        """Hexagon heads, cheap: nobody sees their undersides"""
        for p, n in places:
            q = UP.rotation_difference(Vector(n)).to_matrix().to_4x4() @ Rot(self.rng.uniform(0, 1), 4, "Z")
            with hard(self, 0.5):
                self.lathe([(r, -0.2 * r), (0.92 * r, 0.72 * r), (0, 0.90 * r)], p, mat, q, segs=6)

    # -- the end of it
    def finish_junk(self, scale, tex, bake):
        """Bakes, cuts into its parts, shrinks and exports; returns {name: object}"""
        ob = self.done(tex=tex, samples=24, bake=bake)
        for m in ob.data.materials:
            if m.name.startswith("M_ToolLens"):
                m.name = "Lamp"
                b = next(n for n in m.node_tree.nodes if n.type == "BSDF_PRINCIPLED")
                b.inputs["Base Color"].default_value, b.inputs["Emission Color"].default_value = (0.8, 0.05, 0.02, 1), (1.0, 0.10, 0.03, 1)
        if not bake:                                                                               # the paint looks at positions: only a baked thing can move
            return {self.name: ob}
        no = [v.value for v in ob.data.attributes["part"].data]
        out = {}
        ob.name = ob.data.name = "whole"                                                           # its name is free for the part
        for k in sorted(set(no)):
            name, at = self.homes.get(k, (self.name[8:], Vector()))
            o = ob.copy()
            o.data = ob.data.copy()
            bpy.context.scene.collection.objects.link(o)
            bm = bmesh.new()
            bm.from_mesh(o.data)
            bm.faces.ensure_lookup_table()
            bmesh.ops.delete(bm, geom=[f for f, v in zip(bm.faces[:], no) if v != k], context="FACES")
            bm.to_mesh(o.data)
            bm.free()
            for a in ("part", "glow"):
                if a in o.data.attributes:
                    o.data.attributes.remove(o.data.attributes[a])
            o.data.transform(Matrix.Scale(scale, 4) @ T(-at))
            o.name = o.data.name = "SM_Junk_" + name
            out[name] = o
        first = os.path.join(OUT, self.name + ".fbx")
        if self.name[8:] not in out and os.path.exists(first):
            os.remove(first)
        bpy.data.objects.remove(ob)
        for name, o in out.items():
            bpy.ops.object.select_all(action="DESELECT")
            o.select_set(True)
            bpy.context.view_layer.objects.active = o
            bpy.ops.export_scene.fbx(filepath=os.path.join(OUT, o.name + ".fbx"), use_selection=True, apply_scale_options="FBX_SCALE_UNITS", axis_forward="X", axis_up="Z", mesh_smooth_type="FACE",
                                     use_mesh_modifiers=True, add_leaf_bones=False, bake_anim=False)
            C = np.array([v.co for v in o.data.vertices]) * 100
            lo, hi = C.min(0), C.max(0)
            print("[G165] %s: %d tris, Unreal cm x %.1f..%.1f  y %.1f..%.1f  z %.1f..%.1f, slots %s" % (o.name, sum(len(p.vertices) - 2 for p in o.data.polygons), lo[0], hi[0], -hi[1], -lo[1], lo[2], hi[2], [m.name for m in o.data.materials]))
        return out


# ---- the things -----------------------------------------------------------------------------------------------------
def Soap():
    """x 4"""
    a = Junk("Soap", 11)

    def bar(P):
        x = P[:, 0]
        k = 1 - 0.12 * np.clip(x / 0.23, 0, 1) ** 2                                                # one end is worn more
        Q = P / np.stack([np.ones(len(P)), k, 1 - 0.18 * np.clip(x / 0.23, 0, 1)], 1)
        Q = Q + 0.006 * np.stack([np.sin(P[:, 1] * 17 + 1), np.sin(x * 13), np.sin(x * 11 + P[:, 1] * 9)], 1)
        d = rbox(Q, (0.232, 0.150, 0.076), 0.044)
        d = -smin(-d, ell(P, (-0.02, 0.0, 0.150), (0.20, 0.115, 0.093)), 0.03)                     # the dip a thumb wore
        return d
    z = 0.080
    with exact(a):
        a.spin = T((0, 0, z))
        a.cast(bar, (0, 0, -0.01), "j_soap", n=9, stretch=(1.5, 1.0, 0.62))
        a.spin = None

    def top(x, y):
        return Vector(hit(bar, V3(x, y, 0), np.array([[0.0, 0.0, 1.0]]), 0.2)[0]) + Vector((0, 0, z))
    # foam: heaps at two corners, single bubbles elsewhere
    R = a.rng
    heaps = [((-0.200, -0.120, 0.022), 10, 0.046), ((0.185, 0.125, 0.020), 7, 0.040), ((0.215, -0.115, 0.016), 4, 0.032)]
    with a.fine(0.8):
        for c, n, s in heaps:                                                                      # bubbles that sink into each other
            for i in range(n):
                g, r = 2.4 * i, 0.017 * math.sqrt(i) * 1.5
                q = s * (1.0 if i == 0 else R.uniform(0.42, 0.80))
                a.sphere(q, (c[0] + r * cos(g) * 1.3, c[1] + r * sin(g), max(q * 0.62, c[2] + 0.030 * (1 - i / n))), "j_foam", u=8, v=5)
        for x, y, q in ((-0.115, 0.03, 0.030), (-0.082, 0.052, 0.020), (-0.078, 0.014, 0.017), (-0.108, 0.070, 0.014), (0.085, -0.080, 0.019), (-0.17, -0.02, 0.013)):
            a.sphere(q, top(x, y) + Vector((0, 0, q * 0.18)), "j_foam", u=8, v=5)
    # the hair: curls over the top, its end stands up
    pts = []
    for i in range(30):
        f = i / 29
        g = -0.6 + 7.4 * f
        x, y = -0.05 + 0.20 * f + 0.052 * cos(g), -0.050 + 0.07 * f + 0.050 * sin(g)
        pts.append(top(x, y) + Vector((0, 0, 0.0052 + 0.05 * max(0, f - 0.80) / 0.2)))
    pts += [pts[-1] + Vector(p) for p in ((0.018, 0.012, 0.022), (0.016, 0.034, 0.040), (-0.006, 0.042, 0.052), (-0.022, 0.024, 0.056))]
    a.tube(pts, 0.0036, "j_hair", segs=3, smooth_path=1)
    return a


MC = Vector((0, 0, 0.182))                                                                         # the middle of the mine


def Mine():
    a = Junk("Mine", 7)
    R0 = 0.155
    dents = [(Vector(d).normalized(), r, k) for d, r, k in (((0.8, -0.62, 0.30), 0.42, 0.022), ((-0.5, -0.9, -0.1), 0.34, 0.015), ((-0.2, 0.9, 0.55), 0.46, 0.020), ((0.45, 0.2, 0.9), 0.30, 0.010), ((0.9, 0.5, -0.5), 0.36, 0.014))]

    def rad(d):
        r = R0 + 0.0022 * noise.noise(d * 3.0)
        for c, w, k in dents:
            q = max(0.0, 1 - (d.angle(c) / w) ** 2)
            r -= k * q * q
        return r
    surf = lambda d, o=0.0: MC + Vector(d).normalized() * (rad(Vector(d).normalized()) + o)
    pol = lambda az, el: Vector((cos(el) * cos(az), cos(el) * sin(az), sin(el)))
    nu, nv = 32, 17
    a.grid([[surf((0, 0, -1))]] + [[surf(pol(2 * PI * k / nu, -PI / 2 + PI * j / nv)) for k in range(nu)] for j in range(1, nv)] + [[surf(UP)]], "j_hull", lambda i, k: (i * 0.03, k * 0.03, 0), loop=True, crease=2.0)
    # flange with bolts
    with hard(a, 0.6):
        a.lathe([(0.150, -0.011), (0.169, -0.010), (0.1665, 0.0), (0.169, 0.010), (0.150, 0.011)], MC, "j_flange", segs=34)
    a.bolts([(MC + Vector((0.1605 * cos(g), 0.1605 * sin(g), 0.0095)), UP) for g in (2 * PI * (k + 0.5) / 14 for k in range(14))], "j_iron", 0.0072)
    # horns
    horns = [(0.25 + k * PI / 2, 0.62) for k in range(4)] + [(0.95 + k * 2 * PI / 5, -0.40) for k in range(5)]
    for i, (az, el) in enumerate(horns):
        d = pol(az, el)
        q = UP.rotation_difference(d).to_matrix().to_4x4()
        p = surf(d, -0.002)
        with hard(a, 0.6):
            a.lathe([(0.033, -0.008), (0.032, 0.007), (0.019, 0.0105)], p, "j_iron", q, segs=9)
            lean = Rot(0.75, 4, "X") if i == 1 else Rot(-0.20, 4, "Y") if i == 6 else Matrix()     # one is bent
            stub = [(0.0170, 0.004), (0.0165, 0.034), (0.0190, 0.037), (0.0125, 0.050), (0, 0.053)]
            if i == 7:                                                                             # one is broken off
                stub = [(0.0170, 0.004), (0.0165, 0.021), (0.0120, 0.024), (0.0110, 0.012), (0, 0.011)]
            a.lathe(stub, p + d * 0.004, "j_horn", q @ lean, segs=9)
        a.bolts([(p + (q @ Vector((0.0255 * cos(2.1 * k), 0.0255 * sin(2.1 * k), 0.0085))), d) for k in range(3)], "j_iron", 0.0048)
    # a riveted patch
    d0 = pol(-1.05, 0.36)
    e1 = d0.cross(UP).normalized()
    e2 = e1.cross(d0)
    at = lambda u, v, o: surf(d0 + e1 * u + e2 * v, o)
    n = 4
    rows = [[at(-0.24, v, -0.002) for v in np.linspace(-0.17, 0.17, n + 1)]] + [[at(u, v, 0.0045) for v in np.linspace(-0.17, 0.17, n + 1)] for u in np.linspace(-0.24, 0.24, n + 2)] + [[at(0.24, v, -0.002) for v in np.linspace(-0.17, 0.17, n + 1)]]
    a.grid(rows, "j_iron", lambda i, k: (i * 0.02, k * 0.02, 0), to=lambda p: p - MC, crease=0.7)
    for s in (-1, 1):
        a.grid([[at(u, 0.17 * s, o) for u in np.linspace(-0.24, 0.24, n + 2)] for o in (0.0045, -0.002)], "j_iron", lambda i, k: (k * 0.02, i * 0.005, 0), to=lambda p, s=s: e2 * s)
    a.bolts([(at(u, v, 0.004), d0) for u in (-0.20, 0.0, 0.20) for v in (-0.13, 0.13)], "j_iron", 0.0052)
    # the lamp on top, in a cage
    b = surf(UP)
    with hard(a, 0.6):
        a.lathe([(0.040, -0.008), (0.040, 0.005), (0.034, 0.009), (0.028, 0.010), (0.028, 0.018), (0.022, 0.019)], b, "j_iron", segs=14)
    with a.glowing():
        a.lathe([(0.0215, 0.017), (0.0225, 0.030), (0.0190, 0.041), (0.0110, 0.048), (0, 0.050)], b, "j_lamp", segs=12)
    for g in (0.4, 0.4 + PI / 2):
        a.tube([b + Vector((x * cos(g), x * sin(g), z)) for x, z in ((-0.030, 0.012), (-0.030, 0.034), (-0.020, 0.052), (0, 0.059), (0.020, 0.052), (0.030, 0.034), (0.030, 0.012))], 0.0028, "j_iron", segs=5)
    # foot, eye and a rest of the chain
    f = surf((0, 0, -1))
    with hard(a, 0.6):
        a.lathe([(0.062, 0.024), (0.066, -0.020), (0.058, -(f.z)), (0.036, -(f.z)), (0.032, -0.006)], f, "j_iron", segs=16)
    P = [Vector(p) for p in ((0.050, -0.030, 0.020), (0.098, -0.075, 0.010), (0.142, -0.112, 0.010), (0.190, -0.118, 0.010), (0.232, -0.090, 0.010))]
    for i, (p, q) in enumerate(zip(P, P[1:])):
        d, m = (q - p).normalized(), (p + q) / 2
        s = d.cross(UP).normalized()
        if i % 2 == 0:
            s = (s * 0.35 + UP).normalized()
            m.z = 0.0185
        a.tube([m + d * 0.034 * cos(g) * (1 + 0.15 * abs(sin(g))) + s * 0.0185 * sin(g) for g in (2 * PI * k / 10 for k in range(10))], 0.0074, "j_iron", segs=4, closed=True)
    # life
    for az, el, s in ((-0.35, 0.10, 0.022), (-0.20, 0.02, 0.016), (-0.50, -0.02, 0.014), (-0.30, -0.12, 0.018), (-0.12, 0.17, 0.011), (1.9, -0.12, 0.021), (2.1, -0.02, 0.014), (2.02, -0.28, 0.016), (-2.3, 0.15, 0.020), (-2.48, 0.05, 0.013),
                      (-2.15, 0.02, 0.012), (-1.6, -0.62, 0.018), (-1.35, -0.55, 0.012), (0.72, 0.98, 0.013), (0.45, 1.05, 0.010)):
        a.barnacle(surf(pol(az, el), -0.002 if abs(el) > 0.08 else 0.004), pol(az, el), s)
    drape = lambda dirs, w: a.kelp([surf(pol(az, el), o) for az, el, o in dirs], lambda p: p - MC, w, wave=0.004)
    drape(((0.95, 1.10, 0.004), (0.75, 0.85, 0.004), (0.62, 0.55, 0.004), (0.66, 0.25, 0.006), (0.60, 0.0, 0.026), (0.66, -0.25, 0.012), (0.58, -0.50, 0.008), (0.66, -0.75, 0.012)), 0.034)
    drape(((0.60, 1.15, 0.006), (0.42, 0.80, 0.006), (0.45, 0.45, 0.005), (0.36, 0.15, 0.010), (0.40, -0.02, 0.026), (0.34, -0.22, 0.016)), 0.026)
    drape(((-2.7, 0.95, 0.004), (-2.95, 0.55, 0.004), (-2.85, 0.15, 0.008), (-2.95, 0.0, 0.026), (-2.85, -0.35, 0.010), (-2.95, -0.62, 0.012)), 0.034)
    d = pol(-0.62, 0.42)
    a.star(surf(d, 0.001), d, 0.045)
    return a


# -- the underpants. Both of them are the same cut: front and back, rows from the waistband (t = 0) to the crotch (t = 1), u = -1..1 across
def widths(tab, t):
    return float(np.interp(t, [p[0] for p in tab], [p[1] for p in tab]))


FRONT_W = [(0, .318), (.10, .332), (.24, .348), (.33, .345), (.42, .285), (.55, .212), (.70, .148), (.85, .100), (1, .082)]
BACK_W = [(0, .318), (.10, .332), (.24, .348), (.33, .345), (.45, .305), (.60, .245), (.75, .175), (.88, .115), (1, .082)]
SEAM = 0.33                                                                                        # so far front and back are sewn together
LONG = 0.47                                                                                        # from waistband to crotch


def panel(a, S, tab, nt, nu, way, extra=(), pcx=None):
    """One panel. S(t, u) = point; way(p) = its good side"""
    ts = sorted(set(list(np.linspace(0, 1, nt + 1)) + [SEAM]))
    us = np.linspace(-1, 1, nu + 1)
    pc = pcx or (lambda t, u: (u * widths(tab, t), (1 - t) * LONG, (1 - abs(u)) * widths(tab, t) if t > SEAM - 0.04 else 0.2))
    a.grid([[S(t, u) for u in us] for t in ts], "u_cloth", lambda i, k: pc(ts[i], us[k]), to=way, crease=3.0)


def trim(a, F, B, way_f, way_b, pf, face=False):
    """Waistband, hems, the opening in front with its flap, and the patch"""
    n = 22
    us = [-1 + 2 * k / n for k in range(n)]
    loop = [(F, u, way_f) for u in us] + [(B, -u, way_b) for u in us]
    run = [0.0]
    mid = [S(0.03, u) for S, u, _ in loop]
    for p, q in zip(mid, mid[1:]):
        run.append(run[-1] + (q - p).length)

    def out(S, t, u, w):
        """A point off the cloth"""
        p = S(t, u)
        e = 0.02
        n_ = (S(t + e, u) - S(max(0, t - e), u)).cross(S(t, min(1, u + e)) - S(t, max(-1, u - e)))
        n_ = n_.normalized() if n_.length > 1e-9 else Vector(w(p))
        return p, (n_ if n_.dot(Vector(w(p))) > 0 else -n_)
    rows = []
    for t, o in ((0.012, -0.006), (-0.012, -0.004), (-0.012, 0.004), (0.030, 0.0085), (0.072, 0.0070), (0.078, -0.001)):
        r = []
        for i, (S, u, w) in enumerate(loop):
            p, n_ = out(S, max(0.0, t), u, w)
            up = (S(0, u) - S(0.05, u)).normalized()
            side = max(0.0, abs(u) - 0.94) / 0.06
            r.append(p + n_ * (o + 0.0035 * sin(i * 2.1)) + up * (-min(0.0, t) * LONG + 0.0028 * sin(i * 1.7)) + (S(t if t > 0 else 0, u) - S(max(t, 0), 0)).normalized() * 0.004 * side)
        rows.append(r)
    with a.fine(1.25):
        a.grid(rows, "u_band", lambda i, k: (run[k], (-0.1, 0.0, 0.05, 0.45, 0.98, 1.05)[i], 0), loop=True, crease=1.2)
    hem = [t for t in np.linspace(SEAM, 1, 13)]
    for s in (-1, 1):
        pts = [F(t, s) for t in hem] + [B(t, s) for t in hem[::-1][1:-1]]
        a.tube(pts, 0.0062 if not face else 0.0085, "u_hem", segs=4, closed=True)
    # the opening: a flap that runs from the band down and to the side, as on every pair
    path = [(0.075 + 0.62 * f, 0.10 - 0.02 * f - 0.42 * max(0, f - 0.45) ** 1.5) for f in np.linspace(0, 1, 9)]
    rows = []
    for t, y in path:
        w = widths(FRONT_W, t)
        r = []
        for dy, o in ((-0.034, -0.0015), (-0.031, 0.0060), (0.0, 0.0085), (0.031, 0.0060), (0.034, -0.0015)):
            p, n_ = out(F, t, (y + dy) / w * (1.0 if not face else 0.9), way_f)
            r.append(p + n_ * o)
        rows.append(r)
    a.grid(rows, "u_hem", lambda i, k: (0.05 * i, (-1, -0.9, 0, 0.9, 1)[k] * 0.02, 0), to=way_f, crease=1.2)
    # the patch
    t0, y0, h = pf
    rows = []
    for i in range(6):
        r = []
        for k in range(6):
            x, y = i / 2.5 - 1, k / 2.5 - 1
            t = t0 + (x * 0.98 + y * 0.16) * h / LONG
            p, n_ = out(F, t, (y0 + (y * 0.98 - x * 0.16) * h * 1.1) / widths(FRONT_W, t), way_f)
            r.append(p + n_ * ((0.0080 if max(abs(x), abs(y)) < 0.99 else 0.0050 + 0.0025 * ((i + k) % 2)) + 0.0045))
        rows.append(r)
    with a.fine(1.3):
        a.grid(rows, "u_patch", lambda i, k: (i / 2.5 - 1, k / 2.5 - 1, 0), to=way_f, crease=2.0)
    return out


def crab(a, M, s=1.0):
    """Small and cross. M: its place, x forward, z up"""
    old, a.spin = a.spin, (a.spin or Matrix()) @ M @ Matrix.Scale(s, 4)
    with a.fine(1.4):
        a.sphere(0.034, (0, 0, 0.022), "c_crab", scale=(0.80, 1.15, 0.52), u=12, v=7)
        for q in (-1, 1):
            a.tube([(0.018, 0.012 * q, 0.034), (0.024, 0.014 * q, 0.054)], 0.0026, "c_crab", segs=4)
            a.sphere(0.0068, (0.025, 0.0145 * q, 0.058), "c_eye", u=7, v=5)
            for k in range(3):
                x = 0.010 - 0.013 * k
                a.tube([(x, 0.034 * q, 0.020), (x * 1.6, 0.052 * q, 0.030), (x * 2.2, 0.068 * q, 0.001)], 0.0030, "c_crab", segs=3)
            a.tube([(0.018, 0.030 * q, 0.022), (0.036, 0.046 * q, 0.028), (0.052, 0.042 * q, 0.044)], 0.0046, "c_crab", segs=5)
            c = Vector((0.058, 0.040 * q, 0.054))                                                  # claws up
            a.sphere(0.0145, c, "c_crab", scale=(0.9, 0.62, 1.1), u=8, v=6)
            for w in (-1, 1):
                a.lathe([(0.0068, 0.0), (0.0050, 0.012), (0, 0.022)], c + Vector((0.006 * w, 0, 0.008)), "c_crab", Rot(0.45 * w, 4, "Y") @ Rot(-0.25 * w * w * q, 4, "X"), segs=5)
    a.spin = old


HEAD_R = None


def head_radius():
    """r(direction) of a cloth pulled over the head of SK_Av_Body: mostly its hull (nose and chin hold the cloth up), a little of its hollows"""
    global HEAD_R
    if HEAD_R is None:
        old = set(bpy.data.objects)
        bpy.ops.import_scene.fbx(filepath=os.path.join(BODY, "SK_Av_Body.fbx"))
        new = [o for o in bpy.data.objects if o not in old]
        me = next(o for o in new if o.type == "MESH").data
        c = Vector(WORN["UndiesFace"])
        P = [Vector((-(v.co.y - c.y), v.co.x - c.x, v.co.z - c.z)) for v in me.vertices]
        near = [p for p in P if p.z > -0.30 and abs(p.y) < 0.243 and p.length < 0.36]
        skin = BVHTree.FromPolygons(P, [list(f.vertices) for f in me.polygons])
        bm = bmesh.new()
        for p in near:
            bm.verts.new(p)
        res = bmesh.ops.convex_hull(bm, input=bm.verts[:])
        bmesh.ops.delete(bm, geom=[e for e in res["geom_interior"] if isinstance(e, bmesh.types.BMVert)], context="VERTS")
        bmesh.ops.triangulate(bm, faces=bm.faces[:])
        hull = BVHTree.FromBMesh(bm)
        for o in new:
            bpy.data.objects.remove(o)

        def r(d):
            d = d.normalized()
            h = hull.ray_cast(Vector(), d)[3] or 0.24
            s = skin.ray_cast(d * 0.42, -d)[3]
            s = 0.42 - s if s else h
            return max(0.72 * h + 0.28 * min(s, h), min(s, h) + 0.004) + 0.009
        HEAD_R = r
    return HEAD_R


def Undies():
    r = head_radius()                                                                              # before anything is built: the import would come between
    a = Junk("Undies", 5)
    # lying: the waistband towards +x, the front up
    seam = lambda t, u: max(0.0, 1 - max(0.0, t - SEAM) / 0.10) * abs(u) ** 6

    def F(t, u):
        y, x = u * widths(FRONT_W, t), LONG * (0.53 - t) + 0.012 * sin(u * 5 + 1)
        k = 1 - abs(u) ** 2.4
        z = 0.020 + 0.034 * k * (0.5 + 0.5 * sin(PI * min(1, t * 1.15 + 0.12))) + 0.010 * (t > SEAM) * abs(u)
        z += 0.0085 * sin((abs(y) * 2.2 + (1 - t) * 0.30) * 52) * k * min(1, 3 * (1 - t)) * min(1, t * 5) + 0.006 * sin(y * 46 + 1.0) * math.exp(-t * 5) + 0.012 * noise.noise(Vector((x * 9, y * 9, 1.3)))
        z = z * (1 - seam(t, u)) + 0.012 * seam(t, u)
        return Vector((x, y, z * (1 - 0.35 * max(0, t - 0.85) / 0.15) + 0.004))

    def B(t, u):
        p = F(t, u)
        y, x = u * widths(BACK_W, t), LONG * (0.53 - t) + 0.012 * sin(u * 5 + 1)
        z = 0.005 + 0.004 * (1 + noise.noise(Vector((x * 8, y * 8, 7.7)))) + 0.007 * abs(sin(y * 21)) * (1 - t) * (1 - abs(u))
        q = max(seam(t, u), max(0.0, t - 0.90) / 0.10)
        return Vector((x, y, z * (1 - q) + p.z * q))
    up, down = (lambda p: UP), (lambda p: -UP)
    panel(a, F, FRONT_W, 17, 20, up)
    with a.fine(0.7):
        panel(a, B, BACK_W, 9, 14, down)
    out = trim(a, F, B, up, down, (0.52, -0.105, 0.046))
    p, n = out(F, 0.24, 0.62, up)
    crab(a, T(p + n * 0.001) @ frame_up(n, Vector((-0.45, -1.0, 0))), 1.25)
    a.kelp([F(t, u) + Vector((0, 0, 0.006 + o)) for t, u, o in ((0.03, -0.80, 0.006), (0.13, -0.66, 0.009), (0.24, -0.64, 0.007), (0.35, -0.74, 0.007), (0.44, -0.80, 0.006), (0.52, -0.70, 0.004))], up, 0.036, wave=0.004, fine=4)

    # pulled over a head: the band round the chin and the neck, the crotch on the skull, ears and hair come out where the legs should
    def ball(az, el):
        return Vector((cos(el) * cos(az), cos(el) * sin(az), sin(el)))
    D = math.radians
    edge_f = [(0, 98, -44), (.16, 97, -36), (SEAM, 94, -29), (.42, 77, -17), (.55, 64, 6), (.70, 61, 30), (.85, 68, 50), (1, 90, 64)]
    edge_b = [(0, 98, -44), (.16, 97, -36), (SEAM, 94, -29), (.42, 118, -19), (.55, 134, 4), (.70, 139, 28), (.85, 126, 50), (1, 90, 64)]
    mid_f = [(0, -51), (SEAM, -20), (.70, 38), (1, 90)]
    mid_b = [(0, -40), (SEAM, -14), (.70, 42), (1, 90)]

    def shell(edge, mid, back):
        def S(t, u):
            c = D(widths(mid, t))
            m = ball(PI if back else 0.0, c)
            az, el = D(float(np.interp(t, [e[0] for e in edge], [e[1] for e in edge]))), D(float(np.interp(t, [e[0] for e in edge], [e[2] for e in edge])))
            e = ball(math.copysign(az, u) if u else az, el)
            g = m.angle(e)
            d = (m * sin(g * (1 - abs(u))) + e * sin(g * abs(u))) / sin(g) if g > 1e-4 else m
            fold = 0.0055 * sin(16 * d.y + 9 * d.z * (1 if d.y > 0 else -1) + 2) * sin(PI * min(1, t * 1.2)) + 0.004 * noise.noise(d * 7) * (1 - 0.5 * back)
            return d * (r(d) + max(-0.004, fold) + 0.004 * back)
        return S
    F2, B2 = shell(edge_f, mid_f, False), shell(edge_b, mid_b, True)
    away = lambda p: p
    at = (2.0, 0, 0)

    def pc(tab, back):
        def f(t, u):
            return (u * widths(tab, t) * 1.0, (1 - t) * LONG * 1.15, (1 - abs(u)) * widths(tab, t) * 1.1 if t > SEAM - 0.04 else 0.2)
        return f
    with a.part(1, "UndiesFace", at), a.fine(0.85):
        panel(a, F2, FRONT_W, 17, 20, away, pcx=pc(FRONT_W, 0))
        with a.fine(0.6):
            panel(a, B2, BACK_W, 11, 14, away, pcx=pc(BACK_W, 1))
        trim(a, F2, B2, away, away, (0.56, -0.150, 0.040), face=True)
        a.kelp([F2(t, u) * (1.02 + o) for t, u, o in ((0.98, 0.5, 0.01), (0.86, 0.34, 0.01), (0.74, 0.50, 0.01), (0.60, 0.40, 0.01), (0.48, 0.52, 0.01), (0.40, 0.46, 0.02))], away, 0.036, wave=0.004)
    return a


def frame_up(n, x):
    """A turn with z along n and x as near to x as it can"""
    z = Vector(n).normalized()
    y = z.cross(Vector(x)).normalized()
    return Matrix((y.cross(z), y, z)).transposed().to_4x4()


def Sock():
    """x 1.5; lies on its side, the toes towards +x"""
    a = Junk("Sock", 9)
    #        along, across, half width in the plane, half height
    path = [(-.235, .200, .070, .036), (-.224, .150, .069, .033), (-.212, .100, .067, .031), (-.198, .055, .066, .032), (-.176, .010, .073, .036), (-.136, -.028, .082, .038), (-.080, -.046, .076, .036), (-.020, -.050, .070, .034),
            (.045, -.045, .069, .034), (.110, -.034, .072, .037), (.165, -.022, .074, .038), (.205, -.012, .066, .035), (.234, -.005, .046, .026), (.250, -.001, .020, .012)]
    C = [Vector(p) for p in _curve([(x, y, 0) for x, y, _, _ in path], 3)]
    W, H = (np.interp(np.arange(len(C)) / 3, range(len(path)), [p[i] for p in path]) for i in (2, 3))
    n = 16
    run, rows = [0.0], []
    for i, c in enumerate(C):
        run.append(run[-1] + (c - C[i - 1]).length if i else 0.0)
        d = (C[min(i + 1, len(C) - 1)] - C[max(i - 1, 0)]).normalized()
        s = Vector((-d.y, d.x, 0))
        r = []
        for k in range(n):
            g = 2 * PI * k / n
            wr = 0.011 * sin(run[-1] * 62 + 1.5 * cos(g) + (2 if sin(g) > 0 else 0)) * math.exp(-((run[-1] - 0.20) / 0.10) ** 2) + 0.006 * noise.noise(Vector((c.x * 11, c.y * 11 + cos(g), sin(g) * 1.5)))      # wrinkles at the ankle
            w, h = W[i] + wr, H[i] + wr * 1.3
            y, z = math.copysign(abs(cos(g)) ** 0.85, cos(g)) * w, math.copysign(abs(sin(g)) ** 0.9, sin(g)) * h
            r.append(c + s * y + Vector((0, 0, max(z + 0.040, 0.0035 + 0.002 * abs(cos(g))))))
        rows.append(r)
    run = run[1:]
    ang = [2 * PI * k / n for k in range(n)]
    hole_c = Vector((0.222, 0.026, 0.056))                                                         # the big toe looked out here
    keep = lambda p: (p - hole_c).length > 0.036
    # the skin, with the hole left out
    t = bmesh.new()
    t.faces.layers.int.new("sharp")
    co, V = {}, []
    for i, r in enumerate(rows):
        V.append([t.verts.new(p) for p in r])
        for k, v in enumerate(V[-1]):
            co[v] = (run[i], ang[k], 0.0)
    last = t.verts.new(C[-1] + Vector((0.006, 0.002, 0.036)))
    co[last] = (run[-1] + 0.01, 0.0, 0.0)
    for A, Bq in zip(V, V[1:]):
        for k in range(n):
            q = (A[k], A[(k + 1) % n], Bq[(k + 1) % n], Bq[k])
            if any(keep(v.co) for v in q):
                t.faces.new(q).smooth = True
    for k in range(n):
        q = (V[-1][k], V[-1][(k + 1) % n], last)
        if any(keep(v.co) for v in q):
            t.faces.new(q).smooth = True
    for v in t.verts:                                                                              # the rim of the hole becomes round
        if not keep(v.co):
            v.co = hole_c + (v.co - hole_c).normalized() * 0.036
    t.normal_update()
    if t.faces[:][0].normal.dot(t.faces[:][0].calc_center_median() - C[0] - Vector((0, 0, 0.04))) < 0:
        for f in t.faces:
            f.normal_flip()
    rim = [e for e in t.edges if len(e.link_faces) == 1 and all((v.co - hole_c).length < 0.045 for v in e.verts)]
    ring, todo = [], {}
    for e in rim:
        for v in e.verts:
            todo.setdefault(v, []).append(e.other_vert(v))
    if todo:
        v = next(iter(todo))
        while v is not None:
            ring.append(v.co.copy())
            nxt = [w for w in todo.pop(v) if w in todo]
            v = nxt[0] if nxt else None
    with exact(a):
        a.add(t, "k_sock", pc=lambda v: co[v])
    if len(ring) > 3:
        a.tube(ring, 0.0052, "k_sock", segs=5, closed=True)
        away = (hole_c - Vector((0.17, -0.01, 0.036))).normalized()
        for i, p in enumerate(ring * 2):                                                           # torn threads
            if i % 2 == 0:
                q = (p - hole_c).normalized()
                a.tube([p, p - q * a.rng.uniform(0.010, 0.020) + away * 0.006, p - q * a.rng.uniform(0.016, 0.026) + away * a.rng.uniform(0.004, 0.022)], 0.0018, "k_sock", segs=3)
    a.sphere(0.047, hole_c + Vector((-0.026, -0.022, -0.018)), "k_inside", scale=(1, 1, 0.62), u=10, v=7)
    # cuff: turned in at the mouth, dark further inside
    d0 = (C[1] - C[0]).normalized()
    m = sum(rows[0], Vector()) / n
    lip = lambda k_, back, o: [m + (p - m) * k_ - d0 * back + Vector((0, 0, o)) for p in rows[0]]
    a.grid([lip(1.02, -0.004, 0), lip(1.07, 0.006, 0), lip(1.02, 0.014, 0), lip(0.90, 0.010, 0), lip(0.84, -0.020, 0)], "k_sock", lambda i, k: (0.012, ang[k], 0), loop=True, crease=2.0)
    a.grid([lip(0.86, -0.012, 0), lip(0.70, -0.055, 0), [m + d0 * 0.060]], "k_inside", lambda i, k: (0.01 * i, 0.01 * k, 0), loop=True, to=lambda p: -d0)
    # a fish bone looks out of it
    b0, b1 = m + d0 * 0.050 + Vector((0.006, 0, -0.004)), m - d0 * 0.120 + Vector((0.045, 0, 0.022))
    ax = (b1 - b0).normalized()
    sd = ax.cross(UP).normalized()
    a.tube([b0, b0.lerp(b1, 0.5) + Vector((0, 0, 0.004)), b1], 0.0042, "k_bone", segs=5)
    for i in range(6):
        p = b0.lerp(b1, 0.28 + 0.115 * i) + Vector((0, 0, 0.004))
        L = 0.036 + 0.010 * sin(i * 0.6)
        for s in (-1, 1):
            a.tube([p, p + sd * s * L * 0.7 - ax * 0.010, p + sd * s * L - ax * 0.026], 0.0024, "k_bone", segs=3)
    hd = T(b1 + ax * 0.030) @ frame_up(UP, ax)
    head = lambda P: np.maximum(smin(ell(P, (-.006, 0, 0), (.040, .032, .019)), ell(P, (.034, 0, -.002), (.026, .017, .013)), 0.012), -ell(P, (.056, 0, -.004), (.020, .030, .0045)))
    old, a.spin = a.spin, hd
    a.cast(head, (0, 0, 0), "k_bone", n=5, stretch=(1.4, 1, 0.7), far=0.12)
    for s in (-1, 1):
        a.sphere(0.0105, (0.004, 0.0145 * s, 0.0125), "c_eye", u=7, v=5, scale=(1, 1, 0.6))
    a.spin = old
    # patch on the foot
    i0 = 26
    rows2 = []
    for i in range(6):
        x = i / 2.5 - 1
        j = i0 + int(round(x * 3.4))
        r = []
        for k in range(6):
            y = k / 2.5 - 1
            g = PI / 2 + (y * 0.98 + x * 0.10) * 0.88
            kk = g / (2 * PI) * n
            f0 = int(kk) % n
            p = rows[j][f0].lerp(rows[j][(f0 + 1) % n], kk % 1)
            r.append(p + Vector((0, 0, 0.0045 + 0.002 * ((i + k) % 2) * (max(abs(x), abs(y)) > 0.9))))
        rows2.append(r)
    a.grid(rows2, "k_patch", lambda i, k: (i / 2.5 - 1, k / 2.5 - 1, 0), to=lambda p: UP, crease=2.0)
    a.kelp([rows[9][4] + Vector((-0.05, 0.03, 0.004)), rows[10][4] + Vector((0, 0, 0.012)), rows[13][3] + Vector((0, 0, 0.014)), rows[15][2] + Vector((0, 0, 0.014)), rows[17][0] + Vector((0, 0.014, 0.004)), rows[18][0] + Vector((0.01, 0.05, -0.030))], lambda p: UP, 0.026, wave=0.003)
    for i, k, s in ((22, 7, 0.012), (24, 7, 0.009), (6, 6, 0.012)):
        p = rows[i][k]
        a.barnacle(p, (p - C[i] - Vector((0, 0, 0.03))).normalized(), s)
    return a


def Dentures():
    """x 3; the axis they open round goes through the origin along y"""
    a = Junk("Dentures", 3)

    def jaw(top, k):
        s = 1 if top else -1
        arch = lambda g, o=0.0: Vector((0.098 * k + (0.265 * k + o) * (math.copysign(abs(cos(g)) ** 0.9, cos(g))), (0.196 * k + o) * math.copysign(abs(sin(g)) ** 0.85, sin(g)), 0))
        out = lambda g: Vector((cos(g) * 0.196, sin(g) * 0.265, 0)).normalized()
        A = math.radians(112)
        n = 12
        gg = np.linspace(-A * 0.95, A * 0.95, 400)                                                 # as far apart along the arch as they are wide
        way = np.concatenate([[0], np.cumsum([(arch(q) - arch(p)).length for p, q in zip(gg, gg[1:])])])
        size = np.array([.052, .052, .050, .048, .054, .066])
        size = np.concatenate([size, size[::-1]])
        size = size * way[-1] / size.sum()
        slots = [float(np.interp(p, way, gg)) for p in np.cumsum(size) - size / 2]
        cuts = [float(np.interp(p, way, gg)) for p in np.concatenate([[0], np.cumsum(size)])]
        # gum: a bean that swells over every root
        rows, N = [], 44
        for i in range(N + 1):
            g = -A + 2 * A * i / N
            w = 0.5 - 0.5 * cos(2 * PI * float(np.interp(g, cuts, range(n + 1))))
            c, q = arch(g), out(g)
            e = 0.45 if i in (0, N) else 0.86 if i in (1, N - 1) else 1.0
            sec = [(-.040, .062), (-.046, .092), (-.026, .122), (.012, .130), (.042, .114), (.047 + .013 * w, .086), (.040 + .012 * w, .050 + .016 * w), (.026, .050), (-.020, .054)]
            mid = Vector((0, 0.088))
            rows.append([c + q * (x * e) + Vector((0, 0, s * (mid.y + (z - mid.y) * e))) for x, z in sec])
        ends = [[sum(rows[0], Vector()) / 9]] + rows + [[sum(rows[-1], Vector()) / 9]]
        a.grid(ends, "d_gum", lambda i, m: (0.02 * i, 0.02 * m, 0), loop=True, crease=2.0)
        # teeth
        for i, g in enumerate(slots):
            m = min(i, n - 1 - i)                                                                  # 0 = the last molar .. 5 = beside the middle
            if not top and i == 5:
                continue                                                                           # one is missing
            deep, tall = [(.050, .060), (.050, .062), (.046, .066), (.040, .078), (.034, .080), (.032, .090)][m]
            wide = size[i] * 0.99
            if not top:
                tall *= 0.90
            turn = Matrix((out(g), UP.cross(out(g)), UP)).transposed().to_4x4()
            lean = Rot((0.17 if top and i == 3 else -0.12 if i == 8 else a.rng.uniform(-0.05, 0.05)), 4, "X")
            base = arch(g, 0.008) + Vector((0, 0, s * 0.066))
            rows, P = [], 10
            for z, wx, wd, o in ((0.012, .74, .80, 0), (-0.018, .96, 1.0, 0.003), (-tall * 0.62, 1.04, .92, 0.002), (-tall * 0.90, .98, .66, 0), (-tall, .80 if m != 3 else .34, .36, -0.002)):
                r = []
                for q in range(P):
                    h = 2 * PI * q / P
                    e = 0.62
                    r.append(base + turn @ lean @ Vector((math.copysign(abs(cos(h)) ** e, cos(h)) * deep / 2 * wd * 1.25 + o, math.copysign(abs(sin(h)) ** e, sin(h)) * wide / 2 * wx, 0)) + Vector((0, 0, s * z)))
                rows.append(r)
            if m < 2:                                                                              # molars have a hollow on top
                tip = [sum(rows[-1], Vector()) / P + Vector((0, 0, s * 0.005))]
            else:
                tip = [sum(rows[-1], Vector()) / P]
            gold = top and i == 4
            lv = (0.0, 0.25, 0.62, 0.90, 1.0, 1.0)
            with a.fine(1.15):
                a.grid(rows + [tip], "d_gold" if gold else "d_tooth", lambda i_, m_: (0.01 * i_, 0.01 * m_, lv[i_]), loop=True, crease=1.5)
        if top:                                                                                    # the plate against the palate, seen from below too
            nu, nv = 10, 7
            for w, sgn in ((0.0, -1), (0.012, 1)):
                G = []
                for j in range(nv + 1):
                    f = j / nv
                    G.append([arch(-A + 2 * A * i / nu) * (1 - f) + Vector((0.10, 0, 0)) * f + Vector((0, 0, 0.082 + w + 0.040 * (1 - (1 - f) ** 2))) for i in range(nu + 1)])
                a.grid(G, "d_gum", lambda i, m: (0.03 * i, 0.03 * m, 0), to=lambda p, sgn=sgn: UP * sgn, crease=2.0)
                edge = [[r[i] for r in G] for i in (0, nu)] if sgn < 0 else edge + [[r[i] for r in G] for i in (0, nu)]
            for i in (0, 1):                                                                       # its back edge
                a.grid([edge[i], edge[i + 2]], "d_gum", lambda i_, m: (0.03 * m, 0.01 * i_, 0), to=lambda p: Vector((-1, 0, 0)))
        # the hinge: brass plates that lie beside each other
        for q in (-1, 1):
            e = arch(A * q) + Vector((0, 0, s * 0.082))
            y = e.y - q * (0.004 if top else 0.016)
            a.strip([Vector((e.x + 0.020, y, e.z)), Vector((0.030, y, s * 0.046)), Vector((0, y, 0)), Vector((-0.012, y, -s * 0.014))], lambda p, q=q: (0, q, 0), 0.030, 0.007, "d_gold")
            if top:
                a.lathe([(0.017, -0.026), (0.017, 0.008), (0.012, 0.013), (0, 0.014)], (0, y, 0), "d_gold", Rot(-q * PI / 2, 4, "X"), segs=9)
        return arch, out, cuts
    with a.part(1, "Dentures_Upper"):
        arch, out, cuts = jaw(True, 1.0)
        g = cuts[5]                                                       # it is still stuck between two teeth
        p, q = arch(g, 0.030), out(g)
        a.kelp([p + Vector((0, 0, 0.030)) + q * 0.004, p + Vector((0.004, 0.004, 0.012)) + q * 0.008, p + Vector((0.004, 0.010, -0.014)) + q * 0.010, p + Vector((0, 0.004, -0.040)) + q * 0.016, p + Vector((0, 0.014, -0.066)) + q * 0.012], lambda p_: q, 0.020, wave=0.002)
        g = -0.95
        a.barnacle(arch(g, 0.056) + Vector((0, 0, 0.094)), out(g) + Vector((0, 0, 0.5)), 0.020)
        a.barnacle(arch(g + 0.12, 0.050) + Vector((0, 0, 0.112)), out(g) + Vector((0, 0, 0.9)), 0.013)
    with a.part(2, "Dentures_Lower", (0, 0, -0.7)):
        jaw(False, 0.955)
    return a


def Helmet():
    """1 : 1 round the head of SK_Av_Body: 47 cm wide without its ears"""
    a = Junk("Helmet", 21)
    R0, WALL, CUT = 0.334, 0.013, -0.252
    dent = [(Vector(d).normalized(), r, k) for d, r, k in (((0.35, 0.62, 0.72), 0.36, 0.018), ((-0.7, -0.6, 0.35), 0.40, 0.020), ((-0.5, 0.75, -0.2), 0.30, 0.010))]

    def rad(d, inner=False):
        r = R0 * (1 + 0.035 * d.y * d.y) + 0.0015 * noise.noise(d * 4)
        for c, w, k in dent:
            q = max(0.0, 1 - (d.angle(c) / w) ** 2)
            r -= k * q * q * (0.55 if inner else 1.0)
        return r - (WALL if inner else 0)
    surf = lambda d, o=0.0: Vector(d).normalized() * (rad(Vector(d).normalized()) + o)
    WIN, WZ = 0.145, 0.0                                                                           # half width of the front window
    g0 = math.asin(WIN / R0)
    tilt = Rot(math.radians(8), 3, "Y")                                                            # the window looks a little down, where the face is

    def skin(nu, nv, inner, mat):
        t = bmesh.new()
        t.faces.layers.int.new("sharp")
        rows = []
        for j in range(nv + 1):
            g = g0 + (PI - g0) * j / nv
            r = [tilt @ Vector((cos(g), sin(g) * cos(2 * PI * k / nu), sin(g) * sin(2 * PI * k / nu))) for k in range(nu)] if j < nv else [tilt @ Vector((-1, 0, 0))]
            rows.append([t.verts.new(d.normalized() * rad(d.normalized(), inner)) for d in r])
        for A, B in zip(rows, rows[1:]):
            for k in range(nu):
                q = list(dict.fromkeys((A[k], A[(k + 1) % nu], B[(k + 1) % nu % len(B)], B[k % len(B)])))
                t.faces.new(q).smooth = True
        bmesh.ops.bisect_plane(t, geom=t.verts[:] + t.edges[:] + t.faces[:], plane_co=(0, 0, CUT), plane_no=(0, 0, -1), clear_outer=True)
        bmesh.ops.triangulate(t, faces=[f for f in t.faces if len(f.verts) > 4])
        t.normal_update()
        for f in t.faces:
            if (f.normal.dot(f.calc_center_median()) < 0) != inner:
                f.normal_flip()
        with exact(a):
            a.add(t, mat)
    skin(34, 13, False, "h_copper")
    with a.fine(0.5):
        skin(18, 7, True, "h_inner")
    X = UP.rotation_difference(Vector((1, 0, 0))).to_matrix().to_4x4()
    ti = tilt.to_4x4()
    x0 = R0 * cos(g0)
    with hard(a, 0.55):
        # the front window's frame
        a.lathe([(WIN - 0.010, -0.020), (WIN - 0.012, 0.028), (WIN - 0.004, 0.036), (WIN + 0.009, 0.035), (WIN + 0.013, 0.026), (WIN + 0.039, 0.021), (WIN + 0.041, -0.018)], tilt @ Vector((x0, 0, 0)), "h_brass", ti @ X, segs=30)
        # the neck: a ring, a flat collar with bolts
        a.lathe([(0.196, CUT + 0.016), (0.226, CUT + 0.018), (0.232, CUT + 0.004), (0.236, CUT - 0.022), (0.292, CUT - 0.034), (0.293, CUT - 0.052), (0.200, CUT - 0.050), (0.196, CUT + 0.016)], (0, 0, 0), "h_brass", segs=30)
    ring = lambda r, x, n, f0=0.0: [(tilt @ Vector((x0 + x, r * cos(2 * PI * (k + f0) / n), r * sin(2 * PI * (k + f0) / n))), tilt @ Vector((1, 0, 0))) for k in range(n)]
    a.bolts([b for k, b in enumerate(ring(WIN + 0.025, 0.024, 12, 0.5)) if k != 4], "h_brass", 0.0105)      # one is lost
    for k in range(8):                                                                             # wing nuts
        g = 2 * PI * (k + 0.5) / 8
        p = Vector((0.262 * cos(g), 0.262 * sin(g), CUT - 0.029))
        with hard(a, 0.6):
            a.lathe([(0.015, 0.0), (0.013, 0.011), (0.007, 0.013), (0, 0.026)], p, "h_brass", segs=6)
        a.box((0.046, 0.007, 0.015), p + Vector((0, 0, 0.019)), "h_brass", (0, 0, g + 0.5 * a.rng.uniform(-1, 1)), bevel=0.0)
    # broken glass in the frame
    rng, g = a.rng, 0.35
    for i, (span, deep) in enumerate(((0.62, 0.40), (0.45, 0.25), (0.70, 0.52), (0.40, 0.20), (0.34, 0.30), (0.58, 0.36), (0.42, 0.18))):
        e = [tilt @ Vector((x0 + 0.010, (WIN - 0.006) * cos(q), (WIN - 0.006) * sin(q))) for q in (g, g + span / 2, g + span)]
        q = g + span * rng.uniform(0.25, 0.75)
        tip = tilt @ Vector((x0 + 0.010, WIN * (1 - deep) * cos(q), WIN * (1 - deep) * sin(q)))
        nx = tilt @ Vector((0.0028, 0, 0))
        a.loft([[p + nx * s for p in (e[0], e[1], e[2], tip)] for s in (-1, 1)], "h_shard", angle=0.4)
        g += span + rng.uniform(0.0, 0.62)
    # the two side windows with their grilles
    for s in (-1, 1):
        d = Vector((0.26, s, 0.06)).normalized()
        q = UP.rotation_difference(d).to_matrix().to_4x4() @ Rot(0.5, 4, "Z")
        c = surf(d, -0.022)
        with hard(a, 0.55):
            a.lathe([(0.098, 0.0), (0.098, 0.024), (0.092, 0.029), (0.077, 0.030), (0.074, 0.042), (0.064, 0.041), (0.064, 0.024)], c, "h_brass", q, segs=18)
        a.lathe([(0.066, 0.026), (0, 0.034)], c, "h_glass", q, segs=14)
        for u in (-0.024, 0.024):
            L = math.sqrt(0.070 ** 2 - u * u)
            for m in (((u, -L, 0.040), (u, 0, 0.047), (u, L, 0.040)), ((-L, u, 0.040), (0, u, 0.050), (L, u, 0.040))):
                a.tube([c + (q @ Vector(p)) for p in m], 0.0046, "h_brass", segs=4)
        a.bolts([(c + (q @ Vector((0.0865 * cos(g), 0.0865 * sin(g), 0.029))), d) for g in (2 * PI * k / 6 for k in range(6))], "h_brass", 0.0075)
    # riveted band over the crown, the eye it hangs on
    band = [tilt @ Vector((cos(g), 0, sin(g))) for g in np.linspace(math.radians(32), math.radians(196), 13)]
    a.strip([surf(d, -0.001) for d in band], lambda p: p, 0.040, 0.006, "h_brass")
    for d in band[1:-1:2]:
        for y in (-0.012, 0.012):
            p = surf(d, 0.005) + Vector((0, y, 0))
            a.lathe([(0.0058, -0.002), (0, 0.0044)], p, "h_copper", UP.rotation_difference(d).to_matrix().to_4x4(), segs=6)
    top = surf(UP, 0.004)
    with hard(a, 0.6):
        a.lathe([(0.030, -0.004), (0.030, 0.006), (0.018, 0.012), (0.014, 0.020), (0, 0.021)], top, "h_brass", segs=12)
    a.tube([top + Vector((0, 0.021 * cos(g), 0.034 + 0.021 * sin(g))) for g in (2 * PI * k / 10 for k in range(10))], 0.0066, "h_brass", segs=5, closed=True)
    # behind: the elbow the air came through, cut hose
    d = Vector((-0.80, 0.42, 0.34)).normalized()
    c, q = surf(d, -0.006), UP.rotation_difference(d).to_matrix().to_4x4()
    with hard(a, 0.6):
        a.lathe([(0.036, 0.0), (0.036, 0.012), (0.026, 0.016), (0.022, 0.034)], c, "h_brass", q, segs=12)
    e = c + d * 0.030
    P = [e, e + d * 0.026, e + d * 0.044 + Vector((-0.010, 0, -0.016)), e + d * 0.052 + Vector((-0.014, 0, -0.052)), e + d * 0.048 + Vector((-0.012, 0.004, -0.096))]
    a.tube(P[:4], 0.0205, "h_brass", segs=9)
    a.tube([P[3], P[3].lerp(P[4], 0.35)], 0.0275, "h_brass", segs=6)
    a.tube([P[3].lerp(P[4], 0.3), P[4], P[4] + Vector((-0.008, 0.012, -0.030))], 0.0215, "tk_rubber", segs=8)
    # life
    for x, y, z, s in ((0.55, -0.62, 0.50, 0.026), (0.46, -0.72, 0.44, 0.018), (0.62, -0.60, 0.34, 0.015), (0.44, -0.58, 0.62, 0.014), (0.36, -0.70, 0.60, 0.020), (-0.4, -0.5, -0.55, 0.024), (-0.55, -0.4, -0.55, 0.016), (-0.30, -0.65, -0.48, 0.015),
                      (0.52, 0.55, -0.50, 0.024), (0.42, 0.68, -0.50, 0.016), (0.60, 0.45, -0.58, 0.013), (-0.5, 0.2, 0.85, 0.020), (-0.62, 0.26, 0.70, 0.013)):
        d = Vector((x, y, z)).normalized()
        a.barnacle(surf(d, -0.003), d, s)
    drape = lambda dirs, w: a.kelp([surf(d, o) for *d, o in dirs], lambda p: p, w, wave=0.005)
    drape(((0.05, 0.42, 0.92, 0.006), (0.30, 0.52, 0.80, 0.006), (0.52, 0.60, 0.58, 0.006), (0.66, 0.60, 0.36, 0.030), (0.72, 0.60, 0.10, 0.036), (0.74, 0.60, -0.18, 0.034), (0.70, 0.56, -0.42, 0.036)), 0.046)
    drape(((-0.10, 0.30, 0.95, 0.007), (0.02, 0.60, 0.78, 0.007), (0.02, 0.80, 0.56, 0.010), (-0.08, 0.90, 0.36, 0.030), (-0.14, 0.95, 0.10, 0.034), (-0.10, 0.92, -0.20, 0.030)), 0.040)
    drape(((-0.55, -0.20, 0.80, 0.006), (-0.75, -0.32, 0.55, 0.006), (-0.85, -0.28, 0.25, 0.006), (-0.88, -0.36, -0.05, 0.010), (-0.84, -0.30, -0.35, 0.010)), 0.044)
    d = Vector((-0.15, -0.72, 0.66)).normalized()
    a.star(surf(d, 0.002), d, 0.062)
    return a


def Ring():
    """1 : 1; the waist of the loosest tops is 64 x 54 cm"""
    a = Junk("Ring", 13)
    IX, IY, r0, SEG = 0.288, 0.328, 0.080, 16
    seg = lambda g: (g / (2 * PI) * SEG) % SEG
    flat = lambda g: math.exp(-(((g - 2.35 + PI) % (2 * PI) - PI) / 0.34) ** 2)                    # here it has lost air

    def S(g, h, o=0.0):
        f = abs((seg(g) + 0.5) % 1 - 0.5)                                                          # 0 at a seam
        r = r0 * (1 - 0.105 * math.exp(-(f / 0.15) ** 2)) + 0.0025 * sin(5 * g + 2 * h) + o
        k = flat(g)
        c = Vector(((IX + r0) * cos(g), (IY + r0) * sin(g), 0))
        n = Vector((cos(g) / (IX + r0), sin(g) / (IY + r0), 0)).normalized()
        return c + n * r * cos(h) * (1 + 0.10 * k) + Vector((0, 0, r * sin(h) * (1 - 0.34 * k) - 0.022 * k + 0.006 * k * sin(9 * h + 14 * g)))
    nu, nv = SEG * 3, 10
    t = bmesh.new()
    V = [[t.verts.new(S(2 * PI * i / nu, 2 * PI * k / nv)) for k in range(nv)] for i in range(nu)]
    for i in range(nu):
        for k in range(nv):
            t.faces.new((V[i][k], V[(i + 1) % nu][k], V[(i + 1) % nu][(k + 1) % nv], V[i][(k + 1) % nv])).smooth = True
    with exact(a):
        a.add(t, "r_vinyl", pc=lambda v: v.co)
    # tape: a cross over the leak and a strip further back
    n_ = lambda p: (p - Vector((p.x * (IX + r0) / max(1e-6, math.hypot(p.x, p.y)), p.y * (IY + r0) / max(1e-6, math.hypot(p.x, p.y)), 0)))
    for (g0, h0), (g1, h1) in (((2.10, 0.10), (2.62, 1.45)), ((2.62, 0.05), (2.12, 1.40)), ((-1.62, 0.2), (-1.50, 2.6))):
        a.strip([S(g0 + (g1 - g0) * f, h0 + (h1 - h0) * f, 0.0018) for f in np.linspace(0, 1, 6)], n_, 0.044, 0.0020, "r_tape")
    # valve
    p = S(-2.2, 1.25)
    d = (p - S(-2.2, 1.25, -0.04)).normalized()
    with hard(a, 0.6):
        a.lathe([(0.019, -0.003), (0.019, 0.004), (0.009, 0.006), (0.0085, 0.022), (0.0125, 0.024), (0.011, 0.034), (0, 0.035)], p, "r_beak", UP.rotation_difference(d).to_matrix().to_4x4(), segs=8)
    # the duck. Its head hangs to one side, it has lost air too
    M = T((IX + r0 - 0.012, 0, 0.040)) @ Rot(-0.17, 4, "X") @ Rot(0.10, 4, "Y")
    old, a.spin = a.spin, M

    def head(P):
        d = cap(P, (0, 0, 0.0), (0.020, 0, 0.115), 0.066, 0.060)
        d = smin(d, ell(P, (0.020, 0, 0.205), (0.112, 0.104, 0.098)), 0.045)
        for y in (-1, 1):
            d = smin(d, ell(P, (0.070, 0.056 * y, 0.180), (0.050, 0.046, 0.044)), 0.025)           # cheeks
        for x1, z1, y in ((-0.035, 0.352, 0.0), (0.012, 0.345, 0.020), (-0.072, 0.325, -0.016)):   # a tuft
            d = smin(d, cap(P, (0.0, 0, 0.285), (x1, y, z1), 0.022, 0.008), 0.018)
        d = -smin(-d, ell(P, (-0.060, -0.075, 0.275), (0.052, 0.050, 0.040)), 0.03)                # a dent
        return d
    a.cast(head, (0.010, 0, 0.165), "r_duck", n=7, stretch=(1, 1, 1.25), far=0.36)

    def beak(P):
        u = smin(ell(P, (0.130, 0, 0.196), (0.066, 0.062, 0.018)), ell(P, (0.180, 0, 0.206), (0.030, 0.052, 0.013)), 0.02)
        return smin(u, ell(P, (0.118, 0, 0.214), (0.034, 0.030, 0.020)), 0.02)
    a.cast(beak, (0.140, 0, 0.196), "r_beak", n=4, stretch=(1, 1, 0.5), far=0.2)
    a.cast(lambda P: ell(P, (0.122, 0, 0.158), (0.052, 0.046, 0.013)), (0.122, 0, 0.158), "r_beak", n=3, stretch=(1, 1, 0.4), far=0.2)
    a.grid([[Vector((x, y * w, z + (0 if abs(y) == 1 else 0.004))) for y in (-1, 0, 1)] for x, w, z in ((0.120, 0.018, 0.176), (0.170, 0.020, 0.174), (0.196, 0.018, 0.160), (0.206, 0.008, 0.144))], "b_patch", lambda i, k: (0.02 * i, 0.02 * k, 0), to=lambda p: Vector((0.4, 0, 1)))
    a.grid([[Vector((x, y * w, z - 0.004)) for y in (-1, 0, 1)] for x, w, z in ((0.120, 0.018, 0.176), (0.168, 0.020, 0.172), (0.193, 0.018, 0.157), (0.203, 0.008, 0.143))], "b_patch", lambda i, k: (0.02 * i, 0.02 * k, 0), to=lambda p: Vector((-0.4, 0, -1)))
    for s, k, c in ((1, "l", (0.090, 0.046, 0.262)), (-1, "r", (0.094, -0.044, 0.254))):
        e = 0.040 if s > 0 else 0.033
        with exact(a), a.fine(1.5):
            t = bmesh.new()
            bmesh.ops.create_uvsphere(t, u_segments=11, v_segments=7, radius=1.0)
            bmesh.ops.scale(t, vec=(e, e, e), verts=t.verts)
            a.add(t, "r_eye_" + k, c, smooth=True, pc=lambda v: v.co / e)
    a.spin = old
    # wings and a tail, as flat as such things are
    for s in (-1, 1):
        g = 0.92 * s
        p = S(g, 0.95)
        q = T(p) @ Rot(g, 4, "Z") @ Rot(-0.55, 4, "Y")
        w = lambda P: smin(ell(P, (0, 0, 0.030), (0.024, 0.075, 0.050)), smin(cap(P, (0, 0.03 * s, 0.04), (0.0, 0.105 * s, 0.070), 0.022, 0.012), cap(P, (0, 0.03 * s, 0.03), (0.0, 0.112 * s, 0.038), 0.022, 0.012), 0.012), 0.016)
        a.spin = q
        a.cast(w, (0, 0.02 * s, 0.034), "r_duck", n=3, stretch=(0.5, 1.4, 0.9), far=0.2)
        a.spin = None
    a.spin = T((-(IX + 2 * r0) + 0.02, 0, 0.045))
    a.cast(lambda P: cap(P, (0.02, 0, 0), (-0.050, 0, 0.075), 0.046, 0.012), (0.0, 0, 0.02), "r_duck", n=3, stretch=(1, 0.8, 1), far=0.2)
    a.spin = None
    a.kelp([S(-0.56, 2.7, 0.006), S(-0.60, 1.9, 0.005), S(-0.64, 1.2, 0.005), S(-0.62, 0.5, 0.005), S(-0.58, -0.1, 0.012), S(-0.62, -0.60, 0.034)], n_, 0.042, wave=0.004, fine=4)
    for g, h, s in ((1.42, -0.15, 0.017), (1.50, 0.10, 0.012), (1.36, 0.12, 0.010)):
        p = S(g, h, -0.002)
        a.barnacle(p, n_(p), s)
    return a


def Boot():
    """1 : 1; a left boot that goes over the shoes of the body: foot 35 x 19 cm, trouser leg up to 20 cm thick. Origin = middle of the sole"""
    a = Junk("Boot", 17)
    #  z, back, front, half width, middle y, how square
    tab = [(.018, -.192, .192, .106, 0, 2.6), (.040, -.195, .197, .110, 0, 2.6), (.070, -.194, .196, .110, 0, 2.5), (.095, -.191, .187, .108, -.001, 2.4), (.118, -.187, .168, .103, -.002, 2.3), (.136, -.183, .139, .098, -.004, 2.2), (.151, -.183, .102, .100, -.004, 2.4),
           (.166, -.184, .074, .102, -.005, 2.5), (.185, -.183, .056, .103, -.009, 2.4), (.215, -.178, .049, .103, -.015, 2.1), (.250, -.177, .050, .105, -.019, 2.0), (.300, -.180, .053, .108, -.020, 2.0), (.345, -.182, .056, .111, -.020, 2.0), (.374, -.184, .059, .114, -.020, 2.0)]
    Z = [r[0] for r in tab]

    def S(z, g, o=0.0):
        b, f, w, cy, sq = (float(np.interp(z, Z, [r[i] for r in tab])) for i in range(1, 6))
        cx, ax = (b + f) / 2, (f - b) / 2
        e = 2 / sq
        x = cx + ax * math.copysign(abs(cos(g)) ** e, cos(g))
        foot = min(1, max(0, (0.17 - z) / 0.05))                                                   # below, the outline of a left foot
        ww = w * (1 - foot * (1 - float(np.interp(x, [-.19, -.09, .02, .10, .17, .20], [.99, .985, .99, 1.0, .98, .94]))))
        y = cy + ww * math.copysign(abs(sin(g)) ** e, sin(g)) - foot * 0.010 * max(0, x) / 0.19
        n = Vector((cos(g) / ax, sin(g) / w, 0)).normalized()
        wr = 0.0055 * sin(z * 150 + 1.4 * sin(g * 2)) * math.exp(-((z - 0.190) / 0.035) ** 2) + 0.004 * noise.noise(Vector((x * 8, y * 8, z * 9)))
        lean = 0.10 * max(0, z - 0.2) ** 1.3                                                       # the shaft sags to the outside
        return Vector((x, y + lean * 0.35, z - 0.010 * max(0, z - 0.33) / 0.044 * sin(g * 2 + 0.6))) + n * (o + wr)
    n = 28
    ang = [2 * PI * k / n for k in range(n)]
    zs = [.012, .040, .070, .092, .108, .121, .133, .144, .155, .166, .178, .191, .205, .222, .250, .305, .360]
    a.grid([[S(z, g) for g in ang] for z in zs], "b_rubber", lambda i, k: (zs[i], 0.03 * k, 0), loop=True, to=lambda p: p - Vector((max(-0.09, min(0.08, p.x)), 0, min(p.z, 0.10) - (0.03 if p.z < 0.17 and p.x > 0 else 0))), crease=2.0)
    a.grid([[S(z, g, o) for g in ang] for z, o in ((.357, .0005), (.360, .0070), (.375, .0068), (.379, -.001), (.370, -.010), (.290, -.011))], "b_rubber", lambda i, k: (0.01 * i, 0.03 * k, 0), loop=True, crease=1.3)
    with a.fine(0.5):
        a.grid([[S(z, ang[k], o) for k in range(0, n, 2)] for z, o in ((.292, -.0112), (.205, -.016))] + [[Vector((-0.07, -0.01, 0.12))]], "k_inside", lambda i, k: (0.05 * i, 0.03 * k, 0), loop=True, to=lambda p: Vector((-0.06 - p.x, -p.y, 0.3)), crease=2.0)
    # sole: a welt, a tread that bites, a heel
    tooth = lambda k: 0.006 * (k % 2)
    m = 40
    ga = [2 * PI * k / m for k in range(m)]
    base = lambda g, z, o: Vector((*S(0.03, g, o)[:2], z))
    a.grid([[base(g, 0.032, 0.001) for g in ga], [base(g, 0.029, 0.010) for g in ga], [base(g, 0.019, 0.009) for g in ga],
            [base(g, 0.0125, 0.009 - tooth(k)) for k, g in enumerate(ga)], [base(g, 0.0, 0.004 - tooth(k)) for k, g in enumerate(ga)], [base(g, 0.0, -0.03) for g in ga]], "b_sole", lambda i, k: (0.02 * k, 0.01 * i, 0), loop=True, crease=0.7)
    a.grid([[Vector((x, base(g, 0, -0.03).y * s, 0.0)) for s in (-1, 1)] for x, g in ((-.165, 2.7), (-.10, 2.2), (0, 1.55), (.10, .9), (.165, .45))], "b_sole", lambda i, k: (0.05 * i, 0.05 * k, 0), to=lambda p: -UP)
    # a second skin over the toes and the heel, with a raised edge
    for lo, hi, z1, top in ((-1.25, 1.25, 0.098, lambda f: 0.034 * (1 - f * f)), (PI - 0.95, PI + 0.95, 0.115, lambda f: 0.050 * (1 - f * f))):
        gs = [lo + (hi - lo) * k / 10 for k in range(11)]
        fk = [k / 5 - 1 for k in range(11)]
        a.grid([[S(0.030 + (z1 + top(f) - 0.030) * q, g, o if abs(f) < 0.99 else -0.002) for g, f in zip(gs, fk)] for q, o in ((0, 0.0045), (0.35, 0.0045), (0.68, 0.0045), (0.95, 0.0065), (1.02, -0.002))], "b_rubber", lambda i, k: (0.03 * i, 0.03 * k, 0),
               to=lambda p: p - Vector((max(-0.09, min(0.08, p.x)), 0, 0.03)), crease=0.9)
    # loops to pull it on
    for g in (PI / 2 + 0.1, -PI / 2 - 0.1):
        a.strip([S(0.300, g, 0.001), S(0.340, g, 0.009), S(0.372, g, 0.013) + Vector((0, 0, 0.012)), S(0.372, g, -0.006) + Vector((0, 0, 0.015)), S(0.350, g, -0.016), S(0.318, g, -0.014)], lambda p, g=g: S(0.3, g, 0.1) - S(0.3, g) if (p - S(0.34, g, 0)).dot(S(0.3, g, 0.1) - S(0.3, g)) > 0 else S(0.3, g) - S(0.3, g, 0.1), 0.034, 0.005, "b_sole")
    # patches as on a bicycle's tube
    for z, g, r, mat in ((0.268, 0.75, 0.036, "b_patch"), (0.222, 2.35, 0.030, "b_patch2")):
        R_ = 0.105
        pt = lambda q, k, o: S(z + r * q * sin(2 * PI * k / 14), g + r * q * cos(2 * PI * k / 14) / R_, o)
        a.grid([[pt(0, 0, 0.0055)]] + [[pt(q, k, o) for k in range(14)] for q, o in ((0.62, 0.0060), (0.70, 0.0034), (1.02, -0.001))], mat, lambda i, k: (0.01 * i, 0.01 * k, 0), loop=True, to=lambda p: S(z, g, 0.1) - S(z, g), crease=0.8)
    for s in (-1, 1):                                                                              # and a cross of tape on the instep
        a.strip([S(0.165 + 0.060 * f, -0.55 + s * 0.42 * (f - 0.5) * 2, 0.0035) for f in np.linspace(0, 1, 7)], lambda p: Vector((0.75, -0.42, 0.75)), 0.028, 0.0020, "r_tape")
    # life
    for z, g, s in ((0.075, -0.95, 0.021), (0.062, -1.20, 0.015), (0.098, -1.15, 0.014), (0.088, -0.70, 0.012), (0.325, 2.9, 0.017), (0.300, 3.15, 0.012), (0.345, 3.2, 0.010), (0.070, 2.2, 0.016), (0.052, 2.02, 0.011), (0.112, 0.40, 0.013)):
        p = S(z, g, 0.002 if z > 0.12 else 0.004)
        a.barnacle(p, S(z, g, 0.1) - S(z, g) + Vector((0, 0, 0.06 if z < 0.12 else 0)), s)
    side = lambda g: (lambda p: S(0.25, g, 0.1) - S(0.25, g) + Vector((0, 0, 0.02)))
    a.kelp([S(0.345, 1.25, -0.018), S(0.376, 1.22, -0.004) + Vector((0, 0, 0.010)), S(0.372, 1.20, 0.012) + Vector((0, 0, 0.004)), S(0.325, 1.12, 0.010), S(0.265, 1.22, 0.007), S(0.205, 1.10, 0.012), S(0.150, 1.20, 0.012), S(0.105, 1.08, 0.016)], side(1.2), 0.036, wave=0.004)
    a.kelp([S(0.345, 1.60, -0.018), S(0.376, 1.62, -0.004) + Vector((0, 0, 0.010)), S(0.372, 1.62, 0.012) + Vector((0, 0, 0.004)), S(0.320, 1.72, 0.008), S(0.270, 1.64, 0.007), S(0.225, 1.74, 0.010)], side(1.65), 0.028, wave=0.004)
    a.kelp([S(0.345, -2.2, -0.018), S(0.376, -2.2, -0.004) + Vector((0, 0, 0.010)), S(0.370, -2.2, 0.012), S(0.310, -2.08, 0.008), S(0.245, -2.2, 0.007), S(0.180, -2.1, 0.010)], side(-2.2), 0.034, wave=0.004)
    return a


def StinkFly():
    """x 15; flies towards +x, origin in its middle"""
    a = Junk("StinkFly", 2)
    a.lathe([(0, -0.205), (0.078, -0.120), (0.066, 0.0), (0.0, 0.020)], (0, 0, -0.012), "f_body", Rot(PI / 2 - 0.12, 4, "Y"), segs=6)
    a.lathe([(0, -0.060), (0.066, -0.010), (0.056, 0.060), (0, 0.092)], (0.045, 0, 0.012), "f_body", Rot(PI / 2, 4, "Y"), segs=6)
    for s in (-1, 1):
        a.sphere(0.052, (0.142, 0.040 * s, 0.020), "f_eye", scale=(0.85, 0.9, 1.15), u=5, v=4)
        r = [Vector((0.050, 0.020 * s, 0.062)), Vector((0.010, 0.120 * s, 0.150)), Vector((-0.090, 0.205 * s, 0.170)), Vector((-0.190, 0.170 * s, 0.140)), Vector((-0.120, 0.060 * s, 0.085))]
        for w in (1, -1):
            a.grid([[r[0], r[0]], [r[1], r[4]], [r[2], r[3]]], "f_wing", lambda i, k: (0.05 * i, 0.05 * k, 0), to=lambda p, w=w: UP * w)
        for x in (0.080, 0.030, -0.020):
            p = Vector((x, 0.045 * s, -0.020))
            a.grid([[p + Vector(q) * 0.011 for q in ((1, 0, 0), (-0.5, 0.6, 0.6), (-0.5, -0.6, -0.6))], [Vector((x * 1.5 - 0.02, 0.135 * s, -0.125))]], "c_eye", lambda i, k: (0, 0, 0), loop=True, to=lambda q, p=p: q - p)
    return a


# ---- pictures -------------------------------------------------------------------------------------------------------
def shot(tag, obs, eye, lens=70, size=(900, 900), k=3.7, at=None, r=None):
    pts = [o.matrix_world @ Vector(c) for o in obs for c in o.bound_box]
    lo, hi = (Vector([f(p[i] for p in pts) for i in range(3)]) for f in (min, max))
    mid, r = at or (lo + hi) / 2, r or (hi - lo).length / 2
    big = 1.0 if r > 0.15 else 0.3 / r                                                             # the lights are made for half a metre
    if big > 1:
        for o in obs:
            o.matrix_world = Matrix.Scale(big, 4) @ o.matrix_world
        mid, r = mid * big, r * big
        bpy.context.view_layer.update()
    tk.studio(tag, mid + Vector(eye).normalized() * r * k, mid, size=size, lens=lens, energy=0.62)
    if big > 1:
        for o in obs:
            o.matrix_world = Matrix.Scale(1 / big, 4) @ o.matrix_world


def pictures(name, made):
    """Front and back of each mesh"""
    everything = list(made.values())
    if name == "Dentures" and len(made) == 2:
        lower = made["Dentures_Lower"]
        lower.matrix_world = Rot(0.62, 4, "Y")
        bpy.context.view_layer.update()
        shot(name, everything, (1.0, -0.62, 0.30))
        lower.matrix_world = Matrix()
        bpy.context.view_layer.update()
        shot(name + "_back", everything, (1.0, 0.75, 0.45))
        return
    if name == "Undies" and len(made) == 1:                                                        # a draft: both in one mesh
        o = everything[0]
        shot("Undies", [o], (-0.30, -0.45, 1.0), at=Vector((0, 0, 0.02)), r=0.42)
        shot("UndiesFace", [o], (1.0, -0.55, 0.25), at=Vector((2, 0, 0)), r=0.42)
        shot("UndiesFace_back", [o], (-0.6, 1.0, 0.35), at=Vector((2, 0, 0)), r=0.42)
        return
    for n, o in made.items():
        n = n.replace("SM_Junk_", "")
        for q in everything:
            q.hide_render = q is not o
        bpy.context.view_layer.update()
        top = n in ("Undies", "Sock")
        shot(n, [o], (-0.30, -0.45, 1.0) if n == "Undies" else (0.25, -0.75, 1.0) if top else (1.0, -0.62, 0.45))
        shot(n + "_back", [o], (-0.35, 0.25, -1.0) if n == "Undies" else (0.5, 1.0, 0.8) if top else (-0.75, 1.0, 0.45))


def load(name):
    """A finished model with its sheets"""
    tex = "Dentures" if name.startswith("Dentures") else "Undies" if name.startswith("Undies") else name
    old = set(bpy.data.objects)
    bpy.ops.import_scene.fbx(filepath=os.path.join(OUT, "SM_Junk_%s.fbx" % name))
    o = next(o for o in bpy.data.objects if o not in old and o.type == "MESH")
    m = bpy.data.materials.new(name)
    import character_kit_g50 as K
    K.textured(m, {k: os.path.join(kit.TEX, "T_Junk_%s_%s.png" % (tex, k)) for k in ("BC", "N", "ORM")})
    o.data.materials[0] = m
    return o


def worn():
    """The four worn things on the shared body"""
    import avatar_kit_g161 as av
    bpy.ops.wm.read_factory_settings(use_empty=True)
    bodies = []
    for n, tint in (("Body", ("#FFFFFF", "#FFFFFF", "#6B4423")), ("Top_Jumpsuit", ("#C2601F",) * 2), ("Pants_Jumpsuit", ("#C2601F",) * 2), ("Shoes_WorkBoot", ("#3A3231",) * 2), ("Brows_Straight", ("#3A2519",) * 2), ("Hair_Messy", ("#5A3A22",) * 2)):
        old = set(bpy.data.objects)
        bpy.ops.import_scene.fbx(filepath=os.path.join(BODY, "SK_Av_%s.fbx" % n))
        o = next(o for o in bpy.data.objects if o not in old and o.type == "MESH")
        o.data.materials.clear()
        o.data.materials.append(av._mat("M_" + n, av.tex_of(n), tint))
        for k in (o.data.shape_keys.key_blocks if o.data.shape_keys else ()):                     # the plain shape, eyes open
            k.value = 0.0
        bodies.append(o)
    hair = bodies[-1]
    things = {n: load(n) for n in WORN}
    for n, o in things.items():
        o.matrix_world = T(WORN[n]) @ FACE
    for tag, on, at, r in (("Worn_Undies", ("UndiesFace", "Ring", "Boot"), None, None), ("Worn_Helmet", ("Helmet", "Ring", "Boot"), None, None), ("Worn_Head", ("UndiesFace",), Vector((0.03, 0, 1.46)), 0.42), ("Worn_HeadH", ("Helmet",), Vector((0.03, 0, 1.45)), 0.44)):
        for n, o in things.items():
            o.hide_render = n not in on
        hair.hide_render = "Helmet" in on
        bpy.context.view_layer.update()
        seen = [o for o in bodies if not o.hide_render]
        for s, e in (("", (0.55, -1.0, 0.12)), ("_side", (1.0, 0.18, 0.12))):
            shot(tag + s, seen, e, at=at, r=r, k=4.4 if at else 3.9)


def sheet():
    """One picture of all"""
    names = ["Soap", "Soap_back", "Mine", "Mine_back", "Undies", "Undies_back", "UndiesFace", "UndiesFace_back", "Sock", "Sock_back", "Dentures", "Dentures_back", "Helmet", "Helmet_back", "Ring", "Ring_back", "Boot", "Boot_back", "StinkFly", "StinkFly_back",
             "Worn_Undies", "Worn_Undies_side", "Worn_Helmet", "Worn_Helmet_side", "Worn_Head"]
    tiles, S = [], 450
    for n in names:
        p = os.path.join(LOOK, n + ".png")
        if not os.path.exists(p):
            tiles.append(np.zeros((S, S, 4), np.float32))
            continue
        im = bpy.data.images.load(p)
        x = np.empty(im.size[0] * im.size[1] * 4, np.float32)
        im.pixels.foreach_get(x)
        tiles.append(x.reshape(im.size[1], im.size[0], 4)[::2, ::2])
    rows = [np.concatenate(tiles[i:i + 5], 1) for i in range(0, len(tiles), 5)]
    save(np.concatenate(rows[::-1], 0), os.path.join(LOOK, "_Sheet.png"))


def save(x, path):
    os.makedirs(os.path.dirname(path), exist_ok=True)
    im = bpy.data.images.new("out", x.shape[1], x.shape[0], alpha=True)
    im.alpha_mode = "STRAIGHT"
    im.pixels.foreach_set(np.clip(x, 0, 1).astype(np.float32).ravel())
    im.filepath_raw, im.file_format = path, "PNG"
    im.save()
    print("[G165] picture", path)


# ---- what one sees from inside ----------------------------------------------------------------------------------------
VW, VH = 1920, 1080


def film(name, height, energy):
    """A picture of the scene straight on (the view is height metres high), its background transparent; returns rgba with display colours"""
    sc = bpy.context.scene
    c = bpy.data.objects.new("c", bpy.data.cameras.new("c"))
    sc.collection.objects.link(c)
    c.data.type, c.data.ortho_scale = "ORTHO", height * VW / VH
    c.matrix_world = T((0, 0, 3))
    sc.camera = c
    sc.world = bpy.data.worlds.new("w")
    sc.world.use_nodes = True
    bg = next(n for n in sc.world.node_tree.nodes if n.type == "BACKGROUND")
    bg.inputs[0].default_value, bg.inputs[1].default_value = (0.42, 0.52, 0.58, 1), energy
    sc.render.engine = "CYCLES"
    kit._gpu(sc)
    sc.cycles.samples, sc.cycles.use_denoising = 64, True
    sc.render.film_transparent = True
    sc.view_settings.view_transform = "Standard"
    sc.render.resolution_x, sc.render.resolution_y = VW, VH
    sc.render.image_settings.file_format, sc.render.image_settings.color_mode = "PNG", "RGBA"
    sc.render.filepath = os.path.join(LOOK, name + "_raw.png")
    bpy.ops.render.render(write_still=True)
    im = bpy.data.images.load(sc.render.filepath)
    x = np.empty(VW * VH * 4, np.float32)
    im.pixels.foreach_get(x)
    return x.reshape(VH, VW, 4)[::-1].copy()                                                       # row 0 = top


def lamp(at, power, size, col=(1, 0.9, 0.75)):
    l = bpy.data.objects.new("l", bpy.data.lights.new("l", "AREA"))
    l.data.energy, l.data.size, l.data.color = power, size, col
    bpy.context.scene.collection.objects.link(l)
    l.matrix_world = T(at) @ Vector(at).to_track_quat("Z", "Y").to_matrix().to_4x4()


def shade_noise(scale, seed, octaves=4):
    """Soft noise over the picture, 0..1"""
    rng = np.random.default_rng(seed)
    out, amp = np.zeros((VH, VW), np.float32), 1.0
    for o in range(octaves):
        n = max(2, int(scale * 2 ** o))
        g = rng.random((n + 3, int(n * VW / VH) + 4)).astype(np.float32)
        y, x = np.linspace(0, n, VH), np.linspace(0, n * VW / VH, VW)
        yi, xi = y.astype(int), x.astype(int)
        fy, fx = y - yi, x - xi
        fy, fx = (fy * fy * (3 - 2 * fy))[:, None], (fx * fx * (3 - 2 * fx))[None]
        q = (g[yi][:, xi] * (1 - fx) + g[yi][:, xi + 1] * fx) * (1 - fy) + (g[yi + 1][:, xi] * (1 - fx) + g[yi + 1][:, xi + 1] * fx) * fy
        out += q * amp
        amp *= 0.5
    return (out - out.min()) / (out.max() - out.min())


def proof(x, name):
    """The view over a beach, to judge it"""
    y = np.linspace(0, 1, VH)[:, None, None]
    sky, sea, sand = np.array((0.52, 0.76, 0.92)), np.array((0.10, 0.42, 0.52)), np.array((0.86, 0.76, 0.54))
    b = np.where(y < 0.45, sky + (0.25 * y), np.where(y < 0.62, sea + 0.5 * (y - 0.45), sand - 0.25 * (y - 0.62))) * (0.86 + 0.28 * shade_noise(9, 77))[..., None]
    save(np.dstack([x[..., :3] * x[..., 3:] + b * (1 - x[..., 3:]), np.ones((VH, VW, 1))])[::-1], os.path.join(LOOK, name + ".png"))


def step(a, b, x):
    t = np.clip((x - a) / (b - a), 0, 1)
    return t * t * (3 - 2 * t)


def over(img, rgb, al):
    """Paints rgb with cover al over a straight-alpha picture"""
    al = al[..., None]
    a0 = img[..., 3:]
    a1 = al + a0 * (1 - al)
    img[..., :3] = (np.asarray(rgb, np.float32) * al + img[..., :3] * a0 * (1 - al)) / np.maximum(a1, 1e-5)
    img[..., 3:] = a1


def strokes(lines, wide):
    """Distance (in pixels) to a set of straight pieces ((x, y), (x, y), width factor) -> cover"""
    yy, xx = np.mgrid[0:VH, 0:VW].astype(np.float32)
    out = np.zeros((VH, VW), np.float32)
    for (ax, ay), (bx, by), k in lines:
        pad = 8
        x0, x1, y0, y1 = int(max(0, min(ax, bx) - pad)), int(min(VW, max(ax, bx) + pad)), int(max(0, min(ay, by) - pad)), int(min(VH, max(ay, by) + pad))
        if x0 >= x1 or y0 >= y1:
            continue
        X, Y = xx[y0:y1, x0:x1], yy[y0:y1, x0:x1]
        dx, dy = bx - ax, by - ay
        t = np.clip(((X - ax) * dx + (Y - ay) * dy) / max(1e-6, dx * dx + dy * dy), 0, 1)
        d = np.hypot(X - ax - t * dx, Y - ay - t * dy)
        out[y0:y1, x0:x1] = np.maximum(out[y0:y1, x0:x1], np.clip(wide * k + 0.5 - d, 0, 1))
    return out


def view_helmet():
    """One unit = the height of the screen; the window is 62 % of it"""
    a = Junk("ViewHelmet", 4)
    R = 0.31
    with hard(a, 0.5):
        a.lathe([(R + 0.004, -0.10), (R, -0.06), (R + 0.002, -0.004), (R + 0.012, 0.008), (R + 0.030, 0.010), (R + 0.036, 0.022), (R + 0.092, 0.026), (R + 0.100, 0.016), (R + 0.102, -0.03)], (0, 0, 0), "h_brass", segs=128)
    for k in range(12):
        g = 2 * PI * (k + 0.5) / 12
        p = Vector(((R + 0.064) * cos(g), (R + 0.064) * sin(g), 0.024))
        a.cyl(0.0225, 0.006, p, "h_copper", segs=20, bevel=0.002)
        a.nut(p + Vector((0, 0, 0.002)), (0, 0, 1), "h_brass", r=0.0165)
    # the wall of the helmet round it: a dark hollow with seams and rivets
    n = 72
    wall = lambda r, g: Vector((r * cos(g), r * sin(g), -0.03 + 0.55 * max(0, r - R - 0.09) ** 1.35 + 0.006 * noise.noise(Vector((r * cos(g) * 5, r * sin(g) * 5, 1)))))
    a.grid([[wall(r, 2 * PI * k / n) for k in range(n)] for r in np.linspace(R + 0.08, 1.15, 16)], "h_inner", lambda i, k: (0.1 * i, 0.1 * k, 0), loop=True, to=lambda p: UP, crease=3.0)
    for g in (0.62, 2.45, 3.95, 5.55):
        a.strip([wall(r, g + 0.12 * (r - R)) + Vector((0, 0, 0.001)) for r in np.linspace(R + 0.098, 1.12, 12)], lambda p: UP, 0.050, 0.008, "h_copper")
        for r in np.linspace(R + 0.13, 1.08, 12):
            for s in (-0.016, 0.016):
                p = wall(r, g + 0.12 * (r - R) + s / r) + Vector((0, 0, 0.008))
                a.lathe([(0.0062, 0), (0.0050, 0.0032), (0, 0.0046)], p, "h_brass", segs=8)
    a.done(bake=False)
    lamp((0.5, 0.9, 1.4), 9, 0.5)
    lamp((-0.7, 0.5, 0.9), 3, 0.4, (0.6, 0.85, 1))
    lamp((0.05, 0.1, -1.2), 14, 0.5, (0.7, 0.95, 1.0))                                             # daylight that falls in through the window
    x = film("T_View_Helmet", 1.0, 0.10)
    yy, xx = np.mgrid[0:VH, 0:VW].astype(np.float32)
    r = np.hypot(xx - VW / 2, yy - VH / 2) / VH
    win = 1 - step(R - 0.004, R + 0.002, r)
    x[..., :3] *= (1.0 - 0.94 * step(R + 0.095, R + 0.30, r))[..., None]                           # dark, the brass is all one sees
    x[..., 3] = np.maximum(1 - win, 0)
    # the glass: a little breath at the edge, a crack, drops
    fog = step(R * 0.70, R, r) * win
    over(x, (0.60, 0.72, 0.70), fog * (0.10 + 0.26 * shade_noise(7, 3)))
    rng = np.random.default_rng(12)
    c0 = np.array([VW / 2 + 0.150 * VH, VH / 2 - 0.135 * VH])
    pieces = []
    for g in (0.15, 1.05, 2.0, 2.75, 3.7, 4.6, 5.5):
        p, h, L = c0.copy(), g, rng.uniform(0.10, 0.34) if g != 2.75 else 0.46
        run = 0.0
        while run < L * VH:
            q = p + np.array([cos(h), sin(h)]) * rng.uniform(14, 34)
            k = max(0.35, 1 - run / (L * VH))
            pieces.append((tuple(p), tuple(q), k))
            if rng.random() < 0.20 and run > 30:
                w = h + rng.choice([-0.7, 0.7])
                pieces.append((tuple(q), tuple(q + np.array([cos(w), sin(w)]) * rng.uniform(18, 60)), k * 0.6))
            run += np.linalg.norm(q - p)
            p, h = q, h + rng.uniform(-0.22, 0.22)
    pieces += [(tuple(c0 + 22 * np.array([cos(g), sin(g)])), tuple(c0 + 24 * np.array([cos(g + 0.8), sin(g + 0.8)])), 0.7) for g in np.arange(0, 6.2, 0.9)]
    cr = strokes(pieces, 1.7) * win
    over(x, (0.03, 0.07, 0.08), np.roll(np.roll(cr, 2, 0), 2, 1) * 0.40)
    over(x, (0.92, 1.0, 0.98), cr * 0.80)
    for i in range(58):                                                                            # drops, some of them ran down
        g, q = rng.uniform(0, 2 * PI), R * math.sqrt(rng.uniform(0.10, 0.94))
        cx, cy, s = VW / 2 + q * cos(g) * VH, VH / 2 + q * sin(g) * VH, rng.choice([3.5, 5, 7, 10, 14], p=[.3, .28, .22, .13, .07])
        d = np.hypot((xx - cx), (yy - cy) * np.where(yy < cy, 0.72, 1.0)) / s
        if s >= 10:
            tail = step(1.0, 0.0, np.abs(xx - cx) / (s * 0.34)) * step(cy - s * 11, cy - s * 2, yy) * (yy < cy)
            over(x, (0.80, 0.93, 0.92), tail * 0.16 * win)
        body = 1 - step(0.86, 1.04, d)
        light = step(-1.0, 1.0, (yy - cy) / s)
        over(x, (0.03, 0.08, 0.09), body * (0.44 - 0.30 * light) * win)
        over(x, (0.90, 1.0, 0.98), body * light * 0.34 * win)
        over(x, (1, 1, 1), (1 - step(0.12, 0.30, np.hypot(xx - cx + s * 0.34, yy - cy + s * 0.42) / s)) * 0.9 * win)
    over(x, (0.01, 0.015, 0.015), step(R - 0.030, R, r) * win * 0.55)                               # the shadow of the rim
    save(x[::-1], os.path.join(VIEWS, "T_View_Helmet.png"))
    proof(x, "T_View_Helmet")


def view_undies():
    """The cloth hangs a hand's width before the eyes, light comes through it from outside"""
    a = Junk("ViewUndies", 6)
    nx, ny = 150, 90
    W, H = 2.0, 1.15
    fold = lambda x, y: 0.055 * sin(7.5 * x + 2.6 * (y - 0.2) * (1 if x > 0 else -1) + 0.6) * (0.35 + abs(x)) + 0.030 * sin(15 * x + 5 * y + 2) * abs(x) + 0.045 * noise.noise(Vector((x * 2.2, y * 2.6, 3.0))) - 0.10 * math.exp(-((x / 0.20) ** 2 + ((y + 0.16) / 0.30) ** 2))
    a.grid([[Vector((x, y, fold(x, y))) for x in np.linspace(-W / 2, W / 2, nx)] for y in np.linspace(-H / 2, H / 2, ny)], "v_cloth", lambda i, k: ((k / (nx - 1) - 0.5) * W * 0.52, (i / (ny - 1) - 0.5) * H * 0.52, 0.2), to=lambda p: UP, crease=3.0)
    lay = lambda pts, w, t, mat: a.strip([Vector((x, y, fold(x, y) + 0.002)) for x, y in pts], lambda p: UP, w, t, mat)
    lay([(0.115 + 0.016 * sin(5 * y), y) for y in np.linspace(-0.6, 0.6, 40)], 0.105, 0.016, "v_hem")      # the flap in front, right over the nose
    lay([(-0.98 + 0.55 * f, 0.60 - 0.50 * f ** 1.6) for f in np.linspace(0, 1.05, 30)], 0.050, 0.014, "v_hem")
    a.done(bake=False)
    lamp((-0.5, 0.8, 1.1), 7, 0.6)
    lamp((0.9, -0.2, 0.7), 4, 0.5, (0.9, 0.95, 1))
    x = film("T_View_Undies", 1.0, 0.45)
    yy, xx = np.mgrid[0:VH, 0:VW].astype(np.float32)
    x[..., 3] = 1.0
    # weave, and light that shines through where the cloth is thin
    wv = 0.5 + 0.5 * np.sin(xx * 2 * PI / 6.0) * np.sin(yy * 2 * PI / 6.0)
    X, Y = (xx - VW / 2) / VH, (yy - VH / 2) / VH
    glow = 0.62 + 0.55 * np.exp(-((X / 0.62) ** 2 + ((Y + 0.05) / 0.42) ** 2)) + 0.10 * (shade_noise(4, 8) - 0.5)
    x[..., :3] *= (glow * (0.90 + 0.13 * wv))[..., None] * np.array((1.0, 0.955, 0.87), np.float32)
    # worn through: threads still cross the holes
    n1, n2 = shade_noise(9, 21), shade_noise(30, 5)
    warp_ = shade_noise(8, 31) - 0.5
    ux, uy = xx + warp_ * 22, yy + (shade_noise(8, 32) - 0.5) * 22
    thread = np.maximum(step(0.74, 0.92, np.cos(ux * 2 * PI / 17.0)), step(0.74, 0.92, np.cos(uy * 2 * PI / 15.0)))
    for cx, cy, rx, ry, seed in ((-0.335, -0.115, 0.105, 0.075, 1), (0.345, 0.045, 0.085, 0.105, 2), (-0.02, 0.215, 0.050, 0.036, 3)):
        d = np.hypot((X - cx) / rx, (Y - cy) / ry) + (n1 - 0.5) * 0.75 + (n2 - 0.5) * 0.35
        thin, hole = 1 - step(0.75, 1.55, d), 1 - step(0.62, 0.74, d)
        x[..., :3] = x[..., :3] * (1 + 0.55 * thin * (1 - hole))[..., None]
        left = np.maximum(thread * step(0.12, 0.60, d) * 0.92, 0.10)                                # in the middle the threads are gone
        x[..., 3] = np.minimum(x[..., 3], 1 - hole * (1 - left))
        x[..., 3] = np.minimum(x[..., 3], 1 - 0.34 * thin * (1 - thread) * (1 - hole))
    # below, the gap to the cheeks
    edge = 0.432 + 0.030 * np.cos(X * 3.1) - 0.052 * np.exp(-((X + 0.05) / 0.26) ** 2) + 0.010 * np.sin(X * 23) + (n1 - 0.5) * 0.012
    x[..., 3] *= 1 - step(0.0, 0.006, Y - edge)
    hem = step(-0.036, -0.030, Y - edge) * (1 - step(-0.002, 0.004, Y - edge))
    x[..., :3] *= (1 - hem * (0.10 + 0.26 * (np.sin((X * 1.0 + Y * 0.3) * 2 * PI / 0.011) > 0.2)) + 0.16 * step(-0.026, -0.018, Y - edge) * (1 - step(-0.016, -0.008, Y - edge)))[..., None]
    x[..., :3] *= (1 - 0.40 * np.exp(-((Y - edge + 0.042) / 0.008) ** 2))[..., None]
    x[..., :3] *= (1 - 0.72 * step(0.52, 1.02, np.hypot(X, Y * 1.25)))[..., None]                  # dark towards the corners
    save(x[::-1], os.path.join(VIEWS, "T_View_Undies.png"))
    proof(x, "T_View_Undies")


style("v_cloth", like="u_cloth", grime=0.2)
style("v_hem", like="u_hem", grime=0.4)
COATS["v_cloth"] = _cloth
COATS["v_hem"] = lambda m: (layer(m, "#A79C84", lambda N: N.ramp(N.m("ABSOLUTE", N.xyz(N.pc)[1]), 0.30, 0.0, 0.0), keep=0.5), [layer(m, "#7F8CA6", lambda N, d=d: N.mul(line(N, N.m("ABSOLUTE", N.xyz(N.pc)[1]), d, 0.0022), dashes(N, N.xyz(N.pc)[0], 0.024, 0.62)), depth=0.003) for d in (0.017, 0.043)])

THINGS = {"Soap": (Soap, 1024, 0.25), "Mine": (Mine, 1024, 1.0), "Undies": (Undies, 1024, 1.0), "Sock": (Sock, 1024, 1 / 1.5), "Dentures": (Dentures, 1024, 1 / 3.0), "Helmet": (Helmet, 1024, 1.0), "Ring": (Ring, 1024, 1.0),
          "Boot": (Boot, 1024, 1.0), "StinkFly": (StinkFly, 256, 1 / 15.0)}

if __name__ == "__main__":
    words = tk.words()
    os.makedirs(LOOK, exist_ok=True)
    only = [w for w in words if w in THINGS or w == "Views"]
    for name in only or ([] if {"worn", "sheet"} & set(words) else list(THINGS) + ["Views"]):
        if name == "Views":
            view_helmet()
            view_undies()
            continue
        make, tex, scale = THINGS[name]
        bpy.ops.wm.read_factory_settings(use_empty=True)
        pictures(name, make().finish_junk(scale, tex, "bake" in words))
    if "worn" in words:
        worn()
    if "sheet" in words:
        sheet()
