"""불과 물의 마을 — 샷 계획 (로블록스 좌표: x 동서, y 위, z 남북. 단위 스터드).

대본.md 94줄을 그대로 따른다. 한 줄 = 한 컷 (66번만 두 컷: 대장장이 -> 뱃사공).
카메라 규칙 (사용자 최우선 요구)
  - 모든 컷은 카메라가 움직인다 (드론·선회·추적·급접근). 정지 컷 없음.
  - 급접근 = 멀리·높이서 출발해 피사체로 빨려 들어감 (warp>1: 처음 빠르고 끝에서 느려짐).
  - 한 컷 = 카메라 경로 하나 (컷 안에서 순간이동·각도 바꾸기 없음).
배우 yaw: 바라보는 방향. 0 = +Z, 90 = +X(물 마을 쪽), 180 = -Z, -90 = -X(불 마을 쪽)
샷 항목: lines, light, cam=[(t, 위치, 바라볼 곳, 가로화각, [기울기])], actors={이름: {...}}, env(선택: 강 수위·불 크기 등)
"""
import json
import math
import os

D = os.path.dirname(os.path.abspath(__file__))
TIMING = json.load(open(os.path.join(D, "..", "audio", "timing.json"), encoding="utf-8"))
LS = {e["n"]: e["start"] for e in TIMING}
TEXT = {e["n"]: e["text"] for e in TIMING}
TOTAL = TIMING[-1]["start"] + TIMING[-1]["dur"] + 0.25

# ------------------------------------------------------------------ 배우 (이름: (기본 리그, 종류, 크기))
# 종류: haru = 하루(고정 디자인, 빛·투명 없음), fire = 불 사람(주황 발광 + 머리 불꽃), water = 물 사람(반투명 하늘색 + 물방울)
CAST = {
    "Haru": ("Haru", "haru", 1.0),
    "F1": ("TownA", "fire", 1.0), "F2": ("TownC", "fire", 1.0), "F3": ("TownD", "fire", 1.0), "F4": ("Rich", "fire", 1.0),
    "F5": ("TownE", "fire", 1.0), "F6": ("TownB", "fire", 1.0), "F7": ("Umbrella", "fire", 1.0), "F8": ("Flower", "fire", 1.0),
    "Smith": ("Baker", "fire", 1.0), "Dad": ("TownA", "fire", 1.0),
    "FireKid1": ("TownF", "fire", 0.75), "FireKid2": ("TownF", "fire", 0.72), "FireKid3": ("TownF", "fire", 0.78),
    "W1": ("TownB", "water", 1.0), "W2": ("Flower", "water", 1.0), "W3": ("TownD", "water", 1.0), "W4": ("Umbrella", "water", 1.0),
    "W5": ("Grandma", "water", 1.0), "W6": ("TownC", "water", 1.0), "W7": ("TownA", "water", 1.0), "W8": ("Soup", "water", 1.0),
    "Boatman": ("TownE", "water", 1.0), "Mom": ("Soup", "water", 1.0),
    "WaterKid1": ("TownF", "water", 0.75), "WaterKid2": ("TownF", "water", 0.72), "WaterKid3": ("TownF", "water", 0.78),
}

# ------------------------------------------------------------------ 리그 치수 (export.txt)
RIG = {}
for line in open(os.path.join(D, "export.txt"), encoding="utf-8").read().split("\n#\n")[3][2:].split("\n"):
    f = line.split("|")
    if f[0] == "R":
        RIG[f[1]] = {"sh": tuple(map(float, f[2].split(","))), "neck": tuple(map(float, f[6].split(","))),
                     "LA": tuple(map(float, f[2].split(","))), "RA": tuple(map(float, f[3].split(",")))}
    elif f[0] == "p" and f[3] in ("LeftLowerArm", "Head", "UpperTorso", "LeftHand", "RightHand"):
        RIG[f[1]][f[3]] = tuple(map(float, f[6].split(",")))

# 굴뚝 불꽃 위치 (export.txt)
FLAMES = []
for line in open(os.path.join(D, "export.txt"), encoding="utf-8").read().split("\n#\n")[2][2:].split("\n"):
    f = line.split("|")
    if len(f) > 5 and f[0] == "FireHouses" and f[1] == "Flame":
        FLAMES.append(tuple(map(float, f[5].split(","))))


def base(n):
    return CAST[n][0] if n in CAST else n


def scl(n):
    return CAST[n][2] if n in CAST else 1.0


# ------------------------------------------------------------------ 땅 높이 (배우 발 높이 자동)
HOUSE_IN = (-50.17, -40.8, -40.29, -29.71)    # 하루 집 안 (x0, x1, z0, z1), 바닥 윗면 0.3


def ground_y(x, z):
    if HOUSE_IN[0] <= x <= HOUSE_IN[1] and HOUSE_IN[2] <= z <= HOUSE_IN[3]:
        return 0.3
    if -32 <= x <= 32 and abs(z) <= 5.2:
        return 4.0                                   # 다리 위
    if -40 <= x < -32 and abs(z) <= 5:
        return 0.4 + 0.6 * (min(int((x + 40) / 1.6), 4) + 1)      # 서쪽 계단
    if 32 < x <= 38 and abs(z) <= 5:
        return 1.2 + 0.56 * (min(int((38 - x) / 1.5), 3) + 1)     # 동쪽 계단
    if -22 <= x <= -14 and 9 <= z <= 12:
        return -0.6 - min(int(x + 22), 7)            # 강바닥으로 내려가는 돌계단
    if abs(x) < 22:
        return -8.0                                  # 강바닥
    if x < 0:
        if -80 <= x <= -40 and abs(z) <= 20:
            return 0.42
        if -67 <= x <= -53 and abs(z) <= 130:
            return 0.4
        if -60 <= x <= -30 and abs(z) <= 5:
            return 0.4
        return 0.0
    if 43 <= x <= 77 and abs(z) <= 17:
        return 1.24
    if 55 <= x <= 65 and abs(z) <= 140:
        return 1.2
    if 30 <= x <= 60 and abs(z) <= 5:
        return 1.2
    return 0.0


# ------------------------------------------------------------------ 도우미
def rotY(v, deg):
    c, s = math.cos(math.radians(deg)), math.sin(math.radians(deg))
    x, y, z = v
    return (x * c + z * s, y, -x * s + z * c)


def to_world(x, y0, z, yaw, local, scale=1.0):
    lx, ly, lz = rotY(tuple(v * scale for v in local), yaw - 180)
    return (x + lx, y0 + ly, z + lz)


def head(n, x, z, yaw=0.0, y0=None, scale=None):
    y0 = ground_y(x, z) if y0 is None else y0
    return to_world(x, y0, z, yaw, RIG[base(n)]["Head"], scl(n) if scale is None else scale)


def chest(n, x, z, yaw=0.0, y0=None):
    y0 = ground_y(x, z) if y0 is None else y0
    return to_world(x, y0, z, yaw, RIG[base(n)]["UpperTorso"], scl(n))


def hand_world(n, x, z, yaw, side, ang, fwd_deg=0.0, y0=None):
    """runtime 과 같은 팔 회전으로 손 가운데 위치 (side "L"/"R", ang = 옆으로 든 각도)."""
    r = RIG[base(n)]
    sc = scl(n)
    y0 = ground_y(x, z) if y0 is None else y0

    def bl(v):
        return (v[0], -v[2], v[1])
    J = bl(r["LA" if side == "L" else "RA"])
    Hh = bl(r["LeftHand" if side == "L" else "RightHand"])
    v = [Hh[i] - J[i] for i in range(3)]
    t = math.radians(fwd_deg)
    v = [v[0], v[1] * math.cos(t) - v[2] * math.sin(t), v[1] * math.sin(t) + v[2] * math.cos(t)]
    s = 1 if side == "R" else -1
    ph = math.radians(-s * ang)
    v = [v[0] * math.cos(ph) + v[2] * math.sin(ph), v[1], -v[0] * math.sin(ph) + v[2] * math.cos(ph)]
    p = [J[i] + v[i] for i in range(3)]
    a = math.radians(yaw - 180)
    px, py = p[0] * math.cos(a) - p[1] * math.sin(a), p[0] * math.sin(a) + p[1] * math.cos(a)
    bx, by, bz = x + px * sc, -z + py * sc, y0 + p[2] * sc
    return (bx, bz, -by)


def solve_side(n, side, target_y, yaw=0.0):
    """손 높이가 target_y 가 되는 옆 각도 (0~150 이분 탐색). 닿지 않으면 가장 가까운 값."""
    lo, hi = 0.0, 150.0

    def f(a):
        return hand_world(n, 0.0, 0.0, yaw, side, a, y0=0.0)[1] - target_y
    if f(lo) >= 0:
        return lo
    if f(hi) <= 0:
        return hi
    for _ in range(40):
        m = (lo + hi) / 2
        if f(m) < 0:
            lo = m
        else:
            hi = m
    return (lo + hi) / 2


