"""
G-08: the deck of cards for Pişti: one atlas with every card and the mesh of one card.

  blender -b --python Tools/Blender/build_playing_cards_g08.py [-- sheet | mesh]      (nothing after -- = both)

SourceArt/Art/Props/Cards/T_PlayingCards.png   4096 x 2048, 14 columns x 4 rows. Row = spades, hearts, diamonds, clubs; column = A 2..10 J Q K.
                                               Column 13: row 0 = the back, rows 1..3 = plain paper (the edges of a card use row 1).
SourceArt/Art/Props/Cards/SM_PlayingCard.fbx   10.7 x 7.5 x 0.05 cm, the top of the picture at +X, its right side at +Y (Unreal), origin in the middle of the bottom.

Every card is drawn as SVG (750 x 1070 units, 100 units = 1 cm), photographed by headless Edge at twice the size of the sheet and aged here with numpy.
"""
import math
import os
import random
import subprocess
import sys
import tempfile
import time

HERE = os.path.dirname(os.path.abspath(__file__))
OUT = os.path.normpath(os.path.join(HERE, "..", "..", "SourceArt", "Art", "Props", "Cards"))
EDGE = r"C:\Program Files (x86)\Microsoft\Edge\Application\msedge.exe"
W, H, COLS, ROWS, SHEET = 750, 1070, 14, 4, (4096, 2048)
RANKS = ("A", "2", "3", "4", "5", "6", "7", "8", "9", "10", "J", "Q", "K")
SPADE, HEART, DIAMOND, CLUB = range(4)

INK, PAPER, RED = "#1c1614", "#efe4c9", "#a3211d"
SUIT_INK = (INK, RED, RED, INK)
SKIN, SKIN2, GOLD, GOLD2, CREAM, STEEL, STEEL2 = "#efd2a8", "#d9ac7c", "#dca437", "#a8701f", "#f3e8cd", "#cfd2c8", "#98a3a4"
NAVY, CRIMSON, GREEN, TEAL, OCHRE = "#27406b", "#a92a22", "#2f6044", "#2b6b6e", "#c9822b"

SHAPE = {
    SPADE: "M0,-50 C9,-31 46,-8 46,18 C46,34 35,42 24,42 C14,42 7,37 3,28 C4,40 8,47 17,50 L-17,50 C-8,47 -4,40 -3,28 C-7,37 -14,42 -24,42 C-35,42 -46,34 -46,18 C-46,-8 -9,-31 0,-50Z",
    HEART: "M0,48 C-12,28 -48,6 -48,-20 C-48,-39 -35,-48 -23,-48 C-11,-48 -3,-40 0,-27 C3,-40 11,-48 23,-48 C35,-48 48,-39 48,-20 C48,6 12,28 0,48Z",
    DIAMOND: "M0,-52 C8,-33 22,-14 39,0 C22,14 8,33 0,52 C-8,33 -22,14 -39,0 C-22,-14 -8,-33 0,-52Z",
    CLUB: "M0,-49 C14,-49 24,-39 24,-26 C24,-18 20,-11 14,-6 C19,-9 24,-10 28,-9 C40,-8 48,2 47,14 C46,27 36,36 24,35 C14,34 6,29 3,20 C4,36 8,46 17,50 L-17,50 C-8,46 -4,36 -3,20 C-6,29 -14,34 -24,35 C-36,36 -46,27 -47,14 C-48,2 -40,-8 -28,-9 C-24,-10 -19,-9 -14,-6 C-20,-11 -24,-18 -24,-26 C-24,-39 -14,-49 0,-49Z",
}


# --- drawing helpers -------------------------------------------------------------------------------------------------------------------------

def P(d, fill="none", sw=5.0, st=INK, more=""):
    return '<path d="%s" fill="%s" stroke="%s" stroke-width="%s" stroke-linejoin="round" stroke-linecap="round" %s/>' % (d, fill, st, sw, more)


def G(body, t="", more=""):
    return '<g transform="%s" %s>%s</g>' % (t, more, body)


def C(x, y, r, fill, sw=4.0, st=INK):
    return '<circle cx="%.1f" cy="%.1f" r="%.1f" fill="%s" stroke="%s" stroke-width="%s"/>' % (x, y, r, fill, st, sw)


def suit(s, x, y, size, fill=None, flip=False, more="", sx=1.0):
    k = size / 100.0
    return '<path d="%s" fill="%s" transform="translate(%.1f,%.1f) scale(%.4f,%.4f)" %s/>' % (SHAPE[s], fill or SUIT_INK[s], x, y, k * sx, -k if flip else k, more)


def lines(ds, sw=3.0, st=INK):
    return "".join(P(d, "none", sw, st) for d in ds)


def beads(d, gap=17, r=9, fill=CREAM, ring=5):
    """a row of round beads along a line"""
    a = 'stroke-dasharray="0.1 %s"' % gap
    return P(d, "none", r + ring, INK, a) + P(d, "none", r, fill, a)


def band(d, w, fill, bead=None, gap=19, r=9, edge=4.5):
    """a trimmed border along a line: ink edge, colour, beads"""
    o = P(d, "none", w + 2 * edge, INK, 'stroke-linecap="butt"').replace('stroke-linecap="round"', "") + P(d, "none", w, fill).replace('stroke-linecap="round"', 'stroke-linecap="butt"')
    return o + (beads(d, gap, r, bead, 4) if bead else "")


def mirror(body, x=375):
    return G(body, "matrix(-1 0 0 1 %s 0)" % (2 * x))


def curl(x, y, r, fill, line, turn=1):
    """a lock of hair rolled up"""
    k = r / 20.0
    return G(C(0, 0, 20, fill, 4 / k) + P("M%s,-6 C%s,-16 %s,-10 %s,3 C%s,13 %s,12 %s,3 C%s,-3 %s,-2 %s,3" % (-13 * turn, -4 * turn, 13 * turn, 12 * turn, 9 * turn, -5 * turn, -5 * turn, -5 * turn, 3 * turn, 3 * turn), "none", 3 / k, line),
             "translate(%.1f,%.1f) scale(%.3f)" % (x, y, k))


class Defs:
    """the cloth patterns of one card; every id is its own"""
    def __init__(self, key):
        self.key, self.body, self.n = key, "", 0

    def pat(self, w, h, body, rot=0, bg=None):
        self.n += 1
        i = "%s_p%d" % (self.key, self.n)
        self.body += '<pattern id="%s" width="%s" height="%s" patternUnits="userSpaceOnUse" patternTransform="rotate(%s)">%s%s</pattern>' % (
            i, w, h, rot, '<rect x="-1" y="-1" width="%s" height="%s" fill="%s"/>' % (w + 2, h + 2, bg) if bg else "", body)
        return "url(#%s)" % i

    def cloth(self, kind, bg, a, b, s=SPADE):
        """bg = ground, a = drawing, b = small accents"""
        if kind == "lozenge":
            return self.pat(36, 36, P("M0,0 H36 M0,0 V36", "none", 6, a) + C(18, 18, 6, b, 0), 45, bg)
        if kind == "suits":
            return self.pat(52, 60, suit(s, 13, 15, 27, a) + suit(s, 39, 45, 27, a) + C(39, 15, 4, b, 0) + C(13, 45, 4, b, 0), 0, bg)
        if kind == "stripes":
            return self.pat(38, 40, '<rect x="0" width="15" height="40" fill="%s"/>' % a + P("M26,-2 V42", "none", 4, b), 0, bg)
        if kind == "scales":
            f = lambda x, y: P("M%s,%s a16,18 0 0 0 32,0" % (x, y), bg, 4, a) + P("M%s,%s v7" % (x + 16, y), "none", 4, b)
            return self.pat(32, 32, f(0, 16) + f(-16, 0) + f(16, 0) + f(0, -16) + f(-16, 32) + f(16, 32), 0, bg)
        if kind == "quatre":
            f = lambda x, y: "".join(C(x + dx, y + dy, 6.5, a, 0) for dx, dy in ((7, 0), (-7, 0), (0, 7), (0, -7))) + C(x, y, 4.5, b, 0)
            return self.pat(56, 56, f(14, 14) + f(42, 42) + P("M28,0 L56,28 L28,56 L0,28Z", "none", 2.5, a), 0, bg)
        if kind == "waves":
            return self.pat(40, 26, P("M-20,8 Q-10,-2 0,8 T20,8 T40,8 T60,8", "none", 6, a) + P("M-20,20 Q-10,10 0,20 T20,20 T40,20 T60,20", "none", 2.5, b), 0, bg)
        if kind == "ermine":
            f = lambda x, y: P("M%s,%s c-3,7 -6,13 -4,19 l4,-4 l4,4 c2,-6 -1,-12 -4,-19Z" % (x, y), INK, 1.5) + "".join(C(x + dx, y - 5 + dy, 2.4, INK, 0) for dx, dy in ((-6, 2), (6, 2), (0, -5)))
            return self.pat(40, 60, f(10, 13) + f(30, 43), 0, bg)
        if kind == "checks":
            return self.pat(34, 34, '<rect width="17" height="17" fill="%s"/><rect x="17" y="17" width="17" height="17" fill="%s"/>' % (a, a) + C(25.5, 8.5, 3.5, b, 0) + C(8.5, 25.5, 3.5, b, 0), 45, bg)
        raise KeyError(kind)


# --- the court cards -------------------------------------------------------------------------------------------------------------------------
# One half figure is drawn upright, the other is the same half turned by 180 degrees. Heads are drawn round (0,0) = between the eyes and the
# mouth, looking to the left; x grows to the right, y down.

X0, X1, Y0, Y1 = 162, 588, 60, 1010                                                      # the frame of a court card
SLOPE = 26                                                                               # the sash falls from the left to the right by twice this


def eye(x, y, iris, k=1.0, lash=False):
    o = P("M-15,1 C-9,-10 8,-11 15,1 C8,9 -8,9 -15,1Z", "#fbf6e6", 2.5) + C(-3, -0.5, 6.4, iris, 2) + C(-3, -0.5, 2.6, INK, 0)
    o += P("M-17,2 C-10,-12 8,-13 17,2" + (" L23,-3" if lash else ""), "none", 5) + P("M-13,-13 C-6,-18 7,-18 14,-11", "none", 2.4)
    return G(o, "translate(%s,%s) scale(%s)" % (x, y, k))


def face(woman, iris, brow, lips="#a63a2c", age=0):
    o = P("M-50,-74 C-56,-44 -54,-22 -52,-2 C-53,22 -44,48 -20,66 C-9,74 8,74 20,66 C44,50 58,24 58,-4 L62,-74Z", SKIN, 5)
    o += P("M58,-4 C58,24 44,50 20,66 C10,73 0,74 -8,71 C18,60 38,34 40,-2 C41,-30 44,-50 38,-74 L62,-74Z", SKIN2, 0, "none")          # the side away from the light
    o += '<ellipse cx="22" cy="22" rx="14" ry="10" fill="#cf6f52" opacity=".55"/><ellipse cx="-42" cy="20" rx="8" ry="9" fill="#cf6f52" opacity=".5"/>'
    o += P("M-10,-20 C-13,-4 -11,8 -7,20 L-15,25 C-20,24 -14,2 -10,-20Z", SKIN2, 0, "none")
    o += P("M-17,-24 C-20,-8 -28,8 -31,15 C-33,23 -24,27 -16,23 C-11,27 -5,24 -4,18", "none", 4)
    o += eye(-34, -14, iris, 0.86, woman) + eye(14, -14, iris, 1.0, woman)
    if woman:
        o += P("M-50,-36 C-40,-46 -28,-44 -21,-38 M-2,-38 C10,-48 26,-46 36,-34", "none", 4.5, brow)
        o += P("M-29,40 C-24,34 -20,35 -16,37 C-12,34 -7,35 0,40 C-8,43 -20,43 -29,40Z", lips, 2.5) + P("M-27,41 C-20,52 -8,52 -1,41 C-9,44 -20,44 -27,41Z", lips, 2.5)
        o += P("M-18,58 q5,3 10,0", "none", 2.6)
    else:
        o += P("M-53,-32 C-44,-45 -30,-44 -20,-34 C-30,-37 -42,-36 -53,-32Z M-4,-34 C8,-48 28,-46 40,-30 C26,-37 10,-37 -4,-34Z", brow, 3.5, brow)
        o += P("M-29,41 C-20,46 -10,46 0,39", "none", 4.5) + P("M-21,51 q7,4 13,0", "none", 3)
    if age:
        o += lines(["M-8,-52 C6,-57 20,-55 30,-50", "M-34,-53 C-28,-56 -24,-55 -20,-53", "M38,-8 l9,-4 M38,-3 l10,2"], 2.6)
    return o


