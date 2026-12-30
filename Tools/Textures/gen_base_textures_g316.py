"""
G-316 - the first-week surface textures that are still seen in the game, drawn again.

  T_Dorm_WoodWorn   (BC, N, R)  planks: dice dealer's table, washed-up barrel ...
  T_Dorm_RustyIron  (BC, N, R)  hoops, legs, fittings
  T_Dorm_Galvanized (BC, N, R)  zinc sheet
  T_Dorm_ConcreteFloor_BC, T_Dorm_ConcretePeeling_BC   (yard paint lines)

Same names, same colours and same plank layout as before (6 planks across the tile),
so nothing has to be unwrapped again; only the picture is richer: 1024 px, grain that
bends around knots, worn edges, nail heads, layered rust with pits, zinc flakes.
Everything tiles.

Run (plain Python with numpy, Blender's own is fine):
    python Tools/Textures/gen_base_textures_g316.py <out folder>
then  Tools/UE5/import_base_textures_g316.py  puts them into the project.
"""
import os
import struct
import sys
import zlib

import numpy as np

S = 1024


def rgb(h):
    h = h.lstrip("#")
    return np.array([int(h[i:i + 2], 16) for i in (0, 2, 4)], np.float32) / 255.0


def save(arr, path, srgb):
    a = np.clip(arr, 0.0, 1.0)
    if a.ndim == 2:
        a = np.repeat(a[..., None], 3, 2)
    if srgb:
        a = np.where(a <= 0.0031308, a * 12.92, 1.055 * np.power(a, 1 / 2.4) - 0.055)
    b = (np.clip(a, 0, 1) * 255.0 + 0.5).astype(np.uint8)
    raw = b"".join(b"\x00" + b[y].tobytes() for y in range(b.shape[0]))

    def chunk(t, d):
        return struct.pack(">I", len(d)) + t + d + struct.pack(">I", zlib.crc32(t + d) & 0xFFFFFFFF)

    with open(path, "wb") as f:
        f.write(b"\x89PNG\r\n\x1a\n" + chunk(b"IHDR", struct.pack(">IIBBBBB", b.shape[1], b.shape[0], 8, 2, 0, 0, 0))
                + chunk(b"IDAT", zlib.compress(raw, 9)) + chunk(b"IEND", b""))


def lin(h):
    """sRGB hex -> linear colour (all mixing is done in linear, saved back as sRGB)."""
    c = rgb(h)
    return np.where(c <= 0.04045, c / 12.92, np.power((c + 0.055) / 1.055, 2.4)).astype(np.float32)


def vnoise(gx, gy, seed, x=None, y=None):
    """Tileable value noise; x, y in 0..1 (may be warped), period 1."""
    rng = np.random.default_rng(seed)
    base = rng.random((gy, gx)).astype(np.float32)
    if x is None:
        y, x = np.mgrid[0:S, 0:S].astype(np.float32) / S
    fx, fy = x * gx, y * gy
    x0, y0 = np.floor(fx).astype(int), np.floor(fy).astype(int)
    u, v = fx - x0, fy - y0
    u, v = u * u * (3 - 2 * u), v * v * (3 - 2 * v)
    x0, y0, x1, y1 = x0 % gx, y0 % gy, (x0 + 1) % gx, (y0 + 1) % gy
    return (base[y0, x0] * (1 - u) + base[y0, x1] * u) * (1 - v) + (base[y1, x0] * (1 - u) + base[y1, x1] * u) * v


def fbm(g, seed, octaves=5, x=None, y=None, sx=1, sy=1):
    acc, amp, tot = 0.0, 0.5, 0.0
    for i in range(octaves):
        acc = acc + amp * vnoise(g * sx * 2 ** i, g * sy * 2 ** i, seed + 31 * i, x, y)
        tot += amp
        amp *= 0.5
    return acc / tot


