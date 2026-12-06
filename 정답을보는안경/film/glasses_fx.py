"""정답을 보는 안경 — 화려한 연출 부품 + 새 세트 (2026-12-05 SensBlox 수준 화려함 요구).
부품: spot(빛줄기용 스포트), haze(고른 안개), dust(떠다니는 먼지·빛 입자), fairy_lights, holo_ring, skyline(창밖 야경), moon,
      rain_streaks, plants, glow_grid(빛 격자 바닥), glyph_cloud(떠다니는 수식).
세트: stairwell(달빛 계단참), desk_night(밤 책상), notice_hall(성적 게시판 복도), bathroom(욕실 거울), lens_world(렌즈 속 세계),
      그리고 기존 세트 꾸미기: dress_hall_night, dress_classroom(day/memory/bright), dress_kitchen, dress_bedroom, dress_garden.
"""
import math
import random

import bpy
from mathutils import Vector, Matrix

import glasses_world as GW
from glasses_world import M, T, emit_mat, glass_mat, MS, W, R_


def link(ob):
    bpy.context.scene.collection.objects.link(ob)
    return ob


# ------------------------------------------------------------------ 빛
def dim(mat_name, k):
    m = bpy.data.materials.get(mat_name)
    if m:
        m.node_tree.nodes["Principled BSDF"].inputs["Emission Strength"].default_value = k


def grade(look_name="AgX - Punchy", contrast=None):
    sc = bpy.context.scene
    try:
        sc.view_settings.look = look_name
    except TypeError:
        pass


def fix_glass():
    """유리(창·책상 상판·트로피 장)는 그림자를 만들지 않게 -> 창밖 햇빛·달빛 빛줄기가 방 안까지 들어옴 (Cycles 는 굴절 유리 뒤를 그림자로 막음)"""
    for o in bpy.data.objects:
        if o.type != "MESH":
            continue
        if any(sl.material and ("Glass" in sl.material.name) for sl in o.material_slots):
            if all(sl.material and ("Glass" in sl.material.name) for sl in o.material_slots):
                o.visible_shadow = False


def spot(name, loc, target, energy, angle_deg=30.0, blend=0.35, color=(1, 1, 1), radius=0.05):
    ld = bpy.data.lights.new(name, "SPOT")
    ld.energy, ld.color = energy, color
    ld.spot_size, ld.spot_blend = R_(angle_deg), blend
    ld.shadow_soft_size = radius
    ob = bpy.data.objects.new(name, ld)
    ob.location = loc
    d = (Vector(target) - Vector(loc)).normalized()
    ob.rotation_euler = Vector((0, 0, -1)).rotation_difference(d).to_euler()
    return link(ob)


def haze(lo, hi, density=0.02, color=(1, 1, 1), anisotropy=0.55, name="Haze"):
    """방 안 고른 옅은 안개 (빛줄기가 보이게)"""
    me = bpy.data.meshes.new(name)
    x0, y0, z0 = lo
    x1, y1, z1 = hi
    v = [(x0, y0, z0), (x1, y0, z0), (x1, y1, z0), (x0, y1, z0), (x0, y0, z1), (x1, y0, z1), (x1, y1, z1), (x0, y1, z1)]
    f = [(0, 3, 2, 1), (4, 5, 6, 7), (0, 1, 5, 4), (1, 2, 6, 5), (2, 3, 7, 6), (3, 0, 4, 7)]
    me.from_pydata(v, [], f)
    ob = bpy.data.objects.new(name, me)
    link(ob)
    m = bpy.data.materials.new(name)
    m.use_nodes = True
    nt = m.node_tree
    for n in list(nt.nodes):
        nt.nodes.remove(n)
    out = nt.nodes.new("ShaderNodeOutputMaterial")
    pv = nt.nodes.new("ShaderNodeVolumePrincipled")
    pv.inputs["Density"].default_value = density
    pv.inputs["Color"].default_value = tuple(color) + (1,)
    pv.inputs["Anisotropy"].default_value = anisotropy
    nt.links.new(pv.outputs[0], out.inputs["Volume"])
    me.materials.append(m)
    ob.visible_shadow = False
    return ob


def dust(center, size, n=500, name="Dust", rgb=(255, 240, 210), strength=2.5, r=(0.002, 0.005), seed=3):
    """떠다니는 먼지·빛 입자 (작은 발광 상자). 반환 obj — 컷에서 천천히 움직이면 됨"""
    m = emit_mat(f"{name}_m", rgb, strength)
    mb = MS.MB()
    rnd = random.Random(seed)
    for _ in range(n):
        p = (center[0] + rnd.uniform(-0.5, 0.5) * size[0], center[1] + rnd.uniform(-0.5, 0.5) * size[1], center[2] + rnd.uniform(-0.5, 0.5) * size[2])
        s = rnd.uniform(*r)
        mb.box("d", p, (s, s, s), MS.rotz(rnd.uniform(0, 3)))
    ob = mb.build(name, {"d": m})
    ob.visible_shadow = False
    return ob


def fairy_lights(p0, p1, n=24, sag=0.25, rgb=(255, 210, 140), strength=12.0, name="Fairy"):
    bulb = emit_mat(f"{name}_bulb", rgb, strength)
    wire = M("FairyWire", (40, 40, 36), 0.6)
    mb = MS.MB()
    p0, p1 = Vector(p0), Vector(p1)
    prev = None
    for k in range(n + 1):
        u = k / n
        p = p0.lerp(p1, u) - Vector((0, 0, sag * 4 * u * (1 - u)))
        if prev is not None:
            mid, d = (p + prev) / 2, (p - prev)
            rot = Vector((1, 0, 0)).rotation_difference(d.normalized()).to_matrix()
            mb.box("w", tuple(mid), (d.length, 0.004, 0.004), rot)
        if 0 < k < n:
            mb.box("b", tuple(p - Vector((0, 0, 0.02))), (0.022, 0.022, 0.03))
        prev = p
    return mb.build(name, {"w": wire, "b": bulb})