def hand_chain(names, center_x, yaw, deck_y, lead_ang, gap=0.32):
    """names 순서대로 x 방향 한 줄로 손을 잡게: 모두 같은 손 높이, 이웃 손이 반쯤 겹치게 (손 가운데끼리 gap 만큼 비킴).
    반환: {이름: (x, L각도, R각도, 손 높이)}"""
    ci = len(names) // 2
    lead = names[ci]
    H = hand_world(lead, 0, 0, yaw, "L", lead_ang, y0=0.0)[1]
    angs = {n: (solve_side(n, "L", H, yaw), solve_side(n, "R", H, yaw)) for n in names}

    def reach(n):
        aL, aR = angs[n]
        hl = hand_world(n, 0, 0, yaw, "L", aL, y0=0.0)[0]
        hr = hand_world(n, 0, 0, yaw, "R", aR, y0=0.0)[0]
        return max(hl, hr), min(hl, hr)
    xs = {lead: center_x}
    for i in range(ci + 1, len(names)):
        a, b = names[i - 1], names[i]
        xs[b] = xs[a] + reach(a)[0] - reach(b)[1] + gap
    for i in range(ci - 1, -1, -1):
        a, b = names[i + 1], names[i]
        xs[b] = xs[a] + reach(a)[1] - reach(b)[0] - gap
    return {n: (xs[n], angs[n][0], angs[n][1], H + deck_y) for n in names}


def add(p, d):
    return tuple(a + b for a, b in zip(p, d))


def lerp(a, b, u):
    return tuple(x + (y - x) * u for x, y in zip(a, b))


def _cr(p0, p1, p2, p3, u):
    return tuple(0.5 * ((2 * b) + (-a + c) * u + (2 * a - 5 * b + 4 * c - d) * u * u + (-a + 3 * b - 3 * c + d) * u ** 3)
                 for a, b, c, d in zip(p0, p1, p2, p3))


def spline_cam(keys, dur, warp=1.0, step=1 / 30.0):
    """(위치, 바라볼곳, 화각[, 기울기]) 제어점들을 부드럽게 잇는 카메라 키. warp>1 이면 처음 빠르고 끝에서 느려짐(급접근)."""
    keys = [tuple(k) + ((0.0,) if len(k) < 4 else ()) for k in keys]
    out = []
    n = len(keys) - 1
    t = 0.0
    while t <= dur + 1e-6:
        x = min(max(t / dur, 0.0), 1.0)
        u = 1 - (1 - x) ** warp if warp >= 1 else x ** (1 / warp)
        u = u * u * (3 - 2 * u) * 0.25 + u * 0.75
        f = min(u * n, n - 1e-6)
        i = int(f)
        lu = f - i
        P = [keys[max(0, min(n, j))] for j in (i - 1, i, i + 1, i + 2)]
        pos = _cr(*(k[0] for k in P), lu)
        look = _cr(*(k[1] for k in P), lu)
        fov = P[1][2] + (P[2][2] - P[1][2]) * lu
        roll = P[1][3] + (P[2][3] - P[1][3]) * lu
        out.append((round(t, 4), pos, look, fov, roll))
        t += step
    return out


def orbit(center, radius, height, a0, a1, dur, fov, look=None, warp=1.0, rad1=None, h1=None, fov1=None):
    """center 둘레를 a0 -> a1 도 (0 = +z 쪽, 90 = +x 쪽) 돈다. 반지름·높이·화각도 끝값으로 바뀔 수 있음."""
    look = look or center
    out = []
    n = max(2, int(round(dur * 30)))
    for i in range(n + 1):
        x = i / n
        u = 1 - (1 - x) ** warp if warp >= 1 else x
        u = u * u * (3 - 2 * u) * 0.3 + u * 0.7
        a = math.radians(a0 + (a1 - a0) * u)
        r = radius + ((rad1 if rad1 is not None else radius) - radius) * u
        h = height + ((h1 if h1 is not None else height) - height) * u
        fv = fov + ((fov1 if fov1 is not None else fov) - fov) * u
        p = (center[0] + r * math.sin(a), h, center[2] + r * math.cos(a))
        out.append((round(dur * x, 4), p, look, fv, 0.0))
    return out


def follow(fn, dur, fov, roll=0.0):
    """fn(t) -> (위치, 바라볼곳) 를 프레임마다 (움직이는 대상 추적)."""
    out = []
    n = max(2, int(round(dur * 30)))
    for i in range(n + 1):
        t = dur * i / n
        p, l = fn(t)
        out.append((round(t, 4), p, l, fov, roll))
    return out


def path_xz(path, t):
    if t <= path[0][0]:
        return path[0][1], path[0][2]
    for k0, k1 in zip(path, path[1:]):
        if t <= k1[0]:
            u = (t - k0[0]) / max(k1[0] - k0[0], 1e-6)
            return k0[1] + (k1[1] - k0[1]) * u, k0[2] + (k1[2] - k0[2]) * u
    return path[-1][1], path[-1][2]


def dur_of(ln, off=0.0, nxt_off=None):
    s = LS[ln] + off
    nxt = LS.get(ln + 1, TOTAL) if nxt_off is None else LS[ln] + nxt_off
    return nxt - s


# ------------------------------------------------------------------ 시대별 기본 환경
def light_for(ln):
    if ln == 6:
        return "night"
    if ln in (11, 12) or 53 <= ln <= 61:
        return "flash"
    if 28 <= ln <= 39 or 62 <= ln <= 76:
        return "drought"
    if 40 <= ln <= 52:
        return "night"
    if 77 <= ln <= 79:
        return "cloudy"
    if 80 <= ln <= 85:
        return "rain"
    if 86 <= ln <= 89:
        return "dusk"
    if ln >= 90:
        return "bluehour"
    return "day"


def env_for(ln, dur):
    e = {}
    dry_era = 31 <= ln <= 52 or 62 <= ln <= 79
    # 강 수위 (물 윗면 y). None = 바짝 마름
    if ln <= 28 or 53 <= ln <= 61 or ln >= 83:
        e["river"] = -2.0
    elif ln == 29:
        e["river"] = -2.6
    elif ln == 30:
        e["river"] = [(0.0, -2.6), (dur, -5.6)]
    elif 31 <= ln <= 39:
        e["river"] = -5.8
    elif ln == 80:
        e["river"] = [(0.0, -7.9), (dur, -6.4)]
    elif ln == 81:
        e["river"] = [(0.0, -6.4), (dur, -4.8)]
    elif ln == 82:
        e["river"] = [(0.0, -4.8), (dur, -2.0)]
    else:
        e["river"] = None
    e["lagoon"] = 0.2 if (ln <= 28 or 53 <= ln <= 61 or ln >= 83) else ([(0, -0.6), (dur, 0.2)] if ln == 82 else -0.6)
    e["dry"] = 1.0 if dry_era else (0.6 if ln in (29, 30) else (0.4 if ln in (80, 81) else 0.0))
    e["falls"] = ln <= 28 or 53 <= ln <= 61 or ln >= 82
    if ln <= 27 or 53 <= ln <= 61:
        e["fire"] = 1.0
    elif ln == 34:
        e["fire"] = [(0, 1.6), (dur, 3.4)]
    elif ln in (35, 36):
        e["fire"] = 2.8
    elif 28 <= ln <= 39:
        e["fire"] = 1.9 if ln >= 37 else 1.4
    elif 40 <= ln <= 52:
        e["fire"] = 1.5
    elif 62 <= ln <= 79:
        e["fire"] = 1.8
    elif ln == 80:
        e["fire"] = 1.6
    elif ln == 81:
        e["fire"] = [(0, 1.6), (dur, 0.6)]
    else:
        e["fire"] = 0.65
    e["roofburn"] = 35 <= ln <= 39
    if ln <= 27 or 53 <= ln <= 61:
        e["clouds"] = 1.0
    elif ln == 77:
        e["clouds"] = [(0, 0.15), (dur, 0.6)]
    elif ln == 78:
        e["clouds"] = [(0, 0.6), (dur, 1.0)]
    elif 79 <= ln <= 85:
        e["clouds"] = 1.0
    elif 86 <= ln <= 89:
        e["clouds"] = 0.7
    elif ln >= 90:
        e["clouds"] = 0.85
    else:
        e["clouds"] = 0.0
    e["storm"] = 1.0 if (59 <= ln <= 61 or 79 <= ln <= 85) else (0.6 if ln >= 90 else 0.0)
    e["rain"] = 1.0 if (ln == 8 or 59 <= ln <= 61 or 80 <= ln <= 85) else (0.35 if ln >= 91 else 0.0)
    e["redline"] = 1.0 if ln <= 84 else (0.0 if ln >= 86 else [(0, 1.0), (0.4, 1.0), (2.2, 0.0)])
    e["leaves"] = ln <= 79 and not (ln in (11, 12) or 53 <= ln <= 61)
    e["wscale"] = 0.82 if dry_era else 1.0      # 가뭄 동안 물 사람은 작고 흐려짐
    e["wfade"] = 0.6 if dry_era else 1.0
    e["lamps"] = 0.0 if ln == 6 else 1.0
    return e


# ------------------------------------------------------------------ 샷 목록
S = []


def shot(lines, cam=None, actors=None, off=0.0, nxt_off=None, warp=1.0, **kw):
    """cam: spline 제어점 목록이면 spline_cam 으로, 이미 (t, ...) 키 목록이면 그대로."""
    ln = lines[0]
    d = dur_of(lines[-1] if len(lines) > 1 else ln, off, nxt_off) if len(lines) == 1 else LS.get(lines[-1] + 1, TOTAL) - LS[ln]
    kw["lines"] = lines
    kw["off"] = off
    kw.setdefault("light", light_for(ln))
    env = env_for(ln, d)
    env.update(kw.pop("env", {}))
    kw["env"] = env
    kw["actors"] = actors or {}
    if cam and not isinstance(cam[0][0], (int, float)):
        cam = spline_cam(cam, d, warp)
    kw["cam"] = cam
    kw["_d"] = d
    S.append(kw)
    return d


def A(x, z, yaw, **kw):
    kw.update({"x": x, "z": z, "yaw": yaw})
    return kw


