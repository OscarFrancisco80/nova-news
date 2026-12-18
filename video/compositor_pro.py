
"""NOVA COMPOSITOR PRO 3.0
Composicion editorial, tipografia y fotografia.
"""

from PIL import Image, ImageDraw, ImageOps
import math


W, H = 1080, 1920

MARGEN = 84
ANCHO = 860

COLORES = {
    "fondo": (10, 14, 12),
    "texto": (245, 247, 244),
    "secundario": (168, 180, 172),
    "acento": (185, 255, 70),
    "panel": (22, 29, 25)
}

ZONAS = {
    "marca": (84, 130, 944, 235),
    "visual": (84, 285, 944, 930),
    "titular": (84, 1000, 944, 1270),
    "subtitulo": (84, 1320, 944, 1500),
    "pie": (84, 1540, 944, 1600)
}


def ease(p):
    p = max(0.0, min(1.0, p))
    return p*p*(3-2*p)


def dividir_texto(texto, fuente, ancho):
    lineas = []
    actual = ""

    for palabra in texto.split():
        prueba = (
            actual + " " + palabra
        ).strip()

        if fuente.getlength(prueba) <= ancho:
            actual = prueba
        else:
            if actual:
                lineas.append(actual)
            actual = ""

            for letra in palabra:
                if fuente.getlength(
                    actual + letra
                ) > ancho:
                    lineas.append(actual)
                    actual = letra
                else:
                    actual += letra

    if actual:
        lineas.append(actual)

    return lineas


def ajustar_tipografia(
    texto, crear_fuente, ancho, alto,
    maximo=96, minimo=32
):
    for tam in range(maximo, minimo-1, -2):
        fuente = crear_fuente(tam)

        lineas = dividir_texto(
            texto, fuente, ancho
        )

        paso = int(tam * 1.20)

        if len(lineas) * paso <= alto:
            return fuente, lineas, paso

    raise ValueError(
        "Texto demasiado largo para la zona."
    )


def texto_en_zona(
    d, texto, zona, crear_fuente,
    color, maximo=96, minimo=32,
    progreso=1
):
    x0, y0, x1, y1 = zona

    fuente, lineas, paso = ajustar_tipografia(
        texto, crear_fuente,
        x1-x0-12, y1-y0,
        maximo, minimo
    )

    p = ease(progreso)
    desplazamiento = int(12*(1-p))

    for i, linea in enumerate(lineas):
        d.text(
            (x0+desplazamiento, y0+i*paso),
            linea,
            font=fuente,
            fill=color,
            anchor="lt"
        )


def fotografia(
    imagen, ancho, alto, progreso=0
):
    imagen = imagen.convert("RGB")

    p = ease(progreso)

    escala = max(
        ancho/imagen.width,
        alto/imagen.height
    ) * (1.03 + .09*p)

    nw = max(ancho, int(imagen.width*escala))
    nh = max(alto, int(imagen.height*escala))

    imagen = imagen.resize(
        (nw, nh), Image.Resampling.LANCZOS
    )

    x = int((nw-ancho)*(.35+.30*p))
    y = int((nh-alto)*.5)

    return imagen.crop(
        (x, y, x+ancho, y+alto)
    )


class Compositor:

    def __init__(self, fuente, acento=None):
        self.fuente = fuente
        self.c = COLORES.copy()

        if acento:
            self.c["acento"] = acento

    def lienzo(self):
        return Image.new(
            "RGB", (W, H), self.c["fondo"]
        )

    def marca(self, img, categoria=""):
        d = ImageDraw.Draw(img)

        d.rounded_rectangle(
            (84, 130, 154, 200),
            radius=8,
            fill=self.c["acento"]
        )

        d.text(
            (119, 165), "N",
            font=self.fuente("bold", 48),
            fill=self.c["fondo"],
            anchor="mm"
        )

        d.text(
            (174, 133), "NOVA NEWS",
            font=self.fuente("bold", 38),
            fill=self.c["texto"]
        )

        d.text(
            (176, 183), "VEMOS NOTICIAS",
            font=self.fuente("reg", 23),
            fill=self.c["secundario"]
        )

        d.line(
            (84, 235, 944, 235),
            fill=(55, 65, 59), width=2
        )

    def visual(
        self, img, recurso,
        progreso=0, credito=""
    ):
        x0, y0, x1, y1 = ZONAS["visual"]

        foto = fotografia(
            recurso, x1-x0, y1-y0, progreso
        )

        mascara = Image.new("L", foto.size, 0)

        ImageDraw.Draw(mascara).rounded_rectangle(
            (0, 0, foto.width-1, foto.height-1),
            radius=18, fill=255
        )

        img.paste(foto, (x0, y0), mascara)

        if credito:
            d = ImageDraw.Draw(img)
            d.rectangle(
                (x0+10, y1-65, x1-10, y1-10),
                fill=self.c["fondo"]
            )

            texto_en_zona(
                d, credito,
                (x0+22, y1-58, x1-22, y1-15),
                lambda s: self.fuente("reg", s),
                self.c["secundario"],
                maximo=26, minimo=18
            )

    def titular(
        self, img, texto, categoria="",
        progreso=1
    ):
        d = ImageDraw.Draw(img)

        d.text(
            (84, 960), categoria.upper(),
            font=self.fuente("semi", 27),
            fill=self.c["acento"]
        )

        texto_en_zona(
            d, texto, ZONAS["titular"],
            lambda s: self.fuente("bold", s),
            self.c["texto"],
            maximo=96, minimo=34,
            progreso=progreso
        )

        d.rectangle(
            (84, 1288, 210, 1295),
            fill=self.c["acento"]
        )

    def subtitulo(self, img, texto):
        d = ImageDraw.Draw(img)

        d.rounded_rectangle(
            ZONAS["subtitulo"],
            radius=16,
            fill=self.c["panel"]
        )

        texto_en_zona(
            d, texto,
            (108, 1344, 920, 1476),
            lambda s: self.fuente("semi", s),
            self.c["texto"],
            maximo=46, minimo=28
        )

    def pie(self, img, progreso=0):
        d = ImageDraw.Draw(img)

        p = max(0, min(1, progreso))

        d.rectangle(
            (84, 1540, 944, 1545),
            fill=(50, 62, 54)
        )

        d.rectangle(
            (84, 1540, 84+int(860*p), 1545),
            fill=self.c["acento"]
        )

        d.text(
            (84, 1570), "NOVANEWS.CL",
            font=self.fuente("semi", 25),
            fill=self.c["secundario"]
        )

    def componer(
        self, titular, subtitulo,
        recurso, categoria="",
        credito="", progreso=0
    ):
        img = self.lienzo()

        self.marca(img, categoria)

        if recurso is not None:
            self.visual(
                img, recurso, progreso, credito
            )

        self.titular(
            img, titular, categoria,
            min(1, progreso*5)
        )

        if subtitulo:
            self.subtitulo(img, subtitulo)

        self.pie(img, progreso)

        return img
