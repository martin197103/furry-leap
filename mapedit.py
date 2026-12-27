"""Editor map pro Furry Leap.

Spuštění:   python mapedit.py maps/map2.txt
            (bez parametru otevře maps/map1.txt; neexistující soubor vytvoří jako prázdnou mapu)

Myš:        levé tlačítko = pokládat vybranou věc (lze táhnout)
            pravé tlačítko = mazat
            kolečko = posun mapy svisle (se Shiftem vodorovně)
Lišta dole: kliknutím vybereš, co se pokládá.
            "AUTO" = chytrý štětec na zem: kreslíš jen hmotu, trávu a rohy dopočítá sám.

Klávesy:    šipky / WASD     posun pohledu (se Shiftem rychleji)
            Tab / Shift+Tab  další / předchozí položka lišty
            Z                přiblížit / oddálit (64 nebo 32 px na dlaždici)
            G                mřížka zapnout / vypnout
            Ctrl+Z           zpět (vrací celé tahy myší)
            Ctrl+S           uložit
            F5               uložit a spustit hru od této úrovně
            Ctrl+šipka vpravo / vlevo   mapu rozšířit / zúžit o sloupec (vpravo)
            Ctrl+šipka nahoru / dolů    přidat / ubrat řádek nahoře
            Esc nebo Ctrl+Q  konec (s neuloženými změnami se ptá dvakrát)

Formát souboru se nemění: řádky začínající # jsou komentáře a zůstanou zachované.
"""
import os
import re
import subprocess
import sys

os.chdir(os.path.dirname(os.path.abspath(__file__)))

import pygame

from pixelfont import PixelFont

SCREEN_SIZE = (1066, 600)
BAR_H = 128                      # výška lišty dole (dvě řady položek)
SKY = (130, 196, 255)
TERRAIN = "ABCDEFGH"             # dlaždice terénu (ty umí AUTO štětec)
DECOR = "gfbsmcuzrnvj_de^"               # průchozí dekorace (viz DECOR v tilemap.py)
TILELIKE = TERRAIN + "IJKLMNOPQRS/\\~{}()" + DECOR.replace("u", "").replace("j", "").replace("d", "")  # kreslí se přes celou dlaždici
# u = okno přes 2 dlaždice: kreslí se jako postava (stojí na svém políčku, sahá nahoru)
HANGING = "VY78"                 # visí ze stropu (krápník, rampouch, netopýr, pavouk)
START_COLUMN = 3                 # sloupec, kde se objeví lišák (viz tilemap.py)

