'use strict';
/* Páginas de apoyo: evolución, tema y semana. Solo leen JSON; nunca escriben. */
const BASE = document.body.dataset.base || '', PAG = document.body.dataset.pagina;
const $ = s => document.querySelector(s);
const el = (t, txt, cls) => { const e = document.createElement(t); if (txt != null) e.textContent = txt; if (cls) e.className = cls; return e; };
const json = f => fetch(BASE + f, {cache: 'no-store'}).then(r => { if (!r.ok) throw new Error(f); return r.json(); });
const opc = (f, d) => json(f).catch(() => d);
const fecha = (iso, o = {day: 'numeric', month: 'short', year: 'numeric'}) => new Date(iso.slice(0, 10) + 'T12:00:00').toLocaleDateString('es-ES', o);
const signo = n => n > 0 ? '+' + n : n < 0 ? '−' + -n : '=';
const COLORES = ['#8fb8ff', '#ff9500', '#45d480', '#f472b6', '#facc15'];

const NAV = [['index.html', 'Dashboard X'], ['evolucion.html', 'Evolución'], ['semana.html', 'Semana'], ['bluesky.html', 'Bluesky'], ['comparativa.html', 'X vs Bluesky'], ['elecciones.html', 'Elecciones'], ['metodologia.html', 'Cómo se mide']];
$('#nav').append(...NAV.map(([h, t]) => { const a = el('a', t); a.href = BASE + h; if (location.pathname.endsWith('/' + h)) a.setAttribute('aria-current', 'page'); return a; }));
$('#pie').textContent = 'Refleja el debate en redes, no la opinión de la población. No es una encuesta.';

// Líneas verticales con las noticias archivadas
const marcas = {id: 'marcas', afterDatasetsDraw(c, _, o) {
  if (!o.eventos) return;
  const {ctx, chartArea: a, scales: {x}} = c;
  ctx.save(); ctx.strokeStyle = 'rgba(255,149,0,.45)'; ctx.fillStyle = '#ff9500'; ctx.setLineDash([3, 4]); ctx.font = '11px system-ui';
  o.eventos.forEach((e, i) => { const px = x.getPixelForValue(e.i); ctx.beginPath(); ctx.moveTo(px, a.top + 14); ctx.lineTo(px, a.bottom); ctx.stroke(); ctx.fillText(i + 1, px - 3, a.top + 10); });
  ctx.restore();
}};

function serie(fuente, id, full, bsky) {
  if (fuente === 'x') return Object.fromEntries(full.map(s => [s.date.slice(0, 10), (s.topics.find(t => t.id === id) || {}).intensity]).filter(p => p[1] != null));
  return Object.fromEntries(Object.entries(bsky.dias || {}).filter(([, v]) => id in v).map(([d, v]) => [d, v[id]]));
}
let chart;
function dibujar(ids, nombres, fuente, full, bsky, eventos, desde) {
  const s = ids.map(id => serie(fuente, id, full, bsky));
  // Un punto por día real: los huecos sin medición se ven como huecos en el eje
  const con = [...new Set(s.flatMap(Object.keys))].filter(d => d >= desde).sort(), dias = [];
  if (con.length) for (let d = new Date(con[0] + 'T12:00:00Z'), f = con[con.length - 1]; d.toISOString().slice(0, 10) <= f; d.setUTCDate(d.getUTCDate() + 1)) dias.push(d.toISOString().slice(0, 10));
  const marc = eventos.map(e => ({...e, i: dias.indexOf(e.fecha)})).filter(e => e.i >= 0);
  if (chart) chart.destroy();
  chart = new Chart($('#grafico'), {type: 'line', plugins: [marcas],
    data: {labels: dias.map(d => fecha(d, {day: 'numeric', month: 'short'})), datasets: ids.map((id, i) => ({label: nombres[id] || id, data: dias.map(d => s[i][d] ?? null), borderColor: COLORES[i], backgroundColor: COLORES[i], borderWidth: 2, pointRadius: 2.5, spanGaps: true, tension: 0}))},
    options: {responsive: true, maintainAspectRatio: false, animation: false, interaction: {mode: 'index', intersect: false},
      plugins: {marcas: {eventos: marc}, legend: {display: ids.length > 1, position: 'bottom', labels: {color: '#e4e4ea', boxWidth: 12}}},
      scales: {x: {grid: {display: false}, ticks: {color: '#9a9ab2', maxTicksLimit: 7, maxRotation: 0}}, y: {...(fuente === 'x' ? {suggestedMin: 40, suggestedMax: 100} : {beginAtZero: true}), grid: {color: '#2a2a3a'}, ticks: {color: '#9a9ab2'}}}}});
  return marc;
}
const li = (e, n) => { const l = el('li', (n ? n + '. ' : '') + e.titulo); l.append(el('small', fecha(e.fecha) + (e.fuente ? ' · ' + e.fuente : ''))); return l; };
const vacio = t => el('li', t, 'nota');
/* Como mucho n marcas, repartidas: la más reciente de cada tramo */
function repartir(ev, n) { if (ev.length <= n) return ev; const o = []; for (let i = 1; i <= n; i++) o.push(ev[Math.round(i * ev.length / n) - 1]); return o; }

