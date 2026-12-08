"""그림자가따라오지않아 믹스: 목소리(-16) + 배경음악(haru.mp4, 기본 -26.5) + 효과음(불과물의마을 sfxlib) -> mix.wav (-14 LUFS)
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
# (시각, 소리, dB) — 내 그림자가 따라오지 않는다 장면에 맞춘 효과음
def steps(t, n=4, gap=0.45, db=-26):
    """발소리"""
    return [(t + i * gap, "tap_table" if i % 2 == 0 else "knock_wood", db - (i % 2) * 2) for i in range(n)]


def claps(t, dur=2.5, db=-24):
    return [(t + i * 0.11, ["tap_finger", "tap_knuckle", "tap_soft"][i % 3], db - (i % 4)) for i in range(int(dur / 0.11))]


CUES = [
    (0.02, "riser_air", -20), (0.3, "pro_shimmer_m0", -25),                        # 훅: 아침 방, 벽의 그림자
    (w(1, "shadow"), "reverse_swell_dark", -16), (w(2, "you"), "downlifter_sub_sink", -14),
    (w(2, "you", 0.05), "shutter_film", -19),                                      # 그림자 눈이 뜸
    (w(3, "Haru"), "mallet_celesta", -22),
    (w(4, "waved"), "swipe_cloth", -20), (w(5, "waved"), "swipe_cloth", -21),
    (w(5, "didn't"), "cut_hit_sub", -15),
    (w(6, "watching"), "reverse_swell_breath", -18),
    (w(7, "smiled"), "reverse_swell_dark", -15), (w(7, "smiled", 0.1), "whoosh_fast_reverse", -18),
    (w(8, "school"), "pro_whoosh_big_windy", -18),                                  # 강당
    (w(9, "shaking"), "hover_tick_mid", -21), (w(9, "gone"), "downlifter_air_fall", -18),
    (w(10, "stepped"), "whoosh_big_deep", -16),
    (w(11, "perfect"), "logo_sting_soft_bloom", -17),
    *claps(w(12, 0), 3.4, -23), (w(12, "best"), "mallet_glock", -19),
    (w(13, "night"), "swish_soft", -23), (w(13, "thank"), "pro_shimmer_m1", -24),
    (w(14, "whispered"), "reverse_swell_breath", -16),
    (w(15, "did"), "notify_mid_wood", -21),
    (w(16, "answered"), "ui_pop_soft", -19), (w(16, "class"), "notify_m0", -20),
    (w(17, "Mina"), "mallet_marimba", -20), (w(18, "yes"), "logo_sting_soft_bloom", -16), (w(18, "yes", 0.1), "pro_pop_boop", -20),
    (w(19, "everyone"), "riser_swell", -21), (w(19, "name"), "mallet_up4", -20),
    (w(20, "darker"), "reverse_swell_dark", -16), (w(21, "lighter"), "pro_shimmer_m4", -21),
    (w(22, "breakfast"), "swish_soft", -22), (w(22, "through"), "cut_hit_air", -17),
    (w(23, "Haru"), "notify_m2", -24),
    (w(24, "front"), "downlifter_air_fall", -17),
    *steps(w(25, 0), 4, 0.22, -22), (w(25, "mirror"), "whoosh_fast_tight", -18),
    (w(26, "fading"), "reverse_swell_ring", -17),
    (w(27, "solid"), "cut_hit_sub", -14), (w(27, "grinning"), "reverse_swell_dark", -15),
    (w(28, "scared"), "whoosh_big_deep", -18),
    (w(29, "Haru"), "impact_swell", -14), (w(29, "now"), "downlifter_sub_sink", -15),
    (w(30, "peeled"), "riser_rush", -17), (w(31, "stood"), "whoosh_big_swell", -16), (w(31, "taller"), "cut_hit_kick", -16),
    (w(32, "jacket"), "swipe_cloth", -18), (w(32, "yellow"), "swipe_cloth", -19),
    *steps(w(33, "walked"), 4, 0.4, -22), (w(33, "door"), "toggle_latch", -17),
    (w(34, "scream"), "reverse_swell_dark", -15), (w(34, "No"), "cut_hit_air", -18),
    (w(35, "morning"), "pro_shimmer_m2", -23), *steps(w(35, "walked"), 5, 0.42, -26),
    (w(36, "hi"), "ui_pop_wide", -20), (w(37, "Nobody"), "downlifter_air_fall", -16),
    (w(38, "noticed"), "hover_tick_mid", -18),
    (w(39, "flinched"), "cut_hit_punch", -15),
    (w(40, "bright"), "pro_shimmer_m3", -20), (w(40, "hide"), "reverse_swell_ring", -18),
    (w(41, "festival"), "whoosh_big_gust", -17), (w(41, "festival", 0.2), "mallet_glock", -22),
    (w(42, "spotlights"), "riser_air", -20),
    *steps(w(43, "climbed"), 4, 0.3, -22),
    (w(44, "through"), "reverse_swell_breath", -16),
    (w(45, "gone"), "downlifter_sub_sink", -16),
    (w(46, "remembered"), "pro_shimmer_m1", -21),
    (w(47, "mine"), "cut_hit_sub", -15),
    (w(48, "back"), "riser_swell", -17),
    (w(49, "pushed"), "riser_rush", -15),
    (w(50, "Click"), "toggle_on", -10), (w(50, "Click", 0.02), "cut_hit_punch", -13),
    (w(51, "spotlight"), "impact_swell", -12), (w(51, "once"), "whoosh_big_jet", -15),
    (w(52, "screamed"), "reverse_swell_dark", -13),
    (w(53, "cracked"), "tap_glass", -12), (w(53, "glass"), "cut_hit_kick", -12), (w(53, "glass", 0.05), "whoosh_fast_heavy", -15),
    (w(54, "poured"), "logo_sting_reverse_bloom", -14), (w(54, "me"), "pro_shimmer_m4", -18),
    (w(55, "hands"), "mallet_celesta", -21), (w(55, "fear"), "logo_sting_soft_bloom", -17),
    *steps(w(56, "walked"), 5, 0.38, -24),
    (w(57, "myself"), "mallet_up4", -21),
    (w(58, "cracked"), "swish_flick", -22),
    *claps(w(59, 0), 3.2, -21), (w(59, "clapped"), "logo_sting_soft_bloom", -16),
    (w(60, "smiled"), "mallet_glock", -19),
    (w(61, "night"), "swish_soft", -23),
    (w(62, "moved"), "pro_shimmer_m0", -23),
    (w(63, "normal"), "notify_mid_wood", -21),
    (w(64, "turned", 0.35), "toggle_latch", -12), (w(64, "light", 0.1), "downlifter_air_fall", -18),
    (w(65, "whisper"), "reverse_swell_breath", -14),
    (w(66, "Next"), "reverse_swell_dark", -14), (w(66, "waiting"), "impact_swell", -13), (w(66, "waiting", 0.4), "downlifter_sub_sink", -13),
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
