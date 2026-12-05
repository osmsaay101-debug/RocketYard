"""Generate 9 stylized low-poly 10-player cave .obj assets matching Rocket Yard's Scrapyard-DIY scale (1m = 100 UU)."""
import math
import os


class CaveObjMesh:
    def __init__(self, name: str):
        self.name = name
        self.verts: list[tuple[float, float, float]] = []
        self.uvs: list[tuple[float, float]] = []
        self.groups: dict[str, list[tuple[int, int, int]]] = {}
        self.current_mat = "Rock"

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

    def add_faceted_rock(self, cx: float, cy: float, cz: float, rx: float, ry: float, rz: float, seed: float = 0.0, segs: int = 8, rings: int = 5) -> None:
        top_v = self.add_vert(cx, cy, cz + rz * 0.95, 0.005)
        bot_v = self.add_vert(cx, cy, cz - rz * 0.85, 0.005)
        rows = []
        for r in range(1, rings):
            phi = math.pi * r / rings
            sp, cp = math.sin(phi), math.cos(phi)
            row = []
            for s in range(segs):
                theta = 2.0 * math.pi * s / segs
                n = 1.0 + 0.18 * math.sin(theta * 3.0 + phi * 2.0 + seed) + 0.12 * math.cos(theta * 5.0 - seed)
                row.append(self.add_vert(
                    cx + rx * n * sp * math.cos(theta),
                    cy + ry * n * sp * math.sin(theta),
                    cz + rz * n * cp,
                    0.005,
                ))
            rows.append(row)
        for s in range(segs):
            nxt = (s + 1) % segs
            self.add_tri(top_v, rows[0][s], rows[0][nxt])
            self.add_tri(bot_v, rows[-1][nxt], rows[-1][s])
        for r in range(len(rows) - 1):
            r0, r1 = rows[r], rows[r + 1]
            for s in range(segs):
                nxt = (s + 1) % segs
                self.add_quad(r0[s], r1[s], r1[nxt], r0[nxt])

    def add_crystal_shard(self, bx: float, by: float, bz: float, height: float, rad: float, tilt_x: float = 0.0, tilt_y: float = 0.0, sides: int = 6) -> None:
        base_ring = []
        mid_ring = []
        for i in range(sides):
            ang = 2.0 * math.pi * i / sides
            ca, sa = math.cos(ang), math.sin(ang)
            base_ring.append(self.add_vert(bx + rad * ca, by + rad * sa, bz, 0.01))
            mid_ring.append(self.add_vert(
                bx + rad * 0.82 * ca + tilt_x * height * 0.72,
                by + rad * 0.82 * sa + tilt_y * height * 0.72,
                bz + height * 0.72,
                0.01,
            ))
        tip = self.add_vert(bx + tilt_x * height, by + tilt_y * height, bz + height, 0.01)
        bot_c = self.add_vert(bx, by, bz, 0.01)
        for i in range(sides):
            nxt = (i + 1) % sides
            self.add_tri(bot_c, base_ring[nxt], base_ring[i])
            self.add_quad(base_ring[i], base_ring[nxt], mid_ring[nxt], mid_ring[i])
            self.add_tri(mid_ring[i], mid_ring[nxt], tip)

    def add_stalactite(self, bx: float, by: float, z_ceil: float, length: float, rad: float, sides: int = 6) -> None:
        ring = []
        for i in range(sides):
            ang = 2.0 * math.pi * i / sides
            ring.append(self.add_vert(bx + rad * math.cos(ang), by + rad * math.sin(ang), z_ceil, 0.006))
        tip = self.add_vert(bx, by, z_ceil - length, 0.006)
        top_c = self.add_vert(bx, by, z_ceil, 0.006)
        for i in range(sides):
            nxt = (i + 1) % sides
            self.add_tri(top_c, ring[i], ring[nxt])
            self.add_tri(ring[nxt], ring[i], tip)

    def add_hollow_arch_segment(self, x0: float, x1: float, half_w: float, height: float, thickness: float = 95.0, arch_segs: int = 10) -> None:
        # Walkable floor slab (Z = -40..0)
        self.set_material("Rock")
        self.add_box((x0 + x1) * 0.5, 0.0, -25.0, abs(x1 - x0), (half_w + thickness) * 2.0, 50.0, 0.003)

        # Build thick curved rock arch from right floor (+Y) over top to left floor (-Y)
        inner_0 = []
        inner_1 = []
        outer_0 = []
        outer_1 = []
        wall_h = height * 0.45
        arch_r = half_w

        profile_pts = [
            (half_w, 0.0),
            (half_w, wall_h),
        ]
        for i in range(1, arch_segs):
            ang = math.pi * i / arch_segs
            py = arch_r * math.cos(ang)
            pz = wall_h + (height - wall_h) * math.sin(ang)
            profile_pts.append((py, pz))
        profile_pts.append((-half_w, wall_h))
        profile_pts.append((-half_w, 0.0))

        for idx, (py, pz) in enumerate(profile_pts):
            jitter_in = 14.0 * math.sin(idx * 2.1 + x0 * 0.01)
            jitter_out = 26.0 * math.cos(idx * 1.7 + x1 * 0.01)
            scale_y = 1.0 if (idx == 0 or idx == len(profile_pts) - 1) else (1.0 - jitter_in / max(half_w, 1.0) * 0.15)
            iy = py * scale_y
            iz = max(0.0, pz + (jitter_in if 1 < idx < len(profile_pts) - 2 else 0.0))

            norm_y = py / (abs(py) + pz + 1e-5)
            norm_z = max(0.0, pz - wall_h * 0.5) / (abs(py) + pz + 1e-5)
            nlen = math.hypot(norm_y, norm_z) + 1e-6
            oy = py + (norm_y / nlen) * (thickness + abs(jitter_out))
            oz = pz + (norm_z / nlen) * (thickness + abs(jitter_out))
            if idx == 0 or idx == len(profile_pts) - 1:
                oy = math.copysign(half_w + thickness, py)
                oz = 0.0

            inner_0.append(self.add_vert(x0, iy, iz, 0.003))
            inner_1.append(self.add_vert(x1, iy, iz, 0.003))
            outer_0.append(self.add_vert(x0, oy, oz, 0.003))
            outer_1.append(self.add_vert(x1, oy, oz, 0.003))

        for i in range(len(profile_pts) - 1):
            # Inner ceiling/wall faces (facing inward)
            self.add_quad(inner_0[i], inner_1[i], inner_1[i + 1], inner_0[i + 1])
            # Outer rock shell faces (facing outward)
            self.add_quad(outer_0[i], outer_0[i + 1], outer_1[i + 1], outer_1[i])

        # Cap front (x0) and back (x1) thickness rims
        for i in range(len(profile_pts) - 1):
            self.add_quad(inner_0[i], inner_0[i + 1], outer_0[i + 1], outer_0[i])
            self.add_quad(inner_1[i], outer_1[i], outer_1[i + 1], inner_1[i + 1])

    def compute_smooth_normals(self) -> list[tuple[float, float, float]]:
        acc = [[0.0, 0.0, 0.0] for _ in range(len(self.verts))]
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
            f.write(f"# Rocket Yard Cave Asset: {self.name}\n")
            f.write(f"o {self.name}\n")
            for x, y, z in self.verts:
                f.write(f"v {x} {-y} {z}\n")
            for u, v in self.uvs:
                f.write(f"vt {u} {v}\n")
            for nx, ny, nz in normals:
                f.write(f"vn {nx} {-ny} {nz}\n")
            for mat_name, faces in self.groups.items():
                if not faces:
                    continue
                f.write(f"usemtl {mat_name}\n")
                for a, b, c in faces:
                    f.write(f"f {a}/{a}/{a} {c}/{c}/{c} {b}/{b}/{b}\n")
        return path


