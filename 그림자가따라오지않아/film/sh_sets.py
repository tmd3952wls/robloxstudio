"""내 그림자가 따라오지 않는다 — 전용 세트·그림자 캐릭터.
좌표: 캐릭터 yaw 0 = -y 를 봄, 90 = +x, 180 = +y, -90 = -x.
세트: haru_room(mode) / auditorium() / festival(mode) / school_front()
그림자: OUTFITS 그림자(벽 그림자)·가짜하루(파란 재킷·노란 신발의 검은 하루)·미나, shadow_face(), flatten()"""
import math
import random

import bpy
from mathutils import Vector

import sh_world as GW
import sh_fx as FX
from sh_world import M, T, emit_mat, glass_mat, MS, W, R_

S = GW.S
INK = (3, 3, 4)

W.RC.OUTFITS.update({
    "그림자": dict(skin=INK, suit=INK, trim=INK, tie=None, shirt=INK, shorts=INK, shoes=INK, style="하루", hair=None),
    "가짜하루": dict(skin=(10, 10, 12), suit=(72, 126, 200), trim=(46, 90, 158), tie=(20, 20, 24), shirt=(16, 16, 18),
                 shorts=(248, 248, 248), shoes=(250, 205, 40), style="하루", hair=None),
    "미나": dict(skin=(246, 222, 204), suit=(236, 120, 150), trim=(200, 80, 112), tie=None, shirt=(252, 246, 240),
               shorts=(70, 70, 96), shoes=(250, 250, 250), style="하루", hair=None),
})
GW.HAIR["미나"] = ("long", (60, 34, 24))


def ink_mat(name="ShadowInk"):
    m = bpy.data.materials.get(name)
    if m:
        return m
    return M(name, (2, 2, 3), 1.0)


def shadow_face(ch, glow=(255, 255, 255), strength=8.0, name=None):
    """그림자 얼굴: 하얗게 빛나는 두 눈 + 웃는 입(초승달) + 벌린 입. 머리 앞면에 붙임.
    반환 dict(eyes=[L,R], grin=ob, mouth=ob) — 크기(scale)로 켜고 끔"""
    nm = name or ch.name
    hs = 1.2 * S * ch.root.scale[0] / ch.root.scale[0]
    em = emit_mat(f"{nm}_Glow", glow, strength)
    fy = -hs * 0.5 - 0.004
    eyes = []
    for sx in (-1, 1):
        mb = MS.MB()
        mb.box("e", (0, 0, 0), (hs * 0.17, 0.006, hs * 0.11))
        mb.box("e", (0, 0, hs * 0.055), (hs * 0.13, 0.006, 0.02))
        mb.box("e", (0, 0, -hs * 0.055), (hs * 0.13, 0.006, 0.02))
        e = mb.build(f"{nm}_Eye{sx}", {"e": em}, ch.col, bevel=0.003)
        e.parent = ch.head
        e.location = (sx * hs * 0.2, fy, hs * 0.6)
        e.rotation_euler = (0, sx * R_(-12), 0)          # 살짝 치켜 올라간 눈
        eyes.append(e)
    # 웃는 입: 호를 따라 작은 판 14개
    mb = MS.MB()
    n = 14
    for k in range(n):
        a = math.pi * (0.12 + 0.76 * k / (n - 1))
        x, z = -math.cos(a) * hs * 0.3, -math.sin(a) * hs * 0.13
        mb.box("g", (x, 0, z), (hs * 0.06, 0.006, hs * 0.035), MS.roty(-(a - math.pi / 2) * 0.9))
    for k in range(5):                                      # 이빨 틈 (어두운 세로줄 대신 짧은 흰 이빨)
        x = (k - 2) * hs * 0.09
        z = -math.sin(math.acos(max(-1, min(1, -x / (hs * 0.3))))) * hs * 0.13
        mb.box("g", (x, 0, z + hs * 0.04), (hs * 0.025, 0.006, hs * 0.06))
    grin = mb.build(f"{nm}_Grin", {"g": em}, ch.col, bevel=0.002)
    grin.parent = ch.head
    grin.location = (0, fy, hs * 0.36)
    # 벌린 입 (말할 때): 둥근 사각 하나
    mb = MS.MB()
    mb.box("m", (0, 0, 0), (hs * 0.22, 0.006, hs * 0.12))
    mouth = mb.build(f"{nm}_Mouth", {"m": em}, ch.col, bevel=0.01)
    mouth.parent = ch.head
    mouth.location = (0, fy, hs * 0.3)
    mouth.scale = (1e-4, 1e-4, 1e-4)
    for o in eyes + [grin, mouth]:
        o.visible_shadow = False
    return dict(eyes=eyes, grin=grin, mouth=mouth, mat=em)


def no_shadow(ch):
    for o in ch.col.all_objects:
        if not o.name.startswith(ch.name + "_"):
            continue
        try:
            o.visible_shadow = False
        except Exception:
            pass


def flatten(ch, depth=0.035):
    """벽 그림자: 앞뒤(로컬 y)로 납작하게. 그림자는 그림자를 만들지 않음"""
    ch.root.scale = (ch.root.scale[0], ch.root.scale[1] * depth, ch.root.scale[2])
    no_shadow(ch)
    ch.face.ob.hide_render = True


def wall_text(body, size, rgb, name, loc, rot, strength=4.0, extrude=0.0):
    m = GW.M(name + "_m", rgb, 0.4, emit=rgb, emit_str=strength) if strength > 0 else GW.M(name + "_m", rgb, 0.5)
    return GW.text(body, size, m, name, loc, rot=rot, extrude=extrude)


# ================================================================== 하루 방 (새 디자인)
ROOM = dict(x0=-4.0, x1=4.0, y0=-4.0, y1=4.0, h=3.1)
SHADOW_WALL_X = ROOM["x0"] + 0.012          # 서쪽 벽 = 그림자 벽 (가구 없음)
MIRROR = Vector((-1.6, ROOM["y0"] + 0.05, 1.05))   # 남벽 전신 거울 가운데
DOOR = dict(x=2.4, w=1.0, h=2.15)                  # 남벽 문 (x 1.9~2.9)
BED_C = Vector((-1.0, 2.95, 0))                    # 북벽 침대 (길이 x)
LAMP = Vector((0.55, 3.55, 0.62))                  # 침대 머리맡 탁자 위


