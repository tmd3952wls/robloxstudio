"""침대 밑 괴물 Bumble — 파란 털(파티클 헤어), 커다란 노란 눈, 지퍼 이빨, 긴 발톱, 작은 뿔.
make_bumble(name, loc, yaw, scale, gray) -> Bumble 객체 (root, body, arms[-1/1], legs[-1/1], lids, mouth_open 등 움직일 부품)
로블록스 세계에 어울리게 몸통은 둥근 상자(베벨), 털은 짧고 촘촘하게.
"""
import math

import bpy
from mathutils import Vector


def _mat(name, rgb, rough=0.5, emit=None, emit_str=0.0, metal=0.0, coat=0.0):
    m = bpy.data.materials.get(name) or bpy.data.materials.new(name)
    m.use_nodes = True
    b = m.node_tree.nodes["Principled BSDF"]
    b.inputs["Base Color"].default_value = (*(c / 255 for c in rgb), 1)
    b.inputs["Roughness"].default_value = rough
    b.inputs["Metallic"].default_value = metal
    b.inputs["Coat Weight"].default_value = coat
    if emit:
        b.inputs["Emission Color"].default_value = (*(c / 255 for c in emit), 1)
        b.inputs["Emission Strength"].default_value = emit_str
    return m


def _fur_mat(name, rgb, gray=0.0):
    """털 재질: 뿌리 쪽 진하고 끝은 밝게 + (지쳤을 때) 회색 얼룩"""
    m = bpy.data.materials.get(name) or bpy.data.materials.new(name)
    m.use_nodes = True
    nt = m.node_tree
    for n in list(nt.nodes):
        nt.nodes.remove(n)
    out = nt.nodes.new("ShaderNodeOutputMaterial")
    hb = nt.nodes.new("ShaderNodeBsdfHairPrincipled")
    hb.parametrization = "COLOR"
    hb.inputs["Roughness"].default_value = 0.45
    hb.inputs["Radial Roughness"].default_value = 0.6
    hb.inputs["Coat"].default_value = 0.1
    base = Vector([c / 255 for c in rgb])
    # 회색 얼룩: 노이즈 텍스처로 섞음
    tc = nt.nodes.new("ShaderNodeTexCoord")
    nz = nt.nodes.new("ShaderNodeTexNoise")
    nz.inputs["Scale"].default_value = 4.0
    nz.inputs["Detail"].default_value = 2.0
    nt.links.new(tc.outputs["Object"], nz.inputs["Vector"])
    cr = nt.nodes.new("ShaderNodeValToRGB")
    cr.color_ramp.elements[0].position = 0.62 - 0.12 * gray
    cr.color_ramp.elements[1].position = 0.66 - 0.12 * gray
    nt.links.new(nz.outputs["Fac"], cr.inputs["Fac"])
    mix = nt.nodes.new("ShaderNodeMix")
    mix.data_type = "RGBA"
    mix.inputs["A"].default_value = (*base, 1)
    mix.inputs["B"].default_value = (0.55, 0.57, 0.62, 1)
    mul = nt.nodes.new("ShaderNodeMath")
    mul.operation = "MULTIPLY"
    mul.inputs[1].default_value = 1.0 if gray > 0 else 0.0
    nt.links.new(cr.outputs["Color"], mul.inputs[0])
    nt.links.new(mul.outputs[0], mix.inputs["Factor"])
    nt.links.new(mix.outputs["Result"], hb.inputs["Color"])
    nt.links.new(hb.outputs[0], out.inputs["Surface"])
    return m


def _rbox(name, size, loc, mat, col, bevel=0.12, parent=None, segs=4):
    bpy.ops.mesh.primitive_cube_add(size=1, location=loc)
    o = bpy.context.active_object
    o.name = name
    o.scale = size
    bpy.ops.object.transform_apply(location=False, rotation=False, scale=True)
    bv = o.modifiers.new("bev", "BEVEL")
    bv.width = bevel
    bv.segments = segs
    bv.limit_method = "NONE"
    o.data.materials.append(mat)
    for p in o.data.polygons:
        p.use_smooth = True
    _relink(o, col)
    if parent:
        o.parent = parent
        o.matrix_parent_inverse = parent.matrix_world.inverted()
    return o


def _relink(o, col):
    for c in list(o.users_collection):
        c.objects.unlink(o)
    col.objects.link(o)


