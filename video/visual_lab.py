import argparse
import html
import io
import json
import re
from pathlib import Path

import requests
from PIL import Image, ImageDraw, ImageFont, ImageOps, ImageEnhance, ImageFilter

W, H = 1080, 1920
OUT = Path("salida_visual_lab")
API = "https://commons.wikimedia.org/w/api.php"

SESSION = requests.Session()
SESSION.headers.update({
    "User-Agent": "NovaNewsVisualLab/1.0 (https://novanews.cl)"
})

ESTILOS = [
    "cinema",
    "editorial",
    "collage",
    "impacto",
    "documental",
    "duotono"
]

def limpiar(texto):
    return html.unescape(re.sub(r"<[^>]+>", "", str(texto))).strip()

def fuente(size, bold=True):
    nombres = [
        "/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf"
        if bold else
        "/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf"
    ]
    for nombre in nombres:
        if Path(nombre).exists():
            return ImageFont.truetype(nombre, size)
    return ImageFont.load_default(size=size)

def buscar_fotos(consulta, cantidad=3):
    params = {
        "action": "query",
        "generator": "search",
        "gsrsearch": consulta + " filetype:bitmap",
        "gsrnamespace": 6,
        "gsrlimit": 30,
        "prop": "imageinfo",
        "iiprop": "url|extmetadata|size|mime",
        "iiurlwidth": 1600,
        "format": "json"
    }

    respuesta = SESSION.get(API, params=params, timeout=45)
    respuesta.raise_for_status()

    paginas = respuesta.json().get("query", {}).get("pages", {})
    resultados = []

    for pagina in sorted(
        paginas.values(),
        key=lambda p: p.get("index", 999)
    ):
        infos = pagina.get("imageinfo", [])
        if not infos:
            continue

        info = infos[0]
        meta = info.get("extmetadata", {})

        def dato(clave):
            return limpiar(meta.get(clave, {}).get("value", ""))

        licencia = dato("LicenseShortName")
        autor = dato("Artist")
        licencia_url = dato("LicenseUrl")
        nombre = pagina.get("title", "")

        permitida = (
            licencia.startswith("CC BY")
            and "NC" not in licencia
            and "ND" not in licencia
        ) or licencia in ("CC0", "Public domain")

        if not permitida:
            continue

        if not autor and licencia.startswith("CC BY"):
            continue

        if info.get("width", 0) < 1000:
            continue

        if info.get("height", 0) < 650:
            continue

        url = info.get("thumburl") or info.get("url")

        try:
            r = SESSION.get(url, timeout=45)
            r.raise_for_status()

            imagen = Image.open(io.BytesIO(r.content))
            imagen = ImageOps.exif_transpose(imagen).convert("RGB")

            resultados.append({
                "imagen": imagen,
                "titulo": nombre,
                "autor": autor,
                "licencia": licencia,
                "licencia_url": licencia_url,
                "fuente": info.get("descriptionurl", ""),
                "archivo_url": info.get("url", "")
            })

            print("FOTO:", nombre, licencia)

        except Exception as error:
            print("Imagen descartada:", error)

        if len(resultados) >= cantidad:
            break

    if len(resultados) < cantidad:
        raise RuntimeError(
            f"Se necesitan {cantidad} fotos autorizadas. "
            f"Encontradas: {len(resultados)}. "
            "No se sustituiran por fondos genericos."
        )

    return resultados

def encuadre(imagen, ancho, alto):
    return ImageOps.fit(
        imagen,
        (ancho, alto),
        method=Image.Resampling.LANCZOS
    )

def texto(d, contenido, x, y, ancho,
          size=90, color="white", bold=True):

    f = fuente(size, bold)
    palabras = contenido.split()
    lineas = []
    linea = ""

    for palabra in palabras:
        nueva = (linea + " " + palabra).strip()

        if d.textlength(nueva, font=f) <= ancho:
            linea = nueva
        else:
            if linea:
                lineas.append(linea)
            linea = palabra

    if linea:
        lineas.append(linea)

    for linea in lineas:
        d.text((x, y), linea, font=f, fill=color)
        y += int(size * 1.22)

    return y

