# Análisis de tu historial real — BingX Futuros

**Muestra:** 70 operaciones cerradas · 23-jun a 14-jul 2026 (~3 semanas) · exportado de BingX.
**Nota:** cálculos hechos a mano (el entorno de cómputo estaba caído). Los totales pueden variar algún centavo, pero los patrones son sólidos y se verifican cruzados.

---

## Resumen ejecutivo

| Métrica | Valor |
|---|---|
| Operaciones | 70 |
| Ganadoras | 23 (**33%** winrate) |
| Perdedoras | 47 (67%) |
| Ganancia promedio | +6,18 USD |
| Pérdida promedio | −2,65 USD |
| **Ratio ganancia/pérdida** | **2,33 : 1** |
| Expectancy por trade | **+0,25 USD** |
| **PNL neto** | **≈ +17,5 USD** |

**Lectura:** tenés **edge positivo, pero apenas y frágil.** Ganás poco seguido (33%), pero cuando ganás, ganás 2,3× lo que arriesgás — y eso te mantiene en verde. El problema: ese verde depende de MUY pocas operaciones (ver Hallazgo 4). Los 4 hallazgos de abajo explican dónde se te va la plata y cómo casi cuadruplicar ese neto sin cambiar la estrategia — solo la disciplina.

---

## 🔴 Hallazgo 1 — Tus LONGS pierden plata; tus SHORTS la ganan

| Dirección | Trades | Winrate | PNL neto |
|---|---|---|---|
| **SHORT** | 43 | 40% | **+37,5 USD** |
| **LONG** | 27 | 22% | **−20,0 USD** |

Tus shorts son tu negocio. Tus longs te **restan 20 USD** — más de lo que ganaste en total. Casi todos tus longs perdedores fueron **contra la tendencia** (mercado bajista, vos comprando rebotes), justo lo que vos mismo dijiste que hacías.

**→ Conclusión:** si en este período solo hubieras operado shorts (a favor de tendencia) y salteado los longs, estarías en **+37,5 en vez de +17,5**. El filtro de tendencia EMA del playbook no es teoría — acá está la prueba de que te habría duplicado el resultado.

---

## 🔴 Hallazgo 2 — Te frena el Stop Loss en el 64% de las operaciones

| Tipo de cierre | Trades | Winrate |
|---|---|---|
| **Cierre manual** (vos) | 23 | **91%** ganadoras |
| **TP/SL automático** | 47 | **4%** ganadoras |

De las 47 operaciones que cerró el sistema solo, **45 fueron Stop Loss** (perdedoras). Es decir: **~64% de TODOS tus trades terminan saltando el stop.** Cuando manejás vos a mano, ganás 91% de las veces.

Esto confirma la hipótesis del playbook: tu **stop de 0,60% es demasiado ajustado** y las mechas te sacan antes de que la idea se desarrolle — sobre todo en las alts chicas que operás (deep, sent, myx, 2z), que son **muy volátiles**, lo contrario de tu criterio de "poco volátil".

**→ Conclusión:** el stop tiene que ir a la invalidación real (arriba de C), no a un 0,60% fijo. Y filtrar pares por volatilidad de verdad. Esto ataca directamente tu queja de "me sacan el SL".

---

## 🔴 Hallazgo 3 — Re-entradas en cadena: tu mayor sangría

Cuando un trade te salta el stop, **reintentás la misma idea en el mismo par una y otra vez.** Los clusters más caros:

| Par | Re-entradas seguidas | Resultado |
|---|---|---|
| **MYX long** (8-jul) | 6 seguidas, todas SL | **−23,7 USD** |
| **SENT short** (7-jul) | 3 seguidas, todas SL | **−16,6 USD** |
| **LAB long** (12-jul) | 4 seguidas, todas SL | **−9,7 USD** |
| **2Z short** (7-jul) | 2 seguidas, todas SL | **−8,2 USD** |
| celo, otras | varias | −3,7 USD |

Solo estos clusters suman **≈ −62 USD**. Tu neto total fue +17,5. **Es decir: sin las re-entradas por ansiedad, tu neto sería ~+80 USD** — más de 4× lo que hiciste.

El caso MYX del 8-jul es el retrato exacto de lo que confesaste: insististe 6 veces con un long que fallaba, perdiendo 24 USD en un día.

**→ Conclusión:** la regla **"una sola entrada por setup"** del playbook, sola, te habría cambiado la curva más que cualquier indicador. Si salta el stop, ese ABC murió.

---

## 🟡 Hallazgo 4 — Dependés de 5 operaciones (fragilidad)

Tus 5 mejores trades: DEEP +30,6 · RPL +16,6 · CYS +14,4 · PUMP +11,2 · WLD +9,2 = **+82 USD**, el **58% de TODAS tus ganancias** en solo 5 de 70 trades (7%).

Sacá esos 5 outliers y quedás **profundamente en rojo.** Esto es exactamente la "alta varianza" que veníamos hablando: tu resultado no viene de consistencia, viene de pegarle a pocos movimientos grandes. Bueno saberlo, porque un mes sin esos outliers puede fundirte aunque operes "bien".

**→ Conclusión:** la toma de ganancia parcial + trailing (playbook secc. 7) te ayuda a capturar más de esos movimientos grandes cuando aparecen, y a no devolverlos.

---

## Qué cambiar (en orden de impacto)

1. **Una entrada por setup — sin re-entradas.** (recupera ~$62). El bot puede bloquearlo.
2. **Solo operar a favor de la tendencia** (EMA). Cortar los longs contra-tendencia. (recupera ~$20 y sube winrate).
3. **Stop en la invalidación (arriba de C), no 0,60% fijo.** Recalcular apalancamiento con la fórmula riesgo/stop.
4. **Filtrar pares por volatilidad real** — evitar micro-alts con mechazos que cazan stops.
5. **Toma parcial + break-even + trailing** para no devolver los movimientos grandes.

Nada de esto cambia tu estrategia ABC + RSI. Son todas reglas de **disciplina y gestión** — y los números dicen que ahí está el 80% de tu mejora.

---

## Próximo paso sugerido

Cuando vuelva el entorno de cómputo: reproduzco estos números con precisión exacta, sumo comisiones/funding, y corro la **simulación Monte Carlo** con tu winrate (33%) y R:R (2,33) reales para decirte qué % de riesgo maximiza tu chance de llegar a 1000 sin fundirte. Con estos números ya te adelanto que el 10% a todo capital, con dependencia de 5 outliers, es peligrosamente alto.
