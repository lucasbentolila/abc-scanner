#!/usr/bin/env python3
# ⛔ OBSOLETO (19-jul-2026) — NO USAR PARA DECIDIR NADA.
#    Tiene una COPIA VIEJA de la lógica (abc_validos) que ya no es la del bot,
#    y mide con stop mecánico, que no es como opera Lucas.
#    ➡️  USAR:  python validar_estrategia.py
#    Se conserva porque backtest_trail / monte_carlo todavía lo importan.
# -*- coding: utf-8 -*-
"""
================================================================================
 BACKTEST — ¿cuánto gana de verdad la estrategia ABC? (probabilidades reales)
================================================================================
 QUE HACE:  recorre el historial de tus monedas, encuentra cada ABC que se armó,
            simula la entrada (stop 0.60%, TP 0.382, con fees + slippage) y mira
            si habría pegado el TP o saltado el stop. Con eso calcula:
              - winrate, R:R y expectancy TOTALES
              - lo MISMO pero POR RANGO DE SCORE (¿los 8+ ganan más que los 6?)
              - desglose por dirección (long / short)

 QUE NO HACE:  no opera nada. Solo mide sobre el pasado.

 COMO USARLO:   python backtest.py        (Ctrl+C para cortar)
                No necesita instalar nada (usa solo librerías estándar).

 ⚠️  VERSION 1 — sanity-check: el winrate total debería parecerse a tu realidad
     (~33%). Si da MUY distinto, hay algo para depurar. Lo revisamos juntos.

 NOTA: para no depender de datos infinitos, usa ~1440 velas por moneda (el máximo
       de una descarga). Es una primera muestra; después la extendemos.
================================================================================
"""

import time
import datetime as dt
import urllib.request
import urllib.parse
import json

# ==============================================================================
# CONFIG  (igual que el escáner — así el backtest mide lo mismo que se opera)
# ==============================================================================
WATCHLIST = [
    # majors + liquidas (para tener muestra grande; las que no existan se saltean solas)
    "BTC-USDT", "ETH-USDT", "SOL-USDT", "XRP-USDT", "BNB-USDT", "DOGE-USDT",
    "ADA-USDT", "AVAX-USDT", "LINK-USDT", "DOT-USDT", "LTC-USDT", "BCH-USDT",
    "ATOM-USDT", "UNI-USDT", "ARB-USDT", "OP-USDT", "APT-USDT", "SUI-USDT",
    "SEI-USDT", "TIA-USDT", "INJ-USDT", "NEAR-USDT", "FIL-USDT", "ETC-USDT",
    "XLM-USDT", "AAVE-USDT", "RUNE-USDT", "LDO-USDT", "TRX-USDT", "TON-USDT",
    "FET-USDT", "RNDR-USDT", "STX-USDT", "PYTH-USDT",
    # tus alts del historial
    "WLD-USDT", "AERO-USDT", "POL-USDT", "NMR-USDT", "ZEC-USDT", "RPL-USDT",
    "CAKE-USDT", "RAY-USDT", "CELO-USDT", "DEEP-USDT",
]
TIMEFRAME = "1h"            # temporalidad a testear (1h ≈ 10 meses de historial con 6994 velas)

RSI_PERIOD    = 125         # tu hipótesis: el 125 marca bien la divergencia en TF mayores
EMA_TREND     = 200         # filtro de tendencia (misma TF, causal)
PIVOT_WINDOW  = 5
PRICE_MODE    = "mecha"     # "mecha" o "cuerpo" (igual que el escáner)
B_MIN_RETRACE = 0.38
C_MAX_VS_A    = 1.00
MIN_A_MOVE_PCT = 3.0
MIN_C_CROSS_PCT = 0.20
TP_FIB        = 0.382
MIN_SCORE     = 5.0         # solo testea setups con calidad >= 5 (como el escáner)
RETEST_TOL    = 0.0025      # tolerancia para el toque de entrada en A

