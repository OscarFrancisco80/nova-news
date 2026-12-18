#!/usr/bin/env python3
"""Nova Studio: crear una versión audiovisual nueva sin tocar el borrador original.

El módulo no publica, no accede a GitHub ni necesita ninguna API. Normaliza la
locución por defecto. Una pista musical es opcional y requiere licencia explícita.
Conserva los seis archivos del contrato y ejecuta el validador existente de Nova.
"""

import argparse
import hashlib
import json
import math
import shutil
import subprocess
import sys
import tempfile
from datetime import datetime, timezone
from pathlib import Path

FILES = ("video.mp4", "portada.jpg", "subtitulos.srt", "metadata.json",
         "manifiesto.json", "validacion.json")
TARGET_LUFS = -16


def sha256(path):
    h = hashlib.sha256()
    with path.open("rb") as f:
        for b in iter(lambda: f.read(1024 * 1024), b""):
            h.update(b)
    return h.hexdigest()


def run(args):
    p = subprocess.run([str(x) for x in args], capture_output=True, text=True)
    if p.returncode:
        raise RuntimeError((p.stderr or p.stdout)[-2500:] or "Error técnico")
    return p.stdout


def read_json(path):
    data = json.loads(path.read_text(encoding="utf-8"))
    if not isinstance(data, dict):
        raise ValueError(f"{path.name}: debe contener un objeto JSON")
    return data


