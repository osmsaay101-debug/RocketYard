"""
G-267, G-268: the rock round the hidden workshop of the mine (the former crystal chamber).

  SM_Cave_WorkshopChamber  the chamber without its crystals (+ _Col: the old plain shape, also without them)
  SM_Cave_WorkshopWall     closes the narrow end of the tunnel from the first hall; in it the doorway and the pocket the door slides into
  SM_Cave_WorkshopDoor     the piece of that wall that fills the doorway (ACaveSecretDoor moves it)
  SM_Cave_PassageThroat    lines the old doorway at the back, so that it is a plain passage now
  SM_Cave_RubbleFrame      the roof that came down in the tunnel; in its hole lie the stones that are broken (ACaveRubbleBlocker)

Wall, throat and door are drawn in the chamber's space (metres; x = Unreal world y - 7000, y = world x + 1800, z = world z - 120) and turned to the space of
their door: origin at the doorway's middle on the floor, they stand there with yaw -90. The frame stands at ACaveRubbleBlocker::Spot with its yaw, +x into the tunnel.
Then: Tools/UE5/import_workshop_g267.py, place_workshop_g267.py

  blender --background --factory-startup --python Tools/Blender/build_workshop_rock_g268.py -- [chamber] [wall] [throat] [frame] [look]
"""
import math
import os
import random
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import build_mine_g37_rock as rock  # noqa: E402
import bmesh  # noqa: E402
import bpy  # noqa: E402
from mathutils import Matrix, Vector, noise  # noqa: E402

DOOR, OLD_DOOR = -11.70, 10.35                                                     # world y 5830 and 8035
JAMB, BACK, REAR = 0.55, 1.55, 1.95                                                 # from the front: end of the doorway, back of the pocket, face to the workshop
SLIDE, THICK = 3.65, 0.60                                                           # ACaveSecretDoor::SlideSide
LEVER = (-2.35, 1.85)                                                               # the crooked lantern: the rock is flat there
# outlines in the wall's plane (y, z), against the clock seen from +x
GATE = [(-1.72, -0.75), (1.76, -0.75), (1.82, 1.95), (1.34, 3.02), (0.25, 3.40), (-0.95, 3.24), (-1.84, 2.20)]
OLD_GATE = [(-1.42, -0.7), (1.46, -0.7), (1.60, 1.75), (0.95, 3.02), (-0.75, 3.16), (-1.58, 2.05)]    # build_secret_passage_g49.py
OLD_ARCH = [(-1.30, 0.03), (1.30, 0.03), (1.44, 1.3), (1.20, 2.40), (0.55, 2.98), (-0.50, 3.05), (-1.15, 2.45), (-1.42, 1.3)]
HOLE = [(-2.15, -1.2), (2.10, -1.2), (2.32, 1.30), (2.05, 2.55), (1.10, 3.35), (-0.35, 3.52), (-1.60, 3.05), (-2.28, 1.80)]
FALL = 0.14                                                                         # the tunnel's floor goes down by this


def grid(a, b, flip=False):
    F = []
    for i in range(a - 1):
        for j in range(b - 1):
            q = [i * b + j, (i + 1) * b + j, (i + 1) * b + j + 1, i * b + j + 1]
            F.append(q[::-1] if flip else q)
    return F


def panel(x, y0, y1, z0, z1, front):
    """An upright sheet at x; front = -1 looks to -x, 1 to +x"""
    ny, nz = max(2, round((y1 - y0) / 0.9) + 1), max(2, round((z1 - z0) / 0.9) + 1)
    return [Vector((x, y0 + (y1 - y0) * i / (ny - 1), z0 + (z1 - z0) * j / (nz - 1))) for i in range(ny) for j in range(nz)], grid(ny, nz, flip=front < 0)


