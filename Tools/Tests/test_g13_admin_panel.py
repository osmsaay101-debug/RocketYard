# G-13 - F10 admin panel: every label is readable (text, size, colour, on screen), and the
# "all items, unlimited" cheat. Host only: the panel opens for the host (player 0).
import os, sys, unreal
sys.path.insert(0, os.path.join(unreal.Paths.convert_relative_path_to_full(unreal.Paths.project_dir()), "Tools", "Tests"))
import ry_pie as T

S = {}


def panel(k):
    w = T.pc(k).get_top_window()
    return w if w and w.get_class().get_name().startswith("WBP_AdminPanel") else None


def open_panel():
    T.pc(0).toggle_admin_panel()


def dump():
    p = panel(0)
    T.check("F10 opens the admin panel on the host", p is not None)
    if not p:
        return
    key = p.get_path_name() + "."
    rows = []
    for x in unreal.ObjectIterator(unreal.TextBlock):
        try:
            if not x.get_path_name().startswith(key):
                continue
        except Exception:
            continue
        font = x.get_editor_property("font")
        col = x.get_editor_property("color_and_opacity").get_editor_property("specified_color")
        size = x.get_desired_size()
        rows.append((x.get_name(), str(x.get_text()), font.get_editor_property("size"),
                     font.get_editor_property("font_object"), col.a, x.get_render_opacity(),
                     T.ename(x.get_visibility()), size.x, size.y))
    for r in rows:
        T.log("ADMINTEXT %s text='%s' size=%s font=%s alpha=%.2f opacity=%.2f vis=%s geo=%.0fx%.0f" %
              (r[0], r[1], r[2], r[3].get_name() if r[3] else None, r[4], r[5], r[6], r[7], r[8]))
    S["rows"] = rows
    no_font = [r[0] for r in rows if not r[3]]
    T.check("every label of the panel has a font (no tofu boxes)", len(rows) >= 20 and not no_font,
            "%d labels, without font: %s" % (len(rows), ", ".join(no_font) or "-"))
    empty = [r[0] for r in rows if not r[1].strip() and r[0] != "Txt_ModeHint"]
    T.check("every label has text, full alpha and is visible", not empty and all(r[4] > 0.9 and r[5] > 0.9 and r[6] in ("VISIBLE", "HIT_TEST_INVISIBLE", "SELF_HIT_TEST_INVISIBLE") for r in rows),
            ", ".join(empty) or "-")
    T.shot(0, "admin_panel")


# ------------------------------------------------------------------ "all items, unlimited" cheat

G = unreal.GameplayStatics
CHEAT = unreal.AdminCheat.INFINITE_ITEMS
CHEAT_LABEL = "TUM ESYALAR SINIRSIZ"
SLOW_SMELT = 100000.0   # no ore finishes smelting while the test runs, so the furnace never has metal ready


def spc(k):
    """Player k's controller on the server."""
    return G.get_player_controller(T.world(0), k)


def spawn(k):
    """Player k's prisoner on the server."""
    return spc(k).get_controlled_pawn()


def later(target, command, delay=0.0):
    unreal.RYTestLibrary.call_later(target, command, delay)


def stash(prisoner):
    return prisoner.get_stash_component() if prisoner else None


def host_in_client():
    """The host's prisoner as the client's world sees it."""
    me = T.pawn(0)
    name = me.player_state.get_player_name() if me and me.player_state else None
    others = [a for a in T.actors(1, unreal.CH_Prisoner) if a != T.pawn(1)]
    named = [a for a in others if a.player_state and a.player_state.get_player_name() == name]
    return (named or others or [None])[0]


def cheat_label(p):
    """Label TextBlock of Btn_Cheat6 (by name, else the button's first child)."""
    lbl = T.widget(0, "Btn_Cheat6_Label", p)
    if not lbl:
        b = T.widget(0, "Btn_Cheat6", p)
        c = b.get_child_at(0) if b else None
        lbl = c if isinstance(c, unreal.TextBlock) else None
    return lbl


def basket(st):
    return [(str(i.item_id), i.quantity, i.slot_index) for i in st.get_editor_property("legal_basket")]


def furnace():
    return S.get("furnace")


