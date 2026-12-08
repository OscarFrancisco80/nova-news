#!/usr/bin/env python3
"""NOVA NEWS - Estudio de video (Fase 4).

Entrada: guion en el formato que copia el panel (TÍTULO, PORTADA, GANCHOS, ESCENA n, VOZ, PANTALLA, FUENTES, TEMA...).
Salida:  video.mp4 (1080x1920, H.264 + AAC), portada.jpg, metadata.json, subtitulos.srt

Todo es gratuito y local: voz Kokoro (ONNX), imágenes dibujadas con Pillow, codificación con FFmpeg.
Regla editorial: NO se dibujan gráficos con datos inventados. Solo tipografía, cifras tomadas del guion y
elementos abstractos. Si algún día se usa una imagen de archivo, debe rotularse como "imagen referencial".
"""
import argparse
import hashlib
import json
import math
import os
import re
import subprocess
import sys
import time
from datetime import datetime, timezone
from pathlib import Path

import numpy as np
from PIL import Image, ImageChops, ImageDraw, ImageEnhance, ImageFont, ImageOps

W, H, FPS = 1080, 1920, 30
HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
FONTS = HERE / "fonts"
MARGEN_X = 80
ANCHO_UTIL = 860            # deja libre el costado derecho, donde Reels/TikTok ponen sus botones
Y_MAX_SEGURA = 1530         # bajo esta línea las apps tapan el video con sus controles
PAUSA_ESCENA = 0.30
DURACION_CIERRE = 3.2
MARCA = "NOVA NEWS"

TEMAS = {
    "eco": ("financiero", "Economía"), "seg": ("urgente", "Seguridad y emergencias"),
    "pol": ("institucional", "Política"), "soc": ("institucional", "Salud y sociedad"),
    "mun": ("global", "Mundo"), "amb": ("global", "Ciencia y medioambiente"),
    "tec": ("digital", "Tecnología"), "dep": ("editorial", "Deportes"),
    "cul": ("editorial", "Cultura y espectáculos"), "gen": ("editorial", "Actualidad"),
}

# bg0/bg1: degradado vertical · acento · texto · panel (tarjeta de subtítulos) · texto del panel
ESTILOS = {
    "financiero":    dict(bg0=(6, 32, 28), bg1=(10, 64, 54), acento=(74, 222, 128), texto=(245, 250, 247), panel=(4, 24, 22), ptexto=(245, 250, 247), claro=False, serif=False),
    "urgente":       dict(bg0=(22, 8, 10), bg1=(66, 10, 18), acento=(255, 214, 10), texto=(255, 255, 255), panel=(10, 4, 6), ptexto=(255, 255, 255), claro=False, serif=False),
    "institucional": dict(bg0=(12, 22, 52), bg1=(26, 46, 100), acento=(240, 200, 90), texto=(246, 248, 255), panel=(8, 16, 40), ptexto=(246, 248, 255), claro=False, serif=False),
    "global":        dict(bg0=(6, 24, 48), bg1=(8, 74, 116), acento=(90, 210, 255), texto=(240, 249, 255), panel=(4, 18, 36), ptexto=(240, 249, 255), claro=False, serif=False),
    "digital":       dict(bg0=(22, 10, 48), bg1=(64, 22, 100), acento=(255, 120, 205), texto=(250, 244, 255), panel=(14, 6, 34), ptexto=(250, 244, 255), claro=False, serif=False),
    "editorial":     dict(bg0=(246, 242, 234), bg1=(228, 222, 208), acento=(31, 79, 216), texto=(22, 28, 36), panel=(255, 255, 255), ptexto=(22, 28, 36), claro=True, serif=True),
    "comic":         dict(bg0=(255, 222, 64), bg1=(255, 190, 0), acento=(226, 35, 60), texto=(20, 20, 30), panel=(255, 255, 255), ptexto=(20, 20, 30), claro=True, serif=False,
                          variantes=[dict(), dict(bg0=(80, 205, 255), bg1=(30, 160, 230), acento=(255, 60, 140)), dict(bg0=(255, 120, 190), bg1=(240, 70, 150), acento=(40, 90, 230))]),
    "manga":         dict(bg0=(252, 251, 247), bg1=(225, 224, 220), acento=(0, 0, 0), texto=(10, 10, 12), panel=(255, 255, 255), ptexto=(10, 10, 12), claro=True, serif=False),
    "cine":          dict(bg0=(8, 18, 26), bg1=(14, 38, 48), acento=(255, 186, 92), texto=(244, 240, 232), panel=(4, 10, 14), ptexto=(244, 240, 232), claro=False, serif=True,
                          variantes=[dict(), dict(acento=(120, 220, 230)), dict(bg0=(26, 10, 16), bg1=(54, 20, 30), acento=(255, 140, 110))]),
    "tres_d":        dict(bg0=(28, 12, 70), bg1=(88, 28, 140), acento=(255, 196, 0), texto=(255, 255, 255), panel=(255, 255, 255), ptexto=(38, 20, 78), claro=False, serif=False,
                          variantes=[dict(), dict(bg0=(8, 40, 70), bg1=(10, 100, 140), acento=(255, 110, 60)), dict(bg0=(10, 30, 90), bg1=(60, 60, 200), acento=(255, 90, 190))]),
}
ESTILOS_TODOS = set(ESTILOS) | {"tres_d"}


# ------------------------------------------------------------------ utilidades
def lerp(a, b, t):
    return a + (b - a) * t


def mezcla(c1, c2, t):
    t = max(0.0, min(1.0, t))
    return tuple(int(round(lerp(c1[i], c2[i], t))) for i in range(3))


def clamp01(x):
    return max(0.0, min(1.0, x))


def ease_out(t):
    t = clamp01(t)
    return 1 - (1 - t) ** 3


def fuente(nombre, tam):
    if nombre == "serif":
        f = ImageFont.truetype(str(FONTS / "Lora-Variable.ttf"), tam)
        try:
            f.set_variation_by_name("Bold")
        except Exception:
            pass
        return f
    arch = {"bold": "Inter-Bold.otf", "semi": "Inter-SemiBold.otf", "reg": "Inter-Regular.otf", "pop": "Poppins-Bold.ttf"}[nombre]
    return ImageFont.truetype(str(FONTS / arch), tam)


_CACHE_FUENTES = {}


def F(nombre, tam):
    k = (nombre, tam)
    if k not in _CACHE_FUENTES:
        _CACHE_FUENTES[k] = fuente(nombre, tam)
    return _CACHE_FUENTES[k]


def ancho(font, texto):
    return font.getlength(texto)


def ajustar_lineas(palabras, font, max_ancho, max_lineas=None):
    lineas, actual = [], []
    for p in palabras:
        prueba = " ".join(actual + [p])
        if actual and ancho(font, prueba) > max_ancho:
            lineas.append(actual)
            actual = [p]
        else:
            actual.append(p)
    if actual:
        lineas.append(actual)
    if max_lineas and len(lineas) > max_lineas:
        resto = sum(lineas[max_lineas - 1:], [])
        lineas = lineas[:max_lineas - 1] + [resto]
    return lineas


# ------------------------------------------------------------------ lectura del guion
ETIQUETAS = re.compile(
    r"(?<![A-Za-zÁÉÍÓÚÑáéíóúñ])(ESCENA\s*\d+(?:\s*\([^)]*\))?|(?:TÍTULO|TITULO|PORTADA|GANCHOS|VOZ|PANTALLA|VISUAL|IMAGEN|PENDIENTE|DESCRIPCIÓN|DESCRIPCION|HASHTAGS|FUENTES|TEMA|ESTILO)\s*:)"
)


def leer_guion(texto):
    texto = texto.replace("\r", "")
    marcas = list(ETIQUETAS.finditer(texto))
    g = {"titulo": "", "portada": "", "ganchos": "", "escenas": [], "pendiente": "", "descripcion": "", "hashtags": "", "fuentes": [], "tema": "gen", "estilo": ""}
    esc = None
    for i, m in enumerate(marcas):
        fin = marcas[i + 1].start() if i + 1 < len(marcas) else len(texto)
        et = m.group(1).upper().rstrip(":").strip()
        cont = re.sub(r"\s+", " ", texto[m.end():fin]).strip()
        if et.startswith("ESCENA"):
            num = int(re.search(r"\d+", et).group())
            tiempo = re.search(r"\(([^)]*)\)", et)
            esc = {"n": num, "tiempo": tiempo.group(1) if tiempo else "", "voz": "", "pantalla": "", "visual": "", "imagen": ""}
            g["escenas"].append(esc)
        elif et in ("VOZ", "PANTALLA", "VISUAL", "IMAGEN"):
            if esc is not None:
                esc[et.lower()] = cont
        else:
            esc = None
            clave = {"TÍTULO": "titulo", "TITULO": "titulo", "PORTADA": "portada", "GANCHOS": "ganchos", "PENDIENTE": "pendiente",
                     "DESCRIPCIÓN": "descripcion", "DESCRIPCION": "descripcion", "HASHTAGS": "hashtags", "FUENTES": "fuentes", "TEMA": "tema", "ESTILO": "estilo"}[et]
            if clave == "fuentes":
                g["fuentes"] = [x.strip() for x in re.split(r"[,;·]", cont) if x.strip()]
            elif clave == "tema":
                g["tema"] = cont.lower().split()[0] if cont else "gen"
            elif clave == "estilo":
                g["estilo"] = cont.lower().split()[0] if cont else ""
            else:
                g[clave] = cont
    g["escenas"] = [e for e in g["escenas"] if e["voz"]]
    return g


# ------------------------------------------------------------------ voz
def normalizar_para_voz(t):
    t = re.sub(r"https?://\S+", "", t)
    t = t.replace("&", " y ").replace("%", " por ciento").replace("EE.UU.", "Estados Unidos").replace("EEUU", "Estados Unidos")
    t = re.sub(r"(\d)\.(\d{3})(?!\d)", r"\1\2", t)          # 10.000 -> 10000
    t = re.sub(r"(\d)\.(\d{3})(?!\d)", r"\1\2", t)
    t = re.sub(r"(\d),(\d)", r"\1 coma \2", t)
    t = re.sub(r"[«»“”\"*_#]", "", t)
    return re.sub(r"\s+", " ", t).strip()


def dividir_oraciones(t):
    partes = re.split(r"(?<=[.!?…])\s+", t.strip())
    return [p for p in partes if p]


def sintetizar(g, salida, voz, velocidad, forzar):
    """Genera un WAV por escena (con caché) y devuelve [(wav, duracion_voz)]."""
    trabajo = salida / "trabajo"
    trabajo.mkdir(parents=True, exist_ok=True)
    kokoro = None
    resultados = []
    import soundfile as sf
    for e in g["escenas"]:
        wav = trabajo / f"escena_{e['n']:02d}.wav"
        clave = hashlib.sha1(f"{voz}|{velocidad}|{e['voz']}".encode()).hexdigest()[:12]
        marca = trabajo / f"escena_{e['n']:02d}.{clave}"
        if forzar or not (wav.exists() and marca.exists()):
            if kokoro is None:
                from kokoro_onnx import Kokoro
                modelos = Path(os.environ.get("NOVA_MODELOS", HERE / "modelos"))
                kokoro = Kokoro(str(modelos / "kokoro-v1.0.int8.onnx"), str(modelos / "voices-v1.0.bin"))
            trozos = []
            for oracion in dividir_oraciones(normalizar_para_voz(e["voz"])):
                muestras, sr = kokoro.create(oracion, voice=voz, speed=velocidad, lang="es")
                trozos.append(muestras)
                trozos.append(np.zeros(int(sr * 0.16), dtype=np.float32))
            audio = np.concatenate(trozos[:-1]) if trozos else np.zeros(2400, dtype=np.float32)
            sf.write(str(wav), audio, 24000)
            for viejo in trabajo.glob(f"escena_{e['n']:02d}.*"):
                if viejo.suffix != ".wav":
                    viejo.unlink()
            marca.write_text("ok")
        datos, sr = sf.read(str(wav))
        resultados.append((wav, len(datos) / sr))
    return resultados



def sintetizar_eleven(g, salida, cfg, forzar):
    """Misma estructura que `sintetizar`, pero con ElevenLabs. Cualquier fallo sube como ErrorEleven."""
    import soundfile as sf
    import voz_elevenlabs as VE
    trabajo = salida / "trabajo"
    trabajo.mkdir(parents=True, exist_ok=True)
    resultados = []
    for e in g["escenas"]:
        wav = trabajo / f"escena_{e['n']:02d}.wav"
        clave = hashlib.sha1(f"eleven|{cfg['modelo']}|{cfg['voz_id']}|{e['voz']}".encode()).hexdigest()[:12]
        marca = trabajo / f"escena_{e['n']:02d}.{clave}"
        if forzar or not (wav.exists() and marca.exists()):
            audio = VE.sintetizar(normalizar_para_voz(e["voz"]), cfg)
            sf.write(str(wav), audio, VE.SR)
            for viejo in trabajo.glob(f"escena_{e['n']:02d}.*"):
                if viejo.suffix != ".wav":
                    viejo.unlink()
            marca.write_text("ok")
        datos, sr = sf.read(str(wav))
        resultados.append((wav, len(datos) / sr))
    return resultados