def _fur(o, mat, density=2600, length=0.075, seed=1):
    """파티클 헤어 털 (짧고 촘촘, 살짝 곱슬)"""
    # 베벨을 실제 면으로 굳혀야 털이 둥근 모서리에도 남
    bpy.context.view_layer.objects.active = o
    for md in list(o.modifiers):
        bpy.ops.object.modifier_apply(modifier=md.name)
    o.data.materials.append(mat)
    slot = len(o.data.materials)
    ps = o.modifiers.new("fur", "PARTICLE_SYSTEM").particle_system
    st = ps.settings
    st.type = "HAIR"
    st.count = density
    st.hair_length = length
    st.use_advanced_hair = False
    st.material = slot
    st.child_type = "INTERPOLATED"
    st.child_percent = 14
    st.rendered_child_count = 14
    st.child_length = 0.9
    st.child_length_threshold = 0.3
    st.roughness_1 = 0.012
    st.roughness_2 = 0.02
    st.roughness_endpoint = 0.01
    st.kink = "CURL"
    st.kink_amplitude = 0.004
    st.kink_frequency = 3.0
    st.root_radius = 0.6
    st.tip_radius = 0.05
    st.radius_scale = 0.006
    st.use_hair_bspline = True
    st.display_step = 3
    st.render_step = 4
    ps.seed = seed
    return ps


