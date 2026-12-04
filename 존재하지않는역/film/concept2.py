"""실사풍 배경 시안 v2: blender -b --factory-startup --python concept2.py -- <장소> [pct] [samples]"""
import math
import os
import sys

D = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, D)
import train_world as TW  # noqa: E402
import real_world as RW  # noqa: E402
import bpy  # noqa: E402
from mathutils import Vector  # noqa: E402
import look  # noqa: E402
import cast  # noqa: E402

a = sys.argv[sys.argv.index("--") + 1:]
where = a[0]
pct = int(a[1]) if len(a) > 1 else 50
smp = int(a[2]) if len(a) > 2 else 64
R_ = math.radians
OUT = os.path.join(D, "..", "out", "concept2")
os.makedirs(OUT, exist_ok=True)
look.clear_scene()
sc = bpy.context.scene
F = TW.FLOOR
EXPO = 0.0


def haru(loc, yaw_deg, emo=(("평온", 0.8),), scale=1.0, name="Haru", outfit="하루"):
    ch, tl = cast.make(name, outfit, loc, R_(yaw_deg), scale=scale, emo=emo)
    fc, b = tl.eval(0.5)
    ch.pose(b, 0.5)
    ch.set_face(fc, 0.5)
    return ch


def cam(loc, tgt, lens, fstop=4.0, focus=None):
    c = look.camera(Vector(loc), Vector(tgt), lens=lens, dof=((Vector(focus or tgt) - Vector(loc)).length), fstop=fstop)
    sc.camera = c
    return c


if where == "sunflower":
    TW.track(-300, 300, 0.0)
    sun_az = RW.hdri_sun_dir('qwantani_sunset_puresky')[0]
    view_az = sun_az + 10                        # 해를 화면 안에 (역광: 꽃잎이 빛나고 아이는 금빛 실루엣)
    va = R_(view_az)
    vd = Vector((math.cos(va), math.sin(va), 0))
    # 꽃 얼굴(-y)이 카메라 쪽(-vd)을 보게: yaw = atan2 로 (0,-1) -> -vd
    face_yaw = math.degrees(math.atan2(-vd.y, -vd.x)) + 90
    kid_p = Vector((6.0, 8.6, 0.0))
    cpos = kid_p - vd * 9.0
    RW.sunflower_field_real((0, 0), (220, 220), clearing=((kid_p.x, kid_p.y), 3.4), density=3.2, face_yaw=face_yaw,
                            extra_clear=[((cpos.x, cpos.y), 2.2), (((cpos.x + kid_p.x) / 2, (cpos.y + kid_p.y) / 2), 1.6)])
    info = RW.hdri_world("qwantani_sunset_puresky", strength=0.7, rot_deg=0, sun_energy=5.0, sun_color=(1.0, 0.58, 0.28))
    far = TW.ground_plane("FarField", (3000, 3000), TW.T("FarGrass", "leafy_grass", 8.0, tint=(0.55, 0.5, 0.2)), z=-0.05)
    look.fog((-1500, -1500, -1), (1500, 1500, 40), density=0.0025, color=(1.0, 0.8, 0.6), anisotropy=0.6, name="Haze")
    print("SUN", info["sun_az"], info["sun_el"])
    haru(tuple(kid_p), view_az + 90 + 180 - 30, emo=(("기쁨", 0.9),), scale=0.78, name="KidHaru")
    TW.mochi((kid_p.x + 0.9 * vd.y, kid_p.y - 0.9 * vd.x, 0.0), R_(view_az + 90 + 150), 1.0)
    cp = kid_p - vd * 9.0 + Vector((0, 0, 2.3))
    cam(tuple(cp), (kid_p.x + vd.x * 4, kid_p.y + vd.y * 4, 1.4), 28, 4.0, focus=(kid_p.x, kid_p.y, 0.8))
    EXPO = -0.6
elif where == "clouds":
    TW.sky_track(-500, 500, 0.0)
    RW.cumulus_field((0, 0), (900, 900), z=-16.0, n=800, r=(14, 34), clear_y=6.0)
    cars = TW.train(-30, 3, "Tr", lit=0.7)
    info = RW.hdri_world("kloppenheim_06_puresky", strength=1.0, rot_deg=0, sun_energy=5.0, sun_color=(1.0, 0.62, 0.36))
    print("SUN", info["sun_az"], info["sun_el"])
    az = R_(info["sun_az"])
    tgt = Vector((10.0, 0.0, 1.5))
    cp = tgt - Vector((math.cos(az), math.sin(az), 0)) * 28 + Vector((0, 0, 5.0))
    cp.y = max(cp.y, 6.0) if cp.y > 0 else min(cp.y, -6.0)
    cam(tuple(cp), tuple(tgt), 20, 8.0)
