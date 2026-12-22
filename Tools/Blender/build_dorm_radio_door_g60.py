"""
G-60: the radio of cell 1, repaired, and the main door of the dorm that the guards lock at night.

  blender -b --python-exit-code 1 --python Tools/Blender/build_dorm_radio_door_g60.py -- [radio] [door] [place]

  SM_PrisonRadio.fbx            origin bottom middle, front +X; slots M_PrisonRadio (baked) and Dial (T_PrisonRadio_Dial.png, UV 0..1; the game lights it)
  SM_Dorm_MainDoor_L / _R.fbx   origin on the hinge axis at floor level, in the building at (8.92, +1.15, 0) / (8.92, -1.15, 0), closed pose = no rotation;
                                they open outward: L +95, R -95 degrees round Z in Blender = yaw -95 / +95 in Unreal
  SM_Dorm_MainDoor_Lock.fbx     chain, padlock and the shot part of the bolt, only seen while locked; origin (8.92, 0, 0)
  Textures/T_PrisonRadio_* (1024), T_Dorm_MainDoor_* (2048, shared by the three door meshes, slot M_Dorm_MainDoor)

"place" only takes pictures of the door in the building. Metres, Z up. Blender (x, y, z) -> Unreal (x, -y, z).
"""
import math
import os
import random
import subprocess
import sys
import tempfile
import time

import bmesh
import bpy
from mathutils import Matrix, Vector, noise

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import build_dorm_cell_props_g47 as pr
import dorm_detail_kit as kit
from build_dorm_cell_papers_g47 import EDGE
from build_dorm_cell_props_g47 import Layer, Prop, export, rrect
from dorm_detail_kit import OUT, TEX, style

PI = math.pi
WORK = tempfile.mkdtemp()

# -- styles ----------------------------------------------------------------------------------------------------------
style("radio_teal", kind="plain", a="#3C8580", b="#2F6F6C", under="#A67C50", wear=0.62, rough=0.42, bump=0.05, edge=0.005, dust=0.0, streaks=0.12, grime=0.6)
style("radio_cream", kind="plain", a="#D9CBA3", b="#C7B687", under="#8C7448", wear=0.25, rough=0.45, bump=0.04, edge=0.003, dust=0.0, streaks=0.15, grime=0.75)
style("radio_cloth", kind="plain", a="#8A6B3E", b="#75582F", under="#B99B66", wear=0.0, rough=0.97, bump=0.1, dust=0.0, streaks=0.0, grime=0.5)
style("ivory", kind="plain", a="#E6D9B6", b="#D3C294", under="#F2E9CF", wear=0.3, rough=0.32, bump=0.03, edge=0.003, dust=0.0, streaks=0.0, grime=1.0)
style("hardboard", kind="plain", a="#6E4C31", b="#573A25", under="#94704C", wear=0.35, rough=0.85, bump=0.12, edge=0.003, dust=0.0, streaks=0.2)
style("slot_dark", kind="plain", a="#15110E", b="#0E0B09", under="#15110E", wear=0.0, rough=0.95, dust=0.0, streaks=0.0)
style("brass_radio", like="brass_old", a="#B48C47", b="#8E6C36", under="#E0BE7A", edge=0.003, rough=0.3)
style("chrome_radio", like="chrome_old", edge=0.003, rust=0.1)
style("tin_patch", like="tin", a="#A3A8A8", b="#868C8D", rust=0.32, edge=0.003, dust=0.0)
style("tape", kind="plain", a="#2C2B2A", b="#201F1F", under="#55514B", wear=0.35, rough=0.7, bump=0.15, edge=0.002, dust=0.0, streaks=0.0)
style("jewel", kind="plain", a="#A3241B", b="#7E1A14", under="#C8443A", wear=0.0, rough=0.12, bump=0.0, dust=0.0, streaks=0.0)

style("door_paint", like="paint_blue", a="#6F8C99", b="#5F7B88", under="#6B5B4E", wear=0.60, rust=0.34, rough=0.52, streaks=0.55, dust=0.35, bump=0.2)
style("door_back", like="door_paint", a="#6A8692", b="#5B7682", wear=0.55, rust=0.30)
style("door_frame", like="paint_blue", a="#5A6D74", b="#4B5C63", under="#76716A", wear=0.72, rust=0.42, rough=0.5, streaks=0.5, dust=0.35)
style("door_rivet", like="door_paint", a="#64808C", b="#56707C", wear=0.8, rust=0.48)
style("grip", kind="bare", a="#74797A", b="#565A5B", under="#C0C3C2", wear=0.7, rough=0.34, metal=0.75, rust=0.18, dust=0.2)
style("chain", kind="bare", a="#777B7B", b="#5A5D5D", under="#B7BABA", wear=0.6, rough=0.42, metal=0.7, rust=0.30, edge=0.004, dust=0.0)
style("lock_brass", kind="bare", a="#C08F3C", b="#9A7030", under="#EBCB80", wear=0.6, rough=0.30, metal=0.65, rust=0.0, edge=0.008, dust=0.0)
style("sign_tin", kind="metal", a="#E0D6B8", b="#CFC3A0", under="#5B4A3C", wear=0.42, rust=0.30, rough=0.42, dust=0.2, streaks=0.45)


# -- pictures made by Edge ------------------------------------------------------------------------------------------
def photo(name, w, h, body, bg, to=None, size=None):
    """an SVG of w x h photographed; returns the path. to/size: also saved there at that size"""
    d = tempfile.mkdtemp()
    png, f = os.path.join(WORK, name + ".png"), os.path.join(d, "p.html")
    open(f, "w", encoding="utf-8").write('<!doctype html><meta charset="utf-8"><body style="margin:0;background:%s;overflow:hidden"><svg style="position:absolute;left:0;top:0" width="%d" height="%d" viewBox="0 0 %d %d"><rect width="100%%" height="100%%" fill="%s"/>%s</svg>' % (bg, w, h, w, h, bg, body))
    subprocess.run([EDGE, "--headless=new", "--disable-gpu", "--hide-scrollbars", "--force-device-scale-factor=1", "--user-data-dir=" + os.path.join(d, "u"),
                    "--window-size=%d,%d" % (w, h), "--screenshot=" + png, "file:///" + f.replace("\\", "/")], check=True, timeout=60)
    for _ in range(40):
        if os.path.exists(png) and os.path.getsize(png) > 200:
            break
        time.sleep(0.5)
    if to:
        im = bpy.data.images.load(png)
        im.scale(*size)
        im.filepath_raw, im.file_format = to, "PNG"
        im.save()
    print("[G60] picture", name, os.path.getsize(png))
    return png


def txt(x, y, s, t, fill="#222", font="Impact", anchor="middle", more=""):
    return '<text x="%s" y="%s" font-size="%s" font-family="%s" fill="%s" text-anchor="%s" %s>%s</text>' % (x, y, s, font, fill, anchor, more, t)


def dial_picture():
    X = lambda t: 70 + 884 * t
    o = '<defs><radialGradient id="g" cx=".5" cy=".5" r=".75"><stop offset="0" stop-color="#ffe9b0"/><stop offset=".6" stop-color="#f3cf86"/><stop offset="1" stop-color="#b9812f"/></radialGradient></defs><rect width="1024" height="512" fill="url(#g)"/>'
    o += '<rect x="22" y="22" width="980" height="468" rx="26" fill="none" stroke="#5a3412" stroke-width="5"/><path d="M44 196 H980 M44 330 H980" stroke="#5a3412" stroke-width="4"/>'
    for i in range(61):
        t, big = i / 60, i % 10 == 0
        o += '<path d="M%.1f 196 V%d" stroke="#4a2a0e" stroke-width="%d"/>' % (X(t), 238 if big else 222 if i % 5 == 0 else 212, 6 if big else 3)
        o += '<path d="M%.1f 330 V%d" stroke="#4a2a0e" stroke-width="3"/>' % (X(t), 306 if i % 5 == 0 else 318)
    for i, f in enumerate((55, 60, 70, 80, 100, 130, 160)):
        o += txt(X(i / 6), 284, 50, f, "#3d220b", "Bahnschrift", more='font-weight="700"')
    for t, y, n in ((0.10, 100, "ANKARA"), (0.36, 164, "İZMİR"), (0.51, 100, "İSTANBUL"), (0.90, 164, "ERZURUM"), (0.10, 392, "ÇUKUROVA"), (0.40, 456, "VARNA"), (0.735, 392, "ADA FM"), (0.91, 456, "POLİS")):
        ada = n == "ADA FM"
        o += txt(X(t), y, 58 if ada else 50, n, "#9c1f12" if ada else "#3d220b", "Bahnschrift", more='font-weight="700"')
    o += txt(X(0.10), 164, 30, "ORTA DALGA", "#7a4a1a", "Bahnschrift") + txt(X(0.90), 100, 30, "kHz × 10", "#7a4a1a", "Bahnschrift")
    n = X(0.742)
    o += '<path d="M%.1f 34 V478" stroke="#000" stroke-opacity=".25" stroke-width="9" transform="translate(7,3)"/><path d="M%.1f 34 V478" stroke="#d4200f" stroke-width="9"/>' % (n, n)
    return photo("dial", 1024, 512, o, "#f3cf86", os.path.join(TEX, "T_PrisonRadio_Dial.png"), (512, 256))


