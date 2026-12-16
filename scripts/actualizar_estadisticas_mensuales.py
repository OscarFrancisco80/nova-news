import json
import os
import urllib.parse
import urllib.request
import urllib.error
from datetime import datetime, timedelta
from pathlib import Path
from zoneinfo import ZoneInfo

BASE_DIR = Path(__file__).resolve().parent.parent
OUTPUT_FILE = BASE_DIR / "data" / "estadisticas-mensuales-youtube.json"

CHANNEL_ID = "UCQ9SG21WHaeEVfAk6VCPocA"


def api_request(url, data=None, headers=None):
    request = urllib.request.Request(
        url,
        data=data,
        headers=headers or {},
        method="POST" if data is not None else "GET"
    )

    try:
        with urllib.request.urlopen(request, timeout=30) as response:
            return json.loads(response.read().decode("utf-8"))

    except urllib.error.HTTPError as error:
        body = error.read().decode("utf-8", errors="replace")

        try:
            detail = json.loads(body)
            safe_detail = {
                "error": detail.get("error"),
                "error_description": detail.get("error_description")
            }
        except json.JSONDecodeError:
            safe_detail = {"respuesta": "Error HTTP de Google"}

        raise RuntimeError(
            f"Google respondió HTTP {error.code}: "
            f"{json.dumps(safe_detail, ensure_ascii=False)}"
        ) from None


def main():
    client_id = os.environ["YT_CLIENT_ID"]
    client_secret = os.environ["YT_CLIENT_SECRET"]
    refresh_token = os.environ["YT_ANALYTICS_REFRESH_TOKEN"]

    ahora = datetime.now(ZoneInfo("America/Santiago"))

    # Últimos siete días completos, sin incluir hoy.
    fin = ahora.date() - timedelta(days=1)
    inicio = fin - timedelta(days=6)

    print(f"Período consultado: {inicio} al {fin}")

    token_data = urllib.parse.urlencode({
        "client_id": client_id,
        "client_secret": client_secret,
        "refresh_token": refresh_token,
        "grant_type": "refresh_token"
    }).encode("utf-8")

    token = api_request(
        "https://oauth2.googleapis.com/token",
        data=token_data,
        headers={
            "Content-Type": "application/x-www-form-urlencoded"
        }
    )

    access_token = token["access_token"]

    params = urllib.parse.urlencode({
        "ids": f"channel=={CHANNEL_ID}",
        "startDate": inicio.isoformat(),
        "endDate": fin.isoformat(),
        "metrics": "views"
    })

    url = (
        "https://youtubeanalytics.googleapis.com/v2/reports?"
        + params
    )

    respuesta = api_request(
        url,
        headers={
            "Authorization": f"Bearer {access_token}"
        }
    )

    filas = respuesta.get("rows", [])

    if not filas:
        raise RuntimeError(
            "Google no devolvió datos de visualizaciones. "
            "Se conserva el archivo anterior."
        )

    total = int(filas[0][0])

    resultado = {
        "actualizado": ahora.isoformat(),
        "fuente": "YouTube Analytics API v2",
        "metodo": "Consulta total del canal",
        "periodo": "Últimos 7 días",
        "inicio": inicio.isoformat(),
        "fin": fin.isoformat(),
        "visualizaciones": total
    }

    OUTPUT_FILE.parent.mkdir(parents=True, exist_ok=True)

    OUTPUT_FILE.write_text(
        json.dumps(resultado, ensure_ascii=False, indent=2) + "\n",
        encoding="utf-8"
    )

    print(f"Visualizaciones del canal: {total}")
    print(json.dumps(resultado, ensure_ascii=False, indent=2))


if __name__ == "__main__":
    main()
