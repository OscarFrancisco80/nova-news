#!/usr/bin/env python3
"""Pruebas locales de Nova Studio. Solo tonos y una imagen de prueba sintéticos."""

import json
import subprocess
import sys
import tempfile
from pathlib import Path

from PIL import Image

from nova_studio_post import process, read_json, sha256, write_json


HERE = Path(__file__).resolve().parent


def run(*args):
    subprocess.run([str(a) for a in args], check=True, capture_output=True)


def create_fixture(root):
    original = root / "original"
    original.mkdir()
    run("ffmpeg", "-nostdin", "-v", "error", "-f", "lavfi", "-i",
        "color=c=0x142b2c:s=1080x1920:r=24:d=8", "-f", "lavfi", "-i",
        "sine=frequency=440:sample_rate=48000:duration=8", "-af", "volume=0.35",
        "-map", "0:v", "-map", "1:a", "-c:v", "libx264", "-preset", "ultrafast",
        "-threads", "2", "-pix_fmt", "yuv420p", "-c:a", "aac", "-b:a", "128k",
        "-t", "8", original / "video.mp4")
    digest = sha256(original / "video.mp4")
    Image.new("RGB", (1080, 1920), "#142b2c").save(original / "portada.jpg")
    (original / "subtitulos.srt").write_text(
        "1\n00:00:00,000 --> 00:00:08,000\nPRUEBA TÉCNICA SINTÉTICA; NO NOTICIA.\n", encoding="utf-8")
    write_json(original / "metadata.json", {"titulo": "PRUEBA INTERNA SINTÉTICA", "tema": "gen",
        "descripcion": "Solo prueba de formato, no noticia.", "sha256": digest, "duracion_s": 8,
        "fuentes": ["PRUEBA INTERNA SINTÉTICA"], "imagenes": []})
    write_json(original / "manifiesto.json", {"archivo": {"nombre": "video.mp4", "sha256": digest,
        "duracion_s": 8}, "recursos": {"musica": None}, "revision": {
        "estado": "pendiente de revisión humana", "aprobado_por": None, "sha256_aprobado": None}})
    run(sys.executable, HERE / "validate.py", original)
    return original, digest


def must_fail(fn, description):
    try:
        fn()
    except (ValueError, RuntimeError, OSError):
        print("BLOQUEO CORRECTO:", description)
    else:
        raise AssertionError("Debió bloquearse: " + description)


def test():
    with tempfile.TemporaryDirectory(prefix="nova-test-") as td:
        root = Path(td)
        original, digest = create_fixture(root)
        normalized = process(original, root / "normalizada")
        music = root / "tono_sintetico.wav"
        run("ffmpeg", "-nostdin", "-v", "error", "-f", "lavfi", "-i",
            "sine=frequency=220:sample_rate=48000:duration=3", "-c:a", "pcm_s16le", music)
        license_path = root / "licencia_prueba.json"
        write_json(license_path, {"titulo": "Tono sintético", "autor": "Nova Studio — tono matemático",
             "licencia": "Tono de prueba original, sin composición ni grabación de terceros",
             "procedencia": "Fixture interno generado localmente con FFmpeg",
             "uso_comercial_youtube_web_confirmado": True})
        mixed = process(original, root / "mezcla", music, license_path)
        for version in (normalized, mixed):
            report = read_json(version / "validacion.json")
            m = read_json(version / "metadata.json")
            assert report["aprobado_tecnicamente"] is True
            assert -20 <= report["lufs"] <= -12
            assert sha256(version / "video.mp4") == m["sha256"]
            assert len(list(version.iterdir())) == 6
            print(version.name, report["lufs"], "LUFS", len(report["pruebas"]), "pruebas")
        must_fail(lambda: process(original, root / "sin_licencia", music), "música sin licencia")
        must_fail(lambda: process(normalized, root / "doble"), "doble procesamiento")
        must_fail(lambda: process(original, normalized), "sobrescritura de una versión")
        assert sha256(original / "video.mp4") == digest
        assert not (root / "sin_licencia").exists() and not (root / "doble").exists()
        print("PRUEBAS SUPERADAS. Original intacto; ninguna noticia, release ni publicación creada.")


if __name__ == "__main__":
    test()
