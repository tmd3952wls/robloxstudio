"""내 그림자가 따라오지 않는다 — 본편 (컷 65개). 컷마다 별도 블렌더 프로세스.
blender -b --factory-startup --python shadow_scene.py -- <컷> [still|frames|probe] [pct] [samples]
좌표: 캐릭터 yaw 0 = -y 를 봄, 90 = +x, 180 = +y, -90 = -x."""
import os, sys, json, math, random
D = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, D)
import sh_world as GW  # noqa: E402
import sh_fx as FX  # noqa: E402
import sh_sets as SS  # noqa: E402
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


MS = GW.MS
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



# ------------------------------------------------------------------ 그림자 전용 도우미
def wall_shadow(name, pos, yaw_deg, scale=1.25, emo=(("평온", 0.6),), extra=(), depth=0.035, face=True):
    """벽에 붙은 그림자 (납작한 검은 하루). 반환 (ch, tl, F) — F = 빛나는 얼굴 (눈·웃음·입)"""
    ch, tl = add(name, "그림자", pos, yaw_deg, emo=emo, scale=scale, extra=list(extra))
    SS.flatten(ch, depth)
    F = SS.shadow_face(ch) if face else None
    _apply(T0)
    ch.shead = ch.head.matrix_world.translation.copy() + Vector((0, 0, 0.2 * scale))
    return ch, tl, F


def face_keys(F, eyes=((0, 0.0),), grin=((0, 0.0),), talk=(), mouth_gap=0.0):
    """그림자 얼굴 키: eyes/grin = [(t, 0~1)] 크기 보간, talk = [(t0, t1)] 그 사이 입이 벌어졌다 닫힘"""
    def val(keys, t):
        if t <= keys[0][0]:
            return keys[0][1]
        for i in range(len(keys) - 1):
            if keys[i][0] <= t <= keys[i + 1][0]:
                return mixf(keys[i][1], keys[i + 1][1], smooth((t - keys[i][0]) / max(1e-6, keys[i + 1][0] - keys[i][0])))
        return keys[-1][1]
    def tick(t):
        e = val(list(eyes), t)
        for ob in F["eyes"]:
            ob.scale = (max(1e-4, e), 1, max(1e-4, e * (0.25 + 0.75 * e)))
            ob.hide_render = e < 0.02
        g = val(list(grin), t)
        speaking = any(a <= t <= b for a, b in talk)
        if speaking:
            m = 0.35 + 0.65 * abs(math.sin(t * 13.0))
            F["mouth"].scale = (1, 1, m)
            F["mouth"].hide_render = False
            F["grin"].hide_render = True
        else:
            F["mouth"].hide_render = True
            F["grin"].scale = (max(1e-4, 0.4 + 0.6 * g), 1, max(1e-4, g))
            F["grin"].hide_render = g < 0.02
    tickers.append(tick)


def alpha_keys(ch, keys):
    """하루가 옅어짐: [(t, 알파)]"""
    def tick(t):
        k = keys[0][1]
        for i in range(len(keys)):
            if t >= keys[i][0]:
                k = keys[i][1]
                if i + 1 < len(keys) and t < keys[i + 1][0]:
                    k = mixf(keys[i][1], keys[i + 1][1], smooth((t - keys[i][0]) / (keys[i + 1][0] - keys[i][0])))
        alpha_of(ch, max(0.02, k))
    tickers.append(tick)


def wave(side=1, t0=-1e9, t1=1e9, speed=7.0):
    """손 흔들기: 팔을 위로 들고 좌우로"""
    def f(c, t):
        if t0 <= t <= t1:
            k = smooth(ramp(t, t0, t0 + 0.3)) * (1 - smooth(ramp(t, t1 - 0.3, t1)))
            arm(c, side, -160 * k, 18 * k * math.sin(t * speed))
    return f


def clap(t0=-1e9, t1=1e9, ph=0.0):
    def f(c, t):
        if t0 <= t <= t1:
            s = math.sin(t * 15 + ph)
            for sd in (-1, 1):
                arm(c, sd, -75, -sd * (12 + 14 * s))
    return f


def raise_hand(side=1, t0=-1e9):
    def f(c, t):
        k = smooth(ramp(t, t0, t0 + 0.35))
        if k > 0:
            arm(c, side, -170 * k, 4 * k)
    return f


def q_mark(name, loc, t_on, size=0.32, rgb=(255, 230, 90)):
    m = GW.M(name + "_m", rgb, 0.4, emit=rgb, emit_str=5.0)
    ob = GW.text("?", size, m, name, loc, extrude=0.02)
    face_cam(ob)
    show(ob, t_on)
    return ob


def heart(name, loc, t_on, size=0.18, rgb=(255, 90, 130)):
    m = GW.M(name + "_m", rgb, 0.3, emit=rgb, emit_str=6.0)
    mb = MS.MB()
    s = size
    mb.box("h", (-s * 0.28, 0, s * 0.1), (s * 0.55, 0.03, s * 0.55), MS.roty(R_(45)))
    mb.box("h", (s * 0.28, 0, s * 0.1), (s * 0.55, 0.03, s * 0.55), MS.roty(R_(-45)))
    ob = mb.build(name, {"h": m}, bevel=s * 0.12)
    ob.location = loc
    face_cam(ob)
    show(ob, t_on)
    return ob


MS = GW.MS
INKC = (0.02, 0.02, 0.025)


def speech_text(body, loc, t_on, size=0.16, rgb=(255, 255, 255), name="Q"):
    m = GW.M(name + "_m", rgb, 0.4, emit=rgb, emit_str=4.0)
    ob = GW.text(body, size, m, name, loc, extrude=0.0)
    face_cam(ob)
    show(ob, t_on)
    return ob


def shards(name, center, t0, n=60, spread=2.2, seed=4):
    """검은 유리 조각: t0 에 바깥으로 튀어 나감"""
    rnd = random.Random(seed)
    mat = GW.M("ShardGlass", (8, 8, 12), 0.05, metal=0.3, coat=1.0)
    obs = []
    for k in range(n):
        mb = MS.MB()
        w = rnd.uniform(0.04, 0.12)
        mb.box("s", (0, 0, 0), (w, 0.01, w * rnd.uniform(1.0, 2.2)))
        ob = mb.build(f"{name}{k}", {"s": mat})
        d = Vector((rnd.uniform(-1, 1), rnd.uniform(-1, 1), rnd.uniform(-0.2, 1.0))).normalized() * rnd.uniform(0.4, 1.0) * spread
        p0 = Vector(center) + Vector((rnd.uniform(-0.25, 0.25), rnd.uniform(-0.15, 0.15), rnd.uniform(-0.6, 0.6)))
        spin = Vector((rnd.uniform(-9, 9), rnd.uniform(-9, 9), rnd.uniform(-9, 9)))
        def tick(t, ob=ob, d=d, p0=p0, spin=spin):
            u = max(0.0, t - t0)
            ob.hide_render = t < t0
            ob.location = p0 + d * (1 - math.exp(-u * 2.5)) * 1.3 + Vector((0, 0, -0.6 * u * u))
            ob.rotation_euler = (spin.x * u, spin.y * u, spin.z * u)
        tickers.append(tick)
        obs.append(ob)
    return obs


def cracks(ch, name, t0, rgb=(255, 250, 230)):
    """몸에 퍼지는 빛 금 (가짜 하루 앞면): t0 부터 길이가 자람"""
    em = GW.emit_mat(name + "_m", rgb, 14.0)
    rnd = random.Random(8)
    obs = []
    s = W.S * ch.root.scale[0]
    for k in range(26):
        mb = MS.MB()
        ln = rnd.uniform(0.15, 0.4)
        mb.box("c", (ln / 2, 0, 0), (ln, 0.004, 0.012))
        ob = mb.build(f"{name}{k}", {"c": em})
        part = [ch.torso, ch.head, ch.hip][k % 3]
        ob.parent = part if k % 3 != 2 else ch.torso
        ob.location = (rnd.uniform(-0.4, 0.4) * s * 2, -0.5 * s * 1.05 - 0.01, rnd.uniform(0.2, 1.8) * s)
        if k % 3 == 1:
            ob.location = (rnd.uniform(-0.45, 0.45) * 1.2 * s, -0.6 * s - 0.01, rnd.uniform(0.1, 1.1) * s)
        ob.rotation_euler = (0, rnd.uniform(0, math.pi), 0)
        tk = t0 + rnd.uniform(0, 0.8)
        def tick(t, ob=ob, tk=tk):
            g = smooth(ramp(t, tk, tk + 0.35))
            ob.scale = (max(1e-4, g), 1, 1)
            ob.hide_render = g < 0.02
        tickers.append(tick)
        obs.append(ob)
    return obs


def light_motes(name, src, dst_fn, t0, t1, n=160, rgb=(255, 240, 200), seed=2):
    """빛 입자가 src 에서 dst 로 쏟아짐"""
    rnd = random.Random(seed)
    em = GW.emit_mat(name + "_m", rgb, 20.0)
    for k in range(n):
        mb = MS.MB()
        r = rnd.uniform(0.012, 0.03)
        mb.box("p", (0, 0, 0), (r, r, r))
        ob = mb.build(f"{name}{k}", {"p": em})
        off = Vector((rnd.uniform(-1, 1), rnd.uniform(-1, 1), rnd.uniform(-1, 1))) * 0.6
        ph = rnd.uniform(0, 1)
        dur = rnd.uniform(0.9, 1.6)
        def tick(t, ob=ob, off=off, ph=ph, dur=dur):
            if t < t0 or t > t1:
                ob.hide_render = True
                return
            u = ((t - t0) / dur + ph) % 1.0
            D = dst_fn(t)
            P0 = Vector(src) + off * 3
            mid = (P0 + D) / 2 + Vector((0, 0, 1.2)) + off
            p = (1 - u) ** 2 * P0 + 2 * (1 - u) * u * mid + u * u * D
            ob.location = p
            ob.hide_render = False
        tickers.append(tick)


