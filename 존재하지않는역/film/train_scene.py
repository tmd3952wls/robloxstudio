"""존재하지 않는 역 — 본편 (컷 51개). 컷마다 별도 블렌더 프로세스.
blender -b --factory-startup --python train_scene.py -- <컷> [still|frames] [pct] [samples]
실사풍 배경(HDRI·부피 구름 파노라마·실사 해바라기) + 로블록스 하루. 카메라는 SensBlox 리그(cam_sensblox).
"""
import os, sys, json, math, random
D = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, D)
import train_world as TW  # noqa: E402
import real_world as RW  # noqa: E402
import bpy  # noqa: E402
from mathutils import Vector, Matrix  # noqa: E402
import look  # noqa: E402
import cast  # noqa: E402
import cam_sensblox as SB  # noqa: E402
import library as LB  # noqa: E402
from mary_world import RC  # noqa: E402
import mary_world as W  # noqa: E402
import shots as SH  # noqa: E402

OUT = os.path.join(D, "..", "out")
a = sys.argv[sys.argv.index("--") + 1:] if "--" in sys.argv else ["c01"]
shot = a[0]
mode = a[1] if len(a) > 1 else "frames"
pct = int(a[2]) if len(a) > 2 else 100
smp = int(a[3]) if len(a) > 3 else 48
S_ = SH.get(shot)
f0, f1, PLACE = S_["f0"], S_["f1"], S_["place"]
T0, DUR = (f0 - 1) / 30.0, (f1 - f0 + 1) / 30.0
L = SH.line_t
LE = SH.line_end
Wt = SH.word_t
R_ = math.radians
F = TW.FLOOR


def smooth(u): return u * u * (3 - 2 * u)
def clamp01(x): return max(0.0, min(1.0, x))
def ramp(t, a_, b_): return clamp01((t - a_) / max(1e-6, b_ - a_))
def lerp(a_, b_, u): return Vector(a_) + (Vector(b_) - Vector(a_)) * u
def mixf(a_, b_, u): return a_ + (b_ - a_) * u
def V3(x, y, z): return Vector((x, y, z))


# 잠든 얼굴 (눈 감고 고개 떨굼)
LB.EMOTIONS["잠"] = dict(face=dict(openL=0.03, openR=0.03, browAL=-0.1, browAR=-0.1, mcurve=0.05, mopen=0.05),
                         body=dict(head_pitch=22, head_roll=9, lean=4, armL_z=-4, armR_z=-4),
                         dur=0.9, ease="smooth", order=dict(brow=0, eye=0, pupil=0, mouth=0, head=0.1, body=0.1, extra=0),
                         tremble=0, saccade=0.0, blink=0.0)
# 역무원: 남색 제복·금색 단, 얼굴은 그림자 (피부 아주 어둡게 + 얼굴 숨김)
RC.OUTFITS["역무원"] = dict(skin=(26, 26, 30), suit=(28, 34, 58), trim=(190, 160, 70), tie=(150, 30, 36), shirt=(230, 230, 230),
                          shorts=(28, 34, 58), shoes=(20, 20, 22), style="하루", hair=None)

look.clear_scene()
sc = bpy.context.scene
tickers = []
actors = []
EXPO = [0.0]
ENV = {}


# ------------------------------------------------------------------ 공용: 묶기 / 배우
class Group:
    """만든 물체들을 빈 객체 하나에 붙여 한꺼번에 움직임"""
    def __init__(self, name):
        self.root = bpy.data.objects.new(name, None)
        sc.collection.objects.link(self.root)
        self._before = None

    def __enter__(self):
        self._before = set(bpy.data.objects)
        return self

    def __exit__(self, *e):
        for o in bpy.data.objects:
            if o not in self._before and o.parent is None and o is not self.root:
                o.parent = self.root


def add(name, outfit, pos, yaw_deg, emo=(("평온", 0.8),), scale=1.0, extra=None):
    z = pos[2] if len(pos) > 2 else 0.0
    ch, tl = cast.make(name, outfit, (pos[0], pos[1], z), R_(yaw_deg), scale=scale, emo=emo)
    if outfit == "역무원":
        ch.face.ob.hide_render = True
        TW.conductor_hat(ch)
    actors.append((ch, tl, [extra] if callable(extra) else list(extra or [])))
    return ch, tl


def HSc(ch):
    return W.S * ch.root.scale[0]


def sit(seat_z, legs=-88):
    """앉기: 엉덩이를 의자 높이에, 다리 앞으로"""
    def f(c, t):
        c.root.location.z = seat_z - 2 * HSc(c)
        for s in (-1, 1):
            c.legs[s].rotation_euler = (R_(legs), 0, 0)
    return f


def arm(c, side, ax, az=0.0):
    c.arms[side].rotation_euler = (R_(ax), -side * R_(az), 0)


def arm_keys(side, keys):
    """keys: [(t, ax, az)] 보간"""
    def f(c, t):
        ks = keys
        if t <= ks[0][0]:
            ax, az = ks[0][1:]
        elif t >= ks[-1][0]:
            ax, az = ks[-1][1:]
        else:
            for i in range(len(ks) - 1):
                if ks[i][0] <= t <= ks[i + 1][0]:
                    u = smooth((t - ks[i][0]) / (ks[i + 1][0] - ks[i][0]))
                    ax, az = mixf(ks[i][1], ks[i + 1][1], u), mixf(ks[i][2], ks[i + 1][2], u)
                    break
        arm(c, side, ax, az)
    return f


def walk(pts, run=False):
    """pts: [(t, x, y, yaw_deg)] — 위치·방향 보간 + 팔다리 흔들기"""
    def f(c, t):
        ks = pts
        if t <= ks[0][0]:
            x, y, yw, mv = ks[0][1], ks[0][2], ks[0][3], 0.0
        elif t >= ks[-1][0]:
            x, y, yw, mv = ks[-1][1], ks[-1][2], ks[-1][3], 0.0
        else:
            for i in range(len(ks) - 1):
                if ks[i][0] <= t <= ks[i + 1][0]:
                    u = (t - ks[i][0]) / (ks[i + 1][0] - ks[i][0])
                    us = smooth(u)
                    x, y = mixf(ks[i][1], ks[i + 1][1], us), mixf(ks[i][2], ks[i + 1][2], us)
                    yw = mixf(ks[i][3], ks[i + 1][3], us)
                    d = math.hypot(ks[i + 1][1] - ks[i][1], ks[i + 1][2] - ks[i][2])
                    mv = min(1.0, d / max(0.1, ks[i + 1][0] - ks[i][0]) / 1.2) * math.sin(math.pi * u) ** 0.3
                    break
        c.root.location.x, c.root.location.y = x, y
        c.root.rotation_euler.z = R_(yw)
        amp = (55 if run else 32) * mv
        ph = t * (11.0 if run else 7.5)
        for s in (-1, 1):
            c.legs[s].rotation_euler = (R_(amp * math.sin(ph + (0 if s > 0 else math.pi))), 0, 0)
            c.arms[s].rotation_euler = (R_(-amp * 0.9 * math.sin(ph + (0 if s > 0 else math.pi))), 0, 0)
        c.root.location.z = c.root.location.z + (0.05 if run else 0.025) * mv * abs(math.sin(ph))
    return f


