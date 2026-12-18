
import argparse
import json
from pathlib import Path

import numpy as np
import soundfile as sf

SR = 48000
FPS = 30

PERFILES = {
    "cinema": (64, 48, 0.70),
    "kinetic": (112, 55, 0.85),
    "3d": (86, 48, 0.65),
    "collage": (94, 53, 0.55),
    "data": (100, 48, 0.45),
    "illustration": (108, 60, 0.60),
    "broadcast": (104, 50, 0.60),
    "documentary": (60, 45, 0.30),
    "digital": (126, 48, 0.85),
    "experimental": (92, 46, 0.70)
}


def frecuencia(nota):
    return 440 * 2 ** ((nota - 69) / 12)


def tiempo(segundos):
    return np.arange(
        int(segundos * SR),
        dtype=np.float32
    ) / SR


def envolvente(t, ataque, caida):
    return (
        np.minimum(t / max(ataque, .001), 1)
        * np.exp(-t / caida)
    )


def pulso(segundos, nota):
    t = tiempo(segundos)

    return (
        np.sin(2 * np.pi * frecuencia(nota) * t)
        * envolvente(t, .015, .16)
    ).astype(np.float32)


def ambiente(segundos, nota, intensidad):

    t = tiempo(segundos)
    resultado = np.zeros_like(t)

    for i, intervalo in enumerate([0, 7, 12]):

        f = frecuencia(nota + intervalo)

        modulacion = (
            .75 + .25 *
            np.sin(2 * np.pi * (.08 + i * .03) * t)
        )

        resultado += (
            np.sin(2 * np.pi * f * t)
            + .12 * np.sin(2 * np.pi * f * 2 * t)
        ) * modulacion / 4

    return resultado * intensidad


def agregar(destino, sonido, posicion):

    inicio = max(0, int(posicion * SR))

    if inicio >= len(destino):
        return

    cantidad = min(
        len(sonido),
        len(destino) - inicio
    )

    destino[inicio:inicio + cantidad] += (
        sonido[:cantidad]
    )


def transicion(segundos=.45):

    t = tiempo(segundos)

    rng = np.random.default_rng(100)

    ruido = rng.normal(
        0, 1, len(t)
    ).astype(np.float32)

    filtro = np.convolve(
        ruido,
        np.ones(32) / 32,
        mode="same"
    )

    curva = np.sin(
        np.pi * t / segundos
    ) ** 2

    tono = np.sin(
        2 * np.pi * (
            120 * t + 400 * t ** 2
        )
    )

    return (
        filtro * .35 + tono * .15
    ) * curva


def impacto():

    t = tiempo(.28)

    fase = 2 * np.pi * (
        45 * t +
        45 * .035 *
        (1 - np.exp(-t / .035))
    )

    return (
        np.sin(fase)
        * envolvente(t, .005, .07)
    ).astype(np.float32)


def fundido(audio, segundos=.3):

    n = min(
        int(segundos * SR),
        len(audio) // 2
    )

    if n > 0:

        audio[:n] *= np.linspace(
            0, 1, n
        )

        audio[-n:] *= np.linspace(
            1, 0, n
        )

    return audio


def crear_escena(segundos, familia):

    bpm, nota, intensidad = PERFILES.get(
        familia,
        PERFILES["documentary"]
    )

    audio = ambiente(
        segundos,
        nota,
        intensidad * .018
    )

    intervalo = 60 / bpm

    if familia != "documentary":

        for i, posicion in enumerate(
            np.arange(0, segundos, intervalo)
        ):

            golpe = pulso(
                .3,
                nota if i % 4 == 0
                else nota + 12
            )

            agregar(
                audio,
                golpe * .018 * intensidad,
                posicion
            )

    return fundido(audio)


def crear_pista(produccion, sensible):

    duracion = (
        produccion["durationInFrames"] + 120
    ) / produccion["fps"]

    pista = np.zeros(
        int(duracion * SR),
        dtype=np.float32
    )

    registro = []

    for escena in produccion["scenes"]:

        inicio = escena["start"] / FPS
        segundos = escena["duration"] / FPS

        familia = escena["family"]

        if not sensible:

            sonido = crear_escena(
                segundos,
                familia
            )

            agregar(
                pista,
                sonido,
                inicio
            )

            if inicio > 0:

                agregar(
                    pista,
                    transicion() * .035,
                    max(0, inicio - .2)
                )

            if familia in (
                "digital",
                "kinetic",
                "broadcast"
            ):

                agregar(
                    pista,
                    impacto() * .025,
                    inicio
                )

        registro.append({
            "escena": escena["id"],
            "familia": familia,
            "inicio": inicio,
            "duracion": segundos,
            "musica": not sensible,
            "efectos": not sensible
        })

    if not sensible:

        cierre = (
            produccion["durationInFrames"] / FPS
        )

        agregar(
            pista,
            fundido(
                ambiente(3.5, 48, .025)
            ),
            cierre
        )

    pico = float(np.max(np.abs(pista)))

    if pico > .08:
        pista *= .08 / pico

    retraso = int(.012 * SR)

    derecha = np.zeros_like(pista)

    derecha[retraso:] = pista[:-retraso]

    estereo = np.column_stack([
        pista,
        pista * .8 + derecha * .2
    ])

    return estereo, registro


def main():

    parser = argparse.ArgumentParser()

    parser.add_argument(
        "--produccion",
        required=True
    )

    parser.add_argument(
        "--direccion",
        required=True
    )

    args = parser.parse_args()

    archivo = Path(args.produccion)

    produccion = json.loads(
        archivo.read_text(encoding="utf-8")
    )

    direccion = json.loads(
        Path(args.direccion).read_text(
            encoding="utf-8"
        )
    )

    sensible = bool(
        direccion.get(
            "contenido_sensible",
            False
        )
    )

    carpeta = archivo.parent / "media"

    carpeta.mkdir(
        parents=True,
        exist_ok=True
    )

    audio, registro = crear_pista(
        produccion,
        sensible
    )

    destino = carpeta / "diseno_sonoro.wav"

    sf.write(
        destino,
        audio,
        SR,
        subtype="PCM_16"
    )

    produccion["soundtrack"] = (
        None if sensible
        else "media/diseno_sonoro.wav"
    )

    produccion["soundtrackVolume"] = 1.0

    archivo.write_text(
        json.dumps(
            produccion,
            ensure_ascii=False,
            indent=2
        ),
        encoding="utf-8"
    )

    informe = {
        "sistema": "NOVA STUDIO 100",
        "motor": "Sintesis sonora procedural",
        "origen": "Audio generado por codigo",
        "musica_externa": False,
        "contenido_sensible": sensible,
        "frecuencia": SR,
        "canales": 2,
        "escenas": registro,
        "publicacion_autorizada": False
    }

    (archivo.parent / "sonido.json").write_text(
        json.dumps(
            informe,
            ensure_ascii=False,
            indent=2
        ),
        encoding="utf-8"
    )

    print("DISENO SONORO COMPLETADO")
    print("Contenido sensible:", sensible)
    print("PUBLICACION NO AUTORIZADA")


if __name__ == "__main__":
    main()
