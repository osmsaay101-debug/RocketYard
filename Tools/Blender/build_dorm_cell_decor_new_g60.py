"""
G-60: the things that were added so that every cell has its own character. Used by build_dorm_cell_decor_g47.py only (it owns the
library, the places and the bake). Same rules as there: every kind of thing is built once, in its own frame:
  on a wall   x out of the wall, y along it, z up, the origin lies on the wall
  standing    x to the front, z = 0 the floor (or the board it stands on)
"""
import math

import bmesh
from mathutils import Euler, Matrix, Vector, noise

import dorm_detail_kit as kit
from build_dorm_cell_papers_g47 import SHEET, TILES
from dorm_detail_kit import style

PI = math.pi
W, WP, WD = "wood_weathered", "wood_pale", "wood_dark"


def plain(n, a, b, under=None, **kw):
    kw = {**dict(wear=0.25, rough=0.8, bump=0.15, dust=0.0, streaks=0.0), **kw}
    style(n, kind="plain", a=a, b=b, under=under or a, **kw)


plain("vinyl", "#191819", "#121112", "#3A3838", rough=0.28, bump=0.03)
plain("drumskin", "#D8C8A2", "#BEAA80", "#E6DBBE", rough=0.7, bump=0.08, grime=1.0)
plain("leather_red", "#9A2F25", "#75231C", "#C07A62", wear=0.55, rough=0.45, bump=0.2)
plain("leather_brown", "#7A4B2A", "#5B361E", "#B08458", wear=0.6, rough=0.55, bump=0.25)
plain("cotton", "#D9D2C0", "#C2B9A3", "#E8E3D6", wear=0.1, rough=0.95, bump=0.3)
plain("ice", "#C9D6DA", "#A9BCC4", "#EDF3F4", rough=0.25, bump=0.9)
plain("scales", "#8C9DA6", "#5F727D", "#C9D3D5", wear=0.5, rough=0.25, bump=0.35)
plain("scales_red", "#C0705A", "#97503F", "#E3B19C", wear=0.5, rough=0.25, bump=0.35)
plain("sail", "#E4DCC6", "#D3C9AF", rough=0.95, grime=0.12)
plain("sheet_blue", "#8FA3AE", "#758A97", "#B9C6CC", wear=0.1, rough=0.96, bump=0.35, grime=0.9)
plain("cork", "#B98A55", "#94693C", "#D3AC78", wear=0.4, rough=0.95, bump=0.7)
plain("net", "#5E6B5C", "#47533F", "#8C9A80", rough=0.95, bump=0.2)
plain("glass_green", "#4E8573", "#386557", "#A9CFBF", wear=0.1, rough=0.12, bump=0.02)
plain("starfish", "#C8683A", "#A44C28", "#E39A6A", wear=0.4, rough=0.9, bump=0.8)
plain("shell", "#D9C3A6", "#B7977A", "#EFE2CE", wear=0.3, rough=0.5, bump=0.3)
plain("boot_yellow", "#C79A30", "#A37A22", "#E3C878", wear=0.35, rough=0.38, bump=0.06, dust=0.7)
plain("sea_putty", "#2C6C7B", "#1F505E", "#CFE3E0", wear=0.75, rough=0.35, bump=0.6)
plain("herb_green", "#6F8248", "#556636", "#A3AE6C", rough=0.85)
plain("herb_grey", "#8D9A7C", "#6F7C62", "#B7C0A4", rough=0.9)
plain("lavender", "#7F6B95", "#62527A", "#AC9ABD", rough=0.9)
plain("pepper", "#A42A1B", "#7C1C13", "#D0563A", rough=0.3, bump=0.1)
plain("marigold", "#D08A2A", "#A9661B", "#EDB85A", rough=0.9)
plain("straw", "#CFAF6A", "#AB8A48", "#E4CD92", wear=0.4, rough=0.95, bump=0.7)
plain("terracotta", "#B0623C", "#8C4A2C", "#D39A78", wear=0.45, rough=0.9, bump=0.25, dust=0.5)
plain("brick", "#94533B", "#743E2C", "#BF8A72", wear=0.4, rough=0.95, bump=0.7, dust=0.5)
plain("milk_glass", "#E2D6B4", "#CFC09A", "#F1E9D0", wear=0.1, rough=0.12, bump=0.01)
plain("keycap", "#E0D8C2", "#C8BD9F", "#EFE9DA", rough=0.4, bump=0.02)
plain("bone", "#E2D8BE", "#CBBE9C", "#EFE8D6", rough=0.4, bump=0.03)
plain("string_red", "#B3261C", "#8E1C14", "#D25548", rough=0.9)
plain("sack", "#A08860", "#7F6A47", "#BFA880", wear=0.2, rough=0.98, bump=0.7, dust=0.5)
for n, a, b in (("oil_red", "#B8321F", "#8E2415"), ("oil_blue", "#2B5F86", "#1E4866"), ("oil_yellow", "#DDAE35", "#BE8D22"), ("oil_white", "#E4DECB", "#CFC7B0"), ("oil_green", "#4C7A3E", "#385D2E")):
    plain(n, a, b, "#F0E6D0", wear=0.12, rough=0.25, bump=0.3)
style("gold_tin", kind="bare", a="#B98D38", b="#8F6A26", under="#E6C878", wear=0.5, rough=0.34, metal=0.55, rust=0.12, dust=0.0)
style("drum_copper", kind="bare", a="#A7683C", b="#7C4928", under="#DDA070", wear=0.5, rough=0.34, metal=0.5, rust=0.0, dust=0.2)
style("frame_gold", kind="wood", a="#A8823A", b="#7C5C24", under="#5A2F1C", wear=0.6, rough=0.45, bump=0.2)
style("buoy_red", like="paint_red", a="#A8352A", b="#872720", under="#D8CDB4", wear=0.5, rust=0.0, dust=0.0)
style("buoy_white", like="paint_white", a="#DED8C8", b="#C2BAA6", under="#A8885C", wear=0.45, rust=0.0, dust=0.0)
style("lacquer_black", like="paint_white", a="#26282A", b="#1A1B1D", under="#8D8A84", wear=0.5, rough=0.32, rust=0.1, dust=0.0)
style("can_teal", like="paint_blue", a="#3E7A74", b="#2E5F5B", under="#8F9694", wear=0.6, rust=0.35, dust=0.5)
style("wood_red", like="wood_dark", a="#6E3A22", b="#4C2616", under="#A9764A", wear=0.35, rough=0.5, bump=0.25)


# -- helpers ---------------------------------------------------------------------------------------------------------
USED = set()                                                                 # tiles of the thing that is being built


def tuv(tile, s, t):
    """s from the left, t from the BOTTOM of the tile"""
    USED.add(tile)
    x, y, w, h = TILES[tile]
    return ((x + 1 + s * (w - 2)) / SHEET, 1 - (y + h - 1 - t * (h - 2)) / SHEET, 0)


def T3(x=0, y=0, z=0):
    return Matrix.Translation((x, y, z))


def RX(q): return Matrix.Rotation(q, 4, "X")
def RY(q): return Matrix.Rotation(q, 4, "Y")
def RZ(q): return Matrix.Rotation(q, 4, "Z")



CLEAN = {"gala", "worldmap", "islandpaint", "canvas1", "canvas2", "stilllife", "kilim", "dart", "gammon", "globe", "wclock", "buoy", "chalk", "pen1", "pen2", "pen3", "blueplan", "stk1", "stk2", "stk3"}
ink = lambda tile: "prints" if tile in CLEAN else "papers"                      # prints: no rings of wet cups on them


def patch(a, tile, pts, uvs, M=None, density=1.6):
    """A printed piece out of quads/polygons. pts: rows of points that face +x (or face_dir); uvs: the same rows with (s, t)."""
    t, uv = bmesh.new(), {}
    V = [[t.verts.new(p) for p in r] for r in pts]
    for r, q in zip(V, uvs):
        for v, (s, k) in zip(r, q):
            uv[v] = tuv(tile, s, k)
    for A, B in zip(V, V[1:]):
        for i in range(len(A) - 1):
            t.faces.new((A[i], A[i + 1], B[i + 1], B[i])).smooth = True
    old, a.density = a.density, density
    a.flat_add(t, ink(tile), (0, 0, 0), M or Matrix.Identity(4), iuv=lambda v: uv[v])
    a.density = old


def decal(a, tile, w, h, M, density=1.6, crop=(0, 0, 1, 1)):
    """w along y, h along z, facing +x in the frame M"""
    s0, t0, s1, t1 = crop
    patch(a, tile, [[(0, -w / 2, -h / 2), (0, w / 2, -h / 2)], [(0, -w / 2, h / 2), (0, w / 2, h / 2)]], [[(s0, t0), (s1, t0)], [(s0, t1), (s1, t1)]], M, density)


def disc(a, tile, r, M, segs=20, density=1.6, fill=0.99):
    t, uv = bmesh.new(), {}
    vs = [t.verts.new((0, r * math.cos(2 * PI * k / segs), r * math.sin(2 * PI * k / segs))) for k in range(segs)]
    for k, v in enumerate(vs):
        uv[v] = tuv(tile, 0.5 + 0.5 * fill * math.cos(2 * PI * k / segs), 0.5 + 0.5 * fill * math.sin(2 * PI * k / segs))
    t.faces.new(vs)
    old, a.density = a.density, density
    a.flat_add(t, ink(tile), (0, 0, 0), M, iuv=lambda v: uv[v])
    a.density = old


def rot(M):
    return M.to_3x3().to_4x4()


def bx(a, M, size, loc, mat, bevel=0.003, r=None, **kw):
    q = M @ T3(*loc)
    if r is not None:
        q = q @ r
    a.box(size, q.to_translation(), mat, rot=rot(q), bevel=bevel, **kw)


def cy(a, M, r, h, loc, mat, axis="Z", segs=10, **kw):
    q = M @ T3(*loc) @ {"X": RY(PI / 2), "Y": RX(PI / 2), "Z": Matrix.Identity(4)}[axis]
    a.cyl(r, h, q.to_translation(), mat, rot=rot(q), segs=segs, **kw)


def tb(a, M, pts, r, mat, **kw):
    a.tube([M @ Vector(p) for p in pts], r, mat, **kw)


def nail(a, y, z, x=0.0, out=0.03, r=0.0035):
    a.tube([(x, y, z), (x + out, y, z + 0.004)], r, "steel_rusty", segs=5)
    a.cyl(r * 2.1, 0.003, (x + out, y, z + 0.004), "steel_rusty", rot=(0, PI / 2, 0), segs=6)


def held(a, t, mat):
    """add a bmesh whose faces already look the right way"""
    t.normal_update()
    kit.HOLD = True
    a.add(t, mat)
    kit.HOLD = False


def leaf(t, base, d, l, w=0.32, droop=0.15):
    d = d.normalized()
    s = d.cross(Vector((0, 0, 1)))
    s = s.normalized() if s.length > 0.05 else Vector((1, 0, 0))
    n = s.cross(d).normalized()
    p = [base, base + d * l * 0.45 + s * l * w + n * l * 0.07, base + d * l - Vector((0, 0, l * droop)), base + d * l * 0.45 - s * l * w + n * l * 0.07, base + d * l * 0.5]
    for off, turn in ((0.0, 1), (-0.0008, -1)):
        v = [t.verts.new(q + n * off) for q in p]
        for x in ((0, 1, 4), (1, 2, 4), (2, 3, 4), (3, 0, 4)):
            f = t.faces.new([v[i] for i in x[::turn]])
            f.smooth = True


def rnd(a, p, q):
    return a.rng.uniform(p, q)


def twisted(a, pts, r, mat, steps=5, segs=9):
    """a sheet turned into a rope: three folds that run round it, thinner towards the knots at both ends"""
    P = [Vector(p) for p in pts]
    Q = []
    for i in range(len(P) - 1):
        p0, p1, p2, p3 = P[max(0, i - 1)], P[i], P[i + 1], P[min(len(P) - 1, i + 2)]
        for k in range(steps):
            u = k / steps
            Q.append(0.5 * ((2 * p1) + (p2 - p0) * u + (2 * p0 - 5 * p1 + 4 * p2 - p3) * u * u + (3 * p1 - p0 - 3 * p2 + p3) * u ** 3))
    Q.append(P[-1])
    L, run, up = [], 0.0, Vector((0, 0, 1))
    for i, p in enumerate(Q):
        d = (Q[min(i + 1, len(Q) - 1)] - Q[max(i - 1, 0)]).normalized()
        run += (p - Q[i - 1]).length if i else 0.0
        e = (up - d * up.dot(d)).normalized()
        b = d.cross(e)
        f = i / (len(Q) - 1)
        rr = r * (0.72 + 0.40 * math.sin(PI * f) ** 0.6 + 0.10 * math.sin(run * 31))
        L.append([tuple(p + (e * math.cos(q) * 0.88 + b * math.sin(q)) * rr * (1 + 0.24 * math.cos(3 * q + run * 26))) for q in [2 * PI * k / segs for k in range(segs)]])
    a.loft(L, mat)


def torus_arc(R, r, q0, q1, n, segs, out=0.0):
    """points of a ring that lies on the wall: q the clock angle from the top (radians), k round the tube"""
    rows = []
    for i in range(n + 1):
        q = q0 + (q1 - q0) * i / n
        rows.append([((r + out) * math.cos(b) + r, (R + (r + out) * math.sin(b)) * math.sin(q), (R + (r + out) * math.sin(b)) * math.cos(q)) for b in [2 * PI * k / segs for k in range(segs)]])
    return rows


