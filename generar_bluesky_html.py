"""Genera bluesky.html con la misma estructura y estilo que el dashboard de X.

Reutiliza el <style> y el menu de index.html para que las dos paginas sean
identicas en aspecto, y pinta los datos de bluesky.json: KPIs, evolucion,
tarjetas por tema (con el post mas fuerte y los usuarios que mas hablan) y
directorio de cuentas.

Uso:  py -3 generar_bluesky_html.py
"""
import io
import json
import os
import re

AQUI = os.path.dirname(os.path.abspath(__file__))
INDEX = os.path.join(AQUI, "index.html")
DATOS = os.path.join(AQUI, "bluesky.json")
HIST = os.path.join(AQUI, "bluesky_history.json")
SALIDA = os.path.join(AQUI, "bluesky.html")

# id del tema -> nombre y emoji, identicos a los del dashboard de X
TEMAS_UI = {
    "sanchismo": ("Sanchismo", "\U0001F451"),
    "inmigracion": ("Inmigración", "\U0001F6A7"),
    "okupacion": ("Okupación", "\U0001F3E0"),
    "independentismo": ("Independentismo / Procés", "\U0001F5FA\uFE0F"),
    "memoria": ("Memoria Histórica", "\U0001F4DC"),
    "feminismo": ("Feminismo Radical", "\u26A1"),
    "woke": ("Wokismo / Ideología Woke", "\U0001F33F"),
    "cultura-cancelacion": ("Cultura de la Cancelación", "\U0001F507"),
    "ley-trans": ("Ley Trans", "\u26A7\uFE0F"),
    "elecciones": ("Elecciones", "\U0001F5F3\uFE0F"),
    "espana-vaciada": ("España Vaciada", "\U0001F3D8\uFE0F"),
    "facha": ("Facha / Insulto Político", "\U0001F5E3\uFE0F"),
}


def esc(t):
    return (
        str(t if t is not None else "")
        .replace("&", "&amp;")
        .replace("<", "&lt;")
        .replace(">", "&gt;")
        .replace('"', "&quot;")
    )


def mil(n):
    try:
        return f"{int(n):,}".replace(",", ".")
    except (TypeError, ValueError):
        return "0"


def leer_json(ruta, defecto):
    try:
        with io.open(ruta, encoding="utf-8") as f:
            return json.load(f)
    except (OSError, ValueError):
        return defecto


def extraer(patron, texto, defecto=""):
    m = re.search(patron, texto, re.S)
    return m.group(0) if m else defecto


