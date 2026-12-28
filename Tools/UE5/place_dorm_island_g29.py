"""
G-29: puts the new dorm island (Tools/Blender/build_dorm_island_g29.py and the two plant scripts) into Unreal and on the map.

  mats    M_Dorm_Cliff, M_Dorm_Terrain, M_Dorm_Foliage (wind) and the tiling textures they use
  import  the meshes, their baked textures and material instances; names after it import only those
  map     swaps the old island meshes, removes the old plants and rocks, places dorm_island_layout_g29.json
  check   measures the new ground against what stands on it

  UnrealEditor-Cmd.exe RocketYard.uproject -run=pythonscript -script="Tools/UE5/place_dorm_island_g29.py import"
"""
import json
import math
import os
import sys

import unreal

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import place_dorm_west_g27 as base  # noqa: E402  (materials graph, texture import, instances)
import shore_waves_g271 as shore  # noqa: E402
from place_dorm_west_g27 import DEST, EAL, MATS, MEL, SRC, TEXS, V, Graph  # noqa: E402

base.TAG = TAG = "G29"
LAYOUT = json.load(open(os.path.join(HERE, "dorm_island_layout_g29.json"), encoding="utf-8"))
OX, OY, _ = LAYOUT["origin"]
NATURE = "DormIsland/Nature"
TILES = ["T_Dorm_%s_%s" % (t, s) for t in ("CliffRock", "BeachSand", "WetSand", "IslandGrass", "Dirt") for s in ("BC", "N", "ORM")]
GROUND = ["SM_DormIsland_Grass", "SM_DormIsland_Beach"]
CLIFFS = ["SM_DormIsland_Cliff_%02d" % i for i in range(1, 9)]
ROCKS = ["SM_Dorm_Rock_" + n for n in ("Crag_A", "Crag_B", "Crag_C", "Boulder_A", "Boulder_B", "Slab", "SeaStack", "Pebbles")]
# wind: height in cm the bend is measured by, how far the top moves, how much the tips flutter
WIND = {"PalmA": (850, 16, 5), "PalmB": (650, 14, 5), "PalmYoung": (280, 8, 4), "SeaTree": (600, 7, 2.5), "ShoreBush": (110, 3, 1.5), "Fern": (80, 4, 2),
        "GrassTuftA": (45, 5, 1), "GrassTuftB": (20, 1.5, 0.5), "BeachGrass": (90, 9, 2), "BeachVine": (30, 0.4, 0.3)}
TREES = {"SeaTree"}                                                                # can be chopped: 19 of them, as many as before
# palms are scenery: capsules along the trunk (x, z, length, lean in degrees), leaves let the player through
TRUNKS = {"PalmA": [(0, 125, 250, 0), (25, 400, 320, 12)], "PalmB": [(0, 110, 220, 0), (50, 300, 150, 36), (108, 380, 110, 42)]}
STILL = ["Driftwood_A", "Driftwood_B", "SeaWrack", "Coconuts"]
# drawn many times through the foliage actor: (seen up to, casts a shadow)
SOWN = {"GrassTuftA": (5500, False), "GrassTuftB": (3800, False), "BeachGrass": (6500, False), "Fern": (9000, True), "Rock_Pebbles": (6000, False), "SeaWrack": (6500, False),
        "BeachVine": (9000, False)}
SOLID = {"Rock_Boulder_A", "Rock_Boulder_B", "Rock_Slab", "Rock_Crag_A", "Rock_Crag_B", "Rock_Crag_C", "Rock_SeaStack", "Driftwood_A", "PalmA", "PalmB"}
DROP = {"G29_Rock_Crag_B_25", "G29_Rock_Boulder_B_26", "G29_Rock_Slab_08"}            # `check` found these hanging over the cliff edge
# trees inside the fence, put back where G-27 left them
YARD_TREES = [(9150, -15985, 60), (10560, -18380, 200), (10640, -14850, 95)]


def log(m):
    unreal.log_warning("VV [G29] " + m)


