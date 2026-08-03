# 📘 Guía del Proyecto — Bot Escáner ABC + RSI

> Documento maestro. Se actualiza en cada paso para no perder nunca el contexto.
> **Última actualización:** 2026-07-17
> **Ubicación del proyecto:** `S:\bot-trading\` (todo en disco S para no llenar C).

---

## 1. Objetivo

Construir un **escáner de señales** para trading de futuros en BingX que vigile
varias monedas y avise cuándo una cumple la estrategia de Lucas (ABC + RSI +
tendencia). El bot **solo avisa, no ejecuta órdenes** — Lucas decide cada entrada.

Meta de fondo: afinar el ojo de Lucas ("precisión de francotirador"), reducir
pérdidas y maximizar profit. La "perfección" es el proceso, no un resultado de un día.

---

## 2. Estado actual

**Fase:** Paso 2 — correr el escáner por primera vez en la PC de Lucas.
**Setup listo:** Python 3.14.6 instalado. Proyecto entero en `S:\bot-trading\`.
**Bloqueo activo:** el entorno de cómputo de Claude está caído → Claude no puede
testear/validar código de su lado. No afecta al escáner, que corre localmente.

---

## 3. La estrategia en una línea

Detectar correcciones **ABC** de Elliott bien marcadas, con **divergencia en
RSI(125)**, y entrar **a favor de la tendencia** (filtro EMA) en el **retest**
del nivel de la onda A. Stop en la invalidación, take profit parcial en el
0,382 de Fibonacci. (Detalle completo en `playbook_estrategia_ABC_RSI.md`.)

---

## 4. Archivos del proyecto (todos en `S:\bot-trading\`)

**Estado: limpio al 19-jul-2026.** Quedaron 13 archivos, todos con propósito.

### El bot (lo que corre)

| Archivo | Qué es |
|---|---|
| `escaner_abc_rsi.py` | **El motor.** Config, descarga de BingX, detección de ABC, score de probabilidad, categorías, escaneo en paralelo. |
| `servidor.py` | **La app web.** Todas las vistas (Setups, Mercados, Control), gráficos de velas, favoritos, auto-scan. Importa del motor. |
| `signals_log.csv` | Registro de señales detectadas. Alimenta la pestaña Conclusiones. Se crea/actualiza solo. |
| `futuros_estandar.txt` | Lista blanca de monedas de Futuros Estándar (la carga Lucas a mano; vacío = sin filtro). |
| `diario.json` | Control personal: balance, objetivo, trades manuales y favoritos. Se crea al usar la sección Control. |

### Validación

| Archivo | Qué es |
|---|---|
| `validar_estrategia.py` | **EL validador.** Único script válido para probar cambios. Importa la lógica REAL del motor, mide si se da la corrección, con grupo de control y out-of-sample. |

### Documentación

| Archivo | Qué es |
|---|---|
| `GUIA_PROYECTO.md` | **Este documento.** Mapa maestro e historia de decisiones. |
| `playbook_estrategia_ABC_RSI.md` | Las reglas validadas + tablas de probabilidad + lo que se descartó. |
| `ESTRATEGIA_ELLIOTT.md` | Especificación (marco Elliott + método de Lucas en sus palabras). |
| `analisis_historial_BingX.md` | Análisis de las 70 operaciones reales de Lucas. |
| `PROMPT_MIGRACION.txt` | Contexto completo para migrar el proyecto a otra IA. **Mantener actualizado.** |

### Obsoletos (marcados con ⛔ adentro, se conservan por dependencias cruzadas)

`backtest.py` · `backtest_trail.py` · `monte_carlo.py` · `forward_test.py`

Miden con **stop mecánico**, que el estudio del 19-jul descartó. **No usar para decidir nada.**
Se importan entre ellos, por eso no se borraron. Si algún día se limpian, hay que ir juntos.

### Borrados el 19-jul (no volver a crearlos)

`backtest_mtf.py` · `backtest_stop.py` · `backtest_exit.py` · `dashboard.html` ·
`validar.py` · `validador_trades.html` · `__pycache__/`

---

## 4-bis. REGLA DE MANTENIMIENTO (a rajatabla)

El orden es lo que permite arreglar rápido cuando algo se rompe. Después de **cada** cambio:

1. **`GUIA_PROYECTO.md`** — anotar qué se cambió y por qué (con datos si hubo medición).
2. **`playbook_estrategia_ABC_RSI.md`** — si cambió una regla de la estrategia.
3. **`PROMPT_MIGRACION.txt`** — actualizar el estado actual y los pendientes.
4. **Nada entra al bot sin pasar por `validar_estrategia.py`** (ver protocolo en el playbook).
5. Si un archivo queda obsoleto: cartel ⛔ adentro + marcarlo en el inventario de arriba.

---

## 5. Bitácora de pasos

### ✅ Completado
- Estrategia formalizada en reglas numéricas (playbook).
- Filtro de tendencia long/short definido (EMA).
- Análisis del historial real: 70 trades → hallazgos clave (ver sección 7).
- Validador manual (HTML) construido.
- Escáner v1 (Python) escrito.
- **Paso 1 — Python instalado**: Python 3.14.6 + pip 26.1.2. ✅
- **Proyecto migrado a `S:\bot-trading\`** (para no llenar el disco C). Copia
  vieja en `C:\...\Downloads\bot-trading` → a borrar.

### ✅ Completado (cont.)
- **Paso 2 — Escáner corrido con éxito** (2026-07-15 02:11). Corre entero sin
  errores; primer ciclo dio "sin setups validos en este momento" (normal).

### ✅ Completado (cont.)
- **Paso 3 (parte 1) — Diagnóstico:** `validar.py` con modo debug reveló que el
  detector veía la geometría de los ABC (encontró el short real de WET del
  14-jul), pero el filtro de **divergencia RSI(125) bloqueaba TODO**: en 15m el
  RSI(125) está casi plano (ej. 51,1 vs 51,9) y no diverge a la escala del ABC.
- **Aclaración de estrategia de Lucas:** la divergencia NO es obligatoria; su
  núcleo es **ABC a favor de la tendencia** (continuación). La divergencia es
  confirmación extra cuando aparece.

### ✅ Completado (cont.)
- **Paso 3 (parte 2) — Recalibración y validación EXITOSA:**
  - Divergencia → **confirmación soft** (se muestra, no bloquea).
  - Filtro duro = geometría ABC (C≤A, B bonita) + tendencia (EMA).
  - **RSI por temporalidad:** 15m → 14, 1h → 21 (descartado el 125).
  - **✅ El validador cazó el short real de WET del 14-jul** (setup #5, entrada
    0.0681 ≈ la real). Con RSI 14 ese trade SÍ muestra divergencia (73,6→63,6):
    la intuición de Lucas era correcta, el 125 era demasiado lento.
  - Detectó 5 setups limpios en WET/10 días y NO marcó las re-entradas.
- **Stop fijo 0,60% aplicado** (STOP_MODE="fijo") → resuelve el stop minúsculo
  cuando C queda pegado a A.

### ⏳ Próximos pasos (mañana)
1. **Cablear el slippage** (0,15-0,25% peor que A) en el riesgo efectivo.
   Constante `SLIPPAGE_PCT=0.20` ya está en ambos scripts, falta usarla en la math.
2. **Validar más monedas** (un ganador grande tipo DEEP/RPL, y un long).
3. **Paso 4 — Calibrar "belleza"** (ventana de pivote / umbral de B).
4. **Pendiente (requiere entorno de cómputo):** backtest + Monte Carlo del reto.

---

## Avance 16-jul

- **Relato con coordenadas integrado** al validador: cada setup válido cuenta la
  historia (O→A→B→C con fechas y precios) automáticamente.
- **Filtro de "belleza" por amplitud:** `MIN_A_MOVE_PCT = 3.0` — la onda A debe
  moverse ≥3%, descarta micro-ABC de ruido. En DEEP bajó de 12 a 7 setups.
- **Validado en DEEP** (2ª moneda): detector caza ABC pronunciados en otra
  cripto. Pendiente: que Lucas juzgue "a ojo" si los shorts trend-aligned son bonitos.
- **Nota:** el validador muestra ambas direcciones; el escáner en vivo filtra por
  tendencia (en DEEP bajista → solo shorts).
- **Escáner v2 construido y PROBADO OK:** clasifica los ABC en 3 estados —
  🟢 ARMADO, 🟡 POR ARMARSE, 🔵 FORMÁNDOSE. Corrió las 14 monedas y clasificó
  bien (1 armado, 3 por armarse, 3 formándose). Cada uno con relato + niveles.
- **Escáner v3 construido y PROBADO OK** (16-jul 02:33):
  - **Análisis de tendencia:** EMA 50 vs 200 + pendiente → "alcista/bajista
    fuerte o débil"; descarta laterales. Tendencia fuerte suma +0,5 al score.
  - **Filtro de recencia** (48h) → el DEEP viejo del 10-jul desapareció. ✅
  - **Puntaje de calidad 0-10** (amplitud A 3,5 + B con cuerpo 2 + fuerza de
    cruce 2,5 + divergencia 2) → ordena mejor-primero, corte en MIN_SCORE=5.
    Filtró ZEC (4,2) y NMR por baja calidad. ✅
  - **Margen mínimo de cruce de C** (MIN_C_CROSS_PCT=0,2%) → evita cruces marginales.
  - Resultado del test: 0 armados · 1 por armarse (DEEP 5,9) · 2 formándose.
- **Perilla de probabilidad:** subir MIN_SCORE (5→7) para ver solo alta convicción.

- **Registro automático de señales** (`signals_log.csv`): cada señal se guarda
  una vez (dedup por setup) con fecha/score/niveles/tendencia/divergencia.
  Empieza a acumular un forward-test real desde el 16-jul, mientras el backtest
  histórico espera el entorno de cómputo.

### Precisión de coordenadas (verificado 16-jul ~03:00)
- Lucas veía las coordenadas del bot como "aprox" vs su gráfico.
- **Verificado:** el precio en vivo de su pantalla (0.01806) = API del bot (0.01806/07).
  Mismo feed → los datos NO están mal. Causas de la diferencia percibida:
  1. Miraba 1h pero el setup era 15m (velas fusionadas no coinciden).
  2. El pivote es la mecha exacta de una vela; su ojo marca 1-2 velas al costado.
- **Hecho:** el escáner ahora muestra fecha/hora de los 4 puntos (O,A,B,C).
- **Pendiente:** calibrar `PIVOT_WINDOW` para que los swings del bot = los del ojo de Lucas.

### Estética / lectura (16-jul 03:07)
- **Salida rediseñada con "belleza":** colores ANSI (verde/amarillo/azul por
  estado, rojo/verde por dirección), barra visual de puntaje `██████░░░░`,
  fichitas en árbol (├ └) con precios + horas de O/A/B/C + niveles. Renderiza OK
  en la terminal de Windows de Lucas. Toggle `USE_COLOR` por si acaso.

### Comparación de coordenadas (AERO, 16-jul ~03:15)
- Lucas marcó un ABC short en AERO y comparó con el bot.
- **A: idéntica** (0.5279 = 0.5279, es una mecha). El bot marca como Lucas (por mechas).
- **B: bot 0.5013 vs Lucas ~0.5035** (dif 0,4%). La vela de B tiene mecha larga a
  0.5013; el bot toma la punta exacta, Lucas leyó ~0.5035. NO es bug: el bot es
  más preciso. Verificado que el feed API = el gráfico de Lucas.
- **Agregado `PRICE_MODE`** ("mecha" default / "cuerpo") en escáner y validador,
  para que Lucas elija cómo marcar los pivotes. Default "mecha" no cambia nada.

### ⏳ Próximos pasos
1. Afinar el corte de score (MIN_SCORE) con el ojo de Lucas.
2. Calibrar PIVOT_WINDOW comparando VARIOS ABC marcados por Lucas vs el validador
   (misma TF) → que el bot elija los mismos swings que su ojo.
3. Con unos días de `signals_log.csv`, medir winrate real por bucket de score.
2. Capa de entrada fina con micro-ABC en 5m (antídoto contra SL en cadena).
3. **Cuando vuelva el entorno de cómputo:** backtest que le ponga probabilidad
   REAL a cada score (winrate por bucket) + Monte Carlo del riesgo del reto.
4. Cablear el slippage en el riesgo efectivo.

---

## Entrada fina con micro-ABC (aclaración de Lucas, 16-jul)

- El **ABC principal** es el setup real (el que el bot detecta). Foco ahí.
- Cuando la onda C rompe A **con fuerza**, esa C se vuelve la **A de un micro-ABC**:
  el micro-B hace retest del nivel de la A principal, y el **micro-C da la entrada
  más precisa**. Sirve para entrar fino y **evitar comerse el SL varias veces**
  (ataca directo su fuga #1: re-entradas).
- Vale para SHORT y LONG por igual (LONG = espejo: A baja, B corrige subiendo,
  C rompe A hacia abajo).
- **Próxima mejora grande del bot:** capa de entrada fina que, cuando detecta el
  ABC principal en 15m, escanee 5m dentro de la onda C para marcar el micro-C
  (el gatillo exacto). "Complemento a la perfección" que busca Lucas.

---

## Backtest — conclusiones validadas (17-jul)

`backtest.py` sobre 44 monedas, ~10 meses (1h) / ~73 días (15m), con fees +
slippage y validación out-of-sample (2 mitades). Hallazgos:

- **Winrate ~38% (15m), realista** (coincide con el historial real de Lucas).
- **La estrategia cruda es apenas break-even (+0.08R).** Edge fino, no una máquina.
- **El score viejo (amplitud lineal / B / cruce / divergencia sí-no) NO predecía
  nada** → descartado y reemplazado.
- **Factores que SÍ funcionan (validados):**
  - **Contexto escalonado** (A viene de máximos/mínimos crecientes): +0.29R vs
    -0.06R sin él. Positivo en las dos mitades → hecho REQUISITO en el escáner.
  - **Amplitud media (5-8%)**: +0.35R. La grande (8%+) es trampa (-0.41R).
  - **Divergencia por MAGNITUD**: fuerte (>5) = +1.31R; leve (0-5) = trampa
    (-0.39R); nula = neutral. → el nuevo score premia la magnitud, no el sí/no.
- **RSI: rápido (14), NO 125.** El 125 es tan suave que casi no produce
  divergencias (en 1h: CERO divergencias fuertes). Refuta el uso mecánico del 125
  del curso — lo que le funcionaba a Lucas con 125 era su ojo, no el indicador.
- **Temporalidad: 15m >> 1h.** 15m/RSI14 = +0.09R; 1h pierde con cualquier RSI
  (14, 21, 125 → ~-0.10R). CAUSA probable: el stop fijo 0.60% es muy chico para
  1h (barre casi siempre, winrate 27%). NO es que 1h sea malo — es el stop.

- **LA SALIDA es la palanca clave (el hallazgo grande):**
  - Tomar profit temprano (0,382 de A) cortaba las ganadoras → regime-dependent.
  - **Dejar correr (TP 6R fijo) = primer edge ROBUSTO:** +0,16R, positivo en las
    DOS mitades out-of-sample. El edge viene de capturar los movimientos grandes.
  - **Trailing 3R/2R** (elegido): +0,10R, gana 37%, y ASEGURA ganancia tras +3R.
    Un poco menos de edge que el 6R pero mucho más ejecutable (ataca la fuga real
    de Lucas: devolver ganadoras). Ya aplicado en el display del escáner.
  - Stops/BE tempranos (1R/1R, 2R/2R) = negativos: proteger antes de tiempo mata
    el edge (te sacan en los retrocesos normales antes del movimiento grande).

**Config validada del bot (ya aplicada en `escaner_abc_rsi.py`):**
15m · RSI 14 · **escalones REQUERIDO** · score = amplitud media + magnitud de
divergencia · stop inicial 0,60% · **salida = trailing 3R/2R** (dejar correr,
proteger tras +3R).

**Mejoras futuras sugeridas (pendientes):**
1. **Stop por ATR** (adaptado a la volatilidad) en vez de 0.60% fijo → probablemente
   destraba el 1h y mejora el 15m. (La sugerencia #1 de Claude.)
2. **Salida con toma parcial + trailing** (ya en el playbook) → testear si mejora la
   expectancy y ataca la fuga real de Lucas (no cerrar a tiempo).
3. **Monte Carlo** del riesgo con winrate/RR reales (pendiente).
4. Seguir el **forward-test** con `signals_log.csv`.
5. **Filtro de volatilidad** por moneda ("poco volátil" = cuerpos, no mechazos) → testear.

---

## Mejoras del escáner por uso en vivo (16-jul noche)

- **Categoría 🔎 RECIENTES:** además de armados/por-armarse, muestra los ABC de
  calidad de las últimas 48h (rankeados) para ir a mirar al gráfico. Convierte el
  escáner en un buscador útil (antes solo mostraba el instante exacto de entrada).
- **Modo un-escaneo-y-corta:** ya no loopea infinito; hace un escaneo y termina.
- **Diagnóstico:** muestra cuántas monedas tienen tendencia clara (para saber si
  el 0-setups es por laterales o por filtros estrictos).
- **Watchlist ampliada a 42 monedas** (cobertura amplia).
- **🔴 Filtro de sobre-extensión / C roto (lo descubrió Lucas usándolo):** si el
  precio rompió el extremo de C en ALGÚN momento desde que se formó (aunque después
  rebote), la estructura del ABC se quebró → se descarta. Ej. real: ZEC long 10/10
  cayó bajo C, luego rebotó al nivel de A y el bot lo re-mostraba; ahora lo descarta
  porque C ya fue violado. Coincide con "sobre-extensión = trampa" del backtest y
  con el principio de Lucas (si C se rompe, hay que re-mapear a un ABC mayor).

---

## Monte Carlo — resultado (17-jul)

Simulación 5000× del 20→1000 con la distribución real (15m + trailing 3R/2R,
expectancy +0,097R):

| riesgo | llega a 1000 | se funde |
|---|---|---|
| 3% | 18,2% | 47,5% (el mejor) |
| 10% | 5,9% | 94,1% (el actual de Lucas) |
| 20% | 2,6% | 97,4% |

- **Conclusión honesta:** con el edge actual, el 20→1000 es un tiro de baja
  probabilidad. Bajar el riesgo mejora mucho la supervivencia (94%→47% de bust).
- **Decisión de Lucas (informada):** MANTIENE el 10% — "son solo $20, no me importa
  fundirme, quiero el objetivo". Apuesta consciente. Respetada.
- **El motor real del desafío es el EDGE, no el riesgo.** Mejorar setups +
  ejecución + forward-test es el camino para subir las probabilidades.
- **Propósito del bot (aclarado):** buscador de los mejores setups → Lucas decide
  y ejecuta con su ojo → se entrena y mejora el bot con el uso.

---

## Decisiones de riesgo (15-jul, según Lucas)

- **Mantiene stop 0,60% y apalancamiento 16x** por ahora (su elección, respetada).
- **Slippage de ejecución:** el broker lo toma ~0,15-0,25% peor que el nivel de A,
  tanto short como long. A modelar en el riesgo efectivo.
- **Foco declarado:** más que llegar de 20 a 1000, quiere **entrenar el ojo** y
  perfeccionar la ejecución y la SALIDA de profit (su mayor fuga: no cerrar por
  querer >70% y terminar devolviendo ganancias). El bot complementa eso.

---

## 6. Decisiones clave tomadas

- **Bot de señales, NO de ejecución.** Nunca toca órdenes ni plata. (Seguridad + decisión de Lucas.)
- **Corre local (en la PC de Lucas), no en la nube.** Más confiable, independiente
  del entorno de Claude, y Lucas tiene control total.
- **Proyecto guardado en disco S** (`S:\bot-trading\`) para no llenar el C.
- **Python** como lenguaje (Lucas viene de Java POO, quiere aprender Python).
- **Validar antes de confiar:** no se usa con plata hasta que reproduzca el ojo de Lucas.

---

## 7. Hallazgos del análisis (resumen)

Sobre 70 trades reales (23-jun a 14-jul 2026):
- Edge positivo pero frágil: winrate 33%, ratio ganancia/pérdida 2,33, neto ≈ +$17,5.
- 🔴 **Longs pierden (−$20), shorts ganan (+$37).** Los longs eran contra-tendencia.
- 🔴 **64% de los trades terminan en stop loss.** Stop de 0,60% demasiado ajustado.
- 🔴 **Re-entradas por ansiedad costaron ~$62** (MYX: 6 seguidas en un día = −$24).
- 🟡 El 58% de las ganancias vienen de solo 5 trades (alta dependencia de outliers).

**Conclusión:** el 80% de la mejora está en disciplina y gestión, no en la estrategia.

---

## 8. Parámetros a calibrar (aún sin fijar)

`PIVOT_WINDOW` (ventana del pivote) · `B_MIN_RETRACE` (umbral de "belleza" de B) ·
`RETEST_TOL` (cercanía al nivel de entrada) · `EMA_TREND` (50 vs 200) ·
modo de stop (fijo 0,60% vs estructural) · RSI (125 vs 14/21) · % de riesgo por trade.

---

## 9. Problemas conocidos / bloqueos

- **Entorno de cómputo de Claude caído** (error de arranque en esta sesión).
  Impide testear código y correr backtest/Monte Carlo del lado de Claude.
  El escáner NO depende de esto (corre en la PC de Lucas).
- **Escáner v1 sin testear** — puede tener bugs; se resuelven al correrlo.
- **Python quedó instalado en disco C** (~pocos cientos de MB). Si el C sigue
  crítico, se puede reinstalar en S más adelante (operación aparte).

---

## 10. Glosario rápido (para ir aprendiendo)

- **Pivote / swing:** un pico (high) o valle (low) del gráfico. Los puntos A, B, C.
- **RSI:** indicador de fuerza; sirve para ver divergencias.
- **EMA:** promedio móvil que da el sesgo de tendencia.
- **Divergencia:** el precio hace nuevo extremo pero el indicador no lo acompaña.
- **Backtest:** probar la estrategia sobre datos históricos.
- **Monte Carlo:** simular miles de escenarios para medir probabilidades de riesgo.
- **pip:** instalador de librerías de Python.

---

## Criterio de tendencia multi-timeframe (15m + 1h) — implementado

**Problema que resolvió:** el trend viejo miraba solo la 1h y marcaba "alcista débil"
con que el precio estuviera arriba de la EMA200, aunque en 15m estuviera cayendo fuerte.
De ahí salían los **longs dudosos contra-tendencia** que Lucas señaló.

**Cómo funciona ahora (`_tendencia_multi` en `escaner_abc_rsi.py`):**
- Se mide la dirección + fuerza (0-2) en **15m Y en 1h** por separado (`_dir_tf`), con
  precio vs EMA50/EMA200 y pendiente de la EMA200.
- **15m es el corto plazo que manda; 1h confirma.**
- **Regla de oro:** solo se opera A FAVOR de la tendencia.
  - Si 15m y 1h se **contradicen** (una long, otra short) → **None: no se opera** esa
    moneda (contra-tendencia = baja probabilidad de acompañar el movimiento).
  - Si ambas son laterales/sin datos → fuera.
  - Si coinciden → esa es la dirección; `fuerza` = suma (2 a 4).
  - Si una marca y la otra es lateral → se toma la que marca, `fuerza` = 1-2 (más flojo).
- **Impacto en el score** (`abc_completos`): `fuerza≥4` (15m+1h fuertes) **+1.0**;
  `fuerza==3` **+0.5**; `fuerza≤1` (floja / un solo TF) **−0.5**. Así los setups que
  acompañan un movimiento fuerte y alineado suben a "⭐ Recomendada", y los flojos bajan.
- El detalle de cada setup ahora muestra la **tendencia 15m / 1h** por separado.

**Pendiente de validar:** los multiplicadores exactos del score (+1.0 / +0.5 / −0.5) hay
que **backtestearlos** cuando vuelva el entorno para confirmar que el ajuste mejora la
expectancy y no solo reordena. La lógica de gating (no operar contra-tendencia) es
estructural y ya aplica. → Parte de la **tarea #8**.

**Decisión (18-jul): setups SOLO en 15m.** A Lucas le gustó el criterio y vio que varios
ABC con divergencia en 15m se terminan cumpliendo. Para simplificar el ruido y ganar
dinamismo (más setups posibles), el bot ahora **busca ABC únicamente en 15m** (`TIMEFRAMES
= ["15m"]`). La **tendencia se sigue midiendo en 15m + 1h** (sin cambios) — solo cambió el
timeframe donde se detectan las estructuras. Se dejaron de mostrar los ABC de 1h.

---

## Reorganización de la web + base de datos de resultados (18-jul)

**Secciones reorganizadas (pedido de Lucas):** el frente ahora prioriza lo que se puede
**entrar**. Orden de pestañas: ⭐ Recomendadas → 🎯 Armados → ⏳ Por armarse → 🌱 Formándose
(los enterables, la pestaña activa por defecto cae acá) → ✅ Formados (los que ya se
cumplieron, para estudiar) → 📊 Conclusiones. "Recientes" se renombró **"Formados"** y se
mandó al final: la idea es estar atento a los que se va a poder entrar, no a los ya jugados.

**Base de datos / Conclusiones (aprendizaje):** el bot registra cada ABC formado en
`signals_log.csv` (ahora también los formados/recientes, y **loguea desde la web** además
de la consola). La pestaña **📊 Conclusiones** (`_conclusiones` en `servidor.py`, endpoint
`/conclusiones` on-demand) lee el log, deduplica, calcula el **resultado real** de cada
setup con `forward_test.simular_fwd` (trailing 3R/2R + costos) y lo **agrega por cripto**:
trades, winrate, expectancy, total R, pendientes — ordenado por Total R. Así se ve qué
criptos vienen funcionando mejor y se sacan conclusiones (agregar/sacar monedas). Se vuelve
confiable a medida que se acumulan señales día a día. → **Tarea #10.**

**Filosofía (aclaración de Lucas):** el edge es fino y **el que decide entrar es él**. El
bot solo tiene que marcar los ABC con más probabilidad de **cumplirse**, y la base de datos
es cómo el sistema aprende con el tiempo cuáles criptos y qué tipo de setup rinden mejor.

---

## "Belleza" + divergencia obligatoria + reversas (18-jul, decisiones de Lucas)

Lucas revisó los setups sobre el gráfico de velas y pidió afinar el criterio. Elecciones:

1. **ABC pronunciado ("belleza"): `MIN_A_MOVE_PCT = 6.0`** (antes 3.0; se probó 8.0 pero
   encontraba casi nada, se bajó a 6.0 como punto medio belleza/cantidad). Los ABC diminutos
   (como el LDO long) le molestaban. Quiere ondas A grandes/bellas.
   - ⚠️ **Tensión con el backtest:** el backtest había marcado A grande (8%+) como
     sobre-extendida (−0.41R) y A media (5-8%) como sweet spot (+0.35R). Lucas eligió
     belleza igual, avisado. Por eso se **recalibró `_calidad`**: la amplitud ya no
     penaliza por grande (8-12% = 1.0, 12-20% = 0.8, >20% = 0.5) y la **divergencia pesa
     más (0.6)** que la amplitud (0.4). **A revalidar con backtest.**

2. **Divergencia OBLIGATORIA** (`MIN_DIV_MAG = 0.0`, requiere div_mag > 0). Antes era solo
   un bonus del score; por eso salían longs sin divergencia (el LDO tenía div_mag −9). Ahora
   `abc_completos` descarta todo ABC sin divergencia real. Su estrategia es ABC + divergencia.

3. **RSI 14** (se mantiene; Lucas lo eligió aunque él mire RSI 125). Nota: con ABC ahora
   grandes, la divergencia en RSI 14 entre A y C es más marcada. Puede sumar RSI 14 a su
   gráfico para ver lo que ve el bot.

4. **Reversas (contra-tendencia) selectivas.** Por defecto se opera A FAVOR de la tendencia
   (15m+1h). PERO si en un ABC grande el 15m gira contra la 1h y hay **divergencia FUERTE**
   (`REV_MIN_DIV = 5.0`), se toma como **REVERSA** (aprovechar el cambio de tendencia de
   corto plazo). En `_tendencia_multi`, el conflicto 15m/1h ya no descarta: devuelve
   `modo="reversa"` con bias del 15m; `_scan_coin` solo acepta esas si `div_mag > 5` y las
   marca `reversa=True` (badge 🔄 REVERSA morado en la web).

**Pendiente:** revalidar con backtest el floor de 8%, los pesos de `_calidad` y el umbral de
reversa cuando vuelva el sandbox. Ojo: con estos filtros más estrictos van a salir **menos
setups** (pocos pero bellos, como pidió Lucas) — si son muy pocos, bajar `MIN_A_MOVE_PCT`.

---

## Sección Control personal + navegación (18-jul)

Nueva vista **Control** en `servidor.py` (menú lateral → `/control`), con navegación real
entre Setups y Control (`_menu`, `_shell`, `_nav` con href). Es el diario/control de Lucas,
separado de las Conclusiones del bot (que siguen siendo mecánicas):
- **Balance inicial + objetivo** editables (form → POST `/balance`).
- **KPIs**: balance actual, P&L total, ROI, winrate.
- **Barra de progreso** al objetivo y **curva de equity** (SVG).
- **Cargar trades manuales** (form → POST `/trade`): fecha, cripto, dirección, resultado
  USDT, R opcional, nota. Tabla con borrar (POST `/trade_del`).
- Persistencia en **`diario.json`** (`_cargar_diario`/`_guardar_diario`). `do_POST` en el
  Handler + redirect 303.

También: en el detalle, `_desarrollo` ahora muestra **"Oportunidad del movimiento"** (MFE
desde A) para no subvalorar las bellezas que la entrada mecánica cierra en pérdida — la
entrada la pone Lucas. El análisis mecánico del SL se mantiene como está (pedido de Lucas).

**Pendiente:** pulido visual más profundo (Lucas lo quiere más profesional/simétrico) y
'matchear' los trades manuales con el gráfico de velas. → Tarea #7.

---

## ★ ESTUDIO DECISIVO (19-jul) — qué funciona y qué no. LEER ESTO PRIMERO.

**Muestra: 5.438 ABC · 104 días · 119 monedas.** Métrica: cuando el ABC se completa y el
precio vuelve al nivel de A, ¿se da la corrección? (NO se simulan stops ni PnL: la entrada
y la salida de Lucas son manuales.)

### El ABC funciona (probado contra grupo de control)

| | ≥1% | ≥2% | ≥3% | mov. mediano |
|---|---|---|---|---|
| **ABC detectados** (5.438) | 85% | **68%** | 52% | 3.1% |
| **Control: entradas al azar** (3.150) | 79% | **59%** | 44% | 2.6% |
| **Ventaja** | +6 | **+8.5 pts** | +8.3 | +0.5% |

Diferencia de ~3.6 desvíos estándar (p < 0.001). **Estable out-of-sample** (67% / 69%).
El ruido en contra es igual en ambos grupos (2.8% vs 2.5%): la estructura **no agrega
riesgo, agrega recorrido a favor**.

### La "belleza" de Lucas está VALIDADA (relación monótona perfecta)

| Amplitud de A | casos | ≥2% | ≥3% | mov. mediano |
|---|---|---|---|---|
| 2-3% | 2098 | 63% | 45% | 2.7% |
| 3-4% | 1355 | 67% | 50% | 3.0% |
| 4-6% | 1221 | 70% | 56% | 3.4% |
| 6-9% | 548 | 76% | 63% | 4.2% |
| 9-14% | 176 | 84% | 74% | 4.9% |
| 14%+ | 40 | **95%** | 88% | 10.4% |

### La sobre-extensión de C también predice (monótona)

<0.5%: 65% · 0.5-1.5%: 68% · 1.5-3%: 72% · **3%+: 82%** (mov. mediano 5.2%)

### Lo que NO sirve (se apagó)

| Filtro | CON | SIN | Veredicto |
|---|---|---|---|
| **Divergencia RSI** | 68% | 68% | ❌ cero poder predictivo → apagado |
| **Filtro de tendencia 15m+1h** | 67% (a favor) | 68% (en contra) | ❌ nulo → apagado |
| **Score viejo** | 68% (≥8) | 68% (5-8) | ❌ no ordenaba → reemplazado |
| **Escalones** | 69% | 66% | ✅ +3 pts, marginal → se queda |

⚠️ **Matiz sobre el RSI:** medimos divergencia entre DOS puntos (A vs C). Lucas la lee a lo
largo de los escalones. Puede que su lectura sí prediga y nuestra implementación no. Queda
como candidato a re-testear, pero **como estaba, no servía**.

### Config aplicada al escáner (19-jul)

- `MIN_A_MOVE_PCT = 5.0` · `MIN_SCORE = 6.5`
- `EXIGIR_DIVERGENCIA = False` · `USAR_FILTRO_TENDENCIA = False` (interruptores, por si se re-testea)
- **`_calidad` reescrita: el score ahora ES la probabilidad estimada ×10**, calibrada con
  la tabla de arriba (amplitud de A 65% del peso + sobre-extensión de C 35%).
- `_scan_coin` busca ABC en **las dos direcciones**; la tendencia queda solo informativa.
- La UI muestra **"X% prob."** en vez de score abstracto. Recomendadas = prob ≥ 75%.

### Lo que se descartó por el camino (para no repetirlo)

El backtest con stop mecánico de 0,60% daba **−0.262R** — pero medía una operativa que Lucas
no opera. **El 87% de los ABC hace más de 0,60% en contra antes de arrancar.** Un stop fijo
ahí muere en el ruido. Ensanchar el stop tampoco servía (plano en −0.24/−0.27R): el problema
era la métrica, no el parámetro.

---

## SETUPS ÉLITE (19-jul, validado con 18.187 casos)

Estudio ampliado a 170 monedas. Se probaron 4 hipótesis nuevas; **3 se cayeron**
(no repetir): grado de onda mayor (los chicos son mejores), divergencia RSI 125
sola (era amplitud disfrazada), contra-tendencia sola (idem).

**Lo que SÍ sobrevivió — la combinación A grande + contra-tendencia:**

| Grupo (grado 5) | casos | ≥2% | ≥3% | mov. mediano |
|---|---|---|---|---|
| onda A ≥6% + CONTRA tendencia | 431 | **86%** | 75% | 5.0% |
| onda A ≥6% + a favor de tendencia | 578 | 76% | 62% | 4.2% |

Out-of-sample: 1a mitad 85%, 2a mitad 86% → **idénticas, es real** (no casualidad).
Contra-tendencia sola NO sirve (era amplitud disfrazada); pero CUANDO la onda A ya
es grande, sumar contra-tendencia sube de 76% a 86%. +10 puntos limpios.

**Implementado:** el motor marca `s["elite"] = (amp_pct>=6 and contra-tendencia)`.
En la web tienen **pestaña propia "Élite"** (KPI corona dorada, primera de todas),
badge dorado "⭐ ÉLITE 86%" y borde dorado. NO se mezclan con Recomendadas (que
ahora las excluye). El score general NO cambió (solo estos se marcan aparte).
Son raros: ~2% del total.

---

## Rendimiento / rate-limit (21-jul)

Con las categorías crecidas, "Todas" llegó a 876 monedas y gatillaba el rate-limit
de BingX (te bloquea la IP un rato → todo vuelve vacío). Soluciones aplicadas:

- **Regulador de velocidad global** (`_regular_velocidad` en el motor): máx ~20
  pedidos/seg sin importar los hilos. Preventivo — no vuelve a bloquear la IP.
- **Reintentos con pausa** en `fetch_klines` (2 intentos) para transitorios.
- **"Todas" = top ~200 por volumen** (`simbolos_liquidos`, endpoint de tickers),
  no las 876. Más rápido Y mejor: las ilíquidas dan ABC con mechazos.
- **Caché de resultados** en `servidor.py` (`_SCAN_CACHE`, 180s): reabrir una
  categoría escaneada hace poco es instantáneo. El botón «Escanear» fuerza refresco
  (ruta `/scan?force=1`). Los links del menú lateral usan la caché.
- Errores `ConnectionAbortedError` (navegador cancela/refresca) silenciados en el Handler.

Recomendación de uso: Favoritos/categoría para el día a día; "Todas" para el barrido
general de vez en cuando.

---

## Seguimiento en vivo (22-jul)

Botón «Seguir en vivo» en el detalle de cada setup → página `/seguir` que fija el
setup (sym, tf, dir, A, C, stop, tC, prob en la URL) y hace **poll a `/vivo` cada 10s**
(fetch_klines con `usar_cache=False` para dato real). `_vivo` calcula en vivo: precio
actual, distancia a A, si ya tocó A, si C sigue válido (roto), y da un **veredicto**:
DESCARTAR (rompió C) / ZONA DE ENTRADA (en A, C válido) / YA SE ACTIVÓ / ESPERÁ EL RETEST.
Resuelve el «me hizo llegar tarde»: dejás la pestaña abierta y el bot avisa cuándo entrar.
Incluye **gráfico de velas en vivo** (`_svg_vivo`) con el ABC marcado (nivel A, C, stop) y
una línea azul con el precio actual que se mueve en cada refresco (10s de delay, sin websocket).

---

## Auditoría de diseño con Impeccable (02-ago)

Se auditó el frontend con **Impeccable** (`npx impeccable detect http://localhost:8000`),
un detector open-source de anti-patrones de diseño (59 reglas, corre sin IA, solo Node).
Se instaló Node.js en S: (con caché y paquetes globales redirigidos a S: para no llenar C:).