# ------------------------------------------------------------------ Mochi 움직임
def mochi_anim(m, pts=None, run_speed=12.0, wag=0.0, sit_=False, z_fn=None):
    """pts: [(t, x, y, yaw_deg)] 이동. wag: 꼬리 흔들기 세기. sit_: 앉은 자세"""
    def tick(t):
        mv = 0.0
        if pts:
            ks = pts
            if t <= ks[0][0]:
                x, y, yw = ks[0][1:]
            elif t >= ks[-1][0]:
                x, y, yw = ks[-1][1:]
            else:
                for i in range(len(ks) - 1):
                    if ks[i][0] <= t <= ks[i + 1][0]:
                        u = (t - ks[i][0]) / (ks[i + 1][0] - ks[i][0])
                        x, y, yw = (mixf(ks[i][k], ks[i + 1][k], u) for k in (1, 2, 3))
                        mv = 1.0
                        break
            m["root"].location.x, m["root"].location.y = x, y
            m["root"].rotation_euler.z = R_(yw)
        if z_fn:
            m["root"].location.z = z_fn(t)
        ph = t * run_speed
        for k in range(4):
            off = (0, math.pi, math.pi * 0.5, math.pi * 1.5)[k]
            m[f"leg{k}"].rotation_euler = (R_(48 * mv * math.sin(ph + off)), 0, 0)
        m["body"].location.z = 0.36 + 0.04 * mv * abs(math.sin(ph))
        m["head"].rotation_euler = (R_(6 * math.sin(t * 2.1) - (14 if mv else 0)), 0, R_(4 * math.sin(t * 1.3)))
        m["tail"].rotation_euler = (R_(-20), R_((30 * wag + 8) * math.sin(t * (14 if wag else 3))), 0)
        if sit_ and not mv:
            m["body"].rotation_euler = (R_(-28), 0, 0)
            m["body"].location.z = 0.3
            for k in (2, 3):
                m[f"leg{k}"].rotation_euler = (R_(80), 0, 0)
            m["head"].location.z = 0.68
    tickers.append(tick)
    return tick


# ------------------------------------------------------------------ 소품
def led_text(car, body):
    car["sign"].data.body = body


def phone(parent_ch, side=1):
    """손에 든 휴대폰: 화면에 'No Service'"""
    mb = TW.MS.MB()
    body = TW.M("PhoneBody", (24, 24, 28), 0.3, 0.6)
    scr = TW.emit_mat("PhoneScreen", (30, 60, 110), 2.5)
    mb.box("b", (0, 0, 0), (0.075, 0.012, 0.15))
    mb.box("s", (0, -0.0065, 0), (0.068, 0.002, 0.14))
    ob = mb.build("Phone", {"b": body, "s": scr}, bevel=0.004)
    ink = TW.emit_mat("PhoneInk", (255, 255, 255), 4.0)
    red = TW.emit_mat("PhoneRed", (255, 70, 60), 5.0)
    t1 = TW.text3d("No Service", 0.011, red, "PhoneTxt", (0, -0.0085, 0.05), extrude=0.0003)
    t2 = TW.text3d("3:33", 0.03, ink, "PhoneTime", (0, -0.0085, 0.0), extrude=0.0003)
    for t_ in (t1, t2):
        t_.parent = ob
    ob.parent = parent_ch.arms[side]
    hs = HSc(parent_ch) / parent_ch.root.scale[0]
    ob.location = (0, -0.1 * hs / 0.33, -2 * hs + 0.05)
    ob.rotation_euler = (R_(-70), 0, 0)
    return ob


def ticket(name="Ticket", back_text=None, hole=True):
    """차표: 앞면 'YESTERDAY ▶', 뒷면 손글씨 'Return trip. Tomorrow.', 구멍"""
    mb = TW.MS.MB()
    paper = TW.M("TicketPaper", (238, 226, 196), 0.7)
    stripe = TW.M("TicketStripe", (150, 36, 40), 0.6)
    mb.box("p", (0, 0, 0), (0.16, 0.002, 0.075))
    mb.box("s", (0, -0.0012, 0.028), (0.16, 0.0006, 0.012))
    ob = mb.build(name, {"p": paper, "s": stripe})
    ink = TW.M("TicketInk", (30, 26, 24), 0.5)
    TW.text3d("YESTERDAY  →  ?", 0.016, ink, name + "_front", (0, -0.0016, 0.004), extrude=0.0002).parent = ob
    TW.text3d("ONE STOP", 0.009, ink, name + "_front2", (0, -0.0016, -0.02), extrude=0.0002).parent = ob
    if back_text:
        bt = TW.text3d(back_text, 0.013, ink, name + "_back", (0, 0.0016, 0.0), rot=(R_(90), 0, R_(180)), extrude=0.0002)
        bt.data.font = bpy.data.fonts.load(os.path.join(W.D, "..", "audio", "fonts", "Jua-Regular.ttf"), check_existing=True) \
            if os.path.exists(os.path.join(W.D, "..", "audio", "fonts", "Jua-Regular.ttf")) else bt.data.font
        bt.parent = ob
    if hole:
        hb = TW.MS.MB()
        hb.cyl("h", (0.055, 0, -0.012), 0.006, 0.006, 16, axis="y")
        ho = hb.build(name + "_hole", {"h": TW.M("TicketHole", (8, 8, 8), 0.9)})
        ho.parent = ob
    return ob


def petal(name="Petal"):
    mb = TW.MS.MB()
    left, right = [], []
    for s in range(7):
        u = s / 6
        w = 0.016 * math.sin(math.pi * (0.15 + 0.85 * u)) * (1 - 0.6 * u ** 3)
        p = V3(0, 0, 0.09 * u)
        left.append(tuple(p + V3(-w, 0.004 * u * u, 0)))
        right.append(tuple(p + V3(w, 0.004 * u * u, 0)))
    RW._strip(mb, "p", left, right)
    return mb.build(name, {"p": RW._mat_petal()})


def fog_set(ob, d, glow=0.0, glow_col=(1.0, 0.9, 0.8)):
    """look.fog 상자의 밀도(높이 매핑 노드)·자체 발광을 바꿈 — Density 입력은 매핑 노드에 연결돼 있어 직접 바꾸면 안 먹음"""
    m = ob.active_material
    for n in m.node_tree.nodes:
        if n.bl_idname == "ShaderNodeMapRange":
            n.inputs["To Min"].default_value = d * 2.2
            n.inputs["To Max"].default_value = d * 0.25
        if n.bl_idname == "ShaderNodeVolumePrincipled":
            n.inputs["Emission Color"].default_value = tuple(glow_col) + (1,)
            n.inputs["Emission Strength"].default_value = glow


# ------------------------------------------------------------------ 장소 짓기
CAR_X0 = -8.5
TRAIN_V = 16.0                     # 밖에서 본 기차 속도 m/s


def pano_world(kind, light_hdri, rot=180.0, strength=1.0, bg=1.0, sun=None):
    """부피 구름 파노라마(카메라에 보이는 배경) + 실사 HDRI(조명)"""
    p = os.path.join(OUT, "pano", f"clouds_{kind}.exr")
    w = RW.hdri_world(light_hdri, strength=strength, rot_deg=0 if kind == "sunset" else 150, sun_energy=sun or 0,
                      sun_color=(1.0, 0.62, 0.36))
    if not os.path.exists(p):
        return w
    nt = w["world"].node_tree
    N, Lk = nt.nodes, nt.links
    out = [n for n in N if n.bl_idname == "ShaderNodeOutputWorld"][0]
    src = out.inputs["Surface"].links[0].from_socket
    env = N.new("ShaderNodeTexEnvironment")
    env.image = bpy.data.images.load(p, check_existing=True)
    tc = N.new("ShaderNodeTexCoord")
    mp = N.new("ShaderNodeMapping")
    mp.inputs["Rotation"].default_value = (0, 0, R_(rot))
    Lk.new(tc.outputs["Generated"], mp.inputs["Vector"])
    Lk.new(mp.outputs[0], env.inputs["Vector"])
    bgc = N.new("ShaderNodeBackground")
    bgc.inputs["Strength"].default_value = bg
    Lk.new(env.outputs["Color"], bgc.inputs["Color"])
    lp = N.new("ShaderNodeLightPath")
    mx = N.new("ShaderNodeMixShader")
    Lk.new(lp.outputs["Is Camera Ray"], mx.inputs[0])
    Lk.new(src, mx.inputs[1])
    Lk.new(bgc.outputs[0], mx.inputs[2])
    # 유리 너머(투과)로 볼 때도 파노라마가 보이게
    mx2 = N.new("ShaderNodeMixShader")
    Lk.new(lp.outputs["Is Transmission Ray"], mx2.inputs[0])
    Lk.new(mx.outputs[0], mx2.inputs[1])
    Lk.new(bgc.outputs[0], mx2.inputs[2])
    Lk.new(mx2.outputs[0], out.inputs["Surface"])
    w["pano_map"] = mp
    return w