def fade_light(lt, keys):
    """빛 세기 키 [(t, energy)]"""
    def tick(t):
        e = keys[0][1]
        for i in range(len(keys)):
            if t >= keys[i][0]:
                e = keys[i][1]
                if i + 1 < len(keys) and t < keys[i + 1][0]:
                    e = mixf(keys[i][1], keys[i + 1][1], smooth((t - keys[i][0]) / (keys[i + 1][0] - keys[i][0])))
        lt.data.energy = e
    tickers.append(tick)


def emit_keys(mat, keys):
    bs = mat.node_tree.nodes.get("Principled BSDF")
    em = mat.node_tree.nodes.get("Emission")
    def tick(t):
        e = keys[0][1]
        for i in range(len(keys)):
            if t >= keys[i][0]:
                e = keys[i][1]
                if i + 1 < len(keys) and t < keys[i + 1][0]:
                    e = mixf(keys[i][1], keys[i + 1][1], smooth((t - keys[i][0]) / (keys[i + 1][0] - keys[i][0])))
        if bs is not None and "Emission Strength" in bs.inputs:
            bs.inputs["Emission Strength"].default_value = e
        if em is not None:
            em.inputs["Strength"].default_value = e
    tickers.append(tick)


def drop_objs(prefixes):
    for o in list(bpy.data.objects):
        if o.name.startswith(tuple(prefixes)):
            bpy.data.objects.remove(o, do_unlink=True)


# ------------------------------------------------------------------ 장소
RM = SS.ROOM
WX = SS.SHADOW_WALL_X


def build_place():
    if PLACE.startswith("bed"):
        mode = {"bed_morning": "morning", "bed_night": "night", "bed_peel": "peel", "bed_end": "end"}[PLACE]
        R = SS.haru_room(mode)
        if mode == "morning":
            look.world("qwantani_sunrise_puresky", strength=0.8, rot_deg=0)
            look.area("RoomFill", (1.0, 1.0, 3.0), (-2.0, -1.0, 0.5), 50, 3.0, (1.0, 0.92, 0.85))
            EXPO[0] = -0.7
        else:
            look.world("moonless_golf", strength=0.06)
            ENV["lamp"] = FX.spot("LampKey", tuple(R["lamp_pt"] + Vector((-0.3, -0.5, 0.75))), (WX, 1.8, 1.4), 2600, 70, 0.6, (1.0, 0.75, 0.45), 0.04)
            ENV["lamp_pt"] = look.point("LampGlow", tuple(R["lamp_pt"] + Vector((0, -0.1, 0.05))), 10, (1.0, 0.78, 0.5), 0.08)
            look.area("RoomFill", (1.5, -2.5, 2.9), (-1.0, 1.0, 0.5), 15, 3.0, (0.55, 0.65, 1.0))
            EXPO[0] = -0.1
        ENV["room"] = R
    elif PLACE == "auditorium":
        R = SS.auditorium()
        look.world("moonless_golf", strength=0.05)
        ENV["stage_spot"] = FX.spot("AudFollow", (0.0, -2.6, 2.6), tuple(SS.PODIUM + Vector((0, 0.3, 1.2))), 2.6e4, 14, 0.3, (1.0, 0.93, 0.82), 0.05)
        FX.spot("AudWashL", (-7.0, 6.0, 6.2), (-1.0, 12.0, 1.0), 1.2e4, 30, 0.5, (1.0, 0.55, 0.4))
        FX.spot("AudWashR", (7.0, 6.0, 6.2), (1.0, 12.0, 1.0), 1.2e4, 30, 0.5, (0.5, 0.6, 1.0))
        look.area("AudHouse", (0, 3.0, 6.6), (0, 3.0, 0), 400, 10.0, (1.0, 0.85, 0.7))
        EXPO[0] = 0.2
        ENV["aud"] = R
    elif PLACE == "classroom":
        R = GW.classroom()
        FX.dress_classroom("day")
        FX.dress_classroom2("day")
        drop_objs(["TheoCarve"])
        for o in bpy.data.objects:
            if o.name == "Cls_boardT1":
                o.data.body = "POP QUIZ"
            elif o.name == "Cls_boardT2":
                o.data.body = "12 x 12 = ?     WHO WAS THE FIRST KING?"
        look.world("qwantani_mid_morning_puresky", strength=1.0, rot_deg=90)
        ENV["cls"] = R
    elif PLACE in ("hall_sunset", "hall_lights"):
        R = GW.hallway("day")
        drop_objs(["Hall_LF"])
        FX.dress_hall("day")
        FX.dress_hall2("day")
        if PLACE == "hall_sunset":
            look.world("qwantani_sunrise_puresky", strength=0.9, rot_deg=200)
            FX.dim("Hall_lamp", 0.15)
            for k in range(-4, 5):
                FX.spot(f"Sunset{k}", (k * 3.0 - 6.0, -14.0, 2.4), (k * 3.0 + 1.5, 2.4, 0.6), 2.2e4, 8, 0.15, (1.0, 0.55, 0.28))
            EXPO[0] = -0.2
        else:
            look.world("qwantani_mid_morning_puresky", strength=0.8)
            ENV["ceil_spots"] = [FX.spot(f"CeilSpot{k}", (k * 3.0, 0.0, 3.3), (k * 3.0, 0.0, 0.0), 2600, 50, 0.3, (1.0, 0.97, 0.9))
                                 for k in range(-4, 5)]
            EXPO[0] = -0.8
        ENV["hall"] = R
    elif PLACE == "kitchen":
        R = GW.kitchen()
        FX.dress_kitchen()
        drop_objs(["KitRain"])
        look.world("qwantani_sunrise_puresky", strength=1.0)
        look.area("KSun", (5.0, -3.0, 3.0), (0, 0.6, 0.8), 600, 3.0, (1.0, 0.85, 0.65))
        look.point("Pendant", (0, 0.6, 1.75), 60, (1.0, 0.8, 0.55), 0.15)
        EXPO[0] = 0.5
        ENV["kit"] = R
    elif PLACE == "bath":
        R = FX.bathroom()
        look.world("moonless_golf", strength=0.05)
        look.area("BathTop", (0, 0.5, 2.9), (0, 1.0, 0), 60, 2.0, (1.0, 0.95, 0.9))
        EXPO[0] = -0.3
        ENV["bath_back"] = FX.spot("BathBack", (0.0, 2.4, 2.6), (0.6, -3.0, 1.2), 1800, 40, 0.4, (1.0, 0.9, 0.8), 0.05)
        FX.haze((-3, -3, 0), (3, 2.6, 3), density=0.003, color=(1.0, 1.0, 1.0), name="Steam")
        ENV["bath"] = R
    elif PLACE == "school_front":
        ENV["front"] = SS.school_front()
        look.world("qwantani_mid_morning_puresky", strength=1.1, rot_deg=30)
        look.sun(elev_deg=30, azim_deg=135, energy=4.0, color=(1.0, 0.93, 0.82))
        EXPO[0] = -0.2
    elif PLACE in ("festival", "booth", "stage_blaze", "stage_speech"):
        mode = {"festival": "night", "booth": "night", "stage_blaze": "blaze", "stage_speech": "speech"}[PLACE]
        R = SS.festival(mode)
        look.world("moonless_golf", strength=0.08)
        if mode == "blaze":
            ENV["spots"] = SS.festival_spots(R, energy=2.2e4, every=2)
        elif mode == "speech":
            FX.spot("WarmFollow", (0.0, -4.0, 3.6), tuple(SS.FSTAGE + Vector((0, 0, 1.0))), 2.4e4, 10, 0.3, (1.0, 0.82, 0.6), 0.05)
            FX.spot("WarmWashL", (-6.0, 7.0, 6.8), (-1.0, 10.5, 1.3), 1.2e4, 30, 0.5, (1.0, 0.5, 0.6))
            FX.spot("WarmWashR", (6.0, 7.0, 6.8), (1.0, 10.5, 1.3), 1.2e4, 30, 0.5, (0.6, 0.6, 1.0))
        else:
            look.point("StageWork", (0.0, 11.5, 8.2), 900, (0.5, 0.6, 1.0), 0.5)
            look.area("TrussFill", (0.0, 2.0, 2.0), (0.0, 8.2, 6.7), 250, 4.0, (0.6, 0.65, 1.0))
            look.point("LadderLamp", tuple(SS.FEST["booth"] + Vector((3.2, 1.6, 0.8))), 120, (1.0, 0.75, 0.5), 0.1)
        if PLACE == "booth":
            look.point("BoothLamp", tuple(SS.FEST["booth"] + Vector((-1.2, -0.6, 2.2))), 40, (1.0, 0.7, 0.45), 0.1)
        look.area("CrowdFill", (0, -2.0, 6.0), (0, 4.0, 0.0), 300, 8.0, (0.7, 0.6, 1.0))
        EXPO[0] = 0.2
        ENV["fest"] = R


build_place()

# ------------------------------------------------------------------ 공통 배치
STUD = ["학생A", "학생B", "학생C", "학생D"]
fn = None
K = shot
R_ROOM = ENV.get("room")
HAPP = None

