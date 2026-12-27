"""Animace a sprity: Animation, Sprite, Creature (Player, Fly, Grub) a PowerUp."""
import math
import pygame


class Animation:
    """Sled obrázků, každý se zobrazuje určitou dobu (v milisekundách)."""

    def __init__(self, frames=None, total_duration=0):
        self.frames = frames if frames is not None else []   # dvojice (obrázek, čas konce)
        self.total_duration = total_duration
        self.start()

    def clone(self):
        """Nová animace se sdílenými obrázky, ale vlastním časováním."""
        return Animation(self.frames, self.total_duration)

    def add_frame(self, image, duration):
        self.total_duration += duration
        self.frames.append((image, self.total_duration))

    def start(self):
        self.anim_time = 0
        self.curr_frame = 0

    def update(self, elapsed):
        if len(self.frames) > 1:
            self.anim_time += elapsed
            if self.anim_time >= self.total_duration:
                self.anim_time %= self.total_duration
                self.curr_frame = 0
            while self.anim_time > self.frames[self.curr_frame][1]:
                self.curr_frame += 1

    def get_image(self):
        return self.frames[self.curr_frame][0] if self.frames else None


class Sprite:
    """Obrázek (animace) s polohou a rychlostí. Rychlost je v pixelech za milisekundu."""

    def __init__(self, anim):
        self.anim = anim
        self.x = 0.0
        self.y = 0.0
        self.dx = 0.0
        self.dy = 0.0
        # kolizní obdélník může být užší než obrázek: o kolik pixelů je zúžený zleva a zprava
        # (x je levý okraj kolizního obdélníku, obrázek se kreslí o hit_left vlevo)
        self.hit_left = 0
        self.hit_right = 0

    def update(self, elapsed):
        self.x += self.dx * elapsed
        self.y += self.dy * elapsed
        self.anim.update(elapsed)

    def set_x(self, x):
        self.x = x

    def set_y(self, y):
        self.y = y

    @property
    def width(self):
        """Šířka kolizního obdélníku (obrázek bez okrajů hit_left a hit_right)."""
        return self.anim.get_image().get_width() - self.hit_left - self.hit_right

    @property
    def height(self):
        return self.anim.get_image().get_height()

    def get_image(self):
        return self.anim.get_image()

    def clone(self):
        return type(self)(self.anim.clone())


class PowerUp(Sprite):
    """Věci k sebrání. Rozlišují se jen třídou: Star, Music, Goal."""


class Star(PowerUp):
    pass


