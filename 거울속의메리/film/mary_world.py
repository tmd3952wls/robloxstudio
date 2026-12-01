"""거울 속의 메리 — 공용: 재질, 의상(조연), 캐릭터 꾸미기(긴 머리·치마·리본·고깔모자), 소품 도우미.
시네마틱_테스트/lib · emotion 모듈을 그대로 가져다 쓴다 (원본은 수정하지 않음).
"""
import math
import os
import sys

import bpy
from mathutils import Vector, Matrix

D = os.path.dirname(os.path.abspath(__file__))
CIN = os.path.join(D, "..", "..", "시네마틱_테스트")
for p in (os.path.join(CIN, "lib"), os.path.join(CIN, "emotion")):
    if p not in sys.path:
        sys.path.insert(0, p)

import mesh as MS          # noqa: E402
import pbr                  # noqa: E402
import roblox_char as RC   # noqa: E402
import library as LB       # noqa: E402

S = RC.STUD
FONT = os.path.join(D, "..", "audio", "fonts", "TikTokSansCaption-700.ttf")
FONT_KID = os.path.join(D, "..", "audio", "fonts", "Jua-Regular.ttf")

# ------------------------------------------------------------------ 의상 (로블록스 R6, 하루는 고정 디자인 그대로)
DRESS = (244, 242, 238)
RC.OUTFITS.update({
    # 메리(유령): 창백한 피부, 흰 드레스(딸기 크림 얼룩은 재질로), 맨발
    "메리유령": dict(skin=(226, 232, 240), suit=DRESS, trim=DRESS, tie=None, shirt=DRESS, shorts=DRESS, shoes=(226, 232, 240),
                 style="메리", hair=None),
    # 메리(월요일·100년 전): 건강한 피부, 깨끗한 흰 드레스, 빨간 리본, 빨간 구두
    "메리": dict(skin=(246, 226, 208), suit=(250, 248, 244), trim=(250, 248, 244), tie=None, shirt=(250, 248, 244),
               shorts=(250, 248, 244), shoes=(190, 30, 40), style="메리", hair=None),
    "잭": dict(skin=(238, 204, 172), suit=(214, 52, 46), trim=(160, 32, 30), tie=None, shirt=(250, 250, 250),
              shorts=(64, 96, 156), shoes=(245, 245, 245), style="하루", hair=None),
    "레오": dict(skin=(198, 146, 108), suit=(62, 150, 84), trim=(40, 108, 60), tie=None, shirt=(240, 240, 240),
               shorts=(176, 156, 118), shoes=(50, 46, 44), style="하루", hair=None),
    "친구C": dict(skin=(250, 222, 192), suit=(242, 150, 44), trim=(196, 110, 26), tie=None, shirt=(255, 240, 210),
                shorts=(120, 124, 132), shoes=(220, 60, 50), style="하루", hair=None),
    "친구D": dict(skin=(150, 106, 76), suit=(132, 82, 184), trim=(96, 56, 140), tie=None, shirt=(230, 220, 250),
                shorts=(40, 40, 46), shoes=(240, 240, 240), style="하루", hair=None),
    # 100년 전 친구들 (1920년대: 갈색 조끼·멜빵 느낌)
    "옛친구A": dict(skin=(240, 214, 190), suit=(118, 84, 58), trim=(84, 58, 40), tie=None, shirt=(236, 226, 204),
                 shorts=(96, 96, 100), shoes=(50, 36, 28), style="하루", hair=None),
    "옛친구B": dict(skin=(232, 200, 170), suit=(70, 82, 110), trim=(48, 58, 82), tie=None, shirt=(240, 232, 214),
                 shorts=(110, 92, 70), shoes=(46, 34, 26), style="하루", hair=None),
    "옛친구C": dict(skin=(244, 220, 200), suit=(150, 110, 120), trim=(110, 78, 88), tie=None, shirt=(246, 238, 226),
                 shorts=(150, 110, 120), shoes=(60, 40, 34), style="메리", hair=None),
    "선생님": dict(skin=(232, 202, 176), suit=(104, 110, 124), trim=(78, 84, 98), tie=(176, 40, 44), shirt=(250, 250, 250),
                shorts=(78, 84, 98), shoes=(40, 34, 30), style="하루", hair=None),
    "실루엣": dict(skin=(12, 12, 16), suit=(12, 12, 16), trim=(12, 12, 16), tie=None, shirt=(12, 12, 16),
                shorts=(12, 12, 16), shoes=(12, 12, 16), style="하루", hair=None),
})
# 메리 표정 스타일: 크고 둥근 눈, 가는 눈썹
LB.STYLE_OVERRIDES["메리"] = dict(scale=1.0, face=dict(eye_w=0.08, eye_h=0.12, browW=0.8))