# ================================================================== A. 아침 방 (s01~s07)
if PLACE == "bed_morning":
    HP = V3(-1.6, -2.55, 0)                     # 거울 앞 (거울을 봄 = yaw 0)
    SH_P = V3(WX + 0.02, -2.86, 0)              # 서벽 그림자 (방을 봄 = yaw 90)
    waving = shot in ("s04", "s05")
    hx = [wave(1, L(4) + 0.2, LE(5) + 0.2)] if waving else []
    emo_h = {"s01": (("평온", 0.6),), "s02": (("평온", 0.6),), "s03": ((0, "기쁨", 0.6),), "s04": (("기쁨", 0.7),),
             "s05": ((0, "기쁨", 0.6), (Wt(5, "But") + 0.2, "의심", 0.8)), "s06": (("의심", 0.9),), "s07": ((0, "의심", 0.8), (Wt(7, "smiled"), "놀람", 1.0))}[shot]
    yaw_h = {"s03": 60, "s06": -90, "s07": -90}.get(shot, 0)
    ht = [head_turn([(T0, 0), (T0 + 0.8, -70)])] if shot == "s05" else []
    if shot in ("s01", "s02"):
        hx = hx + [walk([(T0 if shot == "s01" else L(1), 1.2, 0.6, -150), (LE(2), HP.x, HP.y + 0.3, -170)])]
    h, tl = add("Haru", "하루", (HP.x, HP.y, 0), yaw_h, emo=emo_h, extra=hx + ht)
    SS.no_shadow(h)
    shx = [] if not waving else []
    sh, stl, F = wall_shadow("Shd", (SH_P.x, SH_P.y, 0), 90, scale=1.15)
    ey = {"s01": [(T0, 0.0), (Wt(1, "stops") - 0.1, 0.0), (Wt(1, "stops") + 0.2, 1.0)], "s02": [(0, 1.0)],
          "s03": [(0, 0.0)], "s04": [(0, 0.0)], "s05": [(0, 0.0)], "s06": [(T0, 0.0), (T0 + 0.6, 1.0)], "s07": [(0, 1.0)]}[shot]
    gr = [(T0, 0.0), (Wt(7, "smiled") - 0.1, 0.0), (Wt(7, "smiled") + 0.5, 1.0)] if shot == "s07" else         ([(T0, 0.0), (Wt(2, "you") - 0.15, 0.0), (Wt(2, "you") + 0.3, 1.0)] if shot == "s02" else [(0, 0.0)])
    face_keys(F, eyes=ey, grin=gr)
    hd = head_now(h)
    SHEAD = sh.shead
    if shot == "s01":
        fn = SB.sequence([(T0, SB.spline_path([V3(2.4, 2.8, 0.45), V3(0.7, 1.7, 0.8), V3(-1.3, 0.4, 1.3)], [SHEAD + V3(0, 0, -1.0), SHEAD + V3(0, 0, -0.4), SHEAD],
                                              lens=(16, 24), fstop=4.0, ease=SB.glide))], T0, DUR)
    elif shot == "s02":
        fn = SB.sequence([(T0, SB.spline_path([SHEAD + V3(2.2, 0.9, -0.2), SHEAD + V3(1.2, 0.45, -0.1)], [SHEAD, SHEAD], lens=(32, 42), fstop=2.8))], T0, DUR)
    elif shot == "s03":
        fn = SB.sequence([(T0, SB.sb_arc_orbit(lambda t: V3(HP.x, HP.y, 0), 2.4, 2.0, 70, 10, 1.3, 1.5, head_dz=1.35, lens=(26, 30), fstop=3.2, face_az=-30))], T0, DUR)
    elif shot == "s04":
        M_ = SS.MIRROR
        fn = SB.sequence([(T0, SB.spline_path([lambda t: hd(t) + V3(-0.75, 1.35, 0.3), lambda t: hd(t) + V3(-0.6, 1.05, 0.25)],
                                              [V3(M_.x - 0.1, M_.y, 1.45), V3(M_.x - 0.1, M_.y, 1.45)], lens=(32, 40), fstop=2.8, focus=lambda t: hd(t) + V3(0, -1.1, 0)))], T0, DUR)
    elif shot == "s05":
        fn = SB.sequence([(T0, SB.spline_path([V3(1.6, 0.6, 1.6), V3(1.0, 0.0, 1.5)], [V3(-2.6, -3.0, 1.2), V3(-2.8, -3.0, 1.2)], lens=(18, 20), fstop=6.3))], T0, DUR)
    elif shot == "s06":
        fn = SB.sequence([(T0, SB.spline_path([lambda t: hd(t) + V3(0.5, 0.75, 0.1), lambda t: hd(t) + V3(0.35, 0.5, 0.08)],
                                              [SHEAD + V3(0, 0, -0.3), SHEAD], lens=(28, 34), fstop=3.2))], T0, DUR)
    elif shot == "s07":
        fn = SB.sequence([(T0, SB.sb_snap_ecu(SHEAD + V3(0, 0, -0.05), (1, 0, 0), d0=2.4, d1=1.1, lens=(35, 55), fstop=2.4, dz=0.0))], T0, DUR)

# ================================================================== B. 강당 (s08~s12)
elif PLACE == "auditorium":
    P = SS.PODIUM
    HP = V3(P.x, P.y + 0.45, SS.STAGE_Z)
    SH_P = V3(0.0, SS.BACKDROP_Y - 0.04, SS.STAGE_Z)
    shake = [tremble(4.0, 26.0)] if shot in ("s09", "s10") else []
    hands = [arm_keys(1, [(T0, -55, 6), (TE, -55, 6)]), arm_keys(-1, [(T0, -55, -6), (TE, -55, -6)])] if shot in ("s09", "s10", "s11") else []
    emo_h = {"s08": (("당황", 0.7),), "s09": (("공포", 0.8),), "s10": (("공포", 0.9),), "s11": ((0, "놀람", 0.8), (L(11) + 1.2, "기쁨", 0.5)),
             "s12": (("기쁨", 0.9),)}[shot]
    h, tl = add("Haru", "하루", (HP.x, HP.y, HP.z), 0, emo=emo_h, extra=hands + shake)
    SS.no_shadow(h)
    step = 0.0
    def sh_move(c, t):
        if shot == "s10":
            k = smooth(ramp(t, L(10) + 0.4, L(10) + 1.6))
            c.root.location.x = SH_P.x + 0.5 * k
            c.root.scale = (1.35 + 0.25 * k, c.root.scale[1], 1.35 + 0.25 * k)
        elif shot in ("s11", "s12"):
            c.root.location.x = SH_P.x + 0.5
            c.root.scale = (1.6, c.root.scale[1], 1.6)
        if shot in ("s11", "s12"):
            arm(c, 1, -120 + 25 * math.sin(t * 3.0), 20)
            arm(c, -1, -60, -10)
    sh, stl, F = wall_shadow("Shd", (SH_P.x, SH_P.y, SH_P.z), 0, scale=1.35, extra=[sh_move])
    sh.root.rotation_euler.z = R_(0)
    face_keys(F, eyes=[(0, 0.0), (L(10) + 0.3, 0.0), (L(10) + 0.8, 1.0)] if shot == "s10" else ([(0, 1.0)] if shot in ("s11", "s12") else [(0, 0.0)]),
              grin=[(0, 0.0)] if shot != "s12" else [(0, 1.0)],
              talk=[(L(11) + 0.3, LE(11))] if shot == "s11" else [])
    if shot == "s11":
        def htalk(c, t):
            pass
    seats = ENV["aud"]["seats"]
    rnd = random.Random(3)
    for i, sp in enumerate(seats):
        if rnd.random() < 0.45:
            continue
        ex = [sit(0.48)]
        if shot == "s12":
            ex.append(clap(L(12), TE, ph=i))
        add(f"Au{i}", STUD[i % 4], (sp.x, sp.y + 0.05, 0), 180, emo=(("기쁨", 0.6),) if shot == "s12" else (("평온", 0.5),), extra=ex)
    if shot == "s12":
        add("Teacher", "선생님", (5.2, 10.6, SS.STAGE_Z), -60, emo=(("기쁨", 0.9),), extra=[clap(L(12), TE)])
        tr = GW.M("Trophy", (240, 190, 60), 0.15, metal=1.0)
        speech_text("BEST SPEECH!", (0.0, P.y - 0.6, SS.STAGE_Z + 2.6), Wt(12, "best"), size=0.32, rgb=(255, 214, 100), name="Q_best")
    hd = head_now(h)
    SHEAD = lambda t: V3(sh.root.location.x, SH_P.y, SH_P.z + 1.6 * 1.45 + 0.1)
    if shot == "s08":
        fn = SB.sequence([(T0, SB.sb_sym_reveal(V3(0, 11.0, 0), (0, 1, 0), 13.2, 7.0, 3.6, 2.6, 2.2, lens=(16, 20), fstop=6.3))], T0, DUR)
    elif shot == "s09":
        fn = SB.sequence([(T0, SB.spline_path([lambda t: hd(t) + V3(1.2, -0.9, -0.1), lambda t: hd(t) + V3(0.85, -0.65, -0.05)],
                                              [lambda t: hd(t) + V3(0, -0.2, -0.45), lambda t: hd(t) + V3(0, -0.1, -0.25)], lens=(36, 44), fstop=2.4))], T0, DUR)
    elif shot == "s10":
        fn = SB.sequence([(T0, SB.spline_path([V3(3.2, 8.2, 2.0), V3(2.4, 8.9, 2.1)], [V3(0.3, 14.0, 2.6), V3(0.5, 14.0, 2.8)], lens=(20, 24), fstop=5.6))], T0, DUR)
    elif shot == "s11":
        fn = SB.sequence([(T0, SB.spline_path([V3(-1.6, 9.2, 1.5), V3(-1.2, 9.6, 1.6)], [lambda t: hd(t) + V3(0.4, 1.5, 0.4), lambda t: hd(t) + V3(0.4, 1.8, 0.6)],
                                              lens=(22, 26), fstop=5.6, focus=hd))], T0, DUR)
    elif shot == "s12":
        fn = SB.sequence([(T0, SB.spline_path([V3(-5.0, 6.2, 2.2), V3(-2.5, 5.0, 2.6), V3(0.8, 4.6, 2.9)], [V3(0, 10.5, 1.6), V3(0, 10.8, 2.0), V3(0.2, 11.0, 2.4)],
                                              lens=(18, 22), fstop=6.3))], T0, DUR)

