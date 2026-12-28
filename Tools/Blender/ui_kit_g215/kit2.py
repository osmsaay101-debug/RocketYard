# the pieces in the colours and the type of the present game screen (RYStyle)
import kit,bpy
kit.RUSSO=bpy.data.fonts.load(kit.R+'Content/UI/Fonts/Montserrat-Bold.ttf'); kit.BAR=bpy.data.fonts.load(kit.R+'Content/UI/Fonts/Montserrat-SemiBold.ttf'); kit.RIM=0x7d7f72; kit.AGE=.3; kit.HIT=0xf26a1e
from kit import *
MB=kit.RUSSO; MS=kit.BAR
NAVY=0x4b5d55; BTN=0x5e7268; KEYC=0x47564f; CARD=0x3d4b45; ORANGE=0xf26a1e; YEL=0xffc45c; WHITE=0xf1f5f9; DIM=0xa0acbc; GOOD=0x5cc882; BAD=0xb23a32; DARK=0x141920
def key(x,y,w,h,t,on=False,**a):
    a.setdefault('thick',.3); a.setdefault('chip',.7); return tin(x,y,w,h,t,col=YEL if on else BTN,ink=DARK if on else YEL,**a)
def frame(x,y,w,h,z,c=ORANGE,b=4,fill=NAVY):
    poly('fr',rr(w/100,h/100,.12),.02,m_flat(c,.5),P(x,y,z),0); poly('fi',rr((w-2*b)/100,(h-2*b)/100,.09),.02,m_flat(fill,.8),P(x,y,z+.012),0)
