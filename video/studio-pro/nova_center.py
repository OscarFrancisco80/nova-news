#!/usr/bin/env python3
"""NOVA Studio Center — one generic, manual, review-only render entrypoint.
No API, upload, release, approval or publication. Existing plans, sources and rights required.
"""
import argparse, math, json, sys, wave, copy, subprocess
from pathlib import Path
from functools import lru_cache
import numpy as np
from PIL import Image,ImageDraw,ImageFont
HERE=Path(__file__).resolve().parent
if (HERE.parent/"director-next").exists():sys.path[:0]=[str(HERE.parent/"director-next"),str(HERE.parent)]
import director_dual as dd
import director_chatgpt as dc
import studio_pro as studio
W,H=720,1280
FONTS=Path("/usr/share/fonts/truetype/dejavu")
@lru_cache(maxsize=32)
def font(size,bold=True):return ImageFont.truetype(str(FONTS/("DejaVuSans-Bold.ttf" if bold else "DejaVuSans.ttf")),size)
def smooth(t):return dd.smooth(t)
def icon(d,which,x,y,r,col):
 if which=="chat":
  d.rounded_rectangle((x-r,y-r*.7,x+r,y+r*.65),radius=int(r*.3),outline=col,width=4);d.line((x-r*.45,y+r*.64,x-r*.68,y+r*.96,x+r*.05,y+r*.65),fill=col,width=4)
  for j in [-1,0,1]:d.ellipse((x+j*r*.4-3,y-3,x+j*r*.4+3,y+3),fill=col)
 elif which=="pin":
  d.ellipse((x-r*.62,y-r,x+r*.62,y+r*.26),outline=col,width=4);d.line((x-r*.5,y,x,y+r,x+r*.5,y),fill=col,width=4);d.ellipse((x-r*.16,y-r*.50,x+r*.16,y-r*.18),fill=col)
 elif which=="heart":
  d.line([(x,y+r*.8),(x-r*.88,y-r*.16),(x-r*.60,y-r*.67),(x-r*.18,y-r*.72),(x,y-r*.35),(x+r*.18,y-r*.72),(x+r*.60,y-r*.67),(x+r*.88,y-r*.16),(x,y+r*.8)],fill=col,width=4,joint="curve")
 elif which=="wave":
  for h in [-.40,.1,.60]:d.line([(x-r+2*r*j/50,y+h*r+math.sin(j/50*math.tau)*r*.20) for j in range(51)],fill=col,width=4)
 elif which=="heritage":
  d.polygon([(x-r,y-r*.2),(x,y-r),(x+r,y-r*.2)],outline=col,width=4);d.line((x-r,y+r*.72,x+r,y+r*.72),fill=col,width=4)
  for k in [-.55,0,.55]:d.line((x+k*r,y-r*.05,x+k*r,y+r*.58),fill=col,width=5)
 else:
  d.arc((x-r,y-r,x+r,y+r),0,360,fill=col,width=4);d.arc((x-r*.50,y-r*.50,x+r*.50,y+r*.50),0,360,fill=col,width=3)