def stencil(name, text, w=1024, h=256):
    """white on black: every letter was sprayed with its own plate, with the bridges a plate needs"""
    r = random.Random(len(text) + ord(text[0]))
    c, o = w / len(text), ""
    for i, ch in enumerate(text):
        if ch == " ":
            continue
        x, y = c * (i + 0.5) + r.uniform(-1.5, 1.5), h - 26 + r.uniform(-3, 3)
        thin = ch in "Iİ"
        g = txt(0, 0, 196, ch, "#fff", "Impact", more='textLength="%d" lengthAdjust="spacingAndGlyphs"' % (30 if thin else 64))
        if ch in "OĞGUŞAP":
            g += '<rect x="-4" y="-172" width="8" height="180" fill="#000"/>'
        elif ch in "KECL":
            g += '<rect x="-40" y="-92" width="80" height="7" fill="#000"/>'
        o += '<g transform="translate(%.1f,%.1f) rotate(%.2f)">%s</g>' % (x, y, r.uniform(-1.2, 1.2), g)
    return photo(name, w, h, o, "#000")


def tally_picture():
    r, o = random.Random(9), ""
    L = lambda x0, y0, x1, y1, w=5: '<path d="M%.0f %.0f L%.0f %.0f" stroke="#fff" stroke-width="%d" stroke-linecap="round"/>' % (x0 + r.uniform(-4, 4), y0 + r.uniform(-5, 5), x1 + r.uniform(-4, 4), y1 + r.uniform(-5, 5), w)
    for row in range(3):
        for g in range(5 if row < 2 else 3):
            x, y = 40 + g * 94, 50 + row * 105
            o += "".join(L(x + k * 17, y, x + k * 17, y + 66) for k in range(4)) + L(x - 12, y + 54, x + 66, y + 10)
    o += L(330, 330, 480, 330) + L(330, 330, 355, 365) + L(480, 330, 450, 365) + L(355, 365, 450, 365) + L(405, 330, 405, 262) + L(405, 262, 460, 318) + L(460, 318, 405, 318)        # a boat
    return photo("tally", 512, 384, o, "#000")


def sign_picture():
    o = '<rect x="14" y="14" width="612" height="452" rx="16" fill="none" stroke="#8e2a20" stroke-width="9"/><rect x="28" y="28" width="584" height="126" fill="#9c2d22"/>'
    o += txt(320, 126, 104, "DİKKAT", "#efe4c6", more='letter-spacing="8"')
    for i, t in enumerate(("HAVA KARARINCA", "BU KAPI KİLİTLENİR")):
        o += txt(320, 240 + 84 * i, 76, t, "#26211c", more='textLength="%d" lengthAdjust="spacingAndGlyphs"' % (470, 540)[i])
    o += '<path d="M60 354 H580" stroke="#8e2a20" stroke-width="5"/>' + txt(320, 424, 50, "CEZAEVİ MÜDÜRLÜĞÜ", "#8e2a20", "Bahnschrift", more='font-weight="700" textLength="470" lengthAdjust="spacingAndGlyphs"')
    return photo("sign", 640, 480, o, "#e0d6b8")


def face_picture():
    """prints on the cream front of the radio, black on white; 120 x 160 mm would be 1200 x 1600, so 10 px a millimetre"""
    o = ""
    for x, t in ((255, "SES"), (775, "İSTASYON")):
        for k in range(11):
            q = math.radians(-135 + 27 * k)
            o += '<path d="M%.1f %.1f L%.1f %.1f" stroke="#000" stroke-width="9"/>' % (x + 200 * math.sin(q), 250 - 200 * math.cos(q), x + 226 * math.sin(q), 250 - 226 * math.cos(q))
        o += txt(x, 506, 62, t, "#000", "Bahnschrift", more='font-weight="700"')
    return photo("face", 1024, 560, o, "#fff")


# -- helpers --------------------------------------------------------------------------------------------------------
def picture_node(l, path, y0, y1, z0, z1, colour=False, flip=False):
    """a picture laid flat on the wall by position: y0..y1 -> 0..1 to the right as seen from +X"""
    _, y, z = l.xyz(l.pos)
    u, v = l.ramp(y, y1 if flip else y0, y0 if flip else y1), l.ramp(z, z0, z1)
    im = bpy.data.images.load(path)
    im.colorspace_settings.name = "sRGB" if colour else "Non-Color"
    c = l.node("ShaderNodeCombineXYZ", {0: u, 1: v}).outputs[0]
    t = l.node("ShaderNodeTexImage", {"Vector": c}, image=im, extension="EXTEND").outputs[0]
    box = l.m_("MULTIPLY", l.m_("MULTIPLY", l.m_("GREATER_THAN", y, y0), l.m_("LESS_THAN", y, y1)), l.m_("MULTIPLY", l.m_("GREATER_THAN", z, z0), l.m_("LESS_THAN", z, z1)))
    return t, box


def facing(l, sign):
    n = l.xyz(l.node("ShaderNodeNewGeometry").outputs["Normal"])[0]
    return l.m_("GREATER_THAN", l.m_("MULTIPLY", n, sign), 0.6)


def to_n(n):
    return Vector((0, 0, 1)).rotation_difference(Vector(n)).to_matrix().to_4x4()


def rivet(a, loc, n, r, mat, segs=6, flat=0.62):
    a.lathe([(0.0, r * flat), (r * 0.62, r * flat * 0.78), (r, 0.0)] if r > 0.0082 or r < 0.004 else [(0.0, r * flat), (r, 0.0)], loc, mat, rot=to_n(n), segs=segs)


def screw(a, loc, n, r, mat, turn=0.6):
    q = to_n(n)
    a.lathe([(0.0, r * 0.45), (r * 0.8, r * 0.38), (r, 0.0)], loc, mat, rot=q, segs=10)
    a.box((r * 1.5, r * 0.26, r * 0.12), Vector(loc) + Vector(n) * r * 0.42, "slot_dark", rot=q @ Matrix.Rotation(turn, 4, "Z"), bevel=0.0)


def plate(a, pts, x0, x1, mat, bevel=0.002):
    """a flat piece cut out of sheet: outline (y, z), from x0 to x1"""
    t = bmesh.new()
    A, B = [t.verts.new((x0, y, z)) for y, z in pts], [t.verts.new((x1, y, z)) for y, z in pts]
    t.faces.new(A), t.faces.new(B)
    n = len(pts)
    for k in range(n):
        t.faces.new((A[k], A[(k + 1) % n], B[(k + 1) % n], B[k]))
    if bevel:
        bmesh.ops.recalc_face_normals(t, faces=t.faces)
        f = max(t.faces, key=lambda f: f.calc_center_median().x if x1 > x0 else -f.calc_center_median().x)
        bmesh.ops.bevel(t, geom=list(f.edges), offset=bevel, segments=1, affect="EDGES", profile=0.5, clamp_overlap=True)
    a.add(t, mat)


def yz(loop, x):
    return [(x, p[0], p[1]) for p in loop]


# -- the radio ------------------------------------------------------------------------------------------------------
FACE_X = 0.0455                                                       # the cream front lies a little inside the case
CZ_, HY, HZ, RR = 0.0885, 0.1335, 0.0790, 0.030
DIAL = (0.0655, 0.1165, 0.0940, 0.0470)                                # y, z of its middle, width, height
SPK = (-0.0585, 0.0885, 0.0555, 0.0590)                                # y, z, half sizes


def lay_cloth():
    l = Layer("radio_cloth")
    _, y, z = l.xyz(l.pos)
    sy = l.m_("ADD", l.m_("MULTIPLY", l.m_("SINE", l.m_("MULTIPLY", y, 2 * PI / 0.0032)), 0.5), 0.5)
    sz = l.m_("ADD", l.m_("MULTIPLY", l.m_("SINE", l.m_("MULTIPLY", z, 2 * PI / 0.0032)), 0.5), 0.5)
    w = l.m_("MULTIPLY", sy, sz)
    l.paint(l.ramp(w, 0.35, 0.75), "#D2B476", 0.85)
    l.paint(l.ramp(w, 0.12, 0.0), "#3A2814", 0.65)
    stripe = l.m_("LESS_THAN", l.m_("ABSOLUTE", l.m_("SUBTRACT", l.m_("FRACT", l.m_("DIVIDE", l.m_("ADD", y, 1.0), 0.016)), 0.5)), 0.10)
    l.paint(stripe, "#7C2E22", 0.55)


def lay_face():
    l = Layer("radio_cream")
    t, box = picture_node(l, face_picture(), DIAL[0] - 0.0512, DIAL[0] + 0.0512, 0.0270, 0.0830)
    ink = l.m_("MULTIPLY", l.m_("MULTIPLY", l.m_("SUBTRACT", 1.0, t), box), facing(l, 1))
    l.paint(ink, "#4A2C18", 0.9)


def lay_case():
    """years of being carried: the paint has gone at the rims, under it the primer and the wood"""
    l = Layer("radio_teal")
    x, _, z = l.xyz(l.pos)
    rim = l.m_("MAXIMUM", l.m_("MAXIMUM", l.ramp(x, 0.038, 0.052), l.ramp(x, -0.040, -0.050)), l.m_("MAXIMUM", l.ramp(z, 0.026, 0.0100), l.m_("MULTIPLY", l.ramp(z, 0.150, 0.168), 0.35)))
    c = l.m_("ADD", l.noise(52.0, 9.0, 0.72), l.m_("MULTIPLY", rim, 0.135))
    l.paint(l.ramp(c, 0.640, 0.648), "#CDBF98", 0.9)
    l.paint(l.ramp(c, 0.662, 0.672), "#7E5530", 0.95)
    l.level("Roughness", l.ramp(c, 0.640, 0.648), 0.8)
    s = l.node("ShaderNodeVectorMath", {0: l.pos, 1: (60.0, 7.0, 260.0)}, operation="MULTIPLY").outputs[0]
    l.paint(l.m_("MULTIPLY", l.ramp(l.noise(1.0, 3.0, 0.6, v=s), 0.68, 0.71), 0.7), "#A9CFC6", 0.7)      # scratches


