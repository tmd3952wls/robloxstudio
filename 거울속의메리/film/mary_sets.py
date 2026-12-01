"""거울 속의 메리 — 세트 (모두 미터, Z 위, 바닥 z=0).
집:   거실 x[-7,0] y[-3,3] / 복도 x[0,4.4] y[0.8,2.2] / 욕실 x[4.4,7.0] y[0.2,2.8]
      욕실 동쪽 벽(x=7.0)에 앤티크 거울(유리 가운데 y=1.5, z 1.15~2.4), 거울 뒤 '거울 속 세계' 빈 공간 x[7.0,9.8]
1925 방:  x[40,46] y[-2.5,2.5] (같은 거울이 동쪽 벽 x=46)
교실:     x[80,88] y[-3.5,3.5]
텐트(뒷마당): 중심 (-40, 0)
"""
import math

import bpy
from mathutils import Vector

import mary_world as W
from mary_world import MS, M, T, pbr

H = 2.7          # 천장 높이
WT = 0.12        # 벽 두께
BX = 8.4         # 욕실 동쪽 벽(거울 벽) x
GX = BX - 0.095  # 거울 유리 x
MCY, MCZ = 1.5, 1.775   # 거울 가운데
BY0, BY1 = -2.0, 5.0     # 욕실 남·북 벽 y (넓은 옛날식 큰 욕실)


def _col(name):
    c = bpy.data.collections.get(name) or bpy.data.collections.new(name)
    if c.name not in bpy.context.scene.collection.children:
        bpy.context.scene.collection.children.link(c)
    return c


def wall_x(mb, mat, x, y0, y1, holes=(), h=H, t=WT):
    """x 고정 벽 (y0~y1), holes=[(ya,yb,za,zb)] 구멍"""
    _wall(mb, mat, "x", x, y0, y1, holes, h, t)


def wall_y(mb, mat, y, x0, x1, holes=(), h=H, t=WT):
    _wall(mb, mat, "y", y, x0, x1, holes, h, t)


def _wall(mb, mat, ax, c, a0, a1, holes, h, t):
    holes = sorted(holes)
    segs = []
    a = a0
    for (ha, hb, za, zb) in holes:
        if ha > a:
            segs.append((a, ha, 0, h))
        segs.append((ha, hb, 0, za))      # 구멍 아래
        segs.append((ha, hb, zb, h))      # 구멍 위
        a = hb
    if a < a1:
        segs.append((a, a1, 0, h))
    for (s0, s1, z0, z1) in segs:
        if s1 - s0 < 1e-4 or z1 - z0 < 1e-4:
            continue
        m = (s0 + s1) / 2
        if ax == "x":
            mb.box(mat, (c, m, (z0 + z1) / 2), (t, s1 - s0, z1 - z0))
        else:
            mb.box(mat, (m, c, (z0 + z1) / 2), (s1 - s0, t, z1 - z0))


# ================================================================== 공용 소품
def candle(loc, name="Candle", h=0.16, r=0.035):
    """초 (밀랍 + 심지 + 불꽃 + 받침). 반환: dict(wax, flame, light, top_z)"""
    col = _col("Props")
    wax = M("Wax", (248, 240, 222), 0.45)
    dish = M("CandleDish", (196, 160, 90), 0.25, metal=0.9)
    mb = MS.MB()
    mb.cyl("d", (loc[0], loc[1], loc[2] + 0.008), r * 2.2, 0.016, 24)
    dob = mb.build(f"{name}_dish", {"d": dish}, col)
    mb = MS.MB()
    mb.cyl("w", (0, 0, h / 2), r, h, 20)
    w = mb.build(f"{name}_wax", {"w": wax}, col)
    w.location = (loc[0], loc[1], loc[2] + 0.016)
    fm = pbr.flat_mat("Flame", (1.0, 0.6, 0.2), 0.5, emit=(1.0, 0.55, 0.16), emit_str=40.0)
    bpy.ops.mesh.primitive_uv_sphere_add(segments=16, ring_count=10, radius=0.011)
    fl = bpy.context.active_object
    fl.name = f"{name}_flame"
    fl.scale = (1.0, 1.0, 2.3)
    fl.data.materials.append(fm)
    for c in fl.users_collection:
        c.objects.unlink(fl)
    col.objects.link(fl)
    fl.parent = w
    fl.location = (0, 0, h + 0.03)
    L = bpy.data.lights.new(f"{name}_light", "POINT")
    L.energy, L.color, L.shadow_soft_size = 6.0, (1.0, 0.62, 0.3), 0.02
    lo = bpy.data.objects.new(f"{name}_light", L)
    col.objects.link(lo)
    lo.parent = w
    lo.location = (0, 0, h + 0.05)
    return dict(wax=w, flame=fl, light=lo, h=h, base=Vector((loc[0], loc[1], loc[2] + 0.016)))


def candle_state(c, t, height=1.0, lit=True, flicker=1.0, energy=6.0):
    """height: 남은 길이 비율 (1=새 초), 불꽃 흔들림"""
    w, fl, lo = c["wax"], c["flame"], c["light"]
    w.scale = (1, 1, max(0.06, height))
    fl.hide_render = not lit
    k = 1.0 + flicker * (0.14 * math.sin(t * 13.1) + 0.08 * math.sin(t * 29.7 + 1.3) + 0.05 * math.sin(t * 51.3))
    fl.scale = (1.0, 1.0, 2.3 * k / max(0.06, height))
    fl.location.x = 0.003 * flicker * math.sin(t * 7.3)
    lo.data.energy = energy * k if lit else 0.0


def balloon(loc, rgb, name, r=0.2):
    col = _col("Props")
    m = M(f"Balloon_{rgb}", rgb, 0.18, coat=0.6)
    bpy.ops.mesh.primitive_uv_sphere_add(segments=24, ring_count=16, radius=r, location=loc)
    b = bpy.context.active_object
    b.name = name
    b.scale = (1, 1, 1.18)
    b.data.materials.append(m)
    bpy.ops.object.shade_smooth()
    for c in b.users_collection:
        c.objects.unlink(b)
    col.objects.link(b)
    s = M("String", (240, 240, 240), 0.6)
    mb = MS.MB()
    mb.box("s", (loc[0], loc[1], loc[2] - r * 1.18 - 0.4), (0.004, 0.004, 0.8))
    mb.build(f"{name}_str", {"s": s}, col)
    return b


