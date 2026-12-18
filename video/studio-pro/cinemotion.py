#!/usr/bin/env python3
# NOVA CineMotion LAB: compositor dual y generador 3D original.
import sys

def render_orbital():
    import bpy, math, argparse, random, sys
    from pathlib import Path
    from mathutils import Vector, Quaternion
    args=sys.argv[sys.argv.index("--")+1:] if "--" in sys.argv else []
    p=argparse.ArgumentParser();p.add_argument("--out",type=Path,required=True);p.add_argument("--width",type=int,default=432);p.add_argument("--fps",type=int,default=12);p.add_argument("--seconds",type=float,default=4);p.add_argument("--still",action="store_true");a=p.parse_args(args)
    a.out.mkdir(parents=True,exist_ok=True)
    bpy.ops.wm.read_factory_settings(use_empty=True); sc=bpy.context.scene
    sc.render.engine="CYCLES";sc.cycles.samples=12;sc.cycles.use_denoising=False;sc.cycles.max_bounces=3
    sc.render.resolution_x=a.width;sc.render.resolution_y=round(a.width*16/9/2)*2;sc.render.resolution_percentage=100
    sc.render.fps=a.fps;sc.frame_start=1;sc.frame_end=round(a.fps*a.seconds)
    sc.render.image_settings.file_format="PNG";sc.render.image_settings.color_mode="RGB";sc.render.threads_mode="FIXED";sc.render.threads=8
    sc.view_settings.view_transform="AgX";sc.view_settings.look="AgX - Medium High Contrast"
    def material(name,c,metal=.0,rough=.5,emit=0.0):
     m=bpy.data.materials.new(name);m.use_nodes=True;b=m.node_tree.nodes.get("Principled BSDF")
     b.inputs["Base Color"].default_value=(*c,1);b.inputs["Metallic"].default_value=metal;b.inputs["Roughness"].default_value=rough
     if emit:b.inputs["Emission Color"].default_value=(*c,1);b.inputs["Emission Strength"].default_value=emit
     return m
    def curve(name,pts,rad,m,parent=None):
     c=bpy.data.curves.new(name,"CURVE");c.dimensions="3D";c.bevel_depth=rad;c.bevel_resolution=2;c.resolution_u=2
     s=c.splines.new("POLY");s.points.add(len(pts)-1)
     for i,v in enumerate(pts):s.points[i].co=(*v,1)
     o=bpy.data.objects.new(name,c);sc.collection.objects.link(o);c.materials.append(m)
     if parent:o.parent=parent
     return o
    def sphere(name,r,loc,m,parent=None,segments=16):
     bpy.ops.mesh.primitive_uv_sphere_add(segments=segments,ring_count=max(8,segments//2),radius=r,location=loc)
     o=bpy.context.object;o.name=name;o.data.materials.append(m)
     for f in o.data.polygons:f.use_smooth=True
     if parent:o.parent=parent
     return o
    def orbit(r,theta,tilt=0):
     v=Vector((r*math.cos(theta),r*math.sin(theta),0));return Quaternion((1,0,0),tilt)@v
    def look(obj,aim):obj.rotation_euler=(Vector(aim)-obj.location).to_track_quat("-Z","Y").to_euler()
    def lamp(loc,power,color,size):
     bpy.ops.object.light_add(type="AREA",location=loc);o=bpy.context.object;o.data.energy=power;o.data.color=color;o.data.shape="DISK";o.data.size=size;look(o,(0,0,0))
    navy=material("Esfera cerámica azul profundo",(.018,.082,.13),.62,.28); cyan=material("Trazado cian",(.05,.65,.72),.35,.3,.65); gold=material("Cobre",(.9,.43,.09),.78,.25,.45); white=material("Pulsos marfil",(.88,.98,1),.1,.24,4);dim=material("Retícula fina",(.055,.25,.33),.5,.38,.15); amber=material("Impulsos cálidos",(1,.41,.08),.25,.22,3);dark=material("Fondo mate",(.009,.025,.034),.1,.8)
    root=bpy.data.objects.new("Planeta abstracto · no geográfico",None);sc.collection.objects.link(root)
    core=sphere("Esfera",1.53,(0,0,0),navy,root,64)
    # Spherical graticule, with an abstract non-cartographic lattice.
    for lat in [-65,-45,-25,0,25,45,65]:
     l=math.radians(lat);curve("Paralelo",[(1.542*math.cos(l)*math.cos(t*math.tau/160),1.542*math.cos(l)*math.sin(t*math.tau/160),1.542*math.sin(l)) for t in range(161)],.007,dim,root)
    for lon in range(0,360,20):
     l=math.radians(lon);curve("Meridiano",[(1.544*math.cos(t*math.pi/90-math.pi/2)*math.cos(l),1.544*math.cos(t*math.pi/90-math.pi/2)*math.sin(l),1.544*math.sin(t*math.pi/90-math.pi/2)) for t in range(91)],.006,dim,root)
    # Dense dot constellation is decorative, not actual population or data.
    rng=random.Random(87)
    for i in range(115):
     z=rng.uniform(-1.4,1.4);th=rng.uniform(0,math.tau);r=math.sqrt(1.558**2-z*z)
     sphere("Nodo",.016 if i%5 else .034,(r*math.cos(th),r*math.sin(th),z),cyan if i%4 else gold,root,12)
    # Tilted physical rings and travelling signal beads, revealed over time.
    for i,(radius,tilt) in enumerate([(1.86,.23),(2.03,1.0),(2.24,-.76),(2.52,.60)]):
     ring=curve(f"Órbita {i}",[orbit(radius,math.tau*j/190,tilt) for j in range(191)],.019 if i<3 else .010,gold if i%2 else cyan)
     ring.data.bevel_factor_end=.46;ring.data.keyframe_insert("bevel_factor_end",frame=1)
     ring.data.bevel_factor_end=1.;ring.data.keyframe_insert("bevel_factor_end",frame=max(2,round(sc.frame_end*.55)))
     for k in range(2):
      bead=sphere("Pulso en tránsito",.067 if k==0 else .038,orbit(radius,i*1.35+k*math.pi,tilt),white if i%2==0 else amber,None,20)
      # Real positions on a world-space arc: track every fourth frame.
      for f in range(1,sc.frame_end+1,2):
       u=(f-1)/max(1,sc.frame_end-1);bead.location=orbit(radius,i*1.35+k*math.pi+math.tau*(.52+i*.10)*u,tilt);bead.keyframe_insert("location",frame=f)
      bead.location=orbit(radius,i*1.35+k*math.pi+math.tau*(.52+i*.10),tilt);bead.keyframe_insert("location",frame=sc.frame_end)
    # Curved paths float off the sphere, visually connecting notional nodes.
    for i in range(9):
     th=i*math.tau/9; lat0=-.42+(.1*i)%0.9; th2=th+.98
     pts=[]
     for j in range(65):
      u=j/64;r=1.57+.35*math.sin(math.pi*u);la=lat0+.27*math.sin(math.pi*u);an=th+(th2-th)*u
      pts.append((r*math.cos(la)*math.cos(an),r*math.cos(la)*math.sin(an),r*math.sin(la)))
     line=curve("Arco de señal",pts,.02,cyan if i%2 else gold,root)
     f=1+i*2;line.data.bevel_factor_end=0;line.data.keyframe_insert("bevel_factor_end",frame=f);line.data.bevel_factor_end=1;line.data.keyframe_insert("bevel_factor_end",frame=min(sc.frame_end,f+15))
    # Fine dust suspended in deep space; renderable geometry, not random flicker.
    for i in range(80):
     pos=(rng.uniform(-5,5),rng.uniform(-4,5),rng.uniform(-4,4))
     if Vector(pos).length<2.8:continue
     obj=sphere("Partícula ambiental",rng.uniform(.007,.018),pos,dim if i%7 else cyan,None,8)
     obj.keyframe_insert("location",frame=1);obj.location.z+=.18;obj.keyframe_insert("location",frame=sc.frame_end)
    root.rotation_euler=(.23,-.12,-.66);root.keyframe_insert("rotation_euler",frame=1)
    root.rotation_euler=(.31,.05,.92);root.keyframe_insert("rotation_euler",frame=sc.frame_end)
    sc.world=bpy.data.worlds.new("Azul carbón");sc.world.use_nodes=True;sc.world.node_tree.nodes.get("Background").inputs[0].default_value=(.019,.044,.07,1);sc.world.node_tree.nodes.get("Background").inputs[1].default_value=.34
    lamp((1,-5,5),1250,(.42,.78,1),5);lamp((-5,-1,1),1100,(1,.62,.32),4);lamp((2,3,4),1600,(.35,.84,1),3)
    bpy.ops.object.camera_add();cam=bpy.context.object;sc.camera=cam;cam.data.lens=43
    for f,pos,aim,lens in [(1,(5.3,-8.6,4.3),(0,0,-.05),45),(round(sc.frame_end*.45),(4,-8.4,2.4),(0,0,0),48),(sc.frame_end,(1.2,-8.7,3.1),(0,0,.15),48)]:
     cam.location=pos;look(cam,aim);cam.data.lens=lens;cam.keyframe_insert("location",frame=f);cam.keyframe_insert("rotation_euler",frame=f);cam.data.keyframe_insert("lens",frame=f)
    if a.still:sc.frame_set(sc.frame_end//2);sc.render.filepath=str(a.out/"preview.png");bpy.ops.render.render(write_still=True)
    else:
     sc.render.filepath=str(a.out/"orbit-");bpy.ops.render.render(animation=True)

if "--orbital" in sys.argv:
    sys.argv.remove("--orbital")
    render_orbital()
    sys.exit(0)

#!/usr/bin/env python3
"""NOVA CineMotion: compositor de planos y máscaras continuas.
No crea ni publica noticias. Los assets conceptuales deben ser rotulados.
Formatos: secuencia de fotogramas 3D, ilustración animada por malla, ilustración cómic.
Plan JSON local y fuentes explícitas; se niega a descargar o escribir fuera de salida.
"""
import argparse, json, math, random, subprocess, wave
from pathlib import Path
from functools import lru_cache
import numpy as np
from PIL import Image,ImageDraw,ImageFont,ImageFilter,ImageEnhance
HERE=Path(__file__).resolve().parent
W,H=720,1280;FPS=24
INK=(8,20,29);CREAM="#f3eee1";GOLD="#e6ad64";ACID="#d8f94b"
KIND={"frames","wave","comic"};TRANS={"cut","soft_iris","diagonal","dissolve"}
ASSET_RULES={"3d_sequence":"frames","illustration_water_layers":"wave","comic_illustration":"comic"}
def clamp(x):return max(0.,min(1.,x))
def ease(x):x=clamp(x);return x*x*(3-2*x)
def cover(im,wh=(W,H),z=1.,cx=.5,cy=.5):
 w,h=wh;iw,ih=im.size;r=max(w/iw,h/ih)*z;cw,ch=w/r,h/r;x=max(0,min(iw-cw,iw*cx-cw/2));y=max(0,min(ih-ch,ih*cy-ch/2));return im.resize(wh,Image.Resampling.BICUBIC,box=(x,y,x+cw,y+ch)).convert("RGB")
@lru_cache(None)
def font(sz,serif=False):
 return ImageFont.truetype("/usr/share/fonts/truetype/dejavu/"+("DejaVuSerif-Bold.ttf" if serif else "DejaVuSans-Bold.ttf"),sz)
def label(im,shot,t):
 d=ImageDraw.Draw(im);name=shot["label"]
 # Compact brand, never a presentation header, no full-screen text-only still.
 d.rounded_rectangle((27,23,218,59),radius=8,fill=(9,24,30));d.rectangle((39,32,44,50),fill=ACID);d.text((55,31),"NOVA",font=font(21),fill=CREAM)
 d.rounded_rectangle((27,H-66,min(W-27,43+int(font(16).getlength(name))),H-33),radius=6,fill=(9,24,30));d.text((37,H-60),name,font=font(16),fill=CREAM)
 return im
def dim(im,amount=.15):
 x=np.asarray(im,dtype=np.float32);yy=np.linspace(-1,1,H,dtype=np.float32)[:,None];xx=np.linspace(-1,1,W,dtype=np.float32)[None,:]
 factor=1-amount*np.minimum(1,xx*xx+yy*yy)
 return Image.fromarray(np.uint8(np.clip(x*factor[:,:,None],0,255)))
def poly_mask(im,pts,blur=0):
 mask=Image.new("L",im.size);d=ImageDraw.Draw(mask);d.polygon([(round(x*im.width),round(y*im.height)) for x,y in pts],fill=255);return mask.filter(ImageFilter.GaussianBlur(blur)) if blur else mask
class Source:
 def __init__(self,shot,base):
  self.shot=shot;p=(base/shot["source"]).resolve()
  if shot["kind"]=="frames":
   self.frames=sorted(p.glob(shot.get("glob","*.png")))
   if len(self.frames)<12:raise ValueError(f"Secuencia 3D incompleta: {p}")
   self.im=None
  else:
   with Image.open(p) as pic:self.im=pic.convert("RGB")
   # Authored matte polygons in normalized image coordinates: only supplied assets are affected.
   self.water=poly_mask(self.im,shot["water"],6) if shot["kind"]=="wave" else None
   self.fg=poly_mask(self.im,shot["foreground"],4) if shot.get("foreground") else None
 @lru_cache(maxsize=5)
 def original_frame(self,i):
  with Image.open(self.frames[max(0,min(i,len(self.frames)-1))]) as im:return im.convert("RGB")
 def sequence(self,p):
  f=clamp(p)*(len(self.frames)-1);i=int(f);frac=f-i
  a=self.original_frame(i)
  if frac>1e-4:a=Image.blend(a,self.original_frame(i+1),frac)
  # Tiny spatial smoothing prevents severe render noise; real object motion is untouched.
  a=a.filter(ImageFilter.GaussianBlur(.32));return cover(a)
 def wave(self,p,t):
  pic=self.im; iw,ih=pic.size
  # Dense animated mesh with independent rolling phase; only the supplied sea matte is affected.
  # The still image is an illustration, not actual motion captured by a camera.
  def offset(x,y):
   x0=x/iw;y0=y/ih;env=math.sin(math.pi*x0)**.40*math.sin(math.pi*y0)**.45
   return (x+env*(7.5*math.sin(y0*70-t*3.9)+4*math.sin(x0*19+y0*35+t*3.1)),
           y+env*(4.8*math.sin(x0*31+y0*53-t*4.7)+2.2*math.sin(y0*100+t*3)))
  mesh=[]
  for y in range(0,ih,52):
   for x in range(0,iw,52):
    x2=min(iw,x+52);y2=min(ih,y+52);quad=(*offset(x,y),*offset(x,y2),*offset(x2,y2),*offset(x2,y))
    mesh.append(((x,y,x2,y2),quad))
  warped=pic.transform(pic.size,Image.Transform.MESH,mesh,Image.Resampling.BICUBIC)
  mixed=Image.composite(warped,pic,self.water)
  # Slow background dolly with a separately moving foreground matte (2.5D).
  bg=cover(mixed,z=1.05+.11*ease(p),cx=.46+.08*ease(p),cy=.50)
  if self.fg:
   fg=pic.convert("RGBA");fg.putalpha(self.fg)
   layer=cover_rgba(fg,(W,H),1.10+.16*ease(p),.45+.03*ease(p),.50+.025*ease(p))
   bg=Image.alpha_composite(bg.convert("RGBA"),layer).convert("RGB")
  # Sun illumination slowly crosses the frame. Very low amplitude so it never flashes.
  x=np.asarray(bg,dtype=np.float32);yy,xx=np.ogrid[:H,:W];g=np.exp(-((xx-(110+200*p))/360)**2-((yy-180)/370)**2).astype("float32")
  x=x*(1+.07*g[:,:,None]);return Image.fromarray(np.uint8(np.clip(x,0,255)))
 def comic(self,p,t):
  # One piece of authored illustration, re-composed through animated diagonals.
  pic=self.im;bg=cover(pic,z=1.06+.16*ease(p),cx=.44+.10*p,cy=.49)
  if p<.43:
   # Sequential diagonal inking: a moving, full-frame brush strip.
   b=cover(pic,z=1.19+.08*p,cx=.61-.14*p,cy=.51);m=Image.new("L",(W,H));md=ImageDraw.Draw(m);x=-350+int(1450*ease(p/.43));md.polygon([(0,0),(x,0),(x-310,H),(0,H)],fill=255)
   bg=Image.composite(b,bg,m);d=ImageDraw.Draw(bg);d.line((x,0,x-310,H),fill="#131e29",width=10)
  else:
   # Camera traverses a continuous moving triptych. All panels move, not a static collage.
   k=ease((p-.43)/.57); canvas=Image.new("RGB",(W,H),"#e3bd7a")
   # Every diagonal border travels continuously while its own camera follows a path.
   boundaries=[0,round(405+100*math.sin(k*math.pi)),round(870-80*math.sin(k*math.pi)),H]
   for i,(cx,cy) in enumerate([(.49,.25),(.31,.55),(.75,.75)]):
    y0,y1=boundaries[i],boundaries[i+1];h=y1-y0+90;shift=math.sin((k+i*.32)*math.pi)
    frame=cover(pic,(W,h),1.09+.23*k,min(.94,max(.06,cx+.15*shift)),min(.91,max(.09,cy+.07*shift)))
    layer=Image.new("RGB",(W,H),"#e3bd7a");layer.paste(frame,(0,y0-35))
    mask=Image.new("L",(W,H));md=ImageDraw.Draw(mask);oblique=round(75*math.sin(k*math.pi+i*.36))
    md.polygon([(0,y0),(W,y0+oblique),(W,y1+oblique),(0,y1)],fill=255)
    canvas.paste(layer,(0,0),mask);d=ImageDraw.Draw(canvas);d.line((0,y0,W,y0+oblique),fill="#141c27",width=12)
   bg=canvas
  # A brief gust of stylized ink/speed lines, rendered from paths with moving endpoints.
  d=ImageDraw.Draw(bg);q=math.sin(math.pi*clamp(p/.5)) if p<.5 else 0
  for j in range(15):
   angle=-.65+j*.097;speed=65+14*j;x=60+j*41+int(55*t);y=60+int(32*math.sin(j))
   if q>.05:d.line((x,y,x+q*speed*math.cos(angle),y+q*speed*math.sin(angle)),fill="#f6dfb1",width=2)
  return bg
 def draw(self,p,t):
  kind=self.shot["kind"]
  if kind=="frames":im=self.sequence(p)
  elif kind=="wave":im=self.wave(p,t)
  else:im=self.comic(p,t)
  return dim(im,.12)
def cover_rgba(im,wh,z,cx,cy):
 w,h=wh;iw,ih=im.size;r=max(w/iw,h/ih)*z;cw,ch=w/r,h/r;x=max(0,min(iw-cw,iw*cx-cw/2));y=max(0,min(ih-ch,ih*cy-ch/2));return im.resize(wh,Image.Resampling.BICUBIC,box=(x,y,x+cw,y+ch))
def trans(a,b,p,kind):
 p=ease(p)
 if kind=="cut":return b
 if kind=="dissolve":return Image.blend(a,b,p)
 m=Image.new("L",(W,H));d=ImageDraw.Draw(m)
 if kind=="soft_iris":
  r=int(math.hypot(W,H)*.53*p);d.ellipse((W/2-r,H/2-r,W/2+r,H/2+r),fill=255)
 else:
  x=-H+int((W+H)*p);d.polygon([(0,0),(x+H,0),(x,H),(0,H)],fill=255)
 m=m.filter(ImageFilter.GaussianBlur(12))
 if p>=.999:return b
 if p<=.001:return a
 return Image.composite(b,a,m)
def audio(out,seconds,events):
 # Original synthetic cinematic pulse, soft swells and whooshes; no third-party music.
 sr=48000;t=np.arange(round(sr*seconds))/sr;env=np.minimum(1,t/.35)*np.minimum(1,(seconds-t)/.45)
 rng=np.random.default_rng(205);n=rng.normal(0,1,len(t));low=np.convolve(n,np.ones(37)/37,mode="same");low/=np.max(np.abs(low))
 b=.035*np.sin(2*np.pi*55*t)+.022*np.sin(2*np.pi*82.407*t+.3*np.sin(t*2))+.009*np.sin(2*np.pi*110*t)
 pulse=np.sin(math.pi*np.mod(t*1.35,1))**8;b*=.48+.52*pulse
 b+=low*.028
 for event in events:
  dt=t-event;m=(dt>=-.43)&(dt<=.58);s=np.clip((dt+.43)/1.01,0,1);swell=np.sin(np.pi*s)**2
  b+=m*swell*(low*.08+.065*np.sin(2*np.pi*(70+160*s)*dt))
  m=dt>=0;b+=m*.08*np.sin(2*np.pi*42*dt)*np.exp(-np.maximum(dt,0)*12)
 b*=env; b=np.tanh(b*1.4)*.88; dest=out/"original-sound.wav"
 with wave.open(str(dest),"wb") as f:f.setnchannels(1);f.setsampwidth(2);f.setframerate(sr);f.writeframes((b*32767).astype("<i2").tobytes())
 return dest
def load_plan(path,mode="chatgpt"):
 j=json.loads(path.read_text(encoding="utf-8"));shots=j["shots"]
 if j.get("state")!="PENDIENTE DE APROBACIÓN EDITORIAL" or not 2<=len(shots)<=12:raise ValueError("Plan no válido")
 if mode not in {"auto","chatgpt"}:raise ValueError("Director inválido")
 for i,s in enumerate(shots):
  expected=ASSET_RULES.get(s.get("asset_type"))
  if not expected:raise ValueError("No se admite imagen estática sin tratamiento de movimiento comprobable")
  if mode=="auto":
   s["kind"]=expected;s["transition"]="cut" if i==0 else ("soft_iris" if expected=="frames" else "diagonal" if expected=="comic" else "dissolve")
  elif s.get("kind")!=expected or not s.get("reason"):raise ValueError("ChatGPT: tratamiento compatible y motivo explícito requeridos")
  if s.get("kind") not in KIND or s.get("transition") not in TRANS or not 1.5<=s.get("seconds",0)<=15:raise ValueError("Plano inválido")
  if not s.get("label") or not s.get("credit") or not s.get("reviewed"):raise ValueError("Recurso no revisado")
  if s["kind"]=="wave" and not (s.get("water") and s.get("foreground")):raise ValueError("Se necesitan máscaras explícitas")
 j["mode"]=mode;j["api_used"]=False
 return j
def render(plan_path,out,mode="chatgpt",voice=None):
 plan=load_plan(plan_path,mode);out.mkdir(parents=True,exist_ok=True);shots=plan["shots"]; sources=[Source(s,plan_path.parent) for s in shots]
 length=[round(s["seconds"]*FPS) for s in shots];total=sum(length)/FPS;events=np.cumsum([0]+length[:-1])/FPS
 wav=audio(out,total,events);video=out/"nova-cinemotion.mp4"
 cmd=["ffmpeg","-hide_banner","-loglevel","error","-y","-f","rawvideo","-pixel_format","rgb24","-video_size",f"{W}x{H}","-framerate",str(FPS),"-i","-","-i",str(wav),"-map","0:v:0","-map","1:a:0","-t",str(total),"-c:v","libx264","-preset","veryfast","-crf","18","-pix_fmt","yuv420p","-c:a","aac","-b:a","160k","-movflags","+faststart",str(video)]
 if voice:
  voice=voice.resolve(); info=json.loads(subprocess.check_output(["ffprobe","-v","error","-show_format","-of","json",str(voice)]));dur=float(info["format"]["duration"])
  if abs(dur-total)>.65:raise ValueError(f"La locución ({dur:.2f}s) no coincide con el montaje ({total:.2f}s)")
  pos=cmd.index("-map");cmd[pos:pos]=["-i",str(voice),"-filter_complex","[1:a]volume=0.38[bed];[2:a]loudnorm=I=-16:TP=-1.5:LRA=7,apad[v];[bed][v]amix=inputs=2:duration=first:normalize=0,alimiter=limit=0.95[a]"];cmd[cmd.index("1:a:0")]="[a]"
 proc=subprocess.Popen(cmd,stdin=subprocess.PIPE);prior=None;checks=[];thumbs=[]
 try:
  for i,(shot,source,n) in enumerate(zip(shots,sources,length)):
   # Incoming and outgoing frames remain one continuous montage. No per-shot full-page cards.
   prev=prior;first=None;last=None
   for j in range(n):
    p=j/max(1,n-1);t=j/FPS
    im=source.draw(p,t)
    if j==round(n*.2):first=im.copy()
    if j==round(n*.78):last=im.copy()
    if prev is not None and j<12:im=trans(prev,im,j/11,shot["transition"])
    prior=im.copy()
    label(im,shot,t)
    proc.stdin.write(im.tobytes())
    if j in [round(n*.20),round(n*.65)]:thumbs.append(im.copy())
   diff=float(np.mean(np.abs(np.asarray(first).astype("int16")-np.asarray(last).astype("int16"))))
   if diff<1.:raise ValueError("Plano sin movimiento suficiente: "+shot["kind"])
   checks.append({"kind":shot["kind"],"seconds":n/FPS,"frame_difference":round(diff,3),"source":shot["source"],"source_frames":len(source.frames) if shot["kind"]=="frames" else None,"transition":shot["transition"]})
   print("Plano",i+1,shot["kind"],f"Δ {diff:.2f}",flush=True)
 finally:proc.stdin.close()
 if proc.wait():raise RuntimeError("FFmpeg no pudo codificar")
 probe=json.loads(subprocess.check_output(["ffprobe","-v","error","-show_streams","-show_format","-of","json",str(video)]))
 vs=next(s for s in probe["streams"] if s["codec_type"]=="video");au=next(s for s in probe["streams"] if s["codec_type"]=="audio")
 assert vs["codec_name"]=="h264" and au["codec_name"]=="aac" and vs["width"]==W and vs["height"]==H and int(vs["nb_frames"])==sum(length)
 sheet=Image.new("RGB",(4*216,2*384),"#10252c")
 for i,im in enumerate(thumbs[:8]):sheet.paste(im.resize((216,384),Image.Resampling.LANCZOS),((i%4)*216,(i//4)*384))
 sheet.save(out/"revision-cinemotion.jpg",quality=93)
 report={"state":"PENDIENTE DE APROBACIÓN EDITORIAL","width":W,"height":H,"duration":float(probe["format"]["duration"]),"frames":int(vs["nb_frames"]),"fps":FPS,"shots":checks,"technical_check":"pass","scope":"Muestrario conceptual. Dos secuencias Blender (resolución original 432x768), un plano generado con malla y recorte ilustrativo, otro con composición cómic. Diseño sonoro original; pista de voz opcional.","api_used":False,"mode":mode,"voice":"locución local suministrada" if voice else "sin locución"}
 (out/"qa-cinemotion.json").write_text(json.dumps(report,ensure_ascii=False,indent=2));print(report,flush=True)
if __name__=="__main__":
 p=argparse.ArgumentParser();p.add_argument("--plan",type=Path,required=True);p.add_argument("--out",type=Path,required=True);p.add_argument("--mode",choices=["auto","chatgpt"],default="chatgpt");p.add_argument("--voice",type=Path);p.add_argument("--plan-only",action="store_true");a=p.parse_args();
 if a.plan_only:
  a.out.mkdir(parents=True,exist_ok=True);(a.out/"plan-aprobacion-pendiente.json").write_text(json.dumps(load_plan(a.plan,a.mode),ensure_ascii=False,indent=2))
 else:render(a.plan,a.out,a.mode,a.voice)
