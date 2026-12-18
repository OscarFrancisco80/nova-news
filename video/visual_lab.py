import argparse
import html
import io
import json
import re
import time
import hashlib
from pathlib import Path

import requests
from requests.adapters import HTTPAdapter
from urllib3.util.retry import Retry

from PIL import (
    Image,
    ImageDraw,
    ImageFont,
    ImageOps,
    ImageEnhance,
    ImageFilter
)

# =====================================================
# NOVA VISUAL LAB 2.0
# BASE FOTOGRAFICA PARA NOVA STUDIO 100
# =====================================================

W, H = 1080, 1920

OUT = Path("salida_visual_lab")
API = "https://commons.wikimedia.org/w/api.php"

SESSION = requests.Session()

SESSION.headers.update({
    "User-Agent": (
        "NovaNewsVisualLab/2.0 "
        "(https://novanews.cl)"
    ),
    "Accept": "*/*"
})

RETRY = Retry(
    total=2,
    backoff_factor=1,
    status_forcelist=[429, 500, 502, 503, 504],
    respect_retry_after_header=False
)

SESSION.mount(
    "https://",
    HTTPAdapter(max_retries=RETRY)
)

ESTILOS = [
    "cinema",
    "editorial",
    "collage",
    "impacto",
    "documental",
    "duotono"
]

# =====================================================
# UTILIDADES
# =====================================================

def limpiar(texto):
    return html.unescape(
        re.sub(r"<[^>]+>", "", str(texto))
    ).strip()


def fuente(size, bold=True):

    nombre = (
        "DejaVuSans-Bold.ttf"
        if bold else
        "DejaVuSans.ttf"
    )

    ruta = Path(
        "/usr/share/fonts/truetype/dejavu"
    ) / nombre

    if ruta.exists():
        return ImageFont.truetype(str(ruta), size)

    return ImageFont.load_default(size=size)


def guardar_json(archivo, datos):

    OUT.mkdir(parents=True, exist_ok=True)

    (OUT / archivo).write_text(
        json.dumps(
            datos,
            ensure_ascii=False,
            indent=2
        ),
        encoding="utf-8"
    )


# =====================================================
# BUSCADOR FOTOGRAFICO AVANZADO
# =====================================================

