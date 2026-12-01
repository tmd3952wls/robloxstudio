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
CLEAN = lambda x: x.strip("\"'").rstrip(".?!,…~\"'")
_fa = os.path.join(D, "words_fa.json")
if os.path.exists(_fa):
    _w = {e["n"]: e["words"] for e in json.load(open(_fa, encoding="utf-8"))}
    for e in lines:
        e["words"] = [[max(0.0, w[0] - LEAD), w[1], CLEAN(w[2])] for w in _w[e["n"]]]   # 따옴표·마침표는 자막에서 뺌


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
    (3, "초능력이"): "y", (6, "빨간"): "r", (8, "유나"): "y", (10, "민지"): "y", (12, "하트로"): "r",
    (13, "규칙이"): "y", (16, "높이"): "y", (17, "금이"): "r", (18, "깨져서"): "r", (20, "나한테만"): "y", (24, "인기"): "y",
    (27, "세아"): "y", (29, "제일"): "y", (33, "텅"): "r", (35, "붉었어"): "r", (43, "왜 너만"): "r", (44, "서운했어"): "r",
    (50, "싫어서"): "r", (52, "굳었어"): "r", (55, "쩍"): "r", (58, "깨지기"): "r", (62, "하나도"): "r", (63, "비가"): "y",
    (68, "우산"): "y", (72, "젖어"): "y", (74, "미안해"): "y", (78, "분홍색으로"): "r", (82, "거대한"): "y", (82, "하트"): "r",
    (87, "하트였어"): "r", (89, "손을"): "y", (93, "하트가"): "r", (94, "엄청"): "y",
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
    n_ch = len(w.replace(" ", ""))
    if n_ch >= 7:                                  # 긴 덩어리는 화면 폭(1080) 안에 들어오게 글자 크기 줄임 (잘림 방지)
        fs = int(min(BIG if hl else 120, 880 / (n_ch * 1.0 + 0.4 * w.count(" "))))
        pop = pop.replace(rf"\fs{BIG}", "") + rf"\fs{fs}"
    ev.append(f"Dialogue: 0,{ts(t0)},{ts(end)},Shadow,,0,0,0,,{{\\pos({540 + sh},{1400 + sh})\\blur{BL}{pop}}}{w}")
    ev.append(f"Dialogue: 1,{ts(t0)},{ts(end)},Word,,0,0,0,,{{\\pos(540,1400){pop}{col}}}{w}")
open(os.path.join(D, "subs.ass"), "w", encoding="utf-8-sig").write(head + "\n".join(ev) + "\n")
print("chunks", len(words))
