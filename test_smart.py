# -*- coding: utf-8 -*-
"""Tests du moteur de detection intelligente sans selection (smart_engine.py).

Couvre :
  1. Phrases completes mal tapees (HE <-> AZERTY/QWERTY)
  2. Phrases mixtes (partie bien ecrite conservee + partie mal tapee convertie)
  3. Reconnaissance AZERTY <-> QWERTY (latin -> latin), complete et partielle
  4. Textes bilingues authentiques (zero faux positif)
  5. Packs de langues telechargeables (ex. Russe)

Usage : python test_smart.py   (exit 0 = OK, exit 1 = echec)
"""
import importlib.util
import os
import sys
import tempfile

import lang_packs
import paste_watch
import smart_engine

ROOT = os.path.dirname(os.path.abspath(__file__))
results = []


def check(name, cond, detail=''):
    results.append(bool(cond))
    print('%s %s %s' % ('PASS' if cond else 'FAIL', name,
                        str(detail).encode('ascii', 'backslashreplace').decode('ascii')))


def load_fix():
    spec = importlib.util.spec_from_file_location(
        'fix_pp_smart', os.path.join(ROOT, 'fix-presse-papiers.py'))
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


def main():
    with open(os.path.join(ROOT, 'convertisseur.html'), encoding='utf-8') as f:
        html = f.read()
    models = paste_watch.load_models(html)
    fix = load_fix()

    # 1. Phrases completes
    r = smart_engine.smart_convert('qkuo', models, fix, 'azerty', explicit=True)
    check('complet AZERTY->HE (qkuo)', r['changed'] and r['text'] == '\u05e9\u05dc\u05d5\u05dd', ascii(r['text']))

    r = smart_engine.smart_convert('akuo', models, fix, 'azerty', explicit=True)
    check('complet QWERTY->HE (akuo)', r['changed'] and r['text'] == '\u05e9\u05dc\u05d5\u05dd'
          and r['detected_layout'] == 'qwerty', '%s/%s' % (r['detected_layout'], ascii(r['text'])))

    r = smart_engine.smart_convert(
        '\u05e0\u05dd\u05de\u05d7\u05dd\u05d5\u05e8 \u05d0\u05dd\u05d5\u05d0 \u05da\u05e7 \u05e3\u05dd\u05de\u05d2\u05e7',
        models, fix, 'qwerty', explicit=True)
    check('complet HE->AZERTY (auto reconnu malgre defaut QWERTY)',
          r['changed'] and r['text'] == 'bonjour tout le monde' and r['detected_layout'] == 'azerty',
          '%s/%s' % (r['detected_layout'], ascii(r['text'])))

    r = smart_engine.smart_convert(
        "\u05d9\u05e7\u05da\u05da\u05dd '\u05dd\u05e8\u05da\u05d2",
        models, fix, 'azerty', explicit=True)
    check('complet HE->QWERTY (auto reconnu malgre defaut AZERTY)',
          r['changed'] and r['text'] == 'hello world' and r['detected_layout'] == 'qwerty',
          '%s/%s' % (r['detected_layout'], ascii(r['text'])))

    # 2. Mixte : francais bien ecrit + hebreu mal tape (FR sur clavier HE)
    bad_fr_in_he = paste_watch.convert_for_layout('je vais bien merci', 'azerty', 'toHe', fix)
    mixed1 = 'Bonjour tout le monde, ' + bad_fr_in_he
    r = smart_engine.smart_convert(mixed1, models, fix, 'azerty', explicit=True)
    check('mixte FR bon + HE mal tape -> AZERTY',
          r['changed'] and r['text'] == 'Bonjour tout le monde, je vais bien merci'
          and r['kept_words'] >= 4 and r['converted_words'] >= 4,
          ascii(r['text']))

    # 2b. Mixte : anglais bien ecrit + hebreu mal tape (EN sur clavier HE)
    bad_en_in_he = paste_watch.convert_for_layout('hello world today', 'qwerty', 'toHe', fix)
    mixed2 = 'Good morning everyone, ' + bad_en_in_he
    r = smart_engine.smart_convert(mixed2, models, fix, 'azerty', explicit=True)
    check('mixte EN bon + HE mal tape -> QWERTY',
          r['changed'] and r['text'] == 'Good morning everyone, hello world today'
          and r['detected_layout'] == 'qwerty',
          '%s/%s' % (r['detected_layout'], ascii(r['text'])))

    # 2c. Mixte : hebreu bien ecrit + latin mal tape (HE sur AZERTY)
    bad_he_in_az = paste_watch.convert_for_layout('\u05de\u05d4 \u05e9\u05dc\u05d5\u05de\u05da \u05d4\u05d9\u05d5\u05dd', 'azerty', 'toFr', fix)
    mixed3 = '\u05e9\u05dc\u05d5\u05dd \u05dc\u05db\u05d5\u05dc\u05dd, ' + bad_he_in_az
    r = smart_engine.smart_convert(mixed3, models, fix, 'azerty', explicit=True)
    check('mixte HE bon + AZERTY mal tape -> HE',
          r['changed'] and r['text'] == '\u05e9\u05dc\u05d5\u05dd \u05dc\u05db\u05d5\u05dc\u05dd, \u05de\u05d4 \u05e9\u05dc\u05d5\u05de\u05da \u05d4\u05d9\u05d5\u05dd',
          ascii(r['text']))

    # 2d. Mixte meme script (Latin) : FR bon + HE tape sur AZERTY (sans separateur de script!)
    mixed4 = 'Bonjour tout le monde ' + bad_he_in_az
    r = smart_engine.smart_convert(mixed4, models, fix, 'azerty', explicit=True)
    check('mixte meme script : FR bon + HE tape en AZERTY',
          r['changed'] and r['text'] == 'Bonjour tout le monde \u05de\u05d4 \u05e9\u05dc\u05d5\u05de\u05da \u05d4\u05d9\u05d5\u05dd',
          ascii(r['text']))

    # 3. Reconnaissance QWERTY <-> AZERTY (latin -> latin)
    # Francais tape sur clavier QWERTY :
    fr_on_qw = fix.convert('salut comment ca va avec ton ami', fix.AZ_TO_QW)
    r = smart_engine.smart_convert(fr_on_qw, models, fix, 'azerty', explicit=True)
    check('QWERTY->AZERTY phrase complete FR',
          r['changed'] and r['text'] == 'salut comment ca va avec ton ami',
          '%s | %s' % (r['label'], ascii(r['text'])))

    # Anglais tape sur clavier AZERTY :
    en_on_az = fix.convert('what are you doing with the wrong keyboard', fix.QW_TO_AZ)
    r = smart_engine.smart_convert(en_on_az, models, fix, 'azerty', explicit=True)
    check('AZERTY->QWERTY phrase complete EN',
          r['changed'] and r['text'] == 'what are you doing with the wrong keyboard',
          '%s | %s' % (r['label'], ascii(r['text'])))

    # Mixte : debut bien ecrit en anglais + fin en francais tape sur QWERTY
    fr_part_on_qw = fix.convert("j'ai un probleme avec mon clavier", fix.AZ_TO_QW)
    mixed_ll = 'Hello world, ' + fr_part_on_qw
    r = smart_engine.smart_convert(mixed_ll, models, fix, 'azerty', explicit=True)
    check('mixte EN bon + FR tape sur QWERTY (split point)',
          r['changed'] and r['text'].startswith('Hello world, ')
          and 'clavier' in r['text'] and 'probleme' in r['text'],
          ascii(r['text']))

    # 4. Textes bien ecrits (y compris bilingues) : ZERO faux positif
    valids = [
        'Bonjour tout le monde, comment allez-vous aujourd hui ?',
        'Hello world, how are you doing today?',
        '\u05e9\u05dc\u05d5\u05dd \u05dc\u05db\u05d5\u05dc\u05dd, \u05de\u05d4 \u05e9\u05dc\u05d5\u05de\u05da \u05d4\u05d9\u05d5\u05dd?',
        'Bonjour tout le monde, \u05e9\u05dc\u05d5\u05dd \u05dc\u05db\u05d5\u05dc\u05dd',
        '\u05e9\u05dc\u05d5\u05dd \u05dc\u05db\u05d5\u05dc\u05dd, je suis ravi de vous voir',
        'https://github.com/28-create/convertisseur-clavier',
        'user@example.com',
        'C:\\Users\\Mimran\\Documents\\test.txt',
    ]
    for v in valids:
        r = smart_engine.smart_convert(v, models, fix, 'azerty', explicit=True)
        check('aucune modification sur texte valide : %s' % ascii(v[:30]),
              not r['changed'] and r['text'] == v,
              '' if not r['changed'] else 'change en: %s (%s)' % (ascii(r['text']), r['label']))

    # 5. Avec pack Russe telecharge
    with tempfile.TemporaryDirectory() as tmp:
        lang_packs.install_from_file(os.path.join(ROOT, 'lang-packs', 'ru.json'), folder=tmp)
        packs = lang_packs.load_all_installed(tmp)
        r = smart_engine.smart_convert('Bonjour tout le monde, ghbdtn rfr ltkf',
                                       models, fix, 'azerty', packs=packs, explicit=True)
        check('mixte FR bon + Russe tape en QWERTY (pack installe)',
              r['changed'] and r['text'] == 'Bonjour tout le monde, \u043f\u0440\u0438\u0432\u0435\u0442 \u043a\u0430\u043a \u0434\u0435\u043b\u0430',
              '%s | %s' % (r['label'], ascii(r['text'])))

        r2 = smart_engine.smart_convert(
            '\u041f\u0440\u0438\u0432\u0435\u0442 \u043a\u0430\u043a \u0434\u0435\u043b\u0430, ' + bad_fr_in_he,
            models, fix, 'azerty', packs=packs, explicit=True)
        check('mixte vrai Russe + FR tape en HE',
              r2['changed'] and r2['text'] == '\u041f\u0440\u0438\u0432\u0435\u0442 \u043a\u0430\u043a \u0434\u0435\u043b\u0430, je vais bien merci',
              ascii(r2['text']))

    ok = all(results)
    print('OK : moteur intelligent (%d verifications)' % len(results) if ok
          else 'ECHEC : voir ci-dessus')
    return 0 if ok else 1


if __name__ == '__main__':
    sys.exit(main())
