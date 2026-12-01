"""배우 만들기 (하루·메리·친구들) + 감정 타임라인 연결."""
import math

import bpy
from mathutils import Vector

import mary_world as W
from mary_world import RC
import anim as AN


def make(name, outfit, loc, yaw, scale=1.0, emo=(("평온", 0.8),), T0=0.0):
    if outfit == "메리유령":
        W.stained_dress("메리유령_suit")          # 같은 이름 재질을 먼저 만들어 두면 RC.plastic 이 그걸 씀
    ch = RC.Char(name, outfit, loc, yaw, scale=scale)
    tl = AN.Timeline(RC.OUTFITS[outfit]["style"], seed=abs(hash(name)) % 997)
    for e in emo:
        if len(e) == 2:
            tl.key(0.0, e[0], e[1])
        else:
            tl.key(e[0], e[1], e[2])
    deco(ch, outfit)
    if outfit == "실루엣":                        # 실루엣은 얼굴(눈·입)도 안 보이게
        ch.face.ob.hide_render = True
    return ch, tl


def strawberry_bits(ch):
    """드레스 앞의 딸기 조각·생크림 덩어리 (가까이서 보면 피가 아니라 케이크라는 걸 알 수 있게)"""
    import mary_world as W_
    from mary_world import MS as MS_
    s = W_.S
    straw = W_.M("StrawBit", (200, 24, 40), 0.25, coat=0.6)
    seed = W_.M("StrawSeed", (250, 220, 120), 0.4)
    cream = W_.M("CreamBit", (252, 240, 236), 0.3, coat=0.4)
    mb = MS_.MB()
    for (x, z, r) in ((-0.35, 1.2, 0.16), (0.3, 0.75, 0.13), (0.05, 1.55, 0.11), (-0.15, 0.45, 0.12)):
        mb.box("st", (x * s, -0.5 * s - 0.03, z * s), (r * s * 1.6, 0.05, r * s * 1.9), MS_.roty(0.4))
        mb.box("se", (x * s, -0.5 * s - 0.056, z * s + 0.01), (0.008, 0.004, 0.008))
    for (x, z) in ((-0.1, 1.05), (0.4, 1.35), (-0.45, 0.7), (0.2, 0.3)):
        mb.box("cr", (x * s, -0.5 * s - 0.02, z * s), (0.07, 0.04, 0.05))
    ob = mb.build(f"{ch.name}_bits", {"st": straw, "se": seed, "cr": cream}, ch.col, bevel=0.006)
    ob.parent = ch.hip
    return ob


def deco(ch, outfit):
    if outfit == "메리유령":
        strawberry_bits(ch)
    if outfit in ("메리유령", "메리"):
        W.hair_long(ch, (24, 20, 22), length=1.0 if outfit == "메리유령" else 0.75)
        W.skirt(ch, outfit, flare=1.3, z_bottom=0.6)
        if outfit == "메리":
            W.ribbon(ch)
    elif outfit == "옛친구C":
        W.hair_long(ch, (120, 80, 40), length=0.6, name="OldHairC")
        W.skirt(ch, outfit, flare=1.25, z_bottom=0.6)
    elif outfit == "잭":
        W.short_hair(ch, (120, 70, 36))
        W.party_hat(ch)
    elif outfit == "레오":
        W.short_hair(ch, (26, 20, 18))
        W.glasses(ch)
    elif outfit == "친구C":
        W.short_hair(ch, (200, 150, 60))
    elif outfit == "친구D":
        W.short_hair(ch, (20, 16, 14))
    elif outfit in ("옛친구A", "옛친구B"):
        W.cap(ch, (90, 70, 52) if outfit == "옛친구A" else (60, 60, 70))
    elif outfit == "선생님":
        W.short_hair(ch, (90, 60, 40))
        W.glasses(ch)
