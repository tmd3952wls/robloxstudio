"""학교 장면 확인용 스틸: blender -b --factory-startup --python test_stills.py -- [weather] [pct] [samples]"""
import os
import sys
import time

D = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, D)
import bpy  # noqa: E402
from mathutils import Vector  # noqa: E402
import school as S  # noqa: E402
import look  # noqa: E402

a = sys.argv[sys.argv.index("--") + 1:] if "--" in sys.argv else []
weather = a[0] if a else "sunny"
pct = int(a[1]) if len(a) > 1 else 50
spp = int(a[2]) if len(a) > 2 else 32
OUT = os.path.join(D, "..", "out", "stills")
os.makedirs(OUT, exist_ok=True)
t0 = time.time()
look.clear_scene()
S.build(weather, petal_centers=[(0, -40, 6)])
print("BUILD", round(time.time() - t0, 1), "s", len(bpy.data.objects), "objects")
look.preset("CYCLES", "final", samples=spp, pct=pct)
zf = S.FH
hz = lambda x, y: float(S.H(x, y))
shots = {
    "aerial": ((70, -120, 42), (0, -25, 4), 24),
    "front": ((0, -60, 3.0), (0, 0, 7), 24),
    "classroom": ((-5.6, 7.6, zf + 1.45), (-13.4, 3.6, zf + 1.3), 18),
    "corridor": ((-27, 10.35, zf + 1.5), (10, 10.35, zf + 1.35), 20),
    "road": ((0, -125, hz(0, -125) + 1.7), (0, -72, 3.0), 28),
    "gate": ((0, -84, 1.7), (0, -72, 3.2), 30),
    "street": ((2, -141, hz(2, -141) + 1.8), (0, -162, hz(0, -162) + 2.6), 22),
    "cafeteria": ((5.5, 1.0, 1.5), (25, 6, 1.0), 20),
    "music": ((-23.5, 1.2, 2 * zf + 1.5), (-29.5, 6.5, 2 * zf + 0.9), 20),
}
cam = look.camera((0, 0, 10), (0, 1, 10), lens=24)
bpy.context.scene.camera = cam
shots["chars"] = ((-2.1, -15.0, 1.45), (-2.1, -12, 1.35), 30)
shots["chars2"] = ((2.1, -15.0, 1.45), (2.1, -12, 1.35), 30)
only = a[3].split(",") if len(a) > 3 else list(shots)
if "chars" in only or "chars2" in only:
    import people as PP
    import heart as HT
    import roblox_char as RC
    import anim as AN
    acts = []
    for i, (nm, of) in enumerate((("Yuna", "유나"), ("Minji", "민지"), ("HA", "여주A"), ("Sea", "세아"), ("Haru", "하루"), ("HB", "여주B"), ("HC", "여주C"), ("HD", "여주D"))):
        x = (i - 3.5) * 1.05
        ch = PP.make(nm, of, (x, -12, 0.04), 0.0)
        tl = AN.Timeline(RC.OUTFITS[of]["style"], seed=i)
        tl.key(0.0, "기쁨" if nm != "Sea" else "평온", 0.8)
        f, b = tl.eval(1.0)
        ch.pose(b, 1.0)
        ch.set_face(f, 1.0)
        if nm not in ("Sea", "Haru"):
            hh = HT.Heart(nm + "_heart", ch.head, (0, 0, 0.75), 0.3, born=0.0)
            acts.append(hh)
for k in only:
    p, tg, ln = shots[k]
    cam.location = p
    look.aim(cam, Vector(tg))
    cam.data.lens = ln
    if k in ("chars", "chars2"):
        bpy.context.view_layer.update()
        for hh in acts:
            hh.update(1.0, cam)
    bpy.context.scene.render.filepath = os.path.join(OUT, f"{weather}_{k}.png")
    t = time.time()
    bpy.ops.render.render(write_still=True)
    print("SHOT", k, round(time.time() - t, 1), "s")
print("ALL", round(time.time() - t0, 1))

