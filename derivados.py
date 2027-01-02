"""Todo lo que sale de data.json + history.json sin volver a medir nada:

  history_full.json  todos los snapshots (history.json solo guarda 12)
  frescura.json      último día en que se midió de verdad cada tema en X
  eventos.json       archivo de noticias con fecha, para marcar las curvas
  boletines.json     un resumen por semana ISO  ->  feed.xml
  temas/<id>.html    página propia de cada tema  ->  sitemap.xml

Uso:  py -3 derivados.py        (lo llama bluesky_monitor.py al terminar)
      py -3 derivados.py --git  (primera vez: reconstruye desde todo el git)
"""
import html
import json
import os
import re
import subprocess
import sys
from datetime import date, datetime, timedelta, timezone
from email.utils import format_datetime

AQUI = os.path.dirname(os.path.abspath(__file__))
WEB = "https://guerracultural.es/"
MES = {m: i for i, m in enumerate("ene feb mar abr may jun jul ago sep oct nov dic".split(), 1)}
PUBLICABLES = ["abierto.json", "history_full.json", "frescura.json", "eventos.json", "boletines.json",
               "feed.xml", "sitemap.xml", "temas"]


def leer(nombre, defecto):
    try:
        with open(os.path.join(AQUI, nombre), encoding="utf-8") as f:
            return json.load(f)
    except (OSError, ValueError):
        return defecto


def escribir(nombre, texto):
    ruta = os.path.join(AQUI, nombre)
    os.makedirs(os.path.dirname(ruta), exist_ok=True)
    with open(ruta + ".tmp", "w", encoding="utf-8", newline="\n") as f:
        f.write(texto)
    os.replace(ruta + ".tmp", ruta)


def guardar(nombre, datos):
    escribir(nombre, json.dumps(datos, ensure_ascii=False, indent=1))


def git(*a):
    return subprocess.run(["git", *a], cwd=AQUI, capture_output=True, text=True, encoding="utf-8").stdout


def fecha_de(texto):
    """'29 dic 2026' / '30-31 jul 2026' -> ISO (primer día). Sin día concreto -> None."""
    m = re.match(r"\s*(\d{1,2})(?:\s*[-–/]\s*\d{1,2})?\s+([a-záé]{3})[a-z]*\.?\s+(\d{4})", (texto or "").lower())
    if not m or m[2] not in MES:
        return None
    try:
        return date(int(m[3]), MES[m[2]], int(m[1])).isoformat()
    except ValueError:
        return None


def normal(t):
    return re.sub(r"[^a-z]", "", t.lower().translate(str.maketrans("áéíóúüñ", "aeiouun")))


ALIAS = {
    "acampada-sol": ["acampada", "vivienda", "inquilinas"], "sanchismo": ["sanchismo", "uco", "psoe"],
    "inmigracion": ["inmigracion", "menas", "ceuta", "canarias"], "okupacion": ["okupacion"],
    "independentismo": ["independentismo", "proces", "cataluna", "junts"], "memoria": ["memoria"],
    "feminismo": ["feminismo"], "woke": ["wok"], "cultura-cancelacion": ["cancelacion"], "ley-trans": ["leytrans"],
    "elecciones": ["elecciones", "investidura"], "espana-vaciada": ["espanavaciada", "despoblacion"], "facha": ["facha"],
}


def temas_de(tags):
    tt = [normal(t) for t in tags or []]
    return [k for k, al in ALIAS.items() if any(a in t for a in al for t in tt)]


def incorporar(data, hist, full, fresca, eventos):
    """Añade a los acumulados lo que traiga una versión de data.json / history.json."""
    for s in hist or []:
        if s.get("date") and s.get("topics"):
            full[s["date"][:10]] = {"date": s["date"], "topics": [
                {"id": t.get("id"), "intensity": t.get("intensity"), "momentumDir": t.get("momentumDir")} for t in s["topics"]]}
    meta = (data or {}).get("meta") or {}
    dia, viejos = (meta.get("generated_at") or "")[:10], set(meta.get("stale_topics") or [])
    for t in (data or {}).get("topics", []):
        if dia and t.get("id") not in viejos and dia > fresca.get(t["id"], ""):
            fresca[t["id"]] = dia
    for n in (data or {}).get("news", []):
        f = fecha_de(n.get("date"))
        if f and n.get("title") and n["title"] not in eventos:
            eventos[n["title"]] = {"fecha": f, "titulo": n["title"], "fuente": n.get("source", ""), "temas": temas_de(n.get("tags"))}


def boletin(full, eventos, nombres):
    """Resumen de la última semana con medición: compara con el snapshot de ~7 días antes."""
    dias = sorted(full)
    if len(dias) < 2:
        return None
    ult = dias[-1]
    tope = (date.fromisoformat(ult) - timedelta(days=6)).isoformat()
    previos = [d for d in dias if d <= tope]
    if not previos:
        return None
    ant = previos[-1]
    a = {t["id"]: t["intensity"] for t in full[ant]["topics"]}
    filas = [{"id": t["id"], "nombre": nombres.get(t["id"], t["id"]), "intensidad": t["intensity"], "cambio": t["intensity"] - a[t["id"]]}
             for t in full[ult]["topics"] if t["id"] in a]
    anyo, sem, _ = date.fromisoformat(ult).isocalendar()
    noticias = sorted((e for e in eventos.values() if ant < e["fecha"] <= ult), key=lambda e: e["fecha"], reverse=True)[:8]
    return {"semana": f"{anyo}-W{sem:02d}", "desde": ant, "hasta": ult, "temas": sorted(filas, key=lambda f: -f["intensidad"]), "noticias": noticias}


