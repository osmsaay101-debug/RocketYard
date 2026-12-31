"""
G-353: puts the left hand of hand_g55.py on the neck of the bağlama and prints the lines for its POSES and HOLDS: "fret" (the thumb behind the
neck, the four fingers arched a little above the strings) and "fretDown" (all four on them). The engine lets single fingers go from one to the other.

  blender -b --factory-startup -P hand_neck_g353.py

The neck runs along v (towards the thumb: the pegs), 3.4 cm wide and 2.6 cm thick. N looks out of its strings. All in the hand's own cm.
"""
import math
import os
import sys

import numpy as np

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import hand_g55 as H  # noqa: E402
import hand_grasp_g167 as G  # noqa: E402

FING = ("Index", "Middle", "Ring", "Pinky")
HALF = (1.7, 1.3)                                                            # half the width, half the thickness
LIFT = 1.5                                                                   # so far from the strings are the fingers that rest


def frame(deg):
    """N (out of the strings) and U (the edge away from the wrist) in the hand's axes; deg: how far a finger that presses straight down is bent"""
    a = math.radians(deg)
    return -np.array([math.cos(a), 0, -math.sin(a)]), np.array([math.sin(a), 0, math.cos(a)]) * np.array([1, 0, 1])


def neck(x):
    N, _ = frame(x[2])
    U = np.cross(N, (0, 1, 0))
    if U[0] < 0:
        U = -U
    c = np.array([x[0], 0, x[1]])
    return c, N, U, G.Solid("box", c, (HALF[1], 30, HALF[0]), np.stack([N, np.array((0, 1., 0)), U], 1))


def finger_cost(f, x, a, up):
    c, N, U, box = neck(x)
    P, M = G.joints({f: (a[0], a[1], .5 * a[1], a[2])}, f)
    e = P[3] - (c + N * (HALF[1] + .35 + G.RAD[f][3] + up))                  # .35: the strings stand off the wood
    cost = 6 * (e @ N) ** 2 + 6 * (e @ U) ** 2
    for i in range(3):
        X, R = G.capsule(P, f, i)
        cost += 8 * min(0., float((box.d(X) - R).min()) + .15) ** 2
    if a[1] < 8:
        cost += (8 - a[1]) ** 2
    return cost + .0006 * (a[0] - 42) ** 2 + .0006 * (a[1] - 52) ** 2 + .02 * a[2] ** 2


def fingers(x, up=0.):
    out, total = {}, 0.
    for f in FING:
        a, v = G.nelder(lambda a: finger_cost(f, x, a, up), (42, 52, 0), (12, 12, 1), 90)
        out[f], total = a, total + v
    return out, total


def whole(x):
    c, N, U, box = neck(x)
    _, t = fingers(x)
    palm = np.linspace((1., 0, -.3), (9.5 * 1.44, 0, .5), 12)
    t += 6 * min(0., float(box.d(palm).min()) - 2.6) ** 2                    # the palm has a thickness of its own
    return t + .0004 * (x[2] - 120) ** 2


def thumb(x):
    """behind the neck, across from between the index and the middle finger"""
    c, N, U, box = neck(x)
    v = 3.2

    def cost(a):
        P, M = G.joints({"Thumb": tuple(a)}, "Thumb")
        at = c - N * (HALF[1] + G.RAD["Thumb"][3]) + U * .3
        k = 4 * ((P[3] - at) @ N) ** 2 + 1.5 * ((P[3] - at) @ U) ** 2 + .4 * (P[3][1] - v) ** 2
        for i in range(1, 3):
            X, R = G.capsule(P, "Thumb", i)
            k += 8 * min(0., float((box.d(X) - R).min()) + .1) ** 2
        for f in ("Index", "Middle"):
            Q, _ = G.joints({f: tuple(FD[f][:2]) + (.5 * FD[f][1], FD[f][2])}, f)
            for i in range(3):
                X, R = G.capsule(Q, f, i)
                Y, S = G.capsule(P, "Thumb", 2)
                d = np.linalg.norm(X[:, None] - Y[None], axis=2) - R[:, None] - S[None]
                k += 4 * min(0., float(d.min())) ** 2
        k += 2 * (1 - max(0., -(M[:, 2] @ -N))) * .5
        k += .35 * (((a - G.COMFORT[:, 0]) / G.COMFORT[:, 1]) ** 2).sum()
        return k + 3 * (np.minimum(a - G.LIMIT[:, 0], 0) ** 2 + np.maximum(a - G.LIMIT[:, 1], 0) ** 2).sum()

    best = min((G.nelder(cost, s, (10, 10, 10, 10, 10), 400) for s in ((18, -8, 24, 26, 28), (0, 0, 30, 10, 10), (30, -20, 30, 40, 40), (-15, 5, 20, 20, 20))), key=lambda r: r[1])
    print("thumb cost", round(best[1], 3))
    return best[0]


x, v = min((G.nelder(whole, s, (1.5, 1.5, 12), 60) for s in ((13, -7, 120), (15, -5, 110), (11, -8, 135))), key=lambda r: r[1])
c, N, U, box = neck(x)
print("neck", np.round(x, 2), "cost", round(v, 3), "N", N.round(3), "U", U.round(3))
FD, cd = fingers(x)
FU, cu = fingers(x, LIFT)
T = thumb(x)
print("cost down %.3f up %.3f" % (cd, cu))
for f in FING:
    P, _ = G.joints({f: tuple(FD[f][:2]) + (.5 * FD[f][1], FD[f][2])}, f)
    print(f, "tip along the neck %.2f, off the string's place N %.2f U %.2f" % (P[3][1], (P[3] - c) @ N - HALF[1] - .35 - G.RAD[f][3], (P[3] - c) @ U))
P, _ = G.joints({"Thumb": tuple(T)}, "Thumb")
print("Thumb v %.2f N %.2f U %.2f" % (P[3][1], (P[3] - c) @ N + HALF[1] + G.RAD["Thumb"][3], (P[3] - c) @ U))
for n, S in (("fret", FU), ("fretDown", FD)):
    print('    "%s": P_(%s, Thumb=(%s)),' % (n, ", ".join("%s=(%.1f, %.1f, %.1f, %.1f)" % (f, S[f][0], S[f][1], .5 * S[f][1], S[f][2]) for f in FING), ", ".join("%.1f" % a for a in T)))
for n in ("fret", "fretDown"):
    print('    "%s": ((%.4f, 0.0, %.4f), (0.0, 1.0, 0.0), (%.4f, 0.0, %.4f)),' % (n, c[0] / G.K, c[2] / G.K, N[0], N[2]))
