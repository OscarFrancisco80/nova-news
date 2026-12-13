#!/usr/bin/env python3
"""
Nova News · Publicación automática en YouTube.

Se publica solo si la Versión está Aprobada (normal, nombre sin «No aprobado:»,
«Archivado:» ni «Borrador:») Y se pulsó «Publicar» en la página Videos.

Cada Versión debe traer como archivos adjuntos:
  - el video (.mp4)
  - la miniatura (.jpg o .png, máx. 2 MB)
  - youtube.json con los datos de publicación (ver docs/PUBLICACION_YOUTUBE.md)
"""
import datetime as dt
import json
import os
import re
import sys
import tempfile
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
ARCHIVOS_DATOS = ("youtube.json", "metadata.json")
PREFIJOS_EXCLUIR = ("borrador:", "no aprobado:", "archivado:", "rechazado:", "pendiente:")
PRIVACIDADES = ("public", "unlisted", "private")
INI, FIN = "<!-- NOVA-YOUTUBE-INICIO -->", "<!-- NOVA-YOUTUBE-FIN -->"
ACTIVO = os.environ.get("PUBLICACION_ACTIVA", "").strip().lower() == "si"
AHORA = dt.datetime.now(dt.timezone.utc)
resumen = []


class Faltante(Exception):
    pass


# ---------- GitHub ----------
def listar_releases():
    pagina = 1
    while True:
        r = requests.get(f"{GH}/repos/{REPO}/releases", headers=GH_HEADERS,
                         params={"per_page": 100, "page": pagina}, timeout=30)
        r.raise_for_status()
        datos = r.json()
        if not datos:
            return
        yield from datos
        pagina += 1


def es_aprobado(rel):
    """Aprobado = Versión normal (ni borrador ni Pre-release) cuyo NOMBRE no empieza con una marca
    de rechazo o archivo. Es la misma regla que usa la página Videos."""
    if rel.get("draft") or rel.get("prerelease"):
        return False
    return not (rel.get("name") or "").strip().lower().startswith(PREFIJOS_EXCLUIR)


def publicacion_solicitada(rel):
    """None si nadie pulsó Publicar; si no, los datos del pedido (puede traer una fecha)."""
    m = re.search(r"<!--\s*NOVA_PUBLICAR\s*(\{.*?\})?\s*-->", rel.get("body") or "", re.S)
    if not m:
        return None
    try:
        return json.loads(m.group(1)) if m.group(1) else {}
    except ValueError:
        return {}


def asset(rel, nombre=None, extension=None):
    for a in rel.get("assets", []):
        n = a["name"].lower()
        if (nombre and n == nombre.lower()) or (extension and n.endswith(extension)):
            return a
    return None


def descargar(a, carpeta):
    ruta = os.path.join(carpeta, a["name"])
    with requests.get(a["url"], headers={**GH_HEADERS, "Accept": "application/octet-stream"},
                      stream=True, timeout=300) as r:
        r.raise_for_status()
        with open(ruta, "wb") as f:
            for trozo in r.iter_content(1024 * 1024):
                f.write(trozo)
    return ruta


def anotar_en_release(rel, texto):
    """Escribe el resultado dentro de la descripción de la Versión."""
    body = rel.get("body") or ""
    bloque = f"{INI}\n{texto}\n{FIN}"
    if INI in body and FIN in body:
        body = re.sub(re.escape(INI) + ".*?" + re.escape(FIN), lambda _: bloque, body, flags=re.S)
    else:
        body = body.rstrip() + "\n\n" + bloque
    r = requests.patch(f"{GH}/repos/{REPO}/releases/{rel['id']}", headers=GH_HEADERS,
                       json={"body": body}, timeout=30)
    r.raise_for_status()


# ---------- Registro y avisos ----------
def cargar_registro():
    try:
        with open(REGISTRO, encoding="utf-8") as f:
            return json.load(f)
    except FileNotFoundError:
        return {}


def guardar_registro(reg):
    os.makedirs(os.path.dirname(REGISTRO), exist_ok=True)
    with open(REGISTRO, "w", encoding="utf-8") as f:
        json.dump(reg, f, ensure_ascii=False, indent=2, sort_keys=True)


def notificar(titulo, mensaje):
    tema = os.environ.get("NTFY_TOPIC")
    if tema:
        try:
            requests.post(f"https://ntfy.sh/{tema}", data=mensaje.encode(),
                          headers={"Title": titulo.encode("utf-8")}, timeout=15)
        except requests.RequestException:
            pass


