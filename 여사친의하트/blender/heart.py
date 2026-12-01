"""빨간 하트: 통통한 3D 하트 + 퐁(튀어나옴)·둥실·금·깨짐 애니메이션 (frame_change 에서 update(t) 호출)."""
import math
import random

import bmesh
import bpy
from mathutils import Vector

import pbr


def heart_mat(name="Heart", glow=1.2):
    m = bpy.data.materials.get(name)
    if m:
        return m
    m = pbr.flat_mat(name, pbr.srgb(196, 6, 26), 0.25, emit=pbr.srgb(230, 8, 34), emit_str=glow * 0.45, coat=0.5)
    bs = m.node_tree.nodes["Principled BSDF"]
    bs.inputs["Subsurface Weight"].default_value = 0.1
    return m


def crack_mat(name="HeartCrack"):
    return bpy.data.materials.get(name) or pbr.flat_mat(name, (0.02, 0.0, 0.0), 0.6)


def heart_mesh(name, size=0.3, depth=0.55, res=48):
    """하트 윤곽(16 sin^3 t …)을 앞뒤로 볼록하게 부풀린 메시. 정면 = -Y, 크기 = 폭 기준 m"""
    pts = []
    for i in range(res):
        t = 2 * math.pi * i / res
        x = 16 * math.sin(t) ** 3
        z = 13 * math.cos(t) - 5 * math.cos(2 * t) - 2 * math.cos(3 * t) - math.cos(4 * t)
        pts.append(Vector((x, 0, z + 2.5)) * (size / 34.0))
    bm = bmesh.new()
    rings = 7
    layers = []
    for k in range(rings + 1):
        a = k / rings * math.pi                # 0 앞 ~ pi 뒤
        s = math.sin(a) * 0.15 + 0.85 if 0 < k < rings else 0.0
        yy = -math.cos(a) * size * depth * 0.5
        sh = (math.sin(a)) ** 0.6
        ring = [bm.verts.new((p.x * sh, yy, p.z * sh + (1 - sh) * size * 0.05)) for p in pts]
        layers.append(ring)
    for k in range(rings):
        for i in range(res):
            j = (i + 1) % res
            bm.faces.new((layers[k][i], layers[k][j], layers[k + 1][j], layers[k + 1][i]))
    bmesh.ops.remove_doubles(bm, verts=bm.verts, dist=size * 0.002)
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
    me = bpy.data.meshes.new(name)
    bm.to_mesh(me)
    bm.free()
    me.polygons.foreach_set("use_smooth", [True] * len(me.polygons))
    return me


