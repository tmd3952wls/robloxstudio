"""화려한 효과: 유리 파편 폭발/공중 회전, 빛 알갱이 소용돌이, 떠다니는 생일 촛불, 색종이, 체크 바닥.
모든 효과는 tick(t) 함수를 돌려주고, mary.py 의 tickers 에 넣어 절대 시각 t(초)로 움직인다."""
import math
import random

import bpy
from mathutils import Euler, Vector

from mary_world import MS, M, pbr


def _col(name):
    c = bpy.data.collections.get(name) or bpy.data.collections.new(name)
    if c.name not in bpy.context.scene.collection.children:
        bpy.context.scene.collection.children.link(c)
    return c


def _emit(name, rgb, strength):
    m = bpy.data.materials.get(name)
    if m:
        return m
    return pbr.flat_mat(name, rgb, 0.5, emit=rgb, emit_str=strength)


def checker_mat(name="BathChecker", a=(0.82, 0.8, 0.76), b=(0.035, 0.035, 0.045), scale=0.5):
    m = bpy.data.materials.get(name)
    if m:
        return m
    m = bpy.data.materials.new(name)
    m.use_nodes = True
    nt = m.node_tree
    bs = nt.nodes["Principled BSDF"]
    tc = nt.nodes.new("ShaderNodeTexCoord")
    ck = nt.nodes.new("ShaderNodeTexChecker")
    ck.inputs["Scale"].default_value = 1.0 / scale
    ck.inputs["Color1"].default_value = a + (1,)
    ck.inputs["Color2"].default_value = b + (1,)
    mp = nt.nodes.new("ShaderNodeMapping")
    mp.inputs["Scale"].default_value = (0.5, 0.5, 0.5)
    nt.links.new(tc.outputs["Object"], mp.inputs[0])
    nt.links.new(mp.outputs[0], ck.inputs["Vector"])
    nt.links.new(ck.outputs["Color"], bs.inputs["Base Color"])
    bs.inputs["Roughness"].default_value = 0.12
    try:
        bs.inputs["Coat Weight"].default_value = 0.5
    except Exception:
        pass
    return m


def _glass_shard_mat():
    m = bpy.data.materials.get("ShardGlass")
    if m:
        return m
    m = bpy.data.materials.new("ShardGlass")
    m.use_nodes = True
    bs = m.node_tree.nodes["Principled BSDF"]
    bs.inputs["Base Color"].default_value = (0.9, 0.93, 1.0, 1)
    bs.inputs["Metallic"].default_value = 1.0
    bs.inputs["Roughness"].default_value = 0.04
    bs.inputs["Emission Color"].default_value = (0.75, 0.85, 1.0, 1)
    bs.inputs["Emission Strength"].default_value = 0.2       # 어두운 욕실에서도 반짝이게
    return m


def _tri(mb, mat, size, rnd):
    pts = []
    for k in range(3):
        a = 2 * math.pi * k / 3 + rnd.uniform(-0.5, 0.5)
        r = size * rnd.uniform(0.5, 1.0)
        pts.append((r * math.cos(a), 0.0, r * math.sin(a)))
    mb.poly(mat, pts)
    mb.poly(mat, pts[::-1])


