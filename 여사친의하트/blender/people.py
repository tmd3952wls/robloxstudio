"""여사친의 하트 등장인물: 로블록스 R6 (시네마틱_테스트 roblox_char) + 머리카락·치마·교복·장신구.
하루는 고정 디자인 그대로. 새 의상은 RC.OUTFITS 에 런타임으로만 추가 (원본 라이브러리 수정 X).

하루를 좋아하는 여학생(하트가 뜨는 아이들)은 '여주' 스타일: 긴 머리 + 저마다 다른 특징(머리띠·사이드포니·트윈테일·큰 리본·땋은 머리),
큰 눈 + 볼터치. 배경 학생은 단순한 머리.
"""
import math
import os
import sys

import bmesh
import bpy
from mathutils import Vector

D = os.path.dirname(os.path.abspath(__file__))
LIB = os.path.join(D, "..", "..", "시네마틱_테스트", "lib")
sys.path.insert(0, LIB)
sys.path.insert(0, os.path.join(LIB, "..", "emotion"))
import mesh as MS  # noqa: E402
import pbr  # noqa: E402
import roblox_char as RC  # noqa: E402
import library as LB  # noqa: E402

S = RC.STUD
SKIN = (248, 230, 214)
NAVY = (44, 56, 92)
NAVY_T = (30, 38, 66)

# 표정 스타일: 여주 = 크고 반짝이는 눈 + 은은한 볼터치, 학생 = 기본
LB.STYLE_OVERRIDES["여주"] = dict(scale=1.0, face=dict(eye_w=0.092, eye_h=0.128, blush=0.32))
LB.STYLE_OVERRIDES["세아"] = dict(scale=1.0, face=dict(eye_w=0.094, eye_h=0.13, blush=0.12))
LB.STYLE_OVERRIDES["학생"] = dict(scale=1.0, face=dict())


def _girl(hair_c, style="학생", ribbon=(200, 40, 50), skirt=(60, 66, 96), **kw):
    d = dict(skin=SKIN, suit=NAVY, trim=NAVY_T, tie=None, bow=ribbon, shirt=(250, 250, 250), shorts=SKIN, shoes=(50, 40, 40),
             style=style, hair=None, hair_c=hair_c, skirt=skirt)
    d.update(kw)
    return d


def _boy(hair_c, **kw):
    d = dict(skin=SKIN, suit=NAVY, trim=NAVY_T, tie=(150, 30, 40), shirt=(250, 250, 250), shorts=(40, 44, 60),
             shoes=(40, 36, 36), style="학생", hair=None, hair_c=hair_c, hairstyle="short")
    d.update(kw)
    return d


OUTFITS = {
    # 세아 (여사친, 진짜 주인공): 허리까지 오는 밤갈색 생머리 + 앞머리 + 노란 별 머리핀, 분홍 가디건
    "세아": _girl((96, 58, 40), "세아", hairstyle="long", acc=("clip", (255, 205, 40)), suit=(236, 170, 186), trim=(214, 140, 160)),
    # 유나 (반장): 허리까지 오는 새까만 생머리 + 흰 머리띠 + 얇은 안경
    "유나": _girl((26, 22, 26), "여주", hairstyle="long", acc=("band", (250, 250, 250)), glasses=True),
    # 민지 (옆 반): 연갈색 웨이브 사이드 포니테일 + 분홍 곱창 머리끈, 연보라 리본
    "민지": _girl((176, 120, 76), "여주", hairstyle="side", acc=("scrunchie", (255, 140, 180)), ribbon=(170, 120, 220)),
    # 하트 여학생들 (주인공 느낌으로 저마다 다르게)
    "여주A": _girl((210, 120, 120), "여주", hairstyle="twin", acc=("bows", (255, 90, 120))),          # 장밋빛 트윈테일
    "여주B": _girl((150, 70, 40), "여주", hairstyle="long", acc=("bigbow", (230, 40, 60))),           # 적갈색 긴 머리 + 큰 리본
    "여주C": _girl((40, 44, 90), "여주", hairstyle="braid", acc=("clip", (140, 220, 255))),           # 남색 땋은 머리
    "여주D": _girl((236, 200, 120), "여주", hairstyle="long", acc=("band", (255, 120, 150))),         # 금발 + 분홍 머리띠
    # 배경 학생
    "여학생A": _girl((40, 30, 28), hairstyle="bob"),
    "여학생B": _girl((70, 46, 34), hairstyle="pony"),
    "여학생C": _girl((110, 80, 60), hairstyle="bob"),
    "남학생A": _boy((30, 26, 24)),
    "남학생B": _boy((80, 54, 38)),
}
for k, v in OUTFITS.items():
    RC.OUTFITS[k] = v