# ------------------------------------------------------------------ 재질
def M(name, rgb, rough=0.5, metal=0.0, emit=None, emit_str=0.0, coat=0.0):
    m = bpy.data.materials.get(name)
    if m:
        return m
    return pbr.flat_mat(name, pbr.srgb(*rgb), rough, metal, pbr.srgb(*emit) if emit else None, emit_str, coat)


def T(name, aid, tile=1.0, tint=None, var=0.12, rough_add=0.0, sat=1.0, gain=1.0):
    m = bpy.data.materials.get(name)
    if m:
        return m
    return pbr.tex_mat(name, aid, tile=tile, tint=tint, var=var, rough_add=rough_add, sat=sat, gain=gain)


def tile_mat(name, base=(236, 238, 240), grout=(170, 172, 176), size=0.15, rough=0.18):
    """욕실 벽 타일 (절차적: 벽돌 텍스처로 줄눈)"""
    m = bpy.data.materials.get(name)
    if m:
        return m
    m = pbr.new_mat(name)
    b = pbr.NB(m)
    tc = b.n("ShaderNodeTexCoord")
    br = b.n("ShaderNodeTexBrick", i_Scale=1.0 / size, i_Mortar_Size=0.012, i_Bias=0.0, i_Brick_Width=1.0, i_Row_Height=1.0)
    br.offset = 0.0
    br.inputs["Color1"].default_value = pbr.srgb(*base) + (1,)
    br.inputs["Color2"].default_value = pbr.srgb(*[c * 0.97 for c in base]) + (1,)
    br.inputs["Mortar"].default_value = pbr.srgb(*grout) + (1,)
    b.ln(tc.outputs["Object"], br.inputs["Vector"])
    bs = m.node_tree.nodes["Principled BSDF"]
    b.ln(br.outputs["Color"], bs.inputs["Base Color"])
    rr = b.n("ShaderNodeMapRange", i_From_Min=0.0, i_From_Max=1.0)
    rr.inputs["To Min"].default_value = 0.6
    rr.inputs["To Max"].default_value = rough
    b.ln(br.outputs["Fac"], rr.inputs["Value"])
    b.ln(rr.outputs[0], bs.inputs["Roughness"])
    return m


def stripe_wallpaper(name, a=(214, 196, 168), b_=(196, 176, 146), w=0.12):
    """1920년대 줄무늬 벽지"""
    m = bpy.data.materials.get(name)
    if m:
        return m
    m = pbr.new_mat(name)
    b = pbr.NB(m)
    tc = b.n("ShaderNodeTexCoord")
    wv = b.n("ShaderNodeTexWave", i_Scale=1.0 / w, i_Distortion=0.0, i_Detail=0.0)
    wv.wave_type, wv.bands_direction = "BANDS", "X"
    b.ln(tc.outputs["Object"], wv.inputs["Vector"])
    cr = b.n("ShaderNodeValToRGB")
    cr.color_ramp.interpolation = "CONSTANT"
    cr.color_ramp.elements[0].color = pbr.srgb(*a) + (1,)
    cr.color_ramp.elements[1].position = 0.5
    cr.color_ramp.elements[1].color = pbr.srgb(*b_) + (1,)
    b.ln(wv.outputs["Fac"], cr.inputs["Fac"])
    bs = m.node_tree.nodes["Principled BSDF"]
    b.ln(cr.outputs["Color"], bs.inputs["Base Color"])
    bs.inputs["Roughness"].default_value = 0.85
    return m


