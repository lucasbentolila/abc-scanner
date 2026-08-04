# Roadmap — ABC Scanner

> **A dónde vamos.** Este archivo responde una sola pregunta: qué falta hacer y en qué orden.
>
> - ¿Cuáles son las reglas? → `CLAUDE.md`
> - ¿Dónde estamos hoy? → `PROMPT_MIGRACION.txt`
> - ¿Qué pasó y por qué? → `BITACORA.md`
>
> **Regla de oro: si dos archivos responden la misma pregunta, uno sobra.**
> Actualizar este archivo cuando se completa una fase o cambia una prioridad.

**Última actualización:** 03-ago-2026

---

## Objetivos del proyecto

1. **Funcional** — que el escáner encuentre setups ABC de calidad y estime bien la
   probabilidad de que se dé la corrección. Lucas decide y ejecuta.
2. **Formativo** — aprender Python, herramientas de desarrollo y metodología de validación.
3. **Vitrina** — el repo es público y forma parte del CV de Lucas. Tiene que estar
   ordenado, documentado y bien presentado.

Los tres pesan. Un cambio que mejore el bot pero ensucie el repo no está terminado.

---

## Fase actual — Elevación del frontend con Claude Code + Impeccable

**Objetivo:** que la web se sienta dinámica y profesional (animaciones, jerarquía,
micro-interacciones) **sin perder el 0 de anti-patrones** y respetando `DESIGN.md`.

- [x] Instalar Claude Code (v2.1.220, en `S:\npm-global`)
- [x] `CLAUDE.md` con las instrucciones permanentes del proyecto
- [x] `BITACORA.md` y `ROADMAP.md` — estructura documental cerrada
- [ ] Instalar el plugin Impeccable en Claude Code y correr `/impeccable init`
- [ ] Trabajar el diseño con los comandos creativos (`craft`, `polish`, `animate`,
      `critique`, `typeset`)
- [ ] Verificar con `npx impeccable detect http://localhost:8000` → **meta: 0**
- [ ] Actualizar `DESIGN.md` si cambia algo estructural

**Techo conocido:** el front es HTML/CSS/JS escrito a mano dentro de Python. Para máxima
fluidez habría que reconstruirlo en un framework moderno. No se hace ahora; queda anotado.

---

## Fase 2 — Probar la hipótesis viva (divergencia sobre escalones)

**Siguiente prioridad, pero NO se arranca hasta terminar el frontend.** Decisión de Lucas
(03-ago): quiere verlo en profundidad y con detalle, no de paso.

**Qué es:** hoy la divergencia de RSI se mide entre **dos puntos** (A vs C), y así medida no
predice nada (68% con vs 68% sin). Pero Lucas no la lee así: la lee **a lo largo de los
escalones** — máximo previo → A → C. Es otra cosa, y podría sí tener poder predictivo.

### Paso 0 (el más importante): definir qué lee Lucas, antes de programar nada

El intento anterior falló porque se implementó una versión de dos puntos que **no era la
lectura de Lucas**. Repetir eso es perder el tiempo de nuevo. Antes de tocar código:

- Que Lucas explique, con ejemplos sobre el gráfico, qué mira exactamente: cuántos escalones,
  qué compara con qué, qué cuenta como divergencia y qué no.
- Traducirlo a una regla numérica concreta y verificable.
- Confirmar con él que la regla escrita es lo que él hace, con casos reales.

Recién con eso cerrado se pasa a implementar. **Sin ese paso, no se escribe código.**

### Después

1. Implementar la lectura sobre escalones en el motor, detrás de un interruptor
   (como `EXIGIR_DIVERGENCIA`, apagable).
2. Correr `validar_estrategia.py`.
3. Exigir **las 4 condiciones** del protocolo (ver `CLAUDE.md`): superar el control (59%),
   consistencia out-of-sample, ≥100 casos, y comparación CON vs SIN.
4. Si no cumple las 4 → **no entra**, y se anota en `BITACORA.md` como hipótesis caída.

**Resultado posible y aceptable:** que no funcione. Si pasa, se documenta y se cierra el
tema — es información, no fracaso. La lista de "lo que ya falló" en `CLAUDE.md` vale tanto
como la de lo que funciona.

**Otros ajustes finos de la estrategia** que Lucas quiera revisar van acá también, en la
misma sesión dedicada. Cada uno pasa por el mismo protocolo de 4 condiciones.

---

## Fase 3 — Validar con la operativa real de Lucas

Hasta hoy todo está validado contra datos históricos. Falta contrastarlo con lo que Lucas
efectivamente hace.

- [ ] Usar el bot en vivo y cargar los trades reales en la sección **Control**
- [ ] Con suficientes casos, comparar el resultado real contra la probabilidad estimada
- [ ] Ver si el score está bien calibrado (¿los de 80% dan 80%?) o si hay sesgo

**Por qué importa:** el error que costó días en este proyecto fue medir una operativa que
Lucas no opera. Esta fase cierra ese círculo con datos suyos.

**Requisito:** tiempo de uso. No se puede apurar.

---

## Fase 4 — El repo como carta de presentación

El objetivo de CV. Se puede hacer en paralelo a las otras fases.

- [ ] **`README.md`** — es lo primero que ve un reclutador. Debería tener: qué problema
      resuelve, capturas de la web, la metodología de validación (grupo de control,
      out-of-sample), los resultados con números, y el stack.
- [ ] Explicar el **rigor metodológico** como diferencial: protocolo de 4 condiciones,
      hipótesis descartadas con datos, cero sobreajuste. Eso es lo que distingue el
      proyecto de un bot de trading genérico.
- [ ] Revisar que no queden archivos obsoletos confundiendo a quien lo lea
      (`backtest.py`, `backtest_trail.py`, `monte_carlo.py`, `forward_test.py`)
- [ ] Licencia y descripción del repo al día

---

## Backlog — sin fecha

Cosas decididas pero no priorizadas. No se trabajan hasta que se muevan a una fase.

- **Migrar a un VPS** para que corra 24/7 sin la PC de Lucas prendida.
- **Precios en vivo** en la web (hoy el seguimiento hace poll cada 10s, sin websocket).
- **Reconstruir el front en un framework moderno** (React) si el techo del HTML a mano
  empieza a molestar.
- **Limpiar los archivos obsoletos** del proyecto. Se importan entre ellos, así que hay
  que sacarlos juntos o no sacarlos.

---

## Descartado — no volver a proponer

Estas ideas ya se probaron y fallaron con datos. El detalle está en `CLAUDE.md`.
Se listan acá para que nadie las vuelva a sugerir como "mejora":

divergencia de RSI obligatoria · magnitud de la divergencia · filtro de tendencia 15m+1h ·
tendencia medida en O · el score viejo · backtest con stop mecánico · ensanchar el stop ·
RSI 125 · grado de onda mayor · contra-tendencia sola
