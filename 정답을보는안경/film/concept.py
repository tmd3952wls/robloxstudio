"""배경 시안 스틸 (장소마다 1장): blender -b --factory-startup --python concept.py -- <장소> [pct] [samples]
장소: hall_night, classroom, kitchen, bedroom, hall_day, garden"""
import math
import os
import sys

D = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, D)
import glasses_world as GW  # noqa: E402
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


def person(loc, yaw_deg, emo=(("평온", 0.8),), name="Haru", outfit="하루", seat=None):
    ch, tl = cast.make(name, outfit, loc, R_(yaw_deg), emo=emo)
    GW.dress(ch, outfit)
    fc, b = tl.eval(0.6)
    ch.pose(b, 0.6)
    ch.set_face(fc, 0.6)
    if seat is not None:
        ch.root.location.z = seat - 2 * GW.S
        for s in (-1, 1):
            ch.legs[s].rotation_euler = (R_(-88), 0, 0)
    return ch


def cam(loc, tgt, lens, fstop=4.0):
    c = look.camera(Vector(loc), Vector(tgt), lens=lens, dof=(Vector(tgt) - Vector(loc)).length, fstop=fstop)
    sc.camera = c
    return c


EXPO = 0.0
if where == "hall_night":
    R = GW.hallway("night")
    look.world("moonless_golf", strength=0.12)
    # 창밖 달빛: 창마다 바깥에서 비스듬히 들어오는 면광 + 옅은 안개로 빛줄기
    for k in range(-5, 7):
        look.area(f"Moon{k}", (k * 2.0 + 1.0, -5.2, 4.4), (k * 2.0 + 2.0, 1.8, 0.0), 900, 0.8, (0.55, 0.7, 1.0))
    look.fog((-14, -2.4, 0), (14, 2.4, 3.4), density=0.006, color=(0.7, 0.8, 1.0), anisotropy=0.6, name="HallFog")
    look.point("ExitGlow", (GW.HALL["x1"] - 0.3, 0, 2.8), 30, (0.3, 1.0, 0.5), 0.2)
    b = R["box"]["top"]
    g, lm = GW.ai_glasses("FoundGlasses", lens=GW.lens_mat("LensGlow", (70, 170, 255), 30.0))
    g.location = b + Vector((0.05, -0.12, -0.03))
    g.rotation_euler = (R_(-65), 0, R_(15))
    look.point("GlassGlow", b + Vector((0.05, -0.25, 0.12)), 12, (0.3, 0.65, 1.0), 0.05)
    h = person((1.0, 1.45, 0), 100, emo=(("의심", 0.7),))
    look.point("Phone", (1.25, 1.3, 1.1), 10, (0.9, 0.95, 1.0), 0.05)
    look.area("FaceBlue", (1.9, 1.0, 0.9), (1.0, 1.45, 1.4), 25, 0.3, (0.3, 0.6, 1.0))
    cam((4.3, -0.9, 1.2), (1.75, 1.6, 1.2), 26, 3.2)
    EXPO = 0.4
elif where == "classroom":
    R = GW.classroom()
    look.world("qwantani_mid_morning_puresky", strength=1.0, rot_deg=90)
    look.area("SunWin", (14.0, 1.0, 7.0), (0.0, 1.5, 0.0), 9000, 8.0, (1.0, 0.92, 0.8))
    hx, hy = GW.HARU_DESK
    h = person((hx, hy + 0.62, 0), 0, emo=(("기쁨", 0.6),), seat=GW.SEAT_Z)
    GW.wear_glasses(h, lens=GW.lens_mat("LensGold", (255, 196, 60), 4.0))
    GW.exam_paper("Exam", (hx, hy, GW.DESK_Z + 0.012), 0.0)
    GW.answer_text("x = 7", (hx, hy - 0.1, GW.DESK_Z + 0.35), 0.11)
    for i, (xx, yy) in enumerate([(x, y) for y in GW.ROWS_Y for x in GW.COLS_X]):
        if (xx, yy) in (GW.HARU_DESK, GW.JUN_DESK) or i % 3 == 2:
            continue
        o = ["학생A", "학생B", "학생C", "학생D"][i % 4]
        person((xx, yy + 0.62, 0), 0, emo=(("의심", 0.5),), name=f"St{i}", outfit=o, seat=GW.SEAT_Z)
        GW.exam_paper(f"Ex{i}", (xx, yy, GW.DESK_Z + 0.012), 0.0)
    person((GW.JUN_DESK[0], GW.JUN_DESK[1] + 0.62, 0), 0, emo=(("평온", 0.6),), name="Jun", outfit="준", seat=GW.SEAT_Z)
    person((-2.6, -4.2, 0), 10, emo=(("의심", 0.6),), name="Teacher", outfit="선생님")
    cam((4.4, -0.6, 1.35), (1.3, 3.4, 1.05), 26, 4.0)
