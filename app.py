# -*- coding: utf-8 -*-
r"""Application Windows : la page convertisseur dans une fenetre native.

Dev (fenetre) :  python app.py [fichier.txt]
Build (.exe)   :  python build_exe.py  (nom versionne : dist\ConvertisseurClavier-X.Y.Z.exe)
Necessite le runtime WebView2 (present par defaut sur Windows 11
et la plupart des Windows 10 a jour).

Verbes pour le menu contextuel et les touches globales :
  app.py fichier.txt           ouvre la fenetre avec le contenu precharge
  app.py --convert-clipboard   convertit le presse-papiers, sans fenetre
                               (selectionnez dans Word/navigateur : Ctrl+C,
                               touche globale, Ctrl+V)
  app.py --convert-file f.txt  convertit un fichier texte vers
                               f.converti.txt, sans fenetre
  app.py --paste-watch         surveille le presse-papiers et propose la
                               conversion avant Ctrl+V (zone de notification)
  app.py --paste-stop          arrete la surveillance en cours

La logique de conversion vient de fix-presse-papiers.py (lui-meme
genere depuis convertisseur.html) : aucune table dupliquee ici.
"""
import os
import sys

from win32_clip import win32_clip as _win32_clip

APP_TITLE = 'Convertisseur Clavier Latin ⇄ Hébreu'
HTML_NAME = 'convertisseur.html'
FIX_NAME = 'fix-presse-papiers.py'
# Limite de prechargement (texte injecte dans la fenetre apres chargement).
MAX_PRELOAD = 100000
# Seuil de prechargement via fragment #text= en mode fenetre d'application
# navigateur (au-dela, repli pywebview + preload_js sans limite de taille).
MAX_HASH_PRELOAD = 8000

# Page de chargement minimale : s'affiche instantanement pour que la fenetre
# soit visible sans attendre l'initialisation complete de WebView2 (~2-3 s).
# Une fois visible, cmd_gui navigue vers convertisseur.html.
LOADING_HTML = ('<!DOCTYPE html><html lang="fr"><head><meta charset="utf-8">'
                '<title>Convertisseur Clavier</title></head>'
                '<body style="font-family:system-ui,sans-serif;'
                'display:flex;flex-direction:column;align-items:center;'
                'justify-content:center;height:100vh;margin:0;'
                'background:#f4f6fb;color:#0b1f3a;">'
                '<div style="font-size:1.2rem;font-weight:600;">'
                'Convertisseur Clavier</div>'
                '<div style="margin-top:.75rem;color:#475569;">Chargement...</div>'
                '</body></html>')


def bundle_dir():
    # PyInstaller (onefile et onedir) : fichiers embarques sous sys._MEIPASS
    # (_internal pour un build --onedir) ; sinon : dossier de ce script.
    if getattr(sys, '_MEIPASS', None):
        return sys._MEIPASS
    return os.path.dirname(os.path.abspath(__file__))


def page_path():
    return os.path.join(bundle_dir(), HTML_NAME)


def load_fix():
    # Charge fix-presse-papiers.py malgre le tiret (import classique
    # impossible) : la conversion reste definie a un seul endroit.
    import importlib.util
    path = os.path.join(bundle_dir(), FIX_NAME)
    if not os.path.exists(path):
        here = os.path.dirname(os.path.abspath(__file__))
        path = os.path.join(here, FIX_NAME)
    spec = importlib.util.spec_from_file_location('fix_presse_papiers', path)
    if spec is None or spec.loader is None:
        raise SystemExit('Introuvable : %s' % path)
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


def read_text_file(path, max_bytes=0):
    # Fichiers Windows : UTF-16 BOM, puis UTF-8 (avec ou sans BOM), sinon ANSI.
    # ANSI : cp1255 (hebreu Windows) uniquement si le decodage donne un
    # texte majoritairement hebreu sans melanger lettres hebraiques et
    # minuscules ASCII dans un meme mot (sinon "ete"/"a cote" en cp1252
    # serait pris a tort pour de l'hebreu) ; repli cp1252 sans plantage.
    import re
    if max_bytes and os.path.getsize(path) > max_bytes:
        return ''
    with open(path, 'rb') as f:
        raw = f.read()
    if raw.startswith((b'\xff\xfe', b'\xfe\xff')):
        try:
            return raw.decode('utf-16')
        except (UnicodeDecodeError, ValueError):
            pass
    for enc in ('utf-8-sig', 'utf-8'):
        try:
            return raw.decode(enc)
        except (UnicodeDecodeError, ValueError):
            continue
    try:
        he = raw.decode('cp1255')
    except (UnicodeDecodeError, ValueError):
        he = ''
    heb = sum(1 for ch in he if '\u05d0' <= ch <= '\u05ea')
    lat = sum(1 for ch in he if ch.isascii() and ch.isalpha())
    mixed_word = bool(re.search(
        r'(?:[\u05d0-\u05ea][a-z]|[a-z][\u05d0-\u05ea])', he))
    if heb and heb > lat and not mixed_word:
        return he
    return raw.decode('cp1252', errors='replace')


