"""
G-109: the tiles of the Okey table: one atlas with every face and the mesh of one tile.

  blender -b --python-exit-code 1 --python Tools/Blender/build_okey_tiles_g109.py [-- sheet | mesh]      (nothing after -- = both)
  python Tools/Blender/build_okey_tiles_g109.py preview <png> <tile width in pixels> 0,0 1,5 13,0 ...    (column,row: the drawing alone, not aged)

SourceArt/Art/Props/Okey/T_OkeyTiles.png      2048 x 1024, 14 columns x 4 rows. Row = red, black, blue, yellow; column = 1..13.
                                              Column 13: row 0 = the false joker, rows 1..3 = blank ivory (sides, back and closed tiles use row 1).
SourceArt/Art/Props/Okey/SM_OkeyTile.fbx      4.0 x 2.9 x 1.1 cm, the top of the picture at +X, its right side at +Y (Unreal), face at +Z, origin in the middle of the back
SourceArt/Art/Props/Okey/SM_OkeyTile_LOD1.fbx the same with fewer corners

Same way as build_playing_cards_g08.py: SVG (290 x 400 units, 100 units = 1 cm), photographed by headless Edge at twice the size of the sheet.
The cut of the numbers, the paint in them and the wear are made here with numpy.
"""
import math
import os
import sys
import tempfile

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import build_playing_cards_g08 as cards

OUT = os.path.normpath(os.path.join(cards.HERE, "..", "..", "SourceArt", "Art", "Props", "Okey"))
W, H, COLS, ROWS, SHEET = 290, 400, 14, 4, (2048, 1024)
IVORY = "#efe4c8"
INKS = ("#bf1512", "#15120f", "#154bb4", "#e39a00")                                       # red, black, blue, yellow (amber: lighter yellows drown in the ivory, darker ones look red in the cell)
LX, LY, T = 4.0, 2.9, 1.1
cards.W, cards.H, cards.PAPER = W, H, IVORY


# --- the faces -------------------------------------------------------------------------------------------------------------------------------

def number(n, ink):
    """as big as the tile allows: 25 pixels on the screen have to be enough"""
    if n < 10:
        size, base = 300, 246
        o = '<text x="145" y="%d" font-family="Arial Black" font-weight="900" font-size="%d" text-anchor="middle" fill="%s">%d</text>' % (base, size, ink, n)
    else:
        o = '<g transform="translate(145,246) scale(%.3f,1)"><text font-family="Arial Black" font-weight="900" font-size="300" text-anchor="middle" letter-spacing="-22" x="-11" fill="%s" stroke="%s" stroke-width="5">%d</text></g>' % (.705 if n == 11 else .655, ink, ink, n)
    if n in (6, 9):                                                                       # which way up
        o += '<rect x="80" y="266" width="130" height="18" rx="9" fill="%s"/>' % ink
    return o


def mark(ink, y=333):
    return '<circle cx="145" cy="%d" r="25" fill="none" stroke="%s" stroke-width="13"/><circle cx="145" cy="%d" r="6.5" fill="%s"/>' % (y, ink, y, ink)


def false_joker():
    """a flower of all four colours, no number"""
    petal = "M0,-16 C-46,-52 -52,-104 0,-146 C52,-104 46,-52 0,-16Z"
    leaf = "M0,-34 C-15,-58 -14,-86 0,-106 C14,-86 15,-58 0,-34Z"
    o = "".join('<path d="%s" fill="%s" transform="rotate(%d) scale(%s)"/>' % (petal, INKS[i], 90 * i, "1,1.02" if i % 2 == 0 else "1,.80") for i in range(4))
    o += "".join('<path d="%s" fill="#2f6a3c" transform="rotate(%d) scale(1.05)"/>' % (leaf, a) for a in (44, 136, 224, 316))
    o += "".join('<path d="M0,-52 C-10,-72 -11,-92 0,-112 C11,-92 10,-72 0,-52Z" fill="%s" transform="rotate(%d) scale(%s)"/>' % (IVORY, 90 * i, "1,1.02" if i % 2 == 0 else "1,.80") for i in range(4))
    o += '<circle r="19" fill="%s"/><circle r="11" fill="%s"/>' % (IVORY, INKS[1])
    return '<g transform="translate(145,200)">%s</g>' % o


def face(col, row):
    if col == 13:
        return false_joker() if row == 0 else ""
    return number(col + 1, INKS[row]) + mark(INKS[row])


# --- the sheet: cut, painted, used ------------------------------------------------------------------------------------------------------------