def haru_room(mode="morning", name="Room"):
    """mode: morning(동쪽 창 햇살) / night(스탠드) / peel(밤, 달빛+스탠드) / end(스탠드 → 소등)"""
    B = ROOM
    x0, x1, y0, y1, h = B["x0"], B["x1"], B["y0"], B["y1"], B["h"]
    R = {}
    wall = M(f"{name}_wall", (236, 226, 210), 0.85)            # 따뜻한 크림색 (그림자가 잘 보이게)
    accent = M(f"{name}_accent", (88, 120, 168), 0.8)            # 북벽 포인트 남색
    floor = W.T(f"{name}_floor", "brown_planks_05", 1.2, tint=(1.0, 0.86, 0.72))
    ceil = M(f"{name}_ceil", (246, 244, 240), 0.85)
    trim = M(f"{name}_trim", (252, 250, 246), 0.4)
    wood = T(f"{name}_wood", "medieval_wood", 1.0, tint=(0.95, 0.8, 0.62))
    white = M(f"{name}_white", (246, 246, 244), 0.5)
    blanket = M(f"{name}_blanket", (90, 150, 220), 0.85)
    sheet = M(f"{name}_sheet", (248, 248, 246), 0.9)
    pillow = M(f"{name}_pillow", (252, 240, 210), 0.9)
    mb = MS.MB()
    W_, L_ = x1 - x0, y1 - y0
    mb.box("fl", (0, 0, -0.05), (W_, L_, 0.1))
    mb.box("ce", (0, 0, h + 0.05), (W_, L_, 0.1))
    # 동벽 큰 창 (y -1.6~1.6, z 0.8~2.6)
    wy0, wy1, wz0, wz1 = -1.6, 1.6, 0.8, 2.6
    mb.box("wl", (x1 + 0.06, (y0 + wy0) / 2, h / 2), (0.12, wy0 - y0, h))
    mb.box("wl", (x1 + 0.06, (wy1 + y1) / 2, h / 2), (0.12, y1 - wy1, h))
    mb.box("wl", (x1 + 0.06, 0, wz0 / 2), (0.12, wy1 - wy0, wz0))
    mb.box("wl", (x1 + 0.06, 0, (wz1 + h) / 2), (0.12, wy1 - wy0, h - wz1))
    for c, s in (((x1, 0, wz0), (0.2, wy1 - wy0 + 0.14, 0.07)), ((x1, 0, wz1), (0.18, wy1 - wy0 + 0.14, 0.07)),
                 ((x1, wy0, (wz0 + wz1) / 2), (0.18, 0.07, wz1 - wz0)), ((x1, wy1, (wz0 + wz1) / 2), (0.18, 0.07, wz1 - wz0)),
                 ((x1, 0, (wz0 + wz1) / 2), (0.14, 0.05, wz1 - wz0)), ((x1, 0, 1.75), (0.14, wy1 - wy0, 0.04))):
        mb.box("tr", c, s)
    mb.box("wd", (x1 - 0.15, 0, wz0 - 0.03), (0.3, wy1 - wy0 + 0.3, 0.05))       # 창턱
    # 남벽 + 문 구멍
    dx0, dx1 = DOOR["x"] - DOOR["w"] / 2, DOOR["x"] + DOOR["w"] / 2
    mb.box("wl", ((x0 + dx0) / 2, y0 - 0.06, h / 2), (dx0 - x0, 0.12, h))
    mb.box("wl", ((dx1 + x1) / 2, y0 - 0.06, h / 2), (x1 - dx1, 0.12, h))
    mb.box("wl", (DOOR["x"], y0 - 0.06, (DOOR["h"] + h) / 2), (DOOR["w"], 0.12, h - DOOR["h"]))
    for c, s in (((dx0 - 0.04, y0 + 0.01, DOOR["h"] / 2), (0.08, 0.05, DOOR["h"])), ((dx1 + 0.04, y0 + 0.01, DOOR["h"] / 2), (0.08, 0.05, DOOR["h"])),
                 ((DOOR["x"], y0 + 0.01, DOOR["h"] + 0.04), (DOOR["w"] + 0.16, 0.05, 0.08))):
        mb.box("tr", c, s)
    # 문 밖 복도 (어두운 바닥·벽)
    mb.box("fl", (DOOR["x"], y0 - 1.2, -0.05), (3.0, 2.2, 0.1))
    mb.box("wl", (DOOR["x"], y0 - 2.3, h / 2), (3.0, 0.1, h))
    mb.box("wl", (DOOR["x"] - 1.5, y0 - 1.2, h / 2), (0.1, 2.2, h))
    mb.box("wl", (DOOR["x"] + 1.5, y0 - 1.2, h / 2), (0.1, 2.2, h))
    mb.box("ce", (DOOR["x"], y0 - 1.2, h + 0.05), (3.0, 2.2, 0.1))
    # 북벽(포인트색)·서벽(그림자 벽)
    mb.box("ac", (0, y1 + 0.06, h / 2), (W_, 0.12, h))
    mb.box("wl", (x0 - 0.06, 0, h / 2), (0.12, L_, h))
    for c, s in (((0, y1 - 0.01, 0.06), (W_, 0.03, 0.12)), ((0, y0 + 0.01, 0.06), (W_, 0.03, 0.12)), ((x0 + 0.01, 0, 0.06), (0.03, L_, 0.12)),
                 ((0, y1 - 0.02, h - 0.05), (W_, 0.05, 0.1)), ((x0 + 0.02, 0, h - 0.05), (0.05, L_, 0.1)), ((0, y0 + 0.02, h - 0.05), (W_, 0.05, 0.1))):
        mb.box("tr", c, s)
    # 침대 (북벽, 길이 x, 머리 = 동쪽)
    bx, by = BED_C.x, BED_C.y
    mb.box("wd", (bx, by, 0.2), (2.1, 1.2, 0.4))
    mb.box("sh", (bx, by, 0.47), (2.05, 1.16, 0.14))
    mb.box("bl", (bx - 0.25, by, 0.56), (1.6, 1.22, 0.1))
    mb.box("pi", (bx + 0.78, by + 0.1, 0.6), (0.36, 0.7, 0.14))
    mb.box("wd", (bx + 1.08, by, 0.6), (0.08, 1.2, 1.2))                         # 머리판
    mb.box("wd", (bx - 1.08, by, 0.38), (0.08, 1.2, 0.76))                       # 발판
    # 머리맡 탁자
    mb.box("wd", (LAMP.x, LAMP.y, LAMP.z / 2), (0.5, 0.45, LAMP.z))
    mb.box("wh", (LAMP.x, LAMP.y - 0.226, 0.42), (0.42, 0.01, 0.16))
    # 책상 (동벽 남쪽) + 의자
    mb.box("wd", (x1 - 0.42, -2.9, 0.74), (0.8, 1.4, 0.05))
    for ey in (-1, 1):
        mb.box("wd", (x1 - 0.42, -2.9 + ey * 0.66, 0.36), (0.74, 0.06, 0.72))
    mb.box("wh", (x1 - 0.95, -2.9, 0.46), (0.44, 0.44, 0.05))
    mb.box("wh", (x1 - 1.15, -2.9, 0.8), (0.05, 0.44, 0.65))
    # 옷장 (남벽 동쪽 끝은 문, 서쪽에 거울, 그 사이 옷장)
    mb.box("wh", (0.35, y0 + 0.32, 1.05), (1.5, 0.62, 2.1))
    mb.box("tr", (0.35, y0 + 0.635, 1.05), (0.01, 0.01, 2.0))
    for sx in (-1, 1):
        mb.box("wd", (0.35 + sx * 0.1, y0 + 0.65, 1.1), (0.03, 0.03, 0.25))
    R["room"] = mb.build(name, {"fl": floor, "ce": ceil, "wl": wall, "ac": accent, "tr": trim, "wd": wood, "wh": white,
                                "bl": blanket, "sh": sheet, "pi": pillow}, bevel=0.006)
    # 창 유리 + 바깥 풍경
    gb = MS.MB()
    gb.box("g", (x1 + 0.06, 0, (wz0 + wz1) / 2), (0.01, wy1 - wy0, wz1 - wz0))
    gb.build(f"{name}_glass", {"g": glass_mat("RoomGlass")})
    # 문짝 (경첩 = 서쪽 문틀, 열림 각도는 R["door"].rotation_euler.z)
    dm = MS.MB()
    dm.box("d", (DOOR["w"] / 2 - 0.02, 0, DOOR["h"] / 2), (DOOR["w"] - 0.04, 0.05, DOOR["h"] - 0.02))
    dm.box("d", (DOOR["w"] / 2 - 0.02, -0.03, DOOR["h"] * 0.72), (DOOR["w"] - 0.24, 0.015, DOOR["h"] * 0.38))
    dm.box("d", (DOOR["w"] / 2 - 0.02, -0.03, DOOR["h"] * 0.28), (DOOR["w"] - 0.24, 0.015, DOOR["h"] * 0.38))
    dm.cyl("k", (DOOR["w"] - 0.14, -0.06, 1.0), 0.03, 0.06, 12, axis="y")
    door = dm.build(f"{name}_door", {"d": M("DoorPaint", (250, 250, 248), 0.4), "k": M("Brass", (220, 180, 90), 0.2, metal=1.0)}, bevel=0.004)
    door.location = (dx0 + 0.02, y0 + 0.0, 0)
    R["door"] = door
    # 전신 거울 (진짜 반사, 나무 테)
    mir = M("Mirror", (250, 250, 250), 0.0, metal=1.0)
    mm = MS.MB()
    mm.box("m", (MIRROR.x, y0 + 0.045, 1.05), (0.7, 0.01, 1.7))
    for c, s in (((MIRROR.x, y0 + 0.04, 1.93), (0.82, 0.05, 0.06)), ((MIRROR.x, y0 + 0.04, 0.17), (0.82, 0.05, 0.06)),
                 ((MIRROR.x - 0.38, y0 + 0.04, 1.05), (0.06, 0.05, 1.82)), ((MIRROR.x + 0.38, y0 + 0.04, 1.05), (0.06, 0.05, 1.82))):
        mm.box("f", c, s)
    mm.build(f"{name}_mirror", {"m": mir, "f": T("MirrorFrame", "medieval_wood", 1.0, tint=(0.7, 0.5, 0.35))})
    # 러그·선반·액자·식물
    rug = MS.MB()
    rug.cyl("r", (-0.6, -0.6, 0.006), 1.5, 0.012, 48)
    rug.cyl("q", (-0.6, -0.6, 0.008), 1.1, 0.012, 48)
    rug.build(f"{name}_rug", {"r": M("Rug1", (226, 120, 90), 0.95), "q": M("Rug2", (246, 214, 160), 0.95)})
    sb = MS.MB()
    rnd = random.Random(7)
    bc = {f"b{k}": M(f"RBook{k}", c, 0.7) for k, c in enumerate([(200, 70, 60), (70, 120, 200), (240, 200, 80), (90, 170, 110), (160, 100, 180)])}
    for k, z in enumerate((1.55, 2.0)):
        sb.box("wd", (1.9, y1 - 0.14, z), (1.4, 0.26, 0.03))
        xx = 1.25
        while xx < 2.5:
            w = rnd.uniform(0.04, 0.07)
            hh = rnd.uniform(0.2, 0.3)
            sb.box(f"b{rnd.randrange(5)}", (xx + w / 2, y1 - 0.15, z + 0.015 + hh / 2), (w, 0.2, hh))
            xx += w + 0.006
    sb.build(f"{name}_shelf", dict(bc, wd=T("ShelfWood", "medieval_wood", 1.0, tint=(0.95, 0.8, 0.62))))
    pb = MS.MB()
    cols = [(250, 200, 90), (110, 190, 240), (240, 120, 120), (150, 220, 150)]
    mats = {}
    for k, (px, pz, pw, ph) in enumerate(((-2.4, 2.05, 0.7, 0.5), (-1.5, 2.25, 0.45, 0.6), (-0.6, 2.0, 0.6, 0.45), (0.3, 2.2, 0.5, 0.5))):
        mats[f"p{k}"] = M(f"RPic{k}", cols[k], 0.6)
        mats["pf"] = M("RPicFrame", (40, 36, 34), 0.5)
        pb.box("pf", (px, y1 - 0.02, pz), (pw + 0.06, 0.02, ph + 0.06))
        pb.box(f"p{k}", (px, y1 - 0.035, pz), (pw, 0.01, ph))
    pb.build(f"{name}_pics", mats)
    FX.plants([(x1 - 0.4, 2.6, 0, 1.3), (x1 - 0.4, -1.95, 0, 1.0)], name="RoomPlant")
    # 스위치 (서벽 문 쪽이 아니라 남벽 문 옆)
    sw = MS.MB()
    sw.box("p", (dx1 + 0.25, y0 + 0.01, 1.2), (0.09, 0.012, 0.13))
    sw.box("k", (dx1 + 0.25, y0 + 0.018, 1.2), (0.03, 0.01, 0.05))
    R["switch_ob"] = sw.build(f"{name}_switch", {"p": white, "k": M("SwitchKey", (230, 230, 226), 0.4)})
    R["switch"] = Vector((dx1 + 0.25, y0 + 0.02, 1.2))
    # 천장 별 스티커
    stars = emit_mat("CeilStar", (200, 255, 210), 2.5 if mode != "morning" else 0.15)
    st = MS.MB()
    for _ in range(70):
        st.box("s", (rnd.uniform(-3.7, 3.7), rnd.uniform(-3.7, 3.7), h - 0.004), (0.05, 0.05, 0.004), MS.rotz(rnd.uniform(0, 1)))
    st.build("CeilStars", {"s": stars})
    # 시간대별 빛
    if mode == "morning":
        FX.skyline(-60, 60, 30.0, depth=40.0, seed=31, name="RoomCity", lit=(255, 210, 150), h=(6, 40), rot_z=R_(-90), origin=(x1 + 6.0, 0, -2))
        FX.haze((x0, y0, 0), (x1, y1, h), density=0.005, color=(1.0, 0.9, 0.78), name="RoomHaze")
        FX.spot("RoomSun", (14.0, 0.6, 3.4), (x0, -1.6, 1.0), 22000, 22, 0.05, (1.0, 0.78, 0.55))
        FX.dust((0, 0, 1.4), (7.5, 7.5, 2.6), n=1800, name="RoomDust", rgb=(255, 225, 170), strength=2.5)
    else:
        FX.fairy_lights((-3.95, y1 - 0.06, 2.75), (3.6, y1 - 0.06, 2.75), n=40, sag=0.3, name="RoomFairy", rgb=(255, 200, 130))
        FX.fairy_lights((x1 - 0.06, -3.9, 2.8), (x1 - 0.06, -1.8, 2.8), n=14, sag=0.15, name="RoomFairy2", rgb=(255, 200, 130))
        FX.skyline(-60, 60, 30.0, depth=40.0, seed=31, name="RoomCity", lit=(255, 190, 120), h=(6, 40), rot_z=R_(-90), origin=(x1 + 6.0, 0, -2))
        FX.moon((70.0, -10.0, 26.0), r=8.0, strength=6.0, name="RoomMoon")
        FX.haze((x0, y0, 0), (x1, y1, h), density=0.006, color=(0.7, 0.8, 1.0), name="RoomHaze")
        FX.spot("RoomMoonL", (30.0, -4.0, 9.0), (x0, -1.0, 0.6), 9000, 10, 0.3, (0.5, 0.62, 1.0))
    # 스탠드 (머리맡)
    lb = MS.MB()
    lb.cyl("b", (LAMP.x, LAMP.y, LAMP.z + 0.015), 0.08, 0.03, 20)
    lb.cyl("b", (LAMP.x, LAMP.y, LAMP.z + 0.2), 0.012, 0.36, 8)
    lb.cyl("s", (LAMP.x, LAMP.y, LAMP.z + 0.44), 0.15, 0.2, 24, r2=0.09)
    on = mode in ("night", "peel", "end")
    lb.cyl("u", (LAMP.x, LAMP.y, LAMP.z + 0.36), 0.035, 0.05, 12)
    R["lamp_ob"] = lb.build(f"{name}_lamp", {"b": M("LampBase2", (40, 40, 46), 0.3, metal=0.6), "s": M("LampShade2", (252, 236, 200), 0.5),
                                              "u": emit_mat("LampBulb2", (255, 220, 160), 40.0 if on else 0.0)})
    R["lamp_pt"] = LAMP + Vector((0, 0, 0.38))
    return R