def cut(bm, outline):
    """Cuts the sheet along the outline -> the faces inside it"""
    pairs = list(zip(outline, outline[1:] + outline[:1]))
    for (ya, za), (yb, zb) in pairs:
        geom = bm.faces[:] + bm.edges[:] + bm.verts[:]
        bmesh.ops.bisect_plane(bm, geom=geom, dist=1e-4, plane_co=Vector((0, ya, za)), plane_no=Vector((0, zb - za, -(yb - ya))).normalized())
    bmesh.ops.triangulate(bm, faces=[f for f in bm.faces if len(f.verts) > 3])

    def inside(f):
        c = f.calc_center_median()
        return all((zb - za) * (c.y - ya) - (yb - ya) * (c.z - za) < 0 for (ya, za), (yb, zb) in pairs)
    return [f for f in bm.faces if inside(f)]


def rim_quads(bm, edges, to, centre, inward):
    """A band from the edges to their moved copies; looks at the centre line (inward) or away from it"""
    new, out = {}, []
    floor = bm.verts.layers.float.get("floor")
    for v in {v for e in edges for v in e.verts}:
        new[v] = bm.verts.new(to(v.co))
        if floor:
            new[v][floor] = 0.0
    for e in edges:
        a, b = e.verts
        f = bm.faces.new((a, b, new[b], new[a]))
        f.normal_update()
        c = f.calc_center_median()
        if (f.normal.dot(Vector((0, centre[0] - c.y, centre[1] - c.z))) > 0) != inward:
            f.normal_flip()
        out.append(f)
    return new, out


def ring(outline, step=0.42):
    pts = []
    for (ya, za), (yb, zb) in zip(outline, outline[1:] + outline[:1]):
        n = max(1, round(math.hypot(yb - ya, zb - za) / step))
        pts += [(ya + (yb - ya) * i / n, za + (zb - za) * i / n) for i in range(n)]
    return pts


def seat(bm, x, outline, soft=0.8, flat=0.12):
    """Presses a sheet flat to x round an outline"""
    pts = [Vector((0, y, z)) for y, z in ring(outline, 0.1)]
    for v in bm.verts:
        d = min((Vector((0, v.co.y, v.co.z)) - q).length for q in pts)
        k = min(1.0, max(0.0, (d - flat) / soft))
        v.co.x = x + (v.co.x - x) * k * k * (3 - 2 * k)


def opening(bm, outline, to, inward_mid):
    """Cuts the outline out of a sheet and gives the hole sides up to x = to"""
    gone = cut(bm, outline)
    s = set(gone)
    rim = [e for f in gone for e in f.edges if any(g not in s for g in e.link_faces)]
    bmesh.ops.delete(bm, geom=gone, context="FACES")
    rim = [e for e in set(rim) if e.is_valid]
    if to is not None:
        rim_quads(bm, rim, lambda c: Vector((to, c.y, c.z)), inward_mid, True)


def stone(at, r, seed, squash=0.85):
    bm = bmesh.new()
    bmesh.ops.create_icosphere(bm, subdivisions=2, radius=1.0)
    vs = []
    for v in bm.verts:
        k = 1 + 0.35 * noise.noise(v.co * 1.4 + Vector((seed * 5, 0, 0)))
        vs.append(Vector((at[0] + v.co.x * r * 1.05 * k, at[1] + v.co.y * r * k, at[2] + v.co.z * r * squash * k)))
    fs = [[v.index for v in f.verts] for f in bm.faces]
    bm.free()
    return rock.boulder(vs, fs, 200, seed)


def kept_out(stones, outline, keep):
    """Presses what reaches further than keep into the hole of the outline back to its edge"""
    sides = list(zip(outline, outline[1:] + outline[:1]))[1:]                      # without the one under the floor
    side = lambda y, z, p, q: ((q[1] - p[1]) * (p[0] - y) - (q[0] - p[0]) * (p[1] - z)) / math.hypot(q[0] - p[0], q[1] - p[1])
    for bm in stones:
        for v in bm.verts:
            best = min(((side(v.co.y, v.co.z, p, q), p, q) for p, q in sides), key=lambda e: e[0])
            if best[0] > keep:
                p, q = best[1:]
                n = Vector((q[1] - p[1], -(q[0] - p[0]))).normalized() * (best[0] - keep) * 0.9
                v.co.y, v.co.z = v.co.y + n.x, v.co.z + n.y


