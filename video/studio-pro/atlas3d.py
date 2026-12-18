#!/usr/bin/env python3
"""NOVA ATLAS 3D · 10 geometrías animadas x 5 direcciones físicas = 50 presets.
Blender 4.x, recurso conceptual sin datos ni representación documental.
Ejemplo: blender -b -t 8 -P atlas3d.py -- --family city --variant 2 --out frames
--audit comprueba dos fotogramas de los 50 presets. --reel genera una toma por familia.
"""
import bpy, math, random, sys, argparse, json, hashlib
from pathlib import Path
from mathutils import Vector
import numpy as np
args=sys.argv[sys.argv.index("--")+1:] if "--" in sys.argv else []
p=argparse.ArgumentParser();p.add_argument("--out",type=Path,required=True);p.add_argument("--family",choices=["city","mobility","energy","mechanism","origami","cellular","contour","waveform","assembly","swarm"],default="city");p.add_argument("--variant",type=int,choices=range(1,6),default=1);p.add_argument("--width",type=int,default=720);p.add_argument("--fps",type=int,default=10);p.add_argument("--seconds",type=float,default=2.);p.add_argument("--samples",type=int,default=32);p.add_argument("--audit",action="store_true");p.add_argument("--reel",action="store_true");a=p.parse_args(args)
a.out.mkdir(parents=True,exist_ok=True)
FAMILIES={
"city":("CIUDAD EN CONSTRUCCIÓN",["Avenida ascendente","Distrito orbital","Cúpula metropolitana","Barrido de fachadas","Entrada a ras de calle"],"Arquitectura conceptual de piezas y torres 3D."),
"mobility":("MOVILIDAD",["Cruce de trayectorias","Recorrido aéreo","Cruce de líneas","Seguimiento de ruta","Aproximación de vehículo"],"Vías y cápsulas en movimiento, esquema sin datos de tráfico."),
"energy":("ENERGÍA",["Hélice ascendente","Doble órbita","Arcos de transferencia","Transmisión lateral","Acercamiento electromagnético"],"Escultura de filamentos y pulsos; no simulación científica."),
"mechanism":("MECÁNICA",["Engranaje de apertura","Rotación de conjunto","Detalle del mecanismo","Vista oblicua","Seguimiento de dientes"],"Piezas dentadas rotativas conceptuales; no modelo de ingeniería."),
"origami":("ORIGAMI CINÉTICO",["Pliegue en cascada","Despliegue orbital","Apertura de abanico","Onda de papel","Teatro de pliegues"],"Superficies trianguladas que se pliegan individualmente."),
"cellular":("ESTRUCTURA MOLECULAR",["Vibración de enlaces","Escultura en órbita","Expansión tridimensional","Reagrupación lateral","Macrodolly"],"Red biomolecular abstracta, no molécula real ni dato científico."),
"contour":("RELIEVE VIVO",["Onda de terreno","Orbital topográfico","Estratificación elevada","Corte de contorno","Macro del relieve"],"Malla topográfica animada, geografía ficticia."),
"waveform":("ONDA ESCULTÓRICA",["Pulso ascendente","Onda helicoidal","Cresta radial","Onda lateral","Seguimiento de cresta"],"Formas en onda decorativa, sin datos."),
"assembly":("ENSAMBLAJE",["Módulos que convergen","Órbita de construcción","Columna que se arma","Espiral de piezas","Perspectiva de ensamblaje"],"Piezas tridimensionales que se ensamblan y cambian disposición."),
"swarm":("CONSTELACIÓN DE PARTÍCULAS",["Vórtice","Anillo en formación","Esfera expansiva","Ráfaga de partículas","Tránsito entre núcleos"],"Nube y partículas animadas abstractas.")
}
PALETTES={
"city":((.025,.09,.14),(.035,.48,.52),(.95,.55,.16),(.055,.13,.18)),
"mobility":((.045,.07,.08),(.9,.48,.10),(.09,.73,.69),(.06,.10,.12)),
"energy":((.015,.03,.075),(.04,.52,.73),(1,.35,.06),(.028,.04,.09)),
"mechanism":((.063,.038,.022),(.70,.42,.17),(.24,.42,.48),(.09,.06,.05)),
"origami":((.13,.07,.055),(.75,.32,.13),(.90,.75,.47),(.20,.13,.10)),
"cellular":((.025,.05,.07),(.12,.59,.50),(.87,.75,.39),(.035,.09,.10)),
"contour":((.015,.05,.06),(.05,.42,.37),(.80,.52,.23),(.022,.07,.08)),
"waveform":((.035,.045,.095),(.16,.35,.73),(.75,.37,.53),(.048,.065,.12)),
"assembly":((.055,.035,.07),(.55,.22,.55),(.99,.64,.22),(.085,.045,.09)),
"swarm":((.02,.03,.08),(.055,.58,.80),(1,.38,.18),(.025,.045,.08))}
def mat(name,c,metal=0.,rough=.5,emit=0):
 m=bpy.data.materials.new(name);m.use_nodes=True;bs=m.node_tree.nodes.get("Principled BSDF");bs.inputs["Base Color"].default_value=(*c,1);bs.inputs["Metallic"].default_value=metal;bs.inputs["Roughness"].default_value=rough
 if emit:bs.inputs["Emission Color"].default_value=(*c,1);bs.inputs["Emission Strength"].default_value=emit
 return m
