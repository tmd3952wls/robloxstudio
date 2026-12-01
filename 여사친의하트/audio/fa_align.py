"""자막 싱크 정밀 맞춤: 실제 믹스에 들어간 음성(_voice.wav)에 대본 어절을 강제 정렬(MMS_FA, CTC)
-> words_fa.json [{n, words:[[t0,t1,w]]}]  (timing.json 은 컷 길이 기준이라 건드리지 않음)
실행: torch/torchaudio/uroman 이 있는 파이썬으로  python fa_align.py
"""
import json
import os
import re

import numpy as np
import soundfile as sf
import torch
import torchaudio
from uroman import Uroman

D = os.path.dirname(os.path.abspath(__file__))
lines = json.load(open(os.path.join(D, "timing.json"), encoding="utf-8"))
x, sr = sf.read(os.path.join(D, "_voice.wav"), dtype="float32", always_2d=True)
x = torch.from_numpy(x.mean(axis=1)).unsqueeze(0)
x = torchaudio.functional.resample(x, sr, 16000)

bundle = torchaudio.pipelines.MMS_FA
model = bundle.get_model(with_star=False)
DIC = bundle.get_dict(star=None)
ur = Uroman()

items = []                     # (line n, 어절 원문, 로마자)
for e in lines:
    for w in e["words"]:
        if not w[2]:
            continue
        r = ur.romanize_string(re.sub(r"[^가-힣A-Za-z0-9 ]", "", w[2])).lower()
        r = "".join(c for c in r if c in DIC and c != "-")
        items.append((e["n"], w[2], r or "a"))

with torch.inference_mode():
    em, _ = model(x)
    em = torch.log_softmax(em, dim=-1)
tokens = [DIC[c] for _, _, r in items for c in r]
ali, scores = torchaudio.functional.forced_align(em, torch.tensor([tokens], dtype=torch.int32), blank=0)
ali, scores = ali[0], scores[0].exp()
spans = torchaudio.functional.merge_tokens(ali, scores)
ratio = x.shape[1] / em.shape[1] / 16000            # 프레임 -> 초
out, k = {}, 0
for n, w, r in items:
    sp = spans[k:k + len(r)]
    k += len(r)
    t0, t1 = sp[0].start * ratio, sp[-1].end * ratio
    sc = float(np.mean([s.score for s in sp]))
    out.setdefault(n, []).append([round(t0, 3), round(t1, 3), w, round(sc, 2)])
res = [{"n": n, "words": ws} for n, ws in sorted(out.items())]
json.dump(res, open(os.path.join(D, "words_fa.json"), "w", encoding="utf-8"), ensure_ascii=False, indent=0)
# 기존 시각과 비교
old = {(e["n"], i): w for e in lines for i, w in enumerate([w for w in e["words"] if w[2]])}
d = []
for e in res:
    for i, w in enumerate(e["words"]):
        o = old.get((e["n"], i))
        if o:
            d.append(w[0] - o[0])
d = np.array(d)
print("words", len(d), "start diff (new-old) median %.3f  mean|d| %.3f  p90|d| %.3f  max|d| %.3f" %
      (np.median(d), np.mean(np.abs(d)), np.percentile(np.abs(d), 90), np.max(np.abs(d))))
print("low score words:", [(e["n"], w[2], w[3]) for e in res for w in e["words"] if w[3] < 0.3][:20])
