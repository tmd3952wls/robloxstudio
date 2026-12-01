"""목소리 + 배경음(바탕화면 haru.mp4 소리) + 효과음(earshot 사운드 뱅크) 믹스.
사용: <earshot venv>/python make_mix.py
출력: sfx/*.wav, mix.wav (-14 LUFS), sfx_placed.json
"""
import json
import os
import subprocess
import sys

import numpy as np
import soundfile as sf

D = os.path.dirname(os.path.abspath(__file__))
SR = 48000
BGM_SRC = os.path.join(os.path.expanduser("~"), "Desktop", "haru.mp4")
TL = {e["n"]: e["start"] for e in json.load(open(os.path.join(D, "timing.json"), encoding="utf-8"))}
TOTAL = TIMING_TOTAL = (lambda t: t[-1]["start"] + t[-1]["dur"] + 0.25)(json.load(open(os.path.join(D, "timing.json"), encoding="utf-8")))
NFR = int(-(-TOTAL * 30 // 1))
TOTAL = NFR / 30.0


def L(n, dt=0.0):
    return TL[n] + dt


# (시각(초), 소리 id, 옵션, dB, 정렬)
CUES = [
    (L(1, 0.9), "whoosh_big/gust", {}, -16, "peak"),          # 구름 위에서 강으로 다이브
    (L(2, 0.3), "swish/soft", {}, -19, "peak"),
    (L(3, 0.2), "swish/bright", {}, -20, "peak"),
    (L(4, 0.3), "swish/cane", {}, -20, "peak"),
    (L(5, 0.4), "whoosh_fast/tight", {}, -18, "peak"),        # 불 골목으로
    (L(7, 0.4), "whoosh_big/swell", {}, -17, "peak"),         # 폭포 뚫기
    (L(7, 0.9), "drip/plink", {}, -20, "onset"),
    (L(8, 0.2), "drip/tiny", {}, -21, "onset"), (L(8, 0.7), "drip/tiny", {}, -22, "onset"),
    (L(10, 0.05), "cut_hit/punch", {}, -15, "onset"),         # 절대
    (L(12, 0.3), "downlifter/air_fall", {}, -18, "peak"),     # 김
    (L(15, 0.4), "whoosh_fast/heavy", {}, -17, "peak"),       # 하루에게 급접근
    (L(20, 0.1), "mallet/celesta", {}, -16, "onset"),
    (L(20, 0.5), "whoosh_big/jet", {}, -19, "peak"),
    (L(23, 0.3), "ui_pop/fall", {}, -18, "onset"),
    (L(26, 0.0), "reverse_swell/dark", {}, -18, "peak"),
    (L(29, 0.2), "cut_hit/sub", {}, -14, "onset"),            # 비가 멈췄어
    (L(32, 0.3), "downlifter/sub_sink", {}, -18, "onset"),
    (L(33, 0.2), "whoosh_fast/reverse", {}, -18, "peak"),
    (L(35, 0.0), "riser/rush", {}, -19, "peak"),
    (L(38, 0.1), "cut_hit/kick", {}, -16, "onset"), (L(39, 0.1), "cut_hit/kick", {}, -16, "onset"),
    (L(42, 0.4), "whoosh_big/deep", {}, -18, "peak"),         # 다리 밑으로
    (L(43, 0.2), "pro_shimmer/m1", {}, -18, "onset"),
    (L(51, 0.0), "reverse_swell/ring", {}, -18, "peak"),
    (L(51, 0.1), "mallet/celesta", {}, -16, "onset"),
    (L(52, 0.05), "cut_hit/air", {}, -15, "onset"),
    (L(56, 0.5), "tap/glass", {}, -17, "onset"),              # 손이 닿음
    (L(57, 0.3), "riser/air", {}, -20, "onset"),
    (L(59, 0.2), "pro_whoosh_big/windy", {}, -18, "peak"),
    (L(63, 1.0), "drip/plink", {}, -15, "onset"),             # 마지막 빗방울
    (L(64, 0.3), "whoosh_fast/tight", {}, -18, "peak"),
    (L(66, 0.05), "cut_hit/punch", {}, -15, "onset"),
    (L(67, 0.8), "cut_hit/sub", {}, -15, "onset"),            # 붉은 선
    (L(68, 0.0), "reverse_swell/breath", {}, -20, "onset"),
    (L(70, 0.4), "whoosh_big/jet", {}, -18, "peak"),
    (L(76, 0.2), "pro_shimmer/m2", {}, -17, "onset"),
    (L(78, 0.0), "riser/swell", {}, -18, "peak"),
    (L(80, 0.0), "impact/swell", {}, -16, "onset"),           # 새로운 비
    (L(81, 0.2), "drip/tiny", {}, -21, "onset"), (L(82, 0.2), "drip/plink", {}, -21, "onset"),
    (L(85, 0.3), "mallet/up4", {}, -16, "onset"),
    (L(92, 0.3), "whoosh_fast/heavy", {}, -18, "peak"),
    (L(94, 0.0), "logo_sting/soft_bloom", {}, -16, "onset"),
    (L(94, 0.4), "whoosh_big/swell", {}, -19, "peak"),
]


def loudnorm(src, dst, lufs, extra=None):
    af = f"loudnorm=I={lufs}:TP=-2:LRA=20"
    if extra:
        af = extra + "," + af
    subprocess.run(["ffmpeg", "-y", "-v", "error", "-i", src, "-af", af, "-ar", str(SR), "-ac", "1", dst], check=True)


def read(path):
    a, sr = sf.read(path, dtype="float32", always_2d=True)
    a = a.mean(axis=1)
    if sr != SR:
        tmp = path.replace(".wav", "_48k.wav")
        subprocess.run(["ffmpeg", "-y", "-v", "error", "-i", path, "-ar", str(SR), tmp], check=True)
        a, _ = sf.read(tmp, dtype="float32", always_2d=True)
        a = a.mean(axis=1)
    return a


N = int(round(TOTAL * SR))
mix = np.zeros(N, dtype=np.float32)
loudnorm(os.path.join(D, "narration.wav"), os.path.join(D, "_voice.wav"), -16)
v = read(os.path.join(D, "_voice.wav"))
mix[:min(N, len(v))] += v[:N]
loudnorm(BGM_SRC, os.path.join(D, "_bgm.wav"), -26.5, extra=f"atrim=0:{TOTAL:.3f},asetpts=N/SR/TB,afade=t=in:d=0.6,afade=t=out:st={TOTAL - 2.5:.2f}:d=2.5")
b = read(os.path.join(D, "_bgm.wav"))
mix[:min(N, len(b))] += b[:N]

os.makedirs(os.path.join(D, "sfx"), exist_ok=True)
placed = []
for i, (t, sid, opt, db, align) in enumerate(CUES):
    out = os.path.join(D, "sfxlib", sid.replace("/", "_") + ".wav")
    if not os.path.exists(out):
        print("FAIL", sid)
        continue
    a = read(out)
    env = np.abs(a); pk = float(env.max()) + 1e-9
    peak_s = float(np.argmax(env)) / SR
    onset_s = float(np.argmax(env > pk * 0.03)) / SR
    at = max(0.0, t - (peak_s if align == "peak" else onset_s))
    g = 10 ** (db / 20) / max(1e-6, float(np.abs(a).max()))
    i0 = int(at * SR)
    seg = a[: max(0, min(len(a), N - i0))] * g
    mix[i0:i0 + len(seg)] += seg
    placed.append({"sound": sid, "time": round(at, 3), "db": db})
json.dump(placed, open(os.path.join(D, "sfx_placed.json"), "w", encoding="utf-8"), ensure_ascii=False, indent=1)
sf.write(os.path.join(D, "_mix_raw.wav"), mix, SR, subtype="FLOAT")
subprocess.run(["ffmpeg", "-y", "-v", "error", "-i", os.path.join(D, "_mix_raw.wav"), "-af", "loudnorm=I=-14:TP=-1.5:LRA=11", "-ar", str(SR), "-ac", "2",
                os.path.join(D, "mix.wav")], check=True)
print("MIX", round(TOTAL, 2), "s, sfx", len(placed), "/", len(CUES))
