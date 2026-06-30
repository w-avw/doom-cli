<p align="center">
  <img src="assets/cover.png" alt="DOOM-CLI" width="100%">
</p>

<h1 align="center">DOOM-CLI</h1>

<p align="center">
  <b>Un FPS estilo Doom que corre 100% en la terminal.</b><br>
  Raycasting vectorizado con <code>numpy</code>, color RGB de 24 bits dibujado con
  medios bloques, enemigos con IA, 3 armas, 3 niveles (el 3.º con jefe) y un modo
  arcade rejugable.
</p>

<p align="center">
  <img src="https://img.shields.io/badge/Python-3.10+-blue?logo=python&logoColor=white">
  <img src="https://img.shields.io/badge/render-raycasting-red">
  <img src="https://img.shields.io/badge/color-RGB%2024--bit-orange">
  <img src="https://img.shields.io/badge/deps-numpy%20%2B%20keyboard-green">
  <img src="https://img.shields.io/badge/platform-Windows%20Terminal-purple">
</p>

---

## ⚡ Instalación

```bash
git clone https://github.com/<tu-usuario>/doom-cli.git
cd doom-cli
pip install -r requirements.txt        # numpy + keyboard
python doom.py
```

> La librería **`keyboard`** lee el estado real del teclado, así que puedes
> mantener **varias teclas a la vez** (moverte + girar + disparar) sin que se
> "peguen". En Linux/Mac puede requerir permisos de root; si falla, el juego usa
> un *fallback* automático con `msvcrt`.
>
> Usa **Windows Terminal** (color de 24 bits) y una ventana grande (≥ 100
> columnas) para verlo mejor.

---

## 🎮 Controles

| Acción                | Tecla                    |
|-----------------------|--------------------------|
| Avanzar / Retroceder  | `W` / `S` (o `↑` / `↓`)  |
| Strafe (lados)        | `A` / `D`                |
| Girar la cámara       | `←` / `→`                |
| Disparar              | `Espacio` o `Ctrl`       |
| Cambiar de arma       | `1` `2` `3`              |
| Abrir puerta / usar   | `F` o `E`                |
| Minimapa              | `Tab` o `M`              |
| Pausa                 | `P` o `Esc`              |

---

## 📸 Capturas

| Hangar (E1M1) | Núcleo Tóxico (E1M2) | Guarida del jefe (E1M3) |
|:---:|:---:|:---:|
| ![](assets/shot_hangar.png) | ![](assets/shot_toxic.png) | ![](assets/shot_boss.png) |

---

## 🔫 Contenido

- **3 armas**: pistola, escopeta (perdigones con dispersión) y ametralladora.
- **Enemigos con IA**: imp (bolas de fuego), pinky (cuerpo a cuerpo), cacodemon
  (plasma) y el **Cyberdemon** — jefe que lanza cohetes con salpicadura.
- **Ítems**: vida, armadura, munición, armas y llaves de colores.
- **Campaña de 3 niveles**: Hangar (llega a la salida) → Núcleo Tóxico (consigue
  la llave azul) → Guarida (mata al jefe; suelta la llave de la salida).
- **Modo arcade** (se desbloquea al terminar la campaña): mapas procedurales,
  oleadas con dificultad creciente y récord guardado en `progress.json`.
- **3 dificultades**: Fácil / Normal / Ultraviolencia.

---

## 🧠 Cómo está hecho

- **Raycasting vectorizado con numpy**: el algoritmo DDA se calcula para *todas*
  las columnas a la vez → ~100+ FPS de render.
- **Color RGB con medios bloques `▀`**: el primer plano es el píxel de arriba y el
  fondo el de abajo, de modo que cada celda de texto pinta **2 píxeles** con color
  RGB independiente. El framebuffer se vuelca a ANSI con compresión *run-length* de
  color (una sola escritura por frame → sin parpadeo).
- **Sprites billboard** ordenados de lejos a cerca y recortados con el z-buffer de
  las paredes (no se dibujan tras un muro).
- **Niebla por distancia**, cielo/suelo degradados y paletas de color por nivel.

El diseño completo está en [`DOOM_SPEC.md`](DOOM_SPEC.md).

### Estructura

```
doom.py                 # punto de entrada
doomcli/
  terminal.py           # pantalla alternativa, cursor, UTF-8, modo consola
  framebuffer.py        # framebuffer RGB -> ANSI (medios bloques + run-length)
  raycaster.py          # DDA vectorizado + trazado de rayos para IA/disparos
  sprites.py            # arte procedural de sprites + dibujado con z-buffer
  colors.py             # paletas por tema y niebla
  input.py              # backend de teclado (keyboard + fallback msvcrt)
  entities.py           # jugador, armas, enemigos, proyectiles, items
  level.py              # parser de mapas, 3 niveles y generador procedural
  hud.py                # arma, mira, minimapa, barra de estado
  menus.py              # menú principal, pausa, game over, victoria
  game.py               # bucle principal y máquina de estados
doom_classic_ascii.py   # versión ASCII original (sin color ni dependencias)
```

---

## 🕹️ Versión clásica

El primer prototipo en ASCII puro (sin color ni dependencias) se conserva y se
puede lanzar con:

```bash
python doom.py --classic
```

---

<p align="center"><sub>Hecho como homenaje no comercial a Doom de id Software.</sub></p>