class Shards:
    """유리 파편. explode(t0, origin, dir) 로 터지거나, orbit(center) 로 공중에서 천천히 돔."""

    def __init__(self, name, n=40, size=(0.03, 0.09), seed=1):
        rnd = random.Random(seed)
        col = _col("FX")
        mat = _glass_shard_mat()
        self.obs = []
        self.data = []
        for i in range(n):
            mb = MS.MB()
            _tri(mb, "g", rnd.uniform(*size), rnd)
            ob = mb.build(f"{name}_{i}", {"g": mat}, col)
            ob.hide_render = True
            self.obs.append(ob)
            self.data.append(dict(
                u=Vector((rnd.uniform(-1, 1), rnd.uniform(-1, 1), rnd.uniform(-1, 1))).normalized(),
                sp=rnd.uniform(0.6, 1.0), spin=Vector((rnd.uniform(-9, 9), rnd.uniform(-9, 9), rnd.uniform(-9, 9))),
                r=rnd.uniform(0.35, 1.0), a0=rnd.uniform(0, 2 * math.pi), h=rnd.uniform(-0.5, 0.5),
                w=rnd.uniform(0.25, 0.6) * (1 if rnd.random() < 0.8 else -1), rot0=Euler((rnd.uniform(0, 6), rnd.uniform(0, 6), rnd.uniform(0, 6)))))

    def explode(self, t0, origin, direction=(-1, 0, 0), speed=6.0, spread=0.7, gravity=3.5, t_end=1e9, slow=None):
        """origin 에서 direction 쪽으로 원뿔처럼 터짐. slow=(ta,tb,k): ta~tb 사이 느려짐(슬로모션 느낌)"""
        o, d = Vector(origin), Vector(direction).normalized()

        def tick(t):
            for ob, p in zip(self.obs, self.data):
                if t < t0 or t > t_end:
                    ob.hide_render = True
                    continue
                ob.hide_render = False
                dt = t - t0
                if slow:
                    ta, tb, k = slow
                    dt = min(dt, ta - t0) + k * max(0.0, min(t, tb) - ta) + max(0.0, t - tb) if t > ta else dt
                v = (d + p["u"] * spread).normalized() * speed * p["sp"]
                ob.location = o + v * dt + Vector((0, 0, -0.5 * gravity * dt * dt))
                ob.rotation_euler = Euler((p["rot0"].x + p["spin"].x * dt, p["rot0"].y + p["spin"].y * dt, p["rot0"].z + p["spin"].z * dt))
        return tick

    def orbit(self, center, radius=1.0, height=0.6, t_in=0.0, t_out=1e9, fade=0.6):
        """center 둘레를 천천히 도는 파편 (공중에 떠 있는 깨진 유리)"""
        c = Vector(center)

        def tick(t):
            k = max(0.0, min(1.0, (t - t_in) / fade)) * max(0.0, min(1.0, (t_out - t) / fade))
            for ob, p in zip(self.obs, self.data):
                ob.hide_render = k <= 0.001
                a = p["a0"] + p["w"] * t
                r = radius * p["r"]
                ob.location = c + Vector((math.cos(a) * r, math.sin(a) * r, p["h"] * height + 0.06 * math.sin(t * 1.3 + p["a0"])))
                ob.rotation_euler = Euler((p["rot0"].x + 0.4 * t * p["spin"].x / 9, p["rot0"].y + 0.3 * t, p["rot0"].z + 0.5 * t * p["spin"].z / 9))
                ob.scale = (k, k, k)
        return tick


class Motes:
    """빛 알갱이 소용돌이 (유령 기운·마법 가루). level(t) 0~1 로 크기 조절"""

    def __init__(self, name, n=80, rgb=(1.0, 0.15, 0.12), strength=30.0, size=(0.005, 0.014), seed=2):
        rnd = random.Random(seed)
        col = _col("FX")
        mat = _emit(f"{name}_M", rgb, strength)
        self.mat = mat
        self.obs, self.data = [], []
        for i in range(n):
            bpy.ops.mesh.primitive_ico_sphere_add(subdivisions=1, radius=rnd.uniform(*size))
            ob = bpy.context.active_object
            ob.name = f"{name}_{i}"
            ob.data.materials.append(mat)
            for c in ob.users_collection:
                c.objects.unlink(ob)
            col.objects.link(ob)
            ob.hide_render = True
            self.obs.append(ob)
            self.data.append(dict(a0=rnd.uniform(0, 2 * math.pi), r=rnd.uniform(0.2, 1.0), z=rnd.uniform(0, 1),
                                  w=rnd.uniform(0.6, 1.6), ph=rnd.uniform(0, 6.3), tw=rnd.uniform(3, 9)))

    def swirl(self, center, radius=1.0, height=2.0, speed=1.0, rise=0.0, level=lambda t: 1.0, twinkle=True, suck=None):
        """center 바닥 기준 원통 소용돌이. rise: 위로 흐르는 속도. suck=(t0,t1,point): 한 점으로 빨려 들어감"""
        c = Vector(center)

        def tick(t):
            lv = level(t)
            for ob, p in zip(self.obs, self.data):
                if lv <= 0.001:
                    ob.hide_render = True
                    continue
                ob.hide_render = False
                a = p["a0"] + p["w"] * speed * t / max(0.3, p["r"])
                r = radius * p["r"]
                z = (p["z"] + rise * t * 0.1) % 1.0
                pos = c + Vector((math.cos(a) * r, math.sin(a) * r, z * height))
                if suck:
                    t0, t1, pt = suck
                    k = max(0.0, min(1.0, (t - t0) / (t1 - t0)))
                    k = k * k
                    pos = pos.lerp(Vector(pt), k)
                ob.location = pos
                s = lv * ((0.55 + 0.45 * math.sin(t * p["tw"] + p["ph"])) if twinkle else 1.0)
                ob.scale = (s, s, s)
        return tick

    def burst(self, t0, origin, speed=2.5, drag=1.6, t_end=1e9, gravity=0.0):
        """한 점에서 사방으로 퍼지는 반짝이"""
        o = Vector(origin)

        def tick(t):
            for ob, p in zip(self.obs, self.data):
                if t < t0 or t > t_end:
                    ob.hide_render = True
                    continue
                ob.hide_render = False
                dt = t - t0
                d = Vector((math.cos(p["a0"]) * math.sin(p["ph"] / 2), math.sin(p["a0"]) * math.sin(p["ph"] / 2), math.cos(p["ph"] / 2)))
                dist = speed * p["w"] / drag * (1 - math.exp(-drag * dt))
                ob.location = o + d * dist + Vector((0, 0, -0.5 * gravity * dt * dt))
                s = max(0.0, 1.0 - dt / 2.5) * (0.6 + 0.4 * math.sin(t * p["tw"] + p["ph"]))
                ob.scale = (s, s, s)
        return tick


