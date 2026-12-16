import json
import os
import urllib.parse
import urllib.request
from datetime import datetime
from pathlib import Path
from zoneinfo import ZoneInfo

BASE_DIR = Path(__file__).resolve().parent.parent
VIDEOS_FILE = BASE_DIR / "data" / "videos.json"
OUTPUT_FILE = BASE_DIR / "data" / "estadisticas-mensuales-youtube.json"

CHANNEL_ID = "UCQ9SG21WHaeEVfAk6VCPocA"


def api_request(url, data=None, headers=None):
    request = urllib.request.Request(
        url,
        data=data,
        headers=headers or {},
        method="POST" if data is not None else "GET"
    )
    with urllib.request.urlopen(request, timeout=30) as response:
        return json.loads(response.read().decode("utf-8"))


def obtener_videos():
    contenido = json.loads(VIDEOS_FILE.read_text(encoding="utf-8"))

    if isinstance(contenido, dict):
        videos = contenido.get("videos", [])
    else:
        videos = contenido

    resultado = []
    vistos = set()

    for video in videos:
        if video.get("estado") != "publicado":
            continue

        video_id = video.get("id")

        if video_id and video_id not in vistos:
            resultado.append(video_id)
            vistos.add(video_id)

    return resultado


def main():
    client_id = os.environ["YT_CLIENT_ID"]
    client_secret = os.environ["YT_CLIENT_SECRET"]
    refresh_token = os.environ["YT_ANALYTICS_REFRESH_TOKEN"]

    ahora = datetime.now(ZoneInfo("America/Santiago"))
    inicio = ahora.replace(day=1).date()
    fin = ahora.date()

    token_data = urllib.parse.urlencode({
        "client_id": client_id,
        "client_secret": client_secret,
        "refresh_token": refresh_token,
        "grant_type": "refresh_token"
    }).encode("utf-8")

    token_response = api_request(
        "https://oauth2.googleapis.com/token",
        data=token_data,
        headers={"Content-Type": "application/x-www-form-urlencoded"}
    )

    access_token = token_response["access_token"]

    videos = obtener_videos()
    total_visualizaciones = 0
    videos_consultados = 0
    resultados = []

    for video_id in videos:
        params = urllib.parse.urlencode({
            "ids": f"channel=={CHANNEL_ID}",
            "startDate": inicio.isoformat(),
            "endDate": fin.isoformat(),
            "metrics": "views",
            "filters": f"video=={video_id}"
        })

        url = "https://youtubeanalytics.googleapis.com/v2/reports?" + params

        try:
            respuesta = api_request(
                url,
                headers={"Authorization": f"Bearer {access_token}"}
            )

            filas = respuesta.get("rows", [])
            vistas = int(filas[0][0]) if filas else 0

            total_visualizaciones += vistas
            videos_consultados += 1

            resultados.append({
                "video_id": video_id,
                "visualizaciones": vistas
            })

            print(f"Video {video_id}: {vistas} visualizaciones")

        except Exception as error:
            print(f"ERROR en video {video_id}: {error}")
            raise

    resultado = {
        "actualizado": ahora.isoformat(),
        "fuente": "YouTube Analytics API v2",
        "metodo": "Consulta individual de cada video publicado",
        "periodo": ahora.strftime("%Y-%m"),
        "inicio": inicio.isoformat(),
        "fin": fin.isoformat(),
        "videos_consultados": videos_consultados,
        "visualizaciones": total_visualizaciones,
        "detalle": resultados
    }

    OUTPUT_FILE.parent.mkdir(parents=True, exist_ok=True)
    OUTPUT_FILE.write_text(
        json.dumps(resultado, ensure_ascii=False, indent=2) + "\n",
        encoding="utf-8"
    )

    print(json.dumps(resultado, ensure_ascii=False, indent=2))


if __name__ == "__main__":
    main()
