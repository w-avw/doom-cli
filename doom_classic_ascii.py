#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
DOOM-CLI : un FPS estilo Doom/Wolfenstein 3D para la terminal.

Usa "raycasting" (la misma tecnica del Doom original) para dibujar paredes en
3D con caracteres ASCII. Python puro, sin dependencias externas.

Controles:
    W / S         avanzar / retroceder
    A / D         desplazarse a los lados (strafe)
    Flechas <- -> girar la camara
    Q / D ... ->  ver controles abajo
    M             mostrar / ocultar minimapa
    Q  o  ESC     salir

Ejecutar:
    python doom.py
"""

import os
import sys
import time
import math

# --- Teclado no bloqueante (igual patron que pong.py) ---------------------
try:
    import msvcrt
    WINDOWS = True
except ImportError:
    WINDOWS = False
    import termios
    import tty
    import select


# --- Mapa del nivel --------------------------------------------------------
# '#' = pared, ' ' = suelo libre.  Distintos numeros = paredes de distinto
# "material" (cambia el caracter usado para texturizar).
MAP = [
    "################################",
    "#..............#...............#",
    "#..####..####..#..####...####..#",
    "#..#........#.....#........#...#",
    "#..#..####..#######..####..#...#",
    "#.....#..............#.....#...#",
    "####..#..##########..#..########",
    "#.....#..#........#..#........#.",
    "#..####..#..####..#..######...#.",
    "#........#..#..#..#.......#...#.",
    "#..#######..#..#..######..#...#.",
    "#...........#..#.........#....#.",
    "#..##########..##########.....#.",
    "#.............................#.",
    "#..######..######..######.....#.",
    "#.......#..#....#..#....#......#.",
    "#..###..#..#..#.#..#..#.#..###.#.",
    "#..#....#.....#....#..#.#....#.#.",
    "#..#..######..######..#.######.#.",
    "#..#..................#........#.",
    "#..################..###########.",
    "#...............................#",
    "################################",
]
MAP_H = len(MAP)
MAP_W = len(MAP[0])

# --- Configuracion de render ----------------------------------------------
SCREEN_W = 90          # columnas de la "pantalla"
SCREEN_H = 30          # filas (alto de la pantalla, fila ~marcador aparte)
FOV = math.pi / 3.0    # campo de vision (60 grados)
MOVE_SPEED = 0.12
ROT_SPEED = 0.08
FRAME_TIME = 0.03      # objetivo ~33 FPS

# Gradiente de sombreado de paredes segun la distancia (cerca -> lejos)
WALL_SHADES = "@%#*+=-:. "
# Caracteres de suelo segun cercania (cerca -> lejos)
FLOOR_SHADES = "@&xo;:,. "


# --- Utilidades de terminal -----------------------------------------------
def enable_ansi():
    if WINDOWS:
        os.system("")


def write(s):
    sys.stdout.write(s)


def hide_cursor():
    write("\033[?25l")


def show_cursor():
    write("\033[?25h")


def clear_screen():
    write("\033[2J")


def move_home():
    write("\033[H")


# --- Lectura de teclas -----------------------------------------------------
class Keyboard:
    def __init__(self):
        if not WINDOWS:
            self.fd = sys.stdin.fileno()
            self.old = termios.tcgetattr(self.fd)
            tty.setcbreak(self.fd)

    def restore(self):
        if not WINDOWS:
            termios.tcsetattr(self.fd, termios.TCSADRAIN, self.old)

    def poll(self):
        keys = set()
        if WINDOWS:
            while msvcrt.kbhit():
                ch = msvcrt.getch()
                if ch in (b"\x00", b"\xe0"):
                    ch2 = msvcrt.getch()
                    if ch2 == b"K":
                        keys.add("left")
                    elif ch2 == b"M":
                        keys.add("right")
                    elif ch2 == b"H":
                        keys.add("forward")
                    elif ch2 == b"P":
                        keys.add("back")
                    continue
                self._map(ch.decode(errors="ignore"), keys)
        else:
            while select.select([sys.stdin], [], [], 0)[0]:
                ch = sys.stdin.read(1)
                if ch == "\x1b":
                    if select.select([sys.stdin], [], [], 0)[0]:
                        seq = sys.stdin.read(2)
                        if seq == "[D":
                            keys.add("left")
                        elif seq == "[C":
                            keys.add("right")
                        elif seq == "[A":
                            keys.add("forward")
                        elif seq == "[B":
                            keys.add("back")
                        continue
                    else:
                        keys.add("quit")
                        continue
                self._map(ch, keys)
        return keys

    @staticmethod
    def _map(ch, keys):
        c = ch.lower()
        if c == "w":
            keys.add("forward")
        elif c == "s":
            keys.add("back")
        elif c == "a":
            keys.add("strafe_left")
        elif c == "d":
            keys.add("strafe_right")
        elif c == "m":
            keys.add("map")
        elif c == "q":
            keys.add("quit")


# --- El motor del juego ----------------------------------------------------
class Raycaster:
    def __init__(self):
        # Posicion inicial del jugador (corredor inferior, zona abierta)
        self.px, self.py = 5.5, 21.5
        self.angle = 0.0          # direccion de la mirada (radianes)
        self.show_map = True

    def is_wall(self, x, y):
        ix, iy = int(x), int(y)
        if ix < 0 or iy < 0 or ix >= MAP_W or iy >= MAP_H:
            return True
        return MAP[iy][ix] == "#"

    def try_move(self, dx, dy):
        # Movimiento con deslizamiento por las paredes (colisiones por eje)
        if not self.is_wall(self.px + dx, self.py):
            self.px += dx
        if not self.is_wall(self.px, self.py + dy):
            self.py += dy

    def update(self, keys):
        sin_a, cos_a = math.sin(self.angle), math.cos(self.angle)
        if "left" in keys:
            self.angle -= ROT_SPEED
        if "right" in keys:
            self.angle += ROT_SPEED
        if "forward" in keys:
            self.try_move(cos_a * MOVE_SPEED, sin_a * MOVE_SPEED)
        if "back" in keys:
            self.try_move(-cos_a * MOVE_SPEED, -sin_a * MOVE_SPEED)
        if "strafe_left" in keys:
            self.try_move(sin_a * MOVE_SPEED, -cos_a * MOVE_SPEED)
        if "strafe_right" in keys:
            self.try_move(-sin_a * MOVE_SPEED, cos_a * MOVE_SPEED)
        if "map" in keys:
            self.show_map = not self.show_map

    def cast_column(self, col):
        """Lanza un rayo para la columna 'col'. Devuelve (distancia, lado, hit_x)."""
        # Angulo del rayo dentro del FOV
        ray_angle = (self.angle - FOV / 2.0) + (col / SCREEN_W) * FOV
        ray_dx = math.cos(ray_angle)
        ray_dy = math.sin(ray_angle)

        # DDA: avanzar celda a celda hasta chocar
        map_x, map_y = int(self.px), int(self.py)

        delta_x = abs(1.0 / ray_dx) if ray_dx != 0 else 1e30
        delta_y = abs(1.0 / ray_dy) if ray_dy != 0 else 1e30

        if ray_dx < 0:
            step_x = -1
            side_x = (self.px - map_x) * delta_x
        else:
            step_x = 1
            side_x = (map_x + 1.0 - self.px) * delta_x
        if ray_dy < 0:
            step_y = -1
            side_y = (self.py - map_y) * delta_y
        else:
            step_y = 1
            side_y = (map_y + 1.0 - self.py) * delta_y

        side = 0
        for _ in range(64):  # limite de pasos
            if side_x < side_y:
                side_x += delta_x
                map_x += step_x
                side = 0
            else:
                side_y += delta_y
                map_y += step_y
                side = 1
            if self.is_wall(map_x, map_y):
                break

        # Distancia perpendicular (evita el efecto "ojo de pez")
        if side == 0:
            dist = (map_x - self.px + (1 - step_x) / 2) / (ray_dx if ray_dx != 0 else 1e-9)
        else:
            dist = (map_y - self.py + (1 - step_y) / 2) / (ray_dy if ray_dy != 0 else 1e-9)
        dist = abs(dist)
        if dist < 1e-4:
            dist = 1e-4
        return dist, side

    def render(self):
        rows = [None] * SCREEN_H
        # Pre-calcular las columnas
        col_data = [self.cast_column(c) for c in range(SCREEN_W)]

        half = SCREEN_H / 2.0
        screen = []
        for row in range(SCREEN_H):
            line_chars = []
            for col in range(SCREEN_W):
                dist, side = col_data[col]
                # Altura de la pared en pantalla
                wall_h = SCREEN_H / dist
                top = half - wall_h / 2.0
                bottom = half + wall_h / 2.0

                if row < top:
                    # Cielo / techo
                    line_chars.append(" ")
                elif row > bottom:
                    # Suelo: mas cerca abajo
                    floor_ratio = (row - half) / half  # 0..1
                    idx = int((1.0 - floor_ratio) * (len(FLOOR_SHADES) - 1))
                    idx = max(0, min(len(FLOOR_SHADES) - 1, idx))
                    line_chars.append(FLOOR_SHADES[idx])
                else:
                    # Pared: sombreado por distancia, mas oscura si es lado Y
                    shade = int(dist / 1.8)
                    if side == 1:
                        shade += 1
                    shade = max(0, min(len(WALL_SHADES) - 1, shade))
                    line_chars.append(WALL_SHADES[shade])
            screen.append("".join(line_chars))

        # Superponer minimapa
        if self.show_map:
            self._overlay_minimap(screen)

        return screen

    def _overlay_minimap(self, screen):
        pcol = int(self.px)
        prow = int(self.py)
        for my in range(MAP_H):
            if my >= SCREEN_H:
                break
            row = list(screen[my][:MAP_W + 2])
            cells = []
            for mx in range(MAP_W):
                if mx == pcol and my == prow:
                    cells.append(self._dir_arrow())
                elif MAP[my][mx] == "#":
                    cells.append("#")
                else:
                    cells.append(".")
            mini = "".join(cells)
            # Pegar el minimapa al inicio de la fila
            new = mini + "|" + screen[my][MAP_W + 1:]
            screen[my] = new

    def _dir_arrow(self):
        a = self.angle % (2 * math.pi)
        if a < math.pi / 4 or a >= 7 * math.pi / 4:
            return ">"
        if a < 3 * math.pi / 4:
            return "v"
        if a < 5 * math.pi / 4:
            return "<"
        return "^"


# --- Bucle principal -------------------------------------------------------
def show_intro():
    clear_screen()
    move_home()
    print(r"""
     ____   ___   ___  __  __        ____ _     ___
    |  _ \ / _ \ / _ \|  \/  |      / ___| |   |_ _|
    | | | | | | | | | | |\/| |_____| |   | |    | |
    | |_| | |_| | |_| | |  | |_____| |___| |___ | |
    |____/ \___/ \___/|_|  |_|       \____|_____|___|

        Un FPS estilo Doom en la terminal (raycasting)
    --------------------------------------------------------
      Movimiento : W / S         (avanzar / retroceder)
      Strafe     : A / D         (lados)
      Girar      : <-  ->        (flechas izquierda/derecha)
      Minimapa   : M
      Salir      : Q  o  ESC
    --------------------------------------------------------

      Consejo: usa una ventana de terminal de al menos
      95 columnas de ancho para verlo bien.
""")
    input("      Pulsa ENTER para empezar...")


def main():
    enable_ansi()
    show_intro()
    game = Raycaster()
    kb = Keyboard()
    clear_screen()
    hide_cursor()

    fps = 0.0
    try:
        while True:
            start = time.time()
            keys = kb.poll()
            if "quit" in keys:
                break
            game.update(keys)
            screen = game.render()

            move_home()
            hud = "  POS (%.1f,%.1f)  MIRADA %3d  FPS %2d   [WASD] mover  [<- ->] girar  [M] mapa  [Q] salir" % (
                game.px, game.py, int(math.degrees(game.angle) % 360), int(fps),
            )
            write("\n".join(screen) + "\n" + hud + "  \n")
            sys.stdout.flush()

            elapsed = time.time() - start
            if elapsed < FRAME_TIME:
                time.sleep(FRAME_TIME - elapsed)
            total = time.time() - start
            if total > 0:
                fps = 0.9 * fps + 0.1 * (1.0 / total)
    finally:
        kb.restore()
        show_cursor()
        clear_screen()
        move_home()
        print("Gracias por jugar a DOOM-CLI!")


if __name__ == "__main__":
    main()
