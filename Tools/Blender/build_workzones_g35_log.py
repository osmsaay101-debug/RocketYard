"""
G-35, logging area: SM_Log_SawmillShelter, SM_Log_TimberStack, SM_Log_ChoppingStation.

  blender.exe --background --factory-startup --python build_workzones_g35_log.py -- [Shelter Stack Chop] [tex=512]

Places are those of the old meshes (build_main_workzones.py): deck of the shelter at z = 0.08, posts at x = 0 / +-3.35, y = +-2.05,
saw bench in the middle, all sides open (the tool wall fills only x -3.35..-2.1 of the side y = -2.05).
"""
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from build_workzones_g35_kit import *

style("peeled", like="wood_weathered", a="#97805F", b="#6A563E", under="#B89F78", wear=0.4, bump=0.7)
style("floor", like="wood_grey", a="#8E7C63", b="#62533F", dust=0.0, grime=1.0)
style("bench", like="wood_grey", a="#9A8465", b="#6F5B42", dust=0.0, grime=0.9)
style("saw", like="steel", a="#9DA2A4", b="#777D80", under="#C9CDCE", rust=0.32, rough=0.35, wear=0.6)
style("drum", like="paint_yellow", a="#C2983A", b="#9B7628", rust=0.6, wear=0.7)
style("engine", like="paint_green", a="#4B6650", b="#394F3E", rust=0.5, wear=0.6, grime=1.0)
style("chip", like="wood_fresh", a="#D0A86C", b="#A97F4B")
style("split", like="wood_fresh", a="#BE9460", b="#94703F", bump=0.9)
style("oil", kind="plain", a="#231D18", b="#18130F", wear=0.1, rough=0.35, dust=0.0)


def toothed(a, r, n, th, mat, loc, rot, hole=0.02, hook=0.06):
    """Circular saw blade, flat in local xy."""
    pts = []
    for k in range(n):
        g = 2 * PI * k / n
        pts += [(r * math.cos(g), r * math.sin(g)), (r * (1 - hook) * math.cos(g + 0.16 * 2 * PI / n), r * (1 - hook) * math.sin(g + 0.16 * 2 * PI / n))]
    a.prism(pts, th, mat, loc, rot)
    a.cyl(0.16 * r, th + 0.006, loc, "steel_dark", rot=rot, segs=12)
    a.cyl(0.05 * r, th + 0.03, loc, "steel_dark", rot=rot, segs=6)


def axe(a, L=0.78):
    """Head at the origin, edge towards +x, handle down to z = -L."""
    a.loft([[(sx * 0.011 + 0.018 * math.sin(PI * z / L), sy * 0.016, 0.05 - z) for sx, sy in ((1, 0.5), (0.5, 1), (-0.5, 1), (-1, 0.5), (-1, -0.5), (-0.5, -1), (0.5, -1), (1, -0.5))] for z in (0, L * 0.35, L * 0.7, L * 0.95, L + 0.05)], "wood_pale")
    t = bmesh.new()
    R = [[(-0.045, s * 0.018, z) for s, z in ((1, 0.032), (-1, 0.032), (-1, -0.032), (1, -0.032))], [(0.03, s * 0.016, z) for s, z in ((1, 0.034), (-1, 0.034), (-1, -0.034), (1, -0.034))],
         [(0.125, s * 0.0015, z) for s, z in ((1, 0.055), (-1, 0.055), (-1, -0.085), (1, -0.085))]]
    V = [[t.verts.new(p) for p in r] for r in R]
    for A, B in zip(V, V[1:]):
        for k in range(4):
            t.faces.new((A[k], A[(k + 1) % 4], B[(k + 1) % 4], B[k]))
    t.faces.new(V[0])
    t.faces.new(V[-1])
    a.add(t, "saw")


