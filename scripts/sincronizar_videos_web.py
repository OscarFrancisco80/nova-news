#!/usr/bin/env python3
"""Sincroniza las publicaciones confirmadas de YouTube con data/videos.json.

No realiza solicitudes al hosting. Usa GitHub Contents API y el GITHUB_TOKEN
con permiso contents: write del workflow.
"""
from __future__ import annotations

import base64
import datetime as dt
import json
import os
import re
import sys
from typing import Any

import requests

REPO = os.environ.get("GITHUB_REPOSITORY", "").strip()
TOKEN = os.environ.get("GITHUB_TOKEN", "").strip()
API = "https://api.github.com"
RUTA_REGISTRO = "publicaciones/registro.json"
RUTA_CATALOGO = "data/videos.json"
RUTA_PORTADA = "data/portada.json"
ZONA = dt.timezone.utc

HEADERS = {
    "Authorization": f"Bearer {TOKEN}",
    "Accept": "application/vnd.github+json",
    "X-GitHub-Api-Version": "2022-11-28",
}

VIDEOS_INICIALES = [
    {
        "estado": "publicado",
        "video_id": "fqMMb91n8QA",
        "titulo": "Armada emite aviso de marejadas anormales desde Arica hasta el Golfo de Arauco",
        "tema": "gen",
        "categoria": "Chile",
        "descripcion": "La Armada emitió un aviso de marejadas anormales desde Arica hasta el Golfo de Arauco, que se extenderán por cuatro días.",
        "fuentes": ["24 Horas", "BioBioChile"],
        "url": "https://www.youtube.com/watch?v=fqMMb91n8QA",
        "miniatura": "https://img.youtube.com/vi/fqMMb91n8QA/maxresdefault.jpg",
    },
    {
        "estado": "publicado",
        "video_id": "0PpFNkOURU8",
        "titulo": "Oficialismo prepara cónclave en Cerro Castillo",
        "tema": "pol",
        "categoria": "Actualidad",
        "descripcion": "Oficialismo se reúne en secreto en Cerro Castillo en medio de la baja aprobación de Kast.",
        "fuentes": ["BioBioChile"],
        "url": "https://www.youtube.com/watch?v=0PpFNkOURU8",
        "miniatura": "https://img.youtube.com/vi/0PpFNkOURU8/maxresdefault.jpg",
    },
]


def api_get(url: str, **kwargs: Any) -> requests.Response:
    response = requests.get(url, headers=HEADERS, timeout=45, **kwargs)
    response.raise_for_status()
    return response


def api_json(url: str, **kwargs: Any) -> Any:
    return api_get(url, **kwargs).json()


def cargar_registro() -> dict[str, Any]:
    if not os.path.exists(RUTA_REGISTRO):
        print(f"AVISO: no existe {RUTA_REGISTRO}; no hay registros que sincronizar.")
        return {}
    with open(RUTA_REGISTRO, encoding="utf-8") as archivo:
        datos = json.load(archivo)
    return datos if isinstance(datos, dict) else {}


def listar_releases() -> list[dict[str, Any]]:
    salida: list[dict[str, Any]] = []
    pagina = 1
    while True:
        bloque = api_json(
            f"{API}/repos/{REPO}/releases",
            params={"per_page": 100, "page": pagina},
        )
        if not bloque:
            break
        salida.extend(bloque)
        if len(bloque) < 100:
            break
        pagina += 1
    return salida


def meta_desde_release(release: dict[str, Any]) -> dict[str, Any]:
    meta: dict[str, Any] = {}
    cuerpo = release.get("body") or ""
    coincidencia = re.search(
        r"<!--\s*NOVA_META\s*([\s\S]*?)\s*NOVA_META\s*-->",
        cuerpo,
    )
    if coincidencia:
        try:
            valor = json.loads(coincidencia.group(1).strip())
            if isinstance(valor, dict):
                meta.update(valor)
        except json.JSONDecodeError:
            print(f"AVISO: NOVA_META inválido en {release.get('tag_name')}.")

    for asset in release.get("assets", []):
        nombre = str(asset.get("name", "")).lower()
        if nombre not in ("metadata.json", "youtube.json"):
            continue
        try:
            respuesta = requests.get(
                asset.get("url") or asset.get("browser_download_url"),
                headers={**HEADERS, "Accept": "application/octet-stream"},
                timeout=90,
            )
            respuesta.raise_for_status()
            try:
                datos = respuesta.json()
            except ValueError:
                datos = json.loads(respuesta.content.decode("utf-8-sig"))
            if isinstance(datos, dict):
                meta.update(datos)
        except Exception as error:
            print(
                f"AVISO: no se pudo leer {nombre} "
                f"de {release.get('tag_name')}: {error}"
            )
    return meta


