"""Screenshot UI pages for visual review.  python scripts/shoot.py /path name [width] [full]"""
import sys

from playwright.sync_api import sync_playwright

path, name = sys.argv[1], sys.argv[2]
w = int(sys.argv[3]) if len(sys.argv) > 3 else 1440
full = (sys.argv[4] == "full") if len(sys.argv) > 4 else True
with sync_playwright() as p:
    b = p.chromium.launch()
    pg = b.new_page(viewport={"width": w, "height": 900}, device_scale_factor=1)
    pg.goto("http://127.0.0.1:8765" + path, wait_until="networkidle")
    pg.wait_for_timeout(400)
    pg.screenshot(path=f"/tmp/shots/{name}.png", full_page=full)
    b.close()
