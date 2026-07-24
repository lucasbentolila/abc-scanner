#!/usr/bin/env python3
# ⛔ OBSOLETO (19-jul-2026) — sus conclusiones ya no aplican.
#    Simula el desafío 20→1000 asumiendo la estrategia con stop mecánico, que el
#    estudio del 19-jul descartó. Habría que rehacerlo con la métrica nueva.
#    ➡️  Ver:  validar_estrategia.py  y  GUIA_PROYECTO.md → "ESTUDIO DECISIVO"
# -*- coding: utf-8 -*-
"""
================================================================================
 MONTE CARLO — ¿se puede llevar 20 a 1000? ¿con qué riesgo?
================================================================================
 Usa la distribución REAL de resultados de tu estrategia (entrada 15m + trailing
 3R/2R, backtesteada) y simula miles de veces el desafío 20→1000 con distintos
 niveles de riesgo por trade. Reporta:
   - Probabilidad de LLEGAR a 1000
   - Probabilidad de FUNDIRSE (caer por debajo de 4 USDT)
   - Resultado mediano

 Así ves, con números, qué riesgo maximiza la chance de éxito sin fundirte.

 COMO USARLO:  python monte_carlo.py     (primero baja datos, después simula rápido)
================================================================================
"""

import random
from backtest import (fetch_klines, rsi_wilder, ema, find_pivots, abc_validos,
                      EMA_TREND, MIN_SCORE, WATCHLIST)
from backtest_trail import simular_trail

RSI_15M = 14
N_SIM = 5000
MAX_TRADES = 1500
INICIO = 20.0
OBJETIVO = 1000.0
FUNDIDO = 4.0          # por debajo de esto se considera fundido (perdió el 80%)


def recolectar_R():
    """Corre la estrategia (trailing 3R/2R) sobre el watchlist y junta los R reales."""
    Rs = []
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
            r = simular_trail(v, ema200, s, 3, 2)
            if r:
                Rs.append(r["R"])
    return Rs, con_datos


def simular_desafio(Rs, riesgo_pct):
    exitos = fundidos = 0
    finales = []
    for _ in range(N_SIM):
        acc = INICIO
        estado = "ni"
        for _ in range(MAX_TRADES):
            R = random.choice(Rs)
            acc *= (1 + riesgo_pct / 100.0 * R)
            if acc >= OBJETIVO:
                estado = "exito"; break
            if acc < FUNDIDO:
                estado = "fundido"; break
        if estado == "exito":
            exitos += 1
        elif estado == "fundido":
            fundidos += 1
        finales.append(min(acc, OBJETIVO))
    finales.sort()
    mediana = finales[len(finales) // 2]
    return exitos / N_SIM * 100, fundidos / N_SIM * 100, mediana


def main():
    print("=" * 70)
    print("  MONTE CARLO · desafío 20 → 1000 · estrategia 15m + trailing 3R/2R")
    print("=" * 70)
    print("  Bajando datos y recolectando resultados reales...")
    Rs, con_datos = recolectar_R()
    if not Rs:
        print("  [!] no se juntaron resultados.")
        return
    exp = sum(Rs) / len(Rs)
    print(f"  {con_datos} monedas · {len(Rs)} trades · expectancy {exp:+.3f}R por trade\n")

    print(f"  Simulando {N_SIM} veces el desafío para cada nivel de riesgo:\n")
    print(f"  {'riesgo':>7} | {'llega a 1000':>13} | {'se funde':>10} | {'mediana final':>14}")
    print("  " + "-" * 55)
    for riesgo in [3, 5, 8, 10, 15, 20]:
        p_exito, p_fund, med = simular_desafio(Rs, riesgo)
        print(f"  {riesgo:>6}% | {p_exito:>11.1f}% | {p_fund:>8.1f}% | {'$'+format(med,'.0f'):>14}")

    print("\n" + "-" * 70)
    print("  El riesgo con más P(llegar a 1000) y menos P(fundirse) es el óptimo.")
    print("  OJO: esto asume que la estrategia mantiene su edge en vivo (a confirmar).")


if __name__ == "__main__":
    main()
