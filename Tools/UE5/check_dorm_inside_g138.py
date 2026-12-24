"""G-138: the dorm's walls as they stand in the map (rays from the corridor and the cells at 1.2 m and 2.4 m), and what the game calls inside.
Prints everything in the building's own axes (x along the corridor, y across; cm)."""
import unreal
unreal.EditorLoadingAndSavingUtils.load_map("/Game/Maps/Main/Map_Island_Main")
A = unreal.get_editor_subsystem(unreal.EditorActorSubsystem)
world = unreal.get_editor_subsystem(unreal.UnrealEditorSubsystem).get_editor_world()
say = lambda m: unreal.log_warning("VV " + m)
V = unreal.Vector
house = next(a for a in A.get_all_level_actors() for m in a.get_components_by_class(unreal.StaticMeshComponent) if m.static_mesh and m.static_mesh.get_name() == "SM_Dorm_Cellblock")
P = house.get_actor_transform()
o, e = house.get_actor_bounds(True)
say("house at %s yaw %.1f, solid bounds %s +- %s" % (house.get_actor_location().to_tuple(), house.get_actor_rotation().yaw, o.to_tuple(), e.to_tuple()))


def ray(a, b, only=True):
    r = unreal.SystemLibrary.line_trace_single(world, P.transform_location(V(*a)), P.transform_location(V(*b)), unreal.TraceTypeQuery.TRACE_TYPE_QUERY1, False, [], unreal.DrawDebugTrace.NONE, True)
    if not r:
        return None
    t = r.to_tuple()
    q = P.inverse_transform_location(t[4])
    return q, t[9].get_actor_label() if t[9] else "?"


for z in (120, 240):
    for name, a, b in (("corridor +x", (0, 0, z), (2500, 0, z)), ("corridor -x", (0, 0, z), (-2500, 0, z)), ("from outside +x", (2500, 0, z), (0, 0, z)), ("from outside -x", (-2500, 0, z), (0, 0, z)),
                       ("beside the door +x", (850, 100, z), (2500, 100, z)), ("beside the door +x", (2500, 150, z), (700, 150, z)), ("beside -x", (-2500, 150, z), (-700, 150, z)),
                       ("side +y", (-640, 1500, z), (-640, 0, z)), ("side -y", (-640, -1500, z), (-640, 0, z)), ("side +y hall", (850, 1500, z), (850, 0, z)), ("side -y hall", (850, -1500, z), (850, 0, z)),
                       ("inside to +y", (850, 0, z), (850, 1500, z)), ("inside to -y", (850, 0, z), (850, -1500, z))):
        h = ray(a, b)
        say("%-20s z %d: %s" % (name, z, "nothing" if not h else "x %.0f y %.0f %s" % (h[0].x, h[0].y, h[1])))
row = []
for x in range(-1300, 1500, 50):                                          # what is overhead: roof or canopy
    h = ray((x, 0, 200), (x, 0, 900))
    row.append("%d:%s" % (x, "-" if not h else "%.0f" % h[0].z))
say("overhead along the corridor: " + " ".join(row))
# what RYDormLayout::IsInsideDorm answers (the same numbers): everything in the cells must be in, the awning and the yard out
D = unreal.load_asset("/Game/Data/DT_DormLayout")
at = [r.split('"')[1] for r in unreal.DataTableFunctionLibrary.export_data_table_to_csv_string(D).splitlines() if r.startswith("Dorm,")]
X, Y, Z = [float(v.split("=")[1]) for v in at[0].strip("()").split(",")]
inside = lambda w: abs(w.x - X) < 530 and abs(w.y - Y) < 868 and w.z - Z < 466
for a in A.get_all_level_actors():
    for m in a.get_components_by_class(unreal.StaticMeshComponent):
        n = m.static_mesh.get_name() if m.static_mesh else ""
        if n in ("SM_PrisonBed", "SM_Toilet_Chair", "SM_PrisonSinkMirror"):
            c = unreal.SystemLibrary.get_component_bounds(m)[0]
            say("%s %s: %s" % (n, a.get_actor_label(), "in" if inside(c) else "OUT"))
for x in (840, 860, 880, 900, 950, 1000, 1050, 1200):
    w = P.transform_location(V(x, 0, 97))
    old = abs(w.x - 12150) < 620 and abs(w.y + 17440) < 1010
    say("corridor's line, %d from the middle (door 880, awning to 1050): %s, before G-138 %s" % (x, "in" if inside(w) else "out", "in" if old else "out"))
yard = [(x, y) for x in range(8900, 13500, 100) for y in range(-18400, -14200, 100)]
say("yard squares called inside before G-138 but outside the walls: %d of 1 m2" % sum(1 for x, y in yard if abs(x - 12150) < 620 and abs(y + 17440) < 1010 and not inside(V(x, y, 540))))
