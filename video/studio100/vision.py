
import argparse
import json
import subprocess
import tempfile
from pathlib import Path

import torch
from PIL import Image
from transformers import CLIPModel, CLIPProcessor

MODELO = "openai/clip-vit-base-patch32"

NEGATIVOS = [
    "a photograph unrelated to the requested news story",
    "a photograph of outer space or another planet",
    "an unrelated stock photograph",
    "a generic decorative background",
    "a blank image"
]


class VisionEditorial:

    def __init__(self):
        self.device = (
            "cuda"
            if torch.cuda.is_available()
            else "cpu"
        )

        print("Cargando modelo de vision:", MODELO)

        self.modelo = CLIPModel.from_pretrained(
            MODELO
        ).to(self.device)

        self.modelo.eval()

        self.procesador = (
            CLIPProcessor.from_pretrained(MODELO)
        )

    def evaluar_imagen(self, imagen, consulta):

        etiquetas = [
            f"A documentary photograph of {consulta}",
            *NEGATIVOS
        ]

        entradas = self.procesador(
            text=etiquetas,
            images=imagen.convert("RGB"),
            return_tensors="pt",
            padding=True
        )

        entradas = {
            k: v.to(self.device)
            for k, v in entradas.items()
        }

        with torch.inference_mode():
            salida = self.modelo(**entradas)

            probabilidades = (
                salida.logits_per_image
                .softmax(dim=1)[0]
                .cpu()
                .tolist()
            )

        mejor_negativo = max(
            probabilidades[1:]
        )

        puntuacion = probabilidades[0]

        return {
            "puntuacion": round(puntuacion, 4),
            "mejor_negativo": round(
                mejor_negativo, 4
            ),
            "coincidencia": (
                puntuacion >= 0.55
                and puntuacion > mejor_negativo
            ),
            "clasificaciones": [
                {
                    "descripcion": etiqueta,
                    "puntuacion": round(valor, 4)
                }
                for etiqueta, valor in zip(
                    etiquetas,
                    probabilidades
                )
            ]
        }

    def evaluar_video(self, archivo, consulta):

        resultados = []

        duracion = subprocess.check_output([
            "ffprobe",
            "-v", "error",
            "-show_entries", "format=duration",
            "-of", "default=noprint_wrappers=1:nokey=1",
            str(archivo)
        ], text=True)

        duracion = float(duracion.strip())

        if duracion <= 0:
            raise ValueError("Video sin duracion valida")

        with tempfile.TemporaryDirectory() as temporal:

            for i, fraccion in enumerate(
                [0.15, 0.35, 0.55, 0.75, 0.90]
            ):

                fotograma = (
                    Path(temporal) / f"frame_{i}.jpg"
                )

                subprocess.run([
                    "ffmpeg",
                    "-v", "error",
                    "-y",
                    "-ss", str(duracion * fraccion),
                    "-i", str(archivo),
                    "-frames:v", "1",
                    "-vf", "scale=640:-2",
                    str(fotograma)
                ], check=True)

                with Image.open(fotograma) as imagen:
                    resultado = self.evaluar_imagen(
                        imagen,
                        consulta
                    )

                resultados.append(resultado)

        coincidencias = sum(
            r["coincidencia"]
            for r in resultados
        )

        return {
            "puntuacion": round(
                sum(
                    r["puntuacion"]
                    for r in resultados
                ) / len(resultados),
                4
            ),
            "coincidencia": coincidencias >= 4,
            "fotogramas_evaluados": len(resultados),
            "fotogramas_coincidentes": coincidencias,
            "detalle": resultados
        }

    def evaluar(self, archivo, tipo, consulta):

        if tipo == "video":
            return self.evaluar_video(
                archivo,
                consulta
            )

        with Image.open(archivo) as imagen:
            return self.evaluar_imagen(
                imagen,
                consulta
            )


def main():

    parser = argparse.ArgumentParser()

    parser.add_argument(
        "--recursos",
        required=True
    )

    parser.add_argument(
        "--salida",
        default="vision.json"
    )

    args = parser.parse_args()

    archivo = Path(args.recursos)

    datos = json.loads(
        archivo.read_text(encoding="utf-8")
    )

    motor = VisionEditorial()

    informe = {
        "sistema": "NOVA STUDIO 100",
        "modelo": MODELO,
        "version": "1.0",
        "escenas": [],
        "revision_humana_obligatoria": True,
        "publicacion_autorizada": False
    }

    for escena in datos["escenas"]:

        consulta = escena["consulta"]

        resultado = {
            "escena": escena["escena"],
            "consulta": consulta,
            "recursos": [],
            "recomendado": None,
            "alternativa": "grafismo_editorial"
        }

        for recurso in escena["candidatos"]:

            ruta = archivo.parent / recurso["archivo"]

            candidato = dict(recurso)

            try:

                evaluacion = motor.evaluar(
                    ruta,
                    recurso["tipo"],
                    consulta
                )

                candidato["vision"] = evaluacion

                candidato["estado"] = (
                    "candidato_recomendado"
                    if evaluacion["coincidencia"]
                    else "descartado_por_vision"
                )

            except Exception as error:

                candidato["estado"] = (
                    "error_de_validacion"
                )

                candidato["error"] = str(error)

            candidato["aprobado"] = False

            resultado["recursos"].append(candidato)

        validos = [
            r for r in resultado["recursos"]
            if r["estado"] == "candidato_recomendado"
        ]

        validos.sort(
            key=lambda r: r["vision"]["puntuacion"],
            reverse=True
        )

        if validos:
            resultado["recomendado"] = validos[0]

        informe["escenas"].append(resultado)

        print(
            "Escena:", resultado["escena"],
            "| Candidatos recomendados:", len(validos),
            flush=True
        )

    salida = Path(args.salida)

    salida.parent.mkdir(
        parents=True,
        exist_ok=True
    )

    salida.write_text(
        json.dumps(
            informe,
            ensure_ascii=False,
            indent=2
        ),
        encoding="utf-8"
    )

    print("VALIDACION VISUAL COMPLETADA")
    print("Revision humana pendiente")
    print("Publicacion no autorizada")


if __name__ == "__main__":
    main()
