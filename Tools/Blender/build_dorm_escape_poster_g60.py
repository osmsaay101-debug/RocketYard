"""
G-60: the big poster that hides the prisoners' hole in the wall across from the entrance, and its picture.

  SourceArt/Art/DormIsland/SM_Dorm_EscapePoster.fbx                  origin: on the wall, at floor level, in the middle; +X looks into the corridor
  SourceArt/Art/DormIsland/Textures/T_Dorm_EscapePoster_BC.png       page photographed by headless Edge

The sheet is drawn flat and hanging. M_Dorm_EscapePoster (import_dorm_escape_g60.py) rolls it up under its lath: scalar Roll 0 = hangs, 1 = rolled up.
  UV0  the picture (v = 0 at the top edge)      UV1  x = what it is: 0 paper, 1 lath, 2 nail, 3 string

  blender -b --python-exit-code 1 --python Tools/Blender/build_dorm_escape_poster_g60.py [-- art]
"""
import math
import os
import random
import subprocess
import sys
import tempfile
import time

HERE = os.path.dirname(os.path.abspath(__file__))
OUT = os.path.normpath(os.path.join(HERE, "..", "..", "SourceArt", "Art", "DormIsland"))
PNG = os.path.join(OUT, "Textures", "T_Dorm_EscapePoster_BC.png")
EDGE = r"C:\Program Files (x86)\Microsoft\Edge\Application\msedge.exe"
W, H, TOP, ROWS, COLS = 1.44, 2.18, 2.250, 172, 8                             # metres; the material uses the same H and TOP


def T(x, y, s, txt, fill, font="Impact", more=""):
    return '<text x="%s" y="%s" font-size="%s" font-family="%s" fill="%s" text-anchor="middle" %s>%s</text>' % (x, y, s, font, fill, more, txt)


PH = 1550                                                                      # the page is 1024 x PH, the shape of the sheet; the picture is 1024 x 2048 so that it has mips


