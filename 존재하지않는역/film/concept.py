"""배경 시안 스틸 (장소마다 1장): blender -b --factory-startup --python concept.py -- <장소> [pct] [samples]
장소: car_city, fog_platform, sunflower, clouds, stars, car_end"""
import math
import os
import sys

D = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, D)
import train_world as TW  # noqa: E402
import bpy  # noqa: E402
from mathutils import Vector  # noqa: E402
import look  # noqa: E402
import cast  # noqa: E402

a = sys.argv[sys.argv.index("--") + 1:]
where = a[0]
pct = int(a[1]) if len(a) > 1 else 50
smp = int(a[2]) if len(a) > 2 else 48
R_ = math.radians
OUT = os.path.join(D, "..", "out", "concept")
os.makedirs(OUT, exist_ok=True)

look.clear_scene()
sc = bpy.context.scene
F = TW.FLOOR


def haru(loc, yaw_deg, emo=(("평온", 0.8),), scale=1.0, name="Haru", outfit="하루"):
    ch, tl = cast.make(name, outfit, loc, R_(yaw_deg), scale=scale, emo=emo)
    fc, b = tl.eval(0.5)
    ch.pose(b, 0.5)
    ch.set_face(fc, 0.5)
    return ch


def cam(loc, tgt, lens, fstop=4.0):
    c = look.camera(Vector(loc), Vector(tgt), lens=lens, dof=(Vector(tgt) - Vector(loc)).length, fstop=fstop)
    sc.camera = c
    return c


if where == "car_city":
    cars = TW.train(-8.5, 2, "Tr", lit=1.0)
    TW.city_lights(-300, 300, -1, "CityL", 2)
    TW.city_lights(-300, 300, 1, "CityR", 9)
    look.world("modern_buildings_night", strength=0.25)
    c0 = cars[0]
    sx = c0["x0"] + 3.0
    haru((sx + 2.0, 0.35, F), 200, emo=(("평온", 0.6),))
    cam((c0["x0"] + 13.5, -0.55, F + 1.35), (sx, 0.9, F + 1.0), 18, 5.6)
elif where == "fog_platform":
    TW.track(-200, 200, 0.0)
    pl = TW.fog_platform(-30, 30, 1)
    cars = TW.train(-80, 2, "Tr", lit=0.8)
    look.world("kloppenheim_04", strength=0.9)
    look.fog((-120, -120, -2), (120, 120, 30), density=0.012, color=(0.8, 0.86, 0.95), anisotropy=0.5, name="RoomFog")
    for lo in pl["lamps"]:
        lo.data.energy = 220
    haru((1.0, pl["y_edge"] + 1.4, F), 180 + 25, emo=(("놀람", 0.7),))
    cond = haru((12.0, pl["y_edge"] + 1.6, F), 120, name="Conductor", outfit="실루엣")
    TW.conductor_hat(cond)
    cam((-6.0, -1.0, F + 1.2), (4.0, pl["y_edge"] + 1.4, F + 1.6), 20, 5.6)
elif where == "sunflower":
    TW.track(-400, 400, 0.0, ballast=True)
    TW.sunflower_field2((0, 0), (300, 300))
    TW.painted_sky(TW.SUNSET, sun_az=50, sun_el=3, strength=1.0)
    look.sun(elev_deg=5, azim_deg=50, energy=3.0, color=(1.0, 0.52, 0.22))
    kid = haru((6.0, 9.0, 0.0), 210, emo=(("기쁨", 0.9),), scale=0.78, name="KidHaru")
    TW.mochi((7.2, 8.2, 0.0), R_(130), 1.0)
    cam((0.5, 1.2, 4.6), (6.5, 8.5, 0.6), 26, 5.6)
elif where == "clouds":
    TW.sky_track(-400, 400, 0.0)
    TW.puff_clouds((0, 0), (900, 900), z=-12.0, clear_y=4.0, r=(2.0, 8.0), density=0.03, mat=TW.cloud_mat("PuffCloud", (1.0, 0.74, 0.76), (1.0, 0.5, 0.45)))
    cars = TW.train(-30, 3, "Tr", lit=0.7)
    TW.painted_sky(TW.PINKGOLD, sun_az=160, sun_el=3, glow=(1.0, 0.55, 0.25), glow_str=6.0, glow_pow=10.0, strength=0.8)
    look.sun(elev_deg=5, azim_deg=160, energy=4.0, color=(1.0, 0.55, 0.35))
    TW.mochi((10.0, 3.2, 0.25), R_(180), 1.2)
    cam((30.0, -8.0, 4.0), (0.0, 4.0, 0.5), 18, 8.0)
elif where == "stars":
    TW.track(-60, 60, 0.0, ballast=False)
    st = TW.star_station(-14, 14, 1)
    TW.shooting_stars((0, 40, 12))
    TW.star_dust((0, 20, 0))
    TW.puff_clouds((0, 0), (500, 500), z=-12.0, mat=TW.cloud_mat("NightCloud", (0.06, 0.08, 0.16), (0.2, 0.3, 0.8)), clear_y=2.0)
    look.world("kloppenheim_02_puresky", strength=1.0, rot_deg=120)
    cars = TW.train(-40, 2, "Tr", lit=0.9)
    TW.mochi((1.0, st["y_edge"] + 1.2, F), R_(180), 1.0)
    cam((5.5, -0.2, F + 1.4), (1.0, st["y_edge"] + 1.2, F + 0.6), 22, 3.2)
else:
    raise SystemExit("unknown " + where)

look.preset("CYCLES", "final", samples=smp, pct=pct)
sc.view_settings.exposure = {"car_city": 0.0, "fog_platform": 0.6, "sunflower": 0.0, "clouds": 0.0, "stars": 0.0}.get(where, 0.0)
sc.render.filepath = os.path.join(OUT, f"{where}.png")
bpy.ops.render.render(write_still=True)
print("SAVED", sc.render.filepath)
