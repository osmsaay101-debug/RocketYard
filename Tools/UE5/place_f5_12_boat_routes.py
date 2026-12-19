# G-28: OUT OF DATE, do not run. The dorm pier now has two shared berths (dorm_pier_layout_g28.json).
# F5-12: places the boats' arrival and departure routes (ABoatRouteActor) on Map_Island_Main.
# Each route sits at its boat's anchor point (the hull's moored place and heading) and holds two world-space splines.
# The north-row boats (rich, weed, strip club) share one route shape, shifted to each berth: they come down from the
# north-east, run straight south into their berth while turning onto the moored heading, and leave the same way
# back out. Equal shapes and equal trip times keep the row's spacing the whole way, so they never meet. The antique
# (south of the pier) uses the mirrored shape between the casino and the black-market ship. The guard ship has its
# own route through the open water north of the strait; its anchor point moves 2.5 m off the strait's last buoy.
import math
import unreal

MAP_PATH = "/Game/Maps/Main/Map_Island_Main"
NORTH = [(6500, 9500), (4000, 6500), (1500, 3800), (0, 2200), (0, 0)]   # arrival offsets from the berth, cm
SOUTH = [(x, -y) for x, y in NORTH]
BOATS = {
    "SM_Boat_Rich": NORTH,
    "SM_Boat_Weed": NORTH,
    "SM_Boat_StripClub_Hull": NORTH,
    "SM_Boat_Antique": SOUTH,
    # G-02: the black-market ship (south of the pier's east end) and the casino ship (south of its west end) sail too
    "SM_Boat_BlackMarket": SOUTH,
    "SM_Boat_Casino": SOUTH,
}
GUARD_MESH = "SM_Boat_GuardShip"
GUARD_SHIFT_RIGHT = -250.0     # along the hull's right vector, off the buoy line
GUARD_ARRIVE = [(14500, -1800), (11000, -3000), (8300, -4600), (6500, -5900)]   # world, then the berth
GUARD_LEAVE = [(6400, -5650), (8000, -4300), (11000, -3000), (14500, -1800)]    # world, after the berth


def mesh_of(a):
    if isinstance(a, unreal.StaticMeshActor):
        m = a.static_mesh_component.static_mesh
        return m.get_name() if m else None
    return None


def set_points(spline, pts, z):
    spline.clear_spline_points(False)
    for (x, y) in pts:
        spline.add_spline_point(unreal.Vector(x, y, z), unreal.SplineCoordinateSpace.WORLD, False)
    spline.update_spline()


def place(berth_actor, mesh_name, arrive_pts, leave_pts):
    loc = berth_actor.get_actor_location()
    rot = berth_actor.get_actor_rotation()
    r = unreal.EditorLevelLibrary.spawn_actor_from_class(unreal.BoatRouteActor, loc, unreal.Rotator(0.0, 0.0, rot.yaw))
    r.set_actor_label("BoatRoute_" + mesh_name.replace("SM_Boat_", ""))
    r.set_editor_property("boat_mesh", mesh_name)
    r.set_folder_path("Boats/Routes")
    set_points(r.arrival_path, arrive_pts, loc.z)
    set_points(r.departure_path, leave_pts, loc.z)
    unreal.log_warning("F512ROUTE %s at (%d,%d) yaw %.0f arrive %d m leave %d m" % (mesh_name, loc.x, loc.y, rot.yaw,
                       r.arrival_path.get_spline_length() / 100, r.departure_path.get_spline_length() / 100))


unreal.EditorLevelLibrary.load_level(MAP_PATH)
actors = list(unreal.EditorLevelLibrary.get_all_level_actors())
for a in actors:
    if isinstance(a, unreal.BoatRouteActor):
        unreal.EditorLevelLibrary.destroy_actor(a)

# guard ship: move every piece (actors tagged GuardShip) off the buoy line, once
# (its pieces, and the deck lanterns standing on it, which sail with it)
guard = [a for a in actors if "GuardShip" in [str(t) for t in a.tags] or a.get_actor_label().startswith("NightGuide_GuardShip_")]
lead = next((a for a in guard if mesh_of(a) == GUARD_MESH), None)
if lead:
    yaw = math.radians(lead.get_actor_rotation().yaw)
    right = unreal.Vector(-math.sin(yaw), math.cos(yaw), 0.0)
    l = lead.get_actor_location()
    if abs(l.x - 5650) < 5 and abs(l.y + 6800) < 5:
        for a in guard:
            a.set_actor_location(a.get_actor_location() + right * GUARD_SHIFT_RIGHT, False, False)
        unreal.log_warning("F512ROUTE guard ship moved %d pieces to %s" % (len(guard), lead.get_actor_location()))
    b = lead.get_actor_location()
    place(lead, GUARD_MESH, GUARD_ARRIVE + [(b.x, b.y)], [(b.x, b.y)] + GUARD_LEAVE)

for a in actors:
    m = mesh_of(a)
    if m in BOATS:
        l = a.get_actor_location()
        arrive = [(l.x + dx, l.y + dy) for dx, dy in BOATS[m]]
        place(a, m, arrive, list(reversed(arrive)))

unreal.EditorLevelLibrary.save_current_level()
unreal.log_warning("F512ROUTE saved")
unreal.SystemLibrary.execute_console_command(None, "QUIT_EDITOR")  # G-02: closes the editor when run from the command line
