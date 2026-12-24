"""
SM_GuardCheckpointBuilding (G-36): the search hall between the main island and the bridge, with the guards' booth beside it.

  blender.exe --background --factory-startup --python build_roadside_g36_checkpoint.py -- [q=0.5]

Metres, Z up, floor at z = 0, the bridge runs along X through y = 0. Walls, openings, detector arch, table and desk stand where they stood:
the code puts its lights, the fuse box and the detector's reach there. Two texture sets: T_Road_Checkpoint (walls and floor) and
T_Road_CheckpointKit (everything else); the third slot is the glow of the lamps.
"""
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from build_roadside_g36_common import *  # noqa: E402,F403

M = "SM_GuardCheckpointBuilding"
X0, X1, Y0, Y1, WT = -3.4, 3.4, -3.0, 4.4, 0.24
top = lambda y: 3.67 + 0.08 * (y - 0.7)                                            # the walls reach up to the sloping roof
style("plaster", like="concrete", a="#CFC3A4", b="#B3A685", under="#9A8F7B", wear=0.25, rough=0.88, dust=0.5)
style("floor", like="concrete", a="#8D877B", b="#6C665C", wear=0.55, dust=0.0)
style("plinth", like="concrete", a="#857E72", b="#5F594F", wear=0.6, dust=0.9)
style("door_iron", like="paint_blue", a="#4A5C5C", b="#364646", under="#7B6F63", wear=0.75, rust=0.6, dust=0.5)
style("arch_grey", like="paint_white", a="#A3A59E", b="#888B84", under="#6E675E", wear=0.6, rough=0.5, rust=0.4, dust=0.35)
style("arch_dark", like="paint_blue", a="#3A3F40", b="#2B2F30", under="#7C776F", wear=0.5, rough=0.5, rust=0.3, dust=0.0)
style("hazard", like="paint_yellow", a="#D0A136", b="#AC842B", wear=0.6, rust=0.35, dust=0.0)
style("sign_red", like="paint_red", a="#8E2F25", b="#70241C", wear=0.6, rust=0.5, dust=0.0)
style("sign_cream", like="paint_white", a="#D8CFB6", b="#BDB296", wear=0.5, rust=0.45, dust=0.0)
style("canopy", like="paint_red", a="#A8562F", b="#8A4324", under="#8D8A84", wear=0.6, rust=0.6, dust=0.0)
style("roof_teal", like="sheet_teal", rust=0.55, wear=0.65)
style("desk", like="wood_dark", a="#7A5C3E", b="#4F3A28", under="#B0906A", wear=0.6, dust=0.15)
style("crt", like="plastic_white", a="#B9B19B", b="#9C947E", under="#D7D0BE", wear=0.4)
style("screen", like="glass_green", a="#143022", b="#0E2218")
style("paper", like="plastic_white", a="#DAD2BC", b="#C3B99F", wear=0.1)
style("steel_top", like="steel", a="#8D908E", b="#6F7271", rust=0.3, rough=0.4, dust=0.0)
style("red_knob", like="plastic_orange", a="#B02A20", b="#8A1F18", under="#D9776A", wear=0.2)
style("booth_wood", like="wood_weathered", a="#8E7353", b="#5C4834", under="#BFA583", wear=0.6, dust=0.0)

LIFT = 0.03                                                                        # the floor lies this much higher than the ground round the building
# openings: from, to (along the wall), bottom, top
ENTRY, EXIT = (-1.6, 0.8, 0.0, 2.65), (-2.4, 1.0, 0.0, 2.75)
W_HIGH, W_BOOTH, W_HALL, DOOR = (-0.8, 0.8, 2.30, 3.00), (-1.0, 1.0, 1.30, 2.55), (-1.2, 2.25, 1.16, 2.52), (-2.60, -1.95, 0.0, 2.52)


def wall(s, mat, along, at, th, u0, u1, holes):
    """A wall with rectangular holes: two skins and the linings of the holes, nothing hidden inside"""
    us = sorted({u0, u1} | {h[k] for h in holes for k in (0, 1)})
    zs = sorted({0.0, 9.0} | {h[k] for h in holes for k in (2, 3)})
    t, want = bmesh.new(), []
    P = (lambda u, w, z: (u, at + w, min(z, top(at + w)))) if along == "x" else (lambda u, w, z: (at + w, u, min(z, top(u))))
    free = lambda u, z: any(h[0] < u < h[1] and h[2] < z < h[3] for h in holes)

    def face(p, n):
        t.faces.new([t.verts.new(x) for x in p])
        want.append(Vector(n))
    for a, b in zip(us, us[1:]):
        for c, d in zip(zs, zs[1:]):
            if not free((a + b) / 2, (c + d) / 2):
                for f in (1, -1):
                    w = f * th / 2
                    face([P(a, w, c), P(b, w, c), P(b, w, d), P(a, w, d)], (0, f, 0) if along == "x" else (f, 0, 0))
    for a, b, c, d in holes:
        for u, n in ((a, 1), (b, -1)):
            face([P(u, -th / 2, c), P(u, th / 2, c), P(u, th / 2, d), P(u, -th / 2, d)], (n, 0, 0) if along == "x" else (0, n, 0))
        for z, n in ((d, -1), (c, 1)):
            if z > 0.01:
                face([P(a, -th / 2, z), P(b, -th / 2, z), P(b, th / 2, z), P(a, th / 2, z)], (0, 0, n))
    s.add(t, mat)
    s.bm.faces.ensure_lookup_table()
    for f, n in zip(s.bm.faces[-len(want):], want):                                # loose faces: only here it is known where they look
        f.normal_update()
        if f.normal.dot(n) < 0:
            f.normal_flip()


