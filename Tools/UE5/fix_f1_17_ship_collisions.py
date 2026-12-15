"""
F1-17: Replace CTF_USE_COMPLEX_AS_SIMPLE on all 7 ship models (+ interior, casino games,
legacy guard ship), all dock/pier gangplank ramps & piers, and 19 simple non-terrain props
with clean simple box collision (CTF_USE_DEFAULT).

Run via:
  UnrealEditor-Cmd.exe RocketYard.uproject -ExecutePythonScript=Tools/UE5/fix_f1_17_ship_collisions.py -unattended -nosplash -nop4 -nullrhi
"""
import json
import os
import unreal

REPORT_PATH = os.path.join(
    unreal.Paths.convert_relative_path_to_full(unreal.Paths.project_saved_dir()),
    "f1_17_collision_report.json",
).replace("\\", "/")

SUB = unreal.get_editor_subsystem(unreal.StaticMeshEditorSubsystem)


def make_box(x_min, x_max, y_min, y_max, z_min, z_max, name="Box"):
    elem = unreal.KBoxElem()
    cx = 0.5 * (x_min + x_max)
    cy = 0.5 * (y_min + y_max)
    cz = 0.5 * (z_min + z_max)
    elem.set_editor_property("center", unreal.Vector(cx, cy, cz))
    elem.set_editor_property("rotation", unreal.Rotator(0.0, 0.0, 0.0))
    elem.set_editor_property("x", max(4.0, float(x_max - x_min)))
    elem.set_editor_property("y", max(4.0, float(y_max - y_min)))
    elem.set_editor_property("z", max(4.0, float(z_max - z_min)))
    return elem


def apply_boxes(asset_path, boxes, category="ship"):
    mesh = unreal.EditorAssetLibrary.load_asset(asset_path)
    if not mesh:
        unreal.log_warning(f"F1_17 MISSING: {asset_path}")
        return {"path": asset_path, "status": "missing"}

    SUB.remove_collisions(mesh)
    bs = mesh.get_editor_property("body_setup")
    agg = bs.get_editor_property("agg_geom")
    agg.set_editor_property("box_elems", boxes)
    bs.set_editor_property("agg_geom", agg)
    bs.set_editor_property("collision_trace_flag", unreal.CollisionTraceFlag.CTF_USE_DEFAULT)
    mesh.set_editor_property("body_setup", bs)

    unreal.EditorAssetLibrary.save_loaded_asset(mesh, only_if_is_dirty=False)

    # Re-read to confirm
    bs2 = mesh.get_editor_property("body_setup")
    ctf2 = str(bs2.get_editor_property("collision_trace_flag"))
    n_boxes = len(bs2.get_editor_property("agg_geom").get_editor_property("box_elems"))
    unreal.log(f"F1_17 OK [{category}] {asset_path} -> boxes={n_boxes}, ctf={ctf2}")
    return {"path": asset_path, "category": category, "boxes": n_boxes, "ctf": ctf2, "status": "ok"}


def make_exterior_boat_boxes(asset_path):
    """Build hull deck slab + aft cabin + thin port/starboard gunwales from mesh bounds."""
    mesh = unreal.EditorAssetLibrary.load_asset(asset_path)
    if not mesh:
        return []
    b = mesh.get_bounding_box()
    x0, x1 = b.min.x, b.max.x
    y0, y1 = b.min.y, b.max.y
    z0, z1 = b.min.z, b.max.z
    dx, dy, dz = x1 - x0, y1 - y0, z1 - z0
    deck_z = z0 + dz * 0.42
    rail_top = z0 + dz * 0.62
    cabin_top = z0 + dz * 0.92
    rail_t = max(12.0, dy * 0.06)
    return [
        # Flat main hull/deck slab
        make_box(x0 + dx * 0.04, x1 - dx * 0.04, y0 + dy * 0.06, y1 - dy * 0.06, z0, deck_z, "Deck"),
        # Port & starboard gunwales
        make_box(x0 + dx * 0.08, x1 - dx * 0.08, y0, y0 + rail_t, deck_z, rail_top, "RailPort"),
        make_box(x0 + dx * 0.08, x1 - dx * 0.08, y1 - rail_t, y1, deck_z, rail_top, "RailStbd"),
        # Rear cabin / superstructure block
        make_box(x0 + dx * 0.10, x0 + dx * 0.46, y0 + dy * 0.16, y1 - dy * 0.16, deck_z, cabin_top, "Cabin"),
    ]


