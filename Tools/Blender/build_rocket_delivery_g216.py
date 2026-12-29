"""
G-216: how the rocket's parts come and where they are fitted from. Everything stands in rocket space (docs/tasarim/roket_teslimat_g216.md):

  floors     SM_RocketSilo_Floor (what is left of the workshop: slabs and yellow edges), SM_RocketScrap_Floor2 (the floor without its ladder)
  scaffold   SM_RocketScaffold and SM_RocketFlap_1..3; one set of textures (T_RocketScaffold) of boards, poles, tubes ... used again and again
  cargo      SM_RocketCargo_01..12, the parts as one prisoner carries them (T_RocketCargo)
  heli       SM_DropHeli_Body, _Rotor, _Tail (T_DropHeli)
  drop       SM_RocketDrop_Pallet, _Net, _Chute, _ChuteDown, _Flare (T_RocketDrop)
  bars       G-270: only RocketScaffold_bars.json, where the scaffold's bars are, for the collision (scaffold writes it too)

  blender -b --factory-startup -P build_rocket_delivery_g216.py -- <one of these words> [q=0.25] [pics=<folder>] [work=<folder>]

Metres; Unreal gets (x, -y, z). The scaffold is written in Unreal's axes and turned over by write().
"""
import json
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import build_rocket_detail_g173 as d173  # noqa: E402
from build_rocket_detail_g173 import PI, RUST, STEEL, TAU, UP, Detail, Matrix, Part, Vector, axes, bmesh, bpy, kit, math, noise, random, road, style  # noqa: E402
import rocket_kit_g53 as rk  # noqa: E402
from build_dorm_kitchen_g27 import overlay  # noqa: E402

WORDS = [x for x in (sys.argv[sys.argv.index("--") + 1:] if "--" in sys.argv else []) if "=" not in x]
ARG, Q = d173.ARG, float(d173.ARG.get("q", 1))
ART = os.path.join(kit.ROOT, "SourceArt", "Art")
WORK = ARG.get("work", os.path.join(kit.ROOT, "Saved", "RocketG216"))
PICS = ARG.get("pics", WORK)
road.OUT = os.path.join(ART, "Rocket", "Delivery")
kit.TEX = road.TEX = os.path.join(road.OUT, "Textures")
road.WORK = kit.OUT = WORK
kit.PREVIEW = PICS
for d_ in (WORK, PICS, kit.TEX):
    os.makedirs(d_, exist_ok=True)
GLOW = "M_Dorm_LampGlow"
T, R = Matrix.Translation, Matrix.Rotation
rk._YOUNG += ("dv_canvas", "dv_greencloth", "dv_blue", "dv_rope", "dv_copper", "dv_screen", "board_green")      # cloth and rope do not rust

style("dv_canvas", like="cloth_canvas", a="#8C8264", b="#6A6249", under="#AFA585", bump=0.45)
style("board_green", like="plastic_red", a="#2F6A41", b="#255536", dust=0.3, grime=0.5)
style("dv_greencloth", like="cloth_canvas", a="#5F6B4B", b="#475138", under="#83906C", bump=0.45)
style("dv_blue", like="cloth_canvas", a="#4F6A7E", b="#3B5161", under="#7C95A6", bump=0.45)
style("dv_rope", like="rope", a="#B39A6B", b="#8A744B", under="#D1BC90", bump=0.5)
style("dv_drum", like="paint_blue", a="#2F6690", b="#234E70", under="#7C776F", wear=0.8, rust=0.5, rough=0.6)
style("dv_red", like="paint_red", a="#A8382A", b="#83291F", under="#77685C", wear=0.8, rust=0.48, rough=0.6)
style("dv_yellow", like="paint_yellow", a="#D0A02F", b="#A67E22", under="#776A54", wear=0.8, rust=0.45, rough=0.6)
style("dv_white", like="paint_white", a="#CFC9B8", b="#ABA491", under="#77695B", wear=0.8, rust=0.45, rough=0.6)
style("dv_green_p", like="paint_green", a="#5E7F5C", b="#466146", under="#77706A", wear=0.8, rust=0.45, rough=0.6)
style("dv_copper", like="steel", a="#B0683F", b="#7F4A2E", under="#E0A07A", rust=0.05, rough=0.38, streaks=0.4, metal=0.85)
style("dv_heli", like="paint_green", a="#5A6A4C", b="#44513A", under="#807A6E", wear=0.85, rust=0.55, rough=0.62)
style("dv_screen", kind="plain", a="#23332D", b="#18231F", under="#3E554B", wear=0.2, rough=0.12, bump=0.0, grime=0.6)


# ---- helpers ------------------------------------------------------------------------------------------------------------------
def mesh_out(name, bm, mats, folder=None):
    me = bpy.data.meshes.new(name)
    bm.to_mesh(me)
    bm.free()
    for m in mats:
        me.materials.append(m)
    ob = bpy.data.objects.new(name, me)
    bpy.context.scene.collection.objects.link(ob)
    bpy.ops.object.select_all(action="DESELECT")
    ob.select_set(True)
    bpy.context.view_layer.objects.active = ob
    bpy.ops.export_scene.fbx(filepath=os.path.join(folder or road.OUT, name + ".fbx"), use_selection=True, apply_scale_options="FBX_SCALE_UNITS", axis_forward="X",
                             axis_up="Z", mesh_smooth_type="FACE", use_mesh_modifiers=True, add_leaf_bones=False, bake_anim=False)
    lo, hi = ([f(v.co[i] for v in me.vertices) * 100 for i in range(3)] for f in (min, max))
    print("[G216] %s: %d tris, slots %s, Unreal cm x %.1f..%.1f y %.1f..%.1f z %.1f..%.1f" % (
        name, sum(len(p.vertices) - 2 for p in me.polygons), [m.name for m in me.materials], lo[0], hi[0], -hi[1], -lo[1], lo[2], hi[2]))
    ob.hide_render = True
    return ob


def write(s, name, items, glow=()):
    """items: (piece, Matrix or a function of the point), into Unreal's axes. The same piece may be used many times."""
    bm = bmesh.new()
    uv, suv = bm.loops.layers.uv.new("UVMap"), s.src.loops.layers.uv.active
    count = {}
    for slot, its in ((0, items), (1, glow)):
        for tag, how in its:
            a, b, off = s.tags[tag]
            new, mx = {}, isinstance(how, Matrix)
            flip = how.determinant() > 0 if mx else True
            for f in s.src.faces[a:b]:
                for v in f.verts:
                    if v not in new:
                        p = how @ (v.co - off) if mx else how(v.co - off)
                        new[v] = bm.verts.new((p[0], -p[1], p[2]))
                g = bm.faces.new([new[v] for v in f.verts])
                for l0, l1 in zip(f.loops, g.loops):
                    l1[uv].uv = l0[suv].uv
                g.smooth, g.material_index = f.smooth, slot
                if flip:
                    g.normal_flip()
                count[tag] = count.get(tag, 0) + len(f.verts) - 2
    print("[G216] triangles by piece:", dict(sorted(count.items(), key=lambda k: -k[1])[:24]))
    return mesh_out(name, bm, [s.mat] + ([road._flat(GLOW)] if glow else []))


def picture(name, obs, eye, to, fov=50, size=(1000, 750), sun=2.2, extra=()):
    """eye and to in Unreal metres"""
    sc = bpy.context.scene
    for o in bpy.data.objects:
        if o.type == "MESH":
            o.hide_render = o not in obs and o not in extra
    if "sun" not in bpy.data.objects:
        for n, rot, e in (("sun", (0.7, 0.25, 0.7), sun), ("fill", (0.9, -0.2, -2.2), sun * 0.35)):
            l = bpy.data.objects.new(n, bpy.data.lights.new(n, "SUN"))
            l.data.energy, l.data.angle, l.rotation_euler = e, 0.1, rot
            sc.collection.objects.link(l)
        sc.world = sc.world or bpy.data.worlds.new("w")
        sc.world.use_nodes = True
        nt = sc.world.node_tree
        bg = next((x for x in nt.nodes if x.type == "BACKGROUND"), None)
        if not bg:
            bg = nt.nodes.new("ShaderNodeBackground")
            nt.links.new(bg.outputs[0], nt.nodes.new("ShaderNodeOutputWorld").inputs[0])
        bg.inputs[0].default_value, bg.inputs[1].default_value = (0.50, 0.55, 0.62, 1), 0.75
        cam = bpy.data.objects.new("cam", bpy.data.cameras.new("cam"))
        sc.collection.objects.link(cam)
        sc.camera = cam
    e, t = Vector((eye[0], -eye[1], eye[2])), Vector((to[0], -to[1], to[2]))
    sc.camera.location, sc.camera.rotation_euler, sc.camera.data.angle, sc.camera.data.clip_start = e, (t - e).to_track_quat("-Z", "Y").to_euler(), math.radians(fov), 0.05
    sc.render.engine = "CYCLES"
    kit._gpu(sc)
    sc.cycles.samples, sc.cycles.use_denoising = 24, True
    sc.render.resolution_x, sc.render.resolution_y, sc.render.resolution_percentage = size[0], size[1], 100
    sc.render.image_settings.file_format = "PNG"
    sc.render.filepath = os.path.join(PICS, name + ".png")
    bpy.ops.render.render(write_still=True)
    print("[G216] picture", sc.render.filepath)


def see(s):
    """The baked set on the finished meshes: s.mat is the preview material of the kit"""
    n = next(x for x in s.mat.node_tree.nodes if x.type == "BSDF_PRINCIPLED")
    n.inputs["Specular IOR Level"].default_value = 0.4
    return s


# ---- 1, 2: what stays of two old meshes ----------------------------------------------------------------------------------------
def floors():
    def islands(bm):
        seen = set()
        for f0 in bm.faces:
            if f0 in seen:
                continue
            todo, out = [f0], []
            seen.add(f0)
            while todo:
                f = todo.pop()
                out.append(f)
                for e in f.edges:
                    for g in e.link_faces:
                        if g not in seen:
                            seen.add(g)
                            todo.append(g)
            co = [v.co for f in out for v in f.verts]
            yield out, [min(c[i] for c in co) for i in range(3)], [max(c[i] for c in co) for i in range(3)]

    # the mesh of G-37 (its slabs were made there), not the older one in SourceArt/Art/RocketSilo
    for src, folder, name, keep in (
            ("MainIsland/Mine/SM_RocketMineSilo_Workshop.fbx", "RocketSilo", "SM_RocketSilo_Floor",
             lambda lo, hi: hi[2] < 0.06 and lo[2] < -0.02 and hi[0] - lo[0] > 0.35 and hi[1] - lo[1] > 0.35 and max(abs(lo[0] + 0.13), abs(hi[0] + 0.13), abs(lo[1] - 0.75), abs(hi[1] - 0.75)) < 4.5),
            ("Rocket/Scrap/SM_RocketScrap_Floor.fbx", "Rocket/Scrap", "SM_RocketScrap_Floor2", lambda lo, hi: lo[1] > -1.86)):
        bpy.ops.wm.read_factory_settings(use_empty=True)
        bpy.ops.import_scene.fbx(filepath=os.path.join(ART, *src.split("/")))
        ob = next(o for o in bpy.data.objects if o.type == "MESH" and not o.name.startswith("UCX"))
        bm = bmesh.new()
        bm.from_mesh(ob.data)
        n, out = 0, []
        for fs, lo, hi in islands(bm):
            if keep(lo, hi):
                n += 1
            else:
                out += fs
        bmesh.ops.delete(bm, geom=out, context="FACES")
        bm.to_mesh(ob.data)
        bm.free()
        used = sorted({p.material_index for p in ob.data.polygons})
        assert used == [0]
        while len(ob.data.materials) > 1:
            ob.data.materials.pop(index=len(ob.data.materials) - 1)
        ob.name = ob.data.name = name
        for o in bpy.data.objects:
            if o.name.startswith("UCX"):
                o.name = "UCX_%s_%s" % (name, o.name[-2:])
            o.select_set(o.type == "MESH")
        bpy.context.view_layer.objects.active = ob
        bpy.ops.export_scene.fbx(filepath=os.path.join(ART, *folder.split("/"), name + ".fbx"), use_selection=True, apply_scale_options="FBX_SCALE_UNITS", axis_forward="X",
                                 axis_up="Z", mesh_smooth_type="FACE", use_mesh_modifiers=True, add_leaf_bones=False, bake_anim=False)
        print("[G216] %s: %d islands kept, %d faces gone, %d tris, material %s, objects %s" % (
            name, n, len(out), sum(len(p.vertices) - 2 for p in ob.data.polygons), [m.name for m in ob.data.materials], [o.name for o in bpy.data.objects]))


# ---- 3, 4: the scaffold, from a box of pieces ----------------------------------------------------------------------------------
LEN = {}
DECKS = (2.05, 4.40, 6.75)
IN, OUTER, TAN = 3.35, 4.55, math.tan(PI / 8)
FLOOR = -0.65
# G-282: a service tower at the stairs' side (+X), a bay less on every deck; the rocket's left, its back and its nose stand free
BAYS = ((0, 1, 2), (0, 1), (0,))                                                   # bay k looks along 45k degrees: 0 the stairs, 2 the door
FLAPS = ((1.17, 1.50, 0, 2), (1.10, 1.50, 1, 1), (1.85, 1.30, 2, 0))                 # length, width, deck, bay


def board(s, tag, L, w, t, mat, nails=(), cuts=2, low=0.35, dens=1.0, rag=0.006):
    """A board along x, its top at z 0"""
    s.begin(tag)
    LEN[tag] = L
    s.density = dens
    b, sd, t_ = 0.006, s.u(0, 99), bmesh.new()
    rings = []
    for i in range(cuts + 2):
        f = i / (cuts + 1)
        x, dy, dz = (f - 0.5) * L, rag * noise.noise((sd, f * 3, 0)) * 1.6, 0.004 * noise.noise((sd, f * 2.5, 5))
        y0, y1 = -w / 2 + rag * noise.noise((sd, f * 4, 9)) + dy, w / 2 + rag * noise.noise((sd, f * 4, 14)) + dy
        e = (0.010 * noise.noise((sd, 3, i)), 0.012 * noise.noise((sd, 8, i))) if i in (0, cuts + 1) else (0, 0)
        rings.append([t_.verts.new(p) for p in ((x + e[0], y0, -t + dz), (x + e[1], y1, -t + dz), (x + e[1], y1, -b + dz), (x + e[1], y1 - b, dz), (x + e[0], y0 + b, dz), (x + e[0], y0, -b + dz))])
    for A, B in zip(rings, rings[1:]):
        for k in range(6):
            t_.faces.new((A[k], B[k], B[(k + 1) % 6], A[(k + 1) % 6]))
    t_.faces.new(rings[0])
    t_.faces.new(rings[-1][::-1])
    n0 = len(s.bm.faces)
    s.add(t_, mat, pc=lambda v: (v.co.x, v.co.y, v.co.z))
    s.bm.faces.ensure_lookup_table()
    for f in s.bm.faces[n0:]:
        f.normal_update()
        if f.normal.z < -0.7:
            f[s.td] = low * dens
        elif abs(f.normal.z) < 0.4:
            f[s.td] = 0.6 * dens
    for x in nails:
        for y in (-0.28, 0.28):
            head(s, (x + s.u(-0.012, 0.012), y * w + s.u(-0.008, 0.008), 0.0015), 0.0105)


def head(s, loc, r, mat=RUST):
    """A nail for the boards that are there by the hundred: four triangles"""
    t = bmesh.new()
    lo, top = [t.verts.new((r * math.cos(k * TAU / 4 + 0.4), r * math.sin(k * TAU / 4 + 0.4), -0.002)) for k in range(4)], t.verts.new((0, 0, r * 0.45))
    for k in range(4):
        t.faces.new((lo[k], lo[(k + 1) % 4], top)).smooth = True
    s.add(t, mat, loc)


def slat(s, tag, L, w, t, mat):
    """A plain board nobody looks at closely"""
    s.begin(tag)
    LEN[tag] = L
    s.box((L, w, t), (0, 0, -t / 2), mat, bevel=0)


def bar(s, tag, L, r, mat, segs=8, r1=None, wob=0.0, n=1):
    """A pole or tube along x"""
    s.begin(tag)
    LEN[tag] = L
    if wob:
        s.limb((-L / 2, 0, 0), (L / 2, 0, 0), r, r1 or r, mat, wob=wob, n=n, segs=segs)
    else:
        s.tube([(-L / 2, 0, 0), (L / 2, 0, 0)], r, mat, segs=segs)


