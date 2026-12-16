# Rocket Yard - turns a folder of PNG frames into an H.264 mp4 (Blender's video sequencer, no ffmpeg needed).
# blender -b -P Tools/Blender/frames_to_video.py -- <out.mp4> <fps> <frame1.png> <frame2.png> ...
import sys, os, bpy

args = sys.argv[sys.argv.index("--") + 1:]
out, fps, frames = args[0], int(args[1]), args[2:]
sc = bpy.context.scene
sc.sequence_editor_create()
img = bpy.data.images.load(frames[0])
w, h = img.size
strip = sc.sequence_editor.strips.new_image("frames", frames[0], 1, 1) if hasattr(sc.sequence_editor, "strips") else sc.sequence_editor.sequences.new_image("frames", frames[0], 1, 1)
for f in frames[1:]:
    strip.elements.append(os.path.basename(f))
strip.directory = os.path.dirname(frames[0]) + os.sep
sc.frame_start, sc.frame_end = 1, len(frames)
sc.render.fps = fps
sc.render.resolution_x, sc.render.resolution_y, sc.render.resolution_percentage = w - w % 2, h - h % 2, 100
r = sc.render.image_settings
try:
    r.media_type = "VIDEO"
except Exception:
    pass
r.file_format = "FFMPEG"
sc.render.ffmpeg.format = "MPEG4"
sc.render.ffmpeg.codec = "H264"
sc.render.ffmpeg.constant_rate_factor = "MEDIUM"
sc.render.filepath = out
bpy.ops.render.render(animation=True)
print("VIDEO_OK", out, len(frames))
