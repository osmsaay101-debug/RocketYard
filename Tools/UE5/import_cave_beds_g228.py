"""
G-228: what shows on a stone of the mine before it is broken, from SourceArt/Art/DailyCave (made by Tools/Blender/build_cave_beds_g228.py),
and the sounds of the crystals and the gas (Tools/Audio/make_mine_sounds_g228.py).

  UnrealEditor-Cmd.exe RocketYard.uproject -run=pythonscript -script="Tools/UE5/import_cave_beds_g228.py [mats] [sounds]"

M_CaveBed is the one material of all beds: vertex colour R = ore, G = open to hollow, B = tone of the facet. Vector "Color"; scalars "Metal", "Shine"
(roughness), "Glow" (the ore), "Seam" (the hollow places between crystals and the cracks round them), "Glint" (facets that look at the eye).
Custom data 0 of an instance: 0 = whole .. 1 = beaten to pieces. M_RockVein_Gem is M_RockVein with a vein that keeps its own colour.
"""
import os
import sys

import unreal

sys.path.insert(0, unreal.SystemLibrary.get_project_directory() + "Tools/UE5")
import import_cave_depth_g227 as g227  # noqa: E402
import import_cave_props_g43 as g43  # noqa: E402

DEST, MINE, EAL, MEL, TOOLS = g43.DEST, g43.MINE, g43.EAL, g43.MEL, g43.TOOLS
STONES = ("S1", "S2", "M1", "M2", "L1", "L2")
SOUNDS = {"SFX_Mine_CrystalGlint": False, "SFX_Mine_CrystalCrack": False, "SFX_Mine_CrystalPeel": False, "SFX_Mine_GasLeak_Loop": True}
# colour, metal, roughness, glow of the ore, glow of the seams, glint
BEDS = {"Silver": ((0.62, 0.74, 0.92), 0.85, 0.30, 0.035, 0.0, 0.30), "Gold": ((1.0, 0.56, 0.06), 0.85, 0.30, 0.05, 0.0, 0.34),
        "Diamond": ((0.16, 0.72, 1.0), 0.0, 0.10, 0.30, 3.2, 1.1), "Emerald": ((0.02, 0.85, 0.20), 0.0, 0.12, 0.26, 2.8, 0.9)}

CODE = """
float g = dot(BC, float3(0.35, 0.45, 0.2)), ore = step(0.5, VC.r), tone = saturate(VC.b), wide = saturate(VC.g), hurt = saturate(Hurt);
float3 rock = lerp(g.xxx, BC, 0.25) * float3(0.17, 0.17, 0.178) * lerp(0.70, 1.20, ORM.z) * lerp(0.35, 1.0, wide);
float lit = (pow(tone, 1.8) * 0.9 + 0.10) * (wide * 0.8 + 0.2), hollow = ore * saturate(1.0 - wide * 2.2) * step(0.01, Seam);
float2 q = UV * 7.0;
float line1 = abs(frac(q.x * 0.9 + 0.35 * sin(q.y * 2.3) + 0.2 * sin(q.y * 5.1)) - 0.5), line2 = abs(frac(q.y * 0.7 + 0.4 * sin(q.x * 1.9 + 1.3)) - 0.5);
float broke = hurt * ore * (1.0 - hollow) * smoothstep(0.10 * hurt + 0.02, 0.0, min(line1, line2));
float3 own = lerp(Color.rgb, dot(Color.rgb, float3(0.3, 0.5, 0.2)).xxx * 0.8, 0.65 * hurt);
float3 c = own * lerp(Metal > 0.1 ? 0.45 : 0.10, 0.95, lit) * lerp(0.88, 1.08, saturate(g * 2.0));
c = lerp(c, float3(0.85, 0.90, 0.92), broke);
float look = pow(saturate(dot(normalize(N), normalize(Eye))), 26.0) * ore * (1.0 - hollow);
Rough = lerp(ORM.y, lerp(Shine + 0.10 * (1.0 - wide), 0.75, max(broke, 0.5 * hurt)), ore);
Metallic1 = ore * Metal;
Glowing = own * (Glow * ore * lerp(0.25, 1.0, lit) + Edge * ore * Glow * 0.8 + Glint * look * (0.35 + tone)) * (1.0 - 0.6 * hurt)
    + Color.rgb * (Seam * hollow * (0.85 + 0.15 * sin(Seconds * 1.7)) * (1.0 - 0.75 * hurt));
Normal = normalize(lerp(Nrm, float3(Nrm.xy * 0.12, 1.0), ore));
return lerp(rock, c, ore);
"""
VEIN = """
float hot = smoothstep(0.38, 0.72, Crack.r);
float3 fire = GlowColor.rgb * lerp(0.30, 1.0, smoothstep(0.72, 1.0, Crack.r)) + 0.10 * smoothstep(0.85, 1.0, Crack.r);
Glowing = fire * (Glow * 0.5 * hot * (0.80 + 0.20 * sin(Seconds * 4.4)));
Rough = 0.95;
return lerp(float3(0.012, 0.010, 0.008), float3(0.40, 0.34, 0.25), Crack.g) * (1.0 - 0.9 * saturate(Crack.r * 1.2));
"""


