"""화려한 배경 시안 v2 (장소마다 1장): blender -b --factory-startup --python concept2.py -- <장소> [pct] [samples]
장소: hall_night, stair, desk_night, classroom, notice, kitchen, bath, bedroom, hall_day, theo_desk, lens_blue, memory, lens_gold, bright, garden, hall_morning"""
import math
import os
import sys

D = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, D)
import glasses_world as GW  # noqa: E402
import glasses_fx as FX  # noqa: E402
import bpy  # noqa: E402
from mathutils import Vector  # noqa: E402
import look  # noqa: E402
import cast  # noqa: E402

a = sys.argv[sys.argv.index("--") + 1:]
where = a[0]
pct = int(a[1]) if len(a) > 1 else 40
smp = int(a[2]) if len(a) > 2 else 32
R_ = math.radians
OUT = os.path.join(D, "..", "out", "concept2")
os.makedirs(OUT, exist_ok=True)
look.clear_scene()
sc = bpy.context.scene
BLUE, GOLD, RED = (70, 170, 255), (255, 190, 60), (255, 60, 60)


def person(loc, yaw_deg, emo=(("평온", 0.8),), name="Haru", outfit="하루", seat=None, glasses=None):
    ch, tl = cast.make(name, outfit, loc, R_(yaw_deg), emo=emo)
    GW.dress(ch, outfit)
    fc, b = tl.eval(0.6)
    ch.pose(b, 0.6)
    ch.set_face(fc, 0.6)
    if seat is not None:
        ch.root.location.z = seat - 2 * GW.S
        for s in (-1, 1):
            ch.legs[s].rotation_euler = (R_(-88), 0, 0)
    if glasses:
        GW.wear_glasses(ch, lens=GW.lens_mat(f"Lens_{name}", glasses[0], glasses[1]))
    return ch


def cam(loc, tgt, lens, fstop=4.0):
    c = look.camera(Vector(loc), Vector(tgt), lens=lens, dof=(Vector(tgt) - Vector(loc)).length, fstop=fstop)
    sc.camera = c
    return c


def students(skip=()):
    for i, (xx, yy) in enumerate([(x, y) for y in GW.ROWS_Y for x in GW.COLS_X]):
        if (xx, yy) == GW.HARU_DESK or i in (2, 9, 13) or (xx, yy) in skip:
            continue
        o = "준" if (xx, yy) == GW.JUN_DESK else ["학생A", "학생B", "학생C", "학생D"][i % 4]
        person((xx, yy + 0.62, 0), 0, emo=(("의심", 0.4),), name=f"St{i}", outfit=o, seat=GW.SEAT_Z)
        GW.exam_paper(f"Ex{i}", (xx, yy, GW.DESK_Z + 0.012), 0.0)


EXPO = 0.0
HD = GW.HARU_DESK
if where == "hall_night":
    R = GW.hallway("night")
    FX.dress_hall("night")
    FX.dress_hall2("night")
    look.world("moonless_golf", strength=0.1)
    look.point("ExitGlow", (GW.HALL["x1"] - 0.3, 0, 2.8), 30, (0.3, 1.0, 0.5), 0.2)
    b = R["box"]["top"]
    g, lm = GW.ai_glasses("Found", lens=GW.lens_mat("LensF", BLUE, 30.0))
    g.location, g.rotation_euler = b + Vector((0.05, -0.12, -0.03)), (R_(-65), 0, R_(15))
    look.point("GlassGlow", b + Vector((0.05, -0.25, 0.12)), 14, (0.3, 0.65, 1.0), 0.05)
    person((-1.5, 0.3, 0), 90, emo=(("의심", 0.7),))
    look.point("Phone", (-1.1, 0.15, 1.1), 10, (0.9, 0.95, 1.0), 0.04)
    cam((-6.5, -1.3, 0.35), (1.6, 1.4, 0.9), 16, 5.6)
