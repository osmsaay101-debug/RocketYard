"""
G-84: what the chainsaw throws out of a trunk: a shaving, the stream of dust and the heap at the trunk's foot.

  SM_ChainSaw_Chip     a curled shaving, 2.2 cm long; vertex colour R = darker rim, G = brightness (0 = deep in the curl)
  SM_ChainSaw_Spray    slim open fan along +X: at x 0 it is 4 cm wide, at x 100 about 26 cm, there it hangs 6 cm lower; two shells, one in the other
                       U once around, V 0 at the narrow end .. 1 at the wide one; vertex colour R = 1 on the inner shell
  SM_ChainSaw_Pile     heap 45 (X) x 70 (Y) x 9 cm with curls that stick out, LOD0 .. 2; vertex colour R = curl, G = brightness, B = how far its rim
                       has crumbled away
  T_ChainSaw_Dust      tiles both ways, V along the stream: R streaks, G billows, B flecks
  T_ChainSaw_Pile_BC   a tile of 24 cm: crumbs and short shavings lying one on the other; T_ChainSaw_Pile_N its relief

  blender --background --factory-startup --python Tools/Blender/build_chain_saw_fx_g84.py [-- tex mesh]

Files go to SourceArt/Art/Tools/ChainSaw/FX; Tools/UE5/build_chain_saw_fx_g84.py takes them in and makes the materials. Lengths in cm.
The wood's colours are those of T_Chop_FreshWood_BC (G-68).
"""
import math
import os
import struct
import sys
import zlib

import bpy
import numpy as np
from mathutils import Vector, noise

ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
OUT = os.path.join(ROOT, "SourceArt", "Art", "Tools", "ChainSaw", "FX")
os.makedirs(OUT, exist_ok=True)
N, TAU = 512, 2 * math.pi


# -- textures ----------------------------------------------------------------------------------------------------------
def png(name, a):
    a = (np.clip(a, 0, 1) * 255 + 0.5).astype(np.uint8)
    h, w, _ = a.shape
    raw = b"".join(b"\0" + a[y].tobytes() for y in range(h))
    part = lambda t, d: struct.pack(">I", len(d)) + t + d + struct.pack(">I", zlib.crc32(t + d))
    with open(os.path.join(OUT, name + ".png"), "wb") as f:
        f.write(b"\x89PNG\r\n\x1a\n" + part(b"IHDR", struct.pack(">IIBBBBB", w, h, 8, 2, 0, 0, 0)) + part(b"IDAT", zlib.compress(raw, 9)) + part(b"IEND", b""))


def tile(seed, fu, fv):
    """noise that tiles, about fu bumps across and fv along; middle 0, spread 1"""
    r = np.random.default_rng(seed).normal(size=(N, N))
    k = np.fft.fftfreq(N) * N
    f = np.fft.ifft2(np.fft.fft2(r) * np.exp(-(k[None, :] / fu) ** 2 - (k[:, None] / fv) ** 2)).real
    return (f - f.mean()) / f.std()


def step(x, a, b):
    t = np.clip((x - a) / (b - a), 0, 1)
    return t * t * (3 - 2 * t)


def rgb(h):
    return np.array([int(h[i:i + 2], 16) / 255 for i in (1, 3, 5)])


def flecks(seed, count):
    """crumbs of wood in flight: small, drawn out along V, a few of them shavings"""
    rng, a = np.random.default_rng(seed), np.zeros((N, N))
    for _ in range(count):
        big = rng.random() < 0.13
        r, long = (rng.uniform(2.4, 3.8), rng.uniform(2.4, 4.0)) if big else (rng.uniform(1.0, 2.1), rng.uniform(1.6, 3.4))
        m = int(r * long) + 3
        dy, dx = np.mgrid[-m:m + 1, -m:m + 1]
        lean = rng.uniform(-0.22, 0.22)
        d = step(1 - np.sqrt(((dx - lean * dy) / r) ** 2 + (dy / (r * long)) ** 2), 0.0, 0.5) * rng.uniform(0.5, 1.0)
        iy, ix = (int(rng.integers(N)) + dy) % N, (int(rng.integers(N)) + dx) % N
        a[iy, ix] = np.maximum(a[iy, ix], d)
    return a