def degradado(imagen, inicio=650, fuerza=235):
    capa = Image.new("RGBA", imagen.size)
    d = ImageDraw.Draw(capa)

    for y in range(inicio, imagen.height):
        p = (y - inicio) / max(1, imagen.height - inicio)
        alpha = int(fuerza * p ** 1.4)
        d.line((0, y, imagen.width, y), fill=(0, 0, 0, alpha))

    return Image.alpha_composite(
        imagen.convert("RGBA"), capa
    ).convert("RGB")

def marca(d, oscuro=False):
    d.rounded_rectangle(
        (64, 80, 150, 166),
        radius=18,
        fill="#B9FF46"
    )
    d.text((82, 87), "N", font=fuente(56), fill="#101510")
    d.text(
        (174, 101),
        "NOVA NEWS",
        font=fuente(35),
        fill="#141414" if oscuro else "#FFFFFF"
    )

def pie(d, oscuro=False):
    color = "#555555" if oscuro else "#D5D5D5"
    d.text(
        (65, 1710),
        "NOVA / VEMOS NOTICIAS",
        font=fuente(24),
        fill=color
    )
    d.line((65, 1760, 1015, 1760), fill=color, width=2)
    d.text(
        (65, 1785),
        "LABORATORIO VISUAL - NO PUBLICAR",
        font=fuente(22, False),
        fill=color
    )

def cinema(fotos, titular):
    img = encuadre(fotos[0], W, H)
    img = ImageEnhance.Color(img).enhance(0.82)
    img = ImageEnhance.Contrast(img).enhance(1.15)
    img = degradado(img, 580, 255)

    d = ImageDraw.Draw(img)
    marca(d)
    d.rectangle((65, 1120, 180, 1130), fill="#B9FF46")
    d.text((65, 1160), "NOVA DOCUMENTA",
           font=fuente(32), fill="#B9FF46")

    texto(d, titular.upper(), 65, 1230, 940, 88)
    pie(d)
    return img

def editorial(fotos, titular):
    img = Image.new("RGB", (W, H), "#F1EFE8")
    img.paste(encuadre(fotos[0], 950, 850), (65, 260))

    d = ImageDraw.Draw(img)
    marca(d, True)

    d.text((65, 1160), "CULTURA / TERRITORIO",
           font=fuente(30), fill="#537B26")

    texto(d, titular, 65, 1240, 950, 86, "#151515")
    pie(d, True)
    return img

def collage(fotos, titular):
    img = Image.new("RGB", (W, H), "#151A16")
    d = ImageDraw.Draw(img)

    for x in range(0, W, 45):
        d.line((x, 200, x, 1600), fill="#252E26")

    for y in range(200, 1600, 45):
        d.line((0, y, W, y), fill="#252E26")

    a = encuadre(fotos[0], 760, 660)
    b = encuadre(fotos[1], 480, 470)
    c = encuadre(fotos[2], 440, 390)

    img.paste(a, (60, 250))
    img.paste(b, (535, 680))
    img.paste(c, (65, 925))

    d = ImageDraw.Draw(img)
    marca(d)

    d.rectangle((65, 1370, 1015, 1645), fill="#B9FF46")
    texto(d, titular.upper(), 95, 1400, 890, 64, "#101510")

    pie(d)
    return img

def impacto(fotos, titular):
    img = Image.new("RGB", (W, H), "#B9FF46")
    foto = encuadre(fotos[0], W, 1120)

    mascara = Image.new("L", foto.size)
    md = ImageDraw.Draw(mascara)
    md.polygon(
        [(0, 0), (1080, 0), (1080, 880), (0, 1120)],
        fill=255
    )

    img.paste(foto, (0, 230), mascara)

    d = ImageDraw.Draw(img)
    marca(d, True)

    d.polygon(
        [(0, 1340), (1080, 1100),
         (1080, 1650), (0, 1650)],
        fill="#101510"
    )

    texto(d, titular.upper(), 65, 1370, 950, 75)
    pie(d, True)
    return img

