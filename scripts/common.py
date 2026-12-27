"""Small helpers shared by the scripts."""
import subprocess
import numpy as np


def pop_times(beat, beats, count):
    """When each tile of a logo wall lands, in beats.

    Starts on the beat with single pops and speeds up, so the eye reads the
    first few and then feels the pile-up. The renderer and the music both call
    this, which is what keeps picture and sound together.
    """
    k = np.arange(count) / max(1, count)
    return beat + beats * (1 - (1 - k) ** 1.7) if count > 1 else np.array([beat], float)


def read_audio(path, sr=48000, mono=True):
    raw = subprocess.run(
        ["ffmpeg", "-v", "error", "-i", str(path), "-map", "0:a:0", "-f", "f32le",
         "-ac", "1" if mono else "2", "-ar", str(sr), "-"],
        capture_output=True, check=True).stdout
    a = np.frombuffer(raw, np.float32).astype(np.float64)
    return a if mono else a.reshape(-1, 2)


def has_audio(path):
    out = subprocess.run(["ffprobe", "-v", "error", "-select_streams", "a", "-show_entries",
                          "stream=index", "-of", "csv=p=0", str(path)], capture_output=True, text=True)
    return bool(out.stdout.strip())