def Pth(keys, **kw):
    kw["path"] = keys
    return kw


def dl(ln):
    return LS.get(ln + 1, TOTAL) - LS[ln]


# 자주 쓰는 자리
BR = (0.0, 4.0, 0.0)             # 다리 한가운데 (붉은 선)
FPLAZA = (-60.0, 0.42, 0.0)      # 불 마을 광장 (화로)
WPLAZA = (60.0, 1.24, 0.0)       # 물 마을 광장 (분수)
MURAL_X = -8.85                  # 벽화 면 (x)
FIRE_BANK = [(-25.0, -10.0), (-26.6, -15.5), (-24.4, -20.5), (-28.4, -24.0), (-25.0, 10.5), (-26.6, 15.5), (-24.4, 20.5), (-28.4, 24.5)]
WATER_BANK = [(-x, z) for x, z in FIRE_BANK]
FN = ["F1", "F2", "F3", "F4", "F5", "F6", "F7", "F8"]
WN = ["W1", "W2", "W3", "W4", "W5", "W6", "W7", "W8"]


def bank_crowd(face_f="무표정", face_w="무표정", acts=None, smith=False):
    out = {}
    for i, (x, z) in enumerate(FIRE_BANK):
        n = "Smith" if (smith and i == 0) else FN[i]
        out[n] = A(x, z, 90 + (8 if z < 0 else -8), face=face_f, acts=list(acts or []))
    for i, (x, z) in enumerate(WATER_BANK):
        n = "Boatman" if (smith and i == 0) else WN[i]
        out[n] = A(x, z, -90 - (8 if z < 0 else -8), face=face_w, acts=list(acts or []))
    return out


# ================================================================== A. 두 마을 (오프닝)
# 1  이 세상에는 — 구름 위에서 강으로 내리꽂힘 (급접근)
shot((1,), [((0, 330, 150), (0, 0, -10), 62), ((0, 200, 100), (0, -2, -30), 58), ((0, 70, 55), (0, -2, -50), 54)], warp=1.3,
     fstop=11)
# 2  강 하나를 사이에 두고 — 수면 바로 위를 스치며 다리 밑을 통과
shot((2,), [((0, 32, 46), (0, -2, -20), 54), ((0, 2.0, 22), (0, -1.3, -40), 50, -4), ((0.4, -0.35, -8), (0, -1.0, -70), 48, 3)], warp=1.15,
     fstop=11)
# 3  불의 마을과 — 왼쪽으로 뱅크
shot((3,), [((0, 3, -18), (-8, 2, -70), 50, 0), ((-8, 10, -36), (-45, 10, -70), 50, -14), ((-16, 17, -46), (-60, 13, -78), 48, -18)],
     warp=1.2, fstop=11)
# 4  물의 마을이 있어 — 오른쪽으로 크게 선회
shot((4,), [((-14, 18, -48), (-30, 12, -80), 50, -10), ((4, 24, -58), (50, 10, -70), 52, 12), ((22, 20, -52), (75, 8, -60), 50, 20)],
     warp=1.3, fstop=11)
# 5  불 마을 사람들은 — 골목 끝에서 사람들 사이로 빨려 듦
crowd5 = {"F1": Pth([(0, -63.5, -55.0, 180), (1.0, -63.5, -58.0, 180)], face="기본 미소"),
          "F2": Pth([(0, -56.5, -53.0, 180), (1.0, -56.5, -55.8, 180)], face="활짝 웃음"),
          "F3": A(-64.4, -47.5, 150, face="기본 미소", acts=[("wave", "R", 0.2, 2)]),
          "F4": A(-55.6, -46.0, 210, face="뿌듯"),
          "F5": Pth([(0, -61.2, -41.0, 0), (1.0, -61.2, -38.0, 0)]),
          "F6": A(-58.6, -36.5, 180, face="기본 미소")}
shot((5,), [((-60, 22, -132), (-60, 6, -40), 50), ((-60, 9, -92), (-60, 4.6, -40), 46), ((-60, 4.9, -61.5), (-60, 4.3, -40), 42)],
     crowd5, warp=2.2, fstop=5.6)
# 6  밤에도 불을 켤 필요가 없어 — 밤 골목, 걷는 주민을 따라감 (가로등 꺼짐, 몸빛만)
p6 = [(0, -58.5, 37.0, 0), (dl(6), -58.5, 45.0, 0)]
crowd6 = {"F2": Pth(p6, face="기본 미소"),
          "F3": A(-64.2, 50.5, 120, face="활짝 웃음", acts=[("arm", "R", 45, 15, -1, 0.1, None, 20)]),
          "F4": A(-62.0, 53.4, -60, face="기본 미소"),
          "F5": Pth([(0, -63.4, 62.0, 180), (dl(6), -63.4, 55.5, 180)]),
          "FireKid2": A(-55.4, 56.0, 200, face="신남", acts=[("bounce", 0.4, 0.2, 3)])}
shot((6,), follow(lambda t: ((-53.2, 4.7, 44.5 + 5.0 * t), (-58.5, 4.1, 37.0 + 5.0 * t)), dl(6), 44), crowd6, fstop=4.0)
# 7  물 마을 사람들은 — 물 마을 입구 폭포(물 커튼)를 뚫고 선착장으로
crowd7 = {"W1": A(50.0, 3.0, -90, face="기본 미소"), "W2": A(53.2, -2.6, -100, face="활짝 웃음", acts=[("wave", "R", 0.3, 2)]),
          "W3": A(57.5, 2.2, -80, face="기본 미소"), "W4": A(62.0, -6.0, -70), "W5": A(64.5, 4.5, -120, face="기본 미소")}
shot((7,), [((33.5, 6.4, 0.8), (60, 5.2, 0), 48), ((42.5, 5.6, 0.5), (62, 4.8, -0.5), 45), ((47.5, 5.0, 0.3), (64, 4.5, -1), 42)], crowd7, warp=1.9,
     fstop=5.6)
# 8  비가 오면 춤을 춰 — 빗속에서 도는 물 사람들 둘레를 선회
dance = {}
for i, n in enumerate(["W1", "W2", "W3", "W4", "W6", "WaterKid1"]):
    a = math.radians(30 + i * 60)
    dance[n] = A(60 + 8.6 * math.sin(a), 8.6 * math.cos(a), i * 60, face="신남", spin=200 if i % 2 else -200,
                 acts=[("arms_up", 0.0), ("bounce", 0.35, 0.1, 3)])
shot((8,), orbit((60, 4.0, 0), 19.0, 9.0, -100, -55, dl(8), 46, look=(60, 3.2, 0)), dance, fstop=6.0)
# 9  그리고 규칙은 딱 하나야 — 높이서 다리로 하강
shot((9,), [((-40, 80, 90), (0, 4, 0), 50), ((-22, 40, 50), (0, 4, 0), 48), ((-12, 20, 28), (0, 4, 0), 46)], warp=1.4, fstop=8)
# 10  절대, 다리를 건너지 말 것 — 표지판 글씨까지 빨려 듦
shot((10,), [((25, 22, 30), (-34, 7.7, -7), 50), ((5, 13, 4), (-34, 7.7, -7), 46), ((-14, 9.8, -9.4), (-34, 7.7, -7.4), 42),
             ((-25.0, 8.5, -9.8), (-34, 7.6, -7.6), 40)], warp=2.0, fstop=8)
# 11  불과 물이 닿으면 — (옛 이야기) 붉은 선 양쪽의 불 발·물 발, 낮게 밀기
shot((11,), sat=0.75, cam=[((2.8, 7.9, 9.5), (0, 4.5, 0), 42), ((2.4, 7.5, 4.5), (0, 4.35, 0), 38), ((1.2, 4.8, 3.6), (0, 4.3, 0), 34)], exp=-0.9, bloom=0.15, actors=
     {"F1": A(-1.75, 0.0, 90, face="무표정"), "W1": A(1.75, 0.0, -90, face="무표정")}, warp=1.5, fstop=3.2)
# 12  둘 다 김이 돼서 사라지니까 — 하얀 김 속에서 위로 빠짐
shot((12,), exp=-0.5, bloom=0.2, cam=[((0.5, 6.5, 3.6), (0, 6, 0), 46), ((1.0, 16, 12), (0, 7, 0), 50), ((2, 34, 26), (0, 8, 0), 52)],
     actors={"F1": A(-1.75, 0.0, 90, face="놀람", show=(0, 0.18)), "W1": A(1.75, 0.0, -90, face="놀람", show=(0, 0.18))},
     warp=1.6, fstop=8, env={"steam": {"pos": (0, 4.0, 0), "h": [(0, 4.0), (0.5, 16.0), (dl(12), 24.0)], "w": [(0, 4.0), (0.5, 10.0), (dl(12), 13.0)],
                                       "dens": 12.0}})
# 13  그래서 백 년 동안 — 낙엽·이끼 쌓인 다리 위를 천천히 미끄러짐
shot((13,), [((-24, 5.6, 2.6), (-4, 4.6, 0), 44), ((-10, 5.1, 1.8), (6, 4.5, -0.5), 42)], warp=1.0, fstop=4.0)
# 14  아무도 이 다리를 건너지 않았어 — 강 위로 솟으며 양쪽 기슭을 한 화면에
shot((14,), [((0, 1.0, 34), (0, 1, -2), 52), ((0, 18, 52), (0, 1, -4), 54), ((0, 38, 72), (0, 0, -6), 54)], bank_crowd(), warp=1.2,
     fstop=8)

