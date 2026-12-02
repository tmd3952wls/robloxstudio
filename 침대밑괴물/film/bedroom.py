"""침대 밑 괴물 — 하루의 침실 세트 (넓게: 괴물 키 3.4m, 전신 와이드 구도용).
좌표(블렌더 m): 방 x[-4.5,4.5] y[-5,5], 천장 4.4. 북쪽 벽(y=+5)에 침대 머리, 서쪽 벽(x=-4.5)에 큰 창, 동쪽 벽(x=+4.5)에 옷장.
"""
import math
import random

import bpy
from mathutils import Vector

import mary_world as W
from mary_world import MS

X0, X1, Y0, Y1, H = -4.5, 4.5, -5.0, 5.0, 4.4
# 침대: 다리가 긴 높은 침대 (밑 공간 0.95m — 괴물 머리가 들어감). 길이 방향 = y
BED_X, BED_Y0, BED_Y1, BED_W = -2.2, 1.9, 4.75, 1.95      # 2026-12-02 폭 1.5->1.95: 괴물이 팔꿈치를 벌리고 침대 다리 사이로 기어 나오게
BED_UNDER = 0.72          # 침대 밑 높이 (프레임 아래) — 2026-12-02 0.95 는 너무 높아서 낮춤
MAT_TOP = 1.15            # 매트리스 윗면
# 옷장 (동쪽 벽) — 문은 -x 쪽(방 안)을 봄. 오른쪽 문(남쪽 경첩) 이 움직임
CL_X, CL_Y0, CL_Y1, CL_H, CL_D = 4.5, -0.6, 1.8, 3.0, 0.8
CLOCK = Vector((-0.85, 4.45, 0.0))      # 협탁 위치 (시계는 그 위)


def M(name, rgb, rough=0.6, **k):
    return W.M(name, rgb, rough, **k)


def wood_floor(name="BRFloor"):
    m = bpy.data.materials.get(name)
    if m:
        return m
    m = bpy.data.materials.new(name)
    m.use_nodes = True
    nt = m.node_tree
    b = nt.nodes["Principled BSDF"]
    tc = nt.nodes.new("ShaderNodeTexCoord")
    br = nt.nodes.new("ShaderNodeTexBrick")
    br.inputs["Scale"].default_value = 1.0
    br.inputs["Mortar Size"].default_value = 0.004
    br.inputs["Brick Width"].default_value = 1.6
    br.inputs["Row Height"].default_value = 0.16
    br.inputs["Color1"].default_value = (0.32, 0.2, 0.12, 1)
    br.inputs["Color2"].default_value = (0.24, 0.15, 0.09, 1)
    br.inputs["Mortar"].default_value = (0.06, 0.04, 0.03, 1)
    nt.links.new(tc.outputs["Object"], br.inputs["Vector"])
    nz = nt.nodes.new("ShaderNodeTexNoise")
    nz.inputs["Scale"].default_value = 30.0
    mp = nt.nodes.new("ShaderNodeMapping")
    mp.inputs["Scale"].default_value = (1, 18, 1)
    nt.links.new(tc.outputs["Object"], mp.inputs["Vector"])
    nt.links.new(mp.outputs[0], nz.inputs["Vector"])
    mix = nt.nodes.new("ShaderNodeMix")
    mix.data_type = "RGBA"
    mix.blend_type = "MULTIPLY"
    mix.inputs["Factor"].default_value = 0.35
    a = [s for s in mix.inputs if s.name == "A" and s.type == "RGBA"][0]
    bb = [s for s in mix.inputs if s.name == "B" and s.type == "RGBA"][0]
    nt.links.new(br.outputs["Color"], a)
    nt.links.new(nz.outputs["Color"], bb)
    nt.links.new([s for s in mix.outputs if s.name == "Result" and s.type == "RGBA"][0], b.inputs["Base Color"])
    b.inputs["Roughness"].default_value = 0.45
    b.inputs["Coat Weight"].default_value = 0.15
    return m


