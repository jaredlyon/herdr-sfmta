"""Synthesizes mods/herdr-sfmta/bell.mp3: a cable car bell struck twice. Needs numpy and ffmpeg on PATH.

    python tools/bell.py
"""
import subprocess, tempfile, wave
from pathlib import Path
import numpy as np

SR = 44100
OUT = Path(__file__).resolve().parent.parent / "mods" / "herdr-sfmta" / "bell.mp3"
# inharmonic bell partials: (frequency ratio, amplitude, decay per second)
PARTIALS = [(0.5, .22, 3), (1, 1, 5), (1.19, .45, 6), (1.5, .3, 7), (2.0, .55, 8), (2.74, .35, 11), (3.76, .2, 14), (5.4, .12, 18)]


def strike(f0, seconds):
    t = np.arange(int(SR * seconds)) / SR
    tone = sum(a * np.exp(-d * t) * np.sin(2 * np.pi * f0 * r * t) for r, a, d in PARTIALS)
    clapper = np.exp(-500 * t) * np.random.default_rng(1).standard_normal(t.size) * .25
    return (tone + clapper) * np.minimum(1, t / .002)


def main():
    out = np.zeros(int(SR * 1.2))
    for start, gain in ((0, 1), (.35, .9)):
        s = strike(1175, .85) * gain
        i = int(start * SR)
        out[i:i + s.size] += s
    out[-int(SR * .05):] *= np.linspace(1, 0, int(SR * .05))
    pcm = (out / np.abs(out).max() * .8 * 32767).astype("<i2")
    with tempfile.TemporaryDirectory() as tmp:
        wav = Path(tmp) / "bell.wav"
        with wave.open(str(wav), "wb") as w:
            w.setnchannels(1); w.setsampwidth(2); w.setframerate(SR); w.writeframes(pcm.tobytes())
        subprocess.run(["ffmpeg", "-y", "-loglevel", "error", "-i", str(wav), "-codec:a", "libmp3lame", "-b:a", "128k", str(OUT)], check=True)
    print(f"wrote {OUT}")


if __name__ == "__main__":
    main()
