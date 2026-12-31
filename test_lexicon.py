# -*- coding: utf-8 -*-
"""Tests du dictionnaire hors ligne (lexicon.py, lexicon.bin et Bloom JS).

Couvre :
  1. Integrite de lexicon.bin et du bloc Bloom dans convertisseur.html
  2. Francais : accents, ligatures, elisions, traits d'union, termes tech/judaiques
  3. Anglais : contractions, mots composes, acronymes courants
  4. Hebreu moderne, biblique (niqqud, maqaf, vav inversif), Mishna, Talmud
     (arameen babylonien, Kaddish, Zohar), prefixes/suffixes et abreviations
     rabbiniques (rashei tevot)
  5. Rejet strict des mots mal tapes (QWERTY/AZERTY, sofit interne, etc.)
  6. Parite du filtre de Bloom JS dans convertisseur.html sous Node.js

Usage : python test_lexicon.py   (exit 0 = OK, exit 1 = echec)
"""
import json
import os
import re
import shutil
import subprocess
import sys
import tempfile
import time

import gen_lexicon
import lexicon

ROOT = os.path.dirname(os.path.abspath(__file__))
results = []


def check(name, cond, detail=''):
    results.append(bool(cond))
    print('%s %s %s' % (
        'PASS' if cond else 'FAIL',
        name,
        str(detail).encode('ascii', 'backslashreplace').decode('ascii'),
    ))


