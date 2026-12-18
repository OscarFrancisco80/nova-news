#!/usr/bin/env python3
"""NOVA DIRECTOR PRO 3.0
Planificacion editorial y direccion audiovisual.
"""

import argparse
import json
import re
from pathlib import Path


VERSION = "3.0"

# nombre, composicion, movimiento, transicion,
# tipografia, ambiente sonoro

ESTILOS = {
    "cinema": (
        "NOVA CINEMA", "full_bleed",
        "slow_dolly", "cinematic_dissolve",
        "editorial_serif", "cinematic"
    ),
    "signal": (
        "NOVA SIGNAL", "asymmetric_collage",
        "layered_parallax", "mask_reveal",
        "modern_sans", "digital"
    ),
    "investigation": (
        "NOVA INVESTIGATION", "document_board",
        "document_reveal", "paper_wipe",
        "editorial_serif", "suspense"
    ),
    "live": (
        "NOVA LIVE", "breaking_news",
        "fast_push", "hard_cut",
        "condensed_bold", "urgent"
    ),
    "editorial": (
        "NOVA EDITORIAL", "magazine",
        "slow_pan", "soft_dissolve",
        "editorial_serif", "minimal"
    ),
    "human": (
        "NOVA HUMAN", "portrait",
        "gentle_zoom", "soft_dissolve",
        "humanist_sans", "warm"
    ),
    "comic": (
        "NOVA COMIC", "comic_panels",
        "panel_animation", "comic_wipe",
        "comic_bold", "comic"
    ),
    "manga": (
        "NOVA MANGA", "manga_panels",
        "ink_reveal", "speed_lines",
        "condensed_bold", "dramatic"
    ),
    "collage": (
        "NOVA COLLAGE", "paper_layers",
        "cutout_animation", "paper_tear",
        "mixed_editorial", "rhythmic"
    ),
    "clay": (
        "NOVA CLAY", "miniature_scene",
        "stop_motion", "object_wipe",
        "rounded_sans", "playful"
    ),
    "pop": (
        "NOVA POP", "pop_art",
        "bounce", "color_wipe",
        "display_bold", "upbeat"
    ),
    "sketch": (
        "NOVA SKETCH", "illustrated_board",
        "draw_on", "ink_wipe",
        "handwritten", "acoustic"
    ),
    "data": (
        "NOVA DATA", "data_dashboard",
        "number_animation", "chart_reveal",
        "modern_sans", "analytical"
    ),
    "world": (
        "NOVA WORLD", "geographic_map",
        "map_zoom", "globe_transition",
        "modern_sans", "global"
    ),
    "explainer": (
        "NOVA EXPLAINER", "visual_diagram",
        "step_animation", "shape_morph",
        "humanist_sans", "educational"
    ),
    "future": (
        "NOVA FUTURE", "digital_interface",
        "holographic_layers", "digital_wipe",
        "modern_sans", "electronic"
    ),
    "science": (
        "NOVA SCIENCE", "scientific_visual",
        "macro_zoom", "particle_transition",
        "modern_sans", "atmospheric"
    ),
    "3d": (
        "NOVA 3D", "spatial_scene",
        "camera_orbit", "depth_transition",
        "modern_sans", "immersive"
    ),
    "sport": (
        "NOVA SPORT", "athlete_cutout",
        "speed_ramp", "dynamic_wipe",
        "condensed_bold", "energetic"
    ),
    "culture": (
        "NOVA CULTURE", "creative_collage",
        "mixed_media", "artistic_wipe",
        "mixed_editorial", "creative"
    ),
    "viral": (
        "NOVA VIRAL", "social_first",
        "kinetic_typography", "match_cut",
        "display_bold", "rhythmic"
    ),
    "retro": (
        "NOVA RETRO", "archive_film",
        "analog_pan", "film_dissolve",
        "editorial_serif", "analog"
    ),
    "lifestyle": (
        "NOVA LIFESTYLE", "premium_magazine",
        "gentle_dolly", "soft_dissolve",
        "editorial_serif", "relaxed"
    ),
    "experimental": (
        "NOVA EXPERIMENTAL", "abstract_collage",
        "controlled_glitch", "abstract_wipe",
        "experimental_type", "electronic"
    )
}

