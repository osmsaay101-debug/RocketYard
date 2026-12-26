"""
G-192: the goal without its net, the net (Tools/Blender/split_goal_net_g192.py) and its material: M_Dorm_Baked, and every vertex goes where its place on the net
goes. UGoalNetComponent writes these ways (cm, in the goal's axes) into a texture of 48 x 24; UV 1 says where in it a vertex looks.

  UnrealEditor-Cmd.exe RocketYard.uproject -run=pythonscript -script="<repo>/Tools/UE5/create_goal_net_g192.py"
"""
import os
import struct
import sys
import zlib

import unreal

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import place_football_g151 as football

west = football.west
west.TAG = "G192"
EAL, MEL = west.EAL, west.MEL


def still():
    """T_Dorm_NetStill: no way at all, for a net that rests"""
    name = "T_Dorm_NetStill"
    file = os.path.join(unreal.Paths.convert_relative_path_to_full(unreal.Paths.project_saved_dir()), name + ".png")
    chunk = lambda kind, data: struct.pack(">I", len(data)) + kind + data + struct.pack(">I", zlib.crc32(kind + data))
    with open(file, "wb") as f:
        f.write(b"\x89PNG\r\n\x1a\n" + chunk(b"IHDR", struct.pack(">IIBBBBB", 8, 8, 8, 6, 0, 0, 0)) + chunk(b"IDAT", zlib.compress((b"\0" + b"\0\0\0\xff" * 8) * 8)) + chunk(b"IEND", b""))
    t = unreal.AssetImportTask()
    t.filename, t.destination_path, t.destination_name = file, west.TEXS, name
    t.replace_existing = t.automated = True
    unreal.AssetToolsHelpers.get_asset_tools().import_asset_tasks([t])
    tex = unreal.load_asset(west.TEXS + "/" + name)
    tex.set_editor_property("compression_settings", unreal.TextureCompressionSettings.TC_VECTOR_DISPLACEMENTMAP)
    tex.set_editor_property("srgb", False)
    tex.set_editor_property("mip_gen_settings", unreal.TextureMipGenSettings.TMGS_NO_MIPMAPS)
    tex.set_editor_property("never_stream", True)
    EAL.save_asset(west.TEXS + "/" + name, only_if_is_dirty=False)
    return tex


def material():
    if EAL.does_asset_exist(west.MATS + "/M_Dorm_GoalNet"):
        return west.log("M_Dorm_GoalNet stays as it is: UGoalNetComponent has loaded it. To change it delete its file first")
    tex = still()
    g = west.Graph("M_Dorm_GoalNet")
    bc, n, orm = (g.tex(s, s, "T_Dorm_Goal_" + s) for s in ("BC", "N", "ORM"))
    bright = g.node("ScalarParameter", parameter_name="Brightness", default_value=1.4)
    g.out(g.op("Multiply", bc, bright, "RGB"), "BASE_COLOR")
    g.out(n, "NORMAL", "RGB")
    g.out(orm, "AMBIENT_OCCLUSION", "R")
    g.out(orm, "ROUGHNESS", "G")
    g.out(orm, "METALLIC", "B")
    uv = g.node("TextureCoordinate", -1200, coordinate_index=1)
    ways = []
    for name in ("Ways", "WaysBefore"):
        s = g.node("TextureSampleParameter2D", -900, parameter_name=name, texture=tex, sampler_type=unreal.MaterialSamplerType.SAMPLERTYPE_LINEAR_COLOR,
                   mip_value_mode=unreal.TextureMipValueMode.TMVM_MIP_LEVEL, const_mip_value=0)
        g.link(uv, s, "UVs")
        ways.append(s)
    switch = g.node("PreviousFrameSwitch", -600)
    pins = [str(p) for p in MEL.get_material_expression_input_names(switch)]
    west.log("pins %s" % pins)
    g.link(ways[0], switch, pins[0], "RGB")
    g.link(ways[1], switch, pins[1], "RGB")
    turn = g.node("Transform", -400, transform_source_type=unreal.MaterialVectorCoordTransformSource.TRANSFORMSOURCE_LOCAL, transform_type=unreal.MaterialVectorCoordTransform.TRANSFORM_WORLD)
    g.link(switch, turn)
    g.out(turn, "WORLD_POSITION_OFFSET")
    g.save()


material()
old = unreal.load_asset(west.MATS + "/MI_Dorm_Goal")
west.log("MI_Dorm_Goal: %s, %s" % (old.get_editor_property("parent").get_name(), [(str(p.parameter_info.name), p.parameter_value) for p in old.get_editor_property("scalar_parameter_values")]))
west.instance("MI_Dorm_GoalNet", "M_Dorm_GoalNet", {s: "T_Dorm_Goal_" + s for s in ("BC", "N", "ORM")})
football.import_meshes(["SM_Dorm_Goal", "SM_Dorm_GoalNet"])