# ================================================================== B. 하루
# 15  근데 나는 좀 이상해 — 광장 상공에서 하루 얼굴로 급접근
H15 = (-55.5, -11.0, 195.0)
hh = head("Haru", H15[0], H15[1], H15[2])
shot((15,), [((-62, 70, -72), (-55.5, 3, -11), 54), ((-59, 24, -38), add(hh, (0, -0.8, 0)), 44), ((-57.1, 6.0, -17.4), hh, 28)],
     {"Haru": A(*H15, face="의심", acts=[("look", -4, 8, 0.4, 0.9)])}, warp=2.2, fstop=4.0)
# 16  나는 불 마을에 사는데 — 불 마을 사람들 사이를 걷는 하루, 옆에서 따라감
d16 = dl(16)
p16 = [(0, -60.0, -21.0, 180), (d16, -60.0, -28.0, 180)]
shot((16,), follow(lambda t: ((-54.2, 5.0, -24.0 - 7.0 * t / d16), (-60, 4.9, -21.0 - 7.0 * t / d16)), d16, 46),
     {"Haru": Pth(p16, face="기본 미소"),
      "F1": Pth([(0, -64.2, -36.0, 0), (d16, -64.2, -29.0, 0)], face="기본 미소"),
      "F2": A(-65.6, -24.0, 90, face="무표정"), "F3": A(-57.0, -36.5, 200, face="기본 미소"),
      "F6": A(-63.4, -16.5, 150, face="활짝 웃음")}, fstop=4.0)
# 17  몸이 빛나지 않아 — 하루가 자기 손을 봄, 손 클로즈업으로 밀기
shot((17,), [((-57.4, 6.4, -36.4), (-60, 3.9, -31.4), 40), ((-59.4, 4.7, -33.9), (-60, 3.85, -31.4), 36)],
     {"Haru": A(-60.0, -30.0, 180, face="생각 중", acts=[("arm", "L", 62, 0, -1, 0.1, None, 30), ("arm", "R", 62, 0, -1, 0.1, None, 30),
                                                      ("look", -22, 0, -1, 0)]),
      "F2": A(-65.0, -37.0, 160, face="기본 미소"), "F3": A(-55.0, -39.0, 210, face="활짝 웃음")}, warp=1.6, fstop=2.8)
# 18  물 마을 애들처럼 — 강 건너 투명한 아이들에게 휙 넘어감
kids18 = {"WaterKid1": A(27.0, 9.0, -90, face="기본 미소"), "WaterKid2": A(29.6, 13.0, -110, face="활짝 웃음", acts=[("wave", "R", 0.2, 2)]),
          "WaterKid3": A(25.6, 16.6, -70, face="기본 미소"), "W2": A(31.0, 18.5, -100, face="기본 미소")}
shot((18,), [((-28, 9, 16), (20, 2, 12), 50), ((0, 8, 15), (27, 2, 12), 46), ((17.5, 4.8, 13.2), (27.5, 2.2, 12.5), 40)], kids18,
     warp=1.4, fstop=5.6)
# 19  투명하지도 않아 — 강 돌계단 위 하루, 수면에 비친 모습으로 내려감
shot((19,), [((-11, 5.0, 12.5), (-20.5, 1.8, 10.5), 44), ((-14.6, -1.05, 11.6), (-20.0, 0.2, 10.5), 46)],
     {"Haru": A(-20.5, 10.5, 90, face="생각 중", acts=[("look", -18, 0, -1, 0)])}, warp=1.3, fstop=5.6)
# 20  내 이름은 하루야 — 멀리 물 마을 쪽에서 하루 정면으로 빨려 들어감 (손 흔듦)
H20 = (-44.0, 7.0, 90.0)
hh = head("Haru", *H20)
shot((20,), [((70, 30, 14), hh, 50), ((10, 12, 9), hh, 44), ((-30, 7.4, 7.6), hh, 36), ((-37.8, 5.6, 7.3), hh, 32)],
     {"Haru": A(*H20, face="기본 미소", acts=[("wave", "R", 0.15, 2)])}, warp=2.4, fstop=4.0)
# 21  불도 물도 아닌 아이 — 하루 주위 반 바퀴 (끝: 왼쪽 불 마을, 오른쪽 강·물 마을)
H21 = (-44.0, 2.0, 0.0)
hh = head("Haru", *H21)
shot((21,), orbit(add(hh, (0, 0, 0)), 6.2, 5.8, 165, -8, dl(21), 40, look=add(hh, (0, -0.4, 0)), warp=1.4),
     {"Haru": A(*H21, face="기본 미소", acts=[("look", 0, -10, 0.2, 0.8)])}, fstop=3.2)
# 22  불 마을 애들은 날 — 손가락질하는 불꽃 머리 아이들 사이로 밀기
point = [("arm", "R", 85, 0, 0.0, 0.25)]
shot((22,), [((-60, 5.5, -6.5), (-60, 3.6, -24), 44), ((-60, 3.4, -14.2), (-60, 4.4, -24), 38)],
     {"Haru": A(-60.0, -24.0, 0, face="실망"),
      "FireKid1": A(-62.3, -17.0, 175, face="장난기", acts=point + [("bounce", 0.25, 0.3, 2)]),
      "FireKid2": A(-57.7, -17.2, 185, face="폭소", acts=point),
      "FireKid3": A(-65.0, -19.0, 160, face="장난기", acts=[("arm", "R", 80, 10, 0.1, 0.25)])}, warp=1.3, fstop=3.5)
# 23  '꺼진 아이'라고 불러 — 하루 머리에 바람을 후 부는 아이, 웃는 얼굴로 급접근
hk = head("FireKid1", -60.0, -21.4, 180)
shot((23,), [((-54, 15, -46), hk, 46), ((-53.5, 6.0, -28.5), hk, 36), ((-56.1, 3.9, -24.2), hk, 30)],
     {"Haru": A(-60.0, -24.6, 0, face="짜증"),
      "FireKid1": A(-60.0, -21.4, 180, face="장난기", acts=[("lean", 14, 0.0, 0.3), ("look", 12, 0, 0, 0.3),
                                                         ("expr", [(0, "장난기"), (0.55, "폭소")])]),
      "FireKid2": A(-63.6, -19.0, 150, face="폭소")}, warp=2.2, fstop=2.8)
# 24  물 마을 애들은 강 건너에서 날 보고 웃었어 — 강 건너편으로 휙, 물방울 튀기며 웃는 아이들
kids24 = {"WaterKid1": A(25.5, -9.4, -90, face="폭소", acts=[("bounce", 0.35, 0.2, 4)]),
          "WaterKid2": A(28.4, -12.8, -110, face="폭소", acts=[("arms_up", 0.4)]),
          "WaterKid3": A(25.0, -16.0, -75, face="폭소", acts=[("bounce", 0.3, 0.6, 4)])}
shot((24,), [((-28, 14, -2), (20, 2, -12), 50), ((-4, 12, -8), (26, 2, -12), 48), ((10, 8, -16), (26, 2.3, -12.6), 44),
             ((18.2, 4.3, -14.5), (26.2, 2.4, -12.6), 40)], kids24, warp=1.2, fstop=5.0,
     env={"splash": [(25.5, 0, -9.4), (28.4, 0, -12.8), (25.0, 0, -16.0)]})
# 25  엄마 아빠는 — 하루 방, 빈 액자 두 개로 밀기
FR = (-45.7, 5.4, -29.8)
shot((25,), [((-42.2, 6.5, -38.8), FR, 52), ((-45.3, 5.6, -34.4), FR, 46)], {}, warp=1.4, fstop=4.0, light="day", exp=1.1, env={"room": True})
# 26  내가 아기였을 때 사라졌대 — 액자 안으로 급접근 (흐릿한 주황·파랑 실루엣)
shot((26,), [((-41.6, 7.2, -39.4), FR, 52), ((-44.6, 6.0, -35.2), FR, 50), ((-45.7, 5.45, -33.25), FR, 50)], {}, warp=2.0, fstop=4.0, exp=1.1,
     env={"room": True})
# 27  아무도 어디로 갔는지 말해주지 않았어 — 창밖 다리를 보는 하루 뒷모습, 창밖으로 빠지며 마을 전경
shot((27,), exp=0.5, cam=[((-47.6, 6.0, -34.3), (-40.3, 5.3, -35), 46), ((-43.0, 5.4, -34.6), (-30, 5.8, -30), 44),
             ((-38.4, 5.6, -34.9), (-10, 6, -18), 46), ((-24, 15, -30), (0, 4, -2), 52)],
     actors={"Haru": A(-42.4, -36.7, 90, face="슬픔", acts=[("look", -5, 20, 0.0, 0.5)])}, warp=1.15, fstop=5.6, env={"room": True})

# ================================================================== C. 균형이 깨지다
SUN_LOOK = (10 - 0.3 * 120, 40 + 0.55 * 120, 60 - 0.8 * 120)
# 28  그해 여름 — 이글거리는 태양에서 아래로
shot((28,), [((10, 40, 60), SUN_LOOK, 54), ((9, 36, 54), (6, 30, -20), 52), ((8, 32, 48), (0, 4, 0), 50)], warp=1.1, fstop=11)
# 29  비가 멈췄어 — 갈라진 땅 틈으로 급접근
shot((29,), [((60, 40, 70), (26, 0, 22), 50), ((32, 9, 30), (26, 0, 22), 44), ((27.6, 2.7, 24.6), (26, 0, 22), 40)], warp=2.2, fstop=4.0)
# 30  강물이 줄어들기 시작했어 — 강을 따라 낮게 (수위가 내려가며 바닥 돌이 드러남)
shot((30,), [((-2, 1.2, 70), (0, -5, 0), 50), ((0, 0.4, 48), (0, -6, -10), 48, 4), ((2, -0.6, 24), (0, -6.5, -20), 46, -3)], warp=1.0,
     fstop=8)