# ================================================================== C. 밤 침대 (s13~s15)
elif PLACE == "bed_night":
    HP = V3(-0.6, 2.85, 0.0)
    SH_P = V3(WX + 0.02, 2.5, 0)
    h, tl = add("Haru", "하루", (HP.x, HP.y, 0), -90, emo={"s13": (("안도", 0.7),), "s14": ((0, "안도", 0.5), (L(14) + 0.8, "놀람", 0.6)),
                                                          "s15": ((0, "의심", 0.5), (L(15) + 0.3, "기쁨", 0.6))}[shot],
                extra=[sit(0.56, -80)] + ([lambda c, t: setattr(c.neck.rotation_euler, "x", R_(14 * abs(math.sin((t - L(15)) * 6.0))) if t > L(15) else 0)] if shot == "s15" else []))
    SS.no_shadow(h)
    def lean(c, t):
        if shot == "s14":
            k = smooth(ramp(t, L(14), L(14) + 1.2))
            c.hip.rotation_euler.x = R_(-25 * k)
            arm(c, 1, -40 * k, 30 * k)
    sh, stl, F = wall_shadow("Shd", (SH_P.x, SH_P.y, 0), 90, scale=1.6, extra=[lean])
    face_keys(F, eyes=[(0, 1.0)] if shot != "s13" else [(T0, 0.0), (LE(13) - 0.4, 1.0)],
              grin=[(0, 0.6)] if shot == "s15" else [(0, 0.0)], talk=[(Wt(14, "Let") - 0.05, LE(14))] if shot == "s14" else [])
    hd = head_now(h)
    SHEAD = sh.shead
    if shot == "s13":
        fn = SB.sequence([(T0, SB.spline_path([V3(1.6, 0.4, 1.4), V3(0.9, 0.9, 1.35)], [V3(-2.0, 2.7, 1.3), V3(-2.4, 2.6, 1.5)], lens=(18, 22), fstop=5.6))], T0, DUR)
    elif shot == "s14":
        fn = SB.sequence([(T0, SB.spline_path([lambda t: hd(t) + V3(0.6, -0.55, 0.15), lambda t: hd(t) + V3(0.4, -0.35, 0.12)],
                                              [SHEAD + V3(0, 0, -0.4), SHEAD + V3(0, 0, -0.2)], lens=(28, 34), fstop=3.2))], T0, DUR)
    elif shot == "s15":
        fn = SB.sequence([(T0, SB.sb_snap_ecu(lambda t: hd(t), (-1, -0.35, 0), d0=1.4, d1=0.95, lens=(36, 46), fstop=2.4, ease=SB.glide))], T0, DUR)

# ================================================================== D. 교실 (s16~s18)
elif PLACE == "classroom":
    HD = (-3.9, 2.8)
    MD = (-1.3, 2.8)
    SH_P = V3(GW.CLASS["x0"] + 0.02, 2.9, 0)
    for i, (xx, yy) in enumerate([(x, y) for y in GW.ROWS_Y for x in GW.COLS_X]):
        if (xx, yy) in (HD, MD) or i in (2, 13):
            continue
        ex = [sit(GW.SEAT_Z)]
        if shot != "s16":
            ex.append(head_turn([(T0, 0), (T0 + 0.6, -50 if xx > -3 else 40)]))
        add(f"St{i}", STUD[i % 4], (xx, yy + 0.62, 0), 0, emo=(("놀람", 0.5),) if shot == "s16" else (("기쁨", 0.4),), extra=ex)
    hx = [raise_hand(-1, L(16) + 0.2)] if shot == "s16" else ([head_turn([(T0, 0), (T0 + 0.5, 70)])] if shot in ("s17", "s18") else [])
    h, tl = add("Haru", "하루", (HD[0], HD[1] + 0.62, 0), 0, emo=(("기쁨", 0.7),) if shot != "s17" else (("당황", 0.5),), extra=[sit(GW.SEAT_Z)] + hx)
    SS.no_shadow(h)
    mn_x = [head_turn([(T0, 0), (T0 + 0.4, -70)])] if shot in ("s17", "s18") else []
    if shot == "s18":
        mn_x.append(lambda c, t: setattr(c.neck.rotation_euler, "x", R_(12 * abs(math.sin((t - L(18)) * 7))) if t > L(18) else 0))
    mn, mtl = add("Mina", "미나", (MD[0], MD[1] + 0.62, 0), 0, emo=(("기쁨", 0.9),) if shot == "s18" else (("놀람", 0.6),), extra=[sit(GW.SEAT_Z)] + mn_x)
    def sh_pose(c, t):
        if shot == "s16":
            arm(c, -1, -170 * smooth(ramp(t, L(16), L(16) + 0.3)), 4)
        elif shot == "s17":
            c.hip.rotation_euler.x = R_(-15)
            arm(c, 1, -90, 30)
    sh, stl, F = wall_shadow("Shd", (SH_P.x, SH_P.y, 0), 90, scale=1.45, extra=[sh_pose])
    face_keys(F, eyes=[(0, 1.0)], grin=[(0, 0.7)], talk=[(L(17), LE(17))] if shot == "s17" else [(L(16) + 0.4, LE(16))] if shot == "s16" else [])
    hd = head_now(h)
    md = head_now(mn)
    if shot == "s16":
        speech_text("144!", (HD[0] + 0.3, HD[1] + 0.2, 2.25), Wt(16, "question"), size=0.22, rgb=(255, 220, 90), name="Q_144")
        fn = SB.sequence([(T0, SB.spline_path([V3(-2.0, 0.8, 1.75), V3(-2.4, 1.2, 1.65)], [V3(-4.4, 3.3, 1.4), V3(-4.5, 3.3, 1.6)], lens=(18, 22), fstop=5.6))], T0, DUR)
    elif shot == "s17":
        speech_text("FESTIVAL WITH ME?", (MD[0] - 0.1, MD[1] + 0.62, 1.86), Wt(17, "festival"), size=0.07, rgb=(255, 255, 255), name="Q_fest")
        fn = SB.sequence([(T0, SB.sb_ots_push(lambda t: hd(t), lambda t: md(t), side=-1, d0=1.0, d1=0.7, lens=(34, 42), fstop=2.6))], T0, DUR)
    elif shot == "s18":
        heart("Heart1", (MD[0] - 0.1, MD[1] + 0.62 + 0.38, 1.62), Wt(18, "yes"), size=0.12)
        heart("Heart2", (MD[0] - 0.1, MD[1] + 0.62 - 0.38, 1.55), Wt(18, "yes") + 0.15, size=0.09)
        heart("Heart3", (MD[0] - 0.15, MD[1] + 0.62 + 0.3, 1.38), Wt(18, "yes") + 0.25, size=0.08)
        fn = SB.sequence([(T0, SB.sb_snap_ecu(lambda t: md(t), (-1, -0.45, 0), d0=1.7, d1=1.15, lens=(34, 42), fstop=2.4, ease=SB.glide))], T0, DUR)

# ================================================================== E. 노을 복도 (s19~s21)
elif PLACE == "hall_sunset":
    HX0, HX1 = -6.0, 2.0
    def hp(t):
        return V3(mixf(HX0, HX1, ramp(t, L(19), LE(21))), 0.2, 0)
    h, tl = add("Haru", "하루", (HX0, 0.2, 0), 90, emo={"s19": (("기쁨", 0.8),), "s20": (("평온", 0.6),), "s21": ((0, "의심", 0.6), (L(21) + 0.4, "공포", 0.6))}[shot],
                extra=[walk([(L(19), HX0, 0.2, 90), (LE(21), HX1, 0.2, 90)])] + ([arm_keys(1, [(T0, -20, 5), (T0 + 0.6, -80, 20)])] if shot == "s21" else []))
    alpha_keys(h, [(L(20), 1.0), (LE(21), 0.55)])
    if shot == "s20":
        SS.no_shadow(h)
        def lie(c, t):
            p = hp(t)
            c.root.location = V3(p.x, p.y + 0.05, 0.004)
            k = smooth(ramp(t, T0, TE))
            c.root.rotation_euler = (R_(-90), 0, 0)
            c.root.scale = (1.1, 0.035, 1.1 * mixf(1.1, 1.5, k))
            ph = t * 7.5
            for sd in (-1, 1):
                c.legs[sd].rotation_euler = (R_(25 * math.sin(ph + (0 if sd > 0 else math.pi))), 0, 0)
        fs, ftl2 = add("Shd", "그림자", (HX0, 0.2, 0), 180, extra=[lie])
        SS.no_shadow(fs)
        fs.face.ob.hide_render = True
        alpha_keys(fs, [(T0, 0.6), (TE, 1.0)])
    for i, (x, y, yw) in enumerate(((-3.0, 1.6, 200), (-1.0, -1.4, -20), (1.0, 1.7, 180), (3.0, -1.3, 0), (5.0, 1.5, 170), (-4.5, -1.5, 30)) if shot == "s19" else ()):
        add(f"Bg{i}", STUD[i % 4], (x, y, 0), yw + (-90 if x > 0 else 90) * 0.5, emo=(("기쁨", 0.8),), extra=[wave(1 if i % 2 else -1, T0, TE)] if shot == "s19" else [])
        if shot == "s19" and i < 3:
            speech_text("HI HARU!", [(-4.2, 1.3, 1.9), (-3.4, -1.1, 2.0), (-2.6, 1.0, 1.8)][i], T0 + 0.3 + 0.25 * i, size=0.12, rgb=(255, 230, 120), name=f"Hi{i}")
    hd = head_now(h)
    if shot == "s19":
        fn = SB.sequence([(T0, SB.sb_low_skim([lambda t: hp(t) + V3(3.6, -0.9, 0), lambda t: hp(t) + V3(2.6, -0.7, 0)], [lambda t: hd(t), lambda t: hd(t)],
                                              z_offset=0.5, lens=(18, 22), fstop=5.6))], T0, DUR)
    elif shot == "s20":
        fn = SB.sequence([(T0, SB.spline_path([lambda t: hp(t) + V3(1.6, -1.7, 1.3), lambda t: hp(t) + V3(1.2, -1.5, 1.6)],
                                              [lambda t: hp(t) + V3(-0.2, 1.0, 0.3), lambda t: hp(t) + V3(-0.2, 1.2, 0.2)], lens=(18, 20), fstop=5.6))], T0, DUR)
    elif shot == "s21":
        fn = SB.sequence([(T0, SB.spline_path([lambda t: hd(t) + V3(0.9, -0.6, -0.1), lambda t: hd(t) + V3(0.6, -0.4, -0.1)],
                                              [lambda t: hd(t) + V3(0, 0, -0.35), lambda t: hd(t) + V3(0, 0, -0.25)], lens=(32, 40), fstop=2.6))], T0, DUR)

