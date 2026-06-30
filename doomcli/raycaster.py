# -*- coding: utf-8 -*-
"""Raycaster vectorizado con numpy: dibuja las paredes en el framebuffer y
devuelve el z-buffer (distancia perpendicular por columna) para la oclusion de
sprites. Incluye un trazador de un solo rayo para IA (linea de vision) y para
los disparos hitscan del jugador."""

import math
import numpy as np

from . import colors


class Raycaster:
    def __init__(self, W, H, fov=1.05):
        self.W = W
        self.H = H
        self.fov = fov
        self.plane_len = math.tan(fov / 2.0)
        # camara_x en [-1, 1] por columna
        self.camera_x = (2.0 * (np.arange(W) + 0.5) / W - 1.0).astype(np.float64)
        self.zbuffer = np.full(W, 1e9, dtype=np.float64)
        # precalculo de la textura de ladrillo
        self._brick_rows = 6.0

    def render(self, fb, world, theme, px, py, angle):
        """Dibuja las paredes sobre fb (que ya trae cielo/suelo). Devuelve el
        z-buffer."""
        W, H = self.W, self.H
        dirx, diry = math.cos(angle), math.sin(angle)
        planex = -math.sin(angle) * self.plane_len
        planey = math.cos(angle) * self.plane_len

        cam = self.camera_x
        raydx = dirx + planex * cam
        raydy = diry + planey * cam

        h, w = world.shape
        mapx = np.floor(px).astype(np.int64)
        mapy = np.floor(py).astype(np.int64)
        mapx = np.full(W, mapx)
        mapy = np.full(W, mapy)

        with np.errstate(divide="ignore", invalid="ignore"):
            deltax = np.abs(1.0 / raydx)
            deltay = np.abs(1.0 / raydy)
        deltax[~np.isfinite(deltax)] = 1e30
        deltay[~np.isfinite(deltay)] = 1e30

        stepx = np.where(raydx < 0, -1, 1)
        stepy = np.where(raydy < 0, -1, 1)
        sidex = np.where(raydx < 0, (px - mapx) * deltax, (mapx + 1.0 - px) * deltax)
        sidey = np.where(raydy < 0, (py - mapy) * deltay, (mapy + 1.0 - py) * deltay)

        hit = np.zeros(W, dtype=bool)
        side = np.zeros(W, dtype=np.int8)
        mat = np.zeros(W, dtype=np.int16)

        for _ in range(96):
            active = ~hit
            if not active.any():
                break
            xcloser = sidex < sidey
            ax = active & xcloser
            ay = active & ~xcloser
            sidex[ax] += deltax[ax]
            mapx[ax] += stepx[ax]
            side[ax] = 0
            sidey[ay] += deltay[ay]
            mapy[ay] += stepy[ay]
            side[ay] = 1
            cx = np.clip(mapx, 0, w - 1)
            cy = np.clip(mapy, 0, h - 1)
            cell = world[cy, cx]
            newly = active & (cell > 0)
            mat[newly] = cell[newly]
            hit |= newly
            # rayos fuera de limites: marcar como golpe (pared exterior)
            oob = active & ((mapx < 0) | (mapx >= w) | (mapy < 0) | (mapy >= h))
            hit |= oob

        with np.errstate(divide="ignore", invalid="ignore"):
            perp = np.where(
                side == 0,
                (mapx - px + (1 - stepx) / 2.0) / raydx,
                (mapy - py + (1 - stepy) / 2.0) / raydy,
            )
        perp = np.abs(perp)
        perp[perp < 1e-4] = 1e-4
        self.zbuffer = perp

        # coordenada de textura horizontal (donde golpea en la cara)
        wallx = np.where(side == 0, py + perp * raydy, px + perp * raydx)
        wallx = wallx - np.floor(wallx)

        wall_palette = theme["walls"]
        fog = theme["fog"]
        door_color = theme["door"]
        half = H // 2

        line_h = (H / perp)
        for x in range(W):
            d = perp[x]
            lh = line_h[x]
            start_f = half - lh / 2.0
            start = int(start_f)
            end = int(half + lh / 2.0)
            ds = max(0, start)
            de = min(H, end)
            if de <= ds:
                continue

            m = mat[x]
            if m >= 10:               # puertas/llaves usan codigos >=10
                base = door_color.copy()
                if m == 11:
                    base = colors.KEY_COLORS["red"] * 0.7 + door_color * 0.3
                elif m == 12:
                    base = colors.KEY_COLORS["blue"] * 0.7 + door_color * 0.3
                elif m == 13:
                    base = colors.KEY_COLORS["yellow"] * 0.7 + door_color * 0.3
            else:
                base = wall_palette[(m - 1) % len(wall_palette)].copy()

            if side[x] == 1:
                base = base * 0.65     # sombreado de cara

            # niebla por distancia
            t = min(0.80, d / 22.0)
            base = base * (1 - t) + fog * t

            # textura de ladrillo (mortero vertical y horizontal)
            seg = de - ds
            ys = np.arange(ds, de)
            v = (ys - start_f) / lh           # 0..1 dentro de la pared
            shade = np.ones(seg, dtype=np.float32)
            mortar_h = (np.modf(v * self._brick_rows)[0] < 0.10)
            shade[mortar_h] *= 0.6
            # desplazar filas alternas para aspecto de ladrillo
            row_idx = np.floor(v * self._brick_rows).astype(int)
            wx = wallx[x]
            offset = np.where(row_idx % 2 == 0, 0.0, 0.5)
            mortar_v = (np.modf((wx + offset) * 4.0)[0] < 0.06)
            shade[mortar_v] *= 0.6
            # leve gradiente vertical
            shade *= (1.0 - 0.15 * v)

            col = (base[None, :] * shade[:, None])
            np.clip(col, 0, 255, out=col)
            fb[ds:de, x] = col.astype(np.uint8)

        return self.zbuffer


def cast_ray(world, px, py, angle, max_dist=64.0):
    """Traza un solo rayo y devuelve la distancia a la primera pared (DDA)."""
    dirx, diry = math.cos(angle), math.sin(angle)
    h, w = world.shape
    mapx, mapy = int(px), int(py)
    deltax = abs(1.0 / dirx) if dirx != 0 else 1e30
    deltay = abs(1.0 / diry) if diry != 0 else 1e30
    stepx = -1 if dirx < 0 else 1
    stepy = -1 if diry < 0 else 1
    sidex = (px - mapx) * deltax if dirx < 0 else (mapx + 1 - px) * deltax
    sidey = (py - mapy) * deltay if diry < 0 else (mapy + 1 - py) * deltay
    side = 0
    for _ in range(256):
        if sidex < sidey:
            sidex += deltax
            mapx += stepx
            side = 0
        else:
            sidey += deltay
            mapy += stepy
            side = 1
        if mapx < 0 or mapx >= w or mapy < 0 or mapy >= h:
            return max_dist
        if world[mapy, mapx] > 0:
            break
    if side == 0:
        dist = (mapx - px + (1 - stepx) / 2.0) / (dirx if dirx != 0 else 1e-9)
    else:
        dist = (mapy - py + (1 - stepy) / 2.0) / (diry if diry != 0 else 1e-9)
    return abs(dist)


def line_of_sight(world, x0, y0, x1, y1):
    """True si no hay pared entre (x0,y0) y (x1,y1)."""
    dx = x1 - x0
    dy = y1 - y0
    dist = math.hypot(dx, dy)
    if dist < 1e-6:
        return True
    ang = math.atan2(dy, dx)
    wall = cast_ray(world, x0, y0, ang, max_dist=dist + 1.0)
    return wall >= dist - 0.05