def pieces(s):
    P = ("wood_grey", "wood_weathered", "wood_dark", "wood_grey", "wood_weathered", "wood_pale", "wood_grey", "wood_dark", "wood_weathered")
    for i, m in enumerate(P):
        board(s, "long%d" % i, 3.3, 0.192, 0.045, m, nails=(-1.58, 1.58), cuts=1)
    for i, m in enumerate(("wood_weathered", "wood_dark", "wood_grey", "wood_pale", "wood_grey")):
        board(s, "short%d" % i, 1.6, 0.192, 0.045, m, nails=(-0.72, 0.72), cuts=1)
    for i, m in enumerate(("wood_weathered", "wood_grey", "wood_dark", "wood_weathered")):
        board(s, "step%d" % i, 0.96, 0.25, 0.042, m, nails=(-0.44, 0.44), cuts=0)
        s.density = 0.7
        s.box((0.96, 0.028, 0.006), (0, -0.112, 0.002), "tin_dead", bevel=0)          # a strip of iron on the edge that is trodden on
    s.density = 0.7
    for tag, L, w, t, m in (("toe", 3.3, 0.14, 0.022, "wood_dark"), ("toe2", 1.6, 0.15, 0.024, "wood_grey"), ("string", 2.2, 0.21, 0.042, "wood_dark"), ("joist", 1.3, 0.07, 0.10, "wood_dark")):
        slat(s, tag, L, w, t, m)
    s.density = 0.8
    bar(s, "poleA", 2.5, 0.056, "wood_weathered", 7, 0.050, 0.014, 3)
    bar(s, "poleB", 2.5, 0.052, "wood_grey", 7, 0.057, 0.018, 3)
    bar(s, "railA", 2.8, 0.032, "wood_weathered", 6, 0.028, 0.010, 2)
    bar(s, "railB", 2.8, 0.029, "wood_dark", 6, 0.033, 0.010, 2)
    bar(s, "ptube", 2.5, 0.042, "primer_old", 8)
    bar(s, "ptube2", 2.5, 0.042, "tin_old", 8)
    bar(s, "tubeA", 2.8, 0.024, "rail", 6)
    bar(s, "tubeB", 2.8, 0.024, "tin_old", 6)
    bar(s, "tubeC", 2.8, 0.024, "sign_yellow", 6)
    s.density = 1.0
    for tag, tail in (("lash", False), ("lash_t", True)):                          # round an upright post
        s.begin(tag)
        s.lathe([(0.052, -0.046), (0.073, -0.026), (0.063, 0.0), (0.073, 0.026), (0.052, 0.046)], (0, 0, 0), "dv_rope", segs=8)
        if tail:
            s.tube([(0.066, 0.01, 0.01), (0.085, 0.03, -0.03), (0.076, 0.035, -0.13)], 0.007, "dv_rope", segs=3)
    s.begin("clamp")                                                               # a coupler of two halves
    s.lathe([(0.053, -0.038), (0.055, 0.038)], (0, 0, 0), RUST, segs=9)
    for a in (0.4,):
        s.box((0.045, 0.030, 0.062), (0.066 * math.cos(a), 0.066 * math.sin(a), 0), RUST, rot=(0, 0, a), bevel=0)
        s.stud((0.070 * math.cos(a) - 0.016 * math.sin(a), 0.070 * math.sin(a) + 0.016 * math.cos(a), 0), (-math.sin(a), math.cos(a), 0), 0.014, STEEL)
    s.begin("sole")
    s.box((0.30, 0.30, 0.08), (0, 0, -0.04), "wood_dark", bevel=0.01)
    s.begin("foot")
    s.box((0.17, 0.17, 0.012), (0, 0, 0.004), RUST, bevel=0.002)
    for x in (-0.06, 0.06):
        s.stud((x, x, 0.011), (0, 0, 1), 0.012)
        s.stud((x, -x, 0.011), (0, 0, 1), 0.012)
    s.begin("plate")                                                               # chequer plate over a rotten place, 90 x 58
    s.sheet(lambda u, v: Vector(((u - 0.5) * 0.90 + 0.006 * math.sin(v * 7), (v - 0.5) * 0.58, 0.004 + 0.014 * abs(2 * u - 1) ** 9 * abs(2 * v - 1) ** 6)), [k / 6 for k in range(7)], [k / 4 for k in range(5)], "tin_dead")
    for i in range(9):
        for j in range(6):
            c, q = Vector((-0.40 + i * 0.100, -0.235 + j * 0.094, 0.0055)), R(0.8 if (i + j) % 2 else -0.8, 3, "Z")
            s.sheet(lambda u, v: c + q @ Vector(((u - 0.5) * 0.054, (v - 0.5) * 0.013, 0)), (0, 1), (0, 1), STEEL)
    for x in (-0.43, 0, 0.43):
        for y in (-0.27, 0.27):
            s.stud((x, y, 0.006), (0, 0, 1), 0.012)
    s.begin("scrap")                                                               # a piece of a sign over another
    s.sheet(lambda u, v: Vector(((u - 0.5) * 0.74 * (1 + 0.05 * math.sin(v * 5)), (v - 0.5) * 0.44, 0.005 + 0.004 * noise.noise((u * 3, v * 3, 2)))), [k / 5 for k in range(6)], [k / 3 for k in range(4)], "van_blue")
    for x in (-0.34, 0, 0.34):
        for y in (-0.19, 0.19):
            s.stud((x, y, 0.007), (0, 0, 1), 0.012)
    s.density = 0.8
    for tag, w, h, m, sd in (("tarpA", 2.5, 0.95, "dv_greencloth", 3.0), ("tarpB", 1.9, 0.85, "mattress", 11.0), ("tarpC", 2.2, 0.90, "dv_canvas", 23.0)):
        s.begin(tag)                                                               # a cloth over the top rail: x along it, it hangs on the +y side
        def cloth(u, v):
            z = -h * v * (1 + 0.07 * math.sin(u * 9 + sd)) - 0.025 * math.sin(PI * u)
            y = 0.045 + v * (0.030 * math.sin(u * 17 + sd) + 0.022 * math.sin(u * 31 + sd * 2)) + 0.035 * v
            return Vector(((u - 0.5) * w * (1 - 0.05 * v), y, z + 0.035))
        s.sheet(cloth, [k / 16 for k in range(17)], (0, 0.3, 0.65, 1), m)
        s.sheet(lambda u, v: Vector(((u - 0.5) * w, 0.045 - 0.085 * v, 0.035 + 0.012 * math.sin(PI * v) - 0.20 * max(0, v - 0.45) * (1 + 0.3 * math.sin(u * 8)))), [k / 8 for k in range(9)], (0, 0.45, 1), m)
        for u in (0.04, 0.5, 0.95):
            s.lathe([(0.040, -0.018), (0.056, 0), (0.040, 0.018)], ((u - 0.5) * w, 0, 0), "dv_rope", rot=(0, PI / 2, 0), segs=9)
    s.begin("tin")                                                                 # corrugated sheet as a wind screen, 1.25 x 0.85
    s.sheet(lambda u, v: Vector(((u - 0.5) * 1.25, 0.035 + 0.011 * math.sin(TAU * u * 1.25 / 0.09) + 0.03 * v * v * math.sin(u * 5), 0.03 - 0.85 * v)), [k / 56 for k in range(57)], (0, 0.5, 1), "tin_roof")
    s.density = 1.0
    s.begin("coil")                                                                # rope hung on a post
    for k in range(3):
        s.tube([(0.075 + 0.008 * k + 0.02 * math.sin(t), 0.13 * math.sin(t) * (1 - 0.07 * k), -0.20 + (0.23 - 0.016 * k) * math.cos(t)) for t in [TAU * i / 9 for i in range(9)]], 0.012, "dv_rope", segs=4, closed=True)
    s.lash((0.085, 0, 0.0), (0, 1, 0), 0.030, turns=2, rr=0.008, mat="dv_rope")
    s.begin("bucket")                                                              # hangs from its handle
    s.lathe([(0, -0.40), (0.095, -0.40), (0.100, -0.395), (0.13, -0.17), (0.136, -0.165), (0.128, -0.17), (0.095, -0.36), (0, -0.36)], (0, 0, 0), "tin_old", segs=16)
    s.tube([(0.13, 0, -0.18), (0.10, 0, -0.06), (0, 0, 0), (-0.10, 0, -0.06), (-0.13, 0, -0.18)], 0.0045, STEEL, segs=4)
    s.begin("lantern")                                                             # the bracket reaches out along x from the post's axis
    s.beam((0.03, 0, 0), (0.24, 0, 0), 0.028, 0.028, RUST, bevel=0)
    s.tube([(0.04, 0, -0.13), (0.17, 0, -0.01)], 0.009, RUST, segs=5)
    s.box((0.022, 0.10, 0.20), (0.05, 0, -0.06), RUST, bevel=0)
    s.tube([(0.20, 0, 0.0), (0.20, 0, -0.06)], 0.006, STEEL, segs=3)
    c = Vector((0.20, 0, 0))
    s.lathe([(0, -0.055), (0.030, -0.080), (0.086, -0.120), (0.070, -0.130), (0.058, -0.145), (0, -0.145)], c, "dv_green_p", segs=9)
    s.lathe([(0, -0.285), (0.072, -0.288), (0.075, -0.348), (0, -0.355)], c, "dv_green_p", segs=9)
    for k in range(4):
        a = TAU * k / 4 + 0.4
        s.tube([c + Vector((0.066 * math.cos(a), 0.066 * math.sin(a), z)) for z in (-0.125, -0.295)], 0.0060, RUST, segs=3)
    s.tube([c + Vector((0.067 * math.cos(TAU * k / 8), 0.067 * math.sin(TAU * k / 8), -0.21)) for k in range(8)], 0.004, RUST, segs=3, closed=True)
    s.begin("pane")
    s.lathe([(0.038, -0.145), (0.052, -0.175), (0.052, -0.255), (0.040, -0.286)], (0.20, 0, 0), "tk_glass", segs=9)
    s.begin("pulley")                                                              # a wooden block with its wheel, hangs from z 0
    s.tube([(0, 0, 0), (0.0, 0, -0.07)], 0.010, RUST, segs=5)
    for y in (-0.032, 0.032):
        s.box((0.13, 0.018, 0.20), (0, y, -0.16), "wood_dark", bevel=0.004)
    s.cyl(0.085, 0.036, (0, 0, -0.17), RUST, rot=(PI / 2, 0, 0), segs=16)
    s.begin("hook")
    s.tube([(0, 0, 0), (0, 0, -0.07), (0.045, 0, -0.10), (0.05, 0, -0.15), (0, 0, -0.18), (-0.045, 0, -0.145)], 0.011, RUST, segs=6, smooth_path=2)
    s.begin("ropes")
    LEN["ropes"] = 2.0
    s.tube([(-1, 0, 0), (1, 0, 0)], 0.011, "dv_rope", segs=5)
    s.begin("slack")                                                               # a rope that sags 7 cm over 1 m
    LEN["slack"] = 1.0
    s.tube([(k / 8 - 0.5, 0, -0.07 * (1 - (k / 4 - 1) ** 2)) for k in range(9)], 0.011, "dv_rope", segs=5)
    s.begin("hinge")                                                               # strap of a flap on top of the boards; nothing of it lies behind x 0, there is the deck
    s.box((0.38, 0.052, 0.007), (0.21, 0, 0.003), RUST, bevel=0)
    s.cyl(0.014, 0.11, (0.016, 0, -0.004), STEEL, rot=(PI / 2, 0, 0), segs=9)
    for x in (0.08, 0.20, 0.33):
        s.stud((x, 0, 0.0065), (0, 0, 1), 0.012, STEEL)
    s.begin("ring")                                                                # a rope ring with an iron eye
    s.box((0.10, 0.07, 0.006), (0, 0, 0.002), RUST, bevel=0)
    s.tube([(-0.022, 0, 0.0), (-0.018, 0, 0.026), (0.018, 0, 0.026), (0.022, 0, 0.0)], 0.007, STEEL, segs=5)
    s.tube([(0.012 + 0.075 * (1 - math.cos(t)) * 0.9, 0.075 * math.sin(t), 0.016 + 0.006 * math.sin(t * 2)) for t in [TAU * k / 14 for k in range(14)]], 0.012, "dv_rope", segs=5, closed=True)
    s.density = 1.0


def run(tag, a, b, up=(0, 0, 1), sy=1.0, sz=1.0):
    """A long piece from a to b; its top looks along up"""
    a, b = Vector(a), Vector(b)
    x = (b - a).normalized()
    up = Vector(up) if abs(x.dot(Vector(up))) < 0.98 else Vector((1, 0.3, 0))
    y = up.cross(x).normalized()
    return tag, T((a + b) / 2) @ axes(x, y, x.cross(y)) @ Matrix.Diagonal(((b - a).length / LEN[tag], sy, sz, 1))


def polar(r, deg, z):
    return Vector((r * math.cos(math.radians(deg)), r * math.sin(math.radians(deg)), z))


# G-270: the round pieces a body bumps into, with their radius, and how far their middle lies under the line they are drawn along
ROUND = {"poleA": (0.054, 0), "poleB": (0.055, 0), "railA": (0.031, 0), "railB": (0.031, 0), "ptube": (0.042, 0), "ptube2": (0.042, 0),
         "tubeA": (0.024, 0), "tubeB": (0.024, 0), "tubeC": (0.024, 0), "slack": (0.020, 0.030)}


def bars_of(items):
    """Every bar as it lies in the model, for the import: Unreal centimetres. round: ends and radius; flat (the sides of the stairs): middle, axes, half sizes"""
    out = {"round": [], "flat": []}
    for tag, how in items:
        if tag not in ROUND and tag != "string":
            continue
        L, cm = LEN[tag], lambda v: [round(100 * x, 2) for x in v]
        if tag == "string":
            q = how.to_3x3().normalized()
            out["flat"].append({"at": cm(how @ Vector((0, 0, -0.021))), "x": list(q.col[0]), "z": list(q.col[2]), "half": cm(((how.to_3x3() @ Vector((L / 2, 0, 0))).length, 0.105, 0.021))})
        else:
            r, low = ROUND[tag]
            out["round"].append({"a": cm(how @ Vector((-L / 2, 0, -low))), "b": cm(how @ Vector((L / 2, 0, -low))), "r": round(100 * r, 2)})
    return out


