#!/usr/bin/env python3
"""Producción privada desde un guion Nova Studio, sin releases ni publicación.

Reutiliza el motor y el validador originales; conserva el render base y crea una
versión sonora separada. El comando nunca autoriza YouTube ni escribe en GitHub.
"""

import argparse
import os
import subprocess
import sys
from pathlib import Path

from nova_studio_post import license_music, process
from render import ESTILOS_TODOS, TEMAS, es_sensible, leer_guion

HERE = Path(__file__).resolve().parent


def preflight(path):
    g = leer_guion(path.read_text(encoding="utf-8"))
    required = ("titulo", "portada", "descripcion", "fuentes")
    missing = [name for name in required if not g.get(name)]
    if missing:
        raise ValueError("Guion incompleto: " + ", ".join(missing))
    scenes = g["escenas"]
    if not 4 <= len(scenes) <= 8:
        raise ValueError("Nova Studio espera entre 4 y 8 escenas con locución")
    if len({s["n"] for s in scenes}) != len(scenes):
        raise ValueError("Los números de escena no deben repetirse")
    if any(not s["voz"].strip() or not s["pantalla"].strip() or not s["visual"].strip() for s in scenes):
        raise ValueError("Cada escena necesita VOZ, PANTALLA y VISUAL")
    if g["tema"] not in TEMAS:
        raise ValueError("TEMA no reconocido; opciones: " + ", ".join(sorted(TEMAS)))
    if g["estilo"] and g["estilo"] not in ESTILOS_TODOS:
        raise ValueError("ESTILO del guion no reconocido")
    words = sum(len(s["voz"].split()) for s in scenes)
    warnings = []
    if not 80 <= words <= 145:
        warnings.append(f"{words} palabras; revisar duración y ritmo (orientativo: 80–145).")
    if len(g["fuentes"]) < 2:
        warnings.append("Una sola fuente indicada. Verifica si es primaria y declara la limitación.")
    for scene in scenes:
        count = len(scene["pantalla"].split())
        if not 2 <= count <= 8:
            warnings.append(f"Escena {scene['n']}: texto en pantalla de {count} palabras; ideal 2–8.")
    print(f"Estructura correcta: {len(scenes)} escenas, {words} palabras de voz, tema {g['tema']}.")
    for warning in warnings:
        print("AVISO:", warning)
    print("La revisión estructural no comprueba hechos, derechos sobre imágenes ni aprobación editorial.")
    return g


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--entrada", type=Path, required=True)
    p.add_argument("--salida", type=Path, help="carpeta nueva: contendrá original y revision")
    p.add_argument("--solo-revision", action="store_true", help="validar guion sin producir ni buscar recursos")
    p.add_argument("--voz", choices=("ef_dora", "em_alex", "em_santa"), default="ef_dora")
    p.add_argument("--estilo", choices=["auto"] + sorted(ESTILOS_TODOS), default="auto")
    p.add_argument("--flujo", choices=("actual", "nuevo"), default="actual")
    p.add_argument("--imagenes", choices=("auto", "ninguna"), default="auto")
    p.add_argument("--graficas", action="store_true", help="usar gráficas conceptuales originales si faltan imágenes")
    p.add_argument("--musica", type=Path)
    p.add_argument("--licencia", type=Path)
    a = p.parse_args()
    try:
        script = a.entrada.resolve()
        g = preflight(script)
        if a.solo_revision:
            return 0
        if a.salida is None or a.salida.exists() or not a.salida.resolve().parent.is_dir():
            raise ValueError("Indica una carpeta --salida nueva; no se sobrescribirá nada")
        if (a.musica is None) != (a.licencia is None):
            raise ValueError("Si usas música, debes indicar su licencia")
        if a.musica and es_sensible(g):
            raise ValueError("No se añadirá música a una historia sensible")
        requested = a.estilo if a.estilo != "auto" else (g.get("estilo") or "auto")
        if requested in ("noticiero", "titulares") and a.flujo != "nuevo":
            raise ValueError("Noticiero y titulares necesitan --flujo nuevo")
        if a.flujo == "nuevo" and requested not in ("auto", "noticiero", "titulares"):
            raise ValueError("El flujo nuevo solo admite auto, noticiero o titulares")
        if requested == "titulares" and es_sensible(g):
            raise ValueError("Para una noticia sensible del flujo nuevo elige noticiero o automático")
        if a.musica:
            license_music(a.musica, a.licencia, {"tema": g["tema"]})
        destination = a.salida.resolve()
        destination.mkdir()
        original = destination / "original"
        enhanced = destination / "revision"
        cmd = [sys.executable, str(HERE / "render.py"), "--entrada", str(script), "--salida", str(original),
               "--voz", a.voz, "--imagenes", a.imagenes, "--flujo", a.flujo, "--motor-voz", "kokoro"]
        if a.estilo != "auto":
            cmd += ["--estilo", a.estilo]
        env = os.environ.copy()
        if a.graficas:
            env["NOVA_GRAFICAS_FALLBACK"] = "1"
        subprocess.run(cmd, check=True, env=env)
        subprocess.run([sys.executable, str(HERE / "validate.py"), str(original)], check=True)
        process(original, enhanced, a.musica, a.licencia)
        print("NOVA STUDIO: revisión técnica completada; PENDIENTE DE APROBACIÓN EDITORIAL.")
        print("Versión base:", original)
        print("Versión para revisión:", enhanced)
        print("No se creó ningún Release ni se autorizó publicación.")
        return 0
    except (OSError, ValueError, RuntimeError, subprocess.CalledProcessError) as exc:
        print(f"PRODUCCIÓN BLOQUEADA: {exc}. Si se generaron archivos, quedan en la carpeta privada de salida.", file=sys.stderr)
        return 1


if __name__ == "__main__":
    raise SystemExit(main())
