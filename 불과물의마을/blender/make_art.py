"""불과 물의 마을 — 그림 텍스처 만들기 (시스템 파이썬 + Pillow, 블렌더 필요 없음).
만드는 것
  art/mural.png       다리 밑 벽화 (세로 6.6 x 가로 8 스터드 판에 붙음)
  art/frame_fire.png  하루 방 액자: 흐릿한 주황 실루엣 (아빠)
  art/frame_water.png 하루 방 액자: 흐릿한 파랑 실루엣 (엄마)
사용: python make_art.py
벽화 좌표: 판 왼쪽 = 로블록스 z +4, 오른쪽 = z -4 (강 쪽 +x 에서 볼 때), 위 = y -1.0, 아래 = y -7.6
"""
import math
import os
import random

import numpy as np
from PIL import Image, ImageDraw, ImageFilter

D = os.path.dirname(os.path.abspath(__file__))
OUT = os.path.join(D, "art")
os.makedirs(OUT, exist_ok=True)

# 벽화 판 (로블록스 좌표)
MZ0, MZ1 = 4.0, -4.0          # 왼쪽, 오른쪽
MY0, MY1 = -1.0, -7.6         # 위, 아래
PX = 150                      # 1 스터드 = 150 픽셀
W, H = int(abs(MZ1 - MZ0) * PX), int(abs(MY1 - MY0) * PX)


def P(z, y):
    return ((MZ0 - z) * PX, (MY0 - y) * PX)


def R(z0, y0, z1, y1):
    a, b = P(z0, y0), P(z1, y1)
    return [min(a[0], b[0]), min(a[1], b[1]), max(a[0], b[0]), max(a[1], b[1])]


rnd = random.Random(7)


