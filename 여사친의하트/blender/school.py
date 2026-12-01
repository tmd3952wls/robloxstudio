"""여사친의 하트 — 벚꽃 언덕 위 학교 + 등굣길 주택가 (Blender 5.3, 절차적 생성, 미터 단위, Z 위).

배치 (위에서 보면):
  본관      x -31.5..31.5, y 0..12 (앞 = y 0 = 남쪽 운동장 쪽), 3층(층고 3.6m), 가운데 시계탑
            각 층: 앞쪽 교실(y 0.25..8.75) + 뒤쪽 복도(y 8.95..11.75)
            1층: 가운데 현관(칸 0) / 왼쪽 교실 3칸 / 오른쪽 급식실(칸 1~3 통째)
            2층: 교실 7칸 — 주인공 반 '2-3' = 칸 -1 (x -13.5..-4.5), 칠판은 서쪽 벽
            3층: 칸 -3 음악실, 나머지 교실
  운동장    y -10..-66 (흙 + 붉은 트랙)
  교문      y -72, 벚꽃 길이 남쪽으로 내려감 (y -72 -> -150, 높이 0 -> -6)
  주택가    y -150 동서 길, 하루 집 x -8 / 세아 집 x 8 (y -160, 길 쪽 = 북쪽을 봄)
"""
import math
import os
import random
import sys

import bmesh
import bpy
import numpy as np
from mathutils import Matrix, Vector

D = os.path.dirname(os.path.abspath(__file__))
LIB = os.path.join(D, "..", "..", "시네마틱_테스트", "lib")
sys.path.insert(0, LIB)
sys.path.insert(0, os.path.join(LIB, "..", "emotion"))
import look  # noqa: E402
import mesh as MS  # noqa: E402
import pbr  # noqa: E402

FH = 3.6                     # 층고
NF = 3
BAY = 9.0
BAYS = range(-3, 4)
BX0, BX1 = -31.5, 31.5
BY0, BY1 = 0.0, 12.0
YW = 8.75                    # 교실/복도 사이 벽 (앞면)
WT = 0.2                     # 벽 두께
MAIN_BAY, MAIN_FLOOR = -1, 1  # 2-3 반
MUSIC_BAY, MUSIC_FLOOR = -3, 2
GATE_Y = -72.0
STREET_Y = -150.0
HOUSE_HARU = Vector((-8.0, -160.0))
HOUSE_SEA = Vector((8.0, -160.0))


def H(x, y):
    """땅 높이: 학교 언덕은 평평(0), 교문 남쪽은 내리막, 주택가는 -6, 동서 바깥은 낮은 언덕"""
    y = np.asarray(y, dtype=float)
    x = np.asarray(x, dtype=float)
    s = np.clip((GATE_Y - 4 - y) / 72.0, 0, 1)
    h = -6.0 * (s * s * (3 - 2 * s))
    edge = np.clip(np.abs(x) - 75, 0, None)
    h = h + 0.0009 * edge ** 2.0 + 0.5 * np.sin(x * 0.05) * np.clip(edge / 40, 0, 1)
    back = np.clip(y - 40, 0, None)
    h = h + 0.0025 * back ** 1.7
    return h


# ------------------------------------------------------------------ 재질
_M = {}


def M(key):
    if key in _M:
        return _M[key]
    s = pbr.srgb
    f = {
        "brick": lambda: pbr.tex_mat("S_brick", "red_brick_03", 1.6, tint=s(235, 205, 195), var=0.12),
        "plaster": lambda: pbr.flat_mat("S_plaster", s(240, 236, 226), 0.85),
        "plaster_g": lambda: pbr.flat_mat("S_plaster_g", s(206, 228, 210), 0.85),
        "ceiling": lambda: pbr.flat_mat("S_ceiling", s(244, 244, 240), 0.9),
        "terrazzo": lambda: pbr.tex_mat("S_terrazzo", "terrazzo_tiles", 2.2, var=0.06),
        "woodfloor": lambda: pbr.tex_mat("S_woodfloor", "wood_floor", 1.6, var=0.1),
        "concrete": lambda: pbr.tex_mat("S_concrete", "concrete_pavers", 2.0, var=0.12),
        "asphalt": lambda: pbr.tex_mat("S_asphalt", "asphalt_02", 6.0, var=0.1),
        "grass": lambda: pbr.tex_mat("S_grass", "leafy_grass", 3.0, tint=s(150, 205, 110), var=0.25, detile=True, sat=1.35),
        "dirt": lambda: pbr.tex_mat("S_dirt", "coast_sand_01", 4.0, tint=s(214, 176, 140), var=0.2, detile=True),
        "roof": lambda: pbr.tex_mat("S_roof", "grey_roof_tiles", 2.0, tint=s(120, 125, 135), var=0.15),
        "frame": lambda: pbr.flat_mat("S_frame", s(238, 240, 242), 0.35, coat=0.2),
        "frame_d": lambda: pbr.flat_mat("S_frame_d", s(70, 74, 80), 0.4, metal=0.4),
        "glass": lambda: _glass(),
        "glass_dark": lambda: pbr.flat_mat("S_glass_dark", s(40, 50, 60), 0.06, metal=0.3),
        "board": lambda: pbr.flat_mat("S_board", s(38, 72, 56), 0.75),
        "desk": lambda: pbr.tex_mat("S_desk", "brown_planks_05", 0.8, tint=s(250, 225, 190), var=0.1),
        "metal": lambda: pbr.flat_mat("S_metal", s(150, 155, 160), 0.35, metal=0.8),
        "chair": lambda: pbr.flat_mat("S_chair", s(60, 110, 160), 0.45),
        "track": lambda: pbr.flat_mat("S_track", s(178, 70, 52), 0.85),
        "line": lambda: pbr.flat_mat("S_line", s(245, 245, 240), 0.7),
        "light": lambda: pbr.flat_mat("S_light", (1, 1, 1), 0.4, emit=(1.0, 0.97, 0.92), emit_str=14.0),
        "door": lambda: pbr.tex_mat("S_door", "brown_planks_05", 1.0, tint=s(230, 200, 170), var=0.08),
        "piano": lambda: pbr.flat_mat("S_piano", s(12, 12, 14), 0.12, coat=0.8),
        "keys": lambda: pbr.flat_mat("S_keys", s(245, 245, 240), 0.3),
        "trunk": lambda: pbr.tex_mat("S_trunk", "medieval_wood", 1.0, tint=s(120, 100, 92), var=0.2),
        "blossom": lambda: _blossom(),
        "clock": lambda: pbr.flat_mat("S_clock", s(250, 250, 245), 0.4),
        "tile_w": lambda: pbr.flat_mat("S_tile_w", s(232, 236, 238), 0.25),
        "red": lambda: pbr.flat_mat("S_red", s(200, 40, 40), 0.5),
        "green": lambda: pbr.flat_mat("S_green", s(70, 120, 70), 0.6),
        "fence": lambda: pbr.flat_mat("S_fence", s(60, 110, 80), 0.5, metal=0.3),
    }[key]
    _M[key] = f()
    return _M[key]


