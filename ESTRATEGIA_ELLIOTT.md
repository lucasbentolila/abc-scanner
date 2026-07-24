# 📐 Especificación de la estrategia — Elliott + RSI

> Documento de diseño. **Primero se define, después se codifica, después se valida.**
> Nada entra al bot sin pasar por acá y sin superar la línea base del backtest.
> **Estado:** borrador para que Lucas corrija. Fecha: 19-jul-2026.

---

## 1. Por qué existe este documento

El backtest del 19-jul (358 trades, 104 días, 119 monedas) dio **expectancy −0.262R**,
negativo en las dos mitades del período. Los diagnósticos mostraron que:

- El filtro de tendencia 15m+1h **restaba** (−0.470R alineadas vs +0.292R un solo TF).
- La divergencia fuerte **no se sostuvo** (−0.189R con 86 trades).
- El score **no ordenaba** (score ≥8 también negativo).
- Agrandar el stop **no cambió nada** (plano en −0.24 / −0.27R).

Conclusión: el problema no está en los filtros ni en la gestión. Está en que
**el detector no detecta Elliott**. Hoy busca 4 pivotes consecutivos que cumplan
un patrón H-L-H-L con mínimos de amplitud y retroceso. Eso no valida ninguna de
las condiciones que hacen que una corrección ABC sea real.

---

## 2. Marco de Elliott (la teoría, bien planteada)

El mercado se mueve en **ciclos de 8 ondas**: 5 de impulso a favor de la tendencia
(1-2-3-4-5) y 3 correctivas en contra (A-B-C).

**Reglas duras del impulso (si se rompen, NO es un impulso):**
1. La onda 2 nunca retrocede más del 100% de la onda 1.
2. La onda 3 nunca es la más corta de las tres impulsivas (1, 3, 5).
3. La onda 4 no entra en el territorio de precio de la onda 1 (salvo en diagonales).

**Tipos de corrección ABC:**
- **Zigzag (5-3-5):** correción profunda y filosa. B suele retroceder menos del
  61.8% de A. C suele igualar A o extenderse a 1.618×A.
- **Plana (3-3-5):** lateral. B retrocede ~90% o más de A. C termina cerca de A.
- **Plana irregular / expandida:** **B supera el origen de A** y C excede a A.
- **Triángulo (3-3-3-3-3):** contracción, suele preceder al último tramo.

**Guías (no reglas):** alternancia (si una corrección es filosa, la siguiente
suele ser lateral), proporción entre ondas, canalización, y **fractalidad**: cada
onda se subdivide en ondas de grado menor (esto es el "ABC anidado" que ya usás).

**Fibonacci típico:** onda 2 ≈ 50-61.8% de 1 · onda 4 ≈ 38.2% de 3 ·
onda 3 ≈ 1.618× onda 1 · en zigzag, C ≈ A o 1.618×A.

---

## 3. Dónde vive TU setup dentro de ese marco

Reconstruido de todo lo que fuiste explicando. **Corregime lo que esté mal.**

Vos **no** operás la corrección: operás **la reanudación de la tendencia cuando la
corrección termina**.

1. Existe un **movimiento impulsivo** en una dirección D (ej. bajista).
2. Aparece una **corrección ABC en contra** de D (ej. un rebote hacia arriba).
3. Esa corrección hace **A** (primer extremo), **B** (retroceso), y **C** que
   **supera el nivel de A** — o sea, una plana irregular / expandida.
4. En C aparece **divergencia de RSI**: el precio hace un extremo mayor pero el
   RSI no lo acompaña → la corrección está agotada.
5. **Entrada:** cuando el precio vuelve al **nivel de A** en el retest, en la
   dirección D. Ahí entrás, porque la corrección murió y se reanuda el impulso.
6. **Invalidación:** si el precio rompe C, la estructura está muerta (una entrada
   por setup, sin revancha).
7. **Refinamiento:** usás un **ABC anidado de grado menor** dentro del retest para
   afinar la entrada y no comerte el stop. Esto es fractalidad pura de Elliott.