def build():
    col = bpy.data.collections.new("Bedroom")
    bpy.context.scene.collection.children.link(col)
    R = {"col": col}
    wall = W.stripe_wallpaper("BRWall", (52, 64, 92), (44, 54, 80), 0.16)
    trim = M("BRTrim", (220, 216, 206), 0.4)
    ceil = M("BRCeil", (180, 182, 190), 0.8)
    floor = wood_floor()
    mb = MS.MB()
    mb.box("floor", (0, 0, -0.05), (X1 - X0, Y1 - Y0, 0.1))
    mb.box("ceil", (0, 0, H + 0.05), (X1 - X0, Y1 - Y0, 0.1))
    # 벽 (창문 자리는 비움: 서쪽 벽 y[-0.6, 1.6] z[1.0, 3.3])
    WY0, WY1, WZ0, WZ1 = -1.0, 1.4, 1.0, 3.4
    mb.box("wall", (0, Y1 + 0.05, H / 2), (X1 - X0, 0.1, H))                 # 북
    mb.box("wall", (0, Y0 - 0.05, H / 2), (X1 - X0, 0.1, H))                 # 남
    mb.box("wall", (X1 + 0.05, 0, H / 2), (0.1, Y1 - Y0, H))                 # 동
    mb.box("wall", (X0 - 0.05, (Y0 + WY0) / 2, H / 2), (0.1, WY0 - Y0, H))   # 서 (창 남쪽)
    mb.box("wall", (X0 - 0.05, (WY1 + Y1) / 2, H / 2), (0.1, Y1 - WY1, H))   # 서 (창 북쪽)
    mb.box("wall", (X0 - 0.05, (WY0 + WY1) / 2, WZ0 / 2), (0.1, WY1 - WY0, WZ0))
    mb.box("wall", (X0 - 0.05, (WY0 + WY1) / 2, (WZ1 + H) / 2), (0.1, WY1 - WY0, H - WZ1))
    # 걸레받이·몰딩
    for (c, s) in (((0, Y1 - 0.01, 0.07), (X1 - X0, 0.03, 0.14)), ((0, Y0 + 0.01, 0.07), (X1 - X0, 0.03, 0.14)),
                   ((X1 - 0.01, 0, 0.07), (0.03, Y1 - Y0, 0.14)), ((X0 + 0.01, 0, 0.07), (0.03, Y1 - Y0, 0.14))):
        mb.box("trim", c, s)
        mb.box("trim", (c[0], c[1], H - 0.06), (s[0], s[1], 0.12))
    # 창틀 + 십자 창살
    for c, s in (((X0, (WY0 + WY1) / 2, WZ0), (0.16, WY1 - WY0 + 0.16, 0.08)), ((X0, (WY0 + WY1) / 2, WZ1), (0.16, WY1 - WY0 + 0.16, 0.08)),
                 ((X0, WY0, (WZ0 + WZ1) / 2), (0.16, 0.08, WZ1 - WZ0)), ((X0, WY1, (WZ0 + WZ1) / 2), (0.16, 0.08, WZ1 - WZ0)),
                 ((X0, (WY0 + WY1) / 2, (WZ0 + WZ1) / 2), (0.1, 0.05, WZ1 - WZ0)), ((X0, (WY0 + WY1) / 2, (WZ0 + WZ1) / 2), (0.1, WY1 - WY0, 0.05))):
        mb.box("trim", c, s)
    mb.box("trim", (X0 + 0.12, (WY0 + WY1) / 2, WZ0 - 0.03), (0.28, WY1 - WY0 + 0.3, 0.06))      # 창턱
    R["room"] = mb.build("BRRoom", {"floor": floor, "ceil": ceil, "wall": wall, "trim": trim}, col, bevel=0.004)
    # 창밖: 밤하늘 판 (달빛) — 아침 장면에서 색을 바꿈
    sky = M("BRSky", (40, 60, 110), 1.0, emit=(60, 90, 160), emit_str=1.2)
    R["sky_m"] = sky
    mb = MS.MB()
    mb.box("sky", (X0 - 1.2, (WY0 + WY1) / 2, (WZ0 + WZ1) / 2), (0.05, 6, 5))
    R["sky"] = mb.build("BRSkyPanel", {"sky": sky}, col)
    # 커튼 (양옆)
    cur = M("BRCurtain", (90, 30, 40), 0.85)
    mb = MS.MB()
    for yy in (WY0 - 0.35, WY1 + 0.35):
        for k in range(5):
            mb.box("c", (X0 + 0.14 + 0.02 * (k % 2), yy + (k - 2) * 0.09, (WZ0 + WZ1) / 2 + 0.25), (0.05, 0.1, WZ1 - WZ0 + 0.9))
    mb.box("c", (X0 + 0.12, (WY0 + WY1) / 2, WZ1 + 0.5), (0.04, WY1 - WY0 + 1.5, 0.06))
    mb.build("BRCurtains", {"c": cur}, col, bevel=0.01)
    R.update(bed(col))
    R.update(closet(col))
    R.update(furniture(col))
    R["posters"] = posters(col)
    R["clock_txt"] = clock(col)
    R["tally"] = tally(col)
    R["WIN"] = (X0, (WY0 + WY1) / 2, (WZ0 + WZ1) / 2)
    return R