def moustache(fill, line, big=True):
    if big:
        return P("M-14,27 C-26,22 -40,36 -62,26 C-58,46 -30,50 -13,37 C6,50 40,46 48,20 C32,32 4,20 -14,27Z", fill, 4) + lines(["M-20,33 C-32,40 -44,38 -52,33", "M-6,33 C10,40 28,38 38,29"], 2.6, line)
    return P("M-15,29 C-26,26 -36,36 -54,24 C-48,40 -28,42 -14,35 C2,42 28,40 36,20 C22,32 0,24 -15,29Z", fill, 3)


def beard_long(fill, line):
    o = P("M-54,-8 C-68,30 -72,66 -58,96 C-60,118 -44,134 -28,126 C-22,146 6,150 14,130 C32,144 54,130 52,108 C74,82 76,34 62,-8 C60,14 50,28 40,32 C22,20 -24,22 -36,34 C-46,30 -52,14 -54,-8Z", fill, 5)
    return o + lines(["M-56,18 C-62,46 -58,74 -46,92 C-40,104 -42,114 -36,116", "M-46,36 C-48,62 -38,82 -28,98 C-22,110 -24,118 -20,122", "M-32,50 C-32,70 -20,88 -12,102 C-6,114 -8,126 -2,134", "M-10,56 C-10,74 0,88 4,100 C8,112 4,118 8,124",
                      "M12,52 C12,70 22,82 24,98 C26,110 24,118 30,122", "M32,46 C36,64 40,76 40,92 C40,102 40,110 44,112", "M50,30 C56,48 58,66 54,86"], 3.2, line)


def beard_curls(fill, line):
    o = P("M-54,-8 C-64,24 -62,56 -46,78 C-30,100 38,100 54,74 C68,50 68,20 62,-8 C60,14 50,28 40,32 C22,20 -24,22 -36,34 C-46,30 -52,14 -54,-8Z", fill, 5)
    for i, (x, y, r) in enumerate(((-58, 20, 13), (64, 18, 13), (-57, 46, 15), (63, 44, 15), (-46, 72, 16), (54, 70, 16), (-26, 92, 17), (34, 92, 17), (4, 99, 18), (-31, 62, 13), (36, 60, 13), (-10, 74, 14), (16, 73, 14))):
        o += curl(x, y, r, fill, line, -1 if x > 4 else 1)
    return o


def beard_fork(fill, line):
    o = P("M-54,-8 C-70,28 -74,60 -64,88 C-58,112 -70,126 -84,124 C-76,146 -38,146 -24,120 C-16,108 -4,96 3,84 C10,98 20,110 28,122 C44,146 82,146 90,122 C76,124 64,110 70,86 C78,58 76,28 62,-8 C60,14 50,28 40,32 C22,20 -24,22 -36,34 C-46,30 -52,14 -54,-8Z", fill, 5)
    return o + lines(["M-58,22 C-64,50 -58,74 -54,94 C-52,114 -60,128 -70,130", "M-48,38 C-50,62 -42,80 -40,98 C-40,114 -46,124 -54,130", "M-32,48 C-32,66 -26,78 -26,92 C-28,104 -32,112 -38,118", "M-12,56 C-12,66 -10,74 -12,86",
                      "M64,22 C70,48 64,72 60,92 C58,112 66,126 76,128", "M52,36 C56,58 48,78 46,96 C46,112 52,122 60,130", "M36,46 C38,64 32,76 30,90 C32,102 38,110 42,118", "M16,54 C16,64 16,74 18,84"], 3.2, line)


def beard_square(fill, line):
    o = P("M-54,-8 C-62,26 -62,70 -56,112 C-36,124 44,124 62,112 C70,70 70,26 62,-8 C60,14 50,28 40,32 C22,20 -24,22 -36,34 C-46,30 -52,14 -54,-8Z", fill, 5)
    rows = ((38, -58, 66, 4), (60, -52, 60, 6), (82, -56, 64, 7), (103, -52, 60, 6))
    for y, a, b, n in rows:
        w = (b - a) / n
        for i in range(n):
            if y == 38 and 0 < i < n - 1:
                continue
            x = a + w * i
            o += P("M%.1f,%.1f c0,%.1f %.1f,%.1f %.1f,0" % (x, y - 8, 22, w, 22, w), fill, 3.2, line) + P("M%.1f,%.1f q%.1f,9 %.1f,0" % (x + w * .3, y - 6, w * .2, w * .4), "none", 2.4, line)
    return o


def hair_sides(kind, fill, line, tie=GOLD):
    o = ""
    if kind == "king":                                                                    # short rolls below the crown
        for x, y, r, t in ((-62, -36, 13, 1), (-68, -14, 14, 1), (70, -40, 14, -1), (78, -16, 16, -1), (77, 12, 15, -1)):
            o += curl(x, y, r, fill, line, t)
    if kind == "page":                                                                    # down to the collar, rolled in at the end
        o += P("M-46,-74 C-74,-62 -80,-20 -78,16 C-78,40 -90,52 -86,74 C-82,94 -52,96 -44,76 C-40,62 -54,54 -60,62 C-62,48 -52,36 -53,8 C-54,-18 -52,-48 -38,-74Z", fill, 5)
        o += P("M50,-74 C82,-62 90,-20 88,16 C88,40 102,52 98,76 C94,98 62,100 54,78 C50,64 64,56 70,64 C70,50 58,38 59,8 C60,-18 60,-48 42,-74Z", fill, 5)
        o += lines(["M-52,-66 C-70,-46 -70,-10 -69,16 C-68,42 -80,56 -75,72 C-72,82 -58,84 -54,74", "M-46,-62 C-62,-40 -62,-6 -61,14 C-60,30 -66,42 -70,54",
                    "M58,-66 C78,-46 80,-10 79,16 C78,42 92,58 87,74 C84,86 68,86 64,76", "M52,-62 C70,-40 70,-6 69,16 C68,32 76,44 80,56"], 3.2, line)
    if kind == "wavy":
        o += P("M-46,-74 C-78,-66 -72,-36 -82,-18 C-90,0 -74,14 -82,34 C-90,52 -76,66 -62,60 C-48,56 -60,40 -54,24 C-52,4 -54,-30 -38,-74Z", fill, 5)
        o += P("M50,-74 C86,-66 80,-36 92,-18 C100,0 84,14 92,36 C100,56 84,70 70,64 C56,58 68,42 60,24 C58,4 62,-30 42,-74Z", fill, 5)
        o += lines(["M-54,-64 C-68,-48 -62,-30 -72,-12 C-78,4 -64,16 -72,36 C-76,46 -72,52 -66,50", "M-46,-58 C-58,-36 -54,-22 -61,-6 C-64,6 -58,14 -62,28", "M60,-64 C76,-48 70,-30 82,-12 C88,4 74,18 82,38 C86,48 82,56 74,54", "M52,-58 C66,-36 62,-22 70,-6 C74,6 66,16 71,30"], 3.2, line)
    if kind == "long":                                                                    # a queen's hair, over her shoulders
        o += P("M-10,-76 C-66,-84 -84,-40 -78,0 C-74,30 -96,56 -92,98 C-90,132 -72,152 -52,146 C-66,128 -56,108 -50,88 C-42,62 -54,34 -53,0 C-54,-30 -40,-54 -6,-62Z", fill, 5)
        o += P("M-10,-76 C70,-86 92,-40 88,0 C84,30 106,56 102,100 C100,136 80,156 60,150 C74,130 64,110 58,90 C50,64 62,34 60,0 C60,-30 36,-56 -6,-62Z", fill, 5)
        o += lines(["M-14,-70 C-56,-74 -74,-40 -69,0 C-66,32 -86,60 -82,98 C-80,118 -72,132 -64,138", "M-12,-66 C-50,-66 -64,-36 -61,0 C-58,34 -72,60 -70,92 C-69,106 -68,114 -66,122",
                    "M0,-70 C60,-76 82,-40 79,0 C76,32 96,60 92,100 C90,120 82,134 73,142", "M6,-64 C52,-66 72,-36 70,0 C68,34 82,62 80,94 C79,108 76,116 73,124"], 3.2, line)
    if kind == "curls":
        o += P("M-8,-78 C-58,-84 -76,-50 -70,-30 L-52,-20 C-50,-44 -36,-58 -4,-62Z", fill, 5) + P("M-8,-78 C60,-88 86,-52 80,-30 L60,-20 C58,-46 36,-60 -4,-62Z", fill, 5)
        o += lines(["M-14,-71 C-48,-74 -62,-52 -61,-32", "M4,-71 C48,-76 70,-54 70,-32"], 3, line)
        for i in range(6):
            o += curl(-70 - (3 if i % 2 else 9), -20 + 27 * i, 17 if i < 5 else 14, fill, line, 1) + curl(78 + (3 if i % 2 else 10), -20 + 27 * i, 18 if i < 5 else 14, fill, line, -1)
        for i in range(1, 4):
            o += curl(-55 - 2 * i, 40 + 26 * i, 12, fill, line, 1) + curl(63 + 2 * i, 40 + 26 * i, 12, fill, line, -1)
    if kind == "braids":
        o += P("M-8,-78 C-60,-84 -80,-46 -74,-6 L-54,2 C-52,-34 -38,-56 -4,-62Z", fill, 5) + P("M-8,-78 C62,-88 90,-46 84,-6 L61,2 C60,-36 38,-58 -4,-62Z", fill, 5)
        o += lines(["M-14,-71 C-50,-74 -68,-44 -65,-6", "M4,-71 C50,-76 76,-46 74,-6"], 3, line)
        for sx, x in ((-1, -66), (1, 74)):
            for i in range(7):
                y, r = 10 + 20 * i, 15 - i * .9
                xx = x + sx * i * 2.2
                o += P("M%.1f,%.1f c%.1f,-12 %.1f,2 %.1f,20 c%.1f,2 %.1f,-6 %.1f,-20Z" % (xx - r, y, r * .9, r * 1.0, r, -r * .8, -r, -r), fill, 4)
                o += P("M%.1f,%.1f c%.1f,-12 %.1f,2 %.1f,20 c%.1f,2 %.1f,-6 %.1f,-20Z" % (xx + r, y, -r * .9, -r * 1.0, -r, r * .8, r, r), fill, 4)
                o += lines(["M%.1f,%.1f q%.1f,2 %.1f,10" % (xx - r * .7, y, r * .4, r * .55), "M%.1f,%.1f q%.1f,2 %.1f,10" % (xx + r * .7, y, -r * .4, -r * .55)], 2.2, line)
            xx = x + sx * 15
            o += P("M%s,150 l-10,24 l10,-6 l10,6Z" % xx, fill, 3.5) + C(xx, 150, 8, tie, 3.5)
    if kind == "net":                                                                     # rolled up at the ears in a golden net
        o += P("M-8,-78 C-54,-84 -72,-52 -66,-26 L-52,-18 C-50,-44 -36,-58 -4,-62Z", fill, 5) + P("M-8,-78 C58,-88 82,-52 76,-26 L60,-18 C58,-46 36,-60 -4,-62Z", fill, 5)
        o += lines(["M-14,-71 C-46,-74 -58,-52 -57,-30", "M4,-71 C46,-76 66,-54 66,-30"], 3, line)
        for x, y in ((-72, 12), (81, 12)):
            o += '<ellipse cx="%s" cy="%s" rx="26" ry="38" fill="%s" stroke="%s" stroke-width="5"/>' % (x, y, fill, INK)
            for k in (-1, 0, 1):
                o += P("M%s,%s q%s,14 %s,30" % (x - 20 + (k == -1) * 6, y - 14 + 18 * k, 24, 42 - (k == 1) * 10), "none", 3, tie) + P("M%s,%s q%s,14 %s,30" % (x + 20 - (k == -1) * 6, y - 14 + 18 * k, -24, -42 + (k == 1) * 10), "none", 3, tie)
            o += C(x, y, 5, CREAM, 2.5) + C(x, y + 42, 8, CREAM, 3.5)
    return o


