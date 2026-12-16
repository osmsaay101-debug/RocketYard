"""Generate stylized Hurda-Pop 3D .obj assets for the Dense Cornfield & Contraband Weed gameplay:
  - SM_Farm_DenseCornCluster.obj  (2.55m tall dense multi-stalk corn cluster with wide arching leaves)
  - SM_Farm_DroopingCornCob.obj   (ripe golden corn cob hanging downward from the stalk with peeled green husks)
  - SM_Farm_Weed_Wild.obj         (Common: scrawny 5-leaf wild sprig)
  - SM_Farm_Weed_IslandGreen.obj  (Uncommon: bushy vibrant green plant with thick colas)
  - SM_Farm_Weed_PurpleHaze.obj   (Rare: tall serrated leaves + plump purple crystal buds)
  - SM_Farm_Weed_GoldenResin.obj  (Legendary: wide royal multi-branch plant + golden resin crown)
"""
import math
import os


class FarmObjMesh:
    def __init__(self, name: str):
        self.name = name
        self.verts: list[tuple[float, float, float]] = []
        self.uvs: list[tuple[float, float]] = []
        self.groups: dict[str, list[tuple[int, int, int]]] = {}
        self.current_mat = "Green"

    def set_material(self, mat_name: str) -> None:
        self.current_mat = mat_name
        if mat_name not in self.groups:
            self.groups[mat_name] = []

    def add_vert(self, x: float, y: float, z: float, u: float = 0.0, v: float = 0.0) -> int:
        self.verts.append((round(x, 3), round(y, 3), round(z, 3)))
        self.uvs.append((round(u, 4), round(v, 4)))
        return len(self.verts)

    def add_tri(self, a: int, b: int, c: int) -> None:
        self.groups.setdefault(self.current_mat, []).append((a, b, c))

    def add_quad(self, a: int, b: int, c: int, d: int) -> None:
        self.add_tri(a, b, c)
        self.add_tri(a, c, d)

    def add_tapered_cylinder(
        self,
        bx: float,
        by: float,
        bz: float,
        height: float,
        r_bot: float,
        r_top: float,
        sides: int = 6,
        lean_x: float = 0.0,
        lean_y: float = 0.0,
        rings: int = 4,
    ) -> None:
        ring_verts = []
        for r in range(rings + 1):
            t = r / rings
            rad = r_bot + (r_top - r_bot) * t
            cx = bx + lean_x * (t * t)
            cy = by + lean_y * (t * t)
            cz = bz + height * t
            ring = []
            for s in range(sides):
                ang = 2.0 * math.pi * s / sides
                vx = cx + rad * math.cos(ang)
                vy = cy + rad * math.sin(ang)
                ring.append(self.add_vert(vx, vy, cz, s / sides, t * 2.0))
            ring_verts.append(ring)
        for r in range(rings):
            r0, r1 = ring_verts[r], ring_verts[r + 1]
            for s in range(sides):
                nxt = (s + 1) % sides
                self.add_quad(r0[s], r0[nxt], r1[nxt], r1[s])
        # Cap top
        top_c = self.add_vert(bx + lean_x, by + lean_y, bz + height + r_top * 0.5, 0.5, 1.0)
        for s in range(sides):
            nxt = (s + 1) % sides
            self.add_tri(ring_verts[-1][s], ring_verts[-1][nxt], top_c)

    def add_arching_leaf(
        self,
        ox: float,
        oy: float,
        oz: float,
        yaw_rad: float,
        length: float,
        width: float,
        arch_up: float = 35.0,
        droop_end: float = -45.0,
        segs: int = 5,
    ) -> None:
        """Double-sided wide arching corn/plant leaf."""
        ca, sa = math.cos(yaw_rad), math.sin(yaw_rad)
        px, py = -sa, ca  # perpendicular
        left_v = []
        right_v = []
        for i in range(segs + 1):
            t = i / segs
            dist = length * t
            w = width * math.sin(max(0.05, min(0.99, t)) * math.pi) * (1.0 - 0.25 * t)
            if i == segs:
                w = 0.6
            # Parabolic arch up then droop down
            z_off = arch_up * math.sin(t * math.pi * 0.85) + droop_end * (t * t)
            cx = ox + ca * dist
            cy = oy + sa * dist
            cz = oz + z_off
            left_v.append(self.add_vert(cx + px * w, cy + py * w, cz, 0.0, t))
            right_v.append(self.add_vert(cx - px * w, cy - py * w, cz, 1.0, t))
        for i in range(segs):
            # Top face
            self.add_quad(left_v[i], right_v[i], right_v[i + 1], left_v[i + 1])
            # Bottom face (double-sided so thick foliage blocks sightlines from every angle!)
            self.add_quad(right_v[i], left_v[i], left_v[i + 1], right_v[i + 1])

    def add_bud_pod(
        self,
        cx: float,
        cy: float,
        cz: float,
        rx: float,
        ry: float,
        rz: float,
        tilt_x: float = 0.0,
        tilt_y: float = 0.0,
        sides: int = 6,
    ) -> None:
        """Plump faceted flower bud / corn cob shape."""
        rings = [
            (0.0, 0.25),
            (0.22, 0.85),
            (0.55, 1.00),
            (0.82, 0.72),
            (1.0, 0.15),
        ]
        ring_verts = []
        for t, r_mul in rings:
            px = cx + tilt_x * t * rz
            py = cy + tilt_y * t * rz
            pz = cz + (t - 0.5) * rz * 2.0
            ring = []
            for s in range(sides):
                ang = 2.0 * math.pi * s / sides
                jag = 1.0 + 0.12 * math.sin(s * 3.0 + t * 5.0)
                ring.append(self.add_vert(px + rx * r_mul * jag * math.cos(ang), py + ry * r_mul * jag * math.sin(ang), pz, s / sides, t))
            ring_verts.append(ring)
        for r in range(len(rings) - 1):
            r0, r1 = ring_verts[r], ring_verts[r + 1]
            for s in range(sides):
                nxt = (s + 1) % sides
                self.add_quad(r0[s], r0[nxt], r1[nxt], r1[s])
        bot_c = self.add_vert(cx, cy, cz - rz, 0.5, 0.0)
        top_c = self.add_vert(cx + tilt_x * rz, cy + tilt_y * rz, cz + rz, 0.5, 1.0)
        for s in range(sides):
            nxt = (s + 1) % sides
            self.add_tri(bot_c, ring_verts[0][nxt], ring_verts[0][s])
            self.add_tri(ring_verts[-1][s], ring_verts[-1][nxt], top_c)

    def add_serrated_fan(
        self,
        ox: float,
        oy: float,
        oz: float,
        base_yaw: float,
        fingers: int,
        max_len: float,
        finger_w: float,
        pitch_up: float = 16.0,
        droop: float = -18.0,
    ) -> None:
        """Iconic 5- or 7-fingered serrated cannabis/herb fan leaf cluster."""
        mid = (fingers - 1) * 0.5
        for f in range(fingers):
            rel = (f - mid) / max(1.0, mid)
            yaw = base_yaw + rel * 1.15
            flen = max_len * (1.0 - 0.42 * abs(rel))
            fw = finger_w * (1.0 - 0.25 * abs(rel))
            self.add_arching_leaf(ox, oy, oz, yaw, flen, fw, arch_up=pitch_up, droop_end=droop, segs=3)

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
        out = []
        for nx, ny, nz in acc:
            l = math.sqrt(nx * nx + ny * ny + nz * nz)
            out.append((round(nx / l, 4), round(ny / l, 4), round(nz / l, 4)) if l > 1e-9 else (0.0, 0.0, 1.0))
        return out

    def save(self, out_dir: str) -> str:
        os.makedirs(out_dir, exist_ok=True)
        normals = self.compute_smooth_normals()
        path = os.path.join(out_dir, f"{self.name}.obj")
        with open(path, "w", encoding="utf-8") as f:
            f.write(f"# Rocket Yard Farm Asset: {self.name}\n")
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