HEROINES = ["여주A", "여주B", "여주C", "여주D"]


def _mat(name, rgb, rough=0.55, sheen=False):
    m = bpy.data.materials.get(name)
    if m:
        return m
    m = RC.plastic(name, rgb, rough=rough)
    if sheen:                                       # 머리카락 윤기
        bs = m.node_tree.nodes["Principled BSDF"]
        bs.inputs["Coat Weight"].default_value = 0.35
        bs.inputs["Coat Roughness"].default_value = 0.25
    return m


def add_hair(ch, outfit):
    o = RC.OUTFITS[outfit]
    st = o.get("hairstyle")
    if not st:
        return None
    hs = 1.2 * S
    hm = _mat(f"{outfit}_hair", o["hair_c"], 0.45, sheen=True)
    mb = MS.MB()
    top = hs * 1.0
    # 머리 위·뒤·옆 덮개 (머리통보다 살짝 크게)
    mb.box("h", (0, hs * 0.04, top + hs * 0.03), (hs * 1.1, hs * 1.08, hs * 0.22))
    mb.box("h", (0, hs * 0.53, hs * 0.58), (hs * 1.1, hs * 0.16, hs * 0.9))
    for sx in (-1, 1):
        mb.box("h", (sx * hs * 0.54, hs * 0.1, hs * 0.66), (hs * 0.12, hs * 0.88, hs * 0.76))
    if st == "short":
        mb.box("h", (0, -hs * 0.48, hs * 0.96), (hs * 1.04, hs * 0.12, hs * 0.16))
        ob = mb.build(f"{ch.name}_hair", {"h": hm}, ch.col, bevel=0.012)
        ob.parent = ch.head
        return ob
    # 앞머리: 갈래 4개 (끝이 살짝 엇갈림)
    for k, dx in enumerate((-0.36, -0.12, 0.12, 0.36)):
        ln = 0.3 + 0.06 * ((k * 7) % 3)
        mb.box("h", (dx * hs, -hs * 0.51, hs * (1.0 - ln / 2)), (hs * 0.26, hs * 0.1, hs * ln), MS.roty(0.08 * (1 if dx > 0 else -1)))
    long_ = st in ("long", "twin", "side", "braid")
    if st == "long":
        mb.box("h", (0, hs * 0.56, -hs * 0.35), (hs * 1.14, hs * 0.18, hs * 1.9))            # 허리까지 오는 뒷머리
        mb.box("h", (0, hs * 0.5, -hs * 1.28), (hs * 1.0, hs * 0.14, hs * 0.12))             # 끝 다듬기
        for sx in (-1, 1):                                                                  # 어깨 앞으로 내려온 옆머리
            mb.box("h", (sx * hs * 0.58, -hs * 0.12, hs * 0.15), (hs * 0.16, hs * 0.42, hs * 1.15))
    elif st == "bob":
        mb.box("h", (0, hs * 0.5, hs * 0.16), (hs * 1.14, hs * 0.2, hs * 0.32))
        for sx in (-1, 1):
            mb.box("h", (sx * hs * 0.58, -hs * 0.02, hs * 0.2), (hs * 0.14, hs * 0.72, hs * 0.36))
    elif st == "pony":
        mb.box("h", (0, hs * 0.7, hs * 0.75), (hs * 0.3, hs * 0.3, hs * 0.26))
        mb.box("h", (0, hs * 0.82, hs * 0.25), (hs * 0.26, hs * 0.22, hs * 0.8))
    elif st == "twin":
        for sx in (-1, 1):                                                                  # 길게 늘어진 트윈테일
            mb.box("h", (sx * hs * 0.72, hs * 0.2, hs * 0.82), (hs * 0.32, hs * 0.3, hs * 0.26))
            mb.box("h", (sx * hs * 0.84, hs * 0.22, hs * 0.0), (hs * 0.3, hs * 0.3, hs * 1.4), MS.roty(sx * 0.12))
            mb.box("h", (sx * hs * 0.92, hs * 0.22, -hs * 0.85), (hs * 0.24, hs * 0.24, hs * 0.5), MS.roty(sx * 0.2))
        mb.box("h", (0, hs * 0.55, hs * 0.2), (hs * 1.1, hs * 0.16, hs * 0.5))
    elif st == "side":                                                                      # 오른쪽 어깨로 넘긴 웨이브 사이드 포니
        mb.box("h", (hs * 0.6, hs * 0.25, hs * 0.55), (hs * 0.34, hs * 0.34, hs * 0.3))
        for k in range(4):
            z = hs * (0.25 - k * 0.42)
            mb.box("h", (hs * (0.72 + 0.06 * (-1) ** k), -hs * 0.05, z), (hs * 0.36, hs * 0.34, hs * 0.46), MS.roty(0.25 * (-1) ** k))
        mb.box("h", (0, hs * 0.55, hs * 0.2), (hs * 1.1, hs * 0.16, hs * 0.5))
    elif st == "braid":                                                                     # 등 뒤로 땋아 내린 머리
        mb.box("h", (0, hs * 0.55, hs * 0.2), (hs * 1.1, hs * 0.16, hs * 0.5))
        for k in range(6):
            mb.box("h", (hs * 0.04 * (-1) ** k, hs * 0.66, hs * (-0.05 - k * 0.24)), (hs * 0.28, hs * 0.22, hs * 0.26), MS.roty(0.35 * (-1) ** k))
    ob = mb.build(f"{ch.name}_hair", {"h": hm}, ch.col, bevel=0.034 if long_ else 0.02)
    ob.modifiers["Bevel"].segments = 3
    ob.parent = ch.head
    _accessory(ch, outfit, hs)
    if o.get("glasses"):
        g = MS.MB()
        gm = _mat("glasses_frame", (60, 40, 50), 0.3)
        for sx in (-1, 1):
            for z, w, h_ in ((0.57, 0.3, 0.025), (0.39, 0.3, 0.025)):
                g.box("g", (sx * hs * 0.2, -hs * 0.505, hs * z), (hs * w, 0.006, hs * h_))
            for dx in (-1, 1):
                g.box("g", (sx * hs * 0.2 + dx * hs * 0.15, -hs * 0.505, hs * 0.48), (hs * 0.025, 0.006, hs * 0.2))
        go = g.build(f"{ch.name}_glasses", {"g": gm}, ch.col)
        go.parent = ch.head
    return ob


