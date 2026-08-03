#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
================================================================================
 ESCANER DE SEÑALES v3 — tu copiloto de decisión (ABC + RSI + tendencia)
================================================================================
 QUE HACE:  cada X minutos analiza tus monedas en BingX y te muestra los MEJORES
            ABC a favor de la tendencia, rankeados por calidad (0-10), en 3 estados:

   🟢 ARMADO        → precio en el retest de A. Entrada lista AHORA.
   🟡 POR ARMARSE   → C ya cruzó A, el precio vuelve hacia A. Prepará la orden.
   🔵 FORMANDOSE    → A y B listos, la onda C en desarrollo. Aviso temprano.

 NOVEDADES v3:
   - Análisis de tendencia (EMA 50 vs 200 + pendiente): alcista/bajista fuerte o
     débil, y descarta monedas laterales (sin tendencia clara).
   - Filtro de recencia: ignora ABC viejos que el precio revisita.
   - Puntaje de calidad (amplitud de A + B con cuerpo + fuerza del cruce de C +
     divergencia). Ordena del mejor al peor y muestra solo la crema.

 QUE NO HACE:  NO abre, cierra ni toca órdenes. Solo informa. Vos decidís.
 COMO USARLO:   python escaner_abc_rsi.py     (Ctrl+C para salir)
 ⚠️  VERSION 3 — validar contra tu ojo antes de operar en vivo.
