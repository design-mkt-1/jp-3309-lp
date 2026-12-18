"""One check for the jp-3309 page, no real request leaves the machine.

  python tools/check.py </dev/null     (serves the repo itself on a free port)

Smoke: 390, 320 and 1440 wide, no console error, no horizontal scroll,
the offer and the CTA are inside the first screen, controls 44px.
Sign-up checks arrive with the register dialog (step 4).

Needs: pip install playwright && python -m playwright install chromium
"""
import functools
import http.server
import socketserver
import sys
import threading
from pathlib import Path

from playwright.sync_api import sync_playwright

ROOT = Path(__file__).resolve().parent.parent

class Quiet(http.server.SimpleHTTPRequestHandler):
    def log_message(self, *args):
        pass


def serve():
    handler = functools.partial(Quiet, directory=str(ROOT))
    httpd = socketserver.TCPServer(('127.0.0.1', 0), handler)
    threading.Thread(target=httpd.serve_forever, daemon=True).start()
    return httpd, 'http://127.0.0.1:%d/' % httpd.server_address[1]



def main():
    httpd, url = serve()
    fails = []
    with sync_playwright() as p:
        browser = p.chromium.launch()

        # 1. smoke
        for w, h in ((390, 844), (320, 568), (1440, 900)):
            page = browser.new_page(viewport={'width': w, 'height': h})
            errors = []
            page.on('console', lambda m: m.type == 'error' and errors.append(m.text))
            page.on('pageerror', lambda e: errors.append(str(e)))
            page.goto(url)
            page.wait_for_load_state('networkidle')
            scroll = page.evaluate('document.documentElement.scrollWidth - innerWidth')
            offer = page.locator('#offer').bounding_box()
            cta = page.locator('#claim').bounding_box()
            if errors: fails.append('%d: console %s' % (w, errors))
            if scroll > 0: fails.append('%d: horizontal scroll %dpx' % (w, scroll))
            if offer['y'] + offer['height'] > h: fails.append('%d: offer below the fold' % w)
            if cta['y'] + cta['height'] > h: fails.append('%d: CTA below the fold' % w)
            small = page.evaluate('''[...document.querySelectorAll('button, a[href], .consent')]
                .filter(e => e.offsetParent)
                .map(e => [e.textContent.trim().slice(0, 20) || e.getAttribute('aria-label'), e.getBoundingClientRect().height])
                .filter(([, h]) => h < 44)''')
            if small: fails.append('%d: controls under 44px %s' % (w, small))
            page.close()

        browser.close()
    httpd.shutdown()

    for f in fails: print('FAIL', f)
    print('all checks passed' if not fails else '%d failure(s)' % len(fails))
    return 1 if fails else 0


if __name__ == '__main__':
    sys.exit(main())
