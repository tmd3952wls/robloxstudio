"""정답을 보는 안경 컷 표: (컷, 시작 대사, 장소). 프레임 범위는 timing.json 대사 시작 시각에서 계산.
장소(약 10초마다 바뀜): hall_night / stair / desk_night / classroom / notice / kitchen / bath / bedroom / hall_day / lens_red / memory / lens_gold / bright / garden / hall_morning"""
import json
import os

D = os.path.dirname(os.path.abspath(__file__))
TIMING = json.load(open(os.path.join(D, "..", "audio", "en", "timing.json"), encoding="utf-8"))
TOTAL = TIMING[-1]["start"] + TIMING[-1]["dur"] + 1.0
NFRAMES = int(round(TOTAL * 30))

RAW = [
    ("c01", 1, "hall_night"),    # 바닥 스치며 복도 끝 빛나는 안경으로
    ("c02", 2, "hall_night"),    # 상자 속 안경 초근접
    ("c03", 3, "hall_night"),    # 휴대폰 불빛 들고 걷는 하루
    ("c04", 4, "hall_night"),    # 수학책 들고 한숨
    ("c05", 5, "hall_night"),    # 빛을 보고 분실물 상자로
    ("c06", 6, "stair"),         # 달빛 창 앞 안경 다리 글자 A.I. ANSWER LENS
    ("c07", 7, "stair"),         # 장난으로 씀
    ("c08", 8, "stair"),         # 렌즈가 파랗게 깜빡
    ("c09", 9, "stair"),         # ASK ME ANYTHING
    ("c10", 10, "desk_night"),    # 밤 책상 수학책 펼침
    ("c11", 11, "desk_night"),    # 금빛 정답들
    ("c12", 12, "classroom"),     # 시험 교실 리빌
    ("c13", 13, "classroom"),     # 1번 정답
    ("c14", 14, "classroom"),     # 정답이 줄줄이
    ("c15", 15, "classroom"),     # 5분 만에 끝
    ("c16", 16, "notice"),        # 성적 게시판 HARU 100
    ("c17", 17, "notice"),        # 선생님 눈초리
    ("c18", 18, "notice"),        # 천재가 된 기분
    ("c19", 19, "kitchen"),       # 그날 밤 부엌
    ("c20", 20, "kitchen"),       # 엄마가 부름
    ("c21", 21, "kitchen"),       # 엄마 이름이 기억 안 남
    ("c22", 22, "kitchen"),       # 안경을 만짐
    ("c23", 23, "kitchen"),       # 렌즈 구석 깜빡임
    ("c24", 24, "bath"),          # 거울 앞 ONE ANSWER ONE MEMORY
    ("c25", 25, "bath"),          # 숫자 세기 40
    ("c26", 26, "bath"),          # 기억 40개 사라짐
    ("c27", 27, "bath"),          # 안경을 벗으려 함
    ("c28", 28, "bath"),          # 안 벗겨짐
    ("c29", 29, "bedroom"),       # 아침 앨범
    ("c30", 30, "bedroom"),       # 사진마다 Jun
    ("c31", 31, "bedroom"),       # Jun 얼굴이 지워짐
    ("c32", 32, "hall_day"),      # 복도를 달림
    ("c33", 33, "hall_day"),      # Jun이 지나침
    ("c34", 34, "hall_day"),      # 나를 몰라봄
    ("c35", 35, "hall_day"),      # 몸이 투명해짐
    ("c36", 36, "classroom"),     # 이상한 것을 알아챔
    ("c37", 37, "classroom"),     # 맨 뒤 빈 책상
    ("c38", 38, "classroom"),     # 아무도 앉지 않음
    ("c39", 40, "classroom"),     # 책상에 새긴 이름
    ("c40", 41, "classroom"),     # THEO
    ("c41", 42, "classroom"),     # 선생님에게 물어봄
    ("c42", 43, "classroom"),     # Theo 라는 학생은 없어
    ("c43", 44, "lens_red"),      # 렌즈 속 세계로 빨려 들어감
    ("c44", 45, "lens_red"),      # WHO ARE YOU?
    ("c45", 47, "lens_red"),      # 금빛 정답 THEO
    ("c46", 49, "lens_red"),      # 떨리는 손
    ("c47", 50, "memory"),        # Theo의 기억: 같은 안경을 쓴 Theo
    ("c48", 51, "memory"),        # 모든 문제에 답함
    ("c49", 52, "memory"),        # Theo가 사라짐
    ("c50", 54, "lens_gold"),     # WRITE THE ANSWER
    ("c51", 55, "lens_gold"),     # 연필을 듦
    ("c52", 56, "lens_gold"),     # H A R U
    ("c53", 57, "lens_gold"),     # 렌즈가 깨짐
    ("c54", 58, "lens_gold"),     # 안경이 떨어짐
    ("c55", 59, "bright"),        # 기억이 돌아옴
    ("c56", 61, "bright"),        # 뒤에서 의자 소리
    ("c57", 62, "bright"),        # 깨어난 Theo
    ("c58", 64, "garden"),        # 정원에 안경을 묻음
    ("c59", 65, "hall_morning"),  # 아침 분실물 상자에 다시 안경
    ("c60", 66, "hall_morning"),  # 이미 빛나고 있음
]


def line_t(n):
    return TIMING[n - 1]["start"]


def line_end(n):
    return TIMING[n - 1]["start"] + TIMING[n - 1]["dur"]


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
        nm, ln, place = r
        f0 = frame_of(ln)
        f1 = (frame_of(RAW[i + 1][1]) - 1) if i + 1 < len(RAW) else NFRAMES
        out.append(dict(name=nm, line=ln, place=place, f0=f0, f1=f1))
    return out


def get(name):
    return [s for s in all_shots() if s["name"] == name][0]


if __name__ == "__main__":
    from collections import Counter
    c = Counter()
    for s in all_shots():
        c[s["place"]] += s["f1"] - s["f0"] + 1
        print(s["name"], s["line"], s["place"], s["f0"], s["f1"], round((s["f1"] - s["f0"] + 1) / 30, 2))
    print(dict(c), NFRAMES)