# 31  물 마을 사람들은 — 작아지고 흐려진 사람들, 선착장으로 급접근
crowd31 = {"W1": A(48.0, 2.6, -90, face="슬픔"), "W2": A(52.0, -2.2, -100, face="겁먹음"), "W3": A(55.0, 5.2, -80, face="슬픔"),
           "W5": A(60.5, -8.5, -60, face="울먹"), "Boatman": A(62.0, 5.5, -120, face="슬픔")}
shot((31,), [((5, 18, 8), (50, 2, 0), 50), ((28, 8, 2), (52, 2.4, 0), 44), ((45.5, 4.4, 1.0), (54, 2.6, 0), 40)], crowd31, warp=2.0,
     fstop=5.0)
# 32  하루하루 작아졌어 — 물 아이가 물웅덩이 크기로 쪼그라듦 (겁먹음)
shot((32,), [((42.5, 4.4, 2.6), (50, 2.5, -1), 40), ((46.0, 2.7, 0.3), (50, 1.9, -1), 34)],
     {"WaterKid1": A(50.0, -1.0, -90, face="겁먹음", scale=[(0, 0.75), (0.15, 0.75), (dl(32), 0.36)], acts=[("shake", 8, 0.2, 0.8)])},
     warp=1.3, fstop=3.2)
# 33  불 마을은 반대였어 — 강 건너 불 마을로 빠르게
shot((33,), [((40, 14, 18), (20, 6, 0), 50), ((10, 16, 8), (-40, 8, -20), 50, -10), ((-22, 14, -6), (-60, 9, -30), 48, -6)], warp=1.3,
     fstop=11)
# 34  불이 너무 커져서 — 굴뚝 불꽃이 기둥처럼, 불기둥 따라 위로
fl34 = min(FLAMES, key=lambda p: math.hypot(p[0] + 46.3, p[2] + 52))
shot((34,), [((fl34[0] + 9, fl34[1] - 1, fl34[2] + 6), add(fl34, (0, 1, 0)), 46), ((fl34[0] + 10, fl34[1] + 9, fl34[2] + 8), add(fl34, (0, 7, 0)), 48),
             ((fl34[0] + 11, fl34[1] + 20, fl34[2] + 10), add(fl34, (0, 16, 0)), 50)], warp=1.1, fstop=8)
# 35  지붕이 하나씩 타들어 갔어 — 불타는 지붕 위를 질주 (길에는 허둥대는 사람들)
run35 = {"F1": Pth([(0, -62.0, -64.0, 180), (dl(35), -62.0, -73.0, 180)], face="비명", acts=[("arms_up", 0.0)]),
         "F2": Pth([(0, -57.5, -80.0, 0), (dl(35), -57.5, -71.0, 0)], face="겁먹음"),
         "F3": Pth([(0, -64.5, -92.0, 180), (dl(35), -64.5, -100.0, 180)], face="당황", acts=[("arms_up", 0.0)]),
         "Smith": Pth([(0, -56.0, -100.0, 0), (dl(35), -56.0, -92.0, 0)], face="화남")}
shot((35,), exp=-0.6, bloom=0.2, cam=[((-36, 28, -132), (-46, 12, -95), 50), ((-38, 24, -100), (-47, 11, -60), 48, 6), ((-40, 22, -72), (-47, 10, -35), 46, 0)],
     actors=run35, warp=1.1, fstop=11)
# 36  물이 있는 곳은 강 건너뿐인데... — 불길 뒤로 빠지며 강·물 마을까지
shot((36,), exp=-0.6, bloom=0.2, cam=[((-56, 20, -56), (40, 6, -30), 46), ((-70, 28, -62), (30, 5, -25), 48), ((-86, 40, -68), (20, 4, -20), 50),
             ((-98, 50, -72), (15, 3, -18), 52)], warp=1.0, fstop=11)
# 37  어른들은 서로를 탓했어 — 다리 양끝에서 소리치는 어른들, 높이서 선회
shout = [("arm", "R", 80, 10, 0.0, 0.2), ("jerk", 0.3, 0.8), ("jerk", 0.9, 0.8)]
adults37 = {"Smith": A(-43.5, -2.5, 90, face="화남", acts=shout), "F1": A(-44.0, 2.6, 90, face="화남", acts=[("arms_up", 0.1)]),
            "F3": A(-47.2, -5.0, 80, face="짜증"), "F4": A(-47.6, 4.6, 100, face="화남", acts=shout),
            "Boatman": A(40.5, -2.5, -90, face="화남", acts=shout), "W1": A(41.0, 2.6, -90, face="화남", acts=[("arms_up", 0.2)]),
            "W3": A(44.2, -3.8, -80, face="짜증"), "W6": A(44.6, 3.8, -100, face="화남", acts=shout)}
shot((37,), orbit((0, 4, 0), 36.0, 26.0, -28, 26, dl(37), 50, look=(0, 3, 0)), adults37, fstop=11)
# 38  너희가 비를 훔쳤다고 — 불 대장장이 얼굴로 급접근 (화남, 삿대질)
hs = head("Smith", -43.5, -2.5, 90)
shot((38,), [((-5, 16, 14), hs, 46), ((-30, 8.6, 1.0), hs, 38), ((-37.3, 6.3, -1.6), hs, 30)], adults37, warp=2.3, fstop=3.5)
# 39  너희가 불을 키웠다고 — 물 뱃사공 할아버지 얼굴로 급접근
hb = head("Boatman", 40.5, -2.5, -90)
shot((39,), [((5, 16, 14), hb, 46), ((28, 9.2, 1.0), hb, 38), ((34.6, 7.0, -1.6), hb, 30)], adults37, warp=2.3, fstop=3.5)

# ================================================================== D. 다리 아래의 벽화
# 40  그날 밤 — 말라버린 강바닥, 달빛 아래 하강
shot((40,), [((40, 45, 50), (0, -8, 0), 52), ((18, 14, 24), (0, -8, -4), 48)], warp=1.3, fstop=11, exp=0.9)
# 41  강이 너무 말라서 — 등불 든 하루가 돌계단으로 강바닥에 내려감 (뒤에서 추적)
d41 = dl(41)
p41 = [(0, -23.6, 10.5, 90), (d41, -16.3, 10.5, 90)]


def _cam41(t):
    x, z = path_xz(p41, t)
    return (x - 7.0, ground_y(x, z) + 7.0 - 0.2 * t, z + 2.8), (x + 3.5, ground_y(x, z) + 3.0, z)


shot((41,), follow(_cam41, d41, 46), {"Haru": Pth(p41, face="결심", lantern=True, acts=[("arm", "R", 55, 0, -1, 0.1)])}, fstop=4.0, exp=0.9)
# 42  처음으로 다리 밑이 보였어 — 다리 밑 어둠 속으로 급접근
shot((42,), [((8, 6, 40), (-9, -4, 0), 50), ((3, -2.4, 14), (-9, -4.2, 0), 46), ((1.6, -4.0, 4.6), (-9, -4.4, 0), 44)], warp=2.0, exp=1.0,
     fstop=5.6)
# 43~51 : 하루는 벽화 앞에 서서 등불을 들고 있음 (화면 밖이어도 빛을 줌)
HM = (-3.0, -5.6, -70.0)        # 벽화 오른쪽 끝 바깥: 카메라→벽화 시선을 가리지 않음
haru_m = {"Haru": A(*HM, y=-8.0, face="놀람", lantern=True, acts=[("arm", "R", 72, 0, -1, 0.1)])}
haru_m2 = {"Haru": A(*HM, y=-8.0, face="생각 중", lantern=True, acts=[("arm", "R", 72, 0, -1, 0.1), ("look", 6, 0, -1, 0)])}
MC = (MURAL_X, -4.3, 0.0)
# 43  거기엔 그림이 있었어 — 등불에 드러난 벽화 전체로 밀기
shot((43,), [((5.6, -3.0, 6.0), MC, 50), ((1.8, -3.6, 3.0), MC, 46)], haru_m, warp=1.3, fstop=5.6)
# 44  불 사람과 물 사람이 — 벽화를 따라 옆으로
shot((44,), [((-2.6, -3.9, 2.6), (MURAL_X, -3.9, 1.6), 40), ((-2.8, -3.9, -1.4), (MURAL_X, -3.9, -0.6), 40)], haru_m2, warp=1.0,
     fstop=5.6)
# 45  다리 위에서 손을 잡고 있었어 — 맞잡은 손으로 급접근
HANDS = (MURAL_X, -3.9, 0.0)
shot((45,), [((-0.5, -2.8, 3.4), HANDS, 46), ((-5.5, -3.6, 1.0), HANDS, 36), ((-7.25, -3.86, 0.24), HANDS, 30)], haru_m2, warp=2.0,
     fstop=5.6)
# 46  둘이 닿은 자리에서 — 그림 속 김을 따라 위로
shot((46,), [((-6.3, -3.95, 0.25), (MURAL_X, -3.75, 0.0), 38), ((-6.7, -2.9, 0.0), (MURAL_X, -2.85, 0.05), 34)], haru_m2, warp=1.0,
     fstop=5.6)
# 47  김이 올라갔고 — 상승 계속 (김이 구름이 됨)
shot((47,), [((-6.5, -3.0, 0.0), (MURAL_X, -2.9, 0.05), 38), ((-6.3, -2.25, -0.1), (MURAL_X, -1.95, 0.0), 42)], haru_m2, warp=1.0,
     fstop=5.6)
