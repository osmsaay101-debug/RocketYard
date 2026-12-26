"""
G-136: the sea seen from inside (URYUnderwaterView switches it on while the camera is under water).
  M_UnderwaterView  post process before the depth of field, so at the render resolution and smoothed with everything else.
                    Scalars SurfaceZ (height of the water, cm), Light (0 night .. 1 day), Reach (cm: how far one sees), Soft (G-174: the blue light in the shadows), colours Deep, Mid, Up, Glint
  M_UnderwaterHush  takes the see-through things out of the picture: light beams, foam and smoke are drawn after the first one

  To change one of them, delete its .uasset file and run this again (URYUnderwaterView holds them from the start of the engine, so their
  nodes cannot be replaced; it only warns when they are missing).
  UnrealEditor-Cmd.exe RocketYard.uproject -run=pythonscript -script="Tools/UE5/make_underwater_g136.py"
"""
import unreal

DIR = "/Game/Art/VFX/Water"
Assets = unreal.EditorAssetLibrary
MEL = unreal.MaterialEditingLibrary
Tools = unreal.AssetToolsHelpers.get_asset_tools()

WOBBLE = "return UV + Amount * float2(sin(UV.y * 19.0 + Time * 1.5) + 0.6 * sin(UV.x * 11.0 - Time * 1.1), cos(UV.x * 15.0 + Time * 1.3) + 0.6 * sin(UV.y * 9.0 + Time * 0.9));"

# All light of the water is given as it should look on the screen (Inv takes the auto exposure back out); the scene keeps its own light.
CODE = """
struct FSea
{
	// The net of bright lines that sunlight draws under waves: the borders between cells whose middles wander. One mesh is about 1 unit.
	float Net(float2 P, float T)
	{
		P += 0.20 * sin(P.yx * 2.3 + T * float2(0.53, -0.41)) + 0.07 * sin(P.yx * 6.1 - T * float2(0.90, 0.70));
		float2 Cell = floor(P);
		float First = 8.0;
		float Second = 8.0;
		[unroll] for (int y = -1; y <= 1; ++y)
		{
			[unroll] for (int x = -1; x <= 1; ++x)
			{
				float2 C = Cell + float2(x, y);
				float2 H = frac(sin(float2(dot(C, float2(127.1, 311.7)), dot(C, float2(269.5, 183.3)))) * 43758.5);
				float2 To = C + 0.5 + 0.40 * sin(T * 0.8 + 6.2832 * H) - P;
				float Dist = length(To);
				Second = min(Second, max(First, Dist));
				First = min(First, Dist);
			}
		}
		return pow(saturate(1.0 - 1.05 * (Second - First)), 5.0);
	}
	// Where light comes through the waves in bundles
	float Bundle(float2 P, float T)
	{
		float2 Q = P + 0.9 * sin(P.yx * float2(0.71, 0.93) + T * float2(0.21, -0.17));
		float S = sin(Q.x * 1.9 + T * 0.23) * sin(Q.y * 1.6 - T * 0.19) + 0.5 * sin(Q.x * 4.3 - Q.y * 3.1 + T * 0.4);
		return pow(saturate(0.5 + 0.42 * S), 3.0);
	}
};
FSea Sea;
float3 D = -normalize(ToEye);
float Far = min(Depth / max(dot(D, ResolvedView.ViewForward), 0.05), 200000.0);
float Under = max(SurfaceZ - Eye.z, 2.0);
float ToRoof = D.z > 0.0 ? Under / max(D.z, 1e-4) : 1e6;
float2 Lean = float2(0.46, 0.27); // the light falls in a little from the side
float Day = lerp(Night, 1.0, Light);

// The water itself: turquoise above, deep blue below, darker the deeper the eye is
float3 Water = lerp(Deep, Mid, smoothstep(-0.95, 0.10, D.z));
Water = lerp(Water, Up, 0.75 * smoothstep(0.05, 0.95, D.z));
Water *= lerp(1.0, 0.68, saturate(Under / 420.0)) * Day;

float3 Out;
if (ToRoof < Far)
{
	// The under side of the surface. Steeply above, one sees the bright sky through it; flat, it mirrors the blue below.
	float2 At = Eye.xy + D.xy * ToRoof;
	float Window = smoothstep(0.30, 0.88, D.z);
	float Fine = saturate(1.0 - (ToRoof - 250.0) / 1100.0);
	float Lines = Sea.Net(At / 88.0, Time) * Fine;
	float Swell = 0.5 + 0.5 * sin(At.x / 150.0 + 1.3 * sin(At.y / 190.0 + Time * 0.4) + Time * 0.5);
	float3 Roof = lerp(Mid * 1.15, Up * 1.35, Window) * lerp(0.80, 1.18, Swell);
	Roof = (Roof + Glint * Lines * lerp(0.12, 0.62, Window) * lerp(0.45, 1.15, Swell)) * Day;
	Out = lerp(Roof, Water, 1.0 - exp(-pow(ToRoof / (Reach * 1.25), 1.6))) * Inv;
}
else
{
	float3 Hit = Eye + D * Far;
	float Below = max(SurfaceZ - Hit.z, 0.0);
	float3 Thing = Scene * lerp(float3(1.0, 1.0, 1.0), float3(0.42, 0.80, 1.05), saturate(Far / 420.0));
	Thing *= 1.0 + 1.5 * Light * Sea.Net((Hit.xy + Lean * Below) / 64.0, Time * 1.1) * exp(-Below / 700.0) * saturate(Far / 60.0);
	// G-174: blue light from all sides, more of it from above. What lies in the shadow of a ship or of the island is blue down here, never black
	Thing += Base * lerp(Deep, Mid, saturate(0.35 + 0.65 * Normal.z)) * Soft * Day * Inv;
	float Fog = 1.0 - exp(-pow(Far / Reach, 1.6));
	Fog = lerp(Fog, 1.0, 0.55 * (1.0 - Light) * saturate(Far / 220.0)); // at night the things themselves are black: the water in front of them still is blue
	Out = lerp(Thing, Water * Inv, Fog);
}

// Light in the water on the way there: five looks up along the light
float End = min(Far, ToRoof);
float Shafts = 0.0;
float Steps[5] = { 130.0, 270.0, 450.0, 680.0, 960.0 };
[unroll] for (int i = 0; i < 5; ++i)
{
	float3 P = Eye + D * Steps[i];
	float Above = SurfaceZ - P.z;
	Shafts += Sea.Bundle((P.xy + Lean * Above) / 105.0, Time) * exp(-Steps[i] / 800.0 - max(Above, 0.0) / 520.0) * saturate((End / Steps[i] - 1.0) * 2.5);
}
Out += Up * Shafts * Rays * Day * Inv;
return Out;
"""


