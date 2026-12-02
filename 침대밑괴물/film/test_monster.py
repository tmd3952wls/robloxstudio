"""괴물 v2 확인 스틸: blender -b --factory-startup --python test_monster.py -- <view> [pct] [samples]
view: stand(하루와 키 비교) | lurk(레퍼런스 자세) | face(얼굴)"""
import os, sys, math
D = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, D)
sys.path.insert(0, os.path.join(D, "..", "..", "거울속의메리", "film"))
import mary_world as W  # noqa
import bpy
import look, cast
import monster as MO

a = sys.argv[sys.argv.index("--") + 1:] if "--" in sys.argv else ["stand"]
view = a[0]; pct = int(a[1]) if len(a) > 1 else 50; smp = int(a[2]) if len(a) > 2 else 64
look.clear_scene()
fl = W.M("TFloor", (96, 70, 50), 0.6); wa = W.M("TWall", (40, 46, 60), 0.85)
bpy.ops.mesh.primitive_plane_add(size=30, location=(0, 0, 0)); bpy.context.active_object.data.materials.append(fl)
bpy.ops.mesh.primitive_plane_add(size=30, location=(0, 4, 0), rotation=(math.radians(90), 0, 0)); bpy.context.active_object.data.materials.append(wa)
look.world("kloofendal_48d_partly_cloudy_puresky", strength=0.03)
look.area("Key", (-3.0, -4.0, 4.5), (0, 0, 1.6), 520, 3.0, (0.7, 0.8, 1.0))       # 차가운 달빛
look.area("Rim", (3.0, 2.5, 4.0), (0, 0, 2.0), 600, 2.5, (0.6, 0.7, 1.0))
look.point("Under", (0.6, -1.5, 0.3), 60, (1.0, 0.85, 0.6), 0.3)                 # 아래 손전등 느낌
MSC = float(os.environ.get("MSC", "0.9"))
m = MO.make_monster("Monster", (0.9, 0.4, 0), math.radians(float(os.environ.get("MYAW", "0"))), MSC)
if view == "stand":
    m.pose(**MO.POSES["stand"]); m.ground()
    h, tl = cast.make("Haru", "하루", (-1.0, 0, 0), 0.0, emo=(("놀람", 0.9),))
    fc, bb = tl.eval(0.0); h.pose(bb, 0.0); h.set_face(fc, 0.0)
    cam = look.camera((0.0, -9.5, 1.5), (0.0, 0, 1.25), lens=35)
elif view == "lurk":
    m.pose(**MO.POSES["lurk"]); m.pupil(0.8); m.ground()
    h, tl = cast.make("Haru", "하루", (-0.6, -2.1, 0), math.radians(-160), emo=(("공포", 0.9),))
    fc, bb = tl.eval(0.0); h.pose(bb, 0.0); h.set_face(fc, 0.0)
    cam = look.camera((2.6, -8.6, 1.5), (0.2, -0.6, 1.6), lens=30)
elif view == "face":
    m.pose(**MO.POSES["lurk"]); m.pupil(0.8); m.ground()
    bpy.context.view_layer.update()
    hp = m.head.matrix_world.translation
    cam = look.camera((hp.x + 0.5, hp.y - 2.2, hp.z + 0.1), (hp.x, hp.y, hp.z + 0.12), lens=50)
look.preset("CYCLES", "final", samples=smp, pct=pct)
bpy.context.scene.render.filepath = os.path.join(D, "..", "out", "stills", f"monster_{view}.png")
bpy.ops.render.render(write_still=True)
print("DONE", view)