def narracion_desde_srt(release: dict[str, Any]) -> str:
    """Recupera el texto realmente narrado, no las instrucciones de producción."""
    asset = next((a for a in release.get("assets", [])
                  if str(a.get("name", "")).lower() == "subtitulos.srt"), None)
    if not asset:
        return ""
    respuesta = requests.get(
        asset.get("url") or asset.get("browser_download_url"),
        headers={**HEADERS, "Accept": "application/octet-stream"},
        timeout=90,
    )
    respuesta.raise_for_status()
    texto = respuesta.content.decode("utf-8-sig")
    partes = []
    for bloque in re.split(r"\n\s*\n", texto.replace("\r\n", "\n").strip()):
        lineas = bloque.splitlines()
        tiempo = next((i for i, linea in enumerate(lineas)
                      if re.match(r"^\s*\d{1,2}:\d{2}:\d{2}[,.]\d{3}\s+-->", linea)), None)
        if tiempo is None:
            continue
        frase = re.sub(r"\s+", " ", " ".join(lineas[tiempo+1:])).strip()
        if frase:
            partes.append(frase)
    return " ".join(partes)


def hashtags_desde_meta(meta: dict[str, Any]) -> list[str]:
    valor = meta.get("hashtags") or meta.get("etiquetas") or []
    if isinstance(valor, str):
        encontrados = re.findall(r"#[\w]+", valor, flags=re.UNICODE)
        valor = encontrados or re.split(r"[,;\s]+", valor)
    if not isinstance(valor, list):
        return []
    salida = []
    for etiqueta in valor:
        limpia = re.sub(r"[^\w]", "", str(etiqueta).strip().lstrip("#"), flags=re.UNICODE)
        if limpia and ("#" + limpia).casefold() not in {x.casefold() for x in salida}:
            salida.append("#" + limpia)
    return salida


def fecha_timestamp(valor: Any) -> int:
    if not valor:
        return 0
    try:
        fecha = dt.datetime.fromisoformat(str(valor).replace("Z", "+00:00"))
        if fecha.tzinfo is None:
            fecha = fecha.replace(tzinfo=ZONA)
        return int(fecha.timestamp())
    except (ValueError, TypeError, OverflowError):
        return 0


def categoria_y_tema(meta: dict[str, Any]) -> tuple[str, str]:
    tema = str(
        meta.get("tema")
        or meta.get("seccion")
        or meta.get("section")
        or ""
    ).strip().lower()
    categoria = str(
        meta.get("categoria_web")
        or meta.get("categoria_publicacion")
        or ""
    ).strip()

    if tema == "gen":
        return "gen", "Chile"
    if tema == "pol":
        return "pol", "Actualidad"

    candidata = str(meta.get("categoria") or categoria or "").strip()
    if candidata.isdigit() or not candidata:
        candidata = "Actualidad"
    if not tema:
        tema = (
            "pol"
            if candidata.lower() in (
                "actualidad", "política", "politica", "mundo"
            )
            else "gen"
        )
    return tema, candidata


def fuentes_normalizadas(meta: dict[str, Any]) -> list[str] | str:
    valor = (
        meta.get("fuentes")
        or meta.get("sources")
        or meta.get("fuente")
        or "Nova News"
    )
    if isinstance(valor, list):
        return [str(x).strip() for x in valor if str(x).strip()]
    if isinstance(valor, str):
        partes = [
            x.strip()
            for x in re.split(r"[,;\n]", valor)
            if x.strip()
        ]
        return partes or "Nova News"
    return "Nova News"