results = []

# =============================================================================
# 1. WALKABLE VIP CLUB YACHT (SM_Boat_StripClub_Hull + Interior + Gangplank)
# =============================================================================
results.append(apply_boxes(
    "/Game/Art/Ships/Boat_StripClub/SM_Boat_StripClub_Hull",
    [
        # Smooth flat walkable deck at exact DECK_Z = 274 cm
        make_box(-820, 1080, -345, 345, 0, 274, "Deck"),
        # Rear cabin bulkhead behind bartender
        make_box(875, 1110, -340, 340, 274, 650, "RearCabin"),
        # Bow railing
        make_box(-865, -770, -230, 230, 274, 385, "BowRail"),
        # Port railing (wide center gangplank gap X=[-240, 240] open)
        make_box(-770, -240, -370, -340, 274, 385, "PortRailFwd"),
        make_box(240, 875, -370, -340, 274, 385, "PortRailAft"),
        # Starboard railing (wide center gangplank gap X=[-240, 240] open)
        make_box(-770, -240, 340, 370, 274, 385, "StbdRailFwd"),
        make_box(240, 875, 340, 370, 274, 385, "StbdRailAft"),
    ],
    category="ship_walkable",
))

results.append(apply_boxes(
    "/Game/Art/Ships/Boat_StripClub/SM_Boat_StripClub_Interior",
    [
        # Rear bar counter (bartender aisle behind it stays walkable)
        make_box(735, 815, -205, 205, 274, 380, "BarCounter"),
        # Back-bar credenza & shelves
        make_box(845, 875, -220, 220, 274, 560, "BackBarWall"),
        # Center dance pole column
        make_box(240, 270, -15, 15, 274, 595, "DancePole"),
    ],
    category="ship_walkable",
))

results.append(apply_boxes(
    "/Game/Art/Ships/Boat_StripClub/SM_Boat_StripClub_Gangplank",
    [
        # Flat gangplank floor
        make_box(-86, 86, -213, 213, -7, 6, "RampFloor"),
        # Left & right brass railings
        make_box(-97, -80, -213, 213, 6, 112, "RailL"),
        make_box(80, 97, -213, 213, 6, 112, "RailR"),
    ],
    category="ramp",
))

# =============================================================================
# 2. WALKABLE CASINO BOAT (SM_Boat_Casino + SM_Boat_Casino_Games + SM_Boat_Gangplank)
# =============================================================================
results.append(apply_boxes(
    "/Game/Art/Ships/Boat_Casino/SM_Boat_Casino",
    [
        # Flat watertight deck floor (raw Z_FLOOR = 48 cm; at 3.2x -> 153.6 cm)
        make_box(-355, 355, -96, 96, 0, 48, "Deck"),
        # Bow & Stern bulkheads
        make_box(315, 368, -96, 96, 48, 156, "BowWall"),
        make_box(-368, -315, -96, 96, 48, 156, "SternWall"),
        # Port & Starboard walls with generous center entry opening X=[-100, 100]
        make_box(100, 315, -98, -86, 48, 156, "PortWallFwd"),
        make_box(-315, -100, -98, -86, 48, 156, "PortWallAft"),
        make_box(100, 315, 86, 98, 48, 156, "StbdWallFwd"),
        make_box(-315, -100, 86, 98, 48, 156, "StbdWallAft"),
        # Roof canopy slab
        make_box(-320, 320, -96, 96, 150, 169, "Roof"),
    ],
    category="ship_walkable",
))

results.append(apply_boxes(
    "/Game/Art/Ships/Boat_Casino/SM_Boat_Casino_Games",
    [
        # 6 casino table blocks (leaving center aisle Y=[-30, 30] completely clear!)
        make_box(102, 158, -72, -32, 48, 102, "Table_PortFront"),
        make_box(-6, 50, -72, -32, 48, 102, "Table_PortMid"),
        make_box(-76, -20, -72, -32, 48, 102, "Table_PortAft"),
        make_box(102, 158, 32, 72, 48, 108, "Table_StbdFront"),
        make_box(-6, 50, 32, 72, 48, 102, "Table_StbdMid"),
        make_box(-76, -20, 32, 72, 48, 118, "Table_StbdAft"),
        # Rear VIP Cashier counter
        make_box(-202, -168, -58, 58, 48, 118, "CashierCounter"),
    ],
    category="ship_walkable",
))