def build_car(outside, n_cars=1, sign="NEXT STOP: YESTERDAY"):
    g = Group("TrainCar")
    with g:
        cars = TW.train(CAR_X0, n_cars, "Tr", lit=1.0, sign_text=sign)
    ENV["car"] = cars[0]
    ENV["car_group"] = g
    c0 = cars[0]
    ENV["seat"] = dict(x=-6.0, y=c0["seat_y"] - 0.12, z=c0["seat_z"])
    if outside == "night" or outside == "day":
        cl = TW.city_lights(-400, 400, -1, "CityL", 2)
        cr = TW.city_lights(-400, 400, 1, "CityR", 9)
        RW.hdri_world("modern_buildings_night", strength=0.3, rot_deg=60, sun_energy=0, bg_strength=0.8)
        def scroll(t):                       # 창밖 도시가 뒤로 흘러감
            off = -((t * 24.0) % 300.0)
            cl.location.x = off
            cr.location.x = off * 0.8
        tickers.append(scroll)
    elif outside == "fog":
        RW.hdri_world("kloppenheim_04", strength=0.5, rot_deg=0, sun_energy=0, bg_strength=0.5)
        for side in (-1, 1):
            look.fog((-200, side * 1.8, -5), (200, side * 120, 30), density=0.05, color=(0.82, 0.86, 0.92), anisotropy=0.4,
                     name=f"RoomFog{side}")
    elif outside == "sun":
        fld = RW.sunflower_field_real((0, 0), (260, 160), clearing=((0, 40), 0.1), density=1.6, face_yaw=0)
        info = RW.hdri_world("qwantani_sunset_puresky", strength=0.7, sun_energy=5.0, sun_color=(1.0, 0.58, 0.28))
        far = TW.ground_plane("FarField", (3000, 3000), TW.T("FarGrass", "leafy_grass", 8.0, tint=(0.55, 0.5, 0.2)), z=-0.08)
        look.fog((-1500, -1500, -1), (1500, 1500, 40), density=0.0025, color=(1.0, 0.8, 0.6), anisotropy=0.6, name="Haze")
        gnd = fld["ground"]
        def scroll(t):
            gnd.location.x = 60 - ((t * 16.0) % 120.0)
        tickers.append(scroll)
        # 안개가 걷힘(c19): 창밖 안개 상자 밀도가 줄어듦
        if shot == "c19":
            fogs = []
            for side in (-1, 1):
                fogs.append(look.fog((-200, side * 1.8, -5), (200, side * 120, 30), density=0.05, color=(0.85, 0.85, 0.85),
                                     anisotropy=0.4, name=f"ClearFog{side}"))
            def clear(t):
                k = 1 - smooth(ramp(t, L(21) + 0.2, LE(21) + 0.6))
                for fo in fogs:
                    fog_set(fo, 0.05 * k)
            tickers.append(clear)
    elif outside == "cloud":
        w = pano_world("sunset", "kloppenheim_06_puresky", sun=5.0)
        mp = w.get("pano_map")
        if mp:
            def drift(t):
                mp.inputs["Rotation"].default_value[2] = R_(180 + t * 1.2)
            tickers.append(drift)
    elif outside == "star":
        pano_world("night", "kloppenheim_02_puresky", strength=0.8, bg=1.0)
        st = TW.star_station(-14, 14, 1)
        ENV["star"] = st
        TW.shooting_stars((0, 60, 25), n=14)
        TW.star_dust((0, 25, 2), n=500)
    return cars[0]


def build_place():
    p = PLACE
    if p == "car_night":
        build_car("night", sign="11:58  LAST TRAIN")
    elif p == "car_fog":
        build_car("fog")
    elif p == "car_sun":
        build_car("sun")
    elif p == "car_cloud":
        build_car("cloud")
    elif p == "car_star":
        build_car("star")
    elif p == "car_day":
        build_car("day", sign="NEXT STOP: TOMORROW")
    elif p == "ext_city":
        TW.track(-600, 600, 7.5, ballast=False)
        mb = TW.MS.MB()
        mb.box("c", (0, 0, 7.0), (1200, 4.0, 1.0))
        for x in range(-600, 600, 25):
            mb.box("c", (x, 0, 3.4), (1.2, 1.6, 6.8))
        mb.build("Viaduct", {"c": TW.T("Concrete", "painted_concrete", 2.0, tint=(0.5, 0.5, 0.52))})
        TW.city_lights(-600, 600, -1, "CityL", 2)
        TW.city_lights(-600, 600, 1, "CityR", 9)
        ground = TW.ground_plane("Street", (1400, 400), TW.T("Asphalt", "asphalt_02", 6.0, tint=(0.4, 0.4, 0.42)), z=0.0)
        RW.hdri_world("modern_buildings_night", strength=0.5, rot_deg=60, sun_energy=0, bg_strength=1.0)
        train_moving(z=7.5)
    elif p == "platform":
        TW.track(-200, 200, 0.0)
        pl = TW.fog_platform(-30, 30, 1)
        ENV["plat"] = pl
        RW.hdri_world("kloppenheim_04", strength=0.6, rot_deg=0, sun_energy=0, bg_strength=0.7)
        look.fog((-150, -150, -2), (150, 150, 25), density=0.011, color=(0.85, 0.9, 1.0), anisotropy=0.55, name="RoomFog")
        glow = TW.emit_mat("LampGlow", (255, 190, 110), 25.0)
        fill = look.area("PlatFill", (0, -6, F + 9), (0, 4, F), 900, 14.0, (0.7, 0.78, 1.0))
        for lo in pl["lamps"]:
            lo.data.energy = 650
            gb = TW.MS.MB()
            gb.box("g", tuple(lo.location), (0.12, 0.12, 0.16))
            gb.build(lo.name + "_glow", {"g": glow})
        g = Group("Train")
        with g:
            TW.train(-22.2, 3, "Tr", lit=0.9)
        ENV["train_group"] = g
        EXPO[0] = 1.3
        if shot == "c09":                                   # "The doors slid open" — 플랫폼 쪽 문이 양옆으로 밀려 열림
            tickers.append(lambda t: TW.set_doors(smooth(ramp(t, T0 + 0.05, T0 + 0.7)), side=1))
        else:
            TW.set_doors(1.0, side=1)
    elif p == "field":
        TW.track(-400, 400, 0.0)
        kid = V3(6.0, 8.6, 0.0)
        ENV["kid"] = kid
        RW.sunflower_field_real((0, 0), (240, 240), clearing=((kid.x, kid.y), 3.4), density=3.0, face_yaw=FIELD_FACE)
        info = RW.hdri_world("kloppenheim_06_puresky", strength=0.9, rot_deg=0, sun_energy=5.5, sun_color=(1.0, 0.58, 0.28))
        ENV["sun_az"] = info["sun_az"]
        TW.ground_plane("FarField", (3000, 3000), TW.T("FarGrass", "leafy_grass", 8.0, tint=(0.55, 0.5, 0.2)), z=-0.05)
        look.fog((-1500, -1500, -1), (1500, 1500, 40), density=0.0011, color=(1.0, 0.72, 0.45), anisotropy=0.7, name="Haze")
        EXPO[0] = 0.0
        ENV["look"] = "AgX - Punchy"
    elif p == "clouds":
        TW.sky_track(-800, 800, 0.0)
        pano_world("sunset", "kloppenheim_06_puresky", sun=5.0)
        if shot == "c32":
            RW.cumulus_field((60, 7), (220, 14), z=-6.5, n=26, r=(7, 12), clear_y=0.0)
            # 모치가 뛰는 구름 띠: 윗면이 발 높이(-1.4)쯤 오도록 납작한 공들을 촘촘히
            mat = bpy.data.materials.get("Cumulus") or RW.cumulus_mat()
            pr = [o for o in bpy.data.objects if o.name.startswith("Cum")][0].data
            for o in [o for o in bpy.data.objects if o.name.startswith("Cum") and o.type == "MESH"]:
                if o.location.z + 0.62 * o.scale[2] > -2.6 and -2 < o.location.y < 22:     # 카메라 길을 막는 큰 구름 제거
                    bpy.data.objects.remove(o)
            rnd = random.Random(11)
            for i in range(60):
                x = -6 + i * 1.6 + rnd.uniform(-0.6, 0.6)
                y = rnd.choice((5.0, 6.6, 7.6)) + rnd.uniform(-0.5, 0.5)
                rr = rnd.uniform(2.6, 3.8)
                ob = bpy.data.objects.new(f"CumLane{i}", pr)
                ob.scale = (rr * 1.5, rr * 1.1, rr * 0.75)
                ob.location = (x, y, -1.9 - 0.62 * ob.scale[2] + rnd.uniform(-0.15, 0.1))
                ob.rotation_euler = (0, 0, rnd.uniform(0, math.pi))
                sc.collection.objects.link(ob)
    elif p == "stars":
        TW.track(-80, 80, 0.0, ballast=False)
        st = TW.star_station(-14, 14, 1)
        ENV["star"] = st
        pano_world("night", "kloppenheim_02_puresky", strength=0.8, bg=1.0)
        ld = bpy.data.lights.new("Moon", "SUN")
        ld.energy, ld.color, ld.angle = 0.6, (0.6, 0.7, 1.0), R_(0.5)
        mo = bpy.data.objects.new("Moon", ld)
        sc.collection.objects.link(mo)
        mo.rotation_euler = (R_(55), 0, R_(30))
        TW.shooting_stars((0, 60, 25), n=14)
        TW.star_dust((0, 25, 2), n=600)
        g = Group("Train")
        with g:
            TW.train(-22.2, 3, "Tr", lit=0.9)
        ENV["train_group"] = g


