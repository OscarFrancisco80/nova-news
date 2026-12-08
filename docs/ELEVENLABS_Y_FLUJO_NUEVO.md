# ElevenLabs y flujo nuevo de noticiero (opcionales)

**Nada de esto cambia el flujo actual.** Por defecto el video se hace como siempre: voz Kokoro, estilos de siempre, carpeta `salida`.
Todo lo nuevo se activa con casillas al ejecutar **Producir video** y queda apagado si no las tocas.

## Revisión previa del proyecto
- No existen `AGENTS.md` ni `CLAUDE.md`: las reglas del proyecto están en `docs/NOVA_VISUAL_ENGINE.md`.
- Los videos se hacen en GitHub Actions con Python, Pillow, FFmpeg y la voz Kokoro; salen como MP4 1080x1920 H.264 + AAC, con `metadata.json`, `manifiesto.json` y `validacion.json`, y se guardan como borrador (Release) para revisión humana.
- Las llamadas a ElevenLabs ocurren en ese mismo trabajo de GitHub Actions (el "backend"). El panel y el navegador nunca ven la clave.

## 1. ElevenLabs (voz opcional)
**Qué hace:** con `motor_voz = elevenlabs` intenta narrar con ElevenLabs. Si algo falla, el video se hace igual con Kokoro y queda anotado en `metadata.json` (`voz_info.respaldo`).

**Dónde poner la clave** (nunca en archivos del repositorio):
1. GitHub → tu repositorio → **Settings → Secrets and variables → Actions → New repository secret**.
2. Nombre: `ELEVENLABS_API_KEY`. Valor: tu clave. Guardar.
3. Opcional, en la pestaña **Variables**: `ELEVENLABS_VOICE_ID` (otra voz) y `ELEVENLABS_MODEL` (por defecto `eleven_flash_v2_5`, el más económico).
4. Si alguna vez lo pruebas en tu Mac: en Terminal, `export ELEVENLABS_API_KEY="tu-clave"` (solo en esa sesión; no lo guardes en un archivo).

**Licencia (lo más importante):** según ElevenLabs, el plan gratuito da 10.000 créditos al mes y acceso a la API, pero **no tiene licencia comercial y exige citar `elevenlabs.io` en el título al publicar**. Un medio que busca monetizar no puede usar ese audio en sus videos. Por eso:
- Con plan gratuito (o plan que no se puede leer) el módulo **se niega a trabajar** salvo que marques "acepto uso no comercial". Ese video queda marcado en `metadata.json` y en las notas del borrador, y el título de publicación sugerido lleva `| elevenlabs.io`.
- Con un plan de pago (Starter o superior) la licencia comercial aplica y no hay aviso. **No se activó ni se necesita ninguna suscripción.**

**Cuota:** antes de gastar nada se consulta cuántos créditos quedan. Con el modelo económico, un video de 90 s usa del orden de 700 a 800 créditos (cifra estimada: 0,5 crédito por carácter), es decir unos 12 videos al mes con el plan gratuito.

**Errores controlados** (todos terminan en el respaldo Kokoro): falta de clave, clave inválida o sin permisos, cuota agotada o insuficiente, voz o función de pago, límite de solicitudes, servicio caído, sin red, audio vacío, plan gratuito sin aceptación.

**Limitaciones:** la voz por defecto es una voz predefinida de ElevenLabs; en español puede sonar con acento. No se probó contra el servicio real (no hay clave en el entorno de desarrollo): se probó con respuestas simuladas. Hay que escuchar una prueba antes de decidir.

## 2. lemo-opuscar (opción local, separada)
- Lemo-Opuscar es un plugin para agentes como **Claude Code**: el agente escribe y renderiza el código de cada película. Es una opción local y manual; no se ejecuta en GitHub Actions ni sustituye al renderizador actual. Para preparar un guion aislado, sigue `video/lemo-opuscar/README.md`.
- La documentación y las guías de estilo de la versión 2.x tienen licencia **CC BY-NC 4.0**, junto con un permiso explícito para que el usuario y su equipo las usen o adapten al hacer sus propias películas, incluso comerciales. No se redistribuye la biblioteca de estilos dentro de Noticias Nova. El código tiene licencia MIT; los materiales de terceros conservan sus licencias y deben acreditarse. Revisa el `LICENSE` del repositorio oficial para los términos completos.
- El plugin puede requerir una cuenta de Claude Code y consumo de esa cuenta. No se instala ni activa automáticamente, no se envía el guion a un tercero hasta que el usuario lo ejecute con Claude Code, y no es necesario para el render de Actions.

## 3. Flujo nuevo propio (opcional, apagado por defecto)
Se activa con `flujo = nuevo`. Hay dos estilos, con la identidad de Noticias Nova:
- **noticiero:** placa de marca, tarjeta con un dato por pantalla, pestaña de categoría, franja inferior que "voltea" el titular, línea de fuente y entrada del canal (primer segundo y medio). Ritmo sobrio.
- **titulares:** subtítulos grandes que "golpean" pantalla, de 3 a 4 palabras, pensados para verse sin sonido; imagen a pantalla completa oscurecida cuando existe.
En ambos: fuentes visibles, créditos de imágenes, rótulo "Imagen referencial" y pantalla final de fuentes. En temas sensibles solo se usa `noticiero`.

**Identidad:** `video/marca.json` define nombre, lema y colores. Cámbialos y el estilo cambia. El logotipo es una placa dibujada en código; si más adelante tienes un logo oficial, se incorpora como imagen.
**Salidas separadas:** el flujo nuevo escribe en `salida_nuevo` y sus borradores se llaman `borrador-nuevo-...`. No pisan nada del flujo actual.
**Formato:** idéntico al actual (1080x1920, H.264, AAC, 30 cuadros por segundo, mismos metadatos y validador).
**Música:** no se incluye. No hay una fuente de licencias verificada; sin música no se tapa la narración. Queda pendiente.

## 4. Uso
**Actions → Producir video → Run workflow.** Casillas nuevas: `flujo` (actual/nuevo), `motor_voz` (kokoro/elevenlabs) y `acepto_uso_no_comercial`. Dejarlas como están reproduce el comportamiento anterior.

## 5. Volver al flujo anterior
- Para usar solo lo de siempre: no cambies las casillas.
- Para quitar lo nuevo del todo: en GitHub borra `video/voz_elevenlabs.py` y `video/marca.json`, y restaura `video/render.py`, `video/validate.py` y `.github/workflows/render.yml` desde su **History**. El monitor, el panel y el Worker no se ven afectados.

## 6. Pendiente
- Escuchar una prueba de ElevenLabs y decidir si compensa un plan de pago (solo así se puede monetizar).
- Música y efectos con licencia verificada.
- Logotipo oficial y tipografía de marca, si existen.
- Un panel para elegir flujo, voz y estilo sin entrar a GitHub.
