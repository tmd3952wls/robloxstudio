"""불과 물의 마을 — 블렌더 장면 짓기 (수명을 파는 시장 build.py 를 고쳐 씀).
입력: export.txt (Studio 에서 뽑은 마을·배우), shots.py (배우 목록 CAST), art/*.png (make_art.py)
출력: town.blend
사용: blender -b --factory-startup --python build.py
지난 마을 전용(규칙 게시판·시계탑·팔 숫자·다락방 문·아기 침대)은 모두 뺐다.
새로 넣은 것: 용암·불꽃 발광, 유리 같은 물(수위 조절), 불 마을 주황 / 물 마을 파랑 안개, 구름, 비, 김, 불티,
           다리 계단·강바닥 돌계단·물 마을 입구 폭포, 하루 집 내부(창문·액자), 다리 밑 벽화, 낙엽·이끼,
           불 사람(주황 발광 + 머리 불꽃) / 물 사람(반투명 하늘색 + 물방울) / 하루(고정 디자인).
겹친 면 깜빡임(z-fighting) 은 짓는 중에 자동으로 찾아 고친다 (같은 방향 면이 같은 평면에서 겹치면 작은 쪽을 0.04 늘림).
"""
import json
import math
import os
import random
import sys

import bmesh
import bpy
from mathutils import Matrix, Quaternion, Vector

DIR = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, DIR)
import shots as SH  # noqa: E402

EXPORT = os.path.join(DIR, "export.txt")
OUT_BLEND = os.path.join(DIR, "town.blend")
FRAMES_DIR = os.path.join(DIR, "frames")
ART = os.path.join(DIR, "art")
FONT_SIGN = r"C:\Windows\Fonts\malgunbd.ttf"

C = Matrix(((1, 0, 0), (0, 0, -1), (0, 1, 0)))
REPORT = {"zfix": [], "notes": []}


def bpos(x, y, z):
    return Vector((x, -z, y))


def brot(w, x, y, z):
    return C @ Quaternion((w, x, y, z)).to_matrix() @ C.transposed()


def lin(h):
    r, g, b = (int(h[i:i + 2], 16) / 255 for i in (0, 2, 4))
    return tuple(((c + 0.055) / 1.055) ** 2.4 if c > 0.04045 else c / 12.92 for c in (r, g, b))


def lin3(r, g, b):
    return tuple(((c / 255 + 0.055) / 1.055) ** 2.4 if c / 255 > 0.04045 else c / 255 / 12.92 for c in (r, g, b))


bpy.ops.wm.read_factory_settings(use_empty=True)
scene = bpy.context.scene
scene.name = "Town"
COLS = {}


def col_for(tag):
    if tag not in COLS:
        c = bpy.data.collections.new(tag)
        scene.collection.children.link(c)
        COLS[tag] = c
    return COLS[tag]


def mesh_from(name, verts, faces):
    me = bpy.data.meshes.new(name)
    me.from_pydata(verts, [], faces)
    me.update()
    return me


h = 0.5
CUBE_V = [(-h, -h, -h), (h, -h, -h), (h, h, -h), (-h, h, -h), (-h, -h, h), (h, -h, h), (h, h, h), (-h, h, h)]
CUBE_F = [(0, 3, 2, 1), (4, 5, 6, 7), (0, 1, 5, 4), (1, 2, 6, 5), (2, 3, 7, 6), (3, 0, 4, 7)]
MESH_CUBE = mesh_from("u_cube", CUBE_V, CUBE_F)
MESH_WEDGE = mesh_from("u_wedge", [(-h, -h, -h), (h, -h, -h), (h, h, -h), (-h, h, -h), (-h, -h, h), (h, -h, h)],
                       [(0, 3, 2, 1), (0, 1, 5, 4), (1, 2, 5), (0, 4, 3), (3, 4, 5, 2)])


def make_cylinder(name="u_cyl", segs=28):
    bm = bmesh.new()
    bmesh.ops.create_cone(bm, cap_ends=True, segments=segs, radius1=0.5, radius2=0.5, depth=1.0)
    bmesh.ops.rotate(bm, verts=bm.verts, cent=(0, 0, 0), matrix=Matrix.Rotation(math.radians(90), 3, "Y"))
    me = bpy.data.meshes.new(name)
    bm.to_mesh(me)
    bm.free()
    for p in me.polygons:
        p.use_smooth = len(p.vertices) == 4
    return me


def make_sphere(name="u_sphere", u=24, v=14):
    bm = bmesh.new()
    bmesh.ops.create_uvsphere(bm, u_segments=u, v_segments=v, radius=0.5)
    me = bpy.data.meshes.new(name)
    bm.to_mesh(me)
    bm.free()
    for p in me.polygons:
        p.use_smooth = True
    return me


MESH_CYL = make_cylinder()
MESH_SPHERE = make_sphere()
for me in (MESH_CUBE, MESH_WEDGE, MESH_CYL, MESH_SPHERE):
    me.materials.append(None)


def unit_mesh(k):
    return {"W": MESH_WEDGE, "K": MESH_WEDGE, "C": MESH_CYL, "S": MESH_SPHERE}.get(k, MESH_CUBE)


# ------------------------------------------------------------------ 노드 도우미 (hq_upgrade.NB 에서)
class NB:
    def __init__(self, nt):
        self.nt, self.N, self.L = nt, nt.nodes, nt.links

    def n(self, kind, **kw):
        nd = self.N.new(kind)
        for k, v in kw.items():
            setattr(nd, k, v)
        return nd

    def link(self, a, b):
        self.L.new(a, b)

    def setl(self, sock, v):
        if isinstance(v, (int, float, tuple)):
            sock.default_value = v
        else:
            self.link(v, sock)

    def val(self, v, name=None):
        nd = self.n("ShaderNodeValue")
        nd.outputs[0].default_value = v
        if name:
            nd.name = nd.label = name
        return nd.outputs[0]

    def math(self, op, a, b=None, clamp=False):
        nd = self.n("ShaderNodeMath", operation=op, use_clamp=clamp)
        self.setl(nd.inputs[0], a)
        if b is not None:
            self.setl(nd.inputs[1], b)
        return nd.outputs[0]

    def mr(self, v, a, b, c=0.0, d=1.0, smooth=False, clamp=True):
        nd = self.n("ShaderNodeMapRange", clamp=clamp)
        if smooth:
            nd.interpolation_type = "SMOOTHSTEP"
        self.setl(nd.inputs["Value"], v)
        nd.inputs["From Min"].default_value, nd.inputs["From Max"].default_value = a, b
        self.setl(nd.inputs["To Min"], c)
        self.setl(nd.inputs["To Max"], d)
        return nd.outputs["Result"]

    def noise(self, vec, scale, detail=4.0, rough=0.5, w=None, dist=0.0):
        nd = self.n("ShaderNodeTexNoise")
        if w is not None:
            nd.noise_dimensions = "4D"
            self.setl(nd.inputs["W"], w)
        self.link(vec, nd.inputs["Vector"])
        nd.inputs["Scale"].default_value = scale
        nd.inputs["Detail"].default_value = detail
        nd.inputs["Roughness"].default_value = rough
        nd.inputs["Distortion"].default_value = dist
        return nd

    def mix(self, fac, a, b, blend="MIX"):
        nd = self.n("ShaderNodeMix", data_type="RGBA", blend_type=blend)
        ins = [s for s in nd.inputs]
        fs = next(s for s in ins if s.name == "Factor" and s.type == "VALUE")
        sa = next(s for s in ins if s.name == "A" and s.type == "RGBA")
        sb = next(s for s in ins if s.name == "B" and s.type == "RGBA")
        self.setl(fs, fac)
        self.setl(sa, a)
        self.setl(sb, b)
        return next(s for s in nd.outputs if s.name == "Result" and s.type == "RGBA")

    def vmath(self, op, a, b=None):
        nd = self.n("ShaderNodeVectorMath", operation=op)
        self.setl(nd.inputs[0], a)
        if b is not None:
            self.setl(nd.inputs[1], b)
        return nd.outputs["Value"] if op in ("LENGTH", "DOT_PRODUCT", "DISTANCE") else nd.outputs["Vector"]


def new_mat(name, method=None):
    m = bpy.data.materials.new(name)
    m.use_nodes = True
    nt = m.node_tree
    for nd in list(nt.nodes):
        nt.nodes.remove(nd)
    if method:
        m.surface_render_method = method
    return m, NB(nt)


def time_node(b):
    return b.val(0.0, "FX_TIME")


# ------------------------------------------------------------------ 재질 (지난 build.get_mat + 새 재질)
MAT_INFO = {
    "SmoothPlastic": (0.42, 0, "noise", 0.6, 0.04, 0.0), "Plastic": (0.5, 0, "noise", 0.6, 0.05, 0.02),
    "Neon": (0.5, 0, "none", 1, 0, 0), "Wood": (0.62, 0, "wave", 0.9, 0.18, 0.05),
    "WoodPlanks": (0.66, 0, "planks", 0.35, 0.22, 0.08), "Cobblestone": (0.85, 0, "voronoi", 0.55, 0.35, 0.25),
    "Brick": (0.82, 0, "voronoi", 0.9, 0.25, 0.15), "Slate": (0.8, 0, "noise", 0.35, 0.22, 0.12),
    "Concrete": (0.88, 0, "noise", 0.8, 0.12, 0.06), "Sand": (0.9, 0, "noise", 1.6, 0.1, 0.05),
    "Rock": (0.9, 0, "noise", 0.3, 0.25, 0.2), "Ground": (0.92, 0, "noise", 0.4, 0.2, 0.1),
    "Grass": (0.9, 0, "noise", 0.25, 0.25, 0.08), "LeafyGrass": (0.9, 0, "noise", 0.25, 0.25, 0.08),
    "Fabric": (0.92, 0, "noise", 3.0, 0.08, 0.04), "Glass": (0.05, 0, "none", 1, 0, 0),
    "Marble": (0.3, 0, "noise", 0.5, 0.08, 0.0), "Metal": (0.32, 0.85, "noise", 1.0, 0.06, 0.02),
}
MATS = {}


