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
