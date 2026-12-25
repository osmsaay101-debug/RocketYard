"""
G-163: the place where a catch is weighed and cut open, on the shore of the fishing cove.

  blender --background --factory-startup --python Tools/Blender/build_fish_station_g163.py -- [scale] [board] [scalpel] [organs] [splat] [sheet] [goo] [soot] [bake]
                                                                     without bake: only pictures in Saved/FishStationG163
SourceArt/Art/Fishing/G163: SM_FishScale, SM_FishScale_Pan and _Needle (one set, 2048: the figures of the dial), SM_FishBoard, SM_Tool_Scalpel (1024),
SM_Organ_* (one set, T_Fish_Organs, 2048), SM_Splat_Flesh (512),
SM_FishBoard_Sheet (what is painted on the board: every fish of Content/Data/DT_SeaCatch.csv with its average weight. Numbers changed? run "sheet bake" and import again). SourceArt/UI/Junk: T_View_Goo.png, T_View_Soot.png.

Metres, Z up, front = -y here, +Y in Unreal: (x, y, z) becomes (x, -y, z). Small things are built about half a metre big, the size the baked materials are
made for, and shrink at the export. The numbers the game needs (pan, needle, panel) are the constants below; Tools/UE5/import_fish_station_g163.py repeats them.
"""
import contextlib
import math
import os
import sys

import bmesh
import bpy
import numpy as np
from mathutils import Matrix, Vector, noise

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import build_trade_goods_g98 as g98                                                                # noqa: E402
import build_workzones_g35_kit as g35                                                              # noqa: E402
import tool_kit_g91 as tk                                                                          # noqa: E402
from build_dorm_gym_g27 import beam, exact, frame, hard, rrect, shell, strap                       # noqa: E402
from build_workzones_g35_kit import COATS, layer, paint                                            # noqa: E402
from tool_kit_g91 import kit, style                                                                # noqa: E402

PI, sin, cos = math.pi, math.sin, math.cos
OUT = os.path.join(kit.ROOT, "SourceArt", "Art", "Fishing", "G163")
JUNK = os.path.join(kit.ROOT, "SourceArt", "UI", "Junk")
LOOK = os.path.join(kit.ROOT, "Saved", "FishStationG163")
T, Rot = Matrix.Translation, Matrix.Rotation

PAN = Vector((0.0, -0.100, 0.740))                                                                 # the middle of the tray's underside
LEAN = math.radians(18)                                                                            # the dial leans back
DIAL = Vector((0.0, 0.240, 0.925))                                                                 # the middle of its face
FACE = Vector((0, -cos(LEAN), sin(LEAN)))                                                          # the way it looks
AXIS = DIAL + FACE * 0.011                                                                         # where the needle turns
SWEEP, KILOS = math.radians(300), 50                                                               # 0 kg at -150 degrees from the top, 50 kg at +150, clockwise
R_FACE = 0.166
PANEL_W, PANEL_H, PANEL_Z, PANEL_Y = 1.50, 1.10, 0.85, -0.046                                      # the board: size, lower edge, its plane


# ---- materials ------------------------------------------------------------------------------------------------------
NEAR = dict(edge=0.006, dust=0.0, streaks=0.25)
style("fs_sea", like="paint_green", a="#3E8580", b="#2F6A68", under="#8C877E", wear=0.62, rough=0.42, rust=0.50, bump=0.22, **NEAR)       # old harbour enamel
style("fs_iron", like="iron_cast", a="#4A4744", b="#37332F", under="#8D8984", wear=0.6, rough=0.58, metal=0.6, rust=0.42, bump=0.3, **NEAR)
style("fs_rust", like="steel_rusty", a="#6E4A34", b="#7E4C2A", under="#9A958D", wear=0.4, rough=0.8, metal=0.35, rust=0.65, bump=0.35, **NEAR)
style("fs_brass", like="steel", a="#B98C3E", b="#8F6A30", under="#EBCB86", wear=0.62, rough=0.34, metal=0.75, rust=0.0, bump=0.12, grime=0.7, **NEAR)
style("fs_dial", kind="plain", a="#EFE4C6", b="#E4D5AE", under="#F7F0DC", wear=0.0, rough=0.26, bump=0.0, grime=0.35, edge=0.004, dust=0.0, streaks=0.0)
style("fs_needle", like="paint_red", a="#C22F20", b="#9E2418", under="#8D8A85", wear=0.50, rough=0.38, rust=0.18, bump=0.1, grime=0.3, edge=0.003, dust=0.0, streaks=0.0)
style("fs_tray", like="tin", a="#B4BABA", b="#959C9D", under="#E4E8E8", wear=0.55, rough=0.36, metal=0.55, rust=0.22, bump=0.14, grime=0.6, edge=0.005, dust=0.0, streaks=0.15)
style("fs_patch", like="tin", a="#9A8A74", b="#7D6A54", under="#CFC8BC", wear=0.5, rough=0.5, metal=0.45, rust=0.5, bump=0.2, **NEAR)
style("fs_nail", like="steel_rusty", a="#55402F", b="#6A4229", under="#A09A90", wear=0.3, rough=0.7, metal=0.4, rust=0.5, dust=0.0, streaks=0.0, edge=0.003)
_w = dict(edge=0.007, dust=0.35, bump=0.75, grime=0.75)
style("fs_grey", like="wood_weathered", a="#9A8B77", b="#6A5C4B", under="#BFAE92", wear=0.6, **_w)
style("fs_dark", like="wood_dark", a="#6B5039", b="#43301F", under="#9B7C56", wear=0.55, **_w)
style("fs_new", like="wood_pale", a="#BE975C", b="#936D3C", under="#E0C08A", wear=0.4, **_w)
style("fs_blue", like="wood_weathered", a="#8F816C", b="#63553F", under="#B8A27C", wear=0.55, **_w)
style("fs_red", like="wood_weathered", a="#8C7A62", b="#5E4E3A", under="#B49C76", wear=0.55, **_w)
style("fs_white", like="wood_weathered", a="#8F816C", b="#66583F", under="#B8A27C", wear=0.55, **_w)
style("fs_rope", kind="plain", a="#B79C6C", b="#8E7549", under="#D6BF90", wear=0.3, rough=0.94, bump=0.4, grime=0.7, dust=0.2, streaks=0.0, edge=0.004)
style("fs_tape", kind="plain", a="#8C9396", b="#6E7578", under="#B9BEC0", wear=0.5, rough=0.45, bump=0.25, grime=0.7, dust=0.0, streaks=0.1, edge=0.003)
style("fs_rag", kind="plain", a="#A8473A", b="#7F322A", under="#C98474", wear=0.35, rough=0.96, bump=0.5, grime=0.6, dust=0.0, streaks=0.3, edge=0.004)
style("fs_buoy", kind="plain", a="#D9642A", b="#B84D1E", under="#EFA06C", wear=0.55, rough=0.50, bump=0.15, grime=0.6, dust=0.0, streaks=0.3, edge=0.008)
style("fs_buoy_w", like="fs_buoy", a="#E3DBC6", b="#C7BC9F", under="#F5F0E2")
style("fs_cork", kind="plain", a="#B98A58", b="#8E6238", under="#DDB588", wear=0.45, rough=0.92, bump=0.7, grime=0.5, dust=0.0, streaks=0.0, edge=0.006)
style("fs_stone", kind="plain", a="#8A857B", b="#645F55", under="#B0AA9E", wear=0.5, rough=0.95, bump=1.2, grime=0.7, dust=0.5, streaks=0.1, edge=0.010)
style("fb_panel", kind="wood", a="#8A7458", b="#5C4A35", under="#A68C66", wear=0.0, rough=0.80, bump=0.35, grime=0.55, edge=0.004, dust=0.0)
style("fb_roof", like="tin", a="#8E938F", b="#706B62", under="#B9BBB6", rust=0.72, wear=0.4, rough=0.6, metal=0.4, streaks=0.8, dust=0.0, edge=0.004)

_s = dict(dust=0.0, streaks=0.0)
style("sc_steel", like="steel", a="#7E8689", b="#5F676A", under="#C6CBCD", wear=0.55, rough=0.36, metal=0.6, rust=0.30, bump=0.16, grime=0.5, edge=0.006, **_s)
style("sc_edge", like="steel", a="#D3D8DA", b="#B4BBBE", under="#F6F8F8", wear=0.3, rough=0.20, metal=0.55, rust=0.0, bump=0.05, grime=0.1, edge=0.003, **_s)
style("sc_wire", like="steel", a="#B8683C", b="#8C4A28", under="#EBA97C", wear=0.55, rough=0.34, metal=0.6, rust=0.0, bump=0.1, grime=0.8, edge=0.003, **_s)
style("sc_tape", kind="plain", a="#D2C6A8", b="#A99B79", under="#6E614A", wear=0.35, rough=0.93, bump=0.35, grime=0.95, edge=0.005, **_s)
style("sc_plastic", kind="plain", a="#3C8FB8", b="#2F7699", under="#A6D0E0", wear=0.55, rough=0.32, bump=0.08, grime=0.6, edge=0.008, **_s)
style("sc_bristle", kind="plain", a="#EFE9D8", b="#D8CFB6", under="#FFFFFF", wear=0.2, rough=0.8, bump=0.5, grime=0.8, edge=0.003, **_s)
style("sc_bristle_b", like="sc_bristle", a="#5C9CC4", b="#4583A8")

_o = dict(kind="plain", wear=0.0, bump=0.10, grime=0.0, edge=0.004, **_s)                          # wet: smooth, no dirt
style("og_liver", a="#7E2318", b="#5A160F", rough=0.17, **_o)
style("og_heart", a="#CF2A26", b="#A81A1C", rough=0.16, **_o)
style("og_pipe", a="#F0B49C", b="#DE8E7C", rough=0.20, **_o)
style("og_pipe_b", a="#7A6FA8", b="#5C528C", rough=0.20, **_o)
style("og_dark", a="#3A0A0C", b="#22060A", rough=0.35, **_o)
style("og_gut", a="#F29A9C", b="#E37D86", rough=0.17, **_o)
style("og_stomach", a="#C3A2CC", b="#A583B6", rough=0.19, **_o)
style("og_bladder", a="#E3E9ED", b="#BECBD6", rough=0.10, **_o)
style("og_roe", a="#D8641A", b="#B94A10", rough=0.22, **_o)
style("og_egg", a="#FF9A2E", b="#F98018", rough=0.10, **_o)
style("og_kidney", a="#8E2440", b="#6A162E", rough=0.17, **_o)
style("og_gall", a="#6FD21E", b="#48B012", rough=0.11, **_o)
style("sp_flesh", a="#F4ECE8", b="#E6D8D2", rough=0.14, **_o)


def ao(m, colour, dist=0.05, k=0.8, lo=0.80, hi=0.35):
    """Darker where things touch"""
    layer(m, colour, lambda N: N.ramp(N.n("ShaderNodeAmbientOcclusion", "AO", {"Distance": dist}, samples=12), lo, hi, k), keep=0.25)


def lit(m, colour, k=0.4):
    """A little painted light from above"""
    layer(m, colour, lambda N: N.ramp(N.xyz(N.nrm)[2], 0.25, 0.95, k), keep=0.35)


def warped(N, k=0.25, s=7.0):
    w = N.vec(N.n("ShaderNodeTexNoise", "Color", {"Vector": N.pc, "Scale": s, "Detail": 3.0}), (k, k, k))
    return N.n("ShaderNodeVectorMath", 0, {0: N.pc, 1: w}, operation="ADD")


def veins(m, colour, scale, width, k=0.8, lo=0.42, depth=0.0025, warp=0.25):
    layer(m, colour, lambda N: N.mul(N.ramp(N.cells(warped(N, warp), scale, "DISTANCE_TO_EDGE"), width, width * 0.35, k), N.ramp(N.noise(N.pc, 5.0, 2.0), lo, lo + 0.10)), depth=depth, keep=0.2)


def spots(m, colour, scale, lo, hi, k=0.6, depth=0.0):
    layer(m, colour, lambda N: N.ramp(N.noise(N.pos, scale, 3.0, 0.5), lo, hi, k), depth=depth, keep=0.3)


def _dial(m):
    uv = lambda N: N.pc
    def polar(N):
        x = N.xyz(N.pc)
        u, v = N.mul(N.m("SUBTRACT", x[0], 0.5), 2 * R_FACE), N.mul(N.m("SUBTRACT", x[1], 0.5), 2 * R_FACE)
        return N.m("SQRT", N.m("ADD", N.mul(u, u), N.mul(v, v)))
    layer(m, "#C9A866", lambda N: N.mul(N.ramp(polar(N), 0.085, 0.166, 0.55), N.ramp(N.noise(N.pc, 5.0, 6.0), 0.36, 0.66)), keep=0.4)          # yellowed to the rim
    layer(m, "#B08A4C", lambda N: N.ramp(N.noise(N.vec(N.pc, (1.0, 0.22, 1.0)), 9.0, 5.0, 0.6), 0.60, 0.74, 0.45), keep=0.5)                     # water ran down
    im = bpy.data.images.load(os.path.join(LOOK, "dial_mask.png"))
    im.colorspace_settings.name = "Non-Color"
    ink = lambda N, c: N.n("ShaderNodeSeparateColor", c, {0: N.n("ShaderNodeTexImage", "Color", {"Vector": uv(N)}, image=im, extension="CLIP")})
    worn = lambda N: N.ramp(N.noise(N.pc, 46.0, 7.0, 0.7), 0.30, 0.36)
    layer(m, "#8E2B1E", lambda N: N.mul(ink(N, 1), worn(N), 0.92), rough=0.4)
    layer(m, "#1F1A17", lambda N: N.mul(ink(N, 0), worn(N), 0.97), rough=0.4)
    layer(m, "#6B3A1E", lambda N: N.ramp(N.m("ADD", polar(N), N.mul(N.m("SUBTRACT", N.noise(N.pc, 11.0, 6.0, 0.65), 0.5), 0.050)), 0.1655, 0.1690), rough=0.8, depth=-0.002)     # enamel gone at the rim
    layer(m, "#7E4A26", lambda N: N.mul(N.ramp(polar(N), 0.024, 0.014), N.ramp(N.noise(N.pc, 18.0), 0.36, 0.52), 0.8), rough=0.7)                  # rust round the axle


def _tray(m):
    layer(m, "#DDE3E4", lambda N: N.ramp(N.noise(N.vec(N.pc, (6.0, 260.0, 60.0)), 1.0, 3.0, 0.5, 0.4), 0.60, 0.70, 0.55), rough=0.28, depth=-0.0006)     # scratches along it
    layer(m, "#5E6668", lambda N: N.ramp(N.noise(N.vec(N.pc, (120.0, 9.0, 60.0)), 1.0, 3.0, 0.5, 0.7), 0.64, 0.72, 0.5), depth=-0.0008)
    layer(m, "#E9ECE6", lambda N: N.mul(g98.line(N, N.noise(N.pos, 6.5, 3.0), 0.56, 0.010), N.ramp(N.noise(N.pos, 14.0), 0.42, 0.55), 0.6), rough=0.7)       # dried salt water
    layer(m, "#8D6A5C", lambda N: N.ramp(N.noise(N.pos, 7.0, 6.0, 0.62), 0.62, 0.74, 0.35), rough=0.6, keep=0.6)
    def scales(N):                                                                                  # fish scales stuck to it
        d = N.cells(N.pos, 46.0)
        return N.mul(N.ramp(d, 0.20, 0.16), N.ramp(N.noise(N.pos, 5.0, 2.0), 0.53, 0.60), 0.85)
    layer(m, "#CFE3EA", scales, rough=0.15, depth=0.0012)


