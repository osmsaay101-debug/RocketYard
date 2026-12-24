"""G-100: the prisoners' clips of the club ship, on the 65-bone V3 skeleton with the arms of the G50 bodies and the hands of hand_g55.py.

Anim_Prisoner_V3_Sit_Sofa    4 s loop: leaning back on a sofa, hands on the thighs, breathing, a foot taps to the music (120 beats a minute)
Anim_Prisoner_V3_Sit_Bar     4 s loop: on a high bar stool, legs dangling, hands on the thighs, nodding along
Anim_Prisoner_V3_Drink       1.6 s, played on the upper body: the glass in the right hand goes from the chest to the mouth, two gulps, back
Anim_Prisoner_V3_Drink_Hold  2 s loop, only the right arm counts (from RightShoulder down, over any other clip): the glass held in front of the
                             belly, exactly as Drink begins and ends, with a trace of breath
Anim_Prisoner_V3_TossMoney   0.8 s, played on the upper body: the right hand flicks notes off the left palm, forward and up (they leave at 0.23 s)

Origin of the sitting clips: on the floor straight below the pelvis; the body faces Blender -Y (Unreal +X of the seat point), his left is +X.
Seat surface: sofa 42 cm (soft: he sinks in), stool 72 cm. The front edge of the sofa's seat may be at most 24 cm in front of the origin.
His legs are short (54 cm from the hip to the sole): on the sofa only the toes reach the floor, on the stool the feet hang free.
The glass: upright in the fist, its middle GRIP_UP above its bottom, its axis the hold axis of the Grip pose.

Run:     blender -b --factory-startup -P Tools/Blender/build_club_anims_g100.py [-- only=Sit_Sofa,Drink]
Preview: blender -b --factory-startup -P Tools/Blender/build_club_anims_g100.py -- out=<folder> [body=SK_Zargana.fbx] (reads the exported clips)
"""
import math
import os
import sys

import bpy
import numpy as np
from mathutils import Matrix, Vector

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import build_prisoner_v3_carry_shove as base  # noqa: E402
base.SK_FBX = os.path.join(base.ROOT, "SourceArt", "Art", "Characters", "G50", "SK_Prisoner_G50_1.fbx")  # his arms are longer than V3's
import build_reaction_anims as rx  # noqa: E402
import hand_g55 as H  # noqa: E402
import refresh_clips_g55 as R  # noqa: E402

O, TAU, CX, PRE = R.O, 2 * math.pi, .0325, base.PRE
rx.PREVIEW = None
bone, lean, reset, smooth = base.bone, base.lean, base.reset, rx.smooth
LOOP = 120                                                                                         # 4 s at 30 frames a second: 8 beats
SOFA, STOOL = .42, .72
GLASS_H, GLASS_R, GRIP_UP = .150, .037, .055
EYE = Vector((CX, -.170, 1.503))                                                                  # between Koca's eyes, on their front
MOUTH = Vector((CX, -.218, 1.328))                                                                 # between the lower lips of Koca (1.345) and Zargana (1.31)

# finger poses of the clips: (right, left, motion in degrees, its cycles)
R.CLIPS.update({
    "Sit_Sofa": ("flat*.45+relaxed", "flat*.45+relaxed", 2.5, 2),
    "Sit_Bar": ("flat*.35+relaxed", "flat*.45+relaxed", 2.5, 2),
    "Drink": ("grip", "relaxed", 1.0, 1),
    "Drink_Hold": ("grip", "relaxed", .6, 1),
    "TossMoney": ([(0, "pinch"), (.20, "pinch"), (.31, "open*.8+relaxed"), (.52, "open*.6+relaxed"), (.80, "pinch*.5+relaxed"), (1, "pinch*.7+relaxed")], "cup*.75+flat", 0, 1),
})


def put_hips(arm, x, y, z):
    """The pelvis joint at that place"""
    base.move_hips(arm, Vector((x, y, z)) - bone(arm, "Hips").head)