# ================================================================== 강당 (발표 대회)
AUD = dict(x0=-9.0, x1=9.0, y0=-3.0, y1=16.0, h=7.0)
STAGE_Y0, STAGE_Y1, STAGE_Z = 9.5, 14.6, 1.0
PODIUM = Vector((0.0, 11.0, STAGE_Z))
BACKDROP_Y = 14.55


def auditorium(name="Aud"):
    A = AUD
    x0, x1, y0, y1, h = A["x0"], A["x1"], A["y0"], A["y1"], A["h"]
    R = {}
    wall = W.T(f"{name}_wall", "medieval_wood", 2.0, tint=(0.7, 0.5, 0.38))
    floor = W.T(f"{name}_floor", "brown_planks_05", 1.6, tint=(0.95, 0.78, 0.6))
    ceil = M(f"{name}_ceil", (40, 36, 44), 0.8)
    stage = W.T(f"{name}_stage", "brown_planks_05", 1.0, tint=(0.75, 0.55, 0.4))
    curtain = M(f"{name}_curtain", (150, 18, 32), 0.75)
    gold = M(f"{name}_gold", (230, 180, 70), 0.25, metal=1.0)
    screen = M(f"{name}_screen", (232, 226, 214), 0.9)            # 그림자가 비치는 흰 막
    seat = M(f"{name}_seat", (170, 30, 44), 0.7)
    seatb = M(f"{name}_seatb", (40, 30, 30), 0.6)
    mb = MS.MB()
    mb.box("fl", (0, (y0 + y1) / 2, -0.05), (x1 - x0, y1 - y0, 0.1))
    mb.box("ce", (0, (y0 + y1) / 2, h + 0.05), (x1 - x0, y1 - y0, 0.1))
    mb.box("wl", (x0 - 0.1, (y0 + y1) / 2, h / 2), (0.2, y1 - y0, h))
    mb.box("wl", (x1 + 0.1, (y0 + y1) / 2, h / 2), (0.2, y1 - y0, h))
    mb.box("wl", (0, y0 - 0.1, h / 2), (x1 - x0, 0.2, h))
    mb.box("wl", (0, y1 + 0.1, h / 2), (x1 - x0, 0.2, h))
    # 무대
    mb.box("st", (0, (STAGE_Y0 + STAGE_Y1) / 2, STAGE_Z / 2), (12.0, STAGE_Y1 - STAGE_Y0, STAGE_Z))
    mb.box("go", (0, STAGE_Y0 - 0.02, STAGE_Z - 0.04), (12.1, 0.06, 0.08))
    for k in range(4):                                          # 무대 계단
        mb.box("st", (-5.0, STAGE_Y0 - 0.3 - k * 0.3, STAGE_Z * (4 - k) / 5 - STAGE_Z / 10), (1.4, 0.3, STAGE_Z * (4 - k) / 5))
    mb.box("sc", (0, BACKDROP_Y + 0.02, STAGE_Z + 2.8), (9.0, 0.04, 5.6))   # 흰 막
    # 프로시니엄 아치 + 빨간 막
    mb.box("wl", (-7.5, STAGE_Y0 - 0.3, h / 2), (3.0, 0.4, h))
    mb.box("wl", (7.5, STAGE_Y0 - 0.3, h / 2), (3.0, 0.4, h))
    mb.box("wl", (0, STAGE_Y0 - 0.3, h - 0.6), (12.0, 0.4, 1.2))
    mb.box("go", (0, STAGE_Y0 - 0.52, h - 1.2), (12.0, 0.06, 0.1))
    for sx in (-1, 1):
        mb.box("go", (sx * 6.0, STAGE_Y0 - 0.52, (h - 1.2) / 2), (0.1, 0.06, h - 1.2))
        for k in range(9):                                      # 주름진 옆 막
            mb.box("cu", (sx * (5.95 - k * 0.17), STAGE_Y0 + 0.1 + (k % 2) * 0.08, (h - 1.2) / 2 + 0.1), (0.2, 0.14, h - 1.0))
    for k in range(34):                                         # 위 막 (물결)
        x = -5.8 + k * 0.35
        mb.box("cu", (x, STAGE_Y0 + 0.05 + (k % 2) * 0.07, h - 1.55), (0.38, 0.12, 0.7 + 0.15 * (k % 3 == 0)))
    # 객석 (8줄 x 12석, 하루 쪽 = +y 를 봄)
    R["seats"] = []
    for r in range(8):
        y = 0.0 + r * -0.0 + r * 1.05
        for c in range(12):
            if c in (5, 6):
                continue                                        # 가운데 통로
            x = -6.05 + c * 1.1
            mb.box("se", (x, y, 0.42), (0.6, 0.55, 0.12))
            mb.box("sb", (x, y - 0.3, 0.75), (0.6, 0.08, 0.7))
            mb.box("sb", (x - 0.32, y, 0.33), (0.05, 0.55, 0.66))
            R["seats"].append(Vector((x, y, 0.48)))
    # 벽 패널 줄눈·발코니 난간
    for k in range(10):
        mb.box("go", (x0 + 0.02, -2.0 + k * 1.8, 3.2), (0.04, 0.04, 6.0))
        mb.box("go", (x1 - 0.02, -2.0 + k * 1.8, 3.2), (0.04, 0.04, 6.0))
    R["room"] = mb.build(name, {"fl": floor, "ce": ceil, "wl": wall, "st": stage, "cu": curtain, "go": gold, "sc": screen,
                                "se": seat, "sb": seatb}, bevel=0.01)
    # 단상
    pm = MS.MB()
    pm.box("w", (PODIUM.x, PODIUM.y, STAGE_Z + 0.36), (0.8, 0.5, 0.72))
    pm.box("g", (PODIUM.x, PODIUM.y - 0.26, STAGE_Z + 0.5), (0.6, 0.02, 0.22))
    pm.cyl("k", (PODIUM.x + 0.2, PODIUM.y - 0.1, STAGE_Z + 0.86), 0.008, 0.3, 8)
    pm.box("k", (PODIUM.x + 0.2, PODIUM.y - 0.18, STAGE_Z + 1.02), (0.04, 0.12, 0.04))
    pm.build("Podium", {"w": T("PodiumWood", "medieval_wood", 1.0, tint=(0.6, 0.4, 0.28)), "g": gold, "k": M("MicBlack", (24, 24, 28), 0.3, metal=0.5)},
             bevel=0.01)
    wall_text("SPEECH CONTEST", 0.42, (255, 214, 120), "AudBanner", (0, STAGE_Y0 - 0.55, h - 0.62), (R_(90), 0, 0), strength=6.0)
    # 벽 촛대 조명·천장 샹들리에 점들
    sc_m = emit_mat("Sconce", (255, 206, 140), 14.0)
    sb = MS.MB()
    for k in range(6):
        for sx in (-1, 1):
            sb.cyl("s", (sx * (x1 - 0.1), -1.0 + k * 2.6, 3.6), 0.09, 0.28, 12)
    for k in range(5):
        for j in range(3):
            sb.cyl("s", (-6 + k * 3.0, 0.5 + j * 3.2, h - 0.15), 0.18, 0.08, 16)
    sb.build("AudSconce", {"s": sc_m})
    FX.haze((x0, y0, 0), (x1, y1, h), density=0.012, color=(1.0, 0.92, 0.82), name="AudHaze")
    FX.dust((0, 6, 3), (17, 18, 6), n=2500, name="AudDust", rgb=(255, 225, 170), strength=2.2)
    R["podium"] = PODIUM
    return R


