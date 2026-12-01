"""영어 테이크(t2) -> 한국어 컷 자리(../timing.json)에 문장별로 맞춰 넣은 narration.wav + timing.json(영어 단어 시각)
- 문장 길이가 자리보다 길면 atempo 1.0~1.18 로 줄임
- 시작 = 한국어 문장 시작 (자리가 모자라면 최대 0.2초 먼저), 앞 문장과 0.04초 이상 띄움
"""
import json, subprocess, sys, tempfile, os
import numpy as np, soundfile as sf
from clips_en import load, SR, D
TAKE = sys.argv[1] if len(sys.argv) > 1 else "t2"
MAXT, EARLY, GAP = 1.18, 0.2, 0.04
K = json.load(open(D.parent / "timing.json", encoding="utf-8"))
TOT = K[-1]["start"] + K[-1]["dur"]
ks = [e["start"] for e in K] + [TOT]
en = {int(l.split("\t")[0]): l.split("\t")[2].strip() for l in open(D / "script.tsv", encoding="utf-8")}
C = load(TAKE)
tmp = tempfile.mkdtemp()

def tempo(a, t):
    if t <= 1.001:
        return a
    i, o = os.path.join(tmp, "i.wav"), os.path.join(tmp, "o.wav")
    sf.write(i, a, SR, subtype="FLOAT")
    subprocess.run(["ffmpeg", "-y", "-v", "error", "-i", i, "-af", f"atempo={t:.4f}", o], check=True)
    return sf.read(o, dtype="float32")[0]

out = np.zeros(int((TOT + 0.3) * SR), np.float32)
timing, pe, rep = [], 0.0, []
for i, c in enumerate(C):
    d = len(c["audio"]) / SR
    slot = ks[i + 1] - ks[i]
    t = min(MAXT, max(1.0, d / max(0.05, slot - GAP)))
    a = tempo(c["audio"], t)
    dd = len(a) / SR
    p = max(ks[i] - (EARLY if dd > slot - GAP else 0.0), pe + GAP, 0.0)
    s = int(round(p * SR))
    out[s:s + len(a)] += a
    pe = p + dd
    words = [[round(p + w0 / t, 3), round(p + w1 / t, 3), w] for w0, w1, w in c["words"]]
    timing.append({"n": c["n"], "text": en[c["n"]], "start": round(p, 3), "dur": round(dd, 3), "tempo": round(t, 3), "words": words})
    rep.append((c["n"], round(p - ks[i], 2), round(t, 2)))
assert pe <= TOT + 0.25, pe
sf.write(D / "narration.wav", out[:int(round((TOT) * SR))], SR, subtype="PCM_16")
json.dump(timing, open(D / "timing.json", "w", encoding="utf-8"), ensure_ascii=False, indent=1)
dr = [x[1] for x in rep]
print("끝", round(pe, 2), "/", round(TOT, 2), "| 밀림 최대", max(dr), "| 앞당김 최대", min(dr))
print("0.25초 넘게 밀린 줄", [x for x in rep if x[1] > 0.25])
print("속도 1.1배 넘는 줄", [(n, t) for n, _, t in rep if t > 1.1])
