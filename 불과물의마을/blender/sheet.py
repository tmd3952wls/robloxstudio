"""정지 화면 모음 (contact sheet) 만들기 — 수명을 파는 시장 sheet.py 를 고쳐 씀. 시스템 파이썬 + Pillow.
사용: python sheet.py <그림 폴더> <출력 이름 앞부분> [한 장에 몇 컷=24] [열=8] [패턴=s*.png]
칸마다: 컷 번호 · 대사 번호 · 한국어 대사
"""
import glob
import json
import os
import re
import sys

from PIL import Image, ImageDraw, ImageFont

D = os.path.dirname(os.path.abspath(__file__))
src, out = sys.argv[1], sys.argv[2]
per = int(sys.argv[3]) if len(sys.argv) > 3 else 24
c = int(sys.argv[4]) if len(sys.argv) > 4 else 8
pat = sys.argv[5] if len(sys.argv) > 5 else "s*.png"
TEXT = {e["n"]: e["text"] for e in json.load(open(os.path.join(D, "..", "audio", "timing.json"), encoding="utf-8"))}
fs = sorted(glob.glob(os.path.join(src, pat)))
font = ImageFont.truetype(os.path.join(D, "..", "audio", "fonts", "Jua-Regular.ttf"), 22)
fsm = ImageFont.truetype(os.path.join(D, "..", "audio", "fonts", "Jua-Regular.ttf"), 18)
W, H, TH = 270, 480, 58
for k in range(0, len(fs), per):
    ch = fs[k:k + per]
    r = (len(ch) + c - 1) // c
    sh = Image.new("RGB", (c * W, r * (H + TH)), (16, 16, 18))
    d = ImageDraw.Draw(sh)
    for i, f in enumerate(ch):
        im = Image.open(f).convert("RGB").resize((W, H), Image.LANCZOS)
        x, y = (i % c) * W, (i // c) * (H + TH)
        sh.paste(im, (x, y + TH))
        m = re.search(r"s(\d+)_L(\d+)(_\w)?", os.path.basename(f))
        sn, ln = int(m.group(1)), int(m.group(2))
        tag = f"컷{sn} · {ln}번" + (f" {m.group(3)[1:]}" if m.group(3) else "")
        d.text((x + 6, y + 3), tag, font=font, fill=(255, 220, 120))
        t = TEXT.get(ln, "")
        if len(t) > 15:
            t = t[:15] + "…"
        d.text((x + 6, y + 31), t, font=fsm, fill=(235, 235, 235))
        d.rectangle([x, y, x + W - 1, y + H + TH - 1], outline=(60, 60, 64))
    name = f"{out}_{k // per + 1}.png"
    sh.save(name)
    print(name)