def furnace_state(f):
    return f.get_editor_property("queued_iron_ore"), f.get_editor_property("ready_metal_supports")


def furnace_interact(delay=0.0):
    """Server: the host uses the furnace ([E]), straight on the actor (no window gate on that path; the host stands at the furnace)."""
    later(furnace(), "Interact %s" % T.pc(0).get_path_name(), delay)


def c_cheat_button():
    p = panel(0)
    S["panel"] = p
    btn = T.widget(0, "Btn_Cheat6", p) if p else None
    T.check("the panel has the 'all items, unlimited' button (Btn_Cheat6)", btn is not None)
    lbl = cheat_label(p) if p else None
    font = lbl.get_editor_property("font").get_editor_property("font_object") if lbl else None
    T.check("Btn_Cheat6 label has a font", font is not None, font.get_name() if font else "-")
    txt = str(lbl.get_text()) if lbl else None
    T.check("Btn_Cheat6 reads '%s: KAPALI' before the click" % CHEAT_LABEL, txt == CHEAT_LABEL + ": KAPALI", repr(txt))
    T.shot(0, "admin_panel_items_off")


def c_before_cheat():
    st = stash(T.pawn(0))
    T.check("before the cheat: the host's server stash has no infinite items", st is not None and not st.has_infinite_items())
    S["ore0"] = st.count_item(False, "IronOre") if st else -1
    S["wood0"] = st.count_item(False, "Wood") if st else -1
    T.log("host real counts before the cheat: IronOre=%d Wood=%d basket=%s" % (S["ore0"], S["wood0"], basket(st) if st else None))
    T.check("before the cheat: IronOre count is a real count (not 999)", 0 <= S["ore0"] < 999, "IronOre=%d" % S["ore0"])


def s_click_cheat():
    p = S.get("panel")
    if not p:
        T.check("click Btn_Cheat6", False, "no admin panel")
        return
    T.press(0, "Btn_Cheat6", p)
    T.log("Btn_Cheat6 clicked")


def c_cheat_on():
    srv = stash(T.pawn(0))
    T.check("cheat on: the host's prisoner on the server has infinite items", srv is not None and srv.has_infinite_items())
    hc = host_in_client()
    T.check("cheat on: the host's prisoner in the client's world has it too (replicated)",
            hc is not None and stash(hc) and stash(hc).has_infinite_items(), hc.get_name() if hc else "host not found in client world")
    cs, cc = stash(spawn(1)), stash(T.pawn(1))
    T.check("cheat on: the client's own prisoner does not have it (server and client)",
            cs is not None and cc is not None and not cs.has_infinite_items() and not cc.has_infinite_items(),
            "server %s client %s" % (cs.has_infinite_items() if cs else None, cc.has_infinite_items() if cc else None))
    p = S.get("panel")
    lbl = cheat_label(p) if p else None
    txt = str(lbl.get_text()) if lbl else None
    T.check("Btn_Cheat6 reads '%s: ACIK' after the click" % CHEAT_LABEL, txt == CHEAT_LABEL + ": ACIK", repr(txt))
    T.shot(0, "admin_panel_items_on")


def s_prepare_furnace():
    T.pc(0).toggle_admin_panel()   # closes it (it is in the viewport)
    found = T.actors(0, unreal.SmeltingFurnace)
    T.check("the map has a smelting furnace", bool(found), "%d furnaces" % len(found))
    if not found:
        S["furnace"] = None
        return
    here = T.pawn(0).get_actor_location()
    f = min(found, key=lambda a: (a.get_actor_location() - here).length())
    S["furnace"] = f
    # G-15: the furnace [E] now needs the user within 350 cm (server check), so the host stands at its mouth
    T.pawn(0).set_actor_location(f.get_actor_location() + f.get_actor_forward_vector() * 170.0 + unreal.Vector(0.0, 0.0, 100.0), False, True)
    S["smelt_sec"] = f.get_editor_property("smelt_duration_sec")
    f.set_editor_property("smelt_duration_sec", SLOW_SMELT)
    q, r = furnace_state(f)
    T.log("furnace %s at %s: queued=%d ready=%d smelt=%.1fs (slowed to %.0f s for the test)" %
          (f.get_name(), f.get_actor_location(), q, r, S["smelt_sec"], SLOW_SMELT))
    if r > 0:
        T.log("furnace has %d metal ready: one [E] collects it first, so the ore path runs next" % r)
        furnace_interact()


