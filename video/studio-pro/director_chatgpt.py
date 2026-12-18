#!/usr/bin/env python3
"""NOVA Studio PRO: puente editorial asistido, sin API ni publicación.
Un plan JSON redactado en ChatGPT se convierte en un paquete revisable.
Instalar: pillow numpy kokoro-onnx soundfile, FFmpeg, espeak-ng y modelos existentes.
Uso: python director_chatgpt.py --plan plan.json --out salida
     python director_chatgpt.py --pilot --out salida --preview
     python director_chatgpt.py --self-test
El piloto es una pieza patrimonial, no una noticia de última hora.
La validación es estructural; las fuentes y derechos requieren revisión humana.
"""
import argparse, copy, hashlib, json, math, os, re, sys, wave, urllib.request, urllib.parse, subprocess
from pathlib import Path
import numpy as np
from PIL import Image, ImageDraw, ImageOps
import studio_pro as studio

HERE=Path(__file__).resolve().parent
STATUS="PENDIENTE DE APROBACIÓN EDITORIAL"
UNESCO="https://whc.unesco.org/en/list/1634/"
UTA="https://www.uta.cl/index.php/2023/07/27/este-27-de-julio-se-cumplieron-dos-anos-desde-la-declaratoria-de-chinchorro-como-patrimonio-mundial-por-parte-de-la-unesco/"
PATRIMONIO="https://www.sfgp.gob.cl/galeria/asentamientos-y-momificacion-artificial-de-la-cultura-chinchorro-sitio-patrimonio-mundial"
STYLES=studio.STYLES | {"mapa","cronologia"}
LICENSES={"CC BY 3.0":"https://creativecommons.org/licenses/by/3.0/","CC BY 4.0":"https://creativecommons.org/licenses/by/4.0/","CC BY-SA 4.0":"https://creativecommons.org/licenses/by-sa/4.0/","CC BY-SA 3.0":"https://creativecommons.org/licenses/by-sa/3.0/","CC0":"https://creativecommons.org/publicdomain/zero/1.0/","PD":"https://creativecommons.org/publicdomain/mark/1.0/"}
PHOTO_HOSTS={"upload.wikimedia.org"}
MAX_BYTES=20*1024*1024

def pilot():
    return {
      "version":1,"state":STATUS,"type":"explicador patrimonial / prueba no publicar",
      "title":"Chinchorro: una historia que comienza en el norte",
      "article":"Mucho antes de que existieran las pirámides egipcias, grupos humanos del litoral del norte de Chile ya desarrollaban complejas prácticas funerarias. La UNESCO reconoce a los Chinchorro por las evidencias más antiguas conocidas de momificación artificial. Su modo de vida aprovechaba los recursos del océano en un territorio de extrema aridez.\n\nEn 2021, tres sitios asociados a esta cultura fueron inscritos en la Lista del Patrimonio Mundial: el faldeo norte del Morro de Arica, el museo de sitio Colón 10 y la desembocadura de Camarones. La Universidad de Tarapacá participó en la investigación que respaldó la candidatura.\n\nLos vestigios reúnen conocimientos sobre la vida, el entorno y las prácticas funerarias de los primeros habitantes del litoral. Su conservación permite estudiar una tradición cultural excepcional sin reducirla únicamente a las momias.",
      "sources":[{"name":"UNESCO","url":UNESCO},{"name":"Universidad de Tarapacá","url":UTA},{"name":"Servicio Nacional del Patrimonio Cultural","url":PATRIMONIO}],
      "scenes":[
       {"style":"cine","title":"Antes de las pirámides","voice":"En el extremo norte de Chile, la cultura chinchorro practicó la momificación artificial miles de años antes de que se levantaran las pirámides de Egipto.","evidence":[UNESCO,PATRIMONIO],"direction":"Apertura documental: fotografía de Arica de archivo, acercamiento lento y tipografía sobria.","asset":{"url":"https://commons.wikimedia.org/wiki/File:Arica_-_Chile_-_panoramio.jpg","download":"https://upload.wikimedia.org/wikipedia/commons/a/ac/Arica_-_Chile_-_panoramio.jpg","author":"Pavel Špindler","license":"CC BY 3.0","relevance":"Vista de Arica, contexto geográfico; no es imagen de la cultura antigua.","label":"ARICA · ARCHIVO 2008","reviewed":True}},
       {"style":"cronologia","title":"Una tradición milenaria","voice":"Eran pescadores, cazadores y recolectores que se adaptaron a uno de los ambientes más áridos del mundo, aprovechando los recursos del mar.","evidence":[UNESCO,PATRIMONIO],"direction":"Gráfica editorial de dos ambientes: litoral y desierto; no reconstrucción de personas ni datos inventados."},
       {"style":"mapa","title":"Tres sitios protegidos","voice":"Desde dos mil veintiuno, tres sitios son Patrimonio Mundial: el faldeo norte del Morro de Arica, Colón diez y la desembocadura de Camarones.","evidence":[UNESCO,UTA],"direction":"Esquema no a escala con aparición secuencial de las tres ubicaciones comprobadas.","sites":["Faldeo norte del Morro","Colón 10","Desembocadura de Camarones"]},
       {"style":"collage","title":"Memoria del territorio","voice":"Investigaciones de la Universidad de Tarapacá ayudaron a respaldar ese reconocimiento. Conservar estos vestigios permite comprender cómo vivían y entendían la muerte sus primeros habitantes.","evidence":[UTA,UNESCO],"direction":"Panorama de Azapa como imagen explícitamente contextual, cierre sereno con créditos.","asset":{"url":"https://commons.wikimedia.org/wiki/File:Azapa_panorama.jpg","download":"https://upload.wikimedia.org/wikipedia/commons/0/03/Azapa_panorama.jpg","author":"Till Niermann","license":"CC BY 3.0","relevance":"Paisaje del valle de Azapa, contexto regional; no se presenta como componente inscrito.","label":"VALLE DE AZAPA · ARCHIVO 2008","reviewed":True}}
      ]
    }

