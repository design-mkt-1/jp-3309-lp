"""Build the client zip: dist/jp-3309-lp-<YYYYMMDD>.zip

  python tools/handoff.py </dev/null           build the zip
  python tools/handoff.py --check </dev/null   self-check: every refusal fires, host stays private

The zip carries index.html, css/, js/app.js, assets/ and the real js/platform.js taken from
private/platform.js (not the repo's demo). The platform's API origin is read from that file at
build time and added to the zipped index.html CSP; it is never written into a tracked file.
"""
import re
import subprocess
import sys
import zipfile
from datetime import date
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
PRIVATE = ROOT / 'private' / 'platform.js'
FORBIDDEN = ('private/', 'out/', 'tools/', 'dist/', '.git', '__pycache__')
DEMO_TEXT = 'Demo: sign-up works once published'


class Refused(Exception):
    pass


def origins(platform):
    """(API origin, script origin) as written in the real platform.js."""
    api = re.search(r"var API = '(https://[^/']+)", platform)
    script = re.search(r"load\('(https://[^/']+)", platform)
    if not api:
        raise Refused('js/platform.js has no "var API = \'https://...\'" line: is it the demo?')
    return api.group(1), script.group(1) if script else None


def with_csp(html, platform):
    api, script = origins(platform)
    extra = {'connect-src': api}
    if script:  # reCAPTCHA: its loader pulls the rest from gstatic and runs in a google.com frame
        extra['script-src'] = script + ' https://www.gstatic.com'
        extra['frame-src'] = script
    def fix(m):
        csp = m.group(2)
        for name, value in extra.items():
            if re.search(name + r'\b', csp):
                csp = re.sub(r'(%s[^;]*)' % name, r'\1 ' + value, csp, count=1)
            else:
                csp += '; %s %s' % (name, value)
        return m.group(1) + csp + m.group(3)
    out, n = re.subn(r'(http-equiv="Content-Security-Policy" content=")([^"]*)(")', fix, html)
    if n != 1:
        raise Refused('index.html: expected one CSP meta, found %d' % n)
    return out


def collect(root=ROOT, platform_path=PRIVATE):
    """name -> bytes, ready to zip."""
    if not platform_path.is_file():
        raise Refused('%s is missing: the real platform.js lives only there' % platform_path)
    platform = platform_path.read_text(encoding='utf-8')
    files = {'index.html': with_csp((root / 'index.html').read_text(encoding='utf-8'), platform).encode('utf-8'),
             'js/app.js': (root / 'js/app.js').read_bytes(),
             'js/platform.js': platform.encode('utf-8')}
    for top in ('css', 'assets'):
        for p in sorted((root / top).rglob('*')):
            if p.is_file():
                files[p.relative_to(root).as_posix()] = p.read_bytes()
    return files


def refs(files):
    """Local paths index.html and the CSS point at, resolved against the zip root."""
    html = files['index.html'].decode('utf-8')
    found = set(re.findall(r'\b(?:src|href)="([^"]+)"', html))
    for s in re.findall(r'\bsrcset="([^"]+)"', html):
        found |= {part.split()[0] for part in s.split(',')}
    for name, data in files.items():
        if name.endswith('.css'):
            base = name.rsplit('/', 1)[0]
            for u in re.findall(r'url\(\s*[\'"]?([^\'")]+)', data.decode('utf-8')):
                if not re.match(r'(data:|https?:|#)', u):
                    found.add((Path(base) / u).as_posix())
    out = set()
    for u in found:
        if re.match(r'(data:|https?:|mailto:|tel:|#)', u):
            continue
        u = re.split(r'[?#]', u)[0]
        parts = []
        for seg in u.split('/'):  # resolve css/../assets/...
            if seg == '..':
                parts.pop()
            elif seg not in ('', '.'):
                parts.append(seg)
        out.add('/'.join(parts))
    return out


def verify(files):
    platform = files.get('js/platform.js', b'').decode('utf-8')
    if DEMO_TEXT in platform:
        raise Refused('js/platform.js is the demo stand-in ("%s")' % DEMO_TEXT)
    api, _ = origins(platform)
    if api not in files['index.html'].decode('utf-8'):
        raise Refused('index.html CSP does not carry the platform API origin')
    bad = [n for n in files if n.startswith(FORBIDDEN) or n.endswith('.md')]
    if bad:
        raise Refused('private or scratch paths inside: %s' % bad)
    missing = sorted(refs(files) - set(files))
    if missing:
        raise Refused('referenced but not in the zip: %s' % missing)


def write(files, out):
    out.parent.mkdir(parents=True, exist_ok=True)
    tmp = out.with_suffix('.part')
    try:
        with zipfile.ZipFile(tmp, 'w', zipfile.ZIP_DEFLATED) as z:
            for name in sorted(files):
                z.writestr(name, files[name])
        tmp.replace(out)
    finally:
        tmp.unlink(missing_ok=True)


def build(out, root=ROOT, platform_path=PRIVATE, tamper=None):
    files = collect(root, platform_path)
    if tamper:
        tamper(files)
    verify(files)
    write(files, out)
    return files


def check():
    tmp = ROOT / 'out' / 'handoff-check'
    tmp.mkdir(parents=True, exist_ok=True)
    zip_path = tmp / 'check.zip'
    zip_path.unlink(missing_ok=True)

    def refused(label, **kw):
        try:
            build(zip_path, **kw)
        except Refused as e:
            assert not zip_path.exists(), label + ': zip left behind'
            print('refused as expected (%s): %s' % (label, e))
            return
        raise AssertionError(label + ': was NOT refused')

    refused('demo platform.js', platform_path=ROOT / 'js' / 'platform.js')
    refused('private/platform.js missing', platform_path=ROOT / 'private' / 'nope.js')
    refused('private path inside', tamper=lambda f: f.__setitem__('private/plan.md', b'x'))
    refused('tools path inside', tamper=lambda f: f.__setitem__('tools/handoff.py', b'x'))
    refused('referenced file missing', tamper=lambda f: f.pop('assets/img/ui/logo.svg'))
    refused('css url() target missing', tamper=lambda f: f.pop('assets/fonts/inter-latin-var.woff2'))

    files = build(zip_path)
    api, _ = origins(PRIVATE.read_text(encoding='utf-8'))
    csp = re.search(r'Content-Security-Policy" content="([^"]*)', files['index.html'].decode()).group(1)
    assert api in csp, 'API origin not in zipped CSP'
    print('ok: zipped CSP carries the API origin')
    host = api.split('://', 1)[1]
    hits = subprocess.run(['git', 'grep', '-n', '-F', host], cwd=ROOT, capture_output=True, text=True,
                          stdin=subprocess.DEVNULL).stdout
    assert not hits, 'host found in tracked files:\n' + hits
    print('ok: git grep finds the host in no tracked file')
    zip_path.unlink()
    print('check passed')


def main():
    if '--check' in sys.argv:
        return check()
    out = ROOT / 'dist' / ('jp-3309-lp-%s.zip' % date.today().strftime('%Y%m%d'))
    try:
        files = build(out)
    except Refused as e:
        sys.exit('REFUSED: %s' % e)
    for name in sorted(files):
        print('%9d  %s' % (len(files[name]), name))
    print('%d files, %d bytes uncompressed, zip %d bytes: %s'
          % (len(files), sum(map(len, files.values())), out.stat().st_size, out.relative_to(ROOT)))


if __name__ == '__main__':
    main()
