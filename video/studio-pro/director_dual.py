#!/usr/bin/env python3
"""NOVA Motion Director · dos modalidades aisladas; nunca publica.
Commit únicamente en rama de laboratorio. Render de producción usa el puente editorial
existente y solo materiales revisados. El muestrario es conceptual (no noticia).
"""
from __future__ import annotations
import argparse, copy, hashlib, json, math, os, random, subprocess, sys
from pathlib import Path
import numpy as np
from PIL import Image, ImageDraw, ImageFont, ImageOps, ImageEnhance, ImageFilter
HERE=Path(__file__).resolve().parent
if (HERE.parent/"director_chatgpt.py").exists(): sys.path.insert(0,str(HERE.parent))
import director_chatgpt as dc
import studio_pro as studio

W,H=studio.W,studio.H
CREAM="#f4eee1"; INK="#10252c"; ACCENT="#d6f64a"; COPPER="#c76c46"
EFFECTS={
 "dolly":"Travelling de fotografía",
 "film_gate":"Ventanilla de cine",
 "panel_cascade":"Viñetas secuenciales",
 "paper_cut":"Recortes con sombras y giro",
 "iris_focus":"Máscara de foco radial",
 "ribbon_reveal":"Barrido de bandas",
 "light_sweep":"Luz volumétrica simulada",
 "tile_assembly":"Mosaico en ensamblaje",
 "split_reveal":"Composición partida",
 "perspective_flip":"Giro perspectivo",
 "type_reveal":"Tipografía por líneas",
 "data_trace":"Trazado de contexto",
 "parallax_depth":"Profundidad con alfa revisado",
 "ink_print":"Impresión de tinta"
}
TRANSITIONS={"cut","dissolve","diagonal","iris","slide","film_gate"}
PHOTO_EFFECTS=set(EFFECTS)-{"type_reveal","data_trace"}
STYLE_RULES={
 "cine":["dolly","light_sweep","film_gate","iris_focus"],
 "comic":["panel_cascade","ink_print","tile_assembly"],
 "collage":["paper_cut","perspective_flip","split_reveal","ribbon_reveal"],
 "parallax":["parallax_depth","iris_focus","dolly"],
 "editorial":["type_reveal","data_trace"],
 "datos":["data_trace","type_reveal"],
 "mapa":["data_trace","type_reveal"],
 "cronologia":["type_reveal","data_trace"]
}
GENTLE={"dolly","light_sweep","film_gate","data_trace","type_reveal","parallax_depth"}
def smooth(t): t=max(0.,min(1.,float(t)));return t*t*(3-2*t)
def clamp(t):return max(0.,min(1.,float(t)))
def cover(pic,wh=(W,H),z=1.,focus=(.5,.5)):return studio.cover(pic,wh,z,focus).convert("RGBA")
def put(im,layer,x,y):im.alpha_composite(layer.convert("RGBA"),(int(x),int(y)))
def font(sz,serif=False):return studio.font(int(sz),serif)
def text(d,xy,s,sz,c,maxw=480,serif=False):studio.txt(d,xy,str(s),sz,c,serif,maxw)
def shade(pic,alpha=195,start=.2):
    layer=Image.new("RGBA",pic.size,(7,16,21,0))
    ramp=np.clip((np.linspace(0,1,pic.height)-start)/(1-start)*alpha,0,255).astype("uint8")
    layer.putalpha(Image.fromarray(np.repeat(ramp[:,None],pic.width,axis=1)))
    pic.alpha_composite(layer)