def get_mat(rbx, transparent=False, character=False, dry=False):
    key = (rbx, transparent, character, dry)
    if key in MATS:
        return MATS[key]
    rough, metal, pattern, pscale, pstr, bump = MAT_INFO.get(rbx, MAT_INFO["SmoothPlastic"])
    if character:
        pattern, bump, rough = "none", 0, max(rough, 0.6)
    mat, b = new_mat(f"R_{rbx}{'_T' if transparent else ''}{'_C' if character else ''}{'_D' if dry else ''}")
    out = b.n("ShaderNodeOutputMaterial")
    bsdf = b.n("ShaderNodeBsdfPrincipled")
    b.link(bsdf.outputs["BSDF"], out.inputs["Surface"])
    oi = b.n("ShaderNodeObjectInfo")
    emit = b.n("ShaderNodeAttribute", attribute_type="OBJECT", attribute_name="emit")
    bsdf.inputs["Roughness"].default_value = rough
    bsdf.inputs["Metallic"].default_value = metal
    if character:
        bsdf.inputs["Specular IOR Level"].default_value = 0.2
        bsdf.inputs["Coat Weight"].default_value = 0.08
    base = oi.outputs["Color"]
    geo = b.n("ShaderNodeNewGeometry")
    pos = geo.outputs["Position"]
    if pattern != "none":
        if pattern == "voronoi":
            tex = b.n("ShaderNodeTexVoronoi", feature="DISTANCE_TO_EDGE")
            tex.inputs["Scale"].default_value = pscale
            b.link(pos, tex.inputs["Vector"])
            fac = b.mr(tex.outputs["Distance"], 0.0, 0.08)
        elif pattern in ("wave", "planks"):
            tex = b.n("ShaderNodeTexWave")
            if pattern == "planks":
                tex.wave_profile = "SAW"
            tex.inputs["Scale"].default_value = pscale
            tex.inputs["Distortion"].default_value = 6 if pattern == "wave" else 1.5
            b.link(pos, tex.inputs["Vector"])
            fac = tex.outputs["Fac"]
        else:
            fac = b.noise(pos, pscale, 6).outputs["Fac"]
        fine = b.noise(pos, 7.0, 6.0, 0.6).outputs["Fac"]
        mrr = b.mr(fac, 0, 1, 1 - pstr, 1.0)
        mrr = b.math("MULTIPLY", mrr, b.mr(fine, 0.3, 0.7, 0.9, 1.06))
        base = b.mix(1.0, oi.outputs["Color"], mrr, "MULTIPLY")
        if bump > 0:
            bn = b.n("ShaderNodeBump")
            bn.inputs["Strength"].default_value = bump
            bn.inputs["Distance"].default_value = 0.05
            b.link(b.math("ADD", fac, b.math("MULTIPLY", fine, 0.3)), bn.inputs["Height"])
            b.link(bn.outputs["Normal"], bsdf.inputs["Normal"])
    if dry:
        # 가뭄: DRY 값(런타임이 바꿈)에 따라 바닥이 갈라지고 누렇게 마름
        dv = b.val(0.0, "DRY")
        vo = b.n("ShaderNodeTexVoronoi", feature="DISTANCE_TO_EDGE")
        vo.inputs["Scale"].default_value = 0.6
        vo.inputs["Randomness"].default_value = 0.9
        b.link(b.vmath("ADD", pos, b.vmath("MULTIPLY", b.noise(pos, 0.9, 3).outputs["Color"], (0.8, 0.8, 0.8))), vo.inputs["Vector"])
        crack = b.mr(vo.outputs["Distance"], 0.012, 0.03, 1.0, 0.0)
        dried = b.mix(0.65, base, (0.62, 0.48, 0.3, 1))
        dried = b.mix(crack, dried, (0.05, 0.035, 0.025, 1))
        base = b.mix(dv, base, dried)
    b.link(base, bsdf.inputs["Base Color"])
    b.link(oi.outputs["Color"], bsdf.inputs["Emission Color"])
    b.link(emit.outputs["Fac"], bsdf.inputs["Emission Strength"])
    if transparent:
        b.link(oi.outputs["Alpha"], bsdf.inputs["Alpha"])
        mat.surface_render_method = "DITHERED"
    MATS[key] = mat
    return mat


def link_obj_mat(ob, mat):
    ob.material_slots[0].link = "OBJECT"
    ob.material_slots[0].material = mat


def water_mat(name="M_Water", alpha=0.62, scale=0.18, wave=0.35):
    """유리 같은 물: 색은 물체 색, 반짝이는 물결(시간에 따라 흐름), 살짝 투명."""
    m, b = new_mat(name, "DITHERED")
    out = b.n("ShaderNodeOutputMaterial")
    bs = b.n("ShaderNodeBsdfPrincipled")
    b.link(bs.outputs["BSDF"], out.inputs["Surface"])
    oi = b.n("ShaderNodeObjectInfo")
    T = time_node(b)
    pos = b.n("ShaderNodeNewGeometry").outputs["Position"]
    mv = b.vmath("ADD", pos, b.vmath("MULTIPLY", (0.6, 1.4, 0.0), b.math("MULTIPLY", T, 1.0)))
    nz = b.noise(mv, scale, 5.0, 0.55, w=b.math("MULTIPLY", T, 0.35))
    bump = b.n("ShaderNodeBump")
    bump.inputs["Strength"].default_value = wave
    bump.inputs["Distance"].default_value = 0.4
    b.link(nz.outputs["Fac"], bump.inputs["Height"])
    b.link(bump.outputs["Normal"], bs.inputs["Normal"])
    lw = b.n("ShaderNodeLayerWeight")
    lw.inputs["Blend"].default_value = 0.35
    a = b.math("ADD", alpha, b.math("MULTIPLY", lw.outputs["Facing"], 1.0 - alpha), clamp=True)
    b.link(a, bs.inputs["Alpha"])
    b.link(oi.outputs["Color"], bs.inputs["Base Color"])
    bs.inputs["Roughness"].default_value = 0.03
    bs.inputs["IOR"].default_value = 1.33
    bs.inputs["Specular IOR Level"].default_value = 1.0
    b.link(oi.outputs["Color"], bs.inputs["Emission Color"])
    bs.inputs["Emission Strength"].default_value = 0.12
    m.use_backface_culling = False
    return m


def fall_mat(name="M_Fall"):
    """떨어지는 물: 세로로 흐르는 흰 물줄기 + 투명."""
    m, b = new_mat(name, "DITHERED")
    out = b.n("ShaderNodeOutputMaterial")
    bs = b.n("ShaderNodeBsdfPrincipled")
    b.link(bs.outputs["BSDF"], out.inputs["Surface"])
    T = time_node(b)
    pos = b.n("ShaderNodeNewGeometry").outputs["Position"]
    sv = b.vmath("MULTIPLY", pos, (3.0, 3.0, 0.25))
    mv = b.vmath("ADD", sv, b.vmath("MULTIPLY", (0, 0, 1.0), b.math("MULTIPLY", T, 2.2)))
    nz = b.noise(mv, 2.5, 4.0, 0.6)
    streak = b.mr(nz.outputs["Fac"], 0.35, 0.75)
    col = b.mix(streak, (0.45, 0.72, 0.95, 1), (0.95, 0.98, 1.0, 1))
    b.link(col, bs.inputs["Base Color"])
    b.link(col, bs.inputs["Emission Color"])
    bs.inputs["Emission Strength"].default_value = 0.35
    bs.inputs["Roughness"].default_value = 0.1
    b.link(b.mr(streak, 0, 1, 0.25, 0.85), bs.inputs["Alpha"])
    m.use_backface_culling = False
    return m


def lava_mat(name="M_Lava"):
    m, b = new_mat(name)
    out = b.n("ShaderNodeOutputMaterial")
    em = b.n("ShaderNodeEmission")
    bs = b.n("ShaderNodeBsdfPrincipled")
    T = time_node(b)
    pos = b.n("ShaderNodeNewGeometry").outputs["Position"]
    mv = b.vmath("ADD", pos, b.vmath("MULTIPLY", (0, 1.0, 0), b.math("MULTIPLY", T, 0.8)))
    nz = b.noise(mv, 0.9, 6.0, 0.6, w=b.math("MULTIPLY", T, 0.2))
    ramp = b.n("ShaderNodeValToRGB")
    els = ramp.color_ramp.elements
    els[0].position, els[0].color = 0.42, (0.06, 0.012, 0.004, 1)
    els[1].position, els[1].color = 0.62, (1.0, 0.32, 0.04, 1)
    e3 = els.new(0.78)
    e3.color = (1.0, 0.82, 0.3, 1)
    b.link(nz.outputs["Fac"], ramp.inputs[0])
    b.link(ramp.outputs[0], em.inputs["Color"])
    em.inputs["Strength"].default_value = 9.0
    bs.inputs["Base Color"].default_value = (0.05, 0.02, 0.01, 1)
    bs.inputs["Roughness"].default_value = 0.7
    mx = b.n("ShaderNodeAddShader")
    b.link(bs.outputs[0], mx.inputs[0])
    b.link(em.outputs[0], mx.inputs[1])
    b.link(mx.outputs[0], out.inputs["Surface"])
    return m


def flame_mat(name="M_Flame", strength=14.0):
    """EEVEE 에서도 또렷한 불꽃 (hq_upgrade.flame_cards 재질): 아래 흰노랑 -> 위 주황, 위로 갈수록 투명 + 일렁임."""
    m, b = new_mat(name, "BLENDED")
    out = b.n("ShaderNodeOutputMaterial")
    oc = b.n("ShaderNodeTexCoord").outputs["Object"]
    sx = b.n("ShaderNodeSeparateXYZ")
    b.link(oc, sx.inputs[0])
    hgt = b.mr(sx.outputs["Z"], 0, 1.0, 0, 1)
    T = time_node(b)
    rnd = b.n("ShaderNodeObjectInfo").outputs["Random"]
    w = b.math("ADD", T, b.math("MULTIPLY", rnd, 50.0))
    mv = b.vmath("ADD", b.vmath("MULTIPLY", oc, (3, 3, 1.5)), b.vmath("MULTIPLY", (0, 0, -1), b.math("MULTIPLY", w, 3.0)))
    nz = b.noise(mv, 1.6, 4.0, 0.55, w=w).outputs["Fac"]
    alpha = b.math("MULTIPLY", b.mr(hgt, 0.0, 1.0, 1.0, 0.0, smooth=True), b.mr(nz, 0.35, 0.65), clamp=True)
    ramp = b.n("ShaderNodeValToRGB")
    ramp.color_ramp.elements[0].color = (1.0, 0.92, 0.55, 1)
    ramp.color_ramp.elements[1].color = (1.0, 0.22, 0.03, 1)
    b.link(hgt, ramp.inputs[0])
    em = b.n("ShaderNodeEmission")
    b.link(ramp.outputs[0], em.inputs["Color"])
    em.inputs["Strength"].default_value = strength
    tr = b.n("ShaderNodeBsdfTransparent")
    mx = b.n("ShaderNodeMixShader")
    b.link(alpha, mx.inputs[0])
    b.link(tr.outputs[0], mx.inputs[1])
    b.link(em.outputs[0], mx.inputs[2])
    b.link(mx.outputs[0], out.inputs["Surface"])
    m.use_backface_culling = False
    return m


