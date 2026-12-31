"""G-323: the bağlama of the dorm, cut from real recordings (nothing is computed).
Source: "Baglama Notes" by fcerim (CC0), https://freesound.org/people/fcerim/packs/40093/ (needs a login there), unpacked into one folder.
Writes SourceArt/Audio/Instruments/SFX_Baglama_<MIDI note>.wav; then run Tools/UE5/import_instrument_sounds_g323.py. Blender reads the mp3:
"C:/Program Files/Blender Foundation/Blender 5.3/blender.exe" --background --factory-startup --python Tools/Audio/cut_baglama_g323.py -- <folder with the mp3>
"""
import glob
import os
import sys
import wave

import aud
import numpy as np

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from cut_piano_g333 import OUT, PEAK, db, ear, off

# MIDI note -> the name in the pack; the notes were measured, some names say something else (quarter tones: "2", "3")
NOTES = {43: "gl", 44: "abl", 45: "a", 46: "bb", 47: "b", 48: "c", 49: "cs", 50: "d1n", 51: "eb", 52: "e", 53: "f", 54: "fsharp", 55: "g", 56: "ab", 57: "ah", 58: "bbh",
         59: "bh", 60: "ch", 61: "cs3h", 62: "dh", 63: "ebh", 64: "eh"}
LOUD, FADE = -24.0, 0.35      # as loud as the piano; seconds

folder = sys.argv[sys.argv.index("--") + 1]
os.makedirs(OUT, exist_ok=True)
for note, name in NOTES.items():
    sound = aud.Sound.file(glob.glob(os.path.join(folder, "*__baglama_%s.mp3" % name))[0])
    sr, x = int(sound.specs[0]), np.array(sound.data(), dtype=float).mean(axis=1)
    x -= x.mean()
    x = x[max(0, int(np.argmax(np.abs(x) > np.abs(x).max() * 0.05)) - int(0.002 * sr)):]
    cents, seen = off(x[:int(1.9 * sr)], sr, note)
    x = np.interp(np.arange(0, len(x) - 1, 2 ** (-cents / 1200)), np.arange(len(x)), x)
    n = int(FADE * sr)
    x[-n:] *= np.cos(np.linspace(0, np.pi / 2, n)) ** 2
    x[:32] *= np.linspace(0, 1, 32)
    gain = min(LOUD - db(ear(x[:sr], sr)), 20 * np.log10(PEAK / np.abs(x).max()))
    x *= 10 ** (gain / 20)
    print("VV %03d %-6s %.2f s  gain %5.1f dB  loud %.1f  peak %.2f  tuned by %+.1f cents (overtones %s)" % (note, name, len(x) / sr, gain, db(ear(x[:sr], sr)), np.abs(x).max(), -cents, seen))
    with wave.open(os.path.join(OUT, "SFX_Baglama_%03d.wav" % note), "wb") as w:
        w.setnchannels(1), w.setsampwidth(2), w.setframerate(sr)
        w.writeframes(np.round(x * 32767).astype("<i2").tobytes())