def build_dense_corn_cluster() -> FarmObjMesh:
    """Tall (255-275cm) dense 5-stalk corn clump:
    - Clean bare stalks at feet level (Z = 0..68cm) so players looking down spot hidden contraband plants on the soil!
    - Ultra-dense wide overhanging leaves at eye level (Z = 88..255cm) creating an impenetrable green wall!
    """
    m = FarmObjMesh("SM_Farm_DenseCornCluster")
    stalks = [
        (0.0, 0.0, 270.0, 6.2, 2.2, 8.0, -6.0),
        (36.0, 24.0, 258.0, 5.5, 2.0, -10.0, 12.0),
        (-38.0, 20.0, 265.0, 5.8, 2.0, 12.0, 9.0),
        (26.0, -36.0, 254.0, 5.4, 1.9, -8.0, -12.0),
        (-32.0, -30.0, 262.0, 5.6, 2.0, -11.0, 8.0),
    ]
    for s_idx, (sx, sy, sh, rb, rt, lx, ly) in enumerate(stalks):
        m.set_material("CornGreen")
        m.add_tapered_cylinder(sx, sy, 0.0, sh, rb, rt, sides=5, lean_x=lx, lean_y=ly, rings=4)
        # Keep Z < 85cm clean for feet-level ground visibility; pack 8 wide arching leaves from Z = 90cm..245cm!
        for l_idx in range(8):
            frac = 0.35 + l_idx * 0.082
            lz = sh * frac
            cx = sx + lx * (frac * frac)
            cy = sy + ly * (frac * frac)
            yaw = (s_idx * 1.41 + l_idx * 2.05) % (2.0 * math.pi)
            m.add_arching_leaf(cx, cy, lz, yaw, length=82.0 + (l_idx % 2) * 16.0, width=16.5, arch_up=28.0, droop_end=-48.0, segs=4)

        # Golden corn tassel plume at top of stalk
        m.set_material("CornGold")
        tx, ty, tz = sx + lx, sy + ly, sh
        for t_i in range(3):
            ang = t_i * 2.1 + s_idx
            m.add_arching_leaf(tx, ty, tz, ang, length=24.0, width=4.0, arch_up=18.0, droop_end=-12.0, segs=2)
    return m


