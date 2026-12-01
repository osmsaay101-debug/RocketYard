"""Smooth SDF terrain, branching Oak/Pine/Palm trees, normal maps, and stylized PNG generator (Schedule 1 / How to Fish style)."""
import json
import math
import os
import struct
import zlib


def to_world(nx: float, ny: float) -> tuple[float, float]:
    return ((nx - 35.0) * 576.0, (ny - 50.0) * 576.0)


def write_png(path: str, width: int, height: int, rgba_bytes: bytes) -> None:
    def chunk(tag: bytes, data: bytes) -> bytes:
        return struct.pack(">I", len(data)) + tag + data + struct.pack(">I", zlib.crc32(tag + data) & 0xFFFFFFFF)

    raw_rows = bytearray()
    stride = width * 4
    for y in range(height):
        raw_rows.append(0)
        raw_rows.extend(rgba_bytes[y * stride : (y + 1) * stride])

    ihdr = struct.pack(">IIBBBBB", width, height, 8, 6, 0, 0, 0)
    idat = zlib.compress(bytes(raw_rows), 6)
    with open(path, "wb") as f:
        f.write(b"\x89PNG\r\n\x1a\n")
        f.write(chunk(b"IHDR", ihdr))
        f.write(chunk(b"IDAT", idat))
        f.write(chunk(b"IEND", b""))