def build_entrance_portal() -> CaveObjMesh:
    m = CaveObjMesh("SM_Cave_EntrancePortal")
    m.add_hollow_arch_segment(-300.0, 300.0, 350.0, 460.0, thickness=110.0)
    # Chunky boulders framing the mouth
    m.set_material("Rock")
    for idx, (bx, by, bz, rx, ry, rz) in enumerate([
        (-280, -390, 130, 140, 130, 150),
        (-280, 390, 130, 140, 130, 150),
        (-260, -240, 440, 150, 160, 110),
        (-260, 240, 440, 150, 160, 110),
        (-250, 0, 490, 160, 210, 95),
    ]):
        m.add_faceted_rock(bx, by, bz, rx, ry, rz, seed=idx * 1.3)
    # Heavy timber portal frame
    m.set_material("Wood")
    for px in (-240.0, 180.0):
        m.add_box(px, -315.0, 185.0, 44.0, 44.0, 370.0)
        m.add_box(px, 315.0, 185.0, 44.0, 44.0, 370.0)
        m.add_box(px, 0.0, 380.0, 48.0, 690.0, 44.0)
    return m


def build_tunnel_wide() -> CaveObjMesh:
    m = CaveObjMesh("SM_Cave_TunnelWide")
    m.add_hollow_arch_segment(-500.0, 0.0, 325.0, 440.0, thickness=95.0)
    m.add_hollow_arch_segment(0.0, 500.0, 325.0, 440.0, thickness=95.0)
    m.set_material("Wood")
    for px in (-350.0, 0.0, 350.0):
        m.add_box(px, -295.0, 175.0, 38.0, 38.0, 350.0)
        m.add_box(px, 295.0, 175.0, 38.0, 38.0, 350.0)
        m.add_box(px, 0.0, 360.0, 42.0, 630.0, 38.0)
    return m


