"""내 그림자가 따라오지 않는다 컷 표: (컷, 시작 대사, 장소). 프레임 범위는 timing.json 대사 시작 시각에서 계산.
장소(약 10초마다 바뀜): bed_morning / auditorium / bed_night / classroom / hall_sunset / kitchen / bath / bed_peel /
school_front / hall_lights / festival / booth / stage_blaze / stage_speech / bed_end"""
import json
import os

D = os.path.dirname(os.path.abspath(__file__))
TIMING = json.load(open(os.path.join(D, "..", "audio", "en", "timing.json"), encoding="utf-8"))
TOTAL = TIMING[-1]["start"] + TIMING[-1]["dur"] + 1.0
NFRAMES = int(round(TOTAL * 30))

RAW = [
    ("s01", 1, "bed_morning"),    # 햇살 바닥을 스치며 벽의 커다란 그림자로
    ("s02", 2, "bed_morning"),    # 벽 그림자 초근접, 끝에 하얀 눈이 뜸
    ("s03", 3, "bed_morning"),    # 하루 소개: 하루 둘레를 도는 카메라
    ("s04", 4, "bed_morning"),    # 거울에 손 흔들기 (어깨 너머)
    ("s05", 5, "bed_morning"),    # 거울 속은 흔들고 벽 그림자는 가만히
    ("s06", 6, "bed_morning"),    # 벽에서 하루를 바라보는 그림자
    ("s07", 7, "bed_morning"),    # 그림자가 씩 웃음 (초근접)
    ("s08", 8, "auditorium"),     # 강당 뒤에서 무대까지 리빌
    ("s09", 9, "auditorium"),     # 단상에서 떨리는 손
    ("s10", 10, "auditorium"),    # 뒤 막에 비친 그림자가 앞으로 나섬
    ("s11", 11, "auditorium"),    # 그림자 입이 움직이고 하루 입에서 연설
    ("s12", 12, "auditorium"),    # 박수, BEST SPEECH
    ("s13", 13, "bed_night"),     # 밤 침대, 벽 그림자에게 고맙다고
    ("s14", 14, "bed_night"),     # 그림자가 몸을 숙여 속삭임
    ("s15", 15, "bed_night"),     # 고개를 끄덕임
    ("s16", 16, "classroom"),     # 손 들고 정답, 벽 그림자가 대신
    ("s17", 17, "classroom"),     # 미나에게 축제 신청
    ("s18", 18, "classroom"),     # 미나 YES
    ("s19", 19, "hall_sunset"),   # 복도에서 모두 하루에게 인사
    ("s20", 20, "hall_sunset"),   # 노을 그림자가 점점 짙어짐
    ("s21", 21, "hall_sunset"),   # 하루 몸이 옅어짐
    ("s22", 22, "kitchen"),       # 엄마가 하루를 꿰뚫어 봄
    ("s23", 23, "kitchen"),       # 하루? 집에 있니?
    ("s24", 24, "kitchen"),       # 바로 앞에서 손 흔드는 하루
    ("s25", 25, "bath"),          # 욕실 거울로 달려감
    ("s26", 26, "bath"),          # 거울 속 얼굴이 바래감
    ("s27", 27, "bath"),          # 뒤 벽에 새까만 그림자가 웃음
    ("s28", 28, "bath"),          # 넌 늘 겁쟁이였어
    ("s29", 29, "bath"),          # 이제 내가 하루야
    ("s30", 30, "bed_peel"),      # 그림자가 벽에서 떨어져 나옴
    ("s31", 31, "bed_peel"),      # 하루보다 큰 그림자가 일어섬
    ("s32", 32, "bed_peel"),      # 파란 재킷, 노란 신발
    ("s33", 33, "bed_peel"),      # 문 밖으로 걸어 나감
    ("s34", 34, "bed_peel"),      # 소리 없는 비명
    ("s35", 35, "school_front"),  # 가짜 하루가 교문으로
    ("s36", 36, "school_front"),  # 모두 가짜에게 인사
    ("s37", 37, "school_front"),  # 아무도 진짜 하루를 못 봄
    ("s38", 38, "hall_lights"),   # 무언가를 알아챔
    ("s39", 39, "hall_lights"),   # 조명 아래서 움찔
    ("s40", 40, "hall_lights"),   # 밝은 빛엔 숨을 곳이 없다
    ("s41", 41, "festival"),      # 축제의 밤 드론 리빌
    ("s42", 42, "festival"),      # 무대를 덮은 스포트라이트
    ("s43", 43, "booth"),         # 조명실로 올라감
    ("s44", 44, "booth"),         # 손이 스위치를 통과
    ("s45", 45, "booth"),         # 거의 사라짐
    ("s46", 46, "booth"),         # 발표가 떠오름 (창 너머 무대)
    ("s47", 47, "booth"),         # 떨림, 두려움, 그건 내 것
    ("s48", 48, "booth"),         # 되찾고 싶어 -> 온 힘으로 밈
    ("s49", 50, "booth"),         # 딸깍
    ("s50", 51, "stage_blaze"),   # 모든 조명이 한꺼번에
    ("s51", 52, "stage_blaze"),   # 가짜 하루의 비명
    ("s52", 53, "stage_blaze"),   # 검은 유리처럼 깨짐
    ("s53", 54, "stage_blaze"),   # 빛이 하루에게 쏟아져 돌아옴
    ("s54", 55, "stage_blaze"),   # 손·목소리·두려움이 돌아옴
    ("s55", 56, "stage_speech"),  # 떨면서 무대로
    ("s56", 57, "stage_speech"),  # 직접 연설
    ("s57", 58, "stage_speech"),  # 목소리가 두 번 갈라짐
    ("s58", 59, "stage_speech"),  # 그래도 박수
    ("s59", 60, "stage_speech"),  # 미나의 미소
    ("s60", 61, "bed_end"),       # 그날 밤 벽을 확인
    ("s61", 62, "bed_end"),       # 그림자가 똑같이 움직임
    ("s62", 63, "bed_end"),       # 평범한 그림자
    ("s63", 64, "bed_end"),       # 불을 끔
    ("s64", 65, "bed_end"),       # 어둠 속 속삭임
    ("s65", 66, "bed_end"),       # 어둠 속 하얀 눈과 웃음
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
    print({k: round(v / 30, 1) for k, v in c.items()}, NFRAMES)
