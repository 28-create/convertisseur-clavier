# Politique de confidentialité — Convertisseur Clavier

Dernière mise à jour : 26 décembre 2026

Version en ligne : <https://28-create.github.io/convertisseur-clavier/confidentialite.html>

Cette politique couvre les quatre façons d'utiliser le Convertisseur Clavier :

| Support | Fichier / paquet |
|---|---|
| Page web | `convertisseur.html` (et le site GitHub Pages) |
| Application web (PWA) | `apps/web/` |
| Application Windows | `ConvertisseurClavier-X.Y.Z.exe`, `Setup_ConvertisseurClavier-X.Y.Z.exe` |
| Extension navigateur | dossier `extension/` (Chrome / Edge) |

## En une phrase

Vos textes ne quittent jamais votre appareil : ni serveur de traitement, ni compte, ni statistique, ni publicité, ni traceur. Les seules requêtes réseau possibles sont les téléchargements **explicitement déclenchés par vous** pour installer un pack de langue optionnel depuis GitHub (vérifié par SHA-256).

## Données collectées

**Aucune.** Le Convertisseur Clavier ne collecte, ne transmet, ne vend et ne partage aucune donnée personnelle. Il ne demande ni compte, ni adresse e-mail, ni identifiant.

## Ce qui est traité, et où

- **Conversions 100 % locales** : toutes les conversions sont calculées sur votre machine (dans la page, dans l'application ou dans l'extension) à partir des tables embarquées ou des packs de langues que vous avez choisis d'installer.
- **Presse-papiers** : lu et écrit sur une action explicite de votre part (`Ctrl+Alt+H`, `Pause`, `Ctrl+Alt+Espace`, `Ctrl+Alt+S` dans l'application Windows, ou le menu clic droit / `Ctrl+Maj+H` dans l'extension).
- **Saisie directe (`Pause` / `Ctrl+Alt+Espace` / `Ctrl+Alt+S`)** : l'application Windows copie temporairement la sélection (ou la ligne courante en mode sélection automatique), calcule la conversion **localement**, colle le résultat, puis restaure votre presse-papiers d'origine (y compris les formats non-texte). Les terminaux et gestionnaires de mots de passe connus sont exclus par défaut.
- **Surveillance avant `Ctrl+V`** (option du Setup) : le guetteur lit le texte du presse-papiers **localement**, au moment où il change et lorsque vous appuyez sur `Ctrl+V`, uniquement pour calculer une proposition de conversion. Les contenus marqués confidentiels par les gestionnaires de mots de passe sont ignorés. Rien n'est journalisé ni envoyé ; le presse-papiers n'est réécrit que si vous choisissez « Convertir et coller ».
- **Pont local Windows (`127.0.0.1`)** : lorsque le guetteur tourne, il expose un pont HTTP **strictement local** (`127.0.0.1`, port éphémère, jeton aléatoire de session dans `bridge.json`) utilisé uniquement pour synchroniser vos réglages de raccourcis et packs de langues entre la fenêtre de l'application et le guetteur. Aucun trafic ne quitte la machine.
- **Packs de langues optionnels (HTTPS sur demande)** : si vous cliquez sur « Télécharger » pour un pack optionnel (russe, arabe, grec, ukrainien, allemand, espagnol), l'application ou la page télécharge un fichier JSON statique depuis GitHub Pages (`28-create.github.io`) ou GitHub Raw (`raw.githubusercontent.com`), vérifie son empreinte **SHA-256** épinglée, puis le stocke localement pour un usage hors ligne. Aucun texte saisi n'est envoyé lors de ce téléchargement.
- **Journal de diagnostic local** : l'application Windows peut enregistrer des événements techniques locaux (démarrage, enregistrement des raccourcis, erreurs système) dans `%LOCALAPPDATA%\ConvertisseurClavier\diagnostics.log` sans **jamais** y écrire de texte converti ni de contenu du presse-papiers.

## Ce qui est stocké sur votre appareil

| Support | Stockage local |
|---|---|
| Page web / PWA | réglages, historique de session, préférences de raccourcis et packs installés (`localStorage`) |
| Extension | réglages de mode et de clavier (`chrome.storage.local`) |
| Application Windows | réglages (`%LOCALAPPDATA%\ConvertisseurClavier\paste_watch.json`), jeton de session temporaire (`bridge.json`), packs installés (`lang-packs\*.json`) et journal technique (`diagnostics.log`) |

Ces données ne quittent pas votre machine. Vous les effacez en vidant les données du site, en désinstallant l'extension, ou en désinstallant l'application Windows (qui propose le nettoyage de `%LOCALAPPDATA%\ConvertisseurClavier`).

## Permissions de l'extension

