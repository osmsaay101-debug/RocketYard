"""Turns a PIE screenshot sequence into an MP4 (game viewport cropped out of the editor window).

blender -b -P Tools/Blender/frames_to_video.py -- <out.mp4> <fps> <img1.png> [img2.png ...]
"""
import bpy, sys, os, tempfile
import numpy as np

args = sys.argv[sys.argv.index("--") + 1:]
out, fps, files = os.path.abspath(args[0]), int(args[1]), [os.path.abspath(f) for f in args[2:]]
X0, X1, Y0, Y1 = 8, 1016, 138, 680  # game viewport inside the 1280x720 editor screenshot
tmp = tempfile.mkdtemp(prefix="ry_frames_")
for i, f in enumerate(files):
    img = bpy.data.images.load(f)
    w, h = img.size
    px = np.array(img.pixels[:], dtype=np.float32).reshape(h, w, 4)
    bpy.data.images.remove(img)
    if w >= X1 and h >= Y1:
        px = px[h - Y1:h - Y0, X0:X1]  # pixel rows are bottom-up
    ch, cw = px.shape[0] // 2 * 2, px.shape[1] // 2 * 2
    px = np.ascontiguousarray(px[:ch, :cw])
    o = bpy.data.images.new("f%03d" % i, cw, ch, alpha=True)
    o.pixels = px.ravel()
    o.filepath_raw = os.path.join(tmp, "f%03d.png" % i)
    o.file_format = "PNG"
    o.save()
    bpy.data.images.remove(o)
sc = bpy.context.scene
sc.sequence_editor_create()
strips = sc.sequence_editor.strips if hasattr(sc.sequence_editor, "strips") else sc.sequence_editor.sequences
s = strips.new_image("frames", os.path.join(tmp, "f000.png"), 1, 1)
for i in range(1, len(files)):
    s.elements.append("f%03d.png" % i)
sc.frame_start, sc.frame_end = 1, len(files)
sc.render.fps = fps
sc.render.resolution_x, sc.render.resolution_y = cw, ch
sc.render.resolution_percentage = 100
r = sc.render.image_settings
try:
    r.media_type = "VIDEO"
except (AttributeError, TypeError):
    pass
r.file_format = "FFMPEG"
sc.render.ffmpeg.format = "MPEG4"
sc.render.ffmpeg.codec = "H264"
sc.render.ffmpeg.constant_rate_factor = "HIGH"
sc.render.filepath = out
bpy.ops.render.render(animation=True)
print("VIDEO", out, len(files), "frames", cw, ch)