def unscaled(arm):
    return [R.unscaled(arm.matrix_world @ pb.matrix) for pb in arm.pose.bones]


def on_head(arm, p):
    pb = bone(arm, "Head")
    return pb.matrix @ pb.bone.matrix_local.inverted() @ p


def eye(arm):
    e = on_head(arm, EYE)
    return np.array([-e.y * 100, -e.x * 100, e.z * 100])                                           # Unreal cm from the origin


def hold(arm, side, at, axis, fingers, elbow):
    """The fist round something: at = its middle, axis = its up (towards the thumb), fingers = about where they point"""
    c, ax, _ = H.hold("grip")
    sd = SIDES[side]
    A, F = Vector(axis).normalized(), Vector(fingers)
    F = (F - A * F.dot(A)).normalized()
    a = Vector(ax)
    u = Vector((1, 0, 0))
    u = (u - a * u.dot(a)).normalized()
    local, world = Matrix((a, u, a.cross(u))).transposed(), Matrix((A, F, A.cross(F) * sd_sign(sd)))
    world.transpose()
    B = Matrix([[float(v) for v in r] for r in sd.B])
    D = world @ local.transposed() @ B.transposed()                                                # rest hand -> this hand, both in the world
    wrist = Vector(at) - D @ (B @ Vector(c * sd.k))
    pb = bone(arm, side + "Hand")
    rest = (bone(arm, side + "HandMiddle1").bone.head_local - pb.bone.head_local).normalized()
    base.solve_limb(arm, side + "Arm", side + "ForeArm", side + "Hand", wrist, Vector(elbow), base.FWD)
    base.pose_hand(arm, side, D @ rest, D @ Vector((0, 0, -1)))
    return (pb.head - wrist).length


def sd_sign(sd):
    """The local axes of the left hand are a mirrored set"""
    return 1.0 if np.linalg.det(sd.B) > 0 else -1.0


def keyed(keys, f):
    """keys: (frame, tuple of numbers); smooth in between"""
    i = max(j for j, k in enumerate(keys) if k[0] <= f)
    if i == len(keys) - 1:
        return np.array(keys[-1][1], float)
    (f0, a), (f1, b) = keys[i], keys[i + 1]
    return np.array(a, float) + (np.array(b, float) - np.array(a, float)) * smooth((f - f0) / (f1 - f0))


# ---- sitting
def tap(t, beats):
    """0..1: up before every beat, down on it"""
    x = (t * beats) % 1.0
    return smooth(min(max((x - .45) / .35, 0), 1)) * smooth(min(max((1.0 - x) / .16, 0), 1))


def thigh_hand(arm, side, k, along, out, up, b, turn, elbow=(1.0, .55, -.10)):
    """A hand flat on the thigh; along: 0 hip .. 1 knee"""
    hip, knee = bone(arm, side + "UpLeg").head, bone(arm, side + "Leg").head
    at = hip.lerp(knee, along) + Vector((k * out, 0, up + .002 * b))
    way = (knee - hip).normalized()
    rx.limb_arm(arm, side, at, (k * elbow[0], elbow[1], elbow[2]), Vector((-k * turn, 0, -.12)) + way, Vector((-k * .12, way.z * .9, -1.0)), 0.0)


def sofa_pose(arm, t):
    b = math.sin(TAU * 2 * t)                                                                      # two breaths
    nod = .5 - .5 * math.cos(TAU * 4 * t)
    reset(arm)
    lean(arm, "Hips", -12.0)
    put_hips(arm, 0, 0, SOFA + .160)
    lean(arm, "Spine", -3.0)
    lean(arm, "Spine2", -1.0 - 1.1 * b)
    lean(arm, "Head", 11.0 + .8 * b + 2.2 * nod, 5.0 * math.sin(TAU * t))
    foot = tap(t, 8)
    rx.limb_leg(arm, "Left", (.150, -.360, .176), (.10, -1, .8), (.16, -1, -.42))
    rx.limb_leg(arm, "Right", (-.165, -.368, .178 + .010 * foot), (-.10, -1, .8), (-.24, -1, -.42 + .62 * foot))
    for side, k in (("Left", 1.0), ("Right", -1.0)):
        thigh_hand(arm, side, k, .78, .030, .110, b, .22)


