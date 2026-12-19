#!/usr/bin/env python3
"""NOVA 150 / production adapter. Original catalog IDs are real render selectors.
No release, publish, or automatic editorial approval. The 3D generator runs only for
selected conceptual scenes. Photos must be reviewed by the existing director.
"""
from __future__ import annotations
import argparse, copy, hashlib, json, math, os, shutil, subprocess, sys, tempfile
from pathlib import Path
from functools import lru_cache
import numpy as np
from PIL import Image, ImageDraw, ImageFilter, ImageOps
HERE=Path(__file__).resolve().parent
# Standalone lab and repository (video/studio-pro/atlas-v2) layouts.
for p in [HERE.parent, HERE.parent/"center",HERE.parent/"director-next",HERE.parent.parent]:
    if p.exists():sys.path.insert(0,str(p))
import nova_center as nc
import director_dual as dd
import director_chatgpt as dc
import studio_pro as studio
import atlas2d_news as a2
W,H=studio.W,studio.H
THREED=("city","mobility","energy","mechanism","origami","cellular","contour","waveform","assembly","swarm")
PHOTO={"cine","comic","manga","collage","newspaper","duotone","noir","glitch","motionposter","parallax"}
IDS={f"{family}-{v}" for family in (*a2.FAMILY,*THREED) for v in range(1,6)}
assert len(IDS)==150
status="PENDIENTE DE APROBACIÓN EDITORIAL"
BASE_ANIM=nc.animated
BASE_COMP=nc.compatible

def split(preset):
    if preset not in IDS:raise ValueError("Tratamiento de catálogo desconocido")
    family,v=preset.rsplit("-",1);return family,int(v)

def compatible(s,m):
    if m not in IDS:return BASE_COMP(s,m)
    fam,_=split(m)
    if s.get("sensitive"):return False
    if fam=="parallax":
        return s["style"]=="parallax" and bool(s.get("asset",{}).get("foreground"))
    if fam in PHOTO:
        return s["style"] in studio.PHOTO and s["style"]!="parallax"
    # A conceptual animation must not replace real numbers, locations, or documentary evidence.
    return s["style"] in {"editorial","cronologia"} and s.get("allow_conceptual") is True

def configure():
    nc.configure()
    dd.EFFECTS.update({p:p for p in sorted(IDS)})
    dd.compatible=compatible
    dd.animated=animated

def plan_for(data,mode):
    configure()
    draft=copy.deepcopy(data)
    if mode=="auto":
        explicit={i:s.get("preset") for i,s in enumerate(draft.get("scenes",[])) if s.get("preset")}
        out=nc.plan_for(draft,"auto")
        for i,preset in explicit.items():
            s=out["scenes"][i]
            if not compatible(s,preset):raise ValueError(f"Escena {i+1}: tratamiento {preset} incompatible; no se sustituyó automáticamente")
            s.update(motion=preset,transition="cut" if i==0 else "dissolve",director_reason="Tratamiento de catálogo solicitado; compatibilidad validada.")
    else:
        for s in draft.get("scenes",[]):
            if s.get("preset"):
                if s.get("motion") and s["motion"]!=s["preset"]:raise ValueError("Preset y motion contradictorios")
                s["motion"]=s["preset"]
        out=nc.plan_for(draft,"chatgpt")
    for s in out["scenes"]:
        if s["motion"] in IDS:s["preset"]=s["motion"]
    out["nova_director"].update(catalog_presets=150,publication="blocked")
    return out

@lru_cache(maxsize=12)
def read_frame(path):
    with Image.open(path) as im:return im.convert("RGB")

def composite_3d(frames,p):
    x=max(0,min(1,p))*(len(frames)-1)
    i=int(x);a=read_frame(str(frames[i]))
    if i+1==len(frames):return a
    return Image.blend(a,read_frame(str(frames[i+1])),x-i)

