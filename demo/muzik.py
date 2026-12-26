"""Demo için telifsiz arka plan müziği üretir (yalnızca numpy)."""
import wave
from pathlib import Path

import numpy as np

SR, SURE, BPM = 44100, 62, 96
beat = 60 / BPM
out = np.zeros(int(SR * SURE))
f = lambda n: 440 * 2 ** ((n - 69) / 12)


def add(t, note, dur, vol, kind):
    n = int(dur * SR)
    i = int(t * SR)
    x = np.arange(n) / SR
    if kind == "pad":
        w = sum(np.sin(2 * np.pi * f(note) * d * x) for d in (0.998, 1, 1.002)) / 3
        env = np.minimum(1, x / 0.8) * np.minimum(1, (dur - x) / 0.8)
    elif kind == "bas":
        w = np.sin(2 * np.pi * f(note) * x) + 0.3 * np.sin(4 * np.pi * f(note) * x)
        env = np.minimum(1, x / 0.01) * np.exp(-x * 2.2)
    else:
        w = np.sin(2 * np.pi * f(note) * x) + 0.35 * np.sin(4 * np.pi * f(note) * x) * np.exp(-x * 6)
        env = np.minimum(1, x / 0.004) * np.exp(-x * 5)
    s = (w * env * vol)[: max(0, len(out) - i)]
    out[i:i + len(s)] += s


akorlar = [(57, 60, 64, 67), (53, 57, 60, 64), (48, 55, 60, 64), (55, 59, 62, 67)]
bar = 4 * beat
for b in range(int(SURE / bar) + 1):
    a = akorlar[b % 4]
    for n in a:
        add(b * bar, n, bar + 0.6, 0.05, "pad")
    for k in (0, 2.5):
        add(b * bar + k * beat, a[0] - 12, 1.2, 0.16, "bas")
    if b >= 1:
        for k in range(8):
            add(b * bar + k * beat / 2, a[[0, 2, 1, 3, 2, 1, 3, 2][k]] + 12, 0.8, 0.07, "pluck")
t = np.arange(len(out)) / SR
out *= np.minimum(1, t / 1.5) * np.clip((SURE - t) / 3, 0, 1)
out = np.tanh(out * 1.4)
out = out / np.abs(out).max() * 0.6
with wave.open(str(Path(__file__).parent / "assets" / "muzik.wav"), "wb") as w:
    w.setnchannels(1); w.setsampwidth(2); w.setframerate(SR)
    w.writeframes((out * 32767).astype("<i2").tobytes())