def convert_text(mod, text, layout, direction, mode, latin_dir):
    if mode == 'latin':
        out = mod.convert(text, mod.LATIN_MAPS[latin_dir])
        return out, 'latin %s' % latin_dir
    to_he, to_fr = mod.MAPS[layout]
    direction = mod.autodir(text) if direction == 'auto' else direction
    to_french = direction == 'toFr'
    full = to_fr if to_french else to_he
    swap = mod.CAPS_SWAP if layout == 'azerty' else None
    out = mod.convert_smart(text, full, swap, to_french)
    langue = {'azerty': 'francais', 'qwerty': 'anglais'}[layout]
    return out, '%s %s' % (langue, direction)


def show_msg(text, error=False):
    # Exe --noconsole : aucun affichage console possible. Un message
    # bloquant (MessageBox) n'est ouvert que pour une ERREUR : une
    # conversion reussie depuis le menu clic droit reste silencieuse
    # (le fichier .converti.txt apparait a cote de l'original) et ne
    # bloque jamais le processus.
    # En dev (console), simple print avec repli ASCII.
    if getattr(sys, 'frozen', False) and sys.platform == 'win32':
        if not error:
            return
        try:
            import ctypes
            ctypes.windll.user32.MessageBoxW(None, text, APP_TITLE, 0x30)
        except Exception:
            pass
        return
    try:
        print(text)
    except UnicodeEncodeError:
        print(text.encode('ascii', 'backslashreplace').decode('ascii'))


def cmd_clipboard(mod, args):
    if sys.platform == 'win32':
        try:
            clip_get, clip_set = _win32_clip()
        except Exception:
            clip_get, clip_set = mod.get_clipboard, mod.set_clipboard
    else:
        clip_get, clip_set = mod.get_clipboard, mod.set_clipboard
    try:
        src = clip_get()
    except Exception as e:
        show_msg('Lecture du presse-papiers impossible : %s' % e, error=True)
        return 1
    if not src:
        show_msg('Presse-papiers vide (ou texte manquant).', error=True)
        return 1
    out, tag = None, ''
    if args.mode == 'hebrew' and args.direction == 'auto':
        try:
            import lang_packs
            import paste_watch
            import smart_engine
            with open(page_path(), encoding='utf-8') as f:
                models = paste_watch.load_models(f.read())
            res = smart_engine.smart_convert(
                src, models, mod, args.layout,
                packs=lang_packs.load_all_installed(), explicit=True)
            if res.get('changed') and res.get('text'):
                out, tag = res['text'], res.get('label') or 'auto'
        except Exception:
            out = None
    if not out:
        out, tag = convert_text(mod, src, args.layout, args.direction,
                                args.mode, args.latin_dir)
    try:
        clip_set(out)
    except Exception as e:
        show_msg('Ecriture du presse-papiers impossible : %s' % e, error=True)
        return 1
    if not getattr(sys, 'frozen', False):
        show_msg('[%s] %s' % (tag, out))
    return 0


def cmd_file(mod, args):
    src_path = args.convert_file
    if not os.path.isfile(src_path):
        show_msg('Introuvable : %s' % src_path, error=True)
        return 1
    try:
        text = read_text_file(src_path)
    except OSError as e:
        show_msg('Lecture impossible : %s' % e, error=True)
        return 1
    if not text:
        show_msg('Fichier vide : %s' % src_path, error=True)
        return 1
    out, _tag = convert_text(mod, text, args.layout, args.direction,
                             args.mode, args.latin_dir)
    root, ext = os.path.splitext(src_path)
    if root.endswith('.converti'):
        dst_path = src_path
    else:
        dst_path = root + '.converti' + (ext or '.txt')
    tmp_path = None
    try:
        import tempfile
        dst_dir = os.path.dirname(os.path.abspath(dst_path)) or '.'
        fd, tmp_path = tempfile.mkstemp(prefix='.conv-', suffix='.tmp',
                                        dir=dst_dir)
        with os.fdopen(fd, 'w', encoding='utf-8') as f:
            f.write(out)
        os.replace(tmp_path, dst_path)
        tmp_path = None
    except OSError as e:
        if tmp_path:
            try:
                os.unlink(tmp_path)
            except OSError:
                pass
        show_msg('Ecriture impossible : %s' % e, error=True)
        return 1
    show_msg('Converti : %s' % dst_path)
    return 0