def scaffold(look=True):
    """look False: only where its bars are"""
    bpy.ops.wm.read_factory_settings(use_empty=True)
    Part.lite = 2
    s = Detail("RocketScaffold", 216)
    pieces(s)
    if look:
        s.bake(int(4096 * Q), 24 if Q == 1 else 6)
        see(s)
    rng = random.Random(77)
    u, pick = rng.uniform, rng.choice
    it, glow, lamps = [], [], []
    LONG, SHORT = ["long%d" % i for i in range(9)], ["short%d" % i for i in range(5)]

    def bay(k):
        a = k * PI / 4
        return Vector((math.cos(a), math.sin(a), 0)), Vector((-math.sin(a), math.cos(a), 0))  # out, along

    # the decks: boards along the edges, cut on the mitre at the corners
    for lv, z in enumerate(DECKS):
        for k in BAYS[lv]:
            n, t = bay(k)
            rows, w = 6, (OUTER - IN) / 6
            for j in range(rows):
                r0 = IN + w * (j + 0.5)
                m = u(-0.35, 0.35)
                dz, sk = u(-0.004, 0.003), u(-0.004, 0.004)
                for a, b in ((-1, 1),) if rng.random() < 0.62 else ((-1, m), (m, 1)):
                    L = (b - a) * r0 * TAN
                    tag = pick(LONG if L > 2.0 else SHORT)
                    g0, g1 = u(0.006, 0.035), u(0.006, 0.035)
                    wide = (w - u(0.006, 0.020)) / 0.192
                    turn = -1 if rng.random() < 0.5 else 1

                    def lay(p, a=a, b=b, tag=tag, r0=r0, g0=g0, g1=g1, wide=wide, turn=turn, n=n, t=t, z=z, dz=dz, sk=sk):
                        f = p.x * turn / LEN[tag] + 0.5
                        r = r0 - p.y * turn * wide
                        e0 = (a * r * TAN if a == -1 else a * r0 * TAN) + g0
                        e1 = (b * r * TAN if b == 1 else b * r0 * TAN) - g1
                        return n * (r + sk * (f - 0.5)) + t * (e0 + (e1 - e0) * f) + UP * (z + p.z + dz)
                    it.append((tag, lay))
            for x in (-0.55, 0.55):                                                # joists
                it.append(run("joist", n * (IN + 0.02) + t * (x + u(-0.1, 0.1)) + UP * (z - 0.045), n * (OUTER - 0.02) + t * (x + u(-0.1, 0.1)) + UP * (z - 0.045)))
        for k in (-1,) + BAYS[lv]:
            it.append(run("joist", polar(IN / math.cos(PI / 8), 22.5 + 45 * k, z - 0.045), polar(OUTER / math.cos(PI / 8), 22.5 + 45 * k, z - 0.045)))
    for lv, k, tag, r, e, a in ((0, 0, "plate", 3.95, 0.9, 0.05), (0, 1, "scrap", 4.10, -0.5, 1.45), (0, 2, "plate", 4.05, -0.6, 1.62), (1, 1, "scrap", 4.10, 0.8, -0.12), (1, 0, "scrap", 3.8, 0.6, 0.3), (2, 0, "plate", 4.0, 0.9, 1.5)):
        n, t = bay(k)
        it.append((tag, T(n * r + t * e + UP * DECKS[lv]) @ R(a + k * PI / 4 + PI / 2, 4, "Z")))

    # posts at the corners of the two octagons and of the stairs
    KIND = ("poleA", "ptube", "poleB", "ptube2", "poleA", "ptube", "poleB", "ptube2")
    posts = []                                                                     # foot, kind, height of the foot, the last deck it carries
    for k in range(-1, 3):
        last = max(lv for lv in range(3) if k in BAYS[lv] or k + 1 in BAYS[lv])
        posts.append((polar(IN / math.cos(PI / 8), 22.5 + 45 * k, 0), k + 1, -0.245, last))    # they stand on the lower step of the pad
        posts.append((polar(OUTER / math.cos(PI / 8), 22.5 + 45 * k, 0), k + 2, FLOOR, last))
    for i, (x, y) in enumerate(((6.55, -1.95), (6.55, -0.85), (6.55, 0.85), (6.55, 1.95), (5.55, 1.95), (5.55, 0.85), (5.55, -0.85), (5.55, -1.95))):
        posts.append((Vector((x, y, 0)), i + 1 + (i > 3), FLOOR, 2))
    for p, k, z0, last in posts:
        tag = KIND[k % 8]
        end = DECKS[last] + 0.95 if p.y < 0 or p.x < 5 else 6.55                      # beside the upper landing it ends with the rail there
        zs = [z0 if z0 > -0.5 else z0 - 0.05] + [DECKS[lv] - 0.30 for lv in range(last)] + [end]
        off = Vector((u(-0.012, 0.012), u(-0.012, 0.012), 0))
        for i, (a, b) in enumerate(zip(zs, zs[1:])):
            q = [Vector((p.x, p.y, v)) + off * (1 if (i + j) % 2 else -1) for j, v in enumerate((a - (0.06 if i else 0), b + (0.06 if i < last else u(-0.02, 0.05))))]
            it.append(run(tag if rng.random() < 0.75 else KIND[(k + 2) % 8], q[0], q[1], up=(math.cos(k), math.sin(k), 0)))
        for z in DECKS[:last + 1]:
            wood = tag.startswith("pole")
            if z0 < -0.5:                                                          # nobody comes close to it on the inner side
                it.append(("lash" if wood else "clamp", T((p.x, p.y, min(z, end) - 0.185)) @ R(k * 1.3 + z, 4, "Z")))
            if z + 0.93 < end:
                it.append((("lash_t" if (k + int(z)) % 3 else "lash") if wood else "clamp", T((p.x, p.y, z + 0.93)) @ R(k * 2.1 + z, 4, "Z")))
        if z0 > -0.5:
            it.append(("sole", T((p.x * 0.985, p.y * 0.985, -0.245)) @ R(u(-0.2, 0.2), 4, "Z")))
        else:
            it.append(("foot", T((p.x, p.y, z0)) @ R(u(-0.3, 0.3), 4, "Z")))

    TUBES, RAILS = ("tubeA", "tubeB", "tubeA", "tubeC"), ("railA", "railB", "tubeA", "tubeB", "railA", "tubeC")

    def rail(a, b, z, stand=True, high=0.95):
        """Two bars along the edge a-b of a deck at z, no board under them: one looks through; stand: which ends get an upright of their own"""
        a, b = Vector((a[0], a[1], 0)), Vector((b[0], b[1], 0))
        d = (b - a).normalized()
        for h in (high - 0.03, 0.50):
            it.append(run(pick(RAILS), a - d * 0.05 + UP * (z + h + u(-0.015, 0.015)), b + d * 0.05 + UP * (z + h + u(-0.015, 0.015))))
        for q, on in ((a, stand in (True, "a")), (b, stand in (True, "b"))):
            if on:
                it.append(run("tubeA", q + UP * (z - 0.17), q + UP * (z + high + 0.02)))
        if (b - a).length > 2.4:
            m = (a + b) / 2 + d * u(-0.15, 0.15)
            it.append(run(pick(("railA", "tubeA")), m + UP * (z - 0.17), m + UP * (z + high)))

    for lv, z in enumerate(DECKS):
        for g, side in ((-22.5, -1), (22.5 + 45 * BAYS[lv][-1], 1)):                # across both ends of the deck, on the posts' far side: one turns in from the stairs there
            off = polar(0.08, g + 90 * side, 0)
            a, b = polar(IN / math.cos(PI / 8), g, 0) + off, polar(OUTER / math.cos(PI / 8), g, 0) + off
            it.append(run("tubeB", a + UP * (z - 0.175), b + UP * (z - 0.175)))
            rail(a, b, z, stand=False)
        for k in BAYS[lv]:
            n, t = bay(k)
            for r, inner in ((IN, True), (OUTER, False)):
                h = r * TAN
                a, b = n * r - t * h, n * r + t * h
                it.append(run(TUBES[(k + lv) % 4] if (k + lv + inner) % 3 else "railA", a + UP * (z - 0.175), b + UP * (z - 0.175)))   # under the joists
                gap = next((w for _, w, dk, by in FLAPS if dk == lv and by == k), 0) if inner else 0
                if gap:
                    rail(a, n * r - t * (gap / 2 + 0.03), z, stand="b")
                    rail(n * r + t * (gap / 2 + 0.03), b, z, stand="a")
                elif k == 0 and not inner:
                    rail((OUTER, -0.85), b, z, stand="a")
                else:
                    rail(a, b, z, stand=False)
        # one brace outside, over the deck below; the ground stays free where people work, at the stairs and in front of the door
        if lv == 1:
            n, t = bay(1)
            h, o = OUTER * TAN, n * (OUTER + 0.065)
            it.append(run("tubeB", o + t * h * 0.97 + UP * DECKS[0], o - t * h * 0.97 + UP * (z - 0.25)))

    # the stairs
    HALF = (0.70, 3.225, 5.575)
    levels = (FLOOR, HALF[0], DECKS[0], HALF[1], DECKS[1], HALF[2], DECKS[2])
    for z, y0 in [(z, 0.85) for z in HALF] + [(z, -1.95) for z in DECKS]:
        for j in range(6):
            w = 1.10 / 6
            y, tag = y0 + w * (j + 0.5), pick(LONG)
            it.append(run(tag, (4.55 + u(0.005, 0.02), y, z + u(-0.003, 0.003)), (6.55 + u(0.0, 0.05), y, z + u(-0.003, 0.003)), sy=(w - u(0.006, 0.016)) / 0.192))
        for x in (4.62, 5.55, 6.47):
            it.append(run("joist", (x, y0 + 0.01, z - 0.045), (x, y0 + 1.09, z - 0.045)))
        for y in (y0 + 0.02, y0 + 1.08):
            it.append(run("tubeA", (4.50, y, z - 0.17), (6.62, y, z - 0.17)))
    for i, (z0, z1) in enumerate(zip(levels, levels[1:])):
        up_y, x0 = (1, 4.55) if i % 2 == 0 else (-1, 5.55)
        n = 8 if i < 2 else 7
        for k in range(1, n):
            f = k / n
            it.append(("step%d" % rng.randrange(4), T((x0 + 0.50, up_y * (-0.85 + 1.70 * f), z0 + (z1 - z0) * f)) @ R(u(-0.012, 0.012) + (0 if up_y > 0 else PI), 4, "Z")))
        a, b = Vector((0, -0.85 * up_y, z0)), Vector((0, 0.85 * up_y, z1))
        d = (b - a).normalized()
        nn = Vector((0, -d.z * up_y, abs(d.y)))
        for x in (x0 + 0.035, x0 + 0.965):                                         # stringers: from the floor to the landing
            q0, q1 = a + Vector((x, 0, 0)) - d * (0.0 if i else -0.06), b + Vector((x, 0, 0)) + d * 0.03
            it.append(run("string", q0 - nn * 0.045, q1 - nn * 0.045, up=(1, 0, 0)))
        for x in (x0, x0 + 1.0):
            for h, tag in ((0.90, pick(RAILS)), (0.48, pick(TUBES))):
                it.append(run(tag, a + Vector((x, 0, h)), b + Vector((x, 0, h))))
            it.append(run("tubeA", (x, 0, (z0 + z1) / 2 - 0.12), (x, 0, (z0 + z1) / 2 + 0.92)))
    it.append(run("tubeA", (4.55, -0.85, FLOOR - 0.03), (4.55, -0.85, FLOOR + 0.95)))
    for z in HALF:
        rail((4.62, 1.95), (6.55, 1.95), z, stand=False)
        rail((6.55, 0.85), (6.55, 1.95), z, stand=False)
        rail((4.57, 0.88), (4.57, 1.90), z)
    for z in DECKS:
        rail((4.62, -1.95), (6.55, -1.95), z, stand=False)
        rail((6.55, -1.95), (6.55, -0.85), z, stand=False)
    rail((4.55, -0.85), (5.55, -0.85), DECKS[2], stand=False)
    for lv, (z0, z1) in enumerate(((FLOOR + 0.2, 1.80), (DECKS[0], 4.15), (DECKS[1], 6.50))):
        s_ = 0.85 if lv % 2 else -0.85
        it.append(run(TUBES[lv + 1], (6.62, s_, z0), (6.62, -s_, z1)))
        if lv < 2:
            it.append(run(TUBES[lv], (5.55 if lv else 6.55, 2.03, z0), (6.55 if lv else 5.55, 2.03, z1)))
        if lv:
            it.append(run(TUBES[lv], (4.60 if lv > 1 else 6.55, -2.03, z0), (6.55 if lv > 1 else 4.60, -2.03, z1)))

    # what hangs on it
    def lantern(p, deg, z):
        m = T((p.x, p.y, z)) @ R(math.radians(deg), 4, "Z")
        it.append(("lantern", m))
        glow.append(("pane", m))
        lamps.append(m @ Vector((0.20, 0, -0.21)))
    for lv, g, high in ((0, 112.5, 0.80), (0, 22.5, 1.82), (1, 67.5, 0.80), (1, -22.5, 1.82), (2, 22.5, 0.80)):
        lantern(polar(OUTER / math.cos(PI / 8), g, 0), g, DECKS[lv] + high)
    lantern(Vector((6.55, -1.95, 0)), -45, FLOOR + 2.15)                            # beside the way in, not over it
    lantern(Vector((6.55, 1.95, 0)), 45, HALF[1] + 1.80)
    # cloth and tin only on the stairs' far side, where they hide nothing
    it.append(("tarpC", T((6.55, 1.40, HALF[1] + 0.92)) @ axes((0, -1, 0), (1, 0, 0), UP) @ Matrix.Diagonal((0.5, 1, 1, 1))))
    it.append(("tin", T((6.55, -1.40, DECKS[1] + 0.92)) @ axes((0, -1, 0), (1, 0, 0), UP) @ Matrix.Diagonal((0.84, 1, 1, 1))))
    for g, r, z in ((22.5, OUTER, DECKS[1] + 1.5), (-22.5, OUTER, DECKS[2] + 0.9)):
        p = polar(r / math.cos(PI / 8), g, z)
        it.append(("coil", T(p) @ R(math.radians(g), 4, "Z")))
    p = polar(OUTER / math.cos(PI / 8), -22.5, 0)                                    # a hoist at the back
    d = Vector((0, -1, 0))
    top = DECKS[2] + 0.92
    it.append(run("poleA", p - d * 0.08 + UP * top, p + d * 1.15 + UP * (top + 0.22)))
    it.append(run("tubeA", p + UP * (top - 0.75), p + d * 0.75 + UP * (top + 0.10)))
    e = p + d * 1.02 + UP * (top + 0.14)
    it.append(("lash", T(e) @ axes(d.cross(UP), UP, d) @ Matrix.Diagonal((0.95, 0.95, 0.8, 1))))
    it.append(("pulley", T(e - UP * 0.05) @ R(math.atan2(d.y, d.x), 4, "Z")))
    w = e - UP * 0.22 + d * 0.085
    it.append(run("ropes", w, w - UP * 3.1))
    it.append(run("ropes", e - UP * 0.22 - d * 0.085, p + d * 0.06 + UP * (DECKS[1] + 0.95)))
    it.append(("hook", T(w - UP * 3.08)))
    it.append(("bucket", T(w - UP * 3.22) @ R(0.4, 4, "Z")))
    it.append(("bucket", T((6.71, -0.73, DECKS[1] + 0.93))))
    bars = {"SM_RocketScaffold": bars_of(it)}
    ob = write(s, "SM_RocketScaffold", it, glow) if look else None
    print("[G216] lantern flames (Unreal cm):", ["(%.0f, %.0f, %.0f)" % tuple(100 * c for c in p) for p in lamps])

    flaps = []
    for i, (L, W, _, _) in enumerate(FLAPS):
        f, rows = [], round(W / 0.19)
        w = W / rows
        for j in range(rows):                                                      # boards out over the gap
            e = u(0.0, 0.02)
            f.append(run((SHORT if L < 1.7 else LONG)[(j * 2 + i) % 5], (0.012, -W / 2 + w * (j + 0.5), 0), (L - e, -W / 2 + w * (j + 0.5), 0), sy=(w - u(0.005, 0.013)) / 0.192))
        for x in (0.16, L - 0.14) + ((L / 2,) if L > 1.5 else ()):                  # battens under them, 8 thick together
            f.append(run("toe2", (x, -W / 2 + 0.03, -0.045), (x, W / 2 - 0.03, -0.045), sz=0.035 / 0.024))
        for y in (-W * 0.30, W * 0.30):
            f.append(("hinge", T((0, y, 0))))
        f.append(("ring", T((L - 0.20, 0, 0))))
        for y in (-W / 2 + 0.022, W / 2 - 0.022):                                  # a rope rail on both long sides
            xs = [0.09, L - 0.07] if L < 1.5 else [0.09, L / 2, L - 0.07]
            tips = [Vector((x + u(-0.012, 0.012), y, 0.90)) for x in xs]
            for j, (x, q) in enumerate(zip(xs, tips)):
                f.append(run(("tubeA", "tubeB")[(i + j) % 2], (x, y, -0.075), q, sy=0.75, sz=0.75))
                f.append(("clamp", T((x, y, 0.028)) @ R(PI / 2, 4, "Z") @ Matrix.Diagonal((0.40, 0.40, 0.72, 1))))
                for h in (0.85, 0.46):
                    f.append(("lash", T(Vector((x, y, 0)).lerp(q, h / 0.90) + UP * (h - 0.90 * h / 0.90)) @ R(j * 2.0 + h, 4, "Z") @ Matrix.Diagonal((0.36, 0.36, 0.55, 1))))
            for h in (0.85, 0.46):
                for (x0, q0), (x1, q1) in zip(zip(xs, tips), zip(xs[1:], tips[1:])):
                    a, b = (Vector((x, y, 0)).lerp(q, h / 0.90) for x, q in ((x0, q0), (x1, q1)))
                    f.append(run("slack", a, b, sz=u(0.9, 1.4)))
        if i > 0:                                                                  # G-270: nothing lies beyond the ends of planks 2 and 3: two ropes there too
            for h, sz in ((0.85, 1.0), (0.46, 1.3)):
                f.append(run("slack", (L - 0.07, -W / 2 + 0.022, h), (L - 0.07, W / 2 - 0.022, h), sz=sz))
        f = [(("lash_t" if tag == "lash" and q % 3 == 0 else tag), how) for q, (tag, how) in enumerate(f)]
        bars["SM_RocketFlap_%d" % (i + 1)] = bars_of(f)
        if look:
            flaps.append(write(s, "SM_RocketFlap_%d" % (i + 1), f))
    with open(os.path.join(road.OUT, "RocketScaffold_bars.json"), "w", newline="\n") as out:
        json.dump(bars, out, separators=(",", ":"))
    print("[G270] bars:", {k: (len(v["round"]), len(v["flat"])) for k, v in bars.items()})
    if not look:
        return
    ground = bpy.data.objects.new("ground", bpy.data.meshes.new("ground"))
    g = bmesh.new()
    bmesh.ops.create_grid(g, x_segments=1, y_segments=1, size=14)
    bmesh.ops.translate(g, vec=(0, 0, FLOOR), verts=g.verts)
    for h, z0, z1 in ((3.38, -0.68, -0.325), (3.02, -0.40, 0.0)):
        bmesh.ops.create_cube(g, matrix=T((0, 0, (z0 + z1) / 2)) @ Matrix.Diagonal((2 * h, 2 * h, z1 - z0, 1)))
    bmesh.ops.create_cone(g, cap_ends=True, segments=32, radius1=1.9, radius2=1.8, depth=5.0, matrix=T((0, 0, 3.4)))
    g.to_mesh(ground.data)
    bpy.context.scene.collection.objects.link(ground)
    ground.data.materials.append(bpy.data.materials.new("grey"))
    for i, (L, W, lv, k) in enumerate(FLAPS):                                       # as they lie when they are down
        n, t = bay(k)
        flip = Matrix.Diagonal((1, -1, 1, 1))
        flaps[i].matrix_world = flip @ T(n * IN + UP * DECKS[lv]) @ R(math.atan2(-n.y, -n.x), 4, "Z") @ flip
    show = [ob] + flaps
    picture("scaffold_front", show, (3.5, 13.5, 5.0), (0.8, 0, 3.0), 46, extra=[ground])
    picture("scaffold_stairs", show, (12.5, -8.0, 4.6), (3.2, 0, 3.0), 46, extra=[ground])
    picture("scaffold_deck", show, (3.4, 2.6, DECKS[0] + 1.65), (-1.8, 3.9, DECKS[0] + 0.4), 80, extra=[ground])
    picture("scaffold_climb", show, (5.0, -3.3, FLOOR + 1.65), (5.2, 0.8, FLOOR + 1.2), 80, extra=[ground])
    picture("scaffold_flap", flaps[:1], (1.9, 4.9, DECKS[0] + 1.5), (0, 2.8, DECKS[0] + 0.3), 55)


# ---- 7: the twelve parts, each in the arms of one prisoner ---------------------------------------------------------------------
STAND = axes((0, 1, 0), (0, 0, 1), (1, 0, 0))                                      # an outline (y, z), its thickness along x


def turned(d):
    return UP.rotation_difference(Vector(d)).to_matrix()


def tyre(a, c, n, r, w, lugs=16):
    with a.at(c, turned(n)):
        a.lathe([(r * 0.62, -w * 0.38), (r * 0.72, -w * 0.5), (r * 0.93, -w * 0.46), (r, -w * 0.32), (r, w * 0.32), (r * 0.93, w * 0.46), (r * 0.72, w * 0.5), (r * 0.62, w * 0.38), (r * 0.60, 0), (r * 0.62, -w * 0.38)], (0, 0, 0), "tyre", segs=28)
        for k in range(lugs):
            b = TAU * k / lugs
            for s in (-1, 1):
                a.box((0.012, r * 3.9 / lugs, w * 0.36), (r * math.cos(b + s * 0.05), r * math.sin(b + s * 0.05), s * w * 0.17), "tyre", rot=(0, 0, b), bevel=0)
        for s in (-1, 1):
            a.lathe([(r * 0.62, s * w * 0.30), (r * 0.56, s * w * 0.24), (r * 0.52, s * w * 0.08), (r * 0.38, s * w * 0.06), (r * 0.34, s * w * 0.18), (r * 0.2, s * w * 0.20), (0, s * w * 0.21)], (0, 0, 0), "dv_yellow" if s > 0 else "tin_dead", segs=22)
            for k in range(5):
                a.stud((r * 0.27 * math.cos(k * TAU / 5), r * 0.27 * math.sin(k * TAU / 5), s * w * 0.20), (0, 0, s), 0.014, STEEL)


def loop(a, y, pts, r=0.011, mat="dv_rope", knot=None):
    """Rope round a load at y: pts (x, z) of its way"""
    a.tube([(x, y + 0.006 * math.sin(i * 2.1), z) for i, (x, z) in enumerate(pts)], r, mat, segs=6, closed=True, smooth_path=2)
    if knot:
        c = Vector((knot[0], y, knot[1]))
        a.sphere(0.022, c, mat, scale=(0.8, 1.25, 0.9), u=8, v=5)
        for s in (-1, 1):
            a.tube([c, c + Vector((0.03, s * 0.035, 0.012)), c + Vector((0.035, s * 0.055, -0.035)), c + Vector((0.03, s * 0.065, -0.075))], r * 0.8, mat, segs=5, smooth_path=2)


def c01(a):
    """A spring leg on its lorry wheel, a fin tied to it"""
    h = 0.265
    tyre(a, (0.0, 0.33, h), (0, 1, 0), 0.262, 0.19)
    a.tube([(0, 0.40, h), (0, -0.20, h)], 0.030, STEEL, segs=12)
    a.tube([(0, -0.10, h), (0, -0.44, h)], 0.056, "tin_dead", segs=16)
    a.spring((0, 0.21, h), (0, -0.13, h), 0.088, 0.0155, 5, "dv_red")
    for y in (0.215, -0.135):
        a.cyl(0.108, 0.018, (0, y, h), RUST, rot=(PI / 2, 0, 0), segs=18, bevel=0.004)
    a.box((0.17, 0.018, 0.17), (0, -0.445, h), RUST, bevel=0.004)
    for x in (-0.06, 0.06):
        for z in (-0.06, 0.06):
            a.stud((x, -0.455, h + z), (0, -1, 0), 0.015, STEEL)
    for y in (-0.20, -0.36):
        a.lathe([(0.056, -0.02), (0.064, -0.014), (0.064, 0.014), (0.056, 0.02)], (0, y, h), RUST, rot=(PI / 2, 0, 0), segs=16)
    pts = [(-0.46, 0.10), (-0.46, 0.735), (-0.27, 0.735), (0.20, 0.50), (0.30, 0.10)]
    x = -0.125
    a.prism(pts, 0.010, "dv_red", (x, 0, 0), STAND)
    a.prism([(-0.452, 0.56), (-0.452, 0.66), (-0.115, 0.66), (0.075, 0.56)], 0.014, "dv_yellow", (x, 0, 0), STAND)
    for (y0, z0), (y1, z1) in zip(pts, pts[1:] + pts[:1]):
        a.tube([(x, y0, z0), (x, y1, z1)], 0.012, RUST, segs=6)
        k = max(2, round(math.hypot(y1 - y0, z1 - z0) / 0.085))
        for i in range(1, k):
            f = i / k
            c = Vector((0, y0 + (y1 - y0) * f, z0 + (z1 - z0) * f))
            c += (Vector((0, -0.10, 0.42)) - c).normalized() * 0.030
            a.stud((x + 0.005, c.y, c.z), (1, 0, 0), 0.010)
    a.weld([(x + 0.006, -0.05, 0.50), (x + 0.006, -0.16, 0.46), (x + 0.006, -0.30, 0.50)], 0.008)
    for y in (-0.31, 0.225 - 0.41):
        loop(a, y, [(0.066, h + 0.02), (0.02, h + 0.068), (-0.10, h + 0.075), (-0.142, h + 0.02), (-0.142, h - 0.05), (-0.08, h - 0.075), (0.02, h - 0.066)], 0.012, knot=(0.072, h + 0.01) if y < -0.3 else None)
        a.tube([(-0.137, y + 0.02, h), (-0.137, y + 0.02, 0.55), (-0.112, y + 0.02, 0.555), (-0.112, y + 0.02, h + 0.07)], 0.010, "dv_rope", segs=5)


def c02(a):
    """Curved sheets of oil drums, one on the other like roof tiles"""
    ms = ("dv_green_p", "dv_yellow", "dv_white", "dv_red", "dv_drum")
    n = len(ms)
    for i, m in enumerate(ms):
        z0, r, sk, sd = -0.030 + i * 0.060, 0.262 - 0.004 * i, (0.0, 0.05, -0.06, 0.04, -0.03)[i], a.u(0, 99)
        L = 0.86 + (0.06, 0.0, 0.04, -0.03, 0.03)[i]

        def fn(u, v, lift=0.0, i=i, z0=z0, r=r, sk=sk, sd=sd, L=L):
            t = math.radians(14 + 152 * u)
            y = (v - 0.5) * L
            q = r + lift + 0.012 * noise.noise((u * 3 + sd, v * 3, 1)) + sum(0.013 * math.exp(-((v - c) * L / 0.020) ** 2) for c in (0.33, 0.67)) + (0.012 if v in (0, 1) else 0)
            return Vector((q * math.cos(t), y + sk * 0.3 * math.cos(t), z0 + q * math.sin(t) * 0.80 + sk * (v - 0.5) * 0.25))
        vs = [0, 0.02, 0.15, 0.29, 0.33, 0.37, 0.5, 0.63, 0.67, 0.71, 0.85, 0.98, 1]
        a.sheet(fn, [k / 14 for k in range(15)], vs, m)
        for v in (0.0, 1.0):
            a.tube([fn(k / 14, v) for k in range(15)], 0.0085, m, segs=5)
        for v in (0.07, 0.93) if i == n - 1 else ():
            for k in range(9):
                a.stud(fn(0.06 + 0.11 * k, v, 0.002), fn(0.06 + 0.11 * k, v) - Vector((0, fn(0.5, v).y, z0)), 0.011)
    top = fn
    c = top(0.62, 0.5, 0.006)                                                      # a patch from another drum
    a.shell(lambda u, v: top(0.52 + 0.24 * u, 0.40 + 0.20 * v, 0.010), 5, 3, 0.005, "dv_yellow")
    for u in (0.545, 0.735):
        for v in (0.42, 0.58):
            a.stud(top(u, v, 0.014), c - Vector((0, c.y, z0)), 0.011)
    for y in (-0.245, 0.245):
        t = [math.radians(8 + 164 * k / 8) for k in range(9)]
        pts = [(0.278 * math.cos(q), 0.212 + 0.222 * math.sin(q)) for q in t] + [(-0.277, 0.10), (-0.262, 0.022), (0, 0.016), (0.262, 0.022), (0.277, 0.10)]
        loop(a, y, pts, 0.014, knot=(0.262, 0.27))


