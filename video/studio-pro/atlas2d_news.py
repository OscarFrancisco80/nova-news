#!/usr/bin/env python3
"""NOVA Motion Atlas: 20 independent visual engines, 100 motion treatments.
No publishing. Preview artwork is conceptual, not documentary. Run:
python style_engine.py --assets assets --out output --showreel
Each treatment has a motion variant; --test renders all 100 at two instants.
"""
import argparse, json, math, os, random, subprocess, hashlib, wave, shutil
from pathlib import Path
from functools import lru_cache
import numpy as np
from PIL import Image, ImageDraw, ImageFont, ImageOps, ImageEnhance, ImageFilter

W,H=540,960; FPS=20
CREAM="#f4ede1"; WHITE="#fffdf6"; DARK="#101c20"; ACID="#d8f94b"; TEAL="#247e84"; COPPER="#a74229"
FAMILY={
"cine":("CINE",["Dolly de apertura","Travelling lateral","Grúa vertical","Contrapicado","Salida documental"]),
"comic":("CÓMIC",["Viñetas en cascada","Splash en expansión","Díptico de acción","Ventanas oblicuas","Secuencia de impresión"]),
"manga":("MANGA",["Ráfaga de tinta","Doble página","Trama de tensión","Corte vertical","Revelado sumi-e"]),
"collage":("COLLAGE",["Recortes en caída","Fotomontaje en abanico","Álbum de capas","Recorte rasgado","Mesa de edición"]),
"kinetic":("TIPOGRAFÍA CINÉTICA",["Palabras en impacto","Editorial en ascenso","Cinta tipográfica","Tipografía orbital","Tracking monumental"]),
"terrain3d":("RELIEVE 3D",["Apertura orbital","Dolly macro","Corte geológico","Recorrido de detalle","Revelado de marcadores"]),
"papel":("PAPEL ANIMADO",["Olas recortadas","Teatro de capas","Apertura de libro","Relieve escalonado","Recortes en barrido"]),
"stopmotion":("STOP MOTION",["Arcilla modular","Piezas ensambladas","Bloques escalonados","Órbita artesanal","Pulsos de plastilina"]),
"hud":("RADAR",["Escaneo circular","Radar barrido","Pulso de localización","Retícula de seguimiento","Anillos concéntricos"]),
"newspaper":("PRENSA EN MOVIMIENTO",["Rotativa","Página en descenso","Recorte de portada","Tira de archivo","Composición tipográfica"]),
"timeline":("CRONOLOGÍA",["Línea horizontal","Columna de hitos","Anillo temporal","Hitos desplegados","Excavación temporal"]),
"isometric":("ISOMÉTRICO",["Construcción de cubos","Relieve modular","Olas isométricas","Capas ascendentes","Expansión radial"]),
"wireframe":("WIREFRAME",["Terreno vectorial","Malla en perspectiva","Onda topográfica","Escaneo de relieve","Retícula ondulante"]),
"duotone":("DUOTONO",["Teal y cobre","Máscara granate","Estampa azul","Bicolor diagonal","Solarización"]),
"noir":("NOIR",["Luz itinerante","Viñeta de cine","Corte de sombras","Contraste granulado","Marco fotográfico"]),
"glitch":("DIGITAL",["Desplazamiento RGB","Corte de señal","Líneas de transmisión","Mosaico digital","Revelado de barrido"]),
"minimal":("MINIMAL MOTION",["Anillos expansivos","Bloques en equilibrio","Conexión de puntos","Retícula modular","Tipografía de precisión"]),
"infographic":("INFOGRAFÍA ANIMADA",["Flujo costa y mar","Tres nodos","Esquema de relación","Pictogramas en serie","Diagrama de arcos"]),
"parallax":("PROFUNDIDAD 2.5D",["Enfoque por capas","Perspectiva desplazada","Primer plano flotante","Plano cenital","Zoom contra movimiento"]),
"motionposter":("AFICHE CINÉTICO",["Apertura diagonal","Máscara circular","Cortina de color","Poster en movimiento","Figuras en contrapunto"])
}
PALETTES=[("#172d34","#e3ad73","#d7f849"),("#2c203b","#ffb073","#f5dbb4"),("#0b2b45","#c3d9e9","#ff725c"),("#2b3228","#f0c75e","#e6e1cc"),("#171a22","#f2c4aa","#9ef4df")]
def clamp(x):return min(1,max(0,x))
def ease(x):x=clamp(x);return x*x*(3-2*x)
def pulse(x):return .5+.5*math.sin(x*math.tau)
def fnt(sz,bold=True,serif=False):
    root=Path("/usr/share/fonts/truetype/dejavu")
    name="DejaVuSerif-Bold.ttf" if serif else ("DejaVuSans-Bold.ttf" if bold else "DejaVuSans.ttf")
    return ImageFont.truetype(str(root/name),max(8,int(sz)))
