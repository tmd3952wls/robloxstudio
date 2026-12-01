"""거울 속의 메리 — 본편 (컷 45개). 컷마다 별도 블렌더 프로세스.
blender -b --factory-startup --python film/mary.py -- <컷> [still|frames|probe] [pct] [samples]
 still : 컷 가운데(또는 STILL_F) 프레임 1장 -> out/stills/<컷>.png  + 카메라 충돌 검사(out/probe)
 frames: 전체 프레임 -> out/frames/fNNNN.png (이미 있으면 건너뜀)
배우는 frame_change 핸들러(절대 시각 t 초), 카메라는 프레임마다 키프레임.
"""
import os, sys, time, json, math, random
D = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, D)
import mary_world as W  # noqa: E402  (시네마틱_테스트 lib 경로 설정)
import bpy
from mathutils import Vector
import look
import mary_sets as SET
import cast
import shots as SH

OUT = os.path.join(D, "..", "out")
a = sys.argv[sys.argv.index("--") + 1:] if "--" in sys.argv else ["s01"]
shot = a[0]
mode = a[1] if len(a) > 1 else "frames"
pct = int(a[2]) if len(a) > 2 else 100
smp = int(a[3]) if len(a) > 3 else 48
S_ = SH.get(shot)
f0, f1 = S_["f0"], S_["f1"]
T0, DUR = (f0 - 1) / 30.0, (f1 - f0 + 1) / 30.0
L = SH.line_t
rnd = random.Random(hash(shot) % 10000)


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
house = SET.house()
liv = SET.living_room()
bath = SET.bathroom()
mw = SET.mirror_world()
SET.hallway_props()
letters = SET.help_letters()
DUSTY = S_.get("dusty", False)
old = SET.old_room(dusty=DUSTY)
cls = SET.classroom()
tnt = SET.tent()
look.world("kloofendal_48d_partly_cloudy_puresky", strength=0.02)

# ------------------------------------------------------------------ 조명 상태
LIGHTS = {}
EXPO = [0.0]


def lights(state):
    if state in ("party",):
        LIGHTS["liv"] = look.point("LivLight", (-3.5, 0, 2.45), 420, (1.0, 0.85, 0.65), 0.4)
        look.point("LivLamp2", (-6.0, -2.2, 1.6), 60, (1.0, 0.78, 0.5), 0.2)
        look.point("HallLight", (2.2, 1.5, 2.5), 50, (1.0, 0.82, 0.6), 0.2)
    if state in ("dark", "party_off"):
        EXPO[0] = 1.1                                  # 불 끈 장면: 노출을 올려 얼굴이 보이게
        look.area("LivMoon", (-4.4, -3.4, 1.6), (-3.5, 0.5, 0.3), 170, 1.6, (0.45, 0.58, 1.0))
        look.point("HallDim", (2.2, 1.5, 2.5), 6, (0.6, 0.7, 1.0), 0.2)
        look.area("HallMoon", (2.4, 1.5, 2.6), (2.4, 1.5, 0.0), 30, 1.2, (0.5, 0.6, 1.0))
        for mn in ("LampShade", "HallLampM"):              # 불 끈 장면: 전등갓이 빛나지 않게
            mt = bpy.data.materials.get(mn)
            if mt:
                mt.node_tree.nodes["Principled BSDF"].inputs["Emission Strength"].default_value = 0.0
    if state in ("bath", "dark"):
        look.area("BathMoon", (6.3, -1.85, 1.9), (6.9, 1.5, 0.6), 16, 1.3, (0.45, 0.6, 1.0))     # 남쪽 큰 창 달빛
        look.area("BathFill", (6.4, 1.5, 2.6), (6.9, 1.5, 1.0), 1.6, 3.0, (0.55, 0.65, 1.0))
        look.area("BathFillN", (6.4, 4.2, 2.4), (6.9, 1.5, 0.8), 1.2, 2.0, (0.5, 0.6, 1.0))
        look.point("HallDim2", (2.2, 1.5, 2.5), 4, (0.6, 0.7, 1.0), 0.2)
    if state == "bath_on":                              # 마지막: 불이 켜짐
        look.point("BathCeil", (6.4, 1.5, 2.55), 320, (1.0, 0.92, 0.82), 0.4)
        look.point("BathCeil2", (6.4, 3.8, 2.55), 160, (1.0, 0.92, 0.82), 0.4)
        look.point("BathCeil3", (6.4, -0.8, 2.55), 160, (1.0, 0.92, 0.82), 0.4)
        look.point("HallOn", (2.2, 1.5, 2.5), 60, (1.0, 0.85, 0.65), 0.2)
    if state == "old":
        look.area("OldSun", (old["X"] + 4.3, -3.0, 2.2), (old["X"] + 3.0, 1.0, 0.6), 260, 1.6, (1.0, 0.88, 0.7))
        look.point("OldFill", (old["X"] + 3.0, 0.0, 2.4), 70, (1.0, 0.86, 0.66), 0.5)
    if state == "old_dusty":
        look.area("OldMoon", (old["X"] + 4.3, -3.0, 2.2), (old["X"] + 3.0, 1.0, 0.6), 250, 1.6, (0.5, 0.62, 1.0))
        look.point("OldDustFill", (old["X"] + 3.0, 0.0, 2.5), 40, (0.55, 0.65, 1.0), 0.6)
    if state == "class":
        look.sun(elev_deg=30, azim_deg=0, energy=4.5, color=(1.0, 0.94, 0.84))
        look.world("qwantani_mid_morning_puresky", strength=1.0, rot_deg=0)
        look.point("ClassFill", (cls["X"] + 4, 0, 2.8), 300, (1.0, 0.96, 0.9), 1.0)
    if state == "tent":
        look.point("TentGlow", (tnt["X"], 0, 1.3), 14, (1.0, 0.8, 0.6), 0.3)
        look.area("TentMoon", (tnt["X"] - 3, -3, 4), (tnt["X"], 0, 0), 60, 3, (0.45, 0.55, 1.0))


lights(S_.get("light", "bath"))

# ------------------------------------------------------------------ 배우
actors = []          # (ch, tl, [extra])


def add(name, outfit, pos, face, emo=(("평온", 0.8),), scale=1.0, extra=None):
    yaw = face if isinstance(face, (int, float)) else yaw_to(face)
    z = pos[2] if len(pos) > 2 else 0.0
    ch, tl = cast.make(name, outfit, (pos[0], pos[1], z), yaw, scale=scale, emo=emo)
    actors.append((ch, tl, [extra] if callable(extra) else list(extra or [])))
    return ch, tl


def arm(ch, side, ax, az=0.0):
    ch.arms[side].rotation_euler = (math.radians(ax), -side * math.radians(az), 0)


def move(ch, pts, ease=smooth):
    """pts: [(t, x, y, z?)] 절대 시각. 걸음 흔들림 포함"""
    def f(c, t):
        if t <= pts[0][0]:
            p = pts[0]
        elif t >= pts[-1][0]:
            p = pts[-1]
        else:
            for i in range(len(pts) - 1):
                if pts[i][0] <= t <= pts[i + 1][0]:
                    u = ease((t - pts[i][0]) / (pts[i + 1][0] - pts[i][0]))
                    p = tuple(mixf(pts[i][j], pts[i + 1][j], u) for j in range(len(pts[i])))
                    break
        c.root.location.x, c.root.location.y = p[1], p[2]
        if len(p) > 3:
            c.root.location.z = p[3]
    return f


def walk_legs(t0, t1, speed=9.0):
    def f(c, t):
        if t0 <= t <= t1:
            a_ = math.radians(30) * math.sin((t - t0) * speed)
            for s in (-1, 1):
                c.legs[s].rotation_euler = (s * a_, 0, 0)
                c.arms[s].rotation_euler = (-s * a_ * 0.8, 0, 0)
    return f


def turn(t0, t1, y0, y1):
    def f(c, t):
        c.root.rotation_euler.z = mixf(y0, y1, smooth(ramp(t, t0, t1)))
    return f


def sit(c, t):
    """바닥에 앉기 (다리 앞으로)"""
    c.root.location.z = 0.12 - 2 * W.S
    for s in (-1, 1):
        c.legs[s].rotation_euler = (math.radians(-88), 0, s * math.radians(6))


def flash_chin(side=1):
    def f(c, t):
        arm(c, side, -55, -8)          # 가슴 높이 (얼굴을 가리지 않게)
    return f


def handler(scene, *_):
    t = (scene.frame_current - 1 + scene.frame_subframe) / 30.0
    for ch, tl, ex in actors:
        fc, b = tl.eval(t)
        ch.pose(b, t)
        for e in ex:
            e(ch, t)
        fo = getattr(ch, "face_over", None)
        if fo:
            fc = dict(fc)
            fc.update(fo(t))
        ch.set_face(fc, t)
    for fn in tickers:
        fn(t)


tickers = []
ghost = []


def ghost_tick(alpha_fn=lambda t: 1.0, glow=0.35):
    def f(t):
        W.set_ghost(ghost, alpha_fn(t), glow(t) if callable(glow) else glow)
    tickers.append(f)


def candle_tick(c, height_fn, lit_fn=lambda t: True, energy=22.0):
    tickers.append(lambda t: SET.candle_state(c, t, height_fn(t), lit_fn(t), 1.0, energy))


def glass_tick(m, fog_fn=lambda t: 0.0, open_fn=lambda t: 0.0):
    tickers.append(lambda t: SET.glass_set(m, fog_fn(t), open_fn(t)))


