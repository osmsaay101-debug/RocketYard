"""
G-355: SM_Casino_DealerStep, the low wooden step the croupiers stand on (the shared body is short for the tables). Origin: the middle of its top, under the feet; +x to the table.
Built STEP metres high; FDockNpc::StandAtTable stretches it to the height each table needs. Imported by Tools/UE5/import_ships_g50.py keys
  blender -b --factory-startup -P Tools/Blender/build_dealer_step_g355.py
"""
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from build_ship_casino_g50 import *  # noqa: E402,F403
from build_ship_casino_g50 import small_parts  # noqa: E402

STEP, X0, X1, HALF = .26, -.36, .235, .56


def step(k):
    n = 5
    w = (X1 - X0) / n
    for i in range(n):                                              # boards along the table, one a little worn
        k.box((X0 + (i + .5) * w, 0, -.016), (w - .006, HALF * 2, .032), VARNISH, shade(OAK, (.92, 1.05, .98, 1.1, .95)[i]), bevel=.005)
    for x in (X0 + .02, X1 - .02):
        k.box((x, 0, -.032 - (STEP - .032) / 2), (.028, HALF * 2 - .05, STEP - .032), VARNISH, WALNUT, bevel=.004)
    for s in (-1, 1):
        k.box(((X0 + X1) / 2, s * (HALF - .035), -.032 - (STEP - .032) / 2), (X1 - X0 - .04, .028, STEP - .032), VARNISH, WALNUT, bevel=.004)
    k.box((X0 - .003, 0, -.016), (.010, HALF * 2, .022), BRASS, GOLD, bevel=0)       # a brass strip on the edge one steps over


if __name__ == "__main__":
    small_parts({"SM_Casino_DealerStep": step})