# -- materials -------------------------------------------------------------------------------------------------------
class G(Graph):
    def val(self, v):
        return self.node("Constant", r=float(v))

    def ramp(self, src, a, b, out=""):
        """0 at a, 1 at b"""
        s = self.op("Multiply", self.op("Subtract", src, a, out), 1.0 / (b - a))
        n = self.node("Saturate")
        self.link(s, n)
        return n

    def mul(self, *f):
        r = f[0]
        for x in f[1:]:
            r = self.op("Multiply", r, x)
        return r

    def rgb(self, *c):
        return self.node("Constant3Vector", constant=unreal.LinearColor(*c, 1.0))

    def tint(self, col, c, f, out=""):
        """col darkened towards col * c by f"""
        return self.lerp(col, self.op("Multiply", col, self.rgb(*c), out), f, out)

    def pos(self):
        wp = self.node("WorldPosition")
        xy, z = self.node("ComponentMask", r=True, g=True, b=False, a=False), self.node("ComponentMask", r=False, g=False, b=True, a=False)
        self.link(wp, xy)
        self.link(wp, z)
        return xy, z

    def masks(self, name, uv):
        return self.node("TextureSampleParameter2D", -900, parameter_name=name, texture=unreal.load_asset(TEXS + "/" + name),
                         sampler_type=unreal.MaterialSamplerType.SAMPLERTYPE_MASKS) if uv is None else self._uvtex(name, uv)

    def _uvtex(self, name, uv):
        self.count = getattr(self, "count", 0) + 1
        n = self.node("TextureSampleParameter2D", -900, parameter_name="%s_%d" % (name, self.count), texture=unreal.load_asset(TEXS + "/" + name),
                      sampler_type=unreal.MaterialSamplerType.SAMPLERTYPE_MASKS)
        self.link(uv, n, "UVs")
        return n

    def set_of(self, t, uv):
        return [self.tex(t + c, c, "T_Dorm_%s_%s" % (t, c), uv) for c in ("BC", "N", "ORM")]


def do_terrain():
    # ground: grass, trodden earth, dry and wet sand by the mask; the borders follow the grains of the textures
    g = G("M_Dorm_Terrain")
    plain, shared = g.node, unreal.SamplerSourceMode.SSM_WRAP_WORLD_GROUP_SETTINGS          # one sampler for all: 16 is the most there can be
    g.node = lambda cls, *q, **o: plain(cls, *q, **(dict(o, sampler_source=shared) if cls == "TextureSampleParameter2D" else o))
    uv = g.node("TextureCoordinate")
    xy, z = g.pos()
    x0, x1, y0, y1 = LAYOUT["mask_box"]
    muv = g.op("Divide", g.op("Subtract", xy, g.node("Constant2Vector", r=x0, g=y0)), g.node("Constant2Vector", r=x1 - x0, g=y1 - y0))
    m = g.masks("T_DormIsland_Mask", muv)
    s = {k: g.set_of(k, uv) for k in ("IslandGrass", "Dirt", "BeachSand", "WetSand")}

    def border(channel, k, sharp):
        grain = g.op("Multiply", g.op("Subtract", s[k][2], 0.75, "R"), 0.8)
        n = g.node("Saturate")
        g.link(g.op("Add", g.op("Multiply", g.op("Subtract", g.op("Add", m, grain, channel), 0.5), sharp), 0.5), n)
        return n
    wet, bare, green = border("B", "BeachSand", 1.6), border("G", "Dirt", 3.0), border("R", "IslandGrass", 3.5)
    out = []
    for i, ch in ((0, "RGB"), (1, "RGB"), (2, "G"), (2, "R")):
        sand = g.lerp(s["BeachSand"][i], s["WetSand"][i], wet, ch, ch)
        lawn = g.op("Multiply", s["IslandGrass"][0], g.rgb(0.92, 0.70, 0.95), "RGB") if i == 0 else s["IslandGrass"][i]   # sunburnt, not neon
        turf = g.lerp(lawn, s["Dirt"][i], bare, "" if i == 0 else ch, ch)
        out.append(g.lerp(sand, turf, green))
    far, near = g.masks("T_Dorm_Macro", g.op("Divide", xy, 1820.0)), g.masks("T_Dorm_Macro", g.op("Divide", xy, 530.0))
    col = g.tint(out[0], (0.66, 0.66, 0.60), g.ramp(far, 0.35, 0.75, "R"))         # big soft patches hide the tiles
    col = g.tint(col, (0.80, 0.80, 0.74), g.ramp(near, 0.45, 0.8, "G"))
    # G-271: the waves
    p = g.node("AppendVector")
    g.link(xy, p, "A")
    g.link(z, p, "B")
    code = shore.STEPS + "float3 col = Col, off = float3(Nrm.xy, 0); float rough = Rgh, ao = Occ, spec = 0.5;\n[branch] if (P.z < 250.0)\n{\n" + shore.WAVE + (
        "#define ON (1.0 - Green)\n") + shore.SAND + "\n}\nNormal = normalize(float3(off.xy, Nrm.z)); Rough = rough; Ao = ao; Spec = spec;\nreturn col;"
    c = shore.custom(g, code, [("P", p, ""), ("Col", col, ""), ("Nrm", out[1], ""), ("Rgh", out[2], ""), ("Occ", out[3], ""), ("Green", green, "")] + shore.add_inputs(g),
                     (("Normal", 3), ("Rough", 1), ("Ao", 1), ("Spec", 1)))
    for prop, pin in (("BASE_COLOR", "return"), ("NORMAL", "Normal"), ("ROUGHNESS", "Rough"), ("AMBIENT_OCCLUSION", "Ao"), ("SPECULAR", "Spec")):
        g.out(c, prop, pin)
    g.save()


