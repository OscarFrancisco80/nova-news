# Nova Studio — piloto audiovisual aislado

Este piloto **no publica a YouTube**, no crea releases y conserva el motor `video/render.py`, el validador `video/validate.py` y los workflows de producción sin modificaciones. El resultado queda pendiente de aprobación editorial de Oscar. No mezclar la rama de desarrollo con `main` hasta revisar un video real y comprobar imagen, sonido, fuentes y derechos.

## Comprobación de un guion sin producir

```sh
python video/nova_studio_producir.py --entrada guion.txt --solo-revision
```

Usa el intérprete de guiones de Nova, exige 4–8 escenas distintas con `VOZ`, `PANTALLA` y `VISUAL`, tema reconocido, titular, portada, descripción y fuentes. Advierte de longitud de locución, pantalla demasiado extensa y fuente única. Esta comprobación es estructural: una persona aún debe contrastar hechos y derechos.

## Producción privada con motor existente

Instalar primero las dependencias y modelos definidos por el repositorio. No requiere ningún servicio adicional o pago. Para una historia adecuada al tratamiento de noticiero:

```sh
python video/nova_studio_producir.py --entrada guion.txt --salida trabajo-nova/produccion-01 --flujo nuevo --estilo noticiero --voz ef_dora
```

La carpeta padre de salida debe existir y la carpeta final no debe existir. El render usa Kokoro y el flujo elegido; el flujo `nuevo` solo admite automático, noticiero o titulares. La búsqueda de imágenes del motor original sigue funcionando según su contrato; puede desactivarse con `--imagenes ninguna`.

El proceso conserva `original/` y crea `revision/` únicamente cuando el validador técnico pasa y la normalización alcanza el rango de audio de Nova. No se crea `NOVA_PUBLICAR`, `NOVA_PAREJA`, ningún release ni aprobación. No se deben subir los resultados de ensayo a un repositorio público.

## Mejorar sonido de un borrador ya generado

```sh
python video/nova_studio_post.py salida salida_revision
```

Normaliza la locución a un objetivo de -16 LUFS, conserva el stream de imagen H.264 sin recodificación, crea audio AAC y comprueba que el hash de imagen y la duración sean iguales. Conserva miniatura y subtítulos, actualiza la huella real del MP4 en metadatos y manifiesto y ejecuta el validador original de nuevo. Los seis archivos resultantes se escriben en una carpeta diferente. No reutiliza el `validacion.json` previo ni sobrescribe una carpeta existente. Bloquea una entrada que ya pasó por el módulo o que fue aprobada según el manifiesto.

La música es voluntaria. No descargar ni utilizar pistas de terceros sin licencia comprobada. Para usar una pista propia o autorizada, crear un JSON con `titulo`, `autor`, `licencia`, `procedencia` y `uso_comercial_youtube_web_confirmado: true`, **solo después** de confirmar los derechos. El módulo atenúa la música durante la locución, hace fundidos y conserva los créditos; el controlador privado bloquea música en noticias sensibles.

```sh
python video/nova_studio_post.py salida salida_con_musica --musica pista.wav --licencia licencia.json
```

## Repetir las pruebas

```sh
python video/test_nova_studio_post.py
```

En el entorno de ensayo, el validador original comprobó dos videos sintéticos de 8 segundos, 1080x1920, H.264/AAC, con 15 pruebas y -16.0 LUFS. La entrada conservó su SHA-256; se bloquearon una mezcla sin licencia, un segundo procesamiento y la sobrescritura de una carpeta. Los tonos del ensayo no representan locución humana, noticia ni música final. El intérprete original de guiones también aceptó un ejemplo marcado como sintético con cuatro escenas y rechazó una entrada incompleta.

**Pendiente:** renderizar y escuchar una noticia real con Kokoro y los recursos del repositorio, comprobar créditos e imágenes, revisar subtítulos y animaciones y autorizar explícitamente cualquier integración futura en `main`. El texto `VISUAL` orienta la dirección editorial; no implica que el motor represente automáticamente cada instrucción. No prometer una calidad audiovisual que todavía no se ha visto y oído.
