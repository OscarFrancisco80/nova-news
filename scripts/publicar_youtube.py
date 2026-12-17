#!/usr/bin/env python3
"""
Nova News · Publicación automática en YouTube.

Se publica solo si la Versión está Aprobada y existe autorización explícita
del editor. Antes de subir, valida la pareja nota/video y la validación técnica.
Nunca vuelve a subir un video que ya tenga una URL válida de YouTube en portada.json.
"""
import datetime as dt
import json
import os
import re
import sys
import tempfile
import time
from zoneinfo import ZoneInfo
from urllib.parse import urlparse, parse_qs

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
RUTA_PORTADA = "data/portada.json"
PREFIJOS_EXCLUIR = ("borrador:", "no aprobado:", "archivado:", "rechazado:", "pendiente:")
PRIVACIDADES = ("public", "unlisted", "private")
INI, FIN = "<!-- NOVA-YOUTUBE-INICIO -->", "<!-- NOVA-YOUTUBE-FIN -->"
ACTIVO = os.environ.get("PUBLICACION_ACTIVA", "").strip().lower() == "si"
REVISAR_RELEASE = os.environ.get("REVISAR_RELEASE", "").strip()
AHORA = dt.datetime.now(dt.timezone.utc)
resumen = []


class Faltante(Exception):
    pass


# ---------- GitHub ----------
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
    """Exige aprobación explícita para etiquetas históricas de borrador."""
    if rel.get("draft") or rel.get("prerelease"):
        return False

    nombre = (rel.get("name") or "").strip().lower()
    tag = (rel.get("tag_name") or "").strip().lower()

    if nombre.startswith(PREFIJOS_EXCLUIR):
        return False

    if tag.startswith(("borrador-", "borrador_", "draft-")):
        return nombre.startswith("aprobado:")

    return True


def publicacion_solicitada(rel):
    """None si no existe la autorización final del editor; si existe, devuelve su vínculo."""
    m = re.search(r"<!--\s*NOVA_PUBLICAR\s*(\{.*?\})?\s*-->", rel.get("body") or "", re.S)
    if not m:
        return None
    try:
        return json.loads(m.group(1)) if m.group(1) else {}
    except ValueError:
        return {}


def marcador(rel, nombre):
    patron = r"<!--\s*" + re.escape(nombre) + r"\s*(\{.*?\})?\s*-->"
    m = re.search(patron, rel.get("body") or "", re.S)
    if not m:
        return None
    try:
        return json.loads(m.group(1)) if m.group(1) else {}
    except ValueError:
        raise Faltante(f"marcador {nombre} no contiene JSON válido")


def cargar_portada():
    url = f"{GH}/repos/{REPO}/contents/{RUTA_PORTADA}"
    r = requests.get(url, headers=GH_HEADERS, params={"ref": "main"}, timeout=30)
    r.raise_for_status()
    try:
        import base64
        datos = json.loads(base64.b64decode(r.json()["content"]).decode("utf-8-sig"))
    except Exception as e:
        raise Faltante(f"no se pudo leer {RUTA_PORTADA}: {e}")
    if (
        not isinstance(datos, dict)
        or not isinstance(datos.get("notas"), list)
        or not isinstance(datos.get("videos"), list)
    ):
        raise Faltante(f"{RUTA_PORTADA} no contiene listas notas y videos")
    return datos


def extraer_id_youtube(url):
    """Devuelve el ID de un video de YouTube o None si la URL no es reconocible."""
    try:
        parsed = urlparse(str(url or "").strip())
        host = (parsed.hostname or "").lower()
        if parsed.scheme not in ("http", "https"):
            return None
        if host in ("youtu.be", "www.youtu.be"):
            video_id = parsed.path.strip("/").split("/")[0]
        elif host in ("youtube.com", "www.youtube.com", "m.youtube.com"):
            if parsed.path == "/watch":
                video_id = parse_qs(parsed.query).get("v", [""])[0]
            else:
                match = re.fullmatch(r"/(?:shorts|embed|live)/([A-Za-z0-9_-]{11})/?", parsed.path)
                video_id = match.group(1) if match else ""
        else:
            return None
        return video_id if re.fullmatch(r"[A-Za-z0-9_-]{11}", video_id) else None
    except ValueError:
        return None