def do_mats():
    base.import_textures(sorted(set(TILES)) + ["T_DormIsland_Mask", "T_Dorm_Macro"])
    for n in ("T_Dorm_Macro", "T_DormIsland_Mask"):
        t = unreal.load_asset(TEXS + "/" + n)
        t.set_editor_property("compression_settings", unreal.TextureCompressionSettings.TC_MASKS)
        t.set_editor_property("srgb", False)
        EAL.save_asset(TEXS + "/" + n, only_if_is_dirty=False)

    # rock: the tile, weathered patches, rain stains, dark cracks (vertex red), moss on the flat tops, a wet band at the sea
    g = G("M_Dorm_Cliff")
    uv = g.node("TextureCoordinate")
    xy, z = g.pos()
    bc, nrm, orm = g.set_of("CliffRock", uv)
    grass = g.set_of("IslandGrass", g.op("Divide", xy, 250.0))
    mac, mac2 = g.masks("T_Dorm_Macro", g.op("Multiply", uv, 0.23)), g.masks("T_Dorm_Macro", g.op("Divide", xy, 476.0))
    vc, vn = g.node("VertexColor"), g.node("VertexNormalWS")
    nz = g.node("ComponentMask", r=False, g=False, b=True, a=False)
    g.link(vn, nz)
    col = g.tint(bc, (0.72, 0.66, 0.62), g.ramp(mac, 0.4, 0.8, "R"), "RGB")
    col = g.tint(col, (0.62, 0.58, 0.52), g.ramp(mac, 0.5, 0.85, "B"))
    crack = g.op("Subtract", 1.0, g.ramp(vc, 0.15, 0.75, "R"))
    col = g.tint(col, (0.28, 0.23, 0.20), crack)
    moss = g.mul(g.ramp(nz, 0.70, 0.97), g.ramp(z, 360.0, 700.0), g.ramp(mac2, 0.35, 0.6, "G"))
    col = g.lerp(col, g.op("Multiply", grass[0], g.rgb(0.62, 0.66, 0.5), "RGB"), moss)
    wave = g.op("Multiply", g.op("Subtract", mac2, 0.5, "R"), 70.0)
    wet = g.op("Subtract", 1.0, g.ramp(g.op("Add", z, wave), 90.0, 165.0))
    col = g.tint(col, (0.34, 0.36, 0.28), wet)
    g.out(col, "BASE_COLOR")
    g.out(g.lerp(nrm, grass[1], moss, "RGB", "RGB"), "NORMAL")
    rough = g.lerp(orm, grass[2], moss, "G", "G")
    g.out(g.op("Multiply", rough, g.op("Subtract", 1.0, g.op("Multiply", wet, 0.55))), "ROUGHNESS")
    g.out(g.op("Multiply", orm, g.op("Subtract", 1.0, g.op("Multiply", crack, 0.6)), "R"), "AMBIENT_OCCLUSION")
    g.save()

    do_terrain()

    # plants: a baked set, light through the leaves, wind that bends with the height and shakes the tips
    g = G("M_Dorm_Foliage")
    g.m.set_editor_property("two_sided", True)
    g.m.set_editor_property("shading_model", unreal.MaterialShadingModel.MSM_TWO_SIDED_FOLIAGE)
    g.m.set_editor_property("used_with_instanced_static_meshes", True)
    d = "T_Dorm_Kitchen_CrateStool"
    bc, nrm, orm = g.tex("BC", "BC", d + "_BC"), g.tex("N", "N", d + "_N"), g.tex("ORM", "ORM", d + "_ORM")
    g.out(bc, "BASE_COLOR", "RGB")
    g.out(nrm, "NORMAL", "RGB")
    g.out(orm, "ROUGHNESS", "G")
    g.out(g.op("Add", 0.45, g.op("Multiply", orm, 0.55, "R")), "AMBIENT_OCCLUSION")   # G-277: the heart of a bush was black
    leaf = g.node("Saturate")                                                     # greener than red is leaf, the rest is wood
    g.link(g.op("Multiply", g.op("Subtract", bc, bc, "G", "R"), 8.0), leaf)
    g.out(g.mul(g.op("Multiply", bc, g.rgb(0.75, 0.8, 0.35), "RGB"), leaf), "SUBSURFACE_COLOR")
    lp = g.node("PreSkinnedPosition")
    lxy, lz = g.node("ComponentMask", r=True, g=True, b=False, a=False), g.node("ComponentMask", r=False, g=False, b=True, a=False)
    g.link(lp, lxy)
    g.link(lp, lz)
    wp = g.node("WorldPosition", world_position_shader_offset=unreal.WorldPositionIncludedOffsets.WPT_EXCLUDE_ALL_SHADER_OFFSETS)
    par = {k: g.node("ScalarParameter", parameter_name=k, default_value=v) for k, v in (("Height", 500.0), ("Bend", 8.0), ("Flutter", 2.0))}
    h = g.node("Saturate")
    g.link(g.op("Divide", lz, par["Height"]), h)
    time = g.node("Time")

    def wave(direction, speed, length):
        dot = g.node("DotProduct")
        g.link(wp, dot, "A")
        g.link(g.rgb(*direction), dot, "B")
        n = g.node("Sine", period=6.2831853)
        g.link(g.op("Add", g.op("Multiply", time, speed), g.op("Divide", dot, length)), n)
        return n
    slow = g.op("Add", g.op("Multiply", wave((0.8, 0.5, 0.0), 1.15, 900.0), 0.6), 0.45)
    sway = g.mul(g.rgb(-0.86, 0.50, -0.05), g.mul(slow, h, h, par["Bend"]))
    ln = g.node("Length")
    g.link(lxy, ln)
    tip = g.node("Saturate")
    g.link(g.op("Divide", ln, g.op("Multiply", par["Height"], 0.4)), tip)
    shake = g.mul(g.rgb(0.25, 0.2, 1.0), g.mul(wave((1.0, 0.7, 0.4), 5.3, 23.0), tip, h, par["Flutter"]))
    g.out(g.op("Add", sway, shake), "WORLD_POSITION_OFFSET")
    g.save()


