"""존재하지 않는 역 — 배경 세트 모음 (Blender 5.3, 미터, z 위).
철로는 x 축을 따라 깔리고 가운데 y=0. 객차 바닥 z=FLOOR.
세트: subway_car(밤 지하철 칸), fog_platform(안개 낀 나무 플랫폼 YESTERDAY), sunflower_field(노을 해바라기 들판),
      cloud_sea(구름 위 철로), star_station(별빛 종착역). 소품: mochi(강아지), conductor_hat.
무료 자료: Poly Haven CC0 (HDRI·텍스처·모델) — 시네마틱_테스트/assets.
"""
import math
import os
import random
import sys

import bpy
from mathutils import Vector, Matrix

D = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(1, os.path.join(D, "..", "..", "거울속의메리", "film"))
import mary_world as W  # noqa: E402
from mary_world import MS, pbr  # noqa: E402
import assets  # noqa: E402

R_ = math.radians
FLOOR = 1.05            # 객차 바닥 높이 (레일 윗면 0.18 위로)
CAR_W, CAR_H = 2.9, 2.35     # 객차 안 폭·높이
CAR_L = 17.0
FONT = W.FONT


def M(name, rgb, rough=0.5, metal=0.0, emit=None, emit_str=0.0, coat=0.0):
    return W.M(name, rgb, rough, metal, emit, emit_str, coat)


def T(name, aid, tile=1.0, tint=None, var=0.12, rough_add=0.0):
    return W.T(name, aid, tile=tile, tint=tint, var=var, rough_add=rough_add)


def emit_mat(name, rgb, strength):
    m = bpy.data.materials.get(name)
    if m:
        return m
    m = pbr.flat_mat(name, pbr.srgb(*rgb), 0.5, 0.0, pbr.srgb(*rgb), strength)
    return m


def glass_mat(name="TrainGlass", tint=(0.85, 0.92, 0.95), rough=0.02):
    m = bpy.data.materials.get(name)
    if m:
        return m
    m = pbr.flat_mat(name, tint, rough, 0.0)
    bs = m.node_tree.nodes["Principled BSDF"]
    bs.inputs["Transmission Weight"].default_value = 1.0
    bs.inputs["IOR"].default_value = 1.45
    return m


def link(ob, col=None):
    (col or bpy.context.scene.collection).objects.link(ob)
    return ob


def gltf(aid, loc, rot_z=0.0, scale=1.0, name=None):
    """Poly Haven glTF 모델 불러오기 -> 최상위 빈 객체 하나로 묶어서 반환"""
    before = set(bpy.data.objects)
    bpy.ops.import_scene.gltf(filepath=assets.path(aid, "gltf"))
    new = [o for o in bpy.data.objects if o not in before]
    root = bpy.data.objects.new(name or aid, None)
    link(root)
    for o in new:
        if o.parent is None:
            o.parent = root
    root.location, root.rotation_euler, root.scale = loc, (0, 0, rot_z), (scale,) * 3
    return root


def text3d(body, size, mat, name, loc, rot=(R_(90), 0, 0), extrude=0.01, align="CENTER"):
    return W.text(body, size, mat, name, loc, rot=rot, extrude=extrude, align=align)


# ------------------------------------------------------------------ 철로
def track(x0, x1, z=0.0, name="Track", ballast=True, sleepers_mat=None, rail_mat=None):
    mb = MS.MB()
    rm = rail_mat or M("Rail", (120, 118, 116), 0.28, 0.9)
    sm = sleepers_mat or T("Sleeper", "old_planks_02", 1.0, tint=(0.55, 0.45, 0.36))
    mats = {"r": rm, "s": sm}
    L = x1 - x0
    for y in (-0.72, 0.72):
        mb.box("r", ((x0 + x1) / 2, y, z + 0.16), (L, 0.07, 0.07))
        mb.box("r", ((x0 + x1) / 2, y, z + 0.11), (L, 0.16, 0.03))
    n = int(L / 0.65)
    for i in range(n):
        x = x0 + (i + 0.5) * L / n
        mb.box("s", (x, 0, z + 0.05), (0.24, 2.4, 0.12), uvoff=(i * 0.37, 0))
    if ballast:
        bm = T("Ballast", "gravel_ground_01", 0.6, tint=(0.6, 0.58, 0.56))
        mats["b"] = bm
        mb.prism("b", [(x0, -1.9, z - 0.25), (x1, -1.9, z - 0.25), (x1, 1.9, z - 0.25), (x0, 1.9, z - 0.25)], (0, 0, 0.24))
    return mb.build(name, mats, bevel=0.004)


# ------------------------------------------------------------------ 객차 (안·밖 모두)
DOOR_LEAVES = []          # 문짝 반쪽들: dict(ob, dx, side, x, travel, car)


def set_doors(k, side=None, car=None):
    """문 열림 정도 k (0 닫힘 ~ 1 활짝). side/car 로 골라 열 수 있음"""
    for d in DOOR_LEAVES:
        if (side is None or d["side"] == side) and (car is None or d["car"] == car):
            d["ob"].location.x = d["dx"] * d["travel"] * k


