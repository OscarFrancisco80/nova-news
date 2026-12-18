
import argparse
import hashlib
import html
import json
import re
import unicodedata
from pathlib import Path

import requests
from requests.adapters import HTTPAdapter
from urllib3.util.retry import Retry
from PIL import Image

API = "https://commons.wikimedia.org/w/api.php"

SESSION = requests.Session()
SESSION.headers.update({
    "User-Agent":
        "NovaStudio100/1.0 (https://novanews.cl)"
})

SESSION.mount(
    "https://",
    HTTPAdapter(max_retries=Retry(
        total=2,
        backoff_factor=1,
        status_forcelist=[429, 500, 502, 503, 504]
    ))
)

MAX_BYTES = 80 * 1024 * 1024

STOP = set("""
de del la las el los un una en por para con
the of in and a an view photo image fotografia
video paisaje vista panoramica panoramic
""".split())

EXTENSIONES = {
    "image/jpeg": ".jpg",
    "image/png": ".png",
    "image/webp": ".webp",
    "video/webm": ".webm",
    "video/ogg": ".ogv",
    "video/mp4": ".mp4"
}


def limpiar(valor):
    return html.unescape(
        re.sub(r"<[^>]+>", " ", str(valor))
    ).strip()


def normalizar(texto):
    texto = unicodedata.normalize("NFKD", texto)
    return "".join(
        c for c in texto
        if not unicodedata.combining(c)
    ).lower()


def palabras(texto):
    return {
        p for p in re.findall(
            r"[a-z0-9]+",
            normalizar(texto)
        )
        if len(p) > 2 and p not in STOP
    }


def meta(info, clave):
    return limpiar(
        info.get("extmetadata", {})
        .get(clave, {})
        .get("value", "")
    )


def licencia_valida(info):
    nombre = meta(info, "LicenseShortName")
    url = meta(info, "LicenseUrl")
    autor = meta(info, "Artist")

    licencia = normalizar(nombre)

    if licencia.startswith(("cc by ", "cc by-sa ")):
        if (
            autor
            and url.startswith(
                "https://creativecommons.org/licenses/"
            )
        ):
            return True

    if licencia in (
        "cc0",
        "cc0 1.0",
        "public domain",
        "pdm"
    ):
        return True

    return False


def buscar(consulta):
    respuesta = SESSION.get(
        API,
        params={
            "action": "query",
            "format": "json",
            "formatversion": 2,
            "generator": "search",
            "gsrsearch": consulta,
            "gsrnamespace": 6,
            "gsrlimit": 30,
            "prop": "imageinfo|categories",
            "cllimit": 50,
            "iiprop": "url|size|mime|extmetadata",
            "iiurlwidth": 1800
        },
        timeout=35
    )

    respuesta.raise_for_status()

    datos = respuesta.json()

    if "error" in datos:
        raise RuntimeError(datos["error"])

    return datos.get("query", {}).get("pages", [])


def evaluar(pagina, consulta):
    infos = pagina.get("imageinfo", [])

    if not infos:
        return None

    info = infos[0]

    mime = info.get("mime", "")

    if mime not in EXTENSIONES:
        return None

    if not licencia_valida(info):
        return None

    if info.get("width", 0) < 720:
        return None

    if info.get("height", 0) < 400:
        return None

    titulo = pagina.get("title", "")

    descripcion = meta(info, "ImageDescription")

    categorias = " ".join(
        c.get("title", "")
        for c in pagina.get("categories", [])
    )

    requeridas = palabras(consulta)

    if not requeridas:
        return None

    texto = " ".join([
        titulo,
        descripcion,
        categorias
    ])

    disponibles = palabras(texto)

    coincidencias = requeridas & disponibles

    puntuacion = (
        len(coincidencias) / len(requeridas)
    )

    # No se amplía la búsqueda a temas genéricos.
    # Todas las palabras relevantes deben aparecer.
    if puntuacion < 1.0:
        return None

    titulo_palabras = palabras(titulo)

    puntuacion_titulo = len(
        requeridas & titulo_palabras
    )

    tipo = (
        "video"
        if mime.startswith("video/")
        else "fotografia"
    )

    url = (
        info.get("thumburl") or info.get("url")
        if tipo == "fotografia"
        else info.get("url")
    )

    if not url:
        return None

    return {
        "titulo": titulo,
        "descripcion": descripcion,
        "autor": meta(info, "Artist"),
        "licencia": meta(info, "LicenseShortName"),
        "licencia_url": meta(info, "LicenseUrl"),
        "credito": meta(info, "Credit"),
        "fuente": info.get("descriptionurl", ""),
        "url": url,
        "original": info.get("url", ""),
        "mime": mime,
        "tipo": tipo,
        "puntuacion": puntuacion,
        "puntuacion_titulo": puntuacion_titulo,
        "coincidencias": sorted(coincidencias),
        "validacion_metadatos": True,
        "validacion_visual": "pendiente",
        "aprobado": False
    }