def lay_patch():
    l = Layer("tin_patch")
    s = l.node("ShaderNodeVectorMath", {0: l.pos, 1: (30.0, 220.0, 220.0)}, operation="MULTIPLY").outputs[0]
    l.paint(l.ramp(l.noise(1.0, 4.0, 0.6, v=s), 0.50, 0.70), "#6E7475", 0.55)
    l.paint(l.ramp(l.noise(70.0, 9.0, 0.72), 0.58, 0.66), "#8A4E2A", 0.85)


pr.LAYERS.update(radio_cloth=lay_cloth, radio_cream=lay_face, radio_teal=lay_case, tin_patch=lay_patch)


def add_slot(ob, bm_, name, uvf, mat):
    """joins a bmesh with a material slot and UVs of its own to a finished prop"""
    bmesh.ops.recalc_face_normals(bm_, faces=bm_.faces)
    uv = bm_.loops.layers.uv.new(ob.data.uv_layers[0].name)
    for f in bm_.faces:
        for l in f.loops:
            l[uv].uv = uvf(l.vert.co)
    me = bpy.data.meshes.new(name)
    bm_.to_mesh(me)
    bm_.free()
    me.materials.append(mat)
    o = bpy.data.objects.new(name, me)
    bpy.context.scene.collection.objects.link(o)
    bpy.ops.object.select_all(action="DESELECT")
    o.select_set(True)
    ob.select_set(True)
    bpy.context.view_layer.objects.active = ob
    bpy.ops.object.join()


