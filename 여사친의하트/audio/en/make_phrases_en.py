"""en/timing.json 단어 -> en/phrases.txt (줄마다 '/' 로 2~3단어 의미 덩어리). 손으로 고쳐도 됨 (있으면 안 덮어씀: --force)"""
import json, sys, re
from pathlib import Path
D = Path(__file__).resolve().parent
T = json.load(open(D / "timing.json", encoding="utf-8"))
CLEAN = lambda x: x.strip("\"'").rstrip(".?!,…~:\"'")
WEAK = {"a", "an", "the", "my", "to", "of", "and", "with", "i", "her", "in", "on", "at", "every", "our", "so", "but", "from",
        "one", "as", "no", "not", "how", "was", "had", "it", "when", "who", "its", "any", "she", "we", "just", "is", "your", "that", "past"}
out = []
for e in T:
    raw = [w[2] for w in e["words"]]
    toks = e["text"].split()
    assert len(toks) == len(raw), (e["n"], toks, raw)
    chunks, cur = [], []
    for k, tok in enumerate(toks):
        cur.append(CLEAN(tok))
        nxt = toks[k + 1] if k + 1 < len(toks) else None
        if nxt is None:
            break
        punct = bool(re.search(r"[,.?!:…]\"?$", tok))
        clen = len(" ".join(cur + [CLEAN(nxt)]))
        if punct and len(cur) >= 1 and not (len(cur) == 1 and len(cur[0]) <= 3 and clen <= 14):
            chunks.append(cur); cur = []
        elif len(cur) >= 3 or clen > 17:
            if cur[-1].lower() in WEAK and len(cur) > 1:
                last = cur.pop(); chunks.append(cur); cur = [last]
            else:
                chunks.append(cur); cur = []
    chunks.append(cur)
    out.append(" / ".join(" ".join(c) for c in chunks))
p = D / "phrases.txt"
if p.exists() and "--force" not in sys.argv:
    print("phrases.txt 있음 (덮어쓰려면 --force)")
else:
    p.write_text("\n".join(out) + "\n", encoding="utf-8")
    print("\n".join(f"{i+1}: {l}" for i, l in enumerate(out)))