def buscar_fotos(consulta, cantidad=3):

    OUT.mkdir(parents=True, exist_ok=True)

    resultados = []
    revisados = set()
    huellas = set()
    diagnostico = []

    inicio = time.monotonic()

    def registrar(nombre, estado):

        diagnostico.append({
            "archivo": nombre,
            "estado": estado
        })

        print(nombre, estado, flush=True)

    def guardar_diagnostico():

        guardar_json(
            "diagnostico_imagenes.json",
            {
                "consulta": consulta,
                "revisadas": len(revisados),
                "aceptadas": len(resultados),
                "detalle": diagnostico
            }
        )

    def consultar(api, parametros):

        if time.monotonic() - inicio > 240:
            raise RuntimeError(
                "Tiempo maximo de busqueda alcanzado"
            )

        parametros = {
            **parametros,
            "action": "query",
            "format": "json",
            "formatversion": 2
        }

        r = SESSION.get(
            api,
            params=parametros,
            timeout=(10, 25)
        )

        r.raise_for_status()

        datos = r.json()

        if "error" in datos:
            raise RuntimeError(str(datos["error"]))

        if "warnings" in datos:
            registrar(
                "API",
                str(datos["warnings"])
            )

        return datos

    def obtener_paginas(datos):

        paginas = datos.get(
            "query", {}
        ).get("pages", [])

        if isinstance(paginas, dict):
            paginas = list(paginas.values())

        return sorted(
            paginas,
            key=lambda p: p.get("index", 999)
        )

    def evaluar(paginas):

        for pagina in paginas:

            if len(resultados) >= cantidad:
                return

            if time.monotonic() - inicio > 240:
                return

            nombre = pagina.get("title", "")

            if not nombre or nombre in revisados:
                continue

            revisados.add(nombre)

            infos = pagina.get("imageinfo", [])

            if not infos:
                registrar(nombre, "Sin metadatos")
                continue

            info = infos[0]

            meta = info.get("extmetadata", {})

            def dato(clave):
                return limpiar(
                    meta.get(clave, {}).get(
                        "value", ""
                    )
                )

            licencia = dato("LicenseShortName")
            autor = dato("Artist")
            licencia_url = dato("LicenseUrl")
            descripcion = dato("ImageDescription")
            credito = dato("Credit")

            normal = licencia.upper().strip()

            permitida = bool(
                re.fullmatch(
                    r"CC BY(?:-SA)?"
                    r"(?: \d+(?:\.\d+)?)?",
                    normal
                )
            ) or normal in (
                "CC0",
                "CC0 1.0",
                "PUBLIC DOMAIN",
                "PDM"
            )

            if not permitida:

                registrar(
                    nombre,
                    "Licencia descartada: " + licencia
                )

                continue

            if normal.startswith("CC BY") and (
                not autor or not licencia_url
            ):

                registrar(
                    nombre,
                    "Atribucion incompleta"
                )

                continue

            if info.get("mime") not in (
                "image/jpeg",
                "image/png",
                "image/webp"
            ):

                registrar(
                    nombre,
                    "Formato descartado"
                )

                continue

            if info.get("width", 0) < 800:

                registrar(
                    nombre,
                    "Ancho insuficiente"
                )

                continue

            if info.get("height", 0) < 500:

                registrar(
                    nombre,
                    "Alto insuficiente"
                )

                continue

            urls = list(
                dict.fromkeys(
                    filter(
                        None,
                        [
                            info.get("thumburl"),
                            info.get("url")
                        ]
                    )
                )
            )

            imagen = None

            for url in urls:

                try:

                    r = SESSION.get(
                        url,
                        timeout=(10, 30),
                        stream=True
                    )

                    with r:

                        r.raise_for_status()

                        contenido = bytearray()

                        for bloque in r.iter_content(
                            chunk_size=65536
                        ):

                            contenido.extend(bloque)

                            if len(contenido) > 30000000:
                                raise RuntimeError(
                                    "Archivo demasiado grande"
                                )

                    with Image.open(
                        io.BytesIO(contenido)
                    ) as original:

                        imagen = ImageOps.exif_transpose(
                            original
                        ).convert("RGB")

                    imagen.thumbnail(
                        (2400, 2400),
                        Image.Resampling.LANCZOS
                    )

                    if (
                        imagen.width < 800
                        or imagen.height < 500
                    ):

                        imagen = None
                        continue

                    break

                except Exception as error:

                    imagen = None

                    registrar(
                        nombre,
                        "Descarga: " + str(error)
                    )

            if imagen is None:
                continue

            miniatura = imagen.resize((64, 64))

            huella = hashlib.sha256(
                miniatura.tobytes()
            ).hexdigest()

            if huella in huellas:

                registrar(
                    nombre,
                    "Imagen duplicada"
                )

                continue

            huellas.add(huella)

            resultados.append({
                "imagen": imagen,
                "titulo": nombre,
                "autor": autor,
                "licencia": licencia,
                "licencia_url": licencia_url,
                "descripcion": descripcion,
                "credito_original": credito,
                "fuente": info.get(
                    "descriptionurl", ""
                ),
                "archivo_url": info.get(
                    "url", ""
                ),
                "modificaciones": (
                    "Recorte y tratamiento grafico"
                ),
                "pertinencia_editorial": "pendiente"
            })

            registrar(
                nombre,
                "ACEPTADA: " + licencia
            )

            guardar_diagnostico()

            time.sleep(0.5)

    base = {
        "prop": "imageinfo",
        "iiprop": "url|extmetadata|size|mime",
        "iiurlwidth": 1600
    }

    terminos = [consulta]

    if "arica" in consulta.lower():

        terminos.extend([
            "Arica",
            "Morro de Arica",
            "Arica Chile coast",
            "Valle de Azapa"
        ])

    terminos = list(dict.fromkeys(terminos))

    # -------------------------------------------------
    # FUENTE 1: WIKIMEDIA COMMONS
    # -------------------------------------------------

    for termino in terminos:

        if len(resultados) >= cantidad:
            break

        if time.monotonic() - inicio > 240:
            break

        continuar = {}

        for numero in range(3):

            if len(resultados) >= cantidad:
                break

            try:

                registrar(
                    "Commons",
                    f"Buscando {termino}, pagina {numero+1}"
                )

                datos = consultar(
                    API,
                    {
                        **base,
                        "generator": "search",
                        "gsrsearch": termino,
                        "gsrnamespace": 6,
                        "gsrlimit": 25,
                        **continuar
                    }
                )

                evaluar(
                    obtener_paginas(datos)
                )

                continuar = datos.get(
                    "continue", {}
                )

                if not continuar:
                    break

            except Exception as error:

                registrar(
                    termino,
                    str(error)
                )

                break

    # -------------------------------------------------
    # FUENTE 2: WIKIPEDIA EN ESPANOL E INGLES
    # -------------------------------------------------

    for idioma in ["es", "en"]:

        if len(resultados) >= cantidad:
            break

        if time.monotonic() - inicio > 240:
            break

        try:

            wiki = (
                f"https://{idioma}.wikipedia.org/w/api.php"
            )

            datos = consultar(
                wiki,
                {
                    "generator": "search",
                    "gsrsearch": consulta,
                    "gsrlimit": 3,
                    "prop": "images",
                    "imlimit": 50
                }
            )

            nombres = []

            for pagina in obtener_paginas(datos):

                for archivo in pagina.get("images", []):

                    nombre = archivo.get("title", "")

                    if nombre.lower().endswith((
                        ".jpg",
                        ".jpeg",
                        ".png",
                        ".webp"
                    )):

                        nombres.append(
                            "File:" + nombre.split(":", 1)[-1]
                        )

            nombres = list(
                dict.fromkeys(nombres)
            )

            for posicion in range(
                0, len(nombres), 20
            ):

                if len(resultados) >= cantidad:
                    break

                datos = consultar(
                    API,
                    {
                        **base,
                        "titles": "|".join(
                            nombres[
                                posicion:posicion + 20
                            ]
                        )
                    }
                )

                evaluar(
                    obtener_paginas(datos)
                )

        except Exception as error:

            registrar(
                "Wikipedia " + idioma,
                str(error)
            )

    # -------------------------------------------------
    # FUENTE 3: CATEGORIAS DE COMMONS
    # -------------------------------------------------

    categorias = [
        consulta.replace(" ", "_")
    ]

    if "arica" in consulta.lower():

        categorias.extend([
            "Arica",
            "Morro_de_Arica",
            "Azapa_Valley"
        ])

    for categoria in dict.fromkeys(categorias):

        if len(resultados) >= cantidad:
            break

        if time.monotonic() - inicio > 240:
            break

        try:

            datos = consultar(
                API,
                {
                    **base,
                    "generator": "categorymembers",
                    "gcmtitle": "Category:" + categoria,
                    "gcmtype": "file",
                    "gcmlimit": 50
                }
            )

            evaluar(
                obtener_paginas(datos)
            )

        except Exception as error:

            registrar(
                categoria,
                str(error)
            )

    guardar_diagnostico()

    if len(resultados) < cantidad:

        raise RuntimeError(
            f"Fotografias requeridas: {cantidad}. "
            f"Encontradas: {len(resultados)}. "
            "Revisar diagnostico_imagenes.json. "
            "No se utilizaran fondos genericos."
        )

    return resultados


