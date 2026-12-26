"""
G-199, G-198: imports the bait grinder (Tools/Blender/build_bait_grinder_g199.py) and the rope that holds a big fish on the back (build_back_rope_g199.py).

  UnrealEditor-Cmd.exe RocketYard.uproject -run=pythonscript -script="Tools/UE5/import_bait_grinder_g199.py [mats] [names]"      (mats = only textures and materials)

/Game/Art/Fishing/Station: SM_BaitGrinder, SM_BaitGrinder_Wheel, SM_BaitGrinder_Rollers, MI_BaitGrinder. /Game/Art/Fishing: SM_Fish_BackRope, MI_BackRope. Textures/T_* beside them.
The work is done by the functions of import_fish_station_g163.py; only the lists are ours.
For the code (cm, from the origin of SM_BaitGrinder on the ground, front = +Y):
  wheel    (-34, 0, 62), turns about X, radius 24; its crank reaches x -45.7
  rollers  the same mesh at (0, -7, 84) and (0, 7, 84), both from angle 0 and always the opposite angle of each other: then their teeth pass without touching.
           They pull downwards when the one at -Y gets a positive roll and the one at +Y a negative one
  funnel   middle (0, 0), radius inside 25, rim at z 112.5, at the front 108; its throat is 35 x 33 at z 88
  spout    the mouth at (0, 30, 52.5), it points down and forward; mash: middle (0, 33.8, 35), radius 12
"""
import os
import sys

import unreal

sys.path.insert(0, os.path.join(unreal.Paths.convert_relative_path_to_full(unreal.Paths.project_dir()), "Tools", "UE5"))
import import_fish_station_g163 as st                                                              # noqa: E402

st.SRC = st.ROOT + "SourceArt/Art/Fishing/G199/"
st.SETS = {"BaitGrinder": ((0.06, 0.06, 0.055), 0.03), "BackRope": ((0.08, 0.06, 0.04), 0.04)}     # rim (linear), lift
st.MESHES = {
    "SM_BaitGrinder": ("BaitGrinder", st.FAR, [
        ((0, 0, 26.5), (62, 54, 53)),                                                              # stand, motor, belt guard
        ((0, 36.5, 7.8), (50, 20.5, 15.6)),                                                        # the front of the shelf
        ((0, 33.8, 28.3), (27.5, 27.5, 25.4)),                                                     # bucket
        ((0, 21, 61.5), (18, 24, 19)),                                                             # spout
        ((2.5, 0, 64), (57, 38, 22)),                                                              # barrel
        ((0.5, 0, 84), (47, 37, 18)),                                                              # rollers
        ((0, 0, 102.5), (48, 48, 19)),                                                             # funnel
        ((-36, 0, 62), (5, 46, 46))]),                                                             # where the wheel turns
    "SM_BaitGrinder_Wheel": ("BaitGrinder", st.NEAR, []),
    "SM_BaitGrinder_Rollers": ("BaitGrinder", st.NEAR, []),
    "SM_Fish_BackRope": ("BackRope", st.NEAR, []),
}
HOME = {"BaitGrinder": "/Game/Art/Fishing/Station", "BackRope": "/Game/Art/Fishing"}

if __name__ == "__main__":
    names = [a for a in sys.argv[1:] if a in st.MESHES] or list(st.MESHES)
    if not st.EAL.does_asset_exist(st.PARENT):
        st.log("!! no " + st.PARENT)
    for k in dict.fromkeys(st.MESHES[n][0] for n in names):
        st.DEST = HOME[k]
        st.material(k)
        if "mats" not in sys.argv:
            for n in names:
                if st.MESHES[n][0] == k:
                    st.model(n)
    bad = [p for p in st.SEEN if unreal.load_asset(p) is None]
    st.log("CHECK G199 %d assets saved, %s" % (len(st.SEEN), "all load" if not bad else "!! do not load: %s" % bad))
