# 📈 ABC Scanner — Detector de setups de trading con probabilidad calibrada

![Python](https://img.shields.io/badge/Python-3.14-blue)
![Sin dependencias](https://img.shields.io/badge/dependencias-0-brightgreen)
![License](https://img.shields.io/badge/license-MIT-green)

Escáner de mercado que detecta patrones **ABC (corrección de Elliott) + RSI** en
criptomonedas de BingX, les asigna una **probabilidad de éxito calibrada con datos
históricos reales**, y los muestra en una interfaz web tipo terminal de trading.

No ejecuta órdenes: es una **herramienta de apoyo a la decisión**. Encuentra los
setups y estima su calidad; la entrada la decide el operador.

> ⚠️ **Aviso:** proyecto personal con fines educativos y de investigación. No es
> asesoramiento financiero. El trading conlleva riesgo de pérdida.

---

## ✨ Qué hace

- **Escanea cientos de criptomonedas** de BingX en paralelo, en temporalidad de 15m.
- **Detecta la estructura ABC** con reglas geométricas estrictas (amplitud de onda,
  retroceso, sobre-extensión, contexto escalonado).
- **Asigna una probabilidad** a cada setup, calibrada sobre 18.000+ casos históricos.
- **Interfaz web** con gráficos de velas, favoritos, categorías, seguimiento en vivo
  y un panel de control personal (balance, diario de trades, curva de equity).
- **Seguimiento en tiempo real** de un setup: avisa cuándo el precio llega a la entrada.

---

## 🔬 Lo que hace distinto a este proyecto: la validación

En vez de asumir que la estrategia funciona, se construyó un **framework de backtesting**
(`validar_estrategia.py`) que mide las reglas reales del bot sobre datos históricos,
sin mirar el futuro y con un **grupo de control** (entradas al azar) para comparar.

Sobre **18.187 casos** (104 días, 170 monedas), el resultado fue honesto y medible:

| | Probabilidad de un movimiento ≥2% a favor |
|---|---|
| Setups detectados por el bot | **68 %** |
| Entradas al azar (grupo de control) | 59 % |
| **Ventaja del método** | **+9 puntos** (p < 0.001, estable out-of-sample) |

Igual de importante, el proceso **descartó con datos** varias hipótesis que parecían
buenas pero no aportaban nada (divergencia de RSI, filtro de tendencia, tamaños de
stop). Esa disciplina —medir en vez de opinar, y eliminar lo que no se sostiene— es el
núcleo del proyecto.

Las dos únicas variables que resultaron predictivas (amplitud de la onda A y
sobre-extensión de C) son las que alimentan el score de probabilidad.

---

## 🛠️ Stack técnico

- **Python 3.14** — **cero dependencias externas** (solo librería estándar:
  `http.server`, `urllib`, `json`, `threading`, `concurrent.futures`).
- **Backend:** servidor HTTP multi-hilo propio, con caché de datos y regulador de
  velocidad para respetar los límites de la API.
- **Frontend:** HTML/CSS/JS embebido, gráficos de velas dibujados en SVG a mano,
  paleta y tipografía estilo exchange profesional.
- **Datos:** API pública de BingX (klines, tickers, contratos).

*Decisión de diseño:* mantener el proyecto sin dependencias lo hace trivial de correr
(`python servidor.py` y listo) y transparente de auditar.

---

## 🚀 Cómo correrlo

```bash
python servidor.py
```

Se abre solo en `http://localhost:8000`. No requiere instalar nada.

Para validar la estrategia sobre datos históricos:

```bash
python validar_estrategia.py
```

---

## 📁 Estructura

```
escaner_abc_rsi.py     Motor: descarga de datos, detección de ABC, score de probabilidad
servidor.py            Aplicación web: vistas, gráficos, seguimiento en vivo, control
validar_estrategia.py  Framework de backtesting con grupo de control y out-of-sample
docs/                  Documentación de diseño y metodología
```

---

## 📚 Documentación

El proyecto está documentado en detalle en `docs/`:

- **GUIA_PROYECTO.md** — bitácora de decisiones e historia del desarrollo.
- **playbook_estrategia_ABC_RSI.md** — reglas de la estrategia y tablas de probabilidad.
- **ESTRATEGIA_ELLIOTT.md** — marco teórico (Elliott) y su traducción a código.

---

## 📄 Licencia

MIT — ver [LICENSE](LICENSE).