def block(s, along, at, th, u0, u1, holes):
    """Collision of such a wall: boxes round the holes"""
    def put(a, b, c, d):
        s.solid(M, ((a + b) / 2, at, (c + d) / 2) if along == "x" else (at, (a + b) / 2, (c + d) / 2),
                (b - a, th, d - c) if along == "x" else (th, b - a, d - c))
    u = u0
    for a, b, c, d in sorted(holes):
        put(u, a, 0, 3.55)
        if c > 0:
            put(a, b, 0, c)
        put(a, b, d, 3.55)
        u = b
    put(u, u1, 0, 3.55)


def walls(q):
    t1 = text_png("search", [("DUR", 0.46, 0.68), ("ÜST ARAMASI", 0.24, 0.24)], (1024, 512), 1.1)
    t2 = text_png("booth", [("GARDİYAN ODASI", 0.5, 0.5)], (1024, 160), 1.1)
    s = Parts("Road_Checkpoint", 51)
    o = s.begin("walls")
    ins = WT / 2
    wall(s, "plaster", "x", Y0 + ins, WT, X0, X1, [W_HIGH])
    wall(s, "plaster", "x", Y1 - ins, WT, X0, X1, [W_BOOTH])
    wall(s, "plaster", "y", X0 + ins, WT, Y0, Y1, [ENTRY])
    wall(s, "plaster", "y", X1 - ins, WT, Y0, Y1, [EXIT])
    wall(s, "plaster", "x", 1.2, 0.20, X0 + WT, X1 - WT, [W_HALL, DOOR])
    s.density = 0.75
    for cx in (X0 - 0.10, X1 + 0.10):                                              # corner pillars
        for cy in (Y0 - 0.10, Y1 + 0.10):
            s.box((0.42, 0.42, 4.2), (cx, cy, top(cy) - 2.12), "plinth", bevel=0.03)
            s.box((0.50, 0.50, 0.10), (cx, cy, 2.95), "plinth", bevel=0.02)
            s.box((0.50, 0.50, 0.45), (cx, cy, 0.10), "plinth", bevel=0.03)
    s.density = 0.5
    for y0, y1, x in ((Y0, ENTRY[0] - 0.12, X0), (ENTRY[1] + 0.12, Y1, X0), (Y0, EXIT[0] - 0.12, X1), (EXIT[1] + 0.12, Y1, X1)):     # plinth course outside
        s.box((0.07, y1 - y0, 0.34), (x + (-0.03 if x < 0 else 0.03), (y0 + y1) / 2, 0.14), "plinth", bevel=0.012)
    for y in (Y0 - 0.03, Y1 + 0.03):
        s.box((X1 - X0, 0.07, 0.34), (0, y, 0.14), "plinth", bevel=0.012)
    s.density = 1.0
    s.box((1.80, 0.36, 0.08), (0, Y0 + 0.08, 2.275), "plinth", bevel=0.015)        # sills
    s.box((2.20, 0.38, 0.09), (0, Y1 - 0.08, 1.27), "plinth", bevel=0.015)
    s.density = 0.9
    n, w, d = 4, 7.2 / 4, 7.8 / 4
    for i in range(n):                                                             # floor of big slabs, a dark joint between them
        for j in range(n):
            s.plank((w - 0.012, d - 0.012, 0.05), (-3.6 + w * (i + 0.5), -3.2 + d * (j + 0.5), LIFT - 0.025 - s.u(0, 0.003)), "floor", bevel=0.008)
    s.density = 0.35
    t, c = bmesh.new(), [(-3.58, -3.18), (3.58, -3.18), (3.58, 4.58), (-3.58, 4.58)]      # sides of the foundation
    lo, hi = ([t.verts.new((x, y, z)) for x, y in c] for z in (-1.22, -0.04))
    for k in range(4):
        t.faces.new((lo[k], lo[(k + 1) % 4], hi[(k + 1) % 4], hi[k]))
    s.add(t, "plinth")
    s.density = 0.8
    s.box((0.82, 3.0, 0.30), (-3.98, -0.4, -0.150), "floor", rot=(0, -0.07, 0), bevel=0.02)

    p = Paint("plaster", o)
    nx = p.absv(p.n("ShaderNodeSeparateXYZ", {0: p.nor}, 0))
    side = p.m("GREATER_THAN", nx, 0.5)
    u = p.m("ADD", p.mul(side, p.y), p.mul(p.m("SUBTRACT", 1.0, side), p.x))
    uv = p.n("ShaderNodeCombineXYZ", {0: u, 1: p.z})
    big = p.noise(0.55, 8.0)
    wob = p.mul(p.m("SUBTRACT", p.noise(2.2, 8.0), 0.5), 0.10)
    # old green oil paint up to the chest, a dark line above it
    p.put(p.mul(p.ramp(p.z, 1.262, 1.258), p.ramp(p.noise(7.0, 9.0), 0.36, 0.40)), lin("#6E8468"), 0.55)
    p.put(p.mul(p.band(p.z, 1.262, 1.30, 0.002), p.ramp(p.noise(13.0, 8.0), 0.38, 0.44)), lin("#3C4A3D"), 0.6)
    # stains: rain under the roof, damp from the floor, rust under the window bars
    streak = p.noise(2.6, 8.0, (1.0, 1.0, 0.07))
    p.put(p.mul(p.ramp(p.z, 2.1, 3.5, 0.75), p.ramp(streak, 0.5, 0.68)), lin("#6B5C42"), 0.9)
    p.put(p.mul(p.ramp(p.m("ADD", p.z, p.mul(wob, 4.0)), 0.62, 0.05, 0.85), p.ramp(p.noise(5.0, 9.0), 0.30, 0.62)), lin("#4B4436"), 0.95)
    for (a, b, c, _), yy in ((W_HIGH, Y0), (W_BOOTH, Y1)):
        under = p.mul(p.m("LESS_THAN", p.absv(p.m("SUBTRACT", p.y, yy)), 0.3), p.ramp(p.absv(p.m("SUBTRACT", p.x, (a + b) / 2)), (b - a) / 2 + 0.1, (b - a) / 2 - 0.1),
                      p.ramp(p.z, c - 1.3, c), p.m("LESS_THAN", p.z, c))
        p.put(p.mul(under, p.ramp(p.noise(6.0, 8.0, (1, 1, 0.05)), 0.48, 0.66, 0.9)), lin("#7A4A2A"), 0.9)
    # lettering and the height marks of the search hall
    p.decal(t1, (-2.05, Y0 + WT, 1.95), (-1, 0, 0), (0, 0, 1), (1.40, 0.70), (0, 1, 0), "#8A2A20", 0.7, 0.55, 0.03)
    p.decal(t2, (-2.27, 1.10, 2.72), (1, 0, 0), (0, 0, 1), (1.30, 0.20), (0, -1, 0), "#2E3B33", 0.7, 0.45, 0.03)
    hall = p.mul(p.m("LESS_THAN", p.absv(p.m("SUBTRACT", p.y, Y0 + WT)), 0.03), p.m("LESS_THAN", p.x, 3.1))
    line = None
    for k in range(6):
        d = p.mul(p.m("LESS_THAN", p.absv(p.m("SUBTRACT", p.z, 1.5 + 0.1 * k)), 0.006), p.m("GREATER_THAN", p.x, 2.2 if k % 2 == 0 else 2.65))
        line = d if line is None else p.m("MAXIMUM", line, d)
    p.put(p.mul(hall, line), lin("#2B2A26"), 0.7)
    # fallen plaster: an edge, then the bricks
    chip = p.m("ADD", p.ramp(p.noise(0.85, 10.0, (1, 1, 1.2), 0.66), 0.0, 1.0), p.mul(p.ramp(p.z, 0.8, 0.0), 0.045))
    chip = p.m("ADD", chip, p.mul(p.m("LESS_THAN", p.absv(p.m("SUBTRACT", p.z, 1.95)), 0.36), p.m("LESS_THAN", p.absv(p.m("ADD", p.x, 2.05)), 0.75), p.m("LESS_THAN", p.y, -2.0), -0.2))
    gone = p.ramp(chip, 0.628, 0.634)
    br = p.n("ShaderNodeTexBrick", {"Vector": uv, "Color1": lin("#8C4F38"), "Color2": lin("#6F3E2E"), "Mortar": lin("#9C9280"), "Scale": 1.0,
                                    "Mortar Size": 0.008, "Mortar Smooth": 0.2, "Brick Width": 0.23, "Row Height": 0.075}).node
    p.put(p.ramp(chip, 0.612, 0.628, 0.8), lin("#DCD3BD"), 0.95)
    p.put(gone, br.outputs[0], 0.92)
    p.put(p.mul(gone, p.ramp(p.noise(9.0, 8.0), 0.45, 0.7, 0.6)), lin("#57473B"), 0.95)
    p.relief(gone, 0.014)
    p.relief(p.mul(gone, br.outputs[1]), 0.007)
    bent = p.n("ShaderNodeVectorMath", {0: p.n("ShaderNodeTexNoise", {"Vector": p.pos, "Scale": 3.0, "Detail": 6.0}, 1), 1: (0.35, 0.35, 0.35)}, operation="MULTIPLY")
    vor = p.n("ShaderNodeTexVoronoi", {"Vector": p.n("ShaderNodeVectorMath", {0: p.pos, 1: bent}, operation="ADD"), "Scale": 0.9}, 0, feature="DISTANCE_TO_EDGE")
    crack = p.mul(p.ramp(vor, 0.006, 0.0015), p.ramp(big, 0.48, 0.56))
    p.put(p.mul(crack, 0.85), lin("#3B352B"), 0.95)
    p.relief(crack, 0.004)

    f = Paint("floor", o)                                                          # worn yellow lane, dirt in the corners, damp spots
    y = f.m("ADD", f.y, 0.55)
    worn = f.ramp(f.noise(6.0, 9.0), 0.42, 0.50)
    edge = f.m("LESS_THAN", f.absv(f.m("SUBTRACT", f.absv(y), 0.80)), 0.045)
    f.put(f.mul(edge, f.m("LESS_THAN", f.absv(f.x), 3.3), worn), lin("#C29A36"), 0.75)
    f.put(f.mul(f.m("LESS_THAN", f.absv(f.m("ADD", f.x, 1.05)), 0.06), f.m("LESS_THAN", f.absv(y), 0.76), worn), lin("#A33A2A"), 0.75)
    f.put(f.mul(f.ramp(f.m("ADD", f.absv(y), f.mul(f.m("SUBTRACT", f.noise(1.8, 8.0), 0.5), 1.2)), 0.2, 1.3, 0.75), f.ramp(f.noise(3.0, 9.0), 0.35, 0.65)), lin("#4C453A"), 0.95)
    f.put(f.ramp(f.noise(1.3, 9.0), 0.58, 0.68, 0.55), lin("#3C362E"), 0.6)
    s.bake(int(2048 * q))
    return s.freeze()