def letters_tick(t_start, step=0.18, t_end=1e9):
    def f(t):
        for i, o in enumerate(letters):
            o.hide_render = t < t_start + i * step or t > t_end
    tickers.append(f)


def door_tick(piv, keys):
    """keys: [(t, yaw_deg)]"""
    def f(t):
        if t <= keys[0][0]:
            y = keys[0][1]
        elif t >= keys[-1][0]:
            y = keys[-1][1]
        else:
            for i in range(len(keys) - 1):
                if keys[i][0] <= t <= keys[i + 1][0]:
                    y = mixf(keys[i][1], keys[i + 1][1], ease_in(ramp(t, keys[i][0], keys[i + 1][0]), 1.6))
                    break
        piv.rotation_euler.z = math.radians(y)
    tickers.append(f)


# ------------------------------------------------------------------ 카메라
cam = look.camera((0, 0, 1.5), (1, 0, 1.5), lens=24)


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
    act = cam.animation_data.action
    for fc in (act.fcurves if hasattr(act, "fcurves") else []):
        for kp in fc.keyframe_points:
            kp.interpolation = "LINEAR"


def path(p0, p1, t0_, t1_, lens=(24, 24), ease=smooth, roll=(0, 0)):
    def fn(u):
        e = ease(u)
        return lerp(p0, p1, e), lerp(t0_, t1_, e), mixf(roll[0], roll[1], e), mixf(lens[0], lens[1], e)
    return fn


def path3(ps, ts, lens=(24, 24), ease=smooth):
    """세 점 이상 경로 (구간 선형, 전체 ease)"""
    n = len(ps) - 1
    def fn(u):
        e = ease(u) * n
        i = min(n - 1, int(e))
        k = e - i
        return lerp(ps[i], ps[i + 1], k), lerp(ts[i], ts[i + 1], k), 0, mixf(lens[0], lens[1], ease(u))
    return fn


def orbit(center, r0, r1, a0, a1, h0, h1, lens=30, tgt_dz=0.0, ease=smooth):
    def fn(u):
        e = ease(u)
        ang = math.radians(mixf(a0, a1, e))
        r = mixf(r0, r1, e)
        p_ = Vector(center) + Vector((math.cos(ang) * r, math.sin(ang) * r, mixf(h0, h1, e)))
        ln = lens if not isinstance(lens, tuple) else mixf(lens[0], lens[1], e)
        return p_, Vector(center) + Vector((0, 0, tgt_dz)), 0, ln
    return fn


def shake(fn, amp=0.012, freq=11.0):
    def f(u):
        p, t_, r, l_ = fn(u)
        tt = u * DUR
        p = p + Vector((amp * math.sin(tt * freq), amp * math.sin(tt * freq * 1.3 + 1), amp * 0.6 * math.sin(tt * freq * 0.7 + 2)))
        return p, t_, r + 1.2 * math.sin(tt * freq * 0.5), l_
    return f


MCY_ = SET.MCY
MCZ = SET.MCZ
HEAD = 1.52           # 머리 가운데 높이 (크기 1)
MHEAD = 0.9 * HEAD    # 메리(0.9배)
BX, GX = SET.BX, SET.GX
HB = (6.3, 1.5)       # 욕실: 하루 자리 (거울 보고 +x)  — v3: 넓은 욕실, 전신 구도
HB2 = (6.5, 1.5)      # 한 발 다가선 뒤
MB = (7.35, 1.5)      # 욕실: 거울에서 나온 메리 자리
MIR = Vector((GX, SET.MCY, SET.MCZ))
YX = yaw_to((1, 0))   # +x 보기
YNX = yaw_to((-1, 0))
cand = bath["candle"]
fn = None
mblur = True
import mary_fx as FX  # noqa: E402


def fdist(fh, lens):
    """세로 화면 높이 fh(m)가 다 들어오는 거리 (센서 36mm 가 세로 기준)"""
    return fh * lens / 36.0


def at(tgt, az, el, fh, lens):
    a_, e_ = math.radians(az), math.radians(el)
    d = Vector((math.cos(e_) * math.cos(a_), math.cos(e_) * math.sin(a_), math.sin(e_)))
    return Vector(tgt) + d * fdist(fh, lens)


def dolly(tgt0, tgt1, az0, az1, el0, el1, fh0, fh1, lens0, lens1, ease=smooth):
    """구면 이동: 목표·방위각·높이각·화면높이·렌즈를 함께 보간"""
    def fn(u):
        e = ease(u)
        tg = lerp(tgt0, tgt1, e)
        ln = mixf(lens0, lens1, e)
        return at(tg, mixf(az0, az1, e), mixf(el0, el1, e), mixf(fh0, fh1, e), ln), tg, 0, ln
    return fn


def H3(p, k=1.0):
    return Vector((p[0], p[1], HEAD * k))


def B(p, z=0.95):
    """전신 가운데 (바닥~머리 위가 다 들어오게 목표를 몸 가운데로)"""
    return Vector((p[0], p[1], z))


MID = Vector(((HB2[0] + MB[0]) / 2, 1.5, 0.95))     # 둘 사이 (투샷 전신)


def wide(az0, az1, el0, el1, fh0, fh1, lens0=24, lens1=None, tg0=None, tg1=None, ease=smooth):
    t0_ = tg0 if tg0 is not None else MID
    return dolly(t0_, tg1 if tg1 is not None else t0_, az0, az1, el0, el1, fh0, fh1, lens0, lens1 or lens0, ease)


# ================================================================== 공통 상태 (초·거울)
def cand_h(t):
    return 1.0 if t < 29.0 else max(0.3, 1.0 - 0.7 * ramp(t, 29.0, 106.0))


T_BLOW = 128.6


def cand_lit(t):
    return not (T_BLOW <= t < 134.0) and t >= 15.0


T_FOG = L(18) + 0.4
T_HELP = L(21) + 0.6


def glass_fog(t):
    return ramp(t, T_FOG, L(20) + 0.8) * 0.75


def glass_open(t):
    if t < L(23) - 0.2:
        return 0.0
    if t < 129.2:
        return min(0.85, 0.85 * ramp(t, L(23) - 0.2, L(23) + 1.2))
    return 0.0


BATH_SHOTS = S_.get("set") == "bath"
if BATH_SHOTS:
    candle_tick(cand, cand_h, cand_lit)
    glass_tick(bath["glass_m"], glass_fog, glass_open)
    if shot in ("s15", "s16", "s17"):
        letters_tick(T_HELP, t_end=L(23) + 0.5)
    else:
        for o in letters:
            o.hide_render = True
    mw["fog_m"].node_tree.nodes["Vol"].inputs["Density"].default_value = 0.55
else:
    SET.candle_state(cand, 0, 1.0, lit=False)
    for o in letters:
        o.hide_render = True


def hold_candle(dx=0.42):
    """하루가 초를 두 손으로 들고 있음: 초를 하루 앞 손 높이로 옮김"""
    w = cand["wax"]
    old_base = cand["base"].copy()
    new = Vector((HB2[0] + dx, HB2[1], 0.98))
    w.location = new
    dish = bpy.data.objects["Candle_dish"]
    dish.location = new - old_base


def hold_pose(c_, t):
    arm(c_, 1, -70, -14)
    arm(c_, -1, -70, -14)


def mary_ghost(pos=MB, emo=(("슬픔", 0.8),), extra=None, alpha=lambda t: 1.0, glow=0.32):
    m, tm = add("Mary", "메리유령", pos, YNX, scale=0.9, emo=emo, extra=extra)
    ghost.extend(W.ghost_mats())
    ghost_tick(alpha, glow)
    tickers.append(lambda t: W.ghost_eyes("메리유령", red_eyes(t)))
    eg = look.point("MaryEyeGlow", (0, 0, 0), 0.0, (1.0, 0.05, 0.03), 0.02)      # 눈 앞 붉은 빛 (얼굴 둘레가 붉게)
    eg.parent = m.head
    eg.location = (0, -0.42, 0.05)
    tickers.append(lambda t: setattr(eg.data, "energy", 1.2 * red_eyes(t)))
    return m, tm


def red_eyes(t):
    """빨간 눈: 처음부터 계속, 마지막에 손을 잡고 진짜 아이가 되며 사라짐"""
    return 1.0 - ramp(t, L(68), L(68) + 1.0)


# ------------------------------------------------------------------ 마법 분위기 (거울 속 빛 + 빛 알갱이 + 공중 유리 조각)
MOOD_RGB = {"red": (1.0, 0.12, 0.08), "blue": (0.45, 0.65, 1.0), "gold": (1.0, 0.72, 0.3)}


def mw_mood(kind, energy=160.0):
    rgb = MOOD_RGB[kind]
    mw["light"].data.color = rgb
    mw["light"].data.energy = energy
    mw["fog_m"].node_tree.nodes["Vol"].inputs["Color"].default_value = tuple(0.5 + 0.5 * c for c in rgb) + (1,)


def motes(kind, center=(7.0, 1.5, 0.0), radius=1.5, height=2.4, n=90, speed=0.8, rise=1.0, level=lambda t: 1.0, strength=None, seed=2, suck=None):
    mt = FX.Motes(f"Motes_{kind}_{seed}", n=n, rgb=MOOD_RGB[kind], strength=strength or {"red": 9, "blue": 6, "gold": 9}[kind], seed=seed)
    tickers.append(mt.swirl(center, radius, height, speed, rise, level, suck=suck))
    return mt