def registro_a_video(
    tag: str,
    fila: dict[str, Any],
    release: dict[str, Any],
) -> dict[str, Any] | None:
    estado = str(fila.get("estado") or "").strip().lower()
    video_id = str(fila.get("video_id") or "").strip()

    if estado != "publicado" or not re.fullmatch(
        r"[A-Za-z0-9_-]{11}", video_id
    ):
        return None

    if fila.get("privacidad_confirmada") not in (None, "public"):
        print(f"OMITIDO {video_id}: visibilidad pública no confirmada.")
        return None

    meta = meta_desde_release(release)
    privacidad = str(meta.get("privacidad") or "public").strip().lower()
    if privacidad == "private":
        print(f"OMITIDO {video_id}: el video está configurado como privado.")
        return None

    tema, categoria = categoria_y_tema(meta)
    titulo = str(
        fila.get("titulo")
        or meta.get("titulo")
        or release.get("name")
        or "Video Nova News"
    ).strip()
    descripcion = str(
        meta.get("descripcion")
        or meta.get("resumen")
        or meta.get("bajada")
        or ""
    ).strip()

    formato = " ".join(
        str(meta.get(k) or "")
        for k in (
            "formato",
            "tipo_video",
            "tipo",
            "orientacion",
            "duracion",
        )
    ).lower()
    es_short = any(p in formato for p in ("short", "vertical", "9:16"))
    url = (
        f"https://www.youtube.com/shorts/{video_id}"
        if es_short
        else f"https://www.youtube.com/watch?v={video_id}"
    )

    fecha = (
        fila.get("fecha")
        or release.get("published_at")
        or release.get("created_at")
        or ""
    )
    marca = fecha_timestamp(fecha)

    video: dict[str, Any] = {
        "estado": "publicado",
        "video_id": video_id,
        "titulo": titulo,
        "tema": tema,
        "categoria": categoria,
        "descripcion": descripcion,
        "fuentes": fuentes_normalizadas(meta),
        "url": url,
        "miniatura": (
            f"https://img.youtube.com/vi/{video_id}/maxresdefault.jpg"
        ),
        "fecha": fecha,
        "position": -marca if marca else 999,
        "release": tag,
    }
    if es_short:
        video["duracion"] = "Short vertical 9:16"
    return video


def leer_catalogo() -> tuple[dict[str, Any], str | None]:
    url = f"{API}/repos/{REPO}/contents/{RUTA_CATALOGO}"
    respuesta = requests.get(
        url,
        headers=HEADERS,
        params={"ref": "main"},
        timeout=45,
    )
    if respuesta.status_code == 404:
        return {"actualizado": "", "videos": []}, None

    respuesta.raise_for_status()
    contenido = respuesta.json()

    try:
        texto = base64.b64decode(contenido["content"]).decode("utf-8-sig")
        catalogo = json.loads(texto)
    except Exception as error:
        raise RuntimeError(
            f"El archivo {RUTA_CATALOGO} existe pero no es JSON válido: {error}"
        )

    if isinstance(catalogo, list):
        catalogo = {"actualizado": "", "videos": catalogo}
    if not isinstance(catalogo, dict):
        raise RuntimeError(
            f"{RUTA_CATALOGO} debe ser un objeto o una lista JSON."
        )
    if not isinstance(catalogo.get("videos"), list):
        catalogo["videos"] = []

    return catalogo, contenido.get("sha")


def guardar_catalogo(
    catalogo: dict[str, Any],
    sha: str | None,
) -> None:
    contenido = json.dumps(catalogo, ensure_ascii=False, indent=2) + "\n"
    cuerpo: dict[str, Any] = {
        "message": "Sincroniza videos publicados de YouTube con Nova News",
        "content": base64.b64encode(
            contenido.encode("utf-8")
        ).decode("ascii"),
        "branch": "main",
    }
    if sha:
        cuerpo["sha"] = sha

    respuesta = requests.put(
        f"{API}/repos/{REPO}/contents/{RUTA_CATALOGO}",
        headers=HEADERS,
        json=cuerpo,
        timeout=60,
    )
    respuesta.raise_for_status()


