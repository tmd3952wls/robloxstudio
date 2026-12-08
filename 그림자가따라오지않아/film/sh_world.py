"""정답을 보는 안경 — 배경 세트 모음 (Blender 5.3, 미터, z 위, 바닥 z=0).
세트: hallway(밤/낮 학교 복도 + 분실물 상자), classroom(미래형 시험 교실, 맨 뒤 빈 책상 THEO),
      kitchen(하루네 식탁, 밤), bedroom(하루 방, 아침), garden(학교 정원, 아침).
소품: ai_glasses(은색 AI 안경, 렌즈 발광), wear_glasses(캐릭터 얼굴에 씌움), answer_text(금빛 정답 글자),
      photo_album, pencil, exam_paper.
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
S = W.S
FONT = os.path.join(D, "..", "audio", "fonts", "TikTokSansCaption-700.ttf")


def M(name, rgb, rough=0.5, metal=0.0, emit=None, emit_str=0.0, coat=0.0):
    return W.M(name, rgb, rough, metal, emit, emit_str, coat)


def T(name, aid, tile=1.0, tint=None, var=0.12, rough_add=0.0):
    return W.T(name, aid, tile=tile, tint=tint, var=var, rough_add=rough_add)


def emit_mat(name, rgb, strength):
    m = bpy.data.materials.get(name)
    if m:
        return m
    return pbr.flat_mat(name, pbr.srgb(*rgb), 0.5, 0.0, pbr.srgb(*rgb), strength)


def glass_mat(name="Glass", tint=(0.9, 0.95, 0.98), rough=0.02):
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


def text(body, size, mat, name, loc, rot=(R_(90), 0, 0), extrude=0.004, align="CENTER"):
    return W.text(body, size, mat, name, loc, rot=rot, font=FONT, extrude=extrude, align=align)


def tile_floor(name, a=(206, 208, 212), b=(190, 194, 200), size=0.6, rough=0.22):
    return W.tile_mat(name, a, b, size, rough)


# ------------------------------------------------------------------ AI 안경
def lens_mat(name="LensGlow", rgb=(70, 170, 255), strength=0.0):
    """렌즈: 살짝 비치는 유리 + 발광 (strength 를 키우면 파랗게/금빛으로 빛남)"""
    m = bpy.data.materials.get(name)
    if m:
        return m
    m = pbr.flat_mat(name, (0.75, 0.85, 0.95), 0.05, 0.0, pbr.srgb(*rgb), strength)
    bs = m.node_tree.nodes["Principled BSDF"]
    bs.inputs["Transmission Weight"].default_value = 0.85
    bs.inputs["IOR"].default_value = 1.3
    return m


def set_lens(mat, rgb=None, strength=None):
    bs = mat.node_tree.nodes["Principled BSDF"]
    if rgb is not None:
        bs.inputs["Emission Color"].default_value = tuple(pbr.srgb(*rgb)) + (1.0,)
    if strength is not None:
        bs.inputs["Emission Strength"].default_value = strength


def ai_glasses(name="AIGlasses", lens=None, scale=1.0, cracked=False):
    """은색 AI 안경 (안경 다리 포함). 원점 = 코받침 가운데, 정면 -y. 반환 (root, lens_mat)"""
    hs = 1.2 * S * scale
    frame = M("AIFrame", (172, 178, 190), 0.16, metal=1.0, coat=0.5)       # 굵은 은색 테 (흰 얼굴 위에서도 보이게 조금 어둡게)
    tiny = M("AIFrameDark", (36, 40, 48), 0.3, metal=0.8)
    lm = lens or lens_mat()
    mb = MS.MB()
    lw, lh = hs * 0.34, hs * 0.22
    t, d = 0.024, 0.022                       # 테 굵기·두께
    for sx in (-1, 1):
        cx = sx * hs * 0.21
        mb.box("f", (cx, 0, lh / 2 + t / 2), (lw + 2 * t, d, t))
        mb.box("f", (cx, 0, -lh / 2 - t / 2), (lw + 2 * t, d, t))
        mb.box("f", (cx - (lw / 2 + t / 2), 0, 0), (t, d, lh + 2 * t))
        mb.box("f", (cx + (lw / 2 + t / 2), 0, 0), (t, d, lh + 2 * t))
        ex = sx * (hs * 0.21 + lw / 2 + t)                 # 테 바깥 끝
        tx = sx * (hs * 0.5 + 0.012)                        # 머리 옆면 바로 바깥 (머리 폭 = hs)
        ty1 = hs * 0.6                                      # 귀 자리 (머리 가운데보다 조금 뒤)
        mb.box("f", ((ex + tx) / 2, 0.0, lh / 2), (abs(tx - ex) + 0.02, 0.02, 0.022))     # 경첩: 테 끝 -> 머리 옆면
        mb.box("f", (tx, ty1 / 2, lh / 2), (0.016, ty1, 0.018))                           # 안경 다리 (머리 옆면을 따라 귀까지)
        mb.box("f", (tx, ty1 + 0.015, lh / 2 - hs * 0.07), (0.016, 0.026, hs * 0.16), MS.rotx(R_(-25)))   # 귀걸이 (아래로 휨)
        mb.box("d", (tx + sx * 0.009, hs * 0.2, lh / 2), (0.004, hs * 0.18, 0.01))         # 옆면 AI 칩 (검정 띠)
    mb.box("f", (0, 0, lh * 0.22), (hs * 0.42 - lw + 0.02, d * 0.8, 0.02))     # 코 다리
    fr = mb.build(f"{name}_frame", {"f": frame, "d": tiny}, bevel=0.002)
    lb = MS.MB()
    for sx in (-1, 1):
        lb.box("l", (sx * hs * 0.21, 0.0, 0), (lw, 0.004, lh))
    lo = lb.build(f"{name}_lens", {"l": lm})
    root = bpy.data.objects.new(name, None)
    link(root)
    fr.parent = root
    lo.parent = root
    if cracked:
        crack(lo, hs)
    return root, lm


def crack(lens_ob, hs):
    """깨진 렌즈: 금이 간 선 (어두운 얇은 판들)"""
    cm = M("Crack", (240, 244, 255), 0.1, emit=(200, 230, 255), emit_str=2.0)
    mb = MS.MB()
    rnd = random.Random(3)
    for sx in (-1, 1):
        cx = sx * hs * 0.21
        for k in range(7):
            a = rnd.uniform(0, math.pi)
            ln = rnd.uniform(0.3, 0.55) * hs * 0.3
            mb.box("c", (cx + math.cos(a) * ln / 2 * 0.5, -0.004, math.sin(a) * ln / 2 * 0.3), (ln, 0.002, 0.0025), MS.roty(a))
    ob = mb.build(lens_ob.name + "_crack", {"c": cm})
    ob.parent = lens_ob
    return ob


def wear_glasses(ch, lens=None, cracked=False):
    """캐릭터 머리에 AI 안경 씌우기 (head 에 붙임). 반환 (root, lens_mat)"""
    hs = 1.2 * S
    root, lm = ai_glasses(f"{ch.name}_AIG", lens=lens, cracked=cracked)
    root.parent = ch.head
    root.location = (0, -hs * 0.53, hs * 0.5)
    return root, lm


# ------------------------------------------------------------------ 글자 소품
def answer_text(body, loc, size=0.12, name="Answer", rot=(R_(90), 0, 0), strength=6.0, rgb=(255, 196, 60)):
    m = emit_mat(f"AnsGold_{rgb}", rgb, strength)
    return text(body, size, m, name, loc, rot=rot, extrude=0.0)


def hud_text(body, loc, size=0.05, name="HUD", rot=(R_(90), 0, 0), rgb=(90, 190, 255), strength=5.0):
    m = emit_mat(f"HUD_{rgb}", rgb, strength)
    return text(body, size, m, name, loc, rot=rot, extrude=0.0)


def exam_paper(name, loc, rot_z=0.0, lines=8, score=None):
    """시험지 (책상 위 A4) + 줄 + 선택적 점수 글자"""
    paper = M("Paper", (246, 244, 236), 0.7)
    ink = M("Ink", (60, 64, 80), 0.6)
    mb = MS.MB()
    mb.box("p", (0, 0, 0.001), (0.21, 0.297, 0.002))
    for k in range(lines):
        mb.box("i", (0.01, 0.1 - k * 0.026, 0.0025), (0.16, 0.004, 0.0005))
    ob = mb.build(name, {"p": paper, "i": ink})
    ob.location, ob.rotation_euler = loc, (0, 0, rot_z)
    if score:
        red = M("RedPen", (220, 30, 40), 0.4)
        t = text(score, 0.06, red, name + "_score", (0.0, 0.118, 0.003), rot=(0, 0, 0), extrude=0.0)
        t.parent = ob
    return ob


def pencil(name="Pencil"):
    y = M("PencilYellow", (250, 200, 40), 0.45)
    w = M("PencilWood", (226, 190, 140), 0.7)
    k = M("PencilLead", (40, 40, 44), 0.4)
    p = M("PencilPink", (240, 140, 160), 0.8)
    mb = MS.MB()
    mb.cyl("y", (0, 0, 0.075), 0.0045, 0.15, 6)
    mb.cyl("w", (0, 0, -0.008), 0.0045, 0.016, 6, r2=0.0015)
    mb.cyl("k", (0, 0, -0.018), 0.0015, 0.005, 6, r2=0.0002)
    mb.cyl("p", (0, 0, 0.158), 0.0046, 0.016, 8)
    return mb.build(name, {"y": y, "w": w, "k": k, "p": p})


def photo_album(name="Album", open_=True):
    """펼친 사진 앨범: 사진 4장 (하루와 Jun). 사진 속 얼굴은 얼굴판 오브젝트로 따로 -> 지울 수 있음"""
    cover = M("AlbumCover", (120, 40, 44), 0.6)
    page = M("AlbumPage", (240, 236, 226), 0.8)
    mb = MS.MB()
    mb.box("c", (0, 0, 0.004), (0.62, 0.42, 0.008))
    mb.box("p", (-0.155, 0, 0.011), (0.29, 0.4, 0.006))
    mb.box("p", (0.155, 0, 0.011), (0.29, 0.4, 0.006))
    ob = mb.build(name, {"c": cover, "p": page})
    return ob


def photo(name, w=0.12, h=0.09, people=(("하루", -0.025), ("Jun", 0.025)), blank_jun=False):
    """작은 사진 한 장: 하늘색 배경 + 로블록스 몸 실루엣 두 개 (파란 정장 하루, 초록 후드 Jun). Jun 얼굴판 반환"""
    bg = M("PhotoBg", (150, 200, 240), 0.6)
    gr = M("PhotoGrass", (90, 170, 80), 0.7)
    frame = M("PhotoWhite", (250, 250, 248), 0.6)
    cols = {"하루": M("PhHaruSuit", (72, 126, 200), 0.5), "Jun": M("PhJunHood", (60, 160, 90), 0.5)}
    skin = M("PhSkin", (245, 240, 230), 0.5)
    face_m = M("PhFace", (30, 30, 34), 0.5)
    blank = M("PhBlank", (236, 236, 236), 0.9)
    mb = MS.MB()
    mb.box("fr", (0, 0, 0.0005), (w + 0.012, h + 0.012, 0.001))
    mb.box("bg", (0, 0.01, 0.0012), (w, h - 0.02, 0.0004))
    mb.box("gr", (0, -h / 2 + 0.012, 0.0012), (w, 0.024, 0.0004))
    faces = {}
    for who, dx in people:
        mb.box(who, (dx, -0.006, 0.0018), (0.022, 0.03, 0.0004))
        mb.box("sk", (dx, 0.02, 0.0018), (0.016, 0.016, 0.0004))
    ob = mb.build(name, {"fr": frame, "bg": bg, "gr": gr, "sk": skin, **cols})
    # 얼굴 (눈·입): Jun 쪽은 따로 (blank_jun 이면 지워진 흰 얼굴)
    for who, dx in people:
        fb = MS.MB()
        fb.box("e", (dx - 0.004, 0.022, 0.0023), (0.002, 0.003, 0.0003))
        fb.box("e", (dx + 0.004, 0.022, 0.0023), (0.002, 0.003, 0.0003))
        fb.box("e", (dx, 0.016, 0.0023), (0.006, 0.0012, 0.0003))
        fo = fb.build(f"{name}_face_{who}", {"e": face_m})
        fo.parent = ob
        faces[who] = fo
        if who == "Jun" and blank_jun:
            fo.hide_render = True
            bb = MS.MB()
            bb.box("b", (dx, 0.02, 0.0021), (0.017, 0.017, 0.0004))
            bo = bb.build(f"{name}_blank", {"b": blank})
            bo.parent = ob
    return ob, faces


# ------------------------------------------------------------------ 학교 복도
HALL = dict(x0=-14.0, x1=14.0, y0=-2.4, y1=2.4, h=3.4)


def hallway(mode="night", name="Hall"):
    """x 를 따라 긴 복도. 북쪽 벽(y=+2.4) 사물함·교실 문, 남쪽 벽(y=-2.4) 큰 창. 분실물 상자는 (2.0, 1.85)
    mode: night(비상등·창밖 달빛) / day(형광등·햇빛) / morning"""
    H = HALL
    x0, x1, y0, y1, h = H["x0"], H["x1"], H["y0"], H["y1"], H["h"]
    R = {}
    wall = M(f"{name}_wall", (226, 222, 210), 0.75)
    wall_lo = M(f"{name}_wainscot", (70, 110, 150), 0.55, coat=0.2)
    trim = M(f"{name}_trim", (40, 52, 70), 0.5)
    ceil = M(f"{name}_ceil", (236, 236, 232), 0.85)
    floor = tile_floor(f"{name}_floor", (196, 200, 206), (172, 178, 188), 0.5, 0.15)
    locker = M(f"{name}_locker", (52, 112, 176), 0.38, metal=0.55, coat=0.3)
    locker_d = M(f"{name}_lockerdark", (24, 40, 60), 0.5, metal=0.4)
    door = T(f"{name}_door", "dark_wooden_planks", 0.8, tint=(0.75, 0.6, 0.45))
    steel = M(f"{name}_steel", (200, 202, 206), 0.25, metal=1.0)
    lamp = emit_mat(f"{name}_lamp", (255, 248, 236), 12.0 if mode != "night" else 0.0)
    mb = MS.MB()
    L = x1 - x0
    mb.box("fl", ((x0 + x1) / 2, 0, -0.05), (L, y1 - y0, 0.1))
    mb.box("ce", ((x0 + x1) / 2, 0, h + 0.05), (L, y1 - y0, 0.1))
    # 남쪽 벽: 창 띠 (z 1.0~2.7), 창 사이 기둥 2.0m 간격
    wz0, wz1 = 1.0, 2.75
    mb.box("wl", ((x0 + x1) / 2, y0 - 0.06, wz0 / 2), (L, 0.12, wz0))
    mb.box("wl", ((x0 + x1) / 2, y0 - 0.06, (wz1 + h) / 2), (L, 0.12, h - wz1))
    mb.box("lo", ((x0 + x1) / 2, y0 + 0.005, 0.5), (L, 0.01, 1.0))
    xs = [x0 + k * 2.0 for k in range(int(L / 2.0) + 1)]
    for px in xs:
        mb.box("tr", (px, y0 - 0.06, (wz0 + wz1) / 2), (0.16, 0.16, wz1 - wz0))
    mb.box("tr", ((x0 + x1) / 2, y0 + 0.02, wz0), (L, 0.2, 0.05))
    # 북쪽 벽 + 아래 패널
    mb.box("wl", ((x0 + x1) / 2, y1 + 0.06, h / 2), (L, 0.12, h))
    mb.box("lo", ((x0 + x1) / 2, y1 - 0.005, 0.5), (L, 0.01, 1.0))
    mb.box("tr", ((x0 + x1) / 2, y1 - 0.01, 1.0), (L, 0.03, 0.04))
    # 끝벽
    for ex in (x0, x1):
        mb.box("wl", (ex, 0, h / 2), (0.12, y1 - y0, h))
    # 사물함 줄 (교실 문 자리는 비움)
    doors_x = [-9.0, 6.5]
    R["doors_x"] = doors_x
    lk_x = [x for x in [x0 + 0.6 + k * 0.42 for k in range(int((L - 1.2) / 0.42))] if all(abs(x - d) > 1.0 for d in doors_x)
            and not (0.9 < x < 3.3)]
    for lx in lk_x:
        mb.box("lk", (lx, y1 - 0.25, 0.95), (0.4, 0.44, 1.9))
        mb.box("ld", (lx, y1 - 0.475, 1.6), (0.28, 0.01, 0.03))
        mb.box("ld", (lx, y1 - 0.475, 1.52), (0.28, 0.01, 0.03))
        mb.box("st", (lx + 0.12, y1 - 0.48, 1.05), (0.025, 0.02, 0.1))
    # 교실 문 (나무 문 + 작은 창)
    for dx in doors_x:
        mb.box("dr", (dx, y1 - 0.03, 1.05), (1.0, 0.06, 2.1))
        mb.box("tr", (dx, y1 - 0.035, 2.14), (1.16, 0.07, 0.08))
        for e in (-1, 1):
            mb.box("tr", (dx + e * 0.54, y1 - 0.035, 1.07), (0.08, 0.07, 2.14))
        mb.box("st", (dx + 0.36, y1 - 0.08, 1.0), (0.12, 0.04, 0.03))
    # 천장 조명 줄
    for k in range(int(L / 3.0)):
        lx = x0 + 1.5 + k * 3.0
        mb.box("la", (lx, 0, h - 0.02), (1.3, 0.22, 0.03))
        mb.box("tr", (lx, 0, h - 0.005), (1.4, 0.3, 0.012))
    R["room"] = mb.build(name, {"fl": floor, "ce": ceil, "wl": wall, "lo": wall_lo, "tr": trim, "lk": locker, "ld": locker_d,
                                "dr": door, "st": steel, "la": lamp}, bevel=0.004)
    # 창 유리 + 창밖 (밤: 남색 달빛 판 / 낮: HDRI 가 보임)
    gb = MS.MB()
    gb.box("g", ((x0 + x1) / 2, y0 - 0.06, (wz0 + wz1) / 2), (L, 0.012, wz1 - wz0))
    gb.build(f"{name}_glass", {"g": glass_mat("HallGlass", (0.92, 0.95, 1.0))})
    # 교실 표지 (문 위)
    sign_m = M(f"{name}_signplate", (250, 250, 246), 0.5)
    sign_t = M(f"{name}_signtxt", (30, 50, 80), 0.5)
    for dx, lbl in zip(doors_x, ("CLASS 2-B", "CLASS 2-A")):
        sb = MS.MB()
        sb.box("p", (dx, y1 - 0.1, 2.5), (0.86, 0.04, 0.24))
        sb.build(f"{name}_sign_{lbl}", {"p": sign_m})
        text(lbl, 0.12, sign_t, f"{name}_signT_{lbl}", (dx, y1 - 0.125, 2.47), rot=(R_(90), 0, R_(180)))
    # 분실물 상자: 나무 상자 + 벽 표지판 "LOST & FOUND"
    R["box"] = lost_and_found((2.1, y1 - 0.42, 0.0), name=f"{name}_LF")
    # 비상구 등 (초록)
    ex_m = emit_mat("ExitGreen", (40, 230, 110), 8.0)
    eb = MS.MB()
    eb.box("e", (x1 - 0.08, 0.0, 2.85), (0.04, 0.6, 0.22))
    eb.build(f"{name}_exit", {"e": ex_m})
    text("EXIT", 0.13, emit_mat("ExitWhite", (240, 255, 245), 6.0), f"{name}_exitT", (x1 - 0.11, 0.0, 2.81), rot=(R_(90), 0, R_(90)), extrude=0.0)
    # 게시판 (포스터) — 사물함 위
    board(f"{name}_board", (-4.0, y1 - 0.02, 2.3))
    R["lights"] = []
    if mode == "night":
        bpy.data.materials[f"{name}_lamp"].node_tree.nodes["Principled BSDF"].inputs["Emission Strength"].default_value = 0.0
    return R


def board(name, c, w=2.4, h=0.9):
    cork = M("Cork", (170, 120, 70), 0.9)
    fr = M("CorkFrame", (60, 44, 30), 0.6)
    mb = MS.MB()
    mb.box("f", c, (w + 0.08, 0.03, h + 0.08))
    mb.box("c", (c[0], c[1] - 0.02, c[2]), (w, 0.012, h))
    rnd = random.Random(7)
    cols = [(240, 90, 80), (250, 210, 80), (110, 180, 240), (130, 210, 140), (250, 250, 245)]
    mats = {"f": fr, "c": cork}
    for k in range(9):
        cn = f"p{k % len(cols)}"
        mats[cn] = M(f"Poster{k % len(cols)}", cols[k % len(cols)], 0.7)
        pw, ph = rnd.uniform(0.22, 0.38), rnd.uniform(0.2, 0.32)
        mb.box(cn, (c[0] - w / 2 + 0.25 + k * (w - 0.5) / 8, c[1] - 0.03, c[2] + rnd.uniform(-0.22, 0.22)), (pw, 0.004, ph),
               MS.roty(rnd.uniform(-0.12, 0.12)))
    return mb.build(name, mats)


def lost_and_found(loc, name="LF"):
    """분실물 상자: 열린 나무 상자(0.9×0.55×0.55) + 안에 잡동사니 + 벽에 'LOST & FOUND' 판. 반환 dict(top=상자 윗면 가운데)"""
    x, y, z = loc
    wood = T("LFWood", "old_planks_02", 1.0, tint=(0.85, 0.7, 0.5))
    mb = MS.MB()
    bw, bd, bh = 0.9, 0.55, 0.55
    mb.box("w", (x, y, z + 0.02), (bw, bd, 0.04))
    for e in (-1, 1):
        mb.box("w", (x + e * (bw / 2 - 0.02), y, z + bh / 2), (0.04, bd, bh))
        mb.box("w", (x, y + e * (bd / 2 - 0.02), z + bh / 2), (bw, 0.04, bh))
    box = mb.build(name, {"w": wood}, bevel=0.006)
    # 잡동사니: 모자·목도리·물병·공
    jb = MS.MB()
    jm = {"a": M("JunkRed", (200, 50, 50), 0.7), "b": M("JunkYellow", (240, 200, 60), 0.6), "c": M("JunkGreen", (70, 150, 90), 0.8),
          "d": M("JunkBottle", (90, 170, 230), 0.15, coat=0.6)}
    jb.box("a", (x - 0.22, y - 0.05, z + 0.45), (0.3, 0.32, 0.1), MS.rotz(0.4))
    jb.box("c", (x + 0.15, y + 0.08, z + 0.44), (0.42, 0.14, 0.08), MS.rotz(-0.3))
    jb.cyl("d", (x + 0.3, y - 0.12, z + 0.5), 0.04, 0.22, 12, axis="x")
    jb.cyl("b", (x - 0.02, y + 0.12, z + 0.5), 0.07, 0.1, 14)
    jb.build(name + "_junk", jm, bevel=0.01)
    # 벽 표지판 (상자 위 1.25m, 글자 전부 보이게 판보다 작게)
    plate = M("LFPlate", (250, 238, 200), 0.6)
    ink = M("LFInk", (150, 40, 30), 0.5)
    sb = MS.MB()
    sb.box("p", (x, y + bd / 2 + 0.12 - 0.01, z + 1.45), (0.95, 0.03, 0.3))
    sb.build(name + "_sign", {"p": plate}, bevel=0.006)
    text("LOST & FOUND", 0.115, ink, name + "_signT", (x, y + bd / 2 + 0.12 - 0.03, z + 1.41), rot=(R_(90), 0, 0))
    return dict(top=Vector((x, y, z + bh)), ob=box, sign=Vector((x, y + bd / 2 + 0.1, z + 1.45)))


# ------------------------------------------------------------------ 미래형 시험 교실
CLASS = dict(x0=-6.0, x1=6.0, y0=-5.5, y1=7.5, h=3.6)
DESK_Z = 0.78          # 책상 윗면
SEAT_Z = 0.5           # 의자 앉는 면
ROWS_Y = [-1.6, 0.6, 2.8, 5.0]
COLS_X = [-3.9, -1.3, 1.3, 3.9]
HARU_DESK = (1.3, 2.8)
JUN_DESK = (-1.3, 2.8)
THEO_DESK = (3.9, 6.6)


def desk(mb, x, y, empty=False):
    """유리 상판 책상 (하얀 다리) + 의자 (남쪽 = 칠판 쪽을 봄: 학생은 -y 를 봄, 의자는 책상 +y 쪽)"""
    mb.box("wf", (x, y, DESK_Z - 0.025), (1.2, 0.62, 0.03))            # 흰 테두리
    mb.box("gl", (x, y, DESK_Z), (1.14, 0.56, 0.02))                   # 유리 상판
    mb.box("hl", (x, y - 0.27, DESK_Z + 0.011), (1.1, 0.012, 0.002))   # 앞쪽 파란 빛줄
    for ex in (-1, 1):
        mb.box("wf", (x + ex * 0.55, y, (DESK_Z - 0.04) / 2), (0.05, 0.55, DESK_Z - 0.04))
    # 의자
    cy = y + 0.62
    mb.box("ch", (x, cy, SEAT_Z - 0.03), (0.46, 0.44, 0.06))
    mb.box("ch", (x, cy + 0.22, SEAT_Z + 0.33), (0.46, 0.05, 0.56), MS.rotx(R_(-6)))
    mb.cyl("st", (x, cy, (SEAT_Z - 0.06) / 2), 0.03, SEAT_Z - 0.06, 10)
    mb.cyl("st", (x, cy, 0.015), 0.24, 0.03, 18)


def classroom(name="Cls", time="day"):
    C = CLASS
    x0, x1, y0, y1, h = C["x0"], C["x1"], C["y0"], C["y1"], C["h"]
    R = {}
    wall = M(f"{name}_wall", (232, 236, 240), 0.6)
    accent = M(f"{name}_accent", (40, 70, 110), 0.45, coat=0.3)
    floor = T(f"{name}_floor", "brown_planks_05", 1.6, tint=(0.95, 0.85, 0.75))
    ceil = M(f"{name}_ceil", (240, 242, 244), 0.85)
    trim = M(f"{name}_trim", (210, 214, 220), 0.3, metal=0.6)
    lamp = emit_mat(f"{name}_lamp", (255, 250, 240), 10.0)
    wf = M("DeskWhite", (244, 246, 248), 0.3, coat=0.4)
    gl = glass_mat("DeskGlass", (0.88, 0.94, 0.98), 0.04)
    hl = emit_mat("DeskLine", (80, 180, 255), 6.0)
    ch = M("ChairBlue", (52, 96, 160), 0.45, coat=0.2)
    st = M("ChairSteel", (196, 200, 206), 0.22, metal=1.0)
    mb = MS.MB()
    W_, L_ = x1 - x0, y1 - y0
    mb.box("fl", ((x0 + x1) / 2, (y0 + y1) / 2, -0.05), (W_, L_, 0.1))
    mb.box("ce", ((x0 + x1) / 2, (y0 + y1) / 2, h + 0.05), (W_, L_, 0.1))
    mb.box("wl", ((x0 + x1) / 2, y0 - 0.06, h / 2), (W_, 0.12, h))       # 앞벽 (칠판)
    mb.box("wl", ((x0 + x1) / 2, y1 + 0.06, h / 2), (W_, 0.12, h))       # 뒷벽
    mb.box("wl", (x0 - 0.06, (y0 + y1) / 2, h / 2), (0.12, L_, h))       # 서벽 (복도 쪽)
    # 동벽: 큰 창 (z 0.9~3.2), 기둥 2.2m
    wz0, wz1 = 0.9, 3.2
    mb.box("wl", (x1 + 0.06, (y0 + y1) / 2, wz0 / 2), (0.12, L_, wz0))
    mb.box("wl", (x1 + 0.06, (y0 + y1) / 2, (wz1 + h) / 2), (0.12, L_, h - wz1))
    for k in range(int(L_ / 2.2) + 1):
        mb.box("tr", (x1 + 0.06, y0 + k * 2.2, (wz0 + wz1) / 2), (0.14, 0.12, wz1 - wz0))
    mb.box("tr", (x1 - 0.06, (y0 + y1) / 2, wz0), (0.2, L_, 0.04))
    # 아래 띠
    for (cx, cy, sx, sy) in (((x0 + x1) / 2, y1 - 0.005, W_, 0.01), (x0 + 0.005, (y0 + y1) / 2, 0.01, L_)):
        mb.box("ac", (cx, cy, 0.45), (sx, sy, 0.9))
    # 천장 조명 (긴 띠 3줄)
    for lx in (-3.0, 0.0, 3.0):
        mb.box("la", (lx, (y0 + y1) / 2, h - 0.02), (0.18, L_ - 2.0, 0.03))
    # 책상들
    for yy in ROWS_Y:
        for xx in COLS_X:
            desk(mb, xx, yy)
    desk(mb, *THEO_DESK)
    R["room"] = mb.build(name, {"fl": floor, "ce": ceil, "wl": wall, "ac": accent, "tr": trim, "la": lamp,
                                "wf": wf, "gl": gl, "hl": hl, "ch": ch, "st": st}, bevel=0.004)
    gb = MS.MB()
    gb.box("g", (x1 + 0.06, (y0 + y1) / 2, (wz0 + wz1) / 2), (0.012, L_, wz1 - wz0))
    gb.build(f"{name}_winglass", {"g": glass_mat("ClsGlass", (0.94, 0.97, 1.0))})
    # 홀로그램 칠판 (앞벽): 어두운 유리판 + 하늘색 빛 글자
    hb = MS.MB()
    hb.box("b", (0, y0 + 0.04, 1.85), (6.4, 0.03, 1.7))
    hb.box("f", (0, y0 + 0.02, 1.85), (6.6, 0.02, 1.9))
    hb.build(f"{name}_board", {"b": M("HoloBoard", (14, 22, 36), 0.08, coat=1.0), "f": trim})
    bt = emit_mat("HoloText", (110, 210, 255), 5.0)
    text("FINAL EXAM", 0.36, bt, f"{name}_boardT1", (0, y0 + 0.07, 2.25), rot=(R_(90), 0, R_(180)), extrude=0.0)
    text("MATH  ·  40 QUESTIONS  ·  60 MIN", 0.14, bt, f"{name}_boardT2", (0, y0 + 0.07, 1.8), rot=(R_(90), 0, R_(180)), extrude=0.0)
    R["clock"] = wall_clock_digital(f"{name}_clock", (-4.6, y0 + 0.08, 2.9))
    # 선생님 교탁 (유리)
    tb = MS.MB()
    tb.box("w", (2.6, y0 + 1.3, 0.5), (1.6, 0.6, 1.0))
    tb.box("g", (2.6, y0 + 1.3, 1.01), (1.7, 0.7, 0.02))
    tb.build(f"{name}_teacherdesk", {"w": wf, "g": gl}, bevel=0.01)
    # 뒷벽 사물함 + 화분
    lb = MS.MB()
    for k in range(10):
        lb.box("l", (-4.8 + k * 0.62, y1 - 0.25, 0.55), (0.58, 0.42, 1.1))
        lb.box("d", (-4.8 + k * 0.62, y1 - 0.465, 0.85), (0.2, 0.01, 0.03))
    lb.build(f"{name}_backlockers", {"l": M("ClsLocker", (220, 226, 234), 0.4, coat=0.3), "d": accent})
    # 빈 책상 THEO: 책상 위 먼지(살짝 회색) + 상판 안쪽에 새긴 이름 (칼로 긁은 글자)
    carve = M("Carve", (90, 70, 50), 0.9)
    tx, ty = THEO_DESK
    R["theo_carve"] = text("THEO", 0.11, carve, "TheoCarve", (tx + 0.05, ty - 0.15, DESK_Z + 0.0115), rot=(0, 0, R_(-90)), extrude=0.0)
    R["desks"] = [(x, y) for y in ROWS_Y for x in COLS_X]
    return R


def wall_clock_digital(name, loc):
    m = M("ClockBody", (20, 24, 30), 0.3, coat=0.6)
    mb = MS.MB()
    mb.box("b", loc, (0.7, 0.05, 0.28))
    ob = mb.build(name, {"b": m}, bevel=0.01)
    t = text("09:00", 0.16, emit_mat("ClockRed", (255, 80, 70), 6.0), name + "_t", (loc[0], loc[1] + 0.03, loc[2] - 0.055), rot=(R_(90), 0, R_(180)), extrude=0.0)
    return t


# ------------------------------------------------------------------ 하루네 부엌 (밤)
KIT = dict(x0=-4.5, x1=4.5, y0=-4.0, y1=4.5, h=3.0)


def kitchen(name="Kit"):
    K = KIT
    x0, x1, y0, y1, h = K["x0"], K["x1"], K["y0"], K["y1"], K["h"]
    R = {}
    wall = W.stripe_wallpaper(f"{name}_wall", (236, 222, 196), (226, 210, 182), 0.14)
    floor = T(f"{name}_floor", "dark_wooden_planks", 1.4, tint=(1.0, 0.85, 0.7))
    ceil = M(f"{name}_ceil", (240, 236, 228), 0.85)
    trim = M(f"{name}_trim", (250, 248, 240), 0.4)
    cab = M(f"{name}_cab", (90, 140, 120), 0.45, coat=0.3)
    top = M(f"{name}_top", (230, 226, 218), 0.25, coat=0.5)
    wood = T(f"{name}_table", "medieval_wood", 1.0, tint=(0.95, 0.75, 0.55))
    mb = MS.MB()
    W_, L_ = x1 - x0, y1 - y0
    mb.box("fl", ((x0 + x1) / 2, (y0 + y1) / 2, -0.05), (W_, L_, 0.1))
    mb.box("ce", ((x0 + x1) / 2, (y0 + y1) / 2, h + 0.05), (W_, L_, 0.1))
    # 북벽: 창 (x -1.2~1.2, z 1.1~2.4)
    wx0, wx1, wz0, wz1 = -1.4, 1.4, 1.15, 2.45
    mb.box("wl", ((x0 + wx0) / 2, y1 + 0.06, h / 2), (wx0 - x0, 0.12, h))
    mb.box("wl", ((wx1 + x1) / 2, y1 + 0.06, h / 2), (x1 - wx1, 0.12, h))
    mb.box("wl", (0, y1 + 0.06, wz0 / 2), (wx1 - wx0, 0.12, wz0))
    mb.box("wl", (0, y1 + 0.06, (wz1 + h) / 2), (wx1 - wx0, 0.12, h - wz1))
    for c, s in (((0, y1, wz0), (wx1 - wx0 + 0.12, 0.16, 0.06)), ((0, y1, wz1), (wx1 - wx0 + 0.12, 0.16, 0.06)),
                 ((wx0, y1, (wz0 + wz1) / 2), (0.06, 0.16, wz1 - wz0)), ((wx1, y1, (wz0 + wz1) / 2), (0.06, 0.16, wz1 - wz0)),
                 ((0, y1, (wz0 + wz1) / 2), (0.04, 0.12, wz1 - wz0))):
        mb.box("tr", c, s)
    mb.box("wl", ((x0 + x1) / 2, y0 - 0.06, h / 2), (W_, 0.12, h))
    mb.box("wl", (x0 - 0.06, (y0 + y1) / 2, h / 2), (0.12, L_, h))
    # 동벽: 문 (y -1.5~-0.5)
    dy0, dy1 = -2.6, -1.5
    mb.box("wl", (x1 + 0.06, (y0 + dy0) / 2, h / 2), (0.12, dy0 - y0, h))
    mb.box("wl", (x1 + 0.06, (dy1 + y1) / 2, h / 2), (0.12, y1 - dy1, h))
    mb.box("wl", (x1 + 0.06, (dy0 + dy1) / 2, (2.15 + h) / 2), (0.12, dy1 - dy0, h - 2.15))
    # 걸레받이
    for c, s in ((((x0 + x1) / 2, y1 - 0.01, 0.06), (W_, 0.03, 0.12)), (((x0 + x1) / 2, y0 + 0.01, 0.06), (W_, 0.03, 0.12)),
                 ((x0 + 0.01, (y0 + y1) / 2, 0.06), (0.03, L_, 0.12))):
        mb.box("tr", c, s)
    # 서벽 부엌 조리대 + 위 찬장
    mb.box("cb", (x0 + 0.33, 0.6, 0.45), (0.62, 5.0, 0.9))
    mb.box("tp", (x0 + 0.33, 0.6, 0.92), (0.66, 5.04, 0.04))
    mb.box("cb", (x0 + 0.2, 0.6, 2.1), (0.36, 5.0, 0.8))
    for k in range(8):
        mb.box("tr", (x0 + 0.65, -1.6 + k * 0.62, 0.62), (0.01, 0.1, 0.02))
    # 식탁 (가운데)
    mb.box("wd", (0, 0.6, 0.74), (1.8, 1.0, 0.05))
    for ex in (-1, 1):
        for ey in (-1, 1):
            mb.box("wd", (ex * 0.8, 0.6 + ey * 0.4, 0.36), (0.06, 0.06, 0.72))
    # 의자 4
    for (cx, cy, rz) in ((-0.45, -0.15, 0), (0.45, -0.15, 0), (-0.45, 1.35, 180), (0.45, 1.35, 180)):
        sgn = 1 if rz == 0 else -1
        mb.box("wd", (cx, cy, 0.45), (0.42, 0.42, 0.04))
        mb.box("wd", (cx, cy - sgn * 0.19, 0.82), (0.42, 0.04, 0.7))
        for ex in (-1, 1):
            for ey in (-1, 1):
                mb.box("wd", (cx + ex * 0.18, cy + ey * 0.18, 0.22), (0.04, 0.04, 0.44))
    R["room"] = mb.build(name, {"fl": floor, "ce": ceil, "wl": wall, "tr": trim, "cb": cab, "tp": top, "wd": wood}, bevel=0.005)
    gb = MS.MB()
    gb.box("g", (0, y1 + 0.06, (wz0 + wz1) / 2), (wx1 - wx0, 0.01, wz1 - wz0))
    gb.build(f"{name}_glass", {"g": glass_mat("KitGlass")})
    # 창밖 밤 (남색 판 + 이웃집 창 불빛)
    nb = MS.MB()
    nb.box("n", (0, y1 + 3.0, 1.8), (12, 0.05, 6))
    for k in range(7):
        nb.box("w", (-4.5 + k * 1.5, y1 + 2.95, 1.2 + (k % 3) * 0.7), (0.5, 0.02, 0.4))
    nb.build(f"{name}_night", {"n": M("NightSky", (18, 26, 50), 1.0, emit=(22, 34, 70), emit_str=0.6),
                               "w": emit_mat("NeighborWin", (255, 200, 120), 3.0)})
    # 펜던트 등 (식탁 위)
    shade = M("Shade", (240, 200, 120), 0.5, emit=(255, 210, 140), emit_str=2.0)
    pb = MS.MB()
    pb.cyl("s", (0, 0.6, 1.9), 0.28, 0.22, 24, r2=0.08)
    pb.cyl("c", (0, 0.6, (2.0 + h) / 2 + 0.1), 0.006, h - 2.0, 6)
    pb.build(f"{name}_pendant", {"s": shade, "c": M("Cord", (30, 30, 30), 0.5)})
    # 식탁 위: 접시·밥·국
    db = MS.MB()
    for (px, py) in ((-0.45, 0.25), (0.45, 0.95), (0.45, 0.25)):
        db.cyl("p", (px, py, 0.775), 0.13, 0.015, 24)
        db.cyl("r", (px - 0.05, py, 0.80), 0.05, 0.04, 16)
    db.cyl("s", (0, 0.6, 0.82), 0.16, 0.1, 24, r2=0.13)
    db.build(f"{name}_dishes", {"p": M("Plate", (250, 250, 248), 0.25, coat=0.6), "r": M("Rice", (248, 246, 240), 0.8),
                                 "s": M("SoupPot", (190, 60, 40), 0.35, coat=0.5)})
    R["door"] = Vector((x1, (dy0 + dy1) / 2, 0))
    R["haru_seat"] = Vector((-0.45, -0.15, 0.47))
    R["table"] = Vector((0, 0.6, 0.77))
    return R


# ------------------------------------------------------------------ 하루 방 (아침)
BED = dict(x0=-4.0, x1=4.0, y0=-4.0, y1=4.0, h=3.0)


def bedroom(name="Bed"):
    B = BED
    x0, x1, y0, y1, h = B["x0"], B["x1"], B["y0"], B["y1"], B["h"]
    R = {}
    wall = M(f"{name}_wall", (200, 222, 236), 0.8)
    floor = W.T(f"{name}_floor", "brown_planks_05", 1.4, tint=(1.0, 0.9, 0.78))
    ceil = M(f"{name}_ceil", (244, 244, 240), 0.85)
    trim = M(f"{name}_trim", (252, 252, 248), 0.4)
    wood = T(f"{name}_desk", "medieval_wood", 1.0, tint=(1.0, 0.85, 0.65))
    blanket = M(f"{name}_blanket", (250, 190, 70), 0.85)
    sheet = M(f"{name}_sheet", (246, 246, 244), 0.9)
    mb = MS.MB()
    W_, L_ = x1 - x0, y1 - y0
    mb.box("fl", (0, 0, -0.05), (W_, L_, 0.1))
    mb.box("ce", (0, 0, h + 0.05), (W_, L_, 0.1))
    # 동벽 창 (y -1~1.4, z 1.0~2.4) — 아침 햇빛
    wy0, wy1, wz0, wz1 = -1.0, 1.4, 1.0, 2.45
    mb.box("wl", (x1 + 0.06, (y0 + wy0) / 2, h / 2), (0.12, wy0 - y0, h))
    mb.box("wl", (x1 + 0.06, (wy1 + y1) / 2, h / 2), (0.12, y1 - wy1, h))
    mb.box("wl", (x1 + 0.06, (wy0 + wy1) / 2, wz0 / 2), (0.12, wy1 - wy0, wz0))
    mb.box("wl", (x1 + 0.06, (wy0 + wy1) / 2, (wz1 + h) / 2), (0.12, wy1 - wy0, h - wz1))
    for c, s in (((x1, (wy0 + wy1) / 2, wz0), (0.16, wy1 - wy0 + 0.12, 0.06)), ((x1, (wy0 + wy1) / 2, wz1), (0.16, wy1 - wy0 + 0.12, 0.06)),
                 ((x1, wy0, (wz0 + wz1) / 2), (0.16, 0.06, wz1 - wz0)), ((x1, wy1, (wz0 + wz1) / 2), (0.16, 0.06, wz1 - wz0)),
                 ((x1, (wy0 + wy1) / 2, (wz0 + wz1) / 2), (0.12, 0.04, wz1 - wz0))):
        mb.box("tr", c, s)
    mb.box("wl", (0, y1 + 0.06, h / 2), (W_, 0.12, h))
    mb.box("wl", (0, y0 - 0.06, h / 2), (W_, 0.12, h))
    mb.box("wl", (x0 - 0.06, 0, h / 2), (0.12, L_, h))
    for c, s in (((0, y1 - 0.01, 0.06), (W_, 0.03, 0.12)), ((0, y0 + 0.01, 0.06), (W_, 0.03, 0.12)), ((x0 + 0.01, 0, 0.06), (0.03, L_, 0.12))):
        mb.box("tr", c, s)
    # 침대 (서벽 쪽, 길이 y)
    mb.box("wd", (x0 + 0.55, 2.2, 0.22), (1.0, 2.0, 0.44))
    mb.box("sh", (x0 + 0.55, 2.2, 0.5), (0.96, 1.96, 0.14))
    mb.box("bl", (x0 + 0.58, 1.95, 0.6), (1.0, 1.45, 0.08))
    mb.box("sh", (x0 + 0.55, 3.0, 0.64), (0.6, 0.35, 0.12))
    mb.box("wd", (x0 + 0.55, y1 - 0.1, 0.55), (1.0, 0.08, 1.1))
    # 책상 (북벽 동쪽) + 의자
    dx, dy = 1.6, y1 - 0.4
    mb.box("wd", (dx, dy, 0.74), (1.4, 0.7, 0.05))
    for ex in (-1, 1):
        mb.box("wd", (dx + ex * 0.65, dy, 0.36), (0.06, 0.66, 0.72))
    mb.box("wd", (dx, dy - 1.0, 0.45), (0.44, 0.44, 0.05))
    mb.box("wd", (dx, dy - 0.8, 0.8), (0.44, 0.05, 0.65))
    for ex in (-1, 1):
        for ey in (-1, 1):
            mb.box("wd", (dx + ex * 0.19, dy - 1.0 + ey * 0.19, 0.22), (0.04, 0.04, 0.44))
    # 책장 (남벽)
    mb.box("wd", (-1.8, y0 + 0.2, 1.0), (1.6, 0.36, 2.0))
    R["room"] = mb.build(name, {"fl": floor, "ce": ceil, "wl": wall, "tr": trim, "wd": wood, "bl": blanket, "sh": sheet}, bevel=0.005)
    bb = MS.MB()
    rnd = random.Random(2)
    bc = [M(f"Book{k}", c, 0.7) for k, c in enumerate([(200, 60, 50), (60, 110, 190), (240, 200, 70), (80, 160, 100), (150, 90, 170)])]
    mats = {}
    for sh in range(4):
        z = 0.12 + sh * 0.48
        bb.box("wd", (-1.8, y0 + 0.22, z - 0.04), (1.56, 0.34, 0.02))
        xx = -2.55
        while xx < -1.1:
            w = rnd.uniform(0.04, 0.08)
            hh = rnd.uniform(0.26, 0.38)
            k = rnd.randrange(5)
            mats[f"b{k}"] = bc[k]
            bb.box(f"b{k}", (xx + w / 2, y0 + 0.24, z + hh / 2 - 0.03), (w, 0.24, hh))
            xx += w + 0.005
    mats["wd"] = wood
    bb.build(f"{name}_books", mats)
    gb = MS.MB()
    gb.box("g", (x1 + 0.06, (wy0 + wy1) / 2, (wz0 + wz1) / 2), (0.01, wy1 - wy0, wz1 - wz0))
    gb.build(f"{name}_glass", {"g": glass_mat("BedGlass")})
    R["desk_top"] = Vector((dx, dy, 0.765))
    R["chair"] = Vector((dx, dy - 1.0, 0.475))
    return R


# ------------------------------------------------------------------ 학교 정원 (아침)
def garden(name="Gdn"):
    R = {}
    grass = T(f"{name}_grass", "leafy_grass", 6.0, tint=(0.9, 1.0, 0.85))
    soil = T(f"{name}_soil", "brown_mud_rocks_01", 2.0)
    path = T(f"{name}_path", "concrete_pavers", 3.0)
    brick = T(f"{name}_brick", "red_brick_03", 2.0)
    mb = MS.MB()
    mb.box("g", (0, 0, -0.05), (60, 60, 0.1))
    mb.box("s", (0.0, 1.0, 0.005), (3.2, 2.2, 0.02))           # 화단 흙
    mb.box("p", (-4.0, 0.0, 0.006), (1.6, 30, 0.02))           # 길
    # 학교 건물 (뒤, 붉은 벽돌 + 창 줄)
    mb.box("b", (0, 14.0, 6.0), (40, 6, 12))
    R["ground"] = mb.build(name, {"g": grass, "s": soil, "p": path, "b": brick})
    wb = MS.MB()
    for fl in range(3):
        for k in range(14):
            wb.box("w", (-18 + k * 2.8, 10.95, 1.8 + fl * 3.4), (1.6, 0.05, 1.8))
    wb.build(f"{name}_windows", {"w": glass_mat("SchoolWin", (0.6, 0.7, 0.8), 0.05)})
    # 화단 테두리 벽돌
    eb = MS.MB()
    for (c, s) in (((0, -0.15, 0.1), (3.4, 0.16, 0.2)), ((0, 2.15, 0.1), (3.4, 0.16, 0.2)), ((-1.68, 1.0, 0.1), (0.16, 2.46, 0.2)),
                   ((1.68, 1.0, 0.1), (0.16, 2.46, 0.2))):
        eb.box("e", c, s)
    eb.build(f"{name}_edge", {"e": brick}, bevel=0.01)
    # 나무·덤불 (CC0)
    for (aid, loc, sc_, rz) in (("shrub_01", (2.6, 2.4, 0), 1.2, 0.3), ("shrub_02", (-2.4, 3.0, 0), 1.0, 1.2), ("shrub_04", (3.5, -1.0, 0), 1.1, 2.0),
                                ("island_tree_01", (6.5, 6.0, 0), 1.0, 0.4), ("island_tree_01", (-8.0, 7.0, 0), 0.9, 2.2),
                                ("fern_02", (1.2, 2.6, 0), 1.0, 0.0), ("painted_wooden_bench", (-6.0, -1.0, 0), 1.0, R_(90))):
        try:
            gltf(aid, loc, rz, sc_)
        except Exception as e:
            print("asset fail", aid, e)
    # 꽃 (화단 위 작은 꽃들)
    fb = MS.MB()
    rnd = random.Random(5)
    fm = {"r": M("FlowerR", (240, 80, 90), 0.6), "y": M("FlowerY", (250, 210, 60), 0.6), "w": M("FlowerW", (250, 250, 250), 0.6),
          "st": M("Stem", (60, 130, 50), 0.7)}
    for k in range(40):
        x, y = rnd.uniform(-1.4, 1.4), rnd.uniform(0.0, 2.0)
        if abs(x) < 0.5 and abs(y - 1.0) < 0.4:
            continue
        hh = rnd.uniform(0.15, 0.3)
        fb.cyl("st", (x, y, hh / 2), 0.006, hh, 5)
        fb.box(rnd.choice("ryw"), (x, y, hh + 0.02), (0.06, 0.06, 0.025))
    fb.build(f"{name}_flowers", fm)
    R["hole"] = Vector((0.0, 1.0, 0.02))
    return R


def dirt_mound(name, loc, r=0.35, hgt=0.12):
    soil = T("MoundSoil", "brown_mud_rocks_01", 2.0)
    mb = MS.MB()
    mb.cyl("s", (loc[0], loc[1], loc[2] + hgt / 2), r, hgt, 20, r2=r * 0.45)
    return mb.build(name, {"s": soil}, bevel=0.02)


def shovel(name="Shovel"):
    wood = M("ShovelWood", (170, 120, 70), 0.6)
    steel = M("ShovelSteel", (150, 154, 160), 0.3, metal=1.0)
    mb = MS.MB()
    mb.cyl("w", (0, 0, 0.45), 0.012, 0.7, 8)
    mb.box("s", (0, 0, 0.03), (0.12, 0.01, 0.16))
    return mb.build(name, {"w": wood, "s": steel})


# ------------------------------------------------------------------ 등장인물 옷 (하루는 roblox_char 고정 그대로)
W.RC.OUTFITS.update({
    "준": dict(skin=(236, 200, 166), suit=(60, 160, 96), trim=(40, 118, 66), tie=None, shirt=(246, 246, 240),
              shorts=(52, 60, 80), shoes=(240, 240, 240), style="하루", hair=None),
    "테오": dict(skin=(232, 232, 236), suit=(130, 136, 148), trim=(96, 102, 114), tie=(70, 74, 84), shirt=(236, 236, 240),
               shorts=(110, 116, 128), shoes=(60, 62, 70), style="하루", hair=None),
    "엄마하루": dict(skin=(244, 222, 200), suit=(236, 150, 160), trim=(200, 110, 124), tie=None, shirt=(252, 246, 240),
                 shorts=(120, 90, 110), shoes=(240, 236, 230), style="하루", hair=None),
    "선생님": dict(skin=(226, 196, 170), suit=(46, 84, 70), trim=(30, 58, 48), tie=None, shirt=(246, 244, 236),
                shorts=(46, 52, 60), shoes=(30, 30, 34), style="하루", hair=None),
    "학생A": dict(skin=(240, 212, 186), suit=(40, 52, 90), trim=(26, 34, 62), tie=(170, 30, 40), shirt=(248, 248, 248),
                shorts=(60, 64, 76), shoes=(30, 30, 34), style="하루", hair=None),
    "학생B": dict(skin=(214, 170, 132), suit=(40, 52, 90), trim=(26, 34, 62), tie=(170, 30, 40), shirt=(248, 248, 248),
                shorts=(60, 64, 76), shoes=(30, 30, 34), style="하루", hair=None),
    "학생C": dict(skin=(250, 226, 204), suit=(40, 52, 90), trim=(26, 34, 62), tie=(170, 30, 40), shirt=(248, 248, 248),
                shorts=(60, 64, 76), shoes=(30, 30, 34), style="하루", hair=None),
    "학생D": dict(skin=(180, 130, 96), suit=(40, 52, 90), trim=(26, 34, 62), tie=(170, 30, 40), shirt=(248, 248, 248),
                shorts=(60, 64, 76), shoes=(30, 30, 34), style="하루", hair=None),
})
HAIR = {"준": ("short", (92, 60, 34)), "테오": ("short", (30, 28, 32)), "엄마하루": ("long", (70, 44, 30)), "선생님": ("long", (40, 30, 26)),
        "학생A": ("short", (30, 24, 20)), "학생B": ("long", (40, 28, 20)), "학생C": ("short", (150, 100, 50)), "학생D": ("long", (24, 20, 20))}


def dress(ch, outfit):
    """옷에 맞는 머리 (하루는 대머리 고정)"""
    if outfit not in HAIR:
        return
    kind, rgb = HAIR[outfit]
    if kind == "short":
        W.short_hair(ch, rgb)
    else:
        W.hair_long(ch, rgb, length=0.55, name=f"Hair_{outfit}")
    if outfit == "선생님":
        W.glasses(ch)
