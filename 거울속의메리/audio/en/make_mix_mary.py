"""거울속의메리 믹스: 목소리(-16) + 배경음악(haru.mp4, 기본 -26.5) + 효과음(불과물의마을 sfxlib) -> mix.wav (-14 LUFS)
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


# (시각, 소리, dB) — 이야기 장면에 맞춘 효과음
CUES = [
    (0.0, "reverse_swell_dark", -18),                 # 거울로 빨려 들어감
    (0.5, "cut_hit_punch", -11),                      # v3 훅: 메리가 거울을 깨고 튀어나옴
    (0.5, "tap_glass", -13), (0.62, "knock_snap", -15),
    (w(4, "reach"), "whoosh_fast_heavy", -17),        # 손이 유리 밖으로
    (w(5, "pull"), "downlifter_sub_sink", -15),
    (w(5, "in"), "cut_hit_sub", -14),
    (w(9, "turned"), "toggle_latch", -15),            # 불 끄기
    (w(12, "pushed"), "swipe_cloth", -18),
    (w(13, "locked", -0.05), "cut_hit_punch", -14),  # 문 쾅
    (w(13, "door"), "toggle_latch", -17),             # 잠금 딸깍
    (w(14, 0), "knock_wood", -16), (w(14, 0, 0.22), "knock_wood", -17), (w(14, "or"), "knock_wood", -16),
    (w(16, 0, -0.3), "reverse_swell_breath", -20),
    (w(17, "flickered"), "swish_soft", -19),          # 촛불 흔들림
    (w(18, 0, -0.3), "reverse_swell_breath", -19),
    (w(19, "fog"), "riser_air", -20),                 # 김 서림
    (w(20, 0, -0.4), "reverse_swell_dark", -17),
    (w(21, "letters"), "tap_glass", -20), (w(21, "appeared"), "tap_glass", -21), (w(21, "glass"), "tap_glass", -20),
    (w(22, 0), "cut_hit_sub", -12),                   # HELP ME
    (w(23, "stepped"), "whoosh_big_deep", -18),
    (w(25, "screaming"), "knock_wood", -15), (w(25, "screaming", 0.2), "knock_wood", -16),
    (w(25, "banging"), "knock_snap", -15), (w(25, "banging", 0.18), "knock_wood", -15),
    (w(25, "door"), "knock_wood", -15), (w(25, "door", 0.2), "knock_snap", -16),
    (w(28, "crying"), "drip_tiny", -22),
    (w(30, "flinched"), "swish_flick", -20),
    (w(34, "whispered"), "pro_shimmer_m0", -24),
    (w(38, 0, -0.15), "shutter_film", -16),           # 회상 시작
    (w(38, 0), "reverse_swell_breath", -19),
    (w(41, "took"), "downlifter_sub_sink", -15),
    (w(42, "ran"), "swipe_glide", -19),
    (w(48, 0, -0.1), "shutter_film", -16),            # 현재로
    (w(50, "strawberry"), "mallet_celesta", -19),     # 반전: 딸기 생크림
    (w(50, "frosting"), "pro_shimmer_m1", -20),
    (w(53, "gone"), "downlifter_air_fall", -21),
    (w(57, "held"), "swish_soft", -20),
    (w(59, "Happy"), "mallet_glock", -23),
    (w(61, "Jake"), "ui_pop_soft", -24), (w(61, "Leo"), "ui_pop_soft", -24), (w(61, "everyone"), "pro_shimmer_m2", -22),
    (w(62, "smiled"), "pro_shimmer_m3", -21),
    (w(65, "blew"), "whoosh_fast_reverse", -17),      # 촛불 끄기
    (w(66, "cracked"), "cut_hit_punch", -12),         # 거울 금
    (w(66, "cracked"), "tap_glass", -15), (w(66, "cracked", 0.12), "knock_snap", -16),
    (w(67, "Light", -0.6), "riser_swell", -18),
    (w(67, "Light"), "logo_sting_soft_bloom", -16),
    (w(68, "hand"), "tap_soft", -21),
    (w(69, "lights"), "toggle_on", -16),
    (w(71, "Monday", -0.2), "swish_bright", -20),
    (w(72, "Mary"), "mallet_marimba", -20),
    (w(74, "Say", -0.3), "reverse_swell_dark", -18),
    (w(75, "okay"), "logo_sting_reverse_bloom", -17),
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
