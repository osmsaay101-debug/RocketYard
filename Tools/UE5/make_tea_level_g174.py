"""
G-174: the tea gets lower in the glasses of the game tables, and a cigarette that was pressed out stays black. No map is opened or saved. Can run again.

  /Game/Art/Props/YardTables   M_Yard_TeaLevel, M_Yard_TeaShell: M_Yard_Set and M_Yard_Glass (import_yard_tables_g128.py) for SM_Yard_Tea, whose vertices move.
                               ATableTea puts them on. On the table, per instance: data 0 = how full (0..1), 1 = only the saucer is there. A glass by itself, as
                               primitive data: 0 = how full, 2 = 1: it is one, without its saucer. The surface of the tea stays level when the glass tips.
                               G-182: instance data 2 3 4, or primitive data 3 4 5 = the colour of an oralet; black: tea.
  /Game/Art/Props/Smoking      M_Cigarette: primitive data 3 = burnt, but cold

  UnrealEditor-Cmd.exe RocketYard.uproject -run=pythonscript -AllowCommandletRendering -script="Tools/UE5/make_tea_level_g174.py [tea]"     tea: only the glasses
"""
import sys

import unreal

EAL, MEL, TOOLS, P = unreal.EditorAssetLibrary, unreal.MaterialEditingLibrary, unreal.AssetToolsHelpers.get_asset_tools(), unreal.MaterialProperty
DEST = "/Game/Art/Props/YardTables"
CIGARETTE = "/Game/Art/Props/Smoking/M_Cigarette"


def log(m):
    unreal.log_warning("VV [G174] " + m)


def finish(m):
    MEL.layout_material_expressions(m)
    MEL.recompile_material(m)
    s = MEL.get_statistics(m)                                                                  # waits for the shaders; none: they do not compile
    log("%s: %d vertex, %d pixel instructions" % (m.get_name(), s.num_vertex_shader_instructions, s.num_pixel_shader_instructions))
    EAL.save_loaded_asset(m, only_if_is_dirty=False)


class Graph:
    """Made from nothing every time, in the same asset: the game's class may hold it already"""

    def __init__(self, name, **props):
        path = DEST + "/" + name
        self.m, self.y = unreal.load_asset(path) if EAL.does_asset_exist(path) else TOOLS.create_asset(name, DEST, unreal.Material, unreal.MaterialFactoryNew()), -600
        MEL.delete_all_material_expressions(self.m)
        self.m.set_editor_properties(props)

    def node(self, cls, *links, **props):
        n = MEL.create_material_expression(self.m, getattr(unreal, "MaterialExpression" + cls), -1400 + 300 * min(len(links), 3), self.y)
        self.y += 140
        for k, v in props.items():
            n.set_editor_property(k, v)
        for pin, src, out in links:
            assert MEL.connect_material_expressions(src, out, n, pin), (cls, pin)
        return n

    def custom(self, code, size, *links):
        c, ins = self.node("Custom", code=code.strip(), output_type=getattr(unreal.CustomMaterialOutputType, "CMOT_FLOAT%d" % size)), []
        for name, _, _ in links:
            i = unreal.CustomInput()
            i.set_editor_property("input_name", name)
            ins.append(i)
        c.set_editor_property("inputs", ins)
        for name, src, out in links:
            assert MEL.connect_material_expressions(src, out, c, name), name
        return c

    def scalar(self, name, value, **more):
        return self.node("ScalarParameter", parameter_name=name, default_value=value, **more)

    def of_glass(self, name, index):
        return self.scalar(name, 0.0, use_custom_primitive_data=True, primitive_data_index=index)  # nobody has set it: 0 in the game, whatever stands here

    def out(self, n, pin, prop):
        assert MEL.connect_material_property(n, pin, getattr(P, "MP_" + prop)), prop

    def move(self, code, *links):
        """World position offset from cm in the glass"""
        at = self.node("LocalPosition")
        by = self.custom(code, 3, ("At", at, ""), *links)
        S, D = unreal.MaterialVectorCoordTransformSource, unreal.MaterialVectorCoordTransform
        self.out(self.node("Transform", ("", by, ""), transform_source_type=S.TRANSFORMSOURCE_INSTANCE, transform_type=D.TRANSFORM_WORLD), "", "WORLD_POSITION_OFFSET")

    def up(self):
        S, D = unreal.MaterialVectorCoordTransformSource, unreal.MaterialVectorCoordTransform
        z = self.node("Constant3Vector", constant=unreal.LinearColor(0.0, 0.0, 1.0, 0.0))
        return self.node("Transform", ("", z, ""), transform_source_type=S.TRANSFORMSOURCE_WORLD, transform_type=D.TRANSFORM_INSTANCE)