elif where == "kitchen":
    R = GW.kitchen()
    look.world("moonless_golf", strength=0.05)
    look.point("Pendant", (0, 0.6, 1.75), 160, (1.0, 0.78, 0.5), 0.15)
    look.area("Fill", (3.0, -3.0, 2.6), (0, 0.6, 0.8), 60, 2.0, (1.0, 0.85, 0.7))
    s = R["haru_seat"]
    h = person((s.x, s.y, 0), 180, emo=(("당황", 0.8),), seat=s.z)
    GW.wear_glasses(h, lens=GW.lens_mat("LensDim", (90, 190, 255), 1.5))
    person((2.6, -1.0, 0), 140, emo=(("기쁨", 0.6),), name="Mom", outfit="엄마하루")
    cam((1.9, 3.7, 1.75), (-0.3, -0.1, 0.95), 24, 4.0)
elif where == "bedroom":
    R = GW.bedroom()
    look.world("qwantani_sunrise_puresky", strength=1.0, rot_deg=0)
    look.area("SunWin", (9.0, 0.2, 4.0), (0.0, 2.0, 0.5), 5000, 3.0, (1.0, 0.82, 0.62))
    look.area("Fill", (0.0, -2.0, 2.9), (1.0, 2.0, 0.5), 120, 3.0, (0.85, 0.9, 1.0))
    h = person((-2.8, 1.8, 0), 90, emo=(("공포", 0.7),), seat=0.58)
    GW.wear_glasses(h)
    alb = GW.photo_album()
    alb.location = Vector((-2.35, 1.8, 0.72))
    alb.rotation_euler = (R_(-25), 0, R_(90))
    alb.location = Vector((-2.3, 1.8, 0.75))
    for k, (px, py) in enumerate(((-0.2, 0.08), (-0.1, -0.08), (0.1, 0.08), (0.2, -0.08))):
        ph, faces = GW.photo(f"Photo{k}", blank_jun=True)
        ph.parent = alb
        ph.location = Vector((px * 1.3, py * 1.6, 0.015))
    cam((0.4, 0.4, 1.35), (-2.6, 1.85, 0.95), 26, 3.2)
elif where == "hall_day":
    R = GW.hallway("day")
    look.world("qwantani_mid_morning_puresky", strength=1.2, rot_deg=0)
    look.sun(elev_deg=35, azim_deg=180, energy=3.5, color=(1.0, 0.95, 0.88))
    person((-1.0, -0.4, 0), 70, emo=(("당황", 0.8),))
    person((1.2, 0.5, 0), -100, emo=(("평온", 0.6),), name="Jun", outfit="준")
    for k, (x, y, yw) in enumerate(((-6, 1.2, 90), (-7.5, -0.8, -80), (5, -1.2, 100), (8, 1.0, -90))):
        person((x, y, 0), yw, name=f"Bg{k}", outfit=["학생A", "학생B", "학생C", "학생D"][k])
    cam((-6.5, -1.8, 1.5), (0.5, 0.4, 1.0), 26, 4.0)
elif where == "garden":
    R = GW.garden()
    look.world("qwantani_sunrise_puresky", strength=1.0, rot_deg=40)
    look.sun(elev_deg=14, azim_deg=120, energy=4.0, color=(1.0, 0.84, 0.66))
    h = person((0.0, 2.6, 0), 0, emo=(("결심", 0.7),))
    GW.dirt_mound("Mound", (0.0, 1.0, 0.0))
    sh = GW.shovel()
    sh.location = (0.45, 2.2, 0.0)
    sh.rotation_euler = (R_(15), 0, 0)
    cam((1.6, -2.6, 1.3), (0.0, 1.8, 0.8), 26, 4.0)
else:
    raise SystemExit("unknown " + where)

look.preset("CYCLES", "final", samples=smp, pct=pct)
sc.view_settings.exposure = EXPO
sc.render.filepath = os.path.join(OUT, f"{where}.png")
bpy.ops.render.render(write_still=True)
print("SAVED", sc.render.filepath)
