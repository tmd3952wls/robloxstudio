import os
from pathlib import Path
from playwright.sync_api import sync_playwright
PROF = os.environ["FISH_PROF"]; OUT = Path(__file__).resolve().parent
with sync_playwright() as p:
    ctx = p.chromium.launch_persistent_context(PROF, channel="chrome", headless=True, viewport={"width": 1400, "height": 1000},
        locale="ko-KR", ignore_default_args=["--enable-automation"], args=["--disable-blink-features=AutomationControlled"])
    page = ctx.pages[0] if ctx.pages else ctx.new_page()
    page.goto("https://fish.audio/ko/app/text-to-speech/", wait_until="domcontentloaded"); page.wait_for_timeout(6000)
    page.keyboard.press("Escape"); page.wait_for_timeout(500)
    page.screenshot(path=str(OUT / "pick0.png"))
    page.mouse.click(1150, 180); page.wait_for_timeout(2000)
    page.screenshot(path=str(OUT / "pick1.png"))
    ctx.close()