def descargar(recurso, destino, huellas):
    temporal = destino.with_suffix(".tmp")

    try:
        with SESSION.get(
            recurso["url"],
            stream=True,
            timeout=(15, 60)
        ) as respuesta:

            respuesta.raise_for_status()

            total = 0

            with temporal.open("wb") as archivo:
                for bloque in respuesta.iter_content(
                    chunk_size=65536
                ):
                    total += len(bloque)

                    if total > MAX_BYTES:
                        raise ValueError(
                            "Recurso demasiado pesado"
                        )

                    archivo.write(bloque)

        if recurso["tipo"] == "fotografia":
            with Image.open(temporal) as imagen:
                imagen.verify()

            with Image.open(temporal) as imagen:
                imagen = imagen.convert("RGB")
                imagen.thumbnail((2400, 2400))

                huella = hashlib.sha256(
                    imagen.resize((64, 64)).tobytes()
                ).hexdigest()

                if huella in huellas:
                    return False

                destino = destino.with_suffix(".jpg")

                imagen.save(
                    destino,
                    quality=94,
                    optimize=True
                )

        else:
            huella = hashlib.sha256(
                temporal.read_bytes()
            ).hexdigest()

            if huella in huellas:
                return False

            temporal.replace(destino)

        huellas.add(huella)

        recurso["archivo"] = destino.name
        recurso["sha256_recurso"] = huella

        return True

    finally:
        temporal.unlink(missing_ok=True)


def resolver(direccion, carpeta):
    carpeta.mkdir(
        parents=True,
        exist_ok=True
    )

    huellas = set()
    originales = set()
    informe = []

    for escena in direccion["escenas"]:

        numero = escena["numero"]

        consulta = escena.get(
            "consulta_visual", ""
        ).strip()

        registro = {
            "escena": numero,
            "consulta": consulta,
            "estado": "sin_recurso",
            "candidatos": [],
            "errores": [],
            "alternativa": "grafismo_editorial",
            "aprobado": False
        }

        if not consulta:
            informe.append(registro)
            continue

        print(
            f"ESCENA {numero}: {consulta}",
            flush=True
        )

        try:
            paginas = buscar(consulta)

            candidatos = [
                r for pagina in paginas
                if (r := evaluar(
                    pagina, consulta
                )) is not None
            ]

            candidatos.sort(
                key=lambda r: (
                    r["puntuacion"],
                    r["puntuacion_titulo"],
                    r["tipo"] == "video"
                ),
                reverse=True
            )

            for recurso in candidatos:

                if recurso["original"] in originales:
                    continue

                extension = EXTENSIONES[
                    recurso["mime"]
                ]

                indice = len(
                    registro["candidatos"]
                ) + 1

                destino = carpeta / (
                    f"escena_{numero:02d}_"
                    f"recurso_{indice:02d}"
                    f"{extension}"
                )

                try:
                    if descargar(
                        recurso,
                        destino,
                        huellas
                    ):
                        originales.add(
                            recurso["original"]
                        )

                        registro["candidatos"].append(
                            recurso
                        )

                        registro["estado"] = (
                            "pendiente_revision_visual"
                        )

                except Exception as error:
                    registro["errores"].append(
                        str(error)
                    )

                if len(
                    registro["candidatos"]
                ) >= 3:
                    break

        except Exception as error:
            registro["errores"].append(
                str(error)
            )

        informe.append(registro)

    return {
        "sistema": "NOVA STUDIO 100",
        "version": "1.0",
        "escenas": informe,
        "revision_humana_obligatoria": True,
        "publicacion_autorizada": False
    }


def main():
    parser = argparse.ArgumentParser()

    parser.add_argument(
        "--direccion",
        required=True
    )

    parser.add_argument(
        "--salida",
        default="recursos"
    )

    args = parser.parse_args()

    direccion = json.loads(
        Path(args.direccion).read_text(
            encoding="utf-8"
        )
    )

    carpeta = Path(args.salida)

    resultado = resolver(
        direccion,
        carpeta
    )

    archivo = carpeta / "recursos.json"

    archivo.write_text(
        json.dumps(
            resultado,
            ensure_ascii=False,
            indent=2
        ),
        encoding="utf-8"
    )

    print("RECURSOS PROCESADOS")

    for escena in resultado["escenas"]:
        print(
            "Escena",
            escena["escena"],
            "-",
            escena["estado"],
            "-",
            len(escena["candidatos"]),
            "candidatos"
        )

    print("Revision editorial obligatoria")
    print("Publicacion no autorizada")


if __name__ == "__main__":
    main()