const VISTAS = {
  async tema() {
    const id = document.body.dataset.tema;
    const [d, full, bsky, ev, fr, ab] = await Promise.all([json('data.json'), json('history_full.json'), opc('bluesky_history.json', {}), opc('eventos.json', []), opc('frescura.json', {}), opc('abierto.json', {temas: {}})]);
    const t = d.topics.find(x => x.id === id), a = ab.temas[id] || {};
    const dato = (v, s) => { const b = el('div'); b.append(el('b', v), el('span', s)); return b; };
    if (t) { $('.lead').textContent = t.summary; $('#datos').append(dato(t.intensity + '/100', 'Intensidad en X' + (fr[id] ? ' · medida el ' + fecha(fr[id]) : ''))); }
    if (a.indice != null) $('#datos').append(dato(a.indice + '/100', 'Índice abierto · ' + fecha(ab.generado)));
    const mios = ev.filter(e => e.temas.includes(id)), marc = dibujar([id], {[id]: t ? t.name : id}, 'x', full, bsky, repartir(mios, 8), '');
    $('#notaGrafico').textContent = marc.length ? 'Las líneas naranjas señalan noticias: ' + marc.map((e, i) => (i + 1) + ', ' + e.titulo).join(' · ') + '. Coincidir en fecha no implica causa.' : '';
    $('#noticias').replaceChildren(...(mios.length ? mios.slice(-25).reverse().map(e => li(e)) : [vacio('Todavía no hay noticias archivadas de este tema.')]));
  },
  async evolucion() {
    const q = new URLSearchParams(location.search);
    const [d, full, bsky, ev] = await Promise.all([json('data.json'), json('history_full.json'), opc('bluesky_history.json', {}), opc('eventos.json', [])]);
    const nombres = Object.fromEntries(d.topics.map(t => [t.id, t.name]));
    let sel = (q.get('temas') || '').split(',').filter(i => nombres[i]).slice(0, 5);
    if (!sel.length) sel = [...d.topics].sort((a, b) => b.intensity - a.intensity).slice(0, 3).map(t => t.id);
    if (q.get('fuente') === 'bluesky') $('#fuente').value = 'bluesky';
    const pintar = () => {
      const f = $('#fuente').value, r = +$('#rango').value;
      const ult = f === 'x' ? full[full.length - 1].date.slice(0, 10) : Object.keys(bsky.dias || {}).sort().pop() || '9999';
      const c = new Date((ult > '9000' ? '2026-01-01' : ult) + 'T12:00:00Z'); c.setUTCDate(c.getUTCDate() - r);
      const desde = r ? c.toISOString().slice(0, 10) : '';
      const cand = ev.filter(e => e.fecha >= desde && e.fecha <= ult && e.temas.some(t => sel.includes(t)));
      const marc = dibujar(sel, nombres, f, full, bsky, $('#marcas').checked ? repartir(cand, 8) : [], desde);
      $('#chips').replaceChildren(...d.topics.map(t => {
        const b = el('button', t.name), i = sel.indexOf(t.id); b.setAttribute('aria-pressed', i >= 0); if (i >= 0) b.style.setProperty('--c', COLORES[i]);
        b.onclick = () => { if (i >= 0) { if (sel.length > 1) sel.splice(i, 1); } else { if (sel.length === 5) sel.shift(); sel.push(t.id); } pintar(); }; return b; }));
      $('#noticias').replaceChildren(...(marc.length ? marc.map((e, i) => li(e, i + 1)) : [vacio('Sin noticias marcadas en este periodo.')]));
      $('#notaGrafico').textContent = f === 'x' ? 'Intensidad en X, de 0 a 100. El eje no empieza en cero. Los puntos son días medidos.' : 'Interacciones en Bluesky por día. No comparables con X.';
      history.replaceState(null, '', '?temas=' + sel.join(',') + '&fuente=' + f);
    };
    ['#fuente', '#rango', '#marcas'].forEach(s => $(s).onchange = pintar); pintar();
  },
  async semana() {
    const bs = (await json('boletines.json')).reverse(), pedido = new URLSearchParams(location.search).get('s');
    $('#cual').append(...bs.map(b => { const o = el('option', fecha(b.desde, {day: 'numeric', month: 'short'}) + ' – ' + fecha(b.hasta)); o.value = b.semana; return o; }));
    if (bs.some(b => b.semana === pedido)) $('#cual').value = pedido;
    const pintar = () => {
      const b = bs.find(x => x.semana === $('#cual').value);
      $('#tabla').replaceChildren(...b.temas.map(t => { const r = el('tr'); const n = el('td'), a = el('a', t.nombre); a.href = 'temas/' + t.id + '.html'; n.append(a); r.append(n, el('td', t.intensidad), el('td', signo(t.cambio))); return r; }));
      $('#noticias').replaceChildren(...(b.noticias.length ? b.noticias.map(e => li(e)) : [vacio('Sin noticias archivadas esa semana.')]));
      imagen(b); history.replaceState(null, '', '?s=' + b.semana);
    };
    $('#cual').onchange = pintar; pintar();
    $('#bajar').onclick = () => $('#img').toBlob(f => { const a = el('a'); a.href = URL.createObjectURL(f); a.download = 'guerracultural-' + $('#cual').value + '.png'; a.click(); setTimeout(() => URL.revokeObjectURL(a.href), 5000); });
  }
};
function imagen(b) {
  const c = $('#img'), x = c.getContext('2d'); c.width = 1200; c.height = 1200;
  const t = (s, px, y, col, f, al = 'left') => { x.fillStyle = col; x.font = f + ' system-ui, sans-serif'; x.textAlign = al; x.fillText(s, px, y); };
  x.fillStyle = '#0f0f13'; x.fillRect(0, 0, 1200, 1200);
  t('De qué se discute en X', 70, 120, '#fff', '700 62px');
  t('Del ' + fecha(b.desde, {day: 'numeric', month: 'long'}) + ' al ' + fecha(b.hasta, {day: 'numeric', month: 'long', year: 'numeric'}), 70, 176, '#9a9ab2', '400 32px');
  b.temas.slice(0, 8).forEach((m, i) => { const y = 270 + i * 102;
    t(m.nombre, 70, y, '#e4e4ea', '500 34px'); t(m.intensidad, 1010, y, '#fff', '700 36px', 'right'); t(signo(m.cambio), 1130, y, '#ff9500', '500 32px', 'right');
    x.fillStyle = '#2a2a3a'; x.fillRect(70, y + 18, 1060, 12); x.fillStyle = '#a855f7'; x.fillRect(70, y + 18, 10.6 * m.intensidad, 12); });
  t('Intensidad de 0 a 100 y cambio. Mide debate en redes; no es una encuesta.', 70, 1110, '#9a9ab2', '400 26px');
  t('guerracultural.es', 70, 1155, '#fff', '600 30px');
}
if (VISTAS[PAG]) VISTAS[PAG]().catch(e => { $('main').append(el('p', 'No se pudieron cargar los datos (' + e.message + '). Recarga la página.', 'nota')); });