def _glass():
    m = pbr.flat_mat("S_glass", (0.9, 0.95, 1.0), 0.02)
    bs = m.node_tree.nodes["Principled BSDF"]
    bs.inputs["Transmission Weight"].default_value = 1.0
    bs.inputs["IOR"].default_value = 1.05          # 얇은 판유리: 굴절 거의 없이
    try:
        m.surface_render_method = "DITHERED"
        m.use_raytrace_refraction = True
    except Exception:
        pass
    return m


def _blossom():
    """벚꽃 덩어리: 연분홍~흰색 얼룩 + 살짝 비치는 느낌"""
    m = pbr.new_mat("S_blossom")
    b = pbr.NB(m)
    bs = b.N["Principled BSDF"]
    tc = b.n("ShaderNodeTexCoord")
    nz = b.n("ShaderNodeTexNoise", i_Scale=6.0, i_Detail=6.0, i_Roughness=0.65)
    b.ln(tc.outputs["Object"], nz.inputs["Vector"])
    ramp = b.n("ShaderNodeValToRGB")
    ramp.color_ramp.elements[0].position, ramp.color_ramp.elements[1].position = 0.35, 0.7
    ramp.color_ramp.elements[0].color = pbr.srgb(236, 150, 178) + (1,)
    ramp.color_ramp.elements[1].color = pbr.srgb(255, 228, 236) + (1,)
    b.ln(nz.outputs["Fac"], ramp.inputs["Fac"])
    b.ln(ramp.outputs["Color"], bs.inputs["Base Color"])
    bs.inputs["Roughness"].default_value = 0.65
    bs.inputs["Subsurface Weight"].default_value = 0.25
    bs.inputs["Subsurface Radius"].default_value = (0.3, 0.1, 0.1)
    bm = b.n("ShaderNodeBump", i_Strength=0.6, i_Distance=0.08)
    nz2 = b.n("ShaderNodeTexVoronoi", i_Scale=22.0)
    b.ln(tc.outputs["Object"], nz2.inputs["Vector"])
    b.ln(nz2.outputs["Distance"], bm.inputs["Height"])
    b.ln(bm.outputs["Normal"], bs.inputs["Normal"])
    return m


def link(ob, col=None):
    (col or bpy.context.scene.collection).objects.link(ob)
    return ob


def build_mb(mb, name, bevel=0.0):
    mats = {k: M(k) for k in mb.parts}
    return mb.build(name, mats, bevel=bevel)


# ------------------------------------------------------------------ 땅
def ground(size=420, res=210):
    xs = np.linspace(-size / 2, size / 2, res)
    ys = np.linspace(-size / 2 - 60, size / 2 - 60, res)
    X, Y = np.meshgrid(xs, ys)
    Z = H(X, Y) - 0.02
    verts = [(float(X[j, i]), float(Y[j, i]), float(Z[j, i])) for j in range(res) for i in range(res)]
    faces = [(j * res + i, j * res + i + 1, (j + 1) * res + i + 1, (j + 1) * res + i) for j in range(res - 1) for i in range(res - 1)]
    me = bpy.data.meshes.new("Ground")
    me.from_pydata(verts, [], faces)
    me.polygons.foreach_set("use_smooth", [True] * len(me.polygons))
    uv = me.uv_layers.new()
    for poly in me.polygons:
        for li in poly.loop_indices:
            v = me.vertices[me.loops[li].vertex_index].co
            uv.data[li].uv = (v.x / 4, v.y / 4)
    me.materials.append(M("grass"))
    return link(bpy.data.objects.new("Ground", me))


# ------------------------------------------------------------------ 본관
def _win_row(mb, y, face, x0, x1, z0, sill, head, panes, frame_k="frame", inset=0.06):
    """창 한 줄: 유리 + 창틀(가로·세로) — face=-1 앞(y-), +1 뒤"""
    w = x1 - x0
    zc = z0 + (sill + head) / 2
    hh = head - sill
    yy = y + face * inset
    mb.box("glass", ((x0 + x1) / 2, yy, zc), (w, 0.02, hh))
    fw = 0.07
    for k in range(panes + 1):
        x = x0 + w * k / panes
        mb.box(frame_k, (x, yy - face * 0.02, zc), (fw, 0.09, hh + fw))
    for z in (z0 + sill, z0 + head, z0 + sill + hh * 0.62):
        mb.box(frame_k, ((x0 + x1) / 2, yy - face * 0.02, z), (w + fw, 0.09, fw))


