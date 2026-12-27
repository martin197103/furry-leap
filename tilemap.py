"""Mapa z dlaždic a její vykreslení (TileMap, TileMapRenderer, ResourceManager)."""
import math
import os

import pygame

from sprites import (Animation, Apple, Fish, Crayfish, Ride, Bat, Spider, Owl, Mosquito, LilyPad, Firefly, Checkpoint, Creature, Eagle, Companion, Fly, Friend, Frog, Goal, Grub, Key, MovingPlatform, Spring, Music, Player, Skull, Snowball, Stalactite,
                     Star, round_half_up)

TILE_SIZE = 64
TILE_SIZE_BITS = 6


def pixels_to_tiles(pixels):
    if isinstance(pixels, float):
        pixels = round_half_up(pixels)
    return pixels >> TILE_SIZE_BITS             # posun = dělení 64 směrem dolů


def tiles_to_pixels(num_tiles):
    return num_tiles << TILE_SIZE_BITS


# průchozí dekorace: znak v mapě -> images/decor_<název>.png
DECOR = {"g": "grass", "f": "flowers", "b": "bush", "s": "sign", "m": "mushroom",
         "c": "cave", "u": "window", "z": "pipe", "r": "reeds", "n": "pumpkin", "v": "leafpile",
         "j": "lamp",                # j = pouliční lampa (2 dlaždice vysoká, v tmě svítí)
         "_": "puddle",              # _ = louže na zemi: klouže to jako led
         "d": "seaweed",             # d = řasy pod vodou (2 dlaždice vysoké)
         "e": "vent",                # e = průduch na dně: stoupají z něj bubliny se vzduchem
         "^": "garland"}             # ^ = girlanda barevných žárovek (lunapark; v tmě svítí a bliká)                # e = průduch na dně: stoupají z něj bubliny se vzduchem


# vrstvy paralaxy: název -> (obrázek, rychlost posunu vůči mapě)
# V mapě se zapnou řádkem v hlavičce, např.:   # layers: mountains forest
# Nebe (background.png) je vždycky vespod. Vrstvy se kreslí v uvedeném pořadí (první = nejdál).
LAYERS = {"mountains": ("bg_mountains.png", 0.15), "forest": ("bg_forest.png", 0.35),
          "snowmountains": ("bg_mountains_snow.png", 0.15), "snowforest": ("bg_forest_snow.png", 0.35),
          "clouds": ("bg_clouds.png", 0.1), "canopy": ("bg_canopy.png", 0.3),
          "nightforest": ("bg_nightforest.png", 0.15), "swamptrees": ("bg_swamptrees.png", 0.35),
          "autumnhills": ("bg_autumnhills.png", 0.15), "orchard": ("bg_orchard.png", 0.35)}
# podzim: "# weather: leaves" = padající listí, "# wind: on" = poryvy větru, "# wind: strong" = silný vítr
# noc: "# sky: night" = noční obloha s měsícem; "# dark: 235" = tma, vidět je jen kolem postavy
# počasí: řádek "# weather: snow" v hlavičce mapy zapne sněžení
# "# horizon: 20" posune vrstvy pozadí níž (dosednou na řádek 20 místo na povrch země)


class TileMap:
    def __init__(self, width, height):
        self.width, self.height = width, height
        self.tiles = [[None] * height for _ in range(width)]
        self.decor = {}        # průchozí dekorace: (x, y) -> obrázek; jen se kreslí, nejsou pevné
        self.layers = []       # vrstvy paralaxy: seznam (obrázek, rychlost)
        self.companion = None  # parťák, který běží za lišákem (nastavuje GameManager)
        self.weather = None    # "snow" = sněží
        self.platforms = []    # pohyblivé plošiny (MovingPlatform)
        self.springs = []      # trampolíny (Spring)
        self.slopes = {}       # šikmé schody: (x, y) -> +1 stoupá doprava (/), -1 doleva (\\)
        self.snow_slopes = set()  # které šikmé dlaždice jsou sněhové svahy ({ a }): klouže se po nich
        self.rainbow_slopes = set()  # šikmé kusy duhy (( a )): chodí se po nich jako po schodech
        self.under = {}           # spodní hrana visícího terénu (strop tunelu): políčko -> obrázek
        self.decor_dx = {}        # posun dekorace doleva/doprava (px), aby šikmá duha navazovala
        self.puddles = set()      # louže: kdo na nich stojí, klouže
        self.garland = self.garland_blink = None
        self.rides = []           # lunapark: konstrukce atrakcí (kolo, rám houpaček, tyče kolotoče)
        self.surface_y = None     # hladina rybníka (px): pod ní se plave a ubývá vzduch
        self.vents = []           # průduchy na dně: [x, y, čas do další bubliny]
        self.bubbles = []         # stoupající bubliny: [x, y, fáze]
        self.soft_fill = set()    # zem těsně pod svahem: lišák jí prochází (kvůli šikmému povrchu)
        self.static_lights = []   # pevná světla (lampy) v tmavé úrovni: (x, y, poloměr)
        self.water_speed = 0   # stoupající voda (px/ms); 0 = bez vody
        self.water_y = None    # hladina (px od horního okraje mapy)
        self.backdrop = None   # obrázek zdi, který se opakuje za celou mapou (místo nebe)
        self.next_part = None  # druhá část úrovně (soubor mapy), kam se vejde vraty vodárny
        self.tower = None      # vodárna: [x, y, obrázek, obdélník vrat, otevřeno]
        self.sky = None        # jiná obloha (např. noční)
        self.dark = 0          # tma: 0 = žádná, 255 = úplná (vidět jen kolem světel)
        self.light_radius = 200   # poloměr světla kolem postavy (mění se světluškami)
        self.swamp = {}        # bažinná voda: (x, y) -> obrázek (hladina / hlubina)
        self.big_decor = []    # velké kulisy (jabloně): (x, y, obrázek), kreslí se za vším
        self.apples = []       # jablka na stromech (Apple)
        self.wind = False      # poryvy větru zapnuté
        self.wind_force = 0.0  # právě fouká: + doprava, - doleva (px/ms)
        self.ground_row = height - 1   # typický řádek povrchu země (k němu se ukotví vrstvy)
        # interaktivní dlaždice (stav se při novém načtení mapy sám vynuluje)
        self.crumbling = {}    # (x, y) -> ms od došlápnutí na drolící se plošinu
        self.respawn = {}      # (x, y) -> [ms od rozpadu, obrázek]
        self.debris = []       # úlomky: [x, y, dx, dy, obrázek, zbývající ms]
        self.sprites = []
        self.player = None

    def get_tile(self, x, y):
        if 0 <= x < self.width and 0 <= y < self.height:
            return self.tiles[x][y]
        return None

    def set_tile(self, x, y, image):
        self.tiles[x][y] = image