# položky lišty: (znak v mapě, popisek, obrázek)
PALETTE = [
    ("#", "AUTO", None),          # chytrý štětec na zem
    ("A", "A", "tile_A"), ("B", "B", "tile_B"), ("C", "C", "tile_C"), ("D", "D", "tile_D"),
    ("E", "E", "tile_E"), ("F", "F", "tile_F"), ("G", "G", "tile_G"), ("H", "H", "tile_H"),
    ("I", "BOX", "tile_I"), ("J", "SPIKE", "tile_J"), ("K", "BRICK", "tile_K"), ("L", "CRUMBL", "tile_L"), ("M", "STONE", "tile_M"), ("N", "DOOR", "tile_N"), ("O", "ICE", "tile_O"), ("P", "CLOUD", "tile_P"), ("Q", "BRANCH", "tile_Q"), ("R", "LANDNG", "tile_R"),
    ("/", "STAIR/", "stair_r"), ("\\", "STAIR\\", "stair_l"), ("k", "KEY", "key1"), ("p", "CHECKP", "checkpoint1"),
    ("o", "STAR", "star1"), ("!", "NOTE", "music1"), ("*", "GOAL", "heart1"),
    ("X", "SKULL", "skull1"), ("1", "GRUB", "grub1"), ("2", "WASP", "fly1"), ("3", "FROG", "frog1"), ("4", "SNOWBL", "snowball1"), ("6", "EAGLE", "eagle1"), ("5", "RABBIT", "rabbit1"),
    ("7", "BAT", "bat1"), ("8", "SPIDER", "spider1"), ("@", "START", "player1"), ("W", "TOWER", "watertower"),
    ("=", "PLAT-H", "platform"), (":", "PLAT-V", "platform"), ("t", "SPRING", "spring1"),
    ("g", "GRASS", "decor_grass"), ("f", "FLOWER", "decor_flowers"), ("b", "BUSH", "decor_bush"),
    ("s", "SIGN", "decor_sign"), ("m", "MUSHRM", "decor_mushroom"),
    ("c", "CAVE", "decor_cave"), ("u", "WINDOW", "decor_window"), ("z", "PIPE", "decor_pipe"), ("V", "STALAC", "stalactite"), ("Y", "ICICLE", "icicle"),
    ("~", "WATER", "water_top"), ("l", "LILY", "lily"), ("-", "LOG", "log"), ("r", "REEDS", "decor_reeds"),
    ("y", "FIREFL", "firefly1"), ("q", "MOSQTO", "mosquito1"), ("h", "OWL", "owl1"),
    ("^", "GARLND", "decor_garland"), ("&", "SWING", "ride_seat"), ("%", "WHEEL", "ride_gondola1"),
    ("+", "CAROUS", "ride_carousel"),
    ("d", "SEAWD", "decor_seaweed"), ("e", "VENT", "decor_vent"), ("i", "FISH", "fish1"), ("x", "CRAYFI", "crayfish1"),
    ("S", "RAINBW", "tile_S"), ("(", "RAINB/", "rainbow_r"), (")", "RAINB\\", "rainbow_l"), ("_", "PUDDLE", "decor_puddle"),
    ("{", "SNOW/", "snow_slope_r"), ("}", "SNOW\\", "snow_slope_l"), ("j", "LAMP", "decor_lamp"),
    ("T", "TREE", "tree_apple"), ("a", "APPLE", "apple"), ("n", "PUMPKN", "decor_pumpkin"), ("v", "LEAVES", "decor_leafpile"),
    (" ", "ERASE", None),
]
BAR_ROWS = 3 if len(PALETTE) > 50 else 2
BAR_H = BAR_ROWS * 58 + 12       # výška lišty dole


# ---------------------------------------------------------------- mapa
class MapData:
    def __init__(self, path):
        self.path = path
        self.header = []
        rows = []
        if os.path.exists(path):
            with open(path, encoding="utf-8", errors="replace") as f:
                for line in f.read().replace("\r", "").split("\n"):
                    if line.startswith("#"):
                        if not rows:
                            self.header.append(line)
                    else:
                        rows.append(line)
            while rows and rows[-1] == "":
                rows.pop()
        if not rows:                                   # nová mapa: 40 x 12, zem dole
            rows = [""] * 11 + ["B" * 40]
        self.width = max(len(r) for r in rows)
        self.grid = [list(r.ljust(self.width)) for r in rows]

    @property
    def height(self):
        return len(self.grid)

    def get(self, x, y):
        if 0 <= x < self.width and 0 <= y < self.height:
            return self.grid[y][x]
        return " "

    def set(self, x, y, ch):
        if 0 <= x < self.width and 0 <= y < self.height:
            self.grid[y][x] = ch

    def snapshot(self):
        return [row[:] for row in self.grid], self.width

    def restore(self, snap):
        grid, width = snap
        self.grid = [row[:] for row in grid]
        self.width = width

    def save(self):
        lines = self.header + ["".join(r).rstrip() for r in self.grid]
        with open(self.path, "w", encoding="utf-8", newline="\n") as f:
            f.write("\n".join(lines) + "\n")

    # --- změny velikosti
    def add_column(self):
        for r in self.grid:
            r.append(" ")
        self.width += 1

    def remove_column(self):
        if self.width > 10:
            for r in self.grid:
                r.pop()
            self.width -= 1

    def add_row_top(self):
        self.grid.insert(0, [" "] * self.width)

    def remove_row_top(self):
        if self.height > 5:
            self.grid.pop(0)

    # --- chytrý štětec: z "hmoty" udělá správné dlaždice trávy a rohů
    def solid(self, x, y):
        """Je políčko zem? Za levým, pravým a spodním okrajem je zem, nad mapou nebe."""
        if y < 0:
            return False
        if x < 0 or x >= self.width or y >= self.height:
            return True
        return self.grid[y][x] in TERRAIN

    def autotile(self, x0, y0, x1, y1):
        """Přepočítá dlaždice terénu v obdélníku (včetně okrajů)."""
        for y in range(max(0, y0), min(self.height, y1 + 1)):
            for x in range(max(0, x0), min(self.width, x1 + 1)):
                if self.grid[y][x] not in TERRAIN:
                    continue
                up, left, right = self.solid(x, y - 1), self.solid(x - 1, y), self.solid(x + 1, y)
                if not up:
                    ch = "E" if not left else "F" if not right else "B"
                elif not left:
                    ch = "C"
                elif not right:
                    ch = "D"
                elif not self.solid(x - 1, y - 1):
                    ch = "G"                    # vnitřní roh: nebe vlevo nahoře
                elif not self.solid(x + 1, y - 1):
                    ch = "H"                    # vnitřní roh: nebe vpravo nahoře
                else:
                    ch = "A"
                self.grid[y][x] = ch


