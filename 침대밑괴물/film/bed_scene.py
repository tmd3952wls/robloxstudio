"""침대 밑 괴물 — 본편 (컷 38개). 컷마다 별도 블렌더 프로세스.
blender -b --factory-startup --python film/bed_scene.py -- <컷> [still|frames|probe] [pct] [samples]
배우는 frame_change 핸들러(절대 시각 t 초), 카메라는 프레임마다 키프레임. 모든 컷 전신 와이드 + 카메라 이동.
"""
import os, sys, time, json, math, random
D = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, D)
sys.path.insert(1, os.path.join(D, "..", "..", "거울속의메리", "film"))       # mary_world · cast · look (읽기만)
import mary_world as W  # noqa: E402
import bpy
from mathutils import Vector
import look
import cam_sensblox as SB      # 2026-12-03 SensBlox 스타일 카메라 리그 (시네마틱_테스트/lib)
import cast
import shots as SH
import bedroom as BR
import monster as MO

OUT = os.path.join(D, "..", "out")
a = sys.argv[sys.argv.index("--") + 1:] if "--" in sys.argv else ["c01"]
shot = a[0]
mode = a[1] if len(a) > 1 else "frames"
pct = int(a[2]) if len(a) > 2 else 100
smp = int(a[3]) if len(a) > 3 else 48
S_ = SH.get(shot)
f0, f1 = S_["f0"], S_["f1"]
T0, DUR = (f0 - 1) / 30.0, (f1 - f0 + 1) / 30.0
L = SH.line_t
Wt = SH.word_t
R_ = math.radians


def ease_in(u, p=2.2): return u ** p
def ease_out(u, p=2.0): return 1 - (1 - u) ** p
def smooth(u): return u * u * (3 - 2 * u)
def lerp(a, b, u): return Vector(a) + (Vector(b) - Vector(a)) * u
def mixf(a, b, u): return a + (b - a) * u
def clamp01(x): return max(0.0, min(1.0, x))
def yaw_to(d): return math.atan2(d[0], -d[1])
def ramp(t, a, b): return clamp01((t - a) / max(1e-6, b - a))


look.clear_scene()
sc = bpy.context.scene
room = BR.build()
look.world("kloofendal_48d_partly_cloudy_puresky", strength=0.015)
tickers = []
actors = []
EXPO = [0.0]
LIGHT = S_["light"]

# ------------------------------------------------------------------ 조명
def lights(state):
    wx, wy, wz = room["WIN"]
    if state in ("night", "dawn"):
        moon = look.area("Moon", (wx - 2.5, wy - 0.6, wz + 1.6), (-1.0, 1.4, 0.4), 900, 2.2, (0.45, 0.6, 1.0))
        look.area("NightFill", (0.0, 0.0, BR.H - 0.2), (0.0, 0.5, 0.0), 160, 6.0, (0.42, 0.52, 0.9))
        look.area("NightFillS", (0.5, -4.0, 2.6), (-1.0, 1.0, 1.0), 70, 3.0, (0.5, 0.58, 0.9))
        look.point("ClockGlow", (BR.CLOCK.x, BR.CLOCK.y - 0.3, 0.9), 2.5, (1.0, 0.1, 0.06), 0.05)
        look.point("UnderPeek", (BR.BED_X + 0.3, 0.9, 0.35), 10, (0.6, 0.7, 1.0), 0.2)      # 침대 밑 얼굴이 보이게
        EXPO[0] = 0.55
        if state == "dawn":
            sun = look.area("DawnSun", (wx - 2.5, wy, wz + 0.8), (-1.0, 1.0, 0.3), 0.0, 2.6, (1.0, 0.7, 0.4))
            t_a, t_b = L(56) - 0.3, T0 + DUR
            def dawn(t):
                k = smooth(ramp(t, t_a, t_b))
                sun.data.energy = 2200 * k
                moon.data.energy = 900 * (1 - 0.7 * k)
                room["sky_m"].node_tree.nodes["Principled BSDF"].inputs["Emission Color"].default_value = (
                    mixf(0.24, 1.0, k), mixf(0.35, 0.62, k), mixf(0.63, 0.4, k), 1)
            tickers.append(dawn)
    if state == "morning":
        look.area("MornSun", (room["WIN"][0] - 2.5, room["WIN"][1] + 0.3, room["WIN"][2] + 1.2), (-1.0, 1.0, 0.2), 2600, 2.6, (1.0, 0.86, 0.66))
        look.area("MornFill", (0.0, 0.0, BR.H - 0.2), (0.0, 0.5, 0.0), 1500, 6.0, (1.0, 0.95, 0.88))
        look.area("MornFillS", (0.5, -4.0, 2.6), (-1.0, 1.0, 1.0), 600, 3.0, (1.0, 0.95, 0.9))
        look.world("qwantani_mid_morning_puresky", strength=0.6)
        sk = room["sky_m"].node_tree.nodes["Principled BSDF"]
        sk.inputs["Emission Color"].default_value = (0.75, 0.88, 1.0, 1)
        sk.inputs["Emission Strength"].default_value = 3.0
        EXPO[0] = 0.3
        for t_ in room["clock_txt"].values():
            t_.hide_render = True


lights(LIGHT)
# 방 안 옅은 안개 (손전등·달빛 빛줄기가 보이게) — 밤만
if LIGHT in ("night", "dawn"):
    look.fog((-4.4, -4.9, 0.0), (4.4, 4.9, BR.H - 0.05), density=0.006, color=(0.8, 0.85, 1.0), anisotropy=0.4, name="RoomFog")

# 시계: 3:31 -> (10번 줄) 3:33
T_333 = L(10)
CLOCK_SHOTS = ("c08",)          # 시계 숫자가 화면에 다 보이는 컷만 켬 (일부만 보이는 글자 금지)


def clock_tick(t):
    if LIGHT == "morning" or shot not in CLOCK_SHOTS:
        for t_ in room["clock_txt"].values():
            t_.hide_render = True
        return
    room["clock_txt"]["3:31"].hide_render = not (L(9) - 0.05 <= t < T_333)
    room["clock_txt"]["3:33"].hide_render = (L(9) - 0.05 <= t < T_333)
tickers.append(clock_tick)

# ------------------------------------------------------------------ 하루
HS = W.S


def add(name, outfit, pos, face, emo=(("평온", 0.8),), scale=1.0, extra=None):
    yaw = R_(face) if isinstance(face, (int, float)) else yaw_to(face)     # 2026-12-02: 숫자는 facing() 의 '도' -> 라디안 (이전: 도를 라디안으로 그대로 넣어 하루가 엉뚱한 쪽을 봄)
    z = pos[2] if len(pos) > 2 else 0.0
    ch, tl = cast.make(name, outfit, (pos[0], pos[1], z), yaw, scale=scale, emo=emo)
    actors.append((ch, tl, [extra] if callable(extra) else list(extra or [])))
    return ch, tl


def arm(ch, side, ax, az=0.0):
    ch.arms[side].rotation_euler = (R_(ax), -side * R_(az), 0)


def keys_interp(keys, t, ease=smooth):
    """keys: [(t, v...)] -> 보간한 튜플"""
    if t <= keys[0][0]:
        return keys[0][1:]
    if t >= keys[-1][0]:
        return keys[-1][1:]
    for i in range(len(keys) - 1):
        if keys[i][0] <= t <= keys[i + 1][0]:
            u = ease((t - keys[i][0]) / (keys[i + 1][0] - keys[i][0]))
            return tuple(mixf(x, y, u) for x, y in zip(keys[i][1:], keys[i + 1][1:]))


def move(pts, ease=smooth):
    """pts: [(t, x, y, yaw_deg)]"""
    def f(c, t):
        x, y, yw = keys_interp(pts, t, ease)
        c.root.location.x, c.root.location.y = x, y
        c.root.rotation_euler.z = R_(yw)
    return f


def walk_legs(t0, t1, speed=9.0):
    def f(c, t):
        if t0 <= t <= t1:
            a_ = R_(30) * math.sin((t - t0) * speed)
            for s in (-1, 1):
                c.legs[s].rotation_euler = (s * a_, 0, 0)
                c.arms[s].rotation_euler = (-s * a_ * 0.8, 0, 0)
    return f


def sit_on(zs=0.0, legs=-88):
    """앉기 (zs = 앉는 면 높이: 바닥 0, 매트리스 BR.MAT_TOP)"""
    def f(c, t):
        c.root.location.z = zs + 0.1 - 2 * HS
        for s in (-1, 1):
            c.legs[s].rotation_euler = (R_(legs), 0, s * R_(6))
    return f


def crouch(k_fn=lambda t: 1.0):
    def f(c, t):
        k = k_fn(t)
        c.root.location.z = -0.28 * k
        for s in (-1, 1):
            c.legs[s].rotation_euler = (R_(-70 * k), 0, s * R_(8))
    return f


def deg_to(src, dst):
    return math.degrees(yaw_to((dst[0] - src[0], dst[1] - src[1])))


def facing(p, q):
    return deg_to(p, q)


# 손전등 (오른손 — arms[1]) : 원통 + 스포트라이트, 켜짐/세기 함수
def flashlight(ch, on_fn=lambda t: 1.0, energy=260.0):
    body = W.M("FlashBody", (40, 44, 52), 0.35, metal=0.6)
    lens_m = W.M("FlashLens", (255, 250, 230), 0.1, emit=(255, 246, 220), emit_str=0.0)
    from mary_world import MS
    mb = MS.MB()
    mb.cyl("b", (0, -0.04, -0.6), 0.035, 0.24, segs=16, axis="z")
    mb.cyl("l", (0, -0.04, -0.725), 0.038, 0.012, segs=16, axis="z")
    fo = mb.build("Flashlight", {"b": body, "l": lens_m}, ch.col)
    fo.parent = ch.arms[1]
    ld = bpy.data.lights.new("FlashSpot", "SPOT")
    ld.spot_size = R_(34)
    ld.spot_blend = 0.35
    ld.shadow_soft_size = 0.02
    ld.color = (1.0, 0.95, 0.85)
    lo = bpy.data.objects.new("FlashSpot", ld)
    sc.collection.objects.link(lo)
    lo.parent = ch.arms[1]
    lo.location = (0, -0.04, -0.74)
    def f(t):
        k = on_fn(t)
        ld.energy = energy * k
        lens_m.node_tree.nodes["Principled BSDF"].inputs["Emission Strength"].default_value = 8.0 * min(1.0, k)
    tickers.append(f)
    return lo


def point_arm(ch, side, target, extra_ax=0.0):
    """팔(어깨 피벗)이 target(월드)을 가리키게: 몸 yaw 기준으로 앞으로 드는 각(ax)과 옆 각(az) 계산"""
    def f(c, t):
        sh = c.arms[side].matrix_world.translation
        d = Vector(target) - sh
        yaw = c.root.rotation_euler.z
        # 몸 기준 좌표: 앞 = -y
        fx = d.x * math.cos(-yaw) - d.y * math.sin(-yaw)
        fy = d.x * math.sin(-yaw) + d.y * math.cos(-yaw)
        fwd = -fy
        horiz = math.hypot(fx, fwd)
        ax = -math.degrees(math.atan2(horiz, -d.z)) + extra_ax       # 팔은 기본으로 아래(-z)
        az = math.degrees(math.atan2(fx, fwd)) * (-side)
        arm(c, side, ax, az)
    return f


# ------------------------------------------------------------------ 괴물 (Bumble)
PZ = {k: dict(v) for k, v in MO.POSES.items()}
# 침대 밑 거미 자세 (2026-12-01 사용자: 머리·상체·하체 구별, 얼굴과 팔이 잘 보이게)
#  상체를 살짝 들고, 팔꿈치는 침대 양옆으로 높이 꺾어 세우고, 손은 얼굴 옆 바닥을 짚음, 정강이는 위로 꺾어 올림
PZ["prone"] = dict(hip=90, spine=0, chest=-4, neck=-48, head=-38, jaw=6, sh=(-15, -90), el=105, elt=30, wr=-35, curl=0.6,
                   th=-4, kn=70, spread=16)
PZ["prone_reach"] = dict(PZ["prone"], shR=(160, 10), elR=10, eltR=0, wrR=-20, curlR=0.75)
PZ["sleep"] = dict(hip=88, spine=0, chest=0, neck=-20, head=-5, jaw=0, sh=(165, 35), el=30, wr=0, curl=0.3, th=-6, kn=32, spread=8)
PZ["sit"] = dict(hip=-4, spine=10, chest=8, neck=-6, head=4, jaw=0, sh=(18, 22), el=40, curl=0.4, th=88, kn=-14, spread=16)
PZ["slump"] = dict(hip=6, spine=22, chest=18, neck=10, head=22, jaw=0, sh=(8, 14), el=30, curl=0.5, th=88, kn=-14, spread=16)
PZ["point"] = dict(MO.POSES["lurk"], shR=(88, 6), elR=4, curlR=0.1, wrR=0, shL=(40, 16), elL=50)
PZ["guard"] = dict(hip=6, spine=8, chest=6, neck=-10, head=-6, jaw=0, sh=(55, 62), el=22, curl=0.55, th=14, kn=-26, spread=16)
PZ["scratch"] = dict(PZ["sit"], shR=(70, 10), elR=40, wrR=-30, curlR=0.8)
PZ["laugh"] = dict(PZ["stand"], head=-14, neck=-10, sh=(14, 24), el=60, curl=0.5)
ARM_KEYS = ("sh", "shL", "shR")


POSE_DEF = {"spread": 4, "el": 10, "elL": 10, "elR": 10, "curl": 0.2, "curlL": 0.2, "curlR": 0.2}


def blend(a, b, u):
    """두 자세 섞기. 한쪽에 없는 값은 기본값으로 섞음 (2026-12-02: 없는 값을 다른 쪽 값으로 두면 다음 키에서 팔꿈치 비틀기 등이 확 튐)"""
    out = {}
    for k in set(a) | set(b):
        dflt = (0, 10) if k.startswith("sh") else POSE_DEF.get(k, 0)
        base_k = k[:-1] if k[-1:] in ("L", "R") else None
        va = a.get(k, a.get(base_k, dflt) if base_k else dflt)       # 좌우 값이 없으면 공용 값 -> 기본값
        vb = b.get(k, b.get(base_k, dflt) if base_k else dflt)
        if k.startswith("sh") and not isinstance(va, tuple):
            va = a.get("sh", (0, 10))
        if isinstance(va, tuple) or isinstance(vb, tuple):
            va = va if isinstance(va, tuple) else a.get("sh", (0, 10))
            vb = vb if isinstance(vb, tuple) else b.get("sh", (0, 10))
            out[k] = tuple(mixf(x, y, u) for x, y in zip(va, vb))
        else:
            out[k] = mixf(va, vb, u)
    return out


def expand(p):
    """sh/el/curl 공용 값을 좌우(L/R)로 풀어 둠 (보간이 좌우 따로 되게)"""
    q = dict(p)
    for k in ("sh", "el", "wr", "curl"):
        base = q.get(k, (0, 10) if k == "sh" else (10 if k == "el" else (0 if k == "wr" else 0.2)))
        for s in ("L", "R"):
            q.setdefault(k + s, base)
    return q


BUM = None
MS = 0.62       # 2026-12-02 하루보다 1.3배쯤 크게 (새 MONSTER.png) / 이전: 괴물 크기: 하루 정도 (약 1.9m) — 2026-12-01 사용자 "괴물이 너무 큰거같으니 그냥 하루 정도 크기로"
HY = 2.05 * MS / 0.9   # 엎드렸을 때 머리 ~ 엉덩이 거리


BED_BOX = (BR.BED_X - BR.BED_W / 2 - 0.06, BR.BED_X + BR.BED_W / 2 + 0.06, BR.BED_Y0 - 0.06, BR.BED_Y1 + 0.06)   # 프레임·발판 아래 영역 (여유 6cm)
BED_CLEAR = BR.BED_UNDER - 0.08            # 이 영역 안에서 괴물이 넘으면 안 되는 높이
POSTS = [(BR.BED_X + sx * (BR.BED_W / 2 - 0.06), (BR.BED_Y0 + BR.BED_Y1) / 2 + sy * ((BR.BED_Y1 - BR.BED_Y0) / 2 - 0.06)) for sx in (-1, 1) for sy in (-1, 1)]


def _parts(m):
    if not hasattr(m, "_pp"):
        hands = {s_: [o for o in m.col.objects if o.type == "MESH" and (o.name.startswith(f"{m.name}_f{s_}") or o.name.startswith(f"{m.name}_fk{s_}") or o.name.startswith(f"{m.name}_claw{s_}"))] for s_ in (-1, 1)}
        head = [o for o in m.col.objects if o.type == "MESH" and not o.hide_render and o.parent is not None and
                (o.parent == m.head or o.parent == m.jaw)]
        toes = [o for o in m.col.objects if o.type == "MESH" and "_toeC" in o.name]
        m._pp = (hands, head, toes)
    return m._pp


def _bb(objs):
    pts = [o.matrix_world @ Vector(c) for o in objs for c in o.bound_box]
    return pts


def _body_low(m):
    hands, head, toes = _parts(m)
    zs = [p.z for p in _bb(toes + head)]
    for piv, r in ((m.hip, 0.11), (m.chest, 0.16), (m.spine, 0.1)):         # 새 앙상한 몸 두께 (메타볼 보이는 반지름 기준)
        zs.append(piv.matrix_world.translation.z - r * MS)
    for s_ in (-1, 1):
        for piv, r in ((m.el[s_], 0.05), (m.wr[s_], 0.03), (m.kn[s_], 0.055)):
            zs.append(piv.matrix_world.translation.z - r * MS)
    return min(zs)