Resultado: **53 → 0 anti-patrones**, en pasadas medibles:
- **Contraste (WCAG AA 4.5:1):** se aclararon los grises apagados (`#848e9c`→`#9aa4b3`,
  `#5f6470`/`#6b7280`→`#a3abb8`) y el azul de texto (`#2b6cff`→`#5b91ff` en íconos, KPIs,
  probabilidad, links). Botón: `#2560e0` para que el blanco pase el umbral.
- **Tamaño mínimo:** todo el texto funcional subido a ≥11px, el body a ≥12px.
- **Topbar:** de vidrio esmerilado (backdrop-filter) a sólido — el blur arruinaba el contraste.
- **Tell de IA:** se sacó el violeta (`#a855f7`→azul) y se animó `transform` en vez de `width`.
- **Tipografía:** Inter (sobreusada) → **IBM Plex Sans** (técnica, con personalidad, gratis).

Aprendizaje: hasta las decisiones "premium" por defecto (Inter, badge de cuadrado
redondeado) se vuelven genéricas cuando todos las usan. Medir con una herramienta objetiva
saca a la luz lo que el ojo pasa por alto (sobre todo contraste y legibilidad).

---

## 11. Pendientes para retomar (17-jul noche → seguir mañana)

Lucas dejó dos frentes abiertos antes de ir a dormir. Estado del proyecto a esta
fecha: el servidor web (`servidor.py`) ya tiene menú de categorías (Populares, Meme,
AI, DeFi, Layer 1/2, GameFi, Innovación, Todas), escaneo en paralelo (~10x más
rápido), sección ⭐ Recomendadas, pestañas por subsección, y detalle clickeable
tanto de las tarjetas como de las de "Formándose".

