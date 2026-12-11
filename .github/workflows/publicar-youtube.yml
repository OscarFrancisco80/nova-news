name: Publicar en YouTube

# Se ejecuta cuando una Versión pasa a normal (aprobada), cuando se edita,
# cada 15 minutos (para respetar fechas programadas) y a mano.
on:
  release:
    types: [released, edited]
  schedule:
    - cron: "*/15 * * * *"
  workflow_dispatch:

permissions:
  contents: write

# Nunca dos ejecuciones a la vez: evita subir el mismo video dos veces.
concurrency:
  group: publicar-youtube
  cancel-in-progress: false

jobs:
  publicar:
    runs-on: ubuntu-latest
    steps:
      - uses: actions/checkout@v4

      - uses: actions/setup-python@v5
        with:
          python-version: "3.12"

      - name: Instalar dependencias
        run: pip install google-api-python-client google-auth requests

      - name: Publicar videos aprobados
        env:
          GITHUB_TOKEN: ${{ secrets.GITHUB_TOKEN }}
          YT_CLIENT_ID: ${{ secrets.YT_CLIENT_ID }}
          YT_CLIENT_SECRET: ${{ secrets.YT_CLIENT_SECRET }}
          YT_REFRESH_TOKEN: ${{ secrets.YT_REFRESH_TOKEN }}
          NTFY_TOPIC: ${{ secrets.NTFY_TOPIC }}
          # Interruptor: mientras no valga "si", solo revisa y reporta (modo prueba).
          PUBLICACION_ACTIVA: ${{ vars.PUBLICACION_YOUTUBE_ACTIVA }}
        run: python scripts/publicar_youtube.py

      - name: Guardar registro de publicaciones
        if: always()
        run: |
          git config user.name "nova-bot"
          git config user.email "nova-bot@users.noreply.github.com"
          git add publicaciones/registro.json 2>/dev/null || true
          if ! git diff --cached --quiet; then
            git commit -m "Registro de publicaciones en YouTube"
            git pull --rebase
            git push
          fi