def collar(outline, x, small, big, seed, keep=0.05, thin=(), gaps=0.0):
    """Broken rock along the edge of a hole, over the seam: big and small, some deep in the wall, some lying before it. thin: (y, z) near which only small ones lie;
    gaps: how much of the edge stays bare"""
    rng, stones = random.Random(seed), []
    pairs = list(zip(outline, outline[1:] + outline[:1]))[1:]
    for (ya, za), (yb, zb) in pairs:
        p, d = Vector((ya, za)), Vector((yb - ya, zb - za))
        n, t = Vector((d.y, -d.x)).normalized(), rng.uniform(0.0, 0.25)
        while t < d.length:
            q = p + d.normalized() * t
            tight = any(math.hypot(q.x - y, q.y - z) < 1.3 for y, z in thin)
            r = small if tight else small + (big - small) * rng.random() ** 1.8 * (1.25 if q.y < 1.0 else 1.0)
            t += r * rng.uniform(0.85, 1.35)
            if rng.random() < gaps:
                continue
            deep = rng.uniform(0.45, 1.0)                                          # how far it stands off the edge
            at = q + n * r * deep
            if at.y > -0.1:
                stones.append(stone((x + rng.uniform(-0.6, 0.35) * r, at.x, at.y), r, seed + len(stones), rng.uniform(0.6, 1.05)))
            if not tight and rng.random() < 0.40:                                  # a second one outside of it
                r2 = r * rng.uniform(0.5, 1.1)
                at = q + n * (r * (deep + 0.7) + r2 * 0.6)
                if at.y > -0.1:
                    stones.append(stone((x - rng.uniform(0.0, 0.5) * r2, at.x, at.y), r2, seed + 77 + len(stones), rng.uniform(0.6, 0.95)))
    kept_out(stones, outline, keep)
    return stones


def turned(bm, door):
    """from the chamber's space to the door's"""
    bm.transform(Matrix.Rotation(math.pi, 4, "Z") @ Matrix.Translation((-door, 0, 0)))
    return bm


def shade(parts, around=()):
    """The light at the seams counts everything that stands there"""
    full = bmesh.new()
    for bm in list(parts) + list(around):
        t = bpy.data.meshes.new("t")
        bm.to_mesh(t)
        full.from_mesh(t)
    for bm in parts:
        rock.colours(bm, full)


def out(name, parts):
    ob = rock.to_object(name, [(p, "Rock") for p in parts])
    rock.write(ob, name)
    return ob


def chamber():
    """The shell that is in the game, without the faces of the crystals"""
    bpy.ops.import_scene.fbx(filepath=os.path.join(rock.OUT, "SM_Cave_CrystalChamber.fbx"))
    ob = next(o for o in bpy.context.selected_objects if o.type == "MESH")
    me = ob.data
    names = [m.name.split(".")[0] for m in me.materials]
    bm = bmesh.new()
    bm.from_mesh(me)
    away = [f for f in bm.faces if names[f.material_index] == "Crystal"]
    print("[SHOP] crystals: %d of %d faces" % (len(away), len(bm.faces)))
    bmesh.ops.delete(bm, geom=away, context="FACES")
    bm.to_mesh(me)
    me.materials.pop(index=names.index("Crystal"))
    me.materials[0].name = "Rock"
    ob.name = me.name = "SM_Cave_WorkshopChamber"
    rock.write(ob, ob.name)
    old = rock.load("SM_Cave_CrystalChamber")
    bm = bmesh.new()
    for vs, fs in old["Rock"]:
        new = [bm.verts.new(v) for v in vs]
        for q in fs:
            try:
                bm.faces.new([new[i] for i in q])
            except ValueError:
                pass
    out("SM_Cave_WorkshopChamber_Col", [bm])


