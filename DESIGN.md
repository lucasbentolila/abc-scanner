# DESIGN.md — Sistema de diseño de ABC Scanner

> Estilo terminal de exchange (BingX/Binance). Auditado con Impeccable: **0 anti-patrones**.
> Cualquier cambio visual debe respetar esto y mantener el 0.

## Paleta

| Rol | Color |
|---|---|
| Fondo de página | `#0b0e11` |
| Superficies (cards, paneles) | `#1e2329` |
| Barra lateral | `#161a1e` |
| Hover / fondo de badge | `#252b33` |
| Bordes | `#2b3139` (fuerte: `#3a4453`) |
| Texto primario | `#eaecef` |
| Texto secundario | `#9aa4b3` |
| Texto tenue | `#a3abb8` |
| Verde (alcista / positivo) | `#0ecb81` |
| Rojo (bajista / negativo) | `#f6465d` |
| Azul acento — fondos/botones | `#2b6cff` (botón: `#2560e0`) |
| Azul acento — TEXTO e íconos sobre oscuro | `#5b91ff` (más claro, cumple contraste) |
| Amarillo (nivel de entrada / atención) | `#f0b90b` |

## Tipografía

- **IBM Plex Sans** (pesos 400 / 500 / 600 / 700). Elegida por su carácter técnico y sus
  números precisos; NO usar Inter/Roboto/Geist (sobreusadas, "tell" de IA).
- Números siempre con `font-variant-numeric: tabular-nums` (alinean en columnas).

## Reglas duras (validadas con Impeccable)

- **Contraste** de texto ≥ 4.5:1 (WCAG AA). Prohibido gris muy apagado sobre fondo oscuro.
- **Tamaños:** texto funcional ≥ 11px; texto de cuerpo ≥ 12px.
- **Pesos:** 400 y 600 sobre todo. Evitar 700 salvo badges.
- **NO** violeta/cian neón, **NO** gradientes morado→azul (tells de IA).
- **NO** animar `width`/`height`/`padding` (thrash); animar `transform` y `opacity`.
- **Topbar sólido** (sin `backdrop-filter`, que rompe el contraste del texto).

## Componentes

- Cards: borde 1px `#2b3139`, radius 12px, hover con leve elevación (`translateY`).
- Probabilidad: número grande, color por nivel (verde ≥75%, azul ≥65%, gris <65%).
- Gráficos de velas: SVG, verde `#0ecb81` / rojo `#f6465d` (mismos del exchange).
- Badges: radius 6px, ≥11px.

## Próxima fase (elevación visual con Claude Code + Impeccable)

Objetivo: hacerla más **dinámica y profesional** (animaciones con `transform`, jerarquía
más marcada, componentes más ricos, micro-interacciones) **sin romper el 0 de Impeccable**.
Techo del stack actual: HTML/CSS/JS a mano en Python. Para máxima fluidez, evaluar a futuro
reconstruir el front en un framework moderno (React).
