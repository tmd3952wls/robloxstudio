"""[영어판, 새로 렌더] 영어 테이크 -> 호흡 없는 narration.wav + timing.json (한국어판과 같은 형식: n, text, start, dur, words)
대사 사이 0.02초, 문장 안 쉼은 clips_en 이 0.10초로 줄임. 원래 속도 그대로 (화면이 이 timing 으로 렌더됨).
사용: build_free.py [t2]
"""
import json
import sys

import numpy as np
import soundfile as sf

from clips_en import load, SR, D

TAKE = sys.argv[1] if len(sys.argv) > 1 else "t2"
GAP = 0.02
en = {int(l.split("\t")[0]): l.split("\t")[2].strip() for l in open(D / "script.tsv", encoding="utf-8")}
C = load(TAKE)
parts, timing, T = [], [], 0.0
for c in C:
    a = c["audio"]
    dd = len(a) / SR
    words = [[round(T + w0, 3), round(T + w1, 3), w] for w0, w1, w in c["words"]]
    timing.append({"n": c["n"], "text": en[c["n"]], "start": round(T, 3), "dur": round(dd, 3), "words": words})
    parts += [a, np.zeros(int(round(GAP * SR)), np.float32)]
    T += dd + GAP
sf.write(D / "narration.wav", np.concatenate(parts), SR, subtype="PCM_16")
json.dump(timing, open(D / "timing.json", "w", encoding="utf-8"), ensure_ascii=False, indent=1)
print("영어 길이", round(T, 2), "s, 줄", len(timing))