elif where == "stair":
    R = FX.stairwell()
    look.world("moonless_golf", strength=0.08)
    FX.haze((-4.5, -3.0, -1.2), (4.5, 3.0, 6.5), density=0.008, color=(0.75, 0.85, 1.0), name="StairHaze")
    FX.spot("MoonBeam", (2.0, 30.0, 12.0), (-0.5, 0.0, 0.0), 6.0e4, 7, 0.25, (0.55, 0.68, 1.0), 0.5)
    look.area("StairFill", (0.0, -2.0, 4.0), (0.0, 1.0, 0.5), 120, 4.0, (0.5, 0.6, 0.9))
    FX.dust((0, 1.0, 2.0), (8, 5, 4), n=1500, name="StairDust", rgb=(170, 200, 255), strength=3.0)
    person((0.4, 1.4, 0), 0, emo=(("기쁨", 0.6),), glasses=(BLUE, 12.0))
    look.point("FaceBlue", (0.4, 0.8, 1.55), 10, (0.3, 0.6, 1.0), 0.05)
    cam((1.4, -2.7, 0.7), (0.3, 3.0, 2.6), 16, 5.6)
    EXPO = 0.0
elif where == "desk_night":
    R = GW.bedroom()
    FX.dress_bedroom("night")
    look.world("moonless_golf", strength=0.05)
    FX.desk_lamp(R["desk_top"] + Vector((-0.5, 0.15, 0)), energy=80)
    bk = None
    c = R["chair"]
    person((c.x, c.y, 0), 180, emo=(("기쁨", 0.8),), seat=c.z, glasses=(GOLD, 6.0))
    for i, txt in enumerate(["x = 7", "y = 12", "√81 = 9", "3/4", "a² + b²", "48"]):
        o = GW.answer_text(txt, R["desk_top"] + Vector((-0.4 + (i % 3) * 0.4, 0.0, 0.35 + 0.2 * (i // 3))), 0.08, f"Ans{i}")
    look.point("Gold", R["desk_top"] + Vector((0, -0.2, 0.4)), 15, (1.0, 0.75, 0.3), 0.1)
    FX.dust(R["desk_top"] + Vector((0, -0.3, 0.6)), (1.6, 1.0, 1.0), n=300, name="GoldDust", rgb=(255, 200, 80), strength=8.0)
    cam((3.4, 1.0, 1.7), (1.3, 3.4, 1.0), 20, 4.0)
elif where in ("classroom", "theo_desk", "memory", "bright"):
    R = GW.classroom()
    mode = {"classroom": "day", "theo_desk": "day", "memory": "memory", "bright": "bright"}[where]
    FX.dress_classroom(mode)
    FX.dress_classroom2(mode)
    if mode == "memory":
        look.world("moonless_golf", strength=0.15)
        for o in bpy.data.objects:
            pass
        bpy.data.materials["Cls_lamp"].node_tree.nodes["Principled BSDF"].inputs["Emission Strength"].default_value = 0.0
        tx, ty = GW.THEO_DESK
        person((tx, ty + 0.62, 0), 0, emo=(("슬픔", 0.7),), name="Theo", outfit="테오", seat=GW.SEAT_Z, glasses=(GOLD, 8.0))
        look.area("Rim", (tx + 1.5, ty + 2.0, 2.0), (tx, ty, 1.0), 60, 1.0, (0.6, 0.7, 1.0))
        cam((tx - 2.6, ty - 2.6, 1.3), (tx, ty + 0.4, 1.1), 28, 2.8)
        EXPO = 0.6
    else:
        look.world("qwantani_mid_morning_puresky" if mode == "day" else "qwantani_sunrise_puresky", strength=1.0, rot_deg=90)
        students()
        person((HD[0], HD[1] + 0.62, 0), 0, emo=(("기쁨", 0.6),), seat=GW.SEAT_Z, glasses=(GOLD, 4.0))
        if where == "classroom":
            person((2.6, -4.3, 0), 180, emo=(("평온", 0.6),), name="Teacher", outfit="선생님")
            cam((-5.2, 7.0, 3.1), (1.0, -1.0, 1.0), 16, 6.3)
        elif where == "theo_desk":
            tx, ty = GW.THEO_DESK
            FX.spot("TheoBeam", (tx + 0.5, ty - 0.5, 3.5), (tx, ty, 0.8), 1500, 22, 0.3, (1.0, 0.92, 0.8))
            cam((tx - 2.3, ty - 0.6, 0.95), (tx, ty + 0.1, 0.85), 24, 4.0)
        else:
            cam((-4.8, -4.6, 1.6), (1.0, 3.0, 1.0), 18, 5.6)
elif where == "notice":
    R = GW.hallway("day")
    FX.dress_hall("day")
    FX.dress_hall2("day")
    N = FX.notice_hall()
    look.world("qwantani_mid_morning_puresky", strength=1.2)
    person((-3.6, 0.9, 0), 180, emo=(("기쁨", 0.9),), glasses=(GOLD, 2.0))
    for k, (x, y, yw) in enumerate(((-5.6, 1.0, 160), (-2.2, 1.4, 210), (-6.3, 0.3, 170))):
        person((x, y, 0), yw, name=f"Bg{k}", outfit=["학생A", "학생B", "학생C"][k])
    person((1.0, -0.6, 0), -100, emo=(("의심", 0.8),), name="Teacher", outfit="선생님")
    cam((0.4, -2.0, 1.45), (-4.0, 2.35, 1.6), 22, 4.0)
elif where == "kitchen":
    R = GW.kitchen()
    FX.dress_kitchen()
    look.world("moonless_golf", strength=0.05)
    look.point("Pendant", (0, 0.6, 1.75), 160, (1.0, 0.78, 0.5), 0.15)
    look.area("KFill", (3.0, -3.0, 2.6), (0, 0.6, 0.8), 60, 2.0, (1.0, 0.85, 0.7))
    s = R["haru_seat"]
    person((s.x, s.y, 0), 180, emo=(("당황", 0.8),), seat=s.z, glasses=(BLUE, 1.0))
    person((-3.45, 0.2, 0), -60, emo=(("기쁨", 0.6),), name="Mom", outfit="엄마하루")
    cam((1.7, -1.9, 1.35), (-0.4, 3.0, 1.5), 18, 4.0)
elif where == "bath":
    R = FX.bathroom()
    look.world("moonless_golf", strength=0.05)
    look.area("BathTop", (0, 0.5, 2.9), (0, 1.0, 0), 120, 2.0, (1.0, 0.95, 0.9))
    FX.haze((-3, -3, 0), (3, 2.6, 3), density=0.012, color=(1.0, 1.0, 1.0), name="Steam")
    st = R["stand"]
    person((st.x, st.y, 0), 180, emo=(("공포", 0.9),), glasses=(RED, 6.0))
    GW.hud_text("ONE ANSWER.", (st.x, st.y + 0.5, 1.95), 0.07, "H1", rot=(R_(90), 0, R_(180)), rgb=(255, 90, 90))
    GW.hud_text("ONE MEMORY.", (st.x, st.y + 0.5, 1.85), 0.07, "H2", rot=(R_(90), 0, R_(180)), rgb=(255, 90, 90))
    look.point("Red", (st.x, st.y + 0.45, 1.6), 8, (1.0, 0.3, 0.3), 0.05)
    cam((1.3, -1.0, 1.7), (0.0, 2.6, 1.7), 24, 3.2)
elif where == "bedroom":
    R = GW.bedroom()
    FX.dress_bedroom("morning")
    look.world("qwantani_sunrise_puresky", strength=1.0)
    look.area("BFill", (0.0, -2.0, 2.9), (-2.0, 2.0, 0.5), 150, 3.0, (0.85, 0.9, 1.0))
    person((-2.8, 1.8, 0), 90, emo=(("공포", 0.7),), seat=0.58, glasses=(BLUE, 0.6))
    alb = GW.photo_album()
    alb.location, alb.rotation_euler = Vector((-2.3, 1.8, 0.75)), (0, R_(-25), R_(90))
    cam((1.2, -1.4, 1.5), (-2.6, 1.85, 1.0), 20, 4.0)
elif where == "hall_day":
    EXPO = -0.4
    R = GW.hallway("day")
    FX.dress_hall("day")
    FX.dress_hall2("day")
    look.world("qwantani_mid_morning_puresky", strength=1.2)
    person((-0.8, -0.35, 0), 90, emo=(("당황", 0.8),), glasses=(BLUE, 0.6))
    person((1.0, 0.55, 0), -90, emo=(("평온", 0.6),), name="Jun", outfit="준")
    for k, (x, y, yw) in enumerate(((-6, 1.4, 90), (5, -1.5, -90), (7.5, 1.2, -90))):
        person((x, y, 0), yw, name=f"Bg{k}", outfit=["학생A", "학생B", "학생D"][k])
    cam((-7.0, 0.0, 0.3), (0.0, 0.1, 1.3), 16, 5.6)
elif where in ("lens_blue", "lens_gold"):
    mode = "blue" if where == "lens_blue" else "gold"
    R = FX.lens_world("red" if mode == "blue" else "gold")
    col = R["col"]
    person((0.0, 0.62, 0), 0, emo=(("공포", 0.9),) if mode == "blue" else (("결심", 0.9),), seat=GW.SEAT_Z,
           glasses=((255, 70, 70), 10.0) if mode == "blue" else (GOLD, 14.0))
    big = "WHO ARE YOU?" if mode == "blue" else "THEO"
    GW.hud_text(big, (0, -3.0, 2.6), 0.9, "BigQ", rot=(R_(90), 0, R_(180)), rgb=col, strength=10.0)
    look.point("Key", (0.0, -1.0, 2.0), 60, tuple(c / 255 for c in col), 0.2)
    cam((2.4, 3.4, 1.0), (0.0, -1.5, 1.8), 16, 5.6)
    EXPO = 0.3
elif where == "garden":
    R = GW.garden()
    FX.dress_garden()
    look.world("qwantani_sunrise_puresky", strength=1.0, rot_deg=40)
    look.sun(elev_deg=14, azim_deg=120, energy=4.0, color=(1.0, 0.84, 0.66))
    person((0.0, 2.6, 0), 0, emo=(("결심", 0.7),))
    GW.dirt_mound("Mound", (0.0, 1.0, 0.0))
    cam((2.0, -3.2, 1.0), (0.0, 2.0, 1.4), 18, 5.6)
elif where == "hall_morning":
    R = GW.hallway("day")
    FX.dress_hall("morning")
    FX.dress_hall2("morning")
    look.world("qwantani_sunrise_puresky", strength=1.0)
    bpy.data.materials["Hall_lamp"].node_tree.nodes["Principled BSDF"].inputs["Emission Strength"].default_value = 3.0
    b = R["box"]["top"]
    g, lm = GW.ai_glasses("Found", lens=GW.lens_mat("LensF", BLUE, 20.0))
    g.location, g.rotation_euler = b + Vector((0.05, -0.12, -0.03)), (R_(-65), 0, R_(15))
    look.point("GlassGlow", b + Vector((0.05, -0.25, 0.12)), 12, (0.3, 0.65, 1.0), 0.05)
    cam((-2.6, -1.6, 0.35), (2.1, 1.9, 0.75), 18, 4.0)
else:
    raise SystemExit("unknown " + where)

FX.fix_glass()
FX.grade()
look.preset("CYCLES", "final", samples=smp, pct=pct)
sc.cycles.volume_bounces = 1
sc.cycles.volume_step_rate = 3.0
sc.view_settings.exposure = EXPO
sc.render.filepath = os.path.join(OUT, f"{where}.png")
bpy.ops.render.render(write_still=True)
print("SAVED", sc.render.filepath)