def https(url, hosts=None):
    p=urllib.parse.urlsplit(url)
    return p.scheme=="https" and p.hostname and not p.username and not p.password and p.port in (None,443) and (hosts is None or p.hostname in hosts)

def validate(plan):
    if plan.get("version")!=1 or plan.get("state")!=STATUS:
        raise ValueError("Versión inválida o falta estado editorial pendiente")
    if not isinstance(plan.get("article"),str) or len(plan["article"].split())<60:
        raise ValueError("Falta nota periodística original")
    sources=plan.get("sources",[])
    urls={s["url"] for s in sources if isinstance(s,dict) and s.get("name") and https(s.get("url",""))}
    if len(urls)<2: raise ValueError("Se requieren dos fuentes identificadas; verificar independencia editorial")
    scenes=plan.get("scenes",[])
    if not 4<=len(scenes)<=8: raise ValueError("Se requieren de 4 a 8 escenas")
    if len({s["style"] for s in scenes})<3: raise ValueError("Falta variedad audiovisual")
    words=0
    for s in scenes:
        if s["style"] not in STYLES or not 1<=len(s.get("title","").split())<=8:
            raise ValueError("Estilo o titular no compatible")
        if not s.get("voice") or not s.get("direction") or not s.get("evidence") or not set(s["evidence"])<=urls:
            raise ValueError("Falta narración, dirección o evidencia por escena")
        words+=len(s["voice"].split())
        if s["style"] in studio.PHOTO:
            a=s.get("asset",{})
            if not a.get("reviewed") is True or not all(a.get(k) for k in ("author","license","url","relevance","label")):
                raise ValueError("Imagen sin autorización/licencia/pertinencia declarada")
            if a["license"] not in LICENSES or not https(a["url"]):
                raise ValueError("Licencia o fuente de imagen no admitida")
            if not a.get("local_file") and not https(a.get("download",""),PHOTO_HOSTS):
                raise ValueError("Descarga debe ser un archivo Wikimedia exacto, no búsqueda")
            if s["style"]=="parallax" and not a.get("foreground"): raise ValueError("Parallax exige un recorte alfa local revisado")
        if s["style"]=="datos":
            data=s.get("data",[])
            if not 1<=len(data)<=4 or not all(i.get("source") in urls and math.isfinite(float(i["value"])) and i["value"]>=0 for i in data) or max(i["value"] for i in data)<=0:
                raise ValueError("Datos sin evidencia o inválidos")
        if s["style"]=="mapa" and not 1<=len(s.get("sites",[]))<=4: raise ValueError("Mapa esquemático sin ubicaciones")
    if not 70<=words<=155: raise ValueError("Guion fuera de rango de duración: "+str(words)+" palabras")
    return words

class SafeRedirect(urllib.request.HTTPRedirectHandler):
    def redirect_request(self,req,fp,code,msg,headers,newurl):
        if not https(newurl,PHOTO_HOSTS): raise ValueError("Redirección fuera de Wikimedia")
        return super().redirect_request(req,fp,code,msg,headers,newurl)

def local_path(base,name):
    p=(base/name).resolve()
    if not p.is_relative_to(base.resolve()): raise ValueError("Archivo fuera de carpeta autorizada")
    return p

