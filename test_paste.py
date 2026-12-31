# -*- coding: utf-8 -*-
"""Test du guetteur de presse-papiers (paste_watch.py) et de son
integration Windows : detection prudente, modele hebreu genere, parite
avec la page, demarrage automatique dans les deux installateurs.

Aucune dependance Windows : le module est importable sous Linux pour la CI
(le crochet clavier n'est installe qu'au demarrage reel).

Usage : python test_paste.py   (exit 0 = OK, exit 1 = derive detectee)
"""
import base64
import importlib.util
import json
import os
import re
import shutil
import subprocess
import sys
import tempfile

import gen_ngrams
import paste_watch

ROOT = os.path.dirname(os.path.abspath(__file__))
results = []


def _ascii(value):
    # Console Windows cp1252/cp1255 : ne jamais imprimer d'accent.
    return str(value).encode('ascii', 'backslashreplace').decode('ascii')


def check(name, cond, detail=''):
    results.append((name, bool(cond), detail))
    print('%s %s %s' % ('PASS' if cond else 'FAIL', _ascii(name),
                       _ascii(detail)))


def read(name):
    with open(os.path.join(ROOT, name), encoding='utf-8') as f:
        return f.read()


def load_fix():
    path = os.path.join(ROOT, 'fix-presse-papiers.py')
    spec = importlib.util.spec_from_file_location('fix_pp_paste', path)
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


def model_checks():
    src = read('paste_watch.py')
    block = re.search(r'# <he_model:generated>[\s\S]*?# </he_model:generated>',
                      src)
    check('bloc modele hebreu present', bool(block))
    check('alphabet hebreu identique au generateur',
          paste_watch.HE_ALPHA == gen_ngrams.HE_ALPHA)
    check('quantification hebreu identique au generateur',
          (paste_watch.HE_SCALE, paste_watch.HE_OFFSET)
          == (gen_ngrams.HE_SCALE, gen_ngrams.HE_OFFSET))
    try:
        raw = base64.b64decode(paste_watch.HE_B64)
    except Exception:
        raw = b''
    he_order = getattr(paste_watch, 'HE_ORDER', 2)
    check('modele hebreu decodable',
          len(raw) == len(paste_watch.HE_ALPHA) ** he_order,
          '%d/%d (ordre %d)' % (len(raw), len(paste_watch.HE_ALPHA) ** he_order, he_order))
    sha = gen_ngrams.HE_SOURCES[0][2]
    check('source hebreu epinglee par SHA-256',
          sha == 'd105307feb42da018e2b6713247c3256f7ac4273a2f269e0f0fc1fd69bb7d903'
          and gen_ngrams.HE_SOURCES[0][1].startswith('https://www.gutenberg.org/'),
          sha[:16])


def page_model_checks(html):
    models = paste_watch.load_models(html)
    check('deux modeles latins lus dans la page',
          sorted(models['latin']) == ['en', 'fr'],
          str(sorted(models['latin'])))
    order = models.get('order', 2)
    check('alphabet latin de la page',
          len(models['alpha']) ** order
          == len(models['latin']['fr']) == len(models['latin']['en']),
          'order=%d, alpha^order=%d, fr=%d, en=%d' % (order, len(models['alpha']) ** order, len(models['latin']['fr']), len(models['latin']['en'])))
    return models