def emit_mat(name, col, strength, alpha=None):
    m, b = new_mat(name, "BLENDED" if alpha is not None else None)
    out = b.n("ShaderNodeOutputMaterial")
    em = b.n("ShaderNodeEmission")
    em.inputs["Color"].default_value = col
    em.inputs["Strength"].default_value = strength
    if alpha is None:
        b.link(em.outputs[0], out.inputs["Surface"])
    else:
        tr = b.n("ShaderNodeBsdfTransparent")
        mx = b.n("ShaderNodeMixShader")
        mx.inputs[0].default_value = alpha
        b.link(tr.outputs[0], mx.inputs[1])
        b.link(em.outputs[0], mx.inputs[2])
        b.link(mx.outputs[0], out.inputs["Surface"])
    return m


def image_mat(name, path, rough=0.85, emit=0.0):
    m, b = new_mat(name)
    out = b.n("ShaderNodeOutputMaterial")
    bs = b.n("ShaderNodeBsdfPrincipled")
    b.link(bs.outputs["BSDF"], out.inputs["Surface"])
    tx = b.n("ShaderNodeTexImage")
    tx.image = bpy.data.images.load(path, check_existing=True)
    tx.interpolation = "Cubic"
    b.link(tx.outputs["Color"], bs.inputs["Base Color"])
    bs.inputs["Roughness"].default_value = rough
    if emit:
        b.link(tx.outputs["Color"], bs.inputs["Emission Color"])
        bs.inputs["Emission Strength"].default_value = emit
    nz = b.noise(b.n("ShaderNodeNewGeometry").outputs["Position"], 9.0, 6.0)
    bp = b.n("ShaderNodeBump")
    bp.inputs["Strength"].default_value = 0.25
    bp.inputs["Distance"].default_value = 0.02
    b.link(nz.outputs["Fac"], bp.inputs["Height"])
    b.link(bp.outputs["Normal"], bs.inputs["Normal"])
    return m


M_WATER = water_mat()
M_LAGOON = water_mat("M_Lagoon", alpha=0.55, scale=0.25, wave=0.25)
M_FALL = fall_mat()
M_LAVA = lava_mat()
M_FLAME = flame_mat()
M_ROOFFIRE = flame_mat("M_RoofFire", 4.0)       # 불타는 지붕: 하얗게 날아가지 않게 약하게


# ------------------------------------------------------------------ 읽기
text = open(EXPORT, encoding="utf-8").read()
sec = {}
for chunk in text.split("\n#\n"):
    sec[chunk[0]] = chunk[2:]


def box_obj(name, lo, hi, color, mat, tag, emit=0.0):
    """로블록스 좌표 lo~hi 상자 (축 정렬)."""
    c = [(lo[i] + hi[i]) / 2 for i in range(3)]
    s = [hi[i] - lo[i] for i in range(3)]
    ob = bpy.data.objects.new(name, MESH_CUBE)
    ob.matrix_world = Matrix.Translation(bpos(*c)) @ Matrix.Diagonal((s[0], s[2], s[1], 1))
    ob.color = color + (1.0,) if len(color) == 3 else color
    ob["emit"] = emit
    ob["emit0"] = emit
    col_for(tag).objects.link(ob)
    link_obj_mat(ob, mat)
    return ob


# ------------------------------------------------------------------ 고정 세트
EMIT = {"FireHouses": 3.0, "FireLamps": 6.0, "WaterHouses": 4.0, "Bridge": 6.0, "Hills": 8.0, "default": 5.0}
FLAME_SPOTS = []      # (종류, 로블록스 위치, 반지름, 높이)
HOUSE_WALLS = []      # (태그, 중심, 크기(월드), 이름)
HARU_HOUSE = (-45.483, -35.0)
haru_wall = None
dyn = {"Window": [], "FireLight": [], "LampLight": []}
STATIC_BOX = []
for line in sec["P"].split("\n"):
    if not line:
        continue
    tag, name, dn, k, size, pos, q, col, rmat, tr = line.split("|")
    sx, sy, sz = map(float, size.split(","))
    px, py, pz = map(float, pos.split(","))
    tr = float(tr)
    if (tag, name) in (("FireHouses", "Flame"), ("FireLamps", "Fire"), ("FireStreet", "BrazierFlame")):
        kind = {"Flame": "chimney", "Fire": "lamp", "BrazierFlame": "brazier"}[name]
        r, hh = {"chimney": (0.95, 3.2), "lamp": (0.7, 2.5), "brazier": (1.9, 5.5)}[kind]
        base_y = py - sy / 2 + (0.15 if kind != "brazier" else 0.6)
        FLAME_SPOTS.append((kind, (px, base_y, pz), r, hh))
        continue
    if (tag, name) in (("Ground", "WaterBank"), ("WaterStreet", "Lagoon"), ("Bridge", "Mural")):
        continue          # 아래에서 새로 만듦 (석호를 파냄 / 벽화는 블렌더 그림판)
    if tag == "FireHouses" and name == "Wall" and abs(px - HARU_HOUSE[0]) < 2 and abs(pz - HARU_HOUSE[1]) < 2:
        haru_wall = (px, py, pz, sx, sy, sz)
        continue          # 하루 집: 속이 빈 벽으로 새로 만듦
    if tag == "Bridge" and name == "SignPost":
        sy, py = 6.2, 3.1         # 기둥은 간판 밑까지만 (글씨 앞을 가리지 않게)
    if tag == "Bridge" and name == "Sign":
        py += 1.2                 # 간판을 1.2 올림: 난간 기둥(높이 6.9) 위로 글씨가 나와 가려지지 않게
    bx, by, bz = sx, sz, sy
    if k == "C":
        d = min(sy, sz)
        by, bz = d, d
    if k == "M":
        k = "B"
    ob = bpy.data.objects.new(f"{tag}.{name}", unit_mesh(k))
    ob.matrix_world = Matrix.Translation(bpos(px, py, pz)) @ brot(*map(float, q.split(","))).to_4x4() @ Matrix.Diagonal((bx, by, bz, 1))
    alpha = 1 - tr
    transparent = alpha < 0.9
    ob.color = (*lin(col), alpha if transparent else 1.0)
    ob["emit"] = EMIT.get(tag, EMIT["default"]) if rmat == "Neon" else 0.0
    ob["emit0"] = ob["emit"]
    col_for(tag).objects.link(ob)
    if tag == "River":
        ob.name = "RiverWater"
        ob.color = (0.06, 0.24, 0.42, 1.0)
        link_obj_mat(ob, M_WATER)
        ob.visible_shadow = False
    elif tag == "Waterfalls" or name == "Fountain":
        link_obj_mat(ob, M_FALL)
        ob.visible_shadow = False
    elif tag == "Lava" or name == "Crater":
        link_obj_mat(ob, M_LAVA)
    else:
        link_obj_mat(ob, get_mat(rmat, transparent, dry=(tag == "Ground")))
    if dn == "Window":
        dyn["Window"].append(ob.name)
    if tag == "Hills":
        ob.visible_shadow = False
    if tag in ("FireHouses", "WaterHouses") and name == "Wall":
        HOUSE_WALLS.append((tag, (px, py, pz), (sx, sy, sz), q, ob.name))
    if k == "B":
        STATIC_BOX.append(ob)
    if tag == "Bridge" and name == "RedLine":
        ob.name = "RedLine"

# 물 마을 땅: 석호 자리를 파낸다 (원래는 땅 위에 0.2 짜리 유리판이었음)
wb_col, wb_mat = lin("7f9a7a"), get_mat("Grass", dry=True)
for nm, lo, hi in (("WaterBank.W", (22, -6, -210), (32, 0, 210)), ("WaterBank.E", (152, -6, -210), (202, 0, 210)),
                   ("WaterBank.N", (32, -6, -210), (152, 0, -150)), ("WaterBank.S", (32, -6, 150), (152, 0, 210)),
                   ("WaterBank.Under", (32, -6, -150), (152, -2.1, 150))):
    STATIC_BOX.append(box_obj(nm, lo, hi, wb_col, wb_mat, "Ground"))
lag = box_obj("LagoonWater", (32, -1.05, -150), (152, 0.2, 150), (0.12, 0.42, 0.6), M_LAGOON, "WaterStreet")
lag.visible_shadow = False