def halo_shards(center=None, radius=1.3, t_in=-1.0, t_out=1e9, n=30, seed=11):
    sh = FX.Shards(f"Halo{seed}", n=n, size=(0.03, 0.08), seed=seed)
    tickers.append(sh.orbit(center or Vector((MID.x, 1.5, 2.15)), radius, 0.55, t_in, t_out))
    return sh


def flash_light(name, loc, rgb, t0, peak=1800.0, decay=4.0, flick=True):
    lo = look.point(name, loc, 0, rgb, 0.5)
    def f(t):
        if t < t0:
            lo.data.energy = 0.0
            return
        k = math.exp(-(t - t0) * decay)
        fl = (0.75 + 0.25 * math.sin(t * 47)) if flick else 1.0
        lo.data.energy = peak * k * fl
    tickers.append(f)
    return lo


def shaky(fn, amp_fn, freq=13.0):
    def f(u):
        p, t_, r, l_ = fn(u)
        tt = T0 + u * DUR
        a = amp_fn(tt)
        p = p + Vector((a * math.sin(tt * freq), a * math.sin(tt * freq * 1.3 + 1), a * 0.6 * math.sin(tt * freq * 0.7 + 2)))
        return p, t_, r + 60 * a * math.sin(tt * freq * 0.5), l_
    return f


# ================================================================== A. 훅 (s01~s05)
if shot == "s01":
    # 0초부터: 거울이 터지며 메리가 카메라 쪽으로 튀어나옴 (유리 파편·빨간 섬광·빨간 빛 알갱이)
    t_b = 0.5
    tickers.append(lambda t: SET.candle_state(cand, t, 1.0, t < t_b, 2.2, 22.0))
    glass_tick(bath["glass_m"], lambda t: 0.0, lambda t: 0.4 + 0.5 * ramp(t, 0.0, t_b))
    tickers.append(lambda t: setattr(bath["glass"], "hide_render", t >= t_b))
    mw_mood("red", 120.0)
    def lunge_arms(c_, t):
        k = ease_out(ramp(t, 0.1, t_b + 0.1), 2.0)
        arm(c_, 1, -100 * k, -12)
        arm(c_, -1, -100 * k, -12)
    mary_ghost((BX + 1.0, MCY_, 0.2), emo=(("분노", 0.95),),
               extra=[move(None, [(0.0, BX + 1.1, MCY_, 0.2), (t_b - 0.05, BX + 0.25, MCY_, 0.35), (t_b + 0.5, 7.05, MCY_, 0.5), (2.7, 6.85, MCY_, 0.42)],
                           ease=lambda u: ease_out(u, 2.0)), lunge_arms],
               glow=lambda t: 0.7 + 0.9 * ramp(t, t_b, t_b + 0.15) * (1 - 0.5 * ramp(t, t_b + 0.3, 1.5)))
    sh = FX.Shards("Burst", n=80, size=(0.03, 0.11), seed=7)
    tickers.append(sh.explode(t_b, (GX - 0.03, MCY_, MCZ), (-1, 0, 0.08), speed=5.0, spread=0.85, gravity=4.0))
    flash_light("RedFlash", (7.7, 1.5, 1.9), (1.0, 0.15, 0.1), t_b, peak=1300, decay=3.5)
    motes("red", center=(7.1, 1.5, 0.0), radius=1.4, height=2.5, n=110, speed=1.6, rise=2.0, level=lambda t: ramp(t, t_b, t_b + 0.35))
    def fn(u):
        t = u * DUR
        if t < t_b:
            k = smooth(t / t_b)
            return lerp((5.35, 1.3, 1.3), (5.8, 1.38, 1.35), k), MIR + Vector((0, 0, -0.35)), 0, 22
        k = ease_out(ramp(t, t_b, DUR), 2.2)
        p = lerp((5.8, 1.38, 1.35), (4.75, 1.05, 1.15), k)
        a = 0.05 * math.exp(-(t - t_b) * 2.5)
        p = p + Vector((a * math.sin(t * 41), a * math.sin(t * 37 + 1), a * 0.6 * math.sin(t * 29)))
        return p, lerp(MIR + Vector((-0.3, 0, -0.4)), Vector((7.0, 1.5, 1.15)), k), 2.5 * a * math.sin(t * 23), mixf(22, 18, k)
elif shot == "s02":
    # 텐트 안 아이 넷 (앉은 전신 다 보이게) + 바깥 반딧불
    X = tnt["X"]
    kids = [("잭", (X - 0.62, 0.05)), ("레오", (X - 0.21, 0.35)), ("친구C", (X + 0.21, 0.35)), ("친구D", (X + 0.62, 0.05))]
    for i, (o, p) in enumerate(kids):
        c, tl = add(f"K{i}", o, p, (0.25 * (X - p[0]), -1), emo=(("공포", 0.5),), extra=[sit, flash_chin(1)])
        gl = look.point(f"KChin{i}", (0, 0, 0), 2.5, (1.0, 0.92, 0.75), 0.03)
        gl.parent = c.head
        gl.location = (0, -0.3, -0.02)
        fl, sp = SET.flashlight(f"KFlash{i}", c.arms[1], (0, -0.12, -0.62), aim_up=True, energy=22.0)
        fl.rotation_euler = (math.radians(55), 0, 0)
        tl.say(T0 + 0.2 + 0.2 * i, T0 + 1.6, "whisper rule")
    ff = FX.Motes("Fireflies", n=60, rgb=(0.8, 1.0, 0.35), strength=8, seed=9)
    tickers.append(ff.swirl((X, -1.6, 0.15), 2.2, 1.6, 0.25, 0.4))
    fn = path((X + 0.35, -3.05, 1.2), (X + 0.1, -2.7, 1.1), (X, 0.25, 0.55), (X, 0.25, 0.55), lens=(24, 25))
elif shot in ("s03", "s04"):
    # 거울 앞 아이 (전신). 세 번 부르자 거울 속 빨간 빛 속에서 메리가 다가옴 -> s04 손이 튀어나와 아이를 끌고 들어감
    mw_mood("red", 200.0)
    kext = []
    t_g = L(5) + 0.25
    if shot == "s04":
        kext = [move(None, [(t_g, HB[0], HB[1], 0.0), (t_g + 0.55, BX - 0.45, MCY_, 0.55), (t_g + 0.85, BX + 0.6, MCY_, 0.45)], ease=lambda u: ease_in(u, 1.6)),
                lambda c_, t: (arm(c_, 1, -150 * ramp(t, t_g, t_g + 0.3), 0), arm(c_, -1, -150 * ramp(t, t_g, t_g + 0.3), 0))]
    c, tl = add("Kid", "친구C", HB, YX, emo=((0.0, "공포", 0.6), (t_g, "놀람", 1.0)), extra=kext)
    tl.say(T0 + 0.3, T0 + 2.6, "bloody mary bloody mary bloody mary")
    mext = [move(None, [(L(3) + 1.5, BX + 1.6, MCY_, 0.1), (L(5), BX + 0.55, MCY_, 0.35)])]
    if shot == "s04":
        def reach(c_, t):
            k = ease_out(ramp(t, L(5) - 0.1, t_g), 2.5)
            b_ = ramp(t, t_g + 0.1, t_g + 0.7)
            arm(c_, 1, -90 * k, 0)
            arm(c_, -1, -84 * k, 0)
            c_.root.location.x = mixf(mixf(BX + 0.55, BX - 0.35, k), BX + 1.0, b_)
        mext.append(reach)
    mary_ghost((BX + 1.6, MCY_, 0.1), emo=(("분노", 0.7),) if shot == "s04" else (("슬픔", 0.9),), extra=mext, glow=0.55)
    tickers.append(lambda t: SET.candle_state(cand, t, 1.0, True, 1.6, 22.0))
    glass_tick(bath["glass_m"], lambda t: 0.0, lambda t: 0.25 + 0.6 * ramp(t, L(3) + 1.0, L(4) + 1.5))
    motes("red", center=(BX + 1.2, MCY_, 0.0), radius=1.0, height=2.4, n=70, speed=1.0, rise=1.5)
    if shot == "s04":
        flash_light("GrabFlash", (7.6, 1.5, 1.9), (1.0, 0.15, 0.1), t_g, peak=1200, decay=3.0)
        fn = shaky(wide(100, 88, 6, 8, 4.2, 4.5, 24, tg0=Vector((7.5, 1.5, 1.05))), lambda t: 0.03 * ramp(t, t_g, t_g + 0.1) * math.exp(-max(0, t - t_g) * 2))
    else:
        fn = wide(242, 230, 12, 10, 4.6, 4.2, 24, tg0=Vector((6.95, 1.5, 1.1)), tg1=Vector((7.1, 1.5, 1.15)))
elif shot == "s05":
    # 하루 소개: 파티 거실, 색종이가 날리고 하루 전신으로 다가감 (미소 -> 굳은 얼굴 + 땀)
    lights("party")
    hp = (-2.8, 0.4)
    add("Haru", "하루", hp, (1, -0.35), emo=((0.0, "기쁨", 0.75), (L(7) + 0.4, "당황", 0.8)))
    for i, (o, p) in enumerate((("잭", (-4.4, 1.5)), ("레오", (-4.9, -0.7)), ("친구C", (-3.8, -1.7)), ("친구D", (-5.4, 0.7)))):
        add(f"F{i}", o, p, (hp[0] - p[0], hp[1] - p[1]), emo=(("기쁨", 0.6),),
            extra=[lambda c_, t, i=i: setattr(c_.root.location, "z", 0.18 * abs(math.sin(t * 5.5 + i)))])
    cf = FX.Confetti("PartyConf", n=140, seed=5)
    tickers.append(cf.fall((-3.4, 0.0, 0.0), (4.5, 4.5), 2.6))
    fn = dolly(B(hp, 1.0), B(hp, 0.95), -19, -24, 10, 5, 4.4, 3.0, 24, 26, ease=lambda u: ease_out(u, 2.0))

