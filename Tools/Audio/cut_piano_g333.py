"""G-333: the piano of the casino ship, cut from real recordings (nothing is computed).
Source: Versilian Studios VSCO 2 Community Edition, "Keys/Upright Piano" (CC0), Player_dyn2_rr1_000..044.wav; file number NNN = MIDI note 21 + 2 * NNN.
Writes SourceArt/Audio/Instruments/SFX_Piano_<MIDI note>.wav; then run Tools/UE5/import_instrument_sounds_g323.py.
"C:/Program Files/Blender Foundation/Blender 5.3/5.3/python/bin/python.exe" Tools/Audio/cut_piano_g333.py <folder with the recordings>
"""
import os
import struct
import sys
import wave

import numpy as np

OUT = os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "..", "SourceArt", "Audio", "Instruments")
NOTES = range(41, 86, 4)      # the player's keys are 48..76; a note between two recordings plays the nearest one, at most two half tones away
LENGTH, FADE = 7.0, 2.0       # seconds
LOUD = -24.0                  # dBFS of the first second, the same for every note
PEAK = 0.8


def read(path):               # 24 bit stereo -> mono, -1..1
    b = open(path, "rb").read()
    i, rate, channels, bits = 12, 0, 0, 0
    while i < len(b) - 8:
        n = struct.unpack("<I", b[i + 4:i + 8])[0]
        if b[i:i + 4] == b"fmt ":
            channels, rate, _, _, bits = struct.unpack("<HIIHH", b[i + 10:i + 24])
        if b[i:i + 4] == b"data":
            assert bits == 24, path
            a = np.frombuffer(b[i + 8:i + 8 + n // (3 * channels) * 3 * channels], np.uint8).reshape(-1, 3).astype(np.int32)
            return ((a[:, 0] << 8 | a[:, 1] << 16 | a[:, 2] << 24) >> 8).reshape(-1, channels).mean(axis=1) / 2.0 ** 23, rate
        i += 8 + n + (n & 1)


def ear(x, sr):               # A-weighted: what the ear hears of it
    X = np.fft.rfft(x)
    f = np.fft.rfftfreq(len(x), 1 / sr) ** 2
    a = 12194.0 ** 2 * f ** 2 / ((f + 20.6 ** 2) * np.sqrt((f + 107.7 ** 2) * (f + 737.9 ** 2)) * (f + 12194.0 ** 2)) * 1.2589
    return np.fft.irfft(X * a, len(x))


def off(x, sr, note):         # how many cents the string is away from the note: its first overtones, weighted by their strength
    m = 1 << 20
    y = x[int(.15 * sr):int(2.15 * sr)]
    P, f = np.abs(np.fft.rfft(y * np.hanning(len(y)), m)), np.fft.rfftfreq(m, 1 / sr)
    got = []
    for h in (1, 2, 3):
        want = h * 440 * 2 ** ((note - 69) / 12)
        w = (f > want * 2 ** (-.5 / 12)) & (f < want * 2 ** (.5 / 12))
        k = np.argmax(P[w])
        got.append((1200 * np.log2(f[w][k] / want), P[w][k]))
    c, p = np.array(got).T
    return float((c * p).sum() / p.sum()), " ".join("%+.0f" % v for v in c)


def db(x):
    return 20 * np.log10(np.sqrt(np.mean(x * x)) + 1e-12)


if __name__ == "__main__":
    os.makedirs(OUT, exist_ok=True)
    for note in NOTES:
        x, sr = read(os.path.join(sys.argv[1], "Player_dyn2_rr1_%03d.wav" % ((note - 21) // 2)))
        x -= x.mean()
        first = max(0, int(np.argmax(np.abs(x) > np.abs(x).max() * 0.05)) - int(0.002 * sr))
        x = x[first:]
        cents, seen = off(x, sr, note)
        x = np.interp(np.arange(int(LENGTH * sr)) * 2 ** (-cents / 1200), np.arange(len(x)), x)      # an old piano: neighbours were up to 30 cents apart
        n = int(FADE * sr)
        x[-n:] *= np.cos(np.linspace(0, np.pi / 2, n)) ** 2
        x[:32] *= np.linspace(0, 1, 32)
        gain = min(LOUD - db(ear(x[:sr], sr)), 20 * np.log10(PEAK / np.abs(x).max()))
        x *= 10 ** (gain / 20)
        print("%03d gain %5.1f dB  loud %.1f  peak %.2f  end before the fade %.1f dB  tuned by %+.1f cents (overtones %s)" % (note, gain, db(ear(x[:sr], sr)), np.abs(x).max(), db(ear(x[-n - sr // 2:-n], sr)), -cents, seen))
        with wave.open(os.path.join(OUT, "SFX_Piano_%03d.wav" % note), "wb") as w:
            w.setnchannels(1), w.setsampwidth(2), w.setframerate(sr)
            w.writeframes(np.round(x * 32767).astype("<i2").tobytes())