def material(name, location):
    if Assets.does_asset_exist(DIR + "/" + name):
        raise RuntimeError("delete Content/Art/VFX/Water/%s.uasset first" % name)
    mat = Tools.create_asset(name, DIR, unreal.Material, unreal.MaterialFactoryNew())
    for prop, value in (("material_domain", unreal.MaterialDomain.MD_POST_PROCESS), ("blendable_location", location)):
        if mat.get_editor_property(prop) != value:
            mat.set_editor_property(prop, value)

    def node(kind, x, y, **props):
        n = MEL.create_material_expression(mat, getattr(unreal, "MaterialExpression" + kind), x, y)
        for k, v in props.items():
            n.set_editor_property(k, v)
        return n
    return mat, node


def custom(node, x, y, kind, code, what, wires):
    n = node("Custom", x, y, output_type=kind, code=code.strip(), description=what)
    pins = []
    for name, _, _ in wires:
        p = unreal.CustomInput()
        p.set_editor_property("input_name", name)
        pins.append(p)
    n.set_editor_property("inputs", pins)
    for name, src, out in wires:
        link(src, out, n, name)
    return n


def link(a, out, b, pin):
    if not MEL.connect_material_expressions(a, out, b, pin):
        raise RuntimeError("no link %s.%s -> %s.%s; pins %s" % (a.get_name(), out, b.get_name(), pin, MEL.get_material_expression_input_names(b)))


