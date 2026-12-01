"""구간 미리보기 (수명을 파는 시장 anim_hq.py 를 고쳐 씀). 이번 단계에서는 쓰지 않음.
사용: blender -b town.blend --python anim.py -- <out_dir> <pct> <samples> <f0> <f1>
"""
import os
import sys

import bpy

D = os.path.dirname(bpy.data.filepath)
sys.path.insert(0, D)
import runtime as RT  # noqa: E402,F401
import hq as HQ  # noqa: E402

a = sys.argv[sys.argv.index("--") + 1:]
out, pct, smp, f0, f1 = os.path.join(D, a[0]), int(a[1]), int(a[2]), int(a[3]), int(a[4])
sc = bpy.context.scene
HQ.apply()
HQ.eevee_hq(smp)
sc.render.resolution_percentage = pct
sc.render.use_overwrite = True
sc.render.use_placeholder = False
os.makedirs(out, exist_ok=True)
skip = os.environ.get("HQ_SKIP_EXISTING") == "1"
for f in range(f0, f1 + 1):
    fp = os.path.join(out, f"f{f:04d}.png")
    if skip and os.path.exists(fp) and os.path.getsize(fp) > 100000:
        continue
    sc.frame_set(f)
    sc.render.filepath = fp
    bpy.ops.render.render(write_still=True)
    print("F", f, flush=True)