def producir_voz(g, salida, a):
    """Devuelve (voces, info). Por defecto Kokoro. Con --motor-voz elevenlabs lo intenta y, si falla, vuelve a Kokoro."""
    info = {"motor": "kokoro", "voz": a.voz, "licencia_comercial": True, "atribucion_requerida": None, "respaldo": False, "motivo_respaldo": None}
    if a.motor_voz == "elevenlabs":
        try:
            import voz_elevenlabs as VE
            cfg = VE.preparar([normalizar_para_voz(e["voz"]) for e in g["escenas"]])
            voces = sintetizar_eleven(g, salida, cfg, a.rehacer_voz)
            info = {"motor": "elevenlabs", "voz": cfg["voz_id"], "modelo": cfg["modelo"], "plan": cfg["plan"],
                    "licencia_comercial": cfg["comercial"], "atribucion_requerida": None if cfg["comercial"] else "elevenlabs.io",
                    "creditos_estimados": cfg["creditos_estimados"], "respaldo": False, "motivo_respaldo": None}
            print(f"   voz: ElevenLabs ({cfg['modelo']}, plan {cfg['plan']}, ≈{cfg['creditos_estimados']} créditos)")
            return voces, info
        except Exception as exc:                    # clave, cuota, plan, licencia, red o servicio: el flujo continúa con Kokoro
            tipo = getattr(exc, "tipo", "inesperado")
            motivo = getattr(exc, "mensaje", None) or "Error inesperado al usar ElevenLabs."
            print(f"   ElevenLabs no disponible ({tipo}): {motivo}\n   → se continúa con la voz Kokoro")
            info["respaldo"], info["motivo_respaldo"] = True, f"{tipo}: {motivo}"
    return sintetizar(g, salida, a.voz, a.velocidad, a.rehacer_voz), info

# ------------------------------------------------------------------ línea de tiempo
def trocear_subtitulos(texto, inicio, dur, max_pal=6):
    """Cortes de unas 5 palabras, respetando puntuación; el tiempo se reparte por letras."""
    palabras = texto.split()
    trozos, actual = [], []
    for p in palabras:
        actual.append(p)
        fin_frase = re.search(r"[.!?…]$", p)
        pausa = re.search(r"[,;:]$", p)
        if len(actual) >= max_pal or fin_frase or (pausa and len(actual) >= min(3, max_pal)):
            trozos.append(actual)
            actual = []
    if actual:
        if trozos and len(actual) <= 2:
            trozos[-1].extend(actual)
        else:
            trozos.append(actual)
    total = sum(len(p) + 1 for t in trozos for p in t) or 1
    t0, salida = inicio, []
    for t in trozos:
        letras = sum(len(p) + 1 for p in t)
        d = dur * letras / total
        pals, tp = [], t0
        for p in t:
            dp = d * (len(p) + 1) / letras
            pals.append((p, tp, tp + dp))
            tp += dp
        salida.append({"inicio": t0, "fin": t0 + d, "palabras": pals})
        t0 += d
    return salida


def armar_linea_de_tiempo(g, voces):
    escenas, t = [], 0.0
    for e, (wav, dur_voz) in zip(g["escenas"], voces):
        dur = dur_voz + PAUSA_ESCENA
        escenas.append({**e, "wav": wav, "ini": t, "fin": t + dur, "voz_dur": dur_voz,
                        "trozos": trocear_subtitulos(e["voz"], t, dur_voz)})
        t += dur
    return escenas, t


def pantalla_de_escena(escenas, i):
    """Si una escena no trae texto en pantalla, mantiene el de la anterior."""
    for j in range(i, -1, -1):
        if escenas[j]["pantalla"]:
            return escenas[j]["pantalla"]
    return ""


# ------------------------------------------------------------------ cifras animadas
RE_CIFRA = re.compile(r"^(\D*?)(\d[\d.,]*)(.*)$")


def separar_cifra(texto):
    m = RE_CIFRA.match(texto.strip())
    if not m:
        return None
    pre, num, post = m.groups()
    if len(pre) > 6 or len(num.replace(".", "").replace(",", "")) < 1:
        return None
    return pre, num, post


def valor_animado(num, p):
    """Anima de 0 al valor final conservando el formato (coma decimal, punto de miles)."""
    dec = len(num.split(",")[1]) if "," in num else 0
    entero = num.split(",")[0]
    miles = bool(re.search(r"\d\.\d{3}", entero))
    try:
        final = float(entero.replace(".", "") + ("." + num.split(",")[1] if dec else ""))
    except ValueError:
        return num
    v = final * ease_out(p)
    s = f"{v:,.{dec}f}" if miles else f"{v:.{dec}f}"
    if dec or miles:
        s = s.replace(",", "§").replace(".", ",").replace("§", ".")
    return s


