"""
G-60: the papers, paintings, boards and rug that were added when every cell got its own things.
Only drawings; the sheet, the tiles and the photograph are in build_dorm_cell_papers_g47.py.
"""
import math
import random

import build_dorm_cell_papers_g47 as P

R = random.Random(60)
T, wob, scribble, person = P.T, P.wob, P.scribble, P.person
HAND = "Segoe Print"
NOFLEX = 'textLength="%d" lengthAdjust="spacingAndGlyphs"'


def poly(pts, fill, more=""):
    return '<path d="M%s Z" fill="%s" %s/>' % (" L".join("%.1f %.1f" % p for p in pts), fill, more)


def mix(a, b, t):
    A, B = [[int(c[i:i + 2], 16) for i in (1, 3, 5)] for c in (a, b)]
    return "#%02x%02x%02x" % tuple(int(p + (q - p) * t) for p, q in zip(A, B))


def stones(x0, y0, x1, y1, h, a, b, joint="#4a3524"):
    """a wall of cut stones, light from the left"""
    o = '<rect x="%d" y="%d" width="%d" height="%d" fill="%s"/>' % (x0, y0, x1 - x0, y1 - y0, joint)
    y, k = y0, 0
    while y < y1 - 2:
        x = x0 - (R.uniform(0.3, 0.7) * h * 1.6 if k % 2 else 0)
        while x < x1:
            w = h * R.uniform(1.2, 2.1)
            p, q = max(x, x0) + 1.5, min(x + w, x1) - 1.5
            if q - p > 4:
                t = 0.15 + 0.6 * (p - x0) / (x1 - x0) + R.uniform(-0.15, 0.25)
                o += '<rect x="%.1f" y="%.1f" width="%.1f" height="%.1f" rx="3" fill="%s"/>' % (p, y + 1.5, q - p, min(h, y1 - y) - 3, mix(a, b, min(1, max(0, t))))
            x += w
        y += h
        k += 1
    return o


def tower(x, y, w, h, a, b, roof=None):
    o = stones(x, y, x + w, y + h, 25, a, b)
    n = max(3, int(w / 34))
    step = (w + 24) / (2 * n - 1)
    o += '<rect x="%d" y="%d" width="%d" height="16" fill="%s"/>' % (x - 12, y - 14, w + 24, mix(a, b, 0.2))
    for i in range(n):
        o += '<rect x="%.1f" y="%d" width="%.1f" height="30" fill="%s"/>' % (x - 12 + 2 * i * step, y - 42, step, mix(a, b, 0.15 + 0.6 * i / n))
    o += '<path d="M%d %d v-34 a9 11 0 0 1 18 0 v34z" fill="#2a1a12"/><path d="M%d %d v-34 a9 11 0 0 1 18 0 v34z" fill="#f0b444"/>' % (x + w * .3 - 9, y + 90, x + w * .68 - 9, y + 90)
    if roof:
        o += '<path d="M%d %d L%d %d L%d %d Z" fill="%s"/>' % (x - 16, y - 40, x + w / 2, y - 40 - w * 0.9, x + w + 16, y - 40, roof)
    return o