# ================================================================== F. 아침 부엌 (s22~s24)
elif PLACE == "kitchen":
    S0 = ENV["kit"]["haru_seat"]
    MP = V3(1.0, 0.1, 0)
    h_ex = [sit(S0.z)] if shot == "s22" else [wave(1, L(24), TE, 9.0), wave(-1, L(24) + 0.1, TE, 8.0)]
    hpos = (S0.x, S0.y, 0) if shot == "s22" else (MP.x - 0.75, MP.y + 0.05, 0)
    hyaw = 90
    h, tl = add("Haru", "하루", hpos, hyaw, emo=(("평온", 0.6),) if shot == "s22" else (("당황", 0.9),), extra=h_ex)
    alpha_keys(h, [(0, 0.5)])
    m_ex = [head_turn([(T0, 0), (T0 + 1.0, 30)])] if shot == "s23" else []
    mom, mtl = add("Mom", "엄마하루", (MP.x, MP.y, 0), -90 if shot != "s23" else -120, emo=(("의심", 0.7),), extra=m_ex + ([arm_keys(1, [(T0, -50, 10), (TE, -50, 10)])]))
    if shot == "s23":
        q_mark("Q_mom", (MP.x, MP.y, 1.82), L(23) + 0.2, size=0.2)
    hd = head_now(h)
    mdh = head_now(mom)
    if shot == "s22":
        fn = SB.sequence([(T0, SB.spline_path([V3(-0.6, -3.2, 1.5), V3(0.1, -2.7, 1.45)], [V3(0.25, 0.0, 1.0), V3(0.3, 0.0, 1.05)], lens=(20, 24), fstop=5.6))], T0, DUR)
    elif shot == "s23":
        fn = SB.sequence([(T0, SB.sb_snap_ecu(lambda t: mdh(t) + V3(0, 0, 0.12), (-0.8, -0.6, 0), d0=2.0, d1=1.5, lens=(30, 38), fstop=2.6, ease=SB.glide))], T0, DUR)
    elif shot == "s24":
        fn = SB.sequence([(T0, SB.spline_path([V3(-0.2, -1.8, 1.45), V3(-0.1, -1.4, 1.4)], [lambda t: (hd(t) + mdh(t)) / 2, lambda t: (hd(t) + mdh(t)) / 2],
                                              lens=(24, 28), fstop=4.0))], T0, DUR)

# ================================================================== G. 욕실 (s25~s29)
elif PLACE == "bath":
    ST = ENV["bath"]["stand"]
    MIR = ENV["bath"]["mirror"]
    SH_P = V3(0.9, -2.98, 0)
    if shot == "s25":
        h, tl = add("Haru", "하루", (0.3, -2.2, 0), 180, emo=(("공포", 0.8),), extra=[walk([(T0, 0.3, -2.2, 170), (TE, ST.x, ST.y, 180)], run=True)])
    else:
        h, tl = add("Haru", "하루", (ST.x, ST.y, 0), 180, emo={"s26": (("공포", 0.9),), "s27": (("공포", 1.0),), "s28": (("공포", 1.0),), "s29": (("울음", 0.8),)}[shot],
                    extra=[arm_keys(1, [(T0, -20, 5), (T0 + 0.5, -95, 25)]), arm_keys(-1, [(T0, -20, -5), (T0 + 0.5, -95, -25)])] if shot == "s26" else [])
    alpha_keys(h, [(L(25), 0.5), (LE(26), 0.32), (LE(29), 0.25)])
    SS.no_shadow(h)
    sh, stl, F = wall_shadow("Shd", (SH_P.x, SH_P.y, 0), 180, scale=1.3)
    face_keys(F, eyes=[(0, 0.0)] if shot == "s25" else [(0, 1.0)], grin=[(0, 0.0), (L(27) + 0.4, 1.0)] if shot == "s27" else ([(0, 0.0)] if shot in ("s25", "s26") else [(0, 1.0)]),
              talk=[(L(28), LE(28))] if shot == "s28" else ([(L(29), LE(29) - 0.3)] if shot == "s29" else []))
    hd = head_now(h)
    SHEAD = sh.shead
    if shot == "s25":
        fn = SB.sequence([(T0, SB.spline_path([V3(-1.6, 1.2, 1.7), V3(-1.2, 0.8, 1.6)], [lambda t: hd(t) + V3(0, 0.5, -0.2), lambda t: hd(t) + V3(0, 0.4, -0.1)], lens=(18, 22), fstop=5.6))], T0, DUR)
    elif shot == "s26":
        fn = SB.sequence([(T0, SB.spline_path([lambda t: hd(t) + V3(0.35, -0.75, 0.12), lambda t: hd(t) + V3(0.22, -0.48, 0.08)],
                                              [V3(MIR.x + 0.1, MIR.y, 1.55), V3(MIR.x + 0.08, MIR.y, 1.55)], lens=(34, 42), fstop=2.6, focus=lambda t: hd(t) + V3(0, 2.2, 0)))], T0, DUR)
    elif shot == "s27":
        fn = SB.sequence([(T0, SB.spline_path([V3(-1.9, 1.9, 1.7), V3(-1.5, 1.6, 1.65)], [SHEAD + V3(-0.3, 0, -0.5), SHEAD + V3(-0.1, 0, -0.3)], lens=(20, 26), fstop=4.0))], T0, DUR)
    elif shot == "s28":
        fn = SB.sequence([(T0, SB.spline_path([SHEAD + V3(-0.3, 2.0, 0.0), SHEAD + V3(-0.15, 1.2, 0.0)], [SHEAD, SHEAD], lens=(35, 45), fstop=2.6))], T0, DUR)
    elif shot == "s29":
        fn = SB.sequence([(T0, SB.sb_snap_ecu(SHEAD + V3(0, 0, -0.05), (0, 1, 0), d0=2.2, d1=1.35, roll=(0, 10), lens=(36, 50), fstop=2.2, ease=SB.crash))], T0, DUR)

# ================================================================== H. 밤 방: 그림자가 벽에서 나옴 (s30~s34)
elif PLACE == "bed_peel":
    HP = V3(0.6, 0.2, 0)
    SH0 = V3(WX + 0.02, 0.6, 0)
    SH1 = V3(WX + 1.3, 0.4, 0)
    if shot in ("s30", "s31"):
        def peel(c, t):
            k = smooth(ramp(t, L(30) + 0.3, LE(30))) if shot == "s30" else 1.0
            c.root.location.x = mixf(SH0.x, SH1.x, k)
            c.root.location.y = mixf(SH0.y, SH1.y, k)
            sc_ = 1.3
            c.root.scale = (sc_, sc_ * mixf(0.035, 1.0, k), sc_)
            c.hip.rotation_euler.x = R_(mixf(-18, 0, k)) if shot == "s30" else 0
        sh, stl, F = wall_shadow("Shd", (SH0.x, SH0.y, 0), 90, scale=1.3, extra=[peel])
        face_keys(F, eyes=[(0, 1.0)], grin=[(0, 1.0)])
        def sh_head(t):
            _apply(t)
            return sh.head.matrix_world.translation.copy() + V3(0, 0, 0.26)
    h, tl = add("Haru", "하루", (HP.x, HP.y, 0), -90 if shot != "s33" else -150, emo=(("공포", 1.0),),
                extra=[tremble(3.0, 20.0)] + ([arm_keys(1, [(T0, -30, 10), (T0 + 0.3, -100, 30)]), arm_keys(-1, [(T0, -30, -10), (T0 + 0.3, -100, -30)])] if shot == "s34" else []))
    alpha_keys(h, [(0, 0.45 if shot == "s34" else 0.3)])
    door = ENV["room"]["door"]
    if shot in ("s32", "s33"):
        FP0 = V3(SH1.x, SH1.y, 0)
        DP = V3(SS.DOOR["x"], RM["y0"] - 1.2, 0)
        if shot == "s32":
            pts = [(T0, FP0.x, FP0.y, 90), (TE, FP0.x + 0.2, FP0.y, 90)]
        else:
            pts = [(T0, FP0.x + 0.2, FP0.y, 120), (T0 + 0.4, 0.6, -2.0, 150), (TE - 0.3, DP.x, RM["y0"] + 0.1, 180 - 180), (TE, DP.x, RM["y0"] - 0.6, 0)]
            pts = [(T0, FP0.x + 0.2, FP0.y, 110), (T0 + 0.6, 0.8, -2.6, 120), (TE, SS.DOOR["x"], RM["y0"] - 0.9, 180)]
            pts = [(a, b, c, (d if i < 2 else 0)) for i, (a, b, c, d) in enumerate(pts)]
        fk, ftl = add("Fake", "가짜하루", (FP0.x, FP0.y, 0), 90, emo=(("평온", 0.5),), scale=1.3, extra=[walk(pts)])
        fk.face.ob.hide_render = True
        Ff = SS.shadow_face(fk)
        face_keys(Ff, eyes=[(0, 1.0)], grin=[(0, 1.0)])
        if shot == "s33":
            door.rotation_euler.z = 0
            tickers.append(lambda t: setattr(door.rotation_euler, "z", R_(-95 * smooth(ramp(t, T0 + 0.2, T0 + 0.9)))))
            look.area("HallOut", (SS.DOOR["x"], RM["y0"] - 1.6, 2.6), (SS.DOOR["x"], RM["y0"] - 1.0, 0), 120, 1.0, (1.0, 0.85, 0.6))
        fh = head_now(fk, 0.26)
    hd = head_now(h)
    if shot == "s30":
        fn = SB.sequence([(T0, SB.spline_path([V3(1.8, -1.6, 1.3), V3(1.2, -1.2, 1.25)], [V3(WX + 0.4, 0.6, 1.4), V3(WX + 0.8, 0.5, 1.4)], lens=(18, 22), fstop=5.6))], T0, DUR)
    elif shot == "s31":
        fn = SB.sequence([(T0, SB.spline_path([V3(1.9, -1.3, 0.45), V3(1.6, -1.05, 0.6)], [lambda t: sh_head(t) + V3(0, 0, -0.45), lambda t: sh_head(t) + V3(0, 0, -0.25)],
                                              lens=(18, 20), fstop=5.6))], T0, DUR)
    elif shot == "s32":
        fn = SB.sequence([(T0, SB.sb_worm_tilt_up(V3(FP0.x, FP0.y, 0.1), lambda t: fh(t), 1.6, h0=0.2, h1=0.9, lens=(20, 24), fstop=4.0, az=10))], T0, DUR)
    elif shot == "s33":
        fn = SB.sequence([(T0, SB.spline_path([lambda t: hd(t) + V3(0.7, 0.9, 0.1), lambda t: hd(t) + V3(0.55, 0.7, 0.1)],
                                              [V3(SS.DOOR["x"], RM["y0"], 1.3), V3(SS.DOOR["x"], RM["y0"] - 0.4, 1.3)], lens=(24, 28), fstop=4.0))], T0, DUR)
    elif shot == "s34":
        fn = SB.sequence([(T0, SB.sb_dolly_zoom(lambda t: hd(t), (-1, -0.4, 0), 1.1, 1.9, lens0=36, fstop=2.8))], T0, DUR)

