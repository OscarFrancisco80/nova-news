
import json
import argparse
import re
from pathlib import Path

FAMILIAS = {
    "cinema": [
        "anamorphic", "noir", "epic", "parallax",
        "macro", "aerial", "slowmotion", "silhouette",
        "natural_light", "film_archive"
    ],
    "kinetic": [
        "word_reveal", "type_wall", "variable_type",
        "type_mask", "editorial_type", "type_wave",
        "type_rotation", "type_tracking",
        "type_impact", "type_minimal"
    ],
    "3d": [
        "globe", "terrain", "glass", "metal",
        "architecture", "isometric", "particles",
        "extruded_type", "object_stage", "virtual_camera"
    ],
    "collage": [
        "paper_cut", "photo_layers", "scrapbook",
        "magazine", "mixed_media", "photomontage",
        "subject_cutout", "split_screen",
        "contact_sheet", "texture_layers"
    ],
    "data": [
        "bar_chart", "line_chart", "counter",
        "comparison", "timeline", "map",
        "ranking", "percentage", "network", "dashboard"
    ],
    "illustration": [
        "comic", "manga", "watercolor", "ink",
        "sketch", "vector", "pixel_art", "clay",
        "line_art", "graphic_novel"
    ],
    "broadcast": [
        "breaking", "headlines", "correspondent",
        "live_update", "international", "politics",
        "weather", "economy", "regional", "newsroom"
    ],
    "documentary": [
        "historical", "archive", "human_story",
        "investigation", "testimony", "chronicle",
        "heritage", "black_white", "field_report",
        "observational"
    ],
    "digital": [
        "sports", "pop", "culture", "music",
        "street", "fashion", "social", "urban",
        "festival", "dynamic_reel"
    ],
    "experimental": [
        "optical", "glitch", "liquid", "hologram",
        "abstract", "generative", "chromatic",
        "geometric", "light_trails", "surreal"
    ]
}

ESTILOS = {
    f"{familia}.{estilo}": {
        "familia": familia,
        "estilo": estilo,
        "implementacion": "pendiente"
    }
    for familia, estilos in FAMILIAS.items()
    for estilo in estilos
}

TEMAS = {
    "pol": ["broadcast", "documentary", "kinetic"],
    "eco": ["data", "broadcast", "kinetic"],
    "dep": ["digital", "kinetic", "collage"],
    "cul": ["cinema", "collage", "documentary"],
    "mun": ["broadcast", "data", "cinema"],
    "tec": ["3d", "experimental", "data"],
    "amb": ["cinema", "documentary", "data"],
    "soc": ["documentary", "cinema", "collage"],
    "seg": ["broadcast", "documentary", "data"],
    "gen": ["cinema", "kinetic", "collage"]
}

SENSIBLE = re.compile(
    r"\b(fallecid\w*|muert\w*|tragedia|"
    r"violencia|victima|víctima|homicidio|"
    r"desastre|accidente)\b",
    re.IGNORECASE
)

def leer_guion(texto):
    guion = {
        "titulo": "",
        "tema": "gen",
        "escenas": [],
        "fuentes": []
    }

    actual = None

    for linea in texto.splitlines():
        linea = linea.strip()

        if not linea:
            continue

        if re.match(r"^ESCENA\s+\d+", linea, re.I):
            actual = {
                "numero": len(guion["escenas"]) + 1,
                "voz": "",
                "pantalla": "",
                "visual": "",
                "imagen": ""
            }
            guion["escenas"].append(actual)
            continue

        if ":" not in linea:
            continue

        clave, valor = linea.split(":", 1)
        clave = clave.strip().upper()
        valor = valor.strip()

        if clave in ("TÍTULO", "TITULO"):
            guion["titulo"] = valor

        elif clave == "TEMA":
            guion["tema"] = valor.lower()

        elif clave == "FUENTES":
            guion["fuentes"].extend(
                re.findall(r"https?://[^\s,]+", valor)
            )

        elif actual and clave in (
            "VOZ", "PANTALLA", "VISUAL", "IMAGEN"
        ):
            actual[clave.lower()] = valor

    return guion