def leer_json_github(
    ruta: str,
) -> tuple[dict[str, Any], str | None]:
    respuesta = requests.get(
        f"{API}/repos/{REPO}/contents/{ruta}",
        headers=HEADERS,
        params={"ref": "main"},
        timeout=45,
    )
    if respuesta.status_code == 404:
        raise RuntimeError(
            f"No existe {ruta}; se detiene la sincronización "
            "para no crear una estructura incorrecta."
        )

    respuesta.raise_for_status()
    contenido = respuesta.json()

    try:
        datos = json.loads(
            base64.b64decode(contenido["content"]).decode("utf-8-sig")
        )
    except Exception as error:
        raise RuntimeError(f"{ruta} existe pero no es JSON válido: {error}")

    if not isinstance(datos, dict):
        raise RuntimeError(f"{ruta} debe contener un objeto JSON.")

    return datos, contenido.get("sha")


def guardar_json_github(
    ruta: str,
    datos: dict[str, Any],
    sha: str | None,
    mensaje: str,
) -> None:
    texto = json.dumps(datos, ensure_ascii=False, indent=2) + "\n"
    cuerpo: dict[str, Any] = {
        "message": mensaje,
        "content": base64.b64encode(
            texto.encode("utf-8")
        ).decode("ascii"),
        "branch": "main",
    }
    if sha:
        cuerpo["sha"] = sha

    respuesta = requests.put(
        f"{API}/repos/{REPO}/contents/{ruta}",
        headers=HEADERS,
        json=cuerpo,
        timeout=60,
    )
    respuesta.raise_for_status()


