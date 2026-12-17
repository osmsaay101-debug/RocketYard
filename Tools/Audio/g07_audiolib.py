# G-07: small numpy audio helpers used by g07_build_sounds.py (run with Blender's bundled Python, which has numpy).
# Reads any PCM / float / extensible WAV, writes 48 kHz 16-bit PCM.
import struct
import numpy as np

RATE = 48000


def read_wav(path):
    """-> (float32 array [frames, channels] in -1..1, sample rate)"""
    with open(path, "rb") as f:
        data = f.read()
    if data[:4] != b"RIFF" or data[8:12] != b"WAVE":
        raise ValueError("not a wav: %s" % path)
    pos, fmt, raw = 12, None, None
    while pos + 8 <= len(data):
        cid, size = data[pos:pos + 4], struct.unpack("<I", data[pos + 4:pos + 8])[0]
        body = data[pos + 8:pos + 8 + size]
        if cid == b"fmt ":
            tag, ch, rate, _, _, bits = struct.unpack("<HHIIHH", body[:16])
            if tag == 0xFFFE and len(body) >= 26:
                tag = struct.unpack("<H", body[24:26])[0]
            fmt = (tag, ch, rate, bits)
        elif cid == b"data":
            raw = body
        pos += 8 + size + (size & 1)
    if not fmt or raw is None:
        raise ValueError("no fmt/data chunk: %s" % path)
    tag, ch, rate, bits = fmt
    if tag == 3 and bits == 32:
        x = np.frombuffer(raw[:len(raw) // 4 * 4], dtype="<f4").astype(np.float32)
    elif tag == 3 and bits == 64:
        x = np.frombuffer(raw[:len(raw) // 8 * 8], dtype="<f8").astype(np.float32)
    elif tag == 1 and bits == 16:
        x = np.frombuffer(raw[:len(raw) // 2 * 2], dtype="<i2").astype(np.float32) / 32768.0
    elif tag == 1 and bits == 24:
        b = np.frombuffer(raw[:len(raw) // 3 * 3], dtype=np.uint8).reshape(-1, 3).astype(np.int32)
        v = b[:, 0] | (b[:, 1] << 8) | (b[:, 2] << 16)
        v = np.where(v >= 1 << 23, v - (1 << 24), v)
        x = v.astype(np.float32) / float(1 << 23)
    elif tag == 1 and bits == 32:
        x = np.frombuffer(raw[:len(raw) // 4 * 4], dtype="<i4").astype(np.float32) / float(1 << 31)
    else:
        raise ValueError("unsupported wav format tag %d bits %d: %s" % (tag, bits, path))
    n = len(x) // ch
    return x[:n * ch].reshape(n, ch), rate


def write_wav(path, x, rate=RATE):
    """x: float array [frames] or [frames, channels]; 16-bit PCM with TPDF dither"""
    if x.ndim == 1:
        x = x[:, None]
    rng = np.random.default_rng(7)
    d = (rng.random(x.shape) - rng.random(x.shape)) / 32768.0
    s = np.clip(np.round((x + d) * 32767.0), -32768, 32767).astype("<i2")
    ch = x.shape[1]
    body = s.tobytes()
    hdr = b"RIFF" + struct.pack("<I", 36 + len(body)) + b"WAVE"
    hdr += b"fmt " + struct.pack("<IHHIIHH", 16, 1, ch, rate, rate * ch * 2, ch * 2, 16)
    hdr += b"data" + struct.pack("<I", len(body))
    with open(path, "wb") as f:
        f.write(hdr + body)


def resample(x, src, dst=RATE):
    """FFT resampling of a [frames, channels] array (band-limited, fine for clips and minute-long beds)"""
    if src == dst:
        return x.astype(np.float32)
    n = x.shape[0]
    m = int(round(n * dst / src))
    X = np.fft.rfft(x, axis=0)
    keep = min(X.shape[0], m // 2 + 1)
    Y = np.zeros((m // 2 + 1, x.shape[1]), dtype=X.dtype)
    Y[:keep] = X[:keep]
    return (np.fft.irfft(Y, n=m, axis=0) * (m / n)).astype(np.float32)


def to_mono(x, channels=None):
    """Mono mix; for B-format / quad sources pass the channels to use (W only for ambisonics)"""
    if channels is not None:
        x = x[:, channels]
    return x.mean(axis=1)


def to_stereo(x):
    if x.shape[1] == 1:
        return np.repeat(x, 2, axis=1)
    return x[:, :2]


def envelope(m, rate=RATE, hop_ms=2.0):
    hop = max(1, int(rate * hop_ms / 1000.0))
    n = len(m) // hop
    a = np.abs(m[:n * hop]).reshape(n, hop).max(axis=1)
    return a, hop


def find_onsets(m, rate=RATE, min_gap_s=0.22, rel_db=-18.0):
    """Starts of the separate hits/steps in a mono signal: rises of the peak envelope above rel_db of the loudest"""
    env, hop = envelope(m, rate)
    if env.max() <= 0:
        return []
    thr = env.max() * 10 ** (rel_db / 20.0)
    floor = env.max() * 10 ** ((rel_db - 14.0) / 20.0)
    onsets, i, gap = [], 0, int(min_gap_s * rate / hop)
    armed = True
    while i < len(env):
        if armed and env[i] >= thr:
            j = i  # walk back to where it left the floor
            while j > 0 and env[j - 1] > floor and i - j < int(0.03 * rate / hop):
                j -= 1
            onsets.append(j * hop)
            armed = False
            i += gap
            continue
        if not armed and env[i] < floor:
            armed = True
        i += 1
    return onsets


def trim_head(m, rate=RATE, rel_db=-40.0, keep_ms=2.0):
    """Drops the silence before the sound, keeping keep_ms (< 5 ms) before it starts"""
    peak = np.abs(m).max() if m.ndim == 1 else np.abs(m).max()
    if peak <= 0:
        return m
    a = np.abs(m) if m.ndim == 1 else np.abs(m).max(axis=1)
    idx = int(np.argmax(a >= peak * 10 ** (rel_db / 20.0)))
    return m[max(0, idx - int(rate * keep_ms / 1000.0)):]


def trim_tail(m, rate=RATE, rel_db=-55.0, fade_ms=30.0):
    peak = np.abs(m).max()
    if peak <= 0:
        return m
    a = np.abs(m) if m.ndim == 1 else np.abs(m).max(axis=1)
    over = np.nonzero(a >= peak * 10 ** (rel_db / 20.0))[0]
    end = min(len(m), int(over[-1]) + int(rate * 0.02)) if len(over) else len(m)
    m = m[:end].copy()
    return fade_out(m, rate, fade_ms)


def fade_out(m, rate=RATE, ms=30.0):
    n = min(len(m), int(rate * ms / 1000.0))
    if n > 1:
        r = np.linspace(1.0, 0.0, n, dtype=np.float32)
        m[-n:] = m[-n:] * (r if m.ndim == 1 else r[:, None])
    return m


def fade_in(m, rate=RATE, ms=1.5):
    n = min(len(m), int(rate * ms / 1000.0))
    if n > 1:
        r = np.linspace(0.0, 1.0, n, dtype=np.float32)
        m[:n] = m[:n] * (r if m.ndim == 1 else r[:, None])
    return m


def normalize(m, peak_db=-2.0):
    p = np.abs(m).max()
    return m if p <= 0 else (m * (10 ** (peak_db / 20.0) / p)).astype(np.float32)


def highpass(m, rate=RATE, hz=60.0):
    """One-pole high-pass: removes rumble / DC under the step or hit"""
    if hz <= 0:
        return m
    a = np.exp(-2.0 * np.pi * hz / rate)
    y = np.empty_like(m)
    prev_x = np.zeros(m.shape[1:], dtype=np.float32) if m.ndim > 1 else 0.0
    prev_y = np.zeros(m.shape[1:], dtype=np.float32) if m.ndim > 1 else 0.0
    # vectorised enough for clips; beds are filtered block by block
    for i in range(len(m)):
        prev_y = a * (prev_y + m[i] - prev_x)
        prev_x = m[i]
        y[i] = prev_y
    return y


def seamless_loop(x, rate=RATE, seconds=60.0, start_s=5.0, xfade_s=3.0):
    """A loop of `seconds` cut from x [frames, ch]: the tail after the loop end is crossfaded (equal power) into its
    start, so the last sample leads straight into the first"""
    s = int(start_s * rate)
    n = int(seconds * rate)
    f = int(xfade_s * rate)
    if s + n + f > len(x):
        s = max(0, len(x) - n - f)
        n = min(n, len(x) - s - f)
    body = x[s:s + n].copy()
    tail = x[s + n:s + n + f]
    t = np.linspace(0.0, 1.0, f, dtype=np.float32)[:, None]
    body[:f] = body[:f] * np.sqrt(t) + tail * np.sqrt(1.0 - t)
    return body


def peak_db(m):
    p = np.abs(m).max()
    return 20 * np.log10(max(p, 1e-9))


def head_silence_ms(m, rate=RATE, rel_db=-40.0):
    a = np.abs(m) if m.ndim == 1 else np.abs(m).max(axis=1)
    p = a.max()
    if p <= 0:
        return 0.0
    return 1000.0 * int(np.argmax(a >= p * 10 ** (rel_db / 20.0))) / rate