# ------------------------------------------------------------------ dibujo
class Estudio:
    def __init__(self, g, escenas, total, estilo_nombre, tema_label):
        self.g, self.escenas, self.total = g, escenas, total
        self.var = int(hashlib.sha1(g["titulo"].encode()).hexdigest(), 16) % 3
        base = dict(ESTILOS[estilo_nombre])
        variantes = base.pop("variantes", None)
        if variantes:
            base.update(variantes[self.var % len(variantes)])
        self.est = base
        self.estilo = estilo_nombre
        self.tema_label = tema_label
        self.fuentes = g["fuentes"]
        self.imagenes = {}
        self._img_cache = {}
        self._mascara = None
        self.bg = self._fondo()
        self.titulo = re.sub(r"\s+", " ", g["titulo"]).strip()

    # --- utilidades compartidas por los estilos
    def info_pantalla(self, t, esc, texto):
        if not texto:
            return None
        local = clamp01((t - esc["ini"]) / 0.55)
        base = {"a": ease_out(local), "dy": (1 - ease_out(local)) * 50}
        if re.search(r"\d", texto) and len(texto) <= 26:
            c = separar_cifra(texto)
            if c:
                pre, num, post = c
                valor = valor_animado(num, clamp01((t - esc["ini"]) / 0.9))
                return {**base, "kind": "cifra", "txt": f"{pre}{valor}{post}".strip(), "largo": len(num)}
        if texto[:1] in "«\"“":
            return {**base, "kind": "cita", "txt": texto.strip("«»\"“” ")}
        return {**base, "kind": "texto", "txt": texto}

    def trozo_activo(self, t, esc):
        return next((c for c in esc["trozos"] if c["inicio"] <= t < c["fin"] + 0.02), None)

    def estado_palabra(self, trozo, idx, t):
        _, p_ini, p_fin = trozo["palabras"][idx]
        return 2 if t >= p_fin else (1 if t >= p_ini else 0)

    def post(self, img, t):
        return img

    # --- imágenes, transiciones y créditos
    PLACA = (MARGEN_X, 400, ANCHO_UTIL, 540)
    TRANSICION = "fundido"
    TRANS_DUR = 0.28

    def tratar_imagen(self, im):
        """Gradación por defecto: mezcla de la foto con un duotono de la paleta, para integrarla al estilo."""
        e = self.est
        gris = ImageOps.grayscale(im)
        duo = ImageOps.colorize(gris, black=e["bg0"], white=mezcla(e["acento"], (255, 255, 255), 0.6)).convert("RGB")
        return Image.blend(im, duo, 0.42)

    def preparar_imagen(self, n):
        if n in self._img_cache:
            return
        info = self.imagenes[n]
        im = Image.open(info["ruta"]).convert("RGB")
        _, _, w, h = self.PLACA
        k = max(w * 1.25 / im.width, h * 1.25 / im.height)
        im = im.resize((max(1, int(im.width * k)), max(1, int(im.height * k))), Image.LANCZOS)
        self._img_cache[n] = self.tratar_imagen(im)

    def recorte_imagen(self, n, prog):
        """Empuje lento (Ken Burns) sobre la imagen ya preparada."""
        im = self._img_cache[n]
        _, _, w, h = self.PLACA
        asp = w / h
        if im.width / im.height > asp:
            wh = im.height
            ww = wh * asp
        else:
            ww = im.width
            wh = ww / asp
        f = 1.0 - 0.14 * prog
        ww, wh = ww * f, wh * f
        cx = im.width / 2 + (prog - 0.5) * 0.06 * im.width
        cy = im.height / 2
        x0 = min(max(0, cx - ww / 2), im.width - ww)
        y0 = min(max(0, cy - wh / 2), im.height - wh)
        return im.resize((w, h), Image.BILINEAR, box=(x0, y0, x0 + ww, y0 + wh))

    def marco_antes(self, d, x, y, w, h):
        pass

    def marco_despues(self, d, x, y, w, h):
        d.rounded_rectangle([x, y, x + w, y + h], radius=26, outline=mezcla(self.est["bg1"], self.est["acento"], 0.7), width=4)

    def etiqueta_imagen(self, d, x, y, info):
        e = self.est
        f = F("semi", 24)
        txt = info["etiqueta"].upper()
        wt = ancho(f, txt) + 30
        d.rounded_rectangle([x + 18, y + 18, x + 18 + wt, y + 18 + 42], radius=10, fill=e["panel"])
        d.text((x + 33, y + 39), txt, font=f, fill=e["ptexto"], anchor="lm")

    def dibujar_imagen(self, img, d, t, esc, texto):
        e = self.est
        n = esc["n"]
        info = self.imagenes[n]
        self.preparar_imagen(n)
        x, y, w, h = self.PLACA
        prog = clamp01((t - esc["ini"]) / max(0.5, esc["fin"] - esc["ini"]))
        entrada = ease_out(clamp01((t - esc["ini"]) / 0.45))
        y += int((1 - entrada) * 46)
        if self._mascara is None:
            m = Image.new("L", (w, h), 0)
            ImageDraw.Draw(m).rounded_rectangle([0, 0, w - 1, h - 1], radius=26, fill=255)
            self._mascara = m
        self.marco_antes(d, x, y, w, h)
        img.paste(self.recorte_imagen(n, prog), (x, y), self._mascara)
        self.etiqueta_imagen(d, x, y, info)
        if texto:
            ip = self.info_pantalla(t, esc, texto)
            linea = ip["txt"] if ip else texto
            fb = F("pop" if self.estilo in ("comic", "manga") else ("serif" if e["serif"] else "bold"), 46)
            while ancho(fb, linea) > w - 60 and len(linea) > 6:
                linea = linea[:-2]
            d.rounded_rectangle([x, y + h - 100, x + w, y + h], radius=26, fill=e["panel"])
            d.rectangle([x, y + h - 100, x + w, y + h - 60], fill=e["panel"])
            d.text((x + 30, y + h - 50), linea.upper() if self.estilo in ("comic", "manga") else linea, font=fb, fill=e["acento"] if not (self.estilo == "manga") else e["ptexto"], anchor="lm")
        self.marco_despues(d, x, y, w, h)
        fc = F("reg", 24)
        cred = "Foto: " + info["credito"] if info["tipo"] != "propia" else info["etiqueta"]
        while ancho(fc, cred) > w and len(cred) > 10:
            cred = cred[:-2]
        d.text((x, y + h + 14), cred, font=fc, fill=mezcla(e["bg1"], e["texto"], 0.75))

    def creditos_cierre(self, d, t, t0):
        textos = []
        for n in sorted(self.imagenes):
            c = self.imagenes[n]["credito"]
            if c and c not in textos:
                textos.append(c)
        if not textos:
            return
        e = self.est
        a = ease_out(clamp01((t - t0) / 0.7))
        f = F("reg", 24)
        d.text((MARGEN_X, 1468), "Imágenes: " + " | ".join(textos)[:230], font=f, fill=mezcla(e["bg1"], e["texto"], 0.78 * a))

    def _mezclar(self, prev, cur, p):
        if self.TRANSICION == "empuje":
            off = int(W * p)
            lienzo = Image.new("RGB", (W, H))
            lienzo.paste(prev, (-off, 0))
            lienzo.paste(cur, (W - off, 0))
            return lienzo
        return Image.blend(prev, cur, p)

    # --- fondo
    def _fondo(self):
        e = self.est
        arr = np.zeros((H, W, 3), dtype=np.float32)
        t = np.linspace(0, 1, H, dtype=np.float32)[:, None]
        for c in range(3):
            arr[:, :, c] = e["bg0"][c] + (e["bg1"][c] - e["bg0"][c]) * t
        yy, xx = np.mgrid[0:H, 0:W].astype(np.float32)
        d = np.sqrt((xx - W * 0.8) ** 2 + (yy - H * 0.25) ** 2) / (W * 0.9)
        brillo = np.clip(1 - d, 0, 1) ** 2 * (28 if not e["claro"] else -10)
        arr += brillo[:, :, None]
        return Image.fromarray(np.clip(arr, 0, 255).astype(np.uint8), "RGB")

    def _tono(self, a):
        """Color de motivo apenas distinto del fondo."""
        e = self.est
        base = e["bg1"]
        return mezcla(base, e["acento"], a)

    def motivo(self, d, t):
        e, s = self.est, self.estilo
        if s == "financiero":                      # papel de libro contable: rayas verticales que suben despacio
            off = int((t * 40) % 90)
            for x in range(-90 + off, W, 90):
                d.line([(x, 0), (x, H)], fill=self._tono(0.07), width=2)
            for y in range(int(-t * 30) % 120, H, 120):
                d.line([(0, y), (W, y)], fill=self._tono(0.06), width=2)
        elif s == "urgente":                       # bandas diagonales de alerta arriba y abajo
            for banda_y in (0, H - 90):
                for k in range(-4, 16):
                    x = int(k * 120 + (t * 90) % 120)
                    d.polygon([(x, banda_y), (x + 60, banda_y), (x + 20, banda_y + 90), (x - 40, banda_y + 90)],
                              fill=self._tono(0.22))
            r = 18 + 6 * math.sin(t * 6)
            d.ellipse([W - 150 - r, 161 - r, W - 150 + r, 161 + r], outline=e["acento"], width=4)
        elif s == "institucional":                 # columnas suaves, como la fachada de un edificio público
            for k in range(8):                      # todas del mismo alto: es arquitectura, no un gráfico de datos
                x = 40 + k * 140
                d.rectangle([x, 1000, x + 64, H - 360], fill=self._tono(0.05 + 0.02 * math.sin(t * 0.6 + k)))
                d.rectangle([x - 8, 980, x + 72, 1000], fill=self._tono(0.08))
        elif s == "global":                        # anillos tipo radar
            cx, cy = int(W * 0.78), int(H * 0.30)
            for k in range(6):
                rr = int(((t * 60 + k * 150) % 900) + 40)
                d.ellipse([cx - rr, cy - rr, cx + rr, cy + rr], outline=self._tono(0.16 * (1 - rr / 940)), width=3)
        elif s == "digital":                       # malla de puntos con una fila que se ilumina
            fila_activa = int((t * 4) % 40)
            for fy in range(40):
                for fx in range(0, 14):
                    x, y = 40 + fx * 80, 120 + fy * 44
                    a = 0.35 if fy == fila_activa else 0.10
                    d.ellipse([x - 3, y - 3, x + 3, y + 3], fill=self._tono(a))
        else:                                      # editorial: filetes y un círculo grande
            ox = int(40 * math.sin(t * 0.3))
            d.ellipse([W - 520 + ox, 60, W + 220 + ox, 800], fill=mezcla(e["bg1"], e["acento"], 0.06))
            d.line([(MARGEN_X, 100), (W - MARGEN_X, 100)], fill=mezcla(e["bg1"], e["texto"], 0.25), width=3)

    # --- piezas
    def texto_fade(self, d, xy, txt, font, color, alfa, ancla="la"):
        fondo_local = self.est["bg1"]
        d.text(xy, txt, font=font, fill=mezcla(fondo_local, color, alfa), anchor=ancla)

    def encabezado(self, d, t):
        e = self.est
        fb = F("bold", 34)
        txt = MARCA
        w = ancho(fb, txt) + 44
        d.rounded_rectangle([MARGEN_X, 130, MARGEN_X + w, 130 + 62], radius=31, fill=e["acento"])
        d.text((MARGEN_X + 22, 161), txt, font=fb, fill=e["bg0"] if not e["claro"] else (255, 255, 255), anchor="lm")
        ft = F("semi", 32)
        d.text((MARGEN_X + w + 24, 161), self.tema_label, font=ft, fill=mezcla(e["bg1"], e["texto"], 0.85), anchor="lm")
        if self.titulo:
            fs = F("serif" if e["serif"] else "semi", 36)
            lineas = ajustar_lineas(self.titulo.split(), fs, ANCHO_UTIL, 2)
            y = 226
            for ln in lineas:
                d.text((MARGEN_X, y), " ".join(ln), font=fs, fill=mezcla(e["bg1"], e["texto"], 0.62))
                y += 46

    def pantalla(self, d, t, esc, texto):
        e = self.est
        if not texto:
            return
        local = clamp01((t - esc["ini"]) / 0.55)
        a, dy = ease_out(local), (1 - ease_out(local)) * 50
        cifra = separar_cifra(texto) if re.search(r"\d", texto) and len(texto) <= 26 else None
        if cifra:
            pre, num, post = cifra
            fnum = F("bold", 250 if len(num) <= 4 else 190)
            valor = valor_animado(num, clamp01((t - esc["ini"]) / 0.9))
            etiqueta = f"{pre}{valor}{post}".strip()
            self.texto_fade(d, (MARGEN_X, 560 + dy), etiqueta, fnum, e["acento"], a)
            d.rounded_rectangle([MARGEN_X, 860, MARGEN_X + int(ancho(fnum, etiqueta) * a), 872], radius=6, fill=e["acento"])
        elif texto[:1] in "«\"“":
            self.texto_fade(d, (MARGEN_X - 6, 380 + dy), "“", F("serif", 260), e["acento"], a)
            fq = F("serif" if e["serif"] else "bold", 76)
            lineas = ajustar_lineas(texto.strip("«»\"“” ").split(), fq, ANCHO_UTIL, 5)
            y = 640 + dy
            for ln in lineas:
                self.texto_fade(d, (MARGEN_X, y), " ".join(ln), fq, e["texto"], a)
                y += 92
        else:
            fh = F("serif" if e["serif"] else "bold", 96 if len(texto) <= 28 else 80)
            lineas = ajustar_lineas(texto.split(), fh, ANCHO_UTIL, 4)
            y = 540 + dy
            alto = fh.size * 1.12
            for ln in lineas:
                self.texto_fade(d, (MARGEN_X, y), " ".join(ln), fh, e["texto"], a)
                y += alto
            d.rounded_rectangle([MARGEN_X, y + 18, MARGEN_X + int(220 * a), y + 30], radius=6, fill=e["acento"])

    def chip_fuente(self, d, t, esc, trozo):
        """Muestra 'Fuente: X' durante unos segundos desde que la narración nombra a un medio."""
        if not self.fuentes:
            return
        voz = esc["voz"].lower()
        largo = max(1, len(voz))
        activa = None
        for f in self.fuentes:
            pos = voz.find(f.lower())
            if pos < 0:
                continue
            t_mencion = esc["ini"] + esc["voz_dur"] * pos / largo
            if t_mencion - 0.25 <= t <= t_mencion + 2.6:
                if activa is None or t_mencion > activa[0]:
                    activa = (t_mencion, f)
        if not activa:
            return
        local = clamp01((t - (activa[0] - 0.25)) / 0.4)
        if hasattr(self, "chip_texto"):
            self.chip_texto(d, activa, local)
            return
        ff = F("semi", 34)
        txt = f"Fuente: {activa[1]}"
        w = ancho(ff, txt) + 48
        x = MARGEN_X - (1 - ease_out(local)) * 120
        e = self.est
        d.rounded_rectangle([x, 1020, x + w, 1020 + 64], radius=32, fill=e["panel"], outline=e["acento"], width=3)
        d.text((x + 24, 1052), txt, font=ff, fill=e["ptexto"], anchor="lm")

    def subtitulo(self, d, t, esc):
        e = self.est
        trozo = next((c for c in esc["trozos"] if c["inicio"] <= t < c["fin"] + 0.02), None)
        if trozo is None:
            return
        f = F("bold", 62)
        palabras = [p for p, _, _ in trozo["palabras"]]
        lineas = ajustar_lineas(palabras, f, ANCHO_UTIL - 70)
        alto_linea = 84
        alto = len(lineas) * alto_linea + 56
        y0 = 1110
        local = clamp01((t - trozo["inicio"]) / 0.18)
        dy = (1 - ease_out(local)) * 24
        d.rounded_rectangle([MARGEN_X, y0 + dy, MARGEN_X + ANCHO_UTIL, y0 + alto + dy], radius=34, fill=e["panel"],
                            outline=mezcla(e["panel"], e["acento"], 0.5), width=2)
        idx = 0
        y = y0 + 28 + dy
        for ln in lineas:
            anchos = [ancho(f, p) for p in ln]
            esp = ancho(f, " ")
            total = sum(anchos) + esp * (len(ln) - 1)
            x = MARGEN_X + (ANCHO_UTIL - total) / 2
            for p, w in zip(ln, anchos):
                _, p_ini, p_fin = trozo["palabras"][idx]
                if t >= p_fin:
                    color = e["ptexto"]
                elif t >= p_ini:
                    color = e["acento"]
                else:
                    color = mezcla(e["panel"], e["ptexto"], 0.55)
                d.text((x, y), p, font=f, fill=color)
                x += w + esp
                idx += 1
            y += alto_linea
        self.chip_fuente(d, t, esc, trozo)

    def pie(self, d, t):
        e = self.est
        if self.fuentes:
            fp = F("reg", 30)
            txt = "Fuentes: " + " · ".join(self.fuentes)
            lineas = ajustar_lineas(txt.split(), fp, ANCHO_UTIL, 2)
            y = 1440
            for ln in lineas:
                d.text((MARGEN_X, y), " ".join(ln), font=fp, fill=mezcla(e["bg1"], e["texto"], 0.6))
                y += 38
        p = clamp01(t / self.total)
        d.rounded_rectangle([MARGEN_X, 1512, MARGEN_X + ANCHO_UTIL, 1520], radius=4, fill=mezcla(e["bg1"], e["texto"], 0.2))
        d.rounded_rectangle([MARGEN_X, 1512, MARGEN_X + max(8, int(ANCHO_UTIL * p)), 1520], radius=4, fill=e["acento"])

    def cierre(self, d, t, t0):
        e = self.est
        local = clamp01((t - t0) / 0.5)
        a = ease_out(local)
        d.rectangle([0, 0, W, H], fill=mezcla(e["bg0"], e["bg1"], 0.4))
        self.motivo(d, t)
        self.texto_fade(d, (MARGEN_X, 420), "Fuentes", F("serif" if e["serif"] else "bold", 110), e["texto"], a)
        d.rounded_rectangle([MARGEN_X, 560, MARGEN_X + int(220 * a), 572], radius=6, fill=e["acento"])
        y = 640
        for f in self.fuentes[:6] or ["Fuentes citadas en la descripción"]:
            self.texto_fade(d, (MARGEN_X, y), f, F("semi", 58), e["texto"], a)
            y += 84
        nota = "Narración con voz sintética (IA). Contenido revisado y aprobado por un editor humano."
        for k, ln in enumerate(ajustar_lineas(nota.split(), F("reg", 32), ANCHO_UTIL)):
            self.texto_fade(d, (MARGEN_X, 1240 + k * 44), " ".join(ln), F("reg", 32), e["texto"], a * 0.75)
        self.texto_fade(d, (MARGEN_X, 1400), MARCA, F("bold", 44), e["acento"], a)

    # --- cuadro completo
    def _indice_escena(self, t):
        return next((k for k, sc in enumerate(self.escenas) if sc["ini"] <= t < sc["fin"]), len(self.escenas) - 1)

    def _cuadro_escena(self, t, i):
        img = self.bg.copy()
        d = ImageDraw.Draw(img)
        self.motivo(d, t)
        self.encabezado(d, t)
        esc = self.escenas[i]
        texto = pantalla_de_escena(self.escenas, i)
        if esc["n"] in self.imagenes:
            self.dibujar_imagen(img, d, t, esc, texto)
        else:
            self.pantalla(d, t, esc, texto)
        self.subtitulo(d, t, esc)
        self.pie(d, t)
        return img

    def cuadro(self, t):
        t_voz_fin = self.escenas[-1]["fin"]
        if t >= t_voz_fin:
            img = self.bg.copy()
            d = ImageDraw.Draw(img)
            self.cierre(d, t, t_voz_fin)
            self.creditos_cierre(d, t, t_voz_fin)
            return self.post(img, t)
        i = self._indice_escena(t)
        img = self._cuadro_escena(t, i)
        dt = t - self.escenas[i]["ini"]
        if i > 0 and dt < self.TRANS_DUR:                       # transición de entrada entre escenas
            previo = self._cuadro_escena(t, i - 1)
            img = self._mezclar(previo, img, ease_out(dt / self.TRANS_DUR))
        return self.post(img, t)

    def portada(self):
        e = self.est
        img = self.bg.copy()
        d = ImageDraw.Draw(img)
        self.motivo(d, 1.0)
        self.encabezado(d, 1.0)
        txt = self.g["portada"] or self.g["titulo"]
        fh = F("serif" if e["serif"] else "bold", 150)
        lineas = ajustar_lineas(txt.split(), fh, ANCHO_UTIL, 5)
        y = 560
        for ln in lineas:
            d.text((MARGEN_X, y), " ".join(ln), font=fh, fill=e["texto"])
            y += fh.size * 1.1
        d.rounded_rectangle([MARGEN_X, y + 24, MARGEN_X + 300, y + 40], radius=8, fill=e["acento"])
        return img


