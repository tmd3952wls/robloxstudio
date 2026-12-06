"""컷들을 프레임으로 렌더 (python render_shots.py <pct> <samples> 컷... | all). 이미 있는 프레임은 건너뜀. 로그 out/render.log
컷마다 블렌더를 새로 띄움 (메모리 누적 방지), 실패하면 2번까지 다시."""
import os, subprocess, sys, time
D = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, D)
import shots as SH
BL = r"C:\Program Files\Blender Foundation\Blender 5.3\blender.exe"
pct, smp = sys.argv[1], sys.argv[2]
sel = sys.argv[3:]
OUT = os.path.join(D, "..", "out")
LOG = os.path.join(OUT, "render.log")


def log(m):
    line = time.strftime("%H:%M:%S ") + m
    print(line, flush=True)
    with open(LOG, "a", encoding="utf-8") as fh:
        fh.write(line + "\n")


def done(f):
    p = os.path.join(OUT, "frames", f"f{f:04d}.png")
    return os.path.exists(p) and os.path.getsize(p) > 50000


t0 = time.time()
for s in SH.all_shots():
    if sel != ["all"] and s["name"] not in sel:
        continue
    for attempt in range(3):
        if all(done(f) for f in range(s["f0"], s["f1"] + 1)):
            break
        log(f"{s['name']} {s['f0']}-{s['f1']} start (try {attempt + 1})")
        with open(os.path.join(OUT, f"render_{s['name']}.log"), "w", encoding="utf-8", errors="replace") as lf:
            r = subprocess.run([BL, "-b", "--factory-startup", "--python", os.path.join(D, "glasses_scene.py"), "--", s["name"], "frames", pct, smp],
                               stdout=lf, stderr=subprocess.STDOUT)
        log(f"{s['name']} exit {r.returncode}; elapsed {(time.time() - t0) / 60:.1f} min")
log("all done")