# -- import ----------------------------------------------------------------------------------------------------------
def do_import(only):
    plants = ["SM_Dorm_" + n for n in list(WIND) + STILL]
    names = [n for n in GROUND + CLIFFS + ROCKS + plants if not only or n in only]
    plants = [n for n in names if n in plants]
    base.import_textures(["T_%s_%s" % (n[3:], s) for n in plants for s in ("BC", "N", "ORM")])
    unreal.load_module("StaticMeshEditor")
    sm = unreal.get_editor_subsystem(unreal.StaticMeshEditorSubsystem) or unreal.new_object(unreal.StaticMeshEditorSubsystem)
    tools = unreal.AssetToolsHelpers.get_asset_tools()
    for n in names:
        t = unreal.AssetImportTask()
        t.filename, t.destination_path, t.destination_name = SRC + n + ".fbx", DEST, n
        t.replace_existing = t.automated = True
        o = unreal.FbxImportUI()
        o.import_mesh, o.import_textures, o.import_materials, o.import_as_skeletal = True, False, False, False
        q = o.static_mesh_import_data
        q.combine_meshes, q.generate_lightmap_u_vs, q.auto_generate_collision = True, False, False
        q.normal_import_method = unreal.FBXNormalImportMethod.FBXNIM_IMPORT_NORMALS
        q.vertex_color_import_option = unreal.VertexColorImportOption.REPLACE
        t.options = o
        tools.import_asset_tasks([t])
        mesh = unreal.load_asset(DEST + "/" + n)
        if not mesh:
            log("MESH FAILED %s" % n)
            continue
        short = n[8:]
        if n in GROUND:
            # the names say grass and sand: footsteps listen to them
            mat = base.instance("MI_" + n[3:], "M_Dorm_Terrain", {})
        elif n in CLIFFS + ROCKS:
            mat = base.instance("MI_Dorm_CliffRock", "M_Dorm_Cliff", {})
        elif short in WIND:
            w = WIND[short]
            mat = base.instance("MI_" + n[3:], "M_Dorm_Foliage", {s: "T_%s_%s" % (n[3:], s) for s in ("BC", "N", "ORM")}, {"Height": w[0], "Bend": w[1], "Flutter": w[2]})
        else:
            mat = base.instance("MI_" + n[3:], "M_Dorm_Baked", {s: "T_%s_%s" % (n[3:], s) for s in ("BC", "N", "ORM")})
        for i in range(len(mesh.static_materials)):
            mesh.set_material(i, mat)
        verts = sm.get_number_verts(mesh, 0)
        if n not in GROUND + CLIFFS and verts > 500:                               # the island itself stays whole: its pieces must meet
            opt = unreal.StaticMeshReductionOptions()
            opt.auto_compute_lod_screen_size = False
            steps = ((1.0, 1.0), (0.6, 0.12), (0.35, 0.05)) if short in WIND else ((1.0, 1.0), (0.45, 0.2), (0.15, 0.06))
            opt.reduction_settings = [unreal.StaticMeshReductionSettings(p, s) for p, s in steps]
            sm.set_lods(mesh, opt)
        sm.remove_collisions(mesh)
        body = mesh.get_editor_property("body_setup")
        if short in TRUNKS:
            caps = []
            for x, z, length, lean in TRUNKS[short]:
                c = unreal.KSphylElem()
                for k, v in (("center", V(x, 0, z)), ("rotation", unreal.Rotator(pitch=-lean)), ("radius", 28.0), ("length", length - 56.0)):
                    c.set_editor_property(k, v)
                caps.append(c)
            agg = unreal.KAggregateGeom()
            agg.set_editor_property("sphyl_elems", caps)
            body.set_editor_property("agg_geom", agg)
            body.set_editor_property("collision_trace_flag", unreal.CollisionTraceFlag.CTF_USE_SIMPLE_AS_COMPLEX)
            log("%s trunk capsules %d" % (n, len(body.get_editor_property("agg_geom").get_editor_property("sphyl_elems"))))
        else:
            body.set_editor_property("collision_trace_flag", unreal.CollisionTraceFlag.CTF_USE_COMPLEX_AS_SIMPLE)
        EAL.save_asset(DEST + "/" + n, only_if_is_dirty=False)
        b = mesh.get_bounding_box()
        log("%s x %.0f..%.0f y %.0f..%.0f z %.0f..%.0f, %d verts, %d lods" % (n, b.min.x, b.max.x, b.min.y, b.max.y, b.min.z, b.max.z, verts, sm.get_lod_count(mesh)))