def stained_dress(name="메리유령_suit"):
    """흰 드레스 + 딸기 크림 얼룩(멀리서는 핏자국처럼 보이는 진한 빨강, 가까이서는 분홍 크림·딸기 조각)"""
    m = bpy.data.materials.get(name)
    if m:
        return m
    m = pbr.new_mat(name)
    b = pbr.NB(m)
    tc = b.n("ShaderNodeTexCoord")
    nz = b.n("ShaderNodeTexNoise", i_Scale=5.5, i_Detail=6.0, i_Roughness=0.62)
    b.ln(tc.outputs["Object"], nz.inputs["Vector"])
    cr = b.n("ShaderNodeValToRGB")
    els = cr.color_ramp.elements
    els[0].position, els[0].color = 0.46, pbr.srgb(*DRESS) + (1,)
    els[1].position, els[1].color = 0.50, pbr.srgb(176, 22, 36) + (1,)
    e3 = els.new(0.6)
    e3.color = pbr.srgb(120, 8, 20) + (1,)
    b.ln(nz.outputs["Fac"], cr.inputs["Fac"])
    bs = m.node_tree.nodes["Principled BSDF"]
    b.ln(cr.outputs["Color"], bs.inputs["Base Color"])
    rr = b.n("ShaderNodeMapRange", i_From_Min=0.46, i_From_Max=0.56)
    rr.inputs["To Min"].default_value = 0.55
    rr.inputs["To Max"].default_value = 0.22          # 크림은 반질반질
    b.ln(nz.outputs["Fac"], rr.inputs["Value"])
    b.ln(rr.outputs[0], bs.inputs["Roughness"])
    bs.inputs["Coat Weight"].default_value = 0.15
    return m


def ghost_mats(outfit="메리유령"):
    """유령 메리 재질 목록 (반투명·푸른 빛 조절용)"""
    out = []
    for m in bpy.data.materials:
        if m.name.startswith(outfit + "_") or m.name.startswith("MaryHair"):     # 얼굴(눈·입)은 투명하게 하지 않음
            out.append(m)
    return out


def ghost_eyes(outfit="메리유령", k=1.0):
    """유령 눈: 검은 눈동자 -> 빨갛게 빛남, 흰자 -> 거의 검정, 입 -> 더 검붉게. k=0 이면 보통 얼굴"""
    def bs(n):
        m = bpy.data.materials.get(f"Face_{outfit}_{n}")
        return m.node_tree.nodes["Principled BSDF"] if m else None
    ink, white, mouth = bs("ink"), bs("white"), bs("mouth")
    lerp3 = lambda a, b: tuple(a[i] + (b[i] - a[i]) * k for i in range(3)) + (1,)
    if ink:
        ink.inputs["Base Color"].default_value = lerp3((0.004, 0.004, 0.004), (0.9, 0.02, 0.02))
        ink.inputs["Emission Color"].default_value = (1.0, 0.03, 0.02, 1)
        ink.inputs["Emission Strength"].default_value = 20.0 * k
    if white:
        white.inputs["Base Color"].default_value = lerp3((0.92, 0.92, 0.9), (0.02, 0.0, 0.0))
    if mouth:
        mouth.inputs["Base Color"].default_value = lerp3((0.22, 0.02, 0.03), (0.05, 0.0, 0.0))


def set_ghost(mats, alpha=1.0, glow=0.0):
    for m in mats:
        if not m.node_tree:
            continue
        bs = m.node_tree.nodes.get("Principled BSDF")
        if not bs:
            continue
        bs.inputs["Alpha"].default_value = alpha
        if glow and "Emission Color" in bs.inputs and not m.name.startswith("MaryHair"):
            bs.inputs["Emission Color"].default_value = (0.55, 0.72, 1.0, 1)
            bs.inputs["Emission Strength"].default_value = glow
        try:
            m.surface_render_method = "DITHERED"
        except Exception:
            pass


