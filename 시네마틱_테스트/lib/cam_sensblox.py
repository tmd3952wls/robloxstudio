"""SensBlox 스타일 카메라 리그 (2026-12-03) — 공용 모듈. bpy 없이 위치 계산만 함 (키프레임은 각 에피소드의 key_camera 가 함).

모든 샷 빌더는 fn(u, t) 를 돌려줌: u = 그 샷 안의 진행도 0~1, t = 절대 시각(초)
fn 의 반환값 = (카메라 위치, 바라볼 점, roll(도), 렌즈 mm, 조리개 f값, 초점 맞출 점)
  - 앞 4개는 예전 카메라 함수와 같은 순서 -> 기존 key_camera 와 호환 (뒤 2개는 무시해도 됨)
  - 목표점·위치 인자는 Vector/튜플 또는 t->위치 함수(움직이는 캐릭터 따라가기) 둘 다 받음

규칙 (레퍼런스: @SensBloxx 쇼츠)
  1. 컷은 움직이는 상태로 시작해 움직이는 상태로 끝남 -> 기본 보간 glide (처음·끝에 멈칫 없음). crash zoom 만 강한 가속
  2. 렌즈 대비: 14~18mm 스케일/리빌/스키밍, 28~38mm 트래킹·아크, 50~85mm OTS·ECU·탑다운
  3. 매 프레임 초점 추적 + 조리개: 와이드 5.6~8, 클로즈업·OTS·전경 걸치기 2.2~3.2
  4. 3점 이상 경유 이동은 Catmull-Rom 스플라인
"""
import math
from mathutils import Vector

UP = Vector((0, 0, 1))


# ------------------------------------------------------------------ 보간
def linear(u):
    return u


def ease_out(u, p=2.0):
    return 1 - (1 - u) ** p


def ease_in(u, p=2.0):
    return u ** p


def glide(u):
    """최소 속도 보장 드리프트: 처음부터 움직이고 끝까지 멈추지 않음 (시작 속도 1.35, 끝 속도 0.65)"""
    return 0.65 * u + 0.35 * ease_out(u)


def crash(u):
    """crash zoom: 느리게 들어가다 확 꽂힘"""
    return ease_in(u, 2.6)


def snap(u):
    """확 파고들었다가 끝에서 살짝 밀림 (여전히 움직임)"""
    return 0.7 * ease_out(u, 3.0) + 0.3 * u      # 끝 속도 0.3 (멈춰 보이지 않게)


def mix(a, b, u):
    return a + (b - a) * u


def lerp(a, b, u):
    return Vector(a) + (Vector(b) - Vector(a)) * u


def clamp01(x):
    return max(0.0, min(1.0, x))


def V(x, t):
    """Vector/튜플 또는 t->위치 함수"""
    return Vector(x(t)) if callable(x) else Vector(x)


def pair(x):
    return x if isinstance(x, (tuple, list)) else (x, x)


def catmull_rom(pts, u):
    """여러 경유점을 꺾임 없이 지나는 곡선 (균일 Catmull-Rom). u 0~1"""
    P = [Vector(p) for p in pts]
    if len(P) == 1:
        return P[0].copy()
    if len(P) == 2:
        return lerp(P[0], P[1], u)
    n = len(P) - 1
    x = clamp01(u) * n
    i = min(n - 1, int(x))
    s = x - i
    p0 = P[i - 1] if i > 0 else P[0] * 2 - P[1]
    p1, p2 = P[i], P[i + 1]
    p3 = P[i + 2] if i + 2 <= n else P[n] * 2 - P[n - 1]
    s2, s3 = s * s, s * s * s
    return 0.5 * ((2 * p1) + (-p0 + p2) * s + (2 * p0 - 5 * p1 + 4 * p2 - p3) * s2 + (-p0 + 3 * p1 - 3 * p2 + p3) * s3)


def spline_path(pos_pts, look_pts, lens=(24, 24), fstop=4.0, ease=glide, focus=None):
    """경유점 이동 (선형 꺾임 대신 스플라인). pos_pts/look_pts 원소는 위치 또는 t->위치"""
    lens = pair(lens)
    def fn(u, t):
        e = ease(u)
        P = catmull_rom([V(p, t) for p in pos_pts], e)
        T = catmull_rom([V(p, t) for p in look_pts], e)
        F = V(focus, t) if focus is not None else T
        return P, T, 0.0, mix(lens[0], lens[1], e), fstop, F
    return fn


def horiz(v):
    v = Vector((v[0], v[1], 0.0))
    return v.normalized() if v.length > 1e-6 else Vector((1, 0, 0))


def az_vec(deg):
    a = math.radians(deg)
    return Vector((math.cos(a), math.sin(a), 0.0))