def door(hinge, width, yaw, name, h=2.05, mat=None, knob_side=1):
    """문짝: hinge 위치에서 yaw 회전. 반환: 피벗 empty (rotation_euler.z 로 열기)"""
    col = _col("House")
    piv = bpy.data.objects.new(f"{name}_pivot", None)
    col.objects.link(piv)
    piv.location = hinge
    piv.rotation_euler = (0, 0, yaw)
    mat = mat or M("DoorWhite", (244, 242, 236), 0.35)
    knob = M("Knob", (200, 170, 100), 0.2, metal=1.0)
    mb = MS.MB()
    mb.box("d", (width / 2, 0, h / 2), (width, 0.045, h))
    for sy in (-1, 1):
        mb.box("d", (width * 0.5, sy * 0.026, h * 0.72), (width * 0.7, 0.008, h * 0.36))
        mb.box("d", (width * 0.5, sy * 0.026, h * 0.28), (width * 0.7, 0.008, h * 0.36))
    d = mb.build(name, {"d": mat}, col, bevel=0.004)
    d.parent = piv
    mb = MS.MB()
    for sy in (-1, 1):
        mb.cyl("k", (width - 0.07, sy * 0.05, 1.0), 0.028, 0.05, 16, axis="y")
    mb.box("k", (width - 0.07, 0, 1.0), (0.012, 0.11, 0.012))
    k = mb.build(f"{name}_knob", {"k": knob}, col)
    k.parent = piv
    return piv


def antique_mirror(center, normal_axis="-x", name="Mirror", w=1.0, h=1.25):
    """앤티크 거울 틀 (금빛 테 + 꼭대기 장식). 유리는 따로 (mirror_glass)."""
    col = _col("Props")
    gold = M("MirrorGold", (196, 150, 70), 0.28, metal=1.0)
    dark = M("MirrorWood", (60, 36, 24), 0.5)
    cx, cy, cz = center
    mb = MS.MB()
    fw = 0.09
    d = 0.06
    sx = -1 if normal_axis == "-x" else 1
    x = cx + sx * d / 2
    mb.box("g", (x, cy, cz + h / 2 + fw / 2), (d, w + 2 * fw, fw))
    mb.box("g", (x, cy, cz - h / 2 - fw / 2), (d, w + 2 * fw, fw))
    mb.box("g", (x, cy - w / 2 - fw / 2, cz), (d, fw, h))
    mb.box("g", (x, cy + w / 2 + fw / 2, cz), (d, fw, h))
    # 꼭대기 장식 (계단식 박공 + 구슬)
    for i, (ww, zz) in enumerate(((w * 0.8, 0.07), (w * 0.5, 0.06), (w * 0.22, 0.05))):
        mb.box("g", (x, cy, cz + h / 2 + fw + 0.035 + i * 0.06), (d * 0.9, ww, zz))
    mb.cyl("g", (x, cy, cz + h / 2 + fw + 0.24), 0.035, 0.07, 12, axis="x")
    for s in (-1, 1):
        mb.cyl("g", (x, cy + s * (w / 2 + fw / 2), cz + h / 2 + fw / 2), 0.05, d * 1.2, 14, axis="x")
        mb.cyl("g", (x, cy + s * (w / 2 + fw / 2), cz - h / 2 - fw / 2), 0.05, d * 1.2, 14, axis="x")
    ob = mb.build(name, {"g": gold, "w": dark}, col, bevel=0.006)
    return ob


def mirror_glass(center, w, h, name="MirrorGlass", facing="-x"):
    """거울 유리 재질: 반사 ↔ 김(안개) ↔ 투명(거울 속 세계로 열림). 값은 node 이름으로 조절:
       'Fog' (0~1, 가장자리부터 김이 서림), 'Open' (0~1, 투명해져 뒤가 보임), 'Ripple'(물결)"""
    col = _col("Props")
    m = bpy.data.materials.new(name)
    m.use_nodes = True
    nt = m.node_tree
    N, L = nt.nodes, nt.links
    for n in list(N):
        N.remove(n)
    out = N.new("ShaderNodeOutputMaterial")
    glossy = N.new("ShaderNodeBsdfPrincipled")
    glossy.inputs["Base Color"].default_value = (0.86, 0.88, 0.9, 1)
    glossy.inputs["Metallic"].default_value = 1.0
    glossy.inputs["Roughness"].default_value = 0.015
    fogb = N.new("ShaderNodeBsdfPrincipled")
    fogb.inputs["Base Color"].default_value = (0.78, 0.8, 0.84, 1)
    fogb.inputs["Roughness"].default_value = 0.6
    fogb.inputs["Transmission Weight"].default_value = 0.0
    tr = N.new("ShaderNodeBsdfTransparent")
    # 김 마스크: 가장자리 거리 + 노이즈
    tc = N.new("ShaderNodeTexCoord")
    sep = N.new("ShaderNodeSeparateXYZ")
    L.new(tc.outputs["Generated"], sep.inputs[0])
    def edge(comp):
        a = N.new("ShaderNodeMath"); a.operation = "SUBTRACT"; a.inputs[1].default_value = 0.5
        L.new(sep.outputs[comp], a.inputs[0])
        b = N.new("ShaderNodeMath"); b.operation = "ABSOLUTE"
        L.new(a.outputs[0], b.inputs[0])
        return b.outputs[0]
    # 유리 평면이 YZ 평면이므로 Generated 의 Y, Z 사용
    mx = N.new("ShaderNodeMath"); mx.operation = "MAXIMUM"
    L.new(edge("Y"), mx.inputs[0]); L.new(edge("Z"), mx.inputs[1])
    nz = N.new("ShaderNodeTexNoise"); nz.inputs["Scale"].default_value = 9.0; nz.inputs["Detail"].default_value = 5.0
    L.new(tc.outputs["Generated"], nz.inputs["Vector"])
    nzm = N.new("ShaderNodeMath"); nzm.operation = "MULTIPLY"; nzm.inputs[1].default_value = 0.35
    L.new(nz.outputs["Fac"], nzm.inputs[0])
    add = N.new("ShaderNodeMath"); add.operation = "ADD"
    L.new(mx.outputs[0], add.inputs[0]); L.new(nzm.outputs[0], add.inputs[1])
    fogv = N.new("ShaderNodeValue"); fogv.name = "Fog"; fogv.outputs[0].default_value = 0.0
    # thr = 0.85 - Fog*1.1  -> mask = smoothstep(thr, thr+0.08, add)
    thr = N.new("ShaderNodeMath"); thr.operation = "MULTIPLY_ADD"
    L.new(fogv.outputs[0], thr.inputs[0]); thr.inputs[1].default_value = -1.15; thr.inputs[2].default_value = 0.86
    thr2 = N.new("ShaderNodeMath"); thr2.operation = "ADD"; thr2.inputs[1].default_value = 0.1
    L.new(thr.outputs[0], thr2.inputs[0])
    mr = N.new("ShaderNodeMapRange"); mr.interpolation_type = "SMOOTHSTEP"
    L.new(add.outputs[0], mr.inputs["Value"]); L.new(thr.outputs[0], mr.inputs["From Min"]); L.new(thr2.outputs[0], mr.inputs["From Max"])
    mix1 = N.new("ShaderNodeMixShader")
    L.new(mr.outputs[0], mix1.inputs[0]); L.new(glossy.outputs[0], mix1.inputs[1]); L.new(fogb.outputs[0], mix1.inputs[2])
    openv = N.new("ShaderNodeValue"); openv.name = "Open"; openv.outputs[0].default_value = 0.0
    mix2 = N.new("ShaderNodeMixShader")
    L.new(openv.outputs[0], mix2.inputs[0]); L.new(mix1.outputs[0], mix2.inputs[1]); L.new(tr.outputs[0], mix2.inputs[2])
    L.new(mix2.outputs[0], out.inputs["Surface"])
    try:
        m.surface_render_method = "DITHERED"
    except Exception:
        pass
    mb = MS.MB()
    cx, cy, cz = center
    mb.poly("g", [(cx, cy + w / 2, cz - h / 2), (cx, cy - w / 2, cz - h / 2), (cx, cy - w / 2, cz + h / 2), (cx, cy + w / 2, cz + h / 2)]
            if facing == "-x" else
            [(cx, cy - w / 2, cz - h / 2), (cx, cy + w / 2, cz - h / 2), (cx, cy + w / 2, cz + h / 2), (cx, cy - w / 2, cz + h / 2)])
    ob = mb.build(name, {"g": m}, col)
    return ob, m