def gala():
    C = (560, 720)
    o = '<defs><radialGradient id="ID_g" gradientUnits="userSpaceOnUse" cx="560" cy="720" r="900"><stop offset="0" stop-color="#f7d27a"/><stop offset=".5" stop-color="#e58a35"/><stop offset="1" stop-color="#b83a22"/></radialGradient></defs><rect width="1120" height="1600" fill="url(#ID_g)"/>'
    for i in range(20):
        a, b = i * math.pi / 10, i * math.pi / 10 + math.pi / 20
        o += '<path d="M%d %d L%.0f %.0f L%.0f %.0f Z" fill="#fbe3a0" opacity=".34"/>' % (*C, C[0] + 1500 * math.cos(a), C[1] + 1500 * math.sin(a), C[0] + 1500 * math.cos(b), C[1] + 1500 * math.sin(b))
    o += '<circle cx="560" cy="690" r="285" fill="#f9e2a4"/><circle cx="560" cy="690" r="252" fill="#f4cd72"/>'
    # hills
    o += poly([(0, 1010), (150, 900), (300, 960), (420, 880), (720, 900), (860, 930), (990, 860), (1120, 940), (1120, 1300), (0, 1300)], "#a8452a")
    # the rock: facets, light from the left
    top = 860
    ridge = [(250, 1200), (276, 1060), (240, 1000), (330, 930), (352, top), (770, top), (800, 940), (890, 1010), (862, 1080), (900, 1200)]
    o += poly(ridge, "#6b3d26")
    for p, c in ((((352, top), (470, top), (440, 1010), (330, 930)), "#b9764a"), (((330, 930), (440, 1010), (380, 1200), (276, 1060)), "#a3623b"), (((470, top), (640, top), (600, 980), (440, 1010)), "#9a5a36"),
                 (((440, 1010), (600, 980), (560, 1200), (380, 1200)), "#855032"), (((640, top), (770, top), (740, 1000), (600, 980)), "#7a452b"), (((600, 980), (740, 1000), (720, 1200), (560, 1200)), "#6a3b25"),
                 (((770, top), (800, 940), (890, 1010), (740, 1000)), "#613420"), (((276, 1060), (240, 1000), (330, 930)), "#c58455"), (((276, 1060), (380, 1200), (250, 1200)), "#8d5534")):
        o += poly(p, c)
    # castle
    a, b = "#efd9a6", "#96653f"
    o += tower(496, 470, 130, 330, a, b, "#8f2a1e")
    o += stones(400, 650, 724, 866, 27, a, b)
    for i in range(9):
        o += '<rect x="%d" y="622" width="22" height="30" fill="%s"/>' % (404 + i * 37, mix(a, b, 0.2 + 0.07 * i))
    o += tower(340, 590, 100, 276, a, b, "#a8321f") + tower(690, 560, 104, 306, a, b, "#7e2419")
    o += '<path d="M514 866 v-92 a48 54 0 0 1 96 0 v92z" fill="#e4c88d"/><path d="M526 866 v-88 a36 42 0 0 1 72 0 v88z" fill="#2a1710"/>' + "".join('<path d="M%d 740 V866" stroke="#7a4b2a" stroke-width="5"/>' % x for x in (544, 562, 580)) + '<path d="M526 790 H598 M526 828 H598" stroke="#7a4b2a" stroke-width="5"/>'
    for x, y, c in ((561, 313, "#2f6f73"), (390, 460, "#e9b23f"), (742, 426, "#e9b23f")):
        o += '<path d="M%d %d v-66" stroke="#3a2014" stroke-width="6"/><path d="M%d %d l64 14 l-16 12 l16 14 l-64 6z" fill="%s"/>' % (x, y, x + 2, y - 66, c)
    # dark front ground
    o += '<path d="M0 1120 C200 1060 380 1150 560 1130 C760 1108 900 1060 1120 1120 V1600 H0Z" fill="#4a1712"/>'
    # radio with its waves, right
    for i, r in enumerate((60, 100, 140, 180)):
        o += '<path d="M%.0f %.0f A%d %d 0 0 1 %.0f %.0f" stroke="#fbe3a0" stroke-width="15" fill="none" stroke-linecap="round" opacity="%.2f"/>' % (870 - r * .77, 1010 - r * .64, r, r, 870 + r * .77, 1010 - r * .64, 1 - i * .16)
    o += '<path d="M870 1100 L870 1012" stroke="#e8d3a0" stroke-width="7"/><circle cx="870" cy="1010" r="13" fill="#f9e2a4"/>'
    o += '<rect x="690" y="1096" width="360" height="216" rx="34" fill="#2b120c"/><rect x="700" y="1104" width="340" height="198" rx="28" fill="#b5532a"/><rect x="700" y="1104" width="340" height="60" rx="28" fill="#cf6f38"/><rect x="718" y="1124" width="304" height="160" rx="16" fill="#5c2415"/>'
    o += '<circle cx="802" cy="1204" r="66" fill="#e6c47e"/>' + "".join('<path d="M%.0f %.0f H%.0f" stroke="#7a4320" stroke-width="7"/>' % (802 - math.sqrt(3700 - d * d), 1204 + d, 802 + math.sqrt(3700 - d * d)) for d in range(-48, 49, 16))
    o += '<rect x="884" y="1140" width="124" height="66" rx="8" fill="#fbe9b8"/>' + "".join('<path d="M%d 1152 v%d" stroke="#5c2415" stroke-width="4"/>' % (896 + 12 * i, 20 if i % 3 == 0 else 12) for i in range(9)) + '<path d="M940 1148 V1198" stroke="#c22d1b" stroke-width="5"/>'
    o += '<circle cx="912" cy="1246" r="24" fill="#e6c47e"/><circle cx="982" cy="1246" r="24" fill="#e6c47e"/><path d="M912 1246 V1226 M982 1246 L996 1232" stroke="#5c2415" stroke-width="6"/><rect x="730" y="1300" width="40" height="18" fill="#2b120c"/><rect x="970" y="1300" width="40" height="18" fill="#2b120c"/>'
    # the saz, left, leaning
    o += '<g transform="translate(236,1150) rotate(20)"><path d="M-13 -40 L-9 -640 H9 L13 -40Z" fill="#7c3a1a" stroke="#2b120c" stroke-width="5"/>'
    o += '<path d="M0 -150 C40 -90 112 -40 112 46 C112 122 60 168 0 168 C-60 168 -112 122 -112 46 C-112 -40 -40 -90 0 -150Z" fill="#9a4a20" stroke="#2b120c" stroke-width="7"/><path d="M0 -112 C34 -62 88 -28 88 46 C88 108 46 144 0 144 C-46 144 -88 108 -88 46 C-88 -28 -34 -62 0 -112Z" fill="#e8b45c"/>'
    o += "".join('<path d="M%d %d C%d %d %d %d %d %d" stroke="#c98d3c" stroke-width="3" fill="none"/>' % (x, -40, x * 1.4, 20, x * 1.4, 80, x, 128) for x in (-56, -30, 30, 56)) + '<circle cx="0" cy="22" r="19" fill="#5a2712"/><circle cx="0" cy="22" r="26" fill="none" stroke="#8d3a1c" stroke-width="5"/><rect x="-34" y="92" width="68" height="13" rx="4" fill="#5a2712"/>'
    o += "".join('<path d="M-11 %d H11" stroke="#f1d79a" stroke-width="4"/>' % y for y in range(-600, -150, 44)) + "".join('<path d="M%d 98 L%d -690" stroke="#fdf0c8" stroke-width="2.500"/>' % (x, x * .7) for x in (-9, 0, 9))
    o += '<path d="M-14 -640 L-17 -764 H17 L14 -640Z" fill="#5a2712" stroke="#2b120c" stroke-width="4"/>' + "".join('<path d="M%d %d h%d" stroke="#e8b45c" stroke-width="7"/><circle cx="%d" cy="%d" r="11" fill="#2f6f73"/>' % (s * 16, -668 - 32 * i - 8 * s, s * 24, s * 46, -668 - 32 * i - 8 * s) for i in range(3) for s in (-1, 1)) + "</g>"
    # title
    for dx, c in ((7, "#2b0d08"), (0, "#fbe7b4")):
        o += T(560 + dx, 268 + dx, 232, "BU GALA", c, more=NOFLEX % 850)
        o += T(560 + dx, 1512 + dx, 214, "TAŞLI GALA", c, more=NOFLEX % 940)
    # border with a rug pattern
    o += '<rect x="19" y="19" width="1082" height="1562" fill="none" stroke="#4a1712" stroke-width="38"/>'
    for i in range(27):
        for y in (19, 1581):
            x = 40 + i * 40
            o += poly([(x - 14, y), (x, y - 13), (x + 14, y), (x, y + 13)], "#efc15a" if i % 2 else "#2f7f80")
    for i in range(1, 39):
        for x in (19, 1101):
            y = 19 + i * 40.05
            o += poly([(x - 13, y), (x, y - 14), (x + 13, y), (x, y + 14)], "#efc15a" if i % 2 else "#2f7f80")
    o += '<rect x="44" y="44" width="1032" height="1512" fill="none" stroke="#f3d48c" stroke-width="5"/>'
    # stones scattered on the ground
    for x, y, s in ((470, 1290, 1.0), (560, 1306, 1.5), (632, 1282, .8), (520, 1258, .7), (96, 1330, 1.1), (1020, 1350, .9)):
        o += '<path d="M%.0f %.0f l%.0f %.0f l%.0f %.0f l%.0f %.0f l%.0f %.0f z" fill="#b9764a"/><path d="M%.0f %.0f l%.0f %.0f l%.0f %.0f z" fill="#e0ab74"/>' % (x - 26 * s, y, 10 * s, -24 * s, 26 * s, -6 * s, 20 * s, 18 * s, -14 * s, 16 * s, x - 16 * s, y - 24 * s, 26 * s, -6 * s, -12 * s, 18 * s)
    return o


def lines(x, y, dy, size, col, txt, font=HAND, anchor="start", more=""):
    return "".join(T(x, y + dy * i, size, t, col, font, anchor, more) for i, t in enumerate(txt))


def tomato_plant():
    o = '<path d="M40 640 H580" stroke="#6b5236" stroke-width="3"/>' + poly([(60, 640), (560, 640), (520, 700), (110, 700)], "#8a6a44", 'opacity=".55"')
    stem = [(310, 640), (302, 520), (318, 400), (300, 290), (316, 190), (308, 130)]
    o += '<path d="%s" stroke="#4d6b2e" stroke-width="13" fill="none" stroke-linejoin="round"/>' % wob(stem, 1)
    for k in range(7):                                                                     # roots
        a = 0.35 + k * 0.4
        o += '<path d="%s" stroke="#7a5a38" stroke-width="5" fill="none"/>' % wob([(310, 640), (310 + 50 * math.cos(a) * 1.2, 640 + 34 * math.sin(a) + 14), (310 + 110 * math.cos(a) * 1.3, 652 + 70 * math.sin(a))], 5)

    def leaf(x, y, a, L):
        s = '<g transform="translate(%.0f,%.0f) rotate(%.0f)"><path d="M0 0 H%.0f" stroke="#4d6b2e" stroke-width="5"/>' % (x, y, a, L)
        for f, w in ((.35, .26), (.62, .30), (.9, .24)):
            for sg in (-1, 1):
                s += '<path d="M%.0f 0 q%.0f %.0f %.0f %.0f q%.0f %.0f %.0f %.0f z" fill="%s" stroke="#33501f" stroke-width="2"/>' % (L * f, L * .02, sg * L * w * .7, L * .22, sg * L * w, -L * .02, -sg * L * w * .25, -L * .22, -sg * L * w, "#6f9440" if sg < 0 else "#5a7d33")
        return s + '<path d="M%.0f 0 q%.0f -26 %.0f 0 q%.0f 26 %.0f 0z" fill="#6f9440" stroke="#33501f" stroke-width="2"/></g>' % (L * .92, L * .15, L * .32, -L * .15, -L * .32)
    for x, y, a, L in ((304, 500, 200, 170), (316, 440, -18, 180), (306, 330, 205, 150), (308, 260, -30, 160), (314, 190, 215, 110), (308, 140, -60, 90)):
        o += leaf(x, y, a, L)
    for x, y, r, c in ((226, 430, 40, "#c63a22"), (400, 372, 44, "#c63a22"), (236, 260, 28, "#d9862c"), (392, 232, 22, "#8fa544"), (262, 400, 30, "#d4522a")):
        o += '<path d="M%d %d Q%d %d %d %d" stroke="#4d6b2e" stroke-width="5" fill="none"/><circle cx="%d" cy="%d" r="%d" fill="%s" stroke="#5a2314" stroke-width="2.500"/><ellipse cx="%.0f" cy="%.0f" rx="%.0f" ry="%.0f" fill="#fff" opacity=".35"/>' % (310, y - r - 30, x, y - r - 26, x, y - r, x, y, r, c, x - r * .35, y - r * .35, r * .26, r * .18)
        o += "".join('<path d="M%d %d l%.0f %.0f" stroke="#33501f" stroke-width="6"/>' % (x, y - r + 3, r * .55 * math.cos(q), r * .35 * math.sin(q)) for q in (.2, .9, 1.57, 2.2, 2.9))
    return o


