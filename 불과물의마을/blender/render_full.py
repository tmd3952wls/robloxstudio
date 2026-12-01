"""최종 전체 렌더 — EEVEE, 1080x1920 30fps -> blender/frames/fNNNN.png -> 불과물의마을_HQ.mp4 (음성 ../audio/mix.wav, 자막 ../audio/subs.ass).
메모리 누적을 막으려고 200프레임마다 Blender 를 새로 띄우고, 이미 있는 프레임은 건너뛴다(중단돼도 다시 실행하면 이어서).
사용: python render_full.py [폴더=frames] [시작 프레임=1] [끝 프레임=전체] [--samples=N (기본 128: 물 사람 노이즈 없음)] [--no-encode]
예) 10초 미리보기: python render_full.py frames 1 300 --no-encode
"""
import os
import subprocess
import sys
import time

D = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(D)
BL = r"C:\Program Files\Blender Foundation\Blender 5.3\blender.exe"
sys.path.insert(0, D)
import shots as SH  # noqa: E402
POS = [a for a in sys.argv[1:] if not a.startswith("--")]
N, CH = int(round(SH.TOTAL * 30)), 200
SMP = int(next((a.split("=")[1] for a in sys.argv if a.startswith("--samples=")), 128))
FOLDER = POS[0] if len(POS) > 0 else "frames"
F_FROM = int(POS[1]) if len(POS) > 1 else 1
F_TO = int(POS[2]) if len(POS) > 2 else None
NO_ENC = "--no-encode" in sys.argv
OUT = os.path.join(D, FOLDER)
LOG = os.path.join(D, "out", "render_full.log")
os.makedirs(OUT, exist_ok=True)
os.makedirs(os.path.join(D, "out"), exist_ok=True)


def log(msg):
    line = time.strftime("%H:%M:%S ") + msg
    print(line, flush=True)
    with open(LOG, "a", encoding="utf-8") as fh:
        fh.write(line + "\n")


def done(f):
    p = os.path.join(OUT, f"f{f:04d}.png")
    return os.path.exists(p) and os.path.getsize(p) > 100000


env = dict(os.environ, HQ_SKIP_EXISTING="1")
t0 = time.time()
if F_TO:
    N = F_TO
for f0 in range(F_FROM, N + 1, CH):
    f1 = min(f0 + CH - 1, N)
    for attempt in range(3):
        if all(done(f) for f in range(f0, f1 + 1)):
            break
        log(f"chunk {f0}-{f1} start (try {attempt + 1})")
        with open(os.path.join(D, "out", f"render_{f0:04d}.log"), "w", encoding="utf-8", errors="replace") as lf:
            r = subprocess.run([BL, "-b", os.path.join(D, "town.blend"), "--python", os.path.join(D, "anim.py"), "--",
                                FOLDER, "100", str(SMP), str(f0), str(f1)], stdout=lf, stderr=subprocess.STDOUT, env=env)
        n_ok = sum(done(f) for f in range(F_FROM, N + 1))
        el = time.time() - t0
        log(f"chunk {f0}-{f1} exit {r.returncode}; total {n_ok}/{N}; elapsed {el / 3600:.2f} h")
    if not all(done(f) for f in range(f0, f1 + 1)):
        log(f"chunk {f0}-{f1} FAILED after 3 tries")
        sys.exit(1)

if NO_ENC:
    log("frames done (no encode)")
    sys.exit(0)
log("all frames done; encoding")
mp4 = os.path.join(ROOT, "불과물의마을_HQ.mp4")
au = os.path.join(ROOT, "audio")
for need in ("mix.wav", "subs.ass"):
    if not os.path.exists(os.path.join(au, need)):
        log(f"missing ../audio/{need} -> frames are done, encode skipped (make it, then re-run: frames are kept)")
        sys.exit(2)
cmd = ["ffmpeg", "-y", "-loglevel", "error", "-framerate", "30", "-i", os.path.join(OUT, "f%04d.png"),
       "-i", "mix.wav", "-vf", "ass=subs.ass:fontsdir=fonts", "-c:v", "libx264", "-preset", "slow", "-crf", "16",
       "-profile:v", "high", "-pix_fmt", "yuv420p", "-movflags", "+faststart", "-c:a", "aac", "-b:a", "192k", "-shortest", mp4]
r = subprocess.run(cmd, cwd=au)
log(f"encode exit {r.returncode} -> {mp4}")
