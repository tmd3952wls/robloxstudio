"""정답을 보는 안경 — 본편 (컷 58개). 컷마다 별도 블렌더 프로세스.
blender -b --factory-startup --python glasses_scene.py -- <컷> [still|frames] [pct] [samples]
로블록스 하루 + 학교 세트(glasses_world). 카메라는 SensBlox 리그(cam_sensblox).
좌표: 캐릭터 yaw 0 = -y 를 봄, 90 = +x, 180 = +y. 교실 칠판은 -y 쪽.
"""
import os, sys, json, math, random
D = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, D)
import glasses_world as GW  # noqa: E402
import glasses_fx as FX  # noqa: E402
import bpy  # noqa: E402
from mathutils import Vector, Matrix  # noqa: E402
import look  # noqa: E402
import cast  # noqa: E402
import cam_sensblox as SB  # noqa: E402
import library as LB  # noqa: E402
import mary_world as W  # noqa: E402
import shots as SH  # noqa: E402

OUT = os.path.join(D, "..", "out")
a = sys.argv[sys.argv.index("--") + 1:] if "--" in sys.argv else ["c01"]
shot = a[0]
mode = a[1] if len(a) > 1 else "frames"
pct = int(a[2]) if len(a) > 2 else 100
smp = int(a[3]) if len(a) > 3 else 48
S_ = SH.get(shot)
f0, f1, PLACE = S_["f0"], S_["f1"], S_["place"]
T0, DUR = (f0 - 1) / 30.0, (f1 - f0 + 1) / 30.0
TE = T0 + DUR
L = SH.line_t
LE = SH.line_end
Wt = SH.word_t
R_ = math.radians


def smooth(u): return u * u * (3 - 2 * u)
def clamp01(x): return max(0.0, min(1.0, x))
def ramp(t, a_, b_): return clamp01((t - a_) / max(1e-6, b_ - a_))
def mixf(a_, b_, u): return a_ + (b_ - a_) * u
def V3(x, y, z): return Vector((x, y, z))


look.clear_scene()
sc = bpy.context.scene
tickers = []
actors = []
EXPO = [0.0]
ENV = {}

# 카메라를 먼저 만듦 (글자 소품이 카메라를 바라보게 하려고)
cd = bpy.data.cameras.new("Cam")
cd.sensor_width = 36
cd.clip_start = 0.02
cam = bpy.data.objects.new("Cam", cd)
sc.collection.objects.link(cam)
sc.camera = cam


# ------------------------------------------------------------------ 배우
def add(name, outfit, pos, yaw_deg, emo=(("평온", 0.8),), scale=1.0, extra=None):
    z = pos[2] if len(pos) > 2 else 0.0
    ch, tl = cast.make(name, outfit, (pos[0], pos[1], z), R_(yaw_deg), scale=scale, emo=emo)
    GW.dress(ch, outfit)
    actors.append((ch, tl, [extra] if callable(extra) else list(extra or [])))
    return ch, tl


def HSc(ch):
    return W.S * ch.root.scale[0]


def sit(seat_z, legs=-88):
    def f(c, t):
        c.root.location.z = seat_z - 2 * HSc(c)
        for s in (-1, 1):
            c.legs[s].rotation_euler = (R_(legs), 0, 0)
    return f


def arm(c, side, ax, az=0.0):
    c.arms[side].rotation_euler = (R_(ax), -side * R_(az), 0)


def arm_keys(side, keys):
    """keys: [(t, ax, az)] 보간"""
    def f(c, t):
        ks = keys
        if t <= ks[0][0]:
            ax, az = ks[0][1:]
        elif t >= ks[-1][0]:
            ax, az = ks[-1][1:]
        else:
            for i in range(len(ks) - 1):
                if ks[i][0] <= t <= ks[i + 1][0]:
                    u = smooth((t - ks[i][0]) / (ks[i + 1][0] - ks[i][0]))
                    ax, az = mixf(ks[i][1], ks[i + 1][1], u), mixf(ks[i][2], ks[i + 1][2], u)
                    break
        arm(c, side, ax, az)
    return f


def tremble(amp=2.5, freq=23.0, side=None):
    """떨림: 팔(또는 몸) 작은 흔들림"""
    def f(c, t):
        for s in ((side,) if side else (-1, 1)):
            r = c.arms[s].rotation_euler
            c.arms[s].rotation_euler = (r[0] + R_(amp * math.sin(t * freq + s)), r[1], r[2] + R_(amp * 0.6 * math.cos(t * freq * 1.3)))
    return f


def head_turn(keys):
    """keys: [(t, yaw_deg)] 머리만 돌리기"""
    def f(c, t):
        ks = keys
        if t <= ks[0][0]:
            y = ks[0][1]
        elif t >= ks[-1][0]:
            y = ks[-1][1]
        else:
            for i in range(len(ks) - 1):
                if ks[i][0] <= t <= ks[i + 1][0]:
                    y = mixf(ks[i][1], ks[i + 1][1], smooth((t - ks[i][0]) / (ks[i + 1][0] - ks[i][0])))
                    break
        r = c.neck.rotation_euler
        c.neck.rotation_euler = (r[0], r[1], R_(y))
    return f


def walk(pts, run=False):
    """pts: [(t, x, y, yaw_deg)] — 위치·방향 보간 + 팔다리 흔들기"""
    def f(c, t):
        ks = pts
        mv = 0.0
        if t <= ks[0][0]:
            x, y, yw = ks[0][1], ks[0][2], ks[0][3]
        elif t >= ks[-1][0]:
            x, y, yw = ks[-1][1], ks[-1][2], ks[-1][3]
        else:
            for i in range(len(ks) - 1):
                if ks[i][0] <= t <= ks[i + 1][0]:
                    u = (t - ks[i][0]) / (ks[i + 1][0] - ks[i][0])
                    us = smooth(u)
                    x, y = mixf(ks[i][1], ks[i + 1][1], us), mixf(ks[i][2], ks[i + 1][2], us)
                    yw = mixf(ks[i][3], ks[i + 1][3], us)
                    d = math.hypot(ks[i + 1][1] - ks[i][1], ks[i + 1][2] - ks[i][2])
                    mv = min(1.0, d / max(0.1, ks[i + 1][0] - ks[i][0]) / 1.2) * math.sin(math.pi * u) ** 0.3
                    break
        c.root.location.x, c.root.location.y = x, y
        c.root.rotation_euler.z = R_(yw)
        amp = (55 if run else 32) * mv
        ph = t * (11.0 if run else 7.5)
        for s in (-1, 1):
            c.legs[s].rotation_euler = (R_(amp * math.sin(ph + (0 if s > 0 else math.pi))), 0, 0)
            c.arms[s].rotation_euler = (R_(-amp * 0.9 * math.sin(ph + (0 if s > 0 else math.pi))), 0, 0)
        c.root.location.z = c.root.location.z + (0.05 if run else 0.025) * mv * abs(math.sin(ph))
    return f


def _apply(t):
    for ch, tl, ex in actors:
        fc, b = tl.eval(t)
        ch.pose(b, t)
        for e in ex:
            if e:
                e(ch, t)
        ch.set_face(fc, t)
    for fn_ in tickers:
        fn_(t)
    bpy.context.view_layer.update()


def head_now(ch, dz=0.2):
    """배우 얼굴 가운데 (머리 원점 + 0.2m)"""
    def f(t):
        _apply(t)
        return ch.head.matrix_world.translation.copy() + V3(0, 0, dz)
    return f


def alpha_of(ch, k):
    """배우 몸 전체 투명도 (1 불투명 ~ 0 투명). 재질은 그 배우 전용으로 복제해서 바꿈"""
    for o in ch.col.all_objects:
        if not o.name.startswith(ch.name + "_"):
            continue
        for i, slot in enumerate(o.material_slots):
            m = slot.material
            if m is None:
                continue
            if not m.name.startswith(ch.name + "_A_"):
                m2 = m.copy()
                m2.name = ch.name + "_A_" + m.name
                slot.material = m2
                m = m2
            bs = m.node_tree.nodes.get("Principled BSDF")
            if bs:
                bs.inputs["Alpha"].default_value = k


# ------------------------------------------------------------------ 글자·소품
def face_cam(ob):
    """글자가 늘 카메라를 정면으로 보게"""
    c = ob.constraints.new("TRACK_TO")
    c.target = cam
    c.track_axis, c.up_axis = "TRACK_Z", "UP_Y"
    return ob


def show(ob, t_on, t_off=1e9, fade=0.12, scale=1.0):
    """시각 t_on 에 톡 튀어나오고 t_off 에 사라짐 (크기로)"""
    base = ob.scale.copy()
    def tick(t):
        k = smooth(ramp(t, t_on, t_on + fade)) * (1 - smooth(ramp(t, t_off, t_off + fade)))
        pop = 1 + 0.25 * math.sin(math.pi * ramp(t, t_on, t_on + fade * 2))
        ob.scale = base * max(1e-4, k * pop * scale)
        ob.hide_render = k < 0.01
    tickers.append(tick)
    return ob


def book(name="MathBook", open_=True):
    cover = GW.M("BookCover", (40, 90, 170), 0.6)
    page = GW.M("BookPage", (246, 242, 232), 0.85)
    ink = GW.M("BookInk", (70, 70, 80), 0.6)
    mb = GW.MS.MB()
    mb.box("c", (0, 0, 0.005), (0.44, 0.3, 0.01))
    mb.box("p", (-0.105, 0, 0.022), (0.2, 0.28, 0.024))
    mb.box("p", (0.105, 0, 0.022), (0.2, 0.28, 0.024))
    for k in range(9):
        mb.box("i", (-0.105, 0.1 - k * 0.025, 0.0345), (0.15, 0.004, 0.0006))
        mb.box("i", (0.105, 0.1 - k * 0.025, 0.0345), (0.15, 0.004, 0.0006))
    ob = mb.build(name, {"c": cover, "p": page, "i": ink})
    t = GW.text("MATH", 0.05, GW.M("BookTitle", (250, 250, 250), 0.5), name + "_t", (0, 0, -0.001), rot=(R_(180), 0, 0), extrude=0.0)
    t.parent = ob
    return ob


def lens_label(groot):
    """안경 오른쪽 다리 바깥면에 새긴 글자 'A.I. ANSWER LENS' (안경 기준 +x 쪽 다리)"""
    hs = 1.2 * GW.S
    m = GW.M("LabelInk", (235, 240, 250), 0.3, emit=(200, 225, 255), emit_str=1.5)
    t = GW.text("A.I. ANSWER LENS", 0.012, m, "LensLabel", (hs * 0.5 + 0.0215, hs * 0.42, 0.0435 + 0.0005), rot=(R_(90), 0, R_(90)), extrude=0.0)
    t.parent = groot
    return t