def sea_view(w, h, sketch):
    """the island from the water; sketch: right of this x only the pencil lines are there"""
    o = '<defs><linearGradient id="ID_s" x1="0" y1="0" x2="0" y2="1"><stop offset="0" stop-color="#5f93a8"/><stop offset=".6" stop-color="#e9c98a"/><stop offset="1" stop-color="#e79a5a"/></linearGradient></defs>'
    o += '<rect width="%d" height="400" fill="url(#ID_s)"/>' % w
    for i in range(46):                                                                     # brush strokes of sky and sea
        y, x = R.uniform(10, 380), R.uniform(-60, w)
        o += '<path d="M%.0f %.0f q60 %.0f %.0f %.0f" stroke="%s" stroke-width="%.0f" fill="none" opacity=".35" stroke-linecap="round"/>' % (x, y, R.uniform(-14, 6), R.uniform(90, 190), R.uniform(-8, 8), R.choice(("#f4dca4", "#7fb0bd", "#f0b06c", "#dfe6d8")), R.uniform(8, 20))
    o += '<circle cx="250" cy="290" r="46" fill="#fbeab8"/><rect y="395" width="%d" height="%d" fill="#23606c"/>' % (w, h - 395)
    for i in range(70):
        y = R.uniform(405, h)
        o += '<path d="M%.0f %.0f h%.0f" stroke="%s" stroke-width="%.0f" opacity=".5" stroke-linecap="round"/>' % (R.uniform(-60, w), y, R.uniform(50, 150), R.choice(("#3f8790", "#1a4a57", "#79b3ae", "#e8b06a" if y < 520 else "#2f7480")), 4 + (y - 400) * .035)
    isl = [(330, 420), (380, 350), (450, 320), (500, 240), (560, 200), (620, 250), (690, 230), (770, 330), (840, 370), (880, 420)]
    o += poly(isl, "#3d4f3a") + poly([(500, 240), (560, 200), (620, 250), (600, 330), (520, 340)], "#5d6b45") + poly([(330, 420), (380, 350), (450, 320), (470, 380), (430, 420)], "#6d7a4a") + poly([(690, 230), (770, 330), (840, 370), (880, 420), (700, 420)], "#2d3c30")
    o += '<rect x="410" y="352" width="96" height="34" fill="#c9b48a"/><path d="M402 354 L458 330 L514 354Z" fill="#8f3a26"/>' + "".join('<rect x="%d" y="362" width="8" height="12" fill="#3a2a20"/>' % (418 + 18 * i) for i in range(5))
    o += '<path d="M300 430 C420 408 700 408 900 428 L900 442 L300 442Z" fill="#dcc08a"/>'
    # pencil part
    b = '<rect x="%d" width="%d" height="%d" fill="#e9e1cb"/>' % (sketch, w - sketch, h)
    b += '<path d="M%d 0 %s L%d %d L%d %d Z" fill="#e9e1cb"/>' % (sketch, "".join("L%.0f %.0f " % (sketch - R.uniform(4, 58), y) for y in range(0, h + 1, 26)), sketch, h, sketch + 30, h)
    g = '<g stroke="#5a5650" stroke-width="3" fill="none"><path d="%s"/><path d="%s"/><path d="M%d 396 H%d"/>' % (wob([p for p in isl if p[0] > sketch - 60], 2), wob([(690, 230), (720, 300), (700, 420)], 3), sketch - 20, w - 14)
    g += "".join('<path d="M%d %d l-24 34" opacity=".6"/>' % (720 + 12 * i, 300 + 9 * i) for i in range(9)) + '<path d="%s"/><path d="%s"/>' % (wob([(740, 500), (840, 500), (820, 530), (760, 530)], 2, True), wob([(790, 498), (790, 430), (826, 492)], 2)) + "".join('<path d="%s" opacity=".5"/>' % wob([(sketch + R.uniform(0, 90), y), (sketch + 60 + R.uniform(60, 110), y + 4)], 2) for y in range(560, h - 20, 26)) + "</g>"
    return o + b + g


