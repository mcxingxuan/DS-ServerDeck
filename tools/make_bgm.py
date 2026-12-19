"""生成宣传片配乐：60 BPM 极简氛围铺底（原创合成，无采样无版权风险）。

    python3 tools/make_bgm.py            # 输出 ../公测宣传/bgm.wav
"""
from __future__ import annotations

import struct
import wave
from pathlib import Path

import numpy as np

OUT = Path(__file__).resolve().parent.parent.parent / "公测宣传"
SR = 44100
DUR = 42.0
CHORD_LEN = 10.8
XFADE = 3.0

# Am9 → Fmaj7 → Cmaj7 → G6，低频铺底靠 A2/F2/C3/G2
CHORDS = [
    [110.00, 164.81, 261.63, 329.63, 493.88],
    [87.31, 174.61, 220.00, 261.63, 329.63],
    [130.81, 196.00, 246.94, 329.63, 392.00],
    [98.00, 146.83, 246.94, 293.66, 392.00],
]


def envelope(n: int, attack: float, release: float) -> np.ndarray:
    a, r = int(attack * SR), int(release * SR)
    env = np.ones(n)
    a = min(a, n // 2)
    r = min(r, n // 2)
    if a:
        env[:a] = np.linspace(0, 1, a) ** 1.6
    if r:
        env[-r:] = np.linspace(1, 0, r) ** 1.8
    return env


def pad_chord(freqs: list[float], n: int) -> np.ndarray:
    t = np.arange(n) / SR
    out = np.zeros(n)
    for i, f in enumerate(freqs):
        amp = 0.20 if i == 0 else 0.11 / (1 + 0.25 * i)
        for det, w in ((1.0, 1.0), (1.0021, 0.55), (0.9981, 0.45)):
            out += amp * w * np.sin(2 * np.pi * f * det * t + i)
        # 低八度弱层，增加厚度
        if i < 2:
            out += amp * 0.35 * np.sin(2 * np.pi * f * 0.5 * t)
    # 极慢的呼吸感
    lfo = 0.86 + 0.14 * np.sin(2 * np.pi * 0.055 * t + 0.6)
    return out * lfo * envelope(n, 3.2, 3.4)


def bell(f: float, dur: float = 3.4) -> np.ndarray:
    n = int(dur * SR)
    t = np.arange(n) / SR
    sig = (np.sin(2 * np.pi * f * t) * np.exp(-t * 1.5)
           + 0.35 * np.sin(2 * np.pi * f * 2.01 * t) * np.exp(-t * 2.6))
    return sig * 0.055


def moving_average(x: np.ndarray, win: int) -> np.ndarray:
    if win <= 1:
        return x
    k = np.ones(win) / win
    return np.convolve(x, k, mode="same")


def build() -> np.ndarray:
    total = int(DUR * SR)
    track = np.zeros(total + SR)

    seg = int(CHORD_LEN * SR)
    for ci, chord in enumerate(CHORDS):
        start = int(ci * (CHORD_LEN - XFADE) * SR)
        piece = pad_chord(chord, seg)
        piece *= np.hanning(seg) ** 0.25  # 段内轻微收拢，接缝更软
        end = min(start + seg, len(track))
        track[start:end] += piece[: end - start]

    # 稀疏钟琴点缀
    for i, at in enumerate(np.arange(6.0, DUR - 4.0, 5.4)):
        ch = CHORDS[min(i, len(CHORDS) - 1)]
        note = bell(ch[-1] * (2 if i % 2 else 1))
        pos = int(at * SR)
        track[pos: pos + len(note)] += note

    track = moving_average(track, 9)          # 收一点高频，柔化
    dry = track.copy()
    for delay, gain in ((0.131, 0.30), (0.237, 0.22), (0.373, 0.16), (0.531, 0.10)):
        d = int(delay * SR)
        track[d:] += dry[:-d] * gain

    track = track[:total]
    track /= max(1e-6, np.max(np.abs(track)))
    track *= 0.72

    fade_in, fade_out = int(3.5 * SR), int(4.5 * SR)
    track[:fade_in] *= np.linspace(0, 1, fade_in) ** 1.5
    track[-fade_out:] *= np.linspace(1, 0, fade_out) ** 1.4

    left = track
    right = np.roll(track, int(0.009 * SR)) * 0.985
    return np.stack([left, right], axis=1)


def main() -> None:
    OUT.mkdir(parents=True, exist_ok=True)
    stereo = build()
    data = np.clip(stereo * 32767, -32768, 32767).astype("<i2")
    path = OUT / "bgm.wav"
    with wave.open(str(path), "wb") as w:
        w.setnchannels(2)
        w.setsampwidth(2)
        w.setframerate(SR)
        w.writeframes(data.tobytes())
    print("bgm", path, round(path.stat().st_size / 1048576, 1), "MB", DUR, "s")


if __name__ == "__main__":
    main()