def write_json(path, data):
    path.write_text(json.dumps(data, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")


def probe(path):
    return json.loads(run(["ffprobe", "-v", "error", "-show_streams", "-show_format", "-of", "json", path]))


def video_info(path):
    data = probe(path)
    videos = [s for s in data["streams"] if s["codec_type"] == "video"]
    audios = [s for s in data["streams"] if s["codec_type"] == "audio"]
    dur = float(data["format"]["duration"])
    if (len(videos) != 1 or len(audios) != 1 or videos[0].get("codec_name") != "h264"
            or (videos[0].get("width"), videos[0].get("height")) != (1080, 1920)
            or not math.isfinite(dur) or not 5 <= dur <= 180):
        raise ValueError("Se requiere un video vertical H.264 1080x1920, una pista de audio y 5–180 s")
    return dur, audios[0].get("codec_name")


def video_hash(path):
    return run(["ffmpeg", "-nostdin", "-v", "error", "-i", path, "-map", "0:v:0",
                "-c", "copy", "-f", "hash", "-hash", "sha256", "-"]).strip()


def license_music(music, license_path, meta):
    if (music is None) != (license_path is None):
        raise ValueError("Para usar música debes indicar tanto --musica como --licencia")
    if music is None:
        return None
    if meta.get("tema") == "seg":
        raise ValueError("No se mezcla música automáticamente en seguridad o emergencias")
    license_data = read_json(license_path)
    required = ("titulo", "autor", "licencia", "procedencia")
    if (not all(isinstance(license_data.get(k), str) and license_data[k].strip() for k in required)
            or license_data.get("uso_comercial_youtube_web_confirmado") is not True):
        raise ValueError("Falta confirmar licencia para YouTube, web y uso comercial")
    if not any(s["codec_type"] == "audio" for s in probe(music)["streams"]):
        raise ValueError("La música no contiene audio")
    return {**{k: license_data[k] for k in required}, "sha256": sha256(music)}


def render_audio(original, out, dur, music=None):
    inputs = ["ffmpeg", "-nostdin", "-hide_banner", "-loglevel", "error", "-i", original]
    normal = f"loudnorm=I={TARGET_LUFS}:TP=-1.5:LRA=11,apad"
    if music is not None:
        inputs += ["-stream_loop", "-1", "-i", music]
        fad = max(0, dur - 0.65)
        filt = ("[0:a:0]aformat=sample_rates=48000:channel_layouts=stereo,asplit=2[voz][clave];"
                f"[1:a:0]aformat=sample_rates=48000:channel_layouts=stereo,atrim=0:{dur:.4f},"
                f"asetpts=PTS-STARTPTS,volume=0.12,afade=t=in:st=0:d=0.35,"
                f"afade=t=out:st={fad:.4f}:d=0.65[fondo];"
                "[fondo][clave]sidechaincompress=threshold=0.035:ratio=8:attack=15:release=220[duck];"
                f"[voz][duck]amix=inputs=2:duration=first:normalize=0,{normal}[mix]")
    else:
        filt = f"[0:a:0]aformat=sample_rates=48000:channel_layouts=stereo,{normal}[mix]"
    run(inputs + ["-filter_complex", filt, "-map", "0:v:0", "-map", "[mix]", "-c:v", "copy",
                  "-c:a", "aac", "-b:a", "160k", "-ar", "48000", "-t", f"{dur:.4f}",
                  "-movflags", "+faststart", out])


def process(source, destination, music=None, license_path=None):
    source, destination = source.resolve(), destination.resolve()
    if (not source.is_dir() or not destination.parent.is_dir() or destination.exists()
            or destination == source or destination.is_relative_to(source)):
        raise ValueError("Usa una carpeta de salida nueva y separada de la entrada")
    missing = [name for name in FILES if not (source / name).is_file()]
    if missing:
        raise ValueError("Faltan archivos de producción: " + ", ".join(missing))
    original = source / "video.mp4"
    original_sha = sha256(original)
    meta = read_json(source / "metadata.json")
    manifest = read_json(source / "manifiesto.json")
    if (meta.get("sha256") != original_sha or manifest.get("archivo", {}).get("sha256") != original_sha):
        raise ValueError("La huella del MP4 original no coincide con sus metadatos y manifiesto")
    revision = manifest.get("revision") or {}
    if (revision.get("aprobado_por") or revision.get("sha256_aprobado")
            or str(revision.get("estado", "")).strip().lower() in {"aprobado", "publicado"}):
        raise ValueError("No se debe reprocesar una versión ya aprobada o publicada")
    if isinstance(meta.get("sonido_nova_studio"), dict):
        raise ValueError("La entrada ya fue procesada; usa el borrador original para no mezclar dos veces")
    music_info = license_music(music, license_path, meta)
    dur, _ = video_info(original)
    original_picture = video_hash(original)
    validator = Path(__file__).with_name("validate.py")
    if not validator.is_file():
        raise ValueError("Falta el validador oficial validate.py junto al módulo")

    with tempfile.TemporaryDirectory(prefix="nova-studio-", dir=destination.parent) as temp:
        stage = Path(temp) / "version"
        stage.mkdir()
        rendered = stage / "video.mp4"
        render_audio(original, rendered, dur, music)
        newdur, audio_codec = video_info(rendered)
        if audio_codec != "aac" or abs(newdur - dur) > 0.15 or video_hash(rendered) != original_picture:
            raise ValueError("La versión cambió la imagen, el formato o la duración original")
        run(["ffmpeg", "-nostdin", "-v", "error", "-i", rendered, "-f", "null", "-"])
        shutil.copy2(source / "portada.jpg", stage / "portada.jpg")
        shutil.copy2(source / "subtitulos.srt", stage / "subtitulos.srt")
        newsha = sha256(rendered)
        sound = {"version": 1, "modo": "voz_y_musica_autorizada" if music_info else "voz_normalizada",
                 "objetivo_lufs": TARGET_LUFS, "pico_objetivo_dbtp": -1.5,
                 "original_sha256": original_sha, "video_stream_sha256": original_picture,
                 "musica": music_info, "procesado_utc": datetime.now(timezone.utc).isoformat()}
        meta.update(sha256=newsha, duracion_s=round(newdur, 2), sonido_nova_studio=sound)
        if music_info:
            credit = f"Música: {music_info['titulo']} — {music_info['autor']} ({music_info['licencia']}). {music_info['procedencia']}"
            meta["descripcion"] = (meta.get("descripcion") or "") + "\n\n" + credit
        manifest.setdefault("archivo", {}).update(nombre="video.mp4", sha256=newsha, duracion_s=round(newdur, 2))
        manifest.setdefault("recursos", {})["musica"] = music_info
        manifest["sonido_nova_studio"] = sound
        manifest["revision"] = {"estado": "pendiente de revisión humana", "aprobado_por": None, "sha256_aprobado": None}
        write_json(stage / "metadata.json", meta)
        write_json(stage / "manifiesto.json", manifest)
        print(run([sys.executable, validator, stage]).strip())
        validation = read_json(stage / "validacion.json")
        lufs = validation.get("lufs")
        if (validation.get("aprobado_tecnicamente") is not True
                or not isinstance(lufs, (float, int)) or not -20 <= lufs <= -12):
            raise ValueError("Validación o nivel de audio fuera del rango: no se entregará la versión")
        if sha256(original) != original_sha or not all((stage / name).is_file() for name in FILES):
            raise ValueError("El original cambió o falta algún archivo de salida")
        if destination.exists():
            raise FileExistsError("La carpeta de salida ya existe")
        stage.rename(destination)
    print(f"Versión técnica comprobada ({lufs} LUFS): {destination.name}. Pendiente de revisión humana.")
    return destination


def main():
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("entrada", type=Path)
    ap.add_argument("salida", type=Path)
    ap.add_argument("--musica", type=Path)
    ap.add_argument("--licencia", type=Path)
    args = ap.parse_args()
    try:
        process(args.entrada, args.salida, args.musica, args.licencia)
    except (OSError, ValueError, RuntimeError, KeyError, TypeError) as e:
        print(f"NOVA STUDIO BLOQUEADO: {e}", file=sys.stderr)
        return 1
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