def crown(kind, cap, jewel, jewel2):
    """sits on the forehead, the band about y -58..-92"""
    bandp = "M-72,-66 C-40,-52 46,-52 80,-66 L84,-96 C46,-82 -40,-82 -76,-96Z"
    o = ""
    if kind == "balls":
        o += P("M-70,-92 C-70,-134 -30,-140 4,-140 C38,-140 78,-134 78,-92Z", cap, 4)
        o += P("M-76,-92 L-94,-142 L-52,-112 L-40,-152 L-14,-114 L4,-160 L22,-114 L48,-152 L60,-112 L102,-142 L84,-92 C46,-80 -40,-80 -76,-92Z", GOLD, 5)
        o += P("M84,-92 L102,-142 L74,-122 L66,-88Z", GOLD2, 0, "none") + "".join(C(x, y, 8.5, CREAM, 4) for x, y in ((-94, -144), (-40, -154), (4, -163), (48, -154), (102, -144)))
        o += "".join(P("M%s,-94 l7,-10 l7,10 l-7,10Z" % (x - 7), jewel, 3) for x in (-52, -24, 4, 32, 60))
    if kind == "lilies":
        o += P("M-72,-92 C-86,-146 -30,-150 4,-136 C38,-150 94,-146 80,-92Z", cap, 4) + lines(["M-46,-96 C-52,-120 -44,-134 -36,-140", "M54,-96 C60,-120 52,-134 44,-140"], 3)
        lily = P("M0,8 L0,-14", "none", 11) + P("M0,-46 C12,-34 12,-20 5,-10 L-5,-10 C-12,-20 -12,-34 0,-46Z", GOLD, 4) + P("M-6,-11 C-14,-30 -30,-30 -28,-14 C-26,-6 -18,-6 -16,-12 C-12,-10 -10,-6 -8,0 L8,0 C10,-6 12,-10 16,-12 C18,-6 26,-6 28,-14 C30,-30 14,-30 6,-11Z", GOLD, 4) + P("M-11,2 H11", "none", 7, GOLD2)
        o += "".join(G(lily, "translate(%s,%s) rotate(%s) scale(%s)" % q) for q in ((-66, -98, -16, .92), (74, -98, 16, .92), (4, -100, 0, 1.28)))
        o += P("M-33,-88 L-30,-116 L-20,-88Z M41,-88 L38,-116 L28,-88Z", GOLD, 4)
        o += "".join(C(x, -119, 6.5, CREAM, 3.5) for x in (-30, 38))
    if kind == "dome":
        o += P("M-72,-92 C-96,-150 -34,-158 4,-146 C42,-158 104,-150 80,-92Z", cap, 5)
        o += band("M-64,-92 C-80,-140 -30,-146 4,-144", 13, GOLD, CREAM, 16, 7) + band("M72,-92 C88,-140 38,-146 4,-144", 13, GOLD, CREAM, 16, 7) + band("M4,-88 V-146", 13, GOLD, CREAM, 16, 7)
        o += P("M-34,-92 l10,-20 l10,20Z M22,-92 l10,-20 l10,20Z", GOLD, 4) + P("M-4,-156 h16 v12 h-16z", GOLD2, 4) + C(4, -161, 11, jewel, 4)
    if kind == "leaves":
        o += P("M-70,-92 C-76,-128 -30,-132 4,-128 C38,-132 84,-128 78,-92Z", cap, 4)
        leaf = P("M0,6 C-6,-6 -24,-4 -26,-18 C-26,-28 -16,-30 -12,-26 C-18,-40 -8,-50 0,-58 C8,-50 18,-40 12,-26 C16,-30 26,-28 26,-18 C24,-4 6,-6 0,6Z", GOLD, 4.5) + P("M0,-2 V-40 M0,-14 L-14,-20 M0,-14 L14,-20", "none", 3)
        o += "".join(G(leaf, "translate(%s,%s) rotate(%s) scale(%s)" % q) for q in ((-74, -92, -20, .95), (82, -92, 20, .95), (-34, -88, -7, .9), (42, -88, 7, .9), (4, -88, 0, 1.2)))
    if kind == "queen":
        o += P("M-58,-92 C-60,-122 -20,-126 4,-124 C28,-126 68,-122 66,-92Z", cap, 4)
        o += P("M-68,-88 L-78,-124 L-50,-104 L-32,-134 L-14,-106 L4,-146 L22,-106 L40,-134 L58,-104 L86,-124 L76,-88 C46,-78 -40,-78 -68,-88Z", GOLD, 5)
        o += "".join(P("M0,-13 C5,-5 7,0 7,4 A7,7 0 0 1 -7,4 C-7,0 -5,-5 0,-13Z", CREAM, 3.5, INK, 'transform="translate(%s,%s)"' % q) for q in ((-78, -127), (-32, -138), (4, -150), (40, -138), (86, -127)))
        bandp = "M-64,-66 C-38,-54 46,-54 72,-66 L76,-92 C46,-80 -40,-80 -68,-92Z"
    if kind == "tall":                                                                    # a queen's open crown with arches of pearls
        o += P("M-62,-90 C-66,-112 -74,-124 -82,-136 C-62,-132 -50,-124 -42,-112 C-34,-128 -18,-142 4,-156 C26,-142 42,-128 50,-112 C58,-124 70,-132 90,-136 C82,-124 74,-112 70,-86 C40,-74 -34,-74 -62,-86Z", GOLD, 5)
        o += P("M-24,-90 C-24,-114 -10,-126 4,-134 C18,-126 32,-114 32,-90Z", cap, 4) + P("M4,-122 l10,14 l-10,14 l-10,-14Z", jewel, 3.5)
        o += beads("M-62,-104 C-64,-112 -70,-122 -76,-130 M70,-104 C72,-112 78,-122 84,-130", 13, 6) + "".join(C(x, y, 8, CREAM, 4) for x, y in ((-84, -140), (4, -160), (92, -140), (-44, -118), (52, -118)))
        bandp = "M-64,-66 C-38,-54 46,-54 72,-66 L76,-92 C46,-80 -40,-80 -68,-92Z"
    o += P(bandp, GOLD, 5) + "".join(P("M%s,%s m-9,0 a9,7 0 1 0 18,0 a9,7 0 1 0 -18,0" % (x, y), jewel if i % 2 == 0 else jewel2, 3) for i, (x, y) in enumerate(((4, -69), (-28, -71), (36, -71), (-56, -77), (64, -77))))
    return o


def feather(d_spine, left, right, fill, line, ribs):
    return P(left + right, fill, 4.5) + P(d_spine, "none", 4, line) + lines(ribs, 2.8, line)


def hat(kind, main, second, plume):
    o = ""
    if kind == "beret":                                                                   # wide soft cap with a feather lying back
        o += P("M-74,-76 C-108,-96 -92,-136 -40,-142 C10,-152 86,-144 104,-110 C112,-90 92,-74 78,-72 C40,-60 -40,-60 -74,-76Z", main, 5)
        o += lines(["M-60,-84 C-76,-102 -60,-122 -34,-130", "M-30,-76 C-44,-98 -26,-124 0,-134", "M8,-74 C2,-98 18,-122 40,-132", "M46,-76 C52,-96 58,-112 72,-124"], 3.2)
        o += P("M-70,-78 C-36,-58 44,-58 80,-76 L78,-60 C42,-44 -36,-44 -66,-62Z", second, 5) + beads("M-60,-66 C-34,-54 42,-54 72,-66", 18, 8)
        o += P("M-30,-134 C-6,-168 60,-176 122,-150 C142,-140 146,-118 132,-108 C128,-124 114,-128 100,-124 C108,-116 106,-108 98,-104 C88,-122 60,-128 38,-122 C10,-118 -12,-120 -30,-134Z", plume, 4.5)
        o += P("M-30,-134 C20,-150 80,-152 126,-126", "none", 3.5) + lines(["M0,-143 l14,-16", "M24,-147 l16,-14", "M50,-148 l18,-10", "M76,-145 l18,-6", "M8,-143 l16,14", "M34,-147 l16,16", "M60,-147 l14,16", "M84,-143 l10,14"], 2.6)
        o += C(-34, -132, 12, GOLD, 4) + C(-34, -132, 5, CRIMSON, 2)
    if kind == "brim":                                                                    # turned-up brim, notched, with a brooch
        o += P("M-58,-86 C-66,-130 -30,-150 6,-148 C46,-150 76,-128 66,-86Z", second, 5) + lines(["M-34,-92 C-38,-114 -28,-132 -14,-140", "M2,-92 V-144", "M40,-92 C44,-114 36,-132 24,-140"], 3)
        o += P("M-88,-70 C-104,-92 -98,-112 -76,-116 C-70,-98 -40,-92 -22,-92 L-6,-108 L10,-92 C40,-92 76,-98 84,-118 C108,-112 112,-90 96,-70 C60,-50 -50,-50 -88,-70Z", main, 5)
        o += band("M-82,-74 C-48,-56 58,-56 90,-74", 9, GOLD, None, edge=3.5) + P("M-6,-100 l11,14 l-11,14 l-11,-14Z", GOLD, 4) + C(-6, -86, 5, CRIMSON, 2.5)
        o += beads("M-78,-104 C-66,-90 -40,-84 -24,-83 M12,-83 C40,-84 72,-90 86,-104", 15, 6)
    if kind == "split":                                                                   # flat cap of slashed cloth
        o += P("M-84,-70 C-110,-100 -76,-140 2,-140 C82,-140 122,-100 92,-70 C52,-50 -44,-50 -84,-70Z", main, 5)
        for i in range(5):
            x = -62 + 33 * i
            o += P("M%s,%s C%s,-112 %s,-126 %s,-130 C%s,-118 %s,-98 %s,%s Z" % (x - 6, -76 + abs(i - 2) * -3, x - 10 + (i - 2) * 2, x - 6, 2 + (x - 2) * .62, x + 10, x + 14, x + 8, -74 + abs(i - 2) * -3), second, 3.5)
        o += P("M-88,-74 C-46,-50 54,-50 96,-74 L92,-54 C52,-34 -44,-34 -82,-54Z", GOLD, 5) + "".join(P("M%s,%s l8,-9 l8,9 l-8,9Z" % (x - 8, y), CRIMSON if i % 2 else NAVY, 3) for i, (x, y) in enumerate(((-62, -55), (-30, -48), (4, -46), (38, -48), (70, -55))))
        o += C(4, -142, 10, GOLD, 4)
    if kind == "plume":                                                                   # tall cap leaning over, long upright feather
        o += P("M58,-84 C92,-108 118,-150 104,-176 C96,-170 92,-176 88,-172 C82,-166 78,-172 72,-164 C64,-160 62,-156 56,-150 C46,-134 40,-110 40,-88Z", plume, 4.5)
        o += P("M48,-82 C60,-112 82,-146 100,-168", "none", 3.5) + lines(["M60,-110 l-14,-10", "M70,-126 l-12,-14", "M82,-144 l-10,-16", "M62,-108 l20,-2", "M72,-124 l22,-4", "M84,-142 l18,-6"], 2.6)
        o += P("M-70,-74 C-84,-128 -40,-156 0,-146 C44,-154 74,-124 70,-74Z", main, 5) + lines(["M-52,-82 C-60,-112 -40,-134 -22,-140", "M-18,-76 C-22,-104 -8,-126 6,-138", "M20,-76 C22,-104 34,-120 44,-126"], 3.2)
        o += P("M-78,-82 C-40,-62 44,-62 78,-82 L82,-58 C44,-38 -40,-38 -76,-58Z", second, 5) + "".join(C(x, y, 7, GOLD, 3) for x, y in ((-58, -63), (-28, -55), (4, -52), (34, -55), (62, -63)))
        o += C(56, -86, 13, GOLD, 4) + C(56, -86, 5.5, GREEN, 2)
    return o


