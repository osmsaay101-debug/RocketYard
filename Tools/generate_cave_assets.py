"""Generate 12 stylized low-poly 8-player sloped organic cave .obj assets (1m = 100 UU)."""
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

    def add_sloped_beam(
        self,
        cx: float,
        cy: float,
        cz: float,
        sx: float,
        sy: float,
        sz: float,
        pitch_rad: float,
        uv_scale: float = 0.005,
    ) -> None:
        hx, hy, hz = sx * 0.5, sy * 0.5, sz * 0.5
        cp, sp = math.cos(pitch_rad), math.sin(pitch_rad)
        corners = [
            (-hx, -hy, -hz), (hx, -hy, -hz), (hx, hy, -hz), (-hx, hy, -hz),
            (-hx, -hy, hz), (hx, -hy, hz), (hx, hy, hz), (-hx, hy, hz),
        ]
        v = []
        for lx, ly, lz in corners:
            rx = lx * cp - lz * sp
            rz = lx * sp + lz * cp
            v.append(self.add_vert(cx + rx, cy + ly, cz + rz, uv_scale))
        self.add_quad(v[0], v[3], v[2], v[1])
        self.add_quad(v[4], v[5], v[6], v[7])
        self.add_quad(v[0], v[1], v[5], v[4])
        self.add_quad(v[1], v[2], v[6], v[5])
        self.add_quad(v[2], v[3], v[7], v[6])
        self.add_quad(v[3], v[0], v[4], v[7])

    def add_sloped_floor_slab(self, x0: float, x1: float, half_y: float, z0: float, z1: float, depth: float = 55.0) -> None:
        v = [
            self.add_vert(x0, -half_y, z0 - depth, 0.003),
            self.add_vert(x1, -half_y, z1 - depth, 0.003),
            self.add_vert(x1, half_y, z1 - depth, 0.003),
            self.add_vert(x0, half_y, z0 - depth, 0.003),
            self.add_vert(x0, -half_y, z0, 0.003),
            self.add_vert(x1, -half_y, z1, 0.003),
            self.add_vert(x1, half_y, z1, 0.003),
            self.add_vert(x0, half_y, z0, 0.003),
        ]
        self.add_quad(v[0], v[3], v[2], v[1])
        self.add_quad(v[4], v[5], v[6], v[7])
        self.add_quad(v[0], v[1], v[5], v[4])
        self.add_quad(v[1], v[2], v[6], v[5])
        self.add_quad(v[2], v[3], v[7], v[6])
        self.add_quad(v[3], v[0], v[4], v[7])

    def add_faceted_rock(
        self,
        cx: float,
        cy: float,
        cz: float,
        rx: float,
        ry: float,
        rz: float,
        seed: float = 0.0,
        segs: int = 8,
        rings: int = 5,
    ) -> None:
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
                row.append(
                    self.add_vert(
                        cx + rx * n * sp * math.cos(theta),
                        cy + ry * n * sp * math.sin(theta),
                        cz + rz * n * cp,
                        0.005,
                    )
                )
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

    def add_crystal_shard(
        self,
        bx: float,
        by: float,
        bz: float,
        height: float,
        rad: float,
        tilt_x: float = 0.0,
        tilt_y: float = 0.0,
        sides: int = 6,
    ) -> None:
        base_ring = []
        mid_ring = []
        for i in range(sides):
            ang = 2.0 * math.pi * i / sides
            ca, sa = math.cos(ang), math.sin(ang)
            base_ring.append(self.add_vert(bx + rad * ca, by + rad * sa, bz, 0.01))
            mid_ring.append(
                self.add_vert(
                    bx + rad * 0.82 * ca + tilt_x * height * 0.72,
                    by + rad * 0.82 * sa + tilt_y * height * 0.72,
                    bz + height * 0.72,
                    0.01,
                )
            )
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
            ring.append(self.add_vert(bx + rad * math.cos(ang), by + rad * math.sin(ang), z_ceil + 15.0, 0.006))
        tip = self.add_vert(bx + rad * 0.12, by - rad * 0.08, z_ceil - length, 0.006)
        top_c = self.add_vert(bx, by, z_ceil + 15.0, 0.006)
        for i in range(sides):
            nxt = (i + 1) % sides
            self.add_tri(top_c, ring[i], ring[nxt])
            self.add_tri(ring[nxt], ring[i], tip)

    def add_hollow_arch_segment(
        self,
        x0: float,
        x1: float,
        half_w: float,
        height: float,
        thickness: float = 95.0,
        arch_segs: int = 12,
        z0: float = 0.0,
        z1: float = 0.0,
        mid_widen0: float = 0.0,
        mid_widen1: float = 0.0,
        cap_front: bool = True,
        cap_back: bool = True,
    ) -> None:
        self.set_material("Rock")
        max_hw = half_w + max(mid_widen0, mid_widen1, 0.0) + thickness
        self.add_sloped_floor_slab(x0, x1, max_hw, z0, z1, depth=55.0)

        def make_profile(x_pos: float, widen: float) -> tuple[list[tuple[float, float]], list[tuple[float, float]]]:
            eff_w = half_w + widen
            eff_h = height + widen * 0.35
            wall_h = eff_h * 0.42
            pts = [(eff_w, 0.0), (eff_w, wall_h)]
            for i in range(1, arch_segs):
                ang = math.pi * i / arch_segs
                py = eff_w * math.cos(ang)
                pz = wall_h + (eff_h - wall_h) * math.sin(ang)
                pts.append((py, pz))
            pts.append((-eff_w, wall_h))
            pts.append((-eff_w, 0.0))

            in_pts = []
            out_pts = []
            for idx, (py, pz) in enumerate(pts):
                jitter_in = 16.0 * math.sin(idx * 2.1 + x_pos * 0.012)
                jitter_out = 28.0 * math.cos(idx * 1.7 + x_pos * 0.009)
                scale_y = 1.0 if (idx == 0 or idx == len(pts) - 1) else (1.0 - jitter_in / max(eff_w, 1.0) * 0.14)
                iy = py * scale_y
                iz = max(0.0, pz + (jitter_in if 1 < idx < len(pts) - 2 else 0.0))

                norm_y = py / (abs(py) + pz + 1e-5)
                norm_z = max(0.0, pz - wall_h * 0.45) / (abs(py) + pz + 1e-5)
                nlen = math.hypot(norm_y, norm_z) + 1e-6
                oy = py + (norm_y / nlen) * (thickness + abs(jitter_out))
                oz = pz + (norm_z / nlen) * (thickness + abs(jitter_out))
                if idx == 0 or idx == len(pts) - 1:
                    oy = math.copysign(max_hw, py)
                    oz = 0.0
                in_pts.append((iy, iz))
                out_pts.append((oy, oz))
            return in_pts, out_pts

        in0, out0 = make_profile(x0, mid_widen0)
        in1, out1 = make_profile(x1, mid_widen1)

        inner_0 = [self.add_vert(x0, iy, z0 + iz, 0.003) for iy, iz in in0]
        inner_1 = [self.add_vert(x1, iy, z1 + iz, 0.003) for iy, iz in in1]
        outer_0 = [self.add_vert(x0, oy, z0 + oz, 0.003) for oy, oz in out0]
        outer_1 = [self.add_vert(x1, oy, z1 + oz, 0.003) for oy, oz in out1]

        for i in range(len(in0) - 1):
            self.add_quad(inner_0[i], inner_1[i], inner_1[i + 1], inner_0[i + 1])
            self.add_quad(outer_0[i], outer_0[i + 1], outer_1[i + 1], outer_1[i])

        if cap_front:
            for i in range(len(in0) - 1):
                self.add_quad(inner_0[i], inner_0[i + 1], outer_0[i + 1], outer_0[i])
        if cap_back:
            for i in range(len(in0) - 1):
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
    m.add_hollow_arch_segment(-300.0, 300.0, 340.0, 450.0, thickness=125.0, z0=0.0, z1=0.0)
    m.set_material("Rock")
    # Craggy mountain brow & cliff boulders framing the outside entrance
    boulders = [
        (-290, -405, 130, 155, 140, 165),
        (-290, 405, 130, 155, 140, 165),
        (-270, -255, 435, 165, 175, 125),
        (-270, 255, 435, 165, 175, 125),
        (-255, 0, 505, 185, 230, 115),
        (-120, -445, 290, 180, 145, 220),
        (-120, 445, 290, 180, 145, 220),
        (90, 0, 560, 260, 440, 130),
    ]
    for idx, (bx, by, bz, rx, ry, rz) in enumerate(boulders):
        m.add_faceted_rock(bx, by, bz, rx, ry, rz, seed=idx * 1.4)

    m.add_stalactite(-210.0, -140.0, 440.0, 95.0, 42.0)
    m.add_stalactite(-200.0, 120.0, 445.0, 105.0, 46.0)

    # Heavy weathered timber portal frame
    m.set_material("Wood")
    for px in (-240.0, 120.0):
        m.add_box(px, -310.0, 185.0, 44.0, 44.0, 370.0)
        m.add_box(px, 310.0, 185.0, 44.0, 44.0, 370.0)
        m.add_box(px, 0.0, 382.0, 48.0, 680.0, 44.0)
    return m


