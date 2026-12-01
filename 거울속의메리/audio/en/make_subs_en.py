"""[영어판] 한 덩어리씩 나오는 자막 (ASS, TikTok Sans 700 — 바탕화면 PONT.png 글씨체에 맞춤). timing.json 단어 시각에 맞춤.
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
_FONT = os.path.join(D, "..", "fonts", "TikTokSansCaption-700.ttf")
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
Style: Word,TikTok Sans Caption,120,&H00FFFFFF,&H00FFFFFF,&H00000000,&H00000000,0,0,0,0,100,100,0,0,1,5,0,5,80,80,0,1
Style: Shadow,TikTok Sans Caption,120,&H1A000000,&H1A000000,&H1A000000,&H00000000,0,0,0,0,100,100,0,0,1,3.5,0,5,80,80,0,1

[Events]
Format: Layer, Start, End, Style, Name, MarginL, MarginR, MarginV, Effect, Text
"""
# 강조: 노랑(신비·발견·희망) / 빨강(충격·슬픔·멈춤)
HL = {
    (1, "three times"): "r", (3, "Bloody Mary"): "r", (4, "red dress"): "r", (5, "pull"): "r", (6, "Haru"): "y",
    (7, "her name"): "r", (10, "mirror game"): "y", (13, "locked"): "r", (15, "candle mirror"): "y",
    (16, "Bloody Mary"): "r", (18, "Bloody Mary"): "r", (20, "Bloody Mary"): "r", (22, "HELP ME"): "r",
    (24, "red"): "r", (25, "screaming"): "r", (28, "crying"): "y", (31, "runs"): "r", (32, "didn't"): "y",
    (33, "okay"): "y", (34, "first"): "y", (35, "hundred years"): "y", (37, "Mary"): "y",
    (38, "eighth birthday"): "y", (41, "took"): "r", (43, "nobody"): "r", (45, "candle burns"): "y",
    (46, "help"): "y", (47, "scary"): "r", (49, "blood"): "r", (50, "strawberry frosting"): "y",
    (51, "sang"): "y", (53, "almost gone"): "r", (56, "candle"): "y", (59, "Happy birthday"): "y",
    (61, "everyone"): "y", (62, "smiled"): "y", (63, "wish"): "y", (65, "blew"): "y", (66, "cracked"): "r",
    (67, "Light"): "y", (68, "warm hand"): "y", (70, "just a mirror"): "y", (71, "new girl"): "y",
    (72, "Mary"): "y", (73, "birthday"): "y", (74, "three times"): "r", (75, "okay"): "y",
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
# 영어 자막: 무조건 한 단어씩, 애니메이션 없음 (강조 단어는 색만)
for e in lines:
    for w in e["words"]:
        if not w[2]:
            continue
        hl = None
        for (n_, kw), col in HL.items():
            if n_ == e["n"] and w[2].lower() in kw.lower().split():
                hl = col
                used.add((n_, kw))
                break
        words.append((w[0], max(w[1], w[0] + 0.12), w[2], hl))
for k in HL:
    if k not in used:
        print("강조 못 찾음", k)

SH, BL = 6, 4
ev = []
for i, (t0, t1, w, hl) in enumerate(words):
    nxt = words[i + 1][0] if i + 1 < len(words) else t1 + 0.4
    end = nxt if nxt - t1 < 0.25 else t1 + 0.15
    col = COL[hl] if hl else ""
    fs = 120
    if text_w(w, fs) > 940:                        # 화면 폭(1080) 안에 들어오게 (잘림 방지)
        fs = int(fs * 940 / text_w(w, fs))
    f = rf"\fs{fs}" if fs != 120 else ""
    ev.append(f"Dialogue: 0,{ts(t0)},{ts(end)},Shadow,,0,0,0,,{{\\pos({540 + SH},{1400 + SH})\\blur{BL}{f}}}{w}")
    ev.append(f"Dialogue: 1,{ts(t0)},{ts(end)},Word,,0,0,0,,{{\\pos(540,1400){f}{col}}}{w}")
open(os.path.join(D, "subs.ass"), "w", encoding="utf-8-sig").write(head + "\n".join(ev) + "\n")
print("words", len(words))
