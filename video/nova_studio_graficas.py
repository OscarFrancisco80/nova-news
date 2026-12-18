"""Gráficas conceptuales originales, sin fotografías ni hechos simulados."""
import hashlib
from pathlib import Path
from PIL import Image, ImageDraw, ImageFont

CONCEPTOS = {
    "transporte": ("transporte", "tren", "bus", "metro", "carretera"),
    "economia": ("econom", "dolar", "precio", "inflacion", "salario"),
    "instituciones": ("congreso", "gobierno", "senado", "ley", "municipal"),
    "ambiente": ("clima", "agua", "ambiente", "lluvia", "energia"),
    "tecnologia": ("tecnolog", "digital", "internet", "chip"),
    "deportes": ("deport", "futbol", "gol", "equipo"),
    "mundo": ("mundo", "internacional", "global"),
    "cultura": ("cultura", "cine", "libro", "arte"),
}
def norma(t):
    import unicodedata
    return "".join(c for c in unicodedata.normalize("NFKD", t.lower()) if not unicodedata.combining(c))

def concepto(escena, solicitado=""):
    pedido=norma(solicitado.strip())
    if pedido in CONCEPTOS or pedido=="documento":
        return pedido
    contenido=norma(escena.get("voz","")+" "+escena.get("pantalla",""))
    return next((k for k,v in CONCEPTOS.items() if any(w in contenido for w in v)), "documento")

def generar(escena, trabajo, solicitado=""):
    tema=concepto(escena, solicitado)
    n=escena["n"]
    ident=hashlib.sha256(f"{n}|{tema}".encode()).hexdigest()[:12]
    ruta=Path(trabajo)/f"grafica_{n}_{ident}.png"
    ruta.parent.mkdir(parents=True, exist_ok=True)
    w,h=1200,800
    im=Image.new("RGB",(w,h))
    d=ImageDraw.Draw(im)
    # Fondo editorial: original, con variación tonal y amplio espacio de recorte.
    for y in range(h):
        t=y/h
        d.line((0,y,w,y),fill=(int(13+9*t),int(34+29*t),int(40+17*t)))
    for x in range(0,w,80):
        d.line((x,0,x,h),fill=(26,57,62),width=1)
    for y in range(0,h,80):
        d.line((0,y,w,y),fill=(26,57,62),width=1)
    c=(202,250,91); light=(236,248,239); muted=(65,112,107)
    d.ellipse((365,145,835,615),outline=muted,width=3)
    d.ellipse((395,175,805,585),outline=(43,84,84),width=2)
    d.rounded_rectangle((435,210,765,550),radius=55,fill=(22,53,56),outline=muted,width=2)
    def line(coords, color=c, width=13):
        d.line(coords,fill=color,width=width,joint="curve")
    def box(bounds,r=10,col=c):
        d.rounded_rectangle(bounds,radius=r,outline=col,width=12)
    if tema=="transporte":
        box((490,270,710,470),36); box((519,305,681,390),9,light)
        line([(530,470),(500,515)]); line([(670,470),(700,515)])
        d.ellipse((525,417,548,440),fill=light); d.ellipse((652,417,675,440),fill=light)
    elif tema=="economia":
        d.ellipse((485,262,715,492),outline=c,width=14)
        line([(640,325),(565,325),(550,367),(640,385),(640,430),(560,430)],light)
        line([(600,300),(600,457)],light,8)
    elif tema=="instituciones":
        line([(480,345),(600,272),(720,345),(480,345)])
        for x in (520,600,680): line([(x,370),(x,480)],light,16)
        line([(480,500),(720,500)])
    elif tema=="ambiente":
        d.ellipse((515,280,690,465),outline=c,width=13)
        line([(550,505),(650,330)],light); line([(580,448),(530,389)],light,8)
    elif tema=="tecnologia":
        box((520,300,680,460),18); box((562,342,638,418),8,light)
        for x in (550,600,650):
            line([(x,260),(x,300)]); line([(x,460),(x,500)])
        for y in (330,380,430):
            line([(480,y),(520,y)]); line([(680,y),(720,y)])
    elif tema=="deportes":
        d.ellipse((485,265,715,495),outline=c,width=14)
        line([(600,318),(652,358),(631,420),(569,420),(548,358),(600,318)],light,10)
        for a,b in [((600,318),(600,267)),((652,358),(711,340)),((631,420),(669,480)),((569,420),(529,480)),((548,358),(489,340))]: line([a,b],light,8)
    elif tema=="mundo":
        d.ellipse((485,265,715,495),outline=c,width=12)
        d.ellipse((550,265,650,495),outline=light,width=8)
        line([(485,380),(715,380)],light,8)
    elif tema=="cultura":
        box((490,315,675,465),18); line([(675,351),(724,321),(724,459),(675,429)])
        d.ellipse((550,365,615,430),outline=light,width=9)
    else:
        box((515,265,685,495),12)
        for y in (323,370,417): line([(550,y),(650,y)],light,9)
    # Identificador explícito visible en región central, no representa un hecho.
    f=ImageFont.load_default(size=25)
    d.text((600,650),"GRÁFICA CONCEPTUAL",font=f,fill=light,anchor="mm")
    im.save(ruta)
    return {"ruta":str(ruta),"tipo":"propia","etiqueta":"Gráfica conceptual",
            "credito":"Nova Studio · Gráfica original conceptual","licencia":"Original del medio",
            "autor":"Nova Studio","origen":"nova_studio_graficas","termino":tema}