# SM_Yard_Tea (cm): the tea is what lies inside 2.45 and over 1.15; its surface is at 8.40, the rim of the glass at 10.4. The rest of the slot is the saucer with what lies on it.
TEA = """
struct FGlass
{
	// how wide the tea is at that height
	float Wide(float z)
	{
		const float Z[12] = { 1.72, 2.32, 3.02, 3.92, 4.82, 5.52, 6.32, 7.42, 8.10, 8.40, 9.00, 9.60 };
		const float R[12] = { 2.13, 2.23, 2.19, 1.97, 1.71, 1.61, 1.69, 1.93, 2.22, 2.29, 2.30, 2.40 };
		float r = R[0];
		for (int i = 0; i < 11; ++i)
		{
			r = z > Z[i] ? lerp(R[i], R[i + 1], saturate((z - Z[i]) / (Z[i + 1] - Z[i]))) : r;
		}
		return r;
	}
} Glass;
const float3 Stays = float3(0, 0, 0);
float off = length(At.xy);
if (off > 2.45 || At.z < 1.15)
{
	return Alone > 0.5 ? float3(0, 0, 0.7) - At : Stays;
}
float full = Alone > 0.5 ? OwnFull : Full;
if (full < 0.01 || (Alone < 0.5 && Away > 0.5))
{
	return float3(0, 0, 1.4) - At;
}
float3 up = normalize(Up);
float2 slope = -up.xy / max(up.z, 0.35);
slope *= min(1, 1.5 / max(length(slope), 0.001));
float high = lerp(1.9, 8.40, saturate(full));
float2 way = At.xy / max(off, 0.001);
float part = saturate(off / Glass.Wide(At.z));
float z = high;
for (int k = 0; k < 4; ++k)
{
	z = clamp(high + dot(slope, way) * part * Glass.Wide(z), 1.75, 9.9);
}
if (At.z < 8.3 && At.z <= z)
{
	return Stays;
}
return float3(way * part * Glass.Wide(z), z) - At;
"""


# what is in the glass: its colour, and w = 1 when it is not the tea of the picture; told by where the point is before it moves
DRINK = """
float3 c = Alone > 0.5 ? Own : Its;
return float4(c, length(At.xy) <= 2.45 && At.z >= 1.15 && dot(c, 1) > 0.001 ? 1 : 0);
"""