# -- map -------------------------------------------------------------------------------------------------------------
def mesh_actor(sub, name, loc, rot=None, scale=1.0, folder=NATURE, label=None, solid=True):
    a = sub.spawn_actor_from_class(unreal.StaticMeshActor, loc, rot or unreal.Rotator())
    a.set_actor_label(label or name)
    a.set_folder_path(folder)
    k = a.static_mesh_component
    k.set_static_mesh(unreal.load_asset(DEST + "/" + name))
    k.set_editor_property("mobility", unreal.ComponentMobility.STATIC)
    a.set_actor_scale3d(V(scale, scale, scale))
    if not solid:
        k.set_collision_profile_name("NoCollision")
    return a


def foliage_type(name):
    path = DEST + "/Foliage/FT_" + name
    f = unreal.load_asset(path) if EAL.does_asset_exist(path) else unreal.AssetToolsHelpers.get_asset_tools().create_asset(
        "FT_" + name, DEST + "/Foliage", unreal.FoliageType_InstancedStaticMesh, unreal.FoliageType_InstancedStaticMeshFactory())
    far, shadow = SOWN[name]
    f.set_editor_property("mesh", unreal.load_asset(DEST + "/SM_Dorm_" + name))
    f.set_editor_property("cull_distance", unreal.Int32Interval(int(far * 0.75), far))
    f.set_editor_property("cast_shadow", shadow)
    f.set_editor_property("mobility", unreal.ComponentMobility.STATIC)
    EAL.save_asset(path, only_if_is_dirty=False)
    return f