font=lru_cache(None)(fnt)
def word(d,xy,s,size,color=CREAM,maxw=500,bold=True,serif=False,anchor=None):
    if not s:return
    x,y=xy
    width=d._image.width
    maxw=min(maxw,width-20)
    f=font(size,bold,serif)
    while f.getlength(s)>maxw and size>10:size-=1;f=font(size,bold,serif)
    if anchor is None:
        # Keep required text readable even while it moves; masks/panels still animate independently.
        x=max(8,min(x,width-10-f.getlength(s)))
    d.text((x,y),s,font=f,fill=color,anchor=anchor)
def base(c):return Image.new("RGBA",(W,H),c)
def cover(im,size=(W,H),zoom=1,cx=.5,cy=.5):
    w,h=size; iw,ih=im.size; z=max(w/iw,h/ih)*zoom; sw,sh=w/z,h/z
    x=min(max(0,iw*cx-sw/2),iw-sw);y=min(max(0,ih*cy-sh/2),ih-sh)
    return im.resize((w,h),Image.Resampling.LANCZOS,box=(x,y,x+sw,y+sh)).convert("RGBA")
def place(im,pic,x,y):im.alpha_composite(pic.convert("RGBA"),(int(x),int(y)))
def panel(im,img,box,zoom=1,cx=.5,cy=.5,border=None):
    x,y,w,h=map(int,box)
    if w<1 or h<1:return
    pic=cover(img,(w,h),zoom,cx,cy)
    place(im,pic,x,y)
    if border:ImageDraw.Draw(im).rectangle((x,y,x+w-1,y+h-1),outline=border,width=4)
def overlay(im,c,alpha=170,box=None):
    a=Image.new("RGBA",im.size);d=ImageDraw.Draw(a);d.rectangle(box or (0,0,W,H),fill=(*Image.new("RGB",(1,1),c).getpixel((0,0)),alpha));im.alpha_composite(a)
def rotate_layer(im,pic,xy,angle):
    shadow=Image.new("RGBA",pic.size,(0,0,0,0));shadow.putalpha(pic.getchannel("A").point(lambda p:int(p*.35)));shadow=shadow.rotate(angle,expand=True,resample=Image.Resampling.BICUBIC).filter(ImageFilter.GaussianBlur(7))
    place(im,shadow,xy[0]+7,xy[1]+13);place(im,pic.rotate(angle,expand=True,resample=Image.Resampling.BICUBIC),*xy)
def gradient(im,start=.42,alpha=230):
    arr=np.zeros((H,W,4),dtype=np.uint8);arr[:,:,:3]=(5,12,15)
    arr[:,:,3]=np.repeat(np.clip((np.linspace(0,1,H)-start)/(1-start)*alpha,0,255).astype(np.uint8)[:,None],W,axis=1)
    im.alpha_composite(Image.fromarray(arr))
def line(d, pts, color, width=3):
    d.line([(int(x),int(y)) for x,y in pts],fill=color,width=width,joint="curve")
def dot(d,x,y,r,c):
    d.ellipse((x-r,y-r,x+r,y+r),fill=c)
def circle(d,x,y,r,c,w=2):
    d.ellipse((x-r,y-r,x+r,y+r),outline=c,width=w)
def poly(d,pts,fill):d.polygon([(int(x),int(y)) for x,y in pts],fill=fill)
def travel(v,t):
    q=ease(t)
    return [(1+.12*q,.5,.5),(1.22,.32+.36*q,.5),(1.22,.5,.32+.36*q),(1.22-.1*q,.52,.46+.08*q),(1.30-.28*q,.5,.5)][v]