def main_building():
    out = []
    ext = MS.MB()          # 외벽(벽돌)
    inn = MS.MB()          # 안쪽 벽·바닥·천장
    win = MS.MB()          # 유리·창틀
    lights = MS.MB()
    for fl in range(NF):
        z0 = fl * FH
        # 바닥판(아래층 천장 겸)
        inn.box("terrazzo", (0, (YW + BY1) / 2, z0 - 0.15), (BX1 - BX0, BY1 - YW, 0.3))          # 복도 바닥
        for bx in BAYS:
            xc = bx * BAY
            room_floor = "terrazzo" if (fl == 0 and bx >= 0) else "woodfloor"
            inn.box(room_floor, (xc, YW / 2, z0 - 0.15), (BAY, YW, 0.3))
        # 앞 외벽: 칸마다 큰 창
        for bx in BAYS:
            xc = bx * BAY
            if fl == 0 and bx == 0:                                   # 현관: 유리문 (벽 대신)
                ext.box("brick", (xc, -WT / 2, z0 + 3.1), (BAY, WT, 1.0))
                for sx in (-1, 1):
                    ext.box("brick", (xc + sx * 4.1, -WT / 2, z0 + 1.3), (0.8, WT, 2.6))
                _win_row(win, -0.9, -1, xc - 3.7, xc + 3.7, z0, 0.0, 2.6, 6, "frame_d", 0.0)
                continue
            sill, head = 0.9, 2.8
            ext.box("brick", (xc, -WT / 2, z0 + sill / 2), (BAY, WT, sill))
            ext.box("brick", (xc, -WT / 2, z0 + (head + FH) / 2), (BAY, WT, FH - head))
            for sx in (-1, 1):
                ext.box("brick", (xc + sx * (BAY / 2 - 0.45), -WT / 2, z0 + (sill + head) / 2), (0.9, WT, head - sill))
            _win_row(win, -0.0, -1, xc - BAY / 2 + 0.9, xc + BAY / 2 - 0.9, z0, sill, head, 4)
            inn.box("plaster", (xc, 0.05, z0 + sill / 2), (BAY - 0.02, 0.1, sill))     # 창 아래 안쪽 벽
            inn.box("plaster", (xc, 0.05, z0 + (head + FH) / 2), (BAY - 0.02, 0.1, FH - head))
            for sx in (-1, 1):
                inn.box("plaster", (xc + sx * (BAY / 2 - 0.45), 0.05, z0 + (sill + head) / 2), (0.88, 0.1, head - sill))
        # 뒤 외벽 (복도 창)
        for bx in BAYS:
            xc = bx * BAY
            sill, head = 1.0, 2.7
            ext.box("brick", (xc, BY1 + WT / 2, z0 + sill / 2), (BAY, WT, sill))
            ext.box("brick", (xc, BY1 + WT / 2, z0 + (head + FH) / 2), (BAY, WT, FH - head))
            for sx in (-1, 1):
                ext.box("brick", (xc + sx * (BAY / 2 - 0.7), BY1 + WT / 2, z0 + (sill + head) / 2), (1.4, WT, head - sill))
            _win_row(win, BY1, 1, xc - BAY / 2 + 1.4, xc + BAY / 2 - 1.4, z0, sill, head, 3)
            inn.box("plaster", (xc, BY1 - 0.05, z0 + sill / 2), (BAY - 0.02, 0.1, sill))
            inn.box("plaster", (xc, BY1 - 0.05, z0 + (head + FH) / 2), (BAY - 0.02, 0.1, FH - head))
            for sx in (-1, 1):
                inn.box("plaster", (xc + sx * (BAY / 2 - 0.7), BY1 - 0.05, z0 + (sill + head) / 2), (1.38, 0.1, head - sill))
        # 옆 외벽
        for sx in (-1, 1):
            x = sx * (BX1 + WT / 2)
            ext.box("brick", (x, BY1 / 2, z0 + FH / 2), (WT, BY1 + 2 * WT, FH))
            inn.box("plaster", (sx * (BX1 - 0.05), BY1 / 2, z0 + FH / 2), (0.1, BY1 - 0.02, FH))
        inn.box("ceiling", (0, BY1 / 2, z0 + FH - 0.31), (BX1 - BX0, BY1, 0.02))
        # 교실/복도 사이 벽: 문 2개 + 높은 창
        for bx in BAYS:
            xc = bx * BAY
            if fl == 0 and bx >= 1:
                # 급식실: 넓은 출입구만
                inn.box("plaster", (xc, YW + 0.1, z0 + 3.0), (BAY, 0.2, 1.2))
                for sx in (-1, 1):
                    inn.box("plaster", (xc + sx * 3.4, YW + 0.1, z0 + 1.2), (2.2, 0.2, 2.4))
                continue
            if fl == 0 and bx == 0:
                continue                                              # 현관 홀은 복도와 트임
            # 문 위치 xc±3.2 (폭 1.0, 높이 2.1), 높은 창 1.6~2.5
            segs = [(-BAY / 2, -3.7), (-2.7, 2.7), (3.7, BAY / 2)]
            for a, b_ in segs:
                inn.box("plaster", (xc + (a + b_) / 2, YW + 0.1, z0 + 0.8), (b_ - a, 0.2, 1.6))
                inn.box("plaster", (xc + (a + b_) / 2, YW + 0.1, z0 + 3.05), (b_ - a, 0.2, 1.1))
            for dx in (-3.2, 3.2):
                inn.box("plaster", (xc + dx, YW + 0.1, z0 + 2.3), (1.0, 0.2, 0.4))
                inn.box("door", (xc + dx + 0.25, YW + 0.03, z0 + 1.05), (1.0, 0.05, 2.1))      # 반쯤 열린 미닫이
            for a, b_ in segs:
                _win_row(win, YW + 0.1, 1, xc + a + 0.05, xc + b_ - 0.05, z0, 1.6, 2.5, max(1, int((b_ - a) / 1.4)), "frame", 0.0)
            # 반 표지판 (복도 쪽)
            inn.box("frame", (xc - 3.2, YW + 0.24, z0 + 2.75), (0.6, 0.06, 0.22))
        # 칸막이 벽 (교실 사이)
        for k in range(-3, 4):
            x = k * BAY + BAY / 2
            if abs(x) > BX1 - 0.1:
                continue
            if fl == 0 and x > 0:
                continue                                              # 급식실은 트임
            inn.box("plaster", (x, YW / 2, z0 + FH / 2), (0.2, YW, FH))
        # 천장 조명 (교실 2줄, 복도 1줄)
        for bx in BAYS:
            xc = bx * BAY
            for ly in (2.6, 6.2):
                for lx in (-2.6, 0, 2.6):
                    lights.box("light", (xc + lx, ly, z0 + FH - 0.34), (1.2, 0.3, 0.04))
            lights.box("light", (xc, (YW + BY1) / 2, z0 + FH - 0.34), (1.2, 0.3, 0.04))
            ar = look.area(f"RoomLight_{bx}_{fl}", (xc, YW / 2, z0 + FH - 0.45), (xc, YW / 2, z0), 900, size=5.0, color=(1.0, 0.97, 0.92))
            ar.data.shape, ar.data.size, ar.data.size_y = "RECTANGLE", 6.0, 5.0
            look.area(f"CorrLight_{bx}_{fl}", (xc, (YW + BY1) / 2, z0 + FH - 0.45), (xc, (YW + BY1) / 2, z0), 250, size=2.5)
    # 지붕
    inn.box("concrete", (0, BY1 / 2, NF * FH - 0.15), (BX1 - BX0 + 0.4, BY1 + 0.4, 0.3))
    ext.box("brick", (0, -WT / 2, NF * FH + 0.5), (BX1 - BX0 + 0.4, WT, 1.0))
    ext.box("brick", (0, BY1 + WT / 2, NF * FH + 0.5), (BX1 - BX0 + 0.4, WT, 1.0))
    for sx in (-1, 1):
        ext.box("brick", (sx * (BX1 + WT / 2), BY1 / 2, NF * FH + 0.5), (WT, BY1, 1.0))
    # 가운데 시계탑
    tz = NF * FH
    ext.box("brick", (0, 3.5, tz + 2.6), (6.0, 6.0, 5.2))
    ext.prism("roof", [(-3.4, 0.1, tz + 5.2), (3.4, 0.1, tz + 5.2), (3.4, 6.9, tz + 5.2), (-3.4, 6.9, tz + 5.2)], (0, 0, 0.001))
    roof = MS.MB()
    roof.poly("roof", [(-3.5, 0.0, tz + 5.2), (3.5, 0.0, tz + 5.2), (0, 3.5, tz + 7.6)])
    roof.poly("roof", [(3.5, 7.0, tz + 5.2), (-3.5, 7.0, tz + 5.2), (0, 3.5, tz + 7.6)])
    roof.poly("roof", [(3.5, 0.0, tz + 5.2), (3.5, 7.0, tz + 5.2), (0, 3.5, tz + 7.6)])
    roof.poly("roof", [(-3.5, 7.0, tz + 5.2), (-3.5, 0.0, tz + 5.2), (0, 3.5, tz + 7.6)])
    out.append(build_mb(roof, "TowerRoof"))
    clock = MS.MB()
    clock.cyl("clock", (0, 0.45, tz + 3.2), 1.25, 0.08, 40, axis="y")
    clock.cyl("frame_d", (0, 0.5, tz + 3.2), 1.38, 0.05, 40, axis="y")
    clock.box("frame_d", (0, 0.35, tz + 3.2 + 0.4), (0.08, 0.04, 0.8))
    clock.box("frame_d", (0.28, 0.34, tz + 3.2), (0.6, 0.04, 0.07))
    out.append(build_mb(clock, "Clock"))
    # 현관 캐노피 + 계단
    ext.box("concrete", (0, -2.0, 3.0), (10.0, 4.4, 0.3))
    for sx in (-1, 1):
        ext.box("frame", (sx * 4.6, -3.9, 1.45), (0.35, 0.35, 2.9))
    for k in range(3):
        ext.box("concrete", (0, -4.6 - k * 0.35, -0.08 - k * 0.12), (10.0 + k * 0.8, 0.9 + k * 0.7, 0.16))
    out += [build_mb(ext, "Main_Ext", 0.004), build_mb(inn, "Main_Int"), build_mb(win, "Main_Win"), build_mb(lights, "Main_Lights")]
    return out