def radio():
    a = Prop("SM_PrisonRadio", seed=60)
    T_, B, C = "radio_teal", "brass_radio", "chrome_radio"
    R = lambda g, x, n=7: yz(rrect(0, CZ_, HY - g, HZ - g, max(0.004, RR - g), 0, n), x)
    # case: back edge, side, rounded front edge, lip, back down to the front panel
    a.loft([R(0.0045, -0.0500), R(0.0012, -0.0488), R(0.0, -0.0455), R(0.0, 0.0440), R(0.0010, 0.0490), R(0.0040, 0.0520), R(0.0075, 0.0528), R(0.0098, 0.0515), R(0.0106, FACE_X - 0.001)], T_, cap0=False, cap1=False)
    a.density = 1.25
    a.loft([R(0.0095, FACE_X - 0.0008), R(0.0095, FACE_X)], "radio_cream", smooth=False)
    a.density = 1.0
    a.tube(R(0.0118, FACE_X + 0.0012, 5), 0.0016, B, segs=6, closed=True)                      # brass bead round the front
    # speaker: cloth, brass frame, bars
    sy, sz, sh, sv = SPK
    t, G = bmesh.new(), []
    for i in range(9):
        row = []
        for j in range(9):
            u, v = i / 4 - 1, j / 4 - 1
            bulge = 0.0022 * (1 - u * u) * (1 - v * v) - 0.0016 * math.exp(-((u + 0.35) ** 2 + (v + 0.3) ** 2) * 14)      # somebody poked it
            row.append(t.verts.new((FACE_X + 0.0012 + bulge, sy + u * (sh - 0.002), sz + v * (sv - 0.002))))
        G.append(row)
    for i in range(8):
        for j in range(8):
            t.faces.new((G[i][j], G[i + 1][j], G[i + 1][j + 1], G[i][j + 1])).smooth = True
    for f in t.faces:
        f.normal_update()
    a.density = 1.5
    a.add(t, "radio_cloth")
    a.density = 1.0
    S = lambda g, x: yz(rrect(sy, sz, sh + g, sv + g, 0.012, 0, 4), x)
    a.loft([S(0.0030, FACE_X - 0.0005), S(0.0030, FACE_X + 0.0030), S(0.0018, FACE_X + 0.0046), S(-0.0008, FACE_X + 0.0046), S(-0.0022, FACE_X + 0.0030), S(-0.0022, FACE_X)], B, cap0=False, cap1=False)
    for k in range(6):
        z = sz - sv + 0.0155 + k * (2 * sv - 0.031) / 5
        bend = 0.0032 if k == 2 else 0.0                                                       # one bar was bent and pushed back
        pts = [(FACE_X + 0.0046, sy + q * (sh - 0.001), z - bend * math.exp(-((q + 0.3) * 3.2) ** 2)) for q in (-1, -0.65, -0.3, 0.05, 0.4, 1)]
        t, rings = bmesh.new(), []
        for x, y, zz in pts:
            rings.append([t.verts.new((x + dx, y, zz + dz)) for dx, dz in ((-0.0014, -0.0030), (0.0010, -0.0030), (0.0022, -0.0012), (0.0022, 0.0012), (0.0010, 0.0030), (-0.0014, 0.0030))])
        for A, D in zip(rings, rings[1:]):
            for q in range(6):
                t.faces.new((A[q], A[(q + 1) % 6], D[(q + 1) % 6], D[q]))
        t.faces.new(rings[0]), t.faces.new(rings[-1])
        a.add(t, C)
    a.box((0.0030, 0.0075, 2 * sv - 0.004), (FACE_X + 0.0054, sy, sz), B, bevel=0.0012)         # upright in the middle, with the maker's star
    a.lathe([(0.0, 0.0028), (0.0055, 0.0024), (0.0075, 0.0012), (0.0080, 0.0)], (FACE_X + 0.0066, sy, sz), B, rot=to_n((1, 0, 0)), segs=14)
    star = [(sy + r * math.sin(q * PI / 5), sz + r * math.cos(q * PI / 5)) for q, r in ((k, 0.0052 if k % 2 == 0 else 0.0022) for k in range(10))]
    plate(a, star, FACE_X + 0.0088, FACE_X + 0.0101, "jewel", bevel=0.0)
    # dial: brass frame with a step (the glowing scale is added after the bake)
    dy, dz, dw, dh = DIAL
    D = lambda g, x: yz(rrect(dy, dz, dw / 2 + g, dh / 2 + g, 0.005, 0, 3), x)
    a.loft([D(0.0052, FACE_X - 0.0005), D(0.0052, FACE_X + 0.0032), D(0.0040, FACE_X + 0.0048), D(0.0014, FACE_X + 0.0048), D(-0.0010, FACE_X + 0.0022), D(-0.0010, FACE_X)], B, cap0=False, cap1=False)
    for s in (-1, 1):
        for q in (-1, 1):
            rivet(a, (FACE_X + 0.0046, dy + s * (dw / 2 + 0.0012), dz + q * (dh / 2 + 0.0012)), (1, 0, 0), 0.0017, C, segs=6)
    # knobs
    for s, turn in ((-1, 0.7), (1, -0.5)):
        y, z, seg = dy + s * 0.026, 0.0580, 30
        a.lathe([(0.0205, 0.0), (0.0205, 0.0010), (0.0180, 0.0018), (0.0150, 0.0020)], (FACE_X, y, z), B, rot=to_n((1, 0, 0)), segs=20)
        t, rings = bmesh.new(), []
        for x, r, rib in ((0.0012, 0.0162, 1), (0.0028, 0.0166, 1), (0.0125, 0.0152, 1), (0.0150, 0.0142, 1), (0.0162, 0.0122, 0), (0.0162, 0.0104, 0), (0.0152, 0.0092, 0)):
            rings.append([t.verts.new((FACE_X + x, y + (r - (0.0011 * rib if k % 2 else 0)) * math.cos(2 * PI * k / seg), z + (r - (0.0011 * rib if k % 2 else 0)) * math.sin(2 * PI * k / seg))) for k in range(seg)])
        for i, (A, E) in enumerate(zip(rings, rings[1:])):
            for k in range(seg):
                t.faces.new((A[k], A[(k + 1) % seg], E[(k + 1) % seg], E[k])).smooth = i >= 3
        t.faces.new(rings[-1])
        a.add(t, "ivory")
        a.lathe([(0.0, 0.0012), (0.0060, 0.0009), (0.0082, 0.0)], (FACE_X + 0.0152, y, z), B, rot=to_n((1, 0, 0)), segs=14)
        a.box((0.0012, 0.0020, 0.0085), (FACE_X + 0.0157, y + 0.0118 * math.sin(turn), z + 0.0118 * math.cos(turn)), "jewel", rot=(-turn, 0, 0), bevel=0.0)
    a.lathe([(0.0042, 0.0), (0.0042, 0.0016), (0.0030, 0.0024)], (FACE_X, dy, 0.0760), B, rot=to_n((1, 0, 0)), segs=12)           # pilot lamp
    a.lathe([(0.0, 0.0036), (0.0018, 0.0031), (0.0031, 0.0014)], (FACE_X, dy, 0.0760), "jewel", rot=to_n((1, 0, 0)), segs=10)
    # feet
    for x in (-0.034, 0.034):
        for y in (-0.100, 0.100):
            a.lathe([(0.0, 0.0), (0.0085, 0.0), (0.0098, 0.0020), (0.0092, 0.0098)], (x, y, 0), "rubber", segs=12)
    # handle: two brackets with a pin, bent ears, leather grip
    top = CZ_ + HZ
    for s in (-1, 1):
        y = s * 0.0790
        a.loft([rrect(0.002, y, 0.0100, 0.0130, 0.004, top - 0.002, 3), rrect(0.002, y, 0.0100, 0.0130, 0.004, top + 0.0012, 3), rrect(0.002, y, 0.0090, 0.0120, 0.0035, top + 0.0022, 3)], B)
        for q in (-1, 1):
            a.box((0.0028, 0.0110, 0.0145), (0.002 + q * 0.0056, y, top + 0.0085), B, bevel=0.0010)
            screw(a, (0.002, y + q * 0.0086, top + 0.0022), (0, 0, 1), 0.0026, C, turn=0.5 + q)
        a.cyl(0.0024, 0.0178, (0.002, y, top + 0.0110), C, rot=(0, PI / 2, 0), segs=10)
        a.box((0.0070, 0.0064, 0.0068), (0.002, y, top + 0.0108), C, bevel=0.0015)
    arc = lambda q: (0.002 + 0.004 * math.sin(q), -0.0790 * math.cos(q), top + 0.0110 + 0.0300 * math.sin(q) ** 0.55 if 0 < q < PI else top + 0.0110)
    pts = [arc(PI * k / 16) for k in range(17)]
    a.tube(pts, 0.0026, C, segs=8)
    a.tube(pts[3:14], 0.0058, "leather_black", segs=10)
    for k in (3, 13):
        d = (Vector(pts[k + 1]) - Vector(pts[k - 1])).normalized()
        a.lathe([(0.0030, -0.0030), (0.0068, -0.0025), (0.0068, 0.0025), (0.0030, 0.0030)], pts[k], B, rot=to_n(d), segs=12)
    # aerial: foot, joint, four thinner and thinner tubes, a joint that was mended with tape
    p0, d = Vector((-0.0330, 0.1010, top - 0.002)), Vector((0.02, 0.30, 1.0)).normalized()
    a.lathe([(0.0098, 0.0), (0.0098, 0.0040), (0.0076, 0.0062), (0.0060, 0.0090), (0.0, 0.0100)], p0, C, segs=14)
    a.sphere(0.0058, p0 + Vector((0, 0, 0.0115)), C, u=12, v=8)
    p, q = p0 + Vector((0, 0, 0.0115)), to_n(d)
    run = 0.004
    for r, ln in ((0.0042, 0.082), (0.0032, 0.070), (0.0023, 0.064), (0.0015, 0.052)):
        a.lathe([(0.0, 0.0), (r, 0.0), (r, ln - 0.004), (r * 1.18, ln - 0.0035), (r * 1.18, ln - 0.0005), (0.0, ln)], p + d * run, C, rot=q, segs=10)
        run += ln - 0.001
    a.sphere(0.0036, p + d * (run + 0.002), C, u=10, v=8)
    for k, (o, r) in enumerate(((0.079, 0.0056), (0.0835, 0.0060), (0.088, 0.0053))):
        a.cyl(r, 0.0062, p + d * o, "tape", rot=q @ Matrix.Rotation(0.12 * (-1) ** k, 4, "X"), segs=10)
    # repair: a tin plate bent over the corner that broke off
    prof = rrect(0, CZ_, HY + 0.0011, HZ + 0.0011, RR, 0, 8)
    c = [Vector((0, x, y)) for x, y, _ in prof[9:18]]                                         # the corner at the left of the front, from the top down the side
    ends = [c[0] + Vector((0, 0.0110, 0))] + c + [c[-1] - Vector((0, 0, 0.024))]
    t, rows = bmesh.new(), []
    for k, pt in enumerate(ends):
        out = Vector((0, pt.y + (HY - RR), pt.z - (CZ_ + HZ - RR)))
        out = Vector((0, 0, 1)) if k == 0 else Vector((0, -1, 0)) if k == len(ends) - 1 else out.normalized()
        skew = 0.0025 * (k / 10 - 0.5)
        rows.append([t.verts.new(pt + out * h + Vector((x + skew, 0, 0))) for x, h in ((-0.0150, -0.0012), (-0.0150, 0.0002), (-0.0140, 0.0008), (0.0290, 0.0008), (0.0300, 0.0002), (0.0300, -0.0012))])
    for A, E in zip(rows, rows[1:]):
        for k in range(5):
            t.faces.new((A[k], A[k + 1], E[k + 1], E[k])).smooth = k == 2
    t.faces.new(rows[0]), t.faces.new(rows[-1])
    a.add(t, "tin_patch")
    for x in (-0.010, 0.0075, 0.025):
        rivet(a, (x, c[0].y + 0.0055, top + 0.0017), (0, 0, 1), 0.0025, C)
        rivet(a, (x, -HY - 0.0017, c[-1].z - 0.0180), (0, -1, 0), 0.0025, C)
    # back: board with slots, screws, battery lid
    a.density = 0.7
    a.loft([R(0.0065, -0.0480), R(0.0065, -0.0505), R(0.0075, -0.0512)], "hardboard", smooth=False, cap0=False)
    for r, z in enumerate((0.1475, 0.1385, 0.1295, 0.1205)):
        for k in range(3):
            y = -0.062 + k * 0.062
            a.box((0.0010, 0.046 if r % 2 == 0 else 0.040, 0.0042), (-0.0512, y, z), "slot_dark", bevel=0.0)
    a.box((0.0022, 0.120, 0.048), (-0.0520, 0.030, 0.0640), "hardboard", bevel=0.0010)
    a.box((0.0022, 0.022, 0.0075), (-0.0532, 0.030, 0.0880), B, bevel=0.0008)
    a.box((0.0014, 0.058, 0.026), (-0.0516, -0.072, 0.0640), "tin_patch", bevel=0.0006)         # type plate
    for k in range(4):
        a.box((0.0006, 0.046 - 0.010 * (k % 2), 0.0016), (-0.0524, -0.072 + 0.004 * (k % 2), 0.0715 - k * 0.005), "slot_dark", bevel=0.0)
    for y in (-0.1120, 0.1120):
        for z in (0.0270, 0.1500):
            screw(a, (-0.0512, y, z), (-1, 0, 0), 0.0036, B, turn=y * 9 + z * 20)
    a.density = 1.0
    ob = a.finish(tex=1024, boxes=())
    # the scale: domed a little, like the glass over it
    t, G = bmesh.new(), []
    for i in range(9):
        G.append([t.verts.new((FACE_X + 0.0012 + 0.0016 * (1 - (i / 4 - 1) ** 2) * (1 - (j / 2 - 1) ** 2), dy + dw * (i / 8 - 0.5), dz + dh * (j / 4 - 0.5))) for j in range(5)])
    for i in range(8):
        for j in range(4):
            t.faces.new((G[i][j], G[i + 1][j], G[i + 1][j + 1], G[i][j + 1])).smooth = True
    dial_picture()
    m = bpy.data.materials.new("Dial")
    m.use_nodes = True
    bs = next(x for x in m.node_tree.nodes if x.type == "BSDF_PRINCIPLED")
    tx = m.node_tree.nodes.new("ShaderNodeTexImage")
    tx.image = bpy.data.images.load(os.path.join(TEX, "T_PrisonRadio_Dial.png"))
    for s in ("Base Color", "Emission Color"):
        m.node_tree.links.new(tx.outputs[0], bs.inputs[s])
    bs.inputs["Emission Strength"].default_value, bs.inputs["Roughness"].default_value = 0.25, 0.12
    add_slot(ob, t, "Dial", lambda c: ((c.y - dy) / dw + 0.5, (c.z - dz) / dh + 0.5), m)
    if (ob.data.polygons[-1].normal.x < 0):
        raise SystemExit("dial looks backwards")
    export(ob, "SM_PrisonRadio", boxes=[((0.0, 0, 0.0850), (0.105, 0.267, 0.170))])
    print("[G60] radio slots", [m.name for m in ob.data.materials], "x %.4f..%.4f y %.4f..%.4f z %.4f..%.4f" % tuple(f(v.co[i] for v in ob.data.vertices) for i in range(3) for f in (min, max)))
    b, bs = ((-0.05, -0.13, 0.0), (0.06, 0.13, 0.20)), ((0, 0, 0), (0.06, 0.06, 0.06))
    for n, d, tg, ln in (("radio_whole", (1.0, -0.5, 0.3), (0, 0.02, 0.21), 90), ("radio_front", (1.0, -0.12, 0.18), None, 45), ("radio_34", (1.0, -0.75, 0.55), None, 45), ("radio_right", (1.0, 0.9, 0.35), (0, 0.02, 0.15), 38),
                         ("radio_back", (-1.0, 0.45, 0.4), None, 45), ("radio_close", (1.0, 0.25, 0.25), (0.05, 0.065, 0.085), 100), ("radio_patch", (0.7, -1.0, 0.9), (0.0, -0.10, 0.13), 120)):
        kit.shoot(n, bs if ln in (100, 120) else b, d, target=tg, lens=ln)


# -- the main door --------------------------------------------------------------------------------------------------
BAKE = 2.15                                                            # the leaves lie this far from the middle while they are baked
D0, D1 = -0.004, 1.145                                                 # from the hinge axis to the free edge
Z0, Z1 = 0.045, 2.620
XF, XB = -0.026, -0.078                                                # outer face (just behind the hinge eyes), inner face
HINGES = (0.45, 1.35, 2.25)
HOLE = (0.550, 0.850, 1.545, 1.695)                                    # look-out: from the hinge, z
SEAM, BOLT_Z, GRIP = 1.160, 0.800, 1.020


