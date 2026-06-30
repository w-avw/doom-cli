# DOOM-CLI — Especificación / Prompt de implementación (ultra-detallado)

> **Qué es este documento.** Es un *prompt para mí mismo* (Claude) y a la vez la
> especificación de diseño de **DOOM-CLI**, un FPS estilo Doom que corre 100% en
> la terminal. Cuando se me pida "construye el Doom según el spec", debo seguir
> este documento al pie de la letra, tomar las decisiones marcadas como
> *recomendación del modelo* y respetar los **criterios de aceptación** del final.
>
> **Estado:** diseño aprobado. Implementación pendiente de luz verde del usuario.

---

## 0. Decisiones del usuario (fijadas)

| Tema | Decisión |
|------|----------|
| Dependencias | **Se permite pip.** `numpy` obligatorio. Libertad para mezclar otras libs si mejoran el resultado. |
| Render | **Medios bloques (`▀`) + color RGB truecolor 24-bit.** Cada celda de texto = 2 píxeles verticales. |
| Alcance | **Clásico Doom:** pistola/escopeta/ametralladora, 2-3 tipos de enemigo + jefe, vida/armadura/munición, pickups. |
| Tema/IP | **Fiel a Doom:** nombres y estética reconocibles (imp, pinky, cacodemon, cyberdemon...). |
| Input | **El modelo decide.** → `keyboard` (estado real de teclas) con *fallback* a `msvcrt`. Justificado abajo. |
| Niveles | **3 niveles hechos a mano.** El **nivel 3 es una arena de jefe**. **Rejugable** al terminar. |
| Objetivo de nivel | **Mixto:** N1 llegar a la salida, N2 conseguir llave + salida (exterminio parcial), N3 matar al jefe (suelta la llave de la salida). |
| Plataforma | **Windows Terminal** confirmado (truecolor OK), **Python 3.12**. Mantener compatibilidad Linux/Mac donde sea barato. |

---

## 1. Visión y pilares de diseño

DOOM-CLI debe **sentirse** como un Doom de verdad dentro de una terminal:

1. **Visceral y rápido** — 30+ FPS objetivo, movimiento fluido, disparo con
   *feedback* inmediato (flash, sacudida, sonido).
2. **Legible** — pese a ser ASCII/bloques, el jugador siempre entiende dónde
   está, qué le dispara y cuánta vida/munición tiene.
3. **Bonito para ser una terminal** — color RGB, niebla por distancia, cielo y
   suelo con degradado, sprites coloreados. Referencia visual de calidad:
   monitores TUI tipo **btop** (uso intensivo de truecolor y medios bloques).
4. **Sin fricción** — `pip install -r requirements.txt && python doom.py`.
5. **Rejugable** — tras vencer al jefe se desbloquea un **modo arcade/endless**
   con oleadas y mapas procedurales y dificultad creciente.

---

## 2. Stack técnico y dependencias

`requirements.txt`:

```
numpy>=1.26
keyboard>=0.13      # estado real de teclas; fallback a msvcrt si no está/da error
```

Opcionales (usar solo si aportan claramente; envolver en try/except):

```
rich>=13            # SOLO para menús/pantallas estáticas y texto del HUD bonito
colorama            # no necesario en Windows Terminal; ignorar salvo terminales viejas
```

**Reglas de dependencias**
- `numpy` es el motor numérico (raycasting vectorizado + framebuffer). Obligatorio.
- El render en vivo (vista 3D) **NO** usa `rich`/`textual` — son demasiado lentos
  para un framebuffer a 30 FPS. El render se hace escribiendo secuencias ANSI a
  `sys.stdout` directamente (ver §4).
- `rich` puede usarse para menú principal, pantalla de carga, game-over y créditos
  (contenido estático, no por-frame).
- Todo import opcional va en `try/except ImportError` con degradación elegante.

### 2.1 Input — decisión justificada

Un FPS necesita **estado de tecla mantenida** (moverte y girar a la vez de forma
continua). `msvcrt`/`getch` solo da *eventos* con el retardo del auto-repeat del
SO → movimiento a tirones. Por eso:

