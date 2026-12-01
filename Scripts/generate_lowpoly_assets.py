"""Procedural low-poly .obj generator for Rocket Yard (UE5 cm scale, Z-up)."""
import math
import os


class ObjMesh:
    def __init__(self, name: str):
        self.name = name
        self.verts: list[tuple[float, float, float]] = []
        self.faces: list[tuple[int, int, int]] = []

    def add_vert(self, x: float, y: float, z: float) -> int:
        self.verts.append((round(x, 3), round(y, 3), round(z, 3)))
        return len(self.verts)

    def add_tri(self, a: int, b: int, c: int) -> None:
        self.faces.append((a, b, c))

    def add_quad(self, a: int, b: int, c: int, d: int) -> None:
        self.add_tri(a, b, c)
        self.add_tri(a, c, d)

    def add_box(self, cx: float, cy: float, cz: float, sx: float, sy: float, sz: float) -> None:
        hx, hy, hz = sx * 0.5, sy * 0.5, sz * 0.5
        v = [
            self.add_vert(cx - hx, cy - hy, cz - hz),
            self.add_vert(cx + hx, cy - hy, cz - hz),
            self.add_vert(cx + hx, cy + hy, cz - hz),
            self.add_vert(cx - hx, cy + hy, cz - hz),
            self.add_vert(cx - hx, cy - hy, cz + hz),
            self.add_vert(cx + hx, cy - hy, cz + hz),
            self.add_vert(cx + hx, cy + hy, cz + hz),
            self.add_vert(cx - hx, cy + hy, cz + hz),
        ]
        self.add_quad(v[0], v[3], v[2], v[1])  # bottom
        self.add_quad(v[4], v[5], v[6], v[7])  # top
        self.add_quad(v[0], v[1], v[5], v[4])  # front
        self.add_quad(v[1], v[2], v[6], v[5])  # right
        self.add_quad(v[2], v[3], v[7], v[6])  # back
        self.add_quad(v[3], v[0], v[4], v[7])  # left

    def add_cone(self, cx: float, cy: float, z_bot: float, z_top: float, r_bot: float, r_top: float, sides: int = 8) -> None:
        bot_ring = []
        top_ring = []
        for i in range(sides):
            ang = 2.0 * math.pi * i / sides
            ca, sa = math.cos(ang), math.sin(ang)
            bot_ring.append(self.add_vert(cx + r_bot * ca, cy + r_bot * sa, z_bot))
            if r_top > 0.01:
                top_ring.append(self.add_vert(cx + r_top * ca, cy + r_top * sa, z_top))
        c_bot = self.add_vert(cx, cy, z_bot)
        c_top = self.add_vert(cx, cy, z_top)

        for i in range(sides):
            nxt = (i + 1) % sides
            self.add_tri(c_bot, bot_ring[nxt], bot_ring[i])
            if r_top > 0.01:
                self.add_quad(bot_ring[i], bot_ring[nxt], top_ring[nxt], top_ring[i])
                self.add_tri(c_top, top_ring[i], top_ring[nxt])
            else:
                self.add_tri(bot_ring[i], bot_ring[nxt], c_top)

    def add_island(self, radius: float, flat_height: float, ridge_height: float, rings: int = 5, sides: int = 18, seed: int = 1) -> None:
        center_top = self.add_vert(0.0, 0.0, flat_height)
        center_bot = self.add_vert(0.0, 0.0, -350.0)
        ring_verts: list[list[int]] = []

        for r_idx in range(1, rings + 1):
            t = r_idx / float(rings)
            ring = []
            for s in range(sides):
                ang = 2.0 * math.pi * s / sides
                wobble = 1.0 + 0.09 * math.sin(ang * 3.0 + seed) + 0.06 * math.cos(ang * 5.0 - seed)
                rad = radius * t * wobble
                if t <= 0.55:
                    z = flat_height
                elif t <= 0.85:
                    hill = ridge_height * max(0.0, math.sin(ang)) if ridge_height > 0 else 0.0
                    z = flat_height * (1.0 - (t - 0.55) * 1.4) + hill * 0.45
                else:
                    z = -250.0 * ((t - 0.85) / 0.15)
                ring.append(self.add_vert(rad * math.cos(ang), rad * math.sin(ang), z))
            ring_verts.append(ring)

        for s in range(sides):
            nxt = (s + 1) % sides
            self.add_tri(center_top, ring_verts[0][s], ring_verts[0][nxt])
            self.add_tri(center_bot, ring_verts[-1][nxt], ring_verts[-1][s])

        for r_idx in range(len(ring_verts) - 1):
            r0 = ring_verts[r_idx]
            r1 = ring_verts[r_idx + 1]
            for s in range(sides):
                nxt = (s + 1) % sides
                self.add_quad(r0[s], r1[s], r1[nxt], r0[nxt])

    def save(self, out_dir: str) -> str:
        path = os.path.join(out_dir, f"{self.name}.obj")
        with open(path, "w", encoding="utf-8") as f:
            f.write(f"# Rocket Yard Low-Poly Asset: {self.name}\n")
            f.write(f"o {self.name}\n")
            for x, y, z in self.verts:
                f.write(f"v {x} {y} {z}\n")
            for a, b, c in self.faces:
                f.write(f"f {a} {b} {c}\n")
        return path


