"""F4-15: regenerate the tiling ground textures in the style guide's palette (docs/STIL_REHBERI.md, decision B).

The old ones were procedural with strong diagonal stripes (grass, foliage) and black, wavy plank outlines (wood), so the
repetition showed as a grid over large areas. These are seamless (periodic noise made with an FFT blur), isotropic
(no direction), and low contrast: brightness deviation within the guide's 0.03-0.06.
  T_Grass_Stylized   512  grass #449336 / light grass #51A63D, soft blotches
  T_Foliage_Detailed 512  foliage #267A2E with a little grass, soft blotches
  T_Wood_Planks      512  wood #84502C, straight planks, per-plank tone, fine grain, seams a darker wood tone
  T_Sand_Stylized    512  sand #E1C589, soft blotches (the old one had ripple stripes)
  T_Ground_MacroNoise 512 grey, large soft blotches: the ground materials read it at a second, much larger scale to
                          break the repetition of the first (M_Grass_Tex, M_Sand_Tex, M_Wood_Tex, M_Farm_SoilFurrow)
Writes PNGs next to the existing ones (SourceArt/Art/Textures). Run with any Python 3 that has numpy and Pillow, or
Blender's Python: blender -b -P Tools/Textures/gen_ground_textures_f4_15.py
"""
import os
import numpy as np

HERE = os.path.dirname(os.path.abspath(__file__))
OUT = os.path.normpath(os.path.join(HERE, "..", "..", "SourceArt", "Art", "Textures"))
N = 512
rng = np.random.default_rng(4015)


def hexrgb(h):
    h = h.lstrip("#")
    return np.array([int(h[i:i + 2], 16) / 255.0 for i in (0, 2, 4)])


def periodic_noise(n, sigma, aniso=(1.0, 1.0)):
    """Seamless smooth noise in [0,1] (gaussian-blurred white noise, blurred in frequency space so it wraps)."""
    w = rng.standard_normal((n, n))
    fy = np.fft.fftfreq(n)[:, None] * aniso[1]
    fx = np.fft.fftfreq(n)[None, :] * aniso[0]
    g = np.exp(-2 * (np.pi * sigma) ** 2 * (fx ** 2 + fy ** 2))
    r = np.real(np.fft.ifft2(np.fft.fft2(w) * g))
    r -= r.min()
    return r / max(r.max(), 1e-9)


def save(name, rgb):
    rgb = np.clip(rgb, 0, 1)
    img = (rgb * 255.0 + 0.5).astype(np.uint8)
    path = os.path.join(OUT, name + ".png")
    try:
        from PIL import Image
        Image.fromarray(img, "RGB").save(path)
    except ImportError:
        import bpy  # Blender's Python has no Pillow: write through an image datablock
        im = bpy.data.images.new(name, N, N, alpha=False)
        px = np.ones((N, N, 4), dtype=np.float32)
        px[:, :, :3] = img[::-1] / 255.0
        im.pixels.foreach_set(px.ravel())
        im.filepath_raw = path
        im.file_format = "PNG"
        im.save()
    lum = (0.2126 * rgb[..., 0] + 0.7152 * rgb[..., 1] + 0.0722 * rgb[..., 2])
    print("[TEX] %s mean %s brightness deviation %.3f" % (path, np.round(rgb.reshape(-1, 3).mean(0) * 255).astype(int), lum.std()))


def blotchy(c_main, c_alt, alt_amount, bright_dev):
    big = periodic_noise(N, 40.0)
    mid = periodic_noise(N, 12.0)
    fine = periodic_noise(N, 2.5)
    t = np.clip(0.65 * big + 0.35 * mid, 0, 1)
    col = c_main[None, None, :] * (1 - alt_amount * t[..., None]) + c_alt[None, None, :] * (alt_amount * t[..., None])
    shade = 1.0 + bright_dev * 2.0 * ((0.6 * mid + 0.4 * fine) - 0.5) * 2.0
    return col * shade[..., None]


def grass():
    save("T_Grass_Stylized", blotchy(hexrgb("#449336"), hexrgb("#51A63D"), 1.0, 0.16))


def foliage():
    save("T_Foliage_Detailed", blotchy(hexrgb("#267A2E"), hexrgb("#449336"), 0.6, 0.2))


def wood():
    base = hexrgb("#84502C")
    rows = 8
    h = N // rows
    img = np.zeros((N, N, 3))
    y = np.arange(N)[:, None]
    x = np.arange(N)[None, :]
    grain = periodic_noise(N, 1.2, aniso=(0.08, 1.0))      # stretched along x: wood fibre
    soft = periodic_noise(N, 10.0)
    plank_id = np.zeros((N, N), dtype=int)
    seam = np.zeros((N, N))
    for r in range(rows):
        y0, y1 = r * h, (r + 1) * h
        off = (r % 2) * (N // 4) + (r // 2 % 2) * (N // 8)
        ends = [(off + k * (N // 2)) % N for k in range(2)]
        xs = (x - off) % N
        pid = r * 2 + (xs >= N // 2)
        plank_id[y0:y1, :] = np.broadcast_to(pid, (h, N))
        seam[y0:y0 + 2, :] = 1.0                                    # long joint between rows
        for e in ends:
            seam[y0:y1, e % N] = 1.0                                 # butt joints
            seam[y0:y1, (e + 1) % N] = 0.6
    tones = 1.0 + rng.uniform(-0.10, 0.10, size=plank_id.max() + 1)
    col = base[None, None, :] * tones[plank_id][..., None]
    col *= (1.0 + 0.30 * (grain - 0.5) + 0.12 * (soft - 0.5))[..., None]
    col = col * (1 - 0.32 * seam[..., None])                       # joints: a darker wood tone, not black
    save("T_Wood_Planks", col)


def sand():
    save("T_Sand_Stylized", blotchy(hexrgb("#E1C589"), hexrgb("#E1C589") * 0.9, 1.0, 0.12))


def macro():
    t = np.clip(0.7 * periodic_noise(N, 30.0) + 0.3 * periodic_noise(N, 9.0), 0, 1)
    t = (t - t.mean()) / (t.std() * 4.0) + 0.5          # centred on 0.5, most of it within 0.25..0.75
    save("T_Ground_MacroNoise", np.repeat(np.clip(t, 0, 1)[..., None], 3, axis=2))


grass()
foliage()
wood()
sand()
macro()