def _accessory(ch, outfit, hs):
    acc = RC.OUTFITS[outfit].get("acc")
    if not acc:
        return
    kind, col = acc
    m = _mat(f"{outfit}_acc", col, 0.35)
    mb = MS.MB()
    if kind == "band":                                                    # 머리띠
        mb.box("a", (0, -hs * 0.05, top_z(hs) + hs * 0.07), (hs * 1.16, hs * 0.16, hs * 0.08))
        for sx in (-1, 1):
            mb.box("a", (sx * hs * 0.6, -hs * 0.05, hs * 0.8), (hs * 0.06, hs * 0.16, hs * 0.4))
    elif kind == "clip":                                                  # 별 모양 머리핀 (옆 앞머리)
        cx, cz = -hs * 0.36, hs * 0.86
        mb.box("a", (cx, -hs * 0.575, cz), (hs * 0.22, 0.012, hs * 0.07), MS.roty(0.4))
        mb.box("a", (cx, -hs * 0.578, cz), (hs * 0.22, 0.012, hs * 0.07), MS.roty(-0.4))
        mb.box("a", (cx, -hs * 0.581, cz), (hs * 0.07, 0.012, hs * 0.2))
    elif kind == "scrunchie":
        mb.cyl("a", (hs * 0.6, hs * 0.2, hs * 0.5), hs * 0.22, hs * 0.12, 16, axis="x")
    elif kind in ("bows", "bigbow"):
        spots = [(-hs * 0.72, hs * 0.2, hs * 0.98), (hs * 0.72, hs * 0.2, hs * 0.98)] if kind == "bows" else [(0, hs * 0.66, hs * 0.75)]
        sc = 1.0 if kind == "bows" else 1.8
        for x, y, z in spots:
            for sx in (-1, 1):
                mb.box("a", (x + sx * hs * 0.13 * sc, y, z), (hs * 0.22 * sc, hs * 0.1, hs * 0.16 * sc), MS.roty(sx * 0.35))
            mb.box("a", (x, y, z), (hs * 0.09 * sc, hs * 0.12, hs * 0.09 * sc))
    if mb.parts:
        o = mb.build(f"{ch.name}_acc", {"a": m}, ch.col, bevel=0.008)
        o.parent = ch.head


