#!/usr/bin/env python3
"""NOVA NEWS - Voz opcional con ElevenLabs (desactivada por defecto).

Seguridad
  - La clave se lee SOLO de la variable de entorno ELEVENLABS_API_KEY. Nunca se escribe en archivos, logs ni mensajes.
  - Las llamadas se hacen desde el trabajo de GitHub Actions (backend), nunca desde el navegador ni desde el panel.

Plan gratuito (lo que dice ElevenLabs, verificado el 7-dic-2026)
  - 10.000 créditos al mes, sin tarjeta, con acceso a la API.
  - SIN licencia comercial y con atribución obligatoria ("elevenlabs.io" en el título al publicar).
  Por eso, con plan gratuito o plan desconocido, el módulo se niega a trabajar salvo que quien ejecuta lo acepte
  expresamente (ELEVENLABS_ACEPTO_NO_COMERCIAL=si). Ese audio no debe usarse en contenido monetizado.

Cualquier fallo (clave, cuota, plan, red, servicio) levanta ErrorEleven y el estudio continúa con la voz Kokoro.
No usa librerías nuevas: solo la biblioteca estándar y numpy.
"""
import json
import os
import urllib.error
import urllib.parse
import urllib.request

import numpy as np

API = "https://api.elevenlabs.io"
SR = 24000
MODELO_POR_DEFECTO = "eleven_flash_v2_5"      # modelo económico (0,5 crédito por carácter) y multilingüe
VOZ_POR_DEFECTO = "21m00Tcm4TlvDq8ikWAM"      # voz predefinida de ElevenLabs; se puede cambiar con ELEVENLABS_VOICE_ID
PLANES_COMERCIALES = {"starter", "creator", "pro", "scale", "business", "enterprise", "growing_business"}


class ErrorEleven(Exception):
    """Error controlado. `tipo` ayuda a mostrar un mensaje claro: clave, cuota, plan, licencia, red, servicio."""

    def __init__(self, tipo, mensaje):
        super().__init__(mensaje)
        self.tipo = tipo
        self.mensaje = mensaje


def clave():
    return os.environ.get("ELEVENLABS_API_KEY", "").strip()


def _peticion(metodo, ruta, clave_api, cuerpo=None, timeout=60):
    datos = json.dumps(cuerpo).encode("utf-8") if cuerpo is not None else None
    req = urllib.request.Request(API + ruta, data=datos, method=metodo, headers={
        "xi-api-key": clave_api, "Content-Type": "application/json", "Accept": "*/*",
        "User-Agent": "NovaNewsBot/1.0 (backend de produccion)"})
    try:
        with urllib.request.urlopen(req, timeout=timeout) as r:
            return r.read()
    except urllib.error.HTTPError as e:
        detalle = ""
        try:
            j = json.loads(e.read().decode("utf-8", "replace"))
            d = j.get("detail", j)
            detalle = (d.get("status") or d.get("message") or "") if isinstance(d, dict) else str(d)
        except Exception:
            pass
        raise _traducir(e.code, str(detalle)) from None
    except (urllib.error.URLError, TimeoutError, OSError):
        raise ErrorEleven("red", "No se pudo conectar con ElevenLabs (red o servicio caído).") from None


def _traducir(codigo, detalle):
    d = detalle.lower()
    if "quota" in d or "credit" in d:
        return ErrorEleven("cuota", "Se agotó la cuota gratuita de ElevenLabs de este mes.")
    if codigo == 401 and ("invalid_api_key" in d or "api key" in d or not d):
        return ErrorEleven("clave", "La clave de ElevenLabs no es válida o fue revocada.")
    if "permission" in d:
        return ErrorEleven("clave", "La clave de ElevenLabs no tiene permisos suficientes.")
    if codigo in (402, 403) or "paid" in d or "payment" in d:
        return ErrorEleven("plan", "Esa función o voz de ElevenLabs requiere un plan de pago.")
    if codigo == 429:
        return ErrorEleven("limite", "ElevenLabs limitó las solicitudes (demasiadas a la vez). Reintenta más tarde.")
    if codigo >= 500:
        return ErrorEleven("servicio", "ElevenLabs no está disponible en este momento.")
    return ErrorEleven("servicio", f"ElevenLabs respondió con un error ({codigo}).")


