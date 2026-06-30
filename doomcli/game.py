# -*- coding: utf-8 -*-
"""Bucle principal, maquina de estados y modos de juego (campana / arcade)."""

import os
import json
import math
import time
import random

import numpy as np

from . import colors, framebuffer, hud, menus, level as level_mod
from .raycaster import Raycaster
from .sprites import build_sprite_table, draw_sprite
from .entities import (Player, Enemy, Item, Projectile, player_fire,
                       WEAPONS, ENEMY_DEF, SLOT_TO_WEAPON)
from .level import KEY_FOR_DOOR

WINDOWS = (os.name == "nt")
RESET = "\x1b[0m"
PROGRESS_FILE = os.path.join(os.path.dirname(os.path.dirname(__file__)),
                             "progress.json")

MOVE_SPEED = 3.2     # celdas/seg
ROT_SPEED = 2.6      # rad/seg
TARGET_FPS = 60

DIFFICULTIES = {
    "Facil":         dict(hp=0.7, dmg=0.6, ammo=70),
    "Normal":        dict(hp=1.0, dmg=1.0, ammo=50),
    "Ultraviolencia": dict(hp=1.4, dmg=1.5, ammo=40),
}


def _load_progress():
    try:
        with open(PROGRESS_FILE, "r", encoding="utf-8") as f:
            return json.load(f)
    except Exception:
        return {"arcade_unlocked": False, "arcade_best": 0}


def _save_progress(p):
    try:
        with open(PROGRESS_FILE, "w", encoding="utf-8") as f:
            json.dump(p, f)
    except Exception:
        pass


class LevelRuntime:
    """Estado mutable de un nivel en curso."""

    def __init__(self, lvl, player, difficulty):
        self.lvl = lvl
        self.world = lvl.world.copy()
        self.player = player
        player.x, player.y = lvl.start
        player.angle = lvl.start_angle
        player.keys = set()
        hpm = difficulty["hp"]
        self.enemies = [Enemy(t, x, y, hpm) for (t, x, y) in lvl.enemy_spawns]
        self.items = [Item(t, x, y) for (t, x, y) in lvl.item_spawns]
        self.projectiles = []
        self.exit_locked = lvl.exit_locked
        self.has_boss = any(e.type == "boss" for e in self.enemies)
        self.total = len(self.enemies)
        self.message = lvl.intro
        self.msg_t = 3.0
        self.dmg_mult = difficulty["dmg"]

    def kills(self):
        return self.total - sum(1 for e in self.enemies if e.alive)

    def set_msg(self, text, t=2.0):
        self.message = text
        self.msg_t = t