- **Primario:** librería [`keyboard`](https://pypi.org/project/keyboard/) →
  `keyboard.is_pressed('w')`. Permite WASD + giro + strafe + disparo simultáneos
  y suaves. Se lee el estado una vez por frame.
- **Riesgo:** en algunos Windows `keyboard` necesita permisos elevados; en Linux
  requiere root. **Mitigación:** detectar el fallo de import/permiso y caer al
  **fallback `msvcrt`** (modo evento, con aviso al usuario de "movimiento menos
  fluido; instala/ejecuta con permisos para el modo suave").
- **Alternativa evaluada y descartada para v1:** `pynput` (más pesada, hooks
  globales) — se deja como nota para más adelante si `keyboard` da problemas.

Encapsular TODO el input tras una interfaz `InputBackend` con dos
implementaciones (`KeyboardBackend`, `MsvcrtBackend`) y selección automática.

---

## 3. Buenas prácticas de TUI (investigación aplicada)

Estas reglas son obligatorias; son lo que separa un TUI "feo y parpadeante" de
uno pulido tipo btop/chafa/timg:

### 3.1 Color
- **Truecolor 24-bit:** primer plano `\x1b[38;2;R;G;Bm`, fondo `\x1b[48;2;R;G;Bm`.
- **Medio bloque superior `▀` (U+2580):** color de *fg* = píxel de ARRIBA, color
  de *bg* = píxel de ABAJO. Así una sola celda de carácter pinta **2 píxeles
  verticales** de color independiente → dobla la resolución vertical.
- El framebuffer lógico es de tamaño `ANCHO_PX × ALTO_PX` con `ALTO_PX = 2 × filas`.

### 3.2 Anti-parpadeo y rendimiento de dibujo
- Entrar en **pantalla alternativa** al iniciar (`\x1b[?1049h`) y salir
  (`\x1b[?1049l`) → no ensucia el scrollback del usuario.
- **Ocultar cursor** (`\x1b[?25l`) y **desactivar auto-wrap** (`\x1b[?7l`).
- **Una sola escritura por frame:** componer todo el frame en un buffer (lista de
  str → `"".join`) y volcarlo con un único `sys.stdout.write` + `flush`.
- **Compresión run-length de color:** emitir un nuevo par de escapes SOLO cuando
  el color (fg,bg) cambia respecto a la celda anterior. En un raycaster con zonas
  de color contiguas esto reduce los bytes por frame ~5-10×. Es la optimización
  de salida más importante.
- **Cursor a home** (`\x1b[H`) en lugar de borrar toda la pantalla cada frame
  (evita el flash). Reescribir encima.
- Asegurar **UTF-8**: `sys.stdout.reconfigure(encoding="utf-8")` y, en Windows,
  `os.system("")` para activar el procesamiento ANSI + `chcp 65001` si hace falta.

### 3.3 Aspecto/proporción
- Las celdas de terminal son ~2:1 (más altas que anchas). Con medios bloques el
  "píxel" queda casi cuadrado, pero hay que **calibrar la proyección** para que
  las paredes no salgan estiradas: factor de corrección de aspecto configurable.

### 3.4 Profundidad y "juego de luces"
- **Niebla por distancia:** mezclar el color de la pared/sprite hacia un color de
  niebla (oscuro, tono del nivel) en función de la distancia → da volumen y
  oculta el "pop-in".
- **Sombreado de cara:** paredes en eje Y un punto más oscuras que en eje X.
- **Cielo y suelo** con degradado vertical (más claro cerca del horizonte).
- **Dithering** opcional (Bayer 4×4) para suavizar bandas de color en degradados.

### 3.5 Legibilidad del HUD
- HUD con alto contraste, separado de la escena (barra inferior tipo Doom).
- Texto crítico (vida/munición) grande y con color semafórico (verde→ámbar→rojo).
- Nunca tapar el centro de la pantalla (la mira) con texto.

---

## 4. Pipeline de render (por frame)

```
1. Leer input (estado de teclas) -> intención de movimiento/giro/disparo/cambio arma.
2. Actualizar simulación con dt fijo (ver §5): jugador, balas, enemigos, items.
3. Construir framebuffer RGB (numpy uint8, forma [ALTO_PX, ANCHO_PX, 3]):
   a. Cielo + suelo (degradado vectorizado).
   b. Raycasting de paredes (DDA vectorizado en numpy sobre todas las columnas):
      - distancia perpendicular, lado, coordenada de textura, altura en pantalla.
      - color base por material + textura + niebla por distancia.
      - escribir columnas verticales en el framebuffer; guardar Z-buffer por columna.
   c. Sprites (enemigos, items, proyectiles) billboard:
      - transformar a espacio cámara, ordenar de lejos a cerca (pintor),
      - escalar por distancia, recortar por Z-buffer (oclusión con paredes),
      - dibujar con transparencia (color "clave" = transparente).
   d. Arma en primer plano (viewmodel) + animación de disparo/bobbing.
   e. Efectos pantalla completa: flash de disparo, tinte rojo al recibir daño,
      tinte al coger objeto.
4. Convertir framebuffer -> texto ANSI con medios bloques + run-length de color.
5. Componer HUD (barra de estado) debajo de la vista.
6. Una escritura a stdout + flush.
7. Pacing: dormir hasta completar el presupuesto de frame (~33 ms) sin quemar CPU.
```

**Resolución objetivo (ajustable):** vista de ~120×80 píxeles (→ 120 columnas ×
40 filas de texto) en una terminal grande; con auto-detección de tamaño
(`shutil.get_terminal_size`) y reescalado. Mínimo soportado: 80×50 px.

**Render del raycasting con numpy:** vectorizar el DDA por columnas (todas las
columnas a la vez con operaciones de array) en lugar de un bucle Python por
columna. Es la clave para llegar a 30+ FPS en CPython.

---

## 5. Arquitectura de código

Organización sugerida (paquete dentro de `consola/`):

```
consola/
  doom.py                 # arranque: parse args, init terminal, loop principal
  doomcli/
    __init__.py
    engine/
      raycaster.py        # DDA vectorizado, proyección de paredes
      framebuffer.py      # buffer RGB numpy -> ANSI medios bloques (run-length)
      sprites.py          # billboard, z-sort, oclusión por z-buffer
      colors.py           # paletas, niebla, dithering, helpers de mezcla
      terminal.py         # init/restore, alt-screen, cursor, tamaño, UTF-8
      input.py            # InputBackend: KeyboardBackend / MsvcrtBackend
      audio.py            # bips opcionales (winsound/bell), toggle
    game/
      state.py            # GameState, máquina de estados (menu/jugando/pausa/...)
      player.py           # posición, ángulo, stats, colisión, deslizamiento
      weapons.py          # definición de armas, disparo, hitscan, munición
      enemies.py          # tipos, IA por estados, ataques, daño, muerte
      items.py            # pickups (vida/armadura/munición/llaves/armas)
      level.py            # formato de mapa, carga, puertas, llaves, salida
      levels/
        e1m1.txt          # nivel 1
        e1m2.txt          # nivel 2
        e1m3_boss.txt     # nivel 3 (arena del jefe)
      procedural.py       # generador de mapas para modo arcade
    ui/
      hud.py              # barra de estado, minimapa/automap, mira
      menus.py            # menú principal, pausa, game over, transición, créditos
  requirements.txt
  DOOM_SPEC.md            # este documento
```

**Bucle principal:** *timestep* fijo para la física (p.ej. 60 Hz lógicos) con
acumulador, render desacoplado al ritmo que dé la máquina. dt fijo evita que la
física dependa del rendimiento de dibujo.

---

## 6. Jugador

- **Movimiento:** avanzar/retroceder (W/S), strafe (A/D), girar (←/→). Velocidad
  de carrera y de giro configurables. Aceleración suave opcional.
- **Colisión:** radio del jugador contra rejilla; **deslizamiento** por paredes
  (resolver por eje, como ya hace el prototipo actual). No atravesar puertas
  cerradas con llave.
- **Cámara:** *head bobbing* sutil al andar; sacudida al disparar/recibir daño.
- **Stats:**
  - Vida: 100 (máx 100, pickups grandes hasta 200 "soulsphere").
  - Armadura: 0–100 (verde) / hasta 200 (azul, "megaarmor"); absorbe % del daño.
  - Munición por tipo (ver §7).
  - Llaves: roja/azul/amarilla (banderas booleanas).
- **Muerte:** pantalla de game over, opción de reintentar nivel o menú.

---

## 7. Armas

Inventario y *feel* fieles a Doom. Cambio de arma con teclas `1..3` (y rueda
opcional con `Q/E`). Cada arma: animación de disparo (viewmodel ASCII/bloques),
flash, cadencia, consumo, alcance.

| # | Arma | Munición | Tipo | Daño | Cadencia | Notas |
|---|------|----------|------|------|----------|-------|
| 1 | Pistola | balas | hitscan, 1 rayo | medio-bajo | media | arma inicial, precisa |
| 2 | Escopeta | cartuchos | hitscan, ~7 perdigones con dispersión | alto a corta dist. | lenta | *kick* fuerte, ideal pinkies |
| 3 | Ametralladora (chaingun) | balas | hitscan rápido | bajo/bala | muy alta | *spin-up* corto, gran DPS |

- **Munición inicial:** pistola con ~50 balas; escopeta/ametralladora se recogen
  en el nivel.
- **Hitscan:** trazar rayo desde la cámara; primer impacto contra enemigo o pared
  usando el mismo DDA. Daño con caída por distancia en escopeta.
- **Feedback de disparo:** flash de pantalla breve, animación del arma, sonido,
  *muzzle flash*. Marca de impacto/chispa en la pared opcional.
- **Reserva de diseño:** dejar el sistema de armas como tabla de datos para poder
  añadir plasma/rocket en el futuro sin reescribir.

---

## 8. Enemigos (bestiario)

Sprites *billboard* coloreados, con frames de animación (idle/andar/atacar/
herido/morir) y IA por **máquina de estados**: `IDLE → ALERTA → PERSIGUE →
ATACA → HERIDO → MUERTO`. Detección por línea de visión + radio de ruido al
disparar. *Pathfinding* simple hacia el jugador (greedy con evitación de pared;
opcional A* si hace falta en mapas con obstáculos).

| Enemigo | Rol | Ataque | Vida | Comportamiento |
|---------|-----|--------|------|----------------|
| **Imp** | a distancia | bola de fuego (proyectil esquivable) | bajo | lanza fuego, retrocede |
| **Pinky (demon)** | cuerpo a cuerpo | mordisco | medio | corre rápido hacia ti |
| **Cacodemon** | volador a distancia | bola de plasma | medio-alto | flota, tanque, aparece en N2/N3 |
| **Cyberdemon (JEFE, N3)** | jefe | ráfaga de cohetes (salpicadura) | muy alta | patrón de ataque, mucha vida, suelta la **llave de salida** al morir |

- **Proyectiles:** entidades con sprite propio, viajan, colisionan con jugador/
  paredes; el jugador puede esquivarlos (importante para que el jefe sea justo).
- **Daño al jugador:** melee a contacto; proyectil al impactar; salpicadura del
  jefe con radio.
- **Z-sorting y oclusión:** sprites ordenados lejos→cerca y recortados con el
  Z-buffer de las paredes (no se dibujan tras un muro).
- **Muerte:** animación de muerte + (opcional) cadáver/sprite en el suelo;
  posibilidad de soltar munición.

---

## 9. Items / pickups

Sprites en el suelo, se recogen al pasar por encima, con *flash* de color y
sonido:

- **Vida:** botiquín pequeño (+10/+25), médikit (+50/+100 hasta máx).
- **Armadura:** verde (+100) / azul/mega (+200).
- **Munición:** caja de balas, caja de cartuchos.
- **Armas:** escopeta (N1), ametralladora (N2).
- **Llaves:** roja/azul/amarilla — abren puertas del mismo color.

---

## 10. Niveles

Formato de mapa en texto (rejilla de caracteres) + cabecera de metadatos. Cada
celda define muro/material/puerta/spawn/item:

```
# = pared (material 1)        D = puerta normal
1..4 = materiales de pared    R/B/Y = puerta llave roja/azul/amarilla
. = suelo libre               r/b/y = llave roja/azul/amarilla (item)
P = spawn del jugador         E = salida de nivel
I = imp  K = pinky  C = caco  X = jefe (cyberdemon)
h = vida  a = armadura  m = munición  s = escopeta  g = ametralladora
```

Cabecera (líneas `;clave=valor` antes del mapa): tema de color (paredes/cielo/
suelo/niebla), música/ambiente (id de sonido), objetivo (`exit` / `kill_all` /
`boss`), texto de intro del nivel.

### Los 3 niveles

- **Nivel 1 — "Hangar" (objetivo: salida).** Tutorial implícito: imps y algún
  pinky, se recoge la escopeta, encontrar la salida `E`. Paleta gris/acero.
- **Nivel 2 — "Instalaciones nucleares" (objetivo: llave + salida).** Más
  enemigos (cacodemones aparecen), puerta con **llave azul**, se recoge la
  ametralladora. Hay que limpiar bastante para avanzar. Paleta verdosa/tóxica.
- **Nivel 3 — "Guarida del jefe" (objetivo: jefe).** Arena. El **Cyberdemon**
  con patrón de cohetes; al morir suelta la **llave** que abre la salida final.
  Paleta roja/infernal, lava (suelo que hace daño, opcional).

### Rejugabilidad (requisito del usuario)

Al completar el N3 se desbloquea **MODO ARCADE (endless)**:
- Mapas **procedurales** (`procedural.py`): generación por habitaciones+pasillos
  garantizando conectividad y un spawn seguro.
- **Oleadas** de enemigos con **dificultad creciente** (más cantidad, más vida,
  mezclas peores; mini-jefes cada N oleadas).
- **Puntuación** y récord guardado en disco (`highscore.json` en la carpeta).
- También: poder **rejugar cualquier nivel** de la campaña y selector de
  dificultad (Fácil/Normal/Ultraviolencia) que escala daño/vida/munición.

---

## 11. HUD, menús y cámara

### HUD (barra inferior estilo Doom)
- **Vida** (con color semafórico), **Armadura**, **Munición** del arma actual,
  **arma seleccionada** (1/2/3 resaltada), **llaves** obtenidas (iconos de color).
- **Mira** central discreta.
- **Indicadores de daño** direccionales (de qué lado te golpean) — opcional.
- **Automap/minimapa** con toggle (`Tab`/`M`): planta del nivel, posición y
  orientación del jugador, enemigos opcional según dificultad.
- **Mensajes** efímeros arriba ("Has cogido la escopeta", "Necesitas la llave azul").

### Menús (pueden usar `rich`)
- **Principal:** Jugar campaña / Modo arcade (si desbloqueado) / Selección de
  nivel / Dificultad / Controles / Salir. Con arte ASCII del logo.
- **Pausa:** Continuar / Reiniciar nivel / Opciones / Salir al menú.
- **Transición de nivel:** texto de intro + estadísticas (kills %, tiempo).
- **Game over** y **Victoria/Créditos**.

---

## 12. Audio (opcional, toggle)

- En Windows: `winsound.Beep`/`PlaySound` en hilo aparte para no bloquear el
  frame. En otros SO: campana del terminal (`\a`) o silencio.
- Sonidos: disparo por arma, impacto, daño recibido, muerte de enemigo, recoger
  item, rugido del jefe.
- **Desactivado por defecto** (los bips pueden molestar); activable en Opciones y
  con flag `--sound`. Nunca debe afectar al rendimiento del render.

---

## 13. Controles (por defecto)

| Acción | Tecla |
|--------|-------|
| Avanzar / Retroceder | `W` / `S` |
| Strafe izq/der | `A` / `D` |
| Girar cámara | `←` / `→` |
| Disparar | `Espacio` o `Ctrl` o click izq (si hay ratón) |
| Cambiar arma | `1` `2` `3` (y `Q`/`E` cíclico) |
| Abrir puerta / usar | `F` o `E` |
| Automap/minimapa | `Tab` o `M` |
| Pausa | `P` o `Esc` |
| Salir | menú → Salir (confirmación) |

Mouse-look: **opcional/stretch** (la terminal limita el ratón; si se hace, vía
modo raw del ratón en Windows Terminal). No bloquear v1 por esto.

---

## 14. Rendimiento — objetivos y tácticas

- **Objetivo:** 30+ FPS estables en una terminal de ~120×40 en una CPU normal.
- **Tácticas obligatorias:**
  - Raycasting **vectorizado en numpy** (sin bucle Python por columna).
  - Framebuffer numpy `uint8`; operaciones de color como arrays.
  - **Run-length de color** en la conversión a ANSI (la mayor ganancia de I/O).
  - Una sola escritura a stdout por frame; cursor a home (sin clear).
  - Sprites: solo procesar los visibles/cercanos; recorte por z-buffer.
  - Pre-cálculo de tablas (ángulos de rayo, distancias de corrección de fisheye).
- **Degradación elegante:** si la terminal es pequeña o la CPU lenta, bajar
  resolución de render automáticamente para mantener FPS.
- **Métricas en pantalla** (debug): FPS, nº sprites, ms de render (flag `--debug`).

---

## 15. Paletas de color (por tema de nivel)

Definir en `colors.py` un dict por tema con RGB para: pared X / pared Y / cielo
(grad. top/bottom) / suelo (grad.) / niebla / acentos. Ejemplos guía:

- **Hangar (acero):** paredes gris azulado, suelo gris oscuro, cielo casi negro,
  niebla azul muy oscura.
- **Nuclear (tóxico):** paredes verde apagado, suelo verde-marrón, acentos verde
  radiactivo brillante en luces/items.
- **Infierno (jefe):** paredes rojo/marrón, suelo rojizo (lava naranja brillante),
  cielo rojo oscuro, niebla roja.

Color semafórico de vida: ≥66 verde, 33–65 ámbar, <33 rojo (parpadeo si crítico).

---

## 16. Manejo de errores y robustez

- Si `keyboard` falla → fallback `msvcrt` + aviso (no crashear).
- **Restaurar SIEMPRE la terminal** al salir (incluyendo excepciones y `Ctrl+C`):
  cursor visible, pantalla normal, auto-wrap on, colores reset. Usar `try/finally`
  y manejador de señales.
- Si la terminal es menor que el mínimo (80×50 px → 80×25 filas): mostrar un
  aviso "agranda la ventana" en vez de dibujar roto.
- Validar mapas al cargar (spawn presente, salida alcanzable, dimensiones).

---

## 17. Criterios de aceptación (Definition of Done) de la v1

1. `pip install -r requirements.txt && python doom.py` arranca en Windows Terminal.
2. Render 3D con **color RGB y medios bloques**, cielo/suelo degradados y niebla.
3. **30+ FPS** en terminal ~120×40 (o degrada resolución para lograrlo).
4. Movimiento **fluido** (teclas mantenidas) con `keyboard`, fallback funcional.
5. **3 armas** funcionando (pistola/escopeta/ametralladora) con munición y feedback.
6. **≥3 tipos de enemigo** + **jefe** con IA, sprites, ataques y muerte; sprites
   correctamente ocluidos por paredes.
7. **3 niveles** jugables de principio a fin: N1 salida, N2 llave+salida,
   **N3 jefe** que suelta la llave de la salida final.
8. **HUD** con vida/armadura/munición/arma/llaves + minimapa con toggle.
9. **Menús** (principal, pausa, game over, victoria) y transición entre niveles.
10. **Modo arcade rejugable** desbloqueable, con mapas procedurales, oleadas,
    dificultad creciente y récord persistente.
11. Terminal **siempre restaurada** al salir, incluso con error o Ctrl+C.
12. Código organizado según §5, comentado, sin dependencias prohibidas en el
    bucle de render.

---

## 18. Plan de implementación por fases (para no romper nada)

1. **F1 — Cimientos de render:** terminal.py + framebuffer (medios bloques + RGB
   + run-length) + bucle con FPS. Pintar un degradado de prueba.
2. **F2 — Raycaster numpy:** paredes con textura/niebla, suelo/cielo, colisión y
   movimiento fluido (input.py). Reusar/mejorar el mapa del prototipo actual.
3. **F3 — Armas + hitscan + HUD básico** (vida/munición/mira).
4. **F4 — Sprites + 1 enemigo (imp)** con IA y oclusión por z-buffer.
5. **F5 — Bestiario completo + jefe + proyectiles + items/pickups + llaves/puertas.**
6. **F6 — Los 3 niveles + transiciones + menús + game over/victoria.**
7. **F7 — Modo arcade procedural + dificultad + récord + audio opcional + pulido.**

Cada fase debe quedar **ejecutable y probada** (al menos un render headless de un
frame, como ya se hizo con el prototipo) antes de pasar a la siguiente.

---

## 19. Riesgos y mitigaciones

| Riesgo | Mitigación |
|--------|-----------|
| Python lento para 30 FPS | numpy vectorizado, run-length, degradar resolución |
| `keyboard` sin permisos | fallback msvcrt + aviso |
| Parpadeo / artefactos | alt-screen, cursor home, una escritura/frame, no clear |
| Terminal pequeña | auto-resize + aviso de tamaño mínimo |
| Estética "fiel a Doom" e IP | es un homenaje no comercial; arte/código propios, sin assets originales de id Software |
| Bips molestos | audio off por defecto |

---

## 20. Notas para mi yo implementador

- Reutiliza lo aprendido del prototipo `doom.py` actual (DDA, corrección fisheye,
  colisión con deslizamiento) pero **reescríbelo vectorizado**.
- Mantén `doom.py` actual como `doom_classic_ascii.py` (versión retro) para no
  perderlo; el nuevo motor es el principal.
- Prueba cada fase con un **render headless** (`Raycaster().render()` a stdout sin
  teclado) para verificar sin interacción, igual que ya validamos el prototipo.
- Escribe el código y los comentarios en español (coherencia con el resto).
- No empieces a construir hasta que el usuario lo apruebe; este archivo es el plan.
