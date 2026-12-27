"""Vlastní pixelové písmo Furry Leap.

Znaky jsou nakreslené v images/font.png: buňky 6 x 8 pixelů, 16 znaků na řádek,
v pořadí podle CHARS. Písmeno smí zabrat nejvýš 5 x 7 pixelů v levém horním rohu buňky;
šířka znaku se pozná automaticky podle nakreslených sloupců.
Písmo umí jen velká písmena; malá se při psaní převedou na velká.

Obrázek můžeš upravovat v libovolném pixel-art editoru. Nový znak přidáš tak, že ho
nakreslíš do další volné buňky a připíšeš ho na konec CHARS.
"""
import pygame

CHARS = "ABCDEFGHIJKLMNOPQRSTUVWXYZ0123456789!?.,:-+x'/()"
COLS = 16
CELL_W, CELL_H = 6, 8
GLYPH_H = 7
SPACE_W = 3          # šířka mezery (v pixelech písma)
GAP = 1              # mezera mezi písmeny
OUTLINE = (40, 22, 20)


class PixelFont:
    def __init__(self, path="images/font.png"):
        sheet = pygame.image.load(path).convert_alpha()
        self.glyphs = {}
        for i, ch in enumerate(CHARS):
            cx, cy = (i % COLS) * CELL_W, (i // COLS) * CELL_H
            cols = [x for x in range(CELL_W)
                    if any(sheet.get_at((cx + x, cy + y)).a for y in range(GLYPH_H))]
            width = max(cols) + 1 if cols else SPACE_W
            mask = [[sheet.get_at((cx + x, cy + y)).a > 0 for x in range(width)]
                    for y in range(GLYPH_H)]
            self.glyphs[ch] = mask
        self._cache = {}

    def _prepare(self, text):
        # malé x je samostatný znak (např. "x 3"), ostatní písmena se převedou na velká
        return "".join(c if c == "x" else c.upper() for c in text)

    def _width(self, text):
        w = 0
        for ch in text:
            w += (len(self.glyphs[ch][0]) if ch in self.glyphs else SPACE_W) + GAP
        return max(w - GAP, 0)

    def size(self, text, scale=3):
        """Velikost hotového nápisu v pixelech obrazovky (včetně obrysu)."""
        text = self._prepare(text)
        return ((self._width(text) + 2) * scale, (GLYPH_H + 2) * scale)

    def render(self, text, color, scale=3, outline=True, shade=True, gradient=None):
        """Nápis jako Surface. shade = spodní řádky trochu tmavší (pixel-art stínování).

        gradient = seznam 7 barev, jedna pro každý řádek písmene (shora dolů); přebije color.
        """
        gradient = tuple(gradient) if gradient else None
        key = (text, color, scale, outline, shade, gradient)
        if key in self._cache:
            return self._cache[key]
        text = self._prepare(text)
        w, h = self._width(text) + 2, GLYPH_H + 2          # +2 = místo na obrys
        small = pygame.Surface((w, h), pygame.SRCALPHA)
        dark = tuple(int(c * 0.78) for c in color)
        x = 1
        filled = set()
        for ch in text:
            mask = self.glyphs.get(ch)
            if mask is None:
                x += SPACE_W + GAP
                continue
            for gy, row in enumerate(mask):
                for gx, on in enumerate(row):
                    if on:
                        if gradient:
                            c = gradient[gy]
                        else:
                            c = dark if shade and gy >= GLYPH_H - 2 else color
                        small.set_at((x + gx, 1 + gy), c)
                        filled.add((x + gx, 1 + gy))
            x += len(mask[0]) + GAP
        if outline:
            for (fx, fy) in filled:
                for dx in (-1, 0, 1):
                    for dy in (-1, 0, 1):
                        p = (fx + dx, fy + dy)
                        if p not in filled and 0 <= p[0] < w and 0 <= p[1] < h:
                            small.set_at(p, OUTLINE)
        img = pygame.transform.scale(small, (w * scale, h * scale))   # nejbližší soused = ostré pixely
        self._cache[key] = img
        return img
