# 🚀 Arranque de la próxima sesión — fase Claude Code

> Abrir un **chat NUEVO** (este quedó muy largo = consume mucho). Pegar el contenido de
> `PROMPT_MIGRACION.txt` como primer mensaje para dar contexto completo del proyecto.

## Dónde quedamos (02-ago-2026)

- Front auditado con **Impeccable**: de 53 a **0 anti-patrones**. Tipografía IBM Plex Sans.
- **Node.js** instalado en `S:` (caché y paquetes globales en S:, PATH configurado).
- Repo en GitHub: **github.com/lucasbentolila/abc-scanner** (público, al día).
- Sistema de diseño documentado en **`DESIGN.md`**.

## Objetivo de la fase

Elevar el front a algo **más dinámico y profesional** (animaciones, jerarquía, componentes
más ricos, micro-interacciones) usando **Claude Code + Impeccable**, y aprender la herramienta.
Mantener el **0 anti-patrones** y respetar `DESIGN.md`.

## Pasos (confirmar comandos exactos en el chat nuevo)

1. **Instalar Claude Code** (revisar el método actual en la doc oficial; va a S: gracias al
   prefix ya configurado).
2. **Instalar Impeccable** en Claude Code: `/plugin marketplace add pbakaus/impeccable`
   (Claude Code) o `npx impeccable install`. Luego `/impeccable init` (crea PRODUCT.md;
   ya tenemos DESIGN.md).
3. Trabajar el diseño con los comandos creativos: `/impeccable craft`, `/polish`, `/animate`,
   `/critique`, `/typeset`.
4. Medir siempre con `npx impeccable detect http://localhost:8000` (correr `python servidor.py`
   antes). Meta: seguir en 0.
5. Commit + push por cada avance (`git add .` → `git commit -m "..."` → `git push`).

## Recordatorios de consumo (plan Pro)

- Límite en ventana móvil de 5 h + límite semanal. Todo (web/desktop/Claude Code) sale del
  mismo pozo.
- Chats largos consumen más (se reprocesa la historia). Preferir chats nuevos por tema.
