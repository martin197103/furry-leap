"""Převede hudbu hry (MIDI) na OGG pro webovou verzi: prohlížeč MIDI přehrát neumí.
Použití: python3 midi2ogg.py sounds   (potřebuje: pip install mido soundfile numpy)
Jednoduchý syntezátor: vibrafon (melodie), basa, bicí (šum a klesající tón)."""
import sys
import mido, numpy as np, soundfile as sf
SR = 44100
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
        if ch == 9:                                        # bicí: měkké, laděné údery bez ostrého šumu
            def soft_noise(k):                             # šum zbavený výšek (průměr sousedních vzorků)
                x = rng.uniform(-1, 1, k + 16)
                return np.convolve(x, np.ones(16) / 16, mode="valid")[:k] * 3
            if n in (35, 36):                              # velký buben
                d = 0.25; t = np.arange(int(d * SR)) / SR
                w = np.sin(2 * np.pi * (55 * t + 80 * (1 - np.exp(-t * 30)) / 30)) * np.exp(-t * 14) * 0.8
            elif n in (38, 40, 39):                        # malý buben / tlesk
                d = 0.14; t = np.arange(int(d * SR)) / SR
                w = (soft_noise(t.size) * 0.25 + np.sin(2 * np.pi * 180 * t) * 0.35) * np.exp(-t * 28)
            elif n in (60, 61, 62, 63, 64, 65, 66):        # bonga, konga, timbales: krátký laděný úder
                f0 = {60: 400, 61: 300, 62: 360, 63: 320, 64: 220, 65: 520, 66: 420}[n]
                d = 0.09 if n == 62 else 0.2; t = np.arange(int(d * SR)) / SR
                ph = 2 * np.pi * f0 * (t + 0.15 * (1 - np.exp(-t * 40)) / 40)   # tón lehce klesne
                w = np.sin(ph) * np.exp(-t * (35 if n == 62 else 14)) * 0.55
            else:                                          # činely, hi-hat
                d = 0.06; t = np.arange(int(d * SR)) / SR
                w = soft_noise(t.size) * 0.08 * np.exp(-t * 50)
            k = min(60, w.size); w[:k] *= np.linspace(0, 1, k)   # měkký náběh bez lupnutí
            w *= a * 0.7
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
