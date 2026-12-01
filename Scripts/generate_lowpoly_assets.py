"""Procedural multi-material UV-mapped low-poly .obj + 512px stylized PNG texture generator for Rocket Yard."""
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

    def make_tex(name: str, size: int, fn) -> None:
        buf = bytearray(size * size * 4)
        for y in range(size):
            for x in range(size):
                r, g, b = fn(x, y, size)
                idx = (y * size + x) * 4
                buf[idx] = max(0, min(255, int(r)))
                buf[idx + 1] = max(0, min(255, int(g)))
                buf[idx + 2] = max(0, min(255, int(b)))
                buf[idx + 3] = 255
        out = os.path.join(tex_dir, f"{name}.png")
        write_png(out, size, size, bytes(buf))
        created.append(out)

    def grass_fn(x: int, y: int, s: int) -> tuple[float, float, float]:
        u, v = x / s * 2.0 * math.pi, y / s * 2.0 * math.pi
        n = math.sin(u * 4.0) * math.cos(v * 4.0) + 0.5 * math.sin(u * 9.0 + v * 7.0)
        tuft = 1.0 if ((x * 13 + y * 29) % 47 == 0) else 0.0
        return (62 + n * 16 + tuft * 18, 138 + n * 24 + tuft * 25, 52 + n * 10)

    def sand_fn(x: int, y: int, s: int) -> tuple[float, float, float]:
        u, v = x / s * 2.0 * math.pi, y / s * 2.0 * math.pi
        wave = math.sin(v * 6.0 + math.sin(u * 2.0) * 1.2)
        grain = ((x * 17 ^ y * 31) % 19) - 9
        return (222 + wave * 10 + grain, 194 + wave * 9 + grain, 132 + wave * 7 + grain * 0.6)

    def ocean_fn(x: int, y: int, s: int) -> tuple[float, float, float]:
        u, v = x / s * 2.0 * math.pi, y / s * 2.0 * math.pi
        ripple = math.sin(u * 3.0 + v * 2.0) + math.cos(v * 5.0 - u * 2.0) + 0.4 * math.sin(u * 11.0 - v * 9.0)
        foam = 1.0 if ripple > 1.75 else 0.0
        return (18 + foam * 165, 118 + ripple * 16 + foam * 110, 178 + ripple * 18 + foam * 65)

    def wood_fn(x: int, y: int, s: int) -> tuple[float, float, float]:
        plank_h = 32
        seam = (y % plank_h < 2) or ((x + (y // plank_h) * 64) % 128 < 2)
        grain = math.sin((y % plank_h) * 0.7 + math.sin(x * 0.08) * 2.0) * 10.0
        if seam:
            return (52, 30, 16)
        return (126 + grain, 76 + grain * 0.65, 42 + grain * 0.35)

    def bark_fn(x: int, y: int, s: int) -> tuple[float, float, float]:
        u, v = x / s * 2.0 * math.pi, y / s * 2.0 * math.pi
        furrow = math.sin(u * 16.0 + math.sin(v * 3.0) * 1.8)
        knot = math.exp(-(((u - 3.1) ** 2 + (v - 2.2) ** 2) * 8.0)) * 28.0
        speck = ((x * 19 + y * 37) % 15) - 7
        r = 84 + furrow * 18 - knot + speck
        g = 54 + furrow * 12 - knot * 0.7 + speck * 0.6
        b = 34 + furrow * 8 - knot * 0.4 + speck * 0.4
        return (r, g, b)

    def foliage_fn(x: int, y: int, s: int) -> tuple[float, float, float]:
        u, v = x / s * 2.0 * math.pi, y / s * 2.0 * math.pi
        cluster = math.sin(u * 8.0) * math.cos(v * 8.0) + 0.6 * math.sin(u * 15.0 + v * 13.0)
        highlight = 1.0 if cluster > 0.85 else 0.0
        crevice = 1.0 if cluster < -0.75 else 0.0
        r = 34 + cluster * 14 + highlight * 26 - crevice * 16
        g = 112 + cluster * 26 + highlight * 36 - crevice * 30
        b = 42 + cluster * 10 + highlight * 14 - crevice * 14
        return (r, g, b)

    def rock_detailed_fn(x: int, y: int, s: int) -> tuple[float, float, float]:
        u, v = x / s * 2.0 * math.pi, y / s * 2.0 * math.pi
        strata = math.sin(v * 7.0 + math.sin(u * 3.0) * 1.4) * 14.0
        facet = math.floor((math.sin(u * 4.0) + math.cos(v * 4.0)) * 4.0) * 8.0
        crack = 1.0 if abs(math.sin(u * 5.0 + v * 6.0)) < 0.06 else 0.0
        speck = ((x * 29 + y * 43) % 19) - 9
        moss = 1.0 if (math.sin(u * 3.0 - v * 2.0) > 0.88 and ((x + y) % 3 == 0)) else 0.0
        base = 98 + strata + facet + speck - crack * 38
        return (base - moss * 22, base + 4 + moss * 28, base + 10 - moss * 18)

    def ore_fn(x: int, y: int, s: int) -> tuple[float, float, float]:
        u, v = x / s * 2.0 * math.pi, y / s * 2.0 * math.pi
        shimmer = math.sin(u * 6.0 + v * 6.0) * 28.0
        return (65 + shimmer, 215 + shimmer, 240)

    make_tex("T_Grass_Stylized", 256, grass_fn)
    make_tex("T_Sand_Stylized", 256, sand_fn)
    make_tex("T_Wood_Planks", 256, wood_fn)
    make_tex("T_Ocean_Stylized", 512, ocean_fn)
    make_tex("T_TreeBark_Detailed", 512, bark_fn)
    make_tex("T_Foliage_Detailed", 512, foliage_fn)
    make_tex("T_Rock_Detailed", 512, rock_detailed_fn)
    make_tex("T_OreCrystal", 256, ore_fn)
    return created


class ObjMesh:
    def __init__(self, name: str):
        self.name = name
        self.verts: list[tuple[float, float, float]] = []
        self.uvs: list[tuple[float, float]] = []
        self.groups: dict[str, list[tuple[tuple[int, int], tuple[int, int], tuple[int, int]]]] = {}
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
        self.groups[self.current_mat].append(((a, a), (b, b), (c, c)))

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

    def add_cone(self, cx: float, cy: float, z_bot: float, z_top: float, r_bot: float, r_top: float, sides: int = 8, uv_scale: float = 0.005, jitter: float = 0.0) -> None:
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

    def add_polygon_terrace(self, poly_world: list[tuple[float, float]], scale_outer: float, scale_inner: float, z_outer: float, z_inner: float, z_center: float, uv_scale: float = 0.0005) -> None:
        pts = list(poly_world)
        n = len(pts)
        area = sum(pts[i][0] * pts[(i + 1) % n][1] - pts[(i + 1) % n][0] * pts[i][1] for i in range(n))
        if area < 0:
            pts.reverse()

        cx = sum(p[0] for p in pts) / n
        cy = sum(p[1] for p in pts) / n

        c_top = self.add_vert(cx, cy, z_center, uv_scale)
        c_bot = self.add_vert(cx, cy, z_outer - 80.0, uv_scale)

        inner_ring = []
        outer_ring = []
        for i, (px, py) in enumerate(pts):
            dx, dy = px - cx, py - cy
            wobble = 14.0 * math.sin(i * 1.7)
            inner_ring.append(self.add_vert(cx + dx * scale_inner, cy + dy * scale_inner, z_inner + wobble, uv_scale))
            outer_ring.append(self.add_vert(cx + dx * scale_outer, cy + dy * scale_outer, z_outer, uv_scale))

        for i in range(n):
            nxt = (i + 1) % n
            self.add_tri(c_top, inner_ring[i], inner_ring[nxt])
            self.add_quad(inner_ring[i], outer_ring[i], outer_ring[nxt], inner_ring[nxt])
            self.add_tri(c_bot, outer_ring[nxt], outer_ring[i])

    def save(self, out_dir: str) -> str:
        path = os.path.join(out_dir, f"{self.name}.obj")
        with open(path, "w", encoding="utf-8") as f:
            f.write(f"# Rocket Yard UV-Mapped Low-Poly Asset: {self.name}\n")
            f.write(f"o {self.name}\n")
            for x, y, z in self.verts:
                f.write(f"v {x} {y} {z}\n")
            for u, v in self.uvs:
                f.write(f"vt {u} {v}\n")
            for mat_name, faces in self.groups.items():
                f.write(f"usemtl {mat_name}\n")
                for (va, ta), (vb, tb), (vc, tc) in faces:
                    f.write(f"f {va}/{ta} {vb}/{tb} {vc}/{tc}\n")
        return path


def build_all_assets(out_dir: str, layout_path: str) -> list[str]:
    os.makedirs(out_dir, exist_ok=True)
    with open(layout_path, "r", encoding="utf-8") as f:
        layout = json.load(f)

    main_poly = [to_world(x, y) for x, y in layout["main"]]
    dorm_poly = [to_world(x, y) for x, y in layout["dorm"]]
    generated = []

    # 1. Main Island Beach & Grass
    m = ObjMesh("SM_MainIsland_Beach")
    m.add_polygon_terrace(main_poly, scale_outer=1.12, scale_inner=0.96, z_outer=-220.0, z_inner=135.0, z_center=145.0)
    generated.append(m.save(out_dir))

    m = ObjMesh("SM_MainIsland_Grass")
    m.add_polygon_terrace(main_poly, scale_outer=0.96, scale_inner=0.72, z_outer=120.0, z_inner=350.0, z_center=370.0)
    generated.append(m.save(out_dir))

    # 2. Mini Dorm Island Beach & Grass
    m = ObjMesh("SM_DormIsland_Beach")
    m.add_polygon_terrace(dorm_poly, scale_outer=1.14, scale_inner=0.94, z_outer=-220.0, z_inner=135.0, z_center=145.0)
    generated.append(m.save(out_dir))

    m = ObjMesh("SM_DormIsland_Grass")
    m.add_polygon_terrace(dorm_poly, scale_outer=0.94, scale_inner=0.70, z_outer=120.0, z_inner=340.0, z_center=355.0)
    generated.append(m.save(out_dir))

    # 3. Wooden Bridge (deck + railings + sloped anchor ramps + ocean pilings)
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
        m.add_cone(float(x), -230.0, -550.0, 0.0, 42.0, 34.0, sides=6, uv_scale=0.006)
        m.add_cone(float(x), 230.0, -550.0, 0.0, 42.0, 34.0, sides=6, uv_scale=0.006)
    generated.append(m.save(out_dir))

    # 4. Wooden Cabin (Wood walls + Bark pitched roof & frame)
    m = ObjMesh("SM_WoodenCabin")
    m.set_material("Wood")
    m.add_box(0.0, 0.0, 140.0, 440.0, 480.0, 280.0)
    m.set_material("Bark")
    m.add_cone(0.0, 0.0, 280.0, 440.0, 360.0, 12.0, sides=4)
    m.add_box(225.0, 0.0, 110.0, 24.0, 130.0, 220.0)
    generated.append(m.save(out_dir))

    # 5. Campfire (Rock ring + Wood logs + Fire crystal)
    m = ObjMesh("SM_Campfire")
    m.set_material("Rock")
    for i in range(8):
        ang = 2.0 * math.pi * i / 8.0
        m.add_box(125.0 * math.cos(ang), 125.0 * math.sin(ang), 22.0, 62.0, 62.0, 44.0)
    m.set_material("Wood")
    m.add_box(0.0, 0.0, 28.0, 180.0, 32.0, 32.0)
    m.add_box(0.0, 0.0, 28.0, 32.0, 180.0, 32.0)
    m.set_material("Fire")
    m.add_cone(0.0, 0.0, 38.0, 165.0, 52.0, 0.0, sides=6)
    generated.append(m.save(out_dir))

    # 6. Detector Gate
    m = ObjMesh("SM_DetectorGate")
    m.add_box(0.0, -210.0, 175.0, 60.0, 50.0, 350.0)
    m.add_box(0.0, 210.0, 175.0, 60.0, 50.0, 350.0)
    m.add_box(0.0, 0.0, 340.0, 80.0, 470.0, 60.0)
    generated.append(m.save(out_dir))

    # 7. Guard Ship
    m = ObjMesh("SM_GuardShip")
    m.add_box(0.0, 0.0, 120.0, 2400.0, 700.0, 280.0)
    m.add_box(900.0, 0.0, 380.0, 500.0, 520.0, 300.0)
    m.add_box(-1100.0, 0.0, 180.0, 400.0, 420.0, 180.0)
    generated.append(m.save(out_dir))

    # 8. Night Boat
    m = ObjMesh("SM_NightBoat")
    m.add_box(0.0, 0.0, 60.0, 800.0, 300.0, 120.0)
    m.add_box(-180.0, 0.0, 180.0, 260.0, 220.0, 140.0)
    m.add_cone(200.0, 0.0, 120.0, 420.0, 18.0, 8.0, sides=6)
    generated.append(m.save(out_dir))

    # 9. Multi-material Pine Tree (Bark + 4 Foliage tiers)
    m = ObjMesh("SM_PineTree")
    m.set_material("Bark")
    m.add_cone(0.0, 0.0, 0.0, 260.0, 42.0, 26.0, sides=7, uv_scale=0.008)
    m.set_material("Foliage")
    m.add_cone(0.0, 0.0, 170.0, 410.0, 210.0, 30.0, sides=8, uv_scale=0.006, jitter=0.12)
    m.add_cone(0.0, 0.0, 320.0, 550.0, 165.0, 24.0, sides=8, uv_scale=0.006, jitter=0.12)
    m.add_cone(0.0, 0.0, 450.0, 670.0, 120.0, 18.0, sides=8, uv_scale=0.006, jitter=0.10)
    m.add_cone(0.0, 0.0, 570.0, 760.0, 75.0, 0.0, sides=7, uv_scale=0.006)
    generated.append(m.save(out_dir))

    # 10. Multi-material Tropical Palm Tree (Bark + Fronds)
    m = ObjMesh("SM_PalmTree")
    m.set_material("Bark")
    for seg in range(5):
        z0, z1 = seg * 120.0, (seg + 1) * 120.0
        ox0 = (seg ** 1.4) * 18.0
        ox1 = ((seg + 1) ** 1.4) * 18.0
        m.add_cone(ox0, 0.0, z0, z1, 36.0 - seg * 4.0, 32.0 - seg * 4.0, sides=6, uv_scale=0.008)
    top_x = (5 ** 1.4) * 18.0
    m.set_material("Foliage")
    for f_idx in range(7):
        ang = 2.0 * math.pi * f_idx / 7.0
        fx = top_x + math.cos(ang) * 160.0
        fy = math.sin(ang) * 160.0
        m.add_box(fx, fy, 595.0, 240.0, 65.0, 22.0, uv_scale=0.006)
    m.add_cone(top_x, 0.0, 580.0, 660.0, 80.0, 0.0, sides=7, uv_scale=0.006)
    generated.append(m.save(out_dir))

    # 11. Multi-material Mine Rock (Rock + Ore crystals)
    m = ObjMesh("SM_MineRock")
    m.set_material("Rock")
    m.add_cone(0.0, 0.0, 0.0, 260.0, 240.0, 130.0, sides=8, uv_scale=0.004, jitter=0.18)
    m.set_material("Ore")
    m.add_cone(75.0, 55.0, 175.0, 375.0, 48.0, 0.0, sides=5, uv_scale=0.01)
    m.add_cone(-65.0, -45.0, 155.0, 330.0, 40.0, 0.0, sides=5, uv_scale=0.01)
    m.add_cone(10.0, -85.0, 140.0, 290.0, 34.0, 0.0, sides=5, uv_scale=0.01)
    generated.append(m.save(out_dir))

    # 12. Large Jagged Cliff Rock
    m = ObjMesh("SM_CliffRock")
    m.set_material("Rock")
    m.add_cone(0.0, 0.0, -150.0, 420.0, 520.0, 210.0, sides=9, uv_scale=0.003, jitter=0.22)
    m.add_cone(220.0, 120.0, -120.0, 290.0, 310.0, 90.0, sides=7, uv_scale=0.003, jitter=0.20)
    generated.append(m.save(out_dir))

    # 13. Underground Mine Cave Entrance & Descending Tunnel (Rock + Wood supports)
    m = ObjMesh("SM_MineCaveEntrance")
    m.set_material("Rock")
    # Outer rocky hillside arch & side walls
    m.add_box(0.0, -340.0, 120.0, 1200.0, 260.0, 620.0, uv_scale=0.003)
    m.add_box(0.0, 340.0, 120.0, 1200.0, 260.0, 620.0, uv_scale=0.003)
    m.add_box(0.0, 0.0, 420.0, 1200.0, 940.0, 220.0, uv_scale=0.003)
    # Underground descending tunnel floor & back wall (goes below ground to Z = -320)
    m.add_box(-350.0, 0.0, -140.0, 1100.0, 620.0, 80.0, uv_scale=0.003)
    m.add_box(-850.0, 0.0, 40.0, 180.0, 800.0, 580.0, uv_scale=0.003)
    m.set_material("Wood")
    for x_beam in (420.0, 80.0, -260.0, -560.0):
        m.add_box(x_beam, -200.0, 60.0, 50.0, 50.0, 480.0, uv_scale=0.006)
        m.add_box(x_beam, 200.0, 60.0, 50.0, 50.0, 480.0, uv_scale=0.006)
        m.add_box(x_beam, 0.0, 290.0, 55.0, 460.0, 55.0, uv_scale=0.006)
    generated.append(m.save(out_dir))

    # 14. Fishing Pier
    m = ObjMesh("SM_FishingPier")
    m.add_box(0.0, 0.0, 120.0, 1800.0, 420.0, 35.0)
    for x in (-700, 0, 700):
        m.add_cone(float(x), -170.0, -220.0, 120.0, 28.0, 24.0, sides=6)
        m.add_cone(float(x), 170.0, -220.0, 120.0, 28.0, 24.0, sides=6)
    generated.append(m.save(out_dir))

    # 15. Farm Plot (Wood frame + Grass crop bed)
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