def _hits_frame(objs, clear):
    """오브젝트별 월드 경계상자가 침대 영역과 겹치고 그 꼭대기가 clear 보다 높으면 True (모서리만 보지 않고 겹침으로 판단)"""
    for o in objs:
        ps = [o.matrix_world @ Vector(c) for c in o.bound_box]
        x0, x1 = min(q.x for q in ps), max(q.x for q in ps)
        y0, y1 = min(q.y for q in ps), max(q.y for q in ps)
        if x1 > BED_BOX[0] and x0 < BED_BOX[1] and y1 > BED_BOX[2] and y0 < BED_BOX[3] and max(q.z for q in ps) > clear:
            return True
    return False


def _under(p_):
    return BED_BOX[0] < p_.x < BED_BOX[1] and BED_BOX[2] < p_.y < BED_BOX[3]


def _ground_prone_once(m, p=None):
    """엎드림: 몸(엉덩이·가슴·머리·무릎·팔꿈치·발)으로 바닥에 붙이고, 손가락이 바닥을 뚫으면 손목을 들고,
    침대 밑에서 머리·팔이 프레임에 닿으면 고개·팔을 낮춤 (2026-12-02 사용자: 침대 프레임과 괴물이 하나도 겹치지 않게, 공중에 뜨지 않게)"""
    hands, head, toes = _parts(m)
    for it in range(40):
        bpy.context.view_layer.update()
        m.root.location.z -= _body_low(m) - 0.004
        bpy.context.view_layer.update()
        if p is None:
            break
        changed = False
        # 머리: 침대 밑에서 프레임보다 높으면 고개를 숙임
        if _hits_frame(head, BED_CLEAR):
            if p.get("neck", 0) < 6:                  # 얼굴 방향은 그대로 두고 목만 내려 턱을 바닥 가까이 (정수리가 보이지 않게, 고개 숙임 없음)
                p["neck"] = p.get("neck", 0) + 3
                p["head"] = p.get("head", 0) - 3
            changed = True
        for s_ in (-1, 1):
            sd = "L" if s_ < 0 else "R"
            hb = _bb(hands[s_])
            joints = [m.el[s_].matrix_world.translation, m.wr[s_].matrix_world.translation]
            seg = [m.sh[s_].matrix_world.translation.lerp(joints[0], f_) for f_ in (0.33, 0.66)] +                   [joints[0].lerp(joints[1], f_) for f_ in (0.0, 0.33, 0.66, 1.0)]
            if any(abs(q.x - px) < 0.09 + 0.25 * MS and abs(q.y - py) < 0.09 + 0.25 * MS for q in seg + hb for (px, py) in POSTS):
                sf, ss = p["sh" + sd]                               # 침대 다리에 팔이 닿음 -> 팔꿈치를 안으로
                p["sh" + sd] = (sf, ss - 4)
                changed = True
            elif any(_under(q) and q.z > BED_CLEAR - 0.03 for q in hb + joints):    # 손·팔꿈치가 프레임에 닿음 -> 팔을 낮춤
                sf, ss = p["sh" + sd]
                p["sh" + sd] = (sf - 3, ss)
                p["el" + sd] = p["el" + sd] - 3
                changed = True
        if not changed:
            break
        m.pose(**p)
    settle_true(m, p)
    return _hits_frame(_parts(m)[1], BED_CLEAR + 0.015)


def ground_prone(m, p=None):
    """바닥 맞춤 + 프레임 회피를 반복: 손 보정으로 몸이 올라가 머리가 다시 프레임에 닿으면 목을 더 낮추고 다시"""
    for _ in range(8):
        if not _ground_prone_once(m, p) or p is None:
            break
        if p.get("neck", 0) >= 6:
            break
        p["neck"] = p.get("neck", 0) + 4
        p["head"] = p.get("head", 0) - 4
        m.pose(**p)


def _seg_d2(q, a, b):
    ab = b - a
    t = max(0.0, min(1.0, (q - a).dot(ab) / max(1e-9, ab.dot(ab))))
    return (a + ab * t - q).length_squared


def true_lows(m):
    """실제 메시 최저점: (몸, {손: 최저점}) — 손 = 손가락·발톱 + 아래팔·손바닥 메타볼 (팔꿈치~손끝),
    몸 = 나머지 메타볼(몸통·위팔·다리)·머리·발"""
    bpy.context.view_layer.update()
    dg = bpy.context.evaluated_depsgraph_get()
    hands, head, toes = _parts(m)
    hs = {o.name: s_ for s_ in (-1, 1) for o in hands[s_]}
    segs = {}
    for s_ in (-1, 1):
        e = m.el[s_].matrix_world.translation.copy()
        w = m.wr[s_].matrix_world.translation.copy()
        tip = w + (w - e).normalized() * 0.3 * MS
        segs[s_] = ((e.lerp(w, 0.25), w), (w, tip))
    rr = (0.13 * MS) ** 2
    lb, lh = 9.0, {-1: 9.0, 1: 9.0}
    for o in m.col.objects:
        if o.type not in ("MESH", "META") or o.hide_render:
            continue
        oe = o.evaluated_get(dg)
        try:
            me = oe.to_mesh()
        except Exception:
            continue
        if me is None:
            continue
        mw = oe.matrix_world
        if len(me.vertices):
            if o.name in hs:
                lh[hs[o.name]] = min(lh[hs[o.name]], min((mw @ v.co).z for v in me.vertices))
            elif o.type == "META":
                for v in me.vertices:
                    q = mw @ v.co
                    if q.z > lb and q.z > lh[-1] and q.z > lh[1]:
                        continue
                    side = 0
                    for s_ in (-1, 1):
                        if any(_seg_d2(q, a, b) < rr for a, b in segs[s_]):
                            side = s_
                            break
                    if side:
                        lh[side] = min(lh[side], q.z)
                    else:
                        lb = min(lb, q.z)
            else:
                lb = min(lb, min((mw @ v.co).z for v in me.vertices))
        oe.to_mesh_clear()
    return lb, lh


def settle_true(m, p):
    """몸(메타볼 몸통·팔, 머리, 발)의 실제 최저점을 바닥에 붙임 — 손가락이 몸을 들어 올리지 못하게.
    손끝이 3cm 넘게 바닥에 묻히면 그 팔을 어깨에서 조금(최대 12도) 들어 올림.
    (2026-12-02: 손목을 돌려 맞추던 방식은 손이 부채질하듯 휘저어 폐기, 엄지 발톱 하나가 몸 전체를 20cm 띄우던 것도 수정)"""
    if not hasattr(m, "_sfd"):
        m._sfd = {-1: 1, 1: 1}
    used = {-1: 0.0, 1: 0.0}
    prev = {}
    for it in range(10):
        lb, lh = true_lows(m)
        m.root.location.z -= lb - 0.003
        lh = {k: v - (lb - 0.003) for k, v in lh.items()}
        if p is None:
            break
        moved = False
        for s_ in (-1, 1):
            if lh[s_] < -0.03 and used[s_] < 12:
                sd = "L" if s_ < 0 else "R"
                if s_ in prev and lh[s_] < prev[s_] + 0.002:
                    m._sfd[s_] *= -1
                sf, ss = p["sh" + sd]
                p["sh" + sd] = (sf + 2 * m._sfd[s_], ss)
                used[s_] += 2
                prev[s_] = lh[s_]
                moved = True
        if not moved:
            break
        m.pose(**p)


def ground_stand(m, p, thr=0.015):
    """서기·웅크리기·앉기: 몸(발·엉덩이 포함 실제 메시)으로 바닥에 붙이고, 손이 바닥 밑이면 어깨를 들어 올림"""
    m.root.location.z = 0
    m.ground()
    for _ in range(4):                     # 팔 메타볼도 몸이라, 팔을 들면 다시 바닥에 맞춤
        lb, lh = true_lows(m)
        m.root.location.z -= lb - 0.003
        if not fix_arms(m, p, thr):
            break


def fix_arms(m, p, thr=0.015):
    """서 있거나 웅크린 자세: 손가락·발톱이 바닥(z=0) 밑으로 들어가면 어깨를 앞으로 더 들어 손을 바닥 위로"""
    if not hasattr(m, "_hands"):
        m._hands = {s_: [o for o in m.col.objects if o.type == "MESH" and (o.name.startswith(f"{m.name}_f{s_}") or o.name.startswith(f"{m.name}_fk{s_}") or o.name.startswith(f"{m.name}_claw{s_}"))]
                    for s_ in (-1, 1)}
    changed = False
    for s_ in (-1, 1):
        sd = "L" if s_ < 0 else "R"
        for _ in range(16):
            bpy.context.view_layer.update()
            z = min(min((o.matrix_world @ Vector(c)).z for c in o.bound_box) for o in m._hands[s_])
            if z >= thr:
                break
            sf, ss = p["sh" + sd]
            if sf < 150:
                p["sh" + sd] = (sf + 5, ss)
            else:
                p["el" + sd] = p["el" + sd] + 6
            p["curl" + sd] = min(1.0, p["curl" + sd] + 0.03)
            m.pose(**p)
            changed = True
    return changed


MS_UP = 0.72    # 2026-12-02 사용자 "침대 밑에서 나왔을 때 키가 너무 작다" -> 침대 밖에서는 몸을 펴서 더 크게 (침대 밑은 MS)
ANK = 0.09      # 발목 피벗 ~ 발바닥 높이 (크기 1 기준)


def _twitch(t, every=0.9):
    """가끔 툭 꺾이는 고개 (괴물 특유의 섬뜩한 경련): -1~1 펄스"""
    n = math.floor(t / every)
    r = (math.sin(n * 12.9898) * 43758.5453) % 1.0
    loc = t - n * every - every * 0.6 * r
    return math.exp(-(loc / 0.06) ** 2) * (1 if n % 2 else -1)


def _life(p, t, a):
    """서 있는 괴물이 굳어 보이지 않게: 숨·몸통 비틀기·고개 경련, 팔·손목·손가락은 좌우가 서로 다른 박자로 따로 움직임"""
    ph = lambda f, o: math.sin(2 * math.pi * f * t + o)
    sob = p.get("sob", 0.0)
    if sob > 0:                      # 흐느낌: 어깨·가슴이 들썩이고 턱이 떨리며 고개가 작게 끄덕임
        hv = abs(math.sin(math.pi * 1.7 * t)) ** 2
        p["chest"] = p.get("chest", 0) + sob * 5 * hv
        p["spine"] = p.get("spine", 0) + sob * 2 * hv
        p["neck"] = p.get("neck", 0) - sob * 3 * hv
        p["head"] = p.get("head", 0) + sob * 2.5 * math.sin(2 * math.pi * 1.7 * t + 0.6)
        p["jaw"] = p.get("jaw", 0) + sob * (5 * hv + 2 * ph(11.0, 0.0))
        for sd in ("L", "R"):
            sf, ss = p.get("sh" + sd, (0, 10))
            p["sh" + sd] = (sf - sob * 4 * hv, ss)
    if a <= 0:
        return
    rage = p.get("rage", 0.0)
    p["chest"] = p.get("chest", 0) + a * 2.5 * ph(0.45, 0.0)
    p["twist"] = p.get("twist", 0) + a * (4 * ph(0.23, 1.1) + rage * 6 * ph(1.7, 0.3))
    p["neck"] = p.get("neck", 0) + a * 2 * ph(0.31, 0.4)
    p["tilt"] = p.get("tilt", 0) + a * (5 * ph(0.27, 2.0) + 9 * _twitch(t) + rage * 8 * ph(5.0, 0.0))
    p["jaw"] = p.get("jaw", 0) + a * rage * 4 * ph(9.0, 0.5)
    for sd, o, fq in (("L", 0.0, 1.0), ("R", 2.3, 1.27)):
        sf, ss = p.get("sh" + sd, (0, 10))
        p["sh" + sd] = (sf + a * (7 * ph(0.52 * fq, o) + rage * 6 * ph(3.8 * fq, o)), ss + a * (5 * ph(0.37 * fq, o + 1) + rage * 5 * ph(2.9 * fq, o + 2)))
        p["el" + sd] = p.get("el" + sd, 10) + a * (10 * ph(0.66 / fq, o + 0.7) + rage * 10 * ph(4.4 * fq, o + 1.3))
        p["wr" + sd] = p.get("wr" + sd, 0) + a * (12 * ph(0.9 * fq, o + 1.9) + rage * 15 * ph(5.2 * fq, o))
        p["curl" + sd] = clamp01(p.get("curl" + sd, 0.2) + a * (0.15 * ph(1.4 * fq, o + 0.5) + rage * 0.25 * ph(3.1 * fq, o + 0.9)))


