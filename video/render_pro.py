#!/usr/bin/env python3
"""NOVA STUDIO PRO v0.2 - Motion integrado."""

import argparse
import json
import sys
from pathlib import Path

from PIL import Image, ImageDraw

import render as motor
import motion_pro as motion

HERE = Path(__file__).resolve().parent

PERFILES = {
    "signal": "NOVA SIGNAL",
    "cinema": "NOVA CINEMA",
    "data": "NOVA DATA",
    "world": "NOVA WORLD",
    "sport": "NOVA SPORT",
    "culture": "NOVA CULTURE",
    "live": "NOVA LIVE",
    "explainer": "NOVA EXPLAINER",
}

TEMAS = {
    "eco": "data",
    "seg": "live",
    "pol": "signal",
    "soc": "signal",
    "mun": "world",
    "amb": "explainer",
    "tec": "explainer",
    "dep": "sport",
    "cul": "culture",
    "gen": "signal",
}


class EstudioPro(motor.Estudio):

    TRANS_DUR = 0.45
    TRANSICION = "fundido"
    PLACA = (80, 330, 860, 690)

    perfil = "signal"

    @property
    def acento_pro(self):
        return motion.PALETAS[self.perfil]

    def fondo_pro(self, t):
        return motion.fondo_animado(
            540, 960, t, self.perfil
        ).resize(
            (motor.W, motor.H),
            Image.Resampling.BILINEAR
        )

    def marca_pro(self, d):
        c = self.acento_pro

        d.rounded_rectangle(
            (80, 130, 154, 204),
            radius=8, fill=c
        )

        d.text(
            (117, 167), "N",
            font=motor.F("bold", 52),
            fill=(9, 13, 12),
            anchor="mm"
        )

        d.text(
            (176, 134), "NOVA NEWS",
            font=motor.F("bold", 40),
            fill=(245, 248, 245)
        )

        d.text(
            (178, 185), "VEMOS NOTICIAS",
            font=motor.F("reg", 24),
            fill=c
        )

        d.line(
            (80, 246, 940, 246),
            fill=(65, 77, 70),
            width=2
        )

    def titular_pro(self, d, texto, t, y, tam):
        texto = texto.strip().upper()
        if not texto:
            return

        p = motion.suavizar(t / .65)
        c = self.acento_pro

        for size in range(tam, 35, -5):
            fuente = motor.F("bold", size)
            lineas = motor.ajustar_lineas(
                texto.split(), fuente, 860
            )
            if len(lineas) * size * 1.12 <= 480:
                break

        desplazamiento = int(65 * (1-p))
        for k, linea in enumerate(lineas):
            color = c if k == len(lineas)-1 else (
                245, 248, 245
            )
            d.text(
                (80 + desplazamiento,
                 y + int(k * size * 1.12)),
                " ".join(linea),
                font=fuente,
                fill=color
            )

    def _cuadro_escena(self, t, i):
        esc = self.escenas[i]
        local = max(0, t - esc["ini"])
        dur = max(.1, esc["fin"] - esc["ini"])
        progreso = min(1, local / dur)

        img = self.fondo_pro(t)
        d = ImageDraw.Draw(img)

        self.marca_pro(d)

        c = self.acento_pro

        d.text(
            (80, 278),
            PERFILES[self.perfil],
            font=motor.F("semi", 30),
            fill=c
        )

        texto = motor.pantalla_de_escena(
            self.escenas, i
        ) or esc.get("pantalla", "")

        if esc["n"] in self.imagenes:
            self.dibujar_imagen(
                img, d, t, esc, texto
            )
        else:
            # Composiciones geometricas alternadas.
            if i % 3 == 0:
                for k in range(5):
                    r = 80 + k * 65
                    d.arc(
                        (680-r, 610-r,
                         680+r, 610+r),
                        start=t*35+k*28,
                        end=t*35+k*28+220,
                        fill=tuple(
                            int(v*.55) for v in c
                        ),
                        width=3
                    )

            elif i % 3 == 1:
                for k in range(5):
                    x = 100 + k * 125
                    y = 370 + k * 60
                    d.rounded_rectangle(
                        (x, y, x+280, y+210),
                        radius=18,
                        outline=tuple(
                            int(v*.40) for v in c
                        ),
                        width=3
                    )

            else:
                import math

                for k in range(16):
                    ang = k * math.pi / 8 + t*.2
                    x = 540 + 250*math.cos(ang)
                    y = 570 + 180*math.sin(ang)
                    d.line(
                        (540, 570, x, y),
                        fill=tuple(
                            int(v*.35) for v in c
                        ),
                        width=2
                    )
                    d.ellipse(
                        (x-7,y-7,x+7,y+7),
                        fill=c
                    )

            self.titular_pro(
                d, texto, local, 850, 130
            )

        # Subtitulos sincronizados del motor estable.
        self.subtitulo(d, t, esc)

        # Indicador de progreso de la escena.
        d.rectangle(
            (80, 1560, 940, 1565),
            fill=(48, 58, 52)
        )
        d.rectangle(
            (80, 1560,
             80 + int(860*progreso), 1565),
            fill=c
        )

        d.text(
            (80, 1600),
            f"{i+1:02d} / {len(self.escenas):02d}",
            font=motor.F("reg", 28),
            fill=(175, 185, 178)
        )

        d.text(
            (940, 1600), "NOVANEWS.CL",
            font=motor.F("semi", 28),
            fill=c, anchor="ra"
        )

        return img

    def cuadro(self, t):
        fin = self.escenas[-1]["fin"]

        if t >= fin:
            img = self.fondo_pro(t)
            d = ImageDraw.Draw(img)
            self.cierre(d, t, fin)
            self.creditos_cierre(d, t, fin)
            return img

        i = self._indice_escena(t)
        img = self._cuadro_escena(t, i)

        dt = t - self.escenas[i]["ini"]

        if i > 0 and dt < self.TRANS_DUR:
            previo = self._cuadro_escena(
                self.escenas[i-1]["fin"] - .04,
                i-1
            )
            img = motion.transicion(
                previo, img,
                dt / self.TRANS_DUR
            )

        return img

    def cierre(self, d, t, t0):
        self.marca_pro(d)
        c = self.acento_pro

        d.text(
            (80, 380), "FUENTES",
            font=motor.F("bold", 105),
            fill=c
        )

        y = 540

        for fuente in self.fuentes[:6]:
            f = motor.F("reg", 36)
            lineas = motor.ajustar_lineas(
                fuente.split(), f, 830
            )
            for linea in lineas:
                d.text(
                    (80, y), " ".join(linea),
                    font=f,
                    fill=(240, 245, 240)
                )
                y += 48
            y += 24

        d.text(
            (80, 1240),
            "Narracion con voz sintetica (IA).",
            font=motor.F("reg", 34),
            fill=(210, 220, 210)
        )

        d.text(
            (80, 1300),
            "Pendiente de revision editorial.",
            font=motor.F("semi", 34),
            fill=c
        )

        d.text(
            (80, 1430), "NOVANEWS.CL",
            font=motor.F("bold", 44),
            fill=c
        )

    def portada(self):
        img = self.fondo_pro(2.0)
        d = ImageDraw.Draw(img)
        self.marca_pro(d)
        self.titular_pro(
            d,
            self.g["portada"] or self.g["titulo"],
            1.0, 650, 145
        )
        return img


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--entrada")
    parser.add_argument(
        "--salida",
        default=str(HERE / "salida_pro")
    )
    parser.add_argument(
        "--perfil",
        choices=["auto"] + list(PERFILES),
        default="auto"
    )
    parser.add_argument(
        "--listar", action="store_true"
    )

    args = parser.parse_args()

    if args.listar:
        print(json.dumps(
            PERFILES, ensure_ascii=False,
            indent=2
        ))
        return

    if not args.entrada:
        parser.error("Indicar --entrada")

    entrada = Path(args.entrada).resolve()
    guion = motor.leer_guion(
        entrada.read_text(encoding="utf-8")
    )

    perfil = args.perfil

    if perfil == "auto":
        perfil = TEMAS.get(
            guion.get("tema", "gen"), "signal"
        )

    if motor.es_sensible(guion):
        perfil = "cinema"

    EstudioPro.perfil = perfil

    # Sustitucion solo en memoria.
    # render.py permanece intacto.
    motor.CLASES["editorial"] = EstudioPro

    paleta = motor.ESTILOS["editorial"].copy()
    paleta.update({
        "bg0": (8, 12, 10),
        "bg1": (18, 28, 23),
        "acento": motion.PALETAS[perfil],
        "acento2": (240, 245, 240),
        "texto": (245, 248, 245),
        "panel": (15, 22, 18),
        "ptexto": (245, 248, 245),
        "claro": False,
        "serif": False
    })

    motor.ESTILOS["editorial"] = paleta

    salida = Path(args.salida).resolve()
    salida.mkdir(parents=True, exist_ok=True)

    sys.argv = [
        "render.py",
        "--entrada", str(entrada),
        "--salida", str(salida),
        "--flujo", "actual",
        "--estilo", "editorial",
        "--motor-voz", "kokoro"
    ]

    motor.main()

    manifiesto = {
        "motor": "NOVA STUDIO PRO",
        "version": "0.2",
        "perfil": perfil,
        "direccion_creativa": PERFILES[perfil],
        "motion_integrado": True,
        "titulo": guion.get("titulo", ""),
        "estado": "pendiente_revision",
        "publicacion_automatica": False
    }

    (salida / "produccion_pro.json").write_text(
        json.dumps(
            manifiesto,
            ensure_ascii=False,
            indent=2
        ),
        encoding="utf-8"
    )


if __name__ == "__main__":
    main()