# ------------------------------------------------------------------ estilos con personalidad propia
# Cómic, manga, cinematográfico y 3D. Todo se dibuja en código: sin imágenes de terceros ni licencias.
def con_trazo(d, xy, txt, font, fill, trazo, grosor, ancla="la", sombra=None, sd=(8, 8)):
    if sombra:
        d.text((xy[0] + sd[0], xy[1] + sd[1]), txt, font=font, fill=sombra, stroke_width=grosor, stroke_fill=sombra, anchor=ancla)
    d.text(xy, txt, font=font, fill=fill, stroke_width=grosor, stroke_fill=trazo, anchor=ancla)


def rebote(local):
    p = clamp01(local)
    return ease_out(p) * (1 + 0.12 * math.sin(math.pi * p) * (1 - p))


def alinear(var, ancho_texto):
    """Variación de composición: según la 'semilla' del video el texto va a la izquierda o centrado."""
    return (W - ancho_texto) / 2 if var % 2 == 1 else MARGEN_X


def pie_una_linea(estudio, d, color, y=1462, tam=28):
    if not estudio.fuentes:
        return
    f = F("reg", tam)
    txt = "Fuentes: " + " · ".join(estudio.fuentes)
    while ancho(f, txt) > ANCHO_UTIL and len(txt) > 12:
        txt = txt[:-2]
    d.text((MARGEN_X, y), txt, font=f, fill=color)


def barra_progreso(estudio, d, t, fondo, frente, y=1512, borde=None):
    p = clamp01(t / estudio.total)
    d.rounded_rectangle([MARGEN_X, y, MARGEN_X + ANCHO_UTIL, y + 10], radius=5, fill=fondo, outline=borde, width=3 if borde else 0)
    d.rounded_rectangle([MARGEN_X, y, MARGEN_X + max(10, int(ANCHO_UTIL * p)), y + 10], radius=5, fill=frente)


def colorear_palabra(est, estado, claro_gris):
    return est["ptexto"] if estado == 2 else (est["acento"] if estado == 1 else claro_gris)