def subway_car(x0=0.0, name="Car", lit=1.0, sign_text="NEXT STOP: YESTERDAY", seats=True):
    """x0~x0+CAR_L 객차. 창은 양쪽 7칸, 문 양쪽 2짝. 반환 dict: 앉는 자리, 문 위치, 창 중심 목록"""
    mb = MS.MB()
    shell = M(f"{name}_shell", (226, 228, 230), 0.32, 0.6, coat=0.3)          # 바깥 은색 철판
    stripe = M(f"{name}_stripe", (40, 120, 200), 0.35, 0.2, coat=0.4)        # 하루 정장 색 띠
    inner = M(f"{name}_inner", (236, 236, 232), 0.45, 0.0)                    # 안쪽 벽 (크림색 판)
    floor = M(f"{name}_floor", (78, 82, 92), 0.7)                              # 고무 바닥
    seat = M(f"{name}_seat", (38, 70, 140), 0.85)                              # 파란 천 의자
    seat_m = seat
    steel = M(f"{name}_steel", (210, 212, 216), 0.18, 1.0)
    light = emit_mat(f"{name}_light", (255, 246, 228), 9.0 * lit)
    dark = M(f"{name}_dark", (30, 32, 36), 0.6)
    ad = M(f"{name}_ad", (250, 196, 60), 0.5)
    glass = glass_mat()
    mats = dict(sh=shell, st=stripe, i=inner, f=floor, se=seat_m, s=steel, l=light, d=dark, ad=ad)
    X0, X1 = x0, x0 + CAR_L
    Z0, Z1 = FLOOR, FLOOR + CAR_H
    hw = CAR_W / 2
    t = 0.08                                                   # 벽 두께
    # 바닥·천장
    mb.box("f", ((X0 + X1) / 2, 0, Z0 - 0.05), (CAR_L, CAR_W + 2 * t, 0.1))
    mb.box("i", ((X0 + X1) / 2, 0, Z1 + 0.04), (CAR_L, CAR_W, 0.08))
    mb.box("sh", ((X0 + X1) / 2, 0, Z1 + 0.16), (CAR_L, CAR_W + 2 * t, 0.16))               # 지붕
    mb.box("d", ((X0 + X1) / 2, 0, Z0 - 0.42), (CAR_L - 1.0, CAR_W - 0.2, 0.62))            # 차체 아래 기계
    # 옆벽: 창 7칸(가운데 문 2짝 사이) — 세그먼트 [벽][창][벽]...
    win_z0, win_z1 = Z0 + 0.85, Z0 + 1.75
    doors = [X0 + CAR_L * 0.27, X0 + CAR_L * 0.73]
    dw = 1.3
    windows = []
    edges = [X0, doors[0] - dw / 2, doors[0] + dw / 2, doors[1] - dw / 2, doors[1] + dw / 2, X1]
    for side in (-1, 1):
        y = side * (hw + t / 2)
        for k in range(0, len(edges) - 1):
            a, b = edges[k], edges[k + 1]
            is_door = k % 2 == 1
            if is_door:
                # 문: 위 벽만, 문짝(유리 창 포함)은 따로
                mb.box("sh", ((a + b) / 2, y, Z1 - 0.08), (b - a, t, 0.16))
                for dx in (-1, 1):
                    # 문짝 반쪽 = 따로 된 물체 (열 때 x 로 dx 방향 벽 속으로 밀려 들어감)
                    cx = (a + b) / 2 + dx * dw / 4
                    lb = MS.MB()
                    lb.box("s", (cx, y, Z0 + 0.45), (dw / 2 - 0.02, t * 0.7, 0.9))
                    lb.box("s", (cx, y, Z1 - 0.3), (dw / 2 - 0.02, t * 0.7, 0.3))
                    for e in (-1, 1):
                        lb.box("s", (cx + e * (dw / 4 - 0.06), y, (Z0 + 0.9 + Z1 - 0.45) / 2), (0.1, t * 0.7, Z1 - 0.45 - Z0 - 0.9))
                    lb.box("g", (cx, y, (Z0 + 0.9 + Z1 - 0.45) / 2), (dw / 2 - 0.22, 0.012, Z1 - 0.45 - Z0 - 0.9))
                    lob = lb.build(f"{name}_leaf{k}_{side}_{dx}", {"s": mats["s"], "g": glass}, bevel=0.004)
                    DOOR_LEAVES.append(dict(ob=lob, dx=dx, side=side, x=(a + b) / 2, travel=dw / 2 - 0.04, car=name))
                    windows.append(("door", Vector((cx, y, (Z0 + 0.9 + Z1 - 0.45) / 2)), side))
                continue
            L = b - a
            nwin = max(1, int(L / 1.7))
            mb.box("sh", ((a + b) / 2, y, (Z0 + win_z0) / 2), (L, t, win_z0 - Z0))
            mb.box("sh", ((a + b) / 2, y, (win_z1 + Z1) / 2), (L, t, Z1 - win_z1))
            mb.box("st", ((a + b) / 2, y + side * 0.045, Z0 + 0.62), (L, 0.01, 0.12))
            pitch = L / nwin
            for j in range(nwin + 1):
                px = a + j * pitch
                mb.box("sh", (px, y, (win_z0 + win_z1) / 2), (0.22 if 0 < j < nwin else 0.12, t, win_z1 - win_z0))
            for j in range(nwin):
                windows.append(("win", Vector((a + (j + 0.5) * pitch, y, (win_z0 + win_z1) / 2)), side))
            # 안쪽 판 (창 아래·위)
            yi = side * (hw - 0.005)
            mb.box("i", ((a + b) / 2, yi, (Z0 + win_z0) / 2), (L, 0.01, win_z0 - Z0))
            mb.box("i", ((a + b) / 2, yi, (win_z1 + Z1) / 2), (L, 0.01, Z1 - win_z1))
            # 긴 의자
            if seats:
                sx0, sx1 = a + 0.25, b - 0.25
                mb.box("se", ((sx0 + sx1) / 2, side * (hw - 0.28), Z0 + 0.42), (sx1 - sx0, 0.5, 0.1))
                mb.box("se", ((sx0 + sx1) / 2, side * (hw - 0.06), Z0 + 0.72), (sx1 - sx0, 0.08, 0.55), Matrix.Rotation(R_(-8 * side), 3, "X"))
                mb.box("s", ((sx0 + sx1) / 2, side * (hw - 0.3), Z0 + 0.19), (sx1 - sx0, 0.42, 0.36))
                for px in (sx0, sx1):                                        # 의자 끝 칸막이 봉
                    mb.box("s", (px, side * (hw - 0.3), Z0 + 0.7), (0.035, 0.55, 0.035))
                    mb.cyl("s", (px, side * (hw - 0.55), Z0 + (CAR_H) / 2), 0.02, CAR_H, 10)
            # 광고 띠 (창 위)
            mb.box("ad", ((a + b) / 2, side * (hw - 0.02), win_z1 + 0.22), (L - 0.3, 0.012, 0.26))
    # 앞·뒤 벽 (가운데 통로 문)
    for ex, sgn in ((X0, 1), (X1, -1)):
        mb.box("sh", (ex, -hw + 0.55, (Z0 + Z1) / 2), (t, 1.1 + 2 * t, CAR_H))
        mb.box("sh", (ex, hw - 0.55, (Z0 + Z1) / 2), (t, 1.1 + 2 * t, CAR_H))
        mb.box("sh", (ex, 0, Z1 - 0.2), (t, 0.7, 0.4))
        mb.box("d", (ex - sgn * 0.02, 0, Z0 + 0.95), (0.03, 0.7, 1.9))        # 연결문 (어두운 유리 느낌)
    # 천장 조명 2줄, 손잡이 봉
    for y in (-0.62, 0.62):
        mb.box("l", ((X0 + X1) / 2, y, Z1 - 0.02), (CAR_L - 0.8, 0.16, 0.025))
        mb.cyl("s", ((X0 + X1) / 2, y * 1.25, Z1 - 0.28), 0.018, CAR_L - 0.6, 10, axis="x")
        for k in range(int((CAR_L - 1) / 0.42)):
            hx = X0 + 0.6 + k * 0.42
            mb.cyl("s", (hx, y * 1.25, Z1 - 0.4), 0.007, 0.22, 6)
            mb.box("d", (hx, y * 1.25, Z1 - 0.55), (0.11, 0.025, 0.11))
    # 세로 봉 (문 앞)
    for dx in doors:
        for y in (-0.35, 0.35):
            mb.cyl("s", (dx, y, (Z0 + Z1) / 2), 0.02, CAR_H, 12)
    ob = mb.build(name, mats, bevel=0.006)
    # 창 유리 (따로: 투명)
    gb = MS.MB()
    for kind, c, side in windows:
        if kind == "win":
            gb.box("g", tuple(c), (1.5, 0.012, win_z1 - win_z0 - 0.04))
    gob = gb.build(name + "_glass", {"g": glass})
    gob.visible_shadow = False
    # 행선 표시 LED (차 끝 위, 앞쪽 벽 안)
    sign_bg = M("LEDbg", (8, 8, 10), 0.4)
    led = emit_mat("LEDtxt", (255, 120, 30), 6.0)
    sb = MS.MB()
    sb.box("b", (X1 - 0.06, 0, Z1 - 0.18), (0.04, 1.2, 0.22))
    sbo = sb.build(name + "_signbox", {"b": sign_bg})
    st = text3d(sign_text, 0.1, led, name + "_signtxt", (X1 - 0.085, 0, Z1 - 0.19), rot=(R_(90), 0, R_(-90)), extrude=0.002)
    return dict(ob=ob, glass=gob, sign=st, doors=doors, windows=windows, x0=X0, x1=X1, z0=Z0, z1=Z1,
                seat_z=Z0 + 0.47, seat_y=hw - 0.33)