def _panel(m):
    """Dark paint; it is thin only near the frame. Joints of the boards as fine lines"""
    def edge(N):                                                                                   # 0 in the middle, 1 at the border
        x = N.xyz(N.pos)
        u = N.mul(N.m("ABSOLUTE", x[0]), 2 / PANEL_W)
        v = N.mul(N.m("ABSOLUTE", N.m("SUBTRACT", x[2], PANEL_Z + PANEL_H / 2)), 2 / PANEL_H)
        return N.m("MAXIMUM", N.ramp(u, 0.86, 1.0), N.ramp(v, 0.82, 1.0))
    def paint_(N):
        s = N.m("ADD", N.mul(N.noise(N.vec(N.pc, (1.6, 22.0, 22.0)), 1.5, 8.0, 0.68, 0.6), 0.62), N.mul(N.noise(N.pos, 2.4, 5.0), 0.38))
        return N.ramp(N.m("ADD", s, N.mul(edge(N), 0.085)), 0.625, 0.605)
    layer(m, "#22383A", paint_, rough=0.78, depth=0.0010, keep=0.55)
    layer(m, "#35504F", lambda N: N.mul(N.ramp(N.noise(N.vec(N.pos, (0.7, 1.0, 1.6)), 3.2, 6.0, 0.62), 0.50, 0.74, 0.40), paint_(N)), keep=0.6)                 # wiped many times
    joints = lambda N: N.m("ABSOLUTE", N.m("SUBTRACT", N.m("FRACT", N.mul(N.m("SUBTRACT", N.xyz(N.pos)[2], PANEL_Z), 6 / PANEL_H)), 0.5))
    layer(m, "#121C1D", lambda N: N.ramp(joints(N), 0.488, 0.494, 0.85), depth=-0.002)


def _dots(m, colour="#F6E6C8", s=60.0, k=0.5):
    layer(m, colour, lambda N: N.ramp(N.cells(N.pos, s), 0.16, 0.08, k), keep=0.2)


COATS.update({
    "fs_dial": _dial, "fs_tray": _tray, "fb_panel": _panel, "fs_rope": g98.twist(0.024, "#6B5430"),
    "fs_blue": lambda m: paint(m, "#4F7D8C", 0.62), "fs_red": lambda m: paint(m, "#93392B", 0.60), "fs_white": lambda m: paint(m, "#CFC7B2", 0.60),
    "sc_steel": lambda m: (layer(m, "#D5DADB", lambda N: N.ramp(N.noise(N.vec(N.pos, (150.0, 60.0, 9.0)), 1.0, 3.0), 0.60, 0.72, 0.5), depth=-0.0008)),
    "sc_edge": lambda m: (layer(m, "#8E979B", lambda N: N.ramp(N.noise(N.vec(N.pos, (20.0, 60.0, 190.0)), 1.0, 3.0), 0.50, 0.66, 0.6), depth=-0.0008)),
    "sc_tape": lambda m: (layer(m, "#7C6B4C", lambda N: N.ramp(N.noise(N.pos, 9.0, 6.0, 0.65), 0.42, 0.64, 0.75), keep=0.5), layer(m, "#7E2A20", lambda N: N.ramp(N.noise(N.pos, 7.0, 5.0, 0.6), 0.545, 0.60, 0.75), keep=0.5)),
    "og_liver": lambda m: (spots(m, "#A33A26", 9.0, 0.52, 0.66, 0.55), veins(m, "#3A0C0A", 8.5, 0.050, 0.6, 0.40, -0.004), lit(m, "#C2563E", 0.30), ao(m, "#2C0708", 0.09, 0.85)),
    "og_heart": lambda m: (spots(m, "#E8504A", 9.0, 0.50, 0.66, 0.6), veins(m, "#7C0F1C", 6.5, 0.055, 0.85, 0.36, 0.006), lit(m, "#F47A66", 0.35), ao(m, "#5A0A12", 0.07, 0.85)),
    "og_pipe": lambda m: (layer(m, "#C96A5E", lambda N: N.ramp(N.m("SINE", N.mul(N.xyz(N.pos)[0], 190.0)), 0.2, 0.9, 0.4), depth=-0.002, keep=0.4), ao(m, "#8E2B2E", 0.05, 0.8)),
    "og_pipe_b": lambda m: ao(m, "#2E2450", 0.05, 0.8),
    "og_gut": lambda m: (layer(m, "#D2606E", lambda N: N.ramp(N.m("SINE", N.m("ADD", N.mul(N.xyz(N.pc)[0], 2 * PI / 0.062), N.mul(N.noise(N.pos, 8.0), 5.0))), 0.62, 0.98, 0.65), depth=-0.006, keep=0.3),
                         veins(m, "#B93A4C", 13.0, 0.05, 0.6, 0.46, 0.003, 0.12), lit(m, "#FFC9C2", 0.45), ao(m, "#9A2E40", 0.06, 0.95)),
    "og_stomach": lambda m: (layer(m, "#8C689F", lambda N: N.ramp(N.noise(N.vec(warped(N, 0.10), (3.0, 11.0, 11.0)), 1.5, 3.0), 0.53, 0.64, 0.55), depth=-0.007, keep=0.4), veins(m, "#7E3F78", 7.0, 0.045, 0.7, 0.42, 0.003),
                             lit(m, "#E6CFE6", 0.40), ao(m, "#5E3A70", 0.07, 0.85)),
    "og_bladder": lambda m: (g98.sheen(m, ("#C6DCF2", 0.65, 4.0), ("#F3D3DE", 0.55, 4.5), ("#D6F0E6", 0.45, 5.0)), veins(m, "#D98A92", 5.5, 0.030, 0.60, 0.52, 0.002), lit(m, "#FFFFFF", 0.35), ao(m, "#8FA0B4", 0.07, 0.8)),
    "og_roe": lambda m: (layer(m, "#F28A26", lambda N: N.ramp(N.cells(N.pos, 17.0), 0.42, 0.15, 0.9), depth=0.012), veins(m, "#B02A14", 6.0, 0.04, 0.7, 0.45, 0.003), ao(m, "#7A2408", 0.06, 0.9)),
    # an egg: pc = the direction from its middle, z outwards. Deeper at the foot, a red eye that shows through, a gleam
    "og_egg": lambda m: (layer(m, "#D2500E", lambda N: N.ramp(N.xyz(N.pc)[2], 0.45, -0.25, 0.9)), layer(m, "#C93A0C", lambda N: N.ramp(N.n("ShaderNodeVectorMath", "Value", {0: N.pc, 1: (0.18, -0.10, 0.95)}, operation="DISTANCE"), 0.46, 0.10, 0.70)),
                         layer(m, "#FFE6A6", lambda N: N.ramp(N.n("ShaderNodeVectorMath", "Value", {0: N.pc, 1: (-0.45, 0.42, 0.78)}, operation="DISTANCE"), 0.36, 0.10, 0.90))),
    "og_kidney": lambda m: (spots(m, "#B23C5A", 10.0, 0.50, 0.66, 0.6), veins(m, "#4A0C20", 8.0, 0.045, 0.6, 0.42, -0.003), lit(m, "#D0607C", 0.38), ao(m, "#38081A", 0.08, 0.9)),
    "og_gall": lambda m: (spots(m, "#B9F23A", 6.0, 0.48, 0.66, 0.75), veins(m, "#0E5E22", 6.5, 0.065, 0.95, 0.34, 0.006), lit(m, "#DDFF6A", 0.40), ao(m, "#1E6A10", 0.07, 0.85)),
    "sp_flesh": lambda m: (spots(m, "#D9B4AE", 14.0, 0.50, 0.68, 0.6, -0.004), veins(m, "#D5A29D", 9.0, 0.05, 0.40, 0.52, 0.002, 0.15), _dots(m, "#FFFFFF", 26.0, 0.8), ao(m, "#B08A86", 0.04, 0.6)),
})


# ---- shapes ---------------------------------------------------------------------------------------------------------
class Work(g98.Thing):
    """Several meshes that share one baked set: what is added in piece(name, place) becomes a mesh of its own, with the place's origin"""
    def __init__(self, name, seed=163):
        kit.Asset.__init__(self, name, seed)
        self.glow, self.tag = self.bm.faces.layers.int.new("glow"), self.bm.faces.layers.int.new("piece")
        self.spin, self.lit, self.pieces = None, False, []

    @contextlib.contextmanager
    def piece(self, name, home=Matrix()):
        n0 = len(self.bm.faces)
        self.pieces.append((name, home))
        with self.moved(home):
            yield
        self.bm.faces.ensure_lookup_table()
        for f in self.bm.faces[n0:]:
            f[self.tag] = len(self.pieces)

    def nail(self, p, n=(0, 0, 1), r=0.0075, mat="fs_nail"):
        """A head of three triangles"""
        t = bmesh.new()
        t.faces.layers.int.new("sharp")
        f = t.faces.new([t.verts.new((r * cos(k * 1.2566), r * sin(k * 1.2566), 0.0016)) for k in range(5)])
        f.normal_update()
        with self.fine(1.6):
            self.add(t, mat, p, Vector((0, 0, 1)).rotation_difference(Vector(n)).to_matrix().to_4x4())

    def worm(self, pts, radii, mat, segs=8, ends=0.5, squash=1.0):
        """A soft tube with its own thickness at every point; pc = (along, round). Closed at both ends"""
        P, rows, run, runs, up = [Vector(p) for p in pts], [], 0.0, [], None
        for i, p in enumerate(P):
            d = (P[min(i + 1, len(P) - 1)] - P[max(i - 1, 0)]).normalized()
            up = d.orthogonal().normalized() if up is None else (up - d * up.dot(d)).normalized()
            side = d.cross(up)
            run += (p - P[i - 1]).length if i else 0.0
            runs.append(run)
            r = radii(i / (len(P) - 1)) if callable(radii) else radii[i]
            rows.append([p + (up * cos(2 * PI * k / segs) + side * sin(2 * PI * k / segs) * squash) * r for k in range(segs)])
            if i in (0, len(P) - 1):
                tip = p + d * r * ends * (1 if i else -1)
                rows.insert(0, [tip]) if i == 0 else rows.append([tip])
        runs = [0.0] + runs + [run]
        self.grid(rows, mat, lambda i, k: (runs[i], cos(2 * PI * k / segs) * 0.05, sin(2 * PI * k / segs) * 0.05), loop=True, crease=2.6)

    def rope(self, pts, r, segs=5):
        """Its strands wind round it (the paint needs the tube's own coordinates)"""
        with exact(self):
            self.tube(pts, r, "fs_rope", segs=segs)

    def stub(self, p, d, r, long, mat, segs=8, dark="og_dark"):
        """A cut vessel: its rim swells, its inside is dark"""
        q = Vector((0, 0, 1)).rotation_difference(Vector(d)).to_matrix().to_4x4()
        self.lathe([(r * 1.35, -r * 0.7), (r, r * 0.35), (r * 0.96, long * 0.7), (r * 1.18, long), (r * 0.92, long + r * 0.22), (r * 0.62, long + r * 0.02)], p, mat, q, segs=segs)
        self.lathe([(r * 0.66, long + r * 0.06), (0, long - r * 0.45)], p, dark, q, segs=segs)

    def blob(self, parts, mat, tris, voxel=0.016, soft=8, shape=None):
        """One soft skin over balls: ((middle, radii[, turn]), ...). shape(co): bends it"""
        t = bmesh.new()
        for c, r, *turn in parts:
            s = bmesh.new()
            bmesh.ops.create_icosphere(s, subdivisions=4, radius=1.0)
            s.transform(T(Vector(c)) @ (turn[0] if turn else Matrix()) @ Matrix.Diagonal((*r, 1)))
            me = bpy.data.meshes.new("s")
            s.to_mesh(me)
            s.free()
            t.from_mesh(me)
        me = bpy.data.meshes.new("b")
        t.to_mesh(me)
        t.free()
        ob = bpy.data.objects.new("b", me)
        bpy.context.scene.collection.objects.link(ob)
        m = ob.modifiers.new("r", "REMESH")
        m.mode, m.voxel_size = "VOXEL", voxel
        m = ob.modifiers.new("s", "SMOOTH")
        m.factor, m.iterations = 0.5, soft

        def now():
            bpy.context.view_layer.update()
            return bpy.data.meshes.new_from_object(ob.evaluated_get(bpy.context.evaluated_depsgraph_get()))
        me = now()
        ob.modifiers.clear()
        ob.data = me
        if shape:
            for v in me.vertices:
                v.co = shape(v.co.copy())
        m = ob.modifiers.new("d", "DECIMATE")
        m.ratio = tris / sum(len(p.vertices) - 2 for p in me.polygons)
        me = now()
        bpy.data.objects.remove(ob)
        t = bmesh.new()
        t.from_mesh(me)
        for f in t.faces:
            f.smooth = True
        with exact(self):
            self.add(t, mat, pc=lambda v: v.co)

    def split(self, tex, bake, scale=None):
        """Bakes, cuts the pieces apart and exports each -> {name: object at its own origin}. scale(name, lo, hi): matrix for the exported one"""
        ob, out = self.done(tex=tex, samples=20, bake=bake), {}
        ob.name = ob.data.name = "whole"
        for i, (name, home) in enumerate(self.pieces):
            me = ob.data.copy()
            me.name = name
            bm = bmesh.new()
            bm.from_mesh(me)
            tag = bm.faces.layers.int["piece"]
            bmesh.ops.delete(bm, geom=[f for f in bm.faces if f[tag] != i + 1], context="FACES")
            bm.transform(home.inverted())
            if scale:
                lo, hi = (Vector([f(v.co[k] for v in bm.verts) for k in range(3)]) for f in (min, max))
                bm.transform(scale(name, lo, hi))
            bm.to_mesh(me)
            bm.free()
            for k in ("piece", "glow", "sharp"):
                if k in me.attributes:
                    me.attributes.remove(me.attributes[k])
            o = out[name] = bpy.data.objects.new(name, me)
            bpy.context.scene.collection.objects.link(o)
            report(o)
            if bake:
                export(o, name)
        bpy.data.objects.remove(ob)
        whole = os.path.join(OUT, self.name + ".fbx")
        if self.name not in out and os.path.exists(whole):
            os.remove(whole)
        return out


def report(o):
    lo, hi = (Vector([f(v.co[i] for v in o.data.vertices) for i in range(3)]) for f in (min, max))
    print("[G163] %s: %d tris, Unreal cm x %.1f..%.1f y %.1f..%.1f z %.1f..%.1f" % (o.name, sum(len(p.vertices) - 2 for p in o.data.polygons), lo.x * 100, hi.x * 100, -hi.y * 100, -lo.y * 100, lo.z * 100, hi.z * 100))


def export(ob, name):
    bpy.ops.object.select_all(action="DESELECT")
    ob.select_set(True)
    bpy.context.view_layer.objects.active = ob
    bpy.ops.export_scene.fbx(filepath=os.path.join(OUT, name + ".fbx"), use_selection=True, apply_scale_options="FBX_SCALE_UNITS", axis_forward="X", axis_up="Z", mesh_smooth_type="FACE",
                             use_mesh_modifiers=True, add_leaf_bones=False, bake_anim=False)