# -- 1: the musician -------------------------------------------------------------------------------------------------
def music(a, tin, book):
    a.thing("gala")
    a.paper("gala", 0.67, curl=0.018, n=(5, 7), density=2.1)
    a.thing("handbill")
    a.paper("handbill", 0.34, curl=0.011, n=(3, 4), density=1.9)
    a.thing("music")
    a.paper("music", 0.40, curl=0.010, tape=2, n=(4, 3), density=1.9)
    a.thing("records")
    for i, (y, z, q) in enumerate(((-0.35, 0.07, 0.25), (0.0, -0.10, -0.12), (0.35, 0.05, 0.08))):
        M = T3(0.006, y, z) @ RX(q) @ RY(0.03)
        a.density = 0.8
        a.lathe([(0.146, 0.0), (0.150, 0.0015), (0.150, 0.003), (0.143, 0.0045), (0.108, 0.0035), (0.104, 0.005), (0.074, 0.0035), (0.070, 0.005), (0.052, 0.0035)], M.to_translation(), "vinyl", rot=rot(M @ RY(PI / 2)), segs=26)
        disc(a, "rec%d" % (i + 1), 0.053, M @ T3(0.0038, 0, 0), segs=16, density=2.2)
        nail(a, y, z + 0.004, 0.006, 0.016, 0.003)
    a.thing("recbox", 0.0)                                                    # a fruit crate full of records
    a.density = 0.8
    D, Wd, H = 0.36, 0.38, 0.27
    for s in (-1, 1):
        for i in range(3):
            a.box((0.012, Wd, 0.072), (s * (D / 2 - 0.006), 0, 0.045 + i * 0.090), W, bevel=0.002)
            a.box((D - 0.026, 0.012, 0.072), (0, s * (Wd / 2 - 0.006), 0.045 + i * 0.090), W, bevel=0.002)
        for x in (-1, 1):
            a.box((0.026, 0.026, H), (x * (D / 2 - 0.026), s * (Wd / 2 - 0.026), H / 2), W, bevel=0.0)
    a.box((D - 0.03, Wd - 0.03, 0.010), (0, 0, 0.014), W, bevel=0.0)
    decal(a, "plaklar", 0.25, 0.069, T3(D / 2 + 0.0008, 0, 0.135), 1.6)
    y = -0.155
    cols = ("cloth_red", "pages", "cloth_blue", "cloth_brown", "oil_yellow", "cloth_green", "pages", "sheet_blue", "leather_red", "cloth_blue", "cork", "cloth_green", "pages")
    for i, c in enumerate(cols):
        z = 0.176 + (0.055 if i == 4 else 0.0) + rnd(a, -0.006, 0.006)
        a.box((0.302, 0.0045, 0.302), (rnd(a, -0.012, 0.012), y + 0.035 if i > 9 else y, z), c, rot=(-0.24 if i > 9 else -0.045, 0, 0), bevel=0.0)
        y += 0.0235
    M = T3(0.02, -0.055, 0.262) @ RX(-0.045)                                       # one that is half out of its sleeve
    a.lathe([(0.0, -0.001), (0.150, -0.001), (0.150, 0.001), (0.0, 0.001)], M.to_translation(), "vinyl", rot=rot(M @ RX(PI / 2)), segs=28)
    a.thing("darbuka", 0.0)
    a.lathe([(0.088, 0.0), (0.098, 0.0), (0.099, 0.010), (0.092, 0.018), (0.074, 0.060), (0.064, 0.110), (0.062, 0.150), (0.066, 0.158), (0.066, 0.166), (0.062, 0.174), (0.070, 0.205), (0.098, 0.262), (0.122, 0.310), (0.130, 0.355), (0.130, 0.385), (0.124, 0.392)], (0, 0, 0), "drum_copper", segs=22)
    a.lathe([(0.134, 0.366), (0.140, 0.370), (0.140, 0.398), (0.133, 0.404), (0.124, 0.402), (0.121, 0.396)], (0, 0, 0), "steel", segs=22)
    a.lathe([(0.123, 0.3975), (0.08, 0.3985), (0.0, 0.3985)], (0, 0, 0), "drumskin", segs=22)
    for k in range(8):
        q = 2 * PI * k / 8
        c, s = math.cos(q), math.sin(q)
        a.box((0.012, 0.014, 0.020), (0.143 * c, 0.143 * s, 0.383), "steel", rot=(0, 0, q), bevel=0.002)
        a.tube([(0.143 * c, 0.143 * s, 0.375), (0.137 * c, 0.137 * s, 0.318)], 0.0028, "steel_dark", segs=5)
        a.lathe([(0.0, 0.0), (0.012, 0.004), (0.0, 0.010)], (0.108 * c, 0.108 * s, 0.283), "brass_old", rot=rot(RZ(q) @ RY(1.10)), segs=6)
    a.tube([(0.066 * math.cos(q), 0.066 * math.sin(q), 0.162) for q in [2 * PI * k / 18 for k in range(18)]], 0.006, "string_red", segs=5, closed=True)
    a.tube([(0.066, 0.01, 0.162), (0.092, 0.018, 0.120), (0.086, 0.022, 0.070)], 0.0045, "string_red", segs=5, smooth_path=2)
    a.lathe([(0.0, 0.0), (0.010, -0.006), (0.013, -0.045), (0.0, -0.046)], (0.086, 0.022, 0.072), "string_red", segs=7)


    a.thing("def")                                                            # a frame drum with bells and two flutes on a thong
    M = T3(0.010, -0.13, 0) @ RY(PI / 2)
    a.lathe([(0.150, 0.0), (0.156, 0.0), (0.156, 0.052), (0.150, 0.055), (0.146, 0.050), (0.146, 0.004)], M.to_translation(), "wood_red", rot=rot(M), segs=22)
    a.lathe([(0.1575, 0.040), (0.1575, 0.0555), (0.150, 0.0585), (0.10, 0.0575), (0.0, 0.0570)], M.to_translation(), "drumskin", rot=rot(M), segs=22)
    for k in range(15):
        q = 2 * PI * k / 15
        a.lathe([(0.004, 0.0), (0.004, 0.003), (0.0, 0.004)], (0.050, -0.13 + 0.1570 * math.sin(q), 0.1570 * math.cos(q)), "brass_old", rot=(0, PI / 2, 0), segs=6)
    for k in range(6):
        q = 2 * PI * (k + 0.5) / 6
        N = T3(0.026, -0.13, 0) @ RX(-q)
        bx(a, N, (0.030, 0.046, 0.004), (0, 0, 0.1555), "leather_black", bevel=0.0)
        for d in (0.159, 0.164):
            a.lathe([(0.019, 0.0), (0.012, 0.0014), (0.006, 0.004), (0.0, 0.0045)], N @ Vector((0, 0, d)), "gold_tin", rot=rot(N), segs=10)
    a.tube([(0.030, -0.13, 0.155), (0.022, -0.135, 0.20), (0.020, -0.125, 0.235)], 0.0030, "leather_brown", segs=4, smooth_path=2)
    nail(a, -0.127, 0.232)
    for i, (y, L, q, m) in enumerate(((0.140, 0.46, 0.09, "saz_wood"), (0.225, 0.36, -0.07, "wood_pale"))):
        M = T3(0.020, y, 0.20 - L / 2) @ RX(q)
        a.lathe([(0.006, -L / 2), (0.0125, -L / 2), (0.0135, -L / 2 + 0.012), (0.0115, -L / 2 + 0.03), (0.0115, L / 2 - 0.03), (0.0135, L / 2 - 0.012), (0.0120, L / 2), (0.006, L / 2)], M.to_translation(), m, rot=rot(M), segs=10)
        for k in range(6):
            cy(a, M, 0.0036, 0.0016, (0.0112, 0, -L * 0.33 + 0.036 * k), "leather_black", "X", segs=6)
        a.tube([M @ Vector((0.010, 0, L / 2 - 0.05)), (0.022, (y + 0.183) / 2, 0.215), (0.020, 0.183, 0.238)], 0.0024, "string_red", segs=4, smooth_path=2)
    nail(a, 0.183, 0.235)


# -- 2: the sportsman ------------------------------------------------------------------------------------------------
def sport(a, tin, book):
    a.thing("plan")
    a.paper("plan", 0.34, curl=0.012, tape=3, n=(3, 4), density=1.9)
    a.thing("pennants")
    for i, (y, z, q, L) in enumerate(((0.0, 0.20, 0.05, 0.50), (-0.05, -0.01, -0.06, 0.50), (0.02, -0.22, 0.04, 0.50))):
        M = T3(0.004 + 0.002 * i, y - L / 2, z) @ RX(q)
        h, n = L * 200 / 480, 8
        P, U = [], []
        for up in (0, 1):
            P.append([(0.004 + 0.007 * math.sin(k * 1.15 + i) * k / n, L * k / n, (up - 0.5) * h * (1 - 0.985 * k / n)) for k in range(n + 1)])
            U.append([(k / n, 0.5 + (up - 0.5) * (1 - 0.985 * k / n)) for k in range(n + 1)])
        patch(a, "pen%d" % (i + 1), P, U, M, 1.5)
        bx(a, M, (0.008, 0.012, h + 0.030), (0.004, -0.004, 0), WP, bevel=0.002)
        for s in (-1, 1):
            cy(a, M, 0.005, 0.004, (0.010, -0.004, s * (h / 2 + 0.005)), "brass_old", "X", segs=6)
    a.thing("gloves")
    nail(a, 0.0, 0.0, 0.0, 0.045, 0.0045)
    for s in (-1, 1):
        M = T3(0.066 + (0.012 if s > 0 else 0), s * 0.082, -0.245 - (0.03 if s > 0 else 0)) @ RX(s * 0.16) @ RZ(s * 0.35)
        P = lambda p: M @ Vector(p)
        L = []
        for z, rx, ry, dx in ((-0.128, 0.018, 0.022, 0.004), (-0.118, 0.040, 0.046, 0.004), (-0.090, 0.058, 0.066, 0.003), (-0.045, 0.064, 0.073, 0.002), (0.0, 0.061, 0.068, 0.0), (0.035, 0.050, 0.055, 0.0), (0.060, 0.043, 0.046, 0.0), (0.075, 0.042, 0.045, 0.0)):
            L.append([tuple(P((dx + rx * math.cos(2 * PI * k / 14), ry * math.sin(2 * PI * k / 14), z))) for k in range(14)])
        a.loft(L, "leather_red")
        L = [[tuple(P((r * math.cos(2 * PI * k / 14), r * 1.06 * math.sin(2 * PI * k / 14), z))) for k in range(14)] for z, r in ((0.068, 0.043), (0.072, 0.047), (0.125, 0.051), (0.129, 0.049), (0.128, 0.043), (0.100, 0.040))]
        a.loft(L, "cotton")
        a.tube([P((0.050 * math.cos(2 * PI * k / 14), 0.053 * math.sin(2 * PI * k / 14), 0.120)) for k in range(14)], 0.0045, "leather_red", segs=5, closed=True)
        q = M @ T3(0.030, -s * 0.058, -0.022) @ RX(s * 0.30) @ RZ(0.4)                                                   # thumb
        L = [[tuple(q @ Vector((r * math.cos(2 * PI * k / 10), r * 0.95 * math.sin(2 * PI * k / 10), z))) for k in range(10)] for z, r in ((-0.062, 0.008), (-0.054, 0.021), (-0.028, 0.027), (0.004, 0.025), (0.030, 0.012))]
        a.loft(L, "leather_red")
        a.tube([P((0.047, -0.012 * (1 if i % 2 else -1), 0.045 + i * 0.012)) for i in range(7)], 0.0022, "cotton", segs=4)
        a.tube([P((0.040, 0.0, 0.122)), (0.052, s * 0.028, -0.050), (0.040, s * 0.006, 0.002)], 0.0026, "cotton", segs=4, smooth_path=3)
    a.thing("trophy")                                                          # a cup out of tins and two spoons
    a.box((0.115, 0.115, 0.045), (0, 0, 0.0225), "wood_red", bevel=0.005, segs=2)
    a.box((0.090, 0.090, 0.016), (0, 0, 0.053), "wood_red", bevel=0.003)
    a.lathe([(0.036, 0.061), (0.038, 0.066), (0.030, 0.074), (0.013, 0.092), (0.011, 0.118), (0.017, 0.126), (0.017, 0.132), (0.012, 0.139), (0.022, 0.150), (0.054, 0.175), (0.066, 0.210), (0.070, 0.262), (0.075, 0.268), (0.075, 0.273), (0.069, 0.274), (0.064, 0.262), (0.058, 0.205), (0.0, 0.180)], (0, 0, 0), "gold_tin", segs=24)
    for s in (-1, 1):
        a.tube([(0, s * 0.060, 0.192), (0, s * 0.100, 0.186), (0, s * 0.122, 0.222), (0, s * 0.106, 0.256), (0, s * 0.073, 0.262)], 0.0046, "gold_tin", segs=5, smooth_path=3)
    decal(a, "cupplate", 0.082, 0.031, T3(0.0578 + 0.0004, 0, 0.0235), 2.0)
    pts = [(0.0665 + 0.004, (0.026 if k % 2 == 0 else 0.011) * math.sin(k * PI / 5), 0.232 + (0.026 if k % 2 == 0 else 0.011) * math.cos(k * PI / 5)) for k in range(10)]
    t = bmesh.new()
    c0, vs = t.verts.new((0.076, 0, 0.232)), [t.verts.new(p) for p in pts]
    for i in range(10):
        t.faces.new((c0, vs[i - 1], vs[i]))
    a.flat_add(t, "leather_red", (0, 0, 0), Matrix.Identity(4))
    a.thing("skiprope")
    a.box((0.016, 0.050, 0.075), (0.008, 0, 0), WP, bevel=0.003)
    a.tube([(0.012, 0, 0.005), (0.050, 0, 0.002), (0.062, 0, 0.020)], 0.0050, "steel_rusty", segs=6, smooth_path=2)
    P = []
    for i in range(4):
        w, d = 0.075 + 0.022 * i, 0.47 + 0.055 * math.sin(i * 2.1)
        for k in range(10):
            q = 2 * PI * (k + 0.5) / 10
            P.append((0.030 + 0.007 * i + 0.012 * math.cos(q), w * math.sin(q) * (1 - 0.45 * math.cos(q)), -d / 2 + 0.012 + d / 2 * math.cos(q)))
    a.tube(P, 0.0048, "cotton", segs=4, smooth_path=2)
    for i, (y, z, q) in enumerate(((-0.050, -0.30, 0.10), (0.062, -0.36, -0.14))):
        M = T3(0.052, y, z) @ RX(q)
        a.tube([M @ Vector((0, 0, 0.075)), M @ Vector((0, 0, 0.13)), (0.056, y * 0.45, -0.075), (0.050, y * 0.10, 0.006), (0.040, -y * 0.3, -0.03)], 0.0048, "cotton", segs=4, smooth_path=2)
        a.lathe([(0.0, -0.080), (0.012, -0.078), (0.0150, -0.068), (0.0125, -0.04), (0.0150, 0.0), (0.0125, 0.045), (0.0145, 0.066), (0.009, 0.078), (0.0, 0.079)], M.to_translation(), "paint_red" if i else "paint_blue", rot=rot(M), segs=12)
    a.thing("medball", 0.0)
    a.sphere(0.135, (0, 0, 0.133), "leather_brown", u=20, v=12)
    for M in (T3(0, 0, 0.133), T3(0, 0, 0.133) @ RX(PI / 2) @ RZ(0.3), T3(0, 0, 0.133) @ RY(PI / 2)):
        for d in (-0.045, 0.045):
            r = math.sqrt(0.1355 ** 2 - d * d)
            tb(a, M, [(r * math.cos(2 * PI * k / 16), r * math.sin(2 * PI * k / 16), d) for k in range(16)], 0.0020, "cotton", segs=3, closed=True)


