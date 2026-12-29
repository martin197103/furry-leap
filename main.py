"""Plošinovka - port hry z knihy Developing Games in Java (David Brackeen, 2003), kapitola 5.

Spuštění:   python main.py [--fullscreen] [--level N] [--character rusty|rosie]
            --level N spustí hru rovnou od N-té úrovně (maps/mapN.txt), bez úvodní obrazovky
            --character zvolí postavu (rusty = liška, rosie = ovčačka; jde i fox / dog)
Ovládání:   šipky vlevo/vpravo = běh, mezerník = skok, P nebo Esc = pauza, Esc v pauze = do menu, Esc v menu nebo Ctrl+Q = konec
Cíl:        sbírej hvězdy, skákáním na nepřátele je zneškodni, dojdi k srdíčku.
            Hudební nota zapne/vypne bicí.
"""
import asyncio
import json
import math
import random
import os
import sys

# Cesty k obrázkům, mapám a zvukům jsou relativní ke složce se hrou,
# takže hru jde spustit odkudkoli (i z VS Code z jiné pracovní složky).
os.chdir(os.path.dirname(os.path.abspath(__file__)))

import pygame

from audio import Audio
from pixelfont import PixelFont
from sprites import Apple, Fish, Crayfish, Bat, Spider, Owl, Mosquito, LilyPad, Firefly, Checkpoint, Eagle, Spring, Fly, Friend, Frog, Key, Snowball, Skull, Stalactite, Creature, Player, PowerUp, Star, Music, Goal, round_half_up
from tilemap import TILE_SIZE, ResourceManager, TileMapRenderer, pixels_to_tiles, tiles_to_pixels

SCREEN_SIZE = (1066, 600) # originál 800 x 600
FPS = 60
MAX_FRAME_MS = 50          # delší snímek (např. přesun okna) zkrátíme, ať hráč nepropadne zdí
GRAVITY = 0.002            # pixelů za ms na druhou
JUMP_CUT_SPEED = -0.4      # po puštění mezerníku stoupá hráč nejvýš touto rychlostí (nižší skok)
ACCELERATION = 0.002       # rozběh: o kolik px/ms se zrychlí za 1 ms (plná rychlost za 0,25 s)
FRICTION = 0.001           # brzdění po puštění šipky (čím menší, tím déle klouže)
WEB = sys.platform == "emscripten"   # hra běží v prohlížeči (pygbag)

# Složka hry: obrázky, mapy a zvuky se hledají v ní, ať se hra spustí odkudkoli.
# Zabalená hra (FurryLeap.exe z PyInstalleru) má soubory v dočasné složce sys._MEIPASS.
FROZEN = getattr(sys, "frozen", False)
GAME_DIR = (getattr(sys, "_MEIPASS", None) if FROZEN
            else os.path.dirname(os.path.abspath(globals().get("__file__", "main.py"))))
os.chdir(GAME_DIR)
if FROZEN:                  # zabalená hra: skóre do uživatelské složky (dočasná složka se po konci smaže)
    _score_dir = os.path.join(os.environ.get("APPDATA") or os.path.expanduser("~"), "FurryLeap")
    os.makedirs(_score_dir, exist_ok=True)
    HIGHSCORE_FILE = os.path.join(_score_dir, "highscores.json")
else:
    HIGHSCORE_FILE = os.path.join(GAME_DIR, "highscores.json")   # tabulka nejlepších skóre (vedle main.py)
MAX_SCORES = 10
NAME_LENGTH = 10
READY_MS = 1800            # obrazovka "LEVEL N - GET READY!" před začátkem úrovně
SUMMARY_MIN_MS = 800       # souhrn úrovně: Enter funguje až po této době (aby se nepřeskočil omylem)
LEVEL_DONE_MS = 3200       # jak dlouho trvá oslava po dosažení srdce (potlesk má ~2,9 s)
STAR_POINTS = 100          # body za hvězdu
MUSIC_POINTS = 500         # body za notu
START_LIVES = 3            # životy na začátku hry
EXTRA_LIFE_SCORE = 10000   # každých tolik bodů = život navíc
BRICK_POINTS = 50          # body za rozbitou cihlu
CRUMBLE_MS = 600           # za jak dlouho se drolící se plošina po došlápnutí rozpadne
CRUMBLE_RESPAWN_MS = 4000  # za jak dlouho se znovu objeví
BUZZ_RANGE = 650           # na jakou vzdálenost (px) je slyšet bzučení vosy
BUZZ_VOLUME = 0.45         # nejvyšší hlasitost bzučení
GRUB_POINTS = 200          # body za zašlápnutí housenky
FLY_POINTS = 300           # body za zašlápnutí vosy (těžší trefit)
FROG_POINTS = 250          # body za zašlápnutí žáby (i sněžného králíka)
SNOWBALL_POINTS = 150      # body za zašlápnutí sněhové koule
EAGLE_POINTS = 350         # body za zašlápnutí orla
EAGLE_SIGHT_X = 110        # orel zaútočí, když je postava pod ním do této vzdálenosti do strany (px)
EAGLE_SIGHT_Y = 9 * 64     # ... a nejvýš takhle hluboko pod ním
STOMP_BOUNCE_SPEED = -0.95 * 1.5 ** 0.5   # odraz od zašlápnutého nepřítele: výška 1,5× skoku (rychlost √1,5×)
ICICLE_LEAD = 700          # rozjetému lišákovi se rampouch utrhne tolik ms dopředu
SLIDE_ACCEL = 0.0011       # zrychlení při sjíždění sněhového svahu (px/ms²)
SLIDE_MAX = 0.95           # nejvyšší rychlost na saních (běh je 0,5)
SLIDE_DECAY = 0.00025      # jak rychle se rozjetý lišák na rovině zpomalí na běžnou rychlost
SLIDE_DECAY_AIR = 0.00015  # ... a ve vzduchu (skok z můstku)
SNOW_UPHILL = 0.6          # do sněhového kopce jde lišák pomaleji (podíl běžné rychlosti)
SWIM_SPEED = 0.32          # pod vodou: nejvyšší rychlost do strany (px/ms)
SWIM_ACCEL = 0.0008        # ... rozjezd ve vodě
SWIM_DRAG = 0.0006         # ... a jak rychle se zastaví
SWIM_STROKE = -0.34        # tempo nahoru (mezerník) – rychlost vzhůru
WATER_GRAVITY = 0.0005     # ve vodě klesá pomalu
SWIM_SINK_MAX = 0.16       # nejvyšší rychlost klesání ve vodě (šipkou dolů dvojnásobná)
AIR_MAX = 12000            # zásoba vzduchu pod vodou (ms)
BUBBLE_AIR = 6000          # kolik vzduchu přidá bublina z průduchu (ms)
BUBBLE_EVERY = 1600        # jak často vypustí průduch bublinu (ms)
FISH_POINTS = 150          # body za zašlápnutou rybu
APPLE_POINTS = 50          # body za sebrané spadlé jablko
APPLE_SIGHT_X = 110        # jablko spadne, když je postava pod ním do této vzdálenosti do strany (px)
STUN_MS = 900              # jak dlouho je lišák po zásahu jablkem omráčený (ms)
WIND_CALM = (4000, 7000)   # jak dlouho je bezvětří mezi poryvy (ms, náhodně v rozmezí)
WIND_RISE = 900            # jak rychle se poryv rozfouká a zase utichne (ms)
WIND_GUST = 2600           # jak dlouho poryv fouká naplno (ms)
WIND_SPEED = 0.15          # jak silně poryv tlačí postavu do strany (px/ms; běh je 0,5)
WIND_GROUND = 0.6          # na zemi tlačí vítr slaběji; přikrčenou postavu (šipka dolů) neposune
WIND_STRONG = {"speed": 0.21, "calm": (3000, 5000), "gust": 2800}   # "# wind: strong": silný vítr
FIREFLY_POINTS = 50       # body za světlušku
MOSQUITO_POINTS = 100      # body za zašlápnutého komára
OWL_POINTS = 400           # body za zašlápnutou sovu
LIGHT_BASE = 230           # poloměr světla kolem postavy v tmavé úrovni (px)
LIGHT_BOOST = 170          # o kolik světluška světlo zvětší
LIGHT_BOOST_MS = 9000      # jak dlouho (poslední 2 s pomalu slábne)
SWAMP_SINK = 24            # jak hluboko (px) se dá zabořit nohama do bažiny, než se postava utopí
BAT_POINTS = 250           # body za zašlápnutí netopýra
SPIDER_POINTS = 200        # body za zašlápnutí pavouka
BAT_SIGHT_X = 150          # netopýr slétne, když je postava pod ním do této vzdálenosti do strany (px)
BAT_SIGHT_Y = 6 * 64       # ... a nejvýš takhle hluboko
SLOPE_LIFT = 6             # o kolik px nad šikmou hranou schodů stojí postava (aby nohy byly na schodech)
SLOPE_STICK = 20           # do jaké vzdálenosti (px) se postava na schodech „přilepí“ (chůze dolů)
WATER_DELAY = 2500         # voda se po startu / po smrti rozjede až po této době (ms)
WATER_MARGIN = 4 * 64      # po smrti začne voda nejméně takhle hluboko pod praporkem (px)
GATE_MS = 1400             # otevření vrat vodárny a zatmění (ms)
FADE_IN_MS = 600           # rozjasnění po vstupu do vodárny
ICE_ACCELERATION = 0.0007   # na ledu: pomalejší rozběh
ICE_FRICTION = 0.00025      # na ledu: dlouhé klouzání
CROUCH_BRAKE = 0.006       # brzdění při přikrčení šipkou dolů (zastaví z plné rychlosti za ~0,1 s)


