# Estudio de video NOVA NEWS

Convierte el guion del panel en un video vertical 1080x1920 (H.264 + AAC) con voz Kokoro, cifras animadas,
subtítulos con palabra resaltada, chips de fuente y pantalla final de fuentes. Todo gratuito.

- `render.py`: lee el guion, narra, dibuja y codifica. Estilos por tema: financiero, urgente, institucional, global, digital, editorial.
- `validate.py`: comprueba formato, códecs, duración, peso, volumen y huella antes de la revisión editorial.
- `get_models.sh`: descarga la voz (una vez).
- `fonts/`: Inter y Lora (licencia SIL OFL).

Reglas: no se dibujan gráficos con datos inventados; no se usan fotos de archivo como si fueran del hecho;
el cierre indica que la narración es sintética. Ningún video se publica sin aprobación humana.

Prueba local (Mac, con Python y FFmpeg): `pip install -r requirements.txt && bash get_models.sh && python render.py --entrada guion.txt --salida salida`

## Imágenes (nuevo)
Cada escena puede llevar `IMAGEN:` (archivo de `imagenes/`, enlace con autor y licencia, o término de búsqueda).
Sin esa línea, el estudio busca una imagen de una institución o lugar nombrado en la narración (máx. 3 por video)
en Wikimedia Commons, solo con licencias abiertas. Ver `imagenes/LEEME.md`. Salidas nuevas: `manifiesto.json`.

## Opciones nuevas (apagadas por defecto)
`--flujo nuevo` (estilos noticiero y titulares, identidad en `marca.json`, salida separada) y
`--motor-voz elevenlabs` (voz opcional con respaldo Kokoro; el plan gratuito no tiene licencia comercial).
Ver `docs/ELEVENLABS_Y_FLUJO_NUEVO.md`.

## Lemo-Opuscar (opción local, separada)
Lemo-Opuscar funciona como plugin de Claude Code y crea cada película mediante un agente. No es un motor ejecutable desde GitHub Actions. Para preparar una sesión aislada con el guion, ejecuta:

```sh
python video/lemo-opuscar/preparar.py --entrada guion.txt --nombre noticia-ejemplo
```

Luego sigue `video/salida_lemo/noticia-ejemplo/INSTRUCCIONES.md`. El directorio `salida_lemo/` no se mezcla con `salida/` ni `salida_nuevo/`; el flujo de Actions sigue igual y no selecciona Lemo. Requisitos, instalación y límites: `video/lemo-opuscar/README.md`.