================================================================================
"""

import os
import csv
import time
import datetime as dt
import urllib.request
import urllib.parse
import json
import threading

# ==============================================================================
# 1) CONFIGURACION
# ==============================================================================
WATCHLIST = [
    "BTC-USDT", "ETH-USDT", "SOL-USDT", "XRP-USDT", "BNB-USDT", "DOGE-USDT",
    "ADA-USDT", "AVAX-USDT", "LINK-USDT", "DOT-USDT", "LTC-USDT", "BCH-USDT",
    "ATOM-USDT", "UNI-USDT", "ARB-USDT", "OP-USDT", "APT-USDT", "SUI-USDT",
    "SEI-USDT", "TIA-USDT", "INJ-USDT", "NEAR-USDT", "FIL-USDT", "ETC-USDT",
    "XLM-USDT", "AAVE-USDT", "RUNE-USDT", "LDO-USDT", "TRX-USDT", "FET-USDT",
    "STX-USDT", "PYTH-USDT",
    "WLD-USDT", "AERO-USDT", "POL-USDT", "NMR-USDT", "ZEC-USDT", "RPL-USDT",
    "CAKE-USDT", "RAY-USDT", "CELO-USDT", "DEEP-USDT",
]

# Categorías para escanear por sección (las monedas que no existan se saltean solas).
# "Todas" es especial: trae la lista completa de BingX por API.
def _u(nombres):
    return [n + "-USDT" for n in nombres]

CATEGORIAS = {
    "Populares": WATCHLIST,
    "Meme": _u(["DOGE", "SHIB", "PEPE", "WIF", "BONK", "FLOKI", "BOME", "MEME", "POPCAT",
                "MEW", "BRETT", "TRUMP", "NEIRO", "TURBO", "PNUT", "GOAT", "MOODENG", "ACT", "PONKE"]),
    "AI": _u(["FET", "RENDER", "RNDR", "TAO", "WLD", "ARKM", "AKT", "AI16Z", "VIRTUAL",
              "AIXBT", "GRIFFAIN", "GRT", "NEAR"]),
    "DeFi": _u(["UNI", "AAVE", "MKR", "LDO", "CRV", "COMP", "SNX", "CAKE", "DYDX", "GMX",
                "PENDLE", "SUSHI", "RUNE", "ENA", "JUP", "RAY", "MORPHO", "AERO"]),
    "Layer 1/2": _u(["BTC", "ETH", "SOL", "ADA", "AVAX", "DOT", "ATOM", "NEAR", "APT", "SUI",
                     "SEI", "TIA", "INJ", "ARB", "OP", "POL", "STX", "TRX", "TON", "XLM",
                     "ALGO", "ETC", "HBAR", "KAS", "CELO", "STRK", "ZK"]),
    "GameFi": _u(["GALA", "AXS", "SAND", "MANA", "IMX", "PIXEL", "BEAM", "GMT", "ILV", "MAGIC", "PRIME"]),
    "Innovación": _u(["ONDO", "ENA", "ETHFI", "REZ", "OMNI", "ZRO", "ZK", "STRK", "DYM", "PORTAL",
                      "AEVO", "W", "TNSR", "SAGA", "JUP", "JTO", "PYTH", "ALT", "MANTA", "IO",
                      "ZKJ", "MERL", "BB", "NOT", "EIGEN", "MODE"]),
    "DePin": _u(["FIL", "RENDER", "RNDR", "HNT", "IOTX", "AKT", "THETA", "AR", "STORJ",
                 "GRASS", "NOS", "PEAQ", "ATH"]),
    "Eco Solana": _u(["SOL", "JUP", "JTO", "PYTH", "RAY", "BONK", "WIF", "W", "TNSR",
                      "ORCA", "DRIFT", "MEW", "POPCAT", "IO", "CLOUD", "ZEUS"]),
    "Eco Bitcoin": _u(["BTC", "STX", "ORDI", "SATS", "MERL", "BCH", "LTC", "DOG", "RATS",
                       "MUBI", "BSV"]),
    "Eco TON": _u(["TON", "NOT", "DOGS", "HMSTR", "CATI", "MAJOR"]),
    "RWA": _u(["ONDO", "POLYX", "OM", "PENDLE", "CFG", "TRU", "RSR", "PROPS", "PLUME"]),
    "Oráculos": _u(["LINK", "PYTH", "BAND", "API3", "TRB", "RED", "FLUX"]),
    "LST / Staking": _u(["LDO", "RPL", "ETHFI", "EIGEN", "PENDLE", "SWELL", "SD", "ANKR"]),
    "Perp DEX": _u(["DYDX", "GMX", "HYPE", "JUP", "DRIFT", "APEX", "VRTX", "SNX"]),
    "Agentes IA": _u(["VIRTUAL", "AI16Z", "GRIFFAIN", "AIXBT", "ACT", "ARC", "SWARMS",
                      "GOAT", "ZEREBRO", "TAO", "FET"]),
    "Trump / Política": _u(["TRUMP", "MELANIA", "MAGA", "PEOPLE", "BODEN"]),
    "Inspirados en Elon": _u(["DOGE", "FLOKI", "GROK", "XAI", "SHIB", "BABYDOGE"]),
}
TIMEFRAMES = ["15m"]       # timeframe(s) donde se BUSCAN los ABC. La TENDENCIA usa 15m+1h aparte.

# --- Estrategia ---
RSI_BY_TF     = {"15m": 14, "1h": 21}
EMA_TREND     = 200        # EMA lenta (tendencia de fondo, se mide en 15m Y en 1h)
EMA_FAST      = 50         # EMA rápida (para confirmar fuerza, en 15m Y en 1h)
PIVOT_WINDOW  = 5
PRICE_MODE    = "mecha"    # "mecha" = punta exacta de la mecha (más preciso) · "cuerpo" = ignora mechas largas
B_MIN_RETRACE = 0.38       # B retrocede >= 38% de A
C_MAX_VS_A    = 1.00       # C no mas larga que A
# onda A mínima. VALIDADO: a más amplitud, más probabilidad, pero menos setups:
#   3% → 67% prob (muchos) · 4% → 70% · 6% → 76% (pocos) · 9% → 84% (rarísimos)
#   (referencia: entrar al azar da 59%). Subilo si querés menos ruido y más belleza.
MIN_A_MOVE_PCT = 3.5
MIN_C_CROSS_PCT = 0.20     # C debe superar A por al menos 0.20% (cruce no marginal)
MIN_DIV_MAG    = 0.0       # umbral de divergencia (solo si EXIGIR_DIVERGENCIA = True)

# --- Filtros DESACTIVADOS por el estudio del 19-jul (5.438 casos) -------------
# La divergencia de RSI dio 68% CON y 68% SIN → no predice nada, se apaga.
# El filtro de tendencia dio 67% a favor y 68% en contra → tampoco, se apaga.
# Se dejan como interruptores por si más adelante se prueba otra implementación
# (ej. divergencia leída a lo largo de los escalones, que es como la lee Lucas).
EXIGIR_DIVERGENCIA   = False
USAR_FILTRO_TENDENCIA = False
REV_MIN_DIV    = 5.0       # (sin uso mientras el filtro de tendencia esté apagado)
TP_FIB        = 0.382

# --- Recencia y calidad ---
MAX_C_AGE_HOURS = 72       # solo ABC cuya C sea de las últimas 72 h
MIN_SCORE       = 6.5      # el score ahora ES la probabilidad estimada ×10 (ver _calidad)

# --- Estados ---
RETEST_TOL    = 0.0025     # ARMADO: precio a <= 0.25% de A
NEAR_TOL      = 0.015      # POR ARMARSE: precio a <= 1.5% de A
LATERAL_TOL   = 0.002      # si EMA50 y EMA200 están a <0.2%, la moneda es lateral → se descarta

# --- Riesgo ---
RIESGO_PCT    = 10.0
STOP_PCT      = 0.60
CUENTA_USDT   = 26.5
SLIPPAGE_PCT  = 0.20

# --- Presentación / escaneo ---
TZ_OFFSET         = -3
SCAN_INTERVAL_MIN = 15
KLINES_LIMIT      = 400
BINGX_BASE        = "https://open-api.bingx.com"
LOG_FILE          = "signals_log.csv"   # registro de señales (se crea solo)

# memoria de señales ya registradas en esta sesión (evita duplicar el mismo setup)
LOGUEADOS = set()


# ==============================================================================
# 2) DATOS
# ==============================================================================
ESTANDAR_FILE = "futuros_estandar.txt"


def simbolos_estandar():
    """Lista blanca de monedas que SÍ están en FUTUROS ESTÁNDAR de BingX.

       La API pública no distingue Estándar de Perpetuo (el endpoint de contratos
       devuelve los perpetuos USDT-M sin ningún campo de tipo de producto), así que
       la lista la definís vos: un símbolo por línea en `futuros_estandar.txt`
       (vale "BTC" o "BTC-USDT"; las líneas con # se ignoran).

       Si el archivo está vacío o no existe, NO se filtra nada."""
    try:
        out = set()
        with open(ESTANDAR_FILE, encoding="utf-8") as fh:
            for linea in fh:
                linea = linea.split("#")[0]
                for tok in linea.replace(",", " ").split():
                    tok = tok.strip().upper()
                    if tok:
                        out.add(tok if tok.endswith("-USDT") else tok + "-USDT")
        return out
    except Exception:
        return set()


def simbolos_liquidos(n=200):
    """Los N perpetuos USDT con MÁS volumen 24h. Un solo pedido a la API de tickers.
       Escanear estos es más rápido (menos monedas) y mejor (las ilíquidas dan ABC
       con mechazos que no sirven)."""
    try:
        _regular_velocidad()
        url = f"{BINGX_BASE}/openApi/swap/v2/quote/ticker"
        with urllib.request.urlopen(url, timeout=15) as r:
            data = json.loads(r.read().decode())
        if data.get("code") != 0:
            return []
        filas = []
        for t in data.get("data", []):
            sym = t.get("symbol", "")
            if not str(sym).endswith("-USDT"):
                continue
            try:
                vol = float(t.get("quoteVolume") or t.get("volume") or 0)
            except Exception:
                vol = 0.0
            filas.append((vol, sym))
        filas.sort(reverse=True)
        return [s for _, s in filas[:n]]
    except Exception:
        return []


def filtrar_estandar(lista):
    """Deja solo las monedas de Futuros Estándar (si definiste la lista)."""
    est = simbolos_estandar()
    return [s for s in lista if s in est] if est else list(lista)


def simbolos_todos():
    """Trae TODOS los perpetuos USDT listados en BingX (para la categoría 'Todas')."""
    try:
        url = f"{BINGX_BASE}/openApi/swap/v2/quote/contracts"
        with urllib.request.urlopen(url, timeout=15) as r:
            data = json.loads(r.read().decode())
        if data.get("code") != 0:
            return []
        return [c["symbol"] for c in data.get("data", []) if str(c.get("symbol", "")).endswith("-USDT")]
    except Exception:
        return []


_KLINES_CACHE = {}         # (symbol, interval, limit) -> (timestamp, velas)
_KLINES_TTL = 45           # seg: reusa velas ya bajadas si se vuelve a pedir enseguida

# Regulador de velocidad GLOBAL: nunca más de ~20 pedidos por segundo a BingX,
# sin importar cuántos hilos haya. Así no se gatilla el rate-limit que te bloquea
# la IP. Es preventivo, no reactivo.
_RATE_LOCK = threading.Lock()
_ULTIMO_REQ = [0.0]
_MIN_INTERVALO = 0.05      # seg entre pedidos → máx 20/s


def _regular_velocidad():
    with _RATE_LOCK:
        espera = _MIN_INTERVALO - (time.time() - _ULTIMO_REQ[0])
        if espera > 0:
            time.sleep(espera)
        _ULTIMO_REQ[0] = time.time()


def fetch_klines(symbol, interval, limit=KLINES_LIMIT, usar_cache=True):
    key = (symbol, interval, limit)
    if usar_cache:
        hit = _KLINES_CACHE.get(key)
        if hit is not None and (time.time() - hit[0]) < _KLINES_TTL:
            return hit[1]
    params = urllib.parse.urlencode({"symbol": symbol, "interval": interval, "limit": limit})
    url = f"{BINGX_BASE}/openApi/swap/v3/quote/klines?{params}"
    # Reintentos con pausa: con muchas monedas ("Todas") BingX limita los pedidos
    # y devuelve error. En vez de darla por perdida, esperamos un toque y reintentamos.
    for intento in range(2):
        try:
            _regular_velocidad()                      # respeta el límite global
            with urllib.request.urlopen(url, timeout=15) as r:
                data = json.loads(r.read().decode())
            if data.get("code") != 0 or not data.get("data"):
                time.sleep(0.4 * (intento + 1))       # rate-limit → esperar y reintentar
                continue
            velas = [{
                "time": int(k["time"]), "open": float(k["open"]), "high": float(k["high"]),
                "low": float(k["low"]), "close": float(k["close"]),
            } for k in data["data"]]
            velas.sort(key=lambda x: x["time"])
            _KLINES_CACHE[key] = (time.time(), velas)
            return velas
        except Exception:
            time.sleep(0.5 * (intento + 1))
    return None


def fecha_local(ms):
    return (dt.datetime.fromtimestamp(ms / 1000, dt.timezone.utc) + dt.timedelta(hours=TZ_OFFSET)).strftime("%Y-%m-%d %H:%M")


# ==============================================================================
# 3) INDICADORES Y PIVOTES
# ==============================================================================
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


# ==============================================================================
# 4) ANALISIS DE TENDENCIA (EMA 50 vs 200 + pendiente, sobre 1h)
# ==============================================================================
def _dir_tf(velas):
    """Dirección + fuerza (0-2) de UN timeframe → ('long'/'short'/'lateral'/'nd', fuerza)."""
    if not velas or len(velas) < EMA_TREND + 6:
        return ("nd", 0)
    closes = [x["close"] for x in velas]
    e200 = ema(closes, EMA_TREND)
    e50 = ema(closes, EMA_FAST)
    if e200[-1] is None or e50[-1] is None or e200[-6] is None:
        return ("nd", 0)
    px = closes[-1]
    slope = e200[-1] - e200[-6]                   # pendiente de la EMA200
    if abs(e50[-1] - e200[-1]) / e200[-1] < LATERAL_TOL:
        return ("lateral", 0)                     # EMAs pegadas → sin tendencia
    if px > e50[-1] > e200[-1] and slope > 0:
        return ("long", 2)                        # todo alineado al alza
    if px < e50[-1] < e200[-1] and slope < 0:
        return ("short", 2)                       # todo alineado a la baja
    if px > e200[-1]:
        return ("long", 1)                        # arriba de la EMA200 pero flojo
    if px < e200[-1]:
        return ("short", 1)
    return ("lateral", 0)


def _combinar_tend(d15, s15, d1h, s1h):
    """Combina las direcciones de 15m y 1h en una tendencia operable (o None).
       ÚNICA FUENTE DE VERDAD: la usan el escáner Y el backtest, para que
       la validación mida exactamente las reglas que corren en vivo."""
    dirs = {d15, d1h}
    # 15m y 1h OPUESTOS → posible REVERSA a favor del 15m (el cambio de corto plazo).
    # Solo se aceptará si el ABC es grande y con divergencia FUERTE (se filtra en _scan_coin).
    if "long" in dirs and "short" in dirs:
        bias = d15                                # el 15m manda el corto plazo
        tipo = "alcista" if bias == "long" else "bajista"
        return {"bias": bias, "label": f"reversa {tipo} · 15m gira contra 1h",
                "fuerza": s15, "align": False, "modo": "reversa", "d15": d15, "d1h": d1h}
    # ninguno marca dirección (ambos laterales / sin datos) → fuera
    if d15 in ("lateral", "nd") and d1h in ("lateral", "nd"):
        return None
    bias = d15 if d15 in ("long", "short") else d1h
    aligned = (d15 == d1h)                        # 15m y 1h coinciden en dirección
    fuerza = (s15 + s1h) if aligned else max(s15, s1h)   # 1..4
    tipo = "alcista" if bias == "long" else "bajista"
    if aligned and fuerza >= 4:
        label = f"{tipo} muy fuerte · 15m+1h"
    elif aligned:
        label = f"{tipo} fuerte · 15m+1h"
    else:
        cual = "15m" if d15 == bias else "1h"
        label = f"{tipo} · solo {cual}"
    return {"bias": bias, "label": label, "fuerza": fuerza,
            "align": aligned, "modo": "tendencia", "d15": d15, "d1h": d1h}


def _tendencia_multi(v15, v1h):
    """Tendencia combinando 15m (corto plazo, MANDA) + 1h (confirmación)."""
    d15, s15 = _dir_tf(v15)
    d1h, s1h = _dir_tf(v1h)
    return _combinar_tend(d15, s15, d1h, s1h)


def ajustar_score(score, tend):
    """Ajuste del score por tendencia. ÚNICA FUENTE DE VERDAD (escáner + backtest)."""
    if tend.get("modo") == "reversa":
        return score
    fz = tend.get("fuerza", 0)
    if fz >= 4:
        return min(10.0, round(score + 1.0, 1))
    if fz == 3:
        return min(10.0, round(score + 0.5, 1))
    return score


def analizar_tendencia(symbol):
    """Compat: baja 15m + 1h y devuelve la tendencia combinada (o None si lateral/contra)."""
    return _tendencia_multi(fetch_klines(symbol, "15m", KLINES_LIMIT),
                            fetch_klines(symbol, "1h", KLINES_LIMIT))


# ==============================================================================
# 5) DETECCION + PUNTAJE DE CALIDAD
# ==============================================================================
def _calidad(amp_pct, sobre_pct):
    """SCORE = PROBABILIDAD ESTIMADA de que se dé la corrección (movimiento ≥2% a favor),
       ×10 para mantener la escala 0-10.

       Calibrado con el estudio del 19-jul: 5.438 ABC, 104 días, 119 monedas.
       Las DOS únicas variables que resultaron predictivas (ambas monótonas):

         amplitud de A →  2-3%: 63% · 3-4%: 67% · 4-6%: 70%
                          6-9%: 76% · 9-14%: 84% · 14%+: 95%
         sobre-ext. C  →  <0.5%: 65% · 0.5-1.5%: 68% · 1.5-3%: 72% · 3%+: 82%

       (Referencia: entrar al azar da 59%. La divergencia de RSI, la tendencia y el
        score viejo dieron 68% vs 68% — o sea, cero poder predictivo.)"""
    if amp_pct < 3:
        pa = 0.63
    elif amp_pct < 4:
        pa = 0.67
    elif amp_pct < 6:
        pa = 0.70
    elif amp_pct < 9:
        pa = 0.76
    elif amp_pct < 14:
        pa = 0.84
    else:
        pa = 0.95
    if sobre_pct < 0.5:
        ps = 0.65
    elif sobre_pct < 1.5:
        ps = 0.68
    elif sobre_pct < 3:
        ps = 0.72
    else:
        ps = 0.82
    return round((0.65 * pa + 0.35 * ps) * 10, 1)


def _cnt(stats, k):
    if stats is not None:
        stats[k] = stats.get(k, 0) + 1


def abc_completos(velas, rsi_series, pivotes, direccion, stats=None, laxo=False):
    """stats (opcional): dict donde se cuenta en qué filtro muere cada candidato.
       laxo=True: NO descarta por escalones ni divergencia; los devuelve etiquetados
       (esc_ok / div_ok) para poder medir si esos filtros valen la pena."""
    out = []
    patron = ("L", "H", "L", "H") if direccion == "short" else ("H", "L", "H", "L")
    for s in range(0, len(pivotes) - 3):
        O, A, B, C = pivotes[s:s + 4]
        if (O["type"], A["type"], B["type"], C["type"]) != patron:
            continue
        _cnt(stats, "0_patron_ok")
        if direccion == "short":
            amp_A = A["price"] - O["price"]
            if amp_A <= 0:
                continue
            cross_pct = (C["price"] - A["price"]) / A["price"] * 100
            b_ratio = (A["price"] - B["price"]) / amp_A
            geo = (B["price"] > O["price"] and (C["price"] - B["price"]) <= C_MAX_VS_A * amp_A
                   and b_ratio >= B_MIN_RETRACE)
            entrada = A["price"]; stop = entrada * (1 + STOP_PCT / 100); tp = A["price"] - TP_FIB * amp_A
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
            entrada = A["price"]; stop = entrada * (1 - STOP_PCT / 100); tp = A["price"] + TP_FIB * amp_A
            rA, rC = rsi_series[A["idx"]], rsi_series[C["idx"]]
            div = (rA is not None and rC is not None and rC > rA)
        amp_pct = amp_A / A["price"] * 100
        if amp_pct < MIN_A_MOVE_PCT:            # belleza: amplitud mínima
            _cnt(stats, "1_muere_amplitud")
            continue
        if cross_pct < MIN_C_CROSS_PCT:         # cruce no marginal
            _cnt(stats, "2_muere_cruce")
            continue
        if not geo:
            _cnt(stats, "3_muere_geometria")
            continue
        # contexto escalonado (VALIDADO en backtest): A viene de máximos/mínimos crecientes.
        # "sin escalones" dio negativo, así que lo hacemos requisito.
        if s >= 1:
            prev = pivotes[s - 1]
            contexto = (prev["type"] == "H" and prev["price"] < A["price"]) if direccion == "short" \
                       else (prev["type"] == "L" and prev["price"] > A["price"])
        else:
            contexto = False
        if not contexto:
            _cnt(stats, "4_muere_escalones")
            if not laxo:
                continue
        # magnitud de la divergencia (cuánta fuerza perdió el RSI, a favor del giro)
        if rA is not None and rC is not None:
            div_mag = (rA - rC) if direccion == "short" else (rC - rA)
        else:
            div_mag = 0.0
        if div_mag <= MIN_DIV_MAG:
            _cnt(stats, "5_muere_divergencia")
            if EXIGIR_DIVERGENCIA and not laxo:   # apagado: no predijo nada en el estudio
                continue
        _cnt(stats, "6_SOBREVIVE")
        score = _calidad(amp_pct, cross_pct)      # amplitud + sobre-extensión de C
        # el ajuste por tendencia / reversa ahora se hace en _scan_coin (tiene el 'modo')
        out.append({
            "dir": direccion, "O": O["price"], "A": A["price"], "B": B["price"], "C": C["price"],
            "tO": velas[O["idx"]]["time"], "tA": velas[A["idx"]]["time"],
            "tB": velas[B["idx"]]["time"], "tC": velas[C["idx"]]["time"],
            "entrada": entrada, "stop": stop, "tp": tp, "div": div, "div_mag": div_mag,
            "score": score, "C_idx": C["idx"], "amp_pct": amp_pct, "sobre": cross_pct,
            "prob": int(round(score * 10)),        # probabilidad estimada, en %
            "esc_ok": contexto, "div_ok": div_mag > MIN_DIV_MAG,
        })
    return out


def abc_formandose(velas, pivotes, direccion):
    if len(pivotes) < 3:
        return None
    O, A, B = pivotes[-3], pivotes[-2], pivotes[-1]
    patron = ("L", "H", "L") if direccion == "short" else ("H", "L", "H")
    if (O["type"], A["type"], B["type"]) != patron:
        return None
    precio = velas[-1]["close"]
    if direccion == "short":
        amp_A = A["price"] - O["price"]
        if amp_A <= 0 or (amp_A / A["price"] * 100) < MIN_A_MOVE_PCT:
            return None
        if B["price"] <= O["price"] or (A["price"] - B["price"]) < B_MIN_RETRACE * amp_A:
            return None
        if B["price"] < precio < A["price"]:
            return {"dir": "short", "O": O["price"], "A": A["price"], "B": B["price"],
                    "tO": velas[O["idx"]]["time"], "tA": velas[A["idx"]]["time"],
                    "tB": velas[B["idx"]]["time"],
                    "falta_pct": (A["price"] - precio) / precio * 100}
    else:
        amp_A = O["price"] - A["price"]
        if amp_A <= 0 or (amp_A / A["price"] * 100) < MIN_A_MOVE_PCT:
            return None
        if B["price"] >= O["price"] or (B["price"] - A["price"]) < B_MIN_RETRACE * amp_A:
            return None
        if A["price"] < precio < B["price"]:
            return {"dir": "long", "O": O["price"], "A": A["price"], "B": B["price"],
                    "tO": velas[O["idx"]]["time"], "tA": velas[A["idx"]]["time"],
                    "tB": velas[B["idx"]]["time"],
                    "falta_pct": (precio - A["price"]) / precio * 100}
    return None


# ==============================================================================
# 6) PRESENTACION
# ==============================================================================
# --- Colores ANSI (apagalos con USE_COLOR = False si tu terminal no los soporta) ---
USE_COLOR = True
_RESET = "\033[0m"; _BOLD = "\033[1m"; _DIM = "\033[2m"
_GREEN = "\033[92m"; _YELLOW = "\033[93m"; _BLUE = "\033[94m"; _RED = "\033[91m"; _CYAN = "\033[96m"


def col(txt, code):
    return f"{code}{txt}{_RESET}" if USE_COLOR else txt


def barra(score):
    ll = max(0, min(10, int(round(score))))
    return "█" * ll + "░" * (10 - ll)


def hora_corta(ms):
    return (dt.datetime.fromtimestamp(ms / 1000, dt.timezone.utc) + dt.timedelta(hours=TZ_OFFSET)).strftime("%d-%m %H:%M")


def apalancamiento():
    return RIESGO_PCT / STOP_PCT, CUENTA_USDT * RIESGO_PCT / 100


def linea_relato(s, symbol, tf, tend):
    dir_txt = "SHORT 🔻" if s["dir"] == "short" else "LONG 🔺"
    dir_c = _RED if s["dir"] == "short" else _GREEN
    lev, perdida = apalancamiento()
    fill = s["entrada"] * (1 + SLIPPAGE_PCT / 100) if s["dir"] == "short" else s["entrada"] * (1 - SLIPPAGE_PCT / 100)
    dm = s.get("div_mag", 0)
    div = f"FUERTE ✓ ({dm:.0f})" if dm > 5 else (f"leve ({dm:.0f})" if dm > 0 else "—")
    sc = s["score"]; sc_c = _GREEN if sc >= 7 else _YELLOW
    print()
    print(f"  {col(symbol, _BOLD)}  ·  {col(dir_txt, dir_c)}  ·  [{tf}]  ·  "
          f"{col(f'{sc:.1f}/10', sc_c)} {col(barra(sc), sc_c)}")
    print(f"  {col('├', _DIM)} tendencia {tend['label']}   ·   divergencia {div}")
    print(f"  {col('├', _DIM)} O {s['O']:.6g}  →  A {s['A']:.6g}  →  B {s['B']:.6g}  →  C {s['C']:.6g}")
    print(f"  {col('├', _DIM)} {col('horas', _DIM)}  O {hora_corta(s['tO'])} · A {hora_corta(s['tA'])} · B {hora_corta(s['tB'])} · C {hora_corta(s['tC'])}")
    risk = abs(s['stop'] - s['entrada'])
    prot = s['entrada'] - 3 * risk if s['dir'] == "short" else s['entrada'] + 3 * risk
    print(f"  {col('├', _DIM)} {col('entrada', _BOLD)} {s['entrada']:.6g} (real ~{fill:.6g})  ·  stop {s['stop']:.6g}  ·  {lev:.0f}x  ·  riesgo {perdida:.2f} USDT")
    print(f"  {col('└', _DIM)} {col('salida', _BOLD)}: dejá correr · protegé al llegar a +3R ({prot:.6g}) y seguí con trailing 2R detrás")


# ==============================================================================
#  DASHBOARD VISUAL (genera dashboard.html)
# ==============================================================================
def _svg_mini(s):
    risk = abs(s["stop"] - s["entrada"])
    prot = s["entrada"] - 3 * risk if s["dir"] == "short" else s["entrada"] + 3 * risk
    pts = [s["O"], s["A"], s["B"], s["C"]]
    allp = pts + [s["stop"], prot]
    lo, hi = min(allp), max(allp)
    rng = (hi - lo) or 1
    W, H, pad = 250, 130, 18
    yy = lambda p: pad + (hi - p) / rng * (H - 2 * pad)
    xs = [25, 95, 165, 225]
    poly = " ".join(f"{xs[i]},{yy(pts[i]):.1f}" for i in range(4))
    dir_col = "#f6465d" if s["dir"] == "short" else "#0ecb81"
    marks = ""
    for i in range(4):
        marks += (f'<circle cx="{xs[i]}" cy="{yy(pts[i]):.1f}" r="3.5" fill="#2b6cff"/>'
                  f'<text x="{xs[i]}" y="{yy(pts[i]) - 7:.1f}" fill="#9aa4b3" font-size="10" text-anchor="middle">{"OABC"[i]}</text>')
    return (f'<svg viewBox="0 0 {W} {H}" width="100%" style="margin:6px 0">'
            f'<line x1="10" y1="{yy(s["A"]):.1f}" x2="{W - 10}" y2="{yy(s["A"]):.1f}" stroke="#f0b90b" stroke-width="1" stroke-dasharray="4 3"/>'
            f'<line x1="10" y1="{yy(s["stop"]):.1f}" x2="{W - 10}" y2="{yy(s["stop"]):.1f}" stroke="#f6465d" stroke-width="1" stroke-dasharray="3 3" opacity="0.6"/>'
            f'<line x1="10" y1="{yy(prot):.1f}" x2="{W - 10}" y2="{yy(prot):.1f}" stroke="#0ecb81" stroke-width="1" stroke-dasharray="3 3" opacity="0.6"/>'
            f'<polyline points="{poly}" fill="none" stroke="{dir_col}" stroke-width="2"/>{marks}</svg>')


def _card(s, symbol, tf, tend, estado, bcol):
    dir_txt = "SHORT" if s["dir"] == "short" else "LONG"
    dir_col = "#f6465d" if s["dir"] == "short" else "#0ecb81"
    sc = s["score"]
    dm = s.get("div_mag", 0)
    divtxt = f"fuerte ({dm:.0f})" if dm > 5 else (f"leve ({dm:.0f})" if dm > 0 else "—")
    filled = int(round(sc))
    bar = "".join(f'<span style="display:inline-block;width:9px;height:9px;margin-right:2px;border-radius:2px;'
                  f'background:{"#0ecb81" if i < filled else "#2a303c"}"></span>' for i in range(10))
    return (f'<div class="card">'
            f'<div class="chead"><span class="sym">{symbol}</span>'
            f'<span class="dir" style="color:{dir_col}">{dir_txt}</span>'
            f'<span class="tf">{tf}</span>'
            f'<span class="badge" style="background:{bcol}">{estado}</span></div>'
            f'<div class="score">{bar} <b>{sc}/10</b></div>'
            f'{_svg_mini(s)}'
            f'<div class="meta">tendencia {tend["label"]} · divergencia {divtxt}</div>'
            f'<div class="lvls">O {s["O"]:.6g} → A {s["A"]:.6g} → B {s["B"]:.6g} → C {s["C"]:.6g}</div>'
            f'<div class="lvls"><b>entrada</b> {s["entrada"]:.6g} · stop {s["stop"]:.6g} · trailing 3R/2R</div>'
            f'</div>')


_ESTILO_DASH = """
*{box-sizing:border-box}
body{background:#0b0e11;color:#eaecef;font-family:'Segoe UI',Roboto,Arial,sans-serif;margin:0}
.app{display:flex;min-height:100vh}
.sidebar{width:224px;background:#1e2329;border-right:1px solid #2b3139;padding:18px 14px;display:flex;flex-direction:column;gap:5px;position:sticky;top:0;height:100vh}
.brand{font-size:16px;font-weight:700;color:#2b6cff;display:flex;align-items:center;gap:9px;padding:6px 8px 18px}
.nav{display:flex;align-items:center;gap:11px;color:#9aa4b3;text-decoration:none;padding:10px 12px;border-radius:9px;font-size:14px;cursor:pointer}
.nav i{width:18px;text-align:center}
.nav:hover{background:#252b33;color:#eaecef}
.nav.active{background:rgba(75,139,255,.12);color:#2b6cff;font-weight:600}
.soon{margin-left:auto;font-size:11px;color:#a3abb8;background:#2b3139;padding:2px 7px;border-radius:8px}
.sfoot{margin-top:auto;color:#a3abb8;font-size:12px;padding:10px 8px}
.main{flex:1;padding:22px 26px;max-width:1500px}
.topbar{display:flex;align-items:flex-start;justify-content:space-between;margin-bottom:22px}
.topbar h1{font-size:22px;margin:0}
.upd{color:#9aa4b3;font-size:12px;display:inline-flex;align-items:center;gap:6px;margin-top:5px}
.tag{color:#9aa4b3;font-size:12px;background:#1e2329;border:1px solid #2b3139;padding:7px 13px;border-radius:20px}
.kpis{display:grid;grid-template-columns:repeat(4,1fr);gap:14px;margin-bottom:8px}
.kpi{background:#1e2329;border:1px solid #2b3139;border-radius:12px;padding:16px;display:flex;align-items:center;gap:14px}
.kpi-ic{font-size:22px}
.kpi-val{font-size:24px;font-weight:700;line-height:1}
.kpi-lbl{color:#9aa4b3;font-size:12px;margin-top:4px}
.sect-title{display:flex;align-items:center;gap:9px;font-size:13px;font-weight:600;color:#eaecef;margin:26px 0 12px;text-transform:uppercase;letter-spacing:.05em}
.sect-title i{color:#2b6cff}
.cnt{background:#2b3139;color:#9aa4b3;font-size:11px;padding:1px 8px;border-radius:10px;font-weight:600}
.grid{display:grid;grid-template-columns:repeat(auto-fill,minmax(320px,1fr));gap:14px}
.card{background:#1e2329;border:1px solid #2b3139;border-radius:14px;padding:15px;transition:border-color .15s}
.card:hover{border-color:#39424f}
.chead{display:flex;align-items:center;gap:8px;margin-bottom:6px}
.sym{font-weight:700;font-size:15px}
.dir{font-weight:600;font-size:12px}
.tf{color:#9aa4b3;font-size:11px;background:#252b33;padding:1px 7px;border-radius:6px}
.badge{margin-left:auto;color:#0b0e11;font-size:10px;font-weight:700;padding:3px 9px;border-radius:10px;letter-spacing:.03em}
.score{margin:8px 0 2px}
.meta,.lvls{color:#9aa4b3;font-size:12px;margin-top:7px}
.lvls b{color:#eaecef}
.pills{display:flex;flex-wrap:wrap;gap:8px}
.pill{background:#1e2329;border:1px solid #2b3139;color:#c7ccd6;font-size:12px;padding:7px 12px;border-radius:20px}
.empty{color:#9aa4b3;text-align:center;padding:70px 20px}
.empty i{font-size:34px;color:#39424f;display:block;margin-bottom:12px}
@media(max-width:820px){.kpis{grid-template-columns:repeat(2,1fr)}.sidebar{display:none}}
"""


def generar_dashboard(armados, por_armarse, recientes, formandose):
    ahora = dt.datetime.now().strftime("%Y-%m-%d %H:%M")

    def seccion(lst, titulo, icono, estado, bcol):
        if not lst:
            return ""
        cards = "".join(_card(s, sym, tf, tend, estado, bcol) for _sc, sym, tf, s, tend in lst)
        return (f'<div class="sect-title"><i class="{icono}"></i> {titulo} <span class="cnt">{len(lst)}</span></div>'
                f'<div class="grid">{cards}</div>')

    secc = (seccion(armados, "Armados · entrá ahora", "fa-solid fa-crosshairs", "ARMADO", "#0ecb81")
            + seccion(por_armarse, "Por armarse", "fa-solid fa-hourglass-half", "POR ARMARSE", "#f0b90b")
            + seccion(recientes, "Recientes · para mirar", "fa-solid fa-magnifying-glass", "RECIENTE", "#2b6cff"))
    if formandose:
        pills = "".join(
            f'<span class="pill">{"🔻" if f["dir"] == "short" else "🔺"} <b>{sym}</b> [{tf}] · falta {f["falta_pct"]:.1f}%</span>'
            for sym, tf, f, tend in formandose)
        secc += (f'<div class="sect-title"><i class="fa-solid fa-seedling"></i> Formándose <span class="cnt">{len(formandose)}</span></div>'
                 f'<div class="pills">{pills}</div>')
    if not secc:
        secc = ('<div class="empty"><i class="fa-solid fa-moon"></i>'
                '<p>Sin setups de calidad ahora. El mercado no ofrece ABC lindos — volvé a escanear más tarde.</p></div>')

    def kpi(icono, valor, label, color):
        return (f'<div class="kpi"><div class="kpi-ic" style="color:{color}"><i class="{icono}"></i></div>'
                f'<div><div class="kpi-val">{valor}</div><div class="kpi-lbl">{label}</div></div></div>')
    kpis = (kpi("fa-solid fa-crosshairs", len(armados), "Armados", "#0ecb81")
            + kpi("fa-solid fa-hourglass-half", len(por_armarse), "Por armarse", "#f0b90b")
            + kpi("fa-solid fa-magnifying-glass", len(recientes), "Recientes", "#2b6cff")
            + kpi("fa-solid fa-seedling", len(formandose), "Formándose", "#9aa4b3"))

    def nav(icono, txt, activo=False, soon=False):
        cls = "nav active" if activo else "nav"
        badge = " <span class='soon'>pronto</span>" if soon else ""
        return f'<a class="{cls}"><i class="{icono}"></i> {txt}{badge}</a>'
    menu = (nav("fa-solid fa-chart-line", "Setups", activo=True)
            + nav("fa-solid fa-flask", "Forward-test", soon=True)
            + nav("fa-solid fa-chart-pie", "Estadísticas", soon=True)
            + nav("fa-solid fa-book", "Journal", soon=True)
            + nav("fa-solid fa-gear", "Configuración", soon=True))

    html = ("<!DOCTYPE html><html lang='es'><head><meta charset='UTF-8'>"
            "<meta name='viewport' content='width=device-width,initial-scale=1'>"
            "<title>ABC Scanner · Dashboard</title>"
            "<link rel='stylesheet' href='https://cdnjs.cloudflare.com/ajax/libs/font-awesome/6.5.1/css/all.min.css'>"
            "<style>" + _ESTILO_DASH + "</style></head><body><div class='app'>"
            "<aside class='sidebar'>"
            "<div class='brand'><i class='fa-solid fa-wave-square'></i> ABC Scanner</div>"
            f"<nav>{menu}</nav>"
            "<div class='sfoot'>v3 · 15m/RSI14 · trailing 3R/2R</div></aside>"
            "<main class='main'><header class='topbar'>"
            "<div><h1>Setups del mercado</h1>"
            f"<div class='upd'><i class='fa-regular fa-clock'></i> Actualizado {ahora}</div></div>"
            "<div class='tag'>15m + 1h · 42 monedas</div></header>"
            f"<section class='kpis'>{kpis}</section><section>{secc}</section>"
            "</main></div></body></html>")
    try:
        with open("dashboard.html", "w", encoding="utf-8") as f:
            f.write(html)
    except Exception as e:
        print(f"   [!] no pude escribir el dashboard: {e}")


def loguear_senal(now_ms, symbol, tf, estado, s, tend):
    """Guarda cada señal en signals_log.csv una sola vez (dedup por setup)."""
    key = (symbol, tf, s["dir"], s["tC"])
    if key in LOGUEADOS:
        return
    LOGUEADOS.add(key)
    nuevo = not os.path.exists(LOG_FILE)
    try:
        with open(LOG_FILE, "a", newline="", encoding="utf-8") as fh:
            w = csv.writer(fh)
            if nuevo:
                w.writerow(["fecha_detectado", "symbol", "tf", "estado", "dir", "score",
                            "entrada", "stop", "tp", "tendencia", "divergencia", "fecha_C"])
            w.writerow([fecha_local(now_ms), symbol, tf, estado, s["dir"], s["score"],
                        f"{s['entrada']:.8g}", f"{s['stop']:.8g}", f"{s['tp']:.8g}",
                        tend["label"], "si" if s.get("div") else "no", fecha_local(s["tC"])])
    except Exception as e:
        print(f"   [!] no pude escribir el log: {e}")


# ==============================================================================
# 7) ESCANEO
# ==============================================================================
def _scan_coin(symbol):
    """Wrapper a prueba de balas: si UNA moneda falla, no se cae el escaneo entero.
       (Con 'Todas' son ~500 monedas; alcanza con que una traiga datos raros.)"""
    try:
        return _scan_coin_raw(symbol)
    except Exception as e:
        print(f"   [!] {symbol} falló y se saltea: {e}")
        return {"armados": [], "por_armarse": [], "recientes": [], "formandose": [], "ok": False}


def _scan_coin_raw(symbol):
    """Analiza UNA moneda de punta a punta. Se corre en paralelo (hilos)."""
    out = {"armados": [], "por_armarse": [], "recientes": [], "formandose": [], "ok": False}
    velas_tf = {tf: fetch_klines(symbol, tf, KLINES_LIMIT) for tf in ("15m", "1h")}
    tend = _tendencia_multi(velas_tf.get("15m"), velas_tf.get("1h"))
    if tend is None:                       # lateral: ya NO se descarta (el filtro no predecía)
        tend = {"bias": None, "label": "lateral", "fuerza": 0, "align": False,
                "modo": "tendencia", "d15": "nd", "d1h": "nd"}
    if USAR_FILTRO_TENDENCIA and tend["bias"] is None:
        return out
    out["ok"] = True
    # Se buscan ABC en las DOS direcciones; la tendencia queda solo como dato informativo.
    dirs = [tend["bias"]] if (USAR_FILTRO_TENDENCIA and tend["bias"]) else ["long", "short"]
    for tf in TIMEFRAMES:
        velas = velas_tf.get(tf) or fetch_klines(symbol, tf, KLINES_LIMIT)
        rsi_period = RSI_BY_TF.get(tf, 14)
        if not velas or len(velas) < rsi_period + PIVOT_WINDOW + 5:
            continue
        closes = [v["close"] for v in velas]
        rsi_series = rsi_wilder(closes, rsi_period)
        pivotes = find_pivots(velas)
        precio = velas[-1]["close"]
        now_t = velas[-1]["time"]

        for direccion in dirs:
            comps = abc_completos(velas, rsi_series, pivotes, direccion)
            comps = [c for c in comps
                     if (now_t - c["tC"]) / 3600000.0 <= MAX_C_AGE_HOURS and c["score"] >= MIN_SCORE]
            if comps:
                s = max(comps, key=lambda x: x["tC"])
                roto = False
                for j in range(s["C_idx"] + 1, len(velas)):
                    if (s["dir"] == "long" and velas[j]["low"] < s["C"] * 0.999) or \
                       (s["dir"] == "short" and velas[j]["high"] > s["C"] * 1.001):
                        roto = True
                        break
                if not roto:
                    # informativo: marca si va en contra de la tendencia de fondo
                    s["reversa"] = bool(tend["bias"]) and tend["bias"] != direccion
                    # ÉLITE (validado 19-jul, 431 casos, 85%/86% out-of-sample):
                    # onda A ≥6% + CONTRA la tendencia de fondo = el mejor grupo del
                    # estudio (86% da la corrección, mov. mediano 5%). Se marca aparte.
                    s["elite"] = (s["amp_pct"] >= 6.0 and bool(tend["bias"])
                                  and tend["bias"] != direccion)
                    # ventana de velas para dibujar el gráfico real en la tarjeta
                    # (ya las tenemos bajadas: no cuesta un solo pedido extra)
                    s["velas"] = velas[max(0, s["C_idx"] - 90): s["C_idx"] + 46]
                    # ¿El precio YA tocó el nivel de A después de formarse C?
                    # Si ya lo tocó, el setup YA SE JUGÓ: no puede estar "por armarse".
                    ya_toco = any(v2["low"] <= s["entrada"] <= v2["high"]
                                  for v2 in velas[s["C_idx"] + 1:])
                    s["ya_toco"] = ya_toco
                    adist = abs(precio - s["entrada"]) / s["entrada"]
                    if adist <= RETEST_TOL:
                        # está EN el nivel ahora mismo → accionable igual
                        out["armados"].append((s["score"], symbol, tf, s, tend))
                    elif ya_toco:
                        out["recientes"].append((s["score"], symbol, tf, s, tend))
                    elif adist <= NEAR_TOL:
                        out["por_armarse"].append((s["score"], symbol, tf, s, tend))
                    else:
                        out["recientes"].append((s["score"], symbol, tf, s, tend))

            f = abc_formandose(velas, pivotes, direccion)
            if f:
                f["velas"] = velas[-150:]        # ventana para dibujar el gráfico
                # ¿candidato a ÉLITE? La onda A (de O a A) ya está hecha, y la
                # tendencia de fondo ya se conoce. Solo falta que la C confirme.
                amp_A = abs(f["A"] - f["O"]) / f["A"] * 100
                f["amp_pct"] = amp_A
                f["elite_potencial"] = (amp_A >= 6.0 and bool(tend["bias"])
                                        and tend["bias"] != direccion)
                out["formandose"].append((symbol, tf, f, tend))
    return out


def escanear(watchlist=None):
    _WL_ACTUAL = watchlist or WATCHLIST
    ahora = dt.datetime.now().strftime("%Y-%m-%d %H:%M")
    now_ms = int(time.time() * 1000)
    print("\n" + col("═" * 66, _CYAN))
    print(col(f"  ESCÁNER ABC   ·   {ahora}   ·   mejores primero", _BOLD + _CYAN))
    print(col("═" * 66, _CYAN))

    armados, por_armarse, recientes, formandose = [], [], [], []
    n_ok = 0

    from concurrent.futures import ThreadPoolExecutor
    # Menos hilos cuando son muchas monedas, para no gatillar el rate-limit de BingX.
    workers = 6 if len(_WL_ACTUAL) > 120 else 12
    with ThreadPoolExecutor(max_workers=workers) as ex:
        for res in ex.map(_scan_coin, _WL_ACTUAL):
            if res["ok"]:
                n_ok += 1
            armados += res["armados"]
            por_armarse += res["por_armarse"]
            recientes += res["recientes"]
            formandose += res["formandose"]

    armados.sort(key=lambda x: x[0], reverse=True)
    por_armarse.sort(key=lambda x: x[0], reverse=True)
    recientes.sort(key=lambda x: x[0], reverse=True)

    if not (armados or por_armarse or recientes or formandose):
        print(col(f"\n  (sin setups de calidad ahora · {n_ok}/{len(_WL_ACTUAL)} monedas con tendencia clara, el resto laterales/sin datos)", _DIM))

    if armados:
        print(col("\n  🟢 ARMADOS · entrá ahora (precio en el retest de A)", _GREEN + _BOLD))
        for sc, symbol, tf, s, tend in armados:
            linea_relato(s, symbol, tf, tend)
            loguear_senal(now_ms, symbol, tf, "ARMADO", s, tend)
    if por_armarse:
        print(col("\n  🟡 POR ARMARSE · preparate (C cruzó A, esperá el retest)", _YELLOW + _BOLD))
        for sc, symbol, tf, s, tend in por_armarse:
            linea_relato(s, symbol, tf, tend)
            loguear_senal(now_ms, symbol, tf, "POR_ARMARSE", s, tend)
    if recientes:
        print(col("\n  🔎 RECIENTES · ABC de calidad (últimas 48h) para ir a mirar en el gráfico", _CYAN + _BOLD))
        for sc, symbol, tf, s, tend in recientes[:8]:
            linea_relato(s, symbol, tf, tend)
        for sc, symbol, tf, s, tend in recientes:      # todos los formados van a la base de datos
            loguear_senal(now_ms, symbol, tf, "RECIENTE", s, tend)
    if formandose:
        print(col("\n  🔵 FORMÁNDOSE · aviso temprano (A y B listos, C en desarrollo)", _BLUE + _BOLD))
        for symbol, tf, f, tend in formandose:
            flecha = col("SHORT 🔻", _RED) if f["dir"] == "short" else col("LONG 🔺", _GREEN)
            print(f"  {col('·', _DIM)} {col(symbol, _BOLD)} [{tf}] · {flecha} · {tend['label']} · "
                  f"falta ~{f['falta_pct']:.2f}% para cruzar A ({f['A']:.6g})")

    print(col("\n" + "─" * 66, _DIM))
    print(f"  {col(f'🟢 {len(armados)} armados', _GREEN)}   "
          f"{col(f'🟡 {len(por_armarse)} por armarse', _YELLOW)}   "
          f"{col(f'🔎 {len(recientes)} recientes', _CYAN)}   "
          f"{col(f'🔵 {len(formandose)} formándose', _BLUE)}")
    print(col("  Regla de oro: UNA entrada por setup. Si te saca el stop, murió.", _DIM))
    generar_dashboard(armados, por_armarse, recientes, formandose)
    print(col("  📊 Dashboard visual generado → abrí 'dashboard.html' en el navegador.", _CYAN))
    return armados, por_armarse, recientes, formandose


def main():
    os.system("")   # habilita los colores ANSI en la terminal de Windows
    print(col("Escáner ABC + RSI v3 · un escaneo y corta solo.", _BOLD + _CYAN))
    print(col(f"Vigilando {len(WATCHLIST)} monedas · setups en 15m · tendencia 15m+1h.", _DIM))
    print(col(f"Filtros: calidad ≥ {MIN_SCORE}/10 · ABC de últimas {MAX_C_AGE_HOURS} h · solo tendencia clara.", _DIM))
    print(col("⚠️  VERSION 3 — validá contra tu ojo antes de operar en vivo.", _YELLOW))
    try:
        escanear()
    except Exception as e:
        print(f"[!] error en el escaneo: {e}")
    print(col("\n  ✔ Escaneo terminado. Corré 'python escaner_abc_rsi.py' para buscar de nuevo.", _CYAN))


if __name__ == "__main__":
    main()
