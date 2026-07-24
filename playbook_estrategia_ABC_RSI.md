# 📕 Playbook — Estrategia ABC (Lucas)

> **Reescrito el 19-jul-2026** con las reglas VALIDADAS sobre 5.438 casos reales
> (104 días, 119 monedas). Todo lo que está acá pasó la prueba de datos.
> Lo que se cayó está en la sección 6, para no volver a intentarlo.

---

## 1. La estrategia en una línea

El mercado se mueve en **ABC escalonados**, generando nuevos máximos y mínimos.
Buscamos esas ondas y **estimamos la probabilidad de que se dé la corrección**.

- **Mercado:** BingX, futuros estándar (perpetuos USDT).
- **Temporalidad de los setups:** **15 minutos**.
- El bot busca ABC en **las dos direcciones** (long y short) en todas las monedas.

---

## 2. El setup (reglas geométricas — validadas)

Para un **SHORT** (para long, todo espejado):

1. **O** = mínimo previo · **A** = máximo · **B** = retroceso · **C** = máximo mayor.
2. **C tiene que superar el nivel de A** (si no lo cruza, no hay setup).
3. **C no puede ser más largo que A** (`C_MAX_VS_A = 1.00`).
4. **B no puede bajar al inicio de la onda A** (B > O).
5. **Contexto escalonado:** el máximo previo a A tiene que ser menor que A.
   → Validado: aporta +3 puntos (69% vs 66%). Se queda.
6. **Onda A ≥ 3,5%** de amplitud (configurable — ver tabla de probabilidad).

---

## 3. La entrada (manual, de Lucas)

> "Cuando la vela sobrepasa la línea horizontal de A, cuando hay **toque de nuevo**
> sobre la misma, ahí activo el short, esperando la caída."

- Se espera a que **C cruce el nivel de A**.
- Se entra en el **retest** de ese nivel, no antes.
- La **sobre-extensión de C** habilita buscar un **micro-ABC** de grado menor en la
  vuelta, para afinar la entrada (fractalidad).
- **Riesgo asumido: 0,60%** — pero es riesgo, no un stop mecánico que se deja quieto.
  Se maneja a ojo: se mueve a breakeven, se sale si el trade no da lo que se busca.

⚠️ **DATO CLAVE:** el **87% de los ABC válidos hace más de 0,60% en contra** antes de
arrancar. En los que sí dieron el movimiento, el ruido mediano fue **2,00%**, y el 75%
de los casos estuvo por debajo de **3,73%**. Un stop fijo apretado muere en el chop.
Por eso la entrada tiene que ser fina y el manejo manual.

---

## 4. Probabilidad por tipo de setup (lo que vale oro)

**Referencia: entrar en un momento al azar da 59%** de probabilidad de un movimiento ≥2%.
El ABC promedio da **68%**. Ventaja: +9 puntos (p < 0.001, estable out-of-sample).

### Por amplitud de la onda A (relación monótona)

| Onda A | prob. ≥2% | prob. ≥3% | mov. mediano | ruido esperado |
|---|---|---|---|---|
| 2-3% | 63% | 45% | 2.7% | 2.3% |
| 3-4% | 67% | 50% | 3.0% | 2.6% |
| 4-6% | 70% | 56% | 3.4% | 3.2% |
| 6-9% | **76%** | 63% | 4.2% | 3.9% |
| 9-14% | **84%** | 74% | 4.9% | 5.8% |
| 14%+ | **95%** | 88% | 10.4% | 8.2% |

### Por sobre-extensión de C (cuánto se pasa del nivel de A)

| C se pasa | prob. ≥2% | mov. mediano |
|---|---|---|
| <0.5% | 65% | 2.9% |
| 0.5-1.5% | 68% | 3.1% |
| 1.5-3% | 72% | 3.7% |
| 3%+ | **82%** | 5.2% |

### El score del bot

El score que muestra la app **es la probabilidad estimada ×10**, combinando amplitud
(65% del peso) + sobre-extensión (35%). Validado: **score ≥8 da 79% vs 66% del resto.**

> **A más amplitud y más sobre-extensión: más probable y más grande el movimiento —
> pero también más ruido en contra.** Esa es la "belleza" de Lucas, medida.

---

## 5. Gestión

- **Una entrada por setup.** Si el precio **rompe C**, la estructura murió.
- **Riesgo 0,60%** del capital (apalancamiento = riesgo% ÷ stop%).
- Salida manual: breakeven cuando corresponde, y salir si no da lo buscado.
- Regla de oro: **somos francotiradores con pocas balas.**

---

## 6. Lo que se CAYÓ (probado y descartado — no volver a intentarlo)

| Idea | Resultado | Veredicto |
|---|---|---|
| **Divergencia de RSI obligatoria** | 68% CON vs 68% SIN | ❌ cero poder predictivo |
| Magnitud de la divergencia (>8 / 3-8 / 0-3) | 68% / 68% / 68% | ❌ idéntico |
| **Filtro de tendencia 15m+1h** | 67% a favor vs 68% en contra | ❌ nulo |
| Tendencia medida en O (sin contaminar) | 67% a favor vs 70% en contra | ❌ nulo, levemente al revés |
| Score viejo (amplitud + divergencia) | 68% vs 68% | ❌ no ordenaba |
| Backtest con stop mecánico 0,60% | −0.262R | ❌ medía una operativa que Lucas no opera |
| Ensanchar el stop (1% a 3%) | plano en −0.24 / −0.27R | ❌ el problema era la métrica |
| RSI 125 (del curso) | sin divergencias usables | ❌ descartado |

**Pendiente de probar (única hipótesis viva):** la divergencia leída **a lo largo de los
escalones** (máximo previo → A → C), que es como la lee Lucas, en vez de solo entre A y C.
La implementación de dos puntos no sirvió; la suya podría ser otra cosa.

---

## 7. Cómo se valida cualquier cambio futuro

**Innegociable.** Correr `python validar_estrategia.py` y exigir:

1. Superar el grupo de control (entradas al azar = 59%).
2. Ser **consistente en las dos mitades** out-of-sample.
3. Tener **al menos 100 casos** en el grupo que se afirme que funciona.
4. Comparar **con vs sin** el filtro nuevo: si dan igual, el filtro sobra.

Si no cumple los 4 puntos, no entra al bot. Sin "pero se ve bien".
