
import argparse
import json
import shutil
import subprocess
from pathlib import Path

FPS = 30

TRATAMIENTOS = {
    "cinema": {
        "layout": "immersive",
        "camera": "dolly",
        "transition": "dissolve",
        "typography": "serif",
        "palette": ["#101820", "#F4E8D4", "#D5A66D"]
    },
    "kinetic": {
        "layout": "typographic",
        "camera": "static",
        "transition": "type_mask",
        "typography": "heavy",
        "palette": ["#141414", "#FFFFFF", "#FF6347"]
    },
    "3d": {
        "layout": "spatial",
        "camera": "orbit",
        "transition": "depth",
        "typography": "geometric",
        "palette": ["#10152D", "#FFFFFF", "#8FADFF"]
    },
    "collage": {
        "layout": "layered",
        "camera": "parallax",
        "transition": "paper",
        "typography": "mixed",
        "palette": ["#EAE4D7", "#222222", "#E75D3C"]
    },
    "data": {
        "layout": "information",
        "camera": "static",
        "transition": "grid",
        "typography": "monospace",
        "palette": ["#0C1F2C", "#FFFFFF", "#54E2D1"]
    },
    "illustration": {
        "layout": "panels",
        "camera": "pan",
        "transition": "ink",
        "typography": "display",
        "palette": ["#F4EBD8", "#1A1A1A", "#E4A12D"]
    },
    "broadcast": {
        "layout": "newsroom",
        "camera": "push",
        "transition": "wipe",
        "typography": "sans",
        "palette": ["#101A2D", "#FFFFFF", "#438AFF"]
    },
    "documentary": {
        "layout": "archive",
        "camera": "slow_pan",
        "transition": "fade",
        "typography": "serif",
        "palette": ["#E8E1D4", "#252525", "#8D6247"]
    },
    "digital": {
        "layout": "dynamic",
        "camera": "snap_zoom",
        "transition": "slide",
        "typography": "condensed",
        "palette": ["#161616", "#FFFFFF", "#FF9F32"]
    },
    "experimental": {
        "layout": "abstract",
        "camera": "rotation",
        "transition": "optical",
        "typography": "geometric",
        "palette": ["#16132D", "#FFFFFF", "#BD83FF"]
    }
}


def leer_json(ruta):
    return json.loads(
        Path(ruta).read_text(encoding="utf-8")
    )


def guardar_json(ruta, datos):
    ruta = Path(ruta)
    ruta.parent.mkdir(parents=True, exist_ok=True)

    ruta.write_text(
        json.dumps(
            datos,
            ensure_ascii=False,
            indent=2
        ),
        encoding="utf-8"
    )


def duracion_audio(archivo):
    resultado = subprocess.check_output([
        "ffprobe",
        "-v", "error",
        "-show_entries", "format=duration",
        "-of", "default=noprint_wrappers=1:nokey=1",
        str(archivo)
    ], text=True)

    return float(resultado.strip())


def preparar_video(origen, destino):
    subprocess.run([
        "ffmpeg",
        "-v", "error",
        "-y",
        "-i", str(origen),
        "-t", "30",
        "-vf",
        "scale=1920:1920:"
        "force_original_aspect_ratio=decrease,"
        "scale=trunc(iw/2)*2:trunc(ih/2)*2",
        "-r", "30",
        "-an",
        "-c:v", "libx264",
        "-preset", "fast",
        "-crf", "20",
        "-pix_fmt", "yuv420p",
        "-movflags", "+faststart",
        str(destino)
    ], check=True)