def build_all_assets(out_dir: str) -> list[str]:
    os.makedirs(out_dir, exist_ok=True)
    generated = []

    # 1. Main Island (~160m diameter)
    m = ObjMesh("SM_MainIsland")
    m.add_island(radius=8000.0, flat_height=420.0, ridge_height=340.0, rings=6, sides=20, seed=1)
    generated.append(m.save(out_dir))

    # 2. Mini Dormitory Island (~65m diameter)
    m = ObjMesh("SM_DormIsland")
    m.add_island(radius=3250.0, flat_height=400.0, ridge_height=0.0, rings=5, sides=16, seed=7)
    generated.append(m.save(out_dir))

    # 3. Wooden Bridge (5500 x 500 cm)
    m = ObjMesh("SM_WoodenBridge")
    m.add_box(0.0, 0.0, 0.0, 5500.0, 500.0, 40.0)
    for x in range(-2500, 2600, 500):
        m.add_box(float(x), -230.0, 75.0, 30.0, 30.0, 140.0)
        m.add_box(float(x), 230.0, 75.0, 30.0, 30.0, 140.0)
    m.add_box(0.0, -230.0, 130.0, 5500.0, 25.0, 25.0)
    m.add_box(0.0, 230.0, 130.0, 5500.0, 25.0, 25.0)
    generated.append(m.save(out_dir))

    # 4. Wooden Cabin (400 x 450 x 380 cm)
    m = ObjMesh("SM_WoodenCabin")
    m.add_box(0.0, 0.0, 130.0, 400.0, 450.0, 260.0)
    m.add_cone(0.0, 0.0, 260.0, 410.0, 330.0, 10.0, sides=4)
    generated.append(m.save(out_dir))

    # 5. Campfire (rocks + crossed logs + flame crystal)
    m = ObjMesh("SM_Campfire")
    for i in range(8):
        ang = 2.0 * math.pi * i / 8.0
        m.add_box(110.0 * math.cos(ang), 110.0 * math.sin(ang), 20.0, 55.0, 55.0, 40.0)
    m.add_box(0.0, 0.0, 25.0, 160.0, 28.0, 28.0)
    m.add_box(0.0, 0.0, 25.0, 28.0, 160.0, 28.0)
    m.add_cone(0.0, 0.0, 35.0, 150.0, 45.0, 0.0, sides=6)
    generated.append(m.save(out_dir))

    # 6. Detector Gate (bridge checkpoint arch)
    m = ObjMesh("SM_DetectorGate")
    m.add_box(0.0, -210.0, 175.0, 60.0, 50.0, 350.0)
    m.add_box(0.0, 210.0, 175.0, 60.0, 50.0, 350.0)
    m.add_box(0.0, 0.0, 340.0, 80.0, 470.0, 60.0)
    generated.append(m.save(out_dir))

    # 7. Guard Ship (~2400 cm long, deck + wheelhouse + under-hull space)
    m = ObjMesh("SM_GuardShip")
    m.add_box(0.0, 0.0, 120.0, 2400.0, 700.0, 280.0)
    m.add_box(900.0, 0.0, 380.0, 500.0, 520.0, 300.0)
    m.add_box(-1100.0, 0.0, 180.0, 400.0, 420.0, 180.0)
    generated.append(m.save(out_dir))

    # 8. Night Buyer Boat (~800 cm long)
    m = ObjMesh("SM_NightBoat")
    m.add_box(0.0, 0.0, 60.0, 800.0, 300.0, 120.0)
    m.add_box(-180.0, 0.0, 180.0, 260.0, 220.0, 140.0)
    m.add_cone(200.0, 0.0, 120.0, 420.0, 18.0, 8.0, sides=6)
    generated.append(m.save(out_dir))

    # 9. Rocket Launch Pad + Gantry + Rocket Silhouette (~1400 cm)
    m = ObjMesh("SM_RocketPad")
    m.add_box(0.0, 0.0, 40.0, 900.0, 900.0, 80.0)
    m.add_box(-320.0, -320.0, 600.0, 120.0, 120.0, 1100.0)
    m.add_cone(0.0, 0.0, 120.0, 1100.0, 180.0, 150.0, sides=10)
    m.add_cone(0.0, 0.0, 1100.0, 1420.0, 150.0, 0.0, sides=10)
    generated.append(m.save(out_dir))

    # 10. Stylized Pine Tree (~700 cm)
    m = ObjMesh("SM_PineTree")
    m.add_cone(0.0, 0.0, 0.0, 240.0, 35.0, 25.0, sides=6)
    m.add_cone(0.0, 0.0, 180.0, 420.0, 190.0, 20.0, sides=7)
    m.add_cone(0.0, 0.0, 340.0, 570.0, 145.0, 15.0, sides=7)
    m.add_cone(0.0, 0.0, 480.0, 700.0, 95.0, 0.0, sides=7)
    generated.append(m.save(out_dir))

    # 11. Mine Rock + Crystal Spikes (~350 cm)
    m = ObjMesh("SM_MineRock")
    m.add_cone(0.0, 0.0, 0.0, 260.0, 220.0, 120.0, sides=7)
    m.add_cone(70.0, 50.0, 180.0, 360.0, 45.0, 0.0, sides=5)
    m.add_cone(-60.0, -40.0, 160.0, 320.0, 38.0, 0.0, sides=5)
    generated.append(m.save(out_dir))

    # 12. Fishing Pier (~1800 cm)
    m = ObjMesh("SM_FishingPier")
    m.add_box(0.0, 0.0, 120.0, 1800.0, 420.0, 35.0)
    for x in (-700, 0, 700):
        m.add_cone(float(x), -170.0, -220.0, 120.0, 28.0, 24.0, sides=6)
        m.add_cone(float(x), 170.0, -220.0, 120.0, 28.0, 24.0, sides=6)
    generated.append(m.save(out_dir))

    return generated


if __name__ == "__main__":
    script_dir = os.path.dirname(os.path.abspath(__file__))
    project_root = os.path.dirname(script_dir)
    out = os.path.join(project_root, "Content", "Art", "LowPoly")
    files = build_all_assets(out)
    for fpath in files:
        print(f"GENERATED: {fpath} ({os.path.getsize(fpath)} bytes)")