def heap():
    """crumbs and shavings laid one on the other, the last ones on top; colour and relief"""
    rng = np.random.default_rng(12)
    h = 0.10 * tile(20, 9, 9)
    fine = 0.5 * tile(22, 150, 150) + 0.5 * tile(23, 60, 60)
    col = (rgb("#D2A66C") * (1 + 0.10 * fine)[..., None])                                  # the finest dust lies between the crumbs
    tones = [rgb(c) for c in ("#F3DDB0", "#EBCF9E", "#E3BF88", "#DBB074", "#C99659", "#FBE6B8")]
    chance = (0.24, 0.30, 0.22, 0.13, 0.03, 0.08)
    kinds = ((9500, (0.9, 2.1), (1.1, 2.2)), (1500, (1.6, 3.2), (1.5, 3.2)), (120, (2.6, 4.4), (3.2, 5.4)))      # how many, half width, length against width
    for (count, wide, long), depth in zip(kinds, (0.45, 0.9, 1.0)):
        for _ in range(count):
            w = rng.uniform(*wide)
            l = w * rng.uniform(*long)
            m = int(l) + 5
            dy, dx = np.mgrid[-m:m + 1, -m:m + 1].astype(float)
            a = rng.uniform(0, TAU)
            u, v = (dx * math.cos(a) + dy * math.sin(a)) / w, (dy * math.cos(a) - dx * math.sin(a)) / l
            u = u + rng.uniform(-0.5, 0.5) * v * v                                         # bent a little
            r = (np.abs(u) ** 3 + np.abs(v) ** 4) ** 0.3                                   # a chip, not an egg
            on = np.clip((1 - r) * w / 0.8 + 0.1, 0, 1)
            near = np.clip(1.35 - np.sqrt((dx - 1.6) ** 2 + (dy - 1.6) ** 2) / (l + 1), 0, 1) * (r < 1.9)
            iy, ix = (int(rng.integers(N)) + dy.astype(int)) % N, (int(rng.integers(N)) + dx.astype(int)) % N
            c = tones[rng.choice(6, p=chance)] * rng.uniform(0.90, 1.06)
            tilt = rng.uniform(-0.16, 0.16) * u + rng.uniform(-0.10, 0.10) * v
            light = np.maximum(1.02 + tilt + 0.06 * np.sin(u * rng.uniform(3, 7) + 1) - 0.13 * step(r, 0.60, 1.0), 0.3)
            col[iy, ix] *= 1 - (np.array((0.17, 0.25, 0.36)) * depth) * (near * (1 - on))[..., None]                         # the shadow it throws on what lies below
            col[iy, ix] += (c * light[..., None] ** np.array((0.8, 1.0, 1.25)) - col[iy, ix]) * on[..., None]
            top = h[iy, ix].mean() + 0.10 + 0.05 * w
            h[iy, ix] += (top + tilt * 0.35 * w + 0.10 * w * (1 - u * u) - h[iy, ix]) * on
    wet = step(tile(21, 4, 4), 0.2, 2.2)[..., None]                                        # a few darker patches
    return np.clip(col * (1 - 0.10 * wet), 0, 1), h


def textures():
    streak = 0.80 * tile(1, 46, 3.0) + 0.50 * tile(2, 100, 7.0) + 0.45 * tile(3, 12, 2.4)
    billow = 0.80 * tile(4, 6, 5) + 0.50 * tile(5, 15, 12) + 0.32 * tile(6, 40, 30)
    png("T_ChainSaw_Dust", np.stack([step(streak, -0.7, 2.3), 0.5 + 0.21 * billow, flecks(7, 1500)], -1))
    col, h = heap()
    print("VV heap mean", (col.reshape(-1, 3).mean(0) * 255).round())
    png("T_ChainSaw_Pile_BC", col)
    dx, dy = (np.roll(h, -1, 1) - np.roll(h, 1, 1)) * 0.5, (np.roll(h, -1, 0) - np.roll(h, 1, 0)) * 0.5
    n = np.stack([-dx * 2.6, -dy * 2.6, np.ones_like(h)], -1)                              # DirectX: green looks down the picture
    n /= np.linalg.norm(n, axis=-1, keepdims=True)
    png("T_ChainSaw_Pile_N", n * 0.5 + 0.5)