TEMAS = {
    "eco": "data",
    "seg": "editorial",
    "pol": "signal",
    "soc": "human",
    "mun": "world",
    "amb": "science",
    "tec": "future",
    "dep": "sport",
    "cul": "culture",
    "gen": "signal"
}

SOBRIOS = {
    "cinema", "editorial", "human",
    "investigation", "data", "world"
}

PATRON_SENSIBLE = re.compile(
    r"\b(muerte|muertes|fallecid\w*|"
    r"asesinat\w*|victimas|víctimas|"
    r"tragedia|suicidio|abusos?|"
    r"catastrofe|catástrofe)\b",
    re.IGNORECASE
)


def limpiar(texto):
    return re.sub(
        r"\s+", " ", str(texto or "")
    ).strip()


def normalizar_perfil(perfil):
    perfil = limpiar(perfil).lower()

    perfil = perfil.replace("nova ", "")

    return perfil


def seleccionar_estilo(
    guion, solicitado="auto"
):
    solicitado = normalizar_perfil(
        solicitado
    )

    tema = limpiar(
        guion.get("tema", "gen")
    ).lower()

    contenido = " ".join([
        limpiar(guion.get("titulo")),
        *[
            limpiar(e.get("voz"))
            for e in guion.get("escenas", [])
        ]
    ])

    sensible = bool(
        PATRON_SENSIBLE.search(contenido)
    )

    if solicitado == "auto":
        perfil = TEMAS.get(tema, "signal")
    elif solicitado in ESTILOS:
        perfil = solicitado
    else:
        raise ValueError(
            f"Estilo desconocido: {solicitado}"
        )

    if sensible and perfil not in SOBRIOS:
        perfil = "editorial"

    return perfil, sensible


def perfil_config(perfil):
    nombre, comp, mov, trans, tipo, sonido = (
        ESTILOS[perfil]
    )

    return {
        "id": perfil,
        "nombre": nombre,
        "composicion": comp,
        "movimiento": mov,
        "transicion": trans,
        "tipografia": tipo,
        "ambiente_sonoro": sonido
    }


def funcion_escena(i, total):
    if i == 0:
        return "gancho"

    if i == total - 1:
        return "cierre"

    if i == 1:
        return "contexto"

    if i == total - 2:
        return "impacto"

    return "desarrollo"


def estilo_secundario(
    principal, escena, funcion, sensible
):
    if sensible:
        return principal

    visual = limpiar(
        escena.get("visual")
    ).lower()

    if any(
        palabra in visual
        for palabra in [
            "grafico", "gráfico",
            "estadistica", "estadística",
            "comparacion", "comparación"
        ]
    ):
        return "data"

    if any(
        palabra in visual
        for palabra in [
            "mapa", "territorio",
            "ubicacion", "ubicación"
        ]
    ):
        return "world"

    if funcion == "cierre":
        return "signal"

    return principal


