#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""DOOM-CLI : un FPS estilo Doom para la terminal.

Raycasting vectorizado con numpy, color RGB de 24 bits dibujado con medios
bloques (cada celda = 2 pixeles), enemigos con IA, 3 armas, 3 niveles (el 3o
con jefe) y un modo arcade rejugable.

Requisitos:  pip install -r requirements.txt   (numpy, keyboard)
Ejecutar:    python doom.py

Opciones:
    --width N    fuerza el ancho de render (columnas)
    --classic    lanza la version ASCII original (doom_classic_ascii.py)

Ver DOOM_SPEC.md para el diseno completo.
"""

import os
import sys
import traceback

# permitir ejecutar desde cualquier sitio
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

from doomcli.terminal import Terminal, get_size
from doomcli.raycaster import Raycaster
from doomcli.sprites import build_sprite_table
from doomcli.input import create_input
from doomcli.game import Game


def compute_size(force_w=None):
    cols, rows = get_size()
    hud_rows = 5
    view_rows = max(16, rows - hud_rows)
    view_rows = min(view_rows, 52)
    W = force_w or cols
    W = max(60, min(W, 200))
    H = view_rows * 2          # 2 pixeles por fila de texto
    return W, H


def main():
    args = sys.argv[1:]
    if "--classic" in args:
        import doom_classic_ascii
        doom_classic_ascii.main()
        return

    force_w = None
    if "--width" in args:
        try:
            force_w = int(args[args.index("--width") + 1])
        except Exception:
            pass

    W, H = compute_size(force_w)
    rc = Raycaster(W, H)
    sprites = build_sprite_table()
    inp, warn = create_input()

    term = Terminal()
    try:
        term.init()
        game = Game(term, rc, sprites, inp, warn)
        game.run()
    except KeyboardInterrupt:
        pass
    except Exception:
        term.restore()
        traceback.print_exc()
        return
    finally:
        try:
            inp.close()
        except Exception:
            pass
        term.restore()
    print("Gracias por jugar a DOOM-CLI!")


if __name__ == "__main__":
    main()