class FloatCandles:
    """떠다니는 생일 촛불 (불꽃은 발광, 빛은 가운데 몇 개만)"""

    def __init__(self, name, n=24, seed=4):
        rnd = random.Random(seed)
        col = _col("FX")
        cols = [(250, 240, 230), (250, 170, 200), (150, 200, 250), (250, 220, 120), (180, 240, 190)]
        flame = _emit("FloatFlame", (1.0, 0.62, 0.22), 25.0)
        self.obs, self.flames, self.data = [], [], []
        for i in range(n):
            wax = M(f"FloatWax{i % 5}", cols[i % 5], 0.4)
            h = rnd.uniform(0.18, 0.3)
            mb = MS.MB()
            mb.cyl("w", (0, 0, h / 2), 0.03, h, 14)
            for k in range(3):                                   # 줄무늬
                mb.cyl("s", (0, 0, h * (0.25 + 0.25 * k)), 0.031, 0.015, 14)
            ob = mb.build(f"{name}_{i}", {"w": wax, "s": M("FloatStripe", (255, 255, 255), 0.4)}, col)
            bpy.ops.mesh.primitive_uv_sphere_add(segments=10, ring_count=6, radius=0.02)
            fl = bpy.context.active_object
            fl.name = f"{name}_fl{i}"
            fl.scale = (1, 1, 2.2)
            fl.data.materials.append(flame)
            for c in fl.users_collection:
                c.objects.unlink(fl)
            col.objects.link(fl)
            fl.parent = ob
            fl.location = (0, 0, h + 0.045)
            ob.hide_render = fl.hide_render = True
            self.obs.append(ob)
            self.flames.append(fl)
            self.data.append(dict(a0=rnd.uniform(0, 2 * math.pi), r=rnd.uniform(0.5, 1.0), z=rnd.uniform(0.0, 1.0),
                                  w=rnd.uniform(0.15, 0.35), ph=rnd.uniform(0, 6.3), order=rnd.random()))
        self.lights = []
        for k in range(3):
            L = bpy.data.lights.new(f"{name}_glow{k}", "POINT")
            L.color, L.shadow_soft_size, L.energy = (1.0, 0.7, 0.4), 0.6, 0.0
            lo = bpy.data.objects.new(f"{name}_glow{k}", L)
            col.objects.link(lo)
            self.lights.append(lo)

    def float(self, center, radius=1.6, z0=1.0, height=1.2, t_in=0.0, t_spread=2.5, t_out=1e9, energy=60.0, blow=None):
        """t_in 부터 t_spread 초 동안 하나씩 나타남. blow=t: 그 순간 불꽃이 모두 꺼짐"""
        c = Vector(center)

        def tick(t):
            vis = 0
            for ob, fl, p in zip(self.obs, self.flames, self.data):
                ta = t_in + p["order"] * t_spread
                k = max(0.0, min(1.0, (t - ta) / 0.5)) * max(0.0, min(1.0, (t_out - t) / 0.5))
                if k <= 0.001:
                    ob.hide_render = fl.hide_render = True
                    continue
                vis += 1
                ob.hide_render = False
                fl.hide_render = blow is not None and t >= blow
                a = p["a0"] + p["w"] * t
                r = radius * p["r"]
                ob.location = c + Vector((math.cos(a) * r, math.sin(a) * r, z0 + p["z"] * height + 0.05 * math.sin(t * 1.7 + p["ph"]) - 0.4 * (1 - k)))
                ob.scale = (k, k, k)
                fl.scale = (1, 1, 2.2 * (1 + 0.15 * math.sin(t * 17 + p["ph"])))
            frac = vis / max(1, len(self.obs))
            on = 0.0 if (blow is not None and t >= blow) else 1.0
            for i, lo in enumerate(self.lights):
                a = 2 * math.pi * i / 3 + 0.2 * t
                lo.location = c + Vector((math.cos(a) * radius * 0.6, math.sin(a) * radius * 0.6, z0 + height * 0.5))
                lo.data.energy = energy * frac * on
        return tick