# 하루 집: 속이 빈 벽 (서쪽 문 구멍, 동쪽 창 구멍) + 방 안
if haru_wall:
    px, py, pz, sx, sy, sz = haru_wall
    X0, X1 = px - sz / 2, px + sz / 2          # 90도 돌아간 집: 로블록스 z 크기가 x 방향
    Z0, Z1 = pz - sx / 2, pz + sx / 2
    Y1 = sy
    T = 0.5
    wc, wm = lin("2b2423"), get_mat("Slate")
    walls = [((X0, 0, Z0), (X0 + T, Y1, -36.6)), ((X0, 0, -33.4), (X0 + T, Y1, Z1)), ((X0, 6.0, -36.6), (X0 + T, Y1, -33.4)),
             ((X1 - T, 0, Z0), (X1, Y1, -36.5)), ((X1 - T, 0, -33.5), (X1, Y1, Z1)), ((X1 - T, 0, -36.5), (X1, 4.0, -33.5)),
             ((X1 - T, 6.6, -36.5), (X1, Y1, -33.5)),
             ((X0 + T, 0, Z0), (X1 - T, Y1, Z0 + T)), ((X0 + T, 0, Z1 - T), (X1 - T, Y1, Z1))]
    for i, (lo, hi) in enumerate(walls):
        STATIC_BOX.append(box_obj(f"HaruHouse.Wall{i}", lo, hi, wc, wm, "HaruHouse"))
    inner = (X0 + T, X1 - T, Z0 + T, Z1 - T)
    REPORT["notes"].append(f"haru house inner {tuple(round(v, 2) for v in inner)}")
    wood = get_mat("WoodPlanks")
    STATIC_BOX.append(box_obj("HaruHouse.Floor", (inner[0], 0.0, inner[2]), (inner[1], 0.3, inner[3]), lin("6a4630"), wood, "HaruHouse"))
    STATIC_BOX.append(box_obj("HaruHouse.Ceil", (inner[0], 9.0, inner[2]), (inner[1], 9.4, inner[3]), lin("4a3328"), wood, "HaruHouse"))
    # 침대·탁자·깔개
    STATIC_BOX.append(box_obj("HaruHouse.Bed", (inner[0] + 0.2, 0.3, inner[2] + 0.3), (inner[0] + 3.4, 1.5, inner[2] + 5.0),
                              lin("8a5a3a"), get_mat("Wood"), "HaruHouse"))
    STATIC_BOX.append(box_obj("HaruHouse.Blanket", (inner[0] + 0.3, 1.5, inner[2] + 0.4), (inner[0] + 3.3, 1.85, inner[2] + 3.6),
                              lin("3f6fb0"), get_mat("Fabric"), "HaruHouse"))
    STATIC_BOX.append(box_obj("HaruHouse.Pillow", (inner[0] + 0.6, 1.5, inner[2] + 3.85), (inner[0] + 3.0, 2.05, inner[2] + 4.75),
                              lin("f0ece0"), get_mat("Fabric"), "HaruHouse"))
    STATIC_BOX.append(box_obj("HaruHouse.Rug", (inner[0] + 3.0, 0.3, -38.0), (inner[0] + 7.0, 0.36, -32.6), lin("a0442c"), get_mat("Fabric"),
                              "HaruHouse"))
    STATIC_BOX.append(box_obj("HaruHouse.Table", (inner[1] - 2.6, 0.3, inner[3] - 2.2), (inner[1] - 0.6, 2.4, inner[3] - 0.3),
                              lin("6e4a32"), get_mat("Wood"), "HaruHouse"))
    # 액자 두 개 (북쪽 안벽, -z 를 봄): 흐릿한 주황(아빠) / 파랑(엄마) 실루엣
    for i, (xa, img) in enumerate(((-46.6, "frame_fire.png"), (-44.8, "frame_water.png"))):
        zf = inner[3]
        STATIC_BOX.append(box_obj(f"HaruHouse.Frame{i}", (xa - 0.7, 4.6, zf - 0.12), (xa + 0.7, 6.2, zf), lin("3a2418"), get_mat("Wood"),
                                  "HaruHouse"))
        me = mesh_from(f"pic{i}", [(-0.55, 0, -0.65), (0.55, 0, -0.65), (0.55, 0, 0.65), (-0.55, 0, 0.65)], [(0, 1, 2, 3)])
        uv = me.uv_layers.new()
        for li, (u, v) in enumerate(((1, 0), (0, 0), (0, 1), (1, 1))):
            uv.data[li].uv = (u, v)
        me.polygons[0].flip()
        me.materials.append(image_mat(f"M_Pic{i}", os.path.join(ART, img), 0.6, 0.15))
        ob = bpy.data.objects.new(f"HaruHouse.Pic{i}", me)
        ob.location = bpos(xa, 5.4, zf - 0.135)
        col_for("HaruHouse").objects.link(ob)
    rl = bpy.data.lights.new("RoomLight", "POINT")
    rl.color, rl.energy, rl.shadow_soft_size = (1.0, 0.72, 0.45), 260, 0.6
    rl.use_custom_distance, rl.cutoff_distance = True, 11
    ro = bpy.data.objects.new("RoomLight", rl)
    ro.location = bpos((inner[0] + inner[1]) / 2, 8.2, (inner[2] + inner[3]) / 2)
    col_for("Lights").objects.link(ro)

# 다리 계단 (서쪽 0.4 -> 4.0, 동쪽 1.2 -> 4.0)
stone, sc = get_mat("Cobblestone"), lin("8a8478")
for k in range(5):
    STATIC_BOX.append(box_obj(f"Bridge.StepW{k}", (-40 + 1.6 * k, 0.4, -5), (-40 + 1.6 * (k + 1), 0.4 + 0.6 * (k + 1), 5), sc, stone, "Bridge"))
for k in range(4):
    STATIC_BOX.append(box_obj(f"Bridge.StepE{k}", (38 - 1.5 * (k + 1), 1.2, -5), (38 - 1.5 * k, 1.2 + 0.56 * (k + 1), 5), sc, stone, "Bridge"))
# 강바닥으로 내려가는 돌계단 (불 마을 쪽 절벽, 다리 북쪽)
for k in range(8):
    STATIC_BOX.append(box_obj(f"Bridge.RiverStep{k}", (-22 + k, -8.0, 9), (-21 + k, -0.6 - k, 12), lin("6f685c"), stone, "Bridge"))
# 강바닥 돌 (물이 빠지면 드러남)
rnd = random.Random(11)
rock_m = get_mat("Rock")
placed = []
while len(placed) < 34:
    x, z = rnd.uniform(-19, 19), rnd.uniform(-190, 190)
    if abs(z) < 9 and abs(x) < 15:
        continue          # 다리 밑(벽화 앞)은 비움
    if -22 < x < -12 and 7 < z < 14:
        continue
    if any(math.hypot(x - a, z - b) < 5 for a, b in placed):
        continue
    placed.append((x, z))
    w, d, hh = rnd.uniform(1.4, 3.4), rnd.uniform(1.2, 3.0), rnd.uniform(0.7, 2.2)
    ob = bpy.data.objects.new("RiverRock", MESH_CUBE)
    ob.matrix_world = Matrix.Translation(bpos(x, -8.4 + (hh + 0.4) / 2, z)) @ Matrix.Rotation(rnd.uniform(0, 3.14), 4, "Z") @ \
        Matrix.Rotation(rnd.uniform(-0.15, 0.15), 4, "X") @ Matrix.Diagonal((w, d, hh + 0.4, 1))
    g = rnd.uniform(0.75, 1.1)
    ob.color = (0.22 * g, 0.2 * g, 0.17 * g, 1)
    ob["emit"] = 0.0
    link_obj_mat(ob, rock_m)
    col_for("Rocks").objects.link(ob)

# 물 마을 입구 폭포 (선착장 위 물 커튼: 카메라가 뚫고 들어감)
post_m = get_mat("Wood")
for zz in (-5.6, 5.6):
    STATIC_BOX.append(box_obj(f"Gate.Post{int(zz)}", (39.6, 1.2, zz - 0.4), (40.4, 13.4, zz + 0.4), lin("6e5236"), post_m, "Gate"))
STATIC_BOX.append(box_obj("Gate.Beam", (39.4, 12.4, -6.4), (40.6, 13.4, 6.4), lin("2f8f9a"), get_mat("Slate"), "Gate"))
gf = box_obj("FX_GateFall", (39.96, 1.2, -5.2), (40.04, 12.4, 5.2), (0.7, 0.85, 1.0), M_FALL, "Gate")
gf.visible_shadow = False

# 낙엽·이끼 (백 년 동안 아무도 안 건넌 다리) — 서로 겹치지 않게, 두께 0.05 이상 (먼 거리 깜빡임 방지)
leaf_m = get_mat("Fabric")
moss = []
rnd = random.Random(5)
while len(moss) < 22:
    x, z = rnd.uniform(-30, 30), rnd.uniform(-4.2, 4.2)
    r = rnd.uniform(0.6, 1.1)
    if abs(x) < 1.6 + r or any(math.hypot(x - a, z - b) < r + c + 0.3 for a, b, c in moss):
        continue
    moss.append((x, z, r))
    ob = box_obj("Leaves.Moss", (x - r, 4.0, z - r * 0.7), (x + r, 4.05, z + r * 0.7), lin("4f6a2e"), leaf_m, "Leaves")
# 나뭇잎 모양 (끝이 뾰족한 타원 + 가운데 잎맥), 얇고 작게
def leaf_mesh():
    bm = bmesh.new()
    pts = []
    for i in range(14):
        a = 2 * math.pi * i / 14
        x = 0.5 * math.cos(a)
        y = 0.22 * math.sin(a) * (1 - 0.55 * max(0.0, math.cos(a)) ** 3)
        pts.append(bm.verts.new((x, y, 0.0)))
    f = bm.faces.new(pts)
    r = bmesh.ops.extrude_face_region(bm, geom=[f])
    bmesh.ops.translate(bm, vec=(0, 0, 0.025), verts=[v for v in r["geom"] if isinstance(v, bmesh.types.BMVert)])
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
    me = bpy.data.meshes.new("leaf")
    bm.to_mesh(me)
    bm.free()
    me.materials.append(None)
    return me


LEAF_ME = leaf_mesh()
leaves = []
cols = ["7a3a12", "9a5216", "b07020", "5e3010", "8a4a18", "6a6a20"]
while len(leaves) < 110:
    x, z = rnd.uniform(-31, 31), rnd.uniform(-4.6, 4.6)
    if abs(x) < 1.0 or any(math.hypot(x - a, z - b) < 0.75 for a, b in leaves) or any(math.hypot(x - a, z - b) < c + 0.5 for a, b, c in moss):
        continue
    leaves.append((x, z))
    s_ = rnd.uniform(0.45, 0.7)
    ob = bpy.data.objects.new("Leaves.Leaf", LEAF_ME)
    ob.matrix_world = Matrix.Translation(bpos(x, 4.0 + rnd.choice((0.01, 0.02, 0.03)), z)) @ Matrix.Rotation(rnd.uniform(0, 6.28), 4, "Z") @         Matrix.Rotation(rnd.uniform(-0.12, 0.12), 4, "X") @ Matrix.Diagonal((s_, s_, 1.0, 1))
    ob.color = (*lin(rnd.choice(cols)), 1)
    ob["emit"] = 0.0
    link_obj_mat(ob, leaf_m)
    col_for("Leaves").objects.link(ob)

# ------------------------------------------------------------------ 겹친 면 자동 수정 (z-fighting)


def _aabb(ob):
    M = ob.matrix_world
    R = M.to_3x3()
    s = Vector([R.col[i].length for i in range(3)])
    Rn = Matrix([[R[r][c] / max(s[c], 1e-9) for c in range(3)] for r in range(3)])
    for r in range(3):
        for c in range(3):
            v = abs(Rn[r][c])
            if 1e-3 < v < 0.999:
                return None          # 축에 안 맞게 돌아간 상자는 건너뜀
    ext = Vector([sum(abs(Rn[r][c]) * s[c] for c in range(3)) for r in range(3)])
    ctr = M.translation
    return ctr - ext / 2, ctr + ext / 2, Rn, s