def build_hollow_room(name: str, half_x: float, half_y: float, height: float, wall_t: float, door_half_w: float, door_h: float, openings: tuple[str, ...], add_crystals: bool = False) -> CaveObjMesh:
    m = CaveObjMesh(name)
    m.set_material("Rock")
    # Walkable flat floor slab
    m.add_box(0.0, 0.0, -30.0, (half_x + wall_t) * 2.0, (half_y + wall_t) * 2.0, 60.0, 0.0025)
    # Ceiling rock slab with stalactites
    m.add_box(0.0, 0.0, height + wall_t * 0.5, (half_x + wall_t) * 2.0, (half_y + wall_t) * 2.0, wall_t, 0.0025)

    def add_wall_with_optional_door(side: str):
        has_door = side in openings
        if side in ("N", "S"):
            wx = half_x + wall_t * 0.5 if side == "N" else -(half_x + wall_t * 0.5)
            if not has_door:
                m.add_box(wx, 0.0, height * 0.5, wall_t, half_y * 2.0 + wall_t * 2.0, height, 0.003)
            else:
                seg_w = half_y - door_half_w
                m.add_box(wx, -(door_half_w + seg_w * 0.5), height * 0.5, wall_t, seg_w, height, 0.003)
                m.add_box(wx, (door_half_w + seg_w * 0.5), height * 0.5, wall_t, seg_w, height, 0.003)
                lintel_h = height - door_h
                m.add_box(wx, 0.0, door_h + lintel_h * 0.5, wall_t, door_half_w * 2.0, lintel_h, 0.003)
        else:
            wy = half_y + wall_t * 0.5 if side == "E" else -(half_y + wall_t * 0.5)
            if not has_door:
                m.add_box(0.0, wy, height * 0.5, half_x * 2.0 + wall_t * 2.0, wall_t, height, 0.003)
            else:
                seg_x = half_x - door_half_w
                m.add_box(-(door_half_w + seg_x * 0.5), wy, height * 0.5, seg_x, wall_t, height, 0.003)
                m.add_box((door_half_w + seg_x * 0.5), wy, height * 0.5, seg_x, wall_t, height, 0.003)
                lintel_h = height - door_h
                m.add_box(0.0, wy, door_h + lintel_h * 0.5, door_half_w * 2.0, wall_t, lintel_h, 0.003)

    for s in ("N", "S", "E", "W"):
        add_wall_with_optional_door(s)

    # Interior faceted corner rock formations so room feels organic & cavernous
    for idx, (cx, cy) in enumerate([
        (-half_x * 0.85, -half_y * 0.85),
        (half_x * 0.85, -half_y * 0.85),
        (half_x * 0.85, half_y * 0.85),
        (-half_x * 0.85, half_y * 0.85),
    ]):
        m.add_faceted_rock(cx, cy, height * 0.38, 280.0, 280.0, height * 0.48, seed=idx * 2.1)
        m.add_stalactite(cx * 0.7, cy * 0.7, height, 150.0 + (idx % 2) * 55.0, 75.0)

    if add_crystals:
        m.set_material("Crystal")
        for idx, (cx, cy) in enumerate([(-650, -650), (650, -650), (650, 650), (-650, 650), (0, 550), (0, -550)]):
            m.add_crystal_shard(cx, cy, height, -190.0, 48.0, tilt_x=0.12 * (1 if idx % 2 == 0 else -1))
    else:
        m.set_material("Wood")
        for px, py in [(-half_x * 0.62, -half_y * 0.62), (half_x * 0.62, -half_y * 0.62), (half_x * 0.62, half_y * 0.62), (-half_x * 0.62, half_y * 0.62)]:
            m.add_box(px, py, height * 0.5, 58.0, 58.0, height)

    return m


