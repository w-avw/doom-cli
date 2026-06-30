# -*- coding: utf-8 -*-
"""Entidades del juego: jugador, armas (datos), enemigos, proyectiles e items,
y la logica de combate (hitscan del jugador, IA y ataques de enemigos)."""

import math
import random

from .raycaster import cast_ray, line_of_sight


# ---------------------------------------------------------------------------
# Armas (tabla de datos)
# ---------------------------------------------------------------------------
WEAPONS = {
    "pistol":   dict(label="Pistola",      ammo="bullets", damage=13,
                     cooldown=0.30, pellets=1, spread=0.02, slot=1),
    "shotgun":  dict(label="Escopeta",     ammo="shells",  damage=9,
                     cooldown=0.75, pellets=7, spread=0.13, slot=2),
    "chaingun": dict(label="Ametralladora", ammo="bullets", damage=9,
                     cooldown=0.09, pellets=1, spread=0.05, slot=3),
}
SLOT_TO_WEAPON = {1: "pistol", 2: "shotgun", 3: "chaingun"}


ENEMY_DEF = {
    "imp":   dict(hp=30,  speed=1.7, melee=False, rng=7.5,  cd=1.5, dmg=10,
                  proj="fireball", pspeed=5.5, scale=0.85, float_h=0.0,
                  splash=0.0, score=100, name="Imp"),
    "pinky": dict(hp=55,  speed=2.7, melee=True,  rng=1.3,  cd=0.9, dmg=15,
                  proj=None, pspeed=0, scale=0.8, float_h=0.0,
                  splash=0.0, score=150, name="Pinky"),
    "caco":  dict(hp=85,  speed=1.6, melee=False, rng=11.0, cd=1.7, dmg=14,
                  proj="plasma", pspeed=6.0, scale=1.05, float_h=0.45,
                  splash=0.0, score=250, name="Cacodemon"),
    "boss":  dict(hp=650, speed=1.4, melee=False, rng=22.0, cd=1.0, dmg=28,
                  proj="rocket", pspeed=6.5, scale=2.6, float_h=0.0,
                  splash=2.2, score=2000, name="Cyberdemon"),
}


def _blocked(world, x, y):
    ix, iy = int(x), int(y)
    h, w = world.shape
    if ix < 0 or iy < 0 or ix >= w or iy >= h:
        return True
    return world[iy, ix] != 0


def _try_move(world, x, y, dx, dy, r=0.25):
    nx = x + dx
    if not (_blocked(world, nx + r, y) or _blocked(world, nx - r, y)
            or _blocked(world, nx, y + r) or _blocked(world, nx, y - r)):
        x = nx
    ny = y + dy
    if not (_blocked(world, x, ny + r) or _blocked(world, x, ny - r)
            or _blocked(world, x + r, ny) or _blocked(world, x - r, ny)):
        y = ny
    return x, y


# ---------------------------------------------------------------------------
# Jugador
# ---------------------------------------------------------------------------
class Player:
    RADIUS = 0.25

    def __init__(self, x, y, angle):
        self.x = x
        self.y = y
        self.angle = angle
        self.health = 100
        self.max_health = 100
        self.armor = 0
        self.ammo = {"bullets": 50, "shells": 0}
        self.owned = {"pistol": True, "shotgun": False, "chaingun": False}
        self.weapon = "pistol"
        self.keys = set()
        self.alive = True
        self.fire_cd = 0.0
        self.muzzle = 0.0      # temporizador del fogonazo
        self.hurt = 0.0        # temporizador del tinte de dano
        self.bob = 0.0         # fase de balanceo

    def move(self, world, dx, dy):
        self.x, self.y = _try_move(world, self.x, self.y, dx, dy, self.RADIUS)

    def take_damage(self, dmg):
        if not self.alive:
            return
        absorbed = 0
        if self.armor > 0:
            absorbed = min(self.armor, int(dmg * 0.4))
            self.armor -= absorbed
        self.health -= (dmg - absorbed)
        self.hurt = 0.35
        if self.health <= 0:
            self.health = 0
            self.alive = False

    def can_fire(self):
        wd = WEAPONS[self.weapon]
        return self.fire_cd <= 0 and self.ammo[wd["ammo"]] > 0

    def select_slot(self, slot):
        wname = SLOT_TO_WEAPON.get(slot)
        if wname and self.owned.get(wname):
            self.weapon = wname
            return True
        return False