def preload_js(text):
    # Texte injecte APRES chargement de la page. On ne peut pas passer par
    # une URL : WebView2 refuse file://...?text=... (page d'erreur
    # chrome-error). json.dumps (ensure_ascii) rend un litteral JS sur et
    # supprime toute limite de longueur d'URL. doConvert() couvre aussi le
    # mode "sans conversion en direct" (l'evenement input ne suffit pas).
    import json
    return ("(() => { const i = document.getElementById('input');"
            " if (!i) return; i.value = %s;"
            " if (typeof doConvert === 'function') doConvert();"
            " else i.dispatchEvent(new Event('input', { bubbles: true })); })()"
            % json.dumps(text))


def bridge_js(bridge, open_section=None):
    """Injecte bridgeInfo et une ouverture de section dans la fenetre WebView2."""
    import json
    if not bridge or not bridge.get('port') or not bridge.get('token'):
        return ''
    port = int(bridge['port'])
    token = str(bridge['token'])
    if not (1024 <= port <= 65535 and len(token) >= 16):
        return ''
    parts = [
        "(() => { if (typeof setBridgeInfo === 'function') setBridgeInfo(%d, %s);"
        % (port, json.dumps(token))
    ]
    if open_section == 'shortcuts':
        parts.append(" if (typeof openShortcuts === 'function') openShortcuts();")
    parts.append(" })()")
    return ''.join(parts)


def start_splash():
    # Ecran de lancement Win32 (win32_splash) : purement visuel. Hors
    # Windows, ou si le module echoue, on renvoie None et rien ne change.
    try:
        import win32_splash
        return win32_splash.show(APP_TITLE, 'Chargement de la page...')
    except Exception:
        return None


def close_splash(splash):
    if splash is None:
        return
    try:
        splash.close()
    except Exception:
        pass


class LoadingFlow:
    """Sequence page de chargement -> vraie page -> injection du texte.

    Le clic droit / la touche globale ouvrent la fenetre avec un fichier a
    precharger : le texte ne peut etre injecte qu'une fois la vraie page
    chargee. La sequence est isolee de pywebview pour rester testable
    (test_app.py) sans ouvrir de fenetre : `window` expose seulement
    `load_url(url)` et `evaluate_js(js)`.

    L'evenement `loaded` de pywebview peut se declencher plusieurs fois et
    sur une page intermediaire (serveur local) : on ne se fie donc pas au
    nombre d'evenements, on verifie que le champ #input existe vraiment.
    """

    def __init__(self, page, preload_text=None, bridge=None, open_section=None):
        self.page = page
        self.preload_text = preload_text
        self.bridge = bridge
        self.open_section = open_section
        self.navigated = False
        self.preloaded = False

    def on_loaded(self, window):
        if not self.navigated:
            # Page de chargement affichee : on navigue vers la vraie page.
            self.navigated = True
            window.load_url(self.page)
            return
        if self.preloaded:
            return
        try:
            ready = bool(window.evaluate_js(
                "!!document.getElementById('input')"))
        except Exception:
            ready = False
        if not ready:
            return  # page intermediaire : attendre le vrai document
        self.preloaded = True
        bjs = bridge_js(self.bridge, self.open_section)
        if bjs:
            try:
                window.evaluate_js(bjs)
            except Exception:
                pass
        if self.preload_text:
            window.evaluate_js(preload_js(self.preload_text))