def mat(im,photo,xy,wh,zoom=1.,focus=(.5,.5),angle=0,margin=6):
    p=Image.new("RGBA",(wh[0]+2*margin,wh[1]+2*margin),CREAM)
    p.paste(cover(photo,wh,zoom,focus),(margin,margin))
    if angle:p=p.rotate(angle,expand=True,resample=Image.Resampling.BICUBIC)
    sh=Image.new("RGBA",p.size,(0,0,0,0));sh.putalpha(p.getchannel("A").point(lambda v:v//3))
    put(im,sh.filter(ImageFilter.GaussianBlur(10)),xy[0]+5,xy[1]+12)
    put(im,p,*xy)
def lines_for(title,maxw,sz=57,serif=True):
    while sz>=25:
        fs=font(sz,serif); lines=[]; cur=""
        for w in title.split():
            cand=(cur+" "+w).strip()
            if cur and fs.getlength(cand)>maxw:lines.append(cur);cur=w
            else:cur=cand
        if cur:lines.append(cur)
        if len(lines)<=3 and all(fs.getlength(x)<=maxw for x in lines):return fs,lines,sz
        sz-=1
    raise ValueError("No cabe el titular")
def header_footer(im,s,mode,p):
    d=ImageDraw.Draw(im); d.rectangle((0,0,W,84),fill=INK)
    text(d,(25,23),"NOVA NEWS",20,CREAM);d.rectangle((25,58,82,62),fill=ACCENT)
    d.rectangle((0,688,W,H),fill=INK)
    fs,lines,sz=lines_for(s["title"],486,57,s.get("style")!="comic")
    for i,line in enumerate(lines):
        q=smooth(p*5-i*.28)
        # Motion of individual lines without cropping credits or headline at settled frame.
        rgba=Image.new("RGBA",(W,sz+14));rd=ImageDraw.Draw(rgba)
        rd.text((25,1),line,font=fs,fill=CREAM)
        rgba.putalpha(rgba.getchannel("A").point(lambda a:round(a*q)))
        put(im,rgba,int(25*(1-q)),703+i*int(sz*1.05))
    text(d,(25,898),s.get("label","GRÁFICA EDITORIAL"),12,CREAM,maxw=490)
    d.line((25,924,515,924),fill="#48615e",width=1)
    if s.get("demo"):text(d,(25,934),"MUESTRA CONCEPTUAL · NO PUBLICAR",12,ACCENT,maxw=490)
    return im
def visual_photo(s,t,photo,kind):
    p=clamp(t/s["duration"]);q=smooth(p);vw,vh=W,604
    im=Image.new("RGBA",(vw,vh),INK)
    full=cover(photo,(vw,vh),1.04+.12*q,(.47+.08*q,.5))
    if kind=="dolly":
        im=cover(photo,(vw,vh),1.08+.2*q,(.34+.26*q,.43))
    elif kind=="film_gate":
        im=Image.new("RGBA",(vw,vh),"#171a1d")
        for x in range(8,vw,32):
            ImageDraw.Draw(im).rounded_rectangle((x,12,x+17,28),radius=2,fill="#b5ae9d")
            ImageDraw.Draw(im).rounded_rectangle((x,vh-28,x+17,vh-12),radius=2,fill="#b5ae9d")
        put(im,cover(photo,(vw-36,vh-86),1.12+.15*q,(.34+.24*q,.47)),18,43)
    elif kind=="panel_cascade":
        im=Image.new("RGBA",(vw,vh),"#e7ba73");d=ImageDraw.Draw(im)
        for y in range(5,vh,12):
            for x in range(5,vw,12):d.ellipse((x,y,x+3,y+3),fill="#9c7853")
        for i,(x,y,w,h) in enumerate([(17,16,506,288),(17,319,242,268),(277,319,246,268)]):
            a=smooth(p*4-i*.55);shift=int((1-a)*(vw if i%2 else -vw))
            mat(im,photo,(x+shift,y),(w-12,h-12),1.05+.18*q,(.25+i*.24,.48),0,6)
    elif kind=="paper_cut":
        im=Image.new("RGBA",(vw,vh),"#e4d9c2"); d=ImageDraw.Draw(im)
        d.polygon([(0,75),(vw,5),(vw,445),(0,551)],fill="#44676a")
        for i,(x,y,w,h,ang) in enumerate([(30,38,426,331,-8),(248,305,239,233,10),(17,329,243,218,-5)]):
            k=smooth(p*3-i*.38);mat(im,photo,(x+(1-k)*(-300 if i%2==0 else 390),y+(1-k)*130),(w,h),1.1+.1*q,(.25+i*.25,.5),ang*(1.8-.8*k))
    elif kind=="iris_focus":
        im=full.filter(ImageFilter.GaussianBlur(15)); shade(im,120,0.)
        r=38+int(360*smooth(p*1.4));cx=270+int(35*math.sin(p*2));cy=vh//2
        mask=Image.new("L",im.size);md=ImageDraw.Draw(mask);md.ellipse((cx-r,cy-r,cx+r,cy+r),fill=255)
        im.paste(full,(0,0),mask);d=ImageDraw.Draw(im);d.ellipse((cx-r,cy-r,cx+r,cy+r),outline=CREAM,width=3)
    elif kind=="ribbon_reveal":
        im=Image.new("RGBA",(vw,vh),INK)
        for i in range(6):
            y=i*(vh//6); h=vh//6+1;k=smooth(p*4-i*.29);dx=int((1-k)*vw)*(1 if i%2 else -1)
            strip=full.crop((0,y,vw,y+h));put(im,strip,dx,y)
            if abs(dx)>1:ImageDraw.Draw(im).rectangle((max(0,dx-5),y,max(0,dx-1),y+h),fill=ACCENT)
    elif kind=="light_sweep":
        im=full.copy(); yy,xx=np.mgrid[:vh,:vw]
        center=-250+1100*q
        glow=np.exp(-((xx+yy*.45-center)/150)**2)
        arr=np.asarray(im.convert("RGB")).astype(float)*(0.81+0.28*glow[:,:,None])
        im=Image.fromarray(np.uint8(np.clip(arr,0,255))).convert("RGBA")
    elif kind=="tile_assembly":
        im=Image.new("RGBA",(vw,vh),"#20373d")
        for row in range(3):
            for col in range(3):
                x=col*180;y=row*(vh//3);h=vh//3+1; idx=row*3+col;k=smooth(p*3.6-idx*.15)
                tile=full.crop((x,y,x+180,y+h)); tile=tile.resize((max(1,int(174*(.45+.55*k))),max(1,int((h-5)*(.45+.55*k)))),Image.Resampling.LANCZOS)
                put(im,tile,x+3+(180-tile.width)/2+(1-k)*(-140 if row%2 else 140),y+(h-tile.height)/2)
    elif kind=="split_reveal":
        im=full.copy(); left=cover(photo,(vw,vh),1.35+.13*q,(.2,.52));right=cover(photo,(vw,vh),1.05+.08*q,(.75,.48))
        boundary=int(90+360*q);mask=Image.new("L",im.size);md=ImageDraw.Draw(mask);md.polygon([(0,0),(boundary,0),(min(vw,boundary+95),vh),(0,vh)],fill=255)
        im.paste(right,(0,0));im.paste(left,(0,0),mask);ImageDraw.Draw(im).line((boundary,0,min(vw,boundary+95),vh),fill=CREAM,width=5)
    elif kind=="perspective_flip":
        im=full.filter(ImageFilter.GaussianBlur(23));shade(im,150,.02)
        k=smooth(p*1.7);side=int(210*(1-k));tilt=int(100*(1-k))
        card=cover(photo,(vw-44,vh-84),1.04+.08*q)
        # Transform image to a moving quadrilateral using a projective homography.
        src=[(0,0),(card.width,0),(card.width,card.height),(0,card.height)]
        dst=[(22+side,40+tilt),(vw-22,40),(vw-22,vh-44),(22+side,vh-44-tilt)]
        A=[];B=[]
        for (x,y),(u,v) in zip(dst,src):
            A.extend([[x,y,1,0,0,0,-u*x,-u*y],[0,0,0,x,y,1,-v*x,-v*y]]);B.extend([u,v])
        coeff=np.linalg.solve(np.array(A,dtype=float),np.array(B,dtype=float))
        layer=card.transform((vw,vh),Image.Transform.PERSPECTIVE,coeff,Image.Resampling.BICUBIC)
        put(im,layer,0,0);ImageDraw.Draw(im).line(dst+[dst[0]],fill=CREAM,width=3)
    elif kind=="parallax_depth":
        if "_foreground" not in s:raise ValueError("Parallax sin recorte alfa revisado")
        im=cover(photo,(vw,vh),1.15+.1*q,(.48+.08*q,.52))
        fg=cover(s["_foreground"],(vw,vh),1.08+.05*q,(.54-.09*q,.52));put(im,fg,0,0)
    elif kind=="ink_print":
        gray=ImageOps.autocontrast(ImageOps.grayscale(full)); ink=ImageOps.colorize(ImageOps.posterize(gray.convert("RGB"),3).convert("L"),"#18222b","#efc98c").convert("RGBA")
        im=ink;d=ImageDraw.Draw(im);center=int(-40+vw*smooth(p*1.6))
        for y in range(0,vh,8):
            for x in range(0,vw,8):
                if x>center and gray.getpixel((x,y))<150:d.ellipse((x,y,x+2,y+2),fill="#18222b")
        d.line((center,0,center,vh),fill=COPPER,width=3)
    else: raise ValueError(kind)
    canvas=Image.new("RGBA",(W,H),INK);put(canvas,im,0,84)
    if kind=="ink_print" and not s.get("demo"):
        s={**s,"label":"TRATAMIENTO GRÁFICO · "+s.get("label","FUENTE EN CRÉDITOS")}
    return header_footer(canvas,s,kind,p).convert("RGB")

BASE=dc.directed_frame
def graphic(s,t,photo,kind):
    p=clamp(t/s["duration"])
    if s["style"] in {"mapa","cronologia"}:
        # No hardcoded geography, dates or source names. Only editorially supplied labels.
        im=Image.new("RGBA",(W,H),INK);d=ImageDraw.Draw(im)
        studio.brand(d);studio.title(d,s["title"],28,105,480,53,CREAM,True,3)
        if s["style"]=="mapa":
            items=s["sites"];text(d,(28,285),"UBICACIONES MENCIONADAS",20,ACCENT)
            d.line((62,355,62,355+int((len(items)-1)*132*smooth(p*1.5))),fill="#809c92",width=4)
            for i,item in enumerate(items):
                q=smooth(p*4-i*.45);y=355+i*132
                if q<=0:continue
                radius=max(1,int(10*q));d.ellipse((62-radius,y-radius,62+radius,y+radius),fill=ACCENT)
                studio.title(d,item,94,y-18,406,28,CREAM,False,2)
            text(d,(28,805),"LISTADO ESQUEMÁTICO · NO ES UN MAPA A ESCALA",12,CREAM)
        else:
            # A contextual chapter break: no invented chronology if no dated milestones.
            for i in range(8):
                y=370+i*35;end=28+int(480*smooth(p*1.9-i*.05))
                d.line((28,y,end,y),fill="#527a79",width=2)
            text(d,(28,690),"CONTEXTO",31,ACCENT)
        studio.foot(d,{"label":"FUENTES IDENTIFICADAS EN LA NOTA"},True)
    else:
        im=BASE(s,t,photo).convert("RGBA");d=ImageDraw.Draw(im)
    if kind=="data_trace":
        d.rectangle((12,97,16,97+int(680*smooth(p))),fill="#a9c9bc")
        d.ellipse((8,90+int(680*smooth(p)),20,102+int(680*smooth(p))),fill=ACCENT)
    elif kind=="type_reveal":
        k=smooth(p*3);d.rectangle((28,82,28+int(483*k),86),fill=ACCENT)
    return im.convert("RGB")
def animated(s,t,photo=None):
    k=s.get("motion","type_reveal")
    if k in PHOTO_EFFECTS:
        return visual_photo(s,t,photo,k)
    return graphic(s,t,photo,k)
def transition(previous,current,kind,p):
    # p=0 shows previous, p=1 shows current; transitions only at shot boundaries.
    p=smooth(p); previous=previous.convert("RGB");current=current.convert("RGB")
    if kind=="cut":return current
    if kind=="dissolve":return Image.blend(previous,current,p)
    if kind=="slide":
        out=previous.copy();x=int(W*(1-p));out.paste(current,(x,0));return out
    mask=Image.new("L",(W,H));d=ImageDraw.Draw(mask)
    if kind=="diagonal":
        y=-W+int((W+H)*p);d.polygon([(0,0),(W,0),(W,max(0,y)),(0,max(0,y+W))],fill=255)
    elif kind=="iris":
        r=int(math.hypot(W,H)*.53*p);d.ellipse((W/2-r,H/2-r,W/2+r,H/2+r),fill=255)
    elif kind=="film_gate":
        h=int(H*p/2);d.rectangle((0,H//2-h,W,H//2+h),fill=255)
    else:raise ValueError(kind)
    return Image.composite(current,previous,mask)
def compatible(s,m):
    if m not in EFFECTS:return False
    if m=="parallax_depth":return s["style"]=="parallax" and bool(s.get("asset",{}).get("foreground"))
    if m in PHOTO_EFFECTS:return s["style"] in studio.PHOTO
    return s["style"] not in studio.PHOTO
def choose(plan,mode):
    dc.validate(plan)
    plan=copy.deepcopy(plan)
    seen=set()
    for i,s in enumerate(plan["scenes"]):
        if mode=="auto":
            options=[m for m in STYLE_RULES[s["style"]] if compatible(s,m)]
            # A sober selection from reviewed inputs: never reinterpret source facts.
            motion=next((m for m in options if m not in seen),options[0])
            if s.get("sensitive"): motion=next((m for m in options if m in GENTLE),"dolly" if s["style"] in studio.PHOTO else "data_trace")
            s.update(motion=motion,transition="cut" if i==0 or s.get("sensitive") else ("dissolve" if motion in GENTLE else "diagonal"),
                     director_reason="Regla local por estilo y pertinencia; se conserva la narración y evidencia.")
        elif mode=="chatgpt":
            if not compatible(s,s.get("motion")) or s.get("transition") not in TRANSITIONS or not s.get("director_reason"):
                raise ValueError(f"Escena {i+1}: el plan asistido exige motion, transition y director_reason válidos")
            if s.get("sensitive") and (s["motion"] not in GENTLE or s["transition"] not in {"cut","dissolve"}):
                raise ValueError("Tratamiento no sobrio para material sensible")
        else:raise ValueError("Modo desconocido")
        seen.add(s["motion"])
    plan["nova_director"]={"mode":mode,"api_used":False,"plan_origin":"reglas locales" if mode=="auto" else "plan asistido remitido por operador","publication":"blocked","effects":len(EFFECTS)}
    return plan
def render_plan(plan,base,out,models,preview):
    # Wrap the preexisting renderer: transition preserves preceding frame and all original scene timings.
    # No change to main, release, publication, workflow or source files.
    prior={"scene":None,"last":None,"incoming":None}
    def frame(s,t,photo=None):
        cur=animated(s,t,photo)
        if s is not prior["scene"]:
            prior["incoming"]=prior["last"];prior["scene"]=s
        incoming=prior["incoming"];kind=s.get("transition","cut")
        if incoming is not None and t<.33 and kind!="cut":
            cur=transition(incoming,cur,kind,min(1,t/.33))
        prior["last"]=cur
        return cur
    old=dc.directed_frame
    dc.directed_frame=frame
    try:dc.produce(plan,base,out,models,preview)
    finally:dc.directed_frame=old;studio.frame=dc.original_frame
    report=json.loads((out/"qa.json").read_text())
    report.update(plan["nova_director"]);report["director"]="NOVA autónomo / reglas locales" if plan["nova_director"]["mode"]=="auto" else "ChatGPT / plan estructurado asistido";report["motion_sequence"]=[{"motion":s["motion"],"transition":s["transition"]} for s in plan["scenes"]]
    (out/"qa.json").write_text(json.dumps(report,ensure_ascii=False,indent=2),encoding="utf8")

def demo_scenes(assets, seconds=1.8):
    p=Image.open(assets/"cine.png").convert("RGB"); c=Image.open(assets/"comic.png").convert("RGB")
    result=[]
    for i,k in enumerate(EFFECTS):
        if k=="parallax_depth":continue # true alpha required; not fake in demo
        style="editorial" if k in {"type_reveal","data_trace"} else "comic" if k=="panel_cascade" else "cine"
        result.append({"style":style,"title":EFFECTS[k],"motion":k,"transition":list(sorted(TRANSITIONS))[i%len(TRANSITIONS)],"duration":seconds,"demo":True,"label":"ILUSTRACIÓN ORIGINAL · MUESTRA","_photo":c if style=="comic" else p})
    return result
def tests(assets,out):
    p=dc.pilot()
    auto=choose(p,"auto")
    assert auto["nova_director"]["mode"]=="auto" and auto["scenes"][0]["motion"] in EFFECTS
    assisted=copy.deepcopy(p)
    for s,m,tr in zip(assisted["scenes"],["light_sweep","type_reveal","data_trace","paper_cut"],["cut","dissolve","diagonal","slide"]):
        s.update(motion=m,transition=tr,director_reason="Prueba de selección explícita")
    plan=choose(assisted,"chatgpt")
    assert plan["scenes"][0]["motion"]=="light_sweep"
    for broken in [p,{**assisted,"state":"approved"}]:
        try:choose(broken,"chatgpt")
        except ValueError:pass
        else:raise AssertionError("Plan incorrecto aceptado")
    broken=copy.deepcopy(assisted);broken["scenes"][0]["motion"]="parallax_depth"
    try:choose(broken,"chatgpt")
    except ValueError: pass
    else:raise AssertionError("Parallax sin recorte")
    scenes=demo_scenes(assets);rows=[];thumbs=[]
    # Genuine alpha mask for QA of the parallax requirement: a synthetic cutout, not a real news asset.
    p=Image.open(assets/"cine.png").convert("RGBA");fg=Image.new("RGBA",p.size);d=ImageDraw.Draw(fg);d.polygon([(0,p.height),(0,int(p.height*.72)),(int(p.width*.52),int(p.height*.5)),(p.width,int(p.height*.68)),(p.width,p.height)],fill="#315a62")
    scenes.append({"style":"parallax","title":"Profundidad con recorte","motion":"parallax_depth","duration":1.8,"demo":True,"label":"CAPA ALFA SINTÉTICA · PRUEBA","_photo":p.convert("RGB"),"_foreground":fg})
    for s in scenes:
        a=animated(s,.2,s["_photo"]);b=animated(s,1.35,s["_photo"])
        delta=float(np.mean(np.abs(np.asarray(a).astype("int16")-np.asarray(b).astype("int16"))))
        assert delta>.3, (s["motion"],delta)
        rows.append({"motion":s["motion"],"temporal_delta":round(delta,3),"pass":True});thumbs.append(b)
    sheet=Image.new("RGB",(5*162,3*288),"#10252c")
    for i,im in enumerate(thumbs):sheet.paste(im.resize((162,288)),((i%5)*162,(i//5)*288))
    sheet.save(out/"motion-next-contacto.jpg",quality=94)
    for tr in TRANSITIONS:
        a=Image.new("RGB",(W,H),"#10252c");b=Image.new("RGB",(W,H),"#d6f64a")
        assert transition(a,b,tr,1).tobytes()==b.tobytes(),tr
        if tr!="cut":assert transition(a,b,tr,.5).tobytes()!=b.tobytes(),tr
    (out/"director-auto-plan.json").write_text(json.dumps(auto,ensure_ascii=False,indent=2),encoding="utf8")
    (out/"director-chatgpt-plan.json").write_text(json.dumps(plan,ensure_ascii=False,indent=2),encoding="utf8")
    (out/"qa-motion-next.json").write_text(json.dumps({"effects":rows,"transitions":sorted(TRANSITIONS),"mode_auto":True,"mode_chatgpt":True,"publication_block":True,"scope":"Pruebas estructurales y temporales, no validación editorial ni API"},ensure_ascii=False,indent=2))
    print("OK: 14 efectos, 6 transiciones, dos modos, bloqueos y reglas de compatibilidad",flush=True)
def showcase(assets,out):
    scenes=demo_scenes(assets,1.7)
    fps=24;n=round(1.7*fps);total=len(scenes)*n/fps;sr=48000
    a=np.arange(round(total*sr))/sr; sound=.011*np.sin(a*2*math.pi*55)+.006*np.sin(a*2*math.pi*82.4)
    for i in range(len(scenes)):
        t=a-i*n/fps; sound+=.034*np.sin(2*math.pi*(180+i*17)*t)*np.exp(-np.maximum(t,0)*10)*(t>=0)
    sound*=np.minimum(1,a/.25)*np.minimum(1,(total-a)/.35)
    import wave
    audio=out/"sound.wav"
    with wave.open(str(audio),"wb") as f:f.setnchannels(1);f.setsampwidth(2);f.setframerate(sr);f.writeframes((np.clip(sound,-1,1)*32767).astype("<i2").tobytes())
    v=out/"nova-motion-next.mp4"
    cmd=["ffmpeg","-v","error","-y","-f","rawvideo","-pix_fmt","rgb24","-s",f"{W}x{H}","-r",str(fps),"-i","-","-i",str(audio),"-t",str(total),"-c:v","libx264","-crf","18","-preset","veryfast","-pix_fmt","yuv420p","-c:a","aac","-b:a","128k","-movflags","+faststart",str(v)]
    proc=subprocess.Popen(cmd,stdin=subprocess.PIPE);prior=None
    try:
        for s in scenes:
            incoming=prior
            for i in range(n):
                im=animated(s,i/fps,s["_photo"])
                if incoming is not None and i<9:im=transition(incoming,im,s["transition"],min(1,i/8))
                proc.stdin.write(im.tobytes());prior=im
            print(s["motion"],flush=True)
    finally:proc.stdin.close()
    if proc.wait():raise RuntimeError("FFmpeg falló")
    info=json.loads(subprocess.check_output(["ffprobe","-v","error","-show_streams","-show_format","-of","json",str(v)]))
    vi=next(s for s in info["streams"] if s["codec_type"]=="video");au=next(s for s in info["streams"] if s["codec_type"]=="audio")
    assert vi["codec_name"]=="h264" and au["codec_name"]=="aac" and vi["width"]==W and vi["height"]==H
    print("VIDEO OK",info["format"]["duration"],flush=True)

if __name__=="__main__":
    p=argparse.ArgumentParser();p.add_argument("--mode",choices=["auto","chatgpt"]);p.add_argument("--plan",type=Path);p.add_argument("--out",type=Path,required=True);p.add_argument("--models",type=Path);p.add_argument("--assets",type=Path);p.add_argument("--preview",action="store_true");p.add_argument("--self-test",action="store_true");p.add_argument("--showcase",action="store_true");p.add_argument("--plan-only",action="store_true")
    a=p.parse_args();a.out.mkdir(parents=True,exist_ok=True)
    if a.self_test or a.showcase:
        if not a.assets:p.error("--assets obligatorio para pruebas")
        if a.self_test:tests(a.assets,a.out)
        if a.showcase:showcase(a.assets,a.out)
    else:
        if not a.mode or not a.plan:p.error("--mode y --plan requeridos")
        plan=choose(json.loads(a.plan.read_text()),a.mode)
        if a.plan_only:(a.out/"plan.json").write_text(json.dumps(plan,ensure_ascii=False,indent=2),encoding="utf8")
        else:
            if not a.models:p.error("--models obligatorio para render")
            render_plan(plan,a.plan.parent,a.out,a.models,a.preview)
