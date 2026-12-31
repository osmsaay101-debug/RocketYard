# 510 full HD pictures of run.sh -> loop of 16 s with dust + its first picture T_MenuScene_<Name>.png
# blender -b --factory-startup -P loop.py -- <MENU_OUT folder> <Name>      then encode.py with the same words, then Scripts/import_main_menu_assets.py
import bpy,os,sys,numpy as np
D,NAME=sys.argv[sys.argv.index('--')+1:][:2]; D+='/'; REPO=os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__)))); os.makedirs(D+'Out',exist_ok=True)
F=480; X=30; W,H=1920,1080
rng=np.random.default_rng(3); K=110; p0=rng.uniform((0,60),(W,H),(K,2)); vel=np.stack([rng.uniform(-150,80,K),rng.uniform(-190,-30,K)],1); ph=rng.uniform(0,1,K); sz=rng.uniform(1.2,3.4,K); br=rng.uniform(.10,.34,K)
def dust(f,i):
    for j in range(K):
        t=(i/F+ph[j])%1; b=br[j]*np.sin(np.pi*t)**2; x,y=p0[j]+vel[j]*t+(14*np.sin(2*np.pi*(t*3+ph[j])),0); r=int(sz[j]*3)+1; xi,yi=int(x),int(y)
        if r<=xi<W-r and r<=yi<H-r:
            g=np.arange(-r,r+1); m=np.exp(-((g[None]+xi-x)**2+(g[:,None]+yi-y)**2)/(2*sz[j]**2)); f[yi-r:yi+r+1,xi-r:xi+r+1]+=(m*b)[...,None]*np.array([1,.8,.55])
    return f
def rd(i):
    im=bpy.data.images.load(D+NAME+'/%04d.png'%i); a=np.empty(W*H*4,np.float32); im.pixels.foreach_get(a); bpy.data.images.remove(im); return a.reshape(H,W,4)[::-1,:,:3].copy()
out=bpy.data.images.new('o',W,H,alpha=False); out.file_format='PNG'
def wr(a,p):
    b=np.ones((H,W,4),np.float32); b[...,:3]=a[::-1]; out.pixels.foreach_set(b.ravel()); out.filepath_raw=p; out.save()
prev=first=None; d=[]
for i in range(F):
    f=rd(i+X)
    if i>=F-X: t=(i-(F-X)+1)/X; f=f*(1-t)+rd(i-(F-X))*t
    g=dust(f,i).clip(0,1); wr(g,D+'Out/%04d.png'%i); s=g[::6,::6].astype(float)*255
    if prev is None: first=s; wr(g,REPO+'/Content/UI/MainMenu/T_MenuScene_%s.png'%NAME)
    else: d.append(abs(s-prev).mean())
    prev=s
print('AA seam %.2f median %.2f max %.2f at %d'%(abs(prev-first).mean(),np.median(d),max(d),int(np.argmax(d))))