def bar_pose(arm, t):
    b = math.sin(TAU * 2 * t)
    nod = .5 - .5 * math.cos(TAU * 4 * t)
    reset(arm)
    lean(arm, "Hips", 3.0)
    put_hips(arm, 0, 0, STOOL + .225)
    lean(arm, "Spine", 6.0)
    lean(arm, "Spine2", 5.0 + 1.1 * b)
    lean(arm, "Head", -9.0 - .6 * b + 2.4 * nod, 6.0 * math.sin(TAU * t + .8))
    swing = math.sin(TAU * 2 * t)                                                                  # the feet hang and swing a little
    rx.limb_leg(arm, "Left", (.135, -.275 - .022 * swing, .545), (.10, -1, .5), (.10, -1, -.34))
    rx.limb_leg(arm, "Right", (-.135, -.275 + .022 * swing, .545), (-.10, -1, .5), (-.10, -1, -.34))
    thigh_hand(arm, "Left", 1.0, .90, .012, .110, b, .30)
    thigh_hand(arm, "Right", -1.0, .70, .022, .110, b, .45)


# ---- one-shots, upper body (his pelvis as it stands; the legs come from the clip below them)
DRINK, TOSS, HOLD = 48, 24, 60
READY = (.205, .285, 1.030)                                                                       # the fist with the glass between two sips: right of the middle, forward, up
# frame: how far the glass is on its way to the mouth, how far its top leans to him (degrees), head back, chest back
SIPS = [(0, (0, 2, 0, 0)), (11, (1, 16, 2, 1)), (15, (1, 38, 7, 2)), (20, (1, 56, 11, 3)), (30, (1, 68, 14, 4)), (35, (.93, 30, 5, 2)), (42, (.25, 6, -2, 0)), (48, (0, 2, 0, 0))]


def drink_pose(arm, f, breath=0.0):
    way, tip, back, chest = keyed(SIPS, f)
    gulp = sum(math.exp(-((f - c) / 1.7) ** 2) for c in (21.5, 27.5))                              # the head gives a little with every gulp
    reset(arm)
    lean(arm, "Spine", 1.0 - chest * .4)
    lean(arm, "Spine2", 1.0 - chest * .6, 3.0 * (1 - way))
    lean(arm, "Head", -back + 2.6 * gulp)
    q = math.radians(tip)
    axis = Vector((.10 * (1 - way), math.sin(q), math.cos(q))).normalized()                        # its top towards him (+Y is behind him)
    rim = Vector((0, -math.cos(q), math.sin(q))) * GLASS_R * .8                                    # from the edge at the lip to the middle of the rim
    ready, lip = Vector((CX - READY[0], -READY[1], READY[2] + .003 * breath)), on_head(arm, MOUTH) + rim - axis * (GLASS_H - GRIP_UP)
    at = ready.lerp(lip, way) + Vector((0, -.045, 0)) * 4 * way * (1 - way)                        # round the beard
    miss = hold(arm, "Right", at, axis, Vector((.75, -.55 + .35 * way, .10)), Vector((-.85, .30 - .35 * way, -.75 + .45 * way)))
    if miss > .004:
        print("[REACH] Drink frame %d: %.1f cm short" % (f, miss * 100))
    # the left hand rests at the belt; sitting, that is the lap
    rx.limb_arm(arm, "Left", (CX + .165, -.185, .775), (.9, .45, -.2), (-.55, -.80, -.25), (-.35, .55, -.75), 0.0)


