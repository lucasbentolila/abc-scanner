#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
================================================================================
 BACKTEST TRAILING — dejar correr las ganadoras SIN devolver todo
================================================================================
 El test de salida mostró que el edge está en dejar correr (6R robusto). Pero un
 TP fijo tan lejos duele (das vueltas grandes). El trailing captura los movimientos
 grandes y va ASEGURANDO ganancia a medida que el precio avanza.

 Compara (entrada 15m, stop inicial 0,60%):
   - fijo 6R            (referencia)
   - trail 1R/1R        (arranca a asegurar tras +1R, sigue al precio a 1R de distancia)
   - trail 2R/1R
   - trail 2R/2R
   - trail 3R/2R

 Buscamos el que iguale o supere al 6R con menos "dar-vuelta" y que aguante OOS.

 COMO USARLO:  python backtest_trail.py     (tarda unos minutos)
================================================================================
"""

from backtest import (fetch_klines, rsi_wilder, ema, find_pivots, abc_validos,
                      resumen, EMA_TREND, MIN_SCORE, WATCHLIST,
                      FEE_PCT, SLIPPAGE_PCT, PIVOT_WINDOW)

RSI_15M = 14
STOP_PCT = 0.60
COSTOS = 2 * FEE_PCT + SLIPPAGE_PCT


def simular_fijo(velas, ema200, s, tp_R):
    """Salida a un múltiplo fijo de R (para la referencia 6R)."""
    return _correr(velas, ema200, s, tp_R=tp_R)


def simular_trail(velas, ema200, s, start_R, dist_R):
    """Trailing: tras +start_R de ganancia, el stop sigue al precio a dist_R de distancia."""
    return _correr(velas, ema200, s, trail=(start_R, dist_R))


def _correr(velas, ema200, s, tp_R=None, trail=None):
    d = s["dir"]; e = s["entrada"]
    stop0 = e * (1 + STOP_PCT / 100) if d == "short" else e * (1 - STOP_PCT / 100)
    risk = abs(stop0 - e)
    desde = s["C_idx"] + PIVOT_WINDOW
    if desde >= len(velas) or ema200[desde] is None:
        return None
    if d == "short" and not velas[desde]["close"] < ema200[desde]:
        return None
    if d == "long" and not velas[desde]["close"] > ema200[desde]:
        return None
    # entrada: primer toque de A
    entry_idx = None
    for j in range(desde, len(velas)):
        if velas[j]["low"] <= e <= velas[j]["high"]:
            entry_idx = j
            break
    if entry_idx is None:
        return None

    stop = stop0
    best = e
    salida = None
    for j in range(entry_idx + 1, len(velas)):
        hi, lo = velas[j]["high"], velas[j]["low"]
        # 1) ¿se toca el stop actual? (conservador: primero el stop)
        if d == "short" and hi >= stop:
            salida = stop; break
        if d == "long" and lo <= stop:
            salida = stop; break
        # 2) TP fijo (si aplica)
        if tp_R is not None:
            tp = e - tp_R * risk if d == "short" else e + tp_R * risk
            if (d == "short" and lo <= tp) or (d == "long" and hi >= tp):
                salida = tp; break
        # 3) actualizar mejor precio y trailing
        if trail is not None:
            start_R, dist_R = trail
            if d == "short":
                best = min(best, lo)
                prof_R = (e - best) / risk
                if prof_R >= start_R:
                    stop = min(stop, best + dist_R * risk)
            else:
                best = max(best, hi)
                prof_R = (best - e) / risk
                if prof_R >= start_R:
                    stop = max(stop, best - dist_R * risk)
    if salida is None:
        salida = velas[-1]["close"]   # cerró al final del historial
    R_bruto = (e - salida) / risk if d == "short" else (salida - e) / risk
    R = R_bruto - COSTOS / (risk / e * 100)   # descuenta costos en unidades de R
    return {"resultado": "tp" if R > 0 else "stop", "R": R, "dir": d, "t": velas[entry_idx]["time"]}


def oos(trades, etiqueta):
    tiempos = sorted(t["t"] for t in trades)
    if not tiempos:
        print(f"   {etiqueta}: (sin ops)")
        return
    corte = tiempos[len(tiempos) // 2]
    resumen([t for t in trades if t["t"] < corte], f"  {etiqueta} · 1ª mitad")
    resumen([t for t in trades if t["t"] >= corte], f"  {etiqueta} · 2ª mitad")


def main():
    print("=" * 78)
    print(f"  BACKTEST TRAILING · entrada 15m/RSI{RSI_15M} · stop inicial {STOP_PCT}% · {len(WATCHLIST)} monedas")
    print("=" * 78)

    modos = {
        "fijo 6R":     ("fijo", 6),
        "trail 1R/1R": ("trail", 1, 1),
        "trail 2R/1R": ("trail", 2, 1),
        "trail 2R/2R": ("trail", 2, 2),
        "trail 3R/2R": ("trail", 3, 2),
    }
    res = {m: [] for m in modos}
    con_datos = 0

    for sym in WATCHLIST:
        v = fetch_klines(sym, "15m")
        if not v or len(v) < EMA_TREND + RSI_15M + 10:
            continue
        con_datos += 1
        closes = [x["close"] for x in v]
        rsi_s = rsi_wilder(closes, RSI_15M)
        ema200 = ema(closes, EMA_TREND)
        piv = find_pivots(v)

        setups = abc_validos(v, rsi_s, piv, "short") + abc_validos(v, rsi_s, piv, "long")
        porC = {}
        for s in setups:
            if s["score"] < MIN_SCORE:
                continue
            k = s["C_idx"]
            if k not in porC or s["score"] > porC[k]["score"]:
                porC[k] = s

        for s in porC.values():
            for m, cfg in modos.items():
                if cfg[0] == "fijo":
                    r = simular_fijo(v, ema200, s, cfg[1])
                else:
                    r = simular_trail(v, ema200, s, cfg[1], cfg[2])
                if r:
                    res[m].append(r)

    print(f"  ({con_datos} monedas con datos)\n")
    print("  COMPARACIÓN de salidas dinámicas:")
    for m in modos:
        resumen(res[m], m)

    print("\n  ✅ OUT-OF-SAMPLE:")
    for m in modos:
        oos(res[m], m)

    print("\n" + "-" * 78)
    print("  El que iguale/supere al 6R y gane en las dos mitades = la salida del bot.")


if __name__ == "__main__":
    main()