def c03(a):
    """The sill of the door: chequer plate with the bent yellow rail"""
    with a.at((0.10, 0, 0.015), (0, -0.22, 0)):
        a.box((0.010, 0.92, 0.32), (0, 0, 0.17), "tin_dead", bevel=0)
        for i in range(17):
            for j in range(6):
                q = R(0.8 if (i + j) % 2 else -0.8, 3, "X")
                a.box((0.006, 0.036, 0.010), (0.007, -0.416 + i * 0.052, 0.045 + j * 0.050), STEEL, rot=q, bevel=0)
        for z, d in ((0.0, 1), (0.335, -1)):
            a.angle((0.012, -0.465, z), (0.012, 0.465, z), 0.055, "dv_yellow", (-1, 0, 0), (0, 0, d))
        for y in (-0.44, 0.44):
            for z in (0.06, 0.17, 0.28):
                a.stud((0.006, y, z), (1, 0, 0), 0.014, STEEL)
    for y in (-0.30, 0.30):
        a.beam((0.06, y, 0.03), (-0.20, y, 0.03), 0.045, 0.045, "rail", bevel=0.003)
        a.beam((-0.18, y, 0.04), (0.02, y, 0.30), 0.040, 0.030, "rail", bevel=0.003)
        a.weld([(0.025, y - 0.03, 0.29), (0.025, y + 0.03, 0.29)], 0.010)
    a.tube([(-0.04, -0.42, 0.06), (-0.05, -0.425, 0.55), (-0.06, -0.38, 0.70), (-0.065, -0.05, 0.715), (-0.05, 0.10, 0.685), (-0.06, 0.36, 0.71), (-0.06, 0.42, 0.58), (-0.04, 0.42, 0.06)], 0.021, "dv_yellow", segs=11, smooth_path=4)
    a.tube([(-0.047, -0.42, 0.44), (-0.055, 0, 0.45), (-0.047, 0.42, 0.44)], 0.015, "dv_yellow", segs=8)
    for y, w, m in ((-0.20, 0.17, "cloth_red"), (0.21, 0.10, "tape_grey")):
        a.lathe([(0.021, -w / 2), (0.027, -w / 2 + 0.01), (0.025, 0), (0.028, w / 2 - 0.01), (0.021, w / 2)], (-0.063, y, 0.711 if y < 0 else 0.697), m, rot=(PI / 2, 0, 0), segs=9)
    for y in (-0.42, 0.42):
        a.lathe([(0.022, -0.04), (0.031, -0.035), (0.031, 0.035), (0.022, 0.04)], (-0.04, y, 0.14), RUST, segs=10)
    for y0, y1 in ((-0.42, 0.12),):                                                # the steel belt with its turnbuckle, wound up behind
        a.tube([(-0.09 + 0.02 * math.cos(3 * t), 0.02 + 0.16 * math.cos(t) * (1 + 0.05 * math.sin(2.3 * t)), 0.23 + 0.14 * math.sin(t)) for t in [TAU * k / 14 for k in range(43)]], 0.0075, RUST, segs=5)


def c04(a):
    """A hull sheet rolled up and a flat white one behind it"""
    def roll(u, v):
        t = 0.4 + u * TAU * 2.35
        r = 0.105 + 0.036 * u * 2.35 + 0.0085 * math.sin(u * 46 * TAU / 2) + 0.006 * noise.noise((u * 5, v * 3, 4))
        return Vector((0.055 + r * math.cos(t), (v - 0.5) * 0.93 + 0.02 * u, 0.205 + r * math.sin(t)))
    a.sheet(roll, [k / 138 for k in range(139)], (0, 0.33, 0.67, 1), "tin_old")
    x0 = -0.165

    def flat(u, v, lift=0.0):
        c = max(0, u + v - 1.62) / 0.38
        return Vector((x0 + lift + 0.012 * noise.noise((u * 2, v * 2, 3)) + 0.11 * c ** 1.6 - 0.05 * v, (u - 0.5) * 0.90, 0.02 + 0.70 * v - 0.05 * c ** 2))
    g = [k / 12 for k in range(13)]
    a.shell(flat, 14, 12, 0.007, "dv_white")
    a.shell(lambda u, v: flat(u, 0.72 + 0.10 * v, 0.006), 14, 1, 0.003, "dv_drum")
    for u in g:
        for v in (0.035, 0.965):
            if u + v < 1.9:
                a.stud(flat(min(0.97, max(0.03, u)), v, 0.004), (1, 0, 0.07), 0.012)
    for v in g[1:-1]:
        for u in (0.03, 0.97):
            a.stud(flat(u, v, 0.004), (1, 0, 0.07), 0.012)
    a.shell(lambda u, v: flat(0.13 + 0.22 * u, 0.86 + 0.09 * v, 0.008), 3, 2, 0.005, "tin_dead")
    for y in (-0.27, 0.27):
        loop(a, y, [(0.265, 0.205), (0.20, 0.36), (0.05, 0.415), (-0.10, 0.41), (-0.196, 0.36), (-0.19, 0.10), (-0.16, 0.012), (0.05, -0.0), (0.21, 0.06)], 0.013, knot=(0.262, 0.24))


def c05(a):
    """The nose, a mooring buoy"""
    r0 = 0.262
    shape = [(r0 * 0.96, 0.0), (r0 * 1.02, 0.004), (r0 * 1.03, 0.030), (r0, 0.05), (r0 * 0.955, 0.15), (r0 * 0.975, 0.162), (r0 * 0.94, 0.175), (r0 * 0.80, 0.33), (r0 * 0.60, 0.45), (r0 * 0.36, 0.535), (r0 * 0.24, 0.555), (0, 0.558)]
    a.hollow(shape, "dv_red", n=40, dent=0.05, h=0.6)
    a.lathe([(r0 * 0.96, 0.001), (r0 * 0.90, 0.05), (0, 0.06)], (0, 0, 0), "soot", segs=28)
    for k in range(18):
        t = TAU * k / 18
        a.stud(((r0 * 1.025) * math.cos(t), (r0 * 1.025) * math.sin(t), 0.020), (math.cos(t), math.sin(t), 0.15), 0.012, STEEL)
    for k in range(6):
        t = TAU * k / 6 + 0.26
        a.weld([Vector((q * 1.004 * math.cos(t), q * 1.004 * math.sin(t), z)) for q, z in shape[3:10]], 0.0075)
    a.lathe([(r0 * 0.868, 0.262), (r0 * 0.890, 0.266), (r0 * 0.822, 0.326), (r0 * 0.800, 0.330)], (0, 0, 0), "dv_white", segs=40)

    def at(t, z, o):
        i = max(j for j in range(len(shape) - 1) if shape[j][1] <= z and j < 10)
        f = (z - shape[i][1]) / (shape[i + 1][1] - shape[i][1])
        q = shape[i][0] + (shape[i + 1][0] - shape[i][0]) * f + o
        return Vector((q * math.cos(t), q * math.sin(t), z + o * 0.4))
    for t, z, w, h, m in ((0.55, 0.09, 0.62, 0.10, "tin_dead"), (-0.85, 0.36, 0.60, 0.08, "dv_yellow")):
        a.shell(lambda u, v: at(t + (u - 0.5) * w, z + (v - 0.5) * h, 0.010), 5, 2, 0.005, m)
        for u in (0.07, 0.36, 0.64, 0.93):
            for v in (0.12, 0.88):
                a.stud(at(t + (u - 0.5) * w, z + (v - 0.5) * h, 0.013), (math.cos(t), math.sin(t), 0.35), 0.009)
    for k in range(3):                                                             # lifting eyes
        t = TAU * k / 3 + PI
        c = Vector((r0 * 0.72 * math.cos(t), r0 * 0.72 * math.sin(t), 0.375))
        n, sd = Vector((math.cos(t), math.sin(t), 0.8)).normalized(), Vector((-math.sin(t), math.cos(t), 0))
        a.tube([c + n * 0.05 * math.sin(q * PI / 6) + sd * 0.036 * math.cos(q * PI / 6) for q in range(7)], 0.0095, RUST, segs=6)
    a.cyl(0.062, 0.030, (0, 0, 0.570), "tin_dead", segs=16, bevel=0.004)
    a.tube([(0, 0.052 * math.cos(TAU * k / 16), 0.634 + 0.052 * math.sin(TAU * k / 16)) for k in range(16)], 0.0095, STEEL, segs=7, closed=True)
    a.tube([(0, 0, 0.685), (0.004, 0.003, 0.735)], 0.006, "rail", segs=6)
    a.sphere(0.011, (0.004, 0.003, 0.738), "brass", u=8, v=6)
    for s in (-1, 1):
        a.tube([(0.0, s * 0.055, 0.585), (0.0, s * 0.03, 0.60)], 0.012, "brass", segs=6)


def porthole(a, c, r, mat="dv_white"):
    """A washing machine's door for a window; it looks along +x"""
    with a.at(c, axes((0, 1, 0), (0, 0, 1), (1, 0, 0))):
        a.lathe([(r * 0.86, -0.02), (r * 1.34, -0.012), (r * 1.36, 0.008), (r * 1.22, 0.026), (r * 1.18, 0.042), (r * 1.02, 0.046), (r * 0.95, 0.026), (r * 0.90, 0.018)], (0, 0, 0), mat, segs=30)
        a.lathe([(r * 0.93, 0.020), (r * 0.8, 0.036), (r * 0.4, 0.052), (0, 0.056)], (0, 0, 0), "glass_dirty", segs=24)
        a.lathe([(r * 1.05, 0.045), (r * 1.0, 0.054), (r * 0.95, 0.044)], (0, 0, 0), "rubber", segs=24)
        for k in range(10):
            a.stud((r * 1.28 * math.cos(k * TAU / 10), r * 1.28 * math.sin(k * TAU / 10), 0.016), (0, 0, 1), 0.012, STEEL)
        for s in (-1, 1):
            a.box((0.045, 0.045, 0.026), (-r * 1.33, s * r * 0.45, 0.024), "tin_dead", bevel=0)
        a.box((0.045, 0.085, 0.024), (r * 1.20, 0, 0.050), STEEL, bevel=0.005)
        a.lathe([(r * 0.9, -0.03), (r * 0.9, -0.055), (r * 1.2, -0.05), (r * 1.2, -0.03)], (0, 0, 0), "tin_dead", segs=24)


def c06(a):
    """A piece of the cell door with a porthole in it"""
    a.box((0.026, 0.90, 0.71), (0, 0, 0.365), "cell_door", bevel=0.005)
    for y, w in ((-0.41, 0.075), (0.41, 0.075)):
        a.box((0.020, w, 0.71), (0.020, y, 0.365), "cell_door", bevel=0.004)
    for z in (0.045, 0.685):
        a.box((0.020, 0.75, 0.070), (0.020, 0, z), "cell_door", bevel=0.004)
    for k in range(8):
        for y in (-0.41, 0.41):
            a.stud((0.030, y, 0.055 + k * 0.0885), (1, 0, 0), 0.014)
    for k in range(9):
        for z in (0.045, 0.685):
            a.stud((0.030, -0.32 + k * 0.08, z), (1, 0, 0), 0.014)
    porthole(a, (0.032, -0.02, 0.375), 0.158)
    for z in (0.17, 0.56):                                                         # hinges on one side, the lock on the other
        a.box((0.014, 0.16, 0.052), (0.036, -0.37, z), RUST, bevel=0)
        a.cyl(0.020, 0.095, (0.030, -0.455, z), RUST, segs=10, bevel=0.003)
        for y in (-0.33, -0.40):
            a.stud((0.043, y, z), (1, 0, 0), 0.013, STEEL)
    a.box((0.050, 0.110, 0.20), (0.050, 0.385, 0.35), "tin_dead", bevel=0.006)
    a.tube([(0.082, 0.455, 0.39), (0.082, 0.24, 0.39)], 0.014, STEEL, segs=9)
    a.tube([(0.082, 0.37, 0.39), (0.150, 0.37, 0.39)], 0.010, STEEL, segs=7)
    a.sphere(0.018, (0.155, 0.37, 0.39), "dv_red", u=10, v=7)
    a.cyl(0.013, 0.006, (0.077, 0.385, 0.30), "soot", rot=(0, PI / 2, 0), segs=10)
    for z in (0.12, 0.60):
        a.box((0.030, 0.80, 0.050), (-0.027, 0, z), RUST, bevel=0.003)
    a.box((0.024, 0.055, 0.60), (-0.050, -0.2, 0.36), "wood_grey", rot=(0.05, 0, 0), bevel=0.004)
    a.box((0.024, 0.055, 0.60), (-0.050, 0.22, 0.36), "wood_dark", rot=(-0.04, 0, 0), bevel=0.004)