# ---- the scale ------------------------------------------------------------------------------------------------------
def dial_mask(px=2048):
    """Red: ticks and figures. Green: the thin rings. Drawn by the camera from flat shapes"""
    bpy.ops.wm.read_factory_settings(use_empty=True)
    sc = bpy.context.scene

    def glow(c):
        m = bpy.data.materials.new("g")
        m.use_nodes = True
        nt = m.node_tree
        nt.nodes.clear()
        e, o = nt.nodes.new("ShaderNodeEmission"), nt.nodes.new("ShaderNodeOutputMaterial")
        e.inputs[0].default_value = c
        nt.links.new(e.outputs[0], o.inputs[0])
        return m
    ink, thin = glow((1, 0, 0, 1)), glow((0, 1, 0, 1))
    way = lambda kg: SWEEP * (kg / KILOS - 0.5)                                                    # from the top, clockwise

    def mesh(quads, mat, z):
        me = bpy.data.meshes.new("q")
        me.from_pydata([(*p, z) for q in quads for p in q], [], [tuple(range(4 * i, 4 * i + 4)) for i in range(len(quads))])
        me.materials.append(mat)
        sc.collection.objects.link(bpy.data.objects.new("q", me))
    at = lambda r, g, s=0.0: (r * sin(g) + s * cos(g), r * cos(g) - s * sin(g))
    ticks = []
    for kg in range(KILOS + 1):
        five = kg % 5 == 0
        r0, w = (0.1335, 0.0023) if five else (0.1425, 0.0011)
        ticks.append([at(r0, way(kg), -w), at(r0, way(kg), w), at(0.1530, way(kg), w), at(0.1530, way(kg), -w)])
    mesh(ticks, ink, 0.0)
    for r, w in ((0.1545, 0.0011), (0.0820, 0.0008)):
        n = 120
        g = [-SWEEP / 2 - 0.006 + (SWEEP + 0.012) * i / n for i in range(n + 1)]
        mesh([[at(r - w, a), at(r + w, a), at(r + w, b), at(r - w, b)] for a, b in zip(g, g[1:])], thin, 0.001)
    path = next((p for p in ("C:/Windows/Fonts/ROCKB.TTF", "C:/Windows/Fonts/timesbd.ttf") if os.path.exists(p)), None)
    font = bpy.data.fonts.load(path) if path else None
    for kg in range(0, KILOS + 1, 5):
        c = bpy.data.curves.new("t", "FONT")
        c.body, c.size, c.align_x, c.align_y, c.offset = str(kg), 0.041, "CENTER", "CENTER", 0.0002
        if font:
            c.font = font
        c.materials.append(ink)
        o = bpy.data.objects.new("t", c)
        sc.collection.objects.link(o)
        bpy.context.view_layer.update()
        mid = sum((Vector(q) for q in o.bound_box), Vector()) / 8                                  # by its real middle, not by the font's line
        p = at(0.1090, way(kg))
        o.location = (p[0] - mid.x, p[1] - mid.y, 0.002)
    c = bpy.data.objects.new("c", bpy.data.cameras.new("c"))
    c.data.type, c.data.ortho_scale = "ORTHO", 2 * R_FACE
    c.location = (0, 0, 1)
    sc.collection.objects.link(c)
    sc.camera = c
    sc.render.engine = "CYCLES"
    kit._gpu(sc)
    sc.cycles.samples, sc.cycles.use_denoising = 24, False
    sc.view_settings.view_transform = "Standard"
    sc.render.resolution_x = sc.render.resolution_y = px
    sc.render.filepath = os.path.join(LOOK, "dial_mask.png")
    bpy.ops.render.render(write_still=True)


