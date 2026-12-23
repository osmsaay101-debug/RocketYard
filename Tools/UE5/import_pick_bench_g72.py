"""
G-72: the miner's bench, from SourceArt/Art/MainIsland/Mine (made by Tools/Blender/build_pick_bench_g72.py).

  UnrealEditor-Cmd.exe RocketYard.uproject -run=pythonscript -script="Tools/UE5/import_pick_bench_g72.py"

Three LODs of their own, collision of boxes only. The textures are those of the mine timber and the old furnace; M_PickBench is
M_Dorm_Baked times the vertex colour (age of the wood, soot, shade of corners: the headlamp casts no shadows). Safe to run again.
Middle of the lantern flame in mesh space: (3, 66.5, 156.5).
"""
import os
import sys

import unreal

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import import_cave_elevator_g45 as g45  # noqa: E402

EAL, MEL, DEST = unreal.EditorAssetLibrary, unreal.MaterialEditingLibrary, g45.DEST
SETS = {"M_Mine_Timber": ("MI_PickBench_Timber", "T_Mine_Timber"), "M_Mine_Furnace": ("MI_PickBench_Furnace", "T_Mine_Furnace")}
g45.MESHES = {
    "SM_PickBench": (g45.BIG, [((4.5, -25.5, 44), (59, 119, 88)),                          # table with its shelf
                               ((-30, 0, 94), (10, 170, 188)),                             # board and posts
                               ((14, 60.5, 49), (40, 50, 98)), ((-15, 59.5, 84), (20, 51, 8)),       # grindstone, plank behind it
                               ((14.5, -57, 108), (24, 26, 40))]),                         # vise with the head in it
}


class InPlace:
    """The cave's class holds the mesh, so it is written over and never deleted (deleting it stops the editor)"""
    def __getattr__(self, name):
        return (lambda path: True) if name == "delete_asset" else getattr(EAL, name)


def asset(name, cls, factory):
    path = DEST + "/" + name
    return unreal.load_asset(path) if EAL.does_asset_exist(path) else g45.TOOLS.create_asset(name, DEST, cls, factory)


def master(tex):
    m = asset("M_PickBench", unreal.Material, unreal.MaterialFactoryNew())
    MEL.delete_all_material_expressions(m)
    node = lambda c, x, y: MEL.create_material_expression(m, getattr(unreal, "MaterialExpression" + c), x, y)
    t = {}
    for i, (k, s) in enumerate((("BC", "COLOR"), ("N", "NORMAL"), ("ORM", "MASKS"))):
        t[k] = node("TextureSampleParameter2D", -700, i * 260)
        for p, v in (("parameter_name", k), ("texture", tex("T_Mine_Timber", k)), ("sampler_type", getattr(unreal.MaterialSamplerType, "SAMPLERTYPE_" + s))):
            t[k].set_editor_property(p, v)
    shade, mul = node("VertexColor", -700, -220), node("Multiply", -300, 0)
    ok = [MEL.connect_material_expressions(t["BC"], "RGB", mul, "A"), MEL.connect_material_expressions(shade, "", mul, "B")]
    for n, out, prop in ((mul, "", "BASE_COLOR"), (t["N"], "RGB", "NORMAL"), (t["ORM"], "R", "AMBIENT_OCCLUSION"), (t["ORM"], "G", "ROUGHNESS"), (t["ORM"], "B", "METALLIC")):
        ok.append(MEL.connect_material_property(n, out, getattr(unreal.MaterialProperty, "MP_" + prop)))
    assert all(ok), ok
    MEL.recompile_material(m)
    EAL.save_asset(DEST + "/M_PickBench", only_if_is_dirty=False)
    return m


def materials():
    tex = lambda t, k: unreal.load_asset(g45.MINE + "Textures/%s_%s" % (t, k))
    path = DEST + "/M_PickBench"                                                    # made once: what the cave's class has loaded cannot be emptied, delete the file to make it anew
    m = unreal.load_asset(path) if EAL.does_asset_exist(path) else master(tex)
    for slot, (name, t) in SETS.items():
        mi = asset(name, unreal.MaterialInstanceConstant, unreal.MaterialInstanceConstantFactoryNew())
        MEL.set_material_instance_parent(mi, m)
        for k in ("BC", "N", "ORM"):
            MEL.set_material_instance_texture_parameter_value(mi, k, tex(t, k))
        MEL.update_material_instance(mi)
        EAL.save_asset(DEST + "/" + name, only_if_is_dirty=False)
        g45.SLOTS[slot] = DEST + "/" + name


if __name__ == "__main__":
    materials()
    g45.EAL = InPlace()
    g45.do_import([])
