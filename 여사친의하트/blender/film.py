"""여사친의 하트 — 본편 (대사 1~94). 컷마다 별도 블렌더 프로세스.
blender -b --factory-startup --python film.py -- <컷> [still|frames|probe] [pct] [samples]
카메라는 프레임마다 키프레임, 배우·하트는 frame_change_post 핸들러(절대 시간 t 초).
"""
import json
import math
import os
import random
import sys
import time

D = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, D)
import bpy  # noqa: E402
from mathutils import Vector  # noqa: E402

import school as S  # noqa: E402
import people as PP  # noqa: E402
import heart as HT  # noqa: E402
import shotlist as SL  # noqa: E402
import look  # noqa: E402
import fx  # noqa: E402
import mesh as MS  # noqa: E402
import pbr  # noqa: E402
import roblox_char as RC  # noqa: E402
import anim as AN  # noqa: E402

OUT = os.path.join(D, "..", "out", "film")
a = sys.argv[sys.argv.index("--") + 1:] if "--" in sys.argv else ["sky"]
shot = a[0]
mode = a[1] if len(a) > 1 else "frames"
pct = int(a[2]) if len(a) > 2 else 100
spp = int(a[3]) if len(a) > 3 else 64
name, f0, f1, eng = [s for s in SL.shots() if s[0] == shot][0]
T0 = (f0 - 1) / 30.0
DUR = (f1 - f0 + 1) / 30.0
TM = SL.timing()
Lt = lambda n: TM[n]["start"]                 # 대사 n 시작 (초)
Le = lambda n: TM[n]["start"] + TM[n]["dur"]  # 대사 n 끝
rnd = random.Random(sum(map(ord, shot)))

# ------------------------------------------------------------------ 장면 종류
RAIN_SHOTS = {n for n, *_ in SL.shots()[[s[0] for s in SL.shots()].index("storm"):]} - {"fb_sky"}
SUNSET = {"sunset_walk", "empty_road"}
RED_SKY = {"red_sky", "look_sky", "fb_sky"}
weather = "rain" if shot in RAIN_SHOTS else ("day" if shot in ("lunch", "sea_lunch") else "sunny")

look.clear_scene()
sc = bpy.context.scene
OUTDOOR_PETALS = {"sky", "aerial12", "m_field", "two_gates", "walk_two", "morning_walk", "red_sky", "look_sky", "fork_road",
                  "sea_waits", "fb_sky"}
pc = []
if shot in OUTDOOR_PETALS:
    pc = [(0, -40, 6), (0, -110, 2), (0, -150, -3)]
S.build(weather, petal_centers=pc)
if shot in SUNSET:
    for o in [o for o in bpy.data.objects if o.type == "LIGHT" and o.data.type == "SUN"]:
        bpy.data.objects.remove(o)
    look.world("belfast_sunset_puresky", 0.9, rot_deg=200)
    look.sun(8, 250, 3.0, (1.0, 0.55, 0.3))
if shot in RED_SKY:
    for o in [o for o in bpy.data.objects if o.type == "LIGHT" and o.data.type == "SUN"]:
        bpy.data.objects.remove(o)
    look.world("qwantani_sunrise_puresky", 1.1, rot_deg=10, sky_tint=(1.0, 0.45, 0.5))
    look.sun(24, 120, 4.0, (1.0, 0.6, 0.55))

CX, CZ = S.MAIN_BAY * S.BAY, S.MAIN_FLOOR * S.FH       # 2-3 반
CY_COR = (S.YW + S.BY1) / 2                            # 복도 가운데 y
FACE = 1.52                                            # R6 얼굴 높이 (발 기준)


def ease_out(u, p=2.0):
    return 1 - (1 - u) ** p


def smooth(u):
    return u * u * (3 - 2 * u)


def inout(u, p=3.0):
    return u ** p / (u ** p + (1 - u) ** p) if 0 < u < 1 else u


def lerp(a_, b_, u):
    return Vector(a_) + (Vector(b_) - Vector(a_)) * u


def mixf(a_, b_, u):
    return a_ + (b_ - a_) * u


def V(*p):
    return Vector(p)


# ------------------------------------------------------------------ 배우
actors, hearts, extras_t = [], [], []


def person(nm, outfit, pos, yaw, emo=(("평온", 0.8),), walk=None, extra=None, scale=1.0):
    ch = PP.make(nm, outfit, tuple(pos), yaw, scale)
    tl = AN.Timeline(RC.OUTFITS[outfit]["style"], seed=abs(hash(nm)) % 997)
    for e in emo:
        if len(e) == 2:
            tl.key(0.0, e[0], e[1])
        else:
            tl.key(e[0], e[1], e[2])          # 절대 시각
    if walk:
        ch.walk = (walk[0], walk[1], rnd.uniform(0, 6))
    ex = [extra] if callable(extra) else list(extra or [])
    actors.append((ch, tl, ex))
    return ch


def arm(ch, side, ax, az=0.0):
    ch.arms[side].rotation_euler = (math.radians(ax), -side * math.radians(az), 0)


def sit(ch, t):
    ch.hip.location.z = 0.55
    for s_ in (-1, 1):
        ch.legs[s_].rotation_euler = (math.radians(-90), 0, 0)


def hands_desk(ch, t):
    arm(ch, -1, -62, 6)
    arm(ch, 1, -62, 6)


def heart(ch, born, size=0.3, **kw):
    h = HT.Heart(f"{ch.name}_heart{len(hearts)}", ch.head, (0, 0, 0.9), size * 1.15, born=born, seed=len(hearts), **kw)
    hearts.append(h)
    return h


def free_heart(pos, born, size, **kw):
    h = HT.Heart(f"FreeHeart{len(hearts)}", None, tuple(pos), size, born=born, seed=len(hearts), **kw)
    hearts.append(h)
    return h


def handler(scene, *_):
    t = (scene.frame_current - 1 + scene.frame_subframe) / 30.0
    for ch, tl, ex in actors:
        f, b = tl.eval(t)
        ch.pose(b, t)
        for e in ex:
            e(ch, t)
        ch.set_face(f, t)
    for fn_ in extras_t:
        fn_(t)
    for h in hearts:
        h.update(t, scene.camera)


GIRLS = ["여학생A", "여학생B", "여학생C"]
HERO = PP.HEROINES
HERO_SEATS = {(3, 1): "여주A", (0, 4): "여주D"}
BOYS = ["남학생A", "남학생B"]


def seat_xy(r, c):
    x = CX - S.BAY / 2 + 3.0 + r * 1.15 + 0.55
    y = 0.95 + c * 1.25
    return Vector((x, y, CZ))


HARU_RC, SEA_RC, YUNA_RC = (2, 0), (2, 1), (0, 4)
YAW_BOARD = -math.pi / 2                               # 칠판(-x) 보기


def classroom_students(skip=(), heart_girls=None, emo_crowd=(("평온", 0.7),)):
    """2-3 반 학생들 (하루·세아 자리, 카메라 길 자리 제외). heart_girls: {(r,c): born}"""
    out = {}
    k = 0
    for r in range(5):
        for c in range(6):
            if (r, c) in ((HARU_RC, SEA_RC, (0, 0), (1, 0)) + tuple(skip)):
                continue
            if (r * 7 + c * 3) % 5 == 0:
                continue                                # 빈자리 몇 개
            girl = (r + c) % 2 == 0
            of = GIRLS[k % 3] if girl else BOYS[k % 2]
            if (r, c) in HERO_SEATS:
                of, girl = HERO_SEATS[(r, c)], True
            p = seat_xy(r, c)
            ch = person(f"St{r}{c}", of, p, YAW_BOARD + rnd.uniform(-0.15, 0.15), emo_crowd, extra=[sit, hands_desk])
            out[(r, c)] = ch
            if heart_girls and (r, c) in heart_girls and girl:
                heart(ch, heart_girls[(r, c)], 0.24)
            k += 1
    return out


def haru_seated(emo=(("평온", 0.8),), extra=()):
    return person("Haru", "하루", seat_xy(*HARU_RC), YAW_BOARD, emo, extra=[sit, hands_desk] + list(extra))


def sea_seated(emo=(("평온", 0.8),), extra=()):
    return person("Sea", "세아", seat_xy(*SEA_RC), YAW_BOARD, emo, extra=[sit, hands_desk] + list(extra))


