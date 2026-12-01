"""불과 물의 마을 — 렌더 중 프레임마다 장면을 움직인다 (수명을 파는 시장 runtime.py 를 고쳐 씀).
frame_change_pre 처리기: 카메라 -> 배우 -> 환경(강 수위·불 크기·구름·비·김·불티 ...) 순서.
지난 영상 전용(팔 숫자·시간 글자·다락방 문·손목 빛·규칙 게시판)은 뺐다.
사용: blender -b town.blend --python runtime.py -a  (보통은 stills.py / anim.py 가 불러 씀)
"""
import bisect
import importlib
import json
import math
import os
import random
import sys

import bpy
from bpy.app.handlers import persistent
from mathutils import Matrix, Vector

DIR = os.path.dirname(bpy.data.filepath) or os.path.dirname(os.path.abspath(__file__))
if DIR not in sys.path:
    sys.path.insert(0, DIR)
import faces  # noqa: E402
import shots as SH  # noqa: E402

_S = {"init": False}
UP = Vector((0, 0, 1))


def bpos(x, y, z):
    return Vector((x, -z, y))


def _k(t, t0, t1):
    if t1 <= t0:
        return 1.0 if t >= t0 else 0.0
    x = min(max((t - t0) / (t1 - t0), 0.0), 1.0)
    return x * x * (3 - 2 * x)


def _bump(t, t0, dur):
    if t < t0 or t > t0 + dur or dur <= 0:
        return 0.0
    return math.sin(math.pi * (t - t0) / dur)


def _rot_about(p, axis, deg):
    if abs(deg) < 1e-4:
        return Matrix.Identity(4)
    return Matrix.Translation(p) @ Matrix.Rotation(math.radians(deg), 4, axis) @ Matrix.Translation(-p)


def _seed(name):
    return (sum(ord(c) * (i + 3) for i, c in enumerate(name)) % 97) / 97.0


def keyval(v, t, default=None):
    """숫자면 그대로, [(t, 값), ...] 이면 시간에 따라 부드럽게."""
    if v is None:
        return default
    if isinstance(v, (int, float)):
        return float(v)
    if t <= v[0][0]:
        return float(v[0][1])
    for (t0, a), (t1, b) in zip(v, v[1:]):
        if t <= t1:
            u = (t - t0) / max(t1 - t0, 1e-6)
            u = u * u * (3 - 2 * u)
            return a + (b - a) * u
    return float(v[-1][1])


def _init():
    sc = bpy.context.scene
    importlib.reload(SH)
    _S["chars"] = json.loads(sc["chars"])
    _S["lights"] = json.loads(sc["lights"])
    _S["dyn"] = json.loads(sc["dyn"])
    for info in _S["chars"].values():
        for p in info["parts"]:
            p["Mm"] = Matrix(p["M"])
        if info["head"]:
            info["head"]["Rm"] = Matrix(info["head"]["R"])
        info["J"] = {k: Vector(v) for k, v in info["joints"].items()}
        info["byname"] = {p["name"]: p for p in info["parts"]}
    _S["shots"] = SH.SHOTS
    _S["starts"] = [s["start"] for s in SH.SHOTS]
    _S["last"] = None
    _S["vis"] = set()
    O = bpy.data.objects
    _S["mats_time"] = [m.node_tree.nodes["FX_TIME"] for m in bpy.data.materials if m.node_tree and "FX_TIME" in m.node_tree.nodes]
    _S["mats_dry"] = [m.node_tree.nodes["DRY"] for m in bpy.data.materials if m.node_tree and "DRY" in m.node_tree.nodes]
    _S["clouds"] = [(o.name, o.location.copy()) for o in O if o.name.startswith("Cloud.")]
    _S["leaves"] = [o.name for o in O if o.name.startswith("Leaves.")]
    _S["signs"] = [o.name for o in O if o.name.startswith(("Bridge.Sign", "SignText"))]
    _S["falls"] = [o.name for o in O if o.name.startswith("Waterfalls.") or o.name in ("FX_GateFall", "WaterStreet.Fountain")]
    _S["flames"] = [(n, list(O[n]["base_scale"]), O[n]["kind"]) for n in _S["dyn"]["flames"]]
    _S["state"] = {}
    rr = random.Random(1)
    _S["rain_seed"] = [(rr.uniform(0, 60), rr.uniform(0, 60), rr.uniform(0, 44)) for _ in range(len(O["FX_Rain"].data.vertices))]
    _S["ember_seed"] = [(rr.uniform(0, 44), rr.uniform(0, 44), rr.uniform(0, 30), rr.uniform(0, 6.28)) for _ in range(len(O["FX_Embers"].data.vertices))]
    _S["splash_seed"] = [(rr.uniform(0, 6.28), rr.uniform(0.5, 1.6), rr.uniform(0, 1), rr.uniform(2.5, 4.5)) for _ in range(len(O["FX_Splash"].data.vertices))]
    _S["puff_seed"] = [(rr.random(), rr.uniform(0, 6.28), rr.uniform(0.0, 1.0), rr.uniform(0.75, 1.25)) for _ in range(len(O["FX_SteamPuffs"].data.vertices))]
    _S["init"] = True


