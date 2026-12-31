# Contribuer à Convertisseur Clavier

Merci pour votre intérêt ! Ce projet fonctionne **sans serveur** et privilégie des scripts autonomes sans dépendances lourdes.

## Source de vérité et génération

`convertisseur.html` est la source de vérité unique des tables de clavier et d'`APP_VERSION`. Ne modifiez jamais à la main les blocs générés :

```sh
python gen_maps.py                 # synchronise fix-presse-papiers.py + extension/js/core.js
python tools/gen_web_core.py       # synchronise apps/web/src/core/generated.ts
python gen_version.py              # synchronise version_info.txt, extension/manifest.json, installer.iss
python gen_lang_packs.py           # regenere lang-packs/*.json et catalog.json
python tools/gen_store_assets.py   # regenere store/assets/*.png
```

## Lancer toutes les vérifications

Depuis la racine du dépôt :

```sh
python test_maps.py
python test_app.py
python test_paste.py
python test_smart.py
python test_lang_packs.py
python test_ngrams.py
python test_extension.py
python test_store.py
python test_web.py
python test_page.py
python build_setup.py --check
python build_extension.py --check
```

Pour la PWA (`apps/web/`) :

```sh
cd apps/web
npm ci
npm run typecheck
npm test
npm run build
```

## Conventions

- **Langue** : documentation, interface et messages de commit en français (sortie console des scripts `.py` / `.ps1` / `.bat` en ASCII pur pour compatibilité cp1252/cp1255).
- **Fins de ligne** : `CRLF` pour `*.ps1` et `*.bat`, `LF` pour tout le reste (`.gitattributes`).
- **i18n** : toute nouvelle chaîne UI doit exister en `fr`, `en` et `he` (avec mêmes placeholders).
- **Vie privée** : aucun traceur, aucune télémétrie, aucun envoi de texte utilisateur ; toute nouveauté affectant le stockage local ou le réseau doit mettre à jour `PRIVACY.md` et `confidentialite.html`.