def do_map(_):
    sub, world = base.load()
    acts = {a.get_actor_label(): a for a in sub.get_all_level_actors()}
    old = [n for n in acts if n.startswith("G29_") or n.startswith("Dorm_Nature_")]
    for n in old:
        sub.destroy_actor(acts[n])
    types = {n: foliage_type(n) for n in SOWN}
    for f in types.values():
        unreal.InstancedFoliageActor.remove_all_instances(world, f)
    for n in GROUND:                                                              # the old actors keep their names, only the mesh changes
        a = acts[n]
        a.static_mesh_component.set_static_mesh(unreal.load_asset(DEST + "/" + n))
        a.static_mesh_component.set_editor_property("override_materials", [])
        a.set_actor_location(V(OX, OY, 0.0), False, False)
        a.set_folder_path("DormIsland/Terrain")
    for n in CLIFFS:
        mesh_actor(sub, n, V(OX, OY, 0.0), folder="DormIsland/Terrain", label="G29_" + n[3:])
    place = {k: list(v) for k, v in LAYOUT["place"].items()}
    place["SeaTree"] += [[x, y, 438.0, yaw, 0.0, 0.0, 0.9] for x, y, yaw in YARD_TREES]
    count = {}
    for name, items in place.items():
        if name in SOWN:
            tf = [unreal.Transform(V(x, y, z), unreal.Rotator(roll=r, pitch=p, yaw=w), V(s, s, s)) for x, y, z, w, p, r, s in items]
            unreal.InstancedFoliageActor.add_instances(world, types[name], tf)
        else:
            for i, (x, y, z, w, p, r, s) in enumerate(items):
                label, rot = "G29_%s_%02d" % (name, i + 1), unreal.Rotator(roll=r, pitch=p, yaw=w)
                if label in DROP:
                    continue
                if name in TREES:
                    a = sub.spawn_actor_from_class(unreal.ChoppableTree, V(x, y, z), unreal.Rotator())
                    a.set_actor_label(label)
                    a.set_folder_path(NATURE)
                    k = a.get_editor_property("tree_mesh")
                    k.set_static_mesh(unreal.load_asset(DEST + "/SM_Dorm_" + name))
                    k.set_relative_rotation(unreal.Rotator(yaw=w), False, False)
                    k.set_relative_scale3d(V(s, s, s))
                else:
                    mesh_actor(sub, "SM_Dorm_" + name, V(x, y, z), rot, s, label=label, solid=name in SOLID)
        count[name] = len(items)
    n = 0
    for a in unreal.GameplayStatics.get_all_actors_of_class(world, unreal.InstancedFoliageActor):
        for c in a.get_components_by_class(unreal.InstancedStaticMeshComponent):
            c.set_collision_profile_name("NoCollision")
            n += c.get_instance_count()
    log("removed %d old, placed %s, %d foliage instances on the map, saved %s" % (len(old), count, n, unreal.EditorLoadingAndSavingUtils.save_map(world, base.MAP)))


