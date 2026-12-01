"""세트·배우 확인용 스틸 (blender -b --factory-startup --python test_set.py -- <view> <engine> <samples> <pct>)"""
import math, os, sys, time
D = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, D)
import mary_world as W  # noqa (경로 설정)
import bpy
from mathutils import Vector
import look
import mary_sets as SET
import cast

a = sys.argv[sys.argv.index("--") + 1:]
view, eng, smp, pct = a[0], a[1], int(a[2]), int(a[3])
look.clear_scene()
SET.house(); SET.living_room(); bath = SET.bathroom(); SET.mirror_world(); SET.hallway_props()
letters = SET.help_letters()
look.world("kloofendal_48d_partly_cloudy_puresky", strength=0.02)
look.area("Moon", (5.7, 0.0, 2.0), (6.2, 1.8, 0.8), 25, 0.8, (0.55, 0.68, 1.0))
look.area("Fill", (5.0, 1.5, 2.6), (6.5, 1.5, 1.2), 6, 1.5, (0.6, 0.7, 1.0))
haru, th = cast.make("Haru", "하루", (5.7, 1.5, 0), math.atan2(1, 0) * 0 + math.radians(90), emo=(("공포", 0.7),))
mary, tm = cast.make("Mary", "메리유령", (6.35, 1.5, 0), math.radians(-90), scale=0.9, emo=(("슬픔", 1.0),))
for ch, tl in ((haru, th), (mary, tm)):
    f, b = tl.eval(2.0)
    ch.pose(b, 2.0)
    ch.set_face(f, 2.0)
SET.candle_state(bath["candle"], 1.0, 1.0, energy=25.0)
SET.glass_set(bath["glass_m"], fog=0.6, open_=0.0)
for o in letters:
    o.hide_render = False
W.set_ghost(W.ghost_mats(), 1.0, 0.3)
if view == "bath":
    cam = look.camera((4.65, 0.45, 1.75), (6.5, 1.75, 1.35), lens=18)
elif view == "mirror":
    cam = look.camera((4.9, 2.4, 1.7), (6.9, 1.4, 1.7), lens=24)
elif view == "living":
    look.point("LivingLight", (-3.5, 0, 2.5), 400, (1.0, 0.85, 0.65), 0.4)
    cam = look.camera((-0.6, -2.6, 2.4), (-4.5, 1.0, 1.0), lens=16)
look.preset(eng, "final", samples=smp, pct=pct)
sc = bpy.context.scene
sc.render.filepath = os.path.join(D, "..", "out", "test", f"{view}_{eng}.png")
t = time.time()
bpy.ops.render.render(write_still=True)
print("RENDER_SEC", round(time.time() - t, 1))