# ------------------------------------------------------------------ 가구
def _desk(mb, x, y, z, yaw=0.0, chair=True):
    R = MS.rotz(yaw)
    def P(dx, dy, dz):
        return tuple(Vector((x, y, z)) + R @ Vector((dx, dy, dz)))
    mb.box("desk", P(0, 0, 0.72), (0.65, 0.48, 0.035), R)
    for sx in (-1, 1):
        for sy in (-1, 1):
            mb.box("metal", P(sx * 0.29, sy * 0.2, 0.36), (0.03, 0.03, 0.72), R)
    mb.box("metal", P(0, -0.05, 0.6), (0.6, 0.38, 0.015), R)                  # 책상 서랍판
    if chair:
        cy_ = 0.55
        mb.box("chair", P(0, cy_, 0.44), (0.42, 0.4, 0.03), R)
        mb.box("chair", P(0, cy_ + 0.2, 0.68), (0.42, 0.03, 0.34), R)
        for sx in (-1, 1):
            for sy in (-1, 1):
                mb.box("metal", P(sx * 0.18, cy_ + sy * 0.17, 0.22), (0.025, 0.025, 0.44), R)


def classroom(bx, fl, name, n_rows=5, n_cols=6, board=True):
    """칠판 = 서쪽 벽(x 작은 쪽), 학생은 -x 를 봄 (왼쪽 = 남쪽 창에서 빛)"""
    xc, z0 = bx * BAY, fl * FH
    mb = MS.MB()
    x_board = xc - BAY / 2 + 0.11
    if board:
        mb.box("board", (x_board + 0.03, YW / 2, z0 + 1.65), (0.04, 4.4, 1.25))
        mb.box("door", (x_board + 0.06, YW / 2, z0 + 0.98), (0.1, 4.6, 0.06))       # 분필 받침
        mb.box("door", (xc - BAY / 2 + 1.6, YW / 2 + 0.4, z0 + 0.5), (0.7, 1.4, 1.0))   # 교탁
        mb.cyl("clock", (x_board + 0.03, YW / 2, z0 + 2.75), 0.22, 0.04, 24, axis="x")
    for r in range(n_rows):
        for c in range(n_cols):
            x = xc - BAY / 2 + 3.0 + r * 1.15
            y = 0.95 + c * 1.25
            _desk(mb, x, y, z0, -math.pi / 2)
    # 뒤 벽 사물함
    for k in range(10):
        mb.box("frame", (xc + BAY / 2 - 0.35, 0.6 + k * 0.78, z0 + 0.6), (0.5, 0.74, 1.2))
    return build_mb(mb, name)


