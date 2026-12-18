# G-16 - F10 admin panel "ROKETI KUR": one click and the rocket is finished.
#   The host opens the panel: the button is there with a readable label, the close button too.
#   The client asks the server for the same action: refused, the rocket does not move.
#   The host clicks it: on the server and on the client the rocket is at its last stage (ready to launch), the island
#   state shows 100 %, the finished rocket shows. A second click changes nothing. The finished rocket can be boarded
#   (enter the cabin, sit in a chair) like one built part by part (G-14).
import os, sys, unreal
sys.path.insert(0, os.path.join(unreal.Paths.convert_relative_path_to_full(unreal.Paths.project_dir()), "Tools", "Tests"))
import ry_pie as T

G = unreal.GameplayStatics
READY = unreal.RocketStage.STAGE5_READY_TO_LAUNCH
S = {}


def panel(k):
    w = T.pc(k).get_top_window()
    return w if w and w.get_class().get_name().startswith("WBP_AdminPanel") else None


def rocket(k):
    rs = T.actors(k, unreal.RocketSiteBase)
    return rs[0] if rs else None


def gs(k):
    return G.get_game_state(T.world(k))


def stage(k):
    r = rocket(k)
    return r.get_editor_property("current_stage") if r else None


def label(p, name):
    b = T.widget(0, name, p)
    c = b.get_child_at(0) if b else None
    return str(c.get_text()) if isinstance(c, unreal.TextBlock) else None


def s_setup():
    T.check("the map has the rocket site on both sides", rocket(0) is not None and rocket(1) is not None)
    S["start"] = stage(0)
    T.log("rocket at the start: %s, island %.0f %%" % (T.ename(S["start"]), gs(0).get_editor_property("rocket_progress_percent")))
    T.check("the rocket is not finished at the start", S["start"] != READY, T.ename(S["start"]))
    T.pc(0).toggle_admin_panel()


def c_button():
    p = panel(0)
    S["panel"] = p
    T.check("F10 opens the admin panel on the host", p is not None)
    if not p:
        return
    T.check("the panel has the 'ROKETI KUR' button (Btn_Action5)", label(p, "Btn_Action5") == "ROKETI KUR", repr(label(p, "Btn_Action5")))
    T.check("the close button is still there", label(p, "Btn_Close") == "[F10] KAPAT", repr(label(p, "Btn_Close")))
    T.shot(0, "admin_panel_rocket_button")


def s_client_asks():
    unreal.RYTestLibrary.call_later(T.pc(1), "Server_AdminAction CompleteRocket", 0.0)


def c_client_refused():
    T.check("the client's request is refused: the rocket did not change (%s)" % T.ename(stage(0)), stage(0) == S["start"])


def s_click():
    p = S.get("panel")
    if not p:
        T.check("click Btn_Action5", False, "no admin panel")
        return
    T.press(0, "Btn_Action5", p)


def c_finished():
    for k in (0, 1):
        pct = gs(k).get_editor_property("rocket_progress_percent")
        T.check("%s: the rocket is finished (%s) and the island shows %.0f %%" % (T.side(k), T.ename(stage(k)), pct),
                stage(k) == READY and pct >= 99.9 and gs(k).get_editor_property("rocket_stage") == READY)
    r = rocket(1)
    c = r.get_actor_location()
    # the rocket stands in the underground silo workshop (pad ~455 behind the console): look from inside the workshop
    T.capture(1, unreal.Vector(c.x + 600.0, c.y + 900.0, c.z + 400.0), unreal.Vector(c.x, c.y + 455.0, c.z + 600.0), "rocket_finished_client_view")
    T.check("client: the next part is none (nothing left to build)", str(r.get_next_part_id()) == "None", str(r.get_next_part_id()))
    T.pc(0).toggle_admin_panel()
    T.shot(0, "rocket_finished")


def s_click_again():
    T.pc(0).toggle_admin_panel()


def s_press_again():
    p = panel(0)
    if p:
        T.press(0, "Btn_Action5", p)


def c_still_finished():
    T.check("a second click changes nothing (%s)" % T.ename(stage(0)), stage(0) == READY)
    T.pc(0).toggle_admin_panel()


def s_board():
    r = rocket(0)
    S["entered"] = r.enter_cabin(T.pc(0))
    S["seated"] = r.board_rocket(T.pc(0), -1)


def c_board():
    r = rocket(0)
    T.check("the finished rocket can be entered (cabin)", S["entered"] and r.is_in_cabin(T.pawn(0)))
    T.check("and a chair taken", S["seated"])
    T.shot(0, "rocket_cabin_after_admin_build")


T.run("g16_admin_rocket", [(3.0, s_setup), (1.5, c_button), (0.3, s_client_asks), (1.2, c_client_refused),
                           (0.3, s_click), (1.5, c_finished), (0.5, s_click_again), (1.0, s_press_again),
                           (1.0, c_still_finished), (0.5, s_board), (1.5, c_board)])
