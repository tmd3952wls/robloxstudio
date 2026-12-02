"""침대밑괴물 믹스: 목소리(-16) + 배경음악(haru.mp4, 기본 -26.5) + 효과음(불과물의마을 sfxlib) -> mix.wav (-14 LUFS)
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


# (시각, 소리, dB) — 침대밑괴물 장면에 맞춘 효과음
def scratch(t, n=3, gap=0.22, db=-15):
    return [(t + i * gap, "swish_flick" if i % 2 == 0 else "swipe_cloth", db - (i % 2)) for i in range(n)]


CUES = [
    (0.02, "riser_rush", -18), (0.83, "reverse_swell_dark", -15),   # 훅: 침대 밑 얼굴 (등장 이펙트 1.4초에 꽂힘)
    (w(13, "stared", -1.38), "riser_rush", -18), (w(13, "stared"), "cut_hit_punch", -13),     # 등장 이펙트 2: 손전등에 얼굴
    (w(16, "screamed", -1.38), "riser_rush", -17), (w(16, "screamed", -0.57), "reverse_swell_dark", -15),  # 등장 이펙트 3: 일어섬
    (1.35, "cut_hit_sub", -12), (1.4, "knock_wood", -16),
    (w(2, "wakes"), "downlifter_sub_sink", -15),
    *scratch(w(4, "scratched")), *scratch(w(5, 0), 3, 0.32, -14),
    (w(8, "Flashlight"), "toggle_on", -16),           # 손전등 켬
    (w(9, 0), "tap_knuckle", -18), (w(10, 0), "tap_knuckle", -15),   # 시계 넘어감
    *scratch(w(11, 0), 2, 0.2, -13),
    (w(12, "flashlight"), "swish_soft", -19),
    (w(13, "black"), "reverse_swell_breath", -16), (w(13, "stared"), "cut_hit_sub", -13),
    (w(14, "grin"), "impact_swell", -15),
    (w(15, "screamed"), "cut_hit_punch", -12), (w(15, "screamed"), "whoosh_fast_heavy", -16),
    (w(16, "screamed"), "whoosh_big_deep", -14), (w(16, "louder"), "cut_hit_kick", -13),
    (w(17, "curled"), "swipe_cloth", -18),
    (w(19, "What"), "ui_pop_soft", -22),
    (w(22, "pointed"), "swish_soft", -19),
    (w(24, "closet"), "reverse_swell_dark", -18), (w(25, "crack"), "toggle_latch", -17),
    (w(27, "Bumble"), "mallet_celesta", -21),
    *scratch(w(30, "scratch"), 3, 0.22, -17),
    (w(31, "Seven"), "pro_shimmer_m0", -24),
    (w(34, "cracking"), "knock_snap", -18),
    (w(35, "creaked"), "riser_air", -16), (w(35, "creaked"), "toggle_latch", -15),
    (w(36, "posters", -0.2), "whoosh_big_gust", -14), (w(36, "ripped"), "swipe_glide", -16), (w(36, "walls"), "swish_cane", -17),
    (w(37, "fingers"), "reverse_swell_dark", -15),
    (w(38, "jumped"), "whoosh_fast_heavy", -14), (w(38, "front", 0.1), "cut_hit_kick", -14),
    (w(41, "grabbed"), "swish_soft", -19), (w(42, "alone"), "pro_shimmer_m2", -22),
    (w(43, "roared"), "whoosh_big_jet", -13), (w(43, "roared"), "cut_hit_sub", -11),
    (w(44, "full", -0.3), "riser_rush", -15),
    (w(45, "blasted"), "logo_sting_soft_bloom", -14), (w(45, "blasted"), "cut_hit_punch", -12),
    (w(46, "shrieked"), "whoosh_fast_reverse", -14),
    (w(48, "smaller"), "downlifter_air_fall", -16),
    (w(49, "jacket"), "pro_pop_boop", -20),
    (w(50, "slammed"), "cut_hit_punch", -11), (w(50, "slammed"), "knock_wood", -13),
    (w(52, "laughing"), "pro_shimmer_m1", -22),
    (w(55, "asleep"), "mallet_glock", -23),
    (w(56, "sun"), "pro_shimmer_m3", -21),
    (w(57, "turns"), "ui_pop_soft", -23),
    (w(59, "turn"), "toggle_on", -17),
    *scratch(w(60, "scratching"), 3, 0.25, -14),
    (w(62, "inside"), "reverse_swell_dark", -15), *scratch(w(62, "closet"), 2, 0.3, -13),
    (w(63, "open", 0.15), "logo_sting_reverse_bloom", -15),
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
