#!/usr/bin/env python3
"""Prepara un espacio separado para producir una noticia con el plugin lemo-opuscar."""
import argparse
import re
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
DESTINO = ROOT / "video" / "salida_lemo"


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--entrada", required=True, help="Guion completo exportado desde el panel")
    parser.add_argument("--nombre", required=True, help="Nombre único de esta película")
    args = parser.parse_args()

    nombre = args.nombre.strip()
    if not re.fullmatch(r"[A-Za-z0-9_-]{1,64}", nombre):
        parser.error("--nombre solo puede contener letras ASCII, números, guion y guion bajo (máx. 64 caracteres)")

    entrada = Path(args.entrada).expanduser().resolve()
    if not entrada.is_file():
        parser.error(f"No existe el archivo de guion: {entrada}")
    guion = entrada.read_text(encoding="utf-8").strip()
    if not guion:
        parser.error("El archivo de guion está vacío")

    carpeta = DESTINO / nombre
    if carpeta.exists():
        parser.error(f"La sesión ya existe; elige otro nombre para no sobrescribirla: {carpeta}")
    carpeta.mkdir(parents=True)
    (carpeta / "guion_noticia.txt").write_text(guion + "\n", encoding="utf-8")
    instrucciones = f"""# Instrucciones para esta pieza de Noticias Nova

Usa el plugin oficial `/lemo-opuscar:lemo-opuscar` solo si el usuario lo invoca. Usa `guion_noticia.txt` como fuente del relato y respeta el contenido factual: no inventes declaraciones, cifras, escenas documentales ni datos. Conserva los enlaces y créditos de fuente que aparezcan en el guion.

## Entrega

- Crea todos los archivos de trabajo y la película terminada dentro de esta carpeta. No escribas ni reemplaces archivos fuera de ella.
- Produce una pieza de noticias sobria, legible y fiel, con identidad de Noticias Nova (azul marino, azul, marfil y acentos coral/amarillo; tipografías Inter/Lora si están disponibles).
- Usa un formato vertical 1080×1920, H.264 y AAC, compatible con el validador `video/validate.py` del repositorio.
- Exporta el archivo terminado como `video.mp4`; incluye `portada.jpg`, `subtitulos.srt`, `metadata.json` con título, fuentes, descripción y SHA-256 del MP4, y `manifiesto.json` con créditos y licencias de todos los recursos usados.
- Si no puedes cumplir un requisito, informa la limitación y no marques el video como aprobado. No publiques el video ni lo subas a Releases.
- Antes de darlo por terminado, ejecuta desde la raíz del repositorio `python video/validate.py video/salida_lemo/{nombre}` y resume sus resultados. La revisión técnica no sustituye la aprobación editorial humana.

Empieza con el estilo *Broadcast News Package* o *Caption News*, el que encaje mejor con esta noticia. Si el usuario no tiene acceso al plugin, no finjas haber generado la película: deja esta carpeta intacta y explica cómo instalarlo según `video/lemo-opuscar/README.md`.
"""
    (carpeta / "INSTRUCCIONES.md").write_text(instrucciones, encoding="utf-8")
    print(f"Sesión preparada: {carpeta.relative_to(ROOT)}")
    print("Lee INSTRUCCIONES.md; luego instala el plugin si hace falta y abre Claude Code desde esta carpeta.")


if __name__ == "__main__":
    main()
