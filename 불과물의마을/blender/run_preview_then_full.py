"""10초 미리보기(1~300프레임) → 미리보기 mp4 → 전체 렌더+인코딩 을 이어서 실행."""
import os, subprocess, sys, time
D = os.path.dirname(os.path.abspath(__file__)); A = os.path.join(D, "..", "audio")
log = open(os.path.join(D, "out", "chain.log"), "a", encoding="utf-8")
def L(m): log.write(time.strftime("%H:%M:%S ") + m + "\n"); log.flush()
os.makedirs(os.path.join(D, "out"), exist_ok=True)
L("preview start"); r = subprocess.run([sys.executable, "render_full.py", "frames", "1", "300", "--no-encode"], cwd=D); L(f"preview frames exit {r.returncode}")
r = subprocess.run(["ffmpeg", "-y", "-v", "error", "-framerate", "30", "-start_number", "1", "-i", os.path.join(D, "frames", "f%04d.png"),
                    "-i", "mix.wav", "-frames:v", "300", "-vf", "subtitles=subs.ass:fontsdir=fonts", "-c:v", "libx264", "-crf", "17", "-preset", "slow",
                    "-pix_fmt", "yuv420p", "-c:a", "aac", "-b:a", "256k", "-t", "10", "-movflags", "+faststart",
                    os.path.join(D, "..", "미리보기_10초.mp4")], cwd=A)
L(f"preview mp4 exit {r.returncode}")
L("full start"); r = subprocess.run([sys.executable, "render_full.py"], cwd=D); L(f"full exit {r.returncode}")