def c07(a):
    """Fuel lines: a bundle of pipes with a red wheel"""
    z = 0.155
    rows = [(0.0, 0.0, 0.047, 0.95, "dv_copper"), (0.088, 0.012, 0.040, 0.86, "tin_old"), (-0.090, 0.006, 0.042, 0.90, "primer_old"), (0.045, 0.080, 0.039, 0.92, "dv_copper"), (-0.044, 0.084, 0.041, 0.84, "tin_old"),
            (0.046, -0.080, 0.040, 0.80, "copper_old"), (-0.046, -0.082, 0.041, 0.94, "tin_dead")]
    for i, (x, dz, r, L, m) in enumerate(rows):
        o = (0.0, 0.03, -0.02, 0.0, 0.04, -0.05, 0.0)[i]
        with a.at((x, o, z + dz), (-PI / 2, 0, 0)):
            a.lathe([(r * 0.78, -L / 2 + 0.05), (r * 0.78, -L / 2), (r, -L / 2), (r, L / 2), (r * 0.78, L / 2), (r * 0.78, L / 2 - 0.05)], (0, 0, 0), m, segs=14)
            for s in (-1, 1):
                a.cyl(r * 0.80, 0.004, (0, 0, s * (L / 2 - 0.045)), "soot", segs=12)
            if i in (0, 3, 6):
                a.lathe([(r, -0.03), (r + 0.012, -0.024), (r + 0.012, 0.024), (r, 0.03)], (0, 0, (0.36, -0.37, 0.33)[i // 3]), "brass" if i == 0 else RUST, segs=14)
    a.tube([(-0.045, -0.36, z + 0.16), (-0.045, 0.22, z + 0.155), (-0.045, 0.34, z + 0.20), (-0.045, 0.36, z + 0.32), (-0.045, 0.36, z + 0.50)], 0.034, "dv_copper", segs=12, smooth_path=4)
    a.flange((-0.045, 0.36, z + 0.51), (0, 0, 1), 0.066, RUST, 6)
    a.flange((-0.045, -0.37, z + 0.16), (0, 1, 0), 0.062, RUST, 6)
    a.tube([(0.050, -0.40, z + 0.155), (0.050, 0.28, z + 0.155)], 0.028, "tin_old", segs=11)
    # the valve: a brass body on the upper pipe and the wheel in front
    c = Vector((0.05, -0.06, z + 0.17))
    a.sphere(0.062, c, "brass", scale=(1, 1.15, 1), u=14, v=9)
    for s in (-1, 1):
        a.cyl(0.050, 0.03, c + Vector((0, s * 0.075, -0.012)), "brass", rot=(PI / 2, 0, 0), segs=6)
    w = c + Vector((0.115, 0, 0.13))
    d = Vector((0.115, 0, 0.13)).normalized()
    a.tube([c, w], 0.018, "brass", segs=9)
    a.tube([w - d * 0.03, w + d * 0.035], 0.011, STEEL, segs=8)
    sx, sy = Vector((0, 1, 0)), d.cross(Vector((0, 1, 0)))
    a.tube([w + (sx * math.cos(TAU * k / 20) + sy * math.sin(TAU * k / 20)) * 0.150 for k in range(20)], 0.0165, "dv_red", segs=8, closed=True)
    for k in range(5):
        q = sx * math.cos(TAU * k / 5 + 0.3) + sy * math.sin(TAU * k / 5 + 0.3)
        a.tube([w, w + q * 0.150], 0.010, "dv_red", segs=6)
    a.cyl(0.034, 0.03, w, "dv_red", rot=turned(d), segs=12, bevel=0.004)
    for y in (-0.27, 0.22):
        loop(a, y, [(0.140, z + 0.02), (0.105, z + 0.13), (0.060, z + 0.198), (-0.05, z + 0.205), (-0.110, z + 0.12), (-0.142, z), (-0.095, z - 0.10), (-0.03, z - 0.130), (0.05, z - 0.125), (0.115, z - 0.06)], 0.012, "leather_strap" if y > 0 else "dv_rope", knot=(0.145, z + 0.03))
    a.tube([(0.155 + 0.012 * math.sin(3 * t), 0.31 + 0.085 * math.cos(t), z + 0.03 + 0.085 * math.sin(t)) for t in [TAU * k / 12 for k in range(37)]], 0.0105, "hose_old", segs=5)


def bottle(a, y, x, z, mat, L=0.80, r=0.083):
    with a.at((x, y, z), (-PI / 2, 0, 0)):
        a.lathe([(0, -L / 2), (r * 0.72, -L / 2 + 0.005), (r, -L / 2 + 0.03), (r, L * 0.24), (r * 0.82, L * 0.33), (r * 0.42, L * 0.385), (r * 0.34, L * 0.40), (r * 0.34, L * 0.43)], (0, 0, 0), mat, segs=20)
        a.cyl(0.026, 0.055, (0, 0, L * 0.455), "brass", segs=10, bevel=0.003)
        a.tube([(0, 0, L * 0.45), (0.055, 0, L * 0.45)], 0.011, "brass", segs=6)
        a.cyl(0.026, 0.012, (0, 0, L * 0.50), "dv_red", segs=8)
        a.lathe([(r * 1.002, 0.02), (r * 1.02, 0.022), (r * 1.02, 0.095), (r * 1.002, 0.097)], (0, 0, 0), "dv_yellow", segs=20)


def c08(a):
    """A cell mattress rolled up, two oxygen bottles on it"""
    L, r0, c = 0.76, 0.205, Vector((0, 0, 0.207))
    prof = lambda v: 1 - 0.10 * abs(2 * v - 1) ** 5 - sum(0.13 * math.exp(-((v - q) * L / 0.030) ** 2) for q in (0.26, 0.74))

    def skin_(u, v):
        t = u * TAU + 0.9
        r = r0 * prof(v) * (1 + 0.035 * noise.noise((math.cos(t) * 2, math.sin(t) * 2, v * 5))) + 0.030 * max(0, (u - 0.90) / 0.10) ** 0.7
        return c + Vector((r * math.cos(t), (v - 0.5) * L, r * math.sin(t)))
    a.sheet(skin_, [k / 26 for k in range(27)] , [0, 0.03, 0.10, 0.18, 0.22, 0.26, 0.30, 0.34, 0.5, 0.66, 0.70, 0.74, 0.78, 0.82, 0.90, 0.97, 1], "dv_mattress")
    for s in (-1, 1):                                                              # the ends: one can count the turns
        def end(u, v):
            t = u * TAU + 0.9
            r = r0 * prof(0 if s < 0 else 1) * v + (0.030 * max(0, (u - 0.90) / 0.10) ** 0.7 if v == 1 else 0)
            f = (r / 0.066 - u) % 1.0
            return c + Vector((r * math.cos(t), s * (L / 2 - (0.026 if min(f, 1 - f) < 0.16 else 0.0) + 0.010 * math.sin(PI * f)), r * math.sin(t)))
        a.sheet(end, [k / 26 for k in range(27)], [0.02] + [k / 14 for k in range(1, 15)], "dv_mattress")
    z = 2 * r0 + 0.065
    bottle(a, 0.0, 0.092, z, "dv_green_p")
    bottle(a, 0.03, -0.092, z + 0.004, "dv_drum")
    for y in (-0.198, 0.182):
        pts = [(0.183, 0.215), (0.183, 0.30), (0.188, z), (0.15, z + 0.075), (0.09, z + 0.098), (0.0, z + 0.092), (-0.09, z + 0.100), (-0.15, z + 0.075), (-0.190, z), (-0.183, 0.30), (-0.183, 0.21), (-0.13, 0.075), (0, 0.022), (0.13, 0.075)]
        loop(a, y, pts, 0.013, "dv_rope" if y < 0 else "leather_strap", knot=(0.192, 0.33))


def c09(a):
    """A tank: one blue drum, its funnel cap and a chain"""
    r, h, z0, sd = 0.238, 0.50, 0.015, 4.2
    ps = [0, 0.012, 0.03, 0.15, 0.29, 0.315, 0.34, 0.365, 0.39, 0.5, 0.63, 0.655, 0.68, 0.705, 0.73, 0.85, 0.97, 0.988, 1.0]
    ex = {0: 0.010, 0.012: 0.014, 0.315: 0.010, 0.34: 0.016, 0.365: 0.010, 0.655: 0.010, 0.68: 0.016, 0.705: 0.010, 0.988: 0.014, 1.0: 0.010}

    def fn(u, v):
        t = u * TAU
        q = r + ex.get(v, 0) - (0 if v in ex else 0.045 * max(0, noise.noise((math.cos(t) * 1.3 + sd, math.sin(t) * 1.3, v * 2.2)) - 0.08))
        return Vector((q * math.cos(t), q * math.sin(t), z0 + h * v))
    a.sheet(fn, [k / 32 for k in range(33)], ps, "dv_drum", closed=True)
    a.lathe([(0, z0 + 0.006), (r - 0.005, z0 + 0.006), (r + 0.010, z0)], (0, 0, 0), "dv_drum", segs=32)
    a.lathe([(r * 1.03, z0 + h - 0.005), (r * 1.05, z0 + h + 0.010), (r * 0.94, z0 + h + 0.035), (r * 0.42, z0 + h + 0.130), (0.046, z0 + h + 0.150), (0.042, z0 + h + 0.205), (0.055, z0 + h + 0.212), (0.055, z0 + h + 0.226), (0, z0 + h + 0.226)], (0, 0, 0), "tin_old", segs=28)
    for k in range(10):
        t = TAU * k / 10
        a.stud((r * 0.99 * math.cos(t), r * 0.99 * math.sin(t), z0 + h + 0.024), (math.cos(t) * 0.5, math.sin(t) * 0.5, 1), 0.012)
    a.weld([Vector((r * 0.70 * math.cos(0.4), r * 0.70 * math.sin(0.4), z0 + h + 0.082)), Vector((r * 1.0 * math.cos(0.3), r * 1.0 * math.sin(0.3), z0 + h + 0.028))], 0.009)
    a.tube([(0.262 * math.cos(TAU * k / 30), 0.262 * math.sin(TAU * k / 30), z0 + 0.10) for k in range(30)], 0.010, RUST, segs=5, closed=True)
    n = 18
    zc = lambda t: z0 + 0.250 + 0.035 * math.sin(t * 1.0 + 0.6)
    ring = [Vector((0.258 * math.cos(TAU * k / n), 0.258 * math.sin(TAU * k / n), zc(TAU * k / n))) for k in range(n)]
    for i, (p, q) in enumerate(zip(ring, ring[1:] + ring[:1])):                    # the links stand and lie by turns
        d, m = (q - p).normalized(), Vector((p.x + q.x, p.y + q.y, 0)).normalized()
        x = UP if i % 2 else m
        c = (p + q) / 2
        a.tube([c + d * 0.060 * math.cos(k * TAU / 10) + x * 0.026 * math.sin(k * TAU / 10) for k in range(10)], 0.0095, STEEL if i % 3 else RUST, segs=5, closed=True)
    c = Vector((0.262, 0.05, zc(0.2) - 0.02))
    a.chain(c, c + Vector((0.004, 0.01, -0.21)), link=0.075, r=0.0085, seg=8)
    for s in (-1, 1):                                                              # the ears it hangs from on the rocket
        a.box((0.10, 0.145, 0.014), (0, s * 0.310, z0 + 0.40), RUST, bevel=0)
        a.box((0.10, 0.014, 0.12), (0, s * 0.247, z0 + 0.40), RUST, bevel=0)
        a.beam((0, s * 0.255, z0 + 0.33), (0, s * 0.365, z0 + 0.395), 0.012, 0.05, RUST, up=(1, 0, 0), bevel=0)
        for x in (-0.03, 0.03):
            a.stud((x, s * 0.345, z0 + 0.407), (0, 0, 1), 0.014, STEEL)
    a.cyl(0.026, 0.055, (0.255, -0.09, z0 + 0.055), "brass", rot=(0, PI / 2, 0), segs=10, bevel=0.003)
    a.tube([(0.270, -0.09, z0 + 0.055), (0.277, -0.09, z0 + 0.012)], 0.015, "brass", segs=8)
    a.box((0.012, 0.075, 0.018), (0.272, -0.09, z0 + 0.095), "dv_red", bevel=0.003)


def c10(a):
    """A small engine: a hammered bell under the cast block"""
    bell = [(0.262, 0.0), (0.268, 0.012), (0.235, 0.075), (0.190, 0.150), (0.140, 0.225), (0.102, 0.290), (0.090, 0.330)]

    def fn(u, v):
        f = v * (len(bell) - 1)
        i = min(len(bell) - 2, int(f))
        r, z = [bell[i][j] + (bell[i + 1][j] - bell[i][j]) * (f - i) for j in (0, 1)]
        t = u * TAU
        r += 0.008 * noise.noise((math.cos(t) * 4.0, math.sin(t) * 4.0, z * 22)) * (1 - v * 0.5)
        return Vector((r * math.cos(t), r * math.sin(t), z))
    a.density = 1.2
    a.sheet(fn, [k / 36 for k in range(37)], [k / 12 for k in range(13)], "dv_copper", closed=True)
    a.lathe([(0.250, 0.004), (0.215, 0.090), (0.12, 0.23), (0, 0.24)], (0, 0, 0), "soot", segs=24)
    a.density = 1.0
    for z, r in ((0.010, 0.270), (0.115, 0.216), (0.215, 0.150)):
        a.tube([(r * math.cos(k * TAU / 26), r * math.sin(k * TAU / 26), z) for k in range(26)], 0.0105, RUST, segs=6, closed=True)
    a.cyl(0.125, 0.035, (0, 0, 0.340), "iron_cast", segs=18, bevel=0.005)
    for k in range(8):
        a.stud((0.108 * math.cos(k * TAU / 8), 0.108 * math.sin(k * TAU / 8), 0.357), (0, 0, 1), 0.012, STEEL)
    a.box((0.27, 0.56, 0.215), (0, 0, 0.460), "iron_cast", bevel=0.014)
    for z in (0.40, 0.44, 0.48):
        for s in (-1, 1):
            a.box((0.012, 0.50, 0.014), (s * 0.138, 0, z), "iron_cast", bevel=0)
    for s in (-1, 1):
        a.box((0.115, 0.52, 0.075), (s * 0.078, 0, 0.595), "dv_red", bevel=0.012, rot=(0, s * 0.30, 0))
        for k in range(4):
            y = -0.195 + k * 0.13
            a.stud((s * 0.088, y, 0.636), (s * 0.3, 0, 1), 0.012, STEEL)
            a.tube([(s * 0.13, y, 0.525), (s * 0.215, y, 0.515), (s * 0.235, y * 0.85, 0.43), (s * 0.165, y * 0.45, 0.33), (s * 0.09, y * 0.3, 0.29)], 0.0195, RUST, segs=8, smooth_path=3)
            a.stud((s * 0.215, y, 0.532), (0, 0, 1), 0.011, STEEL)
    a.cyl(0.115, 0.055, (0, 0, 0.690), "tin_old", segs=20, bevel=0.006)              # the air filter
    a.cyl(0.060, 0.05, (0, 0, 0.645), "tin_dead", segs=12)
    a.cyl(0.014, 0.03, (0, 0, 0.728), STEEL, segs=6)
    c = Vector((0, 0.305, 0.455))                                                  # belt wheels and a fan at one end
    a.cyl(0.082, 0.030, c, RUST, rot=(PI / 2, 0, 0), segs=20, bevel=0.004)
    a.cyl(0.042, 0.030, c + Vector((0.065, 0, 0.100)), RUST, rot=(PI / 2, 0, 0), segs=14, bevel=0.003)
    a.tube([c + Vector(p) for p in ((-0.084, 0, 0.0), (-0.055, 0, 0.066), (0.035, 0, 0.136), (0.085, 0, 0.140), (0.108, 0, 0.095), (0.080, 0, -0.02), (0.045, 0, -0.072), (0.0, 0, -0.086), (-0.055, 0, -0.064))], 0.008, "rubber", segs=5, closed=True)
    for k in range(4):
        with a.at(c + Vector((0, 0.030, 0)), (0, k * PI / 2 + 0.3, 0)):
            a.box((0.130, 0.004, 0.052), (0.085, 0, 0), "dv_yellow", rot=(0.45, 0, 0), bevel=0)
    a.cyl(0.022, 0.05, c + Vector((0, 0.025, 0)), STEEL, rot=(PI / 2, 0, 0), segs=8)
    a.cyl(0.050, 0.13, (0.075, -0.315, 0.45), "dv_drum", rot=(PI / 2, 0, 0), segs=14, bevel=0.005)
    for s, m in ((0, "dv_red"), (1, "rubber"), (2, "dv_yellow")):
        a.tube([(0.03 - 0.03 * s, -0.28, 0.52), (0.05 - 0.05 * s, -0.33, 0.58), (0.05 - 0.05 * s, -0.24, 0.655), (0.03 - 0.03 * s, -0.17, 0.665)], 0.006, m, segs=5, smooth_path=3)


def c11(a):
    """The helm: television, steering wheel, clocks and the green board with the chip"""
    a.box((0.40, 0.92, 0.026), (-0.02, 0, 0.018), "ply", bevel=0.004)
    for y in (-0.36, 0.36):
        a.box((0.40, 0.05, 0.010), (-0.02, y, 0.003), "wood_dark", bevel=0)
    c = Vector((-0.02, -0.205, 0.245))
    a.box((0.36, 0.46, 0.42), c, "wood_dark", bevel=0.018, segs=2)
    a.box((0.020, 0.325, 0.325), c + Vector((0.182, -0.045, 0.010)), "plastic_old", bevel=0.010)
    a.shell(lambda u, v: c + Vector((0.192 + 0.022 * (1 - (2 * u - 1) ** 2) * (1 - (2 * v - 1) ** 2), -0.045 + (u - 0.5) * 0.275, 0.010 + (v - 0.5) * 0.255)), 8, 7, 0.004, "dv_screen")
    a.tube([c + Vector((0.200 + 0.012 * math.sin(PI * k / 10), -0.155 + 0.022 * k, -0.075 + 0.17 * math.sqrt(k / 10))) for k in range(11)], 0.0035, "tk_green", segs=4)
    for i in range(3):
        a.cyl(0.020, 0.022, c + Vector((0.190, 0.175, 0.135 - i * 0.060)), "plastic_old", rot=(0, PI / 2, 0), segs=12, bevel=0.003)
    for i in range(5):
        a.box((0.006, 0.075, 0.007), c + Vector((0.182, 0.175, -0.075 - i * 0.020)), "soot", bevel=0)
    for s in (-1, 1):
        a.tube([c + Vector((-0.05, 0.02 * s, 0.21)), c + Vector((-0.06, 0.20 * s + 0.02, 0.49))], 0.0045, STEEL, segs=5)
        a.sphere(0.010, c + Vector((-0.06, 0.20 * s + 0.02, 0.492)), STEEL, u=7, v=5)
    a.cyl(0.040, 0.022, c + Vector((-0.05, 0, 0.215)), "plastic_old", segs=12)
    # the dashboard on the other half
    with a.at((-0.03, 0.245, 0.0), (0, -0.16, 0)):
        a.box((0.022, 0.40, 0.56), (0, 0, 0.315), "tin_roof", bevel=0.004)
        for y, z in ((-0.18, 0.06), (0.18, 0.06), (-0.18, 0.57), (0.18, 0.57)):
            a.stud((0.012, y, z), (1, 0, 0), 0.012, STEEL)
        for y, r, h in ((-0.115, 0.058, 0.7), (0.020, 0.058, 2.2), (0.135, 0.042, 1.4)):
            a.gauge((0.030, y, 0.515), axes((0, 1, 0), (0, 0, 1), (1, 0, 0)), r, h, "brass")
        with a.at((0.018, 0.105, 0.135), axes((0, 1, 0), (0, 0, 1), (1, 0, 0)) @ R(0.10, 4, "Z")):   # the chip
            a.box((0.185, 0.135, 0.006), (0, 0, 0), "board_green", bevel=0)
            a.box((0.056, 0.056, 0.012), (-0.030, 0.008, 0.009), "rubber", bevel=0)
            a.box((0.026, 0.026, 0.004), (-0.030, 0.008, 0.016), STEEL, bevel=0)
            for k in range(5):
                for s in (-1, 1):
                    a.box((0.005, 0.012, 0.004), (-0.051 + k * 0.0105, 0.008 + s * 0.034, 0.005), "brass", bevel=0)
            for k, m in enumerate(("dv_drum", "dv_red", STEEL)):
                a.cyl(0.0085, 0.026, (0.030 + k * 0.022, 0.040, 0.016), m, segs=8)
            a.box((0.075, 0.014, 0.012), (0.045, -0.045, 0.008), "plastic_old", bevel=0)
            for k in range(3):
                a.box((0.030, 0.012, 0.007), (0.050, -0.010 - 0.0 + k * 0.016 - 0.012, 0.006), "rubber", bevel=0)
    w = Vector((0.155, 0.235, 0.300))                                              # the wheel, big and in front
    d = Vector((0.90, 0, 0.42)).normalized()
    sx, sy = Vector((0, 1, 0)), d.cross(Vector((0, 1, 0)))
    a.tube([w - d * 0.20, w], 0.020, RUST, segs=9)
    a.tube([w + (sx * math.cos(TAU * k / 26) + sy * math.sin(TAU * k / 26)) * 0.168 for k in range(26)], 0.0155, "rubber", segs=8, closed=True)
    for k in range(3):
        q = sx * math.cos(TAU * k / 3 + PI / 6 + 0.12) + sy * math.sin(TAU * k / 3 + PI / 6 + 0.12)
        a.beam(w, w + q * 0.165, 0.030, 0.008, "tin_old", up=d, bevel=0)
    a.cyl(0.042, 0.030, w + d * 0.004, "dv_red", rot=turned(d), segs=16, bevel=0.007)
    a.lathe([(0.0165, -0.05), (0.022, -0.045), (0.022, 0.045), (0.0165, 0.05)], w + sx * 0.168, "tape_grey", rot=turned(sy), segs=8)
    for i, m in enumerate(("cloth_red", "dv_yellow", "dv_drum")):
        a.tube([(0.0, 0.13 + i * 0.03, 0.14), (0.05, 0.08 + i * 0.03, 0.055 + 0.01 * i), (0.10, 0.02, 0.040 + 0.012 * i), (0.05, 0.012, 0.10 + 0.03 * i)], 0.0055, m, segs=5, smooth_path=4)


def c12(a):
    """A side thruster, the lorry battery and its two leads"""
    c = Vector((0.0, -0.225, 0.0))
    a.lathe([(0.205, 0.002), (0.222, 0.0), (0.224, 0.016), (0.206, 0.075), (0.160, 0.190), (0.112, 0.300), (0.100, 0.330)], c, "steel_dark", segs=30)
    a.lathe([(0.205, 0.003), (0.190, 0.080), (0.10, 0.26), (0, 0.27)], c, "soot", segs=26)
    for z, r in ((0.022, 0.226), (0.105, 0.199), (0.215, 0.153)):
        a.tube([c + Vector((r * math.cos(k * TAU / 24), r * math.sin(k * TAU / 24), z)) for k in range(24)], 0.0105, RUST, segs=6, closed=True)
    a.cyl(0.100, 0.150, c + UP * 0.395, "iron_cast", segs=18, bevel=0.008)
    a.cyl(0.155, 0.032, c + UP * 0.480, RUST, segs=20, bevel=0.004)
    for k in range(8):
        a.stud(c + Vector((0.128 * math.cos(k * TAU / 8), 0.128 * math.sin(k * TAU / 8), 0.496)), (0, 0, 1), 0.014, STEEL)
    for k in range(3):
        b = TAU * k / 3 + 0.2
        e = Vector((math.cos(b), math.sin(b), 0))
        a.tube([c + e * 0.09 + UP * 0.40, c + e * 0.185 + UP * 0.43, c + e * 0.195 + UP * 0.54, c + e * 0.10 + UP * 0.63, c + e * 0.03 + UP * 0.66], 0.0175, "dv_copper", segs=8, smooth_path=3)
    a.cyl(0.050, 0.080, c + UP * 0.665, "brass", segs=12, bevel=0.005)
    a.cyl(0.022, 0.05, c + UP * 0.715, STEEL, segs=6)
    q = Vector((-0.02, 0.265, 0.0))
    a.box((0.24, 0.38, 0.022), q + UP * 0.012, "wood_grey", bevel=0.004)
    with a.at(q + UP * 0.024, (0, 0, PI / 2 + 0.05)):
        a.box((0.345, 0.20, 0.215), (0, 0, 0.108), "rubber", bevel=0.008)
        a.box((0.350, 0.205, 0.030), (0, 0, 0.175), "tin_dead", bevel=0.003)
        a.box((0.335, 0.190, 0.016), (0, 0, 0.222), "plastic_old", bevel=0.004)
        for k in range(6):
            a.cyl(0.014, 0.016, (-0.125 + k * 0.05, 0.045, 0.236), "dv_red", segs=8)
        a.box((0.185, 0.005, 0.090), (0.0, -0.102, 0.085), "dv_yellow", bevel=0)
        a.tube([(-0.145, 0.0, 0.225), (-0.11, 0.0, 0.315), (0.11, 0.0, 0.315), (0.145, 0.0, 0.225)], 0.010, "dv_rope", segs=6, smooth_path=3)
    for s, m in ((-1, "cloth_red"), (1, "rubber")):                                # the leads: from the poles over the thruster's flange
        p = q + Vector((0.055, s * 0.120, 0.250))
        a.cyl(0.016, 0.034, p, STEEL, segs=10)
        a.box((0.055, 0.032, 0.040), p + UP * 0.022, "dv_copper", rot=(0, 0.2, 0.3 * s), bevel=0.004)
        a.box((0.075, 0.020, 0.024), p + Vector((0.045, 0, 0.050)), m, rot=(0, -0.45, 0.3 * s), bevel=0.004)
        e = c + Vector((0.105 + 0.02 * s, 0.09 + 0.05 * s, 0.520))
        a.box((0.032, 0.060, 0.036), e, "dv_copper", rot=(0.3, 0, 0.5), bevel=0.004)
        a.box((0.024, 0.080, 0.024), e + Vector((0.01, 0.050, 0.030)), m, rot=(0.6, 0, 0.2), bevel=0.004)
        a.tube([p + Vector((0.075, 0, 0.066)), p + Vector((0.165, -0.01, 0.04)), p + Vector((0.205 + 0.02 * s, -0.05, -0.12)), Vector((0.225, 0.06 + 0.04 * s, 0.05)), Vector((0.235 + 0.015 * s, -0.02 + 0.05 * s, 0.26)), e + Vector((0.055, 0.12, 0.10)), e + Vector((0.012, 0.085, 0.052))], 0.0115, m, segs=7, smooth_path=5)


CARGO = (c01, c02, c03, c04, c05, c06, c07, c08, c09, c10, c11, c12)


def ticking(mat, colour, pitch):
    """Stripes round the roll"""
    def mask(n, pos):
        y = n("ShaderNodeSeparateXYZ", {0: pos}, 1)
        s = n("ShaderNodeMath", {0: n("ShaderNodeMath", {0: y, 1: TAU / pitch}, operation="MULTIPLY")}, operation="SINE")
        return n("ShaderNodeMapRange", {"Value": s, "From Min": 0.45, "From Max": 0.65, "To Max": 0.75})
    overlay(mat, colour, mask)


def exported(s, name, items):
    """road.Parts.export with this script's report"""
    ob = s.export(name, items, show=False)
    co = [v.co for v in ob.data.vertices]
    print("[G216] %s: %d tris, slots %s, Unreal cm x %.1f..%.1f y %.1f..%.1f z %.1f..%.1f" % (
        name, sum(len(p.vertices) - 2 for p in ob.data.polygons), [m.name for m in ob.data.materials], *(100 * f(k * c[i] for c in co) for i, k in ((0, 1), (1, -1), (2, 1)) for f in (min, max))))
    return ob


def cargo():
    bpy.ops.wm.read_factory_settings(use_empty=True)
    Part.lite = 2
    style("dv_mattress", like="cloth_canvas", a="#B8AE98", b="#978C78", under="#CEC6B4", bump=0.4)
    rk._YOUNG += ("dv_mattress",)
    a = Detail("RocketCargo", 716)
    for i, fn in enumerate(CARGO):
        a.begin("c%02d" % (i + 1))
        a.rng, a.density = random.Random(7160 + i), 1.0
        fn(a)
    ticking("dv_mattress", "#3F5C7C", 0.075)
    a.bake(int(4096 * Q), 24 if Q == 1 else 6)
    see(a)
    obs = [exported(a, "SM_RocketCargo_%02d" % (i + 1), [("c%02d" % (i + 1), None)]) for i in range(12)]
    for i, o in enumerate(obs):
        o.location = (0, (i % 4 - 1.5) * 1.15, (2 - i // 4) * 1.0)
        o.rotation_euler = (0, 0, 0.35)
    picture("cargo_front", obs, (7.4, 0, 1.75), (0, 0, 1.35), 38, (1400, 1000))
    for o in obs:
        o.rotation_euler = (0, 0, 0.35 + PI)
    picture("cargo_back", obs, (7.4, 0, 1.75), (0, 0, 1.35), 38, (1400, 1000))
    if "near" in ARG:
        for i in [int(k) - 1 for k in ARG["near"].split(",")]:
            obs[i].location, obs[i].rotation_euler = (0, 0, 0), (0, 0, 0)
            picture("cargo_%02d" % (i + 1), [obs[i]], (1.05, 0.35, 0.95), (0, 0, 0.33), 58, (900, 700))


# ---- 6: the load under the helicopter ------------------------------------------------------------------------------------------
def pallet(a):
    ms = ("wood_grey", "wood_weathered", "wood_dark", "wood_grey", "wood_pale", "wood_weathered", "wood_grey", "wood_dark", "wood_weathered")
    for i, m in enumerate(ms):
        y, w = -0.7575 + i * 0.1894, 0.178 + a.u(-0.008, 0.004)
        L = 1.70 - (0.0, 0.03, 0.01, 0.05, 0.0, 0.02, 0.06, 0.01, 0.0)[i]
        a.box((L, w, 0.045), (a.u(-0.01, 0.01), y, 0.1375), m, rot=(0, 0, a.u(-0.004, 0.004)), bevel=0.006)
        for x in (-0.74, 0.0, 0.74):
            for s in (-1, 1):
                a.stud((x + a.u(-0.01, 0.01), y + s * 0.045, 0.161), (0, 0, 1), 0.010)
    a.density = 0.6                                                                # hidden under the boards: the picture's room goes to the cloths
    for x in (-0.74, 0.0, 0.74):
        a.box((0.115, 1.68, 0.090), (x, 0, 0.070), "wood_dark", bevel=0.006)
    for y in (-0.76, 0.0, 0.76):
        a.box((1.68, 0.12, 0.025), (0, y, 0.0125), "wood_dark", bevel=0)
    a.density = 1.0
    for sx in (-1, 1):
        for sy in (-1, 1):
            c = Vector((sx * 0.735, sy * 0.735, 0.163))                              # an iron plate, a ring in it, a sling that lies there
            a.box((0.20, 0.20, 0.008), c, RUST, bevel=0)
            for k in range(4):
                b = k * PI / 2 + PI / 4
                a.stud(c + Vector((0.112 * math.cos(b), 0.112 * math.sin(b), 0.004)), (0, 0, 1), 0.012, STEEL)
            d = Vector((-sx, -sy, 0)).normalized()
            e = Vector((-d.y, d.x, 0))
            a.box((0.030, 0.030, 0.035), c + UP * 0.012, RUST, rot=(0, 0, PI / 4), bevel=0)
            o = c + d * 0.055 + UP * 0.016
            a.tube([o + (d * math.cos(TAU * k / 12) + e * math.sin(TAU * k / 12)) * 0.062 for k in range(12)], 0.011, STEEL, segs=6, closed=True)
            p = o + d * 0.062
            pts = [p, p + d * 0.12 + e * 0.05, p + d * 0.27 - e * 0.05, p + d * 0.40 + e * 0.10 * sx, p + d * 0.36 + e * 0.24 * sx, p + d * 0.20 + e * 0.26 * sx, p + d * 0.13 + e * 0.40 * sx]
            a.tube([q + UP * 0.004 for q in pts], 0.015, "dv_rope", segs=6, smooth_path=4)
            a.sphere(0.026, p + UP * 0.006, "dv_rope", scale=(1, 1, 0.8), u=8, v=5)
            a.lash(pts[-1] + UP * 0.004, pts[-1] - pts[-2], 0.014, turns=2, rr=0.007, mat="dv_rope")
    a.box((0.34, 0.15, 0.006), (0.22, -0.38, 0.1635), "tin_old", rot=(0, 0, 0.05), bevel=0)
    for x in (0.08, 0.36):
        for y in (-0.43, -0.33):
            a.stud((x, y, 0.166), (0, 0, 1), 0.010)


def cloth(a, fn, us, vs, mat, hole=None, outward=None):
    """Part.sheet with its front to the outside. All cloths here run round the load with u and from the top to the rim with v, and du x dv
    of that is the INSIDE: the bake then takes the occlusion there, and a patch 16 mm over the cloth came out pitch black (G-302)."""
    n = len(a.bm.faces)
    a.sheet(fn, us[::-1], vs, mat, hole=hole)
    a.bm.faces.ensure_lookup_table()
    bad = 0
    for f in a.bm.faces[n:]:
        f.normal_update()
        c = a.frame.inverted() @ f.calc_center_median()
        bad += f.normal.dot(outward(c)) < -0.2
    if bad > 0.15 * (len(a.bm.faces) - n):
        raise RuntimeError("%s: %d of %d faces of a cloth look inside" % (mat, bad, len(a.bm.faces) - n))


NET = [(0.045, 1.185), (0.16, 1.150), (0.38, 1.125), (0.64, 1.095), (0.84, 1.030), (0.935, 0.900), (0.945, 0.66), (0.935, 0.42), (0.955, 0.20), (0.985, 0.060), (1.035, 0.004)]
NETS, SLANT = 14, 0.40                                                             # ropes each way, how far round they run


def net(a):
    def base(u, v, lift=0.0):
        t = u * TAU + 0.05
        f = min(0.99999, v) * (len(NET) - 1)
        i = int(f)
        q, z = (NET[i][j] + (NET[i + 1][j] - NET[i][j]) * (f - i) for j in (0, 1))
        c, s = math.cos(t), math.sin(t)
        r = 0.845 / (abs(c) ** 5 + abs(s) ** 5) ** (1 / 5) * q
        r = min(r, 0.875 / max(abs(c), abs(s)) * q ** 0.3)
        w = min(1, q * 1.3)
        lump = 0.075 * noise.noise((c * q * 1.7 + 3, s * q * 1.7, z * 1.6)) + 0.022 * noise.noise((c * 5, s * 5, z * 5))
        r += w * min(0.0, lump - 0.02) * (0.3 if v > 0.95 else 1.0)
        z += (0.06 * noise.noise((c * q * 2.2, s * q * 2.2, 7)) if 0.1 < v < 0.5 else 0)
        n = Vector((c * min(1, z < 1.0), s * min(1, z < 1.0), 0.25 if z < 1.0 else 1.0)).normalized()
        return Vector((r * c, r * s, max(0.0, z))) + n * lift

    def skin(u, v, lift=0.0):
        """The cloth itself: it swells between the ropes, is drawn in under them and hangs in folds at the foot"""
        x = SLANT * max(0.0, v) ** 0.8
        p, q = (abs(math.sin(PI * NETS * (u + k * x))) for k in (-1, 1))
        t = u * TAU
        fold = noise.noise((math.cos(t) * 9, math.sin(t) * 9, v * 2.5 + 4))
        k = min(1.0, max(0.0, (v - 0.08) / 0.12)) * min(1.0, (1.0 - v) / 0.06)
        return base(u, v, lift + k * (0.030 * (p * q) ** 0.6 - 0.014 - 0.022 * abs(fold) * (0.35 + 0.9 * v)))
    out = lambda c: Vector((c.x, c.y, 2.5 * max(0.0, c.z - 0.85)))
    U, W = 84, 26
    us, vs = [k / U for k in range(U + 1)], [k / W for k in range(W + 1)]
    SEAMS = (6 / 40, 17 / 40, 26 / 40, 32 / 40)
    LOW = 7 / 20                                                                   # the blue cloth begins here

    def which(u, v):                                                               # three cloths sewn together
        return "dv_greencloth" if SEAMS[0] <= u < SEAMS[1] else "dv_blue" if SEAMS[2] <= u < SEAMS[3] and v > LOW else "dv_canvas"
    us, vs = sorted(set(us) | set(SEAMS)), sorted(set(vs) | {LOW})
    a.density = 1.5
    for m in ("dv_canvas", "dv_greencloth", "dv_blue"):
        cloth(a, skin, us, vs, m, hole=lambda u, v: which(u, v) != m, outward=out)
    for u0, u1, v0, v1, m in ((0.03, 0.10, 0.56, 0.74, "dv_greencloth"), (0.52, 0.60, 0.66, 0.86, "cloth_red"), (0.22, 0.29, 0.60, 0.76, "dv_canvas"), (0.86, 0.95, 0.24, 0.40, "dv_blue")):
        rag = lambda u, v: (u0 + (u1 - u0) * (u + 0.05 * noise.noise((v * 4, u0 * 50, 1))), v0 + (v1 - v0) * (v + 0.05 * noise.noise((u * 4, u0 * 50, 5))))
        a.density = 1.5
        cloth(a, lambda u, v: skin(*rag(u, v), 0.007 - 0.006 * (max(abs(u - 0.5), abs(v - 0.5)) > 0.49)), [k / 8 for k in range(9)], [k / 8 for k in range(9)], m, outward=out)
        a.density = 0.35
        for i in range(5):                                                         # sewn on by hand
            t = (i + 0.5) / 5
            for (x0, y0), (x1, y1) in (((t, 0.10), (t + 0.03, -0.07)), ((t, 0.90), (t - 0.03, 1.07)), ((0.10, t), (-0.07, t + 0.03)), ((0.90, t), (1.07, t - 0.03))):
                a.tube([skin(*rag(x0, y0), 0.010), skin(*rag(x1, y1), 0.006)], 0.0042, "dv_rope", segs=3)
    for u0, m in zip(SEAMS, ("dv_greencloth", "dv_canvas", "dv_blue", "dv_canvas")):   # a hem over every join, and its stitches
        top = LOW if u0 in SEAMS[2:] else 0.10
        rows = [top + (0.985 - top) * k / 16 for k in range(17)]
        a.density = 1.2
        cloth(a, lambda u, v: skin(u0 + (u - 0.5) * 0.013, v, (0.001, 0.009, 0.009, 0.001)[round(u * 3)]), [0, 1 / 3, 2 / 3, 1], rows, m, outward=out)
        a.density = 0.35
        for i in range(12):
            v = top + 0.03 + (0.94 - top) * i / 12
            a.tube([skin(u0 - 0.0065, v, 0.006), skin(u0, v + 0.008, 0.0125), skin(u0 + 0.0065, v + 0.016, 0.006)], 0.0042, "dv_rope", segs=3)
    a.density = 1.2
    cloth(a, lambda u, v: skin(SEAMS[2] + (SEAMS[3] - SEAMS[2]) * u, LOW + (v - 0.5) * 0.030, (0.001, 0.009, 0.009, 0.001)[round(v * 3)]), [k / 10 for k in range(11)], [0, 1 / 3, 2 / 3, 1], "dv_blue", outward=out)
    a.density = 0.35
    for s in (-1, 1):                                                              # the net's two ways, crossing on the cloth
        for k in range(NETS):
            a.tube([base((k / NETS + s * (SLANT * v ** 0.8)) % 1.0, v, 0.016 if s > 0 else 0.024) for v in [0.10 + 0.87 * i / 13 for i in range(14)]], 0.0135, "dv_rope", segs=5)
    a.tube([base(k / 32, 0.965, 0.018) for k in range(32)], 0.019, "dv_rope", segs=5, closed=True)
    a.density = 1.0
    a.lathe([(0.05, 1.135), (0.085, 1.150), (0.060, 1.168), (0.080, 1.185), (0.045, 1.196)], (0, 0, 0), "dv_rope", segs=12)
    a.density = 0.35
    for k in range(4):                                                             # two thick ropes over all of it, from corner to corner
        a.tube([base(k / 4 + 0.117 + 0.006 * math.sin(9 * v), v, 0.036) for v in [0.08 + 0.89 * q / 12 for q in range(13)]], 0.021, "dv_rope", segs=6)
    a.density = 1.0


def weathered(mat, pale, dirt):
    """Cloth that lay in sun and rain: bleached fields, stains with an edge, fine creases in its relief"""
    noise_ = lambda n, pos, k, scale, detail=5.0: n("ShaderNodeTexNoise", {"Vector": n("ShaderNodeVectorMath", {0: pos, 1: k}, operation="MULTIPLY"), "Scale": scale, "Detail": detail, "Roughness": 0.6})
    span = lambda n, v, lo, hi, top: n("ShaderNodeMapRange", {"Value": v, "From Min": lo, "From Max": hi, "To Max": top})
    overlay(mat, pale, lambda n, pos: span(n, noise_(n, pos, (1, 1, 1), 2.6), 0.48, 0.66, 0.55))
    overlay(mat, dirt, lambda n, pos: span(n, noise_(n, pos, (1.0, 1.0, 0.55), 4.2, 9.0), 0.585, 0.612, 0.42))
    nt = kit._material(mat).node_tree
    b = next(x for x in nt.nodes if x.type == "BUMP")
    geo = next(x for x in nt.nodes if x.type == "NEW_GEOMETRY")

    def n(t, ins, **props):
        x = nt.nodes.new(t)
        for k, v in props.items():
            setattr(x, k, v)
        for k, v in ins.items():
            nt.links.new(v, x.inputs[k]) if hasattr(v, "is_output") else setattr(x.inputs[k], "default_value", v)
        return x.outputs[0]
    h = b.inputs["Height"].links[0].from_socket
    for k, scale, deep in (((1.0, 1.0, 0.45), 5.0, 2.6), ((0.7, 0.7, 1.0), 11.0, 1.3)):    # ridged noise: long creases, short ones across
        r = n("ShaderNodeMath", {0: n("ShaderNodeMath", {0: noise_(n, geo.outputs["Position"], k, scale, 2.0), 1: 0.5}, operation="SUBTRACT")}, operation="ABSOLUTE")
        h = n("ShaderNodeMath", {0: h, 1: n("ShaderNodeMapRange", {"Value": r, "From Min": 0.0, "From Max": 0.09, "To Min": deep, "To Max": 0.0})}, operation="ADD")
    nt.links.new(h, b.inputs["Height"])


def chute_pt(u, v):
    """u: 0..1 across a gore of 30 degrees, v: 0 at the hole in the middle, 1 at the rim"""
    t = (u - 0.5) * TAU / 12
    b = 1 - (2 * u - 1) ** 2
    q = math.radians(6 + 96 * v)
    r = 1.68 * math.sin(q) * (1 + 0.035 * b * v)
    return Vector((r * math.cos(t), r * math.sin(t), 2.44 + 0.92 * math.cos(q) + 0.05 * b * math.sin(PI * min(1, v)) + (0.10 * b if v == 1 else 0)))


GORES = ("dv_canvas", "cloth_red", "dv_canvas", "dv_greencloth", "dv_mattress", "dv_blue")


def chute(a):
    a.density = 0.55
    us, vs = [k / 4 for k in range(5)], [0, 0.12, 0.27, 0.43, 0.59, 0.74, 0.87, 1.0]
    for i, m in enumerate(GORES):
        a.begin("gore%d" % i)
        cloth(a, chute_pt, us, vs, m, outward=lambda c: c - Vector((0, 0, 2.44)))
        a.tube([chute_pt(0, v) + Vector((0, 0, 0.006)) for v in vs], 0.016, "dv_rope", segs=4)
        a.tube([chute_pt(u, 1) for u in us], 0.013, "dv_rope", segs=4)
        if i in (0, 2, 3):                                                         # mended
            c, m2 = ((0.55, 0.55), "dv_blue") if i == 0 else ((0.45, 0.78), "dv_greencloth") if i == 2 else ((0.5, 0.40), "cloth_red")
            cloth(a, lambda u, v: (lambda q: q + (q - Vector((0, 0, 2.44))).normalized() * 0.008)(chute_pt(c[0] + (u - 0.5) * 0.42, c[1] + (v - 0.5) * 0.19)), [k / 4 for k in range(5)], [k / 4 for k in range(5)], m2, outward=lambda c: c - Vector((0, 0, 2.44)))
    a.begin("line")
    a.density = 0.4
    p = chute_pt(0, 1)
    a.tube([p, p * 0.62 + UP * -0.01, p * 0.30, Vector((0.012, -0.004, 0.10))], 0.0085, "dv_rope", segs=3)
    a.begin("knot")
    a.density = 1.0
    a.tube([(0.045 * math.cos(TAU * k / 12), 0, 0.045 + 0.045 * math.sin(TAU * k / 12)) for k in range(12)], 0.010, STEEL, segs=6, closed=True)
    a.lathe([(0.012, 0.075), (0.034, 0.085), (0.026, 0.105), (0.034, 0.125), (0.026, 0.145), (0.030, 0.165), (0.020, 0.18)], (0, 0, 0), "dv_rope", segs=9)
    a.begin("vent")
    a.tube([chute_pt((k % 2) * 0.5, 0) and Vector((0.180 * math.cos(TAU * k / 14), 0.180 * math.sin(TAU * k / 14), 3.360)) for k in range(14)], 0.017, "dv_rope", segs=5, closed=True)


def chute_down(a):
    def h(x, y):
        r = math.hypot(x / 1.30, y / 0.85)
        f = abs(noise.noise((x * 1.9 + 5, y * 2.6, 1.0))) * 1.1 + 0.45 * abs(noise.noise((x * 4.4, y * 5.0 + 2, 3)))
        return max(0.0, 0.30 * (1 - r ** 2.4)) * (0.10 + 1.9 * f) + 0.006

    def fn(u, v):
        t = u * TAU
        k = 1 - 0.13 * abs(noise.noise((math.cos(t) * 2.4, math.sin(t) * 2.4, 9))) - 0.05 * (0.5 + 0.5 * math.sin(12 * t))
        x, y = 1.30 * k * v * math.cos(t) + 0.10 * (1 - v), 0.85 * k * v * math.sin(t) - 0.06 * (1 - v)
        s = 0.05 * noise.noise((x * 3, y * 3, 5)) * v * (1 - v) * 4
        z = min(0.262, h(x + s, y - s) + 0.075 * math.sin(PI * v) * (1 - abs(math.cos(6 * t))) ** 0.7)
        return Vector((x + s, y - s, z if v < 0.97 else 0.004))
    N = 48
    us, vs = [k / N for k in range(N + 1)], [0.03, 0.12, 0.22, 0.32, 0.42, 0.52, 0.62, 0.72, 0.81, 0.90, 1.0]
    a.density = 0.6
    for i, m in enumerate(sorted(set(GORES))):
        cloth(a, fn, us, vs, m, hole=lambda u, v: GORES[int(u * 12) % 6] != m, outward=lambda c: UP)
    a.density = 0.4
    for k in range(12):
        a.tube([fn(k / 12, v) + UP * 0.008 for v in vs[:-1]] + [fn(k / 12, 0.97) + UP * 0.012], 0.013, "dv_rope", segs=4)
    for k, w in ((1, 0.7), (3, -0.6), (6, 0.8), (8, -0.8), (10, 0.6)):               # lines lying about, inside the outline's box
        p = fn(k / 12, 1.0)
        q = Vector((max(-1.26, min(1.26, p.x * 0.7 + w * 0.5)), math.copysign(0.80, p.y), 0.012))
        a.tube([p + UP * 0.010, p.lerp(q, 0.4) + Vector((0.05, 0.03, 0.002)), p.lerp(q, 0.75) + Vector((-0.04 * w, -0.03, 0.0)), q], 0.0085, "dv_rope", segs=3, smooth_path=3)
    a.density = 1.0


def flare(a):
    q = (0, PI / 2, 0)
    a.lathe([(0, -0.125), (0.0135, -0.125), (0.0155, -0.122), (0.0155, -0.060), (0.0150, -0.058), (0.0150, 0.080), (0.0135, 0.092), (0.010, 0.094), (0, 0.088)], (0, 0, 0.0160), "dv_red", rot=q, segs=14)
    for x, w, m in ((-0.110, 0.030, "tape_grey"), (-0.045, 0.008, "dv_yellow"), (0.076, 0.016, "tape_grey")):
        a.lathe([(0.0150, -w / 2), (0.0166, -w / 2 + 0.001), (0.0166, w / 2 - 0.001), (0.0150, w / 2)], (x, 0, 0.0163), m, rot=q, segs=14)
    a.lathe([(0.0132, 0.085), (0.0125, 0.099), (0.007, 0.104), (0, 0.105)], (0, 0, 0.0160), "soot", rot=q, segs=12)
    a.tube([(-0.122, 0.006, 0.020), (-0.112, 0.022, 0.012), (-0.085, 0.036, 0.005), (-0.060, 0.030, 0.004)], 0.0026, "dv_rope", segs=5, smooth_path=3)
    a.begin("flame")
    a.lathe([(0.0085, 0.098), (0.0125, 0.106), (0.0115, 0.114), (0.0060, 0.121), (0, 0.125)], (0, 0, 0.0160), "dv_white", rot=q, segs=10)


def drop():
    bpy.ops.wm.read_factory_settings(use_empty=True)
    Part.lite = 2
    style("dv_mattress", like="cloth_canvas", a="#B8AE98", b="#978C78", under="#CEC6B4", bump=0.4)
    rk._YOUNG += ("dv_mattress", "cloth_red", "leather_strap")
    a = Detail("RocketDrop", 717)
    for tag, fn in (("pallet", pallet), ("net", net), ("chute", chute), ("down", chute_down), ("flare", flare)):
        if tag != "chute":
            a.begin(tag)
        a.density = 1.0
        fn(a)
    ticking("dv_mattress", "#3F5C7C", 0.075)
    for m, pale, dirt in (("dv_canvas", "#B9AB86", "#54462F"), ("dv_greencloth", "#7F8B62", "#33351F"), ("dv_blue", "#7D98A8", "#2F3A40"), ("cloth_red", "#B9654F", "#4F2A22")):
        weathered(m, pale, dirt)
    a.bake(int(2048 * Q), 24 if Q == 1 else 6)
    see(a)
    I = Matrix.Identity(4)
    turn = [R(k * TAU / 12, 4, "Z") for k in range(12)]
    obs = {n: write(a, "SM_RocketDrop_" + n, items, glow) for n, items, glow in (
        ("Pallet", [("pallet", I)], ()), ("Net", [("net", I)], ()), ("ChuteDown", [("down", I)], ()), ("Flare", [("flare", I)], [("flame", I)]),
        ("Chute", [("gore%d" % (k % 6), turn[k]) for k in range(12)] + [("line", m) for m in turn] + [("knot", I), ("vent", I)], ()))}
    obs["Net"].location.z = 0.16
    obs["Chute"].location.z = 1.5
    picture("drop_all", [obs["Pallet"], obs["Net"], obs["Chute"]], (6.6, 2.4, 2.1), (0, 0, 2.45), 48, (900, 1100))
    obs["ChuteDown"].location = (-0.3, 2.4, 0)
    obs["Net"].location, obs["Flare"].location = (0, -2.2, 0), (1.1, 0.0, 0.0)
    picture("drop_ground", [obs["Pallet"], obs["Net"], obs["ChuteDown"], obs["Flare"]], (5.2, 0.8, 1.9), (0, 0.1, 0.3), 55, (1300, 800))
    if "near" in ARG:                                                              # the load from its four sides, the chutes from above
        obs["Net"].location = (0, 0, 0.16)
        for k in range(4):
            t = k * PI / 2 + 0.35
            picture("drop_side%d" % (k + 1), [obs["Pallet"], obs["Net"]], (3.1 * math.cos(t), 3.1 * math.sin(t), 1.5), (0, 0, 0.68), 42, (900, 800))
        obs["ChuteDown"].location = (0, 0, 0)
        picture("drop_down", [obs["ChuteDown"]], (2.6, 1.2, 2.2), (0, 0, 0.1), 50, (900, 700))
        picture("drop_chute", [obs["Chute"]], (3.6, 1.6, 6.9), (0, 0, 4.3), 50, (900, 700))
    obs["Flare"].location = (0, 0, 0)
    picture("drop_flare", [obs["Flare"]], (0.22, 0.20, 0.17), (0, 0, 0.01), 50, (700, 500))


# ---- 5: the helicopter ---------------------------------------------------------------------------------------------------------
# x, middle z, half width, half height, how square
HULL = [(-1.95, 1.86, 0.40, 0.42, 2.2), (-1.55, 1.72, 0.66, 0.68, 2.4), (-1.05, 1.58, 0.90, 0.93, 2.8), (-0.55, 1.50, 0.99, 1.02, 3.2), (0.0, 1.47, 1.02, 1.04, 3.4), (0.55, 1.46, 1.03, 1.05, 3.4), (1.15, 1.44, 1.03, 1.04, 3.1),
        (1.65, 1.39, 1.03, 1.01, 2.7), (2.10, 1.32, 1.00, 0.95, 2.4), (2.50, 1.24, 0.92, 0.86, 2.2), (2.85, 1.17, 0.77, 0.73, 2.1), (3.12, 1.11, 0.56, 0.54, 2.0), (3.29, 1.07, 0.32, 0.31, 2.0), (3.35, 1.05, 0.06, 0.06, 2.0)]
NU = 32
DOOR = (3, 6, -0.55, 0.0)
HUB, TAILHUB, LAMP, HOOK = Vector((0, 0, 3.34)), Vector((-6.32, -0.30, 2.86)), Vector((2.42, 0, 0.26)), Vector((0, 0, 0.17))


def hull(u, v, lift=0.0):
    """u: 0 at the right side (+y), 0.25 on top, 0.5 left, 0.75 the belly; v: number of the station"""
    i = min(len(HULL) - 2, int(v))
    x, z, w, h, e = (HULL[i][k] + (HULL[i + 1][k] - HULL[i][k]) * (v - i) for k in range(5))
    t = u * TAU
    c, s = math.cos(t), math.sin(t)
    r = 1 / (abs(c) ** e + abs(s) ** e) ** (1 / e)
    n = Vector((0, c / w, s / h)).normalized()
    d = 0.016 * noise.noise((x * 2.1, c * 2.3, s * 2.3)) if v < 12 else 0
    return Vector((x, w * r * c, z + h * r * s)) + n * (lift + d)


def heli_body(a):
    N = len(HULL)
    us, vs = [k / NU for k in range(NU + 1)], list(range(N))

    def what(k, j):
        """Which skin a field of the hull has; None = open"""
        side = 13 <= k <= 18                                                       # left side: k 13..18, right side: k 29..31 and 0..2
        if side and 3 <= j <= 5:
            return None                                                            # the open door
        if j in (7, 8) and (1 <= k <= 4 or 11 <= k <= 14):
            return "glass"
        if j in (8, 9) and 5 <= k <= 10:
            return "glass"
        if j in (9, 10) and (17 <= k <= 19 or 28 <= k <= 30):
            return "glass"
        if j >= 11:
            return "dv_yellow"
        if j in (5, 6) and (k in (0, 1, 2) or k == 31):
            return "dv_drum" if j == 5 else "dv_heli"
        if (k, j) in ((27, 7), (28, 7), (27, 8), (28, 8), (20, 2), (21, 2), (20, 3), (21, 3)):
            return "dv_red"
        if (k, j) in ((4, 2), (5, 2), (4, 3), (12, 6), (13, 6), (14, 6), (30, 1), (31, 1)):
            return "tin_old"
        if (k, j) in ((0, 3), (1, 3), (0, 2), (1, 2), (18, 7), (17, 7), (19, 7)):
            return "dv_white"
        if 20 <= k <= 27:
            return "primer_old"
        return "dv_heli"
    kinds = sorted({what(k, j) for k in range(NU) for j in range(N - 1)} - {None})
    for m in kinds:
        a.sheet(lambda u, v: hull(u, v, -0.016 if m == "glass" else 0), us, vs, "glass_dirty" if m == "glass" else m, hole=lambda u, v: what(int(u * NU), int(v)) != m)
    a.lathe([(0.085, -0.02), (0.075, 0.035), (0.03, 0.06), (0, 0.065)], (3.335, 0, 1.05), "dv_yellow", rot=(0, PI / 2, 0), segs=10)
    # seams: beads and rivets between the fields, bars round the panes
    for j in (1, 3, 6, 11):
        a.tube([hull(k / 24, j, 0.004) for k in range(24) if not (j == 3 and 13 / 32 < k / 24 < 19 / 32)] if j == 3 else [hull(k / 24, j, 0.004) for k in range(24)], 0.014, RUST, segs=3, closed=j != 3)
    for j0, n, off in ((1, 16, 0.08), (3, 24, -0.10), (6, 26, 0.09), (11, 14, -0.10)):
        for k in range(n):
            u = (k + 0.5) / n
            if j0 == 3 and 0.38 < u < 0.61:
                continue
            p, q = hull(u, j0 + off, 0.002), hull(u, j0 + off, 0.05)
            a.stud(p, q - p, 0.017)

    def bar(pts, r=0.021, m="rail"):
        a.tube([hull(u, v, 0.006) for u, v in pts], r, m, segs=5)
    for s in (0, 1):
        f = (lambda u: 0.5 - u) if s else (lambda u: u)
        bar([(f(1 / 32), 7), (f(3 / 32), 7), (f(5 / 32), 7)]); bar([(f(1 / 32), 9), (f(3 / 32), 9), (f(5 / 32), 9)])
        bar([(f(1 / 32), 7), (f(1 / 32), 8), (f(1 / 32), 9)]); bar([(f(1 / 32), 8), (f(3 / 32), 8), (f(5 / 32), 8)], 0.014)
    bar([(5 / 32, 7), (5 / 32, 8), (5 / 32, 9), (5 / 32, 10)], 0.024); bar([(11 / 32, 7), (11 / 32, 8), (11 / 32, 9), (11 / 32, 10)], 0.024)
    bar([(k / 32, 8) for k in range(5, 12)], 0.024); bar([(k / 32, 10) for k in range(5, 12)], 0.024); bar([(8 / 32, 8), (8 / 32, 9), (8 / 32, 10)], 0.024)
    for k0 in (17, 28):
        bar([(k0 / 32, 9), (k0 / 32, 10), (k0 / 32, 11), ((k0 + 1.5) / 32, 11), ((k0 + 3) / 32, 11), ((k0 + 3) / 32, 10), ((k0 + 3) / 32, 9), ((k0 + 1.5) / 32, 9), (k0 / 32, 9)], 0.016)
    a.tube([hull(8.4 / 32, 8.2, 0.03), hull(9.2 / 32, 9.7, 0.035)], 0.009, "rubber", segs=4)                       # a wiper
    a.sheet(lambda u, v: hull((5.4 + 1.5 * u) / 32, 8.5 + 0.7 * v, 0.004), (0, 0.5, 1), (0, 0.5, 1), "ply")                 # one pane is a board now
    for u, v in ((0.08, 0.1), (0.92, 0.1), (0.08, 0.9), (0.92, 0.9)):
        a.stud(hull((5.4 + 1.5 * u) / 32, 8.5 + 0.7 * v, 0.006), (0.5, 0.2, 0.8), 0.015)
    # patches
    for u0, u1, v0, v1, m in ((0.02, 0.09, 1.3, 2.2, "tin_dead"), (0.93, 0.985, 6.2, 7.2, "dv_green_p"), (0.60, 0.66, 5.2, 6.6, "tin_old"), (0.16, 0.22, 5.1, 6.0, "dv_white"), (0.40, 0.47, 1.1, 1.9, "dv_red"), (0.36, 0.44, 9.2, 10.4, "tin_dead"), (0.055, 0.125, 9.4, 10.6, "dv_red")):
        a.sheet(lambda u, v: hull(u0 + (u1 - u0) * u, v0 + (v1 - v0) * v, 0.022), [k / 4 for k in range(5)], [k / 4 for k in range(5)], m)
        for u in (0.07, 0.5, 0.93):
            for v in (0.07, 0.93):
                p, q = hull(u0 + (u1 - u0) * u, v0 + (v1 - v0) * v, 0.023), hull(u0 + (u1 - u0) * u, v0 + (v1 - v0) * v, 0.05)
                a.stud(p, q - p, 0.017)
    # the right side's door is shut: rail, handle
    # the hold behind the open door: inner skin, floor, walls at both ends
    a.sheet(lambda u, v: hull((19.0 + 26.0 * u) / 32 % 1.0, 2.6 + 3.8 * v, -0.050), [k / 14 for k in range(15)], (0, 0.35, 0.7, 1), "tin_dead")
    for v in (2.65, 6.35):
        c = hull(0, v)
        c.y, c.z = 0, 1.47
        a.sheet(lambda u, w: c + (hull(u, v, -0.045) - c) * (0.02 + 0.98 * w), [k / 16 for k in range(17)], (0, 1), "tin_roof" if v < 3 else "primer_old", closed=True)
    a.box((1.95, 1.62, 0.030), (0.38, 0.05, 0.665), "wood_dark", bevel=0)
    for x in (-0.25, 0.40, 1.02):
        a.box((0.09, 1.60, 0.020), (x, 0.05, 0.690), "tin_old", bevel=0)
    fr = [hull(13 / 32, 3, 0.012), hull(14.5 / 32, 3, 0.012), hull(16 / 32, 3, 0.012), hull(17.5 / 32, 3, 0.012), hull(19 / 32, 3, 0.012), hull(19 / 32, 4.5, 0.012), hull(19 / 32, 6, 0.012), hull(17.5 / 32, 6, 0.012), hull(16 / 32, 6, 0.012), hull(14.5 / 32, 6, 0.012), hull(13 / 32, 6, 0.012), hull(13 / 32, 4.5, 0.012)]
    a.tube(fr, 0.030, "dv_yellow", segs=5, closed=True)
    a.tube([hull(12.6 / 32, 1.4, 0.055), hull(12.6 / 32, 3, 0.050), hull(12.6 / 32, 6.1, 0.050)], 0.017, STEEL, segs=5)            # the slide of the door
    a.sheet(lambda u, v: hull((13.0 + 5.8 * u) / 32, 1.25 + 1.65 * v, 0.045), [k / 5 for k in range(6)], (0, 0.33, 0.67, 1), "dv_drum")   # the door itself, slid back
    a.tube([hull((13.0 + 5.8 * u) / 32, 1.25 + 1.65 * v, 0.047) for u, v in ((0, 0), (0.5, 0), (1, 0), (1, 0.5), (1, 1), (0.5, 1), (0, 1), (0, 0.5))], 0.014, "dv_drum", segs=4, closed=True)
    a.tube([hull(15.4 / 32, 2.72, 0.05), hull(15.4 / 32, 2.72, 0.095), hull(16.8 / 32, 2.72, 0.095), hull(16.8 / 32, 2.72, 0.05)], 0.012, STEEL, segs=4)
    with a.at((0.86, -0.15, 0.68)):                                                # what else he is carrying
        a.lathe([(0, 0.004), (0.262, 0.004), (0.274, 0.012), (0.262, 0.03), (0.262, 0.27), (0.278, 0.29), (0.262, 0.31), (0.262, 0.55), (0.278, 0.57), (0.262, 0.59), (0.262, 0.84), (0.274, 0.85), (0.255, 0.865), (0, 0.86)], (0, 0, 0), "dv_drum", segs=14)
        a.lathe([(0.264, 0.42), (0.272, 0.425), (0.272, 0.475), (0.264, 0.48)], (0, 0, 0), "leather_strap", segs=20)
    a.box((0.52, 0.42, 0.36), (0.02, 0.10, 0.865), "wood_weathered", rot=(0, 0, 0.12), bevel=0.01)
    for z in (0.75, 0.97):
        a.box((0.54, 0.44, 0.05), (0.02, 0.10, z), "wood_grey", rot=(0, 0, 0.12), bevel=0)
    a.sphere(0.24, (-0.02, 0.16, 1.16), "dv_canvas", scale=(1.05, 0.8, 0.55), u=12, v=7)
    a.lathe([(0.03, 0), (0.05, 0.01), (0.03, 0.05), (0.05, 0.09), (0.02, 0.10)], (0.10, 0.16, 1.27), "dv_rope", segs=7)
    a.tube([(-0.48, -0.80, 2.20), (-0.50, -0.82, 1.70), (-0.47, -0.78, 1.25)], 0.012, "dv_rope", segs=4)
    # engine house, intake, exhausts, mast
    top = lambda x: 2.52 - 0.10 * max(0, -x - 0.5)
    prof = [(-1.62, 0.20, 0.22), (-1.35, 0.42, 0.42), (-0.70, 0.55, 0.52), (0.25, 0.55, 0.52), (0.72, 0.46, 0.42), (0.98, 0.26, 0.22)]

    def cowl(u, v):
        i = min(len(prof) - 2, int(v))
        x, w, h = (prof[i][k] + (prof[i + 1][k] - prof[i][k]) * (v - i) for k in range(3))
        t = PI * u
        r = 1 / (abs(math.cos(t)) ** 3 + abs(math.sin(t)) ** 3) ** (1 / 3)
        return Vector((x, w * r * math.cos(t), 2.30 + (h + 0.10) * r * math.sin(t)))
    a.sheet(cowl, [k / 12 for k in range(13)], [0, 1, 2], "dv_white")
    a.sheet(cowl, [k / 12 for k in range(13)], [2, 3], "dv_heli")
    a.sheet(cowl, [k / 12 for k in range(13)], [3, 4, 5], "primer_old")
    a.sheet(lambda u, w: cowl(0, 0) * (1 - w) * 0 + Vector((-1.60, 0, 2.30)) * (1 - w) + (cowl(u, 0) + Vector((0.012, 0, 0))) * w, [k / 12 for k in range(13)], (0, 1), "soot")
    for v in (2, 3):
        a.tube([cowl(k / 12, v) for k in range(13)], 0.016, RUST, segs=4)
        for k in range(1, 12):
            p = cowl(k / 12, v + 0.10)
            a.stud(p, p - Vector((p.x, 0, 2.35)), 0.017)
    a.sheet(lambda u, w: Vector((0.985, 0.24 * math.cos(PI * u) * w, 2.31 + 0.29 * math.sin(PI * u) * w)), [k / 8 for k in range(9)], (0, 1), "soot")
    for i in range(5):
        a.box((0.03, 0.44 - 0.04 * i, 0.016), (0.99, 0, 2.35 + i * 0.05), "tin_old", bevel=0)
    for s in (-1, 1):
        a.tube([(-0.95, s * 0.44, 2.60), (-1.15, s * 0.66, 2.66), (-1.45, s * 0.72, 2.74), (-1.80, s * 0.72, 2.86)], 0.085, RUST, segs=9, smooth_path=3)
        a.lathe([(0.085, 0), (0.070, -0.06), (0, -0.07)], (-1.805, s * 0.72, 2.862), "soot", rot=turned((-0.95, 0, 0.32)), segs=9)
        for i in range(4):
            a.box((0.40, 0.012, 0.030), (-0.22, s * 0.565, 2.45 + i * 0.075), "soot", bevel=0)
    a.cyl(0.17, 0.10, (0, 0, 2.95), RUST, segs=16, r2=0.12)
    a.cyl(0.055, 0.36, (0, 0, 3.14), STEEL, segs=12)
    a.cyl(0.13, 0.035, (0, 0, 3.10), "tin_old", segs=14)
    for k in range(3):
        b = TAU * k / 3 + 0.4
        a.tube([(0.24 * math.cos(b), 0.24 * math.sin(b), 2.90), (0.11 * math.cos(b), 0.11 * math.sin(b), 3.10)], 0.014, STEEL, segs=5)
    # tail boom
    boom = [(-1.60, 1.89, 0.50), (-2.40, 1.98, 0.34), (-3.30, 2.07, 0.265), (-4.30, 2.16, 0.21), (-5.30, 2.25, 0.165), (-6.20, 2.33, 0.125)]

    def tail(u, v, lift=0.0):
        i = min(len(boom) - 2, int(v))
        x, z, r = (boom[i][k] + (boom[i + 1][k] - boom[i][k]) * (v - i) for k in range(3))
        r += lift + 0.012 * noise.noise((x * 2, math.cos(u * TAU) * 1.5, math.sin(u * TAU) * 1.5))
        return Vector((x, r * math.cos(u * TAU), z + r * math.sin(u * TAU)))
    ring = [k / 14 for k in range(15)]
    a.sheet(lambda u, w: Vector((-1.945, 0, 1.86)) * (1 - w) + (hull(u, 0) + Vector((0.004, 0, 0))) * w, [k / 32 for k in range(33)], (0.6, 1), "dv_heli", closed=True)   # closes the hull round the boom
    for j, m in enumerate(("dv_heli", "dv_heli", "dv_yellow", "tin_old", "dv_heli")):
        a.sheet(tail, ring, [j, j + 0.5, j + 1], m, closed=True)
        a.tube([tail(k / 14, j + 1, 0.003) for k in range(14)], 0.013, RUST, segs=3, closed=True)
        for k in range(10):
            p = tail(k / 10, j + 0.93, 0.002)
            a.stud(p, Vector((0, math.cos(TAU * k / 10), math.sin(TAU * k / 10))), 0.014)
    for u0, v0, m in ((0.40, 1.3, "dv_red"), (0.02, 0.6, "tin_dead"), (0.12, 3.2, "dv_white"), (0.45, 3.4, "dv_drum")):
        a.sheet(lambda u, v: tail(u0 + 0.20 * u, v0 + 0.42 * v, 0.010), (0, 0.33, 0.67, 1), (0, 0.5, 1), m)
        for u in (0.08, 0.92):
            for v in (0.08, 0.5, 0.92):
                p = tail(u0 + 0.20 * u, v0 + 0.42 * v, 0.011)
                a.stud(p, p - Vector((p.x, 0, 2.1)), 0.015)
    for v in (2.62, 2.74):
        a.tube([tail(k / 12, v, 0.012) for k in range(12)], 0.022, "dv_rope", segs=4, closed=True)
    a.tube([(-1.50, 0, 2.62), (-3.3, 0, 2.42), (-5.0, 0, 2.48), (-6.15, 0, 2.54)], 0.022, STEEL, segs=6)               # the shaft to the tail
    for x, z in ((-2.4, 2.32), (-3.3, 2.32), (-4.3, 2.36), (-5.3, 2.40)):
        a.box((0.06, 0.05, 0.17), (x, 0, z), RUST, bevel=0)
    flat = axes((1, 0, 0), (0, 0, 1), (0, -1, 0))
    a.prism([(-5.85, 2.30), (-6.45, 3.35), (-6.86, 3.38), (-6.55, 2.30)], 0.05, "dv_heli", (0, 0.0, 0), flat)
    a.prism([(-6.36, 3.02), (-6.45, 3.355), (-6.87, 3.385), (-6.77, 3.02)], 0.058, "dv_red", (0, 0.0, 0), flat)
    a.prism([(-6.05, 2.28), (-6.50, 1.72), (-6.72, 1.74), (-6.55, 2.28)], 0.04, "tin_old", (0, 0.0, 0), flat)
    a.tube([(-6.12, 0, 2.20), (-6.50, 0, 1.70), (-6.78, 0, 1.62)], 0.018, STEEL, segs=5, smooth_path=2)
    for z in (2.45, 2.65, 2.85):
        for s in (-1, 1):
            a.stud((-6.05 - (z - 2.3) * 0.55, s * 0.026, z), (0, s, 0), 0.016)
    a.sheet(lambda u, v: Vector((-5.02 - 0.42 * v, -0.88 + 0.86 * u, 2.24 + 0.016 * math.sin(u * 13 * PI))), [k / 26 for k in range(27)], (0, 1), "tin_old")   # one stabiliser is a roof sheet
    a.box((0.40, 0.80, 0.035), (-5.22, 0.50, 2.24), "dv_heli", bevel=0.006)
    a.box((0.06, 0.92, 0.030), (-5.10, -0.44, 2.212), RUST, bevel=0)
    a.beam((-5.2, -0.72, 2.22), (-5.25, -0.10, 2.10), 0.02, 0.02, RUST, bevel=0)
    h = TAILHUB
    a.cyl(0.095, 0.17, (h.x, -0.10, h.z), "tin_old", rot=(PI / 2, 0, 0), segs=14, bevel=0.006)
    a.cyl(0.032, 0.14, (h.x, -0.235, h.z), STEEL, rot=(PI / 2, 0, 0), segs=10)
    # skids
    for s in (-1, 1):
        y = s * 1.12
        a.tube([(-1.62, y, 0.050), (-0.6, y, 0.045), (1.0, y, 0.045), (1.95, y, 0.050), (2.30, y, 0.12), (2.52, y, 0.28)], 0.045, "tin_old", segs=6, smooth_path=2)
        for x in (-0.90, 1.12):
            a.tube([(x, y, 0.06), (x, s * 1.06, 0.26), (x, s * 0.80, 0.50), (x, s * 0.40, 0.56)], 0.036, "dv_yellow" if x > 0 else RUST, segs=7, smooth_path=2)
            a.lathe([(0.048, -0.09), (0.060, -0.08), (0.060, 0.08), (0.048, 0.09)], (x, y, 0.047), RUST, rot=(0, PI / 2, 0), segs=8)
        a.box((0.95, 0.13, 0.022), (0.02, s * 1.12, 0.30), "wood_weathered" if s < 0 else "tin_dead", bevel=0)
        for x in (-0.36, 0.40):
            a.tube([(x, y, 0.07), (x, s * 1.12, 0.29)], 0.014, RUST, segs=5)
        for x in (-1.3, 0.2, 1.6):
            a.tube([(x, y + 0.048 * math.cos(TAU * k / 8), 0.060 + 0.046 * math.sin(TAU * k / 8)) for k in range(8)], 0.012, "dv_rope", segs=3, closed=True)
    a.beam((-0.90, -0.42, 0.55), (-0.90, 0.42, 0.55), 0.07, 0.07, RUST, bevel=0)
    a.beam((1.12, -0.42, 0.55), (1.12, 0.42, 0.55), 0.07, 0.07, RUST, bevel=0)
    # the load hook: a frame, a chain, the hook's bend at HOOK
    for s in (-1, 1):
        a.beam((s * 0.30, 0, 0.47), (s * 0.05, 0, 0.36), 0.045, 0.045, RUST, bevel=0)
    a.cyl(0.060, 0.09, (0, 0, 0.365), "dv_yellow", segs=12, bevel=0.006)
    a.tube([(0, 0, 0.33), (0, 0, 0.27), (0.045, 0, 0.225), (0.050, 0, 0.175), (0.0, 0, 0.140), (-0.052, 0, 0.170), (-0.056, 0, 0.215)], 0.018, STEEL, segs=7, smooth_path=2)
    # the search lamp under the nose
    d = Vector((0.80, 0, -0.60))
    with a.at(LAMP, turned(d)):
        a.lathe([(0, -0.20), (0.06, -0.195), (0.10, -0.15), (0.155, -0.02), (0.165, 0.06), (0.178, 0.065), (0.178, 0.095), (0.158, 0.095), (0.150, 0.045), (0.06, -0.02), (0, -0.03)], (0, 0, 0), "tin_dead", segs=18)
        for k in range(6):
            a.box((0.16, 0.007, 0.007), (0.085 * math.cos(k * PI / 3), 0.085 * math.sin(k * PI / 3), 0.100), RUST, rot=(0, 0, k * PI / 3), bevel=0)
        a.tube([(0.10 * math.cos(TAU * k / 12), 0.10 * math.sin(TAU * k / 12), 0.101) for k in range(12)], 0.005, RUST, segs=3, closed=True)
    for s in (-1, 1):
        a.tube([LAMP + Vector((0, s * 0.165, 0)), LAMP + Vector((0, s * 0.215, 0.02)), LAMP + Vector((0, s * 0.215, 0.12)), LAMP + Vector((0, s * 0.03, 0.18))], 0.013, RUST, segs=5)
    a.tube([LAMP + Vector((0, 0, 0.15)), Vector((LAMP.x, 0, 0.46))], 0.030, STEEL, segs=8)
    a.tube([LAMP - d * 0.19, LAMP + Vector((-0.24, 0.04, 0.16)), Vector((LAMP.x - 0.26, 0.05, 0.42))], 0.009, "rubber", segs=4, smooth_path=2)
    # what gives it its face: a lorry's mirror, a roof rack with a spare tyre and cans, an aerial with a rag, a bent bumper
    for s in (-1, 1):
        p = hull(3.0 / 32 if s > 0 else 13.0 / 32, 7.3)
        a.tube([p, p + Vector((0.16, s * 0.24, 0.06)), p + Vector((0.18, s * 0.28, -0.10))], 0.013, "rail", segs=5)
        a.box((0.035, 0.14, 0.22), p + Vector((0.18, s * 0.28, -0.16)), "plastic_old", rot=(0, 0, s * 0.2), bevel=0.01)
    a.tube([(2.35, -0.80, 0.70), (2.95, -0.62, 0.66), (3.40, -0.28, 0.66), (3.47, 0, 0.68), (3.40, 0.28, 0.66), (2.95, 0.62, 0.66), (2.35, 0.80, 0.70)], 0.032, "rail", segs=7, smooth_path=2)
    for s in (-1, 1):
        a.tube([(3.22, s * 0.42, 0.66), (2.90, s * 0.30, 0.62)], 0.020, RUST, segs=5)
    tyre(a, Vector((-1.00, 1.03, 1.50)), Vector((-0.24, 1.0, 0.0)), 0.30, 0.17, 14)
    for k in range(2):
        q = 0.054 * (1 if k else -1)
        a.tube([hull(-q % 1, 1.50, 0.012), Vector((-1.03, 1.165, 1.50 - 0.02 * q)), hull(q % 1, 2.65, 0.012)], 0.014, "dv_rope", segs=4)
    for s in (-1, 1):
        a.tube([(1.02, s * 0.42, 2.44), (1.02, s * 0.44, 2.66), (1.55, s * 0.44, 2.60), (1.55, s * 0.42, 2.33)], 0.014, "rail", segs=5)
    for y in (-0.30, -0.06):
        a.box((0.30, 0.17, 0.36), (1.28, y, 2.65), "dv_red" if y < -0.1 else "dv_green_p", rot=(0, 0.11, 0), bevel=0.02)
        a.tube([(1.20, y, 2.83), (1.20, y, 2.89), (1.33, y, 2.875), (1.33, y, 2.82)], 0.012, STEEL, segs=4)
        a.cyl(0.026, 0.05, (1.41, y, 2.83), RUST, segs=8)
    a.sphere(0.17, (1.29, 0.24, 2.60), "dv_canvas", scale=(1.0, 0.95, 0.85), u=11, v=7)
    a.tube([(1.0, -0.42, 2.60), (1.10, -0.30, 2.80), (1.30, -0.05, 2.845), (1.30, 0.22, 2.75), (1.45, 0.42, 2.56)], 0.012, "dv_rope", segs=4)
    a.tube([(-0.95, 0.20, 2.85), (-1.05, 0.21, 3.05)], 0.006, "rail", segs=4)
    a.tube([(-3.9, 0, 2.33), (-4.05, 0, 2.86)], 0.007, "rail", segs=4)
    a.sheet(lambda u, v: Vector((-4.03 - 0.26 * u, 0.03 * math.sin(5 * u + 2 * v) * u, 2.82 - 0.13 * v * (1 - 0.6 * u) - 0.05 * u)), [k / 5 for k in range(6)], (0, 0.5, 1), "cloth_red")


def rotor_bits(a):
    for i, (m, m2, p) in enumerate((("tin_dead", "dv_yellow", 0.44), ("tin_old", "dv_red", 0.63))):
        a.begin("blade%d" % i)
        z = lambda x: 0.035 * min(1, x) - 0.013 * x ** 2
        xs = [0.62, 1.3, 2.1, 2.9, 3.7, 4.45]
        ch = lambda x: 0.155

        def fn(u, v):
            x = xs[0] + (xs[-1] - xs[0]) * v
            t = u * TAU
            return Vector((x, ch(x) * math.cos(t) * (1.0 + 0.03 * noise.noise((x * 2 + i * 9, 0, 0))), z(x) + 0.022 * math.sin(t) - 0.03 * math.cos(t)))
        a.density = 0.8
        a.sheet(fn, [k / 8 for k in range(9)], [k / 9 for k in range(10)], m, closed=True)

        def tip(u, v):
            x, t = 4.45 + 0.75 * v, u * TAU
            return Vector((x, 0.152 * math.cos(t) * (1 if v < 1 else 0.8), z(x) + (0.020 if v < 1 else 0.006) * math.sin(t) - 0.03 * math.cos(t)))
        a.sheet(tip, [k / 8 for k in range(9)], (0, 0.5, 1), m2, closed=True)
        a.density = 1.0
        for x, w, m3 in ((4.45, 0.10, "tape_grey"), (0.70, 0.10, "tape_grey"), (0.62 + 3.8 * p, 0.62, "dv_white" if i else "dv_drum"), (0.62 + 3.8 * p - 0.28, 0.07, "dv_rope"), (0.62 + 3.8 * p + 0.28, 0.07, "dv_rope")):
            r = 0.004 + (0.006 if w < 0.2 else 0)
            a.sheet(lambda u, v: Vector((x + (v - 0.5) * w, (0.158 + r) * math.cos(u * TAU), z(x + (v - 0.5) * w) + (0.024 + r) * math.sin(u * TAU) - 0.03 * math.cos(u * TAU))), [k / 8 for k in range(9)], (0, 1), m3, closed=True)
        a.beam((0.10, 0, 0.0), (0.74, 0, z(0.7) + 0.0), 0.085, 0.045, RUST, bevel=0.004)
        for x in (0.46, 0.56, 0.66):
            a.stud((x, 0.0, z(x) + 0.026), (0, 0, 1), 0.016, STEEL)
        a.cyl(0.050, 0.10, (0.24, 0, 0.0), STEEL, segs=10)
        a.tube([(0.30, 0.055, -0.03), (0.13, 0.085, -0.13)], 0.010, STEEL, segs=5)
    a.begin("hub")
    a.cyl(0.135, 0.095, (0, 0, 0), "iron_cast", segs=16, bevel=0.008)
    a.cyl(0.070, 0.070, (0, 0, 0.080), "dv_yellow", segs=12, bevel=0.008)
    a.sphere(0.030, (0, 0, 0.125), STEEL, u=8, v=5)
    a.cyl(0.115, 0.030, (0, 0, -0.135), "tin_old", segs=14)
    a.cyl(0.060, 0.12, (0, 0, -0.075), STEEL, segs=10)
    for k in range(6):
        a.stud((0.105 * math.cos(k * TAU / 6 + 0.5), 0.105 * math.sin(k * TAU / 6 + 0.5), 0.048), (0, 0, 1), 0.015, STEEL)
    a.begin("tblade")                                                              # in the xz plane, it turns round y
    a.prism([(0.16, -0.045), (0.30, -0.075), (0.68, -0.080), (0.68, 0.055), (0.30, 0.055), (0.16, 0.045)], 0.020, "tin_dead", (0, 0, 0), axes((1, 0, 0), (0, 0, 1), (0, -1, 0)) @ R(0.16, 4, "X"))
    a.prism([(0.68, -0.080), (0.875, -0.074), (0.90, -0.02), (0.875, 0.050), (0.68, 0.055)], 0.022, "dv_red", (0, 0, 0), axes((1, 0, 0), (0, 0, 1), (0, -1, 0)) @ R(0.16, 4, "X"))
    a.beam((0.03, 0, 0), (0.26, 0, 0), 0.034, 0.050, RUST, bevel=0)
    for x in (0.19, 0.24):
        a.stud((x, -0.020, 0), (0, -1, 0), 0.013, STEEL)
    a.begin("thub")
    a.cyl(0.062, 0.075, (0, 0, 0), "iron_cast", rot=(PI / 2, 0, 0), segs=14, bevel=0.005)
    a.cyl(0.034, 0.050, (0, -0.055, 0), "dv_yellow", rot=(PI / 2, 0, 0), segs=10, bevel=0.005)


def heli():
    bpy.ops.wm.read_factory_settings(use_empty=True)
    Part.lite = 2
    rk._YOUNG += ("leather_strap", "cloth_red")
    a = Detail("DropHeli", 718)
    a.begin("body")
    heli_body(a)
    a.begin("glass")
    d = Vector((0.80, 0, -0.60))
    with a.at(LAMP, turned(d)):
        a.lathe([(0.152, 0.080), (0.08, 0.090), (0, 0.093)], (0, 0, 0), "dv_white", segs=16)
    rotor_bits(a)
    a.bake(int(2048 * Q), 24 if Q == 1 else 6)
    see(a)
    I = Matrix.Identity(4)
    body = write(a, "SM_DropHeli_Body", [("body", I)], [("glass", I)])
    rot = write(a, "SM_DropHeli_Rotor", [("hub", I)] + [("blade%d" % (k % 2), R(k * PI / 2 + 0.3, 4, "Z")) for k in range(4)])
    tl = write(a, "SM_DropHeli_Tail", [("thub", I)] + [("tblade", R(k * PI / 2 + 0.3, 4, "Y")) for k in range(4)])
    rot.location, tl.location = (HUB.x, -HUB.y, HUB.z), (TAILHUB.x, -TAILHUB.y, TAILHUB.z)
    for n, v in (("rotor hub", HUB), ("tail hub", TAILHUB), ("lamp (middle of the glass)", LAMP + d * 0.09), ("lamp points along", d), ("hook (inside the bend)", HOOK)):
        print("[G216] %s: %.1f %.1f %.1f" % (n, *(v * (1 if "along" in n else 100))))
    obs = [body, rot, tl]
    picture("heli_side", obs, (2.0, -11.0, 2.2), (-1.7, 0, 1.75), 55, (1400, 850))
    picture("heli_nose", obs, (6.4, -3.6, 1.0), (0.6, 0, 1.6), 52, (1200, 850))
    picture("heli_back", obs, (-6.4, 5.6, 3.6), (-1.2, 0, 1.8), 52, (1200, 850))
    picture("heli_under", obs, (5.2, 2.6, -3.6), (0.3, 0, 1.2), 55, (1000, 800))


if __name__ == "__main__":
    for word in WORDS:
        {"floors": floors, "scaffold": scaffold, "bars": lambda: scaffold(False), "cargo": cargo, "heli": heli, "drop": drop}[word]()
