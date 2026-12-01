"""10초 미리보기: 1~299 프레임 렌더(없으면) 후 오디오·자막 넣어 인코딩 -> out/미리보기_10초.mp4"""
import os
import subprocess
import sys

D = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, D)
import shotlist as SL

names = [n for n, f0, f1, e in SL.shots() if f0 <= 300]
subprocess.run([sys.executable, os.path.join(D, "film_runner.py"), "frames", "100", "64"] + names, cwd=D)
A = os.path.join(D, "..", "audio")
F = os.path.join(D, "..", "out", "film", "frames", "f%04d.png")
dst = os.path.join(D, "..", "out", "미리보기_10초.mp4")
r = subprocess.run(["ffmpeg", "-y", "-v", "error", "-framerate", "30", "-start_number", "1", "-i", F, "-i", "mix.wav", "-frames:v", "300",
                    "-vf", "subtitles=subs.ass:fontsdir=fonts,format=yuv420p", "-c:v", "libx264", "-crf", "17", "-preset", "slow",
                    "-c:a", "aac", "-b:a", "256k", "-t", "10", "-movflags", "+faststart", dst], cwd=A)
open(os.path.join(D, "..", "out", "preview.log"), "a", encoding="utf-8").write(f"encode exit {r.returncode}\n")