def wall():
    """Front to the tunnel, the pocket behind it, the face to the workshop; all of it runs into the rock of the narrow end"""
    mid = (0.0, 1.3)
    front = rock.shell([panel(DOOR, -4.5, 4.5, -1.0, 7.7, -1)], 0.6, None)            # G-339: up into the tunnel's roof; it ended open at 5.6 and one fell in behind it
    seat(front, DOOR, GATE, 0.7)
    for v in front.verts:                                                          # the lantern's place
        d = math.hypot(v.co.y - LEVER[0], v.co.z - LEVER[1])
        k = min(1.0, max(0.0, (d - 0.42) / 0.5))
        v.co.x = DOOR + (v.co.x - DOOR) * k
        v.co.x = min(v.co.x, DOOR + 0.40)
    gate = cut(front, GATE)
    slab = bmesh.new()
    slab.verts.layers.float.new("floor")
    copy = {v: slab.verts.new(v.co) for v in {v for f in gate for v in f.verts}}
    for f in gate:
        slab.faces.new([copy[v] for v in f.verts])
    for v in slab.verts:                                                           # 1.2 cm smaller all round; the middle a little uneven, like the rock beside it
        q = min(1.0, min((Vector((v.co.y, v.co.z)) - Vector(p)).length for p in ring(GATE, 0.1)) / 0.7)
        v.co.x = DOOR - 0.10 * q * (0.6 + rock.breaks(Vector((DOOR, v.co.y, v.co.z)), 0.9, 5))
        v.co.y, v.co.z = mid[0] + (v.co.y - mid[0]) * 0.993, mid[1] + (v.co.z - mid[1]) * 0.994
    face, edges = slab.faces[:], [e for e in slab.edges if e.is_boundary]
    behind = lambda c: Vector((DOOR + THICK + 0.06 * noise.noise(Vector((c.y * 1.7, c.z * 1.7, 3))), c.y, c.z))
    new, _ = rim_quads(slab, edges, behind, mid, False)
    for v in {v for f in face for v in f.verts} - set(new):
        new[v] = slab.verts.new(behind(v.co))
    for f in face:
        slab.faces.new([new[v] for v in reversed(f.verts)])
    bmesh.ops.subdivide_edges(slab, edges=[e for e in slab.edges if e.calc_length() > 0.5 and not all(v.co.x < DOOR + 0.4 for v in e.verts)], cuts=1)
    bmesh.ops.triangulate(slab, faces=slab.faces[:])
    slab.normal_update()
    print("[SHOP] slab open edges %d, volume %.1f m3" % (sum(e.is_boundary for e in slab.edges), slab.calc_volume(signed=True)))
    opening(front, GATE, DOOR + JAMB, mid)
    a, b, y0, y1, top = DOOR + JAMB, DOOR + BACK, -2.2, 1.84 + SLIDE + 0.25, 3.75
    near = rock.shell([panel(a, y0, y1, -1.0, top, 1)], 0.9, None)
    opening(near, GATE, None, mid)
    for v in near.verts:
        v.co.x = a
    far = rock.shell([panel(b, y0, y1, -1.0, top, -1)], 0.7, None)
    seat(far, b, GATE)
    for v in far.verts:                                                            # never into the slab's way
        v.co.x = min(max(v.co.x, b), b + 0.12)
    opening(far, GATE, DOOR + REAR, mid)
    box = bmesh.new()
    for q in (((a, y0, top), (b, y0, top), (b, y1, top), (a, y1, top)), ((a, y0, -1), (b, y0, -1), (b, y0, top), (a, y0, top)), ((a, y1, -1), (a, y1, top), (b, y1, top), (b, y1, -1))):
        f = box.faces.new([box.verts.new(p) for p in q])
        f.normal_update()
        if f.normal.dot(Vector(((a + b) / 2, (y0 + y1) / 2, 1.4)) - f.calc_center_median()) < 0:
            f.normal_flip()
    rear = rock.shell([panel(DOOR + REAR, -6.0, 7.2, -1.0, 8.8, 1)], 0.5, None)
    seat(rear, DOOR + REAR, GATE, 0.7)
    for v in rear.verts:                                                           # not into the pocket
        v.co.x = max(v.co.x, DOOR + REAR - 0.2)
        away = min(1.0, max(0.0, (min((Vector((v.co.y, v.co.z)) - Vector(p)).length for p in ring(GATE, 0.2)) - 0.5) / 1.3))
        away *= 0.0 if -1.8 < v.co.y < 1.9 and v.co.z < 2.6 else 1.0
        q = Vector((DOOR, v.co.y, v.co.z))
        up = max(0.0, v.co.z - 3.9)                                                # G-339: no flat board over the door: it bulges, steps out in beds and leans into the roof
        v.co.x += away * (0.42 * max(-0.2, rock.breaks(q, 0.55, 8) + 0.35) + 0.16 * rock.breaks(q, 1.2, 9) + 0.22 * rock.ledge(q)) + 0.055 * up * up
        side = max(0.0, -3.6 - v.co.y, v.co.y - 6.1)                               # and its ends run back into the rock beside it
        v.co.x = max(v.co.x - 0.9 * side * side, min(v.co.x, DOOR + 0.4))
    opening(rear, GATE, None, mid)
    stones = [stone((DOOR - 0.35, 3.05, 0.35), 0.62, 41), stone((DOOR - 0.30, -3.35, 0.30), 0.50, 42), stone((DOOR + REAR + 0.3, 3.0, 0.2), 0.60, 43), stone((DOOR + REAR + 0.25, -3.25, 0.2), 0.42, 44)]
    stones += collar(GATE, DOOR + REAR + 0.02, 0.22, 0.62, 300, thin=((-2.0, 0.6),), gaps=0.35)
    stones += [stone((DOOR + REAR + x, y, z), size, 340 + i) for i, (x, y, z, size) in enumerate((
        (0.25, -2.3, 4.7, 0.62), (0.42, 0.5, 5.0, 0.72), (0.35, 2.4, 4.4, 0.55), (0.60, -0.9, 6.0, 0.80), (0.70, 1.9, 6.1, 0.70), (0.45, 3.6, 5.4, 0.66), (0.40, -3.2, 5.9, 0.60)))]
    # the workshop's side; the lever stands at the left
    parts = [front, near, far, box, rear] + stones
    shade(parts + [slab], ())
    return out("SM_Cave_WorkshopWall", [turned(p, DOOR) for p in parts]), out("SM_Cave_WorkshopDoor", [turned(slab, DOOR)])