### A) Rediseño del frontend — que sea didáctico, intuitivo y profesional
El frontend gusta pero se siente **básico** ("se nota creado con IA en un rato").
Objetivo: que sea **super didáctico, intuitivo, fácil de usar y profesional**.
Ideas a explorar:
- Leyenda / onboarding que explique cada concepto: qué es un ABC, qué significa
  cada estado (armado / por armarse / reciente / formándose), cómo leer el score
  y la magnitud de la divergencia.
- Tooltips explicativos sobre cada dato de las tarjetas.
- Mejor jerarquía visual, tipografía y espaciado; iconografía consistente.
- Un **gráfico de velas real** en el detalle (no solo la mini-línea O-A-B-C).
- Quizás una vista "Aprendé la estrategia" para reforzar el criterio de Lucas.
- Meta: que de un vistazo se entienda qué se está viendo y por qué.
- (Tarea #7 en la lista.)

### B) Criterio de tendencia propio del bot (15m primero, luego 1h)
Entrenar al bot para que **decida por sí mismo si conviene un short o un long**,
priorizando la **tendencia**. Observaciones de Lucas:
- Los **shorts a favor de la tendencia** le gustan: la probabilidad de acompañar
  el movimiento (seguir cayendo) es mayor → buenos.
- Ve **longs que nacen de correcciones mínimas contra una tendencia bajista** →
  dudosos, probablemente **descartar** (contra-tendencia = menor probabilidad).
- Principio rector: **mayor probabilidad de acompañar un gran movimiento cuando el
  setup va A FAVOR de la tendencia**.
Plan técnico a definir mañana:
- Medir la tendencia de **corto plazo en 15m PRIMERO** (pendiente EMA en 15m) y
  **confirmar con 1h**.
- Puntuar/filtrar los setups según alineación con esa tendencia; **penalizar
  fuerte los contra-tendencia** en el score (o descartarlos salvo señal muy fuerte).
- Definir reglas numéricas concretas (pendientes de EMA, alineación 15m+1h) y
  **validar con backtest** antes de fijarlas.
- (Tarea #8 en la lista.)