def sincronizar_portada(
    registro: dict[str, Any],
    releases: dict[str, dict[str, Any]],
) -> dict[str, dict[str, Any]]:
    portada, sha = leer_json_github(RUTA_PORTADA)
    notas = portada.get("notas")
    videos = portada.get("videos")

    if not isinstance(notas, list) or not isinstance(videos, list):
        raise RuntimeError(
            "data/portada.json no contiene las listas notas y videos; "
            "no se modificó."
        )

    actualizados = 0
    omitidos = 0
    permitidos: dict[str, dict[str, Any]] = {}

    for tag_registro, fila in registro.items():
        if (
            not isinstance(fila, dict)
            or str(fila.get("estado") or "").lower() != "publicado"
        ):
            continue

        news_id = str(fila.get("news_id") or "")
        video_nova_id = str(fila.get("video_id_nova") or "")
        release_tag = str(fila.get("release_tag") or tag_registro)
        yt_id = str(fila.get("video_id") or "")

        if not (
            news_id
            and video_nova_id
            and re.fullmatch(r"[A-Za-z0-9_-]{11}", yt_id)
        ):
            continue

        release = releases.get(release_tag)
        if not release:
            print(
                f"AVISO: no se encontró el Release {release_tag} "
                f"asociado al registro {tag_registro}."
            )
            omitidos += 1
            continue

        if fila.get("privacidad_confirmada") not in (None, "public"):
            print(f"AVISO: {release_tag} no tiene visibilidad pública confirmada.")
            omitidos += 1
            continue

        meta = meta_desde_release(release)
        if str(meta.get("privacidad") or "public").strip().lower() == "private":
            print(
                f"AVISO: {release_tag} es privado; "
                "no se mostrará en la portada pública."
            )
            omitidos += 1
            continue

        nota = next(
            (
                x for x in notas
                if isinstance(x, dict)
                and str(x.get("id")) == str(fila.get("nota_id"))
            ),
            None,
        )
        video = next(
            (
                x for x in videos
                if isinstance(x, dict)
                and str(x.get("id")) == video_nova_id
            ),
            None,
        )

        video_news_id = str((video or {}).get("news_id") or "").strip()
        if (
            not nota
            or not video
            or str(nota.get("news_id") or nota.get("id")) != news_id
            # Un news_id vacío en el video se puede completar SOLO porque
            # nota_id, video_nova_id y release_tag ya se localizaron exactamente.
            # Si existe un news_id distinto, nunca se fuerza la asociación.
            or (video_news_id and video_news_id != news_id)
        ):
            print(
                f"AVISO: no se encontró la pareja editorial "
                f"de {tag_registro}; no se inventó una asociación."
            )
            omitidos += 1
            continue

        if (
            nota.get("approval_status") != "aprobado"
            or video.get("approval_status") != "aprobado"
            or nota.get("status") not in ("revision", "aprobado")
            or video.get("status") not in ("revision", "aprobado")
            or str(video.get("release_tag") or "") != release_tag
        ):
            print(
                f"AVISO: la pareja de {tag_registro} ya no tiene "
                "aprobación conjunta o no coincide con el Release; "
                "se omitió."
            )
            omitidos += 1
            continue

        nota_antes = nota.copy()
        video_antes = video.copy()
        contenido_editorial: dict[str, Any] = {}

        # Para nuevas publicaciones: misma pieza audiovisual, texto narrado
        # y datos editoriales juntos. No se modifica el texto histórico.
        if fila.get("privacidad_confirmada") == "public":
            narracion = str(nota.get("narracion") or "").strip()
            if not narracion or nota.get("narracion_release_tag") != release_tag:
                try:
                    narracion = narracion_desde_srt(release)
                except Exception as error:
                    print(f"AVISO: no se pudo leer narración de {release_tag}: {error}")
                    narracion = ""
            hashtags = (
                hashtags_desde_meta(meta)
                or hashtags_desde_meta({"hashtags": nota.get("hashtags")})
            )
            titulo = str(
                nota.get("title")
                or meta.get("titulo")
                or fila.get("titulo")
                or ""
            ).strip()
            bajada = str(
                nota.get("summary")
                or meta.get("bajada")
                or meta.get("resumen")
                or meta.get("descripcion")
                or ""
            ).strip()
            # body es la nota periodística; nunca se reemplaza por la narración.
            body = str(nota.get("body") or "").strip()
            if not (narracion and hashtags and titulo and bajada and body):
                print(
                    f"AVISO: {release_tag} no tiene narración, hashtags, "
                    "titular, bajada y artículo completo; se omitió."
                )
                omitidos += 1
                continue

            enlace = f"https://www.youtube.com/watch?v={yt_id}"
            nota_id = str(nota.get("id") or fila.get("nota_id") or "")
            article_url = str(nota.get("article_url") or "").strip()
            source = nota.get("source") or ""
            source_url = nota.get("source_url") or ""
            contenido_editorial = {
                "news_id": news_id,
                "nota_id": nota_id,
                "release_tag": release_tag,
                "youtube_video_id": yt_id,
                "youtube_url": enlace,
                "titulo": titulo,
                "title": titulo,
                "bajada": bajada,
                "summary": bajada,
                "body": body,
                "narracion": narracion,
                "hashtags": hashtags,
                "article_url": article_url,
                "source": source,
                "source_url": source_url,
            }
            nota.update({
                "title": titulo, "summary": bajada,
                "narracion": narracion, "narracion_release_tag": release_tag,
                "hashtags": hashtags, "youtube_url": enlace,
                "youtube_video_id": yt_id, "video_id": video_nova_id,
                "release_tag": release_tag,
                "thumbnail": f"https://img.youtube.com/vi/{yt_id}/maxresdefault.jpg",
            })
            if not str(nota.get("guion") or "").strip():
                nota["guion"] = narracion
            # El artículo body se conserva íntegro; no se sustituye por el guion.
            video.update({
                "news_id": news_id,
                "nota_id": nota_id,
                "release_tag": release_tag,
                "youtube_video_id": yt_id,
                "youtube_url": enlace,
                "narracion": narracion,
                "hashtags": hashtags,
                "title": titulo,
                "summary": bajada,
                "body": body,
                "article_url": article_url,
                "source": source,
                "source_url": source_url,
            })

        fecha_actualizacion = (
            fila.get("fecha")
            or dt.datetime.now(dt.timezone.utc).isoformat()
        )

        nota.update({
            "status": "aprobado",
            "approval_status": "aprobado",
            "publication_status": "publicado",
            "updated": fecha_actualizacion,
        })

        video.update({
            "news_id": news_id,
            "nota_id": str(nota.get("id") or fila.get("nota_id") or ""),
            "status": "aprobado",
            "approval_status": "aprobado",
            "publication_status": "publicado",
            "youtube_url": (
                fila.get("enlace")
                or f"https://www.youtube.com/watch?v={yt_id}"
            ),
            "thumbnail": (
                f"https://img.youtube.com/vi/{yt_id}/maxresdefault.jpg"
            ),
            "youtube_video_id": yt_id,
            "release_tag": release_tag,
            "updated": fecha_actualizacion,
            "article_url": (
                nota.get("article_url")
                or video.get("article_url")
                or ""
            ),
            "source": nota.get("source") or video.get("source") or "",
            "source_url": (
                nota.get("source_url")
                or video.get("source_url")
                or ""
            ),
        })

        if nota != nota_antes or video != video_antes:
            actualizados += 1

        # Se autoriza el tag real del Release, no la clave histórica
        # que identifica el registro original de YouTube.
        permitidos[release_tag] = contenido_editorial

    if actualizados:
        portada["actualizado"] = dt.datetime.now(
            dt.timezone.utc
        ).isoformat()
        guardar_json_github(
            RUTA_PORTADA,
            portada,
            sha,
            "Sincroniza videos confirmados con su nota aprobada en portada",
        )

    print(
        f"PORTADA: parejas actualizadas: {actualizados}; "
        f"omitidas por vínculo no verificable: {omitidos}."
    )
    return permitidos