def build_darkness_veil() -> CaveObjMesh:
    """Black curtain mesh recessed inside the portal mouth so the cave looks pitch-black from outside."""
    m = CaveObjMesh("SM_Cave_DarknessVeil")
    m.set_material("Darkness")
    x = 225.0
    v = [
        m.add_vert(x, -365.0, -15.0, 0.002),
        m.add_vert(x, 365.0, -15.0, 0.002),
        m.add_vert(x, 365.0, 465.0, 0.002),
        m.add_vert(x, -365.0, 465.0, 0.002),
    ]
    # Double-sided quads to guarantee visibility from outside
    m.add_quad(v[0], v[1], v[2], v[3])
    m.add_quad(v[3], v[2], v[1], v[0])
    return m


def build_tunnel_wide() -> CaveObjMesh:
    """Gently downward-sloping organic cave tunnel (X: -500..500, Z: 0 -> -140)."""
    m = CaveObjMesh("SM_Cave_TunnelWide")
    xs = [-500.0, -250.0, 0.0, 250.0, 500.0]
    zs = [0.0, -35.0, -70.0, -105.0, -140.0]
    widens = [0.0, 48.0, 72.0, 38.0, 0.0]

    for i in range(4):
        m.add_hollow_arch_segment(
            xs[i],
            xs[i + 1],
            340.0,
            450.0,
            thickness=105.0,
            arch_segs=12,
            z0=zs[i],
            z1=zs[i + 1],
            mid_widen0=widens[i],
            mid_widen1=widens[i + 1],
            cap_front=(i == 0),
            cap_back=(i == 3),
        )

    # Organic side wall rocks + ceiling stalactites along the slope
    m.set_material("Rock")
    for idx, (rx, ry, rz_off, sx, sy, sz) in enumerate([
        (-280.0, -335.0, -30.0, 110.0, 95.0, 125.0),
        (10.0, 345.0, -72.0, 125.0, 100.0, 130.0),
        (290.0, -330.0, -110.0, 105.0, 90.0, 115.0),
    ]):
        m.add_faceted_rock(rx, ry, rz_off + sz * 0.45, sx, sy, sz, seed=idx * 2.3)

    for idx, (sx, sy, z_base, length) in enumerate([
        (-220.0, -150.0, 435.0, 115.0),
        (-40.0, 175.0, 415.0, 130.0),
        (180.0, -140.0, 380.0, 110.0),
        (360.0, 120.0, 345.0, 95.0),
    ]):
        m.add_stalactite(sx, sy, z_base, length, 38.0 + (idx % 2) * 10.0)

    # Mine support timber beams pitched parallel to the -8 deg tunnel slope
    m.set_material("Wood")
    pitch_rad = math.atan2(-140.0, 1000.0)
    for px in (-340.0, 0.0, 340.0):
        t = (px + 500.0) / 1000.0
        pz = -140.0 * t
        m.add_sloped_beam(px, -295.0, pz + 178.0, 38.0, 38.0, 356.0, pitch_rad)
        m.add_sloped_beam(px, 295.0, pz + 178.0, 38.0, 38.0, 356.0, pitch_rad)
        m.add_sloped_beam(px, 0.0, pz + 365.0, 42.0, 640.0, 38.0, pitch_rad)
    return m