def mound(a, R, H, mat, loc, seed=0.0, n=20, rings=4, rag=1.0):
    """Heap with a ragged foot."""
    t = bmesh.new()
    top = t.verts.new((0, 0, H))
    last = None
    for j in range(1, rings + 1):
        f = j / rings
        row = []
        for k in range(n):
            g = 2 * PI * k / n
            r = R * f * (1 + rag * (0.10 + 0.22 * f) * noise.noise((seed + 1.5 * math.cos(g), 1.5 * math.sin(g), 0.3)) + rag * 0.12 * f * noise.noise((seed + 5 * math.cos(g), 5 * math.sin(g), 1)))
            z = H * (1 - f) ** 1.25 * (1 + 0.25 * noise.noise((math.cos(g) * 2 * f, math.sin(g) * 2 * f, seed))) if j < rings else -0.006
            row.append(t.verts.new((r * math.cos(g), r * math.sin(g), z)))
        for k in range(n):
            t.faces.new((top, row[k], row[(k + 1) % n]) if last is None else (last[k], row[k], row[(k + 1) % n], last[(k + 1) % n])).smooth = True
        last = row
    with a.raw_normals():
        a.add(t, mat, loc)


def chips(a, n, R, loc, z=0.0, part="chip"):
    for _ in range(n):
        g, r = a.u(0, 6.28), R * math.sqrt(a.u(0.03, 1))
        s = a.u(0.6, 1.3)
        a.again(part, (loc[0] + r * math.cos(g), loc[1] + r * math.sin(g), z + 0.006), (a.u(-0.25, 0.25), a.u(-0.25, 0.25), a.u(0, 6.28)), (s, s * a.u(0.6, 1.2), s))