def tea():
    g, S = Graph("M_Yard_TeaLevel", used_with_instanced_static_meshes=True), unreal.MaterialSamplerType
    own = g.node("VectorParameter", parameter_name="OwnDrink", default_value=unreal.LinearColor(0, 0, 0, 0), use_custom_primitive_data=True, primitive_data_index=3)
    its = g.node("PerInstanceCustomData3Vector", data_index=2)
    drink = g.node("VertexInterpolator", ("", g.custom(DRINK, 4, ("At", g.node("LocalPosition"), ""), ("Own", own, ""), ("Its", its, ""), ("Alone", g.of_glass("Alone", 2), "")), ""))
    for k, kind in (("BC", S.SAMPLERTYPE_COLOR), ("N", S.SAMPLERTYPE_NORMAL), ("ORM", S.SAMPLERTYPE_MASKS)):
        t = g.node("TextureSampleParameter2D", parameter_name=k, texture=unreal.load_asset(DEST + "/T_Yard_Set_" + k), sampler_type=kind)
        for pin, prop in {"BC": (), "N": (("RGB", "NORMAL"),), "ORM": (("R", "AMBIENT_OCCLUSION"), ("G", "ROUGHNESS"), ("B", "METALLIC"))}[k]:
            g.out(t, pin, prop)
        if k == "BC":
            # as in M_Yard_Set
            g.out(g.custom("float Red = saturate((C.r - C.b * 4 - 0.02) * 8); float Ember = Red * smoothstep(0.55, 0.9, C.r); float3 Tea = C * lerp(1, float3(0.52, 0.17, 0.07), Red * (1 - Ember)); return lerp(Tea, D.rgb * lerp(0.55, 1.25, saturate(C.r / 0.7)), D.w);", 3, ("C", t, "RGB"), ("D", drink, "")), "", "BASE_COLOR")
            hot = g.custom("float Red = saturate((C.r - C.b * 4 - 0.02) * 8); float Ember = Red * smoothstep(0.55, 0.9, C.r); return lerp(C * (Ember * EmberGlow + Red * TeaGlow), D.rgb * TeaGlow, D.w);", 3, ("C", t, "RGB"), ("D", drink, ""),
                           ("EmberGlow", g.scalar("EmberGlow", 0.9), ""), ("TeaGlow", g.scalar("TeaGlow", 0.07), ""))
            g.out(g.node("EyeAdaptationInverse", ("LightValueInput", hot, "")), "", "EMISSIVE_COLOR")
    g.move(TEA, ("Up", g.up(), ""), ("Full", g.node("PerInstanceCustomData", data_index=0, const_default_value=1.0), ""), ("Away", g.node("PerInstanceCustomData", data_index=1, const_default_value=0.0), ""),
           ("OwnFull", g.of_glass("OwnFull", 0), ""), ("Alone", g.of_glass("Alone", 2), ""))
    finish(g.m)

    g = Graph("M_Yard_TeaShell", used_with_instanced_static_meshes=True, blend_mode=unreal.BlendMode.BLEND_TRANSLUCENT, translucency_lighting_mode=unreal.TranslucencyLightingMode.TLM_SURFACE_PER_PIXEL_LIGHTING)
    rim = g.node("Fresnel", exponent=2.6, base_reflect_fraction=0.02)
    g.out(g.node("Constant3Vector", constant=unreal.LinearColor(0.55, 0.62, 0.64, 1.0)), "", "BASE_COLOR")
    g.out(g.node("Constant", r=0.05), "", "ROUGHNESS")
    g.out(g.node("Constant", r=0.6), "", "SPECULAR")
    g.out(g.node("LinearInterpolate", ("A", g.scalar("Middle", 0.04), ""), ("B", g.scalar("Edge", 0.55), ""), ("Alpha", rim, "")), "", "OPACITY")
    g.move("return Alone < 0.5 && Away > 0.5 ? float3(0, 0, 0.4) - At : float3(0, 0, 0);", ("Away", g.node("PerInstanceCustomData", data_index=1, const_default_value=0.0), ""), ("Alone", g.of_glass("Alone", 2), ""))
    finish(g.m)


def cigarette():
    m = unreal.load_asset(CIGARETTE)
    todo, seen, found = [MEL.get_material_property_input_node(m, p) for p in (P.MP_BASE_COLOR, P.MP_EMISSIVE_COLOR, P.MP_WORLD_POSITION_OFFSET)], set(), {}
    while todo:
        n = todo.pop()
        if not n or n.get_path_name() in seen:
            continue
        seen.add(n.get_path_name())
        if isinstance(n, unreal.MaterialExpressionCustom):
            found[n.get_editor_property("description")] = n
        if isinstance(n, unreal.MaterialExpressionParameter):
            found["param " + str(n.get_editor_property("parameter_name"))] = n
        todo += list(MEL.get_inputs_for_material_expression(m, n))
    log("M_Cigarette: " + ", ".join(sorted(found)))
    if "param Burnt" in found:
        return finish(m)
    burnt = MEL.create_material_expression(m, unreal.MaterialExpressionScalarParameter, -1700, 900)
    burnt.set_editor_properties({"parameter_name": "Burnt", "default_value": 0.0, "use_custom_primitive_data": True, "primitive_data_index": 3})
    # the ash shows as on a lit one; black at the end as on a butt that lies there, and it does not glow
    for i, (title, pin) in enumerate((("Move", "Lit"), ("Fire", "Lies"))):
        most = MEL.create_material_expression(m, unreal.MaterialExpressionMax, -1500, 900 + 160 * i)
        assert MEL.connect_material_expressions(found["param " + pin], "", most, "A") and MEL.connect_material_expressions(burnt, "", most, "B")
        assert MEL.connect_material_expressions(most, "", found[title], pin), title
    finish(m)


tea()
if "tea" not in sys.argv[1:]:
    cigarette()
log("DONE")