# ------------------------------------------------------------------ 빛·하늘 모드
MODES = {
    "day": dict(zen=(0.16, 0.34, 0.78), hor=(0.95, 0.7, 0.5), gnd=(0.1, 0.08, 0.07), amb=0.55, sun=4.0, sun_col=(1.0, 0.88, 0.72),
                sun_dir=(-0.6, 0.55, 0.58), moon=0.0, disc=0.0, disc_col=(1, 0.9, 0.7), stars=0.0, fog=0.0012, mist=1.0, exp=0.0, temp=6300,
                bloom=0.4, sat=1.0, fogf=(1.0, 0.66, 0.42), fogw=(0.66, 0.82, 1.0), glow=40.0, win=0.6, lamp=0.35),
    "night": dict(zen=(0.004, 0.008, 0.03), hor=(0.03, 0.05, 0.12), gnd=(0.01, 0.01, 0.015), amb=0.22, sun=0.0, sun_col=(1, 1, 1),
                  sun_dir=(0.4, 0.6, -0.7), moon=0.75, disc=6.0, disc_col=(0.8, 0.86, 1.0), stars=1.0, fog=0.0016, mist=1.0, exp=0.65,
                  temp=7000, bloom=0.7, sat=1.0, fogf=(0.9, 0.5, 0.3), fogw=(0.35, 0.5, 0.85), glow=700.0, win=3.0, lamp=1.0),
    "drought": dict(zen=(0.42, 0.4, 0.37), hor=(1.0, 0.64, 0.36), gnd=(0.14, 0.09, 0.05), amb=0.65, sun=6.5, sun_col=(1.0, 0.8, 0.55),
                    sun_dir=(-0.3, 0.55, -0.8), moon=0.0, disc=30.0, disc_col=(1.0, 0.88, 0.65), stars=0.0, fog=0.0026, mist=0.25, exp=-0.15,
                    temp=5600, bloom=0.55, sat=1.0, fogf=(1.0, 0.55, 0.25), fogw=(0.95, 0.76, 0.55), glow=60.0, win=0.6, lamp=0.4),
    "flash": dict(zen=(0.2, 0.32, 0.6), hor=(0.95, 0.75, 0.55), gnd=(0.1, 0.08, 0.07), amb=0.6, sun=3.5, sun_col=(1.0, 0.86, 0.7),
                  sun_dir=(-0.6, 0.55, 0.58), moon=0.0, disc=0.0, disc_col=(1, 1, 1), stars=0.0, fog=0.002, mist=1.0, exp=0.05, temp=5200,
                  bloom=0.6, sat=0.35, fogf=(1.0, 0.8, 0.6), fogw=(0.8, 0.85, 0.95), glow=60.0, win=0.8, lamp=0.4),
    "cloudy": dict(zen=(0.3, 0.33, 0.38), hor=(0.62, 0.62, 0.64), gnd=(0.08, 0.08, 0.08), amb=0.8, sun=1.2, sun_col=(0.9, 0.92, 1.0),
                   sun_dir=(-0.4, 0.7, 0.4), moon=0.0, disc=0.0, disc_col=(1, 1, 1), stars=0.0, fog=0.002, mist=1.0, exp=0.15, temp=6600,
                   bloom=0.45, sat=0.9, fogf=(0.85, 0.75, 0.65), fogw=(0.7, 0.8, 0.9), glow=80.0, win=1.0, lamp=0.6),
    "rain": dict(zen=(0.07, 0.09, 0.12), hor=(0.24, 0.27, 0.31), gnd=(0.05, 0.05, 0.06), amb=0.8, sun=0.6, sun_col=(0.8, 0.85, 1.0),
                 sun_dir=(-0.3, 0.8, 0.4), moon=0.0, disc=0.0, disc_col=(1, 1, 1), stars=0.0, fog=0.0032, mist=1.6, exp=0.4, temp=7000,
                 bloom=0.55, sat=0.9, fogf=(0.6, 0.55, 0.52), fogw=(0.5, 0.62, 0.75), glow=180.0, win=1.6, lamp=0.8),
    "dusk": dict(zen=(0.12, 0.12, 0.36), hor=(1.0, 0.42, 0.18), gnd=(0.08, 0.05, 0.05), amb=0.45, sun=3.2, sun_col=(1.0, 0.55, 0.3),
                 sun_dir=(-0.9, 0.14, 0.42), moon=0.0, disc=20.0, disc_col=(1.0, 0.6, 0.3), stars=0.0, fog=0.0016, mist=1.0, exp=0.15,
                 temp=6000, bloom=0.6, sat=1.05, fogf=(1.0, 0.55, 0.35), fogw=(0.75, 0.6, 0.8), glow=140.0, win=1.6, lamp=0.8),
    "bluehour": dict(zen=(0.015, 0.03, 0.1), hor=(0.13, 0.1, 0.28), gnd=(0.02, 0.02, 0.03), amb=0.35, sun=0.0, sun_col=(1, 1, 1),
                     sun_dir=(0.3, 0.45, -0.85), moon=0.55, disc=5.0, disc_col=(0.85, 0.88, 1.0), stars=0.6, fog=0.0016, mist=1.0, exp=0.5,
                     temp=7200, bloom=0.65, sat=1.0, fogf=(0.8, 0.5, 0.4), fogw=(0.4, 0.5, 0.85), glow=450.0, win=2.5, lamp=1.0),
}


