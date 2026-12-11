#!/usr/bin/env python3
"""Mueve al repositorio de archivo las Versiones archivadas desde la página Videos
(borradores con nombre «Archivado: …»). Borra el original solo si la copia quedó idéntica."""
import os
import sys
import tempfile

import requests

ORIGEN = os.environ["GITHUB_REPOSITORY"]
DESTINO = os.environ["ARCHIVO_REPO"]
API = "https://api.github.com"
H = {"Authorization": f"Bearer {os.environ['ARCHIVO_TOKEN']}", "Accept": "application/vnd.github+json"}


def releases(repo):
    pagina = 1
    while True:
        r = requests.get(f"{API}/repos/{repo}/releases", headers=H, params={"per_page": 100, "page": pagina}, timeout=60)
        r.raise_for_status()
        if not r.json():
            return
        yield from r.json()
        pagina += 1


def tamanos(rel):
    return {a["name"]: a["size"] for a in rel.get("assets", [])}


def mover(rel, existentes):
    nuevo = existentes.get(rel["tag_name"])
    if not nuevo:
        r = requests.post(f"{API}/repos/{DESTINO}/releases", headers=H, timeout=60, json={
            "tag_name": rel["tag_name"], "name": rel["name"], "body": rel.get("body") or "",
            "draft": False, "prerelease": False, "make_latest": "false"})
        r.raise_for_status()
        nuevo = r.json()
    ya = tamanos(nuevo)
    for a in rel.get("assets", []):
        if ya.get(a["name"]) == a["size"]:
            continue
        with tempfile.NamedTemporaryFile() as tmp:
            with requests.get(a["url"], headers={**H, "Accept": "application/octet-stream"}, stream=True, timeout=600) as d:
                d.raise_for_status()
                for trozo in d.iter_content(1 << 20):
                    tmp.write(trozo)
            tmp.flush()
            tmp.seek(0)
            r = requests.post(nuevo["upload_url"].split("{")[0], params={"name": a["name"]}, data=tmp, timeout=1800,
                              headers={**H, "Content-Type": a.get("content_type") or "application/octet-stream",
                                       "Content-Length": str(a["size"])})
            r.raise_for_status()
    r = requests.get(f"{API}/repos/{DESTINO}/releases/{nuevo['id']}", headers=H, timeout=60)
    r.raise_for_status()
    copia = tamanos(r.json())
    if any(copia.get(n) != t for n, t in tamanos(rel).items()):
        raise RuntimeError("la copia no coincide con el original; no se borra nada")
    requests.delete(f"{API}/repos/{ORIGEN}/releases/{rel['id']}", headers=H, timeout=60).raise_for_status()


def main():
    existentes = {r["tag_name"]: r for r in releases(DESTINO)}
    errores = 0
    for rel in list(releases(ORIGEN)):
        if not (rel.get("draft") and (rel.get("name") or "").startswith("Archivado:")):
            continue
        try:
            mover(rel, existentes)
            print("Archivado:", rel["name"])
        except Exception as e:
            errores += 1
            print("ERROR con", rel["name"], "→", e)
    sys.exit(1 if errores else 0)


if __name__ == "__main__":
    main()
