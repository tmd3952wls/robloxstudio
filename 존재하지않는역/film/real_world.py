"""존재하지 않는 역 — 실사풍 업그레이드 (2026-12-03 사용자: "영화같은 실사화 배경")
- hdri_world(): 실제 사진 하늘(Poly Haven HDRI)을 배경으로 보이게 + 사진 속 태양 위치를 찾아 태양 조명을 정확히 맞춤
- sunflower_real(): 실사 해바라기 (휘어진 줄기, 하트 잎+잎맥, 휘고 꼬인 꽃잎 2겹, 피보나치 씨앗 무늬)
- cumulus(): 부피 적운 (공 여러 개 + 노이즈 밀도) -> 구름 바다
"""
import math
import random

import bpy
import numpy as np
from mathutils import Vector, Matrix

import train_world as TW
from train_world import MS, pbr, link, R_
import assets


# ------------------------------------------------------------------ 실사 하늘 + 태양 정렬
def hdri_sun_dir(hdri, rot_deg=0.0):
    """HDRI 에서 가장 밝은 곳(태양) 방향 -> 월드 (방위각 도, 높이 도). 블렌더 equirect: u=atan2(y,-x)/2pi+0.5"""
    img = bpy.data.images.load(assets.path(hdri, "hdr"), check_existing=True)
    w, h = img.size
    px = np.empty(w * h * 4, np.float32)
    img.pixels.foreach_get(px)
    lum = px.reshape(h, w, 4)[..., :3].sum(-1)
    j, i = np.unravel_index(np.argmax(lum), lum.shape)
    u, v = (i + 0.5) / w, (j + 0.5) / h
    a = (u - 0.5) * 2 * math.pi
    el = (v - 0.5) * math.pi
    d = Vector((math.cos(a) * math.cos(el), -math.sin(a) * math.cos(el), math.sin(el)))      # 2026-12-03 실측: 반대 방향이 해였음
    d = Matrix.Rotation(-R_(rot_deg), 3, "Z") @ d          # 매핑 회전 되돌림
    return math.degrees(math.atan2(d.y, d.x)), math.degrees(math.asin(max(-1, min(1, d.z))))


def hdri_world(hdri, strength=1.0, rot_deg=0.0, sun_energy=4.0, sun_color=(1.0, 0.75, 0.5), sun_angle=1.0, bg_strength=None):
    """HDRI 를 조명+배경으로. bg_strength 를 주면 카메라에 보이는 하늘 밝기만 따로 (Light Path)"""
    sc = bpy.context.scene
    w = bpy.data.worlds.new("RealSky")
    sc.world = w
    w.use_nodes = True
    nt = w.node_tree
    N, L = nt.nodes, nt.links
    for n in list(N):
        N.remove(n)
    out = N.new("ShaderNodeOutputWorld")
    env = N.new("ShaderNodeTexEnvironment")
    env.image = bpy.data.images.load(assets.path(hdri, "hdr"), check_existing=True)
    tc = N.new("ShaderNodeTexCoord")
    mp = N.new("ShaderNodeMapping")
    mp.inputs["Rotation"].default_value = (0, 0, R_(rot_deg))
    L.new(tc.outputs["Generated"], mp.inputs["Vector"])
    L.new(mp.outputs[0], env.inputs["Vector"])
    bg = N.new("ShaderNodeBackground")
    bg.inputs["Strength"].default_value = strength
    L.new(env.outputs["Color"], bg.inputs["Color"])
    if bg_strength is not None:
        bg2 = N.new("ShaderNodeBackground")
        bg2.inputs["Strength"].default_value = bg_strength
        L.new(env.outputs["Color"], bg2.inputs["Color"])
        lp = N.new("ShaderNodeLightPath")
        mx = N.new("ShaderNodeMixShader")
        L.new(lp.outputs["Is Camera Ray"], mx.inputs[0])
        L.new(bg.outputs[0], mx.inputs[1])
        L.new(bg2.outputs[0], mx.inputs[2])
        L.new(mx.outputs[0], out.inputs["Surface"])
    else:
        L.new(bg.outputs[0], out.inputs["Surface"])
    az, el = hdri_sun_dir(hdri, rot_deg)
    sun = None
    if sun_energy:
        ld = bpy.data.lights.new("Sun", "SUN")
        ld.energy, ld.color, ld.angle = sun_energy, sun_color, R_(sun_angle)
        sun = bpy.data.objects.new("Sun", ld)
        link(sun)
        d = Vector((math.cos(R_(el)) * math.cos(R_(az)), math.cos(R_(el)) * math.sin(R_(az)), math.sin(R_(el))))
        sun.rotation_euler = (-d).to_track_quat("-Z", "Y").to_euler()
    return dict(world=w, sun=sun, sun_az=az, sun_el=el)