def mirror_crack(center, w, h, name="Crack", n=9, seed=3):
    """거울 한가운데서 퍼지는 금 (가는 선들, 빛나는 흰 틈)"""
    import random
    rnd = random.Random(seed)
    col = _col("Props")
    m = pbr.flat_mat("CrackM", (1, 1, 1), 0.3, emit=(0.9, 0.95, 1.0), emit_str=12.0)
    mb = MS.MB()
    cx, cy, cz = center
    for i in range(n):
        ang = 2 * math.pi * i / n + rnd.uniform(-0.2, 0.2)
        r0 = 0.0
        y, z = cy, cz - 0.05
        for k in range(4):
            seg = rnd.uniform(0.12, 0.22)
            a2 = ang + rnd.uniform(-0.35, 0.35)
            y2 = max(cy - w / 2 + 0.02, min(cy + w / 2 - 0.02, y + math.cos(a2) * seg))
            z2 = max(cz - h / 2 + 0.02, min(cz + h / 2 - 0.02, z + math.sin(a2) * seg))
            L_ = math.hypot(y2 - y, z2 - z)
            mb.box("c", (cx - 0.002, (y + y2) / 2, (z + z2) / 2), (0.003, L_, 0.006 - 0.001 * k),
                   MS.rotx(math.atan2(z2 - z, y2 - y)))
            y, z = y2, z2
    ob = mb.build(name, {"c": m}, col)
    ob.hide_render = True
    return ob


def glass_set(m, fog=None, open_=None):
    if fog is not None:
        m.node_tree.nodes["Fog"].outputs[0].default_value = fog
    if open_ is not None:
        m.node_tree.nodes["Open"].outputs[0].default_value = open_


# ================================================================== 집 (거실 · 복도 · 욕실)
def house():
    col = _col("House")
    wall = M("WallPaint", (232, 226, 214), 0.85)
    wall_b = M("WallBlue", (178, 198, 214), 0.85)
    ceil = M("Ceiling", (246, 244, 240), 0.9)
    trim = M("Baseboard", (250, 250, 248), 0.4)
    floor = T("WoodFloor", "wood_floor", tile=1.2)
    import mary_fx as FX
    tile_f = FX.checker_mat("BathChecker", scale=0.5)
    btile = W.tile_mat("BathTile", (232, 238, 240), (150, 156, 160), 0.15)
    mb = MS.MB()
    # 바닥·천장
    mb.box("floor", (-3.5, 0, -0.05), (7.2, 6.2, 0.1))
    mb.box("floor", (2.2, 1.5, -0.05), (4.6, 1.6, 0.1))
    mb.box("tile", (6.4, 1.5, -0.05), (4.2, 7.2, 0.1))
    mb.box("ceil", (-3.5, 0, H + 0.05), (7.2, 6.2, 0.1))
    mb.box("ceil", (2.2, 1.5, H + 0.05), (4.6, 1.6, 0.1))
    mb.box("ceil", (6.4, 1.5, H + 0.05), (4.2, 7.2, 0.1))
    # 거실 벽: 서(-7) 남(-3) 북(3) 동(0, 복도 구멍 y0.8~2.2)
    wall_x(mb, "wall", -7.0, -3.0, 3.0)
    wall_y(mb, "wall", -3.0, -7.0, 0.0, holes=[(-5.2, -3.6, 0.9, 2.1)])          # 창문
    wall_y(mb, "wall", 3.0, -7.0, 0.0)
    wall_x(mb, "wall", 0.0, -3.0, 3.0, holes=[(0.8, 2.2, 0, 2.15)])
    # 복도 벽
    wall_y(mb, "wallb", 0.8, 0.0, 4.4)
    wall_y(mb, "wallb", 2.2, 0.0, 4.4)
    # 욕실 벽 (x 4.4~8.4, y 0~3): 서(4.4, 문 y1.05~1.95) 남(0) 북(3) 동(8.4, 거울 구멍)
    wall_x(mb, "btile", 4.4, BY0, BY1, holes=[(1.05, 1.95, 0, 2.08)])
    wall_y(mb, "btile", BY0, 4.4, 8.4, holes=[(5.7, 6.9, 1.1, 2.4)])            # 남쪽 큰 창 (달빛)
    wall_y(mb, "btile", BY1, 4.4, 8.4)
    wall_x(mb, "btile", BX, BY0, BY1, holes=[(1.0, 2.0, 1.155, 2.395)])         # 거울 유리 뒤 구멍
    # 걸레받이
    for (a, b, y) in ((-7.0, 0.0, -2.93), (-7.0, 0.0, 2.93)):
        mb.box("trim", ((a + b) / 2, y, 0.05), (b - a, 0.02, 0.1))
    mats = {"floor": floor, "tile": tile_f, "ceil": ceil, "wall": wall, "wallb": wall_b, "btile": btile, "trim": trim}
    hs = mb.build("House", mats, col)
    # 문들
    bdoor = door((4.4, 1.05, 0), 0.9, math.radians(90), "BathDoor")      # 경첩 y1.05, 닫힘 = +y 방향
    # 문틀
    fr = M("DoorFrame", (250, 250, 246), 0.4)
    mb = MS.MB()
    mb.box("f", (4.4, 1.02, 1.05), (0.16, 0.05, 2.1))
    mb.box("f", (4.4, 1.98, 1.05), (0.16, 0.05, 2.1))
    mb.box("f", (4.4, 1.5, 2.11), (0.16, 1.0, 0.06))
    mb.box("f", (0.0, 0.78, 1.08), (0.16, 0.05, 2.16))
    mb.box("f", (0.0, 2.22, 1.08), (0.16, 0.05, 2.16))
    mb.box("f", (0.0, 1.5, 2.17), (0.16, 1.5, 0.06))
    mb.build("DoorFrames", {"f": fr}, col, bevel=0.004)
    # 창문 (거실 남쪽) : 밤 하늘 판 + 창틀
    win = M("WinFrame", (250, 250, 248), 0.4)
    night = pbr.flat_mat("NightSky", (0.02, 0.03, 0.08), 1.0, emit=(0.05, 0.08, 0.2), emit_str=1.2)
    mb = MS.MB()
    mb.box("n", (-4.4, -3.3, 1.5), (2.0, 0.02, 1.6))
    for z in (0.9, 2.1):
        mb.box("w", (-4.4, -3.0, z), (1.7, 0.16, 0.06))
    for x in (-5.2, -4.4, -3.6):
        mb.box("w", (x, -3.0, 1.5), (0.06, 0.16, 1.2))
    mb.build("LivingWindow", {"w": win, "n": night}, col)
    mb = MS.MB()
    mb.box("n", (6.3, BY0 - 0.3, 1.75), (1.6, 0.02, 1.5))
    mb.build("BathWindowSky", {"n": night}, col)
    mb = MS.MB()
    for z in (1.1, 2.4):
        mb.box("w", (6.3, BY0, z), (1.3, 0.16, 0.06))
    for x in (5.7, 6.3, 6.9):
        mb.box("w", (x, BY0, 1.75), (0.06, 0.16, 1.3))
    mb.build("BathWinFrame", {"w": win}, col)
    return dict(bathdoor=bdoor)


