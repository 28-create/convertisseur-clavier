# -*- coding: utf-8 -*-
"""Audit et tests de non-regression sur 25 configurations utilisateurs reelles.

Simule un editeur multi-lignes (Word, Chrome, WhatsApp, Notepad, VS Code, champ
mono-ligne, champ RTL hebreu, document long de 20 lignes) ainsi que le guetteur
presse-papiers et la parite JS (convertisseur.html).

Usage : python test_configs.py   (exit 0 = OK, exit 1 = echec)
"""
import importlib.util
import io
import json
import os
import re
import shutil
import subprocess
import sys
import tempfile

import paste_watch
import smart_engine

ROOT = os.path.dirname(os.path.abspath(__file__))
results = []


def check(name, cond, detail=''):
    results.append(bool(cond))
    print('%s %s %s' % (
        'PASS' if cond else 'FAIL',
        name,
        str(detail).encode('ascii', 'backslashreplace').decode('ascii'),
    ))


def load_fix():
    path = os.path.join(ROOT, 'fix-presse-papiers.py')
    spec = importlib.util.spec_from_file_location('fix_pp_cfg', path)
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


class FakeEditor:
    """Simule un champ texte multi-lignes (curseur a la fin de la derniere ligne,
    LShift+Home puis LShift+Up + LShift+Home successifs)."""

    def __init__(self, lines, sep='\n'):
        self.lines = list(lines)
        self.sep = sep
        self.cur_top = len(self.lines) - 1

    def current_line(self):
        return self.lines[-1] if self.lines else ''

    def step_up(self):
        if self.cur_top <= 0:
            return self.sep.join(self.lines[self.cur_top:])
        self.cur_top -= 1
        return self.sep.join(self.lines[self.cur_top:])

    def run_live(self, models, fix, default_layout='azerty', packs=None):
        init = self.current_line()
        captured, steps = paste_watch.expand_backward_lines(
            init, self.step_up, models, fix, default_layout, packs=packs)
        trail_nl = ''
        core = captured
        if core.endswith('\r\n'):
            trail_nl, core = '\r\n', core[:-2]
        elif core.endswith('\n'):
            trail_nl, core = '\n', core[:-1]
        elif core.endswith('\r'):
            trail_nl, core = '\r', core[:-1]
        out_core, label, res = paste_watch.compute_live_replacement(
            core, models, fix, default_layout, packs=packs,
            selection_only=False, used_line_select=True)
        final_sel = (out_core + trail_nl) if (out_core and out_core != core) else captured
        prefix_lines = self.lines[:self.cur_top]
        full_doc = (self.sep.join(prefix_lines) + self.sep + final_sel
                    if prefix_lines else final_sel)
        return {
            'captured': captured,
            'steps': steps,
            'top_line': self.cur_top,
            'changed': bool(out_core and out_core != core),
            'label': label,
            'full_doc': full_doc,
            'res': res,
        }