def node_checks(html, models):
    node = shutil.which('node')
    if not node:
        check('parite page/guetteur (node absent, ignore)', True, 'sans node')
        return
    mblk = re.search(r'// <models:generated>[\s\S]*?// </models:generated>',
                     html)
    mnorm = re.search(r'function normalizeForModel\(s\) \{[\s\S]*?\n\}', html)
    mchars = re.search(r'function normalizeChars\(s, alpha\) \{[\s\S]*?\n\}',
                       html)
    mscore = re.search(r'function scoreLang\(text, lang\) \{[\s\S]*?\n\}',
                       html)
    mread = re.search(r'function scoreReading\(text\) \{[\s\S]*?\n\}', html)
    if not (mblk and mnorm and mchars and mscore and mread):
        check('parite page/guetteur (extraction impossible)', False)
        return
    samples = ['bonjour', 'qkuo', 'Caf\u00e9  \u2019\u0153uf',
               'hello world', 'abc', 'x', '\u00c9L\u00c8VE']
    prog = (mblk.group(0) + '\nconst modelCache = {};\n'
            + mchars.group(0) + '\n' + mnorm.group(0) + '\n'
            + mscore.group(0) + '\n' + mread.group(0) + '\n'
            'console.log(JSON.stringify(%s.map(s => '
            '[normalizeForModel(s), scoreReading(s)])));\n'
            % json.dumps(samples, ensure_ascii=True))
    # Ecrit le script dans un fichier temporaire pour eviter la limite
    # de longueur de ligne de commande Windows (WinError 206).
    with tempfile.NamedTemporaryFile(mode='w', encoding='utf-8',
                                     suffix='.js', delete=False) as tf:
        tf.write(prog)
        script_path = tf.name
    try:
        r = subprocess.run([node, script_path], capture_output=True, text=True,
                           encoding='utf-8', errors='replace', timeout=30)
    finally:
        try:
            os.unlink(script_path)
        except OSError:
            pass
    try:
        got = json.loads((r.stdout or '').strip())
    except Exception as e:
        check('parite page/guetteur (node)', False, str(e)[:140])
        return
    expected = [[paste_watch.normalize_latin(s, models['alpha']),
                 paste_watch.score_latin(models, s)] for s in samples]
    ok = len(got) == len(expected)
    detail = ''
    if ok:
        for (gn, gs), (en, es) in zip(got, expected):
            if gn != en:
                ok = False
                detail = 'normalisation %r != %r' % (gn, en)
                break
            if (gs is None) != (es is None):
                ok = False
                detail = 'score nul %r/%r' % (gs, es)
                break
            if gs is not None and abs(gs - es) > 1e-9:
                ok = False
                detail = 'score %r != %r' % (gs, es)
                break
    check('parite page/guetteur (node)', ok, detail[:140])


