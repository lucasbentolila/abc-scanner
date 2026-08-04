# ABC Scanner — instrucciones permanentes

Escáner de setups ABC para futuros de BingX. **Solo detecta y estima probabilidad; nunca
ejecuta órdenes ni mide pérdidas.** Las entradas las decide Lucas.

## Cómo trabajar con Lucas

- Respondé **en español rioplatense**. Conciso y directo, sin vueltas ni relleno.
- Es esquemático: le sirve ir **paso por paso**, un tema a la vez.
- **Honestidad por encima de confirmación.** Si los datos contradicen su intuición,
  decíselo con los números en la mano. Ya cambió de opinión varias veces al ver evidencia,
  y una vez él tuvo razón y la IA se equivocó.
- **Si algo no se puede saber, decilo.** No inventes datos ni resultados.
- No es programador de oficio (viene de Java, aprendiendo Python). Explicá el *por qué*
  de los cambios técnicos, breve.
- Antes de un trabajo largo, proponé el plan y esperá que lo apruebe.

## Jerarquía de la documentación (importante)

Estos archivos se contradicen entre sí porque son de fechas distintas. **Orden de autoridad:**

1. **`CLAUDE.md`** (este archivo) — manda sobre todo.
2. **`PROMPT_MIGRACION.txt`** — estado actual del proyecto y decisiones vigentes.
3. **El código en `escaner_abc_rsi.py`** — los parámetros reales son los del código,
   no los que digan los `.md`. Ante duda, leé el código.
4. **`ROADMAP.md`** — el futuro: fases, prioridades y backlog.
5. **`DESIGN.md`** — sistema de diseño. Vigente.
6. **`BITACORA.md`** — historial cronológico de cambios.
7. **`GUIA_PROYECTO.md`** — ⚠️ **registro histórico, parcialmente derogado.** Útil para
   entender por qué se llegó acá, NO para sacar reglas vigentes. Sus secciones anteriores
   al 19-jul-2026 están superadas (divergencia obligatoria, RSI 125, filtro de tendencia,
   stop mecánico: todo eso se apagó).
8. `playbook_estrategia_ABC_RSI.md`, `ESTRATEGIA_ELLIOTT.md`,
   `analisis_historial_BingX.md` — contexto histórico.

**Cada archivo responde UNA pregunta. Si dos responden la misma, uno sobra:**
`CLAUDE.md` = las reglas · `ROADMAP.md` = el futuro · `PROMPT_MIGRACION.txt` = el presente ·
`BITACORA.md` = el pasado. No dupliques contenido entre ellos.

## La estrategia (validada, 5.438 casos / 104 días / 119 monedas)

Setup SHORT (LONG es espejado). O = mínimo previo · A = máximo · B = retroceso · C = máximo mayor:

1. C tiene que superar el nivel de A.
2. C no puede ser más largo que A.
3. B no puede bajar al inicio de la onda A (B > O).
4. Contexto escalonado: el máximo previo a A tiene que ser menor que A.
5. Onda A ≥ `MIN_A_MOVE_PCT` de amplitud.

**Entrada (manual, de Lucas):** en el **retest del nivel de A**, después de que C lo cruzó.
Usa un micro-ABC de grado menor para afinar. Riesgo asumido 0,60%, pero **no es un stop
mecánico**: mueve a breakeven y sale a ojo.

**Timeframe: 15m** para los setups.

**Las dos únicas variables predictivas** (ambas monótonas, el score las combina):

- Amplitud de A: 2-3%→63% · 3-4%→67% · 4-6%→70% · 6-9%→76% · 9-14%→84% · 14%+→95%
- Sobre-extensión de C: <0.5%→65% · 0.5-1.5%→68% · 1.5-3%→72% · 3%+→82%

**El score ES la probabilidad estimada ×10** (amplitud 65% + sobre-extensión 35%).

**Setups élite** (18.187 casos, out-of-sample 85%/86%): onda A ≥6% **+ contra** la tendencia
de fondo = 86%. Marcados con `s["elite"]`, pestaña propia en la web. Contra-tendencia sola
NO sirve; solo la combinación.

## Protocolo de validación (innegociable)

**Ningún cambio en la lógica de detección entra al bot sin correr `validar_estrategia.py`
y cumplir las 4 condiciones:**

1. Superar el grupo de control (entradas al azar = 59%).
2. Ser consistente en las dos mitades out-of-sample.
3. Al menos 100 casos en el grupo que se afirme que funciona.
4. Comparar CON vs SIN el filtro. Si dan igual, el filtro sobra.

