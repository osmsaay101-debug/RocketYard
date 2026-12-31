# G-363: the gong of the ring on the club ship, out of a real recording ("80,TheGong.wav", Sonniss GDC 2024; CREDITS.md).
#   uv run --with numpy --with soundfile python Tools/Audio/cut_ring_gong_g363.py <folder with the recording>
import os
import sys

import numpy as np

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
from build_chosen_sounds_g318 import loudness
from g07_audiolib import RATE, resample, write_wav
import soundfile as sf

OUT = os.path.join(HERE, "..", "..", "SourceArt", "Audio", "Club")
SECONDS, LOW = 4.2, 70                  # LOW: the rumble under so many Hz is taken away, small loudspeakers cannot play it
like, _ = sf.read(os.path.join(OUT, "SFX_Club_Cheer.wav"), always_2d=True)
x, rate = sf.read(os.path.join(sys.argv[1], [f for f in os.listdir(sys.argv[1]) if "TheGong" in f or f == "643.wav"][0]), always_2d=True)
x = resample(x.mean(1, keepdims=True), rate, RATE) if rate != RATE else x.mean(1, keepdims=True)
f = np.fft.rfft(x, axis=0)
x = np.fft.irfft(f * np.clip(np.fft.rfftfreq(len(x), 1 / RATE) / LOW - 0.5, 0, 1)[:, None], len(x), axis=0)
start = max(0, int(np.argmax(np.abs(x[:, 0]) > 0.12 * np.abs(x).max())) - int(0.004 * RATE))
x = x[start:start + int(SECONDS * RATE)]
t = np.arange(len(x)) / RATE
x *= (np.clip(t / 0.002, 0, 1) * np.clip((t[-1] - t) / 1.4, 0, 1))[:, None]
x *= 10 ** ((loudness(like.mean(1, keepdims=True)) + 1 - loudness(x)) / 20)
print("peak %.2f, %.2f s, start %.3f, like %.1f dB" % (np.abs(x).max(), len(x) / RATE, start / RATE, loudness(like.mean(1, keepdims=True))))
x = np.where(np.abs(x) > 0.6, np.sign(x) * (0.6 + 0.29 * np.tanh((np.abs(x) - 0.6) / 0.29)), x)
write_wav(os.path.join(OUT, "SFX_Club_Gong.wav"), x.astype(np.float32))