def build_minecart() -> CaveObjMesh:
    m = CaveObjMesh("SM_Cave_Minecart")
    m.set_material("Metal")
    # Tub walls & bottom
    m.add_box(0.0, 0.0, 32.0, 150.0, 100.0, 16.0)
    m.add_box(-70.0, 0.0, 68.0, 14.0, 100.0, 64.0)
    m.add_box(70.0, 0.0, 68.0, 14.0, 100.0, 64.0)
    m.add_box(0.0, -45.0, 68.0, 150.0, 12.0, 64.0)
    m.add_box(0.0, 45.0, 68.0, 150.0, 12.0, 64.0)
    # 4 Wheels
    for wx in (-48.0, 48.0):
        for wy in (-48.0, 48.0):
            m.add_box(wx, wy, 16.0, 28.0, 12.0, 28.0)
    # Timber push handles
    m.set_material("Wood")
    m.add_box(-86.0, 0.0, 88.0, 18.0, 86.0, 14.0)
    m.add_box(86.0, 0.0, 88.0, 18.0, 86.0, 14.0)
    return m


def build_rail_straight() -> CaveObjMesh:
    m = CaveObjMesh("SM_Cave_RailStraight")
    m.set_material("Wood")
    for i in range(6):
        sx = -250.0 + i * 100.0
        m.add_box(sx, 0.0, 6.0, 24.0, 140.0, 12.0)
    m.set_material("Metal")
    m.add_box(0.0, -52.0, 16.0, 600.0, 12.0, 12.0)
    m.add_box(0.0, 52.0, 16.0, 600.0, 12.0, 12.0)
    return m


def build_crystal_vein() -> CaveObjMesh:
    m = CaveObjMesh("SM_Cave_CrystalVein")
    m.set_material("Rock")
    m.add_faceted_rock(0.0, 0.0, 45.0, 75.0, 75.0, 55.0, seed=3.4)
    m.set_material("Crystal")
    m.add_crystal_shard(0.0, 0.0, 65.0, 115.0, 24.0, 0.05, -0.04)
    m.add_crystal_shard(-26.0, 18.0, 55.0, 85.0, 18.0, -0.22, 0.14)
    m.add_crystal_shard(28.0, -14.0, 55.0, 92.0, 19.0, 0.24, -0.18)
    m.add_crystal_shard(10.0, 28.0, 50.0, 74.0, 15.0, 0.10, 0.26)
    m.add_crystal_shard(-18.0, -24.0, 50.0, 68.0, 15.0, -0.18, -0.22)
    return m


def build_rubble_collapse() -> CaveObjMesh:
    m = CaveObjMesh("SM_Cave_RubbleCollapse")
    m.set_material("Rock")
    boulders = [
        (0.0, 0.0, 90.0, 140.0, 160.0, 110.0),
        (-95.0, -120.0, 80.0, 120.0, 130.0, 95.0),
        (95.0, 120.0, 80.0, 120.0, 130.0, 95.0),
        (-70.0, 140.0, 115.0, 110.0, 120.0, 120.0),
        (75.0, -145.0, 115.0, 110.0, 120.0, 120.0),
        (0.0, -40.0, 200.0, 125.0, 150.0, 105.0),
        (10.0, 75.0, 195.0, 115.0, 135.0, 95.0),
    ]
    for idx, (bx, by, bz, rx, ry, rz) in enumerate(boulders):
        m.add_faceted_rock(bx, by, bz, rx, ry, rz, seed=idx * 1.9)
    return m


def build_lantern_post() -> CaveObjMesh:
    m = CaveObjMesh("SM_Cave_LanternPost")
    m.set_material("Wood")
    m.add_box(0.0, 0.0, 125.0, 22.0, 22.0, 250.0)
    m.add_box(24.0, 0.0, 236.0, 58.0, 16.0, 16.0)
    m.set_material("Metal")
    m.add_box(46.0, 0.0, 206.0, 24.0, 24.0, 34.0)
    return m


def generate_all_cave_assets(out_dir: str) -> list[str]:
    os.makedirs(out_dir, exist_ok=True)
    builders = [
        build_entrance_portal(),
        build_tunnel_wide(),
        build_hollow_room("SM_Cave_CentralHall", 1200.0, 1200.0, 700.0, 120.0, 325.0, 440.0, ("N", "S", "E", "W"), add_crystals=False),
        build_hollow_room("SM_Cave_CrystalChamber", 1100.0, 900.0, 650.0, 120.0, 325.0, 440.0, ("S", "E"), add_crystals=True),
        build_minecart(),
        build_rail_straight(),
        build_crystal_vein(),
        build_rubble_collapse(),
        build_lantern_post(),
    ]
    paths = []
    for mesh in builders:
        paths.append(mesh.save(out_dir))
    return paths


if __name__ == "__main__":
    target_dir = os.path.abspath(os.path.join(os.path.dirname(__file__), "..", "Content", "Art", "Cave"))
    created = generate_all_cave_assets(target_dir)
    for p in created:
        print(f"Generated: {p} ({os.path.getsize(p)} bytes)")