def lay_door(name, out):
    l = Layer(name)
    _, y, z = l.xyz(l.pos)
    if out:
        for s, f in ((1, lambda: stencil("sten_l", "GECE KİLİTLİ")), (-1, lambda: stencil("sten_r", "KOĞUŞ KAPISI"))):
            m = s * BAKE - s * 0.570
            t, box = picture_node(l, f(), m - 0.50, m + 0.50, 1.855, 2.105)
            worn = l.ramp(l.noise(24.0, 8.0, 0.75), 0.36, 0.46)
            l.paint(l.m_("MULTIPLY", l.m_("MULTIPLY", t, box), l.m_("MULTIPLY", worn, facing(l, 1))), "#E3DCC4", 0.88)
        # hands and keys took the paint off round the handles
        dy = l.m_("SUBTRACT", l.m_("ABSOLUTE", y), BAKE - GRIP)
        dz = l.m_("MULTIPLY", l.m_("SUBTRACT", z, 1.14), 0.62)
        r = l.m_("SQRT", l.m_("ADD", l.m_("MULTIPLY", dy, dy), l.m_("MULTIPLY", dz, dz)))
        bare = l.ramp(l.m_("ADD", l.m_("MULTIPLY", r, 1.5), l.noise(17.0, 8.0, 0.7)), 0.60, 0.55)
        l.paint(bare, "#8A8C8A", 0.85)
        l.level("Metallic", bare, 0.6)
        l.level("Roughness", bare, 0.38)
    else:
        m = -BAKE + 0.40
        t, box = picture_node(l, tally_picture(), m - 0.17, m + 0.17, 0.93, 1.125, flip=True)
        l.paint(l.m_("MULTIPLY", l.m_("MULTIPLY", t, box), facing(l, -1)), "#C9CDCB", 0.9)
    foot_rust(l, z)


def foot_rust(l, z):
    """rain and sea air eat a steel door from below"""
    n = l.noise(8.0, 9.0, 0.7)
    high = l.m_("MULTIPLY", l.ramp(l.noise(2.6, 2.0, 0.5), 0.35, 0.68), 0.30)                  # here it climbed higher than there
    low = l.ramp(l.m_("ADD", l.m_("ADD", l.ramp(z, 0.70, 0.0), high), l.m_("MULTIPLY", n, 1.35)), 1.53, 1.60)
    halo = l.ramp(l.m_("ADD", l.m_("ADD", l.ramp(z, 0.70, 0.0), high), l.m_("MULTIPLY", n, 1.35)), 1.36, 1.54)
    l.paint(halo, "#6A5546", 0.55)
    tone = l.node("ShaderNodeMix", data_type="RGBA")
    c = [i for i in tone.inputs if i.type == "RGBA"]
    l.nt.links.new(l.ramp(l.noise(21.0, 9.0, 0.74), 0.44, 0.72), tone.inputs[0])
    c[0].default_value, c[1].default_value = kit.lin("#43271A"), kit.lin("#8E5230")
    l.paint(low, next(o for o in tone.outputs if o.type == "RGBA"), 0.93)
    l.level("Metallic", low, 0.0)
    l.level("Roughness", low, 0.88)


def lay_plain(name):
    l = Layer(name)
    foot_rust(l, l.xyz(l.pos)[2])


SIGN = (-BAKE + 0.365, 0.830, 0.420, 0.315)                             # y, z of its middle, width, height


def lay_sign():
    l = Layer("sign_tin")
    y, z, w, h = SIGN
    t, box = picture_node(l, sign_picture(), y - w / 2, y + w / 2, z - h / 2, z + h / 2, colour=True)
    keep = l.m_("SUBTRACT", 1.0, l.ramp(l.noise(19.0, 9.0, 0.74), 0.625, 0.645), True)
    l.paint(l.m_("MULTIPLY", l.m_("MULTIPLY", box, facing(l, 1)), keep), t, 0.93)


pr.LAYERS.update(door_paint=lambda: lay_door("door_paint", True), door_back=lambda: lay_door("door_back", False), door_frame=lambda: lay_plain("door_frame"),
                 door_rivet=lambda: lay_plain("door_rivet"), sign_tin=lay_sign)


