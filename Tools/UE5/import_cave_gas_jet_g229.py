"""
G-229: the jet of gas out of a hole in the mine, SourceArt/Art/DailyCave/SM_CaveGasJet.fbx (Tools/Blender/build_cave_gas_jet_g229.py) and M_CaveGasJet;
M_CaveGasBillow for the soft balls of gas the cloud rolls with.

  UnrealEditor-Cmd.exe RocketYard.uproject -run=pythonscript -script="Tools/UE5/import_cave_gas_jet_g229.py"

M_CaveGasJet: translucent, unlit, seen from both sides. Vector "Color", scalar "Strength" (0 = no jet). It fades where it meets rock and close to the eye.
"""
import sys

import unreal

sys.path.insert(0, unreal.SystemLibrary.get_project_directory() + "Tools/UE5")
import import_cave_depth_g227 as g227  # noqa: E402
import import_cave_props_g43 as g43  # noqa: E402

CODE = """
float u = UV.x, a = UV.y * 6.2831853, t = Seconds * (2.6 - 0.9 * VC.r);
float s1 = sin(a * 3.0 + u * 7.0 - t * 5.0 + VC.r * 9.0), s2 = sin(a * 5.0 - u * 15.0 + t * 9.0), s3 = sin(a * 2.0 + u * 28.0 - t * 17.0 + 1.7);
float wisps = saturate(0.55 + 0.28 * s1 + 0.20 * s2 * s1 + 0.17 * s3);
float across = sqrt(saturate(1.0 - pow(dot(normalize(Way), normalize(Eye)), 2.0)));   // looking into the jet no part of it faces the eye
float side = pow(saturate(abs(dot(normalize(N), normalize(Eye))) / max(0.22, across)), 1.6);
float along = smoothstep(0.0, 0.05, u) * pow(saturate(1.0 - u), 1.35);
Alpha = saturate(Strength * wisps * side * along * lerp(0.42, 0.75, VC.r)) * Soft * Near;
return Color.rgb * lerp(0.16, 0.42, saturate(along * wisps + 0.3 * VC.r)) + 0.03;
"""


BILLOW = """
float3 n = normalize(N), p = n * 2.1 + Place * 0.013;
float t = Seconds * 0.45;
float a = sin(p.x * 2.3 + t + 1.7 * sin(p.y * 1.9 - t * 0.7)) * sin(p.y * 2.7 - t * 0.8 + 1.3 * sin(p.z * 2.4 + t)) ;
float b = sin(p.z * 5.1 + 2.0 * a + t * 1.6) * sin(p.x * 4.3 - p.y * 3.7 - t * 1.1);
float puffs = saturate(0.55 + 0.38 * a + 0.22 * b), facing = saturate(dot(n, normalize(Eye)));
Alpha = saturate(Strength * pow(facing, 1.7) * lerp(0.12, 1.35, puffs)) * Soft * Near;
return Color.rgb * lerp(0.03, 0.46, puffs * puffs * facing) * lerp(0.6, 1.25, saturate(0.5 + 0.5 * n.z)) + 0.012;
"""


def eye_near(g, first, last):
    """0 closer to the eye than first, 1 from last on (cm)"""
    part = g.node("Divide", ("A", g.node("PixelDepth"), ""), const_b=last - first)
    return g.node("Saturate", ("", g.node("Subtract", ("A", part, ""), const_b=first / (last - first)), ""))


def billow():
    if g43.again("M_CaveGasBillow", unreal.MaterialProperty.MP_EMISSIVE_COLOR, BILLOW):
        return
    g = g43.Graph("M_CaveGasBillow", blend_mode=unreal.BlendMode.BLEND_TRANSLUCENT, shading_model=unreal.MaterialShadingModel.MSM_UNLIT)
    soft = g.node("DepthFade", ("Opacity", g.node("Constant", r=1.0), ""), fade_distance_default=45.0)
    c = g.custom(BILLOW, (("Alpha", 1),), ("N", g.node("VertexNormalWS"), ""), ("Eye", g.node("CameraVectorWS"), ""), ("Place", g.node("ObjectPositionWS"), ""), ("Seconds", g.node("Time"), ""),
                 ("Soft", soft, ""), ("Near", eye_near(g, 50.0, 190.0), ""), ("Strength", g.node("ScalarParameter", parameter_name="Strength", default_value=0.5), ""),
                 ("Color", g.node("VectorParameter", parameter_name="Color", default_value=unreal.LinearColor(1.0, 0.8, 0.1, 1)), ""))
    g.out(c, "EMISSIVE_COLOR", "return")
    g.out(c, "OPACITY", "Alpha")
    g.save()


def material():
    if g43.again("M_CaveGasJet", unreal.MaterialProperty.MP_EMISSIVE_COLOR, CODE):
        return
    g = g43.Graph("M_CaveGasJet", two_sided=True, blend_mode=unreal.BlendMode.BLEND_TRANSLUCENT, shading_model=unreal.MaterialShadingModel.MSM_UNLIT)
    one = g.node("Constant", r=1.0)
    soft = g.node("DepthFade", ("Opacity", one, ""), fade_distance_default=18.0)
    near = eye_near(g, 30.0, 110.0)
    way = g.node("Transform", ("", g.node("Constant3Vector", constant=unreal.LinearColor(1, 0, 0, 0)), ""), transform_source_type=unreal.MaterialVectorCoordTransformSource.TRANSFORMSOURCE_LOCAL,
                 transform_type=unreal.MaterialVectorCoordTransform.TRANSFORM_WORLD)
    c = g.custom(CODE, (("Alpha", 1),), ("UV", g.node("TextureCoordinate"), ""), ("VC", g.node("VertexColor"), ""), ("N", g.node("VertexNormalWS"), ""),
                 ("Eye", g.node("CameraVectorWS"), ""), ("Seconds", g.node("Time"), ""), ("Soft", soft, ""), ("Near", near, ""), ("Way", way, ""),
                 ("Strength", g.node("ScalarParameter", parameter_name="Strength", default_value=1.0), ""),
                 ("Color", g.node("VectorParameter", parameter_name="Color", default_value=unreal.LinearColor(1.0, 0.8, 0.1, 1)), ""))
    g.out(c, "EMISSIVE_COLOR", "return")
    g.out(c, "OPACITY", "Alpha")
    g.save()


if __name__ == "__main__":
    billow()
    material()
    g227.mesh("SM_CaveGasJet", (g43.DEST + "/M_CaveGasJet",), (1.0,), (1.0,))
