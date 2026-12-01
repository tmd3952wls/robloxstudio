"""한 덩어리씩 나오는 자막 (ASS, Jua 스타일). timing.json 단어 시각에 맞춤.
덩어리: 어절 하나, 단 2글자 이하 어절(관형사·수사 등)은 다음 어절과 붙이고, 1글자 의존명사(수·척)는 앞에 붙임.
출력: subs.ass
"""
import json
import os

D = os.path.dirname(os.path.abspath(__file__))
lines = json.load(open(os.path.join(D, "timing.json"), encoding="utf-8"))
# 자막 싱크: 강제 정렬(fa_align.py) 결과가 있으면 그 단어 시각을 씀. 글자는 소리보다 1프레임(LEAD) 먼저 뜸
LEAD = 0.033
_fa = os.path.join(D, "words_fa.json")
if os.path.exists(_fa):
    _w = {e["n"]: e["words"] for e in json.load(open(_fa, encoding="utf-8"))}
    for e in lines:
        e["words"] = [[max(0.0, w[0] - LEAD), w[1], w[2]] for w in _w[e["n"]]]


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
    (3, "불의 마을과"): "y", (4, "물의 마을이"): "y", (10, "절대"): "r", (10, "건너지"): "r", (12, "사라지니까"): "r",
    (13, "백 년"): "y", (17, "빛나지"): "r", (20, "하루야"): "y", (23, "'꺼진"): "r", (26, "사라졌대"): "r",
    (29, "멈췄어"): "r", (32, "작아졌어"): "r", (35, "타들어"): "r", (38, "훔쳤다고"): "r", (39, "키웠다고"): "r",
    (43, "그림이"): "y", (45, "손을"): "y", (48, "구름이"): "y", (51, "아기"): "y", (53, "물 사람이었고"): "y",
    (54, "불 사람이었어"): "y", (59, "비가"): "y", (61, "그날의"): "y", (63, "떨어진"): "r", (66, "멈춰"): "r",
    (67, "붉은 선을"): "r", (68, "아무 일도"): "y", (70, "아니니까"): "y", (76, "따뜻함과"): "y", (76, "차가움이"): "y",
    (80, "새로운"): "y", (82, "차올랐어"): "y", (85, "지워졌어"): "y", (94, "만드는"): "y",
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
for e in lines:
    ws = [w for w in e["words"] if w[2]]
    for part in chunks(ws):
        c = " ".join(w[2] for w in part)
        key = (e["n"], c)
        hl = HL.get(key)
        if hl:
            used.add(key)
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
    ev.append(f"Dialogue: 0,{ts(t0)},{ts(end)},Shadow,,0,0,0,,{{\\pos({540 + sh},{1180 + sh})\\blur{BL}{pop}}}{w}")
    ev.append(f"Dialogue: 1,{ts(t0)},{ts(end)},Word,,0,0,0,,{{\\pos(540,1180){pop}{col}}}{w}")
open(os.path.join(D, "subs.ass"), "w", encoding="utf-8-sig").write(head + "\n".join(ev) + "\n")
print("chunks", len(words))
