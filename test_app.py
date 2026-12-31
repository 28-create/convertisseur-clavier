# -*- coding: utf-8 -*-
"""Test anti-derive de app.py : lecture des fichiers texte (encodages
Windows), injection du contenu precharge (menu clic droit / touche), et
verbes CLI reutilises par l'installeur.

Le prechargement a deja regresse une fois : WebView2 refuse une URL
file://...?text=... (il affiche une page d'erreur), d'ou l'injection du
texte apres chargement (voir app.preload_js).

Usage : python test_app.py   (exit 0 = OK, exit 1 = derive detectee)
"""
import importlib.util
import json
import os
import re
import shutil
import sys
import tempfile

import app

results = []


def check(name, cond, detail=''):
    results.append((name, bool(cond), detail))
    print('%s %s %s' % ('PASS' if cond else 'FAIL', name, detail))


def load_fix():
    spec = importlib.util.spec_from_file_location(
        'fix_pp', 'fix-presse-papiers.py')
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


def main():
    ok = True

    # 1. lecture des fichiers : UTF-8 (BOM ou non), cp1255 (hebreu ANSI
    #    Windows), cp1252 (Bloc-notes FR). Un fichier hebreu cp1255 doit
    #    se lire comme de l'hebreu, pas comme du cp1252 accentue.
    cases = [
        ('utf8.txt', 'nous avons mang\u00e9', 'utf-8', 'utf-8'),
        ('utf8bom.txt', '\u05e9\u05dc\u05d5\u05dd \u05e2\u05d5\u05dc\u05dd',
         'utf-8-sig', 'utf-8-bom'),
        ('he1255.txt', '\u05e0\u05dd\u05de\u05d7\u05dd\u05d5\u05e8',
         'cp1255', 'cp1255'),
        ('fr1252.txt', '\u00e9l\u00e8ve fran\u00e7ais \u0153uvre',
         'cp1252', 'cp1252'),
        ('utf16.txt', 'Bonjour \u05e9\u05dc\u05d5\u05dd',
         'utf-16', 'utf-16'),
        ('fr1252_ete.txt', '\u00e9t\u00e9', 'cp1252', 'cp1252-court-ete'),
        ('fr1252_cote.txt', '\u00e0 c\u00f4t\u00e9', 'cp1252', 'cp1252-court-cote'),
        ('fr1252_age.txt', '\u00e2g\u00e9', 'cp1252', 'cp1252-court-age'),
    ]
    tmp = tempfile.mkdtemp(prefix='conv_app_')
    try:
        for name, txt, enc, label in cases:
            path = os.path.join(tmp, name)
            with open(path, 'wb') as f:
                f.write(txt.encode(enc))
            check('lecture %s' % label, app.read_text_file(path) == txt)
        big_p = os.path.join(tmp, 'big.txt')
        with open(big_p, 'wb') as f:
            f.write(b'a' * 2048)
        check('lecture bornee max_bytes',
              app.read_text_file(big_p, max_bytes=1024) == '')
        conv_p = os.path.join(tmp, 'note.converti.txt')
        with open(conv_p, 'w', encoding='utf-8') as f:
            f.write('qkuo')
        rc = app.cmd_file(load_fix(), app.build_parser().parse_args(
            ['--convert-file', conv_p]))
        with open(conv_p, encoding='utf-8') as f:
            got_conv = f.read()
        check('cmd_file atomique sur .converti.txt',
              rc == 0 and got_conv == '\u05e9\u05dc\u05d5\u05dd', ascii(got_conv))
    finally:
        shutil.rmtree(tmp, ignore_errors=True)

    # 2. injection : json.dumps (ensure_ascii) doit rendre un litteral JS
    #    sur (guillemets, antislash, </script>, sauts de ligne, U+2028) et
    #    l'appel de doConvert() doit couvrir le mode sans conversion directe.
    durs = ['a"b', "c'd", 'e\\f', '</script>', 'l1\nl2', 'u\u2028v', '']
    for t in durs:
        js = app.preload_js(t)
        m = re.search(r'i\.value = ("(?:[^"\\]|\\.)*");', js)
        check('injection %s' % ascii(t),
              bool(m) and json.loads(m.group(1)) == t
              and 'doConvert()' in js and '?text=' not in js)

    # 3. verbes CLI (formes exactes du menu clic droit / des touches)
    ap = app.build_parser()
    a = ap.parse_args(['--convert-file', 'x.txt', '--layout', 'qwerty'])
    check('verbe --convert-file',
          a.convert_file == 'x.txt' and a.layout == 'qwerty')
    b = ap.parse_args(['C:\\un\\fichier.txt'])
    check('verbe fichier (ouvrir)',
          b.fichier.endswith('fichier.txt') and not b.convert_file)
    c = ap.parse_args(['--convert-clipboard', '--direction', 'toFr'])
    check('verbe --convert-clipboard',
          c.convert_clipboard and c.direction == 'toFr')
    d = ap.parse_args(['--paste-watch'])
    check('verbe --paste-watch', d.paste_watch and not d.paste_stop)
    e = ap.parse_args(['--paste-stop'])
    check('verbe --paste-stop', e.paste_stop and not e.paste_watch)
    f = ap.parse_args(['--list-langs'])
    check('verbe --list-langs', f.list_langs and not f.install_lang)
    g = ap.parse_args(['--install-lang', 'ru'])
    check('verbe --install-lang', g.install_lang == 'ru')
    h = ap.parse_args(['--remove-lang', 'ru'])
    check('verbe --remove-lang', h.remove_lang == 'ru')

    # 4. conversion via fix-presse-papiers.py (source unique, aucune table
    #    dupliquee dans app.py)
    mod = load_fix()
    out, tag = app.convert_text(mod, 'nous', 'azerty', 'auto', 'hebrew', 'toAz')
    check('conversion FR->HE',
          bool(out) and all('\u0590' <= ch <= '\u05ff' for ch in out),
          '%s %s' % (tag, ascii(out)))
    lat, tag = app.convert_text(mod, 'qkuo', 'azerty', 'auto', 'latin', 'toAz')
    check('conversion QWERTY->AZERTY',
          lat == mod.convert('qkuo', mod.LATIN_MAPS['toAz']) and lat != 'qkuo',
          '%s %s' % (tag, ascii(lat)))

    # 5. Ecran de lancement : module autonome (ni tkinter ni .NET), inactif
    #    hors Windows, et sans effet si l'affichage echoue (la fenetre reelle
    #    doit s'ouvrir quand meme).
    import win32_splash
    with open('win32_splash.py', encoding='utf-8') as f:
        splash_src = f.read()
    check('win32_splash sans dependance',
          'import tkinter' not in splash_src
          and 'webview' not in splash_src
          and 'ctypes' in splash_src)
    check('win32_splash inactif hors Windows',
          win32_splash.IS_WINDOWS == (sys.platform == 'win32'))
    check('win32_splash : dispatcher module + DeleteObject',
          '_dispatch_wndproc' in splash_src and 'g32.DeleteObject(' in splash_src)
    if not win32_splash.IS_WINDOWS:
        check('splash sans effet hors Windows',
              win32_splash.Splash('test').show() is False)
    else:
        # Non-regression P0 : deux instances consecutives ne doivent pas
        # provoquer d'UAF sur WNDCLASSW.lpfnWndProc.
        s1 = win32_splash.show('Test 1', 'init')
        app.close_splash(s1)
        s2 = win32_splash.show('Test 2', 'init')
        app.close_splash(s2)
        check('splash : deux cycles show/close sans UAF', True)
    app_src = open('app.py', encoding='utf-8').read()
    check('app.py : ecran de lancement branche',
          'start_splash()' in app_src and 'close_splash(splash)' in app_src
          and 'window.events.shown' in app_src and 'finally:' in app_src)

    def boom(*_args, **_kwargs):
        raise RuntimeError('affichage impossible')

    original = win32_splash.show
    win32_splash.show = boom
    try:
        check('start_splash robuste', app.start_splash() is None)
    finally:
        win32_splash.show = original
    app.close_splash(None)
    check('close_splash(None) sans erreur', True)

    # 6. Page de chargement : aucune ressource reseau, et sequence
    #    page -> vraie page -> preload robuste aux evenements en trop
    #    (pywebview peut signaler une page intermediaire sans #input).
    check('page de chargement sans ressource http',
          'http://' not in app.LOADING_HTML
          and 'https://' not in app.LOADING_HTML)

    class FakeWindow:
        def __init__(self, has_input=False, fail=False):
            self.urls = []
            self.scripts = []
            self.has_input = has_input
            self.fail = fail

        def load_url(self, url):
            self.urls.append(url)

        def evaluate_js(self, js):
            if js == "!!document.getElementById('input')":
                if self.fail:
                    raise RuntimeError('pas de document')
                return self.has_input
            self.scripts.append(js)
            return None

    flow = app.LoadingFlow('page.html', 'qkuo')
    win = FakeWindow()
    flow.on_loaded(win)
    check('LoadingFlow : navigation une seule fois',
          win.urls == ['page.html'] and not win.scripts)
    flow.on_loaded(win)  # page intermediaire : pas encore de #input
    check('LoadingFlow : page intermediaire ignoree',
          win.scripts == [] and not flow.preloaded)
    win.has_input = True
    flow.on_loaded(win)
    check('LoadingFlow : preload sur la vraie page',
          len(win.scripts) == 1 and 'qkuo' in win.scripts[0]
          and flow.preloaded)
    flow.on_loaded(win)
    check('LoadingFlow : pas de preload en double',
          len(win.scripts) == 1 and len(win.urls) == 1)
    crashed = FakeWindow(has_input=True, fail=True)
    flow2 = app.LoadingFlow('page.html')
    flow2.on_loaded(crashed)
    flow2.on_loaded(crashed)  # evaluate_js leve : aucun crash attendu
    check('LoadingFlow : evaluate_js en erreur sans crash',
          not flow2.preloaded and crashed.urls == ['page.html'])

    # 7. Ouverture rapide (mode --app navigateur + URI #text=).
    u_plain = app.build_app_url('convertisseur.html')
    check('build_app_url : URI file:///',
          u_plain.startswith('file:///') and u_plain.endswith('convertisseur.html'))
    u_pre = app.build_app_url('convertisseur.html', 'qkuo !')
    check('build_app_url : fragment #text=',
          u_pre is not None and '#text=qkuo%20%21' in u_pre)
    u_br = app.build_app_url('convertisseur.html', bridge={'port': 51234, 'token': 'abc123456789012345'}, open_section='shortcuts')
    check('build_app_url : bridge + open_section',
          u_br is not None and 'bridge=51234:' in u_br and 'open=shortcuts' in u_br)
    check('build_app_url : trop long -> None (repli pywebview)',
          app.build_app_url('convertisseur.html', 'a' * (app.MAX_HASH_PRELOAD + 1)) is None)
    check('app.py : ouverture rapide branchee',
          'open_fast(' in app_src and 'focus_existing_window' in app_src
          and 'find_app_browser' in app_src)
    check('is_app_window_title : accepte la vraie fenetre',
          app.is_app_window_title('Convertisseur Clavier Latin \u21c4 H\u00e9breu')
          and app.is_app_window_title('Keyboard Converter'))
    check('is_app_window_title : rejette GitHub / PDF / navigateur',
          not app.is_app_window_title('Convertisseur Clavier - GitHub - Google Chrome')
          and not app.is_app_window_title('Guide Utilisateur - Convertisseur Clavier.pdf')
          and not app.is_app_window_title('Convertisseur Clavier - Visual Studio Code'))
    bjs = app.bridge_js({'port': 51234, 'token': 'abc123456789012345'}, open_section='shortcuts')
    check('bridge_js : injecte setBridgeInfo + openShortcuts en mode WebView2',
          'setBridgeInfo(51234,' in bjs and 'openShortcuts()' in bjs)
    d_args = ap.parse_args(['--diagnostics'])
    check('verbe --diagnostics', d_args.diagnostics)

    for name, passed, *_ in results:
        if not passed:
            ok = False
    print('OK : app.py (lecture, injection, verbes)' if ok
          else 'ECHEC : voir ci-dessus')
    return 0 if ok else 1


if __name__ == '__main__':
    sys.exit(main())
