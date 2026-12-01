"""테이크에서 문장별 소리 조각 뽑기 (fish_build 와 같은 방식: 앞뒤 무음 제거, 문장 안 쉼 0.10s). import 용"""
import json, subprocess
from pathlib import Path
import numpy as np
D = Path(__file__).resolve().parent
SR = 48000
GAP_IN = 0.10

def load(take):
    pcm = subprocess.run(["ffmpeg", "-v", "error", "-i", str(D / f"{take}.mp3"), "-f", "f32le", "-ac", "1", "-ar", str(SR), "-"], capture_output=True, check=True).stdout
    x = np.frombuffer(pcm, dtype=np.float32).copy()
    al = json.load(open(D / f"align_{take}.json", encoding="utf-8"))
    hop = SR // 100
    rms = np.sqrt(np.array([np.mean(x[i:i + hop] ** 2) + 1e-12 for i in range(0, len(x) - hop, hop)]))
    db = 20 * np.log10(rms)
    silent = db < -40
    dur = len(x) / SR
    def quiet_point(a, b):
        i0, i1 = max(0, int(a * 100)), min(len(db) - 1, int(b * 100))
        return (a + b) / 2 if i1 <= i0 else (i0 + int(np.argmin(db[i0:i1 + 1]))) / 100
    cuts = [0.0] + [quiet_point(min(al[i]["t1"], al[i + 1]["t0"]) - 0.10, max(al[i]["t1"], al[i + 1]["t0"]) + 0.10) for i in range(len(al) - 1)] + [dur]
    def voiced(a, b):
        i0, i1 = int(a * 100), min(len(silent), int(b * 100))
        segs, cur, run, last = [], None, 0, 0
        for i in range(i0, i1):
            if not silent[i]:
                if cur is None: cur = i
                run, last = 0, i
            elif cur is not None:
                run += 1
                if run >= 12:
                    segs.append((cur, last + 1)); cur, run = None, 0
        if cur is not None: segs.append((cur, last + 1))
        return [(max(a, s / 100 - 0.03), min(b, e / 100 + 0.03)) for s, e in segs if e - s >= 3]
    def fade(p):
        n1, n2 = min(len(p), int(0.008 * SR)), min(len(p), int(0.012 * SR))
        p = p.copy(); p[:n1] *= np.linspace(0, 1, n1); p[len(p) - n2:] *= np.linspace(1, 0, n2)
        return p
    out = []
    for k, e in enumerate(al):
        segs = voiced(cuts[k], cuts[k + 1]) or [(cuts[k], cuts[k + 1])]
        parts, mapping, T = [], [], 0.0
        for j, (s0, s1) in enumerate(segs):
            p = fade(x[int(s0 * SR):int(s1 * SR)]); parts.append(p); mapping.append((s0, s1, T)); T += len(p) / SR
            if j < len(segs) - 1:
                parts.append(np.zeros(int(GAP_IN * SR), np.float32)); T += GAP_IN
        def remap(t, mapping=mapping):
            for s0, s1, n0 in mapping:
                if t <= s1: return n0 + max(0.0, t - s0)
            s0, s1, n0 = mapping[-1]; return n0 + (s1 - s0)
        words = [[remap(w0), remap(w1), w] for w0, w1, w in e["words"]]
        out.append({"n": e["n"], "audio": np.concatenate(parts), "words": words})
    return out