def preparar_escena(
    escena, i, total, principal,
    sensible, combinar=True
):
    funcion = funcion_escena(i, total)

    perfil = principal

    if combinar:
        perfil = estilo_secundario(
            principal, escena,
            funcion, sensible
        )

    config = perfil_config(perfil)

    voz = limpiar(escena.get("voz"))
    titular = limpiar(escena.get("pantalla"))
    imagen = limpiar(escena.get("imagen"))
    visual = limpiar(escena.get("visual"))

    return {
        "escena": i + 1,
        "funcion_narrativa": funcion,
        "estilo": config,
        "narracion": voz,
        "titular": titular,
        "direccion_visual": visual,

        "recursos": {
            "imagen_solicitada": imagen,
            "prioridad": [
                "material_periodistico_verificado",
                "fotografia_con_licencia",
                "ilustracion_identificada",
                "grafico_con_datos_reales"
            ],
            "recorte_fotografico": (
                perfil in {
                    "signal", "sport",
                    "collage", "pop", "culture"
                }
                and not sensible
            ),
            "credito_obligatorio": True,
            "verificar_licencia": True
        },

        "tipografia": {
            "ajuste_automatico": True,
            "titular_max_px": 96,
            "titular_min_px": 34,
            "subtitulo_max_px": 46,
            "subtitulo_min_px": 28,
            "evitar_superposiciones": True,
            "zona_segura_vertical": True
        },

        "voz": {
            "idioma": "es",
            "variante_preferida": "es-CL",
            "alternativa": "es-419",
            "interpretacion": (
                "sobria" if sensible
                else "periodistica_natural"
            ),
            "normalizar_siglas": True,
            "normalizar_cifras": True,
            "revisar_nombres_propios": True
        },

        "sonido": {
            "ambiente": config[
                "ambiente_sonoro"
            ],
            "musica_con_licencia": True,
            "voz_prioritaria": True,
            "efectos_discretos": sensible,
            "objetivo_lufs": -16,
            "pico_max_dbtp": -1.5
        }
    }


def crear_plan(
    guion, solicitado="auto",
    combinar=True
):
    perfil, sensible = seleccionar_estilo(
        guion, solicitado
    )

    escenas = guion.get("escenas", [])

    if not escenas:
        raise ValueError(
            "El guion no contiene escenas."
        )

    plan = {
        "sistema": "NOVA DIRECTOR PRO",
        "version": VERSION,
        "titulo": limpiar(
            guion.get("titulo")
        ),
        "tema": guion.get("tema", "gen"),
        "estilo_principal": perfil_config(
            perfil
        ),
        "contenido_sensible": sensible,
        "formato": {
            "ancho": 1080,
            "alto": 1920,
            "fps": 30,
            "aspecto": "9:16"
        },
        "escenas": [
            preparar_escena(
                escena, i, len(escenas),
                perfil, sensible, combinar
            )
            for i, escena in enumerate(escenas)
        ],
        "control_editorial": {
            "verificar_hechos": True,
            "verificar_fuentes": True,
            "verificar_derechos": True,
            "identificar_ilustraciones": True,
            "identificar_voz_sintetica": True,
            "aprobacion_humana": True,
            "publicacion_automatica": False,
            "estado": "pendiente_revision"
        }
    }

    return plan


def main():
    parser = argparse.ArgumentParser()

    parser.add_argument("--entrada")
    parser.add_argument(
        "--salida",
        default="direccion_pro.json"
    )
    parser.add_argument(
        "--perfil", default="auto"
    )
    parser.add_argument(
        "--sin-combinar",
        action="store_true"
    )
    parser.add_argument(
        "--listar",
        action="store_true"
    )

    args = parser.parse_args()

    if args.listar:
        print(json.dumps(
            {
                k: perfil_config(k)
                for k in ESTILOS
            },
            ensure_ascii=False,
            indent=2
        ))
        return

    if not args.entrada:
        parser.error("Indicar --entrada")

    from render import leer_guion

    contenido = Path(
        args.entrada
    ).read_text(encoding="utf-8")

    guion = leer_guion(contenido)

    plan = crear_plan(
        guion,
        args.perfil,
        not args.sin_combinar
    )

    salida = Path(args.salida)

    salida.parent.mkdir(
        parents=True,
        exist_ok=True
    )

    salida.write_text(
        json.dumps(
            plan,
            ensure_ascii=False,
            indent=2
        ),
        encoding="utf-8"
    )

    print("NOVA DIRECTOR PRO")
    print(
        "Estilo:",
        plan["estilo_principal"]["nombre"]
    )
    print("Escenas:", len(plan["escenas"]))
    print("Plan guardado:", salida)


if __name__ == "__main__":
    main()
