"""Převede hudbu hry (MIDI) na OGG pro webovou verzi: prohlížeč MIDI přehrát neumí.
Použití: python3 midi2ogg.py sounds   (potřebuje: pip install mido soundfile numpy)
Jednoduchý syntezátor: vibrafon (melodie), basa, bicí (šum a klesající tón)."""
import sys
import mido, numpy as np, soundfile as sf
SR = 22050
def notes(path):
    m = mido.MidiFile(path); t = 0.0; on = {}; out = []
    for msg in m:                          # iterace přes MidiFile dává čas v sekundách
        t += msg.time
        if msg.type == "note_on" and msg.velocity > 0:
            on[(msg.channel, msg.note)] = (t, msg.velocity)
        elif msg.type in ("note_off", "note_on"):
            k = (msg.channel, msg.note)
            if k in on:
                s, v = on.pop(k); out.append((msg.channel, msg.note, s, t, v))
    return out, m.length
def freq(n): return 440.0 * 2 ** ((n - 69) / 12)
def render(path, dst):
    ns, length = notes(path)
    buf = np.zeros(int(SR * (length + 1.5)))
    rng = np.random.default_rng(1)
    for ch, n, s, e, v in ns:
        a = v / 127
        i0 = int(s * SR)
        if ch == 9:                                        # bicí
            if n in (35, 36):                              # velký buben
                d = 0.25; t = np.arange(int(d * SR)) / SR
                w = np.sin(2 * np.pi * (60 * t + 90 * (1 - np.exp(-t * 30)) / 30)) * np.exp(-t * 14) * 0.9
            elif n in (38, 40, 39):                        # malý buben / tlesk
                d = 0.18; t = np.arange(int(d * SR)) / SR
                w = (rng.uniform(-1, 1, t.size) * 0.6 + np.sin(2 * np.pi * 190 * t) * 0.3) * np.exp(-t * 22)
            elif n in (60, 61, 62, 63, 64, 65, 66):        # bonga, konga, timbales: krátký laděný úder
                f0 = {60: 400, 61: 300, 62: 360, 63: 320, 64: 220, 65: 520, 66: 420}[n]
                d = 0.07 if n == 62 else 0.16; t = np.arange(int(d * SR)) / SR
                w = (np.sin(2 * np.pi * f0 * t * (1 + 0.25 * np.exp(-t * 40))) * 0.7
                     + rng.uniform(-1, 1, t.size) * 0.12 * np.exp(-t * 60)) * np.exp(-t * (40 if n == 62 else 16))
            else:                                          # činely, hi-hat
                d = 0.08 if n in (42, 44) else 0.35; t = np.arange(int(d * SR)) / SR
                w = np.diff(rng.uniform(-1, 1, t.size + 1)) * 0.25 * np.exp(-t * (45 if d < 0.1 else 9))
            w *= a
        else:
            d = max(e - s, 0.05) + (0.6 if ch == 0 else 0.1)
            t = np.arange(int(d * SR)) / SR; f = freq(n)
            if ch == 0:                                    # vibrafon: čistý tón, svrchní harmonická, chvění
                w = (np.sin(2 * np.pi * f * t) + 0.25 * np.sin(2 * np.pi * 4 * f * t) * np.exp(-t * 12))
                w *= np.exp(-t * 2.6) * (1 + 0.18 * np.sin(2 * np.pi * 5.5 * t)) * 0.32
            else:                                          # basa: trojúhelník s útlumem
                w = 2 / np.pi * np.arcsin(np.sin(2 * np.pi * f * t)) * np.exp(-t * 3) * 0.5
            rel = np.ones_like(w); k = min(200, w.size); rel[-k:] = np.linspace(1, 0, k)
            w *= rel * a
        buf[i0:i0 + w.size] += w[:max(0, buf.size - i0)]
    # dozvuk konce se přimíchá na začátek, ať smyčka navazuje
    L = int(length * SR); tail = buf[L:]; buf = buf[:L]; buf[:tail.size] += tail
    buf /= max(1e-6, np.abs(buf).max()) / 0.8
    sf.write(dst, buf.astype(np.float32), SR, format="OGG", subtype="VORBIS")
    print(dst, round(L / SR, 1), "s")
for name in ("music", "music_nodrums"):
    render(f"{sys.argv[1]}/{name}.midi", f"{sys.argv[1]}/{name}.ogg")
