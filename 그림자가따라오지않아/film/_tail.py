# ------------------------------------------------------------------ 카메라 키
CAMREC = {}


def key_camera(fn_):
    cd.dof.use_dof = True
    prev = None
    for fr in range(f0, f1 + 1):
        u = (fr - f0) / max(1, f1 - f0)
        _apply((fr - 1) / 30.0)
        p, tgt, roll, ln, fs, fp = SB.unpack(fn_(u))
        cam.location = p
        look.aim(cam, tgt, roll)
        if prev is not None:
            cam.rotation_euler.make_compatible(prev)
        prev = cam.rotation_euler.copy()
        cd.lens = ln
        cd.dof.focus_distance = max(0.05, (fp - p).length)
        cd.dof.aperture_fstop = fs
        for path in ("location", "rotation_euler"):
            cam.keyframe_insert(path, frame=fr)
        for path in ("lens", "dof.focus_distance", "dof.aperture_fstop"):
            cd.keyframe_insert(path, frame=fr)
        CAMREC[fr] = (p.copy(), (tgt - p).normalized(), fp.copy(), ln, fs)
    for ad in (cam.animation_data, cd.animation_data):
        act = ad.action if ad else None
        for fc in (act.fcurves if act is not None and hasattr(act, "fcurves") else []):
            for kp in fc.keyframe_points:
                kp.interpolation = "LINEAR"
    frs = sorted(CAMREC)
    dist = sum((CAMREC[a_][0] - CAMREC[b_][0]).length for a_, b_ in zip(frs, frs[1:]))
    rot = sum(math.degrees(CAMREC[a_][1].angle(CAMREC[b_][1], 0.0)) for a_, b_ in zip(frs, frs[1:]))
    os.makedirs(os.path.join(OUT, "camlog"), exist_ok=True)
    log = dict(shot=shot, dist_m=round(dist, 2), rot_deg=round(rot, 1), lens=[round(CAMREC[f][3], 1) for f in (frs[0], frs[len(frs) // 2], frs[-1])],
               fstop=[round(CAMREC[f][4], 1) for f in (frs[0], frs[-1])])
    json.dump(log, open(os.path.join(OUT, "camlog", f"{shot}.json"), "w", encoding="utf-8"), ensure_ascii=False)
    print("CAMLOG", json.dumps(log, ensure_ascii=False))


key_camera(fn)


def handler(scene, *_):
    _apply((scene.frame_current - 1 + scene.frame_subframe) / 30.0)


bpy.app.handlers.frame_change_pre.append(handler)

# ------------------------------------------------------------------ 검사 (SensBlox 기준: 관통은 엄격히 막고, 가장자리 전경 걸치기는 허용)
SUBJ = tuple(ENV.get("subj", ("Haru", "Shd", "Fake", "Mina", "Mom", "Teacher", "Q", "Heart", "Lever", "Console", "Switch", "Hi", "Shard", "Crack", "Beam")))
IGN = ("RoomHaze", "RoomDust", "AudHaze", "AudDust", "FestHaze", "FestDust", "FrontHaze", "Petals", "HallFog", "HallHaze", "HallDust", "ClsHaze",
       "ClsDust", "KitHaze", "Steam", "BedHaze", "BedDust", "ClsRain", "KitRain", "Sparks", "LightMotes", "DarkHaze")
FG_ALLOW = ENV.get("fg_allow")


def cover_check(frames_):
    """2026-12-03 SensBlox 기준 가림 검사
    - 가운데 핵심 영역(화면 가로·세로 가운데 40%) + 초점 점 방향: 대상보다 앞에 다른 물체가 있으면 BLOCK (불량)
    - 가장자리(바깥 15~30%)에 걸친 가까운 물체: 전경 걸치기 FG (정상, FG_ALLOW 로 제한 가능)"""
    res, bad = [], []
    for fr in frames_:
        sc.frame_set(fr)
        dg = bpy.context.evaluated_depsgraph_get()
        cm = cam.matrix_world
        c = cm.translation.copy()
        fov_v = 2 * math.atan(18.0 / cam.data.lens)
        tv = math.tan(fov_v / 2)
        th = tv * 9 / 16
        fp = CAMREC.get(fr, (None, None, c + (cm.to_3x3() @ Vector((0, 0, -3)))))[2]
        dfoc = (fp - c).length
        blk, fg = {}, {}
        # 핵심: 카메라 -> 초점 점(머리)과 그 둘레·아래(상반신) 점으로 직접 쏜 광선이 대상 앞에서 막히면 안 됨
        rt = cm.to_3x3() @ Vector((1, 0, 0))
        core_pts = [fp] + [fp + rt * dx + Vector((0, 0, dz)) for dx, dz in ((-0.12, 0), (0.12, 0), (0, 0.1), (0, -0.25), (-0.1, -0.4), (0.1, -0.4))]
        rays = [("core", (q - c).normalized(), (q - c).length) for q in core_pts]
        for i in range(7):
            for j in range(9):
                x, y = (i / 6 - 0.5), (j / 8 - 0.5)
                if abs(x) < 0.35 and abs(y) < 0.35:
                    continue
                rays.append(("edge", (cm.to_3x3() @ Vector((x * 2 * th * 0.95, y * 2 * tv * 0.95, -1))).normalized(), 1.2))
        for kind, d, lim in rays:
            hit, loc, nor, idx, ob, _ = sc.ray_cast(dg, c, d, distance=max(0.1, lim - 0.15) if kind == "core" else lim)
            if not hit or ob.name.startswith(IGN) or ob.name.startswith(SUBJ):
                continue
            if kind == "core":
                blk[ob.name] = blk.get(ob.name, 0) + 1
            elif FG_ALLOW is None or ob.name.startswith(tuple(FG_ALLOW)):
                fg[ob.name] = fg.get(ob.name, 0) + 1
            else:
                blk[ob.name] = blk.get(ob.name, 0) + 1
        res.append((fr, dict(block=blk, fg=fg, focus_m=round(dfoc, 2))))
        if blk:
            bad.append((fr, blk))
    print("COVER", shot, "BAD" if bad else "OK", json.dumps(res, ensure_ascii=False))
    os.makedirs(os.path.join(OUT, "cover"), exist_ok=True)
    json.dump(dict(ok=not bad, res=res), open(os.path.join(OUT, "cover", f"{shot}.json"), "w", encoding="utf-8"), ensure_ascii=False)


def probe():
    dirs = [Vector(d) for d in ((1, 0, 0), (-1, 0, 0), (0, 1, 0), (0, -1, 0), (0, 0, 1), (0, 0, -1))]
    bad = []
    for fr in range(f0, f1 + 1, 3):
        sc.frame_set(fr)
        dg = bpy.context.evaluated_depsgraph_get()
        c = cam.matrix_world.translation.copy()
        fwdv = (cam.matrix_world.to_3x3() @ Vector((0, 0, -1))).normalized()
        for d in dirs + [fwdv]:
            lim = 0.35 if d is fwdv else 0.12
            hit, loc, nor, idx, ob, _ = sc.ray_cast(dg, c, d, distance=lim)
            if hit and not ob.name.startswith(IGN):
                bad.append((fr, ob.name, "IN" if nor.dot(d) > 0 else ("front" if d is fwdv else "near"), round((loc - c).length, 2)))
                break
    os.makedirs(os.path.join(OUT, "probe"), exist_ok=True)
    json.dump(bad, open(os.path.join(OUT, "probe", f"{shot}.json"), "w", encoding="utf-8"), ensure_ascii=False)
    print("PROBE", shot, len(bad), bad[:5])



# ------------------------------------------------------------------ 렌더
for o_ in bpy.data.objects:
    if o_.name.startswith("DeskHolo"):
        o_.hide_render = True
    if o_.name.startswith(("Face_그림자", "Face_가짜하루")):
        o_.hide_render = True
    if o_.type == "LIGHT":
        o_.visible_camera = False
        try:
            o_.visible_glossy = False
        except Exception:
            pass
FX.fix_glass()
FX.grade()
look.preset("CYCLES", "final", samples=smp, pct=pct, motion_blur=True)
sc.render.motion_blur_shutter = 0.35
sc.render.use_persistent_data = True
sc.cycles.volume_bounces = 1
sc.cycles.volume_step_rate = 3.0
sc.view_settings.exposure = EXPO[0]
sc.frame_start, sc.frame_end = f0, f1
if mode in ("still", "probe"):
    probe()
    cover_check([f0, (f0 + f1) // 2, f1])
    if mode == "probe":
        sys.exit(0)
FR_DIR = os.environ.get("FRAMES_DIR", os.path.join(OUT, "frames"))
os.makedirs(FR_DIR, exist_ok=True)
frames = [int(os.environ.get("STILL_F", (f0 + f1) // 2))] if mode == "still" else range(f0, f1 + 1)
for fr in frames:
    pth = (os.path.join(os.environ["STILL_DIR"], f"{shot}_{fr}.png") if "STILL_DIR" in os.environ else os.path.join(OUT, "stills", f"{shot}.png")) \
        if mode == "still" else os.path.join(FR_DIR, f"f{fr:04d}.png")
    if mode != "still" and os.path.exists(pth) and os.path.getsize(pth) > 50000:
        continue
    os.makedirs(os.path.dirname(pth), exist_ok=True)
    sc.frame_set(fr)
    sc.render.filepath = pth
    bpy.ops.render.render(write_still=True)
    print("FRAME", fr, flush=True)
print("DONE", shot)