# ================================================================== B. 파자마 파티 (s06~s11)
elif shot in ("s06", "s07", "s08", "s09"):
    lights("party" if shot == "s06" else "dark")
    hp = (-2.6, 1.0)
    jp = (-0.72, 0.55) if shot == "s07" else (-1.25, 0.85)
    emo_h = {"s06": (("기쁨", 0.7),), "s07": (("평온", 0.7),), "s08": (("당황", 0.8),), "s09": (("공포", 0.9),)}[shot]
    hc, htl = add("Haru", "하루", hp, (jp[0] - hp[0], jp[1] - hp[1]), emo=emo_h)
    extra_j = []
    jake_emo = (("기쁨", 0.8),)
    if shot == "s07":
        lv = look.point("LivLight", (-3.5, 0, 2.45), 420, (1.0, 0.85, 0.65), 0.4)
        t_off = L(9) + 1.3
        tickers.append(lambda t: setattr(lv.data, "energy", 420.0 if t < t_off else 0.0))
        tickers.append(lambda t: setattr(liv["switch"].rotation_euler, "y", math.radians(20 if t < t_off else -20)))
        jake_emo = ((0.0, "평온", 0.6), (L(9) + 1.4, "흥분", 0.6))
        extra_j = [turn(L(9) + 1.6, L(9) + 2.3, YX, yaw_to((hp[0] - jp[0], hp[1] - jp[1]))),
                   lambda c_, t: arm(c_, 1, -100 if L(9) + 0.8 < t < L(9) + 1.5 else 0, 0),
                   lambda c_, t: arm(c_, -1, -128 if t >= L(9) + 1.5 else 0, 0)]
    if shot == "s08":
        extra_j = [lambda c_, t: arm(c_, 1, -92, 6), lambda c_, t: arm(c_, -1, -128, -8)]
    jc, jtl = add("Jake", "잭", jp, (1, 0) if shot == "s07" else (hp[0] - jp[0], hp[1] - jp[1]), emo=jake_emo, extra=extra_j)
    if shot in ("s07", "s08", "s09"):
        fl, sp = SET.flashlight("JFlash", jc.arms[-1], (0, -0.12, -0.62), aim_up=True, energy=30.0)
        fl.rotation_euler = (math.radians(-35), 0, 0)
    if shot == "s08":
        jtl.say(L(10), L(11) - 0.1, "okay haru your turn the mirror game")
    if shot == "s09":
        htl.say(L(11), L(12) - 0.1, "no way i said that's not funny")
        actors[0][2].append(lambda c_, t: (arm(c_, 1, -70, 40 + 25 * math.sin(t * 14)), arm(c_, -1, -70, 40 + 25 * math.sin(t * 14 + 1))))
        actors[0][2].append(move(None, [(T0, hp[0], hp[1]), (f1 / 30.0, hp[0] - 0.35, hp[1] + 0.12)]))
    for i, (o, p) in enumerate((("레오", (-3.9, -0.3)), ("친구C", (-3.5, 2.0)), ("친구D", (-4.4, 0.9)))):     # 하루 서쪽 (남쪽 카메라를 안 가림)
        bounce = [lambda c_, t, i=i: setattr(c_.root.location, "z", 0.15 * abs(math.sin(t * 5.0 + i)))] if shot == "s06" else []
        add(f"F{i}", o, p, (hp[0] - p[0], hp[1] - p[1]), emo=(("기쁨", 0.6),) if shot == "s06" else (("흥분", 0.5),), extra=bounce)
    if shot == "s06":
        cf = FX.Confetti("PartyConf", n=160, seed=6)
        tickers.append(cf.fall((-3.4, 0.0, 0.0), (5.0, 5.0), 2.6))
        fn = path((-0.4, -2.75, 2.5), (-0.9, -2.3, 2.3), (-3.4, 2.9, 1.5), (-3.5, 2.5, 1.2), lens=(14, 14.5), ease=lambda u: ease_out(u, 1.6))
    elif shot == "s07":
        sw = Vector((-0.08, 0.55, 1.2))
        fn = path((-2.2, -2.5, 1.5), (-2.0, -2.2, 1.45), lerp(sw, B(jp, 1.0), 0.4), B(jp, 1.0), lens=(28, 30))      # 남쪽 멀리서 잭 전신 + 스위치
        jg = look.point("JChin", (0, 0, 0), 0.0, (1.0, 0.92, 0.75), 0.03)
        jg.parent = jc.head
        jg.location = (0, -0.3, -0.02)
        tickers.append(lambda t: setattr(jg.data, "energy", 3.0 if t >= L(9) + 1.5 else 0.0))
    elif shot == "s08":
        mid = B(((hp[0] + jp[0]) / 2, (hp[1] + jp[1]) / 2))
        fn = wide(-100, -85, 6, 4, 4.4, 4.1, 24, tg0=mid)                                        # 남쪽 옆에서 둘 다 전신 (잭이 하루를 가리킴)
    else:
        fn = dolly(B(hp), B((hp[0] - 0.3, hp[1] + 0.1)), -60, -50, 6, 8, 3.8, 4.2, 24, 24)
    if shot == "s07":
        pass
elif shot in ("s10", "s11"):
    lights("dark")
    piv = house["bathdoor"]
    if shot == "s10":
        tp = L(13) - 0.25
        add("Haru", "하루", (1.4, 1.5), YX, emo=(("공포", 0.9),),
            extra=[move(None, [(T0, 1.4, 1.5), (tp, 5.1, 1.5)], ease=lambda u: u), walk_legs(T0, tp, 11)])
        for i, (o, dy) in enumerate((("잭", 0.2), ("레오", -0.25))):
            add(f"P{i}", o, (0.55, 1.5 + dy), YX, emo=(("흥분", 0.6),),
                extra=[move(None, [(T0, 0.55, 1.5 + dy), (tp, 3.8, 1.5 + dy)], ease=lambda u: u), walk_legs(T0, tp, 11),
                       lambda c_, t: (arm(c_, 1, -88, 0), arm(c_, -1, -88, 0))])
        door_tick(piv, [(T0, 0.0), (L(13) - 0.1, 0.0), (L(13) + 0.25, 90.0)])
        fn = path((0.3, 1.0, 2.05), (2.2, 1.5, 2.25), (3.0, 1.5, 1.3), (4.4, 1.5, 1.5), lens=(20, 24))
    else:
        door_tick(piv, [(T0, 90.0)])
        jc, jtl = add("Jake", "잭", (3.35, 1.8), (1, -0.75), emo=(("흥분", 0.8),), extra=[lambda c_, t: arm(c_, 1, -95, -15)])
        jtl.say(L(14), L(15) - 0.1, "say it three times or you're not coming out")
        add("F1", "레오", (2.6, 1.95), (1, -0.3), emo=(("기쁨", 0.7),))
        add("F2", "친구D", (2.3, 1.1), (1, 0.3), emo=(("기쁨", 0.7),))
        look.point("UnderDoor", (4.6, 1.5, 0.05), 3, (1.0, 0.65, 0.35), 0.1)
        tg0, tg1 = Vector((4.38, 1.5, 0.12)), Vector((3.2, 1.6, 1.0))
        fn = path((4.28, 0.92, 0.2), (4.28, 0.92, 1.4), tg0, tg1, lens=(12, 12))     # 문 앞 남쪽 구석: 잭과 친구들 전신

# ================================================================== C. 주문 (s12~s18)
elif BATH_SHOTS and shot in ("s12", "s13", "s14", "s15", "s16"):
    emo = {"s12": (("공포", 0.6),), "s13": (("공포", 0.8),), "s14": (("공포", 0.9),), "s15": (("공포", 1.0),), "s16": (("놀람", 1.0),)}[shot]
    c, tl = add("Haru", "하루", HB, YX, emo=emo)
    for n_ in (16, 18, 20):
        if T0 - 0.5 <= L(n_) < f1 / 30.0:
            tl.say(L(n_), L(n_) + 1.0, "bloody mary")
    mw_mood("red", 40.0 + 120.0 * ramp(T0, L(18), L(22)))
    if shot in ("s13", "s14", "s15", "s16"):
        # 주문을 걸 때마다 바닥에서 피어오르는 붉은 먼지 (점점 짙어짐)
        motes("red", center=(7.2, 1.5, 0.0), radius=1.6, height=2.2, n=60, speed=0.5, rise=1.0,
              level=lambda t: 0.35 + 0.65 * ramp(t, L(16), L(22)), strength=6, seed=3)
    if shot == "s12":
        # 큰 욕실 전체: 남서 천장 구석에서 크레인으로 내려오며 거울 앞 하루(전신)
        fn = path((4.75, -1.7, 2.45), (5.05, -1.2, 1.75), Vector((7.3, 1.5, 1.2)), Vector((7.1, 1.5, 1.0)), lens=(18, 20), ease=lambda u: ease_out(u, 1.5))
    elif shot == "s13":
        tickers.append(lambda t: SET.candle_state(cand, t, cand_h(t), cand_lit(t), 1.0 + 3.0 * ramp(t, L(17), L(17) + 0.3), 22.0))
        fn = wide(105, 80, 10, 6, 4.2, 3.9, 24, tg0=Vector((6.6, 1.5, 1.0)))                       # 북쪽 옆: 하루 전신 + 거울 + 촛불
    elif shot == "s14":
        fn = wide(247, 232, 12, 10, 4.6, 4.2, 24, tg0=Vector((6.95, 1.5, 1.15)))                      # 하루 뒤 비스듬히: 김 서리는 거울
    elif shot == "s15":
        fn = wide(-122, -132, 8, 8, 4.4, 4.2, 26, tg0=Vector((7.05, 1.5, 1.2)))                    # 남서쪽: 하루 전신 + HELP 글자
    else:
        flash_light("HelpFlash", (7.2, 1.5, 2.3), (1.0, 0.15, 0.1), L(22), peak=250, decay=3.0)
        tg = MIR + Vector((-0.3, 0, -0.35))
        fn = dolly(tg, tg, 182, 178, 16, 14, 3.0, 2.7, 28, 28)                                   # 하루 머리 위로: 글자 전부
