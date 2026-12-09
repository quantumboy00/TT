"""탁구 랠리 편집기 자동 시험

크롬을 자동으로 띄워 index.html에 영상을 넣고, 탁구대 모서리 4곳을 찍은 뒤
'랠리 영상 만들기'를 눌러 찾은 포인트 구간을 출력합니다.

준비:  pip install playwright && playwright install chromium
       (설치된 크롬을 쓰려면 환경 변수 CHROME_PATH에 크롬 실행 파일 경로를 지정)
사용:  python tests/run_test.py 영상.mp4 "x1,y1 x2,y2 x3,y3 x4,y4"
       (모서리 좌표는 영상 원본 픽셀 기준, 순서: 한쪽 끝선 2곳 → 반대쪽 끝선 2곳)
예시:  python tests/gen_test_video.py side   # side_r.mp4 와 모서리 좌표가 출력됨
       python tests/run_test.py side_r.mp4 "284,381 379,318 996,381 901,318"
"""
import asyncio, json, os, pathlib, sys, time
from playwright.async_api import async_playwright

ROOT = pathlib.Path(__file__).resolve().parent.parent


async def main(video, corners):
    async with async_playwright() as p:
        browser = await p.chromium.launch(executable_path=os.environ.get("CHROME_PATH") or None,
                                          args=["--autoplay-policy=no-user-gesture-required"])
        page = await browser.new_page(viewport={"width": 1100, "height": 900})
        errors = []
        page.on("pageerror", lambda e: errors.append(str(e)))
        await page.goto((ROOT / "index.html").as_uri())
        await page.evaluate("localStorage.clear()")
        await page.set_input_files("#file", str(pathlib.Path(video).resolve()))
        await page.wait_for_function("!document.getElementById('pick').hidden")
        await page.wait_for_timeout(800)
        vw, vh = await page.evaluate("[vid.videoWidth, vid.videoHeight]")
        await page.locator("#pc").scroll_into_view_if_needed()
        await page.wait_for_timeout(400)
        box = await page.locator("#pc").bounding_box()
        for x, y in corners:
            await page.mouse.click(box["x"] + x / vw * box["width"], box["y"] + y / vh * box["height"])
        start = time.time()
        await page.click("#go")
        await page.wait_for_function(
            "!document.getElementById('result').hidden || /못/.test(ptext.textContent)", timeout=600000)
        result = await page.evaluate(
            "({요약: keepSub.textContent, 공후보: __rally.candN,"
            " 포인트: __rally.segs.map(s => [+s.a.toFixed(1), +s.b.toFixed(1), s.serve || ''])})")
        print(f"{video}: {time.time() - start:.1f}초")
        print(json.dumps(result, ensure_ascii=False, indent=1))
        if errors:
            print("페이지 오류:", errors)
        await browser.close()


if __name__ == "__main__":
    if len(sys.argv) != 3:
        print(__doc__)
        sys.exit(1)
    pts = [tuple(map(float, c.split(","))) for c in sys.argv[2].split()]
    asyncio.run(main(sys.argv[1], pts))