# ---------- Validación ----------
def leer_datos(rel, carpeta):
    """Une los datos del video: bloque NOVA_META de las notas, metadata.json y, si existe,
    youtube.json (este último manda)."""
    meta = {}
    m = re.search(r"<!--NOVA_META\s*([\s\S]*?)\s*NOVA_META-->", rel.get("body") or "")
    if m:
        try:
            meta.update(json.loads(m.group(1)))
        except ValueError:
            pass
    for nombre in ("metadata.json", "youtube.json"):
        a = asset(rel, nombre=nombre)
        if a:
            try:
                with open(descargar(a, carpeta), encoding="utf-8") as f:
                    meta.update(json.load(f))
            except ValueError:
                raise Faltante(f"{nombre} no es un JSON válido")
    if not meta:
        raise Faltante("la Versión no trae datos (metadata.json)")
    etiquetas = meta.get("etiquetas") or meta.get("hashtags")
    if isinstance(etiquetas, str):
        etiquetas = re.split(r"[,\s]+", etiquetas)
    if isinstance(etiquetas, list):
        meta["etiquetas"] = [t for t in (str(x).strip().lstrip("#") for x in etiquetas) if t]
    if not meta.get("descripcion") and meta.get("resumen"):
        meta["descripcion"] = meta["resumen"]
    meta.setdefault("miniatura", "portada.jpg")
    meta.setdefault("para_ninos", False)  # noticias: audiencia general, no dirigida a niños
    return meta


def validar(meta, rel):
    faltan = []
    titulo = (meta.get("titulo") or "").strip()
    desc = (meta.get("descripcion") or "").strip()
    tags = meta.get("etiquetas")
    if not titulo:
        faltan.append("título")
    elif len(titulo) > 100 or "<" in titulo or ">" in titulo:
        faltan.append("título inválido (máx. 100 caracteres, sin < ni >)")
    if not desc:
        faltan.append("descripción")
    elif len(desc.encode("utf-8")) > 5000 or "<" in desc or ">" in desc:
        faltan.append("descripción inválida (máx. 5000 bytes, sin < ni >)")
    if not isinstance(tags, list) or not tags or not all(isinstance(t, str) and t.strip() for t in tags):
        faltan.append("etiquetas (lista no vacía)")
    elif sum(len(t) + (2 if " " in t else 0) + 1 for t in tags) > 500:
        faltan.append("etiquetas demasiado largas (máx. 500 caracteres en total)")
    if not isinstance(meta.get("para_ninos"), bool):
        faltan.append("audiencia: para_ninos debe ser true o false")
    if meta.get("privacidad", "public") not in PRIVACIDADES:
        faltan.append("privacidad debe ser public, unlisted o private")
    mini = meta.get("miniatura")
    a_mini = asset(rel, nombre=mini) if mini else None
    if not mini:
        faltan.append("miniatura")
    elif not a_mini:
        faltan.append(f"miniatura «{mini}» no está adjunta en la Versión")
    elif a_mini["size"] > 2 * 1024 * 1024 or not mini.lower().endswith((".jpg", ".jpeg", ".png")):
        faltan.append("miniatura inválida (JPG o PNG, máx. 2 MB)")
    if not asset(rel, extension=".mp4"):
        faltan.append("archivo de video .mp4")
    try:
        fecha_programada(meta)
    except ValueError:
        faltan.append("fecha_publicacion con formato inválido (usa 2026-12-12T08:30)")
    return faltan


def fecha_programada(meta):
    valor = (meta.get("fecha_publicacion") or "").strip()
    if not valor:
        return None
    f = dt.datetime.fromisoformat(valor)
    if f.tzinfo is None:
        f = f.replace(tzinfo=ZONA)  # sin zona = hora de Chile
    return f.astimezone(dt.timezone.utc)


# ---------- YouTube ----------
def cliente_youtube():
    cred = Credentials(
        None,
        refresh_token=os.environ["YT_REFRESH_TOKEN"],
        token_uri="https://oauth2.googleapis.com/token",
        client_id=os.environ["YT_CLIENT_ID"],
        client_secret=os.environ["YT_CLIENT_SECRET"],
        scopes=["https://www.googleapis.com/auth/youtube.upload",
                "https://www.googleapis.com/auth/youtube"],
    )
    return build("youtube", "v3", credentials=cred, cache_discovery=False)