# -- meshes ------------------------------------------------------------------------------------------------------------
def save(name, pts, faces, uvs, cols, smooth_under=180.0):
    me = bpy.data.meshes.new(name)
    me.from_pydata([[c / 100 for c in p] for p in pts], [], faces)
    uv, col = me.uv_layers.new(name="UVMap"), me.color_attributes.new("Col", "FLOAT_COLOR", "CORNER")
    for i, (t, c) in enumerate(zip(uvs, cols)):
        uv.data[i].uv = (t[0], 1 - t[1])                                                   # Unreal counts V from the top
        col.data[i].color = (*c, 1.0)
    me.shade_smooth()
    me.set_sharp_from_angle(angle=math.radians(smooth_under))
    ob = bpy.data.objects.new(name, me)
    bpy.context.scene.collection.objects.link(ob)
    me.materials.append(bpy.data.materials.get("fx") or bpy.data.materials.new("fx"))
    bpy.ops.object.select_all(action="DESELECT")
    ob.select_set(True)
    bpy.context.view_layer.objects.active = ob
    ob.modifiers.new("t", "TRIANGULATE").keep_custom_normals = True
    bpy.ops.export_scene.fbx(filepath=os.path.join(OUT, name + ".fbx"), use_selection=True, apply_scale_options="FBX_SCALE_UNITS", axis_forward="X", axis_up="Z",
                             mesh_smooth_type="FACE", use_mesh_modifiers=True, add_leaf_bones=False, bake_anim=False, colors_type="LINEAR")
    a = np.array(pts)
    print("VV", name, "tris", sum(len(f) - 2 for f in faces), "from", np.round(a.min(0), 2), "to", np.round(a.max(0), 2))


def curl(rng, long, wide, turns, steps, tight=0.55, across=2):
    """a shaving: a band that rolls up as it goes and slips sideways. -> points, quads, how far along / across each point is, how deep in the curl"""
    s = np.linspace(0, 1, steps + 1)
    bend = np.cumsum(np.interp(s, (0, 0.35, 1), (0.55, 1.0, 1.0 / tight)))
    a = TAU * turns * (bend - bend[0]) / (bend[-1] - bend[0]) + rng.uniform(-0.2, 0.2)
    seg = np.diff(a, prepend=a[0])
    x, z = np.zeros(steps + 1), np.zeros(steps + 1)
    for i in range(1, steps + 1):
        x[i], z[i] = x[i - 1] + math.cos((a[i] + a[i - 1]) / 2), z[i - 1] + math.sin((a[i] + a[i - 1]) / 2)
    slip = rng.uniform(0.6, 1.0) * s * steps * 0.34                                        # like a screw
    half = np.interp(s, (0, 0.10, 0.75, 1.0), (0.30, 0.85, 1.0, 0.42)) * rng.uniform(0.80, 1.12, steps + 1)
    scale = long / max(np.ptp(x), np.ptp(z))
    pts, along, deep = [], [], []
    for i in range(steps + 1):
        t = np.array((math.cos(a[i]), 0, math.sin(a[i])))
        n = np.array((-t[2], 0, t[0]))
        for j in range(across + 1):
            k = 2 * j / across - 1
            p = np.array((x[i], slip[i], z[i])) * scale + np.array((0, k * half[i] * wide / 2, 0)) + n * (0.16 * wide * (k * k - 0.4)) + t * (0.10 * wide * k)
            pts.append(p)
            along.append((k, s[i]))
            deep.append(s[i])
    quads = [((across + 1) * i + j, (across + 1) * (i + 1) + j, (across + 1) * (i + 1) + j + 1, (across + 1) * i + j + 1) for i in range(steps) for j in range(across)]
    return np.array(pts), quads, along, deep


def chip():
    p, quads, along, deep = curl(np.random.default_rng(4), 2.2, 0.92, 0.92, 9)
    p -= (p.max(0) + p.min(0)) / 2
    p *= 2.2 / np.ptp(p, axis=0).max()
    uvs, cols = [], []
    for q in quads:
        for i in q:
            k, s = along[i]
            uvs.append((0.10 + 0.085 * k, 0.08 + 0.42 * s))                                # fibres run along the band: a strip of the split wood's picture
            cols.append((abs(k) * 0.75 + 0.25 * (s in (0.0, 1.0)), 1.0 - 0.38 * deep[i], 0.0))
    save("SM_ChainSaw_Chip", p.tolist(), quads, uvs, cols)