def hand(x, y, rot=0, k=1.0, cuff=CREAM, ring=None):
    """a fist round an upright shaft at (0,0), the wrist goes down on the right"""
    o = P("M-4,-24 C16,-34 34,-22 38,0 C40,18 42,36 46,58 L8,62 C8,46 4,36 -4,28Z", SKIN, 4.5)
    o += P("M22,-20 C34,-14 36,4 38,20 L43,56 L30,58 C28,30 30,0 22,-20Z", SKIN2, 0, "none")
    for i in range(4):
        o += '<rect x="-23" y="%s" width="42" height="15" rx="7.5" fill="%s" stroke="%s" stroke-width="4"/>' % (-28 + 13.5 * i, SKIN, INK)
    if ring:
        o += P("M-8,0.5 v11", "none", 7, GOLD) + C(-8, 6, 5, ring, 2.5)
    o += P("M22,-24 C14,-38 -6,-42 -20,-36 C-26,-30 -22,-24 -14,-26 C-4,-28 4,-24 8,-16", SKIN, 4.5)
    return G(o, "translate(%s,%s) rotate(%s) scale(%s)" % (x, y, rot, k))


def hand_flat(x, y, rot=0, k=1.0, ring=None):
    """lying on the breast, the fingers point to the right"""
    o = P("M-44,-14 C-26,-24 -8,-24 4,-20 L4,24 C-12,28 -30,26 -46,20Z", SKIN, 4.5)
    for i, (l, y0) in enumerate(((44, -20), (52, -8.5), (49, 3), (38, 14))):
        o += '<rect x="-4" y="%s" width="%s" height="13" rx="6.5" fill="%s" stroke="%s" stroke-width="4"/>' % (y0, l, SKIN, INK)
    o += P("M-5,-13 v33", "none", 7, SKIN) + P("M-20,-20 C-12,-38 6,-46 20,-42 C28,-38 22,-32 14,-32 C6,-30 2,-24 -2,-16", SKIN, 4.5)
    if ring:
        o += P("M14,-8 v12", "none", 7, GOLD) + C(14, -2, 5, ring, 2.5)
    return G(o, "translate(%s,%s) rotate(%s) scale(%s)" % (x, y, rot, k))


# --- what they hold (upright at x = 0, the hand at y = 0, the top of the frame at about y = -350)

def sword(jewel):
    o = P("M-14,-34 L-14,-310 L0,-346 L14,-310 L14,-34Z", STEEL, 5) + P("M0,-338 L14,-310 L14,-34 L0,-34Z", STEEL2, 0, "none") + P("M0,-318 V-40", "none", 3.5)
    o += P("M-9,34 H9 V56 H-9Z", GOLD2, 4) + C(0, 66, 14, GOLD, 4.5) + C(0, 66, 6, jewel, 2.5)
    o += P("M-52,-36 C-60,-52 -46,-60 -38,-50 C-20,-42 20,-42 38,-50 C46,-60 60,-52 52,-36 C40,-24 -40,-24 -52,-36Z", GOLD, 5) + P("M0,-48 l10,11 l-10,11 l-10,-11Z", jewel, 3.5)
    return o


def staff(col, line):
    return P("M-7,-300 H7 V200 H-7Z", col, 4.5) + lines(["M-7,%s L7,%s" % (y, y - 12) for y in range(-280, 180, 26)], 3, line)


def axe():
    o = staff("#7b4a26", "#3d2212")
    o += P("M7,-300 C26,-304 40,-318 46,-334 C74,-290 74,-226 46,-182 C40,-198 26,-212 7,-216Z", STEEL, 5) + P("M46,-334 C74,-290 74,-226 46,-182 C56,-226 56,-290 46,-334Z", CREAM, 4) + P("M18,-290 C30,-272 30,-244 18,-226", "none", 3)
    o += P("M-7,-284 C-20,-286 -32,-296 -40,-306 C-46,-276 -46,-240 -40,-210 C-32,-220 -20,-230 -7,-232Z", STEEL2, 5) + P("M-11,-306 H11 V-210 H-11Z", GOLD, 4.5) + lines(["M-11,-288 H11", "M-11,-228 H11"], 3.5) + C(0, -258, 6, CRIMSON, 3) + P("M0,-346 L10,-306 H-10Z", STEEL, 4.5)
    return o


def halberd():
    o = staff("#7b4a26", "#3d2212")
    o += P("M0,-350 L13,-296 L7,-268 H-7 L-13,-296Z", STEEL, 5) + P("M0,-344 L13,-296 L7,-268 H0Z", STEEL2, 0, "none") + P("M0,-338 V-272", "none", 3)
    o += P("M7,-262 C22,-262 36,-274 44,-288 C58,-252 58,-220 42,-184 C34,-200 22,-208 7,-208Z", STEEL, 5) + P("M44,-288 C58,-252 58,-220 42,-184 C46,-220 48,-254 44,-288Z", CREAM, 3.5) + C(24, -236, 6, INK, 0)
    o += P("M-7,-262 C-24,-258 -38,-244 -46,-222 C-34,-228 -20,-226 -7,-216Z", STEEL2, 5) + P("M-11,-270 H11 V-200 H-11Z", GOLD, 4.5) + lines(["M-11,-252 H11", "M-11,-218 H11"], 3.5)
    o += P("M-9,-200 C-24,-176 -26,-160 -18,-140 L-8,-164 L0,-138 L8,-164 L18,-140 C26,-160 24,-176 9,-200Z", CRIMSON, 4)
    return o


def sceptre(s, jewel):
    o = P("M-7,-240 H7 V200 H-7Z", GOLD, 4.5) + "".join(P("M-12,%s H12 V%s H-12Z" % (y, y + 13), GOLD2, 4) for y in (-196, -120, -62))
    o += P("M-22,-228 C-10,-218 10,-218 22,-228 L16,-206 H-16Z", GOLD, 4.5) + G(P(SHAPE[s], INK, 16) + P(SHAPE[s], GOLD, 5, GOLD), "translate(0,-284) scale(.92)") + suit(s, 0, -284, 50, jewel) + C(0, -340, 8, CREAM, 4)
    return o


def rose():
    o = P("M0,-190 C6,-130 -6,-60 0,200", "none", 14) + P("M0,-190 C6,-130 -6,-60 0,200", "none", 6, GREEN)
    leaf = P("M0,0 C14,-30 44,-34 58,-18 C46,4 20,12 0,0Z", GREEN, 4.5) + P("M4,-2 C20,-12 36,-16 50,-17 M20,-9 l4,-12 M32,-13 l6,-9 M22,-9 l12,4", "none", 2.8)
    o += G(leaf, "translate(2,-120) rotate(-14)") + G(leaf, "translate(-1,-84) scale(-1,1) rotate(-8)")
    o += "".join(G(P("M0,-30 C26,-52 58,-30 48,0 C42,18 18,18 0,4Z", "#b8332a", 5) + P("M8,-22 C24,-32 38,-24 38,-6", "none", 3), "translate(0,-240) rotate(%s)" % a) for a in (0, 72, 144, 216, 288))
    o += C(0, -240, 27, "#d1503d", 5) + P("M-15,-238 C-14,-256 14,-258 16,-240 C16,-226 -4,-222 -6,-236 C-6,-246 8,-248 8,-238", "none", 3.5) + P("M-20,-246 C-20,-226 -4,-216 14,-222", "none", 3)
    return o


def tulip():
    o = P("M0,-200 C-6,-130 8,-60 0,200", "none", 14) + P("M0,-200 C-6,-130 8,-60 0,200", "none", 6, GREEN)
    o += P("M0,-40 C-40,-70 -52,-120 -44,-170 C-22,-140 -6,-100 0,-40Z", GREEN, 4.5) + P("M-6,-60 C-24,-90 -34,-120 -38,-148", "none", 3) + P("M2,-60 C34,-84 50,-120 46,-156 C24,-134 8,-104 2,-60Z", GREEN, 4.5) + P("M6,-72 C22,-92 34,-116 40,-138", "none", 3)
    o += P("M-20,-200 C-52,-222 -48,-274 -36,-318 C-22,-300 -10,-286 -4,-270Z M20,-200 C52,-222 48,-274 36,-318 C22,-300 10,-286 4,-270Z", CRIMSON, 5)
    o += P("M0,-332 C22,-300 34,-250 24,-212 C16,-190 -16,-190 -24,-212 C-34,-250 -22,-300 0,-332Z", "#d9742e", 5) + lines(["M0,-312 V-214", "M-13,-280 C-16,-256 -14,-232 -10,-216", "M13,-280 C16,-256 14,-232 10,-216", "M-36,-290 C-38,-260 -34,-234 -26,-218", "M36,-290 C38,-260 34,-234 26,-218"], 3)
    return o


def daisy():
    o = P("M0,-200 C8,-130 -6,-60 0,200", "none", 14) + P("M0,-200 C8,-130 -6,-60 0,200", "none", 6, GREEN)
    leaf = P("M0,0 C8,-26 26,-34 36,-28 C36,-20 44,-22 54,-14 C44,-8 44,0 34,0 C22,8 8,8 0,0Z", GREEN, 4.5) + P("M4,-2 C18,-12 32,-14 46,-14", "none", 2.8)
    o += G(leaf, "translate(3,-116) rotate(-18)") + G(leaf, "translate(-1,-78) scale(-1,1) rotate(-14)")
    o += P("M0,-150 C-20,-160 -34,-176 -38,-196", "none", 11) + P("M0,-150 C-20,-160 -34,-176 -38,-196", "none", 5, GREEN)
    fl = lambda n, r, c: "".join(G(P("M0,-9 C-11,-20 -13,-40 0,-48 C13,-40 11,-20 0,-9Z", c, 4.2) + P("M0,-18 V-34", "none", 2.6), "rotate(%.1f)" % (360 / n * i)) for i in range(n)) + C(0, 0, r, GOLD, 4) + "".join(C(6.5 * math.cos(a), 6.5 * math.sin(a), 1.8, GOLD2, 0) for a in (0, 1.26, 2.5, 3.77, 5.0))
    return o + G(fl(12, 14, CREAM), "translate(4,-262) scale(1.15)") + G(fl(10, 14, "#cdbde0"), "translate(-40,-206) scale(.55)")


def branch():
    o = P("M0,200 C-4,60 8,-60 0,-160 C-4,-220 6,-270 0,-300", "none", 14) + P("M0,200 C-4,60 8,-60 0,-160 C-4,-220 6,-270 0,-300", "none", 6, "#7b4a26")
    leaf = P("M0,0 C10,-26 34,-40 60,-38 C54,-12 30,6 0,0Z", GREEN, 4.5) + P("M4,-3 C20,-14 36,-24 52,-32", "none", 2.8)
    for y, a, k in ((-60, 0, .8), (-104, -4, .92), (-150, -8, .95), (-196, -14, .9), (-238, -22, .8)):
        o += G(leaf, "translate(2,%s) rotate(%s) scale(%s)" % (y, a, k)) + G(leaf, "translate(-2,%s) scale(-%s,%s) rotate(%s)" % (y - 20, k, k, a))
    o += G(leaf, "translate(0,-290) rotate(-52) scale(.95)") + "".join(C(x, y, 7.5, CRIMSON, 3.5) for x, y in ((22, -78), (-22, -122), (22, -170), (-20, -216)))
    return o


