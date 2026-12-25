# -*- coding: utf-8 -*-
"""Generate the PWA conversion core from convertisseur.html.

The HTML page remains the source of truth until the PWA proves parity.
This script extracts the six mapping tables, CAPS_SWAP, convertSmart and
detectDir, then writes apps/web/src/core/generated.ts.

Usage:
  python tools/gen_web_core.py
  python tools/gen_web_core.py --check
"""
import re
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
HTML_FILE = ROOT / 'convertisseur.html'
OUT_FILE = ROOT / 'apps' / 'web' / 'src' / 'core' / 'generated.ts'
TABLES = ('FR_TO_HE', 'HE_TO_FR', 'EN_TO_HE', 'HE_TO_EN', 'QW_TO_AZ', 'AZ_TO_QW')


def _extract_object(text, name):
    marker = 'const %s = ' % name
    pos = text.find(marker)
    if pos < 0:
        raise SystemExit('const %s introuvable dans %s' % (name, HTML_FILE))
    start = text.find('{', pos + len(marker))
    if start < 0:
        raise SystemExit('objet %s invalide' % name)
    depth = 0
    quote = None
    escaped = False
    for i in range(start, len(text)):
        ch = text[i]
        if quote:
            if escaped:
                escaped = False
            elif ch == '\\':
                escaped = True
            elif ch == quote:
                quote = None
            continue
        if ch in ("'", '"', '`'):
            quote = ch
        elif ch == '{':
            depth += 1
        elif ch == '}':
            depth -= 1
            if depth == 0:
                return text[start:i + 1]
    raise SystemExit('objet %s non termine' % name)


def _extract_function(text, name):
    pattern = r'function %s\([^)]*\) \{.*?^\}' % name
    match = re.search(pattern, text, re.M | re.S)
    if not match:
        raise SystemExit('fonction %s introuvable dans %s' % (name, HTML_FILE))
    return match.group(0)


def build():
    text = HTML_FILE.read_text(encoding='utf-8')
    parts = [
        '// Fichier GENERE depuis convertisseur.html par tools/gen_web_core.py.',
        '// Ne pas modifier a la main : lancer `python tools/gen_web_core.py`.',
        '// Tant que la parite PWA/HTML n\'est pas prouvee, convertisseur.html',
        '// reste la source de verite des tables et de la conversion.',
        '',
        "export type ConversionDirection = 'toHe' | 'toFr';",
        '',
    ]
    for name in TABLES:
        obj = _extract_object(text, name)
        parts.append('export const %s: Readonly<Record<string, string>> = %s;'
                     % (name, obj))
        parts.append('')
    caps = _extract_object(text, 'CAPS_SWAP')
    parts.append('export const CAPS_SWAP: Readonly<Record<string, string>> = %s;'
                 % caps)
    parts.append('')
    smart = _extract_function(text, 'convertSmart')
    smart = smart.replace(
        'function convertSmart(text, fullMap, swapCaps, toFrench) {',
        'export function convertSmart(\n'
        '  text: string,\n'
        '  fullMap: Readonly<Record<string, string>>,\n'
        '  swapCaps: Readonly<Record<string, string>> | null,\n'
        '  toFrench: boolean,\n'
        '): string {',
        1,
    )
    smart = smart.replace(
        'ch in swapCaps ? swapCaps[ch] : ch',
        'swapCaps && ch in swapCaps ? swapCaps[ch] : ch',
    )
    smart = smart.replace('const capsTok = tok => {',
                          'const capsTok = (tok: string) => {')
    smart = smart.replace('.map(tok => {', '.map((tok: string) => {')
    smart = smart.replace('/g, tok => [', '/g, (tok: string) => [')
    parts.append(smart)
    parts.append('')
    detect = _extract_function(text, 'detectDir')
    detect = detect.replace(
        'function detectDir(text) {',
        'export function detectDir(text: string): ConversionDirection {',
        1,
    )
    parts.append(detect)
    parts.append('')
    return '\n'.join(parts)


def main():
    generated = build()
    if '--check' in sys.argv[1:]:
        if not OUT_FILE.exists():
            print('ERREUR : %s manque (lancer tools/gen_web_core.py)' % OUT_FILE)
            return 1
        current = OUT_FILE.read_text(encoding='utf-8')
        if current != generated:
            print('ERREUR : %s n\'est pas a jour' % OUT_FILE)
            return 1
        print('OK : coeur web synchronise avec convertisseur.html')
        return 0
    OUT_FILE.parent.mkdir(parents=True, exist_ok=True)
    OUT_FILE.write_text(generated, encoding='utf-8', newline='\n')
    print('OK : %s genere' % OUT_FILE.relative_to(ROOT))
    return 0


if __name__ == '__main__':
    raise SystemExit(main())