# =====================================================
# COMPOSICION GRAFICA
# =====================================================

def encuadre(imagen, ancho, alto):

    return ImageOps.fit(
        imagen,
        (ancho, alto),
        method=Image.Resampling.LANCZOS
    )


def texto(
    d,
    contenido,
    x,
    y,
    ancho,
    size=90,
    color="white",
    bold=True,
    limite=1650
):

    contenido = " ".join(contenido.split())

    for tamano in range(size, 23, -2):

        f = fuente(tamano, bold)

        palabras = contenido.split()
        lineas = []
        linea = ""

        for palabra in palabras:

            if d.textlength(palabra, font=f) > ancho:

                if linea:
                    lineas.append(linea)
                    linea = ""

                parte = ""

                for letra in palabra:

                    nueva = parte + letra

                    if d.textlength(nueva, font=f) > ancho:
                        lineas.append(parte)
                        parte = letra
                    else:
                        parte = nueva

                linea = parte
                continue

            nueva = (linea + " " + palabra).strip()

            if d.textlength(nueva, font=f) <= ancho:

                linea = nueva

            else:

                if linea:
                    lineas.append(linea)

                linea = palabra

        if linea:
            lineas.append(linea)

        paso = int(tamano * 1.22)

        if y + len(lineas) * paso <= limite:

            for linea in lineas:

                d.text(
                    (x, y),
                    linea,
                    font=f,
                    fill=color
                )

                y += paso

            return y

    raise ValueError(
        "Titular demasiado largo para la composicion"
    )


