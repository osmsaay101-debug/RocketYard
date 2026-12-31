# the pictures of loop.py -> Content/Movies/Menu_<Name>.mp4: blender -b --factory-startup -P encode.py -- <MENU_OUT folder> <Name>
import bpy,os,sys
D,NAME=sys.argv[sys.argv.index('--')+1:][:2]; D+='/'; OUT=os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))+'/Content/Movies/Menu_%s.mp4'%NAME
sc=bpy.context.scene; r=sc.render
r.resolution_x,r.resolution_y,r.resolution_percentage,r.fps,r.fps_base=1920,1080,100,30,1
sc.view_settings.view_transform='Standard'; sc.view_settings.look='None'; sc.view_settings.exposure=0; sc.view_settings.gamma=1
sc.sequencer_colorspace_settings.name='sRGB'
ed=sc.sequence_editor_create(); col=ed.strips
fs=sorted(os.listdir(D+'Out')); st=col.new_image('a',D+'Out/'+fs[0],1,1)
for f in fs[1:]: st.elements.append(f)
sc.frame_start,sc.frame_end=1,len(fs); print('AA frames',len(fs),st.frame_final_duration)
im=r.image_settings
if hasattr(im,'media_type'): im.media_type='VIDEO'
im.file_format='FFMPEG'; im.color_mode='RGB'
f=r.ffmpeg; f.format='MPEG4'; f.codec='H264'; f.constant_rate_factor='HIGH'; f.ffmpeg_preset='BEST'; f.gopsize=30; f.audio_codec='NONE'
r.filepath=OUT; r.use_file_extension=False; r.use_sequencer=True
bpy.ops.render.render(animation=True); print('AA done',os.path.getsize(OUT))
# back again: does the file show what the pictures show
import numpy as np
def px(im):
    a=np.empty(len(im.pixels),np.float32); im.pixels.foreach_get(a); return a.reshape(-1,4)[:,:3]
r.image_settings.media_type='IMAGE'; r.image_settings.file_format='PNG'
for x in list(ed.strips): ed.strips.remove(x)
ed.strips.new_movie('m',OUT,1,1)
for n in (1,240,480):
    sc.frame_set(n); r.filepath=D+'back.png'; bpy.ops.render.render(write_still=True)
    a=bpy.data.images.load(D+'back.png'); a.reload(); b=bpy.data.images.load(D+'Out/%04d.png'%(n-1)); A,B=px(a),px(b); print('AA back %d mean %.4f vs %.4f, difference %.4f'%(n,A.mean(),B.mean(),abs(A-B).mean())); bpy.data.images.remove(a)
