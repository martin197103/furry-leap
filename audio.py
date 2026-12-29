"""Zvuky a hudba: SoundManager, EchoFilter a MidiPlayer z originálu v jednom souboru."""
import array
import math
import os
import struct
import sys

import pygame


def _wav_rate(path):
    """Vzorkovací frekvence z hlavičky WAV nebo OGG souboru (bez modulu wave, ten v prohlížeči chybí)."""
    with open(path, "rb") as f:
        head = f.read(64)
    i = head.find(b"fmt ")                  # WAV
    if i >= 0:
        return struct.unpack_from("<I", head, i + 12)[0]
    i = head.find(b"\x01vorbis")            # OGG (webová verze: pygbag mění .wav na .ogg)
    if i >= 0:
        return struct.unpack_from("<I", head, i + 12)[0]
    return 22050


def make_echo_sound(path, delay=2000, decay=0.7):
    """Načte zvuk a přidá ozvěnu jako EchoFilter v originále.

    Ozvěna: každý vzorek + decay * vzorek před `delay` vzorky (už s ozvěnou).
    `delay` je ve vzorcích původního WAV souboru; přepočítá se na frekvenci mixéru.
    Zvuk se prodlouží, aby ozvěna doznila na 1 % původní hlasitosti.
    """
    sound = pygame.mixer.Sound(path)
    freq, size, channels = pygame.mixer.get_init()
    if abs(size) != 16:                     # neobvyklý formát mixéru: zvuk bez ozvěny
        return sound
    samples = array.array("h", sound.get_raw())
    d = max(1, int(delay * freq / _wav_rate(path))) * channels   # vzorky jsou prokládané po kanálech
    extra = d * math.ceil(math.log(0.01) / math.log(decay))
    out = array.array("h", samples)
    out.extend(bytes(2 * extra))            # prodloužení nulami (2 bajty na vzorek)
    for i in range(d, len(out)):
        v = out[i] + decay * out[i - d]
        out[i] = 32767 if v > 32767 else -32768 if v < -32768 else int(v)
    return pygame.mixer.Sound(buffer=out.tobytes())


def make_buzz_sound(seconds=1.0):
    """Bzučení vosy: drsný tón kolem 190 Hz, který se chvěje (vyrobený v programu)."""
    freq, size, channels = pygame.mixer.get_init()
    n = int(freq * seconds)
    out = array.array("h")
    for i in range(n):
        t = i / freq
        f = 190 + 12 * math.sin(2 * math.pi * 7 * t)           # chvění výšky
        phase = (t * f) % 1.0
        v = (phase * 2 - 1) * 0.6 + (0.4 if phase < 0.3 else -0.4)   # pila + obdélník
        amp = 0.55 + 0.45 * math.sin(2 * math.pi * 23 * t)      # mávání křídel
        s = int(v * amp * 9000)
        for _ in range(channels):
            out.append(s)
    return pygame.mixer.Sound(buffer=out.tobytes())


class Audio:
    """Zvukové efekty a hudba na pozadí. Bez zvukové karty hra poběží potichu."""

    def __init__(self):
        self.enabled = True             # zvukové efekty
        self.music_ok = True            # hudba na pozadí
        self.drums = False              # hra začíná bez bicích (jako originál)
        self.cave = False               # lišák je v jeskyni: zvuky s ozvěnou
        try:
            pygame.mixer.init()
            self.prize = pygame.mixer.Sound("sounds/prize.wav")
            self.boop = pygame.mixer.Sound("sounds/boop2.wav")
            self.prize_echo = make_echo_sound("sounds/prize.wav")
            self.clap = pygame.mixer.Sound("sounds/clap.wav") if os.path.exists("sounds/clap.wav") else None
            # jeskyně: kratší a hustší ozvěna
            self.prize_cave = make_echo_sound("sounds/prize.wav", delay=3500, decay=0.55)
            self.boop_cave = make_echo_sound("sounds/boop2.wav", delay=3500, decay=0.55)
            self.buzz = make_buzz_sound()
            self.buzz_channel = None
        except pygame.error as e:
            print("Sound not available:", e)
            self.enabled = False
        self._play_music()

    def _play_music(self):
        if not self.music_ok:
            return
        name = "music.midi" if self.drums else "music_nodrums.midi"
        if sys.platform == "emscripten":            # prohlížeč MIDI neumí: hudba převedená do OGG,
            name = "music_nodrums.ogg"              # a to bez bicích (v prohlížeči chrčely)
        try:
            pygame.mixer.music.load("sounds/" + name)
            pygame.mixer.music.play(-1)             # -1 = dokola
        except pygame.error as e:
            print("Could not play music (the game continues without it):", e)
            self.music_ok = False

    def toggle_drums(self):
        """Přepne bicí. (pygame neumí ztlumit jednu MIDI stopu, přepíná se celý soubor.)"""
        self.drums = not self.drums
        self._play_music()

    def pause_music(self):
        if self.music_ok:
            pygame.mixer.music.pause()

    def resume_music(self):
        if self.music_ok:
            pygame.mixer.music.unpause()

    def set_buzz(self, left, right):
        """Bzučení vosy: hlasitost pro levý a pravý reproduktor (0 = ticho)."""
        if not self.enabled:
            return
        if left <= 0.01 and right <= 0.01:
            self.stop_buzz()
            return
        if self.buzz_channel is None or not self.buzz_channel.get_busy():
            self.buzz_channel = self.buzz.play(-1)
        if self.buzz_channel is not None:
            self.buzz_channel.set_volume(left, right)

    def stop_buzz(self):
        if self.enabled and self.buzz_channel is not None:
            self.buzz_channel.stop()
            self.buzz_channel = None

    def play_prize(self):
        if self.enabled:
            (self.prize_cave if self.cave else self.prize).play()

    def play_boop(self):
        if self.enabled:
            (self.boop_cave if self.cave else self.boop).play()

    def play_goal_short(self):
        """Krátký zvuk pro život navíc (hvězda s ozvěnou)."""
        if self.enabled:
            self.prize_echo.play()

    def play_goal(self):
        """Zvuk dokončení úrovně: potlesk, a když chybí, hvězda s ozvěnou."""
        if self.enabled:
            (self.clap or self.prize_echo).play()
