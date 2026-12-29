"""
G-310 / G-311: the letter in the cell, the note on the workshop's board, and the empty page the game writes their words on. Nothing here can be read: only scribbled lines and a small rocket.

  blender --background --factory-startup --python Tools/Blender/build_letter_g310.py [-- <folder for pictures>]

-> SourceArt/Art/Props/Letter: SM_CellLetter, SM_WorkshopNote (.fbx), Textures/T_CellLetter_BC.png, T_Letter_Page.png. Then Tools/UE5/import_intro_art_g309.py.

SM_CellLetter    15 x 21 cm, lies flat, origin in the middle of its underside, X = up of the page
SM_WorkshopNote  20 x 26 cm, hangs upright, origin in its middle, read from +X, Z up; the nail sits at its top
"""
import math
import os
import sys

import bpy
import numpy as np
from mathutils import Vector

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import draw_workshop_sheets_g267 as shop  # noqa: E402

old = shop.old
OUT = os.path.join(shop.ROOT, "SourceArt", "Art", "Props", "Letter")
TEX = os.path.join(OUT, "Textures")
LOOK = sys.argv[sys.argv.index("--") + 1] if "--" in sys.argv else None
W, H = 2048, 1024
PAGES = {"letter": (6, 6, 722, 1010), "note": (740, 6, 778, 1010)}
RUST = (1530, 6, 200, 200)
shop.SHEETS.update({k: v for k, v in PAGES.items()})
PEN, SAND, PALE = (0.13, 0.16, 0.30), (0.84, 0.73, 0.52), (0.90, 0.84, 0.70)


def written(s, x0, x1, y, high, rng, col, r=1.5, slope=0.004):
    """One line of joined-up writing that says nothing: loops, tall strokes and dots"""
    x = x0
    while x < x1:
        n, p = rng.randint(3, 9), []
        for i in range(n):
            tall = rng.choice((0.42, 0.42, 0.45, 0.4, 0.95, 1.0, -0.45))
            wide = high * rng.uniform(0.42, 0.6)
            for j in range(9):
                a = j / 8 * 2 * math.pi
                p.append((x + wide * j / 8 + high * 0.13 * math.sin(a) + high * 0.12 * max(tall, 0), y + slope * (x - x0) - high * tall * (0.5 - 0.5 * math.cos(a)) + rng.uniform(-0.5, 0.5)))
            x += wide
            if x > x1:
                break
        s.draw(p, r, col, 0.82, 0.25)
        if rng.random() < 0.45:
            s.draw([(x - high * 0.9, y - high * 0.85), (x - high * 0.8, y - high * 0.9)], r, col, 0.8, 0.2)
        x += high * rng.uniform(0.5, 0.85)


def crumple(a, seed, k=0.10):
    """Light and shade of old creases that go across the page"""
    h, w = a.shape[:2]
    g = np.random.default_rng(seed)
    yy, xx = np.mgrid[0:h, 0:w]
    v = np.zeros((h, w))
    for _ in range(26):
        t, x, y = g.uniform(0, math.pi), g.uniform(0, w), g.uniform(0, h)
        d = (xx - x) * math.cos(t) + (yy - y) * math.sin(t) + 14 * (old.cloud(w, h, 160, int(g.integers(1e6)), 2) - 0.5)
        along = -(xx - x) * math.sin(t) + (yy - y) * math.cos(t)
        reach = np.exp(-(along / g.uniform(90, 330)) ** 2)
        v += reach * (np.exp(-np.abs(d) / 26) * np.sign(d) * g.uniform(0.4, 1) + 1.1 * np.exp(-(d / 1.5) ** 2))
    return np.clip(a * (1 + k * np.clip(v, -1.6, 1.6))[..., None], 0, 1)