class Stalactite(Sprite):
    """Krápník: visí ze stropu, když pod něj lišák vejde, zatřese se a spadne."""
    HANGING, SHAKING, FALLING = 0, 1, 2
    SHAKE_MS = 450

    def __init__(self, anim):
        super().__init__(anim)
        self.mode = self.HANGING
        self.timer = 0
        self.base_x = None
        self.hit_left = self.hit_right = 6

    def update(self, elapsed):
        super().update(elapsed)
        if self.base_x is None:
            self.base_x = self.x
        if self.mode == self.SHAKING:
            self.timer += elapsed
            self.x = self.base_x + (2 if (self.timer // 40) % 2 else -2)
            if self.timer >= self.SHAKE_MS:
                self.x = self.base_x
                self.mode = self.FALLING


class Checkpoint(Sprite):
    """Praporek: po dotyku se vztyčí a po smrti se lišák objeví u něj."""

    def __init__(self, anim_off, anim_on):
        super().__init__(anim_off)
        self.anim_off, self.anim_on = anim_off, anim_on
        self.active = False

    def clone(self):
        return Checkpoint(self.anim_off.clone(), self.anim_on.clone())

    def activate(self):
        self.active = True
        self.anim = self.anim_on


class Skull(Sprite):
    """Lebka: stojí na místě, při dotyku vezme lišákovi život. Nepřátel si nevšímá."""
    HIT_INSET = 6                 # kolize o kousek menší než obrázek (férovější)

    def __init__(self, anim):
        super().__init__(anim)
        self.hit_left = self.hit_right = self.HIT_INSET


class Music(PowerUp):
    pass


class Goal(PowerUp):
    pass


class Firefly(PowerUp):
    """Světluška: po sebrání na chvíli zvětší světlo kolem postavy (v tmavé úrovni)."""


class Friend(Goal):
    """Ztracený kamarád (ovčák) na konci úrovně: smutně sedí, po nalezení radostně skáče."""

    def __init__(self, anim, happy=None):
        super().__init__(anim)
        self.happy = happy

    def clone(self):
        f = Friend(self.anim.clone(), self.happy.clone() if self.happy else None)
        f.hit_left, f.hit_right = self.hit_left, self.hit_right
        return f

    def celebrate(self):
        if self.happy is not None:
            self.anim = self.happy
            self.anim.start()


class Companion:
    """Parťák, který běží za lišákem po jeho stopě (se zpožděním). Nemá kolize a nemůže umřít."""
    DELAY = 22                 # o kolik snímků (asi 1/3 s) jde pozadu
    SIT_AFTER = 700            # po jak dlouhém stání si sedne (ms)
    GAP = 56                   # nejmenší odstup od lišáka (px)

    def __init__(self, walk_left, walk_right, sit_left, sit_right, jump_left, jump_right):
        self.walk = (walk_left, walk_right)
        self.sit = (sit_left, sit_right)
        self.jump = (jump_left, jump_right)
        self.trail = []
        self.cx = self.feet = 0.0
        self.facing_left = False
        self.idle = 0
        self.airborne = False
        self.anim = walk_right

    def snap(self, player, behind=60):
        """Postaví se hned vedle lišáka (start úrovně, návrat po smrti)."""
        self.trail = []
        self.cx = player.x + player.width / 2 - behind
        self.feet = player.y + player.height
        self.idle = self.SIT_AFTER

    def update(self, player, elapsed, on_ground):
        self.trail.append((player.x + player.width / 2, player.y + player.height, on_ground))
        if len(self.trail) <= self.DELAY:
            return
        tx, tfeet, grounded = self.trail.pop(0)
        pc = player.x + player.width / 2
        if abs(pc - tx) < self.GAP:             # nelézt lišákovi do zad: drží odstup
            tx = pc - self.GAP if self.cx <= pc else pc + self.GAP
        dx = tx - self.cx
        if abs(dx) > 0.5:
            self.facing_left = dx < 0
        moving = abs(dx) > 0.5
        self.cx, self.feet, self.airborne = tx, tfeet, not grounded
        self.idle = 0 if moving or self.airborne else self.idle + elapsed
        side = 0 if self.facing_left else 1
        if self.airborne:
            anim = self.jump[side]
        elif self.idle >= self.SIT_AFTER:
            anim = self.sit[side]
        else:
            anim = self.walk[side]
        if anim is not self.anim:
            self.anim = anim
            anim.start()
        elif moving:
            anim.update(elapsed)

    def get_image(self):
        return self.anim.get_image()

    def get_pos(self):
        img = self.get_image()
        return self.cx - img.get_width() / 2, self.feet - img.get_height()


class Key(PowerUp):
    """Klíč: otevře jedny zamčené dveře (dlaždice N)."""


class Creature(Sprite):
    """Tvor se čtyřmi animacemi (doleva, doprava, mrtvý doleva, mrtvý doprava)."""

    DIE_TIME = 1000                         # jak dlouho trvá umírání (ms)
    STATE_NORMAL, STATE_DYING, STATE_DEAD = 0, 1, 2

    def __init__(self, left, right, dead_left, dead_right):
        super().__init__(right)
        self.left, self.right = left, right
        self.dead_left, self.dead_right = dead_left, dead_right
        self.state = self.STATE_NORMAL
        self.state_time = 0

    def clone(self):
        return type(self)(self.left.clone(), self.right.clone(),
                          self.dead_left.clone(), self.dead_right.clone())

    def get_max_speed(self):
        return 0.0

    def wake_up(self):
        """Tvor se rozběhne, až se objeví na obrazovce."""
        if self.state == self.STATE_NORMAL and self.dx == 0:
            self.dx = -self.get_max_speed()

    def set_state(self, state):
        if self.state != state:
            self.state = state
            self.state_time = 0
            if state == self.STATE_DYING:
                self.dx = 0
                self.dy = 0

    def is_alive(self):
        return self.state == self.STATE_NORMAL

    def is_flying(self):
        return False

    def collide_horizontal(self):
        self.dx = -self.dx          # naražený tvor se otočí

    def collide_vertical(self):
        self.dy = 0

    def update(self, elapsed):
        """Jen vybere správnou animaci; pohyb řeší GameManager (kolize s dlaždicemi)."""
        new_anim = self.anim
        if self.dx < 0:
            new_anim = self.left
        elif self.dx > 0:
            new_anim = self.right
        if self.state == self.STATE_DYING and new_anim is self.left:
            new_anim = self.dead_left
        elif self.state == self.STATE_DYING and new_anim is self.right:
            new_anim = self.dead_right

        if self.anim is not new_anim:
            self.anim = new_anim
            self.anim.start()
        else:
            self.anim.update(elapsed)

        self.state_time += elapsed
        if self.state == self.STATE_DYING and self.state_time >= self.DIE_TIME:
            self.set_state(self.STATE_DEAD)


class Fly(Creature):
    def get_max_speed(self):
        return 0.2

    def is_flying(self):
        return self.is_alive()          # mrtvá moucha padá


class Grub(Creature):
    def get_max_speed(self):
        return 0.05


class Eagle(Creature):
    """Orel: krouží vysoko tam a zpět; když je postava pod ním, vrhne se na ni střemhlav,
    pak vystoupá zpátky a chvíli si odpočine."""
    PATROL, DIVE, RETURN, WARN = 0, 1, 2, 3
    PATROL_SPEED = 0.12
    DIVE_SPEED = 0.30
    RETURN_SPEED = 0.16
    PATROL_RANGE = 6 * 64           # jak daleko od startu krouží (px)
    COOLDOWN = 3000                 # pauza po útoku (ms)
    DIVE_TIME = 1600                # nejdéle trvající střemhlavý let (ms)
    WARN_TIME = 600                 # varování před útokem: zastaví se a třese (ms)

    def __init__(self, left, right, dead_left, dead_right, dive_left=None, dive_right=None):
        super().__init__(left, right, dead_left, dead_right)
        self.dive_left, self.dive_right = dive_left or left, dive_right or right
        self.mode = self.PATROL
        self.home = None
        self.cooldown = 0
        self.timer = 0
        self.facing_left = True
        self.hit_left = self.hit_right = 10
        self.target = None
        self.base_x = 0

    def clone(self):
        e = Eagle(self.left.clone(), self.right.clone(), self.dead_left.clone(), self.dead_right.clone(),
                  self.dive_left.clone(), self.dive_right.clone())
        return e

    def is_flying(self):
        return self.is_alive()          # mrtvý orel padá

    def get_max_speed(self):
        return self.PATROL_SPEED

    def wake_up(self):
        if self.state == self.STATE_NORMAL and self.mode == self.PATROL and self.dx == 0:
            self.dx = -self.PATROL_SPEED

    def can_dive(self):
        return self.is_alive() and self.mode == self.PATROL and self.cooldown <= 0

    def start_dive(self, tx, ty):
        """Uvidí postavu v bodě (tx, ty): nejdřív varování (zastaví se a třese), pak útok tam,
        kde postava byla, když ji uviděl. Kdo se mezitím pohne, uteče."""
        self.mode, self.timer = self.WARN, 0
        self.target = (tx, ty)
        self.dx = self.dy = 0
        self.base_x = self.x

    def _dive(self):
        tx, ty = self.target
        cx, cy = self.x + self.width / 2, self.y + self.height / 2
        dist = max(1.0, ((tx - cx) ** 2 + (ty - cy) ** 2) ** 0.5)
        self.dx = (tx - cx) / dist * self.DIVE_SPEED
        self.dy = (ty - cy) / dist * self.DIVE_SPEED
        self.mode, self.timer = self.DIVE, 0

    def end_dive(self):
        self.mode = self.RETURN

    def collide_horizontal(self):
        if self.mode == self.DIVE:
            self.end_dive()
        else:
            self.dx = -self.dx

    def collide_vertical(self):
        if self.mode == self.DIVE:
            self.end_dive()
        self.dy = 0

    def update(self, elapsed):
        if self.home is None:
            self.home = (self.x, self.y)
        self.cooldown -= elapsed
        if self.state == self.STATE_NORMAL:
            hx, hy = self.home
            if self.mode == self.PATROL:
                self.dy = 0
                if abs(self.x - hx) > self.PATROL_RANGE and (self.x - hx) * self.dx > 0:
                    self.dx = -self.dx
            elif self.mode == self.WARN:
                self.timer += elapsed
                self.dx = self.dy = 0
                self.x = self.base_x + (3 if (self.timer // 50) % 2 else -3)   # zatřese se
                if self.timer >= self.WARN_TIME:
                    self.x = self.base_x
                    self._dive()
            elif self.mode == self.DIVE:
                self.timer += elapsed
                if self.timer > self.DIVE_TIME:
                    self.end_dive()
            if self.mode == self.RETURN:
                self.dy = -self.RETURN_SPEED
                self.dx = 0.08 if hx > self.x + 4 else -0.08 if hx < self.x - 4 else 0
                if self.y <= hy:
                    self.y, self.dy = hy, 0
                    self.mode, self.cooldown = self.PATROL, self.COOLDOWN
                    self.dx = -self.PATROL_SPEED if self.facing_left else self.PATROL_SPEED
            if self.dx < 0:
                self.facing_left = True
            elif self.dx > 0:
                self.facing_left = False
            if self.mode == self.DIVE:
                new_anim = self.dive_left if self.facing_left else self.dive_right
            else:
                new_anim = self.left if self.facing_left else self.right
        else:
            new_anim = self.dead_left if self.facing_left else self.dead_right
        if self.anim is not new_anim:
            self.anim = new_anim
            self.anim.start()
        else:
            self.anim.update(elapsed)
        self.state_time += elapsed
        if self.state == self.STATE_DYING and self.state_time >= self.DIE_TIME:
            self.set_state(self.STATE_DEAD)


class Bat(Creature):
    """Netopýr: visí u stropu; když jde postava pod ním, slétne na místo, kde ji uviděl,
    pak se vrátí ke stropu a chvíli odpočívá."""
    HANG, WARN, SWOOP, RETURN = 0, 1, 2, 3
    WARN_TIME = 350                 # zatřepetá se, než vyletí (ms)
    SWOOP_SPEED = 0.24
    RETURN_SPEED = 0.14
    SWOOP_TIME = 1800
    COOLDOWN = 2200

    def __init__(self, hang, fly_left, fly_right, dead_left, dead_right):
        super().__init__(hang, hang.clone(), dead_left, dead_right)
        self.hang, self.fly_left, self.fly_right = hang, fly_left, fly_right
        self.mode, self.timer, self.cooldown = self.HANG, 0, 0
        self.home, self.target = None, None
        self.facing_left = True
        self.hit_left = self.hit_right = 8

    def clone(self):
        return Bat(self.hang.clone(), self.fly_left.clone(), self.fly_right.clone(),
                   self.dead_left.clone(), self.dead_right.clone())

    def is_flying(self):
        return self.is_alive()

    def wake_up(self):
        pass                            # visí, dokud nikoho neuvidí

    def can_swoop(self):
        return self.is_alive() and self.mode == self.HANG and self.cooldown <= 0

    def start_swoop(self, tx, ty):
        self.mode, self.timer, self.target = self.WARN, 0, (tx, ty)

    def collide_horizontal(self):
        self.mode = self.RETURN

    def collide_vertical(self):
        if self.mode == self.SWOOP:
            self.mode = self.RETURN
        self.dy = 0

    def swoop_done(self):
        """Netopýr se vrací, jakmile doletí do výšky, kde postavu uviděl."""
        tx, ty = self.target
        return self.timer > self.SWOOP_TIME or self.y + self.height / 2 >= ty

    def update(self, elapsed):
        if self.home is None:
            self.home = (self.x, self.y)
        self.cooldown -= elapsed
        if self.state == self.STATE_NORMAL:
            hx, hy = self.home
            if self.mode == self.HANG:
                self.dx = self.dy = 0
            elif self.mode == self.WARN:
                self.timer += elapsed
                if self.timer >= self.WARN_TIME:
                    tx, ty = self.target
                    cx, cy = self.x + self.width / 2, self.y + self.height / 2
                    dist = max(1.0, ((tx - cx) ** 2 + (ty - cy) ** 2) ** 0.5)
                    self.dx, self.dy = (tx - cx) / dist * self.SWOOP_SPEED, (ty - cy) / dist * self.SWOOP_SPEED
                    self.mode, self.timer = self.SWOOP, 0
            elif self.mode == self.SWOOP:
                self.timer += elapsed
                if self.swoop_done():
                    self.mode = self.RETURN
            if self.mode == self.RETURN:
                ddx, ddy = hx - self.x, hy - self.y
                dist = (ddx * ddx + ddy * ddy) ** 0.5
                if dist < 4:
                    self.x, self.y, self.dx, self.dy = hx, hy, 0, 0
                    self.mode, self.cooldown = self.HANG, self.COOLDOWN
                else:
                    self.dx, self.dy = ddx / dist * self.RETURN_SPEED, ddy / dist * self.RETURN_SPEED
            if self.dx < 0:
                self.facing_left = True
            elif self.dx > 0:
                self.facing_left = False
            if self.mode == self.HANG:
                new_anim = self.hang
            elif self.mode == self.WARN:
                new_anim = self.fly_left if (self.timer // 80) % 2 else self.hang
            else:
                new_anim = self.fly_left if self.facing_left else self.fly_right
        else:
            new_anim = self.dead_left if self.facing_left else self.dead_right
        if self.anim is not new_anim:
            self.anim = new_anim
            self.anim.start()
        else:
            self.anim.update(elapsed)
        self.state_time += elapsed
        if self.state == self.STATE_DYING and self.state_time >= self.DIE_TIME:
            self.set_state(self.STATE_DEAD)


class Owl(Bat):
    """Sova: sedí na větvi; když jde postava kolem, slétne do její výšky, přeletí nízko
    kus za ni a vrátí se na větev."""
    WARN_TIME = 450
    SWOOP_SPEED = 0.30
    RETURN_SPEED = 0.17
    SWOOP_TIME = 2600
    COOLDOWN = 3500
    SIGHT_X = 5 * 64            # jak daleko do strany sova vidí
    SIGHT_Y = 6 * 64            # a jak hluboko pod sebe
    PAST = 7 * 64               # jak daleko za postavu přeletí

    def clone(self):
        return Owl(self.hang.clone(), self.fly_left.clone(), self.fly_right.clone(),
                   self.dead_left.clone(), self.dead_right.clone())

    def start_swoop(self, tx, ty):
        side = 1 if tx > self.x + self.width / 2 else -1
        self.level_y = ty                       # výška, ve které poletí nad zemí
        super().start_swoop(tx, ty)

    def swoop_done(self):
        if self.y + self.height / 2 >= self.level_y and self.dy > 0:
            self.dy = 0                         # srovná let a letí nízko dál
            self.dx = self.SWOOP_SPEED if self.dx >= 0 else -self.SWOOP_SPEED
        return self.timer > self.SWOOP_TIME


class Mosquito(Creature):
    """Komár: krouží kolem jednoho místa, celé hejno se pomalu posouvá sem a tam."""
    RADIUS = 34
    SPIN = 0.005                # rad/ms
    DRIFT = 90                  # jak daleko se hejno posouvá do stran (px)
    DRIFT_SPEED = 0.0009

    def __init__(self, left, right, dead_left, dead_right):
        super().__init__(left, right, dead_left, dead_right)
        self.center = None
        self.phase = 0.0
        self.t = 0.0
        self.hit_left = self.hit_right = 4

    def clone(self):
        m = Mosquito(self.left.clone(), self.right.clone(), self.dead_left.clone(), self.dead_right.clone())
        m.phase = self.phase
        return m

    def is_flying(self):
        return self.is_alive()

    def wake_up(self):
        pass

    def collide_horizontal(self):
        self.dx = 0

    def collide_vertical(self):
        self.dy = 0

    def update(self, elapsed):
        if self.center is None:
            self.center = (self.x, self.y)
        if self.state == self.STATE_NORMAL:
            self.t += elapsed
            a = self.phase + self.t * self.SPIN
            cx = self.center[0] + self.DRIFT * math.sin(self.t * self.DRIFT_SPEED)
            tx = cx + self.RADIUS * math.cos(a)
            ty = self.center[1] + self.RADIUS * 0.6 * math.sin(a) + 6 * math.sin(self.t * 0.013)
            step = max(elapsed, 1)
            self.dx, self.dy = (tx - self.x) / step, (ty - self.y) / step
            new_anim = self.left if self.dx < 0 else self.right
        else:
            new_anim = self.dead_left
        if self.anim is not new_anim:
            self.anim = new_anim
            self.anim.start()
        else:
            self.anim.update(elapsed)
        self.state_time += elapsed
        if self.state == self.STATE_DYING and self.state_time >= self.DIE_TIME:
            self.set_state(self.STATE_DEAD)


class Apple:
    """Jablko na stromě: když jde postava pod ním, zatřese se a spadne. Kdo dostane jablkem
    do hlavy, je chvíli omráčený; spadlé jablko se dá sebrat."""
    HANG, SHAKE, FALL, GROUND, GONE = range(5)
    SHAKE_MS = 350
    GRAVITY = 0.0016

    def __init__(self, image, x, y):
        self.image = image
        self.x, self.y = float(x), float(y)
        self.width, self.height = image.get_size()
        self.state, self.timer, self.dy = self.HANG, 0, 0.0
        self.hit = False                    # už někoho trefilo (podruhé neomráčí)

    def rect(self):
        return pygame.Rect(int(self.x), int(self.y), self.width, self.height)


class Fish(Creature):
    """Ryba: plave pod vodou sem a tam kolem místa, kde začala."""
    RANGE = 3 * 64

    def __init__(self, left, right, dead_left, dead_right):
        super().__init__(left, right, dead_left, dead_right)
        self.home = None
        self.hit_left = self.hit_right = 6

    def get_max_speed(self):
        return 0.12

    def is_flying(self):
        return self.is_alive()

    def update(self, elapsed):
        if self.home is None:
            self.home = self.x
        if self.state == self.STATE_NORMAL:
            if self.x < self.home - self.RANGE:
                self.dx = self.get_max_speed()
            elif self.x > self.home + self.RANGE:
                self.dx = -self.get_max_speed()
        super().update(elapsed)


class Crayfish(Creature):
    """Rak: leze pomalu po dně tam a zpátky."""
    def get_max_speed(self):
        return 0.06


class LilyPad:
    """Leknín: když na něm někdo stojí, chvíli drží a pak se pomalu potápí; bez zátěže vyplave."""
    SINK_DELAY = 300
    SINK_SPEED = 0.035
    RISE_SPEED = 0.06
    MAX_SINK = 48

    def __init__(self, image, x, y):
        self.image = image
        self.x, self.y = float(x), float(y)
        self.start = (self.x, self.y)
        self.width, self.height = image.get_size()
        self.vertical = True
        self.ridden = False
        self.timer = 0
        self.sink = 0.0

    def move(self, elapsed):
        old = self.y
        if self.ridden:
            self.timer += elapsed
            if self.timer > self.SINK_DELAY:
                self.sink = min(self.MAX_SINK, self.sink + self.SINK_SPEED * elapsed)
        else:
            self.timer = 0
            self.sink = max(0.0, self.sink - self.RISE_SPEED * elapsed)
        self.y = self.start[1] + self.sink
        return 0.0, self.y - old


class Spider(Creature):
    """Pavouk na vlákně: spouští se ze stropu dolů a zase se vytahuje nahoru."""
    DROP = 4 * 64                   # jak hluboko se spustí (px)
    SPEED = 0.10
    WAIT_DOWN, WAIT_UP = 900, 1400

    def __init__(self, left, right, dead_left, dead_right):
        super().__init__(left, right, dead_left, dead_right)
        self.anchor_y = None            # strop, kde je vlákno přivázané
        self.home_y = None
        self.dir, self.wait = 1, 0
        self.hit_left = self.hit_right = 6

    def clone(self):
        s = Spider(self.left.clone(), self.right.clone(), self.dead_left.clone(), self.dead_right.clone())
        s.drop = getattr(self, "drop", self.DROP)
        return s

    def is_flying(self):
        return self.is_alive()

    def wake_up(self):
        pass

    def collide_vertical(self):
        self.dir = -1 if self.dir > 0 else 1
        self.dy = 0

    def update(self, elapsed):
        if self.home_y is None:
            self.home_y = self.y
        if self.state == self.STATE_NORMAL:
            self.dx = 0
            if self.wait > 0:
                self.wait -= elapsed
                self.dy = 0
            else:
                drop = getattr(self, "drop", self.DROP)
                speed = self.SPEED * max(1.0, drop / self.DROP)     # na dlouhém vlákně leze rychleji
                self.dy = self.dir * speed
                if self.dir > 0 and self.y >= self.home_y + drop:
                    self.dir, self.wait = -1, self.WAIT_DOWN
                elif self.dir < 0 and self.y <= self.home_y:
                    self.y, self.dir, self.wait = self.home_y, 1, self.WAIT_UP
            new_anim = self.left
        else:
            new_anim = self.dead_left
        if self.anim is not new_anim:
            self.anim = new_anim
            self.anim.start()
        elif self.dy != 0 or self.state != self.STATE_NORMAL:
            self.anim.update(elapsed)       # nohy se hýbou, jen když leze
        self.state_time += elapsed
        if self.state == self.STATE_DYING and self.state_time >= self.DIE_TIME:
            self.set_state(self.STATE_DEAD)


class MovingPlatform:
    """Plošina, která jezdí tam a zpět (vodorovně nebo svisle). Shora pevná, zespodu průchozí."""
    SPEED = 0.08                    # px za ms
    RANGE = 3 * 64                  # jak daleko od startu dojede na každou stranu (px)

    def __init__(self, image, x, y, vertical=False):
        self.image = image
        self.x, self.y = float(x), float(y)
        self.start = (self.x, self.y)
        self.vertical = vertical
        self.dir = 1
        self.width, self.height = image.get_size()

    def move(self, elapsed):
        """Posune plošinu, vrátí posun (dx, dy)."""
        ox, oy = self.x, self.y
        if self.vertical:
            self.y += self.dir * self.SPEED * elapsed
            if abs(self.y - self.start[1]) >= self.RANGE:
                self.y = self.start[1] + self.dir * self.RANGE
                self.dir = -self.dir
        else:
            self.x += self.dir * self.SPEED * elapsed
            if abs(self.x - self.start[0]) >= self.RANGE:
                self.x = self.start[0] + self.dir * self.RANGE
                self.dir = -self.dir
        return self.x - ox, self.y - oy


class Ride:
    """Atrakce lunaparku: plošina jezdí po křivce. Shora pevná, zespodu průchozí (jako MovingPlatform).
    swing = sedačka houpačky na řetězech, wheel = gondola ruského kola, horse = koník z kolotoče."""
    SWING_LEN, SWING_AMP, SWING_MS = 4 * 64, 0.6, 2800     # délka řetězů, výkyv (rad), doba kyvu tam a zpět
    WHEEL_R, WHEEL_MS, WHEEL_HANG = 4 * 64, 20000, 24      # poloměr kola, doba otáčky, jak nízko visí gondola
    HORSE_R, HORSE_MS, HORSE_BOB = 100, 7000, 40            # kolotoč: poloměr, doba otáčky, poskakování koníka

    def __init__(self, image, kind, cx, cy, phase=0.0, draw_dy=0):
        self.image = image
        self.kind = kind
        self.cx, self.cy = float(cx), float(cy)
        self.t = phase
        self.draw_dy = draw_dy            # obrázek se kreslí o tolik výš (např. hlava koníka nad sedlem)
        self.width, self.height = image.get_size()
        self.x = self.y = 0.0
        self.anchor = (self.cx, self.cy)
        self._place()

    def _place(self):
        if self.kind == "swing":
            th = self.SWING_AMP * math.sin(2 * math.pi * self.t / self.SWING_MS)
            ax, ay = self.cx + self.SWING_LEN * math.sin(th), self.cy + self.SWING_LEN * math.cos(th)
            self.x, self.y = ax - self.width / 2, ay
        elif self.kind == "wheel":
            a = 2 * math.pi * self.t / self.WHEEL_MS
            ax, ay = self.cx + self.WHEEL_R * math.cos(a), self.cy + self.WHEEL_R * math.sin(a)
            self.x, self.y = ax - self.width / 2, ay + self.WHEEL_HANG
        else:                             # horse
            a = 2 * math.pi * self.t / self.HORSE_MS
            ax = self.cx + self.HORSE_R * math.cos(a)
            ay = self.cy + self.HORSE_BOB * (0.5 + 0.5 * math.sin(3 * a))
            self.x, self.y = ax - self.width / 2, ay
        self.anchor = (ax, ay)

    def move(self, elapsed):
        """Posune plošinu, vrátí posun (dx, dy)."""
        ox, oy = self.x, self.y
        self.t += elapsed
        self._place()
        return self.x - ox, self.y - oy


class Spring:
    """Trampolína: kdo na ni dopadne shora, vyletí vysoko."""
    BOUNCE_SPEED = -1.35            # asi 7 dlaždic vysoko
    PRESS_MS = 180

    def __init__(self, image, pressed, x, y):
        self.normal, self.pressed_img = image, pressed
        self.x, self.y = float(x), float(y)
        self.width, self.height = image.get_size()
        self.pressed = 0

    def get_image(self):
        return self.pressed_img if self.pressed > 0 else self.normal

    def top(self):
        return self.y + self.height * 0.25        # horní deska pružiny


class Snowball(Creature):
    """Sněhová koule: valí se rychle po zemi, na zdi se otočí. Dá se zašlápnout."""
    def get_max_speed(self):
        return 0.16


class Frog(Creature):
    """Žába: chvíli sedí, pak skočí dopředu. Na zemi stojí, ve vzduchu se pohybuje."""
    HOP_INTERVAL = 1200       # jak dlouho sedí mezi skoky (ms)
    HOP_SPEED = -0.7          # síla skoku nahoru (asi 2 dlaždice)
    HOP_FORWARD = 0.18        # rychlost dopředu během skoku

    def __init__(self, left, right, dead_left, dead_right, jump_left=None, jump_right=None):
        super().__init__(left, right, dead_left, dead_right)
        self.anim = left
        self.jump_left, self.jump_right = jump_left, jump_right
        self.facing_left = True
        self.on_ground = False
        self.awake = False
        self.wait = 0

    def clone(self):
        return Frog(self.left.clone(), self.right.clone(), self.dead_left.clone(),
                    self.dead_right.clone(), self.jump_left.clone(), self.jump_right.clone())

    def get_max_speed(self):
        return self.HOP_FORWARD

    def wake_up(self):
        self.awake = True             # začne skákat, až je vidět na obrazovce

    def collide_horizontal(self):
        self.facing_left = not self.facing_left     # narazila: otočí se
        self.dx = -self.dx

    def collide_vertical(self):
        if self.dy > 0:
            self.on_ground = True
            self.dx = 0                # po dopadu zůstane sedět
        self.dy = 0

    def update(self, elapsed):
        if self.dx < 0:
            self.facing_left = True
        elif self.dx > 0:
            self.facing_left = False

        if self.state == self.STATE_NORMAL:
            if self.awake and self.on_ground:
                self.wait += elapsed
                if self.wait >= self.HOP_INTERVAL:      # skok!
                    self.wait = 0
                    self.on_ground = False
                    self.dy = self.HOP_SPEED
                    self.dx = -self.HOP_FORWARD if self.facing_left else self.HOP_FORWARD
            if self.on_ground:
                new_anim = self.left if self.facing_left else self.right
            else:
                new_anim = self.jump_left if self.facing_left else self.jump_right
        else:
            new_anim = self.dead_left if self.facing_left else self.dead_right

        if self.anim is not new_anim:
            self.anim = new_anim
            self.anim.start()
        else:
            self.anim.update(elapsed)

        self.state_time += elapsed
        if self.state == self.STATE_DYING and self.state_time >= self.DIE_TIME:
            self.set_state(self.STATE_DEAD)


class Player(Creature):
    JUMP_SPEED = -0.95
    DIE_TIME = 1600                       # lišák má víc času poskočit a propadnout se z obrazovky
    DEATH_HOP_SPEED = -0.7                # poskočení při smrti
    HIT_INSET = 24                        # kolize jen s tělem: čenich a ocas se nepočítají
    FALL_ANIM_SPEED = 0.1                 # od této rychlosti pádu se ukáže snímek padání

    def __init__(self, left, right, dead_left, dead_right,
                 jump_left=None, jump_right=None, fall_left=None, fall_right=None,
                 crouch_left=None, crouch_right=None):
        super().__init__(left, right, dead_left, dead_right)
        self.jump_left, self.jump_right = jump_left, jump_right
        self.fall_left, self.fall_right = fall_left, fall_right
        self.crouch_left, self.crouch_right = crouch_left, crouch_right
        self.crouching = False              # nastavuje GameManager podle šipky dolů
        self.on_ground = False
        self.facing_left = False
        self.hit_left = self.hit_right = self.HIT_INSET

    def clone(self):
        def c(anim):
            return anim.clone() if anim is not None else None
        p = Player(self.left.clone(), self.right.clone(),
                   self.dead_left.clone(), self.dead_right.clone(),
                   c(self.jump_left), c(self.jump_right),
                   c(self.fall_left), c(self.fall_right),
                   c(self.crouch_left), c(self.crouch_right))
        p.hit_left, p.hit_right = self.hit_left, self.hit_right
        return p

    def collide_horizontal(self):
        self.dx = 0

    def collide_vertical(self):
        if self.dy > 0:
            self.on_ground = True       # dopadl shora na dlaždici
        self.dy = 0

    def set_y(self, y):
        # pokud se hráč posunul dolů, už nestojí na zemi
        if round_half_up(y) > round_half_up(self.y):
            self.on_ground = False
        super().set_y(y)

    def wake_up(self):
        pass                            # hráč se sám nerozbíhá

    def set_state(self, state):
        changed = self.state != state
        super().set_state(state)
        if changed and state == self.STATE_DYING:
            self.on_ground = False
            self.dy = self.DEATH_HOP_SPEED     # poskočí a pak propadne dolů

    def jump(self, force=False):
        if self.on_ground or force:
            self.on_ground = False
            self.dy = self.JUMP_SPEED

    def get_max_speed(self):
        return 0.5

    def _air_anim(self):
        """Animace pro let vzduchem (výskok / pád), nebo None, když hráč stojí či běží."""
        if self.state != self.STATE_NORMAL or self.on_ground or self.jump_left is None:
            return None
        if self.dy > self.FALL_ANIM_SPEED:
            return self.fall_left if self.facing_left else self.fall_right
        return self.jump_left if self.facing_left else self.jump_right

    def update(self, elapsed):
        if self.dx < 0:
            self.facing_left = True
        elif self.dx > 0:
            self.facing_left = False

        air = self._air_anim()
        if (air is None and self.crouching and self.on_ground
                and self.state == self.STATE_NORMAL and self.crouch_left is not None):
            air = self.crouch_left if self.facing_left else self.crouch_right
        if air is not None:
            if self.anim is not air:
                self.anim = air
                self.anim.start()
            else:
                self.anim.update(elapsed)
            self.state_time += elapsed
            return

        # po dopadu (nebo při smrti ve vzduchu) se vrátí k animaci chůze
        if self.anim in (self.jump_left, self.jump_right, self.fall_left, self.fall_right,
                         self.crouch_left, self.crouch_right):
            self.anim = self.left if self.facing_left else self.right
            self.anim.start()
        super().update(elapsed)


def round_half_up(x):
    """Zaokrouhlení jako Math.round v Javě (0,5 se zaokrouhluje nahoru)."""
    return math.floor(x + 0.5)