FIELD_FACE = 0.0


def train_moving(z=0.0, x_at=None, v=TRAIN_V, n=3):
    """밖에서 본 달리는 기차: x_at(t) 함수 또는 일정 속도"""
    g = Group("Train")
    with g:
        TW.train(0.0, n, "Tr", lit=0.9)
    g.root.location.z = z
    ENV["train_group"] = g
    xf = x_at or (lambda t: -40 + (t - T0) * v)
    def mv(t):
        g.root.location.x = xf(t)
    tickers.append(mv)
    return g


# ------------------------------------------------------------------ 컷별 연기 + 카메라
fn = None
HEAD = lambda ch, dz=0.0: (lambda t: ch.head.matrix_world.translation + V3(0, 0, dz))


def head_now(ch, dz=0.0):
    """배우 머리 위치 (프레임 계산 시점에 핸들러로 자세를 맞춘 뒤 읽음)"""
    def f(t):
        _apply(t)
        return ch.head.matrix_world.translation.copy() + V3(0, 0, dz)
    return f


def _apply(t):
    for ch, tl, ex in actors:
        fc, b = tl.eval(t)
        ch.pose(b, t)
        for e in ex:
            if e:
                e(ch, t)
        ch.set_face(fc, t)
    for fn_ in tickers:
        fn_(t)
    bpy.context.view_layer.update()


def seat_haru(emo=(("평온", 0.7),), extra=()):
    s = ENV["seat"]
    ch, tl = add("Haru", "하루", (s["x"], s["y"], 0.0), 0, emo=emo, extra=[sit(s["z"])] + list(extra))
    return ch, tl


if PLACE == "field":
    # 꽃이 카메라 쪽을 보게 (컷별 카메라 방향에 맞춤)
    # 꽃 얼굴 방향 = 카메라 시선 방위 + 270 (카메라를 마주 봄). 시선 방위는 컷별 카메라에서 계산한 값
    FIELD_FACE = {"c19": 233.0, "c20": 300.0, "c21": 234.0, "c22": 0.0, "c23": 17.0, "c24": 54.0, "c26": 330.0, "c28": 76.0}.get(shot, 0.0)
build_place()
car = ENV.get("car")

if shot == "c01":
    h, tl = seat_haru(emo=(("잠", 1.0),))
    s = ENV["seat"]
    hd = V3(s["x"], s["y"] - 0.05, s["z"] + 0.95)
    fn = SB.sequence([(T0, SB.sb_low_skim([V3(2.5, -0.2, F), V3(-1.5, 0.0, F), V3(-3.8, 0.1, F)], [hd, hd], z_offset=0.22 + F,
                                          lens=(16, 20), fstop=4.0, floor=0.0))], T0, DUR)
elif shot == "c02":
    fn = SB.sequence([(T0, SB.spline_path([V3(-60, -38, 26), V3(-25, -30, 18), V3(5, -22, 12)],
                                          [lambda t: ENV["train_group"].root.location + V3(30, 0, 1.5)] * 2, lens=(18, 22), fstop=8.0))], T0, DUR)
elif shot == "c03":
    h, tl = seat_haru(emo=((0, "평온", 0.6), (L(3) + 0.2, "기쁨", 0.5)))
    s = ENV["seat"]
    hd = V3(s["x"], s["y"], s["z"] + 1.0)
    fn = SB.sequence([(T0, SB.sb_arc_orbit(hd - V3(0, 0, 1.0), 2.2, 1.7, 50, 10, 1.25 + F, 1.35 + F, head_dz=1.0, lens=(26, 32), fstop=3.2, face_az=-90))], T0, DUR)
elif shot == "c04":
    h, tl = seat_haru(emo=(("평온", 0.6),), extra=[arm_keys(1, [(T0, 0, 0), (T0 + 0.8, -70, 10)])])
    s = ENV["seat"]
    sign_p = V3(car["x1"] - 0.1, 0, car["z1"] - 0.19)
    fn = SB.sequence([
        (T0, SB.sb_snap_ecu(sign_p, (-1, 0.12, -0.12), d0=3.4, d1=2.2, lens=(24, 30), fstop=4.0)),
        (L(4) + 1.7, SB.sb_fg_parallax(V3(s["x"], s["y"], s["z"] + 0.8), (1, 0, 0), 0.8, 1.9, 1.2 + F, view_dir=(0, -1, 0), lens=28, fstop=3.2)),
    ], T0, DUR)
elif shot == "c05":
    h, tl = seat_haru(emo=((0, "평온", 0.6), (L(5) + 0.6, "잠", 1.0)))
    s = ENV["seat"]
    hd = V3(s["x"], s["y"], s["z"] + 1.0)
    fn = SB.sequence([(T0, SB.sb_dolly_zoom(hd, (0, -1, 0.05), 1.0, 2.2, lens0=40, fstop=2.8))], T0, DUR)
elif shot == "c06":
    h, tl = seat_haru(emo=((0, "잠", 1.0), (L(6) + 0.5, "놀람", 1.0)))
    s = ENV["seat"]
    fn = SB.sequence([(T0, SB.sb_sym_reveal(V3(s["x"] + 0.5, 0, F), (1, 0, 0), 0.8, 9.0, 0.5, 0.9, 1.0 + F, lens=(16, 16), fstop=6.3))], T0, DUR)
elif shot == "c07":
    h, tl = seat_haru(emo=(("공포", 0.6),), extra=[lambda c, t: setattr(c.root.rotation_euler, "z", R_(-150 * smooth(ramp(t, T0, T0 + 0.8))))])
    s = ENV["seat"]
    win = V3(s["x"] + 0.9, 1.5, F + 1.3)
    fn = SB.sequence([(T0, SB.spline_path([V3(s["x"] - 1.15, -0.05, F + 1.35), V3(s["x"] - 0.85, 0.05, F + 1.4)],
                                          [V3(s["x"] + 1.1, 1.5, F + 1.3), V3(s["x"] + 1.0, 1.5, F + 1.32)], lens=(24, 26), fstop=4.0))], T0, DUR)