def build_cavern_vault(
    name: str,
    half_x: float,
    half_y: float,
    vault_h: float,
    openings: tuple[str, ...],
    add_crystals: bool = False,
    open_side_walls: bool = True,
    open_back_wall: bool = False,
) -> CaveObjMesh:
    """Organic vaulted cavern with open side bays so full-height ACaveCarvableWall actors form the real walls."""
    m = CaveObjMesh(name)
    m.set_material("Rock")

    wall_t = 135.0
    door_half_w = 345.0
    door_h = 465.0
    carve_ceiling_z = 380.0
    dig_floor_ext = 920.0  # Extends floor & tunnel roof 9.2m beyond side/back walls for 4.5m-6.5m deep digging

    # Extended walkable rocky slab floor (covers the main room + full deep-carve zones so players never fall out)
    floor_min_x = -(half_x + wall_t)
    floor_max_x = (half_x + (dig_floor_ext if open_back_wall else wall_t))
    floor_cx = 0.5 * (floor_min_x + floor_max_x)
    floor_sx = floor_max_x - floor_min_x
    floor_sy = (half_y + (dig_floor_ext if open_side_walls else wall_t)) * 2.0
    m.add_box(floor_cx, 0.0, -32.0, floor_sx, floor_sy, 64.0, 0.0042)

    # Vaulted multi-slice dome ceiling (starts at carve_ceiling_z when side walls are open, leaving Z=0..380 open for carvable walls)
    x_slices = 8
    dx = (half_x * 2.0) / x_slices
    arch_segs = 14
    for s in range(x_slices):
        sx0 = -half_x + s * dx
        sx1 = sx0 + dx
        nx0 = sx0 / half_x
        nx1 = sx1 / half_x
        widen0 = 140.0 * (1.0 - nx0 * nx0) if open_side_walls else 260.0 * (1.0 - nx0 * nx0)
        widen1 = 140.0 * (1.0 - nx1 * nx1) if open_side_walls else 260.0 * (1.0 - nx1 * nx1)
        h_dome = vault_h - 110.0

        if not open_side_walls:
            m.add_hollow_arch_segment(
                sx0,
                sx1,
                half_y * 0.88,
                h_dome,
                thickness=wall_t,
                arch_segs=arch_segs,
                z0=0.0,
                z1=0.0,
                mid_widen0=widen0,
                mid_widen1=widen1,
                cap_front=(s == 0),
                cap_back=(s == x_slices - 1),
            )
        else:
            # Upper vaulted dome ONLY (from Z = carve_ceiling_z up to vault_h) so Z = 0..carve_ceiling_z is open for carvable walls
            def make_dome_profile(x_pos: float, widen: float):
                eff_w = half_y + 20.0
                eff_h = h_dome + widen * 0.35
                in_pts = []
                out_pts = []
                for i in range(arch_segs + 1):
                    ang = math.pi * i / arch_segs
                    py = eff_w * math.cos(ang)
                    pz = carve_ceiling_z + (eff_h - carve_ceiling_z) * math.sin(ang)
                    jitter = 16.0 * math.sin(i * 2.1 + x_pos * 0.012) if (0 < i < arch_segs) else 0.0
                    in_pts.append((py, pz + jitter))
                    out_pts.append((py * 1.08, pz + wall_t + abs(jitter)))
                return in_pts, out_pts

            in0, out0 = make_dome_profile(sx0, widen0)
            in1, out1 = make_dome_profile(sx1, widen1)
            inner_0 = [m.add_vert(sx0, iy, iz, 0.003) for iy, iz in in0]
            inner_1 = [m.add_vert(sx1, iy, iz, 0.003) for iy, iz in in1]
            outer_0 = [m.add_vert(sx0, oy, oz, 0.003) for oy, oz in out0]
            outer_1 = [m.add_vert(sx1, oy, oz, 0.003) for oy, oz in out1]
            for i in range(len(in0) - 1):
                m.add_quad(inner_0[i], inner_1[i], inner_1[i + 1], inner_0[i + 1])
                m.add_quad(outer_0[i], outer_0[i + 1], outer_1[i + 1], outer_1[i])

    # Solid rock ceiling overhang above the deep-carve side & back zones (prevents ever seeing outside void when digging 4.5m-6.5m!)
    if open_side_walls:
        overhang_y_w = dig_floor_ext + 40.0
        for sign_y in (-1.0, 1.0):
            m.add_box(
                floor_cx,
                sign_y * (half_y + overhang_y_w * 0.5 - 20.0),
                carve_ceiling_z + 40.0,
                floor_sx,
                overhang_y_w,
                80.0,
                0.0025,
            )
    if open_back_wall:
        m.add_box(
            half_x + dig_floor_ext * 0.5 - 20.0,
            0.0,
            carve_ceiling_z + 40.0,
            dig_floor_ext + 40.0,
            (half_y + 80.0) * 2.0,
            80.0,
            0.0025,
        )

    # End rock walls at -half_x ("S" / west entrance) and +half_x ("N" / east exit) with carved tunnel mouths
    def add_end_rock_wall(wx: float, has_door: bool, seed_base: float, leave_open_carve: bool = False):
        full_y = half_y + 180.0
        if leave_open_carve:
            # Leave Z = 0..carve_ceiling_z open for the carvable back wall; keep upper arch lintel + corner piers
            lintel_h = vault_h - carve_ceiling_z + 60.0
            m.add_box(wx, 0.0, carve_ceiling_z + lintel_h * 0.5, wall_t, full_y * 2.0, lintel_h, 0.003)
            return
        if not has_door:
            m.add_box(wx, 0.0, vault_h * 0.5, wall_t, full_y * 2.0, vault_h, 0.003)
            for idx, by in enumerate((-half_y * 0.55, 0.0, half_y * 0.55)):
                m.add_faceted_rock(wx - math.copysign(95.0, wx), by, 210.0, 210.0, 320.0, 290.0, seed=seed_base + idx)
        else:
            seg_w = full_y - door_half_w
            m.add_box(wx, -(door_half_w + seg_w * 0.5), vault_h * 0.5, wall_t, seg_w, vault_h, 0.003)
            m.add_box(wx, (door_half_w + seg_w * 0.5), vault_h * 0.5, wall_t, seg_w, vault_h, 0.003)
            lintel_h = vault_h - door_h
            m.add_box(wx, 0.0, door_h + lintel_h * 0.5, wall_t, door_half_w * 2.0, lintel_h, 0.003)
            # Chunky boulders softening the tunnel mouth inside the cavern
            inward = -math.copysign(85.0, wx)
            m.add_faceted_rock(wx + inward, -door_half_w - 110.0, 175.0, 150.0, 165.0, 220.0, seed=seed_base + 1.1)
            m.add_faceted_rock(wx + inward, door_half_w + 110.0, 175.0, 150.0, 165.0, 220.0, seed=seed_base + 2.2)
            m.add_faceted_rock(wx + inward, 0.0, door_h + 75.0, 145.0, 265.0, 110.0, seed=seed_base + 3.3)

    add_end_rock_wall(-(half_x + wall_t * 0.45), "S" in openings, 10.0, leave_open_carve=False)
    add_end_rock_wall((half_x + wall_t * 0.45), "N" in openings, 20.0, leave_open_carve=open_back_wall)

    # Corner rock buttresses cleanly framing the ends of the carvable side walls (zero seams!)
    corner_buttresses = [
        (-half_x + 40.0, -half_y - 10.0, 200.0, 150.0, 140.0, 230.0),
        (half_x - 40.0, -half_y - 10.0, 200.0, 150.0, 140.0, 230.0),
        (-half_x + 40.0, half_y + 10.0, 200.0, 150.0, 140.0, 230.0),
        (half_x - 40.0, half_y + 10.0, 200.0, 150.0, 140.0, 230.0),
    ]
    for idx, (bx, by, bz, rx, ry, rz) in enumerate(corner_buttresses):
        m.add_faceted_rock(bx, by, bz, rx, ry, rz, seed=idx * 3.7)

    stalactites = [
        (-half_x * 0.55, -half_y * 0.48, vault_h - 60.0, 185.0, 62.0),
        (half_x * 0.55, -half_y * 0.48, vault_h - 60.0, 210.0, 68.0),
        (half_x * 0.55, half_y * 0.48, vault_h - 60.0, 175.0, 58.0),
        (-half_x * 0.55, half_y * 0.48, vault_h - 60.0, 220.0, 70.0),
        (0.0, -half_y * 0.35, vault_h + 25.0, 190.0, 65.0),
        (0.0, half_y * 0.35, vault_h + 25.0, 170.0, 55.0),
        (-half_x * 0.25, 0.0, vault_h + 35.0, 145.0, 52.0),
        (half_x * 0.25, 0.0, vault_h + 35.0, 155.0, 54.0),
    ]
    for bx, by, zc, length, rad in stalactites:
        m.add_stalactite(bx, by, zc, length, rad)

    if add_crystals:
        m.set_material("Crystal")
        # Hanging ceiling crystal clusters (clear of the carvable side & back walls!)
        clusters = [
            (-640.0, -560.0, vault_h - 80.0, -210.0, 52.0),
            (640.0, -560.0, vault_h - 80.0, -225.0, 54.0),
            (640.0, 560.0, vault_h - 80.0, -205.0, 50.0),
            (-640.0, 560.0, vault_h - 80.0, -220.0, 52.0),
            (0.0, -340.0, vault_h - 40.0, -185.0, 48.0),
            (0.0, 340.0, vault_h - 40.0, -185.0, 48.0),
        ]
        for idx, (cx, cy, cz, ch, rad) in enumerate(clusters):
            tilt = 0.16 * (1 if idx % 2 == 0 else -1)
            m.add_crystal_shard(cx, cy, cz, ch, rad, tilt_x=tilt, tilt_y=-tilt * 0.7)
            m.add_crystal_shard(cx + 48.0, cy - 36.0, cz, ch * 0.72, rad * 0.75, tilt_x=-tilt, tilt_y=tilt)
    else:
        m.set_material("Wood")
        for px, py in [
            (-half_x * 0.58, -half_y * 0.62),
            (half_x * 0.58, -half_y * 0.62),
            (half_x * 0.58, half_y * 0.62),
            (-half_x * 0.58, half_y * 0.62),
        ]:
            m.add_box(px, py, vault_h * 0.44, 54.0, 54.0, vault_h * 0.88)
        # Overhead mining cross-beams spanning the central gallery
        for bx in (-half_x * 0.58, half_x * 0.58):
            m.add_box(bx, 0.0, vault_h * 0.82, 48.0, half_y * 1.24, 46.0)
    return m