def _dirq(d):
    return Vector((0, 0, 1)).rotation_difference(bpos(*d).normalized()).to_euler()


def _light(scene, sh):
    O = bpy.data.objects
    M = MODES[sh.get("light", "day")]
    _S["mode"] = M
    wn = scene.world.node_tree.nodes
    wn["SKY_ZEN"].outputs[0].default_value = (*M["zen"], 1)
    wn["SKY_HOR"].outputs[0].default_value = (*M["hor"], 1)
    wn["SKY_GND"].outputs[0].default_value = (*M["gnd"], 1)
    wn["AMB"].outputs[0].default_value = M["amb"]
    wn["STARS"].outputs[0].default_value = M["stars"]
    wn["DISC_STR"].outputs[0].default_value = M["disc"]
    wn["DISC_COL"].outputs[0].default_value = (*M["disc_col"], 1)
    ddir = M["sun_dir"] if M["sun"] > 0 or M["moon"] == 0 else M["sun_dir"]
    dv = bpos(*ddir).normalized()
    for i, k in enumerate("XYZ"):
        wn["DISC_DIR"].inputs[i].default_value = dv[i]
    sun = O["Sun"]
    sun.data.energy = M["sun"]
    sun.data.color = M["sun_col"]
    sun.rotation_euler = _dirq(M["sun_dir"])
    moon = O["Moon"]
    moon.data.energy = M["moon"]
    moon.rotation_euler = _dirq(M["sun_dir"])
    fm = bpy.data.materials["M_Fog"].node_tree.nodes
    fm["FOG_D"].outputs[0].default_value = M["fog"] * sh.get("fogmul", 1.0)
    fm["MIST"].outputs[0].default_value = M["mist"]
    fm["FOG_FIRE"].outputs[0].default_value = (*M["fogf"], 1)
    fm["FOG_WATER"].outputs[0].default_value = (*M["fogw"], 1)
    for n in _S["dyn"]["Window"]:
        ob = O[n]
        ob["emit"] = ob["emit0"] * M["win"] / 3.0 if ob["emit0"] > 0 else 0.0
    vs = scene.view_settings
    vs.use_white_balance = True
    vs.white_balance_temperature = sh.get("temp", M["temp"])
    vs.white_balance_tint = 6.0
    vs.exposure = M["exp"] + sh.get("exp", 0.0)
    ng = scene.compositing_node_group
    if ng:
        for nd in ng.nodes:
            if nd.bl_idname == "CompositorNodeGlare":
                nd.inputs["Strength"].default_value = sh.get("bloom", M["bloom"])
            if nd.name == "GRADE_HS":
                for s in nd.inputs:
                    if s.name == "Saturation":
                        s.default_value = sh.get("sat", M["sat"])
    room = O.get("RoomLight")
    if room:
        room.data.energy = 1800 if sh["env"].get("room") else 0.0


# ------------------------------------------------------------------ 카메라
def _cam(scene, sh, t):
    keys = sh["cam"]
    i = max(0, min(len(keys) - 2, bisect.bisect_right([k[0] for k in keys], t) - 1)) if len(keys) > 1 else 0
    k0 = keys[i]
    k1 = keys[min(i + 1, len(keys) - 1)]
    a = 0.0 if k1[0] <= k0[0] else min(max((t - k0[0]) / (k1[0] - k0[0]), 0.0), 1.0)
    p = bpos(*k0[1]).lerp(bpos(*k1[1]), a)
    l = bpos(*k0[2]).lerp(bpos(*k1[2]), a)
    fov = k0[3] + (k1[3] - k0[3]) * a
    roll = (k0[4] if len(k0) > 4 else 0.0) * (1 - a) + (k1[4] if len(k1) > 4 else 0.0) * a
    d = l - p
    w = min(0.0008 * d.length, 0.03) * sh.get("shake", 1.0)
    gt = sh["start"] + t
    p = p + Vector((math.sin(gt * 2.1) * w, math.sin(gt * 1.7 + 1) * w, math.sin(gt * 2.9 + 2) * w * 0.7))
    q = (l - p).to_track_quat("-Z", "Y")
    M = Matrix.Translation(p) @ q.to_matrix().to_4x4() @ Matrix.Rotation(math.radians(roll), 4, "Z")
    cam = scene.camera
    cam.matrix_world = M
    cam.data.angle = math.radians(fov)
    dof = cam.data.dof
    fd = sh.get("focus")
    dof.focus_distance = max(0.2, (l - p).length if fd is None else fd)
    dof.aperture_fstop = sh.get("fstop", 2.8 if (l - p).length < 6 else 8.0)


