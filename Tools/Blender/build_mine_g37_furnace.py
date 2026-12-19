"""
The smelting furnace of the mine (G-37), T_Mine_Furnace: the blocks, irons and coals of the old model stay where they are
(mouth, anvil and crucible are known to SmeltingFurnace.cpp), with stone, brick, soot and rust on them, new rocks behind and real flames.

  blender --background --factory-startup --python Tools/Blender/build_mine_g37_furnace.py -- [q=0.5]
"""
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import build_mine_g37_rock as rock  # noqa: E402
from build_mine_g37_common import *  # noqa: E402,F403
from build_mine_g37_common import road, write_boxes  # noqa: E402
from mathutils import noise  # noqa: E402

style("block_a", like="concrete", a="#8E867B", b="#6C645B", under="#B3AA9C", wear=0.7, rough=0.9, bump=0.7, dust=0.5, grime=0.8)
style("block_b", like="concrete", a="#6E6863", b="#524C48", under="#968E85", wear=0.7, rough=0.9, bump=0.7, dust=0.5, grime=0.8)
style("firebrick", like="concrete", a="#9C5A3A", b="#74402A", under="#C08A66", wear=0.6, rough=0.92, bump=0.5, dust=0.2, grime=0.8)
style("mortar", like="concrete", a="#4A433D", b="#37312C", under="#5E564E", wear=0.2, rough=0.96, bump=0.9, dust=0.0)
style("coal", kind="plain", a="#221F1E", b="#141211", under="#4B4743", wear=0.5, rough=0.5, bump=0.5, dust=0.0)
style("forge_iron", like="iron_cast", a="#3F3A37", b="#2E2926", under="#8B857F", wear=0.7, rust=0.5, dust=0.2)
style("forge_steel", like="steel", a="#86837F", b="#625D58", rough=0.36, rust=0.3, metal=0.9, dust=0.0)
style("block_wood", like="wood_weathered", a="#8A6B47", b="#5D452D", under="#B9966A", wear=0.7, dust=0.4)
STYLE = {"Stone": "block_a", "StoneDk": "block_b", "Brick": "firebrick", "Coal": "coal", "Iron": "forge_iron", "Steel": "forge_steel", "Wood": "block_wood"}


def flame(t, foot, h, r, seed):
    """A tongue of fire: pointed, bent by the draught"""
    rows = []
    for i in range(8):
        u = i / 7
        c = Vector(foot) + Vector((-0.10 * u * u + 0.03 * math.sin(seed + 4 * u), 0.05 * math.sin(seed * 2 + 5 * u) * u, h * u))
        k = max(0.02, r * (0.55 + 1.6 * u) * (1 - u) ** 0.9)
        rows.append([t.verts.new(c + Vector((math.cos(a), math.sin(a), 0)) * k * (1 + 0.15 * math.sin(3 * a + seed))) for a in [2 * PI * n / 8 for n in range(8)]])
    for a, b in zip(rows, rows[1:]):
        for n in range(8):
            t.faces.new((a[n], a[(n + 1) % 8], b[(n + 1) % 8], b[n]))


