"""20번 줄 "My name is Harry." -> "My name is Haru." 교체 (화면이 이미 렌더됐으므로 같은 자리·같은 길이 안에서).
사용: python fix_line20.py fix20/p1.mp3
- 새 테이크에서 whisper 단어 시각으로 "My name is Haru" 구간을 잘라
- 원래 20번 줄 자리(start ~ 다음 줄 시작 - 0.02) 안에 맞춤 (길면 atempo, 짧으면 뒤에 무음)
- 원래 20번 줄과 같은 크기(RMS)로 맞춰 en/narration.wav 에 덮어쓰고 en/timing.json 20번 줄 갱신
"""
import json
import os
import re
import subprocess
import sys
import tempfile

import numpy as np
import soundfile as sf
from faster_whisper import WhisperModel

E = os.path.dirname(os.path.abspath(__file__))
SR = 48000
N_LINE = 20
src = os.path.join(E, sys.argv[1])

T = json.load(open(os.path.join(E, "timing.json"), encoding="utf-8"))
idx = [i for i, e in enumerate(T) if e["n"] == N_LINE][0]
st = T[idx]["start"]
slot = T[idx + 1]["start"] - 0.02 - st

pcm = subprocess.run(["ffmpeg", "-v", "error", "-i", src, "-f", "f32le", "-ac", "1", "-ar", str(SR), "-"], capture_output=True, check=True).stdout
x = np.frombuffer(pcm, dtype=np.float32).copy()
x16 = x[::3]
m = WhisperModel("small", device="cpu", compute_type="int8")
segs, _ = m.transcribe(x16, language="en", word_timestamps=True, beam_size=5)
ws = [(w.start, w.end, re.sub(r"[^A-Za-z]", "", w.word).lower()) for s in segs for w in s.words]
print("heard:", " ".join(w[2] for w in ws))
k = next(i for i in range(len(ws) - 3) if [w[2] for w in ws[i:i + 4]] == ["my", "name", "is", "haru"])
a, b = ws[k][0], ws[k + 3][1]

# 앞뒤를 소리 크기로 다듬기 (-40 dB 기준)
hop = SR // 100
db = 20 * np.log10(np.sqrt(np.array([np.mean(x[i:i + hop] ** 2) + 1e-12 for i in range(0, len(x) - hop, hop)])))
i0, i1 = int(a * 100) - 15, int(b * 100) + 25
i0 = max(0, i0)
while i0 < int(a * 100) and db[i0] < -40:
    i0 += 1
while i1 > int(b * 100) and db[min(i1, len(db) - 1)] < -40:
    i1 -= 1
c0, c1 = max(0.0, i0 / 100 - 0.03), i1 / 100 + 0.04
clip = x[int(c0 * SR):int(c1 * SR)].copy()
words = [[w[0] - c0, w[1] - c0, n] for w, n in zip(ws[k:k + 4], ["My", "name", "is", "Haru"])]

d = len(clip) / SR
t = 1.0
if d > slot:
    t = d / slot
    if t > 1.2:
        raise SystemExit(f"too long: {d:.2f}s for slot {slot:.2f}s (x{t:.2f})")
    tmp = tempfile.mkdtemp()
    sf.write(os.path.join(tmp, "i.wav"), clip, SR, subtype="FLOAT")
    subprocess.run(["ffmpeg", "-y", "-v", "error", "-i", os.path.join(tmp, "i.wav"), "-af", f"atempo={t:.4f}", os.path.join(tmp, "o.wav")], check=True)
    clip = sf.read(os.path.join(tmp, "o.wav"), dtype="float32")[0]
    words = [[w0 / t, w1 / t, n] for w0, w1, n in words]
n1, n2 = int(0.008 * SR), int(0.015 * SR)
clip[:n1] *= np.linspace(0, 1, n1)
clip[-n2:] *= np.linspace(1, 0, n2)

nar, sr = sf.read(os.path.join(E, "narration.wav"), dtype="float32")
assert sr == SR and nar.ndim == 1, (sr, nar.shape)
s0, s1 = int(round(st * SR)), int(round((st + slot) * SR))
old = nar[s0:s1]
rms = lambda v: float(np.sqrt(np.mean(v[np.abs(v) > 1e-4] ** 2))) if np.any(np.abs(v) > 1e-4) else 1e-6
g = rms(old) / rms(clip)
clip = clip * g
nar[s0:s1] = 0.0
clip = clip[: s1 - s0]
nar[s0:s0 + len(clip)] = clip
sf.write(os.path.join(E, "narration.wav"), nar, SR, subtype="PCM_16")

T[idx]["text"] = "My name is Haru."
T[idx]["dur"] = round(min(len(clip) / SR, slot), 3)
T[idx]["words"] = [[round(st + w0, 3), round(st + w1, 3), n] for w0, w1, n in words]
json.dump(T, open(os.path.join(E, "timing.json"), "w", encoding="utf-8"), ensure_ascii=False, indent=1)
print(f"clip {d:.2f}s -> slot {slot:.2f}s, tempo x{t:.3f}, gain {20 * np.log10(g):+.1f} dB, words {T[idx]['words']}")
