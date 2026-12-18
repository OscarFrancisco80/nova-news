
import argparse
import json
import re
import unicodedata
from pathlib import Path

FAMILIAS = {
    "cinema": [
        "anamorphic", "noir", "epic",
        "parallax", "macro", "aerial",
        "slowmotion", "silhouette",
        "natural_light", "film_archive"
    ],
    "kinetic": [
        "word_reveal", "type_wall",
        "variable_type", "type_mask",
        "editorial_type", "type_wave",
        "type_rotation", "type_tracking",
        "type_impact", "type_minimal"
    ],
    "3d": [
        "globe", "terrain", "glass",
        "metal", "architecture",
        "isometric", "particles",
        "extruded_type", "object_stage",
        "virtual_camera"
    ],
    "collage": [
        "paper_cut", "photo_layers",
        "scrapbook", "magazine",
        "mixed_media", "photomontage",
        "subject_cutout", "split_screen",
        "contact_sheet", "texture_layers"
    ],
    "data": [
        "bar_chart", "line_chart",
        "counter", "comparison",
        "timeline", "map", "ranking",
        "percentage", "network", "dashboard"
    ],
    "illustration": [
        "comic", "manga", "watercolor",
        "ink", "sketch", "vector",
        "pixel_art", "clay",
        "line_art", "graphic_novel"
    ],
    "broadcast": [
        "breaking", "headlines",
        "correspondent", "live_update",
        "international", "politics",
        "weather", "economy",
        "regional", "newsroom"
    ],
    "documentary": [
        "historical", "archive",
        "human_story", "investigation",
        "testimony", "chronicle",
        "heritage", "black_white",
        "field_report", "observational"
    ],
    "digital": [
        "sports", "pop", "culture",
        "music", "street", "fashion",
        "social", "urban", "festival",
        "dynamic_reel"
    ],
    "experimental": [
        "optical", "glitch", "liquid",
        "hologram", "abstract",
        "generative", "chromatic",
        "geometric", "light_trails",
        "surreal"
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
    r"fallecid|muert|tragedia|violencia|"
    r"victima|homicidio|desastre|accidente",
    re.I
)

PREFERENCIAS = {
    "cinema": [
        "cinematograf", "cinematic",
        "movimiento de camara"
    ],
    "collage": [
        "collage", "fotomontaje",
        "capas fotograficas"
    ],
    "documentary": [
        "documental", "archivo historico"
    ],
    "kinetic": [
        "tipografia cinetica", "kinetic"
    ],
    "3d": [
        "tridimensional", "3d", "isometrico"
    ],
    "data": [
        "grafico de datos", "estadistica",
        "infografia", "mapa"
    ],
    "illustration": [
        "ilustracion", "comic", "manga"
    ],
    "broadcast": [
        "noticiero", "television"
    ],
    "digital": [
        "deportivo", "reel dinamico"
    ],
    "experimental": [
        "experimental", "glitch", "holograma"
    ]
}


def normalizar(texto):

    texto = unicodedata.normalize(
        "NFKD", texto
    )

    return "".join(
        c for c in texto
        if not unicodedata.combining(c)
    ).lower()


def limpiar_entrada(texto):

    texto = texto.replace("\ufeff", "")
    texto = texto.replace("\r\n", "\n")
    texto = texto.replace("\r", "\n")
    texto = texto.replace("\u00a0", " ")
    texto = texto.replace("\u200b", "")
    texto = texto.replace("\u2028", "\n")
    texto = texto.replace("\u2029", "\n")
    texto = texto.replace("\\n", "\n")

    # Recupera etiquetas si GitHub recibe
    # el guion en una sola linea.
    texto = re.sub(
        r"[ \t]+(?="
        r"(?:T[IÍ]TULO|TEMA|VOZ|PANTALLA|"
        r"VISUAL|IMAGEN|FUENTES|PORTADA|"
        r"DESCRIPCI[OÓ]N|HASHTAGS)\s*:)",
        "\n",
        texto,
        flags=re.I
    )

    texto = re.sub(
        r"[ \t]+(?=ESCENA\s*"
        r"(?:N[°º.]?\s*)?\d+\b)",
        "\n",
        texto,
        flags=re.I
    )

    return texto


def nueva_escena(numero):

    return {
        "numero": numero,
        "voz": "",
        "pantalla": "",
        "visual": "",
        "imagen": ""
    }


def leer_guion(texto):

    texto = limpiar_entrada(texto)

    resultado = {
        "titulo": "",
        "tema": "gen",
        "escenas": [],
        "fuentes": []
    }

    escena = None
    campo = None

    campos = {
        "voz": "voz",
        "pantalla": "pantalla",
        "visual": "visual",
        "imagen": "imagen"
    }

    for original in texto.splitlines():

        linea = original.strip()

        linea = linea.strip("`")
        linea = linea.replace("**", "")
        linea = linea.replace("__", "")

        linea = re.sub(
            r"^[#>\-•]+\s*",
            "",
            linea
        )

        if not linea:
            continue

        encabezado = re.match(
            r"^ESCENA\s*"
            r"(?:N[°º.]?\s*)?"
            r"(\d+)\b",
            linea,
            flags=re.I
        )

        if encabezado:

            numero = int(encabezado.group(1))

            escena = nueva_escena(numero)

            resultado["escenas"].append(
                escena
            )

            campo = None
            continue

        etiqueta = re.match(
            r"^([^:]{1,35})\s*:\s*(.*)$",
            linea
        )

        if etiqueta:

            clave = normalizar(
                etiqueta.group(1).strip()
            )

            valor = etiqueta.group(2).strip()

            if clave == "titulo":

                resultado["titulo"] = valor
                campo = None

            elif clave == "tema":

                resultado["tema"] = (
                    normalizar(valor).strip()
                )

                campo = None

            elif clave == "fuentes":

                campo = "fuentes"

                resultado["fuentes"].extend(
                    re.findall(
                        r"https?://[^\s<>]+",
                        valor
                    )
                )

            elif clave in campos:

                if escena is None:

                    escena = nueva_escena(1)

                    resultado["escenas"].append(
                        escena
                    )

                elif (
                    clave == "voz"
                    and escena["voz"]
                ):

                    escena = nueva_escena(
                        len(resultado["escenas"]) + 1
                    )

                    resultado["escenas"].append(
                        escena
                    )

                campo = campos[clave]

                escena[campo] = valor

            else:

                campo = None

            continue

        if campo == "fuentes":

            resultado["fuentes"].extend(
                re.findall(
                    r"https?://[^\s<>]+",
                    linea
                )
            )

        elif escena is not None and campo in campos:

            escena[campo] += " " + linea

    escenas_validas = []

    for escena in resultado["escenas"]:

        if not escena["voz"].strip():
            continue

        escena["numero"] = (
            len(escenas_validas) + 1
        )

        escenas_validas.append(escena)

    resultado["escenas"] = escenas_validas

    resultado["fuentes"] = list(dict.fromkeys(
        resultado["fuentes"]
    ))

    if not resultado["titulo"]:
        resultado["titulo"] = "NOVA NEWS"

    return resultado


def tipo_recurso(escena):

    texto = normalizar(
        escena["visual"] + " " +
        escena["pantalla"]
    )

    if "mapa" in texto:
        return "mapa"

    if re.search(
        r"estadistic|\bgraficos?\b|porcentaje|"
        r"comparativa|infografia",
        texto
    ):
        return "datos_verificados"

    if "archivo historico" in texto:
        return "archivo_historico"

    if escena["imagen"].strip():
        return "fotografia_o_video_documental"

    return "grafismo_editorial"


def elegir_familia(escena, tema, indice):

    visual = normalizar(escena["visual"])

    for familia, palabras in PREFERENCIAS.items():

        if any(
            palabra in visual
            for palabra in palabras
        ):
            return familia

    opciones = TEMAS.get(
        tema,
        TEMAS["gen"]
    )

    return opciones[indice % len(opciones)]


def dirigir(guion):

    tema = guion["tema"]

    contenido = normalizar(
        guion["titulo"] + " " +
        " ".join(
            e["voz"]
            for e in guion["escenas"]
        )
    )

    sensible = bool(
        SENSIBLE.search(contenido)
    )

    escenas = []

    for indice, escena in enumerate(
        guion["escenas"]
    ):

        familia = elegir_familia(
            escena, tema, indice
        )

        recurso = tipo_recurso(escena)

        if recurso in (
            "mapa",
            "datos_verificados"
        ):
            familia = "data"

        elif recurso == "archivo_historico":
            familia = "documentary"

        estilos = FAMILIAS[familia]

        estilo = estilos[
            indice % len(estilos)
        ]

        if sensible:

            familia = [
                "documentary",
                "broadcast",
                "data"
            ][indice % 3]

            estilo = {
                "documentary": "observational",
                "broadcast": "headlines",
                "data": "comparison"
            }[familia]

        escenas.append({
            "numero": escena["numero"],
            "narracion": escena["voz"].strip(),
            "titular": (
                escena["pantalla"].strip()
                or guion["titulo"]
            ),
            "direccion_visual": escena["visual"],
            "familia": familia,
            "estilo": estilo,
            "tipo_recurso": recurso,
            "consulta_visual": escena[
                "imagen"
            ].strip(),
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
        "version": "1.1",
        "titulo": guion["titulo"],
        "tema": tema,
        "contenido_sensible": sensible,
        "catalogo_estilos": 100,
        "estilos_implementados_en_catalogo": 0,
        "familias_base_programadas": 10,
        "formato": {
            "ancho": 1080,
            "alto": 1920,
            "fps": 30
        },
        "escenas": escenas,
        "fuentes": guion["fuentes"],
        "publicacion_autorizada": False
    }


def autoprueba():

    muestras = [
        "ESCENA 1\nVOZ: Primera escena.",
        "ESCENA 1:\nVOZ: Primera escena.",
        "ESCENA 1 (0-5s)\nVOZ: Primera escena.",
        "**ESCENA 1**\n**VOZ:** Primera escena.",
        "ESCENA 1 VOZ: Primera escena.",
        "ESCENA 1\\nVOZ: Primera escena.",
        "VOZ: Primera escena."
    ]

    for muestra in muestras:

        prueba = leer_guion(muestra)

        assert len(prueba["escenas"]) == 1, (
            "Fallo del lector: " + repr(muestra)
        )

        assert prueba["escenas"][0]["voz"] == (
            "Primera escena."
        )

    prueba = leer_guion(
        "TÍTULO: Arica\n"
        "TEMA: cul\n"
        "ESCENA 1\n"
        "VOZ: Primera escena.\n"
        "VISUAL: Cinematografico\n"
        "ESCENA 2\n"
        "VOZ: Segunda escena.\n"
        "VISUAL: Collage\n"
        "FUENTES: https://novanews.cl"
    )

    assert len(prueba["escenas"]) == 2

    plan = dirigir(prueba)

    assert plan["escenas"][0]["familia"] == "cinema"
    assert plan["escenas"][1]["familia"] == "collage"

    print("AUTOPRUEBAS DEL DIRECTOR: OK")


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

    parser.add_argument(
        "--autoprueba",
        action="store_true"
    )

    args = parser.parse_args()

    assert len(FAMILIAS) == 10
    assert len(ESTILOS) == 100

    autoprueba()

    if args.autoprueba:
        return

    if args.catalogo:

        resultado = ESTILOS

    else:

        if not args.entrada:
            parser.error("Se requiere --entrada")

        texto = Path(args.entrada).read_text(
            encoding="utf-8-sig"
        )

        print("Caracteres recibidos:", len(texto))

        guion = leer_guion(texto)

        print(
            "Escenas reconocidas:",
            len(guion["escenas"])
        )

        if not guion["escenas"]:

            raise ValueError(
                "El guion no contiene escenas "
                "con una etiqueta VOZ valida."
            )

        resultado = dirigir(guion)

        for escena in resultado["escenas"]:

            print(
                "ESCENA",
                escena["numero"],
                "|",
                escena["familia"],
                "|",
                escena["estilo"]
            )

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
    print("PUBLICACION NO AUTORIZADA")


if __name__ == "__main__":
    main()