# ------------------------------------------------------------------ 실사 해바라기
def _mat_petal():
    m = bpy.data.materials.get("SfPetalR")
    if m:
        return m
    m = pbr.new_mat("SfPetalR")
    nt = m.node_tree
    N, L = nt.nodes, nt.links
    bs = N["Principled BSDF"]
    tc = N.new("ShaderNodeTexCoord")
    sep = N.new("ShaderNodeSeparateXYZ")
    L.new(tc.outputs["UV"], sep.inputs[0])
    cr = N.new("ShaderNodeValToRGB")                      # 꽃잎 뿌리 주황 -> 끝 노랑
    cr.color_ramp.elements[0].color = (0.75, 0.28, 0.02, 1)
    cr.color_ramp.elements[1].position, cr.color_ramp.elements[1].color = 0.45, (1.0, 0.62, 0.03, 1)
    L.new(sep.outputs[1], cr.inputs["Fac"])
    wv = N.new("ShaderNodeTexWave")                       # 꽃잎 세로 결
    wv.inputs["Scale"].default_value = 40
    wv.inputs["Distortion"].default_value = 2
    wv.bands_direction = "X"
    L.new(tc.outputs["UV"], wv.inputs["Vector"])
    mx = N.new("ShaderNodeMix")
    mx.data_type, mx.blend_type = "RGBA", "MULTIPLY"
    mx.inputs[0].default_value = 0.18
    L.new(cr.outputs["Color"], mx.inputs[6])
    L.new(wv.outputs["Color"], mx.inputs[7])
    L.new(mx.outputs[2], bs.inputs["Base Color"])
    bs.inputs["Roughness"].default_value = 0.55
    bs.inputs["Subsurface Weight"].default_value = 0.35
    bs.inputs["Subsurface Radius"].default_value = (1.0, 0.6, 0.1)
    bs.inputs["Transmission Weight"].default_value = 0.0
    bp = N.new("ShaderNodeBump")
    bp.inputs["Strength"].default_value = 0.15
    L.new(wv.outputs["Fac"], bp.inputs["Height"])
    L.new(bp.outputs[0], bs.inputs["Normal"])
    m.use_backface_culling = False
    return m


def _mat_disk():
    m = bpy.data.materials.get("SfDiskR")
    if m:
        return m
    m = pbr.new_mat("SfDiskR")
    nt = m.node_tree
    N, L = nt.nodes, nt.links
    bs = N["Principled BSDF"]
    tc = N.new("ShaderNodeTexCoord")
    vor = N.new("ShaderNodeTexVoronoi")                   # 씨앗 알갱이
    vor.inputs["Scale"].default_value = 160
    L.new(tc.outputs["Object"], vor.inputs["Vector"])
    cr = N.new("ShaderNodeValToRGB")
    cr.color_ramp.elements[0].color = (0.02, 0.012, 0.006, 1)
    cr.color_ramp.elements[1].position, cr.color_ramp.elements[1].color = 0.5, (0.16, 0.08, 0.03, 1)
    L.new(vor.outputs["Distance"], cr.inputs["Fac"])
    # 가운데는 초록빛 (덜 익은 꽃술)
    gr = N.new("ShaderNodeTexGradient")
    gr.gradient_type = "SPHERICAL"
    mp = N.new("ShaderNodeMapping")
    mp.inputs["Scale"].default_value = (7, 7, 7)
    L.new(tc.outputs["Object"], mp.inputs["Vector"])
    L.new(mp.outputs[0], gr.inputs["Vector"])
    mx = N.new("ShaderNodeMix")
    mx.data_type = "RGBA"
    L.new(gr.outputs["Fac"], mx.inputs[0])
    L.new(cr.outputs["Color"], mx.inputs[6])
    mx.inputs[7].default_value = (0.12, 0.13, 0.03, 1)
    L.new(mx.outputs[2], bs.inputs["Base Color"])
    bs.inputs["Roughness"].default_value = 0.8
    bp = N.new("ShaderNodeBump")
    bp.inputs["Strength"].default_value = 0.6
    L.new(vor.outputs["Distance"], bp.inputs["Height"])
    L.new(bp.outputs[0], bs.inputs["Normal"])
    return m