def build_minecart() -> CaveObjMesh:
    m = CaveObjMesh("SM_Cave_Minecart")
    m.set_material("Metal")
    m.add_box(0.0, 0.0, 32.0, 150.0, 100.0, 16.0)
    m.add_box(-70.0, 0.0, 68.0, 14.0, 100.0, 64.0)
    m.add_box(70.0, 0.0, 68.0, 14.0, 100.0, 64.0)
    m.add_box(0.0, -45.0, 68.0, 150.0, 12.0, 64.0)
    m.add_box(0.0, 45.0, 68.0, 150.0, 12.0, 64.0)
    for wx in (-48.0, 48.0):
        for wy in (-48.0, 48.0):
            m.add_box(wx, wy, 16.0, 28.0, 12.0, 28.0)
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


def build_crate_stack() -> CaveObjMesh:
    """Mining crate & supply barrel cluster for cave interior dressing."""
    m = CaveObjMesh("SM_Cave_CrateStack")
    m.set_material("Wood")
    m.add_box(-35.0, -22.0, 42.0, 82.0, 82.0, 84.0)
    m.add_box(55.0, 28.0, 36.0, 70.0, 70.0, 72.0)
    m.add_box(-20.0, -10.0, 114.0, 60.0, 60.0, 60.0)
    m.set_material("Metal")
    for z in (12.0, 72.0):
        m.add_box(-35.0, -22.0, z, 86.0, 86.0, 8.0)
    m.add_box(55.0, -48.0, 44.0, 52.0, 52.0, 88.0)
    return m