def living_room(banner=True):
    col = _col("Living")
    sofa = M("Sofa", (96, 110, 150), 0.85)
    sofa_c = M("SofaCushion", (120, 134, 172), 0.9)
    wood = T("Furn", "dark_wooden_planks", tile=1.0)
    rug = M("Rug", (180, 70, 60), 0.95)
    rug2 = M("Rug2", (236, 210, 160), 0.95)
    blk = M("TVBlack", (12, 12, 14), 0.15)
    mb = MS.MB()
    # 소파 (서쪽 벽)
    mb.box("s", (-6.45, 0, 0.22), (0.9, 2.6, 0.44))
    mb.box("s", (-6.85, 0, 0.6), (0.3, 2.6, 0.8))
    for sy in (-1, 1):
        mb.box("s", (-6.45, sy * 1.2, 0.45), (0.9, 0.22, 0.5))
    for sy in (-0.62, 0.62):
        mb.box("c", (-6.4, sy, 0.5), (0.72, 1.12, 0.14))
    # 러그
    mb.box("r", (-3.8, 0, 0.005), (3.6, 3.0, 0.01))
    mb.box("r2", (-3.8, 0, 0.011), (3.2, 2.6, 0.003))
    # 탁자
    mb.box("w", (-4.6, 0, 0.42), (1.2, 0.7, 0.05))
    for sx in (-1, 1):
        for sy in (-1, 1):
            mb.box("w", (-4.6 + sx * 0.52, sy * 0.28, 0.2), (0.05, 0.05, 0.4))
    # TV 장 + TV (동쪽 벽 쪽, 남쪽 코너)
    mb.box("w", (-0.35, -1.6, 0.3), (0.5, 1.8, 0.6))
    mb.box("k", (-0.4, -1.6, 1.05), (0.06, 1.4, 0.8))
    ob = mb.build("LivingFurniture", {"s": sofa, "c": sofa_c, "r": rug, "r2": rug2, "w": wood, "k": blk}, col, bevel=0.01)
    # 피자 상자 (탁자 위) + 열린 상자에 피자
    card = M("Cardboard", (196, 160, 112), 0.85)
    red = M("PizzaRed", (190, 60, 36), 0.6)
    chs = M("Cheese", (246, 200, 90), 0.5)
    mb = MS.MB()
    mb.box("c", (-4.85, 0.05, 0.47), (0.42, 0.42, 0.04))
    mb.box("c", (-4.85, 0.05, 0.51), (0.42, 0.42, 0.04))
    mb.box("c", (-4.35, -0.05, 0.455), (0.42, 0.42, 0.012))
    mb.box("c", (-4.35, 0.17, 0.66), (0.42, 0.012, 0.42))
    mb.cyl("ch", (-4.35, -0.05, 0.47), 0.18, 0.02, 24)
    for i in range(7):
        a = i * 0.9
        mb.cyl("r", (-4.35 + 0.1 * math.cos(a), -0.05 + 0.1 * math.sin(a), 0.483), 0.025, 0.008, 10)
    mb.build("Pizza", {"c": card, "r": red, "ch": chs}, col)
    # 침낭 4개 (러그 위)
    for i, (x, y, rgb) in enumerate(((-3.3, -1.0, (60, 120, 200)), (-2.6, 0.3, (220, 80, 70)), (-3.4, 1.2, (70, 160, 90)), (-2.0, -0.9, (240, 170, 50)))):
        m = M(f"Bag{i}", rgb, 0.8)
        mb = MS.MB()
        mb.box("b", (0, 0, 0.07), (0.7, 1.8, 0.14))
        mb.box("p", (0, 0.75, 0.16), (0.55, 0.32, 0.12))
        b = mb.build(f"SleepBag{i}", {"b": m, "p": M("Pillow", (248, 248, 248), 0.9)}, col, bevel=0.05)
        b.location = (x, y, 0)
        b.rotation_euler = (0, 0, math.radians([20, -70, 95, 10][i]))
    # 풍선
    for i, (p, rgb) in enumerate((((-6.6, 2.6, 2.2), (230, 60, 80)), ((-6.2, 2.75, 2.35), (60, 140, 240)), ((-5.8, 2.6, 2.15), (250, 200, 50)),
                                  ((-1.2, 2.7, 2.25), (120, 210, 120)), ((-0.8, 2.55, 2.1), (240, 120, 200)), ((-0.5, -2.6, 2.2), (250, 160, 40)))):
        balloon(p, rgb, f"Balloon{i}")
    # 생일 배너 (북쪽 벽): 삼각 깃발 한 장에 한 글자 (글자가 잘리거나 가려지지 않게 큼직하게)
    if banner:
        word = "HAPPY BIRTHDAY JAKE"
        cols = [(230, 70, 80), (60, 150, 240), (250, 196, 50), (90, 190, 110), (230, 120, 200)]
        letters = [c for c in word]
        n = len(letters)
        x0, x1 = -6.3, -0.7
        ink = M("BannerInk", (255, 255, 255), 0.5)
        stringm = M("String", (240, 240, 240), 0.6)
        mbs = MS.MB()
        for i, ch in enumerate(letters):
            x = x0 + (x1 - x0) * i / (n - 1)
            z = 2.35 - 0.12 * math.sin(math.pi * i / (n - 1))
            mbs.box("s", (x, 2.93, z + 0.02), ((x1 - x0) / (n - 1) + 0.01, 0.004, 0.006))
            if ch == " ":
                continue
            m = M(f"Flag{i % 5}", cols[i % 5], 0.8)
            mb = MS.MB()
            hw = 0.14
            mb.poly("f", [(x - hw, 2.92, z), (x, 2.92, z - 0.34), (x + hw, 2.92, z)])
            mb.build(f"Flag_{i}", {"f": m}, col)
            W.text(ch, 0.15, ink, f"FlagTxt_{i}", (x, 2.905, z - 0.1), font=W.FONT, extrude=0.002)
        mbs.build("BannerString", {"s": stringm}, col)
    # 전등 스위치 (동쪽 벽, 복도 입구 남쪽)
    sw = M("Switch", (250, 250, 246), 0.35)
    mb = MS.MB()
    mb.box("s", (-0.07, 0.55, 1.2), (0.02, 0.09, 0.13))
    so = mb.build("SwitchPlate", {"s": sw}, col)
    mb = MS.MB()
    mb.box("s", (0, 0, 0), (0.02, 0.022, 0.045))
    tog = mb.build("SwitchToggle", {"s": M("SwitchT", (236, 236, 230), 0.3)}, col)
    tog.location = (-0.085, 0.55, 1.2)
    # 거실 등 (천장) + 스탠드
    shade = pbr.flat_mat("LampShade", (0.95, 0.9, 0.8), 0.8, emit=(1.0, 0.85, 0.6), emit_str=4.0)
    mb = MS.MB()
    mb.cyl("l", (-3.5, 0, H - 0.08), 0.28, 0.1, 24)
    mb.build("CeilLamp", {"l": shade}, col)
    return dict(switch=tog)