def train(x0, n=3, name="Train", **k):
    cars = [subway_car(x0 + i * (CAR_L + 0.6), f"{name}{i}", **k) for i in range(n)]
    # 맨 앞 머리 (둥근 앞판 + 전조등)
    hx = x0 + n * (CAR_L + 0.6) - 0.6
    mb = MS.MB()
    shell = bpy.data.materials[f"{name}0_shell"]
    head = emit_mat("Headlight", (255, 244, 210), 40.0)
    mb.box("sh", (hx + 0.45, 0, FLOOR + 0.8), (0.9, CAR_W + 0.1, 1.9), Matrix.Rotation(R_(-12), 3, "Y"))
    for y in (-0.9, 0.9):
        mb.cyl("h", (hx + 0.95, y, FLOOR + 0.25), 0.11, 0.05, 16, axis="x")
    mb.build(name + "_nose", {"sh": shell, "h": head}, bevel=0.03)
    return cars


# ------------------------------------------------------------------ 밖에서 스쳐 가는 도시 불빛 (지하철 창밖)
def city_lights(x0, x1, y_side, name="CityLights", seed=3):
    """창밖 먼 곳의 건물 불빛 판: 창문 격자 발광 + 어두운 건물 실루엣 (밤)"""
    rnd = random.Random(seed)
    mb = MS.MB()
    bld = M("CityBld", (16, 18, 26), 0.8)
    wins = [emit_mat(f"CityWin{i}", c, s) for i, (c, s) in enumerate([((255, 214, 150), 5.0), ((200, 226, 255), 4.0), ((255, 180, 110), 6.0)])]
    mats = {"b": bld, "w0": wins[0], "w1": wins[1], "w2": wins[2]}
    x = x0
    while x < x1:
        w = rnd.uniform(6, 16)
        h = rnd.uniform(10, 45)
        d = rnd.uniform(25, 80)
        y = y_side * d
        mb.box("b", (x + w / 2, y, h / 2), (w, 6, h))
        for fz in range(2, int(h / 3.2)):
            for fx in range(int(w / 2.2)):
                if rnd.random() < 0.38:
                    mb.box(rnd.choice(["w0", "w1", "w2"]), (x + 1.1 + fx * 2.2, y - y_side * 3.02, fz * 3.2), (1.1, 0.02, 1.4))
        x += w + rnd.uniform(1, 6)
    return mb.build(name, mats)


# ------------------------------------------------------------------ 안개 플랫폼
def fog_platform(x0=-30.0, x1=30.0, side=1, name="Plat"):
    """철로 옆(y = side 쪽) 낡은 나무 플랫폼, 지붕 있는 대합실, 기름 등불, 역 이름판 YESTERDAY, 3:33 멈춘 시계"""
    py0 = side * 1.75
    pw = 4.2
    yc = py0 + side * pw / 2
    deck = T("PlatDeck", "old_planks_02", 1.0, tint=(0.62, 0.55, 0.48))
    post = T("PlatPost", "old_planks_02", 1.0, tint=(0.4, 0.33, 0.27))
    roof = T("PlatRoof", "painted_metal_shutter", 0.8, tint=(0.45, 0.5, 0.48))
    mb = MS.MB()
    mats = {"d": deck, "p": post, "r": roof}
    mb.box("d", ((x0 + x1) / 2, yc, FLOOR - 0.06), (x1 - x0, pw, 0.12))
    n = int((x1 - x0) / 0.9)
    for i in range(n):                                                  # 받침 기둥
        x = x0 + (i + 0.5) * (x1 - x0) / n
        for yy in (py0 + side * 0.2, py0 + side * (pw - 0.2)):
            mb.box("p", (x, yy, (FLOOR - 0.12) / 2), (0.16, 0.16, FLOOR - 0.12))
    mb.box("p", ((x0 + x1) / 2, py0 + side * 0.06, FLOOR - 0.3), (x1 - x0, 0.12, 0.36))     # 가장자리 판
    # 대합실 지붕 (가운데 18m)
    rx0, rx1 = -9.0, 9.0
    for x in range(int(rx0), int(rx1) + 1, 3):
        mb.box("p", (x, py0 + side * (pw - 0.5), FLOOR + 1.6), (0.18, 0.18, 3.2))
        if abs(x) >= 9:                                   # 앞줄 기둥은 양 끝만 (가운데는 배우·카메라 자리)
            mb.box("p", (x, py0 + side * 1.0, FLOOR + 1.45), (0.16, 0.16, 2.9))
    mb.box("r", ((rx0 + rx1) / 2, yc, FLOOR + 3.2), (rx1 - rx0 + 1.2, pw + 0.8, 0.1), Matrix.Rotation(R_(-7 * side), 3, "X"))
    mb.box("p", ((rx0 + rx1) / 2, py0 + side * (pw - 0.5), FLOOR + 3.1), (rx1 - rx0, 0.2, 0.2))
    mb.box("p", ((rx0 + rx1) / 2, py0 + side * 1.0, FLOOR + 2.85), (rx1 - rx0, 0.2, 0.2))
    # 대합실 뒤 판벽
    mb.box("p", ((rx0 + rx1) / 2 + 2, py0 + side * (pw - 0.1), FLOOR + 1.3), (10, 0.08, 2.6))
    ob = mb.build(name, mats, bevel=0.01)
    # 이름판: 두 기둥 사이에 흰 판 + 검은 글자 (철로 쪽을 봄)
    signbg = M("SignBG", (236, 232, 220), 0.6)
    signink = M("SignInk", (18, 18, 20), 0.5)
    sx = 1.5                                          # 뒤 기둥(x=0, 3) 사이
    sy = py0 + side * (pw - 0.2)                      # 뒤 판벽 바로 앞 (플랫폼에서 읽힘)
    sm = MS.MB()
    sm.box("b", (sx, sy, FLOOR + 2.2), (2.8, 0.06, 0.62))
    sm.box("p", (sx - 1.25, sy + side * 0.04, FLOOR + 1.2), (0.08, 0.08, 2.4))
    sm.box("p", (sx + 1.25, sy + side * 0.04, FLOOR + 1.2), (0.08, 0.08, 2.4))
    sm.build(name + "_signboard", {"b": signbg, "p": post})
    sign = text3d("YESTERDAY", 0.36, signink, name + "_signtxt", (sx, sy - side * 0.035, FLOOR + 2.18), rot=(R_(90), 0, 0), extrude=0.005)
    clock = clock_face("PlatClock", (sx - 3.0, sy - side * 0.02, FLOOR + 2.3), 0.36, 3, 33, face_rz=0.0)
    # 기름 등불 (모델) + 빛
    lamps = []
    for x in (-7.5, -1.5, 4.5, 10.5, -13.5, 16.5):
        lp = Vector((x, py0 + side * 1.0, FLOOR + 2.35))
        try:
            gltf("vintage_oil_lamp", lp - Vector((0, 0, 0.25)), 0.0, 1.0, f"Lamp{x}")
        except Exception:
            pass
        ld = bpy.data.lights.new(f"LampL{x}", "POINT")
        ld.energy, ld.color, ld.shadow_soft_size = 60, (1.0, 0.68, 0.36), 0.08
        lo = bpy.data.objects.new(f"LampL{x}", ld)
        lo.location = lp
        link(lo)
        lamps.append(lo)
    try:
        gltf("painted_wooden_bench", (-4.0, py0 + side * (pw - 0.9), FLOOR), R_(180) if side > 0 else 0.0, 1.0, "Bench1")
        gltf("painted_wooden_bench", (7.0, py0 + side * (pw - 0.9), FLOOR), R_(180) if side > 0 else 0.0, 1.0, "Bench2")
    except Exception:
        pass
    return dict(ob=ob, sign=sign, clock=clock, lamps=lamps, y_edge=py0, y_mid=yc, sign_x=sx, sign_y=sy)