def preparar(
    direccion,
    vision,
    recursos,
    public,
    audios=None
):

    public.mkdir(
        parents=True,
        exist_ok=True
    )

    carpeta_media = public / "media"

    carpeta_media.mkdir(
        parents=True,
        exist_ok=True
    )

    evaluaciones = {
        e["escena"]: e
        for e in vision["escenas"]
    }

    escenas = []
    creditos = []
    inicio = 0

    for escena in direccion["escenas"]:

        numero = escena["numero"]
        familia = escena["familia"]

        tratamiento = TRATAMIENTOS.get(
            familia,
            TRATAMIENTOS["documentary"]
        ).copy()

        evaluacion = evaluaciones.get(
            numero, {}
        )

        recurso = evaluacion.get(
            "recomendado"
        )

        media = None
        tipo = "graphics"
        credito = ""

        if recurso:

            origen = (
                recursos / recurso["archivo"]
            )

            if origen.is_file():

                if recurso["tipo"] == "video":

                    destino = (
                        carpeta_media /
                        f"escena_{numero:02d}.mp4"
                    )

                    preparar_video(
                        origen,
                        destino
                    )

                    tipo = "video"

                else:

                    destino = (
                        carpeta_media /
                        f"escena_{numero:02d}.jpg"
                    )

                    shutil.copy2(
                        origen,
                        destino
                    )

                    tipo = "photo"

                media = (
                    f"media/{destino.name}"
                )

                credito = " / ".join(
                    valor for valor in [
                        recurso.get("autor", ""),
                        recurso.get("licencia", "")
                    ]
                    if valor
                )

                creditos.append({
                    "escena": numero,
                    "titulo": recurso["titulo"],
                    "autor": recurso.get("autor"),
                    "licencia": recurso.get("licencia"),
                    "licencia_url": recurso.get(
                        "licencia_url"
                    ),
                    "fuente": recurso.get("fuente"),
                    "archivo": media,
                    "modificaciones": (
                        "Encuadre, escala, animacion "
                        "y conversion de formato"
                    ),
                    "revision_editorial": "pendiente"
                })

        narracion = escena["narracion"]

        # Duracion provisional si no hay voz.
        segundos = max(
            4,
            len(narracion.split()) / 2.4 + 0.5
        )

        audio = None

        if audios:

            voz = (
                audios /
                f"escena_{numero:02d}.wav"
            )

            if voz.is_file():

                destino_audio = (
                    carpeta_media /
                    f"voz_{numero:02d}.wav"
                )

                shutil.copy2(
                    voz,
                    destino_audio
                )

                audio = (
                    f"media/{destino_audio.name}"
                )

                segundos = (
                    duracion_audio(voz) + 0.4
                )

        cuadros = max(
            FPS,
            round(segundos * FPS)
        )

        escenas.append({
            "id": numero,
            "start": inicio,
            "duration": cuadros,
            "family": familia,
            "style": escena["estilo"],
            "title": (
                escena["titular"]
                or direccion["titulo"]
            ),
            "narration": narracion,
            "visualDirection": escena[
                "direccion_visual"
            ],
            "media": media,
            "mediaType": tipo,
            "audio": audio,
            "credit": credito,
            "treatment": tratamiento,
            "editorialReview": "pending"
        })

        inicio += cuadros

    produccion = {
        "title": direccion["titulo"],
        "fps": FPS,
        "width": 1080,
        "height": 1920,
        "durationInFrames": inicio,
        "scenes": escenas,
        "credits": creditos,
        "sources": direccion.get("fuentes", []),
        "publicationAuthorized": False
    }

    return produccion


def main():

    parser = argparse.ArgumentParser()

    parser.add_argument(
        "--direccion",
        required=True
    )

    parser.add_argument(
        "--vision",
        required=True
    )

    parser.add_argument(
        "--recursos",
        required=True
    )

    parser.add_argument(
        "--public",
        default="video/studio100/public"
    )

    parser.add_argument(
        "--audios"
    )

    args = parser.parse_args()

    direccion = leer_json(args.direccion)
    vision = leer_json(args.vision)

    public = Path(args.public)

    produccion = preparar(
        direccion,
        vision,
        Path(args.recursos),
        public,
        Path(args.audios)
        if args.audios else None
    )

    guardar_json(
        public / "produccion.json",
        produccion
    )

    guardar_json(
        public / "creditos.json",
        produccion["credits"]
    )

    print("NOVA STUDIO 100")
    print("Composicion preparada")
    print("Escenas:", len(produccion["scenes"]))

    print(
        "Duracion:",
        round(
            produccion["durationInFrames"] / FPS,
            2
        ),
        "segundos"
    )

    for escena in produccion["scenes"]:

        print(
            "Escena", escena["id"],
            "|", escena["family"],
            "|", escena["style"],
            "|", escena["mediaType"]
        )

    print("PUBLICACION NO AUTORIZADA")


if __name__ == "__main__":
    main()