def _mat_leaf(name="SfLeafR", base=(0.07, 0.2, 0.03)):
    m = bpy.data.materials.get(name)
    if m:
        return m
    m = pbr.new_mat(name)
    nt = m.node_tree
    N, L = nt.nodes, nt.links
    bs = N["Principled BSDF"]
    tc = N.new("ShaderNodeTexCoord")
    vor = N.new("ShaderNodeTexVoronoi")                   # 잎맥 그물
    vor.feature = "DISTANCE_TO_EDGE"
    vor.inputs["Scale"].default_value = 9
    L.new(tc.outputs["UV"], vor.inputs["Vector"])
    nz = N.new("ShaderNodeTexNoise")
    nz.inputs["Scale"].default_value = 6
    L.new(tc.outputs["UV"], nz.inputs["Vector"])
    cr = N.new("ShaderNodeValToRGB")
    cr.color_ramp.elements[0].color = tuple(c * 1.8 for c in base) + (1,)
    cr.color_ramp.elements[1].position, cr.color_ramp.elements[1].color = 0.06, tuple(base) + (1,)
    L.new(vor.outputs["Distance"], cr.inputs["Fac"])
    mx = N.new("ShaderNodeMix")
    mx.data_type, mx.blend_type = "RGBA", "MULTIPLY"
    mx.inputs[0].default_value = 0.35
    L.new(cr.outputs["Color"], mx.inputs[6])
    L.new(nz.outputs["Color"], mx.inputs[7])
    L.new(mx.outputs[2], bs.inputs["Base Color"])
    bs.inputs["Roughness"].default_value = 0.6
    bs.inputs["Subsurface Weight"].default_value = 0.25
    bs.inputs["Subsurface Radius"].default_value = (0.3, 1.0, 0.1)
    bp = N.new("ShaderNodeBump")
    bp.inputs["Strength"].default_value = 0.3
    bp.invert = True
    L.new(vor.outputs["Distance"], bp.inputs["Height"])
    L.new(bp.outputs[0], bs.inputs["Normal"])
    m.use_backface_culling = False
    return m


def _strip(mb, mat, pts_l, pts_r, v_len=True):
    """왼쪽/오른쪽 가장자리 점 목록으로 띠 면 (UV: x 0..1 가로, y 0..1 길이)"""
    n = len(pts_l)
    for k in range(n - 1):
        mb.poly(mat, [pts_l[k], pts_r[k], pts_r[k + 1], pts_l[k + 1]],
                [(0, k / (n - 1)), (1, k / (n - 1)), (1, (k + 1) / (n - 1)), (0, (k + 1) / (n - 1))])


