"""10초 미리보기 프레임 (반 해상도): python prev_render.py <pct> <samples> 컷... -> out/prev_frames"""
import os, subprocess, sys, time
D = os.path.dirname(os.path.abspath(__file__))
BL = r"C:\Program Files\Blender Foundation\Blender 5.3\blender.exe"
pct, smp = sys.argv[1], sys.argv[2]
OUT = os.path.join(D, "..", "out")
env = dict(os.environ, FRAMES_DIR=os.path.join(OUT, "prev_frames"))
for c in sys.argv[3:]:
    with open(os.path.join(OUT, f"prev_{c}.log"), "w", encoding="utf-8", errors="replace") as lf:
        subprocess.run([BL, "-b", "--factory-startup", "--python", os.path.join(D, "glasses_scene.py"), "--", c, "frames", pct, smp], stdout=lf, stderr=subprocess.STDOUT, env=env)
    print(time.strftime("%H:%M:%S"), c, "done", flush=True)
print("all done", flush=True)