def grain():
    """T_Road_Grain: fine plaster that repeats over the walls; R = light and dark, GB = slope"""
    n, rng = 512, np.random.default_rng(8)
    f = np.fft.fftfreq(n) * n
    R = np.hypot(*np.meshgrid(f, f))

    def fbm(lo, hi, p):
        a = np.fft.ifft2(np.fft.fft2(rng.standard_normal((n, n))) * ((R >= lo) & (R < hi)) / np.maximum(R, 1) ** p).real
        return a / a.std()
    h = fbm(6, 180, 1.0) + 0.5 * np.minimum(fbm(10, 60, 0.8), 0.0)                 # trowel grain with small pits
    gx, gy = ((np.roll(h, -1, a) - np.roll(h, 1, a)) * 0.09 for a in (1, 0))
    v = np.clip(0.5 + 0.10 * fbm(4, 200, 0.8) + 0.05 * h, 0, 1)
    im = bpy.data.images.new("T_Road_Grain", n, n)
    im.colorspace_settings.name = "Non-Color"
    im.pixels.foreach_set(np.dstack([v, np.clip(0.5 - gx, 0, 1), np.clip(0.5 + gy, 0, 1), np.ones((n, n))]).astype(np.float32).ravel())
    im.filepath_raw, im.file_format = os.path.join(TEX, "T_Road_Grain.png"), "PNG"
    im.save()