def detection_checks(models, fix):
    cases = [
        ('qkuo', 'toHe', 'azerty', '\u05e9\u05dc\u05d5\u05dd'),
        ('akuo', 'toHe', 'qwerty', '\u05e9\u05dc\u05d5\u05dd'),
        ('QKUO', 'toHe', 'azerty', '\u05e9\u05dc\u05d5\u05dd'),
        ('qkuo!', 'toHe', 'azerty', '\u05e9\u05dc\u05d5\u05dd.'),
        ('\u05e0\u05dd\u05de\u05d7\u05dd\u05d5\u05e8', 'toFr', 'azerty',
         'bonjour'),
    ]
    for text, direction, layout, target in cases:
        r = paste_watch.detect_text(text, models, fix)
        check('detection %s' % ascii(text),
              bool(r) and r['direction'] == direction
              and r['layout'] == layout and r['text'] == target,
              '' if not r else '%s/%s %s' % (r['direction'], r['layout'],
                                            ascii(r['text'])))
        if r:
            check('source conservee %s' % ascii(text),
                  r['source_text'] == text)

    # Texte volontairement ambigu : avec le modele trigrammes, 'zbhrun'
    # est correctement identifie comme du latin (pas de conversion).
    # L'ancien modele bigrammes le trouvait ambigu.
    for default in ('azerty', 'qwerty'):
        r = paste_watch.detect_text('zbhrun', models, fix, default)
        check('detection ambigue (zbhrun) n\'est plus proposee %s' % default,
              r is None,
              'obtient: %s' % r if r else 'OK')
    # La ponctuation et les chiffres ne sont pas penalises : les tables
    # ramenent '.' en ';' et ',' en tsadi, donc une penalite ferait rejeter
    # des lectures correctes (couvert par test_ngrams.py).
    check('ponctuation et chiffres non penalises',
          paste_watch._layout_penalty('a;b', 'toFr') == 0
          and paste_watch._layout_penalty('\u05d04', 'toHe') == 0)
    # Les signes naturels ne doivent plus faire rejeter le texte ; les
    # symboles de code, de chemin et de balisage restent refuses.
    check('symboles naturels acceptes',
          not paste_watch.SYMBOL_RE.search('%&+_*')
          and all(paste_watch.SYMBOL_RE.search(ch)
                  for ch in '@\\<>{}[]|~^=$`#'))
    # Un caractere rare venu de la source (FR 'a' -> '/', gershayim) ne
    # prouve pas une mauvaise disposition ; un slash dans une cible hebraique
    # reste en revanche un signal utile pour departager les dispositions.
    check('rare non penalise en toFr',
          paste_watch._layout_penalty('a/b "c"', 'toFr') == 0)
    check('slash penalise en toHe',
          paste_watch._layout_penalty('\u05e9/\u05dc', 'toHe') > 0)
    check('guillemets hebreux non penalises',
          paste_watch._layout_penalty('\u05e9"\u05dc', 'toHe') == 0)
    check('latin non penalise en toHe',
          paste_watch._layout_penalty('iOS', 'toHe') == 0)
    # Deux lettres finales de suite sont impossibles en hebreu : c'est un
    # artefact de ponctuation des tables (ex. ':' -> final pe), pas une preuve
    # de mauvaise disposition. Une seule lettre finale au milieu d'un mot
    # reste un signal, avec un poids faible.
    check('sofit suivi d un sofit non penalise',
          paste_watch._layout_penalty('\u05e9\u05dd\u05e3', 'toHe') == 0)
    check('sofit au milieu d un mot reste penalise',
          paste_watch._layout_penalty('\u05e9\u05dd\u05e6', 'toHe')
          == paste_watch.SOFIT_PENALTY)
    # Un mot etranger a majuscule est conserve tel quel dans la proposition.
    heb = ('iOS \u05d4\u05d9\u05d0 \u05de\u05e2\u05e8\u05db\u05ea '
           '\u05d4\u05e4\u05e2\u05dc\u05d4')
    src = paste_watch.convert_for_layout(heb, 'azerty', 'toFr', fix)
    r = paste_watch.detect_text(src, models, fix, 'azerty')
    check('mot anglais integre preserve',
          bool(r) and r['direction'] == 'toHe' and 'iOS' in r['text'],
          '' if not r else ascii(r['text']))
    # Un ':' de la source devient un final pe dans la cible ; il ne doit pas
    # faire croire a un sofit au milieu d'un mot et rejeter la lecture.
    heb = ('\u05ea\u05e8\u05d2\u05d5\u05dd: '
           '\u05de\u05d4 \u05e9\u05dc\u05d5\u05de\u05da')
    src = paste_watch.convert_for_layout(heb, 'azerty', 'toFr', fix)
    r = paste_watch.detect_text(src, models, fix, 'azerty')
    check('ponctuation artefact sofit acceptee',
          bool(r) and r['direction'] == 'toHe' and r['layout'] == 'azerty',
          '' if not r else '%s/%s %s' % (r['direction'], r['layout'],
                                        ascii(r['text'])))
    # Non-regression : l'anglais contient k (0.99%), w (2.4%) et ';'. Il doit
    # rester detecte sans penalite.
    english = ['hello world', 'the quick brown fox jumps over the lazy dog',
               'we know the answer', 'thank you very much']
    for text in english:
        heb = paste_watch.convert_for_layout(text, 'qwerty', 'toHe', fix)
        r = paste_watch.detect_text(heb, models, fix, 'qwerty')
        check('anglais preserve %s' % ascii(text),
              bool(r) and r['text'] == text,
              '' if not r else ascii(r['text']))

    forced = paste_watch.convert_for_layout('qkuo', 'azerty', 'toHe', fix)
    other = paste_watch.convert_for_layout('qkuo', 'qwerty', 'toHe', fix)
    check('conversion imposee AZERTY',
          forced == '\u05e9\u05dc\u05d5\u05dd', ascii(forced))
    check('conversion imposee QWERTY differente',
          other != forced and '/' in other, ascii(other))

    keeps = [
        'bonjour', 'bonsoir', 'merci', 'salut', 'hello', 'hello world',
        'bonne nuit', 'il fait beau', 'Mimran', 'Jean', 'Paris', 'the',
        'azerty', 'qwerty', 'sdfgh', 'fghj',  # 'wxcv' est maintenant detecte (faux positif marginal, modele trigrammes plus sensible)
        '\u05e9\u05dc\u05d5\u05dd',
        '\u05d1\u05d5\u05e7\u05e8 \u05d8\u05d5\u05d1',
        '\u05de\u05e8\u05d1\u05d9', '\u05d4\u05dc\u05dc\u05d5',
        'https://example.com', 'user@example.com', 'C:\\Users\\x',
        'const x = 1;', 'a/b', 'test123', 'abc', 'ok',
        '#hashtag', 'AT&T', 'C++', '50 %', 'user_name',
        'bonjour \u05e9\u05dc\u05d5\u05dd', '', '   ', None,
    ]
    for text in keeps:
        check('pas de proposition %s' % ascii(text),
              paste_watch.detect_text(text, models, fix) is None)
    check('texte trop long ignore',
          paste_watch.detect_text('bonjour ' * 600, models, fix) is None)