def leaf(a, s):
    """s = +1: the left leaf (hinge at +y), -1: the right one, with the bolt and the sign. d: metres from the hinge axis."""
    Y = lambda d: s * BAKE - s * d
    P, F, RV, I = "door_paint", "door_frame", "door_rivet", "door_back"
    rng = random.Random(60 + s)
    mid = (D0 + D1) / 2

    def bx(d0, d1, z0, z1, x0, x1, mat, bevel=0.0015, rot=(0, 0, 0)):
        a.box((abs(x1 - x0), abs(d1 - d0), abs(z1 - z0)), ((x0 + x1) / 2, Y((d0 + d1) / 2), (z0 + z1) / 2), mat, rot=rot, bevel=bevel)

    # the sheet, with the look-out cut in it; feet and shoulders have dented it
    dents = [(0.62, 0.62, 0.16, 0.010), (0.90, 0.33, 0.11, 0.008), (0.25, 1.05, 0.13, 0.007)] if s > 0 else [(0.80, 0.52, 0.13, 0.009), (0.30, 0.60, 0.15, 0.007), (0.93, 1.45, 0.10, 0.006)]
    h0, h1, hz0, hz1 = HOLE
    ds = sorted({D0, D1, h0, h1, *(D0 + (h0 - D0) * k / 4 for k in range(1, 4)), (h0 + h1) / 2, *(h1 + (D1 - h1) * k / 3 for k in range(1, 3))})
    zs = sorted({Z0, Z1, hz0, hz1, *(Z0 + (hz0 - Z0) * k / 11 for k in range(1, 11)), *(hz1 + (Z1 - hz1) * k / 5 for k in range(1, 5))})
    for x, mat, off in ((XF, P, 0.0), (XF - 0.006, I, 0.0)):
        t, g = bmesh.new(), {}
        for i, d in enumerate(ds):
            for j, z in enumerate(zs):
                e = min(1.0, min(d - D0, D1 - d, z - Z0, Z1 - z) / 0.10)
                dx = sum(dp * math.exp(-((d - dd) ** 2 + (z - dz) ** 2) / (r * r * 0.5)) for dd, dz, r, dp in dents) + 0.0012 * (noise.noise(Vector((d * 5, z * 5, s * 7))) + 0.6)
                g[i, j] = t.verts.new((x - dx * max(0.0, e), Y(d), z))
        for i in range(len(ds) - 1):
            for j in range(len(zs) - 1):
                if h0 - 1e-6 <= ds[i] < h1 - 1e-6 and hz0 - 1e-6 <= zs[j] < hz1 - 1e-6:
                    continue
                f = t.faces.new((g[i, j], g[i + 1, j], g[i + 1, j + 1], g[i, j + 1]))
                f.smooth = True
        want = 1 if mat == P else -1
        a.density = 1.0 if mat == P else 0.72
        turned(a, t, mat, want)
    a.density = 0.72
    # angle-iron frame behind it: the leg along the edge, the flange on the sheet
    lg, xi = 0.006, XF - 0.006
    bx(D0, D0 + lg, Z0, Z1, XB, XF - 0.001, F, 0.0)
    bx(D1 - lg, D1, Z0, Z1, XB, XF - 0.001, F, 0.0)
    bx(D0 + lg, D1 - lg, Z0, Z0 + lg, XB, XF - 0.001, F, 0.0)
    bx(D0 + lg, D1 - lg, Z1 - lg, Z1, XB, XF - 0.001, F, 0.0)
    fl = 0.052
    bx(D0 + lg, D0 + fl, Z0 + lg, Z1 - lg, xi - 0.006, xi, F, 0.0)
    bx(D1 - fl, D1 - lg, Z0 + lg, Z1 - lg, xi - 0.006, xi, F, 0.0)
    bx(D0 + fl, D1 - fl, Z0 + lg, Z0 + fl, xi - 0.006, xi, F, 0.0)
    bx(D0 + fl, D1 - fl, Z1 - fl, Z1 - lg, xi - 0.006, xi, F, 0.0)
    rails = (SEAM, 1.475, 1.765)
    for z in rails:                                                                          # cross rails: T-iron
        bx(D0 + lg, D1 - lg, z - 0.026, z + 0.026, xi - 0.0065, xi, F, 0.0)
        bx(D0 + lg, D1 - lg, z - 0.003, z + 0.003, XB + 0.004, xi - 0.006, F, 0.0)
    for z0, z1, both in ((Z0 + fl, SEAM - 0.026, True), (1.791, Z1 - fl, False)):            # braces
        for k, (da, db) in enumerate(((D0 + fl, D1 - fl), (D1 - fl, D0 + fl))[:2 if both else 1]):
            A, B = Vector((0, Y(da), z0)), Vector((0, Y(db), z1))
            v = B - A
            ang = math.atan2(v.z, v.y)
            ln = v.length - 0.045
            c = (A + B) / 2
            x = xi - 0.0065 - 0.0065 * k
            a.box((0.0065, ln, 0.046), (x - 0.003, c.y, c.z), F, rot=(ang, 0, 0), bevel=0.0)
            if not both:
                a.box((XF - XB - 0.026, ln, 0.0055), (x - 0.006 - (XF - XB - 0.026) / 2, c.y, c.z), F, rot=(ang, 0, 0), bevel=0.0)
            for e in (A + v.normalized() * 0.055, B - v.normalized() * 0.055):
                rivet(a, (x - 0.006, e.y, e.z), (-1, 0, 0), 0.0085, RV)
        if both:
            a.lathe([(0.0, 0.004), (0.058, 0.004), (0.060, 0.0)], (xi - 0.0185, Y((D0 + D1) / 2), (z0 + z1) / 2), F, rot=to_n((-1, 0, 0)), segs=16)
            for q in range(4):
                an = q * PI / 2 + 0.79
                rivet(a, (xi - 0.0225, Y((D0 + D1) / 2) + 0.038 * math.cos(an), (z0 + z1) / 2 + 0.038 * math.sin(an)), (-1, 0, 0), 0.0070, RV, segs=6)
    for d, z in ((D0 + 0.055, Z0 + 0.055), (D1 - 0.055, Z0 + 0.055), (D0 + 0.055, Z1 - 0.055), (D1 - 0.055, Z1 - 0.055)):       # corner plates
        qd, qz = (1 if d < mid else -1), (1 if z < 1.3 else -1)
        plate(a, [(Y(d - qd * 0.040), z - qz * 0.040), (Y(d + qd * 0.105), z - qz * 0.040), (Y(d + qd * 0.105), z - qz * 0.005), (Y(d - qd * 0.005), z + qz * 0.105), (Y(d - qd * 0.040), z + qz * 0.105)], xi - 0.006, xi - 0.0125, F, bevel=0.0)
        for u, w in ((0.0, 0.0), (0.075, -0.018), (-0.018, 0.075)):
            rivet(a, (xi - 0.0125, Y(d + qd * u), z + qz * w), (-1, 0, 0), 0.0070, RV, segs=6)
    a.density = 1.0

    # rivets that hold the sheet to the frame, outside; smaller heads inside
    def row(p, q, n, rr=0.0088, inner=True):
        for k in range(n):
            t = k / (n - 1)
            d, z = p[0] + (q[0] - p[0]) * t, p[1] + (q[1] - p[1]) * t
            rivet(a, (XF - 0.0004, Y(d), z), (1, 0, 0), rr, RV)
            if inner and k % 2 == 0:
                rivet(a, (xi - 0.006, Y(d), z), (-1, 0, 0), 0.0065, RV, segs=5)
    row((D0 + 0.030, Z1 - 0.030), (D1 - (0.052 if s > 0 else 0.080), Z1 - 0.030), 10)
    row((D0 + 0.030, 0.375), (D0 + 0.030, Z1 - 0.140), 17)
    row((D1 - (0.052 if s > 0 else 0.080), 0.375), (D1 - (0.052 if s > 0 else 0.080), Z1 - 0.140), 17)
    # lapping strip over the joint of the two sheets
    bx(D0 + 0.004, D1 - (0.038 if s > 0 else 0.062), SEAM - 0.034, SEAM + 0.034, XF, XF + 0.005, P, 0.0018)
    for k in range(11):
        for q in (-0.019, 0.019):
            d = 0.075 + k * 0.095
            if abs(d - GRIP) > 0.035:
                rivet(a, (XF + 0.0048, Y(d), SEAM + q), (1, 0, 0), 0.0070, RV, segs=6)
    # kick plate
    bx(D0 + 0.008, D1 - (0.038 if s > 0 else 0.062), Z0 + 0.006, 0.320, XF, XF + 0.006, F, 0.0025)
    for k in range(9):
        for z in (Z0 + 0.034, 0.292):
            rivet(a, (XF + 0.0058, Y(0.050 + k * 0.985 / 8), z), (1, 0, 0), 0.0085, RV, segs=6)

    # hinges: the fixed eye of the building stays free between the two knuckles
    for z in HINGES:
        out = [(0.004, 0.112), (0.070, 0.112), (0.130, 0.040), (0.700, 0.029), (0.735, 0.044), (0.770, 0.040), (0.815, 0.0), (0.770, -0.040), (0.735, -0.044), (0.700, -0.029), (0.130, -0.040), (0.070, -0.112), (0.004, -0.112),
               (0.004, -0.066), (0.034, -0.066), (0.034, 0.066), (0.004, 0.066)]
        plate(a, [(Y(d), z + w) for d, w in out], XF - 0.001, XF + 0.0085, F, bevel=0.0022)
        for q in (-1, 1):
            zc = z + q * 0.0885
            a.lathe([(0.0125, -0.023), (0.0215, -0.023), (0.0225, -0.021), (0.0225, 0.021), (0.0215, 0.023), (0.0125, 0.023)], (0, Y(0), zc), F, segs=14)
        a.cyl(0.0125, 0.240, (0, Y(0), z), "grip", segs=10)
        a.lathe([(0.0, 0.013), (0.010, 0.010), (0.0165, 0.003), (0.0165, -0.004), (0.0125, -0.004)], (0, Y(0), z + 0.121), "grip", segs=10)                  # head of the pin
        for d in (0.085, 0.185, 0.330, 0.475, 0.620, 0.758):
            a.lathe([(0.0, 0.0085), (0.0062, 0.0074), (0.0105, 0.0)], (XF + 0.0085, Y(d), z), RV, rot=to_n((1, 0, 0)), segs=8)
        for q in (-0.088, 0.088):
            a.lathe([(0.0, 0.0085), (0.0062, 0.0074), (0.0105, 0.0)], (XF + 0.0085, Y(0.055), z + q), RV, rot=to_n((1, 0, 0)), segs=8)

    # look-out: frame, bars, rails and the plate that slides over it
    for x0, x1, m in ((XF, XF + 0.006, F), (xi, xi - 0.006, F)):
        w = 0.026
        bx(h0 - w, h1 + w, hz1 - 0.002, hz1 + w, x0, x1, m)
        bx(h0 - w, h1 + w, hz0 - w, hz0 + 0.002, x0, x1, m)
        bx(h0 - w, h0 + 0.002, hz0, hz1, x0, x1, m)
        bx(h1 - 0.002, h1 + w, hz0, hz1, x0, x1, m)
    for k in range(5):
        d = h0 + 0.030 + k * 0.060
        a.tube([(XF - 0.004, Y(d), hz0 - 0.004), (XF - 0.004, Y(d), hz1 + 0.004)], 0.0072, "grip", segs=8)
    for z, q in ((hz0 - 0.013, 1), (hz1 + 0.013, -1)):                                         # rails with a lip
        bx(0.165, h1 + 0.040, z - 0.009, z + 0.009, XF + 0.006, XF + 0.013, F)
        bx(0.165, h1 + 0.040, z - 0.009, z + 0.013 if q > 0 else z + 0.009, XF + 0.0125, XF + 0.0175, F) if q > 0 else bx(0.165, h1 + 0.040, z - 0.013, z + 0.009, XF + 0.0125, XF + 0.0175, F)
        for d in (0.190, 0.360, 0.530, 0.870):
            rivet(a, (XF + 0.0173, Y(d), z), (1, 0, 0), 0.0062, RV, segs=6)
    p0 = 0.395 if s > 0 else 0.190                                                             # left: pulled half shut, right: open
    bx(p0, p0 + 0.330, hz0 - 0.007, hz1 + 0.007, XF + 0.0070, XF + 0.0118, "door_rivet", 0.001)
    k = p0 + 0.285
    a.lathe([(0.0, 0.026), (0.012, 0.024), (0.015, 0.019), (0.009, 0.012), (0.008, 0.0)], (XF + 0.0118, Y(k), (hz0 + hz1) / 2), "grip", rot=to_n((1, 0, 0)), segs=12)
    bx(0.158, 0.166, hz0 - 0.016, hz1 + 0.016, XF + 0.0, XF + 0.0175, F)                       # stop

    # handle: a D of round bar on two plates; the chain goes through both of them
    for z in (0.985, 1.300):
        bx(GRIP - 0.030, GRIP + 0.030, z - 0.040, z + 0.040, XF, XF + 0.007, F, 0.002)
        for q in (-0.026, 0.026):
            for u in (-0.019, 0.019):
                rivet(a, (XF + 0.007, Y(GRIP + u), z + q), (1, 0, 0), 0.0055, RV, segs=6)
    a.tube([(XF + 0.004, Y(GRIP), 0.985), (XF + 0.040, Y(GRIP), 0.987), (XF + 0.062, Y(GRIP), 1.012), (XF + 0.066, Y(GRIP), 1.060), (XF + 0.066, Y(GRIP), 1.225), (XF + 0.062, Y(GRIP), 1.273), (XF + 0.040, Y(GRIP), 1.298), (XF + 0.004, Y(GRIP), 1.300)],
           0.0115, "grip", segs=10, smooth_path=2)

    if s > 0:                                                                                 # left leaf: keeper of the bolt, drop bolt to the ground
        bx(1.026, 1.106, BOLT_Z - 0.050, BOLT_Z + 0.050, XF, XF + 0.007, F, 0.002)
        keeper(a, Y(1.066), BOLT_Z, 0.044)
        for q in (-0.040, 0.040):
            for u in (-0.028, 0.028):
                rivet(a, (XF + 0.007, Y(1.066 + u), BOLT_Z + q), (1, 0, 0), 0.0060, RV, segs=6)
        d = 1.058
        for z, h in ((0.360, 0.030), (0.560, 0.030)):
            bx(d - 0.045, d + 0.045, z - 0.022, z + 0.022, XF, XF + 0.006, F)
            a.tube([(XF + 0.004, Y(d - 0.021), z), (XF + 0.026, Y(d - 0.019), z), (XF + 0.036, Y(d), z), (XF + 0.026, Y(d + 0.019), z), (XF + 0.004, Y(d + 0.021), z)], 0.0065, F, segs=6)
            for u in (-0.034, 0.034):
                rivet(a, (XF + 0.006, Y(d + u), z), (1, 0, 0), 0.0060, RV, segs=6)
        a.tube([(XF + 0.018, Y(d), 0.050), (XF + 0.018, Y(d), 0.625), (XF + 0.022, Y(d), 0.645), (XF + 0.036, Y(d), 0.655), (XF + 0.062, Y(d), 0.655)], 0.0095, "grip", segs=8)
        a.sphere(0.0135, (XF + 0.066, Y(d), 0.655), "grip", u=10, v=8)
        bx(0.360, 0.600, 0.560, 0.740, XF - 0.003, XF + 0.0045, "sign_back", 0.0015)            # a hole was closed with a piece of old sheet
        for u, z in ((0.380, 0.580), (0.380, 0.720), (0.580, 0.580), (0.580, 0.720), (0.480, 0.580), (0.480, 0.720)):
            rivet(a, (XF + 0.0043, Y(u), z), (1, 0, 0), 0.0068, "steel_rusty", segs=6)
    else:                                                                                     # right leaf: strip over the gap, bolt with its hasp, sign
        bx(D1 - 0.055, D1 + 0.030, Z0 + 0.004, Z1 - 0.004, XF, XF + 0.0065, F, 0.0022)
        for k in range(12):
            rivet(a, (XF + 0.0063, Y(D1 - 0.040), 0.120 + k * 0.215), (1, 0, 0), 0.0075, RV, segs=6)
        b0, b1 = 0.655, 1.085
        bx(b0, b1, BOLT_Z - 0.052, BOLT_Z + 0.052, XF, XF + 0.0085, F, 0.0025)
        for d in (0.700, 0.870, 1.050):
            keeper(a, Y(d), BOLT_Z, 0.030)
        for d in (0.672, 0.785, 0.955, 1.072):
            for q in (-0.040, 0.040):
                rivet(a, (XF + 0.0083, Y(d), BOLT_Z + q), (1, 0, 0), 0.0068, RV, segs=6)
        a.tube([(XF + 0.029, Y(0.672), BOLT_Z), (XF + 0.029, Y(1.137), BOLT_Z)], 0.0140, "grip", segs=12)
        a.tube([(XF + 0.036, Y(0.785), BOLT_Z), (XF + 0.068, Y(0.785), BOLT_Z - 0.006), (XF + 0.078, Y(0.785), BOLT_Z - 0.030), (XF + 0.078, Y(0.785), BOLT_Z - 0.095)], 0.0085, "grip", segs=8, smooth_path=2)
        a.sphere(0.0125, (XF + 0.078, Y(0.785), BOLT_Z - 0.100), "grip", u=10, v=8)
        # hasp: the tongue of the bolt lies over a staple
        plate(a, [(Y(d), z) for d, z in ((0.930, BOLT_Z + 0.012), (0.990, BOLT_Z + 0.012), (0.990, BOLT_Z - 0.095), (0.978, BOLT_Z - 0.112), (0.942, BOLT_Z - 0.112), (0.930, BOLT_Z - 0.095))], XF + 0.040, XF + 0.046, "grip", bevel=0.0012)
        a.tube([(XF + 0.002, Y(0.960), BOLT_Z - 0.074), (XF + 0.052, Y(0.960), BOLT_Z - 0.074), (XF + 0.064, Y(0.960), BOLT_Z - 0.080), (XF + 0.064, Y(0.960), BOLT_Z - 0.092), (XF + 0.052, Y(0.960), BOLT_Z - 0.098), (XF + 0.002, Y(0.960), BOLT_Z - 0.098)], 0.0050, F, segs=7)
        y, z, w, h = SIGN
        a.density = 1.35
        a.box((0.0035, w, h), (XF + 0.0045, y, z), "sign_tin", rot=(0.012, 0, 0), bevel=0.001)
        a.density = 1.0
        for u in (-1, 1):
            for v in (-1, 1):
                screw(a, (XF + 0.0062, y + u * (w / 2 - 0.020), z + v * (h / 2 - 0.020)), (1, 0, 0), 0.0075, "steel_rusty", turn=u + v * 0.6)