def _grow(ob, axis, side, d):
    lo, hi, Rn, s = _aabb(ob)
    c = max(range(3), key=lambda j: abs(Rn[axis][j]))
    s = s.copy()
    s[c] += d
    ctr = ob.matrix_world.translation.copy()
    ctr[axis] += side * d / 2
    ob.matrix_world = Matrix.Translation(ctr) @ Rn.to_4x4() @ Matrix.Diagonal((s[0], s[1], s[2], 1))


def fix_coplanar(objs, eps=0.012, grow=0.04, rounds=4):
    fixed = []
    for rd in range(rounds):
        boxes = []
        for ob in objs:
            r = _aabb(ob)
            if r:
                lo, hi, _, _ = r
                boxes.append((lo, hi, ob))
        boxes.sort(key=lambda b: b[0].x)
        changed = 0
        for i in range(len(boxes)):
            lo1, hi1, o1 = boxes[i]
            for j in range(i + 1, len(boxes)):
                lo2, hi2, o2 = boxes[j]
                if lo2.x > hi1.x + eps:
                    break
                if any(lo2[a] > hi1[a] + eps or lo1[a] > hi2[a] + eps for a in range(3)):
                    continue
                for a in range(3):
                    o = [b for b in range(3) if b != a]
                    ov = [min(hi1[b], hi2[b]) - max(lo1[b], lo2[b]) for b in o]
                    if ov[0] <= 0.01 or ov[1] <= 0.01:
                        continue
                    for side, v1, v2 in ((1, hi1[a], hi2[a]), (-1, lo1[a], lo2[a])):
                        if abs(v1 - v2) < eps:
                            vol1 = (hi1 - lo1).x * (hi1 - lo1).y * (hi1 - lo1).z
                            vol2 = (hi2 - lo2).x * (hi2 - lo2).y * (hi2 - lo2).z
                            small = o1 if vol1 < vol2 else o2
                            _grow(small, a, side, grow)
                            fixed.append((small.name, (o2 if small is o1 else o1).name, "xyz"[a], side))
                            changed += 1
                            break
        if not changed:
            break
        # 다시 계산하려고 다음 라운드
    return fixed


REPORT["zfix"] = fix_coplanar(STATIC_BOX + [o for o in col_for("Leaves").objects])
print("ZFIX", len(REPORT["zfix"]), REPORT["zfix"][:40], flush=True)

# 바닥 아래 큰 들판 (지평선까지)
gme = bpy.data.meshes.new("far_disc")
bm = bmesh.new()
bmesh.ops.create_circle(bm, cap_ends=True, segments=96, radius=4000)
bm.to_mesh(gme)
bm.free()
gob = bpy.data.objects.new("FarDisc", gme)
gob.location = (0, 0, -10.5)
gmat, b = new_mat("FarDisc")
o = b.n("ShaderNodeOutputMaterial")
bs = b.n("ShaderNodeBsdfPrincipled")
pos = b.n("ShaderNodeNewGeometry").outputs["Position"]
sx_ = b.n("ShaderNodeSeparateXYZ")
b.link(pos, sx_.inputs[0])
side = b.mr(sx_.outputs["X"], -60, 60)
b.link(b.mix(side, (0.06, 0.04, 0.035, 1), (0.1, 0.16, 0.07, 1)), bs.inputs["Base Color"])
bs.inputs["Roughness"].default_value = 0.95
b.link(bs.outputs["BSDF"], o.inputs["Surface"])
gme.materials.append(gmat)
gob.visible_shadow = False
col_for("Ground").objects.link(gob)

# 간판 글자
font_sign = bpy.data.fonts.load(FONT_SIGN)
for e in [e for e in sec["X"].split(";") if e]:
    face, size, pos, q, fg, bg, body = e.split("|", 6)
    sx, sy, sz = map(float, size.split(","))
    body = body.replace("\\n", "\n").replace("  ", " ")
    cu = bpy.data.curves.new("sign", "FONT")
    cu.body = body
    cu.font = font_sign
    cu.align_x, cu.align_y = "CENTER", "CENTER"
    cu.size = min(sy * 0.42, sx / max(max(len(l) for l in body.split("\n")), 1) * 1.15)
    cu.space_line = 1.1
    cu.extrude = 0.02
    ob = bpy.data.objects.new("SignText", cu)
    frame = Matrix(((-1, 0, 0), (0, 0, 1), (0, 1, 0))).transposed().to_4x4()
    px_, py_, pz_ = map(float, pos.split(","))
    ob.matrix_world = Matrix.Translation(bpos(px_, py_ + 1.2, pz_)) @ brot(*map(float, q.split(","))).to_4x4() @ \
        Matrix.Translation(Vector((0, sz / 2 + 0.04, 0))) @ frame
    m, b = new_mat("SignInk")
    o = b.n("ShaderNodeOutputMaterial")
    bs = b.n("ShaderNodeBsdfPrincipled")
    c = lin(fg)
    bs.inputs["Base Color"].default_value = (*c, 1)
    bs.inputs["Emission Color"].default_value = (*c, 1)
    bs.inputs["Emission Strength"].default_value = 0.6
    bs.inputs["Roughness"].default_value = 0.4
    b.link(bs.outputs["BSDF"], o.inputs["Surface"])
    cu.materials.append(m)
    col_for("Signs").objects.link(ob)

# 다리 밑 벽화 (판 앞면 +x, 가로 z +4 ~ -4, 세로 y -1.0 ~ -7.6) — 물이 차 있으면 런타임이 숨김
me = mesh_from("mural", [(0, 0, 0)] * 4, [(0, 1, 2, 3)])
vs = [bpos(-8.85, -7.6, 4.0), bpos(-8.85, -7.6, -4.0), bpos(-8.85, -1.0, -4.0), bpos(-8.85, -1.0, 4.0)]
for i, v in enumerate(vs):
    me.vertices[i].co = v
uv = me.uv_layers.new()
for li, (u, v) in enumerate(((0, 0), (1, 0), (1, 1), (0, 1))):
    uv.data[li].uv = (u, v)
me.update()
me.materials.append(image_mat("M_Mural", os.path.join(ART, "mural.png"), 0.8))
mo = bpy.data.objects.new("MuralArt", me)
col_for("Bridge").objects.link(mo)
STATIC_BOX.append(box_obj("Bridge.MuralSlab", (-9.0, -7.9, -4.3), (-8.88, -0.7, 4.3), lin("8a7f6a"), get_mat("Slate"), "Bridge"))

# ------------------------------------------------------------------ 불꽃 (굴뚝·가로등·화로·불타는 지붕)
def flame_mesh():
    me = bpy.data.meshes.new("FlameMesh")
    bm = bmesh.new()
    for r, hh, dx, dy in ((1.0, 1.0, 0, 0), (0.6, 0.8, 0.4, 0.18), (0.55, 0.75, -0.33, -0.27)):
        bmesh.ops.create_cone(bm, cap_ends=False, segments=14, radius1=r, radius2=0.03, depth=hh, matrix=Matrix.Translation((dx, dy, hh / 2)))
    bm.to_mesh(me)
    bm.free()
    me.materials.append(M_FLAME)
    return me


FLAME_ME = flame_mesh()
flames = []
for i, (kind, p, r, hh) in enumerate(FLAME_SPOTS):
    ob = bpy.data.objects.new(f"FX_Flame.{kind}.{i}", FLAME_ME)
    ob.location = bpos(*p)
    ob.scale = (r, r, hh)
    ob["base_scale"] = [r, r, hh]
    ob["kind"] = kind
    ob.visible_shadow = False
    col_for("Flames").objects.link(ob)
    flames.append(ob.name)
# 불타는 지붕 (35~39): 동쪽 줄 z -125 ~ -45 집 지붕마다 큰 불꽃 2개
roof = []
for tag, (px, py, pz), (sx, sy, sz), q, nm in HOUSE_WALLS:
    if tag == "FireHouses" and (-125 < pz < -45) and (abs(px + 45.5) < 3 or abs(px + 74.3) < 3):
        top = sy + 2.0
        for j, dz in enumerate((-2.6, 2.4)):
            ob = bpy.data.objects.new(f"FX_RoofFire.{len(roof)}", FLAME_ME)
            ob.material_slots[0].link = "OBJECT"
            ob.material_slots[0].material = M_ROOFFIRE
            ob.location = bpos(px + (0.8 if j else -0.6), top - 1.0, pz + dz)
            ob.scale = (3.0, 3.0, 6.5 + j)
            ob.visible_shadow = False
            ob.hide_render = True
            col_for("Flames").objects.link(ob)
            roof.append(ob.name)
rfl = bpy.data.lights.new("RoofFireLight", "POINT")
rfl.color, rfl.energy, rfl.shadow_soft_size = (1.0, 0.45, 0.15), 0, 3.0
rfl.use_custom_distance, rfl.cutoff_distance = True, 90
rflo = bpy.data.objects.new("RoofFireLight", rfl)
rflo.location = bpos(-50, 26, -85)
col_for("Lights").objects.link(rflo)

# ------------------------------------------------------------------ 구름 (뭉게구름 덩어리, 가운데 강 위에 구멍: 카메라 통로)
M_CLOUD, b = new_mat("M_Cloud")
o = b.n("ShaderNodeOutputMaterial")
bs = b.n("ShaderNodeBsdfPrincipled")
storm = b.val(0.0, "STORM")
b.link(b.mix(storm, (0.92, 0.92, 0.94, 1), (0.22, 0.24, 0.28, 1)), bs.inputs["Base Color"])
bs.inputs["Roughness"].default_value = 1.0
b.link(b.mix(storm, (0.75, 0.8, 0.9, 1), (0.1, 0.11, 0.13, 1)), bs.inputs["Emission Color"])
bs.inputs["Emission Strength"].default_value = 0.25
bs.inputs["Subsurface Weight"].default_value = 0.0
b.link(bs.outputs["BSDF"], o.inputs["Surface"])
rnd = random.Random(21)
clouds = []
CLOUD_HOLE = (0.0, 60.0, 58.0)
tries = 0
while len(clouds) < 46 and tries < 5000:
    tries += 1
    x, z = rnd.uniform(-420, 420), rnd.uniform(-420, 420)
    if math.hypot(x - CLOUD_HOLE[0], z - CLOUD_HOLE[1]) < CLOUD_HOLE[2] + 45:
        continue
    if any(math.hypot(x - a, z - b2) < 105 for a, b2, _ in clouds):
        continue
    y = rnd.uniform(160, 185)
    clouds.append((x, z, y))
    bm = bmesh.new()
    for j in range(rnd.randint(5, 8)):
        r = rnd.uniform(14, 26)
        dx, dz = rnd.uniform(-30, 30), rnd.uniform(-22, 22)
        dy = rnd.uniform(-2, 8)
        bmesh.ops.create_icosphere(bm, subdivisions=3, radius=r,
                                   matrix=Matrix.Translation(bpos(dx, dy, dz)) @ Matrix.Diagonal((1.0, 1.0, 0.62, 1)))
    me = bpy.data.meshes.new("cloud")
    bm.to_mesh(me)
    bm.free()
    for p in me.polygons:
        p.use_smooth = True
    me.materials.append(M_CLOUD)
    ob = bpy.data.objects.new(f"Cloud.{len(clouds)}", me)
    ob.location = bpos(x, y, z)
    ob.visible_shadow = False
    col_for("Clouds").objects.link(ob)

