"""침대 밑 괴물 v2 (바탕화면 MONSTER.png 참고): 회색 주름 피부, 앙상한 몸, 튀어나온 흰 눈, 귀까지 찢어진 이빨 미소,
아주 긴 팔·갈고리 손가락, 검은 연기. 하루(약 1.75m)의 2배 덩치 — 똑바로 서면 약 3.5m.
make_monster(name, loc, yaw, scale) -> Monster (관절 피벗: hip, spine, chest, neck, head, jaw, sh[±1], el[±1], wr[±1], fingers[±1][i], th[±1], kn[±1])
관절은 모두 Empty 피벗이고 메시는 피벗 아래 로컬 좌표로 붙어 있어서 rotation_euler 만 바꾸면 자세가 바뀐다.
"""
import math
import random

import bpy
from mathutils import Vector, Matrix, Euler


# ------------------------------------------------------------------ 재질
def _bsdf(m):
    return m.node_tree.nodes["Principled BSDF"]


def _cs(node, name, out=False):
    """Mix(RGBA) 노드의 색상 소켓 (같은 이름의 float/vector 소켓과 구분)"""
    socks = node.outputs if out else node.inputs
    for sk in socks:
        if sk.name == name and sk.type == "RGBA" and sk.enabled:
            return sk
    return socks[name]


def _skin(name, rgb=(64, 68, 64), ribs=False, wrinkle=1.0):
    m = bpy.data.materials.get(name)
    if m:
        return m
    m = bpy.data.materials.new(name)
    m.use_nodes = True
    nt = m.node_tree
    b = _bsdf(m)
    tc = nt.nodes.new("ShaderNodeTexCoord")
    # 얼룩진 색 (진한 곳/밝은 곳)
    nz = nt.nodes.new("ShaderNodeTexNoise")
    nz.inputs["Scale"].default_value = 6.0
    nz.inputs["Detail"].default_value = 6.0
    nt.links.new(tc.outputs["Object"], nz.inputs["Vector"])
    cr = nt.nodes.new("ShaderNodeValToRGB")
    cr.color_ramp.elements[0].position = 0.35
    cr.color_ramp.elements[0].color = (*(c / 255 * 0.45 for c in rgb), 1)
    cr.color_ramp.elements[1].position = 0.7
    cr.color_ramp.elements[1].color = (*(c / 255 for c in rgb), 1)
    nt.links.new(nz.outputs["Fac"], cr.inputs["Fac"])
    nt.links.new(cr.outputs["Color"], b.inputs["Base Color"])
    b.inputs["Roughness"].default_value = 0.5
    b.inputs["Subsurface Weight"].default_value = 0.12
    b.inputs["Subsurface Radius"].default_value = (0.4, 0.15, 0.1)
    b.inputs["Coat Weight"].default_value = 0.06           # 살짝 축축한 윤기
    # 주름: 보로노이 가장자리 + 노이즈 → 범프
    vo = nt.nodes.new("ShaderNodeTexVoronoi")
    vo.feature = "DISTANCE_TO_EDGE"
    vo.inputs["Scale"].default_value = 42.0
    nt.links.new(tc.outputs["Object"], vo.inputs["Vector"])
    nz2 = nt.nodes.new("ShaderNodeTexNoise")
    nz2.inputs["Scale"].default_value = 40.0
    nz2.inputs["Detail"].default_value = 8.0
    nt.links.new(tc.outputs["Object"], nz2.inputs["Vector"])
    add = nt.nodes.new("ShaderNodeMath")
    add.operation = "ADD"
    nt.links.new(vo.outputs["Distance"], add.inputs[0])
    mul = nt.nodes.new("ShaderNodeMath")
    mul.operation = "MULTIPLY"
    mul.inputs[1].default_value = 0.35
    nt.links.new(nz2.outputs["Fac"], mul.inputs[0])
    nt.links.new(mul.outputs[0], add.inputs[1])
    h = add.outputs[0]
    if ribs:                                                   # 갈비뼈: 가로 물결 무늬
        wv = nt.nodes.new("ShaderNodeTexWave")
        wv.wave_type = "BANDS"
        wv.bands_direction = "Z"
        wv.inputs["Scale"].default_value = 2.4
        wv.inputs["Distortion"].default_value = 1.5
        nt.links.new(tc.outputs["Object"], wv.inputs["Vector"])
        a2 = nt.nodes.new("ShaderNodeMath")
        a2.operation = "MULTIPLY_ADD"
        a2.inputs[1].default_value = 0.9
        nt.links.new(wv.outputs["Fac"], a2.inputs[0])
        nt.links.new(h, a2.inputs[2])
        h = a2.outputs[0]
    bp = nt.nodes.new("ShaderNodeBump")
    bp.inputs["Strength"].default_value = 0.22 * wrinkle
    bp.inputs["Distance"].default_value = 0.008
    nt.links.new(h, bp.inputs["Height"])
    nt.links.new(bp.outputs["Normal"], b.inputs["Normal"])
    return m


def _mat(name, rgb, rough=0.5, emit=None, emit_str=0.0, coat=0.0, sss=0.0):
    m = bpy.data.materials.get(name)
    if m:
        return m
    m = bpy.data.materials.new(name)
    m.use_nodes = True
    b = _bsdf(m)
    b.inputs["Base Color"].default_value = (*(c / 255 for c in rgb), 1)
    b.inputs["Roughness"].default_value = rough
    b.inputs["Coat Weight"].default_value = coat
    b.inputs["Subsurface Weight"].default_value = sss
    if emit:
        b.inputs["Emission Color"].default_value = (*(c / 255 for c in emit), 1)
        b.inputs["Emission Strength"].default_value = emit_str
    return m


# ------------------------------------------------------------------ 도형 도우미 (피벗 아래 로컬 좌표)
def _link(o, col):
    for c in list(o.users_collection):
        c.objects.unlink(o)
    col.objects.link(o)


