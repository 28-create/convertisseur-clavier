# -*- coding: utf-8 -*-
"""Tests des packs de langues telechargeables (lang-packs/ et lang_packs.py).

Usage : python test_lang_packs.py   (exit 0 = OK, exit 1 = echec)
"""
import hashlib
import json
import os
import sys
import tempfile

import lang_packs

ROOT = os.path.dirname(os.path.abspath(__file__))
results = []


def check(name, cond, detail=''):
    results.append(bool(cond))
    print('%s %s %s' % ('PASS' if cond else 'FAIL', name,
                        str(detail).encode('ascii', 'backslashreplace').decode('ascii')))


def main():
    cat_path = os.path.join(ROOT, 'lang-packs', 'catalog.json')
    check('catalog.json present', os.path.isfile(cat_path))
    with open(cat_path, encoding='utf-8') as f:
        cat = json.load(f)
    packs = cat.get('packs') or []
    check('6 packs dans le catalogue', len(packs) == 6, '%d' % len(packs))

    # Synchronisation exacte entre lang-packs/catalog.json et lang_packs.CATALOG
    cat_ids = [p['id'] for p in packs]
    mod_ids = [p['id'] for p in lang_packs.CATALOG]
    check('catalogue Python aligne sur catalog.json', cat_ids == mod_ids,
          '%s vs %s' % (cat_ids, mod_ids))

    for entry in packs:
        pid = entry['id']
        mod_entry = lang_packs.CATALOG_BY_ID.get(pid)
        pfile = os.path.join(ROOT, 'lang-packs', pid + '.json')
        check('fichier %s.json present' % pid, os.path.isfile(pfile))
        with open(pfile, 'rb') as f:
            raw = f.read()
        sha = hashlib.sha256(raw).hexdigest()
        check('SHA-256 %s exact (catalog + module)' % pid,
              sha == entry['sha256'] and mod_entry and sha == mod_entry['sha256']
              and len(raw) == entry['size'] == mod_entry['size'],
              sha[:12])
        pack = lang_packs.validate_pack(raw, expected_sha256=sha)
        check('validation pack %s' % pid,
              pack['id'] == pid and len(pack['model']['table']) > 100)

    # Aucun pack embarque dans lang_packs.py lui-meme (uniquement metadonnees)
    with open(os.path.join(ROOT, 'lang_packs.py'), encoding='utf-8') as f:
        mod_src = f.read()
    check('aucune table ni modele embarque dans lang_packs.py',
          'qwToLang' in mod_src and 'ghbdtn' not in mod_src
          and '\u0439' not in mod_src and '\u0636' not in mod_src)

    # Cycle complet installation locale / chargement / scoring / conversion / suppression
    with tempfile.TemporaryDirectory() as tmp:
        check('dossier vide au depart', lang_packs.list_installed(tmp) == [])
        ru_file = os.path.join(ROOT, 'lang-packs', 'ru.json')
        p = lang_packs.install_from_file(ru_file, folder=tmp)
        check('installation pack ru', p['id'] == 'ru' and lang_packs.list_installed(tmp) == ['ru'])
        loaded = lang_packs.load_all_installed(tmp)
        check('chargement pack ru', 'ru' in loaded)

        # Conversion QWERTY -> Russe ("ghbdtn" -> "привет")
        conv = lang_packs.convert_with_pack('ghbdtn rfr ltkf', loaded['ru'], 'toLang', 'qwerty')
        check('conversion QWERTY -> RU', conv == '\u043f\u0440\u0438\u0432\u0435\u0442 \u043a\u0430\u043a \u0434\u0435\u043b\u0430', ascii(conv))

        # Scoring : vrai russe >> charabia cyrillique
        s_good = lang_packs.score_pack_text(loaded['ru'], '\u043f\u0440\u0438\u0432\u0435\u0442 \u043a\u0430\u043a \u0434\u0435\u043b\u0430')
        s_bad = lang_packs.score_pack_text(loaded['ru'], '\u0449\u044a\u044d\u044e\u0436\u0449\u044a\u044d\u044e')
        check('scoring RU distingue vrai russe', s_good is not None and s_bad is not None and s_good > s_bad + 1.0,
              'good=%.2f bad=%.2f' % (s_good or -99, s_bad or -99))

        # Rejet SHA-256 corrompu
        bad_sha_ok = False
        try:
            lang_packs.install_from_bytes(b'{"id":"ru"}', expected_sha256='0' * 64, folder=tmp)
        except ValueError:
            bad_sha_ok = True
        check('rejet SHA-256 invalide', bad_sha_ok)

        # Rejet URL non HTTPS
        bad_url_ok = False
        try:
            lang_packs.download_pack('ru', folder=tmp, urls=['http://example.com/ru.json'])
        except ValueError:
            bad_url_ok = True
        check('rejet URL HTTP non chiffree', bad_url_ok)

        # Rejet scriptRegex ReDoS / non autorise
        redos_ok = False
        try:
            with open(ru_file, 'rb') as f:
                evil = json.loads(f.read().decode('utf-8'))
            evil['id'] = 'xx'
            evil['scriptRegex'] = '(a+)+$'
            lang_packs.validate_pack(json.dumps(evil).encode('utf-8'))
        except ValueError:
            redos_ok = True
        check('rejet scriptRegex ReDoS', redos_ok)

        # Rejet d un pack altere sur disque (SHA-256 verifie au chargement)
        ru_dest = lang_packs.pack_path('ru', folder=tmp)
        with open(ru_dest, 'ab') as f:
            f.write(b' ')
        check('rejet pack altere sur disque au chargement',
              lang_packs.load_pack('ru', folder=tmp) is None)

        # Suppression
        check('suppression pack ru', lang_packs.remove_pack('ru', folder=tmp)
              and lang_packs.list_installed(tmp) == [])

        # Scoring DE et ES accentues
        de_p = lang_packs.install_from_file(os.path.join(ROOT, 'lang-packs', 'de.json'), folder=tmp)
        es_p = lang_packs.install_from_file(os.path.join(ROOT, 'lang-packs', 'es.json'), folder=tmp)
        s_de = lang_packs.score_pack_text(de_p, 'sch\u00f6n f\u00fcr die stra\u00dfe')
        s_es = lang_packs.score_pack_text(es_p, 'ma\u00f1ana espa\u00f1ol tambi\u00e9n')
        check('scoring DE/ES avec diacritiques',
              s_de is not None and s_de > -3.5 and s_es is not None and s_es > -3.5,
              'de=%.2f es=%.2f' % (s_de or -99, s_es or -99))

    ok = all(results)
    print('OK : packs de langues (%d verifications)' % len(results) if ok
          else 'ECHEC : voir ci-dessus')
    return 0 if ok else 1


if __name__ == '__main__':
    sys.exit(main())