def generate_textures(tex_dir: str) -> list[str]:
    os.makedirs(tex_dir, exist_ok=True)
    created = []

    def make_tex_and_normal(name: str, normal_name: str | None, size: int, fn, normal_strength: float = 2.5) -> None:
        buf = bytearray(size * size * 4)
        heights = [0.0] * (size * size)
        for y in range(size):
            for x in range(size):
                r, g, b = fn(x, y, size)
                rc = max(0, min(255, int(r)))
                gc = max(0, min(255, int(g)))
                bc = max(0, min(255, int(b)))
                idx = (y * size + x) * 4
                buf[idx], buf[idx + 1], buf[idx + 2], buf[idx + 3] = rc, gc, bc, 255
                heights[y * size + x] = (0.299 * rc + 0.587 * gc + 0.114 * bc) / 255.0

        out = os.path.join(tex_dir, f"{name}.png")
        write_png(out, size, size, bytes(buf))
        created.append(out)

        if normal_name:
            nbuf = bytearray(size * size * 4)
            for y in range(size):
                ym = (y - 1) % size
                yp = (y + 1) % size
                for x in range(size):
                    xm = (x - 1) % size
                    xp = (x + 1) % size
                    dx = (heights[y * size + xp] - heights[y * size + xm]) * normal_strength
                    dy = (heights[yp * size + x] - heights[ym * size + x]) * normal_strength
                    nx, ny, nz = -dx, -dy, 1.0
                    inv_l = 1.0 / math.sqrt(nx * nx + ny * ny + nz * nz)
                    idx = (y * size + x) * 4
                    nbuf[idx] = max(0, min(255, int((nx * inv_l * 0.5 + 0.5) * 255.0)))
                    nbuf[idx + 1] = max(0, min(255, int((ny * inv_l * 0.5 + 0.5) * 255.0)))
                    nbuf[idx + 2] = max(0, min(255, int((nz * inv_l * 0.5 + 0.5) * 255.0)))
                    nbuf[idx + 3] = 255
            nout = os.path.join(tex_dir, f"{normal_name}.png")
            write_png(nout, size, size, bytes(nbuf))
            created.append(nout)

    def grass_fn(x: int, y: int, s: int) -> tuple[float, float, float]:
        u, v = x / s * 2.0 * math.pi, y / s * 2.0 * math.pi
        n = math.sin(u * 4.0) * math.cos(v * 4.0) + 0.5 * math.sin(u * 9.0 + v * 7.0)
        blade = math.sin(u * 24.0 + math.cos(v * 18.0)) * 0.5
        return (68 + n * 16 + blade * 10, 146 + n * 24 + blade * 18, 54 + n * 10)

    def sand_fn(x: int, y: int, s: int) -> tuple[float, float, float]:
        u, v = x / s * 2.0 * math.pi, y / s * 2.0 * math.pi
        wave = math.sin(v * 8.0 + math.sin(u * 3.0) * 1.4)
        grain = ((x * 17 ^ y * 31) % 15) - 7
        return (226 + wave * 12 + grain, 198 + wave * 10 + grain, 138 + wave * 8 + grain * 0.6)

    def ocean_fn(x: int, y: int, s: int) -> tuple[float, float, float]:
        u, v = x / s * 2.0 * math.pi, y / s * 2.0 * math.pi
        ripple = math.sin(u * 3.0 + v * 2.0) + math.cos(v * 5.0 - u * 2.0) + 0.45 * math.sin(u * 11.0 - v * 9.0)
        foam = 1.0 if ripple > 1.72 else 0.0
        return (18 + foam * 165, 122 + ripple * 16 + foam * 105, 182 + ripple * 18 + foam * 65)

    def wood_fn(x: int, y: int, s: int) -> tuple[float, float, float]:
        plank_h = 32
        seam = (y % plank_h < 2) or ((x + (y // plank_h) * 64) % 128 < 2)
        grain = math.sin((y % plank_h) * 0.7 + math.sin(x * 0.08) * 2.0) * 10.0
        if seam:
            return (52, 30, 16)
        return (126 + grain, 76 + grain * 0.65, 42 + grain * 0.35)

    def bark_fn(x: int, y: int, s: int) -> tuple[float, float, float]:
        u, v = x / s * 2.0 * math.pi, y / s * 2.0 * math.pi
        furrow = math.sin(u * 18.0 + math.sin(v * 4.0) * 1.8)
        knot = math.exp(-(((u - 3.1) ** 2 + (v - 2.2) ** 2) * 8.0)) * 28.0
        speck = ((x * 19 + y * 37) % 15) - 7
        return (88 + furrow * 20 - knot + speck, 56 + furrow * 13 - knot * 0.7 + speck * 0.6, 36 + furrow * 9 - knot * 0.4 + speck * 0.4)

    def foliage_fn(x: int, y: int, s: int) -> tuple[float, float, float]:
        u, v = x / s * 2.0 * math.pi, y / s * 2.0 * math.pi
        cluster = math.sin(u * 10.0) * math.cos(v * 10.0) + 0.6 * math.sin(u * 18.0 + v * 15.0)
        highlight = 1.0 if cluster > 0.80 else 0.0
        crevice = 1.0 if cluster < -0.70 else 0.0
        return (38 + cluster * 15 + highlight * 28 - crevice * 16, 122 + cluster * 28 + highlight * 38 - crevice * 32, 46 + cluster * 10 + highlight * 14 - crevice * 14)

    def rock_detailed_fn(x: int, y: int, s: int) -> tuple[float, float, float]:
        u, v = x / s * 2.0 * math.pi, y / s * 2.0 * math.pi
        strata = math.sin(v * 7.0 + math.sin(u * 3.0) * 1.4) * 15.0
        crag = math.sin(u * 9.0 + v * 7.0) * 12.0
        crack = 1.0 if abs(math.sin(u * 5.0 + v * 6.0)) < 0.05 else 0.0
        speck = ((x * 29 + y * 43) % 19) - 9
        moss = 1.0 if (math.sin(u * 3.0 - v * 2.0) > 0.88 and ((x + y) % 3 == 0)) else 0.0
        base = 104 + strata + crag + speck - crack * 38
        return (base - moss * 22, base + 4 + moss * 30, base + 10 - moss * 18)

    def ore_fn(x: int, y: int, s: int) -> tuple[float, float, float]:
        u, v = x / s * 2.0 * math.pi, y / s * 2.0 * math.pi
        shimmer = math.sin(u * 6.0 + v * 6.0) * 28.0
        return (65 + shimmer, 215 + shimmer, 240)

    make_tex_and_normal("T_Grass_Stylized", "T_Grass_Normal", 512, grass_fn, 3.0)
    make_tex_and_normal("T_Sand_Stylized", "T_Sand_Normal", 512, sand_fn, 2.2)
    make_tex_and_normal("T_Ocean_Stylized", "T_Ocean_Normal", 512, ocean_fn, 2.8)
    make_tex_and_normal("T_Wood_Planks", None, 256, wood_fn)
    make_tex_and_normal("T_TreeBark_Detailed", "T_Bark_Normal", 512, bark_fn, 3.5)
    make_tex_and_normal("T_Foliage_Detailed", "T_Foliage_Normal", 512, foliage_fn, 3.2)
    make_tex_and_normal("T_Rock_Detailed", "T_Rock_Normal", 512, rock_detailed_fn, 3.4)
    make_tex_and_normal("T_OreCrystal", None, 256, ore_fn)
    return created


def point_in_poly(x: float, y: float, poly: list[tuple[float, float]]) -> bool:
    inside = False
    n = len(poly)
    j = n - 1
    for i in range(n):
        xi, yi = poly[i]
        xj, yj = poly[j]
        if ((yi > y) != (yj > y)) and (x < (xj - xi) * (y - yi) / ((yj - yi) + 1e-9) + xi):
            inside = not inside
        j = i
    return inside


def signed_dist_poly(x: float, y: float, poly: list[tuple[float, float]]) -> float:
    min_d2 = 1e18
    n = len(poly)
    for i in range(n):
        ax, ay = poly[i]
        bx, by = poly[(i + 1) % n]
        vx, vy = bx - ax, by - ay
        wx, wy = x - ax, y - ay
        len2 = vx * vx + vy * vy
        t = max(0.0, min(1.0, (wx * vx + wy * vy) / (len2 + 1e-9)))
        px, py = ax + t * vx, ay + t * vy
        d2 = (x - px) ** 2 + (y - py) ** 2
        if d2 < min_d2:
            min_d2 = d2
    d = math.sqrt(min_d2)
    return d if point_in_poly(x, y, poly) else -d


class ObjMesh:
    def __init__(self, name: str):
        self.name = name
        self.verts: list[tuple[float, float, float]] = []
        self.uvs: list[tuple[float, float]] = []
        self.groups: dict[str, list[tuple[int, int, int]]] = {}
        self.current_mat = "Default"

    def set_material(self, mat_name: str) -> None:
        self.current_mat = mat_name
        if mat_name not in self.groups:
            self.groups[mat_name] = []

    def add_vert(self, x: float, y: float, z: float, uv_scale: float = 0.004) -> int:
        self.verts.append((round(x, 3), round(y, 3), round(z, 3)))
        self.uvs.append((round((x + z * 0.35) * uv_scale, 4), round((y + z * 0.7) * uv_scale, 4)))
        return len(self.verts)

    def add_tri(self, a: int, b: int, c: int) -> None:
        if self.current_mat not in self.groups:
            self.groups[self.current_mat] = []
        self.groups[self.current_mat].append((a, b, c))

    def add_quad(self, a: int, b: int, c: int, d: int) -> None:
        self.add_tri(a, b, c)
        self.add_tri(a, c, d)

    def add_box(self, cx: float, cy: float, cz: float, sx: float, sy: float, sz: float, uv_scale: float = 0.005) -> None:
        hx, hy, hz = sx * 0.5, sy * 0.5, sz * 0.5
        v = [
            self.add_vert(cx - hx, cy - hy, cz - hz, uv_scale),
            self.add_vert(cx + hx, cy - hy, cz - hz, uv_scale),
            self.add_vert(cx + hx, cy + hy, cz - hz, uv_scale),
            self.add_vert(cx - hx, cy + hy, cz - hz, uv_scale),
            self.add_vert(cx - hx, cy - hy, cz + hz, uv_scale),
            self.add_vert(cx + hx, cy - hy, cz + hz, uv_scale),
            self.add_vert(cx + hx, cy + hy, cz + hz, uv_scale),
            self.add_vert(cx - hx, cy + hy, cz + hz, uv_scale),
        ]
        self.add_quad(v[0], v[3], v[2], v[1])
        self.add_quad(v[4], v[5], v[6], v[7])
        self.add_quad(v[0], v[1], v[5], v[4])
        self.add_quad(v[1], v[2], v[6], v[5])
        self.add_quad(v[2], v[3], v[7], v[6])
        self.add_quad(v[3], v[0], v[4], v[7])

    def add_cone(self, cx: float, cy: float, z_bot: float, z_top: float, r_bot: float, r_top: float, sides: int = 12, uv_scale: float = 0.005, jitter: float = 0.0) -> None:
        bot_ring = []
        top_ring = []
        for i in range(sides):
            ang = 2.0 * math.pi * i / sides
            j = 1.0 + jitter * math.sin(i * 2.3)
            ca, sa = math.cos(ang), math.sin(ang)
            bot_ring.append(self.add_vert(cx + r_bot * j * ca, cy + r_bot * j * sa, z_bot, uv_scale))
            if r_top > 0.01:
                top_ring.append(self.add_vert(cx + r_top * j * ca, cy + r_top * j * sa, z_top, uv_scale))
        c_bot = self.add_vert(cx, cy, z_bot, uv_scale)
        c_top = self.add_vert(cx, cy, z_top, uv_scale)

        for i in range(sides):
            nxt = (i + 1) % sides
            self.add_tri(c_bot, bot_ring[nxt], bot_ring[i])
            if r_top > 0.01:
                self.add_quad(bot_ring[i], bot_ring[nxt], top_ring[nxt], top_ring[i])
                self.add_tri(c_top, top_ring[i], top_ring[nxt])
            else:
                self.add_tri(bot_ring[i], bot_ring[nxt], c_top)

    def add_smooth_sphere(self, cx: float, cy: float, cz: float, rx: float, ry: float, rz: float, rings: int = 10, segs: int = 14, noise_amp: float = 0.08, uv_scale: float = 0.006, seed: float = 0.0) -> None:
        top_v = self.add_vert(cx, cy, cz + rz, uv_scale)
        bot_v = self.add_vert(cx, cy, cz - rz, uv_scale)
        ring_verts = []
        for r in range(1, rings):
            phi = math.pi * r / rings
            sp, cp = math.sin(phi), math.cos(phi)
            row = []
            for s in range(segs):
                theta = 2.0 * math.pi * s / segs
                n = 1.0 + noise_amp * (math.sin(theta * 3.0 + phi * 2.0 + seed) * 0.6 + math.cos(theta * 5.0 - phi * 3.0) * 0.4)
                vx = cx + rx * n * sp * math.cos(theta)
                vy = cy + ry * n * sp * math.sin(theta)
                vz = cz + rz * n * cp
                row.append(self.add_vert(vx, vy, vz, uv_scale))
            ring_verts.append(row)

        for s in range(segs):
            nxt = (s + 1) % segs
            self.add_tri(top_v, ring_verts[0][s], ring_verts[0][nxt])
            self.add_tri(bot_v, ring_verts[-1][nxt], ring_verts[-1][s])

        for r in range(len(ring_verts) - 1):
            r0, r1 = ring_verts[r], ring_verts[r + 1]
            for s in range(segs):
                nxt = (s + 1) % segs
                self.add_quad(r0[s], r1[s], r1[nxt], r0[nxt])

    def add_smooth_tube(self, points: list[tuple[float, float, float]], radii: list[float], segs: int = 12, uv_scale: float = 0.008) -> None:
        rings = []
        for idx, ((px, py, pz), rad) in enumerate(zip(points, radii)):
            if idx < len(points) - 1:
                tx, ty, tz = points[idx + 1][0] - px, points[idx + 1][1] - py, points[idx + 1][2] - pz
            else:
                tx, ty, tz = px - points[idx - 1][0], py - points[idx - 1][1], pz - points[idx - 1][2]
            tlen = math.sqrt(tx * tx + ty * ty + tz * tz) + 1e-9
            tx, ty, tz = tx / tlen, ty / tlen, tz / tlen

            upx, upy, upz = (1.0, 0.0, 0.0) if abs(tz) > 0.9 else (0.0, 0.0, 1.0)
            bx = upy * tz - upz * ty
            by = upz * tx - upx * tz
            bz = upx * ty - upy * tx
            blen = math.sqrt(bx * bx + by * by + bz * bz) + 1e-9
            bx, by, bz = bx / blen, by / blen, bz / blen
            nx, ny, nz = ty * bz - tz * by, tz * bx - tx * bz, tx * by - ty * bx

            row = []
            for s in range(segs):
                ang = 2.0 * math.pi * s / segs
                ca, sa = math.cos(ang), math.sin(ang)
                vx = px + rad * (ca * bx + sa * nx)
                vy = py + rad * (ca * by + sa * ny)
                vz = pz + rad * (ca * bz + sa * nz)
                row.append(self.add_vert(vx, vy, vz, uv_scale))
            rings.append(row)

        for r in range(len(rings) - 1):
            r0, r1 = rings[r], rings[r + 1]
            for s in range(segs):
                nxt = (s + 1) % segs
                self.add_quad(r0[s], r0[nxt], r1[nxt], r1[s])

    def add_sdf_island_mesh(self, poly_world: list[tuple[float, float]], mode: str, mine_pos: tuple[float, float] | None = None, hill_scale: float = 1.0, grid_res: int = 72, uv_scale: float = 0.0005) -> None:
        xs = [p[0] for p in poly_world]
        ys = [p[1] for p in poly_world]
        pad = 2600.0
        min_x, max_x = min(xs) - pad, max(xs) + pad
        min_y, max_y = min(ys) - pad, max(ys) + pad

        idx_grid = [[-1] * (grid_res + 1) for _ in range(grid_res + 1)]

        for gy in range(grid_res + 1):
            wy = min_y + (max_y - min_y) * (gy / float(grid_res))
            for gx in range(grid_res + 1):
                wx = min_x + (max_x - min_x) * (gx / float(grid_res))
                d = signed_dist_poly(wx, wy, poly_world)

                if mode == "beach":
                    if d < -2100.0:
                        continue
                    t = max(0.0, min(1.0, (d + 2000.0) / 2600.0))
                    smooth_t = t * t * (3.0 - 2.0 * t)
                    z = -240.0 + smooth_t * 395.0
                else:
                    if d < -250.0:
                        continue
                    t = max(0.0, min(1.0, (d + 150.0) / 1400.0))
                    smooth_t = t * t * (3.0 - 2.0 * t)
                    hills = (
                        380.0 * math.sin(wx * 0.00035 + 0.5) * math.cos(wy * 0.00035 - 0.3)
                        + 190.0 * math.sin(wx * 0.00085 - wy * 0.00072)
                        + 95.0 * math.cos(wx * 0.0017 + wy * 0.0014)
                    ) * hill_scale
                    z = 115.0 + smooth_t * (320.0 + hills * smooth_t)

                if mine_pos is not None:
                    md = math.hypot(wx - mine_pos[0], wy - mine_pos[1])
                    if md < 1150.0:
                        mt = 1.0 - (md / 1150.0)
                        pit = mt * mt * (3.0 - 2.0 * mt)
                        z -= pit * 460.0

                idx_grid[gy][gx] = self.add_vert(wx, wy, z, uv_scale)

        for gy in range(grid_res):
            for gx in range(grid_res):
                v00 = idx_grid[gy][gx]
                v10 = idx_grid[gy][gx + 1]
                v11 = idx_grid[gy + 1][gx + 1]
                v01 = idx_grid[gy + 1][gx]
                if v00 != -1 and v10 != -1 and v11 != -1 and v01 != -1:
                    self.add_quad(v00, v10, v11, v01)

    def compute_smooth_normals(self) -> list[tuple[float, float, float]]:
        n_verts = len(self.verts)
        acc = [[0.0, 0.0, 0.0] for _ in range(n_verts)]
        for faces in self.groups.values():
            for a, b, c in faces:
                ax, ay, az = self.verts[a - 1]
                bx, by, bz = self.verts[b - 1]
                cx, cy, cz = self.verts[c - 1]
                ux, uy, uz = bx - ax, by - ay, bz - az
                vx, vy, vz = cx - ax, cy - ay, cz - az
                nx = uy * vz - uz * vy
                ny = uz * vx - ux * vz
                nz = ux * vy - uy * vx
                for idx in (a - 1, b - 1, c - 1):
                    acc[idx][0] += nx
                    acc[idx][1] += ny
                    acc[idx][2] += nz

        normals = []
        for nx, ny, nz in acc:
            length = math.sqrt(nx * nx + ny * ny + nz * nz)
            if length > 1e-9:
                normals.append((round(nx / length, 4), round(ny / length, 4), round(nz / length, 4)))
            else:
                normals.append((0.0, 0.0, 1.0))
        return normals

    def save(self, out_dir: str) -> str:
        normals = self.compute_smooth_normals()
        path = os.path.join(out_dir, f"{self.name}.obj")
        with open(path, "w", encoding="utf-8") as f:
            f.write(f"# Rocket Yard Detailed Smooth Asset: {self.name}\n")
            f.write(f"o {self.name}\n")
            for x, y, z in self.verts:
                f.write(f"v {x} {-y} {z}\n")
            for u, v in self.uvs:
                f.write(f"vt {u} {v}\n")
            for nx, ny, nz in normals:
                f.write(f"vn {nx} {-ny} {nz}\n")
            for mat_name, faces in self.groups.items():
                f.write(f"usemtl {mat_name}\n")
                for a, b, c in faces:
                    f.write(f"f {a}/{a}/{a} {c}/{c}/{c} {b}/{b}/{b}\n")
        return path


def build_all_assets(out_dir: str, layout_path: str) -> list[str]:
    os.makedirs(out_dir, exist_ok=True)
    with open(layout_path, "r", encoding="utf-8") as f:
        layout = json.load(f)

    main_poly = [to_world(x, y) for x, y in layout["main"]]
    dorm_poly = [to_world(x, y) for x, y in layout["dorm"]]
    generated = []

    mine_world = to_world(*layout["pins"]["mine"])

    # 1. Smooth 72x72 SDF-Sculpted Main & Dorm Islands (with carved mine pit on Main)
    for name, poly, mode, mp, hscale in [
        ("SM_MainIsland_Beach", main_poly, "beach", mine_world, 1.0),
        ("SM_MainIsland_Grass", main_poly, "grass", mine_world, 1.0),
        ("SM_DormIsland_Beach", dorm_poly, "beach", None, 0.35),
        ("SM_DormIsland_Grass", dorm_poly, "grass", None, 0.35),
    ]:
        m = ObjMesh(name)
        m.add_sdf_island_mesh(poly, mode=mode, mine_pos=mp, hill_scale=hscale, grid_res=72)
        generated.append(m.save(out_dir))

    # 2. Wooden Bridge
    m = ObjMesh("SM_WoodenBridge")
    m.set_material("Wood")
    m.add_box(0.0, 0.0, 0.0, 5500.0, 560.0, 50.0)
    m.add_box(-2900.0, 0.0, -35.0, 420.0, 560.0, 45.0)
    m.add_box(2900.0, 0.0, -35.0, 420.0, 560.0, 45.0)
    for x in range(-2600, 2700, 520):
        m.add_box(float(x), -255.0, 80.0, 34.0, 34.0, 150.0)
        m.add_box(float(x), 255.0, 80.0, 34.0, 34.0, 150.0)
    m.add_box(0.0, -255.0, 145.0, 5500.0, 28.0, 28.0)
    m.add_box(0.0, 255.0, 145.0, 5500.0, 28.0, 28.0)
    m.set_material("Bark")
    for x in range(-2200, 2300, 1100):
        m.add_cone(float(x), -230.0, -550.0, 0.0, 42.0, 34.0, sides=10, uv_scale=0.006)
        m.add_cone(float(x), 230.0, -550.0, 0.0, 42.0, 34.0, sides=10, uv_scale=0.006)
    generated.append(m.save(out_dir))

    # 3. Wooden Cabin
    m = ObjMesh("SM_WoodenCabin")
    m.set_material("Wood")
    m.add_box(0.0, 0.0, 140.0, 440.0, 480.0, 280.0)
    m.set_material("Bark")
    m.add_cone(0.0, 0.0, 280.0, 440.0, 360.0, 12.0, sides=4)
    m.add_box(225.0, 0.0, 110.0, 24.0, 130.0, 220.0)
    generated.append(m.save(out_dir))

    # 4. Campfire
    m = ObjMesh("SM_Campfire")
    m.set_material("Rock")
    for i in range(8):
        ang = 2.0 * math.pi * i / 8.0
        m.add_smooth_sphere(125.0 * math.cos(ang), 125.0 * math.sin(ang), 20.0, 38.0, 34.0, 26.0, rings=6, segs=8)
    m.set_material("Wood")
    m.add_box(0.0, 0.0, 28.0, 180.0, 32.0, 32.0)
    m.add_box(0.0, 0.0, 28.0, 32.0, 180.0, 32.0)
    m.set_material("Fire")
    m.add_cone(0.0, 0.0, 38.0, 165.0, 52.0, 0.0, sides=8)
    generated.append(m.save(out_dir))

    # 5. Detector Gate, Guard Ship, Night Boat, Fishing Pier, Farm Plot
    m = ObjMesh("SM_DetectorGate")
    m.add_box(0.0, -210.0, 175.0, 60.0, 50.0, 350.0)
    m.add_box(0.0, 210.0, 175.0, 60.0, 50.0, 350.0)
    m.add_box(0.0, 0.0, 340.0, 80.0, 470.0, 60.0)
    generated.append(m.save(out_dir))

    m = ObjMesh("SM_GuardShip")
    m.add_box(0.0, 0.0, 120.0, 2400.0, 700.0, 280.0)
    m.add_box(900.0, 0.0, 380.0, 500.0, 520.0, 300.0)
    m.add_box(-1100.0, 0.0, 180.0, 400.0, 420.0, 180.0)
    generated.append(m.save(out_dir))

    m = ObjMesh("SM_NightBoat")
    m.add_box(0.0, 0.0, 60.0, 800.0, 300.0, 120.0)
    m.add_box(-180.0, 0.0, 180.0, 260.0, 220.0, 140.0)
    m.add_cone(200.0, 0.0, 120.0, 420.0, 18.0, 8.0, sides=8)
    generated.append(m.save(out_dir))

    # 6. Detailed Branching Oak Tree (Schedule 1 style)
    m = ObjMesh("SM_OakTree")
    m.set_material("Bark")
    m.add_smooth_tube([(0, 0, -20), (8, -4, 140), (-6, 10, 280), (0, 0, 400)], [78.0, 46.0, 36.0, 24.0], segs=12)
    m.add_smooth_tube([(-4, 6, 260), (95, 65, 360), (145, 95, 420)], [24.0, 16.0, 10.0], segs=8)
    m.add_smooth_tube([(-4, 6, 280), (-110, 40, 380), (-155, 65, 435)], [22.0, 15.0, 9.0], segs=8)
    m.add_smooth_tube([(4, -4, 290), (20, -115, 385), (30, -165, 440)], [22.0, 14.0, 9.0], segs=8)
    m.set_material("Foliage")
    for cx, cy, cz, rx, ry, rz, sd in [
        (0, 0, 500, 210, 205, 145, 1.0),
        (140, 90, 440, 145, 140, 110, 2.0),
        (-150, 60, 455, 150, 140, 115, 3.0),
        (25, -155, 450, 145, 145, 110, 4.0),
        (70, -60, 560, 140, 135, 105, 5.0),
        (-75, -55, 540, 130, 130, 100, 6.0),
    ]:
        m.add_smooth_sphere(cx, cy, cz, rx, ry, rz, rings=9, segs=14, noise_amp=0.14, seed=sd)
    generated.append(m.save(out_dir))

    # 7. Detailed Smooth Pine Tree
    m = ObjMesh("SM_PineTree")
    m.set_material("Bark")
    m.add_smooth_tube([(0, 0, -20), (0, 0, 160), (0, 0, 420), (0, 0, 660)], [56.0, 36.0, 22.0, 8.0], segs=12)
    m.set_material("Foliage")
    for idx, (cz, rx, rz) in enumerate([(260, 225, 115), (380, 190, 105), (495, 155, 95), (600, 120, 85), (695, 85, 75)]):
        m.add_smooth_sphere(0, 0, cz, rx, rx, rz, rings=8, segs=14, noise_amp=0.16, seed=float(idx))
    generated.append(m.save(out_dir))

    # 8. Detailed Tropical Palm Tree (Smooth curved trunk + arching fronds)
    m = ObjMesh("SM_PalmTree")
    m.set_material("Bark")
    trunk_pts = [(0, 0, -20), (22, 0, 130), (60, 0, 290), (110, 0, 450), (155, 0, 610)]
    trunk_r = [46.0, 34.0, 28.0, 23.0, 18.0]
    m.add_smooth_tube(trunk_pts, trunk_r, segs=12)
    m.set_material("Foliage")
    tx, ty, tz = trunk_pts[-1]
    for f_idx in range(9):
        ang = 2.0 * math.pi * f_idx / 9.0
        ca, sa = math.cos(ang), math.sin(ang)
        f_pts = [
            (tx, ty, tz),
            (tx + ca * 95.0, ty + sa * 95.0, tz + 48.0),
            (tx + ca * 200.0, ty + sa * 200.0, tz + 15.0),
            (tx + ca * 285.0, ty + sa * 285.0, tz - 65.0),
        ]
        m.add_smooth_tube(f_pts, [24.0, 38.0, 28.0, 6.0], segs=6)
    m.add_smooth_sphere(tx, ty, tz + 10.0, 55.0, 55.0, 40.0, rings=6, segs=10, noise_amp=0.1)
    generated.append(m.save(out_dir))

    # 9. Detailed Smooth Mine Rock + Ore Crystals
    m = ObjMesh("SM_MineRock")
    m.set_material("Rock")
    m.add_smooth_sphere(0, 0, 95, 220, 195, 145, rings=10, segs=14, noise_amp=0.16, seed=1.5)
    m.set_material("Ore")
    m.add_cone(80.0, 55.0, 165.0, 370.0, 45.0, 0.0, sides=6, uv_scale=0.01)
    m.add_cone(-65.0, -45.0, 145.0, 325.0, 38.0, 0.0, sides=6, uv_scale=0.01)
    m.add_cone(12.0, -85.0, 130.0, 285.0, 32.0, 0.0, sides=6, uv_scale=0.01)
    generated.append(m.save(out_dir))

    # 10. Detailed Smooth Cliff Boulder
    m = ObjMesh("SM_CliffRock")
    m.set_material("Rock")
    m.add_smooth_sphere(0, 0, 120, 460, 410, 310, rings=12, segs=16, noise_amp=0.18, seed=3.2)
    m.add_smooth_sphere(240, 130, 60, 280, 250, 210, rings=9, segs=12, noise_amp=0.16, seed=7.1)
    generated.append(m.save(out_dir))

    # 11. Underground Mine Cave Entrance
    m = ObjMesh("SM_MineCaveEntrance")
    m.set_material("Rock")
    m.add_box(0.0, -340.0, 120.0, 1200.0, 260.0, 620.0, uv_scale=0.003)
    m.add_box(0.0, 340.0, 120.0, 1200.0, 260.0, 620.0, uv_scale=0.003)
    m.add_box(0.0, 0.0, 420.0, 1200.0, 940.0, 220.0, uv_scale=0.003)
    m.add_box(-350.0, 0.0, -140.0, 1100.0, 620.0, 80.0, uv_scale=0.003)
    m.add_box(-850.0, 0.0, 40.0, 180.0, 800.0, 580.0, uv_scale=0.003)
    m.set_material("Wood")
    for x_beam in (420.0, 80.0, -260.0, -560.0):
        m.add_box(x_beam, -200.0, 60.0, 50.0, 50.0, 480.0, uv_scale=0.006)
        m.add_box(x_beam, 200.0, 60.0, 50.0, 50.0, 480.0, uv_scale=0.006)
        m.add_box(x_beam, 0.0, 290.0, 55.0, 460.0, 55.0, uv_scale=0.006)
    generated.append(m.save(out_dir))

    # 12. Fishing Pier & Farm Plot
    m = ObjMesh("SM_FishingPier")
    m.add_box(0.0, 0.0, 120.0, 1800.0, 420.0, 35.0)
    for x in (-700, 0, 700):
        m.add_cone(float(x), -170.0, -220.0, 120.0, 28.0, 24.0, sides=10)
        m.add_cone(float(x), 170.0, -220.0, 120.0, 28.0, 24.0, sides=10)
    generated.append(m.save(out_dir))

    m = ObjMesh("SM_FarmPlot")
    m.set_material("Wood")
    m.add_box(0.0, 0.0, 25.0, 480.0, 300.0, 50.0)
    m.set_material("Grass")
    m.add_box(0.0, 0.0, 52.0, 430.0, 250.0, 16.0)
    generated.append(m.save(out_dir))

    return generated


if __name__ == "__main__":
    script_dir = os.path.dirname(os.path.abspath(__file__))
    project_root = os.path.dirname(script_dir)
    layout_file = os.path.join(script_dir, "island_layout.json")
    obj_out = os.path.join(project_root, "Content", "Art", "LowPoly")
    tex_out = os.path.join(project_root, "Content", "Art", "Textures")

    textures = generate_textures(tex_out)
    for tpath in textures:
        print(f"TEXTURE: {tpath} ({os.path.getsize(tpath)} bytes)")
    meshes = build_all_assets(obj_out, layout_file)
    for mpath in meshes:
        print(f"MESH: {mpath} ({os.path.getsize(mpath)} bytes)")