def feed(boletines):
    items = []
    for b in sorted(boletines.values(), key=lambda b: b["hasta"], reverse=True)[:20]:
        mov = sorted((t for t in b["temas"] if t["cambio"]), key=lambda t: -abs(t["cambio"]))[:3]
        txt = "Más intensos: " + ", ".join(f"{t['nombre']} ({t['intensidad']})" for t in b["temas"][:3]) + "."
        if mov:
            txt += " Mayores cambios: " + ", ".join(f"{t['nombre']} {t['cambio']:+d}" for t in mov) + "."
        url = f"{WEB}semana.html?s={b['semana']}"
        pub = format_datetime(datetime.fromisoformat(b["hasta"]).replace(hour=9, tzinfo=timezone.utc))
        items.append(f"<item><title>Semana del {b['desde']} al {b['hasta']}</title><link>{url}</link><guid>{url}</guid>"
                     f"<pubDate>{pub}</pubDate><description>{html.escape(txt)}</description></item>")
    return ('<?xml version="1.0" encoding="UTF-8"?>\n<rss version="2.0"><channel><title>Termómetro de la Guerra Cultural</title>'
            f"<link>{WEB}</link><description>Resumen semanal del debate en X</description><language>es</language>\n"
            + "\n".join(items) + "\n</channel></rss>\n")


def pagina_tema(t):
    e = lambda s: html.escape(str(s or ""), quote=True)
    desc = f"Cómo evoluciona el debate sobre {t['name']} en X y Bluesky: intensidad, historial y noticias."
    return f"""<!DOCTYPE html>
<html lang="es">
<head>
<meta charset="UTF-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>{e(t['name'])} — Termómetro de la Guerra Cultural</title>
<meta name="description" content="{e(desc)}">
<link rel="canonical" href="{WEB}temas/{e(t['id'])}.html">
<meta property="og:title" content="{e(t['name'])} — Termómetro de la Guerra Cultural">
<meta property="og:description" content="{e(desc)}">
<link rel="stylesheet" href="../gc.css">
</head>
<body data-base="../" data-pagina="tema" data-tema="{e(t['id'])}">
<nav class="nav" id="nav"></nav>
<main>
<h1>{e(t['name'])}</h1>
<p class="lead">{e(t.get('summary'))}</p>
<div class="datos" id="datos"></div>
<section><h2>Evolución</h2><div class="grafico"><canvas id="grafico"></canvas></div><p class="nota" id="notaGrafico"></p></section>
<section><h2>Noticias archivadas</h2><ul class="lista" id="noticias"></ul></section>
</main>
<footer id="pie"></footer>
<script src="../vendor/chart.umd.min.js"></script>
<script src="../gc.js"></script>
</body>
</html>
"""


def main():
    full = {s["date"][:10]: s for s in leer("history_full.json", [])}
    fresca = leer("frescura.json", {})
    eventos = {e["titulo"]: e for e in leer("eventos.json", [])}
    if "--git" in sys.argv:
        for h in git("log", "--reverse", "--format=%H", "--", "data.json", "history.json").split():
            par = []
            for f in ("data.json", "history.json"):
                try:
                    par.append(json.loads(git("show", f"{h}:{f}")))
                except ValueError:
                    par.append(None)
            incorporar(par[0], par[1], full, fresca, eventos)
    data = leer("data.json", {})
    incorporar(data, leer("history.json", []), full, fresca, eventos)
    topics = data.get("topics", [])
    if not topics:
        print("derivados: data.json sin temas; no se toca nada")
        return
    guardar("history_full.json", [full[d] for d in sorted(full)])
    guardar("frescura.json", {t["id"]: fresca.get(t["id"]) for t in topics})
    guardar("eventos.json", sorted(eventos.values(), key=lambda e: e["fecha"]))

    boletines = {b["semana"]: b for b in leer("boletines.json", [])}
    nombres = {t["id"]: t["name"] for t in topics}
    cortes = sorted(full) if "--git" in sys.argv else [max(full)] if full else []
    for c in cortes:  # el último corte de cada semana es el que queda
        b = boletin({d: s for d, s in full.items() if d <= c}, eventos, nombres)
        if b:
            boletines[b["semana"]] = b
    guardar("boletines.json", sorted(boletines.values(), key=lambda b: b["semana"]))
    escribir("feed.xml", feed(boletines))

    for t in topics:
        escribir(f"temas/{t['id']}.html", pagina_tema(t))
    hoy = (data.get("meta", {}).get("generated_at") or datetime.now().isoformat())[:10]
    paginas = ["", "evolucion.html", "semana.html", "bluesky.html", "comparativa.html", "elecciones.html", "metodologia.html"]
    paginas += [f"temas/{t['id']}.html" for t in topics]
    escribir("sitemap.xml", '<?xml version="1.0" encoding="UTF-8"?>\n<urlset xmlns="http://www.sitemaps.org/schemas/sitemap/0.9">\n'
             + "".join(f"  <url><loc>{WEB}{p}</loc><lastmod>{hoy}</lastmod></url>\n" for p in paginas) + "</urlset>\n")
    # Se dejan preparados para que entren en el siguiente commit del cron
    git("add", "--", *[p for p in PUBLICABLES if os.path.exists(os.path.join(AQUI, p))])
    print(f"derivados: {len(full)} snapshots | {len(eventos)} noticias | {len(topics)} páginas de tema")


if __name__ == "__main__":
    main()