def pulse(mat, rgb, base, amp, freq=2.2, t_on=-1e9):
    def tick(t):
        k = base + amp * (0.5 + 0.5 * math.sin(t * freq * 2 * math.pi)) if t >= t_on else 0.0
        GW.set_lens(mat, rgb, k)
    tickers.append(tick)


def lens_keys(mat, keys):
    """keys: [(t, rgb, strength)] — 사이는 세기만 보간, 색은 앞 키"""
    def tick(t):
        rgb, k = keys[0][1], keys[0][2]
        for i in range(len(keys)):
            if t >= keys[i][0]:
                rgb, k = keys[i][1], keys[i][2]
                if i + 1 < len(keys) and t < keys[i + 1][0] and keys[i + 1][1] == rgb:
                    u = (t - keys[i][0]) / (keys[i + 1][0] - keys[i][0])
                    k = mixf(keys[i][2], keys[i + 1][2], smooth(u))
        GW.set_lens(mat, rgb, k)
    tickers.append(tick)


BLUE, GOLD, RED = (70, 170, 255), (255, 190, 60), (255, 60, 60)


# ------------------------------------------------------------------ 장소
def build_place():
    if PLACE == "hall_night":
        R = GW.hallway("night")
        FX.dress_hall("night")
        FX.dress_hall2("night")
        look.world("moonless_golf", strength=0.1)
        look.point("ExitGlow", (GW.HALL["x1"] - 0.3, 0, 2.8), 30, (0.3, 1.0, 0.5), 0.2)
        ENV["hall"] = R
    elif PLACE in ("hall_day", "hall_morning", "notice"):
        R = GW.hallway("day")
        FX.dress_hall("morning" if PLACE == "hall_morning" else "day")
        FX.dress_hall2("morning" if PLACE == "hall_morning" else "day")
        if PLACE == "notice":
            ENV["notice"] = FX.notice_hall()
        look.world("qwantani_sunrise_puresky" if PLACE == "hall_morning" else "qwantani_mid_morning_puresky", strength=1.0 if PLACE == "hall_morning" else 1.2)
        EXPO[0] = 0.0 if PLACE == "hall_morning" else -0.4
        ENV["hall"] = R
    elif PLACE == "stair":
        R = FX.stairwell()
        look.world("moonless_golf", strength=0.08)
        FX.haze((-4.5, -3.0, -1.2), (4.5, 3.0, 6.5), density=0.008, color=(0.75, 0.85, 1.0), name="StairHaze")
        FX.spot("MoonBeam", (2.0, 30.0, 12.0), (-0.5, 0.0, 0.0), 6.0e4, 7, 0.25, (0.55, 0.68, 1.0), 0.5)
        look.area("StairFill", (0.0, -2.0, 4.0), (0.0, 1.0, 0.5), 120, 4.0, (0.5, 0.6, 0.9))
        FX.dust((0, 1.0, 2.0), (8, 5, 4), n=1500, name="StairDust", rgb=(170, 200, 255), strength=3.0)
        ENV["stair"] = R
    elif PLACE in ("classroom", "memory", "bright"):
        R = GW.classroom()
        mode = {"classroom": "day", "memory": "memory", "bright": "bright"}[PLACE]
        FX.dress_classroom(mode)
        FX.dress_classroom2(mode)
        if mode == "memory":
            look.world("moonless_golf", strength=0.15)
            FX.dim("Cls_lamp", 0.0)
            EXPO[0] = 0.6
        else:
            look.world("qwantani_mid_morning_puresky" if mode == "day" else "qwantani_sunrise_puresky", strength=1.0, rot_deg=90)
        ENV["cls"] = R
    elif PLACE == "kitchen":
        R = GW.kitchen()
        FX.dress_kitchen()
        look.world("moonless_golf", strength=0.05)
        look.point("Pendant", (0, 0.6, 1.75), 160, (1.0, 0.78, 0.5), 0.15)
        look.area("KFill", (3.0, -3.0, 2.6), (0, 0.6, 0.8), 60, 2.0, (1.0, 0.85, 0.7))
        look.area("KStove", (-3.6, 0.6, 2.4), (-3.4, 0.6, 0.9), 50, 1.0, (1.0, 0.9, 0.75))
        ENV["kit"] = R
    elif PLACE == "bath":
        R = FX.bathroom()
        look.world("moonless_golf", strength=0.05)
        look.area("BathTop", (0, 0.5, 2.9), (0, 1.0, 0), 120, 2.0, (1.0, 0.95, 0.9))
        FX.haze((-3, -3, 0), (3, 2.6, 3), density=0.012, color=(1.0, 1.0, 1.0), name="Steam")
        ENV["bath"] = R
    elif PLACE in ("bedroom", "desk_night"):
        R = GW.bedroom()
        if PLACE == "bedroom":
            FX.dress_bedroom("morning")
            look.world("qwantani_sunrise_puresky", strength=1.0)
            look.area("BFill", (0.0, -2.0, 2.9), (-2.0, 2.0, 0.5), 150, 3.0, (0.85, 0.9, 1.0))
        else:
            FX.dress_bedroom("night")
            look.world("moonless_golf", strength=0.05)
            FX.desk_lamp(R["desk_top"] + Vector((-0.5, 0.15, 0)), energy=220)
        ENV["bed"] = R
    elif PLACE in ("lens_red", "lens_gold"):
        ENV["lens"] = FX.lens_world("red" if PLACE == "lens_red" else "gold")
        EXPO[0] = 0.3
    elif PLACE == "garden":
        R = GW.garden()
        FX.dress_garden()
        look.world("qwantani_sunrise_puresky", strength=1.0, rot_deg=40)
        look.sun(elev_deg=14, azim_deg=120, energy=4.0, color=(1.0, 0.84, 0.66))
        ENV["gdn"] = R


build_place()

# ------------------------------------------------------------------ 교실 공통: 학생들 (하루·준·빈 책상 제외)
STUD = ["학생A", "학생B", "학생C", "학생D"]


def class_students(skip=(), emo=(("의심", 0.4),), writing=True, look_at_haru=False):
    if K in ("c36", "c37", "c38", "c39", "c40", "c41", "c42"):
        skip = tuple(skip) + ((3.9, 5.0),)
    for i, (xx, yy) in enumerate(GW.CLASS and [(x, y) for y in GW.ROWS_Y for x in GW.COLS_X]):
        if (xx, yy) in (GW.HARU_DESK,) or (xx, yy) in skip or i in (2, 9, 13):
            continue
        o = "준" if (xx, yy) == GW.JUN_DESK else STUD[i % 4]
        ex = [sit(GW.SEAT_Z)]
        if writing:
            ph = i * 0.7
            ex.append(lambda c, t, ph=ph: (arm(c, 1, -62 + 6 * math.sin(t * 5 + ph), 4), arm(c, -1, -48, -6)))
        if look_at_haru:
            ang = math.degrees(math.atan2(GW.HARU_DESK[0] - xx, -(GW.HARU_DESK[1] - yy)))
            ex.append(head_turn([(T0, 0), (T0 + 0.6 + 0.05 * i, max(-70, min(70, -ang)))]))
        add(f"St{i}", o, (xx, yy + 0.62, 0), 0, emo=emo, extra=ex)
        GW.exam_paper(f"Ex{i}", (xx, yy, GW.DESK_Z + 0.012), 0.0)


def haru_seat(emo=(("평온", 0.7),), extra=(), glasses=True, lens=None):
    hx, hy = HD
    h, tl = add("Haru", "하루", (hx, hy + 0.62, 0), 0, emo=emo, extra=[sit(GW.SEAT_Z)] + list(extra))
    if shot != "c16":
        GW.exam_paper("HaruExam", (hx, hy, GW.DESK_Z + 0.0115), 0.0)
    g = None
    if glasses:
        g = GW.wear_glasses(h, lens=lens or GW.lens_mat("LensHaru", BLUE, 0.6))
    return h, tl, g


HD = (0.0, 0.0) if PLACE.startswith("lens") else GW.HARU_DESK
REMAP = {"c50": "c48", "c51": "c49", "c52": "c50", "c53": "c51", "c54": "c52", "c55": "c53", "c56": "c54", "c57": "c55",
         "c58": "c56", "c59": "c57", "c60": "c58", "c47": "m47", "c48": "m48", "c49": "m49"}
K = REMAP.get(shot, shot)          # 옛 컷 이름 (같은 연출을 새 장소에서 재사용)
PAPER = V3(HD[0], HD[1], GW.DESK_Z + 0.012)
HEAD_SEAT = V3(HD[0], HD[1] + 0.62, GW.SEAT_Z + 0.86)      # 앉은 하루 얼굴 (대략)
TD = GW.THEO_DESK

fn = None
# ================================================================== 컷
SPOS = V3(0.4, 1.2, 0)
if PLACE in ("hall_night", "hall_morning"):
    box = ENV["hall"]["box"]
    BT = box["top"]
    GLS = BT + V3(0.05, -0.27, 0.03)

if shot == "c01":
    g, lm = GW.ai_glasses("Found", lens=GW.lens_mat("LensF", BLUE, 20.0))
    g.location, g.rotation_euler = GLS, (R_(-40), 0, R_(-30))
    pulse(lm, BLUE, 2.0, 6.0, 0.9)
    look.point("GlassGlow", GLS + V3(0, -0.15, 0.1), 10, (0.3, 0.65, 1.0), 0.05)
    fn = SB.sequence([(T0, SB.sb_low_skim([V3(-7.5, 0.2, 0), V3(-3.0, 0.5, 0), V3(0.2, 0.8, 0)], [GLS, GLS],
                                          z_offset=0.3, lens=(16, 22), fstop=4.0))], T0, DUR)
elif shot == "c02":
    g, lm = GW.ai_glasses("Found", lens=GW.lens_mat("LensF", BLUE, 20.0))
    g.location, g.rotation_euler = GLS, (R_(-80), 0, R_(5))
    pulse(lm, BLUE, 1.5, 5.0, 1.6)
    look.point("GlassGlow", GLS + V3(0, -0.15, 0.1), 14, (0.3, 0.65, 1.0), 0.05)
    fn = SB.sequence([(T0, SB.spline_path([GLS + V3(-0.55, -0.6, 0.35), GLS + V3(-0.25, -0.42, 0.25), GLS + V3(-0.08, -0.3, 0.17)],
                                          [GLS, GLS], lens=(40, 50), fstop=2.4))], T0, DUR)