class EstudioComic(Estudio):
    """Pop art: puntos Ben-Day, contornos negros gruesos, globos de diálogo y explosiones."""
    TRANSICION = "empuje"

    def tratar_imagen(self, im):
        im = ImageEnhance.Color(ImageEnhance.Contrast(im).enhance(1.35)).enhance(1.5)
        return ImageOps.posterize(im, 3)

    def marco_antes(self, d, x, y, w, h):
        d.rounded_rectangle([x + 12, y + 12, x + w + 12, y + h + 12], radius=26, fill=self.est["texto"])

    def marco_despues(self, d, x, y, w, h):
        d.rounded_rectangle([x, y, x + w, y + h], radius=26, outline=self.est["texto"], width=9)

    def _fondo(self):
        e = self.est
        img = Image.new("RGB", (W, H), e["bg0"])
        d = ImageDraw.Draw(img)
        paso = 40
        for fy in range(-1, H // paso + 2):
            for fx in range(-1, W // paso + 2):
                x, y = fx * paso + (paso // 2 if fy % 2 else 0), fy * paso
                r = 2 + (y / H) * 12
                d.ellipse([x - r, y - r, x + r, y + r], fill=e["bg1"])
        return img

    def motivo(self, d, t):
        pass

    def encabezado(self, d, t):
        e, tinta = self.est, self.est["texto"]
        fb = F("pop", 32)
        w = ancho(fb, MARCA) + 44
        d.rounded_rectangle([MARGEN_X + 6, 136, MARGEN_X + w + 6, 198], radius=14, fill=tinta)
        d.rounded_rectangle([MARGEN_X, 130, MARGEN_X + w, 192], radius=14, fill=e["acento"], outline=tinta, width=5)
        d.text((MARGEN_X + 22, 161), MARCA, font=fb, fill=(255, 255, 255), anchor="lm")
        d.text((MARGEN_X + w + 26, 161), self.tema_label.upper(), font=F("pop", 28), fill=tinta, anchor="lm")
        if self.titulo:
            fs, y = F("pop", 34), 222
            for ln in ajustar_lineas(self.titulo.upper().split(), fs, ANCHO_UTIL, 2):
                d.text((MARGEN_X, y), " ".join(ln), font=fs, fill=tinta)
                y += 44

    def pantalla(self, d, t, esc, texto):
        e, tinta = self.est, self.est["texto"]
        info = self.info_pantalla(t, esc, texto)
        if not info:
            return
        if info["kind"] == "cifra":
            s = rebote((t - esc["ini"]) / 0.6)
            cx, cy, R = W // 2 - 30, 700, 330 * max(0.05, s)
            pts = []
            for k in range(36):
                r = R if k % 2 == 0 else R * 0.76
                ang = math.pi * 2 * k / 36 + t * 0.15
                pts.append((cx + r * math.cos(ang), cy + r * math.sin(ang)))
            d.polygon([(x + 12, y + 12) for x, y in pts], fill=tinta)
            d.polygon(pts, fill=e["acento"], outline=tinta, width=8)
            ft = F("pop", 210 if info["largo"] <= 4 else 150)
            con_trazo(d, (cx, cy + 12), info["txt"], ft, (255, 255, 255), tinta, 12, "mm")
            return
        txt = ("“" + info["txt"]) if info["kind"] == "cita" else info["txt"]
        fh = F("pop", 92 if len(txt) <= 24 else 74)
        lineas = ajustar_lineas(txt.upper().split(), fh, ANCHO_UTIL, 4)
        y = 520 + info["dy"] * (1 if info["a"] < 1 else 0)
        for ln in lineas:
            linea = " ".join(ln)
            x = alinear(self.var, ancho(fh, linea))
            con_trazo(d, (x, y), linea, fh, (255, 255, 255), tinta, 9, sombra=tinta, sd=(9, 9))
            y += fh.size * 1.18

    def chip_texto(self, d, activa, local):
        e, tinta = self.est, self.est["texto"]
        ff = F("pop", 30)
        txt = f"FUENTE: {activa[1]}".upper()
        w = ancho(ff, txt) + 44
        x = MARGEN_X - (1 - ease_out(local)) * 120
        d.rectangle([x + 6, 1016, x + w + 6, 1076], fill=tinta)
        d.rectangle([x, 1010, x + w, 1070], fill=e["panel"], outline=tinta, width=5)
        d.text((x + 22, 1041), txt, font=ff, fill=tinta, anchor="lm")

    def subtitulo(self, d, t, esc):
        e, tinta = self.est, self.est["texto"]
        trozo = self.trozo_activo(t, esc)
        if not trozo:
            return
        f = F("pop", 54)
        pal = [p for p, _, _ in trozo["palabras"]]
        lineas = ajustar_lineas(pal, f, ANCHO_UTIL - 80)
        alto = len(lineas) * 76 + 60
        y0, x0, x1 = 1100, MARGEN_X, MARGEN_X + ANCHO_UTIL
        d.rounded_rectangle([x0 + 9, y0 + 9, x1 + 9, y0 + alto + 9], radius=40, fill=tinta)
        d.rounded_rectangle([x0, y0, x1, y0 + alto], radius=40, fill=e["panel"], outline=tinta, width=7)
        cola = [(x0 + 90, y0 + alto - 4), (x0 + 56, y0 + alto + 66), (x0 + 170, y0 + alto - 4)]
        d.polygon(cola, fill=e["panel"])
        d.line([cola[0], cola[1], cola[2]], fill=tinta, width=7)
        d.line([(x0 + 98, y0 + alto), (x0 + 162, y0 + alto)], fill=e["panel"], width=10)
        idx, y = 0, y0 + 30
        for ln in lineas:
            anchos = [ancho(f, p) for p in ln]
            esp = ancho(f, " ")
            x = x0 + (ANCHO_UTIL - (sum(anchos) + esp * (len(ln) - 1))) / 2
            for p, w in zip(ln, anchos):
                d.text((x, y), p, font=f, fill=colorear_palabra(e, self.estado_palabra(trozo, idx, t), (165, 165, 175)))
                x += w + esp
                idx += 1
            y += 76
        self.chip_fuente(d, t, esc, trozo)

    def pie(self, d, t):
        e, tinta = self.est, self.est["texto"]
        pie_una_linea(self, d, tinta, y=1470)
        barra_progreso(self, d, t, (255, 255, 255), e["acento"], y=1514, borde=tinta)

    def cierre(self, d, t, t0):
        e, tinta = self.est, self.est["texto"]
        a = ease_out(clamp01((t - t0) / 0.5))
        d.rectangle([0, 0, W, H], fill=e["bg0"])
        con_trazo(d, (MARGEN_X, 420), "FUENTES", F("pop", 130), (255, 255, 255), tinta, 10, sombra=tinta, sd=(10, 10))
        y = 640
        for f in self.fuentes[:6] or ["Citadas en la descripción"]:
            d.rounded_rectangle([MARGEN_X + 6, y + 6, MARGEN_X + 706, y + 86], radius=16, fill=tinta)
            d.rounded_rectangle([MARGEN_X, y, MARGEN_X + 700, y + 80], radius=16, fill=e["panel"], outline=tinta, width=5)
            d.text((MARGEN_X + 30, y + 40), f, font=F("pop", 40), fill=tinta, anchor="lm")
            y += 104
        nota = "Narración con voz sintética (IA). Contenido revisado y aprobado por un editor humano."
        for k, ln in enumerate(ajustar_lineas(nota.split(), F("pop", 30), ANCHO_UTIL)):
            d.text((MARGEN_X, 1250 + k * 42), " ".join(ln), font=F("pop", 30), fill=tinta)
        con_trazo(d, (MARGEN_X, 1400), MARCA, F("pop", 52), e["acento"], tinta, 6)


class EstudioManga(Estudio):
    """Blanco y negro: trama de puntos, líneas de velocidad, viñetas con borde grueso."""

    PANEL = (40, 350, 1040, 1030)
    TRANSICION = "empuje"

    def tratar_imagen(self, im):
        gris = ImageOps.autocontrast(ImageOps.grayscale(im), cutoff=2)
        return ImageOps.posterize(gris.convert("RGB"), 2)

    def marco_despues(self, d, x, y, w, h):
        d.rounded_rectangle([x, y, x + w, y + h], radius=4, outline=self.est["texto"], width=9)

    def _fondo(self):
        img = Image.new("RGB", (W, H), self.est["bg0"])
        d = ImageDraw.Draw(img)
        for fy in range(0, 460 // 14):
            for fx in range(0, W // 14 + 1):
                x, y = fx * 14 + (7 if fy % 2 else 0), fy * 14
                r = max(0.6, 4.2 * (1 - y / 460))
                d.ellipse([x - r, y - r, x + r, y + r], fill=(70, 70, 70))
        return img

    def motivo(self, d, t):
        pass

    def _lineas_velocidad(self, t, ancho_p, alto_p):
        img = Image.new("RGB", (ancho_p, alto_p), (255, 255, 255))
        d = ImageDraw.Draw(img)
        cx, cy = ancho_p / 2, alto_p / 2
        import random
        rnd = random.Random(int(t * 9))
        for i in range(64):
            ang = math.pi * 2 * i / 64 + rnd.uniform(-0.03, 0.03)
            r0 = 250 + rnd.uniform(0, 110)
            r1 = 900
            gruesa = 0.018 + rnd.uniform(0, 0.02)
            d.polygon([(cx + r0 * math.cos(ang), cy + r0 * math.sin(ang)),
                       (cx + r1 * math.cos(ang - gruesa), cy + r1 * math.sin(ang - gruesa)),
                       (cx + r1 * math.cos(ang + gruesa), cy + r1 * math.sin(ang + gruesa))], fill=(0, 0, 0))
        return img

    def encabezado(self, d, t):
        e, tinta = self.est, self.est["texto"]
        fb = F("pop", 32)
        w = ancho(fb, MARCA) + 44
        d.rectangle([MARGEN_X, 130, MARGEN_X + w, 192], fill=tinta)
        d.text((MARGEN_X + 22, 161), MARCA, font=fb, fill=(255, 255, 255), anchor="lm")
        d.text((MARGEN_X + w + 24, 161), self.tema_label.upper(), font=F("pop", 28), fill=tinta, anchor="lm")
        if self.titulo:
            fs, y = F("pop", 34), 216
            for ln in ajustar_lineas(self.titulo.upper().split(), fs, ANCHO_UTIL, 2):
                d.text((MARGEN_X, y), " ".join(ln), font=fs, fill=tinta)
                y += 42

    def pantalla(self, d, t, esc, texto):
        e, tinta = self.est, self.est["texto"]
        x0, y0, x1, y1 = self.PANEL
        panel = self._lineas_velocidad(t, x1 - x0, y1 - y0)
        pd = ImageDraw.Draw(panel)
        info = self.info_pantalla(t, esc, texto)
        if info:
            cx = (x1 - x0) / 2
            if info["kind"] == "cifra":
                s = rebote((t - esc["ini"]) / 0.55)
                ft = F("pop", int((230 if info["largo"] <= 4 else 160) * max(0.2, s)))
                con_trazo(pd, (cx, (y1 - y0) / 2), info["txt"], ft, tinta, (255, 255, 255), 16, "mm")
            else:
                txt = ("“" + info["txt"]) if info["kind"] == "cita" else info["txt"]
                fh = F("pop", 84 if len(txt) <= 24 else 68)
                lineas = ajustar_lineas(txt.upper().split(), fh, 860, 4)
                total = len(lineas) * fh.size * 1.16
                y = (y1 - y0 - total) / 2 + info["dy"] * (1 if info["a"] < 1 else 0)
                for ln in lineas:
                    con_trazo(pd, (cx, y), " ".join(ln), fh, tinta, (255, 255, 255), 12, "ma")
                    y += fh.size * 1.16
        d._image.paste(panel, (x0, y0))
        d.rectangle([x0, y0, x1, y1], outline=tinta, width=9)

    def chip_texto(self, d, activa, local):
        e, tinta = self.est, self.est["texto"]
        ff = F("pop", 28)
        txt = f"FUENTE: {activa[1]}".upper()
        w = ancho(ff, txt) + 40
        x = MARGEN_X - (1 - ease_out(local)) * 120
        d.rectangle([x, 1042, x + w, 1096], fill=tinta)
        d.text((x + 20, 1069), txt, font=ff, fill=(255, 255, 255), anchor="lm")

    def subtitulo(self, d, t, esc):
        e, tinta = self.est, self.est["texto"]
        trozo = self.trozo_activo(t, esc)
        if not trozo:
            return
        f = F("pop", 54)
        pal = [p for p, _, _ in trozo["palabras"]]
        lineas = ajustar_lineas(pal, f, ANCHO_UTIL - 70)
        alto = len(lineas) * 76 + 56
        y0 = 1130
        d.rectangle([MARGEN_X, y0, MARGEN_X + ANCHO_UTIL, y0 + alto], fill=(255, 255, 255), outline=tinta, width=8)
        idx, y = 0, y0 + 28
        for ln in lineas:
            anchos = [ancho(f, p) for p in ln]
            esp = ancho(f, " ")
            x = MARGEN_X + (ANCHO_UTIL - (sum(anchos) + esp * (len(ln) - 1))) / 2
            for p, w in zip(ln, anchos):
                est = self.estado_palabra(trozo, idx, t)
                if est == 1:
                    d.rectangle([x - 8, y - 2, x + w + 8, y + 68], fill=tinta)
                    d.text((x, y), p, font=f, fill=(255, 255, 255))
                else:
                    d.text((x, y), p, font=f, fill=tinta if est == 2 else (150, 150, 150))
                x += w + esp
                idx += 1
            y += 76
        self.chip_fuente(d, t, esc, trozo)

    def pie(self, d, t):
        tinta = self.est["texto"]
        pie_una_linea(self, d, tinta, y=1470)
        barra_progreso(self, d, t, (255, 255, 255), tinta, y=1514, borde=tinta)

    def cierre(self, d, t, t0):
        e, tinta = self.est, self.est["texto"]
        d.rectangle([0, 0, W, H], fill=e["bg0"])
        d.rectangle([40, 340, 1040, 1250], outline=tinta, width=9, fill=(255, 255, 255))
        con_trazo(d, (MARGEN_X + 30, 400), "FUENTES", F("pop", 120), tinta, (255, 255, 255), 0)
        y = 590
        for f in self.fuentes[:6] or ["Citadas en la descripción"]:
            d.rectangle([MARGEN_X + 30, y + 14, MARGEN_X + 46, y + 62], fill=tinta)
            d.text((MARGEN_X + 70, y), f, font=F("pop", 52), fill=tinta)
            y += 92
        nota = "Narración con voz sintética (IA). Contenido revisado y aprobado por un editor humano."
        for k, ln in enumerate(ajustar_lineas(nota.split(), F("pop", 28), ANCHO_UTIL - 60)):
            d.text((MARGEN_X + 30, 1130 + k * 40), " ".join(ln), font=F("pop", 28), fill=tinta)
        d.text((MARGEN_X, 1330), MARCA, font=F("pop", 52), fill=tinta)


class EstudioCine(Estudio):
    """Cinematográfico: barras de pantalla ancha, luces desenfocadas con paralaje, viñeta, grano y empuje de cámara."""

    def __init__(self, *a, **k):
        super().__init__(*a, **k)
        import random
        rnd = random.Random(7 + self.var)
        gw, gh = int(W * 1.3), int(H * 1.3)
        capa = Image.new("RGB", (gw, gh), (0, 0, 0))
        cd = ImageDraw.Draw(capa)
        cols = [(255, 170, 70), (255, 120, 60), (70, 190, 200), (230, 210, 160)]
        for _ in range(26):
            x, y, r = rnd.uniform(0, gw), rnd.uniform(0, gh), rnd.uniform(30, 110)
            c = rnd.choice(cols)
            k2 = rnd.uniform(0.10, 0.28)
            cd.ellipse([x - r, y - r, x + r, y + r], fill=tuple(int(v * k2) for v in c))
        from PIL import ImageFilter
        self._bokeh = capa.filter(ImageFilter.GaussianBlur(14))
        yy, xx = np.mgrid[0:H, 0:W].astype(np.float32)
        r = np.sqrt(((xx - W / 2) / (W / 2)) ** 2 + ((yy - H / 2) / (H / 2)) ** 2) / 1.35
        v = np.clip(1 - 0.62 * np.clip(r, 0, 1) ** 2.3, 0, 1)
        self._vig = Image.fromarray((v * 255).astype(np.uint8), "L").convert("RGB")
        self._grano = [Image.effect_noise((W, H), 38).convert("RGB") for _ in range(6)]

    PLACA = (MARGEN_X, 430, ANCHO_UTIL, 500)

    def tratar_imagen(self, im):
        arr = np.asarray(im, dtype=np.float32)
        lum = arr.mean(axis=2, keepdims=True) / 255.0
        frio, calido = np.array([0.80, 1.0, 1.10]), np.array([1.14, 1.0, 0.84])
        arr = arr * (frio * (1 - lum) + calido * lum)
        arr = (arr - 128) * 1.12 + 128
        return Image.fromarray(np.clip(arr, 0, 255).astype(np.uint8), "RGB")

    def marco_despues(self, d, x, y, w, h):
        d.rectangle([x, y, x + w, y + h], outline=mezcla(self.est["bg1"], self.est["acento"], 0.8), width=3)

    def motivo(self, d, t):
        ox = int(70 + 60 * math.sin(t * 0.22))
        oy = int(80 + (t * 16) % 150)
        luz = self._bokeh.crop((ox, oy, ox + W, oy + H))
        d._image.paste(ImageChops.add(d._image, luz))

    def encabezado(self, d, t):
        e = self.est
        d.line([(MARGEN_X, 218), (MARGEN_X + 90, 218)], fill=e["acento"], width=4)
        d.text((MARGEN_X, 250), MARCA, font=F("serif", 40), fill=e["texto"])
        d.text((MARGEN_X + ancho(F("serif", 40), MARCA) + 24, 252), "· " + self.tema_label, font=F("semi", 30), fill=mezcla(e["bg1"], e["texto"], 0.7))
        if self.titulo:
            fs, y = F("semi", 32), 310
            for ln in ajustar_lineas(self.titulo.split(), fs, ANCHO_UTIL, 2):
                d.text((MARGEN_X, y), " ".join(ln), font=fs, fill=mezcla(e["bg1"], e["texto"], 0.6))
                y += 42

    def pantalla(self, d, t, esc, texto):
        e = self.est
        info = self.info_pantalla(t, esc, texto)
        if not info:
            return
        a, dy = info["a"], info["dy"]
        if info["kind"] == "cifra":
            ft = F("serif", 250 if info["largo"] <= 4 else 190)
            self.texto_fade(d, (MARGEN_X, 520 + dy), info["txt"], ft, e["acento"], a)
            d.line([(MARGEN_X, 830), (MARGEN_X + int(ancho(ft, info["txt"]) * a), 830)], fill=e["acento"], width=4)
            return
        txt = ("“" + info["txt"] + "”") if info["kind"] == "cita" else info["txt"]
        fh = F("serif", 96 if len(txt) <= 26 else 78)
        d.line([(MARGEN_X, 500), (MARGEN_X + int(160 * a), 500)], fill=e["acento"], width=4)
        y = 540 + dy
        for ln in ajustar_lineas(txt.split(), fh, ANCHO_UTIL, 4):
            self.texto_fade(d, (MARGEN_X, y), " ".join(ln), fh, e["texto"], a)
            y += fh.size * 1.15

    def chip_texto(self, d, activa, local):
        e = self.est
        ff = F("semi", 32)
        txt = f"Fuente: {activa[1]}"
        x = MARGEN_X - (1 - ease_out(local)) * 100
        d.line([(x, 1040), (x + 40, 1040)], fill=e["acento"], width=4)
        con_trazo(d, (x + 56, 1040), txt, ff, e["texto"], (0, 0, 0), 4, "lm")

    def subtitulo(self, d, t, esc):
        e = self.est
        trozo = self.trozo_activo(t, esc)
        if not trozo:
            return
        f = F("semi", 62)
        pal = [p for p, _, _ in trozo["palabras"]]
        lineas = ajustar_lineas(pal, f, ANCHO_UTIL)
        idx, y = 0, 1120
        for ln in lineas:
            anchos = [ancho(f, p) for p in ln]
            esp = ancho(f, " ")
            x = MARGEN_X + (ANCHO_UTIL - (sum(anchos) + esp * (len(ln) - 1))) / 2
            for p, w in zip(ln, anchos):
                est = self.estado_palabra(trozo, idx, t)
                col = (255, 255, 255) if est == 2 else (e["acento"] if est == 1 else (170, 175, 185))
                d.text((x, y), p, font=f, fill=col, stroke_width=5, stroke_fill=(0, 0, 0))
                x += w + esp
                idx += 1
            y += 80
        self.chip_fuente(d, t, esc, trozo)

    def pie(self, d, t):
        e = self.est
        pie_una_linea(self, d, mezcla(e["bg1"], e["texto"], 0.65), y=1462)
        barra_progreso(self, d, t, mezcla(e["bg1"], e["texto"], 0.2), e["acento"], y=1512)

    def cierre(self, d, t, t0):
        e = self.est
        a = ease_out(clamp01((t - t0) / 0.6))
        d.rectangle([0, 0, W, H], fill=e["bg0"])
        self.motivo(d, t)
        d.line([(MARGEN_X, 430), (MARGEN_X + int(160 * a), 430)], fill=e["acento"], width=4)
        self.texto_fade(d, (MARGEN_X, 460), "Fuentes", F("serif", 120), e["texto"], a)
        y = 650
        for f in self.fuentes[:6] or ["Citadas en la descripción"]:
            self.texto_fade(d, (MARGEN_X, y), f, F("semi", 56), e["texto"], a)
            y += 84
        nota = "Narración con voz sintética (IA). Contenido revisado y aprobado por un editor humano."
        for k, ln in enumerate(ajustar_lineas(nota.split(), F("reg", 32), ANCHO_UTIL)):
            self.texto_fade(d, (MARGEN_X, 1240 + k * 44), " ".join(ln), F("reg", 32), e["texto"], a * 0.75)
        self.texto_fade(d, (MARGEN_X, 1400), MARCA, F("serif", 52), e["acento"], a)

    def post(self, img, t):
        from PIL import ImageChops
        # empuje lento de cámara
        i = next((k for k, s in enumerate(self.escenas) if s["ini"] <= t < s["fin"]), len(self.escenas) - 1)
        s = self.escenas[i]
        prog = clamp01((t - s["ini"]) / max(0.5, s["fin"] - s["ini"]))
        z = 1.0 + 0.035 * prog
        w2, h2 = W / z, H / z
        x0, y0 = (W - w2) / 2, (H - h2) / 2
        img = img.resize((W, H), Image.BILINEAR, box=(x0, y0, x0 + w2, y0 + h2))
        img = ImageChops.multiply(img, self._vig)
        img = Image.blend(img, self._grano[int(t * 24) % len(self._grano)], 0.045)
        d = ImageDraw.Draw(img)
        d.rectangle([0, 0, W, 150], fill=(0, 0, 0))
        d.rectangle([0, H - 150, W, H], fill=(0, 0, 0))
        return img


class Estudio3D(Estudio):
    """3D de juguete: suelo con perspectiva, cubos isométricos flotando, texto extruido y tarjetas con relieve."""

    TRANSICION = "empuje"

    def tratar_imagen(self, im):
        return ImageEnhance.Color(Estudio.tratar_imagen(self, im)).enhance(1.25)

    def marco_antes(self, d, x, y, w, h):
        d.rounded_rectangle([x + 10, y + 18, x + w + 10, y + h + 18], radius=26, fill=mezcla(self.est["bg0"], (0, 0, 0), 0.7))

    def _cubo(self, d, cx, cy, s, base):
        arriba = mezcla(base, (255, 255, 255), 0.35)
        izq, der = base, mezcla(base, (0, 0, 0), 0.35)
        h = s * 0.87
        d.polygon([(cx, cy - s), (cx + h, cy - s / 2), (cx, cy), (cx - h, cy - s / 2)], fill=arriba)
        d.polygon([(cx - h, cy - s / 2), (cx, cy), (cx, cy + s), (cx - h, cy + s / 2)], fill=izq)
        d.polygon([(cx + h, cy - s / 2), (cx, cy), (cx, cy + s), (cx + h, cy + s / 2)], fill=der)

    def motivo(self, d, t):
        e = self.est
        hor = 930
        for k in range(-14, 15):
            d.line([(W / 2 + k * 22, hor), (W / 2 + k * 230, H)], fill=self._tono(0.20), width=2)
        for j in range(16):
            u = ((j + t * 0.55) % 16) / 16
            y = hor + (u ** 2.4) * (H - hor)
            d.line([(0, y), (W, y)], fill=self._tono(0.10 + 0.25 * u), width=2)
        posiciones = [(930, 330, 74), (165, 470, 56), (905, 760, 52), (120, 880, 70), (610, 300, 40)]
        for i, (cx, cy, s) in enumerate(posiciones):
            col = e["acento"] if i % 2 == 0 else mezcla(e["bg1"], (255, 255, 255), 0.45)
            self._cubo(d, cx, cy + 16 * math.sin(t * 1.3 + i * 1.7), s, col)

    def encabezado(self, d, t):
        e = self.est
        fb = F("bold", 34)
        w = ancho(fb, MARCA) + 48
        d.rounded_rectangle([MARGEN_X + 5, 139, MARGEN_X + w + 5, 203], radius=32, fill=mezcla(e["bg0"], (0, 0, 0), 0.6))
        d.rounded_rectangle([MARGEN_X, 130, MARGEN_X + w, 194], radius=32, fill=e["acento"])
        d.text((MARGEN_X + 24, 162), MARCA, font=fb, fill=e["bg0"], anchor="lm")
        d.text((MARGEN_X + w + 24, 162), self.tema_label, font=F("semi", 32), fill=mezcla(e["bg1"], e["texto"], 0.85), anchor="lm")
        if self.titulo:
            fs, y = F("semi", 36), 228
            for ln in ajustar_lineas(self.titulo.split(), fs, ANCHO_UTIL, 2):
                d.text((MARGEN_X, y), " ".join(ln), font=fs, fill=mezcla(e["bg1"], e["texto"], 0.65))
                y += 46

    def texto_3d(self, d, xy, txt, font, frente, lado, prof=18):
        x, y = xy
        for i in range(prof, 0, -1):
            d.text((x + i * 0.9, y + i * 1.15), txt, font=font, fill=lado)
        d.text((x, y), txt, font=font, fill=frente)

    def pantalla(self, d, t, esc, texto):
        e = self.est
        info = self.info_pantalla(t, esc, texto)
        if not info:
            return
        lado = mezcla(e["acento"], (0, 0, 0), 0.55)
        if info["kind"] == "cifra":
            s = rebote((t - esc["ini"]) / 0.6)
            ft = F("bold", int((260 if info["largo"] <= 4 else 190) * max(0.2, s)))
            x = alinear(self.var, ancho(ft, info["txt"]))
            self.texto_3d(d, (x, 520), info["txt"], ft, e["acento"], lado, 26)
            return
        txt = ("“" + info["txt"]) if info["kind"] == "cita" else info["txt"]
        fh = F("bold", 92 if len(txt) <= 26 else 76)
        y = 520 + info["dy"] * (1 if info["a"] < 1 else 0)
        for ln in ajustar_lineas(txt.split(), fh, ANCHO_UTIL, 4):
            linea = " ".join(ln)
            self.texto_3d(d, (alinear(self.var, ancho(fh, linea)), y), linea, fh, (255, 255, 255), lado, 14)
            y += fh.size * 1.2

    def chip_texto(self, d, activa, local):
        e = self.est
        ff = F("semi", 34)
        txt = f"Fuente: {activa[1]}"
        w = ancho(ff, txt) + 48
        x = MARGEN_X - (1 - ease_out(local)) * 120
        d.rounded_rectangle([x + 5, 1029, x + w + 5, 1093], radius=32, fill=mezcla(e["bg0"], (0, 0, 0), 0.6))
        d.rounded_rectangle([x, 1020, x + w, 1084], radius=32, fill=e["panel"], outline=e["acento"], width=4)
        d.text((x + 24, 1052), txt, font=ff, fill=e["ptexto"], anchor="lm")

    def subtitulo(self, d, t, esc):
        e = self.est
        trozo = self.trozo_activo(t, esc)
        if not trozo:
            return
        f = F("bold", 60)
        pal = [p for p, _, _ in trozo["palabras"]]
        lineas = ajustar_lineas(pal, f, ANCHO_UTIL - 70)
        alto = len(lineas) * 82 + 56
        y0, x0, x1 = 1110, MARGEN_X, MARGEN_X + ANCHO_UTIL
        sombra = mezcla(e["bg0"], (0, 0, 0), 0.7)
        d.rounded_rectangle([x0 + 8, y0 + 16, x1 + 8, y0 + alto + 16], radius=38, fill=sombra)
        d.rounded_rectangle([x0, y0, x1, y0 + alto], radius=38, fill=(255, 255, 255))
        d.rounded_rectangle([x0, y0 + alto - 14, x1, y0 + alto], radius=38, fill=(210, 205, 225))
        d.rounded_rectangle([x0, y0, x1, y0 + alto - 8], radius=38, fill=(255, 255, 255))
        idx, y = 0, y0 + 28
        oscuro, vivo = (38, 20, 78), mezcla(e["acento"], (0, 0, 0), 0.3)
        for ln in lineas:
            anchos = [ancho(f, p) for p in ln]
            esp = ancho(f, " ")
            x = x0 + (ANCHO_UTIL - (sum(anchos) + esp * (len(ln) - 1))) / 2
            for p, w in zip(ln, anchos):
                est = self.estado_palabra(trozo, idx, t)
                d.text((x, y), p, font=f, fill=oscuro if est == 2 else (vivo if est == 1 else (175, 170, 195)))
                x += w + esp
                idx += 1
            y += 82
        self.chip_fuente(d, t, esc, trozo)

    def cierre(self, d, t, t0):
        e = self.est
        a = ease_out(clamp01((t - t0) / 0.5))
        d.rectangle([0, 0, W, H], fill=mezcla(e["bg0"], e["bg1"], 0.4))
        self.motivo(d, t)
        lado = mezcla(e["acento"], (0, 0, 0), 0.55)
        self.texto_3d(d, (MARGEN_X, 400), "Fuentes", F("bold", 124), e["acento"], lado, 22)
        y = 640
        for f in self.fuentes[:6] or ["Citadas en la descripción"]:
            self.texto_fade(d, (MARGEN_X, y), f, F("semi", 58), e["texto"], a)
            y += 84
        nota = "Narración con voz sintética (IA). Contenido revisado y aprobado por un editor humano."
        for k, ln in enumerate(ajustar_lineas(nota.split(), F("reg", 32), ANCHO_UTIL)):
            self.texto_fade(d, (MARGEN_X, 1240 + k * 44), " ".join(ln), F("reg", 32), e["texto"], a * 0.75)
        self.texto_fade(d, (MARGEN_X, 1400), MARCA, F("bold", 44), e["acento"], a)


# ------------------------------------------------------------------ FLUJO NUEVO (opcional, desactivado por defecto)
# Dos estilos de noticiero con la identidad de Noticias Nova (video/marca.json). Diseño propio, inspirado en las
# convenciones de los noticieros de televisión y en las ideas de Lemo-Opuscar (LemoLab): no se copió código,
# texto ni medidas de ese proyecto. Solo se activan con --flujo nuevo.
def cargar_marca():
    base = {"nombre": "NOVA NEWS", "lema": "", "colores": {"tinta": [11, 19, 43], "azul": [22, 48, 112], "papel": [244, 240, 230],
                                                           "acento": [255, 92, 56], "acento2": [255, 201, 71]}}
    try:
        j = json.loads((HERE / "marca.json").read_text(encoding="utf-8"))
        base["nombre"] = str(j.get("nombre", base["nombre"]))[:30]
        for k, v in (j.get("colores") or {}).items():
            if k in base["colores"] and isinstance(v, list) and len(v) == 3 and all(isinstance(x, int) and 0 <= x <= 255 for x in v):
                base["colores"][k] = v
    except (OSError, ValueError):
        pass
    return {"nombre": base["nombre"], "c": {k: tuple(v) for k, v in base["colores"].items()}}


MARCA_CFG = cargar_marca()
_C = MARCA_CFG["c"]
ESTILOS["noticiero"] = dict(bg0=_C["tinta"], bg1=_C["azul"], acento=_C["acento"], acento2=_C["acento2"], texto=_C["papel"], panel=_C["papel"], ptexto=_C["tinta"], claro=False, serif=False)
ESTILOS["titulares"] = dict(bg0=_C["tinta"], bg1=mezcla(_C["tinta"], _C["azul"], 0.7), acento=_C["acento"], acento2=_C["acento2"], texto=_C["papel"], panel=_C["tinta"], ptexto=_C["papel"], claro=False, serif=False)
ESTILOS_TODOS |= {"noticiero", "titulares"}
NUEVOS = {"noticiero", "titulares"}
MESES = ["ENE", "FEB", "MAR", "ABR", "MAY", "JUN", "JUL", "AGO", "SEP", "OCT", "NOV", "DIC"]


def placa_marca(d, x, y, h=72, tam=None):
    """Placa de marca (paralelogramo con barra de tinta). Es el logotipo: se dibuja en código, sin archivos externos."""
    nombre = MARCA_CFG["nombre"]
    f = F("bold", tam or int(h * 0.46))
    w = int(ancho(f, nombre) + h * 1.3)
    sk = int(h * 0.28)
    d.polygon([(x + sk, y), (x + w, y), (x + w - sk, y + h), (x, y + h)], fill=_C["acento"])
    d.polygon([(x + sk, y), (x + sk + int(h * 0.22), y), (x + int(h * 0.22), y + h), (x, y + h)], fill=_C["tinta"])
    d.polygon([(x + sk + int(h * 0.22), y), (x + sk + int(h * 0.32), y), (x + int(h * 0.32), y + h), (x + int(h * 0.22), y + h)], fill=_C["acento2"])
    d.text((x + int(h * 0.62) + sk // 2, y + h / 2 + 1), nombre, font=f, fill=_C["tinta"], anchor="lm")
    return w


def hoy_es():
    from datetime import datetime
    n = datetime.now()
    return f"{n.day} {MESES[n.month - 1]} {n.year}"


def resaltar(palabra):
    return bool(re.search(r"\d", palabra))


class EstudioTitulares(Estudio):
    """Titulares primero: subtítulos enormes que "golpean" pantalla, pensados para verse sin sonido."""
    PLACA = (0, 0, W, H)
    TRANSICION = "fundido"

    def __init__(self, *a, **k):
        super().__init__(*a, **k)
        for e in self.escenas:                      # trozos más cortos (3 a 4 palabras)
            e["trozos"] = trocear_subtitulos(e["voz"], e["ini"], e["voz_dur"], max_pal=4)

    def motivo(self, d, t):
        e = self.est
        for k in range(3):                          # tres filetes diagonales del color de marca, muy sutiles
            x = int(((t * 40) + k * 420) % (W + 400)) - 200
            d.polygon([(x, 0), (x + 40, 0), (x - 260, H), (x - 300, H)], fill=mezcla(e["bg1"], e["acento"], 0.07))

    def encabezado(self, d, t):
        w = placa_marca(d, MARGEN_X, 120, 70)
        d.text((MARGEN_X + w + 24, 156), self.tema_label.upper(), font=F("semi", 28), fill=mezcla(self.est["bg1"], self.est["texto"], 0.8), anchor="lm")

    def tratar_imagen(self, im):
        return ImageEnhance.Color(im).enhance(0.85)

    def dibujar_imagen(self, img, d, t, esc, texto):
        n = esc["n"]
        self.preparar_imagen(n)
        prog = clamp01((t - esc["ini"]) / max(0.5, esc["fin"] - esc["ini"]))
        foto = self.recorte_imagen(n, prog)
        negro = Image.new("RGB", (W, H), (0, 0, 0))
        img.paste(Image.blend(foto, negro, 0.58), (0, 0))
        self.encabezado(d, t)
        info = self.imagenes[n]
        f = F("semi", 24)
        txt = info["etiqueta"].upper()
        d.rounded_rectangle([MARGEN_X, 232, MARGEN_X + ancho(f, txt) + 30, 274], radius=10, fill=self.est["panel"])
        d.text((MARGEN_X + 15, 253), txt, font=f, fill=self.est["ptexto"], anchor="lm")
        self.kicker(d, t, esc, texto)
        fc = F("reg", 24)
        cred = ("Foto: " + info["credito"]) if info["tipo"] != "propia" else info["etiqueta"]
        while ancho(fc, cred) > ANCHO_UTIL and len(cred) > 10:
            cred = cred[:-2]
        d.text((MARGEN_X, 1436), cred, font=fc, fill=mezcla(self.est["bg1"], self.est["texto"], 0.8))

    def kicker(self, d, t, esc, texto):
        if not texto:
            return
        ip = self.info_pantalla(t, esc, texto)
        if not ip:
            return
        e = self.est
        a = ip["a"]
        if ip["kind"] == "cifra":
            ft = F("bold", 210 if ip["largo"] <= 4 else 160)
            con_trazo(d, (MARGEN_X, 330 + ip["dy"]), ip["txt"], ft, e["acento"], e["bg0"], 6)
        else:
            f = F("semi", 44)
            linea = ip["txt"].upper()
            while ancho(f, linea) > ANCHO_UTIL - 40 and len(linea) > 6:
                linea = linea[:-2]
            d.rectangle([MARGEN_X, 330, MARGEN_X + 12, 330 + 56], fill=e["acento"])
            self.texto_fade(d, (MARGEN_X + 30, 358 + ip["dy"] * 0.4), linea, f, e["texto"], a, "lm")

    def pantalla(self, d, t, esc, texto):
        self.kicker(d, t, esc, texto)

    def subtitulo(self, d, t, esc):
        e = self.est
        trozo = self.trozo_activo(t, esc)
        if not trozo:
            return
        local = clamp01((t - trozo["inicio"]) / 0.14)
        escala = 1 + 0.16 * (1 - ease_out(local))                      # el texto "golpea" la pantalla
        palabras = [p.upper() for p, _, _ in trozo["palabras"]]
        tam = int((112 if sum(len(p) for p in palabras) <= 22 else 92) * escala)
        f = F("bold", tam)
        lineas = ajustar_lineas(palabras, f, ANCHO_UTIL)
        alto_l = int(tam * 1.08)
        y = 1000 - (len(lineas) * alto_l) / 2
        idx = 0
        for ln in lineas:
            anchos = [ancho(f, p) for p in ln]
            esp = ancho(f, " ")
            x = MARGEN_X + (ANCHO_UTIL - (sum(anchos) + esp * (len(ln) - 1))) / 2
            for p, w in zip(ln, anchos):
                est = self.estado_palabra(trozo, idx, t)
                col = e["acento2"] if resaltar(p) else (e["texto"] if est >= 1 else mezcla(e["bg0"], e["texto"], 0.55))
                if est == 1 and not resaltar(p):
                    col = e["acento"]
                d.text((x, y), p, font=f, fill=col, stroke_width=7, stroke_fill=e["bg0"])
                x += w + esp
                idx += 1
            y += alto_l
        self.chip_fuente(d, t, esc, trozo)

    def chip_texto(self, d, activa, local):
        e = self.est
        f = F("semi", 28)
        txt = f"FUENTE: {activa[1]}".upper()
        w = int(ancho(f, txt) + 60)
        x = MARGEN_X - (1 - ease_out(local)) * 140
        d.polygon([(x + 14, 1390), (x + w, 1390), (x + w - 14, 1444), (x, 1444)], fill=e["acento"])
        d.text((x + 34, 1417), txt, font=f, fill=e["bg0"], anchor="lm")

    def pie(self, d, t):
        e = self.est
        pie_una_linea(self, d, mezcla(e["bg1"], e["texto"], 0.7), y=1470)
        barra_progreso(self, d, t, mezcla(e["bg1"], e["texto"], 0.2), e["acento"], y=1512)

    def cierre(self, d, t, t0):
        e = self.est
        a = ease_out(clamp01((t - t0) / 0.5))
        d.rectangle([0, 0, W, H], fill=e["bg0"])
        self.motivo(d, t)
        placa_marca(d, MARGEN_X, 330, 96)
        self.texto_fade(d, (MARGEN_X, 520), "FUENTES", F("bold", 100), e["texto"], a)
        y = 660
        for f in self.fuentes[:6] or ["Citadas en la descripción"]:
            d.rectangle([MARGEN_X, y + 10, MARGEN_X + 10, y + 56], fill=e["acento"])
            self.texto_fade(d, (MARGEN_X + 34, y), f, F("semi", 54), e["texto"], a)
            y += 80
        nota = "Narración con voz sintética (IA). Contenido revisado y aprobado por un editor humano."
        for k, ln in enumerate(ajustar_lineas(nota.split(), F("reg", 30), ANCHO_UTIL)):
            self.texto_fade(d, (MARGEN_X, 1260 + k * 42), " ".join(ln), F("reg", 30), e["texto"], a * 0.75)


class EstudioNoticiero(Estudio):
    """Paquete de noticiero: placa de marca, tarjeta con un dato por pantalla, pestaña de categoría y franja inferior."""
    PLACA = (MARGEN_X, 370, ANCHO_UTIL, 530)
    TRANSICION = "empuje"

    def motivo(self, d, t):
        e = self.est
        for k in range(5):
            x = int((k * 260 + t * 18) % (W + 200)) - 100
            d.rectangle([x, 0, x + 60, H], fill=mezcla(e["bg1"], e["acento"], 0.04))

    def encabezado(self, d, t):
        e = self.est
        placa_marca(d, MARGEN_X, 120, 70)
        f = F("reg", 26)
        d.text((W - MARGEN_X - 60, 155), hoy_es(), font=f, fill=mezcla(e["bg1"], e["texto"], 0.75), anchor="rm")

    def marco_despues(self, d, x, y, w, h):
        d.rectangle([x, y, x + w, y + 8], fill=self.est["acento"])

    def tarjeta(self, d, t, esc, texto):
        e = self.est
        info = self.info_pantalla(t, esc, texto)
        if not info:
            return
        x, y, w, h = MARGEN_X, 370 + int(info["dy"]), ANCHO_UTIL, 560
        d.rectangle([x, y, x + w, y + h], fill=mezcla(e["bg0"], e["bg1"], 0.5))
        d.rectangle([x, y, x + w, y + 8], fill=e["acento"])
        if info["kind"] == "cifra":
            ft = F("bold", 250 if info["largo"] <= 4 else 190)
            d.text((x + w / 2, y + h / 2), info["txt"], font=ft, fill=e["texto"], anchor="mm")
            d.rectangle([x + w / 2 - 90, y + h - 90, x + w / 2 + 90, y + h - 80], fill=e["acento"])
            return
        txt = ("“" + info["txt"] + "”") if info["kind"] == "cita" else info["txt"]
        fh = F("bold", 84 if len(txt) <= 26 else 66)
        lineas = ajustar_lineas(txt.split(), fh, w - 100, 5)
        total = len(lineas) * fh.size * 1.18
        yy = y + (h - total) / 2
        for ln in lineas:
            d.text((x + 50, yy), " ".join(ln), font=fh, fill=e["texto"])
            yy += fh.size * 1.18

    def pantalla(self, d, t, esc, texto):
        self.tarjeta(d, t, esc, texto)
        self._franja(d, t, esc)

    def dibujar_imagen(self, img, d, t, esc, texto):
        Estudio.dibujar_imagen(self, img, d, t, esc, "")
        self._franja(d, t, esc)

    def _texto_franja(self, idx):
        for j in range(idx, -1, -1):
            if self.escenas[j]["pantalla"]:
                return self.escenas[j]["pantalla"]
        return self.titulo

    def _franja(self, d, t, esc):
        e = self.est
        i = self.escenas.index(esc)
        # pestaña de categoría
        ft = F("bold", 28)
        etiqueta = self.tema_label.upper()
        wt = int(ancho(ft, etiqueta) + 50)
        d.rectangle([MARGEN_X, 1130, MARGEN_X + wt, 1178], fill=e["acento"])
        d.text((MARGEN_X + 25, 1154), etiqueta, font=ft, fill=e["bg0"], anchor="lm")
        # franja de papel con titular que "voltea" al cambiar de escena
        x0, y0, w, h = MARGEN_X, 1178, ANCHO_UTIL, 100
        franja = Image.new("RGB", (w, h), e["panel"])
        fd = ImageDraw.Draw(franja)
        fh = F("bold", 40)

        def linea(txt, dy):
            txt = re.sub(r"\s+", " ", txt)
            while ancho(fh, txt) > w - 150 and len(txt) > 6:
                txt = txt[:-2]
            fd.text((28, h / 2 + dy), txt, font=fh, fill=e["ptexto"], anchor="lm")
        p = clamp01((t - esc["ini"]) / 0.32)
        actual = self._texto_franja(i)
        if i > 0 and p < 1:
            linea(self._texto_franja(i - 1), -h * ease_out(p))
            linea(actual, h * (1 - ease_out(p)))
        else:
            linea(actual, 0)
        fd.rectangle([w - 100, 0, w, h], fill=e["bg0"])
        fd.text((w - 50, h / 2), "N", font=F("bold", 52), fill=e["acento"], anchor="mm")
        d._image.paste(franja, (x0, y0))
        f2 = F("reg", 26)
        if self.fuentes:
            txt = "FUENTE: " + " · ".join(self.fuentes)
            while ancho(f2, txt) > w and len(txt) > 12:
                txt = txt[:-2]
            d.text((x0 + w, y0 + h + 14), txt, font=f2, fill=mezcla(e["bg1"], e["texto"], 0.75), anchor="ra")

    def subtitulo(self, d, t, esc):
        e = self.est
        trozo = self.trozo_activo(t, esc)
        if not trozo:
            return
        f = F("semi", 48)
        pal = [p for p, _, _ in trozo["palabras"]]
        lineas = ajustar_lineas(pal, f, ANCHO_UTIL - 30)
        alto_l = 62
        y = 965 + (2 - min(2, len(lineas))) * alto_l / 2
        idx = 0
        for ln in lineas:
            anchos = [ancho(f, p) for p in ln]
            esp = ancho(f, " ")
            x = MARGEN_X + 15 + (ANCHO_UTIL - 30 - (sum(anchos) + esp * (len(ln) - 1))) / 2
            for p, w in zip(ln, anchos):
                est = self.estado_palabra(trozo, idx, t)
                col = e["texto"] if est == 2 else (e["acento2"] if est == 1 else mezcla(e["bg0"], e["texto"], 0.55))
                d.text((x, y), p, font=f, fill=col, stroke_width=3, stroke_fill=e["bg0"])
                x += w + esp
                idx += 1
            y += alto_l

    def chip_fuente(self, d, t, esc, trozo):
        return                                      # la fuente ya está en la franja

    def pie(self, d, t):
        e = self.est
        barra_progreso(self, d, t, mezcla(e["bg1"], e["texto"], 0.2), e["acento"], y=1512)

    def post(self, img, t):
        """Entrada del canal: la placa aparece grande y se disuelve (primer segundo y medio)."""
        if t >= 1.4:
            return img
        e = self.est
        a = 1 - ease_out(clamp01((t - 0.7) / 0.7))
        cubierta = Image.new("RGB", (W, H), e["bg0"])
        d = ImageDraw.Draw(cubierta)
        s = 1.0 + 0.25 * (1 - ease_out(clamp01(t / 0.5)))
        h = int(150 * s)
        wmarca = int(ancho(F("bold", int(h * 0.46)), MARCA_CFG["nombre"]) + h * 1.3)
        placa_marca(d, (W - wmarca) // 2, 800, h)
        return Image.blend(img, cubierta, a)

    def cierre(self, d, t, t0):
        e = self.est
        a = ease_out(clamp01((t - t0) / 0.5))
        d.rectangle([0, 0, W, H], fill=e["bg0"])
        self.motivo(d, t)
        placa_marca(d, MARGEN_X, 330, 96)
        d.rectangle([MARGEN_X, 520, MARGEN_X + 860, 528], fill=e["acento"])
        self.texto_fade(d, (MARGEN_X, 560), "Fuentes", F("bold", 96), e["texto"], a)
        y = 700
        for f in self.fuentes[:6] or ["Citadas en la descripción"]:
            self.texto_fade(d, (MARGEN_X, y), f, F("semi", 54), e["texto"], a)
            y += 80
        nota = "Narración con voz sintética (IA). Contenido revisado y aprobado por un editor humano."
        for k, ln in enumerate(ajustar_lineas(nota.split(), F("reg", 30), ANCHO_UTIL)):
            self.texto_fade(d, (MARGEN_X, 1260 + k * 42), " ".join(ln), F("reg", 30), e["texto"], a * 0.75)


CLASES = {"comic": EstudioComic, "manga": EstudioManga, "cine": EstudioCine, "tres_d": Estudio3D,
          "noticiero": EstudioNoticiero, "titulares": EstudioTitulares}

# Estilos "sobrios": los únicos permitidos cuando la noticia trata de víctimas, violencia, guerra o emergencias.
SOBRIOS = {"editorial", "cine", "institucional", "urgente", "global", "financiero"}
SENSIBLE = re.compile(r"(muert|falleci|victim|homicid|asesin|balacer|herid|ataque|guerra|bombard|misil|terror|secuestr|abuso|violaci|suicid|tragedi|incendio|terremoto|tsunami|sismo|accidente|naufrag|desaparecid)", re.I)

# Candidatos por tema; se rota según el título para que el canal no se vea repetitivo.
CANDIDATOS = {
    "eco": ["financiero", "tres_d", "comic", "editorial"], "tec": ["digital", "tres_d", "manga", "comic"],
    "pol": ["institucional", "cine", "editorial"], "soc": ["institucional", "editorial", "comic", "cine"],
    "mun": ["global", "cine", "editorial"], "amb": ["global", "cine", "tres_d"],
    "seg": ["urgente", "cine"], "dep": ["comic", "manga", "tres_d", "editorial"],
    "cul": ["comic", "manga", "editorial", "cine"], "gen": ["editorial", "cine", "comic", "tres_d", "manga"],
}


def es_sensible(g):
    texto = " ".join([g["titulo"], g["pendiente"]] + [e["voz"] for e in g["escenas"]])
    return g["tema"] in ("seg",) or bool(SENSIBLE.search(texto))


def elegir_estilo(g, forzado=None, flujo="actual"):
    """Devuelve (estilo, aviso). El flujo "actual" es el predeterminado y nunca usa los estilos del flujo nuevo."""
    sensible = es_sensible(g)
    semilla = int(hashlib.sha1(g["titulo"].encode()).hexdigest(), 16)
    if flujo == "nuevo":
        if forzado in NUEVOS:
            return forzado, ""
        opciones = ["noticiero"] if sensible else ["noticiero", "titulares"]
        aviso = "Flujo nuevo: solo existen los estilos 'noticiero' y 'titulares'." if forzado else ""
        return opciones[semilla % len(opciones)], aviso + (" Tema sensible: se usa el estilo sobrio 'noticiero'." if sensible else "")
    if forzado in NUEVOS:
        forzado = None
        aviso_nuevo = "Los estilos 'noticiero' y 'titulares' pertenecen al flujo nuevo (desactivado): usa --flujo nuevo. Se elige un estilo del flujo actual. "
    else:
        aviso_nuevo = ""
    if forzado and forzado in ESTILOS_TODOS:
        if sensible and forzado not in SOBRIOS:
            return "cine", f"Tema sensible: no se usa el estilo '{forzado}' (cómic/manga/3D son poco adecuados). Se usa 'cine'."
        return forzado, ""
    opciones = [o for o in CANDIDATOS.get(g["tema"], CANDIDATOS["gen"]) if o not in NUEVOS]
    if sensible:
        opciones = [o for o in opciones if o in SOBRIOS] or ["editorial"]
    return opciones[semilla % len(opciones)], aviso_nuevo + ("Tema sensible: solo estilos sobrios." if sensible else "")



# ------------------------------------------------------------------ salida
def srt_tiempo(s):
    ms = int(round(s * 1000))
    return f"{ms // 3600000:02d}:{ms // 60000 % 60:02d}:{ms // 1000 % 60:02d},{ms % 1000:03d}"


def escribir_srt(escenas, ruta):
    n, partes = 1, []
    for e in escenas:
        for c in e["trozos"]:
            texto = " ".join(p for p, _, _ in c["palabras"])
            partes.append(f"{n}\n{srt_tiempo(c['inicio'])} --> {srt_tiempo(c['fin'])}\n{texto}\n")
            n += 1
    Path(ruta).write_text("\n".join(partes), encoding="utf-8")


def mezclar_audio(escenas, total, ruta):
    import soundfile as sf
    sr = 24000
    pista = np.zeros(int(total * sr) + sr, dtype=np.float32)
    for e in escenas:
        datos, _ = sf.read(str(e["wav"]), dtype="float32")
        i = int(e["ini"] * sr)
        pista[i:i + len(datos)] += datos
    sf.write(str(ruta), pista, sr)


def renderizar(estudio, total_con_cierre, wav_final, salida_mp4, fps=FPS, limite_cuadros=None):
    n = int(math.ceil(total_con_cierre * fps))
    if limite_cuadros:
        n = min(n, limite_cuadros)
    cmd = ["ffmpeg", "-y", "-loglevel", "error", "-f", "rawvideo", "-pix_fmt", "rgb24", "-s", f"{W}x{H}", "-r", str(fps), "-i", "-",
           "-i", str(wav_final), "-c:v", "libx264", "-preset", "veryfast", "-crf", "21", "-profile:v", "high", "-pix_fmt", "yuv420p",
           "-c:a", "aac", "-b:a", "160k", "-ar", "44100", "-af", "loudnorm=I=-16:TP=-1.5:LRA=11,apad", "-t", f"{n / fps:.3f}",
           "-movflags", "+faststart", str(salida_mp4)]
    p = subprocess.Popen(cmd, stdin=subprocess.PIPE)
    t0 = time.time()
    for k in range(n):
        img = estudio.cuadro(k / fps)
        p.stdin.write(img.tobytes())
        if k and k % 150 == 0:
            print(f"  cuadro {k}/{n}  ({time.time() - t0:.0f}s)", flush=True)
    p.stdin.close()
    if p.wait() != 0:
        raise RuntimeError("FFmpeg falló al codificar el video")
    return n


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--entrada", help="archivo con el guion copiado del panel (o variable GUION)")
    ap.add_argument("--salida", default="salida")
    ap.add_argument("--voz", default="ef_dora")
    ap.add_argument("--velocidad", type=float, default=1.0)
    ap.add_argument("--estilo", help="forzar un estilo: " + ", ".join(sorted(ESTILOS_TODOS)))
    ap.add_argument("--imagenes", choices=["auto", "ninguna"], default="auto", help="auto: busca imágenes con licencia abierta; ninguna: solo las que indique el guion")
    ap.add_argument("--flujo", choices=["actual", "nuevo"], default="actual", help="actual (predeterminado) o nuevo (estilos noticiero y titulares)")
    ap.add_argument("--motor-voz", choices=["kokoro", "elevenlabs"], default="kokoro", help="kokoro (predeterminado, gratuito y con uso comercial) o elevenlabs (opcional)")
    ap.add_argument("--rehacer-voz", action="store_true")
    ap.add_argument("--solo-voz", action="store_true", help="solo genera el audio de cada escena")
    ap.add_argument("--max-cuadros", type=int, help="solo para pruebas")
    a = ap.parse_args()

    texto = Path(a.entrada).read_text(encoding="utf-8") if a.entrada else os.environ.get("GUION", "")
    if not texto.strip():
        sys.exit("No hay guion: usa --entrada archivo.txt o la variable GUION")
    g = leer_guion(texto)
    if not g["escenas"]:
        sys.exit("El guion no tiene escenas con VOZ. Copia el guion completo desde el panel.")
    salida = Path(a.salida)
    salida.mkdir(parents=True, exist_ok=True)

    tema_label = TEMAS.get(g["tema"], TEMAS["gen"])[1]
    estilo, aviso = elegir_estilo(g, a.estilo or g.get("estilo") or None, a.flujo)
    print(f"Guion: {len(g['escenas'])} escenas · tema {g['tema']} · estilo {estilo}" + (f" · {aviso}" if aviso else ""))

    print("1/4 Voz…")
    voces, voz_info = producir_voz(g, salida, a)
    if a.solo_voz:
        print("Voz lista:", [round(d, 1) for _, d in voces])
        return
    escenas, t_voz = armar_linea_de_tiempo(g, voces)
    total = t_voz + DURACION_CIERRE
    print(f"   narración {t_voz:.1f}s · video {total:.1f}s")

    print("2/4 Audio…")
    wav = salida / "trabajo" / "mezcla.wav"
    mezclar_audio(escenas, total, wav)
    escribir_srt(escenas, salida / "subtitulos.srt")

    print("3/4 Imágenes y codificación…")
    from imagenes import resolver_imagenes
    imgs = resolver_imagenes(g, escenas, salida / "trabajo", modo=a.imagenes)
    print(f"   imágenes en el video: {len(imgs)}" + ("" if imgs else " (se usa el diseño sin imagen)"))
    estudio = CLASES.get(estilo, Estudio)(g, escenas, total, estilo, tema_label)
    estudio.imagenes = imgs
    estudio.portada().convert("RGB").save(salida / "portada.jpg", quality=90)
    mp4 = salida / "video.mp4"
    n = renderizar(estudio, total, wav, mp4, limite_cuadros=a.max_cuadros)

    print("4/4 Metadatos…")
    sha = hashlib.sha256(mp4.read_bytes()).hexdigest()
    creditos = []
    for n in sorted(imgs):
        c = imgs[n]["credito"]
        if c and c not in creditos:
            creditos.append(c)
    desc = g["descripcion"] + (("\n\nImágenes: " + " | ".join(creditos)) if creditos else "")
    meta = {
        "titulo": g["titulo"], "descripcion": desc, "hashtags": g["hashtags"], "fuentes": g["fuentes"],
        "imagenes": [{"escena": n, **{k: v for k, v in imgs[n].items() if k != "ruta"}} for n in sorted(imgs)],
        "tema": g["tema"], "estilo": estilo, "variante": estudio.var, "aviso_estilo": aviso, "voz": a.voz, "duracion_s": round(total, 2), "cuadros": n,
        "palabras_narracion": sum(len(e["voz"].split()) for e in g["escenas"]),
        "flujo": a.flujo, "voz_info": voz_info,
        "titulo_publicacion": g["titulo"] + ((" | " + voz_info["atribucion_requerida"]) if voz_info.get("atribucion_requerida") else ""),
        "aviso_licencia": ("Voz de ElevenLabs sin licencia comercial: solo pruebas; no monetizar; citar 'elevenlabs.io' en el título." if voz_info.get("motor") == "elevenlabs" and not voz_info.get("licencia_comercial") else None),
        "sha256": sha, "creado": datetime.now(timezone.utc).isoformat(timespec="seconds"),
        "aviso_ia": "Narración con voz sintética (IA). Requiere aprobación editorial antes de publicar.",
    }
    (salida / "metadata.json").write_text(json.dumps(meta, ensure_ascii=False, indent=1), encoding="utf-8")
    manifiesto = {
        "titulo": g["titulo"], "fuentes": g["fuentes"], "tema": g["tema"], "estilo": estilo,
        "guion_original": texto.strip(),
        "escenas": [{"n": e["n"], "inicio_s": round(e["ini"], 2), "fin_s": round(e["fin"], 2), "voz": e["voz"], "pantalla": e["pantalla"],
                     "visual": e["visual"], "imagen": ({k: v for k, v in imgs[e["n"]].items() if k != "ruta"} if e["n"] in imgs else None)} for e in escenas],
        "flujo": a.flujo, "voz": voz_info,
        "recursos": {"voz": a.voz, "motor_de_voz": ("ElevenLabs" if voz_info["motor"] == "elevenlabs" else "Kokoro (ONNX, Apache 2.0)"), "tipografias": ["Inter", "Lora", "Poppins"], "musica": None, "imagenes": len(imgs)},
        "archivo": {"nombre": "video.mp4", "sha256": sha, "duracion_s": round(total, 2)},
        "revision": {"estado": "pendiente de revisión humana", "aprobado_por": None, "sha256_aprobado": None},
        "generado": meta["creado"],
    }
    (salida / "manifiesto.json").write_text(json.dumps(manifiesto, ensure_ascii=False, indent=1), encoding="utf-8")
    print("Listo:", mp4, f"({mp4.stat().st_size / 1e6:.1f} MB)")


if __name__ == "__main__":
    main()