def clock_face(name, loc, r, hh, mm, face_rz=0.0):
    mb = MS.MB()
    rim = M("ClockRim", (30, 30, 32), 0.3, 0.8)
    face = emit_mat("ClockFace", (250, 246, 230), 0.8)
    ink = M("ClockInk", (14, 14, 16), 0.4)
    mb.cyl("r", (0, 0, 0), r + 0.04, 0.08, 32, axis="y")
    mb.cyl("f", (0, -0.042, 0), r, 0.005, 32, axis="y")
    for i in range(12):
        a = 2 * math.pi * i / 12
        mb.box("i", (math.sin(a) * r * 0.85, -0.047, math.cos(a) * r * 0.85), (0.02, 0.004, 0.06), Matrix.Rotation(-a, 3, "Y"))
    am = 2 * math.pi * mm / 60
    ah = 2 * math.pi * ((hh % 12) + mm / 60) / 12
    for a, ln, w in ((am, r * 0.8, 0.022), (ah, r * 0.5, 0.035)):
        mb.box("i", (math.sin(a) * ln / 2, -0.05, math.cos(a) * ln / 2), (w, 0.004, ln), Matrix.Rotation(-a, 3, "Y"))
    ob = mb.build(name, {"r": rim, "f": face, "i": ink})
    ob.location = loc
    ob.rotation_euler = (0, 0, face_rz)
    return ob


# ------------------------------------------------------------------ 해바라기 (기하 노드 흩뿌리기)
def sunflower_proto(name="SunflowerProto"):
    mb = MS.MB()
    stem = M("SfStem", (64, 118, 40), 0.6)
    leaf = M("SfLeaf", (70, 132, 44), 0.55)
    petal = M("SfPetal", (255, 196, 20), 0.45)
    disk = M("SfDisk", (70, 40, 18), 0.8)
    H = 1.0
    mb.cyl("s", (0, 0, H / 2), 0.018, H, 6)
    for k, (z, a) in enumerate(((0.35, 0), (0.55, 140), (0.75, 260))):
        R = Matrix.Rotation(R_(a), 3, "Z") @ Matrix.Rotation(R_(35), 3, "X")
        mb.box("l", tuple(Vector((0, 0, z)) + R @ Vector((0, -0.12, 0))), (0.13, 0.22, 0.008), R)
    # 머리: 앞(-y)을 봄, 살짝 숙임
    Rh = Matrix.Rotation(R_(-18), 3, "X")
    c = Vector((0, -0.03, H + 0.02))
    mb.cyl("d", tuple(c), 0.085, 0.03, 18, axis="y")
    for i in range(18):
        a = 2 * math.pi * i / 18
        Rp = Rh @ Matrix.Rotation(-a, 3, "Y")
        mb.box("p", tuple(c + Rp @ Vector((0, 0.005, 0.13))), (0.045, 0.006, 0.1), Rp)
    ob = mb.build(name, {"s": stem, "l": leaf, "p": petal, "d": disk})
    ob.hide_render = True
    ob.hide_viewport = True
    return ob


def scatter(ground, proto, density, scale=(0.8, 1.25), name="Scatter", seed=0, face_dir=None, mask_fn=None):
    """기하 노드로 ground 표면에 proto 를 흩뿌림 (회전 z 랜덤, 크기 랜덤)."""
    md = ground.modifiers.new(name, "NODES")
    ng = bpy.data.node_groups.new(name, "GeometryNodeTree")
    md.node_group = ng
    ng.interface.new_socket("Geometry", in_out="INPUT", socket_type="NodeSocketGeometry")
    ng.interface.new_socket("Geometry", in_out="OUTPUT", socket_type="NodeSocketGeometry")
    N, L = ng.nodes, ng.links
    gi, go = N.new("NodeGroupInput"), N.new("NodeGroupOutput")
    dist = N.new("GeometryNodeDistributePointsOnFaces")
    dist.distribute_method = "POISSON"
    dist.inputs["Density Max"].default_value = density
    dist.inputs["Distance Min"].default_value = 0.22
    dist.inputs["Seed"].default_value = seed
    oi = N.new("GeometryNodeObjectInfo")
    oi.inputs["Object"].default_value = proto
    oi.transform_space = "ORIGINAL"
    inst = N.new("GeometryNodeInstanceOnPoints")
    rv = N.new("FunctionNodeRandomValue")
    rv.data_type = "FLOAT"
    rv.inputs["Min"].default_value, rv.inputs["Max"].default_value = scale
    rr = N.new("FunctionNodeRandomValue")
    rr.data_type = "FLOAT_VECTOR"
    rr.inputs["Min"].default_value = (R_(-6), R_(-6), R_(-35) if face_dir is not None else -math.pi)
    rr.inputs["Max"].default_value = (R_(6), R_(6), R_(35) if face_dir is not None else math.pi)
    if face_dir is not None:
        add = N.new("ShaderNodeVectorMath")
        add.operation = "ADD"
        add.inputs[1].default_value = (0, 0, face_dir)
        L.new(rr.outputs["Value"], add.inputs[0])
        rot_out = add.outputs[0]
    else:
        rot_out = rr.outputs["Value"]
    rot_s = N.new("FunctionNodeEulerToRotation") if "FunctionNodeEulerToRotation" in dir(bpy.types) else None
    join = N.new("GeometryNodeJoinGeometry")
    real = N.new("GeometryNodeRealizeInstances") if False else None
    L.new(gi.outputs[0], dist.inputs["Mesh"])
    L.new(dist.outputs["Points"], inst.inputs["Points"])
    L.new(oi.outputs["Geometry"], inst.inputs["Instance"])
    L.new(rv.outputs["Value"], inst.inputs["Scale"])
    if rot_s:
        L.new(rot_out, rot_s.inputs[0])
        L.new(rot_s.outputs[0], inst.inputs["Rotation"])
    else:
        L.new(rot_out, inst.inputs["Rotation"])
    if mask_fn is not None:
        dg = N.new("GeometryNodeDeleteGeometry")
        dg.domain = "POINT"
        inv = N.new("FunctionNodeBooleanMath")
        inv.operation = "NOT"
        L.new(mask_fn(N, L), inv.inputs[0])
        L.new(inv.outputs[0], dg.inputs["Selection"])
        L.remove([lk for lk in L if lk.to_node == inst and lk.to_socket.name == "Points"][0])
        L.new(dist.outputs["Points"], dg.inputs["Geometry"])
        L.new(dg.outputs[0], inst.inputs["Points"])
    L.new(gi.outputs[0], join.inputs[0])
    L.new(inst.outputs[0], join.inputs[0])
    L.new(join.outputs[0], go.inputs[0])
    return md


