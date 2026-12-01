"""여사친의 하트 컷 목록 (대사 1~94). (이름, 시작, 엔진)
시작 = 대사 번호(int) / ("at", n, 비율 0~1: 대사 n 안의 지점) / ("f", 프레임). 끝 = 다음 컷 시작 - 1.
"""
import json
import os

D = os.path.dirname(os.path.abspath(__file__))
TIMING = os.path.join(D, "..", "audio", "timing.json")
FLASHBACK_LINES = [(71, 73), (86, 87)]       # 회상 (색 바램)


def _last():
    t = json.load(open(TIMING, encoding="utf-8"))
    return round((t[-1]["start"] + t[-1]["dur"] + 0.25) * 30)


LAST = _last()
E = "CYCLES"
RAW = [
    ("sky", 1, E), ("haru_eyes", 3, E), ("class_wide", 4, E), ("hall_walk", 9, E), ("aerial12", 12, E),
    ("rule_intro", 13, E), ("rule_small", 14, E), ("rule_grow", 15, E), ("rule_rise", 16, E), ("rule_crack", 17, E),
    ("rule_break", 18, E), ("haru_back", 19, E), ("haru_eye", 20, E),
    ("walk_hall", 21, E), ("pass_pop", 22, E), ("wave_pop", 23, E), ("smug", 24, E),
    ("silence", 25, E), ("backdoor", 26, E), ("sea_enter", 27, E), ("two_gates", 28, E), ("walk_two", 29, E),
    ("morning_walk", 30, E), ("lunch", 31, E), ("sunset_walk", 32, E), ("empty_head", 33, E), ("red_sky", 34, E),
    ("look_sky", 35, E), ("glance", 36, E), ("compliment", 37, E), ("sea_meh", 38, E), ("jelly", 39, E),
    ("sea_eat", 40, E), ("empty2", 41, E),
    ("others_pop", 42, E), ("why_you", 43, E), ("sulk", 44, E), ("fork_road", 45, E), ("sea_waits", 46, E),
    ("sea_lunch", 47, E), ("empty_road", 48, E), ("sleeve", 49, E), ("cold", 50, E), ("slowmo", 51, E),
    ("sea_face", 52, E), ("hall_wide", 53, E), ("yuna_heart", 54, E), ("crack", 55, E), ("minji_crack", 56, E),
    ("chain", 57, E), ("shatter", 58, E), ("girls_stare", 59, E), ("sea_leaves", 60, E), ("haru_alone", 61, E),
    ("empty_hall", 62, E),
    ("storm", 63, E), ("entrance", 64, E), ("umbrellas", 65, E), ("haru_front", 66, E),
    ("umbrella_in", 67, E), ("sea_side", 69, E), ("sea_line", 70, E), ("fb1", 71, E), ("fb2", 72, E),
    ("tilted", 73, E), ("sorry", 74, E), ("look_up", 75, E), ("drops", 76, E), ("rain_up", 77, E),
    ("pink_street", 78, E), ("rise", 79, E), ("breath", 80, E), ("clouds_part", 81, E), ("giant", 82, E),
    ("skim", 83, E), ("tiny", 84, E), ("dive_back", 85, E), ("fb_sky", 86, E), ("blush", 87, E),
    ("smile", 88, E), ("hands", 89, E), ("lets_go", 90, E), ("puddle", 91, E), ("reflect", 92, E),
    ("my_heart", 93, E), ("final", 94, E),
]


def timing():
    return {x["n"]: x for x in json.load(open(TIMING, encoding="utf-8"))}


def shots():
    T = timing()
    starts = []
    for name, st, eng in RAW:
        if isinstance(st, int):
            f = round(T[st]["start"] * 30) + 1
        elif st[0] == "f":
            f = st[1]
        else:
            f = round((T[st[1]]["start"] + T[st[1]]["dur"] * st[2]) * 30) + 1
        starts.append((name, f, eng))
    out = []
    for i, (name, f, eng) in enumerate(starts):
        f1 = starts[i + 1][1] - 1 if i + 1 < len(starts) else LAST
        out.append((name, f, f1, eng))
    return out


def flashback_ranges():
    T = timing()
    return [(T[a]["start"], T[b]["start"]) for a, b in FLASHBACK_LINES]


if __name__ == "__main__":
    for s in shots():
        print(s, s[2] - s[1] + 1)
    print(len(shots()), "shots", LAST, "frames")
