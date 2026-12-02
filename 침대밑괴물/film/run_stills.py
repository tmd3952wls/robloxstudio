"""컷별 스틸 전부 (python run_stills.py [pct] [samples] [컷...]) -> out/stills/<컷>.png, 로그 out/stills.log"""
import os, subprocess, sys, time
D = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, D)
import shots as SH
BL = r"C:\Program Files\Blender Foundation\Blender 5.3\blender.exe"
pct = sys.argv[1] if len(sys.argv) > 1 else "50"
smp = sys.argv[2] if len(sys.argv) > 2 else "24"
sel = sys.argv[3:]
LOG = os.path.join(D, "..", "out", "stills.log")
os.makedirs(os.path.dirname(LOG), exist_ok=True)
for s in SH.all_shots():
    if sel and s["name"] not in sel:
        continue
    t = time.time()
    r = subprocess.run([BL, "-b", "--factory-startup", "--python", os.path.join(D, "bed_scene.py"), "--", s["name"], "still", pct, smp],
                       capture_output=True, text=True, encoding="utf-8", errors="replace")
    tail = [l for l in (r.stdout + r.stderr).splitlines() if "Error" in l or "Traceback" in l or l.startswith(("PROBE", "DONE", "COVER")) or "line " in l]
    with open(LOG, "a", encoding="utf-8") as fh:
        fh.write(f"== {s['name']} exit {r.returncode} {time.time() - t:.0f}s\n" + "\n".join(tail[-8:]) + "\n")
    print(s["name"], r.returncode, flush=True)

