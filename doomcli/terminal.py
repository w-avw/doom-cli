# -*- coding: utf-8 -*-
"""Control de la terminal: pantalla alternativa, cursor, UTF-8, tamano y modo
de consola en Windows (desactiva eco y entrada por linea para que las teclas
no se impriman ni bloqueen)."""

import os
import sys
import shutil

WINDOWS = (os.name == "nt")

# Secuencias ANSI
ALT_SCREEN_ON = "\x1b[?1049h"
ALT_SCREEN_OFF = "\x1b[?1049l"
HIDE_CURSOR = "\x1b[?25l"
SHOW_CURSOR = "\x1b[?25h"
WRAP_OFF = "\x1b[?7l"
WRAP_ON = "\x1b[?7h"
RESET = "\x1b[0m"
HOME = "\x1b[H"
CLEAR = "\x1b[2J"


def _enable_windows_vt():
    """Activa el procesamiento de secuencias ANSI en la consola de Windows y
    desactiva eco / entrada por linea / quick-edit para el modo juego."""
    if not WINDOWS:
        return
    import ctypes
    from ctypes import wintypes

    k = ctypes.windll.kernel32
    STD_OUTPUT = -11
    STD_INPUT = -10
    ENABLE_VIRTUAL_TERMINAL_PROCESSING = 0x0004
    # flags de entrada que queremos QUITAR (mantenemos PROCESSED_INPUT para que
    # Ctrl+C siga funcionando y restaure la terminal con seguridad)
    ENABLE_ECHO_INPUT = 0x0004
    ENABLE_LINE_INPUT = 0x0002
    ENABLE_QUICK_EDIT_MODE = 0x0040
    ENABLE_EXTENDED_FLAGS = 0x0080

    hout = k.GetStdHandle(STD_OUTPUT)
    mode = wintypes.DWORD()
    if k.GetConsoleMode(hout, ctypes.byref(mode)):
        k.SetConsoleMode(hout, mode.value | ENABLE_VIRTUAL_TERMINAL_PROCESSING)

    hin = k.GetStdHandle(STD_INPUT)
    imode = wintypes.DWORD()
    if k.GetConsoleMode(hin, ctypes.byref(imode)):
        new = imode.value
        new &= ~(ENABLE_ECHO_INPUT | ENABLE_LINE_INPUT | ENABLE_QUICK_EDIT_MODE)
        new |= ENABLE_EXTENDED_FLAGS
        k.SetConsoleMode(hin, new)


def get_size():
    """Devuelve (columnas, filas) de la terminal."""
    try:
        sz = shutil.get_terminal_size()
        return sz.columns, sz.lines
    except Exception:
        return 100, 30


class Terminal:
    """Gestiona el estado de la terminal con init/restore garantizado."""

    def __init__(self):
        self._active = False

    def init(self):
        try:
            sys.stdout.reconfigure(encoding="utf-8", newline="")
        except Exception:
            pass
        if WINDOWS:
            os.system("")  # asegura modo ANSI
            _enable_windows_vt()
        sys.stdout.write(ALT_SCREEN_ON + HIDE_CURSOR + WRAP_OFF + CLEAR)
        sys.stdout.flush()
        self._active = True

    def restore(self):
        if not self._active:
            return
        sys.stdout.write(RESET + WRAP_ON + SHOW_CURSOR + ALT_SCREEN_OFF)
        sys.stdout.flush()
        self._active = False

    def write_frame(self, text):
        sys.stdout.write(HOME + text)
        sys.stdout.flush()

    def __enter__(self):
        self.init()
        return self

    def __exit__(self, *exc):
        self.restore()
        return False
