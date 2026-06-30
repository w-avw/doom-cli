# -*- coding: utf-8 -*-
"""HUD: arma en primer plano, mira, minimapa y barra de estado de texto."""

import math
import numpy as np

from .entities import WEAPONS

RESET = "\x1b[0m"


def _fillrect(fb, y0, y1, x0, x1, color):
    H, W = fb.shape[:2]
    y0 = max(0, y0); y1 = min(H, y1); x0 = max(0, x0); x1 = min(W, x1)
    if y1 > y0 and x1 > x0:
        fb[y0:y1, x0:x1] = color


def draw_weapon(fb, player, bob):
    """Dibuja un viewmodel sencillo del arma en la parte inferior central."""
    H, W = fb.shape[:2]
    cx = W // 2
    sway = int(math.sin(bob) * 2)
    base = H - 1
    metal = (70, 72, 82)
    dark = (40, 42, 50)
    light = (110, 112, 125)

    if player.weapon == "pistol":
        _fillrect(fb, base - 8, base, cx - 2 + sway, cx + 3 + sway, metal)
        _fillrect(fb, base - 14, base - 7, cx + 1 + sway, cx + 4 + sway, dark)
    elif player.weapon == "shotgun":
        _fillrect(fb, base - 6, base, cx - 4 + sway, cx + 5 + sway, metal)
        _fillrect(fb, base - 16, base - 5, cx + 1 + sway, cx + 4 + sway, light)
        _fillrect(fb, base - 16, base - 5, cx + 4 + sway, cx + 7 + sway, dark)
    else:  # chaingun
        _fillrect(fb, base - 7, base, cx - 5 + sway, cx + 6 + sway, metal)
        for off in (-3, 0, 3):
            _fillrect(fb, base - 17, base - 6, cx + off + sway, cx + off + 2 + sway, dark)

    # fogonazo
    if player.muzzle > 0:
        ys = np.arange(H); xs = np.arange(W)
        Y, X = np.meshgrid(ys, xs, indexing="ij")
        my = base - 17
        m = (Y - my) ** 2 + (X - (cx + sway)) ** 2 <= 5 ** 2
        fb[m] = (255, 230, 120)


def draw_crosshair(fb):
    H, W = fb.shape[:2]
    cy, cx = H // 2, W // 2
    c = (230, 230, 240)
    for d in (-3, -2, 2, 3):
        if 0 <= cx + d < W:
            fb[cy, cx + d] = c
        if 0 <= cy + d < H:
            fb[cy + d, cx] = c


def draw_minimap(fb, world, player, enemies, scale=2):
    """Minimapa en la esquina superior izquierda."""
    h, w = world.shape
    pad = 1
    for y in range(h):
        for x in range(w):
            v = world[y, x]
            if v == 0:
                color = (20, 22, 30)
            elif v >= 10:
                color = (150, 120, 50)
            else:
                color = (90, 95, 110)
            _fillrect(fb, pad + y * scale, pad + y * scale + scale,
                      pad + x * scale, pad + x * scale + scale, color)
    # enemigos
    for e in enemies:
        if not e.alive:
            continue
        ex = pad + int(e.x * scale); ey = pad + int(e.y * scale)
        col = (255, 80, 60) if e.type != "boss" else (255, 150, 30)
        _fillrect(fb, ey, ey + scale, ex, ex + scale, col)
    # jugador
    px = pad + int(player.x * scale); py = pad + int(player.y * scale)
    _fillrect(fb, py, py + scale, px, px + scale, (80, 220, 90))


def _bar(value, vmax, width):
    filled = int(round(width * max(0, value) / vmax))
    return "█" * filled + "·" * (width - filled)


def _hcolor(h):
    if h >= 66:
        return "\x1b[38;2;80;220;90m"
    if h >= 33:
        return "\x1b[38;2;230;190;60m"
    return "\x1b[38;2;230;70;60m"


def status_lines(player, level, message, width, fps=0, kills=0, total=0):
    """Devuelve lineas de texto (con color ANSI) para la barra de estado."""
    wd = WEAPONS[player.weapon]
    hc = _hcolor(player.health)
    sep = "\x1b[38;2;90;90;110m│" + RESET
    line1 = (
        " " + hc + "SALUD " + _bar(player.health, player.max_health, 10)
        + " %3d" % player.health + RESET + "  "
        + sep + " \x1b[38;2;120;160;240mARM %3d" % player.armor + RESET + "  "
        + sep + " \x1b[38;2;230;220;120m" + wd["label"].upper() + RESET + "  "
        + sep + " BALAS %d  CART %d" % (player.ammo["bullets"], player.ammo["shells"])
    )
    keys = ""
    for c, lab in (("red", "R"), ("blue", "A"), ("yellow", "M")):
        if c in player.keys:
            col = {"red": "230;60;60", "blue": "70;120;230",
                   "yellow": "230;210;60"}[c]
            keys += "\x1b[38;2;%sm%s" % (col, lab) + RESET + " "
    line2 = (
        " \x1b[38;2;160;160;180m" + level.name + RESET
        + "   bajas %d/%d" % (kills, total)
        + ("   LLAVES: " + keys if keys else "")
        + "   \x1b[38;2;100;100;120mFPS %2d" % int(fps) + RESET
    )
    line3 = " \x1b[38;2;240;240;160m" + (message or "") + RESET
    help4 = ("\x1b[38;2;90;90;110m WASD mover  ←→ girar  ESPACIO disparar  "
             "1/2/3 arma  F usar  TAB mapa  P pausa" + RESET)
    return [line1, line2, line3, help4]