def cells(n, seed, x=None, y=None):
    """Tileable Voronoi: (distance to nearest point, distance to second, id of nearest), n x n cells."""
    rng = np.random.default_rng(seed)
    px = rng.random((n, n)).astype(np.float32)
    py = rng.random((n, n)).astype(np.float32)
    if x is None:
        y, x = np.mgrid[0:S, 0:S].astype(np.float32) / S
    fx, fy = x * n, y * n
    cx, cy = np.floor(fx).astype(int), np.floor(fy).astype(int)
    d1 = np.full(fx.shape, 9.0, np.float32)
    d2 = np.full(fx.shape, 9.0, np.float32)
    idn = np.zeros(fx.shape, np.int32)
    for oy in (-1, 0, 1):
        for ox in (-1, 0, 1):
            ix, iy = cx + ox, cy + oy
            wx, wy = ix % n, iy % n
            d = np.hypot(ix + px[wy, wx] - fx, iy + py[wy, wx] - fy)
            closer = d < d1
            d2 = np.where(closer, d1, np.minimum(d2, d))
            idn = np.where(closer, wy * n + wx, idn)
            d1 = np.where(closer, d, d1)
    return d1, d2, idn


def mix(a, b, t):
    t = np.clip(t, 0.0, 1.0)
    if t.ndim == 2:
        t = t[..., None]
    return a * (1 - t) + b * t


def step(a, b, x):
    t = np.clip((x - a) / (b - a), 0.0, 1.0)
    return t * t * (3 - 2 * t)


def normal(h, strength):
    dx = (np.roll(h, -1, 1) - np.roll(h, 1, 1)) * strength * S / 512.0
    dy = (np.roll(h, -1, 0) - np.roll(h, 1, 0)) * strength * S / 512.0
    n = np.stack([-dx, dy, np.ones_like(h)], -1)
    n /= np.linalg.norm(n, axis=-1, keepdims=True)
    return n * 0.5 + 0.5


def grid():
    y, x = np.mgrid[0:S, 0:S].astype(np.float32) / S
    return x, y


