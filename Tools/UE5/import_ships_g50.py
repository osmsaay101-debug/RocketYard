"""
G-50: the walk-in ships and DT_ShipFits.

  tex            T_ShipK_* pictures                    mat    MI_ShipK_* on M_DormB_Master, M_ShipGlass
  mesh [names]   every mesh of SourceArt/Art/Ships/G50/<Ship>.json over the old asset of that name (the map is not touched), with collision boxes and far versions
  boxes [names]  G-169: only the collision boxes of the same json, for the meshes that ship_solids_g169.py or ship_fit_g272.py changed; models and materials stay
  keys           G-333: SM_Casino_PianoKeyWhite / _Black, the two keys of the casino's piano ("mesh" does it too when the casino is among its ships)
  table          DT_ShipFits: what is inside, lamps, the trader's place, his body and idle; G-330: seats, binoculars and the piano of the ships that have them

  UnrealEditor-Cmd.exe RocketYard.uproject -run=pythonscript -script="Tools/UE5/import_ships_g50.py tex mat mesh table"
  ... -script="Tools/UE5/import_ships_g50.py mesh Mafia Club"
"""
import glob
import json
import math
import os
import sys

import unreal

sys.path.insert(0, os.path.join(unreal.SystemLibrary.get_project_directory(), "Tools", "UE5"))
import import_ship_interiors_g09 as old  # noqa: E402  (mesh_task, lods, Boxes, report, glow_material)

EAL, MEL, TOOLS, P = old.EAL, old.MEL, old.TOOLS, unreal.MaterialProperty
SHIPS, INNER, G50 = "/Game/Art/Ships", "/Game/Art/Ships/Interior", "/Game/Art/Ships/G50"
DORM = "/Game/Art/DormIsland"
SRC = old.ROOT + "SourceArt/Art/Ships/G50/"
TRADERS = "/Game/Art/Characters/G50"
OVER = {"SM_Boat_Rich": "Boat_Rich", "SM_Boat_Weed": "Boat_Weed", "SM_Boat_Antique": "Boat_Antique", "SM_Boat_BlackMarket": "Boat_BlackMarket",
        "SM_Boat_Casino": "Boat_Casino", "SM_Boat_Casino_Games": "Boat_Casino", "SM_Boat_StripClub_Hull": "Boat_StripClub", "SM_Boat_StripClub_Interior": "Boat_StripClub",
        "SM_Boat_GuardShip": None}
# slot of the kit: (picture set, folder of the pictures, metres one picture covers, more numbers)
INST = {
    "ShipK_Deck": ("ShipK_Deck", G50, dict(Tile=2.0, PaintMask=0, MacroAmt=0.55)),
    "ShipK_Paint": ("ShipK_Paint", G50, dict(Tile=2.0, PaintMask=1, MacroAmt=0.45, RunAmt=0.25)),
    "ShipK_Varnish": ("ShipK_Varnish", G50, dict(Tile=1.5, PaintMask=0, MacroAmt=0.35)),
    "ShipK_Fabric": ("ShipK_Fabric", G50, dict(Tile=0.6, PaintMask=0, MacroAmt=0.4)),
    "ShipK_Brass": ("ShipK_Brass", G50, dict(Tile=1.0, PaintMask=0, MetalAmt=1, MacroAmt=0.3)),
    "DormB_Steel": ("DormB_Steel", DORM, dict(Tile=1.0, PaintMask=1, MetalAmt=1, MacroAmt=0.45)),
    "DormB_Sheet": ("DormB_Sheet", DORM, dict(Tile=2.0, PaintMask=1, MetalAmt=1, MacroAmt=0.55, RunAmt=0.3)),
}
# row of the table: trader's mesh and idle; what the map has on the old deck
ROWS = {"Mafia": "Mafia", "Stoner": "Stoner", "Drunkard": "Drunkard", "BlackMarket": "BlackMarket", "Casino": "Casino", "Club": "Club", "GuardShip": "GuardShip"}


def log(m):
    unreal.log_warning("VV [G50] " + m)