# ------------------------------------------------------------------ 연기 (지난 runtime._perf 그대로 + 회전)
def _perf(name, a, t, gt):
    acts = a.get("acts", [])
    sd = _seed(name)
    tau = 2 * math.pi
    P = {"bob": 0.012 * math.sin(tau * 0.35 * gt + sd * 6), "pitch": 0.0, "yaw": 1.5 * math.sin(tau * 0.22 * gt + sd * 5),
         "roll": 0.0, "arm_up": 0.0, "walk": 0.0,
         "LA": [3 * math.sin(tau * 0.4 * gt + sd * 4), -4.0, 0.0], "RA": [3 * math.sin(tau * 0.4 * gt + sd * 4 + 1.3), 4.0, 0.0],
         "LL": [0.0, 0.0], "RL": [0.0, 0.0], "expr": a.get("face", "기본 미소")}
    cyc = 0.0
    for ac in acts:
        k = ac[0]
        if k == "wave":            # ("wave", "R", 시작, 횟수)
            s = 1 if ac[1] == "R" else -1
            t0, n = ac[2], (ac[3] if len(ac) > 3 else 2)
            span = 0.2 + 0.4 * n
            e = _k(t, t0, t0 + 0.2) * (1 - _k(t, t0 + span, t0 + span + 0.25))
            ph = max(t - t0 - 0.2, 0.0)
            wv = 18 * math.sin(tau * 2.5 * ph) if ph < 0.4 * n else 0.0
            arm = P["RA" if s > 0 else "LA"]
            arm[0] = arm[0] * (1 - e) + 12 * e
            arm[1] = arm[1] * (1 - e) + s * (150 + wv) * e
        elif k == "arm":           # ("arm", "L", 앞각도, 옆각도, 시작, 걸리는시간, [내리는 시각], [안쪽각도])
            s = 1 if ac[1] == "R" else -1
            e = _k(t, ac[4], ac[4] + ac[5])
            if len(ac) > 6 and ac[6] is not None:
                e *= 1 - _k(t, ac[6], ac[6] + ac[5])
            arm = P["RA" if s > 0 else "LA"]
            arm[0] = arm[0] * (1 - e) + ac[2] * e
            arm[1] = arm[1] * (1 - e) + s * ac[3] * e
            if len(ac) > 7:
                arm[2] = arm[2] * (1 - e) + s * ac[7] * e
        elif k == "arms_up":
            e = _k(t, ac[1], ac[1] + 0.2)
            P["LA"] = [20 * e + P["LA"][0] * (1 - e), -140 * e + P["LA"][1] * (1 - e), 0.0]
            P["RA"] = [20 * e + P["RA"][0] * (1 - e), 140 * e + P["RA"][1] * (1 - e), 0.0]
            P["pitch"] += 8 * e
        elif k == "look":          # ("look", 위아래, 좌우, 시작, 끝)
            e = _k(t, ac[3], ac[4])
            P["pitch"] += ac[1] * e
            P["yaw"] += ac[2] * e
        elif k == "nod":
            P["pitch"] -= ac[1] * _bump(t, ac[2], ac[3])
        elif k == "shake":         # ("shake", 각도, 시작, 길이)
            if ac[2] <= t <= ac[2] + ac[3]:
                P["yaw"] += ac[1] * math.sin(tau * 3 * (t - ac[2])) * math.sin(math.pi * (t - ac[2]) / ac[3])
        elif k == "tilt":
            P["roll"] += ac[1] * _k(t, ac[2], ac[3])
        elif k == "bounce":
            t0, n = ac[2], (ac[3] if len(ac) > 3 else 1)
            b = sum(_bump(t, t0 + i * 0.32, 0.3) for i in range(n))
            P["bob"] += ac[1] * b
        elif k == "jerk":
            dt = t - ac[1]
            amp = ac[2] if len(ac) > 2 else 1.0
            if dt > 0:
                pulse = dt / 0.06 if dt < 0.06 else math.exp(-(dt - 0.06) * 9)
                P["pitch"] += 12 * amp * pulse
                P["bob"] += 0.06 * amp * pulse
        elif k == "lean":          # ("lean", 각도, 시작, 끝)
            P["lean"] = P.get("lean", 0.0) + ac[1] * _k(t, ac[2], ac[3])
        elif k == "expr":
            cur = None
            for tt, nm in ac[1]:
                if t >= tt:
                    cur = nm
            if cur:
                P["expr"] = cur
    if a.get("_speed", 0) > 0.3:
        cyc = max(cyc, a["_speed"])
    if cyc > 0:
        dist = a.get("_dist", 0.0)
        ph = tau * dist / 4.5
        amp = min(1.0, cyc / 3)
        leg = 28 * amp * (1.25 if cyc > 8 else 1.0)
        P["LL"][0] = leg * math.sin(ph)
        P["RL"][0] = -leg * math.sin(ph)
        busy_l = any((ac[0] == "arm" and ac[1] == "L") or ac[0] == "arms_up" for ac in acts)
        busy_r = any((ac[0] == "arm" and ac[1] == "R") or ac[0] == "arms_up" for ac in acts)
        if not busy_l:
            P["LA"][0] += -0.8 * leg * math.sin(ph)
        if not busy_r:
            P["RA"][0] += 0.8 * leg * math.sin(ph)
        P["bob"] += 0.1 * amp * abs(math.sin(ph))
    period = 2.4 + sd * 1.6
    P["blink"] = ((gt + sd * 3.1) % period) < 0.12
    return P