class Game:
    def __init__(self, term, raycaster, sprites, inp, warn=None):
        self.term = term
        self.rc = raycaster
        self.sprites = sprites
        self.inp = inp
        self.warn = warn
        self.W = raycaster.W
        self.H = raycaster.H
        self.progress = _load_progress()
        self.difficulty_name = "Normal"
        self._bg_cache = {}

    # ---- utilidades -----------------------------------------------------
    def background(self, theme_name):
        if theme_name not in self._bg_cache:
            theme = colors.get_theme(theme_name)
            self._bg_cache[theme_name] = colors.build_background(theme, self.H, self.W)
        return self._bg_cache[theme_name]

    def _drain_console(self):
        # con backend 'keyboard', vaciar el buffer de la consola para que las
        # teclas no se acumulen (no hacerlo con el fallback msvcrt)
        if WINDOWS and self.inp.name == "keyboard":
            import msvcrt
            while msvcrt.kbhit():
                msvcrt.getch()

    # ---- menus principales ---------------------------------------------
    def run(self):
        if self.warn:
            menus.message(["AVISO", "", self.warn], color="230;180;60")
        while True:
            opts = ["Jugar campana",
                    "Modo arcade" + ("" if self.progress.get("arcade_unlocked")
                                     else "  (bloqueado)"),
                    "Dificultad: " + self.difficulty_name,
                    "Controles",
                    "Salir"]
            c = menus.menu("", opts, subtitle="Un FPS estilo Doom en la terminal",
                           logo=True)
            if c in (-1, 4):
                break
            elif c == 0:
                self.play_campaign()
            elif c == 1:
                if self.progress.get("arcade_unlocked"):
                    self.play_arcade()
                else:
                    menus.message(["MODO ARCADE BLOQUEADO", "",
                                   "Completa la campana para desbloquearlo."],
                                  color="230;120;60")
            elif c == 2:
                self._choose_difficulty()
            elif c == 3:
                self._show_controls()

    def _choose_difficulty(self):
        names = list(DIFFICULTIES.keys())
        c = menus.menu("DIFICULTAD", names)
        if c >= 0:
            self.difficulty_name = names[c]

    def _show_controls(self):
        menus.message([
            "CONTROLES", "",
            "W / S        avanzar / retroceder",
            "A / D        moverse de lado (strafe)",
            "Flechas ← →  girar la camara",
            "ESPACIO/CTRL disparar",
            "1 2 3        cambiar de arma",
            "F / E        abrir puertas / usar",
            "TAB / M      minimapa",
            "P / ESC      pausa",
        ], color="200;200;220")

    # ---- modos ----------------------------------------------------------
    def play_campaign(self):
        diff = DIFFICULTIES[self.difficulty_name]
        player = Player(0, 0, 0)
        player.ammo["bullets"] = diff["ammo"]
        levels = level_mod.campaign()
        i = 0
        while i < len(levels):
            lvl = levels[i]
            menus.level_intro(lvl)
            self.term.write_frame("\x1b[2J")
            result = self.play_level(lvl, player, diff)
            if result == "quit":
                return
            if result == "dead":
                c = menus.menu("HAS MUERTO", ["Reintentar nivel",
                                             "Salir al menu"], )
                if c == 0:
                    player = Player(0, 0, 0)
                    player.ammo["bullets"] = diff["ammo"]
                    continue
                return
            i += 1
        # Victoria
        self.progress["arcade_unlocked"] = True
        _save_progress(self.progress)
        menus.message([
            "¡VICTORIA!", "",
            "Has purgado la guarida y derrotado al Cyberdemon.",
            "", "Se ha desbloqueado el MODO ARCADE.",
        ], color="120;230;120")

    def play_arcade(self):
        diff = DIFFICULTIES[self.difficulty_name]
        player = Player(0, 0, 0)
        player.ammo["bullets"] = diff["ammo"]
        player.owned["shotgun"] = True
        player.ammo["shells"] = 16
        rng = random.Random()
        wave = 1
        best = self.progress.get("arcade_best", 0)
        while True:
            lvl = level_mod.generate_arcade(wave, rng)
            self.term.write_frame("\x1b[2J")
            result = self.play_level(lvl, player, diff)
            if result == "quit":
                return
            if result == "dead":
                if wave - 1 > best:
                    self.progress["arcade_best"] = wave - 1
                    _save_progress(self.progress)
                menus.message(["HAS MUERTO", "",
                               "Llegaste a la oleada %d" % wave,
                               "Mejor marca: %d" % self.progress["arcade_best"]],
                              color="230;90;70")
                return
            # superviviente: curar un poco y siguiente oleada
            player.health = min(player.max_health, player.health + 20)
            wave += 1

    # ---- bucle de un nivel ---------------------------------------------
    def play_level(self, lvl, player, diff):
        rt = LevelRuntime(lvl, player, diff)
        bg = self.background(lvl.theme)
        show_map = True
        W, H = self.W, self.H
        plane_len = self.rc.plane_len
        # callback estable: appendea a la lista ACTUAL de rt cada vez
        spawn = lambda p: rt.projectiles.append(p)

        last = time.time()
        fps = 0.0
        frame_budget = 1.0 / TARGET_FPS

        while True:
            now = time.time()
            dt = now - last
            last = now
            if dt > 0.05:
                dt = 0.05

            held, pressed = self.inp.poll()
            self._drain_console()

            if "pause" in pressed:
                r = self._pause_menu()
                if r == "quit":
                    return "quit"
                if r == "restart":
                    return self.play_level(lvl, player, diff)
                last = time.time()
                self.term.write_frame("\x1b[2J")
                continue
            if "map" in pressed:
                show_map = not show_map
            for slot in (1, 2, 3):
                if ("weapon%d" % slot) in pressed:
                    player.select_slot(slot)
            if "use" in pressed:
                self._use(rt)

            # --- movimiento ---
            if "turn_left" in held:
                player.angle -= ROT_SPEED * dt
            if "turn_right" in held:
                player.angle += ROT_SPEED * dt
            ca, sa = math.cos(player.angle), math.sin(player.angle)
            mvx = mvy = 0.0
            if "forward" in held:
                mvx += ca; mvy += sa
            if "back" in held:
                mvx -= ca; mvy -= sa
            if "strafe_right" in held:
                mvx += -sa; mvy += ca
            if "strafe_left" in held:
                mvx += sa; mvy += -ca
            mag = math.hypot(mvx, mvy)
            if mag > 1e-6:
                mvx, mvy = mvx / mag, mvy / mag
                player.move(rt.world, mvx * MOVE_SPEED * dt, mvy * MOVE_SPEED * dt)
                player.bob += dt * 9.0

            # --- disparo ---
            if "fire" in held and player.can_fire():
                player_fire(player, rt.enemies, rt.world)

            # --- temporizadores jugador ---
            player.fire_cd = max(0.0, player.fire_cd - dt)
            player.muzzle = max(0.0, player.muzzle - dt)
            player.hurt = max(0.0, player.hurt - dt)

            # --- IA y proyectiles ---
            for e in rt.enemies:
                e.update(dt, player, rt.world, spawn)
            for pr in list(rt.projectiles):
                pr.update(dt, player, rt.world)
            rt.projectiles[:] = [p for p in rt.projectiles if p.alive]

            # --- items ---
            for it in rt.items:
                msg = it.try_pickup(player)
                if msg:
                    rt.set_msg(msg)

            # --- jefe / salida ---
            if rt.exit_locked and rt.has_boss and \
               not any(e.alive and e.type == "boss" for e in rt.enemies):
                rt.exit_locked = False
                rt.set_msg("¡El jefe ha caido! La salida se abre.", 3.0)

            # --- estado ---
            if not player.alive:
                return "dead"
            pcell = (int(player.x), int(player.y))
            if pcell in lvl.exits:
                if rt.exit_locked:
                    rt.set_msg("La salida esta sellada. Elimina al jefe.", 1.0)
                else:
                    return "complete"

            rt.msg_t = max(0.0, rt.msg_t - dt)
            if rt.msg_t <= 0:
                rt.message = ""

            # --- render ---
            fb = bg.copy()
            theme = colors.get_theme(lvl.theme)
            self.rc.render(fb, rt.world, theme, player.x, player.y, player.angle)
            self._draw_sprites(fb, rt, player, plane_len)
            hud.draw_weapon(fb, player, player.bob)
            hud.draw_crosshair(fb)
            if player.hurt > 0:
                t = min(0.5, player.hurt)
                red = np.array([130, 10, 10], dtype=np.float32)
                fb[:] = (fb * (1 - t) + red * t).astype(np.uint8)
            if show_map:
                hud.draw_minimap(fb, rt.world, player, rt.enemies)

            view = framebuffer.to_ansi_lines(fb)
            hud_lines = hud.status_lines(player, lvl, rt.message, W, fps,
                                         rt.kills(), rt.total)
            out = view + [RESET + hl + "\x1b[K" for hl in hud_lines]
            self.term.write_frame("\n".join(out))

            # --- pacing ---
            elapsed = time.time() - now
            if elapsed < frame_budget:
                time.sleep(frame_budget - elapsed)
            tot = time.time() - now
            if tot > 0:
                fps = 0.9 * fps + 0.1 * (1.0 / tot)

    # ---- helpers de nivel ----------------------------------------------
    def _draw_sprites(self, fb, rt, player, plane_len):
        items_sprites = []
        for e in rt.enemies:
            if e.alive:
                d = e.d
                items_sprites.append((e.x, e.y, e.type, d["scale"],
                                      d["float_h"], 1.0 if e.flash > 0 else 0.0))
        for it in rt.items:
            if it.active:
                items_sprites.append((it.x, it.y, it.type, 0.45, 0.12, 0.0))
        for pr in rt.projectiles:
            items_sprites.append((pr.x, pr.y, pr.kind, 0.4, 0.35, 0.0))

        # ordenar de lejos a cerca (algoritmo del pintor)
        items_sprites.sort(
            key=lambda s: (s[0] - player.x) ** 2 + (s[1] - player.y) ** 2,
            reverse=True)
        tex_table = self.sprites
        for (sx, sy, name, scale, fh, flash) in items_sprites:
            tex = tex_table.get(name)
            if tex is None:
                continue
            draw_sprite(fb, self.rc.zbuffer, self.W, self.H, plane_len,
                        player.x, player.y, player.angle,
                        sx, sy, tex, scale=scale, float_h=fh, flash=flash)

    def _use(self, rt):
        """Abre una puerta delante del jugador (si tiene la llave)."""
        p = rt.player
        for dist in (0.6, 1.0, 1.4):
            tx = p.x + math.cos(p.angle) * dist
            ty = p.y + math.sin(p.angle) * dist
            ix, iy = int(tx), int(ty)
            h, w = rt.world.shape
            if not (0 <= ix < w and 0 <= iy < h):
                continue
            v = rt.world[iy, ix]
            if v >= 10:
                need = KEY_FOR_DOOR.get(int(v))
                if need and need not in p.keys:
                    rt.set_msg("Necesitas la llave %s" % {
                        "red": "ROJA", "blue": "AZUL",
                        "yellow": "AMARILLA"}.get(need, need))
                    return
                rt.world[iy, ix] = 0
                rt.set_msg("Puerta abierta")
                return

    def _pause_menu(self):
        c = menus.menu("PAUSA", ["Continuar", "Reiniciar nivel",
                                 "Salir al menu"])
        if c in (-1, 0):
            return "resume"
        if c == 1:
            return "restart"
        return "quit"