def bathroom():
    col = _col("Bath")
    porc = M("Porcelain", (248, 248, 246), 0.12, coat=0.6)
    chrome = M("Chrome", (220, 222, 226), 0.08, metal=1.0)
    wood = M("Vanity", (240, 236, 228), 0.4)
    curtain = M("Curtain", (120, 20, 34), 0.8)
    vx = BX - 0.28
    mb = MS.MB()
    # 세면대 (거울 밑)
    mb.box("v", (vx, MCY, 0.42), (0.52, 1.2, 0.84))
    mb.box("p", (vx - 0.02, MCY, 0.87), (0.58, 1.26, 0.05))
    mb.box("c", (BX - 0.08, MCY, 0.96), (0.05, 0.05, 0.14))
    mb.box("c", (BX - 0.15, MCY, 1.02), (0.16, 0.035, 0.03))
    # 변기 (북쪽 벽, 서쪽 구석)
    mb.box("p", (5.0, BY1 - 0.3, 0.2), (0.42, 0.5, 0.4))
    mb.box("p", (5.0, BY1 - 0.12, 0.6), (0.48, 0.2, 0.4))
    mb.cyl("p", (5.0, BY1 - 0.48, 0.42), 0.22, 0.05, 24)
    # 둥근 끝 욕조 (북쪽 벽 가운데)
    mb.box("p", (6.7, BY1 - 0.55, 0.38), (1.9, 0.85, 0.5))
    for sx in (-1, 1):
        mb.cyl("p", (6.7 + sx * 0.95, BY1 - 0.55, 0.38), 0.425, 0.5, 24)
    mb.box("c", (6.7, BY1 - 0.55, 0.64), (2.75, 0.9, 0.03))
    # 수건걸이 (서쪽 벽)
    mb.box("c", (4.5, 3.6, 1.2), (0.03, 0.6, 0.02))
    mb.build("BathFixtures", {"p": porc, "c": chrome, "v": wood}, col, bevel=0.01)
    mb = MS.MB()
    for i in range(5):                                   # 벨벳 커튼 (창 양옆)
        for x0 in (5.25, 6.95):
            x = x0 + i * 0.08
            mb.box("k", (x, BY0 + 0.14 + 0.04 * math.sin(i * 1.7), 1.35), (0.08, 0.1, 2.5))
    mb.build("ShowerCurtain", {"k": curtain}, col)
    mb = MS.MB()
    mb.box("t", (4.53, 3.6, 0.95), (0.04, 0.5, 0.5))
    mb.build("Towel", {"t": M("Towel", (240, 196, 120), 0.95)}, col, bevel=0.01)
    frame = antique_mirror((BX - 0.06, MCY, MCZ), "-x", "BathMirror", 1.0, 1.24)
    glass, gm = mirror_glass((GX, MCY, MCZ), 1.0, 1.24, "BathGlass")
    cd = candle((BX - 0.36, MCY - 0.45, 0.895), "Candle")
    # 화려한 장식: 거울 양옆 금빛 촛대(불 꺼짐), 천장 샹들리에(불 꺼짐), 벽 아래 판넬, 둥근 깔개
    gold = M("MirrorGold", (196, 150, 70), 0.28, metal=1.0)
    mb = MS.MB()
    for y in (MCY - 1.05, MCY + 1.05):
        mb.cyl("g", (BX - 0.25, y, 0.03), 0.16, 0.06, 20)
        mb.cyl("g", (BX - 0.25, y, 0.8), 0.025, 1.55, 12)
        mb.box("g", (BX - 0.25, y, 1.55), (0.05, 0.5, 0.03))
        for dy in (-0.24, 0, 0.24):
            mb.cyl("g", (BX - 0.25, y + dy, 1.6), 0.035, 0.06, 12)
    cx = 6.4
    mb.cyl("g", (cx, MCY, H - 0.08), 0.012, 0.16, 8)
    mb.cyl("g", (cx, MCY, H - 0.16), 0.3, 0.025, 32)
    for k in range(8):
        a_ = k * math.pi / 4
        mb.cyl("g", (cx + 0.3 * math.cos(a_), MCY + 0.3 * math.sin(a_), H - 0.13), 0.025, 0.04, 10)
    mb.build("BathGold", {"g": gold}, col, bevel=0.004)
    wx = M("CandelabraWax", (246, 238, 220), 0.45)
    mb = MS.MB()
    for y in (MCY - 1.05, MCY + 1.05):
        for dy in (-0.24, 0, 0.24):
            mb.cyl("w", (BX - 0.25, y + dy, 1.71), 0.016, 0.16, 10)
    for k in range(8):
        a_ = k * math.pi / 4
        mb.cyl("w", (cx + 0.3 * math.cos(a_), MCY + 0.3 * math.sin(a_), H - 0.07), 0.012, 0.07, 8)
    mb.build("BathCandelabraWax", {"w": wx}, col)
    panel = M("BathPanel", (40, 70, 80), 0.5)
    mb = MS.MB()
    for c_ in (BY0 + 0.07, BY1 - 0.07):
        mb.box("p", (6.4, c_, 0.55), (4.0, 0.03, 1.1))
    mb.box("p", (4.47, (BY0 + 1.05) / 2, 0.55), (0.03, 1.05 - BY0, 1.1))
    mb.box("p", (4.47, (1.95 + BY1) / 2, 0.55), (0.03, BY1 - 1.95, 1.1))
    mb.build("BathPanels", {"p": panel}, col)
    rugm = M("BathRug", (150, 30, 44), 0.95)
    mb = MS.MB()
    mb.cyl("r", (6.9, MCY, 0.006), 1.3, 0.012, 48)
    mb.cyl("t", (6.9, MCY, 0.013), 1.15, 0.004, 48)
    mb.build("BathRugOb", {"r": rugm, "t": M("BathRugTrim", (220, 180, 90), 0.8)}, col)
    return dict(glass=glass, glass_m=gm, candle=cd, mirror=frame)


