# -*- coding: utf-8 -*-
"""Generate the PWA icons from logo.svg (one-off, assets are committed).

Requires Google Chrome for headless rasterization. The generated PNGs are
deterministic enough for the PWA manifest and are checked by test_web.py.
"""
import base64
import shutil
import struct
import subprocess
import tempfile
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
LOGO = ROOT / 'logo.svg'
PUBLIC = ROOT / 'apps' / 'web' / 'public'
OUT = PUBLIC / 'icons'
CHROME_CANDIDATES = (
    Path(r'C:\Program Files\Google\Chrome\Application\chrome.exe'),
    Path(r'C:\Program Files (x86)\Google\Chrome\Application\chrome.exe'),
)


def _chrome():
    for path in CHROME_CANDIDATES:
        if path.exists():
            return path
    found = shutil.which('chrome') or shutil.which('chrome.exe')
    if found:
        return Path(found)
    raise SystemExit('Chrome introuvable pour generer les icones')


def _html(svg_b64, maskable):
    body_class = 'maskable' if maskable else 'standard'
    return """<!doctype html>
<html><head><meta charset="utf-8"><style>
html,body{{margin:0;width:100%;height:100%;overflow:hidden;background:#4F46E5}}
body{{display:grid;place-items:center}}
img{{display:block;width:100%;height:100%}}
body.maskable img{{width:75%;height:75%}}
</style></head><body class="{body_class}">
<img alt="" src="data:image/svg+xml;base64,{svg_b64}">
</body></html>
""".format(body_class=body_class, svg_b64=svg_b64)


def _render(chrome, tmp, name, size, maskable=False, folder=OUT):
    svg_b64 = base64.b64encode(LOGO.read_bytes()).decode('ascii')
    page = tmp / ('%s.html' % name)
    page.write_text(_html(svg_b64, maskable), encoding='utf-8')
    target = folder / ('%s.png' % name)
    args = [
        str(chrome),
        '--headless=new',
        '--disable-gpu',
        '--hide-scrollbars',
        '--force-device-scale-factor=1',
        '--virtual-time-budget=500',
        '--window-size=%d,%d' % (size, size),
        '--screenshot=%s' % target,
        page.as_uri(),
    ]
    subprocess.run(args, check=True, stdout=subprocess.DEVNULL,
                   stderr=subprocess.DEVNULL)
    width, height = struct.unpack('>II', target.read_bytes()[16:24])
    if (width, height) != (size, size):
        raise SystemExit('%s : taille %sx%s au lieu de %sx%s'
                         % (target, width, height, size, size))


def main():
    PUBLIC.mkdir(parents=True, exist_ok=True)
    OUT.mkdir(parents=True, exist_ok=True)
    shutil.copyfile(LOGO, PUBLIC / 'favicon.svg')
    chrome = _chrome()
    with tempfile.TemporaryDirectory(prefix='conv-web-icons-') as temp:
        tmp = Path(temp)
        _render(chrome, tmp, 'icon-192', 192)
        _render(chrome, tmp, 'icon-512', 512)
        _render(chrome, tmp, 'icon-maskable-512', 512, maskable=True)
        _render(chrome, tmp, 'apple-touch-icon', 180, folder=PUBLIC)
    stale = OUT / 'apple-touch-icon.png'
    if stale.exists():
        stale.unlink()
    print('OK : icones PWA et favicon generes')


if __name__ == '__main__':
    main()
