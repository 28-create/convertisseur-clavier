# Mentions et licences des ressources tierces

Ce projet integre des modeles statistiques (n-grammes) et des lexiques hors ligne compiles a partir de sources libres ou du domaine public :

## Dictionnaires (compiles dans `lexicon.bin` et les filtres de Bloom de `convertisseur.html`)

- **Francais** :
  - `wfrench` (liste de formes flechies francaises, Debian/Ubuntu, licence GPL-2+)
  - `hunspell-fr` / Dicollecte (formes de base francaises, MPL-2.0 / GPL / LGPL)
- **Hebreu** :
  - `hspell` / `hunspell-he` (dictionnaire morphologique hebreu libre, AGPL-3 / GPL, Nadav Har'El & Dan Kenigsberg)
- **Anglais** :
  - `aspell-en` / `hunspell-en-us` (SCOWL, domaine public / BSD / MIT-like)
- **Arameen, biblique, talmudique et rabbinique** :
  - Lexique de formes classiques, abreviations rabbiniques (`ר"ת`) et regles morphologiques rediges pour ce projet (licence MIT).

## Modeles statistiques (n-grammes)

- **Project Gutenberg** (domaine public) : corpus francais, anglais et hebreu epingles par empreinte SHA-256 dans `gen_ngrams.py`.
- **Sefaria Open Data** (CC-BY / domaine public) : Tanakh (Torah) et Talmud Bavli (Berakhot) epingles par empreinte SHA-256 dans `gen_ngrams.py`.
