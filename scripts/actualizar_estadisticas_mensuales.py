import json
import os
import urllib.parse
import urllib.request
from datetime import datetime
from pathlib import Path
from zoneinfo import ZoneInfo

BASE_DIR = Path(__file__).resolve().parent.parent
OUTPUT_FILE = BASE_DIR / "data" / "estadisticas-mensuales-youtube.json"

MAX_RESULTADOS = 200


def api_request(url, data=None, headers=None):
    request = urllib.request.Request(
        url,
        data=data,
        headers=headers or {},
        method="POST" if data is not None else "GET"
    )

    with urllib.request.urlopen(request, timeout=30) as response:
        return json.loads(response.read().decode("utf-8"))


def main():
    client_id = os.environ["YT_CLIENT_ID"]
    client_secret = os.environ["YT_CLIENT_SECRET"]
    refresh_token = os.environ["YT_ANALYTICS_REFRESH_TOKEN"]

    # Período según la hora de Chile
    ahora = datetime.now(ZoneInfo("America/Santiago"))
    inicio = ahora.replace(day=1).date()
    fin = ahora.date()

    # Renovar el token de acceso
    token_data = urllib.parse.urlencode({
        "client_id": client_id,
        "client_secret": client_secret,
        "refresh_token": refresh_token,
        "grant_type": "refresh_token"
    }).encode("utf-8")

    token_response = api_request(
        "https://oauth2.googleapis.com/token",
        data=token_data,
        headers={
            "Content-Type": "application/x-www-form-urlencoded"
        }
    )

    access_token = token_response["access_token"]

    # Consultar las visualizaciones mensuales desglosadas por video
    total_visualizaciones = 0
    total_videos = 0
    inicio_pagina = 1

    while True:
        params = urllib.parse.urlencode({
            "ids": "channel==MINE",
            "startDate": inicio.isoformat(),
            "endDate": fin.isoformat(),
            "metrics": "views",
            "dimensions": "video",
            "sort": "-views",
            "maxResults": MAX_RESULTADOS,
            "startIndex": inicio_pagina
        })

        report = api_request(
            "https://youtubeanalytics.googleapis.com/v2/reports?" + params,
            headers={
                "Authorization": f"Bearer {access_token}"
            }
        )

        filas = report.get("rows", [])

        if not filas:
            break

        # Cada fila contiene el ID del video y sus visualizaciones del mes
        for fila in filas:
            total_visualizaciones += int(fila[1])
            total_videos += 1

        print(
            f"Página desde {inicio_pagina}: "
            f"{len(filas)} videos consultados"
        )

        if len(filas) < MAX_RESULTADOS:
            break

        inicio_pagina += MAX_RESULTADOS

    resultado = {
        "actualizado": ahora.isoformat(),
        "fuente": "YouTube Analytics API v2",
        "metodo": "Suma de visualizaciones mensuales por video",
        "periodo": ahora.strftime("%Y-%m"),
        "inicio": inicio.isoformat(),
        "fin": fin.isoformat(),
        "videos_consultados": total_videos,
        "visualizaciones": total_visualizaciones
    }

    OUTPUT_FILE.parent.mkdir(parents=True, exist_ok=True)

    OUTPUT_FILE.write_text(
        json.dumps(resultado, ensure_ascii=False, indent=2) + "\n",
        encoding="utf-8"
    )

    print(json.dumps(resultado, ensure_ascii=False, indent=2))


if __name__ == "__main__":
    main()
