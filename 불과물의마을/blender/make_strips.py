"""급접근 컷 움직임 띠: 컷마다 시작·가운데·끝 세 장을 가로로 붙인다. 시스템 파이썬 + Pillow.
먼저: blender -b town.blend --python stills.py -- stills/strips_src 40 12 u=0.03,0.5,0.97 <컷번호 ...>
사용: python make_strips.py stills/strips_src stills/strips
"""
import glob
import json
import os
import re
import sys

from PIL import Image, ImageDraw, ImageFont

D = os.path.dirname(os.path.abspath(__file__))
src, outdir = sys.argv[1], sys.argv[2]
os.makedirs(outdir, exist_ok=True)
TEXT = {e["n"]: e["text"] for e in json.load(open(os.path.join(D, "..", "audio", "timing.json"), encoding="utf-8"))}
font = ImageFont.truetype(os.path.join(D, "..", "audio", "fonts", "Jua-Regular.ttf"), 24)
W, H, TH = 360, 640, 44
groups = {}
for f in sorted(glob.glob(os.path.join(src, "s*_L*_?.png"))):
    m = re.search(r"s(\d+)_L(\d+)_(\w)", os.path.basename(f))
    groups.setdefault((int(m.group(1)), int(m.group(2))), []).append(f)
rows = []
for (sn, ln), fs in sorted(groups.items()):
    im = Image.new("RGB", (3 * W + 40, H + TH), (16, 16, 18))
    d = ImageDraw.Draw(im)
    d.text((8, 8), f"컷{sn} · {ln}번  {TEXT.get(ln, '')}", font=font, fill=(255, 220, 120))
    for i, f in enumerate(sorted(fs)):
        x = i * (W + 20)
        im.paste(Image.open(f).convert("RGB").resize((W, H), Image.LANCZOS), (x, TH))
        d.text((x + 8, TH + 8), ["시작", "가운데", "끝"][i], font=font, fill=(255, 255, 255))
        if i < 2:
            d.polygon([(x + W + 3, TH + H // 2 - 12), (x + W + 17, TH + H // 2), (x + W + 3, TH + H // 2 + 12)], fill=(255, 200, 80))
    p = os.path.join(outdir, f"strip_s{sn:02d}_L{ln:02d}.png")
    im.save(p)
    rows.append(p)
    print(p)
# 전부 한 장으로 (두 장으로 나눔)
for k in range(0, len(rows), 5):
    ims = [Image.open(p) for p in rows[k:k + 5]]
    big = Image.new("RGB", (ims[0].width, sum(i.height for i in ims)), (16, 16, 18))
    y = 0
    for i in ims:
        big.paste(i, (0, y))
        y += i.height
    p = os.path.join(outdir, f"strips_all_{k // 5 + 1}.png")
    big.save(p)
    print(p)