class Confetti:
    """색종이 (위에서 팔랑팔랑 떨어짐, burst 로 한 점에서 터질 수도)"""

    def __init__(self, name, n=120, seed=5):
        rnd = random.Random(seed)
        col = _col("FX")
        cols = [(240, 60, 80), (60, 160, 250), (250, 210, 50), (90, 210, 120), (240, 120, 220), (255, 255, 255)]
        mats = [M(f"Confetti{i}", c, 0.5) for i, c in enumerate(cols)]
        self.obs, self.data = [], []
        for i in range(n):
            mb = MS.MB()
            mb.box("c", (0, 0, 0), (0.035, 0.002, 0.022))
            ob = mb.build(f"{name}_{i}", {"c": mats[i % len(mats)]}, col)
            ob.hide_render = True
            self.obs.append(ob)
            self.data.append(dict(x=rnd.uniform(-1, 1), y=rnd.uniform(-1, 1), z=rnd.uniform(0, 1), v=rnd.uniform(0.35, 0.7),
                                  ph=rnd.uniform(0, 6.3), sp=rnd.uniform(4, 10), u=Vector((rnd.uniform(-1, 1), rnd.uniform(-1, 1), rnd.uniform(0.3, 1.2)))))

    def fall(self, center, size=(3.0, 3.0), top=2.6, t_in=0.0, t_out=1e9):
        c = Vector(center)

        def tick(t):
            for ob, p in zip(self.obs, self.data):
                if t < t_in or t > t_out:
                    ob.hide_render = True
                    continue
                ob.hide_render = False
                z = top - ((p["z"] * top + p["v"] * (t - t_in)) % top)
                ob.location = c + Vector((p["x"] * size[0] / 2 + 0.08 * math.sin(t * 2 + p["ph"]), p["y"] * size[1] / 2, z))
                ob.rotation_euler = (t * p["sp"], t * p["sp"] * 0.7 + p["ph"], p["ph"])
        return tick

    def burst(self, t0, origin, speed=4.0, gravity=2.2, drag=1.2, t_end=1e9):
        o = Vector(origin)

        def tick(t):
            for ob, p in zip(self.obs, self.data):
                if t < t0 or t > t_end:
                    ob.hide_render = True
                    continue
                ob.hide_render = False
                dt = t - t0
                v = p["u"].normalized() * speed * (0.5 + 0.5 * p["v"] / 0.7)
                dist = (1 - math.exp(-drag * dt)) / drag
                ob.location = o + v * dist + Vector((0.06 * math.sin(t * 3 + p["ph"]), 0, -0.5 * gravity * max(0, dt - 0.3) ** 2 * 0.35))
                if ob.location.z < 0.01:
                    ob.location.z = 0.01
                ob.rotation_euler = (t * p["sp"], t * p["sp"] * 0.7, p["ph"])
        return tick