def documental(fotos, titular):
    img = Image.new("RGB", (W, H), "#0D1013")

    for i, foto in enumerate(fotos[:3]):
        recorte = encuadre(foto, 950, 365)
        recorte = ImageEnhance.Color(recorte).enhance(0.65)
        img.paste(recorte, (65, 235 + i * 390))

    d = ImageDraw.Draw(img)
    marca(d)

    for i in range(3):
        y = 250 + i * 390
        d.rectangle((80, y, 155, y + 48), fill="#101510")
        d.text((90, y + 5), f"0{i+1}",
               font=fuente(30), fill="#B9FF46")

    texto(d, titular, 65, 1440, 950, 68)
    pie(d)
    return img

def duotono(fotos, titular):
    base = encuadre(fotos[0], W, H)
    gris = ImageOps.grayscale(base)

    img = ImageOps.colorize(
        gris,
        black="#081C19",
        white="#A5E8BA"
    )

    img = degradado(img, 750, 250)

    d = ImageDraw.Draw(img)
    marca(d)

    d.ellipse((90, 260, 990, 1160),
              outline="#B9FF46", width=5)

    d.rectangle((65, 1210, 1015, 1650), fill="#0A201A")

    d.text((95, 1250), "NOVA / PERSPECTIVA",
           font=fuente(28), fill="#B9FF46")

    texto(d, titular.upper(), 95, 1320, 890, 76)
    pie(d)
    return img

MOTORES = {
    "cinema": cinema,
    "editorial": editorial,
    "collage": collage,
    "impacto": impacto,
    "documental": documental,
    "duotono": duotono
}

def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--consulta", default="Arica Chile")
    parser.add_argument(
        "--titular",
        default="Arica, entre el desierto y el mar"
    )
    args = parser.parse_args()

    OUT.mkdir(parents=True, exist_ok=True)

    recursos = buscar_fotos(args.consulta, 3)
    fotos = [r["imagen"] for r in recursos]

    creditos = []

    for i, recurso in enumerate(recursos):
        archivo = f"foto_{i+1}.jpg"
        recurso["imagen"].save(OUT / archivo, quality=95)

        registro = {
            k: v for k, v in recurso.items()
            if k != "imagen"
        }

        registro["archivo"] = archivo
        creditos.append(registro)

    previews = []

    for estilo in ESTILOS:
        imagen = MOTORES[estilo](fotos, args.titular)
        archivo = OUT / f"{estilo}.jpg"
        imagen.save(archivo, quality=94)
        previews.append(imagen)
        print("COMPOSICION CREADA:", estilo)

    contacto = Image.new("RGB", (1080, 1340), "#101510")
    d = ImageDraw.Draw(contacto)

    for i, imagen in enumerate(previews):
        x = 15 + (i % 3) * 355
        y = 15 + (i // 3) * 665

        miniatura = imagen.resize(
            (340, 604),
            Image.Resampling.LANCZOS
        )

        contacto.paste(miniatura, (x, y))

        d.text(
            (x + 5, y + 615),
            ESTILOS[i].upper(),
            font=fuente(25),
            fill="#B9FF46"
        )

    contacto.save(OUT / "comparativa.jpg", quality=95)

    manifiesto = {
        "sistema": "NOVA VISUAL LAB",
        "consulta": args.consulta,
        "titular": args.titular,
        "resolucion": "1080x1920",
        "estilos": ESTILOS,
        "fotografias": creditos,
        "revision_editorial": "pendiente",
        "publicacion_autorizada": False
    }

    (OUT / "manifiesto.json").write_text(
        json.dumps(manifiesto, ensure_ascii=False, indent=2),
        encoding="utf-8"
    )

    print("NOVA VISUAL LAB COMPLETADO")

if __name__ == "__main__":
    main()