def _piv(name, parent, loc, col):
    e = bpy.data.objects.new(name, None)
    col.objects.link(e)
    e.empty_display_size = 0.05
    e.parent = parent
    e.location = loc
    return e


def _ball(name, parent, loc, scale, mat, col, segs=32, rot=(0, 0, 0), subsurf=1):
    bpy.ops.mesh.primitive_uv_sphere_add(radius=1, location=(0, 0, 0), segments=segs, ring_count=segs // 2)
    o = bpy.context.active_object
    o.name = name
    o.scale = scale
    o.rotation_euler = rot
    bpy.ops.object.transform_apply(location=False, rotation=True, scale=True)
    o.data.materials.append(mat)
    bpy.ops.object.shade_smooth()
    if subsurf:
        o.modifiers.new("ss", "SUBSURF").levels = subsurf
    _link(o, col)
    o.parent = parent
    o.location = loc
    return o


def _limb(name, parent, length, r0, r1, mat, col, segs=20):
    """피벗에서 -z 방향으로 뻗은 원뿔대(둥근 끝). 뼈마디처럼 가운데가 살짝 가늘다"""
    bpy.ops.mesh.primitive_cone_add(radius1=r1, radius2=r0, depth=length, location=(0, 0, 0), vertices=segs)
    o = bpy.context.active_object
    o.name = name
    o.location = (0, 0, -length / 2)
    bpy.ops.object.transform_apply(location=True, rotation=False, scale=False)
    # 가운데 잘록하게: 루프 추가 대신 단순 변형 (정점 z 에 따라 반지름 축소)
    for v in o.data.vertices:
        u = -v.co.z / length                      # 0 (피벗) ~ 1 (끝)
        k = 1.0 - 0.18 * math.sin(math.pi * u)
        v.co.x *= k
        v.co.y *= k
    o.data.materials.append(mat)
    bpy.ops.object.shade_smooth()
    o.modifiers.new("ss", "SUBSURF").levels = 1
    _link(o, col)
    o.parent = parent
    return o


def _cone(name, parent, loc, r, depth, rot, mat, col, segs=10):
    bpy.ops.mesh.primitive_cone_add(radius1=r, radius2=r * 0.08, depth=depth, location=(0, 0, 0), vertices=segs)
    o = bpy.context.active_object
    o.name = name
    o.location = (0, 0, depth / 2)                # 뿌리를 원점에
    bpy.ops.object.transform_apply(location=True)
    o.data.materials.append(mat)
    bpy.ops.object.shade_smooth()
    _link(o, col)
    o.parent = parent
    o.location = loc
    o.rotation_euler = rot
    return o



def _porcelain(name, spots=()):
    """금 간 창백한 사람 얼굴 피부 (레퍼런스 MONSTER.png v2): 회백색 + 검은 금 + 볼·눈가 어두운 얼룩"""
    m = bpy.data.materials.get(name)
    if m:
        return m
    m = bpy.data.materials.new(name)
    m.use_nodes = True
    nt = m.node_tree
    b = _bsdf(m)
    tc = nt.nodes.new("ShaderNodeTexCoord")
    nz = nt.nodes.new("ShaderNodeTexNoise")
    nz.inputs["Scale"].default_value = 5.0
    nz.inputs["Detail"].default_value = 8.0
    nt.links.new(tc.outputs["Object"], nz.inputs["Vector"])
    cr = nt.nodes.new("ShaderNodeValToRGB")
    cr.color_ramp.elements[0].position = 0.3
    cr.color_ramp.elements[0].color = (0.33, 0.31, 0.28, 1)
    cr.color_ramp.elements[1].position = 0.68
    cr.color_ramp.elements[1].color = (0.72, 0.69, 0.63, 1)
    nt.links.new(nz.outputs["Fac"], cr.inputs["Fac"])
    # 금: 보로노이 가장자리(가는 선)를 검게
    vo = nt.nodes.new("ShaderNodeTexVoronoi")
    vo.feature = "DISTANCE_TO_EDGE"
    vo.inputs["Scale"].default_value = 4.5
    vo.inputs["Randomness"].default_value = 1.0
    nt.links.new(tc.outputs["Object"], vo.inputs["Vector"])
    ck = nt.nodes.new("ShaderNodeMapRange")
    ck.inputs["From Min"].default_value = 0.0
    ck.inputs["From Max"].default_value = 0.006
    nt.links.new(vo.outputs["Distance"], ck.inputs["Value"])
    mix = nt.nodes.new("ShaderNodeMix")
    mix.data_type = "RGBA"
    _cs(mix, "A").default_value = (0.05, 0.04, 0.035, 1)
    nt.links.new(ck.outputs["Result"], mix.inputs["Factor"])
    nt.links.new(cr.outputs["Color"], _cs(mix, "B"))
    col_out = _cs(mix, "Result", True)
    if spots:
        # 눈가·볼·입가가 부드럽게 꺼져 보이게: 정점 색 "shade"(밝기 배율)를 곱함 — shade_vertices() 로 칠함
        at = nt.nodes.new("ShaderNodeAttribute")
        at.attribute_name = "shade"
        mul = nt.nodes.new("ShaderNodeMix"); mul.data_type = "RGBA"; mul.blend_type = "MULTIPLY"
        mul.inputs["Factor"].default_value = 1.0
        nt.links.new(col_out, _cs(mul, "A"))
        nt.links.new(at.outputs["Color"], _cs(mul, "B"))
        col_out = _cs(mul, "Result", True)
    nt.links.new(col_out, b.inputs["Base Color"])
    b.inputs["Roughness"].default_value = 0.42
    b.inputs["Subsurface Weight"].default_value = 0.08
    b.inputs["Coat Weight"].default_value = 0.12
    nz2 = nt.nodes.new("ShaderNodeTexNoise")
    nz2.inputs["Scale"].default_value = 60.0
    nz2.inputs["Detail"].default_value = 6.0
    nt.links.new(tc.outputs["Object"], nz2.inputs["Vector"])
    add = nt.nodes.new("ShaderNodeMath")
    add.operation = "MULTIPLY_ADD"
    add.inputs[1].default_value = 0.15
    nt.links.new(nz2.outputs["Fac"], add.inputs[0])
    nt.links.new(ck.outputs["Result"], add.inputs[2])
    bp = nt.nodes.new("ShaderNodeBump")
    bp.inputs["Strength"].default_value = 0.5
    bp.inputs["Distance"].default_value = 0.006
    nt.links.new(add.outputs[0], bp.inputs["Height"])
    nt.links.new(bp.outputs["Normal"], b.inputs["Normal"])
    return m


def shade_vertices(o, spots):
    """spots: (cx, cz, rx, rz, 세기) — 물체 좌표 x,z 타원 거리로 정점을 어둡게 (부드러운 그림자)"""
    me = o.data
    ca = me.color_attributes.new("shade", "FLOAT_COLOR", "POINT")
    for v in me.vertices:
        dk = 0.0
        for (cx, cz, rx, rz, st) in spots:
            d = math.sqrt(((v.co.x - cx) / rx) ** 2 + ((v.co.z - cz) / rz) ** 2)
            u = min(1.0, max(0.0, (d - 0.35) / 0.65))
            u = u * u * (3 - 2 * u)
            dk = max(dk, st * (1 - u))
        k = 1.0 - dk
        ca.data[v.index].color = (k, k, k, 1.0)


def _void(name):
    """완전한 검정 (눈구멍·입 속) — 빛 반사 없음"""
    m = bpy.data.materials.get(name)
    if m:
        return m
    m = bpy.data.materials.new(name)
    m.use_nodes = True
    b = _bsdf(m)
    b.inputs["Base Color"].default_value = (0.0, 0.0, 0.0, 1)
    b.inputs["Roughness"].default_value = 1.0
    b.inputs["Specular IOR Level"].default_value = 0.0
    return m


def _hair_mat(name):
    m = bpy.data.materials.get(name)
    if m:
        return m
    m = bpy.data.materials.new(name)
    m.use_nodes = True
    nt = m.node_tree
    for n in list(nt.nodes):
        nt.nodes.remove(n)
    out = nt.nodes.new("ShaderNodeOutputMaterial")
    hb = nt.nodes.new("ShaderNodeBsdfHairPrincipled")
    hb.parametrization = "MELANIN"
    hb.inputs["Melanin"].default_value = 1.0
    hb.inputs["Melanin Redness"].default_value = 0.1
    hb.inputs["Roughness"].default_value = 0.55
    hb.inputs["Radial Roughness"].default_value = 0.6
    nt.links.new(hb.outputs[0], out.inputs["Surface"])
    return m


def _wild_hair(o, mat, face_test, count=420, length=1.0, seed=5):
    """헝클어진 긴 검은 머리 (밖으로 뻗고 끝이 꼬불꼬불), face_test(local co)->True 면 털 없음"""
    bpy.context.view_layer.objects.active = o
    vg = o.vertex_groups.new(name="hair")
    for v in o.data.vertices:
        vg.add([v.index], 0.0 if face_test(v.co) else 1.0, "REPLACE")
    o.data.materials.append(mat)
    ps = o.modifiers.new("hair", "PARTICLE_SYSTEM").particle_system
    st = ps.settings
    st.type = "HAIR"
    st.count = count
    st.use_advanced_hair = True
    st.normal_factor = 0.1 * length
    st.object_align_factor = (0, 0.2 * length, -0.24 * length)     # 뒤·아래로 넘겨 얼굴을 가리지 않게     # 아래·뒤로 늘어지게
    st.factor_random = 0.04
    st.material = len(o.data.materials)
    st.child_type = "INTERPOLATED"
    st.child_percent = 10
    st.rendered_child_count = 10
    st.child_length = 0.85
    st.child_length_threshold = 0.4
    st.clump_factor = 0.55
    st.clump_shape = -0.2
    st.roughness_1 = 0.06
    st.roughness_1_size = 1.5
    st.roughness_2 = 0.22
    st.roughness_2_size = 1.0
    st.roughness_endpoint = 0.12
    st.kink = "CURL"
    st.kink_amplitude = 0.07
    st.kink_frequency = 6.0
    st.kink_shape = 0.3
    st.root_radius = 1.0
    st.tip_radius = 0.1
    st.radius_scale = 0.007
    st.use_hair_bspline = True
    st.render_step = 5
    st.display_step = 3
    ps.seed = seed
    ps.vertex_group_density = "hair"
    o.modifiers["hair"].show_viewport = False      # 자세 계산(뷰포트 갱신) 때 머리카락 다시 계산 안 함 — 렌더에는 그대로 나옴
    return ps

# ------------------------------------------------------------------ 메타볼 (몸통·팔다리가 한 덩어리 피부로 녹아 붙음)
_FAM = {}
K = 1.74         # 메타볼 반지름 보정: 요소 반지름 1 -> 실제 보이는 반지름 0.575 (측정)


def _mel(fam, parent, col, mat, loc, kind, radius, size=(1, 1, 1), rot=(0, 0, 0), stiff=2.0):
    n = _FAM.get(fam, 0)
    _FAM[fam] = n + 1
    nm = fam if n == 0 else f"{fam}.{n:03d}"
    mb = bpy.data.metaballs.new(nm)
    mb.resolution = 0.06
    mb.render_resolution = 0.016
    mb.threshold = 0.6
    o = bpy.data.objects.new(nm, mb)
    col.objects.link(o)
    if n == 0:
        mb.materials.append(mat)
    e = mb.elements.new(type=kind)
    e.co = (0, 0, 0)
    e.radius = radius * K
    e.stiffness = stiff
    if kind == "ELLIPSOID":
        e.size_x, e.size_y, e.size_z = size
    elif kind == "CAPSULE":
        e.size_x = size[0]
    o.parent = parent
    o.location = loc
    o.rotation_euler = rot
    return o


def _mlimb(fam, parent, col, mat, length, r0, r1):
    """피벗에서 -z 로 뻗은 팔다리: 굵은 캡슐 + 가는 캡슐 (자연스럽게 가늘어짐)"""
    h = length * 0.27
    _mel(fam, parent, col, mat, (0, 0, -length * 0.28), "CAPSULE", r0, (h,), (0, math.pi / 2, 0))
    _mel(fam, parent, col, mat, (0, 0, -length * 0.72), "CAPSULE", r1, (h,), (0, math.pi / 2, 0))


class Monster:
    def __init__(self, name="Monster", loc=(0, 0, 0), yaw=0.0, scale=1.0, smoke=False, seed=3):
        rnd = random.Random(seed)
        col = bpy.data.collections.new(name)
        bpy.context.scene.collection.children.link(col)
        self.col, self.name = col, name
        skin = _skin(f"{name}_skin", (34, 28, 24))           # 2026-12-02 새 MONSTER.png: 거무튀튀한 갈색 피부
        torso = _skin(f"{name}_torso", (34, 28, 24), ribs=True)
        head_m = _skin(f"{name}_head", (70, 72, 68), wrinkle=1.3)
        eye_w = _mat(f"{name}_eyeW", (238, 236, 228), 0.12, coat=1.0, sss=0.2)
        iris = _mat(f"{name}_iris", (20, 16, 14), 0.1, coat=1.0)
        sock = _mat(f"{name}_socket", (22, 16, 17), 0.75)
        gum = _mat(f"{name}_gum", (80, 26, 30), 0.4, coat=0.6, sss=0.2)
        cav = _mat(f"{name}_mouth", (16, 4, 6), 0.8)
        tooth = _mat(f"{name}_tooth", (226, 214, 180), 0.3, coat=0.5)
        claw = _mat(f"{name}_claw", (60, 52, 40), 0.35, coat=0.6)
        self.mats = dict(skin=skin, torso=torso, head=head_m)

        root = bpy.data.objects.new(f"{name}_root", None)
        col.objects.link(root)
        self.root = root
        # 몸통 (서 있을 때 높이 기준, 약 3.5m)
        self.hip = _piv(f"{name}_hip", root, (0, 0, 1.62), col)
        FM = f"{name}MB"
        _mel(FM, self.hip, col, skin, (0, 0, 0.02), "ELLIPSOID", 0.3, (1, 0.62, 0.5))
        for sd in (-1, 1):                                       # 튀어나온 골반뼈
            _mel(FM, self.hip, col, skin, (sd * 0.2, -0.08, 0.14), "CAPSULE", 0.05, (0.12,), (0, 0, sd * 0.6))
        self.spine = _piv(f"{name}_spine", self.hip, (0, 0, 0.1), col)
        _mel(FM, self.spine, col, skin, (0, 0.05, 0.3), "ELLIPSOID", 0.25, (0.95, 0.75, 1.3))       # 움푹 꺼진 가는 허리
        self.chest = _piv(f"{name}_chest", self.spine, (0, 0, 0.55), col)
        _mel(FM, self.chest, col, skin, (0, 0.02, 0.36), "ELLIPSOID", 0.44, (0.95, 0.62, 0.95))
        # 갈비뼈 (가슴 앞 가로 줄기 — 피부 아래로 도드라짐)
        for i in range(6):                                       # 앙상하게 드러난 갈비뼈
            z = 0.06 + 0.095 * i
            w = 0.13 + 0.012 * i
            for sd in (-1, 1):
                _mel(FM, self.chest, col, skin, (sd * (w + 0.02), -0.19 + 0.006 * i, z), "CAPSULE", 0.034, (w,), (0, sd * 0.3, sd * 0.45))
        # 쇄골·어깨 뼈 돌출
        for sd in (-1, 1):
            _mel(FM, self.chest, col, skin, (sd * 0.22, -0.12, 0.7), "CAPSULE", 0.035, (0.14,), (0, sd * 0.25, 0))
            _mel(FM, self.chest, col, skin, (sd * 0.5, 0, 0.66), "ELLIPSOID", 0.11, (1, 0.95, 0.9))
        # 등뼈 마디 (구부정할 때 보임)
        for i in range(6):
            _mel(FM, self.chest if i > 2 else self.spine, col, skin, (0, 0.3 if i > 2 else 0.2, 0.13 * (i % 3) + 0.15), "ELLIPSOID", 0.05)
        # 목·머리
        self.neck = _piv(f"{name}_neck", self.chest, (0, -0.05, 0.74), col)
        _mel(FM, self.neck, col, skin, (0, 0, 0.12), "CAPSULE", 0.085, (0.14,), (0, math.pi / 2, 0))
        self.head = _piv(f"{name}_head", self.neck, (0, -0.03, 0.3), col)
        self.head.scale = (0.9, 0.9, 0.9)                        # 2026-12-02 침대 밑에서 얼굴을 세워도 들어가게 머리 10% 작게
        hc = Vector((0, 0, 0.26))                                       # 머리 가운데
        _ball(f"{name}_skull", self.head, hc, (0.3, 0.33, 0.39), head_m, col, segs=48)          # 대머리, 길쭉한 두개골
        _ball(f"{name}_cheek", self.head, hc + Vector((0, -0.05, -0.19)), (0.26, 0.25, 0.18), head_m, col)
        _ball(f"{name}_brow", self.head, hc + Vector((0, -0.25, 0.06)), (0.23, 0.08, 0.06), head_m, col)
        # 눈: 크게 튀어나온 흰 눈 + 작은 검은 동공 + 붉은 눈두덩
        self.eyes, self.irises = [], []
        for s in (-1, 1):
            ep = hc + Vector((s * 0.13, -0.255, -0.02))
            _ball(f"{name}_sock{s}", self.head, ep + Vector((0, 0.03, 0.005)), (0.118, 0.07, 0.108), sock, col)
            e = _ball(f"{name}_eye{s}", self.head, ep + Vector((0, -0.012, 0)), (0.082, 0.07, 0.082), eye_w, col, subsurf=0)
            ir = _ball(f"{name}_iris{s}", e, (0, -0.067, 0), (0.021, 0.01, 0.021), iris, col, subsurf=0)
            self.eyes.append(e)
            self.irises.append(ir)
        # 코 (구멍 두 개만)
        for s in (-1, 1):
            _ball(f"{name}_nos{s}", self.head, hc + Vector((s * 0.024, -0.315, -0.11)), (0.014, 0.012, 0.02), cav, col, subsurf=0)
        # 입: 귀까지 찢어진 미소 (호 모양) + 위아래 날카로운 이빨
        self.jaw = _piv(f"{name}_jaw", self.head, hc + Vector((0, 0.0, -0.13)), col)
        mz = -0.06
        W_, N_ = 0.25, 21
        def smile(x):                                                   # 양 끝이 위로 올라간 호
            return mz + 0.11 * (x / W_) ** 2
        def fy(x):
            return -0.3 + 0.17 * (x / W_) ** 2                          # 얼굴 곡면 따라 뒤로
        _ball(f"{name}_cavity", self.head, hc + Vector((0, -0.17, -0.215)), (0.24, 0.06, 0.085), cav, col)
        self.teeth_up, self.teeth_lo = [], []
        for i in range(N_):
            x = -W_ + 2 * W_ * i / (N_ - 1)
            # 윗니 (아래로)
            _ball(f"{name}_gumU{i}", self.head, hc + Vector((x, fy(x) + 0.008, smile(x) - 0.12)), (0.012, 0.007, 0.006), gum, col, segs=12, subsurf=0)
            t = _cone(f"{name}_tU{i}", self.head, hc + Vector((x, fy(x), smile(x) - 0.12)), 0.011 + 0.004 * rnd.random(),
                      0.06 + 0.035 * rnd.random(), (math.pi + rnd.uniform(-0.15, 0.15), 0, 0), tooth, col)
            self.teeth_up.append(t)
        for i in range(N_ - 1):
            x = -W_ * 0.92 + 2 * W_ * 0.92 * (i + 0.5) / (N_ - 1)
            _ball(f"{name}_gumL{i}", self.jaw, Vector((x, fy(x) + 0.008, smile(x) - 0.11 + 0.13 - 0.12 - 0.035)), (0.011, 0.007, 0.006), gum, col, segs=12, subsurf=0)
            t = _cone(f"{name}_tL{i}", self.jaw, Vector((x, fy(x), smile(x) - 0.11 + 0.13 - 0.12 - 0.035)), 0.01 + 0.004 * rnd.random(),
                      0.055 + 0.03 * rnd.random(), (rnd.uniform(-0.15, 0.15), 0, 0), tooth, col)
            self.teeth_lo.append(t)
        _ball(f"{name}_chin", self.jaw, (0, -0.19, -0.11), (0.19, 0.12, 0.08), head_m, col)
        # ---------------- 얼굴 v2 (MONSTER.png 새 레퍼런스): 눈알 없는 검은 눈구멍, 금 간 창백한 사람 얼굴,
        # 길게 벌어진 검은 입, 머리를 둘러싼 헝클어진 긴 검은 머리
        for o in list(col.objects):
            if any(k in o.name for k in ("_eye", "_iris", "_sock", "_nos", "_cavity", "_gum", "_tU", "_tL", "_cheek", "_brow", "_chin")):
                o.hide_render = True
                o.hide_viewport = True
        pale = _porcelain(f"{name}_face")
        void = _void(f"{name}_void")
        col.objects[f"{name}_skull"].hide_render = True          # 옛 두개골 대신 얼굴이 새겨진 길쭉한 머리 하나로
        # 얼굴판: 길쭉한 사람 얼굴 (이마~긴 턱)
        SPOTS = ((-0.09, 0.06, 0.2, 0.22, 0.95), (0.09, 0.06, 0.2, 0.22, 0.95),
                 (-0.17, -0.09, 0.1, 0.2, 0.65), (0.17, -0.09, 0.1, 0.2, 0.65), (0.0, -0.19, 0.24, 0.12, 0.55), (-0.17, -0.1, 0.07, 0.08, 0.6), (0.17, -0.1, 0.07, 0.08, 0.6))
        face_m = _porcelain(f"{name}_faceSp", spots=SPOTS)
        fp_ = _ball(f"{name}_skull2", self.head, hc + Vector((0, -0.02, -0.03)), (0.24, 0.3, 0.42), face_m, col, segs=64)
        shade_vertices(fp_, SPOTS)
        self.skull = fp_
        # 코: 길고 가는 콧대
        _ball(f"{name}_noseP", self.head, hc + Vector((0, -0.315, -0.04)), (0.019, 0.04, 0.085), pale, col, rot=(0.22, 0, 0))
        # 눈구멍: 깊고 검은 구멍 (눈알 없음), 가장자리는 어둡게 번짐
        self.hollows = []
        for sd in (-1, 1):
            ep = hc + Vector((sd * 0.09, -0.285, 0.03))
            hcav = _ball(f"{name}_hollow{sd}", self.head, ep + Vector((0, 0.0, 0.0)), (0.058, 0.014, 0.066), void, col)
            self.hollows.append(hcav)
        # 입: 세로로 길게 벌어진 검은 구멍 (턱이 내려가면 더 길어짐)
        # 입: 귀 쪽까지 찢어져 올라간 초승달 미소 (검은 입 + 위아래 날카로운 이빨) — 2026-12-01 "무섭게 활짝 웃는"
        SC = (0.24, 0.3, 0.42)
        SYC, SZC = -0.02, -0.03                                   # 머리(skull2) 가운데 (hc 기준)
        def surf(x, z):
            """머리 표면 앞쪽 점과 법선 (hc 기준 좌표)"""
            zr = z - SZC
            k = max(0.02, 1 - (x / SC[0]) ** 2 - (zr / SC[2]) ** 2)
            y = SYC - SC[1] * math.sqrt(k)
            n = Vector((x / SC[0] ** 2, (y - SYC) / SC[1] ** 2, zr / SC[2] ** 2)).normalized()
            return y, n
        XW = 0.2
        def z_up(x):
            return -0.17 + 0.07 * (x / XW) ** 2
        def z_lo(x):
            return -0.3 + 0.2 * (x / XW) ** 2
        self.grin = []
        NG = 61
        for i in range(NG):
            x = -XW + 2 * XW * i / (NG - 1)
            zu, zl = z_up(x), z_lo(x)
            zm, hh = (zu + zl) / 2, max(0.006, (zu - zl) / 2)
            y, n = surf(x, zm)
            th = math.atan2(n.x, -n.y)
            o = _ball(f"{name}_grin{i}", self.head, hc + Vector((x, y + 0.006, zm)), (0.012, 0.008, hh + 0.002), void, col, segs=16, subsurf=0)
            o.rotation_euler = (0, 0, th)
            self.grin.append(o)
        # 이빨: 윗니는 아래로, 아랫니는 위로 (가운데가 길고 양 끝은 짧게)
        tooth_m = _mat(f"{name}_tooth2", (214, 200, 160), 0.32, coat=0.5)
        for row, zf, rot0 in ():          # 이빨 없음 (2026-12-01 사용자: "이빨은 없애줘") — 검은 미소만
            nt_ = 19 if row == "U" else 17
            for i in range(nt_):
                x = -XW * 0.93 + 2 * XW * 0.93 * i / (nt_ - 1)
                gap = z_up(x) - z_lo(x)
                if gap < 0.012:
                    continue
                y, n = surf(x, zf(x))
                th = math.atan2(n.x, -n.y)
                ln = min(0.42 * gap, 0.035) * (0.85 + 0.3 * rnd.random())
                t = _cone(f"{name}_t2{row}{i}", self.head, hc + Vector((x, y - 0.006, zf(x) + (0.004 if row == "U" else -0.004))),
                          0.0075 + 0.003 * rnd.random(), ln, (rot0 + math.atan2(-n.z, math.hypot(n.x, n.y)) + rnd.uniform(-0.1, 0.1), 0, th), tooth_m, col)
                self.teeth_up.append(t) if row == "U" else self.teeth_lo.append(t)
        self.mouth_hole = None
        # 2026-12-02 새 레퍼런스: 미소 대신 비명 지르듯 세로로 벌린 O자 입 (턱을 벌리면 더 길어짐)
        for o in self.grin:
            o.hide_render = True
            o.hide_viewport = True
        y, n = surf(0.0, -0.21)
        self.mouth_o = _ball(f"{name}_mouthO", self.head, hc + Vector((0, y + 0.012, -0.21)), (0.062, 0.03, 0.095), void, col, segs=32)
        self.mouth_o.rotation_euler = (math.atan2(-n.z, -n.y) * 0.6, 0, 0)
        rim = _porcelain(f"{name}_lip")
        self.mouth_rim = _ball(f"{name}_mouthRim", self.head, hc + Vector((0, y + 0.02, -0.21)), (0.075, 0.025, 0.11), face_m, col, segs=32)
        self.mouth_rim.rotation_euler = self.mouth_o.rotation_euler
        self.mouth_rim.hide_render = True
        
        # 헝클어진 긴 검은 머리 (얼굴 앞은 비움)
        fz = hc.z
        def face_test(co):
            return (co.y < -0.12 and abs(co.x) < 0.22 and co.z < 0.24) or (co.z < 0.02 and co.y < 0.06)    # 얼굴 앞·턱 아래는 털 없음 (정수리·옆·뒤만)
        self.hair = None   # 2026-12-02 사용자: "머리카락이 너무 길어 하루 얼굴도 가리고 별로 — 없애자" (이전: _wild_hair 1400가닥)
        # self.hair = _wild_hair(self.skull, _hair_mat(f"{name}_hair"), face_test, count=1400, length=1.15)   # 2026-12-02 새 레퍼런스: 헝클어진 긴 검은 곱슬머리
        # 팔: 아주 길고 가는 팔 (어깨 → 팔꿈치 → 손목 → 손가락 5개 × 3마디 + 발톱)
        self.sh, self.el, self.wr, self.fingers = {}, {}, {}, {}
        for s in (-1, 1):
            sh = _piv(f"{name}_sh{s}", self.chest, (s * 0.55, 0, 0.64), col)
            _mlimb(FM, sh, col, skin, 0.95, 0.1, 0.072)
            el = _piv(f"{name}_el{s}", sh, (0, 0, -0.95), col)
            _mel(FM, el, col, skin, (0, 0.02, 0), "ELLIPSOID", 0.085)
            _mlimb(FM, el, col, skin, 0.9, 0.075, 0.056)
            wr = _piv(f"{name}_wr{s}", el, (0, 0, -0.9), col)
            _mel(FM, wr, col, skin, (0, 0, -0.13), "ELLIPSOID", 0.11, (0.85, 0.4, 1.0))
            fl = []
            for k in range(5):
                th = k == 0
                fx = s * (-0.12 if th else (-0.078 + 0.052 * (k - 1)))
                fp = _piv(f"{name}_f{s}{k}", wr, (fx, -0.03 if th else 0, -0.12 if th else -0.27), col)
                segs = []
                ln = [0.2, 0.17, 0.13] if not th else [0.15, 0.12, 0.09]
                if k == 4:
                    ln = [x * 0.8 for x in ln]
                par = fp
                for j, L_ in enumerate(ln):
                    _limb(f"{name}_f{s}{k}_{j}", par, L_, 0.024 - j * 0.004, 0.02 - j * 0.004, skin, col, segs=12)
                    _ball(f"{name}_fk{s}{k}{j}", par, (0, 0, 0), (0.028, 0.028, 0.028), skin, col, segs=12, subsurf=0)
                    nxt = _piv(f"{name}_fj{s}{k}{j}", par, (0, 0, -L_), col)
                    segs.append(par)
                    par = nxt
                _cone(f"{name}_claw{s}{k}", par, (0, 0, 0), 0.02, 0.15, (math.pi + 0.35, 0, 0), claw, col)
                fp.rotation_euler = (0, s * (0.55 if th else 0.08 * (k - 2)), 0)
                fl.append(segs)
            self.sh[s], self.el[s], self.wr[s], self.fingers[s] = sh, el, wr, fl
        # 다리: 가늘고 긴 다리 + 긴 발가락
        self.th, self.kn, self.an = {}, {}, {}
        for s in (-1, 1):
            th_ = _piv(f"{name}_th{s}", self.hip, (s * 0.25, 0, -0.02), col)
            _mlimb(FM, th_, col, skin, 0.8, 0.13, 0.088)
            kn = _piv(f"{name}_kn{s}", th_, (0, 0, -0.8), col)
            _mel(FM, kn, col, skin, (0, -0.02, 0), "ELLIPSOID", 0.1)
            _mlimb(FM, kn, col, skin, 0.76, 0.088, 0.062)
            an = _piv(f"{name}_an{s}", kn, (0, 0, -0.76), col)
            _mel(FM, an, col, skin, (0, -0.14, -0.04), "ELLIPSOID", 0.2, (0.45, 1.0, 0.25))
            for k in range(4):
                _cone(f"{name}_toeC{s}{k}", an, ((k - 1.5) * 0.055, -0.37, -0.06), 0.016, 0.1, (-math.pi / 2, 0, 0), claw, col)
            self.th[s], self.kn[s], self.an[s] = th_, kn, an
        # 검은 연기 (몸 뒤로 피어오르는 그림자): 노이즈로 깎은 볼륨 큐브, 몸통을 따라감
        self.smoke = None
        if smoke:
            bpy.ops.mesh.primitive_cube_add(size=1, location=(0, 0, 0))
            sm = bpy.context.active_object
            sm.name = f"{name}_smoke"
            sm.scale = (3.0, 2.0, 3.0)
            bpy.ops.object.transform_apply(scale=True)
            _link(sm, col)
            sm.parent = self.chest
            sm.location = (0, 0.8, 0.2)
            vm = bpy.data.materials.new(f"{name}_smokeM")
            vm.use_nodes = True
            nt = vm.node_tree
            for n in list(nt.nodes):
                nt.nodes.remove(n)
            out = nt.nodes.new("ShaderNodeOutputMaterial")
            vol = nt.nodes.new("ShaderNodeVolumePrincipled")
            vol.inputs["Color"].default_value = (0.01, 0.01, 0.012, 1)
            vol.inputs["Absorption Color"].default_value = (0.0, 0.0, 0.0, 1)
            tc = nt.nodes.new("ShaderNodeTexCoord")
            nz = nt.nodes.new("ShaderNodeTexNoise")
            nz.inputs["Scale"].default_value = 2.2
            nz.inputs["Detail"].default_value = 6.0
            nz.inputs["Distortion"].default_value = 1.2
            nt.links.new(tc.outputs["Object"], nz.inputs["Vector"])
            # 가운데 진하고 바깥으로 사라짐
            gr = nt.nodes.new("ShaderNodeTexGradient")
            gr.gradient_type = "SPHERICAL"
            nt.links.new(tc.outputs["Object"], gr.inputs["Vector"])
            mul = nt.nodes.new("ShaderNodeMath")
            mul.operation = "MULTIPLY"
            nt.links.new(nz.outputs["Fac"], mul.inputs[0])
            nt.links.new(gr.outputs["Fac"], mul.inputs[1])
            cr = nt.nodes.new("ShaderNodeValToRGB")
            cr.color_ramp.elements[0].position = 0.12
            cr.color_ramp.elements[1].position = 0.32
            nt.links.new(mul.outputs[0], cr.inputs["Fac"])
            dm = nt.nodes.new("ShaderNodeMath")
            dm.operation = "MULTIPLY"
            dm.inputs[1].default_value = 6.0
            nt.links.new(cr.outputs["Color"], dm.inputs[0])
            nt.links.new(dm.outputs[0], vol.inputs["Density"])
            nt.links.new(vol.outputs[0], out.inputs["Volume"])
            sm.data.materials.append(vm)
            self.smoke = sm
            self.smoke_density = dm.inputs[1]
        root.location = loc
        root.rotation_euler.z = yaw
        root.scale = (scale,) * 3

    # ---------------------------------------------------------------- 자세·표정
    def pose(self, **k):
        """각도(도): hip(앞으로 숙임), spine, chest, neck, head, jaw(입 벌림 0~30),
        sh=(앞으로 들기, 옆으로 벌리기), el(굽힘), wr, curl(손가락 굽힘 0~1), th(허벅지 앞으로), kn(무릎 굽힘)"""
        R = math.radians
        self.hip.rotation_euler = (R(k.get("hip", 0)), 0, 0)
        self.spine.rotation_euler = (R(k.get("spine", 0)), 0, 0)
        self.chest.rotation_euler = (R(k.get("chest", 0)), 0, R(k.get("twist", 0)))
        self.neck.rotation_euler = (R(k.get("neck", 0)), 0, 0)
        self.head.rotation_euler = (R(k.get("head", 0)), R(k.get("tilt", 0)), 0)
        self.jaw.rotation_euler = (R(k.get("jaw", 0)), 0, 0)
        if getattr(self, "mouth_o", None) is not None:
            jz = max(0.0, k.get("jaw", 0)) / 30.0
            self.mouth_o.scale = (1.0 - 0.15 * jz, 1.0, 0.75 + 0.6 * jz)
        for s in (-1, 1):
            side = "L" if s < 0 else "R"
            sf, ss = k.get(f"sh{side}", k.get("sh", (0, 10)))
            self.sh[s].rotation_euler = (R(-sf), R(s * ss), 0)
            self.el[s].rotation_euler = (R(-k.get(f"el{side}", k.get("el", 10))), 0, R(s * k.get(f"elt{side}", k.get("elt", 0))))   # elt: 팔꿈치 굽힘 면 비틀기
            self.wr[s].rotation_euler = (R(k.get(f"wr{side}", k.get("wr", 0))), 0, 0)
            c = k.get(f"curl{side}", k.get("curl", 0.2))
            for fi, segs in enumerate(self.fingers[s]):
                for j, p in enumerate(segs):
                    if j == 0:
                        p.rotation_euler.x = R(-c * 50)
                    else:
                        p.rotation_euler.x = R(-c * 45)
            self.th[s].rotation_euler = (R(-k.get(f"th{side}", k.get("th", 0))), R(s * k.get("spread", 4)), 0)
            self.kn[s].rotation_euler = (R(k.get(f"kn{side}", k.get("kn", 0))), 0, 0)
            self.an[s].rotation_euler = (0, 0, 0)

    @staticmethod
    def _basis(o):
        return Matrix.LocRotScale(o.location, o.rotation_euler, o.scale)

    def chain_world(self, o):
        """물체의 월드 행렬을 depsgraph 없이 계산 (피벗들은 parent inverse 가 단위행렬)"""
        M = self._basis(o)
        q = o.parent
        while q is not None:
            M = self._basis(q) @ M
            q = q.parent
        return M

    def leg_ik(self, tgt, w=1.0, toe=8.0):
        """2026-12-02 사람 다리처럼: 발목(an 피벗)을 tgt[s](월드 위치)에 두고 무릎은 몸 앞쪽으로 굽힘, 발바닥은 바닥과 평행.
        (이전: kn 음수 = 무릎이 뒤로 꺾여 발이 들림 — 사용자 "발이 반대로 꺾여있다")
        w<1 이면 원래 자세 각도와 섞음 (엎드림 -> 일어서기 전환용)"""
        Mh = self.chain_world(self.hip)
        Mi = Mh.inverted()
        L1, L2 = 0.8, 0.76
        yaw = self.root.rotation_euler.z
        for s in (-1, 1):
            if s not in tgt:
                continue
            P = Vector(self.th[s].location)
            d = Mi @ Vector(tgt[s]) - P
            r = math.hypot(d.x, d.z)
            sp = math.atan2(-d.x, -d.z) if r > 1e-6 else 0.0
            Y, Z = d.y, -r
            D = max(abs(L1 - L2) + 0.02, min((L1 + L2) * 0.9995, math.hypot(Y, Z)))
            ph = math.atan2(Y, -Z)
            al = math.acos(max(-1, min(1, (L1 * L1 + D * D - L2 * L2) / (2 * L1 * D))))
            be = math.acos(max(-1, min(1, (L2 * L2 + D * D - L1 * L1) / (2 * L2 * D))))
            a1, kn = ph - al, al + be
            o0, o1 = self.th[s].rotation_euler.copy(), self.kn[s].rotation_euler.x
            if w < 1.0:
                a1 = o0.x + (a1 - o0.x) * w
                sp = o0.y + (sp - o0.y) * w
                kn = o1 + (kn - o1) * w
            self.th[s].rotation_euler = (a1, sp, 0)
            self.kn[s].rotation_euler = (kn, 0, 0)
            Q = Mh.to_quaternion() @ Euler((a1, sp, 0), "XYZ").to_quaternion() @ Euler((kn, 0, 0), "XYZ").to_quaternion()
            Qd = Euler((0, 0, yaw - s * math.radians(toe)), "XYZ").to_quaternion()
            e = (Q.inverted() @ Qd).to_euler("XYZ")
            if w < 1.0:
                e = Euler((e.x * w, e.y * w, e.z * w), "XYZ")
            self.an[s].rotation_euler = e

    def ground(self):
        """발(가장 낮은 점)이 바닥 z=0 에 닿게 root 높이 맞춤"""
        bpy.context.view_layer.update()
        zs = []
        for o in self.col.objects:
            if o.type == "MESH" and ("_toeC" in o.name):
                zs += [(o.matrix_world @ Vector(c)).z for c in o.bound_box]
        if zs:
            self.root.location.z -= min(zs)

    def look_eyes(self, dx=0.0, dz=0.0):
        """동공 이동 (-1~1)"""
        for ir in self.irises:
            ir.location = (dx * 0.025, -0.057, dz * 0.02)

    def pupil(self, k=1.0):
        """동공 크기 (작을수록 섬뜩)"""
        for ir in self.irises:
            ir.scale = (k, 1, k)


def make_monster(name="Monster", loc=(0, 0, 0), yaw=0.0, scale=1.0, smoke=False):
    return Monster(name, loc, yaw, scale, smoke)


# 자주 쓰는 자세
POSES = {
    "stand": dict(sh=(6, -14), el=12, curl=0.45, jaw=14, spread=7),
    # 레퍼런스처럼: 구부정하게 앞으로 숙이고 긴 팔을 앞으로 내려 손가락을 갈고리처럼
    "lurk": dict(hip=42, spine=16, chest=14, neck=-40, head=-34, jaw=20, sh=(78, 24), el=26, wr=-28, curl=0.6,
                 th=30, kn=-52, spread=12),
    # 몸을 웅크리고 눈을 가림 (겁먹음)
    "cower": dict(hip=40, spine=25, chest=20, neck=10, head=15, jaw=4, sh=(140, -10), el=120, curl=0.7, th=95, kn=-140, spread=18),
    # 포효: 상체 뒤로, 입 크게, 팔 벌림
    "roar": dict(hip=-6, spine=-8, chest=-10, neck=-10, head=-18, jaw=28, sh=(40, 70), el=25, curl=0.35, th=8, kn=-12, spread=10),
}
