"""Bumble 확인용 스틸: blender -b --factory-startup --python test_bumble.py -- <view> [pct] [samples]
view: front(하루와 나란히 전신) | face(얼굴 가까이) | scared(겁먹은 표정)"""
import os, sys, math
D = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, D)
sys.path.insert(0, os.path.join(D, "..", "..", "거울속의메리", "film"))
import mary_world as W  # noqa: E402 (lib 경로)
import bpy
from mathutils import Vector
import look
import bumble as BU
from mary_world import RC

a = sys.argv[sys.argv.index("--") + 1:] if "--" in sys.argv else ["front"]
view = a[0]; pct = int(a[1]) if len(a) > 1 else 50; smp = int(a[2]) if len(a) > 2 else 64
look.clear_scene()
# 바닥·뒷벽 (어두운 침실 느낌)
fl = W.M("TFloor", (120, 86, 60), 0.6)
wa = W.M("TWall", (70, 80, 110), 0.8)
bpy.ops.mesh.primitive_plane_add(size=20, location=(0, 0, 0)); bpy.context.active_object.data.materials.append(fl)
bpy.ops.mesh.primitive_plane_add(size=20, location=(0, 3, 0), rotation=(math.radians(90), 0, 0)); bpy.context.active_object.data.materials.append(wa)
look.world("kloofendal_48d_partly_cloudy_puresky", strength=0.05)
look.area("Key", (-2.5, -3.5, 3.0), (0, 0, 0.9), 420, 2.5, (1.0, 0.9, 0.78))
look.area("Rim", (2.5, 2.0, 2.5), (0, 0, 1.0), 260, 2.0, (0.5, 0.65, 1.0))
look.point("Fill", (0, -3, 1.2), 60, (1.0, 0.95, 0.9), 0.5)
b = BU.make_bumble("Bumble", (0.75, 0, 0), 0.0, 1.25, gray=0.0)
if view == "front":
    import cast
    h, tl = cast.make("Haru", "하루", (-0.75, 0, 0), 0.0)
    fc, bb = tl.eval(0.0); h.pose(bb, 0.0); h.set_face(fc, 0.0)
    cam = look.camera((0.0, -6.6, 1.3), (0.0, 0, 1.0), lens=35)
elif view == "face":
    cam = look.camera((0.95, -2.9, 1.55), (0.75, 0, 1.35), lens=50)
elif view == "scared":
    b.mouth_open(0.8); b.pupils_size(2.0)
    for s in (-1, 1):
        b.arms[s].rotation_euler = (math.radians(-150), s * math.radians(20), 0)
    b.body.rotation_euler.x = math.radians(-8)
    cam = look.camera((1.9, -4.2, 1.4), (0.75, 0, 1.1), lens=40)
elif view == "tired":
    pass
look.preset("CYCLES", "final", samples=smp, pct=pct)
sc = bpy.context.scene
sc.render.filepath = os.path.join(D, "..", "out", "stills", f"bumble_{view}.png")
bpy.ops.render.render(write_still=True)
print("DONE", view)