elif shot == "c08":
    h, tl = seat_haru(emo=((0, "공포", 0.5), (L(9), "놀람", 1.0)))
    s = ENV["seat"]
    sign_p = V3(car["x1"] - 0.1, 0, car["z1"] - 0.19)
    led_text(car, "NEXT STOP: YESTERDAY")
    def flick(t):                                         # 스피커 지직 -> LED 깜빡임
        k = 1.0 if t > L(9) else (0.3 + 0.7 * (math.sin(t * 60) > 0))
        m = bpy.data.materials.get("LEDtxt")
        if m:
            m.node_tree.nodes["Principled BSDF"].inputs["Emission Strength"].default_value = 6.0 * k
    tickers.append(flick)
    fn = SB.sequence([
        (T0, SB.sb_worm_tilt_up(V3(car["x1"] - 3.5, 0, F), sign_p, 2.6, h0=0.3 + F, h1=1.3 + F, lens=(18, 24), fstop=4.0, az=180)),
        (L(9) - 0.1, SB.sb_snap_ecu(sign_p, (-1, 0.1, -0.12), d0=3.2, d1=2.15, roll=(0, 4), lens=(24, 30), fstop=4.0)),
    ], T0, DUR)
elif shot == "c09":
    pl = ENV["plat"]
    door = V3(0.0, 1.5, F)
    h, tl = add("Haru", "하루", (0.0, 0.6, F), 180, emo=(("공포", 0.6),),
                extra=[walk([(L(10) + 0.6, 0.0, 0.6, 180), (LE(10) + 0.3, 0.0, 2.2, 180)])])
    # 문 열림: 기차 문짝(철판) 대신 카메라가 문 앞에서 물러나며 하루가 내려옴
    fn = SB.sequence([(T0, SB.sb_fg_parallax(lambda t: V3(0, 1.8, F + 1.0), (1, 0, 0), 1.2, 3.2, 1.3 + F, view_dir=(0, 1, 0), lens=24, fstop=4.0))], T0, DUR)
elif shot == "c10":
    pl = ENV["plat"]
    h, tl = add("Haru", "하루", (0.0, 2.6, F), 160, emo=(("놀람", 0.6),))
    fn = SB.sequence([(T0, SB.sb_sym_reveal(V3(0, 3.6, 0), (-1, 0, 0), 1.5, 14.0, 1.3 + F, 3.0 + F, 1.4 + F, lens=(16, 18), fstop=5.6))], T0, DUR)
elif shot == "c11":
    pl = ENV["plat"]
    h, tl = add("Haru", "하루", (-0.9, 3.3, F), 150, emo=(("의심", 0.7),))
    sx = pl["sign_x"]
    sp = V3(sx, pl["sign_y"], F + 2.18)
    fn = SB.sequence([(T0, SB.sb_worm_tilt_up(V3(sx, pl["sign_y"] - 0.6, F), sp, 2.8, h0=0.4 + F, h1=1.9 + F, lens=(20, 26), fstop=5.6, az=-90))], T0, DUR)
elif shot == "c12":
    h, tl = add("Haru", "하루", (0.5, 3.6, F), 0, emo=(("당황", 0.8),), extra=[arm_keys(1, [(T0, -40, 0), (T0 + 0.4, -78, 18)])])
    ph = phone(h, 1)
    ph.parent = None
    ph.location = (0.5 - 0.12, 3.6 - 0.5, F + 1.45)
    ph.rotation_euler = (R_(-15), 0, R_(180))                 # 화면이 하루(+y) 쪽을 봄
    php = V3(0.5 - 0.12, 3.6 - 0.5, F + 1.45)
    fn = SB.sequence([(T0, SB.spline_path([V3(1.05, 3.8, F + 2.25), V3(0.85, 3.55, F + 2.05)], [php, php], lens=(42, 50), fstop=2.8))], T0, DUR)
elif shot == "c13":
    pl = ENV["plat"]
    h, tl = add("Haru", "하루", (0.2, 3.0, F), 180, emo=(("공포", 0.6),))
    cp = pl["clock"].location.copy()
    fn = SB.sequence([(T0, SB.sb_snap_ecu(cp, (0.15, -1, -0.1), d0=2.4, d1=1.0, roll=(0, -5), lens=(28, 48), fstop=2.8))], T0, DUR)
elif shot == "c14":
    pl = ENV["plat"]
    h, tl = add("Haru", "하루", (1.0, 3.4, F), 90, emo=(("공포", 0.7),))
    co, ctl = add("Conductor", "역무원", (12.0, 3.6, F), -90)
    fn = SB.sequence([(T0, SB.spline_path([V3(-0.7, 3.0, F + 1.95), V3(-0.25, 3.1, F + 1.9)],
                                          [V3(12.0, 3.6, F + 1.1), V3(12.0, 3.6, F + 1.2)], lens=(40, 50), fstop=4.0))], T0, DUR)
elif shot == "c15":
    co, ctl = add("Conductor", "역무원", (3.0, 3.6, F), 180)
    look.area("ConFill", (3.8, 5.6, F + 2.4), (3.0, 3.6, F + 1.5), 160, 2.0, (0.8, 0.86, 1.0))
    fn = SB.sequence([(T0, SB.spline_path([V3(3.35, 5.5, F + 1.25), V3(3.2, 4.9, F + 1.4), V3(3.1, 4.5, F + 1.5)],
                                          [lambda t: co.head.matrix_world.translation + V3(0, 0, -0.35), lambda t: co.head.matrix_world.translation + V3(0, 0, -0.1)],
                                          lens=(30, 42), fstop=2.8))], T0, DUR)
elif shot == "c16":
    h, tl = add("Haru", "하루", (1.2, 3.6, F), 90, emo=(("놀람", 0.6),), extra=[arm_keys(1, [(T0, 0, 0), (L(17) + 0.6, -70, 0)])])
    co, ctl = add("Conductor", "역무원", (2.6, 3.6, F), -90, extra=[arm_keys(-1, [(T0, 0, 0), (L(17) + 0.3, -75, 0)])])
    tk = ticket("TicketA")
    tk.parent = co.arms[-1]
    tk.location = (0, -0.05, -0.62)
    tk.rotation_euler = (0, 0, R_(90))
    look.area("TkFill", (2.4, 5.6, F + 2.3), (1.9, 3.6, F + 1.2), 140, 2.0, (0.85, 0.88, 1.0))
    fn = SB.sequence([(T0, SB.spline_path([V3(1.85, 5.45, F + 1.5), V3(1.9, 5.25, F + 1.45)],
                                          [V3(1.6, 3.6, F + 1.4), lambda t: tk.matrix_world.translation + V3(-0.35, 0, 0.4)],
                                          lens=(19, 21), fstop=3.2))], T0, DUR)
elif shot == "c17":
    h, tl = add("Haru", "하루", (1.2, 3.6, F), 90, emo=(("공포", 0.5),))
    co, ctl = add("Conductor", "역무원", (2.6, 3.6, F), -90, extra=[arm_keys(1, [(L(19), 0, 0), (L(19) + 0.5, -60, -15)])])
    # 옆에서 본 투샷 (뒤 벽 YESTERDAY 표지판 쪽을 향함) -> 역무원 쪽으로 천천히 다가감
    # 역무원 어깨 너머로 겁먹은 하루 얼굴 (역무원 얼굴은 끝까지 안 보임)
    fn = SB.sequence([(T0, SB.sb_ots_push(lambda t: co.head.matrix_world.translation, lambda t: h.head.matrix_world.translation,
                                          side=-1, d0=2.3, d1=1.75, lens=(30, 36), fstop=2.6, up=0.12, shoulder=0.95))], T0, DUR)
elif shot == "c18":
    h, tl = add("Haru", "하루", (1.2, 3.6, F), -90, emo=(("공포", 0.9),),
                extra=[walk([(T0, 1.2, 3.6, 90), (T0 + 0.35, 0.9, 3.1, 20), (T0 + 1.0, 0.05, 2.0, 0), (LE(20) + 0.3, 0.0, 0.2, 0)], run=True)])
    co, ctl = add("Conductor", "역무원", (2.6, 3.9, F), -60)
    for o in bpy.data.objects:                              # 문틈으로 표지판이 잘려 보이지 않게 이 컷만 숨김
        if "_sign" in o.name and "Tr" not in o.name:
            o.hide_render = True
    fn = SB.sequence([(T0, SB.spline_path([V3(0.3, -0.75, F + 1.15), V3(0.25, -1.0, F + 1.12), V3(0.2, -1.2, F + 1.1)],
                                          [lambda t: h.root.matrix_world.translation + V3(0, 0, 1.0)] * 2, lens=(30, 30), fstop=4.0))], T0, DUR)