# ------------------------------------------------------------------ 8대 프리셋
def sb_sym_reveal(axis_origin, axis_dir, d0, d1, h0, h1, look_z, lens=(16, 18), fstop=6.3, ease=glide, look_ahead=None):
    """1. 대칭 축선 드론: 복도·방 한가운데 축선 위를 낮게 전진(d0>d1)하거나 주인공에서 뒤 상공으로 쭉 빠지는(d0<d1) 리빌.
    카메라 = 원점에서 축 반대 방향으로 d 떨어진 축선 위, 높이 h. 축 방향(원점 쪽, look_ahead 지정 시 그만큼 더 앞)을 봄"""
    lens = pair(lens)
    def fn(u, t):
        e = ease(u)
        O = V(axis_origin, t)
        D = horiz(V(axis_dir, t) if callable(axis_dir) else Vector(axis_dir))
        d, h = mix(d0, d1, e), mix(h0, h1, e)
        P = O - D * d + UP * h
        T = (O + D * look_ahead) if look_ahead is not None else O.copy()
        T.z = look_z
        return P, T, 0.0, mix(lens[0], lens[1], e), fstop, T
    return fn


def sb_worm_tilt_up(base_pos, top_pos, cam_dist, h0=0.25, h1=1.8, lens=16, fstop=5.6, az=None, ease=glide, tilt_ease=None):
    """2. 개미 시점 치켜올리기: 거대한 대상 밑동 바닥 가까이에서 시작해 위로 솟구치며 꼭대기까지 올려다봄.
    az = 대상에서 카메라 쪽 방위각(도). 바라보는 점은 밑동 -> 꼭대기로"""
    lens = pair(lens)
    tilt_ease = tilt_ease or ease
    def fn(u, t):
        e = ease(u)
        B, Tp = V(base_pos, t), V(top_pos, t)
        a = az(t) if callable(az) else az
        dirv = az_vec(a) if a is not None else Vector((0, -1, 0))
        P = Vector((B.x, B.y, 0.0)) + dirv * cam_dist + UP * mix(h0, h1, e)
        T = lerp(Vector((B.x, B.y, max(0.3, B.z))), Tp, tilt_ease(u))
        return P, T, 0.0, mix(lens[0], lens[1], e), fstop, T
    return fn


def sb_top_down(center, h0, h1, yaw_drift=8.0, pitch_deg=88.0, lens=45, fstop=6.3, yaw0=0.0, ease=glide):
    """3. 수직 조감도: 주인공 머리 위에서 내려다보며 서서히 상승(h0<h1)/하강. 화면 회전(roll)으로 천천히 돎"""
    lens = pair(lens)
    def fn(u, t):
        e = ease(u)
        C = V(center, t)
        h = mix(h0, h1, e)
        tilt = math.radians(90.0 - pitch_deg)
        off = az_vec(yaw0 + 90.0) * (h * math.tan(tilt))      # 완전 수직이면 aim 이 불안정 -> 살짝 기울임
        P = C + off + UP * h
        return P, C, yaw0 + yaw_drift * e, mix(lens[0], lens[1], e), fstop, C
    return fn


def sb_fg_parallax(subj_fn, side_vec, span, dist, height, view_dir=None, lens=32, fstop=2.6, look_dz=0.0, ease=glide):
    """4. 전경 걸치기 패럴랙스: 대상에서 dist 떨어져 옆으로(side_vec 방향 span 만큼) 미끄러지며 대상을 봄.
    전경(침대 기둥·옷장 문·의자)은 카메라 코앞 외곽을 스치게 장면에 있는 물체로 걸침. view_dir = 대상에서 카메라 쪽 방향"""
    lens = pair(lens)
    def fn(u, t):
        e = ease(u)
        S = V(subj_fn, t)
        sv = horiz(V(side_vec, t) if callable(side_vec) else Vector(side_vec))
        vd = horiz(V(view_dir, t) if callable(view_dir) else Vector(view_dir)) if view_dir is not None else Vector((-sv.y, sv.x, 0))
        P = Vector((S.x, S.y, 0.0)) + vd * dist + sv * (span * (e - 0.5)) + UP * height
        T = S + UP * look_dz
        return P, T, 0.0, mix(lens[0], lens[1], e), fstop, T
    return fn


def sb_ots_push(listener_head, speaker_head, side=1, d0=1.1, d1=0.75, lens=(38, 48), fstop=2.4, up=0.12, shoulder=0.38, ease=glide):
    """5. 어깨 너머 푸시인: 듣는 쪽 어깨·뒤통수를 화면 아래 구석에 걸치고 말하는 쪽 얼굴로 밀고 들어감"""
    lens = pair(lens)
    def fn(u, t):
        e = ease(u)
        Lh, Sh = V(listener_head, t), V(speaker_head, t)
        D = horiz(Sh - Lh)
        perp = Vector((-D.y, D.x, 0.0)) * side
        P = Lh - D * mix(d0, d1, e) + perp * shoulder + UP * up
        return P, Sh, 0.0, mix(lens[0], lens[1], e), fstop, Sh
    return fn