def s_furnace_with_cheat():
    T.check("the admin panel is closed before using the furnace", panel(0) is None)
    st = stash(T.pawn(0))
    counts = {"IronOre": st.count_item(False, "IronOre"), "Wood": st.count_item(False, "Wood"),
              "RocketFrame (contraband)": st.count_item(True, "RocketFrame")}
    T.check("cheat on: count_item gives 999 for IronOre, Wood and contraband RocketFrame",
            all(v == 999 for v in counts.values()), str(counts))
    S["basket"] = basket(st)
    T.log("host basket before the furnace: %s" % S["basket"])
    f = furnace()
    if not f:
        return
    S["q0"], S["r0"] = furnace_state(f)
    T.check("furnace has no metal ready (the [E] uses ore)", S["r0"] == 0, "ready=%d" % S["r0"])
    furnace_interact(0.0)
    furnace_interact(0.3)


def c_furnace_with_cheat():
    st = stash(T.pawn(0))
    now = basket(st)
    T.check("cheat on: the furnace used nothing from the basket", now == S.get("basket"),
            "before %s after %s" % (S.get("basket"), now))
    f = furnace()
    if not f:
        return
    q, r = furnace_state(f)
    T.check("cheat on: two [E] at the furnace queue 2 iron ore", q == S["q0"] + 2 and r == S["r0"],
            "queued %d -> %d, ready %d -> %d" % (S["q0"], q, S["r0"], r))


def s_cheat_off():
    T.pawn(0).admin_set_cheat(CHEAT, False)
    T.log("cheat turned off on the server pawn")


def c_cheat_off():
    st = stash(T.pawn(0))
    T.check("cheat off: the host's server stash has no infinite items", not st.has_infinite_items())
    hc = host_in_client()
    T.check("cheat off: the client's world sees it off too", hc is not None and stash(hc) is not None and not stash(hc).has_infinite_items())
    ore = st.count_item(False, "IronOre")
    T.check("cheat off: IronOre count is the real count again", ore == S.get("ore0"), "%d (before %s)" % (ore, S.get("ore0")))
    f = furnace()
    S["no_ore_check"] = False
    if not f:
        return
    if ore > 0:
        T.log("no-ore furnace check skipped: the host holds %d IronOre, [E] would load it" % ore)
        return
    S["no_ore_check"] = True
    S["q1"], S["r1"] = furnace_state(f)
    S["basket1"] = basket(st)
    furnace_interact()


def c_furnace_no_ore():
    f = furnace()
    if f and S.get("no_ore_check"):
        q, r = furnace_state(f)
        T.check("cheat off, no ore: [E] at the furnace queues nothing", q == S["q1"] and r == S["r1"],
                "queued %d -> %d, ready %d -> %d" % (S["q1"], q, S["r1"], r))
        now = basket(stash(T.pawn(0)))
        T.check("cheat off, no ore: the basket did not change", now == S["basket1"], "before %s after %s" % (S["basket1"], now))
    if f and "smelt_sec" in S:
        f.set_editor_property("smelt_duration_sec", S["smelt_sec"])


def s_client_toggle():
    T.pc(1).toggle_admin_panel()


def c_client_no_panel():
    w = T.pc(1).get_top_window()
    T.check("the client cannot open the admin panel (F10 shows only a toast)", panel(1) is None,
            "top window: %s" % (w.get_class().get_name() if w else None))


steps = [
    (2.0, open_panel),
    (1.5, dump),
    (0.5, c_cheat_button),
    (0.5, c_before_cheat),
    (0.5, s_click_cheat),
    (1.0, c_cheat_on),
    (0.7, s_prepare_furnace),     # closes the panel, slows the furnace, collects ready metal if any
    (1.0, s_furnace_with_cheat),
    (1.0, c_furnace_with_cheat),
    (0.5, s_cheat_off),
    (1.0, c_cheat_off),
    (1.0, c_furnace_no_ore),
    (0.5, s_client_toggle),
    (1.0, c_client_no_panel),
]

T.run("g13_admin_panel", steps)