elif shot == "c19":
    # 안개 속에서 기차 꽁무니를 따라가다 안개가 걷히며 카메라가 솟구침 -> 지는 해를 향해 달리는 기차와 끝없는 해바라기 들판
    g = train_moving(0.0, x_at=lambda t: -40 + (t - T0) * 18)
    fogb = look.fog((-200, -40, -2), (200, 40, 30), density=0.03, color=(0.95, 0.92, 0.88), anisotropy=0.5, name="FogWall")
    def clear(t):
        k = 1 - smooth(ramp(t, T0 + 0.2, T0 + 0.85))
        fog_set(fogb, 0.03 * k + 0.0002, glow=0.035 * k)
    tickers.append(clear)
    fn = SB.sequence([(T0, SB.spline_path([lambda t: g.root.location + V3(-8, 1.0, 1.8), lambda t: g.root.location + V3(-11, -2.0, 5.5),
                                           lambda t: g.root.location + V3(-14, -6.0, 11.0)],
                                          [lambda t: g.root.location + V3(45, -8, 2.5), lambda t: g.root.location + V3(80, -26, 1.5)],
                                          lens=(18, 16), fstop=6.3))], T0, DUR)
elif shot == "c20":
    train_moving(0.0)
    fn = SB.sequence([(T0, SB.spline_path([V3(-30, -26, 14), V3(-5, -22, 9), V3(20, -14, 5)],
                                          [lambda t: ENV["train_group"].root.location + V3(28, 0, 1.5)] * 2, lens=(16, 20), fstop=8.0))], T0, DUR)
elif shot == "c21":
    sa = R_(ENV["sun_az"])
    sd = V3(math.cos(sa), math.sin(sa), 0)
    p0 = V3(-10, -20, 0)
    fn = SB.sequence([(T0, SB.sb_low_skim([p0, p0 + sd * 6, p0 + sd * 12], [p0 + sd * 60 + V3(0, 0, 2), p0 + sd * 66 + V3(0, 0, 1.5)],
                                          z_offset=2.55, lens=(18, 22), fstop=5.6))], T0, DUR)
elif shot in ("c22", "c23", "c24"):
    kid = ENV["kid"]
    k, ktl = add("KidHaru", "하루", tuple(kid), 60, emo=(("기쁨", 0.9),), scale=0.78,
                 extra=[walk([(T0, kid.x, kid.y, 60), (T0 + DUR, kid.x + 0.8, kid.y + 0.4, 90)], run=True)])
    m = TW.mochi((kid.x + 1.2, kid.y - 0.5, 0.0), R_(80), 1.0)
    mochi_anim(m, [(T0, kid.x + 1.4, kid.y - 0.6, 80), (T0 + DUR, kid.x + 2.6, kid.y + 0.2, 100)], wag=1.0)
    fd = V3(math.cos(R_(-120 - 90)), math.sin(R_(-120 - 90)), 0)
    if shot == "c22":
        fn = SB.sequence([(T0, SB.sb_top_down(kid + V3(0.6, 0, 0), 9.0, 6.5, yaw_drift=12.0, pitch_deg=80.0, lens=(30, 30), fstop=5.6))], T0, DUR)
    elif shot == "c23":
        fn = SB.sequence([(T0, SB.sb_snap_ecu(lambda t: k.head.matrix_world.translation, (0.95, -0.3, 0), d0=2.2, d1=1.1, lens=(30, 42), fstop=2.8, ease=SB.glide))], T0, DUR)
    else:
        fn = SB.sequence([(T0, SB.sb_low_skim([lambda t: m["root"].location + V3(2.2, -1.6, 0), lambda t: m["root"].location + V3(1.0, -1.0, 0)],
                                              [lambda t: m["root"].location + V3(0, 0, 0.45)] * 2, z_offset=0.35, lens=(24, 32), fstop=2.8))], T0, DUR)
elif shot in ("c25", "c27"):
    emo = (("슬픔", 0.9),) if shot == "c25" else ((0, "슬픔", 0.6), (L(29) + 0.3, "놀람", 0.8))
    h, tl = seat_haru(emo=emo)
    s = ENV["seat"]
    hd = V3(s["x"], s["y"], s["z"] + 1.0)
    if shot == "c25":
        fn = SB.sequence([(T0, SB.sb_fg_parallax(hd, (1, 0, 0), 0.8, 2.0, 1.0 + s["z"], view_dir=(0, -1, 0), lens=35, fstop=2.4))], T0, DUR)
    else:
        fn = SB.sequence([(T0, SB.sb_snap_ecu(hd, (0.3, -1, 0), d0=1.8, d1=0.75, roll=(0, -9), lens=(32, 52), fstop=2.2))], T0, DUR)
elif shot == "c26":
    kid = ENV["kid"]
    m = TW.mochi((kid.x, kid.y - 2.0, 0.0), R_(180), 1.0)
    mochi_anim(m, None, wag=0.0)
    train_moving(0.0, x_at=lambda t: -60 + (t - T0) * 18)
    fn = SB.sequence([(T0, SB.spline_path([lambda t: m["root"].location + V3(1.0, 2.4, 3.6), lambda t: m["root"].location + V3(0.6, 1.8, 3.2)],
                                          [lambda t: ENV["train_group"].root.location + V3(30, 0, 1.4)] * 2, lens=(26, 32), fstop=4.0))], T0, DUR)
elif shot == "c28":
    train_moving(0.0)
    fn = SB.sequence([(T0, SB.sb_low_skim([lambda t: ENV["train_group"].root.location + V3(70, -4, 0),
                                           lambda t: ENV["train_group"].root.location + V3(62, -3.4, 0)],
                                          [lambda t: ENV["train_group"].root.location + V3(54, 0, 1.6)] * 2, z_offset=2.7, lens=(18, 20), fstop=5.6))], T0, DUR)
elif shot == "c29":
    # 철로가 떠오름: 기차가 오르막 (구름 사이로) — 카메라는 아래에서 올려다봄
    train_moving(0.0, x_at=lambda t: -80 + (t - T0) * 20)
    g = ENV["train_group"]
    def climb(t):
        g.root.location.z = 0.0
    fn = SB.sequence([(T0, SB.sb_worm_tilt_up(lambda t: g.root.location + V3(28, -12, -10), lambda t: g.root.location + V3(30, 0, 2),
                                              14.0, h0=-8.0, h1=-1.0, lens=(16, 18), fstop=8.0, az=-80))], T0, DUR)
elif shot == "c30":
    train_moving(0.0, x_at=lambda t: -60 + (t - T0) * 22)
    g = ENV["train_group"]
    fn = SB.sequence([(T0, SB.spline_path([lambda t: g.root.location + V3(80, -40, 12), lambda t: g.root.location + V3(60, -26, 6),
                                           lambda t: g.root.location + V3(44, -14, 3)],
                                          [lambda t: g.root.location + V3(28, 0, 1.6)] * 2, lens=(16, 20), fstop=8.0))], T0, DUR)
elif shot == "c31":
    train_moving(0.0, x_at=lambda t: -40 + (t - T0) * 22)
    g = ENV["train_group"]
    fn = SB.sequence([(T0, SB.sb_low_skim([lambda t: g.root.location + V3(30, -9, -2.5), lambda t: g.root.location + V3(40, -8, -2.2)],
                                          [lambda t: g.root.location + V3(80, 30, 1.0)] * 2, z_offset=0.0, lens=(16, 18), fstop=8.0))], T0, DUR)
elif shot == "c32":
    train_moving(0.0, x_at=lambda t: -20 + (t - T0) * 14)
    g = ENV["train_group"]
    m = TW.mochi((0, 7.0, -2.0), R_(-90), 1.4)
    mochi_anim(m, [(T0, -20 + 30, 7.0, -90), (T0 + DUR, -20 + 30 + 14 * DUR, 7.0, -90)], run_speed=14.0, wag=0.4,
               z_fn=lambda t: -1.4 + 0.25 * abs(math.sin(t * 7)))
    fn = SB.sequence([
        (T0, SB.sb_fg_parallax(lambda t: m["root"].location + V3(0, 0, 0.5), (1, 0, 0), 5.0, 6.0, 0.6, view_dir=(0, 1, 0), lens=(28, 36), fstop=4.0)),
    ], T0, DUR)
