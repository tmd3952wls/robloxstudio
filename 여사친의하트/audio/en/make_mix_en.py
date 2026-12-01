"""[영어판] 여사친의 하트: 목소리 + 배경음(바탕화면 haru.mp4 소리) + 효과음(sfxlib, earshot 뱅크에서 뽑아 둔 것) + 빗소리 믹스.
출력: sfx_placed.json, _voice.wav, _bgm.wav, _rain.wav, mix.wav (-14 LUFS)
"""
import json
import os
import subprocess

import numpy as np
import soundfile as sf

E = os.path.dirname(os.path.abspath(__file__))
D = os.path.dirname(E)   # 한국어 컷 시각(timing.json)·효과음(sfxlib)은 audio 폴더 것 사용, 출력은 en/
SR = 48000
BGM_SRC = os.path.join(os.path.expanduser("~"), "Desktop", "haru.mp4")
TJ = json.load(open(os.path.join(D, "timing.json"), encoding="utf-8"))
TL = {e["n"]: e["start"] for e in TJ}
import sys  # noqa: E402
sys.path.insert(0, E)
import retime_map as RM  # noqa: E402  (호흡 없는 영어판: 화면을 영어 길이에 맞춰 재배치)
TOTAL = RM.TOTAL_EN
NFR = int(round(TOTAL * 30))
TOTAL = NFR / 30.0


def L(n, dt=0.0):
    return RM.k2e(TL[n] + dt)          # 한국어판 화면 사건 시각 -> 영어판 시각