def elbow_angle(arm):
    a, b, c = (bone(arm, "Right" + n).head for n in ("Arm", "ForeArm", "Hand"))
    return math.degrees((a - b).angle(c - b))


# frame: right wrist (sideways from the middle, forward, up), fingers, palm, elbow; body: lean, turn
FLICK = [(0, ((-.020, .285, 1.010), (.70, -.70, -.05), (.10, .10, -1), (-.9, .30, -.35), 3, 5)),
         (3, ((-.010, .235, 1.035), (.80, -.60, .05), (.20, .10, -1), (-1, .30, -.10), 0, 9)),
         (7, ((-.140, .430, 1.200), (.30, -.92, .30), (.62, -.10, -.70), (-.9, .30, -.45), 5, -5)),
         (10, ((-.205, .500, 1.330), (-.02, -.86, .55), (.66, -.45, .15), (-.9, .30, -.55), 7, -11)),
         (13, ((-.205, .490, 1.320), (-.05, -.88, .46), (.62, -.40, .20), (-.9, .30, -.55), 6, -10)),
         (24, ((-.055, .290, 1.030), (.62, -.76, -.05), (.12, .10, -1), (-.9, .30, -.35), 2, 3))]


def toss_pose(arm, f):
    v = keyed([(k, sum((list(p) if isinstance(p, tuple) else [p] for p in q), [])) for k, q in FLICK], f)
    w, fingers, palm, elbow, bow, turn = v[:3], v[3:6], v[6:9], v[9:12], v[12], v[13]
    reset(arm)
    lean(arm, "Spine", bow * .5, turn * .4)
    lean(arm, "Spine2", bow * .5, turn * .6)
    lean(arm, "Head", -bow * .8 - 3.0, -turn * .8)
    # the left palm offers the wad of notes and gives a little as each one leaves
    dip = math.exp(-((f - 6) / 2.5) ** 2)
    rx.limb_arm(arm, "Left", (CX + .175, -.300, .940 - .014 * dip), (.85, .35, -.6), (-.72, -.68, .10), (-.05, .05, 1.0), 0.0)
    rx.limb_arm(arm, "Right", (CX + w[0], -w[1], w[2]), tuple(elbow), tuple(fingers), tuple(palm), 0.0)


CLIPS = {"Sit_Sofa": (LOOP, lambda a, f: sofa_pose(a, f % LOOP / LOOP)), "Sit_Bar": (LOOP, lambda a, f: bar_pose(a, f % LOOP / LOOP)), "Drink": (DRINK, drink_pose),
         "Drink_Hold": (HOLD, lambda a, f: drink_pose(a, 0, math.sin(TAU * f / HOLD))), "TossMoney": (TOSS, toss_pose)}


def build():
    global SIDES
    rig = R.Rig()
    arm = rig.arm
    SIDES = {"Left" if s.s > 0 else "Right": s for s in rig.sides}
    for name in O["only"].split(",") if "only" in O else CLIPS:
        last, pose = CLIPS[name]
        arm.animation_data_clear()
        G, eyes = [], []
        for f in range(last + 1):
            pose(arm, f)
            bpy.context.view_layer.update()
            G.append(unscaled(arm))
            eyes.append(eye(arm))
            if name == "Drink_Hold" and f == 0:
                print("[HOLD] elbow %.0f degrees" % elbow_angle(arm))
        eyes = np.array(eyes)
        h = bone(arm, "Hips").head
        if name.startswith("Sit"):
            print("[EYE] %s: mean %s min %s max %s (Unreal cm: forward, right, up from the origin)" % (name, eyes.mean(0).round(1), eyes.min(0).round(1), eyes.max(0).round(1)))
            print("[PELVIS] %s: forward %.1f right %.1f up %.1f" % (name, -h.y * 100, -h.x * 100, h.z * 100))
            for n in ("LeftUpLeg", "LeftLeg", "LeftFoot", "LeftToeBase", "RightHand"):
                p = bone(arm, n).head
                print("[JOINT] %s %s: forward %.1f right %.1f up %.1f" % (name, n, -p.y * 100, -p.x * 100, p.z * 100))
        G = np.array(G)
        rig.fingers(G, name)
        rig.write(G, "Anim_Prisoner_V3_" + name)
        print("[CLIP] %s %.2f s, ends meet within %.3f cm" % (name, last / 30, np.abs(G[0, :, :3, 3] - G[-1, :, :3, 3]).max() * 100))