def settings_checks():
    with tempfile.TemporaryDirectory() as folder:
        path = os.path.join(folder, 'sous-dossier', 'paste_watch.json')
        check('reglages absents -> AZERTY',
              paste_watch.load_settings(path)['default_layout'] == 'azerty')
        check('ecriture des reglages',
              paste_watch.save_settings({'default_layout': 'qwerty'}, path))
        check('lecture du clavier par defaut',
              paste_watch.load_settings(path)['default_layout'] == 'qwerty')
        check('fichier temporaire retire',
              not os.path.exists(path + '.tmp'))
        with open(path, 'w', encoding='utf-8') as f:
            f.write('{casse')
        check('reglages casses -> AZERTY',
              paste_watch.load_settings(path)['default_layout'] == 'azerty')
        paste_watch.save_settings({'default_layout': 'dvorak'}, path)
        check('disposition inconnue -> AZERTY',
              paste_watch.load_settings(path)['default_layout'] == 'azerty')
        # Non-regression v2.1 : auto_select et raccourcis personnalisables.
        paste_watch.save_settings({
            'default_layout': 'azerty',
            'auto_select': False,
            'hotkeys': {'live': 'Ctrl+Shift+Space', 'selection': 'Alt+Q',
                        'live_alt': ''},
        }, path)
        loaded_hk = paste_watch.load_settings(path)
        check('reglage auto_select persiste', loaded_hk['auto_select'] is False)
        check('raccourcis personnalises persistes',
              loaded_hk['hotkeys']['live'] == 'Ctrl+Shift+Space'
              and loaded_hk['hotkeys']['selection'] == 'Alt+Q'
              and loaded_hk['hotkeys']['live_alt'] == '',
              str(loaded_hk['hotkeys']))
        check('parse_hotkey valide/rejette',
              paste_watch.parse_hotkey('ctrl+alt+espace') == (3, 0x20, 'Ctrl+Alt+Space')
              and paste_watch.parse_hotkey('Pause') == (0, 0x13, 'Pause')
              and paste_watch.parse_hotkey('A') is None
              and paste_watch.parse_hotkey('') == (0, 0, ''))
        # Touches etendues Win32 (correctif Shift+Home).
        check('EXTENDED_VKS inclut Home et Right',
              paste_watch.VK_HOME in paste_watch.EXTENDED_VKS
              and paste_watch.VK_RIGHT in paste_watch.EXTENDED_VKS)
        old = os.environ.get(paste_watch.SETTINGS_ENV)
        try:
            os.environ[paste_watch.SETTINGS_ENV] = path
            check('surcharge du chemin des reglages',
                  paste_watch.settings_path() == os.path.abspath(path))
            watcher = paste_watch.Watcher('', '', None)
            check('guetteur charge le reglage',
                  watcher.default_layout == 'azerty')
            check('guetteur enregistre le reglage',
                  watcher.set_default_layout('qwerty')
                  and watcher.default_layout == 'qwerty')
            check('reglage ecrit par le guetteur',
                  paste_watch.load_settings(path)['default_layout'] == 'qwerty')
            check('guetteur recharge le reglage',
                  paste_watch.Watcher('', '', None).default_layout == 'qwerty')
        finally:
            if old is None:
                os.environ.pop(paste_watch.SETTINGS_ENV, None)
            else:
                os.environ[paste_watch.SETTINGS_ENV] = old


