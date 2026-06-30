# -*- coding: utf-8 -*-
"""Entrada de teclado.

Backend principal: libreria 'keyboard' -> lee el ESTADO REAL del hardware con
is_pressed(), asi que se pueden mantener varias teclas a la vez (WASD + flechas
+ disparo) sin que ninguna "se pegue" ni se bloquee por el auto-repeat del SO.

Fallback: 'msvcrt' (sin dependencias) con un decaimiento temporal para simular
teclas mantenidas. Menos fluido; se avisa al usuario.

La capa expone get_state() -> set de acciones activas este frame, y un set de
acciones "recien pulsadas" (flanco) para acciones de un solo disparo.
"""

import time

# Acciones del juego
ACTIONS = {
    "forward", "back", "strafe_left", "strafe_right",
    "turn_left", "turn_right", "fire", "use",
    "weapon1", "weapon2", "weapon3", "map", "pause", "quit",
}


class InputBackend:
    name = "base"

    def poll(self):
        """Devuelve (held, pressed): conjuntos de acciones mantenidas y de
        acciones recien pulsadas (flanco de bajada->subida)."""
        raise NotImplementedError

    def close(self):
        pass


class KeyboardBackend(InputBackend):
    name = "keyboard"

    # mapeo accion -> lista de teclas de la libreria keyboard
    KEYMAP = {
        "forward": ["w", "up"],
        "back": ["s", "down"],
        "strafe_left": ["a"],
        "strafe_right": ["d"],
        "turn_left": ["left"],
        "turn_right": ["right"],
        "fire": ["space", "ctrl"],
        "use": ["f", "e"],
        "weapon1": ["1"],
        "weapon2": ["2"],
        "weapon3": ["3"],
        "map": ["tab", "m"],
        "pause": ["p", "esc"],
    }

    def __init__(self):
        import keyboard  # puede lanzar ImportError / requerir permisos
        self.kb = keyboard
        self._prev = set()
        # forzar una lectura para detectar fallo de permisos pronto
        self.kb.is_pressed("space")

    def poll(self):
        held = set()
        ip = self.kb.is_pressed
        for action, keys in self.KEYMAP.items():
            for kname in keys:
                try:
                    if ip(kname):
                        held.add(action)
                        break
                except Exception:
                    pass
        pressed = held - self._prev
        self._prev = held
        return held, pressed

    def close(self):
        try:
            self.kb.unhook_all()
        except Exception:
            pass


class MsvcrtBackend(InputBackend):
    name = "msvcrt"
    HOLD = 0.13  # segundos que una tecla se considera "mantenida" tras verla

    KEYMAP = {
        "w": "forward", "s": "back", "a": "strafe_left", "d": "strafe_right",
        "f": "use", "e": "use",
        "1": "weapon1", "2": "weapon2", "3": "weapon3",
        "m": "map", "\t": "map", "p": "pause", "\x1b": "pause",
        " ": "fire",
    }
    # teclas extendidas (flechas) tras prefijo \x00/\xe0
    EXT = {"K": "turn_left", "M": "turn_right", "H": "forward", "P": "back"}

    def __init__(self):
        import msvcrt
        self.msvcrt = msvcrt
        self._last = {}     # accion -> timestamp
        self._prev = set()

    def poll(self):
        m = self.msvcrt
        now = time.time()
        while m.kbhit():
            ch = m.getch()
            if ch in (b"\x00", b"\xe0"):
                ch2 = m.getch().decode(errors="ignore")
                act = self.EXT.get(ch2)
                if act:
                    self._last[act] = now
                continue
            try:
                c = ch.decode(errors="ignore").lower()
            except Exception:
                continue
            act = self.KEYMAP.get(c)
            if act:
                self._last[act] = now
        held = {a for a, t in self._last.items() if now - t <= self.HOLD}
        pressed = held - self._prev
        self._prev = held
        return held, pressed


def create_input():
    """Crea el mejor backend disponible. Devuelve (backend, aviso_o_None)."""
    try:
        return KeyboardBackend(), None
    except Exception as e:
        try:
            return (MsvcrtBackend(),
                    "No se pudo usar 'keyboard' (%s). Movimiento menos fluido; "
                    "ejecuta con permisos para el modo suave." % type(e).__name__)
        except Exception as e2:
            raise RuntimeError("No hay backend de teclado disponible: %s" % e2)