def pull(g):
    """A little towards the eye: a coarser LOD of the stone must not cover it"""
    way = g.node("Subtract", ("A", g.node("CameraPositionWS"), ""), ("B", g.node("WorldPosition"), ""))
    g.out(g.node("Multiply", ("A", way, ""), const_b=0.012), "WORLD_POSITION_OFFSET")


def beds():
    if not g43.again("M_CaveBed", unreal.MaterialProperty.MP_BASE_COLOR, CODE):
        g = g43.Graph("M_CaveBed", used_with_instanced_static_meshes=True)
        t = MINE + "Textures/T_Mine_Rock_"
        bc, orm, n = g.tex(t + "BC", "COLOR"), g.tex(t + "ORM", "MASKS"), g.tex(t + "N", "NORMAL")
        par = lambda name, v: g.node("ScalarParameter", parameter_name=name, default_value=v)
        facet = g.node("VertexNormalWS")
        c = g.custom(CODE, (("Rough", 1), ("Metallic1", 1), ("Glowing", 3), ("Normal", 3)), ("BC", bc, "RGB"), ("ORM", orm, "RGB"), ("Nrm", n, "RGB"),
                     ("VC", g.node("VertexColor"), ""), ("Edge", g.node("Fresnel", ("Normal", facet, ""), exponent=3.0), ""), ("N", facet, ""),
                     ("Eye", g.node("CameraVectorWS"), ""), ("UV", g.node("TextureCoordinate"), ""), ("Seconds", g.node("Time"), ""),
                     ("Hurt", g.node("PerInstanceCustomData", data_index=0, const_default_value=0.0), ""),
                     ("Color", g.node("VectorParameter", parameter_name="Color", default_value=unreal.LinearColor(1, 0.62, 0.08, 1)), ""),
                     ("Metal", par("Metal", 0.75), ""), ("Shine", par("Shine", 0.3), ""), ("Glow", par("Glow", 0.1), ""), ("Seam", par("Seam", 0.0), ""), ("Glint", par("Glint", 0.3), ""))
        for prop, out in (("BASE_COLOR", "return"), ("ROUGHNESS", "Rough"), ("METALLIC", "Metallic1"), ("EMISSIVE_COLOR", "Glowing"), ("NORMAL", "Normal")):
            g.out(c, prop, out)
        g.out(orm, "AMBIENT_OCCLUSION", "R")
        pull(g)
        g.save()
    for k, (color, metal, shine, glow, seam, glint) in BEDS.items():
        name = "MI_CaveBed_" + k
        mi = unreal.load_asset(DEST + "/" + name) if EAL.does_asset_exist(DEST + "/" + name) else TOOLS.create_asset(name, DEST, unreal.MaterialInstanceConstant, unreal.MaterialInstanceConstantFactoryNew())
        MEL.set_material_instance_parent(mi, unreal.load_asset(DEST + "/M_CaveBed"))
        MEL.set_material_instance_vector_parameter_value(mi, "Color", unreal.LinearColor(*color, 1))
        for p, v in (("Metal", metal), ("Shine", shine), ("Glow", glow), ("Seam", seam), ("Glint", glint)):
            MEL.set_material_instance_scalar_parameter_value(mi, p, v)
        MEL.update_material_instance(mi)
        EAL.save_asset(DEST + "/" + name, only_if_is_dirty=False)
    s = MEL.get_statistics(unreal.load_asset(DEST + "/M_CaveBed"))
    unreal.log_warning("VV [G228] M_CaveBed %d pixel instructions, %d textures" % (s.num_pixel_shader_instructions, s.num_samplers))