def throat():
    """From the old doorway to the tunnel behind it"""
    n = 44
    x0, x1 = OLD_DOOR + JAMB - 0.22, OLD_DOOR + BACK + 0.10

    def at(outline, k):
        """The outline by angle round (0, 1.2), a hand wider, not below the floor"""
        a = -math.pi / 2 + 2 * math.pi * k / n
        d = Vector((math.cos(a), math.sin(a)))
        best = 0.0
        for (ya, za), (yb, zb) in zip(outline, outline[1:] + outline[:1]):
            p, e = Vector((ya, za - 1.2)), Vector((yb - ya, zb - za))
            den = d.x * e.y - d.y * e.x
            if abs(den) > 1e-9:
                t, u = (p.x * e.y - p.y * e.x) / den, (p.x * d.y - p.y * d.x) / den
                if t > 0 and -1e-6 <= u <= 1 + 1e-6:
                    best = max(best, t)
        return d.x * best * 1.03, max(-0.12, 1.2 + d.y * best * 1.03)
    V, rows = [], 7
    for i in range(rows):
        f = i / (rows - 1)
        g = f * f * (3 - 2 * f)
        for k in range(n):
            (ya, za), (yb, zb) = at(OLD_GATE, k), at(OLD_ARCH, k)
            V.append(Vector((x0 + (x1 - x0) * f, ya + (yb - ya) * g, za + (zb - za) * g)))
    F = [[i * n + k, i * n + (k + 1) % n, (i + 1) * n + (k + 1) % n, (i + 1) * n + k][::-1] for i in range(rows - 1) for k in range(n) if V[i * n + k].z > -0.1 or V[i * n + (k + 1) % n].z > -0.1]
    tube = rock.shell([(V, F)], 0.6, None)
    good = sum(f.calc_area() for f in tube.faces if f.normal.dot(Vector((0, 0, 1.4)) - Vector((0, f.calc_center_median().y, f.calc_center_median().z))) > 0)
    print("[SHOP] throat looks inward: %.0f%%" % (100 * good / sum(f.calc_area() for f in tube.faces)))
    parts = [tube] + collar(OLD_GATE, OLD_DOOR + 0.12, 0.24, 0.66, 400, gaps=0.15) + collar(OLD_ARCH, x1, 0.24, 0.42, 500, 0.08)
    shade(parts)
    return out("SM_Cave_PassageThroat", [turned(p, OLD_DOOR) for p in parts])