def label(im,k,v):
    # Small control-room identification for the showreel, never a fake news ticker.
    d=ImageDraw.Draw(im);d.rounded_rectangle((22,884,518,944),radius=9,fill=(7,17,22,220))
    word(d,(35,895),FAMILY[k][0],17,ACID,maxw=450);word(d,(35,918),FAMILY[k][1][v],15,WHITE,maxw=465,bold=False)
    d.rounded_rectangle((22,12,345,39),radius=6,fill=(7,17,22,225));word(d,(32,19),"NOVA · MUESTRA CONCEPTUAL",12,WHITE,maxw=300)
    return im
class Assets:
    def __init__(self, title, photo=None, foreground=None, frames=()):
        self.title=title
        tokens=title.split()
        self.words=[" ".join(tokens[i:i+3]) for i in range(0,len(tokens),3)][:3]
        self.foreground=foreground
        self.hero=photo.convert("RGB") if photo is not None else None
        self.comic=self.hero
        self.manga=ImageOps.autocontrast(ImageOps.grayscale(self.hero)).convert("RGB") if self.hero is not None else None
        self.mono=self.manga
        self.duos=[ImageOps.colorize(ImageOps.grayscale(self.hero),PALETTES[v][0],PALETTES[v][1]).convert("RGB") for v in range(5)] if self.hero is not None else []
        self.frames=list(frames)
        rng=np.random.default_rng(544);self.paper=Image.fromarray(rng.normal(128,10,(H,W)).astype(np.uint8),"L")
    @lru_cache(maxsize=64)
    def f3d(self,n):return Image.open(self.frames[max(0,min(len(self.frames)-1,n))]).convert("RGB")
    def texture(self,im,intensity=.05):
        tex=ImageOps.colorize(self.paper,"#5f584c","#fbf3de").convert("RGBA")
        return Image.blend(im,tex,intensity)
def cine(a,v,t):
    z,x,y=travel(v,t);im=cover(a.hero,zoom=z,cx=x,cy=y);gradient(im,.55,190)
    d=ImageDraw.Draw(im);d.rectangle((29,51,511,80),outline=(247,229,191,130),width=1)
    word(d,(42,56),a.title,18,CREAM)
    if v==3:
        d.rectangle((26,103,28,830),fill=ACID)
    if v==4:word(d,(28,754),a.title,68,CREAM,serif=True)
    return im
def comic(a,v,t):
    im=base("#edc577");d=ImageDraw.Draw(im)
    for x in range(-5,W,15):
        for y in range(0,H,15):
            r=2+int(2*pulse((x+y)/300+t*.5));dot(d,x,y,r,"#9e7146")
    for i in range(10):
        angle=(i/10)*math.tau+t*.12
        line(d,[(270+50*math.cos(angle),390+50*math.sin(angle)),(270+650*math.cos(angle),390+650*math.sin(angle))],"#282330",2)
    configs=[[(24,46,492,500),(24,560,238,290),(278,560,238,290)],[(20,32,500,820)],[(20,34,500,362),(20,416,500,440)],[(20,36,230,820),(270,36,250,820)],[(22,45,490,250),(22,314,490,248),(22,581,490,268)]]
    for i,(x,y,w,h) in enumerate(configs[v]):
        q=ease(t*2.4-i*.24+.2);xx=x+int((1-q)*(W if i%2==0 else -W))
        panel(im,a.comic,(xx,y,w,h),1.04+.19*t,(.35+i*.18)%1,.48,"#121018")
    d=ImageDraw.Draw(im);pts=[(20,705),(55,690),(88,716),(519,662),(500,748),(525,807),(37,821),(52,769)]
    if v!=0:
        poly(d,pts,"#16161c");word(d,(57,726),a.title,38,CREAM,maxw=430)
    return im