def letter():
    s = shop.Sketch("letter", PALE, 41, folds=(("y", 0.333), ("y", 0.667)), pen=PEN)
    rng = s.rng
    written(s, 84, 330, 118, 36, rng, PEN, 1.9)
    y = 200
    for i in range(12):
        written(s, 80 + rng.uniform(-6, 8), (650 if i not in (4, 9, 11) else rng.uniform(300, 480)) + rng.uniform(-25, 10), y, 27, rng, PEN, 1.6, rng.uniform(-0.006, 0.01))
        y += 57 + (16 if i in (4, 9) else 0)
    s.oval(560, 915, 24, 24, 1.9, PEN)                                             # a smile at the end
    s.oval(552, 909, 2, 3, 1.8, PEN)
    s.oval(568, 909, 2, 3, 1.8, PEN)
    s.oval(560, 915, 13, 12, 1.7, PEN, 0.4, math.pi - 0.4)
    s.stain(560, 90, 62, k=0.28)
    s.smudge(180, 800, 36)
    s.smudge(520, 470, 28)
    return crumple(s.done(), 5)


def note():
    s = shop.Sketch("note", SAND, 43, folds=(("y", 0.5), ("x", 0.5)), pen=shop.INK)
    rng = s.rng
    y = 150
    for i in range(6):
        written(s, 74, 690 + rng.uniform(-50, 10) if i != 5 else 400, y, 27, rng, shop.INK, 1.6, rng.uniform(-0.008, 0.008))
        y += 54
    x, y0, w, h = 215, 520, 118, 370                                              # the small rocket
    right, left = shop.rocket_outline(x, y0, w, h)
    s.hatch([(x + 0.5 * w, y0 + 0.33 * h), (x + 0.5 * w, y0 + 0.8 * h), (x + 0.2 * w, y0 + 0.8 * h), (x + 0.2 * w, y0 + 0.33 * h)], 9)
    s.line(right, 2.3)
    s.line(left, 2.3)
    for v, k in ((0.20, 0.42), (0.80, 0.5), (0.86, 0.42)):
        s.line([(x - k * w, y0 + v * h), (x + k * w, y0 + v * h)], 1.9)
    s.oval(x, y0 + 0.31 * h, 17, 17, 2.0)
    for q in (-1, 1):
        s.line([(x + q * 0.5 * w, y0 + 0.60 * h), (x + q * 0.98 * w, y0 + 0.84 * h), (x + q * 0.94 * w, y0 + 0.97 * h), (x + q * 0.46 * w, y0 + 0.83 * h)], 2.1)
    for i in range(5):
        a = -0.36 + 0.18 * i
        s.line([(x + 60 * a, y0 + 0.90 * h), (x + 165 * a, y0 + 0.90 * h + rng.uniform(42, 74))], 1.9, shop.RED)
    s.measure((92, y0 + 6), (92, y0 + 0.86 * h), "", col=shop.RED)
    for i in range(7):
        written(s, 372, 690 - rng.uniform(0, 40) if i not in (3, 6) else 540, 560 + 54 * i, 25, rng, shop.INK, 1.5, rng.uniform(-0.006, 0.008))
    s.line([(372, 896), (470, 899), (536, 893)], 1.9, shop.RED)
    s.stain(640, 120, 54, k=0.24)
    s.smudge(110, 930, 34)
    a = crumple(s.done(), 6)
    d = np.hypot(s.xx - PAGES["note"][2] / 2, s.yy - 40)                           # rust has run into the paper round the nail
    k = (np.clip(1 - d / 34, 0, 1) ** 1.5 * 0.55)[..., None]
    return a * (1 - k) + a * np.array((0.62, 0.34, 0.16)) * k


def rust():
    n = RUST[2]
    c, f = old.cloud(n, n, 60, 3)[..., None], old.cloud(n, n, 9, 4)[..., None]
    a = np.array((0.30, 0.27, 0.26)) * (1 - c) + np.array((0.46, 0.24, 0.12)) * c
    return np.clip(a * (0.75 + 0.5 * f), 0, 1)


def png(a, name):
    im = bpy.data.images.new(name, a.shape[1], a.shape[0], alpha=True)
    im.colorspace_settings.name, im.alpha_mode = "Non-Color", "CHANNEL_PACKED"
    o = np.ones(a.shape[:2] + (4,), np.float32)
    o[..., :a.shape[2]] = np.clip(a, 0, 1)
    im.pixels.foreach_set(o[::-1].ravel())
    im.filepath_raw, im.file_format = os.path.join(TEX, name + ".png"), "PNG"
    im.save()
    print("LETTER", name, a.shape)
    return im


