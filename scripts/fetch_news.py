#!/usr/bin/env python3
"""NOVA NEWS - Fase 1: monitor de noticias por RSS.

Lee feeds.json, descarga los feeds, elimina duplicados y agrupa titulares
parecidos en "eventos" (varias fuentes sobre el mismo hecho). Guarda:
  data/news.json    todas las noticias (14 dias)
  data/events.json  eventos agrupados, con la lista de fuentes
  data/status.json  si cada feed respondio o fallo
Solo guarda titular, enlace, fuente, fecha y un resumen corto. No copia articulos.
"""
import hashlib
import json
import re
import socket
import sys
import unicodedata
from datetime import datetime, timedelta, timezone
from html import unescape
from pathlib import Path
from urllib.parse import parse_qsl, urlencode, urlsplit, urlunsplit

import feedparser

ROOT = Path(__file__).resolve().parent.parent
DATA = ROOT / "data"
UA = "NovaNewsBot/0.1 (lector RSS personal; respeta terminos de uso)"
RETENTION_DAYS = 14
WINDOW_HOURS = 48
SIM_THRESHOLD = 0.5
SUMMARY_MAX = 280
STOPWORDS = set(
    "para como pero sobre entre desde hasta tras ante bajo segun sera seran fue fueron "
    "esta este estos estas esto sus sus mas menos muy tambien donde cuando quien cual "
    "con sin por los las del una unos unas que the and".split()
)

socket.setdefaulttimeout(25)


def now_utc():
    return datetime.now(timezone.utc)


def iso(dt):
    return dt.astimezone(timezone.utc).isoformat(timespec="seconds")


def clean_text(html):
    text = re.sub(r"<[^>]+>", " ", html or "")
    return re.sub(r"\s+", " ", unescape(text)).strip()


def canonical_link(url):
    parts = urlsplit(url.strip())
    query = [(k, v) for k, v in parse_qsl(parts.query)
             if not k.lower().startswith(("utm_", "fbclid", "gclid"))]
    return urlunsplit((parts.scheme, parts.netloc.lower(), parts.path.rstrip("/"),
                       urlencode(query), ""))


def tokens(title):
    t = unicodedata.normalize("NFD", title.lower())
    t = "".join(c for c in t if unicodedata.category(c) != "Mn")
    words = re.findall(r"[a-z0-9]+", t)
    return {w for w in words if len(w) > 3 and w not in STOPWORDS}


def similarity(a, b):
    if not a or not b:
        return 0.0
    return len(a & b) / len(a | b)


def load_json(path, default):
    try:
        return json.loads(path.read_text(encoding="utf-8"))
    except (FileNotFoundError, json.JSONDecodeError):
        return default


def entry_date(entry, fallback):
    for key in ("published_parsed", "updated_parsed"):
        value = entry.get(key)
        if value:
            return datetime(*value[:6], tzinfo=timezone.utc)
    return fallback


def main():
    DATA.mkdir(exist_ok=True)
    feeds = load_json(ROOT / "feeds.json", {}).get("feeds", [])
    store = load_json(DATA / "news.json", {"items": []})
    items = store.get("items", [])
    known = {i["id"] for i in items}
    fetched_at = now_utc()
    status = {}
    new_count = 0

    for feed in feeds:
        fid = feed["id"]
        try:
            parsed = feedparser.parse(feed["url"], agent=UA)
            code = parsed.get("status")
            if code and code >= 400:
                raise RuntimeError(f"HTTP {code}")
            if not parsed.entries:
                raise RuntimeError("feed vacio o formato no reconocido")
        except Exception as exc:  # un feed caido no debe detener a los demas
            status[fid] = {"ok": False, "error": str(exc)[:200], "checked": iso(fetched_at)}
            print(f"[FALLO] {fid}: {exc}", file=sys.stderr)
            continue

        added = 0
        for entry in parsed.entries:
            link = entry.get("link")
            title = clean_text(entry.get("title"))
            if not link or not title:
                continue
            link = canonical_link(link)
            item_id = hashlib.sha1(link.encode()).hexdigest()[:16]
            if item_id in known:
                continue
            known.add(item_id)
            items.append({
                "id": item_id,
                "feed": fid,
                "fuente": feed["nombre"],
                "ambito": feed.get("ambito", ""),
                "tema": feed.get("tema", ""),
                "titulo": title,
                "enlace": link,
                "resumen": clean_text(entry.get("summary"))[:SUMMARY_MAX],
                "publicada": iso(entry_date(entry, fetched_at)),
                "detectada": iso(fetched_at),
            })
            added += 1
        new_count += added
        status[fid] = {"ok": True, "entries": len(parsed.entries), "nuevas": added,
                       "checked": iso(fetched_at)}
        print(f"[OK] {fid}: {added} nuevas")

    # Retencion
    limit = fetched_at - timedelta(days=RETENTION_DAYS)
    items = [i for i in items if datetime.fromisoformat(i["publicada"]) >= limit]
    items.sort(key=lambda i: i["publicada"])

    # Agrupar en eventos: titulares parecidos, de fuentes distintas, en ventana de 48 h
    clusters = []  # {tokens, items}
    window = timedelta(hours=WINDOW_HOURS)
    for item in items:
        t = tokens(item["titulo"])
        when = datetime.fromisoformat(item["publicada"])
        best, best_sim = None, 0.0
        for c in clusters:
            if when - c["last"] > window:
                continue
            s = similarity(t, c["tokens"])
            if s > best_sim:
                best, best_sim = c, s
        if best and best_sim >= SIM_THRESHOLD:
            best["items"].append(item)
            best["tokens"] |= t
            best["last"] = when
        else:
            clusters.append({"tokens": t, "items": [item], "last": when})

    events = []
    for c in clusters:
        fuentes = sorted({i["fuente"] for i in c["items"]})
        first = min(c["items"], key=lambda i: i["publicada"])
        events.append({
            "evento_id": first["id"],
            "titulo": first["titulo"],
            "ambito": first["ambito"],
            "tema": first["tema"],
            "primera_publicacion": first["publicada"],
            "ultima_publicacion": iso(c["last"]),
            "n_fuentes": len(fuentes),
            "fuentes": fuentes,
            "enlaces": [{"fuente": i["fuente"], "titulo": i["titulo"], "enlace": i["enlace"],
                         "publicada": i["publicada"]} for i in c["items"]],
        })
    events.sort(key=lambda e: (e["n_fuentes"], e["ultima_publicacion"]), reverse=True)

    (DATA / "news.json").write_text(
        json.dumps({"actualizado": iso(fetched_at), "items": items}, ensure_ascii=False, indent=1),
        encoding="utf-8")
    (DATA / "events.json").write_text(
        json.dumps({"actualizado": iso(fetched_at), "eventos": events}, ensure_ascii=False, indent=1),
        encoding="utf-8")
    (DATA / "status.json").write_text(
        json.dumps({"actualizado": iso(fetched_at), "feeds": status}, ensure_ascii=False, indent=1),
        encoding="utf-8")
    print(f"Listo: {new_count} nuevas, {len(items)} guardadas, {len(events)} eventos.")
    if not any(s["ok"] for s in status.values()):
        sys.exit(1)  # todos fallaron: que el workflow lo marque como error


if __name__ == "__main__":
    main()
