"""[새 프로젝트] 테이크 -> 대사 사이 0.02초만 둔 narration.wav + timing.json (원속도, 끝에 음악 여운 TAIL초)
사용: build_narr.py m2"""
import json, sys
import numpy as np, soundfile as sf
from clips_en import load, SR, D

TAKE = sys.argv[1]
GAP, TAIL = 0.02, 1.0
en = {int(l.split("\t")[0]): l.split("\t")[2].strip() for l in open(D / "script.tsv", encoding="utf-8")}
DROP = {16, 35, 50, 54, 76}   # 80줄 원본 번호 기준 (길이 2:30 맞추려고 뺀 줄)
C = [c for c in load(TAKE) if c["n"] not in DROP]
for i, c in enumerate(C, 1):
    c["n"] = i
parts, timing, T = [], [], 0.0
for i, c in enumerate(C):
    a = c["audio"]; dd = len(a) / SR
    timing.append({"n": c["n"], "text": en[c["n"]], "start": round(T, 3), "dur": round(dd, 3),
                   "words": [[round(T + w0, 3), round(T + w1, 3), w] for w0, w1, w in c["words"]]})
    seg = dd + (TAIL if i == len(C) - 1 else GAP)
    parts += [a, np.zeros(int(round((seg - dd) * SR)), np.float32)]
    T += seg
sf.write(D / "narration.wav", np.concatenate(parts), SR, subtype="PCM_16")
json.dump(timing, open(D / "timing.json", "w", encoding="utf-8"), ensure_ascii=False, indent=1)
print(TAKE, "길이", round(T, 2), "s", "| 가장 긴 줄", max((e["dur"], e["n"]) for e in timing))

