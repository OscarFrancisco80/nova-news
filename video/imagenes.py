#!/usr/bin/env python3
"""NOVA NEWS - Resolución de imágenes para las escenas del video.

Orden de prioridad por escena:
  1. Campo IMAGEN del guion: un archivo de la carpeta `imagenes/`, un enlace http(s) o un término de búsqueda.
  2. Búsqueda automática (modo "auto"): se detecta una institución o lugar en la narración y se busca en
     Wikimedia Commons, aceptando solo licencias que permiten uso comercial y modificación
     (dominio público, CC0, CC BY, CC BY-SA). Nunca CC NC ni ND.
Reglas editoriales:
  - Toda imagen que no sea una foto propia del hecho se rotula "Imagen referencial".
  - Se guarda autor, licencia y enlace de origen; sin esos datos una imagen de terceros no se usa.
  - No se buscan personas, solo instituciones y lugares.
  - Máximo 3 imágenes automáticas por video, para no saturar y para variar.
Si algo falla (sin red, sin resultados) el video sigue sin imagen: nunca se detiene por esto.
"""
import hashlib
import ipaddress
import json
import os
import re
import socket
import unicodedata
import urllib.parse
import urllib.request
from pathlib import Path

UA = "NovaNewsBot/0.9 (medio de noticias; uso editorial; contacto en el repositorio)"
COMMONS = "https://commons.wikimedia.org/w/api.php"
MAX_BYTES = 8_000_000
MAX_AUTO = 3
EXT_OK = {".jpg", ".jpeg", ".png", ".webp"}
LICENCIAS_OK = re.compile(r"^(public domain|pd\b|cc0|cc[- ]by(?![- ]n)|cc[- ]by[- ]sa)", re.I)
LICENCIA_PROHIBIDA = re.compile(r"(-nc|\bnc\b|-nd|\bnd\b|noncommercial|noderiv)", re.I)
PALABRAS_PERSONA = re.compile(r"(retrato|portrait|\bde pie\b|selfie|persona|presidente |ministr[oa] |senador|diputad)", re.I)

INSTITUCION = re.compile(
    r"(^|\s)(banco|ministerio|servicio|contralor[ií]a|senado|c[aá]mara|corte|tribunal|comisi[oó]n|instituto|universidad|fondo|"
    r"organizaci[oó]n|naciones unidas|uni[oó]n europea|gobierno|consejo|superintendencia|fiscal[ií]a|congreso|carabineros|"
    r"municipalidad|defensor[ií]a|palacio|la moneda|hospital|aeropuerto|metro|puerto|estadio)(\s|$)", re.I)
PATRON_ENTIDAD = re.compile(r"\b[A-ZÁÉÍÓÚÑ][\wáéíóúñ]+(?:\s+(?:(?:de|del|la|las|los|y|e)\s+)*[A-ZÁÉÍÓÚÑ][\wáéíóúñ]+)*")


def _norm(t):
    t = unicodedata.normalize("NFD", t.lower())
    return "".join(c for c in t if unicodedata.category(c) != "Mn")


def _host_seguro(url):
    """Evita descargar desde direcciones internas (SSRF)."""
    p = urllib.parse.urlparse(url)
    if p.scheme not in ("http", "https") or not p.hostname or p.username or p.password:
        return False
    try:
        for fam, _, _, _, sock in socket.getaddrinfo(p.hostname, None):
            ip = ipaddress.ip_address(sock[0])
            if not ip.is_global:
                return False
    except OSError:
        return False
    return True


def _get_json(url):
    req = urllib.request.Request(url, headers={"User-Agent": UA})
    with urllib.request.urlopen(req, timeout=20) as r:
        return json.loads(r.read().decode("utf-8"))


class _RedireccionPublica(urllib.request.HTTPRedirectHandler):
    def redirect_request(self, req, fp, code, msg, headers, newurl):
        if not _host_seguro(newurl):
            raise ValueError("redirección a dirección no permitida")
        return super().redirect_request(req, fp, code, msg, headers, newurl)