def build_drooping_corn_cob() -> FarmObjMesh:
    """Ripe golden corn cob hanging/drooping slightly downward from the stalk so players spot & [E] pick it for Corn Quota!"""
    m = FarmObjMesh("SM_Farm_DroopingCornCob")
    # Pivot is at the stalk attachment point; cob hangs outward (+X) and downward (-Z) at ~40 deg droop!
    m.set_material("CornGreen")
    # Stem nub
    m.add_tapered_cylinder(0.0, 0.0, 0.0, 12.0, 3.5, 2.5, sides=5, lean_x=10.0, lean_y=0.0, rings=2)
    # Peeled-back green husk leaves framing the golden cob
    for h_i in range(4):
        ang = (h_i - 1.5) * 0.65
        m.add_arching_leaf(8.0, 0.0, -4.0, ang, length=28.0, width=7.5, arch_up=10.0, droop_end=-24.0, segs=3)

    # Plump bright golden-yellow corn cob drooping downward
    m.set_material("CornGold")
    m.add_bud_pod(18.0, 0.0, -18.0, rx=9.5, ry=9.5, rz=22.0, tilt_x=0.55, tilt_y=0.0, sides=8)
    return m


def build_weed_wild() -> FarmObjMesh:
    """1. Yabani Ot ($20 — Common): Scrawny crooked olive-green wild sprig with sparse thin serrated leaves & tiny dry buds."""
    m = FarmObjMesh("SM_Farm_Weed_Wild")
    m.set_material("WeedLeaf")
    # Crooked spindly main stem + 2 thin side twigs
    m.add_tapered_cylinder(0.0, 0.0, 0.0, 42.0, 2.0, 0.8, sides=5, lean_x=5.0, lean_y=-3.0, rings=3)
    m.add_tapered_cylinder(1.5, -1.0, 14.0, 22.0, 1.2, 0.6, sides=5, lean_x=-14.0, lean_y=8.0, rings=2)
    m.add_tapered_cylinder(2.0, -1.2, 18.0, 20.0, 1.2, 0.6, sides=5, lean_x=13.0, lean_y=9.0, rings=2)
    # Sparse 5-fingered thin wild fan leaves
    for z, yaw, flen in [(12.0, 0.4, 21.0), (19.0, 2.3, 24.0), (26.0, 4.1, 20.0), (33.0, 5.4, 16.0)]:
        m.add_serrated_fan(1.5, -1.0, z, yaw, fingers=5, max_len=flen, finger_w=2.4, pitch_up=10.0, droop=-15.0)
    # Tiny modest dry buds at tips
    m.set_material("WeedBud")
    m.add_bud_pod(5.0, -3.0, 43.0, 3.0, 3.0, 6.0, sides=5)
    m.add_bud_pod(-12.5, 7.0, 36.0, 2.4, 2.4, 4.8, sides=5)
    m.add_bud_pod(15.0, 7.8, 38.0, 2.4, 2.4, 4.8, sides=5)
    return m