def Shelter(tex):
    a = Zone("SM_Log_SawmillShelter", 4)
    a.glow = {"lamp"}
    ang = math.atan(0.95 / 2.6)
    ca, sa = math.cos(ang), math.sin(ang)
    with a.dens(0.2):
        n0 = len(a.bm.faces)
        a.box((7.6, 5.0, 0.47), (0, 0, -0.205), "gravel", bevel=0.03)
        a.low(n0, (0, 0, -1), 0.01)
        a.low(n0, (0, 0, 1), 0.05)
    # floor: six planks laid again and again
    R = axes((0, 1, 0), (-1, 0, 0), (0, 0, 1))
    w, n = 0.193, 37
    with a.dens(0.9):
        for k in range(6):
            with a.part("p%d" % k, (-3.5 + (w + 0.0015) * k, 0, 0.06), R):
                board(a, 4.6, w - 0.008, 0.04, "floor", nails=(-2.1, 0.0, 2.1), bevel=0.005, back_dens=0.03)
    for i in range(6, n):
        k = a.rng.choice([k for k in range(6) if k != (i - 1) % 6])
        a.again("p%d" % k, (-3.5 + (w + 0.0015) * i, a.u(-0.02, 0.02), 0.06 + a.u(-0.003, 0.003)), R, (a.rng.choice((1, -1)), a.rng.choice((1, -1)), 1))
    with a.dens(0.8):
        for s in (1, -1):
            a.log((-3.75, s * 2.40, 0.02), (3.75, s * 2.40, 0.02), 0.085, 0.075, n=5, segs=8, wob=0.015)
    # posts, ties, braces
    with a.dens(0.9):
        with a.part("post", (3.35, 2.05, 0)):
            a.limb((0, 0, 0.05), (0, 0, 3.2), 0.165, 0.135, "peeled", wob=0.025, n=7, segs=11)
        for x in (-3.35, 0.0, 3.35):
            for s in (1, -1):
                if (x, s) != (3.35, 1):
                    a.again("post", (x, s * 2.05, 0), (0, 0, a.u(0, 6.28)))
        with a.part("plate", (0, 2.05, 3.22)):
            a.limb((-3.8, 0, 0), (3.8, 0, 0), 0.115, 0.095, "peeled", wob=0.02, n=7, segs=9)
        a.again("plate", (0, -2.05, 3.22), scale=(-1, -1, 1))
        with a.part("tie", (3.35, 0, 3.12)):
            a.limb((0, -2.45, 0.02), (0, 2.45, 0), 0.10, 0.088, "peeled", wob=0.02, n=5, segs=9)
            a.limb((0, 0, 0.05), (0, 0, 0.82), 0.075, 0.07, "peeled", wob=0.005, n=2, segs=8)
            for s in (1, -1):
                a.beam((0, s * 1.95, 2.38 - 3.12), (0, s * 1.22, 3.06 - 3.12), 0.085, 0.08, "wood_weathered", up=(1, 0, 0), bevel=0.007)
                a.lash((0, s * 2.05, -0.02), (0, 1, 0.5), 0.17, 2, 0.012)
                a.lash((0, s * 2.05, -0.02), (0, -1, 0.5), 0.172, 2, 0.012)
        for x in (-3.35, 0.0):
            a.again("tie", (x, 0, 3.12), scale=(-1, 1 if x else -1, 1))
        with a.part("knee", (3.35, 2.05, 0)):
            a.beam((-0.08, 0, 2.45), (-0.78, 0, 3.14), 0.085, 0.08, "wood_weathered", up=(0, 1, 0), bevel=0.007)
        for x, sx in ((3.35, 1), (0, 1), (0, -1), (-3.35, -1)):
            for s in (1, -1):
                if (x, s) != (3.35, 1):
                    a.again("knee", (x, s * 2.05, 0), scale=(sx, 1, 1))
        a.limb((-3.85, 0, 3.94), (3.85, 0, 3.94), 0.075, 0.07, "peeled", wob=0.015, n=6, segs=8)

    def slope(s):  # local y runs down the roof
        return axes((s, 0, 0), (0, s * ca, -sa), (0, s * sa, ca))
    top = Vector((0, 0, 4.05))
    with a.dens(0.6):
        with a.part("rafter", top + Vector((3.6, 0, 0)), slope(1)):
            a.box((0.06, 2.80, 0.10), (0, 1.38, -0.055), "wood_weathered", bevel=0.005, warp=0.004, cuts=1)
        with a.part("purlin", top, slope(1)):
            for y in (0.12, 1.3, 2.55):
                a.box((7.7, 0.07, 0.035), (0, y, 0.013), "wood_weathered", bevel=0)
        a.again("purlin", top, slope(-1))
        for s in (1, -1):
            for x in (3.6, 1.8, 0.0, -1.8, -3.6):
                if (s, x) != (1, 3.6):
                    a.again("rafter", top + Vector((x, 0, 0)), slope(s))
    with a.dens(0.75):
        for i, m in enumerate(("tin_roof", "tin_roof2", "tin_roof", "tin_roof2")):
            with a.part("t%d" % i, top + Vector((-3.45 + 0.98 * i, 0, 0)), slope(1)):
                a.tin(1.07, 2.80, (0, 1.39, 0.05 + 0.007 * (i % 2)), m, rows=2, bent=(0.05, 0.0, 0.02, 0.0)[i], pitch=0.153, amp=0.017)
                for y in (0.14, 1.3, 2.55):
                    for x in (-0.35, 0.05, 0.4):
                        a.dot((x, y, 0.074 + 0.007 * (i % 2)), r=0.015)
        for i in range(4, 8):
            a.again("t%d" % ((i * 3 + 1) % 4), top + Vector((-3.45 + 0.98 * i, 0, 0.002 * (i % 3))), slope(1), (-1, 1, 1))
        for i in range(8):
            a.again("t%d" % ((i * 3 + 2) % 4), top + Vector((-3.45 + 0.98 * i, 0, 0.002 * (i % 3))), slope(-1), (1 if i % 3 else -1, 1, 1))
        for s in (1, -1):  # ridge cap
            a.box((7.85, 0.24, 0.004), top + slope(s) @ Vector((0, 0.10, 0.082)), "tin_roof2", rot=slope(s), bevel=0)
    # saw bench
    with a.dens(1.15):
        for x in (-1.55, 0.95, 1.55):
            for s in (1, -1):
                a.box((0.11, 0.11, 0.82), (x, s * 0.48, 0.49), "wood_dark", bevel=0.008)
            a.box((0.09, 0.96, 0.09), (x, 0, 0.24), "wood_dark", bevel=0.006)
        for s in (1, -1):
            a.box((3.3, 0.09, 0.14), (0, s * 0.50, 0.85), "wood_weathered", bevel=0.008, warp=0.003, cuts=1)
            a.box((3.4, 0.05, 0.055), (0, s * 0.205, 0.974), "steel_rusty", bevel=0.004)
        for k, y in enumerate((-0.495, -0.325, 0.325, 0.495)):
            a.box((3.4, 0.165, 0.05), (0.01 * (k % 2), y, 0.945), "bench", bevel=0.006, warp=0.002, cuts=1)
        for k in (0, 1):  # inner boards leave a slot for the blade
            a.box((1.40, 0.35, 0.046), (-0.99 + 2.18 * k - (0.1 if k else 0), 0, 0.943), "bench", bevel=0.005)
        for s in (1, -1):
            a.box((0.72, 0.155, 0.046), (0.30, s * 0.095, 0.943), "steel_dark", bevel=0.003)
        a.box((1.7, 0.035, 0.09), (-0.75, -0.34, 1.015), "steel_rusty", bevel=0.004)  # fence
        for x in (-1.45, -0.05):
            a.bolt((x, -0.318, 1.02), normal=(0, 1, 0), r=0.014)
    with a.dens(1.5):
        toothed(a, 0.44, 34, 0.005, "saw", (0.25, 0, 0.98), TO_Y)
        # guard: a bent strap over the blade
        a.shell(lambda u, v: (0.25 + 0.50 * math.cos(0.35 + 1.75 * u), (v - 0.5) * 0.07, 0.98 + 0.50 * math.sin(0.35 + 1.75 * u)), 9, 1, 0.005, "paint_red")
        a.beam((0.73, 0, 1.15), (0.80, 0, 0.96), 0.06, 0.012, "steel_rusty", up=(1, 0, 0), bevel=0.002)
    with a.dens(1.0):  # engine with a belt
        a.box((0.62, 0.42, 0.05), (-0.75, 0, 0.11), "steel_rusty", bevel=0.006)
        a.cyl(0.17, 0.44, (-0.75, 0, 0.35), "engine", rot=(0, PI / 2, 0), segs=14, bevel=0.015)
        for k in range(6):
            a.cyl(0.185, 0.014, (-0.93 + 0.072 * k, 0, 0.35), "engine", rot=(0, PI / 2, 0), segs=12)
        a.box((0.20, 0.16, 0.13), (-0.75, 0, 0.57), "engine", bevel=0.012)
        a.cyl(0.10, 0.05, (-0.75, 0.30, 0.35), "steel_dark", rot=(PI / 2, 0, 0), segs=14, bevel=0.008)
        a.cyl(0.02, 0.5, (-0.75, 0.1, 0.35), "steel_dark", rot=(PI / 2, 0, 0), segs=7)
        a.cyl(0.07, 0.05, (0.25, 0.30, 0.80), "steel_dark", rot=(PI / 2, 0, 0), segs=12, bevel=0.008)
        a.cyl(0.018, 0.5, (0.25, 0.1, 0.80), "steel_dark", rot=(PI / 2, 0, 0), segs=7)
        d = Vector((1.0, 0, 0.45)).normalized()
        nrm = Vector((-d.z, 0, d.x))
        A, B = Vector((-0.75, 0.30, 0.35)), Vector((0.25, 0.30, 0.80))
        for s in (1, -1):
            a.beam(A + nrm * 0.10 * s, B + nrm * 0.07 * s, 0.035, 0.006, "rubber", bevel=0)
        a.tube([(-0.95, -0.12, 0.45), (-1.1, -0.2, 0.62), (-1.1, -0.3, 0.86)], 0.022, "steel_rusty", segs=7, smooth_path=2)
        a.cyl(0.11, 0.004, (-0.5, -0.3, 0.084), "oil", segs=11)
    with a.dens(1.3):  # the trunk on the bench, sawn halfway, and boards from it
        a.log((-1.40, 0.02, 1.155), (0.02, 0.02, 1.155), 0.175, 0.165, n=3, segs=12, wob=0.008)
        a.box((1.36, 0.006, 0.02), (-0.70, 0.02, 1.335), "split", bevel=0)
        for k, (x, y, z, r) in enumerate(((1.15, 0.36, 0.985, 0.02), (1.10, 0.38, 1.012, -0.03), (1.18, -0.38, 0.985, 0.03))):
            a.box((1.05, 0.21, 0.025), (x, y, z), "wood_fresh", rot=(0, 0, r), bevel=0.002)
    with a.dens(0.8):
        mound(a, 0.52, 0.30, "sawdust", (0.28, 0.0, 0.078), 3.0)
        mound(a, 0.62, 0.05, "sawdust", (0.62, -0.85, 0.076), 8.0, n=26, rings=3, rag=2.2)
        mound(a, 0.46, 0.04, "sawdust", (0.20, 0.95, 0.076), 5.0, n=26, rings=3, rag=2.2)
        with a.part("chip", (0.95, 0.80, 0.092), (0.1, 0.1, 0.4)):
            a.prism([(-0.05, -0.02), (0.045, -0.025), (0.055, 0.012), (-0.04, 0.024)], 0.012, "chip")
        chips(a, 34, 1.5, (0.35, 0.0), 0.085)
        mound(a, 0.26, 0.04, "sawdust", (0.62, 0.0, 0.966), 9.0, n=12, rings=2)
    # tool wall between the corner post and a short post
    with a.dens(1.3):
        a.limb((-2.08, -2.05, 0.06), (-2.08, -2.05, 3.2), 0.07, 0.06, "peeled", wob=0.01, n=3, segs=8)
        for k in range(5):
            with a.at((-2.72, -1.965, 0.98 + 0.262 * k), rot4((0, 0, a.u(-0.008, 0.008))) @ axes((-1, 0, 0), (0, 0, 1), (0, 1, 0))):
                board(a, 1.36, 0.25, 0.024, ("wood_grey", "wood_pale", "wood_weathered")[k % 3], nails=(-0.60, 0.62), back_dens=0.4)
        F = -1.952  # face of the wall
        a.prism([(-0.62, 0.0)] + [(-0.62 + 0.04 * k, 0.028 * (k % 2) - 0.02 - 0.05 * math.sin(PI * k / 31)) for k in range(32)] + [(0.62, 0.0), (0.45, 0.085), (0.0, 0.105), (-0.45, 0.085)], 0.0025, "saw", (-2.72, F + 0.012, 2.02), TO_Y)
        for s in (1, -1):
            a.cyl(0.017, 0.19, (-2.72 + s * 0.60, F + 0.02, 2.10), "wood_pale", segs=8, bevel=0.004)
        toothed(a, 0.17, 18, 0.004, "saw", (-3.12, F + 0.008, 1.50), TO_Y)
        toothed(a, 0.13, 16, 0.004, "steel_rusty", (-2.98, F + 0.014, 1.24), TO_Y)
        with a.part("axe", (-2.52, F + 0.03, 1.72), (0, 0, PI)):
            axe(a, 0.66)
        with a.at((-2.30, F + 0.035, 1.74)):  # sledge hammer
            a.cyl(0.015, 0.66, (0, 0, -0.30), "wood_pale", segs=7)
            a.box((0.16, 0.055, 0.055), (0, 0, 0.0), "steel_dark", bevel=0.008)
        P = [(-2.80 + 0.075 * math.cos(g) * (1 + 0.1 * (k // 9 % 2)), F + 0.02 + 0.004 * (k // 9), 1.42 + 0.16 * math.sin(g)) for k, g in enumerate(2 * PI * k / 9 for k in range(28))]
        a.tube(P, 0.010, "rope", segs=4)
        for x, z in ((-2.80, 1.60), (-3.12, 1.50), (-2.52, 1.78), (-2.30, 1.80), (-2.45, 2.12), (-3.0, 2.12)):
            a.beam((x, F - 0.01, z), (x, F + 0.06, z + 0.01), 0.008, 0.008, "steel_rusty", bevel=0)
        a.box((0.5, 0.15, 0.022), (-2.85, F + 0.07, 1.08), "wood_pale", bevel=0.003)
        for x, f in ((-3.02, 0), (-2.90, 1), (-2.74, 2)):
            with a.at((x, F + 0.07, 1.092), (0, 0, x * 9)):
                a.can(0.04, 0.12, "tin_rust") if f == 0 else a.bottle(0.034, 0.2, "glass_brown") if f == 1 else a.can(0.05, 0.10, "tin_rust", open_=True)
    # sign under the eave, two lamps
    with a.dens(1.8):
        with a.at((1.68, 2.24, 2.78), axes((-1, 0, 0), (0, 0, 1), (0, 1, 0)) @ rot4((0, 0, 0.015))):
            a.box((2.1, 0.30, 0.028), (0, 0, 0), "sign_board", bevel=0.006, warp=0.002, cuts=2)
            a.text("KERESTE ATÖLYESİ", 0.19, T(0, -0.005, 0.016), "ink_white", bold=0.003, wob=0.006)
            for s in (1, -1):
                a.dot((s * 0.97, 0.06, 0.016), r=0.013)
                a.dot((s * 0.97, -0.07, 0.016), r=0.013)
        with a.part("lamp", (1.65, 0, 2.62)):
            a.tube([(0, 0, 1.28), (0, 0, 0.10)], 0.005, "rubber", segs=4)
            a.lathe([(0.0, 0.12), (0.035, 0.115), (0.04, 0.06), (0.15, 0.0), (0.155, -0.012), (0.148, -0.004), (0.036, 0.05), (0, 0.05)], (0, 0, 0), "engine", segs=14)
            a.sphere(0.034, (0, 0, 0.012), "lamp", (1, 1, 1.25), u=9, v=6)
        a.again("lamp", (-1.65, 0, 2.62), (0, 0, 2.0))
    a.finish(tex=tex, cam=(0.8, 1.1, 0.25))
    look("Log_Shelter_in", (1.9, 3.6, 1.75), (-0.8, -0.6, 1.1), 24)
    look("Log_Shelter_tools", (-1.2, 0.9, 1.7), (-2.75, -2.0, 1.5), 28)


def Stack(tex):
    a = Zone("SM_Log_TimberStack", 6)
    with a.dens(1.0):
        for k in range(4):
            with a.part("log%d" % k, (0, -0.69 + 0.46 * k, 0.245), (0, 0, 0.01 * (k - 1.5))):
                r = (0.225, 0.205, 0.22, 0.21)[k]
                a.log((-1.95 - 0.04 * k, 0, 0), (1.98 - 0.03 * k, 0, 0.0), r, r * 0.92, n=4, segs=13, wob=0.02)
                if k in (0, 2):  # a sawn-off branch
                    a.log((0.6 - 0.9 * k, -0.02, 0.17), (0.72 - 0.9 * k, -0.06, 0.275), 0.05, 0.045, n=1, segs=7, ends=(False, True))
        for j, (z, ys) in enumerate(((0.645, (-0.46, 0.0, 0.45)), (1.04, (-0.22, 0.22)), (1.43, (0.01,)))):
            for i, y in enumerate(ys):
                k = (j * 2 + i + 1) % 4
                a.again("log%d" % k, (a.u(-0.08, 0.08), y, z), (a.u(0, 6.28), 0.004, a.u(-0.02, 0.02) + (PI if (i + j) % 2 else 0)))
    with a.dens(0.9):
        with a.part("stake", (1.35, 1.0, 0)):
            a.limb((0, 0.08, -0.02), (0.0, 0.0, 1.72), 0.052, 0.038, "branch", wob=0.015, n=4, segs=7)
        for x, s in ((1.35, -1), (-1.35, 1), (-1.35, -1)):
            a.again("stake", (x, s * 1.0, 0), scale=(1, s, 1))
        for x in (1.35, -1.35):
            a.tube([(x, -0.98, 1.50), (x, -0.62, 1.40), (x, -0.22, 1.585), (x, 0.0, 1.655), (x, 0.24, 1.585), (x, 0.60, 1.39), (x, 0.98, 1.50)], 0.012, "rope", segs=5)
    # sawn planks with laths between
    with a.dens(1.0):
        for k in range(4):
            with a.part("pl%d" % k, (0.25 + (0.03, -0.04, 0.02, 0.05)[k], 1.35 + 0.275 * k, 0.085), rot4((0, 0, 0.004 * (k - 1)))):
                a.box((2.85, 0.262, 0.05), (0, 0, 0), ("wood_fresh", "wood_pale", "wood_fresh", "wood_pale")[k], bevel=0.003, warp=0.003, cuts=1)
        for j in range(5):
            z = 0.085 + 0.085 * j
            for k in range(4):
                if j and (j < 4 or k in (0, 2)):
                    n = (k + 3 * j) % 4
                    a.again("pl%d" % n, (0.25 + a.u(-0.06, 0.06), 1.35 + 0.275 * k, z), (PI if a.rng.random() < 0.5 else 0, 0, a.u(-0.012, 0.012) + (PI if a.rng.random() < 0.5 else 0)))
        with a.part("lath", (1.35, 1.76, 0.045)):
            a.box((0.045, 1.12, 0.032), (0, 0, 0), "wood_weathered", bevel=0.002)
        for j in range(5):
            for x in (-0.85, 0.25, 1.35):
                if j or x != 1.35:
                    a.again("lath", (x, 1.76, 0.045 + 0.085 * j))
    # bark that fell off, a hook tool left on the planks
    with a.dens(0.8):
        with a.part("flake", (1.75, 0.95, 0.012)):
            a.shell(lambda u, v: ((u - 0.5) * 0.26, (v - 0.5) * 0.10 * (1 - 0.5 * abs(2 * u - 1)), 0.025 * math.sin(PI * v)), 2, 2, 0.008, "bark")
        for x, y, r in ((1.2, 1.02, 0.4), (-0.4, 1.0, 1.9), (-1.7, -1.0, 0.8), (0.6, -1.02, 2.7), (-1.25, 1.1, 1.2), (1.8, -0.9, 0.2)):
            a.again("flake", (x, y, 0.012), (a.u(-0.15, 0.15), 0, r))
    a.finish(tex=tex, cam=(1.0, 1.1, 0.55))
    look("Log_Stack_near", (3.4, 1.6, 1.7), (1.0, 0.3, 0.6), 28)


def Chop(tex):
    a = Zone("SM_Log_ChoppingStation", 9)
    with a.dens(1.2):  # the stump, wider at the roots
        t, n, rows, co = bmesh.new(), 16, [], {}
        for z, r, q in ((-0.03, 0.46, 0.34), (0.06, 0.40, 0.26), (0.2, 0.345, 0.14), (0.45, 0.32, 0.07), (0.70, 0.325, 0.05), (0.72, 0.318, 0.05)):
            row = []
            for k in range(n):
                g = 2 * PI * k / n
                rr = r * (1 + q * noise.noise((2.2 * math.cos(g) + 4, 2.2 * math.sin(g), z * 0.6)) * 1.6)
                v = t.verts.new((rr * math.cos(g), rr * math.sin(g), z))
                co[v] = (z, rr * math.cos(g), rr * math.sin(g))
                row.append(v)
            rows.append(row)
        for A, B in zip(rows, rows[1:]):
            for k in range(n):
                t.faces.new((A[k], A[(k + 1) % n], B[(k + 1) % n], B[k])).smooth = True
        rim = [(v.co.copy(), co[v]) for v in rows[-1]]
        a.add(t, "bark", pc=lambda v: co[v])
        t, cc, vs = bmesh.new(), {}, []
        for p, q in rim:
            v = t.verts.new(p)
            cc[v] = q
            vs.append(v)
        t.faces.new(vs)
        with a.exact(), a.raw_normals():
            a.add(t, "log_end", pc=lambda v: cc[v])
    with a.dens(1.6):  # the axe stands in the stump
        with a.at((0.06, 0.02, 0.785), (0, 0, 0.5)), a.at((0, 0, 0), (0, 2.25, 0)):
            axe(a, 0.74)
    # split wood: wedges with bark on the round side
    def wedge(r, L, w, sd):
        arc = [(r * math.cos(g), r * math.sin(g)) for g in (-w, -w / 2, 0, w / 2, w)]
        t, co = bmesh.new(), {}
        A, B = ([t.verts.new((s * L / 2 + 0.01 * noise.noise((y * 20, z * 20, s * 3 + sd)), y, z)) for y, z in arc] for s in (-1, 1))
        for k in range(4):
            t.faces.new((A[k], A[k + 1], B[k + 1], B[k])).smooth = True
        a.add(t, "bark")
        t = bmesh.new()
        A, B = ([t.verts.new(p) for p in [(s * L / 2, 0.015, 0.0)] + [(s * L / 2, y, z) for y, z in arc]] for s in (-1, 1))
        t.faces.new((A[0], A[1], B[1], B[0]))
        t.faces.new((A[0], B[0], B[5], A[5]))
        t.faces.new(A)
        t.faces.new(B[::-1])
        for f in t.faces:
            f.normal_update()
            if f.normal.dot(f.calc_center_median() - Vector((0, r * 0.55, 0))) < 0:
                f.normal_flip()
        with a.raw_normals():
            a.add(t, "split")
    spots = [(0.45, -0.62, 0.0), (0.72, -0.56, 0.5), (0.98, -0.50, 2.0), (0.58, -0.60, 3.3), (0.86, -0.62, 4.0), (1.10, -0.45, 1.0), (0.66, -0.52, 5.5), (0.92, -0.58, 2.8), (0.80, -0.55, 0.9)]
    with a.dens(1.2):
        for k in range(3):
            with a.part("w%d" % k, (0.15 + 0.5 * k, -1.8, 0.2), keep=False):
                wedge((0.15, 0.13, 0.14)[k], (0.40, 0.42, 0.38)[k], (0.75, 0.9, 0.62)[k], k)
        for i, (x, y, r) in enumerate(spots):  # a loose heap
            z = 0.055 if i < 3 else 0.14 if i < 6 else 0.22
            a.again("w%d" % (i % 3), (x, y + a.u(-0.05, 0.05), z), (r, a.u(-0.12, 0.12), 1.45 + a.u(-0.35, 0.35)))
        for x, y, r, q in ((0.50, 0.32, 0.3, 0.2), (-0.42, 0.46, 2.0, 1.1), (0.22, 0.62, 4.2, 2.4), (-0.55, 0.12, 1.2, 0.6)):
            a.again("w%d" % (int(q * 10) % 3), (x, y, 0.05), (r, 0, q))
    # saw horse with a trunk and a bow saw in the cut
    with a.at((-1.35, -0.32, 0), (0, 0, 0.0)):
        with a.dens(1.0):
            for x in (-0.52, 0.52):
                for s in (1, -1):
                    a.limb((x + 0.03 * s, s * 0.36, -0.02), (x + 0.03 * s, -s * 0.20, 0.90), 0.036, 0.032, "branch", wob=0.008, n=3, segs=7)
                a.lash((x, 0, 0.56), (1, 0, 0), 0.062, 3, 0.009)
            for s in (1, -1):
                a.limb((-0.60, s * 0.25, 0.20), (0.60, s * 0.25, 0.21), 0.024, 0.022, "branch", wob=0.008, n=2, segs=6)
        with a.dens(1.3):
            a.log((-0.92, 0, 0.735), (0.93, 0, 0.745), 0.125, 0.11, n=3, segs=11, wob=0.015)
            a.box((0.006, 0.23, 0.10), (0.72, 0, 0.82), "oil", bevel=0)
        with a.dens(1.6), a.at((0.72, 0.02, 0.835)):
            a.box((0.002, 0.74, 0.024), (0, 0, 0), "saw", bevel=0)
            a.tube([(0, -0.37, -0.01), (0, -0.37, 0.10), (0, -0.28, 0.20), (0, 0.0, 0.235), (0, 0.28, 0.20), (0, 0.37, 0.10), (0, 0.37, -0.01)], 0.011, "paint_red", segs=6, smooth_path=2)
    # fire drum with sawdust and offcuts
    with a.at((1.05, 0.55, 0)):
        prof = [(0.285, 0.0), (0.29, 0.02), (0.283, 0.03), (0.283, 0.28), (0.292, 0.30), (0.283, 0.32), (0.283, 0.58), (0.292, 0.60), (0.283, 0.62), (0.283, 0.88), (0.291, 0.89), (0.291, 0.905), (0.276, 0.905), (0.276, 0.72)]
        a.hollow([(0, 0.0)] + prof, "drum", 22, 0.07, 0.9)
        with a.dens(0.8):
            mound(a, 0.275, 0.10, "sawdust", (0, 0, 0.72), 2.0, n=14, rings=2)
        with a.dens(1.1):
            for g, l, r in ((0.3, 0.62, 0.35), (2.2, 0.5, -0.3), (4.1, 0.70, 0.25)):
                a.box((0.05, 0.022, l), (0.12 * math.cos(g), 0.12 * math.sin(g), 0.72 + l * 0.32), "wood_fresh", rot=(r * math.sin(g), r, g), bevel=0.002)
    with a.dens(1.0):
        with a.part("chip", (0.34, 0.50, 0.008), (0.1, 0.1, 0.4)):
            a.prism([(-0.05, -0.02), (0.045, -0.025), (0.055, 0.012), (-0.04, 0.024)], 0.012, "chip")
        chips(a, 26, 0.95, (0.05, 0.0))
        chips(a, 9, 0.35, (-0.65, -0.30))
        mound(a, 0.30, 0.04, "sawdust", (-0.63, -0.32, 0), 4.0, n=13, rings=2)
        mound(a, 0.52, 0.03, "sawdust", (0.25, 0.28, 0), 7.0, n=24, rings=2, rag=2.2)
    a.finish(tex=tex, cam=(0.7, 1.2, 0.6))
    look("Log_Chop_near", (1.9, 2.1, 1.7), (0.0, -0.1, 0.45), 28)


if __name__ == "__main__":
    run(dict(Shelter=(Shelter, 2048), Stack=(Stack, 2048), Chop=(Chop, 1024)))
