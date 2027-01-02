"""Índice abierto: mide los temas SIN depender de xAI ni de ninguna clave.

Dos señales públicas, cada una en escala 0-100:
  - Bluesky: percentil del engagement de hoy frente a los últimos 90 días del
    MISMO tema (bluesky_history.json).
  - Prensa: cuántas de las cabeceras consultadas llevan el tema en portada.
Índice = media de las señales disponibles. No sustituye al valor de X ni se
mezcla con él: se publica aparte y con su propia fecha.

Uso:  py -3 medir_abierto.py     (lo llama bluesky_monitor.py al terminar)
"""
import html
import json
import os
import re
import unicodedata
import urllib.request
from concurrent.futures import ThreadPoolExecutor
from datetime import datetime, timezone
from xml.etree import ElementTree as ET

AQUI = os.path.dirname(os.path.abspath(__file__))
SALIDA = os.path.join(AQUI, "abierto.json")

MEDIOS = [
    ("elDiario.es", "https://www.eldiario.es/rss/"),
    ("El País", "https://feeds.elpais.com/mrss-s/pages/ep/site/elpais.com/portada"),
    ("ABC", "https://www.abc.es/rss/feeds/abc_EspanaEspana.xml"),
    ("El Mundo", "https://e00-elmundo.uecdn.es/rss/espana.xml"),
    ("OKDiario", "https://okdiario.com/feed"),
    ("The Objective", "https://theobjective.com/feed/"),
]

# Palabras completas, sin tildes. Las mismas para todos los medios.
CLAVES = {
    "acampada-sol": ["acampada", "sindicato de inquilinas", "puerta del sol"],
    "sanchismo": ["sanchismo", "pedro sanchez", "sanchez", "cerdan", "koldo", "abalos"],
    "inmigracion": ["inmigracion", "inmigrantes", "migrantes", "menas", "pateras", "cayucos"],
    "okupacion": ["okupacion", "okupas", "okupa", "desalojo", "desahucio"],
    "independentismo": ["independentismo", "independentista", "independentistas", "puigdemont", "proces", "amnistia"],
    "memoria": ["memoria historica", "memoria democratica", "franquismo", "franco", "guerra civil"],
    "feminismo": ["feminismo", "feminista", "feministas", "8m"],
    "woke": ["woke", "wokismo"],
    "cultura-cancelacion": ["cancelacion", "censura", "boicot"],
    "ley-trans": ["ley trans", "trans", "transgenero"],
    "elecciones": ["elecciones", "electoral", "investidura", "escanos", "urnas"],
    "espana-vaciada": ["espana vaciada", "despoblacion", "mundo rural"],
    "facha": ["facha", "fachas", "ultraderecha", "extrema derecha"],
}
MIN_DIAS = 14  # con menos historial, el percentil no significa nada


def normal(t):
    t = unicodedata.normalize("NFD", html.unescape(re.sub(r"<[^>]+>", "", t or "")).lower())
    return re.sub(r"\s+", " ", "".join(c for c in t if unicodedata.category(c) != "Mn")).strip()


PATRONES = {k: re.compile(r"(?<!\w)(?:" + "|".join(map(re.escape, v)) + r")(?!\w)") for k, v in CLAVES.items()}


def titulares(medio):
    """[(titular, url)] de un medio, o None si el canal falla."""
    try:
        pet = urllib.request.Request(medio[1], headers={"User-Agent": "gc-monitor/2.0 (+https://guerracultural.es)"})
        with urllib.request.urlopen(pet, timeout=25) as r:
            raiz = ET.fromstring(r.read())
    except Exception as exc:  # un medio caído no debe tumbar la medición
        print(f"    ! {medio[0]}: {exc}")
        return None
    return [(html.unescape(it.findtext("title") or "").strip(), (it.findtext("link") or "").strip())
            for it in raiz.iter("item")][:60]


def percentil(valor, previos):
    """0-100: qué parte de los días previos queda por debajo (los empates cuentan la mitad)."""
    menos = sum(v < valor for v in previos)
    igual = sum(v == valor for v in previos)
    return round(100 * (menos + igual / 2) / len(previos))


def senal_bluesky(tema, dias, hoy):
    serie = {d: v[tema] for d, v in dias.items() if tema in v}
    previos = [v for d, v in serie.items() if d != hoy]
    if hoy not in serie or len(previos) < MIN_DIAS:
        return None
    return percentil(serie[hoy], previos)


def calcular(dias, hoy, prensa):
    """prensa: {medio: [(titular, url)] | None}"""
    vivos = {m: t for m, t in prensa.items() if t}
    temas = {}
    for tema, patron in PATRONES.items():
        bsky = senal_bluesky(tema, dias, hoy)
        medios = pr = None
        if len(vivos) >= 3:  # con uno o dos medios la señal estaría sesgada
            medios = sorted(m for m, ts in vivos.items() if any(patron.search(normal(t)) for t, _ in ts))
            pr = round(100 * len(medios) / len(vivos))
        senales = [s for s in (bsky, pr) if s is not None]
        temas[tema] = {"indice": round(sum(senales) / len(senales)) if senales else None,
                       "bluesky": bsky, "prensa": pr, "medios": medios or []}
    return {"medios_ok": sorted(vivos), "medios_error": sorted(set(prensa) - set(vivos)), "temas": temas}


def main():
    with open(os.path.join(AQUI, "bluesky_history.json"), encoding="utf-8") as f:
        dias = json.load(f).get("dias", {})
    ahora = datetime.now(timezone.utc).astimezone()
    with ThreadPoolExecutor(6) as ex:
        prensa = dict(zip((m for m, _ in MEDIOS), ex.map(titulares, MEDIOS)))
    datos = {"generado": ahora.isoformat(timespec="seconds"), **calcular(dias, ahora.strftime("%Y-%m-%d"), prensa)}
    medidos = sum(t["indice"] is not None for t in datos["temas"].values())
    if not medidos:
        print("Índice abierto: sin ninguna señal; se conserva el anterior")
        return
    with open(SALIDA + ".tmp", "w", encoding="utf-8") as f:
        json.dump(datos, f, ensure_ascii=False, indent=1)
    os.replace(SALIDA + ".tmp", SALIDA)
    print(f"Índice abierto: {medidos}/{len(PATRONES)} temas | medios {len(datos['medios_ok'])}/{len(MEDIOS)}")


if __name__ == "__main__":
    main()