elif shot == "c03":
    def pl(t):
        return V3(mixf(-6.5, -2.0, ramp(t, T0, TE)), 0.2, 0)
    h, tl = add("Haru", "하루", (-6.5, 0.2, 0), 90, emo=((0, "평온", 0.6), (L(3) + 0.3, "기쁨", 0.45)),
                extra=[walk([(T0, -6.5, 0.2, 90), (TE, -2.0, 0.2, 90)]), arm_keys(1, [(T0, -70, 8), (TE, -70, 8)])])
    ph = look.point("PhoneL", (0, 0, 0), 12, (0.9, 0.95, 1.0), 0.04)
    tickers.append(lambda t: setattr(ph, "location", h.root.location + V3(0.42, -0.15, 1.1)))
    hd = head_now(h)
    fn = SB.sequence([(T0, SB.spline_path([lambda t: hd(t) + V3(2.2, -0.9, -0.2), lambda t: hd(t) + V3(1.7, -0.6, -0.15)],
                                          [hd, hd], lens=(26, 30), fstop=3.2))], T0, DUR)
elif shot == "c04":
    P = V3(-1.6, 0.3, 0)
    h, tl = add("Haru", "하루", P, 90, emo=((0, "평온", 0.5), (L(4) + 1.2, "당황", 0.8)),
                extra=[arm_keys(1, [(T0, -40, 5), (T0 + 0.5, -75, 12)]), arm_keys(-1, [(T0, -20, 0), (T0 + 0.5, -60, -10)])])
    bk = book("MathBook")
    bk.location, bk.rotation_euler = P + V3(0.4, 0.0, 1.0), (R_(-60), 0, R_(90))
    look.point("PhoneL", P + V3(0.5, -0.3, 1.2), 10, (0.9, 0.95, 1.0), 0.04)
    fn = SB.sequence([(T0, SB.sb_arc_orbit(P, 1.5, 1.3, 60, 15, 1.25, 1.45, head_dz=1.4, lens=(28, 32), fstop=3.2, face_az=0))], T0, DUR)
elif shot == "c05":
    g, lm = GW.ai_glasses("Found", lens=GW.lens_mat("LensF", BLUE, 20.0))
    g.location, g.rotation_euler = GLS, (R_(-40), 0, R_(-30))
    pulse(lm, BLUE, 2.0, 6.0, 0.9)
    look.point("GlassGlow", GLS + V3(0, -0.15, 0.1), 10, (0.3, 0.65, 1.0), 0.05)
    h, tl = add("Haru", "하루", (-0.6, 0.3, 0), 90, emo=((0, "의심", 0.6), (L(5) + 0.4, "놀람", 0.5)),
                extra=[walk([(T0 + 0.2, -0.6, 0.3, 90), (TE - 0.3, 2.05, 1.0, 180)])])
    hd = head_now(h)
    fn = SB.sequence([(T0, SB.spline_path([V3(-2.6, -1.3, 1.5), V3(-1.4, -0.9, 1.45), V3(-0.2, -0.6, 1.4)],
                                          [hd, lambda t: hd(t) * 0.5 + GLS * 0.5, GLS + V3(0, 0, 0.3)], lens=(24, 28), fstop=3.5))], T0, DUR)
elif shot == "c06":
    P = SPOS
    h, tl = add("Haru", "하루", P, 0, emo=(("의심", 0.7),), extra=[arm_keys(1, [(T0, 0, 0)]), arm_keys(-1, [(T0, -72, 8)])])
    g, lm = GW.ai_glasses("Found", lens=GW.lens_mat("LensF", BLUE, 6.0))
    G = P + V3(0.0, -0.66, 1.18)
    g.location, g.rotation_euler = G, (R_(-8), 0, R_(4))
    pulse(lm, BLUE, 2.0, 6.0, 1.2)
    lens_label(g)
    lab = G + V3(0.228, 0.165, 0.047)
    look.area("LabelKey", lab + V3(0.5, -0.4, 0.4), lab, 15, 0.4, (0.75, 0.85, 1.0))
    fn = SB.sequence([(T0, SB.spline_path([lab + V3(0.34, -0.06, 0.03), lab + V3(0.27, -0.03, 0.02)], [lab, lab], lens=(45, 50), fstop=5.6))], T0, DUR)
elif shot == "c07":
    P = SPOS
    lm = GW.lens_mat("LensHaru", BLUE, 0.3)
    h, tl = add("Haru", "하루", P, 0, emo=((0, "기쁨", 0.6),), extra=[arm_keys(1, [(T0, -150, 30), (T0 + 0.9, -150, 30), (TE, -20, 5)]),
                                                                    arm_keys(-1, [(T0, -150, 30), (T0 + 0.9, -150, 30), (TE, -20, 5)])])
    GW.wear_glasses(h, lens=lm)
    hd = head_now(h)
    fn = SB.sequence([(T0, SB.sb_arc_orbit(P, 1.9, 1.4, -40, -8, 1.3, 1.5, head_dz=1.5, lens=(30, 36), fstop=2.8, face_az=-90))], T0, DUR)
elif shot == "c08":
    P = SPOS
    lm = GW.lens_mat("LensHaru", BLUE, 0.3)
    h, tl = add("Haru", "하루", P, 0, emo=((0, "기쁨", 0.5), (L(8) + 0.5, "놀람", 0.9)))
    GW.wear_glasses(h, lens=lm)
    tf = Wt(8, "flickered")
    tickers.append(lambda t: GW.set_lens(lm, BLUE, 0.3 if t < tf else (14.0 if (int((t - tf) * 14) % 2 == 0 or t > tf + 0.5) else 1.0)))
    gl = look.point("FaceBlue", P + V3(0, -0.6, 1.55), 0, (0.3, 0.6, 1.0), 0.05)
    tickers.append(lambda t: setattr(gl.data, "energy", 0 if t < tf else 8))
    fn = SB.sequence([(T0, SB.sb_snap_ecu(P + V3(0, 0, 1.56), (0.15, -1, 0), d0=1.6, d1=0.62, lens=(35, 50), fstop=2.4))], T0, DUR)
elif shot == "c09":
    P = SPOS
    lm = GW.lens_mat("LensHaru", BLUE, 10.0)
    pulse(lm, BLUE, 6.0, 6.0, 1.5)
    h, tl = add("Haru", "하루", P, 0, emo=(("놀람", 0.8),), extra=[head_turn([(T0, 0), (T0 + 1.0, 12)])])
    GW.wear_glasses(h, lens=lm)
    look.point("FaceBlue", P + V3(0, -0.6, 1.55), 8, (0.3, 0.6, 1.0), 0.05)
    hud = face_cam(GW.hud_text("ASK ME ANYTHING", P + V3(0.0, -0.55, 1.88), 0.06, "HUD1", strength=12.0))
    bpy.ops.mesh.primitive_plane_add(size=1.0)
    plate = bpy.context.object
    plate.name = "HUD1_plate"
    plate.scale = (0.62, 0.11, 1)
    plate.data.materials.append(GW.M("HudPlate", (6, 12, 26), 0.6))
    plate.parent = hud
    plate.location = (0, 0.0, -0.004)
    plate.visible_shadow = False
    show(hud, L(9) + 0.05)
    fn = SB.sequence([(T0, SB.spline_path([P + V3(0.12, -2.2, 1.55), P + V3(0.06, -1.75, 1.6)], [P + V3(0, 0, 1.68), P + V3(0, 0, 1.7)],
                                          lens=(30, 34), fstop=3.2))], T0, DUR)