# 48  그 김은 구름이 돼서 — 구름과 양쪽 마을로 내리는 비를 따라 옆으로
shot((48,), [((-5.4, -2.15, 2.3), (MURAL_X, -2.4, 2.0), 42), ((-5.4, -2.15, -2.3), (MURAL_X, -2.4, -2.0), 42)], haru_m2, warp=1.0,
     fstop=5.6)
# 49  두 마을에 비를 내렸어 — 아래로 (불꽃이 잦아든 마을·차오르는 강)
shot((49,), [((-1.6, -2.3, 0.3), (MURAL_X, -2.8, 0.0), 56), ((-1.5, -5.1, 0.2), (MURAL_X, -5.3, 0.0), 56)], haru_m2, warp=1.0,
     fstop=5.6)
# 50  그리고 그 아래에 — 맨 아래 작은 그림으로 급접근
BABY = (MURAL_X, -6.65, 0.0)
shot((50,), [((-1.0, -4.0, 1.5), BABY, 50), ((-4.4, -5.9, 0.6), BABY, 40), ((-6.0, -6.42, 0.3), BABY, 34)], haru_m2, warp=2.0,
     fstop=5.6)
# 51  아기 하나가 그려져 있었어 — 하얀 아기·노란 신발 클로즈업
shot((51,), [((-6.4, -6.55, 0.22), BABY, 32), ((-7.3, -6.6, 0.06), BABY, 28)], haru_m2, warp=1.2, fstop=5.6)
# 52  빛나지도, 투명하지도 않은 — 그림에서 하루 눈으로 급접근 (충격)
hh = head("Haru", HM[0], HM[1], HM[2], y0=-8.0)
shot((52,), [((-7.4, -6.2, -1.2), hh, 44), ((-6.4, -3.4, -3.4), hh, 32), ((-5.6, -2.95, -4.65), hh, 28)],
     {"Haru": A(*HM, y=-8.0, face="충격", lantern=True, acts=[("arm", "R", 30, 0, -1, 0.1), ("jerk", 0.25, 1.0)])}, warp=2.0, fstop=2.8)

# ================================================================== E. 진실 (회상: 채도 낮춤)
# 53  우리 엄마는 물 사람이었고 — 회상 속 다리로 하강, 동쪽에서 걸어오는 엄마
shot((53,), [((40, 40, 30), (8, 5, 0), 50), ((22, 18, 16), (9, 5.5, 0.5), 44), ((14.5, 9.4, 9.0), (9.5, 6.4, 0.5), 38)],
     {"Mom": Pth([(0, 14.0, 0.5, -90), (dl(53), 7.5, 0.5, -90)], face="기본 미소")}, warp=1.4, fstop=5.6)
# 54  아빠는 불 사람이었어 — 서쪽에서 걸어오는 아빠 둘레를 선회
d54 = dl(54)
shot((54,), orbit((-10.5, 8.6, -0.5), 9.0, 7.6, 170, 105, d54, 42, look=(-10.0, 7.6, -0.5), warp=1.2),
     {"Dad": Pth([(0, -14.0, -0.5, 90), (d54, -7.5, -0.5, 90)], face="기본 미소")}, fstop=4.0)
# 55  둘은 규칙을 어기고 — 붉은 선 앞에서 마주 선 두 사람, 선 쪽으로 밀기
pair = {"Dad": A(-2.0, 0.0, 90, face="결심"), "Mom": A(2.0, 0.0, -90, face="결심")}
shot((55,), [((3.0, 11.0, 15.0), (0, 5.8, 0), 46), ((2.9, 8.6, 10.0), (0, 5.8, 0), 44), ((2.8, 7.6, 7.6), (0, 5.7, 0), 44)], pair, warp=1.5, fstop=4.0)
# 56  다리 위에서 만났어 — 두 손이 닿음, 손으로 급접근
pair56 = {"Dad": A(-2.0, 0.0, 90, face="감동", acts=[("arm", "R", 80, 0, 0.0, 0.3, None, 14)]),
          "Mom": A(2.0, 0.0, -90, face="감동", acts=[("arm", "L", 80, 0, 0.0, 0.3, None, 14)])}
shot((56,), [((3, 12, 14), (0, 7.8, 0.9), 44), ((1.6, 9.8, 8.6), (0, 7.7, 0.9), 42), ((1.2, 9.3, 6.8), (0, 7.7, 0.9), 40)], pair56,
     warp=2.0, fstop=11, sat=0.6)
# 57  사람들은 둘이 사라졌다고 했지만 — 하얀 김이 확, 김에서 위로 급후퇴
pair57 = {k: dict(v, show=(0, 0.22)) for k, v in pair56.items()}
shot((57,), [((0.5, 8.6, 4.6), (0, 7, 0.5), 44), ((1.5, 22, 18), (0, 10, 0), 50), ((2, 40, 30), (0, 12, 0), 52)], pair57, warp=1.6,
     fstop=8, env={"steam": {"pos": (0, 4.0, 0.5), "h": [(0, 5.0), (0.6, 20.0), (dl(57), 32.0)], "w": [(0, 4.0), (0.6, 11.0), (dl(57), 14.0)], "dens": 12.0}})
# 58  사라진 게 아니었어 — 김이 하늘로, 상승
shot((58,), [((6, 40, 24), (0, 50, 0), 50), ((6, 70, 28), (0, 90, -4), 52), ((6, 92, 30), (0, 115, -10), 54)], warp=1.0, fstop=11,
     env={"steam": {"pos": (0, 4.0, 0.5), "h": [(0, 60.0), (dl(58), 110.0)], "w": [(0, 9.0), (dl(58), 12.0)], "dens": 4.0}})
# 59  비가 된 거였어 — 구름에서 빗속을 뚫고 하강
shot((59,), [((0, 176, 32), (0, 0, -20), 56), ((0, 92, 38), (0, 0, -15), 54), ((0, 46, 40), (0, 4, -5), 50)], warp=1.2, fstop=11)
# 60  그 뒤로 내가 크는 동안 내린 비는 — 비 내리는 두 마을 위를 질주
shot((60,), [((-110, 34, -60), (-40, 10, -30), 52), ((-50, 30, -40), (20, 8, -20), 52, 8), ((10, 28, -30), (70, 8, -10), 50, 10),
             ((60, 30, -20), (110, 8, 0), 50, 0)], warp=1.0, fstop=11)
# 61  전부 그날의 비였던 거야 — 비에 젖은 다리 붉은 선으로 급접근
shot((61,), [((18, 22, 26), (0, 4.1, 0), 46), ((6, 9, 9), (0, 4.1, 0), 38), ((2.2, 5.7, 3.0), (0, 4.1, 0), 36)], warp=2.2, fstop=6.0,
     sat=0.9, exp=-0.2)
# 62  그리고 그 비가 — 현재, 마른 하늘로 상승
shot((62,), [((-4, 7, 14), (0, 4, 0), 56), ((-5, 15, 18), (-12, 30, -30), 58), ((-6, 24, 22), (-42, 90, -74), 60)], warp=1.2, fstop=11,
     fogmul=0.35)
# 63  이번 여름에 다 떨어진 거야 — 마지막 빗방울을 따라 강바닥까지
d63 = dl(63)


def _drop_y(t):
    u = min(t / (d63 - 0.18), 1.0)
    return 24.0 - 31.9 * u ** 1.25


def _cam63(t):
    y = _drop_y(t)
    return (3.0 + 2.0, y + 1.2 + 0.5 * (1 - t / d63), 14.0 + 4.6), (3.0, y - 0.6, 14.0)


shot((63,), follow(_cam63, d63, 40), {}, fstop=4.0, env={"drop": {"x": 3.0, "z": 14.0, "y": [(i * d63 / 20, _drop_y(i * d63 / 20)) for i in range(21)],
                                                                  "hit": d63 - 0.18}})

# ================================================================== F. 다리를 건너다
# 64  나는 다리로 뛰어 올라갔어 — 계단을 뛰어 다리 위로, 뒤에서 빠르게 추적
d64 = dl(64)
p64 = [(0, -47.0, 0.0, 90), (0.5, -40.6, 0.0, 90), (1.15, -32.0, 0.0, 90), (d64, -25.0, 0.0, 90)]


def _cam64(t):
    x, z = path_xz(p64, t)
    gy = ground_y(x, z)
    return (x - 6.6, gy + 4.0, z + 1.6), (x + 4.0, gy + 3.4, z)