# ================================================================== I. 학교 앞 (s35~s37)
elif PLACE == "school_front":
    def fpath(t):
        return V3(0.2, mixf(-3.0, 7.0, ramp(t, L(35), LE(37))), 0)
    fk, ftl = add("Fake", "가짜하루", (0.2, -3.0, 0), 180, emo=(("기쁨", 0.6),), extra=[walk([(L(35), 0.2, -3.0, 180), (LE(37), 0.2, 7.0, 180)])])
    fk.face.ob.hide_render = True
    Ff = SS.shadow_face(fk)
    face_keys(Ff, eyes=[(0, 1.0)], grin=[(0, 1.0)])
    def rpath(t):
        return V3(-0.9, mixf(-5.2, 3.0, ramp(t, L(35), LE(37))), 0)
    h, tl = add("Haru", "하루", (-0.9, -5.2, 0), 180, emo=(("슬픔", 0.8),), extra=[walk([(L(35), -0.9, -5.2, 180), (LE(37), -0.9, 3.0, 180)])])
    alpha_keys(h, [(0, 0.25)])
    rnd = random.Random(6)
    for i in range(10):
        x = rnd.choice((-1, 1)) * rnd.uniform(3.2, 4.3)
        y = rnd.uniform(1.0, 9.0)
        yaw = -90 if x > 0 else 90
        add(f"Bg{i}", STUD[i % 4], (x, y, 0), yaw, emo=(("기쁨", 0.8),), extra=[wave(1 if i % 2 else -1, L(36) - 0.2, TE)] if shot in ("s36", "s37") else [])
        if shot == "s36" and i < 4:
            speech_text("HI HARU!", (x, y, 2.1), L(36) + 0.15 * i, size=0.14, rgb=(255, 230, 120), name=f"Hi{i}")
    fh = head_now(fk)
    hd = head_now(h)
    if shot == "s35":
        fn = SB.sequence([(T0, SB.sb_sym_reveal(lambda t: fpath(t), (0, 1, 0), 2.0, 4.5, 0.8, 3.2, 1.6, lens=(16, 20), fstop=6.3))], T0, DUR)
    elif shot == "s36":
        fn = SB.sequence([(T0, SB.sb_arc_orbit(lambda t: fpath(t), 2.4, 2.1, 40, -20, 1.4, 1.6, head_dz=1.4, lens=(24, 28), fstop=4.0, face_az=90))], T0, DUR)
    elif shot == "s37":
        fn = SB.sequence([(T0, SB.spline_path([lambda t: hd(t) + V3(-1.6, -2.6, 0.5), lambda t: hd(t) + V3(-1.3, -2.1, 0.45)],
                                              [lambda t: hd(t) + V3(0.4, 1.0, -0.2), lambda t: hd(t) + V3(0.4, 1.2, -0.2)], lens=(26, 30), fstop=3.2, focus=hd))], T0, DUR)

# ================================================================== J. 형광등 복도 (s38~s40)
elif PLACE == "hall_lights":
    def fpath(t):
        return V3(mixf(-4.5, 3.0, ramp(t, L(38), LE(40))), 0.3, 0)
    def flinch(c, t):
        ph = (fpath(t).x + 100) % 3.0
        k = max(0.0, 1 - abs(ph - 1.5 * 0 - 0.0) / 0.6) if False else max(0.0, 1 - min(abs(ph), abs(3.0 - ph)) / 0.5)
        c.hip.rotation_euler.x = R_(-14 * k)
        arm(c, 1, -150 * k, 20 * k)
    fk, ftl = add("Fake", "가짜하루", (-4.5, 0.3, 0), 90, emo=(("평온", 0.5),), extra=[walk([(L(38), -4.5, 0.3, 90), (LE(40), 3.0, 0.3, 90)]), flinch])
    fk.face.ob.hide_render = True
    Ff = SS.shadow_face(fk)
    face_keys(Ff, eyes=[(0, 1.0)], grin=[(0, 0.6)])
    h, tl = add("Haru", "하루", (-6.8, -1.2, 0), 70, emo=((0, "의심", 0.8), (L(39) + 0.5, "놀람", 0.8)), extra=[])
    alpha_keys(h, [(0, 0.25)])
    fh = head_now(fk)
    hd = head_now(h)
    if shot == "s38":
        fn = SB.sequence([(T0, SB.sb_snap_ecu(lambda t: hd(t), (0.94, -0.2, 0), d0=1.8, d1=1.0, lens=(30, 40), fstop=2.6, ease=SB.glide))], T0, DUR)
    elif shot == "s39":
        fn = SB.sequence([(T0, SB.sb_low_skim([lambda t: fpath(t) + V3(2.4, -1.2, 0), lambda t: fpath(t) + V3(1.8, -0.9, 0)], [lambda t: fh(t), lambda t: fh(t)],
                                              z_offset=0.4, lens=(18, 22), fstop=5.6))], T0, DUR)
    elif shot == "s40":
        fn = SB.sequence([(T0, SB.spline_path([lambda t: fh(t) + V3(1.6, -0.5, 0.8), lambda t: fh(t) + V3(1.1, -0.35, 0.5)], [lambda t: fh(t), lambda t: fh(t)],
                                              lens=(30, 38), fstop=2.8))], T0, DUR)

