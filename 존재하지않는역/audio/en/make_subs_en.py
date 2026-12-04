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
NUM = {"thirty-one": "31", "thirty-two": "32", "thirty-three": "33"}
for e in lines:
    ws = [[max(0.0, w[0] - LEAD), w[1], CLEAN(w[2])] for w in e["words"]]
    out = []
    for w in ws:
        if out and out[-1][2].lower() == "three" and w[2].lower() in NUM:
            out[-1] = [out[-1][0], w[1], "3:" + NUM[w[2].lower()]]
        elif out and out[-1][2].lower() == "eleven" and w[2].lower() == "fifty-eight":
            out[-1] = [out[-1][0], w[1], "11:58"]
        elif w[2] == "A.M":
            out.append([w[0], w[1], "a.m."])
        else:
            out.append(w)
    e["words"] = out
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
    (1, "Never asleep"): "r", (2, "home"): "r", (3, "Haru"): "y", (4, "11:58"): "y", (5, "second"): "y",
    (6, "empty"): "r", (7, "fog"): "r", (8, "crackled"): "r", (9, "Yesterday"): "r",
    (11, "wooden platform"): "y", (12, "YESTERDAY"): "r", (13, "signal"): "r", (14, "3:33"): "r",
    (15, "conductor"): "r", (16, "face"): "r", (17, "ticket"): "y", (19, "fix"): "y", (20, "ran"): "r",
    (21, "cleared"): "y", (22, "sunflowers Millions"): "y", (23, "gold"): "y", (24, "dog"): "y",
    (25, "me"): "y", (26, "Mochi"): "y", (27, "gate open"): "r", (28, "never"): "r",
    (30, "regret"): "r", (31, "rise"): "y", (32, "higher"): "y", (33, "clouds"): "y", (34, "Pink gold"): "y",
    (35, "Mochi"): "y", (36, "clouds"): "y", (37, "behind"): "r", (38, "get off"): "r", (39, "Forever"): "r",
    (40, "door"): "r", (41, "last"): "y", (42, "stars"): "y", (43, "Waiting"): "y", (44, "badly"): "r",
    (45, "didn't"): "r", (46, "window"): "y", (47, "sorry"): "r", (48, "wagged"): "y",
    (49, "stay"): "r", (50, "goodbye"): "y", (51, "stars"): "y", (52, "normal"): "y",
    (54, "dream"): "y", (55, "pocket"): "r", (56, "sunflower petal"): "y", (57, "ticket"): "r",
    (58, "written"): "r", (59, "Return Tomorrow"): "r", (60, "crackled"): "r", (62, "Tomorrow"): "r",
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
