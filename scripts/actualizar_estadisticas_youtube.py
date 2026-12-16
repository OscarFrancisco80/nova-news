
import os
import json
import base64
import re
from datetime import datetime, timezone

import requests
from google.oauth2.credentials import Credentials
from googleapiclient.discovery import build

OWNER, REPO = os.environ["GITHUB_REPOSITORY"].split("/", 1)
TOKEN = os.environ["GITHUB_TOKEN"]

CATALOG_PATH = "data/videos.json"
STATS_PATH = "data/estadisticas-youtube.json"
API_BASE = f"https://api.github.com/repos/{OWNER}/{REPO}"
HEADERS = {
    "Authorization": f"Bearer {TOKEN}",
    "Accept": "application/vnd.github+json",
    "X-GitHub-Api-Version": "2022-11-28",
}

YOUTUBE_ID_RE = re.compile(r"^[A-Za-z0-9_-]{11}$")


def github_get_file(path):
    response = requests.get(
        f"{API_BASE}/contents/{path}",
        headers=HEADERS,
        params={"ref": "main"},
        timeout=30,
    )

    if response.status_code == 404:
        return None, None

    response.raise_for_status()
    data = response.json()
    content = base64.b64decode(data["content"]).decode("utf-8")
    return json.loads(content), data["sha"]


def github_save_file(path, content, sha=None):
    encoded = base64.b64encode(
        content.encode("utf-8")
    ).decode("ascii")

    payload = {
        "message": "Actualizar estadísticas de visualizaciones de YouTube",
        "content": encoded,
        "branch": "main",
    }

    if sha:
        payload["sha"] = sha

    response = requests.put(
        f"{API_BASE}/contents/{path}",
        headers=HEADERS,
        json=payload,
        timeout=30,
    )
    response.raise_for_status()


def youtube_client():
    credentials = Credentials(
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
        credentials=credentials,
        cache_discovery=False,
    )


def video_id_from(item):
    candidates = [
        item.get("video_id"),
        item.get("youtube_id"),
        item.get("id"),
        item.get("url"),
        item.get("youtube_url"),
    ]

    for candidate in candidates:
        if not candidate:
            continue

        value = str(candidate).strip()

        if YOUTUBE_ID_RE.fullmatch(value):
            return value

        match = re.search(
            r"(?:youtube\.com/(?:watch\?v=|shorts/|embed/)|youtu\.be/)"
            r"([A-Za-z0-9_-]{11})",
            value,
        )

        if match:
            return match.group(1)

    return None


def is_published(item):
    status = str(
        item.get("estado", item.get("status", ""))
    ).strip().lower()

    return status in {
        "publicado",
        "published",
    }


def main():
    print("Leyendo catálogo de videos de NOVA NEWS...")

    catalog, _ = github_get_file(CATALOG_PATH)

    if not isinstance(catalog, dict):
        raise RuntimeError("El catálogo de videos no tiene un formato válido.")

    catalog_videos = catalog.get("videos", [])

    if not isinstance(catalog_videos, list):
        raise RuntimeError("La colección 'videos' no es una lista.")

    published = [
        item for item in catalog_videos
        if isinstance(item, dict) and is_published(item)
    ]

    ids = []
    titles = {}

    for item in published:
        video_id = video_id_from(item)

        if video_id and video_id not in ids:
            ids.append(video_id)
            titles[video_id] = (
                item.get("titulo")
                or item.get("title")
                or ""
            )

    previous, previous_sha = github_get_file(STATS_PATH)

    if not isinstance(previous, dict):
        previous = {}

    previous_videos = previous.get("videos", {})
    if not isinstance(previous_videos, dict):
        previous_videos = {}

    # Se conservan las estadísticas anteriores si una consulta falla
    # o si YouTube ya no devuelve un video del catálogo.
    updated_videos = dict(previous_videos)

    if not ids:
        print("No hay videos publicados para consultar.")
    else:
        print(f"Consultando {len(ids)} videos en YouTube...")

        youtube = youtube_client()

        for start in range(0, len(ids), 50):
            batch = ids[start:start + 50]

            result = youtube.videos().list(
                part="statistics,snippet",
                id=",".join(batch),
                maxResults=50,
            ).execute()

            for video in result.get("items", []):
                video_id = video["id"]
                statistics = video.get("statistics", {})
                snippet = video.get("snippet", {})

                if "viewCount" not in statistics:
                    print(f"Sin viewCount para {video_id}; se conserva el dato anterior.")
                    continue

                updated_videos[video_id] = {
                    "viewCount": int(statistics["viewCount"]),
                    "titulo": (
                        snippet.get("title")
                        or titles.get(video_id)
                        or ""
                    ),
                    "actualizado": datetime.now(
                        timezone.utc
                    ).isoformat(timespec="seconds"),
                }

    now = datetime.now(timezone.utc).isoformat(timespec="seconds")

    output = {
        "actualizado": now,
        "fuente": "YouTube Data API v3 · videos.list",
        "videos_catalogo": len(ids),
        "videos_consultados": len([
            video_id for video_id in ids
            if video_id in updated_videos
        ]),
        "videos": updated_videos,
    }

    serialized = json.dumps(
        output,
        ensure_ascii=False,
        indent=2,
    ) + "\n"

    github_save_file(
        STATS_PATH,
        serialized,
        previous_sha,
    )

    print(f"Estadísticas guardadas: {STATS_PATH}")
    print(f"Videos en catálogo: {len(ids)}")
    print(f"Registros con estadísticas: {len(updated_videos)}")


if __name__ == "__main__":
    main()