def frame():
    """What came down for good, round the stones that can be broken: block on block along the hole, before and behind a sheet that runs into the tunnel's walls"""
    lo, hi = 1.10, 1.60
    mid = (0.0, 1.2)
    a = rock.shell([panel(lo, -4.9, 4.9, -1.4, 5.8, -1)], 0.6, None)
    wide = [(y * 1.17, 1.2 + (z - 1.2) * 1.14) for y, z in HOLE]                       # its edge stays behind the blocks
    seat(a, lo, wide, 0.5, 0.05)
    opening(a, wide, hi, mid)
    b = rock.shell([panel(hi, -4.9, 4.9, -1.4, 5.8, 1)], 0.6, None)
    seat(b, hi, wide, 0.5, 0.05)
    opening(b, wide, None, mid)
    rng = random.Random(268)
    arc = [Vector(p) for p in HOLE[1:] + HOLE[:1]]
    long = [0.0]
    for p, q in zip(arc, arc[1:]):
        long.append(long[-1] + (q - p).length)

    def on_arc(t):
        for i in range(len(arc) - 1):
            if t <= long[i + 1] or i == len(arc) - 2:
                d = (arc[i + 1] - arc[i]).normalized()
                return arc[i] + d * (t - long[i]), Vector((d.y, -d.x))             # the point and the way out of the hole
    stones, seed = [], 60
    for x, first in ((0.62, 0.9), (2.02, 1.2)):                                    # before and behind the sheet
        for away, small, big in ((0.72, 0.52, 0.80), (1.75, 0.70, 1.05)):          # along the hole, and outside of those
            t = first + rng.uniform(0, 0.3)
            while t < long[-1] - 0.7:
                p, n = on_arc(t)
                r = rng.uniform(small, big) * (1.12 if p.y < 1.0 else 1.0)         # the heavy ones lie below
                q = p + n * r * away
                stones.append(stone((x + rng.uniform(-0.30, 0.22) * (1 if x < 1 else -1), q.x, q.y), r, seed, rng.uniform(0.72, 0.95)))
                seed += 1
                t += r * rng.uniform(1.15, 1.45) * (1.0 if away < 1 else 0.75)
    for x, y, r in ((-0.55, -2.75, 0.50), (-0.80, 2.55, 0.42), (-0.95, -3.25, 0.34), (2.95, -2.75, 0.40), (3.05, 2.70, 0.48)):     # rolled down
        stones.append(stone((x, y, r * 0.35), r, seed))
        seed += 1
    kept_out(stones, HOLE, 0.10)
    parts = [a, b] + stones
    for bm in parts:                                                               # stands on the sloping floor
        for v in bm.verts:
            v.co.z -= FALL * v.co.x
    print("[SHOP] %d blocks" % len(stones))
    shade(parts)
    return out("SM_Cave_RubbleFrame", parts)


if __name__ == "__main__":
    want = [a for a in sys.argv[sys.argv.index("--") + 1:]] if "--" in sys.argv else []
    for name, do in (("chamber", chamber), ("wall", wall), ("throat", throat), ("frame", frame)):
        if want and name not in want and want != ["look"]:
            continue
        bpy.ops.wm.read_factory_settings(use_empty=True)
        obs = do()
        if "look" in want:
            if name == "wall":
                rock.look(obs[0], "WorkshopWall", [((6, 1.5, 1.7), (0, 0, 1.6), 75), ((-7, -1.5, 1.7), (-2, 0, 1.6), 75), ((3, 1.0, 1.7), (-1.0, -2.5, 1.6), 80)])
            elif name == "frame":
                rock.look(obs, "RubbleFrame", [((-6, 1, 1.7), (0.5, 0, 1.8), 75), ((7, 1, 1.0), (2, 0, 1.5), 75)])
            elif name == "throat":
                rock.look(obs, "PassageThroat", [((3, 0.4, 1.7), (-2, 0, 1.5), 75)])
