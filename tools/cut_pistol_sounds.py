"""Cut the pistol handling sounds out of the owner's phone recordings.

    python3 tools/cut_pistol_sounds.py <folder with the .mov files>

The recordings are not in the repository. Needs ffmpeg, numpy and scipy.
"""
import subprocess, sys
from pathlib import Path
import numpy as np
from scipy.io import wavfile
from scipy.signal import butter, sosfiltfilt

OUT = Path(__file__).resolve().parent.parent / "assets/audio/pistol"
RATE = 48000
# file name: (recording, start, end, peak level). Times are seconds in the recording.
CUTS = {
    "load_round": ("IMG_4442", 1.700, 2.500, .60),
    "reload_mag_in": ("IMG_4448", 1.880, 2.300, .90),
    "reload_mag_out": ("IMG_4448", 4.755, 5.050, .55),
    "reload_slide": ("IMG_4445", 1.580, 2.000, .95),
    "dry_fire": ("IMG_4447", 1.605, 1.900, .70),
}

for name, (video, start, end, peak) in CUTS.items():
    path = next(Path(sys.argv[1]).glob(f"*{video}.mov"))
    raw = subprocess.run(["ffmpeg", "-v", "error", "-i", path, "-map", "0:a:0", "-ac", "1", "-ar", str(RATE),
                          "-f", "f32le", "-"], capture_output=True, check=True).stdout
    # Remove room rumble below the sounds.
    x = sosfiltfilt(butter(2, 90, "high", fs=RATE, output="sos"), np.frombuffer(raw, np.float32).astype(float))
    x = x[int(start * RATE):int(end * RATE)].copy()
    fade_in, fade_out = int(.003 * RATE), int(.08 * RATE)
    x[:fade_in] *= np.linspace(0, 1, fade_in)
    x[-fade_out:] *= np.linspace(1, 0, fade_out) ** 2
    gain = peak / abs(x).max()
    x *= gain
    wavfile.write(OUT / f"{name}.wav", RATE, (x * 32767).astype(np.int16))
    env = np.array([abs(x[i:i + 96]).max() for i in range(0, len(x) - 96, 96)])
    hits = [i for i in range(1, len(env) - 1) if env[i] > .3 * peak and env[i] >= env[i - 1] and env[i] > env[i + 1]]
    rms = max(np.sqrt((x[i:i + 2400] ** 2).mean()) for i in range(0, len(x) - 2400, 480))
    print(f"{name}: {len(x) / RATE:.2f}s gain {20 * np.log10(gain):+.1f}dB rms50 {rms:.3f} hits", [(round(i * .002, 3), round(env[i], 2)) for i in hits])