def animated_avatar(p,t,amplitude,labels=()):
 # Original fictional presenter. Mouth responds to measured audio envelope, not phoneme lip-sync.
 bg=Image.new("RGB",(W,H),(11,36,43));d=ImageDraw.Draw(bg)
 for j in range(16):
  y=80+j*76;d.line((0,y,W,y-145),fill=(13+j%2*4,43+j%3*3,51+j%3*4),width=1)
 for i,(typ,word) in enumerate(zip(("pin","chat","heart"),labels[:3])):
  e=smooth((p-.10-i*.18)/.18); y=180+i*135
  if e>0:
   xx=int(490+250*(1-e));d.rounded_rectangle((xx-53,y-48,xx+53,y+57),radius=24,fill=(26,68,72),outline="#7CB3AC",width=2);icon(d,typ,xx,y+4,25,"#d8f94b");d.text((xx-55,y+64),word,font=font(17),fill="#f5ebd9")
 # Moving original vector rig: separate torso/head, articulated right arm, blink and mouth.
 dx=round(12*math.sin(t*1.3)); dy=round(7*math.sin(t*2.1))
 cx=269+dx;cy=390+dy
 skin="#DCA278";shadow="#A96E56";hair="#18292A";jacket="#D8A94F";shirt="#F3E1BC";ink="#112F33"
 # torso and jacket
 d.ellipse((cx-173,cy+195,cx+173,cy+580),fill=jacket)
 d.polygon([(cx-172,cy+315),(cx-126,cy+235),(cx-40,cy+205),(cx+42,cy+205),(cx+136,cy+252),(cx+170,cy+315),(cx+170,cy+660),(cx-172,cy+660)],fill=jacket)
 d.polygon([(cx-47,cy+212),(cx+47,cy+212),(cx+65,cy+384),(cx,cy+458),(cx-63,cy+380)],fill=shirt)
 d.line((cx-41,cy+276,cx-92,cy+333,cx-44,cy+490),fill="#AA7D2D",width=5);d.line((cx+40,cy+276,cx+91,cy+323,cx+45,cy+490),fill="#AA7D2D",width=5)
 # Gesturing forearm follows a smooth joint rotation. 
 shoulder=(cx+131,cy+294); angle=-.45+.55*math.sin(t*1.8);elbow=(shoulder[0]+88,shoulder[1]+60);hand=(elbow[0]+83*math.cos(angle),elbow[1]-95*math.sin(angle)-85)
 d.line([shoulder,elbow,hand],fill="#9B732F",width=77,joint="curve");d.line([shoulder,elbow,hand],fill=jacket,width=65,joint="curve")
 hx,hy=hand;d.ellipse((hx-24,hy-28,hx+27,hy+27),fill=skin,outline=shadow,width=2)
 d.rounded_rectangle((hx+13,hy-51,hx+28,hy+3),radius=7,fill=skin)
 # left arm
 d.line([(cx-130,cy+298),(cx-161,cy+440),(cx-117,cy+520)],fill="#AA7D2D",width=73,joint="curve")
 d.line([(cx-130,cy+298),(cx-161,cy+440),(cx-117,cy+520)],fill=jacket,width=63,joint="curve")
 d.ellipse((cx-142,cy+495,cx-91,cy+548),fill=skin)
 # head, neck, hair and facial features
 d.rounded_rectangle((cx-49,cy+151,cx+49,cy+244),radius=30,fill=skin)
 d.ellipse((cx-134,cy-113,cx+134,cy+185),fill=hair)
 d.ellipse((cx-130,cy+29,cx-89,cy+95),fill=shadow);d.ellipse((cx+89,cy+29,cx+130,cy+95),fill=shadow)
 d.ellipse((cx-111,cy-97,cx+110,cy+174),fill=skin)
 d.polygon([(cx-112,cy-36),(cx-116,cy-80),(cx-57,cy-122),(cx+45,cy-129),(cx+102,cy-103),(cx+116,cy-35),(cx+79,cy-61),(cx+31,cy-75),(cx-30,cy-42),(cx-86,cy-18)],fill=hair)
 d.arc((cx-72,cy-9,cx-13,cy+27),195,340,fill=ink,width=5);d.arc((cx+13,cy-9,cx+72,cy+27),195,340,fill=ink,width=5)
 blink=abs((t%3.7)-2.9)<.10
 for xx in [cx-46,cx+46]:
  if blink:d.line((xx-18,cy+25,xx+18,cy+25),fill=ink,width=5)
  else:
   d.ellipse((xx-18,cy+13,xx+18,cy+39),fill=shirt);d.ellipse((xx-6,cy+14,xx+7,cy+37),fill=ink)
 d.line((cx+2,cy+35,cx-5,cy+65,cx+12,cy+68),fill=shadow,width=5)
 mouth=3+int(21*amplitude);d.ellipse((cx-25,cy+99,cx+25,cy+99+mouth),fill="#793D39");d.arc((cx-28,cy+92,cx+29,cy+123+mouth//2),5,175,fill="#A96E56",width=3)
 return bg

@lru_cache(maxsize=8)
def audio(path):
 with wave.open(str(path),"rb") as f:return f.getframerate(),np.frombuffer(f.readframes(f.getnframes()),dtype="<i2").astype(np.float32)/32768
base_animated=dd.animated
base_compatible=dd.compatible
def compatible(s,m):
 if m=="presenter":return s.get("style")=="editorial" and s.get("allow_presenter") is True and not s.get("sensitive")
 return base_compatible(s,m)
def animated(s,t,photo=None):
 if s.get("motion")!="presenter":return base_animated(s,t,photo)
 sr,arr=audio(s["_wav"]);n=int(t*sr);a=arr[max(0,n-500):n+500];amp=min(1,float(np.sqrt(np.mean(a*a)))*5) if len(a) else 0
 im=animated_avatar(t/s["duration"],t,amp,s.get("presenter_labels",[])).resize((studio.W,studio.H),Image.Resampling.LANCZOS)
 d=ImageDraw.Draw(im);studio.brand(d);d.rectangle((0,810,studio.W,studio.H),fill="#0b242b")
 studio.title(d,s["title"],28,824,470,30,"#f3eee1",False,2);studio.txt(d,(28,908),"PERSONAJE FICTICIO · ANIMACIÓN",14,studio.GREEN)
 return im
def configure():
 dd.EFFECTS["presenter"]="Personaje original articulado"
 dd.compatible=compatible
 dd.animated=animated
 dd.STYLE_RULES["editorial"]=["presenter","type_reveal","data_trace"]
def plan_for(data,mode):
 for s in data.get("scenes",[]):
  labels=s.get("presenter_labels",[])
  if not isinstance(labels,list) or len(labels)>3 or not all(isinstance(l,str) and 0<len(l)<=14 for l in labels):raise ValueError("Rótulos de personaje: máximo tres etiquetas de hasta 14 caracteres")
 return dd.choose(data,mode)
def self_test():
 configure();p=dc.pilot();p["scenes"][0].pop("asset",None);p["scenes"][0].update(style="editorial",allow_presenter=True)
 auto=plan_for(p,"auto");assert auto["scenes"][0]["motion"]=="presenter"
 for s in auto["scenes"]:s["director_reason"]="Elección editorial de prueba"
 assisted=plan_for(auto,"chatgpt");assert assisted["scenes"][0]["motion"]=="presenter"
 a=animated_avatar(.1,.2,.1,("Contexto",));b=animated_avatar(.72,1.8,.7,("Contexto",))
 delta=float(np.mean(np.abs(np.asarray(a,dtype=np.int16)-np.asarray(b,dtype=np.int16))))
 assert delta>1
 p["scenes"][0]["sensitive"]=True;assert plan_for(p,"auto")["scenes"][0]["motion"]!="presenter"
 print("CENTER OK: dos modos; personaje articulado; bloqueo de temas sensibles; delta",round(delta,2))
def main():
 p=argparse.ArgumentParser();p.add_argument("--self-test",action="store_true");p.add_argument("--mode",choices=["auto","chatgpt"]);p.add_argument("--plan",type=Path);p.add_argument("--out",type=Path);p.add_argument("--models",type=Path);p.add_argument("--plan-only",action="store_true");p.add_argument("--preview",action="store_true");a=p.parse_args()
 if a.self_test:self_test();return
 configure()
 if not(a.plan and a.mode and a.out):p.error("plan, mode y out requeridos")
 plan=plan_for(json.loads(a.plan.read_text(encoding="utf8")),a.mode);a.out.mkdir(parents=True,exist_ok=True)
 if a.plan_only:(a.out/"plan.json").write_text(json.dumps(plan,ensure_ascii=False,indent=2));print("Plan válido.");return
 if not a.models:p.error("models requerido")
 dd.render_plan(plan,a.plan.parent,a.out,a.models,a.preview)
 # Existing render uses 540x960 composited frames (1080x1920 upscale only in full mode).
 # No publication or changes to the production repository.
 report=json.loads((a.out/"qa.json").read_text());report["publication"]="blocked";report["presenter_sync"]="amplitud de voz, no alineación fonética";report["state"]="PENDIENTE DE APROBACIÓN EDITORIAL";(a.out/"qa.json").write_text(json.dumps(report,ensure_ascii=False,indent=2))
if __name__=="__main__":main()