# -- 3: the sailor ---------------------------------------------------------------------------------------------------
def sailor(a, tin, book):
    a.thing("fish")
    a.paper("fish", 0.42, curl=0.011, n=(4, 3), density=1.8)
    a.thing("net")                                                            # 1.7 m wide, z = 0 at its nails
    WN, HN = 1.7, 1.02
    nails = (-0.80, -0.28, 0.30, 0.80)

    def P(u, v):                                                              # u, v 0..1, v down
        y = (u - 0.5) * 1.6
        sag = 0.0
        for p, q in zip(nails, nails[1:]):
            if p <= y <= q:
                f = (y - p) / (q - p)
                sag = 0.10 * 4 * f * (1 - f)
        d = HN * (0.78 + 0.22 * math.sin(u * 5.2 + 0.6))
        y2 = y * (1 - 0.10 * v) + 0.05 * math.sin(v * 3)
        x = 0.012 + 0.030 * math.sin(v * PI) * (0.6 + 0.4 * math.sin(u * 17)) + 0.012 * noise.noise(Vector((u * 9, v * 6, 0)))
        return Vector((max(0.006, x), y2, -sag * (1 - 0.6 * v) - v * d))
    a.density = 0.6
    nu, nv = 15, 8
    for sg in (1, -1):
        for k in range(-nv, nu + 1):
            pts = [((k + i if sg > 0 else nu - k - i) / nu, i / nv) for i in range(nv + 1)]
            pts = [P(u, v) for u, v in pts if -1e-6 <= u <= 1 + 1e-6]
            if len(pts) >= 2:
                a.tube(pts, 0.0024, "net", segs=3)
    a.density = 0.8
    top = [P(i / 18, 0) for i in range(19)]
    a.tube(top, 0.0065, "rope", segs=4)
    a.tube([P(i / 14, 1) for i in range(15)], 0.0050, "rope", segs=4)
    for i in range(8):
        u = 0.07 + 0.123 * i
        p, q = P(u, 0), P(u + 0.02, 0)
        d = (q - p).normalized()
        M = Matrix.Translation(p + Vector((0.016, 0, -0.004))) @ rot(Vector((0, 0, 1)).rotation_difference(d).to_matrix().to_4x4())
        a.lathe([(0.0, -0.038), (0.018, -0.034), (0.027, -0.012), (0.027, 0.012), (0.018, 0.034), (0.0, 0.038)], M.to_translation(), "cork" if i % 3 else "buoy_red", rot=rot(M), segs=9)
    for y in nails:
        nail(a, y, 0.004, 0.0, 0.03, 0.004)
    c = P(0.60, 0.52) + Vector((0.052, 0, 0))
    a.sphere(0.066, c, "glass_green", u=12, v=8)
    for M in (Matrix.Translation(c), Matrix.Translation(c) @ RX(PI / 2), Matrix.Translation(c) @ RX(PI / 4), Matrix.Translation(c) @ RX(-PI / 4)):
        tb(a, M, [(0.0675 * math.cos(2 * PI * k / 14), 0.0675 * math.sin(2 * PI * k / 14), 0) for k in range(14)], 0.0024, "rope", segs=3, closed=True)
    c = P(0.27, 0.60) + Vector((0.012, 0, 0))                                      # starfish
    t = bmesh.new()
    m, ring = t.verts.new(c + Vector((0.022, 0, 0))), []
    for k in range(10):
        r = 0.082 if k % 2 == 0 else 0.030
        ring.append(t.verts.new(c + Vector((0.004, r * math.sin(k * PI / 5 + 0.3), r * math.cos(k * PI / 5 + 0.3)))))
    for k in range(10):
        t.faces.new((m, ring[k - 1], ring[k])).smooth = True
    a.density = 1.0
    a.flat_add(t, "starfish", (0, 0, 0), Matrix.Identity(4))
    c = P(0.83, 0.42) + Vector((0.004, 0, 0))                                      # scallop
    t = bmesh.new()
    b, fan = t.verts.new(c + Vector((0.006, 0, -0.045))), []
    for k in range(13):
        q = -1.05 + 2.1 * k / 12
        r = 0.090 + (0.005 if k % 2 else 0)
        fan.append((t.verts.new(c + Vector((0.026 + (0.007 if k % 2 else 0), 0.55 * r * math.sin(q), -0.045 + 0.55 * r * math.cos(q)))), t.verts.new(c + Vector((0.004, r * math.sin(q), -0.045 + r * math.cos(q))))))
    for p, q in zip(fan, fan[1:]):
        t.faces.new((b, p[0], q[0])), t.faces.new((p[0], p[1], q[1], q[0]))
    a.flat_add(t, "shell", (0, 0, 0), Matrix.Identity(4))

    a.thing("lifebuoy")
    R, r = 0.225, 0.062
    for q0, m in ((-PI / 4, "buoy_white"), (PI / 4, "buoy_red"), (3 * PI / 4, "buoy_white"), (5 * PI / 4, "buoy_red")):
        a.loft(torus_arc(R, r, q0, q0 + PI / 2, 7, 12), m, cap0=False, cap1=False)
        w = torus_arc(R, r, q0 - 0.09, q0 + 0.09, 2, 12, 0.003)
        a.loft(w, "cotton", cap0=False, cap1=False)
        c = Vector((r, R * math.sin(q0), R * math.cos(q0)))
    for top in (True, False):
        P2, U = [], []
        for j in range(4):
            b = -0.62 + 1.24 * j / 3
            row, u = [], []
            for i in range(11):
                f = i / 10
                q = (-0.62 + 1.24 * f) if top else PI + 0.62 - 1.24 * f
                k = R + (r + 0.0016) * math.sin(b) * (1 if top else -1)
                row.append((r + (r + 0.0016) * math.cos(b), k * math.sin(q), k * math.cos(q)))
                u.append(((f if top else f) * 0.5 + (0 if top else 0.5), j / 3))
            P2.append(row), U.append(u)
        patch(a, "buoy", P2, U, None, 1.7)
    rp = []
    for i in range(32):
        q = PI / 4 + 2 * PI * i / 32
        s = abs(math.sin((q - PI / 4) * 2))
        rp.append((r * (0.9 - 0.25 * s), (R + r + 0.006 + 0.028 * s) * math.sin(q), (R + r + 0.006 + 0.028 * s) * math.cos(q)))
    a.tube(rp, 0.0062, "rope", segs=5, closed=True)
    nail(a, 0, R - r - 0.004, 0.0, 0.150, 0.006)

    a.thing("knotboard")
    a.box((0.018, 0.50, 0.36), (0.010, 0, 0), "wood_pale", bevel=0.005)
    for z in (-0.168, 0.168):
        a.box((0.010, 0.52, 0.026), (0.022, 0, z), "wood_red", bevel=0.003)
    for y in (-0.247, 0.247):
        a.box((0.010, 0.026, 0.36), (0.022, y, 0), "wood_red", bevel=0.003)
    decal(a, "knots", 0.30, 0.0386, T3(0.0198, 0, 0.128), 1.9)
    x, r = 0.028, 0.0068
    # figure of eight
    K = [(0, -0.075), (0, -0.040), (0.018, -0.022), (0.022, 0.0), (-0.018, 0.028), (-0.016, 0.050), (0.004, 0.056), (0.020, 0.044), (0.014, 0.022), (-0.022, 0.0), (-0.020, -0.022), (0.004, -0.030), (0.012, 0.0), (0.004, 0.030), (0.0, 0.085)]
    a.tube([(x + 0.007 * (1 if i % 2 else -1) * (0 < i < len(K) - 1), -0.170 + y, -0.02 + z) for i, (y, z) in enumerate(K)], r, "rope", segs=6, smooth_path=2)
    # bowline: the eye and its knot
    a.tube([(x, -0.058, 0.075), (x, -0.058, 0.020), (x + 0.004, -0.085, -0.030), (x, -0.078, -0.082), (x, -0.052, -0.100), (x, -0.026, -0.080), (x + 0.004, -0.022, -0.030), (x + 0.010, -0.056, 0.004), (x + 0.012, -0.078, 0.018), (x + 0.002, -0.066, 0.040), (x + 0.010, -0.042, 0.030), (x + 0.008, -0.040, -0.030)], r, "rope", segs=6, smooth_path=2)
    # reef knot, two colours
    for s, m in ((1, "rope"), (-1, "string_red")):
        a.tube([(x + 0.004 * s, 0.062 + 0.016 * 0 + s * 0.0 + (0.062 if s < 0 else -0.002), 0.035), (x + 0.006 * s, 0.092 + s * 0.012 * -1, 0.024), (x - 0.003 * s, 0.092 + s * 0.022, 0.018), (x + 0.008, 0.092 + s * 0.030, 0.0), (x - 0.003 * s, 0.092 + s * 0.022, -0.018), (x + 0.006 * s, 0.092 - s * 0.012, -0.024), (x + 0.004 * s, 0.062 + (0.062 if s < 0 else -0.002), -0.035)], r, m, segs=6, smooth_path=3)
    # turns round a cleat
    cy(a, T3(0.045, 0.192, 0.01), 0.010, 0.110, (0, 0, 0), "brass_old", "Z", segs=9)
    cy(a, T3(0.030, 0.192, 0.01), 0.010, 0.030, (0, 0, 0), "brass_old", "X", segs=8)
    K = [(0.192, -0.085)]
    for i in range(4):
        K += [(0.192 - 0.022, -0.012 - 0.0 + 0.004 * i), (0.192 + 0.022, 0.034 - 0.004 * i), (0.192 + 0.020, -0.012 + 0.004 * i), (0.192 - 0.022, 0.034 - 0.004 * i)]
    a.tube([(x + 0.012 + (0.016 if i % 2 else 0.004), y, z) for i, (y, z) in enumerate(K)], 0.0058, "rope", segs=5, smooth_path=2)

    a.thing("ropeshelf")                                                      # z = 0: the top of the plank
    a.density = 0.85
    a.box((0.185, 0.66, 0.024), (0.100, 0, -0.012), "wood_pale", bevel=0.004, warp=0.002, cuts=1)
    for y in (-0.27, 0.27):
        a.lathe([(0.012, 0.0), (0.012, 0.045), (0.020, 0.052), (0.020, 0.062), (0.0, 0.066)], (0, y, 0.30), "wood_red", rot=(0, PI / 2, 0), segs=10)
        a.tube([(0.030, y - 0.003, 0.312), (0.100, y - 0.004, 0.155), (0.170, y, 0.0), (0.172, y, -0.034)], 0.0066, "rope", segs=6)
        a.tube([(0.030, y + 0.003, 0.312), (0.030, y + 0.005, 0.150), (0.030, y, 0.0), (0.030, y, -0.034)], 0.0066, "rope", segs=6)
        for x in (0.030, 0.172):
            a.sphere(0.0145, (x, y, -0.034), "rope", scale=(1, 1, 0.8), u=8, v=6)
            a.tube([(x, y, -0.040), (x + 0.004, y + 0.004, -0.066)], 0.0072, "rope", segs=5)

    a.thing("bottleship")                                                     # the front of the glass is left out, else nobody sees the ship
    R0 = 0.066
    prof = [(-0.150, 0.0), (-0.150, 0.045), (-0.144, 0.060), (-0.130, R0), (0.060, R0), (0.085, 0.060), (0.112, 0.040), (0.128, 0.024), (0.150, 0.019)]
    t, G = bmesh.new(), {}
    ang = [math.radians(105 + 225 * k / 12) for k in range(13)]                         # 90 = up, 0 = to the front
    for side in (0, 1):
        for i, (y, q) in enumerate(prof):
            for k, b in enumerate(ang):
                q2 = max(0.0, q - 0.003 * side)
                G[side, i, k] = t.verts.new((q2 * math.cos(b), y, q2 * math.sin(b)))
    n, m = len(prof), len(ang)
    for i in range(n - 1):
        for k in range(m - 1):
            t.faces.new((G[0, i, k], G[0, i, k + 1], G[0, i + 1, k + 1], G[0, i + 1, k])).smooth = True
            t.faces.new((G[1, i, k], G[1, i + 1, k], G[1, i + 1, k + 1], G[1, i, k + 1])).smooth = True
        for k, o in ((0, 1), (m - 1, 0)):
            f = [G[0, i, k], G[0, i + 1, k], G[1, i + 1, k], G[1, i, k]]
            t.faces.new(f if o else f[::-1])
    bmesh.ops.remove_doubles(t, verts=t.verts, dist=0.00005)
    bmesh.ops.translate(t, verts=t.verts, vec=(0, 0, 0.082))
    held(a, t, "glass_green")
    a.lathe([(0.021, 0.145), (0.024, 0.150), (0.024, 0.162), (0.019, 0.164), (0.019, 0.176), (0.015, 0.195), (0.0, 0.196)], (0, 0, 0.082), "cork", rot=(-PI / 2, 0, 0), segs=12)
    a.lathe([(0.019, 0.112), (0.0205, 0.150)], (0, 0, 0.082), "glass_green", rot=(-PI / 2, 0, 0), segs=12)
    sea = [[(x, y, 0.082 + z + 0.004 * math.sin(y * 90 + x * 60)) for x, z in ((-0.056, -0.022), (-0.03, -0.018), (0.0, -0.016), (0.03, -0.020), (0.055, -0.026), (0.045, -0.050), (0.0, -0.062), (-0.045, -0.046))] for y in (-0.140, -0.10, -0.06, -0.02, 0.02, 0.055)] + [[(x * 0.5, 0.088, 0.082 + z * 0.6) for x, z in ((-0.056, -0.022), (-0.03, -0.018), (0.0, -0.016), (0.03, -0.020), (0.055, -0.026), (0.045, -0.050), (0.0, -0.062), (-0.045, -0.046))]]
    a.loft(sea, "sea_putty")
    hull = [[(0.010 + hw * c, y, 0.060 + z) for c, z in ((-1, h), (-0.7, 0.004), (0, -0.004), (0.7, 0.004), (1, h))] for y, hw, h in ((-0.092, 0.012, 0.034), (-0.075, 0.017, 0.026), (-0.03, 0.020, 0.020), (0.010, 0.018, 0.021), (0.040, 0.004, 0.032))]
    a.loft(hull, "wood_red", smooth=False)
    a.tube([(0.010, 0.036, 0.090), (0.010, 0.066, 0.102)], 0.0014, WP, segs=4)
    for y, h, rows in ((-0.062, 0.128, 2), (-0.022, 0.138, 3), (0.014, 0.126, 2)):
        a.tube([(0.010, y, 0.075), (0.010, y, h)], 0.0016, WP, segs=4)
        for j in range(rows):
            z0, z1 = 0.086 + j * (h - 0.088) / rows, 0.086 + (j + 0.88) * (h - 0.088) / rows
            w = 0.0165 - 0.0025 * j
            xs = [(0.013 + 0.007 * math.sin(PI * f), w * (1 - 0.12 * f), z0 + (z1 - z0) * f) for f in (0, 0.5, 1)]
            a.loft([[(q, y - v, z), (q, y + v, z), (q - 0.0016, y + v, z), (q - 0.0016, y - v, z)] for q, v, z in xs], "sail", smooth=False)
    for y in (-0.095, 0.050):
        for x in (-0.030, 0.030):
            a.box((0.040, 0.014, 0.012), (x * 1.0, y, 0.014), "wood_red", rot=(0, -0.55 if x > 0 else 0.55, 0), bevel=0.002)
        a.box((0.092, 0.018, 0.010), (0, y, 0.005), "wood_red", bevel=0.002)

    a.thing("boots", 0.0)
    for y, x, q, tilt in ((-0.075, 0.0, 0.10, 0.0), (0.085, 0.040, -0.28, 0.0)):
        M = T3(x, y, 0) @ RZ(q)
        L = []
        for z, cx, hl, hw in ((0.0, 0.045, 0.138, 0.044), (0.020, 0.045, 0.141, 0.047), (0.024, 0.043, 0.134, 0.043), (0.050, 0.042, 0.132, 0.046), (0.078, 0.026, 0.112, 0.046), (0.105, 0.004, 0.084, 0.044), (0.140, -0.014, 0.063, 0.045), (0.21, -0.018, 0.061, 0.050), (0.29, -0.017, 0.064, 0.054), (0.355, -0.017, 0.067, 0.057), (0.360, -0.017, 0.071, 0.061), (0.378, -0.017, 0.071, 0.061), (0.381, -0.017, 0.066, 0.056), (0.34, -0.017, 0.060, 0.050), (0.24, -0.016, 0.052, 0.042)):
            ring = []
            for k in range(16):
                c, s = math.cos(2 * PI * k / 16), math.sin(2 * PI * k / 16)
                w = hw * (1.0 + (0.12 * c if z < 0.09 else 0))
                ring.append(tuple(M @ Vector((cx + hl * math.copysign(abs(c) ** (0.85 if z < 0.09 else 1), c), w * s, z))))
            L.append(ring)
        a.loft(L[:3], "rubber")
        a.loft(L[2:], "boot_yellow")
        for k in (-1, 1):
            tb(a, M, [(-0.017, k * 0.055, 0.350), (-0.017, k * 0.068, 0.372), (-0.017, k * 0.060, 0.392), (-0.017, k * 0.050, 0.372)], 0.0040, "boot_yellow", segs=5, smooth_path=2)
    a.thing("fishcrate", 0.0)                                                 # today's catch, none of it two metres long
    a.density = 0.85
    D, Wd, H = 0.32, 0.52, 0.15
    for s in (-1, 1):
        for i in range(2):
            a.box((0.012, Wd, 0.058), (s * (D / 2 - 0.006), 0, 0.045 + 0.070 * i), WP, bevel=0.002)
        a.box((D - 0.026, 0.014, H - 0.01), (0, s * (Wd / 2 - 0.007), H / 2 + 0.005), WP, bevel=0.002)
        a.box((D - 0.08, 0.020, 0.022), (0, s * (Wd / 2 + 0.008), H - 0.030), WP, bevel=0.003)
        for y in (-1, 1):
            a.box((0.022, 0.022, H), (s * (D / 2 - 0.024), y * (Wd / 2 - 0.026), H / 2), WP, bevel=0.0)
    a.box((D - 0.024, Wd - 0.028, 0.010), (0, 0, 0.020), WP, bevel=0.0)
    t = bmesh.new()                                                              # crushed ice
    G = [[t.verts.new((-0.145 + 0.29 * i / 6, -0.243 + 0.486 * j / 10, 0.098 + 0.018 * noise.noise(Vector((i * 1.7, j * 1.9, 4))))) for j in range(11)] for i in range(7)]
    for A, B in zip(G, G[1:]):
        for j in range(10):
            t.faces.new((A[j], B[j], B[j + 1], A[j + 1]))
    held(a, t, "ice")
    for x, y, z, q, L, m in ((-0.075, -0.02, 0.122, 0.10, 0.36, "scales"), (0.005, 0.03, 0.124, -0.12, 0.33, "scales_red"), (0.085, -0.02, 0.122, 0.08, 0.38, "scales"), (-0.030, 0.0, 0.156, 0.35, 0.30, "scales")):
        M = T3(x, y, z) @ RZ(q)
        ring = []
        for f, w, h in ((-0.50, 0.006, 0.006), (-0.44, 0.018, 0.013), (-0.33, 0.030, 0.019), (-0.15, 0.037, 0.022), (0.08, 0.031, 0.018), (0.26, 0.016, 0.011), (0.36, 0.009, 0.007), (0.42, 0.022, 0.004), (0.50, 0.040, 0.0025)):
            ring.append([tuple(M @ Vector((w * math.cos(2 * PI * k / 10), f * L, h * math.sin(2 * PI * k / 10)))) for k in range(10)])
        a.loft(ring, m)
        t = bmesh.new()
        for s in (1, -1):
            b0 = M @ Vector((s * 0.034, -0.02 * L, 0.004))
            v = [t.verts.new(p) for p in (b0 - (M.to_3x3() @ Vector((0, 0.045, 0))), M @ Vector((s * 0.056, 0.10 * L, 0.004)), b0 + (M.to_3x3() @ Vector((-s * 0.006, 0.055, 0))))]
            t.faces.new(v if s < 0 else v[::-1])
            t.faces.new([t.verts.new(p.co - Vector((0, 0, 0.001))) for p in (v[::-1] if s < 0 else v)])
        held(a, t, m)
        a.lathe([(0.0065, 0.0), (0.0050, 0.0020), (0.0, 0.0028)], M @ Vector((0.006, -0.40 * L, 0.0145)), "bone", rot=rot(M), segs=8)
        a.lathe([(0.0034, 0.0), (0.0, 0.0012)], M @ Vector((0.006, -0.40 * L, 0.0172)), "leather_black", rot=rot(M), segs=6)
        tb(a, M, [(-0.018, -0.29 * L, 0.0165), (0.0, -0.27 * L, 0.0205), (0.020, -0.29 * L, 0.0145)], 0.0014, "leather_black", segs=3)
    a.thing("oar", 0.0)                                                       # leans back against a wall at x = 0
    M = T3(0.30, 0, 0.008) @ RY(-0.150) @ RX(0.045)
    a.density = 0.8
    tb(a, M, [(0, 0, 0.0), (0, 0, 0.5), (0, 0, 1.0), (0, 0, 1.45)], 0.019, WP, segs=10)
    L = []
    for z, w, th in ((1.36, 0.017, 0.017), (1.42, 0.026, 0.016), (1.50, 0.054, 0.012), (1.62, 0.068, 0.009), (1.80, 0.074, 0.008), (1.93, 0.072, 0.008), (1.955, 0.060, 0.007)):
        L.append([tuple(M @ Vector((th * math.sin(2 * PI * k / 10), w * math.cos(2 * PI * k / 10), z))) for k in range(10)])
    a.loft(L[:4], WP), a.loft([[tuple(Vector(p) + Vector((0, 0, 0))) for p in l] for l in L[3:]], "buoy_red")
    for z in (1.62, 1.72):
        a.loft([[tuple(M @ Vector((0.0115 * math.sin(2 * PI * k / 10), (0.0705 if z < 1.7 else 0.0735) * math.cos(2 * PI * k / 10), z + d))) for k in range(10)] for d in (0.0, 0.035)], "buoy_white")
    a.lathe([(0.020, 0.0), (0.027, 0.004), (0.027, 0.055), (0.020, 0.060)], (M @ Vector((0, 0, 0.62))), "leather_brown", rot=rot(M), segs=12)
    a.lathe([(0.0, 0.0), (0.022, 0.002), (0.024, 0.02), (0.019, 0.045)], M.to_translation(), "steel_rusty", rot=rot(M), segs=10)
    a.thing("ropecoil", 0.0)
    P3 = []
    for i in range(6 * 14 + 1):
        q, k = 2 * PI * i / 14, i / 14
        rr = 0.205 - 0.010 * math.sin(k * 2.3) - 0.018 * (k > 3) * (k - 3)
        P3.append((rr * math.cos(q), rr * math.sin(q), 0.018 + 0.027 * k + 0.004 * math.sin(q * 3 + k)))
    a.tube(P3, 0.0175, "rope", segs=5)
    a.tube([P3[-1], (0.12, 0.10, 0.205), (0.02, 0.05, 0.20), (-0.06, -0.08, 0.17), (0.02, -0.16, 0.19), (0.10, -0.23, 0.175), (0.15, -0.265, 0.08), (0.20, -0.29, 0.019), (0.31, -0.26, 0.018)], 0.0175, "rope", segs=5, smooth_path=3)
    a.sphere(0.024, (0.31, -0.26, 0.022), "rope", u=8, v=6)


