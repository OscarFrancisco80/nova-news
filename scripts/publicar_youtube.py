
#!/usr/bin/env python3
"""
Nova News · Publicación automática en YouTube.

Reglas:
- Solo publica versiones aprobadas.
- Exige que se haya pulsado Publicar.
- Respeta fechas programadas en hora de Chile.
- Registra inmediatamente el ID recibido por YouTube.
- Recupera videos existentes sin volver a subirlos.
- Un fallo de miniatura no cancela la publicación.
- Evita duplicados cuando una subida queda en estado incierto.
"""

import datetime as dt
import json
import os
import re
import sys
import tempfile
import time
from zoneinfo import ZoneInfo

import requests
from google.oauth2.credentials import Credentials
from googleapiclient.discovery import build
from googleapiclient.errors import HttpError
from googleapiclient.http import MediaFileUpload

REPO = os.environ["GITHUB_REPOSITORY"]
GH = "https://api.github.com"

GH_HEADERS = {
    "Authorization": f"Bearer {os.environ['GITHUB_TOKEN']}",
    "Accept": "application/vnd.github+json",
}

ZONA = ZoneInfo("America/Santiago")
REGISTRO = "publicaciones/registro.json"

PREFIJOS_EXCLUIR = (
    "borrador:",
    "no aprobado:",
    "archivado:",
    "rechazado:",
    "pendiente:",
)

PRIVACIDADES = ("public", "unlisted", "private")

INI = "<!-- NOVA-YOUTUBE-INICIO -->"
FIN = "<!-- NOVA-YOUTUBE-FIN -->"

ACTIVO = (
    os.environ.get("PUBLICACION_ACTIVA", "").strip().lower() == "si"
)

AHORA = dt.datetime.now(dt.timezone.utc)
resumen = []


class Faltante(Exception):
    pass


# --------------------------------------------------
# GITHUB
# --------------------------------------------------

def listar_releases():
    pagina = 1

    while True:
        r = requests.get(
            f"{GH}/repos/{REPO}/releases",
            headers=GH_HEADERS,
            params={"per_page": 100, "page": pagina},
            timeout=30,
        )

        r.raise_for_status()
        datos = r.json()

        if not datos:
            return

        yield from datos
        pagina += 1


def es_aprobado(rel):
    if rel.get("draft") or rel.get("prerelease"):
        return False

    nombre = (rel.get("name") or "").strip().lower()

    return not nombre.startswith(PREFIJOS_EXCLUIR)


def publicacion_solicitada(rel):
    m = re.search(
        r"<!--\s*NOVA_PUBLICAR\s*(\{.*?\})?\s*-->",
        rel.get("body") or "",
        re.S,
    )

    if not m:
        return None

    try:
        return json.loads(m.group(1)) if m.group(1) else {}
    except ValueError:
        return {}


def obtener_id_release(rel):
    m = re.search(
        r"<!--\s*YOUTUBE_ID:([a-zA-Z0-9_-]+)\s*-->",
        rel.get("body") or "",
    )

    return m.group(1) if m else None


def asset(rel, nombre=None, extension=None):
    for a in rel.get("assets", []):
        n = a["name"].lower()

        if nombre and n == nombre.lower():
            return a

        if extension and n.endswith(extension):
            return a

    return None


def descargar(a, carpeta):
    if not a:
        raise Faltante("No se encontró el archivo adjunto.")

    ruta = os.path.join(carpeta, a["name"])

    with requests.get(
        a["url"],
        headers={
            **GH_HEADERS,
            "Accept": "application/octet-stream",
        },
        stream=True,
        timeout=300,
    ) as r:

        r.raise_for_status()

        with open(ruta, "wb") as f:
            for trozo in r.iter_content(1024 * 1024):
                if trozo:
                    f.write(trozo)

    return ruta


def anotar_en_release(rel, texto):
    body = rel.get("body") or ""

    bloque = f"{INI}\n{texto}\n{FIN}"

    if INI in body and FIN in body:
        body = re.sub(
            re.escape(INI) + ".*?" + re.escape(FIN),
            lambda _: bloque,
            body,
            flags=re.S,
        )
    else:
        body = body.rstrip() + "\n\n" + bloque

    r = requests.patch(
        f"{GH}/repos/{REPO}/releases/{rel['id']}",
        headers=GH_HEADERS,
        json={"body": body},
        timeout=30,
    )

    r.raise_for_status()