style("sign_back", like="paint_green", a="#6C7F5C", b="#596B4C", under="#7C776F", wear=0.7, rust=0.5, dust=0.3)
pr.LAYERS["sign_back"] = lambda: lay_plain("sign_back")


def turned(a, t, mat, want):
    """an open sheet: its faces must look to want * x (add() turns open shells as it likes)"""
    n0 = len(a.bm.faces)
    a.add(t, mat)
    a.bm.faces.ensure_lookup_table()
    fs = a.bm.faces[n0:]
    for f in fs:
        f.normal_update()
    if sum(f.normal.x * f.calc_area() for f in fs) * want < 0:
        bmesh.ops.reverse_faces(a.bm, faces=fs)


def keeper(a, y, z, w):
    """a strap bent over the bolt"""
    x = XF + 0.0065
    prof = [(x, z - 0.030), (x + 0.018, z - 0.0205), (x + 0.032, z - 0.0165), (x + 0.0415, z - 0.007), (x + 0.0415, z + 0.007), (x + 0.032, z + 0.0165), (x + 0.018, z + 0.0205), (x, z + 0.030)]
    inn = [(x - 0.002, z - 0.022), (x + 0.018, z - 0.0165), (x + 0.030, z - 0.0125), (x + 0.0375, z - 0.005), (x + 0.0375, z + 0.005), (x + 0.030, z + 0.0125), (x + 0.018, z + 0.0165), (x - 0.002, z + 0.022)]
    t = bmesh.new()
    R = [[t.verts.new((p[0], y + q, p[1])) for p in L] for L, q in ((prof, -w / 2), (prof, w / 2), (inn, w / 2), (inn, -w / 2))]
    for A, B in zip(R, R[1:] + R[:1]):
        for k in range(7):
            t.faces.new((A[k], A[k + 1], B[k + 1], B[k]))
    for k in (0, 7):
        t.faces.new([r[k] for r in R])
    a.add(t, "door_frame")


LX = 4.0                                                              # the lock is baked away from the leaves


def lock(a):
    gx, gy = XF + 0.066, 1.15 - GRIP                                   # the bars of the two handles
    # path: twice round both bars, the ends meet in the padlock
    path, turns, n = [], 2, 220
    for i in range(n + 1):
        q = 2 * PI * turns * i / n
        c, s = math.cos(q), math.sin(q)
        y = (gy + 0.036) * math.copysign(abs(s) ** 0.55, s)
        front = c > 0
        x = gx + (0.034 if front else -0.034) * abs(c) ** 0.45
        z = 1.205 - 0.075 * i / n - (0.030 if front else 0.012) * (1 - (y / (gy + 0.036)) ** 2)
        path.append(Vector((x, y, z)))
    p1 = Vector((gx + 0.040, 0.0, 1.098))
    path[0], path[-1] = path[0].copy(), path[-1].copy()
    head = [p1 + Vector((0.0, -0.012, 0.0)), p1 + Vector((0.0, -0.010, 0.036))]
    tail = [p1 + Vector((0.0, 0.012, 0.0))]
    path = head + path[3:-2] + tail
    ln, pitch, wire, half, wid = 0.0, 0.0330, 0.0046, 0.0165, 0.0095
    S = [0.0]
    for u, v in zip(path, path[1:]):
        S.append(S[-1] + (v - u).length)

    def at(t):
        t = max(0.0, min(S[-1] - 1e-6, t))
        k = next(i for i in range(len(S) - 1) if S[i + 1] > t)
        return path[k].lerp(path[k + 1], (t - S[k]) / (S[k + 1] - S[k]))

    cnt = int(S[-1] / pitch)
    rng = random.Random(5)
    for k in range(cnt + 1):
        m = S[-1] * k / cnt
        c, d = at(m), (at(m + 0.012) - at(m - 0.012)).normalized()
        up = Vector((0, 0, 1)) if abs(d.z) < 0.9 else Vector((1, 0, 0))
        side = d.cross(up).normalized()
        up = side.cross(d)
        w = (side * math.cos(0.75) + up * math.sin(0.75)) if k % 2 == 0 else (-side * math.sin(0.75) + up * math.cos(0.75))
        w = (w + 0.15 * rng.uniform(-1, 1) * up).normalized()
        pts = []
        for e in (1, -1):
            for q in (-1, 0, 1):
                an = q * PI / 3
                pts.append(c + d * (e * (half - 0.002 + wid * math.cos(an) * 0.9)) + w * (e * wid * math.sin(an) * 1.12))
        a.tube([p + Vector((LX, 0, 0)) for p in pts], wire, "chain", segs=5, closed=True)
    # padlock
    bz, cx = 1.012, LX + p1.x
    B = lambda g, x: [(cx + x, p[0], p[1]) for p in rrect(0, bz, 0.058 - g, 0.050 - g, 0.016, 0, 5)]
    a.density = 1.6
    a.loft([B(0.0045, -0.0215), B(0.0010, -0.0200), B(0.0, -0.0165), B(0.0, 0.0165), B(0.0010, 0.0200), B(0.0045, 0.0215), B(0.0110, 0.0215), B(0.0122, 0.0200)], "lock_brass", smooth=False)
    a.lathe([(0.0, 0.0030), (0.0125, 0.0030), (0.0145, 0.0018), (0.0150, 0.0)], (cx + 0.0200, 0, bz - 0.010), "grip", rot=to_n((1, 0, 0)), segs=16)         # keyhole with its plate
    a.cyl(0.0036, 0.0012, (cx + 0.0233, 0, bz - 0.0070), "slot_dark", rot=(0, PI / 2, 0), segs=8)
    a.box((0.0012, 0.0036, 0.0110), (cx + 0.0233, 0, bz - 0.0130), "slot_dark", bevel=0.0)
    for y in (-1, 1):
        for z in (-1, 1):
            rivet(a, (cx + 0.0200, y * 0.036, bz + z * 0.029), (1, 0, 0), 0.0050, "lock_brass", segs=8)
    for y in (-1, 1):
        a.lathe([(0.0125, 0.0), (0.0125, 0.0030), (0.0098, 0.0060)], (cx, y * 0.034, bz + 0.0495), "lock_brass", segs=12)
    a.density = 1.0
    top = 1.093
    a.tube([(cx, -0.034, bz + 0.030), (cx, -0.034, top - 0.020)] + [(cx, -0.034 * math.cos(q * PI / 8), top - 0.014 + 0.030 * math.sin(q * PI / 8)) for q in range(0, 9)] + [(cx, 0.034, top - 0.020), (cx, 0.034, bz + 0.030)], 0.0082, "chrome_old", segs=10)
    # the bolt, shot into its keeper on the other leaf
    a.tube([(LX + XF + 0.029, -0.0120, BOLT_Z), (LX + XF + 0.029, 0.1120, BOLT_Z)], 0.0138, "grip", segs=12)
    a.lathe([(0.0138, 0.0), (0.0126, 0.006), (0.0080, 0.010), (0.0, 0.011)], (LX + XF + 0.029, 0.1120, BOLT_Z), "grip", rot=to_n((0, 1, 0)), segs=12)


