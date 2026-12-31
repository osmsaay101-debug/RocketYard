"""G-363: 3D sketch of the fight ring on the club ship's podium. Pictures only; nothing here goes into the game.

  G363_ROOT=<checkout with SourceArt> blender -b --factory-startup -P Tools/Blender/sketch_club_ring_g363.py -- out=<folder> [only=dans,dovus,dusus,raunt,ust] [q=0.5]

The ship is build_ship_club_g50.py as it stands. New: six posts that rise out of the podium's edge with two velvet ropes, a stand with
gong, gloves, money bowl and the lamps of the won rounds, boxing gloves, a round card.
"""
import json
import math
import os
import sys

ROOT = os.environ.get("G363_ROOT") or os.path.abspath(os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", ".."))
sys.path.insert(0, os.path.join(ROOT, "Tools", "Blender"))
import bpy  # noqa: E402
import build_ship_club_g50 as C  # noqa: E402
from build_ship_club_g50 import *  # noqa: E402,F403
from build_ship_casino_g50 import tidy  # noqa: E402
import character_kit_g50 as K  # noqa: E402

ARG = dict(a.split("=", 1) for a in sys.argv[sys.argv.index("--") + 1:] if "=" in a)
OUT_, ONLY, Q = ARG["out"], [a for a in ARG.get("only", "").split(",") if a], float(ARG.get("q", 1))
CH = os.path.join(ROOT, "SourceArt", "Art", "Characters")
PC, TOP = V((2.55, 0, 3.07)), 3.07
STEPS = math.radians(39)                                        # the podium's steps towards the curtain
POST = [STEPS + math.radians(30 + 60 * q) for q in range(6)]    # the way up lies between two posts
RED, BLUE = "#C4161C", "#1B4FC4"
polar = lambda a, r, z=0.0: V((PC.x + r * math.cos(a), PC.y + r * math.sin(a), TOP + z))
STAND_A = math.radians(-66)


# ------------------------------------------------------------------ the ring
def posts(k, up):
    for a in POST:
        b = polar(a, 1.22)
        if not up:                                              # sunk: only a brass lid shows
            k.lathe([(0.062, 0.0), (0.062, 0.006), (0.045, 0.012), (0, 0.013)], b, BRASS, GOLD, 18)
            continue
        k.lathe([(0.075, 0), (0.075, 0.012), (0.05, 0.02), (0.05, 0.05)], b, BRASS, GOLD, 18)
        k.lathe([(0.048, 0.04), (0.056, 0.08), (0.056, 0.94), (0.048, 0.98)], b, FABRIC, lin("#B0186A", 1.5), 18)
        for z in (0.50, 0.88):
            k.lathe([(0.058, -0.022), (0.066, -0.012), (0.066, 0.012), (0.058, 0.022)], b + V((0, 0, z)), BRASS, GOLD, 18)
        k.ball(b + V((0, 0, 1.03)), 0.058, BRASS, GOLD, 16)


def ropes(k, push=None, open_side=False):
    """push: (side, outwards m, down m) of the rope somebody falls over."""
    for q in range(6):
        a, b = polar(POST[q - 1], 1.22), polar(POST[q], 1.22)
        if open_side and q == 0:
            continue
        for z, tint in ((0.50, "#FF3CA0"), (0.88, "#FFC23C")):
            n = 14
            P = []
            for w in range(n + 1):
                u = w / n
                p = a.lerp(b, u) + V((0, 0, z - 0.035 * math.sin(PI * u)))
                if push and push[0] == q:
                    m = (a + b) / 2 - PC
                    m.z = 0
                    p += m.normalized() * push[1] * math.sin(PI * u) ** 0.8 - V((0, 0, push[2] * math.sin(PI * u)))
                P.append(p)
            k.pipe(P, 0.021, FABRIC, lin(tint, 1.35), 10)


def stand(k):
    """Gong, hooks for two pairs of gloves, bowl for the thrown money, two lamps a side for the rounds won."""
    c = polar(STAND_A, 1.74)
    c.z = DZ + 0.01
    t = V((-math.sin(STAND_A), math.cos(STAND_A), 0))           # along the crossbar
    n = V((-math.cos(STAND_A), -math.sin(STAND_A), 0))          # towards the podium
    k.lathe([(0.24, 0), (0.24, 0.03), (0.10, 0.05), (0.03, 0.09), (0.024, 0.2), (0.024, 1.78), (0.04, 1.80), (0, 1.86)], c, BRASS, GOLD, 24)
    for z, w in ((1.66, 0.42), (0.98, 0.0)):
        if w:
            k.pipe([c + t * -w + V((0, 0, z)), c + t * w + V((0, 0, z))], 0.018, BRASS, GOLD, 10)
    g = c + n * 0.05 + V((0, 0, 1.32))
    k.pipe([c + t * -0.12 + V((0, 0, 1.66)), g + t * -0.11 + V((0, 0, 0.17))], 0.006, FABRIC, lin("#B0186A", 1.4), 6)
    k.pipe([c + t * 0.12 + V((0, 0, 1.66)), g + t * 0.11 + V((0, 0, 0.17))], 0.006, FABRIC, lin("#B0186A", 1.4), 6)
    R = n.to_track_quat("Z", "Y").to_euler()
    k.lathe([(0, 0.022), (0.05, 0.030), (0.06, 0.016), (0.17, 0.010), (0.205, 0.004), (0.21, -0.03), (0.19, -0.03), (0, -0.01)], g, BRASS, lin("#D89A3C", 1.4), 36, rot=tuple(R))
    b = c + V((0, 0, 0.92))
    k.lathe([(0.03, 0.0), (0.13, 0.03), (0.20, 0.10), (0.225, 0.19), (0.215, 0.19), (0.19, 0.10), (0.12, 0.045), (0, 0.03)], b, BRASS, SILVER, 30)
    for s, tint in ((-1, RED), (1, BLUE)):
        for q in range(2):
            p = c + t * s * (0.20 + 0.13 * q) + V((0, 0, 1.72))
            k.lathe([(0.045, -0.04), (0.052, -0.02), (0.045, 0.0)], p, BRASS, GOLD, 16)
            k.ball(p + V((0, 0, 0.02)), 0.040, GLOW, shade(lin(tint), 1.0 if q == 0 else 0.10), 14)
    return c, t, n, b


def glove_mesh(name, tint):
    """Wrist at 0, fingers along +Z, thumb towards +X, palm towards -Y."""
    def ball(c, r):
        bpy.ops.mesh.primitive_uv_sphere_add(segments=32, ring_count=20, location=c)
        o = bpy.context.object
        o.scale = r
        return o
    obs = [ball((0.004, 0.0, 0.150), (0.098, 0.082, 0.098)), ball((0.0, -0.040, 0.165), (0.088, 0.062, 0.078)), ball((0.0, 0.006, 0.085), (0.080, 0.072, 0.080)),
           ball((0.082, -0.036, 0.115), (0.036, 0.040, 0.068))]
    bpy.ops.object.select_all(action="DESELECT")
    for o in obs:
        o.select_set(True)
    bpy.context.view_layer.objects.active = obs[0]
    bpy.ops.object.join()
    ob = bpy.context.object
    bpy.ops.object.transform_apply(location=True, rotation=True, scale=True)
    r = ob.modifiers.new("r", "REMESH")
    r.mode, r.voxel_size, r.use_smooth_shade = "VOXEL", 0.0055, True
    s = ob.modifiers.new("s", "SMOOTH")
    s.factor, s.iterations = 0.6, 5
    bpy.ops.object.convert(target="MESH")
    m = simple("glove_" + name, tint, 0.28, coat=0.5)
    ob.data.materials.clear()
    ob.data.materials.append(m)
    bpy.ops.mesh.primitive_cone_add(vertices=36, radius1=0.090, radius2=0.076, depth=0.115, location=(0, 0, 0.005))
    cuff = bpy.context.object
    bpy.ops.object.shade_smooth()
    cuff.data.materials.append(simple("cuff", "#EFE6D2", 0.7))
    rings = [cuff]
    for z, rr in ((-0.052, 0.092), (0.060, 0.080)):
        bpy.ops.mesh.primitive_torus_add(major_radius=rr, minor_radius=0.007, major_segments=36, minor_segments=8, location=(0, 0, z))
        bpy.ops.object.shade_smooth()
        bpy.context.object.data.materials.append(simple("trim", "#D9A62E", 0.35, 0.8))
        rings.append(bpy.context.object)
    bpy.ops.object.select_all(action="DESELECT")
    for o in rings + [ob]:
        o.select_set(True)
    bpy.context.view_layer.objects.active = ob
    bpy.ops.object.join()
    me = bpy.context.object.data
    bpy.data.objects.remove(bpy.context.object)
    return me


def simple(name, col, rough=0.6, metal=0.0, coat=0.0):
    if name in bpy.data.materials:
        return bpy.data.materials[name]
    m = bpy.data.materials.new(name)
    m.use_nodes = True
    b = next(x for x in m.node_tree.nodes if x.type == "BSDF_PRINCIPLED")
    b.inputs["Base Color"].default_value = (*[(v / 12.92 if v < .04045 else ((v + .055) / 1.055) ** 2.4) for v in (int(col[i:i + 2], 16) / 255 for i in (1, 3, 5))], 1)
    b.inputs["Roughness"].default_value, b.inputs["Metallic"].default_value, b.inputs["Coat Weight"].default_value = rough, metal, coat
    return m


# ------------------------------------------------------------------ people
AV = json.load(open(os.path.join(ROOT, "Tools", "UE5", "avatar_g161.json"), encoding="utf8"))
TINT = {v[0]: v[1] for g in AV["colors"].values() for v in g.values()}
MATS = {}


def lin3(c):
    c = [int(c[i:i + 2], 16) / 255 for i in (1, 3, 5)] if isinstance(c, str) else c
    return tuple((v / 12.92 if v < .04045 else ((v + .055) / 1.055) ** 2.4) for v in c) + (1,)


def small(m):
    for n in m.node_tree.nodes:
        if n.type == "TEX_IMAGE" and n.image and max(n.image.size) > 1024:
            n.image.scale(1024, 1024)


def part_mat(name, tints, skin):
    key = (name, str(tints), str(skin))
    if key in MATS:
        return MATS[key]
    m = bpy.data.materials.new(name)
    f = lambda k: os.path.join(CH, "Avatar", "Textures", "T_Av_%s_%s.png" % (name, k))
    K.textured(m, {k: f(k) for k in ("BC", "N", "ORM")})
    nt = m.node_tree
    bs = next(n for n in nt.nodes if n.type == "BSDF_PRINCIPLED")
    src = bs.inputs["Base Color"].links[0].from_socket
    orm = next(n for n in nt.nodes if n.type == "TEX_IMAGE" and "_ORM" in n.image.filepath)
    mk = nt.nodes.new("ShaderNodeTexImage")
    mk.image = bpy.data.images.load(f("M"), check_existing=True)
    mk.image.colorspace_settings.name = "Non-Color"
    sep = nt.nodes.new("ShaderNodeSeparateColor")
    nt.links.new(mk.outputs[0], sep.inputs[0])
    for w, t in [(sep.outputs[i], t) for i, t in enumerate(tints)] + [(orm.outputs["Alpha"], [v / 0.56 * 0.95 for v in skin])]:
        mx = nt.nodes.new("ShaderNodeMix")
        mx.data_type, mx.blend_type = "RGBA", "MULTIPLY"
        i = [s for s in mx.inputs if s.type == "RGBA"]
        nt.links.new(w, mx.inputs[0])
        nt.links.new(src, i[0])
        i[1].default_value = lin3(t) if isinstance(t, str) else (*[max(0., v) for v in lin3([min(1., q) for q in t])[:3]], 1)
        src = next(s for s in mx.outputs if s.type == "RGBA")
    nt.links.new(src, bs.inputs["Base Color"])
    small(m)
    MATS[key] = m
    return m


def bone(arm, n):
    return next(b for b in arm.pose.bones if b.name.split(":")[-1] == n)


def head_of(arm, n):
    return arm.matrix_world @ bone(arm, n).head


def aim(arm, n, d):
    b = bone(arm, n)
    M = arm.matrix_world @ b.matrix
    q = M.to_quaternion()
    q = (q @ V((0, 1, 0))).rotation_difference(V(d).normalized()) @ q
    b.matrix = arm.matrix_world.inverted() @ (Matrix.Translation(M.translation) @ q.to_matrix().to_4x4() @ Matrix.Diagonal((*M.to_scale(), 1)))
    bpy.context.view_layer.update()


def reach(arm, side, target, hint):
    """Two-bone reach of a hand (metres, the body's own space)."""
    s, e, h = (head_of(arm, side + n) for n in ("Arm", "ForeArm", "Hand"))
    l1, l2 = (e - s).length, (h - e).length
    d = V(target) - s
    D = min(d.length, (l1 + l2) * 0.995)
    d.normalize()
    a = (l1 * l1 - l2 * l2 + D * D) / (2 * D)
    side_ = V(hint) - d * d.dot(V(hint))
    el = s + d * a + side_.normalized() * math.sqrt(max(0, l1 * l1 - a * a))
    aim(arm, side + "Arm", el - s)
    aim(arm, side + "ForeArm", s + d * D - el)


def place(x, y, z, look, tilt=0.0, about=0.7):
    """look: point he faces. tilt: degrees he leans back."""
    yaw = math.atan2(look[0] - x, -(look[1] - y))
    return Matrix.Translation((x, y, z)) @ Matrix.Rotation(yaw, 4, "Z") @ Matrix.Translation((0, 0, about)) @ Matrix.Rotation(-math.radians(tilt), 4, "X") @ Matrix.Translation((0, 0, -about))


def person(who, clip, at, M, gloves=None, pose=None, more=None):
    """who: a preset, or 'Dancer'. gloves: 'red' / 'blue'. pose(arm): moves arms afterwards. Gives the static meshes."""
    sc = bpy.context.scene
    old = set(sc.objects)
    arms, obs, cx = [], [], 0.0
    if who == "Dancer":
        bpy.ops.import_scene.fbx(filepath=os.path.join(CH, "G50", "SK_Club_Dancer.fbx"))
        ob = next(o for o in sc.objects if o not in old and o.type == "MESH")
        for q, sl in enumerate(ob.material_slots):
            n = sl.material.name.split(".")[0].replace("MI_Club_Dancer_", "")
            if n not in MATS:
                MATS[n] = m = bpy.data.materials.new("Dancer_" + n)
                K.textured(m, {k: os.path.join(CH, "G50", "Textures", "T_Club_Dancer_%s_%s.png" % ("Outfit" if n == "Veil" else n, k)) for k in ("BC", "N", "ORM")})
                small(m)
            ob.data.materials[q] = MATS[n]
        obs, arms, size = [ob], [o for o in sc.objects if o not in old and o.type == "ARMATURE"], 1.0
    else:
        p = AV["presets"][who]
        sh = dict(p["shapes"])
        w = sh.pop("Weight", 0)
        size = 1 + 0.05 * sh.pop("Height", 0)
        sh["Fat" if w > 0 else "Thin"] = abs(w)
        parts = ["Body"] + list(p["parts"])
        if any(n.startswith("Hat_") for n in parts):
            sh["UnderHat"] = 1
        if not any(n in parts for n in ("Top_Dayi", "Top_TankTop", "Top_Vest", "Top_PrisonTee")):
            sh["UnderSleeve"] = 1
        col = p["colors"]
        c = lambda k, d=None: TINT.get(col.get(k), d)
        skin = c("Skin", [0.56, 0.5, 0.465])
        cx = 0.0325
        for n in parts:
            slot, seen = n.split("_")[0], set(sc.objects)
            bpy.ops.import_scene.fbx(filepath=os.path.join(CH, "Avatar", "SK_Av_%s.fbx" % n))
            new = [o for o in sc.objects if o not in seen]
            arms += [o for o in new if o.type == "ARMATURE"]
            o = next(o for o in new if o.type == "MESH")
            if slot == "Body":
                t = ("#FFFFFF", "#FFFFFF", c("Eyes", "#6A3F1D"))
            else:
                a = c(slot) or {"Top": "#C2601F", "Pants": "#C2601F", "Shoes": "#3A3231", "Brows": "#3A2519"}.get(slot, "#FFFFFF")
                if n in ("Top_Dayi", "Pants_Dayi", "Extra_DayiProp"):
                    a = "#FFFFFF"
                t = (a, c(slot + "2") or ("#D8C7A0" if slot in ("Top", "Pants", "Hat") else a))
            o.data.materials.clear()
            o.data.materials.append(part_mat(n, t, skin))
            if o.data.shape_keys:
                for kb in o.data.shape_keys.key_blocks[1:]:
                    kb.slider_min, kb.slider_max = -2, 2
                    kb.value = sh.get(kb.name, 0.)
            obs.append(o)
    path = next(f for f in (os.path.join(CH, "G50", "Anim_Club_%s.fbx" % clip), os.path.join(CH, "Rigged", "Anim_Prisoner_V3_%s.fbx" % clip), os.path.join(CH, "Avatar", "Anim_Av_%s.fbx" % clip)) if os.path.exists(f))
    for a in arms:
        K.use_clip(a, path, at)
        if pose:
            pose(a)
    bpy.context.view_layer.update()
    seat = clip.startswith("Sit_")                              # these clips stand on x = 0
    W = M @ Matrix.Scale(size, 4) @ Matrix.Translation((0 if seat else -cx, 0 if seat or who == "Dancer" else -0.07, 0))
    dg, res = bpy.context.evaluated_depsgraph_get(), []
    for o in obs:
        me = bpy.data.meshes.new_from_object(o.evaluated_get(dg))
        n = bpy.data.objects.new(who, me)
        n.matrix_world = W @ o.matrix_world
        res.append(n)
    if gloves:
        for side in ("Right", "Left"):
            w, m, i, p, e = (head_of(arms[0], side + n) for n in ("Hand", "HandMiddle1", "HandIndex1", "HandPinky1", "HandMiddle4"))
            z = (m - w).normalized()
            x = (i - p) - z * z.dot(i - p)
            x.normalize()
            y = z.cross(x)
            if (e - m).dot(y) > 0:                              # the palm lies on -y; mirrored for one of the hands
                y = -y
            g = bpy.data.objects.new("glove", GLOVE[gloves])
            g.matrix_world = W @ Matrix((( x.x, y.x, z.x, w.x), (x.y, y.y, z.y, w.y), (x.z, y.z, z.z, w.z), (0, 0, 0, 1))) @ Matrix.Scale(1.08, 4)
            res.append(g)
    for o in obs + arms:
        bpy.data.objects.remove(o)
    if more:
        res += more(W)
    return res


def round_card(n):
    def f(W):
        o = []
        bpy.ops.mesh.primitive_cube_add(size=1, location=(0, -0.05, 1.93))
        b = bpy.context.object
        b.scale = (0.50, 0.018, 0.40)
        b.data.materials.append(simple("card", "#F5EFE0", 0.6))
        bpy.ops.mesh.primitive_cube_add(size=1, location=(0, -0.047, 1.93))
        e = bpy.context.object
        e.scale = (0.54, 0.014, 0.44)
        e.data.materials.append(simple("card_edge", "#D9A62E", 0.35, 0.8))
        for y, r in ((-0.062, 0), (-0.036, PI)):
            c = bpy.data.curves.new("n", "FONT")
            c.body, c.size, c.align_x, c.align_y, c.extrude, c.offset = n, 0.42, "CENTER", "CENTER", 0.002, 0.010
            c.materials.append(simple("card_no", "#B0186A", 0.5))
            t = bpy.data.objects.new("n", c)
            bpy.context.scene.collection.objects.link(t)
            t.location, t.rotation_euler = (0, y, 1.93), (PI / 2, 0, r)
            o.append(t)
        o += [b, e]
        bpy.context.view_layer.update()
        for q in o:
            q.matrix_world = W @ q.matrix_world
            bpy.context.scene.collection.objects.unlink(q)
        return o
    return f


def notes(places, seed=3):
    """Banknotes; places: (x, y, z, how many, spread)."""
    r, out_ = random.Random(seed), []
    me = bpy.data.meshes.new("note")
    me.from_pydata([(-.07, -.034, 0), (0, -.034, .008), (.07, -.034, 0), (.07, .034, .002), (0, .034, .010), (-.07, .034, .002)], [], [(0, 1, 4, 5), (1, 2, 3, 4)])
    me.materials.append(simple("note", "#6FA060", 0.8))
    for x, y, z, n, s in places:
        for q in range(n):
            o = bpy.data.objects.new("note", me)
            a, d = r.uniform(0, 2 * PI), s * math.sqrt(r.random())
            o.location = (x + d * math.cos(a), y + d * math.sin(a), z + 0.004 + (q * 0.006 if s < 0.2 else r.uniform(0, 0.01)))
            o.rotation_euler = (r.uniform(-.25, .25) if s < 0.2 else r.uniform(-.06, .06), r.uniform(-.25, .25) if s < 0.2 else 0, r.uniform(0, 6.28))
            out_.append(o)
    return out_


# ------------------------------------------------------------------ build
if "alone" not in sys.argv:
    sys.argv.append("alone")
ship = C.club()
up, down, rp, rpush, st = (ship.mesh(n) for n in ("ring_up", "ring_down", "ring_ropes", "ring_pushed", "ring_stand"))
posts(up, True)
posts(down, False)
ropes(rp)
FALL = 4                                                        # over which rope he goes: the side of the sofas
ropes(rpush, (FALL, 0.17, 0.22))
sc_, st_, sn_, bowl = stand(st)
for k in ship.kits:
    tidy(k)
for k in ship.kits:
    k.occlude([ship.kits[0]] if k is ship.kits[1] else [], 6)
ship.preview("x", [], night=True)
sc = bpy.context.scene
RING = {n: next(o for o in bpy.data.objects if o.name.startswith(n)) for n in ("ring_up", "ring_down", "ring_ropes", "ring_pushed", "ring_stand")}
bpy.ops.mesh.primitive_uv_sphere_add(segments=24, ring_count=14, radius=0.42, location=(1.15, 0, 5.32))      # the map's ball
bpy.context.object.data.materials.append(simple("ball", "#D8DCE6", 0.12, 1.0))
sc.view_settings.view_transform, sc.view_settings.look = "AgX", "AgX - Medium High Contrast"
GLOVE = dict(red=glove_mesh("red", RED), blue=glove_mesh("blue", BLUE))


def lamp(at_, to, e, size, col=(1, .93, .84), spot=None):
    l = bpy.data.lights.new("x", "SPOT" if spot else "AREA")
    l.energy, l.color = e, col
    if spot:
        l.spot_size, l.spot_blend, l.shadow_soft_size = math.radians(spot), 0.35, size
    else:
        l.size = size
    o = bpy.data.objects.new("x", l)
    o.location = at_
    o.rotation_euler = (V(to) - V(at_)).to_track_quat("-Z", "Y").to_euler()
    return o


def hung(gl, s):
    """A pair of gloves on its hook of the stand."""
    res = []
    for q in (-1, 1):
        o = bpy.data.objects.new("glove", GLOVE[gl])
        p = sc_ + st_ * (s * 0.33 + q * 0.082) + sn_ * (0.03 + 0.03 * q) + V((0, 0, 1.55 - 0.03 * (q > 0)))
        X = st_ * q
        Z = V((0, 0, -1))
        o.matrix_world = Matrix.Translation(p) @ Matrix((X, Z.cross(X), Z)).transposed().to_4x4()
        res.append(o)
    return res


SEATS = ship.data["seats"]


def crowd(rows):
    """rows: (seat number, preset, clip, at)"""
    res = []
    for n, who, clip, at_ in rows:
        s = SEATS[n]
        x, y, z = s["at"][0] / 100, -s["at"][1] / 100, s["at"][2] / 100
        t = math.radians(s["yaw"])
        res += person(who, clip, at_, place(x, y, z, (x + math.cos(t), y - math.sin(t))))
    return res


def shoot(name, eye, target, lens, objs, ring, size=(1440, 900), ortho=None, clip=0.05):
    if ONLY and name not in ONLY:
        return
    objs = objs()
    for o in objs:
        sc.collection.objects.link(o)
    for n, o in RING.items():
        o.hide_render = n not in ring
    c = bpy.data.objects.new("c", bpy.data.cameras.new("c"))
    sc.collection.objects.link(c)
    c.data.lens, c.data.clip_start, c.location = lens, clip, eye
    c.rotation_euler = (V(target) - V(eye)).to_track_quat("-Z", "Y").to_euler()
    if ortho:
        c.data.type, c.data.ortho_scale = "ORTHO", ortho
        c.rotation_euler = (0, 0, 0)
    for o in bpy.data.objects:
        if o.name.startswith(("Sphere", "ball")):               # the plan looks through the map's ball
            o.hide_render = bool(ortho)
    sc.camera = c
    sc.cycles.samples, sc.cycles.use_denoising = int(96 * Q), True
    sc.render.resolution_x, sc.render.resolution_y = int(size[0] * Q), int(size[1] * Q)
    sc.render.image_settings.file_format = "PNG"
    sc.render.filepath = os.path.join(OUT_, name + ".png")
    bpy.ops.render.render(write_still=True)
    print("[G363] picture", name, flush=True)
    for o in objs + [c]:
        bpy.data.objects.remove(o)


# ------------------------------------------------------------------ scenes
os.makedirs(OUT_, exist_ok=True)
A0, A1 = math.radians(56), math.radians(236)                    # the two fighters stand across the camera
P0, P1 = polar(A0, 0.44), polar(A1, 0.44)
white = lambda: [lamp((2.2, 0.3, 5.7), (2.55, 0, 3.6), 330, 0.15, spot=74), lamp((0.0, 2.6, 5.4), (2.6, -0.4, 3.6), 75, 1.2)]


def dayi(at_, look, gong=False):
    def f(a):
        if gong:
            reach(a, "Right", (-0.45, -0.42, 1.18), (-1, 0.3, -0.4))
            reach(a, "Left", (0.42, -0.10, 1.62), (1, 0.3, -0.3))
        else:
            reach(a, "Right", (-0.30, -0.10, 1.75), (-1, 0.2, 0))
            reach(a, "Left", (0.50, -0.28, 1.05), (1, 0.4, -0.4))
    return person("Club_Dayi", "Dayi_Walk", 0.0, place(*at_, look), pose=f)


def carried(a):
    reach(a, "Right", (-0.25, -0.05, 1.74), (-1, 0.2, -0.2))
    reach(a, "Left", (0.25, -0.05, 1.74), (1, 0.2, -0.2))


CROWD = lambda: crowd([(7, "Prisoner_3", "Sit_Sofa", .2), (8, "Prisoner_4", "Sit_Sofa", .6)])
CAM = ((-0.45, 1.95, DZ + 1.85), (2.95, -0.35, DZ + 1.15), 23)

shoot("dans", *CAM, lambda: person("Dancer", "Dancer_Dance", .30, place(2.55, 0, TOP, (-0.5, 1.6))) + hung("red", -1) + hung("blue", 1) + CROWD() + white()[1:]
      + notes([(2.45, 0.1, TOP + 0.006, 16, 0.85)]), ("ring_down", "ring_stand"))
shoot("dovus", *CAM, lambda: person("Prisoner_1", "Gym_PunchR", .29, place(P0.x, P0.y, TOP, P1), gloves="red")
      + person("Prisoner_2", "HitReact", .35, place(P1.x, P1.y, TOP, P0, 9), gloves="blue") + dayi((4.22, 0.42, DZ), (1.6, 0.9))
      + person("Dancer", "Dancer_Thanks", .15, place(4.75, 1.35, DZ, (2.5, 0))) + CROWD() + white() + notes([(*bowl[:2], bowl[2] + 0.12, 26, 0.12)]), ("ring_up", "ring_ropes", "ring_stand"))
fa = (POST[FALL - 1] + POST[FALL]) / 2
F = polar(fa, 1.38)
shoot("dusus", (0.05, 0.10, DZ + 1.70), (2.85, -1.15, DZ + 0.98), 21, lambda: person("Prisoner_1", "Shove", .45, place(*polar(fa, 0.30)[:2], TOP, F), gloves="red")
      + person("Prisoner_2", "FallLoop", .4, place(F.x, F.y, TOP + 0.12, PC, 62), gloves="blue") + CROWD() + white() + notes([(*bowl[:2], bowl[2] + 0.12, 26, 0.12)]),
      ("ring_up", "ring_pushed", "ring_stand"))
shoot("raunt", *CAM, lambda: person("Dancer", "Dancer_Walk", .30, place(2.45, 0.05, TOP, (0.2, 1.4)), pose=carried, more=round_card("2"))
      + person("Prisoner_1", "Idle", .3, place(*polar(math.radians(48), 0.92)[:2], TOP, (0.6, 1.2)), gloves="red")
      + person("Prisoner_2", "Idle", .7, place(*polar(math.radians(262), 0.92)[:2], TOP, (0.6, 1.2)), gloves="blue") + dayi((4.22, 0.42, DZ), (1.6, 0.9))
      + CROWD() + white() + notes([(*bowl[:2], bowl[2] + 0.12, 26, 0.12)]), ("ring_up", "ring_ropes", "ring_stand"))
shoot("ust", (2.3, 0, 5.55), (2.3, 0, 0), 50, lambda: person("Prisoner_1", "Gym_PunchR", .29, place(P0.x, P0.y, TOP, P1), gloves="red")
      + person("Prisoner_2", "HitReact", .35, place(P1.x, P1.y, TOP, P0, 9), gloves="blue") + dayi((4.22, 0.42, DZ), (1.6, 0.9))
      + person("Dancer", "Dancer_Thanks", .15, place(4.75, 1.35, DZ, (2.5, 0))) + CROWD() + [lamp((2.3, 0, 5.5), (2.3, 0, 0), 160, 4.0)], ("ring_up", "ring_ropes", "ring_stand"),
      size=(1200, 1000), ortho=7.4)
shoot("dayi", *CAM, lambda: person("Prisoner_2", "HitReact", .35, place(P0.x, P0.y, TOP, P1, 9), gloves="blue")
      + person("Club_Dayi", "Gym_PunchR", .29, place(P1.x, P1.y, TOP, P0), gloves="red") + person("Dancer", "Dancer_Thanks", .15, place(4.4, 0.9, DZ, (2.2, 0.2)))
      + CROWD() + white() + notes([(*bowl[:2], bowl[2] + 0.12, 26, 0.12)]), ("ring_up", "ring_ropes", "ring_stand"))
print("[G363] done")