# ================================================================== K. 축제 (s41~s42) / L. 조명실 (s43~s49) / M·N 무대
elif PLACE in ("festival", "booth", "stage_blaze", "stage_speech"):
    FS = SS.FSTAGE
    BO = SS.FEST["booth"]
    rnd = random.Random(11)
    # 관객 (무대를 봄 = yaw 180)
    for i in range(26):
        x, y = rnd.uniform(-6.5, 6.5), rnd.uniform(0.5, 6.0)
        if PLACE == "stage_speech" and i == 0:
            continue
        ex = []
        if PLACE == "stage_speech" and shot in ("s58", "s59"):
            ex.append(clap(L(59) - 0.1, TE, ph=i))
        if PLACE == "stage_blaze":
            ex.append(arm_keys(1, [(T0, -20, 5), (T0 + 0.4, -95, 25)]))
        add(f"Cr{i}", STUD[i % 4], (x, y, 0), 180 + rnd.uniform(-15, 15),
            emo=(("놀람", 0.9),) if PLACE == "stage_blaze" else (("기쁨", 0.6),), extra=ex)
    if PLACE == "stage_speech":
        mn, mtl = add("Mina", "미나", (0.6, 6.6, 0), 180, emo=(("기쁨", 0.95),), extra=[clap(L(59) - 0.1, TE)] if shot in ("s58",) else [])
        md = head_now(mn)
    LV = ENV["fest"]["lever"]
    if PLACE in ("festival", "stage_blaze", "booth"):
        fk, ftl = add("Fake", "가짜하루", (FS.x, FS.y, FS.z), 0, emo=(("평온", 0.5),) if PLACE == "festival" else (("공포", 1.0),),
                      extra=[tremble(6.0, 30.0)] if PLACE == "stage_blaze" else [])
        fk.face.ob.hide_render = True
        Ff = SS.shadow_face(fk)
        face_keys(Ff, eyes=[(0, 1.0)], grin=[(0, 1.0)] if PLACE == "festival" else [(0, 0.0)],
                  talk=[(L(52), LE(53))] if PLACE == "stage_blaze" else [])
        fh = head_now(fk)
    if PLACE == "booth" or shot in ("s53", "s54"):
        BS = SS.FEST["booth"]
        hp0 = V3(BS.x + 0.4, BS.y + 0.1, SS.BOOTH_FLOOR + 0.1)
        if shot == "s43":
            def climb(c, t):
                k = ramp(t, T0, TE)
                c.root.location = V3(BS.x + 2.3, BS.y + 0.25, mixf(0.0, SS.BOOTH_FLOOR + 0.1, smooth(k)))
                for s in (-1, 1):
                    arm(c, s, -150 + 25 * math.sin(t * 6 + s), 0)
                    c.legs[s].rotation_euler = (R_(-30 * (0.5 + 0.5 * math.sin(t * 6 + s * 1.5))), 0, 0)
            h, tl = add("Haru", "하루", (BS.x + 2.3, BS.y + 0.25, 0), 180, emo=(("결심", 0.7),), extra=[climb])
        else:
            hx = []
            if shot == "s44":
                hx = [arm_keys(1, [(T0, -40, 0), (T0 + 0.5, -78, 5), (TE, -88, 5)])]
            elif shot in ("s47",):
                hx = [arm_keys(1, [(T0, -20, 5), (T0 + 0.6, -60, 10)])]
            elif shot in ("s48", "s49"):
                hx = [arm_keys(1, [(T0, -70, 8), (TE, -95, 8)]), tremble(3.0, 18.0, 1)]
            emo_h = {"s44": (("당황", 0.8),), "s45": (("슬픔", 0.9),), "s46": (("슬픔", 0.6),), "s47": ((0, "슬픔", 0.6), (L(47) + 1.6, "결심", 0.9)),
                     "s48": (("결심", 1.0),), "s49": (("결심", 1.0),), "s53": ((0, "놀람", 0.8), (L(54) + 0.8, "기쁨", 0.7)), "s54": (("기쁨", 0.9),)}.get(shot, (("평온", 0.6),))
            h, tl = add("Haru", "하루", (hp0.x, hp0.y, hp0.z), 180, emo=emo_h, extra=hx)
        akeys = {"s43": [(0, 0.22)], "s44": [(0, 0.18)], "s45": [(0, 0.15), (TE, 0.1)], "s46": [(0, 0.12)], "s47": [(0, 0.12)], "s48": [(0, 0.12)],
                 "s49": [(0, 0.12)], "s53": [(0, 0.15), (L(54) + 0.3, 0.15), (LE(54), 1.0)], "s54": [(0, 1.0)]}[shot]
        alpha_keys(h, akeys)
        hd = head_now(h)
        if shot in ("s48", "s49"):
            tl_ = Wt(50, "Click") if shot == "s49" else 1e9
            tickers.append(lambda t: setattr(LV.rotation_euler, "x", R_(-35 + 70 * smooth(ramp(t, tl_ - 0.12, tl_ + 0.02)) + (8 * smooth(ramp(t, T0, TE)) if shot == "s48" else 0))))
        if shot == "s49":
            emit_keys(ENV["fest"]["spot_lens_mat"], [(0, 0.4), (Wt(50, "Click") + 0.05, 0.4), (Wt(50, "Click") + 0.2, 60.0)])
    if shot == "s41":
        fn = SB.sequence([(T0, SB.spline_path([V3(-10.0, -10.0, 9.0), V3(-4.0, -6.0, 7.0), V3(1.5, -2.0, 5.2)], [V3(0, 9, 2.5), V3(0, 10, 3.0), V3(0, 10.5, 3.5)],
                                              lens=(16, 18), fstop=8.0))], T0, DUR)
    elif shot == "s42":
        fn = SB.sequence([(T0, SB.spline_path([V3(-1.2, 0.6, 1.7), V3(0.0, 2.2, 1.9), V3(0.8, 3.6, 2.1)], [V3(-0.5, 9.0, 5.2), V3(0, 9.0, 5.6), V3(0.3, 9.0, 5.9)],
                                              lens=(18, 22), fstop=6.3))], T0, DUR)
    elif shot == "s43":
        fn = SB.sequence([(T0, SB.spline_path([V3(BO.x + 4.6, BO.y + 3.2, 0.8), V3(BO.x + 4.2, BO.y + 2.8, 2.2)], [lambda t: hd(t), lambda t: hd(t)], lens=(18, 22), fstop=4.0))], T0, DUR)
    elif shot == "s44":
        CON = V3(BO.x + 0.4, BO.y + 0.75, BO.z + 0.92)
        fn = SB.sequence([(T0, SB.spline_path([CON + V3(1.1, -0.1, 0.55), CON + V3(0.85, -0.05, 0.45)], [CON + V3(0.0, -0.25, 0.2), CON + V3(0, -0.2, 0.1)], lens=(26, 32), fstop=2.8))], T0, DUR)
    elif shot == "s45":
        fn = SB.sequence([(T0, SB.sb_snap_ecu(lambda t: hd(t), (0.2, 1, 0), d0=1.3, d1=0.85, lens=(34, 44), fstop=2.4, ease=SB.glide))], T0, DUR)
    elif shot == "s46":
        fn = SB.sequence([(T0, SB.sb_ots_push(lambda t: hd(t), V3(FS.x, FS.y, FS.z + 1.2), side=1, d0=0.9, d1=0.6, lens=(45, 60), fstop=4.0))], T0, DUR)
    elif shot == "s47":
        fn = SB.sequence([(T0, SB.sb_arc_orbit(lambda t: V3(hp0.x, hp0.y, hp0.z), 1.3, 1.05, 60, 10, hp0.z + 1.4, hp0.z + 1.5, head_dz=1.3, lens=(28, 34), fstop=2.8, face_az=90))], T0, DUR)
    elif shot == "s48":
        LP = LV.matrix_world.translation.copy() + V3(0, 0, 0.25)
        fn = SB.sequence([(T0, SB.spline_path([LP + V3(0.7, -0.6, 0.4), LP + V3(0.45, -0.4, 0.25)], [LP, LP], lens=(34, 44), fstop=2.4, focus=LP))], T0, DUR)
    elif shot == "s49":
        LP = LV.matrix_world.translation.copy() + V3(0, 0, 0.2)
        fn = SB.sequence([(T0, SB.sb_snap_ecu(LP, (0.6, -0.8, 0), d0=0.9, d1=0.45, lens=(45, 60), fstop=2.2, dz=0.15))], T0, DUR)
    elif shot == "s50":
        tk = L(51)
        for i, lt in enumerate(ENV["spots"]):
            fade_light(lt, [(0, 0.0), (tk + 0.05 * (i % 6), 0.0), (tk + 0.05 * (i % 6) + 0.15, 2.2e4)])
        emit_keys(ENV["fest"]["spot_lens_mat"], [(0, 60.0)])
        fn = SB.sequence([(T0, SB.spline_path([V3(0.0, 1.5, 1.6), V3(0.0, 3.5, 2.4)], [V3(0, 9.0, 5.5), V3(0, 9.5, 3.5)], lens=(16, 18), fstop=6.3))], T0, DUR)
    elif shot == "s51":
        fn = SB.sequence([(T0, SB.sb_snap_ecu(lambda t: fh(t), (0, -1, 0), d0=3.0, d1=1.4, roll=(0, -8), lens=(30, 45), fstop=2.6, ease=SB.crash))], T0, DUR)
    elif shot == "s52":
        cracks(fk, "Crack", L(53) + 0.1)
        def burst(t, ch_=fk):
            k = ramp(t, L(53) + 1.3, L(53) + 1.5)
            for o in ch_.col.all_objects:
                if not (o.name.startswith(ch_.name + "_") and o.type == "MESH"):
                    continue
                if k > 0:
                    o.hide_render = True
                elif not o.name.startswith((ch_.name + "_Eye", ch_.name + "_Grin", ch_.name + "_Mouth")):
                    o.hide_render = False
        tickers.append(burst)
        shards("Shard", FS + V3(0, 0, 1.0), L(53) + 1.35, n=80, spread=2.5)
        look.point("BurstFlash", tuple(FS + V3(0, -0.6, 1.2)), 0, (1, 0.95, 0.85), 0.3)
        fl = bpy.data.objects["BurstFlash"]
        fade_light(fl, [(0, 0), (L(53) + 1.3, 0), (L(53) + 1.38, 4000), (L(53) + 2.0, 0)])
        fn = SB.sequence([(T0, SB.spline_path([FS + V3(2.2, -3.2, 1.5), FS + V3(1.5, -2.4, 1.4)], [FS + V3(0, 0, 1.0), FS + V3(0, 0, 1.0)], lens=(26, 32), fstop=3.2))], T0, DUR)
    elif shot == "s53":
        HD0 = hd(T0) + V3(0, 0, -0.3)
        light_motes("LightMotes", FS + V3(0, 0, 1.5), lambda t: HD0, L(54) - 0.2, TE, n=180)
        fn = SB.sequence([(T0, SB.spline_path([V3(BO.x + 1.4, BO.y + 2.6, BO.z + 1.6), V3(BO.x + 1.0, BO.y + 2.2, BO.z + 1.6)],
                                              [lambda t: hd(t), lambda t: hd(t)], lens=(24, 30), fstop=3.2))], T0, DUR)
    elif shot == "s54":
        look.point("HaruGlow", tuple(V3(BO.x + 0.4, BO.y + 0.6, BO.z + 1.8)), 60, (1.0, 0.9, 0.7), 0.3)
        fn = SB.sequence([(T0, SB.sb_arc_orbit(lambda t: V3(BO.x + 0.4, BO.y + 0.1, BO.z + 0.1), 1.2, 1.0, 30, -30, BO.z + 1.6, BO.z + 1.5, head_dz=1.25, lens=(30, 36), fstop=2.8, face_az=90))], T0, DUR)
    elif PLACE == "stage_speech":
        def hpath(t):
            return V3(mixf(-4.5, FS.x, ramp(t, L(56), LE(56) - 0.2)), FS.y, FS.z)
        if shot == "s55":
            h, tl = add("Haru", "하루", (-4.5, FS.y, FS.z), 90, emo=(("당황", 0.7),), extra=[walk([(L(56), -4.5, FS.y, 90), (LE(56) - 0.2, FS.x, FS.y, 20)]), tremble(2.0, 20.0)])
        else:
            hx = [arm_keys(1, [(T0, -60, 6), (TE, -60, 6)]), arm_keys(-1, [(T0, -60, -6), (TE, -60, -6)])]
            if shot == "s57":
                hx.append(tremble(3.0, 24.0))
            h, tl = add("Haru", "하루", (FS.x, FS.y, FS.z), 0, emo={"s56": (("결심", 0.7),), "s57": (("당황", 0.7),), "s58": (("기쁨", 0.8),), "s59": (("기쁨", 1.0),)}[shot], extra=hx)
        mic = MS.MB()
        mic.cyl("k", (FS.x, FS.y - 0.5, FS.z + 0.6), 0.012, 1.2, 8)
        mic.box("k", (FS.x, FS.y - 0.45, FS.z + 1.25), (0.05, 0.12, 0.05))
        mic.cyl("k", (FS.x, FS.y - 0.5, FS.z + 0.01), 0.15, 0.02, 16)
        mic.build("MicStand", {"k": GW.M("MicStandM", (30, 30, 34), 0.3, metal=0.6)})
        hd = head_now(h)
        if shot == "s58":
            rnd2 = random.Random(1)
            cm_ = [GW.emit_mat(f"Conf{k}", c, 3.0) for k, c in enumerate([(255, 90, 90), (255, 220, 80), (90, 200, 255), (150, 255, 140)])]
            for k in range(140):
                mb = MS.MB()
                mb.box("c", (0, 0, 0), (0.05, 0.003, 0.035))
                ob = mb.build(f"Confetti{k}", {"c": cm_[k % 4]})
                p0 = V3(rnd2.uniform(-6, 6), rnd2.uniform(0, 11), rnd2.uniform(5, 8))
                sp_ = rnd2.uniform(0.7, 1.3)
                def tk(t, ob=ob, p0=p0, sp_=sp_):
                    u = t - L(59)
                    ob.hide_render = u < 0
                    ob.location = p0 + V3(0.3 * math.sin(u * 3 + p0.x), 0, -sp_ * max(0, u) * 1.6)
                    ob.rotation_euler = (u * 5 * sp_, u * 3, u * 4)
                tickers.append(tk)
        if shot == "s55":
            fn = SB.sequence([(T0, SB.sb_low_skim([lambda t: hpath(t) + V3(2.6, -1.4, 0), lambda t: hpath(t) + V3(2.0, -1.1, 0)], [lambda t: hd(t), lambda t: hd(t)],
                                                  z_offset=FS.z + 0.6, lens=(20, 24), fstop=4.0))], T0, DUR)
        elif shot == "s56":
            fn = SB.sequence([(T0, SB.sb_sym_reveal(V3(FS.x, FS.y, FS.z), (0, 1, 0), 6.0, 3.2, 1.8, 2.2, FS.z + 1.3, lens=(20, 26), fstop=4.0))], T0, DUR)
        elif shot == "s57":
            fn = SB.sequence([(T0, SB.sb_snap_ecu(lambda t: hd(t), (0.3, -1, 0), d0=1.5, d1=1.0, lens=(36, 46), fstop=2.4, ease=SB.glide))], T0, DUR)
        elif shot == "s58":
            fn = SB.sequence([(T0, SB.spline_path([V3(-1.8, 12.4, 3.2), V3(0.5, 12.6, 3.4), V3(2.2, 12.3, 3.6)], [V3(0, 3, 1.0), V3(0, 3, 1.2), V3(0.2, 3, 1.4)],
                                                  lens=(16, 18), fstop=6.3))], T0, DUR)
        elif shot == "s59":
            fn = SB.sequence([(T0, SB.sb_snap_ecu(lambda t: md(t), (0.25, 1, 0), d0=1.7, d1=1.1, lens=(36, 46), fstop=2.4, ease=SB.glide))], T0, DUR)