elif shot in ("c10", "c11"):
    Rb = ENV["bed"]
    c = Rb["chair"]
    DT = Rb["desk_top"]
    lm = GW.lens_mat("LensHaru", BLUE, 2.0)
    h, tl = add("Haru", "하루", (c.x, c.y, 0), 180, emo=(("의심", 0.6),) if shot == "c10" else ((0, "놀람", 0.6), (L(11) + 0.8, "기쁨", 0.9)),
                extra=[sit(c.z), arm_keys(1, [(T0, -70, 8)]), arm_keys(-1, [(T0, -70, 8)])])
    GW.wear_glasses(h, lens=lm)
    bk = book("MathBook")
    B = DT + V3(0.0, -0.12, 0.0)
    bk.location, bk.rotation_euler = B, (0, 0, R_(180))
    HPd = V3(c.x, c.y, c.z + 0.88)
    if shot == "c10":
        tb = L(10) + 0.4
        tickers.append(lambda t: setattr(bk, "scale", V3(1, 1, 1) * (0.5 + 0.5 * smooth(ramp(t, T0, tb)))))
        look.point("BookLight", B + V3(0.1, -0.2, 0.5), 25, (1.0, 0.8, 0.55), 0.05)
        fn = SB.sequence([(T0, SB.spline_path([HPd + V3(0.75, -0.3, 0.45), HPd + V3(0.6, -0.15, 0.38)], [B, B + V3(0, 0, 0.03)], lens=(30, 34), fstop=3.2))], T0, DUR)
    else:
        lens_keys(lm, [(T0, BLUE, 2.0), (L(11) + 0.2, GOLD, 4.0), (TE, GOLD, 12.0)])
        answers = ["x = 7", "y = 12", "3/4", "a² + b²", "9² = 81", "48", "2x + 1", "x² = 49"]
        for i, txt in enumerate(answers):
            o = face_cam(GW.answer_text(txt, B + V3(-0.45 + (i % 4) * 0.3, 0.05 + (i // 4) * 0.15, 0.25 + 0.1 * (i % 2)), 0.07, f"Ans{i}"))
            show(o, L(11) + 0.25 + i * 0.18)
            tickers.append(lambda t, o=o, b=o.location.z, i=i: setattr(o.location, "z", b + 0.25 * ramp(t, L(11) + 0.25 + i * 0.18, TE)))
        look.point("GoldGlow", B + V3(0, 0, 0.4), 18, (1.0, 0.75, 0.3), 0.1)
        FX.dust(B + V3(0, 0, 0.5), (1.4, 0.8, 0.9), n=300, name="GoldDust", rgb=(255, 200, 80), strength=8.0)
        fn = SB.sequence([(T0, SB.spline_path([B + V3(0.9, 0.05, 0.35), B + V3(0.8, -0.3, 0.55), HPd + V3(0.75, 0.6, 0.05)],
                                              [B + V3(0, 0, 0.25), B + V3(0, 0, 0.35), HPd], lens=(24, 30), fstop=3.2))], T0, DUR)

# ------------------------------------------------------------------ 교실 (시험)
elif shot == "c12":
    class_students()
    haru_seat(emo=(("기쁨", 0.5),))
    add("Teacher", "선생님", (2.6, -4.3, 0), 180, emo=(("평온", 0.6),))
    fn = SB.sequence([(T0, SB.spline_path([V3(0.0, 7.0, 3.1), V3(0.0, 3.0, 2.6), V3(0.0, -0.6, 2.25)],
                                          [V3(0, -5.4, 1.9)] * 3, lens=(18, 22), fstop=6.3))], T0, DUR)
elif shot == "c13":
    class_students()
    lm = GW.lens_mat("LensHaru", GOLD, 4.0)
    h, tl, g = haru_seat(emo=(("의심", 0.6),), lens=lm, extra=[arm_keys(1, [(T0, -55, 5)])])
    a1 = face_cam(GW.answer_text("B", PAPER + V3(-0.05, 0.08, 0.12), 0.07, "AnsQ1"))
    show(a1, Wt(13, "appeared"))
    hd = head_now(h)
    fn = SB.sequence([(T0, SB.spline_path([HEAD_SEAT + V3(0.5, 0.35, 0.4), HEAD_SEAT + V3(0.38, 0.2, 0.32)], [PAPER, PAPER], lens=(32, 38), fstop=3.2))], T0, DUR)
elif shot == "c14":
    class_students()
    lm = GW.lens_mat("LensHaru", GOLD, 6.0)
    h, tl, g = haru_seat(emo=(("기쁨", 0.7),), lens=lm, extra=[lambda c, t: arm(c, 1, -62 + 8 * math.sin(t * 9), 6)])
    for i, txt in enumerate(["A", "C", "D", "B", "A", "C", "B", "D"]):
        o = face_cam(GW.answer_text(txt, PAPER + V3(-0.07 + 0.07 * (i % 3), 0.1 - 0.035 * i, 0.08), 0.045, f"AnsQ{i}"))
        show(o, T0 + 0.15 + i * DUR / 9)
    fn = SB.sequence([(T0, SB.sb_top_down(PAPER, 1.1, 0.75, yaw_drift=14.0, pitch_deg=82.0, lens=(32, 36), fstop=4.0, yaw0=0.0))], T0, DUR)
elif shot == "c15":
    class_students(emo=(("당황", 0.5),))
    lm = GW.lens_mat("LensHaru", GOLD, 2.0)
    h, tl, g = haru_seat(emo=(("기쁨", 0.8),), lens=lm, extra=[arm_keys(1, [(T0, -40, 0), (T0 + 0.5, -150, 10), (TE, -150, 10)])])
    ENV["cls"]["clock"].data.body = "09:05"
    add("Teacher", "선생님", (2.6, -4.3, 0), 180, emo=(("놀람", 0.6),))
    ck = V3(-4.6, GW.CLASS["y0"] + 0.1, 2.9)
    fn = SB.sequence([(T0, SB.spline_path([V3(-3.0, -2.8, 2.4), V3(-1.0, -2.0, 2.1), V3(0.4, -1.4, 1.9)],
                                          [ck, V3(-1.5, 0.5, 1.4), HEAD_SEAT], lens=(20, 24), fstop=5.6))], T0, DUR)
elif PLACE == "notice":
    N = ENV["notice"]
    BRD, ROW = N["board"], N["haru_row"]
    HPn = V3(-2.5, 0.9, 0) if shot == "c16" else V3(-3.6, 0.9, 0)
    lm = GW.lens_mat("LensHaru", GOLD, 1.5)
    em = {"c16": (("기쁨", 0.9),), "c17": (("기쁨", 0.7),), "c18": (("기쁨", 1.0),)}[shot]
    hx = [arm_keys(1, [(T0, -20, 0), (T0 + 0.6, -165, 20)])] if shot == "c18" else []
    h, tl = add("Haru", "하루", HPn, 180 if shot != "c18" else 10, emo=em, extra=hx)
    GW.wear_glasses(h, lens=lm)
    for k, (x, y, yw) in enumerate(((-5.6, 1.0, 160), (-2.2, 1.4, 210), (-6.3, 0.3, 170), (-7.2, 1.3, 150))):
        ex = [head_turn([(T0, 0), (T0 + 0.7, 40 if x < -3.6 else -40)])] if shot == "c18" else []
        add(f"Bg{k}", STUD[k], (x, y, 0), yw, emo=(("놀람", 0.6),), extra=ex)
    tc, ttl = add("Teacher", "선생님", (0.6, -0.9, 0), -115, emo=(("의심", 0.9),))
    hd = head_now(h)
    if shot == "c16":
        fn = SB.sequence([(T0, SB.spline_path([ROW + V3(-0.15, -2.6, -0.1), ROW + V3(-0.1, -2.25, -0.12)], [ROW + V3(0.0, 0, -0.15), ROW + V3(0.0, 0, -0.17)],
                                              lens=(26, 28), fstop=5.6))], T0, DUR)
    elif shot == "c17":
        th = head_now(tc)
        fn = SB.sequence([(T0, SB.sb_ots_push(hd, th, side=1, d0=1.3, d1=1.0, lens=(45, 55), fstop=2.6, up=0.15, shoulder=0.45))], T0, DUR)
    else:
        fn = SB.sequence([(T0, SB.sb_arc_orbit(HPn, 2.4, 1.9, -40, -8, 1.2, 1.45, head_dz=1.5, lens=(22, 26), fstop=4.0, face_az=-90))], T0, DUR)

elif PLACE == "bath":
    Bt = ENV["bath"]
    ST = Bt["stand"]
    MIR = Bt["mirror"]
    lm = GW.lens_mat("LensHaru", RED, 3.0)
    hx = []
    if shot == "c27":
        hx = [arm_keys(1, [(T0, -20, 0), (T0 + 0.6, -165, 35)]), arm_keys(-1, [(T0, -20, 0), (T0 + 0.6, -165, 35)]), tremble(4.0, 18.0)]
    elif shot == "c28":
        hx = [arm_keys(1, [(T0, -165, 35)]), arm_keys(-1, [(T0, -165, 35)]), tremble(7.0, 21.0),
              lambda c, t: setattr(c.root.rotation_euler, "y", R_(4 * math.sin(t * 13)))]
    em = {"c24": (("공포", 0.8),), "c25": (("공포", 0.8),), "c26": (("공포", 1.0),), "c27": (("공포", 1.0),), "c28": (("울음", 0.8),)}[shot]
    h, tl = add("Haru", "하루", ST, 180, emo=em, extra=hx)
    GW.wear_glasses(h, lens=lm)
    HP = V3(ST.x, ST.y, 1.56)
    look.point("RedFace", HP + V3(0, 0.45, 0), 6, (1.0, 0.3, 0.3), 0.05)
    behind = HP + V3(0.32, -0.75, 0.08)          # 하루 어깨 너머 (거울 속 얼굴이 보임)
    if shot == "c24":
        a1 = face_cam(GW.hud_text("ONE ANSWER.", HP + V3(0.1, 0.35, 0.44), 0.055, "HUDa", rgb=(255, 90, 90)))
        a2 = face_cam(GW.hud_text("ONE MEMORY.", HP + V3(0.1, 0.35, 0.35), 0.055, "HUDb", rgb=(255, 90, 90)))
        show(a1, Wt(24, "One")), show(a2, Wt(24, "memory") - 0.35)
        fn = SB.sequence([(T0, SB.spline_path([behind + V3(0.2, -0.6, 0.05), behind], [MIR, MIR + V3(0, 0, 0.05)], lens=(30, 36), fstop=3.2))], T0, DUR)
    elif shot == "c25":
        cnt = face_cam(GW.hud_text("1", HP + V3(0.0, 0.3, 0.2), 0.08, "Count", rgb=(255, 90, 90)))
        tc0, tc1 = Wt(25, "Forty"), Wt(25, "questions") + 0.3
        tickers.append(lambda t: setattr(cnt.data, "body", str(max(1, min(40, int(1 + 39 * ramp(t, tc0 - 0.5, tc1)))))))
        fn = SB.sequence([(T0, SB.sb_snap_ecu(HP + V3(0, 0, 0.08), (0.15, 1, 0), d0=0.95, d1=0.75, lens=(28, 32), fstop=3.2, ease=SB.glide))], T0, DUR)
    elif shot == "c26":
        GW.set_lens(lm, RED, 6.0)
        m40 = face_cam(GW.hud_text("-40 MEMORIES", HP + V3(0.12, 0.35, 0.38), 0.05, "Minus", rgb=(255, 60, 60)))
        show(m40, Wt(26, "Forty"))
        fn = SB.sequence([(T0, SB.spline_path([behind + V3(0.25, -0.45, 0.05), behind + V3(0.05, -0.1, 0.03)], [MIR, MIR], lens=(28, 42), fstop=3.2))], T0, DUR)
    elif shot == "c27":
        fn = SB.sequence([(T0, SB.spline_path([V3(2.4, -1.6, 1.3), V3(1.9, -1.0, 1.4)], [HP + V3(0, 0, -0.3), HP + V3(0, 0, -0.15)], lens=(18, 22), fstop=4.0))], T0, DUR)
    else:
        fn = SB.sequence([(T0, SB.sb_snap_ecu(HP, (0.25, 1, 0), d0=1.0, d1=0.9, roll=(0, 6), lens=(20, 24), fstop=2.6, ease=SB.glide))], T0, DUR)
elif PLACE == "memory":
    TDp = V3(TD[0], TD[1], GW.DESK_Z)
    TCH = V3(TD[0], TD[1] + 0.62, 0)
    look.area("TheoRim", TDp + V3(1.5, 2.0, 2.0), TDp + V3(0, 0.6, 1.0), 80, 1.0, (0.6, 0.7, 1.0))
    ex = [sit(GW.SEAT_Z), lambda c, t: arm(c, 1, -62 + 8 * math.sin(t * 9), 6)]
    th, ttl = add("Theo", "테오", TCH, 0, emo=(("기쁨", 0.6),) if shot == "c47" else ((("슬픔", 0.8),) if shot == "c49" else (("평온", 0.7),)), extra=ex)
    tg, tlm = GW.wear_glasses(th, lens=GW.lens_mat("LensTheo", GOLD, 8.0))
    GW.exam_paper("TheoExam", (TD[0], TD[1], GW.DESK_Z + 0.012), 0.0)
    tt = head_now(th)
    if shot == "c47":
        fn = SB.sequence([(T0, SB.sb_arc_orbit(TCH, 2.0, 1.6, 60, -20, 1.1, 1.3, head_dz=1.35, lens=(26, 32), fstop=3.2, face_az=-90))], T0, DUR)
    elif shot == "c48":
        for i in range(12):
            o = face_cam(GW.answer_text("ABCD"[i % 4], TDp + V3(-0.5 + (i % 6) * 0.2, -0.3 + 0.15 * (i // 6), 0.25 + 0.05 * (i % 3)), 0.06, f"TAns{i}"))
            show(o, T0 + 0.1 + i * DUR / 13)
        fn = SB.sequence([(T0, SB.sb_top_down(TDp, 1.4, 1.0, yaw_drift=14.0, pitch_deg=80.0, lens=(30, 34), fstop=4.0, yaw0=0.0))], T0, DUR)
    else:
        tf0, tf1 = L(52) + 0.2, LE(53)
        tickers.append(lambda t: alpha_of(th, 1.0 - smooth(ramp(t, tf0, tf1))))
        tickers.append(lambda t: GW.set_lens(tlm, GOLD, 8.0 * (1 - smooth(ramp(t, tf0, tf1)))))
        fn = SB.sequence([(T0, SB.spline_path([TDp + V3(-2.0, -1.6, 0.5), TDp + V3(-1.6, -1.2, 0.4)], [TCH + V3(0, 0, 0.95), TCH + V3(0, 0, 0.9)], lens=(28, 30), fstop=3.2))], T0, DUR)
# ------------------------------------------------------------------ 부엌 (밤)
elif PLACE == "kitchen":
    K = ENV["kit"]
    s = K["haru_seat"]
    MOMP = V3(-3.45, 0.2, 0)
    lm = GW.lens_mat("LensHaru", BLUE, 0.6)
    hx = []
    if shot == "c27":
        hx = [arm_keys(1, [(T0, -20, 0), (T0 + 0.6, -165, 35)]), arm_keys(-1, [(T0, -20, 0), (T0 + 0.6, -165, 35)]), tremble(4.0, 18.0)]
    elif shot == "c28":
        hx = [arm_keys(1, [(T0, -165, 35)]), arm_keys(-1, [(T0, -165, 35)]), tremble(7.0, 21.0),
              lambda c, t: setattr(c.root.rotation_euler, "y", R_(4 * math.sin(t * 13)))]
    elif shot == "c22":
        hx = [arm_keys(1, [(T0, -20, 0), (T0 + 0.6, -160, 30)])]
    emo_h = {"c19": (("평온", 0.5),), "c20": (("평온", 0.6),), "c21": ((0, "평온", 0.5), (L(21) + 0.6, "당황", 1.0)),
             "c22": (("의심", 0.8),), "c23": (("의심", 0.8),), "c24": (("공포", 0.8),), "c25": (("공포", 0.8),),
             "c26": (("공포", 1.0),), "c27": (("공포", 1.0),), "c28": (("울음", 0.8),)}[shot]
    standing = shot in ("c27", "c28")
    if standing:
        h, tl = add("Haru", "하루", (s.x, s.y - 0.55, 0), 180, emo=emo_h, extra=hx)
    else:
        h, tl = add("Haru", "하루", (s.x, s.y, 0), 180, emo=emo_h, extra=[sit(s.z)] + hx)
    GW.wear_glasses(h, lens=lm)
    mom_emo = (("기쁨", 0.6),) if shot in ("c19", "c20") else (("슬픔", 0.6),)
    mom_yaw = -90 if shot == "c19" else 90
    mc, mtl = add("Mom", "엄마하루", MOMP, mom_yaw, emo=mom_emo,
                  extra=[arm_keys(1, [(T0, -70, 10)])] if shot == "c19" else [arm_keys(1, [(T0, -20, 0), (T0 + 0.4, -60, 25)])])
    hd = head_now(h)
    HP = V3(s.x, s.y, s.z + 0.88) if not standing else V3(s.x, s.y - 0.55, 1.56)
    if shot == "c19":
        fn = SB.sequence([(T0, SB.spline_path([V3(3.6, 3.8, 2.7), V3(2.4, 3.0, 2.2), V3(1.2, 2.4, 1.8)],
                                              [V3(-0.6, 0.0, 0.9), V3(-0.7, 0.0, 1.0), HP], lens=(18, 24), fstop=5.6))], T0, DUR)
    elif shot == "c20":
        mh = head_now(mc)
        fn = SB.sequence([(T0, SB.sb_ots_push(hd, mh, side=1, d0=1.2, d1=0.9, lens=(40, 48), fstop=2.6, up=0.15, shoulder=0.48))], T0, DUR)
    elif shot == "c21":
        q = face_cam(GW.answer_text("?", HP + V3(0.12, 0.1, 0.18), 0.1, "Q", rgb=(255, 255, 255), strength=3.0))
        show(q, L(21) + 0.5)
        fn = SB.sequence([(T0, SB.sb_snap_ecu(HP, (0.2, 1, 0), d0=1.5, d1=0.7, lens=(32, 45), fstop=2.6, dz=0.08))], T0, DUR)
    elif shot == "c22":
        fn = SB.sequence([(T0, SB.sb_arc_orbit(V3(s.x, s.y, 0), 1.6, 1.2, -50, -15, 1.2, 1.35, head_dz=s.z + 0.88, lens=(30, 36), fstop=3.2, face_az=90))], T0, DUR)
    elif shot == "c23":
        GW.set_lens(lm, BLUE, 1.5)
        blink = face_cam(GW.hud_text("! !", HP + V3(0.1, 0.33, 0.06), 0.03, "Blink", rgb=(255, 80, 80)))
        tickers.append(lambda t: setattr(blink, "hide_render", (int(t * 6) % 2) == 1))
        fn = SB.sequence([(T0, SB.spline_path([HP + V3(0.35, 0.75, 0.05), HP + V3(0.2, 0.55, 0.04)], [HP + V3(0.08, 0.2, 0.02)] * 2,
                                              lens=(50, 60), fstop=2.8))], T0, DUR)
    elif shot == "c24":
        GW.set_lens(lm, RED, 3.0)
        a1 = face_cam(GW.hud_text("ONE ANSWER.", HP + V3(0, 0.5, 0.28), 0.07, "HUDa", rgb=(255, 90, 90)))
        a2 = face_cam(GW.hud_text("ONE MEMORY.", HP + V3(0, 0.5, 0.18), 0.07, "HUDb", rgb=(255, 90, 90)))
        show(a1, Wt(24, "One")), show(a2, Wt(24, "memory") - 0.35)
        look.point("RedFace", HP + V3(0, 0.45, 0), 6, (1.0, 0.3, 0.3), 0.05)
        fn = SB.sequence([(T0, SB.spline_path([HP + V3(0.25, 1.75, 0.15), HP + V3(0.15, 1.35, 0.12)], [HP + V3(0, 0, 0.12)] * 2,
                                              lens=(30, 34), fstop=3.2))], T0, DUR)
    elif shot == "c25":
        GW.set_lens(lm, RED, 3.0)
        cnt = face_cam(GW.hud_text("1", HP + V3(0, 0.5, 0.25), 0.16, "Count", rgb=(255, 90, 90)))
        tc0, tc1 = Wt(25, "Forty"), Wt(25, "questions") + 0.3
        tickers.append(lambda t: setattr(cnt.data, "body", str(max(1, min(40, int(1 + 39 * ramp(t, tc0 - 0.5, tc1)))))))
        fn = SB.sequence([(T0, SB.sb_snap_ecu(HP, (0.1, 1, 0), d0=1.8, d1=1.2, lens=(30, 36), fstop=3.2, dz=0.1, ease=SB.glide))], T0, DUR)
    elif shot == "c26":
        GW.set_lens(lm, RED, 6.0)
        m40 = face_cam(GW.hud_text("-40 MEMORIES", HP + V3(0, 0.5, 0.3), 0.075, "Minus", rgb=(255, 60, 60)))
        show(m40, Wt(26, "Forty"))
        fn = SB.sequence([(T0, SB.sb_dolly_zoom(lambda t: HP, (0.1, 1, 0.0), 0.9, 2.4, lens0=55, fstop=3.2))], T0, DUR)
    elif shot == "c27":
        fn = SB.sequence([(T0, SB.spline_path([V3(1.6, 2.6, 1.4), V3(1.1, 2.1, 1.45)], [V3(s.x, s.y - 0.55, 1.2), V3(s.x, s.y - 0.55, 1.35)],
                                              lens=(22, 26), fstop=4.0))], T0, DUR)
    elif shot == "c28":
        fn = SB.sequence([(T0, SB.sb_snap_ecu(HP, (0.35, 1, 0), d0=1.5, d1=0.85, roll=(0, 6), lens=(32, 42), fstop=2.6, ease=SB.glide))], T0, DUR)

# ------------------------------------------------------------------ 방 (아침)
elif PLACE == "bedroom":
    P = V3(-2.8, 1.8, 0)
    em = {"c29": (("평온", 0.5),), "c30": (("기쁨", 0.4),), "c31": ((0, "의심", 0.6), (L(31) + 0.5, "공포", 1.0))}[shot]
    h, tl = add("Haru", "하루", P, 90, emo=em, extra=[sit(0.58), arm_keys(1, [(T0, -50, 15)]), arm_keys(-1, [(T0, -50, 15)])])
    GW.wear_glasses(h, lens=GW.lens_mat("LensHaru", BLUE, 0.6))
    alb = GW.photo_album()
    alb.location, alb.rotation_euler = V3(-2.3, 1.8, 0.75), (0, R_(-25), R_(90))
    tblank = L(31) + 0.35 if shot == "c31" else (1e9 if shot != "c29" else 1e9)
    phs = []
    for k, (px, py) in enumerate(((-0.2, 0.08), (-0.1, -0.08), (0.1, 0.08), (0.2, -0.08))):
        ph_, faces = GW.photo(f"Photo{k}", blank_jun=False)
        ph_.parent = alb
        ph_.location = V3(px * 1.3, py * 1.6, 0.015)
        phs.append((ph_, faces))
        blank = GW.MS.MB()
        blank.box("b", (0.025, 0.02, 0.0021), (0.017, 0.017, 0.0004))
        bo = blank.build(f"Photo{k}_blank", {"b": GW.M("PhBlank", (236, 236, 236), 0.9)})
        bo.parent = ph_
        jf = faces["Jun"]
        tickers.append(lambda t, bo=bo, jf=jf, k=k: (setattr(bo, "hide_render", t < tblank + 0.12 * k),
                                                    setattr(jf, "hide_render", t >= tblank + 0.12 * k)))
    AL = V3(-2.3, 1.8, 0.78)
    if shot == "c29":
        fn = SB.sequence([(T0, SB.spline_path([V3(1.8, -2.2, 2.0), V3(0.8, -0.6, 1.6), V3(0.2, 0.4, 1.35)],
                                              [V3(-2.6, 1.9, 0.9), V3(-2.6, 1.85, 0.95), V3(-2.6, 1.85, 1.0)], lens=(20, 26), fstop=4.0))], T0, DUR)
    elif shot == "c30":
        fn = SB.sequence([(T0, SB.sb_top_down(AL, 0.95, 0.7, yaw_drift=8.0, pitch_deg=76.0, lens=(36, 40), fstop=5.6, yaw0=90.0))], T0, DUR)
    else:
        p0 = AL + V3(0.06, -0.12, 0.0)
        fn = SB.sequence([(T0, SB.sb_top_down(p0, 0.5, 0.36, yaw_drift=6.0, pitch_deg=78.0, lens=(40, 45), fstop=5.6, yaw0=90.0))], T0, DUR)

# ------------------------------------------------------------------ 낮 복도
elif shot == "c32":
    h, tl = add("Haru", "하루", (-8.0, 0.0, 0), 90, emo=(("공포", 0.7),), extra=[walk([(T0, -8.0, 0.0, 90), (TE, -2.0, 0.0, 90)], run=True)])
    GW.wear_glasses(h, lens=GW.lens_mat("LensHaru", BLUE, 0.6))
    for k, (x, y, yw) in enumerate(((-11, 1.4, 90), (4, -1.4, -90), (6, 1.3, -90))):
        add(f"Bg{k}", STUD[k], (x, y, 0), yw)
    hd = head_now(h)
    fn = SB.sequence([(T0, SB.spline_path([lambda t: hd(t) + V3(2.6, -0.3, -0.6), lambda t: hd(t) + V3(2.0, -0.2, -0.5)],
                                          [hd, hd], lens=(22, 24), fstop=4.0))], T0, DUR)
elif shot in ("c33", "c34", "c35"):
    HP_ = V3(-0.8, -0.35, 0)
    tw = 0.0
    if shot == "c33":
        jw = [(T0, 3.5, 0.55, -90), (TE, -2.5, 0.55, -90)]
        hx = [head_turn([(T0, 0), (T0 + 1.2, 0), (TE, -40)]), arm_keys(1, [(T0 + 0.6, -20, 0), (T0 + 1.1, -80, 30)])]
    elif shot == "c34":
        jw = [(T0, -2.0, 0.55, -90), (TE, -6.5, 0.55, -90)]
        hx = [lambda c, t: setattr(c.root.rotation_euler, "z", R_(-90))]
    else:
        jw = [(T0, -6.5, 0.55, -90), (TE, -9.0, 0.55, -90)]
        hx = [lambda c, t: setattr(c.root.rotation_euler, "z", R_(-90))]
    em = {"c33": (("기쁨", 0.6),), "c34": (("당황", 0.9),), "c35": (("공포", 0.9),)}[shot]
    h, tl = add("Haru", "하루", HP_, 90, emo=em, extra=hx)
    GW.wear_glasses(h, lens=GW.lens_mat("LensHaru", BLUE, 0.6))
    j, jtl = add("Jun", "준", (3.5, 0.55, 0), -90, emo=(("평온", 0.6),), extra=[walk(jw)])
    for k, (x, y, yw) in enumerate(((-6, 1.4, 90), (5, -1.5, -90))):
        add(f"Bg{k}", STUD[k + 1], (x, y, 0), yw)
    hd = head_now(h)
    jd = head_now(j)
    if shot == "c33":
        fn = SB.sequence([(T0, SB.sb_ots_push(hd, jd, side=-1, d0=1.5, d1=1.2, lens=(30, 36), fstop=2.8, up=0.15, shoulder=0.72))], T0, DUR)
    elif shot == "c34":
        fn = SB.sequence([(T0, SB.sb_ots_push(hd, jd, side=1, d0=1.3, d1=1.0, lens=(32, 38), fstop=2.8, up=0.38, shoulder=0.55))], T0, DUR)
    else:
        tf = L(35) + 0.3
        tickers.append(lambda t: alpha_of(h, 1.0 - 0.75 * smooth(ramp(t, tf, tf + 1.2)) * (0.85 + 0.15 * math.sin(t * 20))))
        fn = SB.sequence([(T0, SB.sb_arc_orbit(HP_, 2.4, 1.8, 120, 60, 1.2, 1.45, head_dz=1.4, lens=(26, 30), fstop=3.2, face_az=90))], T0, DUR)

# ------------------------------------------------------------------ 교실 (빈 책상 ~ 끝)
elif PLACE in ("classroom", "lens_red", "lens_gold", "bright"):
    TDp = V3(TD[0], TD[1], GW.DESK_Z)
    TCH = V3(TD[0], TD[1] + 0.62, 0)
    if K == "c36":
        class_students(emo=(("평온", 0.5),))
        h, tl, g = haru_seat(emo=((0, "공포", 0.5), (L(36) + 0.5, "의심", 0.9)), extra=[head_turn([(T0, 0), (T0 + 0.9, 140)])])
        fn = SB.sequence([(T0, SB.sb_snap_ecu(HEAD_SEAT, (0.63, 0.78, 0), d0=1.6, d1=0.8, lens=(32, 45), fstop=2.6))], T0, DUR)
    elif K == "c37":
        class_students(emo=(("평온", 0.5),))
        haru_seat(emo=(("의심", 0.8),), extra=[head_turn([(T0, 140)])])
        look.area("TheoDust", TDp + V3(1.5, -0.5, 2.0), TDp, 60, 1.0, (1.0, 0.95, 0.85))
        fn = SB.sequence([(T0, SB.spline_path([V3(2.6, 3.4, 1.7), V3(2.65, 4.6, 1.45), V3(2.75, 5.5, 1.3)], [TDp, TDp, TDp], lens=(24, 28), fstop=4.0))], T0, DUR)
    elif K == "c38":
        class_students(emo=(("평온", 0.5),), writing=False)
        haru_seat(emo=(("의심", 0.8),), extra=[head_turn([(T0, 140)])])
        fn = SB.sequence([(T0, SB.spline_path([TDp + V3(1.2, 0.5, 1.7), TDp + V3(-0.4, 0.45, 1.9), TDp + V3(-1.8, 0.35, 2.1)],
                                              [V3(0.5, 0.5, 1.0), V3(0.0, 0.5, 1.0), V3(-0.5, 0.5, 1.0)], lens=(20, 22), fstop=5.6))], T0, DUR)
    elif K in ("c39", "c40"):
        class_students(emo=(("평온", 0.5),))
        h, tl = add("Haru", "하루", (TD[0] - 0.75, TD[1] + 0.1, 0), 90, emo=(("의심", 0.9),),
                    extra=[arm_keys(1, [(T0, -70, 0)]), lambda c, t: setattr(c.neck.rotation_euler, "x", R_(18))])
        GW.wear_glasses(h, lens=GW.lens_mat("LensHaru", BLUE, 0.6))
        cv = V3(TD[0] + 0.05, TD[1] - 0.15, GW.DESK_Z + 0.012)
        look.area("CarveKey", cv + V3(0.4, -0.3, 0.7), cv, 25, 0.5, (1.0, 0.92, 0.8))
        if K == "c39":
            fn = SB.sequence([(T0, SB.spline_path([cv + V3(-0.95, -0.35, 0.95), cv + V3(-0.7, -0.25, 0.8)], [cv, cv], lens=(30, 34), fstop=4.0))], T0, DUR)
        else:
            fn = SB.sequence([(T0, SB.spline_path([cv + V3(-0.2, 0.0, 0.72), cv + V3(-0.15, 0.0, 0.58)], [cv, cv], lens=(34, 36), fstop=5.6))], T0, DUR)
    elif K in ("c41", "c42"):
        class_students(emo=(("평온", 0.5),))
        HPs = V3(1.6, -2.7, 0)
        h, tl = add("Haru", "하루", HPs, 32, emo=(("의심", 0.8),) if K == "c41" else (("당황", 0.9),))
        GW.wear_glasses(h, lens=GW.lens_mat("LensHaru", BLUE, 0.6))
        tc, ttl = add("Teacher", "선생님", (2.6, -4.3, 0), -148, emo=(("평온", 0.6),) if K == "c41" else (("의심", 0.8),))
        hd, th = head_now(h), head_now(tc)
        if K == "c41":
            fn = SB.sequence([(T0, SB.spline_path([V3(-0.6, -1.0, 1.5), V3(-0.2, -1.3, 1.5)], [lambda t: (hd(t) + th(t)) * 0.5] * 2,
                                                  lens=(28, 30), fstop=3.2))], T0, DUR)
        else:
            fn = SB.sequence([(T0, SB.sb_ots_push(hd, th, side=1, d0=1.3, d1=0.95, lens=(40, 50), fstop=2.6, up=0.15, shoulder=0.48))], T0, DUR)
    elif K in ("c43", "c44", "c45", "c46", "c47", "c48", "c49", "c50", "c51", "c52", "c53", "c54", "c55"):
        if PLACE == "bright":
            class_students(emo=(("놀람", 0.5),), writing=False, skip=((1.3, 0.6),))
        lm = GW.lens_mat("LensHaru", BLUE, 2.0)
        ex = []
        em = {"c43": (("의심", 0.7),), "c44": (("공포", 0.8),), "c45": (("공포", 1.0),), "c46": (("공포", 1.0),), "c47": (("슬픔", 0.9),),
              "c48": (("공포", 0.8),), "c49": (("결심", 0.8),), "c50": (("결심", 1.0),), "c51": (("놀람", 1.0),), "c52": (("놀람", 0.8),),
              "c53": ((0, "놀람", 0.6), (L(59) + 0.6, "안도", 1.0)), "c54": (("놀람", 0.7),), "c55": (("기쁨", 0.6),)}[K]
        if K == "c46":
            ex = [arm_keys(1, [(T0, -60, 10)]), arm_keys(-1, [(T0, -60, 10)]), tremble(5.0, 26.0)]
        elif K == "c49":
            ex = [arm_keys(1, [(T0, -40, 5), (L(55) + 0.6, -65, 8)])]
        elif K == "c50":
            ex = [lambda c, t: arm(c, 1, -64 + 6 * math.sin(t * 11), 6)]
        elif K in ("c54", "c55"):
            ex = [head_turn([(T0, 0), (T0 + 0.6, 140)])] if K == "c54" else [head_turn([(T0, 140)])]
        h, tl = add("Haru", "하루", (HD[0], HD[1] + 0.62, 0), 0, emo=em, extra=[sit(GW.SEAT_Z)] + ex)
        cracked = K in ("c51", "c52")
        groot = None
        if K not in ("c53", "c54", "c55"):
            groot, _ = GW.wear_glasses(h, lens=lm, cracked=cracked)
        hd = head_now(h)
        HQ = V3(HD[0], HD[1] + 0.62 - 0.55, 1.5)          # 얼굴 앞 홀로그램 자리
        if K not in ("c53", "c54", "c55"):
            GW.exam_paper("HaruExam", PAPER - V3(0, 0, 0.0005), 0.0)
        if K == "c44":
            show(face_cam(GW.hud_text("WHO ARE YOU?", V3(0, 4.2, 3.0), 0.36, "BigQ", rgb=(255, 60, 70), strength=10.0)), Wt(46, "Who") - 0.05)
        if K == "c45":
            show(face_cam(GW.answer_text("THEO", V3(0, 4.2, 3.0), 0.7, "BigTheo", strength=12.0)), Wt(48, "Theo") - 0.1)
        if K == "c48":
            show(face_cam(GW.answer_text("WRITE THE ANSWER", V3(0, 4.2, 3.0), 0.32, "BigWrite", strength=10.0)), Wt(54, "Write") - 0.1)
        if K == "c43":
            lens_keys(lm, [(T0, BLUE, 2.0), (L(44) + 0.4, RED, 8.0)])
            hq = face_cam(GW.hud_text("FINAL QUESTION", HQ + V3(0, 0, 0.18), 0.06, "HUDfq", rgb=(255, 90, 90)))
            show(hq, L(44) + 0.6)
            fn = SB.sequence([(T0, SB.sb_snap_ecu(HEAD_SEAT, (0.15, -1, 0), d0=1.7, d1=0.95, lens=(32, 42), fstop=2.8))], T0, DUR)
        elif K == "c44":
            GW.set_lens(lm, RED, 8.0)
            look.point("RedFace", HQ, 8, (1.0, 0.3, 0.3), 0.05)
            fn = SB.sequence([(T0, SB.spline_path([HQ + V3(0.0, -1.6, 0.1), HQ + V3(0.0, -1.1, 0.08)], [HEAD_SEAT + V3(0, 0, 0.2), HEAD_SEAT + V3(0, 0, 0.25)],
                                                  lens=(30, 34), fstop=3.2))], T0, DUR)
        elif K == "c45":
            lens_keys(lm, [(T0, RED, 6.0), (L(47) + 0.2, GOLD, 12.0)])
            look.point("GoldFace", HQ, 10, (1.0, 0.75, 0.3), 0.05)
            fn = SB.sequence([(T0, SB.sb_dolly_zoom(lambda t: HEAD_SEAT + V3(0, 0, 0.25), (0.05, -1, 0), 1.3, 2.2, lens0=24, fstop=4.0))], T0, DUR)
        elif K == "c46":
            GW.set_lens(lm, GOLD, 4.0)
            fn = SB.sequence([(T0, SB.sb_top_down(PAPER + V3(0, 0.1, 0), 1.3, 1.0, yaw_drift=-10.0, pitch_deg=78.0, lens=(30, 34), fstop=4.0, yaw0=0.0))], T0, DUR)
        elif K == "c47":
            GW.set_lens(lm, GOLD, 3.0)
            th, ttl = add("Theo", "테오", TCH, 0, emo=(("슬픔", 0.7),), extra=[sit(GW.SEAT_Z), arm_keys(1, [(T0, -62, 6)])])
            tg, tlm = GW.wear_glasses(th, lens=GW.lens_mat("LensTheo", GOLD, 8.0))
            tickers.append(lambda t: alpha_of(th, 0.55 * (1 - smooth(ramp(t, LE(52), LE(53))))))
            tickers.append(lambda t: GW.set_lens(tlm, GOLD, 8.0 * (1 - smooth(ramp(t, LE(52), LE(53))))))
            look.area("TheoRim", TDp + V3(0, 2.0, 1.8), TDp + V3(0, 0.6, 0.8), 80, 1.0, (1.0, 0.85, 0.6))
            fn = SB.sequence([(T0, SB.spline_path([lambda t: hd(t) + V3(-0.55, -0.1, 0.12), lambda t: hd(t) + V3(-0.35, -0.25, 0.1)],
                                                  [TCH + V3(0, 0, 1.3), TCH + V3(0, 0, 1.35)], lens=(30, 45), fstop=3.2))], T0, DUR)
        elif K == "c48":
            lens_keys(lm, [(T0, GOLD, 6.0), (TE, GOLD, 16.0)])
            fn = SB.sequence([(T0, SB.sb_snap_ecu(HEAD_SEAT + V3(0, 0, 0.3), (0.1, -1, 0), d0=2.0, d1=1.3, roll=(0, -5), lens=(24, 30), fstop=3.2))], T0, DUR)
        elif K == "c49":
            GW.set_lens(lm, GOLD, 6.0)
            pc = GW.pencil("Pencil")
            p0 = PAPER + V3(0.16, 0.02, 0.0)
            def pmove(t):
                u = smooth(ramp(t, L(55) + 0.2, L(55) + 0.9))
                pc.location = p0 + V3(0, 0, 0.0045) * (1 - u) + V3(-0.05, -0.02, 0.06) * u
                pc.rotation_euler = (R_(90) * (1 - u) + R_(35) * u, 0, R_(70))
            tickers.append(pmove)
            fn = SB.sequence([(T0, SB.spline_path([p0 + V3(0.55, -0.45, 0.4), p0 + V3(0.35, -0.3, 0.28)], [p0, p0 + V3(0, 0, 0.05)],
                                                  lens=(40, 45), fstop=3.2))], T0, DUR)
        elif K == "c50":
            GW.set_lens(lm, GOLD, 10.0)
            pc = GW.pencil("Pencil")
            ink = GW.M("Graphite", (40, 40, 46), 0.6)
            letters = []
            for k, ch_ in enumerate("HARU"):
                o = GW.text(ch_, 0.05, ink, f"Hand{ch_}{k}", PAPER + V3(0.075 - k * 0.05, 0.02, 0.0035), rot=(0, 0, R_(180)), extrude=0.0)
                letters.append(o)
                tw_ = [w_ for w_ in SH.TIMING[55]["words"]][-4 + k][0]
                tickers.append(lambda t, o=o, tw_=tw_: setattr(o, "hide_render", t < tw_ + 0.05))
            def pen(t):
                ws = SH.TIMING[55]["words"][-4:]
                k = 0
                for i_, w_ in enumerate(ws):
                    if t >= w_[0]:
                        k = i_
                x = PAPER.x + 0.075 - k * 0.05 - 0.02 * math.sin(t * 30)
                pc.location = V3(x, PAPER.y + 0.02 + 0.01 * math.cos(t * 25), PAPER.z + 0.005)
                pc.rotation_euler = (R_(35), 0, R_(70))
            tickers.append(pen)
            ctr = PAPER + V3(0, 0.02, 0)
            fn = SB.sequence([(T0, SB.sb_top_down(ctr, 0.55, 0.42, yaw_drift=6.0, pitch_deg=80.0, lens=(36, 40), fstop=4.0, yaw0=180.0))], T0, DUR)
        elif K == "c51":
            tc_ = Wt(57, "cracked")
            crk = bpy.data.objects.get("Haru_AIG_lens_crack")
            tickers.append(lambda t: setattr(crk, "hide_render", t < tc_) if crk else None)
            lens_keys(lm, [(T0, GOLD, 12.0), (tc_, (220, 240, 255), 30.0), (tc_ + 0.4, (220, 240, 255), 0.5)])
            fn = SB.sequence([(T0, SB.sb_snap_ecu(HEAD_SEAT, (0.1, -1, 0), d0=0.95, d1=0.55, roll=(0, 5), lens=(40, 55), fstop=2.4))], T0, DUR)
        elif K == "c52":
            GW.set_lens(lm, (220, 240, 255), 0.3)
            td_ = L(58) + 0.15
            groot.parent = None
            def fall(t):
                hm = h.head.matrix_world
                start = hm @ Matrix.Translation(V3(0, -1.2 * GW.S * 0.53, 1.2 * GW.S * 0.5))
                u = max(0.0, t - td_)
                p = start.translation + V3(0.05 * u, -0.25 * u, -4.9 * u * u)
                p.z = max(0.02, p.z)
                groot.location = p
                groot.rotation_euler = (R_(-200 * min(u, 0.55)), R_(60 * min(u, 0.55)), h.root.rotation_euler.z)
            tickers.append(fall)
            fl = V3(HD[0], HD[1] + 0.1, 0.0)
            fn = SB.sequence([(T0, SB.spline_path([fl + V3(0.9, -0.9, 0.35), fl + V3(0.6, -0.7, 0.22)],
                                                  [V3(HD[0], HD[1] + 0.3, 1.1), fl + V3(0, 0, 0.05)], lens=(24, 28), fstop=3.2))], T0, DUR)
        elif K == "c53":
            gfl, _ = GW.ai_glasses("FloorG", lens=GW.lens_mat("LensDead", (220, 240, 255), 0.0), cracked=True)
            gfl.location, gfl.rotation_euler = V3(HD[0] + 0.15, HD[1] - 0.2, 0.02), (R_(-90), 0, R_(30))
            warm = look.area("Memory", HEAD_SEAT + V3(0, -1.0, 0.6), HEAD_SEAT, 0, 2.0, (1.0, 0.85, 0.6))
            tickers.append(lambda t: setattr(warm.data, "energy", 120 * smooth(ramp(t, L(59), L(59) + 0.8))))
            for k in range(6):
                ph_, faces = GW.photo(f"Mem{k}", w=0.24, h=0.18)
                ph_.scale = (2.0, 2.0, 2.0)
                face_cam(ph_)
                a_ = 2 * math.pi * k / 6
                base = HEAD_SEAT + V3(0.75 * math.cos(a_), -0.25 + 0.5 * math.sin(a_), -0.4 + 0.12 * k)
                show(ph_, L(59) + 0.2 + 0.18 * k, scale=1.0)
                tickers.append(lambda t, o=ph_, b=base, a_=a_: setattr(o, "location", b + V3(0.15 * math.cos(a_ + t * 0.8), 0, 0.3 * ramp(t, L(59), TE))))
            fn = SB.sequence([(T0, SB.sb_arc_orbit(V3(HD[0], HD[1] + 0.62, 0), 2.2, 1.7, -50, 15, 1.2, 1.35, head_dz=1.3, lens=(24, 28), fstop=3.5, face_az=-90))], T0, DUR)
        elif K == "c54":
            look.area("BackKey", TDp + V3(0, 1.5, 2.0), TDp, 60, 1.5, (1.0, 0.95, 0.85))
            fn = SB.sequence([(T0, SB.spline_path([lambda t: hd(t) + V3(0.5, 0.7, 0.05), lambda t: hd(t) + V3(0.38, 0.55, 0.05)],
                                                  [hd, hd], lens=(32, 36), fstop=2.8))], T0, DUR)
        else:   # c55
            th, ttl = add("Theo", "테오", TCH, 0, emo=((0, "평온", 0.4), (L(62) + 0.6, "놀람", 0.6), (L(63), "기쁨", 0.5)),
                          extra=[sit(GW.SEAT_Z), head_turn([(T0, 15), (TE, -5)])])
            look.area("TheoKey", TDp + V3(-1.0, -1.5, 1.8), TDp + V3(0, 0.6, 1.2), 90, 1.5, (1.0, 0.92, 0.8))
            tt = head_now(th)
            fn = SB.sequence([(T0, SB.spline_path([TDp + V3(-1.6, -1.9, 0.75), TDp + V3(-0.8, -1.1, 0.6)], [tt, tt], lens=(32, 42), fstop=2.8))], T0, DUR)

# ------------------------------------------------------------------ 정원
elif K == "c56":
    hole = ENV["gdn"]["hole"]
    h, tl = add("Haru", "하루", (0.0, 2.55, 0), 0, emo=(("결심", 0.8),), extra=[arm_keys(1, [(T0, -50, 10)]), arm_keys(-1, [(T0, -50, 10)])])
    md = GW.dirt_mound("Mound", (0.0, 1.0, 0.0))
    tickers.append(lambda t: setattr(md, "scale", V3(1, 1, 1) * (0.3 + 0.7 * smooth(ramp(t, T0, TE)))))
    gg, glm = GW.ai_glasses("Buried", lens=GW.lens_mat("LensDead", (220, 240, 255), 0.0), cracked=True)
    gg.location, gg.rotation_euler = V3(0.05, 1.0, 0.06), (R_(-90), 0, R_(20))
    tickers.append(lambda t: setattr(gg, "hide_render", t > T0 + DUR * 0.55))
    sh = GW.shovel()
    sh.location, sh.rotation_euler = V3(0.3, 2.15, 0.0), (R_(-20), 0, 0)
    fn = SB.sequence([(T0, SB.sb_top_down(V3(0.0, 1.5, 0.0), 3.0, 3.8, yaw_drift=20.0, pitch_deg=75.0, lens=(26, 28), fstop=5.6, yaw0=0.0))], T0, DUR)

# ------------------------------------------------------------------ 아침 복도: 다시 나타난 안경
elif K in ("c57", "c58"):
    g, lm = GW.ai_glasses("Found", lens=GW.lens_mat("LensF", BLUE, 0.0))
    g.location, g.rotation_euler = GLS, (R_(-80), 0, R_(5))
    if K == "c57":
        fn = SB.sequence([(T0, SB.sb_sym_reveal(BT + V3(0, -0.2, 0), (0.0, 1, 0), 3.8, 1.6, 1.4, 0.95, 0.7, lens=(22, 28), fstop=4.0))], T0, DUR)
    else:
        tg = Wt(66, "glowing") - 0.3
        lens_keys(lm, [(T0, BLUE, 0.0), (tg, BLUE, 0.0), (tg + 0.5, BLUE, 12.0)])
        gp = look.point("GlassGlow", GLS + V3(0, -0.15, 0.1), 0, (0.3, 0.65, 1.0), 0.05)
        tickers.append(lambda t: setattr(gp.data, "energy", 16 * smooth(ramp(t, tg, tg + 0.5))))
        fn = SB.sequence([(T0, SB.spline_path([GLS + V3(-0.4, -0.8, 0.5), GLS + V3(-0.18, -0.48, 0.3)], [GLS, GLS], lens=(35, 45), fstop=2.8,
                                              ease=SB.crash))], T0, DUR)

if fn is None:
    raise SystemExit("no camera for " + shot)

# ------------------------------------------------------------------ 카메라 키
CAMREC = {}


def key_camera(fn_):
    cd.dof.use_dof = True
    prev = None
    for fr in range(f0, f1 + 1):
        u = (fr - f0) / max(1, f1 - f0)
        _apply((fr - 1) / 30.0)
        p, tgt, roll, ln, fs, fp = SB.unpack(fn_(u))
        cam.location = p
        look.aim(cam, tgt, roll)
        if prev is not None:
            cam.rotation_euler.make_compatible(prev)
        prev = cam.rotation_euler.copy()
        cd.lens = ln
        cd.dof.focus_distance = max(0.05, (fp - p).length)
        cd.dof.aperture_fstop = fs
        for path in ("location", "rotation_euler"):
            cam.keyframe_insert(path, frame=fr)
        for path in ("lens", "dof.focus_distance", "dof.aperture_fstop"):
            cd.keyframe_insert(path, frame=fr)
        CAMREC[fr] = (p.copy(), (tgt - p).normalized(), fp.copy(), ln, fs)
    for ad in (cam.animation_data, cd.animation_data):
        act = ad.action if ad else None
        for fc in (act.fcurves if act is not None and hasattr(act, "fcurves") else []):
            for kp in fc.keyframe_points:
                kp.interpolation = "LINEAR"
    frs = sorted(CAMREC)
    dist = sum((CAMREC[a_][0] - CAMREC[b_][0]).length for a_, b_ in zip(frs, frs[1:]))
    rot = sum(math.degrees(CAMREC[a_][1].angle(CAMREC[b_][1], 0.0)) for a_, b_ in zip(frs, frs[1:]))
    os.makedirs(os.path.join(OUT, "camlog"), exist_ok=True)
    log = dict(shot=shot, dist_m=round(dist, 2), rot_deg=round(rot, 1), lens=[round(CAMREC[f][3], 1) for f in (frs[0], frs[len(frs) // 2], frs[-1])],
               fstop=[round(CAMREC[f][4], 1) for f in (frs[0], frs[-1])])
    json.dump(log, open(os.path.join(OUT, "camlog", f"{shot}.json"), "w", encoding="utf-8"), ensure_ascii=False)
    print("CAMLOG", json.dumps(log, ensure_ascii=False))


key_camera(fn)


def handler(scene, *_):
    _apply((scene.frame_current - 1 + scene.frame_subframe) / 30.0)


bpy.app.handlers.frame_change_pre.append(handler)

# ------------------------------------------------------------------ 검사 (SensBlox 기준: 관통은 엄격히 막고, 가장자리 전경 걸치기는 허용)
SUBJ = tuple(ENV.get("subj", ("Haru", "Found", "HUD", "Ans", "Score", "Photo", "Album", "Mem", "Q", "Count", "Minus", "Blink",
                               "Hand", "Pencil", "MathBook", "LensLabel", "TheoCarve", "Theo", "Teacher", "Mom", "Jun", "FloorG", "Buried")))
FG_ALLOW = ENV.get("fg_allow")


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
            if not hit or ob.name.startswith(("RoomFog", "HallFog", "HallHaze", "ClsHaze", "BedHaze", "KitHaze", "StairHaze", "Steam", "LensHaze", "GdnHaze", "HallDust", "ClsDust", "BedDust", "StairDust", "LensDust", "GoldDust", "ClsRain", "KitRain", "Petals", "LensGl")) or ob.name.startswith(SUBJ):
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
            if hit and not ob.name.startswith(("RoomFog", "HallFog", "HallHaze", "ClsHaze", "BedHaze", "KitHaze", "StairHaze", "Steam", "LensHaze", "GdnHaze", "HallDust", "ClsDust", "BedDust", "StairDust", "LensDust", "GoldDust", "ClsRain", "KitRain", "Petals", "LensGl")):
                bad.append((fr, ob.name, "IN" if nor.dot(d) > 0 else ("front" if d is fwdv else "near"), round((loc - c).length, 2)))
                break
    os.makedirs(os.path.join(OUT, "probe"), exist_ok=True)
    json.dump(bad, open(os.path.join(OUT, "probe", f"{shot}.json"), "w", encoding="utf-8"), ensure_ascii=False)
    print("PROBE", shot, len(bad), bad[:5])



# ------------------------------------------------------------------ 렌더
for o_ in bpy.data.objects:
    if o_.name.startswith("DeskHolo10"):
        o_.hide_render = True
    if PLACE == "memory" and o_.name == "TheoCarve":
        o_.hide_render = True
    if o_.type == "LIGHT":
        o_.visible_camera = False
        try:
            o_.visible_glossy = False
        except Exception:
            pass
FX.fix_glass()
FX.grade()
look.preset("CYCLES", "final", samples=smp, pct=pct, motion_blur=True)
sc.render.motion_blur_shutter = 0.35
sc.render.use_persistent_data = True
sc.cycles.volume_bounces = 1
sc.cycles.volume_step_rate = 3.0
sc.view_settings.exposure = EXPO[0]
sc.frame_start, sc.frame_end = f0, f1
if mode in ("still", "probe"):
    probe()
    cover_check([f0, (f0 + f1) // 2, f1])
    if mode == "probe":
        sys.exit(0)
FR_DIR = os.environ.get("FRAMES_DIR", os.path.join(OUT, "frames"))
os.makedirs(FR_DIR, exist_ok=True)
frames = [int(os.environ.get("STILL_F", (f0 + f1) // 2))] if mode == "still" else range(f0, f1 + 1)
for fr in frames:
    pth = (os.path.join(os.environ["STILL_DIR"], f"{shot}_{fr}.png") if "STILL_DIR" in os.environ else os.path.join(OUT, "stills", f"{shot}.png")) \
        if mode == "still" else os.path.join(FR_DIR, f"f{fr:04d}.png")
    if mode != "still" and os.path.exists(pth) and os.path.getsize(pth) > 50000:
        continue
    os.makedirs(os.path.dirname(pth), exist_ok=True)
    sc.frame_set(fr)
    sc.render.filepath = pth
    bpy.ops.render.render(write_still=True)
    print("FRAME", fr, flush=True)
print("DONE", shot)
