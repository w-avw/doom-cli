# -*- coding: utf-8 -*-
"""Convierte un framebuffer RGB (numpy uint8, alto par) en texto ANSI usando
medios bloques superiores '▀': fg = pixel de arriba, bg = pixel de abajo, de
modo que cada celda de texto pinta 2 pixeles verticales con color RGB.

Optimizaciones clave (ver DOOM_SPEC.md §3.2):
  - run-length de color: solo se emite el escape SGR cuando el color cambia.
  - cache de cadenas de escape por color.
  - una sola cadena por frame.
"""

import numpy as np

BLOCK = "▀"  # ▀ medio bloque superior

_esc_cache = {}


def _esc(key):
    s = _esc_cache.get(key)
    if s is None:
        tr, tg, tb, br, bg, bb = key
        s = "\x1b[38;2;%d;%d;%d;48;2;%d;%d;%dm" % (tr, tg, tb, br, bg, bb)
        if len(_esc_cache) < 200000:
            _esc_cache[key] = s
    return s


def to_ansi_lines(fb):
    """fb: (H, W, 3) uint8 con H par. Devuelve lista de cadenas (una por fila
    de texto), ya con los escapes de color y los bloques."""
    H, W, _ = fb.shape
    top = fb[0::2]          # (rows, W, 3)
    bot = fb[1::2]          # (rows, W, 3)
    rows = top.shape[0]

    # clave combinada por celda (rows, W, 6) para detectar cambios de color
    comb = np.concatenate((top, bot), axis=2).astype(np.int16)  # (rows,W,6)
    if W > 1:
        changed = np.any(comb[:, 1:, :] != comb[:, :-1, :], axis=2)  # (rows,W-1)
    else:
        changed = np.zeros((rows, 0), dtype=bool)

    block = BLOCK
    lines = []
    for r in range(rows):
        crow = comb[r]
        chg = changed[r]
        parts = []
        append = parts.append
        last_key = None
        for x in range(W):
            if x == 0 or chg[x - 1]:
                c = crow[x]
                key = (int(c[0]), int(c[1]), int(c[2]),
                       int(c[3]), int(c[4]), int(c[5]))
                append(_esc(key))
            append(block)
        lines.append("".join(parts))
    return lines
