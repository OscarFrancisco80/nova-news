#!/usr/bin/env python3
"""Nova News: elimina una publicación de GitHub y, opcionalmente, de YouTube.

Acciones admitidas:
  solo_nova       -> conserva el video de YouTube; elimina Release, assets, tag y registro.
  youtube_y_nova  -> elimina primero el video de YouTube y luego los elementos de Nova News.

Requiere variables de entorno definidas por GitHub Actions.
"""

import base64
import json
import os
import re
import sys
import requests
from google.oauth2.credentials import Credentials
from googleapiclient.discovery import build
from googleapiclient.errors import HttpError

OWNER, REPO = os.environ.get("GITHUB_REPOSITORY", "OscarFrancisco80/nova-news").split("/", 1)
GH_TOKEN = os.environ.get("GITHUB_TOKEN", "")
ACCION = os.environ.get("ACCION", "").strip()
RELEASE_ID = os.environ.get("RELEASE_ID", "").strip()
TAG_NAME = os.environ.get("TAG_NAME", "").strip()
VIDEO_ID_INPUT = os.environ.get("VIDEO_ID", "").strip()
API = "https://api.github.com"
REG_PATH = "publicaciones/registro.json"

if not GH_TOKEN:
    raise SystemExit("ERROR: falta GITHUB_TOKEN.")
if ACCION not in {"solo_nova", "youtube_y_nova"}:
    raise SystemExit("ERROR: acción no válida.")
if not RELEASE_ID.isdigit() or not TAG_NAME:
    raise SystemExit("ERROR: release_id o tag_name no válidos.")

SESSION = requests.Session()
SESSION.headers.update({
    "Accept": "application/vnd.github+json",
    "Authorization": f"Bearer {GH_TOKEN}",
    "X-GitHub-Api-Version": "2022-11-28",
    "User-Agent": "Nova-News-Deletion/1.0",
})
BASE = f"{API}/repos/{OWNER}/{REPO}"


def gh(method, url, **kwargs):
    r = SESSION.request(method, url, timeout=45, **kwargs)
    if not r.ok:
        raise RuntimeError(f"GitHub {method} {url} respondió {r.status_code}: {r.text[:1200]}")
    return r


def cargar_registro():
    r = gh("GET", f"{BASE}/contents/{REG_PATH}", params={"ref": "main"})
    data = r.json()
    contenido = base64.b64decode(data["content"]).decode("utf-8")
    obj = json.loads(contenido)
    if not isinstance(obj, dict):
        raise RuntimeError("El registro de publicaciones no tiene el formato esperado.")
    return obj, data["sha"]


def guardar_registro(registro, sha):
    contenido = json.dumps(registro, ensure_ascii=False, indent=2, sort_keys=True) + "\n"
    encoded = base64.b64encode(contenido.encode("utf-8")).decode("ascii")
    gh("PUT", f"{BASE}/contents/{REG_PATH}", json={
        "message": f"Eliminar publicación {TAG_NAME} del registro Nova News",
        "content": encoded,
        "sha": sha,
        "branch": "main",
    })


def obtener_id_youtube(release, registro):
    item = registro.get(TAG_NAME, {})
    if not isinstance(item, dict):
        item = {}
    desde_registro = str(item.get("video_id") or "").strip()
    m = re.search(r"<!--\s*YOUTUBE_ID:([A-Za-z0-9_-]{6,})\s*-->", release.get("body") or "")
    desde_release = m.group(1) if m else ""
    if desde_registro and desde_release and desde_registro != desde_release:
        raise RuntimeError("El ID de YouTube del registro no coincide con el de la publicación. Se canceló todo.")
    return desde_registro or desde_release


def cliente_youtube():
    required = ["YT_CLIENT_ID", "YT_CLIENT_SECRET", "YT_REFRESH_TOKEN"]
    missing = [x for x in required if not os.environ.get(x)]
    if missing:
        raise RuntimeError("Faltan secretos de YouTube: " + ", ".join(missing))
    cred = Credentials(
        None,
        refresh_token=os.environ["YT_REFRESH_TOKEN"],
        token_uri="https://oauth2.googleapis.com/token",
        client_id=os.environ["YT_CLIENT_ID"],
        client_secret=os.environ["YT_CLIENT_SECRET"],
        scopes=["https://www.googleapis.com/auth/youtube.upload", "https://www.googleapis.com/auth/youtube"],
    )
    return build("youtube", "v3", credentials=cred, cache_discovery=False)


def borrar_release_y_tag(release):
    # Borrar Release elimina sus assets adjuntos.
    gh("DELETE", f"{BASE}/releases/{RELEASE_ID}")
    # Eliminar la referencia Git del tag. 404 significa que ya no existe.
    tag_ref = requests.delete(f"{BASE}/git/refs/tags/{requests.utils.quote(TAG_NAME, safe='')}",
                              headers=SESSION.headers, timeout=45)
    if tag_ref.status_code not in (204, 404):
        raise RuntimeError(f"No se pudo eliminar el tag {TAG_NAME}: {tag_ref.status_code} {tag_ref.text[:800]}")


def main():
    print(f"REPOSITORIO: {OWNER}/{REPO}")
    print(f"ACCIÓN: {ACCION}")
    print(f"RELEASE: {RELEASE_ID} | TAG: {TAG_NAME}")

    # Prevalidación completa: no se modifica nada hasta confirmar release y registro.
    release = gh("GET", f"{BASE}/releases/{RELEASE_ID}").json()
    if str(release.get("id")) != RELEASE_ID or release.get("tag_name") != TAG_NAME:
        raise RuntimeError("El Release no coincide exactamente con el ID y tag recibidos. Se canceló todo.")
    registro, registro_sha = cargar_registro()
    video_id = obtener_id_youtube(release, registro)

    if ACCION == "youtube_y_nova":
        if not video_id:
            raise RuntimeError("No se encontró un ID de YouTube confirmado. No se eliminó nada.")
        if VIDEO_ID_INPUT != video_id:
            raise RuntimeError("El ID recibido no coincide con el registro confirmado. No se eliminó nada.")
        yt = cliente_youtube()
        # Comprobar que el video es accesible antes de solicitar el borrado.
        check = yt.videos().list(part="id", id=video_id).execute()
        if not check.get("items"):
            raise RuntimeError("YouTube no devolvió el video solicitado. No se modificó Nova News.")
        print(f"ELIMINANDO DE YOUTUBE: {video_id}")
        yt.videos().delete(id=video_id).execute()
        print("YOUTUBE: eliminación confirmada por la API.")
    else:
        print("YOUTUBE: se conservará intacto.")

    # Solo después de validar todo (y de borrar YouTube cuando corresponda) se modifica Nova News.
    borrar_release_y_tag(release)
    registro.pop(TAG_NAME, None)
    guardar_registro(registro, registro_sha)
    print("NOVA NEWS: Release, assets, tag y entrada del registro eliminados.")
    print("RESULTADO: operación completada.")


if __name__ == "__main__":
    try:
        main()
    except HttpError as e:
        print(f"ERROR DE YOUTUBE: {e}", file=sys.stderr)
        raise SystemExit(1)
    except Exception as e:
        print(f"ERROR: {e}", file=sys.stderr)
        raise SystemExit(1)