def noise(rng, h, w, cells):
    """smooth random field 0..1, about `cells` hills over the width of a tile"""
    import numpy as np
    X, Y = np.meshgrid((np.arange(w) + .5) / w * cells, (np.arange(h) + .5) / h * cells * H / W)
    a = rng.uniform(.3, 1.2)
    x, y = X * math.cos(a) - Y * math.sin(a), X * math.sin(a) + Y * math.cos(a)
    x, y = x - x.min(), y - y.min()
    ix, iy = x.astype(int), y.astype(int)
    g = rng.random((iy.max() + 2, ix.max() + 2))
    fx, fy = x - ix, y - iy
    fx, fy = fx * fx * (3 - 2 * fx), fy * fy * (3 - 2 * fy)
    return (g[iy, ix] * (1 - fx) + g[iy, ix + 1] * fx) * (1 - fy) + (g[iy + 1, ix] * (1 - fx) + g[iy + 1, ix + 1] * fx) * fy


def soft(a, cm):
    """gaussian blur, width in cm on the tile (the pixels of the sheet are not square)"""
    import numpy as np
    for axis, size in ((0, LX), (1, LY)):
        s = cm / size * a.shape[axis]
        n = int(3 * s) + 1
        k = np.exp(-.5 * (np.arange(-n, n + 1) / s) ** 2)
        k /= k.sum()
        pad = [(n, n) if i == axis else (0, 0) for i in range(2)]
        a = np.apply_along_axis(lambda v: np.convolve(v, k, "valid"), axis, np.pad(a, pad, "edge"))
    return a


def used(img, seed):
    """img: rows x columns x 3, sRGB 0..1, the clean drawing. Ivory melamine with cut and painted numbers, handled for years."""
    import numpy as np
    rng = np.random.default_rng(seed)
    h, w = img.shape[:2]
    smooth = lambda v, a, b: (lambda q: q * q * (3 - 2 * q))(np.clip((v - a) / (b - a), 0, 1))
    X, Y = np.meshgrid((np.arange(w) + .5) / w * LY, (np.arange(h) + .5) / h * LX)          # cm, from the left and from the top
    base = np.array([int(IVORY[i:i + 2], 16) / 255 for i in (1, 3, 5)])
    ink = smooth(np.abs(img - base).max(axis=2), .10, .30)
    big, mid, small, fine = noise(rng, h, w, 2.0), noise(rng, h, w, 6), noise(rng, h, w, 21), noise(rng, h, w, 55)
    # the ivory: yellowed in clouds, a little marbled
    ivory = base * rng.uniform(.985, 1.0) * (1 - np.array([.012, .030, .075]) * (.25 + .75 * smooth(big * .7 + mid * .3, .25, .8))[..., None])
    ivory = ivory * (1 + .022 * (small - .5) + .014 * (fine - .5))[..., None]
    qx, qy = np.abs(X - LY / 2) - (LY / 2 - .40), np.abs(Y - LX / 2) - (LX / 2 - .40)
    edge = -(np.hypot(np.maximum(qx, 0), np.maximum(qy, 0)) + np.minimum(np.maximum(qx, qy), 0) - .40)      # cm from the edge of the tile with its round corners
    dirt = (1 - smooth(edge, .02, .10 + .16 * mid)) * (.55 + .45 * small)                    # hands: along the edge
    ivory = ivory * (1 - np.array([.20, .27, .36]) * dirt[..., None])
    corner = np.hypot(np.minimum(X, LY - X), np.minimum(Y, LX - Y))
    ivory = ivory * (1 - np.array([.06, .09, .14]) * ((1 - smooth(corner, .2, .9 + .4 * mid)) * (.4 + .6 * small))[..., None])
    for _ in range(rng.integers(5, 9)):                                                   # hair scratches from the table
        a, ln = rng.normal(math.pi / 2, .7), rng.uniform(.4, 1.6)
        px, py = rng.uniform(.2, 2.7), rng.uniform(.2, 3.8)
        u, v = (X - px) * math.cos(a) + (Y - py) * math.sin(a), -(X - px) * math.sin(a) + (Y - py) * math.cos(a) + .012 * (mid - .5)
        ivory = ivory * (1 - .11 * (np.exp(-(v / .011) ** 2) * smooth(ln / 2 - np.abs(u), 0, .15) * smooth(small, .25, .55))[..., None])
    # the cut: paint lies deeper, dark along its edge, dirt has settled round it
    B = soft(ink, .042)
    wall = np.clip(ink * (1 - B) * 2.0, 0, 1)                                               # inside, near the edge
    up = np.gradient(soft(ink, .030), axis=0) * (h / LX) * .030                             # > 0 where the cut begins below its upper edge
    paint = img * (1 - .10 * smooth(mid * .6 + small * .4, .45, .75))[..., None]             # uneven coat
    rub = smooth(small * .55 + fine * .45, .70, .80) * rng.uniform(.25, .6)
    paint = paint + (base * .86 - paint) * (rub * .5)[..., None]                              # paint gone in specks
    paint = paint * (1 - .46 * wall - .22 * np.clip(up * 2, 0, 1) * wall)[..., None] + (.10 * np.clip(-up * 2, 0, 1) * wall)[..., None]
    lip = np.clip((1 - ink) * B * 2.0, 0, 1)
    ivory = ivory * (1 - np.array([.10, .13, .17]) * (lip * (.5 + .5 * mid))[..., None])
    ivory = ivory + (.05 * lip * np.clip(-up * 3, 0, 1))[..., None]                          # the lower lip catches the light
    out = ivory * (1 - ink[..., None]) + paint * ink[..., None]
    if rng.random() < .45:                                                                # a chipped corner
        cx, cy, r = rng.choice([.06, LY - .06]), rng.choice([.06, LX - .06]), rng.uniform(.16, .30)
        d = np.hypot(X - cx, Y - cy) + .10 * (small - .5)
        chip = 1 - smooth(d, r * .82, r)
        out = out * (1 - .16 * (smooth(d, r * .6, r) * chip)[..., None]) * (1 - np.array([.03, .06, .11]) * chip[..., None])
    return np.clip(out, 0, 1)