def page():
    """The empty page for the window: torn edge, folds, stains; the words are written by the game"""
    w, h = 1024, 1360
    s = shop.old.Sheet(w, h, (0.91, 0.855, 0.72), 91, folds=(("y", 0.334), ("y", 0.668), ("x", 0.5)))
    a = crumple(s.done(0.45), 9, 0.055)
    e = np.minimum(np.minimum(s.xx, w - s.xx), np.minimum(s.yy, h - s.yy))
    rough = 15 + 15 * (old.cloud(w, h, 110, 12) - 0.5) + 13 * (old.cloud(w, h, 22, 13) - 0.5) + 5 * (old.cloud(w, h, 5, 14, 2) - 0.5)
    g = np.random.default_rng(15)
    for _ in range(11):                                                            # small tears and a lost corner
        side, t, r = int(g.integers(4)), g.uniform(0.06, 0.94), g.uniform(9, 24)
        cx, cy = ((t * w, 0), (t * w, h), (0, t * h), (w, t * h))[side]
        rough = np.maximum(rough, 6 + r * 1.7 * np.clip(1 - np.hypot(s.xx - cx, s.yy - cy) / (r * 1.8), 0, 1) + 8 * (old.cloud(w, h, 14, 16) - 0.5) * (np.hypot(s.xx - cx, s.yy - cy) < r * 2))
    corner = 82 - ((w - s.xx) + (h - s.yy)) + 26 * (old.cloud(w, h, 30, 17) - 0.5)
    d = np.minimum(e - rough, -corner * 0.7)                                       # how far inside the paper
    brown = np.exp(-np.maximum(d, 0) / 34) * (0.55 + 0.5 * old.cloud(w, h, 70, 18))
    a = a * (1 - brown[..., None]) + a * np.array((0.72, 0.52, 0.31)) * brown[..., None]
    a = a + (np.exp(-((d - 3) / 2.2) ** 2) * 0.10)[..., None]                      # the light fibres of the tear
    for x, y, r, k in ((820, 210, 92, 0.22), (150, 1180, 66, 0.18)):               # rings of a cup, pale enough to write over
        q = np.hypot(s.xx - x, s.yy - y) + 12 * (old.cloud(w, h, 50, int(x)) - 0.5)
        m = (np.exp(-((q - r) / 4.5) ** 2) + 0.25 * np.clip((r - q) / 12, 0, 1)) * k
        a = a * (1 - m[..., None]) + a * np.array((0.60, 0.42, 0.24)) * m[..., None]
    return np.concatenate((np.clip(a, 0, 1), np.clip(d + 0.5, 0, 1)[..., None]), -1)


# ---------------------------------------------------------------- the paper itself
def sheet(name, w, h, page_, lift, nu, nv, seed):
    """w to the right, h up; lift(u, v) = how far it stands off, 0..1 from the lower left. Returns points (right, up, off), faces, uv"""
    g = np.random.default_rng(seed)
    P, F, uv = [], [], []
    px, py, pw, ph = page_
    tear = [np.convolve(g.uniform(-1, 1, 80), (0.25, 0.5, 0.25), "same") for _ in range(4)]
    for j in range(nv + 1):
        for i in range(nu + 1):
            u, v = i / nu, j / nv
            x, y = (u - 0.5) * w, (v - 0.5) * h
            x += 0.07 * (tear[0][j] * (i == 0) + tear[1][j] * (i == nu))
            y += 0.07 * (tear[2][i] * (j == 0) + tear[3][i] * (j == nv))
            P.append((x, y, lift(u, v)))
    for j in range(nv):
        for i in range(nu):
            n = j * (nu + 1) + i
            q = (n, n + 1, n + nu + 2, n + nu + 1)
            # the crease runs both ways, so the paper looks broken and not like cloth
            F += [(q[0], q[1], q[2]), (q[0], q[2], q[3])] if (i * 7 + j * 5 + seed) % 3 else [(q[0], q[1], q[3]), (q[1], q[2], q[3])]
    for f in F:
        for n in f:
            i, j = n % (nu + 1), n // (nu + 1)
            uv.append(((px + 3 + (pw - 6) * i / nu) / W, 1 - (py + 3 + (ph - 6) * (1 - j / nv)) / H))
    return P, F, uv


