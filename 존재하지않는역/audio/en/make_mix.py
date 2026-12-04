"""존재하지않는역 믹스: 목소리(-16) + 배경음악(haru.mp4, 기본 -26.5) + 효과음(불과물의마을 sfxlib) -> mix.wav (-14 LUFS)
사용: python make_mix_mary.py [bgm_lufs]"""
import json
import os
import subprocess
import sys

import numpy as np
import soundfile as sf

E = os.path.dirname(os.path.abspath(__file__))
R = os.path.dirname(os.path.dirname(E))
sys.path.insert(0, os.path.join(R, "film"))
import shots as SH  # noqa: E402

LIB = os.path.join(R, "..", "불과물의마을", "audio", "sfxlib")
SR = 48000
TOTAL = SH.NFRAMES / 30.0
BGM_LUFS = float(sys.argv[1]) if len(sys.argv) > 1 else -26.5
BGM_SRC = os.path.join(os.path.expanduser("~"), "Desktop", "haru.mp4")
T = json.load(open(os.path.join(E, "timing.json"), encoding="utf-8"))


def w(line, word=None, dt=0.0):
    """줄 번호(1부터)와 단어(문자열 또는 번호)의 시작 시각"""
    L = T[line - 1]
    if word is None:
        return L["start"] + dt
    if isinstance(word, int):
        return L["words"][word][0] + dt
    for a in L["words"]:
        if a[2].lower().startswith(word.lower()):
            return a[0] + dt
    raise KeyError((line, word))
# (시각, 소리, dB) — 존재하지 않는 역 장면에 맞춘 효과음
def clack(t, n=4, gap=0.42, db=-22):
    """기차 바퀴 덜컹 (레일 이음매)"""
    return [(t + i * gap, "knock_wood" if i % 2 == 0 else "tap_table", db - (i % 2) * 2) for i in range(n)]


CUES = [
    (0.02, "riser_air", -20), *clack(0.3, 5, 0.38, -24),                       # 훅: 막차 덜컹
    (w(1, "asleep"), "reverse_swell_breath", -18), (w(2, "home"), "downlifter_sub_sink", -16),
    (w(2, 0), "whoosh_big_windy" if False else "pro_whoosh_big_windy", -18),   # 밖: 도시 고가를 달리는 기차
    (w(3, "Haru"), "mallet_celesta", -22),
    (w(4, "eleven"), "notify_mid_wood", -20),                                  # 11:58 표시
    (w(5, "closed"), "reverse_swell_breath", -19),
    (w(6, "empty"), "cut_hit_sub", -14), (w(6, "empty"), "whoosh_fast_reverse", -18),
    (w(7, "fog"), "riser_air", -19),
    (w(8, "crackled"), "shutter_film", -16), (w(8, "crackled", 0.15), "shutter_film", -18),   # 스피커 지직
    (w(9, "Next"), "notify_m0", -18), (w(9, "Yesterday"), "reverse_swell_dark", -14), (w(9, "Yesterday", 0.05), "cut_hit_punch", -13),
    (w(10, "doors"), "swipe_glide", -15), (w(10, "open"), "toggle_latch", -17),
    (w(11, "platform"), "pro_shimmer_m0", -25),
    (w(12, "YESTERDAY"), "cut_hit_sub", -15),
    (w(13, "signal"), "hover_tick_mid", -20),
    (w(14, "three"), "tap_knuckle", -16), (w(14, "thirty-three", 0.1), "tap_knuckle", -18),
    (w(15, "conductor"), "reverse_swell_dark", -16),
    (w(16, "face"), "impact_swell", -16),
    (w(17, "ticket"), "swipe_cloth", -18),
    (w(19, "fix"), "pro_shimmer_m2", -23),
    (w(20, "ran"), "whoosh_fast_heavy", -16), *clack(w(20, "train"), 3, 0.4, -22),
    (w(21, "cleared"), "riser_swell", -17),
    (w(22, "sunflowers"), "logo_sting_soft_bloom", -16), (w(22, "Millions"), "pro_shimmer_m3", -22),
    (w(23, "gold"), "shimmer_m4", -24),
    (w(24, "dog"), "ui_pop_soft", -22),
    (w(25, "me"), "mallet_glock", -22),
    (w(26, "Mochi"), "mallet_celesta", -20),
    (w(27, "gate"), "toggle_latch", -18),
    (w(28, "never"), "downlifter_air_fall", -17),
    (w(30, "regret"), "reverse_swell_dark", -16),
    (w(31, "rise"), "riser_rush", -15),
    (w(33, "racing"), "whoosh_big_jet", -14), (w(33, "clouds"), "logo_sting_soft_bloom", -15),
    (w(34, "Pink"), "pro_shimmer_m1", -21),
    (w(35, "running"), "pro_whoosh_big_long", -19),
    (w(37, "behind"), "reverse_swell_dark", -15),
    (w(38, "whispered"), "reverse_swell_breath", -16),
    (w(39, "Forever"), "impact_swell", -15),
    (w(40, "door"), "tap_glass", -16),
    (w(41, "stopped"), "downlifter_sub_sink", -15),
    (w(42, "stars"), "logo_sting_soft_bloom", -15), (w(42, "falling"), "pro_shimmer_m4", -21),
    (w(43, "Waiting"), "mallet_celesta", -22),
    (w(45, "didn't"), "cut_hit_sub", -16),
    (w(46, "window"), "tap_glass", -15),
    (w(47, "sorry"), "pro_shimmer_m0", -23),
    (w(48, "wagged"), "ui_pop_soft", -22),
    (w(50, "goodbye"), "mallet_glock", -21),
    (w(51, "stars"), "logo_sting_reverse_bloom", -16), (w(51, "ran"), "pro_whoosh_big_windy", -20),
    (w(52, "woke"), "cut_hit_punch", -13), (w(52, "train"), "whoosh_fast_reverse", -17), *clack(w(52, "train"), 6, 0.36, -22),
    (w(53, "Noise"), "swish_soft", -20),
    (w(55, "pocket"), "swipe_cloth", -18),
    (w(56, "petal"), "pro_shimmer_m2", -21),
    (w(57, "hole"), "tap_finger", -17),
    (w(59, "Tomorrow"), "reverse_swell_dark", -14),
    (w(60, "crackled"), "shutter_film", -15),
    (w(61, "Next"), "notify_m0", -17), (w(62, 0), "cut_hit_punch", -12), (w(62, 0, 0.05), "reverse_swell_dark", -14),
]
# 컷이 바뀔 때 부드러운 바람 소리 (근처에 다른 효과음이 있으면 생략)
for s in SH.all_shots()[1:]:
    t = (s["f0"] - 1) / 30.0
    if all(abs(t - c[0]) > 0.6 for c in CUES):
        CUES.append((t - 0.12, "swish_soft", -26))


