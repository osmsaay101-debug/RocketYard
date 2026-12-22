"""
G-47, G-60: every printed or drawn paper in the cells (posters, drawings, photos, calendar, newspaper, cards, clock face, paintings, rug, boards) on one 4096 sheet.
Written as a page and photographed by headless Edge -> SourceArt/Art/DormIsland/Textures/T_Dorm_CellDecor_Papers.png
(only a source for the bake in build_dorm_cell_decor_g47.py, it is not imported). TILES: name -> x, y, width, height in pixels from the top left.

  blender -b --python Tools/Blender/build_dorm_cell_papers_g47.py      (or any python)
"""
import os
import random
import subprocess
import tempfile
import time

HERE = os.path.dirname(os.path.abspath(__file__))
PNG = os.path.normpath(os.path.join(HERE, "..", "..", "SourceArt", "Art", "DormIsland", "Textures", "T_Dorm_CellDecor_Papers.png"))
EDGE = r"C:\Program Files (x86)\Microsoft\Edge\Application\msedge.exe"
SHEET = 4096
TILES = {
    "travel": (0, 0, 560, 800), "ball": (570, 0, 560, 800), "film": (1140, 0, 560, 800), "rules": (1710, 0, 338, 480), "clock": (1710, 490, 200, 200),
    "calendar": (0, 810, 400, 560), "rocket": (410, 810, 560, 400), "island": (980, 810, 480, 340), "news": (1470, 810, 430, 600),
    "tally": (410, 1220, 400, 300), "chess": (820, 1220, 400, 400), "photo1": (0, 1380, 190, 230), "photo2": (200, 1380, 190, 230),
    "photo3": (0, 1620, 190, 230), "photo4": (200, 1620, 190, 230), "face": (410, 1530, 300, 400), "letter": (720, 1630, 420, 300),
    "card1": (1230, 1420, 110, 160), "card2": (1350, 1420, 110, 160), "card3": (1470, 1420, 110, 160), "card4": (1590, 1420, 110, 160), "cardb": (1710, 1420, 110, 160),
    "label1": (1230, 1600, 400, 130), "label2": (1230, 1740, 400, 130), "label3": (1640, 1600, 400, 130), "book": (1640, 1740, 200, 290),
    # G-60
    "gala": (2060, 0, 1120, 1600), "plan": (3190, 0, 440, 620), "typed": (3640, 0, 330, 440), "handbill": (3640, 450, 380, 520), "worldmap": (3190, 980, 900, 600),
    "tomato": (2060, 1610, 620, 870), "islandpaint": (2690, 1610, 900, 680), "music": (3600, 1610, 460, 330), "fish": (3600, 1950, 480, 330),
    "kilim": (0, 2060, 1280, 800), "dart": (1290, 2060, 700, 700), "stilllife": (2690, 2300, 660, 540), "canvas1": (3360, 2300, 520, 660), "canvas2": (2810, 2850, 540, 420),
    "gammon": (0, 2870, 900, 900), "globe": (910, 2870, 1024, 512), "wclock": (2060, 2490, 420, 420), "rec1": (2060, 2920, 240, 240), "rec2": (2310, 2920, 240, 240), "rec3": (2560, 2920, 240, 240),
    "chalk": (3360, 2970, 400, 540), "liblist": (3770, 2970, 320, 230), "model": (3770, 3210, 320, 230), "buoy": (910, 3390, 1100, 110), "knots": (910, 3510, 700, 90), "plaklar": (1620, 3510, 400, 110),
    "pen1": (910, 3630, 480, 200), "pen2": (1400, 3630, 480, 200), "pen3": (910, 3840, 480, 200), "note1": (2060, 3170, 170, 170), "note2": (2240, 3170, 170, 170), "note3": (2420, 3170, 170, 170), "note4": (2600, 3170, 170, 170),
    "blueplan": (2060, 3350, 360, 270), "clip": (2430, 3350, 260, 340), "stk1": (2700, 3350, 200, 140), "stk2": (2910, 3350, 200, 140), "stk3": (3120, 3350, 200, 140),
    "seed1": (2700, 3500, 160, 220), "seed2": (2870, 3500, 160, 220), "seed3": (3040, 3500, 160, 220), "cupplate": (2060, 3630, 240, 90), "boya": (3220, 3520, 240, 90),
    "label4": (2060, 3730, 400, 130), "label5": (2470, 3730, 400, 130), "label6": (2880, 3730, 400, 130), "seed4": (3480, 3520, 160, 220), "seed5": (3650, 3520, 160, 220),
}
R = random.Random(7)