def noise(w, h, scale, seed):
    r = np.random.default_rng(seed)
    small = r.random((max(2, h // scale), max(2, w // scale)))
    im = Image.fromarray((small * 255).astype(np.uint8)).resize((w, h), Image.BICUBIC)
    return np.asarray(im).astype(np.float32) / 255.0


# ------------------------------------------------------------------ 바탕: 오래된 돌
base = np.array([184, 169, 142], np.float32)
n = 0.55 * noise(W, H, 90, 1) + 0.3 * noise(W, H, 25, 2) + 0.15 * noise(W, H, 6, 3)
stone = base[None, None, :] * (0.78 + 0.32 * n[..., None])
img = Image.fromarray(np.clip(stone, 0, 255).astype(np.uint8), "RGB")
paint = Image.new("RGBA", (W, H), (0, 0, 0, 0))
d = ImageDraw.Draw(paint)
INK = (58, 40, 30, 255)
OL = 5


def box(z0, y0, z1, y1, fill, outline=INK, width=OL):
    d.rectangle(R(z0, y0, z1, y1), fill=fill, outline=outline, width=width)


def circle(z, y, r, fill, outline=INK, width=OL):
    cx, cy = P(z, y)
    d.ellipse([cx - r * PX, cy - r * PX, cx + r * PX, cy + r * PX], fill=fill, outline=outline, width=width)


def poly(pts, fill, outline=INK, width=OL):
    d.polygon([P(z, y) for z, y in pts], fill=fill, outline=outline, width=width)


def flame(z, y, s=1.0):
    poly([(z - 0.22 * s, y), (z - 0.12 * s, y + 0.3 * s), (z, y + 0.55 * s), (z + 0.1 * s, y + 0.32 * s), (z + 0.22 * s, y)],
         (238, 120, 40, 255), (120, 40, 20, 255), 3)
    poly([(z - 0.1 * s, y), (z, y + 0.28 * s), (z + 0.1 * s, y)], (255, 210, 90, 255), None, 0)


def drop(z, y, s=1.0):
    poly([(z - 0.17 * s, y), (z, y + 0.42 * s), (z + 0.17 * s, y)], (120, 200, 240, 255), (30, 70, 120, 255), 3)
    circle(z, y, 0.17 * s, (120, 200, 240, 255), (30, 70, 120, 255), 3)


# 테두리 (그림 칸)
box(3.8, -1.15, -3.8, -7.45, None, (92, 62, 40, 255), 9)

# 구름 (맨 위)
for z, y, r in ((-1.5, -1.95, 0.45), (-0.7, -1.7, 0.62), (0.25, -1.62, 0.7), (1.15, -1.78, 0.55), (1.85, -2.0, 0.4),
                (-0.2, -2.15, 0.5), (0.8, -2.15, 0.48)):
    circle(z, y, r, (236, 236, 232, 255), (90, 90, 96, 255), 4)
for z, y, r in ((-0.7, -1.7, 0.5), (0.25, -1.62, 0.58), (1.15, -1.78, 0.43)):
    circle(z, y, r, (250, 250, 246, 255), None, 0)

# 비 (구름 -> 양쪽 마을)
for i in range(9):
    z = 1.5 + i * 0.27
    for k in range(4):
        y = -2.45 - k * 0.32 - (i % 2) * 0.12
        d.line([P(z, y), P(z + 0.12, y - 0.2)], fill=(70, 130, 200, 255), width=5)
for i in range(9):
    z = -1.5 - i * 0.27
    for k in range(4):
        y = -2.45 - k * 0.32 - (i % 2) * 0.12
        d.line([P(z, y), P(z - 0.12, y - 0.2)], fill=(70, 130, 200, 255), width=5)

# 김 기둥 (맞잡은 손 -> 구름)
for k in range(26):
    y = -3.95 + k * 0.075
    w = 0.12 + 0.012 * k
    z = 0.09 * math.sin(k * 0.7)
    cx, cy = P(z, y)
    d.ellipse([cx - w * PX, cy - 0.09 * PX, cx + w * PX, cy + 0.09 * PX], fill=(245, 245, 240, 215))

# 불 마을 (왼쪽): 검은 돌집 + 잔잔한 불꽃
for z, y, h in ((3.55, -5.0, 0.9), (3.0, -5.0, 1.15), (2.45, -5.0, 0.8)):
    box(z + 0.24, y + h, z - 0.24, y, (60, 48, 46, 255))
    poly([(z + 0.32, y + h), (z, y + h + 0.32), (z - 0.32, y + h)], (120, 40, 28, 255))
    box(z + 0.06, y + h + 0.42, z - 0.08, y + h + 0.1, (40, 32, 30, 255), INK, 3)
    flame(z - 0.01, y + h + 0.42, 0.55)
    box(z + 0.1, y + h * 0.55, z - 0.1, y + h * 0.35, (240, 150, 60, 255), INK, 3)
# 물 마을 (오른쪽): 기둥 위 집 + 지붕 폭포
for z, y, h in ((-2.45, -5.0, 0.85), (-3.0, -5.0, 1.05), (-3.55, -5.0, 0.8)):
    for zz in (z + 0.18, z - 0.18):
        box(zz + 0.03, y + 0.3, zz - 0.03, y, (110, 82, 54, 255), INK, 2)
    box(z + 0.24, y + 0.3 + h * 0.8, z - 0.24, y + 0.3, (226, 236, 240, 255))
    poly([(z + 0.32, y + 0.3 + h * 0.8), (z, y + 0.3 + h * 0.8 + 0.3), (z - 0.32, y + 0.3 + h * 0.8)], (47, 143, 154, 255))
    d.line([P(z - 0.32, y + 0.3 + h * 0.8), P(z - 0.34, y + 0.05)], fill=(170, 220, 250, 255), width=7)
    box(z + 0.09, y + 0.3 + h * 0.5, z - 0.09, y + 0.3 + h * 0.3, (150, 215, 255, 255), INK, 3)

# 강 (다리 아래, 차오르는 물결)
box(3.8, -5.15, -3.8, -6.05, (70, 140, 200, 255), None, 0)
for k in range(3):
    y = -5.3 - k * 0.25
    pts = [P(3.8 - i * 0.2, y + 0.05 * math.sin(i * 1.4 + k)) for i in range(39)]
    d.line(pts, fill=(200, 235, 255, 255), width=5)
for z in (-3.4, 3.4):     # 물이 오르는 화살표
    poly([(z - 0.15, -5.75), (z, -5.45), (z + 0.15, -5.75)], (230, 245, 255, 255), (30, 70, 120, 255), 3)

# 돌다리 (아치)
poly([(2.7, -4.95), (-2.7, -4.95), (-2.7, -5.15), (-2.1, -5.15), (-1.6, -5.65), (1.6, -5.65), (2.1, -5.15), (2.7, -5.15)],
     (150, 144, 132, 255))
box(2.7, -4.8, -2.7, -4.98, (138, 132, 120, 255))
for z in (-2.4, -1.6, -0.8, 0.0, 0.8, 1.6, 2.4):
    box(z + 0.04, -4.55, z - 0.04, -4.8, (122, 116, 104, 255), INK, 2)
d.line([P(2.7, -4.55), P(-2.7, -4.55)], fill=INK, width=6)


# 두 사람 (불 = 왼쪽, 물 = 오른쪽) 블록 몸
def person(zc, face_dir, body, skin, dark, kind):
    y0 = -4.8
    box(zc + 0.26, y0 + 0.62, zc + 0.02, y0, dark)            # 다리
    box(zc - 0.02, y0 + 0.62, zc - 0.26, y0, dark)
    box(zc + 0.32, y0 + 1.32, zc - 0.32, y0 + 0.6, body)       # 몸
    box(zc + 0.24, y0 + 1.82, zc - 0.24, y0 + 1.34, skin)      # 머리
    ez = zc + face_dir * 0.1
    circle(ez + 0.06, y0 + 1.62, 0.035, INK, None, 0)
    circle(ez - 0.06, y0 + 1.62, 0.035, INK, None, 0)
    d.arc([P(ez + 0.08, y0 + 1.55)[0] - 1, P(ez, y0 + 1.55)[1] - 4, P(ez - 0.08, y0 + 1.47)[0] + 1, P(ez, y0 + 1.47)[1]],
          10, 170, fill=INK, width=3)
    # 바깥 팔 (아래로)
    zo = zc - face_dir * 0.42
    box(zo + 0.1, y0 + 1.3, zo - 0.1, y0 + 0.72, skin)
    if kind == "fire":
        flame(zc, y0 + 1.82, 0.75)
    else:
        drop(zc, y0 + 1.98, 0.75)


person(0.85, -1, (190, 70, 40, 255), (255, 160, 70, 255), (90, 40, 30, 255), "fire")
person(-0.85, 1, (90, 160, 220, 200), (170, 225, 250, 220), (60, 110, 170, 220), "water")
# 안쪽 팔: 가운데서 맞잡은 손
poly([(0.5, -3.55), (0.06, -3.82), (0.06, -4.0), (0.5, -3.75)], (255, 160, 70, 255))
poly([(-0.5, -3.55), (-0.06, -3.82), (-0.06, -4.0), (-0.5, -3.75)], (170, 225, 250, 255))
circle(0.0, -3.9, 0.13, (255, 246, 220, 255), INK, 3)
for a in range(8):      # 손에서 퍼지는 빛
    t = a * math.pi / 4
    d.line([P(0.18 * math.cos(t), -3.9 + 0.18 * math.sin(t)), P(0.3 * math.cos(t), -3.9 + 0.3 * math.sin(t))],
           fill=(255, 236, 170, 255), width=4)

# 맨 아래: 하얀 아기, 노란 신발
bz, by = 0.0, -7.25
box(bz + 0.2, by + 0.14, bz + 0.03, by, (245, 196, 40, 255), INK, 3)     # 신발
box(bz - 0.03, by + 0.14, bz - 0.2, by, (245, 196, 40, 255), INK, 3)
box(bz + 0.17, by + 0.42, bz + 0.03, by + 0.14, (250, 250, 250, 255), INK, 3)
box(bz - 0.03, by + 0.42, bz - 0.17, by + 0.14, (250, 250, 250, 255), INK, 3)
box(bz + 0.25, by + 0.8, bz - 0.25, by + 0.4, (250, 250, 250, 255), INK, 3)
box(bz + 0.2, by + 1.18, bz - 0.2, by + 0.8, (252, 252, 252, 255), INK, 3)
circle(bz + 0.07, by + 1.0, 0.03, INK, None, 0)
circle(bz - 0.07, by + 1.0, 0.03, INK, None, 0)
d.arc([P(bz + 0.07, by + 0.95)[0], P(bz, by + 0.95)[1] - 3, P(bz - 0.07, by + 0.88)[0], P(bz, by + 0.88)[1]], 10, 170, fill=INK, width=3)
for a in range(10):     # 아기 둘레 작은 빛줄기
    t = a * math.pi / 5
    d.line([P(bz + 0.42 * math.cos(t), by + 0.6 + 0.62 * math.sin(t)), P(bz + 0.52 * math.cos(t), by + 0.6 + 0.76 * math.sin(t))],
           fill=(240, 220, 150, 255), width=4)

# 바래기: 물감이 군데군데 벗겨짐 + 돌결이 비침
pa = np.asarray(paint).astype(np.float32)
fade = 0.62 + 0.38 * noise(W, H, 40, 9)
chip = noise(W, H, 12, 10) > 0.9
pa[..., 3] *= fade
pa[..., 3][chip] *= 0.5
rgb = np.asarray(img).astype(np.float32)
a = pa[..., 3:4] / 255.0
tone = (0.82 + 0.25 * n[..., None])
out = rgb * (1 - a) + pa[..., :3] * tone * a
# 금 (가는 균열)
im = Image.fromarray(np.clip(out, 0, 255).astype(np.uint8), "RGB")
dd = ImageDraw.Draw(im)
for _ in range(14):
    x, y = rnd.uniform(0, W), rnd.uniform(0, H)
    pts = [(x, y)]
    for _ in range(rnd.randint(4, 9)):
        x += rnd.uniform(-40, 40)
        y += rnd.uniform(-40, 40)
        pts.append((x, y))
    dd.line(pts, fill=(96, 84, 68), width=2)
im = im.filter(ImageFilter.GaussianBlur(0.8))
im.save(os.path.join(OUT, "mural.png"))
print("mural", im.size)


# ------------------------------------------------------------------ 액자 속 흐릿한 실루엣
def frame_pic(fname, bg, col):
    w, h = 360, 460
    im = Image.new("RGB", (w, h), bg)
    dr = ImageDraw.Draw(im)
    dr.rectangle([130, 90, 230, 190], fill=col)          # 머리
    dr.rectangle([105, 200, 255, 340], fill=col)         # 몸
    dr.rectangle([60, 205, 100, 320], fill=col)
    dr.rectangle([260, 205, 300, 320], fill=col)
    dr.rectangle([120, 345, 175, 460], fill=col)
    dr.rectangle([185, 345, 240, 460], fill=col)
    im = im.filter(ImageFilter.GaussianBlur(26))
    nn = noise(w, h, 8, hash(fname) % 100)
    arr = np.asarray(im).astype(np.float32) * (0.9 + 0.15 * nn[..., None])
    Image.fromarray(np.clip(arr, 0, 255).astype(np.uint8)).save(os.path.join(OUT, fname))


frame_pic("frame_fire.png", (196, 178, 150), (236, 120, 50))
frame_pic("frame_water.png", (186, 180, 168), (80, 150, 220))
print("frames ok")