def _path(a, t):
    """배우 위치 (x, z, yaw) + 속도·누적거리"""
    ks = a.get("path")
    if not ks:
        return a.get("x", 0.0), a.get("z", 0.0), a.get("yaw", 0.0), 0.0, 0.0
    if t <= ks[0][0]:
        k = ks[0]
        return k[1], k[2], k[3], 0.0, 0.0
    dist = 0.0
    for k0, k1 in zip(ks, ks[1:]):
        seg = math.hypot(k1[1] - k0[1], k1[2] - k0[2])
        if t <= k1[0]:
            u = (t - k0[0]) / max(k1[0] - k0[0], 1e-6)
            x = k0[1] + (k1[1] - k0[1]) * u
            z = k0[2] + (k1[2] - k0[2]) * u
            yaw = k0[3] + (k1[3] - k0[3]) * min(1.0, u * 3)
            sp = seg / max(k1[0] - k0[0], 1e-6)
            return x, z, yaw, sp, dist + seg * u
        dist += seg
    k = ks[-1]
    return k[1], k[2], k[3], 0.0, dist


def actor_scale(name, a, t, env):
    info = _S["chars"][name]
    if "scale" in a:
        return keyval(a["scale"], t, 1.0)
    s = info["scale"]
    if info["kind"] == "water":
        s *= env.get("wscale", 1.0)
    return s


def _actor(name, a, t, gt, env):
    O = bpy.data.objects
    info = _S["chars"][name]
    x, z, yaw, sp, dist = _path(a, t)
    yaw += a.get("spin", 0.0) * t
    a["_speed"], a["_dist"] = sp, dist
    y = a.get("y", SH.ground_y(x, z))
    sc = actor_scale(name, a, t, env)
    Pm = Matrix.Translation(bpos(x, y, z)) @ Matrix.Rotation(math.radians(yaw - 180), 4, "Z")
    if abs(sc - 1.0) > 1e-4:
        Pm = Pm @ Matrix.Diagonal((sc, sc, sc, 1))
    P = _perf(name, a, t, gt)
    J = info["J"]
    X, UPv, FWD = Vector((1, 0, 0)), Vector((0, 0, 1)), Vector((0, 1, 0))
    G = Matrix.Translation(FWD * 0.0 + Vector((0, 0, P["bob"])))
    if P.get("lean"):
        G = G @ Matrix.Rotation(math.radians(-P["lean"]), 4, "X")
    Xg = {"T": Matrix.Identity(4)}
    for side in ("LA", "RA", "LL", "RL"):
        ang = P[side]
        p = J[side]
        M = _rot_about(p, FWD, -ang[1]) @ _rot_about(p, X, ang[0])
        if len(ang) > 2 and ang[2]:
            M = _rot_about(p, UPv, ang[2]) @ M
        Xg[side] = M
    p = J["HD"]
    Xg["HD"] = _rot_about(p, UPv, P["yaw"]) @ _rot_about(p, X, P["pitch"]) @ _rot_about(p, FWD, P["roll"])
    fade = a.get("fade", 1.0) * (env.get("wfade", 1.0) if info["kind"] == "water" else 1.0)
    for pr in info["parts"]:
        ob = O[pr["ob"]]
        ob.matrix_world = Pm @ G @ Xg.get(pr["g"], Xg["T"]) @ pr["Mm"]
        col = pr["col"]
        ob.color = (col[0], col[1], col[2], pr["a"] * fade if info["kind"] == "water" else pr["a"])
        ob.hide_render = False
    headW = None
    if info["head"]:
        headF = Pm @ G @ Xg["HD"] @ info["head"]["Rm"]
        loc, rot, _ = headF.decompose()
        headM = Matrix.Translation(loc) @ rot.to_matrix().to_4x4()
        hs = tuple(v * sc for v in info["head"]["size"])
        faces._draw_face(info, headM, hs, P["expr"], P["blink"] and not P["expr"].endswith("|closed"))
        headW = (loc, hs)
    # 머리 위 불꽃 / 물방울, 몸빛, 등불
    if headW:
        loc, hs = headW
        top = loc + Vector((0, 0, hs[2] / 2))
        if "flame" in info:
            fo = O[info["flame"]]
            fl = 1 + 0.08 * math.sin(gt * 13 + _seed(name) * 9) + 0.05 * math.sin(gt * 29)
            fo.location = top - Vector((0, 0, 0.12 * sc))
            fo.rotation_euler = (0, 0, 0)
            fo.scale = (0.4 * sc, 0.4 * sc, 1.15 * sc * fl)
            fo.hide_render = False
        if "drop" in info:
            do = O[info["drop"]]
            do.location = top + Vector((0, 0, (0.3 + 0.04 * math.sin(gt * 3 + _seed(name) * 7)) * sc))
            do.rotation_euler = (0, 0, 0)
            do.scale = (0.62 * sc, 0.62 * sc, 0.62 * sc)
            do.color = (0.5, 0.82, 1.0, fade)
            do.hide_render = False
    if "glow" in info:
        torso = info["byname"].get("UpperTorso")
        lo = O[info["glow"]]
        lo.location = (Pm @ G @ torso["Mm"]).translation + Vector((0, 0, 0.3)) if torso else bpos(x, y + 3, z)
        lo.data.energy = _S["mode"]["glow"] * sc
    if "lantern" in info:
        on = bool(a.get("lantern"))
        hand = info["byname"].get("RightHand")
        for k in ("lantern", "lcore"):
            O[info[k]].hide_render = not on
        O[info["llight"]].data.energy = 0.0
        if on and hand:
            hp = (Pm @ G @ Xg["RA"] @ hand["Mm"]).translation
            c = hp - Vector((0, 0, 0.62 * sc))
            O[info["lantern"]].matrix_world = Matrix.Translation(c) @ Matrix.Diagonal((sc, sc, sc, 1))
            O[info["lcore"]].matrix_world = Matrix.Translation(c) @ Matrix.Diagonal((0.36 * sc, 0.36 * sc, 0.48 * sc, 1))
            ll = O[info["llight"]]
            ll.location = c
            ll.data.energy = 700.0 * (1 + 0.06 * math.sin(gt * 17))
    return Pm, G, Xg