**Lo que el bot hace hoy y NO cubre de todo esto:**
- ❌ No verifica que exista un impulso de grado mayor antes de la corrección.
- ❌ No clasifica el tipo de corrección (zigzag / plana / irregular).
- ❌ No mide relaciones de Fibonacci entre A, B y C.
- ❌ No valida proporciones ni alternancia.
- ❌ No modela el ABC anidado de la entrada (entra en el primer toque de A).
- ✅ Sí verifica: patrón de pivotes, amplitud mínima, retroceso de B, cruce de C, divergencia.

---

## 4. Reglas duras propuestas (invariantes — si no se cumplen, se descarta)

Estas NO se calibran, son estructurales:

- **R1 — Impulso previo:** antes de la corrección tiene que haber un tramo
  impulsivo identificable en dirección D (mínimo: una secuencia de máximos y
  mínimos descendentes/ascendentes, idealmente 5 ondas).
- **R2 — La corrección va contra D.** Si va a favor, no es este setup.
- **R3 — C supera a A** (plana irregular). Es la condición que ya usás.
- **R4 — B no invalida la estructura:** B tiene que retroceder algo de A pero no
  destruir el patrón.
- **R5 — Divergencia en C** respecto de A: el RSI no acompaña el nuevo extremo.
- **R6 — Sin ruptura de C** desde que se formó (si rompió, muerto).

## 5. Parámetros (esto SÍ se calibra con backtest, no a ojo)

| Parámetro | Hoy | A validar |
|---|---|---|
| Amplitud mínima de A | 6% | barrer 2-12% |
| Retroceso mínimo de B | 38% de A | barrer 23-90% |
| Cuánto debe superar C a A | 0.20% | barrer |
| Magnitud mínima de divergencia | >0 | barrer |
| Período de RSI | 14 | 14 vs 21 vs más lento |
| Stop | 0.60% | ya barrido: plano |
| Salida | trailing 3R/2R | barrer |

**Nada de esto se elige por gusto. Se elige por expectancy, con muestra grande y
consistencia out-of-sample.**

---

## 5-bis. ACLARACIONES DE LUCAS (19-jul) — esto manda sobre todo lo anterior

**Simplifica Elliott a ABC.** No busca contar 5 ondas: "el mercado se maneja en ABC
escalonados, tanto long como short". El mercado va generando nuevos máximos y mínimos,
y la estrategia es **buscar esas ondas y estimar la probabilidad de corrección**.

**Las dos condiciones del setup (de su curso):**
1. **C no tiene que ser más largo que A.** → ya implementado (`C_MAX_VS_A = 1.00`).
2. **La onda B no debe bajar al inicio de la onda A.** → ya implementado (`B > O`).
3. Por eso tiene que darse de forma **escalonada**. → ya implementado (`contexto`).

✅ **La geometría del bot YA coincide con su método.** El problema no estaba ahí.

**EL RIESGO NO SE MIDE.** Textual: *"no quiero que el bot mida mi pérdida, porque la
entrada es muy manual, a ojo"*. Él entra cuando la onda C rompe la línea horizontal de A,
va midiendo en el momento, **mueve el SL a breakeven**, y sale si el trade no da lo que
busca. → **El backtest NO debe simular stops ni PnL.** Todo el estudio del 19-jul que dio
−0.262R estaba midiendo una operativa mecánica que Lucas no opera.

**LO QUE EL BOT DEBE MEDIR:** cuando se completa el ABC, **¿se da la corrección?**
Con qué probabilidad, de qué tamaño, y **cuánto ruido en contra hay que aguantar antes**.

**El hallazgo del gráfico del WET:** por encima de la línea de A el precio hace muchísimo
ruido (decenas de velas con mechones atravesando el nivel) **y recién después arranca el
movimiento**. Un stop fijo de 0,60% muere ahí. Eso explica el winrate del 31% del estudio
mecánico: no falla el ABC, falla el stop fijo dentro del chop.

---

## 5-ter. ENTRADA Y RSI, en palabras de Lucas (19-jul)

