"""구름 바다 360도 파노라마 (한 번만 렌더 -> 구름 컷 배경으로 재사용)
blender -b --factory-startup --python pano.py -- <sunset|night> <width> <samples>
출력: out/pano/clouds_<kind>.exr (equirect, 선형 HDR)"""
import math
import os
import sys

D = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, D)
import train_world as TW  # noqa: E402
import real_world as RW  # noqa: E402
import bpy  # noqa: E402
import look  # noqa: E402

a = sys.argv[sys.argv.index("--") + 1:]
kind = a[0]
W = int(a[1]) if len(a) > 1 else 8192
smp = int(a[2]) if len(a) > 2 else 32
OUT = os.path.join(D, "..", "out", "pano")
os.makedirs(OUT, exist_ok=True)
R_ = math.radians
look.clear_scene()
sc = bpy.context.scene

if kind == "sunset":
    RW.cumulus_field((0, 0), (1000, 1000), z=-16.0, n=800, r=(14, 34), clear_y=0.0)      # concept2 구름 장면과 같은 설정
    RW.hdri_world("kloppenheim_06_puresky", strength=1.0, rot_deg=0, sun_energy=5.0, sun_color=(1.0, 0.62, 0.36))
else:
    RW.cumulus_field((0, 0), (1000, 1000), z=-16.0, n=800, r=(14, 34), clear_y=0.0, mat=RW.cumulus_mat("NightCum", 5.0, (0.55, 0.62, 0.85)))
    RW.hdri_world("kloppenheim_02_puresky", strength=0.8, rot_deg=150, sun_energy=0, bg_strength=0.9)
    ld = bpy.data.lights.new("Moon", "SUN")
    ld.energy, ld.color, ld.angle = 0.6, (0.6, 0.7, 1.0), R_(0.5)
    mo = bpy.data.objects.new("Moon", ld)
    sc.collection.objects.link(mo)
    mo.rotation_euler = (R_(55), 0, R_(30))

cd = bpy.data.cameras.new("Pano")
cd.type = "PANO"
try:
    cd.panorama_type = "EQUIRECTANGULAR"
except Exception:
    cd.cycles.panorama_type = "EQUIRECTANGULAR"
cam = bpy.data.objects.new("Pano", cd)
sc.collection.objects.link(cam)
cam.location = (0, 0, 1.5)
cam.rotation_euler = (R_(90), 0, R_(-90))          # 파노라마 가운데가 +x
sc.camera = cam
look.preset("CYCLES", "final", samples=smp, res=(W, W // 2), pct=100)
sc.cycles.volume_bounces = 1
sc.cycles.volume_step_rate = 3.0
sc.cycles.volume_max_steps = 256
sc.render.image_settings.file_format = "OPEN_EXR"
sc.render.image_settings.color_depth = "16"
sc.render.filepath = os.path.join(OUT, f"clouds_{kind}.exr")
bpy.ops.render.render(write_still=True)
print("SAVED", sc.render.filepath)
