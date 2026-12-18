#!/usr/bin/env python3
"""NOVA Studio PRO LAB — motor aislado. No publica ni crea releases.
Uso: python studio_pro.py --demo --out salida
     python studio_pro.py --plan plan.json --out salida
Requiere Pillow, numpy, FFmpeg. El plan contiene recursos locales revisados.
El modo real exige WAV por escena y autor/licencia/URL/pertinencia del recurso.
"""
import argparse, json, math, pathlib, random, subprocess, wave
from functools import lru_cache
import numpy as np
from PIL import Image, ImageDraw, ImageFont, ImageOps, ImageEnhance, ImageFilter

P = pathlib.Path
W,H=540,960
STYLES={"cine","comic","collage","editorial","datos","parallax"}
PHOTO={"cine","comic","collage","parallax"}
GREEN="#d7f849"; DARK="#101c20"; CREAM="#f3eee2"
FONTROOT=P(__file__).resolve().parent.parent/"fonts"
@lru_cache(None)
def font(size, serif=False):
    opts=[FONTROOT/("Lora-Variable.ttf" if serif else "Inter-Bold.otf"),
          P("/usr/share/fonts/truetype/dejavu")/("DejaVuSerif-Bold.ttf" if serif else "DejaVuSans-Bold.ttf")]
    for p in opts:
        if p.exists(): return ImageFont.truetype(str(p),size)
    return ImageFont.truetype("DejaVuSans.ttf",size)

def txt(d,pos,s,size,fill,serif=False,maxw=440):
    f=font(size,serif)
    while f.getlength(s)>maxw and size>12: size-=1; f=font(size,serif)
    d.text(pos,s,font=f,fill=fill)

def title(d,s,x,y,width,maxsize,fill,serif=False,maxlines=3):
    for size in range(maxsize,20,-1):
        f=font(size,serif); lines=[]; cur=""
        for word in s.split():
            p=(cur+" "+word).strip()
            if cur and f.getlength(p)>width: lines.append(cur); cur=word
            else: cur=p
        if cur: lines.append(cur)
        if len(lines)<=maxlines and all(f.getlength(l)<=width for l in lines):
            for i,l in enumerate(lines): d.text((x,y+i*int(size*1.13)),l,font=f,fill=fill)
            return
    raise ValueError("Titular demasiado largo: "+s)

def ease(t): return 1-(1-min(1,max(0,t)))**3
def cover(im,size,zoom=1.,focus=(.5,.5)):
    w,h=size; iw,ih=im.size; r=max(w/iw,h/ih)*zoom
    sw,sh=w/r,h/r; cx=focus[0]*iw; cy=focus[1]*ih
    x=max(0,min(iw-sw,cx-sw/2)); y=max(0,min(ih-sh,cy-sh/2))
    return im.resize(size,Image.Resampling.LANCZOS,box=(x,y,x+sw,y+sh))
def overlay(im, start=.45):
    a=np.linspace(0,240,H); a[:int(H*start)]=0
    a[int(H*start):]=np.linspace(0,247,H-int(H*start))
    z=Image.new("RGBA",(W,H),(6,11,14,0)); z.putalpha(Image.fromarray(np.repeat(a[:,None],W,axis=1).astype("uint8")))
    im.alpha_composite(z)
def brand(d,light=True):
    c="#fff8ee" if light else DARK
    d.rectangle((28,45,38,67),fill=GREEN if light else DARK)
    txt(d,(47,43),"NOVA NEWS",16,c)
def foot(d,scene,light=True):
    color="#e5e0cf" if light else "#243337"
    txt(d,(28,842),scene.get("label","GRÁFICA EXPLICATIVA"),13,color,maxw=475)
    d.line((28,870,512,870),fill=color,width=1)
    txt(d,(28,882),"LABORATORIO VISUAL" if scene.get("demo") else "NOVA STUDIO",11,color)
def panel(im,box,photo,zoom,focus=(.5,.5)):
    x0,y0,x1,y1=map(int,box); pic=cover(photo,(x1-x0,y1-y0),zoom,focus)
    im.paste(pic,(x0,y0)); ImageDraw.Draw(im).rectangle((x0,y0,x1,y1),outline="#181818",width=4)

