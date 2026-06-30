# -*- coding: utf-8 -*-
"""Arte de sprites (generado proceduralmente como bitmaps RGBA) y su dibujado
en el framebuffer con escala por distancia y oclusion mediante z-buffer."""

import math
import numpy as np


# ---------------------------------------------------------------------------
# Constructores de bitmaps (RGBA uint8; alpha 0 = transparente)
# ---------------------------------------------------------------------------
def _canvas(h, w):
    return np.zeros((h, w, 4), dtype=np.uint8)


def _ellipse(c, cy, cx, ry, rx, color):
    h, w = c.shape[:2]
    ys = np.arange(h)[:, None]
    xs = np.arange(w)[None, :]
    mask = ((ys - cy) / ry) ** 2 + ((xs - cx) / rx) ** 2 <= 1.0
    c[mask, 0:3] = color
    c[mask, 3] = 255


def _rect(c, y0, y1, x0, x1, color):
    c[y0:y1, x0:x1, 0:3] = color
    c[y0:y1, x0:x1, 3] = 255


def _tri_up(c, cy, cx, size, color):
    h, w = c.shape[:2]
    for i in range(size):
        y = cy - i
        if 0 <= y < h:
            half = max(1, (size - i) // 2)
            x0 = max(0, cx - half)
            x1 = min(w, cx + half + 1)
            c[y, x0:x1, 0:3] = color
            c[y, x0:x1, 3] = 255


def _imp():
    c = _canvas(30, 24)
    body = (150, 82, 40)
    dark = (96, 46, 18)
    _ellipse(c, 19, 12, 9, 7, body)              # torso
    _ellipse(c, 9, 12, 6, 6, body)               # cabeza
    _tri_up(c, 4, 7, 6, dark)                     # cuerno izq
    _tri_up(c, 4, 17, 6, dark)                    # cuerno der
    _ellipse(c, 9, 9, 1.6, 1.4, (250, 230, 40))  # ojo izq
    _ellipse(c, 9, 15, 1.6, 1.4, (250, 230, 40)) # ojo der
    _rect(c, 12, 14, 9, 16, (120, 20, 20))       # boca
    _rect(c, 18, 28, 3, 6, body)                 # brazo izq
    _rect(c, 18, 28, 18, 21, body)               # brazo der
    return c


def _pinky():
    c = _canvas(28, 30)
    body = (210, 120, 150)
    dark = (150, 70, 95)
    _ellipse(c, 17, 15, 10, 13, body)            # cuerpo ancho
    _ellipse(c, 9, 15, 7, 9, body)               # cabeza grande
    _rect(c, 9, 15, 6, 24, (90, 20, 30))         # boca enorme
    for x in range(7, 24, 3):                     # dientes
        _rect(c, 9, 12, x, x + 1, (240, 240, 230))
    _ellipse(c, 6, 10, 1.4, 1.2, (250, 240, 60)) # ojo izq
    _ellipse(c, 6, 20, 1.4, 1.2, (250, 240, 60)) # ojo der
    return c


def _caco():
    c = _canvas(32, 32)
    body = (170, 40, 35)
    dark = (110, 24, 22)
    _ellipse(c, 16, 16, 15, 15, body)            # esfera
    _tri_up(c, 3, 9, 5, dark)
    _tri_up(c, 3, 23, 5, dark)
    _ellipse(c, 14, 16, 6, 6, (240, 240, 245))   # ojo blanco
    _ellipse(c, 14, 16, 3.2, 3.2, (40, 90, 220)) # iris
    _ellipse(c, 14, 16, 1.4, 1.4, (10, 10, 10))  # pupila
    _rect(c, 24, 28, 8, 24, (230, 160, 40))      # boca brillante
    return c


def _boss():
    c = _canvas(60, 50)
    body = (120, 95, 80)
    dark = (70, 55, 45)
    metal = (90, 90, 100)
    _ellipse(c, 34, 25, 22, 18, body)            # torso enorme
    _ellipse(c, 13, 25, 11, 12, body)            # cabeza
    _tri_up(c, 2, 14, 9, dark)                    # cuernos grandes
    _tri_up(c, 2, 36, 9, dark)
    _ellipse(c, 13, 25, 3, 4, (255, 60, 30))     # ojo rojo brillante
    _rect(c, 18, 23, 16, 34, (40, 10, 10))       # boca
    _rect(c, 30, 56, 2, 12, metal)               # pierna/canon izq
    _rect(c, 30, 56, 38, 48, metal)              # canon derecho (arma)
    _rect(c, 24, 30, 40, 50, (60, 60, 70))       # hombro-canon
    return c


def _ball(color, glow):
    c = _canvas(14, 14)
    _ellipse(c, 7, 7, 6.5, 6.5, glow)
    _ellipse(c, 7, 7, 4, 4, color)
    _ellipse(c, 7, 7, 2, 2, (255, 255, 255))
    return c


def _rocket():
    c = _canvas(14, 14)
    _ellipse(c, 7, 7, 5, 5, (170, 170, 180))
    _ellipse(c, 9, 7, 4, 4, (240, 140, 30))      # cola de fuego
    _ellipse(c, 5, 7, 2.5, 2.5, (90, 90, 100))
    return c


def _medkit():
    c = _canvas(16, 16)
    _rect(c, 2, 14, 2, 14, (235, 235, 235))
    _rect(c, 6, 10, 4, 12, (210, 40, 40))        # cruz horizontal
    _rect(c, 4, 12, 6, 10, (210, 40, 40))        # cruz vertical
    return c


def _armor():
    c = _canvas(16, 16)
    pts = (40, 190, 90)
    _ellipse(c, 8, 8, 7, 6, pts)
    _rect(c, 3, 9, 6, 10, (20, 120, 60))
    return c


def _ammo():
    c = _canvas(14, 16)
    _rect(c, 4, 14, 1, 15, (170, 130, 40))
    _rect(c, 2, 6, 3, 13, (210, 180, 60))
    for x in range(3, 13, 3):
        _rect(c, 6, 12, x, x + 1, (90, 70, 20))
    return c


def _gun(barrel):
    c = _canvas(12, 18)
    _rect(c, 5, 9, 1, 13, (80, 82, 92))      # cuerpo
    _rect(c, 6, 8, 10, 17, barrel)           # canon
    _rect(c, 8, 12, 3, 6, (50, 35, 25))      # culata
    return c


def _key(color):
    c = _canvas(16, 12)
    _ellipse(c, 4, 6, 3.5, 3.5, color)
    _ellipse(c, 4, 6, 1.6, 1.6, (0, 0, 0))
    _rect(c, 7, 15, 5, 7, color)
    _rect(c, 12, 15, 5, 10, color)
    return c


def build_sprite_table():
    from .colors import KEY_COLORS
    t = {
        "imp": _imp(),
        "pinky": _pinky(),
        "caco": _caco(),
        "boss": _boss(),
        "fireball": _ball((240, 120, 20), (255, 200, 60)),
        "plasma": _ball((60, 120, 240), (140, 200, 255)),
        "rocket": _rocket(),
        "health": _medkit(),
        "armor": _armor(),
        "ammo": _ammo(),
        "shotgun": _gun((150, 150, 160)),
        "chaingun": _gun((120, 120, 90)),
    }
    for name, col in KEY_COLORS.items():
        t["key_" + name] = _key(tuple(int(v) for v in col))
    return t


# ---------------------------------------------------------------------------
# Dibujado
# ---------------------------------------------------------------------------
def draw_sprite(fb, zbuffer, W, H, plane_len, px, py, angle,
                sx, sy, tex, scale=0.9, float_h=0.0, flash=0.0):
    """Dibuja un sprite billboard. scale en alturas de celda; float_h eleva el
    sprite (celdas); flash (0..1) lo aclara hacia blanco (golpe)."""
    dirx, diry = math.cos(angle), math.sin(angle)
    planex = -math.sin(angle) * plane_len
    planey = math.cos(angle) * plane_len

    rx = sx - px
    ry = sy - py
    det = planex * diry - dirx * planey
    if abs(det) < 1e-9:
        return
    inv = 1.0 / det
    tx = inv * (diry * rx - dirx * ry)
    tz = inv * (-planey * rx + planex * ry)   # profundidad
    if tz <= 0.08:
        return

    th, tw = tex.shape[:2]
    screen_x = int((W / 2.0) * (1.0 + tx / tz))
    cell_px = H / tz
    sprite_h = cell_px * scale
    sprite_w = sprite_h * (tw / th)
    if sprite_h < 1 or sprite_w < 1:
        return

    floor_line = H / 2.0 + cell_px * 0.5
    end_y = floor_line - float_h * cell_px
    start_y = end_y - sprite_h

    x0 = int(screen_x - sprite_w / 2.0)
    x1 = int(screen_x + sprite_w / 2.0)
    y0 = int(start_y)
    y1 = int(end_y)

    cy0 = max(0, y0)
    cy1 = min(H, y1)
    if cy1 <= cy0:
        return

    ys = np.arange(cy0, cy1)
    tys = ((ys - y0) * th / sprite_h).astype(np.int64)
    np.clip(tys, 0, th - 1, out=tys)

    for x in range(max(0, x0), min(W, x1)):
        if tz >= zbuffer[x]:
            continue
        txi = int((x - x0) * tw / sprite_w)
        if txi < 0 or txi >= tw:
            continue
        col = tex[tys, txi, :]          # (n, 4)
        a = col[:, 3] > 0
        if not a.any():
            continue
        rgb = col[:, 0:3].astype(np.float32)
        if flash > 0:
            rgb = rgb * (1 - flash) + np.float32([255, 255, 255]) * flash
        # niebla por distancia (coherente con paredes)
        fog_t = min(0.8, tz / 18.0)
        rgb = rgb * (1 - fog_t) + np.float32([16, 12, 16]) * fog_t
        dest_rows = ys[a]
        fb[dest_rows, x] = rgb[a].astype(np.uint8)
