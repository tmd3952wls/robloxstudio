"""존재하지 않는 역 컷 표: (컷, 시작 대사, 장소). 프레임 범위는 timing.json 대사 시작 시각에서 계산.
장소: car_night(지하철 칸, 창밖 도시) / car_fog(칸, 창밖 안개) / ext_city(밤 도시 고가 위 기차) / platform(안개 플랫폼)
      car_sun(칸, 창밖 해바라기) / field(해바라기 들판) / car_cloud(칸, 창밖 구름) / clouds(구름 위 철로)
      car_star(칸, 창밖 별빛역) / stars(별빛 종착역) / car_day(평범한 지하철, 승객)"""
import json
import os

D = os.path.dirname(os.path.abspath(__file__))
TIMING = json.load(open(os.path.join(D, "..", "audio", "en", "timing.json"), encoding="utf-8"))
TOTAL = TIMING[-1]["start"] + TIMING[-1]["dur"] + 1.0
NFRAMES = int(round(TOTAL * 30))

RAW = [
    ("c01", 1, "car_night"),    # 막차에서 잠든 하루 (바닥 스치며 다가감)
    ("c02", 2, "ext_city"),     # 밤 도시 고가를 달리는 기차 (드론)
    ("c03", 3, "car_night"),    # My name is Haru — 하루 소개
    ("c04", 4, "car_night"),    # 11:58 행선 표시 + 하루
    ("c05", 5, "car_night"),    # 눈을 감음 (밀고 들어감)
    ("c06", 6, "car_fog"),      # 눈을 뜨니 텅 빈 칸
    ("c07", 7, "car_fog"),      # 창밖: 불빛 없이 안개
    ("c08", 8, "car_fog"),      # 스피커 지직 / Next stop… Yesterday (LED)
    ("c09", 10, "platform"),    # 문이 열림 (밖에서)
    ("c10", 11, "platform"),    # 안개 속 나무 플랫폼 리빌
    ("c11", 12, "platform"),    # YESTERDAY 표지판
    ("c12", 13, "platform"),    # 휴대폰 신호 없음
    ("c13", 14, "platform"),    # 3:33 멈춘 시계
    ("c14", 15, "platform"),    # 플랫폼 끝 역무원
    ("c15", 16, "platform"),    # 모자에 가린 얼굴
    ("c16", 17, "platform"),    # 차표를 건넴
    ("c17", 18, "platform"),    # one stop to fix something
    ("c18", 20, "platform"),    # 기차로 뛰어 돌아감
    ("c19", 21, "field"),       # 안개를 뚫고 나온 기차 앞에 노을 해바라기 들판이 확 펼쳐짐
    ("c20", 22, "field"),       # 해바라기 들판을 달리는 기차 (드론)
    ("c21", 23, "field"),       # 노을에 빛나는 꽃 (바닥 스치기)
    ("c22", 24, "field"),       # 들판 한가운데 아이와 강아지
    ("c23", 25, "field"),       # 아이 = 9살 하루
    ("c24", 26, "field"),       # Mochi
    ("c25", 27, "car_sun"),     # 2년 전 문을 열어 둠 (창가 하루)
    ("c26", 28, "field"),       # Mochi 가 기차를 바라봄 (돌아오지 않았다)
    ("c27", 29, "car_sun"),     # 깨달음 (하루 얼굴)
    ("c28", 30, "field"),       # 후회하는 날로 가는 기차
    ("c29", 31, "clouds"),      # 철로가 떠오름
    ("c30", 33, "clouds"),      # 구름 위 질주 (영웅 숏)
    ("c31", 34, "clouds"),      # 분홍·금빛 (구름 스치기)
    ("c32", 35, "clouds"),      # 구름 위를 뛰는 Mochi
    ("c33", 37, "car_cloud"),   # 뒤에 선 역무원
    ("c34", 38, "car_cloud"),   # 내려도 돼, 영원히
    ("c35", 40, "car_cloud"),   # 문에 손
    ("c36", 41, "stars"),       # 종착역에 멈춤
    ("c37", 42, "stars"),       # 쏟아질 듯한 별 하늘
    ("c38", 43, "stars"),       # 플랫폼에서 기다리는 Mochi
    ("c39", 44, "car_star"),    # 뛰어가고 싶었지만 내리지 않음
    ("c40", 46, "stars"),       # 창에 손을 댐 (밖에서 유리 너머)
    ("c41", 47, "car_star"),    # 미안해
    ("c42", 48, "stars"),       # 꼬리 흔드는 Mochi
    ("c43", 49, "stars"),       # 작별을 기다렸던 것
    ("c44", 51, "stars"),       # 별 속으로 뛰어감
    ("c45", 52, "car_day"),     # 평범한 지하철에서 깸
    ("c46", 53, "car_day"),     # 사람들·소음·불빛
    ("c47", 55, "car_day"),     # 주머니에 손
    ("c48", 56, "car_day"),     # 해바라기 꽃잎
    ("c49", 57, "car_day"),     # 구멍 난 차표
    ("c50", 58, "car_day"),     # 뒷면: Return trip. Tomorrow.
    ("c51", 60, "car_day"),     # Next stop… Tomorrow (LED) -> 하루 얼굴 -> 암전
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
