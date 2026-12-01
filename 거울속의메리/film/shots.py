"""컷 표: 컷 이름, 시작 대사, 세트, 조명. 프레임 범위는 timing.json(대사 시작 시각)에서 계산."""
import json
import os

D = os.path.dirname(os.path.abspath(__file__))
TIMING = json.load(open(os.path.join(D, "..", "audio", "en", "timing.json"), encoding="utf-8"))
TOTAL = TIMING[-1]["start"] + TIMING[-1]["dur"] + 1.0          # build_narr TAIL 1.0 과 같음
NFRAMES = int(round(TOTAL * 30))

# (컷, 시작 대사, 세트, 조명, 기타)
RAW = [
    ("s01", 1, "bath1", "bath"), ("s02", 2, "tent", "tent"), ("s03", 3, "bath1", "bath"), ("s04", 5, "bath1", "bath"),
    ("s05", 6, "living", "none"), ("s06", 8, "living", "none"), ("s07", 9, "living", "none"), ("s08", 10, "living", "none"),
    ("s09", 11, "living", "none"), ("s10", 12, "hall", "none"), ("s11", 14, "hall", "none"),
    ("s12", 15, "bath", "bath"), ("s13", 16, "bath", "bath"), ("s14", 18, "bath", "bath"), ("s15", 20, "bath", "bath"),
    ("s16", 22, "bath", "bath"), ("s17", 23, "bath", "bath"), ("s18", 25, "hall", "dark"),
    ("s19", 26, "bath", "bath"), ("s20", 29, "bath", "bath"), ("s21", 31, "bath", "bath"), ("s22", 33, "bath", "bath"),
    ("s23", 35, "bath", "bath"), ("s24", 36, "bath1", "bath"),
    ("s25", 38, "old", "none"), ("s26", 39, "old", "none"), ("s27", 40, "old", "none"), ("s28", 42, "old", "none"),
    ("s29", 44, "old", "none", {"dusty": True}), ("s30", 46, "old", "none", {"dusty": True}),
    ("s31", 48, "bath", "bath"), ("s32", 50, "bath", "bath"), ("s33", 51, "bath", "bath"), ("s34", 53, "bath", "bath"),
    ("s35", 55, "bath", "bath"), ("s36", 58, "bath", "bath"), ("s37", 60, "hall", "dark"), ("s38", 62, "bath", "bath"),
    ("s39", 63, "bath", "bath"), ("s40", 66, "bath", "bath"), ("s41", 68, "bath", "bath"),
    ("s42", 69, "bath1", "none"), ("s43", 71, "class", "none"), ("s44", 72, "class", "none"), ("s45", 74, "class", "none"),
]
FLASHBACK = ("s25", "s30")          # 세피아 구간 (컷 범위)


def line_t(n):
    return TIMING[n - 1]["start"]


def frame_of(n):
    return int(round(line_t(n) * 30)) + 1 if n > 1 else 1


def all_shots():
    out = []
    for i, r in enumerate(RAW):
        nm, ln, st, li = r[:4]
        ex = r[4] if len(r) > 4 else {}
        f0 = frame_of(ln)
        f1 = (frame_of(RAW[i + 1][1]) - 1) if i + 1 < len(RAW) else NFRAMES
        out.append(dict(name=nm, line=ln, set=st, light=li, f0=f0, f1=f1, **ex))
    return out


def get(name):
    return [s for s in all_shots() if s["name"] == name][0]


def flashback_range():
    s = {x["name"]: x for x in all_shots()}
    return (s[FLASHBACK[0]]["f0"] - 1) / 30.0, s[FLASHBACK[1]]["f1"] / 30.0
