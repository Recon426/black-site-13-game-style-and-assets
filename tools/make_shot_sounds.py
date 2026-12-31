"""Make the pistol's indoor and outdoor shots from CC0 recordings of a 9 mm pistol, and the ringing ears.

    python3 tools/make_shot_sounds.py <folder with X_31P.wav and X_39P.wav> [<indoor clip> <outdoor clip>]

The recordings are the Walther PPQ takes of The Free Firearm Sound Library (link in ASSET_LICENSES.md).
They were made close to the gun with almost no echo, so the echo of a room or of open ground is added here:
noise is run through the shot and given the loudness curve in shot_curves.json, band by band.
With two reference clips, the curves are measured again first. Only loudness is read from them, no sound.
Needs ffmpeg, numpy and scipy.
"""
import json, subprocess, sys
from pathlib import Path
import numpy as np
from scipy.io import wavfile
from scipy.signal import butter, fftconvolve, sosfiltfilt

ROOT = Path(__file__).resolve().parent.parent
OUT, CURVES = ROOT / "assets/audio/pistol", Path(__file__).with_name("shot_curves.json")
RATE, STEP = 48000, .02
BANDS = [(35, 90), (90, 180), (180, 350), (350, 700), (700, 1400), (1400, 2800), (2800, 5600), (5600, 11000), (11000, 19000)]
# Start of a shot in the reference clip, and how long it rings before the next one.
CLIPS = {"indoor": (.045, .74), "outdoor": (.230, 1.35)}
LENGTH = {"indoor": 1.6, "outdoor": 1.3}
# How hard the shot is squashed. More is louder: indoors the walls throw all of it back.
DRIVE = {"indoor": 3, "outdoor": 1.5}
# How loud the direct shot stands above its echo, in dB.
DIRECT = {"indoor": 2, "outdoor": 1}


def read(path):
    raw = subprocess.run(["ffmpeg", "-v", "error", "-i", path, "-vn", "-ac", "1", "-ar", str(RATE), "-f", "f32le", "-"],
                         capture_output=True, check=True).stdout
    return np.frombuffer(raw, np.float32).astype(float)


def band(x, lo, hi):
    return sosfiltfilt(butter(2, [lo, hi], "band", fs=RATE, output="sos"), x)


def loudness(x, seconds):
    n = int(STEP * RATE)
    return np.array([10 * np.log10((x[i * n:(i + 1) * n] ** 2).mean() + 1e-12) for i in range(int(seconds / STEP))])


def measure(path, start, ring):
    """Loudness of each band over time. The end follows a straight fall, so background noise is left out."""
    x, rows = read(path)[int(start * RATE):], []
    for lo, hi in BANDS:
        e = loudness(band(x, lo, hi), ring)
        t = np.arange(len(e)) * STEP
        use = (t > .12) & (t < .55) & (e > e.min() + 5)
        slope = min(-15., np.polyfit(t[use], e[use], 1)[0]) if use.sum() > 4 else -45.
        cut = int(.40 / STEP)
        level = e[cut - 3:cut + 1].mean()
        rows.append([round(float(v), 1) for v in [*e[:cut], *(level + slope * STEP * np.arange(1, int(1.8 / STEP) - cut + 1))]])
    return rows


def make(shot, curve, name, seed):
    rng, n = np.random.default_rng(seed), int(LENGTH[name] * RATE)
    noise = rng.standard_normal(n) * np.exp(-np.arange(n) / RATE * 5)
    wet = fftconvolve(shot[:int(.12 * RATE)], noise)[:n]
    wet = wet / abs(wet).max()
    times, echo = np.arange(n) / RATE, np.zeros(n)
    for (lo, hi), row in zip(BANDS, curve):
        b = band(wet, lo, hi)
        own = np.convolve(b ** 2, np.hanning(1921) / np.hanning(1921).sum(), "same") ** .5 + 1e-7
        echo += b / own * 10 ** (np.interp(times, (np.arange(len(row)) + .5) * STEP, row) / 20)
    echo[:240] *= np.linspace(0, 1, 240)
    direct = np.zeros(n)
    d = shot[:min(n, len(shot), int(.25 * RATE))]
    direct[:len(d)] = d * np.exp(-np.arange(len(d)) / RATE * 14)
    head = slice(0, int(.05 * RATE))
    direct *= 10 ** (DIRECT[name] / 20) * (echo[head] ** 2).mean() ** .5 / (direct[head] ** 2).mean() ** .5
    x = direct + echo
    x /= np.sort(abs(x))[-24]
    if name == "indoor":                      # the push of air felt in a closed corridor
        push = np.sin(2 * np.pi * (48 * times + 45 * (1 - np.exp(-times * 28)) / 28)) * np.exp(-times * 13)
        x += .45 * push * np.minimum(1, times / .002)
    x = np.tanh(DRIVE[name] * x)                      # the squash a microphone gives a gunshot
    x[-int(.25 * RATE):] *= np.linspace(1, 0, int(.25 * RATE)) ** 2
    return x / abs(x).max() * .97


if __name__ == "__main__":
    if len(sys.argv) > 3:
        CURVES.write_text(json.dumps({k: measure(p, *CLIPS[k]) for k, p in zip(CLIPS, sys.argv[2:4])}))
    curves, shots = json.loads(CURVES.read_text()), []
    for take in ("X_31P", "X_39P"):
        x = read(next(Path(sys.argv[1]).rglob(take + ".wav")))
        n = 480
        e, last = np.array([abs(x[i:i + n]).max() for i in range(0, len(x) - n, n)]), -99
        for i in range(1, len(e)):
            if e[i] > .35 * abs(x).max() and i - last > 60:
                k = max(0, i * n - n)
                k += int(np.argmax(abs(x[k:k + 3 * n]) > .08 * abs(x[k:k + 3 * n]).max()))
                shots.append(x[max(0, k - 48):k + int(.4 * RATE)])
                last = i
    print(len(shots), "shots found")
    t = np.arange(4 * RATE) / RATE            # every tone fits the loop a whole number of times
    ring = sum(a * np.sin(2 * np.pi * f * t) for f, a in ((5200, 1), (5200.5, .8), (6875, .35), (3920.25, .2)))
    wavfile.write(OUT.parent / "player/ear_ringing.wav", RATE, (ring / abs(ring).max() * .06 * 32767).astype(np.int16))
    for name in CLIPS:
        for i in range(3):
            x = make(shots[i % len(shots)], curves[name], name, i + 1)
            wavfile.write(OUT / f"shot_{name}_{i + 1}.wav", RATE, (x * 32767).astype(np.int16))
