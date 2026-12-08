#!/usr/bin/env python3
"""Valida el video antes de enviarlo a aprobación: formato, códecs, duración, peso, volumen y huella."""
import hashlib
import json
import re
import subprocess
import sys
from pathlib import Path

carpeta = Path(sys.argv[1] if len(sys.argv) > 1 else "salida")
mp4 = carpeta / "video.mp4"
checks = []


def chk(nombre, ok, detalle, grave=True):
    checks.append({"prueba": nombre, "ok": bool(ok), "detalle": detalle, "grave": grave})


if not mp4.exists():
    print("No existe", mp4)
    sys.exit(1)

info = json.loads(subprocess.check_output(["ffprobe", "-v", "error", "-show_streams", "-show_format", "-of", "json", str(mp4)]))
v = next((s for s in info["streams"] if s["codec_type"] == "video"), {})
a = next((s for s in info["streams"] if s["codec_type"] == "audio"), {})
dur = float(info["format"].get("duration", 0))
peso = int(info["format"].get("size", 0)) / 1e6
fps = (lambda f: int(f[0]) / int(f[1]))(v.get("r_frame_rate", "0/1").split("/"))

chk("Resolución 1080x1920 (9:16)", (v.get("width"), v.get("height")) == (1080, 1920), f"{v.get('width')}x{v.get('height')}")
chk("Video H.264", v.get("codec_name") == "h264", v.get("codec_name"))
chk("Formato de píxel yuv420p", v.get("pix_fmt") == "yuv420p", v.get("pix_fmt"))
chk("Cuadros por segundo 24 a 60", 24 <= fps <= 60, f"{fps:.1f}")
chk("Audio AAC", a.get("codec_name") == "aac", a.get("codec_name"))
chk("Duración hasta 180 s (límite de Shorts)", 5 <= dur <= 180, f"{dur:.1f} s")
chk("Duración hasta 90 s (ideal para Reels)", dur <= 90, f"{dur:.1f} s", grave=False)
chk("Peso hasta 100 MB", peso <= 100, f"{peso:.1f} MB")

r = subprocess.run(["ffmpeg", "-nostats", "-i", str(mp4), "-af", "ebur128=peak=true", "-f", "null", "-"], capture_output=True, text=True)
m = re.findall(r"I:\s+(-?\d+\.\d+)\s+LUFS", r.stderr)
tp = re.findall(r"Peak:\s+(-?\d+\.\d+)\s+dBFS", r.stderr)
lufs = float(m[-1]) if m else None
chk("Volumen entre -20 y -12 LUFS", lufs is not None and -20 <= lufs <= -12, f"{lufs} LUFS", grave=False)
chk("Sin saturación (pico bajo 0 dBFS)", (not tp) or float(tp[-1]) < 0, f"{tp[-1] if tp else '?'} dBFS")

meta_p = carpeta / "metadata.json"
if meta_p.exists():
    meta = json.loads(meta_p.read_text(encoding="utf-8"))
    sha = hashlib.sha256(mp4.read_bytes()).hexdigest()
    chk("Huella del archivo coincide con los metadatos", meta.get("sha256") == sha, sha[:12])
    chk("Tiene fuentes citadas", bool(meta.get("fuentes")), ", ".join(meta.get("fuentes", [])) or "ninguna")
if meta_p.exists():
    imgs = meta.get("imagenes", [])
    if imgs:
        ok_cred = all((i.get("credito") and i.get("etiqueta")) for i in imgs)
        chk("Cada imagen tiene crédito y rótulo", ok_cred, f"{len(imgs)} imagen(es)")
        terceros = [i for i in imgs if i.get("tipo") != "propia"]
        chk("Imágenes de terceros con autor y licencia", all(i.get("autor") and i.get("licencia") for i in terceros), f"{len(terceros)} de terceros")
        chk("Créditos incluidos en la descripción", all(i["credito"].split(" · ")[0] in meta.get("descripcion", "") for i in imgs), "descripción")
    vi = meta.get("voz_info") or {}
    if vi.get("respaldo"):
        chk("Voz principal disponible", False, "se usó el respaldo Kokoro: " + str(vi.get("motivo_respaldo")), grave=False)
    if vi.get("motor") == "elevenlabs":
        chk("Voz con licencia comercial", bool(vi.get("licencia_comercial")), "ElevenLabs plan " + str(vi.get("plan")) + (" (NO monetizar)" if not vi.get("licencia_comercial") else ""), grave=False)
        if vi.get("atribucion_requerida"):
            chk("Atribución obligatoria en el título", vi["atribucion_requerida"] in meta.get("titulo_publicacion", ""), meta.get("titulo_publicacion", ""), grave=False)
    chk("Existe el manifiesto de trazabilidad", (carpeta / "manifiesto.json").exists(), "manifiesto.json")
chk("Existe la portada", (carpeta / "portada.jpg").exists(), "portada.jpg")
chk("Existen los subtítulos", (carpeta / "subtitulos.srt").exists(), "subtitulos.srt", grave=False)

ok = all(c["ok"] for c in checks if c["grave"])
res = {"aprobado_tecnicamente": ok, "duracion_s": round(dur, 1), "peso_mb": round(peso, 1), "lufs": lufs, "pruebas": checks}
(carpeta / "validacion.json").write_text(json.dumps(res, ensure_ascii=False, indent=1), encoding="utf-8")
for c in checks:
    print(("OK   " if c["ok"] else ("FALLA" if c["grave"] else "AVISO")), c["prueba"], "->", c["detalle"])
print("RESULTADO:", "apto para revisión editorial" if ok else "NO apto: corregir antes de revisar")
sys.exit(0 if ok else 1)