def make_view():
    mat, node = material("M_UnderwaterView", unreal.BlendableLocation.BL_SCENE_COLOR_BEFORE_DOF)
    time = node("Time", -1200, 420)

    def scalar(name, value, y):
        return node("ScalarParameter", -800, y, parameter_name=name, default_value=value)

    def colour(name, r, g, b, y):
        return node("VectorParameter", -800, y, parameter_name=name, default_value=unreal.LinearColor(r, g, b, 1))

    uv = custom(node, -1000, 0, unreal.CustomMaterialOutputType.CMOT_FLOAT2, WOBBLE, "Wobble", (
        ("UV", node("ScreenPosition", -1200, 0), "ViewportUV"), ("Time", time, ""), ("Amount", node("ScalarParameter", -1200, 160, parameter_name="Wobble", default_value=0.0011), "")))
    scene = node("SceneTexture", -800, -300, scene_texture_id=unreal.SceneTextureId.PPI_POST_PROCESS_INPUT0)
    depth = node("SceneTexture", -800, -120, scene_texture_id=unreal.SceneTextureId.PPI_SCENE_DEPTH)
    base = node("SceneTexture", -800, -660, scene_texture_id=unreal.SceneTextureId.PPI_BASE_COLOR)
    normal = node("SceneTexture", -800, -480, scene_texture_id=unreal.SceneTextureId.PPI_WORLD_NORMAL)
    for looked_up in (scene, depth, base, normal):
        link(uv, "", looked_up, "")
    rgb = node("ComponentMask", -600, -300, r=True, g=True, b=True, a=False)
    z = node("ComponentMask", -600, -120, r=True, g=False, b=False, a=False)
    base_rgb = node("ComponentMask", -600, -660, r=True, g=True, b=True, a=False)
    normal_rgb = node("ComponentMask", -600, -480, r=True, g=True, b=True, a=False)
    link(scene, "Color", rgb, "")
    link(base, "Color", base_rgb, "")
    link(normal, "Color", normal_rgb, "")
    link(depth, "Color", z, "")
    code = custom(node, -300, 0, unreal.CustomMaterialOutputType.CMOT_FLOAT3, CODE, "Underwater", (
        ("Scene", rgb, ""), ("Base", base_rgb, ""), ("Normal", normal_rgb, ""), ("Soft", scalar("Soft", 1.4, 1340), ""), ("Depth", z, ""), ("ToEye", node("CameraVectorWS", -800, 60), ""), ("Eye", node("CameraPositionWS", -800, 140), ""),
        ("Inv", node("EyeAdaptationInverse", -800, 220), ""), ("Time", time, ""),
        ("SurfaceZ", scalar("SurfaceZ", 65.0, 300), ""), ("Light", scalar("Light", 1.0, 380), ""), ("Reach", scalar("Reach", 620.0, 460), ""),
        ("Night", scalar("Night", 0.27, 540), ""), ("Rays", scalar("Rays", 0.55, 620), ""),
        ("Deep", colour("Deep", 0.002, 0.030, 0.190, 700), ""), ("Mid", colour("Mid", 0.004, 0.120, 0.520, 860), ""),
        ("Up", colour("Up", 0.030, 0.460, 0.900, 1020), ""), ("Glint", colour("Glint", 0.55, 1.15, 1.35, 1180), "")))
    MEL.connect_material_property(code, "", unreal.MaterialProperty.MP_EMISSIVE_COLOR)
    done(mat)


def make_hush():
    mat, node = material("M_UnderwaterHush", unreal.BlendableLocation.BL_TRANSLUCENCY_AFTER_DOF)
    if not mat.get_editor_property("blendable_output_alpha"):
        mat.set_editor_property("blendable_output_alpha", True)            # that buffer's alpha is how much of the scene behind stays
    MEL.connect_material_property(node("Constant3Vector", -300, 0, constant=unreal.LinearColor(0, 0, 0, 0)), "", unreal.MaterialProperty.MP_EMISSIVE_COLOR)
    MEL.connect_material_property(node("Constant", -300, 160, r=1.0), "", unreal.MaterialProperty.MP_OPACITY)
    done(mat)


def done(mat):
    MEL.recompile_material(mat)
    Assets.save_loaded_asset(mat)
    s = MEL.get_statistics(mat)
    unreal.log_warning("VV %s: %d pixel instructions, %d texture samples" % (mat.get_name(), s.num_pixel_shader_instructions, s.num_pixel_texture_samples))


for name, make in (("M_UnderwaterView", make_view), ("M_UnderwaterHush", make_hush)):
    if not Assets.does_asset_exist(DIR + "/" + name):
        make()
