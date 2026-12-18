"""NOVA MOTION - Composicion visual independiente."""

import math
from functools import lru_cache

import numpy as np
from PIL import Image, ImageDraw, ImageFilter


PALETAS = {
    "signal": (185, 255, 70),
    "cinema": (224, 190, 126),
    "data": (78, 232, 200),
    "world": (100, 165, 255),
    "sport": (255, 160, 55),
    "culture": (205, 140, 255),
    "live": (255, 68, 65),
    "explainer": (110, 210, 255),
}


def suavizar(x):
    x = max(0.0, min(1.0, x))
    return x * x * (3 - 2 * x)


@lru_cache(maxsize=24)
def fondo_base(w, h, perfil):
    color = PALETAS.get(perfil, PALETAS["signal"])
    y, x = np.mgrid[0:h, 0:w]
    distancia = (
        ((x / w - .78) / .7) ** 2
        + ((y / h - .30) / .6) ** 2
    )
    luz = np.exp(-distancia * 4)

    fondo = np.zeros((h, w, 3), dtype=np.float32)

    for canal in range(3):
        fondo[:, :, canal] = (
            8 + luz * color[canal] * .16
        )

    return Image.fromarray(
        np.clip(fondo, 0, 255).astype(np.uint8)
    )


def fondo_animado(w, h, t, perfil="signal"):
    color = PALETAS.get(perfil, PALETAS["signal"])
    base = fondo_base(w, h, perfil).copy().convert("RGBA")

    capa = Image.new("RGBA", (w, h))
    d = ImageDraw.Draw(capa)

    # Reticula diagonal en perspectiva.
    paso = max(20, int(w / 12))
    avance = int(t * 18) % paso

    for y in range(-h, h * 2, paso):
        d.line(
            [(0, y + avance),
             (w, y + avance - h * .18)],
            fill=(*color, 16),
            width=1
        )

    # Orbitas animadas.
    cx = w * .76
    cy = h * .30

    for i in range(5):
        r = w * (.12 + i * .055)
        desplazamiento = math.sin(t * .5 + i) * w * .018
        caja = (
            cx - r + desplazamiento,
            cy - r,
            cx + r + desplazamiento,
            cy + r
        )
        angulo = (t * (12 + i * 4) + i * 47) % 360
        d.arc(
            caja,
            start=angulo,
            end=angulo + 245,
            fill=(*color, 65 - i * 9),
            width=max(1, w // 540)
        )

    # Particulas en movimiento.
    for i in range(65):
        px = (i * 137 + t * (8 + i % 11)) % w
        py = (i * 197 - t * (3 + i % 7)) % h
        r = 1 + i % 3
        opacidad = int(
            25 + 65 * abs(math.sin(t + i))
        )
        d.ellipse(
            (px, py, px + r, py + r),
            fill=(*color, opacidad)
        )

    base = Image.alpha_composite(base, capa)

    # Iluminacion ambiental suave.
    brillo = Image.new("RGBA", (w, h))
    b = ImageDraw.Draw(brillo)
    r = w * .22
    bx = w * (.7 + .08 * math.sin(t * .4))
    by = h * .25

    b.ellipse(
        (bx-r, by-r, bx+r, by+r),
        fill=(*color, 25)
    )

    brillo = brillo.filter(
        ImageFilter.GaussianBlur(max(8, w // 12))
    )

    return Image.alpha_composite(
        base, brillo
    ).convert("RGB")


def movimiento_camara(imagen, w, h, progreso):
    p = suavizar(progreso)
    imagen = imagen.convert("RGB")

    escala = max(
        w / imagen.width,
        h / imagen.height
    ) * (1.03 + .12 * p)

    nw = max(w, int(imagen.width * escala))
    nh = max(h, int(imagen.height * escala))

    imagen = imagen.resize(
        (nw, nh), Image.Resampling.LANCZOS
    )

    x = int((nw - w) * (.35 + .30 * p))
    y = int((nh - h) * .5)

    return imagen.crop((x, y, x+w, y+h))


def transicion(anterior, siguiente, progreso):
    p = suavizar(progreso)
    anterior = anterior.convert("RGB")
    siguiente = siguiente.convert("RGB")

    if anterior.size != siguiente.size:
        siguiente = siguiente.resize(anterior.size)

    return Image.blend(anterior, siguiente, p)


def acabado(imagen, t, perfil="signal"):
    imagen = imagen.convert("RGBA")
    w, h = imagen.size
    color = PALETAS.get(perfil, PALETAS["signal"])

    capa = Image.new("RGBA", (w, h))
    d = ImageDraw.Draw(capa)

    margen = int(w * .045)
    largo = int(w * .07)
    grosor = max(2, w // 360)

    # Detalles graficos en esquinas.
    for x, y, sx, sy in [
        (margen, margen, 1, 1),
        (w-margen, margen, -1, 1),
        (margen, h-margen, 1, -1),
        (w-margen, h-margen, -1, -1)
    ]:
        d.line(
            [(x+sx*largo, y), (x, y),
             (x, y+sy*largo)],
            fill=(*color, 120),
            width=grosor
        )

    return Image.alpha_composite(
        imagen, capa
    ).convert("RGB")


if __name__ == "__main__":
    for perfil in PALETAS:
        imagen = fondo_animado(
            540, 960, 2.5, perfil
        )
        imagen = acabado(imagen, 2.5, perfil)
        imagen.save(f"preview_{perfil}.jpg")

    print("NOVA MOTION: 8 perfiles generados.")