# --------------------------------------------------
# REGISTRO
# --------------------------------------------------

def cargar_registro():
    try:
        with open(REGISTRO, encoding="utf-8") as f:
            datos = json.load(f)

            if isinstance(datos, dict):
                return datos

    except FileNotFoundError:
        pass

    return {}


def guardar_registro(reg):
    os.makedirs(os.path.dirname(REGISTRO), exist_ok=True)

    temporal = REGISTRO + ".tmp"

    with open(temporal, "w", encoding="utf-8") as f:
        json.dump(
            reg,
            f,
            ensure_ascii=False,
            indent=2,
            sort_keys=True,
        )

    os.replace(temporal, REGISTRO)


def notificar(titulo, mensaje):
    tema = os.environ.get("NTFY_TOPIC")

    if not tema:
        return

    try:
        requests.post(
            f"https://ntfy.sh/{tema}",
            data=mensaje.encode(),
            headers={"Title": titulo.encode("utf-8")},
            timeout=15,
        )
    except requests.RequestException:
        pass


def registrar_error(reg, rel, msg):
    tag = rel["tag_name"]
    previo = reg.get(tag, {})

    resumen.append(f"| {tag} | ❌ {msg} |")

    reg[tag] = {
        **previo,
        "estado": (
            "revision_manual"
            if previo.get("estado") == "subiendo"
            else "error"
        ),
        "ultimo_error": msg,
        "fecha": AHORA.isoformat(),
    }

    guardar_registro(reg)

    try:
        anotar_en_release(
            rel,
            f"**YouTube:** ❌ no publicado — {msg}",
        )
    except requests.RequestException:
        pass

    notificar(
        "Nova News · YouTube: error",
        f"{tag}: {msg}",
    )


# --------------------------------------------------
# VALIDACIÓN
# --------------------------------------------------

def leer_datos(rel, carpeta):
    meta = {}

    m = re.search(
        r"<!--NOVA_META\s*([\s\S]*?)\s*NOVA_META-->",
        rel.get("body") or "",
    )

    if m:
        try:
            meta.update(json.loads(m.group(1)))
        except ValueError:
            pass

    for nombre in ("metadata.json", "youtube.json"):
        a = asset(rel, nombre=nombre)

        if a:
            ruta = descargar(a, carpeta)

            try:
                with open(ruta, encoding="utf-8") as f:
                    datos = json.load(f)

                if not isinstance(datos, dict):
                    raise Faltante(
                        f"{nombre} debe contener un objeto JSON."
                    )

                meta.update(datos)

            except json.JSONDecodeError:
                raise Faltante(f"{nombre} no es un JSON válido.")

    if not meta:
        raise Faltante("La Versión no trae datos de publicación.")

    etiquetas = meta.get("etiquetas") or meta.get("hashtags")

    if isinstance(etiquetas, str):
        etiquetas = re.split(r"[,\s]+", etiquetas)

    if isinstance(etiquetas, list):
        meta["etiquetas"] = [
            t for t in (
                str(x).strip().lstrip("#")
                for x in etiquetas
            )
            if t
        ]

    if not meta.get("descripcion") and meta.get("resumen"):
        meta["descripcion"] = meta["resumen"]

    meta.setdefault("miniatura", "portada.jpg")
    meta.setdefault("para_ninos", False)

    return meta


def fecha_programada(meta):
    valor = (meta.get("fecha_publicacion") or "").strip()

    if not valor:
        return None

    f = dt.datetime.fromisoformat(valor)

    if f.tzinfo is None:
        f = f.replace(tzinfo=ZONA)

    return f.astimezone(dt.timezone.utc)