# ---------------------------------------------------------------------------
# Enemigos
# ---------------------------------------------------------------------------
class Enemy:
    RADIUS = 0.3

    def __init__(self, etype, x, y, hp_mult=1.0):
        d = ENEMY_DEF[etype]
        self.type = etype
        self.d = d
        self.x = x
        self.y = y
        self.hp = d["hp"] * hp_mult
        self.alive = True
        self.awake = False
        self.cd = random.uniform(0, d["cd"])
        self.flash = 0.0
        self.anim = 0.0

    def take_damage(self, dmg):
        self.hp -= dmg
        self.flash = 0.12
        self.awake = True
        if self.hp <= 0:
            self.alive = False

    def update(self, dt, player, world, spawn_proj):
        if not self.alive:
            return
        self.flash = max(0.0, self.flash - dt)
        self.cd = max(0.0, self.cd - dt)
        self.anim += dt
        dx = player.x - self.x
        dy = player.y - self.y
        dist = math.hypot(dx, dy)

        if not self.awake:
            if dist < 16 and line_of_sight(world, self.x, self.y, player.x, player.y):
                self.awake = True
            else:
                return

        d = self.d
        if dist > 0.001:
            ux, uy = dx / dist, dy / dist
        else:
            ux, uy = 0, 0

        in_range = dist <= d["rng"]
        has_los = line_of_sight(world, self.x, self.y, player.x, player.y)

        # Atacar
        if in_range and has_los and self.cd <= 0:
            if d["melee"]:
                if dist <= d["rng"]:
                    player.take_damage(d["dmg"])
            else:
                ang = math.atan2(dy, dx)
                spawn_proj(Projectile(
                    self.x + ux * 0.6, self.y + uy * 0.6,
                    math.cos(ang) * d["pspeed"], math.sin(ang) * d["pspeed"],
                    d["dmg"], d["proj"], splash=d["splash"]))
            self.cd = d["cd"]

        # Moverse hacia el jugador (manteniendo algo de distancia si es a distancia)
        keep = 0.0 if d["melee"] else d["rng"] * 0.55
        if dist > keep:
            spd = d["speed"] * dt
            self.x, self.y = _try_move(world, self.x, self.y,
                                       ux * spd, uy * spd, self.RADIUS)


# ---------------------------------------------------------------------------
# Proyectiles
# ---------------------------------------------------------------------------
class Projectile:
    def __init__(self, x, y, vx, vy, dmg, kind, splash=0.0):
        self.x = x
        self.y = y
        self.vx = vx
        self.vy = vy
        self.dmg = dmg
        self.kind = kind
        self.splash = splash
        self.alive = True

    def update(self, dt, player, world):
        self.x += self.vx * dt
        self.y += self.vy * dt
        # Choque con jugador
        if math.hypot(player.x - self.x, player.y - self.y) < 0.45:
            player.take_damage(self.dmg)
            self._explode(player)
            return
        # Choque con pared
        if _blocked(world, self.x, self.y):
            self._explode(player)

    def _explode(self, player):
        self.alive = False
        if self.splash > 0:
            d = math.hypot(player.x - self.x, player.y - self.y)
            if 0 < d <= self.splash:
                player.take_damage(int(self.dmg * (1 - d / self.splash) * 0.7))


# ---------------------------------------------------------------------------
# Items / pickups
# ---------------------------------------------------------------------------
class Item:
    def __init__(self, itype, x, y):
        self.type = itype
        self.x = x
        self.y = y
        self.active = True

    def try_pickup(self, player):
        if not self.active:
            return None
        if math.hypot(player.x - self.x, player.y - self.y) > 0.6:
            return None
        msg = self._apply(player)
        if msg is not None:
            self.active = False
        return msg

    def _apply(self, p):
        t = self.type
        if t == "health":
            if p.health >= p.max_health:
                return None
            p.health = min(p.max_health, p.health + 25)
            return "Botiquin +25"
        if t == "armor":
            p.armor = min(200, p.armor + 50)
            return "Armadura +50"
        if t == "ammo":
            p.ammo["bullets"] += 20
            p.ammo["shells"] += 4
            return "Municion"
        if t == "shotgun":
            p.owned["shotgun"] = True
            p.ammo["shells"] += 8
            p.weapon = "shotgun"
            return "Has cogido la ESCOPETA!"
        if t == "chaingun":
            p.owned["chaingun"] = True
            p.ammo["bullets"] += 40
            p.weapon = "chaingun"
            return "Has cogido la AMETRALLADORA!"
        if t.startswith("key_"):
            color = t.split("_", 1)[1]
            p.keys.add(color)
            return "Llave %s obtenida" % {"red": "ROJA", "blue": "AZUL",
                                          "yellow": "AMARILLA"}.get(color, color)
        return None


# ---------------------------------------------------------------------------
# Combate del jugador (hitscan)
# ---------------------------------------------------------------------------
def player_fire(player, enemies, world):
    """Dispara el arma actual. Devuelve lista de enemigos golpeados."""
    wd = WEAPONS[player.weapon]
    player.ammo[wd["ammo"]] -= 1
    player.fire_cd = wd["cooldown"]
    player.muzzle = 0.08
    hits = []
    for _ in range(wd["pellets"]):
        ang = player.angle + random.uniform(-wd["spread"], wd["spread"])
        target = _hitscan(player, ang, enemies, world)
        if target is not None:
            target.take_damage(wd["damage"])
            hits.append(target)
    return hits


def _hitscan(player, ang, enemies, world):
    """Encuentra el primer enemigo a lo largo del rayo, antes de la pared."""
    wall = cast_ray(world, player.x, player.y, ang, max_dist=64.0)
    dx, dy = math.cos(ang), math.sin(ang)
    best = None
    best_t = wall
    for e in enemies:
        if not e.alive:
            continue
        ex = e.x - player.x
        ey = e.y - player.y
        t = ex * dx + ey * dy          # proyeccion sobre el rayo
        if t <= 0 or t > best_t:
            continue
        perp = abs(ex * dy - ey * dx)  # distancia perpendicular al rayo
        if perp <= e.RADIUS + 0.15:
            best = e
            best_t = t
    return best
