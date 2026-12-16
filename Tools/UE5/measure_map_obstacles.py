# Measures the heights of the common obstacles in Map_Island_Main (F3-09 jump height).
import unreal, re, collections
unreal.EditorLoadingAndSavingUtils.load_map("/Game/Maps/Main/Map_Island_Main")
world = unreal.EditorLevelLibrary.get_editor_world()
pat = re.compile(r".")  # every mesh; narrow it with a regex if needed
groups = collections.defaultdict(list)
actors = unreal.GameplayStatics.get_all_actors_of_class(world, unreal.Actor)
for a in actors:
    for c in a.get_components_by_class(unreal.StaticMeshComponent):
        m = c.static_mesh
        if not m:
            continue
        n = m.get_name()
        if not pat.search(n):
            continue
        bb = m.get_bounding_box()
        mh = bb.max.z - bb.min.z
        if isinstance(c, unreal.InstancedStaticMeshComponent):
            for i in range(min(c.get_instance_count(), 200)):
                t = c.get_instance_transform(i, True)
                groups[n].append(mh * t.scale3d.z)
        else:
            o, e, r = unreal.SystemLibrary.get_component_bounds(c)
            groups[n].append(e.z * 2.0)
rows = sorted(((n, sorted(h for h in hs if 10 <= h <= 400)) for n, hs in groups.items()), key=lambda kv: -len(kv[1]))
unreal.log("VV [OBST] actors=%d" % len(actors))
for n, hs in rows[:90]:
    if hs:
        unreal.log("VV [OBST] %-48s n=%3d  min=%5.0f  med=%5.0f  max=%5.0f" % (n, len(hs), hs[0], hs[len(hs)//2], hs[-1]))
unreal.log("VV [OBST] DONE groups=%d" % len(rows))