**La entrada exacta:**
> "Si es para short, cuando sobrepasa la línea horizontal de A, cuando hay toque de nuevo
> sobre la misma, ahí activo el short, esperando la caída. Para long lo mismo a la viceversa."

→ Entrada = **retest del nivel de A después de que C lo cruzó**.
✅ El backtest ya modela exactamente esto (entra en el primer retorno a A tras confirmar C).
El error nunca fue la entrada: era el **stop mecánico** encima.

**El rol del RSI (importante — corrige el código actual):**
> "Si es un short, lo que busco va generando escalones bien formados con máximos más altos,
> pero la divergencia, si va cayendo, quiere decir que la fuerza compradora se está agotando;
> eso me da indicio para un ABC short. Lo mismo para long."

→ La divergencia se lee **a lo largo de toda la secuencia escalonada** (máximo previo → A → C):
tres máximos ascendentes con RSI descendente.

❌ **El código hoy compara el RSI solo entre A y C (dos puntos).** No mide la pendiente del
RSI a lo largo de los escalones. → **Candidato #1 de mejora**, a probar contra la línea base.

---

## 5-quater. ABC DE GRADO MAYOR — la fractalidad (19-jul, idea de Lucas)

Ejemplo que la disparó: MERL-USDT. El bot marcó O-A-B-C, el precio tocó A y cayó
(el trade se dio). Lucas señala que **ahí no termina la historia**:

> "Tomaría el primer ABC como una sola onda A, la B sería el profit que hubiese
> tomado, y la onda C sería que vaya a la línea horizontal de C."

Es decir, se arma un ABC de **grado superior**:

| Grado menor (lo que el bot ve hoy) | Grado mayor (lo que falta) |
|---|---|
| O → A → B → C (la subida completa) | **A'** = todo ese ABC junto |
| La caída después de C | **B'** = el movimiento que dio el profit |
| El retroceso siguiente | **C'** = vuelve a la línea horizontal del C viejo |

Entrada del grado mayor: en el retest del nivel de **A'** (que es el máximo del C
viejo), con la misma lógica de siempre.

**Esto es exactamente "el mercado se maneja en ABC escalonados"**: cada ABC
completo es una onda de un ABC más grande, y así hacia arriba.

**Estado:** NO implementado. El detector solo mira 4 pivotes consecutivos de un
mismo grado. Para esto habría que:
  1. Detectar ABC completos (ya se hace).
  2. Tratar cada ABC completo como un único "pivote compuesto".
  3. Buscar el patrón O-A-B-C sobre esa secuencia de grado superior.

**Antes de codearlo: validarlo.** Correr `validar_estrategia.py` midiendo si los
ABC de grado mayor dan mejor probabilidad que los de grado menor (68% actual).
Si no superan eso, no entran. Igual que todo lo demás.

---

## 6. Preguntas abiertas para Lucas

1. **¿El impulso previo es requisito?** ¿Vos mirás que venga de un movimiento
   fuerte, o te alcanza con la estructura ABC sola?
2. **¿Qué tipo de corrección buscás?** Por tus ejemplos parece **plana irregular**
   (C supera A). ¿Operás también zigzags donde C NO supera A?
3. **¿La onda C tiene que tener alguna proporción con A?** (¿C ≈ A? ¿C más corta?)
4. **¿Dónde entrás exactamente?** ¿En el nivel de A justo, un poco antes, un poco
   después del quiebre? Dijiste "un poquito más abajo del 0.382" — ¿de qué tramo?
5. **¿Qué invalida el setup para vos, además de romper C?**

---

## 7. Protocolo de validación (innegociable)

**Línea base actual: −0.262R** (358 trades, 104 días, 119 monedas).

Cualquier versión nueva del detector tiene que:
1. Correrse en `validar_estrategia.py` con la misma muestra.
2. **Superar la línea base** y ser positiva.
3. Ser **consistente en las dos mitades** out-of-sample.
4. Tener **al menos 100 trades** en el grupo que se afirme que funciona.

Si no cumple los 4 puntos, no entra al bot. Sin excepciones, sin "pero se ve bien".
