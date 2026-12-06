"""컷별 시작·중간·끝 3프레임 비교 시트 (2026-12-03 SensBlox 검수 규칙)
python sheet3.py <pct> <samples> c01 c14 ...  -> out/sheet3/<컷>_f0/fm/f1.png 렌더 + out/sheet3/sheet_<컷...>.png
각 컷 줄: 시작·중간·끝 이미지 + 카메라 이동 거리(m)·회전(도)·렌즈·조리개·정지 프레임 수·가림 검사 결과"""
import json
import os
import subprocess
import sys
from concurrent.futures import ThreadPoolExecutor

from PIL import Image, ImageDraw, ImageFont

D = os.path.dirname(os.path.abspath(__file__))
OUT = os.path.join(D, "..", "out")
SH = os.path.join(OUT, "sheet3")
BL = r"C:\Program Files\Blender Foundation\Blender 5.3\blender.exe"
sys.path.insert(0, D)
import shots as S  # noqa: E402

pct, smp = sys.argv[1], sys.argv[2]
cuts = sys.argv[3:]
os.makedirs(SH, exist_ok=True)


def frames_of(c):
    g = S.get(c)
    return [g["f0"], (g["f0"] + g["f1"]) // 2, g["f1"]]


def run(job):
    c, f = job
    env = dict(os.environ, STILL_F=str(f), STILL_DIR=SH)
    with open(os.path.join(SH, f"{c}_{f}.log"), "w", encoding="utf-8") as lg:
        subprocess.run([BL, "-b", "--factory-startup", "--python", os.path.join(D, "glasses_scene.py"), "--", c, "still", pct, smp],
                       stdout=lg, stderr=subprocess.STDOUT, env=env)
    return c, f


jobs = [] if os.environ.get("SHEET_ONLY") else [(c, f) for c in cuts for f in frames_of(c)]   # SHEET_ONLY=1 이면 이미 있는 이미지로 시트만
with ThreadPoolExecutor(int(os.environ.get("PAR", "1"))) as ex:
    for c, f in ex.map(run, jobs):
        print("done", c, f, flush=True)

W, H = 300, 533
try:
    font = ImageFont.truetype("C:/Windows/Fonts/malgun.ttf", 17)
except Exception:
    font = ImageFont.load_default()
rows = []
for c in cuts:
    fr = frames_of(c)
    log = json.load(open(os.path.join(OUT, "camlog", f"{c}.json"), encoding="utf-8")) if os.path.exists(os.path.join(OUT, "camlog", f"{c}.json")) else {}
    cov = json.load(open(os.path.join(OUT, "cover", f"{c}.json"), encoding="utf-8")) if os.path.exists(os.path.join(OUT, "cover", f"{c}.json")) else {}
    row = Image.new("RGB", (W * 3 + 330, H), (20, 20, 24))
    for i, f in enumerate(fr):
        pth = os.path.join(SH, f"{c}_{f}.png")
        if os.path.exists(pth):
            row.paste(Image.open(pth).convert("RGB").resize((W, H)), (i * W, 0))
        ImageDraw.Draw(row).text((i * W + 6, 6), f"{c} {['시작', '중간', '끝'][i]} f{f}", fill=(255, 230, 0), font=font)
    dr = ImageDraw.Draw(row)
    txt = [c, f"이동 {log.get('dist_m', '?')} m", f"회전 {log.get('rot_deg', '?')}°", f"렌즈 {log.get('lens', '?')}",
           f"조리개 {log.get('fstop', '?')}", f"정지 프레임 {log.get('still_frames', '?')}",
           f"가림 {'OK' if cov.get('ok') else ('불량' if cov else '?')}"]
    for r in cov.get("res", []):
        if r[1]["block"]:
            txt.append(f" f{r[0]} 가림 {list(r[1]['block'])[:2]}")
        if r[1]["fg"]:
            txt.append(f" f{r[0]} 전경 {list(r[1]['fg'])[:2]}")
    for k, line in enumerate(txt):
        dr.text((W * 3 + 10, 10 + k * 24), line, fill=(235, 235, 235), font=font)
    rows.append(row)
sheet = Image.new("RGB", (W * 3 + 330, H * len(rows)), (0, 0, 0))
for i, r in enumerate(rows):
    sheet.paste(r, (0, i * H))
out = os.path.join(SH, f"sheet_{'_'.join(cuts)}.png")
sheet.save(out)
print("SHEET", out)
