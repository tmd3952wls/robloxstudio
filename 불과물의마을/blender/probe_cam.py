"""자동 검사 (수명을 파는 시장 probe_cam.py 를 넓힘). 컷마다 여러 프레임을 돌려 보며:
  NEAR   카메라가 물체 속이거나 0.35 스터드 안 (사람 포함)
  FRONT  카메라 앞 1.2 스터드 안에 사람이 아닌 물체 (화면 가림)
  OVERLAP 두 배우 몸이 겹침 (수평 거리 < 1.55 x 크기)
  INWALL 배우 가슴이 건물·지형 속
  STATIC 카메라 움직임이 너무 작음 (정지 컷 금지)
  SIGNPART 간판 글씨가 일부만 보임: 글씨 위 21점 중 일부만 화면 안 + 안 가려짐 (화면 끝에 잘림 또는 사람·기둥·불꽃에 가림).
           전부 보이거나 전부 안 보여야 통과. 화면 높이 3% 미만(약 58px, 글자로 안 읽히는 점)의 먼 글씨는 제외
  MURALCUT/MURALHID 벽화를 읽는 컷(43~51): 43 은 벽화 전체가 화면 안, 43~51 은 화면 안 벽화 점이 가려지면 안 됨
  ZFIGHT build 때 자동으로 고친 같은 평면 겹침 수 (build_report.json)
사용: blender -b town.blend --python probe_cam.py -- [프레임 수=10] [컷번호 ...]
결과: probe_report.txt
"""
import json
import math
import os
import sys

import bpy
from bpy_extras.object_utils import world_to_camera_view
from mathutils import Vector

D = os.path.dirname(bpy.data.filepath)
sys.path.insert(0, D)
import runtime as RT  # noqa: E402
import hq as HQ  # noqa: E402

a = sys.argv[sys.argv.index("--") + 1:] if "--" in sys.argv else []
NF = int(a[0]) if a else 10
sel = [int(v) for v in a[1:]]
sc = bpy.context.scene
HQ.apply()
dg = bpy.context.evaluated_depsgraph_get()
SKIP_NEAR = ("FX_Fog", "FX_Steam", "FX_Rain", "FX_Embers", "FX_Splash", "FX_FlowO", "FX_FlowB")
PASS_OK = ("FX_GateFall",)         # 일부러 뚫고 지나가는 물 커튼
char_obs = set()
for info in RT._S["chars"].values():
    char_obs |= {p["ob"] for p in info["parts"]}
    for lst in info["pool"].values():
        char_obs |= set(lst)
    for k in ("flame", "drop", "lantern", "lcore"):
        if k in info:
            char_obs.add(info[k])
statics = []
for ob in sc.objects:
    if ob.type != "MESH" or ob.name in char_obs or ob.name.startswith(("FX_", "Cloud.", "Leaves.", "PROTO")) or ob.name in SKIP_NEAR:
        continue
    if ob.name in ("RiverWater", "LagoonWater", "MuralArt") or ob.name.startswith(("Waterfalls", "Ground.", "WaterBank", "Bridge.Deck")):
        continue
    bb = [ob.matrix_world @ Vector(c) for c in ob.bound_box]
    lo = Vector((min(v.x for v in bb), min(v.y for v in bb), min(v.z for v in bb)))
    hi = Vector((max(v.x for v in bb), max(v.y for v in bb), max(v.z for v in bb)))
    if (hi - lo).length > 200:
        continue
    statics.append((ob.name, lo, hi))

lines = []
bad = 0
MIN_H = float(os.environ.get("SIGN_MIN_H", "0.03"))   # 화면 높이의 3% (1920 기준 약 58px) 미만 글씨는 읽을 수 없는 점 -> 제외
TEXTS = [o for o in sc.objects if o.type == "FONT" and o.name.startswith("SignText")]
SIGN_PLATES = {o.name for o in sc.objects if o.name.startswith("Bridge.Sign")}
IGNORE_RAY = ("FX_Rain", "FX_Embers", "FX_Splash", "FX_Fog", "FX_Steam.", "PROTO")