def bumps(seed, amp):
    n = old.cloud(64, 64, 15, seed, 3)
    return lambda u, v: amp * (n[min(63, int(v * 63)), min(63, int(u * 63))] - 0.5) * 2


def make(name, V, F, uv, flat):
    m = bpy.data.meshes.new(name)
    m.from_pydata([tuple(map(float, v)) for v in V], [], F)
    m.uv_layers.new(name="UVMap").data.foreach_set("uv", np.asarray(uv, np.float32).ravel())
    m.materials.append(bpy.data.materials.get("Paper") or bpy.data.materials.new("Paper"))
    m.polygons.foreach_set("use_smooth", [not flat] * len(m.polygons))
    m.update()
    o = bpy.data.objects.new(name, m)
    bpy.context.scene.collection.objects.link(o)
    return o


def cell_letter():
    b = bumps(3, 0.10)

    def lift(u, v):
        # folded in three and opened again: the outer parts stand up a little, one corner curls
        a = 1.05 * max(0, v - 0.667) / 0.333 + 0.60 * max(0, 0.333 - v) / 0.333
        ridge = 0.10 * math.exp(-((v - 0.667) / 0.02) ** 2) + 0.08 * math.exp(-((v - 0.333) / 0.02) ** 2)
        curl = 0.75 * max(0, (u + 1 - v) - 1.62) ** 1.5 * 3
        return a * (0.85 + 0.3 * u) + curl + b(u, v) - ridge
    P, F, uv = sheet("letter", 15, 21, PAGES["letter"], lift, 22, 30, 1)
    low = min(p[2] for p in P)
    return make("SM_CellLetter", [(y, -x, z - low + 0.03) for x, y, z in P], F, uv, False)


def workshop_note():
    b = bumps(8, 0.09)

    def lift(u, v):
        hang = 0.55 * (1 - v) ** 2                                                # it hangs from the nail: the lower edge stands off the board
        curl = 2.6 * max(0, (1 - v) + abs(u - 0.5) * 2 - 1.45) ** 1.7 + 1.1 * max(0, v + abs(u - 0.5) * 2 - 1.62) ** 1.6
        fold = -0.10 * math.exp(-((v - 0.5) / 0.02) ** 2) - 0.06 * math.exp(-((u - 0.5) / 0.02) ** 2)
        return 0.28 + hang + curl + fold + b(u, v) * min(1, abs(v - 0.96) * 6 + 0.2)
    P, F, uv = sheet("note", 20, 26, PAGES["note"], lift, 26, 34, 2)
    V = [(z, x, y) for x, y, z in P]
    # the nail: a shaft that goes into the board and a hammered head
    z0, n = 13 - 1.03, 12
    ring = lambda x, r, k=0.0: [(x + k * math.sin(3 * a), r * math.cos(a), z0 + r * math.sin(a)) for a in (i * 2 * math.pi / n for i in range(n))]
    base = len(V)
    prof = [(-0.4, 0.14), (0.62, 0.14), (0.62, 0.52), (0.76, 0.55), (0.88, 0.44), (0.93, 0.22)]
    for x, r in prof:
        V += ring(x, r, 0.015 if r > 0.3 else 0)
    V.append((0.94, 0, z0))
    uvn = lambda i, j: ((RUST[0] + 20 + 160 * i / n) / W, 1 - (RUST[1] + 20 + 160 * j / len(prof)) / H)
    for j in range(len(prof) - 1):
        for i in range(n):
            q = [(i, j), (i + 1, j), (i + 1, j + 1), (i, j + 1)]
            F.append(tuple(base + b_ * n + a_ % n for a_, b_ in q))
            uv += [uvn(*c) for c in q]
    for i in range(n):
        F.append((base + (len(prof) - 1) * n + i, base + (len(prof) - 1) * n + (i + 1) % n, len(V) - 1))
        uv += [uvn(i, 5), uvn(i + 1, 5), uvn(i + 0.5, 6)]
    return make("SM_WorkshopNote", V, F, uv, False)