def find_app_browser():
    """Cherche Edge ou Chrome sur Windows pour ouvrir la page en mode --app.

    Evite le chargement de pythonnet / .NET CLR / WebView2 (~5-11 s) :
    Edge est deja pre-charge sur Windows 10/11 et ouvre la fenetre en ~200 ms.
    """
    if sys.platform != 'win32':
        return None
    import shutil
    env = os.environ
    roots = [
        env.get('ProgramFiles(x86)', r'C:\Program Files (x86)'),
        env.get('ProgramFiles', r'C:\Program Files'),
        env.get('LOCALAPPDATA', ''),
    ]
    rel_paths = (
        os.path.join('Microsoft', 'Edge', 'Application', 'msedge.exe'),
        os.path.join('Google', 'Chrome', 'Application', 'chrome.exe'),
    )
    for rel in rel_paths:
        for base in roots:
            if not base:
                continue
            cand = os.path.join(base, rel)
            if os.path.isfile(cand):
                return cand
    for name in ('msedge.exe', 'chrome.exe'):
        found = shutil.which(name)
        if found and os.path.isfile(found):
            return found
    return None


def read_bridge_info():
    """Lit bridge.json du guetteur actif (port 127.0.0.1 + jeton), ou None."""
    try:
        import json
        import paste_watch
        path = paste_watch.bridge_info_path()
        if not os.path.isfile(path):
            return None
        with open(path, encoding='utf-8') as f:
            data = json.load(f)
        port = int(data.get('port') or 0)
        token = str(data.get('token') or '')
        if 1024 <= port <= 65535 and len(token) >= 16:
            return {'port': port, 'token': token}
    except Exception:
        pass
    return None


def build_app_url(page, preload_text=None, bridge=None, open_section=None):
    """Construit l'URI file:/// pour le mode --app (ou None si texte > 8 Ko)."""
    from pathlib import Path
    from urllib.parse import quote
    url = Path(os.path.abspath(page)).as_uri()
    parts = []
    if preload_text:
        if len(preload_text) > MAX_HASH_PRELOAD:
            return None
        parts.append('text=' + quote(preload_text, safe=''))
    if bridge and bridge.get('port') and bridge.get('token'):
        parts.append('bridge=%d:%s' % (bridge['port'], quote(bridge['token'], safe='')))
    if open_section:
        parts.append('open=' + quote(str(open_section), safe=''))
    if parts:
        url = url + '#' + '&'.join(parts)
    return url


_APP_TITLE_PREFIXES = (
    'Convertisseur Clavier',
    'Keyboard Converter',
    '\u05de\u05de\u05d9\u05e8 \u05de\u05e7\u05dc\u05d3\u05ea',
)
_FOREIGN_TITLE_MARKERS = (
    'GitHub', '.pdf', 'Visual Studio Code', 'File Explorer',
    'Explorateur de fichiers', 'Google Chrome', 'Microsoft Edge', 'Mozilla Firefox',
)


def is_app_window_title(title):
    """Vrai uniquement pour une fenetre propre de l'application (pas un onglet GitHub/PDF)."""
    t = (title or '').strip()
    if not t or len(t) > 160:
        return False
    if not any(t.startswith(p) for p in _APP_TITLE_PREFIXES):
        return False
    low = t.lower()
    return not any(bad.lower() in low for bad in _FOREIGN_TITLE_MARKERS)


def focus_existing_window():
    """Ramene une fenetre Convertisseur Clavier deja ouverte au premier plan."""
    if sys.platform != 'win32':
        return False
    try:
        import ctypes
        u32 = ctypes.WinDLL('user32', use_last_error=True)
        WNDENUMPROC = ctypes.WINFUNCTYPE(ctypes.c_int, ctypes.c_void_p,
                                         ctypes.c_ssize_t)
        u32.EnumWindows.argtypes = [WNDENUMPROC, ctypes.c_ssize_t]
        u32.EnumWindows.restype = ctypes.c_int
        u32.IsWindowVisible.argtypes = [ctypes.c_void_p]
        u32.IsWindowVisible.restype = ctypes.c_int
        u32.GetWindowTextLengthW.argtypes = [ctypes.c_void_p]
        u32.GetWindowTextLengthW.restype = ctypes.c_int
        u32.GetWindowTextW.argtypes = [ctypes.c_void_p, ctypes.c_wchar_p,
                                       ctypes.c_int]
        u32.GetWindowTextW.restype = ctypes.c_int
        u32.IsIconic.argtypes = [ctypes.c_void_p]
        u32.IsIconic.restype = ctypes.c_int
        u32.ShowWindow.argtypes = [ctypes.c_void_p, ctypes.c_int]
        u32.SetForegroundWindow.argtypes = [ctypes.c_void_p]
        u32.SetForegroundWindow.restype = ctypes.c_int
        found = [None]

        def _cb(hwnd, _lp):
            if not u32.IsWindowVisible(hwnd):
                return 1
            n = u32.GetWindowTextLengthW(hwnd)
            if n <= 0 or n > 200:
                return 1
            buf = ctypes.create_unicode_buffer(n + 1)
            u32.GetWindowTextW(hwnd, buf, n + 1)
            if is_app_window_title(buf.value):
                found[0] = hwnd
                return 0
            return 1

        cb = WNDENUMPROC(_cb)
        u32.EnumWindows(cb, 0)
        hwnd = found[0]
        if not hwnd:
            return False
        if u32.IsIconic(hwnd):
            u32.ShowWindow(hwnd, 9)  # SW_RESTORE
        u32.SetForegroundWindow(hwnd)
        return True
    except Exception:
        return False