def wood(out):
    x, y = grid()
    planks = 6
    row = np.floor(y * planks).astype(int)
    v = y * planks - row                       # 0..1 across one plank
    rng = np.random.default_rng(7016)
    tone = rng.uniform(-1, 1, planks).astype(np.float32)[row]
    shift = rng.uniform(0, 1, planks).astype(np.float32)[row]
    xs = (x + shift) % 1.0

    # knots: two or three per tile, the grain flows around them
    bend = np.zeros_like(x)
    knot = np.zeros_like(x)
    for kx, kp, kv, r in ((0.18, 1, 0.55, 0.050), (0.63, 3, 0.40, 0.040), (0.86, 4, 0.62, 0.055), (0.40, 5, 0.35, 0.035)):
        dx = (x - kx + 0.5) % 1.0 - 0.5
        dv = (v - kv) / planks
        on = (row == kp)
        d = np.hypot(dx, dv * 2.2)
        bend += on * np.sign(dv) * np.exp(-(d / (r * 2.2)) ** 2) * 0.22
        knot = np.maximum(knot, on * (1 - step(r * 0.30, r * 0.62, d)))
        knot = np.maximum(knot, on * 0.45 * (1 - np.abs(step(r * 0.62, r * 0.95, d) * 2 - 1)) * (d < r))

    warp = fbm(3, 7020, 3, xs, y) - 0.5
    gv = v + bend + warp * 0.20
    # long fibres: stretched along the plank
    fibre = fbm(2, 7030, 5, xs, (row + gv) / planks, sx=1, sy=planks * 10)
    rings = 0.5 + 0.5 * np.sin((gv * 9.0 + fbm(2, 7040, 3, xs, y) * 5.0 + tone * 3.0) * 6.2832)
    rings = step(0.25, 0.95, rings)
    grain = fibre * 0.6 + rings * 0.4
    fine = fbm(4, 7050, 4, xs, y, sx=1, sy=40)
    broad = fbm(3, 7060, 3)

    gap_w = 0.045
    edge = np.minimum(v, 1 - v)
    gap = 1 - step(gap_w * 0.35, gap_w, edge)
    worn = step(0.20, 0.0, edge - gap_w) * (0.55 + 0.45 * fbm(6, 7070, 3))   # paler, rubbed plank edges
    # butt joints: each plank is cut once along its length
    jx = (xs - 0.5)
    joint = (np.abs(jx) < 0.0035).astype(np.float32)
    # checks: thin dark splits along the grain
    split = step(0.80, 0.86, fbm(2, 7080, 4, xs, (row + gv) / planks, sx=1, sy=planks * 5)) * step(0.55, 0.75, fbm(5, 7090, 2))

    c_dark, c_mid, c_pale, c_grey = lin("#4A3320"), lin("#7C5A3C"), lin("#A08260"), lin("#8C8272")
    col = mix(c_dark, c_mid, grain * 0.85 + 0.10)
    col = mix(col, c_pale, step(0.55, 0.95, grain) * 0.55 + worn * 0.55)
    col = mix(col, c_grey, step(0.50, 0.85, broad) * 0.30)                    # sun-bleached patches
    col = col * (1.0 + tone[..., None] * 0.13) * (0.90 + fine[..., None] * 0.20)
    col = mix(col, c_dark * 0.45, knot * 0.85)
    col = mix(col, c_dark * 0.35, np.clip(split * 0.8 + joint * 0.9, 0, 1))
    col = mix(col, c_dark * 0.22, gap)

    # nail heads beside every joint, with a rust tear below
    h = grain * 0.30 + fine * 0.18 - knot * 0.15 - split * 0.35 - joint * 0.5 - gap * 0.9 + worn * 0.05
    rough = 0.80 + (1 - grain) * 0.10 - worn * 0.10 + gap * 0.08
    for side in (-0.022, 0.022):
        for nv in (0.24, 0.76):
            d = np.hypot((jx - side), (v - nv) / planks)
            head = 1 - step(0.0042, 0.0058, d)
            tear = np.exp(-((jx - side) / 0.004) ** 2) * step(0.0, 0.06, (v - nv) / planks) * step(0.11, 0.02, (v - nv) / planks) * (v > nv)
            col = mix(col, lin("#5A3320"), tear * 0.55)
            col = mix(col, lin("#3A3634"), head)
            col = mix(col, lin("#8A8580"), head * (1 - step(0.0, 0.003, np.hypot(jx - side + 0.0012, (v - nv) / planks + 0.0012))))
            h = h + head * 0.25
            rough = rough * (1 - head) + head * 0.45

    save(col, os.path.join(out, "T_Dorm_WoodWorn_BC.png"), True)
    save(normal(h, 3.2), os.path.join(out, "T_Dorm_WoodWorn_N.png"), False)
    save(np.clip(rough, 0.4, 0.96), os.path.join(out, "T_Dorm_WoodWorn_R.png"), False)