# ------------------------------------------------------------------ 안개 (불 마을 주황 / 물 마을 파랑 물안개)
def vol_cube(name, lo, hi):
    ob = box_obj(name, lo, hi, (1, 1, 1), get_mat("SmoothPlastic"), "FX")
    ob.visible_shadow = False
    return ob


fog = vol_cube("FX_Fog", (-430, -9, -430), (430, 110, 430))
M_FOG, b = new_mat("M_Fog")
o = b.n("ShaderNodeOutputMaterial")
pv = b.n("ShaderNodeVolumePrincipled")
b.link(pv.outputs[0], o.inputs["Volume"])
pos = b.n("ShaderNodeNewGeometry").outputs["Position"]
sx_ = b.n("ShaderNodeSeparateXYZ")
b.link(pos, sx_.inputs[0])
side = b.mr(sx_.outputs["X"], -35, 35, smooth=True)
fd = b.val(0.0015, "FOG_D")
mist = b.val(1.0, "MIST")
fall = b.math("EXPONENT", b.math("MULTIPLY", sx_.outputs["Z"], -1 / 28.0))
lowmist = b.math("MULTIPLY", b.math("MULTIPLY", b.mr(sx_.outputs["Z"], 0.5, 7.0, 1.0, 0.0, smooth=True), side), b.math("MULTIPLY", mist, 0.012))
b.link(b.math("ADD", b.math("MULTIPLY", fall, fd), lowmist), pv.inputs["Density"])
fire_c = b.n("ShaderNodeRGB")
fire_c.name = "FOG_FIRE"
fire_c.outputs[0].default_value = (1.0, 0.62, 0.36, 1)
water_c = b.n("ShaderNodeRGB")
water_c.name = "FOG_WATER"
water_c.outputs[0].default_value = (0.62, 0.8, 1.0, 1)
b.link(b.mix(side, fire_c.outputs[0], water_c.outputs[0]), pv.inputs["Color"])
pv.inputs["Anisotropy"].default_value = 0.45
fog.material_slots[0].material = M_FOG

# 김 기둥 (볼륨)
steam = vol_cube("FX_Steam", (-1, 0, -1), (1, 2, 1))
M_STEAM, b = new_mat("M_Steam")
o = b.n("ShaderNodeOutputMaterial")
pv = b.n("ShaderNodeVolumePrincipled")
b.link(pv.outputs[0], o.inputs["Volume"])
T = time_node(b)
oc = b.n("ShaderNodeTexCoord").outputs["Object"]
sx_ = b.n("ShaderNodeSeparateXYZ")
b.link(oc, sx_.inputs[0])
hgt = b.mr(sx_.outputs["Z"], -0.5, 0.5, 0, 1)
cv = b.n("ShaderNodeCombineXYZ")
b.link(sx_.outputs["X"], cv.inputs[0])
b.link(sx_.outputs["Y"], cv.inputs[1])
r_ = b.math("DIVIDE", b.vmath("LENGTH", cv.outputs[0]), b.math("ADD", 0.18, b.math("MULTIPLY", hgt, 0.3)))
radial = b.mr(r_, 0.4, 1.0, 1.0, 0.0, smooth=True)
vert = b.math("MULTIPLY", b.mr(hgt, 0.0, 0.05, smooth=True), b.mr(hgt, 0.75, 1.0, 1.0, 0.0, smooth=True))
mv = b.vmath("ADD", b.vmath("MULTIPLY", oc, (3.0, 3.0, 6.0)), b.vmath("MULTIPLY", (0, 0, -1), b.math("MULTIPLY", T, 1.4)))
nz = b.noise(mv, 1.6, 6.0, 0.6, w=b.math("MULTIPLY", T, 0.3))
dens = b.math("MULTIPLY", b.math("MULTIPLY", b.mr(nz.outputs["Fac"], 0.35, 0.65), radial), vert)
b.link(b.math("MULTIPLY", dens, b.val(0.0, "STEAM_D")), pv.inputs["Density"])
pv.inputs["Color"].default_value = (0.97, 0.97, 0.98, 1)
pv.inputs["Anisotropy"].default_value = 0.3
steam.material_slots[0].material = M_STEAM
steam.hide_render = True


# ------------------------------------------------------------------ 점 입자 (비·불티·물방울·빛 구슬): 런타임이 점 위치를 매 프레임 씀
def points_obj(name, n, inst, mat, rnd_seed=1, rad=(1.0, 1.0)):
    """점마다 작은 모양(inst = ("ico", 반지름) 또는 ("cyl", 반지름, 길이))을 붙임. 점 위치는 런타임이 씀."""
    me = bpy.data.meshes.new(name)
    me.vertices.add(n)
    rr = random.Random(rnd_seed)
    me.attributes.new("rad", "FLOAT", "POINT").data.foreach_set("value", [rr.uniform(*rad) for _ in range(n)])
    ob = bpy.data.objects.new(name, me)
    col_for("FX").objects.link(ob)
    ng = bpy.data.node_groups.new(name + "_GN", "GeometryNodeTree")
    ng.interface.new_socket("Geometry", in_out="INPUT", socket_type="NodeSocketGeometry")
    ng.interface.new_socket("Geometry", in_out="OUTPUT", socket_type="NodeSocketGeometry")
    N, L = ng.nodes, ng.links
    gi, go = N.new("NodeGroupInput"), N.new("NodeGroupOutput")
    if inst[0] == "ico":
        sh = N.new("GeometryNodeMeshIcoSphere")
        sh.inputs["Radius"].default_value = inst[1]
        sh.inputs["Subdivisions"].default_value = inst[2] if len(inst) > 2 else 1
    else:
        sh = N.new("GeometryNodeMeshCylinder")
        sh.inputs["Vertices"].default_value = 4
        sh.inputs["Radius"].default_value = inst[1]
        sh.inputs["Depth"].default_value = inst[2]
    iop = N.new("GeometryNodeInstanceOnPoints")
    na = N.new("GeometryNodeInputNamedAttribute")
    na.data_type = "FLOAT"
    na.inputs["Name"].default_value = "rad"
    sm = N.new("GeometryNodeSetMaterial")
    sm.inputs["Material"].default_value = mat
    L.new(gi.outputs[0], iop.inputs["Points"])
    L.new(sh.outputs["Mesh"], iop.inputs["Instance"])
    L.new(na.outputs["Attribute"], iop.inputs["Scale"])
    L.new(iop.outputs["Instances"], sm.inputs["Geometry"])
    L.new(sm.outputs["Geometry"], go.inputs[0])
    ob.modifiers.new("GN", "NODES").node_group = ng
    ob.visible_shadow = False
    ob.hide_render = True
    return ob


points_obj("FX_Rain", 2200, ("cyl", 0.011, 1.2), emit_mat("M_Rain", (0.75, 0.85, 1.0, 1), 1.1, alpha=0.22), rnd_seed=3)
points_obj("FX_Embers", 220, ("ico", 1.0), emit_mat("M_Ember", (1.0, 0.42, 0.08, 1), 40.0), rnd_seed=4, rad=(0.03, 0.08))
points_obj("FX_Splash", 90, ("ico", 1.0), emit_mat("M_SplashMat", (0.6, 0.85, 1.0, 1), 3.0), rnd_seed=5, rad=(0.06, 0.13))
points_obj("FX_FlowO", 14, ("ico", 1.0), emit_mat("M_FlowO", (1.0, 0.45, 0.1, 1), 30.0), rnd_seed=6, rad=(0.09, 0.16))
# 김 뭉게 덩어리 (볼륨만으로는 흐릿해서): 흰 구름 재질 공 70개, 런타임이 위치·크기를 씀
M_PUFF, b = new_mat("M_Puff")
o = b.n("ShaderNodeOutputMaterial")
bs = b.n("ShaderNodeBsdfPrincipled")
bs.inputs["Base Color"].default_value = (0.96, 0.96, 0.97, 1)
bs.inputs["Roughness"].default_value = 1.0
bs.inputs["Emission Color"].default_value = (0.9, 0.92, 0.96, 1)
bs.inputs["Emission Strength"].default_value = 0.45
nz = b.noise(b.n("ShaderNodeNewGeometry").outputs["Position"], 1.2, 4.0)
bp = b.n("ShaderNodeBump")
bp.inputs["Strength"].default_value = 0.35
b.link(nz.outputs["Fac"], bp.inputs["Height"])
b.link(bp.outputs["Normal"], bs.inputs["Normal"])
b.link(bs.outputs["BSDF"], o.inputs["Surface"])
points_obj("FX_SteamPuffs", 80, ("ico", 1.0, 3), M_PUFF, rnd_seed=8, rad=(1.0, 1.0))
points_obj("FX_FlowB", 14, ("ico", 1.0), emit_mat("M_FlowB", (0.25, 0.6, 1.0, 1), 30.0), rnd_seed=7, rad=(0.09, 0.16))
for nm, col in (("FX_FlowLight", (1.0, 0.95, 0.9)),):
    ld = bpy.data.lights.new(nm, "POINT")
    ld.color, ld.energy, ld.shadow_soft_size = col, 0, 0.3
    ld.use_custom_distance, ld.cutoff_distance = True, 14
    lo_ = bpy.data.objects.new(nm, ld)
    col_for("Lights").objects.link(lo_)