def spray():
    pts, faces, uvs, cols = [], [], [], []
    round_, rings = 14, (0.0, 0.12, 0.30, 0.54, 0.78, 1.0)
    for shell, size in enumerate((1.0, 0.55)):
        base = len(pts)
        for s in rings:
            for i in range(round_ + 1):                                                    # the last one lies on the first: U runs 0 .. 1
                a, k = TAU * (i + 0.5 * shell) / round_, s ** 0.86                         # it bursts out and then opens slower
                lump = 1 + s * (0.13 * math.sin(2 * a + 0.7 + 3 * s + 2 * shell) + 0.08 * math.sin(3 * a + 5 * s))
                pts.append((100 * s, size * lump * math.cos(a) * (2 + 11 * k), size * lump * math.sin(a) * (1.4 + 7.6 * k) - 6 * s * s))
        for r in range(len(rings) - 1):
            for i in range(round_):
                q = [(r, i), (r + 1, i), (r + 1, i + 1), (r, i + 1)]
                faces.append([base + a * (round_ + 1) + b for a, b in q])
                uvs += [(b / round_, rings[a]) for a, b in q]
                cols += [(float(shell), 0.0, 0.0)] * 4
    save("SM_ChainSaw_Spray", pts, faces, uvs, cols)


# -- the heap
def ground(a):
    """how far the heap reaches in a direction, 1 = the ellipse 45 x 70"""
    d = Vector((math.cos(a) * 0.9, math.sin(a) * 0.9, 0.0))
    return 1.00 + 0.20 * noise.noise(d * 1.6 + Vector((4.2, 1.1, 0.3))) + 0.17 * noise.noise(d * 3.9 + Vector((0.7, 9.0, 2.0))) + 0.13 * noise.noise(d * 9.0)


def height(x, y, r):
    """r: 0 in the middle .. 1 at the outline"""
    h = 8.0 * (1 - r) ** 1.7 * (1 + 0.5 * r)                                                # its foot runs out flat
    for cx, cy, s, u in ((3.0, -13.0, 9.0, 3.0), (-4.0, 11.0, 8.0, 3.4), (5.0, 21.0, 7.0, 1.7)):      # three small tops: it fell in gusts
        h += u * math.exp(-((x - cx) ** 2 + (y - cy) ** 2) / s ** 2) * (1 - r)
    return h * (1 + 0.24 * noise.noise(Vector((x, y, 0)) * 0.13)) + 0.5 * noise.noise(Vector((x, y, 7)) * 0.30) * (1 - r) - 0.35 * float(np.clip((r - 0.86) / 0.14, 0, 1))