def _descargar(url, destino):
    if os.environ.get("NOVA_SIN_RED"):
        raise ValueError("modo sin red: no se descargan imágenes")
    if not _host_seguro(url):
        raise ValueError("dirección no permitida")
    req = urllib.request.Request(url, headers={"User-Agent": UA})
    with urllib.request.build_opener(_RedireccionPublica()).open(req, timeout=30) as r:
        tipo = r.headers.get("content-type", "")
        if not tipo.startswith("image/"):
            raise ValueError("no es una imagen")
        datos = r.read(MAX_BYTES + 1)
        if len(datos) > MAX_BYTES:
            raise ValueError("imagen demasiado pesada")
    Path(destino).write_bytes(datos)


def _sin_html(s):
    return re.sub(r"\s+", " ", re.sub(r"<[^>]+>", " ", s or "")).strip()


def entidad_de_escena(texto):
    """Primera institución o lugar nombrado en la narración (nunca personas)."""
    candidatos = []
    for m in PATRON_ENTIDAD.finditer(texto):
        e = re.sub(r"^(El|La|Los|Las|Un|Una)\s+", "", m.group(0)).strip()
        if 5 <= len(e) <= 60 and INSTITUCION.search(_norm(e)):
            candidatos.append(e)
    return candidatos[0] if candidatos else None


def buscar_commons(termino):
    """Devuelve dict con ruta de descarga y datos de licencia, o None."""
    params = {
        "action": "query", "format": "json", "generator": "search", "gsrnamespace": "6",
        "gsrsearch": f"{termino} filetype:bitmap", "gsrlimit": "10", "prop": "imageinfo",
        "iiprop": "url|size|mime|extmetadata", "iiurlwidth": "1200",
        "iiextmetadatafilter": "LicenseShortName|UsageTerms|Artist|Credit|Restrictions|AttributionRequired",
    }
    datos = _get_json(COMMONS + "?" + urllib.parse.urlencode(params))
    paginas = sorted((datos.get("query") or {}).get("pages", {}).values(), key=lambda p: p.get("index", 99))
    for p in paginas:
        info = (p.get("imageinfo") or [None])[0]
        if not info or info.get("mime") not in ("image/jpeg", "image/png"):
            continue
        if info.get("width", 0) < 900 or info.get("height", 0) < 500:
            continue
        meta = info.get("extmetadata") or {}
        lic = _sin_html((meta.get("LicenseShortName") or {}).get("value", ""))
        if not lic or LICENCIA_PROHIBIDA.search(lic) or not LICENCIAS_OK.search(lic):
            continue
        if _sin_html((meta.get("Restrictions") or {}).get("value", "")):
            continue                      # derechos de la personalidad, marcas u otras restricciones
        titulo = p.get("title", "")
        if PALABRAS_PERSONA.search(titulo):
            continue
        autor = _sin_html((meta.get("Artist") or {}).get("value", "")) or _sin_html((meta.get("Credit") or {}).get("value", ""))
        if not autor:
            continue                      # sin autor no se puede atribuir
        return {"titulo": titulo.replace("File:", "").strip(), "url_descarga": info.get("thumburl") or info.get("url"),
                "pagina": info.get("descriptionurl", ""), "autor": autor[:80], "licencia": lic}
    return None


def _guardar_info(base, ruta, tipo, etiqueta, credito, licencia="", autor="", origen="", termino=""):
    return {"ruta": str(ruta), "tipo": tipo, "etiqueta": etiqueta, "credito": credito, "licencia": licencia,
            "autor": autor, "origen": origen, "termino": termino}