elif shot == "s17":
    # 붉은 빛 소용돌이 속에서 메리가 거울 밖으로 걸어 나옴 (둘 다 전신)
    add("Haru", "하루", HB, YX, emo=(("공포", 1.0),))
    t_out = L(23) + 1.6
    mw_mood("red", 260.0)
    mary_ghost((BX + 1.3, MCY_, 0.1), emo=((0.0, "슬픔", 0.6), (L(24), "슬픔", 0.9)),
               extra=[move(None, [(T0, BX + 1.3, MCY_, 0.1), (L(23) + 0.4, BX + 0.45, MCY_, 0.35), (t_out - 0.4, BX - 0.35, MCY_, 0.92),
                                  (t_out + 0.6, MB[0], MB[1], 0.0)])], glow=0.45)
    motes("red", center=(7.6, 1.5, 0.0), radius=1.5, height=2.5, n=120, speed=1.3, rise=2.0, level=lambda t: 0.4 + 0.6 * ramp(t, L(23), t_out))
    flash_light("OutFlash", (7.6, 1.5, 2.0), (1.0, 0.15, 0.1), t_out - 0.3, peak=900, decay=2.0)
    halo_shards(t_in=t_out - 0.3, n=26, seed=12)
    fn = wide(118, 72, 12, 6, 4.6, 4.2, 24, tg0=Vector((7.1, 1.5, 1.05)), tg1=Vector((7.0, 1.5, 0.95)))
elif shot == "s18":
    piv = house["bathdoor"]
    door_tick(piv, [(T0, 90.0)])
    for i, (o, p) in enumerate((("잭", (3.95, 1.5)), ("레오", (3.55, 1.9)), ("친구C", (3.4, 1.05)), ("친구D", (2.9, 1.6)))):
        def bang(c_, t, i=i):
            arm(c_, 1, -95 + 14 * math.sin(t * 18 + i), -10)
            arm(c_, -1, -95 + 14 * math.sin(t * 18 + i + 1.5), -10)
        add(f"F{i}", o, p, YX, emo=(("공포", 1.0),), extra=[bang] if i < 2 else [])
    look.point("UnderDoor", (4.6, 1.5, 0.05), 6, (1.0, 0.2, 0.15), 0.1)                 # 문틈으로 붉은 빛
    fn = shake(path((1.4, 0.98, 2.35), (2.0, 1.0, 2.3), (4.3, 1.5, 1.0), (4.3, 1.5, 0.95), lens=(18, 20)), amp=0.02, freq=13)

# ================================================================== D. 반전의 시작 (s19~s23)
elif BATH_SHOTS and shot in ("s19", "s20", "s21", "s22", "s23"):
    hem = {"s19": (("공포", 0.7),), "s20": (("공포", 0.5),), "s21": ((0.0, "공포", 0.4), (L(32) - 0.2, "결심", 0.9)),
           "s22": (("결심", 0.5),), "s23": (("슬픔", 0.4),)}[shot]
    mem = {"s19": ((0.0, "슬픔", 0.7), (L(28), "울음", 0.6)), "s20": ((0.0, "슬픔", 0.8), (L(30), "공포", 0.5)),
           "s21": (("슬픔", 0.8),), "s22": ((0.0, "슬픔", 0.7), (L(33) + 0.9, "놀람", 0.7)), "s23": (("울음", 0.55),)}[shot]
    hpos = HB2 if shot in ("s22", "s23") else HB
    hext = []
    if shot == "s21":
        hext = [move(None, [(T0, HB[0], HB[1]), (L(32), HB[0], HB[1]), (L(32) + 0.6, HB2[0], HB2[1])])]
    c, tl = add("Haru", "하루", hpos, YX, emo=hem, extra=hext)
    if shot == "s22":
        tl.say(L(33), L(34) - 0.1, "are you okay")
    mext = []
    if shot == "s20":
        def reach(c_, t):
            k = smooth(ramp(t, L(29), L(29) + 1.0))
            bk = smooth(ramp(t, L(30) + 0.3, L(30) + 0.6))
            arm(c_, 1, -75 * k * (1 - 0.7 * bk), 0)
        mext.append(reach)
    m, tm = mary_ghost(MB, emo=mem, extra=mext, glow=0.3)
    if shot == "s22":
        tm.say(L(34), L(35) - 0.1, "you're the first one")
    if shot == "s23":
        tm.say(L(35), L(36) - 0.1, "in a hundred years nobody has ever asked me that")
    # 슬픈 푸른 빛: 거울 속 세계 + 떠도는 빛 알갱이 + 머리 위를 천천히 도는 깨진 유리 조각
    mw_mood("blue", 200.0)
    motes("blue", center=(MID.x + 0.2, 1.5, 0.0), radius=1.7, height=2.4, n=90, speed=0.45, rise=0.6, seed=4)
    halo_shards(n=30, seed=13)
    tm_ = MB
    if shot == "s19":
        fn = wide(240, 226, 10, 8, 3.6, 3.2, 28, tg0=B(MB, 0.9), ease=lambda u: ease_out(u, 1.6))       # 하루 어깨 너머: 메리 전신 (눈물)
    elif shot == "s20":
        fn = wide(-95, -80, 5, 5, 4.4, 4.2, 24)                                                     # 남쪽 옆 투샷 전신: 손 내밀다 움찔
    elif shot == "s21":
        fn = wide(232, 128, 40, 36, 4.4, 4.2, 20, tg0=Vector((MID.x, 1.5, 0.8)))                     # 위에서 크게 반 바퀴 (유리 조각·빛 알갱이 사이로)
    elif shot == "s22":
        fn = wide(88, 100, -2, 1, 4.4, 4.2, 22, tg0=Vector((MID.x, 1.5, 1.0)))                       # 북쪽 낮은 앵글 투샷
    else:
        fn = wide(100, 112, 8, 7, 3.6, 3.1, 30, tg0=B(MB, 0.9), ease=lambda u: ease_out(u, 1.5))      # 하루 뒤에서 메리 전신 -> 천천히 다가감

# ================================================================== E. 회상 (s24~s30, 세피아)
elif shot == "s24":
    add("Haru", "하루", HB2, YX, emo=(("슬픔", 0.4),))
    mary_ghost(MB, emo=(("슬픔", 0.7),), glow=0.3)
    candle_tick(cand, cand_h, cand_lit)
    glass_tick(bath["glass_m"], lambda t: 0.75, lambda t: 0.85)
    mw_mood("blue", 260.0)
    motes("blue", center=(MID.x, 1.5, 0.0), radius=1.6, height=2.4, n=110, speed=0.9, rise=1.0, seed=5,
          suck=(T0 + 0.8, f1 / 30.0, (BX + 0.8, MCY_, MCZ)))
    halo_shards(n=24, seed=14)
    # 둘 다 전신 -> 메리 머리 위를 넘어 거울 속으로 빨려 들어감
    fn = path3([(5.0, 0.6, 1.4), (7.2, 1.25, 2.3), (GX - 0.05, 1.5, SET.MCZ)], [MID, MIR, MIR + Vector((0.8, 0, 0))], lens=(22, 28),
               ease=lambda u: ease_in(u, 1.6))