def validar(meta, rel):
    faltan = []

    titulo = (meta.get("titulo") or "").strip()
    desc = (meta.get("descripcion") or "").strip()
    tags = meta.get("etiquetas")

    if not titulo:
        faltan.append("título")
    elif len(titulo) > 100 or "<" in titulo or ">" in titulo:
        faltan.append("título inválido")

    if not desc:
        faltan.append("descripción")
    elif len(desc.encode("utf-8")) > 5000 or "<" in desc or ">" in desc:
        faltan.append("descripción inválida")

    if (
        not isinstance(tags, list)
        or not tags
        or not all(isinstance(t, str) and t.strip() for t in tags)
    ):
        faltan.append("etiquetas inválidas")

    elif sum(
        len(t) + (2 if " " in t else 0) + 1
        for t in tags
    ) > 500:
        faltan.append("etiquetas demasiado largas")

    if not isinstance(meta.get("para_ninos"), bool):
        faltan.append("para_ninos debe ser true o false")

    if meta.get("privacidad", "public") not in PRIVACIDADES:
        faltan.append("privacidad inválida")

    mini = meta.get("miniatura")
    a_mini = asset(rel, nombre=mini) if mini else None

    if not mini:
        faltan.append("miniatura")

    elif not a_mini:
        faltan.append(f"miniatura {mini} no adjunta")

    elif (
        a_mini["size"] > 2 * 1024 * 1024
        or not mini.lower().endswith((".jpg", ".jpeg", ".png"))
    ):
        faltan.append("miniatura inválida")

    if not asset(rel, extension=".mp4"):
        faltan.append("video MP4")

    try:
        fecha_programada(meta)
    except (ValueError, TypeError):
        faltan.append("fecha_publicacion inválida")

    return faltan


# --------------------------------------------------
# YOUTUBE
# --------------------------------------------------

def cliente_youtube():
    cred = Credentials(
        None,
        refresh_token=os.environ["YT_REFRESH_TOKEN"],
        token_uri="https://oauth2.googleapis.com/token",
        client_id=os.environ["YT_CLIENT_ID"],
        client_secret=os.environ["YT_CLIENT_SECRET"],
        scopes=[
            "https://www.googleapis.com/auth/youtube.upload",
            "https://www.googleapis.com/auth/youtube",
        ],
    )

    return build(
        "youtube",
        "v3",
        credentials=cred,
        cache_discovery=False,
    )


def detalle(e):
    """Entrega el diagnóstico completo del error devuelto por Google."""

    try:
        contenido = e.content

        if isinstance(contenido, bytes):
            contenido = contenido.decode(
                "utf-8",
                errors="replace",
            )

        datos = json.loads(contenido)
        error = datos.get("error", {})

        if isinstance(error, str):
            return (
                f"HTTP {getattr(e.resp, 'status', 'desconocido')} "
                f"| {error}"
            )

        mensaje = error.get(
            "message",
            "Sin mensaje de Google",
        )

        motivos = []

        for item in error.get("errors", []):
            if isinstance(item, dict):
                motivo = item.get("reason")

                if motivo and motivo not in motivos:
                    motivos.append(motivo)

        estado = getattr(
            e.resp,
            "status",
            "desconocido",
        )

        razon = (
            ", ".join(motivos)
            if motivos
            else "no especificado"
        )

        return (
            f"HTTP {estado} | "
            f"motivo: {razon} | "
            f"detalle: {mensaje}"
        )

    except (ValueError, TypeError, AttributeError):
        estado = getattr(
            getattr(e, "resp", None),
            "status",
            "desconocido",
        )

        return f"HTTP {estado} | {str(e)}"


def verificar_video(yt, video_id, destino):
    """Consulta el estado real del video."""

    for intento in range(3):
        resultado = yt.videos().list(
            part="snippet,status",
            id=video_id,
        ).execute()

        elementos = resultado.get("items", [])

        if elementos:
            real = elementos[0]["status"]["privacyStatus"]

            if real == destino:
                return True

        if intento < 2:
            time.sleep(5)

    return False


def recuperar_video(yt, video_id, destino="public"):
    """Recupera un video existente sin volver a subirlo."""

    if destino not in PRIVACIDADES:
        raise ValueError("Privacidad no válida.")

    resultado = yt.videos().list(
        part="status",
        id=video_id,
    ).execute()

    elementos = resultado.get("items", [])

    if not elementos:
        raise Faltante(
            f"No se encontró el video {video_id} en YouTube."
        )

    actual = elementos[0]["status"]["privacyStatus"]

    if actual != destino:
        yt.videos().update(
            part="status",
            body={
                "id": video_id,
                "status": {
                    "privacyStatus": destino,
                },
            },
        ).execute()

    if not verificar_video(yt, video_id, destino):
        raise Faltante(
            f"No se pudo verificar la privacidad {destino}."
        )

    print(f"VIDEO RECUPERADO: {video_id}")

    return "publicado", ""