def materialize(s,base,out,i):
    a=s["asset"]; dest=out/f"recurso-{i:02d}.jpg"
    if a.get("local_file"):
        raw=local_path(base,a["local_file"]).read_bytes()
    else:
        opener=urllib.request.build_opener(SafeRedirect())
        req=urllib.request.Request(a["download"],headers={"User-Agent":"NOVA-News-Studio-LAB/1.1 (novanews.cl; editorial media review)"})
        with opener.open(req,timeout=35) as r:
            if not https(r.geturl(),PHOTO_HOSTS): raise ValueError("URL final inválida")
            if not r.headers.get_content_type().startswith("image/"): raise ValueError("No se recibió una imagen")
            raw=r.read(MAX_BYTES+1)
    if not raw or len(raw)>MAX_BYTES: raise ValueError("Imagen vacía o demasiado grande")
    from io import BytesIO
    with Image.open(BytesIO(raw)) as im:
        if min(im.size)<720: raise ValueError("Imagen demasiado pequeña")
        photo=ImageOps.exif_transpose(im).convert("RGB")
        photo.thumbnail((4096,4096),Image.Resampling.LANCZOS)
        photo.save(dest,quality=95)
    s["_photo"]=photo
    s["label"]=str(a["label"])+" · "+a["author"]+" · "+a["license"]
    if s["style"]=="parallax":
        fg=Image.open(local_path(base,a["foreground"])).convert("RGBA")
        if fg.getchannel("A").getextrema()[0]==255: raise ValueError("El primer plano no tiene alfa")
        s["_foreground"]=fg
    return {"scene":i,"author":a["author"],"license":a["license"],"license_url":LICENSES[a["license"]],"source":a["url"],"relevance":a["relevance"],"changes":"recorte, escala y composición audiovisual","sha256_original":hashlib.sha256(raw).hexdigest()}

def narrate(scenes,models,out,voice="ef_dora"):
    from kokoro_onnx import Kokoro
    model=Kokoro(str(models/"kokoro-v1.0.int8.onnx"),str(models/"voices-v1.0.bin"))
    for i,s in enumerate(scenes,1):
        samples,sr=model.create(s["voice"],voice=voice,speed=1.0,lang="es")
        samples=np.asarray(samples,dtype=np.float32).reshape(-1)
        if not len(samples) or not np.isfinite(samples).all() or np.max(np.abs(samples))<.001: raise ValueError("Locución vacía")
        samples=np.concatenate([samples,np.zeros(int(sr*.18),dtype=np.float32)])
        wav=out/f"voz-{i:02d}.wav"
        with wave.open(str(wav),"wb") as f:
            f.setnchannels(1); f.setsampwidth(2); f.setframerate(sr)
            f.writeframes((np.clip(samples,-1,1)*32767).astype("<i2").tobytes())
        s["_wav"]=wav; s["duration"]=len(samples)/sr
        if not 1<=s["duration"]<=18: raise ValueError(f"Locución de escena {i} demasiado larga")
        print(f"Escena {i}: {s['duration']:.2f}s / {s['style']}",flush=True)

def subtitles(scenes,out):
    def stamp(n):
        ms=round(n*1000); return f"{ms//3600000:02d}:{ms//60000%60:02d}:{ms//1000%60:02d},{ms%1000:03d}"
    t=0.; lines=[]; idx=1
    for s in scenes:
        words=s["voice"].split(); chunks=[" ".join(words[i:i+6]) for i in range(0,len(words),6)]
        total=sum(len(x) for x in chunks); p=t
        for c in chunks:
            duration=(s["duration"]-.15)*len(c)/total
            lines.extend([str(idx),f"{stamp(p)} --> {stamp(p+duration)}",c,""])
            p+=duration; idx+=1
        t+=s["duration"]
    (out/"subtitulos.srt").write_text("\n".join(lines),encoding="utf-8")

