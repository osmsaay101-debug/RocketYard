# G-06: GPU wind and push for the cornfield (runs in the editor, no map change).
# - MPC_Farm: Player0..7 (the prisoners' places, w = 1 when used), HarvestPulse (a picked cob: xyz, w = time), FarmTime
#   (ADenseCornfieldManager writes them on every machine with a screen).
# - M_Farm_CornGreen_Wind / M_Farm_CornGold_Wind: copies of the corn materials with a World Position Offset:
#   wind sway, the corn parting around every prisoner and a short shake where a cob was picked. Bending grows with
#   the height (LocalPosition.z + HeightOffset), so the stalk's foot stays in the ground.
# - MI_Farm_CornGreen_Wind_Cob / MI_Farm_CornGold_Wind_Cob: the same with HeightOffset 152 for the cob that hangs at
#   152 cm on the stalk (ACornStalkHarvestActor puts them on its cob).
# - SM_Farm_DenseCornCluster gets the wind materials (the pumpkins and the scarecrow keep the plain ones).
import unreal

FARM = "/Game/Art/MapOverhaul/Farm"
MAT = FARM + "/Materials"
at = unreal.AssetToolsHelpers.get_asset_tools()
eal = unreal.EditorAssetLibrary
mel = unreal.MaterialEditingLibrary
LOG = []


def log(s):
    LOG.append(s)
    unreal.log_warning("G06ASSET " + s)


# ---------------------------------------------------------------- MPC_Farm
mpc_path = FARM + "/MPC_Farm"
if eal.does_asset_exist(mpc_path):
    mpc = unreal.load_asset(mpc_path)
else:
    mpc = at.create_asset("MPC_Farm", FARM, unreal.MaterialParameterCollection, unreal.MaterialParameterCollectionFactoryNew())
vec = []
for i in range(8):
    p = unreal.CollectionVectorParameter()
    p.set_editor_property("parameter_name", "Player%d" % i)
    p.set_editor_property("default_value", unreal.LinearColor(0, 0, -100000, 0))
    vec.append(p)
p = unreal.CollectionVectorParameter()
p.set_editor_property("parameter_name", "HarvestPulse")
p.set_editor_property("default_value", unreal.LinearColor(0, 0, -100000, -100))
vec.append(p)
sc = unreal.CollectionScalarParameter()
sc.set_editor_property("parameter_name", "FarmTime")
sc.set_editor_property("default_value", 0.0)
mpc.set_editor_property("vector_parameters", vec)
mpc.set_editor_property("scalar_parameters", [sc])
eal.save_loaded_asset(mpc)
log("MPC_Farm: %d vector, 1 scalar" % len(vec))

HLSL = r"""
float h = saturate((LZ + HO) / 280.0);
float bend = h * h;
float ph = dot(WP.xy, float2(0.0019, 0.0011)) + T * 1.25;
float gust = 0.65 + 0.35 * sin(T * 0.37 + WP.x * 0.0004);
float2 sway = float2(sin(ph), 0.45 * sin(ph * 0.71 + 1.9)) * (7.0 * gust) * bend;
float2 push = float2(0.0, 0.0);
float4 P[8] = { P0, P1, P2, P3, P4, P5, P6, P7 };
[unroll] for (int i = 0; i < 8; i++)
{
    float2 d = WP.xy - P[i].xy;
    float dist = length(d);
    float k = saturate(1.0 - dist / 210.0) * P[i].w * step(abs(WP.z - P[i].z), 450.0);
    push += (d / max(dist, 1.0)) * k;
}
float pl = min(length(push), 1.0);
float2 pdir = push / max(length(push), 0.0001);
float2 open = pdir * pl * 95.0 * bend;
float age = T - HP.w;
float hd = length(WP.xy - HP.xy);
float shake = (age >= 0.0 && age < 1.2) ? sin(age * 38.0) * exp(-age * 4.0) * saturate(1.0 - hd / 260.0) * 14.0 * bend : 0.0;
return float3(sway + open + float2(shake, shake * 0.6), -pl * 35.0 * bend);
"""


def coll(m, name, x, y):
    e = mel.create_material_expression(m, unreal.MaterialExpressionCollectionParameter, x, y)
    e.set_editor_property("collection", mpc)
    e.set_editor_property("parameter_name", name)
    return e