def pile(name, around, rings, curls, steps, across, loose):
    pts, faces, uvs, cols = [], [], [], []

    def point(x, y, r, z=None):
        pts.append((x, y, height(x, y, r) if z is None else z))
        return len(pts) - 1
    ring = [[point(0.0, 0.0, 0.0)] * around]
    for k, r in enumerate(rings):
        row = []
        for i in range(around):
            a = TAU * (i + 0.5 * (k % 2)) / around
            g = ground(a)
            row.append(point(22.5 * r * g * math.cos(a), 35.0 * r * g * math.sin(a), r, -1.5 if r > 1 else None))
        ring.append(row)
    for k in range(len(rings)):
        for i in range(around):
            j = (i + 1) % around
            if k == 0:
                faces.append((ring[0][0], ring[1][i], ring[1][j]))
            elif k % 2:                                                                    # the outer ring is turned by half a step
                faces += [(ring[k][i], ring[k + 1][i], ring[k][j]), (ring[k][j], ring[k + 1][i], ring[k + 1][j])]
            else:
                faces += [(ring[k][i], ring[k + 1][i], ring[k + 1][j]), (ring[k][i], ring[k + 1][j], ring[k][j])]
    deep, rim = {}, {}
    for i, p in enumerate(pts):
        r = math.hypot(p[0] / 22.5, p[1] / 35.0)
        deep[i] = float(np.clip(0.86 + 0.05 * (p[2] - 3.0) - 0.16 * r, 0.60, 1.0))
        g = r / ground(math.atan2(p[1] / 35.0, p[0] / 22.5))
        rim[i] = float(np.clip((g - 0.62) / 0.38 + 0.25 * noise.noise(Vector((p[0], p[1], 3)) * 0.21), 0, 1)) if g > 0.62 else 0.0
    for f in faces:
        for i in f:
            uvs.append((pts[i][0] / 24 + 0.013 * pts[i][2], pts[i][1] / 24 + 0.02 * pts[i][2]))
            cols.append((0.0, deep[i], rim[i]))
    rng = np.random.default_rng(31)
    for n in range(12):                                                                    # curls lie on it and stick out of it
        a, r = TAU * (n * 0.381966 + rng.uniform(-0.04, 0.04)), 0.12 + 0.72 * ((n + 0.5) / 12) ** 0.7
        long, wide, turns, seed = rng.uniform(2.4, 4.0), rng.uniform(0.7, 1.15), rng.uniform(0.7, 1.15), int(rng.integers(1000))
        turn = np.array(Vector((rng.uniform(-0.5, 0.5), rng.uniform(-0.5, 0.5), 1)).normalized().to_track_quat("Z", "Y").to_matrix()) @ np.array(
            [[math.cos(q := rng.uniform(0, TAU)), -math.sin(q), 0], [math.sin(q), math.cos(q), 0], [0, 0, 1]])
        if n >= curls:
            continue
        p, quads, along, far = curl(np.random.default_rng(seed), long, wide, turns, steps, 0.62, across)
        p = (p - p.mean(0)) @ turn.T
        g = ground(a)
        x, y = 22.5 * r * g * math.cos(a), 35.0 * r * g * math.sin(a)
        p += (x, y, height(x, y, r) - p[:, 2].min() - 0.28 * np.ptp(p[:, 2]))              # a good quarter of it is sunk in the dust
        base = len(pts)
        pts.extend(p.tolist())
        for q in quads:
            faces.append(tuple(base + i for i in q))
            for i in q:
                k, s = along[i]
                uvs.append((0.3 * n + 0.05 * k, 0.2 * n + 0.10 * s))
                cols.append((1.0, 0.98 - 0.34 * far[i] - 0.14 * abs(k), 0.0))
    rng = np.random.default_rng(47)
    for n in range(46):                                                                    # single shavings around its foot: no clean outline
        a, r = rng.uniform(0, TAU), rng.uniform(0.70, 1.10)
        l, w, q, up = rng.uniform(0.7, 1.7), rng.uniform(0.25, 0.5), rng.uniform(0, TAU), rng.uniform(-0.35, 0.35)
        light = rng.uniform(0.62, 1.0)
        if n >= loose:
            continue
        g = ground(a)
        x, y = 22.5 * r * g * math.cos(a), 35.0 * r * g * math.sin(a)
        z, base = max(height(x, y, min(r, 0.90)), 0.0) + 0.30, len(pts)
        for u, v in ((-1, 0), (0.1, -1), (1, 0.15), (-0.1, 1)):                            # a lozenge, bent along its middle
            pts.append((x + u * l * math.cos(q) - v * w * math.sin(q), y + u * l * math.sin(q) + v * w * math.cos(q), z + up * u * l * 0.6 + 0.12 * (1 - abs(v))))
        for f in ((0, 1, 2), (0, 2, 3)):
            faces.append(tuple(base + i for i in f))
            for i in f:
                uvs.append((0.21 * n + 0.03 * i, 0.37 * n + 0.02 * i))
                cols.append((1.0, light, 0.0))
    save(name, pts, faces, uvs, cols, 62.0)


ALL = ["tex", "mesh"]
WANT = [a for a in (sys.argv[sys.argv.index("--") + 1:] if "--" in sys.argv else []) if a in ALL] or ALL
if "tex" in WANT:
    textures()
if "mesh" in WANT:
    chip()
    spray()
    pile("SM_ChainSaw_Pile", 22, (0.22, 0.48, 0.74, 1.0, 1.04), 12, 6, 1, 46)
    pile("SM_ChainSaw_Pile_LOD1", 15, (0.38, 0.72, 1.0), 6, 4, 1, 14)
    pile("SM_ChainSaw_Pile_LOD2", 10, (0.55, 1.0), 0, 0, 1, 0)