def sunflower_real(name="SunflowerR", seed=0, height=1.8, head_r=0.13):
    """실사풍 해바라기 하나 (원점=뿌리, 머리는 -y 쪽을 보며 살짝 숙임)"""
    rnd = random.Random(seed)
    mb = MS.MB()
    mats = {"p": _mat_petal(), "d": _mat_disk(), "l": _mat_leaf(), "s": _mat_leaf("SfStemR", (0.1, 0.22, 0.04)),
            "b": _mat_leaf("SfBractR", (0.06, 0.16, 0.03))}
    # 줄기: 위로 갈수록 -y 로 휘는 곡선
    segs = 10
    bend = rnd.uniform(0.12, 0.22)
    pts = [Vector((rnd.uniform(-0.02, 0.02) * k, -bend * (k / segs) ** 2.2, height * k / segs)) for k in range(segs + 1)]
    for k in range(segs):
        a, b = pts[k], pts[k + 1]
        r0, r1 = 0.016 - 0.005 * k / segs, 0.016 - 0.005 * (k + 1) / segs
        c = (a + b) / 2
        dv = b - a
        Rm = Vector((0, 0, 1)).rotation_difference(dv.normalized()).to_matrix()
        ring0 = [a + Rm @ Vector((math.cos(t) * r0, math.sin(t) * r0, 0)) for t in [2 * math.pi * i / 8 for i in range(8)]]
        ring1 = [b + Rm @ Vector((math.cos(t) * r1, math.sin(t) * r1, 0)) for t in [2 * math.pi * i / 8 for i in range(8)]]
        for i in range(8):
            j = (i + 1) % 8
            mb.poly("s", [tuple(ring0[i]), tuple(ring0[j]), tuple(ring1[j]), tuple(ring1[i])],
                    [(i / 8, k / segs), ((i + 1) / 8, k / segs), ((i + 1) / 8, (k + 1) / segs), (i / 8, (k + 1) / segs)])
    # 잎: 하트 모양, 줄기에서 나와 아래로 처짐
    for k in range(7):
        z = height * (0.18 + 0.1 * k)
        if z > height * 0.85:
            break
        az = R_(k * 137.5 + rnd.uniform(-15, 15))
        L = rnd.uniform(0.22, 0.32) * (1.15 - 0.08 * k)
        base = Vector((0, -bend * (z / height) ** 2.2, z))
        dirv = Vector((math.cos(az), math.sin(az), 0))
        side = Vector((-dirv.y, dirv.x, 0))
        nseg = 6
        left, right = [], []
        for s in range(nseg + 1):
            u = s / nseg
            wdt = L * 0.42 * math.sin(math.pi * min(1, u * 1.15)) * (1 - 0.35 * u)
            droop = -L * 0.55 * u * u
            p = base + dirv * (L * u + 0.03) + Vector((0, 0, droop + 0.06 * u))
            left.append(tuple(p - side * wdt + Vector((0, 0, wdt * 0.25))))
            right.append(tuple(p + side * wdt + Vector((0, 0, wdt * 0.25))))
        _strip(mb, "l", left, right)
    # 머리
    top = pts[-1]
    tilt = R_(rnd.uniform(15, 35))                         # 숙임 (앞 -y 로)
    Rh = Matrix.Rotation(-tilt, 3, "X") @ Matrix.Rotation(R_(90), 3, "X")   # 꽃 앞면이 -y 쪽
    hc = top + Vector((0, -0.04, 0.03))
    def H(x, y, z):
        return tuple(hc + Rh @ Vector((x, y, z)))
    # 씨앗 원반 (볼록) + 뒷면 꽃받침 (초록 접시)
    ring_n = 28
    for rr in range(6):
        r0, r1 = head_r * rr / 6, head_r * (rr + 1) / 6
        z0, z1 = 0.025 * (1 - (rr / 6) ** 2), 0.025 * (1 - ((rr + 1) / 6) ** 2)
        for i in range(ring_n):
            t0, t1 = 2 * math.pi * i / ring_n, 2 * math.pi * (i + 1) / ring_n
            mb.poly("d", [H(r0 * math.cos(t0), r0 * math.sin(t0), z0), H(r1 * math.cos(t0), r1 * math.sin(t0), z1),
                          H(r1 * math.cos(t1), r1 * math.sin(t1), z1), H(r0 * math.cos(t1), r0 * math.sin(t1), z0)])
    for i in range(ring_n):
        t0, t1 = 2 * math.pi * i / ring_n, 2 * math.pi * (i + 1) / ring_n
        rb = head_r * 1.02
        mb.poly("b", [H(rb * math.cos(t0), rb * math.sin(t0), 0), H(0.03 * math.cos(t0), 0.03 * math.sin(t0), -0.06),
                      H(0.03 * math.cos(t1), 0.03 * math.sin(t1), -0.06), H(rb * math.cos(t1), rb * math.sin(t1), 0)])
    # 꽃잎 2겹: 길쭉하고 끝이 뾰족, 길이 방향으로 휘고 살짝 꼬임
    for ring, (n, ln, off, lift) in enumerate(((21, 0.11, 0.0, 0.012), (21, 0.1, math.pi / 21, 0.0))):
        for i in range(n):
            t = 2 * math.pi * i / n + off + rnd.uniform(-0.04, 0.04)
            L = ln * rnd.uniform(0.85, 1.15)
            curl = rnd.uniform(-0.25, 0.35)
            twist = rnd.uniform(-0.4, 0.4)
            radial = Vector((math.cos(t), math.sin(t), 0))
            tang = Vector((-math.sin(t), math.cos(t), 0))
            left, right = [], []
            ns = 5
            for s in range(ns + 1):
                u = s / ns
                wdt = 0.022 * math.sin(math.pi * (0.15 + 0.85 * u)) * (1.0 - 0.6 * u ** 3)
                p = radial * (head_r * 0.92 + L * u) + Vector((0, 0, lift + curl * L * u * u))
                tw = Matrix.Rotation(twist * u, 3, radial)
                left.append(H(*(p - tw @ tang * wdt)))
                right.append(H(*(p + tw @ tang * wdt)))
            _strip(mb, "p", left, right)
    ob = mb.build(name, mats)
    for p in ob.data.polygons:
        p.use_smooth = True
    return ob


