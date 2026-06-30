# -*- coding: utf-8 -*-
"""Definicion y carga de niveles.

Leyenda del mapa (texto):
  #,1-4 = pared (material)      . o espacio = suelo
  P = inicio jugador            E = salida del nivel
  D = puerta normal             B = puerta llave azul   R = roja   Y = amarilla
  b = llave azul                r = llave roja          y = amarilla
  I = imp   K = pinky   C = cacodemon   X = JEFE
  h = vida  a = armadura  m = municion  s = escopeta  g = ametralladora

Codigos internos en world (numpy int16):
  0 = suelo, 1-4 = pared, 10 = puerta, 11/12/13 = puerta roja/azul/amarilla
"""

import random
import numpy as np

WALL_CHARS = {"#": 1, "1": 1, "2": 2, "3": 3, "4": 4}
DOOR_CHARS = {"D": 10, "R": 11, "B": 12, "Y": 13}
KEY_FOR_DOOR = {11: "red", 12: "blue", 13: "yellow"}
ENEMY_CHARS = {"I": "imp", "K": "pinky", "C": "caco", "X": "boss"}
ITEM_CHARS = {"h": "health", "a": "armor", "m": "ammo",
              "s": "shotgun", "g": "chaingun",
              "r": "key_red", "b": "key_blue", "y": "key_yellow"}


class Level:
    def __init__(self, name, world, start, start_angle, enemies, items,
                 exits, theme, objective, intro):
        self.name = name
        self.world = world            # numpy int16 (h, w)
        self.start = start            # (x, y)
        self.start_angle = start_angle
        self.enemy_spawns = enemies   # [(type, x, y)]
        self.item_spawns = items      # [(type, x, y)]
        self.exits = exits            # set de (ix, iy)
        self.theme = theme
        self.objective = objective    # 'exit' | 'key' | 'boss'
        self.intro = intro
        self.exit_locked = (objective == "boss")

    @property
    def w(self):
        return self.world.shape[1]

    @property
    def h(self):
        return self.world.shape[0]


def parse_level(name, text, theme, objective, intro, start_angle=0.0):
    rows = [r for r in text.strip("\n").split("\n")]
    width = max(len(r) for r in rows)
    rows = [r.ljust(width) for r in rows]
    h = len(rows)
    world = np.zeros((h, width), dtype=np.int16)
    start = (1.5, 1.5)
    enemies, items, exits = [], [], set()
    for y, row in enumerate(rows):
        for x, ch in enumerate(row):
            cx, cy = x + 0.5, y + 0.5
            if ch in WALL_CHARS:
                world[y, x] = WALL_CHARS[ch]
            elif ch in DOOR_CHARS:
                world[y, x] = DOOR_CHARS[ch]
            elif ch == "P":
                start = (cx, cy)
            elif ch == "E":
                exits.add((x, y))
            elif ch in ENEMY_CHARS:
                enemies.append((ENEMY_CHARS[ch], cx, cy))
            elif ch in ITEM_CHARS:
                items.append((ITEM_CHARS[ch], cx, cy))
    return Level(name, world, start, start_angle, enemies, items, exits,
                 theme, objective, intro)


# ---------------------------------------------------------------------------
# Los 3 niveles de la campana
# ---------------------------------------------------------------------------
L1 = """
############################
#P.........................#
#...##....##....##.....h...#
#...##....##....##.........#
#.........................s#
#....I.......I.......I.....#
#..........................#
#...##....##....##....##...#
#...##....##....##....##...#
#..........K...............#
#..........................#
#...##....##....##....##...#
#...##....##....##....##...#
#....m.....................#
#..........................#
#.......................E..#
#..........................#
############################
"""

L2 = """
############################
#P.........#..............b#
#..I.......#......C........#
#..........#...............#
#....C.....#......I........#
#..........B...............#
#..........#.......I.......#
#..g.......#...............#
#####.#####B#####.#####.####
#..........................#
#....I..........C..........#
#..........................#
#......#####B####....h.....#
#......#........#..........#
#..C...#...E....#....m.....#
#......#........#..........#
#......##########..........#
############################
"""

L3 = """
############################
#..........................#
#....##..............##....#
#..........................#
#....##..............##....#
#.....................h....#
#..........................#
#............X.............#
#..........................#
#....m.....................#
#..........................#
#....##..............##....#
#....##..............##....#
#.........................E#
#P.........................#
############################
"""


def campaign():
    return [
        parse_level("E1M1: Hangar", L1, "steel", "exit",
                    "HANGAR  -  Encuentra la salida. Cuidado con los imps."),
        parse_level("E1M2: Nucleo Toxico", L2, "toxic", "key",
                    "NUCLEO  -  Consigue la llave azul y llega a la salida."),
        parse_level("E1M3: Guarida", L3, "hell", "boss",
                    "GUARIDA  -  Mata al CYBERDEMON. Soltara la llave de salida."),
    ]


# ---------------------------------------------------------------------------
# Generador procedural para el modo arcade
# ---------------------------------------------------------------------------
def generate_arcade(wave, rng=None):
    """Genera un nivel procedural por habitaciones+pasillos. Dificultad crece
    con 'wave'."""
    rng = rng or random.Random()
    W, H = 36, 24
    grid = np.ones((H, W), dtype=np.int16)  # todo pared
    rooms = []
    attempts = 0
    target = 6 + wave // 2
    while len(rooms) < target and attempts < 80:
        attempts += 1
        rw = rng.randint(4, 8)
        rh = rng.randint(4, 6)
        rx = rng.randint(1, W - rw - 1)
        ry = rng.randint(1, H - rh - 1)
        grid[ry:ry + rh, rx:rx + rw] = 0
        rooms.append((rx + rw // 2, ry + rh // 2))

    # conectar centros consecutivos con pasillos en L
    for (x0, y0), (x1, y1) in zip(rooms, rooms[1:]):
        for x in range(min(x0, x1), max(x0, x1) + 1):
            grid[y0, x] = 0
        for y in range(min(y0, y1), max(y0, y1) + 1):
            grid[y, x1] = 0

    # material aleatorio para las paredes
    mat = rng.choice([1, 2, 3, 4])
    grid[grid == 1] = mat

    start = (rooms[0][0] + 0.5, rooms[0][1] + 0.5)
    exit_cell = (rooms[-1][0], rooms[-1][1])
    exits = {exit_cell}

    # enemigos: cantidad y dureza crecen con la oleada
    pool = ["imp", "pinky"]
    if wave >= 2:
        pool.append("caco")
    enemies = []
    n = 3 + wave * 2
    for _ in range(n):
        r = rng.choice(rooms[1:]) if len(rooms) > 1 else rooms[0]
        et = rng.choice(pool)
        enemies.append((et, r[0] + 0.5, r[1] + 0.5))
    if wave % 4 == 0:
        enemies.append(("boss", rooms[-1][0] + 0.5, rooms[-1][1] + 0.5))

    items = []
    for _ in range(2 + wave // 2):
        r = rng.choice(rooms)
        it = rng.choice(["health", "ammo", "ammo", "armor"])
        items.append((it, r[0] + 0.5, r[1] + 0.5))

    theme = rng.choice(["steel", "toxic", "hell"])
    lvl = Level("ARCADE oleada %d" % wave, grid, start, 0.0,
                enemies, items, exits, theme, "exit",
                "OLEADA %d  -  Sobrevive y llega a la salida." % wave)
    return lvl
