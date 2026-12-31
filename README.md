<div align="center">

# ⌨️🖱️ KeyRadar — Keyboard & Mouse Radar Overlay (OBS Studio)

**Overlay de teclado personalizable y radar circular de ratón con estela luminosa para OBS Studio**  
*16 distribuciones (con Español Ñ) · 24 temas · 12 estilos de radar · 18 packs de sonido · Captura global sin dependencias*

[![Single HTML](https://img.shields.io/badge/Overlay-index.html-FF3B24?style=for-the-badge)](index.html)
[![Zero Dependencies](https://img.shields.io/badge/Dependencies-Zero-22c55e?style=for-the-badge)](#-inicio-rápido-en-3-pasos)
[![Spanish ISO Ñ](https://img.shields.io/badge/Layouts-16_incl._Espa%C3%B1ol_%C3%91-2040FF?style=for-the-badge)](#-qué-incluye)
[![OBS Studio](https://img.shields.io/badge/OBS_Studio-Transparent_Browser_Source-111110?style=for-the-badge)](#-inicio-rápido-en-3-pasos)

</div>

---

<p align="center">
  <img src="assets/01-resident-typewriter-radar.png" alt="KeyRadar — Estilo Ink Ribbon con teclado inclinado y radar circular dorado" width="88%" />
</p>

## 📸 Galería real

| Clean Disc Pro (Esports) | GMK Laser (Mechanical 3D PBT) |
| :---: | :---: |
| ![Clean Disc Pro](assets/02-clean-disc-pro.png) | ![GMK Laser](assets/03-mechanical-gmk-laser.png) |
| **Cyberpunk 2077 (Cyber Neon)** | **Retro Pixel 16-Bit** |
| ![Cyberpunk 2077](assets/04-cyberpunk-neon.png) | ![Retro 16-Bit](assets/05-retro-pixel.png) |
| **PC 90s Beige · IBM Model M 1984** | **Menú Studio (`F2`) · 24 Temas y Buscador** |
| ![IBM Model M](assets/06-ibm-model-m-90s.png) | ![Studio F2](assets/07-studio-config.png) |

---

## ✨ Qué incluye

- **16 distribuciones de teclado (con Español `Ñ` y US ANSI):**
  - `Medio Teclado (Typewriter)`, `WASD Gaming`, `FPS Pro (Val/CS2)`, `Minimal WASD`, `60% / 65% / TKL Español ISO (Ñ)` y `US ANSI`, `Full 100%`, `MOBA / LoL`, `Minecraft PvP`, `Osu! 4K`, `FGC / Flechas` y `Solo Ratón`.
  - Puedes activar o quitar el fondo/carcasa bajo el teclado en 1 clic para dejar solo las teclas flotando transparentes o sobre 8 materiales distintos.
- **Radar circular de ratón (12 diseños) + estela luminosa:**
  - `Ink Ribbon Vintage`, `Anillo Minimal`, `Vinilo Retro`, `Radar Pixel`, `Reactor Cyber`, `Radar CRT`, `Retícula Táctica`, `Aro Neón`, `Medallón Dorado`, `Esfera Cristal`, `Chapa Kawaii` o **tu propia imagen/logo PNG**.
  - Muestra el movimiento real del ratón incluso en juegos FPS 3D con el cursor bloqueado en pantalla.
- **9 estilos arquitectónicos + 24 temas completos:**
  - Alterna en un clic entre **Typewriter Redondo**, **Clean Pro**, **Retro Pixel**, **Mechanical 3D PBT/GMK**, **Frosted Glass**, **Cyber Neon**, **PC 90s Beige**, **CRT Terminal** y **Kawaii Bubble**.
  - **Editor por tecla:** con `F2` abierto, haz clic en cualquier tecla para cambiar su etiqueta, color, tamaño u ocultarla, y arrastra el disco del ratón directamente.
- **18 packs de sonido de teclado + 9 de ratón (opcionales):**
  - `IBM Model M 1984`, `Cherry MX Blue`, `Holy Panda Thock`, `Creamy Marble ASMR`, `Topre HHKB`, `Máquina de Escribir (con timbre en Enter)`, `Sanwa Arcade`, `8-Bit NES`, `Game Boy`, `Lo-Fi Marimba`, `Stealth` y más.
- **Captura global sin instalaciones pesadas (`input-bridge.py`):**
  - Incluye un puente ligero en Windows (solo librería estándar de Python, sin instalar paquetes ni inyectar DLLs — seguro para juegos con anticheat) que envía teclado y ratón en tiempo real a OBS. También se conecta automáticamente si ya usas el plugin **OBS Input Overlay** en el puerto `16899`.
- **Telemetría opcional y perfiles:**
  - Cinta de historial de teclas, velocidad (`KPS`, `CPS`, `WPM`, velocidad del ratón), **3 perfiles rápidos (`Shift + 1/2/3`)**, tutorial interactivo (`F1`) e interfaz `ES / EN`.

---

## 🚀 Inicio rápido en 3 pasos (OBS Studio + Juegos)

> **¿Por qué se incluye el lanzador (`Iniciar-Bridge.bat`)?**  
> Los navegadores y OBS bloquean por seguridad la lectura del teclado y ratón mientras estás jugando en otra ventana. El lanzador ligero incluido (`input-bridge.py`) lee las pulsaciones de forma pasiva en Windows (solo lectura, sin lag) y sirve el overlay directamente en `http://127.0.0.1:16899/`. *(Requiere tener Python 3 instalado en Windows, o el plugin OBS Input Overlay activo).*

### Paso 1 — Inicia el capturador en Windows
- Descarga y descomprime el ZIP de la última **[Release](../../releases)**.
- Haz doble clic en **`Iniciar-Bridge.bat`** *(muestra ventana con estado)* **o** en **`Iniciar-Bridge-Oculto.vbs`** *(funciona en segundo plano sin ventana; usa **`Detener-Bridge.bat`** cuando quieras cerrarlo)*.

### Paso 2 — Personaliza tu estilo en Chrome / Edge
1. Abre **`http://127.0.0.1:16899/`** *(también puedes abrir `index.html` directamente si solo quieres diseñar el estilo)*.
2. Pulsa **`F2`** para abrir el **Studio de Configuración** *(puedes activar **▶ Demo** para ver teclas y ratón en movimiento mientras eliges tema y radar)*.
3. Ve a la pestaña **OBS** y pulsa **⚡ Copiar URL Bridge HTTP (`?lock=1`)**.

### Paso 3 — Añádelo a OBS Studio
1. En OBS Studio añade una **Fuente de Navegador (Browser Source)**.
2. Desmarca *Archivo local* y pega la URL copiada (`http://127.0.0.1:16899/?lock=1#cfg=...`).
3. Usa el tamaño recomendado en la pestaña **OBS** *(ej. `760 × 360` o `1100 × 420`)*. El fondo es **100% transparente** por defecto.

---

## ⌨️ Atajos y parámetros URL

| Atajo / Parámetro | Acción |
| :--- | :--- |
| **`F1`** | Abrir / cerrar la Guía interactiva |
| **`F2`** | Abrir / cerrar el Studio de configuración |
| **`Esc`** | Cerrar la Ayuda o el menú |
| **`Shift + 1 / 2 / 3`** | Cambiar entre tus 3 perfiles rápidos en directo |
| **`?config=1`** | Abrir con el panel desplegado |
| **`?lock=1`** | Modo stream bloqueado (oculta controles flotantes y fondo de prueba) |
| **`?demo=1`** | Inicia con animación de prueba de teclado y ratón |
| **`?lang=es` / `?lang=en`** | Idioma inicial |
| **`#cfg=...`** | Carga tu configuración completa desde la URL |

---

## 👾 Licencia, creador y redes

- **Licencia:** Publicado bajo **[GNU General Public License v3.0 (`GPL-3.0`)](LICENSE)** — 100% gratis y open-source para creadores y streamers.
- Creado por **Nordi5ke ([N5K-dev](https://github.com/N5K-dev))**. Si quieres apoyar futuros proyectos gratuitos, puedes hacerlo de forma opcional en **[Ko-fi](https://ko-fi.com/nordi5ke)**.

[![X / Twitter](https://img.shields.io/badge/X-@Nordi5ke-000000?style=for-the-badge&logo=x&logoColor=white)](https://x.com/Nordi5ke)
[![Twitch](https://img.shields.io/badge/Twitch-Nordi5ke-9146FF?style=for-the-badge&logo=twitch&logoColor=white)](https://www.twitch.tv/nordi5ke)
[![YouTube](https://img.shields.io/badge/YouTube-@nordi5ke-FF0000?style=for-the-badge&logo=youtube&logoColor=white)](https://www.youtube.com/@nordi5ke)
[![GitHub](https://img.shields.io/badge/GitHub-N5K--dev-181717?style=for-the-badge&logo=github&logoColor=white)](https://github.com/N5K-dev)