def sheet():
    import hashlib

    import bpy
    import numpy as np
    k, (sw, sh) = 2, SHEET
    cw, ch = sw * k / COLS, sh * k / ROWS
    cells = [(face(c, r), c * cw, r * ch, cw, ch) for r in range(ROWS) for c in range(COLS)]
    raw = os.path.join(tempfile.gettempdir(), "rocketyard_okey_%s.png" % hashlib.md5(repr(cells).encode()).hexdigest()[:12])     # the photo of an unchanged drawing is used again
    if not os.path.exists(raw):
        cards.shoot(cells, raw, sw * k, sh * k)
    im = bpy.data.images.load(raw)
    assert tuple(im.size) == (sw * k, sh * k), tuple(im.size)
    im.colorspace_settings.name = "Non-Color"
    a = np.empty(sw * k * sh * k * 4, np.float32)
    im.pixels.foreach_get(a)
    bpy.data.images.remove(im)
    a = a.reshape(sh * k, sw * k, 4)[::-1, :, :3].astype(np.float64)
    for r in range(ROWS):
        for c in range(COLS):
            x0, x1, y0, y1 = round(c * sw * k / COLS), round((c + 1) * sw * k / COLS), r * sh * k // ROWS, (r + 1) * sh * k // ROWS
            a[y0:y1, x0:x1] = used(a[y0:y1, x0:x1], 1090 + 14 * r + c)
    a = a.reshape(sh, k, sw, k, 3).mean(axis=(1, 3))
    os.makedirs(OUT, exist_ok=True)
    out = bpy.data.images.new("T_OkeyTiles", sw, sh, alpha=False)
    out.colorspace_settings.name = "Non-Color"
    px = np.ones((sh, sw, 4), np.float32)
    px[..., :3] = a[::-1]
    out.pixels.foreach_set(px.ravel())
    out.filepath_raw, out.file_format = os.path.join(OUT, "T_OkeyTiles.png"), "PNG"
    out.save()
    print("[G109] sheet", out.filepath_raw, os.path.getsize(out.filepath_raw))


# --- the mesh of one tile --------------------------------------------------------------------------------------------------------------------