# ================================================================== O. 마지막 밤 (s60~s65)
elif PLACE == "bed_end":
    HP = V3(-2.3, 1.6, 0)
    if shot in ("s60", "s61", "s62"):
        hx = []
        if shot == "s61":
            hx = [arm_keys(1, [(T0, -10, 5), (T0 + 0.8, -150, 10), (T0 + 1.6, -60, 40), (TE, -160, 20)])]
        h, tl = add("Haru", "하루", (HP.x, HP.y, 0), -90, emo={"s60": (("의심", 0.8),), "s61": (("놀람", 0.5),), "s62": (("안도", 0.9),)}[shot], extra=hx)
        ENV["lamp"].data.energy = 0
        FX.spot("WallKey", (0.3, HP.y + 0.3, 1.5), (WX, HP.y - 0.1, 1.2), 1400, 45, 0.3, (1.0, 0.78, 0.5), 0.03)
    else:
        hx = []
        if shot == "s63":
            hx = [arm_keys(-1, [(T0, -20, 0), (L(64) + 0.3, -80, -10)])]
        h, tl = add("Haru", "하루", (0.15, 3.2, 0), 90 if shot == "s63" else -90, emo=(("안도", 0.7),) if shot == "s63" else (("공포", 0.8),),
                    extra=[sit(0.56, -80)] + hx)
        tsw = Wt(64, "turned") + 0.35
        if shot == "s63":
            fade_light(ENV["lamp"], [(0, 900), (tsw, 900), (tsw + 0.08, 0)])
            fade_light(ENV["lamp_pt"], [(0, 25), (tsw, 25), (tsw + 0.08, 0)])
            emit_keys(bpy.data.materials["LampBulb2"], [(0, 40), (tsw, 40), (tsw + 0.08, 0)])
        else:
            ENV["lamp"].data.energy = 0
            ENV["lamp_pt"].data.energy = 0
            bpy.data.materials["LampBulb2"].node_tree.nodes["Principled BSDF"].inputs["Emission Strength"].default_value = 0.0
            EXPO[0] = -0.2
            for o in bpy.data.objects:
                if o.name.startswith("RoomMoonL"):
                    o.data.energy = 3000
        if shot == "s65":
            sh, stl, F = wall_shadow("Shd", (WX + 0.02, 1.9, 0), 90, scale=1.7)
            for o in sh.col.all_objects:
                if o.name.startswith("Shd_") and o.type == "MESH" and not o.name.startswith(("Shd_Eye", "Shd_Grin", "Shd_Mouth")):
                    o.hide_render = True
            te = Wt(66, "waiting")
            face_keys(F, eyes=[(0, 0.0), (L(66) + 0.2, 0.0), (L(66) + 0.6, 1.0)], grin=[(0, 0.0), (te - 0.2, 0.0), (te + 0.4, 1.0)],
                      talk=[(L(66) + 0.6, te - 0.25)])
    hd = head_now(h)
    if shot == "s60":
        fn = SB.sequence([(T0, SB.spline_path([V3(0.6, -0.8, 1.5), V3(0.1, -0.3, 1.45)], [V3(WX, 1.2, 1.3), V3(WX, 1.2, 1.35)], lens=(18, 22), fstop=5.6, focus=lambda t: hd(t)))], T0, DUR)
    elif shot == "s61":
        fn = SB.sequence([(T0, SB.spline_path([lambda t: hd(t) + V3(1.4, -1.0, 0.3), lambda t: hd(t) + V3(1.1, -0.8, 0.25)], [V3(WX, 1.5, 1.3), V3(WX, 1.5, 1.4)],
                                              lens=(20, 24), fstop=4.0))], T0, DUR)
    elif shot == "s62":
        fn = SB.sequence([(T0, SB.sb_snap_ecu(lambda t: hd(t), (-1, -0.3, 0), d0=1.2, d1=0.9, lens=(32, 40), fstop=2.6, ease=SB.glide))], T0, DUR)
    elif shot == "s63":
        LPp = ENV["room"]["lamp_pt"]
        fn = SB.sequence([(T0, SB.spline_path([V3(1.6, 1.4, 1.3), V3(1.3, 1.8, 1.25)], [LPp + V3(-0.3, 0, -0.2), LPp + V3(-0.3, 0, -0.25)], lens=(24, 30), fstop=3.2))], T0, DUR)
    elif shot == "s64":
        fn = SB.sequence([(T0, SB.spline_path([V3(0.8, 0.6, 1.5), V3(-0.4, 1.2, 1.55)], [V3(WX, 1.9, 1.6), V3(WX, 1.9, 1.7)], lens=(20, 26), fstop=4.0))], T0, DUR)
    elif shot == "s65":
        SHEAD = sh.shead
        fn = SB.sequence([(T0, SB.spline_path([SHEAD + V3(2.6, -0.5, -0.2), SHEAD + V3(1.1, -0.15, -0.05)], [SHEAD, SHEAD], lens=(30, 45), fstop=2.8, ease=SB.crash))], T0, DUR)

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
SUBJ = tuple(ENV.get("subj", ("Haru", "Shd", "Fake", "Mina", "Mom", "Teacher", "Q", "Heart", "Lever", "Console", "Switch", "Hi", "Shard", "Crack", "Beam")))
IGN = ("RoomHaze", "RoomDust", "AudHaze", "AudDust", "FestHaze", "FestDust", "FrontHaze", "Petals", "HallFog", "HallHaze", "HallDust", "ClsHaze",
       "ClsDust", "KitHaze", "Steam", "BedHaze", "BedDust", "ClsRain", "KitRain", "Sparks", "LightMotes", "DarkHaze")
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
            if not hit or ob.name.startswith(IGN) or ob.name.startswith(SUBJ):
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
            if hit and not ob.name.startswith(IGN):
                bad.append((fr, ob.name, "IN" if nor.dot(d) > 0 else ("front" if d is fwdv else "near"), round((loc - c).length, 2)))
                break
    os.makedirs(os.path.join(OUT, "probe"), exist_ok=True)
    json.dump(bad, open(os.path.join(OUT, "probe", f"{shot}.json"), "w", encoding="utf-8"), ensure_ascii=False)
    print("PROBE", shot, len(bad), bad[:5])



# ------------------------------------------------------------------ 렌더
for o_ in bpy.data.objects:
    if o_.name.startswith("DeskHolo"):
        o_.hide_render = True
    if o_.name.startswith(("Face_그림자", "Face_가짜하루")):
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
