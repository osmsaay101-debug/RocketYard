"""G-318: the music of the club ship out of the two tracks the user made with Suno (recorded from the browser).

<python with numpy and soundfile> Tools/Audio/make_club_music_g318.py dancer|dayi "<recording.wav>"
Cuts whole bars, closes the loop, sets the level. Then: Tools/UE5/import_club_clips_sounds_g100.py sounds MUS_Club_Dancer_Loop MUS_Club_Dayi_Loop
The dance follows the tempo written in ClubLocal::BeatOf (Source/RocketYard/Activities/ClubStage.cpp): another track needs its tempo there.
"""
import os, sys
import numpy as np, soundfile as sf

# bpm; first: where the first beat is (s); start, beats: what stays; ring: the end rings on over the beginning (s); fade: the end glides into what comes before the start (s); loud: mean level (dB)
TRACKS = {
    "dancer": dict(out="MUS_Club_Dancer_Loop", bpm=100.0, first=0.16, start=28, beats=288, ring=1.6, fade=0, loud=-14.7),  # without the quiet 17 s at the beginning, up to the last hit
    "dayi": dict(out="MUS_Club_Dayi_Loop", bpm=142.53, first=0.186, start=4, beats=88, ring=0, fade=0.2, loud=-16.7),  # after 88 beats the same phrase comes again
}
job = TRACKS[sys.argv[1]]
x, rate = sf.read(sys.argv[2], always_2d=True)
x = x.mean(1)
beat = 60 / job["bpm"]
a, n = round((job["first"] + job["start"] * beat) * rate), round(job["beats"] * beat * rate)
y = x[a:a + n].copy()
if job["ring"]:
    ring, soft = x[a + n:a + n + round(job["ring"] * rate)], round(0.003 * rate)
    y[:soft] *= np.linspace(0, 1, soft)
    y[:len(ring)] += ring * np.cos(np.linspace(0, np.pi / 2, len(ring))) ** 2
if job["fade"]:
    f = round(job["fade"] * rate)
    q = np.linspace(0, np.pi / 2, f)
    y[-f:] = y[-f:] * np.cos(q) + x[a - f:a] * np.sin(q)
y *= 10 ** (job["loud"] / 20) / np.sqrt((y ** 2).mean())
need = np.minimum(1, 0.93 / np.maximum(np.abs(y), 1e-6))  # a limiter: turns down only around the highest drum hits
w = round(0.004 * rate)
need = np.min(np.lib.stride_tricks.sliding_window_view(np.pad(need, w, mode="wrap"), 2 * w + 1), axis=1)
gain = np.convolve(np.pad(need, w, mode="wrap"), np.hanning(2 * w + 3)[1:-1] / np.hanning(2 * w + 3).sum(), "valid")
y *= gain
sf.write(os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "..", "SourceArt", "Audio", "Club", job["out"] + ".wav"), y, rate, subtype="PCM_16")
print("%s %.3f s, peak %.2f, limiter at work %.1f %% of the time, at most %.1f dB, step at the seam %.4f" % (job["out"], len(y) / rate, np.abs(y).max(), 100 * (gain < 0.97).mean(), -20 * np.log10(gain.min()), abs(y[0] - y[-1])))