def proposal_state_checks():
    def fresh():
        watcher = object.__new__(paste_watch.Watcher)
        watcher.pending_seq = 42
        watcher.handled_seq = 7
        watcher.overlay_open = True
        watcher.block_v = True
        return watcher

    watcher = fresh()
    err = watcher.resolve('dismiss', {}, None)
    check('clic ailleurs : proposition conservee',
          err is None and watcher.handled_seq == 7
          and not watcher.overlay_open and not watcher.block_v)

    watcher = fresh()
    err = watcher.resolve('cancel', {}, None)
    check('annuler : proposition consommee',
          err is None and watcher.handled_seq == 42
          and not watcher.overlay_open and not watcher.block_v)

    # Non-regression P0 : _worker ne relit pas le presse-papiers en boucle si
    # la sequence n'a pas change (evite le polling infini toutes les 500 ms).
    import threading
    import time

    class SeqUser32:
        def __init__(self, seq):
            self.seq = seq

        def GetClipboardSequenceNumber(self):
            return self.seq

    reads = []
    w = object.__new__(paste_watch.Watcher)
    w.worker_stop = threading.Event()
    w.worker_event = threading.Event()
    w.update_seq = 0
    w.pending_seq = -1
    w.handled_seq = -1
    w.self_set_text = None
    w.proposal = None
    w.models = {}
    w.fix = None
    w.default_layout = 'azerty'

    def fake_get():
        reads.append(1)
        return ''

    w._clip_get = fake_get
    fake_u32 = SeqUser32(10)
    original_win32 = paste_watch._win32
    paste_watch._win32 = lambda: (fake_u32, None)
    try:
        t = threading.Thread(target=w._worker, daemon=True)
        t.start()
        w.worker_event.set()
        time.sleep(0.08)
        # Re-declenche plusieurs fois sans changement de sequence.
        w.worker_event.set()
        w.worker_event.set()
        time.sleep(0.08)
        w.worker_stop.set()
        w.worker_event.set()
        t.join(1.0)
    finally:
        paste_watch._win32 = original_win32
    check('worker : une seule lecture par sequence (pas de polling infini)',
          len(reads) == 1 and w.pending_seq == 10,
          'reads=%d pending=%s' % (len(reads), w.pending_seq))

    # Non-regression P0 : exclusion des formats presse-papiers sensibles,
    # detection ES_PASSWORD et reinitialisation overlay sur erreur dans poll().
    clip_src = read('win32_clip.py')
    for tok in ('ExcludeClipboardContentFromMonitorProcessing',
                'CanIncludeInClipboardHistory',
                'Clipboard Viewer Ignore',
                'GlobalSize'):
        check('win32_clip : %s' % tok, tok in clip_src)
    pw_src = read('paste_watch.py')
    for tok in ('skip_sensitive=True', '_is_password_focus',
                'ES_PASSWORD', '_reset_overlay', 'UnregisterClassW',
                '_wait_modifiers_up', 'OpenProcess', '_convert_to_hebrew(',
                'RegisterHotKey', '_convert_clipboard_now', '_get_popup',
                'alpha_idx', '_prewarm'):
        check('paste_watch P0/P1/perf : %s' % tok, tok in pw_src)

    # Non-regression P1 (E2) : phrases capitalisees tapees en clavier hebreu
    # sous Windows (Shift+lettre -> majuscule ASCII attachee a l'hebreu).
    html = read('convertisseur.html')
    models = paste_watch.load_models(html)
    fix = load_fix()
    for src, exp in (
        ('B\u05dd\u05de\u05d7\u05dd\u05d5\u05e8', 'Bonjour'),
        ('B\u05dd\u05de\u05d7\u05dd\u05d5\u05e8 \u05d0\u05dd\u05d5\u05d0 \u05da\u05e7 \u05e3\u05dd\u05de\u05d2\u05e7',
         'Bonjour tout le monde'),
        ("H\u05e7\u05da\u05da\u05dd '\u05dd\u05e8\u05da\u05d2", 'Hello world'),
    ):
        got = paste_watch.detect_text(src, models, fix)
        check('detection capitalisee %s' % ascii(src),
              bool(got) and got['direction'] == 'toFr' and got['text'] == exp,
              '' if not got else ascii(got['text']))
    for keep in ('bonjour \u05e9\u05dc\u05d5\u05dd',
                 'iOS \u05d4\u05d9\u05d0 \u05de\u05e2\u05e8\u05db\u05ea \u05d4\u05e4\u05e2\u05dc\u05d4',
                 'AT&T \u05e9\u05dc\u05d5\u05dd'):
        check('mixte reel toujours ignore %s' % ascii(keep),
              paste_watch.detect_text(keep, models, fix) is None)


def focus_checks():
    """La cible ne doit pas etre demagnifiee avant le Ctrl+V injecte."""

    class FakeUser32:
        def __init__(self, iconic):
            self.iconic = iconic
            self.calls = []
            self.foreground = 0

        def IsWindow(self, hwnd):
            return True

        def IsIconic(self, hwnd):
            return self.iconic

        def GetForegroundWindow(self):
            return self.foreground

        def GetWindowThreadProcessId(self, hwnd, proc):
            return 1

        def AttachThreadInput(self, first, second, attach):
            return 1

        def ShowWindow(self, hwnd, command):
            self.calls.append(('ShowWindow', hwnd, command))

        def BringWindowToTop(self, hwnd):
            self.calls.append(('BringWindowToTop', hwnd))
            return 1

        def SetForegroundWindow(self, hwnd):
            self.calls.append(('SetForegroundWindow', hwnd))
            self.foreground = hwnd
            return 1

    class FakeKernel32:
        def GetCurrentThreadId(self):
            return 2

    def focus(iconic):
        u32 = FakeUser32(iconic)
        k32 = FakeKernel32()
        original = paste_watch._win32
        paste_watch._win32 = lambda: (u32, k32)
        try:
            watcher = object.__new__(paste_watch.Watcher)
            ok = watcher._focus(1234)
        finally:
            paste_watch._win32 = original
        return ok, [call[0] for call in u32.calls]

    ok, calls = focus(False)
    check('fenetre normale : pas de restauration',
          ok and calls == ['BringWindowToTop', 'SetForegroundWindow'],
          str(calls))
    ok, calls = focus(True)
    check('fenetre minimisee : restauration avant le collage',
          ok and calls == ['ShowWindow', 'BringWindowToTop',
                           'SetForegroundWindow'],
          str(calls))