def ground_plane(name, size, mat, z=0.0, subdiv=0, center=(0, 0)):
    mb = MS.MB()
    sx, sy = size
    cx, cy = center
    mb.poly("g", [(cx - sx / 2, cy - sy / 2, z), (cx + sx / 2, cy - sy / 2, z), (cx + sx / 2, cy + sy / 2, z), (cx - sx / 2, cy + sy / 2, z)],
            [(0, 0), (sx, 0), (sx, sy), (0, sy)])
    ob = mb.build(name, {"g": mat})
    if subdiv:
        md = ob.modifiers.new("Sub", "SUBSURF")
        md.subdivision_type = "SIMPLE"
        md.levels = md.render_levels = subdiv
    return ob


def hills(name, mat, center=(0, 0), size=600, res=120, amp=18.0, flat_r=60.0, seed=4, z=0.0):
    """멀리 둘러싼 낮은 언덕 (가운데 flat_r 안은 평평)"""
    import terrain as TR
    me = bpy.data.meshes.new(name)
    vs, fs = [], []
    for j in range(res + 1):
        for i in range(res + 1):
            x = center[0] + (i / res - 0.5) * size
            y = center[1] + (j / res - 0.5) * size
            r = math.hypot(x - center[0], y - center[1])
            k = TR.smooth(flat_r, flat_r * 2.5, r)
            vs.append((x, y, z + k * amp * TR.fbm(x * 0.006, y * 0.006, 5, seed)))
    for j in range(res):
        for i in range(res):
            a = j * (res + 1) + i
            fs.append((a, a + 1, a + res + 2, a + res + 1))
    me.from_pydata(vs, [], fs)
    me.uv_layers.new(name="UVMap")
    for p in me.polygons:
        p.use_smooth = True
    me.materials.append(mat)
    ob = bpy.data.objects.new(name, me)
    link(ob)
    return ob


def sunflower_field(center=(0, 0), size=(260, 260), track_clear=2.6, name="Sf"):
    grass = T("SfGround", "leafy_grass", 2.0, tint=(0.62, 0.7, 0.36))
    g = ground_plane(name + "_ground", size, grass, z=-0.02, center=center)
    proto = sunflower_proto()

    def mask(N, L):
        pos = N.new("GeometryNodeInputPosition")
        sep = N.new("ShaderNodeSeparateXYZ")
        L.new(pos.outputs[0], sep.inputs[0])
        ab = N.new("ShaderNodeMath")
        ab.operation = "ABSOLUTE"
        L.new(sep.outputs[1], ab.inputs[0])
        gt = N.new("ShaderNodeMath")
        gt.operation = "GREATER_THAN"
        gt.inputs[1].default_value = track_clear
        L.new(ab.outputs[0], gt.inputs[0])
        return gt.outputs[0]
    scatter(g, proto, 9.0, (0.95, 1.35), name + "_flowers", seed=7, face_dir=R_(0), mask_fn=mask)
    far = hills(name + "_hills", T("SfHill", "leafy_grass", 6.0, tint=(0.5, 0.6, 0.3)), center, 900, 90, 30.0, 140)
    return dict(ground=g, proto=proto, hills=far)


# ------------------------------------------------------------------ 구름 바다 (부피)
def cloud_volume(name="CloudSea", center=(0, 0, -6), size=(700, 700, 14), density=2.2, color=(1.0, 0.86, 0.82)):
    m = bpy.data.materials.new(name)
    m.use_nodes = True
    nt = m.node_tree
    N, L = nt.nodes, nt.links
    for n in list(N):
        N.remove(n)
    out = N.new("ShaderNodeOutputMaterial")
    vol = N.new("ShaderNodeVolumePrincipled")
    vol.inputs["Color"].default_value = color + (1,)
    vol.inputs["Anisotropy"].default_value = 0.35
    tc = N.new("ShaderNodeTexCoord")
    mp = N.new("ShaderNodeMapping")
    mp.inputs["Scale"].default_value = (1.0, 1.0, 2.2)
    nz = N.new("ShaderNodeTexNoise")
    nz.inputs["Scale"].default_value = 3.2
    nz.inputs["Detail"].default_value = 8.0
    nz.inputs["Roughness"].default_value = 0.62
    L.new(tc.outputs["Generated"], mp.inputs["Vector"])
    L.new(mp.outputs[0], nz.inputs["Vector"])
    # 높이 그라데이션: 아래 진하고 위로 갈수록 0 (구름 윗면이 울퉁불퉁)
    sep = N.new("ShaderNodeSeparateXYZ")
    L.new(tc.outputs["Generated"], sep.inputs[0])
    sub = N.new("ShaderNodeMath")
    sub.operation = "SUBTRACT"
    L.new(nz.outputs["Fac"], sub.inputs[0])
    mul = N.new("ShaderNodeMath")
    mul.operation = "MULTIPLY"
    mul.inputs[1].default_value = 0.55
    L.new(sep.outputs[2], mul.inputs[0])
    L.new(mul.outputs[0], sub.inputs[1])
    ramp = N.new("ShaderNodeMapRange")
    ramp.inputs["From Min"].default_value = 0.18
    ramp.inputs["From Max"].default_value = 0.32
    ramp.inputs["To Min"].default_value = 0.0
    ramp.inputs["To Max"].default_value = density
    L.new(sub.outputs[0], ramp.inputs["Value"])
    L.new(ramp.outputs[0], vol.inputs["Density"])
    L.new(vol.outputs[0], out.inputs["Volume"])
    mb = MS.MB()
    mb.box("v", center, size)
    ob = mb.build(name, {"v": m})
    ob.visible_shadow = True
    return ob


def sky_track(x0, x1, z, name="SkyTrack"):
    """구름 위 떠 있는 철로: 철로 + 아래 철골 받침 (가늘게)"""
    tr = track(x0, x1, z, name, ballast=False)
    mb = MS.MB()
    steel = M("SkySteel", (60, 62, 70), 0.4, 0.9)
    mb.box("s", ((x0 + x1) / 2, 0, z - 0.25), (x1 - x0, 2.2, 0.3))
    for x in range(int(x0), int(x1), 12):
        mb.box("s", (x, 0, z - 6), (0.5, 0.5, 11.5))
    mb.build(name + "_steel", {"s": steel})
    return tr