def arrow(f1):
    o = P("M-6,-290 H6 V200 H-6Z", "#8a5a2e", 4.5) + P("M0,-350 L24,-284 L6,-294 H-6 L-24,-284Z", STEEL, 5) + P("M0,-340 L24,-284 L6,-294 H0Z", STEEL2, 0, "none") + P("M-10,-290 H10 V-262 H-10Z", GOLD, 4.5) + P("M-10,-276 H10", "none", 3)
    for y in (-226, -150):
        o += P("M-6,%s C-30,%s -40,%s -38,%s L-6,%sZ" % (y + 50, y + 34, y + 10, y - 16, y + 12), f1, 4.5) + P("M6,%s C30,%s 40,%s 38,%s L6,%sZ" % (y + 50, y + 34, y + 10, y - 16, y + 12), f1, 4.5)
        o += lines(["M-8,%s L-30,%s" % (y + 34, y + 10), "M-8,%s L-34,%s" % (y + 22, y - 4), "M8,%s L30,%s" % (y + 34, y + 10), "M8,%s L34,%s" % (y + 22, y - 4)], 2.8)
    return o


def orb(jewel, s):
    o = C(0, 0, 40, GOLD, 5) + P("M24,-32 A40,40 0 0 1 -8,39 C22,30 34,0 24,-32Z", GOLD2, 0, "none") + C(0, 0, 40, "none", 5)
    o += band("M-39,-4 C-18,10 18,10 39,-4", 12, jewel, CREAM, 15, 6, 3.5) + band("M-3,-39 C-10,-20 -8,-8 -5,3", 9, jewel, None, edge=3.5)
    return o + P("M-10,-50 H10 L6,-38 H-6Z", GOLD2, 4) + G(P(SHAPE[s], INK, 22) + P(SHAPE[s], GOLD, 4, GOLD), "translate(0,-66) scale(.36)")


def fan(c1, c2):
    o, n = "", 9
    for i in range(n):
        a0, a1 = math.radians(-172 + 164 / n * i), math.radians(-172 + 164 / n * (i + 1))
        p = lambda a, r: "%.1f,%.1f" % (r * math.cos(a), r * math.sin(a))
        am = (a0 + a1) / 2
        o += P("M0,0 L%s Q%s %sZ" % (p(a0, 92), p(am, 106), p(a1, 92)), c1 if i % 2 else c2, 3.6) + P("M%s L%s L%s" % (p(a0, 60), p(am, 66), p(a1, 60)), "none", 3.5, GOLD) + '<circle cx="%.1f" cy="%.1f" r="4.5" fill="%s"/>' % (80 * math.cos(am), 80 * math.sin(am), CREAM)
    return o + C(0, 0, 8, GOLD, 4)


def cup(jewel):
    o = P("M-34,-66 H34 C36,-30 20,-14 7,-10 L7,14 H-7 L-7,-10 C-20,-14 -36,-30 -34,-66Z", GOLD, 5) + P("M14,-66 H34 C36,-30 20,-14 7,-10 C16,-26 18,-44 14,-66Z", GOLD2, 0, "none") + '<ellipse cx="0" cy="-66" rx="34" ry="9" fill="#7c1f1c" stroke="%s" stroke-width="4.5"/>' % INK
    return o + beads("M-29,-44 C-12,-37 12,-37 29,-44", 15, 7, jewel) + P("M-24,28 C-12,14 12,14 24,28Z", GOLD, 4.5)


def falcon(c1, c2):
    o = P("M-16,30 L-30,74 L-14,66 L-6,76 L6,34Z", c2, 4.5) + lines(["M-18,40 L-22,64", "M-8,40 L-10,66"], 2.8)
    o += P("M-6,-52 C14,-56 26,-40 24,-26 C36,-8 30,24 6,38 C-18,42 -32,22 -28,-4 C-26,-18 -22,-24 -20,-32 L-34,-30 C-34,-42 -22,-52 -6,-52Z", c1, 5)
    o += P("M22,-20 C38,0 30,30 -4,56 C-10,36 0,0 22,-20Z", c2, 4.5) + lines(["M16,-4 C14,14 6,30 0,42", "M24,2 C22,18 14,30 6,40"], 2.8) + lines(["M-18,0 l6,6 l6,-6", "M-20,14 l6,6 l6,-6", "M-8,-12 l5,5 l5,-5"], 2.8)
    return o + P("M-20,-46 L-36,-40 C-38,-32 -34,-28 -30,-26 C-28,-32 -24,-34 -18,-34Z", GOLD, 3.5) + C(-9, -40, 5.5, GOLD, 3) + C(-9, -40, 2, INK, 0)


def body(D, k):
    """mantle, breast, collar and sleeves"""
    m1, m2, br, sl = (D.cloth(*q) for q in (k["mantle"], k["lapel"], k["breast"], k["sleeve"]))
    trim, bead = k["trim"], k["bead"]
    left = P("M326,338 C280,350 208,356 184,404 C158,456 150,520 146,640 L330,640 L352,360Z", m1, 5.5)
    left += P("M326,338 C284,350 232,358 206,384 C212,420 232,446 262,452 C292,430 316,398 344,352Z", m2, 5) + band("M206,384 C212,420 232,446 262,452 C288,434 308,408 330,374", 12, trim, bead, 16, 7, 4)
    o = left + mirror(left)
    o += P("M330,330 L420,330 L462,640 L288,640Z", br, 5) + band("M334,336 C326,430 312,540 296,640", 17, trim, bead, 20, 9) + mirror(band("M334,336 C326,430 312,540 296,640", 17, trim, bead, 20, 9))
    if k.get("buttons"):
        o += P("M375,350 V640", "none", 3.5) + "".join(C(375, y, 9, k["buttons"], 4) + C(375, y, 3, INK, 0) for y in range(396, 600, 30))
    # the sleeves, the arm bent up to the hand
    s = P("M526,470 C506,490 484,560 470,650 L650,650 L640,470Z", sl, 5.5) + band("M520,476 C544,486 576,484 602,468", 22, k["cuff"], bead, 17, 8)
    return o + s


COURT = {
    # mantle, lapel, breast, sleeve: (cloth, ground, drawing, accent, suit)
    (SPADE, "K"): dict(mantle=("lozenge", NAVY, GOLD, CREAM), lapel=("ermine", CREAM, INK, INK), breast=("suits", CRIMSON, INK, GOLD, SPADE), sleeve=("stripes", CRIMSON, NAVY, GOLD), trim=GOLD, bead=CREAM, cuff=GOLD,
                       hair=("#2f2926", "#75675a"), head=("king", "balls", CRIMSON, NAVY, CRIMSON), beard="long", iris="#4a6a7a", hold=("sword", CRIMSON), other="flat", ring=CRIMSON, age=1),
    (HEART, "K"): dict(mantle=("suits", CRIMSON, GOLD, CREAM, HEART), lapel=("ermine", CREAM, INK, INK), breast=("lozenge", NAVY, GOLD, CREAM), sleeve=("waves", NAVY, GOLD, CREAM), trim=GOLD, bead=CRIMSON, cuff=CREAM,
                       hair=("#a5521f", "#5a260c"), head=("king", "lilies", NAVY, CRIMSON, NAVY), beard="curls", iris="#3f6a48", hold=("sceptre", HEART, CRIMSON), other="orb", ring=NAVY, flip=1),
    (DIAMOND, "K"): dict(mantle=("quatre", TEAL, GOLD, CREAM), lapel=("scales", GOLD, INK, CRIMSON), breast=("suits", CREAM, CRIMSON, TEAL, DIAMOND), sleeve=("stripes", GOLD, CRIMSON, INK), trim=CRIMSON, bead=GOLD, cuff=CREAM,
                         hair=("#d8cdb4", "#83765f"), head=("king", "dome", CRIMSON, TEAL, CRIMSON), beard="fork", iris="#39657c", hold=("axe",), other="flat", ring=TEAL, age=1),
    (CLUB, "K"): dict(mantle=("scales", GREEN, INK, GOLD), lapel=("ermine", CREAM, INK, INK), breast=("checks", GOLD, CRIMSON, INK), sleeve=("lozenge", CRIMSON, GOLD, CREAM), trim=GOLD, bead=GREEN, cuff=CREAM,
                      hair=("#6b4020", "#2e1809"), head=("king", "leaves", GREEN, CRIMSON, GREEN), beard="square", iris="#6a4a24", hold=("sceptre", CLUB, GREEN), other="orb", ring=GREEN, flip=1),
    (SPADE, "Q"): dict(mantle=("quatre", NAVY, GOLD, CREAM), lapel=("lozenge", CRIMSON, GOLD, CREAM), breast=("suits", GOLD, INK, CRIMSON, SPADE), sleeve=("stripes", NAVY, CREAM, GOLD), trim=GOLD, bead=CREAM, cuff=CRIMSON,
                       hair=("#2f2926", "#75675a"), head=("long", "queen", CRIMSON, NAVY, CRIMSON), veil=(CRIMSON, GOLD), iris="#4a5c78", hold=("sceptre", SPADE, NAVY), other="flat", ring=CRIMSON),
    (HEART, "Q"): dict(mantle=("lozenge", CRIMSON, GOLD, CREAM), lapel=("scales", CREAM, INK, CRIMSON), breast=("waves", NAVY, GOLD, CREAM), sleeve=("suits", GOLD, CRIMSON, NAVY, HEART), trim=GOLD, bead=NAVY, cuff=NAVY,
                       hair=("#a5521f", "#5a260c"), head=("curls", "tall", NAVY, CRIMSON, NAVY), iris="#3f6a48", hold=("rose",), other="flat", ring=NAVY, flip=1),
    (DIAMOND, "Q"): dict(mantle=("suits", GOLD, CRIMSON, INK, DIAMOND), lapel=("waves", TEAL, CREAM, GOLD), breast=("lozenge", CREAM, TEAL, CRIMSON), sleeve=("stripes", TEAL, CRIMSON, CREAM), trim=CRIMSON, bead=GOLD, cuff=GOLD,
                         hair=("#dba83c", "#8a5a14"), head=("braids", "queen", TEAL, CRIMSON, TEAL), veil=(TEAL, CREAM), iris="#3b6e8c", hold=("tulip",), other="flat", ring=CRIMSON),
    (CLUB, "Q"): dict(mantle=("stripes", GREEN, GOLD, INK), lapel=("ermine", CREAM, INK, INK), breast=("quatre", CRIMSON, GOLD, CREAM), sleeve=("suits", CREAM, GREEN, CRIMSON, CLUB), trim=GOLD, bead=CRIMSON, cuff=CRIMSON,
                      hair=("#6b4020", "#2e1809"), head=("net", "tall", CRIMSON, GREEN, CRIMSON), veil=("#d8ad5a", GREEN), iris="#6a4a24", hold=("daisy",), other="fan", ring=GREEN, flip=1),
    (SPADE, "J"): dict(mantle=("stripes", NAVY, CRIMSON, GOLD), lapel=("scales", GOLD, INK, NAVY), breast=("lozenge", CREAM, NAVY, CRIMSON), sleeve=("checks", CRIMSON, NAVY, GOLD), trim=CREAM, bead=CRIMSON, cuff=GOLD, buttons=GOLD,
                       hair=("#2f2926", "#75675a"), head=("page", "beret", CRIMSON, NAVY, CREAM), lip=1, iris="#4a5c78", hold=("halberd",), other="flat", ring=None),
    (HEART, "J"): dict(mantle=("quatre", CRIMSON, GOLD, CREAM), lapel=("lozenge", NAVY, GOLD, CREAM), breast=("stripes", CREAM, CRIMSON, NAVY), sleeve=("waves", CRIMSON, CREAM, GOLD), trim=GOLD, bead=NAVY, cuff=NAVY, buttons=NAVY,
                       hair=("#dba83c", "#8a5a14"), head=("page", "split", CRIMSON, NAVY, CREAM), iris="#3b6e8c", hold=("branch",), other="cup", ring=None, flip=1),
    (DIAMOND, "J"): dict(mantle=("lozenge", TEAL, GOLD, CREAM), lapel=("stripes", CRIMSON, GOLD, CREAM), breast=("scales", GOLD, CRIMSON, INK), sleeve=("suits", CREAM, CRIMSON, TEAL, DIAMOND), trim=CREAM, bead=TEAL, cuff=CRIMSON, buttons=CREAM,
                         hair=("#8a5426", "#40210b"), head=("wavy", "brim", CRIMSON, TEAL, CREAM), lip=2, iris="#4c7040", hold=("sword", TEAL), other="flat", ring=None),
    (CLUB, "J"): dict(mantle=("checks", GREEN, GOLD, CREAM), lapel=("waves", CRIMSON, GOLD, CREAM), breast=("suits", CREAM, GREEN, CRIMSON, CLUB), sleeve=("stripes", GREEN, GOLD, CRIMSON), trim=GOLD, bead=CRIMSON, cuff=CREAM, buttons=CRIMSON,
                      hair=("#a5521f", "#5a260c"), head=("wavy", "plume", GREEN, CRIMSON, CREAM), lip=1, iris="#4c7040", hold=("arrow", CRIMSON), other="falcon", ring=None, flip=1),
}