def detalle(e):
    try:
        return json.loads(e.content)["error"]["message"]
    except Exception:
        return str(e)




def publicar(yt, rel, meta, carpeta):
    video = descargar(asset(rel, extension=".mp4"), carpeta)

    destino = meta.get("privacidad", "public")
    para_ninos = meta["para_ninos"]

    if destino not in ("public", "unlisted", "private"):
        raise ValueError(f"Privacidad no válida: {destino}")

    cuerpo = {
        "snippet": {
            "title": meta["titulo"].strip(),
            "description": meta["descripcion"].strip(),
            "tags": [t.strip() for t in meta["etiquetas"]],
            "categoryId": str(meta.get("categoria", "25")),
            "defaultLanguage": "es",
            "defaultAudioLanguage": "es",
        },
        "status": {
            "privacyStatus": destino,
            "selfDeclaredMadeForKids": para_ninos,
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

    respuesta = None

    while respuesta is None:
        estado, respuesta = pedido.next_chunk()
        if estado:
            print(f"SUBIDA: {int(estado.progress() * 100)}%")

    vid = respuesta["id"]

    print(f"VIDEO RECIBIDO POR YOUTUBE: {vid}")

    # Miniatura: un error no debe anular la subida.
    try:
        nombre_miniatura = meta.get("miniatura")

        if nombre_miniatura:
            ruta_miniatura = descargar(
                asset(rel, nombre=nombre_miniatura), carpeta
            )

            yt.thumbnails().set(
                videoId=vid,
                media_body=MediaFileUpload(ruta_miniatura),
            ).execute()

            print("MINIATURA: aplicada")

    except (HttpError, OSError, KeyError, ValueError) as e:
        print(f"AVISO: miniatura no aplicada: {detalle(e)}")

    # Verificación del estado real en YouTube.
    try:
        resultado = yt.videos().list(
            part="snippet,status",
            id=vid
        ).execute()

        elementos = resultado.get("items", [])

        if not elementos:
            return vid, "incompleto", (
                "YouTube recibió el video, pero todavía no aparece "
                "en la consulta de verificación."
            )

        real = elementos[0]["status"]["privacyStatus"]

        if real != destino:
            return vid, "restringido", (
                f"YouTube lo dejó como «{real}» en vez de «{destino}»."
            )

    except (HttpError, KeyError, IndexError) as e:
        return vid, "incompleto", (
            f"No se pudo verificar la visibilidad: {detalle(e)}"
        )

    print(f"PUBLICACIÓN VERIFICADA: https://www.youtube.com/watch?v={vid}")

    return vid, "publicado", ""




def recuperar_video(yt, video_id, destino="public"):
    """Recupera un video existente sin volver a subirlo."""

    if destino not in ("public", "unlisted", "private"):
        raise ValueError("Privacidad no válida")

    resultado = yt.videos().list(
        part="status",
        id=video_id
    ).execute()

    elementos = resultado.get("items", [])

    if not elementos:
        raise Faltante(
            f"No se encontró el video existente {video_id} en YouTube"
        )

    actual = elementos[0]["status"]["privacyStatus"]

    if actual != destino:
        yt.videos().update(
            part="status",
            body={
                "id": video_id,
                "status": {
                    "privacyStatus": destino
                }
            }
        ).execute()

    # Comprobar nuevamente la privacidad real.
    comprobacion = yt.videos().list(
        part="status",
        id=video_id
    ).execute()

    elementos = comprobacion.get("items", [])

    if not elementos:
        raise Faltante("No se pudo verificar el video recuperado")

    real = elementos[0]["status"]["privacyStatus"]

    if real != destino:
        raise Faltante(
            f"YouTube mantiene el video como {real}, "
            f"se solicitó {destino}"
        )

    print(f"VIDEO RECUPERADO: {video_id}")
    print(f"PRIVACIDAD VERIFICADA: {real}")

    return "publicado", ""

# ---------- Principal ----------
def registrar_error(reg, rel, msg):
    tag = rel["tag_name"]
    previo = reg.get(tag, {})
    resumen.append(f"| {tag} | ❌ {msg} |")
    if previo.get("ultimo_error") == msg:
        return  # no se repite el mismo aviso (también en modo prueba: alguien pulsó Publicar)
    reg[tag] = {**previo, "estado": "error", "ultimo_error": msg, "fecha": AHORA.isoformat()}
    try:
        anotar_en_release(rel, f"**YouTube:** ❌ no publicado — {msg}")
    except requests.RequestException:
        pass
    notificar("Nova News · YouTube: no publicado", f"{tag}: {msg}")


def main():
    reg = cargar_registro()
    yt = None
    hubo_error = False
    print("MODO:", "ACTIVO" if ACTIVO else "PRUEBA (no sube nada)")

    for rel in listar_releases():
        tag = rel["tag_name"]
        if not es_aprobado(rel):
            continue
        if reg.get(tag, {}).get("video_id") or "YOUTUBE_ID:" in (rel.get("body") or ""):
            continue  # ya subido: nunca se vuelve a subir
        pedido = publicacion_solicitada(rel)
        if pedido is None:
            continue  # aprobado, pero aún no se pulsó «Publicar»

        with tempfile.TemporaryDirectory() as carpeta:
            try:
                meta = leer_datos(rel, carpeta)
                if pedido.get("fecha"):
                    meta["fecha_publicacion"] = pedido["fecha"]
                faltan = validar(meta, rel)
                if faltan:
                    raise Faltante("falta o es inválido: " + "; ".join(faltan))
                cuando = fecha_programada(meta)
                if cuando and cuando > AHORA:
                    resumen.append(f"| {tag} | ⏳ programado para {cuando.astimezone(ZONA):%d-%m-%Y %H:%M} (Chile) |")
                    continue
                if not ACTIVO:
                    resumen.append(f"| {tag} | ✅ listo para publicar: {meta['titulo']} |")
                    nota = ("**YouTube:** 🧪 Modo prueba: los datos están correctos, pero la publicación está apagada "
                            "(variable PUBLICACION_YOUTUBE_ACTIVA = no). No se subió nada.")
                    if nota not in (rel.get("body") or ""):
                        try:
                            anotar_en_release(rel, nota)
                        except requests.RequestException:
                            pass
                    continue
                if yt is None:
                    yt = cliente_youtube()
                vid, estado, nota = publicar(yt, rel, meta, carpeta)
            except Faltante as e:
                hubo_error = True
                registrar_error(reg, rel, str(e))
                continue
            except HttpError as e:
                hubo_error = True
                registrar_error(reg, rel, f"error de YouTube: {detalle(e)}")
                continue
            except Exception as e:  # conexión, credenciales, descarga…
                hubo_error = True
                if "invalid_grant" in str(e):
                    registrar_error(reg, rel, "Google rechazó el acceso a YouTube (invalid_grant): el Refresh token caducó "
                                              "(en modo prueba dura 7 días), está mal copiado o no corresponde al ID de cliente y "
                                              "la clave guardados. Genera uno nuevo y revisa YT_CLIENT_ID, YT_CLIENT_SECRET y YT_REFRESH_TOKEN")
                else:
                    registrar_error(reg, rel, f"error de conexión o configuración: {e}")
                continue

        enlace = f"https://www.youtube.com/watch?v={vid}"
        reg[tag] = {"estado": estado, "video_id": vid, "enlace": enlace, "titulo": meta["titulo"],
                    "nota": nota, "fecha": AHORA.isoformat()}
        icono = "✅" if estado == "publicado" else "⚠️"
        texto = f"**YouTube:** {icono} {estado} — {enlace}\n{nota}\n<!-- YOUTUBE_ID:{vid} -->"
        try:
            anotar_en_release(rel, texto)
        except requests.RequestException:
            pass  # el registro .json igual queda guardado
        notificar(f"Nova News · YouTube: {estado}", f"{meta['titulo']}\n{enlace}\n{nota}".strip())
        resumen.append(f"| {tag} | {icono} {estado}: {enlace} {nota} |")
        if estado != "publicado":
            hubo_error = True

    guardar_registro(reg)
    salida = os.environ.get("GITHUB_STEP_SUMMARY")
    if salida:
        with open(salida, "a", encoding="utf-8") as f:
            f.write(f"## Publicación en YouTube ({'activa' if ACTIVO else 'modo prueba'})\n\n")
            f.write("| Versión | Resultado |\n|---|---|\n" + ("\n".join(resumen) or "| — | Nada pendiente |") + "\n")
    print("\n".join(resumen) or "Nada pendiente.")
    sys.exit(1 if hubo_error else 0)


if __name__ == "__main__":
    main()