# (시각(초), 소리 id, 옵션, dB, 정렬)
CUES = [
    (L(1, 0.65), "whoosh_big/gust", {}, -15, "peak"),          # 구름 급강하
    (L(2, 0.25), "swish/bright", {}, -18, "peak"),             # 창문 관통
    (L(3, 0.38), "pro_shimmer/m1", {}, -17, "onset"),          # 눈 번쩍
    (L(3, 0.38), "cut_hit/air", {}, -17, "onset"),
    # [오프닝 수정: 컷 전환 없음] (L(4, 0.55), "whoosh_fast/tight", {}, -17, "peak"),        # 휩팬
    # [오프닝 수정: 컷 전환 없음] (L(5, 0.25), "swish/soft", {}, -20, "peak"),
    (L(6, 0.3), "ui_pop/wide", {}, -13, "onset"),              # 하트 퐁!
    (L(6, 0.3), "mallet/celesta", {}, -19, "onset"),
    (L(7, 0.35), "ui_pop/boop", {}, -14, "onset"),
    # [오프닝 수정: 컷 전환 없음] (L(8, 0.2), "swish/cane", {}, -21, "peak"),
    # [오프닝 수정: 컷 전환 없음] (L(9, 0.3), "whoosh_fast/heavy", {}, -18, "peak"),
    (L(10, 0.25), "ui_pop/boop", {}, -14, "onset"),
    # [오프닝 수정: 컷 전환 없음] (L(10, 0.65), "swish/flick", {}, -18, "peak"),
    (L(11, 0.05), "ui_pop/soft", {}, -15, "onset"),
    (L(11, 0.47), "ui_pop/boop", {}, -15, "onset"),
    (L(11, 0.9), "ui_pop/wide", {}, -15, "onset"),
    # [오프닝 수정: 컷 전환 없음] (L(11, 0.42), "shutter/film", {}, -22, "onset"),
    # [오프닝 수정: 컷 전환 없음] (L(11, 0.85), "shutter/film", {}, -22, "onset"),
    (L(12, 0.2), "pro_shimmer/m2", {}, -16, "onset"),
    (L(12, 0.4), "whoosh_big/swell", {}, -20, "peak"),
    (L(13, 0.3), "mallet/glock", {}, -19, "onset"),
    (L(14, 0.8), "ui_pop/soft", {}, -15, "onset"),             # 작은 하트
    (L(15, 0.1), "riser/air", {}, -21, "onset"),               # 커짐
    (L(16, 1.0), "reverse_swell/ring", {}, -19, "peak"),       # 떠오름
    (L(17, 0.45), "tap/glass", {}, -14, "onset"),              # 금
    (L(18, 0.85), "cut_hit/air", {}, -15, "onset"),            # 깨짐
    (L(18, 0.87), "knock/snap", {}, -16, "onset"),
    (L(20, 0.2), "pro_shimmer/m0", {}, -18, "onset"),
    (L(22, 0.15), "ui_pop/soft", {}, -16, "onset"), (L(22, 0.5), "ui_pop/boop", {}, -16, "onset"),
    (L(22, 0.85), "ui_pop/soft", {}, -16, "onset"), (L(22, 1.2), "ui_pop/boop", {}, -16, "onset"),
    (L(23, 0.5), "ui_pop/boop", {}, -15, "onset"), (L(23, 0.85), "ui_pop/wide", {}, -15, "onset"),
    (L(24, 0.3), "mallet/up4", {}, -17, "onset"),              # 의기양양
    (L(27, 0.25), "knock/wood", {}, -16, "onset"),             # 가방 툭
    (L(33, 0.9), "hover_tick/mid", {}, -16, "onset"),          # "?"
    (L(33, 0.92), "notify/m0", {}, -20, "onset"),
    (L(35, 0.2), "swish/soft", {}, -21, "peak"),
    (L(39, 0.4), "tap/soft", {}, -17, "onset"),                # 젤리
    (L(40, 0.1), "knock/snap", {}, -19, "onset"),
    (L(41, 0.1), "reverse_swell/dark", {}, -19, "peak"),
    (L(43, 0.25), "whoosh_fast/heavy", {}, -17, "peak"),
    (L(45, 0.3), "downlifter/air_fall", {}, -19, "onset"),
    (L(49, 0.25), "swipe/cloth", {}, -16, "onset"),            # 소매
    (L(50, 0.5), "cut_hit/sub", {}, -15, "onset"),             # 차갑게
    (L(51, 0.0), "reverse_swell/breath", {}, -18, "onset"),    # 시간이 느려짐
    (L(55, 0.3), "tap/glass", {}, -12, "onset"),               # 쩍
    (L(56, 0.3), "tap/glass", {}, -13, "onset"),
    (L(57, 0.1), "tap/glass", {}, -16, "onset"), (L(57, 0.34), "tap/glass", {}, -16, "onset"),
    (L(57, 0.58), "tap/glass", {}, -16, "onset"),
    (L(58, 0.15), "cut_hit/air", {}, -14, "onset"), (L(58, 0.17), "knock/snap", {}, -15, "onset"),
    (L(58, 0.55), "knock/snap", {}, -16, "onset"), (L(58, 0.82), "knock/snap", {}, -17, "onset"),
    (L(62, 0.2), "downlifter/sub_sink", {}, -18, "onset"),
    (L(63, 0.15), "cut_hit/sub", {}, -14, "onset"),            # 소나기 (천둥 느낌)
    (L(67, 0.05), "swish/soft", {}, -18, "peak"),              # 우산이 씌워짐
    (L(68, 0.6), "tap/soft", {}, -19, "onset"),
    (L(71, 0.0), "reverse_swell/ring", {}, -20, "peak"),       # 회상
    (L(76, 0.2), "pro_shimmer/m3", {}, -15, "onset"),          # 분홍 비
    (L(78, 0.3), "shimmer/m4", {}, -17, "onset"),
    (L(80, 0.0), "riser/rush", {}, -17, "peak"),               # 급상승 -> 숨 멎음
    (L(81, 0.2), "whoosh_big/swell", {}, -18, "peak"),
    (L(82, 0.0), "impact/swell", {}, -14, "onset"),            # 거대한 하트
    (L(82, 0.05), "logo_sting/reverse_bloom", {}, -18, "onset"),
    (L(83, 0.3), "whoosh_big/jet", {}, -19, "peak"),
    (L(85, 1.0), "whoosh_fast/heavy", {}, -17, "peak"),        # 다시 급강하
    (L(87, 0.3), "mallet/celesta", {}, -17, "onset"),
    (L(89, 0.45), "tap/soft", {}, -18, "onset"),               # 손
    (L(89, 0.5), "pro_shimmer/m1", {}, -19, "onset"),
    (L(93, 0.2), "ui_pop/wide", {}, -13, "onset"),             # 내 하트
    (L(93, 0.25), "mallet/up4", {}, -16, "onset"),
    (L(94, 0.0), "logo_sting/soft_bloom", {}, -15, "onset"),
    (L(94, 0.35), "whoosh_big/swell", {}, -19, "peak"),
]
BGM_DUCK = [(L(25), L(27), -20.0)]          # "음악 뚝": 25~27번 대사 동안 배경음 거의 끔
RAIN = (L(63), TOTAL)                       # 빗소리 구간 (회상 71~73 은 작게)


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


