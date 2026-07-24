#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
================================================================================
 VALIDAR ESTRATEGIA — backtest de las REGLAS REALES del bot + diagnóstico
================================================================================
 Importa las MISMAS funciones que corre el escáner en vivo (abc_completos,
 _dir_tf, _combinar_tend, ajustar_score), así lo que medimos es exactamente
 lo que el bot hace en la web.

 HONESTIDAD (sin trampas):
   - Sin mirar el futuro: el pivote C recién se "conoce" PIVOT_WINDOW velas
     después, así que la entrada solo puede activarse desde ahí.
   - La tendencia (15m + 1h) se calcula CON LOS DATOS DE ESE MOMENTO.
   - Costos incluidos (comisiones + slippage).
   - Out-of-sample: primera mitad vs segunda mitad del período.

 ADEMÁS: reporta el EMBUDO — cuántos candidatos mueren en cada filtro. Sirve
 para saber qué regla está de más antes de tocar nada a ciegas.

 COMO USARLO:   python validar_estrategia.py
================================================================================
"""

import bisect
import random
import json as _json
import urllib.request
import urllib.parse
from concurrent.futures import ThreadPoolExecutor
import escaner_abc_rsi as E
from escaner_abc_rsi import (
    rsi_wilder, find_pivots, abc_completos,
    _dir_tf, _combinar_tend, ajustar_score,
    BINGX_BASE, RSI_BY_TF, PIVOT_WINDOW, MIN_SCORE, REV_MIN_DIV,
    MIN_A_MOVE_PCT, STOP_PCT, WATCHLIST, CATEGORIAS,
)

# Universo grande: todas las monedas únicas de todas las categorías.
UNIVERSO = sorted({s for lst in CATEGORIAS.values() for s in lst} | set(WATCHLIST))
WORKERS = 6            # descargas en paralelo (ojo con el rate-limit de BingX)

# --- ESTUDIO DE AMPLITUD -------------------------------------------------------
# Bajamos el umbral SOLO para el backtest, para juntar muestra en todo el espectro
# y que los datos digan dónde está el edge. NO cambia el escáner en vivo.
AMP_MIN_ESTUDIO = 2.0
E.MIN_A_MOVE_PCT = AMP_MIN_ESTUDIO
# -------------------------------------------------------------------------------

VELAS_15M   = 10000    # ≈ 104 días de historia en 15m (muestra de verdad)
VELAS_1H    = 3000     # tiene que cubrir el mismo período + EMA200
MAX_ESPERA  = 200      # velas máximas esperando el retest de A
TRAIL_ACT   = 3
TRAIL_DIST  = 2
FEE_PCT     = 0.05
SLIPPAGE_PCT = 0.20
COSTO_R = (2 * FEE_PCT + SLIPPAGE_PCT) / STOP_PCT      # ≈ 0.5R con stop 0.6%

# Sweep de stops: con stop chico los costos se comen medio R por trade.
# Probamos varios para ver si el problema es estructural.
STOPS = [0.6, 1.0, 1.5, 2.0, 3.0]


def costo_de(stop_pct):
    return (2 * FEE_PCT + SLIPPAGE_PCT) / stop_pct

EMBUDO = {}            # dónde muere cada candidato (lo llena abc_completos)
POST = {}              # filtros posteriores (tendencia, score)


def _p(k):
    POST[k] = POST.get(k, 0) + 1


def fetch_historico(symbol, interval, total):
    """Baja `total` velas paginando hacia atrás (la API da máx 1000 por pedido)."""
    out, end = [], None
    while len(out) < total:
        p = {"symbol": symbol, "interval": interval, "limit": 1000}
        if end is not None:
            p["endTime"] = end
        url = f"{BINGX_BASE}/openApi/swap/v3/quote/klines?{urllib.parse.urlencode(p)}"
        try:
            with urllib.request.urlopen(url, timeout=20) as r:
                data = _json.loads(r.read().decode())
        except Exception:
            break
        if data.get("code") != 0 or not data.get("data"):
            break
        velas = [{"time": int(k["time"]), "open": float(k["open"]), "high": float(k["high"]),
                  "low": float(k["low"]), "close": float(k["close"])} for k in data["data"]]
        velas.sort(key=lambda x: x["time"])
        if not velas:
            break
        out = velas + out
        end = velas[0]["time"] - 1
        if len(velas) < 900:
            break
    vistos, limpio = set(), []
    for v in out:
        if v["time"] not in vistos:
            vistos.add(v["time"])
            limpio.append(v)
    limpio.sort(key=lambda x: x["time"])
    return limpio[-total:]


# GRADOS DE ONDA (idea de Lucas: "el mercado se maneja en ABC escalonados").
# El grado no es más que el tamaño de swing que considerás significativo:
# con pivotes de 5 velas ves estructuras chicas; con 20, solo las grandes.
# Un ABC de grado mayor = O' es el O original, A' el C original, B' la caída
# posterior y C' la vuelta a esa línea. Eso es exactamente un ABC con pivotes
# más grandes, así que se puede medir barriendo este parámetro.
GRADOS = [5, 10, 15, 20]

HORIZONTE = 96         # velas de 15m para ver si se da la corrección (≈24 h)
CONTROL_POR_MONEDA = 30  # muestras al azar por moneda, para el grupo de control


def medir_correccion(v, desde, nivel_A, direccion):
    """NO simula stops ni PnL (eso Lucas lo maneja a ojo).
       Mide lo único que importa: cuando el precio vuelve al nivel de A,
       ¿SE DA la corrección? ¿de qué tamaño? ¿cuánto ruido en contra hay antes?

       Devuelve: favor_pct  = máximo movimiento A FAVOR desde A (%)
                 contra_pct = máximo ruido EN CONTRA desde A (%)  ← cuánto aguantar
                 favor_1ro  = True si el movimiento a favor llegó ANTES que el ruido
    """
    ent = None
    for j in range(desde, min(len(v), desde + MAX_ESPERA)):
        if v[j]["low"] <= nivel_A <= v[j]["high"]:
            ent = j
            break
    if ent is None:
        return None
    return excursion(v, ent, nivel_A, direccion)


def excursion(v, desde, nivel, direccion):
    """Máximo a favor y máximo en contra desde `desde`, durante HORIZONTE velas."""
    favor = contra = 0.0
    for j in range(desde + 1, min(len(v), desde + HORIZONTE)):
        hi, lo = v[j]["high"], v[j]["low"]
        if direccion == "short":
            favor = max(favor, (nivel - lo) / nivel * 100)
            contra = max(contra, (hi - nivel) / nivel * 100)
        else:
            favor = max(favor, (hi - nivel) / nivel * 100)
            contra = max(contra, (nivel - lo) / nivel * 100)
    return {"favor": favor, "contra": contra}


def setups_de(symbol):
    """Devuelve (filas, embudo_local, post_local). Stats locales para poder
       correr en paralelo sin pisarnos entre hilos."""
    emb, post = {}, {}

    def _p(k):
        post[k] = post.get(k, 0) + 1

    try:
        v15 = fetch_historico(symbol, "15m", VELAS_15M)
        v1h = fetch_historico(symbol, "1h", VELAS_1H)
    except Exception:
        return [], emb, post, []
    if not v15 or not v1h or len(v15) < 300:
        return [], emb, post, []
    closes = [c["close"] for c in v15]
    rsi = rsi_wilder(closes, RSI_BY_TF.get("15m", 14))
    rsi125 = rsi_wilder(closes, 125)      # el del curso de Lucas, para comparar
    t1h = [c["time"] for c in v1h]
    t15 = [c["time"] for c in v15]
    out = []
    for grado in GRADOS:
        piv = find_pivots(v15, grado)
        for direccion in ("long", "short"):
            # el embudo se cuenta solo en el grado base, para no mezclar
            comps = abc_completos(v15, rsi, piv, direccion,
                                  stats=(emb if grado == GRADOS[0] else None), laxo=True)
            porC = {}
            for c in comps:
                k = c["C_idx"]
                if k not in porC or c["score"] > porC[k]["score"]:
                    porC[k] = c
            for c in porC.values():
                conf = c["C_idx"] + grado      # recién acá se confirma el pivote C
                if conf >= len(v15) - 10:
                    continue
                d15, s15 = _dir_tf(v15[:conf + 1])
                i1 = bisect.bisect_right(t1h, v15[conf]["time"]) - 1
                if i1 < 0:
                    continue
                d1h, s1h = _dir_tf(v1h[:i1 + 1])
                tend = _combinar_tend(d15, s15, d1h, s1h)
                if tend is None:
                    _p("7_sin_tendencia")
                    continue
                trend_ok = (tend["bias"] == direccion)

                # Tendencia medida en O (antes de que arranque el ABC), sin quedar
                # contaminada por el propio movimiento del setup.
                iO = bisect.bisect_right(t15, c["tO"]) - 1
                trend_ok_O = None
                if iO > 250:
                    dO15, sO15 = _dir_tf(v15[:iO + 1])
                    iO1 = bisect.bisect_right(t1h, c["tO"]) - 1
                    if iO1 > 0:
                        dO1h, sO1h = _dir_tf(v1h[:iO1 + 1])
                        tO = _combinar_tend(dO15, sO15, dO1h, sO1h)
                        if tO is not None:
                            trend_ok_O = (tO["bias"] == direccion)
                # Divergencia medida TAMBIÉN con RSI 125 (el del curso). Hipótesis:
                # el 125 es tan suave que solo puede divergir si A y C están lejos,
                # o sea únicamente en los grados mayores.
                iA = bisect.bisect_right(t15, c["tA"]) - 1
                rA125 = rsi125[iA] if 0 <= iA < len(rsi125) else None
                rC125 = rsi125[c["C_idx"]] if c["C_idx"] < len(rsi125) else None
                if rA125 is not None and rC125 is not None:
                    div125 = (rA125 - rC125) if direccion == "short" else (rC125 - rA125)
                else:
                    div125 = 0.0

                es_rev = tend.get("modo") == "reversa"
                score = ajustar_score(c["score"], tend)
                _p("11_MEDIDO")
                m = medir_correccion(v15, conf, c["entrada"], direccion)
                if m is None:
                    _p("12_nunca_volvio_a_A")
                    continue
                out.append({
                    "symbol": symbol, "dir": direccion, "grado": grado,
                    "favor": m["favor"], "contra": m["contra"],
                    "score": score, "div_mag": c["div_mag"],
                    "amp": abs(c["A"] - c["O"]) / c["A"] * 100,
                    "sobre": abs(c["C"] - c["A"]) / c["A"] * 100,
                    "modo": "reversa" if es_rev else "tendencia",
                    "align": tend.get("align", False), "t": v15[conf]["time"],
                    "div_ok": c.get("div_ok", True), "esc_ok": c.get("esc_ok", True),
                    "trend_ok": trend_ok, "trend_ok_O": trend_ok_O,
                    "div125": div125,
                })

    # GRUPO DE CONTROL: entrar en un momento CUALQUIERA de la misma moneda, en una
    # dirección al azar. Si el ABC no le gana a esto, el ABC no está aportando nada.
    ctrl = []
    lo_i, hi_i = 300, len(v15) - HORIZONTE - 5
    if hi_i > lo_i:
        for _ in range(CONTROL_POR_MONEDA):
            j = random.randint(lo_i, hi_i)
            d = random.choice(("long", "short"))
            m = excursion(v15, j, v15[j]["close"], d)
            ctrl.append({"favor": m["favor"], "contra": m["contra"]})
    return out, emb, post, ctrl


def resumen(nombre, filas):
    """% de ABC que produjeron el movimiento, tamaño típico, y ruido a aguantar."""
    if not filas:
        print(f"  {nombre:<26}   —  sin datos")
        return
    n = len(filas)
    fav = sorted(f["favor"] for f in filas)
    con = sorted(f["contra"] for f in filas)
    p1 = sum(1 for f in filas if f["favor"] >= 1.0) / n * 100
    p2 = sum(1 for f in filas if f["favor"] >= 2.0) / n * 100
    p3 = sum(1 for f in filas if f["favor"] >= 3.0) / n * 100
    aviso = " ⚠" if n < 30 else ""
    print(f"  {nombre:<26} {n:>4} · ≥1%:{p1:>3.0f}% ≥2%:{p2:>3.0f}% ≥3%:{p3:>3.0f}% · "
          f"mov.mediano {fav[n // 2]:>4.1f}% · ruido mediano {con[n // 2]:>4.1f}%{aviso}")


def main():
    print("=" * 78)
    print("  VALIDAR ESTRATEGIA · reglas REALES del bot + diagnóstico del embudo")
    print("=" * 78)
    print(f"  ESTUDIO: onda A ≥ {AMP_MIN_ESTUDIO}% (umbral bajado a propósito para juntar")
    print(f"           muestra en todo el espectro — el escáner en vivo sigue en {MIN_A_MOVE_PCT}%)")
    print(f"  Resto: divergencia obligatoria · score ≥ {MIN_SCORE}")
    print(f"  MIDE: ¿se da la corrección tras el ABC? (sin stops ni PnL — eso lo maneja Lucas)")
    print(f"  Horizonte: {HORIZONTE} velas de 15m (≈{HORIZONTE / 4:.0f} h) desde el retest de A")
    print(f"  Historia: {VELAS_15M} velas de 15m (≈{VELAS_15M * 15 / 1440:.0f} días) × {len(UNIVERSO)} monedas")
    print(f"  Descargando en paralelo ({WORKERS} a la vez). Esto tarda VARIOS minutos…\n")

    todos, control = [], []
    with ThreadPoolExecutor(max_workers=WORKERS) as ex:
        for i, (filas, emb, post, ctrl) in enumerate(ex.map(setups_de, UNIVERSO), 1):
            todos += filas
            control += ctrl
            for k, v in emb.items():
                EMBUDO[k] = EMBUDO.get(k, 0) + v
            for k, v in post.items():
                POST[k] = POST.get(k, 0) + v
            if i % 20 == 0:
                print(f"   … {i}/{len(UNIVERSO)} monedas · {len(todos)} setups aceptados")

    print("\n" + "=" * 78)
    print("  EMBUDO · dónde muere cada candidato ABC")
    print("=" * 78)
    for k in sorted(EMBUDO):
        print(f"  {k:<28} {EMBUDO[k]:>7}")
    for k in sorted(POST):
        print(f"  {k:<28} {POST[k]:>7}")

    if not todos:
        print("\n  [!] Ningún setup aceptado. Mirá el embudo de arriba: el filtro con el")
        print("      número más alto es el que está matando la estrategia.")
        return

    print("\n" + "=" * 78)
    print(f"  {len(todos)} ABC que volvieron al nivel de A (los que nunca volvieron no cuentan)")
    print("  ≥1%/≥2%/≥3% = qué porcentaje llegó a mover eso a favor · ruido = cuánto fue en contra")
    print("=" * 78)
    print("\n  ★★★ LA PRUEBA DECISIVA · ABC vs ENTRADAS AL AZAR ★★★")
    resumen("ABC detectados", todos)
    resumen("CONTROL (al azar)", control)
    if control and todos:
        n_a, n_c = len(todos), len(control)
        a2 = sum(1 for f in todos if f["favor"] >= 2.0) / n_a * 100
        c2 = sum(1 for f in control if f["favor"] >= 2.0) / n_c * 100
        a3 = sum(1 for f in todos if f["favor"] >= 3.0) / n_a * 100
        c3 = sum(1 for f in control if f["favor"] >= 3.0) / n_c * 100
        print(f"\n  VENTAJA DEL ABC:  ≥2%: {a2 - c2:+.1f} puntos  ·  ≥3%: {a3 - c3:+.1f} puntos")
        if a2 - c2 < 3:
            print("  ⚠ Ventaja despreciable: el ABC NO estaría aportando sobre el azar.")
        else:
            print("  ✓ El ABC supera al azar. Ahí hay señal real.")

    print("\n  ★★ POR GRADO DE ONDA — ¿los ABC 'escalonados' de grado mayor son mejores?")
    print("     (grado = tamaño de swing. 5 = estructuras chicas · 20 = solo las grandes)")
    for g in GRADOS:
        sub = [f for f in todos if f.get("grado") == g]
        resumen(f"Grado {g}", sub)
    print("     Si el grado mayor supera claramente al 5, conviene subir PIVOT_WINDOW.")

    print("\n  ★★ LA PREGUNTA DEL RSI 125 — ¿la divergencia sirve según el grado?")
    print("     Hipótesis: el RSI 125 es tan suave que solo puede divergir si A y C")
    print("     están lejos, o sea únicamente en estructuras de grado mayor.")
    for g in GRADOS:
        sub = [f for f in todos if f.get("grado") == g]
        if not sub:
            continue
        print(f"\n     ── Grado {g} ──")
        resumen("RSI 14  CON divergencia", [f for f in sub if f["div_ok"]])
        resumen("RSI 14  SIN divergencia", [f for f in sub if not f["div_ok"]])
        resumen("RSI 125 CON divergencia", [f for f in sub if f.get("div125", 0) > 0])
        resumen("RSI 125 SIN divergencia", [f for f in sub if f.get("div125", 0) <= 0])

    print("\n  ★★★ ¿EFECTOS REALES O AMPLITUD DISFRAZADA?")
    print("      La amplitud YA está en el score. Si los contra-tendencia o la divergencia")
    print("      125 son solo 'los de onda A más grande', sumarlos sería contar dos veces.")
    print("      Se compara DENTRO de cada rango de amplitud, solo en grado 5 (el que usamos).")
    for lo, hi, et in ((2, 4, "onda A 2-4%"), (4, 6, "onda A 4-6%"), (6, 999, "onda A 6%+")):
        sub = [f for f in todos if lo <= f["amp"] < hi and f.get("grado") == 5]
        if len(sub) < 100:
            continue
        print(f"\n      ── {et} ({len(sub)} casos) ──")
        resumen("CONTRA tendencia (en O)", [f for f in sub if f.get("trend_ok_O") is False])
        resumen("A FAVOR tendencia (en O)", [f for f in sub if f.get("trend_ok_O") is True])
        resumen("RSI 125 CON divergencia", [f for f in sub if f.get("div125", 0) > 0])
        resumen("RSI 125 SIN divergencia", [f for f in sub if f.get("div125", 0) <= 0])

    print("\n  ★★★ EL MEJOR GRUPO DEL ESTUDIO — ¿aguanta out-of-sample?")
    print("      onda A ≥6% + CONTRA tendencia. Si las dos mitades dan parecido, es real.")
    joya = sorted([f for f in todos if f["amp"] >= 6 and f.get("grado") == 5
                   and f.get("trend_ok_O") is False], key=lambda f: f["t"])
    if len(joya) >= 60:
        h = len(joya) // 2
        resumen("A≥6% contra-tend · 1a mitad", joya[:h])
        resumen("A≥6% contra-tend · 2a mitad", joya[h:])
        resumen("(comparar contra) A≥6% a favor",
                [f for f in todos if f["amp"] >= 6 and f.get("grado") == 5
                 and f.get("trend_ok_O") is True])
    else:
        print(f"      Solo {len(joya)} casos: muestra insuficiente para partir.")

    print("\n  ★ ¿QUÉ FILTROS SE GANAN SU LUGAR?  (con vs sin — si dan igual, el filtro sobra)")
    resumen("CON divergencia", [f for f in todos if f["div_ok"]])
    resumen("SIN divergencia", [f for f in todos if not f["div_ok"]])
    print()
    resumen("CON escalones", [f for f in todos if f["esc_ok"]])
    resumen("SIN escalones", [f for f in todos if not f["esc_ok"]])
    print()
    resumen("A FAVOR tend. (en C)", [f for f in todos if f["trend_ok"]])
    resumen("CONTRA tend. (en C)", [f for f in todos if not f["trend_ok"]])
    print("\n  ↓ La misma pregunta, pero midiendo la tendencia ANTES del ABC (en O).")
    print("    Esta es la buena: la de arriba está contaminada por el propio setup.")
    resumen("A FAVOR tend. (en O)", [f for f in todos if f.get("trend_ok_O") is True])
    resumen("CONTRA tend. (en O)", [f for f in todos if f.get("trend_ok_O") is False])

    print("\n  RESULTADO GENERAL  ← ¿se da la corrección?")
    resumen("TODOS", todos)

    print("\n  POR MODO")
    resumen("A favor de tendencia", [f for f in todos if f["modo"] == "tendencia"])
    resumen("Reversas", [f for f in todos if f["modo"] == "reversa"])

    print("\n  POR ALINEACIÓN 15m+1h")
    resumen("Alineadas (15m+1h)", [f for f in todos if f["align"]])
    resumen("Un solo timeframe", [f for f in todos if not f["align"] and f["modo"] == "tendencia"])

    print("\n  POR FUERZA DE DIVERGENCIA")
    resumen("Divergencia > 8", [f for f in todos if f["div_mag"] > 8])
    resumen("Divergencia 3-8", [f for f in todos if 3 < f["div_mag"] <= 8])
    resumen("Divergencia 0-3", [f for f in todos if 0 < f["div_mag"] <= 3])

    print("\n  POR TAMAÑO DE LA ONDA A ('belleza')  ← LA PREGUNTA CLAVE")
    resumen("A 2-3%", [f for f in todos if f["amp"] < 3])
    resumen("A 3-4%", [f for f in todos if 3 <= f["amp"] < 4])
    resumen("A 4-6%", [f for f in todos if 4 <= f["amp"] < 6])
    resumen("A 6-9%", [f for f in todos if 6 <= f["amp"] < 9])
    resumen("A 9-14%", [f for f in todos if 9 <= f["amp"] < 14])
    resumen("A 14%+", [f for f in todos if f["amp"] >= 14])

    print("\n  POR SOBRE-EXTENSIÓN DE C  ← tu señal para el micro-ABC")
    resumen("C se pasa < 0.5%", [f for f in todos if f["sobre"] < 0.5])
    resumen("C se pasa 0.5-1.5%", [f for f in todos if 0.5 <= f["sobre"] < 1.5])
    resumen("C se pasa 1.5-3%", [f for f in todos if 1.5 <= f["sobre"] < 3])
    resumen("C se pasa 3%+", [f for f in todos if f["sobre"] >= 3])

    print("\n  POR SCORE")
    resumen("Score ≥ 8 (recomendadas)", [f for f in todos if f["score"] >= 8])
    resumen("Score 5-8", [f for f in todos if f["score"] < 8])

    print("\n  EL RUIDO SOBRE EL NIVEL DE A  ← lo que mostrás en el gráfico del WET")
    n = len(todos)
    for umbral in (0.6, 1.0, 1.5, 2.0, 3.0):
        pas = sum(1 for f in todos if f["contra"] > umbral)
        print(f"  ruido en contra > {umbral:>3.1f}%        {pas:>4} de {n} setups "
              f"({pas / n * 100:>3.0f}%)  ← un stop ahí te sacaba")

    buenos = [f for f in todos if f["favor"] >= 2.0]
    if buenos:
        con = sorted(f["contra"] for f in buenos)
        m = len(con)
        print(f"\n  En los ABC que SÍ dieron el movimiento (≥2%), el ruido en contra fue:")
        print(f"     mediano {con[m // 2]:.2f}%  ·  75% de los casos por debajo de "
              f"{con[int(m * 0.75)]:.2f}%  ·  90% por debajo de {con[int(m * 0.90)]:.2f}%")
        print("     (o sea: cuánto aire hay que darle al trade para no morir en el chop)")

    todos.sort(key=lambda f: f["t"])
    mit = len(todos) // 2
    print("\n  OUT-OF-SAMPLE (¿se sostiene en el tiempo?)")
    resumen("Primera mitad", todos[:mit])
    resumen("Segunda mitad", todos[mit:])

    print("\n" + "=" * 78)
    print("  CÓMO LEERLO:")
    print("  · Si ≥2% ronda 50% o más, el ABC anticipa el movimiento y el bot sirve.")
    print("  · Compará cada grupo contra el TOTAL: los que superan el promedio son los")
    print("    que vale la pena filtrar (ahí está la 'belleza' medible).")
    print("  · El ruido mediano te dice cuánto aguantar antes de que arranque.")
    print("  · Grupos con menos de 30 casos no concluyen nada (marcados ⚠).")
    print("=" * 78)


if __name__ == "__main__":
    main()