def corridor_girls(n, x0, x1, born0, born1, fl=1, prefix="Cg", crack=None, brk=None, face_x=None):
    out = []
    for i in range(n):
        x = mixf(x0, x1, (i + 0.5) / n) + rnd.uniform(-0.3, 0.3)
        side = 1 if i % 2 == 0 else -1
        y = CY_COR + side * 1.0
        yaw = (0.0 if side > 0 else math.pi) + rnd.uniform(-0.3, 0.3)    # 복도 가운데 보기
        of = HERO[i % 4] if i % 3 != 2 else BOYS[i % 2]
        ch = person(f"{prefix}{i}", of, (x, y, fl * S.FH), yaw, (("기쁨", 0.6),))
        if of in HERO:
            born = mixf(born0, born1, i / max(1, n - 1))
            kw = {}
            if crack is not None:
                kw["crack_t"] = crack + i * 0.12
            if brk is not None:
                kw["break_t"] = brk + i * 0.15
            heart(ch, born, 0.26, **kw)
        out.append(ch)
    return out


def mark(ch, text="?", t0=0.0):
    """머리 위 기호 (노란 물음표 등)"""
    import story as ST
    m = pbr.flat_mat("MarkYellow", pbr.srgb(255, 214, 40), 0.4, emit=pbr.srgb(255, 200, 30), emit_str=1.5)
    o = ST.text_obj(text, 0.42, m, f"{ch.name}_mark", extrude=0.04)
    o.parent = ch.head
    o.location = (0.0, 0.0, 0.82)
    o.rotation_euler = (math.pi / 2, 0, 0)

    def upd(t):
        o.hide_render = t < t0
        k = min(1.0, max(0.0, (t - t0) / 0.2))
        s_ = 0.2 + 0.8 * math.sin(k * math.pi / 2) * (1.15 if k < 1 else 1.0)
        o.scale = (s_, s_, s_)
    extras_t.append(upd)
    return o


def prop_box(nm, size, mat_rgb, parent=None, loc=(0, 0, 0)):
    mb = MS.MB()
    mb.box("p", (0, 0, 0), size)
    o = mb.build(nm, {"p": pbr.flat_mat(nm + "_m", pbr.srgb(*mat_rgb), 0.4)}, bevel=0.01)
    if parent:
        o.parent = parent
    o.location = loc
    return o


def umbrella(holder, side=1, tilt_deg=0.0, color=(214, 40, 52), name="Umbrella"):
    """우산: 손에 쥔 막대 + 둥근 덮개 (holder 팔 자식)"""
    mb = MS.MB()
    mb.cyl("pole", (0, 0, 0.55), 0.012, 1.3, 8)
    mb.cyl("can", (0, 0, 1.25), 0.62, 0.32, 24, r2=0.04)
    o = mb.build(name, {"pole": pbr.flat_mat("UmPole", (0.1, 0.1, 0.1), 0.3), "can": pbr.flat_mat(name + "_c", pbr.srgb(*color), 0.35, coat=0.6)})
    o.parent = holder.arms[side]
    o.location = (0, -0.12, -0.6)
    o.rotation_euler = (math.radians(90 + tilt_deg), 0, 0)
    return o


GH_C = Vector((0, 120, 250))
GROUND_VIEW = {"rise", "breath", "clouds_part", "tiny", "dive_back", "final", "fb_sky"}                            # 거대 하트 가운데


def giant_heart(z=250.0, size=380.0, glow=2.5, name="GiantHeart"):
    me = HT.heart_mesh(name, 1.0, depth=0.3)
    me.materials.append(HT.heart_mat("GiantHeartMat", glow))
    o = bpy.data.objects.new(name, me)
    sc.collection.objects.link(o)
    o.location = (GH_C.x, GH_C.y, z)
    tilt = 50 if shot in GROUND_VIEW else -25               # 땅에서 올려다보는 컷은 아래로 기울여 정면이 보이게
    o.rotation_euler = (math.radians(tilt), 0, 0)           # 정면 = 남쪽(-Y)
    o.scale = (size, size, size)
    return o


def clouds(z0=140, n=26, spread=260, cy=-110, name="Cloud"):
    m = fx.volume_mat("CloudVol", (0.95, 0.9, 0.92), 0.6, 0.02, 0.05)
    out = []
    r_ = random.Random(4)
    for i in range(n):
        mb = MS.MB()
        mb.cyl("c", (0, 0, 0), 1.0, 1.0, 16)
        o = mb.build(f"{name}{i}", {"c": m})
        a_ = r_.uniform(0, 6.28)
        d = r_.uniform(10, spread)
        o.location = (math.cos(a_) * d, cy + math.sin(a_) * d, z0 + r_.uniform(-8, 8))
        o.scale = (r_.uniform(18, 40), r_.uniform(18, 40), r_.uniform(5, 9))
        out.append(o)
    return out


def rain_here(center, size=(40, 40, 22), n=9000, pink=None):
    r = fx.rain(center, size, n, speed=13.0)
    if pink is not None:
        m = pbr.flat_mat("RainPink", pbr.srgb(255, 150, 190), 0.1, emit=pbr.srgb(255, 120, 180), emit_str=3.0)
        dob = bpy.data.objects.get("Rain_dropobj")
        mat_old = dob.data.materials[0]

        def upd(t):
            dob.data.materials[0] = m if t >= pink else mat_old
        extras_t.append(upd)
    return r


def puddle(c, r=1.2):
    mb = MS.MB()
    mb.cyl("w", (0, 0, 0), r, 0.01, 40)
    m = pbr.flat_mat("Puddle", (0.02, 0.025, 0.03), 0.02, metal=0.0)
    m.node_tree.nodes["Principled BSDF"].inputs["Specular IOR Level"].default_value = 1.0
    o = mb.build("Puddle", {"w": m})
    o.location = (c[0], c[1], float(S.H(c[0], c[1])) + 0.065)
    o.scale = (1.0, 0.7, 1.0)
    return o


# ------------------------------------------------------------------ 카메라
cam = look.camera((0, 0, 10), (0, 1, 10), lens=24)
sc.camera = cam


def key_camera(fn):
    for fr in range(f0, f1 + 1):
        u = (fr - f0) / max(1, f1 - f0)
        p, tgt, roll, ln = fn(u)
        cam.location = p
        look.aim(cam, tgt, roll)
        cam.data.lens = ln
        cam.keyframe_insert("location", frame=fr)
        cam.keyframe_insert("rotation_euler", frame=fr)
        cam.data.keyframe_insert("lens", frame=fr)


def rush(target, from_dir, d0, d1, h0, h1, lens=(24, 40), p=2.6, side=0.0):
    fd = Vector(from_dir).normalized()
    sd = Vector((fd.y, -fd.x, 0))

    def fn(u):
        e = ease_out(u, p)
        d = mixf(d0, d1, e)
        q = Vector(target) + fd * d + sd * side * (1 - e) + Vector((0, 0, mixf(h0, h1, e)))
        return q, Vector(target), 0, mixf(lens[0], lens[1], e)
    return fn


def orbit(center, r0, r1, a0, a1, h0, h1, lens=30, ease=smooth, tdz=0.0):
    def fn(u):
        e = ease(u)
        an = math.radians(mixf(a0, a1, e))
        r = mixf(r0, r1, e)
        q = Vector(center) + Vector((math.cos(an) * r, math.sin(an) * r, mixf(h0, h1, e)))
        ln = lens if not isinstance(lens, tuple) else mixf(lens[0], lens[1], e)
        return q, Vector(center) + Vector((0, 0, tdz)), 0, ln
    return fn


def path(p0, p1, t0_, t1_, lens=(24, 24), ease=smooth, roll=(0, 0)):
    def fn(u):
        e = ease(u)
        return lerp(p0, p1, e), lerp(t0_, t1_, e), mixf(roll[0], roll[1], e), mixf(lens[0], lens[1], e)
    return fn


def spline(keys):
    """keys: [(u, pos, target, lens)] -> Catmull-Rom 위치·목표 보간 (빠른 연속 비행)"""
    def cr(p0, p1, p2, p3, s):
        return 0.5 * ((2 * p1) + (-p0 + p2) * s + (2 * p0 - 5 * p1 + 4 * p2 - p3) * s * s + (-p0 + 3 * p1 - 3 * p2 + p3) * s ** 3)

    def fn(u):
        for i in range(len(keys) - 1):
            if keys[i][0] <= u <= keys[i + 1][0]:
                break
        k0, k1 = keys[max(0, i - 1)], keys[i]
        k2, k3 = keys[i + 1], keys[min(len(keys) - 1, i + 2)]
        s_ = (u - k1[0]) / max(1e-6, k2[0] - k1[0])
        p = cr(Vector(k0[1]), Vector(k1[1]), Vector(k2[1]), Vector(k3[1]), s_)
        tg = cr(Vector(k0[2]), Vector(k1[2]), Vector(k2[2]), Vector(k3[2]), s_)
        return p, tg, 0, mixf(k1[3], k2[3], smooth(s_))
    return fn


