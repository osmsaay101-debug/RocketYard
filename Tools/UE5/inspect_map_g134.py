"""G-134: what stands on the island: every kind of mesh with its count, size and what it does to a pawn (`... all`), the farm hut and the sea."""
import collections, sys, unreal
unreal.EditorLoadingAndSavingUtils.load_map("/Game/Maps/Main/Map_Island_Main")
A = unreal.get_editor_subsystem(unreal.EditorActorSubsystem)


def say(m):
    unreal.log_warning("VV " + m)


kinds = collections.OrderedDict()
for a in A.get_all_level_actors():
    c = type(a).__name__
    if c in ("SeaWaterVolume", "UnderwaterVolume", "PostProcessVolume", "ExponentialHeightFog", "SkyAtmosphere"):
        o, e = a.get_actor_bounds(False)
        say("%s %s at %s ext %s" % (c, a.get_actor_label(), o.to_tuple(), e.to_tuple()))
    for m in a.get_components_by_class(unreal.StaticMeshComponent):
        if not m.static_mesh:
            continue
        n = m.static_mesh.get_name()
        inst = m.get_instance_count() if isinstance(m, unreal.InstancedStaticMeshComponent) else 1
        r = str(m.get_collision_response_to_channel(unreal.CollisionChannel.ECC_PAWN)).split(".")[-1].split(":")[0]
        q = str(m.get_collision_enabled()).split(".")[-1].split(":")[0]
        k = (n, r, q)
        o, e = unreal.SystemLibrary.get_component_bounds(m)[:2]
        kinds.setdefault(k, []).append((inst, a.get_actor_label(), o, e, m.get_world_scale(), c))
for (n, r, q), l in sorted(kinds.items()):
    b = [x for x in l]
    mb = unreal.load_object(None, "/Script/Engine.StaticMesh") and None
    e = b[0][3]
    say("%-44s x%-4d %-10s %-18s size %.0f %.0f %.0f  first %s (%s) at %.0f %.0f %.0f" % (n, sum(x[0] for x in b), r.replace("ECR_", ""), q, e.x * 2, e.y * 2, e.z * 2, b[0][1], b[0][5], b[0][2].x, b[0][2].y, b[0][2].z))