# 마지막 빗방울 + 닿을 때 물결 고리
drop = bpy.data.objects.new("FX_Drop", MESH_SPHERE)
drop.scale = (0.32, 0.32, 0.42)
drop.color = (0.6, 0.85, 1.0, 1)
col_for("FX").objects.link(drop)
link_obj_mat(drop, emit_mat("M_DropMat", (0.65, 0.88, 1.0, 1), 4.0))
drop.hide_render = True
bm = bmesh.new()
bmesh.ops.create_cone(bm, cap_ends=False, segments=32, radius1=1.0, radius2=1.0, depth=0.04)
me = bpy.data.meshes.new("ring")
bm.to_mesh(me)
bm.free()
me.materials.append(emit_mat("M_Ring", (0.7, 0.9, 1.0, 1), 3.0, alpha=0.7))
ring = bpy.data.objects.new("FX_Ring", me)
col_for("FX").objects.link(ring)
ring.hide_render = True

# ------------------------------------------------------------------ 조명
lights = []
for i, e in enumerate([e for e in sec["L"].split(";") if e]):
    pos, colh, bright, rng, tag, pname, kind = e.split("|")
    rng = float(rng)
    ld = bpy.data.lights.new(f"L{i}", "POINT")
    ld.color = lin(colh)
    ld.energy = float(bright) * rng * rng * 2.0
    ld.shadow_soft_size = 0.6
    ld.use_custom_distance = True
    ld.cutoff_distance = rng * 2.5
    ld.use_shadow = i % 4 == 0
    ld["base_energy"] = ld.energy
    lo_ = bpy.data.objects.new(f"L{i}", ld)
    lo_.location = bpos(*map(float, pos.split(",")))
    lo_["tag"] = tag
    lo_["pname"] = pname
    col_for("Lights").objects.link(lo_)
    lights.append(lo_.name)
print("LIGHT TAGS", {t: sum(1 for n in lights if bpy.data.objects[n]["tag"] == t) for t in set(bpy.data.objects[n]["tag"] for n in lights)})
sun_d = bpy.data.lights.new("Sun", "SUN")
sun_d.angle = math.radians(2.5)
sun = bpy.data.objects.new("Sun", sun_d)
col_for("Lights").objects.link(sun)
moon_d = bpy.data.lights.new("Moon", "SUN")
moon_d.color = (0.55, 0.66, 1.0)
moon_d.angle = math.radians(3)
moon = bpy.data.objects.new("Moon", moon_d)
col_for("Lights").objects.link(moon)

# ------------------------------------------------------------------ 하늘 (모드별 색은 런타임이 바꿈)
world = bpy.data.worlds.new("Sky")
scene.world = world
world.use_nodes = True
nt = world.node_tree
for nd in list(nt.nodes):
    nt.nodes.remove(nd)
b = NB(nt)
wout = b.n("ShaderNodeOutputWorld")
tc = b.n("ShaderNodeTexCoord")
dirv = b.vmath("NORMALIZE", tc.outputs["Generated"])
sep = b.n("ShaderNodeSeparateXYZ")
b.link(dirv, sep.inputs[0])
zen = b.n("ShaderNodeRGB")
zen.name = "SKY_ZEN"
hor = b.n("ShaderNodeRGB")
hor.name = "SKY_HOR"
gnd = b.n("ShaderNodeRGB")
gnd.name = "SKY_GND"
up = b.mr(sep.outputs["Z"], 0.0, 0.55, smooth=True)
sky = b.mix(b.math("POWER", up, 0.7), hor.outputs[0], zen.outputs[0])
sky = b.mix(b.mr(sep.outputs["Z"], -0.02, -0.25, smooth=True), sky, gnd.outputs[0])
# 해/달 원반
sd = b.n("ShaderNodeCombineXYZ")
sd.name = "DISC_DIR"
dd = b.vmath("DOT_PRODUCT", dirv, sd.outputs[0])
disc = b.mr(dd, 0.99955, 0.99975, smooth=True)
glow = b.math("MULTIPLY", b.math("POWER", b.mr(dd, 0.9, 1.0), 6.0), 0.35)
dcol = b.n("ShaderNodeRGB")
dcol.name = "DISC_COL"
dstr = b.val(0.0, "DISC_STR")
dsum = b.math("MULTIPLY", b.math("ADD", disc, glow), dstr)
addd = b.n("ShaderNodeMix", data_type="RGBA", blend_type="ADD")
for s_ in addd.inputs:
    if s_.name == "Factor" and s_.type == "VALUE":
        b.link(dsum, s_)
    if s_.name == "A" and s_.type == "RGBA":
        b.link(sky, s_)
    if s_.name == "B" and s_.type == "RGBA":
        b.link(dcol.outputs[0], s_)
sky = next(s_ for s_ in addd.outputs if s_.name == "Result" and s_.type == "RGBA")
# 별
vor = b.n("ShaderNodeTexVoronoi")
vor.inputs["Scale"].default_value = 160
b.link(dirv, vor.inputs["Vector"])
star = b.math("MULTIPLY", b.mr(vor.outputs["Distance"], 0.12, 0.0, 0.0, 6.0), b.math("GREATER_THAN", next(s_ for s_ in vor.outputs if s_.name == "Color"), 0.94))
star = b.math("MULTIPLY", star, b.math("MULTIPLY", b.math("GREATER_THAN", sep.outputs["Z"], 0.05), b.val(0.0, "STARS")))
adds = b.n("ShaderNodeMix", data_type="RGBA", blend_type="ADD")
for s_ in adds.inputs:
    if s_.name == "Factor" and s_.type == "VALUE":
        b.link(star, s_)
    if s_.name == "A" and s_.type == "RGBA":
        b.link(sky, s_)
    if s_.name == "B" and s_.type == "RGBA":
        s_.default_value = (1.0, 0.95, 0.85, 1)
skyc = next(s_ for s_ in adds.outputs if s_.name == "Result" and s_.type == "RGBA")
bg_cam = b.n("ShaderNodeBackground")
b.link(skyc, bg_cam.inputs["Color"])
bg_cam.inputs["Strength"].default_value = 1.0
bg_lit = b.n("ShaderNodeBackground")
b.link(b.mix(0.5, hor.outputs[0], zen.outputs[0]), bg_lit.inputs["Color"])
amb = b.val(0.6, "AMB")
b.link(amb, bg_lit.inputs["Strength"])
lp = b.n("ShaderNodeLightPath")
mixs = b.n("ShaderNodeMixShader")
b.link(lp.outputs["Is Camera Ray"], mixs.inputs["Fac"])
b.link(bg_lit.outputs["Background"], mixs.inputs[1])
b.link(bg_cam.outputs["Background"], mixs.inputs[2])
b.link(mixs.outputs["Shader"], wout.inputs["Surface"])

# ------------------------------------------------------------------ 배우
rigs = {}
for line in sec["C"].split("\n"):
    if not line:
        continue
    f = line.split("|")
    if f[0] == "R":
        rigs[f[1]] = {"joints": {k: tuple(map(float, v.split(","))) for k, v in zip(("LA", "RA", "LL", "RL", "HD"), f[2:7])}, "parts": []}
    else:
        _, rname, g, pname, k, size, pos, q, col, rmat, tr = f
        rigs[rname]["parts"].append((g, pname, k, tuple(map(float, size.split(","))), tuple(map(float, pos.split(","))),
                                     tuple(map(float, q.split(","))), col, rmat, float(tr)))

# 물 사람 몸: 반투명 하늘색 유리
M_CWATER, b = new_mat("C_Water", "DITHERED")
o = b.n("ShaderNodeOutputMaterial")
bs = b.n("ShaderNodeBsdfPrincipled")
b.link(bs.outputs["BSDF"], o.inputs["Surface"])
oi = b.n("ShaderNodeObjectInfo")
lw = b.n("ShaderNodeLayerWeight")
lw.inputs["Blend"].default_value = 0.4
b.link(oi.outputs["Color"], bs.inputs["Base Color"])
b.link(b.math("MULTIPLY", oi.outputs["Alpha"], b.math("ADD", 0.62, b.math("MULTIPLY", lw.outputs["Facing"], 0.38))), bs.inputs["Alpha"])
bs.inputs["Roughness"].default_value = 0.05
bs.inputs["IOR"].default_value = 1.33
bs.inputs["Specular IOR Level"].default_value = 0.9
bs.inputs["Coat Weight"].default_value = 0.6
bs.inputs["Coat Roughness"].default_value = 0.03
b.link(oi.outputs["Color"], bs.inputs["Emission Color"])
b.link(b.math("ADD", 0.18, b.math("MULTIPLY", lw.outputs["Facing"], 0.5)), bs.inputs["Emission Strength"])
M_CWATER.use_backface_culling = False

HIDE_PARTS = {"Cap", "CapBill", "HatBand", "HatPuff", "HatBrim", "HatTop", "Brim", "Crown", "HatRibbon", "HairCap", "HairBack", "Bun"}
SKIN = {"Head", "LeftHand", "RightHand"}
FIRE_CLOTH = ["7a2414", "5a1c14", "8a3a12", "4a1a1e", "96401a", "6e2a10", "52281c", "84301c"]
WATER_CLOTH = ["4aa0e0", "3c88d0", "5ab8e8", "3a74c4", "62c0f0", "2f6cb8", "4c9ad8", "70c8f4"]
# 머리 위 물방울 (물 사람)
bm = bmesh.new()
bmesh.ops.create_uvsphere(bm, u_segments=20, v_segments=14, radius=0.5)
for v in bm.verts:
    if v.co.z > 0:
        k = v.co.z / 0.5
        v.co.x *= (1 - k) ** 1.1 + 0.02
        v.co.y *= (1 - k) ** 1.1 + 0.02
        v.co.z *= 1.0 + 1.2 * k
DROP_ME = bpy.data.meshes.new("HeadDrop")
bm.to_mesh(DROP_ME)
bm.free()
for p in DROP_ME.polygons:
    p.use_smooth = True
DROP_ME.materials.append(water_mat("M_HeadDrop", alpha=0.6, scale=1.5, wave=0.05))
# 하루 등불
M_LMETAL = get_mat("Metal")