# ================================================================== 축제 무대 (밤 운동장) + 조명실
FEST = dict(stage_y0=8.0, stage_y1=13.0, stage_z=1.3, booth=Vector((0.0, -5.5, 2.6)))
FSTAGE = Vector((0.0, 10.2, 1.3))       # 무대 가운데 서는 자리
BOOTH_FLOOR = 2.6


def spot_can(mb, loc, aim, r=0.16, L=0.42):
    """무대 조명기 (원통 + 렌즈)"""
    d = (Vector(aim) - Vector(loc)).normalized()
    # 원통을 축에 맞춰 놓기 어려우니 박스 여러 개로 근사 (축 = d)
    q = d.to_track_quat("Z", "Y").to_matrix()
    for k in range(6):
        c = Vector(loc) - d * (k / 5 - 0.5) * L
        mb.box("cb", tuple(c), (r * 2, r * 2, L / 6 + 0.002), q)
    lc = Vector(loc) + d * (L / 2 + 0.005)
    mb.box("cl", tuple(lc), (r * 1.6, r * 1.6, 0.01), q)
    return lc


def festival(mode="night", name="Fest"):
    """mode: night(조명 꺼짐, 오색 전구·부스) / blaze(스포트라이트 전부 켬) / speech(따뜻한 조명)"""
    R = {}
    sy0, sy1, sz = FEST["stage_y0"], FEST["stage_y1"], FEST["stage_z"]
    grass = M(f"{name}_ground", (70, 72, 74), 0.9)
    stage = W.T(f"{name}_stage", "brown_planks_05", 1.0, tint=(0.4, 0.32, 0.28))
    black = M(f"{name}_black", (18, 18, 22), 0.6)
    truss = M(f"{name}_truss", (200, 202, 208), 0.25, metal=1.0)
    brick = W.T(f"{name}_school", "medieval_wood", 3.0, tint=(0.75, 0.5, 0.4))
    mb = MS.MB()
    mb.box("gr", (0, 4, -0.05), (80, 70, 0.1))
    mb.box("st", (0, (sy0 + sy1) / 2, sz / 2), (12.0, sy1 - sy0, sz))
    mb.box("bk", (0, sy1 + 0.1, sz + 3.0), (12.4, 0.2, 6.0))                     # 무대 뒤 검은 벽
    # 트러스 (기둥 2 + 위 가로대 2)
    for sx in (-1, 1):
        for yy in (sy0 + 0.2, sy1 - 0.2):
            mb.box("tr", (sx * 6.2, yy, 3.6), (0.25, 0.25, 7.2))
    for yy in (sy0 + 0.2, sy1 - 0.2):
        mb.box("tr", (0, yy, 7.1), (12.6, 0.25, 0.25))
    mb.box("tr", (-6.2, (sy0 + sy1) / 2, 7.1), (0.25, sy1 - sy0, 0.25))
    mb.box("tr", (6.2, (sy0 + sy1) / 2, 7.1), (0.25, sy1 - sy0, 0.25))
    # 학교 건물 (무대 뒤 멀리)
    mb.box("sb", (0, 34.0, 7.0), (60, 10, 14))
    # 조명실 (객석 뒤 높은 부스): 바닥·벽·창틀
    bx, by, bz = FEST["booth"]
    mb.box("bk", (bx, by, bz / 2), (4.0, 2.6, bz))                              # 받침
    mb.box("bt", (bx, by, bz + 0.05), (4.0, 2.6, 0.1))                           # 바닥
    mb.box("bt", (bx, by - 1.3, bz + 1.3), (4.0, 0.1, 2.6))                      # 뒷벽
    mb.box("bt", (bx - 2.0, by, bz + 1.3), (0.1, 2.6, 2.6))
    mb.box("bt", (bx + 2.0, by, bz + 1.3), (0.1, 2.6, 2.6))
    mb.box("bt", (bx, by, bz + 2.65), (4.1, 2.7, 0.1))                           # 지붕
    mb.box("bt", (bx, by + 1.3, bz + 0.45), (4.0, 0.1, 0.9))                     # 앞 낮은 벽 (위는 창)
    mb.box("bt", (bx, by + 1.3, bz + 2.45), (4.0, 0.1, 0.3))
    for sx in (-1, 1):
        mb.box("bt", (bx + sx * 1.95, by + 1.3, bz + 1.5), (0.1, 0.1, 1.9))
    # 사다리 (부스 옆)
    for sx in (-1, 1):
        mb.box("tr", (bx + 2.3 + sx * 0.22, by + 0.6, bz / 2 + 0.3), (0.05, 0.05, bz + 0.6))
    for k in range(9):
        mb.box("tr", (bx + 2.3, by + 0.6, 0.3 + k * 0.3), (0.46, 0.04, 0.04))
    R["room"] = mb.build(name, {"gr": grass, "st": stage, "bk": black, "tr": truss, "sb": brick,
                                "bt": W.T(f"{name}_booth", "medieval_wood", 1.0, tint=(0.45, 0.4, 0.38))}, bevel=0.01)
    gb = MS.MB()
    gb.box("g", (bx, by + 1.3, bz + 1.5), (3.8, 0.01, 1.9))
    gb.build("BoothGlass", {"g": glass_mat("BoothGlassM", (0.92, 0.95, 1.0))})
    # 학교 창문 불빛
    win = FX.window_grid_mat("FestWin", lit=(255, 210, 140), frac=0.55, strength=3.0, scale=8.0)
    wb = MS.MB()
    wb.box("w", (0, 28.9, 7.0), (58, 0.02, 12))
    wb.build("FestSchoolWin", {"w": win})
    # 현수막
    wall_text("SCHOOL FESTIVAL", 0.7, (255, 230, 140), "FestBanner", (0, sy1 - 0.1, sz + 4.4), (R_(90), 0, 0), strength=8.0)
    # 콘솔 (조명실 안): 페이더 줄 + 큰 마스터 레버 (R["lever"] 회전 x)
    cm = MS.MB()
    cy = by + 0.75
    cm.box("c", (bx, cy, bz + 0.85), (2.6, 0.7, 0.08), MS.rotx(R_(-12)))
    cm.box("c", (bx, cy + 0.05, bz + 0.42), (2.6, 0.6, 0.84))
    rnd = random.Random(5)
    for k in range(16):
        x = bx - 1.15 + k * 0.13
        cm.box("s", (x, cy, bz + 0.9), (0.012, 0.36, 0.004), MS.rotx(R_(-12)))
        cm.box("f", (x, cy + rnd.uniform(-0.12, 0.12), bz + 0.91), (0.06, 0.03, 0.03), MS.rotx(R_(-12)))
    ledm = emit_mat("ConsoleLED", (90, 255, 140), 1.5)
    ledr = emit_mat("ConsoleLEDR", (255, 70, 60), 1.5)
    for k in range(16):
        cm.box("l" if k % 3 else "r", (bx - 1.15 + k * 0.13, cy - 0.27, bz + 0.935), (0.025, 0.02, 0.01), MS.rotx(R_(-12)))
    R["console"] = cm.build("Console", {"c": M("ConsoleBody", (30, 32, 38), 0.4), "s": M("Slot", (8, 8, 10), 0.6),
                                        "f": M("Fader", (230, 230, 236), 0.3), "l": ledm, "r": ledr}, bevel=0.004)
    lv = MS.MB()
    lv.box("a", (0, 0, 0.16), (0.04, 0.04, 0.32))
    lv.box("h", (0, 0, 0.34), (0.16, 0.07, 0.07))
    lever = lv.build("Lever", {"a": M("LeverArm", (190, 192, 200), 0.2, metal=1.0), "h": M("LeverHandle", (220, 40, 40), 0.3)}, bevel=0.01)
    lever.location = (bx + 0.95, cy - 0.12, bz + 0.92)
    lever.rotation_euler = (R_(-35), 0, 0)
    R["lever"] = lever
    wall_text("MASTER", 0.05, (255, 255, 255), "LeverLabel", (bx + 0.95, cy - 0.32, bz + 0.94), (R_(90 - 12 - 60), 0, 0), strength=3.0)
    R["booth_stand"] = Vector((bx + 0.4, by - 0.1, bz + 0.1))
    # 조명기 24대 (트러스 앞·뒤)
    sp = MS.MB()
    lens_pts = []
    aims = []
    for k in range(12):
        for yy, aimy in ((sy0 + 0.2, FSTAGE.y), (sy1 - 0.2, FSTAGE.y - 0.5)):
            x = -5.5 + k * 1.0
            loc = (x, yy, 6.75)
            aim = (FSTAGE.x + (x * 0.15), aimy, sz)
            lc = spot_can(sp, loc, aim)
            lens_pts.append(lc)
            d = (Vector(aim) - Vector(loc)).normalized()
            aims.append((tuple(lc + d * 0.1), aim))
    lit = mode == "blaze"
    lensm = emit_mat("SpotLens", (255, 250, 235), 60.0 if lit else 0.4)
    sp.build("SpotCans", {"cb": M("CanBody", (26, 26, 30), 0.35, metal=0.6), "cl": lensm})
    R["spot_lens_mat"] = lensm
    R["spot_aims"] = aims
    # 오색 전구 줄 (무대 → 부스 쪽 기둥)
    poles = [(-9, 2), (9, 2), (-9, -3), (9, -3)]
    pm = MS.MB()
    for (px, py) in poles:
        pm.box("p", (px, py, 2.6), (0.12, 0.12, 5.2))
    pm.build("FestPoles", {"p": truss})
    cols = [(255, 90, 90), (255, 200, 80), (90, 200, 255), (150, 255, 140), (255, 120, 220)]
    for i, (a, b) in enumerate((((-6.2, sy0, 6.8), (-9, 2, 5.0)), ((6.2, sy0, 6.8), (9, 2, 5.0)), ((-9, 2, 5.0), (-9, -3, 5.0)),
                                ((9, 2, 5.0), (9, -3, 5.0)), ((-9, 2, 5.0), (9, 2, 5.0)), ((-9, -3, 5.0), (9, -3, 5.0)),
                                ((-6.2, sy0, 6.8), (9, -3, 5.0)), ((6.2, sy0, 6.8), (-9, -3, 5.0)))):
        FX.fairy_lights(a, b, n=36, sag=0.6, rgb=cols[i % 5], strength=16.0, name=f"FestBulb{i}")
    # 음식 부스 (양옆)
    bm = MS.MB()
    rnd = random.Random(9)
    awn = {f"a{k}": M(f"Awning{k}", c, 0.7) for k, c in enumerate([(230, 60, 60), (60, 140, 230), (250, 200, 60), (90, 190, 110)])}
    for k in range(4):
        for sx in (-1, 1):
            x, y = sx * 12.5, 8.0 - k * 4.2
            bm.box("w", (x, y, 0.5), (2.2, 2.6, 1.0))
            bm.box(f"a{(k + (sx > 0)) % 4}", (x, y, 2.5), (2.6, 3.0, 0.12), MS.roty(sx * R_(10)))
            for j in (-1, 1):
                bm.box("w", (x - sx * 1.0, y + j * 1.2, 1.25), (0.08, 0.08, 2.5))
    bm.build("FestStalls", dict(awn, w=M("StallWood", (200, 170, 130), 0.7)))
    lan = emit_mat("Lantern", (255, 170, 90), 12.0)
    lm = MS.MB()
    for k in range(4):
        for sx in (-1, 1):
            for j in range(3):
                lm.cyl("l", (sx * 12.5 - sx * 1.2, 8.0 - k * 4.2 + (j - 1) * 0.8, 2.15), 0.12, 0.28, 12)
    lm.build("FestLanterns", {"l": lan})
    FX.haze((-15, -9, 0), (15, 16, 9), density=0.006 if mode != "blaze" else 0.012, color=(0.85, 0.85, 1.0), name="FestHaze")
    FX.dust((0, 5, 3), (24, 22, 7), n=2500, name="FestDust", rgb=(255, 230, 190), strength=2.0)
    FX.skyline(-120, 120, 60.0, depth=40.0, seed=44, name="FestCity", lit=(255, 190, 120), h=(10, 50))
    FX.moon((90.0, 70.0, 40.0), r=10.0, strength=6.0, name="FestMoon")
    R["stage"] = FSTAGE
    return R