def still_life():
    o = '<rect width="660" height="540" fill="#3a3a30"/><rect y="330" width="660" height="210" fill="#6d3f26"/>'
    for i in range(60):
        y = R.uniform(0, 540)
        o += '<path d="M%.0f %.0f q50 %.0f %.0f 0" stroke="%s" stroke-width="%.0f" opacity=".4" fill="none" stroke-linecap="round"/>' % (R.uniform(-60, 640), y, R.uniform(-10, 10), R.uniform(70, 150), R.choice(("#4d4c3a", "#2b2c26", "#565238") if y < 325 else ("#84502f", "#57311f", "#9a6238")), R.uniform(8, 18))
    o += '<path d="M60 540 L120 372 C260 350 420 356 560 380 L620 540Z" fill="#cfc4a4"/><path d="M200 540 L230 380 M380 540 L372 366 M520 540 L486 372" stroke="#a89c7c" stroke-width="7"/>'
    # teapot, loaf, tomatoes, spoon
    o += '<ellipse cx="215" cy="430" rx="110" ry="16" fill="#2a1c14" opacity=".5"/><path d="M130 300 C120 390 150 428 215 428 C280 428 310 390 300 300Z" fill="#33616f"/><path d="M150 300 C146 370 164 412 196 420 C160 400 158 350 164 300Z" fill="#7fb0b4"/><ellipse cx="215" cy="300" rx="86" ry="17" fill="#26495a"/><path d="M150 292 C156 262 274 262 280 292Z" fill="#33616f"/><circle cx="215" cy="256" r="12" fill="#201712"/><path d="M298 350 C346 340 340 290 372 276 L384 288 C362 310 366 372 300 388Z" fill="#2c5563"/><path d="M134 318 C70 306 74 396 140 396" stroke="#201712" stroke-width="13" fill="none"/>'
    o += '<ellipse cx="452" cy="446" rx="130" ry="16" fill="#2a1c14" opacity=".5"/><path d="M340 420 C336 362 384 340 456 340 C530 340 574 368 570 420 C566 446 344 446 340 420Z" fill="#b87436"/><path d="M356 392 C366 360 420 350 470 352" stroke="#e6b070" stroke-width="11" fill="none" stroke-linecap="round"/>' + "".join('<path d="M%d 352 q18 26 4 54" stroke="#6d3b1a" stroke-width="7" fill="none"/>' % x for x in (420, 466, 512))
    for x, y, r in ((330, 460, 34), (392, 478, 30)):
        o += '<circle cx="%d" cy="%d" r="%d" fill="#b8321f"/><circle cx="%d" cy="%d" r="%d" fill="#e2694a"/><path d="M%d %d l-12 -6 m12 6 l12 -7 m-12 7 v-12" stroke="#4a6a2c" stroke-width="5"/>' % (x, y, r, x - 10, y - 11, r // 3, x, y - r + 4)
    o += '<path d="M150 492 L250 470" stroke="#b9b8ac" stroke-width="8" stroke-linecap="round"/><ellipse cx="136" cy="495" rx="24" ry="12" transform="rotate(-12 136 495)" fill="#cfcec0"/>' + T(596, 520, 26, "7. koğuş", "#d8c9a0", "Segoe Script", "end")
    return o


def kilim():
    W, H = 1280, 800
    red, dark, cream, teal, ochre = "#8f2f25", "#33211d", "#dcc79a", "#2f5f63", "#c98b35"
    o = '<rect width="1280" height="800" fill="%s"/>' % red
    s = 20

    def cell(cx, cy, n, col):                                                               # stepped diamond like woven squares
        return poly([q for q in [(cx + sx * (n - k) * s, cy + sy * k * s) for sx, sy, ks in ((1, 1, range(n + 1)), (-1, 1, range(n, -1, -1)), (-1, -1, range(n + 1)), (1, -1, range(n, -1, -1))) for k in ks]], col)

    def steps(cx, cy, n, col):
        return "".join('<rect x="%.0f" y="%.0f" width="%.0f" height="%.0f" fill="%s"/>' % (cx - (n - k) * s, cy - (k + 1) * s, 2 * (n - k) * s, (2 * k + 2) * s, col) for k in range(n))
    o += '<rect x="0" y="0" width="1280" height="60" fill="%s"/><rect y="740" width="1280" height="60" fill="%s"/>' % (dark, dark)
    for x in range(0, 1280, 64):
        for y in (0, 740):
            o += poly([(x + 4, y + 56), (x + 32, y + 6), (x + 60, y + 56)], ochre if (x // 64) % 2 else teal)
    for x0 in (0, 1200):
        o += '<rect x="%d" y="60" width="80" height="680" fill="%s"/>' % (x0, cream)
        for y in range(66, 730, 68):
            o += steps(x0 + 40, y + 34, 1, red) + poly([(x0 + 6, y + 34), (x0 + 40, y + 4), (x0 + 74, y + 34), (x0 + 40, y + 64)], teal if (y // 68) % 2 else red) + '<rect x="%d" y="%d" width="20" height="20" fill="%s"/>' % (x0 + 30, y + 24, ochre)
    for i, cx in enumerate((280, 640, 1000)):
        for n, c in ((9, dark), (8, cream), (6, teal if i != 1 else ochre), (4, red), (2, cream)):
            o += steps(cx, 400, n, c)
        o += '<rect x="%d" y="390" width="20" height="20" fill="%s"/>' % (cx - 10, dark)
        for y in (130, 670):                                                                   # rams' horns
            for q in (-1, 1):
                o += '<path d="M%d %d h%d v%d h%d v%d" stroke="%s" stroke-width="16" fill="none"/>' % (cx + q * 150, y, q * -46, 34 if y < 400 else -34, q * 26, -16 if y < 400 else 16, cream)
    for cx in (460, 820):
        for y in (150, 650):
            o += steps(cx, y, 3, ochre) + steps(cx, y, 1, dark)
        o += steps(cx, 400, 2, teal)
    # weave
    o += "".join('<path d="M0 %d H1280" stroke="#1c100c" stroke-width="2.200" opacity=".28"/>' % y for y in range(0, 800, 10)) + "".join('<rect x="%d" y="0" width="5" height="800" fill="#f3e6c4" opacity=".045"/>' % x for x in range(0, 1280, 12))
    for i in range(16):                                                                     # bands of dye that came out differently
        o += '<rect y="%d" width="1280" height="%d" fill="%s" opacity="%.2f"/>' % (R.uniform(60, 740), R.uniform(8, 40), R.choice(("#000", "#fff")), R.uniform(.03, .08))
    return o


def dart():
    """G-324: a standard board in true size. The tile's disc (radius 345.5 px) is 208 mm on the wall, so K px are one millimetre:
    double ring 162-170 mm, treble ring 99-107 mm, outer bull 15.9 mm, bull 6.35 mm; 20 at the top, the numbers go round clockwise."""
    K = 345.5 / 208.0
    D0, D1, T0, T1, OB, BU = 162 * K, 170 * K, 99 * K, 107 * K, 15.9 * K, 6.35 * K
    o = '<circle cx="350" cy="350" r="349" fill="#1b1816"/>'
    nums = (20, 1, 18, 4, 13, 6, 10, 15, 2, 17, 3, 19, 7, 16, 8, 11, 14, 9, 12, 5)

    def seg(r0, r1, k, c):
        a, b = math.radians(18 * k - 99), math.radians(18 * k - 81)
        q = lambda r, t: "%.2f %.2f" % (350 + r * math.cos(t), 350 + r * math.sin(t))
        return '<path d="M%s A%.2f %.2f 0 0 1 %s L%s A%.2f %.2f 0 0 0 %sZ" fill="%s" stroke="#9a958a" stroke-width="2.200"/>' % (q(r1, a), r1, r1, q(r1, b), q(r0, b), r0, r0, q(r0, a), c)
    for k, n in enumerate(nums):
        e = k % 2
        o += seg(OB, D0, k, "#d8c79c" if e else "#231f1c") + seg(T0, T1, k, "#3e6a45" if e else "#a5352a") + seg(D0, D1, k, "#3e6a45" if e else "#a5352a")
        t = math.radians(18 * k - 90)
        o += T(round(350 + 315 * math.cos(t)), round(350 + 315 * math.sin(t) + 14), 40, str(n), "#e6dfca", "Bahnschrift")
    o += '<circle cx="350" cy="350" r="%.2f" fill="#3e6a45" stroke="#9a958a" stroke-width="2.200"/><circle cx="350" cy="350" r="%.2f" fill="#a5352a" stroke="#9a958a" stroke-width="2.200"/>' % (OB, BU)
    for i in range(70):                                                                     # old holes
        a, r = R.uniform(0, 6.28), D1 * math.sqrt(R.random())
        o += '<circle cx="%.0f" cy="%.0f" r="2.200" fill="#0b0908" opacity=".8"/>' % (350 + r * math.cos(a), 350 + r * math.sin(a))
    return o


def gammon():
    """the open board, two halves with the hinge in the middle"""
    o = '<rect width="900" height="900" fill="#5a3218"/>'
    for x0 in (30, 465):
        o += '<rect x="%d" y="30" width="405" height="840" fill="#a9713a"/>' % x0
        o += "".join('<path d="M%d %d q200 %d 405 0" stroke="#8d5a2b" stroke-width="3" fill="none" opacity=".6"/>' % (x0, y, R.randint(-9, 9)) for y in range(44, 866, 17))
        for i in range(6):
            x = x0 + i * 67.5
            for y, d in ((30, 1), (870, -1)):
                o += poly([(x + 4, y), (x + 63.5, y), (x + 33.7, y + d * 340)], ("#e4cd98", "#3b2013")[(i + (d > 0)) % 2], 'stroke="#2a170d" stroke-width="3"')
        o += poly([(x0 + 202, 390), (x0 + 252, 450), (x0 + 202, 510), (x0 + 152, 450)], "#e4cd98") + poly([(x0 + 202, 412), (x0 + 234, 450), (x0 + 202, 488), (x0 + 170, 450)], "#7d2b1f") + '<rect x="%d" y="30" width="405" height="840" fill="none" stroke="#2a170d" stroke-width="6"/>' % x0
    return o


# continents, roughly, on 1000 x 500 (degrees * 2.78); drawn once, used for the map and the globe
LAND = [
    [(40, 70), (120, 55), (220, 45), (300, 60), (330, 95), (300, 120), (285, 160), (250, 170), (240, 200), (215, 185), (205, 215), (240, 245), (225, 250), (180, 215), (155, 165), (130, 130), (90, 105), (45, 100)],
    [(335, 30), (400, 22), (430, 45), (400, 80), (365, 95), (345, 65)],
    [(235, 250), (275, 240), (310, 260), (345, 285), (395, 300), (385, 345), (350, 375), (320, 415), (305, 460), (285, 440), (288, 380), (270, 330), (240, 295)],
    [(475, 150), (520, 145), (560, 155), (600, 165), (625, 205), (640, 225), (670, 220), (640, 270), (615, 310), (605, 360), (575, 400), (545, 395), (530, 340), (520, 290), (480, 262), (445, 250), (440, 210)],
    [(470, 140), (465, 115), (490, 100), (480, 85), (510, 60), (560, 40), (600, 55), (680, 42), (760, 30), (860, 45), (960, 60), (985, 80), (930, 105), (900, 130), (880, 160), (850, 170), (845, 200), (815, 215), (800, 250), (785, 225), (765, 200), (740, 215), (725, 255), (700, 205), (660, 190), (640, 205), (610, 170), (580, 150), (560, 140), (545, 150), (520, 125), (505, 140), (490, 145)],
    [(790, 320), (830, 300), (870, 295), (900, 330), (905, 370), (870, 390), (830, 370), (795, 375)],
    [(770, 262), (800, 270), (790, 285), (772, 275)], [(815, 255), (840, 262), (835, 285), (815, 280)], [(860, 280), (900, 290), (890, 300), (865, 292)], [(440, 95), (455, 90), (462, 115), (445, 120)], [(890, 145), (905, 150), (890, 180), (880, 178)],
]


def land(sx, sy, dx, dy, cols, stroke):
    o = ""
    for i, pts in enumerate(LAND):
        q = []
        for a, b in zip(pts, pts[1:] + pts[:1]):
            q += [a, ((a[0] + b[0]) / 2 + R.uniform(-5, 5), (a[1] + b[1]) / 2 + R.uniform(-4, 4))]
        o += poly([(x * sx + dx, y * sy + dy) for x, y in q], cols[i % len(cols)], 'stroke="%s" stroke-width="2.500" stroke-linejoin="round"' % stroke)
    return o


def worldmap():
    o = '<rect width="900" height="600" fill="#d9c593"/><rect x="26" y="26" width="848" height="548" fill="#9fb5a2"/>'
    o += "".join('<path d="M%d 26 V574" stroke="#6f8878" stroke-width="1.500" opacity=".7"/>' % x for x in range(26, 875, 53)) + "".join('<path d="M26 %d H874" stroke="#6f8878" stroke-width="1.500" opacity=".7"/>' % y for y in range(26, 575, 55))
    o += land(.84, 1.0, 30, 66, ("#d8a860", "#e3d3a0", "#b9b06a", "#dba070", "#cdbb78", "#c98f5a"), "#5a432a")
    o += '<rect x="26" y="26" width="848" height="548" fill="none" stroke="#5a432a" stroke-width="5"/><rect x="14" y="14" width="872" height="572" fill="none" stroke="#5a432a" stroke-width="3"/>'
    o += '<rect x="282" y="34" width="336" height="52" fill="#e9dab0" stroke="#5a432a" stroke-width="3"/>' + T(450, 74, 40, "DÜNYA HARİTASI", "#5a2a1c", "Georgia", more='font-weight="bold" ' + NOFLEX % 306)
    o += '<g transform="translate(118,470)"><circle r="46" fill="#e9dab0" stroke="#5a432a" stroke-width="3"/>' + "".join(poly([(0, 0), (9 * math.cos(a + .8), 9 * math.sin(a + .8)), (52 * math.cos(a), 52 * math.sin(a))], "#7d2b1f" if i % 2 == 0 else "#5a432a") + poly([(0, 0), (9 * math.cos(a - .8), 9 * math.sin(a - .8)), (52 * math.cos(a), 52 * math.sin(a))], "#c9a25a") for i, a in enumerate([k * math.pi / 4 for k in range(8)])) + T(0, -56, 24, "K", "#5a432a", "Georgia") + "</g>"
    # hand-written
    o += '<circle cx="412" cy="452" r="15" fill="none" stroke="#b02a20" stroke-width="5"/><path d="M420 466 L446 500" stroke="#b02a20" stroke-width="4"/>' + T(424, 530, 32, "buradayız (galiba)", "#a5281e", HAND, "start", 'font-weight="bold"')
    o += '<path d="M412 436 C420 380 470 320 526 236" stroke="#b02a20" stroke-width="4" stroke-dasharray="10 9" fill="none"/>' + T(546, 252, 27, "ev", "#b02a20", HAND, "start")
    return o


def globe():
    o = '<rect width="1024" height="512" fill="#5f8a8e"/>' + "".join('<path d="M%d 0 V512" stroke="#3f666c" stroke-width="2"/>' % x for x in range(0, 1025, 64)) + "".join('<path d="M0 %d H1024" stroke="#3f666c" stroke-width="2"/>' % y for y in range(64, 512, 64))
    o += land(1.02, 1.0, 0, 8, ("#cfa35c", "#dcc88e", "#a8a45e", "#c98b58", "#c3b06a", "#b97f4c"), "#4a3826") + '<rect y="478" width="1024" height="34" fill="#e2dcc6"/><rect y="0" width="1024" height="26" fill="#e2dcc6"/>'
    return o


def record(name, c, c2, t1, t2):
    o = '<circle cx="120" cy="120" r="118" fill="%s"/><circle cx="120" cy="120" r="108" fill="none" stroke="%s" stroke-width="5"/>' % (c, c2)
    o += T(120, 74, 36, t1, c2, more=NOFLEX % min(150, 26 * len(t1))) + T(120, 178, 21, t2, c2, "Georgia", more=NOFLEX % min(160, 11 * len(t2))) + '<path d="M40 120 H86 M154 120 H200" stroke="%s" stroke-width="4"/><circle cx="120" cy="120" r="13" fill="#141210"/>' % c2
    return P.svg(name, o, c)


def pennant(name, c, c2, txt, extra=""):
    o = poly([(0, 0), (480, 100), (0, 200)], c) + '<rect width="26" height="200" fill="%s"/>' % c2 + '<path d="M26 14 L440 100 L26 186" stroke="%s" stroke-width="6" fill="none"/>' % c2
    return P.svg(name, o + T(46, 100 + 24, 66, txt, c2, anchor="start", more=NOFLEX % 235) + extra, c)


def note(name, bg, txt, col="#26356e", size=25, extra=""):
    y0 = 92 - 17 * (len(txt) - 1)
    return P.svg(name, lines(85, y0, 35, size, col, txt, anchor="middle") + extra, bg)


def seed(name, title, col, pic):
    return P.svg(name, '<rect x="8" y="8" width="144" height="204" fill="none" stroke="%s" stroke-width="4"/><rect x="8" y="8" width="144" height="46" fill="%s"/>' % (col, col) + T(80, 43, 29, title, "#f2e6c4", more=NOFLEX % 124) + pic + T(80, 202, 16, "tohum · 5 kuruş", "#3a2a1c", "Georgia"), "#e6d8ae")


def add(o):
    S = P.svg
    o.append(S("gala", gala(), "#b83a22"))
    # hand-written plan of the sportsman
    rows = (("Pzt", "100 mekik", "✓"), ("Sal", "50 şınav", "✓"), ("Çar", "Avluda 20 tur", "✓"), ("Per", "Gardiyandan kaçış", "x"), ("Cum", "Kütük taşıma", "✓"), ("Cmt", "Maç!", ""), ("Paz", "Dinlenme (yatak)", "✓✓"))
    b = T(220, 66, 42, "ANTRENMAN", "#8f2a1e", HAND, more=NOFLEX % 330) + '<path d="%s" stroke="#8f2a1e" stroke-width="5" fill="none"/>' % wob([(54, 84), (220, 88), (388, 82)], 3)
    for i, (d, t, m) in enumerate(rows):
        y = 146 + 58 * i
        b += T(28, y, 27, d, "#8f2a1e", HAND, "start") + T(96, y, 26, t, "#26356e", HAND, "start") + '<path d="M22 %d H418" stroke="#8fa3c4" stroke-width="1.500"/>' % (y + 14)
        for k, ch in enumerate(m):
            x = 398 - 26 * k
            b += '<path d="%s" stroke="%s" stroke-width="5" fill="none"/>' % ((wob([(x - 12, y - 12), (x - 3, y), (x + 14, y - 24)], 2), "#3f7a3a") if ch == "✓" else (wob([(x - 12, y - 24), (x + 12, y)], 2) + wob([(x + 12, y - 24), (x - 12, y)], 2), "#b02a20"))
    o.append(S("plan", b + T(220, 578, 27, "Hedef: çiti görmeden atlamak", "#8f2a1e", HAND, more=NOFLEX % 380), "#ece7d8"))
    # what is in the typewriter
    b = T(165, 62, 23, "KİLİT", "#222", "Courier New", more='font-weight="bold"') + T(165, 92, 17, "(roman)", "#222", "Courier New")
    for i, t in enumerate(("  1. Bölüm", "Kapı kilitliydi.", "", "  2. Bölüm", "Kapı hâlâ", "kilitliydi.", "", "  3. Bölüm", "Kaşığı buldu_")):
        b += T(44, 146 + 31 * i, 22, t.replace("  ", "&#160;&#160;"), "#24221f", "Courier New", "start", 'font-weight="bold"')
    o.append(S("typed", b, "#ebe6d6"))
    b = '<rect x="14" y="14" width="352" height="492" fill="none" stroke="#7d2b1f" stroke-width="7"/><rect x="26" y="26" width="328" height="468" fill="none" stroke="#7d2b1f" stroke-width="2"/>'
    b += T(190, 104, 62, "KOĞUŞ", "#7d2b1f", more=NOFLEX % 260) + T(190, 172, 62, "KONSERİ", "#7d2b1f", more=NOFLEX % 290)
    b += '<g transform="translate(190,258)"><path d="M-70 0 C-70 -44 -30 -52 0 -30 C30 -52 70 -44 70 0 C70 44 30 52 0 30 C-30 52 -70 44 -70 0Z" fill="none"/><path d="M-34 44 V-34 L46 -50 V26" stroke="#1f1a16" stroke-width="10" fill="none"/><ellipse cx="-50" cy="46" rx="22" ry="16" fill="#1f1a16"/><ellipse cx="30" cy="28" rx="22" ry="16" fill="#1f1a16"/></g>'
    b += T(190, 366, 32, "Bu gece · 3. ranza", "#1f1a16", "Georgia", more=NOFLEX % 270) + T(190, 418, 30, "Giriş serbest,", "#1f1a16", "Georgia") + T(190, 456, 30, "çıkış yasaktır.", "#7d2b1f", "Georgia", more='font-weight="bold"')
    o.append(S("handbill", b, "#e2cf9d"))
    o.append(S("worldmap", worldmap(), "#d9c593"))
    b = '<rect x="16" y="16" width="588" height="838" fill="none" stroke="#5a432a" stroke-width="4"/>' + T(310, 82, 58, "DOMATES", "#7d2b1f", "Georgia", more='font-weight="bold" letter-spacing="6"')
    b += '<g transform="translate(20,62) scale(.93,.90)">' + tomato_plant() + "</g>" + '<g transform="translate(500,560)"><circle r="54" fill="#c63a22" stroke="#5a2314" stroke-width="3"/><circle r="43" fill="#e07a52"/>' + "".join('<path d="M0 0 L%.0f %.0f" stroke="#c63a22" stroke-width="7"/><ellipse cx="%.0f" cy="%.0f" rx="7" ry="4.500" fill="#f3dc9a"/>' % (42 * math.cos(a), 42 * math.sin(a), 27 * math.cos(a + .52), 27 * math.sin(a + .52)) for a in [k * 1.047 for k in range(6)]) + "</g>"
    for x, y, tx, ty, t in ((226, 440, 52, 340, "meyve"), (476, 236, 500, 176, "yaprak"), (306, 580, 60, 566, "gövde"), (380, 700, 470, 720, "kök")):
        b += '<path d="M%d %d L%d %d" stroke="#5a432a" stroke-width="2.500"/>' % (x, y, tx + 36, ty + 6) + T(tx + 34, ty, 28, t, "#3a2a1c", "Georgia", more='font-style="italic"')
    b += T(310, 780, 26, "Günde bir su, haftada bir güzel söz.", "#3a2a1c", "Georgia", more='font-style="italic" ' + NOFLEX % 440) + T(310, 826, 27, "gizli bahçe: çatıda!", "#26356e", HAND)
    o.append(S("tomato", b, "#e6dab6"))
    o.append(S("islandpaint", sea_view(900, 680, 640), "#e9e1cb"))
    b = "".join('<path d="M24 %d H436" stroke="#3a3836" stroke-width="2"/>' % (y0 + 13 * k) for y0 in (44, 148) for k in range(5))
    for y0, ns in ((44, ((70, 26), (112, 13), (154, 39), (200, 0), (246, 13), (290, 26), (338, 39), (392, 20))), (148, ((64, 39), (110, 26), (150, 26), (196, 13), (250, 0), (300, 20)))):
        b += '<path d="M40 %d c-22 -14 -20 -46 2 -58 c14 -10 12 -30 2 -28 c-12 4 -8 40 -2 92" stroke="#1f1c1a" stroke-width="4" fill="none"/>' % (y0 + 46)
        for x, d in ns:
            b += '<ellipse cx="%d" cy="%d" rx="10" ry="7.500" transform="rotate(-20 %d %d)" fill="#1f1c1a"/><path d="M%d %d v-40 %s" stroke="#1f1c1a" stroke-width="3.500" fill="none"/>' % (x, y0 + d, x, y0 + d, x + 9, y0 + d - 2, "q14 8 10 20" if d % 26 else "")
    b += T(330, 118, 17, "la la laa", "#8f2a1e", HAND) + T(230, 258, 31, "devamını unuttum", "#8f2a1e", HAND) + T(230, 300, 25, "(ıslık çal)", "#8f2a1e", HAND)
    o.append(S("music", b, "#ebe4d0"))
    # the fish that got away
    b = '<g fill="none" stroke="#2a3b46" stroke-width="5">' + '<path d="M70 160 C120 80 270 74 350 150 L420 100 L410 210 L350 176 C280 246 120 240 70 160Z" fill="#9fb3b0"/><circle cx="116" cy="146" r="8" fill="#2a3b46"/><path d="M150 122 q22 38 0 78"/>' + "".join('<path d="M%d %d q14 12 0 24" stroke-width="3"/>' % (x, y) for x in range(180, 340, 32) for y in (128, 156, 184)) + '<path d="M210 96 L250 62 L290 104"/></g>'
    b += '<path d="M66 252 H420 M66 240 v24 M420 240 v24" stroke="#b02a20" stroke-width="4"/>' + T(240, 48, 30, "TUTTUĞUM BALIK", "#26356e", HAND) + T(240, 292, 28, "2 metre!", "#b02a20", HAND) + T(240, 320, 19, "(şahit: yok)", "#26356e", HAND)
    o.append(S("fish", b, "#e7e0cc"))
    o.append(S("kilim", kilim(), "#8f2f25"))
    o.append(S("dart", dart(), "#1b1816"))
    o.append(S("stilllife", still_life(), "#3a3a30"))
    # canvas with the cat, canvas with the window
    b = '<rect width="520" height="660" fill="#c98a3c"/>' + "".join('<path d="M%.0f %.0f q40 %.0f %.0f 0" stroke="%s" stroke-width="%.0f" opacity=".45" fill="none" stroke-linecap="round"/>' % (R.uniform(-40, 500), R.uniform(0, 660), R.uniform(-20, 20), R.uniform(60, 130), R.choice(("#e0a851", "#b06f2c", "#d8b26a")), R.uniform(10, 22)) for _ in range(50))
    b += '<path d="M130 660 C96 470 130 380 190 350 C168 300 164 230 176 168 L232 220 C262 206 300 206 328 220 L384 168 C396 232 392 300 368 350 C432 390 452 500 420 660Z" fill="#26201e"/><path d="M150 640 C130 500 160 420 200 384" stroke="#4a4240" stroke-width="16" fill="none" opacity=".7"/><ellipse cx="236" cy="282" rx="24" ry="19" fill="#dcc24a"/><ellipse cx="326" cy="282" rx="24" ry="19" fill="#dcc24a"/><ellipse cx="236" cy="282" rx="6" ry="17" fill="#141010"/><ellipse cx="326" cy="282" rx="6" ry="17" fill="#141010"/><path d="M268 316 h26 l-13 14z" fill="#c07a6a"/><path d="M281 330 q-14 18 -30 8 M281 330 q14 18 30 8" stroke="#c07a6a" stroke-width="4" fill="none"/><path d="M210 320 l-90 -14 M210 332 l-88 14 M352 320 l90 -14 M352 332 l88 14" stroke="#e8dcc0" stroke-width="3"/><path d="M190 420 q90 56 180 0 l-4 26 q-86 46 -172 0z" fill="#8f2a1e"/><circle cx="281" cy="466" r="17" fill="#e0b848"/>'
    o.append(S("canvas1", b, "#c98a3c"))
    b = '<rect width="540" height="420" fill="#4d5a5c"/><rect x="110" y="60" width="320" height="250" fill="#f0c873"/><circle cx="330" cy="150" r="42" fill="#fbeab8"/><path d="M110 310 V230 C180 190 240 250 300 220 C360 200 400 230 430 220 V310Z" fill="#2f6068"/>' + "".join('<rect x="%d" y="50" width="15" height="270" fill="#1d1f20"/>' % x for x in (156, 214, 272, 330, 388)) + '<rect x="96" y="46" width="348" height="278" fill="none" stroke="#2a2f30" stroke-width="22"/><path d="M130 420 L180 334 H420 L500 420Z" fill="#d9b66a" opacity=".5"/>'
    b += "".join('<path d="M%.0f %.0f h%.0f" stroke="%s" stroke-width="%.0f" opacity=".3" stroke-linecap="round"/>' % (R.uniform(-30, 500), R.choice((R.uniform(0, 40), R.uniform(345, 420))), R.uniform(40, 120), R.choice(("#64757a", "#37434a")), R.uniform(8, 16)) for _ in range(40))
    o.append(S("canvas2", b, "#4d5a5c"))
    o.append(S("gammon", gammon(), "#5a3218"))
    o.append(S("globe", globe(), "#5f8a8e"))
    rom = ("XII", "I", "II", "III", "IIII", "V", "VI", "VII", "VIII", "IX", "X", "XI")
    b = '<circle cx="210" cy="210" r="208" fill="#e9e0c4"/><circle cx="210" cy="210" r="196" fill="none" stroke="#3a2a1c" stroke-width="3"/><circle cx="210" cy="210" r="122" fill="none" stroke="#3a2a1c" stroke-width="2"/>'
    for k in range(60):
        a = k * math.pi / 30
        b += '<path d="M%.1f %.1f L%.1f %.1f" stroke="#2a1d14" stroke-width="%d"/>' % (210 + 196 * math.sin(a), 210 - 196 * math.cos(a), 210 + (180 if k % 5 == 0 else 187) * math.sin(a), 210 - (180 if k % 5 == 0 else 187) * math.cos(a), 5 if k % 5 == 0 else 2)
    b += "".join('<g transform="rotate(%d 210 210)">' % (30 * k) + T(210, 78, 44, n, "#1d1410", "Georgia", more='font-weight="bold"') + "</g>" for k, n in enumerate(rom)) + '<circle cx="210" cy="210" r="44" fill="none" stroke="#a9853c" stroke-width="5"/>' + T(210, 296, 17, "GERİ KALIR", "#5a432a", "Georgia")
    o.append(S("wclock", b, "#d9cfb2"))
    o.append(record("rec1", "#a5352a", "#f0dcaa", "TAŞ", "Türküler"))
    o.append(record("rec2", "#2f6468", "#f0dcaa", "BOZLAK", "A yüzü çizik"))
    o.append(record("rec3", "#d19a35", "#3a1f14", "OYUN", "Hızlı çalınız"))
    # chalk board of the tea house
    b = T(200, 74, 52, "ÇAY OCAĞI", "#e9e6da", HAND, more=NOFLEX % 320) + '<path d="%s" stroke="#d9b85a" stroke-width="5" fill="none"/>' % wob([(46, 96), (200, 100), (354, 94)], 3)
    for i, (t, p) in enumerate((("Çay", "2 düğme"), ("Demli çay", "3 düğme"), ("Zar atmak", "1 düğme"), ("Zar tutmak", "YASAK"))):
        b += T(34, 168 + 62 * i, 32, t, "#e4e0d2", HAND, "start") + T(368, 168 + 62 * i, 30, p, "#d9b85a" if i < 3 else "#d9826a", HAND, "end")
    b += T(200, 442, 34, "VERESİYE YOK", "#e9e6da", HAND, more=NOFLEX % 300) + T(200, 494, 27, "(Hamdi hariç)", "#9fc0b8", HAND) + "".join('<path d="M%.0f %.0f q60 -14 %.0f 4" stroke="#fff" stroke-width="%.0f" opacity=".05" fill="none"/>' % (R.uniform(0, 260), R.uniform(20, 520), R.uniform(90, 160), R.uniform(16, 40)) for _ in range(18))
    o.append(S("chalk", b, "#28332e"))
    b = T(160, 48, 30, "KÜTÜPHANE", "#7d2b1f", more=NOFLEX % 210) + lines(160, 92, 38, 24, "#26356e", ("Kitap ödünç verilir.", "Sonunu anlatan", "mutfağa yazılır."), anchor="middle") + '<path d="M60 200 h200" stroke="#7d2b1f" stroke-width="4"/>'
    o.append(S("liblist", b, "#e6dfca"))
    o.append(S("model", T(160, 58, 38, "MODEL ARANIYOR", "#8f2a1e", HAND, more=NOFLEX % 270) + lines(160, 110, 38, 25, "#2b2622", ("Kıpırdamayan biri.", "Ücret: portresi."), anchor="middle") + scribble(80, 176, 240, 204, 9, "#2f6468", 5), "#e9e2d0"))
    b = '<rect width="1100" height="110" fill="#e6dfcc"/>' + "".join(T(x, 80, 70, t, "#8f2a1e", more=NOFLEX % 380) for x, t in ((275, "M/V UMUT"), (825, "ADA LİMANI")))
    o.append(S("buoy", b, "#e6dfcc"))
    o.append(S("knots", T(350, 64, 52, "DENİZCİ DÜĞÜMLERİ", "#33211a", more=NOFLEX % 560), "#c9ab6e"))
    o.append(S("plaklar", T(200, 80, 76, "PLAKLAR", "#33211a", more=NOFLEX % 300), "#c2a066"))
    o.append(pennant("pen1", "#a5352a", "#efe2b8", "KOĞUŞSPOR"))
    o.append(pennant("pen2", "#2c5566", "#e8c860", "ŞAMPİYON"))
    o.append(pennant("pen3", "#3d6b45", "#efe2b8", "2. OLDUK"))
    o.append(note("note1", "#e8d98f", ("Nöbet", "değişimi", "22.00")))
    o.append(note("note2", "#dfe2cf", ("Tünel?", "Roket?"), "#26356e", 30, '<path d="%s" stroke="#b02a20" stroke-width="6" fill="none"/>' % wob([(38, 64), (134, 66)], 3)))
    o.append(note("note3", "#e9c6a0", ("Anahtar", "kimde??"), "#8f2a1e", 30))
    o.append(note("note4", "#e8d98f", ("Ekmek", "teknesi", "salı günü")))
    # plan of the building
    b = '<g stroke="#e3ecec" stroke-width="4" fill="none"><rect x="30" y="50" width="300" height="170"/><path d="M30 112 H330 M30 158 H330"/>' + "".join('<path d="M%d 50 V112 M%d 158 V220"/>' % (30 + 66 * k, 30 + 66 * k) for k in range(1, 5)) + '</g><path d="M40 135 H200" stroke="#f0c04a" stroke-width="6" stroke-dasharray="12 8"/>' + T(262, 143, 30, "?", "#f0c04a", HAND) + T(180, 36, 27, "KOĞUŞ PLANI", "#e3ecec", HAND) + T(180, 256, 24, "duvar 40 cm · kaşık 1", "#e3ecec", HAND)
    b += "".join('<path d="M0 %d H360" stroke="#fff" stroke-width="1" opacity=".18"/>' % y for y in range(0, 270, 18)) + "".join('<path d="M%d 0 V270" stroke="#fff" stroke-width="1" opacity=".18"/>' % x for x in range(0, 360, 18))
    o.append(S("blueplan", b, "#2c5a78"))
    b = T(130, 44, 30, "KAŞIK SIKINTISI", "#1d1d1d", more=NOFLEX % 230) + '<path d="M14 58 H246" stroke="#222" stroke-width="2"/><rect x="16" y="70" width="120" height="110" fill="#8b867a"/><path d="M40 164 L100 96" stroke="#e0dac8" stroke-width="7"/><ellipse cx="106" cy="90" rx="17" ry="11" transform="rotate(-48 106 90)" fill="#e0dac8"/>'
    b += "".join('<rect x="%d" y="%d" width="%d" height="3.600" fill="#4b473f" opacity=".75"/>' % (x, y, w * (R.uniform(.5, .8) if R.random() < .15 else 1)) for x, y0, w in ((146, 74, 98), (16, 194, 228)) for y in range(y0, 178 if x > 100 else 326, 10))
    o.append(S("clip", b, "#d8d0b8"))
    o.append(S("stk1", '<rect x="7" y="7" width="186" height="126" fill="none" stroke="#f2e6c4" stroke-width="5"/>' + T(100, 70, 50, "LİMAN", "#f2e6c4") + T(100, 114, 34, "OTELİ", "#e9c34a"), "#8f2a1e"))
    o.append(S("stk2", '<circle cx="100" cy="66" r="42" fill="#f0c873"/><path d="M0 96 q25 -14 50 0 t50 0 t50 0 t50 0 V140 H0Z" fill="#23606c"/>' + T(100, 132, 30, "GÜNEY HATTI", "#f2e6c4", more=NOFLEX % 176), "#d9782f"))
    o.append(S("stk3", '<rect x="6" y="6" width="188" height="128" fill="none" stroke="#a5281e" stroke-width="6"/>' + T(100, 62, 42, "DİKKAT", "#a5281e") + T(100, 110, 36, "KAŞIK VAR", "#1d1d1d", more=NOFLEX % 160), "#ebe4d2"))
    o.append(seed("seed1", "DOMATES", "#a5352a", '<circle cx="80" cy="124" r="44" fill="#c63a22"/><ellipse cx="64" cy="108" rx="12" ry="8" fill="#f0a080"/><path d="M80 86 l-24 -8 m24 8 l24 -8 m-24 8 v-18" stroke="#3f6a2a" stroke-width="7"/>'))
    o.append(seed("seed2", "BİBER", "#3f6a3f", '<path d="M60 84 C40 130 70 176 104 184 C96 150 110 120 100 84Z" fill="#4f8a3a"/><path d="M68 90 C56 124 70 150 86 164" stroke="#a5cf7a" stroke-width="7" fill="none"/><path d="M80 86 q-4 -18 12 -24" stroke="#2f4f22" stroke-width="8" fill="none"/>'))
    o.append(seed("seed3", "NANE", "#2f6468", "".join('<path d="M80 %d q%d -34 %d -6 q%d 26 %d 6z" fill="#5f9a4a" stroke="#2f5a2a" stroke-width="2"/>' % (y, d * 24, d * 50, -d * 14, -d * 50) for y in (104, 134, 164) for d in (-1, 1)) + '<path d="M80 74 V184" stroke="#2f5a2a" stroke-width="5"/>'))
    o.append(S("cupplate", T(120, 40, 32, "AVLU KUPASI", "#33211a", more=NOFLEX % 200) + T(120, 76, 28, "ikinci sayılır", "#33211a", "Georgia"), "#c9a24a"))
    o.append(S("boya", '<rect x="5" y="5" width="230" height="80" fill="none" stroke="#2c5566" stroke-width="5"/>' + T(120, 62, 48, "BOYALAR", "#2c5566", more=NOFLEX % 190), "#e2dcc8"))
    o.append(seed("seed4", "KABAK", "#b06a24", '<path d="M34 112 C28 170 132 170 126 112 C130 78 100 78 94 88 C88 78 72 78 66 88 C60 78 30 78 34 112Z" fill="#d9822d"/><path d="M66 88 C52 110 56 140 68 154 M94 88 C108 110 104 140 92 154 M80 84 V156" stroke="#a5571a" stroke-width="4" fill="none"/><path d="M80 84 q-2 -16 12 -20" stroke="#4a6a2c" stroke-width="8" fill="none"/>'))
    o.append(seed("seed5", "AYÇİÇEĞİ", "#3f5f7a", "".join('<ellipse cx="80" cy="82" rx="9" ry="20" transform="rotate(%d 80 118)" fill="#e2ad2c"/>' % (24 * k) for k in range(15)) + '<circle cx="80" cy="118" r="22" fill="#4a2c18"/><path d="M80 164 V186" stroke="#4a6a2c" stroke-width="6"/>'))
    o.append(S("label4", '<rect y="14" width="400" height="102" fill="#5d6b34"/>' + "".join('<ellipse cx="%d" cy="64" rx="17" ry="25" fill="#26301a"/><circle cx="%d" cy="44" r="5" fill="#a5352a"/>' % (x, x) for x in (44, 88, 356)) + T(222, 84, 58, "ZEYTİN", "#f2e6c4", more=NOFLEX % 200), "#e7d9ae"))
    o.append(S("label5", '<rect y="14" width="400" height="102" fill="#d3a53a"/><rect y="30" width="400" height="70" fill="#7d2b1f"/>' + T(200, 86, 58, "TAHİN HELVASI", "#f2e6c4", more=NOFLEX % 330), "#e7d9ae"))
    o.append(S("label6", '<rect y="14" width="400" height="102" fill="#8a4a1c"/><path d="M52 40 h52 c-4 20 -14 24 -14 36 c0 10 8 14 8 22 h-40 c0 -8 8 -12 8 -22 c0 -12 -10 -16 -14 -36z" fill="#d9682e" stroke="#f2e6c4" stroke-width="4"/>' + T(236, 86, 62, "ADA ÇAYI", "#f2e6c4", more=NOFLEX % 220), "#e7d9ae"))