def monster(keys, tremble=lambda t: 0.0, extra=None, scl=None, steps=None, life=1.0):
    """keys: [(t, pose_name|dict, x, y, yaw_deg, z)] — z 가 None 이면 서기 (다리는 발을 바닥에 둔 IK), 값이 있으면 엎드림·바닥에 앉기.
    scl: 크기 (숫자 또는 t->크기), steps: [(side, t_lift, t_land, lift_h)] 발걸음 (발은 디딘 자리에 고정, 그 사이만 들어 옮김)"""
    global BUM
    S = (lambda t: MS) if scl is None else (scl if callable(scl) else (lambda t, v=scl: v))
    m = MO.make_monster("Bumble", (keys[0][2], keys[0][3], 0), R_(keys[0][4]), S(keys[0][0]))
    BUM = m
    for o_ in m.col.objects:          # 메타볼은 매 프레임 면이 바뀌어 모션블러가 번짐/깜빡임을 만듦 -> 괴물만 끔
        for tgt in (o_, getattr(o_, "cycles", None)):
            try:
                tgt.use_motion_blur = False
            except Exception:
                pass
    if any(k[5] is not None for k in keys):     # 침대 밑: 몸 윤곽이 보이게 뒤쪽 차가운 림 조명 + 팔꿈치 쪽 보조광
        look.point("UnderRim", (BR.BED_X, 3.3, 0.45), 30, (0.55, 0.65, 1.0), 0.25)
        look.point("UnderSideL", (BR.BED_X - 1.3, 1.4, 0.6), 14, (0.6, 0.7, 1.0), 0.2)
        look.point("UnderSideR", (BR.BED_X + 1.3, 1.4, 0.6), 14, (0.6, 0.7, 1.0), 0.2)
    ks = [(k[0], expand(PZ[k[1]] if isinstance(k[1], str) else k[1]), k[2], k[3], k[4], k[5]) for k in keys]
    rnd = random.Random(5)

    def seg(t):
        if t <= ks[0][0]:
            i, u = 0, 0.0
        elif t >= ks[-1][0]:
            i, u = len(ks) - 2 if len(ks) > 1 else 0, 1.0
        else:
            i = max(j for j in range(len(ks) - 1) if ks[j][0] <= t)
            u = smooth((t - ks[i][0]) / max(1e-6, ks[i + 1][0] - ks[i][0]))
        return ks[i], (ks[i + 1] if len(ks) > 1 else ks[i]), u

    def base(t, alive=True):
        A, B, u = seg(t)
        p = blend(A[1], B[1], u)
        wp = (1 - u if A[5] is not None else 0.0) + (u if B[5] is not None else 0.0)     # 엎드림(바닥) 비중
        if alive:
            _life(p, t, life * p.get("life", 1.0) * (1 - wp))
            tr = tremble(t)
            if tr > 0:
                for k in ("chest", "head", "neck"):
                    p[k] = p.get(k, 0) + tr * 3.0 * math.sin(t * 41 + len(k) * 2.3)
                for s_ in ("L", "R"):
                    v = p.get("sh" + s_, (0, 10))
                    p["sh" + s_] = (v[0] + tr * 4 * math.sin(t * 37 + (1 if s_ == "L" else 2)), v[1])
            if extra:
                extra(p, t)
        return p, mixf(A[2], B[2], u), mixf(A[3], B[3], u), mixf(A[4], B[4], u), wp

    def nominal(t, s_):
        p, x, y, yaw, wp = base(t, alive=False)
        sd = "L" if s_ < 0 else "R"
        sc = S(t)
        a_ = R_(yaw)
        fx, fy = p.get("f" + sd + "x", s_ * 0.24) * sc, p.get("f" + sd + "y", 0.0) * sc
        return Vector((x + fx * math.cos(a_) - fy * math.sin(a_), y + fx * math.sin(a_) + fy * math.cos(a_)))

    STP = {s_: sorted([k for k in (steps or []) if k[0] == s_], key=lambda k: k[1]) for s_ in (-1, 1)}
    LAND = {}

    def foot(t, s_):
        st = STP[s_]
        if not st or t < st[0][1]:
            return None
        j = max(i for i, k in enumerate(st) if k[1] <= t)
        k = st[j]
        if (s_, j) not in LAND:
            LAND[(s_, j)] = nominal(k[2], s_)
        dst = LAND[(s_, j)]
        if t >= k[2]:
            return dst, 0.0
        if j == 0:
            src = nominal(k[1], s_)
        else:
            if (s_, j - 1) not in LAND:
                LAND[(s_, j - 1)] = nominal(st[j - 1][2], s_)
            src = LAND[(s_, j - 1)]
        u = smooth((t - k[1]) / max(1e-6, k[2] - k[1]))
        return src.lerp(dst, u), k[3] * math.sin(math.pi * u)

    def legs(p, t, x, y, yaw):
        w = p.get("ik", 0.0)
        if w <= 0.01:
            return
        sc = S(t)
        tg = {}
        for s_ in (-1, 1):
            sd = "L" if s_ < 0 else "R"
            fw = foot(t, s_)
            if fw is None:
                xy, lift = nominal(t, s_), p.get("l" + sd, 0.0) * sc
            else:
                xy, lift = fw
            tg[s_] = Vector((xy.x, xy.y, ANK * sc + lift))
        m.leg_ik(tg, w)

    def place(p, x, y, yaw, t):
        m.pose(**p)
        m.root.location.x, m.root.location.y = x, y
        m.root.rotation_euler.z = R_(yaw)
        sc = S(t)
        m.root.scale = (sc, sc, sc)

    def zh(p, t):
        return (p.get("hz", 1.5) - 1.62 + p.get("air", 0.0)) * S(t)

    CK = ("neck", "head", "wrL", "wrR", "elL", "elR", "curlL", "curlR", "shL0", "shR0", "shL1", "shR1")

    def flat(p):
        q = {k: p.get(k, 0.0) for k in CK if not k.startswith("sh")}
        for sd in ("L", "R"):
            v = p.get("sh" + sd, (0, 10))
            q["sh" + sd + "0"], q["sh" + sd + "1"] = v[0], v[1]
        return q

    def solve(t):
        p, x, y, yaw, wp = base(t)
        p0 = flat(p)
        place(p, x, y, yaw, t)
        m.root.location.z = 0
        thr = mixf(0.05, -0.008, clamp01((p.get("hip", 0) - 45) / 40))      # 서기: 떨림에도 손끝이 바닥에 안 묻히게 5cm 여유
        ik = p.get("ik", 0.0) > 0.01
        if wp > 0.001:                       # 엎드림 · 바닥에 앉기 (몸으로 바닥 맞춤)
            ground_prone(m, p)
            for _ in range(4):
                if not fix_arms(m, p, thr):
                    break
                lb, lh = true_lows(m)
                m.root.location.z -= lb - 0.003
            if wp < 0.999 and ik:            # 엎드림 -> 서기 전환: 바닥 높이와 선 높이를 섞음
                m.root.location.z = mixf(zh(p, t), m.root.location.z, wp)
            legs(p, t, x, y, yaw)
            if wp >= 0.999 and ik:           # 앉기: 발을 바닥에 둔 뒤 엉덩이가 바닥에 닿게 다시
                lb, lh = true_lows(m)
                m.root.location.z -= lb - 0.003
                legs(p, t, x, y, yaw)
        elif ik:                             # 서기: 엉덩이 높이는 자세가 정하고 다리는 발이 바닥에 닿게 IK
            z = zh(p, t)
            for _ in range(3):
                m.root.location.z = z
                legs(p, t, x, y, yaw)
                lb, lh = true_lows(m)
                if lb < -0.03 and p.get("air", 0.0) <= 0:
                    z -= lb + 0.01
                else:
                    break
            for _ in range(4):
                if not fix_arms(m, p, thr):
                    break
                legs(p, t, x, y, yaw)
        else:
            ground_stand(m, p, thr)
        p1 = flat(p)
        return {k: p1[k] - p0[k] for k in CK}, m.root.location.z

    BK = {}

    def bake():
        """보정값(목·손목·팔·바닥 높이)을 컷 전체에서 2프레임마다 먼저 풀고 시간축으로 부드럽게 (프레임마다 따로 풀면 값이 튀어 떨림)"""
        if mode == "still":
            sf_ = int(os.environ.get("STILL_F", (f0 + f1) // 2))
            frs = list(range(max(f0, sf_ - 6), min(f1, sf_ + 6) + 1, 2))
        else:
            frs = list(range(f0 - 2, f1 + 3, 2))
        ts = [(fr - 1) / 30.0 for fr in frs]
        raw = [solve(t) for t in ts]
        W = (1, 2, 3, 4, 3, 2, 1)
        n = len(raw)
        sm = []
        for i in range(n):
            acc, wz, ws = {k: 0.0 for k in CK}, 0.0, 0.0
            for j, w in enumerate(W):
                ii = min(n - 1, max(0, i + j - 3))
                for k in CK:
                    acc[k] += w * raw[ii][0][k]
                wz += w * raw[ii][1]
                ws += w
            sm.append(({k: v / ws for k, v in acc.items()}, wz / ws))
        BK["t"], BK["v"], BK["raw"] = ts, sm, raw

    def f(t):
        if not BK:
            bake()
        p, x, y, yaw, wp = base(t)
        ts, sm = BK["t"], BK["v"]
        if t <= ts[0]:
            d, z = sm[0]
        elif t >= ts[-1]:
            d, z = sm[-1]
        else:
            i = max(0, min(len(ts) - 2, int((t - ts[0]) / (ts[1] - ts[0]))))
            u = (t - ts[i]) / (ts[i + 1] - ts[i])
            d = {k: mixf(sm[i][0][k], sm[i + 1][0][k], u) for k in CK}
            z = mixf(sm[i][1], sm[i + 1][1], u)
        for k in CK:
            if not k.startswith("sh"):
                p[k] = p.get(k, 0.0) + d[k]
        for sd in ("L", "R"):
            v = p.get("sh" + sd, (0, 10))
            p["sh" + sd] = (v[0] + d["sh" + sd + "0"], v[1] + d["sh" + sd + "1"])
        place(p, x, y, yaw, t)
        m.root.location.z = z
        legs(p, t, x, y, yaw)
    m._bake = BK
    m._tick = f
    tickers.append(f)
    return m


def mon_head(t, off=(0.0, -0.12, 0.2)):
    """카메라가 따라갈 괴물 얼굴 위치 (그 시각 자세로 계산, depsgraph 없이)"""
    BUM._tick(t)
    return BUM.chain_world(BUM.head) @ Vector(off)


def mon_at(t, obj="chest", off=(0.0, 0.0, 0.2)):
    BUM._tick(t)
    return BUM.chain_world(getattr(BUM, obj)) @ Vector(off)


# 엎드린 자세(prone) 루트 높이: 엉덩이 높이 0.3 m 가 되게 (0.9배 크기: 엉덩이 피벗 1.62*0.9)
ZPRONE = 0.0   # 표시용 (실제 높이는 ground_prone 이 맞춤)
UNDER_HEAD_Y = 1.72          # 침대 발치 밑에서 얼굴이 보이는 자리 (머리 가운데 y)
PRONE_Y = UNDER_HEAD_Y + HY   # 엎드린 몸의 엉덩이 자리 (머리가 발치에 오도록)


def prone_key(t, x=BR.BED_X, head_y=UNDER_HEAD_Y, pose="prone", yaw=0.0):
    return (t, pose, x, head_y + HY, yaw, ZPRONE)


# ------------------------------------------------------------------ 옷장 문 · 그림자 손가락 · 그림자 몸 · 포스터
DOOR_N, DOOR_S = room["doors"]["N"], room["doors"]["S"]


def door_keys(piv, keys, ease=smooth):
    def f(t):
        piv.rotation_euler.z = R_(keys_interp(keys, t, ease)[0])
    tickers.append(f)


T_CRACK = L(23) - 0.4                      # 옷장 문이 살짝 열려 있음 (그 전 컷에선 닫힘)
T_CREAK = L(35)
T_BLAST = Wt(45, "blasted")
T_SLAM = L(50)


def default_doors():
    door_keys(DOOR_N, [(T_CRACK - 0.01, 0.0), (T_CRACK, -7.0), (T_CREAK, -7.0), (T_CREAK + 1.0, -34.0),
                       (T_BLAST - 0.05, -34.0), (T_BLAST + 0.35, -95.0), (T_SLAM, -95.0), (T_SLAM + 0.18, 0.0)])
    door_keys(DOOR_S, [(T_BLAST - 0.05, 0.0), (T_BLAST + 0.35, 92.0), (T_SLAM, 92.0), (T_SLAM + 0.18, 0.0)])


def fingers(t_in=L(37), t_out=None):
    """옷장 문틈에서 나와 문을 감싸는 검고 긴 손가락 4개"""
    blk = W.M("ShadowBlk", (6, 6, 8), 0.6, coat=0.3)
    grp = bpy.data.objects.new("FingerGrp", None)
    sc.collection.objects.link(grp)
    fx = room["CL_FRONT"]
    grp.location = (fx + 0.02, room["CL_CY"] + 0.04, 0)
    segs = []
    for i in range(4):
        z = 1.55 + i * 0.16
        root = bpy.data.objects.new(f"FingR{i}", None)
        sc.collection.objects.link(root)
        root.parent = grp
        root.location = (0.25, 0, z)
        chain = [root]
        par = root
        for j, ln in enumerate((0.26, 0.22, 0.16)):
            bpy.ops.mesh.primitive_uv_sphere_add(radius=1, segments=16, ring_count=8)
            o = bpy.context.active_object
            o.scale = (ln / 2, 0.022 - j * 0.004, 0.024 - j * 0.004)
            bpy.ops.object.transform_apply(scale=True)
            o.data.materials.append(blk)
            bpy.ops.object.shade_smooth()
            o.parent = par
            o.location = (-ln / 2, 0, 0)
            nxt = bpy.data.objects.new(f"FingJ{i}{j}", None)
            sc.collection.objects.link(nxt)
            nxt.parent = par
            nxt.location = (-ln, 0, 0)
            chain.append(nxt)
            par = nxt
        segs.append(chain)
    def f(t):
        k = smooth(ramp(t, t_in, t_in + 1.2))
        out = 0.0 if t_out is None else smooth(ramp(t, t_out, t_out + 0.5))
        for i, ch in enumerate(segs):
            ki = smooth(ramp(t, t_in + i * 0.12, t_in + 1.0 + i * 0.12)) * (1 - out)
            ch[0].location.x = mixf(0.6, 0.0, ki)
            for j, p in enumerate(ch[1:]):
                p.rotation_euler.z = R_(-38 * ki * (1 + 0.15 * math.sin(t * 3 + i)))
        grp.hide_render = k <= 0.001 and t < t_in
    tickers.append(f)


def shadow_body(t_show, t_shrink0, t_shrink1):
    """옷장 안 그림자 괴물 (검은 실루엣) -> 손전등 빛에 줄어들어 재킷만 남음"""
    blk = W.M("ShadowBody", (3, 3, 4), 0.9)
    eye = W.M("ShadowEye", (255, 255, 255), 0.4, emit=(255, 250, 240), emit_str=6)
    grp = bpy.data.objects.new("ShadowGrp", None)
    sc.collection.objects.link(grp)
    jk = room["jacket"]
    bb = [jk.matrix_world @ Vector(c) for c in jk.bound_box]
    jc = sum(bb, Vector()) / 8
    grp.location = jc
    parts = [((0, 0, 0.1), (0.3, 0.42, 1.0)), ((0, 0, 1.25), (0.24, 0.24, 0.3)),
             ((0, -0.55, 0.35), (0.12, 0.14, 0.95)), ((0, 0.55, 0.35), (0.12, 0.14, 0.95))]
    for (c, s) in parts:
        bpy.ops.mesh.primitive_uv_sphere_add(radius=1, segments=24, ring_count=12)
        o = bpy.context.active_object
        o.scale = s
        bpy.ops.object.transform_apply(scale=True)
        o.data.materials.append(blk)
        bpy.ops.object.shade_smooth()
        o.parent = grp
        o.location = c
    for yy in (-0.08, 0.08):
        bpy.ops.mesh.primitive_uv_sphere_add(radius=0.025, segments=12, ring_count=6)
        o = bpy.context.active_object
        o.data.materials.append(eye)
        o.parent = grp
        o.location = (-0.22, yy, 1.28)
    def f(t):
        k = 1.0 - smooth(ramp(t, t_shrink0, t_shrink1))
        wob = 1 + 0.06 * math.sin(t * 30) * (1 - k) * (k > 0.02)
        grp.scale = (k * wob, k * wob, k)
        hid = t < t_show or k <= 0.01
        for ch_ in grp.children:
            ch_.hide_render = hid
    tickers.append(f)


T_RIP = L(36) + 0.15


def poster_tick():
    rnd = random.Random(3)
    data = []
    for i, p in enumerate(room["posters"]):
        data.append((p, p.location.copy(), p.rotation_euler.copy(), T_RIP + i * 0.12,
                     Vector((rnd.uniform(-0.6, 0.6), rnd.uniform(-0.6, 0.6), 0)), rnd.uniform(-1, 1)))
    def f(t):
        for p, l0, r0, ts, dv, spin in data:
            if t < ts:
                p.location, p.rotation_euler = l0, r0
                continue
            u = min(1.0, (t - ts) / 1.6)
            inward = Vector((-math.sin(r0.z) * 0 + (-1.0 if abs(r0.z) > 0.1 else 0.0), -1.0 if abs(r0.z) < 0.1 else 0.0, 0))
            pos = l0 + inward * (1.8 * ease_out(u, 1.6)) + dv * u
            pos.z = max(0.02, l0.z + 1.0 * math.sin(math.pi * u * 0.6) - 2.6 * u * u)
            p.location = pos
            p.rotation_euler = (r0.x + spin * 4.0 * u + (R_(-90) * ease_in(u) if pos.z < 0.05 else 0), r0.y + spin * 2.0 * u, r0.z + spin * 3.0 * u)
    tickers.append(f)


# 이불 망토 (7번 줄: Blanket over my head)
def hood(ch, t_on=-1, t_off=1e9):
    bl = W.M("BRBlanket", (52, 96, 170), 0.85)
    bpy.ops.mesh.primitive_uv_sphere_add(radius=1, segments=32, ring_count=16)
    o = bpy.context.active_object
    o.scale = (0.42, 0.36, 0.55)
    bpy.ops.object.transform_apply(scale=True)
    # 앞쪽 반을 잘라 얼굴이 보이게
    import bmesh
    bm = bmesh.new()
    bm.from_mesh(o.data)
    bmesh.ops.delete(bm, geom=[f_ for f_ in bm.faces if f_.calc_center_median().y < -0.12], context="FACES")
    bm.to_mesh(o.data)
    bm.free()
    sol = o.modifiers.new("th", "SOLIDIFY")
    sol.thickness = 0.03
    o.data.materials.append(bl)
    bpy.ops.object.shade_smooth()
    o.parent = ch.neck
    o.location = (0, 0.06, 0.12)
    tickers.append(lambda t: setattr(o, "hide_render", not (t_on <= t < t_off)))


# ------------------------------------------------------------------ 카메라
cam = look.camera((0, 0, 1.5), (1, 0, 1.5), lens=20)
MARG = 0.22


def inside(p, tgt):
    """카메라가 방 밖(벽 너머)이면 목표 쪽으로 당겨서 방 안에 둠"""
    p = Vector(p)
    for _ in range(40):
        ok = (BR.X0 + MARG < p.x < BR.X1 - MARG) and (BR.Y0 + MARG < p.y < BR.Y1 - MARG) and (0.1 < p.z < BR.H - MARG)
        if ok:
            return p
        p = p + (Vector(tgt) - p) * 0.06
    return p


CAMREC = {}      # 프레임 -> (위치, 바라보는 방향, 초점 점) : 가림 검사·이동 기록용


def key_camera(fn):
    """fn(u) -> (위치, 목표, roll, 렌즈[, 조리개, 초점 점]) — 2026-12-03: 매 프레임 초점 거리·조리개도 키 (SensBlox 동적 초점)"""
    cam.data.dof.use_dof = True
    prev_rot = None
    for fr in range(f0, f1 + 1):
        u = (fr - f0) / max(1, f1 - f0)
        p, tgt, roll, ln, fs, fp = SB.unpack(fn(u))
        p = inside(p, tgt)
        cam.location = p
        look.aim(cam, tgt, roll)
        if prev_rot is not None:          # 회전값이 프레임 사이에서 360도 튀지 않게 (튀면 모션블러로 화면이 번짐 — 거의 수직 조감도에서 생김)
            e_ = cam.rotation_euler.copy()
            e_.make_compatible(prev_rot)
            cam.rotation_euler = e_
        prev_rot = cam.rotation_euler.copy()
        cam.data.lens = ln
        cam.data.dof.focus_distance = max(0.2, (fp - p).length)
        cam.data.dof.aperture_fstop = fs
        cam.keyframe_insert("location", frame=fr)
        cam.keyframe_insert("rotation_euler", frame=fr)
        cam.data.keyframe_insert("lens", frame=fr)
        cam.data.keyframe_insert("dof.focus_distance", frame=fr)
        cam.data.keyframe_insert("dof.aperture_fstop", frame=fr)
        CAMREC[fr] = (p.copy(), (Vector(tgt) - p).normalized(), Vector(fp).copy(), ln, fs)
    for ad in (cam.animation_data, cam.data.animation_data):
        act = ad.action if ad else None
        for fc in (act.fcurves if act is not None and hasattr(act, "fcurves") else []):
            for kp in fc.keyframe_points:
                kp.interpolation = "LINEAR"
    # 카메라 이동 기록: 컷 전체 이동 거리(m)·방향 회전(도)·최소 프레임당 이동 (정지해 보이는지)
    frs = sorted(CAMREC)
    dist = sum((CAMREC[a][0] - CAMREC[b][0]).length for a, b in zip(frs, frs[1:]))
    rot = sum(math.degrees(CAMREC[a][1].angle(CAMREC[b][1], 0.0)) for a, b in zip(frs, frs[1:]))
    still_run, run = 0, 0
    for a, b in zip(frs, frs[1:]):
        mv = (CAMREC[a][0] - CAMREC[b][0]).length
        ang = math.degrees(CAMREC[a][1].angle(CAMREC[b][1], 0.0))
        run = run + 1 if (mv < 0.002 and ang < 0.05) else 0
        still_run = max(still_run, run)
    log = dict(shot=shot, dist_m=round(dist, 2), rot_deg=round(rot, 1), lens=[round(CAMREC[f][3], 1) for f in (frs[0], frs[len(frs) // 2], frs[-1])],
               fstop=[round(CAMREC[f][4], 1) for f in (frs[0], frs[len(frs) // 2], frs[-1])], still_frames=still_run)
    os.makedirs(os.path.join(OUT, "camlog"), exist_ok=True)
    json.dump(log, open(os.path.join(OUT, "camlog", f"{shot}.json"), "w", encoding="utf-8"), ensure_ascii=False)
    print("CAMLOG", json.dumps(log, ensure_ascii=False))


def fdist(fh, lens):
    return fh * lens / 36.0


def at(tgt, az, el, fh, lens):
    a_, e_ = R_(az), R_(el)
    d = Vector((math.cos(e_) * math.cos(a_), math.cos(e_) * math.sin(a_), math.sin(e_)))
    return Vector(tgt) + d * fdist(fh, lens)


NO_WIDE = ("c01", "c08", "c11")
FHK = 1.0 if shot in NO_WIDE else 1.45          # 전신이 다 나오게 더 멀리 (사용자: 방 안도 전신 와이드)


def dolly(tg0, tg1, az0, az1, el0, el1, fh0, fh1, lens0=18, lens1=None, ease=SB.glide):
    lens1 = lens1 or lens0
    fh0, fh1 = fh0 * FHK, fh1 * FHK
    def fn(u):
        e = ease(u)
        tg = lerp(tg0, tg1, e)
        ln = mixf(lens0, lens1, e)
        return at(tg, mixf(az0, az1, e), mixf(el0, el1, e), mixf(fh0, fh1, e), ln), tg, 0, ln
    return fn


def path(p0, p1, t0_, t1_, lens=(20, 20), ease=SB.glide):
    def fn(u):
        e = ease(u)
        return lerp(p0, p1, e), lerp(t0_, t1_, e), 0, mixf(lens[0], lens[1], e)
    return fn


def shaky(fn, amp_fn, freq=13.0):
    def f(u):
        p, t_, r, l_, fs, fp = SB.unpack(fn(u))
        tt = T0 + u * DUR
        a = amp_fn(tt)
        p = p + Vector((a * math.sin(tt * freq), a * math.sin(tt * freq * 1.3 + 1), a * 0.6 * math.sin(tt * freq * 0.7 + 2)))
        return p, t_, r + 60 * a * math.sin(tt * freq * 0.5), l_, fs, fp
    return f


def pulse(t0_, amp=0.05, decay=3.0):
    return lambda t: 0.0 if t < t0_ else amp * math.exp(-(t - t0_) * decay)


def _tgt(tg, t):
    return Vector(tg(t)) if callable(tg) else Vector(tg)


def orb(tg, az0, az1, el0, el1, d0, d1, lens0=24, lens1=None, ease=SB.glide, lag=0.0):
    """영화 구도용 (전신 와이드 배율 없음): 목표(고정 또는 t->위치)를 방위각·높이각·거리로 돌며 이동"""
    lens1 = lens1 or lens0
    def fn(u, t):
        e = ease(u)
        T = _tgt(tg, t)
        a_, e_ = R_(mixf(az0, az1, e)), R_(mixf(el0, el1, e))
        d = mixf(d0, d1, e)
        return T + Vector((math.cos(e_) * math.cos(a_), math.cos(e_) * math.sin(a_), math.sin(e_))) * d, T, 0, mixf(lens0, lens1, e)
    return fn


def move2(p0, p1, tg0, tg1, lens=(24, 24), ease=SB.glide):
    def fn(u, t):
        e = ease(u)
        P0, P1 = _tgt(p0, t), _tgt(p1, t)
        return lerp(P0, P1, e), lerp(_tgt(tg0, t), _tgt(tg1, t), e), 0, mixf(lens[0], lens[1], e)
    return fn


def seq(parts):
    """한 컷 안에서 여러 구도로 끊어 감: [(시작 시각, fn(u, t)), ...] -> key_camera 용 fn(u)"""
    parts = sorted(parts, key=lambda q: q[0])
    def fn(u):
        t = T0 + u * DUR
        i = max([0] + [j for j, q in enumerate(parts) if q[0] <= t])
        ts = max(T0, parts[i][0])
        te = parts[i + 1][0] if i + 1 < len(parts) else T0 + DUR
        return parts[i][1](clamp01((t - ts) / max(1e-6, te - ts)), t)
    return fn


def smooth_tg(fn_t, w=0.12, n=5):
    """따라가는 목표점을 시간축으로 평균 (고개 경련에 카메라가 같이 떨지 않게)"""
    cache = {}
    def g(t):
        k = round(t, 4)
        if k not in cache:
            acc = Vector((0, 0, 0))
            for i in range(n):
                acc += Vector(fn_t(t + w * (i / (n - 1) - 0.5)))
            cache[k] = acc / n
        return cache[k]
    return g


def flash_light(name, loc, rgb, t0, peak=1800.0, decay=4.0):
    lo = look.point(name, loc, 0, rgb, 0.5)
    def f(t):
        lo.data.energy = 0.0 if t < t0 else peak * math.exp(-(t - t0) * decay)
    tickers.append(f)
    return lo


# 자주 쓰는 자리
BEDC = Vector((BR.BED_X, (BR.BED_Y0 + BR.BED_Y1) / 2, 1.2))
H_BED = (BR.BED_X + 0.05, 3.75)                # 침대 위 하루 (베개 앞)
M_STAND = (-2.3, 0.95)                         # 침대에서 나온 괴물
H_FLOOR = (-0.6, 0.35)                         # 바닥에 선 하루 (괴물과 옷장 사이)
CLOSET = Vector((room["CL_FRONT"], room["CL_CY"], 1.5))
fn = None
default_doors()
fingers(t_out=T_BLAST)
shadow_body(T_BLAST - 0.1, L(46) + 0.2, L(49) + 0.9)
poster_tick()


def haru_bed(emo=(("평온", 0.8),), extra=(), face=(0, -1), hood_on=False, flash=None):
    h, tl = add("Haru", "하루", H_BED, face, emo=emo, extra=[sit_on(BR.MAT_TOP)] + list(extra))
    if hood_on:
        hood(h)
    if flash:
        flashlight(h, flash)
    return h


# 낮은 포복 팔 경로 (어깨 sf,ss / 팔꿈치 el,elt / 손목 wr): 손끝이 바닥 위 4cm 를 지나게 격자 탐색으로 푼 값 (2026-12-02)
CR_PULL_PATH = [(170, 40, 70, -90, 30), (190, 50, 80, -110, 10), (190, 55, 80, -110, -10), (195, 60, 80, -110, -30), (195, 70, 90, -110, -30), (205, 75, 100, -110, -30), (210, 85, 110, -110, -30), (210, 100, 120, -105, -30), (210, 115, 130, -100, -30)]     # 앞으로 짚은 손 -> 몸 옆까지 끌어당김 (팔꿈치는 옆·위로 접힘)
CR_REACH_PATH = [(210, 115, 130, -100, -30), (210, 110, 130, -95, -10), (210, 100, 125, -95, -10), (210, 90, 120, -95, 0), (210, 80, 115, -100, 10), (195, 70, 95, -100, -10), (195, 60, 85, -105, -10), (190, 55, 85, -105, 10), (185, 40, 70, -110, 20)]   # 끌어당긴 팔 -> 손을 살짝 들어 다시 앞으로 뻗기


def _arm_q(q, cu):
    return dict(sh=(q[0], q[1]), el=q[2], elt=q[3], wr=q[4], curl=cu)


def _arms(side, q, cu):
    return {"sh" + side: (q[0], q[1]), "el" + side: q[2], "elt" + side: q[3], "wr" + side: q[4], "curl" + side: cu}


# 2026-12-02: 예전 엎드림은 손이 몸보다 훨씬 아래라 몸이 공중에 뜸 -> 손끝이 바닥 높이인 포복 자세로 교체
PZ["prone"] = dict(PZ["prone"], kn=6, th=-2, **_arm_q(CR_PULL_PATH[-1], 0.85))    # 다리는 바닥에 쭉 (무릎 굽히면 발이 프레임에 닿음)
for _k in ("shL", "shR", "elL", "elR", "eltL", "eltR", "wrL", "wrR", "curlL", "curlR"):
    PZ["prone"].pop(_k, None)
PZ["prone_reach"] = dict(PZ["prone"], **_arms("R", CR_PULL_PATH[0], 0.6))
PZ["prone_both"] = dict(PZ["prone"], **_arms("R", CR_PULL_PATH[0], 0.6), **_arms("L", CR_PULL_PATH[0], 0.6))
PZ["sleep"] = dict(PZ["prone"], neck=-18, head=-6, jaw=0, curl=0.35)
PZ["sleep_floor"] = dict(PZ["sleep"], sh=(150, 80), el=70, elt=-100, wr=0, curl=0.3)   # 손을 머리 양옆 바닥에 (손목 높이 0.11m, 격자 탐색)     # 12-03 사용자 "누운 괴물 손이 잘려 안 보임": c35·c36 전용 (침대 밑 c37·c38 은 그대로)
if os.environ.get("SLEEP_ARM"):
    PZ["sleep_floor"].update({k: (tuple(v) if isinstance(v, list) else v) for k, v in json.loads(os.environ["SLEEP_ARM"]).items()})

# 2026-12-02 사용자: "팔다리가 굳어 있다", "앉은 다리가 아니라 발이 반대로 꺾였다" -> 모든 서기·앉기 자세는 발을 바닥에 둔 다리 IK (무릎이 앞으로)
#  hz: 엉덩이 피벗 높이(크기 1 기준, 똑바로 서면 ~1.55), fLx/fLy·fRx/fRy: 몸 기준 발 자리(-y 가 앞), ik: 다리 IK 비중
for _k in ("prone", "prone_reach", "prone_both", "sleep", "sleep_floor"):
    PZ[_k].update(ik=0.0, hz=0.4, fLx=-0.25, fLy=1.45, fRx=0.25, fRy=1.45)
_FT = dict(ik=1.0, fLx=-0.24, fLy=-0.02, fRx=0.24, fRy=-0.02, lL=0.0, lR=0.0, life=1.0)
PZ["stand"] = dict(MO.POSES["stand"], hz=1.52, **_FT)
PZ["lurk"] = dict(_FT, hip=30, spine=14, chest=12, neck=-30, head=-26, jaw=20, sh=(62, -10), el=30, wr=-20, curl=0.6, spread=8,
                  hz=1.22, fLx=-0.3, fLy=-0.14, fRx=0.3, fRy=0.06)
PZ["rise1"] = dict(_FT, hip=58, spine=12, chest=6, neck=-48, head=-30, jaw=14, sh=(95, 22), el=24, wr=-30, curl=0.7, spread=8,
                   hz=0.95, fLx=-0.3, fLy=0.12, fRx=0.3, fRy=0.2, life=0.5)
# 포효: 몸을 활짝 펴고 팔을 크게 벌려 발톱을 세움 (rage = 머리 흔들기·발톱 떨기)
PZ["roar"] = dict(_FT, hip=-4, spine=-6, chest=-12, neck=-6, head=-20, jaw=30, sh=(35, -95), el=35, wr=-20, curl=0.35, spread=8,
                  hz=1.5, fLx=-0.3, fLy=-0.2, fRx=0.3, fRy=0.14, rage=1.0)
PZ["roar2"] = dict(PZ["roar"], shL=(42, -92), shR=(22, -102), elL=45, elR=28, fLy=0.12, fRy=-0.22, twist=-8)
# "even louder": 얼굴을 앞으로 쭉 내밀며 덮치듯
PZ["lunge"] = dict(_FT, hip=20, spine=10, chest=6, neck=-30, head=-30, jaw=30, sh=(55, -80), el=45, wr=-25, curl=0.45, spread=8,
                   hz=1.32, fLx=-0.34, fLy=-0.38, fRx=0.32, fRy=0.22, rage=1.2)
# 쪼그려 앉아 두 손으로 머리를 움켜쥐고 흐느낌 — 얼굴은 가리지 않음 (2026-12-02 사용자: 좌절하듯 머리를 잡고 흐느낄 때 얼굴이 보이게)
#  팔 값은 블렌더에서 손목이 정수리 옆·뒤에 오고 팔이 얼굴 앞을 지나지 않게 풀어 둔 값
PZ["cower"] = dict(_FT, hip=-12, spine=28, chest=24, neck=6, head=-6, jaw=8, wr=-55, curl=0.85, spread=12,
                   shL=(123, -10), shR=(123, -10), elL=130, elR=130, eltL=-10, eltR=-10,
                   hz=0.42, fLx=-0.32, fLy=-0.36, fRx=0.32, fRy=-0.36, life=0.25, sob=1.0)
PZ["peek"] = dict(PZ["cower"], neck=-2, head=-12, jaw=12, curlL=0.7, curlR=0.75, sob=0.7)
PZ["cower_up"] = dict(PZ["cower"], neck=-12, head=-8, spine=20, chest=16, shL=(110, -4), shR=(110, -4), elL=100, elR=100,
                      eltL=0, eltR=0, wr=-10, jaw=6, hz=0.5, life=0.4)
PZ["point"] = dict(PZ["lurk"], shR=(88, 6), elR=4, curlR=0.1, wrR=0, shL=(40, 16), elL=50, hz=1.28, life=0.6)
PZ["guard"] = dict(_FT, hip=8, spine=8, chest=4, neck=-12, head=-8, jaw=8, sh=(40, -80), el=30, curl=0.55, spread=8,
                   hz=1.36, fLx=-0.38, fLy=-0.12, fRx=0.38, fRy=0.1)
PZ["laugh"] = dict(PZ["stand"], head=-14, neck=-10, sh=(14, 24), el=60, curl=0.5)
PZ["leap"] = dict(PZ["lurk"], hip=40, sh=(40, -60), el=40, hz=1.1, air=0.35, lL=0.25, lR=0.15, fLy=0.25, fRy=-0.25)
# 바닥에 앉기: 무릎을 세우고 발바닥은 바닥에 (이전: 다리를 쭉 뻗고 무릎이 뒤로 꺾임)
_SIT = dict(ik=1.0, hz=0.45, fLx=-0.34, fLy=-1.15, fRx=0.34, fRy=-1.2, th=70, kn=60, spread=14, life=0.5)
PZ["sit"] = dict(hip=-4, spine=10, chest=8, neck=-6, head=4, jaw=0, sh=(18, 22), el=40, curl=0.4, **_SIT)
PZ["slump"] = dict(hip=6, spine=22, chest=18, neck=10, head=22, jaw=0, sh=(8, 14), el=30, curl=0.5, **_SIT)
PZ["scratch"] = dict(PZ["sit"], shR=(70, 10), elR=40, wrR=-30, curlR=0.8)
MC = (-2.05, 1.05)        # 침대에서 나와 하루 앞까지 다가온 괴물 자리 (c14 끝 ~ c19)


def path_pose(tab, u):
    x = max(0.0, min(1.0, u)) * (len(tab) - 1)
    i = min(len(tab) - 2, int(x))
    f = x - i
    return tuple(mixf(a, b, f) for a, b in zip(tab[i], tab[i + 1]))


def crawl_keys(t0, t1, y0, y1, n, settle=None):
    """낮은 포복 (2026-12-02 다시): 바닥을 짚은 손은 몸이 나아가는 동안 제자리에 고정 (미끄러지지 않게).
    한 번에 한 팔: 앞 40% = 그 팔을 살짝 들어 앞으로 뻗기 (몸 멈춤), 뒤 60% = 두 손 다 짚은 채 몸이 앞으로.
    손 위치는 포복 경로 좌표 u (0 = 앞으로 뻗음, 클수록 몸 쪽) — 몸이 d 만큼 가면 짚은 손은 u 가 d/(1.3*MS) 만큼 늘어남"""
    keys = []
    fr = 1 / 30.0
    d = abs(y0 - y1) / n
    du = d / (1.3 * MS)
    def arm_q(u, lift):
        q = path_pose(CR_PULL_PATH, u)
        return (q[0] + 9 * lift, q[1], q[2] - 5 * lift, q[3], q[4])
    t = t0
    Ts = (t1 - t0) / n
    last = None
    while t <= t1 + 1e-6:
        k = min(n - 1, int((t - t0) / Ts))
        u = (t - t0) / Ts - k
        if t >= t1 - 1e-6:
            k, u = n - 1, 1.0
        act = 1 if k % 2 == 0 else -1
        p = dict(PZ["prone"])
        w = smooth((u - 0.4) / 0.6) if u >= 0.4 else 0.0
        for s_ in (-1, 1):
            sd = "L" if s_ < 0 else "R"
            if s_ == act:
                if u < 0.4:
                    v = smooth(u / 0.4)
                    q, cu = arm_q(2 * du * (1 - v), math.sin(math.pi * v)), 0.45 + 0.1 * v
                else:
                    q, cu = arm_q(du * w, 0.0), 0.75
            else:
                start = du if k > 0 or True else 0.0
                q, cu = arm_q(du + du * w, 0.0), 0.8
            p["sh" + sd] = (q[0], q[1])
            p["el" + sd], p["elt" + sd], p["wr" + sd], p["curl" + sd] = q[2], q[3], q[4], cu
        prog = (k + w) / n
        p["twist"] = act * 6 * math.sin(math.pi * u)
        p["tilt"] = -act * 4 * math.sin(math.pi * u)
        p["neck"] = PZ["prone"]["neck"] - 5 * math.sin(math.pi * u)
        keys.append((t, p, BR.BED_X, mixf(y0, y1, prog) + HY, 0.0, ZPRONE))
        last = p
        t += fr
    if settle:                     # 다 나온 뒤: 손은 짚은 자리 그대로, 고개만 들어 정면을 봄
        q = dict(last, neck=PZ["prone"]["neck"] - 8, jaw=14, twist=0, tilt=0)
        keys.append((settle[0], q, BR.BED_X, y1 + HY, 0.0, ZPRONE))
    return keys


def claw_scratch(side="R", period=0.8, phase=0.0, reach=0.15):
    """바닥 긁기 (2026-12-02 사용자: 부채질 같다 -> 다시): 손끝이 바닥에 닿는 포복 경로(CR_PULL_PATH)를 따라
    70% 동안 손을 몸 쪽으로 15cm 쯤 끌며 손가락을 오므리고, 30% 동안 살짝 들어 앞으로 되돌림 (손끝이 옆으로 휘젓지 않게)"""
    def ex(p, t):
        u = (t / period + phase) % 1.0
        if u < 0.7:
            v = smooth(u / 0.7)
            a, lift, curl = reach * v, 0.0, 0.5 + 0.15 * v
        else:
            v = smooth((u - 0.7) / 0.3)
            a, lift, curl = reach * (1 - v), math.sin(math.pi * v), 0.65 - 0.15 * v
        q = path_pose(CR_PULL_PATH, a)
        p["sh" + side] = (q[0] + 7 * lift, q[1])
        p["el" + side], p["elt" + side], p["wr" + side], p["curl" + side] = q[2] - 4 * lift, q[3], q[4], curl
    return ex


def bumble_under(t_from=-1, pose="prone", head_y=UNDER_HEAD_Y, tremble=lambda t: 0.0):
    return monster([prone_key(t_from, head_y=head_y, pose=pose)], tremble)


def bumble_sleep_under():
    return monster([(-1, "sleep", BR.BED_X, UNDER_HEAD_Y + HY, 0.0, ZPRONE)])


# ================================================================== 컷
if shot == "c01":
    # 훅: 어두운 침대 밑에서 하얀 얼굴(검은 눈구멍·찢어진 미소)이 카메라 쪽으로 미끄러져 나옴
    # 2026-12-02 사용자: 쓰윽 미끄러지지 말고 팔로 낮은 포복하며 기어 나오게 — 팔을 번갈아 뻗어 짚고 끌어당길 때만 몸이 앞으로
    monster(crawl_keys(0.0, 1.5, UNDER_HEAD_Y + 0.8, UNDER_HEAD_Y - 0.05, 3, (2.55, UNDER_HEAD_Y - 0.15)))
    haru_bed(emo=(("평온", 0.5),))
    hz = Vector((BR.BED_X, UNDER_HEAD_Y - 0.1, 0.32))
    fn = shaky(dolly(hz + Vector((0, 0.2, 0.2)), hz, 268, 272, 7, 2, 3.4, 1.9, 20, 24, ease=lambda u: ease_out(u, 1.6)),
               pulse(1.4, 0.03, 2.5))
elif shot == "c02":
    m = monster([prone_key(-1, head_y=UNDER_HEAD_Y - 0.15, pose="prone_reach")])
    haru_bed(emo=(("평온", 0.5),))
    fn = dolly(Vector((-2.0, 2.4, 0.9)), Vector((-2.0, 2.6, 1.0)), 292, 286, 16, 22, 3.6, 4.6, 18)
elif shot == "c03":
    bumble_under(pose="prone", head_y=UNDER_HEAD_Y + 0.4)
    haru_bed(emo=((0, "평온", 0.6), (L(3) + 0.3, "기쁨", 0.5)))
    tg = Vector((H_BED[0], H_BED[1] - 0.3, 1.55))
    fn = dolly(tg, tg, 302, 312, 12, 10, 3.2, 2.9, 20)
elif shot == "c04":
    scr = claw_scratch("R", 0.85)          # 손가락이 바닥을 긁음
    monster([prone_key(-1, head_y=UNDER_HEAD_Y + 0.5, pose="prone_reach")], extra=scr)     # 어깨가 침대 다리 줄을 피하게 조금 더 안쪽
    haru_bed(emo=(("의심", 0.6),))
    tg = Vector((BR.BED_X + 0.1, 1.6, 0.26))             # 침대 프레임 아래로 얼굴이 보이게 낮게 (2026-12-02)
    fn = dolly(tg, tg + Vector((0, 0.1, 0.04)), 250, 272, 2, 3, 2.4, 2.7, 18)
elif shot == "c05":
    scr = claw_scratch("R", 0.75, 0.3)
    monster([prone_key(-1, head_y=UNDER_HEAD_Y + 0.5, pose="prone_reach")], extra=scr)     # 어깨가 침대 다리 줄을 피하게 조금 더 안쪽
    haru_bed(emo=((0, "놀람", 0.8), (L(5) + 0.8, "공포", 0.6)))
    tg = Vector((BR.BED_X, 2.9, 1.15))
    fn = dolly(tg, tg, 318, 302, 15, 13, 3.8, 3.4, 18)
elif shot == "c06":
    monster([prone_key(-1, head_y=UNDER_HEAD_Y + 0.3, pose="prone_both")])
    haru_bed(emo=(("의심", 0.7),), face=(0.8, -0.6))
    # 침대 옆 낮은 곳: 침대 밑에 길게 엎드린 괴물 전신(머리·상체·하체) + 위에 앉은 하루를 한 화면에
    fn = path(Vector((1.25, 2.35, 0.45)), Vector((1.05, 2.85, 0.5)), Vector((-2.2, 3.0, 1.15)), Vector((-2.2, 3.2, 1.2)), lens=(24, 24))
elif shot == "c07":
    bumble_under(head_y=UNDER_HEAD_Y + 0.6)
    def hold(c, t):
        arm(c, 1, -62, -6)
        arm(c, -1, -40, 10)
    h = haru_bed(emo=((0, "결심", 0.7),), extra=[hold], hood_on=True, flash=lambda t: ramp(t, L(8) - 0.3, L(8)))
    tg = Vector((H_BED[0], H_BED[1] - 0.3, 1.55))
    fn = dolly(tg, tg, 276, 282, 13, 9, 4.6, 3.1, 18, ease=lambda u: ease_out(u, 1.4))
elif shot == "c08":
    haru_bed()
    ck = Vector((BR.CLOCK.x, BR.CLOCK.y, 0.86))
    fn = dolly(ck, ck, 284, 272, 12, 8, 1.25, 0.98, 32)
elif shot == "c09":
    scr = claw_scratch("R", 0.7, 0.6)
    monster([prone_key(-1, head_y=UNDER_HEAD_Y + 0.5, pose="prone_reach")], extra=scr)     # 어깨가 침대 다리 줄을 피하게 조금 더 안쪽
    def hold(c, t):
        arm(c, 1, -62, -6)
    haru_bed(emo=(("공포", 0.7),), extra=[hold], hood_on=True, flash=lambda t: 1.0)
    tg = Vector((BR.BED_X + 0.2, 1.75, 0.28))
    fn = shaky(dolly(tg, tg, 330, 318, 2, 4, 2.6, 2.3, 18), lambda t: 0.012)
elif shot == "c10":
    bumble_under(head_y=UNDER_HEAD_Y)
    hp = (-1.55, 0.55)
    under = (BR.BED_X, UNDER_HEAD_Y, 0.45)
    h, tl = add("Haru", "하루", hp, facing(hp, under), emo=(("공포", 0.75),), extra=[crouch(), point_arm(None, 1, under) if False else (lambda c, t: None)])
    actors[-1][2].append(point_arm(h, 1, under))
    flashlight(h, lambda t: 1.0)
    tg = Vector((-1.9, 1.05, 0.65))
    fn = dolly(tg, tg, 236, 250, 14, 12, 3.3, 2.9, 18)
elif shot == "c11":
    m = bumble_under(head_y=UNDER_HEAD_Y - 0.05)
    hp = (-1.55, 0.55)
    under = (BR.BED_X, UNDER_HEAD_Y, 0.45)
    h, tl = add("Haru", "하루", hp, facing(hp, under), emo=(("공포", 0.9),), extra=[crouch()])
    actors[-1][2].append(point_arm(h, 1, under))
    T_ST = Wt(13, "stared")
    def flick(t):        # 등장 이펙트: 손전등이 지직거리다가 "stared" 에 확 켜짐
        if t >= T_ST:
            return 1.0 + 0.6 * math.exp(-(t - T_ST) / 0.15)
        return 0.08 if (math.sin(t * 47) + math.sin(t * 23.3)) > 0.6 else 0.75
    flashlight(h, flick, energy=320)
    hz = Vector((BR.BED_X, UNDER_HEAD_Y - 0.1, 0.3))
    fn = dolly(hz, hz, 256, 266, 3, 1, 1.9, 1.35, 24, ease=lambda u: ease_out(u, 1.5))
elif shot == "c12":
    monster([prone_key(L(14), head_y=UNDER_HEAD_Y, pose="prone_reach"), prone_key(L(14) + 2.2, head_y=UNDER_HEAD_Y - 0.65, pose="prone_reach")])
    hp = (-1.55, 0.55)
    under = (BR.BED_X, UNDER_HEAD_Y - 0.4, 0.45)
    h, tl = add("Haru", "하루", hp, facing(hp, under), emo=(("공포", 1.0),), extra=[crouch()])
    actors[-1][2].append(point_arm(h, 1, under))
    flashlight(h, lambda t: 1.0)
    tg = Vector((-1.95, 1.05, 0.6))
    fn = dolly(tg, tg, 202, 216, 10, 12, 3.2, 3.6, 18)
elif shot == "c13":
    monster([prone_key(-1, head_y=UNDER_HEAD_Y - 0.65, pose="prone_reach")])
    t_f = L(15) + 0.05
    h, tl = add("Haru", "하루", (-1.55, 0.55), facing((-1.55, 0.55), (BR.BED_X, 1.2)), emo=((0, "공포", 1.0),),
                extra=[move([(t_f, -1.55, 0.55, facing((-1.55, 0.55), (BR.BED_X, 1.2))), (t_f + 0.45, -1.05, -0.2, facing((-1.05, -0.2), (BR.BED_X, 1.2)))]),
                       lambda c, t: (crouch(lambda tt: 1.0 - ramp(tt, t_f, t_f + 0.3))(c, t) if t < t_f + 0.3 else sit_on(0.0)(c, t)),
                       lambda c, t: (arm(c, 1, -150, -10), arm(c, -1, -150, -10))])
    flashlight(h, lambda t: 1.0 if t < t_f + 0.2 else 0.0)
    tg = Vector((-1.5, 0.45, 0.75))
    fn = shaky(dolly(tg, tg, 236, 244, 15, 13, 3.8, 3.6, 18), pulse(t_f, 0.05, 2.5))
elif shot == "c14":
    # 2026-12-02 다시: 침대 밑에서 빠져나와 -> 무릎 세워 일어서며 몸을 펴 커짐 -> 두 걸음 다가오며 포효 -> "louder" 에 얼굴을 들이밂
    #  카메라: 하루 뒤 낮은 자리에서 시작해 괴물 얼굴로 빨려 들어감 (사용자: 소리칠 때 괴물 표정으로 다가가며 무서움 극대화)
    t_r = L(16)
    H0 = (-1.05, -0.2)
    yM = facing(MC, H0)
    monster([prone_key(t_r - 0.1, head_y=UNDER_HEAD_Y - 0.65, pose="prone_reach"),
             prone_key(t_r + 0.28, head_y=BR.BED_Y0 - 0.15 - HY, pose="prone_both"),
             (t_r + 0.62, "rise1", -2.18, 1.6, yM - 12, None),
             (t_r + 0.95, "roar", -2.13, 1.38, yM - 4, None),
             (t_r + 1.3, "roar2", -2.09, 1.2, yM, None),
             (t_r + 1.62, "lunge", MC[0], MC[1], yM, None),
             (t_r + 2.4, "lunge", MC[0], MC[1], yM, None)],
            tremble=lambda t: 0.3, scl=lambda t: mixf(MS, MS_UP, smooth(ramp(t, t_r + 0.3, t_r + 0.95))),
            steps=[(-1, t_r + 0.42, t_r + 0.66, 0.2), (1, t_r + 0.55, t_r + 0.82, 0.2),
                   (-1, t_r + 0.98, t_r + 1.2, 0.18), (1, t_r + 1.16, t_r + 1.4, 0.18), (-1, t_r + 1.42, t_r + 1.62, 0.15)])
    add("Haru", "하루", H0, facing(H0, MC), emo=(("공포", 1.0),),
        extra=[sit_on(0.0), lambda c, t: (arm(c, 1, -150, -10), arm(c, -1, -150, -10))])
    HV = Vector((H0[0], H0[1], 0.0))
    hd = smooth_tg(lambda t: mon_head(t), w=0.16)
    FAZ14 = math.degrees(math.atan2(-math.cos(R_(yM)), math.sin(R_(yM))))
    fwd14 = Vector((math.sin(R_(yM)), -math.cos(R_(yM)), 0.0))
    P0, TG0 = Vector((-2.5, -1.95, 0.55)), Vector((-1.75, 0.9, 0.85))
    def cam14(u, t):
        k = smooth(ramp(t, t_r + 0.55, t_r + 1.75))
        Fh = hd(t)
        dH = HV - Vector((Fh.x, Fh.y, 0.0))
        dH.z = 0
        dH.normalize()
        sd = Vector((-dH.y, dH.x, 0.0))
        P1 = Fh + dH * 1.35 + sd * 0.3 + Vector((0, 0, -0.3))
        P = P0.lerp(P1, ease_in(k, 1.4)) + Vector((0.18 * (t - T0), 0.0, 0.0)) * (1 - k)
        T = TG0.lerp(Fh, smooth(ramp(t, t_r + 0.4, t_r + 1.2)))
        return P, T, 0, mixf(20, 28, k)
    fn = shaky(seq([(T0, cam14)]), lambda t: pulse(t_r + 0.61, 0.05, 2.5)(t) + pulse(t_r + 1.43, 0.06, 2.2)(t))
else:
    pass
if shot in ("c15", "c16", "c17", "c18", "c19"):
    H0 = (-1.05, -0.2)
    yM = facing(MC, H0)
    FAZ = math.degrees(math.atan2(-math.cos(R_(yM)), math.sin(R_(yM))))     # 괴물 정면 방위각
    MCV = Vector((MC[0], MC[1], 0.0))
    hd = smooth_tg(lambda t: mon_head(t), w=0.2)
    fwd = Vector((math.sin(R_(yM)), -math.cos(R_(yM)), 0.0))
    side = Vector((-fwd.y, fwd.x, 0.0))
if shot == "c15":
    # 웅크려 머리를 감싸 쥐고 떪 (쪼그려 앉은 다리, 무릎이 앞으로)
    monster([(L(17) - 0.05, "lunge", MC[0], MC[1], yM, None), (L(17) + 0.65, "cower", MC[0], MC[1], yM, None)],
            tremble=lambda t: ramp(t, L(17) + 0.3, L(17) + 0.8), scl=MS_UP, steps=[(1, L(17) + 0.05, L(17) + 0.42, 0.12)])
    add("Haru", "하루", H0, facing(H0, MC), emo=((0, "공포", 0.8), (L(17) + 1.0, "놀람", 0.8)),
        extra=[sit_on(0.0), lambda c, t: (arm(c, 1, -150 + 110 * smooth(ramp(t, L(17) + 0.8, L(17) + 1.4)), -8), arm(c, -1, -150 + 110 * smooth(ramp(t, L(17) + 0.9, L(17) + 1.5)), -8))])
    t_b = Wt(17, "and")
    fn = seq([(T0, orb(MCV + Vector((0, 0, 0.8)), FAZ - 100, FAZ - 78, 9, 6, 3.2, 2.7, 22, 24)),
              (t_b, orb(hd, FAZ - 24, FAZ - 12, 6, 9, 1.35, 1.15, 28, 30))])
elif shot == "c16":
    monster([(-1, "cower", MC[0], MC[1], yM, None), (L(18) + 0.3, "peek", MC[0], MC[1], yM, None), (L(18) + 1.6, "peek", MC[0], MC[1], yM, None)],
            tremble=lambda t: 1.0, scl=MS_UP)
    add("Haru", "하루", H0, facing(H0, MC), emo=(("당황", 0.8),), extra=[sit_on(0.0)])
    t_b = L(18) + 0.85
    HC = Vector((H0[0], H0[1], 0.42))
    # A: 괴물 등 너머로 하루 (어깨 너머 숏)  B: 하루 눈높이에서 손가락 사이로 내다보는 괴물 얼굴
    fn = seq([(T0, move2(MCV + fwd * 0.25 - side * 1.6 + Vector((0, 0, 1.1)), MCV + fwd * 0.35 - side * 1.45 + Vector((0, 0, 1.05)), HC, HC, (22, 24))),
              (t_b, move2(lambda t: hd(t) + fwd * 0.85 - side * 0.3 + Vector((0, 0, -0.12)), lambda t: hd(t) + fwd * 0.7 - side * 0.25 + Vector((0, 0, -0.1)), hd, hd, (26, 28)))])
elif shot == "c17":
    t_u = L(19) + 0.2
    monster([(-1, "peek", MC[0], MC[1], yM, None), (L(19) + 0.2, "cower", MC[0], MC[1], yM, None),
             (L(20) + 0.6, "cower_up", MC[0], MC[1], yM, None)], tremble=lambda t: 0.7, scl=MS_UP)
    hp0, hp1 = H0, H_FLOOR
    add("Haru", "하루", hp0, facing(hp0, MC), emo=((0, "당황", 0.8), (L(20), "의심", 0.8)),
        extra=[move([(t_u + 0.4, hp0[0], hp0[1], facing(hp0, MC)), (t_u + 1.6, hp1[0], hp1[1], facing(hp1, MC))]),
               lambda c, t: sit_on(0.0)(c, t) if t < t_u else None, walk_legs(t_u + 0.4, t_u + 1.6)])
    hpos = lambda t: lerp(Vector((hp0[0], hp0[1], 0.55)), Vector((hp1[0], hp1[1], 0.6)), smooth(ramp(t, t_u + 0.4, t_u + 1.6)))
    mid = lambda t: (hpos(t) + MCV + Vector((0, 0, 0.6))) / 2
    t_b, t_c = L(20), L(20) + 1.45
    HF = Vector((hp1[0], hp1[1], 0.0))
    dHM = (MCV - HF).normalized()
    # A: 낮은 옆자리에서 일어나는 하루 전신  B: 걸어가는 하루를 옆에서 따라가는 둘 숏  C: 하루 어깨 너머로 내려다본 작아진 괴물
    fn = seq([(T0, orb(lambda t: hpos(t), FAZ + 85, FAZ + 75, 6, 8, 2.5, 2.2, 22)),
              (t_b, orb(mid, FAZ - 95, FAZ - 80, 9, 11, 3.6, 3.3, 20)),
              (t_c, move2(HF - dHM * 1.7 + Vector((0, 0, 1.9)) + Vector((-dHM.y, dHM.x, 0)) * 1.7, HF - dHM * 1.45 + Vector((0, 0, 1.8)) + Vector((-dHM.y, dHM.x, 0)) * 1.55,
                          MCV + Vector((0, 0, 0.55)), MCV + Vector((0, 0, 0.65)), (22, 24)))])
elif shot == "c18":
    yP = facing(MC, CLOSET)
    monster([(-1, "cower_up", MC[0], MC[1], yM, None), (L(22) - 0.1, "cower_up", MC[0], MC[1], yM, None),
             (L(22) + 0.5, "point", MC[0], MC[1], yP, None), (L(22) + 2.4, "point", MC[0], MC[1], yP, None)],
            tremble=lambda t: 0.8, scl=MS_UP, steps=[(1, L(22) - 0.05, L(22) + 0.35, 0.12), (-1, L(22) + 0.2, L(22) + 0.55, 0.12)])
    add("Haru", "하루", H_FLOOR, facing(H_FLOOR, MC), emo=((0, "의심", 0.8), (L(22) + 0.5, "놀람", 0.7)),
        extra=[(lambda c, t: setattr(c.root.rotation_euler, "z", R_(mixf(facing(H_FLOOR, MC), facing(H_FLOOR, CLOSET), smooth(ramp(t, L(22) + 0.6, L(22) + 1.4))))))])
    HF = Vector((H_FLOOR[0], H_FLOOR[1], 0.0))
    dHM = (MCV - HF).normalized()
    t_b, t_c = L(22), L(22) + 1.15
    # A: 하루 눈높이에서 속삭이는 괴물 얼굴  B: 괴물 팔 뒤에서 손끝이 가리키는 쪽 (하루 너머 옷장)  C: 옷장 쪽에서 돌아보는 하루 전신
    sH = Vector((-dHM.y, dHM.x, 0.0))
    fn = seq([(T0, move2(lambda t: hd(t) - dHM * 1.05 + sH * 0.65 + Vector((0, 0, -0.3)), lambda t: hd(t) - dHM * 0.85 + sH * 0.55 + Vector((0, 0, -0.28)), hd, hd, (26, 30))),
              (t_b, move2(Vector((MC[0] + 0.4, MC[1] - 2.25, 1.35)), Vector((MC[0] + 0.7, MC[1] - 2.05, 1.3)),
                          Vector((MC[0] + 1.0, MC[1] - 0.25, 1.2)), Vector((MC[0] + 1.2, MC[1] - 0.2, 1.15)), (20, 22))),
              (t_c, move2(HF + Vector((2.3, -0.55, 0.55)), HF + Vector((2.0, -0.45, 0.6)), HF + Vector((-0.3, 0.1, 0.75)), HF + Vector((-0.4, 0.15, 0.8)), (22, 24)))])
elif shot == "c19":
    yP = facing(MC, CLOSET)
    monster([(-1, "point", MC[0], MC[1], yP, None)], tremble=lambda t: 0.8, scl=MS_UP)
    add("Haru", "하루", H_FLOOR, facing(H_FLOOR, CLOSET), emo=(("공포", 0.7),))
    gap = Vector((room["CL_FRONT"], room["CL_CY"] + 0.05, 1.5))
    fP = Vector((math.sin(R_(yP)), -math.cos(R_(yP)), 0.0))
    def cl(u, t):
        e = smooth(u)
        p0, p1 = Vector((-0.4, -2.0, 1.7)), Vector((2.2, -0.1, 1.55))
        t0_, t1_ = Vector((-1.2, 0.6, 1.4)), gap
        k = smooth(clamp01(u * 1.6))
        return lerp(p0, p1, ease_in(u, 1.3)), lerp(t0_, t1_, k), 0, mixf(17, 24, e)
    # A: "I'm scared of that" 겁에 질린 괴물 얼굴 (낮은 앞)  B: 하루 뒤에서 옷장 틈으로 (기존)
    fn = seq([(T0, move2(lambda t: hd(t) + Vector((1.25, 0.8, -0.45)), lambda t: hd(t) + Vector((1.0, 0.65, -0.4)), hd, hd, (26, 30))),
              (L(24), cl)])
# 2026-12-02 사용자: "카메라 구도가 너무 일정해서 재미가 없다 — 괴물도 나오고 하루도 나오고 바뀌어 가며 영화 같은 구도"
#  -> 대사 단위로 컷 안에서 구도를 끊어 감 (괴물 얼굴 / 하루 전신 / 어깨 너머 / 둘 숏), 모든 구도에서 카메라는 계속 움직임
def _hd():
    return smooth_tg(lambda t: mon_head(t), w=0.2)


def _haru_mid(pos, z=0.45):
    return Vector((pos[0], pos[1], z))


if shot == "c20":
    MS_ = (-2.0, 0.65)
    HS_ = (-0.45, -0.25)
    monster([(-1, "sit", MS_[0], MS_[1], facing(MS_, HS_), -1.62 * 0.9 + 0.22)], scl=MS_UP)
    add("Haru", "하루", HS_, facing(HS_, MS_), emo=((0, "의심", 0.6), (L(28), "놀람", 0.6)), extra=[sit_on(0.0)])
    hd = _hd()
    FA = math.degrees(math.atan2(HS_[1] - MS_[1], HS_[0] - MS_[0]))          # 괴물 정면(하루 쪽) 방위각
    mid = Vector(((MS_[0] + HS_[0]) / 2, (MS_[1] + HS_[1]) / 2, 0.6))
    # A: "His name was Bumble" 괴물 얼굴 낮은 앵글  B: 둘을 옆에서 (침대 밑 어둠이 뒤로)
    fn = seq([(T0, orb(hd, FA + 38, FA + 22, 4, 6, 2.2, 1.85, 26, 28)),
              (L(28), orb(mid, FA - 90, FA - 75, 12, 10, 3.7, 3.3, 22))])
elif shot in ("c21", "c22", "c23", "c24", "c25", "c26"):
    MS_ = (-2.0, 0.65)
    HS_ = (-0.45, -0.25)
    ZS = -1.62 * 0.9 + 0.22
    FA = math.degrees(math.atan2(HS_[1] - MS_[1], HS_[0] - MS_[0]))
    if shot == "c21":
        def scr(p, t):
            k = 0.5 + 0.5 * math.sin(t * 8)
            p["curlR"] = 0.4 + 0.5 * k
            p["elR"] = 40 + 20 * k
        monster([(-1, "sit", MS_[0], MS_[1], facing(MS_, HS_), ZS), (L(30) - 0.2, "sit", MS_[0], MS_[1], facing(MS_, HS_), ZS),
                 (L(30) + 0.4, "scratch", MS_[0], MS_[1], facing(MS_, HS_), ZS)], extra=lambda p, t: scr(p, t) if t > L(30) + 0.4 else None, scl=MS_UP)
        add("Haru", "하루", HS_, facing(HS_, MS_), emo=((0, "의심", 0.6), (L(30), "놀람", 0.6)), extra=[sit_on(0.0)])
        hd = _hd()
        hand = smooth_tg(lambda t: (BUM._tick(t), BUM.chain_world(BUM.wr[1]).translation.copy())[1], w=0.3)
        t_c = L(30) + 2.2
        # A: 하루 어깨 너머로 말하는 괴물  B: 바닥을 긁는 발톱 (바닥 높이)  C: 듣는 하루 전신
        fn = seq([(T0, orb(hd, FA + 12, FA + 4, 13, 11, 3.4, 3.1, 24)),
                  (L(30), orb(hand, FA + 65, FA + 40, 12, 9, 1.35, 1.1, 26, 28)),
                  (t_c, orb(_haru_mid(HS_, 0.42), FA + 180 + 75, FA + 180 + 60, 9, 8, 2.2, 1.95, 24))])
    elif shot == "c22":
        monster([(-1, "sit", MS_[0], MS_[1], facing(MS_, HS_), ZS)], scl=MS_UP)
        add("Haru", "하루", HS_, facing(HS_, MS_), emo=(("슬픔", 0.5),), extra=[sit_on(0.0)])
        fn = path(Vector((-0.75, 1.75, 0.55)), Vector((-0.8, 3.3, 0.55)), Vector((-2.4, 2.5, 0.0)), Vector((-2.4, 4.0, 0.0)), lens=(18, 18))
        look.point("UnderBedLamp", (BR.BED_X + 0.4, 3.0, 0.5), 40, (0.7, 0.8, 1.0), 0.3)
        look.point("UnderBedLamp2", (BR.BED_X + 0.4, 2.0, 0.5), 25, (0.7, 0.8, 1.0), 0.3)
    elif shot == "c23":
        monster([(-1, "sit", MS_[0], MS_[1], facing(MS_, HS_), ZS), (L(33) + 0.8, "slump", MS_[0], MS_[1], facing(MS_, HS_), ZS)], scl=MS_UP)
        add("Haru", "하루", HS_, facing(HS_, MS_), emo=(("슬픔", 0.7),), extra=[sit_on(0.0)])
        hd = _hd()
        hand = smooth_tg(lambda t: (BUM._tick(t), BUM.chain_world(BUM.wr[-1]).translation.copy())[1], w=0.3)
        # A: "I'm getting tired, Haru" 지친 괴물 얼굴  B: 갈라진 피부·부러진 발톱을 훑는 가까운 이동
        fn = seq([(T0, orb(hd, FA + 18, FA + 6, 4, 2, 1.95, 1.55, 28)),
                  (L(34), orb(hand, FA - 95, FA - 40, 28, 20, 1.15, 1.0, 30))])   # 12-03 하루 몸 관통 수정: 하루 반대쪽으로 돎
    else:
        # c24 문 삐걱 / c25 포스터 / c26 손가락 — 둘 다 옷장 쪽으로 고개
        monster([(-1, "slump", MS_[0], MS_[1], facing(MS_, HS_), ZS), (T_CREAK + 0.4, "sit", MS_[0], MS_[1], facing(MS_, CLOSET), ZS)],
                tremble=lambda t: 0.6 * ramp(t, T_CREAK, T_CREAK + 0.5), scl=MS_UP)
        add("Haru", "하루", HS_, facing(HS_, MS_), emo=((0, "놀람", 0.8), (T_CREAK + 0.5, "공포", 0.8)),
            extra=[sit_on(0.0), lambda c, t: setattr(c.root.rotation_euler, "z", R_(mixf(facing(HS_, MS_), facing(HS_, CLOSET), smooth(ramp(t, T_CREAK + 0.1, T_CREAK + 0.7)))))])
        if shot == "c24":
            fn = dolly(CLOSET + Vector((0, 0, 0.1)), CLOSET, 200, 192, 8, 7, 4.2, 3.7, 18)
        elif shot == "c25":
            fn = shaky(path(Vector((0.2, -1.2, 1.7)), Vector((0.4, -0.6, 1.7)), Vector((1.0, 4.9, 2.3)), Vector((3.4, 2.4, 2.0)), lens=(16, 16)),
                       lambda t: 0.02)
        else:
            gap = Vector((room["CL_FRONT"] - 0.1, room["CL_CY"] + 0.05, 1.85))
            fn = path(Vector((1.0, -0.9, 1.75)), Vector((2.15, -0.15, 1.8)), gap, gap, lens=(20, 26), ease=lambda u: ease_in(u, 1.3))
elif shot in ("c27", "c28", "c29", "c30", "c31", "c32", "c33", "c34"):
    MS_ = (-2.0, 0.65)
    ZS = -1.62 * 0.9 + 0.22
    MG = (1.0, 0.35)                      # 괴물이 막아선 자리 (옷장 앞)
    HG0 = (-0.6, -0.35)                   # 하루 (뒤)
    HG1 = (1.35, -0.85)                   # 하루 (괴물 옆)
    yC = facing(MG, CLOSET)
    t_j = L(38)
    t_w = L(41)
    MGV = Vector((MG[0], MG[1], 0.0))
    if shot == "c27":
        monster([(t_j - 0.05, "sit", MS_[0], MS_[1], facing(MS_, CLOSET), ZS), (t_j + 0.35, "leap", -0.6, 0.6, yC, None),
                 (t_j + 0.75, "guard", MG[0], MG[1], yC, None)], tremble=lambda t: 0.4 + 0.8 * ramp(t, L(39), L(39) + 0.3), scl=MS_UP)
        add("Haru", "하루", HG0, facing(HG0, CLOSET), emo=((0, "공포", 0.8), (L(39), "놀람", 0.7)),
            extra=[lambda c, t: sit_on(0.0)(c, t) if t < t_j + 0.5 else None])
        # 하루 뒤 낮은 자리: 괴물이 머리 위로 날아 하루 앞에 내려섬
        hd = _hd()
        FC = math.degrees(math.atan2(CLOSET.y - MG[1], CLOSET.x - MG[0]))
        # A: 하루 뒤 낮은 자리 — 괴물이 날아 하루 앞에 내려섬  B: "But he was shaking so hard" 옷장 쪽 낮은 앵글로 떠는 괴물 (뒤에 작은 하루)
        fn = shaky(seq([(T0, move2(Vector((-2.9, -2.7, 0.5)), Vector((-2.6, -2.45, 0.55)), Vector((0.3, 0.3, 1.15)), Vector((0.7, 0.35, 1.25)), (20, 22))),
                        (L(39), orb(hd, FC - 38, FC - 24, -8, -4, 1.7, 1.45, 22, 24))]),
                   pulse(t_j + 0.75, 0.04, 3.0))
    elif shot == "c28":
        monster([(-1, "guard", MG[0], MG[1], yC, None)], tremble=lambda t: 1.0, scl=MS_UP)
        add("Haru", "하루", HG0, facing(HG0, MG), emo=(("슬픔", 0.7),))
        hd = _hd()
        FC = math.degrees(math.atan2(CLOSET.y - MG[1], CLOSET.x - MG[0]))
        mid = Vector(((MG[0] + HG0[0]) / 2, (MG[1] + HG0[1]) / 2, 0.9))
        # A: 옷장 쪽 낮은 자리에서 떨고 있는 괴물 (뒤에 작은 하루)  B: 옆에서 둘 — 혼자 지켜 온 괴물과 그걸 보는 하루
        FH0 = math.degrees(math.atan2(MG[1] - HG0[1], MG[0] - HG0[0]))
        fn = seq([(T0, orb(mid, -100, -82, 10, 12, 3.9, 3.5, 22)),
                  (Wt(40, "All"), orb(_haru_mid(HG0, 0.6), FH0 + 45, FH0 + 32, 8, 10, 2.4, 2.1, 24))])
    elif shot == "c29":
        monster([(-1, "guard", MG[0], MG[1], yC, None)], tremble=lambda t: 1.0 - 0.6 * ramp(t, L(42), L(42) + 1.0), scl=MS_UP)
        h, tl = add("Haru", "하루", HG0, facing(HG0, HG1), emo=((0, "결심", 0.9), (L(42), "결심", 1.0)),
                    extra=[move([(t_w + 0.2, HG0[0], HG0[1], facing(HG0, HG1)), (t_w + 1.8, HG1[0], HG1[1], facing(HG1, CLOSET))]),
                           walk_legs(t_w + 0.2, t_w + 1.8), lambda c, t: arm(c, 1, -88 * ramp(t, t_w + 1.8, t_w + 2.3), -4) if t > t_w + 1.8 else None])
        flashlight(h, lambda t: 0.6)
        hpos = lambda t: lerp(Vector((HG0[0], HG0[1], 0.6)), Vector((HG1[0], HG1[1], 0.6)), smooth(ramp(t, t_w + 0.2, t_w + 1.8)))
        # 손전등을 들고 괴물 옆으로 걸어가는 하루를 따라가는 낮은 이동 (전신)
        mid2 = Vector(((MG[0] + HG1[0]) / 2, (MG[1] + HG1[1]) / 2, 1.0))
        fn = seq([(T0, orb(hpos, -135, -75, 7, 9, 2.7, 2.5, 22)),
                  (L(42), orb(mid2, 4, 22, 5, 7, 2.2, 2.0, 20))])
    elif shot == "c30":
        monster([(-1, "guard", MG[0], MG[1], yC, None), (L(43) + 0.3, "roar", MG[0], MG[1], yC, None)], scl=MS_UP)
        h, tl = add("Haru", "하루", HG1, facing(HG1, CLOSET), emo=(("분노", 1.0),),
                    extra=[lambda c, t: (arm(c, 1, -88, -4), arm(c, -1, -150 * ramp(t, L(43), L(43) + 0.3), 12))])
        flashlight(h, lambda t: 0.6)
        mid = Vector(((MG[0] + HG1[0]) / 2, (MG[1] + HG1[1]) / 2, 1.0))
        # A: 옷장 쪽에서 본 나란히 선 둘 (낮은 앵글)  B: 둘이 함께 포효 — 아래에서 밀고 들어감
        fn = shaky(seq([(T0, orb(mid + Vector((0, 0, 0.35)), -22, -4, -4, 2, 2.3, 1.7, 20, 24))]), pulse(L(43) + 0.3, 0.05, 2.0))
    elif shot == "c31":
        monster([(-1, "roar", MG[0], MG[1], yC, None)], scl=MS_UP)
        h, tl = add("Haru", "하루", HG1, facing(HG1, CLOSET), emo=(("결심", 1.0),), extra=[lambda c, t: arm(c, 1, -90, -4)])
        flashlight(h, lambda t: 0.6 + 6.0 * smooth(ramp(t, L(44) + 0.3, T_BLAST)), energy=300)
        flash_light("Blast", CLOSET + Vector((-0.4, 0, 0.2)), (1.0, 0.95, 0.85), T_BLAST, peak=5000, decay=1.4)
        mid = Vector(((MG[0] + HG1[0]) / 2, (MG[1] + HG1[1]) / 2, 0.0))
        old = dolly(Vector((2.0, -0.1, 1.6)), Vector((2.0, -0.1, 1.6)), 304, 292, 12, 10, 4.4, 4.2, 16)
        # A: 둘의 뒤에서 옷장을 향해 (실루엣)  B: 빛이 터지는 옷장 앞 (기존)
        fn = shaky(seq([(T0, move2(mid + Vector((-2.6, -0.9, 1.1)), mid + Vector((-2.1, -0.7, 1.05)), CLOSET, CLOSET + Vector((0, 0, -0.1)), (20, 22))),
                        (T_BLAST - 0.2, lambda u, t: old(u))]), pulse(T_BLAST, 0.05, 2.0))
    elif shot == "c32":
        monster([(-1, "roar", MG[0], MG[1], yC, None), (L(49), "guard", MG[0], MG[1], yC, None)], scl=MS_UP)
        h, tl = add("Haru", "하루", HG1, facing(HG1, CLOSET), emo=(("결심", 1.0),), extra=[lambda c, t: arm(c, 1, -90, -4)])
        flashlight(h, lambda t: 6.0 - 4.5 * ramp(t, L(49), L(49) + 1.0), energy=300)
        flash_light("Blast2", CLOSET + Vector((-0.5, 0, 0.3)), (1.0, 0.95, 0.85), T_BLAST, peak=5000, decay=1.4)
        look.point("ClosetIn", CLOSET + Vector((-0.3, 0, 0.6)), 120, (1.0, 0.92, 0.8), 0.3)
        fn = path(Vector((1.0, -1.7, 1.75)), Vector((2.1, -1.25, 1.7)), CLOSET + Vector((0.2, 0, 0.1)), CLOSET + Vector((0.3, 0, 0.0)), lens=(18, 22))
    elif shot == "c33":
        monster([(-1, "guard", MG[0], MG[1], yC, None)], scl=MS_UP)
        h, tl = add("Haru", "하루", HG1, facing(HG1, CLOSET), emo=((0, "놀람", 0.8), (L(51), "평온", 0.6)),
                    extra=[lambda c, t: arm(c, 1, -90 + 70 * ramp(t, L(51), L(51) + 0.8), -4)])
        flashlight(h, lambda t: 1.0)
        tg = Vector((1.6, 0.2, 1.45))
        mid = Vector(((MG[0] + HG1[0]) / 2, (MG[1] + HG1[1]) / 2, 0.9))
        # A: 문이 쾅 (기존 넓은 숏)  B: "Silence." 정적 속 둘을 아주 천천히 낮게
        fn = shaky(seq([(T0, lambda u, t, f_=dolly(tg, tg, 232, 226, 20, 22, 5.2, 5.0, 16): f_(u)),
                        (L(51), orb(mid, -60, -70, 3, 3, 3.2, 3.0, 22))]), pulse(T_SLAM + 0.15, 0.04, 3.0))
    else:
        def lg(p, t):
            p["head"] = p.get("head", 0) + 10 * math.sin(t * 10)
            p["chest"] = p.get("chest", 0) + 4 * math.sin(t * 10 + 1)
        monster([(-1, "guard", MG[0], MG[1], yC, None), (L(52) + 0.4, "laugh", MG[0], MG[1], facing(MG, HG1), None)], extra=lg, scl=MS_UP)
        add("Haru", "하루", HG1, facing(HG1, MG), emo=((0, "놀람", 0.6), (L(52) + 0.5, "기쁨", 0.9)))
        hd = _hd()
        FH = math.degrees(math.atan2(HG1[1] - MG[1], HG1[0] - MG[0]))
        mid = Vector(((MG[0] + HG1[0]) / 2, (MG[1] + HG1[1]) / 2, 0.9))
        # A: 웃음이 터지는 괴물 (낮은 앵글)  B: 괴물을 올려다보는 하루와 둘 숏
        fn = seq([(T0, orb(hd, FH + 30, FH + 15, -6, -3, 2.3, 2.0, 24)),
                  (L(53), orb(mid, FH - 80, FH - 65, 8, 10, 3.6, 3.3, 22))])
elif shot in ("c35", "c36"):
    # 침대 옆 바닥에서 엎드려 자는 괴물, 침대 가장자리에 앉아 지키는 하루 -> 새벽 -> 아침
    MP = (-0.75, 2.3)                   # 엉덩이 (몸은 -y 로 뻗고 머리는 남쪽)
    monster([(-1, "sleep_floor", MP[0], MP[1], 0.0, ZPRONE)], scl=MS_UP, life=0.15)     # 잠: 숨쉬기 정도만
    hp = (BR.BED_X + 0.62, 3.0)
    def edge(c, t):
        c.root.location.z = BR.MAT_TOP + 0.1 - 2 * HS - 0.05
        for s in (-1, 1):
            c.legs[s].rotation_euler = (R_(-80), 0, s * R_(6))
    if shot == "c35":
        h, tl = add("Haru", "하루", hp, (1, -0.3), emo=((0, "기쁨", 0.5), (L(56), "결심", 0.6)),
                    extra=[edge, lambda c, t: arm(c, 1, -55, -6)])
        flashlight(h, lambda t: 0.7 * (1 - ramp(t, L(56) + 1.0, L(56) + 2.5)))
        tg = Vector((-1.3, 1.7, 0.95))
        hd = _hd()
        old = dolly(tg, tg, 250, 262, 32, 28, 4.2, 3.9, 17)
        # A: 넓게 (기존)  B: "Bumble fell asleep" 바닥 높이에서 잠든 얼굴  C: 날이 밝도록 지키는 하루 (위에서 넓게)
        fn = seq([(T0, lambda u, t: old(u)),
                  (L(55), orb(hd, -80, -100, 4, 6, 1.6, 1.3, 26)),
                  (L(56), orb(Vector((-1.25, 2.55, 0.8)), -15, -2, 22, 26, 3.6, 3.3, 20))])
    else:
        add("Haru", "하루", hp, (1, -0.3), emo=(("기쁨", 0.9),), extra=[edge, lambda c, t: arm(c, -1, -120, 15 + 12 * math.sin(t * 6))])
        tg = Vector((-1.4, 2.0, 1.35))
        fn = dolly(tg, tg, 300, 312, 22, 19, 4.6, 4.4, 17)
elif shot == "c37":
    bumble_sleep_under()
    def hold(c, t):
        arm(c, 1, -62, -6)
    h = haru_bed(emo=((0, "결심", 0.6), (L(60), "놀람", 0.8), (L(61), "의심", 0.8)), extra=[hold], flash=lambda t: 1.0)
    tg = Vector((-2.0, 2.7, 1.0))
    fn = dolly(tg, tg, 302, 290, 16, 14, 4.6, 3.9, 17)
elif shot == "c38":
    bumble_sleep_under()
    # 문이 안쪽에서 덜컹 (긁는 소리)
    door_keys(DOOR_N, [(L(62) + 0.3 + 0.18 * i, (-1.6 if i % 2 else 0.0)) for i in range(12)])
    h = haru_bed(emo=(("공포", 0.8),), face=(1, -0.5), flash=lambda t: 1.0, extra=[lambda c, t: arm(c, 1, -80, 20)])
    fn = path(Vector((-0.6, -1.6, 1.55)), Vector((2.0, 0.05, 1.5)), Vector((2.5, 0.4, 1.4)), CLOSET + Vector((0.0, 0.0, -0.1)),
              lens=(18, 26), ease=lambda u: ease_in(u, 1.25))

# ------------------------------------------------------------------ 2026-12-03 SensBlox 카메라 (대표 컷 시험 적용)
#  컷 안 1.8~3.2초 호흡, 넓게<->가깝게 / 높게<->낮게 매번 교차, 렌즈 16mm~58mm, 초점 추적
if shot == "c01":
    hdu = smooth_tg(lambda t: mon_head(t), w=0.2)
    # A 바닥 15~20cm 높이로 기어 나오는 괴물 앞에서 뒷걸음 (16mm 리드 트래킹)  B "3:33" 하얀 얼굴 코앞으로 확 파고듦 (더치 8도, 55mm)
    fn = shaky(SB.sequence([
        (T0, SB.sb_low_skim([Vector((BR.BED_X + 0.35, 0.95, 0)), Vector((BR.BED_X + 0.2, 0.7, 0)), Vector((BR.BED_X + 0.05, 0.5, 0))],
                            [lambda t: hdu(t), lambda t: hdu(t)], z_offset=0.2, lens=(16, 18), fstop=5.6)),
        (1.25, SB.sb_snap_ecu(hdu, (0.15, -1.0, 0), d0=1.45, d1=0.95, roll=(0, 8), lens=(30, 45), fstop=2.4, dz=0.03)),
    ], T0, DUR), pulse(1.4, 0.03, 2.5))
elif shot == "c14":
    hips = smooth_tg(lambda t: mon_at(t, "hip", (0, 0, 0)), w=0.2)
    # A 괴물 발밑 개미 시점 -> 일어서는 괴물을 따라 머리까지 치켜올림 (16mm)  B "louder" 얼굴 코앞 crash zoom + 더치
    fn = shaky(SB.sequence([
        (T0, SB.sb_worm_tilt_up(hips, hd, 1.55, h0=0.2, h1=0.42, lens=(16, 17), fstop=5.6, az=FAZ14 + 38)),
        (Wt(16, "louder") - 0.1, SB.sb_snap_ecu(hd, lambda t: fwd14, d0=1.8, d1=0.95, roll=(2, 11), lens=(32, 46), fstop=2.4, dz=-0.1, side=0.12)),
    ], T0, DUR), lambda t: pulse(t_r + 0.61, 0.05, 2.5)(t) + pulse(Wt(16, "louder"), 0.06, 2.2)(t))
elif shot == "c15":
    # 웅크려 흐느끼는 괴물 등 뒤에서 옆을 지나 정면 얼굴까지 반원 (침대 반대쪽으로 돎, 30mm -> 36mm)
    fn = SB.sequence([(T0, SB.sb_arc_orbit(lambda t: hd(t), 2.0, 1.6, -150, -38, 1.0, 0.8, head_dz=0.0, lens=(30, 34), fstop=3.0, face_az=FAZ))], T0, DUR)
elif shot == "c21":
    HH = Vector((HS_[0], HS_[1], 0.78))
    dfg = SB.horiz(Vector((-1.0, 1.5, 0)) - Vector((HS_[0], HS_[1], 0)))
    # A 하루 어깨 너머로 말하는 괴물 얼굴에 밀고 들어감 (40->50mm, f2.4)  B 바닥 18cm 로 스치며 긁는 발톱으로 (16mm)
    # C 침대 발치를 화면 가장자리에 걸치고 옆으로 미끄러지며 듣는 하루 전신 (32mm, f2.6)
    fn = SB.sequence([
        (T0, SB.sb_ots_push(HH, hd, side=1, d0=1.15, d1=0.8, lens=(40, 50), fstop=2.4, up=0.18, shoulder=0.4)),
        (L(30), SB.sb_low_skim([lambda t: hand(t) + SB.az_vec(FA + 55) * 1.7, lambda t: hand(t) + SB.az_vec(FA + 45) * 0.95],
                               [hand, hand], z_offset=0.18, lens=(16, 18), fstop=5.6)),
        (L(30) + 2.2, SB.sb_fg_parallax(Vector((HS_[0], HS_[1], 0.45)), Vector((-dfg.y, dfg.x, 0)), 0.7, 1.95, 0.62, view_dir=dfg, lens=32, fstop=2.6)),
    ], T0, DUR)
elif shot == "c27":
    hd27 = smooth_tg(lambda t: mon_head(t), w=0.2)
    # A "Bumble jumped" 천장에서 수직으로 내려다본 도약 (28mm, 천천히 회전)  B "shaking so hard" 발밑에서 떨고 있는 거대한 괴물을 치켜봄 (16mm)
    fn = shaky(SB.sequence([
        (T0, SB.sb_top_down(Vector((-0.35, 0.15, 0.7)), 3.15, 2.85, yaw_drift=10.0, pitch_deg=87.0, lens=(26, 28), fstop=6.3, yaw0=0.0)),
        (L(39), SB.sb_worm_tilt_up(Vector((MG[0], MG[1], 0.0)), hd27, 1.35, h0=0.2, h1=0.5, lens=16, fstop=5.6, az=-55)),
    ], T0, DUR), pulse(t_j + 0.75, 0.04, 3.0))
elif shot == "c31":
    midb = Vector(((MG[0] + HG1[0]) / 2, (MG[1] + HG1[1]) / 2, 1.1))
    # A 방 한가운데 축선을 따라 둘의 뒤에서 옷장으로 낮게 전진 (16mm 대칭 드론)  B 빛이 터질 때 둘을 크기 그대로 두고 배경만 늘어나는 버티고
    fn = shaky(SB.sequence([
        (T0, SB.sb_sym_reveal(Vector((CLOSET.x, CLOSET.y, 0)), (1, 0, 0), 5.3, 4.3, 0.55, 0.75, 1.3, lens=(16, 18), fstop=6.3)),
        (T_BLAST - 0.2, SB.sb_dolly_zoom(midb, (1, 0.12, 0), 1.7, 2.55, lens0=18, fstop=4.0)),
    ], T0, DUR), pulse(T_BLAST, 0.05, 2.0))

# ------------------------------------------------------------------ 2026-12-03 SensBlox 카메라 (나머지 컷)
HB = Vector((H_BED[0], H_BED[1], 1.85))                     # 침대 위 하루 머리 (대략)
UB = Vector((BR.BED_X, UNDER_HEAD_Y, 0.32))                 # 침대 밑 괴물 얼굴 자리
def _hand(side=1):
    return smooth_tg(lambda t: (BUM._tick(t), BUM.chain_world(BUM.wr[side]).translation.copy())[1], w=0.25)
def _mhead():
    return smooth_tg(lambda t: mon_head(t), w=0.2)
if shot == "c02":
    # 넓게: 침대 축선 낮은 곳에서 뒤 위로 쭉 빠지며 침대 전체(위 하루, 밑 괴물) 리빌 (16mm)
    fn = SB.sequence([(T0, SB.sb_sym_reveal(Vector((BR.BED_X, 3.3, 0)), (0, 1, 0), 2.7, 3.7, 0.45, 1.5, 0.85, lens=(16, 18), fstop=6.3))], T0, DUR)
elif shot == "c03":
    # 하루 소개: 침대 위 하루를 옆에서 앞으로 돌아 들어감 (30mm)
    fn = SB.sequence([(T0, SB.sb_arc_orbit(Vector((H_BED[0], H_BED[1], 1.35)), 2.5, 2.1, -70, -30, 1.75, 1.6, head_dz=0.2, lens=(28, 30), fstop=3.2, face_az=-90))], T0, DUR)
elif shot == "c04":
    hnd = _hand(1)
    # A 천장에서 내려다본 잠든 침대 (침대 밑은 안 보임)  B 바닥 18cm 로 침대 밑을 스치며 긁는 발톱으로
    fn = SB.sequence([
        (T0, SB.sb_top_down(Vector((BR.BED_X, 3.2, 1.2)), 2.9, 2.6, yaw_drift=9.0, pitch_deg=87.0, lens=(24, 26), fstop=6.3, yaw0=90.0)),
        (Wt(4, "something"), SB.sb_low_skim([Vector((BR.BED_X + 0.75, 0.55, 0)), Vector((BR.BED_X + 0.45, 1.0, 0)), Vector((BR.BED_X + 0.3, 1.25, 0))],
                                            [hnd, hnd], z_offset=0.18, lens=(16, 18), fstop=5.6)),
    ], T0, DUR)
elif shot == "c05":
    hnd = _hand(1)
    # 침대 다리를 화면 가장자리에 걸치고 옆으로 미끄러지며 "Scratch. Scratch. Scratch." 긁는 손 (32mm, f2.6)
    fn = SB.sequence([(T0, SB.sb_fg_parallax(hnd, (0, 1, 0), 0.7, 1.75, 0.28, view_dir=(-1.0, -0.35, 0), lens=30, fstop=2.8))], T0, DUR)
elif shot == "c07":
    # A 침대 위 하루를 등 뒤에서 옆으로 (28mm)  B "Flashlight in my hand" 하루 얼굴로 파고듦 (35->46mm)
    fn = SB.sequence([
        (T0, SB.sb_arc_orbit(Vector((H_BED[0], H_BED[1], 1.35)), 2.1, 2.2, 80, 30, 1.9, 1.7, head_dz=0.25, lens=(26, 28), fstop=4.0, face_az=-90)),
        (L(8), SB.sb_snap_ecu(HB, (0.25, -1.0, 0), d0=1.9, d1=1.15, roll=(0, -6), lens=(32, 44), fstop=2.6, dz=-0.05)),
    ], T0, DUR)
elif shot == "c09":
    hnd = _hand(1)
    # "Scratch." 침대 밑 발톱으로 확 꽂힘
    fn = SB.sequence([(T0, SB.sb_snap_ecu(lambda t: hnd(t) + Vector((0, 0, 0.08)), (0.35, -1.0, 0), d0=1.5, d1=0.75, roll=(0, 7), lens=(26, 38), fstop=2.6))], T0, DUR)
elif shot == "c10":
    # 하루 어깨 너머로 손전등이 비추는 침대 밑으로 밀고 들어감
    # 손전등을 침대 밑으로 겨누는 하루를 옆에서, 침대 쪽으로 미끄러지며 (전경 걸치기)
    fn = SB.sequence([(T0, SB.sb_fg_parallax(Vector(((-1.55 + BR.BED_X) / 2, (0.55 + UNDER_HEAD_Y) / 2, 0.45)), (-0.3, 1, 0), 0.6, 2.3, 0.55, view_dir=(1.0, -0.35, 0), lens=24, fstop=4.0))], T0, DUR)
elif shot == "c11":
    hd11 = _mhead()
    # A 바닥 높이로 침대 밑을 향해 천천히  B "stared" 에 하얀 얼굴로 확 (더치)
    fn = SB.sequence([
        (T0, SB.sb_low_skim([Vector((BR.BED_X - 0.35, 0.05, 0)), Vector((BR.BED_X - 0.2, 0.45, 0))], [hd11, hd11], z_offset=0.24, lens=(18, 20), fstop=5.6)),
        (T_ST - 0.1, SB.sb_snap_ecu(hd11, (0.2, -1.0, 0), d0=1.5, d1=0.95, roll=(0, -9), lens=(30, 44), fstop=2.4, dz=0.02)),
    ], T0, DUR)
elif shot == "c12":
    hd12 = _mhead()
    hR = _hand(1)
    # A "No eyes." 눈구멍 초근접  B "Long claws." 바닥에서 뻗어 오는 발톱을 옆으로 스치며 (32mm 전경 걸치기)  C "A grin..." 버티고로 얼굴
    fn = SB.sequence([
        (T0, SB.sb_snap_ecu(hd12, (0.1, -1.0, 0), d0=1.3, d1=1.0, lens=(36, 44), fstop=2.4, dz=0.03)),
        (Wt(14, "Long"), SB.sb_fg_parallax(hR, (1, 0, 0), 0.8, 1.2, 0.3, view_dir=(0.35, -1.0, 0), lens=30, fstop=2.8)),
        (Wt(14, "A"), SB.sb_dolly_zoom(hd12, (0.15, -1.0, 0), 1.0, 2.0, lens0=40, fstop=3.2)),
    ], T0, DUR)
elif shot == "c13":
    t_f13 = L(15) + 0.05
    hh = lambda t: lerp(Vector((-1.55, 0.55, 0.8)), Vector((-1.05, -0.2, 0.62)), smooth(ramp(t, t_f13, t_f13 + 0.45)))
    # "I screamed." 하루 얼굴로 확 + 반대로 기울어지는 더치
    fn = shaky(SB.sequence([(T0, SB.sb_snap_ecu(hh, lambda t: Vector((BR.BED_X, 1.2, 0)) - hh(t), d0=1.9, d1=1.2, roll=(0, -10), lens=(28, 40), fstop=2.6, side=0.25))], T0, DUR),
               pulse(t_f13, 0.05, 2.5))
elif shot == "c22":
    # A 침대 밑 바닥을 스치며 7년의 자리를 따라감 (16mm)  B "He had never missed one." 천장에서 내려다본 나란히 앉은 둘
    fn = SB.sequence([
        (T0, SB.sb_low_skim([Vector((-0.75, 1.6, 0)), Vector((-1.1, 2.6, 0)), Vector((-1.4, 3.6, 0))],
                            [Vector((-2.4, 2.5, 0.1)), Vector((-2.5, 3.4, 0.1)), Vector((-2.6, 4.3, 0.1))], z_offset=0.4, lens=(16, 18), fstop=5.6)),
        (L(32), SB.sb_top_down(Vector((-1.25, 0.2, 0.6)), 3.2, 3.45, yaw_drift=-8.0, pitch_deg=87.0, lens=(26, 26), fstop=6.3, yaw0=30.0)),
    ], T0, DUR)
elif shot == "c24":
    # "the closet door creaked" 옷장 문 버티고 (다가가며 화각은 넓어짐)
    fn = SB.sequence([(T0, SB.sb_dolly_zoom(CLOSET + Vector((0, 0, -0.1)), (-1, -0.15, 0), 3.4, 2.2, lens0=26, fstop=5.6))], T0, DUR)
elif shot == "c32":
    J = CLOSET + Vector((0.3, 0, 0.1))
    old32 = fn
    # A "shrieked" 옷장 안 그림자로 확  B 그림자가 줄어드는 옷장 안으로 (기존)  C "just my old jacket" 재킷 버티고
    fn = SB.sequence([
        (T0, SB.sb_snap_ecu(J, (-1, -0.2, 0), d0=2.6, d1=1.7, roll=(0, 6), lens=(24, 34), fstop=3.2)),
        (L(47), lambda u, t: old32(u)),
        (L(49), SB.sb_dolly_zoom(J, (-1, -0.1, 0), 1.5, 2.3, lens0=30, fstop=4.0)),
    ], T0, DUR)
elif shot == "c35":
    old35 = fn
    # A "That night..." 천장에서 내려다본 잠든 괴물과 지키는 하루 (넓게)  B·C 는 기존 (잠든 얼굴 / 날이 밝도록)
    fn = SB.sequence([
        (T0, SB.sb_top_down(Vector((-1.1, 2.2, 0.5)), 3.3, 3.6, yaw_drift=10.0, pitch_deg=86.0, lens=(24, 24), fstop=6.3, yaw0=0.0)),
        (L(55), lambda u, t: old35(u)),
    ], T0, DUR)
elif shot == "c36":
    # 아침: 침대 가장자리 하루를 옆에서 앞으로 돌아 들어감 (28mm)
    # 12-03 사용자 "뚝뚝 끊긴다": 예전 궤도는 벽 밖에서 출발해 inside() 보정으로 4번 튐 -> 방 안에서 하루 정면으로 부드럽게 다가가며 줌인
    fn = seq([(T0, orb(Vector((BR.BED_X + 0.62, 3.0, 1.45)), -2, -24, 10, 6, 3.1, 2.0, 22, 30))])
elif shot == "c37":
    old37 = fn
    hd37 = _mhead()
    # A 넓게 (기존)  B "I heard scratching" 하루 얼굴로  C "sound asleep under my bed" 바닥을 스쳐 잠든 괴물 얼굴로
    fn = SB.sequence([
        (T0, SB.sb_arc_orbit(Vector((H_BED[0], H_BED[1], 1.35)), 3.0, 2.6, -40, -12, 2.0, 1.85, head_dz=0.2, lens=(20, 22), fstop=5.6, face_az=-90)),
        (L(60), SB.sb_snap_ecu(HB, (0.3, -1.0, 0), d0=1.8, d1=1.2, roll=(0, 5), lens=(30, 42), fstop=2.6, dz=-0.05)),
        (L(61), SB.sb_low_skim([Vector((BR.BED_X + 0.6, 0.6, 0)), Vector((BR.BED_X + 0.35, 1.0, 0))], [hd37, hd37], z_offset=0.22, lens=(18, 22), fstop=4.0)),
    ], T0, DUR)
elif shot == "c38":
    old38 = fn
    # A 하루 뒤에서 옷장으로 (기존)  B "Should I open it?" 옷장 문 버티고로 끝
    fn = SB.sequence([
        (T0, lambda u, t: old38(u)),
        (L(63), SB.sb_dolly_zoom(CLOSET + Vector((0, 0, -0.1)), (-1, -0.2, 0), 2.0, 3.0, lens0=22, fstop=4.0)),
    ], T0, DUR)

if fn is None:
    raise SystemExit(f"no camera for {shot}")
key_camera(fn)


def handler(scene, *_):
    t = (scene.frame_current - 1 + scene.frame_subframe) / 30.0
    for ch, tl, ex in actors:
        fc, b = tl.eval(t)
        ch.pose(b, t)
        for e in ex:
            if e:
                e(ch, t)
        ch.set_face(fc, t)
    for fn_ in tickers:
        fn_(t)


bpy.app.handlers.frame_change_pre.append(handler)


SUBJ = ("Haru", "Bumble")      # 주인공(하루·괴물) 물체 이름 앞부분
FG_ALLOW = None                # None = 가장자리 전경은 무엇이든 허용, 목록이면 그 이름 앞부분만


def cover_check(frames_):
    """2026-12-03 SensBlox 기준 가림 검사
    - 가운데 핵심 영역(화면 가로·세로 가운데 40%) + 초점 점 방향: 대상보다 앞에 다른 물체가 있으면 BLOCK (불량)
    - 가장자리(바깥 15~30%)에 걸친 가까운 물체: 전경 걸치기 FG (정상, FG_ALLOW 로 제한 가능)"""
    res, bad = [], []
    for fr in frames_:
        sc.frame_set(fr)
        dg = bpy.context.evaluated_depsgraph_get()
        cm = cam.matrix_world
        c = cm.translation.copy()
        fov_v = 2 * math.atan(18.0 / cam.data.lens)
        tv = math.tan(fov_v / 2)
        th = tv * 9 / 16
        fp = CAMREC.get(fr, (None, None, c + (cm.to_3x3() @ Vector((0, 0, -3)))))[2]
        dfoc = (fp - c).length
        blk, fg = {}, {}
        # 핵심: 카메라 -> 초점 점(머리)과 그 둘레·아래(상반신) 점으로 직접 쏜 광선이 대상 앞에서 막히면 안 됨
        rt = cm.to_3x3() @ Vector((1, 0, 0))
        core_pts = [fp] + [fp + rt * dx + Vector((0, 0, dz)) for dx, dz in ((-0.12, 0), (0.12, 0), (0, 0.1), (0, -0.25), (-0.1, -0.4), (0.1, -0.4))]
        rays = [("core", (q - c).normalized(), (q - c).length) for q in core_pts]
        for i in range(7):
            for j in range(9):
                x, y = (i / 6 - 0.5), (j / 8 - 0.5)
                if abs(x) < 0.35 and abs(y) < 0.35:
                    continue
                rays.append(("edge", (cm.to_3x3() @ Vector((x * 2 * th * 0.95, y * 2 * tv * 0.95, -1))).normalized(), 1.2))
        for kind, d, lim in rays:
            hit, loc, nor, idx, ob, _ = sc.ray_cast(dg, c, d, distance=max(0.1, lim - 0.15) if kind == "core" else lim)
            if not hit or ob.name.startswith(("RoomFog",)) or ob.name.startswith(SUBJ):
                continue
            if kind == "core":
                blk[ob.name] = blk.get(ob.name, 0) + 1
            elif FG_ALLOW is None or ob.name.startswith(tuple(FG_ALLOW)):
                fg[ob.name] = fg.get(ob.name, 0) + 1
            else:
                blk[ob.name] = blk.get(ob.name, 0) + 1
        res.append((fr, dict(block=blk, fg=fg, focus_m=round(dfoc, 2))))
        if blk:
            bad.append((fr, blk))
    print("COVER", shot, "BAD" if bad else "OK", json.dumps(res, ensure_ascii=False))
    os.makedirs(os.path.join(OUT, "cover"), exist_ok=True)
    json.dump(dict(ok=not bad, res=res), open(os.path.join(OUT, "cover", f"{shot}.json"), "w", encoding="utf-8"), ensure_ascii=False)


def probe():
    dirs = [Vector(d) for d in ((1, 0, 0), (-1, 0, 0), (0, 1, 0), (0, -1, 0), (0, 0, 1), (0, 0, -1))]
    bad = []
    for fr in range(f0, f1 + 1, 3):
        sc.frame_set(fr)
        dg = bpy.context.evaluated_depsgraph_get()
        c = cam.matrix_world.translation.copy()
        fwdv = (cam.matrix_world.to_3x3() @ Vector((0, 0, -1))).normalized()
        for d in dirs + [fwdv]:
            lim = 0.35 if d is fwdv else 0.12
            hit, loc, nor, idx, ob, _ = sc.ray_cast(dg, c, d, distance=lim)
            if hit and not ob.name.startswith(("RoomFog",)):
                bad.append((fr, ob.name, "IN" if nor.dot(d) > 0 else ("front" if d is fwdv else "near"), round((loc - c).length, 2)))
                break
    os.makedirs(os.path.join(OUT, "probe"), exist_ok=True)
    json.dump(bad, open(os.path.join(OUT, "probe", f"{shot}.json"), "w", encoding="utf-8"), ensure_ascii=False)
    print("PROBE", shot, len(bad), bad[:5])


for ob_ in bpy.data.objects:
    if ob_.type == "LIGHT":
        try:
            ob_.visible_glossy = False
        except Exception:
            pass
look.preset("CYCLES", "final", samples=smp, pct=pct, motion_blur=True)
sc.render.motion_blur_shutter = 0.2
sc.view_settings.exposure = EXPO[0]
sc.render.use_persistent_data = True
sc.cycles.use_adaptive_sampling = True
sc.frame_start, sc.frame_end = f0, f1
def measure():
    """침대-괴물 겹침 검사 (실제 메시 꼭짓점): 프레임 판·발판·머리판(z>=BED_UNDER, 침대 영역) / 다리 4개 / 괴물 최저점"""
    out = []
    x0, x1 = BR.BED_X - BR.BED_W / 2 - 0.03, BR.BED_X + BR.BED_W / 2 + 0.03
    y0, y1 = BR.BED_Y0 - 0.0, BR.BED_Y1
    step = int(os.environ.get("MSTEP", "6"))
    for fr in range(f0, f1 + 1, step):
        sc.frame_set(fr)
        if BUM is None:
            break
        dg = bpy.context.evaluated_depsgraph_get()
        frame_hit, post_hit, lo, hi_under = 0, 0, 9.0, -9.0
        wk = {}
        blo = 9.0
        for o in BUM.col.objects:
            if o.type not in ("MESH", "META") or o.hide_render:
                continue
            oe = o.evaluated_get(dg)
            try:
                me = oe.to_mesh()
            except Exception:
                continue
            if me is None:
                continue
            mw = oe.matrix_world
            for v in me.vertices:
                q = mw @ v.co
                lo = min(lo, q.z)
                if o.type == "META":
                    blo = min(blo, q.z)
                if x0 < q.x < x1 and y0 < q.y < y1:
                    hi_under = max(hi_under, q.z)
                    if q.z > BR.BED_UNDER - 0.005:
                        frame_hit += 1
                        wk[o.name[7:13] + "F"] = max(wk.get(o.name[7:13] + "F", 0), round(q.z, 2))
                for (px, py) in POSTS:
                    if abs(q.x - px) < 0.06 and abs(q.y - py) < 0.06 and q.z < BR.BED_UNDER + 0.12:
                        post_hit += 1
                        wk[o.name[7:13] + "P"] = (round(q.x, 2), round(q.y, 2), round(q.z, 2))
            oe.to_mesh_clear()
        out.append(dict(fr=fr, frame=frame_hit, post=post_hit, low=round(lo, 3), body=round(blo, 3), top_under=round(hi_under, 3), obj=wk))
    bad = [r for r in out if r["frame"] or r["post"] or r["low"] < -0.01 or r["low"] > 0.03 or (r["top_under"] > 0 and r["body"] > 0.04)]
    print("MEAS", shot, "bad", len(bad), "/", len(out), json.dumps(bad[:6] if bad else out[:2], ensure_ascii=False))


def motion():
    """움직임 검사: 프레임마다 손끝·머리·몸 높이를 기록하고 프레임 간 가속(떨림)을 계산"""
    t0_ = time.time()
    sc.frame_set(f0)
    tb = time.time() - t0_
    rows = []
    claws = {s_: [o for o in BUM.col.objects if o.name.startswith(f"{BUM.name}_claw{s_}")] for s_ in (-1, 1)}
    for fr in range(f0, f1 + 1):
        sc.frame_set(fr)
        bpy.context.view_layer.update()
        r = {"fr": fr, "z": BUM.root.location.z, "head": tuple(BUM.head.matrix_world.translation)}
        for s_ in (-1, 1):
            ps = [o.matrix_world.translation for o in claws[s_]]
            c = sum(ps, Vector()) / len(ps)
            r[f"h{s_}"] = (c.x, c.y, c.z)
        rows.append(r)
    def acc(key):
        out = []
        for i in range(1, len(rows) - 1):
            a0, a1, a2 = Vector(rows[i - 1][key]), Vector(rows[i][key]), Vector(rows[i + 1][key])
            out.append(((a2 - 2 * a1 + a0).length, rows[i]["fr"]))
        return max(out) if out else (0, 0)
    zs = [r["z"] for r in rows]
    zacc = max((abs(zs[i + 1] - 2 * zs[i] + zs[i - 1]), rows[i]["fr"]) for i in range(1, len(zs) - 1)) if len(zs) > 2 else (0, 0)
    os.makedirs(os.path.join(OUT, "motion"), exist_ok=True)
    json.dump(rows, open(os.path.join(OUT, "motion", f"{shot}.json"), "w"))
    bk = BUM._bake
    json.dump({"t": bk["t"], "raw": bk["raw"], "sm": bk["v"]}, open(os.path.join(OUT, "motion", f"{shot}_bake.json"), "w"))
    print("MOTION", shot, "bake_s", round(tb, 1), "acc_head", [round(acc("head")[0], 4), acc("head")[1]],
          "acc_handR", [round(acc("h1")[0], 4), acc("h1")[1]], "acc_handL", [round(acc("h-1")[0], 4), acc("h-1")[1]],
          "acc_z", [round(zacc[0], 4), zacc[1]], "z_range", [round(min(zs), 3), round(max(zs), 3)])


if mode == "motion":
    if BUM is not None:
        motion()
    sys.exit(0)
if mode == "handz":
    sc.frame_set(int(os.environ.get("STILL_F", f0)))
    BUM._tick((sc.frame_current - 1) / 30.0)
    for s_ in (-1, 1):
        print("HAND", s_, [round(v, 2) for v in BUM.chain_world(BUM.wr[s_]).translation], "SH", [round(v, 2) for v in BUM.chain_world(BUM.sh[s_]).translation])
    sys.exit(0)
if mode == "measure":
    measure()
    sys.exit(0)
if mode in ("still", "probe"):
    probe()
    cover_check([f0, (f0 + f1) // 2, f1])
    if mode == "probe":
        sys.exit(0)
FR_DIR = os.environ.get("FRAMES_DIR", os.path.join(OUT, "frames"))
os.makedirs(FR_DIR, exist_ok=True)
os.makedirs(os.path.join(OUT, "stills"), exist_ok=True)
frames = [int(os.environ.get("STILL_F", (f0 + f1) // 2))] if mode == "still" else range(f0, f1 + 1)
times = []
for fr in frames:
    p = (os.path.join(os.environ["STILL_DIR"], f"{shot}_{fr}.png") if "STILL_DIR" in os.environ else os.path.join(OUT, "stills", f"{shot}.png")) if mode == "still" else os.path.join(FR_DIR, f"f{fr:04d}.png")
    if mode != "still" and os.path.exists(p):
        continue
    sc.frame_set(fr)
    sc.render.filepath = p
    t = time.time()
    bpy.ops.render.render(write_still=True)
    times.append(time.time() - t)
print("DONE", shot, len(times), "avg", round(sum(times) / max(1, len(times)), 1))