def degradado(imagen, inicio=650, fuerza=235):

    capa = Image.new(
        "RGBA",
        imagen.size
    )

    d = ImageDraw.Draw(capa)

    for y in range(inicio, imagen.height):

        p = (
            (y - inicio)
            / max(1, imagen.height - inicio)
        )

        alpha = int(fuerza * p ** 1.4)

        d.line(
            (0, y, imagen.width, y),
            fill=(0, 0, 0, alpha)
        )

    return Image.alpha_composite(
        imagen.convert("RGBA"),
        capa
    ).convert("RGB")


def marca(d, oscuro=False):

    d.rounded_rectangle(
        (64, 80, 150, 166),
        radius=18,
        fill="#B9FF46"
    )

    d.text(
        (82, 87),
        "N",
        font=fuente(56),
        fill="#101510"
    )

    d.text(
        (174, 101),
        "NOVA NEWS",
        font=fuente(35),
        fill=(
            "#141414"
            if oscuro else
            "#FFFFFF"
        )
    )


def pie(d, oscuro=False):

    color = (
        "#555555"
        if oscuro else
        "#D5D5D5"
    )

    d.text(
        (65, 1710),
        "NOVA / VEMOS NOTICIAS",
        font=fuente(24),
        fill=color
    )

    d.line(
        (65, 1760, 1015, 1760),
        fill=color,
        width=2
    )

    d.text(
        (65, 1785),
        "LABORATORIO VISUAL - NO PUBLICAR",
        font=fuente(22, False),
        fill=color
    )


# =====================================================
# ESTILO 01: CINEMATOGRAFICO
# =====================================================

def cinema(fotos, titular):

    img = encuadre(fotos[0], W, H)

    img = ImageEnhance.Color(
        img
    ).enhance(0.82)

    img = ImageEnhance.Contrast(
        img
    ).enhance(1.15)

    img = degradado(img, 580, 255)

    d = ImageDraw.Draw(img)

    marca(d)

    d.rectangle(
        (65, 1120, 180, 1130),
        fill="#B9FF46"
    )

    d.text(
        (65, 1160),
        "NOVA DOCUMENTA",
        font=fuente(32),
        fill="#B9FF46"
    )

    texto(
        d,
        titular.upper(),
        65, 1230, 940, 88
    )

    pie(d)

    return img


# =====================================================
# ESTILO 02: EDITORIAL
# =====================================================

