"""
G-340: the steel post that stands on either side of the way into the bridge checkpoint, so that no tuktuk drives through the X-ray. Two of them
leave 1.40 free: a man and a guard walk through, the tuktuk (1.58 wide) does not. Kit, paint slot and shading of the cell door (G-329).

  SourceArt/Art/Props/Gameplay/SM_CheckpointPost(_LOD1).fbx

Metres, Z up, the foot in the origin.

  blender -b --factory-startup --python-exit-code 1 -P Tools/Blender/build_checkpoint_post_g340.py
"""
import math
import os
import random
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import build_solitary_door_g329 as door  # noqa: E402
from build_dorm_cellblock_g47 import DARK, GREY, STEEL, YELLOW, ZINC  # noqa: E402

NAME = "SM_CheckpointPost"
BLACK = tuple(c * 0.45 for c in DARK)
R, H = 0.070, 0.98


def post(lod):
    k = door.block.Kit(lod)
    k.r = random.Random(340)
    seg = 20 if lod == 0 else 5
    k.box((0, 0, 0.007), (0.27, 0.27, 0.014), STEEL, GREY, bevel=0.003, skip="z")
    for x in (-0.105, 0.105):
        for y in (-0.105, 0.105):
            k.pipe([(x, y, 0.014), (x, y, 0.018)], 0.020, tint=ZINC, seg=12, caps=True)
            k.bolt((x, y, 0.018), (0, 0, 1), 0.014, ZINC, 6)
    # the weld at the foot, then the tube in bands of paint, and a domed lid
    k.pipe([(0, 0, 0.012), (0, 0, 0.034)], R + 0.016, tint=GREY, seg=seg, r2=R + 0.002)
    bands = [(0.012, 0.30, YELLOW), (0.30, 0.46, BLACK), (0.46, 0.62, YELLOW), (0.62, 0.78, BLACK), (0.78, H - 0.03, YELLOW)]
    for a, b, tint in bands:
        k.pipe([(0, 0, a), (0, 0, b)], R, tint=tint, seg=seg)
    k.pipe([(0, 0, H - 0.042), (0, 0, H - 0.022)], R + 0.006, tint=GREY, seg=seg, caps=True)
    rings = [(R + 0.003, H - 0.022), (0.060, H - 0.006), (0.040, H + 0.006), (0.015, H + 0.012)] if lod == 0 else [(R + 0.003, H - 0.022), (0.030, H + 0.010)]
    for i, ((r0, z0), (r1, z1)) in enumerate(zip(rings, rings[1:])):
        k.pipe([(0, 0, z0), (0, 0, z1)], r0, tint=YELLOW, seg=seg, r2=r1, caps=i == len(rings) - 2)
    if lod == 0:                                                                   # an eye for a chain on both sides
        for s in (-1, 1):
            k.pipe([(s * (R - 0.004), 0, 0.845), (s * (R + 0.012), 0, 0.845)], 0.016, tint=GREY, seg=10, caps=True)
            k.pipe([(s * (R + 0.034 + 0.024 * math.cos(t)), 0, 0.845 + 0.024 * math.sin(t)) for t in [2 * math.pi * i / 14 for i in range(14)]], 0.0062, tint=ZINC, seg=6, closed=True)
    return k


if __name__ == "__main__":
    for lod in (0, 1):
        k = post(lod)
        door.shaded(k)
        door.export(k, os.path.join(door.FOLDER, NAME + ("_LOD%d" % lod if lod else "") + ".fbx"), NAME, ((-0.14, -0.14, -0.01), (0.14, 0.14, 1.0)))
        print("VV", NAME, lod, k.tris())
