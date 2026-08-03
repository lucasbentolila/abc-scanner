#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
================================================================================
 SERVIDOR WEB — el escáner como app en el navegador
================================================================================
 Levanta una web local. Escaneás con un botón, filtrás por dirección, y cada
 tarjeta abre un detalle con el gráfico grande, cómo operarlo, y CÓMO SE
 DESARROLLÓ el precio después (si ya se jugó o sigue corriendo).

 COMO USARLO:  python servidor.py
   → se abre solo en el navegador (http://localhost:8000)
   Dejá esta consola abierta mientras usás la web. Ctrl+C para cerrar.
 (Solo librerías estándar de Python — no requiere instalar nada.)
================================================================================
"""

import http.server
import socketserver
import webbrowser
import json
import time
import threading
import datetime as dt
from urllib.parse import urlparse, parse_qs, quote
from escaner_abc_rsi import (escanear, _svg_mini, _ESTILO_DASH, fetch_klines,
                             CATEGORIAS, simbolos_todos, filtrar_estandar,
                             simbolos_estandar, simbolos_liquidos)

PORT = 8000
_setups_flat = []      # (s, sym, tf, tend, estado) por tarjeta, para el detalle on-demand
_form_flat = []        # (f, sym, tf, tend) por pill de "formándose"
DIARIO = "diario.json"  # control personal: balance + trades manuales de Lucas
_SCAN_CACHE = {}        # cat -> (timestamp, (armados, por_armarse, recientes, formandose))
CACHE_SEG = 180         # reabrir una categoría escaneada hace < esto = instantáneo

# Logo propio (SVG vectorial) — una onda ABC dentro de un badge, en la paleta del bot.
_LOGO = ("<svg class='logo' viewBox='0 0 32 32' aria-hidden='true'>"
         "<rect x='1.5' y='1.5' width='29' height='29' rx='8' fill='#161a1e' stroke='#2b6cff' stroke-width='1.5'/>"
         "<polyline points='6,21 12,12 16,17 22,8 27,14' fill='none' stroke='#2b6cff' "
         "stroke-width='2.2' stroke-linecap='round' stroke-linejoin='round'/>"
         "<circle cx='22' cy='8' r='2' fill='#0ecb81'/></svg>"
         "<span class='brand-txt'>ABC <b>Scanner</b></span>")

# Escaneo automático en segundo plano: mientras el servidor esté abierto, escanea
# solo cada X minutos y va llenando signals_log.csv (la base de Conclusiones).
# Poné 0 para desactivarlo.
AUTO_SCAN_MIN = 30

# Tope de tarjetas por sección. Con "Todas" (~500 monedas) pueden salir cientos de
# setups y cada tarjeta dibuja un gráfico de velas: la página se vuelve gigante y
# el navegador se cuelga. Como vienen ordenadas por probabilidad, se muestran las
# mejores.
MAX_TARJETAS = 60


def _cargar_diario():
    try:
        with open(DIARIO, encoding="utf-8") as f:
            d = json.load(f)
    except Exception:
        d = {}
    d.setdefault("balance_inicial", 0.0)
    d.setdefault("objetivo", 1000.0)
    d.setdefault("trades", [])
    d.setdefault("favoritos", [])
    return d


def _guardar_diario(d):
    try:
        with open(DIARIO, "w", encoding="utf-8") as f:
            json.dump(d, f, ensure_ascii=False, indent=2)
    except Exception as e:
        print(f"   [!] no pude guardar el diario: {e}")


# ------------------------------------------------------------------ desarrollo
def _desarrollo(s, sym, tf, velas=None):
    v = velas if velas is not None else fetch_klines(sym, tf, 500)
    if not v:
        return "<i>Sin datos para calcular el desarrollo.</i>"
    entrada, stop, d = s["entrada"], s["stop"], s["dir"]
    risk = abs(stop - entrada)
    if risk <= 0:
        return "<i>Sin datos.</i>"
    cidx = next((i for i, c in enumerate(v) if c["time"] >= s["tC"]), None)
    if cidx is None:
        return "El setup es más nuevo que los datos descargados."
    entry_idx = next((j for j in range(cidx, len(v)) if v[j]["low"] <= entrada <= v[j]["high"]), None)
    if entry_idx is None:
        return ("El precio <b>todavía no volvió</b> al nivel de A, así que la entrada no se activó. "
                "Si vuelve sin romper C, se activaría.")
    # Oportunidad total del movimiento desde A (más allá de la entrada mecánica):
    # cuánto se movió el precio a favor en algún momento, que es el profit que ESTABA ahí.
    ext = entrada
    for c in v[cidx:]:
        ext = min(ext, c["low"]) if d == "short" else max(ext, c["high"])
    opp_R = (entrada - ext) / risk if d == "short" else (ext - entrada) / risk
    opp_pct = abs(ext - entrada) / entrada * 100
    opp_txt = (f"<br><br>💰 <b>Oportunidad del movimiento:</b> desde A el precio llegó a dar "
               f"<b>{opp_pct:.1f}% a favor (+{opp_R:.1f}R)</b>. La entrada mecánica es lo de menos — "
               f"con tu entrada afinada, ese recorrido estaba disponible.")
    best = entrada; sl = stop; salida = None; maxfav = 0.0
    for j in range(entry_idx + 1, len(v)):
        hi, lo = v[j]["high"], v[j]["low"]
        fav = (entrada - lo) / risk if d == "short" else (hi - entrada) / risk
        maxfav = max(maxfav, fav)
        if (d == "short" and hi >= sl) or (d == "long" and lo <= sl):
            salida = sl; break
        if d == "short":
            best = min(best, lo)
            if (entrada - best) / risk >= 3:
                sl = min(sl, best + 2 * risk)
        else:
            best = max(best, hi)
            if (best - entrada) / risk >= 3:
                sl = max(sl, best - 2 * risk)
    if salida is None:
        return (f"✅ Entró en el retest de A y <b>sigue corriendo</b>. "
                f"Máximo a favor hasta ahora: <b>+{maxfav:.1f}R</b>.{opp_txt}")
    R = ((entrada - salida) if d == "short" else (salida - entrada)) / risk - 0.5
    if R > 0:
        return (f"✅ Con entrada mecánica en A cerró en <b>{R:+.1f}R</b> (🟢 ganadora)."
                f"{opp_txt}")
    return (f"Con entrada mecánica en A (stop fijo 0,60%) tocaba el SL <b>antes</b> del movimiento "
            f"(cerraba en {R:+.1f}R). Pero mirá la oportunidad que había 👇{opp_txt}")


def _guia(s, estado):
    d = "SHORT" if s["dir"] == "short" else "LONG"
    risk = abs(s["stop"] - s["entrada"])
    prot = s["entrada"] - 3 * risk if s["dir"] == "short" else s["entrada"] + 3 * risk
    if estado in ("ARMADO", "POR ARMARSE"):
        return (f"<b>Cómo operarlo:</b> esperá que el precio vuelva al nivel de A ({s['entrada']:.6g}) "
                f"y entrá {d} en ese retest. Stop en {s['stop']:.6g} (0,60%). Dejá correr la ganadora; "
                f"al llegar a +3R ({prot:.6g}) empezá a proteger y seguí con trailing 2R por detrás. "
                f"<b>UNA sola entrada</b> — si te saca el stop, ese ABC murió.")
    return (f"Este ABC ya se formó (para estudiar / radar). Si el precio vuelve a A ({s['entrada']:.6g}) "
            f"SIN romper C ({s['C']:.6g}), podría reactivarse como entrada {d}.")


def _svg_velas(s, sym, tf, velas=None, compacto=False):
    """Gráfico de velas REAL alrededor del ABC, con O-A-B-C y líneas de nivel.
       compacto=True → versión chica para las tarjetas (usa las velas ya bajadas)."""
    v = velas if velas is not None else s.get("velas")
    if v is None:
        v = fetch_klines(sym, tf, 500)
    if not v or len(v) < 10:
        return _svg_mini(s)

    def idx_of(t):
        best, bd = 0, None
        for i, c in enumerate(v):
            dd = abs(c["time"] - t)
            if bd is None or dd < bd:
                bd, best = dd, i
        return best

    iO, iA, iB, iC = idx_of(s["tO"]), idx_of(s["tA"]), idx_of(s["tB"]), idx_of(s["tC"])
    start = max(0, iO - 6)
    end = min(len(v), iC + 45)
    if end - start > 130:              # ventana muy ancha → recortá el arranque para legibilidad
        start = end - 130
    win = v[start:end]
    if len(win) < 3:
        return _svg_mini(s)
    risk = abs(s["stop"] - s["entrada"])
    tgt = s["entrada"] - 3 * risk if s["dir"] == "short" else s["entrada"] + 3 * risk
    hi = max([c["high"] for c in win] + [s["stop"], tgt])
    lo = min([c["low"] for c in win] + [s["stop"], tgt])
    rng = (hi - lo) or 1
    if compacto:
        W, H, padL, padR, padT, padB = 500, 170, 4, 40, 8, 8
    else:
        W, H, padL, padR, padT, padB = 500, 260, 6, 48, 10, 10
    plotW, plotH = W - padL - padR, H - padT - padB
    n = len(win)
    cw = plotW / n
    X = lambda i: padL + i * cw + cw / 2
    Y = lambda p: padT + (hi - p) / rng * plotH
    bw = max(1.0, cw * 0.6)
    velas = []
    for i, c in enumerate(win):
        x = X(i)
        colc = "#0ecb81" if c["close"] >= c["open"] else "#f6465d"
        yo, yc = Y(c["open"]), Y(c["close"])
        ytop, hh = min(yo, yc), max(1.0, abs(yc - yo))
        velas.append(
            f'<line x1="{x:.1f}" y1="{Y(c["high"]):.1f}" x2="{x:.1f}" y2="{Y(c["low"]):.1f}" stroke="{colc}" stroke-width="1"/>'
            f'<rect x="{x - bw / 2:.1f}" y="{ytop:.1f}" width="{bw:.1f}" height="{hh:.1f}" fill="{colc}"/>')

    def hline(p, color, dash):
        return (f'<line x1="{padL}" y1="{Y(p):.1f}" x2="{padL + plotW:.1f}" y2="{Y(p):.1f}" '
                f'stroke="{color}" stroke-width="1" stroke-dasharray="{dash}"/>')

    def plabel(p, color, txt):
        return f'<text x="{padL + plotW + 4:.1f}" y="{Y(p) + 3:.1f}" fill="{color}" font-size="9">{txt}</text>'

    niveles = (hline(s["entrada"], "#f0b90b", "5 3") + hline(s["stop"], "#f6465d", "3 3")
               + hline(tgt, "#0ecb81", "3 3"))
    labels = (plabel(s["entrada"], "#f0b90b", "A") + plabel(s["stop"], "#f6465d", "SL")
              + plabel(tgt, "#0ecb81", "+3R"))
    marks = ""
    for name, ix, price in [("O", iO, s["O"]), ("A", iA, s["A"]), ("B", iB, s["B"]), ("C", iC, s["C"])]:
        wi = ix - start
        if 0 <= wi < n:
            x, y = X(wi), Y(price)
            marks += (f'<circle cx="{x:.1f}" cy="{y:.1f}" r="3.5" fill="#eaecef" stroke="#0b0e11" stroke-width="1"/>'
                      f'<text x="{x:.1f}" y="{y - 7:.1f}" fill="#eaecef" font-size="10" font-weight="bold" text-anchor="middle">{name}</text>')
    return (f'<svg viewBox="0 0 {W} {H}" width="100%">' + niveles + "".join(velas) + marks + labels + "</svg>")


def _svg_vivo(v, A, C, stop, tc, d):
    """Gráfico de velas en vivo: muestra el ABC (nivel A y C), stop, y una línea
       con el precio ACTUAL que se mueve en cada refresco."""
    win = v[-110:]                                    # últimas ~110 velas
    precio = v[-1]["close"]
    hi = max([c["high"] for c in win] + [A, C, stop, precio])
    lo = min([c["low"] for c in win] + [A, C, stop, precio])
    rng = (hi - lo) or 1
    W, H, padL, padR, padT, padB = 620, 300, 6, 54, 12, 12
    plotW, plotH = W - padL - padR, H - padT - padB
    n = len(win)
    cw = plotW / n
    X = lambda i: padL + i * cw + cw / 2
    Y = lambda p: padT + (hi - p) / rng * plotH
    bw = max(1.0, cw * 0.62)
    velas = []
    for i, c in enumerate(win):
        x = X(i)
        colc = "#0ecb81" if c["close"] >= c["open"] else "#f6465d"
        yo, yc = Y(c["open"]), Y(c["close"])
        velas.append(
            f'<line x1="{x:.1f}" y1="{Y(c["high"]):.1f}" x2="{x:.1f}" y2="{Y(c["low"]):.1f}" stroke="{colc}" stroke-width="1"/>'
            f'<rect x="{x - bw / 2:.1f}" y="{min(yo, yc):.1f}" width="{bw:.1f}" height="{max(1.0, abs(yc - yo)):.1f}" fill="{colc}"/>')

    def hline(p, color, dash, w=1):
        return (f'<line x1="{padL}" y1="{Y(p):.1f}" x2="{padL + plotW:.1f}" y2="{Y(p):.1f}" '
                f'stroke="{color}" stroke-width="{w}" stroke-dasharray="{dash}"/>')

    def lbl(p, color, txt):
        return f'<text x="{padL + plotW + 4:.1f}" y="{Y(p) + 3:.1f}" fill="{color}" font-size="10" font-weight="bold">{txt}</text>'

    # niveles del ABC + precio actual (línea llena, se mueve en cada refresco)
    niveles = (hline(A, "#f0b90b", "5 3") + hline(C, "#9aa4b3", "2 4") + hline(stop, "#f6465d", "3 3")
               + hline(precio, "#2b6cff", "0", 1.4))
    labels = (lbl(A, "#f0b90b", "A") + lbl(C, "#9aa4b3", "C") + lbl(stop, "#f6465d", "SL")
              + lbl(precio, "#2b6cff", f"{precio:.6g}"))
    return (f'<svg viewBox="0 0 {W} {H}" width="100%">' + niveles + "".join(velas) + labels + "</svg>")


def _vivo(q):
    """Estado EN VIVO de un setup fijado. Se llama cada pocos segundos desde la
       vista de seguimiento. Devuelve un fragmento HTML con el veredicto."""
    def g(k, d=""):
        return q.get(k, [d])[0]
    sym = g("sym")
    tf = g("tf", "15m")
    d = g("dir", "short")
    try:
        A = float(g("a", "0")); C = float(g("c", "0")); stop = float(g("stop", "0"))
        tc = int(g("tc", "0")); prob = int(float(g("p", "0")))
    except Exception:
        return "<p>Parámetros inválidos.</p>"
    v = fetch_klines(sym, tf, 300, usar_cache=False)      # SIN caché = en vivo
    if not v:
        return "<p>Sin datos ahora, reintentando…</p>"
    precio = v[-1]["close"]
    grafico = _svg_vivo(v, A, C, stop, tc, d)
    cidx = next((i for i, c in enumerate(v) if c["time"] >= tc), None)
    roto = toco = False
    fav = con = 0.0
    if cidx is not None:
        for c in v[cidx + 1:]:
            if (d == "long" and c["low"] < C * 0.999) or (d == "short" and c["high"] > C * 1.001):
                roto = True
            if c["low"] <= A <= c["high"]:
                toco = True
        if toco:
            for c in v[cidx + 1:]:
                if d == "short":
                    fav = max(fav, (A - c["low"]) / A * 100); con = max(con, (c["high"] - A) / A * 100)
                else:
                    fav = max(fav, (c["high"] - A) / A * 100); con = max(con, (A - c["low"]) / A * 100)
    dist = (precio - A) / A * 100        # + = por encima de A, - = por debajo
    en_zona = abs(dist) <= 0.30

    if roto:
        col, ico, tit, txt = ("#f6465d", "fa-circle-xmark", "DESCARTAR",
            "El precio rompió el nivel de C. La estructura del ABC murió — no operar, aunque rebote.")
    elif en_zona and not toco:
        col, ico, tit, txt = ("#0ecb81", "fa-bullseye", "ZONA DE ENTRADA",
            f"El precio está EN el nivel de A y C sigue válido. Es el momento del retest. "
            f"Probabilidad histórica de que se dé la corrección: {prob}%.")
    elif toco:
        col, ico, tit, txt = ("#2b6cff", "fa-flag-checkered", "YA SE ACTIVÓ",
            f"El precio ya tocó A. Máximo a favor desde ahí: +{fav:.1f}% · en contra: {con:.1f}%. "
            f"Si entraste, gestionalo; si no, esperá un nuevo toque sin que rompa C.")
    else:
        lado = "por encima" if dist > 0 else "por debajo"
        col, ico, tit, txt = ("#f0b90b", "fa-hourglass-half", "ESPERÁ EL RETEST",
            f"Falta que el precio vuelva al nivel de A. Está {abs(dist):.2f}% {lado}. "
            f"No adelantes la entrada — esperá el toque.")

    ahora = dt.datetime.now().strftime("%H:%M:%S")
    return (f"<div class='vivo-chart'>{grafico}</div>"
            f"<div class='vivo-head' style='border-color:{col}'>"
            f"<i class='fa-solid {ico}' style='color:{col}'></i>"
            f"<div><div class='vivo-tit' style='color:{col}'>{tit}</div>"
            f"<div class='vivo-txt'>{txt}</div></div></div>"
            f"<table class='dtl-tab'>"
            f"<tr><td>Precio ahora</td><td><b>{precio:.6g}</b></td></tr>"
            f"<tr><td>Nivel de entrada (A)</td><td>{A:.6g}</td></tr>"
            f"<tr><td>Distancia a la entrada</td><td>{dist:+.2f}%</td></tr>"
            f"<tr><td>Stop</td><td>{stop:.6g}</td></tr>"
            f"<tr><td>Estructura (C)</td><td>{'🔴 rota' if roto else '🟢 válida'}</td></tr>"
            f"</table>"
            f"<div class='muted' style='text-align:right'>actualizado {ahora}</div>")


def _vista_seguir(q):
    """Página de seguimiento en vivo de un setup fijado. Poll cada 10s a /vivo."""
    def g(k, d=""):
        return q.get(k, [d])[0]
    sym = g("sym")
    nom = sym.replace("-USDT", "")
    tf = g("tf", "15m")
    d = g("dir", "short")
    dtxt = "SHORT 🔻" if d == "short" else "LONG 🔺"
    qs = "&".join(f"{k}={quote(g(k), safe='')}" for k in ("sym", "tf", "dir", "a", "c", "stop", "tc", "p"))
    contenido = (
        "<header class='topbar'><div>"
        f"<h1>En vivo · {nom} <span style='font-size:14px;color:#9aa4b3;font-weight:400'>{dtxt} · {tf}</span></h1>"
        "<div class='upd'><i class='fa-solid fa-satellite-dish'></i> Se actualiza solo cada 10s, sin caché — dejá la pestaña abierta</div></div>"
        "<div class='actions'><a class='btn' style='background:#2b3139;color:#eaecef' href='/'>"
        "<i class='fa-solid fa-arrow-left'></i> Volver</a></div></header>"
        "<div class='panel'><div id='vivo-body'>"
        "<div class='muted' style='padding:24px;text-align:center'>Conectando con el mercado…</div></div></div>"
        "<div class='muted' style='font-size:12px'>El bot vigila esta estructura por vos: te avisa cuándo el precio "
        "llega al nivel de entrada y si la estructura sigue válida. No hace falta que refresques.</div>"
        f"<script>var VQS='{qs}';function tick(){{fetch('/vivo?'+VQS)"
        ".then(function(r){return r.text();}).then(function(h){document.getElementById('vivo-body').innerHTML=h;})"
        ".catch(function(){});}tick();setInterval(tick,10000);</script>")
    return _shell("En vivo · " + nom, "setups", contenido)


def _dtxt(d):
    return {"long": "alcista 🔺", "short": "bajista 🔻", "lateral": "lateral", "nd": "—"}.get(d, "—")


def _detalle_full(idx):
    if idx < 0 or idx >= len(_setups_flat):
        return "<p>Setup no encontrado.</p>"
    s, sym, tf, tend, estado = _setups_flat[idx]
    vd = fetch_klines(sym, tf, 500)         # una sola bajada, compartida por chart y desarrollo
    dm = s.get("div_mag", 0)
    divtxt = "fuerte" if dm > 5 else ("leve" if dm > 0 else "—")
    d = "SHORT 🔻" if s["dir"] == "short" else "LONG 🔺"
    return (f"<h2 class='dtl-t'>{sym} · {d} · [{tf}]</h2>"
            f"<div class='dtl-chart'>{_svg_velas(s, sym, tf, vd)}</div>"
            "<div class='dtl-leg'>"
            "<span><b style='color:#0ecb81'>▮</b> vela alcista</span>"
            "<span><b style='color:#f6465d'>▮</b> vela bajista</span>"
            "<span><b>O·A·B·C</b> = la estructura</span>"
            "<span style='color:#f0b90b'>— entrada (A)</span>"
            "<span style='color:#f6465d'>-- stop</span>"
            "<span style='color:#0ecb81'>-- objetivo +3R</span>"
            "</div>"
            f"<p class='dtl-meta'>Estado <b>{estado}</b> · "
            f"probabilidad estimada <b>{s.get('prob', int(round(s['score'] * 10)))}%</b> "
            f"de que se dé la corrección · tendencia {tend['label']}</p>"
            f"<table class='dtl-tab'>"
            f"<tr><td>Onda A (amplitud)</td><td>{s.get('amp_pct', 0):.1f}%</td></tr>"
            f"<tr><td>C se pasa de A</td><td>{s.get('sobre', 0):.2f}%</td></tr>"
            f"<tr><td>Movimiento esperado</td><td>~{_mov_esperado(s.get('amp_pct', 0)):.1f}%</td></tr>"
            f"<tr><td>Ruido en contra esperado</td><td>~{_ruido_esperado(s.get('amp_pct', 0)):.1f}%</td></tr>"
            f"</table>"
            f"<div class='muted' style='font-size:11.5px'>El «ruido esperado» es cuánto suele ir "
            f"en contra antes de arrancar, en ABC de esta amplitud. Sirve para no cortar el trade "
            f"antes de tiempo.</div>"
            f"<table class='dtl-tab'>"
            f"<tr><td>Tendencia 15m / 1h</td><td>{_dtxt(tend.get('d15'))} / {_dtxt(tend.get('d1h'))}</td></tr>"
            f"<tr><td>O (inicio de A)</td><td>{s['O']:.6g}</td></tr>"
            f"<tr><td>A · nivel de entrada</td><td>{s['entrada']:.6g}</td></tr>"
            f"<tr><td>B (corrección)</td><td>{s['B']:.6g}</td></tr>"
            f"<tr><td>C (cruce)</td><td>{s['C']:.6g}</td></tr>"
            f"<tr><td>Stop</td><td>{s['stop']:.6g}</td></tr>"
            f"</table>"
            f"<a class='btn' style='width:100%;justify-content:center;margin:4px 0 6px' "
            f"href='/seguir?sym={quote(sym, safe='')}&tf={tf}&dir={s['dir']}"
            f"&a={s['entrada']:.10g}&c={s['C']:.10g}&stop={s['stop']:.10g}"
            f"&tc={s['tC']}&p={s.get('prob', 0)}'>"
            f"<i class='fa-solid fa-satellite-dish'></i> Seguir en vivo</a>"
            f"<div class='dtl-lbl'><i class='fa-solid fa-clock-rotate-left'></i> Cómo se desarrolló</div>"
            f"<div class='dtl-guia'>{_desarrollo(s, sym, tf, vd)}</div>"
            f"<div class='dtl-lbl'><i class='fa-solid fa-lightbulb'></i> Cómo operarlo</div>"
            f"<div class='dtl-guia'>{_guia(s, estado)}</div>")


# ------------------------------------------------------------ detalle formándose
def _svg_form(f, A, stop, tgt):
    pts = [f["O"], f["A"], f["B"]]
    allp = pts + [stop, tgt]
    lo, hi = min(allp), max(allp)
    rng = (hi - lo) or 1
    W, H, pad = 250, 130, 18
    yy = lambda p: pad + (hi - p) / rng * (H - 2 * pad)
    xs = [45, 125, 205]
    poly = " ".join(f"{xs[i]},{yy(pts[i]):.1f}" for i in range(3))
    dir_col = "#f6465d" if f["dir"] == "short" else "#0ecb81"
    names = ["O", "A", "B"]
    marks = ""
    for i in range(3):
        marks += (f'<circle cx="{xs[i]}" cy="{yy(pts[i]):.1f}" r="3" fill="{dir_col}"/>'
                  f'<text x="{xs[i]}" y="{yy(pts[i]) - 7:.1f}" fill="#9aa4b3" font-size="10" '
                  f'text-anchor="middle">{names[i]}</text>')
    cont = (f'<line x1="{xs[2]}" y1="{yy(f["B"]):.1f}" x2="{W - 10}" y2="{yy(A):.1f}" '
            f'stroke="{dir_col}" stroke-width="1.5" stroke-dasharray="4 3" opacity="0.45"/>')
    return (f'<svg viewBox="0 0 {W} {H}" width="100%" style="margin:6px 0">'
            f'<line x1="0" y1="{yy(A):.1f}" x2="{W}" y2="{yy(A):.1f}" stroke="#f0b90b" stroke-width="1" stroke-dasharray="4 3"/>'
            f'<line x1="0" y1="{yy(stop):.1f}" x2="{W}" y2="{yy(stop):.1f}" stroke="#f6465d" stroke-width="1" stroke-dasharray="3 3" opacity="0.6"/>'
            f'<line x1="0" y1="{yy(tgt):.1f}" x2="{W}" y2="{yy(tgt):.1f}" stroke="#0ecb81" stroke-width="1" stroke-dasharray="3 3" opacity="0.6"/>'
            f'<polyline points="{poly}" fill="none" stroke="{dir_col}" stroke-width="2"/>'
            f'{cont}{marks}</svg>')


def _svg_velas_form(f, compacto=False):
    """Velas reales del ABC que se está formando: O-A-B marcados y el nivel de A."""
    v = f.get("velas")
    if not v or len(v) < 10 or "tO" not in f:
        A = f["A"]
        stop = A * (1 - 0.006) if f["dir"] == "long" else A * (1 + 0.006)
        risk = abs(A - stop)
        tgt = A + 3 * risk if f["dir"] == "long" else A - 3 * risk
        return _svg_form(f, A, stop, tgt)

    def idx_of(t):
        best, bd = 0, None
        for i, c in enumerate(v):
            dd = abs(c["time"] - t)
            if bd is None or dd < bd:
                bd, best = dd, i
        return best

    A = f["A"]
    stop = A * (1 - 0.006) if f["dir"] == "long" else A * (1 + 0.006)
    risk = abs(A - stop)
    tgt = A + 3 * risk if f["dir"] == "long" else A - 3 * risk
    hi = max([c["high"] for c in v] + [stop, tgt])
    lo = min([c["low"] for c in v] + [stop, tgt])
    rng = (hi - lo) or 1
    if compacto:
        W, H, padL, padR, padT, padB = 500, 170, 4, 40, 8, 8
    else:
        W, H, padL, padR, padT, padB = 500, 260, 6, 48, 10, 10
    plotW, plotH = W - padL - padR, H - padT - padB
    n = len(v)
    cw = plotW / n
    X = lambda i: padL + i * cw + cw / 2
    Y = lambda p: padT + (hi - p) / rng * plotH
    bw = max(1.0, cw * 0.6)
    velas = []
    for i, c in enumerate(v):
        x = X(i)
        colc = "#0ecb81" if c["close"] >= c["open"] else "#f6465d"
        yo, yc = Y(c["open"]), Y(c["close"])
        velas.append(
            f'<line x1="{x:.1f}" y1="{Y(c["high"]):.1f}" x2="{x:.1f}" y2="{Y(c["low"]):.1f}" stroke="{colc}" stroke-width="1"/>'
            f'<rect x="{x - bw / 2:.1f}" y="{min(yo, yc):.1f}" width="{bw:.1f}" height="{max(1.0, abs(yc - yo)):.1f}" fill="{colc}"/>')

    def hline(p, color, dash):
        return (f'<line x1="{padL}" y1="{Y(p):.1f}" x2="{padL + plotW:.1f}" y2="{Y(p):.1f}" '
                f'stroke="{color}" stroke-width="1" stroke-dasharray="{dash}"/>')

    def plabel(p, color, txt):
        return f'<text x="{padL + plotW + 4:.1f}" y="{Y(p) + 3:.1f}" fill="{color}" font-size="9">{txt}</text>'

    niveles = hline(A, "#f0b90b", "5 3") + hline(stop, "#f6465d", "3 3") + hline(tgt, "#0ecb81", "3 3")
    labels = plabel(A, "#f0b90b", "A") + plabel(stop, "#f6465d", "SL") + plabel(tgt, "#0ecb81", "+3R")
    marks = ""
    for name, t, price in [("O", f["tO"], f["O"]), ("A", f["tA"], f["A"]), ("B", f["tB"], f["B"])]:
        i = idx_of(t)
        if 0 <= i < n:
            x, y = X(i), Y(price)
            marks += (f'<circle cx="{x:.1f}" cy="{y:.1f}" r="3.5" fill="#eaecef" stroke="#0b0e11" stroke-width="1"/>'
                      f'<text x="{x:.1f}" y="{y - 7:.1f}" fill="#eaecef" font-size="10" font-weight="bold" text-anchor="middle">{name}</text>')
    return (f'<svg viewBox="0 0 {W} {H}" width="100%">' + niveles + "".join(velas) + marks + labels + "</svg>")


def _detalle_form(idx):
    if idx < 0 or idx >= len(_form_flat):
        return "<p>Setup no encontrado.</p>"
    f, sym, tf, tend = _form_flat[idx]
    d = "SHORT 🔻" if f["dir"] == "short" else "LONG 🔺"
    dd = "SHORT" if f["dir"] == "short" else "LONG"
    A = f["A"]
    stop = A * (1 - 0.006) if f["dir"] == "long" else A * (1 + 0.006)
    risk = abs(A - stop)
    tgt = A + 3 * risk if f["dir"] == "long" else A - 3 * risk
    guia = (f"<b>Todavía se está formando.</b> Ya tenés O–A–B; falta que se complete la onda C "
            f"(el precio tiene que cruzar el nivel de A). Cuando cruce, dejá la orden {dd} en el "
            f"retest de A (<b>{A:.6g}</b>), con stop en {stop:.6g} (0,60%). Después dejá correr: "
            f"al llegar a +3R ({tgt:.6g}) empezá a proteger con trailing 2R. "
            f"Le falta <b>{f['falta_pct']:.1f}%</b> al precio para tocar A.")
    return (f"<h2 class='dtl-t'>{sym} · {d} · [{tf}]</h2>"
            f"<div class='dtl-chart'>{_svg_velas_form(f)}</div>"
            "<div class='dtl-leg'>"
            "<span><b style='color:#0ecb81'>▮</b> vela alcista</span>"
            "<span><b style='color:#f6465d'>▮</b> vela bajista</span>"
            "<span><b>O·A·B</b> = lo que ya se formó</span>"
            "<span style='color:#f0b90b'>— entrada proyectada (A)</span>"
            "</div>"
            f"<p class='dtl-meta'>Estado <b>FORMÁNDOSE</b> · tendencia {tend['label']} · "
            f"falta {f['falta_pct']:.1f}% para tocar A</p>"
            f"<table class='dtl-tab'>"
            f"<tr><td>O (inicio de A)</td><td>{f['O']:.6g}</td></tr>"
            f"<tr><td>A · entrada proyectada</td><td>{A:.6g}</td></tr>"
            f"<tr><td>B (corrección actual)</td><td>{f['B']:.6g}</td></tr>"
            f"<tr><td>Stop proyectado (0,60%)</td><td>{stop:.6g}</td></tr>"
            f"<tr><td>Objetivo +3R</td><td>{tgt:.6g}</td></tr>"
            f"</table>"
            f"<div class='dtl-lbl'><i class='fa-solid fa-lightbulb'></i> Cómo operarla cuando se complete</div>"
            f"<div class='dtl-guia'>{guia}</div>")


# ------------------------------------------------------------------ tarjetas
def _card_form(f, sym, tf, tend):
    """Tarjeta completa (con velas) para los ABC que se están formando."""
    idx = len(_form_flat)
    _form_flat.append((f, sym, tf, tend))
    dir_txt = "SHORT" if f["dir"] == "short" else "LONG"
    dir_col = "#f6465d" if f["dir"] == "short" else "#0ecb81"
    badge = ('<span class="badge badge-eli"><i class="fa-solid fa-crown"></i> ÉLITE en camino</span>'
             if f.get("elite_potencial")
             else '<span class="badge" style="background:#2b6cff;color:#fff">FORMÁNDOSE</span>')
    return (f'<div class="card" data-dir="{f["dir"]}" onclick="abrirForm({idx})" style="cursor:pointer">'
            f'<div class="chead"><span class="sym">{sym}</span>'
            f'<span class="dir" style="color:{dir_col}">{dir_txt}</span>'
            f'<span class="tf">{tf}</span>{badge}</div>'
            f'<div class="score"><b>falta {f["falta_pct"]:.1f}%</b> para tocar A</div>'
            f'<div class="cchart">{_svg_velas_form(f, compacto=True)}</div>'
            f'<div class="meta">entrada proyectada <b>{f["A"]:.6g}</b> · la onda C todavía se está armando</div>'
            f'<div class="verdet">ver plan →</div></div>')


def _mov_esperado(amp_pct):
    """Movimiento mediano a favor observado en el estudio (5.438 casos), según amplitud de A."""
    for lim, mov in ((3, 2.7), (4, 3.0), (6, 3.4), (9, 4.2), (14, 4.9)):
        if amp_pct < lim:
            return mov
    return 10.4


def _ruido_esperado(amp_pct):
    """Ruido mediano EN CONTRA antes de que arranque, según amplitud de A."""
    for lim, r in ((3, 2.3), (4, 2.6), (6, 3.2), (9, 3.9), (14, 5.8)):
        if amp_pct < lim:
            return r
    return 8.2


def _card(s, sym, tf, tend, estado, bcol):
    idx = len(_setups_flat)
    _setups_flat.append((s, sym, tf, tend, estado))
    dir_txt = "SHORT" if s["dir"] == "short" else "LONG"
    dir_col = "#f6465d" if s["dir"] == "short" else "#0ecb81"
    sc = s["score"]
    prob = s.get("prob", int(round(sc * 10)))
    amp = s.get("amp_pct", 0.0)
    sob = s.get("sobre", 0.0)
    prob_col = "#0ecb81" if prob >= 75 else ("#5b91ff" if prob >= 65 else "#9aa4b3")
    # Badge ÉLITE (onda A ≥6% + contra-tendencia = 86% en el estudio).
    rev = ('<span class="badge badge-eli"><i class="fa-solid fa-crown"></i> ÉLITE 86%</span>'
           if s.get("elite") else '')
    return (f'<div class="card" data-dir="{s["dir"]}" onclick="abrir({idx})" style="cursor:pointer">'
            f'<div class="chead"><span class="sym">{sym}</span>'
            f'<span class="dir" style="color:{dir_col}">{dir_txt}</span>'
            f'<span class="tf">{tf}</span>'
            f'<span class="badge" style="background:{bcol}">{estado}</span>{rev}</div>'
            f'<div class="probrow"><span class="probnum" style="color:{prob_col}">{prob}<small>%</small></span>'
            f'<span class="problbl tip" data-tip="Probabilidad estimada de que, tras el retest de A, el precio se mueva al menos 2% a favor. Calibrada con 18.000+ casos reales. Entrar al azar da 59%.">probabilidad<br>de corrección</span>'
            f'<div class="probbar"><div style="width:{min(prob, 100)}%;background:{prob_col}"></div></div></div>'
            f'<div class="cchart">{_svg_velas(s, sym, tf, compacto=True)}</div>'
            f'<div class="meta">'
            f'<span class="tip" data-tip="Tamaño de la onda A (de O a A). Es la variable MÁS predictiva: a más amplitud, más probable la corrección y más grande el movimiento.">onda A</span> <b>{amp:.1f}%</b> · '
            f'<span class="tip" data-tip="Cuánto superó C al nivel de A. Cuanto más se pasa, más fuerte suele venir la corrección.">C se pasa</span> <b>{sob:.2f}%</b> · '
            f'<span class="tip" data-tip="Movimiento a favor típico (mediano) observado en ABC de esta amplitud, según el estudio.">mov. esperado</span> ~{_mov_esperado(amp):.1f}%</div>'
            f'<div class="lvls"><b>entrada</b> {s["entrada"]:.6g} · stop {s["stop"]:.6g} · trailing 3R/2R</div>'
            f'<div class="verdet">ver detalle →</div></div>')


def _seccion(lst, titulo, icono, estado, bcol):
    if not lst:
        return ""
    cards = "".join(_card(s, sym, tf, tend, estado, bcol) for _sc, sym, tf, s, tend in lst)
    return (f'<div class="sect-title"><i class="{icono}"></i> {titulo} <span class="cnt">{len(lst)}</span></div>'
            f'<div class="grid">{cards}</div>')


def _nav(icono, txt, href="#", activo=False, soon=False):
    cls = "nav active" if activo else "nav"
    badge = " <span class='soon'>pronto</span>" if soon else ""
    return f'<a class="{cls}" href="{href}"><i class="{icono}"></i> {txt}{badge}</a>'


def _cat_nav(activo):
    """Panel lateral de mercados: Todas + cada categoría de BingX."""
    items = '<div class="cattit">Mercados</div>'
    nfav = len(_cargar_diario().get("favoritos", []))
    for c in ["Favoritos", "Todas"] + list(CATEGORIAS.keys()):
        if c == "Favoritos":
            n = f'<span class="cnum">{nfav}</span>' if nfav else ""
        elif c == "Todas":
            n = ""
        else:
            n = f'<span class="cnum">{len(CATEGORIAS[c])}</span>'
        cls = "cnav active" if c == activo else "cnav"
        items += (f'<a class="{cls}" href="/scan?cat={quote(c, safe="")}" '
                  f'onclick="var l=document.getElementById(\'loading\');if(l)l.style.display=\'flex\'">'
                  f'{c}{n}</a>')
    return f'<div class="catbox">{items}</div>'


def _menu(activo):
    return (_nav("fa-solid fa-chart-line", "Setups", "/", activo == "setups")
            + _nav("fa-solid fa-list", "Mercados", "/mercados", activo == "mercados")
            + _nav("fa-solid fa-wallet", "Control", "/control", activo == "control")
            + _nav("fa-solid fa-gear", "Configuración", "#", soon=True))


def _kpi(icono, valor, label, color, tab, activo=False):
    a = " active" if activo else ""
    return (f'<div class="kpi{a}" data-tab="{tab}" onclick="tab(\'{tab}\')">'
            f'<div class="kpi-ic" style="color:{color}"><i class="{icono}"></i></div>'
            f'<div><div class="kpi-val">{valor}</div><div class="kpi-lbl">{label}</div></div></div>')


def _grid(lst, estado, bcol):
    if not lst:
        return ""
    total = len(lst)
    lst = lst[:MAX_TARJETAS]          # ya vienen ordenadas por probabilidad
    aviso = ""
    if total > MAX_TARJETAS:
        aviso = (f'<div class="muted" style="margin-bottom:10px">Mostrando las '
                 f'<b>{MAX_TARJETAS}</b> de mayor probabilidad, de {total} encontradas.</div>')
    return (aviso + '<div class="grid">'
            + "".join(_card(s, sym, tf, tend, estado, bcol) for _sc, sym, tf, s, tend in lst)
            + "</div>")


def _vacio(msg):
    # Ilustración vectorial: mercado tranquilo + lupa (el bot escanea, aún no hay nada).
    ilus = ("<svg viewBox='0 0 150 96' width='150' style='margin-bottom:8px'>"
            "<polyline points='10,62 30,55 46,64 62,50 80,66 104,57 140,60' fill='none' "
            "stroke='#2b3139' stroke-width='2.5' stroke-linecap='round' stroke-linejoin='round'/>"
            "<circle cx='100' cy='36' r='17' fill='#2b6cff' opacity='0.06'/>"
            "<circle cx='100' cy='36' r='17' fill='none' stroke='#3a4453' stroke-width='3'/>"
            "<line x1='112' y1='48' x2='126' y2='62' stroke='#3a4453' stroke-width='3.5' stroke-linecap='round'/>"
            "</svg>")
    return f'<div class="empty">{ilus}<p>{msg}</p></div>'


def _pane(tab, titulo, sub, contenido, activo=False):
    a = " active" if activo else ""
    return (f'<div class="pane{a}" id="pane-{tab}">'
            f'<div class="pane-h"><h2>{titulo}</h2><span>{sub}</span></div>{contenido}</div>')


_EXTRA_CSS = """
.actions{display:flex;gap:10px;align-items:center}
.filtros{display:flex;gap:6px}
.fbtn{background:#1e2329;border:1px solid #2b3139;color:#9aa4b3;padding:8px 13px;border-radius:8px;font-size:13px;cursor:pointer}
.fbtn:hover{color:#eaecef}
.fbtn.active{background:rgba(75,139,255,.12);border-color:#4b8bff;color:#4b8bff;font-weight:600}
.cats{display:flex;gap:7px;flex-wrap:wrap;margin-bottom:20px}
.cbtn{background:#1e2329;border:1px solid #2b3139;color:#9aa4b3;padding:7px 15px;border-radius:20px;font-size:13px;cursor:pointer}
.cbtn:hover{color:#eaecef;border-color:#39424f}
.cbtn.active{background:#4b8bff;border-color:#4b8bff;color:#fff;font-weight:600}
.btn{background:#4b8bff;color:#fff;border:none;padding:9px 16px;border-radius:9px;font-size:13px;font-weight:600;cursor:pointer;display:inline-flex;align-items:center;gap:8px}
.btn:hover{background:#3a78e0}
.verdet{color:#4b8bff;font-size:12px;margin-top:10px;font-weight:600}
.modal{display:none;position:fixed;inset:0;background:rgba(0,0,0,.6);z-index:50;align-items:center;justify-content:center}
.mcard{background:#1e2329;border:1px solid #2a303c;border-radius:14px;padding:24px;max-width:640px;width:92%;position:relative;max-height:88vh;overflow:auto}
.mclose{position:absolute;top:14px;right:18px;color:#9aa4b3;cursor:pointer;font-size:20px}
.dtl-t{font-size:18px;margin:0 0 14px}
.dtl-chart{background:#0b0e11;border-radius:10px;padding:10px;margin-bottom:8px}
.dtl-leg{display:flex;flex-wrap:wrap;gap:6px 14px;font-size:12px;color:#9aa4b3;margin-bottom:14px}
.dtl-leg b{font-style:normal}
.dtl-meta{color:#9aa4b3;font-size:13px}
.dtl-lbl{font-size:12px;font-weight:600;text-transform:uppercase;letter-spacing:.04em;color:#9aa4b3;margin:16px 0 8px;display:flex;align-items:center;gap:7px}
.dtl-lbl i{color:#4b8bff}
.dtl-tab{width:100%;font-size:13px;margin:10px 0;border-collapse:collapse}
.dtl-tab td{padding:6px 0;border-bottom:1px solid #2b3139;color:#9aa4b3}
.dtl-tab td:last-child{text-align:right;font-weight:600;color:#eaecef}
.dtl-guia{background:rgba(75,139,255,.08);border:1px solid rgba(75,139,255,.18);border-radius:9px;padding:13px;font-size:13px;color:#c7ccd6;line-height:1.7}
.loading{display:none;position:fixed;inset:0;background:rgba(11,13,18,.9);z-index:60;align-items:center;justify-content:center;font-size:17px;color:#4b8bff;flex-direction:column;gap:14px}
.rec-banner{display:flex;gap:13px;align-items:flex-start;background:linear-gradient(90deg,rgba(245,179,1,.14),rgba(245,179,1,.04));border:1px solid rgba(245,179,1,.35);border-radius:11px;padding:15px 17px;margin-bottom:14px;font-size:13px;line-height:1.6;color:#eaecef}
.rec-banner i{color:#f0b90b;font-size:20px;margin-top:2px}
.kpis{margin-bottom:22px}
.kpi{cursor:pointer;transition:border-color .15s,background .15s,transform .1s}
.kpi:hover{border-color:#39424f;transform:translateY(-1px)}
.kpi.active{border-color:#4b8bff;background:rgba(75,139,255,.09);box-shadow:inset 0 0 0 1px rgba(75,139,255,.25)}
.panes{min-height:220px}
.pane{display:none;animation:fade .18s ease}
.pane.active{display:block}
.pane-h{margin:4px 0 16px}
.pane-h h2{font-size:17px;margin:0 0 4px;font-weight:700}
.pane-h span{font-size:12.5px;color:#9aa4b3}
@keyframes fade{from{opacity:0;transform:translateY(4px)}to{opacity:1;transform:none}}
.pill{cursor:pointer;transition:border-color .15s,background .15s}
.pill:hover{border-color:#4b8bff;background:rgba(75,139,255,.08)}
.pill-go{color:#5b91ff;font-size:12px;margin-left:3px}
.ctrl-grid{display:grid;grid-template-columns:1fr 1fr;gap:16px;margin-bottom:16px}
@media(max-width:820px){.ctrl-grid{grid-template-columns:1fr}}
.panel{background:#1e2329;border:1px solid #2b3139;border-radius:14px;padding:18px;margin-bottom:16px}
.panel-h{font-size:12px;font-weight:700;color:#eaecef;margin-bottom:14px;text-transform:uppercase;letter-spacing:.04em}
.row{display:flex;gap:10px;flex-wrap:wrap;align-items:center}
.tform{display:grid;grid-template-columns:repeat(3,1fr);gap:10px}
@media(max-width:820px){.tform{grid-template-columns:1fr}}
.panel input,.panel select{background:#0b0e11;border:1px solid #2b3139;color:#eaecef;padding:9px 11px;border-radius:8px;font-size:13px;font-family:inherit;min-width:0}
.panel input:focus,.panel select:focus{outline:none;border-color:#4b8bff}
.tform button{grid-column:1/-1}
.bar-out{background:#0b0e11;border:1px solid #2b3139;border-radius:20px;height:14px;overflow:hidden;margin:14px 0 6px}
.bar-in{background:linear-gradient(90deg,#2b6cff,#0ecb81);height:100%;border-radius:20px}
.muted{color:#9aa4b3;font-size:12px}
.jtab{width:100%;border-collapse:collapse;font-size:13px}
.jtab th{text-align:left;color:#9aa4b3;font-weight:600;padding:8px 10px;border-bottom:1px solid #2b3139;font-size:11px;text-transform:uppercase;letter-spacing:.04em}
.jtab td{padding:9px 10px;border-bottom:1px solid #252b33}
.xdel{background:none;border:none;color:#a3abb8;cursor:pointer;font-size:14px}
.xdel:hover{color:#f6465d}
.kpi-val{font-variant-numeric:tabular-nums}
.ctrl-grid .panel{margin-bottom:0}
.jtab td,.dtl-tab td{font-variant-numeric:tabular-nums}
.pane-h h2 i,.panel-h i{color:#5b91ff;margin-right:8px}
.sect-title i,.dtl-lbl i{color:#5b91ff}
.brand{color:#2b6cff}
.sidebar{background:#161a1e;border-right:1px solid #2b3139}
.nav.active{background:rgba(43,108,255,.10);color:#2b6cff}
.btn{background:#2560e0;color:#fff}
.btn:hover{background:#1f5ae0}
.fbtn.active{background:rgba(43,108,255,.12);border-color:#2b6cff;color:#2b6cff}
.cbtn.active{background:#2b6cff;border-color:#2b6cff;color:#fff}
.cbtn:hover{border-color:#2b6cff;color:#eaecef}
.kpis{grid-template-columns:repeat(auto-fit,minmax(150px,1fr))}
.kpi{background:#1e2329;border-color:#2b3139}
.kpi.active{border-color:#2b6cff;background:rgba(43,108,255,.09);box-shadow:inset 0 0 0 1px rgba(43,108,255,.25)}
.card,.panel{background:#1e2329;border-color:#2b3139}
.card:hover{border-color:#2a3138}
.verdet,.pill-go{color:#2b6cff}
.pill:hover{border-color:#2b6cff;background:rgba(43,108,255,.08)}
.panel input:focus,.panel select:focus{border-color:#2b6cff}
.loading{color:#2b6cff}
.dtl-guia{background:rgba(43,108,255,.07);border-color:rgba(43,108,255,.18)}
body{background:#0b0e11}
.sidebar{overflow-y:auto;width:210px}
.catbox{margin-top:20px;border-top:1px solid #2b3139;padding-top:14px}
.cattit{font-size:11px;text-transform:uppercase;letter-spacing:.09em;color:#a3abb8;padding:0 12px 9px;font-weight:700}
.cnav{display:flex;align-items:center;justify-content:space-between;color:#9aa4b3;text-decoration:none;padding:7px 12px;border-radius:7px;font-size:12.5px;cursor:pointer}
.cnav:hover{background:#252b33;color:#eaecef}
.cnav.active{background:rgba(43,108,255,.12);color:#2b6cff;font-weight:600}
.cnum{font-size:11px;color:#a3abb8;background:#252b33;padding:1px 7px;border-radius:8px}
.cnav.active .cnum{color:#2b6cff;background:rgba(43,108,255,.15)}
.cchart{background:#0b0e11;border-radius:8px;padding:5px;margin:9px 0}
.grid{grid-template-columns:repeat(auto-fill,minmax(340px,1fr))}
.card{display:flex;flex-direction:column}
.badge-eli{background:linear-gradient(90deg,#f0b90b,#f8d33a);color:#3a2c00;font-weight:700}
.card:has(.badge-eli){border-color:#f0b90b;box-shadow:inset 0 0 0 1px rgba(240,185,11,.25)}
.mlist{max-height:520px;overflow-y:auto}
.mrow{display:flex;align-items:center;gap:12px;padding:8px 6px;border-bottom:1px solid #252b33}
.mrow:hover{background:#252b33}
.xstar{background:none;border:none;cursor:pointer;font-size:14px;padding:2px 4px}
.mlink{color:#eaecef;text-decoration:none;font-weight:500;min-width:110px}
.mlink:hover{color:#2b6cff}
.mcat{color:#a3abb8;font-size:11.5px;flex:1}
.mgo{color:#2b6cff;text-decoration:none;font-size:12px;opacity:0;transition:opacity .12s}
.mrow:hover .mgo{opacity:1}

/* ==================== REDISEÑO PROFESIONAL (21-jul) ==================== */
body{font-family:'IBM Plex Sans',-apple-system,'Segoe UI',Roboto,system-ui,sans-serif;-webkit-font-smoothing:antialiased;text-rendering:optimizeLegibility}
.main{padding:0 30px 40px;max-width:1600px}

/* Topbar fija, con blur — siempre a mano al hacer scroll */
.topbar{position:sticky;top:0;z-index:30;background:#0b0e11;margin:0 -30px 22px;padding:16px 30px;border-bottom:1px solid #2b3139;align-items:center}
.topbar h1{font-size:19px;font-weight:600;letter-spacing:-.015em;margin:0}
.upd{font-size:12px;color:#9aa4b3}

/* Filtros y botón */
.fbtn{border-radius:7px;padding:7px 13px;transition:all .13s ease}
.btn{border-radius:8px;font-weight:600;transition:all .13s ease;box-shadow:0 1px 0 rgba(0,0,0,.2)}
.btn:active{transform:translateY(1px)}

/* KPI-tabs: más compactos, tabulares, con transición */
.kpis{gap:10px;margin:20px 0}
.kpi{padding:14px 16px;border-radius:11px;transition:transform .13s ease,border-color .13s ease,background .13s ease}
.kpi:hover{transform:translateY(-2px)}
.kpi-ic{font-size:18px}
.kpi-val{font-size:22px;font-weight:600;font-variant-numeric:tabular-nums;letter-spacing:-.01em}
.kpi-lbl{font-size:11.5px;color:#9aa4b3}

/* Encabezado de subsección */
.pane-h h2{font-size:16px;font-weight:600;letter-spacing:-.01em}
.pane-h span{font-size:12.5px;color:#9aa4b3;line-height:1.5}

/* Tarjetas: entrada suave + hover elevado, números tabulares */
.grid{gap:16px;grid-template-columns:repeat(auto-fill,minmax(340px,1fr))}
.card{border-radius:12px;padding:14px 15px;transition:transform .14s ease,border-color .14s ease,box-shadow .14s ease;animation:cardin .32s ease both}
.card:hover{transform:translateY(-3px);border-color:#3a4453;box-shadow:0 8px 24px rgba(0,0,0,.35)}
@keyframes cardin{from{opacity:0;transform:translateY(10px)}to{opacity:1;transform:none}}
.sym{font-size:15px;font-weight:600;letter-spacing:-.01em}
.dir{font-size:11px;font-weight:600;letter-spacing:.02em}
.tf{font-size:11px}
.badge{border-radius:6px;font-size:11px;font-weight:700;letter-spacing:.03em;padding:3px 8px}
.score{font-variant-numeric:tabular-nums;font-size:13px;display:flex;align-items:center;gap:8px;margin:9px 0 4px}
.meta,.lvls{font-variant-numeric:tabular-nums;line-height:1.55}
.cchart{border:1px solid #2b3139}
.verdet{font-size:12px;font-weight:600;margin-top:11px;transition:gap .12s}
.probrow{display:grid;grid-template-columns:auto 1fr;grid-template-rows:auto auto;align-items:center;column-gap:10px;margin:10px 0 2px}
.probnum{grid-row:1/3;font-size:34px;font-weight:700;line-height:1;font-variant-numeric:tabular-nums;letter-spacing:-.02em}
.probnum small{font-size:16px;font-weight:600;margin-left:1px}
.problbl{font-size:12px;color:#9aa4b3;line-height:1.25;align-self:end}
.probbar{grid-column:2;height:5px;background:#2b3139;border-radius:3px;overflow:hidden;margin-top:5px}
.probbar>div{height:100%;border-radius:3px}
/* Tooltips didácticos: pasás el mouse y te explica el número */
.tip{position:relative;cursor:help;border-bottom:1px dotted #a3abb8}
.tip::after{content:attr(data-tip);position:absolute;bottom:135%;left:50%;transform:translateX(-50%);background:#2b3139;border:1px solid #3a4453;color:#eaecef;padding:8px 11px;border-radius:8px;font-size:11.5px;font-weight:400;width:210px;line-height:1.5;opacity:0;pointer-events:none;transition:opacity .15s ease;z-index:60;box-shadow:0 8px 22px rgba(0,0,0,.45)}
.tip:hover::after{opacity:1}
/* Seguimiento en vivo */
.vivo-head{display:flex;align-items:center;gap:16px;padding:18px 20px;border:1px solid;border-radius:12px;background:#1e2329;margin-bottom:16px}
.vivo-head>i{font-size:32px}
.vivo-tit{font-size:18px;font-weight:700;letter-spacing:.01em;margin-bottom:4px}
.vivo-txt{font-size:13px;color:#c7ccd6;line-height:1.55}
@keyframes pulso{0%,100%{opacity:1}50%{opacity:.55}}
.vivo-head>i{animation:pulso 2s ease-in-out infinite}
.vivo-chart{background:#0b0e11;border:1px solid #2b3139;border-radius:12px;padding:10px;margin-bottom:16px}

/* Logo propio */
.brand{font-weight:400;letter-spacing:-.01em;font-size:16px;gap:10px;color:#eaecef}
.logo{width:27px;height:27px;flex-shrink:0}
.brand-txt{font-weight:400;color:#9aa4b3}
.brand-txt b{color:#eaecef;font-weight:600}
/* Sidebar más prolija */
.nav{transition:background .12s ease,color .12s ease;border-radius:8px}
.cnav{transition:background .1s ease,color .1s ease}
.sidebar::-webkit-scrollbar{width:7px}
.sidebar::-webkit-scrollbar-thumb{background:#2b3139;border-radius:4px}
.sidebar::-webkit-scrollbar-thumb:hover{background:#3a4453}

/* Paneles del Control con la misma jerarquía */
.panel{border-radius:12px}
.panel-h{font-size:12.5px;font-weight:600;letter-spacing:.02em}

/* Scroll general más sutil */
::-webkit-scrollbar{width:9px;height:9px}
::-webkit-scrollbar-thumb{background:#2b3139;border-radius:5px}
::-webkit-scrollbar-thumb:hover{background:#3a4453}

/* --- Correcciones de contraste (auditoría Impeccable 02-ago) --- */
/* Azul de texto más claro: legible sobre los fondos oscuros (>= 4.5:1). */
.verdet,.pill-go,.mlink,.mgo,.mlink:hover,.nav.active,.cnav.active,.brand{color:#5b91ff}
/* Texto secundario un punto más grande donde era muy chico. */
.meta,.lvls,.dtl-meta,.upd{font-size:12.5px}
"""


_MODAL_Y_JS = (
    "<div id='modal' class='modal' onclick='if(event.target===this)cerrar()'>"
    "<div class='mcard'><span class='mclose' onclick='cerrar()'>✕</span><div id='mbody'></div></div></div>"
    "<div id='loading' class='loading'><i class='fa-solid fa-magnifying-glass-chart' style='font-size:34px'></i>"
    "<div>Escaneando el mercado…</div>"
    "<div class='muted' style='font-size:12px'>Cuantas más monedas, más tarda.</div>"
    "<button class='btn' onclick='cancelarScan()' "
    "style='background:#2b3139;color:#eaecef;margin-top:6px'>"
    "<i class='fa-solid fa-xmark'></i> Cancelar</button></div>"
    "<script>"
    "function cancelarScan(){if(window.stop)window.stop();"
    "document.getElementById('loading').style.display='none';}"
    "function abrir(i){var m=document.getElementById('mbody');"
    "m.innerHTML='<div style=\"padding:30px;text-align:center;color:#9aa4b3\">Cargando…</div>';"
    "document.getElementById('modal').style.display='flex';"
    "fetch('/detalle?id='+i).then(function(r){return r.text();}).then(function(h){m.innerHTML=h;});}"
    "function abrirForm(i){var m=document.getElementById('mbody');"
    "m.innerHTML='<div style=\"padding:30px;text-align:center;color:#9aa4b3\">Cargando…</div>';"
    "document.getElementById('modal').style.display='flex';"
    "fetch('/detalle_form?id='+i).then(function(r){return r.text();}).then(function(h){m.innerHTML=h;});}"
    "function cerrar(){document.getElementById('modal').style.display='none';}"
    "function scanCat(cat){document.getElementById('loading').style.display='flex';"
    "location.href='/scan?cat='+encodeURIComponent(cat);}"
    "function scanForce(cat){document.getElementById('loading').style.display='flex';"
    "location.href='/scan?force=1&cat='+encodeURIComponent(cat);}"
    "function tab(name){var ps=document.querySelectorAll('.pane');"
    "for(var i=0;i<ps.length;i++)ps[i].classList.remove('active');"
    "var el=document.getElementById('pane-'+name);if(el)el.classList.add('active');"
    "var ks=document.querySelectorAll('.kpi');"
    "for(var j=0;j<ks.length;j++)ks[j].classList.toggle('active',ks[j].dataset.tab===name);}"
    "function cargarDB(){var b=document.getElementById('db-body');"
    "b.innerHTML='<div style=\"padding:30px;text-align:center;color:#9aa4b3\">Calculando…</div>';"
    "fetch('/conclusiones').then(function(r){return r.text();}).then(function(h){b.innerHTML=h;});}"
    "function filtrar(dir,btn){var bs=document.querySelectorAll('.fbtn');"
    "for(var i=0;i<bs.length;i++)bs[i].classList.remove('active');btn.classList.add('active');"
    "var cs=document.querySelectorAll('.card');for(var j=0;j<cs.length;j++){"
    "cs[j].style.display=(dir==='todos'||cs[j].dataset.dir===dir)?'':'none';}}"
    "function buscarMon(){var q=document.getElementById('qmon').value.toUpperCase();"
    "var rs=document.querySelectorAll('.mrow');"
    "for(var i=0;i<rs.length;i++){rs[i].style.display=rs[i].dataset.sym.indexOf(q)>=0?'':'none';}}"
    "</script>")


def _pane_db_placeholder():
    return ('<div id="db-body"><div class="empty"><i class="fa-solid fa-database"></i>'
            '<p>Qué criptos vienen cumpliendo mejor el ABC, con tus propias señales acumuladas.</p>'
            '<button class="btn" onclick="cargarDB()" style="margin-top:14px">'
            '<i class="fa-solid fa-rotate"></i> Calcular conclusiones</button></div></div>')


def _conclusiones():
    """Lee signals_log.csv, calcula el resultado REAL de cada setup formado y lo
       agrega por cripto (winrate + expectancy) para ver cuáles funcionan mejor."""
    import csv as _csv
    LOG = "signals_log.csv"
    try:
        with open(LOG, newline="", encoding="utf-8") as fh:
            filas = list(_csv.DictReader(fh))
    except FileNotFoundError:
        return ('<div class="empty"><i class="fa-solid fa-hourglass-start"></i>'
                '<p>Todavía no hay señales registradas. Escaneá varias veces a lo largo '
                'de los días y la base se llena sola.</p></div>')
    # dedup por setup
    vistos, unicas = set(), []
    for row in filas:
        k = (row["symbol"], row["tf"], row["dir"], row["fecha_C"])
        if k not in vistos:
            vistos.add(k)
            unicas.append(row)
    # Agregación por cripto con la MISMA métrica del estudio validado:
    # ¿se dio la corrección tras el retest de A? (sin stops ni PnL)
    porcoin = {}
    for row in unicas:
        sym = row["symbol"]
        d = porcoin.setdefault(sym, {"fav": [], "con": [], "pend": 0})
        velas = fetch_klines(sym, row["tf"], 500)
        if not velas:
            d["pend"] += 1
            continue
        try:
            nivel = float(row["entrada"])
            det = dt.datetime.strptime(row["fecha_detectado"], "%Y-%m-%d %H:%M") + dt.timedelta(hours=3)
            ini = int(det.replace(tzinfo=dt.timezone.utc).timestamp() * 1000)
        except Exception:
            d["pend"] += 1
            continue
        i0 = next((i for i, c in enumerate(velas) if c["time"] >= ini), None)
        ent = None if i0 is None else next(
            (j for j in range(i0, min(len(velas), i0 + 200))
             if velas[j]["low"] <= nivel <= velas[j]["high"]), None)
        if ent is None:
            d["pend"] += 1
            continue
        fav = con = 0.0
        for j in range(ent + 1, min(len(velas), ent + 96)):
            hi, lo = velas[j]["high"], velas[j]["low"]
            if row["dir"] == "short":
                fav = max(fav, (nivel - lo) / nivel * 100)
                con = max(con, (hi - nivel) / nivel * 100)
            else:
                fav = max(fav, (hi - nivel) / nivel * 100)
                con = max(con, (nivel - lo) / nivel * 100)
        d["fav"].append(fav)
        d["con"].append(con)

    def _pct2(d):
        f = d["fav"]
        return (sum(1 for x in f if x >= 2.0) / len(f) * 100) if f else -1

    orden = sorted(porcoin.items(), key=lambda kv: _pct2(kv[1]), reverse=True)
    filas_html = ""
    tot_fav = []
    for sym, d in orden:
        f = d["fav"]
        n = len(f)
        tot_fav += f
        if n == 0:
            p2 = med = ruido = "—"
            colr = "#9aa4b3"
        else:
            pv = sum(1 for x in f if x >= 2.0) / n * 100
            p2 = f"{pv:.0f}%"
            med = f"{sorted(f)[n // 2]:.1f}%"
            ruido = f"{sorted(d['con'])[n // 2]:.1f}%"
            colr = "#0ecb81" if pv >= 68 else ("#eaecef" if pv >= 59 else "#f6465d")
        filas_html += (f"<tr><td>{sym.replace('-USDT', '')}</td><td>{n}</td>"
                       f"<td style='color:{colr};font-weight:600'>{p2}</td>"
                       f"<td>{med}</td><td>{ruido}</td><td>{d['pend']}</td></tr>")
    n_tot = len(tot_fav)
    if n_tot:
        pv = sum(1 for x in tot_fav if x >= 2.0) / n_tot * 100
        mejor = orden[0][0].replace('-USDT', '') if orden and orden[0][1]["fav"] else "—"
        concl = (f"<div class='dtl-guia' style='margin-bottom:14px'>"
                 f"<b>{n_tot} ABC medidos</b> · se dio la corrección (≥2%) en <b>{pv:.0f}%</b> de los casos. "
                 f"Referencia: el estudio sobre 5.438 casos da <b>68%</b>, y entrar al azar da <b>59%</b>. "
                 f"Mejor cripto por ahora: <b>{mejor}</b>.<br>"
                 f"Ojo: con pocas señales esto no concluye nada — se vuelve confiable a medida que "
                 f"se acumulan. Verde = por encima del 68% esperado · rojo = por debajo del azar.</div>")
    else:
        concl = ("<div class='dtl-guia' style='margin-bottom:14px'>Todavía no hay ABC medidos "
                 "(las señales son muy nuevas o el precio no volvió al nivel de A). Volvé en unos días.</div>")
    return (concl + "<table class='dtl-tab'>"
            "<tr><td><b>Cripto</b></td><td><b>ABC</b></td><td><b>Se dio (≥2%)</b></td>"
            "<td><b>Mov. mediano</b></td><td><b>Ruido</b></td><td><b>Pend.</b></td></tr>"
            + filas_html + "</table>")


def _shell(titulo, activo, contenido):
    return ("<!DOCTYPE html><html lang='es'><head><meta charset='UTF-8'>"
            "<meta name='viewport' content='width=device-width,initial-scale=1'>"
            f"<title>ABC Scanner · {titulo}</title>"
            "<link rel='stylesheet' href='https://cdnjs.cloudflare.com/ajax/libs/font-awesome/6.5.1/css/all.min.css'>"
            "<link rel=\"icon\" href=\"data:image/svg+xml,<svg xmlns='http://www.w3.org/2000/svg' viewBox='0 0 32 32'><rect width='32' height='32' rx='7' fill='%232b6cff'/><polyline points='6,21 12,12 16,17 22,8 27,14' fill='none' stroke='%23ffffff' stroke-width='2.6' stroke-linecap='round' stroke-linejoin='round'/></svg>\">"
            "<link rel='preconnect' href='https://fonts.googleapis.com'>"
            "<link rel='preconnect' href='https://fonts.gstatic.com' crossorigin>"
            "<link href='https://fonts.googleapis.com/css2?family=IBM+Plex+Sans:wght@400;500;600;700&display=swap' rel='stylesheet'>"
            "<style>" + _ESTILO_DASH + _EXTRA_CSS + "</style></head><body><div class='app'>"
            "<aside class='sidebar'>"
            f"<div class='brand'>{_LOGO}</div>"
            f"<nav>{_menu(activo)}</nav><div class='sfoot'>v4 · 15m · trailing 3R/2R</div></aside>"
            f"<main class='main'>{contenido}</main></div>" + _MODAL_Y_JS + "</body></html>")


def _kpi_ctrl(val, label, color, icon):
    return (f'<div class="kpi"><div class="kpi-ic" style="color:{color}"><i class="fa-solid {icon}"></i></div>'
            f'<div><div class="kpi-val" style="color:{color}">{val}</div>'
            f'<div class="kpi-lbl">{label}</div></div></div>')


def _equity_svg(eq):
    if len(eq) < 2:
        return ("<div class='muted' style='padding:24px 0;text-align:center'>"
                "Cargá trades y vas a ver tu curva de equity acá.</div>")
    W, H, pad = 460, 150, 14
    lo, hi = min(eq), max(eq)
    rng = (hi - lo) or 1
    X = lambda i: pad + i / (len(eq) - 1) * (W - 2 * pad)
    Y = lambda vv: pad + (hi - vv) / rng * (H - 2 * pad)
    pts = " ".join(f"{X(i):.1f},{Y(v):.1f}" for i, v in enumerate(eq))
    colc = "#0ecb81" if eq[-1] >= eq[0] else "#f6465d"
    area = f"{X(0):.1f},{Y(lo):.1f} " + pts + f" {X(len(eq) - 1):.1f},{Y(lo):.1f}"
    return (f"<svg viewBox='0 0 {W} {H}' width='100%'>"
            f"<polygon points='{area}' fill='{colc}' opacity='0.08'/>"
            f"<polyline points='{pts}' fill='none' stroke='{colc}' stroke-width='2'/></svg>")


def _vista_mercados():
    """Explorador de mercados: todas las monedas de BingX, con favoritos y buscador."""
    syms = filtrar_estandar(simbolos_todos() or sorted({s for lst in CATEGORIAS.values() for s in lst}))
    favs = set(_cargar_diario().get("favoritos", []))
    est = simbolos_estandar()
    en_cat = {}
    for c, lst in CATEGORIAS.items():
        for s in lst:
            en_cat.setdefault(s, []).append(c)

    def fila(s):
        nom = s.replace("-USDT", "")
        es_fav = s in favs
        ico = "fa-solid fa-star" if es_fav else "fa-regular fa-star"
        colr = "#f0b90b" if es_fav else "#a3abb8"
        cats = " · ".join(en_cat.get(s, [])[:2]) or "—"
        return (f'<div class="mrow" data-sym="{nom}">'
                f'<form method="post" action="/fav" style="margin:0">'
                f'<input type="hidden" name="sym" value="{s}">'
                f'<button class="xstar" style="color:{colr}" title="Favorito"><i class="{ico}"></i></button></form>'
                f'<a class="mlink" href="/moneda?sym={quote(s, safe="")}">{nom}</a>'
                f'<span class="mcat">{cats}</span>'
                f'<a class="mgo" href="/moneda?sym={quote(s, safe="")}">buscar setup →</a></div>')

    lista_fav = "".join(fila(s) for s in syms if s in favs)
    lista_all = "".join(fila(s) for s in syms)
    bloque_fav = (f'<div class="panel"><div class="panel-h"><i class="fa-solid fa-star"></i>'
                  f'Favoritos ({len(favs)})</div>{lista_fav}</div>') if favs else (
        '<div class="panel"><div class="panel-h"><i class="fa-solid fa-star"></i>Favoritos</div>'
        '<div class="muted">Todavía no marcaste ninguna. Tocá la estrella de cualquier moneda '
        'para tenerla a mano y escanearla desde el menú lateral.</div></div>')

    contenido = (
        "<header class='topbar'><div><h1>Mercados</h1>"
        f"<div class='upd'><i class='fa-solid fa-list'></i> {len(syms)} monedas · "
        + ("filtrando por tu lista de <b>Futuros Estándar</b>" if est else
           "sin filtro de Futuros Estándar — cargá <b>futuros_estandar.txt</b> para filtrar")
        + " · tocá una para buscarle setup</div></div></header>"
        + bloque_fav
        + '<div class="panel"><div class="panel-h"><i class="fa-solid fa-magnifying-glass"></i>Todas las monedas</div>'
        + '<input id="qmon" placeholder="Buscar moneda…" oninput="buscarMon()" style="width:100%;margin-bottom:12px">'
        + f'<div class="mlist">{lista_all}</div></div>')
    return _shell("Mercados", "mercados", contenido)


def _vista_moneda(sym):
    """Escanea UNA moneda y muestra sus setups (o avisa que no hay)."""
    global _setups_flat, _form_flat
    _setups_flat, _form_flat = [], []
    armados, por_armarse, recientes, formandose = escanear(watchlist=[sym])
    nom = sym.replace("-USDT", "")
    favs = set(_cargar_diario().get("favoritos", []))
    es_fav = sym in favs
    ico = "fa-solid fa-star" if es_fav else "fa-regular fa-star"
    colr = "#f0b90b" if es_fav else "#a3abb8"

    bloques = ""
    for lst, tit, est, col in ((armados, "Armados — entrá ahora", "ARMADO", "#0ecb81"),
                               (por_armarse, "Por armarse", "POR ARMARSE", "#f0b90b"),
                               (recientes, "Formados", "FORMADO", "#9aa4b3")):
        g = _grid(lst, est, col)
        if g:
            bloques += f'<div class="pane-h"><h2>{tit}</h2></div>{g}'
    if formandose:
        cf = "".join(_card_form(f, s2, tf, tend) for s2, tf, f, tend in formandose)
        bloques += f'<div class="pane-h"><h2>Formándose</h2></div><div class="grid">{cf}</div>'
    if not bloques:
        bloques = _vacio(f"{nom} no tiene ningún ABC válido en este momento. "
                         "Marcala como favorita para tenerla a mano y volver a revisarla.")

    contenido = (
        "<header class='topbar'><div>"
        f"<h1>{nom}</h1>"
        f"<div class='upd'><i class='fa-regular fa-clock'></i> {dt.datetime.now().strftime('%Y-%m-%d %H:%M')} · "
        f"escaneo individual</div></div>"
        f"<div class='actions'>"
        f"<form method='post' action='/fav' style='margin:0'>"
        f"<input type='hidden' name='sym' value='{sym}'>"
        f"<input type='hidden' name='volver' value='/moneda?sym={quote(sym, safe='')}'>"
        f"<button class='btn' style='background:#2b3139;color:{colr}'>"
        f"<i class='{ico}'></i> {'Quitar de favoritos' if es_fav else 'Agregar a favoritos'}</button></form>"
        f"<a class='btn' href='/mercados'><i class='fa-solid fa-list'></i> Mercados</a>"
        "</div></header>" + bloques)
    return _shell(nom, "mercados", contenido)


def _vista_control():
    dd = _cargar_diario()
    ini = float(dd.get("balance_inicial") or 0)
    obj = float(dd.get("objetivo") or 1000)
    trades = dd.get("trades", [])

    def _pnl(t):
        try:
            return float(t.get("pnl", 0))
        except Exception:
            return 0.0

    pnl = sum(_pnl(t) for t in trades)
    balance = ini + pnl
    n = len(trades)
    wins = sum(1 for t in trades if _pnl(t) > 0)
    wr = (wins / n * 100) if n else 0
    roi = (pnl / ini * 100) if ini else 0
    prog = max(0.0, min(100.0, (balance / obj * 100) if obj else 0))
    col_bal = "#0ecb81" if balance >= ini else "#f6465d"
    col_pnl = "#0ecb81" if pnl >= 0 else "#f6465d"

    kpis = ("<section class='kpis'>"
            + _kpi_ctrl(f"${balance:,.2f}", "Balance actual", col_bal, "fa-wallet")
            + _kpi_ctrl(f"{pnl:+,.2f}", "P&L total (USDT)", col_pnl, "fa-coins")
            + _kpi_ctrl(f"{roi:+.1f}%", "ROI", col_pnl, "fa-percent")
            + _kpi_ctrl(f"{wr:.0f}%", f"Winrate ({wins}/{n})", "#4b8bff", "fa-trophy")
            + "</section>")

    bal_form = (f"<form method='post' action='/balance' class='row'>"
                f"<input type='number' step='any' name='balance_inicial' value='{ini:g}' placeholder='Balance inicial'>"
                f"<input type='number' step='any' name='objetivo' value='{obj:g}' placeholder='Objetivo'>"
                f"<button class='btn' type='submit'>Guardar</button></form>"
                f"<div class='bar-out'><div class='bar-in' style='width:{prog:.1f}%'></div></div>"
                f"<div class='muted'>${balance:,.2f} de ${obj:,.0f} · {prog:.1f}% del objetivo</div>")

    eq = [ini]
    for t in trades:
        eq.append(eq[-1] + _pnl(t))

    hoy = dt.datetime.now().strftime("%Y-%m-%d")
    trade_form = (f"<form method='post' action='/trade' class='tform'>"
                  f"<input name='fecha' type='date' value='{hoy}'>"
                  f"<input name='symbol' placeholder='Cripto (ej. MORPHO)' required>"
                  f"<select name='dir'><option value='long'>Long 🔺</option><option value='short'>Short 🔻</option></select>"
                  f"<input name='pnl' type='number' step='any' placeholder='Resultado en USDT (+/-)' required>"
                  f"<input name='r' type='number' step='any' placeholder='R (opcional)'>"
                  f"<input name='nota' placeholder='Nota (opcional)'>"
                  f"<button class='btn' type='submit'>+ Agregar trade</button></form>")

    filas = ""
    for i in range(n - 1, -1, -1):
        t = trades[i]
        p = _pnl(t)
        c = "#0ecb81" if p >= 0 else "#f6465d"
        flecha = "🔻" if t.get("dir") == "short" else "🔺"
        filas += (f"<tr><td>{t.get('fecha', '')}</td><td>{t.get('symbol', '')}</td>"
                  f"<td>{flecha}</td><td style='color:{c};font-weight:600'>{p:+.2f}</td>"
                  f"<td>{t.get('r', '') or '—'}</td><td class='muted'>{t.get('nota', '')}</td>"
                  f"<td><form method='post' action='/trade_del' style='margin:0'>"
                  f"<input type='hidden' name='idx' value='{i}'>"
                  f"<button class='xdel' title='Borrar'>✕</button></form></td></tr>")
    if filas:
        tabla = (f"<table class='jtab'><tr><th>Fecha</th><th>Cripto</th><th>Dir</th>"
                 f"<th>P&amp;L</th><th>R</th><th>Nota</th><th></th></tr>{filas}</table>")
    else:
        tabla = _vacio("Todavía no cargaste ningún trade. Agregá el primero con el formulario de arriba.")

    contenido = (
        "<header class='topbar'><div><h1>Control personal</h1>"
        "<div class='upd'><i class='fa-solid fa-wallet'></i> Tu balance, tus trades reales y tus estadísticas</div>"
        "</div></header>"
        + kpis
        + "<div class='ctrl-grid'>"
        + f"<div class='panel'><div class='panel-h'><i class='fa-solid fa-wallet'></i>Balance y objetivo</div>{bal_form}</div>"
        + f"<div class='panel'><div class='panel-h'><i class='fa-solid fa-chart-line'></i>Curva de equity</div>{_equity_svg(eq)}</div>"
        + "</div>"
        + f"<div class='panel'><div class='panel-h'><i class='fa-solid fa-plus'></i>Cargar un trade tuyo</div>{trade_form}</div>"
        + f"<div class='panel'><div class='panel-h'><i class='fa-solid fa-book'></i>Mis trades</div>{tabla}</div>"
    )
    return _shell("Control personal", "control", contenido)


def construir_pagina(cat="Populares", force=False):
    global _setups_flat, _form_flat
    _setups_flat = []
    _form_flat = []
    if cat == "Favoritos":
        coins = _cargar_diario().get("favoritos", []) or CATEGORIAS["Populares"]
    elif cat == "Todas":
        # "Todas" = las ~200 de más volumen (rápido y sin ABC falsos de ilíquidas).
        coins = simbolos_liquidos(200) or simbolos_todos()[:200]
        if not coins:
            coins = sorted({s for lst in CATEGORIAS.values() for s in lst})
    else:
        coins = CATEGORIAS.get(cat) or CATEGORIAS["Populares"]
    coins = filtrar_estandar(coins)        # solo lo que operás en Futuros Estándar

    # Caché: reabrir una categoría escaneada hace poco es instantáneo.
    cache = _SCAN_CACHE.get(cat)
    edad = (time.time() - cache[0]) if cache else 9e9
    if cache and not force and edad < CACHE_SEG:
        armados, por_armarse, recientes, formandose = cache[1]
        cache_txt = f" · guardado hace {int(edad)}s (apretá «Escanear» para refrescar)"
    else:
        armados, por_armarse, recientes, formandose = escanear(watchlist=coins)
        _SCAN_CACHE[cat] = (time.time(), (armados, por_armarse, recientes, formandose))
        cache_txt = ""
    ahora = dt.datetime.now().strftime("%Y-%m-%d %H:%M")
    # ÉLITE = onda A ≥6% + contra-tendencia (el mejor grupo del estudio: 86%).
    # Los marca el motor con s["elite"]. Van en su propia pestaña, sin mezclarse.
    accionables = armados + por_armarse
    elite = sorted([t for t in accionables if t[3].get("elite")],
                   key=lambda x: x[0], reverse=True)
    # Recomendadas = prob ≥75%, EXCLUYENDO las élite (para no duplicarlas).
    recomendadas = sorted([t for t in accionables if t[0] >= 7.5 and not t[3].get("elite")],
                          key=lambda x: x[0], reverse=True)

    # Formándose que YA cumplen las dos condiciones élite (onda A ≥6% + contra-
    # tendencia). Todavía les falta cerrar la C, pero se cazan con tiempo.
    eli_form = [(sym, tf, f, tend) for sym, tf, f, tend in formandose
                if f.get("elite_potencial")]

    # contenido de cada pestaña (una subsección por pane)
    if elite or eli_form:
        partes = ""
        if elite:
            partes += ('<div class="pane-h"><h2>Listos para entrar</h2>'
                       '<span>Onda A ≥6% contra-tendencia, la C ya cruzó A.</span></div>'
                       + _grid(elite, "⭐ ÉLITE", "#f0b90b"))
        if eli_form:
            cf = "".join(_card_form(f, s2, tf, tend) for s2, tf, f, tend in eli_form)
            partes += ('<div class="pane-h" style="margin-top:20px"><h2>Formándose — cazalos con tiempo</h2>'
                       '<span>Ya tienen onda A ≥6% contra-tendencia; falta que la C confirme.</span></div>'
                       f'<div class="grid">{cf}</div>')
        pane_eli = partes
    else:
        pane_eli = _vacio("No hay setups élite ni formándose élite ahora. Son los de onda A ≥6% yendo CONTRA la tendencia de fondo — el grupo con 86% de probabilidad en el estudio. Son raros: ~2% del total.")
    pane_rec = (_grid(recomendadas, "RECOMENDADA", "#0ecb81") if recomendadas
                else _vacio("No hay recomendadas ahora. Son las de probabilidad estimada ≥ 75%: onda A bien amplia + C que se pasa del nivel de A."))
    pane_arm = _grid(armados, "ARMADO", "#0ecb81") or _vacio("Ningún setup armado para entrar ahora.")
    pane_por = _grid(por_armarse, "POR ARMARSE", "#f0b90b") or _vacio("Nada por armarse cerca del nivel de entrada.")
    pane_rct = _grid(recientes, "FORMADO", "#9aa4b3") or _vacio("Ningún ABC ya formado por ahora.")
    if formandose:
        tot_f = len(formandose)
        cards_f = "".join(_card_form(f, sym, tf, tend)
                          for sym, tf, f, tend in formandose[:MAX_TARJETAS])
        av_f = (f'<div class="muted" style="margin-bottom:10px">Mostrando {MAX_TARJETAS} '
                f'de {tot_f} encontradas.</div>') if tot_f > MAX_TARJETAS else ""
        pane_frm = f'{av_f}<div class="grid">{cards_f}</div>'
    else:
        pane_frm = _vacio("Ninguna estructura formándose ahora.")

    # pestaña activa por defecto = la primera ENTERABLE que tenga algo (los formados van al final)
    orden = [("eli", elite or eli_form), ("rec", recomendadas), ("arm", armados),
             ("por", por_armarse), ("frm", formandose), ("rct", recientes)]
    act = next((t for t, l in orden if l), "eli")

    panes = (_pane("eli", "<i class='fa-solid fa-crown'></i>Élite",
                   "Lo mejor de lo mejor: onda A ≥6% CONTRA la tendencia de fondo. En el estudio (431 casos, estable) dieron la corrección el 86% de las veces, con movimiento mediano del 5%.",
                   pane_eli, act == "eli")
             + _pane("rec", "<i class='fa-solid fa-star'></i>Recomendadas",
                   "Probabilidad estimada ≥75% de que se dé la corrección (calibrado con 5.438 casos reales).",
                   pane_rec, act == "rec")
             + _pane("arm", "<i class='fa-solid fa-crosshairs'></i>Armados — entrá ahora",
                     "El precio está en el retest de A. Momento de entrar.", pane_arm, act == "arm")
             + _pane("por", "<i class='fa-solid fa-hourglass-half'></i>Por armarse",
                     "C ya cruzó A y el precio está cerca del nivel de entrada. Esperá el retest.", pane_por, act == "por")
             + _pane("frm", "<i class='fa-solid fa-seedling'></i>Formándose — atento a estos",
                     "A y B listos, la C en desarrollo. Son los que vas a poder entrar. Clickealos para ver el plan.",
                     pane_frm, act == "frm")
             + _pane("rct", "<i class='fa-solid fa-circle-check'></i>Formados",
                     "ABC que ya se cumplieron. Para estudiar y alimentar la base de datos.", pane_rct, act == "rct")
             + _pane("db", "<i class='fa-solid fa-chart-simple'></i>Conclusiones",
                     "Qué criptos vienen funcionando mejor, según los resultados acumulados de los formados.",
                     _pane_db_placeholder(), False))

    kpis = (_kpi("fa-solid fa-crown", len(elite) + len(eli_form), "Élite", "#f0b90b", "eli", act == "eli")
            + _kpi("fa-solid fa-star", len(recomendadas), "Recomendadas", "#0ecb81", "rec", act == "rec")
            + _kpi("fa-solid fa-crosshairs", len(armados), "Armados", "#0ecb81", "arm", act == "arm")
            + _kpi("fa-solid fa-hourglass-half", len(por_armarse), "Por armarse", "#f0b90b", "por", act == "por")
            + _kpi("fa-solid fa-seedling", len(formandose), "Formándose", "#5b91ff", "frm", act == "frm")
            + _kpi("fa-solid fa-circle-check", len(recientes), "Formados", "#9aa4b3", "rct", act == "rct")
            + _kpi("fa-solid fa-database", "", "Conclusiones", "#5b91ff", "db", False))
    menu = _menu("setups")

    return ("<!DOCTYPE html><html lang='es'><head><meta charset='UTF-8'>"
            "<meta name='viewport' content='width=device-width,initial-scale=1'>"
            "<title>ABC Scanner</title>"
            "<link rel='stylesheet' href='https://cdnjs.cloudflare.com/ajax/libs/font-awesome/6.5.1/css/all.min.css'>"
            "<link rel=\"icon\" href=\"data:image/svg+xml,<svg xmlns='http://www.w3.org/2000/svg' viewBox='0 0 32 32'><rect width='32' height='32' rx='7' fill='%232b6cff'/><polyline points='6,21 12,12 16,17 22,8 27,14' fill='none' stroke='%23ffffff' stroke-width='2.6' stroke-linecap='round' stroke-linejoin='round'/></svg>\">"
            "<link rel='preconnect' href='https://fonts.googleapis.com'>"
            "<link rel='preconnect' href='https://fonts.gstatic.com' crossorigin>"
            "<link href='https://fonts.googleapis.com/css2?family=IBM+Plex+Sans:wght@400;500;600;700&display=swap' rel='stylesheet'>"
            "<style>" + _ESTILO_DASH + _EXTRA_CSS + "</style></head><body><div class='app'>"
            "<aside class='sidebar'>"
            f"<div class='brand'>{_LOGO}</div>"
            f"<nav>{menu}</nav>{_cat_nav(cat)}"
            f"<div class='sfoot'>v4 · 15m · probabilidad calibrada</div></aside>"
            "<main class='main'><header class='topbar'>"
            "<div><h1>Setups del mercado</h1>"
            f"<div class='upd'><i class='fa-regular fa-clock'></i> Actualizado {ahora} · "
            f"categoría <b>{cat}</b> · <b>{len(coins)}</b> monedas{cache_txt}</div></div>"
            "<div class='actions'><div class='filtros'>"
            "<button class='fbtn active' onclick=\"filtrar('todos',this)\">Todos</button>"
            "<button class='fbtn' onclick=\"filtrar('long',this)\">🔺 Long</button>"
            "<button class='fbtn' onclick=\"filtrar('short',this)\">🔻 Short</button></div>"
            f"<button class='btn' onclick=\"scanForce('{cat}')\"><i class='fa-solid fa-rotate'></i> Escanear ahora</button>"
            "</div></header>"
            f"<section class='kpis tabs'>{kpis}</section><section class='panes'>{panes}</section></main></div>"
            + _MODAL_Y_JS + "</body></html>")


class Handler(http.server.BaseHTTPRequestHandler):
    def _send(self, html):
        try:
            self.send_response(200)
            self.send_header("Content-Type", "text/html; charset=utf-8")
            self.end_headers()
            self.wfile.write(html.encode("utf-8"))
        except (ConnectionAbortedError, ConnectionResetError, BrokenPipeError):
            pass          # el navegador cortó (canceló / refrescó): no es un problema

    def handle_one_request(self):
        try:
            super().handle_one_request()
        except (ConnectionAbortedError, ConnectionResetError, BrokenPipeError):
            self.close_connection = True

    def do_GET(self):
        if self.path.startswith("/detalle_form"):
            try:
                idx = int(parse_qs(urlparse(self.path).query).get("id", ["-1"])[0])
                html = _detalle_form(idx)
            except Exception as e:
                html = f"<p>Error: {e}</p>"
            self._send(html)
        elif self.path.startswith("/detalle"):
            try:
                idx = int(parse_qs(urlparse(self.path).query).get("id", ["-1"])[0])
                html = _detalle_full(idx)
            except Exception as e:
                html = f"<p>Error: {e}</p>"
            self._send(html)
        elif self.path.startswith("/conclusiones"):
            try:
                html = _conclusiones()
            except Exception as e:
                html = f"<p>Error: {e}</p>"
            self._send(html)
        elif self.path.startswith("/control"):
            try:
                html = _vista_control()
            except Exception as e:
                html = f"<h1>Error</h1><pre>{e}</pre>"
            self._send(html)
        elif self.path.startswith("/mercados"):
            try:
                html = _vista_mercados()
            except Exception as e:
                html = f"<h1>Error</h1><pre>{e}</pre>"
            self._send(html)
        elif self.path.startswith("/moneda"):
            try:
                sym = parse_qs(urlparse(self.path).query).get("sym", [""])[0]
                html = _vista_moneda(sym) if sym else "<p>Falta el símbolo.</p>"
            except Exception as e:
                html = f"<h1>Error</h1><pre>{e}</pre>"
            self._send(html)
        elif self.path.startswith("/vivo"):
            try:
                html = _vivo(parse_qs(urlparse(self.path).query))
            except Exception as e:
                html = f"<p>Error: {e}</p>"
            self._send(html)
        elif self.path.startswith("/seguir"):
            try:
                html = _vista_seguir(parse_qs(urlparse(self.path).query))
            except Exception as e:
                html = f"<h1>Error</h1><pre>{e}</pre>"
            self._send(html)
        elif self.path == "/" or self.path.startswith("/scan"):
            try:
                q = parse_qs(urlparse(self.path).query)
                cat = q.get("cat", ["Populares"])[0]
                force = q.get("force", ["0"])[0] == "1"
                html = construir_pagina(cat, force)
            except Exception as e:
                html = f"<h1>Error en el escaneo</h1><pre>{e}</pre>"
            self._send(html)
        else:
            self.send_response(404)
            self.end_headers()

    def do_POST(self):
        length = int(self.headers.get("Content-Length", 0) or 0)
        body = self.rfile.read(length).decode("utf-8") if length else ""
        form = parse_qs(body)
        g = lambda k, d="": form.get(k, [d])[0]
        dd = _cargar_diario()
        if self.path.startswith("/fav"):
            sym = g("sym")
            if sym:
                favs = dd.setdefault("favoritos", [])
                if sym in favs:
                    favs.remove(sym)
                else:
                    favs.append(sym)
                _guardar_diario(dd)
            self.send_response(303)
            self.send_header("Location", g("volver") or "/mercados")
            self.end_headers()
            return
        if self.path.startswith("/balance"):
            try:
                dd["balance_inicial"] = float(g("balance_inicial", "0") or 0)
            except Exception:
                pass
            try:
                dd["objetivo"] = float(g("objetivo", "1000") or 1000)
            except Exception:
                pass
            _guardar_diario(dd)
        elif self.path.startswith("/trade_del"):
            try:
                idx = int(g("idx", "-1"))
                if 0 <= idx < len(dd["trades"]):
                    dd["trades"].pop(idx)
                    _guardar_diario(dd)
            except Exception:
                pass
        elif self.path.startswith("/trade"):
            try:
                dd["trades"].append({
                    "fecha": g("fecha") or dt.datetime.now().strftime("%Y-%m-%d"),
                    "symbol": (g("symbol") or "").upper().replace("-USDT", "").strip(),
                    "dir": g("dir", "long"),
                    "pnl": float(g("pnl", "0") or 0),
                    "r": g("r", ""),
                    "nota": g("nota", ""),
                })
                _guardar_diario(dd)
            except Exception:
                pass
        self.send_response(303)
        self.send_header("Location", "/control")
        self.end_headers()

    def log_message(self, *a):
        pass


def _auto_scan():
    """Escanea solo cada AUTO_SCAN_MIN minutos para ir acumulando la base de datos.
       Corre en segundo plano mientras el servidor esté abierto."""
    while True:
        time.sleep(max(1, AUTO_SCAN_MIN) * 60)
        try:
            favs = _cargar_diario().get("favoritos", [])
            coins = filtrar_estandar(favs or CATEGORIAS["Populares"])
            hora = dt.datetime.now().strftime("%H:%M")
            print(f"\n   [auto {hora}] escaneando {len(coins)} monedas en segundo plano…")
            escanear(watchlist=coins)      # escanear() ya registra en signals_log.csv
        except Exception as e:
            print(f"   [auto] error: {e}")


def main():
    print("=" * 60)
    print(f"  ABC Scanner web → http://localhost:{PORT}")
    print("  Se abre solo en el navegador. Dejá esta ventana abierta.")
    print("  Ctrl+C para cerrar el servidor.")
    if AUTO_SCAN_MIN > 0:
        print(f"  🔄 Escaneo automático cada {AUTO_SCAN_MIN} min (llena la base de datos solo).")
    print("=" * 60)
    if AUTO_SCAN_MIN > 0:
        threading.Thread(target=_auto_scan, daemon=True).start()
    try:
        webbrowser.open(f"http://localhost:{PORT}")
    except Exception:
        pass
    # ThreadingHTTPServer: si no, un escaneo largo bloquea TODO el servidor y
    # ni siquiera podés cancelarlo o navegar a otra sección.
    with http.server.ThreadingHTTPServer(("", PORT), Handler) as httpd:
        try:
            httpd.serve_forever()
        except KeyboardInterrupt:
            print("\n  Servidor cerrado.")


if __name__ == "__main__":
    main()