def first_hit(p, q, skip):
    """p -> q 사이에 (숨긴 물체·비·안개 빼고) 먼저 맞는 물체 이름, 없으면 None."""
    d = q - p
    L = d.length
    dn = d / L
    o = p.copy()
    gone = 0.0
    for _ in range(16):
        hit, loc, _, _, hob, _ = sc.ray_cast(dg, o, dn, distance=max(L - gone - 0.12, 0.0))
        if not hit:
            return None
        if hob.hide_render or hob.name in skip or hob.name.startswith(IGNORE_RAY) or hob.name == "FX_Fog" or hob.name == "FX_Steam":
            step = (loc - o).length + 0.01
            gone += step
            o = o + dn * step
            continue
        return hob.name
    return None


def text_check(f, issues):
    """간판 글씨 앞면에 7x3 점: 화면 안이고 안 가려진 점 수가 0 < n < 전부 이면 '일부만 보임' (잘림/가림).
    글씨가 화면 높이의 1.5% 보다 작으면(읽을 수 없는 점 크기) 건너뜀."""
    cam = sc.camera
    p = cam.matrix_world.translation.copy()
    for t in TEXTS:
        if t.hide_render:
            continue
        ev = t.evaluated_get(dg)
        lo = Vector([min(c[i] for c in ev.bound_box) for i in range(3)])
        hi = Vector([max(c[i] for c in ev.bound_box) for i in range(3)])
        cs = [t.matrix_world @ Vector(c) for c in ev.bound_box]
        vv = [world_to_camera_view(sc, cam, c) for c in cs]
        if all(v.z <= 0 for v in vv):
            continue
        hpx = max(v.y for v in vv) - min(v.y for v in vv)
        if hpx < MIN_H and all(v.z > 0 for v in vv):
            continue
        tot, vis, why = 0, 0, ""
        for i in range(7):
            for j in range(3):
                c = t.matrix_world @ Vector((lo.x + (hi.x - lo.x) * (i + 0.5) / 7, lo.y + (hi.y - lo.y) * (j + 0.5) / 3, hi.z))
                v = world_to_camera_view(sc, cam, c)
                tot += 1
                if not (v.z > 0 and 0 <= v.x <= 1 and 0 <= v.y <= 1):
                    why = why or "frame edge"
                    continue
                h = first_hit(p, c, {t.name} | SIGN_PLATES)
                if h:
                    why = why or h
                    continue
                vis += 1
        if 0 < vis < tot:
            issues.append(f"SIGNPART f{f} {t.name} {vis}/{tot} h={hpx:.3f} ({why})")


def mural_check(s, f, issues):
    m = bpy.data.objects.get("MuralArt")
    ln = s["lines"][0]
    if not m or m.hide_render or not (43 <= ln <= 51):
        return
    cam = sc.camera
    p = cam.matrix_world.translation.copy()
    vs = [m.matrix_world @ v.co for v in m.data.vertices]
    if ln == 43:
        inn = [world_to_camera_view(sc, cam, c) for c in vs]
        if not all(v.z > 0 and 0 <= v.x <= 1 and 0 <= v.y <= 1 for v in inn):
            issues.append(f"MURALCUT f{f}")
    for i in range(7):
        for j in range(7):
            c = vs[0] + (vs[1] - vs[0]) * (i + 0.5) / 7 + (vs[3] - vs[0]) * (j + 0.5) / 7 + Vector((0.02, 0, 0))
            v = world_to_camera_view(sc, cam, c)
            if not (v.z > 0 and 0 <= v.x <= 1 and 0 <= v.y <= 1):
                continue
            h = first_hit(p, c, {"MuralArt", "Bridge.MuralSlab"})
            if h:
                issues.append(f"MURALHID f{f} by {h}")
                return


def nearest(p, R=1.0):
    best = (99.0, "")
    for ob in sc.objects:
        if ob.type != "MESH" or ob.hide_render or ob.name in SKIP_NEAR:
            continue
        mw = ob.matrix_world
        bb = [mw @ Vector(c) for c in ob.bound_box]
        lo = Vector((min(v.x for v in bb), min(v.y for v in bb), min(v.z for v in bb)))
        hi = Vector((max(v.x for v in bb), max(v.y for v in bb), max(v.z for v in bb)))
        if any(p[i] < lo[i] - R or p[i] > hi[i] + R for i in range(3)):
            continue
        inside = all(lo[i] <= p[i] <= hi[i] for i in range(3))
        try:
            ok, cp, n, _ = ob.evaluated_get(dg).closest_point_on_mesh(mw.inverted() @ p)
        except Exception:
            ok = False
        if ok:
            d = ((mw @ cp) - p).length
            if inside and ob.type == "MESH" and len(ob.data.polygons) <= 12 and ob.name not in char_obs:
                lp = mw.inverted() @ p          # 상자 속이면 거리 0
                if all(abs(lp[i]) <= 0.5 for i in range(3)):
                    d = 0.0
        else:
            d = 0.0 if inside else 99
        if d < best[0]:
            best = (d, ob.name)
    return best


