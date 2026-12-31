# -*- coding: utf-8 -*-
"""Contracts for the modern PWA (core generation, icons, manifest, offline).

The Node test suite lives in apps/web and is run separately by CI. This
stdlib script keeps the source-of-truth link and PWA assets verifiable even
when npm dependencies are not installed.
"""
import struct
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent
WEB = ROOT / 'apps' / 'web'
FAILED = []


def check(label, ok):
    if ok:
        print('PASS %s' % label)
    else:
        print('FAIL %s' % label)
        FAILED.append(label)


def read(path):
    return path.read_text(encoding='utf-8')


def png_size(path):
    data = path.read_bytes()[:24]
    if len(data) < 24 or data[:8] != b'\x89PNG\r\n\x1a\n':
        raise ValueError('%s n est pas un PNG' % path)
    return struct.unpack('>II', data[16:24])


def main():
    core = WEB / 'src' / 'core' / 'generated.ts'
    result = subprocess.run(
        [sys.executable, str(ROOT / 'tools' / 'gen_web_core.py'), '--check'],
        cwd=str(ROOT), capture_output=True, text=True,
    )
    check('coeur web a jour', result.returncode == 0)
    if result.returncode != 0:
        print(result.stdout.strip())
        print(result.stderr.strip())

    source = read(core)
    for token in ('export const FR_TO_HE', 'export const HE_TO_FR',
                  'export const EN_TO_HE', 'export const HE_TO_EN',
                  'export const QW_TO_AZ', 'export const AZ_TO_QW',
                  'export const CAPS_SWAP', 'export function convertSmart',
                  'export function detectDir'):
        check('coeur : %s' % token, token in source)
    check('coeur : pas de balise HTML', '<script' not in source)

    cfg = read(WEB / 'vite.config.ts')
    for token in ('VitePWA', 'registerType: \'autoUpdate\'',
                  'icons/icon-192.png', 'icons/icon-512.png',
                  'icons/icon-maskable-512.png', 'purpose: \'maskable\'',
                  'navigateFallback: \'index.html\'',
                  'globPatterns'):
        check('PWA : %s' % token, token in cfg)
    check('PWA : version issue de la page',
          "convertisseur.html" in cfg and 'APP_VERSION' in cfg)
    check('PWA : pas de telechargement distant', 'http://' not in cfg
          and 'https://' not in cfg)

    index = read(WEB / 'index.html')
    for token in ('lang="fr"', 'name="viewport"', 'favicon.svg',
                  'apple-touch-icon.png', 'apple-mobile-web-app-capable',
                  'Content-Security-Policy'):
        check('page web : %s' % token, token in index)
    check('page web : pas de ressource distante',
          'http://' not in index and 'https://' not in index)
    check('page web : aucun script inline',
          '<script>' not in index and '<script ' not in index.replace('<script type="module" src=', ''))

    main_tsx = read(WEB / 'src' / 'main.tsx')
    check('service worker enregistre',
          'serviceWorker' in main_tsx and '.register(' in main_tsx)
    check('service worker sans cache HTTP',
          "updateViaCache: 'none'" in main_tsx)

    favicon = WEB / 'public' / 'favicon.svg'
    check('favicon identique a logo.svg',
          favicon.exists() and favicon.read_bytes() == (ROOT / 'logo.svg').read_bytes())

    expected = {
        WEB / 'public' / 'icons' / 'icon-192.png': (192, 192),
        WEB / 'public' / 'icons' / 'icon-512.png': (512, 512),
        WEB / 'public' / 'icons' / 'icon-maskable-512.png': (512, 512),
        WEB / 'public' / 'apple-touch-icon.png': (180, 180),
    }
    for path, size in expected.items():
        try:
            actual = png_size(path)
        except (OSError, ValueError) as exc:
            check('icone %s' % path.name, False)
            print(str(exc))
            continue
        check('icone %s %sx%s' % (path.name, size[0], size[1]), actual == size)

    package = read(WEB / 'package.json')
    for token in ('"build"', '"test"', '"typecheck"', '"dev"'):
        check('web package : %s' % token, token in package)
    check('web lockfile present', (WEB / 'package-lock.json').exists())

    if FAILED:
        print('ECHEC : %d controle(s)' % len(FAILED))
        return 1
    print('OK : PWA (coeur, manifeste, icones, hors ligne)')
    return 0


if __name__ == '__main__':
    raise SystemExit(main())
