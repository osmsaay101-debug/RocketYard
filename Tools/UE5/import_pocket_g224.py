"""
G-224: the inside of a pocket for the search at the X-ray. Can run again.

  Tools/Blender/build_pocket_g224.py  -> Security/SM_PocketInside, SM_GoodsWrap (no collision, no Nanite), their sheets with the dorm's
  Security/M_PocketCloth              the pocket's cloth: the guard's detector shines through it. "Scan" = its light in the plane of the goods as seen
                                      from the pocket's origin (across, up, radius, how far that plane is; cm), "ScanColor"

  UnrealEditor-Cmd.exe RocketYard.uproject -run=pythonscript -script="Tools/UE5/import_pocket_g224.py"
"""
import os
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
sys.argv = sys.argv[:1]
with open(os.path.join(HERE, "import_sports_g179.py"), encoding="utf-8") as f:
    code = f.read().split("\nfor what in WHAT:")[0].replace("[G179]", "[G224]")
exec(compile(code, "import_sports_g179.py", "exec"))
MEL, DEST = unreal.MaterialEditingLibrary, "/Game/Art/Security"

# The pixel is moved along the line of sight into the plane of the goods, so that the light lies exactly where the rules have it, whatever the folds do
CODE = """
float Deep = max(P.x, 6.0);
float2 At = P.yz * (Scan.w / Deep) - Scan.xy;
float D = length(At) / Scan.z;
float Ahead = smoothstep(8.0, 16.0, P.x);
float Disc = 1.0 - smoothstep(0.93, 1.03, D);
float Rim = exp(-pow((D - 0.96) / 0.055, 2.0));
float Glow = exp(-2.2 * max(D - 1.0, 0.0));
float Up = clamp(At.y / Scan.z, 1.0, 9.0);
float Grip = 1.0 - smoothstep(0.24, 0.40, length(At / Scan.z - float2(0.16 * (Up - 1.0), Up)));
float Weave = 0.86 + 0.14 * sin(P.y * 21.0) * sin(P.z * 21.0);
float Core = 0.55 + 0.45 * smoothstep(0.0, 0.9, D);
float Lit = (0.95 * Disc * Core + 1.5 * Rim + 0.16 * Glow * (1.0 - Disc)) * Weave * Ahead;
float Shade = 1.0 - 0.45 * Grip * (1.0 - Disc) * Ahead;
return float4(Color * Lit, Shade);
"""


def material():
    path = DEST + "/M_PocketCloth"
    if EAL.does_asset_exist(path):                                                    # emptying one that is there brings the editor down
        EAL.delete_asset(path)
    mat = TOOLS.create_asset("M_PocketCloth", DEST, unreal.Material, unreal.MaterialFactoryNew())
    MEL.delete_all_material_expressions(mat)
    mat.set_editor_property("two_sided", True)

    def node(kind, x, y, **props):
        n = MEL.create_material_expression(mat, kind, x, y)
        for k, v in props.items():
            n.set_editor_property(k, v)
        return n

    P = unreal.MaterialProperty
    T, S = unreal.MaterialExpressionTextureSample, unreal.MaterialSamplerType
    bc = node(T, -700, -300, texture=unreal.load_asset(TEX["BC"]))
    nm = node(T, -700, 0, texture=unreal.load_asset(TEX["N"]), sampler_type=S.SAMPLERTYPE_NORMAL)
    orm = node(T, -700, 300, texture=unreal.load_asset(TEX["ORM"]), sampler_type=S.SAMPLERTYPE_MASKS)
    at = node(unreal.MaterialExpressionLocalPosition, -900, 600)
    scan = node(unreal.MaterialExpressionVectorParameter, -900, 700, parameter_name="Scan", default_value=unreal.LinearColor(0, 0, 5, 34))
    four = node(unreal.MaterialExpressionAppendVector, -700, 700)
    color = node(unreal.MaterialExpressionVectorParameter, -900, 900, parameter_name="ScanColor", default_value=unreal.LinearColor(.1, 1, .3, 1))
    code = node(unreal.MaterialExpressionCustom, -450, 650, output_type=unreal.CustomMaterialOutputType.CMOT_FLOAT4, code=CODE.strip(), description="PocketScan")
    pins = []
    for name in ("P", "Scan", "Color"):
        p = unreal.CustomInput()
        p.set_editor_property("input_name", name)
        pins.append(p)
    code.set_editor_property("inputs", pins)
    lit = node(unreal.MaterialExpressionComponentMask, -200, 600, r=True, g=True, b=True, a=False)
    shade = node(unreal.MaterialExpressionComponentMask, -200, 750, r=False, g=False, b=False, a=True)
    base = node(unreal.MaterialExpressionMultiply, -200, -300)
    glow = node(unreal.MaterialExpressionMultiply, 0, 600)
    half = node(unreal.MaterialExpressionAdd, -200, 450, const_b=.25)
    links = [MEL.connect_material_expressions(*l) for l in (
        (at, "", code, "P"), (scan, "", four, "A"), (scan, "A", four, "B"), (four, "", code, "Scan"), (color, "", code, "Color"), (code, "", lit, ""), (code, "", shade, ""),
        (bc, "RGB", base, "A"), (shade, "", base, "B"), (bc, "RGB", half, "A"), (lit, "", glow, "A"), (half, "", glow, "B"))]
    links += [MEL.connect_material_property(*l) for l in ((base, "", P.MP_BASE_COLOR), (nm, "RGB", P.MP_NORMAL), (orm, "G", P.MP_ROUGHNESS), (orm, "R", P.MP_AMBIENT_OCCLUSION), (glow, "", P.MP_EMISSIVE_COLOR))]
    MEL.recompile_material(mat)
    log("M_PocketCloth links %s saved %s" % (links, EAL.save_loaded_asset(mat, only_if_is_dirty=False)), all(links))
    return mat


def mesh(name, mi):
    unreal.load_module("StaticMeshEditor")
    sm = unreal.get_editor_subsystem(unreal.StaticMeshEditorSubsystem) or unreal.new_object(unreal.StaticMeshEditorSubsystem)
    o = unreal.FbxImportUI()
    o.import_mesh, o.import_textures, o.import_materials, o.import_as_skeletal = True, False, False, False
    d = o.static_mesh_import_data
    d.combine_meshes, d.generate_lightmap_u_vs, d.auto_generate_collision = True, False, False
    d.normal_import_method = unreal.FBXNormalImportMethod.FBXNIM_IMPORT_NORMALS
    m = task(west.SRC + name + ".fbx", DEST, name, o)
    if not m:
        return log(name + ": not imported", False)
    for i in range(len(m.static_materials)):
        m.set_material(i, mi)
    sm.remove_collisions(m)
    b = m.get_bounding_box()
    log("%s %s..%s cm, %d triangles, saved %s" % (name, b.min, b.max, m.get_num_triangles(0), EAL.save_loaded_asset(m, only_if_is_dirty=False)))


sheets = {n: ["T_%s_%s" % (n, s) for s in ("BC", "N", "ORM")] for n in ("PocketInside", "GoodsWrap")}
west.import_textures(sheets["PocketInside"] + sheets["GoodsWrap"])
wrap = west.instance("MI_Dorm_GoodsWrap", "M_Dorm_Baked", dict(zip(("BC", "N", "ORM"), sheets["GoodsWrap"])))
TEX = {s: "%s/T_PocketInside_%s" % (west.TEXS, s) for s in ("BC", "N", "ORM")}
mesh("SM_PocketInside", material())
mesh("SM_GoodsWrap", wrap)
log("zz done, %d wrong %s" % (len(bad), bad))