def rusty_iron(out):
    x, y = grid()
    wx = x + (fbm(3, 3010, 3) - 0.5) * 0.10
    wy = y + (fbm(3, 3020, 3) - 0.5) * 0.10
    big = fbm(3, 3030, 5, wx, wy)
    mid = fbm(8, 3040, 4, wx, wy)
    fine = fbm(40, 3050, 3)
    drip = fbm(2, 3060, 4, x, y, sx=14, sy=1)                 # runs down the tile

    rust = step(0.40, 0.62, big * 0.65 + mid * 0.35 + (drip - 0.5) * 0.25)   # where the iron has gone orange
    deep = step(0.55, 0.75, mid * 0.6 + big * 0.4) * rust                     # the thick, flaky middle of a patch
    d1, d2, _ = cells(60, 3070, wx, wy)
    pit = (1 - step(0.08, 0.22, d1)) * step(0.45, 0.65, fbm(6, 3080, 2))       # small pits
    f1, f2, fid = cells(11, 3090, wx, wy)
    flake_edge = (1 - step(0.0, 0.05, f2 - f1)) * deep                         # cracked scale
    flake_tone = ((fid * 37 % 17) / 16.0 - 0.5) * deep

    c_iron, c_metal = lin("#473B35"), lin("#65686B")
    c_r1, c_r2, c_r3 = lin("#6B3A22"), lin("#A65B2B"), lin("#BF7E3A")
    col = mix(c_iron, c_metal, step(0.45, 0.8, fine) * 0.35 + step(0.6, 0.9, 1 - big) * 0.25)
    col = mix(col, c_r1, rust * 0.9)
    col = mix(col, c_r2, deep * (0.45 + mid * 0.4))
    col = mix(col, c_r3, step(0.62, 0.85, fine) * deep * 0.6)                  # bright powdery specks
    col = col * (1.0 + flake_tone[..., None] * 0.35)
    col = mix(col, c_r1 * 0.45, np.clip(flake_edge * 0.75 + pit * 0.8, 0, 1))
    # the rim of every rust patch is darker, like a stain creeping out
    rim = rust * (1 - rust) * 4.0
    col = mix(col, c_iron * 0.6, rim * 0.5)
    col = col * (0.88 + fine[..., None] * 0.24)

    h = big * 0.25 + deep * 0.30 + flake_tone * 0.5 - flake_edge * 0.45 - pit * 0.5 + fine * 0.12
    rough = 0.52 + rust * 0.28 + deep * 0.10 + pit * 0.08 - step(0.6, 0.9, fine) * (1 - rust) * 0.15
    save(col, os.path.join(out, "T_Dorm_RustyIron_BC.png"), True)
    save(normal(h, 3.4), os.path.join(out, "T_Dorm_RustyIron_N.png"), False)
    save(np.clip(rough, 0.3, 0.97), os.path.join(out, "T_Dorm_RustyIron_R.png"), False)


def galvanized(out):
    x, y = grid()
    wx = x + (fbm(4, 6010, 3) - 0.5) * 0.06
    wy = y + (fbm(4, 6020, 3) - 0.5) * 0.06
    d1, d2, cid = cells(34, 6030, wx, wy)                      # zinc flakes ("spangle")
    rnd = (cid * 2654435761 % 1000) / 999.0
    ang = rnd * 3.1416
    # every flake is brushed in its own direction: that is what makes zinc glitter
    streak = 0.5 + 0.5 * np.sin((np.cos(ang) * x + np.sin(ang) * y) * 6.2832 * 110.0 + rnd * 40.0)
    streak = streak * (0.6 + 0.4 * fbm(30, 6040, 2))
    border = 1 - step(0.0, 0.05, d2 - d1)
    big = fbm(3, 6050, 4)
    fine = fbm(48, 6060, 3)
    drip = fbm(2, 6070, 4, x, y, sx=16, sy=1)
    white = step(0.58, 0.80, fbm(5, 6080, 4))                  # chalky white bloom of old zinc
    rust = step(0.60, 0.74, big * 0.55 + drip * 0.45) * step(0.3, 0.6, fbm(7, 6090, 3))
    dent = fbm(2, 6100, 2)

    c_zinc, c_dark, c_hi, c_rust, c_white = lin("#8B9296"), lin("#5F666A"), lin("#ADB5B8"), lin("#7C472B"), lin("#B9BDB8")
    col = mix(c_dark, c_hi, rnd * 0.75 + 0.1)
    col = mix(col, c_zinc, 0.62)
    col = mix(col, c_hi * 1.05, streak * 0.22)
    col = mix(col, c_dark * 0.9, border * 0.25)
    col = mix(col, c_white, white * 0.45)
    col = mix(col, c_rust, rust * 0.85)
    col = mix(col, lin("#A65B2B"), rust * step(0.6, 0.9, fine) * 0.5)
    col = col * (0.90 + big[..., None] * 0.14 + fine[..., None] * 0.08)

    h = dent * 0.45 + rnd * 0.05 - border * 0.10 + rust * 0.20 + fine * 0.05
    rough = 0.36 + (1 - rnd) * 0.14 + white * 0.25 + rust * 0.40 + border * 0.05 - streak * 0.05
    save(col, os.path.join(out, "T_Dorm_Galvanized_BC.png"), True)
    save(normal(h, 2.2), os.path.join(out, "T_Dorm_Galvanized_N.png"), False)
    save(np.clip(rough, 0.25, 0.95), os.path.join(out, "T_Dorm_Galvanized_R.png"), False)


