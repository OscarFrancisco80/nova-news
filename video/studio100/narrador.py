
import argparse
import json
import subprocess
from pathlib import Path

import numpy as np
import soundfile as sf
from kokoro_onnx import Kokoro

BASE = Path(__file__).resolve().parent.parent
MODELOS = BASE / "modelos"

VOCES = [
    "ef_dora",
    "em_alex",
    "em_santa"
]


def localizar_modelo():

    modelos = sorted(
        MODELOS.rglob("*.onnx")
    )

    modelos = [
        m for m in modelos
        if "kokoro" in m.name.lower()
    ]

    voces = sorted(
        MODELOS.rglob("voices*.bin")
    )

    if not modelos or not voces:
        raise FileNotFoundError(
            "No se encontraron los modelos "
            "Kokoro y su archivo de voces"
        )

    modelos.sort(
        key=lambda m: (
            "int8" not in m.name.lower(),
            str(m)
        )
    )

    return modelos[0], voces[0]


def normalizar_audio(origen, destino):

    subprocess.run([
        "ffmpeg",
        "-v", "error",
        "-y",
        "-i", str(origen),
        "-af",
        "highpass=f=70,"
        "lowpass=f=11000,"
        "loudnorm=I=-16:TP=-1.5:LRA=7",
        "-ar", "48000",
        "-ac", "1",
        "-c:a", "pcm_s16le",
        str(destino)
    ], check=True)


def sintetizar(
    motor,
    texto,
    voz,
    velocidad,
    destino
):

    muestras, frecuencia = motor.create(
        texto,
        voice=voz,
        speed=velocidad,
        lang="es"
    )

    muestras = np.asarray(
        muestras,
        dtype=np.float32
    )

    if muestras.size == 0:
        raise ValueError(
            "La narracion no contiene audio"
        )

    if not np.isfinite(muestras).all():
        raise ValueError(
            "Audio con muestras invalidas"
        )

    temporal = destino.with_name(
        destino.stem + "_original.wav"
    )

    try:

        sf.write(
            temporal,
            muestras,
            frecuencia
        )

        normalizar_audio(
            temporal,
            destino
        )

    finally:

        temporal.unlink(missing_ok=True)

    informacion = sf.info(destino)

    return {
        "archivo": destino.name,
        "duracion": round(
            informacion.duration, 3
        ),
        "frecuencia": informacion.samplerate,
        "canales": informacion.channels
    }


def main():

    parser = argparse.ArgumentParser()

    parser.add_argument(
        "--direccion",
        required=True
    )

    parser.add_argument(
        "--salida",
        default="audios"
    )

    parser.add_argument(
        "--voz",
        choices=VOCES,
        default="em_alex"
    )

    parser.add_argument(
        "--velocidad",
        type=float,
        default=1.0
    )

    args = parser.parse_args()

    if not 0.8 <= args.velocidad <= 1.2:
        parser.error(
            "Velocidad permitida: 0.8 a 1.2"
        )

    direccion = json.loads(
        Path(args.direccion).read_text(
            encoding="utf-8"
        )
    )

    carpeta = Path(args.salida)

    carpeta.mkdir(
        parents=True,
        exist_ok=True
    )

    modelo, voces = localizar_modelo()

    print("Cargando Kokoro")
    print("Modelo:", modelo.name)
    print("Voz:", args.voz)

    motor = Kokoro(
        str(modelo),
        str(voces)
    )

    registro = []

    for escena in direccion["escenas"]:

        numero = escena["numero"]

        texto = escena["narracion"].strip()

        if not texto:
            raise ValueError(
                f"Escena {numero} sin narracion"
            )

        destino = carpeta / (
            f"escena_{numero:02d}.wav"
        )

        print(
            f"Generando voz de escena {numero}",
            flush=True
        )

        resultado = sintetizar(
            motor,
            texto,
            args.voz,
            args.velocidad,
            destino
        )

        resultado["escena"] = numero
        resultado["texto"] = texto
        resultado["voz"] = args.voz

        registro.append(resultado)

        print(
            "Duracion:",
            resultado["duracion"],
            "segundos"
        )

    informe = {
        "sistema": "NOVA STUDIO 100",
        "motor": "Kokoro ONNX",
        "idioma": "es",
        "voz": args.voz,
        "voz_sintetica": True,
        "velocidad": args.velocidad,
        "duracion_total": round(
            sum(
                r["duracion"]
                for r in registro
            ),
            3
        ),
        "escenas": registro,
        "publicacion_autorizada": False
    }

    (carpeta / "narracion.json").write_text(
        json.dumps(
            informe,
            ensure_ascii=False,
            indent=2
        ),
        encoding="utf-8"
    )

    print("NARRACION COMPLETADA")
    print("Escenas:", len(registro))
    print("PUBLICACION NO AUTORIZADA")


if __name__ == "__main__":
    main()