def validar_pareja(rel, pedido):
    pareja = marcador(rel, "NOVA_PAREJA")
    if not isinstance(pareja, dict):
        raise Faltante("el Release no tiene vínculo NOVA_PAREJA")

    for campo in ("news_id", "nota_id", "video_id", "release_tag", "request_id"):
        if not pareja.get(campo):
            raise Faltante(f"falta {campo} en NOVA_PAREJA")

    if pareja.get("release_tag") != rel.get("tag_name"):
        raise Faltante("el tag del Release no coincide con NOVA_PAREJA")

    if not isinstance(pedido, dict) or any(
        pedido.get(k) != pareja.get(k)
        for k in ("news_id", "nota_id", "video_id", "release_tag", "request_id")
    ):
        raise Faltante("NOVA_PUBLICAR no coincide con el vínculo aprobado")

    portada = cargar_portada()
    nota = next(
        (x for x in portada["notas"] if str(x.get("id")) == str(pareja["nota_id"])),
        None,
    )
    video = next(
        (x for x in portada["videos"] if str(x.get("id")) == str(pareja["video_id"])),
        None,
    )

    if not nota or not video:
        raise Faltante("no existe la nota o el video vinculado en data/portada.json")

    news_id = str(pareja["news_id"])
    if str(nota.get("news_id") or nota.get("id")) != news_id or str(video.get("news_id") or "") != news_id:
        raise Faltante("nota y video no comparten el mismo news_id")

    if nota.get("approval_status") != "aprobado" or video.get("approval_status") != "aprobado":
        raise Faltante("la nota y el video no tienen aprobación editorial conjunta")

    if nota.get("status") not in ("revision", "aprobado") or video.get("status") not in ("revision", "aprobado"):
        raise Faltante("la nota o el video dejaron de estar habilitados para publicación")

    if str(video.get("release_tag") or "") != str(rel.get("tag_name")):
        raise Faltante("el video aprobado no apunta a este Release")

    return {"pareja": pareja, "nota": nota, "video": video}


def asset(rel, nombre=None, extension=None):
    for a in rel.get("assets", []):
        n = a["name"].lower()
        if (nombre and n == nombre.lower()) or (extension and n.endswith(extension)):
            return a
    return None


def descargar(a, carpeta):
    ruta = os.path.join(carpeta, a["name"])
    with requests.get(
        a["url"],
        headers={**GH_HEADERS, "Accept": "application/octet-stream"},
        stream=True,
        timeout=300,
    ) as r:
        r.raise_for_status()
        with open(ruta, "wb") as f:
            for trozo in r.iter_content(1024 * 1024):
                f.write(trozo)
    return ruta


def validar_archivo_tecnico(rel, carpeta):
    a = asset(rel, nombre="validacion.json")
    if not a:
        raise Faltante("falta validacion.json; no se permite publicar sin validación técnica")
    try:
        with open(descargar(a, carpeta), encoding="utf-8-sig") as f:
            informe = json.load(f)
    except Exception as e:
        raise Faltante(f"validacion.json no se pudo leer: {e}")
    if not isinstance(informe, dict) or informe.get("aprobado_tecnicamente") is not True:
        raise Faltante("el video no superó la validación técnica (aprobado_tecnicamente no es true)")
    return informe


def anotar_en_release(rel, texto):
    """Escribe el resultado dentro de la descripción de la Versión."""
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
            requests.post(
                f"https://ntfy.sh/{tema}",
                data=mensaje.encode(),
                headers={"Title": titulo.encode("utf-8")},
                timeout=15,
            )
        except requests.RequestException:
            pass