for s in RT._S["shots"]:
    if sel and s["n"] not in sel:
        continue
    issues = []
    cams = []
    for k in range(NF):
        u = (k + 0.5) / NF
        f = int(round((s["start"] + s["dur"] * u) * 30)) + 1
        sc.frame_set(f)
        dg = bpy.context.evaluated_depsgraph_get()
        cam = sc.camera
        p = cam.matrix_world.translation.copy()
        R3 = cam.matrix_world.to_3x3()
        fwd = (R3 @ Vector((0, 0, -1))).normalized()
        cams.append((p, fwd))
        text_check(f, issues)
        mural_check(s, f, issues)
        d, nm = nearest(p)
        if d < 0.35 and not nm.startswith(PASS_OK):
            issues.append(f"NEAR f{f} {d:.2f} {nm}")
        for ox, oy in ((0, 0), (0.25, 0.4), (-0.25, 0.4), (0.25, -0.4), (-0.25, -0.4)):
            dv = (R3 @ Vector((ox * 0.5, oy * 0.5, -1))).normalized()
            hit, loc, _, _, hob, _ = sc.ray_cast(dg, p, dv, distance=1.2)
            if hit and not hob.hide_render and hob.name not in char_obs and not hob.name.startswith(("FX_", "PROTO")):
                issues.append(f"FRONT f{f} {(loc - p).length:.2f} {hob.name}")
                break
        # 배우 겹침 / 벽 속
        pts = []
        for name in RT._S["vis"]:
            info = RT._S["chars"][name]
            tor = info["byname"].get("UpperTorso")
            if not tor:
                continue
            c = bpy.data.objects[tor["ob"]].matrix_world.translation.copy()
            pts.append((name, c, RT.actor_scale(name, s["actors"][name], (f - 1) / 30 - s["start"], s["env"])))
        for i in range(len(pts)):
            for j in range(i + 1, len(pts)):
                n1, c1, s1 = pts[i]
                n2, c2, s2 = pts[j]
                dh = math.hypot(c1.x - c2.x, c1.y - c2.y)
                if dh < 1.55 * (s1 + s2) / 2 and abs(c1.z - c2.z) < 4:
                    issues.append(f"OVERLAP f{f} {n1}-{n2} {dh:.2f}")
            n1, c1, s1 = pts[i]
            for nm2, lo, hi in statics:
                if all(lo[q] + 0.05 < c1[q] < hi[q] - 0.05 for q in range(3)):
                    if not bpy.data.objects[nm2].hide_render:
                        issues.append(f"INWALL f{f} {n1} in {nm2}")
                        break
    mv = max((cams[i][0] - cams[0][0]).length for i in range(len(cams)))
    ang = max(math.degrees(cams[0][1].angle(cams[i][1])) for i in range(len(cams)))
    if mv < 0.5 and ang < 6:
        issues.append(f"STATIC move={mv:.2f} ang={ang:.1f}")
    uniq = []
    for it in issues:
        key = it.split(" ")[0] + " " + " ".join(it.split(" ")[3:])
        if key not in [u.split(" ")[0] + " " + " ".join(u.split(" ")[3:]) for u in uniq]:
            uniq.append(it)
    bad += bool(uniq)
    line = f"shot {s['n']:2d} L{s['lines'][0]:2d} move={mv:6.1f} turn={ang:5.1f}  " + ("OK" if not uniq else " | ".join(uniq[:6]))
    print(line, flush=True)
    lines.append(line)
rep = json.load(open(os.path.join(D, "build_report.json"), encoding="utf-8"))
lines.append(f"ZFIGHT auto-fixed at build: {len(rep['zfix'])} coplanar overlaps (see build_report.json)")
lines.append(f"shots with issues: {bad}")
open(os.path.join(D, "probe_report.txt"), "w", encoding="utf-8").write("\n".join(lines) + "\n")
print("PROBE DONE", bad, flush=True)