def mirror_world():
    """거울 뒤 '거울 속 세계': 어두운 공간 + 안개 + 푸른 빛 (x BX+0.06 ~ BX+2.9)"""
    col = _col("MirrorWorld")
    dk = M("MWDark", (20, 24, 34), 0.95)
    x0, x1 = BX + 0.07, BX + 2.9
    xm, xl = (x0 + x1) / 2, x1 - x0
    mb = MS.MB()
    mb.box("d", (xm, MCY, 0.05), (xl, 3.0, 0.1))
    mb.box("d", (xm, MCY, H), (xl, 3.0, 0.1))
    mb.box("d", (x1, MCY, H / 2), (0.1, 3.0, H))
    mb.box("d", (xm, 0.0, H / 2), (xl, 0.1, H))
    mb.box("d", (xm, 3.0, H / 2), (xl, 0.1, H))
    mb.build("MWBox", {"d": dk}, col)
    fog = bpy.data.materials.new("MWFog")
    fog.use_nodes = True
    nt = fog.node_tree
    for n in list(nt.nodes):
        nt.nodes.remove(n)
    out = nt.nodes.new("ShaderNodeOutputMaterial")
    pv = nt.nodes.new("ShaderNodeVolumePrincipled")
    pv.name = "Vol"
    pv.inputs["Density"].default_value = 0.9
    pv.inputs["Color"].default_value = (0.8, 0.85, 0.95, 1)
    nt.links.new(pv.outputs[0], out.inputs["Volume"])
    mb = MS.MB()
    mb.box("f", (xm + 0.05, MCY, 1.3), (xl - 0.2, 2.8, 2.5))
    fo = mb.build("MWFogVol", {"f": fog}, col)
    L = bpy.data.lights.new("MWLight", "POINT")
    L.energy, L.color, L.shadow_soft_size = 60.0, (0.55, 0.7, 1.0), 0.5
    lo = bpy.data.objects.new("MWLight", L)
    col.objects.link(lo)
    lo.location = (BX + 1.6, MCY, 2.2)
    return dict(fog=fo, fog_m=fog, light=lo)


def help_letters():
    """김 서린 유리에 손가락으로 쓴 'HELP ME' (글자별로 나타남). 바른 글자로 (시청자가 읽게)"""
    ink = pbr.flat_mat("Wiped", (0.05, 0.06, 0.08), 0.05, metal=0.0)
    obs = []
    word = "HELP ME"
    xs = [i - (len(word) - 1) / 2 for i in range(len(word))]
    for i, (ch, k) in enumerate(zip(word, xs)):
        if ch == " ":
            continue
        ob = W.text(ch, 0.24, ink, f"Help_{i}", (GX - 0.005, MCY - k * 0.135, MCZ + 0.03),
                    rot=(math.radians(90), 0, math.radians(-90)), font=W.FONT_KID, extrude=0.0005)
        ob.hide_render = True
        obs.append(ob)
    return obs

def hallway_props():
    col = _col("Hall")
    frame = M("PicFrame", (40, 36, 34), 0.5)
    mb = MS.MB()
    for i, x in enumerate((1.0, 2.6)):
        mb.box("f", (x, 2.13, 1.55), (0.5, 0.03, 0.4))
    mb.build("HallFrames", {"f": frame}, col)
    pic = M("PicArt", (120, 160, 190), 0.8)
    mb = MS.MB()
    for x in (1.0, 2.6):
        mb.box("p", (x, 2.11, 1.55), (0.42, 0.01, 0.32))
    mb.build("HallPics", {"p": pic}, col)
    lamp = pbr.flat_mat("HallLampM", (0.9, 0.85, 0.7), 0.6, emit=(1.0, 0.8, 0.5), emit_str=2.0)
    mb = MS.MB()
    mb.cyl("l", (2.2, 1.5, H - 0.05), 0.15, 0.06, 20)
    mb.build("HallLamp", {"l": lamp}, col)