# ---- preview: the exported clips on a body of the game, skinned as the engine does it
def preview(out):
    ART = os.path.join(base.ROOT, "SourceArt", "Art", "Characters")
    body = O.get("body", "SK_Prisoner_G50_1.fbx")
    bpy.ops.wm.read_factory_settings(use_empty=True)
    sc = bpy.context.scene

    def fbx(path):
        old = set(bpy.data.objects)
        bpy.ops.import_scene.fbx(filepath=path)
        return [o for o in bpy.data.objects if o not in old]
    new = fbx(os.path.join(ART, "G50", body))
    arm = next(o for o in new if o.type == "ARMATURE")
    ob = max((o for o in new if o.type == "MESH"), key=lambda o: len(o.data.vertices))
    names = [b.name for b in arm.data.bones]
    inv = {b.name: np.linalg.inv(R.unscaled(arm.matrix_world @ b.matrix_local)) for b in arm.data.bones}
    up = {b.name: b.parent.name if b.parent else None for b in arm.data.bones}
    me = ob.data
    co = np.empty(len(me.vertices) * 3, np.float32)
    me.vertices.foreach_get("co", co)
    co = np.c_[co.reshape(-1, 3), np.ones(len(me.vertices))] @ np.array(ob.matrix_world).T
    W = np.zeros((len(co), len(names)), np.float32)
    gi = {g.index: names.index(g.name) for g in ob.vertex_groups if g.name in names}
    for v in me.vertices:
        for g in v.groups:
            if g.group in gi:
                W[v.index, gi[g.group]] = g.weight
    W /= np.maximum(W.sum(1, keepdims=True), 1e-6)
    owner = np.array(names)[W.argmax(1)]
    ob.modifiers.clear()
    ob.vertex_groups.clear()
    ob.parent, ob.matrix_world = None, Matrix()
    mat = bpy.data.materials.new("m")
    mat.use_nodes = True
    t = mat.node_tree.nodes.new("ShaderNodeTexImage")
    t.image = bpy.data.images.load(os.path.join(ART, "G50", "Textures", "T_%s_BC.png" % body[3:-4]))
    mat.node_tree.nodes.active = t
    me.materials.clear()
    me.materials.append(mat)
    ob.hide_render = True
    plain = {}

    def paint(c):
        if c not in plain:
            m = plain[c] = bpy.data.materials.new("c")
            m.use_nodes = True
            im = bpy.data.images.new("c", 4, 4)
            im.pixels = list(c + (1,)) * 16
            n = m.node_tree.nodes.new("ShaderNodeTexImage")
            n.image = im
            m.node_tree.nodes.active = n
        return plain[c]

    def clip(name):
        new = fbx(os.path.join(ART, "Rigged", "Anim_Prisoner_V3_%s.fbx" % name))
        a = next(o for o in new if o.type == "ARMATURE")
        f0, f1 = a.animation_data.action.frame_range
        frames = []
        for f in range(int(f0), int(f1) + 1):
            sc.frame_set(f)
            frames.append({b: R.unscaled(a.matrix_world @ a.pose.bones[b].matrix) for b in names if b in a.pose.bones})
        for o in new:
            bpy.data.objects.remove(o)
        return frames

    def fit(G, top=None, root="Spine"):
        """The body's own bone lengths; from that bone on another clip, as the upper body slot (Spine) or the glass' arm (RightShoulder) plays it"""
        out_ = {}
        for b in names:
            p = up[b]
            src = G
            if top and (b == PRE + root or (p and p in fit.upper)):
                src = top
                fit.upper.add(b)
            if b not in src:
                continue
            if p not in out_:
                out_[b] = src[b]
                continue
            loc = np.linalg.inv(src[p]) @ src[b]
            if "ForeArm" in b or "Hand" in b:
                loc[:3, 3] = (inv[p] @ np.linalg.inv(inv[b]))[:3, 3]
            out_[b] = out_[p] @ loc
        return out_

    def skin(P):
        M = np.stack([P[b] @ inv[b] if b in P else np.eye(4) for b in names])
        return np.einsum("vb,bij,vj->vi", W, M, co)[:, :3].astype(np.float32)

    def show(V, at):
        m = me.copy()
        m.vertices.foreach_set("co", (V + np.array(at, np.float32)).astype(np.float32).ravel())
        m.update()
        o = bpy.data.objects.new("c", m)
        sc.collection.objects.link(o)
        o.hide_render = False

    def solid(kind, at, size, color, turn=None):
        if kind == "box":
            bpy.ops.mesh.primitive_cube_add(size=1)
        else:
            bpy.ops.mesh.primitive_cylinder_add(radius=.5, depth=1, vertices=28)
        o = bpy.context.object
        o.data.uv_layers.new() if not o.data.uv_layers else None
        o.data.materials.append(paint(color))
        o.matrix_world = Matrix.Translation(at) @ (turn if turn else Matrix()) @ Matrix.Diagonal((*size, 1))

    c, ax, _ = H.hold("grip")
    J = {b.name[len(PRE):]: np.array((arm.matrix_world @ b.head_local), np.float64) - np.array([CX, 0, 0]) for b in arm.data.bones}
    right = next(s for s in H.sides(J) if s.s < 0)

    def glass_in(P):
        """Where the glass hangs: bottom, axis"""
        D = P[PRE + "RightHand"] @ inv[PRE + "RightHand"]
        mid = (D @ np.append(right.world(c) + np.array([CX, 0, 0]), 1))[:3]
        a = D[:3, :3] @ (right.B @ ax)
        return mid - a * GRIP_UP, a

    def furnish(kind, x):
        z, red = -.0, (.45, .08, .12)
        if kind == "sofa":                                                                         # the sizes of ship_kit's sofa and booth between them
            solid("box", (x, .05, .31 + z), (.80, .56, .24), red)
            solid("box", (x, .43, .62 + z), (.80, .20, .62), (.55, .10, .16), Matrix.Rotation(-.14, 4, "X"))
        elif kind == "stool":
            solid("tube", (x, 0, .745), (.37, .37, .05), red)
            solid("tube", (x, 0, .36), (.05, .05, .72), (.6, .6, .65))
            solid("tube", (x, 0, .01), (.34, .34, .02), (.6, .6, .65))
            solid("tube", (x, 0, .252), (.27, .27, .015), (.6, .6, .65))
        solid("box", (x, 0, -.01), (1.0, 1.2, .02), (.25, .22, .2))
    have = {n: clip(n) for n in CLIPS}
    have.update({n: clip(n) for n in ("Idle", "Walk", "Run", "Crouch_Idle", "Crouch_Walk")})
    yaw = Matrix.Rotation(math.radians(-38), 4, "Z")
    cam = bpy.data.objects.new("cam", bpy.data.cameras.new("cam"))
    sc.collection.objects.link(cam)
    sc.camera, cam.data.type, cam.data.clip_end = cam, "ORTHO", 500
    sc.render.engine = "BLENDER_WORKBENCH"
    s = sc.display.shading
    s.light, s.color_type, s.show_cavity, s.cavity_type = "STUDIO", "TEXTURE", True, "BOTH"
    sc.view_settings.view_transform = "Standard"

    def shoot(file, items, views=((-3, -.35, .35), (-1.5, -2.6, .7)), px=300, tall=1.85, wide=1.25, look=.88):
        """items: (posed bones, furniture, glass?); one column each, one row per camera"""
        keep, rows = set(sc.objects), []
        for i, (P, kind, glass) in enumerate(items):
            x = i * 40.0
            show(skin(P) - np.array([0, 0, 0], np.float32), (x, 0, 0))
            furnish(kind, x)
            if glass:
                b0, a = glass_in(P)
                q = Vector((0, 0, 1)).rotation_difference(Vector(a)).to_matrix().to_4x4()
                m = Vector(b0 + a * GLASS_H / 2)
                solid("tube", (m.x + x, m.y, m.z), (GLASS_R * 2, GLASS_R * 2, GLASS_H), (.95, .75, .15), q)
        sc.render.resolution_x, sc.render.resolution_y = int(px * wide), int(px * tall)
        cam.data.ortho_scale = max(wide, tall)
        for d in views:
            row = []
            for i in range(len(items)):
                d_ = Vector(d) * 4
                cam.location = Vector((i * 40.0, -.12, look)) + d_
                cam.rotation_euler = (-d_).to_track_quat("-Z", "Y").to_euler()
                sc.render.filepath = os.path.join(out, "_tile.png")
                bpy.ops.render.render(write_still=True)
                im = bpy.data.images.load(sc.render.filepath, check_existing=False)
                row.append(np.array(im.pixels[:], np.float32).reshape(im.size[1], im.size[0], 4))
                bpy.data.images.remove(im)
            rows.append(np.concatenate(row, 1))
        a = np.concatenate(rows[::-1], 0)
        a[..., :3] = a[..., :3] * a[..., 3:] + .30 * (1 - a[..., 3:])
        a[..., 3] = 1
        im = bpy.data.images.new("o", a.shape[1], a.shape[0])
        im.pixels = a.ravel()
        im.filepath_raw, im.file_format = os.path.join(out, file), "PNG"
        im.save()
        for o in list(sc.objects):
            if o not in keep:
                bpy.data.objects.remove(o)
        print("[SHEET]", file)

    def pose(low, f, top=None, g=0, root="Spine"):
        fit.upper = set()
        return fit(have[low][f % len(have[low])], have[top][g] if top else None, root)

    # the arm with the glass over whatever the rest of him does: how deep do the forearm, the fist and the glass get into him?
    from mathutils.bvhtree import BVHTree
    side = np.array([PRE + "Right" + k in n for n in owner for k in ("Shoulder",)]) | np.array(["RightArm" in n or "RightForeArm" in n or "RightHand" in n for n in owner])
    hand = np.array(["RightForeArm" in n or "RightHand" in n for n in owner])
    me.calc_loop_triangles()
    tris = np.array([t_.vertices[:] for t_ in me.loop_triangles])
    tris = tris[~side[tris].any(1)]

    def inside(pts, T):
        """How often the body's surface goes round each point (1 = in it, 0 = outside)"""
        out_ = np.zeros(len(pts))
        for i, p in enumerate(pts):
            q = T - p
            l = np.linalg.norm(q, axis=2)
            num = np.einsum("ij,ij->i", q[:, 0], np.cross(q[:, 1], q[:, 2]))
            den = l.prod(1) + (q[:, 0] * q[:, 1]).sum(1) * l[:, 2] + (q[:, 1] * q[:, 2]).sum(1) * l[:, 0] + (q[:, 2] * q[:, 0]).sum(1) * l[:, 1]
            out_[i] = np.arctan2(num, den).sum() / TAU
        return np.abs(out_)
    for low in ("Idle", "Walk", "Run", "Crouch_Idle", "Crouch_Walk", "Sit_Sofa", "Sit_Bar"):
        near, deep, lean_ = {"arm": 9, "glass": 9}, {"arm": 0, "glass": 0}, []
        n = len(have[low])
        for f in np.linspace(0, n - 1, 5).astype(int):
            P = pose(low, f, "Drink_Hold", f % HOLD, "RightShoulder")
            V = skin(P)
            T = V[tris].astype(np.float64)
            tree = BVHTree.FromPolygons([Vector(v) for v in V], [tuple(int(i) for i in t_) for t_ in tris])
            b0, a = glass_in(P)
            u = np.cross(a, (1, 0, 0))
            u /= np.linalg.norm(u)
            w = np.cross(a, u)
            glass = np.array([b0 + a * GLASS_H * h + GLASS_R * (math.cos(q) * u + math.sin(q) * w) for h in (0, .5, 1) for q in np.linspace(0, TAU, 12, False)])
            lean_.append((math.degrees(math.atan2(-a[1], a[2])), math.degrees(math.atan2(-a[0], a[2]))))
            for what, pts in (("arm", V[hand][::16]), ("glass", glass)):
                dist = np.array([tree.find_nearest(Vector(v))[3] for v in pts])
                near[what] = min(near[what], dist.min())
                close = np.argsort(dist)[:50]
                into = inside(pts[close], T) > .5
                deep[what] = max(deep[what], dist[close][into].max() if into.any() else 0)
        lean_ = np.array(lean_)
        h = P[PRE + "RightHand"][:3, 3]
        print("[GAP] %-11s nearest: arm %.1f, glass %.1f cm; inside the body: arm %.1f, glass %.1f cm deep | glass leans forward %.0f..%.0f, right %.0f..%.0f degrees | wrist %.0f forward, %.0f right, %.0f up" % (
            low, near["arm"] * 100, near["glass"] * 100, deep["arm"] * 100, deep["glass"] * 100, lean_[:, 0].min(), lean_[:, 0].max(), lean_[:, 1].min(), lean_[:, 1].max(), -h[1] * 100, -h[0] * 100, h[2] * 100))
    d = [0, 10, 15, 21, 28, 36]
    m = [0, 3, 7, 10, 14, 24]
    shoot("hold.png", [(pose(low, f, "Drink_Hold", f % HOLD, "RightShoulder"), kind, True) for low, f, kind in (("Idle", 0, ""), ("Walk", 0, ""), ("Walk", 14, ""), ("Run", 6, ""), ("Crouch_Walk", 0, ""), ("Sit_Sofa", 10, "sofa"), ("Sit_Bar", 10, "stool"))],
          views=((-3, -.35, .35), (-1.2, -2.8, .5)))
    if "hold" in O:
        return
    shoot("sit.png", [(pose("Sit_Sofa", f), "sofa", False) for f in (0, 8, 45)] + [(pose("Sit_Bar", f), "stool", False) for f in (0, 15, 45)])
    shoot("drink_stand.png", [(pose("Idle", 0, "Drink", f), "", True) for f in d])
    shoot("drink_sofa.png", [(pose("Sit_Sofa", f, "Drink", f), "sofa", True) for f in d[:4]] + [(pose("Sit_Bar", f, "Drink", f), "stool", True) for f in (0, 21)])
    shoot("toss.png", [(pose("Idle", 0, "TossMoney", f), "", False) for f in m] + [(pose("Sit_Sofa", f, "TossMoney", f), "sofa", False) for f in (0, 10)])
    shoot("face.png", [(pose("Idle", 0, "Drink", f), "", True) for f in (0, 11, 15, 21, 28)], views=((-3, -.5, .1), (-.3, -3, .15)), px=640, tall=.72, wide=.72, look=1.28)
    os.remove(os.path.join(out, "_tile.png"))


if __name__ == "__main__":
    if "out" in O:
        preview(os.path.abspath(O["out"]))
    else:
        build()