def editorial(fotos, titular):

    img = Image.new(
        "RGB",
        (W, H),
        "#F1EFE8"
    )

    img.paste(
        encuadre(fotos[0], 950, 850),
        (65, 260)
    )

    d = ImageDraw.Draw(img)

    marca(d, True)

    d.text(
        (65, 1160),
        "NOVA / REPORTAJE",
        font=fuente(30),
        fill="#537B26"
    )

    texto(
        d,
        titular,
        65, 1240, 950, 86,
        "#151515"
    )

    pie(d, True)

    return img


# =====================================================
# ESTILO 03: COLLAGE FOTOGRAFICO
# =====================================================

def collage(fotos, titular):

    img = Image.new(
        "RGB",
        (W, H),
        "#151A16"
    )

    d = ImageDraw.Draw(img)

    for x in range(0, W, 45):

        d.line(
            (x, 200, x, 1600),
            fill="#252E26"
        )

    for y in range(200, 1600, 45):

        d.line(
            (0, y, W, y),
            fill="#252E26"
        )

    a = encuadre(fotos[0], 760, 660)
    b = encuadre(fotos[1], 480, 470)
    c = encuadre(fotos[2], 440, 390)

    img.paste(a, (60, 250))
    img.paste(b, (535, 680))
    img.paste(c, (65, 925))

    d = ImageDraw.Draw(img)

    marca(d)

    d.rectangle(
        (65, 1370, 1015, 1645),
        fill="#B9FF46"
    )

    texto(
        d,
        titular.upper(),
        95, 1400, 890, 64,
        "#101510",
        limite=1630
    )

    pie(d)

    return img


# =====================================================
# ESTILO 04: IMPACTO
# =====================================================

def impacto(fotos, titular):

    img = Image.new(
        "RGB",
        (W, H),
        "#B9FF46"
    )

    foto = encuadre(
        fotos[0],
        W,
        1120
    )

    mascara = Image.new(
        "L",
        foto.size
    )

    md = ImageDraw.Draw(mascara)

    md.polygon(
        [
            (0, 0),
            (1080, 0),
            (1080, 880),
            (0, 1120)
        ],
        fill=255
    )

    img.paste(
        foto,
        (0, 230),
        mascara
    )

    d = ImageDraw.Draw(img)

    marca(d, True)

    d.polygon(
        [
            (0, 1340),
            (1080, 1100),
            (1080, 1650),
            (0, 1650)
        ],
        fill="#101510"
    )

    texto(
        d,
        titular.upper(),
        65, 1370, 950, 75,
        limite=1630
    )

    pie(d, True)

    return img


# =====================================================
# ESTILO 05: DOCUMENTAL
# =====================================================

def documental(fotos, titular):

    img = Image.new(
        "RGB",
        (W, H),
        "#0D1013"
    )

    for i, foto in enumerate(fotos[:3]):

        recorte = encuadre(
            foto,
            950,
            365
        )

        recorte = ImageEnhance.Color(
            recorte
        ).enhance(0.65)

        img.paste(
            recorte,
            (65, 235 + i * 390)
        )

    d = ImageDraw.Draw(img)

    marca(d)

    for i in range(3):

        y = 250 + i * 390

        d.rectangle(
            (80, y, 155, y + 48),
            fill="#101510"
        )

        d.text(
            (90, y + 5),
            f"0{i+1}",
            font=fuente(30),
            fill="#B9FF46"
        )

    texto(
        d,
        titular,
        65, 1440, 950, 68
    )

    pie(d)

    return img


# =====================================================
# ESTILO 06: DUOTONO
# =====================================================