def bed(col):
    wood = M("BRBedWood", (120, 76, 46), 0.5, coat=0.2)
    sheet = M("BRSheet", (210, 214, 226), 0.8)
    blanket = M("BRBlanket", (52, 96, 170), 0.85)
    pillow = M("BRPillow", (236, 236, 240), 0.8)
    under = M("BRUnder", (14, 12, 12), 0.9)
    cx, cy = BED_X, (BED_Y0 + BED_Y1) / 2
    L_, W_ = BED_Y1 - BED_Y0, BED_W
    mb = MS.MB()
    for sx in (-1, 1):
        for sy in (-1, 1):
            mb.box("wood", (cx + sx * (W_ / 2 - 0.06), cy + sy * (L_ / 2 - 0.06), (BED_UNDER + 0.12) / 2), (0.1, 0.1, BED_UNDER + 0.12))
    mb.box("wood", (cx, cy, BED_UNDER + 0.06), (W_, L_, 0.12))                       # 프레임
    mb.box("under", (cx, cy, BED_UNDER - 0.005), (W_ - 0.06, L_ - 0.06, 0.01))         # 밑면 (어둡게)
    mb.box("wood", (cx, BED_Y1 - 0.04, BED_UNDER + 0.75), (W_ + 0.06, 0.08, 1.5))     # 머리판
    mb.box("wood", (cx, BED_Y0 + 0.04, BED_UNDER + 0.32), (W_ + 0.06, 0.08, 0.64))    # 발판 (낮게: 괴물 얼굴이 보이게 위쪽만)
    mb.box("sheet", (cx, cy, BED_UNDER + 0.24), (W_ - 0.08, L_ - 0.16, 0.24))          # 매트리스
    mb.box("blanket", (cx, cy - 0.35, MAT_TOP - 0.01), (W_ - 0.02, L_ - 0.85, 0.06))
    mb.box("blanket", (cx - W_ / 2 + 0.01, cy - 0.35, MAT_TOP - 0.2), (0.04, L_ - 0.85, 0.42))    # 옆으로 늘어진 이불
    mb.box("blanket", (cx + W_ / 2 - 0.01, cy - 0.35, MAT_TOP - 0.2), (0.04, L_ - 0.85, 0.42))
    mb.box("pillow", (cx, BED_Y1 - 0.4, MAT_TOP + 0.06), (W_ - 0.4, 0.42, 0.16))
    ob = mb.build("BRBed", {"wood": wood, "sheet": sheet, "blanket": blanket, "pillow": pillow, "under": under}, col, bevel=0.02)
    # 발판 아래는 비어 있음 (발판 높이 0.64 -> 위로 프레임 사이 틈 없음). 괴물 얼굴은 발판 아래로 보이게 발판을 매트리스 쪽으로 올림
    return {"bed": ob}