def holo_ring(name, center, r, thick=0.012, rgb=(90, 200, 255), strength=8.0, rot=(0, 0, 0), dashes=0):
    """홀로그램 고리 (dashes>0 이면 끊어진 점선 고리)"""
    m = emit_mat(f"{name}_m", rgb, strength)
    mb = MS.MB()
    segs = 96
    for k in range(segs):
        if dashes and (k * dashes // segs) % 2 == 1:
            continue
        a0 = 2 * math.pi * k / segs
        a1 = 2 * math.pi * (k + 1) / segs
        p0 = Vector((r * math.cos(a0), r * math.sin(a0), 0))
        p1 = Vector((r * math.cos(a1), r * math.sin(a1), 0))
        mid, d = (p0 + p1) / 2, p1 - p0
        mb.box("r", tuple(mid), (d.length * 1.05, thick, thick * 0.4), MS.rotz(math.atan2(d.y, d.x)))
    ob = mb.build(name, {"r": m})
    ob.location, ob.rotation_euler = center, rot
    ob.visible_shadow = False
    return ob


def window_grid_mat(name, lit=(255, 200, 120), frac=0.45, strength=4.0, scale=6.0, body=(20, 24, 34)):
    """건물 창 불빛 (벽돌 텍스처로 창 격자, 노이즈로 켜진 창만)"""
    mm = bpy.data.materials.get(name)
    if mm:
        return mm
    mm = bpy.data.materials.new(name)
    mm.use_nodes = True
    nt = mm.node_tree
    bs = nt.nodes["Principled BSDF"]
    tc = nt.nodes.new("ShaderNodeTexCoord")
    br = nt.nodes.new("ShaderNodeTexBrick")
    br.inputs["Scale"].default_value = scale
    br.inputs["Mortar Size"].default_value = 0.25
    br.inputs["Brick Width"].default_value = 0.6
    br.inputs["Row Height"].default_value = 0.5
    br.offset = 0.0
    nt.links.new(tc.outputs["Object"], br.inputs["Vector"])
    nz = nt.nodes.new("ShaderNodeTexWhiteNoise")
    nz.noise_dimensions = "3D"
    fl = nt.nodes.new("ShaderNodeVectorMath")
    fl.operation = "SNAP"
    fl.inputs[1].default_value = (1 / scale * 0.6, 1 / scale * 0.5, 1 / scale * 0.5)
    nt.links.new(tc.outputs["Object"], fl.inputs[0])
    nt.links.new(fl.outputs[0], nz.inputs["Vector"])
    gt = nt.nodes.new("ShaderNodeMath")
    gt.operation = "GREATER_THAN"
    gt.inputs[1].default_value = 1 - frac
    nt.links.new(nz.outputs["Value"], gt.inputs[0])
    inv = nt.nodes.new("ShaderNodeMath")
    inv.operation = "SUBTRACT"
    inv.inputs[0].default_value = 1.0
    nt.links.new(br.outputs["Fac"], inv.inputs[1])
    mul = nt.nodes.new("ShaderNodeMath")
    mul.operation = "MULTIPLY"
    nt.links.new(inv.outputs[0], mul.inputs[0])
    nt.links.new(gt.outputs[0], mul.inputs[1])
    s2 = nt.nodes.new("ShaderNodeMath")
    s2.operation = "MULTIPLY"
    s2.inputs[1].default_value = strength
    nt.links.new(mul.outputs[0], s2.inputs[0])
    bs.inputs["Base Color"].default_value = tuple(GW.pbr.srgb(*body)) + (1,)
    bs.inputs["Emission Color"].default_value = tuple(GW.pbr.srgb(*lit)) + (1,)
    nt.links.new(s2.outputs[0], bs.inputs["Emission Strength"])
    bs.inputs["Roughness"].default_value = 0.4
    return mm


def skyline(x0, x1, y, depth=40.0, seed=4, name="Sky", lit=(255, 200, 120), h=(8, 60), rot_z=0.0, origin=(0, 0, 0)):
    """창밖 야경 건물들 (y 에서 y+depth 쪽, 바닥 z=-6)"""
    rnd = random.Random(seed)
    mm = window_grid_mat(f"{name}_win", lit)
    mb = MS.MB()
    x = x0
    while x < x1:
        w = rnd.uniform(4, 11)
        hh = rnd.uniform(*h)
        yy = y + rnd.uniform(0, depth)
        mb.box("b", (x + w / 2, yy, -6 + hh / 2), (w, rnd.uniform(5, 12), hh))
        if rnd.random() < 0.3:
            mb.box("b", (x + w / 2, yy, -6 + hh + 1.5), (w * 0.4, 3, 3))
        x += w + rnd.uniform(0.5, 3)
    ob = mb.build(name, {"b": mm})
    ob.location, ob.rotation_euler = origin, (0, 0, rot_z)
    return ob


def moon(loc, r=6.0, strength=6.0, name="Moon"):
    m = emit_mat(f"{name}_m", (235, 240, 255), strength)
    bpy.ops.mesh.primitive_uv_sphere_add(radius=r, location=loc, segments=48, ring_count=24)
    ob = bpy.context.object
    ob.name = name
    ob.data.materials.append(m)
    halo = emit_mat(f"{name}_halo", (120, 150, 230), 0.6)
    bpy.ops.mesh.primitive_uv_sphere_add(radius=r * 1.6, location=Vector(loc) + Vector((0, 2.0, 0)), segments=32, ring_count=16)
    h = bpy.context.object
    h.name = name + "_halo"
    hm = halo.copy()
    hm.name = name + "_halo_t"
    h.data.materials.append(hm)
    bs = hm.node_tree.nodes["Principled BSDF"]
    bs.inputs["Alpha"].default_value = 0.25
    h.visible_shadow = False
    return ob


def rain_streaks(lo, hi, n=900, name="Rain", rgb=(190, 210, 255), strength=0.8, seed=6):
    m = emit_mat(f"{name}_m", rgb, strength)
    mb = MS.MB()
    rnd = random.Random(seed)
    for _ in range(n):
        p = (rnd.uniform(lo[0], hi[0]), rnd.uniform(lo[1], hi[1]), rnd.uniform(lo[2], hi[2]))
        mb.box("r", p, (0.004, 0.004, rnd.uniform(0.25, 0.5)))
    ob = mb.build(name, {"r": m})
    ob.visible_shadow = False
    return ob


def plants(spots, name="Plant"):
    """화분 + CC0 풀/고사리 (spots: [(x,y,z,scale)])"""
    pot = M("PotWhite", (236, 232, 224), 0.35, coat=0.4)
    soil = M("PotSoil", (60, 40, 30), 0.9)
    for k, (x, y, z, s) in enumerate(spots):
        mb = MS.MB()
        mb.cyl("p", (x, y, z + 0.16 * s), 0.16 * s, 0.32 * s, 20, r2=0.12 * s)
        mb.cyl("s", (x, y, z + 0.31 * s), 0.145 * s, 0.02, 20)
        mb.build(f"{name}{k}_pot", {"p": pot, "s": soil}, bevel=0.01)
        try:
            GW.gltf("fern_02" if k % 2 == 0 else "shrub_02", (x, y, z + 0.3 * s), rot_z=k * 1.3, scale=0.55 * s if k % 2 == 0 else 0.35 * s)
        except Exception as e:
            print("plant fail", e)


def glyph_cloud(center, size, n=120, rgb=(90, 200, 255), strength=5.0, seed=9, name="Glyph", words=None):
    """떠다니는 수식·숫자 (발광 글자). 반환 [obj]"""
    words = words or ["x=7", "y²", "x²", "3/4", "A", "B", "a+b", "12", "40", "?", "=", "C", "D", "7", "100", "x", "%", "2x+1", "9", "42"]
    m = emit_mat(f"{name}_m{rgb}", rgb, strength)
    rnd = random.Random(seed)
    obs = []
    for i in range(n):
        p = (center[0] + rnd.uniform(-0.5, 0.5) * size[0], center[1] + rnd.uniform(-0.5, 0.5) * size[1], center[2] + rnd.uniform(-0.5, 0.5) * size[2])
        o = GW.text(rnd.choice(words), rnd.uniform(0.12, 0.45), m, f"{name}{i}", p, rot=(R_(90), 0, R_(rnd.uniform(-40, 40))), extrude=0.0)
        o.visible_shadow = False
        obs.append(o)
    return obs


def glow_grid(name, size=60.0, cell=1.0, rgb=(60, 170, 255), strength=3.0, z=0.0):
    """끝없는 빛 격자 바닥 (렌즈 속 세계)"""
    line = emit_mat(f"{name}_line", rgb, strength)
    base = M(f"{name}_base", (4, 8, 16), 0.08, coat=1.0)
    mb = MS.MB()
    mb.box("b", (0, 0, z - 0.02), (size, size, 0.04))
    n = int(size / cell)
    for k in range(n + 1):
        c = -size / 2 + k * cell
        mb.box("l", (c, 0, z + 0.001), (0.018, size, 0.002))
        mb.box("l", (0, c, z + 0.001), (size, 0.018, 0.002))
    return mb.build(name, {"b": base, "l": line})


# ------------------------------------------------------------------ 새 세트: 달빛 계단참
STAIR = dict(x0=-4.5, x1=4.5, y0=-3.0, y1=3.2, h=6.5)


def stairwell(name="Stair"):
    """넓은 계단참: 북쪽(y=+3.2) 벽 전체가 아치형 큰 창 (밖에 거대한 보름달 + 도시 야경). 동쪽으로 올라가는 계단, 서쪽으로 내려가는 계단.
    분실물 상자는 계단참 구석 (x=-3.4, y=2.4)"""
    S = STAIR
    x0, x1, y0, y1, h = S["x0"], S["x1"], S["y0"], S["y1"], S["h"]
    R = {}
    wall = M(f"{name}_wall", (214, 210, 200), 0.7)
    trim = M(f"{name}_trim", (36, 44, 60), 0.5)
    floor = W.tile_mat(f"{name}_floor", (40, 48, 64), (28, 32, 44), 0.6, 0.06)    # 반짝이는 짙은 타일 (달빛 반사)
    step = T(f"{name}_step", "dark_wooden_planks", 1.0, tint=(0.8, 0.7, 0.6))
    steel = M(f"{name}_rail", (200, 204, 212), 0.2, metal=1.0)
    mb = MS.MB()
    mb.box("fl", (0, 0, -0.05), (x1 - x0, y1 - y0, 0.1))
    mb.box("wl", (0, y0 - 0.06, h / 2), (x1 - x0, 0.12, h))
    mb.box("wl", (x0 - 0.06, 0, h / 2), (0.12, y1 - y0, h))
    mb.box("wl", (x1 + 0.06, 0, h / 2), (0.12, y1 - y0, h))
    mb.box("wl", (0, 0, h + 0.05), (x1 - x0, y1 - y0, 0.1))
    # 창 벽: 아치형 큰 창 (x -2.8~2.8, z 0.5~5.6, 위쪽 반원)
    wx, wz0, wz1 = 2.8, 0.5, 4.4
    mb.box("wl", (0, y1 + 0.1, wz0 / 2), (x1 - x0, 0.2, wz0))
    mb.box("wl", ((x0 - wx) / 2, y1 + 0.1, h / 2), (-wx - x0, 0.2, h))
    mb.box("wl", ((x1 + wx) / 2, y1 + 0.1, h / 2), (x1 - wx, 0.2, h))
    # 반원 위쪽 벽 (계단식으로 채움)
    for k in range(40):
        xa = -wx + (k + 0.5) * 2 * wx / 40
        top = wz1 + math.sqrt(max(0, wx * wx - xa * xa)) * 0.62
        mb.box("wl", (xa, y1 + 0.1, (top + h) / 2), (2 * wx / 40 + 0.005, 0.2, h - top))
    # 창살 (세로 5, 가로 3) + 반원 창살
    for k in range(-2, 3):
        mb.box("tr", (k * wx / 2.5, y1 + 0.04, (wz0 + wz1) / 2 + 0.4), (0.07, 0.1, wz1 - wz0 + 0.8))
    for zz in (wz0 + 1.3, wz0 + 2.6, wz1):
        mb.box("tr", (0, y1 + 0.04, zz), (2 * wx, 0.1, 0.07))
    for k in range(48):
        a0, a1 = math.pi * k / 48, math.pi * (k + 1) / 48
        p0 = Vector((wx * math.cos(a0), 0, wz1 + wx * 0.62 * math.sin(a0)))
        p1 = Vector((wx * math.cos(a1), 0, wz1 + wx * 0.62 * math.sin(a1)))
        mid, d = (p0 + p1) / 2, p1 - p0
        mb.box("tr", (mid.x, y1 + 0.03, mid.z), (d.length + 0.01, 0.12, 0.1), MS.roty(-math.atan2(d.z, d.x)))
    mb.box("tr", (0, y1 - 0.1, wz0 - 0.02), (2 * wx + 0.3, 0.4, 0.06))          # 창턱
    # 올라가는 계단 (동쪽, +x 로 올라감 — 계단참은 z=0)
    for k in range(10):
        mb.box("st", (2.2 + k * 0.32, -1.8, 0.09 * (k + 1)), (0.32, 1.6, 0.18 * (k + 1)))
    # 내려가는 계단 (서쪽)
    for k in range(6):
        mb.box("st", (-2.4 - k * 0.32, -1.8, -0.09 - k * 0.18), (0.32, 1.6, 0.18))
    mb.box("fl", (-3.6, -1.8, -0.6), (1.8, 1.6, 0.1))
    # 난간 (계단 따라)
    for k in range(11):
        x = 2.05 + k * 0.32
        mb.cyl("rl", (x, -1.0, 0.18 * k + 0.45), 0.012, 0.9, 8)
    mb.box("rl", (3.65, -1.0, 0.18 * 5 + 0.92), (3.4, 0.04, 0.04), MS.roty(-math.atan2(1.8, 3.2)))
    for x in (-2.2, -1.2, -0.2, 0.8, 1.8):
        mb.cyl("rl", (x, -1.0, 0.45), 0.012, 0.9, 8)
    mb.box("rl", (-0.2, -1.0, 0.92), (4.2, 0.05, 0.04))
    R["room"] = mb.build(name, {"fl": floor, "wl": wall, "tr": trim, "st": step, "rl": steel}, bevel=0.004)
    gb = MS.MB()
    gb.box("g", (0, y1 + 0.12, 3.0), (2 * wx, 0.01, 6.0))
    gb.build(f"{name}_glass", {"g": glass_mat("StairGlass", (0.92, 0.95, 1.0))})
    # 창밖: 거대한 보름달 + 도시 야경 + 별
    moon((6.0, 120.0, 34.0), r=16.0, strength=8.0, name="BigMoon")
    skyline(-90, 90, 30.0, depth=50.0, seed=5, name="StairCity", lit=(255, 200, 130), h=(6, 40))
    skyline(-140, 140, 90.0, depth=60.0, seed=8, name="StairCity2", lit=(200, 210, 255), h=(15, 70))
    R["box"] = GW.lost_and_found((-3.4, 2.45, 0.0), name=f"{name}_LF")
    # 액자·게시물 (동·서벽)
    R["win_center"] = Vector((0, y1, 2.6))
    return R


# ------------------------------------------------------------------ 새 세트: 욕실 거울
BATH = dict(x0=-3.0, x1=3.0, y0=-3.0, y1=2.6, h=3.0)


def bathroom(name="Bath"):
    """하루네 욕실: 북쪽 벽(y=+2.6)에 큰 거울(LED 테두리) + 세면대. 거울 앞 하루 자리 (0, 1.45)"""
    B = BATH
    x0, x1, y0, y1, h = B["x0"], B["x1"], B["y0"], B["y1"], B["h"]
    R = {}
    tile = W.tile_mat(f"{name}_tile", (232, 240, 244), (180, 192, 200), 0.15, 0.12)
    floor = W.tile_mat(f"{name}_floortile", (60, 70, 84), (40, 46, 56), 0.3, 0.2)
    ceil = M(f"{name}_ceil", (238, 240, 242), 0.8)
    porc = M("Porcelain", (248, 248, 246), 0.12, coat=0.8)
    chrome = M("Chrome", (230, 232, 236), 0.04, metal=1.0)
    wood = T(f"{name}_wood", "medieval_wood", 1.0, tint=(0.9, 0.75, 0.6))
    mb = MS.MB()
    mb.box("fl", (0, (y0 + y1) / 2, -0.05), (x1 - x0, y1 - y0, 0.1))
    mb.box("ce", (0, (y0 + y1) / 2, h + 0.05), (x1 - x0, y1 - y0, 0.1))
    for c, s in (((0, y1 + 0.06, h / 2), (x1 - x0, 0.12, h)), ((0, y0 - 0.06, h / 2), (x1 - x0, 0.12, h)),
                 ((x0 - 0.06, (y0 + y1) / 2, h / 2), (0.12, y1 - y0, h)), ((x1 + 0.06, (y0 + y1) / 2, h / 2), (0.12, y1 - y0, h))):
        mb.box("tl", c, s)
    # 세면대 장 + 대리석 상판 + 세면기
    mb.box("wd", (0, y1 - 0.3, 0.42), (1.8, 0.56, 0.84))
    mb.box("po", (0, y1 - 0.3, 0.87), (1.9, 0.6, 0.06))
    mb.cyl("po", (0, y1 - 0.32, 0.93), 0.24, 0.1, 32, r2=0.2)
    mb.cyl("ch", (0, y1 - 0.08, 1.02), 0.02, 0.2, 12)
    mb.box("ch", (0, y1 - 0.16, 1.11), (0.03, 0.18, 0.025))
    # 욕조 (동쪽)
    mb.box("po", (x1 - 0.45, -0.6, 0.3), (0.85, 1.8, 0.6))
    # 수건걸이·수건
    mb.cyl("ch", (x0 + 0.06, 0.5, 1.2), 0.012, 0.8, 8, axis="y")
    mb.box("tw", (x0 + 0.08, 0.5, 0.95), (0.04, 0.6, 0.5))
    R["room"] = mb.build(name, {"fl": floor, "ce": ceil, "tl": tile, "po": porc, "ch": chrome, "wd": wood,
                                "tw": M("Towel", (240, 120, 110), 0.9)}, bevel=0.006)
    # 거울 (진짜 반사) + LED 테두리
    mir = M("Mirror", (250, 250, 250), 0.0, metal=1.0)
    led = emit_mat("MirrorLED", (255, 244, 225), 9.0)
    mm = MS.MB()
    mm.box("m", (0, y1 - 0.015, 1.85), (1.5, 0.01, 1.3))
    for c, s in (((0, y1 - 0.03, 2.53), (1.6, 0.03, 0.04)), ((0, y1 - 0.03, 1.17), (1.6, 0.03, 0.04)),
                 ((-0.79, y1 - 0.03, 1.85), (0.04, 0.03, 1.4)), ((0.79, y1 - 0.03, 1.85), (0.04, 0.03, 1.4))):
        mm.box("l", c, s)
    mm.build(f"{name}_mirror", {"m": mir, "l": led})
    # 칫솔컵·향수병 (작은 소품)
    sb = MS.MB()
    sb.cyl("c", (0.6, y1 - 0.2, 0.96), 0.04, 0.12, 16)
    sb.cyl("b", (-0.6, y1 - 0.18, 0.98), 0.035, 0.16, 16)
    sb.build(f"{name}_small", {"c": M("Cup", (120, 200, 230), 0.2, coat=0.5), "b": glass_mat("Bottle", (0.95, 0.8, 0.85))})
    R["mirror"] = Vector((0, y1 - 0.015, 1.85))
    R["stand"] = Vector((0, 1.45, 0))
    return R


# ------------------------------------------------------------------ 새 세트: 렌즈 속 세계
def lens_world(mode="blue", name="Lens"):
    """끝없는 어둠 속 빛 격자 바닥 + 하루 책상 하나 + 떠다니는 수식 + 홀로그램 고리 + 빛기둥.
    mode: blue / red / gold. 하루 책상은 (0,0), 칠판 방향 -y"""
    col = {"blue": (60, 170, 255), "red": (255, 60, 70), "gold": (255, 186, 60)}[mode]
    col2 = {"blue": (150, 90, 255), "red": (255, 140, 60), "gold": (255, 240, 200)}[mode]
    R = {}
    w = bpy.context.scene.world or bpy.data.worlds.new("World")
    bpy.context.scene.world = w
    w.use_nodes = True
    bg = w.node_tree.nodes.get("Background")
    bg.inputs["Color"].default_value = (0.004, 0.006, 0.014, 1)
    bg.inputs["Strength"].default_value = 1.0
    glow_grid(f"{name}Grid", 80.0, 1.2, col, 2.5)
    # 책상 (교실과 같은 모양)
    mb = MS.MB()
    GW.desk(mb, 0.0, 0.0)
    mb.build(f"{name}Desk", {"wf": M("DeskWhite", (244, 246, 248), 0.3, coat=0.4), "gl": glass_mat("DeskGlass", (0.88, 0.94, 0.98), 0.04),
                             "hl": emit_mat(f"DeskLine{mode}", col, 8.0), "ch": M("ChairBlue", (52, 96, 160), 0.45, coat=0.2),
                             "st": M("ChairSteel", (196, 200, 206), 0.22, metal=1.0)}, bevel=0.004)
    # 홀로그램 고리 (책상 둘레 바닥·공중)
    holo_ring(f"{name}Ring0", (0, 0.3, 0.02), 1.6, 0.03, col, 10.0)
    holo_ring(f"{name}Ring1", (0, 0.3, 0.02), 2.4, 0.02, col2, 6.0, dashes=24)
    holo_ring(f"{name}Ring2", (0, 0.3, 2.6), 1.2, 0.02, col, 6.0, rot=(R_(10), 0, 0), dashes=12)
    holo_ring(f"{name}Ring3", (0, -6.0, 3.0), 4.0, 0.05, col2, 4.0, rot=(R_(90), 0, 0))
    # 빛기둥 (멀리 둘러선)
    pil = emit_mat(f"{name}Pillar", col, 3.0)
    pb = MS.MB()
    rnd = random.Random(2)
    for k in range(18):
        a = 2 * math.pi * k / 18 + rnd.uniform(-0.1, 0.1)
        r = rnd.uniform(9, 16)
        pb.box("p", (r * math.cos(a), r * math.sin(a), 6.0), (0.08, 0.08, 12.0))
    pb.build(f"{name}Pillars", {"p": pil})
    R["glyphs"] = glyph_cloud((0, 1.0, 2.6), (14, 14, 5), n=110, rgb=col, strength=4.0, name=f"{name}Gl")
    R["glyphs2"] = glyph_cloud((0, -3.0, 3.0), (20, 8, 6), n=40, rgb=col2, strength=3.0, seed=13, name=f"{name}Gl2")
    dust((0, 0, 1.5), (10, 10, 3), n=700, name=f"{name}Dust", rgb=col, strength=6.0)
    haze((-20, -20, 0), (20, 20, 8), density=0.012, color=(0.8, 0.85, 1.0), name=f"{name}Haze")
    R["col"] = col
    R["col2"] = col2
    return R


# ------------------------------------------------------------------ 성적 게시판 (낮 복도 꾸미기)
def notice_hall(name="Hall"):
    """낮 복도에 성적 게시판 'FINAL EXAM RESULTS' + 트로피 장 + 현수막. 게시판은 (-4.0, 2.38, 1.65) 남쪽(-y)을 봄"""
    R = {}
    x, y = -4.0, GW.HALL["y1"] - 0.5           # 사물함 앞면에 붙임 (사물함 깊이 0.45)
    board_m = M("ResBoard", (250, 250, 246), 0.6)
    fr = M("ResFrame", (40, 52, 70), 0.4, metal=0.3)
    ink = M("ResInk", (30, 40, 60), 0.5)
    red = M("ResRed", (210, 30, 40), 0.4)
    mb = MS.MB()
    mb.box("f", (x, y, 1.65), (2.2, 0.04, 1.4))
    mb.box("b", (x, y - 0.025, 1.65), (2.05, 0.01, 1.25))
    mb.build("ResultsBoard", {"f": fr, "b": board_m}, bevel=0.006)
    GW.text("FINAL EXAM RESULTS", 0.12, red, "ResTitle", (x, y - 0.035, 2.12), rot=(R_(90), 0, 0), extrude=0.0)
    rows = [("1.", "HARU", "100"), ("2.", "MINA", "87"), ("3.", "LEO", "84"), ("4.", "JUN", "81"), ("5.", "SORA", "79"), ("6.", "KAI", "76")]
    for k, (n_, nm, sc_) in enumerate(rows):
        zz = 1.88 - k * 0.15
        m_ = red if k == 0 else ink
        GW.text(n_, 0.085, m_, f"ResN{k}", (x - 0.8, y - 0.035, zz), rot=(R_(90), 0, 0), extrude=0.0, align="LEFT")
        GW.text(nm, 0.085, m_, f"ResNm{k}", (x - 0.6, y - 0.035, zz), rot=(R_(90), 0, 0), extrude=0.0, align="LEFT")
        GW.text(sc_, 0.085, m_, f"ResSc{k}", (x + 0.8, y - 0.035, zz), rot=(R_(90), 0, 0), extrude=0.0, align="RIGHT")
    R["board"] = Vector((x, y - 0.03, 1.65))
    R["haru_row"] = Vector((x, y - 0.035, 1.9))
    # 트로피 장 (유리, 안에 불빛)
    tb = MS.MB()
    tx = -6.9
    tb.box("w", (tx, y - 0.25, 0.5), (1.6, 0.5, 1.0))
    tb.box("w", (tx, y - 0.25, 2.35), (1.6, 0.5, 0.1))
    for zz in (1.35, 1.85):
        tb.box("g2", (tx, y - 0.25, zz), (1.5, 0.45, 0.02))
    tb.build("TrophyCase", {"w": T("TrophyWood", "dark_wooden_planks", 1.0), "g2": glass_mat("TrophyShelf")}, bevel=0.005)
    gold = M("TrophyGold", (255, 200, 80), 0.15, metal=1.0)
    trb = MS.MB()
    for k in range(5):
        cx = tx - 0.6 + k * 0.3
        for zz in (1.01, 1.37, 1.87):
            hh = 0.18 + 0.06 * ((k + int(zz * 10)) % 3)
            trb.cyl("g", (cx, y - 0.25, zz + hh / 2), 0.05, hh, 16, r2=0.03)
            trb.cyl("g", (cx, y - 0.25, zz + hh + 0.04), 0.07, 0.08, 16, r2=0.05)
    trb.build("Trophies", {"g": gold})
    tg = MS.MB()
    tg.box("g", (tx, y - 0.5, 1.7), (1.6, 0.01, 1.3))
    tg.build("TrophyGlass", {"g": glass_mat("TrophyGlass")})
    look_pt = bpy.data.lights.new("TrophyLight", "POINT")
    look_pt.energy, look_pt.color = 25, (1.0, 0.85, 0.6)
    lo = bpy.data.objects.new("TrophyLight", look_pt)
    lo.location = (tx, y - 0.25, 2.25)
    link(lo)
    # 현수막 'GOOD LUCK ON FINALS!' (천장에 매달림, 복도 가로질러)
    ban = M("Banner", (40, 110, 200), 0.8)
    bm = MS.MB()
    bm.box("b", (-1.5, 0.0, 2.85), (0.02, 3.6, 0.5))
    bm.build("Banner", {"b": ban})
    wt = M("BannerTxt", (255, 230, 80), 0.6)
    for sgn in (-1, 1):
        GW.text("GOOD LUCK ON FINALS!", 0.2, wt, f"BannerT{sgn}", (-1.5 + sgn * 0.015, 0.0, 2.82), rot=(R_(90), 0, R_(90 if sgn > 0 else -90)), extrude=0.0)
    # 깃발 장식 줄
    fb = MS.MB()
    cols = [(240, 80, 80), (250, 200, 60), (90, 170, 240), (110, 200, 120)]
    mats = {}
    for k in range(30):
        xx = -12 + k * 0.85
        cn = f"f{k % 4}"
        mats[cn] = M(f"Flag{k % 4}", cols[k % 4], 0.8)
        fb.prism(cn, [(xx - 0.15, 1.6, 3.15), (xx + 0.15, 1.6, 3.15), (xx, 1.6, 2.85)], (0, 0.01, 0))
    fb.build("Bunting", mats)
    return R


# ------------------------------------------------------------------ 기존 세트 꾸미기
def dress_hall(mode="night"):
    """복도: 화분·트로피 장 불빛·먼지·빛줄기 안개"""
    H = GW.HALL
    plants([(-11.5, 1.95, 0, 1.0), (11.0, 1.95, 0, 1.1), (-0.3, 1.95, 0, 0.9)], name="HallPlant")
    if mode == "night":
        haze((H["x0"], H["y0"], 0), (H["x1"], H["y1"], H["h"]), density=0.012, color=(0.75, 0.85, 1.0), name="HallHaze")
        for k in range(-6, 7):
            spot(f"MoonShaft{k}", (k * 2.0 + 1.0, -5.5, 4.2), (k * 2.0 + 2.2, 1.5, 0.0), 2500, 22, 0.25, (0.55, 0.7, 1.0))
        dust((0, 0, 1.5), (20, 4.4, 2.8), n=1600, name="HallDust", rgb=(170, 200, 255), strength=3.0)
    else:
        warm = mode == "morning"
        haze((H["x0"], H["y0"], 0), (H["x1"], H["y1"], H["h"]), density=0.011, color=(1.0, 0.95, 0.88), name="HallHaze")
        for k in range(-6, 7):
            spot(f"SunShaft{k}", (k * 2.0 + 0.5, -6.0, 4.0 if warm else 5.5), (k * 2.0 + 2.5, 1.6, 0.0), 26000 if warm else 9000, 16, 0.15,
                 (1.0, 0.72, 0.45) if warm else (1.0, 0.92, 0.8))
        dim("Hall_lamp", 1.5 if warm else 3.0)
        dust((0, 0, 1.5), (20, 4.4, 2.8), n=1400, name="HallDust", rgb=(255, 230, 190), strength=2.5)


def dress_classroom(mode="day"):
    """교실: 빛줄기(창 쪽 해), 안개, 먼지, 화분, 책상 위 홀로그램, 천장 홀로그램 고리.
    mode: day(시험) / memory(비 오는 저녁, 바랜 색 — Theo 기억) / bright(환한 아침, 금빛)"""
    C = GW.CLASS
    plants([(5.4, 7.0, 0, 1.2), (-5.4, 7.0, 0, 1.0), (5.4, -5.0, 0, 1.1)], name="ClsPlant")
    # 천장 홀로그램 고리 (교실 가운데) + 칠판 위 빛 패널
    if mode != "memory":
        holo_ring("ClsRingA", (0, 1.0, 3.35), 2.6, 0.02, (90, 200, 255), 5.0, dashes=20)
        holo_ring("ClsRingB", (0, 1.0, 3.3), 1.9, 0.015, (160, 120, 255), 4.0)
    if mode == "day":
        haze((C["x0"], C["y0"], 0), (C["x1"], C["y1"], C["h"]), density=0.016, color=(1.0, 0.97, 0.92), name="ClsHaze")
        for k in range(6):
            spot(f"ClsSun{k}", (14.0, C["y0"] + 1.0 + k * 2.2, 6.0), (0.0, C["y0"] + 0.4 + k * 2.2, 0.0), 70000, 12, 0.12, (1.0, 0.9, 0.75))
        dim("Cls_lamp", 2.5)
        dust((0, 1.0, 1.6), (11, 12, 3), n=1500, name="ClsDust", rgb=(255, 240, 210), strength=2.0)
    elif mode == "bright":
        haze((C["x0"], C["y0"], 0), (C["x1"], C["y1"], C["h"]), density=0.011, color=(1.0, 0.9, 0.75), name="ClsHaze")
        for k in range(6):
            spot(f"ClsSun{k}", (12.0, C["y0"] + 1.0 + k * 2.2, 3.6), (0.0, C["y0"] + 0.4 + k * 2.2, 0.0), 90000, 13, 0.12, (1.0, 0.72, 0.42))
        dim("Cls_lamp", 1.0)
        dust((0, 1.0, 1.6), (11, 12, 3), n=1800, name="ClsDust", rgb=(255, 215, 150), strength=3.0)
    else:
        haze((C["x0"], C["y0"], 0), (C["x1"], C["y1"], C["h"]), density=0.012, color=(0.75, 0.8, 0.9), name="ClsHaze")
        rain_streaks((C["x1"] + 0.6, C["y0"], 0), (C["x1"] + 6, C["y1"], 6), n=1400, name="ClsRain")
        spot("ClsLamp", (TDX := GW.THEO_DESK[0], GW.THEO_DESK[1], 3.4), (GW.THEO_DESK[0], GW.THEO_DESK[1] + 0.3, 0.0), 900, 35, 0.4, (1.0, 0.8, 0.55))
        dust((GW.THEO_DESK[0], GW.THEO_DESK[1], 1.5), (3, 3, 2.5), n=500, name="ClsDust", rgb=(255, 210, 150), strength=2.0)


def dress_kitchen():
    K = GW.KIT
    # 러그·액자·선반 병·걸린 냄비
    rug = M("KitRug", (170, 60, 50), 0.95)
    mb = MS.MB()
    mb.box("r", (0, 0.6, 0.004), (3.0, 2.2, 0.008))
    mb.box("b", (0, 0.6, 0.006), (2.7, 1.9, 0.008))
    mb.build("KitRug", {"r": rug, "b": M("KitRug2", (230, 200, 150), 0.95)})
    fr = M("FrameWood", (90, 60, 40), 0.5)
    pics = [(240, 180, 120), (120, 170, 220), (200, 120, 160), (140, 200, 140)]
    pb = MS.MB()
    mats = {"f": fr}
    for k, (y, z, w, h) in enumerate(((-2.6, 1.8, 0.6, 0.45), (-1.7, 2.0, 0.45, 0.6), (-2.2, 1.25, 0.5, 0.35), (2.4, 1.7, 0.7, 0.5))):
        x = K["x1"] - 0.02 if k == 3 else K["x0"] + 0.02
        if k == 3:
            pb.box("f", (K["x1"] - 0.02, y + 3.0, z), (0.03, w + 0.06, h + 0.06))
            pb.box(f"p{k}", (K["x1"] - 0.035, y + 3.0, z), (0.01, w, h))
        else:
            pb.box("f", (x, y, z + 0.4), (0.03, w + 0.06, h + 0.06))
            pb.box(f"p{k}", (x + 0.015, y, z + 0.4), (0.01, w, h))
        mats[f"p{k}"] = M(f"KitPic{k}", pics[k], 0.5, emit=pics[k], emit_str=0.15)
    pb.build("KitPics", mats)
    jb = MS.MB()
    jm = {"g": glass_mat("JarGlass", (0.95, 0.9, 0.8)), "c": M("JarCopper", (200, 110, 60), 0.25, metal=1.0)}
    for k in range(7):
        jb.cyl("g", (K["x0"] + 0.25, -1.4 + k * 0.5, 1.6 + 0.0), 0.06, 0.18, 14)
    for k in range(4):
        jb.cyl("c", (K["x0"] + 0.55, -0.4 + k * 0.45, 2.55), 0.13, 0.12, 18)
        jb.cyl("c", (K["x0"] + 0.55, -0.4 + k * 0.45, 2.75), 0.006, 0.3, 6)
    jb.build("KitJars", jm)
    plants([(-4.0, 3.9, 0.94, 0.6), (-4.0, -1.6, 0.94, 0.6), (4.0, 4.0, 0, 1.2)], name="KitPlant")
    fairy_lights((-4.3, 4.4, 2.75), (4.3, 4.4, 2.75), n=36, sag=0.3)
    fairy_lights((4.4, -3.8, 2.75), (4.4, 4.3, 2.75), n=30, sag=0.25, name="Fairy2")
    skyline(-60, 60, 12.0, depth=30.0, seed=11, name="KitCity", lit=(255, 190, 110), h=(5, 30))
    rain_streaks((-3.0, K["y1"] + 0.3, 0.5), (3.0, K["y1"] + 2.5, 3.5), n=500, name="KitRain")
    # 국 김
    haze((K["x0"], K["y0"], 0), (K["x1"], K["y1"], K["h"]), density=0.006, color=(1.0, 0.9, 0.8), name="KitHaze")


def dress_bedroom(mode="morning"):
    B = GW.BED
    plants([(3.4, -3.4, 0, 1.2), (-0.6, 3.6, 0, 0.9)], name="BedPlant")
    stars = emit_mat("CeilStar", (200, 255, 200), 2.0 if mode == "night" else 0.2)
    mb = MS.MB()
    rnd = random.Random(4)
    for _ in range(60):
        mb.box("s", (rnd.uniform(-3.6, 3.6), rnd.uniform(-3.6, 3.6), B["h"] - 0.005), (0.05, 0.05, 0.004), MS.rotz(rnd.uniform(0, 1)))
    mb.build("CeilStars", {"s": stars})
    # 포스터 (서벽)
    pb = MS.MB()
    cols = [(240, 90, 80), (90, 170, 240), (250, 210, 80)]
    mats = {}
    for k, c in enumerate(cols):
        mats[f"p{k}"] = M(f"BPoster{k}", c, 0.7)
        pb.box(f"p{k}", (B["x0"] + 0.01, -2.4 + k * 0.9, 2.0 + 0.1 * (k % 2)), (0.01, 0.6, 0.85))
    pb.build("BedPosters", mats)
    if mode == "morning":
        haze((B["x0"], B["y0"], 0), (B["x1"], B["y1"], B["h"]), density=0.012, color=(1.0, 0.92, 0.82), name="BedHaze")
        spot("BedSun", (10.0, -0.6, 3.6), (-1.5, 1.5, 0.0), 30000, 12, 0.12, (1.0, 0.8, 0.58))
        dust((0, 0.5, 1.5), (7, 7, 2.6), n=1500, name="BedDust", rgb=(255, 225, 170), strength=2.5)
    else:
        fairy_lights((B["x0"] + 0.05, 3.9, 2.5), (B["x0"] + 0.05, -3.9, 2.5), n=34, sag=0.25)
        fairy_lights((-3.9, B["y1"] - 0.05, 2.5), (3.9, B["y1"] - 0.05, 2.5), n=34, sag=0.3, name="Fairy2")
        skyline(-60, 60, 10.0, depth=40.0, seed=21, name="BedCity", lit=(255, 190, 120), h=(5, 30),
                rot_z=R_(-90), origin=(B["x1"] + 1.0, 0, 0))
        moon((70.0, 20.0, 28.0), r=8.0, strength=6.0, name="BedMoon")


def desk_lamp(loc, name="DeskLamp", energy=200):
    base = M("LampBase", (30, 34, 40), 0.3, metal=0.6)
    shade = M("LampShade", (250, 200, 80), 0.35, coat=0.4)
    bulb = emit_mat("LampBulb", (255, 220, 150), 30.0)
    x, y, z = loc
    mb = MS.MB()
    mb.cyl("b", (x, y, z + 0.015), 0.09, 0.03, 20)
    mb.cyl("b", (x, y, z + 0.2), 0.01, 0.36, 8)
    mb.cyl("s", (x + 0.12, y, z + 0.4), 0.1, 0.12, 20, r2=0.05)
    mb.cyl("u", (x + 0.12, y, z + 0.34), 0.03, 0.02, 12)
    ob = mb.build(name, {"b": base, "s": shade, "u": bulb})
    sp = spot(name + "_L", (x + 0.12, y, z + 0.36), (x + 0.15, y, z), energy, 70, 0.6, (1.0, 0.8, 0.5), 0.03)
    return ob


def dress_garden():
    plants([], name="GdnPlant")
    # 벚꽃 나무 (나무 모델 + 분홍 꽃잎 구름)
    pink = M("Blossom", (255, 190, 210), 0.6)
    mb = MS.MB()
    rnd = random.Random(8)
    for (cx, cy, cz, r) in ((6.5, 6.0, 4.8, 2.6), (-8.0, 7.0, 4.4, 2.4)):
        for _ in range(500):
            a, b_ = rnd.uniform(0, 2 * math.pi), rnd.uniform(-1, 1)
            rr = r * rnd.uniform(0.5, 1.0)
            mb.box("p", (cx + rr * math.cos(a) * math.sqrt(1 - b_ * b_), cy + rr * math.sin(a) * math.sqrt(1 - b_ * b_), cz + rr * b_ * 0.6),
                   (0.12, 0.12, 0.05), MS.rotz(rnd.uniform(0, 3)))
    mb.build("BlossomCloud", {"p": pink})
    # 떨어지는 꽃잎
    pt = MS.MB()
    for _ in range(400):
        pt.box("p", (rnd.uniform(-6, 6), rnd.uniform(-2, 8), rnd.uniform(0.1, 4)), (0.025, 0.02, 0.003), MS.rotx(rnd.uniform(0, 3)) @ MS.rotz(rnd.uniform(0, 3)))
    petals = pt.build("Petals", {"p": pink})
    haze((-15, -10, 0), (15, 15, 8), density=0.008, color=(1.0, 0.95, 0.9), name="GdnHaze")
    return petals


# ------------------------------------------------------------------ 2차 화려함 (2026-12-05 자체 검토 후 추가)
def holo_mat(name, rgb=(90, 200, 255), strength=3.0, alpha=0.35, lines=18.0):
    """반투명 홀로그램 판: 가로줄 무늬 발광 + 투명 섞기"""
    m = bpy.data.materials.get(name)
    if m:
        return m
    m = bpy.data.materials.new(name)
    m.use_nodes = True
    nt = m.node_tree
    for n in list(nt.nodes):
        nt.nodes.remove(n)
    out = nt.nodes.new("ShaderNodeOutputMaterial")
    em = nt.nodes.new("ShaderNodeEmission")
    em.inputs["Color"].default_value = tuple(GW.pbr.srgb(*rgb)) + (1,)
    tr = nt.nodes.new("ShaderNodeBsdfTransparent")
    mix = nt.nodes.new("ShaderNodeMixShader")
    tc = nt.nodes.new("ShaderNodeTexCoord")
    wv = nt.nodes.new("ShaderNodeTexWave")
    wv.wave_type = "BANDS"
    wv.bands_direction = "Z"
    wv.inputs["Scale"].default_value = lines
    nt.links.new(tc.outputs["UV"], wv.inputs["Vector"])
    mr = nt.nodes.new("ShaderNodeMapRange")
    mr.inputs["To Min"].default_value = strength * 0.4
    mr.inputs["To Max"].default_value = strength
    nt.links.new(wv.outputs["Fac"], mr.inputs["Value"])
    nt.links.new(mr.outputs[0], em.inputs["Strength"])
    mix.inputs["Fac"].default_value = alpha
    nt.links.new(tr.outputs[0], mix.inputs[1])
    nt.links.new(em.outputs[0], mix.inputs[2])
    nt.links.new(mix.outputs[0], out.inputs["Surface"])
    return m


def holo_screen(name, center, w, h, rgb=(90, 200, 255), rot=(R_(90), 0, 0), strength=3.0, text=None, text_size=None):
    """떠 있는 홀로그램 화면 (판 + 테두리 + 선택 글자)"""
    m = holo_mat(f"Holo_{rgb}", rgb, strength)
    frame = emit_mat(f"HoloEdge_{rgb}", rgb, strength * 3)
    bpy.ops.mesh.primitive_plane_add(size=1.0, location=(0, 0, 0))
    pl = bpy.context.object
    pl.name = name
    pl.scale = (w, h, 1)
    bpy.ops.object.transform_apply(scale=True)
    pl.data.materials.append(m)
    mb = MS.MB()
    for c, s in (((0, h / 2, 0), (w, 0.008, 0.002)), ((0, -h / 2, 0), (w, 0.008, 0.002)), ((w / 2, 0, 0), (0.008, h, 0.002)), ((-w / 2, 0, 0), (0.008, h, 0.002))):
        mb.box("e", c, s)
    for k in range(4):
        mb.box("e", (-w * 0.3 + k * w * 0.12, h * 0.18, 0.001), (w * 0.08, h * 0.03, 0.001))
    ed = mb.build(name + "_edge", {"e": frame})
    ed.parent = pl
    if text:
        t = GW.text(text, text_size or h * 0.18, emit_mat(f"HoloTxt_{rgb}", (230, 245, 255), strength * 2), name + "_t", (0, -h * 0.1, 0.002), rot=(0, 0, 0), extrude=0.0)
        t.parent = pl
    pl.location, pl.rotation_euler = center, rot
    for o in (pl, ed):
        o.visible_shadow = False
    return pl


def led_strips(segs, rgb=(80, 180, 255), strength=8.0, name="LED"):
    """바닥 LED 선 (segs: [((x0,y0),(x1,y1))])"""
    m = emit_mat(f"{name}_m", rgb, strength)
    mb = MS.MB()
    for (a, b) in segs:
        mid = ((a[0] + b[0]) / 2, (a[1] + b[1]) / 2, 0.004)
        L = math.hypot(b[0] - a[0], b[1] - a[1])
        mb.box("l", mid, (L, 0.03, 0.006), MS.rotz(math.atan2(b[1] - a[1], b[0] - a[0])))
    ob = mb.build(name, {"l": m})
    ob.visible_shadow = False
    return ob


def day_view(x_wall, y0, y1, name="View", warm=False):
    """교실 창밖 (동쪽 +x): 벚꽃·나무·먼 도시"""
    pink = M("ViewBlossom", (255, 196, 214), 0.6)
    green = M("ViewLeaf", (90, 160, 80), 0.7)
    trunk = M("ViewTrunk", (80, 56, 40), 0.8)
    mb = MS.MB()
    rnd = random.Random(31)
    for k in range(7):
        cx, cy = x_wall + rnd.uniform(5, 14), y0 + k * (y1 - y0) / 6 + rnd.uniform(-1, 1)
        mb.cyl("t", (cx, cy, 1.6), 0.25, 3.2, 10)
        for _ in range(220):
            a, b_ = rnd.uniform(0, 2 * math.pi), rnd.uniform(-1, 1)
            rr = 2.4 * rnd.uniform(0.4, 1.0)
            mb.box("p" if k % 2 == 0 else "g", (cx + rr * math.cos(a), cy + rr * math.sin(a), 4.2 + rr * b_ * 0.7), (0.4, 0.4, 0.25), MS.rotz(rnd.uniform(0, 3)))
    mb.box("gr", (x_wall + 30, (y0 + y1) / 2, -0.05), (60, 120, 0.1))
    ob = mb.build(name, {"p": pink, "g": green, "t": trunk, "gr": T("ViewGrass", "leafy_grass", 8.0)})
    city = MS.MB()
    for k in range(18):
        hh = rnd.uniform(15, 60)
        city.box("c", (x_wall + rnd.uniform(70, 110), -60 + k * 7.5, hh / 2), (rnd.uniform(5, 9), rnd.uniform(5, 8), hh))
    city.build(name + "_city", {"c": M("ViewCity", (200, 214, 230), 0.15, metal=0.6, coat=0.6)})
    return ob


def gloss(mat_name, rough=0.05):
    m = bpy.data.materials.get(mat_name)
    if not m:
        return
    bs = m.node_tree.nodes.get("Principled BSDF")
    if bs is None:
        return
    for l in list(bs.inputs["Roughness"].links):
        m.node_tree.links.remove(l)
    bs.inputs["Roughness"].default_value = rough
    bs.inputs["Coat Weight"].default_value = 0.6


def dress_classroom2(mode="day"):
    """교실 2차 꾸미기: 책상마다 떠 있는 홀로그램 화면, 바닥 LED 통로, 창밖 벚꽃·도시, 칠판 위 큰 홀로그램, 반짝이는 바닥"""
    C = GW.CLASS
    col = {"day": (90, 200, 255), "bright": (255, 200, 120), "memory": None}[mode]
    gloss("Cls_floor", 0.12)
    day_view(C["x1"], C["y0"], C["y1"])
    if col is None:
        return
    for i, (x, y) in enumerate([(x, y) for y in GW.ROWS_Y for x in GW.COLS_X]):
        holo_screen(f"DeskHolo{i}", (x, y - 0.18, GW.DESK_Z + 0.3), 0.42, 0.24, col, rot=(R_(75), 0, 0), strength=2.0,
                    text=f"Q{(i % 9) + 1}", text_size=0.06)
    # 통로 바닥 LED
    segs = [((x, C["y0"] + 1.0), (x, C["y1"] - 1.0)) for x in (-2.6, 0.0, 2.6)]
    led_strips(segs, col, 6.0, name="AisleLED")
    # 칠판 위 큰 홀로그램 (회전하는 정이십면체 대신 겹친 고리 + 떠 있는 수식 판)
    holo_ring("BoardRing1", (0, C["y0"] + 1.2, 3.1), 0.32, 0.02, col, 8.0, rot=(R_(90), 0, 0))
    holo_ring("BoardRing2", (0, C["y0"] + 1.2, 3.1), 0.22, 0.015, (200, 140, 255), 8.0, rot=(R_(70), R_(30), 0), dashes=10)
    holo_screen("BoardHoloL", (-4.2, C["y0"] + 0.9, 2.1), 1.3, 0.8, col, rot=(R_(90), 0, R_(200)), strength=2.5, text="x² + 2x = 15", text_size=0.12)
    holo_screen("BoardHoloR", (4.2, C["y0"] + 0.9, 2.1), 1.3, 0.8, col, rot=(R_(90), 0, R_(160)), strength=2.5, text="TIME 60:00", text_size=0.13)


def posters_row(y_wall, x0, x1, z=2.45, seed=3, name="PosterRow", face=-1, skip=()):
    """사물함 위 벽에 색색 포스터 줄 (학교 행사·과학·시험 응원)"""
    rnd = random.Random(seed)
    cols = [(240, 90, 80), (250, 200, 60), (90, 170, 240), (120, 210, 130), (200, 120, 230), (250, 150, 60)]
    labels = ["SCIENCE FAIR", "STUDY HARD", "MATH CLUB", "FINALS WEEK", "BE KIND", "ART SHOW", "READ MORE", "SPORTS DAY"]
    ink = M("PosterInk", (255, 255, 255), 0.5)
    x = x0
    k = 0
    while x < x1 - 0.6:
        w, h = rnd.uniform(0.55, 0.8), rnd.uniform(0.6, 0.85)
        if any(a_ - 0.4 < x + w / 2 < b_ + 0.4 for a_, b_ in skip):
            x += w + 0.4
            continue
        c = cols[k % len(cols)]
        mb = MS.MB()
        mb.box("p", (x + w / 2, y_wall + face * 0.012, z + rnd.uniform(-0.08, 0.08)), (w, 0.01, h))
        o = mb.build(f"{name}{k}", {"p": M(f"PosterC{k % len(cols)}", c, 0.6)})
        t = GW.text(labels[k % len(labels)], min(0.07, w * 0.11), ink, f"{name}T{k}", (x + w / 2, y_wall + face * 0.02, z + h * 0.28),
                    rot=(R_(90), 0, 0 if face < 0 else R_(180)), extrude=0.0)
        x += w + rnd.uniform(0.25, 0.6)
        k += 1


def dress_hall2(mode="night"):
    """복도 2차: 반짝이는 바닥(반사), 포스터 줄, 낮/아침엔 현수막·깃발 장식, 창밖 풍경"""
    H = GW.HALL
    gloss("Hall_floor", 0.04 if mode == "night" else 0.16)
    posters_row(H["y1"], H["x0"] + 0.5, H["x1"] - 0.5, z=2.5, name="HallPoster", skip=((-5.2, -2.8), (-7.8, -6.0)) if mode == "day" else ())
    if mode != "night":
        # 창밖 (남쪽 -y): 벚꽃·나무·도시
        ob = day_view(0, -14, 14, name="HallView")
        ob.rotation_euler = (0, 0, R_(-90))
        ob.location = (0, H["y0"], 0)
        for o in bpy.data.objects:
            if o.name.startswith("HallView_city"):
                o.rotation_euler = (0, 0, R_(-90))
                o.location = (0, H["y0"], 0)
        fb = MS.MB()
        cols = [(240, 80, 80), (250, 200, 60), (90, 170, 240), (110, 200, 120)]
        mats = {}
        for line_y in (-1.2, 0.0, 1.2):
            for k in range(34):
                xx = H["x0"] + 0.5 + k * 0.8
                cn = f"f{k % 4}"
                mats[cn] = M(f"Flag{k % 4}", cols[k % 4], 0.8)
                fb.prism(cn, [(xx - 0.14, line_y, 3.2), (xx + 0.14, line_y, 3.2), (xx, line_y, 2.92)], (0, 0.01, 0))
        fb.build("HallBunting", mats)
    else:
        # 밤: 창밖 야경 + 달
        skyline(-60, 60, 8.0, depth=40.0, seed=17, name="HallCity", lit=(255, 200, 130), h=(6, 35), rot_z=R_(180), origin=(0, H["y0"] - 4.0, 0))
        moon((-20.0, -90.0, 30.0), r=9.0, strength=7.0, name="HallMoon")