def objmesh(name,verts,faces,m):
 me=bpy.data.meshes.new(name);me.from_pydata(verts,[],faces);me.update();o=bpy.data.objects.new(name,me);bpy.context.scene.collection.objects.link(o);o.data.materials.append(m);return o
def cube(loc,scale,m,bevel=.03):
 bpy.ops.mesh.primitive_cube_add(size=1,location=loc);o=bpy.context.object;o.scale=scale;bpy.ops.object.transform_apply(location=False,rotation=False,scale=True);o.data.materials.append(m)
 if bevel:be=o.modifiers.new("Borde pulido","BEVEL");be.width=bevel;be.segments=2;o.modifiers.new("Normales","WEIGHTED_NORMAL")
 return o
def sphere(loc,r,m,seg=12):
 bpy.ops.mesh.primitive_uv_sphere_add(segments=seg,ring_count=max(8,seg//2),radius=r,location=loc);o=bpy.context.object;o.data.materials.append(m)
 for f in o.data.polygons:f.use_smooth=True
 return o
def rod(x,y,r,m):
 v=Vector(y)-Vector(x);bpy.ops.mesh.primitive_cylinder_add(vertices=10,radius=r,depth=v.length,location=(Vector(x)+Vector(y))/2);o=bpy.context.object;o.rotation_euler=v.to_track_quat("Z","Y").to_euler();o.data.materials.append(m);return o
def curve(pts,r,m):
 c=bpy.data.curves.new("trayectoria","CURVE");c.dimensions="3D";c.bevel_depth=r;c.bevel_resolution=2;s=c.splines.new("POLY");s.points.add(len(pts)-1)
 for i,pt in enumerate(pts):s.points[i].co=(*pt,1)
 o=bpy.data.objects.new("trayectoria",c);bpy.context.scene.collection.objects.link(o);c.materials.append(m);return o
def ease(x):x=max(0,min(1,x));return x*x*(3-2*x)
def key(obj,attr,frames,fn):
 for f in frames:setattr(obj,attr,fn((f-1)/(frames[-1]-1)));obj.keyframe_insert(attr,frame=f)
def orient(o,loc,target):o.location=loc;o.rotation_euler=(Vector(target)-o.location).to_track_quat("-Z","Y").to_euler()
def lighting(sc,col):
 for loc,pow,colr,size in [((3,-5,7),1450,(1,.78,.55),5),((-5,-3,4),1250,(.34,.73,1),5),((1,5,6),1700,(.65,.85,1),4)]:
  bpy.ops.object.light_add(type="AREA",location=loc);o=bpy.context.object;o.data.energy=pow;o.data.color=colr;o.data.shape="DISK";o.data.size=size;orient(o,loc,(0,0,.8))
 sc.world=bpy.data.worlds.new("estudio");sc.world.use_nodes=True;sc.world.node_tree.nodes.get("Background").inputs[0].default_value=(*col,1);sc.world.node_tree.nodes.get("Background").inputs[1].default_value=.55
def camera(sc,v,frames,radius=8,target=(0,0,1.0)):
 bpy.ops.object.camera_add();o=bpy.context.object;sc.camera=o;o.data.lens=42
 for f in frames:
  t=(f-1)/(frames[-1]-1)
  # Five spatial tracks, not five palette swaps.
  if v==1:ang=-math.pi*.42+.52*t;z=4.7-.7*t;r=radius+.5-.7*t;lens=36+2*t
  elif v==2:ang=-math.pi*.72+1.03*t;z=4.2+.55*t;r=radius;lens=37
  elif v==3:ang=-math.pi*.48+.22*t;z=6.5-2.8*t;r=radius+.6;lens=35+3*t
  elif v==4:ang=-math.pi*.58+.9*t;z=3.4;r=radius+.18*math.sin(t*math.pi);lens=37
  else:ang=-math.pi*.4+.35*t;z=2.6+1.4*t;r=radius+1.1-1.3*t;lens=34+4*t
  orient(o,(r*math.cos(ang),r*math.sin(ang),z),target);o.data.lens=lens;o.keyframe_insert("location",frame=f);o.keyframe_insert("rotation_euler",frame=f);o.data.keyframe_insert("lens",frame=f)
def city(sc,v,m,K):
 _,teal,gold,floor=m;rng=random.Random(180+v);cube((0,0,-.28),(5.8,5.2,.5),floor,.13)
 for i in range(6):
  for j in range(6):
   if i==2 or j==3:continue
   x=(i-2.5)*.79;y=(j-2.5)*.70;h=.55+rng.random()*1.95
   o=cube((x,y,h/2),(.54,.52,h),teal if (i+j)%3 else gold,.04)
   # Window strips are parented so the whole architecture rises in 3D.
   if h>1:
    for n in range(1,5):
     l=cube((x,y-.267,h*n/6),(.42,.018,.025),gold,.005);l.parent=o;l.matrix_parent_inverse=o.matrix_world.inverted()
   delay=(i+j)*.025
   key(o,"scale",K,lambda t,h=h,delay=delay:(1,1,.28+.72*ease((t+.16-delay)*1.5)))
   key(o,"location",K,lambda t,x=x,y=y,h=h,delay=delay:(x,y,h/2*(.28+.72*ease((t+.16-delay)*1.5))))
 for y in [-.32,.45]:curve([(-2.7,y,.04),(2.7,y,.04)],.023,gold)
 return (8.8,(0,0,.9))
def mobility(sc,v,m,K):
 _,teal,gold,floor=m;cube((0,0,-.24),(6.0,5.5,.42),floor,.12)
 for i in range(4):
  def path(t,i=i):
   x=-2.6+5.2*t;y=(i-1.5)*.84+.36*math.sin(t*math.tau+i*.55);z=.38+.16*i+.30*math.sin(t*math.pi)
   return (x,y,z)
  pts=[path(j/80) for j in range(81)];curve(pts,.075,teal if i%2 else gold)
  for j in range(6):
   pt=path(j/5);rod((pt[0],pt[1],-.02),pt,.045,floor)
  for k in range(2):
   o=cube(path(.1),(.38,.25,.19),gold if i%2 else teal,.07)
   key(o,"location",K,lambda t,i=i,k=k:path(.04+k*.26+i*.025+.57*t))
 return (8.2,(0,0,.6))
def energy(sc,v,m,K):
 _,teal,gold,floor=m
 for i in range(5):
  phase=i*math.tau/5
  def path(t,i=i,phase=phase):
   th=phase+t*math.tau*(1.12+v*.055);r=.9+.18*i+.22*math.sin(t*math.pi);return (r*math.cos(th),r*math.sin(th),-.1+3.25*t)
  c=curve([path(j/100) for j in range(101)],.038,teal if i%2 else gold)
  for f in K:c.data.bevel_factor_end=min(1,.33+(f-1)/(K[-1]-1)*.92);c.data.keyframe_insert("bevel_factor_end",frame=f)
  for k in range(3):
   o=sphere(path(.13),.09,teal if i%2==0 else gold,16)
   key(o,"location",K,lambda t,k=k,i=i,path=path:path(.04+t*.43+k*.22+i*.012))
 cube((0,0,-.22),(4.4,4.4,.32),floor,.13);return (8.2,(0,0,1.4))
def gear(r,teeth,loc,m):
 # Bevelled tooth mesh (solid geometry, not texture).
 verts=[];n=teeth*4
 for z in [-.14,.14]:
  for j in range(n):
   rad=r*(1.06 if j%4 in (1,2) else .88);theta=j*math.tau/n;verts.append((rad*math.cos(theta),rad*math.sin(theta),z))
 faces=[tuple(range(n-1,-1,-1)),tuple(range(n,2*n))]
 faces.extend((j,(j+1)%n,(j+1)%n+n,j+n) for j in range(n))
 o=objmesh("rueda dentada",verts,faces,m);o.location=loc;be=o.modifiers.new("Bisel","BEVEL");be.width=.025;be.segments=2;o.modifiers.new("Normales","WEIGHTED_NORMAL");return o
def mechanism(sc,v,m,K):
 _,teal,gold,floor=m;cube((0,0,-.28),(5.7,4.8,.48),floor,.1)
 for i,(r,x,y,z,teeth) in enumerate([(1.1,-1.27,.5,.42,24),(.8,.6,.62,.41,18),(.65,1.25,-.83,.39,16),(.62,-.2,-.91,.38,16)]):
  o=gear(r,teeth,(x,y,z),gold if i%2==0 else teal);sphere((x,y,z+.2),.22,teal if i%2==0 else gold,20)
  key(o,"rotation_euler",K,lambda t,i=i,teeth=teeth:(0,0,(1 if i%2 else -1)*t*2.1*24/teeth+i*.4))
 return (7.7,(0,0,.45))
def origami(sc,v,m,K):
 _,teal,gold,floor=m;cube((0,0,-.27),(5.5,4.6,.4),floor,.1)
 for i in range(8):
  x=(i-3.5)*.59;verts=[(-.38,-1.6,0),(.38,-1.6,0),(.38,1.6,0),(-.38,1.6,0),(0,0,.82)]
  o=objmesh("pliegue",verts,[(0,1,4),(1,2,4),(2,3,4),(3,0,4)],teal if i%2 else gold);o.location=(x,0,.12)
  sol=o.modifiers.new("Espesor de papel","SOLIDIFY");sol.thickness=.025
  key(o,"rotation_euler",K,lambda t,i=i:(.26*math.sin(t*math.tau+i*.7),.48*math.sin(t*math.tau+i*.56+v*.27),.09*math.sin(t*3+i)))
  key(o,"location",K,lambda t,i=i,x=x:(x,.19*math.sin(t*math.tau+i),.23+.34*(.5+.5*math.sin(t*math.tau-i*.42))))
 return (7.8,(0,0,.65))
def cellular(sc,v,m,K):
 _,teal,gold,floor=m;points=[];rng=random.Random(99)
 for i in range(22):
  theta=i*2.399963;z=.4+2.7*i/21;r=1.26*math.sin(math.pi*(i+.7)/23)+.20
  points.append(Vector((r*math.cos(theta),r*math.sin(theta),z)))
 root=bpy.data.objects.new("estructura",None);sc.collection.objects.link(root)
 for i,pnt in enumerate(points):
  o=sphere(pnt,.16+.08*(i%4==0),gold if i%4==0 else teal,16);o.parent=root
  key(o,"scale",K,lambda t,i=i:(.85+.25*math.sin(t*math.tau+i*.34),)*3)
  for j in range(i):
   if (pnt-points[j]).length<1.18 and (i+j)%3!=0:ro=rod(pnt,points[j],.03,floor);ro.parent=root
 key(root,"rotation_euler",K,lambda t:(.13*math.sin(t*math.pi),.14*math.sin(t*math.tau),t*1.6))
 return (7.5,(0,0,1.5))
def contour(sc,v,m,K):
 _,teal,gold,floor=m;n=36;verts=[];faces=[]
 def height(x,y,t):return .42+.65*math.exp(-(x*x+y*y)*.28)*math.sin(x*2+y*1.4+t*math.tau+v*.2)+.38*math.cos(y*1.8-t*2.2)
 for j in range(n):
  for i in range(n):
   x=-2.4+i*4.8/(n-1);y=-2.1+j*4.2/(n-1);verts.append((x,y,1.0+height(x,y,0)))
 for j in range(n-1):
  for i in range(n-1):
   k=j*n+i;faces.append((k,k+1,k+n+1,k+n))
 o=objmesh("malla topográfica",verts,faces,teal)
 for f in o.data.polygons:f.use_smooth=True
 o.shape_key_add(name="Base");key1=o.shape_key_add(name="Fase A")
 for i,(x,y,z) in enumerate(verts):key1.data[i].co.z=1.0+height(x,y,.42)
 key2=o.shape_key_add(name="Fase B")
 for i,(x,y,z) in enumerate(verts): key2.data[i].co.z=1.0+height(x,y,.84)
 for f in K:
  t=(f-1)/(K[-1]-1);key1.value=max(0,math.sin(t*math.pi));key1.keyframe_insert("value",frame=f);key2.value=ease(t);key2.keyframe_insert("value",frame=f)
 wire=o.modifiers.new("Malla elevada","WIREFRAME");wire.thickness=.022
 o.data.materials.append(gold);wire.material_offset=1;wire.use_replace=False
 cube((0,0,-.24),(5.4,4.9,.4),floor,.12);return (8.1,(0,0,1.0))
def waveform(sc,v,m,K):
 _,teal,gold,floor=m;cube((0,0,-.18),(5.6,4.6,.31),floor,.13)
 for i in range(9):
  for j in range(6):
   x=(i-4)*.56;y=(j-2.5)*.66;o=cube((x,y,.75),(.34,.44,1.),teal if (i+j)%3 else gold,.07)
   phase=i*.57+j*.26+v*.2
   def h(t,phase=phase):return .28+1.38*(.5+.5*math.sin(phase+t*math.tau))**1.4
   key(o,"scale",K,lambda t,h=h:(1,1,h(t)));key(o,"location",K,lambda t,h=h,x=x,y=y:(x,y,h(t)*.5))
 return (8.3,(0,0,.7))
def assembly(sc,v,m,K):
 _,teal,gold,floor=m;cube((0,0,-.22),(5.3,4.8,.34),floor,.14)
 for i in range(32):
  row=i//8;th=i*math.tau/8;rad=1.12+.12*row;start=Vector(((rad+1.0)*math.cos(th),(rad+1.0)*math.sin(th),.35+row*.74+.35));end=Vector((rad*math.cos(th+row*.27),rad*math.sin(th+row*.27),.31+row*.58));o=cube(start,(.48,.48,.48),teal if i%4 else gold,.095)
  key(o,"location",K,lambda t,start=start,end=end,i=i:tuple(start.lerp(end,ease(t*1.8-i*.012))))
  key(o,"rotation_euler",K,lambda t,i=i,th=th:(.7*(1-ease(t)),.3*(1-ease(t)),th+1.4*(1-ease(t))))
 return (8.0,(0,0,1.05))
def swarm(sc,v,m,K):
 _,teal,gold,floor=m
 # Shared meshes keep the 3D particle system cheap. Animated positions, not merely a camera.
 prototypes=[sphere((60,60,60),.045,teal,10),sphere((60,60,60),.075,gold,12)]
 for i in range(170):
  o=bpy.data.objects.new("partícula",prototypes[1 if i%11==0 else 0].data);sc.collection.objects.link(o)
  th=i*2.399963;u=i/169;z0=3.2*(u-.5)
  def pos(t,th=th,u=u,z0=z0):
   th2=th+t*math.tau*.48;rad=1.1+.72*math.sin(u*math.pi)+.21*math.sin(u*20+t*5);target=Vector((rad*math.cos(th2),rad*math.sin(th2),z0+1.45));ring=Vector((2.0*math.cos(th2),2.0*math.sin(th2),1.5+.25*math.sin(th+v*.5+t*4)));return tuple(target.lerp(ring,ease(t*.88)))
  key(o,"location",K,pos)
 for o in prototypes:bpy.data.objects.remove(o,do_unlink=True)
 return (8.0,(0,0,1.35))
BUILDERS=dict(city=city,mobility=mobility,energy=energy,mechanism=mechanism,origami=origami,cellular=cellular,contour=contour,waveform=waveform,assembly=assembly,swarm=swarm)
def create(family,v,width,fps,seconds,samples):
 bpy.ops.wm.read_factory_settings(use_empty=True);sc=bpy.context.scene;sc.render.engine="CYCLES";sc.cycles.samples=samples;sc.cycles.use_denoising=False;sc.cycles.max_bounces=3
 sc.render.resolution_x=width;sc.render.resolution_y=round(width*16/9/2)*2;sc.render.resolution_percentage=100;sc.render.fps=fps;sc.frame_start=1;sc.frame_end=max(5,round(seconds*fps));sc.render.image_settings.file_format="PNG";sc.render.image_settings.color_mode="RGB";sc.render.threads_mode="FIXED";sc.render.threads=8
 sc.view_settings.view_transform="AgX";sc.view_settings.look="AgX - Medium High Contrast";bg,c1,c2,fl=PALETTES[family];m=[mat("fondo",bg,.0,.65),mat("principal",c1,.28,.39,.10),mat("acento",c2,.38,.34,.18),mat("base",fl,.20,.55)]
 K=list(range(1,sc.frame_end+1,2));K=sorted(set(K+[sc.frame_end]));radius,target=BUILDERS[family](sc,v,m,K)
 # Background floor frames geometry and catches shadows, unless intentional floating sculpture.
 cube((0,0,-.76),(160,160,.22),m[0],0)
 lighting(sc,bg);camera(sc,v,K,radius,target);return sc
def still(sc,f,path):
 sc.frame_set(f);sc.render.filepath=str(path);bpy.ops.render.render(write_still=True)
def pixels(path):
 im=bpy.data.images.load(str(path),check_existing=False);v=np.array(im.pixels[:],dtype=np.float32).reshape(im.size[1],im.size[0],4)[:,:,:3];bpy.data.images.remove(im);return v
def audit():
 records=[];out=a.out/"test-frames";out.mkdir(exist_ok=True)
 for family in FAMILIES:
  for v in range(1,6):
   sc=create(family,v,126,10,1.2,3);p1=out/f"{family}-{v}-a.png";p2=out/f"{family}-{v}-b.png";still(sc,2,p1);still(sc,sc.frame_end-1,p2);x=pixels(p1);y=pixels(p2);d=float(np.mean(np.abs(x-y)))
   if d<.006:raise RuntimeError(f"Sin evidencia temporal {family}-{v} delta={d}")
   records.append({"id":f"{family}-{v}","delta_linear":round(d,5),"pass":True});print("QA",family,v,d,flush=True)
   (a.out/"qa-50.json").write_text(json.dumps({"presets":records,"scope":"Dos fotogramas reales de resolución 126px por preset; prueba visual técnica de cambio temporal, no calidad editorial"},indent=2))
 print("QA COMPLETO",len(records),flush=True)
def make(fam,v,folder):
 folder.mkdir(exist_ok=True,parents=True);sc=create(fam,v,a.width,a.fps,a.seconds,a.samples);sc.render.filepath=str(folder/"frame-");bpy.ops.render.render(animation=True)
 (folder/"meta.json").write_text(json.dumps({"id":f"{fam}-{v}","family":FAMILIES[fam][0],"treatment":FAMILIES[fam][1][v-1],"description":FAMILIES[fam][2],"asset_type":"3d_sequence","kind":"frames","source":str(folder),"glob":"frame-*.png","seconds":a.seconds,"source_fps":a.fps,"source_width":a.width,"label":"ILUSTRACIÓN 3D · NO DOCUMENTAL","credit":"Geometría y animación original NOVA","reason":"Movimiento 3D y composición adecuados para explicación conceptual","transition":"dissolve","reviewed":True},ensure_ascii=False,indent=2))
if a.audit:audit()
elif a.reel:
 for i,fam in enumerate(FAMILIES):make(fam,1+(i%5),a.out/fam);print("RENDER",fam,flush=True)
else:make(a.family,a.variant,a.out)
rows=[{"id":f"{f}-{v}","family":o[0],"treatment":o[1][v-1],"description":o[2],"engine":"Blender 3D","mode":"conceptual","camera_track":v} for f,o in FAMILIES.items() for v in range(1,6)]
(a.out/"catalogo-50-3d.json").write_text(json.dumps(rows,ensure_ascii=False,indent=2))