class Heart:
    """parent(머리 등) 위에 뜨는 하트. 시간 t(초) 로 상태 계산.
    born: 퐁 나타나는 시각, size: 최종 크기(m), lift: 뜨는 높이, crack_t: 금 가는 시각, break_t: 깨지는 시각, grow: (t0, t1, size2) 커짐"""

    def __init__(self, name, parent=None, offset=(0, 0, 0.62), size=0.32, born=0.0, crack_t=None, break_t=None,
                 grow=None, face_cam=None, glow=1.2, seed=0, lift=None, count=1):
        self.me = heart_mesh(name, 1.0)
        self.mat = heart_mat(glow=glow).copy()          # 하트마다 따로 (퐁 순간 빛 펄스)
        self.mat.name = name + "_mat"
        self.me.materials.append(self.mat)
        self.glow = glow
        self.sparks = []
        self.ob = bpy.data.objects.new(name, self.me)
        bpy.context.scene.collection.objects.link(self.ob)
        if parent is not None:
            self.ob.parent = parent
        self.offset = Vector(offset)
        self.size, self.born, self.crack_t, self.break_t, self.grow = size, born, crack_t, break_t, grow
        self.face_cam = face_cam
        self.lift = lift          # (t0, t1, dz): 위로 떠오름
        self.rng = random.Random(seed)
        self.shards = []
        self.cracks = None
        if crack_t is not None:
            self.cracks = self._make_cracks(name)
        if break_t is not None:
            self._make_shards(name)
        self._make_sparks(name)

    def _make_cracks(self, name):
        """앞면에 지그재그 검은 금 (얇은 판 조각들) — 하트 자식"""
        bm = bmesh.new()
        rng = self.rng
        p = Vector((0.02, -0.29, 0.42))
        for k in range(6):
            q = p + Vector((rng.uniform(-0.12, 0.12), 0, -0.12))
            d = (q - p)
            n = Vector((-d.z, 0, d.x)).normalized() * 0.012
            vs = [bm.verts.new(p - n), bm.verts.new(p + n), bm.verts.new(q + n), bm.verts.new(q - n)]
            bm.faces.new(vs)
            p = q
        me = bpy.data.meshes.new(name + "_crack")
        bm.to_mesh(me)
        bm.free()
        me.materials.append(crack_mat())
        ob = bpy.data.objects.new(name + "_crack", me)
        bpy.context.scene.collection.objects.link(ob)
        ob.parent = self.ob
        ob.hide_render = True
        return ob

    def _make_shards(self, name):
        rng = self.rng
        for k in range(14):
            bm = bmesh.new()
            r = bmesh.ops.create_icosphere(bm, subdivisions=0, radius=1.0)
            for v in r["verts"]:
                v.co = Vector((v.co.x * rng.uniform(0.06, 0.14), v.co.y * 0.05, v.co.z * rng.uniform(0.06, 0.14)))
            me = bpy.data.meshes.new(f"{name}_sh{k}")
            bm.to_mesh(me)
            bm.free()
            me.materials.append(heart_mat())
            ob = bpy.data.objects.new(f"{name}_sh{k}", me)
            bpy.context.scene.collection.objects.link(ob)
            ob.hide_render = True
            a = rng.uniform(0, 2 * math.pi)
            vel = Vector((math.cos(a) * rng.uniform(0.6, 1.4), rng.uniform(-0.5, 0.5), math.sin(a) * rng.uniform(0.4, 1.4) + 0.6))
            start = Vector((rng.uniform(-0.3, 0.3), 0, rng.uniform(0.05, 0.6)))
            spin = Vector((rng.uniform(-9, 9), rng.uniform(-9, 9), rng.uniform(-9, 9)))
            self.shards.append((ob, start, vel, spin))

    def _make_sparks(self, name):
        """퐁 순간 사방으로 퍼지는 작은 반짝이 8개"""
        sm = bpy.data.materials.get("HeartSpark") or pbr.flat_mat("HeartSpark", (1.0, 0.8, 0.85), 0.3, emit=(1.0, 0.75, 0.82), emit_str=6.0)
        for k in range(8):
            bm = bmesh.new()
            bmesh.ops.create_icosphere(bm, subdivisions=1, radius=1.0)
            me = bpy.data.meshes.new(f"{name}_sp{k}")
            bm.to_mesh(me)
            bm.free()
            me.materials.append(sm)
            ob = bpy.data.objects.new(f"{name}_sp{k}", me)
            bpy.context.scene.collection.objects.link(ob)
            ob.parent = self.ob.parent
            ob.hide_render = True
            a = 2 * math.pi * k / 8
            self.sparks.append((ob, Vector((math.cos(a), 0, math.sin(a)))))

    def world_anchor(self):
        par = self.ob.parent
        return (par.matrix_world @ self.offset) if par else self.offset

    def update(self, t, cam=None):
        u = t - self.born
        if u < 0:
            self.ob.hide_render = True
            for ob, *_ in self.shards:
                ob.hide_render = True
            return
        # 퐁: 0 -> 1.45 -> 1 (0.3초), 둥실 — 잘 보이게 크게 튀어나옴
        if u < 0.22:
            k = u / 0.22
            pop = math.sin(k * math.pi * 0.5) * 1.45
        elif u < 0.5:
            pop = 1.45 - (u - 0.22) / 0.28 * 0.45
        else:
            pop = 1.0
        size = self.size
        if self.grow:
            g0, g1, s2 = self.grow
            if t > g0:
                k = min(1.0, (t - g0) / max(0.01, g1 - g0))
                k = k * k * (3 - 2 * k)
                size = self.size + (s2 - self.size) * k
        bob = math.sin(u * 2.6) * 0.03 * size / 0.32
        if self.lift and t > self.lift[0]:
            k = min(1.0, (t - self.lift[0]) / max(0.01, self.lift[1] - self.lift[0]))
            bob += self.lift[2] * (k * k * (3 - 2 * k))
        s = size * pop
        broken = self.break_t is not None and t >= self.break_t
        bs_ = self.mat.node_tree.nodes["Principled BSDF"]
        bs_.inputs["Emission Strength"].default_value = self.glow * 0.45 * (1 + 4.0 * max(0.0, 1 - u / 0.5))   # 퐁 순간 번쩍
        for ob, d in self.sparks:
            w = u
            ob.hide_render = not (0 <= w < 0.45) or broken
            if not ob.hide_render:
                r_ = size * (0.6 + 2.2 * w)
                ob.location = self.offset + d * r_ * 1.0 + Vector((0, 0, size * 0.1))
                s2 = size * 0.07 * (1 - w / 0.45)
                ob.scale = (s2, s2, s2)
        self.ob.hide_render = broken
        self.ob.scale = (s, s, s)
        self.ob.location = self.offset + Vector((0, 0, bob)) if self.ob.parent else self.offset + Vector((0, 0, bob))
        # 정면이 카메라를 보게 (z축 회전만)
        if cam is not None and self.ob.parent is not None:
            wp = self.world_anchor()
            d = cam.matrix_world.translation - wp
            yaw_w = math.atan2(-d.x, d.y) + math.pi
            par_yaw = self.ob.parent.matrix_world.to_euler().z
            self.ob.rotation_euler = (0, 0, yaw_w - par_yaw + math.pi)
        elif cam is not None:
            d = cam.matrix_world.translation - self.offset
            self.ob.rotation_euler = (0, 0, math.atan2(-d.x, d.y) + math.pi + math.pi)
        if self.cracks is not None:
            self.cracks.hide_render = not (t >= self.crack_t) or broken
        if self.shards:
            base = self.ob.matrix_world.copy() if not broken else None
            for ob, st, vel, spin in self.shards:
                if not broken:
                    ob.hide_render = True
                    continue
                w = t - self.break_t
                if w > 1.2:
                    ob.hide_render = True
                    continue
                ob.hide_render = False
                anchor = self.world_anchor()
                ob.location = anchor + st * size + vel * w * size * 3 + Vector((0, 0, -4.9 * w * w * size))
                ob.rotation_euler = tuple(spin * w)
                sc_ = size * 3 * max(0.0, 1 - w / 1.2)
                ob.scale = (sc_, sc_, sc_)
