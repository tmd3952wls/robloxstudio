"""불과 물의 마을 — 렌더 품질 설정 (수명을 파는 시장 hq_upgrade.py 에서 필요한 것만 옮김).
- 소프트 키 + 림 조명: 화면 가운데에 가장 가까운 배우 머리를 따라다님 (실내·밤에는 약하게)
- EEVEE 품질 설정 (그림자·레이트레이싱 반사·볼륨: 안개·김)
- frame_change_post 처리기 hq_frame
지난 영상 전용(군중 굽기·팔 숫자 확대 카메라·물음표·다락방 문·아기 침대·시장 화로)은 뺐다.
군중은 이번에는 shots.py 의 실제 배우로 배치한다 (겹침 검사는 check_shots.py).
"""
import math

import bpy
from mathutils import Vector

import runtime as RT

HQ = {"ready": False}


def _area(name, size, color):
    ld = bpy.data.lights.new(name, "AREA")
    ld.size, ld.color = size, color
    ld.use_custom_distance, ld.cutoff_distance = True, 30
    ld.volume_factor = 0.0
    ob = bpy.data.objects.new(name, ld)
    bpy.context.scene.collection.objects.link(ob)
    return ob


def lights():
    if "HQ_Key" not in bpy.data.objects:
        _area("HQ_Key", 6.0, (1.0, 0.95, 0.9))
        _area("HQ_Rim", 2.5, (1.0, 0.82, 0.6))


def _aim(ob, target):
    d = (target - ob.location).normalized()
    ob.rotation_euler = Vector((0, 0, -1)).rotation_difference(d).to_euler()


def _subject():
    cam = bpy.context.scene.camera
    cpos = cam.matrix_world.translation
    fwd = (cam.matrix_world.to_3x3() @ Vector((0, 0, -1))).normalized()
    best, bs = None, 1e9
    for name in RT._S["vis"]:
        info = RT._S["chars"][name]
        hp = bpy.data.objects[info["parts"][info["head"]["idx"]]["ob"]].matrix_world.translation
        v = hp - cpos
        dz = v.dot(fwd)
        if dz <= 0.5:
            continue
        off = (v - fwd * dz).length / dz
        score = off * 3 + dz * 0.05
        if score < bs:
            best, bs = hp, score
    return best


def update_lights(sh):
    key, rim = bpy.data.objects["HQ_Key"], bpy.data.objects["HQ_Rim"]
    hp = _subject()
    if hp is None:
        key.data.energy = rim.data.energy = 0
        return
    cam = bpy.context.scene.camera
    cpos = cam.matrix_world.translation
    to_cam = (cpos - hp)
    to_cam.z = 0
    if to_cam.length < 1e-3:
        to_cam = Vector((0, -1, 0))
    to_cam.normalize()
    side = to_cam.cross(Vector((0, 0, 1)))
    mode = sh.get("light", "day")
    dark = mode in ("night", "bluehour")
    indoor = sh["env"].get("room")
    under = hp.z < -1.0            # 다리 밑 (등불이 주인공)
    key.location = hp + (to_cam * 0.75 - side * 0.65).normalized() * 7 + Vector((0, 0, 3.5))
    rim.location = hp - to_cam * 4.5 + side * 1.6 + Vector((0, 0, 2.6))
    if indoor:
        key.location = hp + (to_cam * 0.8 - side * 0.5).normalized() * 3.2 + Vector((0, 0, 2.0))
        rim.location = hp - to_cam * 1.6 + side * 0.8 + Vector((0, 0, 1.4))
    _aim(key, hp - Vector((0, 0, 0.6)))
    _aim(rim, hp - Vector((0, 0, 1.0)))
    key.data.energy = (110 if dark else 700) * (0.35 if under else 1.0) * (0.5 if indoor else 1.0)
    key.data.color = (0.75, 0.8, 1.0) if dark else (1.0, 0.94, 0.86)
    rim.data.cutoff_distance = 4.0 if indoor else 30
    key.data.cutoff_distance = 9 if indoor else 30
    rim.data.energy = (1600 if dark else 3200) * (0.12 if indoor else 1.0) * (0.4 if under else 1.0)
    rim.data.color = (0.55, 0.7, 1.0) if dark else (1.0, 0.8, 0.55)


def hq_frame(scene, depsgraph=None):
    if not HQ["ready"]:
        return
    sh = RT._S["shots"][RT._S["last"]] if RT._S.get("last") is not None else None
    if sh is None:
        return
    update_lights(sh)


def apply():
    RT._init()
    lights()
    for lst in (bpy.app.handlers.frame_change_post,):
        for h in list(lst):
            if getattr(h, "__name__", "") == "hq_frame":
                lst.remove(h)
    bpy.app.handlers.frame_change_post.append(hq_frame)
    HQ["ready"] = True


def eevee_hq(samples):
    sc = bpy.context.scene
    sc.render.engine = "BLENDER_EEVEE"
    e = sc.eevee
    e.taa_render_samples = samples
    for k, v in (("shadow_pool_size", "1024"), ("shadow_ray_count", 2), ("shadow_step_count", 8), ("use_shadows", True),
                 ("use_raytracing", True), ("use_fast_gi", True), ("fast_gi_method", "GLOBAL_ILLUMINATION"),
                 ("volumetric_tile_size", "4"), ("volumetric_samples", 64), ("volumetric_start", 0.3), ("volumetric_end", 420.0),
                 ("use_volumetric_shadows", False), ("volumetric_light_clamp", 0.0), ("use_shadow_jitter_viewport", False)):
        try:
            setattr(e, k, v)
        except Exception as ex:
            print("eevee opt skip", k, ex)
    try:
        e.ray_tracing_options.resolution_scale = "2"
        e.ray_tracing_options.use_denoise = True
    except Exception as ex:
        print("rt opt", ex)
    for lo in bpy.data.objects:
        if lo.type == "LIGHT":
            try:
                lo.data.use_shadow_jitter = lo.name in ("Sun", "HQ_Key")
            except Exception:
                pass