def open_fast(page, preload_text=None, open_section=None):
    """Ouverture rapide : fenetre deja ouverte (< 5 ms) ou Edge/Chrome --app."""
    if sys.platform != 'win32' or os.environ.get('CONVERTISSEUR_FORCE_WEBVIEW'):
        return False
    if not preload_text and not open_section and focus_existing_window():
        return True
    browser = find_app_browser()
    if not browser:
        return False
    bridge = read_bridge_info()
    url = build_app_url(page, preload_text, bridge=bridge, open_section=open_section)
    if not url:
        return False
    try:
        import subprocess
        subprocess.Popen([
            browser,
            '--app=' + url,
            '--window-size=1040,760',
            '--no-first-run',
            '--no-default-browser-check',
        ])
        return True
    except Exception:
        return False


def cmd_gui(preload_text=None, open_section=None):
    page = page_path()
    if not os.path.exists(page):
        show_msg('Introuvable : %s' % page, error=True)
        return 1
    if open_fast(page, preload_text, open_section=open_section):
        return 0
    # Repli pywebview (si Edge/Chrome absent ou texte > MAX_HASH_PRELOAD).
    splash = start_splash()
    try:
        import webview
    except ImportError:
        close_splash(splash)
        show_msg('pywebview manquant : pip install pywebview', error=True)
        return 1
    from pathlib import Path
    page_uri = Path(os.path.abspath(page)).as_uri()
    flow = LoadingFlow(page_uri, preload_text,
                       bridge=read_bridge_info(), open_section=open_section)
    window = webview.create_window(APP_TITLE, html=LOADING_HTML,
                                   width=980, height=780, min_size=(640, 520))
    window.events.loaded += (lambda: flow.on_loaded(window))
    if splash is not None:
        window.events.shown += (lambda: close_splash(splash))
    try:
        webview.start()
    except Exception as e:  # ex. WebView2 absent de la machine
        close_splash(splash)
        show_msg('Demarrage impossible (WebView2 requis sur Windows) : %s' % e,
                 error=True)
        return 1
    finally:
        close_splash(splash)
    return 0


def cmd_diagnostics():
    """Affiche un resume technique local (aucune donnee utilisateur ni presse-papiers)."""
    import platform
    import re
    ver = 'inconnue'
    try:
        with open(page_path(), encoding='utf-8') as f:
            m = re.search(r"const APP_VERSION = '([^']+)'", f.read())
            if m:
                ver = m.group(1)
    except OSError:
        pass
    bridge = read_bridge_info()
    try:
        import lang_packs
        packs = lang_packs.list_installed()
    except Exception:
        packs = []
    try:
        import paste_watch
        cfg_path = paste_watch.settings_path()
        diag_path = paste_watch.diagnostics_log_path()
    except Exception:
        cfg_path = ''
        diag_path = ''
    lines = [
        'Convertisseur Clavier — Diagnostic local (aucune donnee utilisateur)',
        'Version        : %s' % ver,
        'Plateforme     : %s %s (%s)' % (platform.system(), platform.release(), platform.machine()),
        'Python         : %s (frozen=%s)' % (platform.python_version(), getattr(sys, 'frozen', False)),
        'Navigateur app : %s' % (find_app_browser() or 'aucun (repli WebView2)'),
        'Pont guetteur  : %s' % ('actif (127.0.0.1:%d)' % bridge['port'] if bridge else 'inactif'),
        'Packs locaux   : %s' % (', '.join(packs) if packs else 'aucun'),
        'Reglages       : %s' % cfg_path,
        'Journal        : %s' % diag_path,
    ]
    show_msg('\n'.join(lines), error=False)
    return 0