def main() -> None:
    if not REPO or not TOKEN:
        raise RuntimeError(
            "Faltan GITHUB_REPOSITORY o GITHUB_TOKEN."
        )

    registro = cargar_registro()
    releases = {
        str(x.get("tag_name")): x
        for x in listar_releases()
        if x.get("tag_name")
    }

    permitidos = sincronizar_portada(registro, releases)

    catalogo, sha = leer_catalogo()
    videos = catalogo["videos"]

    por_id: dict[str, dict[str, Any]] = {}
    for fila in videos:
        if not isinstance(fila, dict):
            continue
        vid = str(
            fila.get("video_id")
            or fila.get("youtube_id")
            or fila.get("id")
            or ""
        ).strip()
        if vid:
            por_id[vid] = fila

    # Conserva los videos iniciales ya publicados.
    for fila in VIDEOS_INICIALES:
        por_id.setdefault(fila["video_id"], fila.copy())

    agregados = 0
    actualizados = 0

    for tag_registro, fila in registro.items():
        if not isinstance(fila, dict):
            continue

        # El registro puede conservar su clave histórica, pero el Release
        # asociado se determina por release_tag cuando está disponible.
        release_tag = str(fila.get("release_tag") or tag_registro)

        if fila.get("news_id") and release_tag not in permitidos:
            print(
                f"OMITIDO {tag_registro}: no superó "
                "la verificación de la pareja editorial."
            )
            continue

        release = releases.get(release_tag)
        if not release:
            continue

        nuevo = registro_a_video(release_tag, fila, release)
        if not nuevo:
            continue

        if release_tag in permitidos:
            nuevo.update(permitidos[release_tag])
        vid = nuevo["video_id"]
        anterior = por_id.get(vid)

        if anterior:
            combinado = {
                **anterior,
                **{
                    k: v
                    for k, v in nuevo.items()
                    if v not in ("", [], None)
                },
            }
            if combinado != anterior:
                actualizados += 1
            por_id[vid] = combinado
        else:
            por_id[vid] = nuevo
            agregados += 1

    salida = list(por_id.values())
    salida.sort(
        key=lambda x: (
            int(x.get("position", 999))
            if str(x.get("position", "999")).lstrip("-").isdigit()
            else 999,
            str(x.get("titulo") or ""),
        )
    )

    catalogo["videos"] = salida

    if agregados or actualizados or sha is None:
        catalogo["actualizado"] = dt.datetime.now(
            dt.timezone.utc
        ).isoformat()
        guardar_catalogo(catalogo, sha)
        print(
            f"CATÁLOGO WEB SINCRONIZADO: {len(salida)} videos; "
            f"nuevos: {agregados}; actualizados: {actualizados}."
        )
        print(f"Archivo actualizado en GitHub: {RUTA_CATALOGO}")
    else:
        print(
            f"CATÁLOGO WEB SIN CAMBIOS: {len(salida)} videos; "
            "no se creó un commit innecesario."
        )


if __name__ == "__main__":
    try:
        main()
    except Exception as error:
        print(
            f"ERROR AL SINCRONIZAR CATÁLOGO WEB: {error}",
            file=sys.stderr,
        )
        raise
