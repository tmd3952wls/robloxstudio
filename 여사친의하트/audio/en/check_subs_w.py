import re
from PIL import ImageFont
mx = []
for l in open('subs.ass', encoding='utf-8-sig'):
    if not l.startswith('Dialogue: 1'): continue
    tag, txt = re.match(r'.*?\{(.*)\}(.*)$', l.strip()).groups()
    fs = int((re.findall(re.escape(chr(92)) + 'fs([0-9]+)', tag) or ['120'])[-1])
    w = ImageFont.truetype('../fonts/TikTokSansCaption-700.ttf', fs).getlength(txt) * (1.12 if 'fscx112' in tag else 1.0)
    mx.append((round(w), fs, txt))
print('widest', max(mx)); print('fs<95:', len([m for m in mx if m[1] < 95]), sorted(mx, key=lambda x: x[1])[:40])