def build_parser():
    import argparse
    ap = argparse.ArgumentParser(
        description='Convertisseur Clavier Latin/Hebreu (fenetre ou CLI).')
    ap.add_argument('fichier', nargs='?',
                    help='fichier texte a ouvrir dans la fenetre')
    ap.add_argument('--convert-clipboard', action='store_true',
                    help='convertit le presse-papiers, sans fenetre')
    ap.add_argument('--convert-file', metavar='FICHIER',
                    help='convertit un fichier vers FICHIER.converti.txt')
    ap.add_argument('--layout', default='azerty',
                    choices=['azerty', 'qwerty'])
    ap.add_argument('--direction', default='auto',
                    choices=['auto', 'toHe', 'toFr'])
    ap.add_argument('--mode', default='hebrew', choices=['hebrew', 'latin'],
                    help='hebrew = francais/anglais<->hebreu (defaut), '
                         'latin = QWERTY<->AZERTY')
    ap.add_argument('--latin-dir', default='toAz', choices=['toAz', 'toQw'])
    ap.add_argument('--paste-watch', action='store_true',
                    help='surveille le presse-papiers et propose la '
                         'conversion avant Ctrl+V (icone de notification)')
    ap.add_argument('--paste-stop', action='store_true',
                    help='arrete la surveillance du presse-papiers')
    ap.add_argument('--list-langs', action='store_true',
                    help='liste les packs de langues optionnels')
    ap.add_argument('--install-lang', metavar='ID',
                    help='telecharge et installe un pack de langue (ex: ru, ar, el)')
    ap.add_argument('--remove-lang', metavar='ID',
                    help='supprime un pack de langue installe')
    ap.add_argument('--diagnostics', action='store_true',
                    help='affiche le diagnostic technique local (sans texte utilisateur)')
    return ap


def cmd_lang_packs(args):
    import lang_packs
    if args.list_langs:
        installed = set(lang_packs.list_installed())
        for e in lang_packs.CATALOG:
            st = 'installe' if e['id'] in installed else 'disponible'
            show_msg('%-4s %-20s [%s]' % (e['id'], e['name']['fr'], st))
        return 0
    if args.install_lang:
        try:
            p = lang_packs.download_pack(args.install_lang)
            show_msg('Pack installe : %s (%s)' % (p['id'], p['nativeName']))
            return 0
        except Exception as e:
            show_msg('Installation impossible : %s' % e, error=True)
            return 1
    if args.remove_lang:
        try:
            ok = lang_packs.remove_pack(args.remove_lang)
            show_msg('Pack supprime : %s' % args.remove_lang if ok
                     else 'Pack absent : %s' % args.remove_lang)
            return 0
        except Exception as e:
            show_msg('Suppression impossible : %s' % e, error=True)
            return 1
    return 0


def main(argv=None):
    raw = sys.argv[1:] if argv is None else list(argv)
    # Chemins rapides sans importer argparse (~25-35 ms gagnes au demarrage).
    if not raw:
        return cmd_gui(None)
    if raw == ['--paste-stop']:
        import paste_watch
        return paste_watch.run_stop()
    if raw == ['--convert-clipboard']:
        class _FastClipArgs:
            layout = 'azerty'
            direction = 'auto'
            mode = 'hebrew'
            latin_dir = 'toAz'
        return cmd_clipboard(load_fix(), _FastClipArgs())
    args = build_parser().parse_args(raw)
    if args.paste_stop:
        import paste_watch
        return paste_watch.run_stop()
    if args.diagnostics:
        return cmd_diagnostics()
    if args.list_langs or args.install_lang or args.remove_lang:
        return cmd_lang_packs(args)
    if args.paste_watch:
        import paste_watch
        return paste_watch.run(page_path(),
                               os.path.join(bundle_dir(), 'app.ico'),
                               load_fix())
    if args.convert_clipboard:
        return cmd_clipboard(load_fix(), args)
    if args.convert_file:
        return cmd_file(load_fix(), args)
    preload = None
    if args.fichier:
        if os.path.isfile(args.fichier):
            try:
                text = read_text_file(args.fichier, max_bytes=MAX_PRELOAD * 4)
            except OSError:
                text = ''
            if text and len(text) <= MAX_PRELOAD:
                preload = text
        # Dossier ou fichier illisible : simple ouverture de la fenetre.
    return cmd_gui(preload)


if __name__ == '__main__':
    sys.exit(main())
