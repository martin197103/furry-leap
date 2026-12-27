"""Jednorázový nástroj: z sounds/music.midi vyrobí sounds/music_nodrums.midi.

Původní hra ztlumila bicí (MIDI stopa č. 1) za běhu. pygame to neumí, proto
máme dva soubory a hra mezi nimi přepíná. Potřebuje:  pip install mido
"""
import mido

src = mido.MidiFile("sounds/music.midi")
out = mido.MidiFile(type=src.type, ticks_per_beat=src.ticks_per_beat)
for i, track in enumerate(src.tracks):
    # stopa 1 = bicí (kanál 10): vyhodíme jen noty, délka stopy zůstane.
    # Ze všech stop vyhodíme i meta událost 0x21 (midi_port), kterou fluidsynth nezná a hlásí ji.
    drop = ("note_on", "note_off", "midi_port") if i == 1 else ("midi_port",)
    new, carry = mido.MidiTrack(), 0
    for msg in track:
        if msg.type in drop:
            carry += msg.time
        else:
            new.append(msg.copy(time=msg.time + carry))
            carry = 0
    out.tracks.append(new)
out.save("sounds/music_nodrums.midi")