def resolver_imagen_manual(valor, carpeta_local, trabajo):
    """IMAGEN: archivo | URL | URL | Autor | Licencia | término de búsqueda | ninguna"""
    partes = [x.strip() for x in valor.split("|")]
    ref = partes[0]
    if not ref or _norm(ref) in ("ninguna", "ninguno", "no", "-"):
        return "ninguna"
    if re.match(r"^https?://", ref):
        autor = partes[1] if len(partes) > 1 else ""
        lic = partes[2] if len(partes) > 2 else ""
        if not autor or not lic:
            raise ValueError("faltan autor y licencia (IMAGEN: URL | Autor | Licencia)")
        if LICENCIA_PROHIBIDA.search(lic) or not (LICENCIAS_OK.search(lic) or _norm(lic) in ("permiso comercial confirmado", "archivo propio")):
            raise ValueError("licencia de imagen no confirmada")
        destino = trabajo / ("img_" + hashlib.sha1(ref.encode()).hexdigest()[:10] + ".img")
        _descargar(ref, destino)
        return _guardar_info(None, destino, "editor", "Foto: " + autor, f"{autor} · {lic}".strip(" ·"), lic, autor, ref)
    base = Path(carpeta_local).resolve()
    arch = (base / ref).resolve()
    if arch.suffix.lower() in EXT_OK and not arch.is_relative_to(base):
        raise ValueError("la imagen local debe estar dentro de la carpeta autorizada")
    if arch.suffix.lower() in EXT_OK and arch.is_file():
        cred = ""
        cj = Path(carpeta_local) / "creditos.json"
        if cj.exists():
            try:
                cred = json.loads(cj.read_text(encoding="utf-8")).get(ref, "")
            except ValueError:
                pass
        return _guardar_info(None, arch, "propia", "Foto: " + (cred or "archivo propio"), cred or "Archivo propio del medio", origen=str(arch))
    return ("buscar", ref)


def resolver_imagenes(g, escenas, trabajo, modo="auto", carpeta_local=None, log=print):
    """Devuelve {n_escena: info}. Nunca lanza excepciones por fallos de red o de búsqueda."""
    trabajo = Path(trabajo)
    trabajo.mkdir(parents=True, exist_ok=True)
    carpeta_local = Path(carpeta_local or os.environ.get("NOVA_IMAGENES", Path(__file__).resolve().parent.parent / "imagenes"))
    sin_red = bool(os.environ.get("NOVA_SIN_RED"))
    resultado, usados, auto = {}, set(), 0
    for e in escenas:
        n = e["n"]
        pedido = (e.get("imagen") or "").strip()
        try:
            if pedido and _norm(pedido.split(":", 1)[0]) == "grafica":
                from nova_studio_graficas import generar
                resultado[n] = generar(e, trabajo, pedido.partition(":")[2])
                continue
            if pedido:
                r = resolver_imagen_manual(pedido, carpeta_local, trabajo)
                if r == "ninguna":
                    continue
                if isinstance(r, tuple):                      # término de búsqueda escrito por el editor
                    if sin_red or modo == "ninguna":
                        continue
                    r = _por_busqueda(r[1], trabajo, usados)
                if r:
                    resultado[n] = r
                continue
            if modo != "auto" or sin_red or auto >= MAX_AUTO:
                continue
            termino = entidad_de_escena(e["voz"] + " " + e.get("pantalla", ""))
            if not termino or termino in usados:
                continue
            r = _por_busqueda(termino, trabajo, usados)
            if r:
                resultado[n] = r
                auto += 1
        except Exception as exc:                                 # el video no se detiene por una imagen
            log(f"   imagen de la escena {n}: omitida ({str(exc)[:90]})")
    if os.environ.get("NOVA_GRAFICAS_FALLBACK") == "1":
        from nova_studio_graficas import generar, concepto
        conceptos_usados = {x["termino"] for x in resultado.values() if x.get("origen") == "nova_studio_graficas"}
        for e in escenas:
            pedido = (e.get("imagen") or "").strip()
            if e["n"] in resultado or _norm(pedido) in ("ninguna", "ninguno", "no", "-"):
                continue
            try:
                tema = concepto(e)
                if tema in conceptos_usados:
                    continue
                resultado[e["n"]] = generar(e, trabajo, tema)
                conceptos_usados.add(tema)
            except Exception as exc:
                log(f"   gráfica conceptual de escena {e['n']}: omitida ({str(exc)[:90]})")
    return resultado


def _por_busqueda(termino, trabajo, usados):
    hit = buscar_commons(termino)
    if not hit:
        return None
    destino = trabajo / ("img_" + hashlib.sha1(hit["url_descarga"].encode()).hexdigest()[:10] + ".img")
    _descargar(hit["url_descarga"], destino)
    usados.add(termino)
    cred = f"{hit['autor']} · {hit['licencia']} · Wikimedia Commons"
    return _guardar_info(None, destino, "referencial", "Imagen referencial", cred, hit["licencia"], hit["autor"], hit["pagina"], termino)