def do_tex(_):
    for f in sorted(glob.glob(SRC + "Textures/T_ShipK_*.png")):
        n = os.path.basename(f)[:-4]
        t = old.task(f, G50 + "/Textures", n)
        if not n.endswith("_BC"):
            t.set_editor_property("compression_settings", unreal.TextureCompressionSettings.TC_NORMALMAP if n.endswith("_N") else unreal.TextureCompressionSettings.TC_MASKS)
            t.set_editor_property("srgb", False)
        EAL.save_asset(G50 + "/Textures/" + n, only_if_is_dirty=False)
        log("texture %s %d" % (n, t.blueprint_get_size_x()))


def do_mat(_):
    master = unreal.load_asset(DORM + "/Materials/M_DormB_Master")
    for slot, (pic, folder, nums) in INST.items():
        name = "MI_Ship_" + slot.split("_")[1]
        p = G50 + "/" + name
        mi = unreal.load_asset(p) if EAL.does_asset_exist(p) else TOOLS.create_asset(name, G50, unreal.MaterialInstanceConstant, unreal.MaterialInstanceConstantFactoryNew())
        MEL.clear_all_material_instance_parameters(mi)
        MEL.set_material_instance_parent(mi, master)
        for k in ("BC", "N", "ORM"):
            MEL.set_material_instance_texture_parameter_value(mi, k, unreal.load_asset("%s/Textures/T_%s_%s" % (folder, pic, k)))
        for k, v in dict(nums, DirtH=0, DampAmt=0).items():      # no dirt from the ground: a ship moves
            MEL.set_material_instance_scalar_parameter_value(mi, k, float(v))
        MEL.update_material_instance(mi)
        EAL.save_asset(p, only_if_is_dirty=False)
    has = EAL.does_asset_exist(G50 + "/M_ShipGlass")
    if not has or not isinstance(MEL.get_material_property_input_node(unreal.load_asset(G50 + "/M_ShipGlass"), P.MP_BASE_COLOR), unreal.MaterialExpressionCustom):   # a pane that mirrors the sky; opaque, so it costs nothing
        m = unreal.load_asset(G50 + "/M_ShipGlass") if has else TOOLS.create_asset("M_ShipGlass", G50, unreal.Material, unreal.MaterialFactoryNew())
        # window panes are white in the models: they get the glass colour here, coloured bottles keep their own
        vc = MEL.create_material_expression(m, unreal.MaterialExpressionVertexColor, -800, 0)
        cu = MEL.create_material_expression(m, unreal.MaterialExpressionCustom, -500, 0)
        cu.set_editor_property("output_type", unreal.CustomMaterialOutputType.CMOT_FLOAT3)
        i0 = unreal.CustomInput()
        i0.set_editor_property("input_name", "C")
        cu.set_editor_property("inputs", [i0])
        cu.set_editor_property("code", "float m = saturate((min(C.r, min(C.g, C.b)) - 0.9) * 20); return lerp(C, float3(0.055, 0.12, 0.15), m);")
        if not (MEL.connect_material_expressions(vc, "", cu, "C") and MEL.connect_material_property(cu, "", P.MP_BASE_COLOR)):
            log("LINK FAILED glass")
        if has:
            MEL.recompile_material(m)
            EAL.save_asset(G50 + "/M_ShipGlass", only_if_is_dirty=False)
            return old.glow_material()
        for i, (prop, v) in enumerate(((P.MP_ROUGHNESS, 0.07), (P.MP_SPECULAR, 0.9), (P.MP_METALLIC, 0.0))):
            c = MEL.create_material_expression(m, unreal.MaterialExpressionConstant, -500, 200 + 100 * i)
            c.set_editor_property("r", v)
            MEL.connect_material_property(c, "", prop)
        MEL.recompile_material(m)
        EAL.save_asset(G50 + "/M_ShipGlass", only_if_is_dirty=False)
    old.glow_material()


def slot_material(slot):
    if "Glow" in slot:
        return old.glow_material()
    if "Glass" in slot:
        return unreal.load_asset(G50 + "/M_ShipGlass")
    return unreal.load_asset(G50 + "/MI_Ship_" + slot.split("_")[1])