| Permission | Pourquoi |
|---|---|
| `activeTab` | accéder uniquement à l'onglet actif, et **seulement** au moment où vous cliquez sur le menu clic droit ou appuyez sur `Ctrl+Maj+H` (aucun accès permanent `<all_urls>`) |
| `scripting` | injecter à la demande le script local de conversion dans l'onglet actif lors de votre action explicite |
| `contextMenus` | ajouter les entrées « Convertir la sélection », « Convertir en hébreu » et « Convertir en latin » au clic droit |
| `clipboardWrite` | copier le résultat quand le texte n'est pas dans un champ modifiable (ou dans un éditeur sur canvas) |
| `storage` | mémoriser vos réglages (mode, clavier) en local |

L'extension ne contient **aucun code distant**, ne demande **aucune permission permanente sur les sites** (`<all_urls>`), et n'émet **aucune requête réseau**.

## Hébergement et tiers

La page web et les packs de langues statiques sont hébergés par **GitHub** (GitHub Pages / GitHub Raw). Comme tout hébergeur, GitHub peut journaliser techniquement les requêtes HTTP (adresse IP, agent utilisateur) pour fournir et protéger le service ; nous n'avons pas accès à ces journaux et n'en tirons aucune statistique. Voir la [politique de confidentialité de GitHub](https://docs.github.com/fr/site-policy/privacy-policies/github-privacy-statement). Aucun autre tiers n'intervient : pas de régie publicitaire, pas d'outil de mesure d'audience, pas de police d'écriture distante.

## Vos droits (RGPD)

Aucune donnée personnelle n'étant collectée ni centralisée par l'éditeur, il n'y a rien à consulter, corriger, exporter ou supprimer côté serveur. Pour toute question, ouvrez une *issue* sur le dépôt.

## Modifications

Toute évolution de cette politique sera publiée dans ce fichier et sur la page `confidentialite.html`, avec la date de mise à jour ci-dessus.

---

## Privacy policy (English)

Last updated: 26 December 2026

The Convertisseur Clavier (web page, PWA, Windows application, browser extension) collects **no personal data at all**. All text conversions run locally on your device; your text never leaves your machine. There is no processing server, no account, no analytics, no advertising and no tracker.

- **Clipboard & direct typing**: read and written only when you explicitly trigger a conversion (`Ctrl+Alt+H`, `Pause`, `Ctrl+Alt+Space`, `Ctrl+Alt+S` in the Windows app, or the extension's right-click menu / `Ctrl+Shift+H`). Direct typing temporarily captures the current selection (or line), converts it locally, pastes the result, and restores the original clipboard (including non-text formats). Terminals and password managers are excluded by default.
- **Optional Ctrl+V watcher**: if enabled, reads the clipboard locally when it changes and when you press `Ctrl+V`, strictly to compute a conversion proposal. Concealed/password-manager clipboard formats are skipped. Nothing is logged or sent; the clipboard is rewritten only if you choose "Convert and paste".
- **Local loopback bridge (`127.0.0.1`)**: while the Windows watcher runs, it binds a local-only HTTP bridge (`127.0.0.1`, random per-session token in `bridge.json`) used exclusively to sync hotkey and language-pack settings between the local app window and the watcher. No traffic leaves the device.
- **Optional language packs (on-demand HTTPS)**: only when you click "Download" for an optional pack (Russian, Arabic, Greek, Ukrainian, German, Spanish), the app fetches a static JSON file from GitHub Pages / GitHub Raw, verifies its pinned **SHA-256** checksum, and stores it locally for offline use. No user text is ever transmitted.
- **Local diagnostic log**: technical lifecycle events (startup, hotkey registration status, errors) may be written locally to `%LOCALAPPDATA%\ConvertisseurClavier\diagnostics.log`. User text and clipboard contents are **never** logged.
- **Stored on your device**: settings, session history and downloaded packs (`localStorage` in the page/PWA, `chrome.storage.local` in the extension, and `%LOCALAPPDATA%\ConvertisseurClavier\` on Windows including `paste_watch.json`, `bridge.json`, `lang-packs\*.json`, and `diagnostics.log`). Clearing site data, uninstalling the extension, or uninstalling the Windows app removes them.
- **Extension permissions**: `activeTab` and `scripting` (on-demand injection into the active tab only when you trigger the right-click menu or `Ctrl+Shift+H` — no permanent `<all_urls>` access), `contextMenus`, `clipboardWrite`, and `storage`. No remote code, no network requests.
- **Hosting**: the web page and optional static language packs are served by GitHub Pages / GitHub Raw, which may keep standard technical HTTP logs; we have no access to them. No other third party is involved.
- **Your rights**: since no personal data is collected or stored by us, there is nothing to access or delete remotely. For any question, open an issue on the repository.

## Contact

<https://github.com/28-create/convertisseur-clavier/issues>