class GameManager:
    def __init__(self, fullscreen=False, start_level=1):
        self.fullscreen = fullscreen
        flags = pygame.SCALED | (pygame.FULLSCREEN if fullscreen else 0)
        self.screen = pygame.display.set_mode(SCREEN_SIZE, flags)
        if not fullscreen:
            self.restore_window_size()
        pygame.display.set_caption("Furry Leap")
        self.resources = ResourceManager()
        self.renderer = TileMapRenderer(ResourceManager.load_image("background.png"))
        self.map = self.resources.load_next_map()
        self.audio = Audio()
        self.running = True
        self.jump_pressed = False      # jen první stisk (držení mezerníku neskáče dokola)
        self.paused = False
        self.level_done = 0            # > 0: úroveň dokončena, odpočet do další mapy (ms)
        # skóre: při smrti se vrátí na stav ze začátku mapy (hvězdy se objeví znovu)
        self.score = self.stars = self.notes = 0
        self.level_start = (0, 0, 0)
        self.lives = START_LIVES
        self.next_extra_life = EXTRA_LIFE_SCORE   # hranice se jen zvyšuje (život se nedá získat dvakrát)
        self.game_over = False
        self.ending = False            # závěrečná obrazovka po dohrání všech úrovní
        self.ending_time = 0
        self.confetti = []
        self.entering_name = False     # zadávání jména do tabulky
        self.name = ""
        self.scores_view = False       # tabulka nejlepších skóre
        self.highlight = None          # řádek tabulky, který se právě zapsal
        self.scores = self.load_scores()
        self.ready = 0                 # > 0: odpočet obrazovky "GET READY!"
        self.summary = None            # souhrn dokončené úrovně (slovník), čeká na Enter
        self.summary_time = 0
        self.level_totals = (0, 0)     # kolik hvězd a not je v aktuální mapě
        self.has_key = False           # lišák nese klíč
        self.collected = set()         # políčka sebraných věcí v této mapě (kvůli checkpointu)
        self.opened_doors = set()      # políčka otevřených dveří v této mapě
        self.checkpoint = None         # uložený stav u aktivního praporku (slovník)
        self.friend_found = False      # lišák už našel ovčáka: od další úrovně běží s ním
        self.found_now = False         # právě ho našel (nápis při oslavě)
        self.message = ""              # krátký nápis uprostřed (např. CHECKPOINT!)
        self.message_time = 0
        self.start_level = start_level  # od které úrovně se začíná (i po GAME OVER)
        self.title = True              # hra začíná úvodní obrazovkou
        self.title_time = 0
        self.character = "fox"         # zvolená postava: "fox" nebo "dog"
        self.title_chars = {name: (p.right.clone(), p.crouch_right.clone() if p.crouch_right else p.right.clone())
                            for name, p in self.resources.player_sprites.items()}
        self.title_grub = self.resources.grub_sprite.left.clone()
        self.title_grub_x = SCREEN_SIZE[0] + 50
        self.title_star = self.resources.coin_sprite.anim.clone()
        self.tile_grass = self.resources.tiles[1]      # tile_B
        self.tile_dirt = self.resources.tiles[0]       # tile_A
        self.hud_lives = {name: pygame.transform.scale(p.left.get_image(), (p.left.get_image().get_width() // 2,
                                                                           p.left.get_image().get_height() // 2))
                          for name, p in self.resources.player_sprites.items()}
        self.pixfont = PixelFont()
        self.hud_star = pygame.transform.scale(ResourceManager.load_image("star1.png"), (32, 32))
        self.hud_note = pygame.transform.scale(ResourceManager.load_image("music1.png"), (32, 32))
        self.hud_key = (ResourceManager.load_image("key1.png")
                        if os.path.exists("images/key1.png") else None)

    # --- vstup
    def handle_events(self):
        for event in pygame.event.get():
            if event.type == pygame.QUIT:
                self.running = False
            elif event.type == pygame.KEYDOWN:
                if event.key == pygame.K_q and event.mod & pygame.KMOD_CTRL and not WEB:
                    self.running = False
                elif self.entering_name:
                    self.name_key(event)
                elif self.scores_view:
                    if event.key in (pygame.K_RETURN, pygame.K_ESCAPE, pygame.K_SPACE):
                        self.back_to_title()
                elif self.ending:
                    if event.key == pygame.K_RETURN and self.ending_time > 1500:
                        self.finish_game()
                elif self.title and event.key == pygame.K_ESCAPE:
                    if not WEB:                               # v prohlížeči se hra neukončuje
                        self.running = False                  # Esc v úvodu = konec hry
                elif event.key == pygame.K_ESCAPE and self.paused:
                    self.paused = False                       # Esc v pauze = zpět do úvodu
                    self.back_to_title()
                elif self.title and event.key == pygame.K_h:
                    self.scores_view, self.highlight = True, None
                elif self.title and event.key in (pygame.K_LEFT, pygame.K_RIGHT):
                    chars = [c for c in ResourceManager.CHARACTERS if c in self.resources.player_sprites]
                    i = chars.index(self.character) + (1 if event.key == pygame.K_RIGHT else -1)
                    self.character = chars[i % len(chars)]
                    self.audio.play_prize()
                elif self.title and event.key == pygame.K_f and not WEB:
                    self.toggle_fullscreen()
                elif event.key == pygame.K_RETURN and self.game_over:
                    self.finish_game()
                elif event.key == pygame.K_RETURN and self.title:
                    self.title = False
                    self.new_game()
                elif (event.key in (pygame.K_RETURN, pygame.K_SPACE) and self.summary
                        and self.summary_time >= SUMMARY_MIN_MS):
                    self.next_level()
                elif event.key in (pygame.K_p, pygame.K_ESCAPE) and not (self.level_done or self.game_over or self.title
                                                       or self.summary or self.ready):
                    self.toggle_pause()
                elif event.key == pygame.K_SPACE and not self.paused and not self.title:
                    self.jump_pressed = True

    def toggle_fullscreen(self):
        """Přepne celou obrazovku / okno."""
        pygame.display.toggle_fullscreen()
        self.fullscreen = not self.fullscreen
        if not self.fullscreen:
            self.restore_window_size()

    @staticmethod
    def restore_window_size():
        """V okně původní velikost 1066 x 600 (režim SCALED by okno jinak sám zvětšil)."""
        window_cls = getattr(pygame, "Window", None)          # pygame-ce 2.5+
        if window_cls is None or WEB:                         # v prohlížeči okno neměníme (zčernalo by)
            return
        try:
            window = window_cls.from_display_module()
            window.size = SCREEN_SIZE
            window.position = pygame.WINDOWPOS_CENTERED
        except Exception:
            pass                                              # starší pygame: necháme, jak je

    def new_game(self):
        """Začne hru od úrovně start_level s plnými životy a nulovým skóre."""
        self.resources.set_character(self.character)
        self.resources.current_map = self.start_level - 1
        self.map = self.resources.load_next_map()
        self.score = self.stars = self.notes = 0
        self.level_start = (0, 0, 0)
        self.lives = START_LIVES
        self.next_extra_life = EXTRA_LIFE_SCORE
        self.game_over = False
        self.summary = None
        self.friend_found = False
        self.start_map()
        self.audio.resume_music()

    def start_map(self):
        """Po načtení mapy: spočítá hvězdy a noty a ukáže GET READY."""
        self.level_totals = (sum(isinstance(s, Star) for s in self.map.sprites),
                             sum(isinstance(s, Music) for s in self.map.sprites))
        self.level_start = (self.score, self.stars, self.notes)
        self.respawn_score = self.level_start    # skóre, na které se vrátí po ztrátě života
        self.has_key = False
        self.collected = set()
        self.opened_doors = set()
        self.checkpoint = None
        self.found_now = False
        self.ready = READY_MS
        self.water_wait = WATER_DELAY
        self.light_boost = 0       # světluška: zbývající čas většího světla
        self.air = AIR_MAX         # vzduch pod vodou
        self.wind_phase, self.wind_time, self.wind_dir = "calm", 3000, 1
        self.entering = 0          # odpočet otevírání vrat vodárny
        self.fade_in = 0


    def next_level(self):
        """Ze souhrnu do další úrovně (po poslední úrovni závěrečná obrazovka)."""
        self.summary = None
        if not os.path.exists(f"maps/map{self.resources.current_map + 1}.txt"):
            self.ending, self.ending_time, self.confetti = True, 0, []
            self.audio.play_goal()
            return
        self.map = self.resources.load_next_map()
        self.start_map()
        self.audio.resume_music()

    # --- tabulka nejlepších skóre
    @staticmethod
    def load_scores():
        try:
            with open(HIGHSCORE_FILE, encoding="utf-8") as f:
                data = json.load(f)
            return [d for d in data if isinstance(d, dict) and "score" in d][:MAX_SCORES]
        except (OSError, ValueError):
            return []

    def save_scores(self):
        try:
            with open(HIGHSCORE_FILE, "w", encoding="utf-8") as f:
                json.dump(self.scores, f, ensure_ascii=False, indent=1)
        except OSError as e:
            print("Could not save high scores:", e)

    def qualifies(self):
        return self.score > 0 and (len(self.scores) < MAX_SCORES or self.score > self.scores[-1]["score"])

    def finish_game(self):
        """Konec hry (GAME OVER nebo dohráno): zápis do tabulky, nebo rovnou tabulka."""
        self.game_over = self.ending = False
        self.audio.stop_buzz()
        if self.qualifies():
            self.entering_name, self.name = True, ""
        else:
            self.scores_view, self.highlight = True, None

    def name_key(self, event):
        if event.key == pygame.K_RETURN:
            name = self.name.strip() or {"fox": "RUSTY", "dog": "ROSIE"}.get(self.character, "PLAYER")
            entry = {"name": name.upper(), "score": self.score, "character": self.character,
                     "level": self.resources.current_map, "stars": self.stars}
            self.scores.append(entry)
            self.scores.sort(key=lambda d: d["score"], reverse=True)
            self.scores = self.scores[:MAX_SCORES]
            self.highlight = self.scores.index(entry) if entry in self.scores else None
            self.save_scores()
            self.entering_name, self.scores_view = False, True
        elif event.key == pygame.K_BACKSPACE:
            self.name = self.name[:-1]
        elif event.unicode and len(self.name) < NAME_LENGTH:
            ch = event.unicode.upper()
            if ch.isascii() and (ch.isalnum() or ch in " -"):
                self.name += ch

    def back_to_title(self):
        self.scores_view = False
        self.title, self.title_time = True, 0
        self.audio.resume_music()

    def add_score(self, points):
        """Přičte body; po překročení hranice EXTRA_LIFE_SCORE přidá život."""
        self.score += points
        while self.score >= self.next_extra_life:
            self.lives += 1
            self.next_extra_life += EXTRA_LIFE_SCORE
            self.audio.play_goal_short()

    def toggle_pause(self):
        self.paused = not self.paused
        if self.paused:
            self.audio.pause_music()
        else:
            self.audio.resume_music()

    def draw_text(self, text, scale, pos, color=(255, 252, 240), anchor="topleft"):
        """Text vlastním pixelovým písmem s tmavým obrysem (scale = velikost pixelu písma)."""
        img = self.pixfont.render(text, color, scale)
        self.screen.blit(img, img.get_rect(**{anchor: pos}))

    def draw_hud(self):
        """Skóre, životy a počet sebraných hvězd a not v horní části obrazovky."""
        sw = self.screen.get_width()
        self.draw_text(f"SCORE {self.score:06d}", 3, (12, 12))
        self.screen.blit(self.hud_lives[self.character], (12, 46))
        self.draw_text(f"x {self.lives}", 3, (58, 62))
        if self.has_key and self.hud_key is not None:
            self.screen.blit(self.hud_key, (120, 56))
        if self.map is not None and abs(getattr(self.map, "wind_force", 0)) > 0.03:
            # fouká vítr: nápis a šipka, kam fouká
            col = (255, 236, 200)
            self.draw_text("WIND", 3, (sw // 2 - 30, 12), col, anchor="midtop")
            d = 1 if self.map.wind_force > 0 else -1
            ax = sw // 2 + 40
            for i in range(3):                                         # trojitá šipka
                x0 = ax + d * (i * 14 - 14)
                pygame.draw.polygon(self.screen, col, [(x0 - d * 6, 14), (x0 + d * 6, 23), (x0 - d * 6, 32)])
        if self.map is not None and getattr(self.map, "surface_y", None) is not None and self.air < AIR_MAX:
            # zásoba vzduchu: řada bublinek, poslední tři červeně blikají
            n = int(10 * self.air / AIR_MAX + 0.999)
            for i in range(10):
                cx, cy = sw // 2 - 90 + i * 20, 26
                if i < n:
                    col = (230, 245, 255) if n > 3 else ((255, 120, 110) if (pygame.time.get_ticks() // 200) % 2 else (230, 245, 255))
                    pygame.draw.circle(self.screen, col, (cx, cy), 8, 2)
                    self.screen.fill(col, (cx - 3, cy - 4, 2, 2))
                else:
                    pygame.draw.circle(self.screen, (90, 110, 130), (cx, cy), 3)
        x = sw - 12
        for icon, count in ((self.hud_note, self.notes), (self.hud_star, self.stars)):
            self.draw_text(f"x {count}", 3, (x, 12), anchor="topright")
            x -= self.pixfont.size(f"x {count}", 3)[0] + 6 + icon.get_width()
            self.screen.blit(icon, (x, 9))
            x -= 18

    LOGO_COLORS = [(255, 226, 90), (255, 200, 60), (250, 160, 50), (240, 120, 44),
                   (226, 84, 44), (200, 56, 40), (170, 40, 36)]   # zlatá -> rezavě červená

    def draw_title(self, elapsed):
        """Úvodní obrazovka: logo, výběr postavy, housenka a blikající výzva."""
        self.title_time += elapsed
        t = self.title_time
        sw, sh = self.screen.get_size()
        ground_y = sh - 2 * TILE_SIZE

        # nebe s pomalu plujícími mraky (pozadí se houpe tam a zpět)
        self.screen.fill(TileMapRenderer.SKY_COLOR)
        bg = self.renderer.background
        if bg is not None:
            span = bg.get_width() - sw
            self.screen.blit(bg, (-int(span / 2 * (1 + math.sin(t / 9000))), 0))

        # tráva a hlína
        for x in range(0, sw + TILE_SIZE, TILE_SIZE):
            self.screen.blit(self.tile_grass, (x, ground_y))
            self.screen.blit(self.tile_dirt, (x, ground_y + TILE_SIZE))

        # výběr postavy: zvolená běží, druhá stojí přikrčená a ztmavená
        chars = [c for c in ResourceManager.CHARACTERS if c in self.title_chars]
        names = {"fox": "RUSTY", "dog": "ROSIE"}    # jména postav
        for i, name in enumerate(chars):
            cx = sw // 2 - 120 + i * 240 if len(chars) > 1 else sw // 2
            run, idle = self.title_chars[name]
            if name == self.character:
                run.update(elapsed)
                img = run.get_image()
            else:
                img = idle.get_image().copy()
                img.fill((90, 90, 110, 255), special_flags=pygame.BLEND_RGBA_MULT)
            self.screen.blit(img, img.get_rect(midbottom=(cx, ground_y)))
            if name == self.character and len(chars) > 1:
                bounce = int(4 * math.sin(t / 150))
                ay = ground_y - 50
                for side in (-1, 1):                 # žluté šipky vlevo a vpravo od zvolené postavy
                    tip = cx + side * (82 - bounce)
                    pts = [(tip, ay), (tip - side * 18, ay - 16), (tip - side * 18, ay + 16)]
                    pygame.draw.polygon(self.screen, (40, 22, 20), [(x + 3, y + 3) for x, y in pts])
                    pygame.draw.polygon(self.screen, (255, 214, 60), pts)
                self.draw_text(names.get(name, name), 3, (cx, ground_y + 32), (255, 252, 240), anchor="center")
        self.title_star.update(elapsed)
        star = self.title_star.get_image()
        self.screen.blit(star, (sw - 230, ground_y - 150 + int(8 * math.sin(t / 300))))
        self.title_grub.update(elapsed)
        self.title_grub_x -= 0.05 * elapsed
        if self.title_grub_x < -80:
            self.title_grub_x = sw + 50
        grub = self.title_grub.get_image()
        self.screen.blit(grub, (int(self.title_grub_x), ground_y - grub.get_height()))

        # logo: dva řádky s přechodem barev, stín a jemné pohupování
        bob = int(6 * math.sin(t / 500))
        for text, dx, y in (("FURRY", -60, 40), ("LEAP", 90, 150)):
            pos = (sw // 2 + dx, y + bob)
            shadow = self.pixfont.render(text, (40, 22, 20), 13, shade=False)
            self.screen.blit(shadow, shadow.get_rect(midtop=(pos[0] + 7, pos[1] + 9)))
            logo = self.pixfont.render(text, self.LOGO_COLORS[0], 13, gradient=self.LOGO_COLORS)
            self.screen.blit(logo, logo.get_rect(midtop=pos))

        # výzva bliká, ovládání dole
        if (t // 600) % 2 == 0:
            self.draw_text("Press Enter to start", 4, (sw // 2, 285), (255, 252, 240), anchor="midtop")
        self.draw_text("Left/Right: character    H: high scores" if WEB else
                       "Left/Right: character    H: high scores    F: fullscreen " + ("ON" if self.fullscreen else "OFF"),
                       2, (sw // 2, 335), (255, 236, 200), anchor="midtop")
        self.draw_text("Arrows: run   Down: crouch   Space: jump   P: pause" + ("" if WEB else "   Esc: quit"),
                       2, (sw // 2, sh - 20), (255, 236, 200), anchor="midbottom")

    def draw_backdrop(self, elapsed):
        """Pozadí pro obrazovky mimo hru: nebe s mraky a pruh trávy dole."""
        self.title_time += elapsed
        sw, sh = self.screen.get_size()
        self.screen.fill(TileMapRenderer.SKY_COLOR)
        bg = self.renderer.background
        if bg is not None:
            span = bg.get_width() - sw
            self.screen.blit(bg, (-int(span / 2 * (1 + math.sin(self.title_time / 9000))), 0))
        ground_y = sh - 2 * TILE_SIZE
        for x in range(0, sw + TILE_SIZE, TILE_SIZE):
            self.screen.blit(self.tile_grass, (x, ground_y))
            self.screen.blit(self.tile_dirt, (x, ground_y + TILE_SIZE))
        return ground_y

    def draw_ending_sunset(self, t):
        """Finále: západ slunce, kopule vodárny a na vrcholu lišák s Rosie. Vrací False, chybí-li obrázky."""
        if not hasattr(self, "_finale"):
            res = self.resources
            names = ("bg_sunset.png", "tower_big.png", "tile_R_towerout.png", "player6.png", "player7.png",
                     "dog6.png", "dog7.png")
            if all(os.path.exists(f"images/{n}") for n in names):
                im = {n: res.load_image(n) for n in names}
                fox = [pygame.transform.flip(im[n], True, False) for n in ("player6.png", "player7.png")]
                self._finale = (im["bg_sunset.png"], im["tower_big.png"], im["tile_R_towerout.png"],
                                fox, [im["dog6.png"], im["dog7.png"]])
            else:
                self._finale = None
        if self._finale is None:
            return False
        sky, tower, slab, fox, dog = self._finale
        sw, sh = self.screen.get_size()
        sky_x = -int((sky.get_width() - sw) * (0.5 + 0.1 * math.sin(t / 12000)))
        self.screen.blit(sky, (sky_x, 0))
        # sluneční záře pulzuje (slunce je v obrázku oblohy na x 1120, y 476)
        glow = pygame.Surface((sw, sh), pygame.SRCALPHA)
        r = 120 + int(10 * math.sin(t / 700))
        pygame.draw.circle(glow, (255, 220, 150, 40), (sky_x + 1120, 476), r)
        self.screen.blit(glow, (0, 0))
        summit_y = 360                                   # horní hrana plošinky na vrcholu
        tx = sw // 2 - tower.get_width() // 2
        ty = summit_y - TILE_SIZE
        self.screen.blit(tower, (tx, ty), pygame.Rect(0, 0, tower.get_width(), sh - ty))
        for k in (-1, 0, 1):                             # plošinka na vrcholu kopule
            self.screen.blit(slab, (sw // 2 - TILE_SIZE // 2 + k * TILE_SIZE, summit_y))
        frame = (t // 500) % 2
        hop = int(abs(math.sin(t / 300)) * 18) if (t // 2400) % 2 else 0
        f, d = fox[frame], dog[1 - frame]
        self.screen.blit(f, f.get_rect(midbottom=(sw // 2 - 52, summit_y - hop)))
        self.screen.blit(d, d.get_rect(midbottom=(sw // 2 + 52, summit_y - (18 - hop if hop else 0))))
        # srdíčko mezi nimi
        s = 1.0 + 0.15 * math.sin(t / 200)
        hx, hy = sw // 2, summit_y - 120 - int(8 * math.sin(t / 600))
        for cx, cy, rr in ((-7, 0, 8), (7, 0, 8)):
            pygame.draw.circle(self.screen, (232, 56, 72), (hx + int(cx * s), hy + int(cy * s)), int(rr * s))
        pygame.draw.polygon(self.screen, (232, 56, 72), [(hx - int(15 * s), hy + 3), (hx + int(15 * s), hy + 3),
                                                       (hx, hy + int(20 * s))])
        # třpytky stoupají do nebe
        if len(self.confetti) < 40:
            self.confetti.append([random.uniform(0, sw), sh + 10, random.uniform(-0.01, 0.01),
                                  -random.uniform(0.03, 0.08), random.choice(
                                      [(255, 236, 170), (255, 200, 140), (255, 255, 255)])])
        for c in self.confetti:
            c[0] += c[2] * 16 + math.sin((t + c[0] * 7) / 400) * 0.4
            c[1] += c[3] * 16
            if c[1] < -10:
                c[1] = sh + 10
            if (int(t / 150 + c[0]) % 3):
                self.screen.fill(c[4], (int(c[0]), int(c[1]), 4, 4))
        self.draw_text("Congratulations!", 7, (sw // 2, 60), (255, 236, 160), anchor="center")
        self.draw_text("Rusty and Rosie made it to the top!", 3, (sw // 2, 116), anchor="center")
        self.draw_text(f"Score {self.score:06d}", 4, (sw // 2, 160), anchor="center")
        star = pygame.transform.scale(self.hud_star, (36, 36))
        text = self.pixfont.render(f"x {self.stars}", (255, 252, 240), 3)
        x = sw // 2 - (star.get_width() + 10 + text.get_width()) // 2
        self.screen.blit(star, (x, 188))
        self.screen.blit(text, (x + star.get_width() + 10, 194))
        if t > 1500 and (t // 600) % 2 == 0:
            self.draw_text("Press Enter", 3, (sw // 2, sh - 40), (255, 236, 160), anchor="center")
        return True

    def draw_ending(self, elapsed):
        """Závěrečná obrazovka: gratulace, konfety a postava, která radostí skáče."""
        self.ending_time += elapsed
        t = self.ending_time
        if self.draw_ending_sunset(t):
            return
        ground_y = self.draw_backdrop(elapsed)
        sw, sh = self.screen.get_size()
        # konfety
        if len(self.confetti) < 120:
            self.confetti.append([random.uniform(0, sw), -10, random.uniform(-0.04, 0.04),
                                  random.uniform(0.08, 0.2), random.choice(
                                      [(255, 214, 60), (232, 56, 72), (100, 182, 62), (70, 120, 230), (255, 120, 180)])])
        for c in self.confetti:
            c[0] += c[2] * elapsed + math.sin((t + c[0]) / 300) * 0.5
            c[1] += c[3] * elapsed
            if c[1] > ground_y:
                c[1] = -10
            self.screen.fill(c[4], (int(c[0]), int(c[1]), 6, 6))
        # postava skáče radostí na místě
        run, _ = self.title_chars[self.character]
        p = self.resources.player_sprites[self.character]
        jump = (p.jump_right or p.right).get_image()
        hop = abs(math.sin(t / 260)) * 70
        img = jump if hop > 10 else run.get_image()
        self.screen.blit(img, img.get_rect(midbottom=(sw // 2, ground_y - int(hop))))
        self.draw_text("Congratulations!", 7, (sw // 2, 80), (255, 214, 60), anchor="center")
        self.draw_text("You finished all levels!", 3, (sw // 2, 140), anchor="center")
        self.draw_text(f"Score {self.score:06d}", 5, (sw // 2, 200), anchor="center")
        star = pygame.transform.scale(self.hud_star, (48, 48))
        text = self.pixfont.render(f"x {self.stars}", (255, 252, 240), 4)
        x = sw // 2 - (star.get_width() + 10 + text.get_width()) // 2
        self.screen.blit(star, (x, 238))
        self.screen.blit(text, (x + star.get_width() + 10, 246))
        if t > 1500 and (t // 600) % 2 == 0:
            self.draw_text("Press Enter", 3, (sw // 2, 320), (255, 214, 60), anchor="center")

    def draw_name_entry(self, elapsed):
        ground_y = self.draw_backdrop(elapsed)
        sw, sh = self.screen.get_size()
        shade = pygame.Surface((sw, sh), pygame.SRCALPHA)
        shade.fill((20, 12, 30, 120))
        self.screen.blit(shade, (0, 0))
        self.draw_text("New high score!", 7, (sw // 2, 100), (255, 214, 60), anchor="center")
        self.draw_text(f"Score {self.score:06d}", 5, (sw // 2, 180), anchor="center")
        self.draw_text("Enter your name:", 3, (sw // 2, 250), anchor="center")
        cursor = "-" if (self.title_time // 400) % 2 == 0 and len(self.name) < NAME_LENGTH else " "
        box = pygame.Rect(0, 0, 520, 70)
        box.center = (sw // 2, 310)
        pygame.draw.rect(self.screen, (40, 22, 20), box.inflate(8, 8))
        pygame.draw.rect(self.screen, (86, 62, 66), box)
        self.draw_text((self.name + cursor) or cursor, 6, box.center, (255, 252, 240), anchor="center")
        self.draw_text("Enter: save    Backspace: delete", 2, (sw // 2, 380), (255, 236, 200), anchor="center")

    def draw_scores(self, elapsed):
        self.draw_backdrop(elapsed)
        sw, sh = self.screen.get_size()
        shade = pygame.Surface((sw, sh), pygame.SRCALPHA)
        shade.fill((20, 12, 30, 140))
        self.screen.blit(shade, (0, 0))
        self.draw_text("High scores", 7, (sw // 2, 60), (255, 214, 60), anchor="center")
        if not self.scores:
            self.draw_text("No scores yet", 4, (sw // 2, 250), anchor="center")
        for i, d in enumerate(self.scores):
            y = 112 + i * 38
            color = (255, 214, 60) if i == self.highlight else (255, 252, 240)
            self.draw_text(f"{i + 1}.", 3, (260, y), color, anchor="topright")
            icon = self.hud_lives.get(d.get("character"))
            if icon is not None:
                small = pygame.transform.scale(icon, (icon.get_width() * 2 // 3, icon.get_height() * 2 // 3))
                self.screen.blit(small, (278, y - 4))
            self.draw_text(str(d.get("name", "?"))[:NAME_LENGTH], 3, (320, y), color)
            self.draw_text(f"Level {d.get('level', 1)}", 3, (600, y), color)
            self.draw_text(f"{d['score']:06d}", 3, (880, y), color, anchor="topright")
        if (self.title_time // 600) % 2 == 0:
            self.draw_text("Press Enter", 3, (sw // 2, sh - 40), (255, 214, 60), anchor="center")

    def draw_summary(self):
        """Souhrn dokončené úrovně."""
        sw, sh = self.screen.get_size()
        shade = pygame.Surface((sw, sh), pygame.SRCALPHA)
        shade.fill((20, 12, 30, 170))
        self.screen.blit(shade, (0, 0))
        s = self.summary
        self.draw_text(f"LEVEL {s['level']} COMPLETE", 7, (sw // 2, 110), (255, 214, 60), anchor="center")
        rows = [(self.hud_star, f"{s['stars']} / {s['stars_total']}")]
        if s["notes_total"]:
            rows.append((self.hud_note, f"{s['notes']} / {s['notes_total']}"))
        y = 200
        for icon, text in rows:
            img = self.pixfont.render(text, (255, 252, 240), 5)
            total = icon.get_width() * 2 + 20 + img.get_width()
            x = sw // 2 - total // 2
            self.screen.blit(pygame.transform.scale(icon, (64, 64)), (x, y - 8))
            self.screen.blit(img, (x + 84, y))
            y += 80
        if s["stars_total"] and s["stars"] == s["stars_total"]:
            self.draw_text("All stars collected!", 3, (sw // 2, y + 5), (255, 214, 60), anchor="center")
            y += 40
        self.draw_text(f"Points {s['points']}", 4, (sw // 2, y + 20), anchor="center")
        if self.summary_time >= SUMMARY_MIN_MS and (self.summary_time // 600) % 2 == 0:
            self.draw_text("Press Enter to continue", 3, (sw // 2, sh - 70), (255, 214, 60), anchor="center")

    def draw_ready(self):
        """LEVEL N - GET READY! před začátkem úrovně."""
        sw, sh = self.screen.get_size()
        self.draw_text(f"LEVEL {self.resources.current_map}", 9, (sw // 2, sh // 3), (255, 214, 60), anchor="center")
        self.draw_text("Get ready!", 5, (sw // 2, sh // 3 + 80), anchor="center")

    def draw_level_done(self):
        """Nápis po dosažení srdce."""
        sw, sh = self.screen.get_size()
        if self.found_now:
            self.draw_text("You found your friend!", 6, (sw // 2, sh // 3), (255, 214, 60), anchor="center")
            self.draw_text("From now on you run together", 3, (sw // 2, sh // 3 + 60), anchor="center")
        else:
            self.draw_text("LEVEL COMPLETE!", 7, (sw // 2, sh // 3), (255, 214, 60), anchor="center")
            self.draw_text("Well done!", 4, (sw // 2, sh // 3 + 70), anchor="center")

    def draw_game_over(self):
        """Konec hry: ztmavená obrazovka, výsledné skóre a jak hrát znovu."""
        sw, sh = self.screen.get_size()
        shade = pygame.Surface((sw, sh), pygame.SRCALPHA)
        shade.fill((20, 12, 30, 150))
        self.screen.blit(shade, (0, 0))
        self.draw_text("GAME OVER", 9, (sw // 2, sh // 2 - 60), (232, 56, 72), anchor="center")
        self.draw_text(f"Score {self.score:06d}", 4, (sw // 2, sh // 2 + 15), anchor="center")
        self.draw_text("Press Enter", 3, (sw // 2, sh // 2 + 70),
                       (255, 214, 60), anchor="center")

    def draw_pause(self):
        """Ztmaví obrazovku a napíše doprostřed PAUSED."""
        sw, sh = self.screen.get_size()
        shade = pygame.Surface((sw, sh), pygame.SRCALPHA)
        shade.fill((20, 12, 30, 140))
        self.screen.blit(shade, (0, 0))
        self.draw_text("PAUSED", 8, (sw // 2, sh // 2 - 30), anchor="center")
        self.draw_text("Press P to continue", 3, (sw // 2, sh // 2 + 40), anchor="center")
        self.draw_text("Esc: back to menu", 3, (sw // 2, sh // 2 + 80), anchor="center")

    def check_input(self, elapsed):
        player = self.map.player
        if getattr(player, "stun", 0) > 0 and player.is_alive():
            player.stun -= elapsed                     # omráčený: neovládá se, jen dobrzdí
            player.crouching = False
            player.dx = self.approach_speed(player.dx, 0.0, elapsed)
            self.jump_pressed = False
            return
        if player.is_alive():
            keys = pygame.key.get_pressed()
            target = 0.0                       # rychlost, ke které hráč směřuje
            if keys[pygame.K_LEFT]:
                target -= player.get_max_speed()
            if keys[pygame.K_RIGHT]:
                target += player.get_max_speed()
            # šipka dolů na zemi: lišák se přikrčí a rychle zabrzdí
            player.crouching = keys[pygame.K_DOWN] and player.on_ground
            player.want_up = keys[pygame.K_UP]          # na rozcestí schodů: šipka nahoru = schody nahoru
            if self.in_water(player):
                # pod vodou: plave pomaleji, mezerník = tempo nahoru, šipky nahoru/dolů = plavat nahoru/dolů
                player.crouching = False
                player.dx = self.approach_speed(player.dx, target * SWIM_SPEED / player.get_max_speed(),
                                                elapsed, SWIM_DRAG, SWIM_ACCEL)
                head_out = player.y + 30 < self.map.surface_y
                if self.jump_pressed:
                    if head_out:
                        player.jump(True)                  # z hladiny vyskočí na břeh
                    else:
                        player.dy = min(player.dy, SWIM_STROKE)
                        player.on_ground = False
                if keys[pygame.K_UP] and not head_out:
                    player.dy = max(player.dy - 0.0012 * elapsed, -0.22)
                if keys[pygame.K_DOWN]:
                    player.dy = min(player.dy + 0.0012 * elapsed, SWIM_SINK_MAX * 2)
                self.jump_pressed = False
                return
            if player.crouching:
                target = 0.0
            if self.jump_pressed and keys[pygame.K_DOWN] and (self.on_oneway(player) or getattr(player, "riding", None)
                                                              or getattr(player, "on_slope", False)):
                player.drop_through = 250            # šipka dolů + skok: seskočí z mraku/větve
                player.on_ground = False
            elif self.jump_pressed:
                player.jump(False)
            # proměnná výška skoku: když hráč pustí mezerník ještě při stoupání,
            # zpomalí se a skok je nižší (platí i pro odraz od nepřítele)
            if player.dy >= 0:
                player.sprung = False                  # výskok z trampolíny skončil
            if not keys[pygame.K_SPACE] and player.dy < JUMP_CUT_SPEED and not getattr(player, "sprung", False):
                player.dy = JUMP_CUT_SPEED
            on_ice = player.on_ground and self.standing_on_ice(player)
            if on_ice:
                brake = CROUCH_BRAKE * 0.25 if player.crouching else ICE_FRICTION
                accel = ICE_ACCELERATION
            else:
                brake = CROUCH_BRAKE if player.crouching else FRICTION
                accel = ACCELERATION
            down = getattr(player, "slope_snow", 0) if getattr(player, "on_slope", False) else 0
            limit = player.get_max_speed()
            if down:
                # sněhový svah: z kopce lišák klouže a zrychluje, do kopce jde pomalu, šipka dolů brzdí
                if player.crouching:
                    player.dx = self.approach_speed(player.dx, 0.0, elapsed, CROUCH_BRAKE * 0.5, accel)
                elif player.dx * down < 0 and abs(player.dx) > abs(target) * SNOW_UPHILL:
                    player.dx += down * SLIDE_ACCEL * elapsed   # do kopce setrvačností: brzdí ho jen svah
                elif target * down < 0:
                    player.dx = self.approach_speed(player.dx, target * SNOW_UPHILL, elapsed, brake, accel)
                    player.dx += down * SLIDE_ACCEL * 0.25 * elapsed
                else:
                    player.dx += down * SLIDE_ACCEL * elapsed
                    if player.dx * down > SLIDE_MAX:
                        player.dx = down * SLIDE_MAX
            elif abs(player.dx) > limit and not player.crouching and (target == 0 or player.dx * target > 0):
                # rozjetý ze svahu: rychlost nad běžné maximum jen pomalu opadá (dlouhý skok z můstku)
                decay = SLIDE_DECAY if player.on_ground else SLIDE_DECAY_AIR
                sign = 1 if player.dx > 0 else -1
                player.dx = sign * max(limit, abs(player.dx) - decay * elapsed)
            else:
                player.dx = self.approach_speed(player.dx, target, elapsed, brake, accel)
        self.jump_pressed = False

    @staticmethod
    def approach_speed(dx, target, elapsed, brake=FRICTION, accel=ACCELERATION):
        """Setrvačnost: rychlost se k cílové blíží postupně, ne skokem."""
        if target == 0:
            step = brake * elapsed                     # klouže a brzdí
        elif dx * target < 0:
            step = (accel + brake) * elapsed           # otočka: brzdí i zrychluje zároveň
        else:
            step = accel * elapsed                     # rozběh
        if dx < target:
            return min(dx + step, target)
        return max(dx - step, target)

    # --- kolize
    def get_tile_collision(self, sprite, new_x, new_y, old_bottom=None):
        """První dlaždice, do které by sprite při přesunu narazil (nebo None).

        Za levým a pravým okrajem mapy je neviditelná zeď.
        Mraky a větve (oneway) jsou pevné jen pro pád shora: old_bottom = spodek spritu
        před pohybem dolů; jinak se jimi prochází."""
        oneway = self.resources.oneway_tiles
        dropping = getattr(sprite, "drop_through", 0) > 0
        from_x, from_y = min(sprite.x, new_x), min(sprite.y, new_y)
        to_x, to_y = max(sprite.x, new_x), max(sprite.y, new_y)
        from_tile_x = pixels_to_tiles(from_x)
        from_tile_y = pixels_to_tiles(from_y)
        to_tile_x = pixels_to_tiles(to_x + sprite.width - 1)
        to_tile_y = pixels_to_tiles(to_y + sprite.height - 1)
        for x in range(from_tile_x, to_tile_x + 1):
            for y in range(from_tile_y, to_tile_y + 1):
                if x < 0 or x >= self.map.width:
                    return x, y
                t = self.map.get_tile(x, y)
                if t is None:
                    continue
                if isinstance(sprite, Player) and getattr(sprite, "on_slope", False) and (x, y) in self.map.soft_fill:
                    continue                          # zem těsně pod sněhovým svahem: lišák stojí na svahu
                if isinstance(sprite, Player) and getattr(sprite, "on_slope", False) \
                        and getattr(sprite, "slope_snow", 0):
                    feet = sprite.y + sprite.height
                    if feet - 44 < tiles_to_pixels(y) < feet:
                        continue                      # na sněhovém svahu: hrana roviny vedle svahu nepřekáží
                if t in oneway:
                    if old_bottom is None or dropping or old_bottom > tiles_to_pixels(y) + 0.5:
                        continue                      # zespodu / do boku / seskok: průchozí
                    if isinstance(sprite, (Bat, Mosquito)) and sprite.is_flying():
                        continue                      # sova vzlétne z větve, netopýr proletí mrakem
                return x, y
        return None

    def area_free(self, x, y, w, h):
        """Je obdélník volný (bez pevných dlaždic)?"""
        for tx in range(pixels_to_tiles(x), pixels_to_tiles(x + w - 1) + 1):
            for ty in range(pixels_to_tiles(y), pixels_to_tiles(y + h - 1) + 1):
                if tx < 0 or tx >= self.map.width:
                    return False
                t = self.map.get_tile(tx, ty)
                if t is not None and t not in self.resources.oneway_tiles and (tx, ty) not in self.map.soft_fill:
                    return False
        return True

    def spikes_below(self, col, row):
        """Co leží pod sloupcem col od řádku row dolů: True = ostny nebo bezedno, False = pevná zem."""
        for r in range(row, self.map.height):
            t = self.map.get_tile(col, r)
            if t is not None:
                return t in self.resources.spike_tiles
        return True                                    # pod mapou není nic: taky nebezpečí

    def standing(self, creature):
        """Stojí tvor na zemi (je pod jeho středem dlaždice)?"""
        row = pixels_to_tiles(creature.y + creature.height)
        return self.map.get_tile(pixels_to_tiles(creature.x + creature.width / 2), row) is not None

    def danger_ahead(self, creature, left, distance):
        """Je v daném směru do vzdálenosti distance (px) díra s ostny?"""
        row = pixels_to_tiles(creature.y + creature.height)        # řádek pod nohama
        front = creature.x - 1 if left else creature.x + creature.width
        end = front - distance if left else front + distance
        first, last = sorted((pixels_to_tiles(front), pixels_to_tiles(end)))
        for col in range(first, last + 1):
            if self.map.get_tile(col, row) is None and self.spikes_below(col, row):
                return True
        return False

    def avoid_spikes(self, creature, elapsed):
        if not self.standing(creature):
            return
        if isinstance(creature, Frog):
            # žába se rozhoduje těsně před skokem: doskočí asi 2 dlaždice daleko
            if creature.awake and creature.wait + elapsed >= creature.HOP_INTERVAL:
                reach = tiles_to_pixels(3)
                if self.danger_ahead(creature, creature.facing_left, reach):
                    if self.danger_ahead(creature, not creature.facing_left, reach):
                        creature.wait = 0                      # díra na obě strany: zůstane sedět
                    else:
                        creature.facing_left = not creature.facing_left
        elif creature.dx != 0:
            # housenka se na kraji díry otočí
            if self.danger_ahead(creature, creature.dx < 0, 1):
                creature.collide_horizontal()

    def on_spikes(self, creature, row):
        """Stojí tvor (svými nohami) na dlaždici s ostny v daném řádku?"""
        spikes = self.resources.spike_tiles
        if not spikes:
            return False
        first = pixels_to_tiles(creature.x)
        last = pixels_to_tiles(creature.x + creature.width - 1)
        return any(self.map.get_tile(x, row) in spikes for x in range(first, last + 1))

    @staticmethod
    def is_collision(s1, s2):
        if s1 is s2:
            return False
        if isinstance(s1, Creature) and not s1.is_alive():
            return False
        if isinstance(s2, Creature) and not s2.is_alive():
            return False
        s1x, s1y = round_half_up(s1.x), round_half_up(s1.y)
        s2x, s2y = round_half_up(s2.x), round_half_up(s2.y)
        return (s1x < s2x + s2.width and s2x < s1x + s1.width and
                s1y < s2y + s2.height and s2y < s1y + s1.height)

    def get_creature_collision(self, creature):
        """Jiný živý nepřítel, se kterým se tvor překrývá (nebo None)."""
        for other in self.map.sprites:
            if isinstance(other, Creature) and self.is_collision(creature, other):
                return other
        return None

    def get_sprite_collision(self, sprite):
        for other in self.map.sprites:
            if self.is_collision(sprite, other):
                return other
        return None

    # --- jeden krok hry
    def update(self, elapsed):
        if self.level_done:                        # oslava: svět stojí, běží jen odpočet
            self.level_done -= elapsed
            self.map.player.update(elapsed)        # lišák dál dýchá (animace)
            for sp in self.map.sprites:
                if isinstance(sp, Friend):
                    sp.update(elapsed)                 # ovčák radostně skáče
            if self.level_done <= 0:
                self.level_done = 0
                s0, st0, n0 = self.level_start
                self.summary = {"level": self.resources.current_map,
                                "stars": self.stars - st0, "stars_total": self.level_totals[0],
                                "notes": self.notes - n0, "notes_total": self.level_totals[1],
                                "points": self.score - s0}
                self.summary_time = 0
            return
        if self.summary:                           # souhrn: čeká se na Enter
            self.summary_time += elapsed
            return
        if self.ready:                             # GET READY: svět stojí
            self.ready = max(0, self.ready - elapsed)
            self.map.player.update(elapsed)
            return
        if self.game_over:
            return
        player = self.map.player
        if player.state == Creature.STATE_DEAD:
            self.lives -= 1
            self.score, self.stars, self.notes = self.respawn_score
            if self.lives <= 0:
                self.lives = 0
                self.game_over = True
                self.audio.pause_music()
            else:
                self.map = self.resources.reload_map()
                self.has_key = False
                self.collected, self.opened_doors = set(), set()
                self.water_wait = WATER_DELAY
                if self.checkpoint:
                    self.restore_checkpoint()
            return
        if self.entering:                          # vrata vodárny se otevírají, obraz tmavne
            self.entering -= elapsed
            self.map.player.update(elapsed)
            if self.entering <= 0:
                self.enter_next_part()
            return
        if self.fade_in:
            self.fade_in = max(0, self.fade_in - elapsed)

        self.check_input(elapsed)
        self.move_platforms(player, elapsed)
        player.ground_prev = player.on_ground          # stál na zemi před tímto krokem?
        old_bottom = player.y + player.height
        self.update_creature(player, elapsed)
        self.land_on_platforms(player, old_bottom)
        self.snap_to_slopes(player, old_bottom)
        player.update(elapsed)
        self.update_water(player, elapsed)
        self.check_swamp(player)
        self.update_apples(player, elapsed)
        self.update_air(player, elapsed)
        self.update_wind(elapsed)
        self.check_tower_gate(player)
        if self.map.dark:                          # světlo kolem postavy; světluška ho zvětší
            self.light_boost = max(0, self.light_boost - elapsed)
            self.map.light_radius = LIGHT_BASE + LIGHT_BOOST * min(1.0, self.light_boost / 2000)
        self.update_tiles(elapsed)
        self.update_cave(elapsed)
        if getattr(player, "drop_through", 0) > 0:
            player.drop_through -= elapsed
        # pád pod mapu (do hlubiny) = ztráta života; nepřátelé zmizí
        bottom = tiles_to_pixels(self.map.height)
        if player.is_alive() and player.y > bottom + TILE_SIZE:
            player.set_state(Creature.STATE_DEAD)
            self.audio.play_boop()
        for s in list(self.map.sprites):
            if s.y > bottom + 4 * TILE_SIZE:
                self.map.sprites.remove(s)
        self.update_eagles()
        self.update_bats()

        for sprite in list(self.map.sprites):          # kopie: během cyklu se odebírá
            if isinstance(sprite, Creature):
                if sprite.state == Creature.STATE_DEAD:
                    self.map.sprites.remove(sprite)
                    continue
                self.update_creature(sprite, elapsed)
            sprite.update(elapsed)

    def update_creature(self, creature, elapsed):
        # gravitace (létající tvor jí nepodléhá)
        if not creature.is_flying():
            if isinstance(creature, Player) and self.in_water(creature) and creature.is_alive():
                creature.dy += WATER_GRAVITY * elapsed     # ve vodě klesá pomalu
                if creature.dy > SWIM_SINK_MAX and not pygame.key.get_pressed()[pygame.K_DOWN]:
                    creature.dy = max(SWIM_SINK_MAX, creature.dy - 0.002 * elapsed)
            else:
                creature.dy += GRAVITY * elapsed

        # umírající hráč propadne vším dolů (dlaždice ho nezastaví)
        if isinstance(creature, Player) and creature.state == Creature.STATE_DYING:
            creature.set_y(creature.y + creature.dy * elapsed)
            return

        # pozemní nepřátelé se vyhýbají dírám s ostny
        if not isinstance(creature, Player) and creature.is_alive() and not creature.is_flying():
            self.avoid_spikes(creature, elapsed)

        # vodorovný pohyb (poryv větru postavu tlačí do strany)
        dx = creature.dx
        if isinstance(creature, Player) and self.map.wind_force and creature.is_alive() \
                and not getattr(creature, "riding", None):
            if not creature.on_ground:
                dx += self.map.wind_force                  # ve vzduchu fouká naplno
            elif not creature.crouching:
                dx += self.map.wind_force * WIND_GROUND    # na zemi méně; přikrčený (šipka dolů) odolá
        old_x = creature.x
        new_x = creature.x + dx * elapsed
        tile = self.get_tile_collision(creature, new_x, creature.y)
        if tile is not None and (getattr(creature, "on_slope", False)
                                 or (isinstance(creature, Player) and getattr(creature, "ground_prev", False))):
            # nahoře na schodech / na konci svahu: malý schůdek na podestu se překročí
            top = tiles_to_pixels(tile[1])
            feet = creature.y + creature.height
            step = 28 if getattr(creature, "on_slope", False) else 12
            if 0 <= feet - top <= step and self.area_free(new_x, top - creature.height, creature.width, creature.height):
                creature.set_y(top - creature.height)
                creature.on_ground = True
                tile = None
        if tile is None:
            creature.set_x(new_x)
        else:
            if dx > 0:
                creature.set_x(tiles_to_pixels(tile[0]) - creature.width)
            elif dx < 0:
                creature.set_x(tiles_to_pixels(tile[0] + 1))
            if isinstance(creature, Player):
                self.try_open_door(tile)
            creature.collide_horizontal()
        if isinstance(creature, Player):
            if getattr(creature, "on_slope", False) and creature.dy >= 0:
                self.follow_slope(creature)          # na schodech jde nahoru/dolů spolu s krokem
            self.check_player_collision(creature, False)
        elif creature.is_alive() and not isinstance(creature, (Bat, Mosquito)):
            # nepřátelé se navzájem neprocházejí: při nárazu couvnou a otočí se
            # (netopýři, sovy a komáři létají nad ostatními)
            other = self.get_creature_collision(creature)
            if other is not None and (creature.dx > 0) == (other.x > creature.x):
                creature.set_x(old_x)
                creature.collide_horizontal()

        # svislý pohyb
        dy = creature.dy
        old_y = creature.y
        new_y = old_y + dy * elapsed
        tile = self.get_tile_collision(creature, creature.x, new_y,
                                       old_y + creature.height if dy > 0 else None)
        if tile is None:
            creature.set_y(new_y)
        else:
            if dy > 0:
                creature.set_y(tiles_to_pixels(tile[1]) - creature.height)
            elif dy < 0:
                creature.set_y(tiles_to_pixels(tile[1] + 1))
            creature.collide_vertical()
            if dy < 0 and isinstance(creature, Player) and creature.is_alive():
                self.hit_bricks(creature, tile[1])           # hlavou do cihly zespodu
            if dy > 0 and self.on_spikes(creature, tile[1]):
                creature.set_state(Creature.STATE_DYING)     # dopadl na ostny
        if isinstance(creature, Player):
            can_kill = old_y < creature.y          # hráč padá = může skočit nepříteli na hlavu
            self.check_player_collision(creature, can_kill)

    # --- interaktivní dlaždice
    def player_columns(self, creature):
        return range(pixels_to_tiles(creature.x), pixels_to_tiles(creature.x + creature.width - 1) + 1)

    def hit_bricks(self, player, row):
        brick = self.resources.brick_tile
        if brick is None:
            return
        for col in self.player_columns(player):
            if self.map.get_tile(col, row) is brick:
                self.break_tile(col, row)
                self.add_score(BRICK_POINTS)
                self.audio.play_boop()

    def break_tile(self, x, y):
        """Odstraní dlaždici a rozletí ji na čtyři úlomky."""
        image = self.map.get_tile(x, y)
        self.map.set_tile(x, y, None)
        half = TILE_SIZE // 2
        for i, (qx, qy) in enumerate(((0, 0), (1, 0), (0, 1), (1, 1))):
            piece = image.subsurface((qx * half, qy * half, half, half))
            dx = (-0.16 if qx == 0 else 0.16) * (1.3 if i % 3 == 0 else 1.0)
            dy = -0.55 if qy == 0 else -0.35
            self.map.debris.append([tiles_to_pixels(x) + qx * half, tiles_to_pixels(y) + qy * half,
                                    dx, dy, piece, 1500])
        return image

    # --- pohyblivé plošiny a trampolíny
    def move_platforms(self, player, elapsed):
        """Posune plošiny; kdo na plošině stojí, jede s ní."""
        riding = getattr(player, "riding", None)
        for pl in self.map.platforms:
            if isinstance(pl, LilyPad):
                pl.ridden = pl is riding and player.is_alive()
            dx, dy = pl.move(elapsed)
            if pl is riding and player.is_alive():
                if self.get_tile_collision(player, player.x + dx, player.y) is None:
                    player.set_x(player.x + dx)
                player.set_y(player.y + dy)
        for sp in self.map.springs:
            sp.pressed -= elapsed

    def land_on_platforms(self, player, old_bottom):
        """Dopad shora na pohyblivou plošinu nebo trampolínu."""
        prev = getattr(player, "riding", None)
        player.riding = None
        if not player.is_alive() or player.dy < 0 or getattr(player, "drop_through", 0) > 0:
            return
        bottom = player.y + player.height
        left, right = player.x, player.x + player.width
        hits = [pl for pl in self.map.platforms
                if left < pl.x + pl.width and right > pl.x and old_bottom <= pl.y + 6 and bottom >= pl.y]
        if hits:
            # stojí-li už na plošině, zůstane na ní (houpačky se míjejí těsně u sebe);
            # jinak vybere tu, nad kterou je víc tělem
            pl = prev if prev in hits else max(hits, key=lambda p: min(right, p.x + p.width) - max(left, p.x))
            player.set_y(pl.y - player.height)
            player.dy = 0
            player.on_ground = True
            player.riding = pl
            return
        for sp in self.map.springs:
            top = sp.top()
            if left < sp.x + sp.width - 6 and right > sp.x + 6 and old_bottom <= top + 6 and bottom >= top:
                player.set_y(top - player.height)
                player.dy = Spring.BOUNCE_SPEED          # vystřelí vysoko
                player.on_ground = False
                player.sprung = True
                sp.pressed = Spring.PRESS_MS
                self.audio.play_boop()
                return

    # --- šikmé schody
    def slope_surface(self, x, row):
        """Výška povrchu schodů (px) v místě x, pokud je v daném řádku šikmá dlaždice."""
        col = pixels_to_tiles(x)
        d = self.map.slopes.get((col, row))
        if d is None:
            return None
        fx = x - tiles_to_pixels(col)
        rise = fx if d > 0 else TILE_SIZE - fx
        lift = 0 if (col, row) in self.map.snow_slopes or (col, row) in self.map.rainbow_slopes else SLOPE_LIFT
        return tiles_to_pixels(row + 1) - rise - lift

    def follow_slope(self, creature):
        """Po kroku do strany posune postavu na schodech na novou výšku schodu."""
        feet = creature.y + creature.height
        cx = creature.x + creature.width / 2
        row0 = pixels_to_tiles(feet)
        near = [s for s in (self.slope_surface(cx, r) for r in (row0 - 1, row0, row0 + 1))
                if s is not None and abs(s - feet) <= SLOPE_STICK]
        if near:
            if len(near) > 1 and abs(near[0] - near[-1]) > 2:
                s = min(near) if getattr(creature, "want_up", False) else max(near)
            else:
                s = min(near, key=lambda v: abs(v - feet))
            if s >= feet or self.area_free(creature.x, s - creature.height, creature.width, creature.height):
                creature.y = s - creature.height

    def snap_to_slopes(self, creature, old_bottom):
        """Postava na šikmých schodech: chodí po nich nahoru i dolů; zespodu se jimi proskočí."""
        was_on = getattr(creature, "on_slope", False)
        creature.on_slope = False
        cx = creature.x + creature.width / 2
        old_cx = getattr(creature, "last_cx", cx)
        creature.last_cx = cx
        if not self.map.slopes or not creature.is_alive() \
                or getattr(creature, "drop_through", 0) > 0 or getattr(creature, "riding", None):
            return
        feet = creature.y + creature.height
        rising = creature.dy < 0
        found = []
        row0 = pixels_to_tiles(feet)
        for row in (row0 - 1, row0, row0 + 1):
            s = self.slope_surface(cx, row)
            if s is None:
                continue
            s_prev = self.slope_surface(old_cx, row)
            if s_prev is None:
                # do políčka se svahem vjel zboku: výška svahu na jeho hraně, kudy vjel
                left = tiles_to_pixels(pixels_to_tiles(cx))
                s_prev = self.slope_surface(min(max(old_cx, left), left + TILE_SIZE - 1), row)
            # dopad shora: minule byly nohy nad schody, teď jsou na nich nebo pod nimi
            # (i při výskoku: schody dopředu stoupají rychleji než skok)
            ok = old_bottom <= s_prev + 2 and feet >= s - 2 and not (rising and was_on)   # výskok ze svahu nepřeruší
            if was_on and not rising:
                ok = ok or abs(feet - s) <= SLOPE_STICK            # drží se schodů (nahoru i dolů)
            elif not rising:
                ok = ok or (creature.on_ground and abs(feet - s) <= SLOPE_STICK + SLOPE_LIFT)   # vešel ze země
                # sněhový svah je zem: kdo je nohama pod jeho povrchem (v jeho políčku), postaví se na něj
                if (pixels_to_tiles(cx), row) in self.map.snow_slopes and s - 2 <= feet <= tiles_to_pixels(row + 1) + 2:
                    ok = True
                # z hrany rovnou na svah z kopce: přilepí se, i když je svah kus pod nohama
                ok = ok or (getattr(creature, "ground_prev", False) and 0 <= s - feet <= 44)
            if ok:
                found.append(s)
        if not found:
            if was_on and not rising:
                # sjel ze svahu na rovinu / podestu: postaví se rovnou na její povrch
                col = pixels_to_tiles(cx)
                for row in (row0 - 1, row0):
                    t = self.map.get_tile(col, row)
                    top = tiles_to_pixels(row)
                    if t is not None and (col, row) not in self.map.soft_fill and abs(feet - top) <= 28:
                        creature.set_y(top - creature.height)
                        creature.dy = 0
                        creature.on_ground = True
                        break
            return
        if len(found) > 1 and abs(found[0] - found[-1]) > 2:
            # rozcestí (jedny schody vedou nahoru, druhé dolů): šipka nahoru = nahoru, jinak dolů
            best = min(found) if getattr(creature, "want_up", False) else max(found)
        else:
            best = min(found, key=lambda s: abs(feet - s))
        # nad hlavou nesmí být pevná dlaždice (u sněhových svahů se to nehlídá: vedle nich je jen rovina)
        snow = (pixels_to_tiles(cx), pixels_to_tiles(best - 1)) in self.map.snow_slopes \
            or (pixels_to_tiles(cx), pixels_to_tiles(best)) in self.map.snow_slopes
        if best < feet and not snow and not self.area_free(creature.x, best - creature.height, creature.width, creature.height):
            return
        creature.set_y(best - creature.height)
        creature.dy = 0
        creature.on_ground = True
        creature.on_slope = True
        creature.slope_snow = 0                       # sněhový svah: směr z kopce (+1 doprava, -1 doleva)
        col = pixels_to_tiles(cx)
        for r in (row0 - 1, row0, row0 + 1):
            if (col, r) in self.map.snow_slopes and self.slope_surface(cx, r) == best:
                creature.slope_snow = -self.map.slopes[(col, r)]

    # --- stoupající voda
    def update_water(self, player, elapsed):
        m = self.map
        if m.water_y is None or not m.water_speed:
            return
        if self.water_wait > 0:
            self.water_wait -= elapsed
        else:
            m.water_y -= m.water_speed * elapsed
        if player.is_alive() and player.y + player.height * 0.35 > m.water_y:
            player.set_state(Creature.STATE_DYING)                 # utopil se
            self.audio.play_boop()

    # --- rybník: plavání a vzduch
    def in_water(self, creature):
        s = self.map.surface_y                         # plave, jakmile má nohy pod hladinou
        return s is not None and creature.y + creature.height > s + 4

    def update_air(self, player, elapsed):
        """Pod hladinou ubývá vzduch; na hladině a v bublinách přibývá. Bez vzduchu lišák přijde o život."""
        m = self.map
        if m.surface_y is None:
            return
        for v in m.vents:                                  # průduchy vypouštějí bubliny
            v[2] -= elapsed
            if v[2] <= 0:
                v[2] = BUBBLE_EVERY
                m.bubbles.append([v[0], v[1], 0.0])
        prect = pygame.Rect(int(player.x), int(player.y), player.width, player.height)
        for b in list(m.bubbles):
            b[1] -= 0.07 * elapsed
            b[2] += elapsed * 0.006
            if b[1] < m.surface_y or m.get_tile(pixels_to_tiles(int(b[0])), pixels_to_tiles(int(b[1]) - 8)) is not None:
                m.bubbles.remove(b)                        # praskla na hladině nebo o strop tunelu
            elif player.is_alive() and prect.collidepoint(b[0], b[1]):
                m.bubbles.remove(b)                        # nadechl se z bubliny
                self.air = min(AIR_MAX, self.air + BUBBLE_AIR)
                self.audio.play_prize()
        if not player.is_alive():
            self.air = AIR_MAX
            return
        if player.y + 20 > m.surface_y:                     # hlava pod vodou
            self.air -= elapsed
            if self.air <= 0:
                self.air = AIR_MAX
                player.set_state(Creature.STATE_DYING)      # došel vzduch
                self.audio.play_boop()
        else:
            self.air = min(AIR_MAX, self.air + elapsed * 6)

    # --- podzimní sad: jablka a vítr
    def update_apples(self, player, elapsed):
        prect = pygame.Rect(int(player.x), int(player.y), player.width, player.height)
        bottom_px = tiles_to_pixels(self.map.height + 1)
        for a in self.map.apples:
            if a.state == Apple.HANG:
                if player.is_alive() and abs(player.x + player.width / 2 - (a.x + a.width / 2)) < APPLE_SIGHT_X \
                        and player.y > a.y:
                    a.state, a.timer = Apple.SHAKE, Apple.SHAKE_MS
            elif a.state == Apple.SHAKE:
                a.timer -= elapsed
                if a.timer <= 0:
                    a.state, a.dy = Apple.FALL, 0.0
            elif a.state == Apple.FALL:
                a.dy += Apple.GRAVITY * elapsed
                a.y += a.dy * elapsed
                if not a.hit and a.dy > 0 and player.is_alive() and prect.colliderect(a.rect()):
                    a.hit = True                               # bum! lišák je chvíli omráčený
                    player.stun = STUN_MS
                    player.dx = 0.18 if player.x + player.width / 2 > a.x + a.width / 2 else -0.18
                    a.dy = -0.35                               # jablko odskočí
                    self.audio.play_boop()
                col = pixels_to_tiles(a.x + a.width / 2)
                row = pixels_to_tiles(a.y + a.height)
                t = self.map.get_tile(col, row)
                if a.dy > 0 and t is not None:
                    a.y = tiles_to_pixels(row) - a.height
                    a.state = Apple.GROUND
                elif a.y > bottom_px:
                    a.state = Apple.GONE
            elif a.state == Apple.GROUND:
                if player.is_alive() and prect.colliderect(a.rect()):
                    a.state = Apple.GONE                       # sebrané jablko
                    self.add_score(APPLE_POINTS)
                    self.audio.play_prize()

    def update_wind(self, elapsed):
        """Poryvy větru: bezvětří, rozfoukání, plný poryv, utichnutí, znovu bezvětří."""
        m = self.map
        if not m.wind:
            m.wind_force = 0.0
            return
        strong = m.wind == "strong"
        speed = WIND_STRONG["speed"] if strong else WIND_SPEED
        calm = WIND_STRONG["calm"] if strong else WIND_CALM
        gust = WIND_STRONG["gust"] if strong else WIND_GUST
        self.wind_time -= elapsed
        if self.wind_time <= 0:
            if self.wind_phase == "calm":
                self.wind_dir = random.choice((-1, 1))
                self.wind_phase, self.wind_time = "rise", WIND_RISE
            elif self.wind_phase == "rise":
                self.wind_phase, self.wind_time = "gust", gust
            elif self.wind_phase == "gust":
                self.wind_phase, self.wind_time = "fall", WIND_RISE
            else:
                self.wind_phase, self.wind_time = "calm", random.randint(*calm)
        k = {"calm": 0.0, "gust": 1.0,
             "rise": 1 - self.wind_time / WIND_RISE, "fall": self.wind_time / WIND_RISE}[self.wind_phase]
        m.wind_force = self.wind_dir * speed * max(0.0, min(1.0, k))

    # --- bažina
    def check_swamp(self, player):
        """Kdo se nohama zaboří do bažinné vody, utopí se (i když se pod ním potopí leknín)."""
        if not self.map.swamp or not player.is_alive():
            return
        feet = player.y + player.height
        cx = player.x + player.width / 2
        probe = feet - SWAMP_SINK
        cell = (pixels_to_tiles(cx), pixels_to_tiles(probe))
        img = self.map.swamp.get(cell)
        if img is None:
            return
        surface = tiles_to_pixels(cell[1]) + (10 if img is self.resources.swamp_images[0] else 0)
        if probe > surface:
            player.set_state(Creature.STATE_DYING)
            self.audio.play_boop()

    # --- vodárna a vstup vraty
    def check_tower_gate(self, player):
        tower = self.map.tower
        if tower is None or tower[4] or not player.is_alive() or not self.map.next_part:
            return
        gate = tower[3]
        if gate.colliderect(pygame.Rect(player.x, player.y, player.width, player.height)) and player.on_ground:
            tower[4] = True                                         # vrata se otevřou
            if self.resources.tower_images[1] is not None:
                tower[2] = self.resources.tower_images[1]
            player.dx = player.dy = 0
            player.crouching = False
            self.entering = GATE_MS
            self.audio.play_prize()

    def enter_next_part(self):
        """Za vraty: načte se vnitřek vodárny. Skóre i počty hvězd pokračují, souhrn až nahoře."""
        self.entering = 0
        self.map = self.resources._load_map(self.map.next_part)
        stars, notes = self.level_totals
        self.level_totals = (stars + sum(isinstance(s, Star) for s in self.map.sprites),
                             notes + sum(isinstance(s, Music) for s in self.map.sprites))
        self.checkpoint = None
        self.collected, self.opened_doors = set(), set()
        self.has_key = False
        self.water_wait = WATER_DELAY
        self.fade_in = FADE_IN_MS
        self.respawn_score = (self.score, self.stars, self.notes)
        self.message, self.message_time = "Hold UP to take the stairs up", 3500

    def update_bats(self):
        """Netopýři, kteří mají postavu pod sebou, slétnou dolů."""
        p = self.map.player
        if not p.is_alive():
            return
        px, py = p.x + p.width / 2, p.y + p.height / 2
        for s in self.map.sprites:
            if isinstance(s, Bat) and s.can_swoop():
                bx, by = s.x + s.width / 2, s.y + s.height / 2
                sight_x = getattr(s, "SIGHT_X", BAT_SIGHT_X)
                sight_y = getattr(s, "SIGHT_Y", BAT_SIGHT_Y)
                if abs(px - bx) < sight_x and 20 < py - by < sight_y:
                    s.start_swoop(px, py)

    def on_oneway(self, player):
        if not player.on_ground:
            return False
        row = pixels_to_tiles(player.y + player.height)
        return any(self.map.get_tile(c, row) in self.resources.oneway_tiles for c in self.player_columns(player))

    def standing_on_ice(self, player):
        """Stojí na ledu nebo v louži? (obojí klouže)"""
        ice = self.resources.ice_tile
        row = pixels_to_tiles(player.y + player.height)
        cols = self.player_columns(player)
        if any((c, row - 1) in self.map.puddles for c in cols):
            return True
        if ice is None:
            return False
        return any(self.map.get_tile(c, row) is ice for c in cols)

    def update_tiles(self, elapsed):
        """Drolící se plošiny, jejich obnovení a padající úlomky."""
        m, player = self.map, self.map.player
        crumble = self.resources.crumble_tile
        if crumble is not None and player.is_alive() and player.on_ground:
            row = pixels_to_tiles(player.y + player.height)
            for col in self.player_columns(player):
                if m.get_tile(col, row) is crumble and (col, row) not in m.crumbling:
                    m.crumbling[(col, row)] = 0
        for pos in list(m.crumbling):
            m.crumbling[pos] += elapsed
            if m.crumbling[pos] >= CRUMBLE_MS:
                del m.crumbling[pos]
                m.respawn[pos] = [0, self.break_tile(*pos)]
        for pos in list(m.respawn):
            m.respawn[pos][0] += elapsed
            if m.respawn[pos][0] >= CRUMBLE_RESPAWN_MS and not self.tile_occupied(*pos):
                m.set_tile(pos[0], pos[1], m.respawn.pop(pos)[1])
        for d in m.debris:
            d[3] += GRAVITY * elapsed
            d[0] += d[2] * elapsed
            d[1] += d[3] * elapsed
            d[5] -= elapsed
        m.debris = [d for d in m.debris if d[5] > 0]

    # --- jeskyně
    def update_cave(self, elapsed):
        """Ozvěna v jeskyni a padající krápníky."""
        m, player = self.map, self.map.player
        cx = pixels_to_tiles(player.x + player.width / 2)
        cy = pixels_to_tiles(player.y + player.height / 2)
        self.audio.cave = m.decor.get((cx, cy)) is self.resources.decor.get("c")
        for s in list(m.sprites):
            if not isinstance(s, Stalactite):
                continue
            if s.mode == Stalactite.HANGING and player.is_alive():
                # lišák pod krápníkem (do 1,5 dlaždice do strany, níž než krápník);
                # když rychle sjíždí svah, rampouch se utrhne s předstihem, aby padal před něj
                over_slope = getattr(s, "over_slope", None)
                if over_slope is None:                         # visí nad sněhovým svahem?
                    col, row = pixels_to_tiles(s.x + s.width / 2), pixels_to_tiles(s.y)
                    over_slope = any((col, r) in m.snow_slopes for r in range(row, min(m.height, row + 8)))
                    s.over_slope = over_slope
                lead = player.dx * ICICLE_LEAD if over_slope else 0
                pcx, icx = player.x + player.width / 2, s.x + s.width / 2
                lo, hi = min(pcx, pcx + lead) - TILE_SIZE * 1.5, max(pcx, pcx + lead) + TILE_SIZE * 1.5
                below = (player.y + player.height > s.y) if over_slope else (player.y > s.y)
                if lo < icx < hi and below:
                    s.mode = Stalactite.SHAKING
            elif s.mode == Stalactite.FALLING:
                s.dy += GRAVITY * elapsed
                new_y = s.y + s.dy * elapsed
                row = pixels_to_tiles(new_y + s.height)
                col = pixels_to_tiles(s.x + s.width / 2)
                slope = self.slope_surface(s.x + s.width / 2, row) if (col, row) in m.snow_slopes else None
                if m.get_tile(col, row) is not None or row >= m.height \
                        or (slope is not None and new_y + s.height >= slope):
                    self.shatter(s)                            # dopadl na zem: roztříští se
                else:
                    s.set_y(new_y)

    def update_eagles(self):
        """Orli, kteří mají postavu pod sebou, se na ni vrhnou."""
        p = self.map.player
        if not p.is_alive():
            return
        px, py = p.x + p.width / 2, p.y + p.height / 2
        for s in self.map.sprites:
            if isinstance(s, Eagle) and s.can_dive():
                ex, ey = s.x + s.width / 2, s.y + s.height / 2
                if abs(px - ex) < EAGLE_SIGHT_X and 40 < py - ey < EAGLE_SIGHT_Y:
                    s.start_dive(px, py)

    def shatter(self, sprite):
        """Krápník se roztříští na úlomky a zmizí."""
        img = sprite.get_image()
        w, h = img.get_width() // 2, img.get_height() // 3
        for i in range(6):
            qx, qy = i % 2, i // 2
            piece = img.subsurface((qx * w, qy * h, w, h))
            self.map.debris.append([sprite.x - sprite.hit_left + qx * w, sprite.y + qy * h,
                                    (-0.12 if qx == 0 else 0.12) * (1 + qy * 0.3), -0.35 - 0.08 * qy,
                                    piece, 1200])
        self.map.sprites.remove(sprite)
        self.audio.play_boop()

    def tile_occupied(self, x, y):
        """Stojí v místě dlaždice nějaká postava? (pak se plošina zatím neobnoví)"""
        rect = pygame.Rect(tiles_to_pixels(x), tiles_to_pixels(y), TILE_SIZE, TILE_SIZE)
        for c in [self.map.player] + [s for s in self.map.sprites if isinstance(s, Creature)]:
            if rect.colliderect(pygame.Rect(int(c.x), int(c.y), c.width, c.height)):
                return True
        return False

    def check_player_collision(self, player, can_kill):
        if not player.is_alive():
            return
        hit = self.get_sprite_collision(player)
        if isinstance(hit, Checkpoint):
            if not hit.active:
                self.activate_checkpoint(hit)
            return
        if isinstance(hit, (Skull, Stalactite)):
            player.set_state(Creature.STATE_DYING)     # lebka bere život (i shora)
        elif isinstance(hit, PowerUp):
            self.acquire_power_up(hit)
        elif isinstance(hit, Creature):
            if can_kill:
                self.audio.play_boop()
                if isinstance(hit, Fly):
                    self.add_score(FLY_POINTS)
                elif isinstance(hit, Frog):
                    self.add_score(FROG_POINTS)
                elif isinstance(hit, Snowball):
                    self.add_score(SNOWBALL_POINTS)
                elif isinstance(hit, Eagle):
                    self.add_score(EAGLE_POINTS)
                elif isinstance(hit, Owl):
                    self.add_score(OWL_POINTS)
                elif isinstance(hit, Bat):
                    self.add_score(BAT_POINTS)
                elif isinstance(hit, Mosquito):
                    self.add_score(MOSQUITO_POINTS)
                elif isinstance(hit, Fish):
                    self.add_score(FISH_POINTS)
                elif isinstance(hit, Crayfish):
                    self.add_score(GRUB_POINTS)
                elif isinstance(hit, Spider):
                    self.add_score(SPIDER_POINTS)
                else:
                    self.add_score(GRUB_POINTS)
                hit.set_state(Creature.STATE_DYING)
                player.set_y(hit.y - player.height)
                player.jump(True)                  # odraz od nepřítele: o polovinu vyšší než skok
                player.dy = STOMP_BOUNCE_SPEED
                player.sprung = True               # puštěná mezerníková klávesa odraz nezkrátí
            else:
                player.set_state(Creature.STATE_DYING)

    def try_open_door(self, tile):
        """Lišák narazil do dlaždice: jsou to zamčené dveře a má klíč? Otevřít."""
        door = self.resources.door_tile
        if door is None or not self.has_key or self.map.get_tile(*tile) is not door:
            return
        todo, seen = [tile], set()
        while todo:                                    # všechny dlaždice dveří, které spolu sousedí
            x, y = todo.pop()
            if (x, y) in seen or self.map.get_tile(x, y) is not door:
                continue
            seen.add((x, y))
            todo += [(x + 1, y), (x - 1, y), (x, y + 1), (x, y - 1)]
        for pos in seen:
            self.break_tile(*pos)
        self.opened_doors |= seen
        self.has_key = False
        self.audio.play_goal_short()

    def update_buzz(self):
        """Bzučení nejbližší vosy: hlasitější blíž, z té strany, kde vosa je."""
        if (self.paused or self.level_done or self.summary or self.ready or self.game_over or self.title
                or self.ending or self.entering_name or self.scores_view):
            self.audio.stop_buzz()
            return
        p = self.map.player
        px, py = p.x + p.width / 2, p.y + p.height / 2
        best = None
        for s in self.map.sprites:
            if isinstance(s, Fly) and s.is_alive():
                dx, dy = s.x + s.width / 2 - px, s.y + s.height / 2 - py
                d = math.hypot(dx, dy)
                if d < BUZZ_RANGE and (best is None or d < best[0]):
                    best = (d, dx)
        if best is None:
            self.audio.stop_buzz()
            return
        d, dx = best
        vol = BUZZ_VOLUME * (1 - d / BUZZ_RANGE) ** 2
        pan = max(-1.0, min(1.0, dx / (BUZZ_RANGE * 0.6)))      # -1 vlevo, +1 vpravo
        self.audio.set_buzz(vol * min(1.0, 1 - pan), vol * min(1.0, 1 + pan))

    @staticmethod
    def sprite_cell(sprite):
        """Políčko mapy, na kterém sprite stojí (střed, spodní hrana)."""
        return (pixels_to_tiles(sprite.x + sprite.width / 2), pixels_to_tiles(sprite.y + sprite.height - 1))

    def activate_checkpoint(self, cp):
        """Lišák se dotkl praporku: uloží se stav, ke kterému se po smrti vrátí."""
        cp.activate()
        self.checkpoint = {"cell": self.sprite_cell(cp),
                           "score": (self.score, self.stars, self.notes),
                           "collected": set(self.collected), "doors": set(self.opened_doors),
                           "key": self.has_key, "water": self.map.water_y}
        self.audio.play_goal_short()
        self.message, self.message_time = "Checkpoint!", 1500

    def restore_checkpoint(self):
        """Po smrti: lišák u praporku, skóre a sebrané věci podle stavu u praporku."""
        cp = self.checkpoint
        self.score, self.stars, self.notes = cp["score"]
        self.respawn_score = cp["score"]
        self.collected, self.opened_doors = set(cp["collected"]), set(cp["doors"])
        self.has_key = cp["key"]
        for s in list(self.map.sprites):
            cell = self.sprite_cell(s)
            if isinstance(s, PowerUp) and cell in self.collected:
                self.map.sprites.remove(s)                 # už sebrané se znovu neobjeví
            elif isinstance(s, Checkpoint) and cell == cp["cell"]:
                s.activate()
                player = self.map.player
                player.set_x(s.x + s.width / 2 - player.width / 2)
                player.set_y(s.y + s.height - player.height)
        for pos in self.opened_doors:
            self.map.set_tile(pos[0], pos[1], None)
        if self.map.water_y is not None and cp.get("water") is not None:
            # voda se vrátí tam, kde byla u praporku, ale vždy kus pod ním
            feet = self.map.player.y + self.map.player.height
            self.map.water_y = max(cp["water"], feet + WATER_MARGIN)

    def acquire_power_up(self, power_up):
        if isinstance(power_up, Friend):
            # ovčák zůstane na místě a radostně skáče; od další úrovně běží s lišákem
            if self.level_done:
                return
            power_up.celebrate()
            player = self.map.player
            if player.x < power_up.x:                  # lišák stojí vedle ovčáka, ne na něm
                dog_left = power_up.x - power_up.hit_left
                fox_w = player.get_image().get_width()
                player.set_x(dog_left + 8 - fox_w + player.hit_left)
            self.friend_found = True
            self.found_now = True
            self.audio.pause_music()
            self.audio.play_goal()
            self.level_done = LEVEL_DONE_MS
            player = self.map.player
            player.dx = player.dy = 0
            player.crouching = False
            return
        self.map.sprites.remove(power_up)
        self.collected.add(self.sprite_cell(power_up))
        if isinstance(power_up, Key):
            self.has_key = True
            self.audio.play_prize()
            return
        if isinstance(power_up, Star):
            self.audio.play_prize()
            self.stars += 1
            self.add_score(STAR_POINTS)
        elif isinstance(power_up, Firefly):
            self.audio.play_prize()
            self.add_score(FIREFLY_POINTS)
            self.light_boost = LIGHT_BOOST_MS
        elif isinstance(power_up, Music):
            self.audio.play_prize()
            self.notes += 1
            self.add_score(MUSIC_POINTS)
            self.audio.toggle_drums()
        elif isinstance(power_up, Goal):
            self.audio.pause_music()
            self.audio.play_goal()
            self.level_done = LEVEL_DONE_MS
            player = self.map.player
            player.dx = player.dy = 0
            player.crouching = False

    async def run(self):
        """Hlavní smyčka. Je asynchronní (await), aby hra běžela i v prohlížeči (pygbag):
        po každém snímku vrátí řízení prohlížeči. Na počítači to na chodu nic nemění."""
        clock = pygame.time.Clock()
        web_checks = 0
        while self.running:
            elapsed = min(clock.tick(FPS), MAX_FRAME_MS)
            if WEB and web_checks < 10 and pygame.time.get_ticks() > 500 * (web_checks + 1):
                web_checks += 1
                self.check_web_window()
            self.frame(elapsed)
            pygame.display.flip()
            await asyncio.sleep(0)

    def check_web_window(self):
        """V prohlížeči se okno občas otevřelo zúžené (špatný poměr stran). Prvních pět sekund
        kontroluje velikost okna, a když nesedí, otevře okno znovu. Velikosti vypisuje do #debug."""
        w, h = pygame.display.get_window_size()
        ratio = w / max(1, h)
        print(f"web window {w}x{h} ratio {ratio:.2f} (expected {SCREEN_SIZE[0] / SCREEN_SIZE[1]:.2f})")
        if abs(ratio - SCREEN_SIZE[0] / SCREEN_SIZE[1]) > 0.05:
            self.screen = pygame.display.set_mode(SCREEN_SIZE, pygame.SCALED)
            print("web window reopened:", pygame.display.get_window_size())

    def frame(self, elapsed):
        """Jeden snímek hry: vstup, pohyb a kreslení."""
        self.handle_events()
        self.update_buzz()
        if self.title and not self.scores_view:
            self.draw_title(elapsed)
            return
        if self.ending or self.entering_name or self.scores_view:
            if self.ending:
                self.draw_ending(elapsed)
            elif self.entering_name:
                self.draw_name_entry(elapsed)
            else:
                self.draw_scores(elapsed)
            return
        if not self.paused:
            self.update(elapsed)
        self.renderer.draw(self.screen, self.map)
        if self.entering or self.fade_in:            # zatmění při vstupu do vodárny
            if self.entering:
                k = 1 - max(0, self.entering - GATE_MS / 2) / (GATE_MS / 2)   # první půlka: vrata, pak tma
            else:
                k = self.fade_in / FADE_IN_MS
            shade = pygame.Surface(self.screen.get_size(), pygame.SRCALPHA)
            shade.fill((0, 0, 0, int(255 * max(0, min(1, k)))))
            self.screen.blit(shade, (0, 0))
        self.draw_hud()
        if self.message_time > 0:
            self.message_time -= elapsed
            self.draw_text(self.message, 5, (self.screen.get_width() // 2, 150),
                           (255, 214, 60), anchor="center")
        if self.level_done:
            self.draw_level_done()
        if self.summary:
            self.draw_summary()
        if self.ready:
            self.draw_ready()
        if self.game_over:
            self.draw_game_over()
        if self.paused:
            self.draw_pause()


def parse_level(argv):
    """Číslo úrovně z parametru --level N (nebo None). --level 6b = úroveň 6, rovnou druhá část."""
    if "--level" in argv:
        i = argv.index("--level")
        arg = argv[i + 1] if i + 1 < len(argv) else ""
        if arg.isdigit():
            return max(1, int(arg))
        if arg[:-1].isdigit() and arg[-1].isalpha() and os.path.exists(f"maps/map{arg.lower()}.txt"):
            return max(1, int(arg[:-1]))
        raise SystemExit("Usage: python main.py --level N   (or --level 6b for the inside of the water tower)")
    return None


def parse_part(argv):
    """Soubor mapy z parametru --map (druhá část úrovně, např. maps/map6b.txt), nebo None."""
    if "--map" in argv:
        i = argv.index("--map")
        if i + 1 < len(argv) and os.path.exists(argv[i + 1]):
            return argv[i + 1]
        raise SystemExit("Usage: python main.py --level N --map maps/mapNb.txt")
    if "--level" in argv:                      # --level 6b = maps/map6b.txt
        i = argv.index("--level")
        arg = argv[i + 1].lower() if i + 1 < len(argv) else ""
        if arg[:-1].isdigit() and arg[-1].isalpha() and os.path.exists(f"maps/map{arg}.txt"):
            return f"maps/map{arg}.txt"
    return None


CHARACTER_NAMES = {"rusty": "fox", "fox": "fox", "rosie": "dog", "dog": "dog"}


def parse_character(argv):
    """Postava z parametru --character (nebo None)."""
    if "--character" in argv:
        i = argv.index("--character")
        if i + 1 < len(argv) and argv[i + 1].lower() in CHARACTER_NAMES:
            return CHARACTER_NAMES[argv[i + 1].lower()]
        raise SystemExit("Usage: python main.py --character rusty|rosie")
    return None


async def main():
    if WEB:
        # v prohlížeči kreslení zdržuje zvuk: větší zásobník zvuku, ať hudba nechrčí
        pygame.mixer.pre_init(44100, -16, 2, 4096)
    pygame.init()
    level = parse_level(sys.argv)
    character = parse_character(sys.argv)
    game = GameManager(fullscreen="--fullscreen" in sys.argv, start_level=level or 1)
    if character in game.resources.player_sprites:
        game.character = character         # i na úvodní obrazovce bude předvybraná
    part = parse_part(sys.argv)
    if level is not None:          # rovnou do hry, bez úvodní obrazovky
        game.title = False
        game.new_game()
        if part:                   # rovnou do druhé části úrovně (např. vnitřek vodárny)
            game.map = game.resources._load_map(part)
            game.start_map()
    await game.run()
    pygame.quit()


if __name__ == "__main__":
    asyncio.run(main())
