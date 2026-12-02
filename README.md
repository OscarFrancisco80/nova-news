# NOVA NEWS (Fase 1)
Monitor de noticias por RSS que corre solo en GitHub Actions.
- `feeds.json`: lista de fuentes (editable).
- `scripts/fetch_news.py`: descarga, elimina duplicados y agrupa eventos.
- `data/`: resultados (news.json, events.json, status.json).
Solo guarda titular, enlace, fuente, fecha y un resumen corto. Todo se verifica contra el enlace original.