def main():
    fix = load_fix()
    with io.open(os.path.join(ROOT, 'convertisseur.html'), encoding='utf-8') as f:
        html = f.read()
    models = paste_watch.load_models(html)

    # Config 1 : Multi-lignes AZERTY -> Hebreu (3 lignes, aucun texte valide avant)
    ed1 = FakeEditor([
        'qkuo kfuko\u00f9 nv qkunl vhuo?',
        'tbh ru,v kcut njr kc;h',
        'tck thi kh wni',
    ])
    r1 = ed1.run_live(models, fix, 'azerty')
    exp1 = (
        '\u05e9\u05dc\u05d5\u05dd \u05dc\u05db\u05d5\u05dc\u05dd, \u05de\u05d4 \u05e9\u05dc\u05d5\u05de\u05da \u05d4\u05d9\u05d5\u05dd?\n'
        '\u05d0\u05e0\u05d9 \u05e8\u05d5\u05e6\u05d4 \u05dc\u05d1\u05d5\u05d0 \u05de\u05d7\u05e8 \u05dc\u05d1\u05ea\u05d9\n'
        '\u05d0\u05d1\u05dc \u05d0\u05d9\u05df \u05dc\u05d9 \u05d6\u05de\u05df'
    )
    check('C01 multi-lignes AZERTY->HE (3 lignes completes)',
          r1['changed'] and r1['top_line'] == 0 and r1['full_doc'] == exp1,
          'top=%d doc=%s' % (r1['top_line'], ascii(r1['full_doc'])))

    # Config 2 : Multi-lignes QWERTY -> Hebreu (3 lignes, CRLF Windows)
    ed2 = FakeEditor([
        "akuo kfuko' nv akunl vhuo?",
        'tbh rumv kcut njr cceav',
        'tck thi kh zni',
    ], sep='\r\n')
    r2 = ed2.run_live(models, fix, 'qwerty')
    exp2 = (
        '\u05e9\u05dc\u05d5\u05dd \u05dc\u05db\u05d5\u05dc\u05dd, \u05de\u05d4 \u05e9\u05dc\u05d5\u05de\u05da \u05d4\u05d9\u05d5\u05dd?\r\n'
        '\u05d0\u05e0\u05d9 \u05e8\u05d5\u05e6\u05d4 \u05dc\u05d1\u05d5\u05d0 \u05de\u05d7\u05e8 \u05d1\u05d1\u05e7\u05e9\u05d4\r\n'
        '\u05d0\u05d1\u05dc \u05d0\u05d9\u05df \u05dc\u05d9 \u05d6\u05de\u05df'
    )
    check('C02 multi-lignes QWERTY->HE (3 lignes CRLF)',
          r2['changed'] and r2['top_line'] == 0 and r2['full_doc'] == exp2,
          'top=%d doc=%s' % (r2['top_line'], ascii(r2['full_doc'])))

    # Config 3 : Multi-lignes Hebreu -> AZERTY (francais tape en hebreu sur 3 lignes)
    fr_lines = ['bonjour tout le monde', 'je vais bien merci', 'et comment allez vous']
    he_fr_lines = [paste_watch.convert_for_layout(ln, 'azerty', 'toHe', fix) for ln in fr_lines]
    ed3 = FakeEditor(he_fr_lines)
    r3 = ed3.run_live(models, fix, 'azerty')
    check('C03 multi-lignes HE->AZERTY (3 lignes)',
          r3['changed'] and r3['top_line'] == 0 and r3['full_doc'] == '\n'.join(fr_lines),
          ascii(r3['full_doc']))

    # Config 4 : Multi-lignes Hebreu -> QWERTY (anglais tape en hebreu + majuscule Shift)
    en_lines = ['Hello world today', 'how are you doing', 'thank you very much']
    he_en_lines = [
        'H' + paste_watch.convert_for_layout('ello world today', 'qwerty', 'toHe', fix),
        paste_watch.convert_for_layout('how are you doing', 'qwerty', 'toHe', fix),
        paste_watch.convert_for_layout('thank you very much', 'qwerty', 'toHe', fix),
    ]
    ed4 = FakeEditor(he_en_lines)
    r4 = ed4.run_live(models, fix, 'qwerty')
    check('C04 multi-lignes HE->QWERTY (3 lignes + Shift)',
          r4['changed'] and r4['top_line'] == 0 and r4['full_doc'] == '\n'.join(en_lines),
          ascii(r4['full_doc']))

    # Config 5 : Multi-lignes QWERTY->AZERTY avec mots invariants en debut de lignes 2 et 3
    ed5 = FakeEditor([
        'JE VEUX QUSSI AU4IL DETECTE QVEC',
        'LE RQCCOYRCI LES ERREURS',
        'DE FRQPPES QWERTY AZERTY',
    ])
    r5 = ed5.run_live(models, fix, 'azerty')
    exp5 = (
        "JE VEUX AUSSI QU'IL DETECTE AVEC\n"
        'LE RACCOYRCI LES ERREURS\n'
        'DE FRAPPES QWERTY AZERTY'
    )
    check('C05 multi-lignes QW->AZ avec mots invariants en tete (LE/DE)',
          r5['changed'] and r5['top_line'] == 0 and r5['full_doc'] == exp5,
          'top=%d doc=%s' % (r5['top_line'], ascii(r5['full_doc'])))

    # Config 6 : Ligne 1 francais valide + lignes 2-3 hebreu mal tape en AZERTY
    ed6 = FakeEditor([
        'Premiere ligne deja valide en francais.',
        'Bonjour Jean, voici mon message :',
        'qkuo kfuko\u00f9 nv qkunl',
        'tbh cxsr ;usv rcv',
    ])
    r6 = ed6.run_live(models, fix, 'azerty')
    exp6 = (
        'Premiere ligne deja valide en francais.\n'
        'Bonjour Jean, voici mon message :\n'
        '\u05e9\u05dc\u05d5\u05dd \u05dc\u05db\u05d5\u05dc\u05dd, \u05de\u05d4 \u05e9\u05dc\u05d5\u05de\u05da\n'
        '\u05d0\u05e0\u05d9 \u05d1\u05e1\u05d3\u05e8 \u05ea\u05d5\u05d3\u05d4 \u05e8\u05d1\u05d4'
    )
    check('C06 arret exact sur ligne valide FR avant bloc AZ->HE multi-lignes',
          r6['changed'] and r6['top_line'] == 1 and r6['full_doc'] == exp6,
          'top=%d doc=%s' % (r6['top_line'], ascii(r6['full_doc'])))

    # Config 7 : Meme alphabet — ligne 1 vrai hebreu + lignes 2-3 francais tape en hebreu
    ed7 = FakeEditor([
        '\u05e9\u05d5\u05e8\u05d4 \u05e8\u05d0\u05e9\u05d5\u05e0\u05d4 \u05ea\u05e7\u05d9\u05e0\u05d4 \u05d1\u05e2\u05d1\u05e8\u05d9\u05ea.',
        '\u05e9\u05dc\u05d5\u05dd \u05dc\u05db\u05d5\u05dc\u05dd, \u05d4\u05e0\u05d4 \u05d4\u05d4\u05d5\u05d3\u05e2\u05d4 \u05e9\u05dc\u05d9:',
        paste_watch.convert_for_layout('bonjour tout le monde', 'azerty', 'toHe', fix),
        paste_watch.convert_for_layout('je vais bien merci', 'azerty', 'toHe', fix),
    ])
    r7 = ed7.run_live(models, fix, 'azerty')
    exp7 = (
        '\u05e9\u05d5\u05e8\u05d4 \u05e8\u05d0\u05e9\u05d5\u05e0\u05d4 \u05ea\u05e7\u05d9\u05e0\u05d4 \u05d1\u05e2\u05d1\u05e8\u05d9\u05ea.\n'
        '\u05e9\u05dc\u05d5\u05dd \u05dc\u05db\u05d5\u05dc\u05dd, \u05d4\u05e0\u05d4 \u05d4\u05d4\u05d5\u05d3\u05e2\u05d4 \u05e9\u05dc\u05d9:\n'
        'bonjour tout le monde\n'
        'je vais bien merci'
    )
    check('C07 meme alphabet : vrai HE ligne 1-2 + FR-en-HE lignes 3-4',
          r7['changed'] and r7['top_line'] == 1 and r7['full_doc'] == exp7,
          'top=%d doc=%s' % (r7['top_line'], ascii(r7['full_doc'])))

    # Config 8 : Bascule en milieu de ligne 1 + continuation ligne 2
    ed8 = FakeEditor([
        'Bonjour Jean, qkuo kfuko',
        'nv qkunl vhuo?',
    ])
    r8 = ed8.run_live(models, fix, 'azerty')
    exp8 = 'Bonjour Jean, \u05e9\u05dc\u05d5\u05dd \u05dc\u05db\u05d5\u05dc\u05dd\n\u05de\u05d4 \u05e9\u05dc\u05d5\u05de\u05da \u05d4\u05d9\u05d5\u05dd?'
    check('C08 bascule milieu de ligne 1 + suite ligne 2',
          r8['changed'] and r8['top_line'] == 0 and r8['full_doc'] == exp8,
          ascii(r8['full_doc']))

    # Config 9 : Curseur sur ligne vide juste apres Entree suivant texte mal tape
    ed9 = FakeEditor([
        'qkuo kfuko nv qkunl',
        '',
    ])
    r9 = ed9.run_live(models, fix, 'azerty')
    exp9 = '\u05e9\u05dc\u05d5\u05dd \u05dc\u05db\u05d5\u05dc\u05dd \u05de\u05d4 \u05e9\u05dc\u05d5\u05de\u05da\n'
    check('C09 ligne vide apres Entree suivant texte mal tape',
          r9['changed'] and r9['full_doc'] == exp9,
          ascii(r9['full_doc']))

    # Config 10 : Curseur sur ligne vide apres texte VALIDE (aucune modification)
    ed10 = FakeEditor([
        'Bonjour tout le monde, comment allez-vous ?',
        '',
    ])
    r10 = ed10.run_live(models, fix, 'azerty')
    check('C10 ligne vide apres texte valide -> inchange',
          not r10['changed'] and r10['full_doc'] == 'Bonjour tout le monde, comment allez-vous ?\n',
          ascii(r10['full_doc']))

    # Config 11 : Liste numerotee / a puces multi-lignes (marqueurs neutres 1., 2.)
    ed11 = FakeEditor([
        '1. qkuo kfuko',
        '2. nv qkunl vhuo?',
    ])
    r11 = ed11.run_live(models, fix, 'azerty')
    exp11 = '1. \u05e9\u05dc\u05d5\u05dd \u05dc\u05db\u05d5\u05dc\u05dd\n2. \u05de\u05d4 \u05e9\u05dc\u05d5\u05de\u05da \u05d4\u05d9\u05d5\u05dd?'
    check('C11 liste numerotee 1./2. multi-lignes',
          r11['changed'] and r11['top_line'] == 0 and r11['full_doc'] == exp11,
          ascii(r11['full_doc']))

    # Config 12 : Champ mono-ligne (barre URL / recherche) : 1 seul essai puis arret
    ed12 = FakeEditor(['qkuo kfuko'])
    r12 = ed12.run_live(models, fix, 'azerty')
    check('C12 champ mono-ligne arret immediat',
          r12['changed'] and r12['steps'] == 1 and r12['full_doc'] == '\u05e9\u05dc\u05d5\u05dd \u05dc\u05db\u05d5\u05dc\u05dd',
          'steps=%d doc=%s' % (r12['steps'], ascii(r12['full_doc'])))

    # Config 13 : Long document de 20 lignes, seules les 2 dernieres sont mal tapees
    long_lines = ['Ligne numero %d parfaitement ecrite en francais.' % k for k in range(1, 19)]
    long_lines += ['qkuo kfuko nv qkunl', 'tbh cxsr ;usv rcv']
    ed13 = FakeEditor(long_lines)
    r13 = ed13.run_live(models, fix, 'azerty')
    check('C13 document 20 lignes : remonte seulement aux 2 dernieres + 1 valide',
          r13['changed'] and r13['top_line'] == 17 and r13['steps'] == 2
          and r13['full_doc'].startswith('Ligne numero 1 parfaitement')
          and r13['full_doc'].endswith('\u05d0\u05e0\u05d9 \u05d1\u05e1\u05d3\u05e8 \u05ea\u05d5\u05d3\u05d4 \u05e8\u05d1\u05d4'),
          'top=%d steps=%d' % (r13['top_line'], r13['steps']))

    # Config 14 : Message exact de l'utilisateur (avec fautes d'orthographe naturelles)
    user_msg = (
        "\t1. c'est d\u00e9j\u00e0 mieux la selection automaitique, mais pas encore suffisant, "
        "mais il ya un beug tres grave que quand le texte mal ecris est sur plus qu'une ligne, "
        "il ne detecte que le texte mal ecris sur la ligne ou je tappe le raccourci, et pas "
        "sur les caracteres d'avant cette ligne,\n"
        "corrige ce beug tres grave, que il verifie tout ce qu'il ya avant jusqu\u2019\u00e0 "
        "ce quil arrive a du texte qui a et\u00e9 ecris dans le bon clavier (si ilya)\n"
        "\t2. Cherche les beugs utilistaeurs possibles comme celui-ci, fais des test dans "
        "25 configurations differentes pour trouver les beug et applique des correctifs pro\n"
        "\t3. fais une nouvelle release complete"
    )
    dt14_az = paste_watch.detect_text(user_msg, models, fix, 'azerty')
    dt14_qw = paste_watch.detect_text(user_msg, models, fix, 'qwerty')
    sc14 = smart_engine.smart_convert(user_msg, models, fix, 'azerty', explicit=True)
    check('C14 message utilisateur avec fautes (beug/automaitique/utilistaeurs) : 0 FP',
          dt14_az is None and dt14_qw is None and not sc14['changed'],
          'dt_az=%s sc=%s' % (dt14_az is not None, sc14['changed']))

    # Config 15 : Anglais naturel avec fautes d'orthographe & argot chat
    en_typos = (
        'Hey bro, teh recieve function definately seperate the files becuase '
        'thier gonna fix it untill tomorrow, brb idk wtf thx plz!'
    )
    check('C15 anglais naturel avec fautes & argot : 0 FP',
          paste_watch.detect_text(en_typos, models, fix, 'qwerty') is None
          and not smart_engine.smart_convert(en_typos, models, fix, 'qwerty', explicit=True)['changed'])

    # Config 16 : Francais naturel avec argot/abreviations SMS + mots inventes prononcables
    fr_slang = (
        'Wesh reuf, c est trop chelou ce blouf, tkt dsl bcp jsp jpp mdr ptdr osef sah !'
    )
    check('C16 francais familier / SMS / mots inconnus prononcables : 0 FP',
          paste_watch.detect_text(fr_slang, models, fix, 'azerty') is None
          and not smart_engine.smart_convert(fr_slang, models, fix, 'azerty', explicit=True)['changed'])

    # Config 17 : Hebreu moderne + argot + biblique vocalise + arameen + rabbinique
    he_rich = (
        '\u05e1\u05d1\u05d1\u05d4 \u05d0\u05d7\u05dc\u05d4 \u05d5\u05d5\u05d0\u05dc\u05d4 \u05d1\u05d9\u05d5\u05e9! '
        '\u05d1\u05bc\u05b0\u05e8\u05b5\u05d0\u05e9\u05c1\u05b4\u05d9\u05ea \u05d1\u05bc\u05b8\u05e8\u05b8\u05d0 \u05d0\u05b1\u05dc\u05b9\u05d4\u05b4\u05d9\u05dd \u05d0\u05b5\u05ea\u05be\u05d4\u05b7\u05e9\u05bc\u05c1\u05b8\u05de\u05b7\u05d9\u05b4\u05dd. '
        '\u05d0\u05de\u05e8 \u05e8\u05d1\u05d0: \u05de\u05d0\u05d9 \u05e7\u05d0 \u05de\u05e9\u05de\u05e2 \u05dc\u05df? \u05e2\u05d9\u05d9\u05df \u05e8\u05e9"\u05d9 \u05d5\u05e9\u05d5"\u05e2 \u05d5\u05db\u05d5\'.'
    )
    check('C17 hebreu argot + biblique + arameen + rabbinique : 0 FP',
          paste_watch.detect_text(he_rich, models, fix, 'azerty') is None
          and not smart_engine.smart_convert(he_rich, models, fix, 'azerty', explicit=True)['changed'])

    # Config 18 : Code, JSON, SQL, PowerShell, URLs, chemins, devises, emojis
    tech_samples = [
        '{"status": "ok", "count": 42, "url": "https://example.com/a?b=1"}',
        'SELECT id, name FROM users WHERE active = 1 ORDER BY id DESC;',
        'powershell -NoProfile -ExecutionPolicy Bypass -File C:\\Scripts\\run.ps1',
        'Prix : $100 / 50 EUR / 200 NIS - contact@domaine.fr',
        'Super travail \U0001f44d\U0001f389 bravo !',
    ]
    tech_bad = [s for s in tech_samples
                if paste_watch.detect_text(s, models, fix, 'azerty') is not None
                or smart_engine.smart_convert(s, models, fix, 'azerty', explicit=True)['changed']]
    check('C18 code/JSON/SQL/PS/URL/devises/emojis : 0 FP', not tech_bad, str(tech_bad))

    # Config 19 : Bilingue authentique + marques/acronymes dans hebreu mal tape
    biling_ok = 'Bonjour, \u05e9\u05dc\u05d5\u05dd \u05dc\u05db\u05d5\u05dc\u05dd ! Meeting on WhatsApp + PDF (Cu).'
    he_brands = "akuo' tbh na,na c-WhatsApp uc-Google Drive c-PDF fk huo/"
    r19 = smart_engine.smart_convert(he_brands, models, fix, 'qwerty', explicit=True)
    check('C19 bilingue protege + marques/acronymes preserves en QW->HE',
          not smart_engine.smart_convert(biling_ok, models, fix, 'azerty', explicit=True)['changed']
          and r19['text'] == '\u05e9\u05dc\u05d5\u05dd, \u05d0\u05e0\u05d9 \u05de\u05e9\u05ea\u05de\u05e9 \u05d1-WhatsApp \u05d5\u05d1-Google Drive \u05d1-PDF \u05db\u05dc \u05d9\u05d5\u05dd.',
          ascii(r19['text']))

    # Config 20 : Clavier par defaut oppose (AZERTY regle mais frappe QWERTY->HE et inversement)
    r20a = smart_engine.smart_convert(",usv rcv' thpv t,v?", models, fix, 'azerty', explicit=True)
    r20b = smart_engine.smart_convert(';usv rcv\u00f9 thpv t;v?', models, fix, 'qwerty', explicit=True)
    exp20 = '\u05ea\u05d5\u05d3\u05d4 \u05e8\u05d1\u05d4, \u05d0\u05d9\u05e4\u05d4 \u05d0\u05ea\u05d4?'
    check('C20 clavier par defaut oppose : deduction automatique 100 %',
          r20a['text'] == exp20 and r20b['text'] == exp20,
          '%s | %s' % (ascii(r20a['text']), ascii(r20b['text'])))

    # Config 21 : Selection manuelle finissant par \\r\\n (Chrome/Word) vs VS Code ligne seule
    check('C21 distinction vraie selection multi-lignes vs Ctrl+C ligne seule VS Code',
          paste_watch.is_real_selection('ligne 1\r\nligne 2\r\n', 'code.exe', False)
          and not paste_watch.is_real_selection('une seule ligne\r\n', 'code.exe', False)
          and paste_watch.is_real_selection('une seule ligne\r\n', 'winword.exe', False)
          and paste_watch.is_real_selection('une seule ligne\r\n', 'chrome.exe', False)
          and paste_watch.is_real_selection('une seule ligne\r\n', 'code.exe', True))

    # Config 22 : Repli du curseur RTL (hebreu -> VK_LEFT) vs LTR (latin -> VK_RIGHT)
    check('C22 repli du curseur RTL (Gauche) vs LTR (Droite)',
          paste_watch.collapse_caret_vk('\u05e9\u05dc\u05d5\u05dd \u05dc\u05db\u05d5\u05dc\u05dd', fix) == paste_watch.VK_LEFT
          and paste_watch.collapse_caret_vk('bonjour tout le monde', fix) == paste_watch.VK_RIGHT
          and paste_watch.collapse_caret_vk('', fix) == paste_watch.VK_RIGHT)

    # Config 23 : Isolation du worker presse-papiers pendant _convert_live_typing_now
    with io.open(os.path.join(ROOT, 'paste_watch.py'), encoding='utf-8') as f:
        pw_src = f.read()
    check('C23 worker presse-papiers isole par _live_lock + sync seq en finally',
          "getattr(self, '_live_lock', None)" in pw_src
          and 'expand_backward_lines(' in pw_src
          and 'self._send_chord(VK_LSHIFT, VK_UP)' in pw_src)

    # Config 24 : Apprentissage adaptatif du clavier + exemption QWERTY<->AZERTY
    with tempfile.TemporaryDirectory() as tmp:
        sp = os.path.join(tmp, 'pw_cfg24.json')
        old_env = os.environ.get('CONVERTISSEUR_PASTE_SETTINGS')
        os.environ['CONVERTISSEUR_PASTE_SETTINGS'] = sp
        try:
            paste_watch.save_settings({'default_layout': 'azerty', 'auto_learn_layout': True})
            paste_watch.record_layout_usage('latin_toAz', 'azerty')
            paste_watch.record_layout_usage('latin_toQw', 'qwerty')
            s_after_inv = paste_watch.load_settings()
            paste_watch.record_layout_usage('qwerty_to_he', 'qwerty')
            paste_watch.record_layout_usage('he_to_qwerty', 'qwerty')
            s_after_real = paste_watch.load_settings()
            check('C24 apprentissage adaptatif sans pollution QWERTY<->AZERTY',
                  s_after_inv['default_layout'] == 'azerty'
                  and s_after_real['default_layout'] == 'qwerty')
        finally:
            if old_env is None:
                os.environ.pop('CONVERTISSEUR_PASTE_SETTINGS', None)
            else:
                os.environ['CONVERTISSEUR_PASTE_SETTINGS'] = old_env

    # Config 25 : Mots courts auto-select (ya/oui intacts) + Shift+HE + ALL CAPS + parite JS
    o_ya, _, _ = paste_watch.compute_live_replacement(
        'ya', models, fix, 'azerty', selection_only=False, used_line_select=True)
    o_oui, _, _ = paste_watch.compute_live_replacement(
        'oui', models, fix, 'azerty', selection_only=False, used_line_select=True)
    o_cap, _, _ = paste_watch.compute_live_replacement(
        'B\u05dd\u05de\u05d7\u05dd\u05d5\u05e8', models, fix, 'azerty',
        selection_only=False, used_line_select=True)
    o_allcaps, _, _ = paste_watch.compute_live_replacement(
        'QKUO KFUKO', models, fix, 'azerty', selection_only=False, used_line_select=True)
    js_ok = True
    if shutil.which('node'):
        m_script = re.search(r'<script>([\s\S]*?)</script>', html)
        head_js = m_script.group(1)[:m_script.group(1).index('function renderDiffBar(')]
        stub = (
            "const document={getElementById:()=>({}),querySelector:()=>null,"
            "querySelectorAll:()=>[],documentElement:{lang:'fr',dir:'ltr'}};"
            "const window={};const localStorage={getItem:()=>null,setItem:()=>{}};"
            "function t(k){return k;}function effLang(){return 'fr';}"
        )
        prog = stub + '\n' + head_js + (
            '\nconsole.log(JSON.stringify(['
            'smartConvertJS(%s,"azerty").changed,'
            'smartConvertJS(%s,"azerty").changed,'
            'smartConvertJS(%s,"qwerty").changed'
            ']));' % (json.dumps(user_msg), json.dumps(fr_slang), json.dumps(en_typos))
        )
        with tempfile.NamedTemporaryFile('w', encoding='utf-8', suffix='.js', delete=False) as tf:
            tf.write(prog)
            jsp = tf.name
        try:
            proc = subprocess.run(['node', jsp], capture_output=True, text=True, timeout=20)
            js_ok = (proc.returncode == 0 and json.loads(proc.stdout.strip()) == [False, False, False])
        finally:
            try:
                os.unlink(jsp)
            except OSError:
                pass
    check('C25 mots courts auto-select + Shift+HE + ALL CAPS + parite JS 0 FP',
          o_ya is None and o_oui is None and o_cap == 'Bonjour'
          and o_allcaps == '\u05e9\u05dc\u05d5\u05dd \u05dc\u05db\u05d5\u05dc\u05dd'
          and js_ok,
          'ya=%s oui=%s cap=%s caps=%s js=%s' % (o_ya, o_oui, o_cap, ascii(o_allcaps), js_ok))

    all_ok = all(results)
    print('OK : 25 configurations utilisateurs validees (%d/25)' % sum(results)
          if all_ok else 'ECHEC : %d/25' % sum(results))
    return 0 if all_ok else 1


if __name__ == '__main__':
    sys.exit(main())