# ================================================================== 1925 방
def old_room(dusty=False):
    col = _col("OldRoom")
    X = 40.0
    paper = W.stripe_wallpaper("OldPaper")
    floor = T("OldFloor", "medieval_wood", tile=1.4)
    ceil = M("OldCeil", (232, 222, 200), 0.9)
    trim = M("OldTrim", (90, 60, 40), 0.6)
    mb = MS.MB()
    mb.box("f", (X + 3, 0, -0.05), (6.2, 5.2, 0.1))
    mb.box("c", (X + 3, 0, H + 0.05), (6.2, 5.2, 0.1))
    wall_x(mb, "p", X, -2.5, 2.5)
    wall_x(mb, "p", X + 6, -2.5, 2.5, holes=[(-0.5, 0.5, 1.155, 2.395)])
    wall_y(mb, "p", -2.5, X, X + 6, holes=[(X + 1.0, X + 2.2, 0.0, 2.1), (X + 3.6, X + 5.0, 0.9, 2.2)])   # 문 + 창문
    wall_y(mb, "p", 2.5, X, X + 6)
    for y in (-2.43, 2.43):
        mb.box("t", (X + 3, y, 0.07), (6, 0.02, 0.14))
    mb.build("OldShell", {"f": floor, "c": ceil, "p": paper, "t": trim}, col)
    # 창문 밖 (낮 하늘 판 — 세피아로 바뀌므로 밝은 하늘색)
    sky = pbr.flat_mat("OldSky", (0.6, 0.75, 0.9), 1.0, emit=(0.75, 0.85, 1.0), emit_str=3.0 if not dusty else 0.15)
    mb = MS.MB()
    mb.box("s", (X + 4.3, -2.8, 1.55), (1.6, 0.02, 1.5))
    mb.build("OldWinSky", {"s": sky}, col)
    door((X + 1.0, -2.5, 0), 1.2, 0.0, "OldDoor", mat=M("OldDoorM", (110, 72, 46), 0.6))
    # 탁자 + 레이스 천 + 케이크(촛불 8개)
    wood = M("OldWood", (100, 66, 42), 0.55)
    lace = M("Lace", (250, 246, 236), 0.9)
    cream = M("Cream", (252, 236, 236), 0.4)
    pink = M("CakePink", (244, 170, 186), 0.45)
    straw = M("Strawberry", (210, 30, 44), 0.3, coat=0.5)
    mb = MS.MB()
    mb.box("w", (X + 3.0, 0.9, 0.74), (1.6, 0.9, 0.05))
    for sx in (-1, 1):
        for sy in (-1, 1):
            mb.box("w", (X + 3.0 + sx * 0.7, 0.9 + sy * 0.36, 0.36), (0.06, 0.06, 0.72))
    mb.box("l", (X + 3.0, 0.9, 0.77), (1.7, 1.0, 0.01))
    mb.build("OldTable", {"w": wood, "l": lace}, col, bevel=0.005)
    cake_objs = []
    if not dusty:
        mb = MS.MB()
        mb.cyl("p", (X + 3.0, 0.9, 0.87), 0.24, 0.18, 32)
        mb.cyl("c", (X + 3.0, 0.9, 0.97), 0.25, 0.03, 32)
        mb.cyl("p", (X + 3.0, 0.9, 1.04), 0.16, 0.13, 32)
        mb.cyl("c", (X + 3.0, 0.9, 1.11), 0.165, 0.025, 32)
        for i in range(10):
            a = i * 2 * math.pi / 10
            mb.cyl("s", (X + 3.0 + 0.2 * math.cos(a), 0.9 + 0.2 * math.sin(a), 1.0), 0.025, 0.04, 10)
        cake = mb.build("Cake", {"p": pink, "c": cream, "s": straw}, col)
        cake_objs.append(cake)
        cands = []
        for i in range(8):
            a = i * 2 * math.pi / 8
            c = candle((X + 3.0 + 0.1 * math.cos(a), 0.9 + 0.1 * math.sin(a), 1.12), f"CakeCandle{i}", h=0.07, r=0.008)
            c["dish"] = None
            cands.append(c)
        # 받침 접시는 숨김
        for o in bpy.data.objects:
            if o.name.startswith("CakeCandle") and o.name.endswith("_dish"):
                o.hide_render = True
                o.hide_viewport = True
    else:
        cands = []
        # 먼지 덮인 천 (가구 위)
        sheet = M("DustSheet", (200, 196, 186), 0.95)
        mb = MS.MB()
        mb.box("s", (X + 3.0, 0.9, 0.8), (1.8, 1.1, 0.06))
        mb.build("DustCloth", {"s": sheet}, col, bevel=0.03)
    # 배너 "Happy 8th Birthday, Mary" (북쪽 벽, 글자 전부 보이게)
    if not dusty:
        ribbon_m = M("OldBanner", (236, 214, 170), 0.8)
        ink = M("OldInk", (150, 40, 50), 0.6)
        mb = MS.MB()
        mb.box("b", (X + 3.0, 2.43, 2.1), (1.9, 0.01, 0.56))
        mb.build("OldBannerCloth", {"b": ribbon_m}, col)
        W.text("Happy 8th Birthday\nMary", 0.17, ink, "OldBannerTxt", (X + 3.0, 2.42, 2.1), font=W.FONT_KID, extrude=0.002)   # 두 줄 (세로 화면에 전부 들어오게)
    # 의자 2개, 축음기 대신 장식장
    mb = MS.MB()
    for (x, y) in ((X + 2.0, 0.9), (X + 4.0, 0.9)):
        mb.box("w", (x, y, 0.45), (0.45, 0.45, 0.05))
        mb.box("w", (x, y + 0.2, 0.75), (0.45, 0.05, 0.6))
        for sx in (-1, 1):
            for sy in (-1, 1):
                mb.box("w", (x + sx * 0.19, y + sy * 0.19, 0.22), (0.04, 0.04, 0.44))
    mb.box("w", (X + 0.35, 1.6, 0.9), (0.6, 1.2, 1.8))
    mb.build("OldChairs", {"w": wood}, col, bevel=0.005)
    # 같은 앤티크 거울 (동쪽 벽) + 유리 + 뒤 공간
    antique_mirror((X + 5.94, 0.0, 1.775), "-x", "OldMirror", 1.0, 1.24)
    glass, gm = mirror_glass((X + 5.905, 0.0, 1.775), 1.0, 1.24, "OldGlass")
    dk = M("MWDark", (20, 24, 34), 0.95)
    mb = MS.MB()
    # 거울 속 공간: 앞(-x)이 뚫린 상자 (벽 5장) — 통째 상자면 바깥면이 안을 가림
    x0, x1 = X + 6.07, X + 8.8
    xm, xl = (x0 + x1) / 2, x1 - x0
    mb.box("d", (xm, 0, 0.05), (xl, 3.0, 0.1))
    mb.box("d", (xm, 0, H), (xl, 3.0, 0.1))
    mb.box("d", (x1, 0, H / 2), (0.1, 3.0, H))
    mb.box("d", (xm, -1.5, H / 2), (xl, 0.1, H))
    mb.box("d", (xm, 1.5, H / 2), (xl, 0.1, H))
    mb.build("OldMW", {"d": dk}, col)
    # 등잔 (낮이라 약하게)
    return dict(glass=glass, glass_m=gm, candles=cands, X=X)