def vein():
    if g43.again("M_RockVein_Gem", unreal.MaterialProperty.MP_BASE_COLOR, VEIN):
        return
    g = g43.Graph("M_RockVein_Gem", two_sided=True)
    c = g.custom(VEIN, (("Rough", 1), ("Glowing", 3)), ("Crack", g.node("VertexColor"), ""), ("Glow", g.node("ScalarParameter", parameter_name="Glow", default_value=6.0), ""),
                 ("GlowColor", g.node("VectorParameter", parameter_name="GlowColor", default_value=unreal.LinearColor(0.16, 0.72, 1.0, 1)), ""), ("Seconds", g.node("Time"), ""))
    for prop, out in (("BASE_COLOR", "return"), ("ROUGHNESS", "Rough"), ("EMISSIVE_COLOR", "Glowing")):
        g.out(c, prop, out)
    g.out(g.node("Constant", r=0.1), "SPECULAR")
    pull(g)
    g.save()


def rock():
    """The plain stone is grey now; its code is kept in import_break_rocks_g43.py"""
    import import_break_rocks_g43 as g43r
    g43.again("M_BreakRock", unreal.MaterialProperty.MP_BASE_COLOR, g43r.CODE)


def sounds():
    root = unreal.SystemLibrary.get_project_directory() + "SourceArt/Audio/Environment/"
    for name, loop in SOUNDS.items():
        t = unreal.AssetImportTask()
        t.filename, t.destination_path, t.destination_name = root + name + ".wav", "/Game/Audio/Environment", name
        t.replace_existing, t.automated, t.save = True, True, False
        TOOLS.import_asset_tasks([t])
        w = unreal.load_asset("/Game/Audio/Environment/" + name)
        w.set_editor_property("looping", loop)
        if loop:
            w.set_editor_property("sound_asset_compression_type", unreal.SoundAssetCompressionType.PCM)
        w.set_editor_property("sound_class_object", unreal.load_asset("/Game/Audio/Player/SFX_Player_LandHard").get_editor_property("sound_class_object"))
        w.set_editor_property("attenuation_settings", unreal.load_asset("/Game/Audio/Environment/ATT_ToolHits"))
        unreal.log_warning("VV [G228] %s %.2f s saved %s" % (name, w.get_editor_property("duration"), EAL.save_loaded_asset(w, False)))


if __name__ == "__main__":
    if "sounds" not in sys.argv:
        beds()
        vein()
        rock()
        if "mats" not in sys.argv:
            for s in STONES:
                g227.mesh("SM_CaveBed_Vein_" + s, (DEST + "/MI_CaveBed_Silver",), (1.0, 0.12, 0.045), (1.0, 0.45, 0.16))
            for k in ("Diamond", "Emerald"):
                g227.mesh("SM_CaveBed_" + k, (DEST + "/MI_CaveBed_" + k,), (1.0, 0.055, 0.022), (1.0, 0.5, 0.2))
    if "mats" not in sys.argv:
        sounds()