def main():
    html_index = io.open(INDEX, encoding="utf-8").read()
    datos = leer_json(DATOS, {})
    hist = leer_json(HIST, {})

    # Cabecera compartida (marca + menu) copiada de index.html, marcando Bluesky
    nav = extraer(r'<header class="gc-bar">.*?</header>', html_index)
    nav = re.sub(r'\s*class="aqui"(\s*aria-current="page")?', "", nav)
    nav = nav.replace('data-p="bluesky">', 'data-p="bluesky" class="aqui" aria-current="page">')
    temas = datos.get("temas", {})
    meta = datos.get("meta", {})
    ranking = datos.get("ranking", [])
    directorio = datos.get("directorio", [])
    dias = (hist.get("meta", {}) or {}).get("dias", 0)

    max_eng = max([r.get("engagement", 0) for r in ranking] or [1])

    # ---- filas del ranking (barras, igual que el bloque comparativo) ----
    filas = []
    for i, r in enumerate(ranking, 1):
        tid = r.get("id")
        nombre, emoji = TEMAS_UI.get(tid, (tid, ""))
        pct = round(100.0 * r.get("engagement", 0) / max_eng, 1)
        filas.append(
            '<div class="gc-tema"><div class="gc-fila"><span class="gc-nombre">'
            f'{i}. {emoji} {esc(nombre)}</span>'
            f'<span class="gc-valor">{r.get("engagement", 0):,}</span></div>'.replace(",", ".")
            + '<div class="gc-pista"><div class="gc-relleno" style="width:'
            + f'{pct}%"></div></div>'
            + f'<div class="gc-sub">{r.get("posts", 0)} posts · media {r.get("engagement_medio", 0)} por post</div></div>'
        )

    # ---- tarjetas por tema ----
    tarjetas = []
    for r in ranking:
        tid = r.get("id")
        v = temas.get(tid, {})
        nombre, emoji = TEMAS_UI.get(tid, (tid, ""))
        top = v.get("top") or None
        aut = v.get("autores", [])[:6]
        bloques_aut = []
        a_max = max([a.get("engagement", 0) for a in aut] or [1])
        for a in aut:
            w = round(100.0 * a.get("engagement", 0) / a_max, 1)
            bloques_aut.append(
                '<div class="gc-autor">'
                f'<div class="gc-autor-cab"><b>@{esc(a.get("handle",""))}</b>'
                f'<span class="gc-autor-eng">{a.get("engagement",0):,} eng · {a.get("posts",0)} posts</span></div>'
                .replace(",", ".")
                + f'<div class="gc-pista"><div class="gc-relleno gc-naranja" style="width:{w}%"></div></div>'
                + (f'<div class="gc-autor-ej">"{esc(a.get("ejemplo","")[:150])}"</div>' if a.get("ejemplo") else "")
                + "</div>"
            )
        tarjeta = [
            f'<article class="gc-card">',
            f'<h4>{emoji} {esc(nombre)}</h4>',
            f'<div class="gc-kpis"><span><b>{v.get("engagement",0):,}</b> engagement</span>'
            f'<span><b>{v.get("posts",0)}</b> posts</span>'
            f'<span><b>{v.get("likes",0):,}</b> me gusta</span>'
            f'<span><b>{v.get("reposts",0):,}</b> reposts</span></div>'.replace(",", "."),
            f'<p class="gc-consulta">Búsqueda: <code>{esc(v.get("consulta",""))}</code> · media {v.get("engagement_medio",0)} por post</p>',
        ]
        if top:
            tarjeta.append(
                '<div class="gc-top"><div class="gc-top-cab">'
                f'<b>@{esc(top.get("autor",""))}</b>'
                f'<span>{top.get("likes",0):,} me gusta · {top.get("reposts",0)} reposts</span></div>'
                .replace(",", ".")
                + f'<p>"{esc(top.get("texto",""))}"</p></div>'
            )
        if bloques_aut:
            tarjeta.append('<h5>Quiénes hablan más de este tema</h5>' + "".join(bloques_aut))
        tarjeta.append("</article>")
        tarjetas.append("".join(tarjeta))

    # ---- directorio ----
    filas_dir = []
    for a in directorio:
        temas_txt = ", ".join(TEMAS_UI.get(t, (t, ""))[0] for t in a.get("temas", []))
        filas_dir.append(
            '<div class="gc-cuenta">'
            f'<div class="gc-cuenta-cab"><b>@{esc(a.get("handle",""))}</b>'
            f'<span>{a.get("engagement",0):,} eng</span></div>'.replace(",", ".")
            + (f'<div class="gc-cuenta-nombre">{esc(a.get("nombre",""))}</div>' if a.get("nombre") else "")
            + f'<div class="gc-cuenta-meta">{a.get("posts",0)} posts · {a.get("likes",0):,} me gusta</div>'.replace(",", ".")
            + f'<div class="gc-cuenta-temas">{esc(temas_txt)}</div></div>'
        )

    if dias >= 2:
        aviso_hist = (
            f'<p class="gc-aviso">Llevamos <b>{dias}</b> días de datos de Bluesky. '
            'Cada mañana se añade una medición; la comparación diaria con X está en «X frente a Bluesky».</p>'
        )
    else:
        aviso_hist = (
            '<p class="gc-aviso">La serie de Bluesky acaba de empezar: cada mañana se añade una medición '
            'y en una semana se podrá ver la evolución.</p>'
        )

    etiquetas = json.dumps([TEMAS_UI.get(r.get("id"), (r.get("id"), ""))[0].split(" /")[0] for r in ranking], ensure_ascii=False)
    valores = json.dumps([r.get("engagement", 0) for r in ranking])

    html = f"""<!DOCTYPE html>
<html lang="es">
<head>
<meta charset="UTF-8">
<meta name="viewport" content="width=device-width, initial-scale=1.0">
<title>Bluesky — Termómetro de la Guerra Cultural</title>
<meta name="description" content="Los mismos temas de la guerra cultural española medidos en Bluesky: engagement, posts más fuertes y cuentas que más hablan.">
<link rel="canonical" href="https://guerracultural.es/bluesky.html">
<link rel="stylesheet" href="assets/gc.css">
<script src="vendor/chart.umd.min.js" defer></script>
</head>
<body>
{nav}
<main>
  <section class="gc-hero">
    <div class="gc-wrap">
      <h1>Cómo se vive el debate en Bluesky</h1>
      <p class="gc-lead">Los mismos 12 temas que en X, medidos por engagement en Bluesky.</p>
      <p class="gc-stamp">Actualizado {esc(meta.get('generated_at',''))}</p>
      <p class="gc-note" style="margin-top:1rem">Los volúmenes de Bluesky y de X no se suman: son poblaciones distintas. Lo comparable son las posiciones relativas de cada tema dentro de cada red.</p>
    </div>
  </section>

  <section class="gc-section"><div class="gc-wrap">
    <div class="gc-kpis">
      <div><b>{mil(meta.get('total_engagement',0))}</b><span>engagement total</span></div>
      <div><b>{mil(meta.get('total_posts',0))}</b><span>posts analizados</span></div>
      <div><b>{mil(meta.get('total_likes',0))}</b><span>me gusta</span></div>
      <div><b>{mil(meta.get('total_reposts',0))}</b><span>reposts</span></div>
      <div><b>{meta.get('cuentas_unicas',0)}</b><span>cuentas únicas</span></div>
      <div><b>{meta.get('temas_ok',0)}</b><span>temas medidos</span></div>
    </div>
  </div></section>

  <section class="gc-section"><div class="gc-wrap">
    <header><h2>Ranking por engagement</h2><p>Suma de me gusta y reposts (un repost pesa el doble).</p></header>
    <div class="gc-two">
      <div class="gc-panel">{''.join(filas)}</div>
      <div class="gc-panel"><div class="gc-chart"><canvas id="gcChart" role="img" aria-label="Engagement por tema en Bluesky"></canvas></div></div>
    </div>
  </div></section>

  <section class="gc-section"><div class="gc-wrap">
    <header><h2>Evolución</h2></header>
    {aviso_hist}
  </div></section>

  <section class="gc-section"><div class="gc-wrap">
    <header><h2>Tema a tema</h2><p>El post más fuerte de cada tema y quién habla más de él.</p></header>
    <div class="gc-grid">{''.join(tarjetas)}</div>
  </div></section>

  <section class="gc-section"><div class="gc-wrap">
    <header><h2>Cuentas que más hablan de estos temas</h2></header>
    <div class="gc-cuentas">{''.join(filas_dir)}</div>
  </div></section>
</main>
<footer class="gc-footer"><div class="gc-wrap">
  <p class="gc-trace">Datos: {esc(meta.get('fuente',''))} · Actualizado: {esc(meta.get('generated_at',''))} · {esc(meta.get('nota',''))}</p>
</div></footer>
<script>
  window.addEventListener('load', function () {{
    const ctx = document.getElementById('gcChart');
    if (!ctx || typeof Chart === 'undefined') return;
    const css = function (n) {{ return getComputedStyle(document.documentElement).getPropertyValue(n).trim(); }};
    new Chart(ctx, {{
      type: 'bar',
      data: {{
        labels: {etiquetas},
        datasets: [{{ label: 'Engagement', data: {valores}, backgroundColor: css('--bsky'), borderRadius: 4 }}]
      }},
      options: {{
        indexAxis: 'y',
        responsive: true, maintainAspectRatio: false,
        plugins: {{ legend: {{ display: false }} }},
        scales: {{
          x: {{ beginAtZero: true, grid: {{ color: css('--rule') }}, ticks: {{ color: css('--muted') }} }},
          y: {{ grid: {{ display: false }}, ticks: {{ autoSkip: false, color: css('--ink-2') }} }}
        }}
      }}
    }});
  }});
</script>
</body>
</html>
"""

    tmp = SALIDA + ".tmp"
    with io.open(tmp, "w", encoding="utf-8", newline="") as f:
        f.write(html)
    os.replace(tmp, SALIDA)
    print(f"Generado: {SALIDA} ({len(html)} bytes)")
    print(f"  temas: {len(ranking)} | autores por tema: {len(temas.get('okupacion',{}).get('autores',[]))} | directorio: {len(directorio)} | dias historial: {dias}")


if __name__ == "__main__":
    main()