def svg(name, body, bg="#e8dcc0", extra=""):
    x, y, w, h = TILES[name]
    body = body.replace("ID_", name + "_")                                                # names inside one drawing must be its own
    return '<svg style="position:absolute;left:%dpx;top:%dpx" width="%d" height="%d" viewBox="0 0 %d %d"><rect width="100%%" height="100%%" fill="%s"/>%s</svg>' % (x, y, w, h, w, h, bg, body)


def T(x, y, s, txt, fill="#222", font="Impact", anchor="middle", more=""):
    return '<text x="%s" y="%s" font-size="%s" font-family="%s" fill="%s" text-anchor="%s" %s>%s</text>' % (x, y, s, font, fill, anchor, more, txt)


def wob(pts, amp=3, close=False):
    """a hand-drawn line"""
    d = ""
    for i, (x, y) in enumerate(pts):
        x, y = x + R.uniform(-amp, amp), y + R.uniform(-amp, amp)
        d += ("M%.1f %.1f" if i == 0 else "L%.1f %.1f") % (x, y)
    return d + ("Z" if close else "")


def scribble(x0, y0, x1, y1, step, col, w=4, op=0.75):
    pts, y, k = [], y0, 0
    while y < y1:
        pts += [(x0 if k % 2 else x1, y)]
        y += step
        k += 1
    return '<path d="%s" stroke="%s" stroke-width="%s" fill="none" opacity="%s" stroke-linejoin="round"/>' % (wob(pts, step * 0.5), col, w, op)


def photo(name, scene, cap):
    return svg(name, '<g transform="translate(14,14)"><svg width="162" height="160" viewBox="0 0 162 160">%s</svg></g>' % scene + T(95, 208, 22, cap, "#333", "Segoe Script"), "#ece6d6")


def person(x, y, s, c, h="#2a211a"):
    return '<g transform="translate(%s,%s) scale(%s)"><path d="M-26 70 C-28 24 -14 16 0 16 C14 16 28 24 26 70Z" fill="%s"/><circle r="14" fill="#c9a27c"/><path d="M-15 -2 C-15 -20 15 -20 15 -2 C10 -10 -8 -11 -15 -2Z" fill="%s"/></g>' % (x, y, s, c, h)