def tile_mesh(name, seg, under):
    """seg: pieces of a round corner; under: the edge of the back is round too"""
    import bpy
    from mathutils import Vector
    R, b1, b0 = .36, .13, .11
    ring = []                                                                              # corner middle and direction, counterclockwise in Unreal axes seen from above
    for sx, sy, a0 in ((1, 1, 0), (-1, 1, 90), (-1, -1, 180), (1, -1, 270)):
        for i in range(seg + 1):
            a = math.radians(a0 + 90 * i / seg)
            ring.append((sx * (LX / 2 - R), sy * (LY / 2 - R), math.cos(a), math.sin(a)))
    n = len(ring)
    levels = [(b1, T, "up"), (0, T - b1, "out")] + ([(0, b0, "out"), (b0, 0, "down")] if under else [(0, 0, "out")])
    verts, normal = [], []
    for inset, z, way in levels:
        for cx, cy, dx, dy in ring:
            verts.append(((cx + dx * (R - inset)) / 100, -(cy + dy * (R - inset)) / 100, z / 100))                   # Blender's y is Unreal's -y
            normal.append(Vector((0, 0, 1)) if way == "up" else Vector((0, 0, -1)) if way == "down" else Vector((dx, -dy, 0)))
    zig = cards.zip_strip(n)
    last = (len(levels) - 1) * n
    faces, kind = [tuple(reversed(f)) for f in zig], ["face"] * len(zig)
    for l in range(len(levels) - 1):
        for i in range(n):
            j = (i + 1) % n
            faces.append((l * n + i, l * n + j, (l + 1) * n + j, (l + 1) * n + i))
            kind.append("face" if l == 0 else "side")
    faces += [tuple(last + i for i in f) for f in zig]
    kind += ["back"] * len(zig)
    me = bpy.data.meshes.new(name)
    me.from_pydata(verts, [], faces)
    uv, col = me.uv_layers.new(name="UVMap"), me.color_attributes.new("Col", "BYTE_COLOR", "CORNER")
    loops = [None] * len(me.loops)
    for p in me.polygons:
        p.use_smooth = True
        k = kind[p.index]
        long_side = abs(p.normal.y) > abs(p.normal.x)
        for li in p.loop_indices:
            vi = me.loops[li].vertex_index
            v = me.vertices[vi].co * 100
            x, y, z = v.x, -v.y, v.z
            right, up = y / LY + .5, x / LX + .5
            if k == "back":
                right = 1 - right
            if k == "side":                                                               # the blank cell at its true size, its dirty border at the back's edge
                right, up = (z / LY + .01, up) if long_side else (right, z / LX + .01)
            uv.data[li].uv = (right, up)
            col.data[li].color_srgb = (1 if k == "face" else 0, 1 if k == "side" else 0, 0, 1)
            loops[li] = normal[vi] if k != "back" else Vector((0, 0, -1))
    me.normals_split_custom_set(loops)
    me.materials.append(bpy.data.materials.get("M_OkeyTile") or bpy.data.materials.new("M_OkeyTile"))
    ob = bpy.data.objects.new(name, me)
    bpy.context.collection.objects.link(ob)
    for p in me.polygons:
        out = Vector(p.center) - Vector((0, 0, T / 200))
        assert p.normal.dot(Vector((out.x * .2, out.y * .2, out.z)) if kind[p.index] != "side" else Vector((out.x, out.y, 0))) > 0, ("looks inwards", p.index)
    return ob


def mesh():
    import bpy
    os.makedirs(OUT, exist_ok=True)
    bpy.ops.wm.read_factory_settings(use_empty=True)
    for name, seg, under in (("SM_OkeyTile", 2, True), ("SM_OkeyTile_LOD1", 1, False)):
        ob = tile_mesh(name, seg, under)
        bpy.ops.object.select_all(action="DESELECT")
        ob.select_set(True)
        bpy.context.view_layer.objects.active = ob
        bpy.ops.export_scene.fbx(filepath=os.path.join(OUT, name + ".fbx"), use_selection=True, apply_scale_options="FBX_SCALE_UNITS", axis_forward="X", axis_up="Z", mesh_smooth_type="FACE",
                                 use_mesh_modifiers=True, add_leaf_bones=False, bake_anim=False, colors_type="LINEAR")
        print("[G109] mesh", name, "triangles", sum(len(p.vertices) - 2 for p in ob.data.polygons))


if __name__ == "__main__":
    a = sys.argv
    if len(a) > 2 and a[1] == "preview":
        cw, names = int(a[3]), [tuple(int(v) for v in n.split(",")) for n in a[4:]]
        ch, per = round(cw * H / W), 14
        cells = [(face(*n), 10 + (cw + 6) * (i % per), 10 + (ch + 6) * (i // per), cw, ch) for i, n in enumerate(names)]
        cards.shoot(cells, a[2], 20 + (cw + 6) * min(per, len(names)), 20 + (ch + 6) * ((len(names) + per - 1) // per), "#5a1c1c")
    else:
        todo = a[a.index("--") + 1:] if "--" in a else []
        if not todo or "sheet" in todo:
            sheet()
        if not todo or "mesh" in todo:
            mesh()