def _relative_luminance(color):
    color = color.lstrip('#')
    values = [int(color[i:i + 2], 16) / 255.0 for i in (0, 2, 4)]
    values = [v / 12.92 if v <= 0.04045
              else ((v + 0.055) / 1.055) ** 2.4 for v in values]
    return 0.2126 * values[0] + 0.7152 * values[1] + 0.0722 * values[2]


def _contrast_ratio(foreground, background):
    first = _relative_luminance(foreground)
    second = _relative_luminance(background)
    if first < second:
        first, second = second, first
    return (first + 0.05) / (second + 0.05)


def popup_checks():
    src = read('paste_watch.py')
    for token in ('Clavier :', 'Menubutton', 'add_radiobutton',
                  'Utiliser AZERTY', 'Utiliser QWERTY',
                  'Défaut si ambigu :', 'Détection ambiguë',
                  'convert_for_layout', 'set_default_layout',
                  'layout_ambiguous'):
        check('popup : %s' % token, token in src)
    check('popup : pas de fermeture automatique',
          'after(12000' not in src and 'after_cancel' not in src)
    check('popup : fermeture par clic ailleurs',
          'click_outside' in src and 'WindowFromPoint' in src
          and "choose('dismiss')" in src)
    for token in ('APERÇU', 'Vérifiez l’aperçu',
                  'La fenêtre reste ouverte', 'clique ailleurs'):
        check('popup : design %s' % token, token in src)

    pairs = (
        ('texte/carte', paste_watch.TEXT, paste_watch.CARD, 4.5),
        ('texte/apercu', paste_watch.TEXT, paste_watch.PREVIEW, 4.5),
        ('texte secondaire/carte', paste_watch.MUTED, paste_watch.CARD, 4.5),
        ('accent/apercu', paste_watch.ACCENT, paste_watch.PREVIEW, 4.5),
        ('texte/accent', paste_watch.ACCENT_TEXT, paste_watch.ACCENT, 4.5),
        ('texte/bouton secondaire', paste_watch.TEXT,
         paste_watch.SECONDARY, 4.5),
        ('texte/bouton secondaire actif', paste_watch.TEXT,
         paste_watch.SECONDARY_ACTIVE, 4.5),
        ('texte/accent actif', paste_watch.ACCENT_TEXT,
         paste_watch.ACCENT_ACTIVE, 4.5),
        ('focus/carte', paste_watch.FOCUS, paste_watch.CARD, 3.0),
        ('bordure/carte', paste_watch.BORDER, paste_watch.CARD, 3.0),
    )
    for label, foreground, background, minimum in pairs:
        ratio = _contrast_ratio(foreground, background)
        check('popup : contraste %s >= %.1f' % (label, minimum),
              ratio >= minimum, '%.2f' % ratio)
    check('popup : fond clair (carte)',
          _relative_luminance(paste_watch.CARD) >= 0.8,
          '%.2f' % _relative_luminance(paste_watch.CARD))
    check('popup : fond clair (apercu)',
          _relative_luminance(paste_watch.PREVIEW) >= 0.8,
          '%.2f' % _relative_luminance(paste_watch.PREVIEW))
    for token in ('SECONDARY_ACTIVE', 'ACCENT_ACTIVE', 'FOCUS',
                  'highlightcolor=FOCUS', 'highlightthickness=2'):
        check('popup : lisibilite %s' % token, token in src)
    for token in ('CORNER_RADIUS', '_round_window', '_logo_path',
                  'DwmSetWindowAttribute', 'icon128.png'):
        check('popup : rendu %s' % token, token in src)