# ------------------------------------------------------------------ 캐릭터 꾸미기
def hair_long(ch, rgb=(22, 18, 20), length=1.0, name=None):
    """로블록스식 긴 생머리 (머리 덮개 + 뒤·옆으로 늘어진 판). 머리(head)에 붙임"""
    hs = 1.2 * S
    mat = M(name or "MaryHair", rgb, 0.45, coat=0.25)
    mb = MS.MB()
    mb.box("h", (0, 0.02 * hs, hs * 1.0), (hs * 1.1, hs * 1.08, hs * 0.16))           # 정수리
    mb.box("h", (0, hs * 0.5, hs * 0.55), (hs * 1.1, hs * 0.14, hs * 1.0))             # 뒤통수
    mb.box("h", (0, -hs * 0.47, hs * 0.93), (hs * 1.1, hs * 0.16, hs * 0.22))         # 앞머리
    for sx in (-1, 1):
        mb.box("h", (sx * hs * 0.53, 0.1 * hs, hs * 0.55), (hs * 0.1, hs * 0.86, hs * 1.0))      # 옆머리 (얼굴 앞면보다 뒤에서 끝남 -> 옆에서 봐도 얼굴을 안 가림)
        mb.box("h", (sx * hs * 0.5, 0.05 * hs, -hs * 0.55 * length), (hs * 0.14, hs * 0.5, hs * 1.3 * length))   # 어깨 위로 늘어진 머리
    mb.box("h", (0, hs * 0.52, -hs * 0.6 * length), (hs * 1.08, hs * 0.14, hs * 1.4 * length))    # 등 뒤로 긴 머리
    ob = mb.build(f"{ch.name}_hair", {"h": mat}, ch.col, bevel=0.01)
    ob.parent = ch.head
    return ob


def skirt(ch, outfit, flare=1.25, z_bottom=0.75):
    """드레스 치마: 엉덩이에서 무릎 위까지 퍼지는 사다리꼴 (다리는 그 아래로 보임)"""
    mat = bpy.data.materials.get(f"{outfit}_suit") or ch.torso.data.materials[0]
    top_w, top_d = 2.05 * S, 1.05 * S
    bw, bd = top_w * flare, top_d * flare * 1.15
    z0, z1 = 0.05 * S, -z_bottom * 2 * S
    pts_b = [(-bw / 2, -bd / 2, z1), (bw / 2, -bd / 2, z1), (bw / 2, bd / 2, z1), (-bw / 2, bd / 2, z1)]
    pts_t = [(-top_w / 2, -top_d / 2, z0), (top_w / 2, -top_d / 2, z0), (top_w / 2, top_d / 2, z0), (-top_w / 2, top_d / 2, z0)]
    mb = MS.MB()
    mb.poly("s", list(reversed(pts_b)))
    for i in range(4):
        j = (i + 1) % 4
        mb.poly("s", [pts_b[i], pts_b[j], pts_t[j], pts_t[i]])
    ob = mb.build(f"{ch.name}_skirt", {"s": mat}, ch.col, bevel=0.0)
    ob.parent = ch.hip
    return ob


def ribbon(ch, rgb=(200, 26, 40)):
    hs = 1.2 * S
    mat = M("Ribbon", rgb, 0.35, coat=0.3)
    mb = MS.MB()
    c = (hs * 0.42, -0.05 * hs, hs * 1.02)
    for sx in (-1, 1):
        mb.box("r", (c[0] + sx * hs * 0.13, c[1], c[2]), (hs * 0.22, hs * 0.08, hs * 0.18), MS.roty(sx * 0.35))
    mb.box("r", c, (hs * 0.08, hs * 0.1, hs * 0.1))
    ob = mb.build(f"{ch.name}_ribbon", {"r": mat}, ch.col, bevel=0.004)
    ob.parent = ch.head
    return ob