def sunflower_protos(n=4, seed=10):
    col = bpy.data.collections.new("SunflowerProtos")
    bpy.context.scene.collection.children.link(col)
    obs = []
    for k in range(n):
        ob = sunflower_real(f"SunflowerR{k}", seed + k, height=random.Random(seed + k).uniform(1.6, 2.1))
        bpy.context.scene.collection.objects.unlink(ob)
        col.objects.link(ob)
        obs.append(ob)
    col.hide_render = False
    lc = bpy.context.view_layer.layer_collection.children[col.name]
    lc.exclude = True                 # 원본은 렌더에서 제외, 인스턴스만
    return col


def scatter_collection(ground, col, density, scale=(0.9, 1.15), name="ScatterC", seed=0, yaw_jitter=30.0, face_yaw=0.0, mask_fn=None):
    """컬렉션 안 물체 중 하나를 랜덤으로 골라 흩뿌림 (Pick Instance)"""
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
    dist.inputs["Distance Min"].default_value = 0.32
    dist.inputs["Seed"].default_value = seed
    ci = N.new("GeometryNodeCollectionInfo")
    ci.inputs["Collection"].default_value = col
    ci.inputs["Separate Children"].default_value = True
    ci.inputs["Reset Children"].default_value = True
    inst = N.new("GeometryNodeInstanceOnPoints")
    inst.inputs["Pick Instance"].default_value = True
    ri = N.new("FunctionNodeRandomValue")
    ri.data_type = "INT"
    ri.inputs[0].default_value, ri.inputs[1].default_value = 0, 99
    rv = N.new("FunctionNodeRandomValue")
    rv.data_type = "FLOAT"
    rv.inputs["Min"].default_value, rv.inputs["Max"].default_value = scale
    rr = N.new("FunctionNodeRandomValue")
    rr.data_type = "FLOAT_VECTOR"
    rr.inputs["Min"].default_value = (R_(-5), R_(-5), R_(face_yaw - yaw_jitter))
    rr.inputs["Max"].default_value = (R_(5), R_(5), R_(face_yaw + yaw_jitter))
    e2r = N.new("FunctionNodeEulerToRotation")
    L.new(rr.outputs["Value"], e2r.inputs[0])
    pts_out = dist.outputs["Points"]
    if mask_fn is not None:
        dg = N.new("GeometryNodeDeleteGeometry")
        dg.domain = "POINT"
        inv = N.new("FunctionNodeBooleanMath")
        inv.operation = "NOT"
        L.new(mask_fn(N, L), inv.inputs[0])
        L.new(inv.outputs[0], dg.inputs["Selection"])
        L.new(pts_out, dg.inputs["Geometry"])
        pts_out = dg.outputs[0]
    L.new(gi.outputs[0], dist.inputs["Mesh"])
    L.new(pts_out, inst.inputs["Points"])
    L.new(ci.outputs[0], inst.inputs["Instance"])
    L.new(ri.outputs[0], inst.inputs["Instance Index"])
    L.new(rv.outputs["Value"], inst.inputs["Scale"])
    L.new(e2r.outputs[0], inst.inputs["Rotation"])
    join = N.new("GeometryNodeJoinGeometry")
    L.new(gi.outputs[0], join.inputs[0])
    L.new(inst.outputs[0], join.inputs[0])
    L.new(join.outputs[0], go.inputs[0])
    return md


def sunflower_field_real(center=(0, 0), size=(160, 160), track_clear=2.6, clearing=((6.5, 8.5), 3.0), density=2.2, face_yaw=0.0, extra_clear=()):
    soil = TW.T("SfSoil", "leafy_grass", 1.5, tint=(0.62, 0.66, 0.4))
    g = TW.ground_plane("SfGroundR", size, soil, z=-0.02, center=center)
    col = sunflower_protos(5)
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
        res = mn.outputs[0]
        for (ex, ey), er in extra_clear:                 # 카메라 자리 등 추가로 비울 곳
            d2 = N.new("ShaderNodeVectorMath")
            d2.operation = "DISTANCE"
            d2.inputs[1].default_value = (ex, ey, 0)
            L.new(pos.outputs[0], d2.inputs[0])
            g3 = N.new("ShaderNodeMath")
            g3.operation = "GREATER_THAN"
            g3.inputs[1].default_value = er
            L.new(d2.outputs["Value"], g3.inputs[0])
            m2 = N.new("ShaderNodeMath")
            m2.operation = "MINIMUM"
            L.new(res, m2.inputs[0])
            L.new(g3.outputs[0], m2.inputs[1])
            res = m2.outputs[0]
        return res
    scatter_collection(g, col, density, (0.88, 1.12), "SfScatterR", seed=3, face_yaw=face_yaw, mask_fn=mask)
    # 빈터 바닥 풀 (모델)
    return dict(ground=g, col=col)