elif shot in ("c33", "c34", "c35"):
    # 하루는 문 앞에 서서 창밖 구름(과 Mochi)을 봄, 역무원은 하루 뒤에 나타남
    dx = car["doors"][0]
    hpos = V3(dx + (0.3 if shot == "c35" else 0.0), -0.85 if shot == "c35" else -0.45, F)
    h, tl = add("Haru", "하루", tuple(hpos), 30 if shot == "c34" else 0, emo=(("공포", 0.6),) if shot == "c33" else (("슬픔", 0.8),) if shot == "c34" else (("결심", 0.5),),
                extra=[arm_keys(1, [(T0, -10, 0), (T0 + 0.9, -82, 6)])] if shot == "c35" else [])
    hp = hpos + V3(0, 0, 1.95)
    if shot != "c35":
        co, ctl = add("Conductor", "역무원", (hpos.x - 0.5, 0.45, F), -10)
    if shot == "c33":
        fn = SB.sequence([(T0, SB.spline_path([hp + V3(0.9, -0.74, -0.32), hp + V3(1.0, -0.72, -0.3)],
                                              [hp + V3(0.0, -0.15, -0.4), hp + V3(-0.3, 0.6, -0.35)], lens=(30, 27), fstop=2.8))], T0, DUR)
    elif shot == "c34":
        # 문 옆에서 하루 얼굴(앞)과 등 뒤 역무원을 한 화면에 — 천천히 하루 쪽으로
        fn = SB.sequence([(T0, SB.spline_path([hp + V3(1.35, -0.72, -0.35), hp + V3(1.15, -0.73, -0.33), hp + V3(0.95, -0.74, -0.32)],
                                              [hp + V3(-0.2, 0.25, -0.4), hp + V3(-0.16, 0.2, -0.38), hp + V3(-0.1, 0.12, -0.36)],
                                              lens=(24, 28), fstop=2.8))], T0, DUR)
    else:
        hand = lambda t: h.arms[1].matrix_world @ V3(0, 0, -0.6)
        ENV["cam_free"] = True                              # 문 밖(구름 쪽)에서 유리에 닿는 손과 하루 얼굴
        gp = V3(hpos.x - 0.05, -1.2, F + 1.5)
        fn = SB.sequence([(T0, SB.spline_path([V3(dx + 0.45, -2.9, F + 1.5), V3(dx + 0.38, -2.45, F + 1.48)],
                                              [gp, gp], lens=(30, 34), fstop=3.2))], T0, DUR)
elif shot in ("c36", "c37", "c38", "c40", "c42", "c43", "c44"):
    st = ENV["star"]
    y0 = st["y_edge"]
    mp = V3(-6.2 + 3.91, y0 + 1.3, F)                 # Mochi 자리 (기차 창 앞)
    m = TW.mochi(tuple(mp), R_(180), 1.0)
    if shot == "c44":
        mochi_anim(m, [(T0, mp.x, mp.y, 180), (T0 + 0.5, mp.x, mp.y + 0.3, 0), (T0 + DUR, mp.x + 3, mp.y + 18, 10)], run_speed=13, wag=0.6)
    else:
        mochi_anim(m, None, wag=1.0 if shot in ("c42", "c43") else 0.15, sit_=True)
    win = V3(mp.x, 1.5, F + 1.3)
    if shot in ("c40",):
        h, tl = add("Haru", "하루", (mp.x, 1.0, F), 180, emo=(("울음", 0.6),), extra=[arm_keys(1, [(T0, -20, 0), (T0 + 0.8, -120, 10)])])
    if shot == "c36":
        fn = SB.sequence([(T0, SB.spline_path([V3(16, -9, 3.0), V3(11, -10, 6.0), V3(5, -12, 9.0)], [mp + V3(0, 0, 1.0), mp + V3(-4, 2, 2.0)],
                                              lens=(18, 16), fstop=6.3))], T0, DUR)
    elif shot == "c37":
        fn = SB.sequence([(T0, SB.spline_path([V3(5.5, 4.8, F + 0.7), V3(5.1, 4.9, F + 0.95), V3(4.7, 5.0, F + 1.2)],
                                              [mp + V3(0, 0, 0.5), mp + V3(-4, -1.5, 3.5), mp + V3(-9, -3.0, 9.0)], lens=(20, 20), fstop=5.6))], T0, DUR)
    elif shot == "c38":
        fn = SB.sequence([(T0, SB.sb_low_skim([mp + V3(3.5, 2.5, 0), mp + V3(1.6, 1.6, 0)], [mp + V3(0, 0, 0.45)] * 2, z_offset=F + 0.3, lens=(24, 32), fstop=2.8))], T0, DUR)
    elif shot == "c40":
        fn = SB.sequence([(T0, SB.sb_snap_ecu(win, (0, 1, 0), d0=2.2, d1=1.0, lens=(30, 45), fstop=2.8, dz=0.1))], T0, DUR)
    elif shot == "c42":
        fn = SB.sequence([(T0, SB.sb_arc_orbit(mp, 2.2, 1.6, 160, 40, 0.6 + F, 0.5 + F, head_dz=0.45, lens=(30, 36), fstop=2.8, face_az=-90))], T0, DUR)
    elif shot == "c43":
        fn = SB.sequence([(T0, SB.sb_ots_push(lambda t: m["head"].matrix_world.translation, win, side=1, d0=1.6, d1=1.1, lens=(28, 36), fstop=2.8, up=0.35, shoulder=0.45))], T0, DUR)
    else:
        fn = SB.sequence([(T0, SB.spline_path([lambda t: m["root"].location + V3(0.4, -1.0, 0.8), lambda t: m["root"].location + V3(0.2, -1.2, 1.8)],
                                              [lambda t: m["root"].location + V3(0, 3, 0.8), lambda t: m["root"].location + V3(0, 10, 6)], lens=(20, 18), fstop=4.0))], T0, DUR)
elif shot in ("c39", "c41"):
    st = ENV["star"]
    WX = min([w[1].x for w in car["windows"] if w[0] == "win" and w[2] > 0], key=lambda x: abs(x + 2.3))
    h, tl = add("Haru", "하루", (WX, 1.05, F), 180, emo=(("슬픔", 0.9),) if shot == "c39" else (("울음", 1.0),),
                extra=[arm_keys(1, [(T0, -20, 0), (T0 + 0.8, -115, 10)])] if shot == "c41" else [])
    m = TW.mochi((WX, st["y_edge"] + 1.3, F), R_(180), 1.0)
    mochi_anim(m, None, wag=0.15, sit_=True)
    hp = V3(WX, 1.05, F + 1.95)
    if shot == "c39":
        mo = V3(WX, st["y_edge"] + 1.3, F + 0.45)
        fn = SB.sequence([(T0, SB.spline_path([V3(WX - 0.85, 0.6, F + 1.62), V3(WX - 0.78, 0.72, F + 1.6)],
                                              [mo + V3(-0.2, 0, 0.25), mo], lens=(34, 38), fstop=3.5))], T0, DUR)
    else:
        ENV["cam_free"] = True                              # 창밖(플랫폼)에서 유리 너머 우는 얼굴
        fn = SB.sequence([(T0, SB.sb_snap_ecu(hp - V3(0, 0, 0.3), (0.2, 1, 0), d0=1.6, d1=0.9, roll=(0, 6), lens=(30, 42), fstop=2.4, dz=-0.15))], T0, DUR)