def build_rock_pillar() -> CaveObjMesh:
    """Natural floor-to-ceiling cavern rock column for organic depth."""
    m = CaveObjMesh("SM_Cave_RockPillar")
    m.set_material("Rock")
    segments = [
        (0.0, 0.0, 90.0, 130.0, 125.0, 110.0),
        (12.0, -8.0, 260.0, 92.0, 88.0, 125.0),
        (-10.0, 10.0, 440.0, 78.0, 82.0, 125.0),
        (6.0, -4.0, 610.0, 115.0, 110.0, 115.0),
    ]
    for idx, (px, py, pz, rx, ry, rz) in enumerate(segments):
        m.add_faceted_rock(px, py, pz, rx, ry, rz, seed=idx * 3.1)
    return m


def build_stalagmite_cluster() -> CaveObjMesh:
    """Natural rising cave stalagmite spires + rocky base mound for floor dressing."""
    m = CaveObjMesh("SM_Cave_StalagmiteCluster")
    m.set_material("Rock")
    # Rocky base mound
    m.add_faceted_rock(0.0, 0.0, 22.0, 125.0, 115.0, 42.0, seed=5.1)
    # 4 tapered rising stalagmite spires (negative length in add_stalactite? No, use crystal_shard with Rock mat for crisp upward spires!)
    spires = [
        (0.0, 0.0, 28.0, 210.0, 46.0, 0.06, -0.04),
        (-52.0, 38.0, 22.0, 145.0, 36.0, -0.10, 0.08),
        (58.0, -30.0, 20.0, 165.0, 38.0, 0.09, -0.09),
        (-18.0, -58.0, 18.0, 110.0, 30.0, -0.05, -0.12),
    ]
    for bx, by, bz, h, rad, tx, ty in spires:
        m.add_crystal_shard(bx, by, bz, h, rad, tilt_x=tx, tilt_y=ty, sides=7)
    return m