def do_check(_):
    sub, world = base.load()
    unreal.AutomationLibrary.finish_loading_before_screenshot()                    # freshly built meshes have no collision until then
    acts = sub.get_all_level_actors()
    land = {a for a in acts if a.get_actor_label() in GROUND or a.get_actor_label().startswith("G29_DormIsland_Cliff")}
    rest = [a for a in acts if a not in land]

    def top(x, y, ignore=rest, z=3000.0):
        h = unreal.SystemLibrary.line_trace_single(world, V(x, y, z), V(x, y, -800.0), unreal.TraceTypeQuery.TRACE_TYPE_QUERY1, True, ignore, unreal.DrawDebugTrace.NONE, True)
        h = h[0] if isinstance(h, tuple) else h
        t = h.to_tuple() if h else None
        return (t[4].z, t[9].get_actor_label() if t[9] else "?") if t and t[0] else (None, None)
    bad, n = [], 0
    for x in range(8800, 13551, 125):
        for y in range(-18540, -14120, 130):
            z, who = top(x, y)
            n += 1
            if z is None or (abs(z - 441) > 2.5 and not (x < 9950 and y > -15300)) or z > 443 or who in (None, "?") or "Cliff" in who:
                bad.append((x, y, z and round(z), who))
    log("inside the fence: %d points, off the old height: %s" % (n, bad[:12]))
    log("bridge line %s" % [(x, round(top(x, -14400)[0] or -999)) for x in range(7800, 9900, 150)])
    log("bridge sides %s" % [(y, round(top(8650, y)[0] or -999)) for y in range(-15000, -13799, 100)])
    log("pier line %s" % [(x, round(top(x, -14900)[0] or -999)) for x in range(13600, 16700, 200)])
    out = []
    for a in acts:
        label, p = a.get_actor_label(), a.get_actor_location()
        if a in land or not (7000 < p.x < 17400 and -21500 < p.y < -11000) or not isinstance(a, (unreal.StaticMeshActor, unreal.ChoppableTree)):
            continue
        if any(k in label for k in ("Cell", "Boat", "Buoy", "Cage", "Bridge", "Pier", "G28", "Strait", "SeaStack")) or 8785 < p.x < 13540 and -18540 < p.y < -14130:
            continue
        g, who = top(p.x, p.y)
        o, e = a.get_actor_bounds(False)
        if g is None:
            continue
        if o.z - e.z > g + 3 or o.z + e.z < g + 8:
            out.append("%s z %.0f bottom %.0f top %.0f ground %.0f %s" % (label, p.z, o.z - e.z, o.z + e.z, g, who))
    log("in the air or buried: %d" % len(out))
    for q in out[:40]:
        log(q)


if __name__ == "__main__":
    args = sys.argv[1:] if sys.argv[-1] != sys.argv[0] else []
    step = next(a for a in args if a in ("mats", "import", "map", "check"))
    {"mats": lambda _: do_mats(), "import": do_import, "map": do_map, "check": do_check}[step]([a for a in args if a.startswith("SM_")])