def save(o):
    bpy.ops.object.select_all(action="DESELECT")
    o.select_set(True)
    bpy.context.view_layer.objects.active = o
    bpy.ops.export_scene.fbx(filepath=os.path.join(OUT, o.name + ".fbx"), use_selection=True, apply_scale_options="FBX_SCALE_UNITS", axis_forward="X", axis_up="Z",
                             mesh_smooth_type="FACE", use_mesh_modifiers=False, bake_anim=False, add_leaf_bones=False)
    print("LETTER", o.name, sum(len(p.vertices) - 2 for p in o.data.polygons), "triangles", [round(x, 2) for x in o.dimensions])


def look(a, b, im):
    s = bpy.context.scene
    ids = [i.identifier for i in bpy.types.RenderSettings.bl_rna.properties["engine"].enum_items]
    s.render.engine = next(x for x in ("BLENDER_EEVEE", "BLENDER_EEVEE_NEXT") if x in ids)
    s.view_settings.view_transform = "Standard"
    m = bpy.data.materials["Paper"]
    m.use_nodes = True
    T = m.node_tree
    p, i = next(n for n in T.nodes if n.type == "BSDF_PRINCIPLED"), T.nodes.new("ShaderNodeTexImage")
    im.colorspace_settings.name = "sRGB"
    i.image = im
    p.inputs["Roughness"].default_value = 0.9
    T.links.new(i.outputs[0], p.inputs["Base Color"])
    s.world = bpy.data.worlds.new("w")
    s.world.use_nodes = True
    next(n for n in s.world.node_tree.nodes if n.type == "BACKGROUND").inputs[0].default_value = (0.25, 0.27, 0.3, 1)
    b.location = (0, 60, 13)
    board = bpy.data.materials.new("board")
    board.diffuse_color = (0.2, 0.12, 0.07, 1)
    board.use_nodes = True
    next(n for n in board.node_tree.nodes if n.type == "BSDF_PRINCIPLED").inputs["Base Color"].default_value = (0.16, 0.10, 0.06, 1)
    for size, loc in (((60, 200, 1), (0, 30, -0.5)), ((1, 60, 60), (-0.5, 60, 20))):
        bpy.ops.mesh.primitive_cube_add(size=1, location=loc)
        bpy.context.object.scale = size
        bpy.context.object.data.materials.append(board)
    sun = bpy.data.objects.new("sun", bpy.data.lights.new("sun", "SUN"))
    sun.data.energy = 2.6
    s.collection.objects.link(sun)
    cam = bpy.data.objects.new("cam", bpy.data.cameras.new("cam"))
    s.collection.objects.link(cam)
    s.camera = cam
    s.render.resolution_x, s.render.resolution_y = 900, 1000
    for name, pos, to, light in (("letter_top", (-6, 0, 42), (0, 0, 0), (0.5, -0.6, -0.6)), ("letter_low", (-28, 14, 14), (0, 0, 0.5), (0.5, -0.6, -0.5)), ("note", (48, 60, 14), (0, 60, 13), (-0.6, 0.5, -0.6)), ("note_side", (24, 84, 20), (0, 60, 13), (-0.6, 0.5, -0.6))):
        cam.location = pos
        cam.rotation_euler = (Vector(to) - Vector(pos)).to_track_quat("-Z", "Y").to_euler()
        if name == "letter_top":
            cam.rotation_euler = (0, 0, -math.pi / 2)
            cam.location = (0, 0, 42)
        sun.rotation_euler = Vector(light).to_track_quat("-Z", "Y").to_euler()
        s.render.filepath = os.path.join(LOOK, "lt_" + name + ".png")
        bpy.ops.render.render(write_still=True)


if __name__ == "__main__":
    bpy.ops.wm.read_factory_settings(use_empty=True)
    bpy.context.scene.unit_settings.scale_length = 0.01                           # everything here is in cm
    os.makedirs(TEX, exist_ok=True)
    full = np.ones((H, W, 3)) * np.array(PALE) * 0.9
    for k_, fn in (("letter", letter), ("note", note)):
        x_, y_, w_, h_ = PAGES[k_]
        full[y_:y_ + h_, x_:x_ + w_] = fn()
    full[RUST[1]:RUST[1] + RUST[3], RUST[0]:RUST[0] + RUST[2]] = rust()
    paper, _ = png(full, "T_CellLetter_BC"), png(page(), "T_Letter_Page")
    A, B = cell_letter(), workshop_note()
    save(A)
    save(B)
    if LOOK:
        look(A, B, paper)