# ------------------------------------------------------------------ 별빛 종착역
def star_station(x0=-12.0, x1=12.0, side=1, name="Star"):
    """떠 있는 하얀 돌 플랫폼 + 등불 기둥, 주변에 떨어지는 별(발광 줄)"""
    py0 = side * 1.75
    pw = 5.0
    yc = py0 + side * pw / 2
    stone = M("StarStone", (238, 240, 250), 0.25, 0.0, coat=0.6)
    trim = M("StarTrim", (230, 210, 150), 0.3, 0.8)
    mb = MS.MB()
    mb.box("s", ((x0 + x1) / 2, yc, FLOOR - 0.2), (x1 - x0, pw, 0.4))
    mb.box("t", ((x0 + x1) / 2, py0 + side * 0.04, FLOOR + 0.01), (x1 - x0, 0.12, 0.02))
    # 아래로 갈수록 좁아지는 떠 있는 바위 (역피라미드)
    mb.prism("s", [(x0 + 1, py0 + side * 0.6, FLOOR - 0.4), (x1 - 1, py0 + side * 0.6, FLOOR - 0.4),
                   (x1 - 1, py0 + side * (pw - 0.6), FLOOR - 0.4), (x0 + 1, py0 + side * (pw - 0.6), FLOOR - 0.4)], (0, 0, -0.01))
    ob = mb.build(name, {"s": stone, "t": trim}, bevel=0.02)
    glow = emit_mat("StarLantern", (255, 226, 160), 14.0)
    pm = M("StarPole", (40, 40, 52), 0.3, 0.9)
    lb = MS.MB()
    for x in range(int(x0) + 2, int(x1), 5):
        lb.cyl("p", (x, py0 + side * (pw - 0.6), FLOOR + 1.3), 0.04, 2.6, 10)
        lb.box("g", (x, py0 + side * (pw - 0.6), FLOOR + 2.65), (0.22, 0.22, 0.3))
    lb.build(name + "_lanterns", {"p": pm, "g": glow})
    return dict(ob=ob, y_edge=py0, y_mid=yc)


def falling_stars(center, n=160, spread=(160, 160, 60), name="FallingStars", seed=5):
    rnd = random.Random(seed)
    mb = MS.MB()
    cols = [emit_mat(f"Star{i}", c, s) for i, (c, s) in enumerate([((255, 250, 235), 30), ((200, 220, 255), 26), ((255, 214, 150), 24)])]
    mats = {f"s{i}": c for i, c in enumerate(cols)}
    for _ in range(n):
        p = Vector((center[0] + rnd.uniform(-1, 1) * spread[0], center[1] + rnd.uniform(0.15, 1) * spread[1],
                    center[2] + rnd.uniform(0.0, 1) * spread[2]))
        L = rnd.uniform(2.0, 9.0)
        Rm = Matrix.Rotation(R_(rnd.uniform(25, 45)), 3, "Y")
        mb.box(f"s{rnd.randrange(3)}", tuple(p), (0.06, 0.06, L), Rm)
    ob = mb.build(name, mats)
    ob.visible_shadow = False
    return ob


# ------------------------------------------------------------------ 강아지 Mochi (로블록스풍 블록 시바)
def mochi(loc, yaw=0.0, scale=1.0, name="Mochi"):
    fur = M("MochiFur", (232, 170, 92), 0.75)
    cream = M("MochiCream", (250, 240, 222), 0.75)
    dark = M("MochiDark", (24, 20, 20), 0.35)
    pink = M("MochiTongue", (240, 120, 130), 0.5)
    red = M("MochiCollar", (210, 40, 40), 0.4)
    root = bpy.data.objects.new(name, None)
    link(root)
    parts = {}

    def part(key, build, pivot):
        mb = MS.MB()
        build(mb)
        ob = mb.build(f"{name}_{key}", {"f": fur, "c": cream, "d": dark, "p": pink, "r": red}, bevel=0.012)
        ob.parent = root
        ob.location = pivot
        parts[key] = ob
        return ob
    part("body", lambda mb: (mb.box("f", (0, 0, 0), (0.32, 0.6, 0.3)), mb.box("c", (0, -0.05, -0.12), (0.26, 0.42, 0.07))), (0, 0, 0.36))
    part("head", lambda mb: (mb.box("f", (0, 0, 0), (0.3, 0.28, 0.27)), mb.box("c", (0, -0.17, -0.05), (0.18, 0.12, 0.12)),
                             mb.box("d", (0, -0.235, -0.02), (0.06, 0.02, 0.05)),
                             mb.box("d", (-0.075, -0.142, 0.04), (0.045, 0.01, 0.055)), mb.box("d", (0.075, -0.142, 0.04), (0.045, 0.01, 0.055)),
                             mb.box("f", (-0.1, 0.0, 0.18), (0.08, 0.06, 0.1)), mb.box("f", (0.1, 0.0, 0.18), (0.08, 0.06, 0.1)),
                             mb.box("p", (0, -0.2, -0.11), (0.06, 0.04, 0.02)), mb.box("r", (0, 0.05, -0.15), (0.31, 0.12, 0.04))), (0, -0.36, 0.56))
    for k, (x, y) in enumerate(((-0.11, -0.2), (0.11, -0.2), (-0.11, 0.2), (0.11, 0.2))):
        part(f"leg{k}", lambda mb: (mb.box("f", (0, 0, -0.1), (0.09, 0.09, 0.22)), mb.box("c", (0, 0, -0.19), (0.095, 0.1, 0.05))), (x, y, 0.24))
    part("tail", lambda mb: (mb.box("f", (0, 0.05, 0.08), (0.1, 0.1, 0.18)), mb.box("c", (0, 0.07, 0.17), (0.09, 0.09, 0.06))), (0, 0.3, 0.46))
    root.location = loc
    root.rotation_euler = (0, 0, yaw)
    root.scale = (scale,) * 3
    return dict(root=root, **parts)


def conductor_hat(ch, rgb=(28, 34, 58)):
    """역무원 모자 (챙이 깊어 얼굴이 그림자에 묻힘)"""
    hs = W.S * ch.scale if hasattr(ch, "scale") else W.S
    mb = MS.MB()
    cap = M("CondCap", rgb, 0.5)
    band = M("CondBand", (200, 170, 70), 0.3, 0.8)
    mb.cyl("c", (0, 0, hs * 0.72), hs * 0.66, hs * 0.32, 24)
    mb.cyl("c", (0, -hs * 0.18, hs * 0.58), hs * 0.72, hs * 0.04, 24)
    mb.cyl("b", (0, 0, hs * 0.6), hs * 0.665, hs * 0.07, 24)
    ob = mb.build(f"{ch.name}_hat", {"c": cap, "b": band})
    ob.parent = ch.head
    return ob


# ------------------------------------------------------------------ 2026-12-03 v2: 몽실몽실 구름 (만화풍, 표면 + 서브서피스)
def puff_proto(name="PuffProto"):
    me = bpy.data.meshes.new(name)
    import bmesh
    bm = bmesh.new()
    bmesh.ops.create_icosphere(bm, subdivisions=3, radius=1.0)
    bm.to_mesh(me)
    bm.free()
    for p in me.polygons:
        p.use_smooth = True
    ob = bpy.data.objects.new(name, me)
    link(ob)
    ob.hide_render = ob.hide_viewport = True
    return ob


def cloud_mat(name="PuffCloud", color=(1.0, 0.97, 0.96), sss=(1.0, 0.78, 0.74)):
    m = bpy.data.materials.get(name)
    if m:
        return m
    m = pbr.flat_mat(name, color, 0.9, 0.0)
    bs = m.node_tree.nodes["Principled BSDF"]
    bs.inputs["Subsurface Weight"].default_value = 0.6
    bs.inputs["Subsurface Radius"].default_value = sss
    bs.inputs["Subsurface Scale"].default_value = 2.0
    bs.inputs["Specular IOR Level"].default_value = 0.1
    return m


