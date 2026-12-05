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
from PIL import Image, ImageDraw, ImageFont

W, H, FPS = 1080, 1920, 30
HERE = Path(__file__).resolve().parent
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
}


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
    arch = {"bold": "Inter-Bold.otf", "semi": "Inter-SemiBold.otf", "reg": "Inter-Regular.otf"}[nombre]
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
    r"(?<![A-Za-zÁÉÍÓÚÑáéíóúñ])(ESCENA\s*\d+(?:\s*\([^)]*\))?|(?:TÍTULO|TITULO|PORTADA|GANCHOS|VOZ|PANTALLA|VISUAL|PENDIENTE|DESCRIPCIÓN|DESCRIPCION|HASHTAGS|FUENTES|TEMA)\s*:)"
)


def leer_guion(texto):
    texto = texto.replace("\r", "")
    marcas = list(ETIQUETAS.finditer(texto))
    g = {"titulo": "", "portada": "", "ganchos": "", "escenas": [], "pendiente": "", "descripcion": "", "hashtags": "", "fuentes": [], "tema": "gen"}
    esc = None
    for i, m in enumerate(marcas):
        fin = marcas[i + 1].start() if i + 1 < len(marcas) else len(texto)
        et = m.group(1).upper().rstrip(":").strip()
        cont = re.sub(r"\s+", " ", texto[m.end():fin]).strip()
        if et.startswith("ESCENA"):
            num = int(re.search(r"\d+", et).group())
            tiempo = re.search(r"\(([^)]*)\)", et)
            esc = {"n": num, "tiempo": tiempo.group(1) if tiempo else "", "voz": "", "pantalla": "", "visual": ""}
            g["escenas"].append(esc)
        elif et in ("VOZ", "PANTALLA", "VISUAL"):
            if esc is not None:
                esc[et.lower()] = cont
        else:
            esc = None
            clave = {"TÍTULO": "titulo", "TITULO": "titulo", "PORTADA": "portada", "GANCHOS": "ganchos", "PENDIENTE": "pendiente",
                     "DESCRIPCIÓN": "descripcion", "DESCRIPCION": "descripcion", "HASHTAGS": "hashtags", "FUENTES": "fuentes", "TEMA": "tema"}[et]
            if clave == "fuentes":
                g["fuentes"] = [x.strip() for x in re.split(r"[,;·]", cont) if x.strip()]
            elif clave == "tema":
                g["tema"] = cont.lower().split()[0] if cont else "gen"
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


# ------------------------------------------------------------------ línea de tiempo
def trocear_subtitulos(texto, inicio, dur):
    """Cortes de unas 5 palabras, respetando puntuación; el tiempo se reparte por letras."""
    palabras = texto.split()
    trozos, actual = [], []
    for p in palabras:
        actual.append(p)
        fin_frase = re.search(r"[.!?…]$", p)
        pausa = re.search(r"[,;:]$", p)
        if len(actual) >= 6 or fin_frase or (pausa and len(actual) >= 3):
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
        self.est = ESTILOS[estilo_nombre]
        self.estilo = estilo_nombre
        self.tema_label = tema_label
        self.fuentes = g["fuentes"]
        self.bg = self._fondo()
        self.titulo = re.sub(r"\s+", " ", g["titulo"]).strip()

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
    def cuadro(self, t):
        t_voz_fin = self.escenas[-1]["fin"]
        img = self.bg.copy()
        d = ImageDraw.Draw(img)
        if t >= t_voz_fin:
            self.cierre(d, t, t_voz_fin)
            return img
        self.motivo(d, t)
        self.encabezado(d, t)
        i = max(0, next((k for k, s in enumerate(self.escenas) if s["ini"] <= t < s["fin"]), len(self.escenas) - 1))
        esc = self.escenas[i]
        self.pantalla(d, t, esc, pantalla_de_escena(self.escenas, i))
        self.subtitulo(d, t, esc)
        self.pie(d, t)
        return img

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
    ap.add_argument("--estilo", help="forzar un estilo: " + ", ".join(ESTILOS))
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

    estilo, tema_label = TEMAS.get(g["tema"], TEMAS["gen"])
    if a.estilo:
        estilo = a.estilo
    print(f"Guion: {len(g['escenas'])} escenas · tema {g['tema']} · estilo {estilo}")

    print("1/4 Voz…")
    voces = sintetizar(g, salida, a.voz, a.velocidad, a.rehacer_voz)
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
    estudio = Estudio(g, escenas, total, estilo, tema_label)
    estudio.portada().convert("RGB").save(salida / "portada.jpg", quality=90)
    mp4 = salida / "video.mp4"
    n = renderizar(estudio, total, wav, mp4, limite_cuadros=a.max_cuadros)

    print("4/4 Metadatos…")
    sha = hashlib.sha256(mp4.read_bytes()).hexdigest()
    meta = {
        "titulo": g["titulo"], "descripcion": g["descripcion"], "hashtags": g["hashtags"], "fuentes": g["fuentes"],
        "tema": g["tema"], "estilo": estilo, "voz": a.voz, "duracion_s": round(total, 2), "cuadros": n,
        "palabras_narracion": sum(len(e["voz"].split()) for e in g["escenas"]),
        "sha256": sha, "creado": datetime.now(timezone.utc).isoformat(timespec="seconds"),
        "aviso_ia": "Narración con voz sintética (IA). Requiere aprobación editorial antes de publicar.",
    }
    (salida / "metadata.json").write_text(json.dumps(meta, ensure_ascii=False, indent=1), encoding="utf-8")
    print("Listo:", mp4, f"({mp4.stat().st_size / 1e6:.1f} MB)")


if __name__ == "__main__":
    main()