def look(name, eye, target, lens):
    d = Vector(eye) - Vector(target)
    r = d.length * 13.5 / lens / math.sqrt(3)
    shoot(name, ((-r, -r, -r), (r, r, r)), tuple(d), size=(1100, 620), lens=lens, target=target)


def things(q, cold):
    t1 = text_png("cp", [("KONTROL NOKTASI", 0.60, 0.5)], (1536, 210), 1.15)
    t2 = text_png("det", [("METAL DEDEKTÖRÜ", 0.62, 0.5)], (1024, 130), 1.1)
    s = Parts("Road_CheckpointKit", 52)
    for tag, mat in (("sheet", "roof_teal"), ("sheet_r", "sheet_rust")):            # pieces that are used over and over
        s.begin(tag)
        s.density = 0.45
        s.tin(1.08, 4.25, (0, 0, 0), mat, rows=1, pitch=0.18, amp=0.022)
    s.begin("rafter")
    s.density = 0.5
    s.box((0.10, 8.1, 0.16), (0, 0, 0), "beam", bevel=0.008)
    s.begin("batten")
    s.box((7.3, 0.07, 0.05), (0, 0, 0), "booth_wood", bevel=0)
    s.begin("bar")
    s.density = 0.9
    s.cyl(0.018, 1.36, (0, 0, 0), "rust_bar", segs=8, cap=False)
    s.begin("lamp")
    s.density = 1.1
    s.tube([(0, 0, 0.72), (0.01, 0, 0.45), (0, 0, 0.20)], 0.010, "black_rubber", segs=6)
    s.lathe([(0.0, 0.22), (0.035, 0.215), (0.045, 0.13), (0.06, 0.10), (0.20, 0.0), (0.225, -0.035), (0.215, -0.035), (0.19, -0.005), (0.05, 0.08), (0.0, 0.08)], (0, 0, 0), "enamel_green", segs=20)
    for k in range(6):
        c, n = math.cos(PI / 3 * k), math.sin(PI / 3 * k)
        s.tube([(0.10 * c, 0.10 * n, 0.04), (0.105 * c, 0.105 * n, -0.06), (0.06 * c, 0.06 * n, -0.145), (0, 0, -0.16)], 0.004, "rust_bar", segs=4)

    o = s.begin("rest")
    s.density = 1.0
    for x, y0, y1, h in ((X0 + 0.08, *ENTRY[:2], ENTRY[3]), (X1 - 0.08, *EXIT[:2], EXIT[3])):      # steel portals
        for y, sg in ((y0, -1), (y1, 1)):
            s.box((0.36, 0.14, h + 0.02), (x, y + sg * 0.01, h / 2), "door_iron", bevel=0.010)
            s.box((0.44, 0.20, 0.10), (x, y, 0.05), "rusty", bevel=0.008)
            for z in (0.4, 1.2, 2.0, 2.5):
                for f in (1, -1):
                    s.rivet((x + f * 0.18, y + sg * 0.01, z), (f, 0, 0), 0.018)
        s.box((0.38, y1 - y0 + 0.26, 0.20), (x, (y0 + y1) / 2, h + 0.04), "door_iron", bevel=0.010)
        for f in (1, -1):
            for k in range(7):
                s.rivet((x + f * 0.19, y0 + (y1 - y0) * k / 6, h + 0.04), (f, 0, 0), 0.018)
    with s.at((-2.60, 1.31, 0.0), (0, 0, 1.45)):                                   # the booth's door stands open
        s.box((0.64, 0.045, 2.40), (0.33, 0, 1.22), "door_iron", bevel=0.005)
        s.box((0.44, 0.052, 0.34), (0.33, 0, 1.75), "arch_dark", bevel=0.003)
        s.box((0.50, 0.054, 0.5), (0.33, 0, 0.45), "rusty", bevel=0.003)
        for f in (1, -1):
            s.tube([(0.58, f * 0.02, 1.00), (0.58, f * 0.07, 1.01), (0.58, f * 0.07, 1.17), (0.58, f * 0.02, 1.18)], 0.011, "galv", segs=6, smooth_path=2)
    for x in (DOOR[0] - 0.02, DOOR[1] + 0.02):
        s.box((0.07, 0.25, 2.54), (x, 1.2, 1.27), "booth_wood", bevel=0.006)
    s.box((0.76, 0.25, 0.08), (-2.275, 1.2, 2.55), "booth_wood", bevel=0.006)
    s.box((3.60, 0.42, 0.06), (0.52, 1.2, 1.18), "desk", bevel=0.012)              # ledge and frame of the observation window
    s.box((3.60, 0.25, 0.07), (0.52, 1.2, 2.54), "booth_wood", bevel=0.006)
    for x in (W_HALL[0] - 0.02, W_HALL[1] + 0.02):
        s.box((0.07, 0.25, 1.32), (x, 1.2, 1.86), "booth_wood", bevel=0.006)
    s.box((3.45, 0.04, 0.045), (0.52, 1.2, 1.86), "rust_bar", bevel=0)
    s.box((1.62, 0.04, 0.04), (0, Y0 + 0.12, 2.65), "rust_bar", bevel=0)
    s.box((2.02, 0.04, 0.04), (0, Y1 - 0.12, 1.95), "rust_bar", bevel=0)
    s.density = 0.7                                                                # canopy over the entry
    with s.at((-4.10, -0.40, 2.93), (0, -0.18, 0)):
        for k in range(3):
            s.tin(1.16, 1.55, (0, -1.08 + 1.08 * k, 0.006 * (k % 2)), ("canopy", "sheet_rust", "canopy")[k], rot=(0, 0, PI / 2), rows=1, pitch=0.16, amp=0.02)
        for x in (-0.62, 0.45):
            s.box((0.06, 3.25, 0.07), (x, 0, -0.055), "booth_wood", bevel=0.005)
    for y in (-1.88, 1.08):
        s.beam((-3.50, y, 1.98), (-4.60, y, 2.74), 0.05, 0.07, "rusty", bevel=0.004)
        s.beam((-3.50, y, 2.97), (-4.78, y, 2.74), 0.05, 0.06, "rusty", bevel=0.004)
        s.box((0.03, 0.14, 0.26), (-3.43, y, 1.98), "rusty", bevel=0.004)
    s.density = 1.0                                                                # the sign above it
    with s.at((-3.86, 0.60, 3.68)):
        s.box((0.04, 4.20, 0.70), (0.02, 0, 0), "sign_red", rot=(-0.025, 0, 0), bevel=0.008)
        s.box((0.03, 3.98, 0.50), (-0.012, 0, 0), "sign_cream", rot=(-0.025, 0, 0), bevel=0.006)
        for y in (-1.92, -0.65, 0.65, 1.92):
            for z in (-0.295, 0.295):
                s.rivet((-0.0005, y, z - 0.025 * y), (-1, 0, 0), 0.016)
        for y in (-1.5, 1.5):
            s.beam((0.04, y, -0.28), (0.46, y, -0.28), 0.05, 0.05, "rusty", bevel=0.004)
            s.beam((0.06, y, 0.10), (0.46, y, -0.22), 0.035, 0.035, "rusty", bevel=0)
    s.box((0.03, 0.17, 0.24), (X0 - 0.015, 1.35, 2.38), "rusty", bevel=0.004)      # porch lamp beside the entry
    s.lathe([(0.0, 0.14), (0.05, 0.13), (0.11, 0.09), (0.105, 0.08), (0.0, 0.085)], (X0 - 0.14, 1.35, 2.38), "enamel_green", segs=14)
    for k in range(5):
        c, n = math.cos(2 * PI * k / 5), math.sin(2 * PI * k / 5)
        s.tube([(X0 - 0.14 + 0.085 * c, 1.35 + 0.085 * n, 2.46), (X0 - 0.14 + 0.088 * c, 1.35 + 0.088 * n, 2.33), (X0 - 0.14, 1.35, 2.245)], 0.004, "rust_bar", segs=4)
    s.tube([(X0 - 0.02, 1.35, 2.50), (X0 - 0.10, 1.35, 2.53), (X0 - 0.14, 1.35, 2.51)], 0.012, "rusty", segs=6, smooth_path=2)

    ax, ay = 0.35, -0.55                                                           # detector arch, 2.44 high; the lamps on it stay about ay
    post = {1: 0.85, -1: -1.60}                                                    # G-102: 2.20 wide instead of 1.84, for the bigger tuktuk
    mid, wide = (post[1] + post[-1]) / 2, post[1] - post[-1]
    for sg in (1, -1):
        y = post[sg]
        s.box((0.76, 0.25, 2.46), (ax, y, 1.23), "arch_grey", bevel=0.022, segs=2)
        s.box((0.84, 0.33, 0.12), (ax, y, 0.06), "arch_dark", bevel=0.012)
        s.box((0.52, 0.03, 1.95), (ax, y - sg * 0.125, 1.30), "arch_dark", bevel=0.006)      # sensor panel towards the passage
        s.box((0.30, 0.012, 0.42), (ax, y + sg * 0.128, 0.75), "arch_dark", bevel=0.002)
        for k in range(6):
            s.box((0.44, 0.012, 0.012), (ax, y - sg * 0.143, 0.50 + 0.32 * k), "steel_top", bevel=0)
        for f in (1, -1):
            s.box((0.012, 0.17, 2.02), (ax + f * 0.384, y, 1.28), "hazard", bevel=0.003)
            for z in (0.34, 2.22):
                s.rivet((ax + f * 0.390, y, z), (f, 0, 0), 0.012)
        s.tube([(ax - 0.30, y + sg * 0.11, 0.10), (ax - 0.46, y + sg * 0.14, 0.03), (ax - 0.9, y + sg * 0.10, 0.015), (ax - 1.5, y + (0.16 if sg > 0 else -0.28), 0.015)], 0.014, "black_rubber", segs=5, smooth_path=2)
    s.box((0.86, wide + 0.45, 0.42), (ax, mid, 2.67), "arch_grey", bevel=0.025, segs=2)
    for f in (1, -1):
        s.box((0.014, wide - 0.08, 0.26), (ax + f * 0.432, mid, 2.68), "arch_dark", bevel=0.004)
        for y in (0.10 - wide / 2, wide / 2 - 0.10):
            s.rivet((ax + f * 0.439, mid + y, 2.68), (f, 0, 0), 0.012)
    for dy in (-0.72, 0.72):                                                       # two signal lamps, clear glass: the code lights them
        s.cyl(0.105, 0.04, (ax, ay + dy, 2.90), "arch_dark", segs=16, bevel=0.005)
        s.lathe([(0.0, 0.17), (0.05, 0.16), (0.08, 0.12), (0.088, 0.0), (0.0, 0.0)], (ax, ay + dy, 2.92), "lens", segs=16)
        for k in range(4):
            c, n = math.cos(PI / 2 * k + 0.4), math.sin(PI / 2 * k + 0.4)
            s.tube([(ax + 0.10 * c, ay + dy + 0.10 * n, 2.92), (ax + 0.095 * c, ay + dy + 0.095 * n, 3.06), (ax, ay + dy, 3.11)], 0.004, "steel_top", segs=4)
    s.cyl(0.035, 0.62, (ax, ay, 3.18), "galv", segs=10)
    s.lathe([(0.035, 0), (0.07, 0.0), (0.07, 0.03), (0.035, 0.035)], (ax, ay, 2.885), "steel_top", segs=10)

    tx, ty = 0.35, -2.25                                                           # search table beside the arch
    s.box((1.80, 0.88, 0.80), (tx, ty, 0.44), "arch_grey", bevel=0.010)
    s.box((1.86, 0.94, 0.035), (tx, ty, 0.865), "steel_top", bevel=0.006)
    for y in (ty - 0.455, ty + 0.455):
        s.box((1.86, 0.02, 0.06), (tx, y, 0.905), "steel_top", bevel=0.003)
    for k in range(3):
        s.box((0.54, 0.012, 0.62), (tx - 0.59 + 0.59 * k, ty + 0.443, 0.46), "arch_dark" if k == 1 else "arch_grey", bevel=0.004)
        s.box((0.14, 0.02, 0.02), (tx - 0.59 + 0.59 * k, ty + 0.458, 0.68), "steel_top", bevel=0.003)
    for k in range(2):                                                             # trays and what was found
        with s.at((tx - 0.52 + 0.62 * k, ty + 0.02, 0.885), (0, 0, 0.1 - 0.25 * k)):
            s.box((0.50, 0.36, 0.012), (0, 0, 0.006), "plastic_blue", bevel=0)
            for f in (1, -1):
                s.box((0.50, 0.012, 0.07), (0, f * 0.175, 0.04), "plastic_blue", bevel=0.003)
                s.box((0.012, 0.36, 0.07), (f * 0.245, 0, 0.04), "plastic_blue", bevel=0.003)
            if k == 0:
                s.box((0.26, 0.20, 0.06), (0, 0, 0.045), "cloth_canvas", bevel=0.02, segs=2)
            else:
                s.can(0.033, 0.10, "tin_clean", "cloth_red")
                s.box((0.17, 0.028, 0.02), (0.02, 0.10, 0.022), "steel_top", rot=(0, 0, 0.5), bevel=0.003)
    with s.at((tx + 0.70, ty - 0.10, 0.885), (0, 0, -0.5)):                         # hand detector
        s.box((0.26, 0.055, 0.03), (0.04, 0, 0.02), "black_rubber", bevel=0.008)
        s.box((0.17, 0.075, 0.035), (0.25, 0, 0.02), "hazard", bevel=0.010)

    s.box((2.40, 0.72, 0.04), (0.50, 1.75, 0.82), "desk", bevel=0.008)             # guards' desk behind the window
    for x in (-0.66, 1.66):
        s.box((0.04, 0.68, 0.80), (x, 1.75, 0.40), "desk", bevel=0.004)
    s.box((2.30, 0.03, 0.70), (0.50, 1.44, 0.46), "desk", bevel=0.004)
    s.box((0.52, 0.64, 0.74), (1.38, 1.76, 0.42), "desk", bevel=0.004)
    for k in range(3):
        s.box((0.46, 0.02, 0.20), (1.38, 2.085, 0.18 + 0.235 * k), "booth_wood", bevel=0.006)
        s.box((0.12, 0.02, 0.018), (1.38, 2.10, 0.18 + 0.235 * k), "steel_top", bevel=0.003)
    with s.at((0.20, 1.72, 0.84), (0, 0, -0.06)):                                  # monitor, its screen towards the booth
        s.box((0.30, 0.26, 0.035), (0, 0, 0.018), "crt", bevel=0.006)
        s.box((0.48, 0.20, 0.42), (0, 0.10, 0.25), "crt", bevel=0.020, segs=2)
        s.prism([(-0.21, 0.06), (0.21, 0.06), (0.13, -0.24), (-0.13, -0.24)], 0.32, "crt", (0, 0.0, 0.25), bevel=0.0)
        s.box((0.37, 0.016, 0.29), (-0.025, 0.200, 0.27), "screen", bevel=0.010, segs=2)
        for k in range(3):
            s.cyl(0.011, 0.014, (0.195, 0.205, 0.36 - 0.05 * k), "black_rubber", rot=(PI / 2, 0, 0), segs=8)
    s.box((0.34, 0.28, 0.13), (1.05, 1.65, 0.905), "arch_dark", bevel=0.010)       # alarm console
    s.cyl(0.062, 0.018, (1.05, 1.65, 0.978), "hazard", segs=18, bevel=0.003)
    s.lathe([(0.0, 0.05), (0.035, 0.047), (0.048, 0.03), (0.048, 0.0)], (1.05, 1.65, 0.985), "red_knob", segs=16)
    for k in range(4):
        s.cyl(0.010, 0.02, (0.93 + 0.04 * k, 1.745, 0.975), "steel_top", segs=8)
    with s.at((0.66, 1.86, 0.842), (0, 0, 0.12)):                                  # visitors' book, a mug, the telephone
        s.box((0.36, 0.25, 0.022), (0, 0, 0.011), "paper", bevel=0.003)
        s.box((0.008, 0.255, 0.024), (0, 0, 0.012), "booth_wood", bevel=0)
        s.cyl(0.004, 0.15, (0.06, 0.02, 0.028), "black_rubber", rot=(0, PI / 2, 0.6), segs=5)
    with s.at((-0.28, 1.92, 0.84)):
        s.mug()
    with s.at((-0.42, 1.66, 0.84), (0, 0, 0.3)):
        s.prism([(-0.10, 0.0), (0.10, 0.0), (0.07, 0.07), (-0.07, 0.07)], 0.17, "black_rubber", (0, 0, 0), rot=(PI / 2, 0, 0), bevel=0.006)
        s.tube([(0.0, -0.10, 0.10), (0.0, -0.06, 0.125), (0.0, 0.06, 0.125), (0.0, 0.10, 0.10)], 0.018, "black_rubber", segs=7, smooth_path=2)
    s.cyl(0.18, 0.035, (0.25, 2.62, 0.50), "desk", segs=18, bevel=0.006)           # stool
    for k in range(4):
        c, n = math.cos(PI / 2 * k + 0.6), math.sin(PI / 2 * k + 0.6)
        s.beam((0.25 + 0.12 * c, 2.62 + 0.12 * n, 0.49), (0.25 + 0.21 * c, 2.62 + 0.21 * n, 0.0), 0.032, 0.032, "desk", bevel=0.004)
    s.box((0.025, 0.80, 0.50), (X1 - WT - 0.015, 2.70, 1.65), "booth_wood", bevel=0.006)      # key board
    for i in range(6):
        for j in range(2):
            y, z = 2.38 + 0.128 * i, 1.78 - 0.22 * j
            s.cyl(0.004, 0.03, (X1 - WT - 0.04, y, z), "steel_top", rot=(0, PI / 2, 0), segs=5)
            if (i * 5 + j * 3) % 4:
                s.box((0.004, 0.016, 0.07), (X1 - WT - 0.042, y, z - 0.04), "steel_top", bevel=0)
                s.lathe([(0.012, -0.002), (0.02, 0.0), (0.012, 0.002)], (X1 - WT - 0.042, y, z - 0.01), "steel_top", rot=(0, PI / 2, 0), segs=8)
    with s.at((-2.10, Y1 + 0.13, 1.45)):                                           # outside: meter box and conduit, gutter, vent
        s.box((0.64, 0.25, 0.82), (0, 0, 0), "arch_grey", bevel=0.010)
        s.box((0.58, 0.02, 0.76), (0, 0.13, 0), "arch_grey", bevel=0.005)
        s.box((0.24, 0.006, 0.18), (0, 0.142, 0.14), "hazard", bevel=0.002)
        s.box((0.03, 0.02, 0.09), (0.24, 0.145, -0.04), "steel_top", bevel=0.003)
    s.tube([(-2.60, Y1 + 0.07, 0.1), (-2.60, Y1 + 0.07, 3.3), (-2.60, Y1 - 0.1, 3.62)], 0.04, "galv", segs=9, smooth_path=2)
    for z in (0.6, 1.8, 3.0):
        s.box((0.14, 0.05, 0.04), (-2.60, Y1 + 0.03, z), "rusty", bevel=0.003)
    for x0, x1 in ((-3.8, 0.0), (0.0, 3.8)):                                       # gutter: open half pipe
        s.shell(lambda u, v, a=x0, b=x1: (a + (b - a) * v, -3.50 - 0.075 * math.cos(PI * u), 3.29 - 0.075 * math.sin(PI * u)), 6, 1, 0.004, "rusty")
    s.tube([(3.62, -3.50, 3.22), (3.62, -3.40, 3.02), (3.64, -3.36, 2.8), (3.64, -3.36, 0.25), (3.66, -3.50, 0.12)], 0.045, "rusty", segs=9, smooth_path=2)
    with s.at((1.8, 2.8, 3.80)):
        s.cyl(0.19, 0.80, (0, 0, 0.36), "sheet_tin", segs=16, cap=False)
        s.lathe([(0.19, 0.0), (0.34, -0.03), (0.34, -0.04), (0.19, -0.02)], (0, 0, 0.06), "rusty", segs=16)
        s.lathe([(0.0, 0.20), (0.04, 0.19), (0.32, 0.03), (0.33, 0.0), (0.30, 0.0), (0.0, 0.14)], (0, 0, 0.80), "rusty", segs=16)
    for x, y in ((-2.2, -1.6), (0.9, 0.2), (2.9, 1.9), (-2.7, 3.6)):               # stones on the roof
        s.lump(0.14, (x, y, top(y) + 0.27), "plinth", (1.2, 0.9, 0.6), sub=1, rough=0.3)
    s.tube([(-1.4, -0.55, 3.40), (0.35, -0.50, 3.42), (1.9, -0.55, 3.40)], 0.012, "black_rubber", segs=5, smooth_path=2)

    p = Paint("hazard", o)                                                         # slanting black bands
    w = p.m("FRACT", p.m("DIVIDE", p.m("ADD", p.m("ADD", p.m("ADD", p.y, p.x), p.z), 20.0), 0.26))
    p.put(p.mul(p.ramp(p.absv(p.m("SUBTRACT", w, 0.5)), 0.245, 0.255), p.ramp(p.noise(21.0, 8.0), 0.36, 0.42)), lin("#23201C"), 0.65)
    Paint("sign_cream", o).decal(t1, (-3.888, 0.60, 3.68), (0, -1, 0.025), (0, 0.025, 1), (3.75, 0.50), (-1, 0, 0), "#231F1B", 0.7, 0.45, 0.03)
    d = Paint("arch_dark", o)
    for f in (1, -1):
        d.decal(t2, (ax + f * 0.44, ay, 2.68), (0, f, 0), (0, 0, 1), (1.85, 0.235), (f, 0, 0), "#D8CDAE", 0.6, 0.3, 0.02)
    p = Paint("screen", o)                                                         # the picture on the monitor: a bag with something in it
    px, pz = p.m("SUBTRACT", p.x, 0.18), p.m("SUBTRACT", p.z, 1.11)
    bag = p.mul(p.m("LESS_THAN", p.absv(px), 0.10), p.m("LESS_THAN", p.absv(pz), 0.065))
    rod = p.mul(p.m("LESS_THAN", p.absv(p.m("SUBTRACT", p.mul(px, 0.5), pz)), 0.010), p.m("LESS_THAN", p.absv(px), 0.065))
    p.put(0.3, lin("#2C6A49"), 0.3)
    p.put(p.mul(bag, 0.7), lin("#5FB586"), 0.3)
    p.put(rod, lin("#D6F5DF"), 0.3)
    s.bake(int(2048 * q))

    T, R = Matrix.Translation, lambda a, ax_="Z": Matrix.Rotation(a, 4, ax_)
    tilt = T((0, 0.7, 3.70)) @ R(0.08, "X")
    it = [("rest", None)]
    for i in range(7):
        for j, y in enumerate((-2.02, 2.02)):
            it.append(("sheet_r" if (i, j) in ((1, 1), (4, 0), (5, 1)) else "sheet", tilt @ T((-3.21 + 1.07 * i, y, 0.07 + 0.010 * (i % 2) + 0.016 * j)) @ R(PI * ((i + j) % 2))))
    it += [("rafter", tilt @ T((x, 0, -0.085))) for x in (-2.55, -0.85, 0.85, 2.55)]
    it += [("batten", tilt @ T((0, -3.6 + 1.8 * k, 0.022))) for k in range(5)]
    short = lambda h: Matrix.Diagonal((1, 1, h / 1.36, 1))
    bars = [(-1.0 + i * 0.375, 1.2, 1.85, 1.36) for i in range(9)] + [(-0.65 + i * 0.26, Y0 + 0.12, 2.65, 0.72) for i in range(6)] + [(-0.84 + i * 0.28, Y1 - 0.12, 1.92, 1.27) for i in range(7)]
    it += [("bar", T(b[:3]) @ short(b[3])) for b in bars]
    lamps = ((-1.4, -0.55, 2.90), (1.9, -0.55, 2.90), (0.3, 2.65, 2.95))
    it += [("lamp", T(l)) for l in lamps]

    def glow(bm, uv, first):
        def g(t):
            for x, y, z, r in [l + (0.06,) for l in lamps] + [(X0 - 0.14, 1.35, 2.40, 0.05)]:
                for v in bmesh.ops.create_uvsphere(t, u_segments=10, v_segments=6, radius=r)["verts"]:
                    v.co = Vector((v.co.x + x, v.co.y + y, v.co.z * 1.3 + z - 0.04))
        tint(bm, uv, g, first)
        return ["M_Dorm_LampGlow"]

    ins = WT / 2
    s.solid(M, (0, 0.70, LIFT - 0.60), (7.2, 7.8, 1.20))
    s.solid(M, (-3.80, -0.4, -0.31), (0.42, 3.0, 0.60))
    s.solid(M, (-4.20, -0.4, -0.34), (0.40, 3.0, 0.60))
    block(s, "x", Y0 + ins, WT, X0, X1, [W_HIGH])
    block(s, "x", Y1 - ins, WT, X0, X1, [W_BOOTH])
    block(s, "y", X0 + ins, WT, Y0, Y1, [ENTRY])
    block(s, "y", X1 - ins, WT, Y0, Y1, [EXIT])
    block(s, "x", 1.2, 0.20, X0 + WT, X1 - WT, [W_HALL, DOOR])
    for x, y, z, h in bars:
        s.solid(M, (x, y, z), (0.04, 0.04, h))
    s.solid(M, (0.52, 1.2, 1.18), (3.6, 0.42, 0.06))
    for cx in (X0 - 0.10, X1 + 0.10):
        for cy in (Y0 - 0.10, Y1 + 0.10):
            s.solid(M, (cx, cy, 1.6), (0.44, 0.44, 3.4))
    for k in range(4):
        y = -2.4 + 2.05 * k
        s.solid(M, (0, y, top(y) + 0.14), (7.5, 2.07, 0.22))
    s.solid(M, (-4.12, -0.4, 2.95), (1.45, 3.3, 0.22))
    for sg in (1, -1):
        s.solid(M, (ax, post[sg], 1.23), (0.78, 0.28, 2.46))
    s.solid(M, (ax, mid, 2.67), (0.86, wide + 0.45, 0.42))
    s.solid(M, (tx, ty, 0.45), (1.86, 0.94, 0.90))
    s.solid(M, (0.50, 1.75, 0.42), (2.40, 0.72, 0.84))
    s.solid(M, (0.20, 1.72, 1.05), (0.48, 0.5, 0.45))
    s.solid(M, (-2.10, Y1 + 0.13, 1.45), (0.64, 0.28, 0.82))
    s.solid(M, (0.25, 2.62, 0.26), (0.36, 0.36, 0.52))
    s.solid(M, (-2.58, 1.63, 1.22), (0.10, 0.64, 2.4))

    ob = s.export(M, it, glow, also=(cold, [("walls", None)]), show=False)
    ob.hide_render = False
    look("cp_west", (-10.5, -4.5, 3.4), (0, 0.5, 1.6), 30)
    look("cp_entry", (-6.2, -0.3, 1.7), (0, -0.4, 1.6), 24)
    look("cp_north", (-5, 11, 3.2), (0, 2, 1.5), 30)
    look("cp_east", (9, -7, 4.5), (0, 0.5, 1.6), 30)
    for l in lamps:                                                                # light for the pictures of the inside
        d = bpy.data.lights.new("l", "POINT")
        d.energy, d.shadow_soft_size, d.color = 90, 0.1, (1.0, 0.85, 0.65)
        lo = bpy.data.objects.new("l", d)
        lo.location = (l[0], l[1], 2.65)
        bpy.context.scene.collection.objects.link(lo)
    look("cp_hall", (-3.0, -0.2, 1.7), (1.5, -0.7, 1.4), 18)
    look("cp_table", (-1.8, 0.4, 1.7), (0.4, -2.2, 1.1), 22)
    look("cp_booth", (-1.6, 3.6, 1.7), (0.6, 1.5, 1.2), 20)
    look("cp_wall", (2.8, 0.6, 1.7), (-1.2, -2.8, 1.5), 20)


if __name__ == "__main__":
    q_ = args()[1]
    grain()
    things(q_, walls(q_))