def party_hat(ch, rgb=(60, 170, 230)):
    hs = 1.2 * S
    mat = M("PartyHat", rgb, 0.4, coat=0.2)
    dot = M("PartyHatPom", (255, 220, 60), 0.6)
    mb = MS.MB()
    mb.cyl("h", (0.06 * hs, 0, hs * 1.36), hs * 0.34, hs * 0.75, 20, r2=0.01)
    mb.cyl("p", (0.06 * hs, 0, hs * 1.75), hs * 0.08, hs * 0.12, 10)
    ob = mb.build(f"{ch.name}_hat", {"h": mat, "p": dot}, ch.col)
    ob.rotation_euler = (0, math.radians(-12), 0)
    ob.parent = ch.head
    return ob


def cap(ch, rgb=(90, 70, 52)):
    """1920년대 납작 모자"""
    hs = 1.2 * S
    mat = M(f"Cap_{rgb}", rgb, 0.85)
    mb = MS.MB()
    mb.box("c", (0, 0.02 * hs, hs * 1.04), (hs * 1.12, hs * 1.1, hs * 0.16))
    mb.box("c", (0, -hs * 0.62, hs * 0.98), (hs * 0.95, hs * 0.32, hs * 0.05))
    ob = mb.build(f"{ch.name}_cap", {"c": mat}, ch.col, bevel=0.01)
    ob.parent = ch.head
    return ob


def short_hair(ch, rgb=(70, 46, 30)):
    """조연용 짧은 머리 (하루는 대머리 고정이라 쓰지 않음)"""
    hs = 1.2 * S
    mat = M(f"Hair_{rgb}", rgb, 0.55)
    mb = MS.MB()
    mb.box("h", (0, 0.04 * hs, hs * 1.0), (hs * 1.08, hs * 1.08, hs * 0.18))
    mb.box("h", (0, hs * 0.5, hs * 0.7), (hs * 1.08, hs * 0.12, hs * 0.62))
    mb.box("h", (0, -hs * 0.46, hs * 0.95), (hs * 1.08, hs * 0.14, hs * 0.16))
    for sx in (-1, 1):
        mb.box("h", (sx * hs * 0.52, 0.1 * hs, hs * 0.78), (hs * 0.08, hs * 0.85, hs * 0.48))
    ob = mb.build(f"{ch.name}_hair", {"h": mat}, ch.col, bevel=0.01)
    ob.parent = ch.head
    return ob


def glasses(ch):
    hs = 1.2 * S
    mat = M("Glasses", (30, 30, 34), 0.3, metal=0.6)
    mb = MS.MB()
    for sx in (-1, 1):
        cx = sx * hs * 0.2
        mb.box("g", (cx, -hs * 0.5, hs * 0.56), (hs * 0.3, 0.006, hs * 0.03))
        mb.box("g", (cx, -hs * 0.5, hs * 0.38), (hs * 0.3, 0.006, hs * 0.03))
        mb.box("g", (cx - hs * 0.14, -hs * 0.5, hs * 0.47), (hs * 0.03, 0.006, hs * 0.2))
        mb.box("g", (cx + hs * 0.14, -hs * 0.5, hs * 0.47), (hs * 0.03, 0.006, hs * 0.2))
    mb.box("g", (0, -hs * 0.5, hs * 0.52), (hs * 0.1, 0.006, hs * 0.025))
    ob = mb.build(f"{ch.name}_glasses", {"g": mat}, ch.col)
    ob.parent = ch.head
    return ob


# ------------------------------------------------------------------ 글자
def text(body, size, mat, name, loc, rot=(math.radians(90), 0, 0), font=FONT, extrude=0.004, align="CENTER"):
    cu = bpy.data.curves.new(name, "FONT")
    cu.body = body
    cu.font = bpy.data.fonts.load(font, check_existing=True)
    cu.size = size
    cu.extrude = extrude
    cu.align_x, cu.align_y = align, "CENTER"
    ob = bpy.data.objects.new(name, cu)
    bpy.context.scene.collection.objects.link(ob)
    ob.data.materials.append(mat)
    ob.location, ob.rotation_euler = loc, rot
    return ob