def folder_of(name):
    if name in OVER and OVER[name]:
        return SHIPS + "/" + OVER[name]
    if name == "SM_Boat_GuardShip":
        found = [a for a in EAL.list_assets(SHIPS, True) + EAL.list_assets("/Game/Art/Environment", True) if a.split(".")[0].endswith("/SM_Boat_GuardShip")]
        return found[0].split(".")[0].rsplit("/", 1)[0] if found else SHIPS + "/GuardShip"
    return INNER


def data(names=()):
    for f in sorted(glob.glob(SRC + "*.json")):
        d = json.load(open(f, encoding="utf8"))
        if d.get("ship") in ROWS and (not names or d["ship"] in names):
            yield d


def put_boxes(sm, mesh, d, n):
    b = old.Boxes(d["scale"])
    for c, size, yaw, pitch in d["boxes"].get(n, []):
        b.add(c, size, yaw, pitch)
    sm.remove_collisions(mesh)
    bs = mesh.get_editor_property("body_setup")
    agg = bs.get_editor_property("agg_geom")
    agg.set_editor_property("box_elems", b.out)
    bs.set_editor_property("agg_geom", agg)
    bs.set_editor_property("collision_trace_flag", unreal.CollisionTraceFlag.CTF_USE_SIMPLE_AS_COMPLEX if b.out else unreal.CollisionTraceFlag.CTF_USE_DEFAULT)
    mesh.set_editor_property("body_setup", bs)


def do_boxes(names):
    sm = old.subsystem()
    for d in data(names):
        for n, built in d.get("built", {}).items():
            L = d["boxes"].get(n, [])
            if len(L) <= built and L == d.get("before_fit", {}).get(n, L):            # as the builder made them
                continue
            mesh = unreal.load_asset(folder_of(n) + "/" + n)
            if not mesh:
                log("no mesh %s" % n)
                continue
            put_boxes(sm, mesh, d, n)
            ok = EAL.save_loaded_asset(mesh, only_if_is_dirty=False)
            log("boxes of %s: %d in the json, %d in the mesh, %d triangles, %d far versions, saved %s" % (
                n, len(d["boxes"][n]), sm.get_simple_collision_count(mesh), mesh.get_num_triangles(0), sm.get_lod_count(mesh), ok))


def lamp_row(q, k, strength):
    out = dict(At=dict(X=q["at"][0] / k, Y=q["at"][1] / k, Z=q["at"][2] / k), Color=dict(R=q["color"][0], G=q["color"][1], B=q["color"][2], A=1.0),
               Lumens=q["lumens"] * strength, Radius=q["radius"], SpecularScale=q.get("specular", 1.0), bCastShadows=bool(q.get("shadow")), Cone=q.get("cone", 0.0))
    if out["Cone"]:
        out["Aim"] = dict(Pitch=q.get("aim", (-90, 0))[0], Yaw=q.get("aim", (-90, 0))[1], Roll=0.0)
    return out


def do_mesh(names):
    sm = old.subsystem()
    for d in data(names):
        for n, cull in d["culls"].items():
            dest = folder_of(n)
            path = dest + "/" + n
            if EAL.does_asset_exist(path):                       # the old slots and far versions would stay
                was = unreal.load_asset(path)
                sm.remove_lods(was)
                was.set_editor_property("static_materials", [])
            mesh = old.mesh_task(SRC + n + ".fbx", dest, n)
            if not mesh:
                continue
            for i, s in enumerate(mesh.static_materials):
                mesh.set_material(i, slot_material(str(s.material_slot_name)))
            big = "_Interior" not in n and "_Games" not in n
            old.lods(sm, mesh, ((1.0, 1.0), (0.5, 0.42), (0.22, 0.2), (0.08, 0.07)) if big else ((1.0, 1.0), (0.45, 0.35), (0.18, 0.16)))
            for i in range(sm.get_lod_count(mesh)):
                b = sm.get_lod_build_settings(mesh, i)
                b.set_editor_property("use_full_precision_u_vs", True)   # the pictures lie in metres
                b.set_editor_property("generate_lightmap_u_vs", False)
                sm.set_lod_build_settings(mesh, i, b)
            put_boxes(sm, mesh, d, n)
            EAL.save_loaded_asset(mesh, only_if_is_dirty=False)
            old.report(sm, mesh)
        if d["ship"] == "Casino":
            do_keys()