def puff_clouds(center=(0, 0), size=(700, 700), z=-5.0, mat=None, name="Puffs", seed=3, clear_y=4.0, r=(2.5, 9.0), density=0.03):
    """평면 위에 공 모양 구름을 겹겹이 흩뿌림 -> 울퉁불퉁한 구름 바다 윗면. 철로 아래(|y|<clear_y)는 조금 낮게."""
    mat = mat or cloud_mat()
    base_m = cloud_mat(name + "_base")
    g = ground_plane(name + "_base", size, base_m, z=z - 1.5, center=center)
    proto = puff_proto(name + "_proto")
    proto.data.materials.append(mat)
    host = ground_plane(name + "_host", size, mat, z=z, center=center)
    host.hide_render = False

    def mask(N, L):
        pos = N.new("GeometryNodeInputPosition")
        sep = N.new("ShaderNodeSeparateXYZ")
        L.new(pos.outputs[0], sep.inputs[0])
        ab = N.new("ShaderNodeMath")
        ab.operation = "ABSOLUTE"
        L.new(sep.outputs[1], ab.inputs[0])
        gt = N.new("ShaderNodeMath")
        gt.operation = "GREATER_THAN"
        gt.inputs[1].default_value = clear_y
        L.new(ab.outputs[0], gt.inputs[0])
        return gt.outputs[0]
    md = scatter(host, proto, density, r, name + "_s", seed=seed, mask_fn=mask)
    # 호스트 평면 자체는 안 보이게: 기하 노드에서 원래 메시 대신 인스턴스만 (join 의 원본 입력 끊기)
    ng = md.node_group
    jn = [n for n in ng.nodes if n.bl_idname == "GeometryNodeJoinGeometry"][0]
    for lk in list(ng.links):
        if lk.to_node == jn and lk.from_node.bl_idname == "NodeGroupInput":
            ng.links.remove(lk)
    # 두 번째 층 (작은 공, 조금 위) — 윗면을 더 울퉁불퉁하게
    host2 = ground_plane(name + "_host2", size, mat, z=z + 1.2, center=center)
    md2 = scatter(host2, proto, density * 2.2, (r[0] * 0.5, r[1] * 0.55), name + "_s2", seed=seed + 11, mask_fn=mask)
    ng2 = md2.node_group
    jn2 = [n for n in ng2.nodes if n.bl_idname == "GeometryNodeJoinGeometry"][0]
    for lk in list(ng2.links):
        if lk.to_node == jn2 and lk.from_node.bl_idname == "NodeGroupInput":
            ng2.links.remove(lk)
    return dict(base=g, host=host, host2=host2)


def shooting_stars(center, n=26, spread=(140, 60, 50), name="ShootingStars", seed=8):
    """별똥별: 머리는 밝고 꼬리로 갈수록 가늘어지는 대각선 빛줄기 (원뿔), 방향 통일"""
    rnd = random.Random(seed)
    mb = MS.MB()
    head = emit_mat("ShootHead", (255, 252, 240), 60)
    tail = emit_mat("ShootTail", (190, 214, 255), 14)
    mats = {"h": head, "t": tail}
    Rm = Matrix.Rotation(R_(-35), 3, "Y") @ Matrix.Rotation(R_(10), 3, "X")
    for _ in range(n):
        p = Vector((center[0] + rnd.uniform(-1, 1) * spread[0], center[1] + rnd.uniform(0.2, 1) * spread[1],
                    center[2] + rnd.uniform(0.1, 1) * spread[2]))
        L = rnd.uniform(5, 16)
        w = rnd.uniform(0.05, 0.12)
        tip = p + Rm @ Vector((0, 0, L))
        mb.poly("t", [tuple(p + Rm @ Vector((-w, 0, 0))), tuple(p + Rm @ Vector((w, 0, 0))), tuple(tip)])
        mb.poly("t", [tuple(p + Rm @ Vector((0, -w, 0))), tuple(p + Rm @ Vector((0, w, 0))), tuple(tip)])
        mb.box("h", tuple(p), (w * 2.2, w * 2.2, w * 2.2))
    ob = mb.build(name, mats)
    ob.visible_shadow = False
    return ob


def star_dust(center, n=900, spread=(120, 90, 50), name="StarDust", seed=12):
    """플랫폼 주변 공중에 떠 있는 작은 별 알갱이"""
    rnd = random.Random(seed)
    mb = MS.MB()
    cols = {f"d{i}": emit_mat(f"Dust{i}", c, s) for i, (c, s) in enumerate([((255, 248, 220), 40), ((180, 210, 255), 34), ((255, 200, 140), 30)])}
    for _ in range(n):
        p = (center[0] + rnd.uniform(-1, 1) * spread[0], center[1] + rnd.uniform(-0.3, 1) * spread[1], center[2] + rnd.uniform(-0.6, 1) * spread[2])
        s = rnd.uniform(0.03, 0.12)
        mb.box(f"d{rnd.randrange(3)}", p, (s, s, s))
    ob = mb.build(name, cols)
    ob.visible_shadow = False
    return ob


def sunflower_field2(center=(0, 0), size=(300, 300), track_clear=2.6, clearing=((6.5, 8.5), 3.2), name="Sf"):
    """v2: 철로 옆과 아이·강아지 자리(둥근 빈터)를 비우고, 먼 곳은 노란 들판 색 언덕으로 지평선까지"""
    grass = T("SfGround", "leafy_grass", 2.0, tint=(0.62, 0.7, 0.36))
    g = ground_plane(name + "_ground", size, grass, z=-0.02, center=center)
    proto = sunflower_proto()
    (cx, cy), cr = clearing

    def mask(N, L):
        pos = N.new("GeometryNodeInputPosition")
        sep = N.new("ShaderNodeSeparateXYZ")
        L.new(pos.outputs[0], sep.inputs[0])
        ab = N.new("ShaderNodeMath")
        ab.operation = "ABSOLUTE"
        L.new(sep.outputs[1], ab.inputs[0])
        gt = N.new("ShaderNodeMath")
        gt.operation = "GREATER_THAN"
        gt.inputs[1].default_value = track_clear
        L.new(ab.outputs[0], gt.inputs[0])
        dv = N.new("ShaderNodeVectorMath")
        dv.operation = "DISTANCE"
        dv.inputs[1].default_value = (cx, cy, 0)
        L.new(pos.outputs[0], dv.inputs[0])
        g2 = N.new("ShaderNodeMath")
        g2.operation = "GREATER_THAN"
        g2.inputs[1].default_value = cr
        L.new(dv.outputs["Value"], g2.inputs[0])
        mn = N.new("ShaderNodeMath")
        mn.operation = "MINIMUM"
        L.new(gt.outputs[0], mn.inputs[0])
        L.new(g2.outputs[0], mn.inputs[1])
        return mn.outputs[0]
    scatter(g, proto, 7.0, (0.95, 1.4), name + "_flowers", seed=7, face_dir=R_(0), mask_fn=mask)
    # 먼 들판: 노랑·초록 얼룩 절차 재질 (해바라기 밭이 지평선까지 이어진 느낌)
    fm = bpy.data.materials.new("SfFar")
    fm.use_nodes = True
    nt = fm.node_tree
    bsd = nt.nodes["Principled BSDF"]
    tc = nt.nodes.new("ShaderNodeTexCoord")
    nz = nt.nodes.new("ShaderNodeTexNoise")
    nz.inputs["Scale"].default_value = 0.08
    nz.inputs["Detail"].default_value = 6
    nt.links.new(tc.outputs["Object"], nz.inputs["Vector"])
    cr_ = nt.nodes.new("ShaderNodeValToRGB")
    cr_.color_ramp.elements[0].position, cr_.color_ramp.elements[0].color = 0.42, (0.35, 0.36, 0.06, 1)
    cr_.color_ramp.elements[1].position, cr_.color_ramp.elements[1].color = 0.6, (0.9, 0.6, 0.05, 1)
    nt.links.new(nz.outputs["Fac"], cr_.inputs["Fac"])
    nt.links.new(cr_.outputs["Color"], bsd.inputs["Base Color"])
    bsd.inputs["Roughness"].default_value = 0.9
    far = hills(name + "_hills", fm, center, 2400, 120, 40.0, 150)
    return dict(ground=g, proto=proto, hills=far)