def make_3d(preset,out,preview=False):
    fam,v=split(preset);fam="contour" if fam=="terrain3d" else fam
    dest=(out/preset).resolve()
    if not shutil.which("blender"):raise RuntimeError("Blender 4.x requerido para tratamiento 3D")
    dest.mkdir(exist_ok=False,parents=True)
    # Short native 3D animation, retimed by actual audio duration. No still-image substitute.
    cmd=["blender","-b","-t","4","--python-exit-code","1","-P",str(HERE/"atlas3d.py"),"--","--family",fam,"--variant",str(v),"--out",str(dest),"--width","270" if preview else "432","--fps","8" if preview else "12","--seconds","1.5" if preview else "2","--samples","5" if preview else "12"]
    logpath=dest/"blender.log"
    try:
        with logpath.open("w") as log:
            subprocess.run(cmd,stdout=log,stderr=subprocess.STDOUT,check=True,timeout=360)
        frames=sorted(dest.glob("frame-*.png"))
        if len(frames)<10:raise RuntimeError("Blender no produjo secuencia completa")
    except Exception:
        print(logpath.read_text(errors="replace")[-5000:],file=sys.stderr)
        raise
    return tuple(frames)

def overlay(im,s,label):
    # Keep the actual asset intact inside a safe viewport; readable headline and origin.
    im=ImageOps.fit(im.convert("RGB"),(W,H))
    bg=im.resize((W,H)).filter(ImageFilter.GaussianBlur(18))
    bg=Image.blend(bg,Image.new("RGB",(W,H),"#08151a"),.72)
    pic=ImageOps.contain(im,(W-22,692),Image.Resampling.LANCZOS)
    if pic.width<W-22:
        # Editorial art uses a full-height canvas; center without clipping. Background shares its palette.
        pass
    bg.paste(pic,((W-pic.width)//2,57))
    d=ImageDraw.Draw(bg);d.rectangle((0,0,W,57),fill="#101d24")
    studio.txt(d,(24,17),"NOVA NEWS",21,"#f4efe2");d.rectangle((24,45,74,49),fill="#d8f94b")
    d.rectangle((0,746,W,H),fill="#101d24")
    studio.title(d,s["title"],24,757,W-48,38,"#f4efe2",True,3)
    studio.txt(d,(24,913),label,12,"#d8f94b",False,W-48)
    return bg

def render_preset(s,t,photo,frames=()):
    fam,v=split(s["motion"]);p=max(0,min(1,t/s["duration"]))
    if fam in THREED:
        if len(frames)<2:raise ValueError("Secuencia 3D inexistente")
        return overlay(composite_3d(frames,p),s,"ILUSTRACIÓN 3D · NO DOCUMENTAL")
    if fam=="terrain3d":
        if len(frames)<2:raise ValueError("Relieve sin animación 3D")
        image=composite_3d(frames,p)
        # Same true Blender contour family, different editorial lens than the raw 3D preset.
        zoom=1.07+v*.025
        w,h=image.size;cw,ch=int(w/zoom),int(h/zoom)
        image=image.crop(((w-cw)//2,(h-ch)//2,(w+cw)//2,(h+ch)//2))
        return overlay(image,s,"RELIEVE CONCEPTUAL · GEOGRAFÍA FICTICIA")
    if "_atlas" not in s:
        s["_atlas"]=a2.Assets(s["title"],photo,s.get("_foreground"),frames)
    if fam=="terrain3d" and len(frames)<2:raise ValueError("Relieve sin animación 3D")
    im=a2.draw(s["_atlas"],fam,v-1,p,lab=False)
    label=("IMAGEN TRATADA · FUENTE Y LICENCIA EN CRÉDITOS" if fam in PHOTO else "GRÁFICA CONCEPTUAL · NO DOCUMENTAL")
    return overlay(im,s,label)

SEQUENCES={}
def animated(s,t,photo=None):
    m=s.get("motion")
    if m not in IDS:return BASE_ANIM(s,t,photo)
    return render_preset(s,t,photo,SEQUENCES.get(m,()))

def run(plan,base,out,models,preview=False):
    global SEQUENCES
    out.mkdir(parents=True,exist_ok=True);SEQUENCES={}
    selected={s["motion"] for s in plan["scenes"] if s.get("motion") in IDS}
    for preset in sorted(selected):
        fam,_=split(preset)
        if fam in THREED or fam=="terrain3d":
            SEQUENCES[preset]=make_3d(preset,out/"atlas3d",preview)
    dd.render_plan(plan,base,out,models,preview)
    report=json.loads((out/"qa.json").read_text())
    report.update(catalog_presets=150,catalog_rendered=sorted(selected),publication="blocked",state=status,
        conceptual_3d="Blender sequence, retimed to voice, frame blending" if SEQUENCES else None)
    if plan["nova_director"]["mode"]=="api":report["director"]="OpenAI API / dirección de movimiento"
    (out/"qa.json").write_text(json.dumps(report,ensure_ascii=False,indent=2))

def audit(fixtures,out):
    configure();out.mkdir(parents=True,exist_ok=True)
    # Synthetic art only for tests, not news. Real 3D fixture pairs were rendered separately in Blender.
    photo,fg=studio.artwork();photo=photo.convert("RGB")
    checks=[];hashes=set();sheet=Image.new("RGB",(6*135,5*240),"#101d24")
    for i,preset in enumerate(sorted(IDS)):
        fam,v=split(preset);style="parallax" if fam=="parallax" else "cine" if fam in PHOTO else "editorial"
        s={"style":style,"title":"Diseño de prueba","duration":2.0,"motion":preset,"allow_conceptual":True,
           "asset":{"foreground":"fixture"} if fam=="parallax" else {}, "_foreground":fg}
        assert compatible(s,preset) and not compatible({**s,"sensitive":True},preset)
        frames=()
        if fam in THREED or fam=="terrain3d":
            ff="contour" if fam=="terrain3d" else fam
            frames=tuple(fixtures.glob(f"{ff}-{v}-*.png"))
            if len(frames)!=2:raise ValueError(f"Faltan fotogramas {preset}")
            frames=tuple(sorted(frames))
        a=render_preset(s,.20,photo,frames);b=render_preset(s,1.61,photo,frames)
        delta=float(np.mean(np.abs(np.asarray(a,dtype=np.int16)-np.asarray(b,dtype=np.int16))))
        if delta<.12:raise AssertionError((preset,delta))
        h=hashlib.sha256(a.tobytes()).hexdigest()
        # terrain3d uses contour fixture family intentionally, but distinct camera/crop via 2D treatment.
        if h in hashes:raise AssertionError(("duplicate",preset))
        hashes.add(h);checks.append({"preset":preset,"delta":round(delta,4),"pass":True})
        if v==1:
            j=len([x for x in checks if x["preset"].endswith("-1")])-1
            sheet.paste(b.resize((135,240)),((j%6)*135,(j//6)*240))
    sheet.save(out/"30-familias.jpg",quality=93)
    (out/"qa-150.json").write_text(json.dumps({"passed":len(checks),"scope":"Production adapter; 2 frames per preset. 3D uses original Blender QA frame pairs; not 150 full renders or editorial approval.","rows":checks},indent=2))
    print("150 ADAPTER OK:",len(checks),"unique start frames")

def main():
    p=argparse.ArgumentParser()
    p.add_argument("--mode",choices=["auto","chatgpt","api"],default="auto")
    p.add_argument("--plan",type=Path);p.add_argument("--out",type=Path,required=True)
    p.add_argument("--models",type=Path);p.add_argument("--preview",action="store_true")
    p.add_argument("--plan-only",action="store_true");p.add_argument("--audit",type=Path)
    a=p.parse_args()
    if a.audit:audit(a.audit,a.out);return
    if not a.plan:p.error("Se requiere --plan")
    data=json.loads(a.plan.read_text())
    if a.mode=="api":
        from nova_api_director import direct
        configure();plan=direct(data)
    else:plan=plan_for(data,a.mode)
    a.out.mkdir(parents=True,exist_ok=True)
    if a.plan_only:(a.out/"plan.json").write_text(json.dumps(plan,ensure_ascii=False,indent=2));return
    if not a.models:p.error("Se requiere --models")
    run(plan,a.plan.parent,a.out,a.models,a.preview)
if __name__=="__main__":main()