def do_keys(_=()):
    """G-333: the keys of the casino's piano (G-355: and the croupiers' step), beside the other small parts of the casino and made like them (import_casino_games_g09.py):
    real size, the kit's materials, no far versions, nothing to bump into."""
    sm, dest = old.subsystem(), SHIPS + "/Casino"
    for n in ("SM_Casino_PianoKeyWhite", "SM_Casino_PianoKeyBlack", "SM_Casino_DealerStep"):
        if not os.path.exists(SRC + n + ".fbx"):
            log("no file %s.fbx" % n)
            continue
        if EAL.does_asset_exist(dest + "/" + n):
            was = unreal.load_asset(dest + "/" + n)
            sm.remove_lods(was)
            was.set_editor_property("static_materials", [])
        mesh = old.mesh_task(SRC + n + ".fbx", dest, n)
        if not mesh:
            continue
        for i, s in enumerate(mesh.static_materials):
            mesh.set_material(i, slot_material(str(s.material_slot_name)))
        for i in range(sm.get_lod_count(mesh)):
            b = sm.get_lod_build_settings(mesh, i)
            b.set_editor_property("use_full_precision_u_vs", True)
            b.set_editor_property("generate_lightmap_u_vs", False)
            sm.set_lod_build_settings(mesh, i, b)
        sm.remove_collisions(mesh)
        bs = mesh.get_editor_property("body_setup")
        bs.set_editor_property("collision_trace_flag", unreal.CollisionTraceFlag.CTF_USE_SIMPLE_AS_COMPLEX)   # simple = nothing: hands and traces go through
        mesh.set_editor_property("body_setup", bs)
        EAL.save_loaded_asset(mesh, only_if_is_dirty=False)
        old.report(sm, mesh)


def trader_row(d):
    """The [E] box of the json is in the ship's frame; the game wants it round the trader, +x where he looks."""
    t = d.get("trader")
    if not t:
        return {}
    f, c, yaw = t["feet"], t["box_center"], math.radians(t["yaw"])
    if math.hypot(c[0] - f[0], c[1] - f[1]) < 170 and abs(c[2] - f[2]) < 200:
        x, y, z = (q - p for p, q in zip(f, c))
        c = [x * math.cos(yaw) + y * math.sin(yaw), -x * math.sin(yaw) + y * math.cos(yaw), z]
        e = t["box_extent"]
        if abs(math.sin(yaw)) > 0.7:
            e = [e[1], e[0], e[2]]
        t = dict(t, box_center=c, box_extent=e)
    v = lambda p, k=1.0: dict(X=p[0] / k, Y=p[1] / k, Z=p[2] / k)
    return dict(TraderFeet=v(f, d["scale"]), TraderYaw=t["yaw"], BoxCenter=v(t["box_center"]), BoxExtent=v(t["box_extent"]))


def show_rows(d, v, k):
    """G-100: the seats, the stage and the bar of a ship that has them (AClubStage). G-330, G-333: seats of the other ships, what one looks
    through, the piano. Places are in the mesh's own space like everything here (the json's cm divided by the ship's scale)."""
    w = lambda p, last: dict(X=p[0] / k, Y=p[1] / k, Z=p[2] / k, W=float(last))
    out = dict(Seats=[dict(At=v(s["at"], k), Yaw=s["yaw"], bBarStool=s["pose"] == "Bar") for s in d.get("seats", [])],
               Scopes=[w(s["at"], s["yaw"]) for s in d.get("scopes", [])])
    p = d.get("piano")
    if p:
        out.update(PianoSeat=w(p["seat"]["at"], p["seat"]["yaw"]), PianoKeysYaw=float(p["keys_yaw"]), PianoFirstNote=int(p["first_midi"]),
                   PianoKeys=[w(q["at"], 1.0 if q["black"] else 0.0) for q in p["keys"]])
    if d.get("stage_path"):
        out.update(StagePath=[v(p, k) for p in d["stage_path"]], StageYaw=d["stage"].get("yaw", 180.0), StageRadius=d["stage"]["radius"] / k,
                   StageLights=[v(q["at"], k) for q in d.get("stage_lights", [])])
    if d.get("drinks"):
        out.update(DrinkKinds=[q["kind"] for q in d["drinks"]], DrinkPlaces=[dict(X=q["at"][0] / k, Y=q["at"][1] / k, Z=q["at"][2] / k, W=q["yaw"]) for q in d["drinks"]])
    return out


