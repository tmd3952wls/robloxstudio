"""침대밑괴물 컷 표: (컷, 시작 대사, 조명). 프레임 범위는 timing.json 대사 시작 시각에서 계산."""
import json
import os

D = os.path.dirname(os.path.abspath(__file__))
TIMING = json.load(open(os.path.join(D, "..", "audio", "en", "timing.json"), encoding="utf-8"))
TOTAL = TIMING[-1]["start"] + TIMING[-1]["dur"] + 1.0
NFRAMES = int(round(TOTAL * 30))

RAW = [
    ("c01", 1, "night"), ("c02", 2, "night"), ("c03", 3, "night"), ("c04", 4, "night"), ("c05", 5, "night"),
    ("c06", 6, "night"), ("c07", 7, "night"), ("c08", 9, "night"), ("c09", 11, "night"), ("c10", 12, "night"),
    ("c11", 13, "night"), ("c12", 14, "night"), ("c13", 15, "night"), ("c14", 16, "night"), ("c15", 17, "night"),
    ("c16", 18, "night"), ("c17", 19, "night"), ("c18", 21, "night"), ("c19", 23, "night"), ("c20", 27, "night"),
    ("c21", 29, "night"), ("c22", 31, "night"), ("c23", 33, "night"), ("c24", 35, "night"), ("c25", 36, "night"),
    ("c26", 37, "night"), ("c27", 38, "night"), ("c28", 40, "night"), ("c29", 41, "night"), ("c30", 43, "night"),
    ("c31", 44, "night"), ("c32", 46, "night"), ("c33", 50, "night"), ("c34", 52, "night"), ("c35", 54, "dawn"),
    ("c36", 57, "morning"), ("c37", 59, "night"), ("c38", 62, "night"),
]


def line_t(n):
    return TIMING[n - 1]["start"]


def word_t(n, w):
    for a in TIMING[n - 1]["words"]:
        if a[2].lower().startswith(w.lower()):
            return a[0]
    raise KeyError((n, w))


def frame_of(n):
    return int(round(line_t(n) * 30)) + 1 if n > 1 else 1


def all_shots():
    out = []
    for i, r in enumerate(RAW):
        nm, ln, li = r
        f0 = frame_of(ln)
        f1 = (frame_of(RAW[i + 1][1]) - 1) if i + 1 < len(RAW) else NFRAMES
        out.append(dict(name=nm, line=ln, light=li, f0=f0, f1=f1))
    return out


def get(name):
    return [s for s in all_shots() if s["name"] == name][0]
