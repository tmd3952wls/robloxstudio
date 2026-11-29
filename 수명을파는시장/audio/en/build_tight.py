"""[영어판, 호흡 없음] 영어 테이크 -> 대사 사이 0.02초만 둔 narration.wav + timing.json + retime.json
화면은 영어에 맞춰 컷(=대사 한 줄)마다 속도를 바꿔 맞춘다 (encode_en.py 가 retime.json 으로 프레임을 고름).
- 영어가 한국어 자리보다 많이 길어 화면이 0.8배보다 느려지는 줄만 음성을 최대 1.15배 빠르게
- 마지막 컷은 음악 여운: 화면 속도가 1.2배를 넘지 않게 꼬리를 둠
사용: build_tight.py [t2]
"""
import json, os, subprocess, sys, tempfile
import numpy as np, soundfile as sf
from clips_en import load, SR, D

TAKE = sys.argv[1] if len(sys.argv) > 1 else "t2"
GAP, MIN_SPEED, MAXT, END_SPEED = 0.02, 0.8, 1.0, 1.2   # 수명: 영어 타이밍으로 직접 렌더 -> 음성 원속도
K = json.load(open(D.parent / "timing.json", encoding="utf-8"))
KTOT = K[-1]["start"] + K[-1]["dur"]
VEND = KTOT + 0.25                                   # 한국어판 화면 끝 (make_mix TOTAL 과 같음)
ks = [e["start"] for e in K] + [VEND]
en = {int(l.split("\t")[0]): l.split("\t")[2].strip() for l in open(D / "script.tsv", encoding="utf-8")}
C = load(TAKE)
assert [c["n"] for c in C] == [e["n"] for e in K]
tmp = tempfile.mkdtemp()


def tempo(a, t):
    if t <= 1.001:
        return a
    i, o = os.path.join(tmp, "i.wav"), os.path.join(tmp, "o.wav")
    sf.write(i, a, SR, subtype="FLOAT")
    subprocess.run(["ffmpeg", "-y", "-v", "error", "-i", i, "-af", f"atempo={t:.4f}", o], check=True)
    return sf.read(o, dtype="float32")[0]


parts, timing, es, T, rep = [], [], [], 0.0, []
for i, c in enumerate(C):
    k = ks[i + 1] - ks[i]
    d = len(c["audio"]) / SR
    t = 1.0
    if k / (d + GAP) < MIN_SPEED:
        t = min(MAXT, max(1.0, d / (k / MIN_SPEED - GAP)))
    a = tempo(c["audio"], t)
    dd = len(a) / SR
    es.append(T)
    words = [[round(T + w0 / t, 3), round(T + w1 / t, 3), w] for w0, w1, w in c["words"]]
    timing.append({"n": c["n"], "text": en[c["n"]], "start": round(T, 3), "dur": round(dd, 3), "tempo": round(t, 3), "words": words})
    parts.append(a)
    seg = dd + GAP
    if i == len(C) - 1:
        seg = max(seg, k / END_SPEED)                 # 마지막: 음악 여운
    parts.append(np.zeros(int(round((seg - dd) * SR)), np.float32))
    T += seg
    rep.append((c["n"], round(k / seg, 2), round(t, 2)))
es.append(T)
voice = np.concatenate(parts)
sf.write(D / "narration.wav", voice, SR, subtype="PCM_16")
json.dump(timing, open(D / "timing.json", "w", encoding="utf-8"), ensure_ascii=False, indent=1)
json.dump({"ko": [round(x, 4) for x in ks], "en": [round(x, 4) for x in es], "total_en": round(T, 4)},
          open(D / "retime.json", "w", encoding="utf-8"), indent=1)
sp = [r[1] for r in rep]
print("영어 길이", round(T, 2), "s (한국어", round(VEND, 2), ") | 화면 속도", min(sp), "~", max(sp))
print("음성 빠르게 한 줄", [(n, t) for n, _, t in rep if t > 1.0])
print("화면 0.75배 미만/1.5배 초과", [(n, s) for n, s, _ in rep if s < 0.75 or s > 1.5])