def door():
    a = Prop("SM_Dorm_MainDoor", seed=61)
    leaf(a, 1)
    leaf(a, -1)
    lock(a)
    ob = a.finish(tex=2048)
    os.remove(os.path.join(OUT, "SM_Dorm_MainDoor.fbx"))                  # the three together: only for the bake
    want = {"SM_Dorm_MainDoor_L": (lambda c: c.y > 0.6, (0, BAKE, 0), 1), "SM_Dorm_MainDoor_R": (lambda c: c.y < -0.6, (0, -BAKE, 0), -1), "SM_Dorm_MainDoor_Lock": (lambda c: c.x > 2, (LX, 0, 0), 0)}
    got = {}
    for n, (mine, org, s) in want.items():
        me = ob.data.copy()
        me.name = n
        b = bmesh.new()
        b.from_mesh(me)
        bmesh.ops.delete(b, geom=[v for v in b.verts if not mine(v.co)], context="VERTS")
        bmesh.ops.translate(b, vec=-Vector(org), verts=b.verts)
        b.to_mesh(me)
        b.free()
        o = bpy.data.objects.new(n, me)
        bpy.context.scene.collection.objects.link(o)
        export(o, n, boxes=[((-0.046, -s * 0.5785, 1.3325), (0.070, 1.133, 2.575))] if s else ())
        print("[G60] %s x %.3f..%.3f y %.3f..%.3f z %.3f..%.3f" % ((n,) + tuple(f(v.co[i] for v in me.vertices) for i in range(3) for f in (min, max))))
        got[n] = o
    bpy.data.objects.remove(ob)
    L, R_, K = (got[n] for n in want)
    L.location, R_.location = (0, 1.15, 0), (0, -1.15, 0)
    b, bs = ((-0.05, -1.15, 0.0), (0.05, 1.15, 2.65)), ((0, 0, 0), (0.4, 0.4, 0.4))
    for n, d, tg, ln in (("door_out", (1.0, 0.0, 0.03), None, 42), ("door_out34", (1.0, -0.7, 0.2), None, 42), ("door_in", (-1.0, 0.25, 0.05), None, 42), ("door_mid", (1.0, 0.35, 0.15), (0, 0.0, 1.0), 100),
                         ("door_lookout", (1.0, 0.4, 0.1), (0, 0.50, 1.60), 100), ("door_hinge", (1.0, 0.7, 0.25), (0, 0.92, 0.42), 100), ("door_sign", (1.0, -0.3, 0.1), (0, -0.70, 0.85), 100), ("door_back", (-1.0, 0.5, 0.2), (0, -0.55, 0.75), 120)):
        kit.shoot(n, bs if ln in (100, 120) else b, d, target=tg, lens=ln)


def place():
    """the door in the building, closed and open"""
    bpy.ops.wm.read_factory_settings(use_empty=True)
    lay = {}

    def bring(n, loc=(0, 0, 0)):
        old = set(bpy.data.objects)
        bpy.ops.import_scene.fbx(filepath=os.path.join(OUT, n + ".fbx"))
        new = [o for o in bpy.data.objects if o not in old]
        for o in new:
            if o.name.startswith("UCX"):
                o.hide_render = True
        o = next(o for o in new if not o.name.startswith("UCX"))
        print("[G60]", n, "rot", tuple(round(math.degrees(v)) for v in o.rotation_euler), "size", tuple(round(v, 2) for v in o.dimensions), [m.name for m in o.data.materials])
        e = bpy.data.objects.new(n + "_at", None)
        bpy.context.scene.collection.objects.link(e)
        for q in new:
            q.parent = e
        e.location = loc
        lay[n] = e
        return o
    house = bring("SM_Dorm_Cellblock")
    for m in house.data.materials:                                         # tint of the paint is in the vertex colours
        nt = m.node_tree
        bs = next(x for x in nt.nodes if x.type == "BSDF_PRINCIPLED")
        for l in list(bs.inputs["Base Color"].links):
            nt.links.remove(l)
        at = nt.nodes.new("ShaderNodeVertexColor")
        at.layer_name = house.data.color_attributes[0].name
        mu = nt.nodes.new("ShaderNodeMix")
        mu.data_type, mu.blend_type = "RGBA", "MULTIPLY"
        mu.inputs[0].default_value = 1.0
        c = [i for i in mu.inputs if i.type == "RGBA"]
        nt.links.new(at.outputs[0], c[0])
        c[1].default_value = (0.62, 0.60, 0.57, 1)
        nt.links.new(next(o for o in mu.outputs if o.type == "RGBA"), bs.inputs["Base Color"])
    leaves = [bring("SM_Dorm_MainDoor_L", (8.92, 1.15, 0)), bring("SM_Dorm_MainDoor_R", (8.92, -1.15, 0)), bring("SM_Dorm_MainDoor_Lock", (8.92, 0, 0))]
    m = bpy.data.materials.new("baked")
    m.use_nodes = True
    nt = m.node_tree
    bs = next(x for x in nt.nodes if x.type == "BSDF_PRINCIPLED")
    im = lambda k: bpy.data.images.load(os.path.join(TEX, "T_Dorm_MainDoor_%s.png" % k))
    c, o = nt.nodes.new("ShaderNodeTexImage"), nt.nodes.new("ShaderNodeTexImage")
    c.image, o.image = im("BC"), im("ORM")
    o.image.colorspace_settings.name = "Non-Color"
    sp = nt.nodes.new("ShaderNodeSeparateColor")
    for x, y in ((c.outputs[0], bs.inputs["Base Color"]), (o.outputs[0], sp.inputs[0]), (sp.outputs[1], bs.inputs["Roughness"]), (sp.outputs[2], bs.inputs["Metallic"])):
        nt.links.new(x, y)
    for q in leaves:
        q.data.materials.clear()
        q.data.materials.append(m)
    b, bs = ((8.6, -1.6, 0.0), (9.2, 1.6, 3.2)), ((0, 0, 0), (0.3, 0.3, 0.3))
    kit.shoot("place_shut", b, (1.0, -0.35, 0.05), lens=34)
    kit.shoot("place_hinge", bs, (1.0, -0.9, 0.3), target=(8.92, 1.10, 1.35), lens=80)
    ld = bpy.data.lights.new("in", "POINT")
    ld.energy, ld.shadow_soft_size = 90, 0.3
    lo = bpy.data.objects.new("in", ld)
    lo.location = (6.6, 0.3, 2.7)
    bpy.context.scene.collection.objects.link(lo)
    kit.shoot("place_in", b, (-1.0, 0.15, 0.03), target=(8.7, 0, 1.4), lens=28)
    lay["SM_Dorm_MainDoor_L"].rotation_euler.z, lay["SM_Dorm_MainDoor_R"].rotation_euler.z = math.radians(95), math.radians(-95)
    for o in leaves[2:]:
        o.hide_render = True
    kit.shoot("place_open", b, (1.0, -0.55, 0.12), target=(9.2, 0, 1.5), lens=26)
    kit.shoot("place_open_hinge", bs, (1.0, -1.1, 0.3), target=(8.97, -1.13, 1.35), lens=95)
    kit.shoot("place_open_in", b, (-1.0, 0.1, 0.03), target=(8.9, 0, 1.4), lens=28)


STEPS = {"radio": radio, "door": door, "place": place}
if __name__ == "__main__":
    for s in (sys.argv[sys.argv.index("--") + 1:] if "--" in sys.argv else []) or list(STEPS):
        STEPS[s]()