def half(s, r, D):
    k = COURT[(s, r)]
    hair, line = k["hair"]
    style, top, c1, c2, c3 = k["head"]
    o = ""
    if k.get("veil"):
        v = P("M-60,-84 C-104,-60 -104,20 -112,70 C-116,110 -128,150 -140,190 L150,190 C138,150 126,110 122,70 C114,20 114,-60 68,-84Z", k["veil"][0], 5)
        v += beads("M-66,-70 C-94,-44 -94,24 -101,72 C-105,104 -112,130 -120,160 M74,-70 C104,-44 104,24 111,72 C115,104 122,130 130,160", 17, 8, k["veil"][1])
        o += G(v, "translate(375,250)")
    o += body(D, k)
    item = {"sword": sword, "axe": axe, "sceptre": sceptre, "rose": rose, "tulip": tulip, "daisy": daisy, "halberd": halberd, "branch": branch, "arrow": arrow}[k["hold"][0]](*k["hold"][1:])
    x = {"axe": 518, "halberd": 524}.get(k["hold"][0], 534)
    # neck and collar
    if r == "Q":
        o += P("M345,296 C348,330 340,344 322,356 C346,392 404,392 428,356 C410,344 402,330 405,296Z", SKIN, 4.5) + P("M352,312 C368,330 390,328 404,308 L405,330 C390,344 362,340 350,326Z", SKIN2, 0, "none")
        o += beads("M330,360 C350,386 400,386 420,360", 15, 9, CREAM) + P("M375,380 l9,13 l-9,13 l-9,-13Z", c2, 4)
    elif r == "J":
        o += P("M348,290 L348,336 H404 L404,290Z", SKIN2, 4.5)
        ruff = "".join(P("M%.1f,%.1f q%.1f,%.1f %.1f,%.1f" % (375 + 66 * math.cos(a), 332 + 20 * math.sin(a), 0, 0, 0, 0), "none", 0) for a in (0,))
        n = 11
        pts = [(375 + 72 * math.cos(math.pi * i / n), 330 + 26 * math.sin(math.pi * i / n)) for i in range(n + 1)]
        d = "M%.1f,%.1f " % pts[0] + " ".join("A9,9 0 0 1 %.1f,%.1f" % q for q in pts[1:]) + " C330,318 420,318 %.1f,%.1fZ" % pts[0]
        o += ruff + P(d, CREAM, 4.5) + lines(["M%.1f,%.1f L%.1f,%.1f" % (375 + (px - 375) * .55, 326 + (py - 330) * .3, px, py) for px, py in pts[1:-1]], 2.8)
    head = hair_sides(style, hair, line, k["trim"]) + face(r == "Q", k["iris"], hair if s != DIAMOND or r != "K" else "#9b8e74", age=k.get("age", 0))
    if r == "Q":                                                                          # the hair line on the forehead
        head += P("M-52,-52 C-36,-60 -16,-62 -5,-74 C8,-62 38,-60 58,-50 L62,-84 L-54,-84Z", hair, 4.5) + lines(["M-42,-60 C-30,-64 -18,-68 -12,-76", "M46,-58 C32,-64 14,-66 4,-76"], 3, line)
    if r == "J":
        head += P("M-52,-34 C-46,-48 -38,-50 -30,-46 C-22,-52 -12,-50 -4,-44 C6,-52 20,-52 28,-44 C40,-50 54,-44 60,-30 L64,-80 L-56,-80Z", hair, 4.5) + lines(["M-40,-52 C-40,-58 -36,-64 -34,-70", "M-14,-52 C-14,-58 -10,-64 -10,-70", "M16,-52 C16,-58 16,-64 14,-70", "M44,-48 C44,-56 42,-62 38,-70"], 3, line)
    if k.get("beard"):
        head += {"long": beard_long, "curls": beard_curls, "fork": beard_fork, "square": beard_square}[k["beard"]](hair, line) + moustache(hair, line)
        head += P("M-24,45 C-18,41 -8,41 -2,45 C-8,55 -18,55 -24,45Z", "#a63a2c", 3)
    if k.get("lip"):
        head += moustache(hair, line, False) + (P("M-22,56 C-16,52 -8,52 -2,56 C-4,74 -8,82 -12,86 C-16,82 -20,74 -22,56Z", hair, 3.5) if k["lip"] == 2 else "")
    head += hat(top, c1, c2, c3) if r == "J" else crown(top, c1, c2, c3)
    o += G(head, "translate(%s,250)%s" % (375 if not k.get("flip") else 375, " scale(-1,1)" if k.get("flip") else ""))
    # the hands: one with the staff, flower or weapon, the other on the breast or with something of its own
    o += G(item, "translate(%s,416)" % x) + hand(x, 416, 0, 1.0, ring=k["ring"])
    other = k["other"]
    if other == "flat":
        sl = P("M146,470 C176,474 214,470 246,452 L262,496 C230,520 190,530 146,532Z", D.cloth(*k["sleeve"]), 5) + band("M246,446 C256,462 262,480 264,500", 20, k["cuff"], k["bead"], 17, 8)
        o += sl + hand_flat(306, 474, -4, 1.0, k["ring"])
    else:
        thing = {"orb": lambda: G(orb(c2, s), "translate(228,400)"), "fan": lambda: G(fan(GREEN, CREAM), "translate(236,432) scale(.94)"), "cup": lambda: G(cup(NAVY), "translate(232,404)"), "falcon": lambda: G(falcon("#b98a55", "#6b4020"), "translate(236,366)")}[other]()
        sl = P("M146,500 C160,486 172,480 186,478 L248,484 C258,520 262,570 266,640 L146,640Z", D.cloth(*k["sleeve"]), 5) + band("M176,484 C200,496 228,498 252,488", 22, k["cuff"], k["bead"], 17, 8)
        if other == "orb":                                                                # lying in the open hand
            o += P("M206,488 C190,470 184,450 192,440 C200,436 206,446 214,452 L246,452 C254,446 262,436 270,440 C276,452 264,472 244,490Z", SKIN, 4.5) + sl + thing + "".join(P("M%s,%s c-2,-14 12,-18 14,-6 l0,12" % (x0, y0), SKIN, 4) for x0, y0 in ((198, 446), (246, 446)))
        else:
            o += (thing if other != "falcon" else "") + mirror(hand(236, 436, 0, .92, ring=k["ring"]), 236) + (thing if other == "falcon" else "") + sl
    return o


def court(s, r, key):
    D = Defs(key)
    h = half(s, r, D)
    cy = H / 2
    clip = '<clipPath id="%s_c"><path d="M%s,%s H%s V%s L%s,%sZ"/></clipPath>' % (key, X0, Y0, X1, cy - SLOPE, X0, cy + SLOPE)
    pip = suit(s, 212, 122, 82, more='stroke="%s" stroke-width="0"' % INK)
    one = '<g clip-path="url(#%s_c)">%s%s</g>' % (key, h, pip)
    k = COURT[(s, r)]
    o = "<defs>%s%s</defs>" % (D.body, clip) + one + G(one, "rotate(180 375 %s)" % cy)
    line = "M%s,%s L%s,%s" % (X0 - 20, cy + SLOPE * 1.094, X1 + 20, cy - SLOPE * 1.094)      # the sash between the two halves
    o += '<clipPath id="%s_f"><rect x="%s" y="%s" width="%s" height="%s"/></clipPath><g clip-path="url(#%s_f)">' % (key, X0, Y0, X1 - X0, Y1 - Y0, key) + band(line, 40, k["cuff"] if k["cuff"] != k["trim"] else NAVY, None) + band(line, 24, k["trim"], None, edge=3.5)
    n = 9
    for i in range(n):
        t = (i + .5) / n
        x, y = X0 + (X1 - X0) * t, cy + SLOPE - 2 * SLOPE * t
        a = math.degrees(math.atan2(-2 * SLOPE, X1 - X0))
        o += G(P("M-12,0 L0,-9 L12,0 L0,9Z", CRIMSON if k["trim"] != CRIMSON else CREAM, 3.2) if i % 2 == 0 else C(0, 0, 6, CREAM if k["trim"] != CREAM else GOLD, 3.2), "translate(%.1f,%.1f) rotate(%.1f)" % (x, y, a))
    o += "</g>"
    o += '<rect x="%s" y="%s" width="%s" height="%s" fill="none" stroke="%s" stroke-width="5"/>' % (X0, Y0, X1 - X0, Y1 - Y0, INK)
    o += '<rect x="%s" y="%s" width="%s" height="%s" fill="none" stroke="%s" stroke-width="3"/>' % (X0 - 9, Y0 - 9, X1 - X0 + 18, Y1 - Y0 + 18, NAVY)
    return o + index(s, r)


# --- the other cards -------------------------------------------------------------------------------------------------------------------------

def index(s, r):
    c = SUIT_INK[s]
    sx, sy = {"10": (.60, 1), "Q": (.84, .79), "K": (.78, 1), "A": (.80, 1), "J": (1.04, .765)}.get(r, (.98, 1))     # J and Q go below the line: squeezed to the height of the others
    one = '<text transform="translate(86,%s) scale(%s,%s)" font-family="Rockwell" font-weight="bold" font-size="176" text-anchor="middle" fill="%s"%s>%s</text>' % (48 + 118 * sy, sx, sy, c, ' letter-spacing="-14"' if r == "10" else "", r)
    one += suit(s, 86, 236, 98)
    return one + G(one, "rotate(180 375 535)")


def pips(s, n):
    xl, xm, xr, y0, y1 = 242, 375, 508, 180, 890
    yq = lambda t: y0 + (y1 - y0) * t
    lr = lambda t: [(xl, t), (xr, t)]
    P_ = {2: [(xm, 0), (xm, 1)], 3: [(xm, 0), (xm, .5), (xm, 1)], 4: lr(0) + lr(1), 5: lr(0) + lr(1) + [(xm, .5)], 6: lr(0) + lr(.5) + lr(1), 7: lr(0) + lr(.5) + lr(1) + [(xm, .25)],
          8: lr(0) + lr(.5) + lr(1) + [(xm, .25), (xm, .75)], 9: lr(0) + lr(1 / 3) + lr(2 / 3) + lr(1) + [(xm, .5)], 10: lr(0) + lr(1 / 3) + lr(2 / 3) + lr(1) + [(xm, 1 / 6), (xm, 5 / 6)]}[n]
    return "".join(suit(s, x, yq(t), 150 if n < 9 else 130, flip=t > .5001) for x, t in P_) + index(s, str(n))


