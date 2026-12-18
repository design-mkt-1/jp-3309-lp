"""One check for the jp-3309 page, no real request leaves the machine.

  python tools/check.py </dev/null     (serves the repo itself on a free port)

Smoke: 390, 320 and 1440 wide, no console error, no horizontal scroll,
the offer and the CTA are inside the first screen, controls 44px.
Sign-up: the dialog opens with the email filled, errors show for bad input,
the demo note shows for good input (Email tab, then Phone tab with a UK number
sent as +447...), and no request leaves 127.0.0.1.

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

        # 2. sign-up: dialog, errors, demo state. Anything not on 127.0.0.1 is
        #    blocked and counted, so no request can leave the page unseen.
        for w, h in ((390, 844), (320, 568), (1440, 900)):
            ctx = browser.new_context(viewport={'width': w, 'height': h})
            left = []
            def gate(route, left=left):
                if route.request.url.startswith('http://127.0.0.1'):
                    route.continue_()
                else:
                    left.append(route.request.url)
                    route.abort()
            ctx.route('**/*', gate)
            page = ctx.new_page()
            errors = []
            page.on('pageerror', lambda e: errors.append(str(e)))
            # a request CSP refuses never reaches the route gate; Chrome logs it here
            page.on('console', lambda m: m.type == 'error' and errors.append(m.text))
            page.goto(url)
            page.wait_for_load_state('networkidle')
            page.fill('#start-email', 'player@example.com')
            page.click('#claim')
            if not page.evaluate("document.getElementById('reg').open"):
                fails.append('%d: dialog did not open' % w)
                ctx.close()
                continue
            if page.input_value('#email') != 'player@example.com':
                fails.append('%d: email not carried into the dialog' % w)
            if 'player%40example' in page.url or 'player@example' in page.url:
                fails.append('%d: hero form put the email in the URL' % w)

            if page.is_checked('#terms'):
                fails.append('%d: 18+/terms box ticked by default' % w)

            # bad input: all three errors, aria-invalid, focus on the first
            page.fill('#email', 'player@example')
            page.fill('#password', 'short')
            page.uncheck('#terms')
            page.click('#form [type="submit"]')
            for name in ('email', 'password', 'terms'):
                if not page.is_visible('#%s-err' % name):
                    fails.append('%d: no %s error on bad input' % (w, name))
                if page.get_attribute('#' + name, 'aria-invalid') != 'true':
                    fails.append('%d: %s not aria-invalid' % (w, name))
            if page.evaluate('document.activeElement.id') != 'email':
                fails.append('%d: focus not on the first error' % w)
            if page.is_visible('#demo'):
                fails.append('%d: demo state shown for bad input' % w)

            # the whole form fits the first screen, errors included (2 errors, as Figma)
            page.check('#terms')
            fit = page.evaluate("(d => d.scrollHeight - d.clientHeight)(document.getElementById('reg'))")
            if fit > 0: fails.append('%d: dialog with errors scrolls %dpx' % (w, fit))
            small = page.evaluate('''[...document.querySelectorAll('#reg button, #reg a[href]:not(.consent a, .recaptcha-note a), #reg .consent')]
                .filter(e => e.offsetParent)
                .map(e => [e.textContent.trim().slice(0, 20) || e.getAttribute('aria-label'), e.getBoundingClientRect().height])
                .filter(([, h]) => h < 44)''')
            if small: fails.append('%d: dialog controls under 44px %s' % (w, small))

            # Esc closes, focus back on the CTA
            page.keyboard.press('Escape')
            if page.evaluate("document.getElementById('reg').open"):
                fails.append('%d: Esc did not close the dialog' % w)
            if page.evaluate('document.activeElement.id') != 'claim':
                fails.append('%d: focus not back on #claim after close' % w)

            # valid input: demo state, still no request out
            page.click('#claim')
            page.fill('#email', 'player@example.com')
            page.fill('#password', 'longenough')
            page.click('#form [type="submit"]')
            try:
                page.wait_for_selector('#demo:not([hidden])', timeout=3000)
                if 'Demo: sign-up works once published' not in page.inner_text('#demo'):
                    fails.append('%d: demo note text wrong' % w)
            except Exception:
                fails.append('%d: demo state never showed' % w)
            page.wait_for_timeout(300)

            # phone tab (fresh page: the demo signs up once). An empty hero opens on
            # Email (owner, 2026-12-18); arrows move between the tabs.
            page.goto(url)
            page.wait_for_load_state('networkidle')
            page.click('#claim')
            if page.get_attribute('#tab-email', 'aria-selected') != 'true' or not page.is_visible('#email') or page.is_visible('#phone'):
                fails.append('%d: empty hero did not open on the Email tab' % w)
            page.focus('#tab-email')
            page.keyboard.press('ArrowLeft')
            if page.evaluate('document.activeElement.id') != 'tab-phone' or not page.is_visible('#phone') or page.is_visible('#email'):
                fails.append('%d: ArrowLeft did not move to the Phone tab' % w)
            page.keyboard.press('ArrowRight')
            if page.get_attribute('#tab-email', 'aria-selected') != 'true':
                fails.append('%d: ArrowRight did not come back to Email' % w)
            page.keyboard.press('ArrowLeft')
            if page.get_attribute('#tab-phone', 'aria-selected') != 'true':
                fails.append('%d: ArrowLeft did not go to Phone again' % w)
            # bad UK number: inline error, aria-invalid, focus on it
            page.fill('#phone', '07400 12345')
            page.fill('#password', 'longenough')
            page.check('#terms')
            page.click('#form [type="submit"]')
            if not page.is_visible('#phone-err') or page.get_attribute('#phone', 'aria-invalid') != 'true':
                fails.append('%d: no inline error for a bad phone number' % w)
            if page.evaluate('document.activeElement.id') != 'phone':
                fails.append('%d: focus not on the bad phone number' % w)
            fit = page.evaluate("(d => d.scrollHeight - d.clientHeight)(document.getElementById('reg'))")
            if fit > 0: fails.append('%d: phone tab with an error scrolls %dpx' % (w, fit))
            # valid UK number: sent as E.164 with method phone, demo state
            page.evaluate("(r => { window.JPPlatform.register = f => { window.__sent = f; return r(f); }; })(window.JPPlatform.register)")
            page.fill('#phone', '07400 123456')
            page.click('#form [type="submit"]')
            try:
                page.wait_for_selector('#demo:not([hidden])', timeout=3000)
            except Exception:
                fails.append('%d: phone sign-up never reached the demo state' % w)
            sent = page.evaluate('window.__sent || {}')
            if sent.get('method') != 'phone' or sent.get('phone') != '+447400123456' or 'email' in sent:
                fails.append('%d: phone sign-up sent %s' % (w, {k: v for k, v in sent.items() if k != 'password'}))
            page.wait_for_timeout(300)
            if errors: fails.append('%d: page errors %s' % (w, errors))
            if left: fails.append('%d: requests left the page %s' % (w, left))
            ctx.close()

        browser.close()
    httpd.shutdown()

    for f in fails: print('FAIL', f)
    print('all checks passed' if not fails else '%d failure(s)' % len(fails))
    return 1 if fails else 0


if __name__ == '__main__':
    sys.exit(main())