def build_floor_boulders() -> CaveObjMesh:
    """Low rocky debris & boulder cluster to break up flat cave floors without blocking paths."""
    m = CaveObjMesh("SM_Cave_FloorBoulders")
    m.set_material("Rock")
    rocks = [
        (0.0, 0.0, 34.0, 105.0, 88.0, 52.0, 1.3),
        (-95.0, 48.0, 24.0, 68.0, 62.0, 36.0, 2.7),
        (88.0, -42.0, 28.0, 76.0, 70.0, 42.0, 4.1),
        (24.0, 82.0, 18.0, 52.0, 46.0, 26.0, 5.5),
        (-55.0, -68.0, 20.0, 58.0, 52.0, 28.0, 6.9),
    ]
    for bx, by, bz, rx, ry, rz, sd in rocks:
        m.add_faceted_rock(bx, by, bz, rx, ry, rz, seed=sd)
    return m


def build_timber_arch() -> CaveObjMesh:
    """Heavy mine-support wooden beam arch with diagonal braces & rusty iron plates."""
    m = CaveObjMesh("SM_Cave_TimberArch")
    m.set_material("Wood")
    # Left and right vertical posts
    m.add_box(0.0, -320.0, 195.0, 42.0, 42.0, 390.0)
    m.add_box(0.0, 320.0, 195.0, 42.0, 42.0, 390.0)
    # Overhead main crossbeam
    m.add_box(0.0, 0.0, 392.0, 48.0, 710.0, 44.0)
    # Angled knee braces
    m.add_box(0.0, -255.0, 330.0, 32.0, 110.0, 32.0)
    m.add_box(0.0, 255.0, 330.0, 32.0, 110.0, 32.0)
    m.set_material("Metal")
    # Rusty iron bracket plates at corners
    m.add_box(0.0, -320.0, 378.0, 52.0, 52.0, 52.0)
    m.add_box(0.0, 320.0, 378.0, 52.0, 52.0, 52.0)
    return m


def generate_all_cave_assets(out_dir: str) -> list[str]:
    os.makedirs(out_dir, exist_ok=True)
    builders = [
        build_entrance_portal(),
        build_darkness_veil(),
        build_tunnel_wide(),
        build_cavern_vault("SM_Cave_CentralHall", 1200.0, 980.0, 760.0, ("N", "S"), add_crystals=False, open_side_walls=True, open_back_wall=False),
        build_cavern_vault("SM_Cave_CrystalChamber", 1100.0, 800.0, 720.0, ("S",), add_crystals=True, open_side_walls=True, open_back_wall=True),
        build_minecart(),
        build_rail_straight(),
        build_crystal_vein(),
        build_rubble_collapse(),
        build_lantern_post(),
        build_crate_stack(),
        build_rock_pillar(),
        build_stalagmite_cluster(),
        build_floor_boulders(),
        build_timber_arch(),
    ]
    return [mesh.save(out_dir) for mesh in builders]


if __name__ == "__main__":
    target_dir = os.path.abspath(os.path.join(os.path.dirname(__file__), "..", "SourceArt", "Art", "Cave"))
    created = generate_all_cave_assets(target_dir)
    for p in created:
        print(f"Generated: {p} ({os.path.getsize(p)} bytes)")