def shake(fn, amp=0.02, at=None, dur=0.25, freq=30.0):
    """하트 퐁 순간 살짝 흔들림 (at: 절대 시각 목록)"""
    ats = at or []

    def f(u):
        p, tg, r, ln = fn(u)
        t = T0 + u * DUR
        k = sum(max(0.0, 1 - (t - x) / dur) for x in ats if t >= x)
        if k:
            p = p + Vector((math.sin(t * freq) * amp * k, math.cos(t * freq * 1.3) * amp * k, math.sin(t * freq * 0.7) * amp * k))
        return p, tg, r, ln
    return f


def U(t):
    """절대 시각 -> 컷 안 진행도 u"""
    return (t - T0) / DUR


def face_of(ch_pos, yaw, dist, h=FACE, side=0.0):
    """배우 정면 dist 앞 (+side 옆) 위치"""
    fwd = Vector((math.sin(yaw), -math.cos(yaw), 0))     # yaw 회전된 -Y
    sd = Vector((fwd.y, -fwd.x, 0))
    return Vector(ch_pos) + fwd * dist + sd * side + Vector((0, 0, h))


def head_of(p, h=FACE):
    return Vector(p) + Vector((0, 0, h))


SEAT_FACE = 1.41                                       # 앉은 사람 얼굴 높이 (바닥 기준)

# ================================================================== 컷
fn = None
B = Lt(1)
hz = lambda x, y: float(S.H(x, y))

if shot == "sky":                                       # 1~2: 구름 위 해돋이 -> 급강하 -> 학교 -> 2-3 반 창문 관통 -> 하루
    clouds(95, 30, 200, -40)
    haru_seated((("평온", 0.6),))
    classroom_students()
    hx = seat_xy(*HARU_RC)
    fn = spline([
        (0.0, V(40, -230, 150), V(0, -20, 20), 22),
        (0.32, V(10, -120, 70), V(-6, -10, 10), 24),
        (0.62, V(-9.9, -22, 9.0), V(-9.9, 0, 5.0), 26),
        (0.8, V(-9.9, -4.0, 5.05), V(-9.9, 2, 4.95), 24),
        (0.9, V(-9.9, 0.4, 5.0), V(-8.0, 1.0, 4.8), 24),
        (1.0, V(-9.7, 0.8, 4.95), head_of(hx, SEAT_FACE) + V(-0.2, 0, 0), 28),
    ])

elif shot == "haru_eyes":                               # 3: 하루 얼굴로 급접근, 눈 번쩍
    h = haru_seated((("평온", 0.6), (Lt(3) + 0.35, "놀람", 1.0)))
    classroom_students()
    fc = head_of(seat_xy(*HARU_RC), SEAT_FACE) + V(-0.22, 0, 0)
    fn = rush(fc, (-1, 0.05, 0), 1.9, 1.15, 0.1, 0.05, lens=(30, 36), p=2.0)   # 너무 가깝지 않게, 천천히
    fl = look.point("Flash", fc + V(-0.4, 0, 0.1), 0, (1.0, 0.95, 0.8), 0.3)

    def flash(t):
        k = max(0.0, 1 - abs(t - (Lt(3) + 0.38)) / 0.12)
        fl.data.energy = 60 * k
    extras_t.append(flash)

elif shot == "class_wide":                              # 4~8: 교탁에서 반 전체, 천천히 줌인. 6 여학생 하트, 7 반장 유나 하트
    haru_seated((("놀람", 0.6), (Lt(4) + 0.8, "평온", 0.7)))
    sea_seated()
    YW_RC = (1, 3)                                       # 유나: 가운데 줄 (교탁에서 잘 보이게)
    st = classroom_students(skip=(YW_RC,))
    g = st.get((0, 2))
    if g:
        heart(g, Lt(6) + 0.3, 0.34)
    yp = seat_xy(*YW_RC)
    y = person("Yuna", "유나", yp, YAW_BOARD, (("평온", 0.7), (Lt(7), "기쁨", 0.8)), extra=[sit, hands_desk])
    heart(y, Lt(7) + 0.35, 0.34)
    x_front = CX - S.BAY / 2
    mid = (head_of(yp, SEAT_FACE) + head_of(seat_xy(0, 2), SEAT_FACE)) * 0.5
    p0, p1 = V(x_front + 0.35, 4.1, CZ + 3.05), V(x_front + 1.5, 4.0, CZ + 2.8)   # 교탁 위 높이에서 내려다봄
    t0_ = V(x_front + 6.3, 4.1, CZ - 0.9)
    t1_ = mid + V(0, 0, -0.35)
    fn = path(p0, p1, t0_, t1_, lens=(16, 21), ease=smooth)

elif shot == "hall_walk":                               # 9~11: 복도를 걷는 속도로 지나감. 10 민지 하트, 11 세 번째·네 번째…
    cg = [(-1.6, 1, "민지", Lt(10) + 0.25), (1.2, -1, "여주A", Lt(11) + 0.05), (3.4, 1, "여주C", Lt(11) + 0.47),
          (5.6, -1, "여주B", Lt(11) + 0.9)]
    for i, (x, side, of, born) in enumerate(cg):
        yaw = (0.0 if side > 0 else math.pi) + rnd.uniform(-0.25, 0.25)
        ch = person(f"Hw{i}", of, (x, CY_COR + side * 1.0, CZ), yaw, (("기쁨", 0.75),))
        heart(ch, born, 0.3)
    for i, (x, side) in enumerate(((-3.6, -1), (0.0, 1), (2.4, 1), (7.5, 1), (8.6, -1))):
        person(f"Hb{i}", BOYS[i % 2] if i % 2 == 0 else GIRLS[i % 3], (x, CY_COR + side * 1.05, CZ),
               (0.0 if side > 0 else math.pi) + rnd.uniform(-0.3, 0.3), (("평온", 0.7),))
    v = 1.4                                              # 걷는 속도 (m/s)
    xa = -7.2

    def fn(u):
        t = u * DUR
        bob = 0.025 * math.sin(t * 2 * math.pi * 1.8)
        p = V(xa + v * t, CY_COR - 0.15, CZ + 1.55 + bob)
        return p, p + V(8.0, 0.1, -0.25), 0, 28

elif shot == "whip":                                    # 4: 교실 한 바퀴 휩팬 (여학생들 스쳐감)
    haru_seated((("놀람", 0.7),))
    sea_seated()
    classroom_students()
    c = V(CX + 0.4, 4.2, CZ + 1.5)

    def fn(u):
        e = inout(u, 2.4)
        an = math.radians(-160 + 300 * e)
        tg = c + Vector((math.cos(an), math.sin(an), -0.25))
        return c + Vector((0, 0, 0.1 * math.sin(u * 6))), tg, 0, 22

elif shot == "tilt":                                    # 5: 한 여학생 머리 위로 틸트업
    st = classroom_students()
    haru_seated()
    g = st.get((3, 1)) or list(st.values())[0]
    gp = seat_xy(3, 1)
    fcp = gp + V(-1.25, -0.75, SEAT_FACE + 0.2)
    fn = path(fcp, fcp + V(0.2, 0, 0.2), head_of(gp, SEAT_FACE), head_of(gp, SEAT_FACE + 0.55), lens=(40, 34), ease=smooth)

elif shot == "pop":                                     # 6: 하트 퐁! (램프: 빠름-슬로-빠름) + 벚꽃잎
    st = classroom_students()
    haru_seated()
    gp = seat_xy(3, 1)
    g = st.get((3, 1))
    if g:
        heart(g, Lt(6) + 0.3, 0.3)
    S.petals((CX, 3.5, CZ + 1.6), (6, 6, 3), 500, "ClassPetals", 0.5)
    tgt = head_of(gp, SEAT_FACE + 0.7)
    pop_t = Lt(6) + 0.3

    def ramp(u):                                        # 퐁 순간 거의 멈춘 듯 느리게
        t = T0 + u * DUR
        k = U(pop_t)
        return smooth(min(1.0, u / max(0.01, k))) * 0.55 if u < k else 0.55 + 0.45 * ease_out((u - k) / max(0.01, 1 - k), 3)
    base = rush(tgt, (-1, 0.35, 0), 3.2, 1.1, 0.4, 0.05, lens=(30, 45), p=1.0)
    fn = shake(lambda u: base(ramp(u)), 0.025, [pop_t])

elif shot in ("yuna", "yuna_orbit"):                    # 7~8: 교실 문 앞 반장 유나 하트 퐁
    classroom_students()
    haru_seated()
    yp = V(CX - 3.2, S.YW - 0.5, CZ)
    y = person("Yuna", "유나", yp, math.pi * 0.0, (("기쁨", 0.7),))
    heart(y, Lt(7) + 0.35, 0.3)
    fc = head_of(yp)
    if shot == "yuna":
        fn = shake(rush(fc + V(0, 0, 0.45), (0, -1, 0), 4.6, 1.7, -0.2, 0.0, lens=(24, 34), p=3.0), 0.02, [Lt(7) + 0.35])
    else:
        fn = orbit(fc + V(0, 0, 0.5), 1.9, 1.7, -90 - 50, -90 + 45, 0.0, 0.2, 32)

