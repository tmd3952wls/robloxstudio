"""충격 순간 이펙트 ffmpeg 필터 (정답을보는안경: 렌즈 깜빡임·엄마 이름·WHO ARE YOU·렌즈 깨짐·마지막 빛)
흰 섬광 + 줌 펀치 + 화면 흔들림 + 빨간 색조 + RGB 분리 + 비네트. 사용: python fx_filter.py [시간오프셋] -> 필터 문자열 출력"""
import os, sys
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import shots as SH


def events():
    return [SH.word_t(8, "flickered"), SH.word_t(21, "remember"), SH.word_t(46, "Who"), SH.word_t(57, "cracked"), SH.word_t(66, "glowing")]


def build(off=0.0, W=1080, H=1920):
    ev = [t - off for t in events()]
    E = "+".join(f"gte(t,{t:.3f})*exp(-max(t-{t:.3f},0)/0.22)" for t in ev)
    F = "+".join(f"gte(t,{t:.3f})*exp(-max(t-{t:.3f},0)/0.045)" for t in ev)
    on = lambda a, b: "+".join(f"between(t,{t + a:.3f},{t + b:.3f})" for t in ev)
    return ",".join([
        f"scale=w='trunc({W}*(1+0.12*({E}))/2)*2':h='trunc({H}*(1+0.12*({E}))/2)*2':eval=frame",
        f"crop={W}:{H}:x='(iw-ow)/2+22*({E})*sin(t*83)':y='(ih-oh)/2+16*({E})*cos(t*71)'",
        f"eq=brightness='0.45*({F})':contrast='1+0.3*({E})':eval=frame",
        f"rgbashift=rh=-16:bh=16:enable='{on(0, 0.14)}'",
        f"rgbashift=rh=-6:bh=6:gv=3:enable='{on(0.14, 0.45)}'",
        f"colorchannelmixer=rr=1.3:gg=0.72:bb=0.72:enable='{on(0.02, 0.4)}'",
        f"vignette=angle='PI/6+0.6*({E})':eval=frame:enable='{on(0, 0.9)}'",
    ])


if __name__ == "__main__":
    print(build(float(sys.argv[1]) if len(sys.argv) > 1 else 0.0))