Si no cumple las 4, no entra. Sin "pero se ve bien". **Nunca tunear parámetros con muestras
chicas** — Lucas detesta el sobreajuste.

`validar_estrategia.py` es el único validador válido: importa la lógica real del motor, no
mira el futuro, y trae grupo de control.

## Lo que ya se probó y falló — NO repetir

| Hipótesis | Resultado |
|---|---|
| Divergencia de RSI obligatoria | 68% con vs 68% sin. Cero predicción. |
| Magnitud de la divergencia | 68% en todos los buckets. |
| Filtro de tendencia 15m+1h | 67% a favor vs 68% en contra. Nulo. |
| Tendencia medida en O | 67% vs 70%. Nulo, levemente al revés. |
| Score viejo (amplitud+divergencia) | No ordenaba. |
| Backtest con stop mecánico 0,60% | −0.262R, pero **medía mal**: Lucas no opera así. |
| Ensanchar el stop (1% a 3%) | Plano en −0.24/−0.27R. No era el stop. |
| RSI 125 (el de su curso) | Sin divergencias usables. |
| Grado de onda mayor | Los de grado chico son mejores. |
| Contra-tendencia sola | Era amplitud disfrazada. |

**El error metodológico que costó días:** se backtesteó con entrada mecánica + stop fijo +
trailing, y daba negativo siempre. El problema no era la estrategia: era que **Lucas no opera
así**. Al cambiar la métrica a "¿se da la corrección?" (sin stops), apareció el edge real.
**Lección: medir lo que el usuario realmente hace.**

**No simular stops ni PnL.** La entrada y la salida de Lucas son manuales.

**Hipótesis viva (única sin probar):** la divergencia leída *a lo largo de los escalones*
(máximo previo → A → C), que es como la lee Lucas, en vez de solo entre A y C.

## Stack y restricciones

- **Python 3.14, solo librerías estándar** (`urllib`, `json`, `http.server`, `threading`).
  **No se instala nada con pip.** Si una solución necesita una dependencia, no es la solución.
- Corre local en la PC de Lucas (Windows). Todo el proyecto vive en `S:\bot-trading\`.
- Node.js está en `S:` (solo para herramientas de front como Impeccable, no para el bot).
- Cuidado con el rate-limit de BingX: hay un regulador global (~20 req/s) en el motor.
  No lo saques ni lo subas.

**Archivos que corren:** `escaner_abc_rsi.py` (motor) · `servidor.py` (web, localhost:8000) ·
`validar_estrategia.py` (validador).

**Obsoletos, no usar para decidir nada** (miden con stop mecánico, ya descartado):
`backtest.py` · `backtest_trail.py` · `monte_carlo.py` · `forward_test.py`.

## Diseño del frontend

Respetar **`DESIGN.md`** — es el sistema de diseño auditado. Reglas que no se negocian:

- Contraste de texto ≥ 4.5:1 (WCAG AA). Texto funcional ≥11px, cuerpo ≥12px.
- Tipografía **IBM Plex Sans**. No Inter/Roboto/Geist. Números con `tabular-nums`.
- Nada de violeta/cian neón ni gradientes morado→azul.
- Animar `transform` y `opacity`, **nunca** `width`/`height`/`padding`.
- Topbar sólido, sin `backdrop-filter`.

**El frontend está en 0 anti-patrones de Impeccable y tiene que seguir en 0.**
Medir con `npx impeccable detect http://localhost:8000` (con `servidor.py` corriendo).

## Comandos

```
python servidor.py                              # levanta la web en localhost:8000
python escaner_abc_rsi.py                       # corre un escaneo por consola
python validar_estrategia.py                    # el validador (obligatorio antes de cambios)
npx impeccable detect http://localhost:8000     # auditoría de diseño (meta: 0)
```

## Mantenimiento de la documentación (a rajatabla)

El orden es lo que permite arreglar rápido cuando algo se rompe. Después de **cada** avance:

1. **`BITACORA.md`** — agregar entrada arriba de todo: qué se cambió, por qué, y con qué
   datos si hubo medición. Es el historial.
2. **`ROADMAP.md`** — tildar lo completado; si cambió una prioridad, moverla.
3. **`PROMPT_MIGRACION.txt`** — actualizar el estado actual. Es la foto del presente.
4. **`DESIGN.md`** — si cambió algo visual estructural.
5. **Commit y push** (`git add .` → `git commit -m "..."` → `git push`).
   Repo: github.com/lucasbentolila/abc-scanner

**El repo es público y forma parte del CV de Lucas.** Mantené los mensajes de commit
claros y la documentación presentable. Un cambio que mejore el bot pero ensucie el repo
no está terminado.
