"""
G-168: what the roulette table (ARouletteTable) needs besides its code. No map is opened or saved. Can run again.

  /Game/Art/Ships/Casino/M_Casino_Tint   one material for chips, tags, brass and frames: every instance has its own colour.
                                         Custom data 0-2 colour, 3 how much of its own light, 4 how much it is metal
  /Game/Data/DT_CasinoRules              from Content/Data/DT_CasinoRules.csv (new column RouletteMaxFields)

  UnrealEditor-Cmd.exe RocketYard.uproject -run=pythonscript -nullrhi -script="Tools/UE5/roulette_look_g168.py"
"""
import unreal

EAL, MEL, P = unreal.EditorAssetLibrary, unreal.MaterialEditingLibrary, unreal.MaterialProperty
DEST, NAME = "/Game/Art/Ships/Casino", "M_Casino_Tint"

# The chips' vertices carry the kit's colours: the spots on the edge stay ivory, everything else becomes the player's, with the printed number dark on
# it (from above an ivory middle made every chip look white). The engine's shapes have white vertices: all colour.
COLOR = """
float Shape = step(0.97, min(C.r, min(C.g, C.b)));
float Ivory = smoothstep(0.36, 0.5, C.g) * (1 - Shape);
float Middle = step(length(At.xy), 1.45) * (1 - Shape);
float Print = (1 - Ivory) * Middle;
return lerp(Tint * lerp(1, 0.07, Print), C * 0.65, Ivory * (1 - Middle));
"""


def log(m):
    unreal.log_warning("VV [G168] " + m)


def tint():
    path = DEST + "/" + NAME
    if EAL.does_asset_exist(path) and not EAL.delete_asset(path):
        raise RuntimeError("[G168] %s could not be deleted" % path)
    m = unreal.AssetToolsHelpers.get_asset_tools().create_asset(NAME, DEST, unreal.Material, unreal.MaterialFactoryNew())
    m.set_editor_property("used_with_instanced_static_meshes", True)
    row = [0]

    def node(cls, *links, **props):
        n = MEL.create_material_expression(m, getattr(unreal, "MaterialExpression" + cls), -1200 + 300 * min(len(links), 3), row[0])
        row[0] += 140
        for k, v in props.items():
            n.set_editor_property(k, v)
        for pin, src in links:
            assert MEL.connect_material_expressions(src, "", n, pin), (cls, pin)
        return n

    def out(n, prop):
        assert MEL.connect_material_property(n, "", getattr(P, "MP_" + prop)), prop

    paint = node("PerInstanceCustomData3Vector", data_index=0, const_default_value=unreal.LinearColor(1.0, 1.0, 1.0, 1.0))
    glow = node("PerInstanceCustomData", data_index=3, const_default_value=0.0)
    metal = node("PerInstanceCustomData", data_index=4, const_default_value=0.0)
    base = node("Custom", code=COLOR.strip(), output_type=unreal.CustomMaterialOutputType.CMOT_FLOAT3)
    ins = []
    for name in ("C", "At", "Tint"):
        i = unreal.CustomInput()
        i.set_editor_property("input_name", name)
        ins.append(i)
    base.set_editor_property("inputs", ins)
    for name, src in (("C", node("VertexColor")), ("At", node("LocalPosition")), ("Tint", paint)):
        assert MEL.connect_material_expressions(src, "", base, name), name
    out(base, "BASE_COLOR")
    out(metal, "METALLIC")
    out(node("LinearInterpolate", ("Alpha", metal), const_a=0.62, const_b=0.34), "ROUGHNESS")
    out(node("Constant", r=0.3), "SPECULAR")
    hot = node("Multiply", ("A", paint), ("B", glow))
    out(node("EyeAdaptationInverse", ("LightValueInput", hot)), "EMISSIVE_COLOR")
    MEL.layout_material_expressions(m)
    MEL.recompile_material(m)
    EAL.save_loaded_asset(m, only_if_is_dirty=False)
    log("%s, instanced %s" % (NAME, m.get_editor_property("used_with_instanced_static_meshes")))


def rules():
    table = unreal.load_asset("/Game/Data/DT_CasinoRules")
    csv = unreal.Paths.convert_relative_path_to_full(unreal.Paths.project_content_dir()) + "Data/DT_CasinoRules.csv"
    if not table or not unreal.DataTableFunctionLibrary.fill_data_table_from_csv_file(table, csv):
        raise RuntimeError("[G168] DT_CasinoRules not filled")
    EAL.save_loaded_asset(table, only_if_is_dirty=False)
    log("DT_CasinoRules: RouletteMaxFields %s" % list(unreal.DataTableFunctionLibrary.get_data_table_column_as_string(table, "RouletteMaxFields")))


tint()
rules()
log("done")