def do_table(_):
    path = "/Game/Data/DT_ShipFits"
    dt = unreal.load_asset(path) if EAL.does_asset_exist(path) else None
    if dt is None:
        f = unreal.DataTableFactory()
        f.set_editor_property("struct", unreal.load_object(None, "/Script/RocketYard.RYShipFitRow"))
        dt = TOOLS.create_asset("DT_ShipFits", "/Game/Data", unreal.DataTable, f)
    ref = lambda p: "%s.%s" % (p, p.rsplit("/", 1)[1]) if EAL.does_asset_exist(p) else "None"
    v = lambda p, k: dict(X=p[0] / k, Y=p[1] / k, Z=p[2] / k)
    rows = []
    extra = json.load(open(old.ROOT + "Tools/UE5/ships_g50.json", encoding="utf8"))
    def lamps(n, own):                                                 # G-187: "more_lights" adds lamps or changes one of the same name
        by = {q["name"]: dict(q) for q in own}
        for q in extra["more_lights"].get(n, []):
            by.setdefault(q["name"], {}).update(q)
        return by.values()

    LOOKS = json.load(open(old.ROOT + "Tools/UE5/avatar_g161.json", encoding="utf8"))["presets"]                      # G-161
    for d in data():
        n, k = d["ship"], d["scale"]
        parts = [dict(Mesh=ref(INNER + "/" + m), bCollision=bool(d["boxes"].get(m)), CullDistance=float(cull)) for m, cull in d["culls"].items()
                 if m.startswith("SM_Ship_") and not m.endswith(("_Boarding", "_BoardingLeft", "_NightKit"))]
        row = dict(Name=n, Parts=parts, TraderMesh="None", TraderLook="Trader_" + n if "Trader_" + n in LOOKS else "None", TraderIdle=ref("%s/Anim_Trader_%s_Idle" % (TRADERS, n)),
                   Lights=[lamp_row(q, k, extra["lamp_scale"].get(n, extra["lamp_scale"]["default"])) for q in lamps(n, d["lights"])],
                   Dealers=[dict(X=q["feet"][0] / k, Y=q["feet"][1] / k, Z=q["feet"][2] / k, W=q["yaw"]) for q in (d.get("dealer%d" % j) for j in range(8)) if q],
                   HiddenRiders=extra["hidden_riders"].get(n, []), ShoreSpot=v(extra.get("shore_spot", {}).get(n, (0, 0, 0)), 1.0),
                   MooringShift=v(extra.get("mooring_shift", {}).get(n, (0, 0, 0)), 1.0),
                   Ladder=ref(INNER + "/SM_Ship_Guard_Boarding") if n == "GuardShip" else "None")
        row.update(trader_row(d))
        row.update(show_rows(d, v, k))
        rows.append(row)
    ok = unreal.DataTableFunctionLibrary.fill_data_table_from_json_string(dt, json.dumps(rows))
    EAL.save_loaded_asset(dt, only_if_is_dirty=False)
    log("DT_ShipFits %s: %s" % (ok, [(r["Name"], len(r["Parts"]), len(r["Lights"]), r["TraderLook"]) for r in rows]))
    log("DT_ShipFits seats, scopes, piano keys: %s" % [(r["Name"], len(r["Seats"]), len(r["Scopes"]), len(r.get("PianoKeys", []))) for r in rows])


if __name__ == "__main__":
    words = sys.argv[1:]
    steps = {"tex": do_tex, "mat": do_mat, "mesh": do_mesh, "boxes": do_boxes, "keys": do_keys, "table": do_table}
    names = [w for w in words if w not in steps]
    for w in words:
        if w in steps:
            steps[w](names)