# -- 4: the gardener -------------------------------------------------------------------------------------------------
def sprig(a, t, top, l, n, size, w=0.32, out=0.6):
    """leaves along a stem that hangs down from top"""
    for k in range(n):
        f = (k + 0.5) / n
        q = k * 2.4 + top.y * 40
        leaf(t, top + Vector((0, 0, -l * (0.25 + 0.75 * f))), Vector((math.cos(q) * out, math.sin(q) * out, -0.75)), size * (0.8 + 0.4 * math.sin(k * 1.7) ** 2), w)


def garden(a, tin, book):
    a.thing("tomato")
    a.paper("tomato", 0.54, curl=0.016, n=(4, 5), density=1.8)
    a.thing("herbs")                                                          # 1.7 m of cord with bunches; z = 0 its ends
    for y in (-0.85, 0.85):
        a.tube([(0.0, y, 0), (0.11, y, 0.0), (0.125, y, 0.016)], 0.0045, "steel_rusty", segs=6)
    line = lambda y: Vector((0.118, y, 0.006 - 0.055 * (1 - (y / 0.85) ** 2)))
    a.tube([line(-0.85 + 1.7 * k / 14) for k in range(15)], 0.0032, "rope", segs=4)
    for y, kind in ((-0.68, "herb_green"), (-0.40, "lavender"), (-0.08, "pepper"), (0.27, "herb_grey"), (0.60, "marigold")):
        p = line(y) + Vector((0, 0, -0.004))
        a.tube([p + Vector((0, 0, 0.004)), p + Vector((0.003, 0, -0.045))], 0.0022, "rope", segs=4)
        if kind == "pepper":
            c = p + Vector((0, 0, -0.03))
            a.tube([c, c + Vector((0, 0.004, -0.36))], 0.0024, "rope", segs=4)
            for k in range(17):
                q, z = k * 2.4, -0.012 - 0.0195 * k
                d = Vector((math.cos(q), math.sin(q), -0.55 - 0.3 * math.sin(k * 3.1)))
                b0 = c + Vector((0, 0, z))
                M = Matrix.Translation(b0 + d * 0.006) @ rot(Vector((0, 0, -1)).rotation_difference(d.normalized()).to_matrix().to_4x4())
                a.lathe([(0.0, 0.0), (0.0105, -0.006), (0.0115, -0.022), (0.0075, -0.050), (0.0, -0.074)], M.to_translation(), "pepper", rot=rot(M), segs=5)
                a.lathe([(0.0, 0.012), (0.002, 0.010), (0.008, -0.002), (0.0, -0.003)], M.to_translation(), "herb_green", rot=rot(M), segs=5)
            continue
        c = p + Vector((0.003, 0, -0.045))
        a.lathe([(0.0, 0.052), (0.024, 0.048), (0.011, 0.004), (0.012, -0.012), (0.026, -0.075), (0.0, -0.08)], c, "herb_grey" if kind == "herb_grey" else "herb_green", segs=9)
        for z in (0.004, -0.004):
            a.tube([c + Vector((0.0125 * math.cos(2 * PI * k / 8), 0.0125 * math.sin(2 * PI * k / 8), z)) for k in range(8)], 0.0026, "string_red" if kind != "marigold" else "rope", segs=3, closed=True)
        t = bmesh.new()
        for s in range(5):
            q = s * 1.26 + y * 7
            r0 = Vector((0.030 * math.cos(q), 0.042 * math.sin(q), 0)) * (0.35 if s == 0 else 1)
            sprig(a, t, c + r0 * 0.35 + Vector((0, 0, 0.03)), 0.24 + 0.05 * math.sin(s * 2), 6 if kind != "herb_grey" else 5, 0.050 if kind == "herb_green" else 0.044 if kind == "herb_grey" else 0.034, 0.34 if kind != "lavender" else 0.14, 0.75)
        held(a, t, "herb_green" if kind in ("lavender", "marigold") else kind)
        if kind in ("lavender", "marigold"):
            for s in range(9 if kind == "lavender" else 7):
                q = s * 2.4
                r = 0.058 * math.sqrt((s + 0.5) / 8)
                b0 = c + Vector((r * math.cos(q), r * math.sin(q), -0.17 - 0.035 * math.sin(s * 1.9)))
                a.tube([c + Vector((0, 0, -0.06)), b0], 0.0018, "herb_green", segs=3)
                if kind == "lavender":
                    a.lathe([(0.0, 0.004), (0.008, -0.004), (0.0065, -0.014), (0.0095, -0.024), (0.006, -0.038), (0.0065, -0.050), (0.0, -0.066)], b0, "lavender", segs=5)
                else:
                    a.lathe([(0.0, 0.006), (0.012, 0.0), (0.024, -0.016), (0.020, -0.022), (0.010, -0.026), (0.0, -0.024)], b0, "marigold", segs=7)
    a.thing("wateringcan", 0.0)
    a.lathe([(0.0, 0.004), (0.104, 0.004), (0.108, 0.0), (0.112, 0.006), (0.110, 0.012), (0.110, 0.190), (0.113, 0.196), (0.110, 0.204), (0.074, 0.232), (0.070, 0.232), (0.066, 0.200), (0.0, 0.200)], (0, 0, 0), "can_teal", segs=20)
    for z in (0.052, 0.150):
        a.tube([(0.111 * math.cos(2 * PI * k / 20), 0.111 * math.sin(2 * PI * k / 20), z) for k in range(20)], 0.0035, "can_teal", segs=4, closed=True)
    a.tube([(0.100, 0, 0.045), (0.180, 0, 0.115), (0.245, 0, 0.215), (0.285, 0, 0.202)], 0.0165, "can_teal", segs=8, smooth_path=2)
    M = T3(0.283, 0, 0.200) @ RY(0.72)
    a.lathe([(0.015, 0.0), (0.020, 0.010), (0.044, 0.040), (0.046, 0.046), (0.0, 0.054)], M.to_translation(), "gold_tin", rot=rot(M), segs=14)
    a.tube([(0.112, 0.0, 0.180), (0.150, 0, 0.170), (0.178, 0, 0.128)], 0.0045, "can_teal", segs=5)
    a.tube([(-0.110, 0, 0.060), (-0.165, 0, 0.070), (-0.190, 0, 0.150), (-0.160, 0, 0.240), (-0.080, 0, 0.300), (0.020, 0, 0.292), (0.068, 0, 0.232)], 0.0078, "can_teal", segs=7, smooth_path=3)
    a.lathe([(0.0105, -0.045), (0.0125, -0.040), (0.0125, 0.040), (0.0105, 0.045)], (-0.030, 0, 0.302), WP, rot=(0, PI / 2 + 0.03, 0), segs=9)
    a.thing("seedtray", 0.0)                                                  # a box of earth on legs
    a.density = 0.85
    D, Wd, H = 0.36, 0.66, 0.50
    for x in (-1, 1):
        a.box((0.016, Wd, 0.055), (x * (D / 2 - 0.008), 0, H - 0.030), W, bevel=0.003)
        a.box((0.016, Wd, 0.055), (x * (D / 2 - 0.008), 0, H - 0.090), W, bevel=0.003)
        for y in (-1, 1):
            a.box((0.034, 0.034, H - 0.02), (x * (D / 2 - 0.033), y * (Wd / 2 - 0.033), (H - 0.02) / 2), W, bevel=0.003)
        a.box((0.018, Wd - 0.06, 0.036), (x * (D / 2 - 0.033), 0, 0.14), W, bevel=0.002)
    for y in (-1, 1):
        a.box((D - 0.032, 0.016, 0.115), (0, y * (Wd / 2 - 0.008), H - 0.060), W, bevel=0.003)
        a.box((D - 0.09, 0.018, 0.036), (0, y * (Wd / 2 - 0.033), 0.17), W, bevel=0.002)
    for i in range(3):
        a.box((0.095, Wd - 0.05, 0.012), (-0.110 + 0.110 * i, 0, 0.164), W, bevel=0.002)
    t = bmesh.new()
    G = [[t.verts.new((-0.163 + 0.326 * i / 6, -0.313 + 0.626 * j / 12, H - 0.020 + 0.009 * math.cos(i * 2 * PI / 2) + 0.006 * noise.noise(Vector((i * 1.3, j * 0.9, 0)))) ) for j in range(13)] for i in range(7)]
    for A, B in zip(G, G[1:]):
        for j in range(12):
            t.faces.new((A[j], B[j], B[j + 1], A[j + 1])).smooth = True
    held(a, t, "soil")
    t = bmesh.new()
    for i in range(3):
        for j in range(6):
            b0 = Vector((-0.108 + 0.108 * i + rnd(a, -0.008, 0.008), -0.255 + 0.102 * j + rnd(a, -0.010, 0.010), H - 0.018))
            h = {0: 0.15, 1: 0.095, 2: 0.055}[i] * rnd(a, 0.75, 1.2)                          # the big ones at the back
            tip = b0 + Vector((rnd(a, -0.010, 0.010), rnd(a, -0.012, 0.012), h))
            a.tube([b0, (b0 + tip) / 2 + Vector((0.003, 0, 0)), tip], 0.0022, "leaf", segs=3)
            for k in range({0: 6, 1: 4, 2: 3}[i]):
                q = k * 2.4 + j
                leaf(t, b0.lerp(tip, 1 - 0.14 * k), Vector((math.cos(q), math.sin(q), 0.35)), 0.030 + 0.13 * h * (0.8 + 0.2 * (k % 2)), 0.33)
    held(a, t, "leaf")
    for y, tile in ((-0.21, "seed1"), (0.0, "seed5")):
        a.tube([(0.150, y, H - 0.03), (0.152, y, H + 0.085)], 0.0035, WP, segs=5)
        decal(a, tile, 0.050, 0.0688, T3(0.157, y, H + 0.070) @ RY(-0.12), 2.0)
        bx(a, T3(0.1550, y, H + 0.070) @ RY(-0.12), (0.002, 0.050, 0.069), (0, 0, 0), "pages", bevel=0)
    a.lathe([(0.030, 0.0), (0.041, 0.055), (0.045, 0.056), (0.046, 0.074), (0.041, 0.075), (0.036, 0.050)], (0.03, -0.17, 0.170), "terracotta", segs=14)
    a.lathe([(0.030, 0.0), (0.041, 0.055), (0.045, 0.056), (0.046, 0.074), (0.041, 0.075), (0.036, 0.050), (0.0, 0.050)], (0.03, -0.17, 0.192), "terracotta", segs=14)
    L = []                                                                      # a small sack of earth
    for z, r, k in ((0.0, 0.085, 0), (0.02, 0.098, 0), (0.07, 0.096, 0), (0.115, 0.078, 0.004), (0.145, 0.040, 0.008), (0.160, 0.030, 0.006), (0.190, 0.050, 0.012), (0.196, 0.044, 0.012)):
        L.append([((r + k * math.sin(q * 7)) * 0.9 * math.cos(q), 0.13 + (r + k * math.sin(q * 7)) * math.sin(q), 0.170 + z) for q in [2 * PI * i / 18 for i in range(18)]])
    a.loft(L, "sack")
    a.tube([(0.030 * math.cos(q), 0.13 + 0.033 * math.sin(q), 0.327) for q in [2 * PI * i / 12 for i in range(12)]], 0.0045, "rope", segs=5, closed=True)
    a.thing("strawhat")
    M = T3(0.012, 0, 0) @ RY(0.10) @ RX(0.25)
    P = [(0.198, 0.014), (0.200, 0.018), (0.170, 0.008), (0.135, 0.006), (0.108, 0.012), (0.103, 0.030), (0.099, 0.075), (0.090, 0.098), (0.060, 0.110), (0.0, 0.108)]
    t, rings = bmesh.new(), []
    for i, (r, z) in enumerate(P):
        rings.append([t.verts.new((r * math.cos(2 * PI * k / 26), r * math.sin(2 * PI * k / 26), z + (0.016 * math.sin(4 * PI * k / 26 + 0.5) * (r / 0.2) ** 3 if r > 0.12 else 0))) for k in range(26)] if r > 0 else [t.verts.new((0, 0, z))])
    for A, B in zip(rings, rings[1:]):
        for k in range(26):
            if len(B) == 1:
                t.faces.new((A[k], A[(k + 1) % 26], B[0])).smooth = True
            else:
                t.faces.new((A[k], A[(k + 1) % 26], B[(k + 1) % 26], B[k])).smooth = True
    a.add(t, "straw", M.to_translation(), rot(M @ RY(PI / 2)))
    a.lathe([(0.1085, 0.012), (0.1100, 0.016), (0.1060, 0.040), (0.1035, 0.040)], M.to_translation(), "leather_red", rot=rot(M @ RY(PI / 2)), segs=26)
    for i, r in enumerate((0.125, 0.145, 0.165, 0.185)):                             # the plaits
        tb(a, M, [(0.0075 + (r - 0.135) * 0.10 + 0.016 * math.sin(4 * PI * k / 26 + 0.5) * (r / 0.2) ** 3 + 0.002, r * math.sin(2 * PI * k / 26), -r * math.cos(2 * PI * k / 26)) for k in range(26)], 0.0022, "straw", segs=3, closed=True)
    t = bmesh.new()
    for k in range(5):
        leaf(t, M @ Vector((0.034, 0.105, -0.02)), Vector((0.3, 0.55 * math.cos(k * 1.2 - 1.0) + 0.6, 0.9 * math.sin(k * 1.2 - 2.0) + 0.2)), 0.050, 0.25)
    held(a, t, "herb_green")
    a.thing("hangpot")                                                        # z = 0: the bracket
    a.box((0.012, 0.030, 0.150), (0.006, 0, -0.045), "steel_dark", bevel=0.002)
    a.tube([(0.010, 0, 0.0), (0.200, 0, 0.0), (0.215, 0, 0.010), (0.208, 0, 0.026)], 0.0060, "steel_dark", segs=6)
    a.tube([(0.010, 0, -0.105), (0.050, 0, -0.095), (0.105, 0, -0.055), (0.125, 0, -0.004)], 0.0050, "steel_dark", segs=6, smooth_path=3)
    a.lathe([(0.0, 0.0), (0.056, 0.0), (0.078, 0.090), (0.085, 0.091), (0.087, 0.122), (0.079, 0.123), (0.074, 0.104)], (0.190, 0, -0.440), "terracotta", segs=20)
    a.lathe([(0.075, 0.0), (0.040, 0.010), (0.0, 0.014)], (0.190, 0, -0.340), "soil", segs=12)
    for k in range(3):
        q = 2 * PI * k / 3 + 0.4
        a.tube([(0.200, 0, 0.004), (0.190 + 0.020 * math.cos(q), 0.020 * math.sin(q), -0.110), (0.190 + 0.090 * math.cos(q), 0.090 * math.sin(q), -0.325), (0.190 + 0.080 * math.cos(q), 0.080 * math.sin(q), -0.375), (0.190 + 0.030 * math.cos(q), 0.030 * math.sin(q), -0.450), (0.190, 0, -0.475)], 0.0035, "rope", segs=4)
    a.tube([(0.190, 0, -0.470), (0.190, 0, -0.545)], 0.008, "rope", segs=5)
    a.sphere(0.012, (0.190, 0, -0.473), "rope", u=8, v=5)
    a.sphere(0.011, (0.196, 0, -0.112), "rope", u=8, v=5)
    t = bmesh.new()
    for s in range(8):
        q = s * 2 * PI / 9 + 0.2
        c, d = Vector((0.190, 0, -0.330)), Vector((math.cos(q), math.sin(q), 0))
        L2 = 0.12 + 0.30 * abs(math.sin(s * 2.3))
        if c.x + d.x * 0.115 < 0.035:
            d.x *= 0.5
        pts = [c + d * 0.030, c + d * 0.075 + Vector((0, 0, 0.045)), c + d * 0.108 + Vector((0, 0, -0.02)), c + d * 0.118 + Vector((0, 0, -0.02 - L2 * 0.5)), c + d * 0.108 + Vector((0, 0.01, -0.02 - L2))]
        a.tube(pts, 0.0020, "leaf", segs=3)
        for k in range(8):
            f = (k + 0.6) / 8 * 4
            i = min(3, int(f))
            b0 = pts[i].lerp(pts[i + 1], f - i)
            g = q + (1.1 if k % 2 else -1.1)
            leaf(t, b0, Vector((math.cos(g), math.sin(g), -0.35)), 0.052 - 0.010 * f / 4, 0.42)
    held(a, t, "leaf")
    a.thing("crateshelf")                                                     # a fruit crate nailed to the wall; z = 0 its top
    a.density = 0.9
    D, Wd, H = 0.20, 0.56, 0.30
    for z in (-0.007, -H + 0.007):
        for i in range(2):
            a.box((D / 2 - 0.004, Wd, 0.013), (0.052 + i * D / 2, 0, z), WP, bevel=0.002, warp=0.001, cuts=1)
    for y in (-1, 1):
        a.box((D, 0.014, H - 0.028), (D / 2 + 0.002, y * (Wd / 2 - 0.007), -H / 2), WP, bevel=0.002)
    a.box((D - 0.01, 0.012, H - 0.028), (D / 2 + 0.002, 0.060, -H / 2), WP, bevel=0.002)
    for i in range(3):
        a.box((0.008, Wd - 0.028, 0.078), (0.005, 0, -0.055 - i * 0.094), W, bevel=0.0)
    a.box((0.010, Wd - 0.004, 0.036), (D + 0.004, 0, -H + 0.026), WP, bevel=0.002)
    for i, (n, y, q) in enumerate((("seed2", -0.205, 0.05), ("seed3", -0.120, -0.07), ("seed4", -0.040, 0.03))):
        M = T3(0.130 - 0.012 * i, y, -H + 0.074) @ RX(q) @ RY(-0.16)
        bx(a, M, (0.008, 0.080, 0.110), (0, 0, 0), "pages", bevel=0.001)
        decal(a, n, 0.080, 0.110, M @ T3(0.0046, 0, 0), 2.0)
    for i in range(3):
        z = -H + 0.0135 + 0.022 * i
        a.lathe([(0.034, 0.0), (0.046, 0.062), (0.051, 0.063), (0.052, 0.084), (0.046, 0.085), (0.042, 0.060)] + ([(0.0, 0.060)] if i == 2 else []), (0.105, 0.125, z), "terracotta", segs=16)
    M = T3(0.110, 0.222, -H + 0.030) @ RX(-0.20)                                     # little trowel
    tb(a, M, [(0, 0, 0.075), (0, 0, 0.165)], 0.0095, "paint_red", segs=8)
    tb(a, M, [(0, 0, 0.045), (0, 0, 0.080)], 0.0035, "steel", segs=5)
    a.loft([[tuple(M @ Vector((0.006 * (1 - (2 * k / 4 - 1) ** 2) * -1 + d, w * (2 * k / 4 - 1), z))) for k in range(5)] + [tuple(M @ Vector((0.006 * (1 - (2 * k / 4 - 1) ** 2) * -1 + d - 0.002, w * (2 * k / 4 - 1), z))) for k in range(4, -1, -1)] for z, w, d in ((-0.012, 0.004, 0.0), (0.005, 0.020, 0.0), (0.030, 0.024, 0.0), (0.052, 0.020, 0.0))], "steel")