def cafeteria():
    mb = MS.MB()
    for row in range(4):
        for k in range(3):
            x = 9.0 + k * 7.5
            y = 1.6 + row * 1.9
            mb.box("tile_w", (x, y, 0.74), (6.0, 0.8, 0.05))
            for sx in (-1, 1):
                mb.box("metal", (x + sx * 2.7, y, 0.37), (0.06, 0.6, 0.74))
            for sy in (-1, 1):
                mb.box("chair", (x, y + sy * 0.65, 0.45), (5.6, 0.32, 0.05))
    mb.box("metal", (18.0, 7.9, 0.5), (20.0, 0.9, 1.0))                # 배식대
    return build_mb(mb, "Cafeteria")


def music_room():
    xc, z0 = MUSIC_BAY * BAY, MUSIC_FLOOR * FH
    mb = MS.MB()
    px, py = xc - 2.0, 5.5
    mb.box("piano", (px, py, z0 + 0.62), (1.5, 0.6, 1.25))
    mb.box("keys", (px, py - 0.38, z0 + 0.75), (1.3, 0.2, 0.04))
    mb.box("piano", (px, py - 0.35, z0 + 0.35), (1.4, 0.08, 0.7))
    for k in range(3):                                                   # 계단식 단
        mb.box("woodfloor", (xc + 1.2 + k * 1.1, YW / 2, z0 + 0.1 + k * 0.2), (1.1, YW - 0.6, 0.2 + k * 0.4))
    for k in range(8):
        mb.box("metal", (xc + 1.0 + (k % 4) * 0.9, 1.5 + (k // 4) * 4.0, z0 + 0.6), (0.03, 0.03, 1.2))
    return build_mb(mb, "MusicRoom")


def shoe_lockers():
    mb = MS.MB()
    for sx in (-1, 1):
        for k in range(4):
            mb.box("frame", (sx * 3.5, 1.2 + k * 1.6, 0.9), (0.6, 1.5, 1.8))
            for j in range(5):
                mb.box("frame_d", (sx * 3.5 - sx * 0.31, 1.2 + k * 1.6, 0.25 + j * 0.34), (0.01, 1.4, 0.02))
    return build_mb(mb, "ShoeLockers")


# ------------------------------------------------------------------ 운동장·교문·길
def stadium_ring(cx, cy, L, r0, r1, z, name, mat, segs=48):
    """트랙: 직선 길이 L, 안쪽 반지름 r0, 바깥 r1"""
    pts_in, pts_out = [], []
    for side in (0, 1):
        sx = 1 if side == 0 else -1
        for k in range(segs + 1):
            a = -math.pi / 2 + math.pi * k / segs
            if side == 1:
                a += math.pi
            ox = cx + (L / 2 if side == 0 else -L / 2)
            pts_in.append((ox + math.cos(a) * r0, cy + math.sin(a) * r0, z))
            pts_out.append((ox + math.cos(a) * r1, cy + math.sin(a) * r1, z))
    n = len(pts_in)
    verts = pts_in + pts_out
    faces = [(i, (i + 1) % n, n + (i + 1) % n, n + i) for i in range(n)]
    me = bpy.data.meshes.new(name)
    me.from_pydata(verts, [], faces)
    me.materials.append(mat)
    return link(bpy.data.objects.new(name, me))


def playground():
    out = []
    mb = MS.MB()
    mb.box("dirt", (0, -38.0, 0.0), (92.0, 56.0, 0.04))
    out.append(build_mb(mb, "Field"))
    out.append(stadium_ring(0, -38, 40, 15.0, 19.5, 0.035, "Track", M("track")))
    for r in (16.2, 17.4, 18.6):
        out.append(stadium_ring(0, -38, 40, r - 0.04, r + 0.04, 0.04, "TrackLine", M("line")))
    g = MS.MB()
    for sx in (-1, 1):                                                   # 축구 골대
        x = sx * 30.0
        for sy in (-1, 1):
            g.box("line", (x, -38 + sy * 3.66, 1.22), (0.12, 0.12, 2.44))
        g.box("line", (x, -38, 2.44), (0.12, 7.44, 0.12))
    # 앞 화단·보도
    g.box("concrete", (0, -7.0, 0.03), (8.0, 6.0, 0.06))
    for sx in (-1, 1):
        g.box("green", (sx * 18, -6.0, 0.25), (24.0, 2.2, 0.5))
    out.append(build_mb(g, "Goals"))
    # 담장 + 교문
    w = MS.MB()
    for sx in (-1, 1):
        w.box("brick", (sx * 27.0, GATE_Y, 0.5), (46.0, 0.4, 1.0))
        w.box("brick", (sx * 50.0, -30.0, 0.5), (0.4, 84.0, 1.0))
        w.box("brick", (sx * 4.5, GATE_Y, 2.1), (1.2, 1.2, 4.2))
        for k in range(23):
            w.box("fence", (sx * (5.5 + k * 2.0), GATE_Y, 1.6), (0.06, 0.06, 1.2))
        w.box("fence", (sx * 27.5, GATE_Y, 2.15), (44.0, 0.05, 0.05))
    out.append(build_mb(w, "Walls"))
    import story as ST
    t = ST.text_obj("꽃언덕 학교", 0.72, M("frame"), "GateName", extrude=0.02)
    t.rotation_euler = (math.pi / 2, 0, 0)
    t.location = (0, GATE_Y - 0.43, 3.65)          # 판 앞면(-0.375)보다 앞: 겹침 깜빡임 방지
    plate = MS.MB()
    plate.box("frame_d", (0, GATE_Y - 0.3, 3.65), (7.6, 0.15, 1.15))   # 글씨(약 4m)보다 넉넉하게
    out.append(build_mb(plate, "GatePlate"))
    out.append(t)
    return out


def road():
    """교문에서 주택가까지 내려가는 길 + 동서 주택가 길 (지형을 따라)"""
    out = []
    for name, pts, w, mat in (("Road", [(0, y) for y in np.arange(GATE_Y - 1, STREET_Y - 4, -2.0)], 7.0, "asphalt"),):
        verts, faces = [], []
        for i, (x, y) in enumerate(pts):
            z = float(H(x, y)) + 0.05
            verts += [(x - w / 2, y, z), (x + w / 2, y, z)]
            if i:
                faces.append((2 * i - 2, 2 * i - 1, 2 * i + 1, 2 * i))
        me = bpy.data.meshes.new(name)
        me.from_pydata(verts, [], faces)
        uv = me.uv_layers.new()
        for poly in me.polygons:
            for li in poly.loop_indices:
                v = me.vertices[me.loops[li].vertex_index].co
                uv.data[li].uv = (v.x / 4, v.y / 4)
        me.materials.append(M(mat))
        out.append(link(bpy.data.objects.new(name, me)))
    z = float(H(0, STREET_Y)) + 0.05
    s = MS.MB()
    s.box("asphalt", (0, STREET_Y, z - 0.05), (200.0, 8.0, 0.1))
    for sy in (-1, 1):
        s.box("concrete", (0, STREET_Y + sy * 5.0, z), (200.0, 2.0, 0.2))
    for k in range(-9, 10):                                             # 전봇대
        s.cyl("frame_d", (k * 11.0 + 3, STREET_Y + 5.6, z + 4.0), 0.14, 8.0, 10)
    out.append(build_mb(s, "Street"))
    return out


def house(c, yaw, body, roof_c, door_c, name, w=8.0, d=7.0, floors=2):
    """현대식 2층 집 (박공지붕) — 앞(문) = 로컬 +Y (yaw 로 돌림)"""
    z0 = float(H(c[0], c[1]))
    mb = MS.MB()
    R = MS.rotz(yaw)
    P = lambda x, y, z: tuple(Vector((c[0], c[1], z0)) + R @ Vector((x, y, z)))
    hgt = floors * 3.0
    mb.box("wall", P(0, 0, hgt / 2), (w, d, hgt), R)
    mb.box("door", P(-1.5, d / 2 + 0.02, 1.05), (1.0, 0.06, 2.1), R)
    mb.box("frame", P(-1.5, d / 2 + 0.03, 2.2), (1.2, 0.08, 0.1), R)
    for fl in range(floors):
        for wx in ((1.4, 3.0) if fl == 0 else (-2.2, 0.0, 2.2)):
            zc = fl * 3.0 + 1.6
            mb.box("glass_dark", P(wx, d / 2 + 0.02, zc), (1.3, 0.04, 1.1), R)
            mb.box("frame", P(wx, d / 2 + 0.04, zc - 0.6), (1.45, 0.12, 0.08), R)
            mb.box("frame", P(wx, d / 2 + 0.04, zc + 0.6), (1.45, 0.12, 0.08), R)
            mb.box("glass_dark", P(wx, -d / 2 - 0.02, zc), (1.3, 0.04, 1.1), R)
    # 박공 지붕 (용마루 = 로컬 x 방향)
    rz = hgt
    ov = 0.5
    a = [P(-w / 2 - ov, -d / 2 - ov, rz), P(w / 2 + ov, -d / 2 - ov, rz), P(w / 2 + ov, 0, rz + 2.4), P(-w / 2 - ov, 0, rz + 2.4)]
    b = [P(w / 2 + ov, d / 2 + ov, rz), P(-w / 2 - ov, d / 2 + ov, rz), P(-w / 2 - ov, 0, rz + 2.4), P(w / 2 + ov, 0, rz + 2.4)]
    mb.poly("roof", a)
    mb.poly("roof", b)
    for sx in (-1, 1):
        mb.poly("wall", [P(sx * w / 2, -d / 2, rz), P(sx * w / 2, d / 2, rz), P(sx * w / 2, 0, rz + 2.4)][:: -sx])
    # 대문·담
    mb.box("wallb", P(0, d / 2 + 2.6, 0.6), (w + 2.0, 0.25, 1.2), R)
    mb.box("door", P(-1.5, d / 2 + 2.62, 0.75), (1.4, 0.1, 1.5), R)
    mats = {"wall": pbr.flat_mat(f"{name}_wall", pbr.srgb(*body), 0.8), "roof": pbr.flat_mat(f"{name}_roof", pbr.srgb(*roof_c), 0.6),
            "door": pbr.flat_mat(f"{name}_door", pbr.srgb(*door_c), 0.5), "frame": M("frame"), "glass_dark": M("glass_dark"),
            "wallb": M("brick")}
    return mb.build(name, {k: mats[k] for k in mb.parts})


def town():
    # 길(y -150) 남쪽 집들은 북쪽(+Y)을 봄 = yaw 0, 북쪽 집들은 yaw pi
    out = [house(HOUSE_HARU, 0.0, (240, 238, 230), (60, 90, 140), (60, 110, 190), "House_Haru"),
           house(HOUSE_SEA, 0.0, (248, 232, 226), (150, 70, 70), (210, 90, 100), "House_Sea")]
    rng = random.Random(7)
    pal = [((236, 232, 220), (90, 90, 96)), ((226, 214, 196), (120, 70, 50)), ((214, 222, 228), (70, 80, 100)),
           ((244, 240, 234), (60, 64, 70)), ((232, 220, 210), (140, 90, 60))]
    for side in (-1, 1):
        for k in range(2, 9):
            x = side * (k * 12.0 - 4)
            for row, (y, yaw) in enumerate(((STREET_Y - 10.0, 0.0), (STREET_Y + 11.0, math.pi))):
                if row == 1 and abs(x) < 10:
                    continue
                body, roof_c = rng.choice(pal)
                out.append(house(Vector((x + rng.uniform(-1, 1), y)), yaw, body, roof_c, (110, 80, 60), f"House_{side}_{k}_{row}",
                                 w=rng.uniform(7, 9), d=rng.uniform(6, 8), floors=rng.choice((2, 2, 3))))
    # 길 따라 내려가는 비탈의 집들 (언덕 마을)
    for k in range(10):
        y = GATE_Y - 18 - k * 7.0
        for side in (-1, 1):
            x = side * rng.uniform(14, 24)
            body, roof_c = rng.choice(pal)
            out.append(house(Vector((x, y)), -side * math.pi / 2, body, roof_c, (110, 80, 60), f"House_slope_{side}_{k}",
                             w=rng.uniform(7, 9), d=rng.uniform(6, 8), floors=2))
    return out


# ------------------------------------------------------------------ 벚꽃
def _tree_mesh(seed, name):
    rng = random.Random(seed)
    mb = MS.MB()
    h = rng.uniform(3.2, 4.2)
    mb.cyl("trunk", (0, 0, h / 2), 0.22, h, 10, r2=0.15)
    ends = []
    for k in range(5):
        a = k * 2 * math.pi / 5 + rng.uniform(-0.3, 0.3)
        L = rng.uniform(1.6, 2.4)
        tilt = rng.uniform(0.6, 0.9)
        d = Vector((math.cos(a) * math.sin(tilt), math.sin(a) * math.sin(tilt), math.cos(tilt)))
        p0 = Vector((0, 0, h * rng.uniform(0.75, 0.95)))
        p1 = p0 + d * L
        mid = (p0 + p1) / 2
        q = d.to_track_quat("Z", "Y").to_matrix()
        vs = mb._p("trunk")[0]
        i0 = len(vs)
        mb.cyl("trunk", (0, 0, 0), 0.1, L, 8, r2=0.05)
        for i in range(i0, len(vs)):                      # 축 정렬 원기둥을 가지 방향으로 돌려 옮김
            vs[i] = tuple(mid + q @ Vector(vs[i]))
        ends.append(p1)
    trunk = mb.build(name + "_trunk", {"trunk": M("trunk")}, bevel=0.0)
    # 꽃 덩어리
    bm = bmesh.new()
    from mathutils import noise
    centers = ends + [Vector((0, 0, h + 0.8))] + [(ends[i] + ends[(i + 1) % len(ends)]) / 2 + Vector((0, 0, 0.5)) for i in range(len(ends))]
    for ci, p in enumerate(centers):
        for j in range(rng.randint(6, 9)):
            r = rng.uniform(0.42, 0.85)
            off = Vector((rng.uniform(-1.0, 1.0), rng.uniform(-1.0, 1.0), rng.uniform(-0.5, 0.5)))
            ret = bmesh.ops.create_icosphere(bm, subdivisions=3, radius=r)
            for v in ret["verts"]:
                n = v.co.normalized()
                q = v.co + p + off
                d = noise.noise(q * 2.2 + Vector((seed, ci, j))) * 0.35 + noise.noise(q * 6.0) * 0.12
                v.co = v.co * (1 + d) + p + off
    me = bpy.data.meshes.new(name + "_bloom")
    bm.to_mesh(me)
    bm.free()
    me.polygons.foreach_set("use_smooth", [True] * len(me.polygons))
    me.materials.append(M("blossom"))
    bloom = link(bpy.data.objects.new(name + "_bloom", me))
    return trunk, bloom


def cherry_trees():
    """변형 4종을 만들고 링크 복제로 심기 (메모리 절약)"""
    protos = [_tree_mesh(11 + k, f"CherryProto{k}") for k in range(4)]
    col = bpy.data.collections.new("Cherry")
    bpy.context.scene.collection.children.link(col)
    for tr, bl in protos:
        tr.hide_render = tr.hide_viewport = True
        bl.hide_render = bl.hide_viewport = True
    rng = random.Random(3)
    spots = []
    for y in np.arange(GATE_Y - 6, STREET_Y + 6, -9.0):                 # 등굣길 양쪽
        for sx in (-1, 1):
            spots.append((sx * 6.2 + rng.uniform(-0.4, 0.4), y + rng.uniform(-1, 1)))
    for x in np.arange(-46, 47, 8.0):                                   # 운동장 둘레 (교문 앞은 비움)
        if abs(x) < 9:
            continue
        spots.append((x + rng.uniform(-1, 1), GATE_Y + 3.0))
    for y in np.arange(-66, -8, 8.0):
        for sx in (-1, 1):
            spots.append((sx * 47.0, y + rng.uniform(-1, 1)))
    for x in (-24, -12, 12, 24):                                        # 본관 앞 화단
        spots.append((x, -6.5))
    for sx in (-1, 1):                                                  # 주택가
        for k in range(1, 8):
            spots.append((sx * (k * 12.0 + 2), STREET_Y + 6.5))
    for i, (x, y) in enumerate(spots):
        tr, bl = protos[i % 4]
        z = float(H(x, y))
        yaw = rng.uniform(0, 6.28)
        s = rng.uniform(0.9, 1.25)
        for src in (tr, bl):
            o = src.copy()
            o.hide_render = o.hide_viewport = False
            o.location = (x, y, z)
            o.rotation_euler = (0, 0, yaw)
            o.scale = (s, s, s)
            o.name = f"Cherry_{i}_{'t' if src is tr else 'b'}"
            col.objects.link(o)
    return spots


def petals(center, size=(30, 30, 12), n=2500, name="Petals", speed=0.9, seed=5):
    """흩날리는 꽃잎: 점 -> 작은 분홍 판 인스턴스, 시간에 따라 천천히 떨어지며 옆으로 흔들림 (GN)"""
    rng = np.random.default_rng(seed)
    P = (rng.uniform(-0.5, 0.5, (n, 3)) * np.array(size)) + np.array(center)
    me = bpy.data.meshes.new(name)
    me.from_pydata([tuple(p) for p in P], [], [])
    ob = link(bpy.data.objects.new(name, me))
    pm = MS.MB()
    pm.box("p", (0, 0, 0), (0.045, 0.035, 0.002))
    pmat = pbr.flat_mat("Petal", pbr.srgb(255, 200, 215), 0.5)
    pmat.node_tree.nodes["Principled BSDF"].inputs["Subsurface Weight"].default_value = 0.3
    pob = pm.build(name + "_petal", {"p": pmat})
    pob.hide_render = pob.hide_viewport = True
    ng = bpy.data.node_groups.new(name + "_GN", "GeometryNodeTree")
    ng.interface.new_socket("Geometry", in_out="INPUT", socket_type="NodeSocketGeometry")
    ng.interface.new_socket("Geometry", in_out="OUTPUT", socket_type="NodeSocketGeometry")
    N, L = ng.nodes, ng.links
    gi, go = N.new("NodeGroupInput"), N.new("NodeGroupOutput")
    m2p = N.new("GeometryNodeMeshToPoints")
    sp = N.new("GeometryNodeSetPosition")
    pos = N.new("GeometryNodeInputPosition")
    tm = N.new("GeometryNodeInputSceneTime")
    idx = N.new("GeometryNodeInputIndex")
    rnd = N.new("FunctionNodeRandomValue"); rnd.data_type = "FLOAT"
    L.new(idx.outputs[0], rnd.inputs["ID"])

    def math_(op, a, b):
        m = N.new("ShaderNodeMath"); m.operation = op
        for i, v in enumerate((a, b)):
            if isinstance(v, (int, float)):
                m.inputs[i].default_value = v
            else:
                L.new(v, m.inputs[i])
        return m.outputs[0]
    fall = math_("FLOORED_MODULO", math_("MULTIPLY_ADD", rnd.outputs[0], size[2]) if False else
                 math_("ADD", math_("MULTIPLY", rnd.outputs[0], size[2]), math_("MULTIPLY", tm.outputs["Seconds"], speed)), size[2])
    ph = math_("MULTIPLY", rnd.outputs[0], 40.0)
    sway = math_("MULTIPLY", math_("SINE", math_("ADD", math_("MULTIPLY", tm.outputs["Seconds"], 1.7), ph), 0), 0.6)
    drift = math_("MULTIPLY", tm.outputs["Seconds"], 0.5)
    cmb = N.new("ShaderNodeCombineXYZ")
    L.new(math_("ADD", sway, drift), cmb.inputs["X"])
    L.new(math_("MULTIPLY", fall, -1.0), cmb.inputs["Z"])
    va = N.new("ShaderNodeVectorMath"); va.operation = "ADD"
    L.new(pos.outputs[0], va.inputs[0]); L.new(cmb.outputs[0], va.inputs[1])
    rv = N.new("FunctionNodeRandomValue"); rv.data_type = "FLOAT_VECTOR"
    rv.inputs["Max"].default_value = (6.28, 6.28, 6.28)
    L.new(idx.outputs[0], rv.inputs["ID"])
    spin = N.new("ShaderNodeVectorMath"); spin.operation = "MULTIPLY_ADD"
    L.new(rv.outputs["Value"], spin.inputs[0])
    spin.inputs[1].default_value = (1.0, 1.0, 1.0)
    cm2 = N.new("ShaderNodeCombineXYZ")
    sec = math_("MULTIPLY", tm.outputs["Seconds"], 2.3)
    L.new(sec, cm2.inputs["X"]); L.new(sec, cm2.inputs["Y"])
    L.new(cm2.outputs[0], spin.inputs[2])
    oi = N.new("GeometryNodeObjectInfo"); oi.inputs["Object"].default_value = pob
    iop = N.new("GeometryNodeInstanceOnPoints")
    L.new(gi.outputs[0], m2p.inputs["Mesh"])
    L.new(m2p.outputs[0], sp.inputs["Geometry"])
    L.new(va.outputs[0], sp.inputs["Position"])
    L.new(sp.outputs[0], iop.inputs["Points"])
    L.new(oi.outputs["Geometry"], iop.inputs["Instance"])
    L.new(spin.outputs[0], iop.inputs["Rotation"])
    L.new(iop.outputs[0], go.inputs[0])
    ob.modifiers.new("GN", "NODES").node_group = ng
    ob.location.z += size[2] / 2
    return ob


# ------------------------------------------------------------------ 전체
def build(weather="sunny", petal_centers=()):
    """weather: sunny(아침 금빛) / day / rain(흐림+비)"""
    objs = []
    objs.append(ground())
    objs += main_building()
    objs.append(classroom(MAIN_BAY, MAIN_FLOOR, "Class_2_3"))
    proto = None
    for fl in range(NF):
        for bx in BAYS:
            if (bx, fl) == (MAIN_BAY, MAIN_FLOOR) or (fl == 0 and bx >= 0) or (bx, fl) == (MUSIC_BAY, MUSIC_FLOOR):
                continue
            if proto is None:
                proto = classroom(bx, fl, f"Class_{bx}_{fl}")
                proto_off = Vector((bx * BAY, 0, fl * FH))
                objs.append(proto)
            else:
                o = proto.copy()
                o.location = Vector((bx * BAY, 0, fl * FH)) - proto_off
                o.name = f"Class_{bx}_{fl}"
                link(o)
    objs.append(cafeteria())
    objs.append(music_room())
    objs.append(shoe_lockers())
    objs += playground()
    objs += road()
    objs += town()
    cherry_trees()
    for c in petal_centers:
        petals(c)
    if weather == "rain":
        look.world("kloofendal_overcast_puresky", 0.55)
        look.sun(55, 160, 0.6, (0.85, 0.9, 1.0), 8.0)
    elif weather == "day":
        look.world("qwantani_mid_morning_puresky", 1.0, rot_deg=40)
        look.sun(45, 150, 4.0, (1.0, 0.95, 0.88))
    else:
        look.world("qwantani_sunrise_puresky", 1.0, rot_deg=10)
        look.sun(28, 120, 4.5, (1.0, 0.82, 0.62))
    return objs
