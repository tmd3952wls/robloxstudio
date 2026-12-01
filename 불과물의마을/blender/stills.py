"""컷마다 확인용 정지 화면 (수명을 파는 시장 stills_hq.py 를 고쳐 씀).
사용: blender -b town.blend --python stills.py -- <out_dir> <pct> <samples> [u=0.5] [컷번호 ...]
  u=0.5  : 컷의 어느 지점을 찍을지 (0=시작, 0.5=가운데, 1=끝). 여러 개면 u=0.05,0.5,0.95 -> 파일 이름에 _a/_b/_c
  컷번호 : shots.py 의 n (생략하면 전체)
"""
import os
import sys
import time

import bpy

D = os.path.dirname(bpy.data.filepath)
sys.path.insert(0, D)
import runtime as RT  # noqa: E402
import hq as HQ  # noqa: E402

args = sys.argv[sys.argv.index("--") + 1:]
out, pct, smp = os.path.join(D, args[0]), int(args[1]), int(args[2])
us = [0.5]
sel = []
for a in args[3:]:
    if a.startswith("u="):
        us = [float(v) for v in a[2:].split(",")]
    else:
        sel.append(int(a))
sc = bpy.context.scene
HQ.apply()
HQ.eevee_hq(smp)
sc.render.resolution_percentage = pct
sc.render.use_overwrite = True
sc.render.use_placeholder = False
os.makedirs(out, exist_ok=True)
for s in RT._S["shots"]:
    if sel and s["n"] not in sel:
        continue
    for j, u in enumerate(us):
        tt = min(max(s["dur"] * u, 0.0), s["dur"] - 1 / 30)
        f = int(round((s["start"] + tt) * 30)) + 1
        sc.frame_set(f)
        suf = "" if len(us) == 1 else "_" + "abcdefg"[j]
        sc.render.filepath = os.path.join(out, f"s{s['n']:02d}_L{s['lines'][0]:02d}{suf}.png")
        t0 = time.time()
        bpy.ops.render.render(write_still=True)
        print("STILL", s["n"], f, round(time.time() - t0, 1), flush=True)