# -- 5: the reader ---------------------------------------------------------------------------------------------------
def shelfbook(a, x, y, z, w, h, d, mat, lean=0.0):
    M = T3(x, y, z) @ RX(lean) @ T3(0, w / 2, h / 2)
    bx(a, M, (d, w, h), (0, 0, 0), mat, bevel=0.0)
    bx(a, M, (d - 0.010, w - 0.006, 0.002), (-0.006, 0, h / 2), "pages", bevel=0.0)
    for f in ((0.30, -0.30) if w > 0.024 else (0.24,)):
        bx(a, M, (0.001, w * 0.98, 0.006 if w > 0.03 else 0.004), (d / 2, 0, f * h), "brass_old", bevel=0.0)


def reader(a, tin, book):
    a.thing("worldmap")
    a.paper("worldmap", 0.92, curl=0.018, n=(5, 4), density=1.7)
    a.thing("liblist")
    a.paper("liblist", 0.27, curl=0.009, tape=2, n=(3, 3), density=1.9)
    a.thing("bookcase", 0.0)                                                  # planks on bricks; top at z = 0.56
    a.density = 0.8
    D, Wd = 0.23, 0.92
    z = 0.0
    tops = []
    for lv, n in enumerate((1, 3, 3)):
        for y in (-1, 1):
            for i in range(n):
                a.box((0.205, 0.098, 0.066), (rnd(a, -0.006, 0.006), y * (Wd / 2 - 0.080) + rnd(a, -0.006, 0.006), z + 0.034 + 0.068 * i), "brick", rot=(0, 0, rnd(a, -0.05, 0.05)), bevel=0.004)
        z += 0.068 * n
        a.box((D, Wd, 0.026), (0, 0, z + 0.013), W, bevel=0.004, warp=0.002, cuts=2)
        z += 0.026
        tops.append(z)
    cols = ("cloth_red", "cloth_blue", "cloth_brown", "cloth_green", "leather_brown", "sheet_blue", "cloth_red", "cork", "leather_black", "cloth_green", "cloth_blue", "cloth_brown")
    a.density = 1.0
    for lv in (0, 1):
        y, k = -0.325, lv * 5
        while y < 0.235:
            w, h = rnd(a, 0.020, 0.044), rnd(a, 0.135, 0.186)
            shelfbook(a, rnd(a, -0.008, 0.008) - 0.02, y, tops[lv], w, h, rnd(a, 0.115, 0.140), cols[k % 12])
            y += w + 0.0008
            k += 1
        shelfbook(a, -0.02, y + 0.030, tops[lv] + 0.003, 0.028, 0.165, 0.125, cols[k % 12], lean=0.20)
    a.thing("desk", 0.0)                                                      # top at z = 0.66
    a.density = 0.85
    D, Wd, H = 0.44, 0.76, 0.66
    for i in range(3):
        a.box((D / 3 - 0.003, Wd, 0.024), (-D / 3 + i * D / 3, 0, H - 0.012), W, bevel=0.004, warp=0.001, cuts=1)
    for x in (-1, 1):
        for y in (-1, 1):
            a.box((0.040, 0.040, H - 0.024), (x * (D / 2 - 0.040), y * (Wd / 2 - 0.045), (H - 0.024) / 2), W, bevel=0.004)
        a.box((0.016, Wd - 0.12, 0.085), (x * (D / 2 - 0.040), 0, H - 0.068), W, bevel=0.002)
    for y in (-1, 1):
        a.box((D - 0.11, 0.016, 0.085), (0, y * (Wd / 2 - 0.045), H - 0.068), W, bevel=0.002)
        a.box((D - 0.11, 0.020, 0.034), (0, y * (Wd / 2 - 0.045), 0.13), W, bevel=0.002)
    a.box((0.022, Wd - 0.10, 0.034), (0, 0, 0.13), W, bevel=0.002)
    a.box((0.014, 0.34, 0.064), (D / 2 - 0.026, 0.02, H - 0.066), "wood_red", bevel=0.004)
    a.sphere(0.013, (D / 2 - 0.008, 0.02, H - 0.066), "brass_old", u=10, v=6)
    a.thing("chair", 0.0)
    a.density = 0.85
    a.box((0.36, 0.37, 0.024), (0, 0, 0.42), "wood_red", bevel=0.007, segs=2)
    for x in (-1, 1):
        for y in (-1, 1):
            if x > 0:
                a.box((0.032, 0.032, 0.41), (0.150, y * 0.155, 0.205), "wood_red", rot=(0, 0.02, 0), bevel=0.004)
            else:
                a.box((0.032, 0.032, 0.86), (-0.170, y * 0.155, 0.43), "wood_red", rot=(0, -0.05, 0), bevel=0.004)
        a.box((0.018, 0.29, 0.026), (x * 0.155, 0, 0.20 + 0.03 * x), "wood_red", bevel=0.002)
    for y in (-1, 1):
        a.box((0.30, 0.018, 0.026), (-0.005, y * 0.155, 0.16), "wood_red", bevel=0.002)
    for z, h in ((0.80, 0.070), (0.655, 0.045)):
        a.box((0.018, 0.30, h), (-0.170 - (z - 0.43) * 0.05, 0, z), "wood_red", bevel=0.005)
    a.box((0.30, 0.31, 0.026), (0.005, 0, 0.444), "cloth_green", bevel=0.011, segs=2)

    a.thing("typewriter")                                                     # the keys at +x
    K = "lacquer_black"
    side = [(0.165, 0.012), (0.168, 0.030), (0.150, 0.045), (0.060, 0.080), (0.040, 0.118), (-0.060, 0.125), (-0.140, 0.112), (-0.150, 0.080), (-0.150, 0.012)]
    a.loft([[(x * k, y, 0.012 + (z - 0.012) * k2) for x, z in side] for y, k, k2 in ((-0.152, 0.985, 0.94), (-0.145, 1.0, 1.0), (-0.128, 1.0, 1.0))], K, smooth=False)
    a.loft([[(x * k, y, 0.012 + (z - 0.012) * k2) for x, z in side] for y, k, k2 in ((0.128, 1.0, 1.0), (0.145, 1.0, 1.0), (0.152, 0.985, 0.94))], K, smooth=False)
    a.box((0.315, 0.27, 0.018), (0.005, 0, 0.021), K, bevel=0.002)
    a.box((0.020, 0.27, 0.030), (0.158, 0, 0.028), K, bevel=0.004)
    a.box((0.115, 0.27, 0.075), (-0.092, 0, 0.070), K, bevel=0.006)
    a.box((0.012, 0.262, 0.052), (0.048, 0, 0.092), K, rot=(0, -0.35, 0), bevel=0.003)
    for x, y in ((0.14, 0.13), (0.14, -0.13), (-0.13, 0.13), (-0.13, -0.13)):
        a.cyl(0.013, 0.014, (x, y, 0.006), "rubber", segs=8)
    for j in range(4):                                                         # keys
        for i in range(10):
            x, y, z = 0.143 - 0.024 * j, -0.108 + 0.0235 * i + 0.006 * (j % 2), 0.047 + 0.0125 * j
            a.lathe([(0.0088, -0.003), (0.0098, 0.0), (0.0088, 0.0032), (0.0, 0.0022)], (x, y, z), "keycap" if (i, j) != (0, 0) else "string_red", rot=(0, 0.18, 0), segs=8)
            a.tube([(x, y, z - 0.002), (x - 0.010, y, z - 0.022)], 0.0016, "steel", segs=3)
    a.box((0.014, 0.150, 0.007), (0.166, 0, 0.041), "keycap", bevel=0.002)
    for i in range(17):                                                        # the type bars, a fan
        q = -1.15 + 2.3 * i / 16
        a.tube([(0.040, 0.030 * math.sin(q), 0.092), (0.012, 0.092 * math.sin(q), 0.126 + 0.004 * math.cos(q))], 0.0016, "steel", segs=3)
    a.box((0.070, 0.235, 0.004), (0.012, 0, 0.1165), "steel_dark", bevel=0.001)
    for y in (-0.085, 0.085):                                                   # ribbon spools
        a.lathe([(0.0, 0.0), (0.030, 0.0), (0.030, 0.004), (0.012, 0.006), (0.012, 0.014), (0.030, 0.016), (0.030, 0.019), (0.0, 0.020)], (-0.010, y * 1.25, 0.122), "steel", segs=14)
    cy(a, T3(-0.075, 0, 0.158), 0.0215, 0.315, (0, 0, 0), "rubber", "Y", segs=16)
    for s in (-1, 1):
        cy(a, T3(-0.075, s * 0.170, 0.158), 0.0225, 0.020, (0, 0, 0), K, "Y", segs=14, bevel=0.003)
        a.box((0.055, 0.006, 0.052), (-0.080, s * 0.148, 0.150), K, bevel=0.003)
    a.box((0.012, 0.330, 0.010), (-0.108, 0, 0.140), "steel", bevel=0.002)
    a.tube([(-0.070, -0.165, 0.168), (-0.030, -0.190, 0.176), (0.010, -0.205, 0.178), (0.030, -0.206, 0.180)], 0.0040, "steel", segs=6, smooth_path=2)
    a.tube([(-0.050, -0.135, 0.186), (-0.050, 0.135, 0.186)], 0.0030, "steel", segs=5)
    for y in (-0.06, 0.05):
        cy(a, T3(-0.051, y, 0.186), 0.0055, 0.022, (0, 0, 0), "rubber", "Y", segs=8)
    def sheet(u, v, w, h):                                                       # round the roller and up
        s = v * h
        if s < 0.045:
            q = -0.75 + s / 0.0225
            return (-0.075 + 0.0232 * math.cos(q), (u - 0.5) * w, 0.158 + 0.0232 * math.sin(q))
        s -= 0.045
        return (-0.0685 - 0.10 * s - 0.30 * s * s * 3, (u - 0.5) * w, 0.1805 + s * 0.96)
    a.paper("typed", 0.200, (0, 0, 0), tape=False, n=(1, 9), density=2.0, bend=sheet)
    t = bmesh.new()                                                              # and its back
    V = [[t.verts.new(Vector(sheet(u, v / 9, 0.2, 0.2 * 440 / 330)) + Vector((-0.0009, 0, 0))) for u in (0, 1)] for v in range(3, 10)]
    for A, B in zip(V, V[1:]):
        t.faces.new((A[1], A[0], B[0], B[1])).smooth = True
    held(a, t, "pages")

    a.thing("globe")
    r, C = 0.125, Vector((0, 0, 0.235))
    a.lathe([(0.0, 0.0), (0.082, 0.0), (0.085, 0.006), (0.080, 0.016), (0.040, 0.026), (0.018, 0.040), (0.012, 0.058), (0.016, 0.066), (0.016, 0.074), (0.0, 0.076)], (0, 0, 0), "wood_red", segs=22)
    tilt = Matrix.Translation(C) @ RX(-0.41)
    t, uv = bmesh.new(), {}
    nu, nv = 24, 12
    G = [[t.verts.new((r * math.sin(PI * j / nv) * math.cos(2 * PI * i / nu), r * math.sin(PI * j / nv) * math.sin(2 * PI * i / nu), -r * math.cos(PI * j / nv))) for i in range(nu + 1)] for j in range(nv + 1)]
    for j, row in enumerate(G):
        for i, v in enumerate(row):
            uv[v] = tuv("globe", (i / nu + 0.0), j / nv)
    for j in range(nv):
        for i in range(nu):
            f = [G[j][i], G[j][i + 1], G[j + 1][i + 1], G[j + 1][i]]
            t.faces.new(f[1:] if j == 0 else f[:3] if j == nv - 1 else f).smooth = True
    for v in [v for v in t.verts if not v.link_faces]:
        uv.pop(v)
        t.verts.remove(v)
    bmesh.ops.rotate(t, verts=t.verts, cent=(0, 0, 0), matrix=Matrix.Rotation(2.6, 3, "Z"))
    t.normal_update()
    old, a.density = a.density, 1.3
    kit.HOLD = True
    a.add(t, "prints", tilt.to_translation(), rot(tilt), iuv=lambda v: uv[v])
    kit.HOLD = False
    a.density = old
    tb(a, Matrix.Translation(C), [(0.004 * 0, (r + 0.014) * math.cos(q), (r + 0.014) * math.sin(q)) for q in [math.radians(-113 - 0 + 222 * k / 16 + 0) for k in range(17)]], 0.0048, "brass_old", segs=6)
    for s in (-1, 1):
        cy(a, tilt, 0.005, 0.034, (0, 0, s * (r + 0.004)), "brass_old", "Z", segs=8)
    a.tube([(0, 0, 0.070), (0, -0.012, 0.085), (0, -0.054, 0.108)], 0.0060, "brass_old", segs=6)

    a.thing("oillamp")
    a.lathe([(0.0, 0.0), (0.056, 0.0), (0.058, 0.005), (0.050, 0.012), (0.030, 0.020), (0.024, 0.030), (0.034, 0.042), (0.056, 0.058), (0.060, 0.074), (0.050, 0.092), (0.030, 0.100), (0.022, 0.104)], (0, 0, 0), "gold_tin", segs=22)
    a.lathe([(0.020, 0.102), (0.027, 0.105), (0.027, 0.120), (0.034, 0.124), (0.036, 0.134), (0.032, 0.138), (0.0, 0.138)], (0, 0, 0), "brass_old", segs=18)
    for k in range(8):
        q = 2 * PI * k / 8
        a.tube([(0.034 * math.cos(q), 0.034 * math.sin(q), 0.130), (0.036 * math.cos(q), 0.036 * math.sin(q), 0.150)], 0.0020, "brass_old", segs=3)
    a.lathe([(0.030, 0.137), (0.031, 0.150), (0.042, 0.178), (0.043, 0.196), (0.030, 0.232), (0.024, 0.262), (0.025, 0.292), (0.022, 0.292), (0.021, 0.262), (0.027, 0.232)], (0, 0, 0), "milk_glass", segs=20)
    cy(a, T3(0.034, 0, 0.112), 0.0025, 0.030, (0, 0, 0), "brass_old", "X", segs=5)
    cy(a, T3(0.050, 0, 0.112), 0.0095, 0.004, (0, 0, 0), "brass_old", "X", segs=10)
    a.tube([(-0.052, 0, 0.086), (-0.088, 0, 0.090), (-0.094, 0, 0.060), (-0.058, 0, 0.056)], 0.0042, "gold_tin", segs=6, smooth_path=3)