def main():
    _, q = road.args()
    old = rock.old_fbx("SM_MineFurnace")
    old = {k.replace("M_Furnace_", ""): v for k, v in old.items()}
    s = Parts("Mine_Furnace", 5)
    s.begin("furnace")
    boulders = []
    for kind, isl in old.items():
        if kind in ("Ember", "Molten"):
            continue
        for i, (vs, fs) in enumerate(isl):
            size = [max(v[k] for v in vs) - min(v[k] for v in vs) for k in range(3)]
            if kind == "StoneDk" and len(fs) == 80:
                boulders.append((vs, fs))
                continue
            t = bmesh.new()
            new = [t.verts.new(v) for v in vs]
            for f in fs:
                t.faces.new([new[k] for k in f])
            if kind in ("Stone", "StoneDk", "Brick"):
                t = rock.thin(t, 44)
                c = sum((v.co for v in t.verts), Vector()) / len(t.verts)
                for v in t.verts:                                                  # hand-cut: no two alike
                    v.co += (v.co - c) * 0.02 * noise.noise(v.co * 4 + Vector((i, 0, 0))) + Vector((noise.noise(v.co * 5), noise.noise(v.co * 5 + Vector((7, 0, 0))), noise.noise(v.co * 5 + Vector((0, 9, 0))))) * 0.016
                s.density = 0.55 if c.z > 2.6 or c.x < -0.5 else 1.0
            else:
                s.density = 1.1
            if kind == "Coal":
                c = sum((v.co for v in t.verts), Vector()) / len(t.verts)
                t.free()
                s.lump(max(size) * 0.52, c, "coal", (1, 1, size[2] / max(size)), sub=1, rough=0.3)
                continue
            s.add(t, STYLE[kind])
    s.density = 0.3
    s.box((0.92, 1.0, 3.75), (-0.30, 0.0, 4.36), "mortar", bevel=0)                # dark joints behind the blocks
    s.density = 0.8
    for z in (3.62, 5.02):                                                         # iron bands hold the chimney
        s.lathe([(0.895, -0.045), (0.91, -0.045), (0.91, 0.045), (0.895, 0.045)], (-0.30, 0, z), "forge_iron", segs=20)
        s.box((0.06, 0.16, 0.12), (0.62, 0.0, z), "forge_iron", bevel=0.008)
        s.cyl(0.018, 0.24, (0.632, 0.0, z), "forge_steel", rot=(PI / 2, 0, 0), segs=6)
    s.density = 1.0
    s.tube([(0.50, -0.50, 2.02), (0.60, -0.50, 2.00), (0.62, -0.50, 1.93), (0.60, -0.50, 1.88)], 0.012, "forge_iron", segs=6)                      # hook with tongs
    for k in (1, -1):
        s.tube([(0.615, -0.50 + 0.010 * k, 1.90), (0.62, -0.50 + 0.035 * k, 1.60), (0.62, -0.50 - 0.005 * k, 1.36), (0.625, -0.50 - 0.04 * k, 1.28), (0.625, -0.50, 1.20)], 0.011, "forge_iron", segs=5)
    for m in ("block_a", "block_b", "firebrick"):                                  # soot: thick inside the mouth, a black tongue above it, streaks at the chimney top
        p = Paint(m, (0, 0, 0))
        d = p.m("POWER", p.m("ADD", p.m("ADD", p.mul(p.m("SUBTRACT", p.x, 0.15), p.m("SUBTRACT", p.x, 0.15)), p.mul(p.y, p.y)), p.mul(0.45, p.m("SUBTRACT", p.z, 1.75), p.m("SUBTRACT", p.z, 1.75))), 0.5)
        n = p.noise(4.0, 6.0)
        p.put(p.mul(p.ramp(p.m("ADD", d, p.m("MULTIPLY", n, 0.5)), 1.35, 0.65), 0.88), lin("#161210"), 0.93)
        p.put(p.mul(p.ramp(p.m("ADD", p.z, p.m("MULTIPLY", p.noise(3.0, 5.0, (1, 1, 0.3)), 1.6)), 6.2, 7.2), 0.8), lin("#191513"), 0.93)
    n = "SM_MineFurnace"
    s.solid(n, (0.12, 0, 0.40), (1.56, 2.24, 0.96))                                # hearth
    s.solid(n, (0.02, 0.80, 1.50), (1.06, 0.50, 1.30))
    s.solid(n, (0.02, -0.80, 1.50), (1.06, 0.50, 1.30))
    s.solid(n, (-0.42, 0, 1.50), (0.30, 1.5, 1.30))
    s.solid(n, (-0.26, 0, 2.30), (1.40, 1.9, 0.60))
    s.solid(n, (-0.30, 0, 4.45), (1.66, 1.66, 3.75))
    s.solid(n, (0.72, 1.48, 0.50), (0.58, 0.60, 1.00))                             # anvil on its block
    for vs, _ in boulders:
        lo, hi = [min(v[k] for v in vs) for k in range(3)], [max(v[k] for v in vs) for k in range(3)]
        s.solid(n, [(a + b) / 2 for a, b in zip(lo, hi)], [(b - a) * 0.80 for a, b in zip(lo, hi)])
    s.bake(int(2048 * q), 24 if q == 1 else 8)

    def more(bm, uv, first):
        for i, (vs, fs) in enumerate(boulders):
            b = rock.boulder(vs, fs, 620 if i < 3 else 360, i + 21)
            new = {v: bm.verts.new(v.co) for v in b.verts}
            for f in b.faces:
                g = bm.faces.new([new[v] for v in f.verts])
                g.smooth, g.material_index = True, first

        def fire(t):
            for vs, fs in old["Ember"]:
                c = sum(vs, Vector()) / len(vs)
                if len(fs) == 80:
                    new = [t.verts.new(v) for v in vs]
                    for f in fs:
                        t.faces.new([new[k] for k in f])
            for i, (vs, fs) in enumerate(old["Molten"]):
                lo, hi = [min(v[k] for v in vs) for k in range(3)], [max(v[k] for v in vs) for k in range(3)]
                if len(fs) == 16:                                                  # metal in the crucible
                    new = [t.verts.new(v) for v in vs]
                    for f in fs:
                        t.faces.new([new[k] for k in f])
                else:
                    flame(t, ((lo[0] + hi[0]) / 2, (lo[1] + hi[1]) / 2, lo[2] - 0.05), (hi[2] - lo[2]) * 1.15, (hi[0] - lo[0]) * 0.36, i + 1)
        tint(bm, uv, fire, first + 1)
        return ["Rock", "M_Mine_Ember"]
    s.export(n, [("furnace", None)], extra=more, cam=(1.0, -0.8, 0.35), shots=[("mouth", (1, -0.35, 0.25), (0.3, 0, 1.2), 1.0)])
    write_boxes(s)


if __name__ == "__main__":
    main()
