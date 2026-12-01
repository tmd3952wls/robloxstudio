"""[영어판] 한 덩어리씩 나오는 자막 (ASS, Jua 스타일). timing.json 단어 시각에 맞춤.
덩어리: 어절 하나, 단 2글자 이하 어절(관형사·수사 등)은 다음 어절과 붙이고, 1글자 의존명사(수·척)는 앞에 붙임.
출력: subs.ass
"""
import json
import os

D = os.path.dirname(os.path.abspath(__file__))
lines = json.load(open(os.path.join(D, "timing.json"), encoding="utf-8"))   # 영어 timing (build_en.py)
LEAD = 0.033
CLEAN = lambda x: x.strip("\"'").rstrip(".?!,…~:\"'")
for e in lines:
    e["words"] = [[max(0.0, w[0] - LEAD), w[1], CLEAN(w[2])] for w in e["words"]]
from PIL import ImageFont
_FONT = os.path.join(D, "..", "fonts", "Jua-Regular.ttf")
def text_w(txt, fs):
    return ImageFont.truetype(_FONT, fs).getlength(txt)


def ts(t):
    t = max(0.0, t)
    h, m = int(t // 3600), int(t % 3600 // 60)
    return f"{h}:{m:02d}:{t % 60:05.2f}"


head = """[Script Info]
ScriptType: v4.00+
PlayResX: 1080
PlayResY: 1920
WrapStyle: 2
ScaledBorderAndShadow: yes

[V4+ Styles]
Format: Name, Fontname, Fontsize, PrimaryColour, SecondaryColour, OutlineColour, BackColour, Bold, Italic, Underline, StrikeOut, ScaleX, ScaleY, Spacing, Angle, BorderStyle, Outline, Shadow, Alignment, MarginL, MarginR, MarginV, Encoding
Style: Word,Jua,120,&H00FFFFFF,&H00FFFFFF,&H00000000,&H00000000,0,0,0,0,100,100,0,0,1,3.5,0,5,80,80,0,1
Style: Shadow,Jua,120,&H1A000000,&H1A000000,&H1A000000,&H00000000,0,0,0,0,100,100,0,0,1,3.5,0,5,80,80,0,1

[Events]
Format: Layer, Start, End, Style, Name, MarginL, MarginR, MarginV, Effect, Text
"""
# 강조: 노랑(신비·발견·희망) / 빨강(충격·슬픔·멈춤)
HL = {
    (3, "superpower"): "y", (6, "red heart"): "r", (8, "Yuna"): "y", (10, "Minji"): "y", (12, "Hearts"): "r",
    (13, "rules"): "y", (16, "higher"): "y", (17, "cracks"): "r", (18, "shatters"): "r", (20, "only I"): "y", (24, "popular"): "y",
    (27, "Sia"): "y", (29, "best"): "y", (33, "nothing"): "r", (35, "red"): "r", (43, "not you"): "r", (44, "hurt"): "r",
    (50, "around you"): "r", (52, "froze"): "r", (55, "cracked"): "r", (58, "broke"): "r", (62, "not one heart"): "r", (63, "poured"): "y",
    (68, "umbrella"): "y", (72, "soaked"): "y", (74, "sorry"): "y", (78, "pink"): "r", (82, "giant"): "y", (82, "red heart"): "r",
    (87, "heart"): "r", (89, "my hand"): "y", (93, "a heart"): "r", (94, "huge"): "y",
}
COL = {"y": r"\c&H0000E1FF&", "r": r"\c&H002E2EFF&"}
BIG = 138


MOD = {"이", "그", "일", "한", "세", "네", "백", "오", "딱", "큰", "긴", "왜", "둘", "불의", "물의", "불", "물", "붉은", "아무", "그날", "매일"}


def chunks(ws):
    out = []
    i = 0
    while i < len(ws):
        cur = [ws[i]]
        i += 1
        while i < len(ws):
            txt = "".join(w[2] for w in cur)
            nxt = ws[i][2]
            if txt in MOD and len(txt + nxt) <= 8:
                cur.append(ws[i]); i += 1
            elif len(nxt) == 1 and nxt in ("수", "척", "건", "줄", "것"):
                cur.append(ws[i]); i += 1
            else:
                break
        out.append(cur)
    return out


words, used = [], set()
# 자막 덩어리: phrases.txt (줄마다 대사 한 줄, '/' 로 의미 단위 구분 — 한국어 읽기 단위) 가 있으면 그대로 씀
_ph = os.path.join(D, "phrases.txt")
PH = [l.strip() for l in open(_ph, encoding="utf-8")] if os.path.exists(_ph) else None


def phrase_parts(n, ws):
    if not PH:
        return chunks(ws)
    groups = [g.split() for g in PH[n - 1].split("/")]
    assert sum(len(g) for g in groups) == len(ws), (n, [w[2] for w in ws], groups)
    out, i = [], 0
    for g in groups:
        out.append(ws[i:i + len(g)])
        i += len(g)
    return out


for e in lines:
    ws = [w for w in e["words"] if w[2]]
    for part in phrase_parts(e["n"], ws):
        c = " ".join(w[2] for w in part)
        hl = None
        for (n_, kw), col in HL.items():           # 강조 단어가 들어 있는 덩어리를 강조
            if n_ == e["n"] and kw in c:
                hl = col
                used.add((n_, kw))
                break
        words.append((part[0][0], max(part[-1][1], part[0][0] + 0.12), c, hl))
for k in HL:
    if k not in used:
        print("강조 못 찾음", k)

SH, BL = 6, 4
ev = []
for i, (t0, t1, w, hl) in enumerate(words):
    nxt = words[i + 1][0] if i + 1 < len(words) else t1 + 0.4
    end = nxt if nxt - t1 < 0.25 else t1 + 0.15
    if hl:
        pop = rf"\fs{BIG}\fscx70\fscy70\t(0,70,\fscx112\fscy112)\t(70,140,\fscx100\fscy100)"
        sh, col = SH + 2, COL[hl]
    else:
        pop, sh, col = r"\fscx80\fscy80\t(0,80,\fscx100\fscy100)", SH, ""
    base = BIG if hl else 120
    wpx = text_w(w, base) * 1.12                   # 팝 애니메이션 112% 까지 고려
    if wpx > 900:                                  # 화면 폭(1080) 안에 들어오게 글자 크기 줄임 (잘림 방지)
        fs = int(base * 900 / wpx)
        pop = pop.replace(rf"\fs{BIG}", "") + rf"\fs{fs}"
    ev.append(f"Dialogue: 0,{ts(t0)},{ts(end)},Shadow,,0,0,0,,{{\\pos({540 + sh},{1400 + sh})\\blur{BL}{pop}}}{w}")
    ev.append(f"Dialogue: 1,{ts(t0)},{ts(end)},Word,,0,0,0,,{{\\pos(540,1400){pop}{col}}}{w}")
open(os.path.join(D, "subs.ass"), "w", encoding="utf-8-sig").write(head + "\n".join(ev) + "\n")
print("chunks", len(words))
