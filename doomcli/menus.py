# -*- coding: utf-8 -*-
"""Pantallas estaticas: menu principal, pausa, game over, victoria, intro de
nivel. Navegacion con flechas/W-S + Enter."""

import os
import sys

WINDOWS = (os.name == "nt")

RESET = "\x1b[0m"
CLEAR = "\x1b[2J\x1b[H"

LOGO = [
    "  ____   ___   ___  __  __        ____ _     ___ ",
    " |  _ \\ / _ \\ / _ \\|  \\/  |      / ___| |   |_ _|",
    " | | | | | | | | | | |\\/| |_____| |   | |    | | ",
    " | |_| | |_| | |_| | |  | |_____| |___| |___ | | ",
    " |____/ \\___/ \\___/|_|  |_|       \\____|_____|___|",
]


def _read_key():
    """Lee una tecla y la normaliza a: up/down/left/right/enter/esc/<char>."""
    if WINDOWS:
        import msvcrt
        ch = msvcrt.getwch()
        if ch in ("\x00", "\xe0"):
            ch2 = msvcrt.getwch()
            return {"H": "up", "P": "down", "K": "left", "M": "right"}.get(ch2, "")
        if ch in ("\r", "\n"):
            return "enter"
        if ch == "\x1b":
            return "esc"
        return ch.lower()
    else:
        line = sys.stdin.readline().strip().lower()
        return line[:1] if line else "enter"


def _size():
    try:
        import shutil
        s = shutil.get_terminal_size()
        return s.columns, s.lines
    except Exception:
        return 80, 24


def _center(text, width):
    pad = max(0, (width - _visible_len(text)) // 2)
    return " " * pad + text


def _visible_len(s):
    # longitud ignorando secuencias ANSI
    out = 0
    i = 0
    while i < len(s):
        if s[i] == "\x1b":
            j = s.find("m", i)
            if j == -1:
                break
            i = j + 1
        else:
            out += 1
            i += 1
    return out


def _draw(lines, color_title=True):
    w, h = _size()
    buf = [CLEAR]
    top = max(0, (h - len(lines)) // 2)
    buf.append("\n" * top)
    for ln in lines:
        buf.append(_center(ln, w) + "\n")
    sys.stdout.write("".join(buf))
    sys.stdout.flush()


def menu(title, options, subtitle="", logo=False):
    """Menu vertical. Devuelve indice elegido o -1 si ESC."""
    idx = 0
    while True:
        lines = []
        if logo:
            lines += ["\x1b[38;2;200;60;40m" + l + RESET for l in LOGO]
            lines.append("")
        if title:
            lines.append("\x1b[1;38;2;230;230;240m" + title + RESET)
        if subtitle:
            lines.append("\x1b[38;2;150;150;170m" + subtitle + RESET)
        lines.append("")
        for i, opt in enumerate(options):
            if i == idx:
                lines.append("\x1b[1;38;2;255;220;120m  ▶ " + opt + " ◀" + RESET)
            else:
                lines.append("\x1b[38;2;170;170;185m    " + opt + RESET)
        lines.append("")
        lines.append("\x1b[38;2;100;100;120m  ↑/↓ mover · Enter elegir · Esc atras" + RESET)
        _draw(lines)

        k = _read_key()
        if k in ("up", "w"):
            idx = (idx - 1) % len(options)
        elif k in ("down", "s"):
            idx = (idx + 1) % len(options)
        elif k == "enter":
            return idx
        elif k == "esc":
            return -1
        elif k.isdigit():
            n = int(k) - 1
            if 0 <= n < len(options):
                return n


def message(lines, color="230;230;240", wait=True):
    out = []
    for ln in lines:
        out.append("\x1b[38;2;%sm%s%s" % (color, ln, RESET))
    out.append("")
    out.append("\x1b[38;2;120;120;140m[ pulsa una tecla ]" + RESET)
    _draw(out)
    if wait:
        _read_key()


def level_intro(level):
    lines = [
        "\x1b[1;38;2;255;220;120m" + level.name + RESET,
        "",
        "\x1b[38;2;200;200;210m" + level.intro + RESET,
    ]
    message(lines, wait=True)
