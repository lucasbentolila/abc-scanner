# Bitácora — ABC Scanner

> Historial cronológico de cambios. **Lo más nuevo arriba.**
> Cada entrada: qué se cambió, por qué, y con qué datos si hubo medición.
>
> Para el *estado actual* del proyecto, ver `PROMPT_MIGRACION.txt`.
> Para el *contexto histórico previo al 03-ago-2026*, ver `GUIA_PROYECTO.md`
> (⚠️ registro viejo, parcialmente derogado — ver jerarquía en `CLAUDE.md`).

---

## 03-ago-2026 — Claude Code instalado + documentación reordenada

**Qué se hizo**

- **Claude Code instalado** (v2.1.220) vía npm global, con el prefix ya apuntando a
  `S:\npm-global` → el binario quedó en S:, no en C:. Autoactualización habilitada.
  Verificado con `claude doctor`: *No installation issues found*.
- **Política de ejecución de PowerShell** cambiada a `RemoteSigned` en scope `CurrentUser`.
  Era necesario: sin eso, PowerShell bloquea `npm.ps1` y npm no corre.
- **`CLAUDE.md` creado** — instrucciones permanentes que Claude Code carga al inicio de
  cada sesión: cómo trabajar con Lucas, la estrategia validada, el protocolo de validación
  innegociable, lo que ya falló, las restricciones del stack y las reglas de diseño.
- **`BITACORA.md` creado** (este archivo).
- **`ROADMAP.md` creado** — el futuro del proyecto: fase actual, prioridades y backlog.
  Los pendientes salieron del punto 8 de `PROMPT_MIGRACION.txt` para no quedar en dos lados.
- **`PROMPT_MIGRACION.txt` actualizado** — sección 8 reescrita, y la nota de "sandbox caído"
  corregida: desde hoy Claude Code corre en la PC de Lucas y sí puede ejecutar código.

**Estructura documental cerrada.** Cada archivo responde una pregunta y solo una:
`CLAUDE.md` las reglas · `ROADMAP.md` el futuro · `PROMPT_MIGRACION.txt` el presente ·
`BITACORA.md` el pasado. Es la regla que evita las contradicciones.

**Decisiones**

- **Carpeta de config `~/.claude` se queda en C:.** Se midió antes de decidir: pesa 0,2 MB
  y C: tiene 21 GB libres. Moverla no justificaba el trabajo. Si algún día crece, se mueve.
- **Jerarquía documental explícita.** Se detectó que `GUIA_PROYECTO.md` (669 líneas, registro
  cronológico) contiene reglas derogadas que contradicen el estado actual: divergencia RSI
  obligatoria, RSI 125, filtro de tendencia, `MIN_A_MOVE_PCT` en 6.0 y en 5.0 según la
  sección. Riesgo concreto: que una IA lea una regla vieja y la aplique. Se resolvió
  declarando en `CLAUDE.md` qué documento manda, y marcando `GUIA_PROYECTO.md` como
  histórico.

**Discrepancia detectada y resuelta**

- `MIN_A_MOVE_PCT` figuraba como **3.5** en `PROMPT_MIGRACION.txt` y como **5.0** (y antes
  6.0) en `GUIA_PROYECTO.md`. Verificado contra el código: `escaner_abc_rsi.py` línea 99
  dice **3.5**. Manda `PROMPT_MIGRACION.txt`; `GUIA_PROYECTO.md` estaba desactualizado.
  El resto de los parámetros del punto 6 de `PROMPT_MIGRACION.txt` coincide con el código
  (`MIN_SCORE` 6.5 · `MAX_C_AGE_HOURS` 72 · divergencia y filtro de tendencia en `False` ·
  `TIMEFRAMES` `["15m"]` · `STOP_PCT` 0.60).

---

## Antes del 03-ago-2026

El historial previo está en `GUIA_PROYECTO.md`. Hitos principales, en orden:

- **15-jul** — Python instalado, proyecto migrado a `S:\bot-trading\`, escáner v1 corriendo.
- **16-jul** — Escáner v2 y v3: estados (armado / por armarse / formándose), análisis de
  tendencia por EMA, score de calidad, registro automático en `signals_log.csv`.
- **17-jul** — Backtest sobre 44 monedas. Winrate ~38%, estrategia cruda apenas break-even.
  Monte Carlo del desafío 20→1000: con 10% de riesgo, 94% de probabilidad de fundirse.
  Lucas lo mantiene igual, informado.
- **18-jul** — Reorganización de la web por pestañas, sección Control (diario de trades),
  pestaña Conclusiones. Solo 15m para setups.
- **★ 19-jul — ESTUDIO DECISIVO** (5.438 casos, 104 días, 119 monedas). Cambió todo:
  se apagó la divergencia RSI y el filtro de tendencia (cero poder predictivo), se reescribió
  el score como probabilidad estimada ×10, y se descartó el backtest con stop mecánico por
  medir una operativa que Lucas no opera. **Ventaja real del ABC: +9 puntos sobre el azar,
  p<0.001, estable out-of-sample.**
- **19-jul** — Setups **Élite** (18.187 casos): onda A ≥6% + contra-tendencia = 86%.
  Pestaña propia en la web.
- **21-jul** — Regulador de velocidad global y caché, por el rate-limit de BingX.
- **22-jul** — Seguimiento en vivo (`/seguir`), con poll cada 10s y veredicto de entrada.
- **02-ago** — Auditoría de diseño con Impeccable: **53 → 0 anti-patrones**. Tipografía a
  IBM Plex Sans, contraste corregido a WCAG AA. Sistema de diseño documentado en `DESIGN.md`.
  Node.js instalado en S:. Repo publicado en github.com/lucasbentolila/abc-scanner.