def page():
    import math
    o = []
    # 1 travel poster
    rays = "".join('<path d="M280 300 L%d %d L%d %d Z" fill="#f3c566" opacity="0.55"/>' % (280 + 900 * c, 300 + 900 * s, 280 + 900 * c2, 300 + 900 * s2)
                   for c, s, c2, s2 in [(__import__("math").cos(a), __import__("math").sin(a), __import__("math").cos(a + .13), __import__("math").sin(a + .13)) for a in [i * .2618 for i in range(24)]])
    o.append(svg("travel", rays + '<circle cx="280" cy="300" r="92" fill="#f7e3a1"/><rect y="392" width="560" height="260" fill="#1f6f78"/>'
                 + "".join('<path d="M%d %d q20 -9 40 0 t40 0" stroke="#7fc0b8" stroke-width="4" fill="none"/>' % (R.randint(-20, 500), R.randint(405, 640)) for _ in range(26))
                 + '<path d="M330 420 C380 372 470 360 560 380 L560 440 L330 440Z" fill="#20413a"/><path d="M455 380 C450 330 456 300 470 262" stroke="#17302b" stroke-width="10" fill="none"/>'
                 + "".join('<path d="M470 262 q%d %d %d %d q%d %d %d %d" fill="#17302b"/>' % (dx * .5, dy - 22, dx, dy, -dx * .5, -dy * .2 - 12, -dx, -dy) for dx, dy in ((70, 20), (-72, 18), (52, -26), (-50, -28), (26, 54), (-34, 52)))
                 + '<path d="M90 520 L270 520 L236 566 L118 566Z" fill="#7d2b1f"/><path d="M178 510 L178 372 L262 505Z" fill="#f2ead6"/><path d="M168 510 L168 396 L104 505Z" fill="#e2d5b6"/>'
                 + '<rect y="652" width="560" height="148" fill="#7d2b1f"/>' + T(280, 82, 74, "ÖZGÜRLÜK", "#7d2b1f") + T(280, 722, 52, "DENİZİN ÖTESİNDE", "#f2ead6") + T(280, 772, 26, "Güney Hattı Vapurları · Her Cumartesi", "#f3c566", "Georgia"), "#e9a34a"))
    # 2 football
    o.append(svg("ball", '<path d="M0 560 L560 470 L560 800 L0 800Z" fill="#2f5a35"/><path d="M0 610 L560 512" stroke="#dfe3cf" stroke-width="6"/><g fill="#1e2a2c"><circle cx="300" cy="222" r="44"/><path d="M262 262 L346 268 L372 330 L440 300 L452 330 L366 384 L340 356 L338 440 L262 436 L262 350 L196 392 L142 330 L164 306 L200 340Z" fill="#b5342a"/><path d="M262 436 L338 440 L352 510 L300 512 L292 480 L250 520 L222 490Z" fill="#efe7d2"/><path d="M222 490 L250 520 L176 604 L120 624 L112 600 L150 580Z"/><path d="M300 510 L352 508 L402 580 L470 560 L480 584 L392 628Z"/></g>'
                 '<text x="300" y="400" font-size="84" font-family="Impact" fill="#efe7d2" text-anchor="middle">9</text><g transform="translate(494,520)"><circle r="40" fill="#f2ead6" stroke="#222" stroke-width="3"/><path d="M0 -16 L15 -5 L9 13 L-9 13 L-15 -5Z" fill="#222"/><path d="M0 -16V-40M15 -5L37 -14M9 13L23 32M-9 13L-23 32M-15 -5L-37 -14" stroke="#222" stroke-width="3"/></g>'
                 + T(280, 118, 104, "KOĞUŞSPOR", "#b5342a") + T(280, 716, 50, "BÜYÜK AVLU KUPASI", "#f2ead6") + T(280, 768, 34, "Pazar 15.00 · Ada Sahası", "#e9c34a", "Bahnschrift"), "#e3d3a4"))
    # 3 film
    bars = "".join('<rect x="%d" y="0" width="20" height="800" fill="#0c0f14"/>' % x for x in range(24, 560, 86))
    o.append(svg("film", '<circle cx="380" cy="230" r="120" fill="#e8dca6"/><circle cx="345" cy="205" r="20" fill="#d8c98c"/><circle cx="412" cy="262" r="28" fill="#d8c98c"/><path d="M0 560 C120 500 200 540 300 500 C400 470 480 510 560 480 L560 800 L0 800Z" fill="#0c1218"/><g fill="#05070a"><circle cx="230" cy="372" r="28"/><path d="M196 402 L262 402 L300 470 L286 480 L254 446 L256 500 L300 584 L276 594 L226 520 L190 600 L164 590 L200 494 L194 446 L150 474 L140 458Z"/></g>'
                 + '<g opacity="0.9">' + bars + "</g>"
                 + '<rect y="610" width="560" height="190" fill="#8f1f1a"/>' + T(280, 706, 104, "SON FİRAR", "#f0e2b8") + T(280, 762, 32, "Dönüşü olmayan gece · Yakında sinemalarda", "#f0e2b8", "Georgia", more='textLength="500" lengthAdjust="spacingAndGlyphs"'), "#2b4a5c"))
    # 4 rules
    rules = ["Sayım sabah 07.00'de yapılır.", "Yatağını topla, koğuşu temiz tut.", "Gece 22.00'den sonra ses yok.", "Duvara yazı yazmak yasaktır.", "Radyo cezası: üç gün tekne işi.", "Kaşıklar sayılıdır. Hepsi."]
    o.append(svg("rules", '<rect x="12" y="12" width="314" height="456" fill="none" stroke="#7b1d18" stroke-width="5"/>' + T(169, 66, 40, "KOĞUŞ", "#7b1d18") + T(169, 106, 34, "KURALLARI", "#7b1d18")
                 + "".join(T(30, 156 + 42 * i, 17, "%d. %s" % (i + 1, t), "#222", "Courier New", "start", 'font-weight="bold" textLength="%d" lengthAdjust="spacingAndGlyphs"' % min(280, 9 * len(t) + 26)) for i, t in enumerate(rules))
                 + '<g transform="translate(250,424) rotate(-14)"><circle r="34" fill="none" stroke="#2b4a8c" stroke-width="4" opacity=".7"/>' + T(0, 6, 15, "MÜDÜRLÜK", "#2b4a8c", "Arial Black", more='opacity=".75" textLength="58" lengthAdjust="spacingAndGlyphs"') + "</g>"
                 + '<path d="M40 440 q20 -30 36 0 t40 -6 t44 4" stroke="#1c2c6a" stroke-width="3" fill="none"/>', "#e6dfca"))
    # clock face
    o.append(svg("clock", '<circle cx="100" cy="100" r="97" fill="#ece5cf"/>' + "".join(T(100 + 74 * math.sin(k * math.pi / 6), 111 - 74 * math.cos(k * math.pi / 6), 30, str(k), "#1d1d1d", "Georgia") for k in range(1, 13))
                 + '<path d="M100 100 L62 74" stroke="#111" stroke-width="7"/><path d="M100 100 L128 44" stroke="#111" stroke-width="5"/><path d="M100 100 L100 150" stroke="#b5342a" stroke-width="2.5"/><circle cx="100" cy="100" r="7" fill="#111"/>', "#d9cfb2"))
    # calendar: December, starts on a Tuesday; the days that are over are crossed out
    c = '<rect width="400" height="150" fill="#2c5f73"/><path d="M0 150 L120 60 L190 120 L280 40 L400 150Z" fill="#173b48"/><circle cx="330" cy="40" r="22" fill="#eadf b8"/>'.replace("#eadf b8", "#eadfb8") + T(200, 208, 50, "ARALIK", "#9a2a20")
    for i, d in enumerate(("Pzt", "Sal", "Çar", "Per", "Cum", "Cmt", "Paz")):
        c += T(38 + 54 * i, 248, 21, d, "#9a2a20" if i == 6 else "#333", "Bahnschrift")
    for n in range(1, 32):
        i, r = (n) % 7, (n) // 7
        x, y = 38 + 54 * i, 292 + 54 * r
        c += T(x, y, 30, str(n), "#9a2a20" if i == 6 else "#222", "Georgia")
        if n < 22:
            c += '<path d="%s" stroke="#b02a20" stroke-width="4" fill="none" opacity=".85"/><path d="%s" stroke="#b02a20" stroke-width="4" fill="none" opacity=".85"/>' % (wob([(x - 17, y - 27), (x + 17, y + 5)]), wob([(x + 17, y - 27), (x - 17, y + 5)]))
        elif n == 26:
            c += '<ellipse cx="%d" cy="%d" rx="25" ry="22" stroke="#1c2c8a" stroke-width="4" fill="none"/>' % (x, y - 10)
    o.append(svg("calendar", c, "#eee7d6"))
    # crayon rocket
    b = scribble(20, 330, 540, 392, 9, "#3f7a3a", 7) + scribble(230, 130, 330, 290, 8, "#b9b9b9", 7, 0.8)
    b += '<path d="%s" stroke="#333" stroke-width="5" fill="none"/>' % wob([(225, 295), (225, 130), (278, 40), (332, 130), (332, 295)], 3, True)
    b += '<path d="%s" stroke="#c0392b" stroke-width="7" fill="none"/>' % wob([(230, 128), (278, 44), (328, 128)], 4, True) + scribble(250, 80, 310, 126, 8, "#c0392b", 6)
    b += '<path d="%s" stroke="#c0392b" stroke-width="6" fill="#c0392b" fill-opacity=".6"/><path d="%s" stroke="#c0392b" stroke-width="6" fill="#c0392b" fill-opacity=".6"/>' % (wob([(224, 230), (176, 312), (226, 292)], 3, True), wob([(333, 230), (382, 312), (332, 292)], 3, True))
    b += '<circle cx="278" cy="178" r="25" fill="#8fc7e8" stroke="#333" stroke-width="5"/>' + scribble(246, 300, 312, 372, 9, "#e67e22", 8) + scribble(262, 300, 298, 350, 8, "#f1c40f", 7)
    for x, y in ((70, 70), (140, 130), (430, 60), (500, 140), (400, 190), (60, 210)):
        b += '<path d="%s" stroke="#d9a514" stroke-width="4" fill="none"/>' % wob([(x - 14, y), (x + 14, y), (x, y), (x, y - 14), (x, y + 14), (x, y), (x - 9, y - 9), (x + 9, y + 9)], 2)
    b += '<circle cx="470" cy="240" r="34" fill="#f1e2a0" stroke="#b99a3a" stroke-width="4"/>' + T(104, 300, 40, "Biz!", "#2a4fa0", "Segoe Print") + '<path d="M130 312 L176 342" stroke="#2a4fa0" stroke-width="4"/>' + T(446, 326, 34, "AY'A GİDİŞ", "#2a4fa0", "Segoe Print")
    o.append(svg("rocket", b, "#efe9da"))
    # pencil map of the island
    b = '<g stroke="#4a4a4c" fill="none" stroke-width="3">' + "".join('<path d="%s" opacity="%s"/>' % (wob([(240 + (165 + k * 4) * math.cos(a * .35) * (1 + .1 * math.sin(a * 1.4)), 176 + (100 + k * 3) * math.sin(a * .35) * (1 + .12 * math.cos(a))) for a in range(18)], 3, True), op) for k, op in ((0, 1), (3, .4)))
    b += "".join('<path d="%s"/>' % wob([(x, y), (x + 14, y - 26), (x + 28, y)], 2) for x, y in ((150, 160), (176, 172), (200, 150))) + '<path d="M118 214 h54 v26 h-54z"/><path d="M330 130 v-34 h20 v34"/>'
    b += '<path d="%s" stroke="#a5281e" stroke-width="4" stroke-dasharray="11 9"/></g>' % wob([(172, 226), (220, 236), (262, 210), (290, 170), (356, 190), (420, 262)], 2)
    b += '<path d="M408 250 l26 26 m0 -26 l-26 26" stroke="#a5281e" stroke-width="6"/>' + T(146, 262, 20, "koğuş", "#333", "Segoe Print") + T(344, 84, 20, "kule", "#333", "Segoe Print") + T(396, 312, 24, "tekne burada", "#a5281e", "Segoe Print") + T(120, 44, 24, "kimseye gösterme", "#333", "Segoe Print")
    o.append(svg("island", b, "#e4dcc6"))
    # newspaper
    b = '<path d="M20 78 H410 M20 84 H410 M20 112 H410" stroke="#222" stroke-width="2"/>' + T(215, 62, 54, "ADA POSTASI", "#1d1d1d", "Georgia", more='font-weight="bold"') + T(24, 104, 15, "Sayı 214", "#222", "Georgia", "start") + T(406, 104, 15, "Fiyatı 5 kuruş", "#222", "Georgia", "end")
    b += T(215, 156, 37, "MADENDE BÜYÜK VURGUN", "#1d1d1d", "Impact") + T(215, 186, 19, "Altınlar gece kayboldu, gardiyanlar şaşkın", "#222", "Georgia", more='font-style="italic"')
    b += '<rect x="24" y="204" width="236" height="170" fill="#8b867a"/><path d="M24 374 L24 310 L90 250 L150 300 L200 240 L260 300 L260 374Z" fill="#4c4840"/><path d="M116 374 v-46 a26 26 0 0 1 52 0 v46z" fill="#1c1a17"/>' + '<g transform="translate(212,318) scale(.62)">' + person(0, 0, 1, "#26231f").replace("#c9a27c", "#a9a294") + "</g>"
    for x, y0, y1, w in ((272, 206, 372, 134), (24, 392, 586, 118), (156, 392, 470, 118), (288, 392, 586, 118)):
        for y in range(y0, y1, 9):
            b += '<rect x="%d" y="%d" width="%d" height="3.6" fill="#4b473f" opacity=".75"/>' % (x, y, w * (R.uniform(.45, .8) if R.random() < .14 else 1))
    b += '<rect x="154" y="482" width="122" height="104" fill="none" stroke="#222" stroke-width="3"/>' + T(215, 520, 27, "SATILIK", "#1d1d1d") + T(215, 546, 19, "az kullanılmış", "#222", "Georgia") + T(215, 572, 23, "KÜREK", "#1d1d1d")
    o.append(svg("news", b, "#d8d0b8"))
    # days on a piece of cardboard
    b = ""
    for r in range(4):
        for g in range(6 if r < 3 else 3):
            x, y = 34 + g * 60, 46 + r * 62
            b += "".join('<path d="%s" stroke="#2b2622" stroke-width="5" fill="none"/>' % wob([(x + k * 10, y), (x + k * 10, y + 38)], 2.5) for k in range(4)) + '<path d="%s" stroke="#2b2622" stroke-width="5" fill="none"/>' % wob([(x - 8, y + 32), (x + 40, y + 6)], 2.5)
    o.append(svg("tally", b + T(306, 268, 34, "az kaldı", "#7b1d18", "Segoe Print"), "#a98a5e"))
    # chess board
    b = "".join('<rect x="%d" y="%d" width="45" height="45" fill="%s"/>' % (20 + 45 * i, 20 + 45 * j, "#e2cf9f" if (i + j) % 2 == 0 else "#6b3f26") for i in range(8) for j in range(8))
    o.append(svg("chess", b + '<rect x="18" y="18" width="364" height="364" fill="none" stroke="#2a190f" stroke-width="3"/>', "#8a5a34"))
    sky, sea = '<rect width="162" height="160" fill="#c8b88f"/>', '<rect y="90" width="162" height="70" fill="#8a7c5c"/>'
    o.append(photo("photo1", sky + '<rect y="110" width="162" height="50" fill="#7b6b4c"/>' + person(56, 78, .95, "#4a4438") + person(108, 82, .9, "#93684a", "#5a3a24") + person(82, 112, .6, "#b9a26a"), "Annemler"))
    o.append(photo("photo2", '<rect width="162" height="160" fill="#a8936a"/><path d="M40 160 C34 96 46 80 60 78 C56 60 54 48 56 38 L70 54 C78 50 90 50 96 54 L110 38 C112 54 110 66 106 78 C126 92 128 130 124 160Z" fill="#2c2723"/><circle cx="70" cy="68" r="5" fill="#d9c25a"/><circle cx="95" cy="68" r="5" fill="#d9c25a"/><path d="M78 80 h9 l-4.500 5z" fill="#b07a6a"/><path d="M62 82 l-26 -4 M62 86 l-26 4 M104 82 l26 -4 M104 86 l26 4" stroke="#cbbd9a" stroke-width="1.500"/>', "Duman"))
    o.append(photo("photo3", sky + sea + '<circle cx="120" cy="60" r="15" fill="#efe3b8"/><path d="M40 104 h64 l-12 18 h-42z" fill="#3a332a"/><path d="M70 100 V50 L100 98Z" fill="#efe6cf"/>' + '<path d="M0 132 q20 -6 40 0 t40 0 t40 0 t42 0" stroke="#c8b88f" stroke-width="3" fill="none"/>', "Yaz '71"))
    o.append(photo("photo4", '<rect width="162" height="160" fill="#b9a67c"/><rect y="118" width="162" height="42" fill="#6b5d44"/><g stroke="#241f1a" stroke-width="6" fill="none"><circle cx="42" cy="112" r="21"/><circle cx="120" cy="112" r="21"/><path d="M42 112 L66 80 L104 82 L120 112 M60 78 L50 62 M50 62 h14"/></g><path d="M62 78 q22 -14 40 2 l22 -4 l-10 14 l-46 4z" fill="#7a2a20"/>', "Bizim kız"))
    # portrait in pencil
    b = '<g stroke="#3c3a38" fill="none" stroke-width="3.500">' + '<path d="%s"/>' % wob([(88, 150), (92, 230), (120, 292), (152, 306), (186, 290), (212, 230), (214, 150), (196, 96), (150, 78), (106, 96)], 2, True)
    b += "".join('<path d="%s" opacity=".8"/>' % wob([(150, 74), (84 + k * 9, 104 + abs(k - 7) * 5), (78 + k * 10, 140)], 4) for k in range(15)) + '<path d="M108 178 q16 -12 32 0 q-16 10 -32 0 M164 178 q16 -12 32 0 q-16 10 -32 0 M150 186 q-10 34 2 38 M126 254 q26 14 52 0 M124 250 q28 -10 56 0 M104 160 q16 -10 38 -3 M160 157 q20 -8 38 3"/><circle cx="124" cy="178" r="5" fill="#3c3a38"/><circle cx="180" cy="178" r="5" fill="#3c3a38"/><path d="%s"/></g>' % wob([(120, 296), (118, 330), (40, 372), (30, 398)], 2)
    b += '<path d="%s" stroke="#3c3a38" fill="none" stroke-width="3.500"/>' % wob([(186, 292), (190, 330), (262, 372), (274, 398)], 2) + "".join('<path d="M%d %d l-22 26" stroke="#3c3a38" stroke-width="2" opacity=".5"/>' % (206 - k * 2, 200 + k * 9) for k in range(10)) + T(232, 44, 26, "Leyla", "#3c3a38", "Segoe Script")
    o.append(svg("face", b, "#e9e2d0"))
    b = "".join(T(30, 62 + 34 * i, 23, t, "#26356e", "Segoe Script", "start") for i, t in enumerate(("Sevgili kardeşim,", "Burada havalar hep güzel.", "Kaşığı aldım, sağ ol.", "Cumartesi gecesi rüzgâr", "poyrazdan esecekmiş.", "Beni merak etme.")))
    o.append(svg("letter", b + T(380, 272, 25, "Abin", "#26356e", "Segoe Script", "end") + "".join('<path d="M20 %d H400" stroke="#8fa3c4" stroke-width="1.200"/>' % (70 + 34 * i) for i in range(6)), "#ece7d8"))
    for n, (v, s, c) in {"card1": ("A", "♠", "#1c1c1c"), "card2": ("K", "♥", "#a5281e"), "card3": ("7", "♦", "#a5281e"), "card4": ("V", "♣", "#1c1c1c")}.items():
        o.append(svg(n, T(20, 34, 30, v, c, "Georgia") + T(20, 60, 26, s, c, "Segoe UI Symbol") + T(55, 104, 62, s, c, "Segoe UI Symbol") + '<g transform="rotate(180 55 80)">' + T(20, 34, 30, v, c, "Georgia") + "</g>", "#ebe4d2"))
    o.append(svg("cardb", '<rect x="7" y="7" width="96" height="146" fill="#8f2a24"/>' + "".join('<path d="M%d 7 L%d 153" stroke="#e3cfa6" stroke-width="2" opacity=".7"/><path d="M%d 7 L%d 153" stroke="#e3cfa6" stroke-width="2" opacity=".7"/>' % (x, x + 40, x + 40, x) for x in range(7, 64, 11)), "#ebe4d2"))
    # tin labels (go round a can)
    o.append(svg("label1", '<rect y="14" width="400" height="102" fill="#b5342a"/>' + "".join('<circle cx="%d" cy="62" r="30" fill="#d9482f"/><path d="M%d 32 l-12 -8 m12 8 l12 -8 m-12 8 v-11" stroke="#3f7a3a" stroke-width="5"/>' % (x, x) for x in (50, 330)) + T(190, 84, 58, "SALÇA", "#f2e6c4"), "#e7d9ae"))
    o.append(svg("label2", '<rect y="14" width="400" height="102" fill="#25506e"/><path d="M34 66 q46 -36 92 0 q-46 36 -92 0 l-22 -20 v40z" fill="#c9d3cf"/><circle cx="108" cy="60" r="4" fill="#111"/>' + T(262, 84, 54, "SARDALYA", "#f2e6c4", more='textLength="230" lengthAdjust="spacingAndGlyphs"'), "#d9c25a"))
    o.append(svg("label3", '<rect y="14" width="400" height="102" fill="#3f6a3f"/>' + T(200, 84, 58, "KURU FASULYE", "#f2e6c4", more='textLength="340" lengthAdjust="spacingAndGlyphs"'), "#e7d9ae"))
    o.append(svg("book", '<rect x="10" y="10" width="180" height="270" fill="none" stroke="#d9b75a" stroke-width="4"/>' + T(100, 84, 38, "KAÇIŞ", "#e9d9a4", "Georgia") + T(100, 122, 38, "SANATI", "#e9d9a4", "Georgia") + '<path d="M70 230 v-40 a30 34 0 0 1 60 0 v40z" fill="#d9b75a"/><path d="M84 230 v-60 M100 230 v-74 M116 230 v-60" stroke="#3b1d1a" stroke-width="5"/>', "#5c2a26"))
    import build_dorm_cell_papers_new_g60 as new
    new.add(o)
    return '<!doctype html><meta charset="utf-8"><body style="margin:0;background:#cfc4a8;position:relative;width:%dpx;height:%dpx">' % (SHEET, SHEET) + "".join(o)


def build():
    d = tempfile.mkdtemp()
    if os.path.exists(PNG):
        os.remove(PNG)
    f = os.path.join(d, "papers.html")
    open(f, "w", encoding="utf-8").write(page())
    subprocess.run([EDGE, "--headless=new", "--disable-gpu", "--hide-scrollbars", "--force-device-scale-factor=1", "--user-data-dir=" + os.path.join(d, "u"),
                    "--window-size=%d,%d" % (SHEET, SHEET), "--screenshot=" + PNG, "file:///" + f.replace("\\", "/")], check=True, timeout=60)
    for _ in range(40):                                                            # Edge goes on in the background
        if os.path.exists(PNG) and os.path.getsize(PNG) > 1000:
            break
        time.sleep(1)
    print("[G47] papers", PNG, os.path.getsize(PNG))


if __name__ == "__main__":
    build()