results.append(apply_boxes(
    "/Game/Art/DormIsland/SM_Boat_Gangplank",
    [
        # Flat gangplank floor
        make_box(-98, 98, -238.9, 238.9, -12, 6, "RampFloor"),
        # Left & right railings
        make_box(-107, -92, -238.9, 238.9, 6, 110, "RailL"),
        make_box(92, 107, -238.9, 238.9, 6, 110, "RailR"),
    ],
    category="ramp",
))

# =============================================================================
# 3. EXTERIOR SHIPS (BlackMarket, GuardShip, Antique, Rich, Weed + Legacy GuardShip)
# =============================================================================
for ship_path in [
    "/Game/Art/Ships/Boat_BlackMarket/SM_Boat_BlackMarket",
    "/Game/Art/Ships/GuardShip/SM_Boat_GuardShip",
    "/Game/Art/Ships/Boat_Antique/SM_Boat_Antique",
    "/Game/Art/Ships/Boat_Rich/SM_Boat_Rich",
    "/Game/Art/Ships/Boat_Weed/SM_Boat_Weed",
    "/Game/Art/LowPoly/SM_GuardShip",
]:
    results.append(apply_boxes(ship_path, make_exterior_boat_boxes(ship_path), category="ship_exterior"))

# =============================================================================
# 4. DOCKS & PIERS (Flat deck slabs so gangplank transitions are silky smooth)
# =============================================================================
results.append(apply_boxes(
    "/Game/Art/DormIsland/SM_Dorm_WoodPier",
    [make_box(-525, 525, -197, 197.6, -422.5, 4.0, "PierDeck")],
    category="pier",
))
results.append(apply_boxes(
    "/Game/Art/WorkZones/SM_Fish_GrandPier",
    [make_box(-800, 800, -245, 245, -462.8, 12.0, "GrandPierDeck")],
    category="pier",
))
results.append(apply_boxes(
    "/Game/Art/LowPoly/SM_FishingPier",
    [make_box(-900, 900, -210, 210, -220.0, 10.0, "FishingPierDeck")],
    category="pier",
))

# =============================================================================
# 5. OTHER SIMPLE NON-TERRAIN PROPS (Step 3 of F1-17)
# =============================================================================
simple_props = [
    "/Game/Art/Props/Gameplay/SM_CashWad",
    "/Game/Art/Props/Gameplay/SM_TradeCrate",
    "/Game/Art/Props/Gameplay/SM_QuotaBin",
    "/Game/Art/Props/Gameplay/SM_RocketConsole",
    "/Game/Art/Props/Gameplay/SM_WashedBarrel",
    "/Game/Art/Props/Gameplay/SM_ArmWrestleTable",
    "/Game/Art/Props/Gameplay/SM_SolitaryDoor",
    "/Game/Art/Security/SM_DormBridgeGate_DoorL",
    "/Game/Art/Security/SM_DormBridgeGate_DoorR",
    "/Game/Art/MineElevator/SM_ShaftTimber_Ladder",
    "/Game/Art/CaveProps/SM_Cave_DigBlock_Bedrock",
    "/Game/Art/CaveProps/SM_Cave_DigBlock_Rock",
    "/Game/Art/Rocket/Interior/SM_Cabin_Chair",
    "/Game/Art/Rocket/Interior/SM_Cabin_ControlConsole",
    "/Game/Art/MapOverhaul/Farm/SM_Farm_WaterTank",
    "/Game/Art/WorkZones/SM_Farm_WoodFence",
    "/Game/Art/DormIsland/SM_PrisonFenceSection",
    # F1-H1: not here any more, they keep their own (complex) collision:
    #   SM_Farm_OrganicFence - a 48 x 52 m ring fence; one bounding box filled the whole farm.
    #   SM_ConcreteYardPad   - walkable ground; one bounding box put a 4 m high invisible floor over the dorm yard,
    #                          players spawned on top of it and got stuck (smoke test 10/14).
]
for p in simple_props:
    m = unreal.EditorAssetLibrary.load_asset(p)
    if not m:
        continue
    b = m.get_bounding_box()
    results.append(apply_boxes(p, [make_box(b.min.x, b.max.x, b.min.y, b.max.y, b.min.z, b.max.z, "SimpleBox")], category="prop"))

with open(REPORT_PATH, "w", encoding="utf-8") as f:
    json.dump({"updated_count": len(results), "items": results}, f, indent=2)
unreal.log(f"F1_17_DONE: updated={len(results)} report={REPORT_PATH}")