def top_z(hs):
    return hs * 1.0


def add_skirt(ch, outfit):
    o = RC.OUTFITS[outfit]
    if not o.get("skirt"):
        return None
    sm = _mat(f"{outfit}_skirt", o["skirt"], 0.7)
    bm = bmesh.new()
    top_w, bot_w, d0, d1, h = 2.04 * S, 2.5 * S, 1.04 * S, 1.4 * S, 1.0 * S
    vs = []
    for z, w, d in ((0.05 * S, top_w, d0), (-h, bot_w, d1)):
        for x, y in ((-w / 2, -d / 2), (w / 2, -d / 2), (w / 2, d / 2), (-w / 2, d / 2)):
            vs.append(bm.verts.new((x, y, z)))
    for f in ((0, 1, 5, 4), (1, 2, 6, 5), (2, 3, 7, 6), (3, 0, 4, 7), (3, 2, 1, 0), (4, 5, 6, 7)):
        bm.faces.new([vs[i] for i in f])
    me = bpy.data.meshes.new(f"{ch.name}_skirt")
    bm.to_mesh(me)
    bm.free()
    me.materials.append(sm)
    ob = bpy.data.objects.new(f"{ch.name}_skirt", me)
    ch.col.objects.link(ob)
    ob.parent = ch.hip
    return ob


def add_bow(ch, outfit):
    """블라우스 깃의 리본 매듭"""
    o = RC.OUTFITS[outfit]
    if not o.get("bow"):
        return None
    m = _mat(f"{outfit}_bow", o["bow"], 0.4)
    mb = MS.MB()
    y = -0.5 * S - 0.03
    z = 1.82 * S
    for sx in (-1, 1):
        mb.box("b", (sx * 0.2 * S, y, z), (0.34 * S, 0.05, 0.22 * S), MS.roty(sx * 0.3))
        mb.box("b", (sx * 0.1 * S, y + 0.004, z - 0.3 * S), (0.13 * S, 0.04, 0.4 * S), MS.roty(sx * 0.25))
    mb.box("b", (0, y - 0.01, z), (0.12 * S, 0.06, 0.13 * S))
    ob = mb.build(f"{ch.name}_bow", {"b": m}, ch.col, bevel=0.006)
    ob.parent = ch.torso
    return ob


def add_lashes(ch, outfit):
    """여주·세아: 눈꼬리 속눈썹 (얼굴 앞면, 바깥쪽 위로 살짝)"""
    if RC.OUTFITS[outfit].get("style") not in ("여주", "세아"):
        return None
    hs = 1.2 * S
    m = _mat("lash", (24, 18, 20), 0.5)
    mb = MS.MB()
    for sx in (-1, 1):
        for k, (dz, ang) in enumerate(((0.0, 0.5), (0.05, 0.9))):
            mb.box("l", (sx * hs * (0.33 + 0.03 * k), -hs * 0.5 - 0.004, hs * (0.6 + dz)), (hs * 0.09, 0.004, hs * 0.022), MS.roty(-sx * ang))
    ob = mb.build(f"{ch.name}_lash", {"l": m}, ch.col)
    ob.parent = ch.head
    return ob


def make(name, outfit, loc, yaw, scale=1.0):
    ch = RC.Char(name, outfit, loc, yaw, scale=scale)
    add_hair(ch, outfit)
    add_skirt(ch, outfit)
    add_bow(ch, outfit)
    add_lashes(ch, outfit)
    return ch