def closet(col):
    wood = M("BRClWood", (236, 232, 222), 0.45)
    dark = M("BRClIn", (8, 8, 10), 0.95)
    knob = M("BRKnob", (190, 160, 90), 0.25, metal=1.0)
    x = CL_X - CL_D / 2
    cy = (CL_Y0 + CL_Y1) / 2
    W_ = CL_Y1 - CL_Y0
    mb = MS.MB()
    mb.box("wood", (x, cy, CL_H + 0.05), (CL_D + 0.08, W_ + 0.08, 0.1))               # 지붕
    mb.box("wood", (x, cy, 0.06), (CL_D + 0.04, W_ + 0.04, 0.12))                       # 바닥판
    mb.box("wood", (x, CL_Y0 - 0.03, CL_H / 2), (CL_D, 0.06, CL_H))
    mb.box("wood", (x, CL_Y1 + 0.03, CL_H / 2), (CL_D, 0.06, CL_H))
    mb.box("dark", (CL_X - 0.02, cy, CL_H / 2), (0.03, W_, CL_H))                       # 안쪽 뒷면 (아주 어둡게)
    mb.box("dark", (x, cy, CL_H - 0.02), (CL_D - 0.04, W_, 0.02))
    mb.box("wood", (x + 0.05, cy, CL_H - 0.45), (0.03, W_ - 0.1, 0.03))                 # 옷걸이 봉
    ob = mb.build("BRCloset", {"wood": wood, "dark": dark}, col, bevel=0.01)
    # 문 두 짝: 피벗 = 경첩 (방 쪽 앞면 x = CL_X - CL_D)
    doors = {}
    fx = CL_X - CL_D
    for side, hy in (("N", CL_Y1), ("S", CL_Y0)):
        piv = bpy.data.objects.new(f"BRDoorPiv{side}", None)
        col.objects.link(piv)
        piv.location = (fx, hy, 0)
        sgn = -1 if side == "N" else 1
        mb = MS.MB()
        mb.box("wood", (-0.025, sgn * W_ / 4, CL_H / 2 + 0.05), (0.05, W_ / 2 - 0.01, CL_H - 0.12))
        for zz in (0.55, 1.6, 2.5):
            mb.box("wood", (-0.055, sgn * W_ / 4, zz), (0.02, W_ / 2 - 0.22, 0.5 if zz > 1 else 0.6))     # 판넬 무늬
        mb.box("knob", (-0.08, sgn * (W_ / 2 - 0.12), 1.35), (0.04, 0.04, 0.08))
        d = mb.build(f"BRDoor{side}", {"wood": wood, "knob": knob}, col, bevel=0.008)
        d.parent = piv
        doors[side] = piv
    # 재킷 (옷걸이) — 그림자가 줄어들어 이것만 남음
    jk = M("BRJacket", (130, 36, 34), 0.8)
    hg = M("BRHanger", (160, 120, 70), 0.4)
    mb = MS.MB()
    jx, jy = x + 0.05, cy - 0.35
    mb.box("hg", (jx, jy, CL_H - 0.5), (0.02, 0.42, 0.03), MS.rotx(0.0))
    mb.box("jk", (jx, jy, CL_H - 0.95), (0.18, 0.46, 0.85))
    for s_ in (-1, 1):
        mb.box("jk", (jx, jy + s_ * 0.3, CL_H - 1.0), (0.14, 0.14, 0.78), MS.rotx(s_ * 0.12))
    jacket = mb.build("BRJacket", {"jk": jk, "hg": hg}, col, bevel=0.03)
    return {"closet": ob, "doors": doors, "jacket": jacket, "CL_FRONT": fx, "CL_CY": cy}


def furniture(col):
    wood = M("BRDesk", (150, 104, 66), 0.5)
    lampm = M("BRLamp", (240, 220, 170), 0.6, emit=(255, 200, 130), emit_str=0.0)
    rug = M("BRRug", (150, 46, 52), 0.95)
    rug2 = M("BRRug2", (220, 190, 120), 0.95)
    toy = M("BRToy", (230, 190, 40), 0.4)
    toy2 = M("BRToy2", (60, 170, 90), 0.4)
    mb = MS.MB()
    # 협탁 + 시계 받침
    mb.box("wood", (CLOCK.x, CLOCK.y, 0.36), (0.6, 0.5, 0.72))
    # 책상·의자 (남서쪽)
    mb.box("wood", (-3.5, -3.6, 0.76), (1.6, 0.8, 0.06))
    for sx in (-1, 1):
        for sy in (-1, 1):
            mb.box("wood", (-3.5 + sx * 0.72, -3.6 + sy * 0.32, 0.38), (0.06, 0.06, 0.76))
    mb.box("wood", (-3.4, -2.85, 0.45), (0.5, 0.5, 0.05))
    mb.box("wood", (-3.4, -2.62, 0.75), (0.5, 0.05, 0.6))
    # 책장 (남쪽 벽 동쪽)
    mb.box("wood", (2.6, -4.75, 1.1), (1.6, 0.4, 2.2))
    ob = mb.build("BRFurn", {"wood": wood}, col, bevel=0.01)
    # 러그 (둥근 느낌: 원기둥)
    mb = MS.MB()
    mb.cyl("rug", (0.3, 0.6, 0.006), 2.0, 0.012, segs=48)
    mb.cyl("rug2", (0.3, 0.6, 0.013), 1.6, 0.004, segs=48)
    mb.build("BRRug", {"rug": rug, "rug2": rug2}, col)
    # 장난감 블록·공
    mb = MS.MB()
    rnd = random.Random(4)
    for i in range(7):
        mb.box("t" if i % 2 else "t2", (-2.8 + rnd.uniform(-0.4, 0.4), -1.6 + rnd.uniform(-0.5, 0.5), 0.08), (0.16, 0.16, 0.16), MS.rotz(rnd.uniform(0, 1)))
    mb.build("BRToys", {"t": toy, "t2": toy2}, col, bevel=0.02)
    # 책장 위 책들
    mb = MS.MB()
    cols = [(180, 50, 50), (50, 90, 170), (230, 180, 50), (60, 140, 80), (120, 70, 150)]
    for r_ in range(3):
        for i in range(8):
            mb.box(f"b{i % 5}", (2.0 + i * 0.16, -4.62, 0.35 + r_ * 0.7), (0.12, 0.26, 0.5 - 0.08 * (i % 3)))
    mb.build("BRBooks", {f"b{k}": M(f"BRBook{k}", c, 0.6) for k, c in enumerate(cols)}, col, bevel=0.006)
    return {"furn": ob}


