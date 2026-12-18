#!/usr/bin/env python3
"""NOVA STUDIO PRO 3.0
Motor integrado de produccion audiovisual.
"""

import argparse
import json
import sys
import math
from pathlib import Path

from PIL import Image, ImageDraw

import render as motor
import motion_pro as motion

from director_pro import crear_plan, ESTILOS
from compositor_pro import Compositor, texto_en_zona
from visual_pro import VisualPro


HERE = Path(__file__).resolve().parent

PALETAS = {
    **motion.PALETAS,
    "investigation": (224, 185, 112),
    "editorial": (215, 207, 188),
    "human": (240, 186, 145),
    "comic": (255, 215, 60),
    "manga": (235, 235, 235),
    "collage": (255, 145, 90),
    "clay": (245, 175, 200),
    "pop": (255, 80, 155),
    "sketch": (220, 205, 175),
    "future": (80, 240, 255),
    "science": (115, 210, 255),
    "3d": (170, 150, 255),
    "viral": (210, 255, 65),
    "retro": (235, 190, 125),
    "lifestyle": (220, 210, 180),
    "experimental": (225, 100, 255)
}


class EstudioV3(motor.Estudio):

    plan = None

    TRANS_DUR = .35

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self.cache_visual = {}
        self.fallos_visual = set()

    def config_escena(self, i):
        return self.plan["escenas"][i]

    def compositor(self, perfil):
        return Compositor(
            motor.F,
            PALETAS.get(
                perfil, PALETAS["signal"]
            )
        )

    def ilustracion(self, perfil, t):
        w, h = 860, 645

        c = PALETAS.get(
            perfil, PALETAS["signal"]
        )

        img = Image.new(
            "RGB", (w, h), (14, 20, 18)
        )

        d = ImageDraw.Draw(img)

        if perfil in {
            "comic", "manga", "pop"
        }:
            fondo = (
                (235, 230, 215)
                if perfil == "manga"
                else c
            )

            d.rectangle(
                (0, 0, w, h), fill=fondo
            )

            for y in range(0, h, 18):
                for x in range(0, w, 18):
                    r = 2 + int(
                        2*abs(math.sin(
                            x*.02+y*.01
                        ))
                    )

                    d.ellipse(
                        (x, y, x+r, y+r),
                        fill=(25, 25, 25)
                    )

            cx, cy = w//2, h//2

            for k in range(20):
                a = k*math.pi/10+t*.08

                puntos = [
                    (cx+math.cos(a)*80,
                     cy+math.sin(a)*80),
                    (cx+math.cos(a-.03)*800,
                     cy+math.sin(a-.03)*800),
                    (cx+math.cos(a+.03)*800,
                     cy+math.sin(a+.03)*800)
                ]

                d.polygon(
                    puntos, fill=(25, 25, 25)
                )

            d.rounded_rectangle(
                (90, 220, 770, 410),
                radius=20,
                fill=(245, 245, 235),
                outline=(10, 10, 10),
                width=8
            )

            d.text(
                (430, 315), "NOVA",
                font=motor.F("bold", 130),
                fill=(15, 15, 15),
                anchor="mm"
            )

        elif perfil in {
            "world", "science", "future", "3d"
        }:
            cx, cy = w//2, h//2
            r = 245

            d.ellipse(
                (cx-r, cy-r, cx+r, cy+r),
                fill=(22, 42, 40),
                outline=c,
                width=3
            )

            for k in range(1, 7):
                rx = max(
                    8, int(
                        r*abs(math.sin(
                            k*.45+t*.25
                        ))
                    )
                )

                d.ellipse(
                    (cx-rx, cy-r,
                     cx+rx, cy+r),
                    outline=c,
                    width=2
                )

            for k in range(1, 5):
                ry = int(r*k/5)

                d.ellipse(
                    (cx-r, cy-ry,
                     cx+r, cy+ry),
                    outline=tuple(
                        int(v*.5) for v in c
                    ),
                    width=2
                )

        elif perfil in {
            "collage", "culture",
            "retro", "investigation"
        }:
            for k in range(5):
                x = 45+k*110
                y = 80+int(
                    35*math.sin(t+k)
                )

                d.rounded_rectangle(
                    (x, y, x+300, y+410),
                    radius=4,
                    fill=(
                        210-k*22,
                        205-k*22,
                        190-k*22
                    )
                )

                for j in range(6):
                    d.line(
                        (x+20, y+55+j*30,
                         x+235, y+55+j*30),
                        fill=(75, 75, 70),
                        width=3
                    )

        else:
            img = motion.fondo_animado(
                w, h, t,
                perfil if perfil in motion.PALETAS
                else "signal"
            )

        return img

    def obtener_recurso(self, esc, i, p, t):
        cfg = self.config_escena(i)
        perfil = cfg["estilo"]["id"]

        # Solo se usan imagenes disponibles
        # en el motor de recursos existente.

        recurso = self.imagenes.get(esc["n"])

        if isinstance(recurso, Image.Image):
            imagen = recurso
        elif isinstance(recurso, dict):
            imagen = recurso.get("imagen")
            if not isinstance(imagen, Image.Image):
                imagen = recurso.get("img")
        else:
            imagen = None

        if isinstance(imagen, Image.Image):

            if i not in self.cache_visual:
                self.cache_visual[i] = VisualPro(
                    imagen, perfil
                )

            visual = self.cache_visual[i]

            recorte = (
                cfg["recursos"][
                    "recorte_fotografico"
                ]
                and i not in self.fallos_visual
            )

            try:
                return visual.cuadro(
                    860, 645, p, recorte
                ), "Imagen de referencia"

            except Exception as error:
                if i not in self.fallos_visual:
                    print(
                        "Recorte no disponible:",
                        error
                    )

                self.fallos_visual.add(i)

                return visual.cuadro(
                    860, 645, p, False
                ), "Imagen de referencia"

        return (
            self.ilustracion(perfil, t),
            "Ilustración gráfica"
        )

    def subtitulo_pro(self, esc, t):
        voz = esc.get("voz", "").split()

        if not voz:
            return ""

        # Respaldo por duracion proporcional.
        # No equivale a alineacion palabra a palabra.

        dur = max(
            .1, esc["fin"]-esc["ini"]
        )

        p = max(
            0, min(
                .999,
                (t-esc["ini"])/dur
            )
        )

        grupos = [
            voz[i:i+6]
            for i in range(0, len(voz), 6)
        ]

        indice = min(
            len(grupos)-1,
            int(p*len(grupos))
        )

        return " ".join(grupos[indice])

    def _cuadro_escena(self, t, i):
        esc = self.escenas[i]
        cfg = self.config_escena(i)
        perfil = cfg["estilo"]["id"]

        dur = max(
            .1, esc["fin"]-esc["ini"]
        )

        p = max(
            0, min(
                1,
                (t-esc["ini"])/dur
            )
        )

        compositor = self.compositor(perfil)

        recurso, credito = self.obtener_recurso(
            esc, i, p, t
        )

        titular = (
            motor.pantalla_de_escena(
                self.escenas, i
            )
            or esc.get("pantalla")
            or self.g["titulo"]
        )

        return compositor.componer(
            titular=titular,
            subtitulo=self.subtitulo_pro(
                esc, t
            ),
            recurso=recurso,
            categoria=cfg["estilo"]["nombre"],
            credito=credito,
            progreso=p
        )

    def cuadro(self, t):
        fin = self.escenas[-1]["fin"]

        if t >= fin:
            return self.cierre_pro(t)

        i = self._indice_escena(t)

        img = self._cuadro_escena(t, i)

        dt = t-self.escenas[i]["ini"]

        if i > 0 and dt < self.TRANS_DUR:
            anterior = self._cuadro_escena(
                self.escenas[i-1]["fin"]-.04,
                i-1
            )

            img = motion.transicion(
                anterior,
                img,
                dt/self.TRANS_DUR
            )

        return img

    def cierre_pro(self, t):
        perfil = self.plan[
            "estilo_principal"
        ]["id"]

        comp = self.compositor(perfil)

        img = comp.lienzo()
        comp.marca(img)

        d = ImageDraw.Draw(img)

        d.text(
            (84, 340), "FUENTES",
            font=motor.F("bold", 85),
            fill=comp.c["acento"]
        )

        fuentes = "\n".join(
            str(f) for f in self.fuentes[:6]
        )

        texto_en_zona(
            d, fuentes,
            (84, 480, 944, 1100),
            lambda s: motor.F("reg", s),
            comp.c["texto"],
            maximo=38,
            minimo=22
        )

        d.text(
            (84, 1250),
            "Narración con voz sintética.",
            font=motor.F("reg", 34),
            fill=comp.c["secundario"]
        )

        d.text(
            (84, 1320),
            "NOVA NEWS",
            font=motor.F("bold", 62),
            fill=comp.c["acento"]
        )

        comp.pie(img, 1)

        return img

    def portada(self):
        perfil = self.plan[
            "estilo_principal"
        ]["id"]

        comp = self.compositor(perfil)

        return comp.componer(
            titular=(
                self.g.get("portada")
                or self.g["titulo"]
            ),
            subtitulo="",
            recurso=self.ilustracion(
                perfil, 1.0
            ),
            categoria="NOVA NEWS",
            progreso=1
        )


