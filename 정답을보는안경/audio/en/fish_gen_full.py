"""TTS 페이지(현재 목소리 유지)에 en/fish_script.txt 를 넣고, 문장이 바뀐 것을 확인한 뒤 생성 -> en/t1.mp3, t2.mp3"""
import sys, time
from pathlib import Path
from playwright.sync_api import sync_playwright
A = Path(__file__).resolve().parent.parent
import os
PROF = Path(os.environ.get("FISH_PROF", "C:/Users/tmd39/Desktop/haru_short/여사친의하트/audio/.fish_profile"))   # 로그인된 프로필
text = (A / "en" / "fish_script.txt").read_text(encoding="utf-8")
RUN = A / "en"
with sync_playwright() as p:
    ctx = p.chromium.launch_persistent_context(str(PROF), channel="chrome", headless=True, viewport={"width": 1400, "height": 1000},
        locale="ko-KR", accept_downloads=True, ignore_default_args=["--enable-automation"], args=["--disable-blink-features=AutomationControlled"])
    page = ctx.pages[0] if ctx.pages else ctx.new_page()
    page.goto("https://fish.audio/ko/app/text-to-speech/", wait_until="domcontentloaded")
    page.wait_for_timeout(6000)
    page.keyboard.press("Escape"); page.wait_for_timeout(800)
    print("url", page.url)
    if not ("know every answer" in page.inner_text("body") and "already glowing" in page.inner_text("body")):
        page.mouse.click(600, 132); page.wait_for_timeout(500)
        page.keyboard.press("Control+A"); page.keyboard.press("Delete"); page.wait_for_timeout(800)
        page.keyboard.insert_text(text); page.wait_for_timeout(2500)
        page.mouse.wheel(0, -5000); page.wait_for_timeout(800)
    # 2026-12-03: 다른 세션이 목소리를 바꿔 둘 수 있음 -> 대사 위 말하는 사람 칩에서 보이스1 직접 선택
    page.mouse.click(300, 76); page.wait_for_timeout(1500)
    page.screenshot(path=str(RUN / "g2_menu.png"))
    page.locator("text=보이스1").last.click(); page.wait_for_timeout(1500)
    page.screenshot(path=str(RUN / "g2_ready.png"))
    body = page.inner_text("body")
    ok = "know every answer" in body and "already glowing" in body and "Return trip" not in body
    chip_txt = page.evaluate("() => document.elementFromPoint(320, 76)?.innerText || ''")
    print("text_ok", ok, "chip", repr(chip_txt[:20]))
    if "보이스1" not in chip_txt:
        raise SystemExit("voice not 보이스1")
    if not ok:
        raise SystemExit("text not set")
    import re
    before = re.findall(r"~(\d):(\d\d)", page.inner_text("body"))
    page.mouse.click(944, 957)
    t0 = time.time()
    page.wait_for_timeout(30000)
    # 생성 끝날 때까지: 재생시간 표시가 1:00 넘게 나올 때까지 기다림
    while time.time() - t0 < 600:
        b = page.inner_text("body")
        import re
        durs = re.findall(r"~(\d):(\d\d)", b)
        if durs != before and len(durs) >= 2 and all(int(m) >= 1 for m, s in durs[-2:]):
            break
        page.wait_for_timeout(10000)
    print("gen_sec", round(time.time() - t0), durs[-4:])
    page.wait_for_timeout(3000)
    page.screenshot(path=str(RUN / "g2_gen.png"))
    for k, x in ((1, 592), (2, 983)):
        try:
            with page.expect_download(timeout=60000) as d:
                page.mouse.click(x, 916)
            d.value.save_as(str(A / "en" / f"t{k}.mp3"))
            print("saved", k, d.value.suggested_filename)
        except Exception as e:
            print("FAIL dl", k, str(e)[:150])
    ctx.close()