elif shot == "hall_track":                              # 9: 복도를 낮게 미끄러지는 추적
    corridor_girls(6, -16, 4, Lt(9) + 0.2, Le(9), prefix="Hg")
    fn = path(V(-24, CY_COR, CZ + 0.55), V(-12, CY_COR - 0.2, CZ + 0.75), V(0, CY_COR, CZ + 1.2), V(8, CY_COR, CZ + 1.3),
              lens=(18, 22), ease=lambda u: u)

elif shot == "minji":                                   # 10: 옆 반 민지 하트 퐁 + 휩팬
    mp = V(-1.0, CY_COR + 0.9, CZ)
    m = person("Minji", "민지", mp, 0.15, (("기쁨", 0.8),))
    heart(m, Lt(10) + 0.25, 0.3)
    corridor_girls(4, 4, 14, Lt(10), Lt(10) + 0.4, prefix="Mg")

    def fn(u):
        p = V(-6.5 + 7.5 * u, CY_COR - 0.6, CZ + 1.45)
        tg = head_of(mp) + V(0, 0, 0.45)
        if u > 0.78:                                     # 지나치며 휙
            k = smooth((u - 0.78) / 0.22)
            tg = lerp(tg, p + V(6, -1, 0), k)
        return p, tg, 0, 30

