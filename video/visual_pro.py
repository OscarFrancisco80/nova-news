"""NOVA VISUAL PRO
Recorte fotografico y composicion por capas.
"""

import io
from functools import lru_cache

from PIL import (
    Image, ImageOps, ImageFilter,
    ImageEnhance
)


@lru_cache(maxsize=1)
def modelo_recorte():
    from rembg import new_session
    return new_session("isnet-general-use")


def recortar_protagonista(imagen):
    from rembg import remove

    original = imagen.convert("RGB")
    original.thumbnail((1600, 1600))

    resultado = remove(
        original,
        session=modelo_recorte(),
        alpha_matting=True,
        alpha_matting_foreground_threshold=240,
        alpha_matting_background_threshold=10,
        alpha_matting_erode_size=5
    )

    if isinstance(resultado, bytes):
        resultado = Image.open(
            io.BytesIO(resultado)
        )

    resultado = resultado.convert("RGBA")

    caja = resultado.getbbox()

    if caja is None:
        raise ValueError(
            "No se detecto un protagonista."
        )

    return resultado.crop(caja)


def preparar_fotografia(imagen, perfil="signal"):
    imagen = imagen.convert("RGB")

    ajustes = {
        "cinema": (1.12, .82, .96),
        "signal": (1.10, 1.04, 1.00),
        "sport": (1.18, 1.12, 1.00),
        "culture": (1.08, 1.18, 1.02),
        "human": (1.02, .95, 1.02),
        "editorial": (1.06, .92, 1.00),
        "retro": (1.05, .65, .98),
        "comic": (1.20, 1.15, 1.00)
    }

    contraste, color, brillo = ajustes.get(
        perfil, (1.04, 1.0, 1.0)
    )

    imagen = ImageEnhance.Contrast(
        imagen
    ).enhance(contraste)

    imagen = ImageEnhance.Color(
        imagen
    ).enhance(color)

    imagen = ImageEnhance.Brightness(
        imagen
    ).enhance(brillo)

    return imagen


def fondo_cinematografico(
    imagen, ancho, alto, desenfoque=22
):
    fondo = ImageOps.fit(
        imagen.convert("RGB"),
        (ancho, alto),
        method=Image.Resampling.LANCZOS
    )

    fondo = fondo.filter(
        ImageFilter.GaussianBlur(desenfoque)
    )

    fondo = ImageEnhance.Brightness(
        fondo
    ).enhance(.55)

    return fondo.convert("RGBA")


def sombra_protagonista(
    sujeto, radio=18, intensidad=.55
):
    sujeto = sujeto.convert("RGBA")

    alpha = sujeto.getchannel("A")

    alpha = alpha.point(
        lambda x: int(x * intensidad)
    )

    sombra = Image.new(
        "RGBA", sujeto.size, (0, 0, 0, 0)
    )

    sombra.putalpha(alpha)

    return sombra.filter(
        ImageFilter.GaussianBlur(radio)
    )


def componer_capas(
    fondo, sujeto, progreso=0,
    escala=.90, posicion=.55
):
    fondo = fondo.convert("RGBA").copy()
    sujeto = sujeto.convert("RGBA")

    w, h = fondo.size
    p = max(0, min(1, progreso))

    p = p*p*(3-2*p)

    factor = min(
        w*escala/sujeto.width,
        h*.88/sujeto.height
    )

    factor *= .96 + .08*p

    nw = max(1, int(sujeto.width*factor))
    nh = max(1, int(sujeto.height*factor))

    sujeto = sujeto.resize(
        (nw, nh), Image.Resampling.LANCZOS
    )

    x = int(
        w*posicion - nw/2 + (p-.5)*25
    )

    y = h-nh-int(h*.04)

    sombra = sombra_protagonista(sujeto)

    fondo.alpha_composite(
        sombra, dest=(x+14, y+12)
    )

    fondo.alpha_composite(
        sujeto, dest=(x, y)
    )

    return fondo.convert("RGB")


class VisualPro:

    def __init__(self, imagen, perfil="signal"):
        self.perfil = perfil

        self.original = imagen.convert("RGB")

        self.imagen = preparar_fotografia(
            self.original, perfil
        )

        self.sujeto = None
        self.fondos = {}

    def preparar_recorte(self):
        if self.sujeto is None:
            self.sujeto = recortar_protagonista(
                self.imagen
            )

        return self.sujeto

    def cuadro(
        self, ancho, alto,
        progreso=0, recorte=False
    ):
        if not recorte:
            p = max(0, min(1, progreso))

            foto = ImageOps.fit(
                self.imagen,
                (
                    int(ancho*(1.02+.08*p)),
                    int(alto*(1.02+.08*p))
                ),
                method=Image.Resampling.LANCZOS
            )

            x = (foto.width-ancho)//2
            y = (foto.height-alto)//2

            return foto.crop(
                (x, y, x+ancho, y+alto)
            )

        clave = (ancho, alto)

        if clave not in self.fondos:
            self.fondos[clave] = (
                fondo_cinematografico(
                    self.imagen, ancho, alto
                )
            )

        return componer_capas(
            self.fondos[clave],
            self.preparar_recorte(),
            progreso
        )