shot((64,), follow(_cam64, d64, 48), {"Haru": Pth(p64, face="결심")}, fstop=4.0)
# 65  모두가 소리쳤어 — 양쪽 기슭 사람들(놀람), 마른 강바닥에서 솟아오름
c65 = bank_crowd("놀람", "놀람", acts=[("jerk", 0.1, 1.0), ("arms_up", 0.3)], smith=True)
c65["Haru"] = Pth([(0, -20.0, 0.0, 90), (dl(65), -14.0, 0.0, 90)], face="결심")
shot((65,), [((0, -3, 30), (0, 2, 0), 52), ((0, 14, 48), (0, 2, -2), 54), ((0, 26, 62), (0, 2, -4), 54)], c65, warp=1.4, fstop=8)
# 66  멈춰! 사라질 거야! — 대장장이 얼굴(앞 절반), 뱃사공 얼굴(뒤 절반) 두 컷
HALF = 0.77
c66 = bank_crowd("비명", "비명", acts=[("arms_up", 0.0)], smith=True)
hs = head("Smith", *FIRE_BANK[0], 82)
c66["Smith"] = A(FIRE_BANK[0][0], FIRE_BANK[0][1], 82, face="비명", acts=[("arm", "R", 80, 20, 0.0, 0.15), ("jerk", 0.1, 1.2)])
shot((66,), [((6, 9, -22), hs, 44), ((-12, 6.6, -12), hs, 36), ((-19.3, 5.8, -9.6), hs, 30)], c66, nxt_off=HALF, warp=2.3, fstop=3.5)
hb = head("Boatman", *WATER_BANK[0], -82)
c66b = dict(c66)
c66b["Boatman"] = A(WATER_BANK[0][0], WATER_BANK[0][1], -82, face="비명", acts=[("arm", "L", 80, 20, 0.0, 0.15), ("jerk", 0.1, 1.2)])
shot((66,), [((-6, 9, -22), hb, 44), ((12, 6.8, -12), hb, 36), ((19.3, 6.0, -9.6), hb, 30)], c66b, off=HALF, warp=2.3, fstop=3.5)
# 67  나는 붉은 선을 넘었어 — 노란 신발이 붉은 선을 밟음, 발로 낮게 밀기
shot((67,), [((3.6, 6.2, 4.8), (0, 4.4, 0), 46), ((1.4, 5.0, 3.6), (0.2, 4.4, 0), 40)],
     {"Haru": Pth([(0, -1.7, 0.0, 90), (dl(67), 0.9, 0.0, 90)], face="결심")}, warp=1.4, fstop=3.2)
# 68  아무 일도 일어나지 않았어 — 정적, 하루 주위 선회
hh = head("Haru", 0.9, 0.0, 90)
shot((68,), orbit((0.9, 0, 0.0), 7.5, 8.3, 30, 140, dl(68), 42, look=add(hh, (0, -1.0, 0))),
     {"Haru": A(0.9, 0.0, 90, face="무표정", acts=[("look", 0, -25, 0.2, 0.7), ("look", 0, 25, 0.8, 1.3), ("expr", [(0, "무표정"), (0.9, "놀람")])])}, fstop=5.0)
# 69  뜨겁지도, 차갑지도 않았어 — 하루가 자기 손을 내려다봄, 손으로 밀기
shot((69,), [((6.8, 9.6, 3.6), (2.3, 7.3, 0), 42), ((4.7, 8.0, 1.2), (2.3, 7.35, 0), 34)],
     {"Haru": A(0.9, 0.0, 90, face="놀람", acts=[("arm", "L", 58, 0, -1, 0.1, None, 10), ("arm", "R", 58, 0, -1, 0.1, None, 10),
                                               ("look", -20, 0, -1, 0)])}, warp=1.4, fstop=3.2)
# 70  나는 불도 물도 아니니까 — 멀리서 하루 얼굴로 급접근 (결심)
hh = head("Haru", 0.9, 0.0, 90)
shot((70,), [((60, 26, 14), hh, 46), ((20, 12, 4), hh, 38), ((6.6, 9.4, 0.8), hh, 30)], {"Haru": A(0.9, 0.0, 90, face="결심")}, warp=2.4,
     fstop=3.5)
# 71~76 : 하루는 붉은 선 위에서 -z 쪽(북)을 보고 섬. 왼손 = 서쪽(불), 오른손 = 동쪽(물)
spread = [("arm", "L", 0, 85, 0.1, 0.45), ("arm", "R", 0, 85, 0.1, 0.45)]
# 71  나는 양쪽으로 손을 뻗었어 — 등 뒤에서 다리 전체가 보일 때까지 후퇴
shot((71,), [((0.6, 9.3, 6.2), (0, 8.3, 0), 36), ((2, 16, 22), (0, 6, 0), 46), ((4, 32, 66), (0, 4, -2), 54)],
     {"Haru": A(0.0, 0.0, 180, face="결심", acts=spread)}, warp=1.4, fstop=8)
TRIO = hand_chain(["FireKid1", "Haru", "WaterKid1"], 0.0, 180, 4.0, 14.0)    # 손 높이를 맞춘 자리·각도 (자동 계산)
FKX, FKR = TRIO["FireKid1"][0], TRIO["FireKid1"][2]
WKX, WKL = TRIO["WaterKid1"][0], TRIO["WaterKid1"][1]
HL, HR = TRIO["Haru"][1], TRIO["Haru"][2]
# 72  왼쪽엔 불 마을 아이 — 머뭇거리며 다가와 하루 왼손을 잡음
d72 = dl(72)
shot((72,), [((-9.5, 11.5, 14.5), (-2.0, 5.8, 0), 46), ((-7.2, 10.2, 10.5), (-2.2, 5.6, 0), 42)],
     {"Haru": A(0.0, 0.0, 180, face="기본 미소", acts=[("arm", "L", 0, 85, -1, 0.1, 0.7), ("arm", "L", 0, HL, 0.7, 0.4), ("arm", "R", 0, 85, -1, 0.1)]),
      "FireKid1": Pth([(0, FKX - 4.0, 0.6, 90), (0.85, FKX - 0.1, 0.12, 90), (d72, FKX, 0.12, 180)], face="당황",
                      acts=[("arm", "R", 0, FKR, 0.8, 0.35), ("expr", [(0, "당황"), (0.95, "기본 미소")])])}, warp=1.2, fstop=4.0)
# 73  오른쪽엔 물 마을 아이 — 물방울 머리 아이가 하루 오른손을 잡음
d73 = dl(73)
kid_f = A(FKX, 0.12, 180, face="기본 미소", acts=[("arm", "R", 0, FKR, -1, 0.1)])
shot((73,), [((9.5, 11.5, 14.5), (2.0, 5.8, 0), 46), ((7.2, 10.2, 10.5), (2.2, 5.6, 0), 42)],
     {"Haru": A(0.0, 0.0, 180, face="기본 미소", acts=[("arm", "L", 0, HL, -1, 0.1), ("arm", "R", 0, 85, -1, 0.1, 0.7), ("arm", "R", 0, HR, 0.7, 0.4)]),
      "FireKid1": kid_f,
      "WaterKid1": Pth([(0, WKX + 4.0, 0.6, -90), (0.85, WKX + 0.1, 0.12, -90), (d73, WKX, 0.12, 180)], face="당황",
                       acts=[("arm", "L", 0, WKL, 0.8, 0.35), ("expr", [(0, "당황"), (0.95, "기본 미소")])])}, warp=1.2, fstop=4.0)
trio = {"Haru": A(0.0, 0.0, 180, face="결심", acts=[("arm", "L", 0, HL, -1, 0.1), ("arm", "R", 0, HR, -1, 0.1)]),
        "FireKid1": kid_f, "WaterKid1": A(WKX, 0.12, 180, face="기본 미소", acts=[("arm", "L", 0, WKL, -1, 0.1)])}
# 74  둘은 직접 닿지 않았지만 — 손잡은 세 사람 둘레를 선회 (뒤 -> 옆 -> 앞)
shot((74,), orbit((0, 6.0, 0), 10.5, 15.5, 18, 160, dl(74), 44, look=(0, 6.2, 0), warp=1.2), trio, fstop=5.6)   # 높이서 내려다봐 아이가 하루를 가리지 않음
# 75  내 몸을 지나서 — 하루 팔을 따라 흐르는 주황·파랑 빛, 가슴으로 급접근
ch = chest("Haru", 0.0, 0.0, 180)
shot((75,), [((2, 18, -40), ch, 46), ((0.6, 9.0, -10), ch, 38), ((0.1, 7.7, -3.7), ch, 34)], trio, warp=2.4, fstop=3.5,
     env={"flow": [(0.0, dl(75))]})
# 76  따뜻함과 차가움이 만났어 — 가슴에서 하얀 김이 피어남, 상승 시작
shot((76,), [((0.1, 7.8, -4.3), ch, 36), ((0.6, 10.5, -6.6), (0, 9, 0), 42), ((1.2, 16, -9.2), (0, 13, 0), 48)], trio, warp=1.0,
     fstop=5.6, env={"flow": [(0.0, 0.6)], "steam": {"pos": (0, 7.0, 0.6), "h": [(0, 1.0), (dl(76), 14.0)], "w": [(0, 1.2), (dl(76), 4.0)],
                                                     "dens": 5.0}})

# ================================================================== G. 비
# 77  하얀 김이 하늘로 올라갔어 — 김 기둥 따라 하늘 높이
shot((77,), [((4, 16, -14), (0, 24, 0), 48), ((6, 60, -26), (0, 75, 0), 52), ((8, 125, -40), (0, 140, 0), 54)], trio, warp=1.1, fstop=11,
     env={"steam": {"pos": (0, 7.0, 0.6), "h": [(0, 20.0), (dl(77), 140.0)], "w": [(0, 4.5), (dl(77), 14.0)], "dens": 4.0}})
# 78  구름이 생기고 — 생겨나는 구름 사이로
shot((78,), env={"steam": {"pos": (0, 7.0, 0.6), "h": 150.0, "w": 16.0, "dens": 4.0}}, cam=[((-30, 150, 40), (20, 152, 75), 54), ((-4, 154, 58), (40, 150, 95), 54, 6), ((24, 156, 75), (60, 148, 110), 54, 10)],
     warp=1.0, fstop=11)