original_frame=studio.frame
def directed_frame(s,t,photo=None):
    if s["style"] not in {"mapa","cronologia"}: return original_frame(s,t,photo)
    im=Image.new("RGB",(studio.W,studio.H),"#14292e"); d=ImageDraw.Draw(im)
    studio.brand(d); studio.title(d,s["title"],28,105,470,54,"#f3eee2",True,2)
    p=t/s["duration"]
    if s["style"]=="mapa":
        d.polygon([(0,250),(209,250),(181,325),(220,410),(180,515),(217,588),(160,750),(0,750)],fill="#1b6575")
        d.line([(209,250),(181,325),(220,410),(180,515),(217,588),(160,750)],fill="#98d2cf",width=4)
        x=223
        d.line((x,305,x,670),fill="#687e73",width=2)
        for i,name in enumerate(s["sites"]):
            y=320+i*130; a=studio.ease((p-i*.16)*4)
            if a<=0: continue
            r=int(5+7*a); d.ellipse((x-r,y-r,x+r,y+r),fill=studio.GREEN)
            studio.title(d,name,250,y-14,260,28,"#f3eee2",False,2)
        studio.txt(d,(28,768),"ESQUEMA · NO A ESCALA",13,"#b9cecb")
    else:
        for i in range(7):
            x=i*95-60; offset=int(25*math.sin(t*1.1+i*.8))
            d.polygon([(x,510+offset),(x+65,270+offset),(x+140,510+offset)],fill=["#a46c47","#bf9468","#d1b58a"][i%3])
        d.rectangle((0,525,540,720),fill="#1c6574")
        for i in range(6):
            y=548+i*27
            d.line([(x,y+int(4*math.sin(x/55+t*1.6+i))) for x in range(0,541,5)],fill="#75adae",width=2)
        studio.txt(d,(30,455),"DESIERTO",23,"#101c20")
        studio.txt(d,(30,652),"OCÉANO",23,"#f3eee2")
        studio.txt(d,(28,768),"ILUSTRACIÓN CONCEPTUAL",13,"#b9cecb")
    studio.foot(d,{"label":"FUENTE: UNESCO / UTA"},True)
    return im

def produce(plan,base,out,models,preview):
    validate(plan); out.mkdir(parents=True,exist_ok=True)
    scenes=copy.deepcopy(plan["scenes"]); credits=[]
    # Resolve every required image before spending compute on voice or render.
    for i,s in enumerate(scenes,1):
        if s["style"] in studio.PHOTO: credits.append(materialize(s,base,out,i))
        else: s["label"]="GRÁFICA EXPLICATIVA · FUENTES EN NOTA"
    (out/"plan.json").write_text(json.dumps(plan,ensure_ascii=False,indent=2),encoding="utf-8")
    (out/"nota.md").write_text("# "+plan["title"]+"\n\n"+plan["article"]+"\n\nFuentes:\n"+"\n".join("- "+s["name"]+": "+s["url"] for s in plan["sources"]),encoding="utf-8")
    (out/"guion.txt").write_text("\n\n".join(s["voice"] for s in scenes),encoding="utf-8")
    (out/"creditos.json").write_text(json.dumps(credits,ensure_ascii=False,indent=2),encoding="utf-8")
    (out/"creditos.txt").write_text("\n".join(f"{c['author']} — {c['license']} — {c['source']} — {c['license_url']} — {c['changes']}" for c in credits)+"\nNarración sintética: Kokoro. Subtítulos de temporización estimada; revisar.",encoding="utf-8")
    narrate(scenes,models,out)
    subtitles(scenes,out)
    studio.frame=directed_frame
    studio.render(scenes,out,preview=preview)
    report=json.loads((out/"qa.json").read_text())
    report.update({"director":"ChatGPT / plan estructurado asistido","api_used":False,"voice":"Kokoro, ef_dora, español","required_photos":len(credits),"subtitle_alignment":"estimación por longitud; revisión humana","editorial_check":"pending","preview":preview})
    (out/"qa.json").write_text(json.dumps(report,ensure_ascii=False,indent=2))
    subprocess.run(["ffmpeg","-hide_banner","-loglevel","error","-y","-i",str(out/"scene-01.jpg"),"-frames:v","1",str(out/"portada.jpg")],check=True)
    print("PAQUETE PREPARADO — "+STATUS)

def self_test():
    plan=pilot(); print("Palabras:",validate(plan))
    for field in ("reviewed","license","download"):
        broken=copy.deepcopy(plan); broken["scenes"][0]["asset"].pop(field)
        try: validate(broken)
        except ValueError: pass
        else: raise AssertionError("Se aceptó recurso inválido: "+field)
    broken=copy.deepcopy(plan); broken["state"]="approved"
    try: validate(broken)
    except ValueError: pass
    else: raise AssertionError("Se aceptó estado no pendiente")
    print("Validación de plan y bloqueos: OK")

if __name__=="__main__":
    p=argparse.ArgumentParser(); m=p.add_mutually_exclusive_group(required=True)
    m.add_argument("--pilot",action="store_true"); m.add_argument("--plan",type=Path); m.add_argument("--self-test",action="store_true")
    p.add_argument("--out",type=Path); p.add_argument("--models",type=Path,default=Path(os.environ.get("NOVA_MODELOS",HERE.parent/"modelos"))); p.add_argument("--preview",action="store_true")
    a=p.parse_args()
    if a.self_test: self_test()
    else:
        if not a.out: p.error("--out obligatorio")
        plan=pilot() if a.pilot else json.loads(a.plan.read_text(encoding="utf-8"))
        produce(plan,a.plan.parent if a.plan else HERE,a.out,a.models,a.preview)