def env(times, n):
    """[(t0, t1, dB)] -> 이득 곡선 (0.25초 페이드)"""
    g = np.ones(n, dtype=np.float32)
    t = np.arange(n) / SR
    for t0, t1, db in times:
        k = 10 ** (db / 20)
        ramp = np.clip(np.minimum((t - (t0 - 0.25)) / 0.25, ((t1 + 0.35) - t) / 0.35), 0, 1)
        g *= 1 - (1 - k) * ramp
    return g


N = int(round(TOTAL * SR))
mix = np.zeros(N, dtype=np.float32)
loudnorm(os.path.join(E, "narration.wav"), os.path.join(E, "_voice.wav"), -16)
v = read(os.path.join(E, "_voice.wav"))
mix[:min(N, len(v))] += v[:N]
loudnorm(BGM_SRC, os.path.join(E, "_bgm.wav"), -26.5, extra=f"atrim=0:{TOTAL:.3f},asetpts=N/SR/TB,afade=t=in:d=0.6,afade=t=out:st={TOTAL - 2.5:.2f}:d=2.5")
b = read(os.path.join(E, "_bgm.wav"))[:N]
b = b * env(BGM_DUCK, len(b))
mix[:len(b)] += b
# 빗소리: 분홍 잡음 + 고역 강조 + 작은 빗방울 톡톡 (코드로 만든 소리)
rd = TOTAL - RAIN[0]
subprocess.run(["ffmpeg", "-y", "-v", "error", "-f", "lavfi", "-i", f"anoisesrc=color=pink:amplitude=0.5:d={rd:.2f}:r={SR}",
                "-af", "highpass=f=350,lowpass=f=9000,afade=t=in:d=0.8", "-ac", "1", os.path.join(E, "_rain_raw.wav")], check=True)
loudnorm(os.path.join(E, "_rain_raw.wav"), os.path.join(E, "_rain.wav"), -31)
r = read(os.path.join(E, "_rain.wav"))
rng = np.random.default_rng(3)
for k in range(int(rd * 22)):                                        # 우산·땅에 떨어지는 빗방울
    i = rng.integers(0, max(1, len(r) - 600))
    tick = rng.normal(0, 1, 300).astype(np.float32) * np.exp(-np.arange(300) / 40.0).astype(np.float32)
    r[i:i + 300] += tick * 10 ** (rng.uniform(-40, -30) / 20)
i0 = int(RAIN[0] * SR)
seg = r[: max(0, N - i0)]
fb = env([(L(71), L(73) + 1.2, -9.0)], N)[i0:i0 + len(seg)]
mix[i0:i0 + len(seg)] += seg * fb
placed = []
for i, (t, sid, opt, db, align) in enumerate(CUES):
    out = os.path.join(D, "sfxlib", sid.replace("/", "_") + ".wav")
    if not os.path.exists(out):
        print("FAIL", sid)
        continue
    a = read(out)
    e_ = np.abs(a)
    pk = float(e_.max()) + 1e-9
    peak_s = float(np.argmax(e_)) / SR
    onset_s = float(np.argmax(e_ > pk * 0.03)) / SR
    at = max(0.0, t - (peak_s if align == "peak" else onset_s))
    g = 10 ** (db / 20) / max(1e-6, float(np.abs(a).max()))
    j = int(at * SR)
    s_ = a[: max(0, min(len(a), N - j))] * g
    mix[j:j + len(s_)] += s_
    placed.append({"sound": sid, "time": round(at, 3), "db": db})
json.dump(placed, open(os.path.join(E, "sfx_placed.json"), "w", encoding="utf-8"), ensure_ascii=False, indent=1)
sf.write(os.path.join(E, "_mix_raw.wav"), mix, SR, subtype="FLOAT")
subprocess.run(["ffmpeg", "-y", "-v", "error", "-i", os.path.join(E, "_mix_raw.wav"), "-af", "loudnorm=I=-14:TP=-1.5:LRA=11", "-ar", str(SR), "-ac", "2",
                os.path.join(E, "mix.wav")], check=True)
print("MIX", round(TOTAL, 2), "s, sfx", len(placed), "/", len(CUES))
