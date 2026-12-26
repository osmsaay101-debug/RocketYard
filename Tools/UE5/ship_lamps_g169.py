"""G-169: a lamp of SourceArt/Art/Ships/G50/<Ship>.json as UCOMP_BoatVoyage::FitOut makes it. For the scripts that take pictures or measure; not run by itself."""
import unreal

V, R = unreal.Vector, unreal.Rotator


def spawn(actors, flat, q, strength, shadows=True):
    """flat: where the ship lies, without its scale; q: one entry of "lights"; strength: lamp_scale of Tools/UE5/ships_g50.json"""
    cone, aim = float(q.get("cone", 0)), q.get("aim", (-90, 0))
    place = unreal.Transform(V(*q["at"]), R(roll=0, pitch=aim[0], yaw=aim[1]), V(1, 1, 1)).multiply(flat)
    a = actors.spawn_actor_from_class(unreal.SpotLight if cone else unreal.PointLight, place.translation, place.rotation.rotator())
    k = a.get_component_by_class(unreal.PointLightComponent)
    k.set_mobility(unreal.ComponentMobility.MOVABLE)
    k.set_editor_properties(dict(intensity_units=unreal.LightUnits.LUMENS, intensity=float(q["lumens"]) * strength, attenuation_radius=float(q["radius"]),
                                 cast_shadows=bool(shadows and q.get("shadow")), specular_scale=float(q.get("specular", 1.0))))
    if cone:
        k.set_editor_properties(dict(outer_cone_angle=cone, inner_cone_angle=cone * 0.85))
    k.set_light_color(unreal.LinearColor(*q["color"]))
    return a
