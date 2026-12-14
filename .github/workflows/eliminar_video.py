#!/usr/bin/env python3
"""Nova News: eliminación controlada de una publicación.

Acciones admitidas:
- solo_nova: elimina el Release, sus assets, su tag y su entrada del registro.
- youtube_y_nova: primero elimina el video de YouTube; solo si eso funciona,
  elimina después el Release, sus assets, su tag y su entrada del registro.
"""
import base64
import json
import os
import re
import sys
from urllib.parse import quote

import requests
from google.oauth2.credentials import Credentials
from googleapiclient.discovery import build
from googleapiclient.errors import HttpError

OWNER = os.environ["GITHUB_REPOSITORY"].split("/")[0]
REPO = os.environ["GITHUB_REPOSITORY"].split("/")[1]
GH = "https://api.github.com"
GH_HEADERS = {
    "Authorization": f"Bearer {os.environ['GITHUB_TOKEN']}",
    "Accept": "application/vnd.github+json",
    "X-GitHub-Api-Version": "2022-11-28",
}
REGISTRO = "publicaciones/registro.json"


def gh(method, url, **kwargs):
    r = requests.request(method, url, headers=GH_HEADERS, timeout=45, **kwargs)
    if not r.ok:
        raise RuntimeError(f"GitHub {method} respondió {r.status_code}: {r.text[:700]}")
    return r


def youtube_client():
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


def load_registry():
    r = gh("GET", f"{GH}/repos/{OWNER}/{REPO}/contents/{REGISTRO}?ref=main")
    obj = r.json()
    raw = base64.b64decode(obj["content"])
    return json.loads(raw.decode("utf-8")), obj["sha"]


def save_registry(reg, sha):
    payload = json.dumps(reg, ensure_ascii=False, indent=2, sort_keys=True).encode("utf-8")
    gh("PUT", f"{GH}/repos/{OWNER}/{REPO}/contents/{REGISTRO}", json={
        "message": "Nova News: actualizar registro tras eliminación solicitada",
        "content": base64.b64encode(payload).decode("ascii"),
        "sha": sha,
        "branch": "main",
    })


def main():
    accion = os.environ["ACCION"]
    release_id = os.environ["RELEASE_ID"].strip()
    tag = os.environ["TAG_NAME"].strip()
    video_id = os.environ.get("VIDEO_ID", "").strip()

    if accion not in ("solo_nova", "youtube_y_nova"):
        raise RuntimeError("Acción no reconocida.")
    if not release_id.isdigit() or not tag or len(tag) > 200:
        raise RuntimeError("Identificador de Release o tag inválido.")
    if accion == "youtube_y_nova" and not re.fullmatch(r"[A-Za-z0-9_-]{11}", video_id):
        raise RuntimeError("El ID de YouTube no tiene el formato esperado.")

    rel = gh("GET", f"{GH}/repos/{OWNER}/{REPO}/releases/{release_id}").json()
    if str(rel.get("id")) != release_id or rel.get("tag_name") != tag:
        raise RuntimeError("El Release ya no coincide con el video seleccionado. No se eliminó nada.")

    registro, sha = load_registry()
    entrada = registro.get(tag, {})
    id_registro = str(entrada.get("video_id") or "").strip()
    m = re.search(r"YOUTUBE_ID:([A-Za-z0-9_-]{11})", rel.get("body") or "")
    id_release = m.group(1) if m else ""
    id_real = id_registro or id_release

    if accion == "youtube_y_nova":
        if id_real != video_id:
            raise RuntimeError("El ID de YouTube no coincide con el registro y el Release. No se eliminó nada.")
        print(f"Eliminando video de YouTube: {video_id}")
        try:
            youtube_client().videos().delete(id=video_id).execute()
        except HttpError as e:
            # Un 404 no se considera éxito: podría ser una credencial/canal distinto.
            try:
                detalle = e.content.decode("utf-8", "replace")
            except Exception:
                detalle = str(e)
            raise RuntimeError(f"YouTube no confirmó la eliminación ({e.status_code}): {detalle[:500]}")
        print("YouTube confirmó la eliminación.")

    # Se borra la versión solo después de validar la identidad y, si corresponde,
    # después de recibir confirmación de YouTube.
    gh("DELETE", f"{GH}/repos/{OWNER}/{REPO}/releases/{release_id}")
    print("Release y archivos adjuntos eliminados de Nova News.")

    # El tag es un ref de Git independiente del Release.
    tag_ref = quote(tag, safe="")
    ref_url = f"{GH}/repos/{OWNER}/{REPO}/git/refs/tags/{tag_ref}"
    ref = requests.get(ref_url, headers=GH_HEADERS, timeout=30)
    if ref.status_code == 200:
        gh("DELETE", ref_url)
        print("Tag de Git eliminado.")
    elif ref.status_code != 404:
        raise RuntimeError(f"No se pudo comprobar el tag: HTTP {ref.status_code}.")

    if tag in registro:
        del registro[tag]
        save_registry(registro, sha)
        print("Entrada del registro de YouTube eliminada.")
    else:
        print("El registro ya no contenía esa versión.")

    if accion == "solo_nova":
        print("RESULTADO: eliminado de Nova News; YouTube no fue modificado.")
    else:
        print("RESULTADO: eliminado de YouTube y Nova News.")


if __name__ == "__main__":
    try:
        main()
    except Exception as exc:
        print(f"ERROR: {exc}", file=sys.stderr)
        sys.exit(1)