class ResourceManager:
    """Načte obrázky, vyrobí z nich sprity a umí načíst mapy ze souborů."""

    def __init__(self):
        self.current_map = 0
        self._layer_cache = {}
        self._tileset_cache = {}
        self.tiles = self._load_tile_images()
        # dlaždice s ostny (tile_J): kdo na ni dopadne, zemře
        self.spike_tiles = {self.tiles[9]} if len(self.tiles) > 9 else set()
        # tile_K = rozbitné cihly (zespodu hlavou), tile_L = drolící se plošina
        self.brick_tile = self.tiles[10] if len(self.tiles) > 10 else None
        self.crumble_tile = self.tiles[11] if len(self.tiles) > 11 else None
        # tile_N = zamčené dveře (otevře je klíč)
        self.door_tile = self.tiles[13] if len(self.tiles) > 13 else None
        # tile_O = led: postava po něm klouže
        self.ice_tile = self.tiles[14] if len(self.tiles) > 14 else None
        # tile_P = mrak, tile_Q = větev: pevné jen shora (zespodu se jimi proskočí)
        self.oneway_tiles = {t for t in self.tiles[15:17]}
        if len(self.tiles) > 18:
            self.oneway_tiles.add(self.tiles[18])           # S = rovný kus duhy (jednosměrný)
        self.current_path = None        # právě hraný soubor mapy (po smrti se načte znovu)
        img = lambda n: self.load_image(n) if os.path.exists(f"images/{n}") else None
        self.stair_images = {1: img("stair_r.png"), -1: img("stair_l.png")}
        self.snow_slope_images = {1: img("snow_slope_r.png"), -1: img("snow_slope_l.png")}
        self.rainbow_images = {1: img("rainbow_r.png"), -1: img("rainbow_l.png")}
        self.backdrops = {"brick": img("bg_brick.png")}
        self.tower_images = (img("watertower.png"), img("watertower_open.png"))
        self.skies = {"night": img("bg_night.png"), "autumn": img("bg_autumn.png"), "storm": img("bg_storm.png"),
                      "spring": img("bg_spring.png"), "sunset": img("bg_sunset.png")}
        self.tree_image = img("tree_apple.png")
        self.apple_image = img("apple.png")
        self.swamp_images = (img("water_top.png"), img("water_deep.png"))
        self.lily_image = img("lily.png")
        self.log_image = img("log.png")
        # lunapark: sedačka houpačky (&), gondoly ruského kola (%), kolotoč s koníky (+)
        self.seat_image = img("ride_seat.png")
        self.gondola_images = [i for i in (img(f"ride_gondola{k}.png") for k in range(1, 5)) if i is not None]
        self.horse_images = [i for i in (img(f"ride_horse{k}.png") for k in range(1, 4)) if i is not None]
        self.carousel_image = img("ride_carousel.png")
        self.garland_blink = img("decor_garland2.png")
        self._light_masks = {}
        self._load_creature_sprites()
        self._load_power_up_sprites()
        self.decor = {ch: self.load_image(f"decor_{name}.png")
                      for ch, name in DECOR.items() if os.path.exists(f"images/decor_{name}.png")}

    @staticmethod
    def load_image(name):
        return pygame.image.load(os.path.join("images", name)).convert_alpha()

    def _load_tile_images(self):
        """Dlaždice tile_A.png, tile_B.png, ... dokud existují."""
        tiles = []
        ch = ord("A")
        while os.path.exists(f"images/tile_{chr(ch)}.png"):
            tiles.append(self.load_image(f"tile_{chr(ch)}.png"))
            ch += 1
        return tiles

    # --- sprity
    def _load_creature_sprites(self):
        names = ["player1", "player2", "player3", "fly1", "fly2", "fly3", "grub1", "grub2"]   # player* jen kvůli pořadí
        normal = [self.load_image(n + ".png") for n in names]
        mirror = [pygame.transform.flip(im, True, False) for im in normal]
        flipped = [pygame.transform.flip(im, False, True) for im in normal]
        flipped_mirror = [pygame.transform.flip(im, False, True) for im in mirror]
        sets = [normal, mirror, flipped, flipped_mirror]  # doleva, doprava, mrtvý doleva/doprava

        fly = [self._fly_anim(s[3], s[4], s[5]) for s in sets]
        grub = [self._grub_anim(s[6], s[7]) for s in sets]
        # hratelné postavy: lišák (player1-8.png) a ovčák (dog1-8.png)
        self.player_sprites = {"fox": self._load_player("player")}
        if os.path.exists("images/dog1.png"):
            self.player_sprites["dog"] = self._load_player("dog")
        self.player_sprite = self.player_sprites["fox"]
        self.fly_sprite = Fly(*fly)
        self.grub_sprite = Grub(*grub)
        self.frog_sprite = self._load_frog() if os.path.exists("images/frog1.png") else None
        self.rabbit_sprite = self._load_frog("rabbit") if os.path.exists("images/rabbit1.png") else None
        self.snowball_sprite = self._load_snowball() if os.path.exists("images/snowball1.png") else None
        self.eagle_sprite = self._load_eagle() if os.path.exists("images/eagle1.png") else None
        self.platform_image = self.load_image("platform.png") if os.path.exists("images/platform.png") else None
        self.spring_images = ((self.load_image("spring1.png"), self.load_image("spring2.png"))
                              if os.path.exists("images/spring1.png") else None)
        self.bat_sprite = self._load_bat() if os.path.exists("images/bat1.png") else None
        self.fish_sprite = self._load_pair(Fish, "fish", 160) if os.path.exists("images/fish1.png") else None
        self.crayfish_sprite = self._load_pair(Crayfish, "crayfish", 220) if os.path.exists("images/crayfish1.png") else None
        self.owl_sprite = self._load_owl() if os.path.exists("images/owl1.png") else None
        self.mosquito_sprite = self._load_mosquito() if os.path.exists("images/mosquito1.png") else None
        if os.path.exists("images/firefly1.png"):
            fa = Animation()
            fa.add_frame(self.load_image("firefly1.png"), 260)
            fa.add_frame(self.load_image("firefly2.png"), 200)
            self.firefly_sprite = Firefly(fa)
        else:
            self.firefly_sprite = None
        self.spider_sprite = self._load_spider() if os.path.exists("images/spider1.png") else None

    def _load_bat(self):
        """Netopýr: bat1 visí, bat2 + bat3 mávání křídly."""
        b = [self.load_image(f"bat{i}.png") for i in (1, 2, 3)]
        fl = lambda im: pygame.transform.flip(im, True, False)
        v = lambda im: pygame.transform.flip(im, False, True)
        def flap(f):
            anim = Animation()
            for im in f:
                anim.add_frame(im, 90)
            return anim
        return Bat(self._single_anim(b[0]), flap(b[1:]), flap([fl(im) for im in b[1:]]),
                   self._single_anim(v(b[1])), self._single_anim(v(fl(b[1]))))

    def _load_pair(self, cls, prefix, ms):
        """Tvor ze dvou snímků (prefix1, prefix2), obrázky se dívají doleva."""
        f = [self.load_image(f"{prefix}{i}.png") for i in (1, 2)]
        fl = lambda im: pygame.transform.flip(im, True, False)
        v = lambda im: pygame.transform.flip(im, False, True)
        def anim(frames):
            a = Animation()
            for im in frames:
                a.add_frame(im, ms)
            return a
        return cls(anim(f), anim([fl(im) for im in f]), self._single_anim(v(f[0])), self._single_anim(v(fl(f[0]))))

    def _load_owl(self):
        """Sova: owl1 sedí, owl2 + owl3 mávání křídly."""
        o = [self.load_image(f"owl{i}.png") for i in (1, 2, 3)]
        fl = lambda im: pygame.transform.flip(im, True, False)
        v = lambda im: pygame.transform.flip(im, False, True)
        def flap(f):
            anim = Animation()
            for im in f:
                anim.add_frame(im, 110)
            return anim
        return Owl(self._single_anim(o[0]), flap(o[1:]), flap([fl(im) for im in o[1:]]),
                   self._single_anim(v(o[1])), self._single_anim(v(fl(o[1]))))

    def _load_mosquito(self):
        m = [self.load_image(f"mosquito{i}.png") for i in (1, 2)]
        fl = lambda im: pygame.transform.flip(im, True, False)
        v = lambda im: pygame.transform.flip(im, False, True)
        def buzz(f):
            anim = Animation()
            for im in f:
                anim.add_frame(im, 40)
            return anim
        return Mosquito(buzz(m), buzz([fl(im) for im in m]), self._single_anim(v(m[0])), self._single_anim(v(m[0])))

    def _load_spider(self):
        """Pavouk: spider1 + spider2 = pohyb nohou."""
        f = [self.load_image(f"spider{i}.png") for i in (1, 2)]
        v = lambda im: pygame.transform.flip(im, False, True)
        anim = Animation()
        for im in f:
            anim.add_frame(im, 120)
        return Spider(anim, anim.clone(), self._single_anim(v(f[0])), self._single_anim(v(f[0])))

    def _load_frog(self, prefix="frog"):
        """Skokan (žába, králík): <prefix>1 + 2 = sezení (dýchá), 3 = skok."""
        f1, f2, f3 = (self.load_image(f"{prefix}{i}.png") for i in (1, 2, 3))
        def sit(a, b):
            anim = Animation()
            anim.add_frame(a, 700)
            anim.add_frame(b, 300)
            return anim
        m = lambda im: pygame.transform.flip(im, True, False)
        v = lambda im: pygame.transform.flip(im, False, True)
        return Frog(sit(f1, f2), sit(m(f1), m(f2)),
                    self._single_anim(v(f1)), self._single_anim(v(m(f1))),
                    self._single_anim(f3), self._single_anim(m(f3)))

    def _load_eagle(self):
        """Orel: eagle1-3 mávání křídly, eagle4 složená křídla (střemhlavý let)."""
        e = [self.load_image(f"eagle{i}.png") for i in (1, 2, 3, 4)]
        fl = lambda im: pygame.transform.flip(im, True, False)
        v = lambda im: pygame.transform.flip(im, False, True)
        def flap(f):
            anim = Animation()
            for im in (f[0], f[1], f[2], f[1]):
                anim.add_frame(im, 110)
            return anim
        r = [fl(im) for im in e]
        return Eagle(flap(e), flap(r), self._single_anim(v(e[1])), self._single_anim(v(r[1])),
                     self._single_anim(e[3]), self._single_anim(r[3]))

    def _load_snowball(self):
        """Sněhová koule: 4 snímky otáčení; doleva se točí jedním směrem, doprava druhým."""
        fr = [self.load_image(f"snowball{i}.png") for i in (1, 2, 3, 4)]
        fl = lambda im: pygame.transform.flip(im, True, False)
        v = lambda im: pygame.transform.flip(im, False, True)
        def roll(frames):
            anim = Animation()
            for im in frames:
                anim.add_frame(im, 90)
            return anim
        return Snowball(roll(fr), roll([fl(im) for im in fr]),
                        self._single_anim(v(fr[0])), self._single_anim(v(fl(fr[0]))))

    CHARACTERS = ("fox", "dog")

    def set_character(self, name):
        """Zvolí hratelnou postavu (projeví se při dalším načtení mapy)."""
        if name in self.player_sprites:
            self.player_sprite = self.player_sprites[name]

    def _load_player(self, prefix):
        """Hratelná postava ze souborů <prefix>1-8.png: 1-3 chůze, 4 výskok, 5 pád,
        6-7 omráčený (smrt), 8 přikrčený. Normálně kouká doleva."""
        img = lambda n: self.load_image(f"{prefix}{n}.png")
        fl = lambda im: pygame.transform.flip(im, True, False)
        walk = [img(n) for n in (1, 2, 3)]
        left = self._player_anim(*walk)
        right = self._player_anim(*[fl(im) for im in walk])
        if os.path.exists(f"images/{prefix}6.png") and os.path.exists(f"images/{prefix}7.png"):
            d1, d2 = img(6), img(7)
            dead_l, dead_r = self._dizzy_anim(d1, d2), self._dizzy_anim(fl(d1), fl(d2))
        else:
            v = lambda im: pygame.transform.flip(im, False, True)
            dead_l, dead_r = self._player_anim(*[v(im) for im in walk]), self._player_anim(*[v(fl(im)) for im in walk])
        extra = []
        for n in (4, 5, 8):                                  # výskok, pád, přikrčení
            if os.path.exists(f"images/{prefix}{n}.png"):
                im = img(n)
                extra += [self._single_anim(im), self._single_anim(fl(im))]
            else:
                extra += [None, None]
        p = Player(left, right, dead_l, dead_r, *extra)
        # kolize jen s tělem: obrázek se z obou stran zúží na 36 px
        p.hit_left = p.hit_right = max(0, (walk[0].get_width() - 36) // 2)
        return p

    def _load_dog(self):
        """Ovčák: dog1-3 chůze, dog4 sedí, dog5 radostný skok. Normálně kouká doleva."""
        if not os.path.exists("images/dog1.png"):
            self.friend_sprite = None
            self.dog = None
            return
        d = [self.load_image(f"dog{i}.png") for i in range(1, 6)]
        fl = lambda im: pygame.transform.flip(im, True, False)
        def walk(a, b, c):
            anim = Animation()
            for im in (a, b, a, c):
                anim.add_frame(im, 120)
            return anim
        def one(im):
            anim = Animation()
            anim.add_frame(im, 1000)
            return anim
        def happy(sit, jump):
            anim = Animation()
            anim.add_frame(jump, 220)
            anim.add_frame(sit, 220)
            return anim
        r = [fl(im) for im in d]
        self.dog = (d, r)
        # ztracený kamarád na konci úrovně kouká doprava (lišák přichází zleva)
        self.friend_sprite = Friend(one(r[3]), happy(r[3], r[4]))
        self.friend_sprite.hit_left = self.friend_sprite.hit_right = 20

    def make_companion(self):
        if self.dog is None:
            return None
        (d, r) = self.dog
        def walk(ims):
            anim = Animation()
            for im in (ims[0], ims[1], ims[0], ims[2]):
                anim.add_frame(im, 110)
            return anim
        def one(im):
            anim = Animation()
            anim.add_frame(im, 1000)
            return anim
        return Companion(walk(d), walk(r), one(d[3]), one(r[3]), one(d[4]), one(r[4]))

    @staticmethod
    def _player_anim(p1, p2, p3):
        a = Animation()
        for img, ms in ((p1, 250), (p2, 150), (p1, 150), (p2, 150), (p3, 200), (p2, 150)):
            a.add_frame(img, ms)
        return a

    @staticmethod
    def _dizzy_anim(d1, d2):
        a = Animation()
        a.add_frame(d1, 150)
        a.add_frame(d2, 150)
        return a

    @staticmethod
    def _single_anim(img):
        a = Animation()
        a.add_frame(img, 100)
        return a

    @staticmethod
    def _fly_anim(f1, f2, f3):
        a = Animation()
        for img in (f1, f2, f3, f2):
            a.add_frame(img, 50)
        return a

    @staticmethod
    def _grub_anim(g1, g2):
        a = Animation()
        a.add_frame(g1, 250)
        a.add_frame(g2, 250)
        return a

    def _load_power_up_sprites(self):
        def anim(prefix, count, ms):
            a = Animation()
            imgs = [self.load_image(f"{prefix}{i}.png") for i in range(1, count + 1)]
            order = imgs + [imgs[1]] if count == 3 else imgs   # 1,2,3,2 nebo 1,2,3,4
            for img in order:
                a.add_frame(img, ms)
            return a

        self.goal_sprite = Goal(anim("heart", 3, 150))
        self._load_dog()
        if os.path.exists("images/checkpoint1.png"):
            off, on = Animation(), Animation()
            off.add_frame(self.load_image("checkpoint1.png"), 1000)
            on.add_frame(self.load_image("checkpoint2.png"), 1000)
            self.checkpoint_sprite = Checkpoint(off, on)
        else:
            self.checkpoint_sprite = None
        if os.path.exists("images/key1.png"):
            k = Animation()
            k.add_frame(self.load_image("key1.png"), 900)
            k.add_frame(self.load_image("key2.png"), 200)
            self.key_sprite = Key(k)
        else:
            self.key_sprite = None
        self.coin_sprite = Star(anim("star", 4, 100))
        self.music_sprite = Music(anim("music", 3, 150))
        # lebka: oči občas zablikají červeně
        if os.path.exists("images/skull1.png"):
            sk = Animation()
            sk.add_frame(self.load_image("skull1.png"), 1400)
            sk.add_frame(self.load_image("skull2.png"), 400)
            self.skull_sprite = Skull(sk)
        else:
            self.skull_sprite = None
        if os.path.exists("images/icicle.png"):          # rampouch: chová se jako krápník
            ic = Animation()
            ic.add_frame(self.load_image("icicle.png"), 1000)
            self.icicle_sprite = Stalactite(ic)
        else:
            self.icicle_sprite = None
        if os.path.exists("images/stalactite.png"):
            st = Animation()
            st.add_frame(self.load_image("stalactite.png"), 1000)
            self.stalactite_sprite = Stalactite(st)
        else:
            self.stalactite_sprite = None

    # --- mapy
    def load_next_map(self):
        """Načte další mapu; po poslední se začne znovu od první."""
        while True:
            self.current_map += 1
            path = f"maps/map{self.current_map}.txt"
            if os.path.exists(path):
                return self._load_map(path)
            if self.current_map == 1:
                raise SystemExit("No map found (maps/map1.txt)")
            self.current_map = 0

    def reload_map(self):
        return self._load_map(self.current_path or f"maps/map{self.current_map}.txt")

    @staticmethod
    def _ground_row(lines, width):
        """Nejčastější výška povrchu: pro každý sloupec vrch souvislé země u dna mapy."""
        rows = {}
        for x in range(width):
            y = len(lines) - 1
            col = lambda r: lines[r][x] if x < len(lines[r]) else " "
            if col(y) not in "ABCDEFGH":
                continue
            while y > 0 and col(y - 1) in "ABCDEFGH":
                y -= 1
            rows[y] = rows.get(y, 0) + 1
        return max(rows, key=rows.get) if rows else len(lines) - 1

    @staticmethod
    def _ground_below(lines, x, y):
        """Horní hrana prvního pevného políčka pod (x, y) v pixelech (pro nohy atrakcí)."""
        for yy in range(y + 1, len(lines)):
            if x < len(lines[yy]) and lines[yy][x] in "ABCDEFGHIKLMNOR":
                return tiles_to_pixels(yy)
        return tiles_to_pixels(len(lines))

    def _tileset(self, name):
        """Sada dlaždic pro mapu: terén A-H se nahradí obrázky tile_X_<name>.png (např. winter)."""
        if name not in self._tileset_cache:
            tiles = list(self.tiles)
            for i, ch in enumerate("ABCDEFGHIJKLMNOPQRS"[:len(tiles)]):   # i římsy, lešení... (towerout)
                path = f"tile_{ch}_{name}.png"
                if os.path.exists(f"images/{path}"):
                    tiles[i] = self.load_image(path)
            # spodní hrany pro terén, pod kterým je volno (strop tunelu): under_bottom/bl/br_<name>.png
            under = [f"under_{k}_{name}.png" for k in ("bottom", "bl", "br")]
            self._under_cache = getattr(self, "_under_cache", {})
            self._under_cache[name] = ([self.load_image(p) for p in under]
                                       if all(os.path.exists(f"images/{p}") for p in under) else None)
            for i in (15, 16, 18):                        # přemalované mraky, větve, duha zůstanou jednosměrné
                if i < len(tiles):
                    self.oneway_tiles.add(tiles[i])
            self._tileset_cache[name] = tiles
        return self._tileset_cache[name]

    def _load_layer(self, name):
        if name not in self._layer_cache:
            file, speed = LAYERS[name]
            self._layer_cache[name] = (self.load_image(file), speed)
        return self._layer_cache[name]

    def _load_map(self, path):
        with open(path, encoding="utf-8", errors="replace") as f:
            raw = f.read().splitlines()
        lines = [ln for ln in raw if not ln.startswith("#")]
        layer_names = []
        tiles = self.tiles
        weather = None
        horizon = None
        water = 0
        backdrop = next_part = sky = None
        dark = 0
        wind = False
        surface = None
        tileset = None
        bigtower = None
        self.current_path = path
        for ln in raw:                                   # řádky "# layers: ..." a "# tileset: ..." v hlavičce
            key = ln[1:].strip().lower() if ln.startswith("#") else ""
            if key.startswith("layers:"):
                layer_names = ln.split(":", 1)[1].split()
            elif key.startswith("tileset:"):
                tileset = ln.split(":", 1)[1].strip().lower()
                tiles = self._tileset(tileset)
            elif key.startswith("weather:"):
                weather = ln.split(":", 1)[1].strip().lower()
            elif key.startswith("horizon:"):                 # řádek, na který dosednou vrstvy pozadí
                horizon = int(ln.split(":", 1)[1])
            elif key.startswith("water:"):                   # stoupající voda, rychlost v px/ms
                water = float(ln.split(":", 1)[1])
            elif key.startswith("backdrop:"):                # zeď za mapou místo nebe
                backdrop = self.backdrops.get(ln.split(":", 1)[1].strip().lower())
            elif key.startswith("sky:"):                     # jiná obloha, např. night
                sky = self.skies.get(ln.split(":", 1)[1].strip().lower())
            elif key.startswith("bigtower:"):              # velká vodárna místo malé (finále), obrázek images/<jméno>.png
                name = ln.split(":", 1)[1].strip()
                if os.path.exists(f"images/{name}.png"):
                    bigtower = self.load_image(f"{name}.png")
            elif key.startswith("water_surface:"):           # hladina rybníka: řádek, pod ním se plave
                surface = int(ln.split(":", 1)[1])
            elif key.startswith("wind:"):                    # poryvy větru
                val = ln.split(":", 1)[1].strip().lower()
                wind = "strong" if val == "strong" else val in ("on", "yes", "1")   # strong = silný vítr
            elif key.startswith("dark:"):                    # tma 0-255
                dark = max(0, min(255, int(ln.split(":", 1)[1])))
            elif key.startswith("next:"):                    # druhá část úrovně (za vraty vodárny)
                next_part = os.path.join(os.path.dirname(path), ln.split(":", 1)[1].strip() + ".txt")
        width = max(len(ln) for ln in lines)
        new_map = TileMap(width, len(lines))
        new_map.layers = [self._load_layer(n) for n in layer_names
                          if n in LAYERS and os.path.exists(f"images/{LAYERS[n][0]}")]
        new_map.ground_row = self._ground_row(lines, width) if horizon is None else horizon
        new_map.weather = weather
        new_map.backdrop = backdrop
        new_map.sky = sky
        new_map.dark = dark
        new_map.wind = wind
        under = getattr(self, "_under_cache", {}).get(tileset) if tileset else None
        if under is not None:                         # terén s volnem pod sebou dostane spodní hranu
            terrain = set("ABCDEFGH")
            grid = [ln.ljust(width) for ln in lines]
            ch_at = lambda x, y: grid[y][x] if 0 <= y < len(grid) and 0 <= x < width else ""
            for y in range(len(grid)):
                for x in range(width):
                    if ch_at(x, y) in terrain and ch_at(x, y + 1) not in terrain and y + 1 < len(grid):
                        if ch_at(x - 1, y) not in terrain:
                            new_map.under[(x, y)] = under[1]
                        elif ch_at(x + 1, y) not in terrain:
                            new_map.under[(x, y)] = under[2]
                        else:
                            new_map.under[(x, y)] = under[0]
        new_map.surface_y = tiles_to_pixels(surface) + 16 if surface is not None else None
        new_map.next_part = next_part
        new_map.water_speed = water
        if water:
            new_map.water_y = tiles_to_pixels(len(lines) + 1)     # voda začíná pod mapou
        spawn = None
        for y, line in enumerate(lines):
            for x, ch in enumerate(line):
                tile = ord(ch) - ord("A")
                if 0 <= tile < len(tiles):
                    new_map.set_tile(x, y, tiles[tile])
                elif ch in self.decor:
                    new_map.decor[(x, y)] = self.decor[ch]
                elif ch == "o":
                    self._add_sprite(new_map, self.coin_sprite, x, y)
                elif ch == "!":
                    self._add_sprite(new_map, self.music_sprite, x, y)
                elif ch == "w" and self.friend_sprite is not None:
                    self._add_sprite(new_map, self.friend_sprite, x, y)
                elif ch == "p" and self.checkpoint_sprite is not None:
                    self._add_sprite(new_map, self.checkpoint_sprite, x, y)
                elif ch == "k" and self.key_sprite is not None:
                    self._add_sprite(new_map, self.key_sprite, x, y)
                elif ch == "*":
                    self._add_sprite(new_map, self.goal_sprite, x, y)
                elif ch == "1":
                    self._add_sprite(new_map, self.grub_sprite, x, y)
                elif ch == "2":
                    self._add_sprite(new_map, self.fly_sprite, x, y)
                elif (ch == "V" and self.stalactite_sprite is not None) or \
                        (ch == "Y" and self.icicle_sprite is not None):
                    s = (self.stalactite_sprite if ch == "V" else self.icicle_sprite).clone()   # visí ze stropu
                    s.set_x(tiles_to_pixels(x) + (TILE_SIZE - s.width) // 2)
                    s.set_y(tiles_to_pixels(y))
                    new_map.sprites.append(s)
                elif ch == "X" and self.skull_sprite is not None:
                    self._add_sprite(new_map, self.skull_sprite, x, y)
                elif ch in "=:" and self.platform_image is not None:
                    # = jezdí vodorovně, : svisle; plošina začíná v horní části políčka
                    img = self.platform_image
                    new_map.platforms.append(MovingPlatform(
                        img, tiles_to_pixels(x) + (TILE_SIZE - img.get_width()) // 2, tiles_to_pixels(y),
                        vertical=(ch == ":")))
                elif ch == "&" and self.seat_image is not None:
                    # houpačka: políčko je závěs, sedačka visí o 4 dlaždice níž; každá je o čtvrt kyvu napřed
                    n = sum(1 for r in new_map.platforms if isinstance(r, Ride) and r.kind == "swing")
                    new_map.platforms.append(Ride(self.seat_image, "swing", tiles_to_pixels(x) + TILE_SIZE // 2,
                                                  tiles_to_pixels(y) + 8, phase=n * Ride.SWING_MS / 4, draw_dy=2))
                elif ch == "%" and self.gondola_images:
                    # ruské kolo: políčko je střed, 8 gondol dokola
                    cx, cy = tiles_to_pixels(x) + TILE_SIZE // 2, tiles_to_pixels(y) + TILE_SIZE // 2
                    gondolas = []
                    for k in range(8):
                        img = self.gondola_images[k % len(self.gondola_images)]
                        g = Ride(img, "wheel", cx, cy, phase=k * Ride.WHEEL_MS / 8, draw_dy=2)
                        new_map.platforms.append(g)
                        gondolas.append(g)
                    new_map.rides.append(("wheel", cx, cy, self._ground_below(lines, x, y), gondolas))
                elif ch == "+" and self.carousel_image is not None and self.horse_images:
                    # kolotoč: stojí na políčku (spodkem), koníci jezdí dokola a poskakují
                    img = self.carousel_image
                    left = tiles_to_pixels(x) + (TILE_SIZE - img.get_width()) // 2
                    top = tiles_to_pixels(y + 1) - img.get_height()
                    new_map.big_decor.append((left, top, img))
                    horses = []
                    for k, him in enumerate(self.horse_images):
                        h = Ride(him, "horse", tiles_to_pixels(x) + TILE_SIZE // 2, top + 110,
                                 phase=k * Ride.HORSE_MS / len(self.horse_images), draw_dy=12)
                        new_map.platforms.append(h)
                        horses.append(h)
                    new_map.rides.append(("carousel", top + 75, top + 204, horses))
                elif ch == "t" and self.spring_images is not None:
                    a, b = self.spring_images
                    new_map.springs.append(Spring(a, b, tiles_to_pixels(x) + (TILE_SIZE - a.get_width()) // 2,
                                                  tiles_to_pixels(y + 1) - a.get_height()))
                elif ch in "/\\" and self.stair_images[1] is not None:
                    d = 1 if ch == "/" else -1                   # šikmé schody: chodí se po nich nahoru
                    new_map.slopes[(x, y)] = d
                    new_map.decor[(x, y)] = self.stair_images[d]
                elif ch in "()" and self.rainbow_images[1] is not None:
                    d = 1 if ch == "(" else -1                   # duha: ( stoupá doprava, ) klesá doprava
                    new_map.slopes[(x, y)] = d
                    new_map.rainbow_slopes.add((x, y))
                    new_map.decor[(x, y)] = self.rainbow_images[d]
                    if d < 0:
                        new_map.decor_dx[(x, y)] = TILE_SIZE - self.rainbow_images[d].get_width()
                elif ch in "{}" and self.snow_slope_images[1] is not None:
                    d = 1 if ch == "{" else -1                   # sněhový svah: { stoupá doprava, } doleva
                    new_map.slopes[(x, y)] = d
                    new_map.snow_slopes.add((x, y))
                    new_map.decor[(x, y)] = self.snow_slope_images[d]
                elif ch == "@":
                    spawn = (x, y)                                # tady hráč začíná
                elif ch == "~" and self.swamp_images[0] is not None:
                    # bažinná voda: hladina, nebo hlubina, když je nad ní taky voda
                    above = y > 0 and x < len(lines[y - 1]) and lines[y - 1][x] in "~l-"
                    new_map.swamp[(x, y)] = self.swamp_images[1 if above else 0]
                elif ch == "l" and self.lily_image is not None:
                    # leknín plave na hladině (políčko je zároveň voda)
                    new_map.swamp[(x, y)] = self.swamp_images[0]
                    img = self.lily_image
                    new_map.platforms.append(LilyPad(img, tiles_to_pixels(x) + (TILE_SIZE - img.get_width()) // 2,
                                                      tiles_to_pixels(y) - 2))
                elif ch == "-" and self.log_image is not None:
                    # kláda plave po vodě sem a tam (políčko je zároveň voda)
                    new_map.swamp[(x, y)] = self.swamp_images[0]
                    img = self.log_image
                    new_map.platforms.append(MovingPlatform(img, tiles_to_pixels(x) + (TILE_SIZE - img.get_width()) // 2,
                                                            tiles_to_pixels(y) - 4))
                elif ch == "T" and self.tree_image is not None:
                    # jabloň: T = políčko, kde stojí kmen (obrázek je vycentrovaný a stojí na zemi)
                    img = self.tree_image
                    new_map.big_decor.append((tiles_to_pixels(x) + (TILE_SIZE - img.get_width()) // 2,
                                              tiles_to_pixels(y + 1) - img.get_height(), img))
                elif ch == "a" and self.apple_image is not None:
                    img = self.apple_image                         # jablko visí v koruně stromu
                    new_map.apples.append(Apple(img, tiles_to_pixels(x) + (TILE_SIZE - img.get_width()) // 2,
                                                tiles_to_pixels(y) + (TILE_SIZE - img.get_height()) // 2))
                elif ch == "i" and self.fish_sprite is not None:
                    self._add_sprite(new_map, self.fish_sprite, x, y)
                    new_map.sprites[-1].set_y(tiles_to_pixels(y) + 18)    # ryba plave uprostřed políčka
                elif ch == "x" and self.crayfish_sprite is not None:
                    self._add_sprite(new_map, self.crayfish_sprite, x, y)
                elif ch == "y" and self.firefly_sprite is not None:
                    self._add_sprite(new_map, self.firefly_sprite, x, y)
                    new_map.sprites[-1].set_y(tiles_to_pixels(y) + 16)
                elif ch == "q" and self.mosquito_sprite is not None:
                    for i in range(3):                             # hejno tří komárů
                        s = self.mosquito_sprite.clone()
                        s.phase = i * 2.1
                        s.t = i * 700.0
                        s.set_x(tiles_to_pixels(x) + (TILE_SIZE - s.width) // 2)
                        s.set_y(tiles_to_pixels(y) + (TILE_SIZE - s.height) // 2)
                        new_map.sprites.append(s)
                elif ch == "h" and self.owl_sprite is not None:
                    self._add_sprite(new_map, self.owl_sprite, x, y)    # sova sedí na tom, co je pod ní
                elif ch == "W" and (self.tower_images[0] is not None or bigtower is not None):
                    # vodárna: znak W = levý dolní roh obrázku; vrata uprostřed dole
                    img = bigtower if bigtower is not None else self.tower_images[0]
                    tx = tiles_to_pixels(x)
                    ty = tiles_to_pixels(y + 1) - img.get_height()
                    gate = pygame.Rect(tx + img.get_width() // 2 - 24, ty + img.get_height() - 70, 48, 40)
                    new_map.tower = [tx, ty, img, gate, False]
                elif ch == "7" and self.bat_sprite is not None:
                    s = self.bat_sprite.clone()                  # visí u stropu
                    s.set_x(tiles_to_pixels(x) + (TILE_SIZE - s.width) // 2)
                    s.set_y(tiles_to_pixels(y))
                    new_map.sprites.append(s)
                elif ch == "8" and self.spider_sprite is not None:
                    s = self.spider_sprite.clone()               # visí na vlákně od stropu
                    s.set_x(tiles_to_pixels(x) + (TILE_SIZE - s.width) // 2)
                    s.set_y(tiles_to_pixels(y) + 16)               # visí kousek pod úchytem
                    s.anchor_y = tiles_to_pixels(y)
                    new_map.sprites.append(s)
                elif ch == "6" and self.eagle_sprite is not None:
                    self._add_sprite(new_map, self.eagle_sprite, x, y)
                elif ch == "4" and self.snowball_sprite is not None:
                    self._add_sprite(new_map, self.snowball_sprite, x, y)
                elif ch == "5" and self.rabbit_sprite is not None:
                    self._add_sprite(new_map, self.rabbit_sprite, x, y)
                elif ch == "3" and self.frog_sprite is not None:
                    self._add_sprite(new_map, self.frog_sprite, x, y)
        vent = self.decor.get("e")
        new_map.vents = [[tiles_to_pixels(x) + TILE_SIZE // 2, tiles_to_pixels(y) + 40, 500 + 700 * (i % 3)]
                         for i, ((x, y), img) in enumerate(sorted(new_map.decor.items())) if vent is not None and img is vent]
        puddle = self.decor.get("_")
        new_map.puddles = {pos for pos, img in new_map.decor.items() if puddle is not None and img is puddle}
        for (x, y) in new_map.snow_slopes:                # zem hned pod svahem je pro lišáka průchozí
            if new_map.get_tile(x, y + 1) is not None:
                new_map.soft_fill.add((x, y + 1))
        new_map.garland = self.decor.get("^")
        new_map.garland_blink = self.garland_blink
        swings = sorted((r for r in new_map.platforms if isinstance(r, Ride) and r.kind == "swing"),
                        key=lambda r: (r.cy, r.cx))
        group = []
        for r in swings + [None]:                         # houpačky v jedné řadě blízko sebe mají společný rám
            if group and (r is None or r.cy != group[-1].cy or r.cx - group[-1].cx > 7 * TILE_SIZE):
                x0, x1 = group[0].cx - TILE_SIZE, group[-1].cx + TILE_SIZE
                gy = [self._ground_below(lines, pixels_to_tiles(int(xx)), pixels_to_tiles(int(group[0].cy)))
                      for xx in (x0, x1)]
                new_map.rides.append(("frame", x0, x1, group[0].cy - 8, gy, group))
                group = []
            if r is not None:
                group.append(r)
        if new_map.dark:                                  # atrakce svítí do tmy
            for ride in new_map.rides:
                if ride[0] == "wheel":
                    new_map.static_lights.append((ride[1], ride[2], Ride.WHEEL_R + 110))
                elif ride[0] == "carousel":
                    new_map.static_lights.append((ride[3][0].cx, ride[1] + 30, 190))
            for (x, y), img in new_map.decor.items():
                if img is self.decor.get("^"):
                    new_map.static_lights.append((tiles_to_pixels(x) + TILE_SIZE // 2, tiles_to_pixels(y) + 16, 90))
        if new_map.dark:                                  # lampy svítí do tmy
            for (x, y), img in new_map.decor.items():
                if img is self.decor.get("j"):
                    new_map.static_lights.append((tiles_to_pixels(x) + TILE_SIZE // 2,
                                                  tiles_to_pixels(y) + TILE_SIZE - img.get_height() + 24, 150))
        if new_map.dark:                                  # v tmě svítí světlušky, cíl, praporky a noty
            for s in new_map.sprites:
                if isinstance(s, Firefly):
                    s.light = 70
                elif isinstance(s, Goal):
                    s.light = 110
                elif isinstance(s, Checkpoint):
                    s.light = 80
                elif isinstance(s, Music):
                    s.light = 46
        # pavouk se spouští tak hluboko, aby dosáhl na hlavu toho, kdo jde pod ním
        for s in new_map.sprites:
            if isinstance(s, Spider):
                col = pixels_to_tiles(s.x + s.width / 2)
                r = pixels_to_tiles(s.anchor_y) + 1
                while r < new_map.height and new_map.get_tile(col, r) is None and (col, r) not in new_map.slopes:
                    r += 1
                floor = tiles_to_pixels(r) + (TILE_SIZE // 2 if (col, r) in new_map.slopes else 0)
                s.drop = max(TILE_SIZE, min(10 * TILE_SIZE, floor - 60 - s.height - s.y))
        # předměty a postavy uvnitř jeskyně: jejich políčko dostane jeskynní pozadí
        # (v mapě je na tom místě písmeno postavy, ne "c")
        cave = self.decor.get("c")
        if cave is not None:
            for y, line in enumerate(lines):
                for x, ch in enumerate(line):
                    if ch in "o!*123456XVYkpt=:" and (x, y) not in new_map.decor:
                        near = [new_map.decor.get(p) for p in ((x - 1, y), (x + 1, y), (x, y - 1), (x, y + 1))]
                        if near.count(cave) >= 2:
                            new_map.decor[(x, y)] = cave
        player = self.player_sprite.clone()
        if spawn is not None:
            player.set_x(tiles_to_pixels(spawn[0]) + (TILE_SIZE - player.width) // 2)
            player.set_y(tiles_to_pixels(spawn[1] + 1) - player.height)
        else:
            player.set_x(tiles_to_pixels(3))
            player.set_y(0)
        new_map.player = player
        return new_map

    @staticmethod
    def _add_sprite(game_map, host, tile_x, tile_y):
        """Sprite se postaví doprostřed dlaždice, nohama na její spodní hranu."""
        sprite = host.clone()
        sprite.set_x(tiles_to_pixels(tile_x) + (tiles_to_pixels(1) - sprite.width) // 2)
        sprite.set_y(tiles_to_pixels(tile_y + 1) - sprite.height)
        game_map.sprites.append(sprite)


def _light_mask(radius, color, alpha, cache={}):
    """Kruh světla: uprostřed průhledný, k okraji houstne do tmy (pro BLEND_RGBA_MIN)."""
    key = (radius, color, alpha)
    if key not in cache:
        m = pygame.Surface((radius * 2, radius * 2), pygame.SRCALPHA)
        m.fill(color + (alpha,))
        for r in range(radius, 0, -2):
            k = r / radius
            a = int(alpha * min(1.0, k ** 1.8))
            pygame.draw.circle(m, color + (a,), (radius, radius), r)
        cache[key] = m
    return cache[key]


class Snowfall:
    """Padající vločky přes obrazovku. Posouvají se i s kamerou, takže působí, že jsou ve světě."""
    COLORS = [(255, 255, 255), (236, 244, 255), (214, 230, 250)]

    def __init__(self, count=140, size=(1066, 600)):     # size = velikost obrazovky (posílá ji renderer)
        import random
        self.rnd = random.Random(7)
        self.w, self.h = size
        self.flakes = [self._new(self.rnd.uniform(0, self.h)) for _ in range(count)]
        self.last = None
        self.cam = None

    def _new(self, y=-4):
        r = self.rnd
        depth = r.choice((1, 1, 2, 2, 3))                 # 1 = daleko (malé, pomalé), 3 = blízko
        return [r.uniform(0, self.w), y, depth, r.uniform(0, 6.28), r.choice(self.COLORS)]

    def draw(self, screen, offset_x, offset_y):
        now = pygame.time.get_ticks()
        dt = 16 if self.last is None else min(50, now - self.last)
        self.last = now
        cdx = cdy = 0
        if self.cam is not None:
            cdx, cdy = offset_x - self.cam[0], offset_y - self.cam[1]
        self.cam = (offset_x, offset_y)
        for f in self.flakes:
            depth = f[2]
            f[3] += dt * 0.002
            f[0] += math.sin(f[3]) * 0.03 * dt + cdx * depth * 0.3     # vítr + posun s kamerou
            f[1] += (0.03 + 0.025 * depth) * dt + cdy * depth * 0.3
            if f[1] > self.h + 4:
                f[:] = self._new()
            f[0] %= self.w
            if f[1] < -10:
                f[1] += self.h + 10
            s = 2 * depth                                  # velikost vločky v pixelech (2, 4, 6)
            screen.fill(f[4], (int(f[0]), int(f[1]), s, s))


class Leaffall(Snowfall):
    """Padající listí: větší oranžové a hnědé lístky, které se kývají; ve větru letí do strany."""
    COLORS = [(232, 128, 40), (214, 84, 36), (244, 182, 56), (176, 70, 40), (200, 150, 60)]

    def __init__(self, count=60, size=(1066, 600)):
        super().__init__(count, size)

    def draw(self, screen, offset_x, offset_y, wind=0.0):
        now = pygame.time.get_ticks()
        dt = 16 if self.last is None else min(50, now - self.last)
        self.last = now
        cdx = cdy = 0
        if self.cam is not None:
            cdx, cdy = offset_x - self.cam[0], offset_y - self.cam[1]
        self.cam = (offset_x, offset_y)
        for f in self.flakes:
            depth = f[2]
            f[3] += dt * 0.003
            f[0] += (math.sin(f[3]) * 0.05 + wind * 3.0 * depth) * dt + cdx * depth * 0.3
            f[1] += (0.02 + 0.015 * depth) * dt * (0.6 if abs(wind) > 0.05 else 1.0) + cdy * depth * 0.3
            if f[1] > self.h + 6:
                f[:] = self._new()
            f[0] %= self.w
            if f[1] < -10:
                f[1] += self.h + 10
            s = 2 + depth                                  # lístek: kosočtverec, který se kývá
            x, y = int(f[0]), int(f[1])
            tilt = 1 if math.sin(f[3] * 2) > 0 else -1
            screen.fill(f[4], (x, y, s + 1, max(2, s - 1)))
            screen.fill(f[4], (x + tilt, y - 1, s - 1, 1))


class TileMapRenderer:
    SKY_COLOR = (130, 196, 255)     # barva nebe (stejná jako v background.png)

    DARK_COLOR = (6, 8, 26)

    def __init__(self, background=None):
        self.background = background
        self.dark_surface = None
        self.snow = None                # sněžení (vytvoří se při prvním vykreslení zasněžené mapy)
        self.leaves = None              # padající listí

    BULBS = [(255, 90, 90), (255, 214, 80), (110, 220, 120), (100, 170, 255), (230, 120, 255)]

    def draw_ride(self, screen, ride, ox, oy):
        """Ruské kolo (nohy, obruč, paprsky ke gondolám), rám houpaček s řetězy, tyče koníků."""
        steel, dark_steel = (196, 200, 214), (120, 124, 140)
        if ride[0] == "wheel":
            _, cx, cy, ground, gondolas = ride
            c = (int(cx) + ox, int(cy) + oy)
            r = Ride.WHEEL_R
            if c[0] < -r - 100 or c[0] > screen.get_width() + r + 100:
                return
            for side in (-1, 1):                         # nohy do země
                pygame.draw.line(screen, dark_steel, c, (c[0] + side * int(r * 0.6), ground + oy), 7)
            pygame.draw.circle(screen, steel, c, r, 4)
            pygame.draw.circle(screen, dark_steel, c, r - 22, 2)
            for g in gondolas:                           # paprsky a závěsy gondol
                ax, ay = int(g.anchor[0]) + ox, int(g.anchor[1]) + oy
                pygame.draw.line(screen, steel, c, (ax, ay), 3)
                pygame.draw.line(screen, dark_steel, (ax, ay), (ax, int(g.y) + oy), 3)
            pygame.draw.circle(screen, (236, 190, 80), c, 16)
            pygame.draw.circle(screen, (30, 22, 24), c, 16, 2)
        elif ride[0] == "frame":
            _, x0, x1, y, grounds, seats = ride
            if x1 + ox < -50 or x0 + ox > screen.get_width() + 50:
                return
            y = int(y) + oy
            for gx, gy in zip((x0, x1), grounds):        # sloupy rámu
                pygame.draw.line(screen, dark_steel, (int(gx) + ox, y), (int(gx) + ox, gy + oy), 8)
            pygame.draw.line(screen, (150, 70, 60), (int(x0) + ox - 8, y), (int(x1) + ox + 8, y), 12)   # trám
            pygame.draw.line(screen, (196, 100, 80), (int(x0) + ox - 8, y - 3), (int(x1) + ox + 8, y - 3), 3)
            for s in seats:                              # řetězy k okrajům sedačky
                px_, py_ = int(s.cx) + ox, int(s.cy) + oy
                for ex in (s.x + 6, s.x + s.width - 6):
                    pygame.draw.line(screen, steel, (px_, py_), (int(ex) + ox, int(s.y) + oy), 2)
                pygame.draw.circle(screen, (60, 60, 70), (px_, py_), 5)
        elif ride[0] == "carousel":
            _, top, floor, horses = ride
            for h in horses:                             # tyče, na kterých koníci jezdí
                x = int(h.anchor[0]) + ox
                pygame.draw.line(screen, (236, 200, 90), (x, int(top) + oy), (x, int(floor) + oy), 4)

    def draw_glow(self, screen, game_map, ox, oy):
        """Barevná světla lunaparku svítí přes tmu: girlandy blikají, po obruči kola běží žárovky."""
        sw, sh = screen.get_size()
        t = pygame.time.get_ticks()
        for (x, y), img in game_map.decor.items():
            if img is game_map.garland and game_map.garland is not None:
                px_, py_ = tiles_to_pixels(x) + ox, tiles_to_pixels(y) + oy
                if -TILE_SIZE < px_ < sw and -TILE_SIZE < py_ < sh:
                    blink = game_map.garland_blink if (t // 600 + x) % 2 and game_map.garland_blink else img
                    screen.blit(blink, (px_, py_ + TILE_SIZE - img.get_height()))
        for ride in game_map.rides:
            if ride[0] != "wheel":
                continue
            _, cx, cy, _, gondolas = ride
            a0 = 2 * math.pi * gondolas[0].t / Ride.WHEEL_MS
            for k in range(24):
                a = a0 + k * math.pi / 12
                bx = int(cx + Ride.WHEEL_R * math.cos(a)) + ox
                by = int(cy + Ride.WHEEL_R * math.sin(a)) + oy
                if -10 < bx < sw + 10 and -10 < by < sh + 10:
                    col = self.BULBS[(k + t // 250) % 5]
                    pygame.draw.circle(screen, col, (bx, by), 5)
                    pygame.draw.circle(screen, (255, 255, 255), (bx - 1, by - 1), 2)

    def draw_darkness(self, screen, game_map, offset_x, offset_y):
        """Tma přes celou scénu s „dírami“ světla kolem postavy a kolem světlušek, cíle, praporků."""
        sw, sh = screen.get_size()
        if self.dark_surface is None or self.dark_surface.get_size() != (sw, sh):
            self.dark_surface = pygame.Surface((sw, sh), pygame.SRCALPHA)
        dark = self.dark_surface
        alpha = game_map.dark
        dark.fill(self.DARK_COLOR + (alpha,))
        p = game_map.player
        flicker = int(3 * math.sin(pygame.time.get_ticks() / 140))
        lights = [(p.x + p.width / 2, p.y + p.height / 2, game_map.light_radius + flicker)]
        lights += [(x, y, r + flicker) for x, y, r in game_map.static_lights]
        for s in game_map.sprites:
            r = getattr(s, "light", 0)
            if isinstance(s, Owl) and s.is_alive():
                r = 26 if s.mode == s.HANG else 0          # svítící oči sedící sovy
            if r:
                lights.append((s.x + s.width / 2, s.y + s.height / 2, r))
        for lx, ly, r in lights:
            r = max(8, int(r) // 4 * 4)
            sx, sy = int(lx) + offset_x, int(ly) + offset_y
            if -r < sx < sw + r and -r < sy < sh + r:
                dark.blit(_light_mask(r, self.DARK_COLOR, alpha), (sx - r, sy - r), special_flags=pygame.BLEND_RGBA_MIN)
        screen.blit(dark, (0, 0))

    def draw(self, screen, game_map):
        sw, sh = screen.get_size()
        player = game_map.player
        map_width = tiles_to_pixels(game_map.width)
        map_height = tiles_to_pixels(game_map.height)

        # kamera sleduje hráče vodorovně i svisle, ale nevyjede za okraje mapy
        offset_x = sw // 2 - round_half_up(player.x) - TILE_SIZE
        offset_x = max(min(offset_x, 0), sw - map_width)
        offset_y = sh // 2 - round_half_up(player.y) - player.height // 2
        offset_y = max(min(offset_y, 0), sh - map_height)   # nižší mapa než okno: přilepí se dolů

        bg = game_map.sky if game_map.sky is not None else self.background
        screen.fill(bg.get_at((0, 0)) if bg is not None else self.SKY_COLOR)
        if game_map.backdrop is not None:              # vnitřek budovy: zeď místo nebe
            bd = game_map.backdrop
            bw, bh = bd.get_size()
            y = offset_y % bh - bh
            while y < sh:
                x = offset_x % bw - bw
                while x < sw:
                    screen.blit(bd, (x, y))
                    x += bw
                y += bh
            bg = None
        if bg is not None:
            # pozadí se posouvá pomaleji než mapa (paralaxa), svisle stojí
            if map_width > sw:
                x = int(offset_x * (sw - bg.get_width()) / (sw - map_width))
            else:
                x = 0
            screen.blit(bg, (x, 0))

        # další vrstvy (hory, les): opakují se dokola a posouvají se pomaleji než mapa.
        # Spodkem sedí na povrchu země (ground_row), když je kamera dole; při pohledu nahoru
        # klesají pomaleji než mapa, takže působí vzdáleně.
        bottom_offset = sh - map_height                  # offset_y, když je kamera úplně dole
        ground = bottom_offset + tiles_to_pixels(game_map.ground_row) + TILE_SIZE // 2
        for image, speed in game_map.layers:
            w, h = image.get_size()
            x = int(offset_x * speed) % w - w
            y = ground - h + int((offset_y - bottom_offset) * speed)
            if y >= sh:
                continue
            while x < sw:
                screen.blit(image, (x, y))
                x += w
            if y + h < sh:                       # pod vrstvou nesmí prosvítat nebe
                screen.fill(image.get_at((0, h - 1)), (0, y + h, sw, sh - y - h))

        if game_map.surface_y is not None:              # rybník: pod hladinou voda, do hloubky tmavší
            top = game_map.surface_y + offset_y
            if top < sh:
                band = 32
                for y in range(max(0, top - top % band if top > 0 else 0), sh, band):
                    depth = max(0, (y - offset_y) - game_map.surface_y) / max(1, map_height - game_map.surface_y)
                    c = (int(70 - 40 * depth), int(150 - 70 * depth), int(200 - 60 * depth))
                    screen.fill(c, (0, max(y, top), sw, band - (max(y, top) - y)))
        if game_map.tower is not None:                   # vodárna: velká kulisa za lišákem
            tx, ty, img = game_map.tower[:3]
            screen.blit(img, (tx + offset_x, ty + offset_y))
        for tx, ty, img in game_map.big_decor:            # jabloně
            if -img.get_width() < tx + offset_x < sw:
                screen.blit(img, (tx + offset_x, ty + offset_y))

        first_x = pixels_to_tiles(-offset_x)
        last_x = first_x + pixels_to_tiles(sw) + 1
        first_y = max(pixels_to_tiles(-offset_y), 0)
        last_y = min(first_y + pixels_to_tiles(sh) + 2, game_map.height - 1)   # +1: vysoké dekorace zespodu
        for y in range(first_y, last_y + 1):
            for x in range(first_x, last_x + 1):
                image = game_map.get_tile(x, y)
                if image is not None:
                    image = game_map.under.get((x, y), image)
                    shake = 0
                    if (x, y) in game_map.crumbling:       # drolící se plošina se třese
                        shake = 3 if (game_map.crumbling[(x, y)] // 50) % 2 else -3
                    screen.blit(image, (tiles_to_pixels(x) + offset_x + shake, tiles_to_pixels(y) + offset_y))
                deco = game_map.decor.get((x, y))
                if deco is not None:           # dekorace: za postavami, lišák prochází skrz
                    # vyšší dekorace (okno přes 2 dlaždice) stojí na svém políčku a sahá nahoru
                    dy = TILE_SIZE - deco.get_height()
                    ddx = game_map.decor_dx.get((x, y), 0)
                    screen.blit(deco, (tiles_to_pixels(x) + ddx + offset_x, tiles_to_pixels(y) + dy + offset_y))

        for ride in game_map.rides:                      # konstrukce atrakcí lunaparku (za plošinami)
            self.draw_ride(screen, ride, offset_x, offset_y)
        for pl in game_map.platforms:                    # pohyblivé plošiny
            screen.blit(pl.image, (round_half_up(pl.x) + offset_x,
                                   round_half_up(pl.y) - getattr(pl, "draw_dy", 0) + offset_y))
        for sp in game_map.springs:                      # trampolíny
            screen.blit(sp.get_image(), (round_half_up(sp.x) + offset_x, round_half_up(sp.y) + offset_y))
        if game_map.companion is not None:            # parťák za lišákem
            cx, cy = game_map.companion.get_pos()
            screen.blit(game_map.companion.get_image(), (round_half_up(cx) + offset_x, round_half_up(cy) + offset_y))
        screen.blit(player.get_image(), (round_half_up(player.x) - player.hit_left + offset_x,
                                         round_half_up(player.y) + offset_y))
        for a in game_map.apples:                        # jablka (na stromě se před pádem zatřesou)
            if a.state != a.GONE:
                wiggle = int(2 * math.sin(pygame.time.get_ticks() / 25)) if a.state == a.SHAKE else 0
                screen.blit(a.image, (round_half_up(a.x) + offset_x + wiggle, round_half_up(a.y) + offset_y))
        for sprite in game_map.sprites:
            x = round_half_up(sprite.x) + offset_x
            y = round_half_up(sprite.y) + offset_y
            if getattr(sprite, "anchor_y", None) is not None and sprite.is_alive():   # pavoučí vlákno
                cx = x + sprite.width // 2
                pygame.draw.line(screen, (226, 226, 236), (cx, sprite.anchor_y + offset_y), (cx, y + 4), 2)
            screen.blit(sprite.get_image(), (x - sprite.hit_left, y))
            # tvor se probudí, až se ocitne na obrazovce
            if isinstance(sprite, Creature) and 0 <= x < sw:
                sprite.wake_up()
        for x, y, _, _, image, _ in game_map.debris:   # úlomky rozbitých dlaždic
            screen.blit(image, (round_half_up(x) + offset_x, round_half_up(y) + offset_y))
        for bx, by, ph in game_map.bubbles:             # bubliny se vzduchem
            sx, sy = int(bx + 3 * math.sin(ph)) + offset_x, int(by) + offset_y
            pygame.draw.circle(screen, (230, 245, 255), (sx, sy), 9, 2)
            screen.fill((255, 255, 255), (sx - 4, sy - 5, 3, 3))
        if game_map.surface_y is not None:              # průsvitná voda přes všechno pod hladinou
            top = max(0, game_map.surface_y + offset_y)
            if top < sh:
                veil = pygame.Surface((sw, sh - top), pygame.SRCALPHA)
                veil.fill((40, 120, 200, 60))
                screen.blit(veil, (0, top))
                t = pygame.time.get_ticks() / 200
                wy = game_map.surface_y + offset_y
                if 0 <= wy < sh:                          # vlnky na hladině
                    for x in range(0, sw, 8):
                        h = int(2 * math.sin(t + (x - offset_x) / 30))
                        screen.fill((200, 236, 255), (x, wy + h - 1, 8, 3))
        for (x, y), img in game_map.swamp.items():       # bažinná voda: přes postavy (potápějí se)
            px_, py_ = tiles_to_pixels(x) + offset_x, tiles_to_pixels(y) + offset_y
            if -TILE_SIZE < px_ < sw and -TILE_SIZE < py_ < sh:
                screen.blit(img, (px_, py_))
        if game_map.dark:
            self.draw_darkness(screen, game_map, offset_x, offset_y)
            self.draw_glow(screen, game_map, offset_x, offset_y)
        if game_map.water_y is not None:                 # stoupající voda přes celou scénu
            wy = round_half_up(game_map.water_y) + offset_y
            if wy < sh:
                top = max(wy, 0)
                water = pygame.Surface((sw, sh - top), pygame.SRCALPHA)
                water.fill((40, 110, 200, 140))
                screen.blit(water, (0, top))
                if wy >= -8:                             # zvlněná hladina
                    t = pygame.time.get_ticks() / 180
                    for x in range(0, sw, 8):
                        h = 3 + int(2 * math.sin(t + x / 40))
                        screen.fill((170, 220, 255), (x, wy - h + 3, 8, 3))
        if game_map.weather == "snow":                   # sněžení přes celou scénu
            if self.snow is None:
                self.snow = Snowfall(size=(sw, sh))
            self.snow.draw(screen, offset_x, offset_y)
        elif game_map.weather == "leaves":                # padající listí, ve větru letí do strany
            if self.leaves is None:
                self.leaves = Leaffall(size=(sw, sh))
            self.leaves.draw(screen, offset_x, offset_y, game_map.wind_force)
        p = game_map.player
        if getattr(p, "stun", 0) > 0 and p.is_alive():   # omráčený lišák: hvězdičky nad hlavou
            t = pygame.time.get_ticks() / 160
            cx, cy = p.x + p.width / 2 + offset_x, p.y + offset_y - 6
            for i in range(3):
                a = t + i * 2.094
                sx, sy = int(cx + 22 * math.cos(a)), int(cy + 7 * math.sin(a))
                for col, w in (((40, 22, 20), 2), ((255, 226, 80), 0)):     # obrys, pak hvězdička
                    screen.fill(col, (sx - 2 - w, sy - 6 - w, 4 + 2 * w, 12 + 2 * w))
                    screen.fill(col, (sx - 6 - w, sy - 2 - w, 12 + 2 * w, 4 + 2 * w))
                screen.fill((255, 250, 200), (sx - 1, sy - 1, 2, 2))
