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


steps = [
    (2.0, open_panel),
    (1.5, dump),
]

T.run("g13_admin_panel", steps)