elif shot in ("s25", "s26", "s27", "s28"):
    X = old["X"]
    lights("old")
    for c_ in old["candles"]:
        tickers.append(lambda t, c_=c_: SET.candle_state(c_, t, 1.0, True, 1.0, 1.5))
    mpos = (X + 3.0, 1.65)
    if shot == "s25":
        m, tm = add("Mary", "메리", mpos, (0, -1), scale=0.9, emo=(("기쁨", 0.9),))
        for i, (o, p) in enumerate((("옛친구A", (X + 1.9, 1.5)), ("옛친구B", (X + 4.1, 1.5)), ("옛친구C", (X + 4.3, 0.6)))):
            add(f"O{i}", o, p, (mpos[0] - p[0], 0.9 - p[1]), scale=0.92, emo=(("기쁨", 0.8),))
        bn = Vector((X + 3.0, 2.0, 1.55))
        fn = path(Vector((X + 3.0, -0.6, 1.3)), Vector((X + 3.0, -2.2, 1.55)), Vector((X + 3.0, 1.4, 1.0)), bn, lens=(26, 24), ease=lambda u: ease_out(u, 1.5))
    elif shot == "s26":
        t1_ = f1 / 30.0
        add("Mary", "메리", (X + 3.4, -0.6), YX, scale=0.9, emo=(("당황", 0.6),),
            extra=[move(None, [(T0, X + 3.4, -0.6), (t1_, X + 4.5, -0.3)]), walk_legs(T0, t1_, 7)])
        for i, (o, dy) in enumerate((("옛친구A", -0.2), ("옛친구B", -1.0), ("옛친구C", -0.6))):
            dx = -0.7 if i < 2 else -1.1
            add(f"O{i}", o, (X + 3.4 + dx, dy), YX, scale=0.92, emo=(("흥분", 0.7),),
                extra=[move(None, [(T0, X + 3.4 + dx, dy), (t1_, X + 4.4 + dx, dy + 0.3)]), walk_legs(T0, t1_, 7),
                       lambda c_, t: (arm(c_, 1, -80, 0), arm(c_, -1, -80, 0))])
        fn = path((X + 1.0, -2.3, 1.6), (X + 2.0, -2.25, 1.55), (X + 4.0, -0.5, 0.9), (X + 5.2, -0.2, 1.0), lens=(18, 18))
    elif shot == "s27":
        gm = old["glass_m"]
        t_take = L(41) + 0.2
        m, tm = add("Mary", "메리", (X + 5.1, 0.0), YX, scale=0.9, emo=((0.0, "의심", 0.5), (t_take - 0.3, "공포", 1.0)),
                    extra=[move(None, [(t_take, X + 5.1, 0.0, 0.0), (t_take + 0.7, X + 6.4, 0.0, 0.35)], ease=lambda u: ease_in(u, 2.0))])
        tm.say(L(40), L(41) - 0.1, "mary mary mary")
        tickers.append(lambda t: SET.glass_set(gm, 0.0, 0.9 * ramp(t, t_take - 0.5, t_take)))
        glow = look.point("OldMirrorGlow", (X + 5.75, 0.0, 1.7), 0, (0.8, 0.9, 1.0), 0.3)
        tickers.append(lambda t: setattr(glow.data, "energy", 400 * ramp(t, t_take - 0.6, t_take) * (1 - ramp(t, t_take + 0.8, t_take + 1.3))))
        mt = FX.Motes("TakeMotes", n=90, rgb=(0.85, 0.92, 1.0), strength=8, seed=8)
        tickers.append(mt.swirl((X + 5.1, 0.0, 0.0), 1.1, 2.2, 1.4, 1.5, level=lambda t: ramp(t, L(40) + 0.5, t_take - 0.3),
                                suck=(t_take, t_take + 0.9, (X + 6.6, 0.0, 1.3))))
        om = Vector((X + 5.6, 0, 1.05))
        fn = path((X + 2.9, -1.2, 1.45), (X + 3.4, -0.95, 1.4), om, om + Vector((0.2, 0, 0.1)), lens=(22, 24), ease=lambda u: ease_in(u, 1.6))
    else:
        t1_ = f1 / 30.0
        for i, (o, p) in enumerate((("옛친구A", (X + 4.0, 0.5)), ("옛친구B", (X + 3.6, -0.3)), ("옛친구C", (X + 4.4, -0.6)))):
            add(f"O{i}", o, p, (X + 1.6 - p[0], -2.6 - p[1]), scale=0.92, emo=(("공포", 1.0),),
                extra=[move(None, [(T0, p[0], p[1]), (T0 + 1.6 + 0.15 * i, X + 1.6, -3.2)], ease=lambda u: u), walk_legs(T0, t1_, 13)])
        door_tick(bpy.data.objects["OldDoor_pivot"], [(T0, 0.0), (T0 + 0.3, -95.0)])
        fn = path((X + 4.4, 1.9, 1.8), (X + 2.6, 2.1, 2.2), (X + 4.6, -0.6, 1.0), (X + 5.6, 0.0, 1.3), lens=(18, 17))
elif shot in ("s29", "s30"):
    X = old["X"]
    lights("old_dusty")
    gm = old["glass_m"]
    c1 = SET.candle((X + 5.45, 0.4, 0.02), "FloorCandle", h=0.14)
    if shot == "s29":
        tickers.append(lambda t: SET.candle_state(c1, t, 1.0, t >= T0 + 0.6, 1.0, 20.0))
        add("Sil", "실루엣", (X + 5.1, 0.85), (0.4, -1), emo=(("평온", 0.6),), extra=[lambda c_, t: arm(c_, 1, -60, 0)])
        tickers.append(lambda t: SET.glass_set(gm, 0.3 * (1 - ramp(t, T0 + 1.2, T0 + 3.0)), 0.7 * ramp(t, T0 + 1.2, T0 + 3.5)))
        mg = look.point("OldMWLight", (X + 7.2, 0.0, 1.8), 0, (0.55, 0.7, 1.0), 0.4)
        tickers.append(lambda t: setattr(mg.data, "energy", 50 * ramp(t, T0 + 1.2, T0 + 3.5)))
        om = Vector((X + 5.7, 0.2, 1.0))
        fn = path((X + 3.2, -0.9, 0.7), (X + 3.5, -0.75, 0.95), lerp(Vector((X + 5.45, 0.4, 0.3)), om, 0.4), om, lens=(20, 21))
    else:
        tickers.append(lambda t: SET.candle_state(c1, t, 1.0, True, 1.0, 20.0))
        SET.glass_set(gm, 0.0, 0.95)
        mary_ghost((X + 6.75, 0.0, 0.35), emo=(("슬픔", 0.9),), extra=[lambda c_, t: arm(c_, 1, -80, 0)], glow=1.2)
        t1_ = f1 / 30.0
        for i, (p, tr) in enumerate((((X + 4.6, 0.4), 0.0), ((X + 4.3, -0.5), 0.5), ((X + 4.9, -0.1), 1.3))):
            add(f"Sil{i}", "실루엣", p, YX, scale=0.9 + 0.05 * i, emo=((0.0, "놀람", 0.8), (T0 + 1.0 + tr, "공포", 1.0)),
                extra=[move(None, [(T0 + 1.2 + tr, p[0], p[1]), (T0 + 3.0 + tr, X + 1.6, -3.0)], ease=lambda u: ease_in(u, 1.5)),
                       walk_legs(T0 + 1.2 + tr, t1_, 14)])
        look.point("OldMWLight", (X + 7.4, 0.0, 1.9), 160, (0.55, 0.7, 1.0), 0.4)
        look.point("OldRoomCold", (X + 3.0, 0.0, 2.4), 90, (0.55, 0.66, 1.0), 0.8)
        mt = FX.Motes("OldMotes", n=70, rgb=(0.6, 0.75, 1.0), strength=7, seed=10)
        tickers.append(mt.swirl((X + 6.4, 0.0, 0.0), 1.0, 2.3, 0.6, 1.0))
        om = Vector((X + 5.9, 0, 1.25))
        fn = path((X + 2.6, -2.1, 1.75), (X + 2.9, -1.9, 1.7), om, om, lens=(22, 23))

# ================================================================== F. 반전 (s31~s34)
elif BATH_SHOTS and shot in ("s31", "s32", "s33", "s34"):
    hem = {"s31": (("의심", 0.6),), "s32": (("놀람", 0.7),), "s33": (("슬픔", 0.6),), "s34": (("공포", 0.6),)}[shot]
    mem = {"s31": (("슬픔", 0.6),), "s32": (("슬픔", 0.5),), "s33": (("슬픔", 0.9),), "s34": (("슬픔", 0.8),)}[shot]
    add("Haru", "하루", HB2, YX, emo=hem)
    m, tm = mary_ghost(MB, emo=mem, alpha=lambda t: 1.0 - 0.45 * ramp(t, L(53), L(55)), glow=0.0 if shot in ("s31", "s32") else 0.3)
    if shot == "s33":
        tm.say(L(51), L(53) - 0.1, "nobody ever sang to me the mirror took me before the candles")
    mw_mood("blue", 180.0)
    motes("blue", center=(MID.x + 0.2, 1.5, 0.0), radius=1.7, height=2.4, n=80, speed=0.4, rise=0.5, seed=6,
          level=lambda t: 1.0 - 0.6 * ramp(t, L(53), L(55)))
    if shot != "s32":
        halo_shards(n=26, seed=15)
    if shot == "s31":
        fn = wide(82, 72, 8, 3, 4.4, 3.0, 28, tg0=MID, tg1=B(MB, 0.8))                         # 둘 전신 -> 메리 전신 (드레스 얼룩)
    elif shot == "s32":
        sp = FX.Motes("Sparkle", n=90, rgb=(1.0, 0.85, 0.45), strength=14, seed=12)
        tickers.append(sp.burst(L(50) + 0.25, (MB[0] - 0.15, MB[1], 0.8), speed=1.8, drag=1.4, gravity=0.3))
        fn = wide(127, 122, 5, 4, 2.3, 2.15, 32, tg0=B(MB, 0.82))                               # 메리 전신 (딸기·생크림 보이게) + 반짝
    elif shot == "s33":
        fn = wide(112, 95, 5, 5, 3.2, 3.0, 30, tg0=B(MB, 0.85))
    else:
        fn = wide(-118, -102, 32, 14, 4.6, 4.0, 24, tg0=Vector((7.3, 1.35, 0.9)))                 # 남쪽 위: 짧아진 초 + 흐려지는 메리
        tickers.append(lambda t: SET.candle_state(cand, t, cand_h(t), cand_lit(t), 2.0, 22.0))

