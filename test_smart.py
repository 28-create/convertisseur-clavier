# -*- coding: utf-8 -*-
"""Tests exhaustifs du moteur intelligent Viterbi + dictionnaire (smart_engine.py).

Couvre :
  1. Phrases completes mal tapees (HE <-> AZERTY/QWERTY)
  2. Selection exacte sur plusieurs longueurs (court, moyen, long, multi-lignes)
     et dans les deux sens, precede de la meme langue ou d'une autre langue :
       [bon]+[mauvais], [mauvais]+[bon], [bon]+[mauvais]+[bon]
  3. Reconnaissance QWERTY <-> AZERTY (courtes, longues, majuscules, apostrophes,
     ex. "JE VEUX QUSSI AU4IL DETECTE QVEC LE RQCCOYRCI LES ERREURS DE FRQPPES QWERTY AZERTY")
  4. Arameen, Hebreu biblique (niqqud, maqaf), Mishna, Talmud, Kaddish et
     abreviations rabbiniques (רש"י, רמב"ם, קמ"ל, שו"ע, וכו') — zero faux positif
     + recuperation d'arameen mal tape
  5. Textes bilingues authentiques, URL, chemins, acronymes (zero faux positif)
  6. Packs de langues telechargeables (ex. Russe)
  7. Parite JS <-> Python (smartConvertJS dans convertisseur.html) sur 20 cas

Usage : python test_smart.py   (exit 0 = OK, exit 1 = echec)
"""
import importlib.util
import json
import os
import re
import shutil
import subprocess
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

    # 2. Selection exacte multi-longueurs, deux sens, meme langue & autre langue
    bad_fr_in_he = paste_watch.convert_for_layout('je vais bien merci', 'azerty', 'toHe', fix)
    bad_en_in_he = paste_watch.convert_for_layout('hello world today', 'qwerty', 'toHe', fix)
    bad_he_in_az = paste_watch.convert_for_layout('\u05de\u05d4 \u05e9\u05dc\u05d5\u05de\u05da \u05d4\u05d9\u05d5\u05dd', 'azerty', 'toFr', fix)
    bad_he_long_az = paste_watch.convert_for_layout(
        '\u05d0\u05e0\u05d9 \u05e8\u05d5\u05e6\u05d4 \u05dc\u05db\u05ea\u05d5\u05d1 \u05d4\u05d5\u05d3\u05e2\u05d4 \u05d7\u05e9\u05d5\u05d1\u05d4 \u05d4\u05d9\u05d5\u05dd',
        'azerty', 'toFr', fix)
    bad_fr_long_he = paste_watch.convert_for_layout(
        'je voudrais envoyer un message tres important demain matin', 'azerty', 'toHe', fix)

    seg_cases = [
        # Autre langue avant
        ('mixte FR bon + HE mal tape -> AZERTY',
         'Bonjour tout le monde, ' + bad_fr_in_he,
         'Bonjour tout le monde, je vais bien merci'),
        ('mixte EN bon + HE mal tape -> QWERTY',
         'Good morning everyone, ' + bad_en_in_he,
         'Good morning everyone, hello world today'),
        ('mixte HE bon + AZERTY mal tape -> HE',
         '\u05e9\u05dc\u05d5\u05dd \u05dc\u05db\u05d5\u05dc\u05dd, ' + bad_he_in_az,
         '\u05e9\u05dc\u05d5\u05dd \u05dc\u05db\u05d5\u05dc\u05dd, \u05de\u05d4 \u05e9\u05dc\u05d5\u05de\u05da \u05d4\u05d9\u05d5\u05dd'),
        # Meme script Latin : FR bon + HE tape sur AZERTY
        ('meme script Latin : FR bon + HE tape en AZERTY',
         'Bonjour tout le monde ' + bad_he_in_az,
         'Bonjour tout le monde \u05de\u05d4 \u05e9\u05dc\u05d5\u05de\u05da \u05d4\u05d9\u05d5\u05dd'),
        # Meme script Hebreu : HE bon + FR tape sur clavier HE (court, moyen, majuscule)
        ('meme script HE : HE bon + 1 mot FR-en-HE',
         '\u05e7\u05d5\u05e8\u05d0\u05d9\u05dd \u05dc\u05d9 \u05d3\u05d5\u05d3, \u05e0\u05dd\u05de\u05d7\u05dd\u05d5\u05e8',
         '\u05e7\u05d5\u05e8\u05d0\u05d9\u05dd \u05dc\u05d9 \u05d3\u05d5\u05d3, bonjour'),
        ('meme script HE : HE bon + phrase FR-en-HE',
         '\u05e9\u05dc\u05d5\u05dd \u05dc\u05db\u05d5\u05dc\u05dd, \u05e0\u05dd\u05de\u05d7\u05dd\u05d5\u05e8 \u05d0\u05dd\u05d5\u05d0 \u05da\u05e7 \u05e3\u05dd\u05de\u05d2\u05e7',
         '\u05e9\u05dc\u05d5\u05dd \u05dc\u05db\u05d5\u05dc\u05dd, bonjour tout le monde'),
        ('meme script HE : HE bon + FR capitalise en HE',
         '\u05e9\u05dc\u05d5\u05dd \u05dc\u05db\u05d5\u05dc\u05dd \u05d0\u05d9\u05da \u05d0\u05ea\u05dd? B\u05dd\u05de\u05d7\u05dd\u05d5\u05e8 \u05d0\u05dd\u05d5\u05d0 \u05da\u05e7 \u05e3\u05dd\u05de\u05d2\u05e7',
         '\u05e9\u05dc\u05d5\u05dd \u05dc\u05db\u05d5\u05dc\u05dd \u05d0\u05d9\u05da \u05d0\u05ea\u05dd? Bonjour tout le monde'),
        # [mauvais] + [bon]
        ('ordre inverse [mauvais]+[bon] en HE',
         '\u05e0\u05dd\u05de\u05d7\u05dd\u05d5\u05e8 \u05d0\u05dd\u05d5\u05d0 \u05da\u05e7 \u05e3\u05dd\u05de\u05d2\u05e7, \u05e9\u05dc\u05d5\u05dd \u05dc\u05db\u05d5\u05dc\u05dd',
         'bonjour tout le monde, \u05e9\u05dc\u05d5\u05dd \u05dc\u05db\u05d5\u05dc\u05dd'),
        # [bon] + [mauvais] + [bon] (sandwich dans les deux scripts)
        ('sandwich HE bon + FR-en-HE + HE bon',
         '\u05e9\u05dc\u05d5\u05dd \u05dc\u05db\u05d5\u05dc\u05dd, \u05e0\u05dd\u05de\u05d7\u05dd\u05d5\u05e8 \u05d0\u05dd\u05d5\u05d0 \u05da\u05e7 \u05e3\u05dd\u05de\u05d2\u05e7, \u05de\u05d4 \u05e0\u05e9\u05de\u05e2?',
         '\u05e9\u05dc\u05d5\u05dd \u05dc\u05db\u05d5\u05dc\u05dd, bonjour tout le monde, \u05de\u05d4 \u05e0\u05e9\u05de\u05e2?'),
        ('sandwich FR bon + HE-en-AZ + FR bon',
         "Je voulais dire qkuo kfuko mais j'ai oubli\u00e9",
         "Je voulais dire \u05e9\u05dc\u05d5\u05dd \u05dc\u05db\u05d5\u05dc\u05dd mais j'ai oubli\u00e9"),
        # Long texte multi-lignes (preservation exacte des retours a la ligne)
        ('long texte multi-lignes FR + HE-en-AZ + FR',
         'Bonjour a toute la famille,\n' + bad_he_long_az + '\nMerci beaucoup et a demain.',
         'Bonjour a toute la famille,\n\u05d0\u05e0\u05d9 \u05e8\u05d5\u05e6\u05d4 \u05dc\u05db\u05ea\u05d5\u05d1 \u05d4\u05d5\u05d3\u05e2\u05d4 \u05d7\u05e9\u05d5\u05d1\u05d4 \u05d4\u05d9\u05d5\u05dd\nMerci beaucoup et a demain.'),
        ('long texte multi-lignes HE + FR-en-HE + HE',
         '\u05e9\u05dc\u05d5\u05dd \u05dc\u05db\u05d5\u05dc\u05dd,\n' + bad_fr_long_he + '\n\u05ea\u05d5\u05d3\u05d4 \u05e8\u05d1\u05d4!',
         '\u05e9\u05dc\u05d5\u05dd \u05dc\u05db\u05d5\u05dc\u05dd,\nje voudrais envoyer un message tres important demain matin\n\u05ea\u05d5\u05d3\u05d4 \u05e8\u05d1\u05d4!'),
    ]
    for label, inp, exp in seg_cases:
        r = smart_engine.smart_convert(inp, models, fix, 'azerty', explicit=True)
        check(label, r['changed'] and r['text'] == exp, ascii(r['text']))

    # 3. Reconnaissance QWERTY <-> AZERTY (courte, partielle, longue, majuscules)
    user_qw = 'JE VEUX QUSSI AU4IL DETECTE QVEC LE RQCCOYRCI LES ERREURS DE FRQPPES QWERTY AZERTY'
    user_exp = "JE VEUX AUSSI QU'IL DETECTE AVEC LE RACCOYRCI LES ERREURS DE FRAPPES QWERTY AZERTY"
    r = smart_engine.smart_convert(user_qw, models, fix, 'azerty', explicit=True)
    check('QWERTY->AZERTY exemple utilisateur MAJUSCULES (preserve QWERTY AZERTY)',
          r['changed'] and r['text'] == user_exp and r['is_latin_inversion']
          and r['label'] == 'QWERTY \u2192 AZERTY',
          '%s | %s' % (r['label'], ascii(r['text'])))

    qw_az_cases = [
        ('QW->AZ court : qvec', 'qvec', 'avec'),
        ('QW->AZ court : au4il', 'au4il', "qu'il"),
        ('QW->AZ court : c4est', 'c4est', "c'est"),
        ('QW->AZ court : j4qi', 'j4qi', "j'ai"),
        ('QW->AZ court : cq vq (ne devient PAS hebreu)', 'cq vq', 'ca va'),
        ('QW->AZ partiel : Bonjour, qvec plaisir', 'Bonjour, qvec plaisir', 'Bonjour, avec plaisir'),
        ('QW->AZ apostrophe preservee : je t\'qime', "je t'qime", "je t'aime"),
        ('QW->AZ apostrophe preservee : c\'est vrqi', "c'est vrqi", "c'est vrai"),
        ('QW->AZ apostrophe + ; : j\'qi un proble;e', "j'qi un proble;e", "j'ai un probleme"),
        ('QW->AZ accents numeriques : d2j0 tr7s frqn9qis', 'd2j0 tr7s frqn9qis', 'd\u00e9j\u00e0 tr\u00e8s fran\u00e7ais'),
        ('QW->AZ phrase complete FR',
         fix.convert('salut comment ca va avec ton ami', fix.AZ_TO_QW),
         'salut comment ca va avec ton ami'),
        ('AZ->QW phrase complete EN',
         fix.convert('what are you doing with the wrong keyboard', fix.QW_TO_AZ),
         'what are you doing with the wrong keyboard'),
        ('mixte EN bon + FR tape sur QWERTY',
         'Hello world, ' + fix.convert("j'ai un probleme avec mon clavier", fix.AZ_TO_QW),
         "Hello world, j'ai un probleme avec mon clavier"),
    ]
    for label, inp, exp in qw_az_cases:
        r = smart_engine.smart_convert(inp, models, fix, 'azerty', explicit=True)
        check(label, r['changed'] and r['text'] == exp and r['is_latin_inversion'],
              '%s | %s' % (r['label'], ascii(r['text'])))

    # 4. Arameen, Biblique, Mishna, Talmud, Kaddish et abreviations rabbiniques
    sacred_valids = [
        '\u05d1\u05e8\u05d0\u05e9\u05d9\u05ea \u05d1\u05e8\u05d0 \u05d0\u05dc\u05d4\u05d9\u05dd \u05d0\u05ea \u05d4\u05e9\u05de\u05d9\u05dd \u05d5\u05d0\u05ea \u05d4\u05d0\u05e8\u05e5',
        '\u05d1\u05bc\u05b0\u05e8\u05b5\u05d0\u05e9\u05c1\u05b4\u05d9\u05ea \u05d1\u05bc\u05b8\u05e8\u05b8\u05d0 \u05d0\u05b1\u05dc\u05b9\u05d4\u05b4\u05d9\u05dd \u05d0\u05b5\u05ea \u05d4\u05b7\u05e9\u05bc\u05c1\u05b8\u05de\u05b7\u05d9\u05b4\u05dd \u05d5\u05b0\u05d0\u05b5\u05ea\u05be\u05d4\u05b8\u05d0\u05b8\u05e8\u05b6\u05e5',
        '\u05de\u05d0\u05d9\u05de\u05ea\u05d9 \u05e7\u05d5\u05e8\u05d9\u05df \u05d0\u05ea \u05e9\u05de\u05e2 \u05d1\u05e2\u05e8\u05d1\u05d9\u05ea \u05de\u05e9\u05e2\u05d4 \u05e9\u05d4\u05db\u05d4\u05e0\u05d9\u05dd \u05e0\u05db\u05e0\u05e1\u05d9\u05dd \u05dc\u05d0\u05db\u05d5\u05dc \u05d1\u05ea\u05e8\u05d5\u05de\u05ea\u05df',
        '\u05ea\u05e0\u05d5 \u05e8\u05d1\u05e0\u05df \u05de\u05d0\u05d9 \u05e7\u05d0 \u05de\u05e9\u05de\u05e2 \u05dc\u05df \u05d3\u05d0\u05de\u05e8 \u05e8\u05d1\u05d0 \u05d0\u05d1\u05d9\u05d9 \u05d5\u05e8\u05d1\u05d0 \u05d4\u05dc\u05db\u05d4 \u05db\u05e8\u05d1\u05d0',
        '\u05d1\u05e1"\u05d3, \u05e2\u05d9\u05d9\u05df \u05e8\u05e9"\u05d9 \u05d3"\u05d4 \u05d5\u05d4\u05d0 \u05e7\u05de"\u05dc, \u05ea\u05d5\u05e1\u05e4\u05d5\u05ea \u05d5\u05e8\u05de\u05d1"\u05dd \u05d4\u05dc\' \u05e9\u05d1\u05ea \u05e4"\u05d0, \u05e9\u05d5"\u05e2 \u05d0\u05d5"\u05d7 \u05e1\u05d9\' \u05d0\' \u05d5\u05db\u05d5\'',
        '\u05d9\u05ea\u05d2\u05d3\u05dc \u05d5\u05d9\u05ea\u05e7\u05d3\u05e9 \u05e9\u05de\u05d9\u05d4 \u05e8\u05d1\u05d0 \u05d1\u05e2\u05dc\u05de\u05d0 \u05d3\u05d9 \u05d1\u05e8\u05d0 \u05db\u05e8\u05e2\u05d5\u05ea\u05d9\u05d4',
        'rashi, \u05e8\u05e9"\u05d9, \u05ea\u05d5\u05e1\u05e4\u05d5\u05ea \u05d5\u05e8\u05de\u05d1"\u05dd',
    ]
    for s in sacred_valids:
        r = smart_engine.smart_convert(s, models, fix, 'azerty', explicit=True)
        check('texte biblique/talmudique/rabbinique intact : %s' % ascii(s[:28]),
              not r['changed'] and r['text'] == s,
              '' if not r['changed'] else ascii(r['text']))

    # Talmud bon + FR mal tape en HE
    r = smart_engine.smart_convert(
        '\u05d0\u05de\u05e8 \u05e8\u05d1\u05d0 \u05de\u05d0\u05d9 \u05e7\u05d0 \u05de\u05e9\u05de\u05e2 \u05dc\u05df, \u05e0\u05dd\u05de\u05d7\u05dd\u05d5\u05e8 \u05d0\u05dd\u05d5\u05d0 \u05da\u05e7 \u05e3\u05dd\u05de\u05d2\u05e7',
        models, fix, 'azerty', explicit=True)
    check('Talmud arameen valide + FR-en-HE mal tape',
          r['changed'] and r['text'] == '\u05d0\u05de\u05e8 \u05e8\u05d1\u05d0 \u05de\u05d0\u05d9 \u05e7\u05d0 \u05de\u05e9\u05de\u05e2 \u05dc\u05df, bonjour tout le monde',
          ascii(r['text']))

    # Arameen tape par erreur en AZERTY -> recupere en arameen
    ar_src = paste_watch.convert_for_layout(
        '\u05de\u05d0\u05d9 \u05e7\u05d0 \u05de\u05e9\u05de\u05e2 \u05dc\u05df \u05d3\u05d0\u05de\u05e8 \u05e8\u05d1\u05d0',
        'azerty', 'toFr', fix)
    r = smart_engine.smart_convert(ar_src, models, fix, 'azerty', explicit=True)
    check('Arameen talmudique tape en AZERTY recupere',
          r['changed'] and r['text'] == '\u05de\u05d0\u05d9 \u05e7\u05d0 \u05de\u05e9\u05de\u05e2 \u05dc\u05df \u05d3\u05d0\u05de\u05e8 \u05e8\u05d1\u05d0',
          ascii(r['text']))

    # 5. Textes bien ecrits (y compris bilingues, URL, charabia non-mot) : ZERO faux positif
    valids = [
        'Bonjour tout le monde, comment allez-vous aujourd hui ?',
        'Hello world, how are you doing today?',
        '\u05e9\u05dc\u05d5\u05dd \u05dc\u05db\u05d5\u05dc\u05dd, \u05de\u05d4 \u05e9\u05dc\u05d5\u05de\u05da \u05d4\u05d9\u05d5\u05dd?',
        'Bonjour tout le monde, \u05e9\u05dc\u05d5\u05dd \u05dc\u05db\u05d5\u05dc\u05dd',
        '\u05e9\u05dc\u05d5\u05dd \u05dc\u05db\u05d5\u05dc\u05dd, je suis ravi de vous voir',
        'https://github.com/28-create/convertisseur-clavier',
        'user@example.com',
        'C:\\Users\\Mimran\\Documents\\test.txt',
        'QWERTY AZERTY',
        'sdfgh', 'fghj', 'wxcv', 'zbhrun', 'Mimran',
    ]
    for v in valids:
        r = smart_engine.smart_convert(v, models, fix, 'azerty', explicit=True)
        check('aucune modification sur texte valide : %s' % ascii(v[:30]),
              not r['changed'] and r['text'] == v,
              '' if not r['changed'] else 'change en: %s (%s)' % (ascii(r['text']), r['label']))

    # 6. Avec pack Russe telecharge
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

    # 6b. Precision 100% sur QWERTY->HE et AZERTY->HE (80/80 corpus + cas reels)
    with open(os.path.join(ROOT, 'eval', 'corpus.json'), encoding='utf-8') as f:
        corpus = json.load(f)
    for lay, def_l in (('azerty', 'azerty'), ('qwerty', 'qwerty'),
                       ('azerty', 'qwerty'), ('qwerty', 'azerty')):
        exact_ok = 0
        for he_sent in corpus['he']:
            src = paste_watch.convert_for_layout(he_sent, lay, 'toFr', fix)
            res = smart_engine.smart_convert(src, models, fix, def_l)
            if res['text'] == he_sent:
                exact_ok += 1
        check('corpus HE 100%% %s->he (defaut %s)' % (lay, def_l),
              exact_ok == len(corpus['he']),
              '%d/%d exact' % (exact_ok, len(corpus['he'])))

    # Cas specifiques QW/AZ -> HE : ponctuation, marques, acronymes, geresh, faux-amis, mots courts
    he_edge_cases = [
        # Ponctuation contextuelle QWERTY (':', '?', '2024.')
        ('qwerty', 'qwerty', ',rduo: nv gahbu cao tkuvho?',
         '\u05ea\u05e8\u05d2\u05d5\u05dd: \u05de\u05d4 \u05e2\u05e9\u05d9\u05e0\u05d5 \u05d1\u05e9\u05dd \u05d0\u05dc\u05d5\u05d4\u05d9\u05dd?'),
        ('qwerty', 'qwerty', 'ha kh pdhav c-10:30 cnars c,k tchc/',
         '\u05d9\u05e9 \u05dc\u05d9 \u05e4\u05d2\u05d9\u05e9\u05d4 \u05d1-10:30 \u05d1\u05de\u05e9\u05e8\u05d3 \u05d1\u05ea\u05dc \u05d0\u05d1\u05d9\u05d1.'),
        # Ponctuation contextuelle AZERTY ('M' -> ':', 'a-grave' -> '(', 'c-cedille' -> ')', '?')
        ('azerty', 'azerty', ';rduoM nv quc gqhbu cqo tkuvho?\u00e7!',
         '\u05ea\u05e8\u05d2\u05d5\u05dd: \u05de\u05d4 \u05e9\u05d5\u05d1 \u05e2\u05e9\u05d9\u05e0\u05d5 \u05d1\u05e9\u05dd \u05d0\u05dc\u05d5\u05d4\u05d9\u05dd?).'),
        ('azerty', 'qwerty', 'hq kh pdhqv c)&\u00e0M"\u00e0 cnqrs c;k tchc!',
         '\u05d9\u05e9 \u05dc\u05d9 \u05e4\u05d2\u05d9\u05e9\u05d4 \u05d1-10:30 \u05d1\u05de\u05e9\u05e8\u05d3 \u05d1\u05ea\u05dc \u05d0\u05d1\u05d9\u05d1.'),
        # Prefixes hebreux + marques latines & acronymes
        ('qwerty', 'qwerty', "akuo' tbh na,na c-WhatsApp uc-Google Drive fk huo/",
         '\u05e9\u05dc\u05d5\u05dd, \u05d0\u05e0\u05d9 \u05de\u05e9\u05ea\u05de\u05e9 \u05d1-WhatsApp \u05d5\u05d1-Google Drive \u05db\u05dc \u05d9\u05d5\u05dd.'),
        ('qwerty', 'qwerty', 'cceav ,akj kh t, veuc. PDF knhhk/',
         '\u05d1\u05d1\u05e7\u05e9\u05d4 \u05ea\u05e9\u05dc\u05d7 \u05dc\u05d9 \u05d0\u05ea \u05d4\u05e7\u05d5\u05d1\u05e5 PDF \u05dc\u05de\u05d9\u05d9\u05dc.'),
        # Faux-amis en debut de phrase (guns, do, go, to) + geresh + mots courts
        ('azerty', 'azerty', 'guns crtq hqhc; %cbh ,hui% chruqkho!',
         '\u05e2\u05d5\u05de\u05d3 \u05d1\u05e8\u05d0\u05e9 \u05d9\u05e9\u05d9\u05d1\u05ea "\u05d1\u05e0\u05d9 \u05e6\u05d9\u05d5\u05df" \u05d1\u05d9\u05e8\u05d5\u05e9\u05dc\u05d9\u05dd.'),
        ('qwerty', 'azerty', 'dwui uxyrdwx vdhgu kbhu hure cab, 2024.',
         "\u05d2'\u05d5\u05df \u05d5\u05e1\u05d8\u05e8\u05d2'\u05e1 \u05d4\u05d2\u05d9\u05e2\u05d5 \u05dc\u05e0\u05d9\u05d5 \u05d9\u05d5\u05e8\u05e7 \u05d1\u05e9\u05e0\u05ea 2024."),
        ('qwerty', 'azerty', ',usv rcv', '\u05ea\u05d5\u05d3\u05d4 \u05e8\u05d1\u05d4'),
        ('qwerty', 'azerty', 'thpv t,v', '\u05d0\u05d9\u05e4\u05d4 \u05d0\u05ea\u05d4'),
        ('qwerty', 'qwerty', ',usv', '\u05ea\u05d5\u05d3\u05d4'),
        ('azerty', 'azerty', ';usv', '\u05ea\u05d5\u05d3\u05d4'),
        ('qwerty', 'qwerty', 'cyj', '\u05d1\u05d8\u05d7'),
        ('azerty', 'azerty', 'tuehh', '\u05d0\u05d5\u05e7\u05d9\u05d9'),
    ]
    for _lay, def_l, src, exp_he in he_edge_cases:
        res = smart_engine.smart_convert(src, models, fix, def_l, explicit=False)
        check('QW/AZ->HE cas avance (%s)' % ascii(src[:24]),
              res['changed'] and res['text'] == exp_he,
              'got=%s' % ascii(res['text']))

    # Faux-amis isoles ne doivent JAMAIS declencher de faux positif
    for solo in ('guns', 'car', 'tar', 'cab,', 'nab,', 'go', 'do', 'to', 'tu', 'psy', 'cry', 'PDF', '(Cu),'):
        res = smart_engine.smart_convert(solo, models, fix, 'qwerty', explicit=True)
        check('faux-ami isole protege (%s)' % solo,
              not res['changed'] and res['text'] == solo,
              '' if not res['changed'] else ascii(res['text']))

    # 7. Parite JS <-> Python entre smartConvertJS (convertisseur.html) et smart_engine.py
    if shutil.which('node'):
        m_models = re.search(r'// <models:generated>[\s\S]*?// </models:generated>', html)
        m_he = re.search(r'// <he_score:generated>[\s\S]*?// </he_score:generated>', html)
        m_lex = re.search(r'// <lexicon:generated>[\s\S]*?// </lexicon:generated>', html)
        m_normc = re.search(r'function normalizeChars\(s, alpha\) \{[\s\S]*?\n\}', html)
        m_normf = re.search(r'function normalizeForModel\(s\) \{[\s\S]*?\n\}', html)
        m_sl = re.search(r'function scoreLang\(text, lang\) \{[\s\S]*?\n\}', html)
        m_sr = re.search(r'function scoreReading\(text\) \{[\s\S]*?\n\}', html)
        m_nh = re.search(r'function normalizeHebrew\(s\) \{[\s\S]*?\n\}', html)
        m_sh = re.search(r'function scoreHebrew\(text\) \{[\s\S]*?\n\}', html)
        m_cs = re.search(r'function convertSmart\(text, fullMap, swapCaps, toFrench\) \{[\s\S]*?\n\}', html)
        m_caps = re.search(r'const CAPS_SWAP = [^\n]*;', html)
        m_maps = re.search(r'const MAPS = \{[\s\S]*?\n\};', html)
        m_mw = re.search(r'function mapWith\(text, tbl\) \{[\s\S]*?\n\}', html)
        m_sp = re.search(r'function scorePackJS\(pack, text\) \{[\s\S]*?\n\}', html)
        m_se = re.search(r'// --- Moteur de detection intelligente[\s\S]*?(?=\nfunction renderDiffBar\()', html)
        from gen_maps import parse_js_maps
        tables = parse_js_maps(html)
        parity_cases = [
            ('qkuo', 'azerty'),
            ('akuo', 'qwerty'),
            (',rduo: nv gahbu cao tkuvho?', 'qwerty'),
            (';rduoM nv quc gqhbu cqo tkuvho?\u00e7!', 'azerty'),
            ("akuo' tbh na,na c-WhatsApp uc-Google Drive fk huo/", 'qwerty'),
            ('cceav ,akj kh t, veuc. PDF knhhk/', 'qwerty'),
            ('guns crtq hqhc; %cbh ,hui% chruqkho!', 'azerty'),
            (bad_fr_in_he, 'azerty'),
            ('Bonjour tout le monde, ' + bad_fr_in_he, 'azerty'),
            ('\u05e9\u05dc\u05d5\u05dd \u05dc\u05db\u05d5\u05dc\u05dd, \u05e0\u05dd\u05de\u05d7\u05dd\u05d5\u05e8 \u05d0\u05dd\u05d5\u05d0 \u05da\u05e7 \u05e3\u05dd\u05de\u05d2\u05e7', 'azerty'),
            ('\u05e9\u05dc\u05d5\u05dd \u05dc\u05db\u05d5\u05dc\u05dd, \u05e0\u05dd\u05de\u05d7\u05dd\u05d5\u05e8 \u05d0\u05dd\u05d5\u05d0 \u05da\u05e7 \u05e3\u05dd\u05de\u05d2\u05e7, \u05de\u05d4 \u05e0\u05e9\u05de\u05e2?', 'azerty'),
            ("Je voulais dire qkuo kfuko mais j'ai oubli\u00e9", 'azerty'),
            (user_qw, 'azerty'),
            ('qvec', 'azerty'),
            ('au4il', 'azerty'),
            ('c4est', 'azerty'),
            ('cq vq', 'azerty'),
            ("je t'qime", 'azerty'),
            ('sqlut co;;ent cq vq qvec ton q;i', 'azerty'),
            ('Bonjour tout le monde, comment allez-vous aujourd hui ?', 'azerty'),
            ('https://github.com/28-create/convertisseur-clavier', 'azerty'),
            ('\u05d1\u05e8\u05d0\u05e9\u05d9\u05ea \u05d1\u05e8\u05d0 \u05d0\u05dc\u05d4\u05d9\u05dd \u05d0\u05ea \u05d4\u05e9\u05de\u05d9\u05dd \u05d5\u05d0\u05ea \u05d4\u05d0\u05e8\u05e5', 'azerty'),
            ('\u05ea\u05e0\u05d5 \u05e8\u05d1\u05e0\u05df \u05de\u05d0\u05d9 \u05e7\u05d0 \u05de\u05e9\u05de\u05e2 \u05dc\u05df \u05d3\u05d0\u05de\u05e8 \u05e8\u05d1\u05d0', 'azerty'),
            ('\u05d1\u05e1"\u05d3, \u05e2\u05d9\u05d9\u05df \u05e8\u05e9"\u05d9 \u05d3"\u05d4 \u05d5\u05d4\u05d0 \u05e7\u05de"\u05dc', 'azerty'),
            ('QWERTY AZERTY', 'azerty'),
        ]
        parts = [
            'const %s = %s;' % (n, json.dumps(dict(tables[n]), ensure_ascii=True))
            for n in ('FR_TO_HE', 'HE_TO_FR', 'EN_TO_HE', 'HE_TO_EN', 'QW_TO_AZ', 'AZ_TO_QW')
        ]
        parts += [
            'const installedPacks = {};',
            'const modelCache = {};',
            'const heModelCache = {};',
            'function effLang() { return "fr"; }',
            'function t(k) { return k === "langHe" ? "H\\u00e9breu" : k; }',
            m_caps.group(0), m_maps.group(0), m_cs.group(0),
            m_models.group(0), m_he.group(0), m_lex.group(0),
            m_normc.group(0), m_normf.group(0), m_sl.group(0), m_sr.group(0),
            m_nh.group(0), m_sh.group(0), m_mw.group(0), m_sp.group(0),
            m_se.group(0),
            'const cases = %s;' % json.dumps(parity_cases, ensure_ascii=True),
            'console.log(JSON.stringify(cases.map(([tx, lay]) => {',
            '  const r = smartConvertJS(tx, lay);',
            '  return { changed: r.changed, text: r.text };',
            '})));',
        ]
        with tempfile.NamedTemporaryFile('w', encoding='utf-8', suffix='.js', delete=False) as tf:
            tf.write('\n'.join(parts))
            sp = tf.name
        try:
            proc = subprocess.run(['node', sp], capture_output=True, text=True, encoding='utf-8', timeout=30)
        finally:
            try:
                os.unlink(sp)
            except OSError:
                pass
        if proc.returncode == 0:
            js_res = json.loads(proc.stdout.strip().splitlines()[-1])
            diffs = []
            for (tx, lay), jr in zip(parity_cases, js_res):
                pr = smart_engine.smart_convert(tx, models, fix, lay, explicit=True)
                if pr['changed'] != jr['changed'] or pr['text'] != jr['text']:
                    diffs.append((tx, pr['text'], jr['text']))
            check('parite smartConvertJS <-> smart_engine.py (%d cas)' % len(parity_cases),
                  not diffs, str(diffs[:2]))
        else:
            check('parite smartConvertJS <-> smart_engine.py', False, (proc.stderr or '')[:160])

    ok = all(results)
    print('OK : moteur intelligent (%d verifications)' % len(results) if ok
          else 'ECHEC : voir ci-dessus')
    return 0 if ok else 1


if __name__ == '__main__':
    sys.exit(main())
