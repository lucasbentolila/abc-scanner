#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
================================================================================
 ⛔ OBSOLETO (19-jul-2026) — NO USAR. Los resultados de este script SON ENGAÑOSOS.
================================================================================
 Mide con STOP MECÁNICO de 0,60% y PnL en R, que NO es como opera Lucas.
 El estudio del 19-jul demostró que el 87% de los ABC válidos hace más de 0,60%
 en contra antes de arrancar → este script da negativo por construcción.

 ➡️  USAR EN SU LUGAR:  python validar_estrategia.py
     (mide si SE DA LA CORRECCIÓN, sin simular stops, con grupo de control)

 Se conserva solo como registro histórico. Ver GUIA_PROYECTO.md → "ESTUDIO DECISIVO".
================================================================================

================================================================================
 FORWARD-TEST — ¿el edge se sostiene EN VIVO? (el juez de largo plazo)
================================================================================
 Lee las señales que el escáner fue guardando en signals_log.csv, y para cada una
 va a buscar qué hizo el precio DESPUÉS de detectarla. Simula la entrada (retest de
 A) y la salida con trailing 3R/2R, y mide el resultado REAL en vivo.

 Comparás esto con el backtest: si el winrate/expectancy en vivo se parece, el edge
 es real. Si es mucho peor, el backtest estaba sobre-ajustado.

 OJO: al principio hay pocas señales → muestra chica, no concluye nada todavía.
 Se vuelve confiable a medida que el escáner acumula señales día a día.

 COMO USARLO:  python forward_test.py
================================================================================
"""

import csv
import datetime as dt
from backtest import fetch_klines

LOG = "signals_log.csv"
TZ_OFFSET = -3          # las fechas del log están en hora local (UTC-3)
FEE_PCT = 0.05
SLIPPAGE_PCT = 0.20


def a_epoch_ms(fecha_str):
    """Fecha local (UTC-3) del log -> epoch ms UTC."""
    d = dt.datetime.strptime(fecha_str, "%Y-%m-%d %H:%M")
    d_utc = d - dt.timedelta(hours=TZ_OFFSET)     # UTC = local - TZ_OFFSET
    return int(d_utc.replace(tzinfo=dt.timezone.utc).timestamp() * 1000)


def simular_fwd(velas, start_ms, entrada, stop, direccion):
    """Entra en el primer toque de A tras la detección, sale con trailing 3R/2R."""
    risk = abs(stop - entrada)
    if risk <= 0:
        return ("error", None)
    start_idx = next((i for i, v in enumerate(velas) if v["time"] >= start_ms), None)
    if start_idx is None:
        return ("sin_datos", None)
    entry_idx = None
    for j in range(start_idx, len(velas)):
        if velas[j]["low"] <= entrada <= velas[j]["high"]:
            entry_idx = j
            break
    if entry_idx is None:
        return ("sin_entrada", None)      # nunca tocó A (no se activó la orden)
    best = entrada
    s = stop
    salida = None
    for j in range(entry_idx + 1, len(velas)):
        hi, lo = velas[j]["high"], velas[j]["low"]
        if direccion == "short" and hi >= s:
            salida = s; break
        if direccion == "long" and lo <= s:
            salida = s; break
        if direccion == "short":
            best = min(best, lo)
            if (entrada - best) / risk >= 3:
                s = min(s, best + 2 * risk)
        else:
            best = max(best, hi)
            if (best - entrada) / risk >= 3:
                s = max(s, best - 2 * risk)
    if salida is None:
        return ("abierto", None)          # todavía corriendo
    R_bruto = (entrada - salida) / risk if direccion == "short" else (salida - entrada) / risk
    costos = (2 * FEE_PCT + SLIPPAGE_PCT) / (risk / entrada * 100)
    R = R_bruto - costos
    return ("TP" if R > 0 else "STOP", R)


def main():
    print("=" * 74)
    print("  FORWARD-TEST · resultados REALES de las señales guardadas")
    print("=" * 74)
    try:
        with open(LOG, newline="", encoding="utf-8") as f:
            filas = list(csv.DictReader(f))
    except FileNotFoundError:
        print("  [!] no existe signals_log.csv todavía. Corré el escáner para generar señales.")
        return

    vistos, unicas = set(), []
    for row in filas:
        k = (row["symbol"], row["tf"], row["dir"], row["fecha_C"])
        if k not in vistos:
            vistos.add(k)
            unicas.append(row)
    print(f"  {len(unicas)} señales únicas registradas.\n")

    resultados = []
    for row in unicas:
        sym, tf, d = row["symbol"], row["tf"], row["dir"]
        entrada, stop = float(row["entrada"]), float(row["stop"])
        velas = fetch_klines(sym, tf, 1000)
        if not velas:
            print(f"  {sym:<10} {tf:<4} {d:<5} · sin datos")
            continue
        estado, R = simular_fwd(velas, a_epoch_ms(row["fecha_detectado"]), entrada, stop, d)
        rtxt = f"{R:+.2f}R" if R is not None else "—"
        flecha = "🔻" if d == "short" else "🔺"
        print(f"  {sym:<10} {tf:<4} {flecha} · score {row['score']:<4} · {estado:<11} {rtxt}")
        if estado in ("TP", "STOP"):
            resultados.append(R)

    print("\n" + "-" * 74)
    if resultados:
        n = len(resultados)
        wins = sum(1 for r in resultados if r > 0)
        wr = wins / n * 100
        exp = sum(resultados) / n
        print(f"  RESUELTAS: {n} · winrate {wr:.0f}% · expectancy {exp:+.2f}R · total {sum(resultados):+.1f}R")
        print("  (Comparalo con el backtest: 15m/trailing daba ~+0.10R. Ojo con la muestra chica.)")
    else:
        print("  Todavía no hay señales resueltas (o son muy nuevas). Volvé a correr en unos días.")


if __name__ == "__main__":
    main()
