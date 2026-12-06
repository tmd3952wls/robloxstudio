"""정답을보는안경 믹스: 목소리(-16) + 배경음악(haru.mp4, 기본 -26.5) + 효과음(불과물의마을 sfxlib) -> mix.wav (-14 LUFS)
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
# (시각, 소리, dB) — 정답을 보는 안경 장면에 맞춘 효과음
def steps(t, n=4, gap=0.45, db=-26):
    """복도 발소리"""
    return [(t + i * gap, "tap_table" if i % 2 == 0 else "knock_wood", db - (i % 2) * 2) for i in range(n)]


CUES = [
    (0.02, "riser_air", -20), (0.4, "pro_shimmer_m0", -24),                       # 훅: 어두운 복도, 빛나는 안경
    (w(1, "answer"), "reverse_swell_dark", -16), (w(2, "back"), "downlifter_sub_sink", -15),
    (w(3, "Haru"), "mallet_celesta", -22), *steps(w(3, 0), 5, 0.42, -27),
    (w(4, "studied"), "swish_soft", -22),
    (w(5, "silver"), "pro_shimmer_m2", -21),
    (w(6, "A.I"), "hover_tick_mid", -19), (w(6, "Lens"), "notify_mid_wood", -20),
    (w(7, "joke"), "swipe_cloth", -19),
    (w(8, "flickered"), "shutter_film", -15), (w(8, "blue"), "reverse_swell_breath", -17),
    (w(9, "anything"), "pro_shimmer_m3", -19), (w(9, "whispered"), "reverse_swell_breath", -18),
    (w(10, "math"), "swipe_cloth", -19),
    (w(11, "lit"), "logo_sting_soft_bloom", -15), (w(11, "gold"), "shimmer_m4", -22),
    (w(12, "exam"), "pro_whoosh_big_windy", -18),
    (w(13, "appeared"), "ui_pop_soft", -18),
    *[(w(14, 0) + i * 0.32, "ui_pop_soft", -21) for i in range(6)],
    (w(15, "five"), "notify_m0", -19),
    (w(16, 0), "cut_hit_punch", -14), (w(16, 0, 0.05), "logo_sting_soft_bloom", -16),
    (w(17, "stranger"), "reverse_swell_dark", -16),
    (w(18, "genius"), "mallet_glock", -20),
    (w(19, "wrong"), "downlifter_air_fall", -16),
    (w(20, "dinner"), "tap_glass", -22),
    (w(21, "remember"), "cut_hit_sub", -14), (w(21, "name"), "impact_swell", -16),
    (w(22, "glasses"), "hover_tick_mid", -19),
    (w(23, "blinking"), "notify_m0", -18), (w(23, "blinking", 0.25), "notify_m0", -20),
    (w(24, "One"), "cut_hit_sub", -15), (w(24, "memory"), "cut_hit_punch", -14),
    *[(w(25, "Forty") - 0.5 + i * 0.12, "tap_finger", -24) for i in range(8)],
    (w(26, "gone"), "reverse_swell_dark", -14), (w(26, "gone", 0.05), "downlifter_sub_sink", -15),
    (w(27, "off"), "swipe_glide", -17),
    (w(28, "wouldn't"), "impact_swell", -15),
    (w(29, "album"), "swipe_cloth", -19),
    (w(30, "Jun"), "mallet_celesta", -21),
    (w(31, "blank"), "reverse_swell_dark", -15), (w(31, "erased"), "whoosh_fast_reverse", -17),
    (w(32, "ran"), "whoosh_fast_heavy", -16), *steps(w(32, "ran"), 6, 0.22, -24),
    (w(33, "past"), "swish_soft", -19),
    (w(34, "either"), "cut_hit_sub", -16),
    (w(35, "disappearing", 0.0), "reverse_swell_breath", -15), (w(35, "disappearing", 0.4), "downlifter_air_fall", -16),
    (w(36, "strange"), "pro_shimmer_m1", -22),
    (w(37, "empty"), "reverse_swell_dark", -16),
    (w(40, "carved"), "tap_knuckle", -17),
    (w(41, 0), "impact_swell", -14),
    (w(43, "no"), "cut_hit_sub", -15),
    (w(44, "final"), "riser_rush", -15),
    (w(46, "Who"), "cut_hit_punch", -12), (w(46, "Who", 0.05), "reverse_swell_dark", -13),
    (w(47, "gold"), "logo_sting_soft_bloom", -15), (w(48, 0), "impact_swell", -14),
    (w(49, "shaking"), "riser_air", -19),
    (w(50, "before"), "logo_sting_reverse_bloom", -16),
    (w(51, "every"), "ui_pop_soft", -20),
    (w(52, "nothing"), "downlifter_air_fall", -16),
    (w(53, "name"), "reverse_swell_breath", -17),
    (w(54, "Write"), "reverse_swell_dark", -14),
    (w(55, "pencil"), "tap_table", -18),
    *[(w(56, -4 + i), "tap_finger", -16) for i in range(4)],
    (w(57, "cracked"), "cut_hit_punch", -11), (w(57, "cracked", 0.03), "tap_glass", -12),
    (w(58, "fell"), "whoosh_fast_reverse", -17), (w(58, "face", 0.3), "tap_glass", -16),
    (w(59, "rushing"), "riser_swell", -15), (w(59, "back"), "logo_sting_soft_bloom", -14),
    (w(60, "Everything"), "pro_shimmer_m3", -19),
    (w(61, "chair"), "swipe_glide", -15),
    (w(62, "blinking"), "mallet_celesta", -20), (w(63, 0), "mallet_glock", -19),
    (w(64, "buried"), "swipe_cloth", -18),
    (w(65, "again"), "reverse_swell_dark", -15),
    (w(66, "glowing"), "cut_hit_punch", -12), (w(66, "glowing", 0.05), "pro_shimmer_m4", -16),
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