elif shot in ("c45", "c46", "c47", "c48", "c49", "c50", "c51"):
    rnd = random.Random(7)
    s = ENV["seat"]
    # 승객: 의자에 앉거나 봉 잡고 서 있음
    outfits = ["잭", "레오", "친구C", "친구D", "선생님", "옛친구A", "옛친구B"]
    spots = [(-7.6, 1.05, "sit"), (-4.9, 1.05, "sit"), (-7.0, -1.05, "sit"), (-5.5, -1.05, "sit"), (-3.6, 0.35, "stand"),
             (6.0, -1.05, "sit"), (5.0, 1.05, "sit"), (1.2, -0.3, "stand"), (-1.0, 0.4, "stand")]
    for i, (x, y, kind) in enumerate(spots):
        yaw = 0 if y > 0 else 180
        ex = [sit(s["z"])] if kind == "sit" else [arm_keys(1, [(0, -170, 0), (200, -170, 0)])]
        add(f"P{i}", outfits[i % len(outfits)], (x, y, 0.0 if kind == "sit" else F), yaw if kind == "sit" else rnd.uniform(0, 360),
            emo=(("평온", 0.6),), extra=ex)
    h, tl = seat_haru(emo=((0, "놀람", 0.9), (T0 + 1.0, "의심", 0.6)) if shot == "c45" else (("놀람", 0.7),) if shot in ("c48", "c49", "c50") else (("평온", 0.6),))
    hd = V3(s["x"], s["y"], s["z"] + 1.0)
    if shot == "c45":
        fn = SB.sequence([(T0, SB.sb_snap_ecu(hd, (0, -1, 0), d0=1.8, d1=0.9, roll=(0, 5), lens=(30, 45), fstop=2.6))], T0, DUR)
    elif shot == "c46":
        fn = SB.sequence([(T0, SB.sb_sym_reveal(V3(s["x"], 0, 0), (1, 0, 0), 1.5, 9.0, 1.2 + F, 1.8 + F, 1.2 + F, lens=(16, 18), fstop=5.6))], T0, DUR)
    elif shot in ("c47", "c48", "c49", "c50"):
        h_arm = arm_keys(1, [(T0, -10, 0), (T0 + 0.6, -62, 18)])
        actors[-1][2].append(h_arm)
        if shot == "c48":
            pt = petal()
        else:
            pt = ticket("TicketB", back_text="Return trip.\nTomorrow." if shot == "c50" else None)
        held = V3(s["x"] + 0.18, s["y"] - 0.5, s["z"] + 0.62)
        if shot != "c47":
            pt.location = held
            pt.rotation_euler = (R_(-25), 0, R_(180) if shot == "c50" else 0) if shot != "c48" else (R_(-15), 0, R_(20))
            if shot == "c48":
                pt.scale = (1.6, 1.6, 1.6)
                fn = SB.sequence([(T0, SB.sb_snap_ecu(held + V3(0, 0, 0.07), (0.15, -1, 0), d0=0.7, d1=0.34, lens=(40, 50), fstop=3.2, dz=0.05, ease=SB.glide))], T0, DUR)
            else:
                fn = SB.sequence([(T0, SB.sb_snap_ecu(held, (0.15, -1, 0), d0=0.75, d1=0.36, lens=(40, 50), fstop=3.2, dz=0.18))], T0, DUR)
        else:
            hand = lambda t: h.arms[1].matrix_world @ V3(0, 0, -0.6)
            fn = SB.sequence([(T0, SB.spline_path([V3(s["x"] + 0.25, s["y"] - 1.95, s["z"] + 0.9), V3(s["x"] + 0.18, s["y"] - 1.65, s["z"] + 0.85)],
                                                  [V3(s["x"] + 0.05, s["y"] - 0.1, s["z"] + 0.6), V3(s["x"] + 0.05, s["y"] - 0.1, s["z"] + 0.55)], lens=(28, 32), fstop=3.2))], T0, DUR)
    else:
        sign_p = V3(car["x1"] - 0.1, 0, car["z1"] - 0.19)
        fn = SB.sequence([
            (T0, SB.sb_snap_ecu(sign_p, (-1, 0.12, -0.12), d0=3.4, d1=2.2, lens=(24, 30), fstop=4.0)),
            (L(61), SB.sb_snap_ecu(hd, (0, -1, 0), d0=1.6, d1=0.55, roll=(0, -8), lens=(36, 58), fstop=2.0)),
        ], T0, DUR)
        def fade(t):                                       # 마지막: 하루 얼굴에서 암전
            k = smooth(ramp(t, LE(62) + 0.2, LE(62) + 0.9))
            sc.view_settings.exposure = EXPO[0] - 8 * k
        tickers.append(fade)

if fn is None:
    raise SystemExit(f"no camera for {shot}")


# ------------------------------------------------------------------ 카메라 키 + 기록
cd = bpy.data.cameras.new("Cam")
cd.sensor_width = 36
cd.clip_start, cd.clip_end = 0.03, 30000
cam = bpy.data.objects.new("Cam", cd)
sc.collection.objects.link(cam)
sc.camera = cam
CAMREC = {}


def key_camera(fn_):
    cd.dof.use_dof = True
    prev = None
    for fr in range(f0, f1 + 1):
        u = (fr - f0) / max(1, f1 - f0)
        _apply((fr - 1) / 30.0)
        p, tgt, roll, ln, fs, fp = SB.unpack(fn_(u))
        p, tgt, fp = Vector(p), Vector(tgt), Vector(fp)
        if PLACE.startswith("car_") and not ENV.get("cam_free"):
            p.x = min(max(p.x, car["x0"] + 0.35), car["x1"] - 0.35)
            p.y = min(max(p.y, -1.25), 1.25)
            p.z = min(max(p.z, F + 0.15), car["z1"] - 0.12)
        cam.location = p
        look.aim(cam, tgt, roll)
        if prev is not None:
            cam.rotation_euler.make_compatible(prev)
        prev = cam.rotation_euler.copy()
        cd.lens = ln
        cd.dof.focus_distance = max(0.2, (fp - p).length)
        cd.dof.aperture_fstop = fs
        cam.keyframe_insert("location", frame=fr)
        cam.keyframe_insert("rotation_euler", frame=fr)
        cd.keyframe_insert("lens", frame=fr)
        cd.keyframe_insert("dof.focus_distance", frame=fr)
        cd.keyframe_insert("dof.aperture_fstop", frame=fr)
        CAMREC[fr] = (p.copy(), (tgt - p).normalized(), ln, fs)
    for ad in (cam.animation_data, cd.animation_data):
        act = ad.action if ad else None
        for fc in (act.fcurves if act is not None and hasattr(act, "fcurves") else []):
            for kp in fc.keyframe_points:
                kp.interpolation = "LINEAR"
    frs = sorted(CAMREC)
    dist = sum((CAMREC[a_][0] - CAMREC[b_][0]).length for a_, b_ in zip(frs, frs[1:]))
    rot = sum(math.degrees(CAMREC[a_][1].angle(CAMREC[b_][1], 0.0)) for a_, b_ in zip(frs, frs[1:]))
    os.makedirs(os.path.join(OUT, "camlog"), exist_ok=True)
    log = dict(shot=shot, dist_m=round(dist, 2), rot_deg=round(rot, 1), lens=[round(CAMREC[f][2], 1) for f in (frs[0], frs[len(frs) // 2], frs[-1])])
    json.dump(log, open(os.path.join(OUT, "camlog", f"{shot}.json"), "w", encoding="utf-8"), ensure_ascii=False)
    print("CAMLOG", json.dumps(log, ensure_ascii=False))


key_camera(fn)


def handler(scene, *_):
    _apply((scene.frame_current - 1 + scene.frame_subframe) / 30.0)


bpy.app.handlers.frame_change_pre.append(handler)

# ------------------------------------------------------------------ 렌더
look.preset("CYCLES", "final", samples=smp, pct=pct, motion_blur=True)
sc.render.motion_blur_shutter = 0.35
sc.render.use_persistent_data = True
sc.cycles.volume_bounces = 1
sc.cycles.volume_step_rate = 3.0
sc.cycles.volume_max_steps = 256
sc.view_settings.exposure = EXPO[0]
if ENV.get("look"):
    try:
        sc.view_settings.look = ENV["look"]
    except TypeError:
        pass
sc.frame_start, sc.frame_end = f0, f1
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