def manga(a,v,t):
    im=base("#f3efe6");d=ImageDraw.Draw(im)
    for i in range(32):
        angle=i*math.tau/32;start=140+65*pulse(i*.07+t)
        line(d,[(270+start*math.cos(angle),400+start*math.sin(angle)),(270+670*math.cos(angle),400+670*math.sin(angle))],"#1d1d21",1+(i%3))
    if v==1:
        panel(im,a.manga,(22,80,496,350),1.1+.12*t,border="black");panel(im,a.manga,(22,448,496,380),1.5,.78-.4*t,.62,"black")
    elif v==3:
        for i in range(3):panel(im,a.manga,(22+i*166,60,154,792),1.1+.4*t,.2+i*.3,.5,"black")
    elif v==2:
        panel(im,a.manga,(25,55,490,800),1.12+.55*ease(t),.57,.5,"black")
        d=ImageDraw.Draw(im)
        for y in range(70,850,6):
            for x in range(28,W-25,9):
                if (x+y)%17<5:dot(d,x,y,1+(y//100)%2,"#36343a")
        poly(d,[(25,55),(100+100*ease(t),55),(25,390)],"#f6f1e7")
    elif v==4:
        pic=cover(a.manga,zoom=1.03+.2*t)
        mask=Image.new("L",(W,H));md=ImageDraw.Draw(mask)
        y=int(840*ease(t*1.4))
        for i in range(36):
            x=i*16;md.line((x,60,x+int(38*math.sin(i)),60+y+int(50*math.sin(i*.7))),fill=255,width=25)
        im.paste(pic,(0,0),mask.filter(ImageFilter.GaussianBlur(3)))
    else:
        x=25+int((1-ease(t*2))*160)*(1 if v%2==0 else -1);panel(im,a.manga,(x,45,490,806),1+.32*ease(t),.35+.3*t,.5,"black")
    d=ImageDraw.Draw(im);word(d,(31,792),a.title,46,"black")
    return im
def collage(a,v,t):
    c,c2,accent=PALETTES[v];im=base("#e7ddca");d=ImageDraw.Draw(im);poly(d,[(0,150),(540,70),(540,600),(0,800)],c)
    for i in range(22):
        y=43+i*36;line(d,[(0,y),(W,y-43)],"#c8bba1",1)
    photos=[a.hero,a.comic,a.hero]
    conf=[(30,130,-12),(100,355,7),(28,610,-4)]
    if v==1:conf=[(2,165,-19),(120,258,15),(55,482,-3)]
    elif v==2:conf=[(22,105,0),(55,330,-6),(83,555,2)]
    elif v==3:conf=[(20,95,-4),(175,350,11),(40,590,-9)]
    elif v==4:conf=[(90,100,5),(0,350,-8),(155,565,6)]
    for i,(x,y,angle) in enumerate(conf):
        q=ease(t*2.8-i*.26);imw=350 if i==0 else 300;imh=269 if i==0 else 222
        p=Image.new("RGBA",(imw+18,imh+18),"#faf6e9");p.paste(cover(photos[i],(imw,imh),1.03+.08*t,.4+.12*i,.5),(9,9))
        rotate_layer(im,p,(x+int((1-q)*(350 if i%2 else -350)),y+int((1-q)*180)),angle*(.7+.3*q))
    d=ImageDraw.Draw(im);d.rounded_rectangle((24,791,300,851),radius=4,fill="#e7ddca");word(d,(37,792),a.title,44,c,serif=True,maxw=250)
    return a.texture(im,.05)
def kinetic(a,v,t):
    c,c2,accent=PALETTES[v];im=base(c);d=ImageDraw.Draw(im)
    texts=a.words;pos=[(25,160),(25,382),(25,620)]
    for i,s in enumerate(texts):
        q=ease(t*2.8-i*.22); x,y=pos[i]
        if v==0:x+=int((1-q)*(W if i%2 else -W))
        if v==1:y+=int((1-q)*H)
        if v==2:x=40+int(150*math.sin(t*3+i));y=120+i*240
        if v==3:x=int(50+32*math.sin(t*2+i*2));y=180+i*220
        if v==4:x=25+int((1-q)*120);y=160+i*228
        size=int((79 if i<2 else 58)*(.75+.25*q))
        word(d,(x,y),s,size,c2 if i%2==0 else accent,maxw=500)
        d.rectangle((x,y+size+30,x+int(280*q),y+size+38),fill=accent)
    if v==3:circle(d,270,470,210,accent,2)
    return im
def terrain3d(a,v,t):
    n=len(a.frames)-1; ranges=[(0,int(n*.6)),(int(n*.3),n),(0,n),(int(n*.6),n),(int(n*.2),int(n*.9))]
    l,r=ranges[v];idx=round(l+(r-l)*ease(t)); im=cover(a.f3d(idx),zoom=1.02 if v!=1 else 1.12)
    gradient(im,.88,70);d=ImageDraw.Draw(im);word(d,(28,72),"RELIEVE CONCEPTUAL",20,CREAM)
    return im
def papel(a,v,t):
    c,c2,accent=PALETTES[v];im=base(c);d=ImageDraw.Draw(im);dot(d,270+int(50*math.sin(t*2)),224,78,c2)
    # Separate depth layers with shadows in a paper theatre; differing phase and travel per variant.
    for i in range(7):
        yy=320+i*72; shift=(i+1)*18*math.sin(t*math.pi*(1+v*.15)+i*.72)
        pts=[(-25,yy)]+[(x,yy+52*math.sin(x/(95+20*v)+i*1.18+shift/100)+22*math.sin(x/38+i)) for x in range(-25,566,9)]+[(565,H),(-25,H)]
        sh=[(x,y+8) for x,y in pts];poly(d,sh,"#121924")
        color=[c2,"#a05b40","#b7784f","#d69e68","#376b6b","#27525b",c][i]
        poly(d,pts,color)
        line(d,pts[:-2],"#dec6ac",1)
    if v==2:line(d,[(270,300),(270,850)],accent,3)
    if v==4:d.rectangle((0,200,int(540*ease(t)),208),fill=accent)
    return a.texture(im,.05)
def stopmotion(a,v,t):
    c,c2,accent=PALETTES[v];im=base("#e8dece");d=ImageDraw.Draw(im)
    st=math.floor(t*10)/10
    for i in range(12):
        a0=i*math.tau/12+st*.8
        if v==0:x=270+145*math.cos(a0);y=445+145*math.sin(a0)
        elif v==1:x=75+(i%4)*130;y=260+(i//4)*170+(1-ease(st*3-i*.08))*-300
        elif v==2:x=60+i%4*126;y=770-(i//4)*185-35*pulse(i*.1+st)
        elif v==3:x=270+(100+(i%3)*35)*math.cos(a0);y=440+(100+(i%3)*35)*math.sin(a0)
        else:x=270+155*math.cos(i*.55);y=450+155*math.sin(i*.55+st*.8)
        r=40+8*pulse(i*.23+st);d.ellipse((x-r+9,y-r+13,x+r+9,y+r+13),fill="#ae9d85")
        d.ellipse((x-r,y-r,x+r,y+r),fill=[c,c2,"#b65d47"][i%3])
        d.ellipse((x-r*.58,y-r*.67,x-r*.1,y-r*.2),fill="#f2e4cb")
    word(d,(28,90),a.title,40,c)
    return a.texture(im,.07)
def hud(a,v,t):
    c,c2,accent=PALETTES[v];im=base("#0c2027");d=ImageDraw.Draw(im);cx,cy=270,462
    for x in range(20,W,35):line(d,[(x,55),(x,847)],"#1f4044",1)
    for y in range(55,850,35):line(d,[(20,y),(520,y)],"#1f4044",1)
    for r in [70,125,185,231]:circle(d,cx,cy,r,"#4e9694",1)
    phi=t*math.tau*(.7+v*.11)
    for j in range(18):a0=phi-j*.018;line(d,[(cx,cy),(cx+232*math.cos(a0),cy+232*math.sin(a0))],("#5caaa5" if j>10 else "#a7dcb9"),1)
    for i,(x,y) in enumerate([(208,308),(340,434),(180,603)]):
        r=8+16*pulse(t*2+i*.3);circle(d,x,y,r,accent,2);dot(d,x,y,4,accent)
        line(d,[(x,y),(x+55,y-35),(x+97,y-35)],accent,1)
        word(d,(x+59,y-56),"",12,c2)
    if v==1:line(d,[(25,100+700*t),(515,100+700*t)],accent,3)
    if v==4:circle(d,cx,cy,40+160*ease(t),accent,4)
    word(d,(28,68),"RADAR CONCEPTUAL",23,c2)
    return im
def newspaper(a,v,t):
    c,c2,accent=PALETTES[v];im=base("#d7ccba");d=ImageDraw.Draw(im)
    paper=Image.new("RGBA",(490,815),"#f1e9d9");pd=ImageDraw.Draw(paper)
    word(pd,(18,19),"NOVA",90,DARK,serif=True);word(pd,(20,127),a.title,31,DARK,serif=True);pd.line((18,172,470,172),fill=DARK,width=2)
    panel(paper,a.hero,(18,191,452,290),1.04+.12*t,.4+.15*t,.46)
    for x in [20,173,326]:
        for j in range(15):pd.rectangle((x,510+17*j,x+126-(j%4)*9,512+17*j),fill="#8f887a")
    word(pd,(20,782),"COMPOSICIÓN GRÁFICA",15,DARK)
    angle=[-5,0,-12,7,3][v]*(1-.35*ease(t))
    x=[13,20,24,10,17][v]+int((1-ease(t*1.5))*(120 if v%2 else -90));y=32+int((1-ease(t*1.5))*180)
    rotate_layer(im,paper,(x,y),angle)
    d=ImageDraw.Draw(im);d.rectangle((34,700,490,746),fill=c);word(d,(47,709),a.title,26,CREAM)
    return a.texture(im,.06)
def timeline(a,v,t):
    c,c2,accent=PALETTES[v];im=base(c);d=ImageDraw.Draw(im);q=ease(t*1.4)
    word(d,(28,82),"SECUENCIA CONCEPTUAL",22,c2);word(d,(28,140),a.title,105,CREAM)
    if v==2:
        circle(d,270,548,190,c2,2);d.arc((80,358,460,738),-90,-90+360*q,fill=accent,width=7)
        for i in range(3):ang=i*math.tau/3-math.pi/2;dot(d,270+190*math.cos(ang),548+190*math.sin(ang),10,accent)
    elif v in (0,3):
        y=510;line(d,[(42,y),(42+456*q,y)],accent,6)
        for i,s in enumerate(a.words):
            x=70+i*190
            if q>=i*.31:dot(d,x,y,12,c2);word(d,(min(x-18,405),y+42+(i%2)*75),s,17,CREAM,122)
    else:
        line(d,[(93,340),(93,340+415*q)],accent,5)
        for i,s in enumerate(a.words):
            y=365+i*174
            if q>=i*.28:dot(d,93,y,10,c2);word(d,(125,y-15),s,27,CREAM)
    return im
def iso_cube(d,x,y,s,h,colors):
    top,side,front=colors
    poly(d,[(x,y-h),(x+s,y+s*.53-h),(x,y+s*1.06-h),(x-s,y+s*.53-h)],top)
    poly(d,[(x-s,y+s*.53-h),(x,y+s*1.06-h),(x,y+s*1.06),(x-s,y+s*.53)],side)
    poly(d,[(x,y+s*1.06-h),(x+s,y+s*.53-h),(x+s,y+s*.53),(x,y+s*1.06)],front)
def isometric(a,v,t):
    c,c2,accent=PALETTES[v];im=base("#102a2f");d=ImageDraw.Draw(im);word(d,(28,70),"RELIEVE CONCEPTUAL",22,CREAM)
    cells=[(i,j) for i in range(5) for j in range(5)]
    cells.sort(key=lambda ij:ij[0]+ij[1])
    for i,j in cells:
        x=270+(i-j)*49;y=350+(i+j)*32
        if v==0:h=15+(25+12*i)*ease(t*2-(i+j)*.07)
        elif v==1:h=15+abs(math.sin((i+j)*.65+t*2))*100
        elif v==2:h=25+60*pulse(i*.23+j*.31-t)
        elif v==3:h=20+(i+1)*(j+1)*3*ease(t*2.0-j*.12)
        else:h=20+100*math.exp(-((i-2)**2+(j-2)**2)/4)*ease(t)
        colors=(("#d7a46d","#986940","#744b37") if i>=2 else ("#539b9a","#2b666d","#214b55"))
        iso_cube(d,x,y,45,h,colors)
    return im
def wireframe(a,v,t):
    c,c2,accent=PALETTES[v];im=base("#091821");d=ImageDraw.Draw(im);word(d,(28,70),"RELIEVE FICTICIO",23,c2)
    grid=[]
    for j in range(15):
        row=[]
        for i in range(18):
            x=i-8.5;y=j;z=(math.sin(i*.48+j*.34+t*2+v*.4)+math.sin(j*.7-i*.2))*28
            px=270+x*(10+j*1.7);py=250+j*34-z*(.4+j*.065)
            row.append((px,py))
        grid.append(row);line(d,row,accent if j==int(t*14) else "#367f85",2)
    for i in range(18):line(d,[row[i] for row in grid],c2 if i==int(t*17) and v%2 else "#32757b",1)
    if v in (1,3):line(d,[(20,300+470*t),(520,300+470*t)],accent,3)
    return im
def duotone(a,v,t):
    im=cover(a.duos[v],zoom=1.06+.14*t,cx=.42+.12*t,cy=.48);d=ImageDraw.Draw(im);c,c2,accent=PALETTES[v]
    layer=cover(a.hero,zoom=1.04+.12*t)
    if v==0:mask=Image.new("L",(W,H));md=ImageDraw.Draw(mask);md.rectangle((0,0,int(W*ease(t)),H),fill=255)
    elif v==1:mask=Image.new("L",(W,H));md=ImageDraw.Draw(mask);r=30+int(650*ease(t));md.ellipse((270-r,470-r,270+r,470+r),fill=255)
    elif v==2:mask=Image.new("L",(W,H));md=ImageDraw.Draw(mask);md.rectangle((0,100+int(200*t),W,650+int(200*t)),fill=255)
    elif v==3:mask=Image.new("L",(W,H));md=ImageDraw.Draw(mask);md.polygon([(0,0),(int(W*ease(t)),0),(W,int(H*ease(t))),(W,H),(0,H)],fill=255)
    else:mask=Image.new("L",(W,H));md=ImageDraw.Draw(mask);md.polygon([(0,H),(W,0),(W,H)],fill=int(255*ease(t)))
    im.paste(layer,(0,0),mask);d=ImageDraw.Draw(im);word(d,(31,72),"COLOR / CONTRASTE",24,CREAM)
    return im
def noir(a,v,t):
    z,x,y=travel(v,t);im=cover(a.mono,zoom=z,cx=x,cy=y);gray=ImageOps.grayscale(im)
    yy,xx=np.mgrid[:H,:W];cx=150+270*t;cy=380+120*math.sin(t*math.pi+v)
    a1=np.clip(1-((xx-cx)/360)**2-((yy-cy)/470)**2,.12,1)
    im=Image.fromarray(np.uint8(np.asarray(gray)*a1)).convert("RGBA")
    d=ImageDraw.Draw(im);d.rectangle((24,55,516,850),outline="#e1dbcf",width=2)
    if v==2:d.rectangle((0,0,190+int(t*180),H),fill=(10,10,10,220))
    word(d,(33,73),"TRATAMIENTO GRÁFICO",21,WHITE);return im
def glitch(a,v,t):
    im=cover(a.hero,zoom=1.03+.1*t);d=ImageDraw.Draw(im);rng=random.Random(int(t*12)+v*713)
    for i in range(3+v):
        y=rng.randrange(40,850);h=rng.randrange(12,65);dx=rng.randrange(-90,91)
        strip=im.crop((0,y,W,min(H,y+h)));place(im,strip,dx,y)
        line(d,[(0,y),(W,y)],"#70eedf",1)
    if v==2:
        for y in range(20,850,8):d.line((0,y,W,y),fill=(15,30,40,60),width=1)
    elif v==3:
        for i in range(12):
            x=rng.randrange(0,W-55);y=rng.randrange(80,780);p=im.crop((x,y,x+50,y+50));p=p.resize((8,8)).resize((50,50),Image.Resampling.NEAREST);place(im,p,x,y)
    elif v==4:d.rectangle((0,80+int(730*t),W,84+int(730*t)),fill="#e5f9ee")
    word(d,(32,70),"SEÑAL / VISUAL",24,WHITE);return im
def minimal(a,v,t):
    c,c2,accent=PALETTES[v];im=base("#e9e3d6");d=ImageDraw.Draw(im);word(d,(28,80),"FORMA / RITMO",25,c);q=ease(t)
    if v==0:
        for i in range(5):circle(d,270,470,40+55*i+25*q,c if i%2 else "#af684a",3)
    elif v==1:
        for i in range(5):
            x=65+i*83;y=420+100*math.sin(t*3+i);d.rounded_rectangle((x,y,x+65,y+160),12,fill=c if i%2 else "#b7644c")
    elif v==2:
        pts=[(80+i*95,420+70*math.sin(i+t*3)) for i in range(5)];line(d,pts,c,4)
        for i,(x,y) in enumerate(pts):dot(d,x,y,16,"#b7644c" if i%2 else c)
    elif v==3:
        for i in range(4):
            for j in range(4):
                r=15+14*pulse(i*.16+j*.24+t)
                dot(d,105+i*110,275+j*115,r,c if (i+j)%2 else "#b7644c")
    else:
        for i,s in enumerate(a.words):word(d,(35+int((1-ease(t*2-i*.2))*180),260+i*165),s,84,c if i%2 else "#b7644c",maxw=475)
    return im
def infographic(a,v,t):
    c,c2,accent=PALETTES[v];im=base(c);d=ImageDraw.Draw(im);word(d,(26,66),a.title,27,CREAM);q=ease(t*1.6)
    if v==0:
        for i in range(5):
            line(d,[(x,490+i*40+25*math.sin(x/44+t*3+i)) for x in range(-10,551,6)],c2,3)
        for i in range(5):poly(d,[(i*112,435),(i*112+56,240+i%2*45),(i*112+112,435)],"#ae7950")
        word(d,(32,750),"ESQUEMA CONCEPTUAL",29,accent)
    elif v==1:
        for i,s in enumerate(a.words):
            y=265+i*200;r=25+12*pulse(t+i*.2);circle(d,90,y,r,accent,4);word(d,(155,y-18),s,27,CREAM)
        line(d,[(90,300),(90,665)],c2,2)
    elif v==2:
        for i,(x,y) in enumerate([(115,300),(425,300),(270,650)]):
            r=32+18*pulse(t+i*.24);circle(d,x,y,r,c2,4);dot(d,x,y,8+9*q,accent)
        path=[(115,350),(270,650),(425,350)]
        line(d,path,c2,2); start,end=(path[0],path[1]) if q<.5 else (path[1],path[2]); u=q*2 if q<.5 else (q-.5)*2
        dot(d,start[0]+(end[0]-start[0])*u,start[1]+(end[1]-start[1])*u,12,accent)
    elif v==3:
        for i in range(3):
            x=100+i*170; y=460; r=52*ease(t*2-i*.24);circle(d,x,y,max(1,r),accent,8);word(d,(x-10,y-15),"",31,CREAM)
    else:
        for i in range(5):
            r=45+i*42;d.arc((270-r,470-r,270+r,470+r),-90,-90+280*q,fill=c2 if i%2 else accent,width=4)
    return im
def parallax(a,v,t):
    if a.foreground is None: raise ValueError("Parallax requiere capa alfa revisada")
    z,x,y=travel(v,t)
    im=cover(a.hero,zoom=z+.05,cx=x,cy=y)
    fg=cover(a.foreground,zoom=1.12-.06*t,cx=.52-.08*t,cy=.5)
    shift=int((t-.5)*(36+7*v))
    place(im,fg,shift,0)
    return im
def motionposter(a,v,t):
    c,c2,accent=PALETTES[v];im=base(c);d=ImageDraw.Draw(im);pic=cover(a.comic if v==3 else a.hero,zoom=1.2-.12*t)
    mask=Image.new("L",(W,H));md=ImageDraw.Draw(mask);q=ease(t*1.4)
    if v==0:md.polygon([(0,0),(W,0),(W,int(H*q)),(0,min(H,int(H*q)+250))],fill=255)
    elif v==1:r=int(650*q);md.ellipse((270-r,440-r,270+r,440+r),fill=255)
    elif v==2:md.rectangle((0,0,W,int(H*q)),fill=255)
    elif v==3:md.polygon([(0,150),(int(W*q),150),(W,800),(0,860)],fill=255)
    else:md.polygon([(int(W*(1-q)),0),(W,0),(W,H),(0,H)],fill=255)
    im.paste(pic,(0,0),mask);d=ImageDraw.Draw(im)
    poly(d,[(0,725),(W,630),(W,880),(0,880)],c)
    word(d,(28,731),a.title,68,c2);d.rectangle((30,825,30+int(330*q),834),fill=accent)
    return im
ENGINES={k:globals()[k] for k in FAMILY}
def draw(a,k,v,t,lab=False):
    if not 0<=v<5 or k not in ENGINES:raise ValueError("Estilo inválido")
    im=ENGINES[k](a,v,clamp(t))
    if im.size!=(W,H):raise ValueError("Tamaño inválido")
    return (label(im,k,v) if lab else im).convert("RGB")
