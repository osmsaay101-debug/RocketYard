"""
G-281: the rocket's shaft: the rock round the tunnel's end (Tools/Blender/build_silo_mouth_g281.py) and the light on its walls.

  import  SM_Nature_SiloMouth with its two far versions and the volcano's own material
  map     puts the rock and the lights on Map_Island_Main and saves it; can run again

  UnrealEditor-Cmd.exe RocketYard.uproject -run=pythonscript -script="<absolute path>/Tools/UE5/place_silo_g281.py import map"
"""
import os
import sys

import unreal

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

NAME, DEST, LABEL = "SM_Nature_SiloMouth", "/Game/Art/MainIsland/Nature", "G281_SiloMouth"
MAP, FOLDER = "/Game/Maps/Main/Map_Island_Main", "WorkZones/RocketSilo"
FAR = (22.0, 50.0)                                                                  # metres from which the far versions are shown
V, R = unreal.Vector, unreal.Rotator
WARM, NIGHT = unreal.LinearColor(1.0, 0.62, 0.30), unreal.LinearColor(0.50, 0.66, 1.0)
# label: place, candelas, reach (cm), colour. None throws shadows
LIGHTS = {
    # before the four lantern posts round the pad, which only glowed until now; not at the glass, the post itself would burn out
    "G281_PostLight_1": ((-2110, 9690, 330), 14.0, 1500.0, WARM),
    "G281_PostLight_2": ((-1490, 9690, 330), 14.0, 1500.0, WARM),
    "G281_PostLight_3": ((-2110, 10310, 330), 14.0, 1500.0, WARM),
    "G281_PostLight_4": ((-1490, 10310, 330), 14.0, 1500.0, WARM),
    # what falls in from the crater: the walls above the lanterns
    "G281_Crater_1": ((-1800, 10000, 1500), 190.0, 3000.0, NIGHT),
}
OLD = {"RocketSilo_Light_CavernL": 500.0}                                           # lumens; it stood among the planks and burnt them out


def log(m):
    unreal.log_warning("VV [G281] " + m)


def do_import():
    import place_main_nature_g34 as g34
    sm = g34.editor_lods()
    mesh = g34.import_mesh(NAME, DEST)
    sm.remove_lods(mesh)
    mat = unreal.load_asset(DEST + "/Materials/MI_MainIsland_VolcanoRock")
    mesh.set_material(0, mat)
    for i in (1, 2):
        if sm.import_lod(mesh, i, g34.SRC + "LOD/%s_LOD%d.fbx" % (NAME, i)) != i:
            raise RuntimeError("LOD %d failed" % i)
    mesh.set_material(0, mat)
    sm.set_lod_screen_sizes(mesh, [2.0] + [g34.screen(mesh, m) for m in FAR])
    sm.remove_collisions(mesh)
    mesh.get_editor_property("body_setup").set_editor_property("collision_trace_flag", unreal.CollisionTraceFlag.CTF_USE_COMPLEX_AS_SIMPLE)
    unreal.EditorAssetLibrary.save_asset(DEST + "/" + NAME, only_if_is_dirty=False)
    b = mesh.get_bounding_box()
    log("%s %s .. %s, triangles %s" % (NAME, [round(q) for q in b.min.to_tuple()], [round(q) for q in b.max.to_tuple()], [mesh.get_num_triangles(i) for i in range(mesh.get_num_lods())]))


def do_map():
    unreal.EditorLoadingAndSavingUtils.load_map(MAP)
    sub = unreal.get_editor_subsystem(unreal.EditorActorSubsystem)
    acts = {a.get_actor_label(): a for a in sub.get_all_level_actors()}
    for label in [LABEL] + [n for n in acts if n.startswith("G281_") and n != LABEL]:
        if label in acts:
            sub.destroy_actor(acts[label])
    a = sub.spawn_actor_from_class(unreal.StaticMeshActor, V(0, 0, 0), R(0, 0, 0))
    a.set_actor_label(LABEL)
    a.set_folder_path(FOLDER)
    c, like = a.static_mesh_component, acts["G34_Volcano"].static_mesh_component
    c.set_static_mesh(unreal.load_asset(DEST + "/" + NAME))
    c.set_mobility(like.get_editor_property("mobility"))
    c.set_collision_profile_name(like.get_collision_profile_name())
    for label, (at, power, reach, colour) in LIGHTS.items():
        p = sub.spawn_actor_from_class(unreal.PointLight, V(*at), R(0, 0, 0))
        p.set_actor_label(label)
        p.set_folder_path(FOLDER)
        k = p.get_component_by_class(unreal.PointLightComponent)
        k.set_mobility(unreal.ComponentMobility.MOVABLE)
        for n, v in (("intensity_units", unreal.LightUnits.CANDELAS), ("intensity", power), ("attenuation_radius", reach), ("cast_shadows", False), ("source_radius", 12.0),
                     ("specular_scale", 0.4), ("max_draw_distance", 6000.0), ("max_distance_fade_range", 800.0)):
            k.set_editor_property(n, v)
        k.set_light_color(colour, True)
    for label, lumens in OLD.items():
        acts[label].get_component_by_class(unreal.PointLightComponent).set_editor_property("intensity", lumens)
    pack = a.get_outermost()
    if pack.get_name() != MAP:
        raise RuntimeError("it lies in " + pack.get_name())
    log("placed, saved: %s" % unreal.EditorLoadingAndSavingUtils.save_packages([pack], False))


if __name__ == "__main__":
    for step in sys.argv[1:] or ["import", "map"]:
        {"import": do_import, "map": do_map}[step]()