def sb_arc_orbit(subj_fn, r0, r1, deg0, deg1, h0, h1, head_dz=1.45, lens=30, fstop=3.2, face_az=0.0, ease=glide):
    """6. 아크 오빗: 대상 등 뒤(deg 180)에서 옆을 거쳐 정면(deg 0)까지 반원을 돌아 들어감. deg 는 대상 정면(face_az) 기준"""
    lens = pair(lens)
    def fn(u, t):
        e = ease(u)
        S = V(subj_fn, t)
        fa = face_az(t) if callable(face_az) else face_az
        P = Vector((S.x, S.y, 0.0)) + az_vec(fa + mix(deg0, deg1, e)) * mix(r0, r1, e) + UP * mix(h0, h1, e)
        T = Vector((S.x, S.y, S.z + head_dz))
        return P, T, 0.0, mix(lens[0], lens[1], e), fstop, T
    return fn


def sb_low_skim(path_pts, look_pts, z_offset=0.18, lens=18, fstop=5.6, ease=glide, floor=0.0):
    """7. 초저고도 스키밍: 바닥 바로 위 15~25cm 를 스치듯 전진하거나 걷는 대상 발앞에서 뒷걸음 (Lead tracking)"""
    lens = pair(lens)
    def fn(u, t):
        e = ease(u)
        P = catmull_rom([V(p, t) for p in path_pts], e)
        P.z = floor + z_offset
        T = catmull_rom([V(p, t) for p in look_pts], e)
        return P, T, 0.0, mix(lens[0], lens[1], e), fstop, T
    return fn


def sb_snap_ecu(head_pos, face_dir, d0=1.6, d1=0.65, roll=(0, 0), lens=(35, 58), fstop=2.2, dz=0.0, side=0.0, ease=snap):
    """8a. 얼굴 코앞으로 확 파고드는 초근접 (충격·반전). roll 8~12 이면 더치 앵글. face_dir = 얼굴이 향한 쪽 (카메라가 서는 쪽)"""
    lens, roll = pair(lens), pair(roll)
    def fn(u, t):
        e = ease(u)
        H = V(head_pos, t)
        fd = horiz(V(face_dir, t) if callable(face_dir) else Vector(face_dir))
        sv = Vector((-fd.y, fd.x, 0.0))
        P = H + fd * mix(d0, d1, e) + sv * side + UP * dz
        return P, H, mix(roll[0], roll[1], e), mix(lens[0], lens[1], e), fstop, H
    return fn


def sb_dolly_zoom(subj_fn, view_dir, d0, d1, lens0=24, height=None, fstop=4.0, ease=glide, look_dz=0.0):
    """8b. 버티고(돌리 줌): 피사체 크기는 그대로(lens ∝ 거리), 배경만 늘어나거나 줄어듦"""
    def fn(u, t):
        e = ease(u)
        S = V(subj_fn, t)
        vd = horiz(V(view_dir, t) if callable(view_dir) else Vector(view_dir))
        d = mix(d0, d1, e)
        P = S + vd * d
        if height is not None:
            P.z = height
        T = S + UP * look_dz
        return P, T, 0.0, lens0 * d / d0, fstop, T
    return fn


# ------------------------------------------------------------------ 컷 안에서 끊어 가기
def sequence(parts, T0, DUR):
    """[(시작 시각, fn(u, t)), ...] -> fn(u) (컷 전체 진행도). 각 샷은 자기 구간에서 u 0~1"""
    parts = sorted(parts, key=lambda q: q[0])
    def fn(u):
        t = T0 + u * DUR
        i = max([0] + [j for j, q in enumerate(parts) if q[0] <= t])
        ts = max(T0, parts[i][0])
        te = parts[i + 1][0] if i + 1 < len(parts) else T0 + DUR
        return parts[i][1](clamp01((t - ts) / max(1e-6, te - ts)), t)
    return fn


def default_fstop(lens):
    """예전 카메라 함수(fstop 없음)용 기본 조리개: 광각은 전체 선명, 망원일수록 얕게"""
    if lens <= 20:
        return 8.0
    if lens <= 30:
        return 5.6
    if lens <= 45:
        return 3.2
    return 2.6


def unpack(res):
    """fn 반환값을 (P, T, roll, lens, fstop, focus) 로 맞춤 (4개짜리 예전 반환값 호환)"""
    P, T, roll, ln = res[0], res[1], res[2], res[3]
    fs = res[4] if len(res) > 4 and res[4] is not None else default_fstop(ln)
    F = res[5] if len(res) > 5 and res[5] is not None else T
    return Vector(P), Vector(T), roll, ln, fs, Vector(F)