def wind_material(src, dst_name):
    dst = MAT + "/" + dst_name
    if eal.does_asset_exist(dst):
        eal.delete_asset(dst)
    m = eal.duplicate_asset(src, dst)
    m.set_editor_property("used_with_instanced_static_meshes", True)
    x, y = -1400, 900
    custom = mel.create_material_expression(m, unreal.MaterialExpressionCustom, -500, y)
    custom.set_editor_property("code", HLSL)
    custom.set_editor_property("output_type", unreal.CustomMaterialOutputType.CMOT_FLOAT3)
    custom.set_editor_property("description", "G06 Corn Wind")
    names = ["WP", "LZ", "HO", "T", "P0", "P1", "P2", "P3", "P4", "P5", "P6", "P7", "HP"]
    ins = []
    for n in names:
        ci = unreal.CustomInput()
        ci.set_editor_property("input_name", n)
        ins.append(ci)
    custom.set_editor_property("inputs", ins)
    wp = mel.create_material_expression(m, unreal.MaterialExpressionWorldPosition, x, y)
    wp.set_editor_property("world_position_shader_offset", unreal.WorldPositionIncludedOffsets.WPT_EXCLUDE_ALL_SHADER_OFFSETS)
    lp = mel.create_material_expression(m, unreal.MaterialExpressionLocalPosition, x, y + 120)
    mask = mel.create_material_expression(m, unreal.MaterialExpressionComponentMask, x + 250, y + 120)
    mask.set_editor_property("r", False)
    mask.set_editor_property("g", False)
    mask.set_editor_property("b", True)
    mask.set_editor_property("a", False)
    mel.connect_material_expressions(lp, "", mask, "")
    ho = mel.create_material_expression(m, unreal.MaterialExpressionScalarParameter, x, y + 240)
    ho.set_editor_property("parameter_name", "HeightOffset")
    ho.set_editor_property("default_value", 0.0)
    t = coll(m, "FarmTime", x, y + 360)
    src_nodes = {"WP": wp, "LZ": mask, "HO": ho, "T": t}
    for i in range(8):
        src_nodes["P%d" % i] = coll(m, "Player%d" % i, x, y + 480 + 110 * i)
    src_nodes["HP"] = coll(m, "HarvestPulse", x, y + 480 + 110 * 8)
    for n in names:
        ok = mel.connect_material_expressions(src_nodes[n], "", custom, n)
        if not ok:
            log("  could not connect %s" % n)
    mel.connect_material_property(custom, "", unreal.MaterialProperty.MP_WORLD_POSITION_OFFSET)
    mel.recompile_material(m)
    eal.save_loaded_asset(m)
    log("%s from %s, %d nodes" % (dst_name, src, mel.get_num_material_expressions(m)))
    return m


green = wind_material(MAT + "/M_Farm_CornGreen", "M_Farm_CornGreen_Wind")
gold = wind_material(MAT + "/M_Farm_CornGold", "M_Farm_CornGold_Wind")


def cob_instance(parent, name):
    path = MAT + "/" + name
    if eal.does_asset_exist(path):
        eal.delete_asset(path)
    mi = at.create_asset(name, MAT, unreal.MaterialInstanceConstant, unreal.MaterialInstanceConstantFactoryNew())
    mel.set_material_instance_parent(mi, parent)
    mel.set_material_instance_scalar_parameter_value(mi, "HeightOffset", 152.0)
    mel.update_material_instance(mi)
    eal.save_loaded_asset(mi)
    log("%s (HeightOffset 152)" % name)


cob_instance(green, "MI_Farm_CornGreen_Wind_Cob")
cob_instance(gold, "MI_Farm_CornGold_Wind_Cob")

mesh = unreal.load_asset(FARM + "/SM_Farm_DenseCornCluster")
mats = list(mesh.static_materials)
for i, sm in enumerate(mats):
    n = sm.material_interface.get_name() if sm.material_interface else ""
    if n == "M_Farm_CornGreen":
        mesh.set_material(i, green)
    elif n == "M_Farm_CornGold":
        mesh.set_material(i, gold)
eal.save_loaded_asset(mesh)
log("SM_Farm_DenseCornCluster: %s" % [m.material_interface.get_name() for m in mesh.static_materials])
unreal.SystemLibrary.execute_console_command(None, "QUIT_EDITOR")