def concrete(out, name, peeling):
    x, y = grid()
    seed = 2200 if peeling else 2100
    wx = x + (fbm(3, seed + 1, 3) - 0.5) * 0.08
    wy = y + (fbm(3, seed + 2, 3) - 0.5) * 0.08
    big = fbm(2, seed + 3, 5, wx, wy)
    mid = fbm(10, seed + 4, 4)
    fine = fbm(64, seed + 5, 3)
    d1, d2, _ = cells(6, seed + 6, wx, wy)
    crack = (1 - step(0.0, 0.012, d2 - d1)) * step(0.45, 0.6, fbm(3, seed + 7, 2))   # only some cell edges crack
    a1, a2, aid = cells(70, seed + 8)
    stone = (1 - step(0.15, 0.32, a1)) * ((aid * 13 % 7) / 6.0)                        # small stones in the mix
    pore = 1 - step(0.05, 0.16, cells(110, seed + 9)[0])
    oil = step(0.62, 0.82, fbm(4, seed + 10, 4, wx, wy))

    c_dark, c_mid, c_dust, c_oil = lin("#54524C"), lin("#737068"), lin("#908B7E"), lin("#3C3A35")
    col = mix(c_dark, c_mid, big * 0.9 + 0.1)
    col = mix(col, c_dust, step(0.45, 0.85, mid) * 0.55)
    col = mix(col, c_dust * 1.08, stone * 0.35)
    col = mix(col, c_oil, oil * 0.55)
    col = mix(col, c_dark * 0.45, np.clip(crack * 0.9 + pore * 0.45, 0, 1))
    if peeling:
        # under the paint: red brick, courses showing faintly
        by = y * 16.0
        bx = x * 8.0 + (np.floor(by) % 2) * 0.5
        mortar = np.maximum(1 - step(0.0, 0.07, np.minimum(by % 1, 1 - by % 1)), 1 - step(0.0, 0.035, np.minimum(bx % 1, 1 - bx % 1)))
        btone = vnoise(8, 16, seed + 30, (np.floor(bx) / 8.0) % 1.0 + 0.01, np.floor(by) / 16.0 + 0.01)
        brick = mix(lin("#5B3F3A"), lin("#7A5148"), btone * 0.8 + mid * 0.3)
        brick = mix(brick, lin("#4A3A36"), mortar * 0.7)
        col = mix(brick, col, oil * 0.25)
        # pale grey paint that has come off in sheets
        p1, p2, _ = cells(5, seed + 20, wx, wy)
        paint = step(0.50, 0.56, fbm(4, seed + 21, 5, wx, wy) + (p2 - p1) * 0.25)
        lip = paint * (1 - paint) * 4.0
        col = mix(col, lin("#A19F97") * (0.9 + mid[..., None] * 0.2), paint * 0.92)
        col = mix(col, lin("#C4C2BA"), lip * 0.6)                                        # curled pale edge
    col = col * (0.90 + fine[..., None] * 0.20)
    save(col, os.path.join(out, name), True)


if __name__ == "__main__":
    out = sys.argv[1] if len(sys.argv) > 1 else "."
    os.makedirs(out, exist_ok=True)
    wood(out)
    rusty_iron(out)
    galvanized(out)
    concrete(out, "T_Dorm_ConcreteFloor_BC.png", False)
    concrete(out, "T_Dorm_ConcretePeeling_BC.png", True)
    print("done", out)
