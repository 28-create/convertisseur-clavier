# -*- coding: utf-8 -*-
"""Genere les visuels obligatoires pour le Chrome Web Store / Edge Add-ons :
  - store/assets/screenshot-1280x800.png (capture reelle de l'interface)
  - store/assets/tile-440x280.png (tuile promotionnelle)

Utilise Chrome/Edge headless pour le rendu exact (aucune ressource reseau).
Usage : python tools/gen_store_assets.py
"""
import os
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
OUT_DIR = ROOT / 'store' / 'assets'

TILE_HTML = """<!DOCTYPE html>
<html lang="fr"><head><meta charset="utf-8"><style>
*{box-sizing:border-box;margin:0;padding:0}
body{width:440px;height:280px;overflow:hidden;
  background:linear-gradient(135deg,#1e3a8a 0%,#2563eb 52%,#4f46e5 100%);
  font-family:"Segoe UI",system-ui,-apple-system,sans-serif;
  color:#fff;display:flex;flex-direction:column;justify-content:space-between;padding:26px 28px}
.top{display:flex;align-items:center;gap:14px}
.logo{width:52px;height:52px;border-radius:14px;background:#fff;
  display:flex;align-items:center;justify-content:center;
  color:#2563eb;font-size:24px;font-weight:800;box-shadow:0 8px 22px rgba(15,23,42,.25)}
.title{font-size:21px;font-weight:800;letter-spacing:-.02em;line-height:1.15}
.sub{font-size:12.5px;opacity:.9;margin-top:3px}
.card{background:rgba(255,255,255,.14);border:1px solid rgba(255,255,255,.28);
  border-radius:14px;padding:14px 16px;display:flex;align-items:center;justify-content:space-between;gap:10px}
.chip{background:#fff;color:#0f172a;border-radius:9px;padding:8px 12px;font-size:15px;font-weight:700}
.arr{font-size:20px;font-weight:700;opacity:.95}
.foot{display:flex;justify-content:space-between;align-items:center;font-size:12px;opacity:.92}
.pill{background:rgba(255,255,255,.18);padding:4px 10px;border-radius:999px;font-weight:600}
</style></head><body>
<div class="top">
  <div class="logo">A&#x05D0;</div>
  <div>
    <div class="title">Convertisseur Clavier</div>
    <div class="sub">AZERTY / QWERTY &#x21C4; H&#x00E9;breu</div>
  </div>
</div>
<div class="card">
  <div class="chip">&#x05E0;&#x05DD;&#x05DE;&#x05D7;&#x05DD;&#x05D5;&#x05E8;</div>
  <div class="arr">&#x2192;</div>
  <div class="chip">bonjour</div>
</div>
<div class="foot">
  <span class="pill">100 % local &#x00B7; sans serveur</span>
  <span>Chrome &amp; Edge</span>
</div>
</body></html>
"""


def find_browser():
    for name in ('google-chrome', 'chromium', 'chromium-browser', 'msedge', 'msedge.exe'):
        found = shutil.which(name)
        if found:
            return found
    return None


def shot(browser, url, out_path, width, height):
    cmd = [
        browser,
        '--headless=new',
        '--disable-gpu',
        '--no-sandbox',
        '--hide-scrollbars',
        '--force-device-scale-factor=1',
        '--window-size=%d,%d' % (width, height),
        '--screenshot=%s' % str(out_path),
        url,
    ]
    r = subprocess.run(cmd, capture_output=True, text=True, timeout=30)
    if r.returncode != 0 or not out_path.is_file():
        raise RuntimeError('capture echouee : %s' % (r.stderr or '')[:200])


def main():
    browser = find_browser()
    if not browser:
        raise SystemExit('Chrome/Chromium/Edge introuvable pour generer les visuels store.')
    OUT_DIR.mkdir(parents=True, exist_ok=True)
    # 1. Capture 1280x800 de la vraie page avec un exemple concret precharge.
    page_url = (ROOT / 'convertisseur.html').as_uri() + (
        '#text=Bonjour%20tout%20le%20monde%2C%20qkuo%20kfuko%20!'
    )
    shot(browser, page_url, OUT_DIR / 'screenshot-1280x800.png', 1280, 800)

    # 2. Tuile promotionnelle 440x280.
    with tempfile.NamedTemporaryFile('w', suffix='.html', encoding='utf-8', delete=False) as tf:
        tf.write(TILE_HTML)
        tile_html = Path(tf.name)
    try:
        shot(browser, tile_html.as_uri(), OUT_DIR / 'tile-440x280.png', 440, 280)
    finally:
        try:
            tile_html.unlink()
        except OSError:
            pass
    print('OK : visuels store generes dans %s' % OUT_DIR)
    return 0


if __name__ == '__main__':
    raise SystemExit(main())