# ================================================================== G. 절정 (s35~s41)
elif BATH_SHOTS and shot in ("s35", "s36", "s38", "s39", "s40", "s41"):
    hold = shot in ("s35", "s36", "s38", "s39", "s40")
    hem = {"s35": (("결심", 0.8),), "s36": (("기쁨", 0.75),), "s38": (("기쁨", 0.7),), "s39": (("기쁨", 0.7),),
           "s40": (("놀람", 1.0),), "s41": (("놀람", 0.6),)}[shot]
    mem = {"s35": (("슬픔", 0.7),), "s36": ((0.0, "슬픔", 0.6), (L(59), "놀람", 0.5)), "s38": (("기쁨", 0.85),),
           "s39": ((0.0, "기쁨", 0.6), (L(64), "평온", 0.5)), "s40": (("놀람", 0.8),), "s41": (("기쁨", 0.6),)}[shot]
    c, tl = add("Haru", "하루", HB2, YX, emo=hem, extra=[hold_pose] if hold else [])
    if hold:
        hold_candle()
    if shot == "s36":
        tl.say(L(59), L(60) - 0.1, "happy birthday to you")
    if shot == "s39":
        tl.say(L(63), L(64) - 0.1, "make a wish")
    if shot == "s41":
        for o in (cand["wax"], cand["flame"], bpy.data.objects["Candle_dish"]):
            o.hide_render = True
    if shot in ("s40", "s41"):
        m, tm = mary_ghost(MB, emo=mem, alpha=lambda t: 0.6 + 0.4 * ramp(t, L(67), L(68)),
                           glow=lambda t: 0.3 + 1.5 * ramp(t, L(66), L(67)) * (1 - ramp(t, L(68), L(68) + 1)))
    else:
        m, tm = mary_ghost(MB, emo=mem, alpha=lambda t: 0.55, glow=0.3)
    if shot == "s39":
        t_c, t_b = L(64), L(65)
        def blow_face(t):
            k = ramp(t, t_c, t_c + 0.3)
            b_ = math.sin(math.pi * ramp(t, t_b, t_b + 0.9))
            return dict(lidL=0.95 * k, lidR=0.95 * k, mshape=0.8 * b_, mopen=0.35 * b_, mw=0.06 + 0.04 * (1 - b_))
        m.face_over = blow_face
    # 노래가 시작되면 생일 촛불 수십 개가 떠오르고 금빛 가루 (불면 한꺼번에 꺼짐)
    mw_mood("gold" if shot != "s35" else "blue", 200.0)
    if shot in ("s36", "s38", "s39"):
        fc = FX.FloatCandles("FloatC", n=30, seed=4)
        tickers.append(fc.float(Vector((MID.x, 1.5, 0.0)), radius=1.5, z0=0.7, height=1.6, t_in=L(58) + 0.4, t_spread=3.0, energy=50.0, blow=T_BLOW))
        motes("gold", center=(MID.x, 1.5, 0.0), radius=1.8, height=2.5, n=90, speed=0.5, rise=0.8, seed=7,
              level=lambda t: ramp(t, L(58), L(59)) * (1 - 0.7 * ramp(t, T_BLOW, T_BLOW + 0.5)))
    if shot == "s35":
        motes("blue", center=(MID.x + 0.2, 1.5, 0.0), radius=1.7, height=2.4, n=60, speed=0.4, rise=0.5, seed=6, level=lambda t: 0.4)
    hh, mh = H3(HB2), H3(MB, 0.9)
    if shot == "s35":
        fn = wide(-78, -96, 6, 4, 4.4, 4.2, 24)                                                 # 남쪽 옆: 초를 들어 올리는 하루 전신
    elif shot == "s36":
        fn = wide(-132, -100, -3, 14, 4.4, 4.8, 22, tg0=Vector((MID.x, 1.5, 1.1)))               # 낮은 데서 솟아오르며: 떠오르는 촛불들
    elif shot == "s38":
        fn = wide(102, 80, 6, 6, 3.3, 3.0, 28, tg0=B(MB, 0.9))                                 # 촛불 사이 메리 전신 (처음 웃음)
    elif shot == "s39":
        fn = wide(97, 84, 8, 8, 4.4, 4.2, 24)                                                   # 북쪽 옆 투샷: 소원 -> 후~
        sp = FX.Motes("BlowSpark", n=80, rgb=(1.0, 0.8, 0.4), strength=14, seed=13)
        tickers.append(sp.burst(T_BLOW, (HB2[0] + 0.42, HB2[1], 1.15), speed=2.2, drag=1.2))
    elif shot == "s40":
        crack = SET.mirror_crack((GX - 0.004, SET.MCY, SET.MCZ), 1.0, 1.24)
        t_l = L(67) - 0.05
        tickers.append(lambda t: setattr(crack, "hide_render", not (L(66) + 0.15 <= t < t_l)))
        tickers.append(lambda t: setattr(bath["glass"], "hide_render", t >= t_l))
        flash_light("MirrorFlash", (GX - 0.3, 1.5, 1.8), (1.0, 0.9, 0.7), t_l, peak=3500, decay=0.8, flick=False)
        sh = FX.Shards("LightBurst", n=80, size=(0.03, 0.1), seed=21)
        tickers.append(sh.explode(t_l, (GX - 0.03, MCY_, MCZ), (-1, 0, 0.15), speed=4.5, spread=0.9, gravity=3.0))
        cf = FX.Confetti("MirrorConf", n=160, seed=8)
        tickers.append(cf.burst(t_l + 0.05, (GX - 0.1, MCY_, MCZ), speed=4.0))
        sp = FX.Motes("LightSpark", n=110, rgb=(1.0, 0.85, 0.5), strength=16, seed=14)
        tickers.append(sp.burst(t_l, (GX - 0.1, MCY_, MCZ), speed=3.5, drag=1.0))
        fn = shaky(wide(234, 226, 12, 10, 4.0, 4.8, 22, tg0=Vector((7.4, 1.5, 1.2)), ease=lambda u: ease_out(u, 2.0)),
                   lambda t: 0.035 * ramp(t, t_l, t_l + 0.05) * math.exp(-max(0, t - t_l) * 1.8) + 0.01 * ramp(t, L(66), L(66) + 0.2) * (t < t_l))
    else:
        actors[0][2].append(lambda c_, t: arm(c_, -1, -35, 0))
        actors[1][2].append(lambda c_, t: arm(c_, 1, -35 * smooth(ramp(t, T0, T0 + 1.0)), 0))
        look.point("WarmFill", (6.9, 0.2, 2.3), 220, (1.0, 0.82, 0.6), 1.0)
        SET.glass_set(bath["glass_m"], 0.0, 0.0)
        bath["glass"].hide_render = True
        cf = FX.Confetti("FallConf", n=160, seed=9)
        tickers.append(cf.fall((MID.x, 1.5, 0.0), (3.0, 3.0), 2.6))
        motes("gold", center=(MID.x, 1.5, 0.0), radius=1.6, height=2.4, n=70, speed=0.35, rise=0.6, seed=8)
        fn = wide(-92, -86, 4, 4, 4.2, 4.0, 26)                                                 # 남쪽 옆: 손을 잡는 둘 전신 + 색종이
elif shot == "s37":
    door_tick(house["bathdoor"], [(T0, 90.0)])
    order = [("잭", (4.0, 1.5), L(60) + 0.6), ("레오", (3.55, 1.95), L(61) + 0.5), ("친구C", (3.2, 1.1), L(61) + 1.0), ("친구D", (2.8, 1.75), L(61) + 1.5)]
    for i, (o, p, ts) in enumerate(order):
        c, tl = add(f"F{i}", o, p, YX, emo=((0.0, "의심", 0.5), (ts, "기쁨", 0.8)))
        tl.say(ts, f1 / 30.0, "happy birthday dear mary happy birthday to you")
    look.point("UnderDoor", (4.6, 1.5, 0.05), 5, (1.0, 0.75, 0.35), 0.1)
    mt = FX.Motes("DoorGold", n=60, rgb=(1.0, 0.75, 0.35), strength=9, seed=15)
    tickers.append(mt.swirl((3.4, 1.5, 0.0), 0.7, 2.2, 0.4, 1.2, level=lambda t: ramp(t, L(60) + 0.5, L(61))))
    fn = path((1.0, 0.95, 2.3), (1.7, 0.98, 2.25), Vector((3.8, 1.5, 0.95)), Vector((3.3, 1.55, 1.0)), lens=(20, 20))

# ================================================================== H. 결말 (s42~s45)
elif shot == "s42":
    lights("bath_on")
    SET.glass_set(bath["glass_m"], 0.0, 0.0)
    piv = house["bathdoor"]
    door_tick(piv, [(T0, 90.0), (T0 + 0.4, 90.0), (T0 + 0.9, -5.0)])
    add("Haru", "하루", HB2, YX, emo=(("안도", 0.8),))
    for i, (o, p) in enumerate((("잭", (4.2, 1.5)), ("레오", (3.8, 1.85)))):
        add(f"F{i}", o, p, YX, emo=(("놀람", 0.8),), extra=[move(None, [(T0 + 0.9, p[0], p[1]), (T0 + 2.2, p[0] + 0.9, p[1] + 0.2)])])
    cf = FX.Confetti("FloorConf", n=120, seed=10)
    tickers.append(cf.fall((7.0, 1.5, 0.0), (2.6, 2.6), 2.6, t_in=T0 - 3.0, t_out=T0 + 1.2))
    fn = path((4.9, 2.6, 1.7), (5.2, 2.5, 1.6), Vector((6.8, 1.5, 1.05)), MIR + Vector((0, 0, -0.3)), lens=(20, 22))