# ================================================================== 교실
def classroom():
    col = _col("Class")
    X = 80.0
    wall = M("ClassWall", (238, 232, 210), 0.85)
    lower = M("ClassWallLow", (150, 186, 170), 0.85)
    floor = T("ClassFloor", "wood_floor", tile=1.0, tint=(1.0, 0.95, 0.88))
    ceil = M("ClassCeil", (248, 248, 246), 0.9)
    brick = T("Brick", "red_brick_03", tile=1.0)
    mb = MS.MB()
    mb.box("f", (X + 4, 0, -0.05), (8.2, 7.2, 0.1))
    mb.box("c", (X + 4, 0, 3.05), (8.2, 7.2, 0.1))
    win_holes = [(-2.6, -1.2, 0.9, 2.4), (-0.7, 0.7, 0.9, 2.4), (1.2, 2.6, 0.9, 2.4)]
    wall_x(mb, "w", X, -3.5, 3.5, h=3.0)
    wall_x(mb, "w", X + 8, -3.5, 3.5, holes=win_holes, h=3.0)            # 동쪽 창
    wall_y(mb, "w", 3.5, X, X + 8, h=3.0)                                 # 북쪽 칠판 벽
    wall_y(mb, "w", -3.5, X, X + 8, holes=[(X + 0.6, X + 1.6, 0.0, 2.1)], h=3.0)
    # 아래쪽 벽 색 띠
    mb.box("l", (X + 4, 3.43, 0.5), (8, 0.02, 1.0))
    mb.box("l", (X + 0.07, 0, 0.5), (0.02, 7, 1.0))
    # 바깥 벽돌 (동쪽 외벽)
    wall_x(mb, "b", X + 8.14, -4.5, 4.5, holes=win_holes, h=4.0, t=0.16)
    mb.build("ClassShell", {"w": wall, "l": lower, "f": floor, "c": ceil, "b": brick}, col)
    # 창틀
    wf = M("ClassWin", (250, 250, 248), 0.4)
    glass = pbr.flat_mat("WinGlass", (0.9, 0.95, 1.0), 0.02)
    gbs = glass.node_tree.nodes["Principled BSDF"]
    gbs.inputs["Transmission Weight"].default_value = 1.0
    mb = MS.MB()
    for (a, b, za, zb) in win_holes:
        m = (a + b) / 2
        mb.box("w", (X + 8.05, m, za), (0.3, b - a, 0.06))
        mb.box("w", (X + 8.05, m, zb), (0.3, b - a, 0.06))
        mb.box("w", (X + 8.05, m, (za + zb) / 2), (0.3, 0.05, zb - za))
    mb.build("ClassWinFrames", {"w": wf}, col)
    # 칠판 + 글자
    board = M("Chalkboard", (40, 66, 52), 0.9)
    bf = M("BoardFrame", (150, 110, 70), 0.6)
    chalk = M("Chalk", (240, 240, 232), 0.9)
    mb = MS.MB()
    mb.box("b", (X + 4, 3.42, 1.7), (3.6, 0.03, 1.2))
    mb.box("f", (X + 4, 3.4, 1.07), (3.7, 0.08, 0.05))
    mb.box("f", (X + 4, 3.4, 2.33), (3.7, 0.06, 0.05))
    mb.build("Board", {"b": board, "f": bf}, col)
    W.text("Welcome, Mary!", 0.22, chalk, "BoardTxt", (X + 4, 3.395, 2.02), font=W.FONT_KID, extrude=0.001)   # 높이 올림: 메리 클로즈업에 반쯤 걸리지 않게
    # 책상 3x3 + 의자
    desk = M("Desk", (200, 160, 110), 0.5)
    metal = M("DeskMetal", (90, 96, 106), 0.4, metal=0.7)
    mb = MS.MB()
    desks = []
    for i, x in enumerate((X + 2.4, X + 4.0, X + 5.6)):
        for j, y in enumerate((1.2, -0.3, -1.8)):
            desks.append((x, y))
            mb.box("d", (x, y, 0.72), (1.0, 0.6, 0.04))
            for sx in (-1, 1):
                mb.box("m", (x + sx * 0.45, y, 0.36), (0.04, 0.5, 0.72))
            mb.box("d", (x, y - 0.55, 0.44), (0.45, 0.42, 0.04))
            mb.box("d", (x, y - 0.75, 0.7), (0.45, 0.03, 0.4))
            mb.box("m", (x, y - 0.55, 0.22), (0.04, 0.04, 0.44))
    mb.build("Desks", {"d": desk, "m": metal}, col, bevel=0.005)
    # 선생님 책상
    mb = MS.MB()
    mb.box("d", (X + 1.4, 2.6, 0.75), (1.4, 0.7, 0.05))
    mb.box("d", (X + 1.4, 2.6, 0.37), (1.3, 0.6, 0.72))
    mb.build("TeacherDesk", {"d": desk}, col, bevel=0.005)
    # 작은 세면대 + 거울 (서쪽 벽)
    porc = M("Porcelain", (248, 248, 246), 0.12, coat=0.6)
    mb = MS.MB()
    mb.box("p", (X + 0.3, -2.6, 0.8), (0.45, 0.6, 0.12))
    mb.build("ClassSink", {"p": porc}, col)
    cm = pbr.flat_mat("ClassMirrorM", (0.88, 0.9, 0.92), 0.01, metal=1.0)
    mb = MS.MB()
    mb.box("m", (X + 0.075, -2.6, 1.55), (0.01, 1.0, 0.8))
    mb.build("ClassMirror", {"m": cm}, col)
    mb = MS.MB()
    mb.box("f", (X + 0.066, -2.6, 1.55), (0.012, 1.08, 0.88))   # 틀은 거울 뒤 (앞을 가리지 않게)
    mb.build("ClassMirrorFrame", {"f": wf}, col)
    # 바깥: 잔디 + 나무 몇 그루 (창밖으로 보이는 것)
    grass = T("Lawn", "leafy_grass", tile=3.0)
    mb = MS.MB()
    mb.box("g", (X + 20, 0, -0.06), (24, 40, 0.1))
    mb.build("Lawn", {"g": grass}, col)
    return dict(X=X, desks=desks)


# ================================================================== 텐트 (뒷마당, 밤)
def tent():
    col = _col("Tent")
    X = -40.0
    grass = T("YardGrass", "leafy_grass", tile=2.0, gain=0.5)
    cloth = M("TentCloth", (230, 120, 40), 0.85)
    cloth2 = M("TentFloor", (60, 80, 110), 0.9)
    mb = MS.MB()
    mb.box("g", (X, 0, -0.05), (20, 20, 0.1))
    mb.build("Yard", {"g": grass}, col)
    mb = MS.MB()
    w, l, h = 3.6, 3.6, 2.2
    mb.box("f", (X, 0, 0.01), (w, l, 0.02))
    for s in (-1, 1):
        mb.poly("c", [(X + s * w / 2, -l / 2, 0), (X + s * w / 2, l / 2, 0), (X, l / 2, h), (X, -l / 2, h)]
                if s < 0 else [(X + s * w / 2, l / 2, 0), (X + s * w / 2, -l / 2, 0), (X, -l / 2, h), (X, l / 2, h)])
    mb.poly("c", [(X - w / 2, l / 2, 0), (X + w / 2, l / 2, 0), (X, l / 2, h)])
    tb = mb.build("TentBody", {"c": cloth, "f": cloth2}, col)
    return dict(X=X)


def flashlight(name, parent=None, loc=(0, 0, 0), aim_up=True, energy=40.0):
    col = _col("Props")
    body = M("FlashBody", (40, 40, 46), 0.4, metal=0.4)
    lens = pbr.flat_mat("FlashLens", (1, 1, 0.9), 0.1, emit=(1.0, 0.95, 0.8), emit_str=20)
    mb = MS.MB()
    mb.cyl("b", (0, 0, 0), 0.022, 0.16, 14)
    mb.cyl("l", (0, 0, 0.085), 0.03, 0.012, 14)
    ob = mb.build(name, {"b": body, "l": lens}, col)
    ob.location = loc
    if parent:
        ob.parent = parent
    L = bpy.data.lights.new(f"{name}_spot", "SPOT")
    L.energy, L.spot_size, L.spot_blend, L.color, L.shadow_soft_size = energy, math.radians(60), 0.5, (1.0, 0.95, 0.85), 0.02
    lo = bpy.data.objects.new(f"{name}_spot", L)
    col.objects.link(lo)
    lo.parent = ob
    lo.location = (0, 0, 0.1)
    lo.rotation_euler = (math.pi, 0, 0) if aim_up else (0, 0, 0)     # 스팟 기본 방향은 -Z
    lo.location = (0, 0, 0.1) if aim_up else (0, 0, -0.1)
    return ob, lo






