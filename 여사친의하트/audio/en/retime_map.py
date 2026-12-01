"""한국어판 시각 <-> 영어판(호흡 없음) 시각 변환. 컷 경계마다 맞추고, 컷 안에서는 같은 속도.
retime.json(build_tight.py: 대사 줄 경계 대응) + shotlist(한국어 timing 기준 컷 프레임) 사용.
"""
import json
import os
import sys

import numpy as np

E = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.join(E, "..", "..", "blender"))
import shotlist as SL  # noqa: E402  (../timing.json = 한국어 기준, 건드리지 않음)

RT = json.load(open(os.path.join(E, "retime.json"), encoding="utf-8"))
_line_ko, _line_en = np.array(RT["ko"]), np.array(RT["en"])
SHOTS = SL.shots()
LAST = SHOTS[-1][2]
KO = np.array([(f0 - 1) / 30 for _, f0, _, _ in SHOTS] + [LAST / 30])
EN = np.interp(KO, _line_ko, _line_en)
EN[-1] = RT["total_en"]
TOTAL_EN = RT["total_en"]


def k2e(t):
    return float(np.interp(t, KO, EN))


def e2k(t):
    return float(np.interp(t, EN, KO))


if __name__ == "__main__":
    sp = np.diff(KO) / np.diff(EN)
    print("컷", len(SHOTS), "영어 길이", round(TOTAL_EN, 2), "화면 속도", round(sp.min(), 2), "~", round(sp.max(), 2))
    print("0.75 미만/1.5 초과", [(SHOTS[i][0], round(s, 2)) for i, s in enumerate(sp) if s < 0.75 or s > 1.5])
