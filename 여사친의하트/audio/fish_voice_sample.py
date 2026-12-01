"""음성 라이브러리에서 목소리 카드(이름+작성자)의 '사용하기' -> TTS 에서 샘플 생성 -> 두 테이크 다운로드
사용: fish_voice_sample.py <이름> <작성자> <출력접두어>
"""
import sys
from pathlib import Path

from playwright.sync_api import sync_playwright

D = Path(__file__).resolve().parent
PROF = D / ".fish_profile"
name, author, out = sys.argv[1], sys.argv[2], sys.argv[3]
text = (D / "en_samples" / "sample.txt").read_text(encoding="utf-8").strip()
with sync_playwright() as p:
    ctx = p.chromium.launch_persistent_context(
        str(PROF), channel="chrome", headless=True, viewport={"width": 1400, "height": 1000}, locale="ko-KR",
        accept_downloads=True, ignore_default_args=["--enable-automation"], args=["--disable-blink-features=AutomationControlled"])
    page = ctx.pages[0] if ctx.pages else ctx.new_page()
    page.goto("https://fish.audio/ko/app/discovery/", wait_until="domcontentloaded")
    page.wait_for_timeout(5000)
    page.keyboard.press("Escape")
    page.get_by_text("한국어", exact=True).first.click()
    page.wait_for_timeout(1200)
    page.mouse.click(1166, 398)                     # 영어
    page.wait_for_timeout(1500)
    page.mouse.click(670, 269)
    page.keyboard.type(name)
    page.keyboard.press("Enter")
    page.wait_for_timeout(5000)
    # 이름과 작성자가 모두 들어 있는 가장 작은 카드
    cards = page.locator("div").filter(has_text=name).filter(has_text=author).filter(has=page.get_by_text("사용하기", exact=True))
    n = cards.count()
    print("cards", n)
    card = cards.nth(n - 1)
    card.get_by_text("사용하기", exact=True).first.click()
    page.wait_for_timeout(6000)
    print("url", page.url[:120])
    import urllib.parse as up
    mid = up.parse_qs(up.urlparse(page.url).query)["modelId"][0]
    print("modelId", mid)
    page.goto("https://fish.audio/ko/app/text-to-speech/?" + up.urlencode({"modelId": mid, "text": text}), wait_until="domcontentloaded")
    page.wait_for_timeout(6000)
    page.keyboard.press("Escape")
    page.wait_for_timeout(800)
    page.screenshot(path=str(D / "fish" / "run" / f"{Path(out).stem}_tts.png"))
    body = page.inner_text("body")
    print("text_ok", "superpower" in body, "SpaceX" in body)
    if "superpower" not in body:
        raise SystemExit("text not set")
    page.mouse.click(944, 957)
    page.wait_for_timeout(70000)
    page.screenshot(path=str(D / "fish" / "run" / f"{Path(out).stem}_gen.png"))
    for k, x in ((1, 592), (2, 983)):
        try:
            with page.expect_download(timeout=30000) as d:
                page.mouse.click(x, 916)
            d.value.save_as(f"{out}_take{k}.mp3")
            print("saved", k, d.value.suggested_filename)
        except Exception as e:
            print("FAIL dl", k, str(e)[:150])
    ctx.close()