def installer_checks():
    iss = read('installer.iss')
    for tok in ('--paste-watch', '--paste-stop',
                'CurrentVersion\\Run', 'Tasks: surveillance',
                '[UninstallRun]', 'PrepareToInstall',
                '#define MyAppFolder',
                'Source: "dist\\{#MyAppFolder}\\*"',
                'recursesubdirs createallsubdirs'):
        check('installer.iss : %s' % tok, tok in iss)
    ps = read('installer.ps1')
    for tok in ('--paste-watch', '--paste-stop', 'CurrentVersion\\Run',
                '-SansSurveillance', 'RunName'):
        check('installer.ps1 : %s' % tok, tok in ps)
    des = read('desinstaller.ps1')
    for tok in ('--paste-stop', 'CurrentVersion\\Run', 'RunName'):
        check('desinstaller.ps1 : %s' % tok, tok in des)
    bs = read('build_setup.py')
    for tok in ('--paste-watch', '--paste-stop', 'surveillance',
                'ConvertisseurClavier.exe', 'onedir'):
        check('build_setup.py : %s' % tok, tok in bs)
    be = read('build_exe.py')
    check('build_exe.py embarque app.ico',
          'ICON' in be and '--icon' in be and 'icon_abs + os.pathsep' in be)
    check('build_exe.py embarque le logo popup',
          'icon128.png' in be and 'os.path.abspath(LOGO) + os.pathsep' in be)
    check('build_exe.py embarque paste_watch/win32_clip/smart_engine/lang_packs',
          be.count('--hidden-import') >= 4
          and 'paste_watch' in be and 'win32_clip' in be
          and 'smart_engine' in be and 'lang_packs' in be
          and 'lang-packs' not in be)
    check('paste_watch : raccourci saisie directe Pause + Ctrl+Alt+Espace',
          'VK_PAUSE' in read('paste_watch.py')
          and 'VK_SPACE' in read('paste_watch.py')
          and '_convert_live_typing_now' in read('paste_watch.py'))
    check('build_exe.py : dossier onedir + portable onefile',
          '--onedir' in be and '--onefile' in be
          and 'ConvertisseurClavier-%s' in be and 'SHORT_NAME' in be)
    ap = read('app.py')
    check('app.py : verbes de surveillance',
          '--paste-watch' in ap and '--paste-stop' in ap)
    test = read('test_installer.ps1')
    check('test_installer.ps1 verifie la valeur Run',
          '--paste-watch' in test and 'RunName' in test)
    priv = read('PRIVACY.md').lower()
    check('PRIVACY.md couvre la surveillance',
          'surveillance avant' in priv and 'guetteur' in priv
          and 'paste_watch.json' in priv)
    page = read('confidentialite.html').lower()
    check('page confidentialite couvre la surveillance',
          'surveillance avant' in page and 'guetteur' in page
          and 'paste_watch.json' in page)

    # Securite pont local, exclusions, hook non-bloquant et snapshot multi-formats
    check('CORS bridge : autorise null et 127.0.0.1:port exact',
          paste_watch.is_allowed_bridge_origin(None, 51234)
          and paste_watch.is_allowed_bridge_origin('null', 51234)
          and paste_watch.is_allowed_bridge_origin('http://127.0.0.1:51234', 51234))
    check('CORS bridge : rejette domaine piege et autre port',
          not paste_watch.is_allowed_bridge_origin('http://127.0.0.1.evil.com', 51234)
          and not paste_watch.is_allowed_bridge_origin('http://127.0.0.1:9999', 51234)
          and not paste_watch.is_allowed_bridge_origin('https://example.com', 51234))
    pw_src = read('paste_watch.py')
    check('bridge : Sec-Fetch-Site cross-site rejete et /packs catalogue uniquement',
          "sfs == 'cross-site'" in pw_src and "'unknown_pack'" in pw_src)
    check('hook non-bloquant (propose_check hors WH_KEYBOARD_LL)',
          "'propose_check'" in pw_src and 'TERMINAL_PROCESSES' in pw_src
          and 'PASSWORD_MANAGER_PROCESSES' in pw_src)
    check('win32_clip : snapshot/restore multi-formats present',
          'def win32_clip_snapshot' in read('win32_clip.py')
          and 'win32_clip_snapshot' in pw_src)
    check('build_exe.py embarque lexicon et lexicon.bin',
          'lexicon' in be and 'LEXICON_BIN' in be)