cast_col = col_for("Cast")
chars = {}
for ci, (inst, (base, kind, cscale)) in enumerate(SH.CAST.items()):
    rig = rigs[base]
    parts = []
    head = None
    larm = None
    pal_i = ci % 8
    for i, (g, pname, k, (sx, sy, sz), pos, q, col, rmat, tr) in enumerate(rig["parts"]):
        if kind != "haru" and pname in HIDE_PARTS:
            continue
        bx, by, bz = sx, sz, sy
        transparent = tr > 0.05
        emit = 0.6 if rmat == "Neon" else 0.0
        c_lin = lin(col)
        alpha = (1 - tr) * (0.4 if tr >= 0.5 else 1.0) if transparent else 1.0
        if kind == "fire":
            if pname in SKIN:
                c_lin, emit = lin3(255, 150, 60), 2.4
            elif g in ("LL", "RL"):
                c_lin, emit = lin("2e1410"), 0.25
            elif pname in ("Moustache",):
                c_lin, emit = lin("2a1408"), 0.0
            elif pname.startswith("Apron") or pname.startswith("Lens") or pname in ("RimTop", "Bridge"):
                c_lin, emit = lin("4a2a1a") if pname.startswith("Apron") else c_lin, 0.1
            else:
                c_lin, emit = lin(FIRE_CLOTH[(pal_i + (1 if g in ("LA", "RA") else 0)) % 8]), 0.45
            mat = get_mat(rmat, transparent, True)
        elif kind == "water":
            if pname in SKIN:
                c_lin, alpha = lin3(150, 220, 255), 0.55
            elif g in ("LL", "RL"):
                c_lin, alpha = lin(WATER_CLOTH[(pal_i + 3) % 8]), 0.62
            else:
                c_lin, alpha = lin(WATER_CLOTH[pal_i]), 0.6
            mat = M_CWATER
        else:
            mat = get_mat(rmat, transparent, True)
        Rm = Matrix.Translation(bpos(*pos)) @ brot(*q).to_4x4()
        if k in ("B", "M", "H") and min(bx, by, bz) > 0.12:
            me = bpy.data.meshes.new(f"{inst}_{i}")
            me.from_pydata([(v[0] * bx, v[1] * by, v[2] * bz) for v in CUBE_V], [], CUBE_F)
            me.update()
            ob = bpy.data.objects.new(f"{inst}#{i}", me)
            bev = ob.modifiers.new("bevel", "BEVEL")
            if k == "H":
                bev.width, bev.segments = 0.32, 6
                for p in me.polygons:
                    p.use_smooth = True
            else:
                bev.width, bev.segments = min(0.09, min(bx, by, bz) * 0.25), 3
            bev.limit_method = "NONE"
            me.materials.append(mat)
            sc = (1.0, 1.0, 1.0)
        else:
            if k == "C":
                d = min(by, bz)
                by, bz = d, d
            ob = bpy.data.objects.new(f"{inst}#{i}", unit_mesh("B" if k in ("M", "H") else k))
            link_obj_mat(ob, mat)
            sc = (bx, by, bz)
        ob.color = (*c_lin, alpha)
        ob["emit"] = emit
        ob.hide_render = True
        if kind == "water":
            ob.visible_shadow = False
        cast_col.objects.link(ob)
        parts.append({"ob": ob.name, "g": g, "name": pname, "M": [list(r) for r in (Rm @ Matrix.Diagonal((*sc, 1)))],
                      "col": c_lin, "a": alpha})
        if k == "H" or pname == "Head":
            head = {"idx": len(parts) - 1, "size": (sx, sz, sy), "R": [list(r) for r in Rm]}
        if pname == "LeftLowerArm":
            larm = {"idx": len(parts) - 1, "size": (sx, sy, sz), "R": [list(r) for r in Rm]}
    pool = {"B": [], "C": []}
    for kk, cnt in (("B", 22), ("C", 10)):
        for j in range(cnt):
            ob = bpy.data.objects.new(f"{inst}#F{kk}{j}", unit_mesh(kk))
            link_obj_mat(ob, get_mat("SmoothPlastic", False, True))
            ob.hide_render = True
            cast_col.objects.link(ob)
            pool[kk].append(ob.name)
    extra = {}
    if kind == "fire":
        ob = bpy.data.objects.new(f"{inst}#FLAME", FLAME_ME)
        ob.hide_render = True
        ob.visible_shadow = False
        cast_col.objects.link(ob)
        extra["flame"] = ob.name
        ld = bpy.data.lights.new(f"{inst}#GLOW", "POINT")
        ld.color, ld.energy, ld.shadow_soft_size = (1.0, 0.55, 0.25), 0, 0.8
        ld.use_custom_distance, ld.cutoff_distance = True, 16
        ld.use_shadow = False
        lo_ = bpy.data.objects.new(f"{inst}#GLOW", ld)
        cast_col.objects.link(lo_)
        extra["glow"] = lo_.name
    elif kind == "water":
        ob = bpy.data.objects.new(f"{inst}#DROP", DROP_ME)
        ob.hide_render = True
        ob.visible_shadow = False
        cast_col.objects.link(ob)
        extra["drop"] = ob.name
    else:
        # 하루 등불: 손잡이 달린 쇠틀 + 빛나는 속 + 불빛
        bm = bmesh.new()
        for cx, cz in ((-0.24, -0.24), (0.24, -0.24), (-0.24, 0.24), (0.24, 0.24)):
            bmesh.ops.create_cube(bm, size=1.0, matrix=Matrix.Translation((cx, cz, 0)) @ Matrix.Diagonal((0.06, 0.06, 0.62, 1)))
        for zz in (-0.33, 0.33):
            bmesh.ops.create_cube(bm, size=1.0, matrix=Matrix.Translation((0, 0, zz)) @ Matrix.Diagonal((0.6, 0.6, 0.06, 1)))
        bmesh.ops.create_cube(bm, size=1.0, matrix=Matrix.Translation((0, 0, 0.5)) @ Matrix.Diagonal((0.06, 0.06, 0.3, 1)))
        me = bpy.data.meshes.new("lantern")
        bm.to_mesh(me)
        bm.free()
        me.materials.append(M_LMETAL)
        ob = bpy.data.objects.new(f"{inst}#LANTERN", me)
        ob.color = (0.12, 0.1, 0.08, 1)
        ob["emit"] = 0.0
        ob.hide_render = True
        cast_col.objects.link(ob)
        core = bpy.data.objects.new(f"{inst}#LCORE", MESH_SPHERE)
        link_obj_mat(core, emit_mat("M_LanternCore", (1.0, 0.72, 0.35, 1), 18.0))
        core.hide_render = True
        core.visible_shadow = False
        cast_col.objects.link(core)
        ld = bpy.data.lights.new(f"{inst}#LLIGHT", "POINT")
        ld.color, ld.energy, ld.shadow_soft_size = (1.0, 0.7, 0.38), 0, 0.15
        ld.use_custom_distance, ld.cutoff_distance = True, 30
        lo_ = bpy.data.objects.new(f"{inst}#LLIGHT", ld)
        cast_col.objects.link(lo_)
        extra.update({"lantern": ob.name, "lcore": core.name, "llight": lo_.name})
    J = {k: list(bpos(*v)) for k, v in rig["joints"].items()}
    chars[inst] = {"base": base, "kind": kind, "scale": cscale, "parts": parts, "head": head, "larm": larm, "pool": pool,
                   "joints": J, **extra}
    print("cast", inst, base, kind, len(parts))

# ------------------------------------------------------------------ 카메라
cam_d = bpy.data.cameras.new("FilmCam")
cam_d.sensor_fit = "HORIZONTAL"
cam_d.clip_start = 0.05
cam_d.clip_end = 5000
cam_d.dof.use_dof = True
cam = bpy.data.objects.new("FilmCam", cam_d)
scene.collection.objects.link(cam)
scene.camera = cam
fill_d = bpy.data.lights.new("CamFill", "AREA")
fill_d.energy, fill_d.size, fill_d.color = 70, 4, (0.95, 0.95, 1.0)
fill_d.use_custom_distance, fill_d.cutoff_distance, fill_d.use_shadow = True, 25, False
fill = bpy.data.objects.new("CamFill", fill_d)
fill.parent = cam
fill.location = (2.5, 1.8, 0.5)
col_for("Lights").objects.link(fill)
get_mat("Neon", False, True)
get_mat("SmoothPlastic", False, True)

scene["chars"] = json.dumps(chars)
scene["lights"] = json.dumps(lights)
scene["dyn"] = json.dumps({**dyn, "flames": flames, "roof": roof})

total = int(round(SH.TOTAL * 30))
scene.render.engine = "BLENDER_EEVEE"
ee = scene.eevee
ee.taa_render_samples = 24
ee.use_shadows = True
ee.use_raytracing = True
ee.use_fast_gi = True
scene.render.use_motion_blur = False
scene.render.resolution_x, scene.render.resolution_y = 1080, 1920
scene.render.resolution_percentage = 100
scene.render.fps = 30
scene.frame_start, scene.frame_end = 1, total
scene.render.filepath = os.path.join(FRAMES_DIR, "f")
scene.render.image_settings.file_format = "PNG"
try:
    scene.view_settings.view_transform = "AgX"
    scene.view_settings.look = "AgX - Medium High Contrast"
except Exception as e:
    print("color mgmt:", e)
try:
    ng = bpy.data.node_groups.new("FilmComp", "CompositorNodeTree")
    ng.interface.new_socket("Image", in_out="OUTPUT", socket_type="NodeSocketColor")
    rl = ng.nodes.new("CompositorNodeRLayers")
    gl = ng.nodes.new("CompositorNodeGlare")
    hs = ng.nodes.new("CompositorNodeHueSat")
    hs.name = "GRADE_HS"
    gout = ng.nodes.new("NodeGroupOutput")
    for nm, val in (("Type", "Bloom"), ("Quality", "High"), ("Threshold", 1.0), ("Strength", 0.5), ("Size", 0.8)):
        try:
            gl.inputs[nm].default_value = val
        except Exception as e:
            print("glare", nm, e)
    ng.links.new(rl.outputs["Image"], gl.inputs["Image"])
    ng.links.new(gl.outputs["Image"], hs.inputs[0])
    ng.links.new(hs.outputs[0], gout.inputs[0])
    scene.compositing_node_group = ng
    print("HS inputs", [s.name for s in hs.inputs])
except Exception as e:
    print("compositor:", e)
os.makedirs(FRAMES_DIR, exist_ok=True)
json.dump(REPORT, open(os.path.join(DIR, "build_report.json"), "w", encoding="utf-8"), ensure_ascii=False, indent=1)
bpy.ops.wm.save_as_mainfile(filepath=OUT_BLEND)
print("SAVED", OUT_BLEND, "objects", len(scene.objects), "frames", total)