def aplicar_miniatura(yt, rel, meta, carpeta, video_id):
    """La miniatura nunca cancela la publicación."""

    try:
        nombre = meta.get("miniatura")

        if not nombre:
            return "Miniatura no configurada."

        a = asset(rel, nombre=nombre)

        if not a:
            return "Miniatura no encontrada."

        ruta = descargar(a, carpeta)

        yt.thumbnails().set(
            videoId=video_id,
            media_body=MediaFileUpload(ruta),
        ).execute()

        print("MINIATURA: aplicada")

        return ""

    except Exception as e:
        mensaje = (
            detalle(e)
            if isinstance(e, HttpError)
            else str(e)
        )

        print(f"AVISO MINIATURA: {mensaje}")

        return f"Miniatura pendiente: {mensaje}"


def publicar(yt, rel, meta, carpeta, al_recibir_id):
    video = descargar(
        asset(rel, extension=".mp4"),
        carpeta,
    )

    destino = meta.get("privacidad", "public")

    cuerpo = {
        "snippet": {
            "title": meta["titulo"].strip(),
            "description": meta["descripcion"].strip(),
            "tags": meta["etiquetas"],
            "categoryId": str(meta.get("categoria", "25")),
            "defaultLanguage": "es",
            "defaultAudioLanguage": "es",
        },
        "status": {
            "privacyStatus": destino,
            "selfDeclaredMadeForKids": meta["para_ninos"],
        },
    }

    pedido = yt.videos().insert(
        part="snippet,status",
        body=cuerpo,
        media_body=MediaFileUpload(
            video,
            mimetype="video/mp4",
            chunksize=8 * 1024 * 1024,
            resumable=True,
        ),
    )

    # Desde este momento una interrupción puede dejar
    # una subida incierta. No se debe repetir a ciegas.
    al_recibir_id(None)

    respuesta = None

    while respuesta is None:
        estado, respuesta = pedido.next_chunk()

        if estado:
            print(
                f"SUBIDA: {int(estado.progress() * 100)}%"
            )

    vid = respuesta["id"]

    # Guardar inmediatamente el ID, antes de la miniatura.
    al_recibir_id(vid)

    print(f"VIDEO RECIBIDO POR YOUTUBE: {vid}")

    aviso_miniatura = aplicar_miniatura(
        yt,
        rel,
        meta,
        carpeta,
        vid,
    )

    if not verificar_video(yt, vid, destino):
        return (
            vid,
            "incompleto",
            "YouTube recibió el video, pero no se pudo "
            "confirmar su privacidad. " + aviso_miniatura,
        )

    enlace = f"https://www.youtube.com/watch?v={vid}"

    print(f"PUBLICACIÓN VERIFICADA: {enlace}")

    return vid, "publicado", aviso_miniatura


# --------------------------------------------------
# PROCESO PRINCIPAL
# --------------------------------------------------

