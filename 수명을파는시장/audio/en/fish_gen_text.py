"""[범용] 사용: fish_gen_text.py <text파일> <저장접두어> <확인문구...>
원래: TTS 페이지(현재 목소리 유지)에 en/fish_script.txt 를 넣고, 문장이 바뀐 것을 확인한 뒤 생성 -> en/t1.mp3, t2.mp3"""
import sys, time
from pathlib import Path
from playwright.sync_api import sync_playwright
A = Path(__file__).resolve().parent.parent
PROF = A / ".fish_profile"
text = Path(sys.argv[1]).read_text(encoding="utf-8")
OUTP = sys.argv[2]          # 저장 접두어 (…/x -> x1.mp3, x2.mp3)
CHK = sys.argv[3:]          # 화면에 있어야 할 문구
RUN = A / "fish" / "run"
with sync_playwright() as p:
    ctx = p.chromium.launch_persistent_context(str(PROF), channel="chrome", headless=True, viewport={"width": 1400, "height": 1000},
        locale="ko-KR", accept_downloads=True, ignore_default_args=["--enable-automation"], args=["--disable-blink-features=AutomationControlled"])
    page = ctx.pages[0] if ctx.pages else ctx.new_page()
    page.goto("https://fish.audio/ko/app/text-to-speech/", wait_until="domcontentloaded")
    page.wait_for_timeout(6000)
    page.keyboard.press("Escape"); page.wait_for_timeout(800)
    print("url", page.url)
    page.mouse.click(600, 132); page.wait_for_timeout(500)
    page.keyboard.press("Control+A"); page.keyboard.press("Delete"); page.wait_for_timeout(800)
    page.keyboard.insert_text(text); page.wait_for_timeout(2500)
    page.screenshot(path=str(RUN / "g2_ready.png"))
    body = page.inner_text("body")
    ok = all(c in body for c in CHK) and "보이스1" in body
    print("text_ok", ok, "보이스1" in body)
    if not ok:
        raise SystemExit("text not set")
    page.mouse.click(944, 957)
    t0 = time.time()
    page.wait_for_timeout(30000)
    # 생성 끝날 때까지: 재생시간 표시가 1:00 넘게 나올 때까지 기다림
    while time.time() - t0 < 600:
        b = page.inner_text("body")
        import re
        durs = re.findall(r"\b(\d):(\d\d)\b", b)
        if len(durs) >= 2 and time.time() - t0 > 40 and not re.search(r"~\s*\d:\d\d", b):
            break
        page.wait_for_timeout(10000)
    print("gen_sec", round(time.time() - t0), durs[-4:])
    page.wait_for_timeout(3000)
    page.screenshot(path=str(RUN / "g2_gen.png"))
    for k, x in ((1, 592), (2, 983)):
        try:
            with page.expect_download(timeout=60000) as d:
                page.mouse.click(x, 916)
            d.value.save_as(f"{OUTP}{k}.mp3")
            print("saved", k, d.value.suggested_filename)
        except Exception as e:
            print("FAIL dl", k, str(e)[:150])
    ctx.close()