def build_weed_island_green() -> FarmObjMesh:
    """2. Ada Yesili ($55 — Uncommon): Lush bushy emerald plant with broad 7-finger fan leaves & 3 plump buds."""
    m = FarmObjMesh("SM_Farm_Weed_IslandGreen")
    m.set_material("WeedLeaf")
    m.add_tapered_cylinder(0.0, 0.0, 0.0, 54.0, 3.4, 1.4, sides=6, lean_x=1.5, lean_y=1.0, rings=3)
    # Lush pyramid of broad 7-fingered serrated fan leaves
    tiers = [
        (12.0, 0.0, 38.0, 4.8), (13.0, 2.1, 36.0, 4.6), (14.0, 4.2, 37.0, 4.7),
        (22.0, 1.0, 34.0, 4.4), (24.0, 3.1, 33.0, 4.3), (25.0, 5.2, 34.0, 4.4),
        (34.0, 0.5, 26.0, 3.8), (36.0, 2.6, 25.0, 3.7), (38.0, 4.7, 24.0, 3.6),
    ]
    for z, yaw, flen, fw in tiers:
        m.add_serrated_fan(0.0, 0.0, z, yaw, fingers=7, max_len=flen, finger_w=fw, pitch_up=15.0, droop=-20.0)
    # 3 chunky sticky lime-green colas (1 big central + 2 plump side buds)
    m.set_material("WeedBud")
    m.add_bud_pod(1.5, 1.0, 56.0, 8.2, 8.2, 13.5, sides=7)
    m.add_bud_pod(16.0, -9.0, 37.0, 6.2, 6.2, 10.0, tilt_x=0.25, tilt_y=-0.15, sides=6)
    m.add_bud_pod(-15.0, 11.0, 36.0, 6.2, 6.2, 10.0, tilt_x=-0.25, tilt_y=0.18, sides=6)
    return m


