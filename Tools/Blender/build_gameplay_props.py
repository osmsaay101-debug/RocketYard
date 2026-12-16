"""Build the small interactive props used by the trade, quota, solitary, rocket and mini-game actors.

Material slots carry the name of an existing Unreal material, which Tools/UE5/import_gameplay_update.py assigns.
Units are metres, origin on the ground, front side facing +X (Unreal forward).

Run: blender -b -P Tools/Blender/build_gameplay_props.py [-- --preview <folder>]
"""

import math
import os
import random
import sys

import bmesh
import bpy
from mathutils import Euler, Matrix, Vector

ROOT = os.path.abspath(os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", ".."))
OUT = os.path.join(ROOT, "SourceArt", "Art", "Props", "Gameplay")
PREVIEW = sys.argv[sys.argv.index("--preview") + 1] if "--preview" in sys.argv else None

WOOD, IRON, STEEL, BRASS = "M_Dorm_WoodWorn", "M_Dorm_RustyIron", "M_Dorm_Galvanized", "M_Sec_BrassLock"
DARK, YELLOW, RED, GREEN = "M_Sec_DarkIron", "M_Sec_HazardYellow", "M_Sec_BreakerRed", "M_Sec_GuardGreen"
WHITE, GLOW = "M_Dorm_Pillow", "M_Dorm_LampGlow"
SWATCH = {WOOD: (.38, .22, .1), IRON: (.3, .14, .07), STEEL: (.5, .52, .54), BRASS: (.8, .58, .16), DARK: (.07, .08, .09),
          YELLOW: (.9, .62, .05), RED: (.7, .05, .04), GREEN: (.12, .34, .14), WHITE: (.85, .83, .78), GLOW: (1, .8, .4)}


class Prop:
    def __init__(self, name):
        bpy.ops.wm.read_factory_settings(use_empty=True)
        self.name, self.parts = name, []

    def _add(self, mesh_op, mat, loc, rot, bevel, **kw):
        mesh_op(**kw)
        o = bpy.context.object
        o.rotation_euler = Euler([math.radians(v) for v in rot])
        o.location = loc
        m = bpy.data.materials.get(mat) or bpy.data.materials.new(mat)
        m.diffuse_color = (*SWATCH[mat], 1)
        o.data.materials.append(m)
        if bevel:
            b = o.modifiers.new("b", "BEVEL")
            b.width, b.segments, b.limit_method = bevel, 2, "ANGLE"
        self.parts.append(o)
        return o

    def box(self, mat, loc, size, rot=(0, 0, 0), bevel=0.006):
        o = self._add(bpy.ops.mesh.primitive_cube_add, mat, loc, rot, bevel, size=1)
        o.scale = size
        bpy.ops.object.transform_apply(location=False, rotation=False, scale=True)
        return o

    def cyl(self, mat, loc, r, h, rot=(0, 0, 0), bevel=0.0, n=20):
        return self._add(bpy.ops.mesh.primitive_cylinder_add, mat, loc, rot, bevel, radius=r, depth=h, vertices=n)

    def ring(self, mat, loc, r, t, rot=(0, 0, 0)):
        return self._add(bpy.ops.mesh.primitive_torus_add, mat, loc, rot, 0, major_radius=r, minor_radius=t,
                         major_segments=24, minor_segments=8)

    def finish(self):
        for o in self.parts:
            o.select_set(True)
            bpy.context.view_layer.objects.active = o
        bpy.ops.object.convert(target="MESH")
        bpy.ops.object.join()
        o = bpy.context.object
        o.name = self.name
        bpy.ops.object.transform_apply(location=True, rotation=True, scale=True)
        bpy.ops.object.mode_set(mode="EDIT")
        bpy.ops.mesh.select_all(action="SELECT")
        bpy.ops.uv.cube_project(cube_size=1.0)
        bpy.ops.object.mode_set(mode="OBJECT")
        bpy.ops.object.shade_smooth_by_angle(angle=math.radians(35))
        if PREVIEW:
            preview(self.name)
            return
        os.makedirs(OUT, exist_ok=True)
        bpy.ops.export_scene.fbx(filepath=os.path.join(OUT, self.name + ".fbx"), use_selection=True, object_types={"MESH"},
                                 mesh_smooth_type="FACE", axis_forward="-Y", axis_up="Z", apply_scale_options="FBX_SCALE_ALL")
        print("[PROP_OK]", self.name, len(o.data.polygons))


def preview(name):
    sc = bpy.context.scene
    sc.render.engine, sc.display.shading.light, sc.display.shading.color_type = "BLENDER_WORKBENCH", "STUDIO", "MATERIAL"
    sc.render.resolution_x = sc.render.resolution_y = 420
    o = bpy.context.object
    pts = [Vector(c) for c in o.bound_box]
    mid, size = sum(pts, Vector()) / 8, (pts[0] - pts[6]).length
    cam = bpy.data.objects.new("c", bpy.data.cameras.new("c"))
    sc.collection.objects.link(cam)
    sc.camera = cam
    d = Vector((1.0, 0.75, 0.6)).normalized()
    cam.location, cam.rotation_euler = mid + d * size * 1.7, (-d).to_track_quat("-Z", "Y").to_euler()
    sc.render.filepath = os.path.join(PREVIEW, name + ".png")
    bpy.ops.render.render(write_still=True)


def crate(p, size, planks=4, lid=True):
    x, y, z = size
    h = z / planks
    for i in range(planks):
        for s in (-1, 1):
            p.box(WOOD, (s * (x / 2 - .012), 0, h * (i + .5)), (.024, y - .03, h - .012))
            p.box(WOOD, (0, s * (y / 2 - .012), h * (i + .5)), (x - .03, .024, h - .012))
    for sx in (-1, 1):
        for sy in (-1, 1):
            p.box(IRON, (sx * (x / 2 - .02), sy * (y / 2 - .02), z / 2), (.06, .06, z + .01))
    p.box(WOOD, (0, 0, .02), (x - .04, y - .04, .03))


def trade_crate():
    p = Prop("SM_TradeCrate")
    crate(p, (.62, .95, .58))
    p.box(WOOD, (-.40, 0, .62), (.05, .97, .56), (0, -14, 0))  # lid tipped open at the back
    for y in (-.30, .30):
        p.box(IRON, (-.37, y, .62), (.07, .05, .57), (0, -14, 0))
    rnd = random.Random(3)
    for i in range(6):
        p.box(WHITE if i % 3 else BRASS, (-.12 + .2 * (i % 2), -.32 + .13 * i, .53), (.15, .10, .10), (0, 0, rnd.uniform(-20, 20)))
    for y in (-.36, .33):
        p.cyl(GREEN, (.14, y, .60), .038, .22)
        p.cyl(GREEN, (.14, y, .75), .015, .09)
        p.cyl(BRASS, (.14, y, .80), .018, .03)
    p.box(BRASS, (.32, 0, .47), (.02, .12, .12))
    p.finish()


def quota_bin():
    p = Prop("SM_QuotaBin")
    crate(p, (1.0, 1.5, .80), 5)
    for y in (-.72, .72):
        p.box(DARK, (-.46, y, 1.0), (.07, .07, 2.0))
    p.box(YELLOW, (-.45, 0, 1.68), (.04, 1.50, .52), bevel=.01)
    p.box(DARK, (-.425, 0, 1.68), (.02, 1.36, .40))
    for i, w in enumerate((.95, .70, .95)):
        p.box(WHITE, (-.41, -.10 * (i == 1), 1.80 - .115 * i), (.012, w, .045), bevel=0)
    for y, z in ((-.45, .70), (-.15, .76), (.12, .70), (.42, .76)):
        p.cyl(WOOD, (.05, y, z), .10, .82, (0, 90, 8 * y), bevel=.01)
    p.box(STEEL, (.16, .60, .80), (.34, .22, .18), (0, 0, 18))
    p.finish()


def cash_wad():
    p = Prop("SM_CashWad")
    for i, (x, y, r) in enumerate(((0, -.055, 8), (.01, .06, -14), (0, 0, 35))):
        z = .025 + .05 * (i == 2)
        p.box(GREEN, (x, y, z), (.17, .085, .045), (0, 0, r), bevel=.004)
        p.box(WHITE, (x, y, z), (.045, .088, .048), (0, 0, r), bevel=0)
    p.finish()


def solitary_door():
    p = Prop("SM_SolitaryDoor")  # hinge at the origin, leaf along +Y
    w, h = 1.36, 2.20
    for y in (.035, w - .035):
        p.box(DARK, (0, y, h / 2), (.07, .07, h))
    for z in (.05, 1.02, h - .04):
        p.box(DARK, (0, w / 2, z), (.06, w, .08))
    for i in range(1, 9):
        p.cyl(STEEL, (0, i * w / 9, h / 2), .018, h - .08, n=10)
    p.box(DARK, (0, w - .16, 1.02), (.12, .26, .34), bevel=.012)
    p.box(BRASS, (.065, w - .16, 1.06), (.02, .13, .16), bevel=.01)
    p.box(BRASS, (-.065, w - .16, 1.06), (.02, .13, .16), bevel=.01)
    p.cyl(DARK, (.078, w - .16, 1.08), .016, .01, (0, 90, 0))
    p.cyl(DARK, (-.078, w - .16, 1.08), .016, .01, (0, 90, 0))
    p.box(YELLOW, (.035, w / 2, 1.70), (.02, .62, .26))
    p.box(YELLOW, (-.035, w / 2, 1.70), (.02, .62, .26))
    for y in (-.2, 0, .2):
        p.box(DARK, (.047, w / 2 + y, 1.70), (.01, .07, .27), (24, 0, 0), bevel=0)
    p.finish()


def rocket_console():
    p = Prop("SM_RocketConsole")
    p.box(DARK, (-.05, 0, .42), (.60, 1.70, .06), bevel=.01)
    for x in (-.28, .18):
        for y in (-.78, .78):
            p.box(STEEL, (x, y, .21), (.07, .07, .42))
    p.box(STEEL, (-.05, 0, .88), (.62, 1.74, .07), bevel=.01)
    for x in (-.28, .18):
        for y in (-.78, .78):
            p.box(STEEL, (x, y, .65), (.07, .07, .42))
    p.box(DARK, (-.22, -.32, 1.16), (.28, .88, .52), (0, -10, 0), bevel=.02)
    p.box(GLOW, (-.075, -.32, 1.20), (.012, .62, .30), (0, -10, 0), bevel=0)
    p.box(YELLOW, (.27, 0, .88), (.015, 1.76, .075), bevel=0)
    for i, m in enumerate((RED, GREEN, YELLOW)):
        p.cyl(m, (.10, -.60 + .16 * i, .935), .035, .05, bevel=.006)
    p.box(DARK, (.0, .52, .95), (.18, .20, .10), bevel=.01)
    p.cyl(STEEL, (.02, .52, 1.12), .016, .32, (0, 22, 0), n=12)
    p.cyl(RED, (.09, .52, 1.28), .038, .07, (0, 22, 0), bevel=.01)
    p.box(WOOD, (-.05, .30, .50), (.40, .62, .10))
    for i in range(3):
        p.cyl(STEEL, (-.02, .12 + .17 * i, .60), .05, .10, bevel=.006, n=6)
    p.finish()


def washed_barrel():
    p = Prop("SM_WashedBarrel")
    n, h = 16, .80
    rad = lambda t: .255 + .055 * math.sin(t * math.pi)
    bm = bmesh.new()
    rows = [[bm.verts.new((rad(t) * math.cos(a), rad(t) * math.sin(a), h * t)) for a in (2 * math.pi * k / n for k in range(n))]
            for t in (i / 8 for i in range(9))]
    for a, b in zip(rows, rows[1:]):
        for k in range(n):
            bm.faces.new((a[k], a[(k + 1) % n], b[(k + 1) % n], b[k]))
    bm.faces.new(rows[0][::-1])
    bm.faces.new(rows[-1])
    me = bpy.data.meshes.new("barrel")
    bm.to_mesh(me)
    o = bpy.data.objects.new("barrel", me)
    bpy.context.scene.collection.objects.link(o)
    m = bpy.data.materials.new(WOOD)
    m.diffuse_color = (*SWATCH[WOOD], 1)
    me.materials.append(m)
    p.parts.append(o)
    for t in (.10, .30, .70, .90):
        p.ring(IRON, (0, 0, h * t), rad(t) + .002, .014)
    p.cyl(WOOD, (0, 0, h - .02), .235, .03)
    p.ring(BRASS, (0, 0, h + .02), .05, .012)
    p.box(RED, (-rad(.5) - .003, 0, h * .5), (.012, .16, .16), (45, 0, 0), bevel=0)
    for o in p.parts:  # lying half tipped, as if thrown up by the waves
        o.matrix_world = Matrix.Translation((0, 0, .22)) @ Matrix.Rotation(math.radians(62), 4, "Y") @ Matrix.Translation((0, 0, -.3)) @ o.matrix_world
    p.finish()


def arm_table():
    p = Prop("SM_ArmWrestleTable")
    p.cyl(WOOD, (0, 0, .03), .40, .06, bevel=.01, n=28)
    p.cyl(WOOD, (0, 0, .44), .20, .80, n=18)
    p.ring(IRON, (0, 0, .30), .205, .012)
    p.ring(IRON, (0, 0, .60), .205, .012)
    p.cyl(WOOD, (0, 0, .86), .46, .07, bevel=.012, n=28)
    p.ring(IRON, (0, 0, .86), .46, .016)
    for s in (-1, 1):
        p.box(RED, (s * .14, s * .05, .905), (.20, .16, .03), bevel=.012)
        p.cyl(STEEL, (s * .16, s * -.34, .99), .016, .20, n=10)
        p.cyl(WOOD, (s * .80, 0, .42), .18, .06, bevel=.01)
        for k in range(3):
            a = 2 * math.pi * k / 3
            p.box(WOOD, (s * .80 + .12 * math.cos(a), .12 * math.sin(a), .20), (.045, .045, .40))
    p.box(GREEN, (0, .26, .905), (.15, .08, .02), (0, 0, 20), bevel=0)
    p.finish()


for fn in (trade_crate, quota_bin, cash_wad, solitary_door, rocket_console, washed_barrel, arm_table):
    fn()
