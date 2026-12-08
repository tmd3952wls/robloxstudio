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