# ---------------------------------------------------------------- editor
class Editor:
    def __init__(self, path):
        self.screen = pygame.display.set_mode(SCREEN_SIZE)
        self.map = MapData(path)
        self.font = PixelFont()
        self.images = {}
        for ch, _, name in PALETTE:
            if name and os.path.exists(f"images/{name}.png"):
                self.images[ch] = pygame.image.load(f"images/{name}.png").convert_alpha()
        self.backdrop = None                    # "# backdrop: brick" = zeď místo nebe (vnitřek budovy)
        for line in self.map.header:
            if line[1:].strip().lower().startswith("backdrop:") and os.path.exists("images/bg_brick.png"):
                self.backdrop = pygame.image.load("images/bg_brick.png").convert()
        # zimní (nebo jiná) sada terénu podle řádku "# tileset: ..." v hlavičce mapy
        for line in self.map.header:
            if line[1:].strip().lower().startswith("tileset:"):
                name = line.split(":", 1)[1].strip().lower()
                for ch in "ABCDEFGHIJKLMNOPQRS":        # terén i další dlaždice (římsa R, lešení Q...)
                    path = f"images/tile_{ch}_{name}.png"
                    if os.path.exists(path):
                        self.images[ch] = pygame.image.load(path).convert_alpha()
                for k in ("bottom", "bl", "br"):    # spodní hrany visícího terénu (strop tunelu)
                    path = f"images/under_{k}_{name}.png"
                    if os.path.exists(path):
                        self.images["under_" + k] = pygame.image.load(path).convert_alpha()
        for line in self.map.header:                # "# bigtower: tower_big" = velká vodárna (finále)
            if line[1:].strip().lower().startswith("bigtower:"):
                path = f"images/{line.split(':', 1)[1].strip()}.png"
                if os.path.exists(path):
                    self.images["W"] = pygame.image.load(path).convert_alpha()
        self.background = pygame.image.load("images/background.png").convert()
        for line in self.map.header:                # "# sky: night" = noční obloha i v editoru
            key = line[1:].strip().lower().replace(" ", "")
            for name, img in (("sky:night", "bg_night.png"), ("sky:autumn", "bg_autumn.png"), ("sky:storm", "bg_storm.png"), ("sky:spring", "bg_spring.png"), ("sky:sunset", "bg_sunset.png")):
                if key == name and os.path.exists(f"images/{img}"):
                    self.background = pygame.image.load(f"images/{img}").convert()
        self.player_img = pygame.image.load("images/player1.png").convert_alpha()
        self.tile = 64
        self.scaled = {}
        self.cam_x = 0
        self.cam_y = max(0, self.map.height * self.tile - (SCREEN_SIZE[1] - BAR_H))
        self.selected = 0
        self.grid_on = True
        self.undo = []
        self.stroke = False
        self.dirty = False
        self.message = ""
        self.message_time = 0
        self.quit_armed = False
        self.running = True
        self.update_title()

    # --- pomocné
    def level_number(self):
        m = re.search(r"map(\d+)\.txt$", self.map.path)
        return int(m.group(1)) if m else None

    def update_title(self):
        star = " *" if self.dirty else ""
        pygame.display.set_caption(f"Furry Leap - map editor - {self.map.path}{star}")

    def say(self, text):
        self.message = text
        self.message_time = pygame.time.get_ticks()

    def img(self, ch):
        """Obrázek věci zmenšený na aktuální velikost dlaždice."""
        key = (ch, self.tile)
        if key not in self.scaled:
            im = self.images[ch]
            if self.tile != 64:
                f = self.tile / 64
                im = pygame.transform.scale(im, (int(im.get_width() * f), int(im.get_height() * f)))
            self.scaled[key] = im
        return self.scaled[key]

    def view_h(self):
        return SCREEN_SIZE[1] - BAR_H

    def clamp_camera(self):
        max_x = max(0, self.map.width * self.tile - SCREEN_SIZE[0] + self.tile)
        max_y = max(0, self.map.height * self.tile - self.view_h() + self.tile)
        self.cam_x = max(-self.tile, min(self.cam_x, max_x))
        self.cam_y = max(-self.tile, min(self.cam_y, max_y))

    def cell_at(self, pos):
        mx, my = pos
        if my >= self.view_h():
            return None
        return (mx + self.cam_x) // self.tile, (my + self.cam_y) // self.tile

    def mark_dirty(self):
        if not self.dirty:
            self.dirty = True
            self.update_title()
        self.quit_armed = False

    # --- kreslení do mapy
    def begin_stroke(self):
        if not self.stroke:
            self.undo.append(self.map.snapshot())
            del self.undo[:-100]
            self.stroke = True

    def paint(self, cell, erase=False):
        x, y = cell
        if not (0 <= x < self.map.width and 0 <= y < self.map.height):
            return
        ch = " " if erase else PALETTE[self.selected][0]
        old = self.map.get(x, y)
        auto = ch == "#" or (erase and old in TERRAIN and PALETTE[self.selected][0] == "#")
        if ch == "#":
            ch = "A"                       # hmota; správná dlaždice se dopočítá
        if old == ch and not auto:
            return
        self.begin_stroke()
        self.map.set(x, y, ch)
        if auto:
            self.map.autotile(x - 1, y - 1, x + 1, y + 1)
        self.mark_dirty()

    # --- ukládání a spuštění
    def save(self):
        self.map.save()
        self.dirty = False
        self.update_title()
        self.say("Saved")

    def play(self):
        self.save()
        level = self.level_number()
        part = re.search(r"map(\d+)[a-z]\.txt$", self.map.path)   # druhá část úrovně, např. map6b.txt
        if level is None and part:
            subprocess.Popen([sys.executable, "main.py", "--level", part.group(1), "--map", self.map.path])
            self.say(f"Starting level {part.group(1)} (part 2)...")
            return
        if level is None:
            self.say("Save as maps/mapN.txt to test it")
            return
        subprocess.Popen([sys.executable, "main.py", "--level", str(level)])
        self.say(f"Starting level {level}...")

    # --- vstup
    def handle_key(self, event):
        ctrl = event.mod & pygame.KMOD_CTRL
        shift = event.mod & pygame.KMOD_SHIFT
        k = event.key
        if k == pygame.K_ESCAPE or (ctrl and k == pygame.K_q):
            if self.dirty and not self.quit_armed:
                self.quit_armed = True
                self.say("Unsaved changes! Press again to quit, Ctrl+S to save")
            else:
                self.running = False
        elif ctrl and k == pygame.K_s:
            self.save()
        elif ctrl and k == pygame.K_z:
            if self.undo:
                self.map.restore(self.undo.pop())
                self.mark_dirty()
                self.say("Undo")
        elif ctrl and k == pygame.K_RIGHT:
            self.undo.append(self.map.snapshot()); self.map.add_column(); self.mark_dirty()
        elif ctrl and k == pygame.K_LEFT:
            self.undo.append(self.map.snapshot()); self.map.remove_column(); self.mark_dirty()
        elif ctrl and k == pygame.K_UP:
            self.undo.append(self.map.snapshot()); self.map.add_row_top()
            self.cam_y += self.tile; self.mark_dirty()
        elif ctrl and k == pygame.K_DOWN:
            self.undo.append(self.map.snapshot()); self.map.remove_row_top()
            self.cam_y -= self.tile; self.mark_dirty()
        elif k == pygame.K_F5:
            self.play()
        elif k == pygame.K_TAB:
            self.selected = (self.selected + (-1 if shift else 1)) % len(PALETTE)
        elif k == pygame.K_z:
            # přiblížení kolem středu obrazovky
            cx = (self.cam_x + SCREEN_SIZE[0] // 2) / self.tile
            cy = (self.cam_y + self.view_h() // 2) / self.tile
            self.tile = 32 if self.tile == 64 else 64
            self.cam_x = int(cx * self.tile - SCREEN_SIZE[0] // 2)
            self.cam_y = int(cy * self.tile - self.view_h() // 2)
        elif k == pygame.K_g:
            self.grid_on = not self.grid_on

    def scroll_keys(self, elapsed):
        keys = pygame.key.get_pressed()
        if keys[pygame.K_LCTRL] or keys[pygame.K_RCTRL]:
            return
        speed = (1.6 if keys[pygame.K_LSHIFT] or keys[pygame.K_RSHIFT] else 0.6) * elapsed
        if keys[pygame.K_LEFT] or keys[pygame.K_a]:
            self.cam_x -= speed
        if keys[pygame.K_RIGHT] or keys[pygame.K_d]:
            self.cam_x += speed
        if keys[pygame.K_UP] or keys[pygame.K_w]:
            self.cam_y -= speed
        if keys[pygame.K_DOWN] or keys[pygame.K_s]:
            self.cam_y += speed
        self.cam_x, self.cam_y = int(self.cam_x), int(self.cam_y)

    def palette_rects(self):
        """Položky lišty ve dvou (nebo třech) řadách."""
        per_row = -(-len(PALETTE) // BAR_ROWS)
        slot = min(62, (SCREEN_SIZE[0] - 16) // per_row)   # zúží se, aby se všechny položky vešly
        size = min(40, slot - 12)
        gap = slot - size
        total = per_row * slot - gap
        x0 = (SCREEN_SIZE[0] - total) // 2
        rects = []
        for i in range(len(PALETTE)):
            row, col = divmod(i, per_row)
            rects.append(pygame.Rect(x0 + col * (size + gap), self.view_h() + 10 + row * 58, size, size))
        return rects

    def handle_mouse(self):
        buttons = pygame.mouse.get_pressed()
        pos = pygame.mouse.get_pos()
        if not (buttons[0] or buttons[2]):
            self.stroke = False
            return
        if pos[1] >= self.view_h():
            if buttons[0] and not self.stroke:
                for i, r in enumerate(self.palette_rects()):
                    if r.collidepoint(pos):
                        self.selected = i
            return
        cell = self.cell_at(pos)
        if cell:
            self.paint(cell, erase=bool(buttons[2]))

    # --- kreslení obrazovky
    def draw(self):
        sw = SCREEN_SIZE[0]
        vh = self.view_h()
        t = self.tile
        self.screen.fill(self.background.get_at((0, 0)))
        bw = self.background.get_width()
        self.screen.blit(self.background, (-(self.cam_x // 4) % bw - bw, 0))
        self.screen.blit(self.background, (-(self.cam_x // 4) % bw, 0))

        # oblast mimo mapu ztmavená
        outside = pygame.Surface((sw, vh), pygame.SRCALPHA)
        outside.fill((20, 12, 30, 110))
        mx0, my0 = -self.cam_x, -self.cam_y
        mw, mh = self.map.width * t, self.map.height * t
        self.screen.blit(outside, (0, 0))
        self.screen.set_clip(pygame.Rect(mx0, my0, mw, mh).clip(pygame.Rect(0, 0, sw, vh)))
        self.screen.fill(SKY)
        if self.backdrop is not None:
            bd = pygame.transform.scale(self.backdrop, (t, t))
            for yy in range(my0 % t - t, vh, t):
                for xx in range(mx0 % t - t, sw, t):
                    self.screen.blit(bd, (xx, yy))
        else:
            self.screen.blit(self.background, (-(self.cam_x // 4) % bw - bw, 0))
            self.screen.blit(self.background, (-(self.cam_x // 4) % bw, 0))
        self.screen.set_clip(pygame.Rect(0, 0, sw, vh))
        # vodárna: velký obrázek, W = levý dolní roh (kreslí se, i když je znak mimo obrazovku)
        if "W" in self.images:
            for y, row in enumerate(self.map.grid):
                for x, ch in enumerate(row):
                    if ch == "W":
                        im = self.img("W")
                        self.screen.blit(im, (x * t - self.cam_x, (y + 1) * t - self.cam_y - im.get_height()))

        first_x, first_y = max(0, self.cam_x // t), max(0, self.cam_y // t)
        last_x = min(self.map.width - 1, (self.cam_x + sw) // t)
        last_y = min(self.map.height - 1, (self.cam_y + vh) // t)
        for y in range(first_y, last_y + 1):
            for x in range(first_x, last_x + 1):
                ch = self.map.grid[y][x]
                if ch in self.images:
                    im = self.img(ch)
                    px, py = x * t - self.cam_x, y * t - self.cam_y
                    if ch == "W":
                        continue                    # vodárna je nakreslená výš
                    if ch in TERRAIN and "under_br" in self.images and y + 1 < self.map.height \
                            and self.map.grid[y + 1][x] not in TERRAIN:
                        left = x > 0 and self.map.grid[y][x - 1] in TERRAIN
                        right = x + 1 < self.map.width and self.map.grid[y][x + 1] in TERRAIN
                        im = self.img("under_bl" if not left else "under_br" if not right else "under_bottom")
                    if ch in TILELIKE:
                        self.screen.blit(im, (px, py))
                    elif ch in HANGING:            # krápník, rampouch, netopýr, pavouk visí ze stropu
                        self.screen.blit(im, (px + (t - im.get_width()) // 2, py))
                    else:                       # postavičky a předměty: na spodní hranu, na střed
                        self.screen.blit(im, (px + (t - im.get_width()) // 2, py + t - im.get_height()))
                elif ch not in " ":
                    self.screen.blit(self.font.render(ch, (255, 80, 80), 2), (x * t - self.cam_x, y * t - self.cam_y))

        # místo startu lišáka (padá shora ve sloupci 3; se znakem @ začíná tam)
        if any("@" in row for row in self.map.grid):
            sx = -10 * t
        else:
            sx = START_COLUMN * t - self.cam_x
        guide = pygame.Surface((t, mh), pygame.SRCALPHA)
        guide.fill((255, 214, 60, 40))
        self.screen.blit(guide, (sx, my0))
        p = self.player_img
        if t != 64:
            p = pygame.transform.scale(p, (p.get_width() // 2, p.get_height() // 2))
        self.screen.blit(p, (sx + (t - p.get_width()) // 2, my0 + 4))

        if self.grid_on:
            line = (255, 255, 255, 50)
            grid = pygame.Surface((sw, vh), pygame.SRCALPHA)
            for x in range(first_x, last_x + 2):
                pygame.draw.line(grid, line, (x * t - self.cam_x, max(0, my0)), (x * t - self.cam_x, min(vh, my0 + mh)))
            for y in range(first_y, last_y + 2):
                pygame.draw.line(grid, line, (max(0, mx0), y * t - self.cam_y), (min(sw, mx0 + mw), y * t - self.cam_y))
            self.screen.blit(grid, (0, 0))
        pygame.draw.rect(self.screen, (40, 22, 20), (mx0 - 2, my0 - 2, mw + 4, mh + 4), 2)

        # kurzor
        pos = pygame.mouse.get_pos()
        cell = self.cell_at(pos)
        if cell and 0 <= cell[0] < self.map.width and 0 <= cell[1] < self.map.height:
            ch = PALETTE[self.selected][0]
            r = pygame.Rect(cell[0] * t - self.cam_x, cell[1] * t - self.cam_y, t, t)
            if ch in self.images:
                ghost = self.img(ch).copy()
                ghost.set_alpha(140)
                if ch in TILELIKE:
                    self.screen.blit(ghost, r.topleft)
                else:
                    self.screen.blit(ghost, (r.x + (t - ghost.get_width()) // 2, r.bottom - ghost.get_height()))
            pygame.draw.rect(self.screen, (255, 252, 240), r, 2)
        self.screen.set_clip(None)

        # lišta
        pygame.draw.rect(self.screen, (52, 34, 40), (0, vh, sw, BAR_H))
        pygame.draw.line(self.screen, (40, 22, 20), (0, vh), (sw, vh), 3)
        for i, (r, (ch, label, name)) in enumerate(zip(self.palette_rects(), PALETTE)):
            pygame.draw.rect(self.screen, (86, 62, 66), r)
            if name:
                src = self.images[ch]
                if ch in TILELIKE:
                    im = pygame.transform.scale(src, (r.w - 8, r.h - 8))
                else:                                # zmenšit, ale nevylézt z políčka
                    k = min(0.6, (r.w - 4) / src.get_width(), (r.h - 4) / src.get_height())
                    im = pygame.transform.scale(src, (max(1, int(src.get_width() * k)), max(1, int(src.get_height() * k))))
                self.screen.blit(im, im.get_rect(center=r.center))
            elif ch == "#":
                for k, tc in enumerate(("E", "B", "F")):
                    self.screen.blit(pygame.transform.scale(self.images[tc], (14, 14)), (r.x + 3 + k * 14, r.y + 10))
                for k in range(3):
                    self.screen.blit(pygame.transform.scale(self.images["A"], (14, 14)), (r.x + 3 + k * 14, r.y + 24))
            else:
                pygame.draw.line(self.screen, (232, 56, 72), (r.x + 10, r.y + 10), (r.right - 10, r.bottom - 10), 4)
                pygame.draw.line(self.screen, (232, 56, 72), (r.right - 10, r.y + 10), (r.x + 10, r.bottom - 10), 4)
            if i == self.selected:
                pygame.draw.rect(self.screen, (255, 214, 60), r.inflate(6, 6), 3)
            lab = self.font.render(label, (255, 252, 240), 1, outline=False)
            self.screen.blit(lab, lab.get_rect(midtop=(r.centerx, r.bottom + 4)))

        # stavový řádek
        info = f"{os.path.basename(self.map.path)}  {self.map.width}x{self.map.height}"
        if cell:
            info += f"  col {cell[0]} row {cell[1]}"
        self.screen.blit(self.font.render(info.upper(), (255, 252, 240), 2), (8, 8))
        help_text = "Ctrl+S save   F5 play   Ctrl+Z undo   Z zoom   G grid"
        h = self.font.render(help_text, (255, 252, 240), 2)
        self.screen.blit(h, h.get_rect(topright=(sw - 8, 8)))
        if self.message and pygame.time.get_ticks() - self.message_time < 2500:
            m = self.font.render(self.message, (255, 214, 60), 3)
            self.screen.blit(m, m.get_rect(midtop=(sw // 2, 40)))

    def run(self):
        clock = pygame.time.Clock()
        while self.running:
            elapsed = clock.tick(60)
            for event in pygame.event.get():
                if event.type == pygame.QUIT:
                    if self.dirty and not self.quit_armed:
                        self.quit_armed = True
                        self.say("Unsaved changes! Close again to quit, Ctrl+S to save")
                    else:
                        self.running = False
                elif event.type == pygame.KEYDOWN:
                    self.handle_key(event)
                elif event.type == pygame.MOUSEWHEEL:
                    step = self.tile * 2
                    if pygame.key.get_mods() & pygame.KMOD_SHIFT:
                        # se Shiftem vodorovně (některé systémy už samy pošlou event.x)
                        self.cam_x -= (event.y or -event.x) * step
                    else:
                        self.cam_y -= event.y * step
                        self.cam_x += event.x * step      # vodorovné gesto touchpadu
            self.scroll_keys(elapsed)
            self.handle_mouse()
            self.clamp_camera()
            self.draw()
            pygame.display.flip()


def main():
    path = sys.argv[1] if len(sys.argv) > 1 else "maps/map1.txt"
    pygame.init()
    Editor(path).run()
    pygame.quit()


if __name__ == "__main__":
    main()