def loudnorm(src, dst, lufs, extra=None):
    af = f"loudnorm=I={lufs}:TP=-2:LRA=20"
    if extra:
        af = extra + "," + af
    subprocess.run(["ffmpeg", "-y", "-v", "error", "-i", src, "-af", af, "-ar", str(SR), "-ac", "1", dst], check=True)


def read(path):
    tmp = os.path.join(E, "_tmp48k.wav")
    subprocess.run(["ffmpeg", "-y", "-v", "error", "-i", path, "-ar", str(SR), "-ac", "1", tmp], check=True)
    a, _ = sf.read(tmp, dtype="float32")
    return a


N = int(round(TOTAL * SR))
mix = np.zeros(N, dtype=np.float32)
loudnorm(os.path.join(E, "narration.wav"), os.path.join(E, "_voice.wav"), -16)
v = read(os.path.join(E, "_voice.wav"))
mix[:min(N, len(v))] += v[:N]
loudnorm(BGM_SRC, os.path.join(E, "_bgm.wav"), BGM_LUFS,
         extra=f"atrim=0:{TOTAL:.3f},asetpts=N/SR/TB,afade=t=in:d=0.6,afade=t=out:st={TOTAL - 2.5:.2f}:d=2.5")
b = read(os.path.join(E, "_bgm.wav"))
mix[:min(N, len(b))] += b[:N]
cache = {}
for t, snd, db in sorted(CUES):
    if snd not in cache:
        cache[snd] = read(os.path.join(LIB, snd + ".wav"))
    a = cache[snd]
    g = 10 ** (db / 20) / max(1e-6, float(np.abs(a).max()))
    i0 = int(max(0.0, t) * SR)
    seg = a[: max(0, min(len(a), N - i0))] * g
    mix[i0:i0 + len(seg)] += seg
sf.write(os.path.join(E, "_mix_raw.wav"), mix, SR, subtype="FLOAT")
subprocess.run(["ffmpeg", "-y", "-v", "error", "-i", os.path.join(E, "_mix_raw.wav"), "-af", "loudnorm=I=-14:TP=-1.5:LRA=11",
                "-ar", str(SR), "-ac", "2", os.path.join(E, "mix.wav")], check=True)
print("MIX", round(TOTAL, 2), "s, sfx", len(CUES), "bgm", BGM_LUFS)
