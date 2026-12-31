# Politique de sécurité — Convertisseur Clavier

## Versions maintenues

Seule la dernière version publiée (`v2.x`) reçoit des correctifs de sécurité.

## Signaler une vulnérabilité

**N'ouvrez pas d'issue publique** pour une faille de sécurité active (injection, contournement CORS du pont local, faille dans l'extension ou l'installeur Windows).

Utilisez plutôt :
- les **GitHub Security Advisories** privées du dépôt : <https://github.com/28-create/convertisseur-clavier/security/advisories/new>

Merci d'inclure :
1. Le composant concerné (`convertisseur.html`, `apps/web/`, `extension/`, `paste_watch.py`, `app.py`, `lang_packs.py`, installeurs).
2. Les étapes de reproduction minimales et la version exacte (`APP_VERSION` ou commit).
3. L'impact estimé et, si possible, un correctif proposé.

Un accusé de réception est visé sous 72 h ouvrées.

## Garanties de sécurité de l'architecture

- **Extension MV3 (`extension/`)** : permissions minimales (`activeTab`, `scripting`, `contextMenus`, `clipboardWrite`, `storage`), aucun accès permanent `<all_urls>`, aucun code distant, aucune requête réseau, zéro `innerHTML`/`eval`.
- **Pont local Windows (`paste_watch.py`)** : écoute exclusivement sur `127.0.0.1` (port éphémère), jeton aléatoire 192 bits par session (`X-Conv-Token`), rejet `Sec-Fetch-Site: cross-site`, CORS restreint au port exact, et installation de packs limitée au catalogue épinglé SHA-256.
- **Packs de langues (`lang_packs.py`)** : téléchargement HTTPS uniquement sur action explicite, empreintes SHA-256 vérifiées à l'installation **et** au chargement disque, validation anti-ReDoS des classes Unicode `scriptRegex`.
- **Presse-papiers & données sensibles (`win32_clip.py`, `paste_watch.py`)** : formats confidentiels des gestionnaires de mots de passe ignorés, terminaux et gestionnaires de mots de passe exclus en saisie directe, aucun texte utilisateur jamais écrit dans `diagnostics.log`.
- **Chaîne de release (`.github/workflows/release.yml`)** : builds reproductibles en CI, empreintes `SHA256SUMS`, attestations SLSA, et prise en charge de la signature Authenticode dès qu'un certificat est configuré dans les secrets du dépôt.