elif shot in ("s43", "s44"):
    lights("class")
    X = cls["X"]
    add("Teacher", "선생님", (X + 2.75, 2.75), (0.3, -1), scale=1.2, emo=(("기쁨", 0.6),))
    m, tm = add("Mary", "메리", (X + 4.0, 2.6), (0, -1), scale=0.9, emo=(("기쁨", 0.65),),
                extra=[lambda c_, t: arm(c_, 1, -10, 150 + 18 * math.sin(t * 8.5))] if shot == "s44" else [])
    if shot == "s44":
        tm.say(L(72), L(74) - 0.1, "hi she said i'm mary thanks for the birthday")
    kids = [("하루", (X + 4.0, -0.3)), ("잭", (X + 2.4, -0.3)), ("레오", (X + 5.6, -0.3)), ("친구C", (X + 4.0, 1.2)), ("친구D", (X + 5.6, 1.2))]
    if shot == "s44":
        kids = [k for k in kids if k[0] not in ("친구C", "친구D")]          # 메리 앞을 가리지 않게
    for i, (o, p) in enumerate(kids):
        nm = "Haru" if o == "하루" else f"C{i}"
        add(nm, o, p, (X + 4.0 - p[0], 2.6 - p[1]), emo=(("기쁨", 0.6),) if o != "하루" else ((0.0, "놀람", 0.6), (L(72), "기쁨", 0.9)))
    if shot == "s43":
        fn = path3([(X + 12.0, 0.0, 1.7), (X + 8.6, 0.0, 1.62), (X + 6.4, -2.8, 2.5), (X + 4.0, -3.2, 2.4)],
                   [(X + 4, 0.5, 1.4), (X + 4, 1.5, 1.4), (X + 4.0, 3.4, 1.6), (X + 4.0, 3.4, 1.6)], lens=(24, 26),
                   ease=lambda u: ease_out(u, 1.4))
    else:
        mb_ = Vector((X + 4.0, 2.6, 1.3))
        fn = dolly(mb_, mb_, -60, -66, 20, 18, 3.9, 3.6, 30, 32, ease=lambda u: ease_out(u, 1.5))      # 메리 전신 + 칠판 글자 전부
elif shot == "s45":
    lights("class")
    X = cls["X"]
    add("Haru", "하루", (X + 0.95, -2.35), YNX, emo=(("기쁨", 0.85),))
    m, tm = add("Mary", "메리", (X + 0.95, -2.85), YNX, scale=0.9, emo=(("기쁨", 0.8),))
    t_w = L(75) + 0.8
    def wink(t):
        k = math.sin(math.pi * ramp(t, t_w, t_w + 0.6))
        return dict(lidR=0.98 * k, lowR=0.9 * k)
    m.face_over = wink
    refl = Vector((X - 0.79, -2.45, 1.4))
    sp = FX.Motes("EndSpark", n=50, rgb=(1.0, 0.8, 0.45), strength=10, seed=16)
    tickers.append(sp.swirl((X + 0.9, -2.6, 0.0), 0.9, 2.2, 0.4, 0.8, level=lambda t: ramp(t, t_w - 0.6, t_w)))
    # 둘 전신 + 거울 -> 끝에 거울 속 둘의 얼굴로 (메리 윙크)
    fn = path3([(X + 3.3, -1.0, 1.25), (X + 2.6, -0.7, 1.4), (X + 1.9, -0.6, 1.5)],
               [Vector((X + 0.9, -2.6, 0.95)), Vector((X + 0.5, -2.6, 1.15)), refl], lens=(24, 32), ease=lambda u: ease_in(u, 1.4))

if fn is None:
    raise SystemExit(f"no camera for {shot}")
key_camera(fn)
if actors or tickers:
    bpy.app.handlers.frame_change_pre.append(handler)


def cover_check(frames_):
    """화면 격자 5x9 로 광선을 쏴서 카메라 0.5m 안 물체가 화면을 얼마나 덮는지 + 주인공 얼굴이 보이는지"""
    res = []
    subj = os.environ.get("SUBJ", "")
    for fr in frames_:
        sc.frame_set(fr)
        dg = bpy.context.evaluated_depsgraph_get()
        cm = cam.matrix_world
        c = cm.translation.copy()
        fov_v = 2 * math.atan(18.0 / cam.data.lens)
        tv = math.tan(fov_v / 2)
        th = tv * 9 / 16
        near = {}
        n = 0
        for i in range(5):
            for j in range(9):
                x = (i / 4 - 0.5) * 2 * th * 0.9
                y = (j / 8 - 0.5) * 2 * tv * 0.9
                d = (cm.to_3x3() @ Vector((x, y, -1))).normalized()
                hit, loc, nor, idx, ob, _ = sc.ray_cast(dg, c, d, distance=0.5)
                n += 1
                if hit and not ob.name.startswith(("MWFog", "BathGlass", "OldGlass", "WinGlass")):
                    near[ob.name] = near.get(ob.name, 0) + 1
        cov = {k: round(v / n, 2) for k, v in near.items()}
        res.append((fr, cov))
    print("COVER", shot, json.dumps(res, ensure_ascii=False))


def probe():
    dirs = [Vector(d) for d in ((1, 0, 0), (-1, 0, 0), (0, 1, 0), (0, -1, 0), (0, 0, 1), (0, 0, -1))]
    skip = ("MWFog", "Fog", "Help_", "Candle_flame", "BathGlass", "OldGlass", "WinGlass")
    bad = []
    for fr in range(f0, f1 + 1, 3):
        sc.frame_set(fr)
        dg = bpy.context.evaluated_depsgraph_get()
        c = cam.matrix_world.translation.copy()
        fwdv = (cam.matrix_world.to_3x3() @ Vector((0, 0, -1))).normalized()
        for d in dirs + [fwdv]:
            lim = 0.35 if d is fwdv else 0.12
            hit, loc, nor, idx, ob, _ = sc.ray_cast(dg, c, d, distance=lim)
            if hit and not ob.name.startswith(skip):
                bad.append((fr, ob.name, "IN" if nor.dot(d) > 0 else ("front" if d is fwdv else "near"), round((loc - c).length, 2)))
                break
    os.makedirs(os.path.join(OUT, "probe"), exist_ok=True)
    json.dump(bad, open(os.path.join(OUT, "probe", f"{shot}.json"), "w", encoding="utf-8"), ensure_ascii=False)
    print("PROBE", shot, len(bad), bad[:5])


for ob_ in bpy.data.objects:
    if ob_.type == "LIGHT":
        try:
            ob_.visible_glossy = False          # 거울에 전구가 흰 공처럼 비치지 않게
        except Exception:
            pass
look.preset("CYCLES", "final", samples=smp, pct=pct, motion_blur=mblur)
sc.render.motion_blur_shutter = 0.2
sc.view_settings.exposure = EXPO[0]
sc.render.use_persistent_data = True
sc.cycles.use_adaptive_sampling = True
sc.frame_start, sc.frame_end = f0, f1
if mode in ("still", "probe"):
    probe()
    cover_check(range(f0, f1 + 1, 4) if os.environ.get("COVER_ALL") else [f0, (f0 + f1) // 2, f1])
    if mode == "probe":
        sys.exit(0)
if mode == "top":
    # 위에서 내려다본 배치 확인 (카메라 경로 = 빨간 점)
    red = W.M("DbgRed", (255, 0, 0), 0.5, emit=(255, 0, 0), emit_str=5)
    for fr in range(f0, f1 + 1, max(1, (f1 - f0) // 8)):
        sc.frame_set(fr)
        bpy.ops.mesh.primitive_uv_sphere_add(radius=0.06, location=cam.matrix_world.translation)
        bpy.context.active_object.data.materials.append(red)
    sc.frame_set((f0 + f1) // 2)
    for o in list(bpy.data.objects):
        if o.name.startswith(("House", "Ceil")) or "ceil" in o.name.lower():
            pass
    tc = bpy.data.cameras.new("Top")
    tc.type = "ORTHO"
    tc.ortho_scale = 6.0
    to = bpy.data.objects.new("Top", tc)
    sc.collection.objects.link(to)
    cx = float(os.environ.get("TOPX", "6.4"))
    cy = float(os.environ.get("TOPY", "1.5"))
    to.location = (cx, cy, 2.6)
    to.rotation_euler = (0, 0, 0)
    sc.camera = to
    look.point("TopLight", (cx, cy, 2.5), 300, (1, 1, 1), 1.0)
    sc.render.resolution_x, sc.render.resolution_y = 1080, 1080
    sc.render.filepath = os.path.join(OUT, "stills", f"top_{shot}.png")
    bpy.ops.render.render(write_still=True)
    sys.exit(0)
os.makedirs(os.path.join(OUT, "frames"), exist_ok=True)
os.makedirs(os.path.join(OUT, "stills"), exist_ok=True)
frames = [int(os.environ.get("STILL_F", (f0 + f1) // 2))] if mode == "still" else range(f0, f1 + 1)
times = []
for fr in frames:
    p = os.path.join(OUT, "stills", f"{shot}.png") if mode == "still" else os.path.join(OUT, "frames", f"f{fr:04d}.png")
    if mode != "still" and os.path.exists(p):
        continue
    sc.frame_set(fr)
    sc.render.filepath = p
    t = time.time()
    bpy.ops.render.render(write_still=True)
    times.append(time.time() - t)
print("DONE", shot, len(times), "avg", round(sum(times) / max(1, len(times)), 1))