# ---------- Validación ----------
def leer_datos(rel, carpeta):
    """Une los datos del bloque NOVA_META, metadata.json y youtube.json."""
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
        meta["etiquetas"] = [
            t for t in (str(x).strip().lstrip("#") for x in etiquetas) if t
        ]

    if not meta.get("descripcion") and meta.get("resumen"):
        meta["descripcion"] = meta["resumen"]

    meta.setdefault("miniatura", "portada.jpg")
    meta.setdefault("para_ninos", False)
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
        f = f.replace(tzinfo=ZONA)
    return f.astimezone(dt.timezone.utc)


# ---------- YouTube ----------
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
    return build("youtube", "v3", credentials=cred, cache_discovery=False)


def detalle(e):
    try:
        return json.loads(e.content)["error"]["message"]
    except Exception:
        return str(e)


def consultar_estado(yt, vid):
    items = yt.videos().list(part="status", id=vid).execute().get("items", [])
    if len(items) != 1 or items[0].get("id") != vid:
        return {}
    return items[0].get("status") or {}


def consultar_visibilidad(yt, vid):
    return consultar_estado(yt, vid).get("privacyStatus")


def actualizar_estado(yt, vid, destino, para_ninos, actual):
    # videos.update reemplaza varios campos de status: si se omite
    # embeddable, YouTube lo cambia a false. Preservar la licencia y
    # habilitar inserción/estadísticas para las publicaciones Nova.
    status = {
        "privacyStatus": destino,
        "selfDeclaredMadeForKids": para_ninos,
        "embeddable": True,
        "publicStatsViewable": True,
        "license": actual.get("license") or "youtube",
    }
    yt.videos().update(part="status", body={"id": vid, "status": status}).execute()


def esperar_estado(yt, vid, destino, intentos=7):
    """Confirma visibilidad y reproducción embebida, con propagación."""
    actual = {}
    for intento in range(intentos):
        if intento:
            time.sleep(5)
        actual = consultar_estado(yt, vid)
        if actual.get("privacyStatus") == destino and (destino != "public" or actual.get("embeddable") is True):
            break
    return actual