def sky(elev_deg=3.0, rot_deg=200.0, strength=1.0, air=1.0, aerosol=1.6, ozone=1.0, altitude=0.0, sun_disc=True, tint=None):
    """Blender 내장 물리 하늘(다중 산란): 해가 낮으면 진한 주황·분홍 노을 (무료, 절차적)"""
    sc = bpy.context.scene
    w = bpy.data.worlds.new("Sky")
    sc.world = w
    w.use_nodes = True
    nt = w.node_tree
    N, L = nt.nodes, nt.links
    for n in list(N):
        N.remove(n)
    out = N.new("ShaderNodeOutputWorld")
    bg = N.new("ShaderNodeBackground")
    sk = N.new("ShaderNodeTexSky")
    sk.sky_type = "MULTIPLE_SCATTERING"
    sk.sun_elevation = R_(elev_deg)
    sk.sun_rotation = R_(rot_deg)
    sk.sun_disc = sun_disc
    sk.altitude = altitude
    sk.air_density, sk.aerosol_density, sk.ozone_density = air, aerosol, ozone
    col = sk.outputs[0]
    if tint:
        mx = N.new("ShaderNodeMix")
        mx.data_type, mx.blend_type = "RGBA", "MULTIPLY"
        mx.inputs[0].default_value = 1.0
        L.new(col, mx.inputs[6])
        mx.inputs[7].default_value = tuple(tint) + (1,)
        col = mx.outputs[2]
    L.new(col, bg.inputs["Color"])
    bg.inputs["Strength"].default_value = strength
    L.new(bg.outputs[0], out.inputs["Surface"])
    return sk


def painted_sky(stops, sun_az=90.0, sun_el=3.0, glow=(1.0, 0.62, 0.3), glow_str=3.0, glow_pow=14.0, strength=1.0, stars=None):
    """그림 같은 노을 하늘: 시선 높이각에 따라 색 띠(stops=[(높이 0~1, (r,g,b))]) + 해 주변 빛무리.
    sun_az: +x 에서 반시계 도, sun_el: 높이 도. stars=(밀도, 밝기) 면 위쪽에 별 점."""
    sc = bpy.context.scene
    w = bpy.data.worlds.new("PaintedSky")
    sc.world = w
    w.use_nodes = True
    nt = w.node_tree
    N, L = nt.nodes, nt.links
    for n in list(N):
        N.remove(n)
    out = N.new("ShaderNodeOutputWorld")
    bg = N.new("ShaderNodeBackground")
    tc = N.new("ShaderNodeTexCoord")
    sep = N.new("ShaderNodeSeparateXYZ")
    L.new(tc.outputs["Generated"], sep.inputs[0])
    cr = N.new("ShaderNodeValToRGB")
    els = cr.color_ramp.elements
    els[0].position, els[0].color = stops[0][0], tuple(stops[0][1]) + (1,)
    els[1].position, els[1].color = stops[-1][0], tuple(stops[-1][1]) + (1,)
    for pos, c in stops[1:-1]:
        e = els.new(pos)
        e.color = tuple(c) + (1,)
    L.new(sep.outputs[2], cr.inputs["Fac"])
    sd = Vector((math.cos(R_(sun_el)) * math.cos(R_(sun_az)), math.cos(R_(sun_el)) * math.sin(R_(sun_az)), math.sin(R_(sun_el))))
    dot = N.new("ShaderNodeVectorMath")
    dot.operation = "DOT_PRODUCT"
    dot.inputs[1].default_value = tuple(sd)
    L.new(tc.outputs["Generated"], dot.inputs[0])
    mx0 = N.new("ShaderNodeMath")
    mx0.operation = "MAXIMUM"
    mx0.inputs[1].default_value = 0.0
    L.new(dot.outputs["Value"], mx0.inputs[0])
    pw = N.new("ShaderNodeMath")
    pw.operation = "POWER"
    pw.inputs[1].default_value = glow_pow
    L.new(mx0.outputs[0], pw.inputs[0])
    gm = N.new("ShaderNodeMath")
    gm.operation = "MULTIPLY"
    gm.inputs[1].default_value = glow_str
    L.new(pw.outputs[0], gm.inputs[0])
    add = N.new("ShaderNodeMix")
    add.data_type, add.blend_type = "RGBA", "ADD"
    L.new(gm.outputs[0], add.inputs[0])
    L.new(cr.outputs["Color"], add.inputs[6])
    add.inputs[7].default_value = tuple(glow) + (1,)
    col = add.outputs[2]
    if stars:
        vor = N.new("ShaderNodeTexVoronoi")
        vor.inputs["Scale"].default_value = stars[0]
        L.new(tc.outputs["Generated"], vor.inputs["Vector"])
        st = N.new("ShaderNodeMapRange")
        st.inputs["From Min"].default_value, st.inputs["From Max"].default_value = 0.035, 0.0
        st.inputs["To Min"].default_value, st.inputs["To Max"].default_value = 0.0, stars[1]
        L.new(vor.outputs["Distance"], st.inputs["Value"])
        up = N.new("ShaderNodeMath")
        up.operation = "MULTIPLY"
        L.new(st.outputs[0], up.inputs[0])
        L.new(sep.outputs[2], up.inputs[1])
        a2 = N.new("ShaderNodeMix")
        a2.data_type, a2.blend_type = "RGBA", "ADD"
        L.new(up.outputs[0], a2.inputs[0])
        L.new(col, a2.inputs[6])
        a2.inputs[7].default_value = (1, 1, 1, 1)
        col = a2.outputs[2]
    L.new(col, bg.inputs["Color"])
    bg.inputs["Strength"].default_value = strength
    L.new(bg.outputs[0], out.inputs["Surface"])
    return w


SUNSET = [(0.0, (1.0, 0.42, 0.16)), (0.06, (1.0, 0.58, 0.3)), (0.16, (0.98, 0.62, 0.55)), (0.35, (0.62, 0.5, 0.75)), (1.0, (0.18, 0.22, 0.48))]
PINKGOLD = [(0.0, (1.0, 0.7, 0.45)), (0.08, (1.0, 0.66, 0.62)), (0.22, (0.92, 0.6, 0.78)), (0.5, (0.52, 0.5, 0.86)), (1.0, (0.22, 0.28, 0.62))]
