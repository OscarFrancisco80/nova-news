# Lemo-Opuscar para Noticias Nova

Esta integración prepara un espacio de trabajo local y aislado para producir una película con el plugin oficial de Lemo-Opuscar en Claude Code. No cambia el generador Python, el workflow de GitHub Actions ni sus valores predeterminados. No instala el plugin ni envía el guion por sí sola.

## Preparar un guion

Desde la raíz del repositorio:

```sh
python video/lemo-opuscar/preparar.py --entrada guion.txt --nombre noticia-ejemplo
```

El script copia el guion a `video/salida_lemo/noticia-ejemplo/` y crea allí instrucciones para el agente. No modifica el guion original. Los nombres aceptan letras, números, guion y guion bajo.

## Activar Lemo-Opuscar bajo demanda

1. Instala el plugin oficial en Claude Code siguiendo las instrucciones actuales del proyecto: [`lemo-opuscar`](https://github.com/lemomo-ai/lemo-opuscar#install).
2. Abre Claude Code desde la carpeta creada por el script:

   ```sh
   cd video/salida_lemo/noticia-ejemplo
   claude
   ```

3. En Claude Code, invoca `/lemo-opuscar:lemo-opuscar` y pide que siga `INSTRUCCIONES.md`.
4. Revisa el resultado y las fuentes/licencias de cada recurso antes de mover el MP4 a una etapa editorial.

La galería ofrece estilos como *Caption News* y *Broadcast News Package*. Indícale a Claude que aplique la identidad Noticias Nova y el formato vertical 1080×1920; esos estilos no se seleccionan ni ejecutan desde GitHub Actions.

## Requisitos y límites

- Claude Code con el plugin lemo-opuscar instalado explícitamente por el usuario. La cuenta, el acceso al modelo y el consumo de Claude no están incluidos ni se presuponen.
- Node.js 20+, FFmpeg 7+ y Python 3.11+ según los requisitos publicados por el proyecto. El plugin instala otros paquetes cuando se necesitan.
- Una sesión puede tardar decenas de minutos y consumir tokens. No se ejecuta como parte del pipeline automatizado de producción.
- Las guías de estilo y documentación de Lemo-Opuscar 2.x tienen licencia CC BY-NC 4.0 con permiso adicional para crear películas propias, también comerciales. Noticias Nova no copia ni redistribuye esas guías. El código del proyecto se publica bajo MIT; cada material de terceros mantiene sus términos y debe constar en los créditos. Consulta el [LICENSE oficial](https://github.com/lemomo-ai/lemo-opuscar/blob/main/LICENSE).
- El render oficial de Noticias Nova sigue siendo el flujo predeterminado en Actions. Las salidas de Lemo quedan dentro de `video/salida_lemo/` y no se publican como borrador automáticamente.

Para volver al flujo anterior, basta con dejar de usar Claude Code y continuar con **Actions → Producir video**, sin cambiar sus opciones. Puedes borrar la sesión aislada cuando ya no la necesites.