elif shot == "m_caf":                                   # 11a: 급식실
    for i in range(8):
        x = 9.0 + (i % 4) * 4.0
        y = 1.6 + (i // 4) * 1.9 + 0.65
        of = HERO[i % 4] if i % 2 == 0 else BOYS[i % 2]
        ch = person(f"Cf{i}", of, (x, y, 0.0), 0.0, (("기쁨", 0.6),), extra=[sit, hands_desk])
        if of in HERO:
            heart(ch, T0 + 0.05 + i * 0.03, 0.26)
    fn = rush(V(9.0, 2.25, 2.05), (0.1, -1, 0), 3.2, 1.5, 0.3, 0.0, lens=(24, 32), p=3)

elif shot == "m_music":                                 # 11b: 음악실 피아노
    xc, z0 = S.MUSIC_BAY * S.BAY, S.MUSIC_FLOOR * S.FH
    ch = person("Pianist", "여주C", (xc - 2.0, 6.2, z0), 0.0, (("기쁨", 0.7),), extra=[sit, hands_desk])
    heart(ch, T0 + 0.08, 0.3)
    fn = orbit(V(xc - 2.0, 6.2, z0 + 1.85), 1.9, 1.5, -125, -70, 0.1, 0.0, 28)

elif shot == "m_field":                                 # 11c: 운동장
    for i in range(6):
        p = V(-6 + i * 2.4, -20 - (i % 2) * 1.5, 0.04)
        of = HERO[i % 4] if i % 3 != 1 else BOYS[0]
        ch = person(f"Fd{i}", of, p, rnd.uniform(-0.5, 0.5), (("기쁨", 0.8),))
        if of in HERO:
            heart(ch, T0 + 0.05 + i * 0.04, 0.3)
    fn = path(V(-7.5, -24.5, 1.6), V(-4.5, -23.5, 1.9), V(-6, -20, 2.1), V(-3.6, -20, 2.2), lens=(26, 30), ease=lambda u: u)

elif shot == "aerial12":                                # 12: 학교 상공 드론 선회, 하트들이 별처럼
    r_ = random.Random(9)
    for i in range(46):
        if i < 26:
            bx = r_.choice(list(S.BAYS))
            p = V(bx * S.BAY + r_.uniform(-3, 3), -1.2, r_.choice((1, 2)) * S.FH + r_.uniform(0.8, 2.6))
        else:
            p = V(r_.uniform(-40, 40), r_.uniform(-60, -12), r_.uniform(1.8, 4.0))
        free_heart(p, T0 + r_.uniform(0.0, DUR * 0.6), r_.uniform(2.6, 4.2))
    fn = orbit(V(0, -18, 4), 66, 58, -42, -18, 40, 34, (24, 25))   # 천천히 선회

elif shot == "rule_intro":                              # 13: 하트 하나 클로즈업, 천천히 회전
    free_heart(V(CX + 0.5, 1.6, CZ + 1.6), T0 - 1.0, 0.45)
    cam.data.dof.use_dof = True
    cam.data.dof.aperture_fstop = 2.0
    fn = orbit(V(CX + 0.5, 1.6, CZ + 1.6), 1.6, 1.3, -120, -60, 0.1, 0.0, 50)
    cam.data.dof.focus_distance = 1.45

elif shot in ("rule_small", "rule_grow", "rule_rise", "rule_crack", "rule_break"):   # 14~18: 규칙
    gp = seat_xy(1, 3)
    g = person("RuleGirl", "여주B", gp, YAW_BOARD, (("평온", 0.7), (Lt(14) + 0.6, "기쁨", 0.7), (Lt(17), "슬픔", 0.6)),
               extra=[sit, hands_desk])
    classroom_students(skip=((1, 3),))
    kw = dict(grow=(Lt(15), Le(15) + 0.4, 0.5), lift=(Lt(16) + 0.3, Le(16), 0.65), crack_t=Lt(17) + 0.45, break_t=Lt(18) + 0.85)
    heart(g, Lt(14) + 0.8, 0.18, **kw)
    hp = head_of(gp, SEAT_FACE)
    if shot == "rule_small":
        fn = rush(hp + V(0, 0, 0.45), (-1, 0.3, 0), 2.8, 1.5, 0.2, 0.1, lens=(32, 40), p=2)
    elif shot == "rule_grow":
        fn = path(hp + V(-1.5, 0.4, 0.6), hp + V(-1.3, 0.35, 0.7), hp + V(0, 0, 0.75), hp + V(0, 0, 0.85), lens=(40, 34))
    elif shot == "rule_rise":
        fn = path(hp + V(-1.8, 0.5, 0.6), hp + V(-1.6, 0.4, 1.2), hp + V(0, 0, 0.9), hp + V(0, 0, 1.6), lens=(30, 30))
    elif shot == "rule_crack":
        fn = path(hp + V(-1.4, 0.2, 1.55), hp + V(-1.0, 0.15, 1.6), hp + V(0, 0, 1.57), hp + V(0, 0, 1.57), lens=(45, 55))
    else:
        fn = path(hp + V(-2.0, 0.4, 1.4), hp + V(-2.3, 0.6, 1.35), hp + V(0, 0, 1.55), hp + V(0, 0, 1.3), lens=(36, 32))

elif shot == "haru_back":                               # 19: 하루 뒤통수 너머 하트들
    hp = V(-14, CY_COR, CZ)
    person("Haru", "하루", hp, -math.pi / 2, (("평온", 0.7),))
    corridor_girls(6, -10, 4, T0 - 1, T0 - 0.5, prefix="Bg")
    fn = path(hp + V(-1.4, 0.35, 1.75), hp + V(-1.0, 0.3, 1.7), V(0, CY_COR, CZ + 1.6), V(0, CY_COR, CZ + 1.6), lens=(26, 30))

elif shot == "haru_eye":                                # 20: 하루 눈 클로즈업, 눈동자에 하트
    h = haru_seated((("평온", 0.6), (Lt(20) + 0.3, "의심", 0.6)))
    fc = head_of(seat_xy(*HARU_RC), SEAT_FACE)
    eye = fc + V(-0.205, -0.07, 0.05)
    tiny = free_heart(eye + V(-0.012, 0, 0), T0 + 0.2, 0.025, glow=4.0)
    fn = path(eye + V(-0.5, -0.05, 0.02), eye + V(-0.16, -0.01, 0.0), eye, eye, lens=(60, 85), ease=ease_out)

elif shot in ("walk_hall", "pass_pop", "wave_pop", "smug"):    # 21~24: 신난 하루
    v = 1.25
    t_start = Lt(21) - 0.5
    x_start = -22.0
    hx = lambda t: x_start + v * max(0.0, t - t_start)
    emo = (("기쁨", 0.6), (Lt(24), "흥분", 0.9))
    wave = []
    if shot == "wave_pop":
        wave = [lambda ch, t: arm(ch, 1, -10, 150 + 18 * math.sin(t * 9.0)) if t > Lt(23) + 0.2 else None]
    h = person("Haru", "하루", V(x_start, CY_COR, CZ), math.pi / 2, emo, walk=(v, t_start), extra=wave)   # +x 로 걸음
    xs = [hx(Lt(22)) + 1.5 + i * 1.6 for i in range(7)]
    for i, x in enumerate(xs):
        side = 1 if i % 2 == 0 else -1
        p = V(x, CY_COR + side * 1.05, CZ)
        g = person(f"Pg{i}", HERO[i % 4], p, (0.0 if side > 0 else math.pi) + 0.3 * side, (("기쁨", 0.7),))
        born = t_start + (x - 0.8 - x_start) / v
        heart(g, born, 0.26)
        if shot == "wave_pop" and i == 2:
            heart(g, born + 0.35, 0.2)
    if shot == "smug":
        def fn(u):
            t = T0 + u * DUR
            x = hx(t)
            return V(x + mixf(2.4, 1.6, smooth(u)), CY_COR - 0.35, CZ + mixf(1.2, 1.5, u)), V(x, CY_COR, CZ + 1.55), 0, mixf(28, 36, smooth(u))
    else:
        def fn(u):
            t = T0 + u * DUR
            x = hx(t)
            return V(x + 2.6, CY_COR - 0.2, CZ + 1.5), V(x, CY_COR, CZ + 1.35), 0, 26

elif shot in ("silence", "backdoor", "sea_enter"):       # 25~27: 세아
    classroom_students()
    h = haru_seated((("평온", 0.7), (Lt(25), "의심", 0.5)))
    if shot == "silence":
        sp = seat_xy(*SEA_RC)
        fn = path(sp + V(-2.4, -1.0, 1.4), sp + V(-1.6, -0.6, 1.3), sp + V(0, 0, 0.9), sp + V(0, 0, 0.9), lens=(30, 36))
    elif shot == "backdoor":
        dp = V(CX + 3.2, S.YW, CZ + 1.2)
        fn = path(dp + V(-3.0, -5.0, 1.5), dp + V(-2.2, -3.6, 1.1), dp + V(0, 0, -0.2), dp + V(0, 0, -0.2), lens=(26, 32))
    else:
        sp = seat_xy(*SEA_RC)
        sea = person("Sea", "세아", sp + V(0.15, 0.5, 0), YAW_BOARD + 0.4, (("평온", 0.8),),
                     extra=[lambda ch, t: arm(ch, 1, -55, 0)])
        bag = prop_box("Bag", (0.32, 0.12, 0.26), (180, 60, 70), sea.arms[1], (0, -0.1, -0.55))
        fn = rush(head_of(sp + V(0.15, 0.5, 0)), (-1, -0.4, 0), 3.2, 1.6, 0.2, 0.0, lens=(30, 40), p=3)

elif shot in ("two_gates", "walk_two", "morning_walk", "sunset_walk", "red_sky", "look_sky", "fork_road", "sea_waits",
              "empty_road", "fb_sky"):                    # 등굣길·집
    gz = lambda x, y: hz(x, y) + 0.06
    if shot == "two_gates":
        hh, hs = S.HOUSE_HARU, S.HOUSE_SEA
        fn = path(V(0, -147, gz(0, -147) + 1.0), V(0, -143, gz(0, -143) + 7.5), V(0, -157, gz(0, -157) + 1.5),
                  V(0, -158, gz(0, -158) + 2.5), lens=(22, 20))
    elif shot == "sea_waits":
        gp = V(S.HOUSE_HARU.x - 1.5, -153.5, 0)
        gp.z = gz(gp.x, gp.y)
        person("Sea", "세아", gp, math.pi, (("평온", 0.6), (Lt(46) + 0.6, "슬픔", 0.5)))
        fn = path(gp + V(3.5, 3.5, 1.6), gp + V(2.4, 2.4, 1.5), head_of(gp), head_of(gp), lens=(30, 36))
    else:
        v = 1.1
        y_at = lambda t, y0, t0: y0 + v * (t - t0)        # 북쪽(학교)으로 걸음
        going_home = shot in ("sunset_walk", "empty_road")
        if going_home:
            y0, yaw, sgn = -80.0, 0.0, -1                  # 남쪽으로 (집으로)
        else:
            y0, yaw, sgn = -140.0, math.pi, 1
        t_st = T0 - 0.5
        both = shot in ("walk_two", "morning_walk", "sunset_walk", "red_sky", "look_sky", "fb_sky")
        hpos = V(-0.6, y0, gz(-0.6, y0))
        h = person("Haru", "하루", hpos, yaw, (("기쁨", 0.6),) if shot != "look_sky" else (("의심", 0.7),),
                   walk=None if shot in ("look_sky",) else (v, t_st))
        if both:
            person("Sea", "세아", V(0.6, y0, gz(0.6, y0)), yaw, (("기쁨", 0.6),), walk=None if shot == "look_sky" else (v, t_st))

        def gfix(ch, t):
            p = ch.root.location
            p.z = gz(p.x, p.y)
        for ch, tl, ex in actors:
            ex.append(gfix)
        ymid = lambda t: y0 + sgn * v * max(0.0, t - t_st)
        if shot == "look_sky":
            for ch, tl, ex in actors:
                ex.append(lambda ch, t: setattr(ch.neck, "rotation_euler", (math.radians(-38), math.radians(8), 0)))
            p = hpos
            fn = path(p + V(1.2, -sgn * 1.6, 1.2), p + V(1.0, -sgn * 1.3, 1.1), p + V(0, 0, 1.9), p + V(0, sgn * 2, 3.5), lens=(30, 34))
        elif shot in ("red_sky", "fb_sky"):
            if shot == "fb_sky":
                giant_heart(glow=0.6)

            def fn(u):
                t = T0 + u * DUR
                y = ymid(t)
                p = V(0, y - sgn * 4.5, gz(0, y) + 1.4)
                tg = lerp(V(0, y, gz(0, y) + 1.4), V(0, y + sgn * 60, gz(0, y) + 70), smooth(u))
                return p, tg, 0, 22
        elif shot == "fork_road":
            def fn(u):
                t = T0 + u * DUR
                y = ymid(t)
                return V(8, y - 8, gz(0, y) + 9), V(0, y, gz(0, y) + 0.8), 0, 30
        else:
            front = shot in ("morning_walk",)

            def fn(u):
                t = T0 + u * DUR
                y = ymid(t)
                g = gz(0, y)
                if front:
                    return V(0.2, y + sgn * 3.2, g + 1.3), V(0, y, g + 1.25), 0, 30
                return V(0.4, y - sgn * 3.6, g + 1.6), V(0, y + sgn * 1.0, g + 1.1), 0, 28

elif shot in ("lunch", "sea_lunch"):                    # 31, 47: 급식실
    hp, sp = V(13.0, 2.25, 0), V(14.0, 2.25, 0)
    if shot == "lunch":
        person("Haru", "하루", hp, 0.0, (("기쁨", 0.6),), extra=[sit, hands_desk])
        person("Sea", "세아", sp, 0.0, (("기쁨", 0.8),), extra=[sit, lambda ch, t: (arm(ch, -1, -70, -18), arm(ch, 1, -60, 0))])
        fn = path(V(11.6, 0.55, 1.45), V(12.6, 0.6, 1.4), V(13.5, 2.25, 1.35), V(13.6, 2.25, 1.35), lens=(24, 28))
    else:
        person("Sea", "세아", sp, 0.0, (("슬픔", 0.6),), extra=[sit, hands_desk])
        for i in range(5):
            person(f"Lc{i}", (GIRLS + BOYS)[i], V(20.5 + i * 1.0, 4.15, 0), 0.0, (("기쁨", 0.6),), extra=[sit, hands_desk])
        fn = path(V(9, -0.5, 1.9), V(10.2, -0.2, 1.6), V(14, 2.25, 0.9), V(14, 2.25, 0.95), lens=(30, 38))

elif shot in ("empty_head", "glance", "compliment", "sea_meh", "jelly", "sea_eat", "empty2", "why_you", "sulk"):  # 교실 둘
    classroom_students(skip=((0, 1), (1, 1)))
    turn = lambda ch, t: setattr(ch.neck, "rotation_euler", (0, 0, math.radians(-55)))     # 하루가 세아 쪽(+y) 봄
    hemo = {"empty_head": (("의심", 0.8),), "glance": (("의심", 0.6),), "compliment": (("당황", 0.6),),
            "jelly": (("기쁨", 0.6),), "why_you": (("슬픔", 0.6),), "sulk": (("슬픔", 0.55),)}.get(shot, (("평온", 0.6),))
    hex_ = [turn] if shot in ("glance", "compliment", "jelly", "why_you", "sea_meh", "sea_eat") else []
    if shot == "jelly":
        hex_.append(lambda ch, t: arm(ch, -1, -80, -25))
    h = haru_seated(hemo, hex_)
    semo = {"sea_meh": (("의심", 0.7),), "sea_eat": (("기쁨", 0.9),)}.get(shot, (("평온", 0.6),))
    sex = []
    if shot in ("sea_eat",):
        sex.append(lambda ch, t: arm(ch, 1, -125, 8))
    sea = sea_seated(semo, sex)
    if shot in ("jelly", "sea_eat"):
        holder = h if shot == "jelly" else sea
        prop_box("Jelly", (0.16, 0.05, 0.22), (255, 170, 60), holder.arms[-1 if shot == "jelly" else 1], (0, -0.06, -0.62))
    if shot == "empty_head":
        mark(h, "?", Lt(33) + 0.9)
    hp, sp = seat_xy(*HARU_RC), seat_xy(*SEA_RC)
    hf, sf = head_of(hp, SEAT_FACE), head_of(sp, SEAT_FACE)
    mid2 = (hf + sf) / 2
    if shot == "empty_head":
        fn = path(sf + V(-2.6, -0.2, 0.6), sf + V(-2.1, -0.15, 0.55), sf + V(0, -0.25, 0.4), sf + V(0, -0.25, 0.45), lens=(30, 36))
    elif shot == "empty2":
        fn = path(sf + V(-1.6, 0.6, 0.9), sf + V(-1.5, 0.55, 0.95), sf + V(0, 0, 0.8), sf + V(0, 0, 0.8), lens=(60, 62))
    elif shot in ("glance", "compliment", "jelly", "why_you"):
        e = rush(sf, (-1, -0.9, 0), 2.0, 1.3 if shot != "why_you" else 0.8, 0.1, 0.0, lens=(30, 38), p=3)
        fn = e if shot != "glance" else path(hf + V(-1.4, -0.5, 0.15), hf + V(-1.2, -0.45, 0.1), sf, sf + V(0, 0, 0.5), lens=(32, 34))
    elif shot in ("sea_meh", "sea_eat"):
        fn = path(sf + V(-0.95, 0.25, 0.05), sf + V(-0.8, 0.2, 0.03), sf, sf, lens=(45, 50))
    else:                                                # sulk
        fn = path(hf + V(-1.7, 0.1, 0.1), hf + V(-1.4, 0.05, 0.05), hf, hf, lens=(36, 40))

elif shot in ("others_pop",):                           # 42: 복도 여기저기 하트
    corridor_girls(8, -14, 6, T0 + 0.1, T0 + DUR * 0.7, prefix="Og")
    fn = path(V(-17, 9.6, CZ + 1.6), V(-14, 9.7, CZ + 1.7), V(-4, CY_COR, CZ + 1.6), V(-2, CY_COR, CZ + 1.6), lens=(22, 24))

elif shot in ("sleeve", "cold", "slowmo", "sea_face", "hall_wide", "yuna_heart", "crack", "minji_crack", "chain",
              "shatter", "girls_stare", "sea_leaves", "haru_alone", "empty_hall"):          # 49~62: 복도 사건
    hp = V(-6.0, CY_COR, CZ)
    sp = V(-5.1, CY_COR - 0.1, CZ)
    turned = Lt(50) + 0.4
    h_emo = (("평온", 0.6), (Lt(50), "분노", 0.55), (Lt(53), "당황", 0.7), (Lt(59), "슬픔", 0.55))

    def haru_turn(ch, t):
        k = smooth(min(1.0, max(0.0, (t - turned) / 0.45)))
        ch.root.rotation_euler = (0, 0, math.pi / 2 + k * math.pi * 0.85)
    h = person("Haru", "하루", hp, math.pi / 2, h_emo, extra=[haru_turn])
    sea_gone = shot in ("girls_stare", "haru_alone", "empty_hall")
    if not sea_gone:
        def sea_act(ch, t):
            if Lt(49) <= t < Lt(51) + 0.3:
                arm(ch, -1, -75, -12)                   # 소매 잡기
            if shot == "sea_leaves":
                ch.root.rotation_euler = (0, 0, math.pi / 2)
        swalk = (1.0, Lt(60)) if shot == "sea_leaves" else None
        person("Sea", "세아", sp, -math.pi / 2 if shot != "sea_leaves" else math.pi / 2,
               (("평온", 0.6), (Lt(49), "의심", 0.5), (Lt(51) + 0.4, "슬픔", 0.9)), walk=swalk, extra=[sea_act])
    # 지켜보는 여학생들 (유나·민지 포함)
    cr0 = Lt(55) + 0.3
    yp = V(-9.8, CY_COR + 1.0, CZ)
    mp = V(-2.2, CY_COR + 1.0, CZ)
    y = person("Yuna", "유나", yp, 0.25, (("기쁨", 0.5), (Lt(53), "놀람", 0.6), (Lt(55), "슬픔", 0.7)))
    m = person("Minji", "민지", mp, -0.25, (("기쁨", 0.5), (Lt(53), "놀람", 0.6), (Lt(56), "슬픔", 0.7)))
    heart(y, T0 - 2, 0.3, crack_t=cr0, break_t=Lt(58) + 0.15)
    heart(m, T0 - 2, 0.3, crack_t=Lt(56) + 0.3, break_t=Lt(58) + 0.4)
    others = []
    for i, (x, sd) in enumerate(((-12.5, 1), (-11.2, -1), (-8.0, -1), (-3.8, -1), (-0.8, 1), (0.8, -1))):
        p = V(x, CY_COR + sd * 1.0, CZ)
        g = person(f"Wg{i}", HERO[i % 4], p, (0.0 if sd > 0 else math.pi) + (0.5 if x < hp.x else -0.5) * sd,
                   (("기쁨", 0.5), (Lt(53), "놀람", 0.6), (Lt(57), "슬픔", 0.6)))
        heart(g, T0 - 2, 0.26, crack_t=Lt(57) + 0.1 + i * 0.12, break_t=Lt(58) + 0.55 + i * 0.13)
        others.append(p)
    hf, sf = head_of(hp), head_of(sp)
    if shot == "sleeve":
        fn = path(V(-7.3, 11.4, CZ + 1.5), V(-6.9, 11.3, CZ + 1.45), V(-5.55, CY_COR, CZ + 1.15), V(-5.55, CY_COR, CZ + 1.15), lens=(28, 32))
    elif shot == "cold":
        fn = path(V(-7.4, 11.1, CZ + 1.55), V(-7.1, 10.95, CZ + 1.55), hf + V(0, 0, -0.05), hf + V(0, 0, -0.05), lens=(40, 46))
    elif shot == "slowmo":
        fn = path(V(-5.55, 9.25, CZ + 1.5), V(-5.55, 9.3, CZ + 1.48), V(-5.55, 11.6, CZ + 1.35),
                  V(-5.55, 11.6, CZ + 1.37), lens=(20, 21), ease=lambda u: u)
    elif shot == "sea_face":
        fn = path(sf + V(-0.85, -0.25, 0.05), sf + V(-0.72, -0.2, 0.03), sf, sf, lens=(50, 56))
    elif shot == "hall_wide":
        fn = path(V(-17, CY_COR, CZ + 2.6), V(-15.5, CY_COR, CZ + 2.4), V(-4, CY_COR, CZ + 1.2), V(-4, CY_COR, CZ + 1.2), lens=(20, 22))
    elif shot == "yuna_heart":
        yh = head_of(yp, FACE + 0.78)
        fn = path(yh + V(0.5, -2.6, -0.1), yh + V(0.4, -2.2, -0.05), yh, yh, lens=(70, 80))
    elif shot == "crack":
        yh = head_of(yp, FACE + 0.78)
        fn = path(yh + V(0.3, -1.5, 0), yh + V(0.25, -1.3, 0), yh, yh, lens=(85, 90), ease=lambda u: u)
    elif shot == "minji_crack":
        mh = head_of(mp, FACE + 0.78)
        fn = path(mh + V(-0.4, -2.0, 0), mh + V(-0.35, -1.7, 0), mh, mh, lens=(70, 78))
    elif shot == "shatter":                              # 하루 시점: 지켜보던 여학생들
        fn = path(V(-7.0, CY_COR - 0.2, CZ + 1.5), V(-7.6, CY_COR - 0.2, CZ + 1.5), V(-12, CY_COR, CZ + 1.4), V(-12, CY_COR, CZ + 1.4),
                  lens=(26, 32))
    elif shot == "chain":
        fn = path(V(-14, CY_COR - 0.4, CZ + 2.3), V(1.5, CY_COR - 0.4, CZ + 2.3), V(-9, CY_COR, CZ + 2.2), V(4, CY_COR, CZ + 2.2),
                  lens=(24, 24), ease=lambda u: u)
    elif shot == "girls_stare":
        fn = path(hf + V(-2.4, -0.9, 0.3), hf + V(-2.0, -0.8, 0.25), hf, hf, lens=(26, 30))
    elif shot == "sea_leaves":
        def fn(u):
            t = T0 + u * DUR
            sx = sp.x + 1.0 * max(0.0, t - Lt(60))
            return V(-7.6, CY_COR - 0.3, CZ + 1.5), V(sx, CY_COR, CZ + 1.3), 0, 32
    elif shot == "haru_alone":
        fn = path(hf + V(-1.5, 0.75, 0.1), hf + V(-1.2, 0.6, 0.05), hf, hf, lens=(38, 42))
    else:
        fn = path(hf + V(-2.0, -0.4, 0.4), hf + V(-9.0, -0.3, 1.6), hf, hf + V(0, 0, -0.1), lens=(30, 24))

elif shot in RAIN_SHOTS:                                 # 63~94 (fb_sky 제외): 비 오는 현관·길
    EP = V(0.9, -2.9, 0.0)                               # 하루: 현관 캐노피 아래
    SP = V(1.65, -2.9, 0.0)                              # 세아: 오른쪽에 붙어서 섬
    rain_here((0, -30, 0), (60, 50, 26), 14000, pink=Lt(76) + 0.2 if shot in ("drops", "rain_up", "pink_street", "rise",
                                                                                  "breath", "clouds_part", "giant", "skim",
                                                                                  "tiny", "dive_back", "blush", "smile",
                                                                                  "hands", "lets_go", "puddle", "reflect",
                                                                                  "my_heart", "final") else None)
    if shot in ("rise", "breath", "clouds_part", "giant", "skim", "tiny", "dive_back", "final"):
        cl = clouds(120, 28, 200, -60)
        if shot == "clouds_part":
            base = {o.name: o.location.copy() for o in cl}

            def part(t):
                k = smooth(min(1.0, max(0.0, (t - T0) / DUR)))
                for o in cl:
                    b_ = base[o.name]
                    d = Vector((b_.x, b_.y + 60, 0)).normalized()
                    o.location = b_ + d * 90 * k
            extras_t.append(part)
        elif shot in ("giant", "skim", "tiny", "dive_back", "final"):
            for o in cl:
                o.location.x += 150 * (1 if o.location.x > 0 else -1)
    if shot in ("giant", "skim", "tiny", "dive_back", "breath", "clouds_part", "final", "rise"):
        giant_heart()
    fb = shot in ("fb1", "fb2")
    if shot == "storm":
        for i in range(5):
            person(f"Rs{i}", (GIRLS + BOYS)[i], V(-8 + i * 3.5, -20, 0.04), math.pi + 0.3, (("평온", 0.6),), walk=(1.4, T0 - 1))
        fn = path(V(0, -70, 30), V(0, -50, 14), V(0, -10, 2), V(0, -2, 3), lens=(20, 22))
    elif fb:                                             # 회상: 예전 비 오는 날, 우산 함께 (기울어진 우산, 젖는 어깨)
        y0 = -100.0
        hpos, spos = V(-0.35, y0, hz(-0.35, y0) + 0.06), V(0.35, y0, hz(0.35, y0) + 0.06)
        h = person("Haru", "하루", hpos, math.pi, (("기쁨", 0.6),), walk=(0.9, T0 - 0.5))
        sea = person("Sea", "세아", spos, math.pi, (("기쁨", 0.6),), walk=(0.9, T0 - 0.5), extra=[lambda ch, t: arm(ch, -1, -150, 18)])
        umbrella(sea, -1, -28)
        wet = pbr.flat_mat("세아_suit_wet", pbr.srgb(24, 30, 52), 0.25, coat=0.6)
        sh_ = prop_box("WetShoulder", (0.36, 0.36, 0.2), (24, 30, 52), sea.arms[1], (0, 0, 0.0))
        sh_.data.materials[0] = wet

        def gfix(ch, t):
            p = ch.root.location
            p.z = hz(p.x, p.y) + 0.06
        for ch, tl, ex in actors:
            ex.append(gfix)
        if shot == "fb1":
            def fn(u):
                y = y0 + 0.9 * (T0 + u * DUR - (T0 - 0.5))
                g = hz(0, y)
                return V(0.3, y + 3.6, g + 1.4), V(0, y, g + 1.3), 0, 32
        else:
            def fn(u):
                y = y0 + 0.9 * (T0 + u * DUR - (T0 - 0.5))
                g = hz(0, y)
                return V(1.9, y + 1.6, g + 1.5), V(0.6, y, g + 1.3), 0, 34
    else:
        h_emo = (("슬픔", 0.4),)
        if shot in ("umbrella_in", "sea_side", "sea_line"):
            h_emo = (("슬픔", 0.5), (Lt(68), "놀람", 0.6))
        elif shot in ("tilted", "sorry"):
            h_emo = (("슬픔", 0.7),)
        elif shot in ("look_up", "drops", "rain_up", "pink_street", "rise", "breath"):
            h_emo = (("슬픔", 0.4), (Lt(76), "놀람", 0.8))
        elif shot in ("blush", "smile", "hands", "lets_go", "puddle", "reflect", "my_heart", "final"):
            h_emo = (("당황", 0.6), (Lt(89), "기쁨", 0.7), (Lt(93), "기쁨", 1.0))
        sea_in = shot not in ("storm", "entrance", "umbrellas", "haru_front")
        walking = shot in ("lets_go", "puddle")
        at_puddle = shot in ("reflect", "my_heart", "final")
        hx_ = []
        if shot in ("look_up", "drops", "rain_up", "pink_street", "rise", "breath"):
            hx_.append(lambda ch, t: setattr(ch.neck, "rotation_euler", (math.radians(-35), 0, 0)) if t > Lt(75) + 0.5 else None)
        if shot in ("hands", "lets_go"):
            hx_.append(lambda ch, t: arm(ch, 1, -38, -12) if t > Lt(89) + 0.4 else None)
        if walking:
            start = V(1.0, -6.5, 0.0)
            h = person("Haru", "하루", start, 0.0, h_emo, walk=(0.8, Lt(90) + 0.3), extra=hx_)
        elif at_puddle:
            h = person("Haru", "하루", V(1.0, -9.3, 0.0), 0.0, h_emo, extra=hx_)
        else:
            h = person("Haru", "하루", EP, 0.0, h_emo, extra=hx_)
        if sea_in:
            s_emo = (("평온", 0.6), (Lt(70), "기쁨", 0.4), (Lt(74), "놀람", 0.4), (Lt(87), "당황", 0.8), (Lt(88), "기쁨", 0.9))
            sx_ = [lambda ch, t: arm(ch, 1, -150, -16)]          # 왼손(바깥쪽)으로 우산, 오른손은 하루 쪽
            if shot in ("hands", "lets_go"):
                sx_.append(lambda ch, t: arm(ch, -1, -38, 12) if t > Lt(89) + 0.3 else None)
            sstart = V(1.75, -6.5, 0.0) if walking else (V(1.75, -9.3, 0.0) if at_puddle else SP)
            sea = person("Sea", "세아", sstart, 0.0, s_emo, walk=(0.8, Lt(90) + 0.3) if walking else None, extra=sx_)
            tilt = -24 if shot not in ("umbrella_in",) else -10
            um = umbrella(sea, 1, tilt)
            if shot == "umbrella_in":
                base_loc = um.location.copy()

                def drop_in(t):
                    k = smooth(min(1.0, max(0.0, (t - Lt(68)) / 0.7)))
                    um.location = base_loc + Vector((0, 0, 1.2 * (1 - k)))
                    um.hide_render = t < Lt(68) - 0.05
                extras_t.append(drop_in)
            for nm_, o_ in (("blush", None),):
                pass
            if shot in ("tilted",):
                wet = pbr.flat_mat("세아_suit_wet", pbr.srgb(24, 30, 52), 0.25, coat=0.6)
                sh_ = prop_box("WetShoulder", (0.36, 0.36, 0.2), (24, 30, 52), sea.arms[1], (0, 0, 0.0))
                sh_.data.materials[0] = wet
        if shot in ("my_heart", "final", "reflect", "puddle"):
            heart(h, Lt(93) + 0.2, 0.32, grow=(Lt(94), Le(94), 1.4), lift=(Lt(94) + 0.3, Le(94) + 0.3, 1.2))
        if shot == "umbrellas":
            for i in range(6):
                p = V(-3.0 + (i % 3) * 1.1, -2.0 - (i // 3) * 0.8, 0.0)
                ch = person(f"Ub{i}", (GIRLS + BOYS)[i % 5], p, 0.0, (("기쁨", 0.6),), walk=(1.2, T0 - 0.3),
                            extra=[lambda ch, t: arm(ch, -1, -150, 16)])
                umbrella(ch, -1, -5, ((60, 120, 200), (240, 200, 60), (90, 170, 120))[i % 3], f"Um{i}")
        if shot in ("puddle", "reflect", "my_heart", "final"):
            puddle((1.1, -10.9), 1.6)
        if shot in ("reflect", "my_heart", "final") and sea_in:
            um.hide_render = True                        # 분홍 비: 우산 접음 (하루 하트가 우산에 안 가리게)
        hf = head_of(EP)
        sf = head_of(SP)
        mid = (hf + sf) / 2
        if shot == "entrance":
            fn = path(V(0.9, -9.5, 1.6), V(0.9, -8.0, 1.5), hf, hf, lens=(30, 34))
        elif shot == "umbrellas":
            fn = path(V(4.0, -5.5, 1.5), V(3.6, -6.0, 1.5), V(-1, -5, 1.3), V(-1, -9, 1.3), lens=(24, 24))
        elif shot == "haru_front":
            fn = path(hf + V(0, -1.4, 0.0), hf + V(0, -1.1, 0.0), hf, hf, lens=(40, 44))
        elif shot == "umbrella_in":
            fn = path(hf + V(0.1, -1.5, 0.3), hf + V(0.2, -1.8, 0.5), hf + V(0, 0, 0.2), hf + V(0.2, 0, 0.6), lens=(32, 30))
        elif shot == "sea_side":
            fn = path(sf + V(-0.2, -2.2, 0.3), sf + V(-0.15, -1.6, 0.1), sf, sf, lens=(34, 40))
        elif shot == "sea_line":
            fn = path(sf + V(-0.6, -1.3, 0.0), sf + V(-0.5, -1.15, 0.0), sf, sf, lens=(40, 44))
        elif shot == "tilted":
            fn = orbit(mid + V(0, 0, 0.3), 1.8, 1.7, -60, -30, 0.5, 0.6, 32)
        elif shot == "sorry":
            fn = path(hf + V(0.6, -1.1, 0.05), hf + V(0.5, -0.95, 0.03), sf, sf, lens=(38, 42))
        elif shot == "look_up":
            fn = path(hf + V(0.2, -1.2, -0.3), hf + V(0.15, -1.0, -0.35), hf, hf + V(0, 0, 0.3), lens=(36, 40))
        elif shot == "drops":
            c = V(0.0, -6.5, 1.5)
            fn = path(c + V(0, -1.2, 0), c + V(0, -1.0, 0.1), c, c + V(0, 0, 0.2), lens=(85, 90))
        elif shot == "rain_up":
            fn = path(V(0, -9, 1.2), V(0, -9, 6.0), V(0, -4, 2.0), V(0, -4, 14.0), lens=(24, 24))
        elif shot == "pink_street":
            fn = orbit(V(0, -20, 1.0), 26, 22, -100, -70, 8, 6, 22)
        elif shot == "rise":                             # 하루 얼굴 -> 우산 너머 하늘로 틸트업하며 상승
            fn = path(mid + V(0, -1.2, 0.0), mid + V(0, -14, 45), hf + V(0, 0, 0.1), GH_C, lens=(30, 18), ease=lambda u: smooth(u) ** 1.3)
        elif shot == "breath":                           # 숨이 멎은 하루 얼굴, 분홍빛
            fn = path(hf + V(0, -1.3, -0.4), hf + V(0, -1.1, -0.35), hf + V(0, 0, -0.1), hf + V(0, 0, -0.05), lens=(40, 44))
            gl = look.point("PinkGlow", hf + V(0, -0.6, 2.2), 90, (1.0, 0.45, 0.6), 0.6)
        elif shot == "clouds_part":                      # 땅에서 올려다봄: 구름이 갈라지며 하늘 가득 하트
            fn = path(V(1.2, -12, 1.5), V(1.2, -14, 1.2), V(1.2, -3, 9), GH_C, lens=(18, 16))
        elif shot == "giant":
            fn = orbit(GH_C, 420, 380, -112, -68, -60, -40, 18)
        elif shot == "skim":
            fn = path(GH_C + V(-260, -120, 40), GH_C + V(-60, -150, 80), GH_C + V(-40, 0, 0), GH_C + V(40, 0, 20), lens=(20, 20),
                      ease=lambda u: u)
        elif shot == "tiny":
            fn = path(V(1.3, -12, 0.5), V(1.3, -13, 0.4), V(1.3, -4.3, 6.9), V(1.3, -5.3, 6.8), lens=(16, 16))   # 작은 두 사람 위로 하늘 가득 하트
        elif shot == "dive_back":
            fn = path(V(1.3, -60, 60), mid + V(0, -2.6, 0.5), mid, mid, lens=(60, 32), ease=lambda u: inout(u, 2.5))
        elif shot in ("blush", "smile"):
            fn = path(sf + V(-0.5, -0.9, 0.0), sf + V(-0.42, -0.8, 0.0), sf, sf, lens=(46, 50))
        elif shot == "hands":
            hm = (EP + SP) / 2 + V(0, -0.25, 0.7)
            fn = path(hm + V(0.1, -1.0, 0.05), hm + V(0.5, -1.6, 0.7), hm, hm + V(0, 0, 0.5), lens=(42, 30))
        elif shot == "lets_go":
            def fn(u):
                t = T0 + u * DUR
                y = -6.5 - 0.8 * max(0.0, t - (Lt(90) + 0.3))
                return V(1.4, y + 3.4, 1.9), V(1.4, y, 1.2), 0, 30
        elif shot == "puddle":
            fn = path(V(1.6, -12.9, 0.5), V(1.3, -12.3, 0.35), V(1.35, -8.0, 0.9), V(1.35, -9.0, 0.6), lens=(26, 30))
        elif shot == "reflect":
            fn = path(V(1.1, -12.6, 1.2), V(1.1, -12.5, 1.15), V(1.1, -11.3, 0.07), V(1.1, -11.25, 0.07), lens=(30, 32))
        elif shot == "my_heart":                         # 웅덩이 속 하트 -> 진짜 하루 머리 위 하트로 틸트업
            fn = path(V(1.1, -12.5, 1.15), V(1.1, -13.2, 1.6), V(1.1, -11.3, 0.07), V(1.0, -9.3, 2.6), lens=(30, 26))
        else:                                            # final: 두 하트가 하늘로, 크레인 업
            def fn(u):
                y = -6.5 - 0.8 * max(0.0, T0 + u * DUR - (Lt(90) + 0.3))
                p0 = V(1.4, -14.5, 1.2)
                p1 = V(1.4, -30, 22)
                return lerp(p0, p1, smooth(u) ** 1.3), lerp(V(1.4, -9.3, 1.8), GH_C, smooth(u) ** 1.5), 0, mixf(26, 18, smooth(u))

if fn is None:
    raise SystemExit(f"컷 정의 없음: {shot}")

key_camera(fn)
bpy.app.handlers.frame_change_post.append(handler)
look.preset(eng, "final", samples=spp, pct=pct, motion_blur=True)
sc.render.motion_blur_shutter = 0.3
if eng == "CYCLES":
    sc.render.use_persistent_data = True
sc.frame_start, sc.frame_end = f0, f1
os.makedirs(os.path.join(OUT, "frames"), exist_ok=True)
os.makedirs(os.path.join(OUT, "stills"), exist_ok=True)


def probe():
    bad, prev = [], None
    skip = ("Rain", "Petal", "Cloud", "Class", "Heart", "FreeHeart", "Giant")
    for fr in range(f0, f1 + 1):
        sc.frame_set(fr)
        dg = bpy.context.evaluated_depsgraph_get()
        c = cam.matrix_world.translation.copy()
        if prev is not None and (c - prev).length > 1e-4:
            hit, loc, nor, idx, ob, _ = sc.ray_cast(dg, prev, (c - prev).normalized(), distance=(c - prev).length)
            if hit and not ob.name.startswith(skip) and "glass" not in (ob.active_material.name.lower() if ob.active_material else ""):
                bad.append((fr, ob.name, "PASS"))
        prev = c
    os.makedirs(os.path.join(OUT, "probe"), exist_ok=True)
    json.dump(bad, open(os.path.join(OUT, "probe", f"{shot}.json"), "w", encoding="utf-8"), ensure_ascii=False)
    print("PROBE_DONE", shot, len(bad), bad[:6])


if mode == "probe":
    probe()
    sys.exit(0)
frames = [int(os.environ.get("STILL_F", (f0 + f1) // 2))] if mode == "still" else range(f0, f1 + 1)
for fr in frames:
    p = os.path.join(OUT, "stills" if mode == "still" else "frames", f"{shot}.png" if mode == "still" else f"f{fr:04d}.png")
    if mode != "still" and os.path.exists(p):
        continue
    sc.frame_set(fr)
    sc.render.filepath = p
    t = time.time()
    bpy.ops.render.render(write_still=True)
    print("FRAME", fr, round(time.time() - t, 1))