def main():
    check('gen_lexicon --check', gen_lexicon.check_only() == 0)

    t0 = time.perf_counter()
    ok = lexicon.load()
    dt = (time.perf_counter() - t0) * 1000.0
    st = lexicon.stats()
    check('lexicon.bin charge', ok and lexicon.is_loaded(), '%.1f ms' % dt)
    check('couverture FR >= 300k', st.get('fr', 0) >= 300000, str(st.get('fr')))
    check('couverture HE >= 400k', st.get('he', 0) >= 400000, str(st.get('he')))
    check('couverture AR >= 900', st.get('ar', 0) >= 900, str(st.get('ar')))
    check('couverture EN >= 90k', st.get('en', 0) >= 90000, str(st.get('en')))

    # 2. Francais valide
    fr_valid = [
        'bonjour', 'aussi', "qu'il", "c'est", "j'ai", 'avec', 'raccourci',
        'frappes', 'erreurs', 'clavier', 'qwerty', 'azerty', 'rashi',
        'talmud', 'torah', 'shabbat', 'halakha', 'zohar', 'allez-vous',
        "aujourd'hui", 'qu\u2019est-ce', 'a-t-il', 'd\u00e9j\u00e0',
        'tr\u00e8s', 'fran\u00e7ais', '\u0153uvre', 'ca', 'va', 'oui', 'non',
    ]
    fr_missed = [w for w in fr_valid if not lexicon.is_french_word(w)]
    check('mots francais valides reconnus (%d)' % len(fr_valid),
          not fr_missed, str(fr_missed))

    # 3. Anglais valide
    en_valid = [
        'hello', 'world', "don't", "can't", "i'm", "it's", "world's",
        'keyboard', 'shortcut', 'qwerty', 'azerty', 'rashi', 'talmud',
        'well-known', 'iOS', 'Berklee',
    ]
    en_missed = [w for w in en_valid if not lexicon.is_english_word(w)]
    check('mots anglais valides reconnus (%d)' % len(en_valid),
          not en_missed, str(en_missed))

    # 4. Hebreu moderne, biblique, arameen, talmudique, rabbinique
    he_valid = [
        '\u05e9\u05dc\u05d5\u05dd', '\u05dc\u05db\u05d5\u05dc\u05dd',
        '\u05e9\u05dc\u05d5\u05de\u05da', '\u05d1\u05e8\u05d0\u05e9\u05d9\u05ea',
        '\u05d1\u05bc\u05b0\u05e8\u05b5\u05d0\u05e9\u05c1\u05b4\u05d9\u05ea',
        '\u05d0\u05b5\u05ea\u05be\u05d4\u05b7\u05e9\u05bc\u05c1\u05b8\u05de\u05b7\u05d9\u05b4\u05dd',
        '\u05d5\u05d9\u05d0\u05de\u05e8', '\u05d5\u05d9\u05d4\u05d9',
        '\u05de\u05d0\u05d9', '\u05e7\u05d0', '\u05de\u05e9\u05de\u05e2',
        '\u05dc\u05df', '\u05d3\u05d0\u05de\u05e8', '\u05d3\u05d0\u05de\u05e8\u05d9\u05e0\u05df',
        '\u05e8\u05d1\u05d0', '\u05d0\u05d1\u05d9\u05d9',
        '\u05d4\u05dc\u05db\u05ea\u05d0', '\u05d3\u05d0\u05d5\u05e8\u05d9\u05d9\u05ea\u05d0',
        '\u05de\u05d3\u05e8\u05d1\u05e0\u05df', '\u05ea\u05d9\u05d5\u05d1\u05ea\u05d0',
        '\u05de\u05e1\u05ea\u05d1\u05e8\u05d0', '\u05d9\u05ea\u05d2\u05d3\u05dc',
        '\u05d5\u05d9\u05ea\u05e7\u05d3\u05e9', '\u05e9\u05de\u05d9\u05d4',
        '\u05d1\u05e2\u05dc\u05de\u05d0', '\u05db\u05e8\u05e2\u05d5\u05ea\u05d9\u05d4',
        '\u05e8\u05e9"\u05d9', '\u05d5\u05e8\u05e9"\u05d9',
        '\u05e8\u05de\u05d1"\u05dd', '\u05e7\u05de"\u05dc',
        '\u05d3"\u05d4', '\u05d1\u05e1"\u05d3', '\u05e9\u05d5"\u05e2',
        "\u05d5\u05db\u05d5'", '\u05d0\u05e2"\u05d2',
        '\u05d1\u05e0\u05d9\u05d9\u05e0\u05d9\u05dd\u05e3',  # artefact ':' -> final pe
    ]
    he_missed = [w for w in he_valid if not lexicon.is_hebrew_word(w)]
    check('mots hebreux/bibliques/arameens/rabbiniques reconnus (%d)' % len(he_valid),
          not he_missed, str(he_missed))

    # 5. Rejet strict des mots mal tapes
    lat_bad = [
        'qussi', 'au4il', 'c4est', 'j4qi', 'qvec', 'rqccoyrci', 'frqppes',
        'cq', 'vq', 'qkuo', 'akuo', 'nv', 'sqlut', 'co;;ent', ';onde',
        'zhqt', 'qre', ',y', 'nq,e', 'sdfgh', 'fghj', 'wxcv',
    ]
    lat_fp = [w for w in lat_bad if lexicon.classify_latin(w) is not None]
    check('aucun faux positif sur mots latins mal tapes (%d)' % len(lat_bad),
          not lat_fp, str(lat_fp))

    he_bad = [
        '\u05e0\u05dd\u05de\u05d7\u05dd\u05d5\u05e8',  # bonjour
        '\u05d0\u05dd\u05d5\u05d0',                    # tout
        '\u05da\u05e7',                                # le
        '\u05e3\u05dd\u05de\u05d2\u05e7',              # monde
        'B\u05dd\u05de\u05d7\u05dd\u05d5\u05e8',       # Bonjour
        '\u05d9\u05e7\u05da\u05da\u05dd',              # hello
    ]
    he_fp = [w for w in he_bad if lexicon.is_hebrew_word(w)]
    check('aucun faux positif sur mots hebreux mal tapes (%d)' % len(he_bad),
          not he_fp, str(he_fp))

    # 6. Parite du filtre de Bloom JS dans convertisseur.html sous Node.js
    if shutil.which('node'):
        with open(os.path.join(ROOT, 'convertisseur.html'), encoding='utf-8') as f:
            html = f.read()
        m_lex = re.search(r'// <lexicon:generated>[\s\S]*?// </lexicon:generated>', html)
        m_se = re.search(r'// --- Moteur de detection intelligente[\s\S]*?(?=\nfunction smartTokenize\()', html)
        if m_lex and m_se:
            prog = '\n'.join([
                m_lex.group(0),
                m_se.group(0),
                'const checks = [',
                '  lexIsLatinWord("bonjour"),',
                '  lexIsLatinWord("qu\'il"),',
                '  lexIsLatinWord("qwerty"),',
                '  lexIsLatinWord("azerty"),',
                '  lexIsLatinWord("rashi"),',
                '  !lexIsLatinWord("qussi"),',
                '  !lexIsLatinWord("au4il"),',
                '  !lexIsLatinWord("qvec"),',
                '  lexIsHebrewWord("\\u05e9\\u05dc\\u05d5\\u05dd"),',
                '  lexIsHebrewWord("\\u05dc\\u05db\\u05d5\\u05dc\\u05dd"),',
                '  lexIsHebrewWord("\\u05d3\\u05d0\\u05de\\u05e8\\u05d9\\u05e0\\u05df"),',
                '  lexIsHebrewWord("\\u05e8\\u05e9\\"\\u05d9"),',
                '  lexIsHebrewWord("\\u05d0\\u05b5\\u05ea\\u05be\\u05d4\\u05b7\\u05e9\\u05bc\\u05c1\\u05b8\\u05de\\u05b7\\u05d9\\u05b4\\u05dd"),',
                '  !lexIsHebrewWord("\\u05e0\\u05dd\\u05de\\u05d7\\u05dd\\u05d5\\u05e8"),',
                '  !lexIsHebrewWord("\\u05da\\u05e7"),',
                '];',
                'console.log(JSON.stringify(checks));',
            ])
            with tempfile.NamedTemporaryFile('w', encoding='utf-8', suffix='.js', delete=False) as tf:
                tf.write(prog)
                sp = tf.name
            try:
                proc = subprocess.run(['node', sp], capture_output=True, text=True, timeout=20)
            finally:
                try:
                    os.unlink(sp)
                except OSError:
                    pass
            ok_js = proc.returncode == 0 and all(json.loads(proc.stdout.strip()))
            check('filtre de Bloom JS dans convertisseur.html (node)', ok_js,
                  (proc.stdout or proc.stderr)[:120])
        else:
            check('filtre de Bloom JS extractible', False)

    all_ok = all(results)
    print('OK : dictionnaire hors ligne (%d verifications)' % len(results)
          if all_ok else 'ECHEC : voir ci-dessus')
    return 0 if all_ok else 1


if __name__ == '__main__':
    sys.exit(main())