def _hide(name):
    O = bpy.data.objects
    info = _S["chars"][name]
    for pr in info["parts"]:
        O[pr["ob"]].hide_render = True
    for lst in info["pool"].values():
        for n in lst:
            O[n].hide_render = True
    for k in ("flame", "drop", "lantern", "lcore"):
        if k in info:
            O[info[k]].hide_render = True
    for k in ("glow", "llight"):
        if k in info:
            O[info[k]].data.energy = 0.0


# ------------------------------------------------------------------ 환경 (강 수위·불·구름·비·김 ...)
def _set_hidden(names, hidden, key):
    if _S["state"].get(key) == hidden:
        return
    O = bpy.data.objects
    for n in names:
        O[n].hide_render = hidden
    _S["state"][key] = hidden


def _wrap(seed, center, size):
    return ((seed - center) % size) - size / 2 + center


def _env(scene, sh, t, T, poses):
    O = bpy.data.objects
    env = sh["env"]
    for nd in _S["mats_time"]:
        nd.outputs[0].default_value = T
    # 강 / 석호 수위
    lv = keyval(env.get("river"), t, None)
    rw = O["RiverWater"]
    if lv is None:
        rw.hide_render = True
    else:
        rw.hide_render = False
        rw.matrix_world = Matrix.Translation(bpos(0, (lv - 8.0) / 2, 0)) @ Matrix.Diagonal((44, 420, lv + 8.0, 1))
    O["MuralArt"].hide_render = not (lv is None or lv < -7.3)
    ll = keyval(env.get("lagoon"), t, 0.2)
    O["LagoonWater"].matrix_world = Matrix.Translation(bpos(92, (ll - 1.05) / 2, 0)) @ Matrix.Diagonal((120, 300, ll + 1.05, 1))
    dry = keyval(env.get("dry"), t, 0.0)
    for nd in _S["mats_dry"]:
        nd.outputs[0].default_value = dry
    _set_hidden(_S["falls"], not env.get("falls", True), "falls")
    _set_hidden(_S["leaves"], not env.get("leaves", True), "leaves")
    _set_hidden(_S["signs"], bool(sh.get("nosign")), "signs")     # 간판이 곁가지인 컷: 글씨가 일부만 걸리지 않게 간판째 뺌
    # 불 크기
    f = keyval(env.get("fire"), t, 1.0)
    lamps = env.get("lamps", 1.0)
    for i, (n, bs, kind) in enumerate(_S["flames"]):
        ob = O[n]
        fl = 1 + 0.07 * math.sin(T * 11 + i * 1.7) + 0.05 * math.sin(T * 23 + i)
        if kind == "lamp":
            s = lamps * min(f, 1.3)
        else:
            s = f
        ob.hide_render = s < 0.02
        ob.scale = (bs[0] * math.sqrt(max(s, 0.01)), bs[1] * math.sqrt(max(s, 0.01)), bs[2] * s * fl)
    burn = env.get("roofburn", False)
    for i, n in enumerate(_S["dyn"]["roof"]):
        ob = O[n]
        ob.hide_render = not burn
        if burn:
            ob.scale = (3.0, 3.0, (6.5 + i % 2) * (1 + 0.12 * math.sin(T * 9 + i * 2.1)))
    O["RoofFireLight"].data.energy = 14000.0 * (1 + 0.1 * math.sin(T * 13)) if burn else 0.0
    M = _S["mode"]
    for n in _S["lights"]:
        lo = O[n]
        tag = lo["tag"]
        base = lo.data["base_energy"]
        if tag == "FireLamps":
            lo.data.energy = base * lamps * M["lamp"] * min(f, 1.3)
        elif tag in ("FireHouses", "FireStreet"):
            lo.data.energy = base * M["lamp"] * f
        else:
            lo.data.energy = base * max(M["lamp"], 0.5)
    # 구름
    ca = keyval(env.get("clouds"), t, 1.0)
    for n, loc in _S["clouds"]:
        ob = O[n]
        ob.hide_render = ca < 0.03
        ob.scale = (ca, ca, ca)
    bpy.data.materials["M_Cloud"].node_tree.nodes["STORM"].outputs[0].default_value = env.get("storm", 0.0)
    # 붉은 선
    rv = keyval(env.get("redline"), t, 1.0)
    rl = O["RedLine"]
    rl.hide_render = rv <= 0.01
    red, stone = (0.66, 0.018, 0.012), (0.25, 0.23, 0.2)
    rl.color = tuple(stone[i] + (red[i] - stone[i]) * rv for i in range(3)) + (1.0,)
    rl["emit"] = 6.0 * rv * rv
    cam = scene.camera.matrix_world.translation
    # 비 (세상에 고정된 빗줄기를 카메라 둘레 상자에 감아서: 시차가 살아 있음)
    rain = env.get("rain", 0.0)
    ro = O["FX_Rain"]
    ro.hide_render = rain <= 0.01
    if rain > 0.01:
        n = len(_S["rain_seed"])
        use = int(n * min(rain, 1.0))
        co = []
        for i, (sx, sy, sz) in enumerate(_S["rain_seed"]):
            if i >= use:
                co += [0.0, 0.0, -2000.0]
                continue
            zz = sz - 26.0 * T
            q = (_wrap(sx + 0.12 * 26.0 * T, cam.x, 60.0), _wrap(sy, cam.y, 60.0), _wrap(zz, cam.z + 6.0, 44.0))
            if (q[0] - cam.x) ** 2 + (q[1] - cam.y) ** 2 + (q[2] - cam.z) ** 2 < 6.0:      # 렌즈에 닿는 빗줄기 빼기
                q = (0.0, 0.0, -2000.0)
            co += list(q)
        ro.data.vertices.foreach_set("co", co)
        ro.data.update()
    # 불티 (불 마을 근처, 비 오지 않을 때)
    eo = O["FX_Embers"]
    cx_r = cam.x
    emb = cx_r < -26 and rain < 0.05 and not env.get("room")
    eo.hide_render = not emb
    if emb:
        co = []
        for sx, sy, sz, ph in _S["ember_seed"]:
            zz = sz + 2.2 * T
            q = (_wrap(sx + 0.6 * math.sin(T * 0.9 + ph), cam.x, 44.0), _wrap(sy + 0.6 * math.cos(T * 0.7 + ph), cam.y, 44.0),
                 max(_wrap(zz, cam.z + 4.0, 30.0), 0.6))
            if (q[0] - cam.x) ** 2 + (q[1] - cam.y) ** 2 + (q[2] - cam.z) ** 2 < 2.25:      # 렌즈 코앞 불티 빼기
                q = (0.0, 0.0, -2000.0)
            co += list(q)
        eo.data.vertices.foreach_set("co", co)
        eo.data.update()
    # 물방울 튀기기
    so = O["FX_Splash"]
    sp = env.get("splash")
    so.hide_render = not sp
    if sp:
        co = []
        for i, (ang, rad, ph, v0) in enumerate(_S["splash_seed"]):
            x0, y0, z0 = sp[i % len(sp)]
            gy = SH.ground_y(x0, z0)
            u = ((t * 1.6 + ph) % 1.0)
            tt = u * 0.65
            hgt = 1.2 + v0 * tt - 9.8 * tt * tt
            p = bpos(x0 + math.cos(ang) * rad * u * 1.6, gy + max(hgt, 0.1), z0 + math.sin(ang) * rad * u * 1.6)
            co += list(p)
        so.data.vertices.foreach_set("co", co)
        so.data.update()
    # 마지막 빗방울
    dr = env.get("drop")
    do, ring = O["FX_Drop"], O["FX_Ring"]
    do.hide_render = ring.hide_render = True
    if dr:
        if t < dr["hit"]:
            do.hide_render = False
            do.location = bpos(dr["x"], keyval(dr["y"], t), dr["z"])
        else:
            u = (t - dr["hit"]) / 0.5
            ring.hide_render = False
            ring.location = bpos(dr["x"], -7.97, dr["z"])
            ring.scale = (0.2 + 2.5 * u, 0.2 + 2.5 * u, 1)
    # 김 기둥
    st = env.get("steam")
    so = O["FX_Steam"]
    so.hide_render = not st
    if st:
        hh = keyval(st["h"], t)
        ww = keyval(st["w"], t)
        px, py, pz = st["pos"]
        so.matrix_world = Matrix.Translation(bpos(px, py + hh / 2 - 0.5, pz)) @ Matrix.Diagonal((ww * 1.6, ww * 1.6, hh, 1))
        bpy.data.materials["M_Steam"].node_tree.nodes["STEAM_D"].outputs[0].default_value = st.get("dens", 5.0) * min(1.0, t / 0.12 + 0.2)
    # 김 뭉게 덩어리: 아래에서 계속 솟아 위로 갈수록 커짐 (위가 넓은 기둥 -> 뭉게구름)
    po = O["FX_SteamPuffs"]
    po.hide_render = not st
    if st:
        co, rad = [], []
        for u0, ang, lat, rs in _S["puff_seed"]:
            u = (u0 + t * 0.45) % 1.0
            y = py + u * hh
            r = ww * (0.1 + 0.16 * u) * rs
            off = ww * 0.22 * lat * (0.3 + u)
            p = bpos(px + math.cos(ang + u * 2.0) * off, y, pz + math.sin(ang + u * 2.0) * off)
            if (p - cam).length < r + 1.0:          # 카메라가 덩어리 속에 들어가지 않게
                r = max(0.0, (p - cam).length - 1.0)
            co += list(p)
            rad.append(r)
        po.data.vertices.foreach_set("co", co)
        po.data.attributes["rad"].data.foreach_set("value", rad)
        po.data.update()
    # 하루 팔을 따라 흐르는 빛 (75~76)
    fw = env.get("flow")
    fo, fb, fli = O["FX_FlowO"], O["FX_FlowB"], O["FX_FlowLight"]
    on = bool(fw) and any(a <= t <= b for a, b in fw) and "Haru" in poses
    fo.hide_render = fb.hide_render = not on
    fli.data.energy = 0.0
    if on:
        info = _S["chars"]["Haru"]
        Pm, G, Xg = poses["Haru"]
        bn = info["byname"]

        def wp(part, grp):
            return (Pm @ G @ Xg[grp] @ bn[part]["Mm"]).translation
        chest = (Pm @ G @ bn["UpperTorso"]["Mm"]).translation
        for ob, hand, upper, grp in ((fo, "LeftHand", "LeftUpperArm", "LA"), (fb, "RightHand", "RightUpperArm", "RA")):
            a0, a1 = wp(hand, grp), wp(upper, grp)
            co = []
            nv = len(ob.data.vertices)
            for i in range(nv):
                u = (i / nv + t * 1.3) % 1.0
                pnt = a0.lerp(a1, u / 0.7) if u < 0.7 else a1.lerp(chest, (u - 0.7) / 0.3)
                co += list(pnt + Vector((0, 0, 0.05 * math.sin(i * 2.3 + t * 9))))
            ob.data.vertices.foreach_set("co", co)
            ob.data.update()
        fli.location = chest + Vector((0, -0.8, 0.2))
        fli.data.energy = 500.0