# ------------------------------------------------------------------ 부피 적운 (구름 바다)
def cumulus_mat(name="Cumulus", density=6.0, color=(1, 1, 1)):
    m = bpy.data.materials.get(name)
    if m:
        return m
    m = bpy.data.materials.new(name)
    m.use_nodes = True
    nt = m.node_tree
    N, L = nt.nodes, nt.links
    for n in list(N):
        N.remove(n)
    out = N.new("ShaderNodeOutputMaterial")
    vol = N.new("ShaderNodeVolumePrincipled")
    vol.inputs["Color"].default_value = tuple(color) + (1,)
    vol.inputs["Anisotropy"].default_value = 0.4
    tc = N.new("ShaderNodeTexCoord")
    # 물체 중심에서 거리 (공 모양 감쇠) - 노이즈 (울퉁불퉁 가장자리)
    ln = N.new("ShaderNodeVectorMath")
    ln.operation = "LENGTH"
    L.new(tc.outputs["Object"], ln.inputs[0])
    nz = N.new("ShaderNodeTexNoise")
    nz.inputs["Scale"].default_value = 2.2
    nz.inputs["Detail"].default_value = 10
    nz.inputs["Roughness"].default_value = 0.6
    L.new(tc.outputs["Object"], nz.inputs["Vector"])
    nm = N.new("ShaderNodeMath")
    nm.operation = "MULTIPLY_ADD"
    nm.inputs[1].default_value = 0.55
    nm.inputs[2].default_value = 0.0
    L.new(nz.outputs["Fac"], nm.inputs[0])
    sub = N.new("ShaderNodeMath")
    sub.operation = "SUBTRACT"
    L.new(nm.outputs[0], sub.inputs[0])
    L.new(ln.outputs["Value"], sub.inputs[1])
    mr = N.new("ShaderNodeMapRange")
    mr.inputs["From Min"].default_value = -0.72
    mr.inputs["From Max"].default_value = -0.42
    mr.inputs["To Min"].default_value = 0.0
    mr.inputs["To Max"].default_value = density
    L.new(sub.outputs[0], mr.inputs["Value"])
    L.new(mr.outputs[0], vol.inputs["Density"])
    L.new(vol.outputs[0], out.inputs["Volume"])
    return m


def cumulus_field(center=(0, 0), size=(900, 900), z=-14.0, n=380, r=(10, 32), clear_y=6.0, seed=4, mat=None, deck=False):
    """큰 부피 공(반지름 r)을 평면 위에 랜덤 배치 -> 실사 구름 바다. 철로 바로 밑은 비움."""
    rnd = random.Random(seed)
    mat = mat or cumulus_mat()
    me = bpy.data.meshes.new("CumProto")
    import bmesh
    bm = bmesh.new()
    bmesh.ops.create_cube(bm, size=2.0)
    bm.to_mesh(me)
    bm.free()
    me.materials.append(mat)
    obs = []
    for i in range(n):
        x = center[0] + rnd.uniform(-0.5, 0.5) * size[0]
        y = center[1] + rnd.uniform(-0.5, 0.5) * size[1]
        if abs(y) < clear_y:
            y = math.copysign(clear_y + rnd.uniform(0, 6), y if y else 1)
        rr = rnd.uniform(*r)
        ob = bpy.data.objects.new(f"Cum{i}", me)
        ob.location = (x, y, z + rnd.uniform(-3, 4))
        ob.scale = (rr * rnd.uniform(1.0, 1.6), rr * rnd.uniform(1.0, 1.6), rr * rnd.uniform(0.55, 0.8))
        ob.rotation_euler = (0, 0, rnd.uniform(0, math.pi))
        link(ob)
        obs.append(ob)
    # 아래 바닥층: 납작한 큰 부피 구름 (빈틈으로 흰 바닥이 안 보이게)
    if not deck:
        TW.ground_plane("CloudFloor", (size[0] * 1.5, size[1] * 1.5), TW.M("CloudFloorM", (230, 222, 226), 0.9), z=z - 10)
        return obs
    deck = bpy.data.objects.new("CloudDeck", me)
    deck.location = (center[0], center[1], z - r[1] * 0.35)
    deck.scale = (size[0] * 0.75, size[1] * 0.75, r[1] * 0.9)
    link(deck)
    obs.append(deck)
    return obs