def ace(s):
    if s != SPADE:
        c = SUIT_INK[s]
        o = suit(s, 375, 535, 300)
        o += G(P(SHAPE[s], "none", 1.6, c), "translate(375,535) scale(3.62)") + G(P(SHAPE[s], "none", 1.2, PAPER), "translate(375,535) scale(2.55)")
        o += suit(s, 375, 535, 92, PAPER) + suit(s, 375, 535, 62, c)
        return o + index(s, "A")
    # the ornate one
    sp = SHAPE[SPADE]
    o = G(P(sp, "none", 1.3), "translate(375,535) scale(5.35)") + G(P(sp, INK, 0, "none"), "translate(375,535) scale(4.95)")
    o += G(P(sp, "none", 1.0, PAPER), "translate(375,538) scale(4.45)")
    leaf = "M0,0 C10,-16 30,-22 46,-16 C38,-2 18,8 0,0Z"
    scroll = P("M0,40 C-30,36 -70,40 -92,12 C-108,-12 -92,-42 -66,-40 C-46,-38 -40,-14 -56,-6 C-66,-2 -74,-12 -68,-20", "none", 6.5, PAPER) + P("M-30,38 C-60,56 -100,54 -122,30 C-134,16 -132,-2 -120,-6 C-110,-8 -106,4 -114,10", "none", 5, PAPER)
    scroll += P("M-6,18 C-30,-10 -34,-50 -14,-84 C-4,-100 -10,-118 -22,-116 C-32,-112 -28,-98 -20,-100", "none", 6, PAPER)
    scroll += "".join(P(leaf, PAPER, 0, "none", 'transform="translate(%s,%s) rotate(%s) scale(%s)"' % q) for q in ((-92, 14, 150, .8), (-62, 38, 100, .7), (-98, -30, 215, .75), (-36, -30, 200, .7), (-34, -62, 220, .62), (-112, 40, 120, .7), (-22, 8, 175, .6)))
    scroll += "".join('<circle cx="%s" cy="%s" r="%s" fill="%s"/>' % (x, y, r, PAPER) for x, y, r in ((-66, -58, 5), (-44, 62, 5), (-84, 62, 4.5), (-140, 26, 4.5), (-46, -96, 4.5)))
    o += G(scroll + G(scroll, "scale(-1,1)"), "translate(375,592)")
    rosette = "".join(P("M0,-12 C-14,-26 -12,-44 0,-54 C12,-44 14,-26 0,-12Z", PAPER, 0, "none", 'transform="rotate(%s)"' % a) for a in range(0, 360, 45)) + "".join('<circle cx="%.1f" cy="%.1f" r="4.5" fill="%s"/>' % (48 * math.cos(math.radians(a)), 48 * math.sin(math.radians(a)), PAPER) for a in range(22, 382, 45))
    o += G(C(0, 0, 66, INK, 4.5, PAPER) + rosette + C(0, 0, 12, INK, 4, PAPER) + suit(SPADE, 0, 0, 14, PAPER), "translate(375,594)")
    o += G(P("M0,-58 C12,-30 30,-14 0,20 C-30,-14 -12,-30 0,-58Z", PAPER, 0, "none") + P("M0,-34 C6,-18 12,-8 0,8 C-12,-8 -6,-18 0,-34Z", INK, 0, "none"), "translate(375,436)")
    o += "".join('<circle cx="375" cy="%s" r="%s" fill="%s"/>' % (y, r, PAPER) for y, r in ((364, 5), (346, 4), (332, 3), (470, 4.5)))
    # laurel below and small ornaments above and below
    twig = P("M0,0 C-60,10 -110,-4 -150,-46", "none", 5) + "".join(P(leaf, INK, 0, "none", 'transform="translate(%s,%s) rotate(%s) scale(.82)"' % q) for q in ((-20, 3, 160), (-26, 4, 215), (-56, 4, 170), (-62, 3, 228), (-92, -6, 186), (-96, -8, 242), (-124, -22, 202), (-126, -26, 256), (-148, -44, 232)))
    o += G(twig + G(twig, "scale(-1,1)") + C(0, 0, 9, INK, 0), "translate(375,884)") + G(twig + G(twig, "scale(-1,1)") + C(0, 0, 9, INK, 0), "translate(375,186) scale(1,-1)")
    return o + index(SPADE, "A")


def back():
    c = "#8f211d"
    x0, y0, x1, y1 = 40, 40, 710, 1030
    o = '<rect x="%s" y="%s" width="%s" height="%s" rx="20" fill="%s"/>' % (x0, y0, x1 - x0, y1 - y0, c)
    o += '<rect x="52" y="52" width="646" height="966" rx="12" fill="none" stroke="%s" stroke-width="4"/>' % PAPER
    # rope border
    o += P("M76,76 H674 V994 H76Z", "none", 20, PAPER)
    for d, n in (("M76,76 H674", 26), ("M76,994 H674", 26), ("M76,76 V994", 40), ("M674,76 V994", 40)):
        o += P(d, "none", 13, c, 'pathLength="%d" stroke-dasharray="0.004 0.996"' % n) + P(d, "none", 5, PAPER, 'pathLength="%d" stroke-dasharray="0.004 0.996"' % n)
    o += '<rect x="96" y="96" width="558" height="878" fill="none" stroke="%s" stroke-width="4"/>' % PAPER
    # the field: a net of stars with a blossom in every mesh
    px, py = 558 / 6.0, 878 / 9.0
    f = ""
    for i in range(7):
        for j in range(10):
            f += G("".join(P("M0,-6 C-8,-15 -7,-24 0,-30 C7,-24 8,-15 0,-6Z", PAPER, 0, "none", 'transform="rotate(%s)"' % a) for a in range(0, 360, 60)) + C(0, 0, 5, PAPER, 0), "translate(%.2f,%.2f)" % (96 + px * i, 96 + py * j))
    for i in range(6):
        for j in range(9):
            m = P("M0,-40 C5,-16 14,-6 38,0 C14,6 5,16 0,40 C-5,16 -14,6 -38,0 C-14,-6 -5,-16 0,-40Z", "none", 4.5, PAPER) + C(0, 0, 8, PAPER, 0) + C(0, 0, 3.4, c, 0)
            m += "".join('<circle cx="%s" cy="%s" r="4.4" fill="%s"/>' % (x, y, PAPER) for x, y in ((21, 21), (-21, 21), (21, -21), (-21, -21)))
            f += G(m, "translate(%.2f,%.2f)" % (96 + px * (i + .5), 96 + py * (j + .5)))
    o += '<clipPath id="bk"><rect x="98" y="98" width="554" height="874"/></clipPath><g clip-path="url(#bk)">%s</g>' % f
    # corners and the middle
    quarter = P("M0,0 H150 A150,150 0 0 1 0,150Z", c, 5, PAPER) + P("M0,132 A132,132 0 0 0 132,0", "none", 9, PAPER, 'stroke-dasharray="0.1 17.3"') + P("M0,112 A112,112 0 0 0 112,0", "none", 4, PAPER)
    quarter += "".join(G(P("M34,0 C52,-14 78,-14 98,0 C78,14 52,14 34,0Z", PAPER, 0, "none") + P("M52,0 C62,-5 74,-5 84,0 C74,5 62,5 52,0Z", c, 0, "none"), "rotate(%s)" % a) for a in (13, 45, 77)) + P("M28,0 A28,28 0 0 1 0,28", "none", 5, PAPER) + P("M0,0 H16 A16,16 0 0 1 0,16Z", PAPER, 0, "none")
    for sx, sy, x, y in ((1, 1, 98, 98), (-1, 1, 652, 98), (1, -1, 98, 972), (-1, -1, 652, 972)):
        o += G(quarter, "translate(%s,%s) scale(%s,%s)" % (x, y, sx, sy))
    mid = '<ellipse rx="176" ry="236" fill="%s" stroke="%s" stroke-width="5"/><ellipse rx="160" ry="220" fill="none" stroke="%s" stroke-width="10" stroke-linecap="round" pathLength="60" stroke-dasharray="0.004 0.996"/><ellipse rx="142" ry="202" fill="none" stroke="%s" stroke-width="4"/>' % (c, PAPER, PAPER, PAPER)
    petal = P("M0,-34 C-24,-62 -20,-100 0,-124 C20,-100 24,-62 0,-34Z", PAPER, 0, "none") + P("M0,-50 C-10,-66 -8,-88 0,-102 C8,-88 10,-66 0,-50Z", c, 0, "none") + C(0, -76, 4.5, PAPER, 0)
    mid += G("".join(G(petal, "rotate(%s)" % a) for a in range(0, 360, 45)) + "".join(G(P("M0,-60 L0,-112", "none", 4.5, PAPER) + C(0, -118, 8, PAPER, 0), "rotate(%s)" % (a + 22.5)) for a in range(0, 360, 45)), "scale(1,1.36)")
    mid += C(0, 0, 40, c, 5, PAPER) + "".join(P("M0,-6 C-9,-16 -8,-26 0,-32 C8,-26 9,-16 0,-6Z", PAPER, 0, "none", 'transform="rotate(%s)"' % a) for a in range(0, 360, 45)) + C(0, 0, 6, PAPER, 0)
    return o + G(mid, "translate(375,535)")


def card(col, row):
    if col == 13:
        return back() if row == 0 else ""
    r = RANKS[col]
    return ace(row) if col == 0 else court(row, r, "s%d%s" % (row, r)) if col > 9 else pips(row, int(r))


# --- photographing ---------------------------------------------------------------------------------------------------------------------------