STOP_PCT      = 0.60        # stop fijo %
RIESGO_PCT    = 10.0
FEE_PCT       = 0.05        # comisión por lado (entrada y salida)
SLIPPAGE_PCT  = 0.20        # ejecución peor que el nivel A

HIST_CANDLES  = 6000        # cuántas velas de historial traer por moneda (paginando)
PAGE          = 1000        # velas por request (la API corta en ~1000-1440)
BINGX_BASE    = "https://open-api.bingx.com"


# ==============================================================================
# DATOS / INDICADORES / PIVOTES  (idénticos al escáner)
# ==============================================================================
def _pagina(symbol, interval, limit, end_time=None):
    q = {"symbol": symbol, "interval": interval, "limit": limit}
    if end_time is not None:
        q["endTime"] = end_time
    url = f"{BINGX_BASE}/openApi/swap/v3/quote/klines?{urllib.parse.urlencode(q)}"
    with urllib.request.urlopen(url, timeout=20) as r:
        data = json.loads(r.read().decode())
    if data.get("code") != 0 or not data.get("data"):
        return []
    return [{
        "time": int(k["time"]), "open": float(k["open"]), "high": float(k["high"]),
        "low": float(k["low"]), "close": float(k["close"]),
    } for k in data["data"]]


def fetch_klines(symbol, interval, target=None):
    """Descarga 'target' velas paginando hacia atrás con endTime. Devuelve ascendente."""
    target = target or HIST_CANDLES
    todas = {}
    end_time = None
    for _ in range(target // PAGE + 3):
        try:
            batch = _pagina(symbol, interval, PAGE, end_time)
        except Exception as e:
            print(f"   [!] error bajando {symbol}: {e}")
            break
        if not batch:
            break
        for k in batch:
            todas[k["time"]] = k
        oldest = min(k["time"] for k in batch)
        if len(todas) >= target:
            break
        end_time = oldest - 1
        time.sleep(0.15)   # cortesía con la API
    if not todas:
        return None
    return sorted(todas.values(), key=lambda x: x["time"])


def rsi_wilder(closes, period):
    n = len(closes); out = [None] * n
    if n <= period:
        return out
    g, p = [], []
    for i in range(1, period + 1):
        d = closes[i] - closes[i - 1]
        g.append(max(d, 0.0)); p.append(max(-d, 0.0))
    ag, ap = sum(g) / period, sum(p) / period
    rs = (ag / ap) if ap != 0 else float("inf")
    out[period] = 100 - 100 / (1 + rs)
    for i in range(period + 1, n):
        d = closes[i] - closes[i - 1]
        ag = (ag * (period - 1) + max(d, 0.0)) / period
        ap = (ap * (period - 1) + max(-d, 0.0)) / period
        rs = (ag / ap) if ap != 0 else float("inf")
        out[i] = 100 - 100 / (1 + rs)
    return out


def ema(values, period):
    n = len(values); out = [None] * n
    if n < period:
        return out
    k = 2 / (period + 1)
    prev = sum(values[:period]) / period
    out[period - 1] = prev
    for i in range(period, n):
        prev = values[i] * k + prev * (1 - k)
        out[i] = prev
    return out


def _ph(v):
    return v["high"] if PRICE_MODE == "mecha" else max(v["open"], v["close"])


def _pl(v):
    return v["low"] if PRICE_MODE == "mecha" else min(v["open"], v["close"])


def find_pivots(velas, window=PIVOT_WINDOW):
    piv = []; n = len(velas)
    for i in range(window, n - window):
        hi, lo = _ph(velas[i]), _pl(velas[i])
        vent = velas[i - window:i + window + 1]
        if hi == max(_ph(v) for v in vent):
            piv.append({"idx": i, "price": hi, "type": "H"})
        elif lo == min(_pl(v) for v in vent):
            piv.append({"idx": i, "price": lo, "type": "L"})
    limpio = []
    for p in piv:
        if limpio and limpio[-1]["type"] == p["type"]:
            if (p["type"] == "H" and p["price"] >= limpio[-1]["price"]) or \
               (p["type"] == "L" and p["price"] <= limpio[-1]["price"]):
                limpio[-1] = p
        else:
            limpio.append(p)
    return limpio


def _calidad(amp_pct, b_ratio, cross_pct, div):
    amp_s = min(amp_pct / 8.0, 1.0)
    b_s = max(0.0, 1.0 - abs(b_ratio - 0.5) * 2)
    cross_s = min(cross_pct / 1.0, 1.0)
    d_s = 1.0 if div else 0.0
    return round(amp_s * 3.5 + b_s * 2 + cross_s * 2.5 + d_s * 2, 1)


def abc_validos(velas, rsi_series, pivotes, direccion):
    """ABC completos y válidos (geometría + belleza + amplitud + cruce), con score."""
    out = []
    patron = ("L", "H", "L", "H") if direccion == "short" else ("H", "L", "H", "L")
    for s in range(0, len(pivotes) - 3):
        O, A, B, C = pivotes[s:s + 4]
        if (O["type"], A["type"], B["type"], C["type"]) != patron:
            continue
        if direccion == "short":
            amp_A = A["price"] - O["price"]
            if amp_A <= 0:
                continue
            cross_pct = (C["price"] - A["price"]) / A["price"] * 100
            b_ratio = (A["price"] - B["price"]) / amp_A
            geo = (B["price"] > O["price"] and (C["price"] - B["price"]) <= C_MAX_VS_A * amp_A
                   and b_ratio >= B_MIN_RETRACE)
            rA, rC = rsi_series[A["idx"]], rsi_series[C["idx"]]
            div = (rA is not None and rC is not None and rC < rA)
        else:
            amp_A = O["price"] - A["price"]
            if amp_A <= 0:
                continue
            cross_pct = (A["price"] - C["price"]) / A["price"] * 100
            b_ratio = (B["price"] - A["price"]) / amp_A
            geo = (B["price"] < O["price"] and (B["price"] - C["price"]) <= C_MAX_VS_A * amp_A
                   and b_ratio >= B_MIN_RETRACE)
            rA, rC = rsi_series[A["idx"]], rsi_series[C["idx"]]
            div = (rA is not None and rC is not None and rC > rA)
        amp_pct = amp_A / A["price"] * 100
        if amp_pct < MIN_A_MOVE_PCT or cross_pct < MIN_C_CROSS_PCT or not geo:
            continue
        score = _calidad(amp_pct, b_ratio, cross_pct, div)
        entrada = A["price"]
        stop = entrada * (1 + STOP_PCT / 100) if direccion == "short" else entrada * (1 - STOP_PCT / 100)
        tp = A["price"] - TP_FIB * amp_A if direccion == "short" else A["price"] + TP_FIB * amp_A
        # contexto escalonado: el swing anterior confirma tendencia (A es máximo creciente / mínimo decreciente)
        if s >= 1:
            prev = pivotes[s - 1]
            contexto = (prev["type"] == "H" and prev["price"] < A["price"]) if direccion == "short" \
                       else (prev["type"] == "L" and prev["price"] > A["price"])
        else:
            contexto = False
        # magnitud de la divergencia (cuánta fuerza perdió el RSI; >0 = a favor del giro)
        if rA is not None and rC is not None:
            div_mag = (rA - rC) if direccion == "short" else (rC - rA)
        else:
            div_mag = 0.0
        out.append({"dir": direccion, "A_idx": A["idx"], "C_idx": C["idx"],
                    "entrada": entrada, "stop": stop, "tp": tp, "score": score,
                    "amp_pct": amp_pct, "b_ratio": b_ratio, "cross_pct": cross_pct, "div": div,
                    "contexto": contexto, "div_mag": div_mag})
    return out


# ==============================================================================
# SIMULACION DE UN TRADE (sin mirar el futuro: entra tras confirmar C)
# ==============================================================================
def simular(velas, ema200, setup):
    d = setup["dir"]; entrada = setup["entrada"]
    # C se confirma PIVOT_WINDOW velas después de formarse
    desde = setup["C_idx"] + PIVOT_WINDOW
    if desde >= len(velas):
        return None
    # filtro de tendencia (causal): EMA en el momento de confirmar C
    e = ema200[desde]
    if e is None:
        return None
    precio_conf = velas[desde]["close"]
    if d == "short" and not precio_conf < e:
        return None
    if d == "long" and not precio_conf > e:
        return None
    # buscar la entrada: primer toque del nivel A tras confirmar C
    entry_idx = None
    for j in range(desde, len(velas)):
        if velas[j]["low"] <= entrada <= velas[j]["high"]:
            entry_idx = j
            break
    if entry_idx is None:
        return None
    # simular hacia adelante: ¿TP o stop primero? (empate → asumimos stop, conservador)
    resultado = None
    for j in range(entry_idx + 1, len(velas)):
        hi, lo = velas[j]["high"], velas[j]["low"]
        if d == "short":
            if hi >= setup["stop"]:
                resultado = "stop"; break
            if lo <= setup["tp"]:
                resultado = "tp"; break
        else:
            if lo <= setup["stop"]:
                resultado = "stop"; break
            if hi >= setup["tp"]:
                resultado = "tp"; break
    if resultado is None:
        return None   # quedó abierto (sin resolver en el historial)
    # R neto con costos (fees ambos lados + slippage)
    risk_pct = abs(setup["stop"] - entrada) / entrada * 100
    reward_pct = abs(setup["tp"] - entrada) / entrada * 100
    costos = 2 * FEE_PCT + SLIPPAGE_PCT
    if resultado == "tp":
        R = (reward_pct - costos) / risk_pct
    else:
        R = -(risk_pct + costos) / risk_pct
    return {"resultado": resultado, "R": R, "score": setup["score"], "dir": d,
            "amp_pct": setup["amp_pct"], "b_ratio": setup["b_ratio"],
            "cross_pct": setup["cross_pct"], "div": setup["div"],
            "contexto": setup["contexto"], "div_mag": setup["div_mag"],
            "t": velas[entry_idx]["time"]}


# ==============================================================================
# MAIN
# ==============================================================================
def resumen(trades, titulo):
    if not trades:
        print(f"  {titulo}: (sin operaciones)")
        return
    n = len(trades)
    wins = sum(1 for t in trades if t["resultado"] == "tp")
    wr = wins / n * 100
    Rs = [t["R"] for t in trades]
    exp = sum(Rs) / n
    ganan = [t["R"] for t in trades if t["R"] > 0]
    pierden = [t["R"] for t in trades if t["R"] <= 0]
    avg_g = sum(ganan) / len(ganan) if ganan else 0
    avg_p = sum(pierden) / len(pierden) if pierden else 0
    print(f"  {titulo:<22} {n:>4} ops · winrate {wr:5.1f}% · exp {exp:+.2f}R · "
          f"gana {avg_g:+.2f}R / pierde {avg_p:+.2f}R · total {sum(Rs):+.1f}R")


TESTS = [("15m", 14), ("1h", 14), ("1h", 21)]   # (temporalidad, período RSI) a examinar


def analizar_coin(velas, rsi_p):
    closes = [v["close"] for v in velas]
    rsi_series = rsi_wilder(closes, rsi_p)
    ema200 = ema(closes, EMA_TREND)
    pivotes = find_pivots(velas)
    setups = abc_validos(velas, rsi_series, pivotes, "short") + \
             abc_validos(velas, rsi_series, pivotes, "long")
    por_C = {}                                   # dedup: un setup por C (mayor score)
    for s in setups:
        if s["score"] < MIN_SCORE:
            continue
        k = s["C_idx"]
        if k not in por_C or s["score"] > por_C[k]["score"]:
            por_C[k] = s
    trades = []
    for s in por_C.values():
        r = simular(velas, ema200, s)
        if r:
            trades.append(r)
    return trades


def reportar(todos, tf, rsi_p):
    print("\n" + "=" * 78)
    print(f"  RESULTADO · {tf} · RSI {rsi_p} · {len(todos)} operaciones")
    print("=" * 78)
    resumen(todos, "TOTAL")
    resumen([t for t in todos if t["dir"] == "short"], "Solo SHORT")
    resumen([t for t in todos if t["dir"] == "long"], "Solo LONG")

    print("\n  ¿AYUDA EL CONTEXTO ESCALONADO?")
    resumen([t for t in todos if t["contexto"]], "con escalones")
    resumen([t for t in todos if not t["contexto"]], "sin escalones")

    print("\n  POR MAGNITUD de la divergencia RSI:")
    resumen([t for t in todos if t["div_mag"] <= 0], "sin diverg (≤0)")
    resumen([t for t in todos if 0 < t["div_mag"] <= 5], "leve (0-5)")
    resumen([t for t in todos if t["div_mag"] > 5], "fuerte (5+)")

    print("\n  POR AMPLITUD de A:")
    resumen([t for t in todos if t["amp_pct"] < 5], "A chica (3-5%)")
    resumen([t for t in todos if 5 <= t["amp_pct"] < 8], "A media (5-8%)")
    resumen([t for t in todos if t["amp_pct"] >= 8], "A grande (8%+)")

    print("\n  🎯 TU THESIS (escalones + divergencia fuerte):")
    resumen([t for t in todos if t["contexto"] and t["div_mag"] > 3], "escalones + div fuerte")

    print("\n  ✅ OUT-OF-SAMPLE (2 mitades del período):")
    tiempos = sorted(t["t"] for t in todos)
    if tiempos:
        corte = tiempos[len(tiempos) // 2]
        for etiqueta, sub in [("1ª mitad (vieja)", [t for t in todos if t["t"] < corte]),
                              ("2ª mitad (nueva)", [t for t in todos if t["t"] >= corte])]:
            print(f"   ── {etiqueta} ──")
            resumen(sub, "  TOTAL")
            resumen([t for t in sub if t["contexto"]], "  con escalones")
            resumen([t for t in sub if t["contexto"] and t["div_mag"] > 3], "  escalones+div fuerte")


def main():
    print("=" * 78)
    print(f"  BACKTEST ABC · {len(WATCHLIST)} monedas · stop {STOP_PCT}% · TP fib {TP_FIB}")
    print(f"  (fees {FEE_PCT}%/lado + slippage {SLIPPAGE_PCT}% · score ≥ {MIN_SCORE})")
    print(f"  Examinando: {' y '.join(f'{tf}/RSI{r}' for tf, r in TESTS)}")
    print("=" * 78)

    cache = {}   # descarga cada temporalidad una sola vez
    for tf, rsi_p in TESTS:
        print(f"\n\n########## EXAMINANDO  {tf} · RSI {rsi_p}  ##########")
        todos = []
        con_datos = 0
        for symbol in WATCHLIST:
            if (symbol, tf) not in cache:
                cache[(symbol, tf)] = fetch_klines(symbol, tf)
            velas = cache[(symbol, tf)]
            if not velas or len(velas) < EMA_TREND + rsi_p + 10:
                continue
            con_datos += 1
            todos += analizar_coin(velas, rsi_p)
        print(f"  ({con_datos} monedas con datos · {len(todos)} operaciones)")
        reportar(todos, tf, rsi_p)

    print("\n" + "-" * 78)
    print("  Compará 15m vs 1h: qué combo (TF + RSI) da el edge más fuerte y más ESTABLE")
    print("  (que gane en las dos mitades). Ese es el que va a usar el bot.")


if __name__ == "__main__":
    main()