def art():
    r = random.Random(60)
    b = '<defs><linearGradient id="sky" x1="0" y1="0" x2="0" y2="1"><stop offset="0" stop-color="#e58a3c"/><stop offset="1" stop-color="#f6d489"/></linearGradient></defs>'
    b += '<rect width="1024" height="1550" fill="url(#sky)"/>'
    for i in range(28):
        a, c = i * math.pi / 14, i * math.pi / 14 + 0.11
        b += '<path d="M690 480 L%.0f %.0f L%.0f %.0f Z" fill="#fbe7ac" opacity=".5"/>' % (690 + 1500 * math.cos(a), 480 + 1500 * math.sin(a), 690 + 1500 * math.cos(c), 480 + 1500 * math.sin(c))
    b += '<circle cx="690" cy="480" r="140" fill="#fdf0c4"/>'
    b += '<g fill="#fff5da" opacity=".9"><path d="M60 300 q20 -44 70 -34 q26 -40 78 -18 q56 -10 62 40 q30 4 26 26 h-250 q-10 -10 14 -14z"/><path d="M800 290 q16 -30 54 -22 q30 -30 66 -4 q44 0 46 30 h-180z"/><path d="M330 470 q14 -30 50 -22 q22 -34 62 -14 q46 -4 48 36 z"/></g>'
    b += '<g fill="none" stroke="#5a3a22" stroke-width="7" stroke-linecap="round"><path d="M470 350 q22 -24 40 0 q20 -24 42 0"/><path d="M560 300 q16 -18 30 0 q14 -18 30 0"/><path d="M130 520 q16 -18 30 0 q14 -18 30 0"/></g>'
    # the volcano island far out, the sea, the beach
    b += '<g transform="translate(0,124) scale(1,1.35)"><path d="M0 560 L150 500 L300 384 L352 396 L400 380 L560 520 L760 556 L1024 560 V600 H0Z" fill="#3c6b62"/><path d="M300 384 L352 396 L400 380 L470 440 L420 430 L380 470 L340 426 L300 450 L250 424Z" fill="#6f4a38"/>'
    b += '<path d="M352 392 q-8 -40 14 -62 q-26 -30 16 -58" stroke="#f3e3c2" stroke-width="20" fill="none" opacity=".75" stroke-linecap="round"/></g>'
    b += '<g transform="translate(0,320)"><rect y="560" width="1024" height="200" fill="#1f7f86"/>'
    for _ in range(60):
        x, y = r.randint(-30, 1000), r.randint(572, 742)
        b += '<path d="M%d %d q%d -8 %d 0" stroke="#8fd0c4" stroke-width="4" fill="none" opacity=".8"/>' % (x, y, 16 + (y - 560) // 9, 32 + (y - 560) // 5)
    b += '<path d="M0 742 C180 700 380 770 560 736 C740 704 900 744 1024 716 V1240 H0Z" fill="#edcf92"/><path d="M0 742 C180 700 380 770 560 736 C740 704 900 744 1024 716" stroke="#fff3d6" stroke-width="12" fill="none"/></g>'
    # palm
    b += '<g transform="translate(-304,60) scale(1.35)"><path d="M842 850 C826 700 850 560 906 452 L926 460 C880 570 868 706 884 850Z" fill="#6a4427"/>' + "".join('<path d="M%d %d l34 6" stroke="#4c2f1a" stroke-width="5"/>' % (842 + k * (4 if k > 5 else 0), 830 - k * 34) for k in range(11))
    for dx, dy, c in ((-190, 60, 0), (-150, -40, 1), (-60, -110, 0), (60, -100, 1), (110, -20, 0), (120, 80, 1), (-110, 130, 1), (40, 140, 0)):
        b += '<path d="M914 454 q%d %d %d %d q%d %d %d %d" fill="%s"/>' % (dx * .5, dy - 52, dx, dy, -dx * .42, -dy * .15 - 14, -dx, -dy, "#2d6a3c" if c else "#245731")
    b += '<circle cx="900" cy="470" r="17" fill="#5b3820"/><circle cx="930" cy="478" r="16" fill="#4c2d18"/></g>'
    # deck chair with a striped cloth and a drink
    b += '<g transform="translate(131,400) scale(1.1)"><g stroke="#5a3a22" stroke-width="13" stroke-linecap="round"><path d="M560 858 L700 700 M540 760 L716 862 M590 868 L640 806"/></g><path d="M548 764 Q612 842 696 702 L672 690 Q606 800 562 748Z" fill="#f4ead0"/>'
    b += "".join('<path d="M%d %d q10 20 24 14" stroke="#b7372a" stroke-width="10" fill="none"/>' % (x, y) for x, y in ((566, 768), (598, 778), (630, 758), (656, 722)))
    b += '<path d="M742 850 h40 l-6 -50 h-28z" fill="#d6562f"/><path d="M760 802 l18 -44" stroke="#f4ead0" stroke-width="5"/><circle cx="782" cy="800" r="13" fill="#f0c33c"/></g>'
    # the guard: cap, moustache, thumb up
    b += '<g transform="translate(270,1020) scale(1.3)"><path d="M-196 380 C-210 190 -150 120 -62 104 L62 104 C150 120 210 190 196 380Z" fill="#2f5f93"/><path d="M-52 100 L0 158 L52 100Z" fill="#e9dfc4"/><path d="M-13 118 h26 l12 120 l-25 26 l-25 -26z" fill="#1d2f45"/>'
    b += '<path d="M-150 220 h80 v64 h-80z" fill="#28507d"/><path d="M106 178 l13 27 30 4 -22 20 6 30 -27 -15 -27 15 6 -30 -22 -20 30 -4z" fill="#f0c33c" stroke="#8a6419" stroke-width="4"/>'
    b += '<path d="M-104 -40 C-108 70 -60 122 0 122 C60 122 108 70 104 -40Z" fill="#d99b71"/><circle cx="-108" cy="12" r="25" fill="#cf8f66"/><circle cx="108" cy="12" r="25" fill="#cf8f66"/>'
    b += '<ellipse cx="0" cy="26" rx="29" ry="25" fill="#c97f59"/><path d="M-84 60 C-60 26 -20 40 0 50 C20 40 60 26 84 60 C60 84 24 78 0 66 C-24 78 -60 84 -84 60Z" fill="#2a1c14"/><path d="M-34 84 Q0 108 34 84 Q0 122 -34 84Z" fill="#fff7e6"/>'
    b += '<path d="M-62 2 q18 -20 36 0 M26 2 q18 -20 36 0" stroke="#2a1c14" stroke-width="8" fill="none" stroke-linecap="round"/><path d="M-70 -26 q24 -16 46 -4 M24 -30 q24 -12 46 4" stroke="#2a1c14" stroke-width="11" fill="none" stroke-linecap="round"/>'
    b += '<path d="M-126 -44 C-150 -118 -96 -160 0 -160 C96 -160 150 -118 126 -44 C60 -66 -60 -66 -126 -44Z" fill="#274f7c"/><path d="M-118 -46 C-60 -76 60 -76 118 -46 L112 -22 C60 -48 -60 -48 -112 -22Z" fill="#14202e"/><path d="M0 -132 l11 21 24 3 -17 17 4 24 -22 -11 -22 11 4 -24 -17 -17 24 -3z" fill="#f0c33c"/>'
    b += '<path d="M172 380 C196 300 214 250 232 214 L300 240 C290 300 270 350 250 390Z" fill="#2f5f93"/><path d="M226 214 q-8 -60 40 -70 l4 -62 q30 -14 36 22 l-6 48 q32 2 24 26 q12 14 -2 28 q4 18 -12 24 q0 16 -18 16z" fill="#d99b71" stroke="#a8693f" stroke-width="4"/><path d="M280 172 h40 M280 200 h38 M276 226 h32" stroke="#a8693f" stroke-width="4"/></g>'
    # words
    b += '<path d="M0 0 H1024 V176 Q512 214 0 176Z" fill="#8c231c"/><path d="M0 176 Q512 214 1024 176" stroke="#f3dca0" stroke-width="7" fill="none"/>' + T(512, 143, 146, "ADAMIZ CENNET", "#f7e7bf", more='textLength="930" lengthAdjust="spacingAndGlyphs"')
    b += '<path d="M0 1404 H1024 V1550 H0Z" fill="#17394b"/><path d="M0 1404 H1024" stroke="#f3dca0" stroke-width="7"/>' + T(512, 1483, 66, "KİM KAÇMAK İSTER Kİ?", "#f7e7bf") + T(512, 1526, 29, "Müdürlük, burada kaldığınız için teşekkür eder.", "#f0c33c", "Georgia", 'font-style="italic"')
    b += '<rect x="9" y="9" width="1006" height="1532" fill="none" stroke="#efe2bf" stroke-width="18"/>'
    # age: folds, stains, scuffed edges
    b += '<g opacity=".30"><path d="M0 524 H1024 M0 1048 H1024 M512 0 V1550" stroke="#fff6dc" stroke-width="5"/><path d="M0 529 H1024 M0 1053 H1024 M517 0 V1550" stroke="#3a2a18" stroke-width="3"/></g>'
    b += '<g fill="none" stroke="#6a4a1e" opacity=".28"><ellipse cx="790" cy="1450" rx="62" ry="58" stroke-width="9"/><ellipse cx="120" cy="640" rx="90" ry="40" stroke-width="6"/></g>'
    b += "".join('<circle cx="%d" cy="%d" r="%.1f" fill="#f0e2bd" opacity=".7"/>' % (r.choice((r.randint(0, 26), r.randint(998, 1024))) if q % 2 else r.randint(0, 1024), r.randint(0, PH) if q % 2 else r.choice((r.randint(0, 22), r.randint(PH - 22, PH))), r.uniform(2, 9)) for q in range(170))
    b += "".join('<circle cx="%d" cy="%d" r="%.1f" fill="#efe0ba" opacity=".55"/>' % (r.randint(0, 1024), r.choice((525, 1050)) + r.randint(-5, 5), r.uniform(1.5, 5)) for _ in range(70))
    page = '<!doctype html><meta charset="utf-8"><body style="margin:0"><svg width="1024" height="2048" viewBox="0 0 1024 1550" preserveAspectRatio="none" style="display:block;filter:saturate(.86) sepia(.16)">%s</svg>' % b
    d = tempfile.mkdtemp()
    f = os.path.join(d, "poster.html")
    open(f, "w", encoding="utf-8").write(page)
    if os.path.exists(PNG):
        os.remove(PNG)
    subprocess.run([EDGE, "--headless=new", "--disable-gpu", "--hide-scrollbars", "--force-device-scale-factor=1", "--user-data-dir=" + os.path.join(d, "u"),
                    "--window-size=1024,2048", "--screenshot=" + PNG, "file:///" + f.replace("\\", "/")], check=True, timeout=60)
    for _ in range(40):
        if os.path.exists(PNG) and os.path.getsize(PNG) > 1000:
            break
        time.sleep(0.5)
    print("[G60] picture", os.path.getsize(PNG))


def mesh():
    import bpy
    sys.path.insert(0, HERE)
    import bmesh
    from mathutils import Vector
    import build_dorm_cell_props_g47 as pr
    bpy.ops.wm.read_factory_settings(use_empty=True)
    b = bmesh.new()
    u0, u1 = b.loops.layers.uv.new("UVMap"), b.loops.layers.uv.new("Kind")

    def face(vs, uvs, kind, want):
        f = b.faces.new(vs)
        f.normal_update()
        at = dict(zip(vs, uvs))
        if f.normal.dot(Vector(want)) < 0:
            f.normal_flip()
        f.smooth = kind in (0, 3)
        for l in f.loops:
            l[u0].uv, l[u1].uv = at[l.vert], (kind, 0.0)

    # the sheet; seen from +x its left side is -y
    V = [[b.verts.new((0.012, (c / COLS - 0.5) * W, TOP - H * i / ROWS)) for c in range(COLS + 1)] for i in range(ROWS + 1)]
    for i in range(ROWS):
        for c in range(COLS):
            face((V[i][c], V[i][c + 1], V[i + 1][c + 1], V[i + 1][c]), [(c / COLS, 1 - i / ROWS), ((c + 1) / COLS, 1 - i / ROWS), ((c + 1) / COLS, 1 - (i + 1) / ROWS), (c / COLS, 1 - (i + 1) / ROWS)], 0, (1, 0, 0))

    def box(lo, hi, kind, e=0.0):
        P = [[(lo[0], hi[0])[i], (lo[1], hi[1])[j], (lo[2], hi[2])[k]] for i in (0, 1) for j in (0, 1) for k in (0, 1)]
        for q in P:
            if q[0] == hi[0] and e:
                q[2] += e if q[2] == lo[2] else -e
        v = [b.verts.new(q) for q in P]
        for ids, n in (((4, 5, 7, 6), (1, 0, 0)), ((0, 1, 5, 4), (0, -1, 0)), ((2, 3, 7, 6), (0, 1, 0)), ((1, 3, 7, 5), (0, 0, 1)), ((0, 2, 6, 4), (0, 0, -1))):
            face([v[i] for i in ids], [(v[i].co.y, v[i].co.z + v[i].co.x) for i in ids], kind, n)
    box((0.0, -W / 2 - 0.02, TOP - 0.012), (0.026, W / 2 + 0.02, TOP + 0.026), 1, 0.004)                                   # the lath that pins it
    for y in (-0.70, -0.36, 0.02, 0.35, 0.69):
        c, n = Vector((0.026, y, TOP + 0.008)), 8
        ring = [[b.verts.new(c + Vector((x, r * math.cos(k * math.tau / n), r * math.sin(k * math.tau / n)))) for k in range(n)] for x, r in ((0.0, 0.007), (0.003, 0.006))]
        for k in range(n):
            j = (k + 1) % n
            face((ring[0][k], ring[0][j], ring[1][j], ring[1][k]), [(0, 0)] * 4, 2, ring[0][k].co - c)
        face(ring[1], [(0, 0)] * n, 2, (1, 0, 0))
    for y in (-0.40, 0.42):                                                                                                # string that ties the roll: hangs in front, loose end
        pts = [Vector((0.028, y, TOP + 0.012)), Vector((0.050, y + 0.002, TOP - 0.010)), Vector((0.082, y + 0.004, TOP - 0.045)), Vector((0.086, y, TOP - 0.080)), Vector((0.070, y + 0.003, TOP - 0.112)), Vector((0.052, y + 0.012, TOP - 0.150)), Vector((0.050, y + 0.010, TOP - 0.205))]
        prev = None
        for i, p in enumerate(pts):
            d = (pts[min(i + 1, len(pts) - 1)] - pts[max(i - 1, 0)]).normalized()
            s = Vector((0, 1, 0))
            t = d.cross(s).normalized()
            ring = [b.verts.new(p + (s * math.cos(k * math.tau / 5) + t * math.sin(k * math.tau / 5)) * 0.0024) for k in range(5)]
            if prev:
                for k in range(5):
                    j = (k + 1) % 5
                    face((prev[k], prev[j], ring[j], ring[k]), [(0, i)] * 4, 3, prev[k].co + prev[j].co - 2 * pts[i - 1])
            prev = ring
    me = bpy.data.meshes.new("SM_Dorm_EscapePoster")
    b.to_mesh(me)
    b.free()
    me.materials.append(bpy.data.materials.new("M_Dorm_EscapePoster"))
    ob = bpy.data.objects.new("SM_Dorm_EscapePoster", me)
    bpy.context.scene.collection.objects.link(ob)
    pr.export(ob, "SM_Dorm_EscapePoster")
    print("[G60] poster tris", sum(len(p.vertices) - 2 for p in me.polygons))


if __name__ == "__main__":
    if "mesh" not in sys.argv:
        art()
    if "art" not in sys.argv:
        mesh()