def shoot(cells, png, w, h, bg=PAPER):
    """cells: (svg body, x, y, width, height in pixels); the drawing is squeezed to fit"""
    d = tempfile.mkdtemp()
    if os.path.exists(png):
        os.remove(png)
    page = '<!doctype html><meta charset="utf-8"><body style="margin:0;background:%s">' % bg + "".join(
        '<svg style="position:absolute;left:%.4fpx;top:%.4fpx" width="%.4f" height="%.4f" viewBox="0 0 %d %d" preserveAspectRatio="none"><rect width="100%%" height="100%%" fill="%s"/>%s</svg>' % (x, y, cw, ch, W, H, PAPER, b) for b, x, y, cw, ch in cells)
    f = os.path.join(d, "cards.html")
    open(f, "w", encoding="utf-8").write(page)
    subprocess.run([EDGE, "--headless=new", "--disable-gpu", "--hide-scrollbars", "--force-device-scale-factor=1", "--user-data-dir=" + os.path.join(d, "u"),
                    "--window-size=%d,%d" % (w, h), "--screenshot=" + png, "file:///" + f.replace("\\", "/")], check=True, timeout=180, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
    for _ in range(60):                                                                   # Edge goes on in the background
        if os.path.exists(png) and os.path.getsize(png) > 1000:
            return
        time.sleep(1)
    raise RuntimeError("no picture from Edge: " + png)


def preview(png, names, cw=500, per=4):
    """python build_playing_cards_g08.py preview <png> <width> 10,0 11,0 ..."""
    ch = int(cw * H / W)
    cells = [(card(*n), 10 + (cw + 10) * (i % per), 10 + (ch + 10) * (i // per), cw, ch) for i, n in enumerate(names)]
    shoot(cells, png, 10 + (cw + 10) * min(per, len(names)), 10 + (ch + 10) * ((len(names) + per - 1) // per), "#3d5a48")


# --- the sheet: every card in its cell, worn by many hands ------------------------------------------------------------------------------------

def noise(rng, h, w, cells):
    """smooth random field 0..1, about `cells` hills over the short side of a card; two turned layers, so that no squares show"""
    import numpy as np
    X, Y = np.meshgrid((np.arange(w) + .5) / w * cells, (np.arange(h) + .5) / h * cells * H / W)
    out = 0
    for angle in rng.uniform(.3, 1.2, 2) + (0, .8):
        x, y = X * math.cos(angle) - Y * math.sin(angle), X * math.sin(angle) + Y * math.cos(angle)
        x, y = x - x.min(), y - y.min()
        ix, iy = x.astype(int), y.astype(int)
        g = rng.random((iy.max() + 2, ix.max() + 2))
        fx, fy = x - ix, y - iy
        fx, fy = fx * fx * (3 - 2 * fx), fy * fy * (3 - 2 * fy)
        out = out + (g[iy, ix] * (1 - fx) + g[iy, ix + 1] * fx) * (1 - fy) + (g[iy + 1, ix] * (1 - fx) + g[iy + 1, ix + 1] * fx) * fy
    return np.clip((out / 2 - .5) * 1.35 + .5, 0, 1)


def aged(img, seed, plain=False):
    """img: rows x columns x 3, sRGB 0..1"""
    import numpy as np
    rng = np.random.default_rng(seed)
    h, w = img.shape[:2]
    smooth = lambda v, a, b: (lambda q: q * q * (3 - 2 * q))(np.clip((v - a) / (b - a), 0, 1))
    X, Y = np.meshgrid((np.arange(w) + .5) / w * 7.5, (np.arange(h) + .5) / h * 10.7)     # in cm
    big, mid, small = noise(rng, h, w, 2.2), noise(rng, h, w, 7), noise(rng, h, w, 34)
    fine = noise(rng, h, w, 71)
    grain = rng.random((h, w))
    # how far from the edge of the card with its round corners
    qx, qy = np.abs(X - 3.75) - (3.75 - .45), np.abs(Y - 5.35) - (5.35 - .45)
    edge = -(np.hypot(np.maximum(qx, 0), np.maximum(qy, 0)) + np.minimum(np.maximum(qx, qy), 0) - .45)
    corner = np.hypot(np.minimum(X, 7.5 - X), np.minimum(Y, 10.7 - Y))
    ink = 1 - smooth(img.min(axis=2), .30, .74)                                           # 1 where something dark or strong is printed
    paper = np.array([.937, .894, .788])
    out = img + (paper - img) * (ink * (.03 + .05 * smooth(small * .45 + fine * .25 + mid * .3, .45, .8)))[..., None]     # the print is a little rubbed off
    tone = .35 + .65 * smooth(big * .7 + mid * .3, .25, .8)
    out = out * (1 - np.array([.010, .025, .060]) * (tone * rng.uniform(.75, 1.15))[..., None])              # yellowed, in clouds
    out = out * (1 + (.030 * (small - .5) + .022 * (grain - .5))[..., None])                                  # fibres
    dirt = 1 - smooth(edge, 0, .09 + .26 * mid + .22 * big)
    dirt = np.clip(dirt * (.45 + .4 * small + .25 * fine) + .32 * (1 - smooth(corner, .1, .75 + .6 * mid)), 0, 1)
    out = out * (1 - np.array([.15, .20, .27]) * dirt[..., None])                                     # hands: brown along the edges and at the corners
    if not plain:
        for _ in range(rng.integers(2, 5)):                                                # thumb marks
            cx, cy, r = rng.choice([rng.uniform(.3, 1.6), rng.uniform(5.9, 7.2)]), rng.uniform(.8, 9.9), rng.uniform(.5, 1.0)
            m = np.exp(-(((X - cx) / r) ** 2 + ((Y - cy) / (r * 1.35)) ** 2) * 1.6) * (.4 + .6 * small)
            out = out * (1 - np.array([.055, .07, .09]) * m[..., None])
        for k in range(rng.integers(2, 5)):                                               # creases: most are short ones across a corner
            if k == 0 or rng.random() < .7:
                sx, sy, a, b = rng.integers(2), rng.integers(2), rng.uniform(.5, 1.5), rng.uniform(.5, 1.6)
                p, q = np.array([sx * 7.5, (a if not sy else 10.7 - a)]), np.array([(b if not sx else 7.5 - b), sy * 10.7])
            else:
                p = np.array([rng.uniform(0, 7.5), rng.uniform(1, 9.7)])
                an, ln = rng.uniform(0, math.pi), rng.uniform(.5, 1.6)
                q = p + ln * np.array([math.cos(an), math.sin(an)])
            v = q - p
            L = np.hypot(*v)
            along = np.clip(((X - p[0]) * v[0] + (Y - p[1]) * v[1]) / L ** 2, 0, 1)
            side = ((X - p[0]) * -v[1] + (Y - p[1]) * v[0]) / L + .10 * (mid - .5) + .03 * (small - .5)
            off = np.hypot(X - p[0] - along * v[0], Y - p[1] - along * v[1])
            near = (off < .25) * smooth(along * (1 - along), -.01, .06) * (.5 + .5 * small)
            out = out + (paper * .97 - out) * (np.exp(-(side / .018) ** 2) * near * .55 * (.25 + .75 * ink))[..., None]    # the ink breaks open
            out = out * (1 - np.array([.16, .19, .23]) * (np.exp(-((side - .032) / .022) ** 2) * near)[..., None])
    return np.clip(out, 0, 1)


def sheet():
    import hashlib

    import bpy
    import numpy as np
    k, (sw, sh) = 2, SHEET
    cw, ch = sw * k / COLS, sh * k / ROWS
    cells = [(card(c, r), c * cw, r * ch, cw, ch) for r in range(ROWS) for c in range(COLS)]
    raw = os.path.join(tempfile.gettempdir(), "rocketyard_cards_%s.png" % hashlib.md5(repr(cells).encode()).hexdigest()[:12])     # the photo of an unchanged drawing is used again
    if not os.path.exists(raw):
        shoot(cells, raw, sw * k, sh * k)
    im = bpy.data.images.load(raw)
    assert tuple(im.size) == (sw * k, sh * k), tuple(im.size)
    im.colorspace_settings.name = "Non-Color"                                              # numbers as they are in the file
    a = np.empty(sw * k * sh * k * 4, np.float32)
    im.pixels.foreach_get(a)
    bpy.data.images.remove(im)
    a = a.reshape(sh * k, sw * k, 4)[::-1, :, :3].reshape(sh, k, sw, k, 3).mean(axis=(1, 3), dtype=np.float64)
    for r in range(ROWS):
        for c in range(COLS):
            x0, x1, y0, y1 = round(c * sw / COLS), round((c + 1) * sw / COLS), r * sh // ROWS, (r + 1) * sh // ROWS
            a[y0:y1, x0:x1] = aged(a[y0:y1, x0:x1], 800 + 14 * r + c, c == 13 and r > 0)
    os.makedirs(OUT, exist_ok=True)
    out = bpy.data.images.new("T_PlayingCards", sw, sh, alpha=False)
    out.colorspace_settings.name = "Non-Color"
    px = np.ones((sh, sw, 4), np.float32)
    px[..., :3] = a[::-1]
    out.pixels.foreach_set(px.ravel())
    out.filepath_raw, out.file_format = os.path.join(OUT, "T_PlayingCards.png"), "PNG"
    out.save()
    print("[G08] sheet", out.filepath_raw, os.path.getsize(out.filepath_raw))


# --- the mesh of one card --------------------------------------------------------------------------------------------------------------------

def mesh():
    import bpy
    bpy.ops.wm.read_factory_settings(use_empty=True)
    LX, LY, T, R, N = 10.7, 7.5, .05, .45, 4
    ring = []                                                                              # Unreal cm, counterclockwise seen from above with x right and y up
    for cx, cy, a0 in ((LX / 2 - R, LY / 2 - R, 0), (-LX / 2 + R, LY / 2 - R, 90), (-LX / 2 + R, -LY / 2 + R, 180), (LX / 2 - R, -LY / 2 + R, 270)):
        ring += [(cx + R * math.cos(math.radians(a0 + 90 * i / N)), cy + R * math.sin(math.radians(a0 + 90 * i / N))) for i in range(N + 1)]
    n = len(ring)
    b = lambda x, y, z: (x / 100, -y / 100, z / 100)                                       # Blender's y is Unreal's -y
    verts = [b(x, y, T) for x, y in ring] + [b(x, y, 0) for x, y in ring]
    # Blender sees the ring clockwise from above (y turned): the upper face goes round the other way
    strip = lambda o: [(o + i, o + j, o + k) for i, j, k in zip_strip(n)]
    top, bottom = [tuple(reversed(f)) for f in strip(0)], strip(n)
    sides = [(i, (i + 1) % n, n + (i + 1) % n, n + i) for i in range(n)]
    me = bpy.data.meshes.new("SM_PlayingCard")
    me.from_pydata(verts, [], top + bottom + sides)
    uv, col = me.uv_layers.new(name="UVMap"), me.color_attributes.new("Col", "BYTE_COLOR", "CORNER")
    for p in me.polygons:
        kind = 0 if p.index < len(top) else 1 if p.index < len(top) + len(bottom) else 2
        p.use_smooth = kind == 2
        for li in p.loop_indices:
            v = me.vertices[me.loops[li].vertex_index].co
            x, y = v.x * 100, -v.y * 100
            right, up = y / LY + .5, x / LX + .5                                           # on the picture: its right side is +y, its top +x
            if kind == 1:
                right = 1 - right                                                         # seen from below
            uv.data[li].uv = (right, up)                                                   # Blender counts v from below, Unreal from the top
            col.data[li].color_srgb = (1 if kind == 0 else 0, 1 if kind == 2 else 0, 0, 1)
    for e in me.edges:                                                                    # hard where the side meets the faces
        e.use_edge_sharp = (e.vertices[0] < n) == (e.vertices[1] < n)
    me.materials.append(bpy.data.materials.new("M_PlayingCard"))
    ob = bpy.data.objects.new("SM_PlayingCard", me)
    bpy.context.collection.objects.link(ob)
    ob.select_set(True)
    bpy.context.view_layer.objects.active = ob
    tri = lambda f: [me.polygons[i].normal.z for i in f]
    assert min(tri(range(len(top)))) > .99 and max(tri(range(len(top), len(top) + len(bottom)))) < -.99, "a face looks the wrong way"
    for p in me.polygons[len(top) + len(bottom):]:
        assert p.normal.x * p.center.x + p.normal.y * p.center.y > 0, "a side looks inwards"
    os.makedirs(OUT, exist_ok=True)
    path = os.path.join(OUT, "SM_PlayingCard.fbx")
    bpy.ops.export_scene.fbx(filepath=path, use_selection=True, apply_scale_options="FBX_SCALE_UNITS", axis_forward="X", axis_up="Z", mesh_smooth_type="FACE", use_mesh_modifiers=True,
                             add_leaf_bones=False, bake_anim=False, colors_type="LINEAR")
    print("[G08] mesh", path, "triangles", sum(len(p.vertices) - 2 for p in me.polygons))


def zip_strip(n):
    """a flat round shape of n points as a zigzag of triangles (no thin fan from one point)"""
    lo, hi, out = 0, n - 1, []
    while hi - lo > 1:
        out.append((lo, lo + 1, hi))
        lo += 1
        if hi - lo > 1:
            out.append((lo, hi - 1, hi))
            hi -= 1
    return out


if __name__ == "__main__":
    a = sys.argv
    if len(a) > 2 and a[1] == "preview":
        preview(a[2], [tuple(int(v) for v in n.split(",")) for n in a[4:]], int(a[3]))
    else:
        todo = a[a.index("--") + 1:] if "--" in a else []
        if not todo or "sheet" in todo:
            sheet()
        if not todo or "mesh" in todo:
            mesh()