def festival_spots(R, energy=3.0e4, color=(1.0, 0.97, 0.9), every=1):
    """조명기마다 진짜 스포트 빛 (blaze)"""
    out = []
    for i, (loc, aim) in enumerate(R["spot_aims"]):
        if i % every:
            continue
        out.append(FX.spot(f"FestSpot{i}", loc, aim, energy, 9, 0.25, color, 0.08))
    return out


# ================================================================== 학교 앞 (아침 교문)
def school_front(name="Front"):
    R = {}
    road = W.tile_mat(f"{name}_path", (196, 190, 180), (160, 154, 146), 0.6, 0.6)
    grass = M(f"{name}_grass", (96, 150, 70), 0.9)
    brick = W.T(f"{name}_brick", "medieval_wood", 2.0, tint=(0.95, 0.62, 0.48))
    white = M(f"{name}_white", (246, 244, 238), 0.5)
    iron = M(f"{name}_iron", (40, 44, 52), 0.35, metal=0.8)
    roof = M(f"{name}_roof", (70, 90, 120), 0.6)
    mb = MS.MB()
    mb.box("gs", (0, 10, -0.06), (90, 70, 0.1))
    mb.box("rd", (0, 6, -0.005), (6.0, 34, 0.02))
    # 학교 건물 (y=22 앞면)
    mb.box("br", (0, 27, 6.0), (44, 10, 12))
    mb.box("rf", (0, 27, 12.3), (45, 10.6, 0.6))
    mb.box("wh", (0, 21.9, 4.2), (8, 0.4, 8.4))                                  # 가운데 현관 탑
    mb.box("rf", (0, 21.9, 8.6), (8.4, 0.6, 0.5))
    mb.box("wh", (0, 21.6, 1.4), (4.0, 0.3, 2.8))
    # 교문 기둥·철문(열림)
    for sx in (-1, 1):
        mb.box("wh", (sx * 3.6, 2.0, 1.4), (0.8, 0.8, 2.8))
        mb.box("rf", (sx * 3.6, 2.0, 2.9), (1.0, 1.0, 0.2))
        for k in range(8):
            mb.box("ir", (sx * (4.3 + k * 0.3), 1.5 + k * 0.05, 1.0), (0.04, 0.04, 2.0))
        mb.box("ir", (sx * 5.3, 1.7, 1.9), (2.2, 0.05, 0.06))
        mb.box("ir", (sx * 5.3, 1.7, 0.2), (2.2, 0.05, 0.06))
        # 울타리
        for k in range(20):
            mb.box("ir", (sx * (7.0 + k * 0.8), 2.0, 0.75), (0.05, 0.05, 1.5))
        mb.box("ir", (sx * 14.6, 2.0, 1.45), (15.2, 0.06, 0.06))
    R["room"] = mb.build(name, {"gs": grass, "rd": road, "br": brick, "wh": white, "ir": iron, "rf": roof}, bevel=0.01)
    win = FX.window_grid_mat("FrontWin", lit=(200, 230, 255), frac=0.2, strength=0.6, scale=4.0, body=(120, 160, 200))
    wb = MS.MB()
    for row in range(3):
        for k in range(10):
            x = -19 + k * 4.2
            if abs(x) < 4.5:
                continue
            wb.box("w", (x, 21.98, 2.0 + row * 3.4), (2.2, 0.02, 1.8))
    wb.build("FrontWindows", {"w": win})
    wall_text("SUNRISE HIGH SCHOOL", 0.55, (40, 50, 70), "FrontSign", (0, 21.65, 7.3), (R_(90), 0, 0), strength=0.0, extrude=0.02)
    # 벚나무
    trunk = T("Bark", "medieval_wood", 1.0, tint=(0.45, 0.32, 0.25))
    blos = M("Blossom", (255, 196, 214), 0.8)
    tb = MS.MB()
    rnd = random.Random(12)
    for k in range(7):
        for sx in (-1, 1):
            x, y = sx * rnd.uniform(4.2, 5.2), 6 + k * 2.4
            tb.cyl("t", (x, y, 1.2), 0.14, 2.4, 10)
            for j in range(6):
                tb.box("b", (x + rnd.uniform(-0.9, 0.9), y + rnd.uniform(-0.9, 0.9), 2.6 + rnd.uniform(0, 1.2)),
                       (rnd.uniform(0.8, 1.4),) * 2 + (rnd.uniform(0.6, 1.0),), MS.rotz(rnd.uniform(0, 1)))
    tb.build("FrontTrees", {"t": trunk, "b": blos}, bevel=0.08)
    FX.dust((0, 10, 2.5), (14, 24, 4), n=1500, name="Petals", rgb=(255, 200, 220), strength=1.2, r=(0.01, 0.02))
    FX.haze((-25, -5, 0), (25, 30, 12), density=0.004, color=(1.0, 0.95, 0.88), name="FrontHaze")
    return R