@persistent
def film_frame(scene, depsgraph=None):
    if not _S["init"]:
        _init()
    ff = scene.frame_current + scene.frame_subframe
    T = max(ff - 1, 0) / 30.0
    i = max(0, bisect.bisect_right(_S["starts"], T + 1e-6) - 1)
    sh = _S["shots"][i]
    t = T - sh["start"]
    if _S["last"] != i:
        _light(scene, sh)
        _S["last"] = i
    _cam(scene, sh, t)
    present = set()
    poses = {}
    env = sh["env"]
    for name, a in sh["actors"].items():
        if name not in _S["chars"]:
            continue
        shw = a.get("show")
        if shw and not (shw[0] <= t <= shw[1]):
            continue
        poses[name] = _actor(name, a, t, T, env)
        present.add(name)
    for name in set(_S["chars"]) - present:
        if name in _S["vis"] or _S.get("first", True):
            _hide(name)
    _S["first"] = False
    _S["vis"] = present
    _env(scene, sh, t, T, poses)


@persistent
def film_load(_dummy=None):
    _S["init"] = False


def register():
    for lst in (bpy.app.handlers.frame_change_pre, bpy.app.handlers.load_post):
        for hnd in list(lst):
            if getattr(hnd, "__name__", "") in ("film_frame", "film_load"):
                lst.remove(hnd)
    bpy.app.handlers.frame_change_pre.append(film_frame)
    bpy.app.handlers.load_post.append(film_load)
    _S["init"] = False


register()