def posters(col):
    """벽 포스터 4장 (글자 없이 그림만) — 각자 피벗으로 떼어져 날아감"""
    out = []
    specs = [
        ("rocket", (0.4, Y1 - 0.02, 2.4), 0.0, (230, 120, 40), (30, 40, 90)),
        ("planet", (2.2, Y1 - 0.02, 2.2), 0.0, (90, 200, 230), (60, 30, 90)),
        ("dino", (X1 - 0.02, -2.3, 2.3), math.pi / 2, (90, 180, 70), (240, 220, 160)),
        ("star", (X1 - 0.02, 3.3, 2.5), math.pi / 2, (250, 220, 60), (30, 30, 60)),
    ]
    for nm, loc, rz, c1, c2 in specs:
        piv = bpy.data.objects.new(f"Poster_{nm}", None)
        col.objects.link(piv)
        piv.location = loc
        piv.rotation_euler.z = rz
        bg = M(f"PosterBg_{nm}", c2, 0.7)
        fg = M(f"PosterFg_{nm}", c1, 0.5)
        wt = M("PosterWhite", (245, 245, 240), 0.6)
        mb = MS.MB()
        mb.box("wt", (0, -0.005, 0), (1.0, 0.008, 1.3))
        mb.box("bg", (0, -0.011, 0), (0.9, 0.006, 1.2))
        if nm == "rocket":
            mb.box("fg", (0, -0.016, 0.05), (0.18, 0.006, 0.6))
            mb.box("fg", (0, -0.016, 0.42), (0.1, 0.006, 0.14), MS.roty(0.785))
            mb.box("wt", (0, -0.017, -0.35), (0.3, 0.004, 0.12))
        elif nm == "planet":
            mb.cyl("fg", (0, -0.016, 0.05), 0.3, 0.006, segs=32, axis="y")
            mb.box("wt", (0, -0.018, 0.05), (0.8, 0.004, 0.05), MS.roty(0.3))
        elif nm == "dino":
            mb.box("fg", (0, -0.016, -0.05), (0.5, 0.006, 0.3))
            mb.box("fg", (0.28, -0.016, 0.2), (0.12, 0.006, 0.4))
            mb.box("fg", (0.36, -0.016, 0.42), (0.22, 0.006, 0.12))
        else:
            for k in range(5):
                a = k * 2 * math.pi / 5
                mb.box("fg", (0.22 * math.sin(a), -0.016, 0.22 * math.cos(a)), (0.1, 0.006, 0.36), MS.roty(-a))
        ob = mb.build(f"PosterM_{nm}", {"wt": wt, "bg": bg, "fg": fg}, col)
        ob.parent = piv
        out.append(piv)
    return out


def clock(col):
    """협탁 위 디지털 시계 — 빨간 숫자 (글자 전부 보이게 크게)"""
    body = M("BRClock", (24, 24, 28), 0.4)
    red = M("BRClockRed", (255, 40, 30), 0.4, emit=(255, 30, 20), emit_str=12.0)
    mb = MS.MB()
    mb.box("b", (CLOCK.x, CLOCK.y, 0.86), (0.44, 0.2, 0.26))
    mb.build("BRClockBody", {"b": body}, col, bevel=0.02)
    txt = {}
    for s in ("3:31", "3:33"):
        t = W.text(s, 0.16, red, f"Clock_{s}", (CLOCK.x, CLOCK.y - 0.105, 0.81), extrude=0.003)
        txt[s] = t
    return txt


def tally(col):
    """침대 밑 바닥의 긁은 자국 (7년 = 2500번) — 다섯 줄 묶음"""
    m = M("BRTally", (70, 40, 26), 0.9)
    mb = MS.MB()
    rnd = random.Random(7)
    n = 0
    for gx in range(9):
        for gy in range(16):
            x = BED_X - BED_W / 2 + 0.12 + gx * 0.15
            y = BED_Y0 + 0.15 + gy * 0.16
            for k in range(4):
                mb.box("m", (x + k * 0.022, y, 0.002), (0.006, 0.09, 0.002), MS.rotz(rnd.uniform(-0.05, 0.05)))
            mb.box("m", (x + 0.033, y, 0.003), (0.006, 0.12, 0.002), MS.rotz(0.9))
            n += 5
    return mb.build("BRTally", {"m": m}, col)