class Bumble:
    def __init__(self, name="Bumble", loc=(0, 0, 0), yaw=0.0, scale=1.0, gray=0.0, fur=True):
        self.name = name
        col = bpy.data.collections.new(name)
        bpy.context.scene.collection.children.link(col)
        self.col = col
        blue = (18, 72, 214)
        skin = _mat(f"{name}_skin", (14, 52, 170), 0.6)                 # 털 아래 피부 (털 사이로 보임)
        belly = _mat(f"{name}_belly", (120, 176, 250), 0.7)
        fur_m = _fur_mat(f"{name}_fur", blue, gray)
        fur_b = _fur_mat(f"{name}_furB", (90, 150, 245), gray * 0.5)
        eye_w = _mat(f"{name}_eyeY", (255, 190, 0), 0.3, emit=(255, 170, 0), emit_str=0.35, coat=0.3)
        pupil = _mat(f"{name}_pupil", (10, 8, 12), 0.2, coat=1.0)
        hl = _mat(f"{name}_hl", (255, 255, 255), 0.1, emit=(255, 255, 255), emit_str=3.0)
        mouth = _mat(f"{name}_mouth", (40, 6, 24), 0.6)
        tooth = _mat(f"{name}_tooth", (250, 248, 236), 0.25, coat=0.6)
        zipm = _mat(f"{name}_zip", (200, 204, 212), 0.2, metal=1.0)
        claw = _mat(f"{name}_claw", (236, 228, 206), 0.35, coat=0.5)
        horn = _mat(f"{name}_horn", (150, 96, 214), 0.45, coat=0.3)
        lid = _mat(f"{name}_lid", (14, 52, 170), 0.7)

        root = bpy.data.objects.new(f"{name}_root", None)
        col.objects.link(root)
        self.root = root
        # 몸통 (머리와 한 덩어리 — 둥근 상자). 원점 = 발 사이 바닥
        BW, BD, BH, Z0 = 1.05, 0.8, 1.05, 0.34
        body = _rbox(f"{name}_body", (BW, BD, BH), (0, 0, Z0 + BH / 2), skin, col, bevel=0.3, parent=root, segs=5)
        self.body = body
        # 배 (밝은 털 판)
        bel = _rbox(f"{name}_bellyP", (0.5, 0.06, 0.26), (0, -BD / 2 - 0.01, Z0 + 0.17), belly, col, bevel=0.025, parent=body, segs=3)
        # 눈: 커다란 노란 눈 두 개 (몸통 위쪽 앞면)
        self.eyes, self.lids, self.pupils = [], [], []
        ez = Z0 + BH * 0.72
        for s in (-1, 1):
            bpy.ops.mesh.primitive_uv_sphere_add(radius=0.2, location=(s * 0.24, -BD / 2 + 0.05, ez), segments=32, ring_count=16)
            e = bpy.context.active_object
            e.name = f"{name}_eye{s}"
            e.scale = (1.0, 0.55, 1.12)
            e.data.materials.append(eye_w)
            bpy.ops.object.shade_smooth()
            _relink(e, col)
            e.parent = body
            e.matrix_parent_inverse = body.matrix_world.inverted()
            # 세로로 긴 동공 (고양이 눈 느낌 → 놀라면 둥글게 커짐)
            bpy.ops.mesh.primitive_uv_sphere_add(radius=0.07, location=(s * 0.24, -BD / 2 - 0.055, ez), segments=24, ring_count=12)
            p = bpy.context.active_object
            p.name = f"{name}_pupil{s}"
            p.scale = (0.75, 0.3, 1.5)
            p.data.materials.append(pupil)
            bpy.ops.object.shade_smooth()
            _relink(p, col)
            p.parent = e
            p.matrix_parent_inverse = e.matrix_world.inverted()
            bpy.ops.mesh.primitive_uv_sphere_add(radius=0.022, location=(s * 0.24 + 0.05, -BD / 2 - 0.085, ez + 0.08), segments=12, ring_count=8)
            h = bpy.context.active_object
            h.name = f"{name}_hl{s}"
            h.data.materials.append(hl)
            _relink(h, col)
            h.parent = e
            h.matrix_parent_inverse = e.matrix_world.inverted()
            # 눈꺼풀 (위에서 내려옴: scale.z 로 감기)
            lo = bpy.data.objects.new(f"{name}_lidpiv{s}", None)
            col.objects.link(lo)
            lo.location = (s * 0.24, -BD / 2 + 0.05, ez + 0.23)
            lo.parent = body
            lo.matrix_parent_inverse = body.matrix_world.inverted()
            l_ = _rbox(f"{name}_lid{s}", (0.44, 0.26, 0.46), (s * 0.24, -BD / 2 + 0.02, ez + 0.23 - 0.23), lid, col, bevel=0.12, parent=lo, segs=4)
            lo.scale.z = 1e-3
            l_.hide_render = True
            self.eyes.append(e)
            self.pupils.append(p)
            self.lids.append(lo)
        # 입: 지퍼처럼 맞물린 이빨 (위아래 번갈아)
        mz = Z0 + BH * 0.36
        mp = bpy.data.objects.new(f"{name}_mouthpiv", None)
        col.objects.link(mp)
        mp.location = (0, -BD / 2, mz)
        mp.parent = body
        mp.matrix_parent_inverse = body.matrix_world.inverted()
        self.mouth = mp
        mo = _rbox(f"{name}_mouthIn", (0.66, 0.05, 0.1), (0, -BD / 2 - 0.005, mz), mouth, col, bevel=0.04, parent=mp, segs=3)
        self.mouth_in = mo
        self.teeth_top, self.teeth_bot = [], []
        n = 11
        for i in range(n):
            x = -0.3 + 0.6 * i / (n - 1)
            top = i % 2 == 0
            t_ = _rbox(f"{name}_tooth{i}", (0.05, 0.04, 0.07), (x, -BD / 2 - 0.03, mz + (0.018 if top else -0.018)), tooth, col, bevel=0.012, parent=mp, segs=2)
            (self.teeth_top if top else self.teeth_bot).append(t_)
        # 지퍼 손잡이 (입 오른쪽 끝, 은색 — "Teeth like a zipper")
        zp = _rbox(f"{name}_zipPull", (0.05, 0.02, 0.12), (0.37, -BD / 2 - 0.04, mz - 0.04), zipm, col, bevel=0.01, parent=mp, segs=2)
        _rbox(f"{name}_zipHead", (0.07, 0.035, 0.05), (0.35, -BD / 2 - 0.035, mz + 0.0), zipm, col, bevel=0.01, parent=mp, segs=2)
        # 뿔 두 개 (작고 둥근 보라)
        for s in (-1, 1):
            bpy.ops.mesh.primitive_cone_add(radius1=0.075, radius2=0.012, depth=0.22, location=(s * 0.32, 0.0, Z0 + BH + 0.06), vertices=16)
            hn = bpy.context.active_object
            hn.name = f"{name}_horn{s}"
            hn.rotation_euler = (0, s * math.radians(-18), 0)
            hn.data.materials.append(horn)
            bpy.ops.object.shade_smooth()
            _relink(hn, col)
            hn.parent = body
            hn.matrix_parent_inverse = body.matrix_world.inverted()
        # 팔 (어깨 피벗) + 긴 발톱 3개
        self.arms, self.claws = {}, {}
        for s in (-1, 1):
            pv = bpy.data.objects.new(f"{name}_arm{s}", None)
            col.objects.link(pv)
            pv.location = (s * (BW / 2 + 0.06), 0, Z0 + BH * 0.62)
            pv.parent = body
            pv.matrix_parent_inverse = body.matrix_world.inverted()
            ar = _rbox(f"{name}_armM{s}", (0.2, 0.22, 0.6), (s * (BW / 2 + 0.06), 0, Z0 + BH * 0.62 - 0.3), skin, col, bevel=0.09, parent=pv, segs=4)
            cl = []
            for k in (-1, 0, 1):
                bpy.ops.mesh.primitive_cone_add(radius1=0.03, radius2=0.004, depth=0.26,
                                                location=(s * (BW / 2 + 0.06) + k * 0.06, -0.05, Z0 + BH * 0.62 - 0.68), vertices=12)
                c = bpy.context.active_object
                c.name = f"{name}_claw{s}{k}"
                c.rotation_euler = (math.radians(180 - 14), 0, 0)
                c.data.materials.append(claw)
                bpy.ops.object.shade_smooth()
                _relink(c, col)
                c.parent = pv
                c.matrix_parent_inverse = pv.matrix_world.inverted()
                cl.append(c)
            self.arms[s] = pv
            self.claws[s] = cl
            setattr(self, f"_arm_mesh{s}", ar)
        # 다리 (짧고 통통) + 발가락 발톱
        self.legs = {}
        for s in (-1, 1):
            pv = bpy.data.objects.new(f"{name}_leg{s}", None)
            col.objects.link(pv)
            pv.location = (s * 0.27, 0, Z0 + 0.05)
            pv.parent = root
            lg = _rbox(f"{name}_legM{s}", (0.3, 0.34, 0.4), (s * 0.27, -0.02, 0.2), skin, col, bevel=0.1, parent=pv, segs=4)
            for k in (-1, 0, 1):
                bpy.ops.mesh.primitive_cone_add(radius1=0.025, radius2=0.004, depth=0.1, location=(s * 0.27 + k * 0.08, -0.22, 0.03), vertices=10)
                c = bpy.context.active_object
                c.name = f"{name}_toe{s}{k}"
                c.rotation_euler = (math.radians(90), 0, 0)
                c.data.materials.append(claw)
                _relink(c, col)
                c.parent = pv
                c.matrix_parent_inverse = pv.matrix_world.inverted()
            self.legs[s] = pv
            setattr(self, f"_leg_mesh{s}", lg)
        body.parent = root
        # 털: 몸통·팔·다리 (배는 밝은 털)
        if fur:
            _fur(body, fur_m, density=5200, length=0.08, seed=1)
            _fur(bel, fur_b, density=500, length=0.05, seed=2)
            for s in (-1, 1):
                _fur(getattr(self, f"_arm_mesh{s}"), fur_m, density=900, length=0.065, seed=3 + s)
                _fur(getattr(self, f"_leg_mesh{s}"), fur_m, density=700, length=0.06, seed=6 + s)
            self._hide_fur_on_face()
        root.location = loc
        root.rotation_euler.z = yaw
        root.scale = (scale, scale, scale)

    def _hide_fur_on_face(self):
        """눈·입 앞쪽 털은 짧게: 정점 그룹으로 털 밀도를 줄임"""
        o = self.body
        vg = o.vertex_groups.new(name="fur_density")
        mw = o.matrix_world
        for v in o.data.vertices:
            p = v.co
            w = 1.0
            # 앞면(-y)에서 눈·입 영역이면 털 없음
            if p.y < -0.25:
                for ex in (-0.24, 0.24):
                    if (p.x - ex) ** 2 / 0.27 ** 2 + (p.z - (0.34 + 1.05 * 0.72)) ** 2 / 0.3 ** 2 < 1:
                        w = 0.0
                if abs(p.x) < 0.42 and abs(p.z - (0.34 + 1.05 * 0.36)) < 0.12:
                    w = 0.0
            vg.add([v.index], w, "REPLACE")
        o.particle_systems[0].vertex_group_density = "fur_density"

    # ---------------------------------------------------------------- 표정·동작
    def blink(self, k):
        """0 = 뜸, 1 = 감음"""
        for l in self.lids:
            l.scale.z = max(1e-3, k)
            for c in l.children:
                c.hide_render = k < 0.02

    def mouth_open(self, k):
        """0 닫힘(지퍼 맞물림) ~ 1 크게 벌림 (비명·포효)"""
        if not hasattr(self, "_tz"):
            self._tz = {t.name: t.location.z for t in self.teeth_top + self.teeth_bot}
        for t in self.teeth_top:
            t.location.z = self._tz[t.name] + 0.09 * k
        for t in self.teeth_bot:
            t.location.z = self._tz[t.name] - 0.09 * k
        self.mouth_in.scale.z = 1.0 + 2.6 * k

    def pupils_size(self, k):
        """1 = 기본(세로로 김), 2 = 겁먹어 동그랗게 커짐, 0.5 = 가늘게"""
        for p in self.pupils:
            p.scale = (0.75 * k if k > 1 else 0.75, 0.3, 1.5 if k <= 1 else 1.5 * (1 + 0.15 * (k - 1)))
            if k > 1:
                p.scale.x = 0.75 + 0.6 * (k - 1)


def make_bumble(name="Bumble", loc=(0, 0, 0), yaw=0.0, scale=1.0, gray=0.0, fur=True):
    return Bumble(name, loc, yaw, scale, gray, fur)