def main():
    parser = argparse.ArgumentParser()

    parser.add_argument(
        "--entrada", required=True
    )

    parser.add_argument(
        "--salida", default="salida_pro_v3"
    )

    parser.add_argument(
        "--perfil",
        choices=["auto"]+list(ESTILOS),
        default="auto"
    )

    args = parser.parse_args()

    entrada = Path(args.entrada).resolve()
    salida = Path(args.salida).resolve()

    salida.mkdir(
        parents=True, exist_ok=True
    )

    guion = motor.leer_guion(
        entrada.read_text(encoding="utf-8")
    )

    plan = crear_plan(
        guion, args.perfil
    )

    EstudioV3.plan = plan

    motor.CLASES["editorial"] = EstudioV3

    sys.argv = [
        "render.py",
        "--entrada", str(entrada),
        "--salida", str(salida),
        "--flujo", "actual",
        "--estilo", "editorial",
        "--motor-voz", "kokoro"
    ]

    motor.main()

    (salida/"direccion_pro.json").write_text(
        json.dumps(
            plan,
            ensure_ascii=False,
            indent=2
        ),
        encoding="utf-8"
    )

    produccion = {
        "motor": "NOVA STUDIO PRO",
        "version": "3.0",
        "perfil": plan[
            "estilo_principal"
        ]["id"],
        "estado": "pendiente_revision",
        "publicacion_automatica": False
    }

    (salida/"produccion_pro.json").write_text(
        json.dumps(
            produccion,
            ensure_ascii=False,
            indent=2
        ),
        encoding="utf-8"
    )


if __name__ == "__main__":
    main()
