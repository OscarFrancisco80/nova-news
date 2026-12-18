#!/usr/bin/env python3
"""NOVA STUDIO PRO - Motor de producción audiovisual."""

import argparse
import json
import subprocess
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
MOTOR = HERE / "render.py"

PERFILES = {
    "signal": {
        "nombre": "NOVA SIGNAL",
        "estilo": "titulares",
        "direccion": "Futurista, minimalista, alto contraste"
    },
    "cinema": {
        "nombre": "NOVA CINEMA",
        "estilo": "cine",
        "direccion": "Documental cinematografico"
    },
    "data": {
        "nombre": "NOVA DATA",
        "estilo": "financiero",
        "direccion": "Datos y visualizacion"
    },
    "world": {
        "nombre": "NOVA WORLD",
        "estilo": "global",
        "direccion": "Contexto internacional"
    },
    "sport": {
        "nombre": "NOVA SPORT",
        "estilo": "editorial",
        "direccion": "Energia y ritmo deportivo"
    },
    "culture": {
        "nombre": "NOVA CULTURE",
        "estilo": "editorial",
        "direccion": "Arte y narrativa editorial"
    },
    "live": {
        "nombre": "NOVA LIVE",
        "estilo": "urgente",
        "direccion": "Informacion de ultima hora"
    },
    "explainer": {
        "nombre": "NOVA EXPLAINER",
        "estilo": "tres_d",
        "direccion": "Explicacion visual"
    }
}

TEMAS = {
    "eco": "data",
    "seg": "live",
    "pol": "signal",
    "soc": "signal",
    "mun": "world",
    "amb": "explainer",
    "tec": "explainer",
    "dep": "sport",
    "cul": "culture",
    "gen": "signal"
}


def main():
    parser = argparse.ArgumentParser(
        description="NOVA STUDIO PRO"
    )

    parser.add_argument("--entrada")
    parser.add_argument(
        "--salida",
        default=str(HERE / "salida_pro")
    )
    parser.add_argument(
        "--perfil",
        choices=["auto"] + list(PERFILES),
        default="auto"
    )
    parser.add_argument(
        "--listar",
        action="store_true"
    )

    args = parser.parse_args()

    if args.listar:
        print(json.dumps(
            PERFILES,
            ensure_ascii=False,
            indent=2
        ))
        return

    if not args.entrada:
        parser.error("Debes indicar --entrada")

    if not MOTOR.is_file():
        sys.exit("Motor original no encontrado")

    from render import leer_guion

    entrada = Path(args.entrada).resolve()
    guion = leer_guion(
        entrada.read_text(encoding="utf-8")
    )

    perfil = args.perfil

    if perfil == "auto":
        perfil = TEMAS.get(
            guion.get("tema", "gen"),
            "signal"
        )

    config = PERFILES[perfil]

    salida = Path(args.salida).resolve()
    salida.mkdir(parents=True, exist_ok=True)

    print("=" * 50)
    print("NOVA STUDIO PRO")
    print(config["nombre"])
    print(config["direccion"])
    print("=" * 50)

    comando = [
        sys.executable,
        str(MOTOR),
        "--entrada", str(entrada),
        "--salida", str(salida),
        "--flujo", "nuevo",
        "--estilo", config["estilo"]
    ]

    subprocess.run(comando, check=True)

    manifiesto = {
        "motor": "NOVA STUDIO PRO",
        "version": "0.1",
        "perfil": perfil,
        "direccion_creativa": config,
        "titulo": guion.get("titulo", ""),
        "estado": "pendiente_revision",
        "publicacion_automatica": False
    }

    (salida / "produccion_pro.json").write_text(
        json.dumps(
            manifiesto,
            ensure_ascii=False,
            indent=2
        ),
        encoding="utf-8"
    )

    print("Produccion finalizada.")
    print("Requiere revision editorial.")


if __name__ == "__main__":
    main()