# -- 6: the tea house ------------------------------------------------------------------------------------------------
def teahouse(a, tin, book):
    a.thing("chalk")
    decal(a, "chalk", 0.31, 0.4185, T3(0.0125, 0, 0), 1.8)
    a.box((0.010, 0.315, 0.424), (0.006, 0, 0), WD, bevel=0.0)
    for s in (-1, 1):
        a.box((0.022, 0.030, 0.480), (0.011, s * 0.169, 0), WP, bevel=0.004)
        a.box((0.022, 0.310, 0.030), (0.011, 0, s * 0.224), WP, bevel=0.004)
    a.box((0.045, 0.200, 0.010), (0.026, 0, -0.236), WP, bevel=0.002)
    cy(a, T3(0.034, 0.035, -0.225), 0.0055, 0.050, (0, 0, 0), "cotton", "Y", segs=7)
    a.tube([(0.030, -0.060, -0.230), (0.050, -0.070, -0.262), (0.046, -0.072, -0.330)], 0.0025, "rope", segs=4)
    a.box((0.026, 0.040, 0.046), (0.046, -0.072, -0.350), "leather_red", bevel=0.008, segs=2)
    a.thing("bench", 0.0)                                                     # top at z = 0.42
    a.density = 0.8
    D, Wd, H = 0.44, 1.10, 0.42
    for i in range(3):
        a.box((D / 3 - 0.004, Wd, 0.030), (-D / 3 + i * D / 3, 0, H - 0.015), W, bevel=0.005, warp=0.002, cuts=2)
    for y in (-0.42, 0.42):
        a.box((D - 0.05, 0.034, H - 0.03), (0, y, (H - 0.03) / 2), W, bevel=0.004)
        a.box((D - 0.02, 0.050, 0.040), (0, y, H - 0.050), W, bevel=0.003)
    a.box((0.034, 0.84, 0.060), (0, 0, 0.17), W, bevel=0.004)
    for y in (-0.42, 0.42):
        for i in range(3):
            a.bolt((-D / 3 + i * D / 3, y, H + 0.0005), "steel_rusty", r=0.0065)
    a.thing("gammon")                                                         # x to the player, open
    S = 0.44
    a.box((S, S, 0.012), (0, 0, 0.006), "wood_red", bevel=0.002)
    for s in (-1, 1):
        a.box((0.016, S, 0.036), (s * (S / 2 - 0.008), 0, 0.022), "wood_red", bevel=0.003)
        for y in (-S / 2 + 0.008, 0.0085, -0.0085, S / 2 - 0.008):
            if s > 0:
                a.box((S - 0.032, 0.0145, 0.036), (0, y, 0.022), "wood_red", bevel=0.002)
        cy(a, T3(s * 0.14, 0, 0.041), 0.0042, 0.040, (0, 0, 0), "brass_old", "X", segs=6)
    k = S / 900
    a.face_dir = Vector((0, 0, 1))
    flat = lambda u, v, w, h: ((u - 0.5) * w, (v - 0.5) * h, 0.0)
    a.paper("gammon", S, (0, 0, 0.0128), rot=RZ(PI / 2), tape=False, n=(1, 1), density=1.35, bend=flat)
    a.face_dir = Vector((1, 0, 0))

    def man(px, py, m, lv=0):                                                    # tile pixels -> board
        y, x = (px - 450) * k, -(450 - py) * k
        a.lathe([(0.0145, 0.0), (0.0155, 0.002), (0.0155, 0.006), (0.0140, 0.008), (0.009, 0.0068), (0.0, 0.0068)], (x, y, 0.0132 + 0.0082 * lv), "chess_black" if m else "chess_white", rot=(0, 0, px), segs=9)
    pt = lambda i, top, j: ((30 if i < 6 else 465) + ((i % 6) + 0.5) * 67.5, (64 + 66 * j) if top else (836 - 66 * j))
    for i, top, n, m in ((0, 1, 5, 0), (4, 1, 3, 1), (6, 1, 2, 1), (7, 1, 4, 1), (11, 1, 2, 0), (0, 0, 4, 1), (4, 0, 3, 0), (6, 0, 4, 0), (8, 0, 1, 0), (11, 0, 2, 1)):
        for j in range(n):
            man(*pt(i, top, j), m)
    for x, y, q, face in ((0.005, 0.145, 0.4, ((-1, -1), (1, 1), (0, 0))), (0.045, 0.092, 1.1, ((-1, -1), (1, 1), (1, -1), (-1, 1), (0, 0), ))):
        M = T3(x, y, 0.0128 + 0.0075) @ RZ(q)
        bx(a, M, (0.015, 0.015, 0.015), (0, 0, 0), "bone", bevel=0.002)
        for f in (0, 1, 2):
            N = M @ (Matrix.Identity(4), RY(PI / 2), RX(PI / 2))[f]
            for u, v in (face if f == 0 else ((-1, 1), (1, -1)) if f == 1 else ((0, 0),)):
                for s in ((1,) if f == 0 else (1, -1)):
                    bx(a, N, (0.0026, 0.0026, 0.0006), (u * 0.0042, v * 0.0042, s * 0.0076), "leather_black", bevel=0.0)
    a.thing("dartboard")
    a.box((0.014, 0.50, 0.50), (0.008, 0, 0), W, bevel=0.004, warp=0.001)
    for z in (-0.17, 0.17):
        a.box((0.010, 0.44, 0.040), (0.004, 0, z), W, bevel=0.0)
    a.cyl(0.212, 0.026, (0.028, 0, 0), "rubber", rot=(0, PI / 2, 0), segs=36)
    disc(a, "dart", 0.208, T3(0.0415, 0, 0), segs=36, density=1.7)
    a.tube([(0.042, 0.213 * math.cos(2 * PI * k / 36), 0.213 * math.sin(2 * PI * k / 36)) for k in range(36)], 0.0035, "steel", segs=4, closed=True)
    for y, z, qy, qz, m in ((0.012, 0.018, 0.10, 0.05, "string_red"), (-0.060, 0.075, -0.05, 0.14, "oil_blue"), (0.105, -0.130, 0.18, -0.10, "string_red")):
        M = T3(0.036, y, z) @ RY(-qy) @ RZ(qz)
        cy(a, M, 0.0014, 0.030, (0.014, 0, 0), "steel", "X", segs=4)
        a.lathe([(0.0015, 0.028), (0.0050, 0.036), (0.0055, 0.070), (0.0030, 0.080)], M.to_translation(), "brass_old", rot=rot(M @ RY(PI / 2)), segs=8)
        cy(a, M, 0.0024, 0.060, (0.108, 0, 0), "steel_dark", "X", segs=5)
        for q in (0.4, 0.4 + PI / 2):
            bx(a, M @ RX(q), (0.034, 0.030, 0.0012), (0.126, 0, 0), m, bevel=0.0)
    a.thing("wallclock")
    WC = "wood_red"
    a.box((0.012, 0.270, 0.60), (0.006, 0, -0.02), WC, bevel=0.0)
    for s in (-1, 1):
        a.box((0.090, 0.022, 0.60), (0.050, s * 0.124, -0.02), WC, bevel=0.004)
        a.lathe([(0.0, -0.30), (0.010, -0.295), (0.013, -0.27), (0.008, -0.25), (0.011, -0.20), (0.011, -0.04), (0.008, 0.0), (0.013, 0.02), (0.009, 0.04), (0.0, 0.045)], (0.100, s * 0.118, -0.01), WC, segs=9)
    a.box((0.110, 0.320, 0.024), (0.055, 0, 0.288), WC, bevel=0.007, segs=2)
    a.box((0.110, 0.310, 0.030), (0.055, 0, -0.330), WC, bevel=0.008, segs=2)
    a.box((0.075, 0.200, 0.022), (0.040, 0, -0.354), WC, bevel=0.008, segs=2)
    ped = [(-0.140, 0.0), (0.140, 0.0), (0.120, 0.022), (0.060, 0.034), (0.036, 0.062), (0.0, 0.076), (-0.036, 0.062), (-0.060, 0.034), (-0.120, 0.022)]
    a.loft([[(x, y, 0.300 + z) for y, z in ped] for x in (0.060, 0.090)], WC, smooth=False)
    a.sphere(0.013, (0.075, 0, 0.386), "brass_old", u=10, v=6)
    a.box((0.012, 0.228, 0.245), (0.074, 0, 0.158), WC, bevel=0.002)
    disc(a, "wclock", 0.098, T3(0.0815, 0, 0.158), segs=28, density=2.0)
    M = T3(0.080, 0, 0.158) @ RY(PI / 2)
    a.lathe([(0.096, 0.0), (0.108, 0.0), (0.109, 0.008), (0.102, 0.013), (0.096, 0.004)], M.to_translation(), "brass_old", rot=rot(M), segs=28)
    for q, l, w in ((2.2, 0.052, 0.0070), (-0.52, 0.078, 0.0050)):
        N = T3(0.0850 + 0.0015 * (w < 0.006), 0, 0.158) @ RX(-q)
        bx(a, N, (0.0014, w, l), (0, 0, l * 0.36), "leather_black", bevel=0.0)
        bx(a, N, (0.0014, w * 1.9, w * 1.9), (0, 0, l * 0.62), "leather_black", bevel=0.0, r=RX(PI / 4))
    cy(a, T3(0.087, 0, 0.158), 0.006, 0.006, (0, 0, 0), "brass_old", "X", segs=10)
    a.box((0.012, 0.228, 0.016), (0.080, 0, 0.028), WC, bevel=0.003)
    a.box((0.002, 0.226, 0.335), (0.014, 0, -0.145), "wood_dark", bevel=0.0)
    N = T3(0.050, 0, 0.040) @ RX(0.13)
    bx(a, N, (0.003, 0.009, 0.25), (0, 0, -0.125), "brass_old", bevel=0.001)
    a.lathe([(0.0, -0.008), (0.040, -0.006), (0.044, 0.0), (0.036, 0.007), (0.012, 0.010), (0.0, 0.010)], N @ Vector((0, 0, -0.262)), "gold_tin", rot=rot(N @ RY(PI / 2)), segs=22)
    a.thing("wstool", 0.0)
    H = 0.30
    for x in (-1, 1):
        for y in (-1, 1):
            a.lathe([(0.0, 0.0), (0.015, 0.0), (0.017, 0.02), (0.015, 0.05), (0.019, 0.10), (0.019, H - 0.02), (0.015, H + 0.012), (0.0, H + 0.016)], (x * 0.140, y * 0.140, 0), "wood_pale", segs=9)
    for s in (-1, 1):
        for z, r in ((0.115, 0.010), (H - 0.045, 0.013)):
            cy(a, T3(s * 0.140, 0, z), r, 0.27, (0, 0, 0), "wood_pale", "Y", segs=7)
            cy(a, T3(0, s * 0.140, z + 0.012), r, 0.27, (0, 0, 0), "wood_pale", "X", segs=7)
    for i in range(12):                                                           # woven seat
        p = -0.115 + 0.0209 * i
        hi = 0.004 if i % 2 else -0.004
        for k in range(2):
            pts = [(-0.147, p, H - 0.040), (-0.140, p, H - 0.022), (-0.07, p, H - 0.024 + hi), (0.0, p, H - 0.028 - hi), (0.07, p, H - 0.024 + hi), (0.140, p, H - 0.022), (0.147, p, H - 0.040)]
            a.tube([(y, x, z + 0.006) if k else (x, y, z) for x, y, z in pts], 0.0098, "straw" if (i // 3) % 2 == 0 or k == 0 else "leather_red", segs=4)
    a.thing("kilim", 0.0)
    WK, HK = 1.25, 0.78
    a.face_dir = Vector((0, 0, 1))
    wave = lambda x, y: 0.0065 + 0.0035 * noise.noise(Vector((x * 3, y * 3, 1))) + 0.016 * max(0.0, x / WK * 2 - 0.72) ** 2 * max(0.0, y / HK * 2 - 0.2) * 6
    a.paper("kilim", WK, (0, 0, 0), rot=RZ(PI / 2), tape=False, n=(12, 8), density=1.0, bend=lambda u, v, w, h: ((u - 0.5) * w, (v - 0.5) * h, wave((u - 0.5) * w, (v - 0.5) * h)))
    a.face_dir = Vector((1, 0, 0))
    t = bmesh.new()                                                              # its edge
    rim = [((i / 12 - 0.5) * WK, -HK / 2) for i in range(13)] + [(WK / 2, (j / 8 - 0.5) * HK) for j in range(1, 9)] + [((0.5 - i / 12) * WK, HK / 2) for i in range(1, 13)] + [(-WK / 2, (0.5 - j / 8) * HK) for j in range(1, 8)]
    A = [t.verts.new((-y, x, wave(x, y))) for x, y in rim]
    B = [t.verts.new((-y * 1.004, x * 1.003, 0.0)) for x, y in rim]
    for i in range(len(rim)):
        t.faces.new((B[i - 1], B[i], A[i], A[i - 1]))
    held(a, t, "leather_red")
    for s in (-1, 1):
        for i in range(26):
            y = -HK / 2 + HK * (i + 0.5) / 26
            l = rnd(a, 0.045, 0.070)
            a.box((0.006, l, 0.003), (y + rnd(a, -0.003, 0.003), s * (WK / 2 + l / 2 - 0.003), 0.0035), "cotton", rot=(0, 0, rnd(a, -0.25, 0.25)), bevel=0.0)


# -- 7: the planner --------------------------------------------------------------------------------------------------
def planner(a, tin, book):
    a.thing("plotboard")                                                      # photos and notes with red string, 0.98 x 0.66
    WB, HB = 0.98, 0.66
    a.box((0.012, WB, HB), (0.008, 0, 0), "cork", bevel=0.0)
    for s in (-1, 1):
        a.box((0.024, 0.032, HB + 0.032), (0.013, s * WB / 2, 0), WD, bevel=0.004)
        a.box((0.024, WB - 0.030, 0.032), (0.013, 0, s * HB / 2), WD, bevel=0.004)
    X = 0.0145
    items = (("photo1", 0.118, -0.385, 0.200, 0.05), ("photo2", 0.118, 0.385, 0.215, -0.07), ("photo3", 0.118, -0.375, -0.170, -0.06), ("photo4", 0.118, 0.390, -0.185, 0.05),
             ("blueplan", 0.270, 0.0, 0.020, 0.02), ("clip", 0.165, 0.215, -0.170, 0.05), ("note1", 0.092, -0.195, 0.235, -0.08), ("note2", 0.092, 0.190, 0.225, 0.07), ("note3", 0.092, -0.205, -0.075, 0.10), ("note4", 0.092, -0.060, -0.235, -0.05))
    pin = {}
    for i, (n, w, y, z, q) in enumerate(items):
        h = a.paper(n, w, (X + 0.0008 * (i % 3), y, z), rot=(q, 0, 0), curl=0.009, tape=False, n=(2, 2), density=2.0)
        p = Vector((X + 0.007, y - math.sin(q) * (h / 2 - 0.012), z + math.cos(q) * (h / 2 - 0.012)))
        pin[n] = p + Vector((0.007, 0, 0))
        a.lathe([(0.0015, -0.006), (0.0015, 0.004), (0.0060, 0.006), (0.0048, 0.014), (0.0068, 0.018), (0.0, 0.020)], p - Vector((0.002, 0, 0)), ("string_red", "oil_blue", "oil_yellow")[i % 3], rot=(0, PI / 2, 0), segs=8)
    for p, q in (("photo1", "note1"), ("note1", "blueplan"), ("photo2", "note2"), ("note2", "blueplan"), ("photo3", "note3"), ("note3", "blueplan"), ("blueplan", "clip"), ("clip", "photo4"), ("note4", "photo3"), ("note4", "clip")):
        A, B = pin[p], pin[q]
        m = (A + B) / 2 + Vector((0.003, 0, -0.012 * (A - B).length / 0.3))
        a.tube([A, m, B], 0.0019, "string_red", segs=4, smooth_path=2)
    a.thing("suitcase", 0.0)                                                  # lies flat, handle at +x; top at z = 0.18
    D, Wd, H = 0.40, 0.62, 0.18
    L = "leather_brown"
    a.box((D, Wd, 0.112), (0, 0, 0.058), L, bevel=0.014, segs=2)
    a.box((D, Wd, 0.062), (0, 0, 0.1485), L, bevel=0.014, segs=2)
    a.box((D + 0.004, Wd + 0.004, 0.006), (0, 0, 0.1155), "brass_old", bevel=0.001)
    for y in (-0.185, 0.185):
        a.box((D + 0.010, 0.036, H + 0.006), (0, y, 0.0905), "leather_black", bevel=0.010, segs=1)
        a.box((0.007, 0.052, 0.040), (D / 2 + 0.007, y, 0.112), "brass_old", bevel=0.002)
        a.box((0.005, 0.030, 0.020), (D / 2 + 0.0105, y, 0.112), "leather_black", bevel=0.0)
    for x in (-1, 1):
        for y in (-1, 1):
            for z in (0.026, H - 0.026):
                a.box((0.060, 0.060, 0.056), (x * (D / 2 - 0.027), y * (Wd / 2 - 0.027), z), "leather_black", bevel=0.016, segs=1)
    a.tube([(D / 2, -0.066, 0.085), (D / 2 + 0.026, -0.062, 0.084), (D / 2 + 0.038, -0.035, 0.083), (D / 2 + 0.038, 0.035, 0.083), (D / 2 + 0.026, 0.062, 0.084), (D / 2, 0.066, 0.085)], 0.0095, "leather_black", segs=7, smooth_path=2)
    for s in (-1, 1):
        a.box((0.008, 0.026, 0.030), (D / 2 + 0.003, s * 0.066, 0.085), "brass_old", bevel=0.002)
    TOP = lambda x, y, q: T3(x, y, H + 0.0004) @ RZ(q) @ RY(-PI / 2)
    decal(a, "stk1", 0.120, 0.084, TOP(0.120, -0.245, 0.0 + 0.2), 1.9)
    decal(a, "stk2", 0.120, 0.084, TOP(0.105, 0.252, -0.25), 1.9)
    decal(a, "stk3", 0.105, 0.0735, T3(D / 2 + 0.0006, 0.118 + 0.0, 0.052) @ RX(0.0), 1.9)
    a.thing("telescope", 0.0)                                                 # looks to -x, up through the window; eyepiece at +x
    H = 1.22
    P0 = Vector((0, 0, H))
    M = Matrix.Translation(P0 + Vector((0, 0, 0.066))) @ RY(-PI / 2 + 0.42)
    seg = ((-0.36, -0.06, 0.030, "tin"), (-0.10, 0.20, 0.038, "can_teal"), (0.16, 0.44, 0.047, "tin"))                 # along its own z, front at +z
    for z0, z1, r, m in seg:
        a.lathe([(r * 0.93, z0 + 0.004), (r, z0), (r, z0 + 0.006), (r * 0.975, z0 + 0.010), (r * 0.975, z1 - 0.010), (r, z1 - 0.006), (r, z1), (r * 0.90, z1), (r * 0.90, z1 - 0.030)], M.to_translation(), m, rot=rot(M), segs=18)
    for z, r in ((-0.085, 0.0355), (0.175, 0.0440), (0.02, 0.0392)):
        a.lathe([(r - 0.003, z - 0.030), (r, z - 0.027), (r + 0.0008, z), (r, z + 0.025), (r - 0.003, z + 0.028)], M.to_translation(), "tape", rot=rot(M), segs=18)
    for z, n, f in ((0.418, 0.0425, 1), (-0.345, 0.026, -1)):
        a.lathe([(n, z), (n * 0.6, z + 0.006 * f), (0.0, z + 0.008 * f)], M.to_translation(), "glassy", rot=rot(M), segs=16)
    a.lathe([(0.022, -0.40), (0.034, -0.400), (0.036, -0.385), (0.028, -0.362), (0.028, -0.350)], M.to_translation(), "rubber", rot=rot(M), segs=16)
    seg_, uv, t = 14, {}, bmesh.new()                                              # what is left of a label
    G = [[t.verts.new((0.0462 * math.cos(PI * (i / seg_) * 1.1 - 0.55 * PI + PI), 0.0462 * math.sin(PI * (i / seg_) * 1.1 - 0.55 * PI + PI), z)) for i in range(seg_ + 1)] for z in (0.215, 0.375)]
    for j, row in enumerate(G):
        for i, v in enumerate(row):
            uv[v] = tuv("label5", 0.1 + 0.8 * i / seg_, 0.98 * j + 0.01)
    for i in range(seg_):
        t.faces.new((G[0][i], G[0][i + 1], G[1][i + 1], G[1][i])).smooth = True
    a.density = 1.4
    a.add(t, "papers", M.to_translation(), rot(M), iuv=lambda v: uv[v])
    a.density = 1.0
    for q, m in ((0.5, WP), (0.5 + 2 * PI / 3, W), (0.5 + 4 * PI / 3, WP)):                    # broomsticks
        a.tube([(0.235 * math.cos(q), 0.235 * math.sin(q), 0.0), (0.03 * math.cos(q), 0.03 * math.sin(q), H - 0.08), (-0.022 * math.cos(q), -0.022 * math.sin(q), H + 0.055)], 0.0125, m, segs=8)
        a.lathe([(0.0, 0.0), (0.015, 0.0), (0.016, 0.03), (0.0125, 0.034)], (0.235 * math.cos(q), 0.235 * math.sin(q), 0.0), "rubber", segs=8)
    for i in range(5):
        z = H - 0.055 + 0.011 * i
        a.tube([((0.040 - 0.0015 * i) * math.cos(2 * PI * k / 12), (0.040 - 0.0015 * i) * math.sin(2 * PI * k / 12), z + 0.004 * math.sin(k)) for k in range(12)], 0.0058, "rope", segs=5, closed=True)
    a.tube([(0.03, 0.03, H - 0.01), (0.050, 0.02, H + 0.04), (0.030, 0.045, H + 0.095), (-0.02, 0.040, H + 0.118), (-0.045, 0.01, H + 0.09), (-0.045, -0.03, H + 0.03), (-0.02, -0.035, H - 0.02)], 0.0058, "rope", segs=5, smooth_path=2)
    a.tube([(0.20 * math.cos(0.5) * 0.62, 0.2 * math.sin(0.5) * 0.62, 0.46), (0.2 * math.cos(0.5 + 2.094) * 0.62, 0.2 * math.sin(0.5 + 2.094) * 0.62, 0.44), (0.2 * math.cos(0.5 + 4.189) * 0.62, 0.2 * math.sin(0.5 + 4.189) * 0.62, 0.45)], 0.0035, "rope", segs=4, closed=True)
    a.thing("sheetrope", 0.0)                                                 # comes from under the bed (-x) and lies in a heap in front of it
    P4 = [(-0.62, 0.30, 0.036), (-0.42, 0.24, 0.036), (-0.24, 0.10, 0.036), (-0.10, 0.18, 0.036), (0.06, 0.24, 0.036), (0.20, 0.14, 0.036), (0.21, -0.06, 0.036), (0.08, -0.20, 0.036), (-0.10, -0.19, 0.036), (-0.18, -0.04, 0.040), (-0.08, 0.11, 0.074), (0.08, 0.13, 0.096), (0.16, 0.0, 0.092), (0.06, -0.12, 0.090), (-0.07, -0.08, 0.100), (-0.04, 0.05, 0.130), (0.07, 0.045, 0.140), (0.13, -0.10, 0.118), (0.20, -0.24, 0.045), (0.28, -0.38, 0.034), (0.20, -0.50, 0.034)]
    for i in range(0, len(P4) - 1, 4):
        twisted(a, P4[i:i + 5], 0.034, "cotton" if (i // 4) % 2 == 0 else "sheet_blue")
    for i in range(4, len(P4) - 1, 4):
        c = Vector(P4[i])
        a.sphere(0.050, c + Vector((0, 0, 0.012)), "cotton" if (i // 4) % 2 else "sheet_blue", scale=(1, 0.95, 0.85), u=10, v=7)
        for s, q in ((1, 0.6), (-1, 2.6)):
            d = Vector((math.cos(q + i), math.sin(q + i), 0.28))
            a.loft([[tuple(c + Vector((0, 0, 0.02)) + d * l + Vector((-d.y, d.x, 0)) * w * math.cos(2 * PI * k / 6) + Vector((0, 0, 0.008 * math.sin(2 * PI * k / 6)))) for k in range(6)] for l, w in ((0.03, 0.012), (0.065, 0.026), (0.105, 0.040))], "cotton" if s > 0 else "sheet_blue")
    a.thing("spoonshelf")                                                     # a plank on two bent forks; z = 0 its top
    a.density = 0.9
    a.box((0.165, 0.52, 0.022), (0.090, 0, -0.011), "wood_red", bevel=0.004, warp=0.002, cuts=1)
    for y in (-0.17, 0.17):
        a.tube([(0.006, y, -0.180), (0.010, y, -0.120), (0.022, y, -0.070), (0.080, y, -0.034), (0.150, y, -0.026)], 0.0062, "steel", segs=7, smooth_path=3)
        a.box((0.006, 0.030, 0.060), (0.005, y, -0.190), "steel", bevel=0.002)
        for k in range(4):
            a.box((0.0040, 0.0045, 0.055), (0.005, y - 0.0125 + 0.0083 * k, -0.243), "steel", bevel=0.0)
        a.bolt((0.008, y, -0.180), "steel_rusty", normal=(1, 0, 0), r=0.006)
        a.tube([(0.150, y, -0.026), (0.176, y, -0.020), (0.180, y, 0.004)], 0.0052, "steel", segs=6, smooth_path=2)
    a.thing("dirtbag", 0.0)                                                   # where the wall went, spoon by spoon
    L = []
    for z, r, k in ((0.0, 0.120, 0), (0.025, 0.142, 0), (0.09, 0.148, 0), (0.17, 0.132, 0.003), (0.23, 0.112, 0.006), (0.262, 0.118, 0.008), (0.270, 0.112, 0.008), (0.246, 0.100, 0.006)):
        L.append([((r + k * math.sin(q * 6)) * (1 + 0.05 * math.sin(q * 2 + z * 9)) * math.cos(q), (r + k * math.sin(q * 6)) * math.sin(q), z) for q in [2 * PI * i / 20 for i in range(20)]])
    a.loft(L, "sack", cap1=False)
    a.lathe([(0.104, 0.236), (0.080, 0.262), (0.040, 0.292), (0.0, 0.300)], (0, 0, 0), "soil", segs=14)
    M = T3(0.035, 0.02, 0.275) @ RY(0.35) @ RX(-0.30)
    tb(a, M, [(0, 0, -0.03), (0.002, 0, 0.09), (0.006, 0, 0.150)], 0.0042, "steel", segs=6)
    a.sphere(0.020, M @ Vector((0.010, 0, 0.180)), "steel", scale=(0.35, 0.85, 1.35), rot=(0, 0, 0.0), u=10, v=7)
    for x, y, r in ((0.155, 0.06, 0.018), (0.170, -0.035, 0.012), (0.120, 0.135, 0.014), (0.19, 0.02, 0.009)):
        a.sphere(r, (x, y, r * 0.7), "concrete", scale=(1, 1.2, 0.8), rot=(0.4, 0.2, x * 40), u=6, v=4)


# -- 8: the painter --------------------------------------------------------------------------------------------------
def canvas(a, tile, w, h, M, th=0.020, back=False):
    """stretched canvas that faces +x in the frame M, middle at the origin"""
    bx(a, M, (th, w, h), (-th / 2, 0, 0), "cotton", bevel=0.0015)
    if tile:
        n = 3
        decal(a, tile, w - 0.004, h - 0.004, M @ T3(0.0007, 0, 0), 1.5)


def painter(a, tin, book):
    a.thing("model")
    a.paper("model", 0.30, curl=0.010, tape=3, n=(3, 3), density=1.9)
    a.thing("easel", 0.0)                                                     # the painting looks to +x
    a.density = 0.85
    lean = RY(-0.14)
    for s in (-1, 1):
        a.box((0.022, 0.038, 1.62), (0.055, s * 0.170, 0.80), WP, rot=rot(RX(s * 0.125) @ lean), bevel=0.003)
    F = T3(0.165, 0, 0.0) @ lean
    a.box((0.020, 0.036, 1.50), (-0.255, 0, 0.72), WP, rot=(0, 0.235, 0), bevel=0.003)
    bx(a, F, (0.020, 0.50, 0.040), (-0.014, 0, 0.46), WP)
    bx(a, F, (0.075, 0.66, 0.020), (0.022, 0, 0.70), WP)
    bx(a, F, (0.012, 0.66, 0.034), (0.060, 0, 0.707), WP)
    bx(a, F, (0.020, 0.30, 0.036), (-0.014, 0, 1.30), WP)
    bx(a, F, (0.050, 0.070, 0.036), (0.008, 0, 1.262), WP)
    a.bolt(F @ Vector((0.036, 0, 1.262)), "brass_old", normal=(1, 0, 0), r=0.010)
    canvas(a, "islandpaint", 0.70, 0.529, F @ T3(0.034, 0, 0.976))
    for y, c in ((-0.27, "oil_blue"), (-0.21, "oil_yellow"), (-0.165, "oil_red")):          # tubes and a brush on the ledge
        q = F @ T3(0.034, y, 0.7185) @ RZ(0.2 * y * 10)
        a.lathe([(0.0, -0.030), (0.0065, -0.028), (0.0085, 0.008), (0.0040, 0.016), (0.0045, 0.024), (0.0, 0.025)], q.to_translation(), c, rot=rot(q @ RX(PI / 2)), segs=7)
    tb(a, F, [(0.040, 0.02, 0.715), (0.040, 0.20, 0.715)], 0.0040, "paint_red", segs=6)
    for x, y, r, c in ((0.32, 0.10, 0.030, "oil_blue"), (0.38, 0.02, 0.014, "oil_blue"), (0.27, -0.16, 0.022, "oil_yellow"), (0.41, 0.17, 0.018, "oil_red"), (0.22, 0.22, 0.012, "oil_white"), (0.36, -0.09, 0.010, "oil_red")):
        a.lathe([(r, 0.0), (r * 0.8, 0.0015), (0.0, 0.0018)], (x, y, 0.0), c, rot=(0, 0, r * 99), segs=8)                # drops on the floor
    a.thing("canvases", 0.0)                                                  # lean on a wall at x = 0
    q = T3(0.150, -0.10, 0.0) @ RY(-0.20) @ T3(0, 0, 0.29)                                     # the back one shows its wood
    a.density = 0.7
    bx(a, q, (0.004, 0.62, 0.58), (-0.006, 0, 0), "cotton", bevel=0)
    a.density = 0.85
    for s in (-1, 1):
        bx(a, q, (0.020, 0.045, 0.58), (0.006, s * 0.2875, 0), WP)
        bx(a, q, (0.020, 0.53, 0.045), (0.006, 0, s * 0.2675), WP)
    bx(a, q, (0.016, 0.53, 0.040), (0.006, 0, 0), WP)
    a.density = 1.0
    canvas(a, "canvas1", 0.42, 0.533, T3(0.205, 0.05, 0.0) @ RZ(0.05) @ RY(-0.21) @ T3(0, 0, 0.267))
    canvas(a, "canvas2", 0.40, 0.311, T3(0.262, -0.235, 0.0) @ RZ(-0.10) @ RY(-0.30) @ T3(0, 0, 0.156))
    a.thing("stepstool", 0.0)                                                 # top at z = 0.50, step at 0.25
    a.density = 0.85
    for y in (-0.185, 0.185):
        a.box((0.055, 0.024, 0.50), (-0.105, y, 0.245), W, rot=(0, -0.10, 0), bevel=0.003)
        a.box((0.050, 0.024, 0.52), (0.095, y, 0.245), W, rot=(0, -0.36, 0), bevel=0.003)
        a.box((0.150, 0.020, 0.040), (0.045, y * 0.94, 0.215), W, bevel=0.002)
    a.box((0.220, 0.42, 0.026), (-0.075, 0, 0.487), W, bevel=0.004, warp=0.001, cuts=1)
    a.box((0.170, 0.40, 0.024), (0.135, 0, 0.238), W, bevel=0.004)
    a.box((0.018, 0.35, 0.040), (-0.115, 0, 0.12), W, bevel=0.002)
    for x, y, z, r, c in ((0.16, 0.10, 0.2503, 0.022, "oil_red"), (0.10, -0.12, 0.2503, 0.030, "oil_blue"), (0.18, -0.04, 0.2503, 0.012, "oil_white"), (0.0, 0.16, 0.5003, 0.016, "oil_yellow"), (-0.02, -0.17, 0.5003, 0.020, "oil_green")):
        a.lathe([(r, 0.0), (r * 0.8, 0.0012), (0.0, 0.0015)], (x, y, z), c, segs=9)
    for y, l, c in ((0.16, 0.09, "oil_yellow"), (-0.165, 0.13, "oil_green"), (0.03, 0.05, "oil_red")):         # ran over the edge
        a.box((0.004, 0.011, l), (0.0355, y, 0.500 - l / 2), c, bevel=0.0018)
        a.sphere(0.0075, (0.036, y, 0.500 - l), c, scale=(0.5, 1, 1.2), u=6, v=5)
    a.thing("paintjars")
    for x, y, c, h in ((-0.045, -0.125, "oil_red", 0.075), (0.040, -0.075, "oil_blue", 0.062), (-0.050, -0.028, "oil_yellow", 0.085), (0.045, 0.028, "oil_white", 0.055)):
        r = 0.033
        a.lathe([(0.0, 0.0), (r - 0.003, 0.0), (r, 0.004), (r, h - 0.012), (r - 0.004, h - 0.006), (r - 0.002, h), (r - 0.005, h), (r - 0.006, h - 0.016)], (x, y, 0), "glassy", segs=14)
        a.lathe([(r + 0.0006, 0.010), (r + 0.0010, h * 0.60 + 0.004), (r + 0.0004, h * 0.66)], (x, y, 0), c, segs=14)
        a.lathe([(r - 0.005, 0.0), (0.0, 0.002)], (x, y, h - 0.016), c, segs=12)
    tin(a, -0.015, 0.108, 0.0, 0.037, 0.105, None, lid=False)
    for i, (dx, dy, l, c) in enumerate(((0.020, 0.018, 0.205, "oil_blue"), (-0.022, 0.012, 0.225, "oil_red"), (0.004, -0.024, 0.190, "oil_white"), (-0.010, 0.026, 0.235, "oil_green"), (0.024, -0.010, 0.215, "oil_yellow"))):
        b0, tip = Vector((-0.015 - dx * 0.5, 0.108 - dy * 0.5, 0.012)), Vector((-0.015 + dx * 1.3, 0.108 + dy * 1.3, l))
        d = (tip - b0).normalized()
        a.tube([b0, tip], 0.0034, ("paint_red", WP, "paint_blue", WP, "paint_yellow")[i], segs=6)
        N = Matrix.Translation(tip) @ rot(Vector((0, 0, 1)).rotation_difference(d).to_matrix().to_4x4())
        a.lathe([(0.0036, -0.004), (0.0050, 0.002), (0.0050, 0.016)], N.to_translation(), "steel", rot=rot(N), segs=7)
        a.lathe([(0.0046, 0.016), (0.0068, 0.024), (0.0058, 0.036), (0.0, 0.050)], N.to_translation(), c, rot=rot(N), segs=7)
    a.thing("palette")                                                        # hangs by its thumb hole
    out = [(-0.150, -0.02), (-0.135, 0.055), (-0.080, 0.105), (0.0, 0.120), (0.085, 0.105), (0.145, 0.055), (0.160, -0.015), (0.130, -0.075), (0.070, -0.100), (0.020, -0.085), (-0.005, -0.055), (-0.045, -0.060), (-0.095, -0.080), (-0.135, -0.065)]
    N = T3(0.010, 0, -0.020) @ RX(0.15) @ RY(0.04)
    P5 = []
    c = len(out)
    for i in range(c):
        p0, p1, p2, p3 = (Vector(out[(i + k) % c]) for k in (-1, 0, 1, 2))
        for u in (0.0, 0.5):
            P5.append(0.5 * ((2 * p1) + (p2 - p0) * u + (2 * p0 - 5 * p1 + 4 * p2 - p3) * u * u + (3 * p1 - p0 - 3 * p2 + p3) * u ** 3))
    a.loft([[tuple(N @ Vector((x, p.x * k, p.y * k))) for p in P5] for x, k in ((0.0, 0.985), (0.002, 1.0), (0.006, 1.0), (0.008, 0.985))], "wood_pale", smooth=False)
    a.lathe([(0.013, 0.0), (0.016, 0.0008), (0.017, 0.0)], N @ Vector((0.0082, 0.0, 0.050)), "wood_dark", rot=rot(N @ RY(PI / 2)), segs=12)
    a.lathe([(0.0135, 0.0004), (0.0, 0.0004)], N @ Vector((0.0082, 0.0, 0.050)), "leather_black", rot=rot(N @ RY(PI / 2)), segs=12)
    nail(a, 0.0, 0.040, 0.006, 0.022, 0.004)
    for y, z, r, col in ((-0.112, 0.030, 0.019, "oil_red"), (-0.070, 0.072, 0.017, "oil_yellow"), (0.062, 0.078, 0.018, "oil_white"), (0.112, 0.040, 0.020, "oil_blue"), (0.124, -0.020, 0.017, "oil_green"), (0.085, -0.062, 0.014, "leather_black"), (0.045, -0.010, 0.026, "sea_putty"), (-0.090, -0.030, 0.021, "marigold")):
        a.lathe([(r, 0.0), (r * 0.85, 0.004), (r * 0.45, 0.007), (r * 0.2, 0.011), (0.0, 0.010)], N @ Vector((0.0078, y, z)), col, rot=rot(N @ RY(PI / 2) @ RZ(y * 50)), segs=9)
    a.thing("stilllife")
    w, h = 0.52, 0.4255
    decal(a, "stilllife", w, h, T3(0.012, 0, 0), 1.6)
    prof = [(0.0, 0.004), (0.004, 0.018), (0.012, 0.020), (0.020, 0.030), (0.034, 0.034), (0.046, 0.026), (0.052, 0.024), (0.056, 0.012), (0.056, 0.0)]
    loops = [[(x, s * (w / 2 - 0.004 + o), k * (h / 2 - 0.004 + o)) for s, k in ((-1, -1), (1, -1), (1, 1), (-1, 1))] for o, x in prof]
    a.loft(loops, "frame_gold", cap0=False, cap1=False, smooth=False)
    for s in (-1, 1):
        for k in (-1, 1):
            a.lathe([(0.030, 0.0), (0.030, 0.006), (0.020, 0.012), (0.012, 0.010), (0.0, 0.015)], (0.030, s * (w / 2 + 0.024), k * (h / 2 + 0.024)), "frame_gold", rot=(0, PI / 2, 0), segs=10)
    a.tube([(0.010, -0.16, h / 2 + 0.05), (0.012, 0.0, h / 2 + 0.115), (0.010, 0.16, h / 2 + 0.05)], 0.0025, "rope", segs=4)
    nail(a, 0.0, h / 2 + 0.113, 0.0, 0.028, 0.0045)
    a.thing("cage")                                                           # no bird, the door stands open; z = 0: the bracket
    a.box((0.012, 0.030, 0.150), (0.006, 0, -0.045), "steel_rusty", bevel=0.002)
    a.tube([(0.010, 0, 0.0), (0.200, 0, 0.0), (0.216, 0, 0.012), (0.206, 0, 0.026)], 0.0060, "steel_rusty", segs=6)
    a.tube([(0.010, 0, -0.105), (0.090, 0, -0.060), (0.130, 0, -0.004)], 0.0050, "steel_rusty", segs=6)
    C, R, z0 = (0.190, 0.0), 0.118, -0.430
    ring = lambda r, z, n=24: [(C[0] + r * math.cos(2 * PI * k / n), C[1] + r * math.sin(2 * PI * k / n), z) for k in range(n)]
    a.lathe([(0.0, 0.0), (R + 0.004, 0.0), (R + 0.007, 0.004), (R + 0.007, 0.028), (R + 0.002, 0.030), (R - 0.002, 0.010), (0.0, 0.010)], (C[0], C[1], z0 - 0.02), "can_teal", segs=24)
    n = 18
    for k in range(n):
        if k in (0, 1, 17):
            continue
        q = 2 * PI * k / n
        P6 = [(R, z0), (R, z0 + 0.20), (R * 0.90, z0 + 0.265), (R * 0.60, z0 + 0.318), (0.010, z0 + 0.345)]
        a.tube([(C[0] + r * math.cos(q), C[1] + r * math.sin(q), z) for r, z in P6], 0.0019, "brass_old", segs=3)
    for k in (0, 1, 17):                                                          # over the doorway
        q = 2 * PI * k / n
        a.tube([(C[0] + r * math.cos(q), C[1] + r * math.sin(q), z) for r, z in ((R, z0 + 0.170), (R, z0 + 0.20), (R * 0.90, z0 + 0.265), (R * 0.60, z0 + 0.318), (0.010, z0 + 0.345))], 0.0019, "brass_old", segs=3)
    for z, r in ((z0 + 0.095, R), (z0 + 0.170, R), (z0 + 0.200, R)):
        P7 = ring(r + 0.0015, z)
        if z < z0 + 0.1:
            a.tube(P7[2:23], 0.0023, "brass_old", segs=4)
        else:
            a.tube(P7, 0.0023, "brass_old", segs=4, closed=True)
    q = 2 * PI * 1.5 / n                                                          # the door
    H0 = Vector((C[0] + R * math.cos(q), C[1] + R * math.sin(q), z0 + 0.012))
    d = Vector((math.cos(1.0), math.sin(1.0), 0))
    F2 = [H0, H0 + d * 0.085, H0 + d * 0.085 + Vector((0, 0, 0.150)), H0 + Vector((0, 0, 0.150))]
    a.tube(F2, 0.0026, "brass_old", segs=4, closed=True)
    for f in (0.25, 0.5, 0.75):
        a.tube([H0 + d * 0.085 * f, H0 + d * 0.085 * f + Vector((0, 0, 0.150))], 0.0018, "brass_old", segs=3)
    a.lathe([(0.0, 0.0), (0.012, 0.002), (0.012, 0.012), (0.0, 0.018)], (C[0], C[1], z0 + 0.340), "brass_old", segs=10)
    a.tube([(C[0], C[1], z0 + 0.352), (C[0] + 0.004, C[1], -0.03), (C[0] + 0.014, C[1], 0.004)], 0.0030, "steel_rusty", segs=5)
    for y in (-0.034, 0.034):                                                     # swing
        a.tube([(C[0], y * 0.3, z0 + 0.330), (C[0], y, z0 + 0.150)], 0.0015, "steel", segs=3)
    cy(a, T3(C[0], 0, z0 + 0.150), 0.0045, 0.090, (0, 0, 0), WP, "Y", segs=6)
    t = bmesh.new()                                                               # what he left behind
    for i, (x, y, q) in enumerate(((0.03, 0.03, 0.4), (-0.03, -0.04, 2.0), (0.05, -0.05, 4.2))):
        leaf(t, Vector((C[0] + x, y, z0 - 0.004)), Vector((math.cos(q), math.sin(q), 0.16)), 0.052, 0.17, 0.0)
    held(a, t, "oil_yellow")
    a.thing("cabinet")                                                        # tin cabinet for the paint; z = 0 its top
    D, Wd, H = 0.135, 0.36, 0.42
    K = "paint_white"
    a.density = 0.9
    a.box((0.006, Wd, H), (0.004, 0, -H / 2), K, bevel=0.0)
    for s in (-1, 1):
        a.box((D, 0.008, H), (D / 2, s * (Wd / 2 - 0.004), -H / 2), K, bevel=0.002)
    for z in (-0.004, -H + 0.004):
        a.box((D, Wd, 0.008), (D / 2, 0, z), K, bevel=0.002)
    a.box((D - 0.012, Wd - 0.018, 0.005), (D / 2 - 0.004, 0, -H * 0.52), K, bevel=0.0)
    N = T3(D + 0.002, -Wd / 2 + 0.004, -H / 2) @ RZ(-1.75)
    bx(a, N, (0.010, Wd - 0.006, H - 0.006), (0, Wd / 2 - 0.004, 0), K, bevel=0.003)
    bx(a, N, (0.012, Wd - 0.060, H - 0.060), (0.0, Wd / 2 - 0.004, 0), K, bevel=0.003)
    decal(a, "boya", 0.200, 0.075, N @ T3(-0.0066, Wd / 2 - 0.004, 0.02) @ RZ(PI), 1.9)
    cy(a, N, 0.009, 0.034, (0.0, Wd - 0.040, 0), "brass_old", "X", segs=9)
    for z in (-0.13, 0.13):
        cy(a, N, 0.0055, 0.045, (0.0, -0.002, z), "steel", "Z", segs=7)
    x = 0.070
    for i, (y, c, h) in enumerate(((-0.130, "oil_green", 0.075), (-0.075, "oil_red", 0.095), (0.120, "oil_blue", 0.110))):   # upper shelf: jars
        z = -H * 0.52 + 0.003
        a.lathe([(0.0, 0.0), (0.023, 0.0), (0.024, 0.003), (0.024, h - 0.022), (0.018, h - 0.014)], (x, y, z), c, segs=12)
        a.lathe([(0.020, h - 0.016), (0.020, h), (0.0, h + 0.001)], (x, y, z), "steel", segs=12)
    for i, c in enumerate(("oil_white", "oil_yellow", "oil_blue", "oil_red", "oil_green", "oil_white")):          # tubes in a heap
        q = T3(x + 0.012 * (i % 2), -0.105 + 0.036 * i, -H + 0.020 + 0.0 * i) @ RZ(0.25 * math.sin(i * 2.7))
        a.lathe([(0.0, -0.045), (0.004, -0.045), (0.0115, 0.010), (0.0115, 0.022), (0.0055, 0.030), (0.0065, 0.044), (0.0, 0.045)], q.to_translation(), c, rot=rot(q @ RY(PI / 2)), segs=8)
    tb(a, T3(0, 0, 0), [(x - 0.01, 0.020, -H * 0.52 + 0.010), (x, 0.060, -0.030)], 0.0038, "paint_red", segs=5)
    a.lathe([(0.0, 0.0), (0.030, 0.0), (0.032, 0.040), (0.028, 0.040), (0.0, 0.036)], (x, 0.030, -H * 0.52 + 0.003), "tin", segs=14)


def add_things(a, tin, book):
    for f in (music, sport, sailor, garden, reader, teahouse, planner, painter):
        f(a, tin, book)