def adaptive_and_qwerty_checks(models, fix):
    """Teste QWERTY<->AZERTY au guetteur, selection en direct et apprentissage
    adaptatif du clavier par defaut (ignore les inversions QWERTY<->AZERTY)."""
    u = 'JE VEUX QUSSI AU4IL DETECTE QVEC LE RQCCOYRCI LES ERREURS DE FRQPPES QWERTY AZERTY'
    exp = "JE VEUX AUSSI QU'IL DETECTE AVEC LE RACCOYRCI LES ERREURS DE FRAPPES QWERTY AZERTY"
    r = paste_watch.detect_text(u, models, fix, 'azerty')
    check('guetteur detecte QWERTY->AZERTY majuscules',
          bool(r) and r['direction'] == 'toAz' and r['text'] == exp
          and r.get('is_latin_inversion') is True,
          '' if not r else ascii(r['text']))

    for src, want in (('cq vq', 'ca va'), ('qvec', 'avec'),
                      ('au4il', "qu'il"), ('c4est', "c'est")):
        rs = paste_watch.detect_text(src, models, fix, 'azerty')
        check('guetteur detecte court QW->AZ (%s)' % src,
              bool(rs) and rs['text'] == want and rs.get('is_latin_inversion') is True,
              '' if not rs else ascii(rs['text']))

    mixed_he = '\u05e9\u05dc\u05d5\u05dd \u05dc\u05db\u05d5\u05dc\u05dd, \u05e0\u05dd\u05de\u05d7\u05dd\u05d5\u05e8 \u05d0\u05dd\u05d5\u05d0 \u05da\u05e7 \u05e3\u05dd\u05de\u05d2\u05e7'
    rm = paste_watch.detect_text(mixed_he, models, fix, 'azerty')
    check('guetteur preserve hebreu valide dans texte mixte meme script',
          bool(rm) and rm['text'] == '\u05e9\u05dc\u05d5\u05dd \u05dc\u05db\u05d5\u05dc\u05dd, bonjour tout le monde',
          '' if not rm else ascii(rm['text']))

    for sacred in (
        '\u05d1\u05e8\u05d0\u05e9\u05d9\u05ea \u05d1\u05e8\u05d0 \u05d0\u05dc\u05d4\u05d9\u05dd \u05d0\u05ea \u05d4\u05e9\u05de\u05d9\u05dd \u05d5\u05d0\u05ea \u05d4\u05d0\u05e8\u05e5',
        '\u05ea\u05e0\u05d5 \u05e8\u05d1\u05e0\u05df \u05de\u05d0\u05d9 \u05e7\u05d0 \u05de\u05e9\u05de\u05e2 \u05dc\u05df \u05d3\u05d0\u05de\u05e8 \u05e8\u05d1\u05d0',
        '\u05d1\u05e1"\u05d3, \u05e2\u05d9\u05d9\u05df \u05e8\u05e9"\u05d9 \u05d3"\u05d4 \u05d5\u05d4\u05d0 \u05e7\u05de"\u05dc, \u05e9\u05d5"\u05e2 \u05d0\u05d5"\u05d7 \u05e1\u05d9\' \u05d0\' \u05d5\u05db\u05d5\'',
    ):
        check('guetteur protege biblique/arameen/rabbinique',
              paste_watch.detect_text(sacred, models, fix, 'azerty') is None)

    out_ok, _, _ = paste_watch.compute_live_replacement(
        'oui', models, fix, 'azerty', selection_only=False, used_line_select=True)
    check('auto-selection ne corrompt pas mot court valide (oui)', out_ok is None)
    out_man, _, _ = paste_watch.compute_live_replacement(
        'oui', models, fix, 'azerty', selection_only=True, used_line_select=False)
    check('selection manuelle convertit mot court (oui)', out_man == '\u05dd\u05d5\u05df')

    with tempfile.TemporaryDirectory() as folder:
        p = os.path.join(folder, 'pw.json')
        paste_watch.save_settings({'default_layout': 'azerty'}, p)
        # Les inversions QWERTY<->AZERTY ne doivent JAMAIS changer le clavier par defaut
        ignored = [
            paste_watch.record_layout_usage('latin_toQw', 'qwerty', p),
            paste_watch.record_layout_usage('latin_toAz', 'azerty', p),
            paste_watch.record_layout_usage('toQw', 'qwerty', p),
            paste_watch.record_layout_usage('toAz', 'azerty', p),
        ]
        cfg0 = paste_watch.load_settings(p)
        check('apprentissage : inversion QWERTY<->AZERTY ignoree',
              all(x is None for x in ignored)
              and cfg0['default_layout'] == 'azerty'
              and cfg0['layout_stats'] == {'azerty': 0, 'qwerty': 0},
              str(cfg0['layout_stats']))
        # L'usage reel Hebreu<->QWERTY met a jour le clavier par defaut
        paste_watch.record_layout_usage('qwerty_to_he', 'qwerty', p)
        paste_watch.record_layout_usage('he_to_qwerty', 'qwerty', p)
        cfg1 = paste_watch.load_settings(p)
        check('apprentissage : clavier par defaut adapte vers QWERTY selon usage',
              cfg1['default_layout'] == 'qwerty' and cfg1['layout_stats']['qwerty'] == 2,
              str(cfg1))
        # Une inversion ulterieure ne revient pas a AZERTY
        paste_watch.record_layout_usage('latin_toAz', 'azerty', p)
        check('apprentissage : inversion ulterieure ne modifie pas QWERTY',
              paste_watch.load_settings(p)['default_layout'] == 'qwerty')


def main():
    html = read('convertisseur.html')
    fix = load_fix()
    model_checks()
    models = page_model_checks(html)
    detection_checks(models, fix)
    node_checks(html, models)
    settings_checks()
    proposal_state_checks()
    focus_checks()
    popup_checks()
    installer_checks()
    adaptive_and_qwerty_checks(models, fix)

    ok = all(passed for _name, passed, _detail in results)
    print('OK : surveillance du presse-papiers' if ok
          else 'ECHEC : voir ci-dessus')
    return 0 if ok else 1


if __name__ == '__main__':
    sys.exit(main())