def build_weed_purple_haze() -> FarmObjMesh:
    """3. Mor Sis ($120 — Rare): Exotic dense dark-jade bush with frosted violet-purple crystalline colas."""
    m = FarmObjMesh("SM_Farm_Weed_PurpleHaze")
    m.set_material("WeedLeaf")
    m.add_tapered_cylinder(0.0, 0.0, 0.0, 66.0, 4.0, 1.6, sides=6, lean_x=-2.0, lean_y=1.5, rings=3)
    # Dense multi-tier dark-teal serrated foliage
    tiers = [
        (12.0, 0.2, 42.0, 5.0), (13.0, 1.8, 40.0, 4.9), (14.0, 3.4, 41.0, 5.0), (15.0, 5.0, 40.0, 4.9),
        (26.0, 0.9, 36.0, 4.6), (28.0, 2.5, 35.0, 4.5), (30.0, 4.1, 36.0, 4.6), (32.0, 5.7, 34.0, 4.5),
        (42.0, 0.4, 28.0, 4.0), (45.0, 2.5, 27.0, 3.9), (47.0, 4.6, 26.0, 3.8),
    ]
    for z, yaw, flen, fw in tiers:
        m.add_serrated_fan(0.0, 0.0, z, yaw, fingers=7, max_len=flen, finger_w=fw, pitch_up=19.0, droop=-17.0)
    # Tall dramatic frosted violet-purple central spire cola + 4 plump side purple colas
    m.set_material("WeedPurple")
    m.add_bud_pod(-2.0, 1.5, 68.0, 9.8, 9.8, 18.0, sides=8)
    for b_i in range(4):
        ang = b_i * 1.57 + 0.45
        m.add_bud_pod(math.cos(ang) * 20.0, math.sin(ang) * 20.0, 44.0, 7.2, 7.2, 12.5, tilt_x=math.cos(ang) * 0.28, tilt_y=math.sin(ang) * 0.28, sides=7)
    return m


def build_weed_golden_resin() -> FarmObjMesh:
    """4. Altin Recine ($260 — Legendary): Royal compact multi-branch bush crowned with glowing amber-gold crystal colas."""
    m = FarmObjMesh("SM_Farm_Weed_GoldenResin")
    m.set_material("WeedLeaf")
    m.add_tapered_cylinder(0.0, 0.0, 0.0, 72.0, 4.6, 1.8, sides=6, rings=3)
    # Rich royal fan-leaf crown
    tiers = [
        (12.0, 0.0, 44.0, 5.4), (13.0, 1.6, 43.0, 5.2), (14.0, 3.2, 44.0, 5.4), (15.0, 4.8, 43.0, 5.2),
        (26.0, 0.8, 38.0, 4.9), (28.0, 2.4, 38.0, 4.9), (30.0, 4.0, 37.0, 4.8), (32.0, 5.6, 37.0, 4.8),
        (44.0, 0.3, 30.0, 4.2), (46.0, 2.4, 29.0, 4.2), (48.0, 4.5, 29.0, 4.2),
    ]
    for z, yaw, flen, fw in tiers:
        m.add_serrated_fan(0.0, 0.0, z, yaw, fingers=7, max_len=flen, finger_w=fw, pitch_up=22.0, droop=-14.0)
    # Massive central golden resin crystal crown + 5 royal amber side colas + dripping resin beads
    m.set_material("WeedGold")
    m.add_bud_pod(0.0, 0.0, 74.0, 11.2, 11.2, 21.0, sides=8)
    for b_i in range(5):
        ang = b_i * (2.0 * math.pi / 5.0)
        bx, by = math.cos(ang) * 22.0, math.sin(ang) * 22.0
        m.add_bud_pod(bx, by, 50.0, 7.8, 7.8, 14.0, tilt_x=math.cos(ang) * 0.30, tilt_y=math.sin(ang) * 0.30, sides=7)
        # Hanging golden resin droplet beneath each outer bud
        m.add_bud_pod(bx * 1.15, by * 1.15, 34.0, 2.2, 2.2, 4.5, sides=5)
    return m


def generate_all_farm_assets(out_dir: str) -> list[str]:
    builders = [
        build_dense_corn_cluster(),
        build_drooping_corn_cob(),
        build_weed_wild(),
        build_weed_island_green(),
        build_weed_purple_haze(),
        build_weed_golden_resin(),
    ]
    return [b.save(out_dir) for b in builders]


if __name__ == "__main__":
    target_dir = os.path.abspath(os.path.join(os.path.dirname(__file__), "..", "SourceArt", "Art", "MapOverhaul", "Farm"))
    created = generate_all_farm_assets(target_dir)
    for p in created:
        print(f"Generated: {p} ({os.path.getsize(p)} bytes)")