def tipo_recurso(escena):
    texto = " ".join([
        escena["voz"],
        escena["visual"],
        escena["pantalla"]
    ]).lower()

    if re.search(
        r"\d+\s*%|por ciento|estadística|"
        r"comparación|gráfico|millones",
        texto
    ):
        return "datos_verificados"

    if re.search(
        r"\bmapa\b|ubicación geográfica|"
        r"trayectoria geográfica",
        texto
    ):
        return "mapa"

    if re.search(
        r"archivo histórico|fotografía histórica|"
        r"imágenes de archivo",
        texto
    ):
        return "archivo_historico"

    if escena["imagen"]:
        return "fotografia_o_video_documental"

    return "grafismo_editorial"


def dirigir(guion):
    texto = guion["titulo"] + " " + " ".join(
        e["voz"] for e in guion["escenas"]
    )

    sensible = bool(SENSIBLE.search(texto))

    familias = TEMAS.get(
        guion["tema"],
        TEMAS["gen"]
    )

    if sensible:
        familias = [
            "documentary",
            "broadcast",
            "data"
        ]

    resultado = []

    for i, escena in enumerate(guion["escenas"]):
        recurso = tipo_recurso(escena)

        familia = familias[i % len(familias)]

        if recurso in ("datos_verificados", "mapa"):
            familia = "data"

        if recurso == "archivo_historico":
            familia = "documentary"

        variantes = FAMILIAS[familia]
        estilo = variantes[i % len(variantes)]

        if sensible:
            estilo = {
                "documentary": "observational",
                "broadcast": "headlines",
                "data": "comparison"
            }.get(familia, variantes[0])

        consulta = escena["imagen"].strip()

        resultado.append({
            "numero": escena["numero"],
            "narracion": escena["voz"],
            "titular": escena["pantalla"],
            "direccion_visual": escena["visual"],
            "familia": familia,
            "estilo": estilo,
            "tipo_recurso": recurso,
            "consulta_visual": consulta,
            "validacion": {
                "pertinencia": "pendiente",
                "licencia": "pendiente",
                "fuente": "pendiente",
                "aprobacion": False
            },
            "alternativa": {
                "tipo": "grafismo_editorial",
                "usar_foto_aleatoria": False
            },
            "audio": {
                "narracion": True,
                "musica": not sensible,
                "efectos": not sensible,
                "sincronizar_con_voz": True
            }
        })

    return {
        "sistema": "NOVA STUDIO 100",
        "version": "1.0",
        "titulo": guion["titulo"],
        "tema": guion["tema"],
        "contenido_sensible": sensible,
        "catalogo_estilos": len(ESTILOS),
        "estilos_implementados_en_catalogo": 0,
        "formato": {
            "ancho": 1080,
            "alto": 1920,
            "fps": 30
        },
        "escenas": resultado,
        "fuentes": guion["fuentes"],
        "publicacion_autorizada": False
    }


def main():
    parser = argparse.ArgumentParser()

    parser.add_argument("--entrada")
    parser.add_argument(
        "--salida",
        default="direccion.json"
    )
    parser.add_argument(
        "--catalogo",
        action="store_true"
    )

    args = parser.parse_args()

    assert len(FAMILIAS) == 10
    assert len(ESTILOS) == 100

    if args.catalogo:
        resultado = ESTILOS

    else:
        if not args.entrada:
            parser.error("Se requiere --entrada")

        texto = Path(args.entrada).read_text(
            encoding="utf-8"
        )

        guion = leer_guion(texto)

        if not guion["escenas"]:
            raise ValueError(
                "El guion no contiene escenas"
            )

        resultado = dirigir(guion)

    salida = Path(args.salida)
    salida.parent.mkdir(
        parents=True,
        exist_ok=True
    )

    salida.write_text(
        json.dumps(
            resultado,
            ensure_ascii=False,
            indent=2
        ),
        encoding="utf-8"
    )

    print("NOVA STUDIO 100")
    print("Familias creativas:", len(FAMILIAS))
    print("Estilos catalogados:", len(ESTILOS))
    print("Archivo generado:", salida)
    print("Publicacion no autorizada")


if __name__ == "__main__":
    main()