def duotono(fotos, titular):

    base = encuadre(
        fotos[0],
        W,
        H
    )

    gris = ImageOps.grayscale(base)

    img = ImageOps.colorize(
        gris,
        black="#081C19",
        white="#A5E8BA"
    )

    img = degradado(img, 750, 250)

    d = ImageDraw.Draw(img)

    marca(d)

    d.ellipse(
        (90, 260, 990, 1160),
        outline="#B9FF46",
        width=5
    )

    d.rectangle(
        (65, 1210, 1015, 1650),
        fill="#0A201A"
    )

    d.text(
        (95, 1250),
        "NOVA / PERSPECTIVA",
        font=fuente(28),
        fill="#B9FF46"
    )

    texto(
        d,
        titular.upper(),
        95, 1320, 890, 76,
        limite=1630
    )

    pie(d)

    return img


# =====================================================
# REGISTRO DE MOTORES VISUALES
# =====================================================

MOTORES = {
    "cinema": cinema,
    "editorial": editorial,
    "collage": collage,
    "impacto": impacto,
    "documental": documental,
    "duotono": duotono
}


# =====================================================
# PRODUCCION Y CONTROL EDITORIAL
# =====================================================

def main():

    parser = argparse.ArgumentParser()

    parser.add_argument(
        "--consulta",
        default="Arica Chile"
    )

    parser.add_argument(
        "--titular",
        default="Arica, entre el desierto y el mar"
    )

    args = parser.parse_args()

    OUT.mkdir(
        parents=True,
        exist_ok=True
    )

    print(
        "NOVA VISUAL LAB 2.0",
        flush=True
    )

    print(
        "Buscando fotografias:",
        args.consulta,
        flush=True
    )

    recursos = buscar_fotos(
        args.consulta,
        3
    )

    fotos = [
        recurso["imagen"]
        for recurso in recursos
    ]

    creditos = []

    for i, recurso in enumerate(recursos):

        archivo = f"foto_{i+1}.jpg"

        recurso["imagen"].save(
            OUT / archivo,
            quality=95
        )

        registro = {
            k: v
            for k, v in recurso.items()
            if k != "imagen"
        }

        registro["archivo"] = archivo

        creditos.append(registro)

    guardar_json(
        "creditos_fotograficos.json",
        creditos
    )

    previews = []

    for estilo in ESTILOS:

        imagen = MOTORES[estilo](
            fotos,
            args.titular
        )

        archivo = OUT / f"{estilo}.jpg"

        imagen.save(
            archivo,
            quality=94
        )

        previews.append(imagen)

        print(
            "COMPOSICION CREADA:",
            estilo,
            flush=True
        )

    # -------------------------------------------------
    # GALERIA COMPARATIVA
    # -------------------------------------------------

    contacto = Image.new(
        "RGB",
        (1080, 1340),
        "#101510"
    )

    d = ImageDraw.Draw(contacto)

    for i, imagen in enumerate(previews):

        x = 15 + (i % 3) * 355
        y = 15 + (i // 3) * 665

        miniatura = imagen.resize(
            (340, 604),
            Image.Resampling.LANCZOS
        )

        contacto.paste(
            miniatura,
            (x, y)
        )

        d.text(
            (x + 5, y + 615),
            ESTILOS[i].upper(),
            font=fuente(25),
            fill="#B9FF46"
        )

    contacto.save(
        OUT / "comparativa.jpg",
        quality=95
    )

    # -------------------------------------------------
    # MANIFIESTO EDITORIAL
    # -------------------------------------------------

    manifiesto = {
        "sistema": "NOVA VISUAL LAB",
        "version": "2.0",
        "proyecto": "NOVA STUDIO 100",
        "consulta": args.consulta,
        "titular": args.titular,
        "resolucion": "1080x1920",
        "estilos": ESTILOS,
        "total_estilos": len(ESTILOS),
        "objetivo_estilos": 100,
        "fotografias": creditos,
        "revision_editorial": "pendiente",
        "publicacion_autorizada": False
    }

    guardar_json(
        "manifiesto.json",
        manifiesto
    )

    print(
        "NOVA VISUAL LAB COMPLETADO",
        flush=True
    )


if __name__ == "__main__":
    main()
