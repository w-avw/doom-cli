# -*- coding: utf-8 -*-
"""Paletas de color por tema de nivel y helpers de mezcla/niebla."""

import numpy as np


def rgb(r, g, b):
    return np.array([r, g, b], dtype=np.float32)


# Tema por nivel: colores de paredes (por material 1..4), cielo (top/bottom),
# suelo (lejos/cerca), niebla y acentos.
THEMES = {
    "steel": {
        "walls": [rgb(130, 142, 165), rgb(98, 112, 140), rgb(150, 152, 165),
                  rgb(86, 94, 112)],
        "sky_top": rgb(12, 15, 26), "sky_bot": rgb(40, 48, 72),
        "floor_far": rgb(26, 29, 38), "floor_near": rgb(66, 72, 86),
        "fog": rgb(16, 19, 30),
        "door": rgb(170, 135, 65),
    },
    "toxic": {
        "walls": [rgb(70, 100, 60), rgb(50, 80, 45), rgb(96, 120, 60),
                  rgb(40, 60, 35)],
        "sky_top": rgb(6, 14, 6), "sky_bot": rgb(20, 40, 18),
        "floor_far": rgb(14, 22, 12), "floor_near": rgb(38, 54, 30),
        "fog": rgb(10, 20, 8),
        "door": rgb(120, 150, 50),
    },
    "hell": {
        "walls": [rgb(130, 50, 40), rgb(90, 36, 30), rgb(150, 70, 45),
                  rgb(70, 28, 24)],
        "sky_top": rgb(20, 4, 4), "sky_bot": rgb(70, 16, 8),
        "floor_far": rgb(30, 8, 6), "floor_near": rgb(90, 30, 14),
        "fog": rgb(24, 6, 6),
        "door": rgb(180, 90, 40),
    },
}

# Colores de las llaves / puertas con llave
KEY_COLORS = {
    "red": rgb(220, 40, 40),
    "blue": rgb(60, 110, 230),
    "yellow": rgb(230, 210, 50),
}


def get_theme(name):
    return THEMES.get(name, THEMES["steel"])


def build_background(theme, H, W):
    """Construye el fondo (cielo + suelo) como array (H, W, 3) uint8."""
    bg = np.zeros((H, W, 3), dtype=np.float32)
    half = H // 2
    # Cielo: degradado vertical
    for y in range(half):
        t = y / max(1, half - 1)
        bg[y, :] = theme["sky_top"] * (1 - t) + theme["sky_bot"] * t
    # Suelo: degradado (cerca abajo mas claro)
    for y in range(half, H):
        t = (y - half) / max(1, H - half - 1)
        bg[y, :] = theme["floor_far"] * (1 - t) + theme["floor_near"] * t
    return bg.astype(np.uint8)


def apply_fog(color, dist, fog, fog_dist=16.0):
    """Mezcla color hacia la niebla segun distancia. color: (3,) float."""
    t = min(0.85, dist / fog_dist)
    return color * (1 - t) + fog * t