def oblong(w, h, r, z, n=3, along=4, across=2, move=None):
    """Points of a rounded rectangle, counter-clockwise, with some more on its sides; move(x, y, z) -> point"""
    C, P = rrect(w, h, r, n), []
    for i, p in enumerate(C):
        q = C[(i + 1) % len(C)]
        P.append(p)
        k = {0: along, 1: across}.get((i // (n + 1)) % 2, 0) if i % (n + 1) == n else 0
        P += [(p[0] + (q[0] - p[0]) * j / (k + 1), p[1] + (q[1] - p[1]) * j / (k + 1)) for j in range(1, k + 1)]
    return [Vector(move(x, y, z)) if move else Vector((x, y, z)) for x, y in P]


def tray(a):
    """The pan and what carries it. 78 x 46 cm, 4 mm thick; origin: the middle of the tray's underside"""
    def bent(x, y, z):
        d = 0.0022 * noise.noise(Vector((x * 6, y * 6, 1.0)))                                       # dents in the floor, and a rim somebody dropped
        up = max(0.0, z - 0.006) / 0.040
        rim = 0.005 * noise.noise(Vector((x * 4.5, y * 4.5, 7.0))) + (-0.007 if x > 0.18 and y < 0 else 0.0) * max(0.0, 1 - abs(x - 0.27) / 0.09)
        push = 1 - 0.022 * up * max(0.0, noise.noise(Vector((x * 7, y * 7, 3.0))))
        return (x * push, y * push, z + min(0.0, d) * (1 - up) + rim * up)
    rows, pcs = [], []
    ring = lambda w, h, r, z: rows.append(oblong(w, h, r, z, n=5, along=2, across=1, move=bent))
    ring(0.26, 0.10, 0.045, 0.0042)
    ring(0.50, 0.24, 0.075, 0.0040)
    ring(0.665, 0.345, 0.080, 0.0044)
    ring(0.700, 0.380, 0.085, 0.0100)
    ring(0.742, 0.422, 0.092, 0.0370)
    ring(0.752, 0.432, 0.095, 0.0445)
    ring(0.766, 0.446, 0.100, 0.0470)
    ring(0.780, 0.460, 0.104, 0.0430)
    ring(0.778, 0.458, 0.104, 0.0370)
    ring(0.764, 0.444, 0.098, 0.0350)
    n = len(rows)
    top = [[Vector((0, 0, 0.0040))]] + rows
    a.grid(top, "fs_tray", lambda i, k: tuple(top[i][min(k, len(top[i]) - 1)]), loop=True, to=lambda p: Vector((0, 0, 1)) if p.z < 0.02 else Vector((-p.x, -p.y, 0.6)), crease=0.75)
    rows = [oblong(0.758, 0.438, 0.095, 0.0360, n=5, along=2, across=1, move=bent), oblong(0.708, 0.388, 0.086, 0.0060, n=5, along=2, across=1, move=bent), oblong(0.670, 0.350, 0.080, 0.0, n=5, along=2, across=1, move=lambda x, y, z: (x, y, z))]
    low = rows + [[Vector((0, 0, 0))]]
    with a.fine(0.55):
        a.grid(low, "fs_tray", lambda i, k: tuple(low[i][min(k, len(low[i]) - 1)]), loop=True, to=lambda p: Vector((p.x, p.y, -0.4)) if p.z > 0.002 else Vector((0, 0, -1)), crease=0.6)
    for s in (-1, 1):                                                                              # a grip at each end, hanging below the rim
        for y in (-0.055, 0.055):
            a.box((0.006, 0.026, 0.024), (s * 0.3740, y, 0.0215), "fs_rust", rot=(0, s * 0.62, 0), bevel=0.0015)
        a.tube([(s * 0.374, -0.055, 0.022), (s * 0.385, -0.054, 0.010), (s * 0.387, 0.0, 0.004), (s * 0.385, 0.054, 0.010), (s * 0.374, 0.055, 0.022)], 0.0045, "fs_rust", segs=5)
    # a patch riveted over a hole in the front wall
    at = T((-0.150, -0.2055, 0.0225)) @ Rot(-0.70, 4, "X")
    with a.moved(at):
        a.box((0.105, 0.0025, 0.030), (0, -0.0005, 0), "fs_patch", rot=(0, 0.05, 0), bevel=0.0008)
        for x in (-0.042, 0.0, 0.042):
            a.rivet((x, -0.0018, 0.008 if x else -0.008), (0, -1, 0), "fs_rust", 0.0045)
    # the iron cross it rests on, and its stem that goes down into the housing
    with a.fine(0.7):
        a.box((0.46, 0.036, 0.010), (0, 0, -0.0052), "fs_iron", bevel=0.002)
        a.box((0.036, 0.27, 0.010), (0, 0, -0.0054), "fs_iron", bevel=0.002)
        a.lathe([(0.052, -0.006), (0.050, -0.012), (0.030, -0.020), (0.027, -0.030), (0.027, -0.072)], (0, 0, 0), "fs_iron", segs=12)


def needle(a):
    """Origin on the axle, pointing up; its back lies 4 mm behind the origin"""
    with a.fine(3.0):
        with hard(a, 0.6):
            a.plate([(-0.0070, -0.004), (-0.0034, -0.036), (0.0034, -0.036), (0.0070, -0.004), (0.0060, 0.045), (0.0016, 0.118), (0.0, 0.146), (-0.0016, 0.118), (-0.0060, 0.045)], -0.0012, 0.0012, "fs_needle", bevel=0.0006)
        Q = Rot(PI / 2, 4, "X")                                                                    # its Z looks to the front
        a.lathe([(0.0125, -0.0016), (0.0125, 0.0016), (0.0100, 0.0030), (0, 0.0032)], (0, 0, -0.046), "fs_needle", Q, segs=12)
        a.lathe([(0.0150, -0.0040), (0.0150, 0.0030), (0.0125, 0.0055), (0.0060, 0.0070), (0.0050, 0.0095), (0, 0.0105)], (0, 0, 0), "fs_brass", Q, segs=12)


def stand(a):
    rng = a.rng
    # legs: two grey posts, a dark one from elsewhere, and a branch from the beach
    for x, y, m in ((-0.285, -0.225, "fs_grey"), (-0.285, 0.270, "fs_dark"), (0.285, 0.270, "fs_grey")):
        beam(a, (x * 1.06, y * 1.05, 0.0), (x, y, 0.558), 0.062, 0.062, m, up=(0, 1, 0), bevel=0.006)
    branch = [(0.306, -0.250, 0.027), (0.300, -0.236, 0.14), (0.306, -0.232, 0.27), (0.288, -0.226, 0.40), (0.284, -0.226, 0.558)]
    a.worm(g98._curve(branch, 2), lambda f: 0.036 - 0.006 * f + 0.004 * sin(f * 21), "fs_grey", segs=8, ends=0.1)
    a.worm([(0.300, -0.235, 0.33), (0.322, -0.262, 0.365), (0.331, -0.275, 0.378)], [0.017, 0.012, 0.009], "fs_grey", segs=6, ends=0.2)          # where a twig was
    a.box((0.105, 0.095, 0.022), (0.302, -0.250, 0.0125), "fs_new", rot=(0.0, 0.03, 0.25), bevel=0.004)                                                  # it was too short
    # a splint on the broken front leg, held by wire and tape
    beam(a, (-0.292, -0.269, 0.10), (-0.287, -0.262, 0.40), 0.044, 0.018, "fs_new", up=(0, 1, 0), bevel=0.004)
    loop = lambda z, k, n, r, tilt: [Vector((-0.289 + r * cos(g) * (1.0 + 0.16 * cos(4 * g + PI)), -0.238 + r * 1.1 * sin(g) * (1.0 + 0.16 * cos(4 * g + PI)), z + 0.0095 * g / PI * k + tilt * cos(g))) for g in (2 * PI * i / n for i in range(n * 3 + 1))]
    a.tube(loop(0.135, 0.5, 8, 0.050, 0.004), 0.0032, "fs_rust", segs=4)
    a.tube([(-0.318, -0.283, 0.150), (-0.326, -0.300, 0.158), (-0.320, -0.306, 0.170)], 0.003, "fs_rust", segs=4)
    sec = lambda z, o: oblong(0.078 + o, 0.098 + o, 0.012, z, n=1, along=0, across=0, move=lambda x, y, z_: (x - 0.289, y - 0.243, z_ + 0.012 * x / 0.05))
    a.loft([sec(0.318, 0.0), sec(0.320, 0.005), sec(0.342, 0.006), sec(0.344, 0.003), sec(0.366, 0.007), sec(0.368, 0.001)], "fs_tape", angle=0.9, caps=False)
    # aprons and the shelf
    def board(x0, x1, z, h, y, m, thick=0.020, tilt=0.0, nails=((-1, 1), (1, 1)), face=-1):
        a.box((x1 - x0, thick, h), ((x0 + x1) / 2, y, z), m, rot=(0, tilt, 0), bevel=0.004, warp=0.002, cuts=1)
        for s, _ in nails:
            for v in (-0.26, 0.26):
                x = (x0 if s < 0 else x1) - s * rng.uniform(0.018, 0.034)
                a.nail((x, y + face * thick / 2, z + v * h - tilt * (x - (x0 + x1) / 2)), (0, face, 0))
    board(-0.330, 0.322, 0.505, 0.088, -0.268, "fs_blue", tilt=0.008)
    board(-0.318, 0.326, 0.505, 0.080, 0.312, "fs_white", face=1)
    board(-0.322, 0.330, 0.130, 0.060, 0.318, "fs_grey", face=1, tilt=-0.02)
    for s, m in ((-1, "fs_red"), (1, "fs_grey")):
        a.box((0.018, 0.510, 0.078), (s * 0.326, 0.025, 0.512), m, bevel=0.004)
        a.box((0.018, 0.560, 0.050), (s * 0.327, 0.018, 0.128), "fs_grey" if s < 0 else "fs_red", rot=(0.015 * s, 0, 0), bevel=0.004)
        for y in (-0.215, 0.260):
            a.nail((s * 0.335, y, 0.525), (s, 0, 0))
            a.nail((s * 0.336, y, 0.128), (s, 0, 0))
    for y, w, m in ((-0.170, 0.120, "fs_grey"), (-0.030, 0.135, "fs_dark"), (0.115, 0.125, "fs_grey"), (0.240, 0.095, "fs_new")):
        a.box((0.655 + rng.uniform(-0.02, 0.03), w, 0.018), (rng.uniform(-0.008, 0.008), y, 0.162), m, rot=(0, 0, rng.uniform(-0.012, 0.012)), bevel=0.004)
    beam(a, (-0.29, 0.332, 0.16), (0.27, 0.332, 0.46), 0.052, 0.018, "fs_red", up=(0, 1, 0), bevel=0.004)                                              # a brace at the back
    # the top: five boards from five boats
    y = -0.318
    for i, (w, m) in enumerate(((0.112, "fs_grey"), (0.128, "fs_white"), (0.120, "fs_grey"), (0.136, "fs_dark"), (0.130, "fs_blue"))):
        L, dx = 0.70 - (0.0, 0.022, 0.006, 0.030, 0.012)[i], (0.0, -0.008, 0.0, 0.010, -0.004)[i]
        a.box((L, w, 0.028), (dx, y + w / 2, 0.572), m, rot=(0, 0, rng.uniform(-0.004, 0.004)), bevel=0.005, warp=0.0015, cuts=2)
        for x in (-0.292, 0.288):
            for v in (-0.25, 0.25):
                a.nail((x + rng.uniform(-0.012, 0.012), y + w * (0.5 + v), 0.586), r=0.008)
        y += w + 0.006
    a.box((0.085, 0.060, 0.0025), (-0.285, -0.262, 0.5880), "fs_patch", rot=(0, 0, 0.18), bevel=0.0008)                                               # tin over a split end
    for x, y in ((-0.318, -0.246), (-0.255, -0.276), (-0.258, -0.240)):
        a.nail((x, y, 0.5885), r=0.007)
    # on the shelf: rope and two old weights
    P = []
    for k in range(34):
        g, r = 2 * PI * k / 11, 0.092 - 0.016 * (k // 11 % 2) + 0.006 * sin(k * 1.7)
        P.append((-0.165 + r * cos(g), -0.030 + r * sin(g), 0.185 + 0.022 * k / 11))
    a.rope(P + [(-0.080, -0.150, 0.195), (-0.095, -0.215, 0.186), (-0.110, -0.262, 0.165), (-0.118, -0.272, 0.110)], 0.0125)
    for x, y, k in ((0.130, 0.010, 1.0), (0.225, -0.085, 0.76)):
        with hard(a, 0.6):
            a.lathe([(0.044 * k, 0.0), (0.050 * k, 0.006 * k), (0.050 * k, 0.058 * k), (0.042 * k, 0.070 * k), (0.016 * k, 0.074 * k), (0.014 * k, 0.088 * k), (0.020 * k, 0.098 * k), (0.013 * k, 0.108 * k), (0, 0.110 * k)], (x, y, 0.171), "fs_iron", segs=9)
    # a rag over the front board, a cork on a string beside it
    def cloth(u, v, w):
        fold = 0.007 * sin(u * 11 + 1) + 0.003 * sin(u * 23 + 4 * v)
        n = 0.0022 * w
        t = v * 0.26 - 0.052 if v else -0.045
        x = 0.165 + (u - 0.5) * 0.125 * (1 - 0.12 * max(0.0, v - 0.2))
        if t < 0:
            return Vector((x, -0.3165 - 0.92 * t, 0.5905 + n + 0.0015 * sin(u * 9)))
        return Vector((x, -0.3225 - abs(fold) * min(1, t / 0.05) - n + 0.030 * min(1, t / 0.2), 0.586 - t + 0.008 * sin(u * 7) * (v == 1)))
    shell(a, cloth, 7, 5, "fs_rag")
    a.rope([(-0.110, -0.281, 0.525), (-0.112, -0.286, 0.470), (-0.108, -0.288, 0.395)], 0.0028, 4)
    a.lathe([(0.004, 0.030), (0.017, 0.024), (0.021, 0.0), (0.017, -0.024), (0.004, -0.030)], (-0.108, -0.290, 0.372), "fs_cork", segs=9)


def housing(a):
    """The iron foot with the works, the neck and the drum behind the dial"""
    S = lambda w, d, z, y=0.022, r=0.050: [p + Vector((0, y, 0)) for p in oblong(w, d, r, z, n=3, along=0, across=0)]
    with a.fine(1.15):
        a.loft([S(0.428, 0.560, 0.600), S(0.446, 0.578, 0.607), S(0.446, 0.578, 0.622), S(0.430, 0.560, 0.630), S(0.392, 0.520, 0.672, r=0.046), S(0.374, 0.500, 0.684, r=0.042), S(0.350, 0.474, 0.688, r=0.034)], "fs_sea", angle=0.75)
    for sx in (-1, 1):
        for y in (-0.215, 0.262):
            a.cyl(0.024, 0.016, (sx * 0.172, y, 0.594), "fs_iron", segs=9)
            a.bolt((sx * 0.188, y + (0.012 if y < 0 else -0.012), 0.6485), "fs_rust", (sx * 0.72, 0, 0.70), 0.010)
    # the collar the pan's stem goes into
    with hard(a, 0.6):
        a.lathe([(0.066, 0.684), (0.066, 0.692), (0.056, 0.700), (0.046, 0.712), (0.036, 0.713), (0.033, 0.700)], (PAN.x, PAN.y, 0), "fs_brass", segs=18)
    # front: a knob that sets it to zero, a blank brass plate
    way = Vector((0, -cos(0.44), sin(0.44)))
    M = frame(way, loc=(0.0, -0.2475, 0.6505))
    with a.moved(M), a.fine(1.5):
        a.plate([(-0.058, -0.013), (0.058, -0.013), (0.063, -0.007), (0.063, 0.007), (0.058, 0.013), (-0.058, 0.013), (-0.063, 0.007), (-0.063, -0.007)], -0.002, 0.0022, "fs_brass", bevel=0.0008, axis="Z")
        for x in (-0.055, 0.055):
            a.rivet((x, 0, 0.0022), (0, 0, 1), "fs_iron", 0.0042)
        with hard(a, 0.6):
            a.lathe([(0.0085, -0.004), (0.0085, 0.010), (0.0190, 0.012), (0.0200, 0.016), (0.0200, 0.026), (0.0175, 0.030), (0, 0.031)], (0.118, 0, 0), "fs_brass", segs=14)
    # a crack in the casting, bridged with a strap
    n = Vector((-cos(0.44), 0, sin(0.44)))
    M = frame(n, loc=(-0.2065, -0.060, 0.6515))
    with a.moved(M):
        a.box((0.130, 0.024, 0.004), (0, 0, 0.002), "fs_rust", rot=(0, 0, 0.16), bevel=0.001)
        for x in (-0.050, -0.022, 0.022, 0.050):
            a.rivet((x, 0.16 * x, 0.004), (0, 0, 1), "fs_iron", 0.0052)
    # neck, with a rib on each side
    N = lambda w, d, z, y, r: [p + Vector((0, y, 0)) for p in oblong(w, d, r, z, n=2, along=0, across=0)]
    a.loft([N(0.290, 0.150, 0.684, 0.200, 0.036), N(0.262, 0.128, 0.694, 0.204, 0.036), N(0.176, 0.090, 0.722, 0.222, 0.034), N(0.140, 0.076, 0.756, 0.246, 0.030), N(0.146, 0.060, 0.798, 0.254, 0.026)], "fs_sea", angle=0.9)
    for s in (-1, 1):
        for y in (0.165, 0.240):
            a.bolt((s * 0.118, y, 0.694), "fs_rust", (0, 0, 1), 0.011)
    a.tube([Vector((0.090 * cos(g) * (1 + 0.10 * cos(4 * g + PI)), 0.234 + 0.052 * sin(g) * (1 + 0.10 * cos(4 * g + PI)), 0.722 + 0.0066 * g / PI)) for g in (2 * PI * k / 8 for k in range(25))], 0.0034, "fs_rust", segs=4)         # wire
    # the drum, in the frame of the dial: x right, y up, z to who reads it
    with a.moved(frame(FACE, loc=DIAL)):
        with hard(a, 0.55):
            a.lathe([(0.187, -0.006), (0.189, -0.014), (0.189, -0.062), (0.178, -0.076), (0.140, -0.086), (0.060, -0.094), (0, -0.095)], (0, 0, 0), "fs_sea", segs=30)
            with a.fine(1.5):
                a.lathe([(R_FACE - 0.002, -0.001), (R_FACE - 0.001, 0.016), (0.1705, 0.0235), (0.1800, 0.0255), (0.1905, 0.0215), (0.1965, 0.0110), (0.1965, -0.0040), (0.1880, -0.0090)], (0, 0, 0), "fs_brass", segs=36)
        with a.fine(3.1):
            disc = [[Vector((0, 0, 0))], [Vector((R_FACE * cos(2 * PI * k / 36), R_FACE * sin(2 * PI * k / 36), 0)) for k in range(36)]]
            a.grid(disc, "fs_dial", lambda i, k: (disc[i][k if i else 0].x / (2 * R_FACE) + 0.5, disc[i][k if i else 0].y / (2 * R_FACE) + 0.5, 0.0), loop=True, to=lambda p: Vector((0, 0, 1)))
        for k in range(8):
            g = 2 * PI * (k + 0.5) / 8
            if k == 5:                                                                             # lost: a nail is bent over instead
                a.tube([(0.181 * cos(g), 0.181 * sin(g), 0.020), (0.181 * cos(g), 0.181 * sin(g), 0.031), (0.172 * cos(g), 0.176 * sin(g), 0.033)], 0.0024, "fs_rust", segs=4)
            else:
                a.rivet((0.1805 * cos(g), 0.1805 * sin(g), 0.0252), (0, 0, 1), "fs_iron", 0.0062)
        # tape over a split in the rim
        ring = lambda g, o: [Vector((r * cos(g), r * sin(g), z)) for r, z in ((0.1670 - o, 0.012), (0.1700 - o, 0.0240 + o), (0.1800, 0.0262 + o), (0.1912 + o, 0.0222 + o), (0.1972 + o, 0.0115), (0.1972 + o, -0.020))]
        rows = [ring(2.52 + 0.17 * i / 3, 0.0009) for i in range(4)]
        a.grid(rows, "fs_tape", lambda i, k: (0.03 * i, 0.012 * k, 0.0), to=lambda p: Vector((p.x, p.y, 0.12)), crease=1.4)
        # a loop to carry it by, wound with cord
        a.tube([(-0.066, 0.176, -0.040), (-0.062, 0.206, -0.042), (-0.036, 0.222, -0.044), (0.036, 0.222, -0.044), (0.062, 0.206, -0.042), (0.066, 0.176, -0.040)], 0.0062, "fs_iron", segs=6)
        a.rope([(-0.034, 0.222, -0.044), (0.034, 0.222, -0.044)], 0.0105, 7)
        for g in (0.9, 2.2, 3.9, 5.4):                                                              # the lid at the back
            a.bolt((0.150 * cos(g), 0.150 * sin(g), -0.084), "fs_rust", (0, 0, -1), 0.008)


def Scale(bake):
    dial_mask()
    a = Work("SM_FishScale")
    with a.piece("SM_FishScale"):
        with a.fine(0.75):
            stand(a)
        housing(a)
    with a.piece("SM_FishScale_Pan", T((1.6, 0, 0.9))), a.fine(1.05):
        tray(a)
    with a.piece("SM_FishScale_Needle", T((-1.2, 0, 0.9))):
        needle(a)
    o = a.split(2048, bake)
    lean = Rot(-LEAN, 4, "X")
    o["SM_FishScale_Pan"].matrix_world = T(PAN)
    n = o["SM_FishScale_Needle"]
    turned = lambda kg: T(AXIS) @ lean @ Rot(SWEEP * (kg / KILOS - 0.5), 4, "Y")
    n.matrix_world = turned(12)
    tk.studio("Scale", (-1.25, -2.05, 1.62), (0, 0.0, 0.57), size=(1100, 1200), lens=62)
    tk.studio("Scale_back", (1.5, 2.0, 1.45), (0, 0.0, 0.57), size=(1000, 1100), lens=62)
    tk.studio("Scale_player", (0.0, -1.05, 1.65), (0, 0.05, 0.86), size=(1200, 900), lens=38)
    n.matrix_world = turned(27.5)
    tk.studio("Scale_dial", DIAL + FACE * 0.9, DIAL, size=(900, 900), lens=75)


# ---- the board ------------------------------------------------------------------------------------------------------
def stone(a, at, r, flat):
    t = bmesh.new()
    bmesh.ops.create_icosphere(t, subdivisions=2, radius=r)
    seed = Vector((at[0] * 31, at[1] * 57, r * 90))
    for v in t.verts:
        d = v.co.normalized()
        k = 1 + 0.42 * noise.noise(d * 1.3 + seed) + 0.16 * noise.noise(d * 3.1 + seed)
        v.co = Vector((d.x * r * k * 1.12, d.y * r * k * 0.92, d.z * r * k * flat))
    bmesh.ops.bisect_plane(t, geom=t.verts[:] + t.edges[:] + t.faces[:], plane_co=(0, 0, -0.030), plane_no=(0, 0, -1), clear_outer=True)
    a.add(t, "fs_stone", at, smooth=True)


def Board(bake):
    a = g35.Zone("SM_FishBoard", 163, out=OUT)
    PX, top = 0.795, PANEL_Z + PANEL_H
    mid = PANEL_Z + PANEL_H / 2
    # posts: one is baked, the other is its mirror
    with a.part("post"):
        a.box((0.092, 0.092, 2.26), (PX, 0.034, 1.04), "fs_dark", rot=(0, 0.004, 0), bevel=0.010, warp=0.004, cuts=3)
        with a.dens(0.8):
            for x, y, r, s in ((PX + 0.078, -0.035, 0.090, 0.75), (PX - 0.070, -0.050, 0.072, 0.8)):
                stone(a, (x, y, 0.012), r, s)
            a.beam((PX, 0.42, -0.02), (PX, 0.070, 0.98), 0.055, 0.045, "fs_grey", bevel=0.005)                                                     # a strut against the wind
            a.nail((PX, 0.105, 0.965), (0, 0.94, 0.34), 0.010)
        with a.exact():
            a.lash((PX, 0.034, 0.665), (0.05, 0, 1), 0.066, 2, 0.0135, "fs_rope", 1.9)
        a.beam((PX, -0.285, 2.205), (PX, 0.290, 2.105), 0.056, 0.056, "fs_grey", bevel=0.006)                                                   # what the roof lies on
        a.beam((PX + 0.022, -0.012, 2.050), (PX + 0.022, -0.200, 2.165), 0.030, 0.040, "fs_dark", up=(1, 0, 0), bevel=0.0)
    a.again("post", scale=(-1, 1, 1))
    # the boards behind the panel: three, laid twice
    h = 1.24 / 6
    for i in range(6):
        z = mid - 0.62 + h * (i + 0.5)
        if i < 3:
            with a.part("plank%d" % i, (0, -0.028, z)):
                n0 = len(a.bm.faces)
                a.box((1.665 - 0.02 * i, 0.028, h - 0.008), (0.006 * i, 0, 0), ("fs_grey", "fs_white", "fs_dark")[i], bevel=0.004, warp=0.002, cuts=1)
                a.low(n0, (0, -1, 0), 0.06)
                a.low(n0, (0, 1, 0), 0.55)
        else:
            a.again("plank%d" % ((i + 1) % 3), (0, -0.028, z), scale=(-1, 1, -1))
    # the panel: one flat face, nothing on it
    t = bmesh.new()
    x, y = PANEL_W / 2 + 0.004, PANEL_Y
    t.faces.new([t.verts.new(p) for p in ((-x, y, PANEL_Z - 0.004), (x, y, PANEL_Z - 0.004), (x, y, top + 0.004), (-x, y, top + 0.004))])
    with a.dens(1.0), a.raw_normals(), a.exact():
        a.add(t, "fb_panel", pc=lambda v: (v.co.x, v.co.z, 0.0))
    # frame: top and bottom of their own, the sides are one
    fw, fy = 0.078, PANEL_Y - 0.010
    with a.dens(1.25):
        for z, m, tilt, L in ((top + fw / 2, "fs_blue", 0.003, 1.70), (PANEL_Z - fw / 2, "fs_red", -0.003, 1.68)):
            n0 = len(a.bm.faces)
            a.box((L, 0.024, fw), (0.0, fy - 0.003, z), m, rot=(0, tilt, 0), bevel=0.005, warp=0.0015, cuts=2)
            a.low(n0, (0, 1, 0), 0.05)
            for nx in (-0.80, -0.27, 0.29, 0.81):
                for v in (-0.02, 0.02):
                    a.dot((nx + a.u(-0.012, 0.012), fy - 0.0155, z + v), (0, -1, 0), 0.0085, "fs_nail")
        with a.part("side", (0, -1.0, 1.45)):
            n0 = len(a.bm.faces)
            a.box((0.022, PANEL_H + 0.006, fw), (0, 0, 0), "fs_blue", bevel=0.005, warp=0.0)
            a.low(n0, (1, 0, 0), 0.05)
        # turned upright: its thin side looks to the front
        g, home, _ = a.parts["side"]
        a.parts["side"] = (g, home, False)
        up = lambda s: Matrix(((0, 0, 1), (1, 0, 0), (0, 1, 0)))
        for s in (-1, 1):
            a.again("side", (s * (PANEL_W / 2 + fw / 2), fy, mid), up(s), scale=(1, s, 1))
            for z in (-0.44, -0.02, 0.41):
                a.dot((s * (PANEL_W / 2 + fw / 2) + a.u(-0.015, 0.015), fy - 0.0115, mid + z), (0, -1, 0), 0.0085, "fs_nail")
        # one corner is held by a piece of a tin
        with a.at((PANEL_W / 2 + 0.036, fy - 0.0160, PANEL_Z - 0.030), (0, 0.10, 0)):
            a.box((0.115, 0.003, 0.120), (0, 0, 0), "fs_patch", bevel=0.0)
            for u, v in ((-0.045, -0.045), (0.045, 0.047), (0.043, -0.046), (-0.044, 0.046)):
                a.dot((u, -0.002, v), (0, -1, 0), 0.0075, "fs_nail")
    # roof
    tilt = -0.172
    with a.dens(0.62):
        a.beam((-0.93, -0.235, 2.232), (0.93, -0.235, 2.236), 0.045, 0.036, "fs_grey", bevel=0.0)
        a.beam((-0.92, 0.235, 2.150), (0.92, 0.235, 2.146), 0.045, 0.036, "fs_grey", bevel=0.0)
        a.sheet((1.96, 0.62), (0, -0.005, 2.226), "fb_roof", (tilt, 0, 0), pitch=0.122, amp=0.013, thick=0.004, bent=0.03, per=4, rows=1)
    with a.dens(1.1), a.at((0.42, -0.03, 2.249), (tilt, 0, 0.10)):
        a.box((0.34, 0.26, 0.004), (0, 0, 0), "fs_patch", bevel=0.0)
        for u, v in ((-0.15, -0.11), (0.15, -0.11), (0.15, 0.11), (-0.15, 0.11)):
            a.dot((u, v, 0.003), (0, 0, 1), 0.011, "fs_nail")
    # a float on the left, a hook for big fish on the right
    x = -0.905
    with a.exact():
        a.tube([(x, -0.235, 2.255), (x - 0.012, -0.262, 2.21), (x, -0.250, 2.09), (x, -0.246, 1.965)], 0.0085, "fs_rope", segs=5)
    with a.dens(1.3), a.at((x, -0.246, 1.86), (0.05, 0.10, 0)):
        prof = [(0.012, 0.128), (0.030, 0.112), (0.066, 0.070), (0.079, 0.020), (0.079, -0.026), (0.064, -0.074), (0.028, -0.112), (0.0, -0.118)]
        for i, m in ((0, "fs_buoy"), (2, "fs_buoy_w"), (4, "fs_buoy")):
            a.lathe(prof[i:i + 3] if i < 4 else prof[i:], (0, 0, 0), m, segs=11)
        a.lathe([(0.020, 0.100), (0.021, 0.134), (0.013, 0.142), (0.0, 0.142)], (0, 0, 0), "fs_dark", segs=8)
    x = 0.900
    with a.exact():
        a.tube([(x, -0.235, 2.255), (x + 0.010, -0.262, 2.21), (x, -0.250, 2.12), (x, -0.248, 2.055)], 0.0075, "fs_rope", segs=5)
    with a.dens(1.5):
        H = [(0, 0.0), (0.0, -0.070), (0.004, -0.150), (0.0, -0.205), (-0.022, -0.243), (-0.058, -0.252), (-0.088, -0.230), (-0.098, -0.190), (-0.094, -0.150)]
        a.tube([(x + u, -0.248, 2.030 + v) for u, v in H], 0.0085, "fs_rust", segs=6)
        a.tube([(x + 0.017 * math.cos(g), -0.248, 2.046 + 0.017 * math.sin(g)) for g in (2 * PI * k / 8 for k in range(8))], 0.0055, "fs_rust", segs=4, closed=True)
        e = Vector((x - 0.094, -0.248, 1.880))
        t = bmesh.new()                                                                            # point and barb
        V = [t.verts.new(e + Vector(p)) for p in ((-0.0085, 0, 0), (0, -0.0085, 0), (0.0085, 0, 0), (0, 0.0085, 0), (0.004, 0, 0.055), (0.034, 0, 0.004))]
        for q in ((0, 1, 4), (1, 2, 4), (2, 3, 4), (3, 0, 4), (1, 5, 4), (3, 4, 5), (1, 3, 5), (0, 3, 1)):
            t.faces.new([V[i] for i in q])
        a.add(t, "fs_rust")
    # a line with corks below the panel
    line = lambda f: Vector((-PX + 2 * PX * f, -0.030 - 0.012 * math.sin(PI * f), 0.655 - 0.155 * math.sin(PI * f)))
    with a.exact():
        a.tube([line(k / 10) for k in range(11)], 0.0095, "fs_rope", segs=5)
    with a.part("cork", (0, -1.3, 1.0)):
        a.lathe([(0.011, 0.047), (0.032, 0.030), (0.032, -0.030), (0.011, -0.047)], (0, 0, 0), "fs_cork", segs=7)
    g, home, _ = a.parts["cork"]
    a.parts["cork"] = (g, home, False)
    for f in (0.17, 0.32, 0.61, 0.82):
        d = (line(f + 0.01) - line(f - 0.01)).normalized()
        a.again("cork", line(f), Vector((0, 0, 1)).rotation_difference(d).to_matrix() @ Rot(f * 30, 3, "Z"))
    ob = a.finish(tex=1024 if bake else 256, samples=20, preview=False) if bake else draft(a)
    report(ob)
    # the unused prototypes stand at the ground's middle only while baking
    tk.studio("Board", (-1.7, -3.6, 1.75), (0, 0, 1.13), size=(1200, 1100), lens=42)
    tk.studio("Board_back", (2.0, 3.4, 1.9), (0, 0, 1.13), size=(1100, 1000), lens=42)
    tk.studio("Board_near", (0.75, -1.25, 1.6), (0.55, 0, 1.55), size=(1200, 900), lens=35)


def draft(a):
    me = bpy.data.meshes.new(a.name)
    a.bm.to_mesh(me)
    ob = bpy.data.objects.new(a.name, me)
    bpy.context.scene.collection.objects.link(ob)
    for m in a.mats:
        me.materials.append(kit._material(m))
    return ob


# ---- the scalpel ----------------------------------------------------------------------------------------------------
def Scalpel(bake):
    """Three times its size. The point is the origin, the handle goes up along z, it cuts towards +x"""
    a = Work("SM_Tool_Scalpel")
    with a.piece("SM_Tool_Scalpel"):
        # a piece of a saw blade: z, back, where the grinding starts, edge, thickness
        rows = [(0.0, -0.0010, 0.0, 0.0010, 0.0010), (0.012, -0.0045, 0.0005, 0.0100, 0.0040), (0.030, -0.0105, 0.0030, 0.0215, 0.0062), (0.055, -0.0170, 0.0070, 0.0318, 0.0078), (0.085, -0.0215, 0.0100, 0.0368, 0.0088),
                (0.115, -0.0235, 0.0110, 0.0365, 0.0092), (0.138, -0.0235, 0.0120, 0.0300, 0.0092), (0.150, -0.0220, 0.0130, 0.0190, 0.0092), (0.200, -0.0180, 0.0130, 0.0175, 0.0092)]
        body = [[(x0, -t / 2, z), (x1, -t / 2, z), (x1, t / 2, z), (x0, t / 2, z)] for z, x0, x1, x2, t in rows]
        edge = [[(x1, -t / 2, z), (x2, 0, z), (x1, t / 2, z)] for z, x0, x1, x2, t in rows]
        with a.fine(1.5):
            a.loft(body, "sc_steel", angle=0.5)
            a.loft(edge, "sc_edge", angle=0.35)
        for k in range(9):                                                                         # its old teeth, now at the back
            z = 0.066 + 0.0098 * k
            u = next(((z - p[0]) / (q[0] - p[0]), p, q) for p, q in zip(rows, rows[1:]) if z <= q[0])
            x = u[1][1] + (u[2][1] - u[1][1]) * u[0]
            a.plate([(x + 0.001, z - 0.0046), (x + 0.001, z + 0.0046), (x - 0.0052, z + 0.0034)], -0.0034, 0.0034, "sc_steel", bevel=0.0)
        a.cyl(0.0056, 0.0105, (-0.006, 0, 0.128), "sc_wire", rot=(PI / 2, 0, 0), segs=8)            # a rivet in the hole of the saw blade
        # handle: an old toothbrush, split and wound
        sh = tk.Shaft([(0.140, 0.0150, 0.0120, -0.004), (0.155, 0.0200, 0.0165, -0.004), (0.190, 0.0225, 0.0185, -0.003), (0.250, 0.0215, 0.0180, 0.0), (0.310, 0.0225, 0.0185, 0.002), (0.360, 0.0190, 0.0150, 0.002), (0.392, 0.0125, 0.0100, 0.001),
                       (0.412, 0.0115, 0.0090, 0.0), (0.430, 0.0165, 0.0090, -0.001), (0.450, 0.0215, 0.0092, -0.002), (0.485, 0.0215, 0.0092, -0.004), (0.502, 0.0150, 0.0080, -0.005), (0.510, 0.0060, 0.0045, -0.005)], square=2.5)
        a.shaft(sh, "sc_plastic", segs=12, step=0.030)
        a.cord(sh, 0.152, 0.198, 0.0042, "sc_wire", segs=10, sides=5, turns=6)
        a.tube([(0.010, -0.020, 0.196), (0.020, -0.024, 0.206), (0.027, -0.020, 0.214)], 0.0036, "sc_wire", segs=4)
        a.wrap(sh, 0.200, 0.352, "sc_tape", wide=0.036, thick=0.0050, turns=4, segs=12)
        P = [sh.at(0.345 - 0.004 * k, 0.9 + 0.30 * k, 0.006 + 0.0035 * k) for k in range(4)]        # the end of the tape came loose
        rows_ = [[p + Vector((0, 0, h)) for h in (-0.015, 0.015)] for p in P]
        for way in (1, -1):
            R = [[p + (P[3] - sh.at(0.33, 1.8, -0.02)).normalized() * 0.0006 * way for p in r] for r in rows_]
            a.grid(R, "sc_tape", lambda i, k: (0.02 * i, 0.03 * k, 0.0), to=lambda p, way=way: Vector((p.x, p.y, 0)) * way)
        for i in range(5):                                                                         # worn bristles
            for j in (-1, 0, 1):
                z, x = 0.438 + 0.0125 * i, j * 0.0118 - 0.003
                lean = Rot(a.rng.uniform(-0.30, 0.30) + (i - 2) * -0.10, 4, "X") @ Rot(j * 0.28 + a.rng.uniform(-0.15, 0.15), 4, "Z")
                h = 0.036 * a.rng.uniform(0.8, 1.05)
                a.box((0.0112, h, 0.0108), Vector((x, -0.0060, z)) + lean.to_3x3() @ Vector((0, -h / 2, 0)), "sc_bristle_b" if (i in (0, 4)) or j == 0 else "sc_bristle", rot=lean, bevel=0.0)
    o = a.split(1024, bake, lambda n, lo, hi: Matrix.Scale(0.17 / hi.z, 4))["SM_Tool_Scalpel"]
    o.matrix_world = Rot(0.5, 4, "Y") @ Matrix.Scale(3, 4)
    tk.studio("Scalpel", (0.35, -1.5, 0.45), (0.12, 0, 0.21), size=(1100, 1000), lens=80)
    o.matrix_world = Rot(PI, 4, "Z") @ Rot(0.5, 4, "Y") @ Matrix.Scale(3, 4)
    tk.studio("Scalpel_back", (0.35, -1.5, 0.45), (-0.12, 0, 0.21), size=(1100, 1000), lens=80)


# ---- organs ---------------------------------------------------------------------------------------------------------
def Liver(a):
    way = lambda g, s=1.0: Rot(g, 4, "Z") @ Rot(0.10 * s, 4, "Y")
    hub = Vector((0.13, 0.0, 0.0))
    parts = [(hub, (0.085, 0.10, 0.060))]
    for g, L, w, h in ((PI - 0.60, 0.185, 0.082, 0.044), (PI + 0.02, 0.225, 0.092, 0.052), (PI + 0.64, 0.165, 0.080, 0.042)):
        parts.append((hub + Vector((cos(g), sin(g), 0)) * L * 0.98, (L, w, h), way(g)))
    parts.append((hub + Vector((0.075, 0.045, 0.0)), (0.085, 0.055, 0.045), way(0.5)))
    a.blob(parts, "og_liver", 720, voxel=0.013, soft=5, shape=lambda p: Vector((p.x, p.y, p.z * (1 + 0.5 * (p.x + 0.2)) - 0.55 * p.y * p.y - 0.25 * min(0.0, p.x) ** 2)))
    a.stub((0.155, -0.030, 0.045), (0.35, -0.35, 0.9), 0.017, 0.045, "og_pipe", segs=8)


def Heart(a):
    parts = [((-0.050, 0, 0), (0.125, 0.105, 0.095)), ((-0.115, -0.012, -0.004), (0.085, 0.062, 0.058)), ((0.050, 0.075, 0.012), (0.070, 0.062, 0.062)), ((0.050, -0.070, 0.022), (0.062, 0.058, 0.058))]
    a.blob(parts, "og_heart", 470, voxel=0.012, soft=5)
    a.stub((0.075, 0.012, 0.020), (1.0, 0.16, 0.42), 0.032, 0.095, "og_pipe", segs=9)
    a.stub((0.085, -0.055, 0.045), (0.75, -0.42, 0.55), 0.021, 0.058, "og_pipe_b", segs=8)
    a.stub((0.090, 0.085, 0.030), (0.75, 0.62, 0.25), 0.019, 0.052, "og_pipe", segs=8)


def Gut(a):
    P, n, dx = [], 6, 0.094
    for i in range(n):                                                                             # it lies in folds
        x, s = (i - (n - 1) / 2) * dx, 1 if i % 2 else -1
        k = 0.100 + 0.014 * sin(i * 2.1)
        P += [(x - 0.004, -s * k, 0.0 + 0.010 * sin(i * 3)), (x + 0.004, s * k, 0.006 * cos(i * 2))]
    P = [(-0.295, -0.030, 0.004)] + P
    top = [(0.205, -0.055, 0.066), (0.120, -0.010, 0.086), (0.030, 0.040, 0.088), (-0.060, 0.020, 0.086), (-0.120, -0.045, 0.084), (-0.185, -0.075, 0.060)]     # and one more loop over them
    P = P + [(0.275, 0.060, 0.030), (0.268, -0.010, 0.056)] + top
    path = g98._curve(P, 3)
    m = len(path)
    a.worm(path, lambda f: 0.0435 * (1 + 0.10 * sin(f * m * 1.9)) * (0.62 if f in (0, 1) else 1.0), "og_gut", segs=7, ends=0.6)


def Stomach(a):
    parts = [((-0.075, 0.015, 0), (0.125, 0.105, 0.092)), ((0.035, 0.0, 0), (0.105, 0.080, 0.075)), ((0.115, -0.035, 0), (0.070, 0.052, 0.050)), ((0.160, -0.005, 0.0), (0.045, 0.036, 0.036))]
    a.blob(parts, "og_stomach", 560, voxel=0.013, soft=7)
    a.stub((-0.150, 0.065, 0.020), (-0.62, 0.75, 0.25), 0.030, 0.070, "og_pipe", segs=9)
    a.stub((0.180, 0.012, 0.004), (0.70, 0.72, 0.05), 0.021, 0.052, "og_pipe", segs=8)
    a.worm([(0.060, -0.060, 0.046), (0.020, -0.066, 0.052), (-0.025, -0.080, 0.050), (-0.075, -0.080, 0.056), (-0.120, -0.066, 0.058), (-0.150, -0.045, 0.060)], [0.006, 0.011, 0.013, 0.013, 0.011, 0.006], "og_heart", segs=5)


def Bladder(a):
    prof = [(-0.262, 0.012), (-0.250, 0.034), (-0.222, 0.062), (-0.175, 0.087), (-0.115, 0.098), (-0.055, 0.093), (-0.005, 0.072), (0.028, 0.046), (0.046, 0.034), (0.064, 0.043), (0.098, 0.066), (0.145, 0.077), (0.190, 0.069), (0.225, 0.047), (0.245, 0.024)]
    at = lambda x: Vector((x, 0.10 * x * x * 4 - 0.030, 0.020 * sin(x * 7)))
    a.worm([at(x) for x, r in prof], [r for x, r in prof], "og_bladder", segs=16, ends=0.5)
    a.worm([(0.042, -0.045, 0.006), (0.050, -0.075, 0.018), (0.066, -0.108, 0.018), (0.090, -0.128, 0.008), (0.118, -0.132, 0.004)], [0.017, 0.012, 0.011, 0.011, 0.013], "og_pipe", segs=7)


def Roe(a):
    A = [((-0.080, 0.0, 0.0), (0.115, 0.088, 0.075)), ((0.085, 0.010, 0.0), (0.100, 0.078, 0.068))]
    a.blob(A, "og_roe", 170, voxel=0.018, soft=5)
    eggs, n = [], 0
    for c, r in A:                                                                                 # spread evenly over both lobes
        for i in range(12):
            z = 1 - 2 * (i + 0.5) / 12
            g = 2.39996 * i + (0.4 if c[0] > 0 else 0.0)
            d = Vector((math.sqrt(1 - z * z) * cos(g), math.sqrt(1 - z * z) * sin(g), z))
            p = Vector(c) + Vector((d.x * r[0], d.y * r[1], d.z * r[2]))
            other = A[1] if c[0] < 0 else A[0]
            q = p - Vector(other[0])
            if (q.x / other[1][0]) ** 2 + (q.y / other[1][1]) ** 2 + (q.z / other[1][2]) ** 2 > 0.92:
                eggs.append((p, Vector((d.x / r[0], d.y / r[1], d.z / r[2])).normalized()))
    for i, (p, d) in enumerate(eggs[:20]):
        R = 0.0500 * (1 + 0.13 * sin(i * 2.7))
        q = Vector((0, 0, 1)).rotation_difference(d).to_matrix().to_4x4() @ Rot(i * 1.3, 4, "Z")
        t, co, rows = bmesh.new(), {}, []
        t.faces.layers.int.new("sharp")
        for th, k in ((0.0, 1), (0.62, 7), (1.20, 7), (1.80, 7)):
            row = []
            for j in range(k):
                u = Vector((sin(th) * cos(2 * PI * j / 7), sin(th) * sin(2 * PI * j / 7), cos(th)))
                v = t.verts.new(u * R)
                co[v] = u
                row.append(v)
            rows.append(row)
        for A_, B_ in zip(rows, rows[1:]):
            for j in range(7):
                f = [B_[j], B_[(j + 1) % 7]] + ([A_[0]] if len(A_) == 1 else [A_[(j + 1) % 7], A_[j]])
                t.faces.new(f).smooth = True
        t.normal_update()
        with exact(a):
            a.add(t, "og_egg", p - d * R * 0.30, q, pc=lambda v: co[v])


def Kidney(a):
    arc = [(0.135 * cos(g), 0.150 * sin(g) - 0.075, 0.0) for g in (PI * k / 6 for k in range(7))]
    r = [0.062, 0.070, 0.074, 0.073, 0.074, 0.070, 0.062]
    a.blob([(p, (q, q, q * 0.84)) for p, q in zip(arc, r)], "og_kidney", 460, voxel=0.012, soft=6)
    a.stub((0.022, -0.015, 0.012), (0.30, -0.95, 0.18), 0.018, 0.075, "og_pipe", segs=8)
    a.stub((-0.022, -0.015, -0.006), (-0.28, -0.95, 0.0), 0.016, 0.060, "og_pipe_b", segs=8)


def Gall(a):
    prof = [(-0.150, 0.030), (-0.138, 0.058), (-0.108, 0.086), (-0.065, 0.101), (-0.015, 0.099), (0.030, 0.082), (0.068, 0.057), (0.096, 0.037), (0.118, 0.026)]
    a.worm([(x, 0.0, 0.012 * sin(x * 9)) for x, r in prof], [r for x, r in prof], "og_gall", segs=16, ends=0.35)
    a.worm(g98._curve([(0.106, 0, 0.010), (0.140, 0.006, 0.012), (0.160, 0.034, 0.014), (0.150, 0.062, 0.016), (0.166, 0.092, 0.012)], 2), lambda f: 0.0225 - 0.008 * f + 0.0035 * (f > 0.9), "og_gall", segs=8, ends=0.3)


ORGANS = {"Liver": (Liver, 0.090), "Heart": (Heart, 0.050), "Gut": (Gut, 0.100), "Stomach": (Stomach, 0.080), "Bladder": (Bladder, 0.090), "Roe": (Roe, 0.070), "Kidney": (Kidney, 0.050), "Gall": (Gall, 0.050)}


def Organs(bake):
    a = Work("SM_Fish_Organs")
    for i, (n, (make, long)) in enumerate(ORGANS.items()):
        with a.piece("SM_Organ_" + n, T((i * 1.1, 0, 1.0))):
            make(a)

    def size(name, lo, hi):
        k = ORGANS[name[9:]][1] / (hi.x - lo.x)
        if max(hi.y - lo.y, hi.z - lo.z) > hi.x - lo.x:
            print("[G163] !! %s is longest across" % name)
        return Matrix.Scale(k, 4) @ T(-(lo + hi) / 2)
    o = a.split(2048, bake, size)
    for i, ob in enumerate(o.values()):                                                            # as they are to each other, then each alone
        ob.matrix_world = T(((i % 4 - 1.5) * 1.15, -(i // 4) * 1.05, 0.33)) @ Matrix.Scale(10, 4)
    tk.studio("Organs", (0, -4.6, 5.2), (0, -0.55, 0.25), size=(1600, 1000), lens=44, energy=0.6)
    for i, ob in enumerate(o.values()):
        ob.matrix_world = T(((i % 4 - 1.5) * 1.15, -(i // 4) * 1.05, 0.33)) @ Matrix.Scale(10 * 0.09 / ORGANS[ob.name[9:]][1], 4) @ Rot(0.5, 4, "Z")
    tk.studio("Organs_same", (0.3, -5.6, 4.7), (0, -0.55, 0.30), size=(1800, 1100), lens=48, energy=0.6)


def Splat(bake):
    a = Work("SM_Splat_Flesh")
    rng = a.rng
    with a.piece("SM_Splat_Flesh"):
        n = 48
        edge = [0.165 * (1 + 0.10 * sin(3 * g + 1) + 0.10 * noise.noise(Vector((cos(g) * 2.2, sin(g) * 2.2, 5.0))) + sum(h * math.exp(-(((g - c + PI) % (2 * PI) - PI) / w) ** 2) for c, h, w in ((0.35, 0.60, 0.24), (1.05, 0.26, 0.26), (1.95, 0.50, 0.25), (2.75, 0.60, 0.22), (3.35, 0.18, 0.22), (3.95, 0.48, 0.28), (4.60, 0.22, 0.20), (5.15, 0.56, 0.24), (5.80, 0.30, 0.22)))) for g in (2 * PI * k / n for k in range(n))]
        def ring(q, z, wave):
            return [Vector((edge[k] * q * cos(2 * PI * k / n), edge[k] * q * sin(2 * PI * k / n), z + wave * noise.noise(Vector((cos(2 * PI * k / n) * 3 * q, sin(2 * PI * k / n) * 3 * q, 2.0))))) for k in range(n)]
        rows = [[Vector((0, 0, 0.0100))], ring(0.55, 0.0085, 0.008), ring(0.90, 0.0118, 0.003), ring(1.0, 0.0, 0.0)]
        a.grid(rows, "sp_flesh", lambda i, k: tuple(rows[i][min(k, len(rows[i]) - 1)]), loop=True, to=lambda p: Vector((0, 0, 1)), crease=3.0)
        for g, d, r in ((0.35, 0.285, 0.020), (1.95, 0.270, 0.026), (2.75, 0.290, 0.014), (3.9, 0.262, 0.022), (5.1, 0.275, 0.017), (5.75, 0.255, 0.012)):       # drops that flew off
            c = Vector((d * cos(g), d * sin(g), 0))
            D = [[c + Vector((0, 0, r * 0.42))], [c + Vector((r * 0.7 * cos(w) * 1.0, r * 0.7 * sin(w), r * 0.34)) for w in (2 * PI * k / 8 for k in range(8))], [c + Vector((r * cos(w), r * sin(w), 0)) for w in (2 * PI * k / 8 for k in range(8))]]
            D = [[c + Rot(g, 3, "Z") @ (Matrix.Diagonal((1.35, 0.9, 1)) @ (p - c)) for p in row] for row in D]
            a.grid(D, "sp_flesh", lambda i, k, D=D: tuple(D[i][min(k, len(D[i]) - 1)]), loop=True, to=lambda p: Vector((0, 0, 1)), crease=3.0)
    o = a.split(512, bake, lambda n, lo, hi: Matrix.Scale(0.12 / max(hi.x - lo.x, hi.y - lo.y), 4) @ T((-(lo.x + hi.x) / 2, -(lo.y + hi.y) / 2, 0)))["SM_Splat_Flesh"]
    o.matrix_world = Matrix.Scale(6, 4)
    tk.studio("Splat", (0, -1.5, 1.4), (0, 0, 0), size=(1000, 800), lens=70, energy=0.35)


# ---- on the player's eyes -------------------------------------------------------------------------------------------
W, H = 1920, 1080


def clouds(seed, power=1.6, low=1.0, stretch=(1.0, 1.0), turn=0.0, size=(1920, 1080)):
    """Soft noise 0..1 over the picture; power: how fast fine detail fades, low: the biggest clouds left out below this many per height"""
    W, H = size
    rng = np.random.default_rng(seed)
    f = np.fft.rfft2(rng.standard_normal((H, W)).astype(np.float32))
    fy, fx = np.meshgrid(np.fft.fftfreq(H) * H, np.fft.rfftfreq(W) * H, indexing="ij")
    c, s = cos(turn), sin(turn)
    k = np.sqrt(((fx * c + fy * s) * stretch[0]) ** 2 + ((-fx * s + fy * c) * stretch[1]) ** 2)
    f *= np.where(k < low, 0, 1 / np.maximum(k, 0.5) ** power)
    n = np.fft.irfft2(f, s=(H, W))
    return np.clip(0.5 + n / n.std() * 0.18, 0, 1).astype(np.float32)


def step(v, a, b):
    t = np.clip((v - a) / (b - a), 0, 1)
    return t * t * (3 - 2 * t)


def save_rgba(rgb, al, name, back=True):
    os.makedirs(JUNK, exist_ok=True)
    px = np.dstack([np.clip(rgb, 0, 1), np.clip(al, 0, 1)]).astype(np.float32)[::-1]                # rows from the bottom, as Blender keeps them
    for path, data in ((os.path.join(JUNK, name + ".png"), px), (os.path.join(LOOK, name + "_seen.png"), None)):
        if data is None:                                                                           # over something like the shore
            y = np.linspace(0, 1, H, dtype=np.float32)[:, None, None]
            sky, sand = np.array((0.62, 0.78, 0.88)), np.array((0.72, 0.62, 0.44))
            bg = np.where(y > 0.5, sky * (0.75 + 0.3 * y), sand * (0.55 + 0.8 * y)) * np.ones((H, W, 1)) * (0.9 + 0.2 * clouds(5)[..., None])
            data = np.dstack([px[..., :3] * px[..., 3:] + bg * (1 - px[..., 3:]), np.ones((H, W))]).astype(np.float32)
        im = bpy.data.images.new("o", W, H, alpha=True)
        im.alpha_mode = "CHANNEL_PACKED"                                                           # the colour below clear pixels stays
        im.pixels.foreach_set(np.clip(data, 0, 1).ravel())
        im.filepath_raw, im.file_format = path, "PNG"
        im.save()
        print("[G163] picture", path)


def Goo(bake):
    rng = np.random.default_rng(163)
    X, Y = np.meshgrid(np.arange(W, dtype=np.float32) / H, np.arange(H, dtype=np.float32) / H)      # y down, one = the height
    wx, wy = (clouds(1, 3.2, 1.5) - 0.5) * 0.07, (clouds(2, 3.2, 1.5) - 0.5) * 0.07
    x, y = X + wx, Y + wy
    K = 0.016
    acc = np.zeros((H, W), np.float32)

    def ball(cx, cy, r, sx=1.0, sy=1.0):
        d = np.sqrt(((x - cx) / sx) ** 2 + ((y - cy) / sy) ** 2) - r
        np.add(acc, np.exp(np.clip(-d / K, -40, 40)), out=acc)

    def rod(ax, ay, bx, by, r0, r1):
        px, py, dx, dy = x - ax, y - ay, bx - ax, by - ay
        t = np.clip((px * dx + py * dy) / (dx * dx + dy * dy + 1e-9), 0, 1)
        d = np.sqrt((px - dx * t) ** 2 + (py - dy * t) ** 2) - (r0 + (r1 - r0) * t)
        np.add(acc, np.exp(np.clip(-d / K, -40, 40)), out=acc)
    A = W / H
    # where it hit: big at the upper left, smaller on the right and below; arms fly away from there
    for cx, cy, r, arms in ((0.30, 0.24, 0.185, 15), (1.52, 0.20, 0.120, 11), (1.60, 0.86, 0.135, 11), (0.17, 0.90, 0.105, 9), (0.93, 0.02, 0.075, 6)):
        ball(cx, cy, r)
        for _ in range(4):
            g, q = rng.uniform(0, 2 * PI), r * rng.uniform(0.6, 1.0)
            ball(cx + q * cos(g), cy + q * sin(g), r * rng.uniform(0.35, 0.6))
        for i in range(arms):
            g = 2 * PI * (i + rng.uniform(-0.3, 0.3)) / arms
            L = r * rng.uniform(1.25, 2.3)
            ex, ey = cx + L * cos(g), cy + L * sin(g)
            rod(cx, cy, ex, ey, r * 0.24, r * rng.uniform(0.03, 0.07))
            ball(ex, ey, r * rng.uniform(0.07, 0.15))
            if rng.random() < 0.75:
                q = L + r * rng.uniform(0.35, 1.1)
                ball(cx + q * cos(g), cy + q * sin(g), r * rng.uniform(0.04, 0.12), 1.0, 1.0)
    for cx, cy, L, r in ((0.17, 0.36, 0.40, 0.021), (0.27, 0.42, 0.27, 0.027), (0.385, 0.38, 0.47, 0.019), (0.47, 0.30, 0.20, 0.017), (1.45, 0.30, 0.33, 0.020), (1.56, 0.29, 0.21, 0.025), (1.63, 0.26, 0.42, 0.016), (0.92, 0.07, 0.17, 0.016),
                         (0.07, 0.25, 0.30, 0.020)):                                                # it runs down
        rod(cx, cy, cx + rng.uniform(-0.01, 0.01), cy + L, r * 1.5, r * 0.62)
        ball(cx, cy + L, r * 1.55, 1.0, 1.25)
    for _ in range(46):                                                                            # small drops, few in the middle
        cx, cy = rng.uniform(0, A), rng.uniform(0, 1)
        if ((cx - A / 2) / 0.62) ** 2 + ((cy - 0.55) / 0.36) ** 2 > rng.uniform(0.5, 1.2):
            ball(cx, cy, rng.uniform(0.004, 0.016), 1.0, rng.uniform(1.0, 1.4))
    sd = -K * np.log(np.maximum(acc, 1e-17))                                                       # below 0 = inside
    t, t2 = np.clip(-sd / 0.030, 0, 1), 1 - np.exp(-np.maximum(-sd, 0) / 0.055)
    lump = clouds(3, 3.0, 3.0)
    h = np.sqrt(1 - (1 - t) ** 2) * 0.022 + t2 * 0.040 + t2 * 0.075 * lump
    gy, gx = np.gradient(h * H)
    n = np.dstack([-gx, -gy, np.ones_like(gx)])
    n /= np.linalg.norm(n, axis=2, keepdims=True)
    dot = lambda *l: np.clip((n * (np.array(l, np.float32) / np.linalg.norm(l))).sum(2), 0, 1)
    c = lambda s: np.array([int(s[i:i + 2], 16) / 255 for i in (0, 2, 4)], np.float32)
    mix = lambda a, b, f: a + (b - a) * f[..., None]
    light = dot(-0.45, -0.65, 0.62)
    col = mix(c("3F5A08"), c("8FB012"), step(light, 0.10, 0.62))
    col = mix(col, c("C9DB2E"), step(light, 0.55, 0.95) * (0.55 + 0.45 * lump))
    col = mix(col, c("6E7F0C"), step(clouds(4, 1.8, 3.0), 0.55, 0.75) * 0.45)
    col = mix(col, c("F0F27A"), dot(0.55, 0.70, 0.30) ** 3 * 0.75)                                    # light that went through comes out below
    col = mix(col, c("31480A"), step(-sd, 0.0075, 0.0) * 0.75)                                        # a dark line round it
    for _ in range(90):                                                                            # bubbles
        bx, by, r = rng.uniform(0, A), rng.uniform(0, 1), rng.uniform(0.003, 0.010)
        i0, i1, j0, j1 = (int(np.clip(v * H, 0, m)) for v, m in ((by - 2 * r, H), (by + 2 * r, H), (bx - 2 * r, W), (bx + 2 * r, W)))
        if i1 <= i0 or j1 <= j0 or sd[min(int(by * H), H - 1), min(int(bx * H), W - 1)] > -0.02:
            continue
        s = np.s_[i0:i1, j0:j1]
        d = np.hypot(X[s] - bx, Y[s] - by) / r
        col[s] = mix(col[s], c("4E6A0A"), step(np.abs(d - 0.92), 0.22, 0.05) * 0.7)
        col[s] = mix(col[s], c("FBFFD2"), step(np.hypot(X[s] - bx + 0.38 * r, Y[s] - by + 0.38 * r) / r, 0.34, 0.12))
    gleam = np.maximum(step(dot(-0.40, -0.62, 0.70) ** 26, 0.50, 0.72), 0.55 * step(dot(-0.15, -0.30, 0.95) ** 90, 0.50, 0.85) * step(lump, 0.45, 0.6)) * step(-sd, 0.004, 0.009)
    col = mix(col, c("FFFFF0"), gleam * 0.95)
    al = step(-sd, -0.0012, 0.0012) * (0.80 + 0.18 * step(-sd, 0.0, 0.04))
    # a thin smeared film between the blobs, thinnest in the middle
    mid = np.hypot((X - A / 2) / 0.80, (Y - 0.54) / 0.48)
    film = step(clouds(6, 1.9, 1.2) + 0.32 * (mid - 0.75) + 0.30 * np.exp(-np.maximum(sd, 0) / 0.05), 0.40, 0.72)
    fa = film * (0.16 + 0.34 * step(mid, 0.2, 1.2)) * (0.75 + 0.5 * clouds(7, 1.4, 6.0, (0.25, 1.0), 1.25))
    fcol = mix(c("7E9A1A"), c("C6D65A"), clouds(8, 1.5, 4.0))
    out = al + fa * (1 - al)
    rgb = (col * al[..., None] + fcol * (fa * (1 - al))[..., None]) / np.maximum(out, 1e-4)[..., None]
    save_rgba(np.where(out[..., None] > 0.002, rgb, c("8FA81E")), out, "T_View_Goo")


def Soot(bake):
    rng = np.random.default_rng(64)
    X, Y = np.meshgrid(np.arange(W, dtype=np.float32) / H, np.arange(H, dtype=np.float32) / H)
    A = W / H
    big, mid_, fine = clouds(11, 1.9, 1.0), clouds(12, 1.5, 4.0), clouds(13, 1.0, 20.0)
    r = (np.abs((X - A / 2) / (A / 2)) ** 2.6 + np.abs((Y - 0.5) / 0.5) ** 2.6) ** (1 / 2.6)         # 0 in the middle, 1 at the edges
    al = step(r + 0.62 * (big - 0.5) + 0.26 * (mid_ - 0.5), 0.74, 1.10) * (0.80 + 0.45 * (mid_ - 0.2))
    al = np.maximum(al, step(r + 0.9 * (big - 0.5) + 0.5 * (mid_ - 0.5), 0.50, 1.15) * 0.42)
    for cx, cy, L, w, g, k in ((0.20, 0.20, 0.24, 0.085, -0.6, 0.85), (1.60, 0.16, 0.25, 0.080, 0.5, 0.80), (1.63, 0.80, 0.24, 0.100, -0.7, 0.88), (0.16, 0.82, 0.22, 0.090, 0.6, 0.85), (0.75, 0.03, 0.24, 0.055, 0.08, 0.7), (1.16, 0.98, 0.26, 0.050, -0.06, 0.7),
                               (0.46, 0.10, 0.11, 0.030, 0.9, 0.55), (1.36, 0.88, 0.12, 0.032, -0.8, 0.6)):                    # smudges: rubbed, with the marks of what rubbed them
        c, s = cos(g), sin(g)
        u, v = ((X - cx) * c + (Y - cy) * s) / L, (-(X - cx) * s + (Y - cy) * c) / w
        v = v + 0.35 * u * u
        d = np.hypot(u, v) + 0.9 * (mid_ - 0.5)
        lines = clouds(int(cx * 100) + 31, 1.4, 5.0, (1.0, 0.10), g)
        al = np.maximum(al, step(d, 1.05, 0.35) * k * (0.45 + 1.0 * step(lines, 0.30, 0.62)))
    for (cx, cy, g) in ((0.325, 0.36, 1.0), (1.42, 0.30, 2.0)):                                        # four fingers wiped some of it away
        c, s = cos(g), sin(g)
        for i in range(4):
            u, v = (X - cx) * c + (Y - cy) * s, -(X - cx) * s + (Y - cy) * c - (i - 1.5) * 0.040
            v = v + 0.5 * u * u
            m = step(np.abs(v) + 0.012 * (mid_ - 0.5), 0.018, 0.010) * step(np.abs(u + 0.01 * i) + 0.05 * (mid_ - 0.5), 0.17, 0.10)
            al = al * (1 - 0.72 * m)
    al = np.maximum(al * (0.86 + 0.35 * (fine - 0.35)), 0)
    for _ in range(170):                                                                           # flakes
        g, q = rng.uniform(0, 2 * PI), rng.uniform(0.45, 1.15) ** 0.6
        cx, cy, rr = A / 2 + cos(g) * q * A / 2, 0.5 + sin(g) * q * 0.5, 0.0010 + 0.0050 * rng.random() ** 5
        i0, i1, j0, j1 = (int(np.clip(v * H, 0, m)) for v, m in ((cy - 3 * rr, H), (cy + 3 * rr, H), (cx - 3 * rr, W), (cx + 3 * rr, W)))
        if i1 > i0 and j1 > j0:
            s = np.s_[i0:i1, j0:j1]
            al[s] = np.maximum(al[s], step(np.hypot((X[s] - cx) * rng.uniform(0.6, 1.4), Y[s] - cy) / rr + 1.2 * (mid_[s] - 0.5), 1.25, 0.70) * rng.uniform(0.6, 0.95))
    tone = step(clouds(15, 1.4, 6.0), 0.30, 0.80)[..., None]
    rgb = np.array((0.035, 0.030, 0.028)) + (np.array((0.145, 0.118, 0.098)) - 0.03) * tone * (1.15 - 0.6 * np.clip(al, 0, 1)[..., None])
    save_rgba(rgb.astype(np.float32), np.clip(al, 0, 0.97), "T_View_Soot")


# ---- what is painted on the board -------------------------------------------------------------------------------------
CATCH = os.path.join(kit.ROOT, "Content", "Data", "DT_SeaCatch.csv")
FONT = os.path.join(kit.ROOT, "Content", "UI", "Theme", "ConceptC", "Fonts", "BarlowCondensed-SemiBold.ttf")
CW, CH = 4096, 2048                                                                                # drawn at twice the size of the texture
MX, MY = CW / PANEL_W, CH / PANEL_H                                                                # pixels per metre: the texture is squeezed in height
SHEET_Y = PANEL_Y - 0.0060
SIDES = {"Mackerel": "MackerelB", "Snapper": "SnapperB"}                                           # rows whose model has another name


def fishes():
    import csv
    with open(CATCH, encoding="utf-8-sig", newline="") as f:
        rows = [r for r in csv.DictReader(f) if r["Tier"] != "Junk" and float(r["AverageKg"]) > 0]
    rows.sort(key=lambda r: float(r["AverageKg"]))
    return [(SIDES.get(r["---"], r["---"]), r["DisplayName"], ("%g" % float(r["AverageKg"])).replace(".", ",") + " kg") for r in rows]


def image(path, linear=True):
    """Rows from the top"""
    im = bpy.data.images.load(path)
    im.colorspace_settings.name = "Non-Color" if linear else "sRGB"
    im.alpha_mode = "CHANNEL_PACKED"
    w, h = im.size
    x = np.empty(w * h * 4, np.float32)
    im.pixels.foreach_get(x)
    bpy.data.images.remove(im)
    return x.reshape(h, w, 4)[::-1].copy()


def store(a, path):
    im = bpy.data.images.new("o", a.shape[1], a.shape[0], alpha=False)
    im.colorspace_settings.name = "Non-Color"
    im.pixels.foreach_set(np.dstack([np.clip(a, 0, 1), np.ones(a.shape[:2])]).astype(np.float32)[::-1].ravel())
    im.filepath_raw, im.file_format = path, "PNG"
    im.save()
    print("[G163] picture", path)


def gauss(a, sx, sy=None):
    fy, fx = np.fft.fftfreq(a.shape[0])[:, None], np.fft.rfftfreq(a.shape[1])[None]
    return np.fft.irfft2(np.fft.rfft2(a) * np.exp(-2 * PI ** 2 * ((fx * sx) ** 2 + (fy * (sy or sx)) ** 2)), s=a.shape).astype(np.float32)


def sample(a, x, y):
    h, w = a.shape[:2]
    x, y = np.clip(x, 0, w - 1.001), np.clip(y, 0, h - 1.001)
    i, j = x.astype(int), y.astype(int)
    u, v = x - i, y - j
    if a.ndim == 3:
        u, v = u[..., None], v[..., None]
    return (a[j, i] * (1 - u) + a[j, i + 1] * u) * (1 - v) + (a[j + 1, i] * (1 - u) + a[j + 1, i + 1] * u) * v


def fitted(a, w, h):
    """To w x h pixels, the mean of what each one covers"""
    k = max(1, int(math.ceil(max(a.shape[1] / w, a.shape[0] / h))))
    yy, xx = np.mgrid[0:h * k, 0:w * k]
    b = sample(a, (xx + 0.5) * a.shape[1] / (w * k) - 0.5, (yy + 0.5) * a.shape[0] / (h * k) - 0.5)
    return b.reshape((h, k, w, k) + a.shape[2:]).mean((1, 3)).astype(np.float32)


def side(name):
    """The fish from the side, nose to the left, clear behind: the fish modeller's picture, or one taken here from his model"""
    path = os.path.join(OUT, "Side", name + ".png")
    if os.path.exists(path):
        return image(path)
    fbx = next((p for p in (os.path.join(OUT, n % name) for n in ("SM_Fish_%s.fbx", "SM_%s.fbx")) if os.path.exists(p)), None)
    if not fbx:
        print("[G163] !! no picture and no model of", name)
        return None
    bpy.ops.wm.read_factory_settings(use_empty=True)
    sc = bpy.context.scene
    bpy.ops.import_scene.fbx(filepath=fbx)
    m = bpy.data.materials.new("f")
    m.use_nodes = True
    nt = m.node_tree
    b, t = next(x for x in nt.nodes if x.type == "BSDF_PRINCIPLED"), nt.nodes.new("ShaderNodeTexImage")
    skin = next((p for p in (os.path.join(OUT, "Textures", n % name) for n in ("T_Fish_%s_BC.png", "T_%s_BC.png")) if os.path.exists(p)), None)
    if skin:
        t.image = bpy.data.images.load(skin)
        nt.links.new(t.outputs[0], b.inputs["Base Color"])
    b.inputs["Roughness"].default_value = 0.7
    obs = [o for o in sc.objects if o.type == "MESH" and not o.name.startswith("UCX")]
    for o in obs:
        for i in range(len(o.data.materials)):
            o.data.materials[i] = m
    bpy.context.view_layer.update()
    P = [o.matrix_world @ v.co for o in obs for v in o.data.vertices]
    lo, hi = (Vector([f(p[i] for p in P) for i in range(3)]) for f in (min, max))
    mid, L = (lo + hi) / 2, hi.x - lo.x
    c = bpy.data.objects.new("c", bpy.data.cameras.new("c"))                                        # the nose is at +x: seen from +y it points to the left
    c.data.type, c.data.ortho_scale = "ORTHO", L * 1.04
    c.matrix_world = T(mid + Vector((0, 20, 0))) @ Vector((0, 1, 0)).to_track_quat("Z", "Y").to_matrix().to_4x4()
    sc.collection.objects.link(c)
    sc.camera = c
    c.data.clip_end = 100
    sun = bpy.data.objects.new("s", bpy.data.lights.new("s", "SUN"))
    sun.data.energy, sun.data.angle = 2.6, 0.5
    sun.matrix_world = Vector((0.35, 0.9, 0.9)).to_track_quat("Z", "Y").to_matrix().to_4x4()
    sc.collection.objects.link(sun)
    sc.world = bpy.data.worlds.new("w")
    sc.world.use_nodes = True
    nw = sc.world.node_tree
    g = next((x for x in nw.nodes if x.type == "BACKGROUND"), None)
    if g is None:
        g, o = nw.nodes.new("ShaderNodeBackground"), nw.nodes.new("ShaderNodeOutputWorld")
        nw.links.new(g.outputs[0], o.inputs[0])
    g.inputs[0].default_value, g.inputs[1].default_value = (1, 1, 1, 1), 0.55
    sc.render.engine = "CYCLES"
    kit._gpu(sc)
    sc.cycles.samples, sc.cycles.use_denoising, sc.render.film_transparent = 48, True, True
    sc.view_settings.view_transform = "Standard"
    sc.render.resolution_x, sc.render.resolution_y = 1400, max(64, int(1400 * (hi.z - lo.z) / L / 1.0 + 60))
    sc.render.image_settings.file_format, sc.render.image_settings.color_mode = "PNG", "RGBA"
    sc.render.filepath = os.path.join(LOOK, "Side_%s.png" % name)
    bpy.ops.render.render(write_still=True)
    return image(sc.render.filepath)


def painted(im, w, h_max, seed):
    """A photograph becomes sign painting: a pale ground, five flat colours, a dark line -> colour, cover (CW x CH pixels)"""
    al = im[..., 3]
    ys, xs = np.where(al > 0.3)
    im = im[ys.min():ys.max() + 1, xs.min():xs.max() + 1]
    k = min(w * MX / im.shape[1], h_max * MX / im.shape[0])
    q, pad = max(8, int(im.shape[1] * k)), 40
    big = fitted(im, q, max(8, int(im.shape[0] * k)))                                                # square pixels first
    big = np.pad(big, ((pad, pad), (pad, pad), (0, 0)))
    a = big[..., 3]
    m = gauss(a, 3.0)
    rgb = np.dstack([gauss(big[..., i] * a, 3.2) / np.maximum(gauss(a, 3.2), 1e-3) for i in range(3)])
    inside = m > 0.5
    px = rgb[inside]
    grey = px.mean(1, keepdims=True)
    lo, hi = np.percentile(grey, (3, 97))
    f = lambda v: np.clip((v - v.mean(-1, keepdims=True)) * 1.45 + (v.mean(-1, keepdims=True) - lo) / max(hi - lo, 0.05) * 0.74 + 0.16, 0, 1)
    rgb, px = f(rgb), f(px)
    rng = np.random.default_rng(seed)
    order = np.argsort(px.mean(1))
    C = px[order[(np.linspace(0.04, 0.96, 5) * (len(px) - 1)).astype(int)]]
    few = px[rng.choice(len(px), min(20000, len(px)), False)]
    for _ in range(14):
        n = ((few[:, None] - C[None]) ** 2).sum(2).argmin(1)
        C = np.array([few[n == i].mean(0) if (n == i).any() else C[i] for i in range(5)])
    d = ((few[:, None] - C[None]) ** 2).sum(2).min(1)                                               # and one for what is unlike all the rest: the eye
    C = np.vstack([C, np.median(few[d > np.percentile(d, 98.5)], axis=0)])
    lab = ((rgb[:, :, None] - C[None, None]) ** 2).sum(3).argmin(2)
    soft = np.stack([gauss((lab == i).astype(np.float32), 3.4 if i < 5 else 2.0) * (1.0 if i < 5 else 1.25) for i in range(6)])
    lab = soft.argmax(0)                                                                           # cut with a brush, not with a knife
    col = C[lab].astype(np.float32)
    hand = col * (0.90 + 0.20 * clouds(seed, 1.4, 3.0, (1.0, 0.16), 0.0, (col.shape[1], col.shape[0]))[..., None])
    sm = np.dstack([gauss(col[..., i], 2.2) for i in range(3)]).mean(2)
    gy, gx = np.gradient(sm)
    inner = step(np.hypot(gx, gy), 0.020, 0.042) * step(m, 0.6, 0.9)                                  # lines between far apart colours only
    wob = (clouds(seed + 1, 2.4, 2.0, (1.0, 1.0), 0.0, (col.shape[1], col.shape[0])) - 0.5) * 0.30
    dark, cream = np.array((0.075, 0.085, 0.095)), np.array((0.90, 0.86, 0.74))
    out = hand * (1 - 0.75 * inner[..., None]) + dark * (0.75 * inner[..., None])
    wide, line_ = gauss(a, 9.0), gauss(a, 5.0)
    body = step(m, 0.42 + wob * 0.3, 0.58 + wob * 0.3)
    edge = step(line_, 0.16 + wob * 0.4, 0.26 + wob * 0.4)                                            # the dark outline
    halo = step(wide, 0.055 + wob * 0.12, 0.10 + wob * 0.12)                                          # the pale ground sticks out round it
    c = cream[None, None] * np.ones_like(out)
    c = c * (1 - edge[..., None]) + dark * edge[..., None]
    c = c * (1 - body[..., None]) + out * body[..., None]
    H_ = int(round(c.shape[0] * MY / MX))
    return fitted(np.dstack([c, halo]), c.shape[1], H_)


def lettering(items):
    """items: (text, x, y of its foot, size, colour 0..2, room or 0), metres from the upper left of the panel. Every letter stands a little askew -> three masks"""
    bpy.ops.wm.read_factory_settings(use_empty=True)
    sc = bpy.context.scene
    font, rng = bpy.data.fonts.load(FONT), np.random.default_rng(7)
    mats = []
    for c in ((1, 0, 0, 1), (0, 1, 0, 1), (0, 0, 1, 1)):
        m = bpy.data.materials.new("g")
        m.use_nodes = True
        m.node_tree.nodes.clear()
        e, o = m.node_tree.nodes.new("ShaderNodeEmission"), m.node_tree.nodes.new("ShaderNodeOutputMaterial")
        e.inputs[0].default_value = c
        m.node_tree.links.new(e.outputs[0], o.inputs[0])
        mats.append(m)
    root = bpy.data.objects.new("squeeze", None)
    root.scale = (1, MY / MX, 1)
    sc.collection.objects.link(root)

    def letter(s, size, mat=0):
        c = bpy.data.curves.new("t", "FONT")
        c.body, c.size, c.font, c.offset = s, size, font, size * 0.010
        c.materials.append(mats[mat])
        o = bpy.data.objects.new("t", c)
        sc.collection.objects.link(o)
        return o

    def wide(s, size):
        o = letter(s, size)
        bpy.context.view_layer.update()
        w = max(p[0] for p in o.bound_box)
        bpy.data.objects.remove(o)
        return w
    for s, x, y, size, col, room in items:
        w = wide(s, size) * 1.045
        if room and w > room:
            size, w = size * room / w, room
        if x < 0:                                                                                  # in the middle
            x = (PANEL_W - w) / 2
        for i, ch in enumerate(s):
            if ch == " ":
                continue
            at = (wide(s[:i + 1], size) - wide(ch, size)) * 1.045
            o = letter(ch, size * rng.uniform(0.975, 1.03), col)
            o.parent = root
            o.location = (x + at, -y + size * rng.uniform(-0.014, 0.014), 0)
            o.rotation_euler = (0, 0, rng.uniform(-0.030, 0.030))
    c = bpy.data.objects.new("c", bpy.data.cameras.new("c"))
    c.data.type, c.data.ortho_scale = "ORTHO", PANEL_W
    c.location = (PANEL_W / 2, -PANEL_H / 2 * MY / MX, 1)
    sc.collection.objects.link(c)
    sc.camera = c
    sc.render.engine = "CYCLES"
    kit._gpu(sc)
    sc.cycles.samples, sc.cycles.use_denoising = 16, False
    sc.view_settings.view_transform = "Standard"
    sc.render.resolution_x, sc.render.resolution_y = CW, CH
    sc.render.filepath = os.path.join(LOOK, "sheet_letters.png")
    bpy.ops.render.render(write_still=True)
    return image(sc.render.filepath)[..., :3]


def strokes(lines):
    """Brush lines: ((points in metres), half width) -> mask"""
    yy, xx = np.mgrid[0:CH, 0:CW].astype(np.float32)
    X, Y, out = (xx + 0.5) / MX, (yy + 0.5) / MY, np.zeros((CH, CW), np.float32)
    for pts, r in lines:
        for i, ((ax, ay), (bx, by)) in enumerate(zip(pts, pts[1:])):
            dx, dy = bx - ax, by - ay
            t = np.clip(((X - ax) * dx + (Y - ay) * dy) / (dx * dx + dy * dy), 0, 1)
            f = (i + t) / (len(pts) - 1)
            rr = r * (0.65 + 0.55 * np.sin(PI * np.clip(f * 0.9 + 0.08, 0, 1)))
            out = np.maximum(out, np.clip((rr - np.hypot(X - ax - dx * t, Y - ay - dy * t)) * MY + 0.5, 0, 1))
    return out


def sheet_plane():
    """1.504 x 1.104 m, 6 mm before the panel, not quite flat; its rim lies under the frame"""
    nx, nz, g = 10, 7, 0.002
    P = [[(-PANEL_W / 2 - g + (PANEL_W + 2 * g) * i / nx, PANEL_Z - g + (PANEL_H + 2 * g) * k / nz) for i in range(nx + 1)] for k in range(nz + 1)]
    co = [(x, SHEET_Y + 0.0022 * noise.noise(Vector((x * 3.1, z * 3.1, 4.0))), z) for row in P for x, z in row]
    fs = [(k * (nx + 1) + i, k * (nx + 1) + i + 1, (k + 1) * (nx + 1) + i + 1, (k + 1) * (nx + 1) + i) for k in range(nz) for i in range(nx)]
    me = bpy.data.meshes.new("SM_FishBoard_Sheet")
    me.from_pydata(co, [], fs)
    uv = me.uv_layers.new(name="UVMap")
    for l in me.loops:
        x, _, z = me.vertices[l.vertex_index].co
        uv.data[l.index].uv = ((x + PANEL_W / 2 + g) / (PANEL_W + 2 * g), (z - PANEL_Z + g) / (PANEL_H + 2 * g))
    for n, t in (("pc", "FLOAT_VECTOR"), ("pr", "FLOAT")):
        at = me.attributes.new(n, t, "POINT")
        for i, v in enumerate(me.vertices):
            if n == "pc":
                at.data[i].vector = (v.co.x, v.co.z, 0.0)
            else:
                at.data[i].value = 0.5
    for p in me.polygons:
        p.use_smooth = True
    return me


def bare_panel():
    """Colour, normal and roughness of the board's own dark paint, laid out for the sheet"""
    bpy.ops.wm.read_factory_settings(use_empty=True)
    sc = bpy.context.scene
    me = sheet_plane()
    ob = bpy.data.objects.new("p", me)
    sc.collection.objects.link(ob)
    m = kit._material("fb_panel")
    me.materials.append(m)
    bpy.context.view_layer.objects.active = ob
    ob.select_set(True)
    sc.render.engine = "CYCLES"
    kit._gpu(sc)
    sc.cycles.samples = 8
    nt = m.node_tree
    bs, end = next(x for x in nt.nodes if x.type == "BSDF_PRINCIPLED"), next(x for x in nt.nodes if x.type == "OUTPUT_MATERIAL")
    t, em, res = nt.nodes.new("ShaderNodeTexImage"), nt.nodes.new("ShaderNodeEmission"), []
    nt.nodes.active = t
    for kind, w, h in (("Base Color", CW, CH), ("Roughness", 1024, 512), ("N", 1024, 512)):
        im = t.image = bpy.data.images.new("b", w, h)
        im.colorspace_settings.name = "sRGB" if kind == "Base Color" else "Non-Color"
        if kind == "N":
            nt.links.new(bs.outputs[0], end.inputs[0])
            bpy.ops.object.bake(type="NORMAL", normal_space="TANGENT", normal_r="POS_X", normal_g="NEG_Y", normal_b="POS_Z")
        else:
            nt.links.new(bs.inputs[kind].links[0].from_socket, em.inputs[0])
            nt.links.new(em.outputs[0], end.inputs[0])
            bpy.ops.object.bake(type="EMIT")
        x = np.empty(w * h * 4, np.float32)
        im.pixels.foreach_get(x)
        res.append(x.reshape(h, w, 4)[::-1, :, :3].copy())
    return res


def Sheet(bake):
    F = fishes()
    print("[G163] sheet:", " | ".join("%s %s" % f[1:] for f in F))
    rows = (len(F) + 1) // 2
    top, high = 0.205, (PANEL_H - 0.205 - 0.020) / rows
    colx, fw = (0.050, 0.785), 0.300
    items = [("ORTALAMA KİLOLAR", -1, 0.142, 0.128, 1, 0)]
    pics = []
    for i, (name, title, kg) in enumerate(F):
        x, y = colx[i // rows], top + high * (i % rows)
        items.append((title, x + fw + 0.026, y + high * 0.44, 0.087, 0, 0.345))
        items.append((kg, x + fw + 0.028, y + high * 0.89, 0.100, 1, 0.345))
        im = side(name)
        if im is not None:
            pics.append((painted(im, fw, high * 0.86, 40 + i * 3), x + fw / 2, y + high * 0.50))
    L = lettering(items)
    base, rough, nrm = bare_panel()
    size = (CW, CH)
    # the hand: letters a little out of line, their edges uneven
    yy, xx = np.mgrid[0:CH, 0:CW].astype(np.float32)
    dx = (clouds(21, 2.2, 5.0, size=size) - 0.5) * 22 + (clouds(22, 1.2, 60.0, size=size) - 0.5) * 7
    dy = (clouds(23, 2.2, 5.0, size=size) - 0.5) * 16 + (clouds(24, 1.2, 60.0, size=size) - 0.5) * 6
    L = sample(L, xx + dx, yy + dy)
    brush = strokes([(((0.440, 0.173), (0.72, 0.167), (1.060, 0.175)), 0.0050), (((0.760, 0.235), (0.763, 0.55), (0.757, 0.83), (0.761, 1.055)), 0.0024)]
                    + [(((x + 0.02, top + high * k + 0.004), (x + 0.33, top + high * k + 0.001), (x + 0.655, top + high * k + 0.005)), 0.0016) for x in colx for k in range(1, rows)])
    brush = sample(brush, xx + dx, yy + dy)
    # worn: dry streaks of the brush and places where it was wiped or rained on
    streak, patch, fine = clouds(31, 1.1, 8.0, (1.0, 0.07), 0.0, size), clouds(32, 1.8, 2.0, size=size), clouds(33, 0.8, 40.0, size=size)
    hold = step(streak * 0.55 + patch * 0.45 + (fine - 0.5) * 0.25, 0.315, 0.385)
    tone = 0.86 + 0.22 * streak
    out = base.copy()

    keep = np.maximum(step(streak * 0.55 + patch * 0.45 + (fine - 0.5) * 0.25, 0.235, 0.305), 0.45)       # letters stay readable from 2 m
    near = step(gauss(L.max(2), 10.0), 0.02, 0.10)                                                  # no bare wood right behind them
    chips = step(gauss(base[..., 0] - base[..., 2], 3.0), 0.0, 0.06) * near
    calm = np.median(base.reshape(-1, 3)[::97], axis=0)
    out = out * (1 - 0.85 * chips[..., None]) + calm * (0.85 * chips[..., None])

    def put(cover, colour, k=0.94, wear=None):
        nonlocal out
        a = (np.clip(cover, 0, 1) * k * (hold if wear is None else wear))[..., None]
        c = np.array(colour, np.float32) * tone[..., None] if len(np.shape(colour)) == 1 else colour * tone[..., None]
        out = out * (1 - a) + c * a
    white, ochre = (0.925, 0.895, 0.800), (0.915, 0.650, 0.215)
    dust = gauss(L.max(2), 14.0) * 0.10 * step(patch, 0.35, 0.65)                                    # old chalk round the letters
    put(dust, white, 1.0)
    paint_all = np.zeros((CH, CW), np.float32)
    for p, cx, cy in pics:
        h, w = p.shape[:2]
        x0, y0 = int(cx * MX - w / 2), int(cy * MY - h / 2)
        full, cov = np.zeros((CH, CW, 3), np.float32), np.zeros((CH, CW), np.float32)
        a, b, c, d = max(0, y0), min(CH, y0 + h), max(0, x0), min(CW, x0 + w)
        full[a:b, c:d], cov[a:b, c:d] = p[a - y0:b - y0, c - x0:d - x0, :3], p[a - y0:b - y0, c - x0:d - x0, 3]
        put(cov, full, 0.97, wear=np.maximum(keep, 0.62))
        paint_all = np.maximum(paint_all, cov)
    put(brush, ochre, 0.70)
    put(L[..., 0], white, wear=keep)
    put(L[..., 1], ochre, wear=keep)
    paint_all = np.maximum(paint_all, np.maximum(L.max(2), brush)) * hold
    half = lambda a, k: a.reshape((a.shape[0] // k, k, a.shape[1] // k, k) + a.shape[2:]).mean((1, 3))
    tex = os.path.join(OUT, "Textures")
    os.makedirs(tex, exist_ok=True)
    bc = half(out, 2)
    if bake:
        store(bc, os.path.join(tex, "T_FishBoard_Sheet_BC.png"))
        n = nrm * 2 - 1                                                                            # the paint lies on the wood: a low step at its edges
        gy, gx = np.gradient(half(gauss(paint_all, 3.0), 4))
        n = np.dstack([n[..., 0] - gx * 0.55, n[..., 1] - gy * 0.55, n[..., 2]])                    # green looks down (DirectX), as in the other sets
        store(n / np.linalg.norm(n, axis=2, keepdims=True) * 0.5 + 0.5, os.path.join(tex, "T_FishBoard_Sheet_N.png"))
        r = rough[..., 0] * (1 - half(paint_all, 4)) + 0.62 * half(paint_all, 4)
        store(np.dstack([np.ones_like(r), r, np.zeros_like(r)]), os.path.join(tex, "T_FishBoard_Sheet_ORM.png"))
    store(bc, os.path.join(LOOK, "Sheet.png"))
    # the plane, and the finished board
    bpy.ops.wm.read_factory_settings(use_empty=True)
    tk.OUT = OUT
    me = sheet_plane()
    for k in ("pc", "pr"):
        me.attributes.remove(me.attributes[k])
    ob = bpy.data.objects.new("SM_FishBoard_Sheet", me)
    bpy.context.scene.collection.objects.link(ob)
    me.materials.append(bpy.data.materials.new("M_FishBoard_Sheet"))
    report(ob)
    if bake:
        export(ob, "SM_FishBoard_Sheet")
        bpy.data.objects.remove(ob)
        tk.baked("SM_FishBoard")
        tk.baked("SM_FishBoard_Sheet")
        tk.studio("Board_full", (-0.55, -2.35, 1.62), (0, 0, 1.42), size=(1500, 1200), lens=32, energy=0.8)


MAKE = {"scale": Scale, "board": Board, "scalpel": Scalpel, "organs": Organs, "splat": Splat, "sheet": Sheet, "goo": Goo, "soot": Soot}

if __name__ == "__main__":
    kit.OUT, kit.TEX = OUT, os.path.join(OUT, "Textures")
    tk.OUT = OUT
    tk.LOOK = kit.PREVIEW = LOOK
    for d_ in (OUT, kit.TEX, LOOK):
        os.makedirs(d_, exist_ok=True)
    words = tk.words()
    for name in [w for w in words if w in MAKE] or MAKE:
        MAKE[name]("bake" in words)