def frame(s,t,photo=None):
    k=s["style"]; h=s["title"]; p=ease(t/.35); q=t/s["duration"]
    im=Image.new("RGBA",(W,H),DARK); d=ImageDraw.Draw(im)
    if k=="cine":
        im=cover(photo,(W,H),1.03+.12*q,(.48+.05*q,.48)).convert("RGBA")
        overlay(im,.43); d=ImageDraw.Draw(im); brand(d)
        d.rectangle((28,620,104,625),fill=GREEN)
        title(d,h,28,int(645+24*(1-p)),452,63,CREAM,True,3); foot(d,s)
    elif k=="comic":
        im=Image.new("RGBA",(W,H),"#edcf68"); d=ImageDraw.Draw(im)
        for x in range(0,W,12):
            for y in range(0,H,12):
                r=1+int(1.4*(y/H)); d.ellipse((x,y,x+r,y+r),fill="#b79d4e")
        comic=ImageOps.posterize(ImageEnhance.Contrast(photo.convert("RGB")).enhance(1.35),3)
        comic=ImageEnhance.Color(comic).enhance(1.35)
        brand(d,False)
        panel(im,(25,91,515,412),comic,1.05+.12*q)
        panel(im,(25,426,262,655),comic,1.4+.18*q,(.22,.6))
        panel(im,(276,426,515,655),comic,1.35+.18*q,(.83,.4))
        d=ImageDraw.Draw(im)
        y=int(687+23*(1-p)); d.polygon([(20,y),(514,y-18),(524,816),(37,831)],fill=DARK)
        title(d,h,42,y+14,452,53,"#fff8e0",False,2); foot(d,s,False)
    elif k=="collage":
        im=Image.new("RGBA",(W,H),CREAM); d=ImageDraw.Draw(im)
        brand(d,False)
        d.polygon([(0,130),(540,89),(540,580),(0,720)],fill="#b8c6b8")
        a=cover(photo,(440,445),1.08+.07*q).convert("RGBA")
        mat=Image.new("RGBA",(456,461),"#fdfaf0"); mat.paste(a,(8,8))
        mat=mat.rotate(-7+2*q,expand=True, resample=Image.Resampling.BICUBIC)
        shadow=Image.new("RGBA",mat.size,(0,0,0,0)); shadow.putalpha(mat.getchannel("A").point(lambda v:v//3))
        im.alpha_composite(shadow.filter(ImageFilter.GaussianBlur(9)),(30,156))
        im.alpha_composite(mat,(19,142)); d=ImageDraw.Draw(im)
        d.rectangle((30,600,130,610),fill="#f04c37")
        title(d,h,28,int(650+20*(1-p)),461,56,DARK,True,3); foot(d,s,False)
    elif k=="parallax":
        im=cover(photo,(W,H),1.12+.12*q,(.5+.07*q,.5)).convert("RGBA")
        # Independent alpha foreground; in real mode the mask must be supplied by an editor.
        fg=s["_foreground"]; layer=cover(fg,(W,H),1.08+.04*q,(.5-.06*q,.5)).convert("RGBA")
        im.alpha_composite(layer); overlay(im,.55); d=ImageDraw.Draw(im); brand(d)
        title(d,h,28,int(660+20*(1-p)),460,57,CREAM,False,2); foot(d,s)
    elif k=="editorial":
        im=Image.new("RGBA",(W,H),CREAM); d=ImageDraw.Draw(im); brand(d,False)
        for i in range(8):
            yy=155+i*35; d.line((28,yy,512,yy),fill="#d9d0bd",width=1)
        d.ellipse((85,125,455,495),outline="#9f482e",width=2)
        angle=q*math.tau/2
        for i in range(5):
            a=angle+i*math.tau/5; x=270+160*math.cos(a); y=310+160*math.sin(a)
            d.ellipse((x-13,y-13,x+13,y+13),fill="#9f482e")
        d.rectangle((28,550,512,555),fill=DARK)
        title(d,h,28,int(580+30*(1-p)),460,65,DARK,True,3); foot(d,s,False)
    elif k=="datos":
        brand(d)
        items=s["data"]; maxi=max(v["value"] for v in items)
        title(d,h,28,105,465,50,CREAM,False,3)
        for i,it in enumerate(items):
            y=330+i*125; txt(d,(28,y),it["label"],19,CREAM,maxw=340)
            d.rounded_rectangle((28,y+32,470,y+61),radius=8,fill="#38484a")
            width=int(442*it["value"]/maxi*ease(t/.7-i*.1))
            if width: d.rounded_rectangle((28,y+32,28+width,y+61),radius=min(8,width//2),fill=GREEN)
            txt(d,(390,y),f'{it["value"]:g}',18,GREEN,maxw=120)
        foot(d,s)
    else: raise ValueError(k)
    # Caption inside social safe zone; title and caption deliberately separated.
    if s.get("caption"):
        d=ImageDraw.Draw(im); d.rectangle((28,780,500,821),fill="#101c20")
        txt(d,(40,790),s["caption"],15,"#ffffff",maxw=442)
    return im.convert("RGB")

def read_plan(path):
    plan=json.loads(path.read_text(encoding="utf-8")); scenes=plan["scenes"]
    if not 1<=len(scenes)<=8: raise ValueError("1 a 8 escenas")
    if not plan.get("sources") or not plan.get("article") or not plan.get("script"):
        raise ValueError("Faltan fuentes, nota o guion editorial")
    for s in scenes:
        if s["style"] not in STYLES or not 1<=len(s["title"].split())<=8: raise ValueError("Tratamiento o titular inválido")
        if not 1<=float(s["duration"])<=15: raise ValueError("Duración inválida")
        if not s.get("voice") or not s.get("wav"): raise ValueError("Falta voz o WAV por escena")
        wav=(path.parent/s["wav"]).resolve()
        with wave.open(str(wav),"rb") as f:
            sec=f.getnframes()/f.getframerate()
            if abs(sec-s["duration"])>.5: raise ValueError("WAV no coincide con duración")
        s["_wav"]=wav
        if s["style"] in PHOTO:
            a=s.get("asset",{})
            if not all(a.get(v) for v in ("file","author","license","url","relevance","label")) or a.get("reviewed") is not True:
                raise ValueError("Recurso sin licencia o pertinencia revisada; render bloqueado")
            if not a["url"].startswith("https://"): raise ValueError("Fuente de recurso inválida")
            s["_photo"]=Image.open(path.parent/a["file"]).convert("RGB")
            if min(s["_photo"].size)<480: raise ValueError("Imagen demasiado pequeña")
            s["label"]=a["label"]
            if s["style"]=="parallax":
                s["_foreground"]=Image.open(path.parent/a["foreground"]).convert("RGBA")
                if s["_foreground"].getchannel("A").getextrema()[0]==255: raise ValueError("Primer plano no tiene recorte alfa")
        if s["style"]=="datos":
            data=s.get("data",[])
            if not 1<=len(data)<=4 or not all(i.get("source") and math.isfinite(float(i["value"])) and i["value"]>=0 for i in data) or max(i["value"] for i in data)<=0:
                raise ValueError("Datos sin fuentes o inválidos")
    return scenes

def artwork():
    # Original abstract panorama; explicitly an illustration, never documentary footage.
    w,h=1080,1920; rng=np.random.default_rng(14)
    y=np.arange(h)/h
    stops=np.array([[21,42,60],[83,123,135],[239,176,102],[210,116,55],[33,62,61]])
    f=np.linspace(0,1,len(stops))
    sky=np.stack([np.interp(y,f,stops[:,c]) for c in range(3)],axis=1)
    arr=np.repeat(sky[:,None,:],w,axis=1)+rng.normal(0,1.8,(h,w,1))
    im=Image.fromarray(np.uint8(np.clip(arr,0,255))); d=ImageDraw.Draw(im)
    d.ellipse((395,390,685,680),fill="#fcd89d")
    r=random.Random(8)
    for i in range(7):
        yy=705+i*132; pts=[]
        for x in range(-60,w+80,50):
            z=yy+72*math.sin(x/(140+i*19)+i*1.2)+r.uniform(-42,42)
            pts.append((x,z))
        color=[(149,126,103),(122,105,91),(83,93,87),(64,85,74),(50,73,69),(26,56,61),(15,43,49)][i]
        d.polygon(pts+[(w,h),(0,h)],fill=color)
    fg=Image.new("RGBA",(w,h)); fd=ImageDraw.Draw(fg)
    fd.polygon([(0,1440),(190,1600),(470,1485),(620,1570),(1080,1400),(1080,1920),(0,1920)],fill="#152f30")
    return im,fg

def demo():
    im,fg=artwork()
    return [{"style":k,"title":h,"duration":2.0,"demo":True,"label":"ILUSTRACIÓN ORIGINAL · NO ES UNA NOTICIA","_photo":im,"_foreground":fg}
        for k,h in [("cine","Horizontes del norte"),("comic","Una historia en viñetas"),("collage","Miradas del territorio"),("parallax","Paisaje en profundidad"),("editorial","El contexto importa")]]

def render(scenes,out,preview=False):
    out.mkdir(parents=True,exist_ok=True); fps=24 if preview else 30; scale=1 if preview else 2
    # Preview rendered at 540x960; production is rendered to a 1080x1920 encoded canvas.
    cuts=[]; frames=[]
    for i,s in enumerate(scenes):
        n=max(1,round(s["duration"]*fps)); dest=out/f"shot-{i:02d}.mp4"; cuts.append(dest)
        cmd=["ffmpeg","-hide_banner","-loglevel","error","-y","-f","rawvideo","-pixel_format","rgb24","-video_size",f"{W}x{H}","-framerate",str(fps),"-i","-"]
        if s.get("_wav"): cmd+=["-i",str(s["_wav"]),"-af","apad, loudnorm=I=-16:TP=-1.5:LRA=7"]
        else: cmd+=["-f","lavfi","-i","anullsrc=r=48000:cl=stereo"]
        cmd+=["-t",str(n/fps),"-map","0:v:0","-map","1:a:0","-vf",f"scale={W*scale}:{H*scale}:flags=lanczos","-c:v","libx264","-preset","veryfast","-crf","19","-pix_fmt","yuv420p","-c:a","aac","-ar","48000","-ac","2",str(dest)]
        proc=subprocess.Popen(cmd,stdin=subprocess.PIPE)
        try:
            for j in range(n):
                pic=frame(s,j/fps,s.get("_photo"))
                if j==n//2: pic.save(out/f"scene-{i+1:02d}.jpg",quality=92); frames.append(pic.copy())
                proc.stdin.write(pic.tobytes())
        finally: proc.stdin.close()
        if proc.wait(): raise RuntimeError("FFmpeg falló")
    concat=out/"cuts.txt"; concat.write_text("".join(f"file '{p.name}'\n" for p in cuts))
    subprocess.run(["ffmpeg","-v","error","-y","-f","concat","-safe","0","-i",str(concat),"-c","copy",str(out/"video.mp4")],check=True)
    sheet=Image.new("RGB",(270*len(frames),480),"white")
    for i,im in enumerate(frames): sheet.paste(im.resize((270,480),Image.Resampling.LANCZOS),(i*270,0))
    sheet.save(out/"review.jpg",quality=94)
    probe=json.loads(subprocess.check_output(["ffprobe","-v","error","-show_streams","-show_format","-of","json",str(out/"video.mp4")]))
    video=next(x for x in probe["streams"] if x["codec_type"]=="video")
    audio=next(x for x in probe["streams"] if x["codec_type"]=="audio")
    assert video["codec_name"]=="h264" and audio["codec_name"]=="aac" and video["width"]==W*scale and video["height"]==H*scale
    report={"state":"PENDIENTE DE APROBACIÓN EDITORIAL","preview":preview,"demo":bool(scenes[0].get("demo")),"styles":[s["style"] for s in scenes],"width":video["width"],"height":video["height"],"duration":float(probe["format"]["duration"]),"voice":"sin locución (muestrario visual)" if scenes[0].get("demo") else "WAV suministrado","technical_check":"pass","editorial_check":"pending"}
    (out/"qa.json").write_text(json.dumps(report,ensure_ascii=False,indent=2))
    print(json.dumps(report,ensure_ascii=False))
if __name__=="__main__":
    a=argparse.ArgumentParser(); mode=a.add_mutually_exclusive_group(required=True); mode.add_argument("--demo",action="store_true"); mode.add_argument("--plan",type=P); a.add_argument("--out",type=P,required=True); a.add_argument("--preview",action="store_true"); args=a.parse_args()
    render(demo() if args.demo else read_plan(args.plan),args.out,args.preview)
