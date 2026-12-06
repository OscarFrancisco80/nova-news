# NOVA VISUAL ENGINE: orden integrada y estado real

Esta orden amplía las capacidades audiovisuales del proyecto existente sin reconstruirlo.
Regla principal: el sistema periodístico (monitor, verificación, guiones, panel, aprobación) no se toca.

## 1. Auditoría (arquitectura real del proyecto)

| Capa | Lo que existe | Dónde corre |
|---|---|---|
| Monitor de noticias | Worker de Cloudflare cada minuto, 14+ fuentes, avisos por ntfy | Cloudflare (gratis) |
| Respaldo y archivo | `scripts/fetch_news.py` | GitHub Actions |
| Panel | `index.html`: eventos, fichas de verificación, guion de reel por escenas | GitHub Pages |
| Guiones | Worker + Workers AI (ficha de hechos + guion), revisión de cifras/nombres/citas | Cloudflare |
| Estudio de video | `video/render.py`: voz Kokoro, 10 estilos, imágenes, transiciones, subtítulos, validación | GitHub Actions |
| Aprobación | Humana; la publicación automática no existe todavía | pendiente |

La orden original supone Claude Code, Remotion, React, n8n y Skills instalados. **Este proyecto no usa ninguno de ellos**:
Claude Code exige un plan de pago (presupuesto: $0), la automatización la hacen el Worker y GitHub Actions, y el estudio
de video está escrito en Python (Pillow + FFmpeg), que ya funciona y es más barato de ejecutar. No se reemplazó nada.

## 2. Skills evaluados (verificados el 5-dic-2026)

| Repositorio | Existe | Licencia | Requisitos | Decisión |
|---|---|---|---|---|
| madhavsomani/animation-skills | sí | MIT | agente de código (Claude Code/Codex), Remotion, three.js | No se instala (sin Claude Code). Se usa como referencia de estilos: *case-file/dossier*, *retro poster*, *pixel arcade*, *iso-diorama*. |
| lubomier/explainer-video-skill | sí | MIT | Claude Code, Remotion, Node 20; imágenes con Gemini (clave) y voz paga opcional | No se instala. Su método (guion → personajes → escenas → voz → control de audio) se adopta como proceso; el `check-audio` es una idea a portar. |
| remotion-dev/skills | sí | sin archivo de licencia en la raíz (Remotion tiene licencia propia) | un proyecto Remotion | No aplica: el proyecto no usa Remotion. |

Los Skills no se pueden instalar sin un agente de código. Lo aprovechable se incorpora como diseño y proceso, no como instalación.

## 3. Estado de cada capacidad

Clasificación: **Implementada y probada** · **Parcial** · **Pendiente** · **No viable con presupuesto $0**

| Capacidad pedida | Estado | Detalle |
|---|---|---|
| Storytelling Engine (guion → escenas) | Implementada y probada | Escenas con duración, voz, texto en pantalla, visual e imagen; `manifiesto.json` |
| Voz y subtítulos sincronizados | Implementada y probada | Kokoro; palabra resaltada; SRT |
| Editorial Design Studio | Implementada y probada | 10 estilos con tipografía y paleta propias, portada, pantalla final de fuentes |
| Video Director | Parcial | Elige estilo por tema, sensibilidad y rotación; no planifica escenas por sí solo (lo hace el guion) |
| Imágenes en los videos | Implementada (búsqueda en Commons sin probar con el servicio real) | Propias, enlace del editor o Wikimedia Commons con licencias abiertas; rótulo y créditos |
| Cinematic Motion | Parcial | Empuje de cámara, paralaje de luces, transiciones por estilo; sin travelling 3D |
| Motion Graphics | Parcial | Cifras animadas, citas, etiquetas de fuente; mapas, líneas de tiempo y gráficos estadísticos pendientes (requieren datos estructurados con trazabilidad) |
| World Builder | Parcial | Fondos 2D/2.5D por estilo e imágenes reales; escenarios 3D no |
| Estilos 1-12 de la orden | Parcial | Equivalentes hoy: editorial, minimalista, isométrico simple (3D), documental (cine + imágenes), mixto (imagen + tipografía). Pendientes: *case file*, *vector world*, *2D character*. No viables: *cinematic/cartoon 3D*, *reconstrucción cinematográfica* |
| Character Studio | No viable con $0 | Personajes consistentes en 3D o ilustrados exigen generación de imágenes o 3D en GPU. Alternativa pendiente: personajes-pictograma dibujados en código |
| Música y efectos | Pendiente | Falta una fuente con licencias verificadas |
| Control de calidad | Implementada y probada | `validate.py`: formato, códecs, duración, peso, volumen, huella, créditos |
| Trazabilidad y aprobación | Parcial | El manifiesto guarda noticia, fuentes, guion, escenas, recursos y archivo con huella; falta el botón de aprobar |
| Dependencias de pago | Ninguna | Todo gratuito |

## 4. Reglas editoriales del estudio

1. Nada se publica sin aprobación humana. El manifiesto deja el estado "pendiente de revisión humana".
2. Una imagen de terceros solo se usa con autor y licencia que permita uso comercial y modificación. Se rotula "Imagen referencial" salvo que sea una foto propia.
3. No se buscan personas. Cómic, manga y 3D no se usan en temas sensibles.
4. No se dibujan gráficos con datos inventados.
5. No se presentan recreaciones como imágenes documentales.
6. El estilo y la composición varían entre videos (YouTube desmonetiza contenido de plantilla repetitiva).

## 5. Procedimiento de recuperación

Todo el código está en Git. Para volver atrás: en GitHub, abrir el archivo, **History**, elegir una versión anterior y restaurarla.
El estudio de video está aislado en la carpeta `video/`; borrarla no afecta al monitor, al panel ni al Worker.