def publicar(yt, rel, meta, carpeta):
    video = descargar(asset(rel, extension=".mp4"), carpeta)
    mini = descargar(asset(rel, nombre=meta["miniatura"]), carpeta)
    destino = meta.get("privacidad", "public")
    para_ninos = meta["para_ninos"]

    categoria_meta = (
        meta.get("youtube_category_id")
        or meta.get("categoria_id")
        or meta.get("categoria")
    )
    categoria_id = str(categoria_meta) if str(categoria_meta or "").isdigit() else "25"

    cuerpo = {
        "snippet": {
            "title": meta["titulo"].strip(),
            "description": meta["descripcion"].strip(),
            "tags": [t.strip() for t in meta["etiquetas"]],
            "categoryId": categoria_id,
            "defaultLanguage": "es",
            "defaultAudioLanguage": "es",
        },
        "status": {
            "privacyStatus": "private",
            "selfDeclaredMadeForKids": para_ninos,
            "embeddable": True,
            "publicStatsViewable": True,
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
        _, respuesta = pedido.next_chunk()

    vid = respuesta["id"]

    aviso_miniatura = ""
    try:
        yt.thumbnails().set(
            videoId=vid,
            media_body=MediaFileUpload(mini),
        ).execute()
    except HttpError as e:
        # Una miniatura fallida no debe ocultar el resultado de la carga.
        aviso_miniatura = "Miniatura pendiente: " + detalle(e)

    try:
        if destino != "private":
            actualizar_estado(yt, vid, destino, para_ninos, consultar_estado(yt, vid))
        actual = esperar_estado(yt, vid, destino)
        real = actual.get("privacyStatus")
        embebible = actual.get("embeddable")
    except HttpError as e:
        return vid, "incompleto", (
            "Video cargado; no se confirmó la visibilidad: " + detalle(e)
            + (". " + aviso_miniatura if aviso_miniatura else "")
        ), None, None

    if real != destino:
        return vid, "restringido", (
            f"YouTube confirmó «{real}» en vez de «{destino}». "
            "Queda pendiente de confirmación; no se enviará a la portada."
            + (" " + aviso_miniatura if aviso_miniatura else "")
        ), real, embebible

    if real != "public":
        return vid, "no_publico", f"Video cargado con visibilidad {real}; no se publicará en la web.", real, embebible
    if embebible is not True:
        return vid, "restringido", "Video público; YouTube aún no permite su reproducción embebida. Se conserva el ID.", real, embebible
    return vid, "publicado", aviso_miniatura, real, embebible


def revisar_visibilidad_existente(yt, rel, previo, intentar_cambio=False):
    """Actualiza solo un ID previamente cargado, nunca vuelve a subir."""
    vid = str(previo.get("video_id") or "")
    if previo.get("estado") not in ("restringido", "incompleto", "no_publico", "publicado") or not re.fullmatch(r"[A-Za-z0-9_-]{11}", vid):
        raise Faltante("esta revisión requiere un video cargado y restringido o incompleto")
    pareja = validar_pareja(rel, publicacion_solicitada(rel))["pareja"]
    if pareja["request_id"] != previo.get("request_id"):
        raise Faltante("el identificador de autorización cambió")
    if not ACTIVO:
        raise Faltante("la publicación está desactivada")
    with tempfile.TemporaryDirectory() as carpeta:
        meta = leer_datos(rel, carpeta)
    destino = meta.get("privacidad", "public")
    if destino != "public":
        raise Faltante("la visibilidad solicitada no está habilitada para la web")
    actual = consultar_estado(yt, vid)
    if not actual:
        raise Faltante("YouTube no confirmó el video existente")
    if intentar_cambio and (actual.get("privacyStatus") != destino or actual.get("embeddable") is not True):
        actualizar_estado(yt, vid, destino, meta["para_ninos"], actual)
        actual = esperar_estado(yt, vid, destino)
    real = actual.get("privacyStatus")
    embebible = actual.get("embeddable")
    return real == destino and embebible is True, real, destino, embebible


# ---------- Principal ----------
def registrar_error(reg, rel, msg, pedido=None):
    tag = rel["tag_name"]
    previo = reg.get(tag, {})
    resumen.append(f"| {tag} | ❌ {msg} |")
    reg[tag] = {
        **previo,
        "estado": "error",
        "ultimo_error": msg,
        "request_id": (pedido or {}).get("request_id"),
        "fecha": AHORA.isoformat(),
    }

    try:
        cuerpo = rel.get("body") or ""
        cuerpo = re.sub(r"\s*<!--\s*NOVA_PUBLICAR[\s\S]*?-->", "", cuerpo).rstrip()
        rel["body"] = cuerpo
        r = requests.patch(
            f"{GH}/repos/{REPO}/releases/{rel['id']}",
            headers=GH_HEADERS,
            json={"body": cuerpo},
            timeout=30,
        )
        r.raise_for_status()
        anotar_en_release(
            rel,
            f"**YouTube:** ❌ no publicado — {msg}. "
            "Se retiró la autorización para evitar reintentos automáticos.",
        )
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

        # Bloqueo de borradores: nunca se procesan aunque tengan autorización.
        if not es_aprobado(rel):
            continue

        previo = reg.get(tag, {})
        # Revisión manual explícita: puede solicitar el cambio del ID existente.
        # Revisión programada: solo verifica el estado; nunca repite la carga ni cambia visibilidad.
        if REVISAR_RELEASE and tag != REVISAR_RELEASE:
            continue
        if REVISAR_RELEASE or (ACTIVO and previo.get("video_id")
                               and previo.get("estado") in ("restringido", "incompleto")):
            try:
                if yt is None:
                    yt = cliente_youtube()
                confirmado, real, destino, embebible = revisar_visibilidad_existente(
                    yt, rel, previo, intentar_cambio=bool(REVISAR_RELEASE))
                mensaje = f"Visibilidad verificada: {real}; solicitada: {destino}; inserción en web: {embebible}."
                if confirmado or REVISAR_RELEASE or previo.get("privacidad_confirmada") != real or previo.get("embebible_confirmado") != embebible:
                    reg[tag] = {**previo, "estado":"publicado" if confirmado else "restringido", "privacidad_confirmada":real,"embebible_confirmado":embebible,"nota":mensaje, "fecha":AHORA.isoformat()}
                    guardar_registro(reg)
                    anotar_en_release(rel, f"**YouTube:** {reg[tag]['estado']} — {previo['enlace']}\n{mensaje}\n<!-- YOUTUBE_ID:{previo['video_id']} -->")
                resumen.append(f"| {tag} | {mensaje} |")
                hubo_error = hubo_error or not confirmado
            except Exception as e:
                hubo_error = True
                resumen.append(f"| {tag} | Revisión de visibilidad bloqueada: {e} |")
            continue
        if previo.get("video_id") or "YOUTUBE_ID:" in (rel.get("body") or ""):
            continue

        # Un intento interrumpido sin ID nunca se reenvía automáticamente.
        if previo.get("estado") in ("subiendo", "revision_manual"):
            if previo.get("estado") == "subiendo":
                reg[tag] = {
                    **previo,
                    "estado": "revision_manual",
                    "nota": "Ejecución anterior interrumpida sin ID confirmado. Revisión manual obligatoria.",
                    "fecha": AHORA.isoformat(),
                }
                hubo_error = True
            resumen.append(f"| {tag} | ⚠️ revisión manual: posible carga previa sin ID |")
            continue

        estado_cuerpo = marcador(rel, "NOVA_YOUTUBE_STATE")
        if estado_cuerpo and estado_cuerpo.get("estado") in ("subiendo", "revision_manual"):
            reg[tag] = {
                **previo,
                "estado": "revision_manual",
                "nota": "El Release conserva un intento de carga sin ID confirmado. Revisión manual obligatoria.",
                "fecha": AHORA.isoformat(),
            }
            hubo_error = True
            resumen.append(f"| {tag} | ⚠️ revisión manual: intento previo sin ID |")
            continue

        pedido = publicacion_solicitada(rel)
        if pedido is None:
            continue

        if previo.get("estado") == "error" and pedido.get("request_id") == previo.get("request_id"):
            resumen.append(f"| {tag} | ⏸ error confirmado; requiere una nueva autorización desde el editor |")
            continue

        subida_iniciada = False

        try:
            with tempfile.TemporaryDirectory() as carpeta:
                vinculo = validar_pareja(rel, pedido)
                pareja = vinculo["pareja"]
                nota_editorial = vinculo["nota"]
                video_editorial = vinculo["video"]

                # PROTECCIÓN ANTIDUPLICADOS:
                # si portada.json ya contiene una URL válida, registrar el ID existente
                # y salir sin descargar ni subir ningún archivo.
                video_id_existente = extraer_id_youtube(video_editorial.get("youtube_url"))
                if video_id_existente:
                    enlace_existente = f"https://www.youtube.com/watch?v={video_id_existente}"
                    if yt is None:
                        yt = cliente_youtube()
                    actual = consultar_estado(yt, video_id_existente)
                    real = actual.get("privacyStatus")
                    embebible = actual.get("embeddable")
                    estado_existente = "publicado" if real == "public" and embebible is True else "restringido"
                    reg[tag] = {
                        "estado": estado_existente,
                        "privacidad_confirmada": real,
                        "embebible_confirmado": embebible,
                        "video_id": video_id_existente,
                        "enlace": enlace_existente,
                        "titulo": video_editorial.get("title") or rel.get("name", ""),
                        "nota": f"Video existente; visibilidad comprobada: {real}. No se realizó una nueva subida.",
                        "news_id": pareja["news_id"],
                        "nota_id": pareja["nota_id"],
                        "video_id_nova": pareja["video_id"],
                        "release_tag": tag,
                        "request_id": pareja.get("request_id"),
                        "fecha": AHORA.isoformat(),
                    }
                    guardar_registro(reg)
                    texto = (
                        f"**YouTube:** {estado_existente} — {enlace_existente}\n"
                        "No se realizó una nueva subida.\n"
                        f"<!-- YOUTUBE_ID:{video_id_existente} -->"
                    )
                    try:
                        anotar_en_release(rel, texto)
                    except requests.RequestException:
                        pass
                    resumen.append(f"| {tag} | {estado_existente}: {enlace_existente} (visibilidad: {real}) |")
                    hubo_error = hubo_error or estado_existente != "publicado"
                    continue

                meta = leer_datos(rel, carpeta)
                meta["titulo"] = str(
                    video_editorial.get("title") or meta.get("titulo") or ""
                ).strip()

                if not meta.get("descripcion"):
                    meta["descripcion"] = str(
                        video_editorial.get("summary")
                        or nota_editorial.get("summary")
                        or ""
                    ).strip()

                validar_archivo_tecnico(rel, carpeta)

                if pedido.get("fecha"):
                    meta["fecha_publicacion"] = pedido["fecha"]

                faltan = validar(meta, rel)
                if faltan:
                    raise Faltante("falta o es inválido: " + "; ".join(faltan))

                cuando = fecha_programada(meta)
                if cuando and cuando > AHORA:
                    resumen.append(
                        f"| {tag} | ⏳ programado para "
                        f"{cuando.astimezone(ZONA):%d-%m-%Y %H:%M} (Chile) |"
                    )
                    continue

                if not ACTIVO:
                    resumen.append(f"| {tag} | ✅ listo para publicar: {meta['titulo']} |")
                    nota = (
                        "**YouTube:** 🧪 Modo prueba: vínculo y validación correctos, "
                        "pero la publicación está apagada (variable PUBLICACION_ACTIVA "
                        "no está en si). No se subió nada."
                    )
                    if nota not in (rel.get("body") or ""):
                        anotar_en_release(rel, nota)
                    continue

                # No acumular videos privados si YouTube ya rechazó la visibilidad.
                # El flujo manual revisar_release revalida el mismo ID después de la auditoría.
                bloqueos = [
                    clave for clave, fila in reg.items()
                    if isinstance(fila, dict) and fila.get("estado") == "restringido"
                    and fila.get("video_id")
                    and (fila.get("privacidad_confirmada") in ("private", "unlisted")
                         or "proyecto de API sin auditar" in str(fila.get("nota") or ""))
                ]
                if bloqueos:
                    resumen.append(f"| {tag} | ⏸ En espera: YouTube mantiene una carga privada. Revisar visibilidad de {bloqueos[0]}; no se subió nada. |")
                    hubo_error = True
                    continue

                # Persistir el estado ANTES de iniciar la carga.
                if video_id_existente:
                    raise Faltante("el video ya existe en YouTube; publicación bloqueada")

                reg[tag] = {
                    "estado": "subiendo",
                    "news_id": pareja["news_id"],
                    "nota_id": pareja["nota_id"],
                    "video_id_nova": pareja["video_id"],
                    "release_tag": tag,
                    "request_id": pareja.get("request_id"),
                    "fecha": AHORA.isoformat(),
                }
                guardar_registro(reg)

                estado_marker = {
                    "estado": "subiendo",
                    "fecha": AHORA.isoformat(),
                    "news_id": pareja["news_id"],
                }
                body_estado = (
                    (rel.get("body") or "").rstrip()
                    + "\n\n<!-- NOVA_YOUTUBE_STATE "
                    + json.dumps(estado_marker)
                    + " -->"
                )
                r = requests.patch(
                    f"{GH}/repos/{REPO}/releases/{rel['id']}",
                    headers=GH_HEADERS,
                    json={"body": body_estado},
                    timeout=30,
                )
                r.raise_for_status()
                rel["body"] = body_estado
                subida_iniciada = True

                if yt is None:
                    yt = cliente_youtube()

                vid, estado, nota, privacidad_real, embebible = publicar(yt, rel, meta, carpeta)

            enlace = f"https://www.youtube.com/watch?v={vid}"
            reg[tag] = {
                "estado": estado,
                "privacidad_confirmada": privacidad_real,
                "embebible_confirmado": embebible,
                "video_id": vid,
                "enlace": enlace,
                "titulo": meta["titulo"],
                "nota": nota,
                "news_id": pareja["news_id"],
                "nota_id": pareja["nota_id"],
                "video_id_nova": pareja["video_id"],
                "release_tag": tag,
                "request_id": pareja.get("request_id"),
                "fecha": AHORA.isoformat(),
            }

            icono = "✅" if estado == "publicado" else "⚠️"
            texto = (
                f"**YouTube:** {icono} {estado} — {enlace}\n"
                f"{nota}\n<!-- YOUTUBE_ID:{vid} -->"
            )
            try:
                anotar_en_release(rel, texto)
            except requests.RequestException:
                pass

            notificar(
                f"Nova News · YouTube: {estado}",
                f"{meta['titulo']}\n{enlace}\n{nota}".strip(),
            )
            resumen.append(f"| {tag} | {icono} {estado}: {enlace} {nota} |")

            if estado != "publicado":
                hubo_error = True

        except Faltante as e:
            hubo_error = True
            registrar_error(reg, rel, str(e), pedido)

        except HttpError as e:
            hubo_error = True
            if subida_iniciada:
                reg[tag] = {
                    **reg.get(tag, {}),
                    "estado": "revision_manual",
                    "nota": f"Error durante una carga iniciada: {detalle(e)}",
                    "fecha": AHORA.isoformat(),
                }
                resumen.append(
                    f"| {tag} | ⚠️ revisión manual tras inicio de carga: {detalle(e)} |"
                )
                try:
                    anotar_en_release(
                        rel,
                        f"**YouTube:** ⚠️ revisión manual obligatoria — {detalle(e)}",
                    )
                except requests.RequestException:
                    pass
            else:
                registrar_error(reg, rel, f"error de YouTube: {detalle(e)}", pedido)

        except Exception as e:
            hubo_error = True
            if subida_iniciada:
                reg[tag] = {
                    **reg.get(tag, {}),
                    "estado": "revision_manual",
                    "nota": f"Resultado incierto después de iniciar la carga: {e}",
                    "fecha": AHORA.isoformat(),
                }
                resumen.append(
                    f"| {tag} | ⚠️ revisión manual: resultado de carga incierto |"
                )
                try:
                    anotar_en_release(
                        rel,
                        f"**YouTube:** ⚠️ revisión manual obligatoria — "
                        f"resultado de carga incierto: {e}",
                    )
                except requests.RequestException:
                    pass
            elif "invalid_grant" in str(e):
                registrar_error(
                    reg,
                    rel,
                    "Google rechazó el acceso a YouTube (invalid_grant): "
                    "revisa YT_CLIENT_ID, YT_CLIENT_SECRET y YT_REFRESH_TOKEN.",
                    pedido,
                )
            else:
                registrar_error(
                    reg,
                    rel,
                    f"error de conexión o configuración: {e}",
                    pedido,
                )

    guardar_registro(reg)

    salida = os.environ.get("GITHUB_STEP_SUMMARY")
    if salida:
        with open(salida, "a", encoding="utf-8") as f:
            f.write(
                f"## Publicación en YouTube "
                f"({'activa' if ACTIVO else 'modo prueba'})\n\n"
            )
            f.write(
                "| Versión | Resultado |\n|---|---|\n"
                + ("\n".join(resumen) or "| — | Nada pendiente |")
                + "\n"
            )

    print("\n".join(resumen) or "Nada pendiente.")
    sys.exit(1 if hubo_error else 0)


if __name__ == "__main__":
    main()
