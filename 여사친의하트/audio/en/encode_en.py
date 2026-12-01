"""[영어판] 최종 인코딩: 렌더 프레임을 영어(호흡 없음) 길이에 맞춰 골라(retime_map) + en/mix.wav + en/subs.ass + 회상 색바램.
사용: encode_en.py [초]   (초를 주면 앞부분만 미리보기: out/미리보기_영어.mp4)
결과: out/여사친의하트_영어.mp4 (있으면 _1, _2 … 새 이름, 덮어쓰지 않음)
"""
import json
import os
import subprocess
import sys
import time

E = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, E)
import retime_map as RM  # noqa: E402

SL = RM.SL
OUT = os.path.join(E, "..", "..", "out")
F = os.path.join(OUT, "film", "frames")
secs = float(sys.argv[1]) if len(sys.argv) > 1 else None
nfr = int(round(RM.TOTAL_EN * 30)) if secs is None else int(secs * 30)
# 프레임 목록
lines = ["ffconcat version 1.0"]
for j in range(nfr):
    f = min(RM.LAST, max(1, int(round(RM.e2k(j / 30) * 30)) + 1))
    p = os.path.join(F, f"f{f:04d}.png")
    assert os.path.exists(p), p
    lines += [f"file '{p.replace(os.sep, '/')}'", "duration 0.0333333"]
lines.append(lines[-2])
lst = os.path.join(E, "_frames.ffconcat")
open(lst, "w", encoding="utf-8").write("\n".join(lines) + "\n")
# 회상 구간: 영어 timing 의 해당 줄 시작 시각
T = {e["n"]: e for e in json.load(open(os.path.join(E, "timing.json"), encoding="utf-8"))}
fb = [(round(RM.k2e(a), 3), round(RM.k2e(b), 3)) for a, b in SL.flashback_ranges()]
en = "+".join(f"between(t,{a},{b})" for a, b in fb)
vf = (f"eq=saturation=0.45:enable='{en}',colorbalance=rs=0.08:gs=0.03:bs=-0.08:enable='{en}',"
      "subtitles=subs.ass:fontsdir=../fonts,format=yuv420p")
if secs is None:
    dst = os.path.join(OUT, "여사친의하트_영어.mp4")
    k = 1
    while os.path.exists(dst):
        dst = os.path.join(OUT, f"여사친의하트_영어_{k}.mp4")
        k += 1
else:
    dst = os.path.join(OUT, "미리보기_영어.mp4")
log = open(os.path.join(E, "encode_en.log"), "a", encoding="utf-8")
log.write(time.strftime("%m-%d %H:%M:%S ") + f"start {nfr} frames -> {dst}\n{vf}\n")
log.flush()
t0 = time.time()
cmd = ["ffmpeg", "-y", "-v", "error", "-f", "concat", "-safe", "0", "-i", lst, "-i", "mix.wav", "-frames:v", str(nfr), "-r", "30",
       "-vf", vf, "-c:v", "libx264", "-crf", "17", "-preset", "slow", "-c:a", "aac", "-b:a", "256k", "-movflags", "+faststart"]
if secs is not None:
    cmd += ["-t", str(secs)]
r = subprocess.run(cmd + [dst], cwd=E, stdout=log, stderr=subprocess.STDOUT)
log.write(time.strftime("%m-%d %H:%M:%S ") + f"end exit {r.returncode} {time.time() - t0:.0f}s\n")
log.close()
print("exit", r.returncode, dst)