# 79  그날 이후 처음으로 — 구름 아래 두 마을 전경으로 급하강
shot((79,), [((0, 140, 70), (0, 0, -20), 56), ((0, 70, 84), (0, 0, -20), 54), ((0, 40, 80), (0, 2, -10), 52)], warp=1.6, fstop=11,
     env={"steam": {"pos": (0, 7.0, 0.6), "h": [(0, 150.0), (dl(79), 120.0)], "w": [(0, 16.0), (dl(79), 10.0)], "dens": 3.0}})
# 80  새로운 비가 내렸어 — 빗속을 질주
shot((80,), [((-50, 30, 50), (0, 2, 0), 52), ((-14, 18, 26), (10, 2, -10), 48, 6), ((8, 14, 16), (30, 4, -14), 46, 8)], warp=1.1, fstop=11)
# 81  불은 잦아들고 — 불 마을 위, 불꽃이 차분해짐
shot((81,), [((-36, 34, -70), (-60, 8, -30), 50), ((-42, 31, -58), (-62, 7, -20), 49, -3), ((-48, 28, -48), (-64, 6, -10), 48, -6)],
     warp=1.0, fstop=11)
# 82  강은 다시 차올랐어 — 강을 따라 (수위 상승)
shot((82,), [((3, 4.0, 80), (0, -3, 20), 50), ((0, 3.4, 58), (0, -3, 0), 48, -3), ((-2, 3.2, 36), (0, -2, -20), 46, 3)], warp=1.0, fstop=11)
# 83  물 마을 사람들은 빗속에서 춤을 췄고 — 춤추는 물 사람들 둘레 선회 (높이)
dance83 = {}
for i, n in enumerate(["W1", "W2", "W3", "W5", "W6", "W7", "WaterKid1", "WaterKid2"]):
    a = math.radians(i * 45)
    dance83[n] = A(60 + 9.0 * math.sin(a), 9.0 * math.cos(a), i * 45 + 90, face="신남" if i % 2 else "폭소", spin=180 if i % 2 else -180,
                   acts=[("arms_up", 0.0), ("bounce", 0.35, 0.1, 6)])
shot((83,), orbit((60, 2, 0), 16.0, 14.0, -10, -100, dl(83), 50, look=(60, 3, 0), h1=10.0), dance83, fstop=8)
# 84  불 마을 사람들은 처음으로 비를 맞아봤어 — 하늘을 보며 웃는 불 사람 얼굴로 급접근 (감동)
up = [("look", 28, 0, -1, 0), ("arms_up", 0.3)]
fire84 = {"F1": A(-58.0, -8.0, 180, face="감동", acts=[("look", 26, 0, -1, 0)]),
          "F2": A(-62.5, -10.5, 200, face="활짝 웃음", acts=up), "F3": A(-54.0, -11.0, 160, face="감동", acts=up),
          "Smith": A(-65.0, -6.0, 150, face="감동", acts=up), "FireKid1": A(-60.0, -13.6, 190, face="신남", acts=up)}
hf = head("F1", -58.0, -8.0, 180)
shot((84,), [((-40, 40, -42), hf, 50), ((-50, 16, -22), hf, 40), ((-56.6, 5.4, -12.4), add(hf, (0, 0.1, 0)), 32)], fire84, warp=1.8,
     fstop=3.5)
# 85  그날 이후로, 다리 위의 붉은 선은 지워졌어 — 비에 씻겨 사라지는 붉은 선으로 급접근
shot((85,), [((14, 20, 24), (0, 4.1, 0), 46), ((4, 8, 7), (0, 4.1, 0), 38), ((1.0, 5.0, 2.0), (0, 4.1, 0), 30)], warp=1.8, fstop=4.0)

# ================================================================== H. 마무리
# 86  이제 다리 위에는 — 저녁 노을의 다리, 높이서 다리로
shot((86,), [((-60, 60, 70), (0, 4, 0), 50), ((-42, 42, 52), (0, 4, 0), 48), ((-30, 30, 40), (0, 4, 0), 46)], warp=1.2, fstop=11)
# 87  매일 저녁 사람들이 모여 — 다리 위에 모인 두 마을 사람들, 멀리서 다가감
gather = {}
FP = [(-22.0, -2.5), (-18.0, 2.6), (-14.0, -2.4), (-10.0, 2.5), (-6.5, -2.6), (-26.0, 2.4)]
for i, (x, z) in enumerate(FP):
    gather[FN[i]] = A(x, z, 90 + (20 if z < 0 else -20), face="활짝 웃음" if i % 2 else "기본 미소")
    gather[WN[i]] = A(-x, z, -90 - (20 if z < 0 else -20), face="기본 미소" if i % 2 else "활짝 웃음")
gather["Haru"] = A(0.0, 0.0, 0, face="활짝 웃음")
gather["FireKid1"] = A(-3.6, 2.6, 60, face="신남")
gather["WaterKid1"] = A(3.6, 2.6, -60, face="신남")
shot((87,), [((0, 40, 62), (0, 5, 0), 52), ((0, 18, 34), (0, 5, 0), 48), ((0, 10.5, 19), (0, 5.5, 0), 44)], gather, warp=1.6, fstop=8)
# 88  서로 닿을 순 없지만 — 불 사람과 물 사람 사이 한 뼘 간격으로 밀기
shot((88,), fstop=11, cam=[((-8.4, 10.0, 11.0), (-10, 7.6, 0.8), 42), ((-9.4, 8.8, 5.4), (-10, 7.6, 0.8), 36)], actors=
     {"F1": A(-12.6, 0.0, 90, face="기본 미소", acts=[("arm", "R", 80, 0, 0.0, 0.35, None, 14)]),
      "W1": A(-7.4, 0.0, -90, face="기본 미소", acts=[("arm", "L", 80, 0, 0.0, 0.35, None, 14)])}, warp=1.3)
# 89  나를 사이에 두고 손을 잡아 — 하루를 가운데 둔 손 사슬, 줄 전체가 보이게 후퇴
chain = {}
CHN = hand_chain(["F3", "F2", "F1", "FireKid1", "Haru", "WaterKid1", "W1", "W2", "W3"], 0.0, 0, 4.0, 14.0)
for n, (x, aL, aR, hy) in CHN.items():
    chain[n] = A(x, 0.12 if "Kid" in n else 0.0, 0, face="활짝 웃음", acts=[("arm", "L", 0, aL, -1, 0.1), ("arm", "R", 0, aR, -1, 0.1)])
shot((89,), [((0.3, 9.0, 7.2), (0, 8.0, 0), 38), ((2, 22, 46), (0, 6, 0), 50), ((4, 30, 70), (0, 4, 0), 54)], chain, warp=1.4, fstop=8)
# 90  그리고 매일 밤 — 밤하늘로 상승
shot((90,), [((0, 8, 14), (0, 30, -40), 50), ((0, 22, 26), (0, 80, -80), 54), ((0, 40, 40), (0, 120, -100), 56)], warp=1.1, fstop=11)
# 91  비가 조금씩 내려 — 두 마을 위로 내리는 가는 비, 드론
shot((91,), [((-70, 40, 40), (0, 4, 0), 52), ((-44, 36, 46), (20, 5, 0), 51, 4), ((-20, 32, 50), (40, 6, 0), 50, 8)], warp=1.0, fstop=11)
# 92  꺼진 아이라고 불리던 나는 — 다리 위 하루로 급접근 (감동)
hh = head("Haru", 3.0, 0.0, 0)
shot((92,), [((3, 34, 90), add(hh, (0, -0.5, 0)), 48), ((3, 14, 30), hh, 40), ((3.4, 9.6, 6.8), hh, 30)],
     {"Haru": A(3.0, 0.0, 0, face="감동")}, warp=2.3, fstop=3.5)
# 93  이제 이렇게 불려 — 웃는 하루 둘레 선회
shot((93,), orbit((3.0, 0, 0), 6.5, 9.3, -40, 40, dl(93), 34, look=add(hh, (0, -0.3, 0))),
     {"Haru": A(3.0, 0.0, 0, face="활짝 웃음", acts=[("bounce", 0.3, 0.3, 1)])}, fstop=3.5)
# 94  비를 만드는 아이 — 하늘 높이 빠지며 끝 (하루 위로 구름, 강·두 마을)
shot((94,), [((3.4, 9.5, 6.5), hh, 32), ((5, 30, 40), (3, 6, 0), 48), ((6, 95, 110), (0, 0, -20), 56)],
     {"Haru": A(3.0, 0.0, 0, face="폭소", acts=[("arms_up", 0.2)])}, warp=1.6, fstop=11)

# ------------------------------------------------------------------ 시작 시각 정리
SHOTS = []
for i, s in enumerate(S):
    a = s["lines"][0]
    s["start"] = 0.0 if i == 0 else LS[a] + s.get("off", 0.0)
    s["n"] = i + 1
    s["text"] = TEXT[a]
    if s.get("cam") is None:
        raise ValueError(f"shot {i + 1} cam missing")
    SHOTS.append(s)
for s, nx in zip(SHOTS, SHOTS[1:] + [None]):
    s["dur"] = (nx["start"] if nx else TOTAL) - s["start"]

# 간판 규칙 (최우선): 간판 글씨는 전부 보이거나 전부 안 보여야 한다.
# probe_cam.py 의 SIGNPART 검사에서 카메라가 움직이며 간판이 화면 끝에 걸리던 컷 (간판이 곁가지인 컷) 은 간판째 뺀다.
NOSIGN = {9, 15, 18, 20, 28, 31, 33, 37, 38, 39, 59, 40, 53, 54, 60, 61, 64, 66, 67, 69, 70, 71, 75, 81, 95}
for s in SHOTS:
    if s["n"] in NOSIGN:
        s["nosign"] = True