elif where == "car_city":
    cars = TW.train(-8.5, 2, "Tr", lit=1.0)
    RW.hdri_world("modern_buildings_night", strength=0.35, rot_deg=60, sun_energy=0, bg_strength=0.9)
    c0 = cars[0]
    fl = bpy.data.materials[f"Tr0_floor"]
    bs = fl.node_tree.nodes["Principled BSDF"]
    bs.inputs["Roughness"].default_value = 0.22                       # 반짝이는 바닥 (조명 반사)
    haru((c0["x0"] + 5.0, 0.3, F), 200, emo=(("평온", 0.6),))
    cam((c0["x0"] + 13.5, -0.6, F + 1.3), (c0["x0"] + 4.0, 0.5, F + 1.0), 20, 4.0, focus=(c0["x0"] + 5.0, 0.3, F + 1.0))
elif where == "fog_platform":
    TW.track(-200, 200, 0.0)
    pl = TW.fog_platform(-30, 30, 1)
    RW.hdri_world("kloppenheim_04", strength=0.6, rot_deg=0, sun_energy=0, bg_strength=0.7)
    look.fog((-150, -150, -2), (150, 150, 25), density=0.011, color=(0.85, 0.9, 1.0), anisotropy=0.55, name="RoomFog")
    glow = TW.emit_mat("LampGlow", (255, 190, 110), 25.0)
    for lo in pl["lamps"]:
        lo.data.energy = 400
        gb = TW.MS.MB(); gb.box("g", tuple(lo.location), (0.12, 0.12, 0.16)); gb.build(lo.name + "_glow", {"g": glow})
    y0 = pl["y_edge"]
    haru((0.5, y0 + 1.5, F), 140, emo=(("놀람", 0.7),))
    cond = haru((11.0, y0 + 1.7, F), 180 + 40, name="Conductor", outfit="실루엣")
    TW.conductor_hat(cond)
    cam((-5.5, -0.6, F + 1.0), (5.0, y0 + 1.5, F + 1.7), 24, 4.0, focus=(0.5, y0 + 1.5, F + 1.0))
    EXPO = 1.0
elif where == "stars":
    TW.track(-80, 80, 0.0, ballast=False)
    st = TW.star_station(-14, 14, 1)
    RW.cumulus_field((0, 0), (700, 700), z=-22.0, n=500, r=(14, 34), clear_y=4.0, mat=RW.cumulus_mat("NightCum", 5.0, (0.55, 0.62, 0.85)))
    RW.hdri_world("kloppenheim_02_puresky", strength=0.8, rot_deg=150, sun_energy=0, bg_strength=0.9)
    ld = bpy.data.lights.new("Moon", "SUN"); ld.energy, ld.color, ld.angle = 0.6, (0.6, 0.7, 1.0), R_(0.5)
    mo = bpy.data.objects.new("Moon", ld); sc.collection.objects.link(mo); mo.rotation_euler = (R_(55), 0, R_(30))
    TW.shooting_stars((0, 60, 25), n=14)
    cars = TW.train(-45, 2, "Tr", lit=0.9)
    TW.mochi((1.0, st["y_edge"] + 1.2, F), R_(180), 1.0)
    cam((6.5, -0.4, F + 1.3), (0.0, st["y_edge"] + 3.0, F + 2.0), 22, 3.2, focus=(1.0, st["y_edge"] + 1.2, F + 0.4))
else:
    raise SystemExit("unknown " + where)

look.preset("CYCLES", "final", samples=smp, pct=pct)
sc.cycles.volume_bounces = int(os.environ.get("VB", "2"))
if os.environ.get("VSTEP"):
    sc.cycles.volume_step_rate = float(os.environ["VSTEP"])
    sc.cycles.volume_max_steps = 256
sc.view_settings.exposure = EXPO
sc.render.filepath = os.path.join(OUT, f"{where}{os.environ.get('TAG', '')}.png")
bpy.ops.render.render(write_still=True)
print("SAVED", sc.render.filepath)