def suscripcion(clave_api):
    """Devuelve (plan, creditos_restantes) o (None, None) si la clave no puede leer la suscripción."""
    try:
        j = json.loads(_peticion("GET", "/v1/user/subscription", clave_api, timeout=20))
    except ErrorEleven as e:
        if e.tipo in ("cuota", "clave") and "permisos" not in e.mensaje:
            raise
        return None, None
    except ValueError:
        return None, None
    restantes = None
    if "character_limit" in j and "character_count" in j:
        restantes = j["character_limit"] - j["character_count"]
    return str(j.get("tier", "")).lower() or None, restantes


def costo_creditos(caracteres, modelo):
    return int(caracteres * (0.5 if ("flash" in modelo or "turbo" in modelo) else 1.0))


def preparar(textos, modelo=None, log=print):
    """Comprueba clave, plan, licencia y cuota ANTES de gastar nada. Devuelve un dict con los datos de la voz."""
    api = clave()
    if not api:
        raise ErrorEleven("clave", "Falta el secreto ELEVENLABS_API_KEY (ver docs/ELEVENLABS_Y_FLUJO_NUEVO.md).")
    modelo = modelo or os.environ.get("ELEVENLABS_MODEL", "").strip() or MODELO_POR_DEFECTO
    plan, restantes = suscripcion(api)
    comercial = plan in PLANES_COMERCIALES
    if not comercial:
        if os.environ.get("ELEVENLABS_ACEPTO_NO_COMERCIAL", "").strip().lower() not in ("si", "sí", "true", "1"):
            raise ErrorEleven("licencia", "El plan gratuito de ElevenLabs no tiene licencia comercial: su audio no puede usarse en "
                                          "contenido monetizado y exige citar 'elevenlabs.io' en el título. Para probar igualmente, "
                                          "marca la casilla de aceptación al ejecutar. Se usa la voz Kokoro.")
        log("   AVISO: voz de ElevenLabs sin licencia comercial: solo para pruebas, no monetizar.")
    necesarios = costo_creditos(sum(len(t) for t in textos), modelo)
    if restantes is not None and necesarios > restantes:
        raise ErrorEleven("cuota", f"Este video necesita unos {necesarios} créditos y solo quedan {restantes} este mes.")
    return {"clave": api, "modelo": modelo, "plan": plan or "desconocido", "comercial": comercial,
            "voz_id": os.environ.get("ELEVENLABS_VOICE_ID", VOZ_POR_DEFECTO).strip() or VOZ_POR_DEFECTO,
            "creditos_estimados": necesarios, "restantes": restantes}


def sintetizar(texto, cfg):
    """Un texto -> audio mono float32 a 24 kHz (el mismo formato que usa Kokoro)."""
    cuerpo = {"text": texto, "model_id": cfg["modelo"], "language_code": "es",
              "voice_settings": {"stability": 0.5, "similarity_boost": 0.75}}
    ruta = f"/v1/text-to-speech/{urllib.parse.quote(cfg['voz_id'])}?output_format=pcm_24000"
    try:
        crudo = _peticion("POST", ruta, cfg["clave"], cuerpo)
    except ErrorEleven as e:
        if e.tipo == "servicio" and "(422)" in e.mensaje:          # algún modelo no admite language_code: reintento sin él
            cuerpo.pop("language_code")
            crudo = _peticion("POST", ruta, cfg["clave"], cuerpo)
        else:
            raise
    if len(crudo) < 2000:
        raise ErrorEleven("servicio", "ElevenLabs devolvió un audio vacío o incompleto.")
    return np.frombuffer(crudo[: len(crudo) // 2 * 2], dtype="<i2").astype(np.float32) / 32768.0