def main():
    reg = cargar_registro()

    yt = None
    hubo_error = False

    print(
        "MODO:",
        "ACTIVO" if ACTIVO else "PRUEBA (no sube nada)",
    )

    for rel in listar_releases():
        tag = rel["tag_name"]

        if not es_aprobado(rel):
            continue

        pedido = publicacion_solicitada(rel)

        if pedido is None:
            continue

        previo = reg.get(tag, {})
        video_id = previo.get("video_id") or obtener_id_release(rel)

        # Una subida interrumpida sin ID no se repite automáticamente.
        if previo.get("estado") == "revision_manual" and not video_id:
            resumen.append(
                f"| {tag} | ⚠️ Revisión manual: subida incierta. |"
            )
            continue

        with tempfile.TemporaryDirectory() as carpeta:

            try:
                meta = leer_datos(rel, carpeta)

                if pedido.get("fecha"):
                    meta["fecha_publicacion"] = pedido["fecha"]

                faltan = validar(meta, rel)

                if faltan:
                    raise Faltante(
                        "Falta o es inválido: " + "; ".join(faltan)
                    )

                cuando = fecha_programada(meta)

                if cuando and cuando > AHORA:
                    resumen.append(
                        f"| {tag} | ⏳ Programado para "
                        f"{cuando.astimezone(ZONA):%d-%m-%Y %H:%M} Chile |"
                    )
                    continue

                if not ACTIVO:
                    resumen.append(
                        f"| {tag} | 🧪 Listo para publicar: "
                        f"{meta['titulo']} |"
                    )
                    continue

                if yt is None:
                    yt = cliente_youtube()

                # Recuperación: no volver a subir un video existente.
                if video_id:
                    estado, nota = recuperar_video(
                        yt,
                        video_id,
                        meta.get("privacidad", "public"),
                    )

                    aviso_miniatura = aplicar_miniatura(
                        yt,
                        rel,
                        meta,
                        carpeta,
                        video_id,
                    )

                    if aviso_miniatura:
                        nota = (
                            (nota + " " if nota else "")
                            + aviso_miniatura
                        )

                else:

                    def guardar_id(vid):
                        if vid is None:
                            reg[tag] = {
                                **previo,
                                "estado": "subiendo",
                                "titulo": meta["titulo"],
                                "fecha": AHORA.isoformat(),
                            }
                        else:
                            reg[tag] = {
                                **previo,
                                "estado": "recibido",
                                "video_id": vid,
                                "titulo": meta["titulo"],
                                "fecha": AHORA.isoformat(),
                            }

                        guardar_registro(reg)

                    vid, estado, nota = publicar(
                        yt,
                        rel,
                        meta,
                        carpeta,
                        guardar_id,
                    )

                    video_id = vid

                enlace = (
                    f"https://www.youtube.com/watch?v={video_id}"
                )

                reg[tag] = {
                    **reg.get(tag, {}),
                    "estado": estado,
                    "video_id": video_id,
                    "enlace": enlace,
                    "titulo": meta["titulo"],
                    "nota": nota,
                    "fecha": AHORA.isoformat(),
                }

                guardar_registro(reg)

                icono = "✅" if estado == "publicado" else "⚠️"

                texto = (
                    f"**YouTube:** {icono} {estado} — {enlace}\n"
                    f"{nota}\n"
                    f"<!-- YOUTUBE_ID:{video_id} -->"
                )

                try:
                    anotar_en_release(rel, texto)
                except requests.RequestException as e:
                    print(
                        f"AVISO: no se pudo actualizar Release: {e}"
                    )

                notificar(
                    f"Nova News · YouTube: {estado}",
                    f"{meta['titulo']}\n{enlace}\n{nota}".strip(),
                )

                resumen.append(
                    f"| {tag} | {icono} {estado}: {enlace} {nota} |"
                )

                if estado != "publicado":
                    hubo_error = True

            except Faltante as e:
                hubo_error = True
                registrar_error(reg, rel, str(e))
                continue

            except HttpError as e:
                hubo_error = True
                registrar_error(
                    reg,
                    rel,
                    f"Error de YouTube: {detalle(e)}",
                )
                continue

            except Exception as e:
                hubo_error = True

                mensaje = str(e)

                if "invalid_grant" in mensaje:
                    mensaje = (
                        "Google rechazó el acceso a YouTube "
                        "(invalid_grant). Revisa el Refresh Token, "
                        "Client ID y Client Secret."
                    )
                else:
                    mensaje = (
                        f"Error de conexión o configuración: {mensaje}"
                    )

                registrar_error(reg, rel, mensaje)
                continue

    guardar_registro(reg)

    salida = os.environ.get("GITHUB_STEP_SUMMARY")

    if salida:
        with open(salida, "a", encoding="utf-8") as f:
            f.write(
                f"## Publicación en YouTube "
                f"({'activa' if ACTIVO else 'modo prueba'})\n\n"
            )

            f.write(
                "| Versión | Resultado |\n"
                "|---|---|\n"
            )

            f.write(
                "\n".join(resumen)
                or "| — | Nada pendiente |"
            )

            f.write("\n")

    print("\n".join(resumen) or "Nada pendiente.")

    sys.exit(1 if hubo_error else 0)


if __name__ == "__main__":
    main()
