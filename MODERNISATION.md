# Modernisation 2026 — architecture et feuille de route

Statut : travail sur la branche `modernisation`. `master` et la version
`1.12.5` restent intacts ; l'application Windows installée n'est pas
modifiée par cette branche.

## 1. Décisions structurantes

| Sujet | Décision |
|---|---|
| Première cible | PWA installable, hors ligne, servie en statique par GitHub Pages. |
| Source de vérité | `convertisseur.html` reste la référence des tables et de la conversion tant que la parité PWA n'est pas prouvée. |
| Synchronisation | Aucune synchronisation au démarrage. L'application reste locale ; une sync E2EE optionnelle sera étudiée plus tard, sans compte obligatoire. |
| Télémétrie | Aucune. Pas de serveur, pas de publicité, pas de traçage. |
| Bureau | L'application Windows actuelle reste la version stable. Tauri sera évalué après la PWA, pas avant. |
| Extension | Le manifeste MV3 et son cœur généré restent en place ; la PWA ne le remplace pas. |
| Design system | Tokens CSS et composants React en M1. Tailwind n'est pas ajouté tant qu'il n'apporte pas un gain mesurable ; il reste une option pour M2. |

## 2. Chaîne de génération

La conversion n'est pas réécrite à la main dans la PWA. Elle est extraite du
HTML source par un générateur, puis vérifiée par des tests de parité.

```text
convertisseur.html (source de vérité)
├── gen_maps.py ──────────────► fix-presse-papiers.py + extension/js/core.js
└── tools/gen_web_core.py ────► apps/web/src/core/generated.ts
                                      │
                                      ├── Vitest : cas connus
                                      └── Vitest : fuzz TS ↔ JS extrait du HTML
```

`tools/gen_web_core.py` extrait les six tables, `CAPS_SWAP`, `convertSmart`
et `detectDir`. Le fichier généré ne doit jamais être édité à la main.
`python test_web.py` vérifie qu'il est à jour ; le test
`apps/web/src/core/parity.test.ts` compare en plus les fonctions générées au
JavaScript réellement présent dans `convertisseur.html` sur 3 000 textes
aléatoires, et compare les tables extraites.

## 3. Contenu de M1

La première tranche fournit une PWA fonctionnelle dans `apps/web/` :

- Vite + React 19 + TypeScript strict ;
- conversion Français/Anglais ⇄ Hébreu et QWERTY ⇄ AZERTY ;
- détection du sens et préservation du texte mixte, via le cœur généré ;
- thème clair, sombre et automatique, mémorisé localement ;
- sélecteur de clavier physique, exemples cliquables, copie, inversion et
  effacement ;
- manifeste PWA, icônes 192/512/maskable, icône Apple, service worker et
  chargement hors ligne ;
- tests Vitest, vérification TypeScript et build de production ;
- contrôles Python `test_web.py` pour le manifeste, les icônes et la
  synchronisation du cœur.

Ce qui n'est **pas** encore dans M1 : historique IndexedDB, panneau de
réglages complet, i18n fr/en/he de la nouvelle interface, synchronisation,
E2E Playwright/axe et déploiement public.

## 4. Limites d'une PWA

Une PWA ne peut pas remplacer les fonctions système suivantes. Elles restent
natives et seront portées par l'application de bureau :

| Fonction | PWA | Application de bureau |
|---|---|---|
| Surveiller `Ctrl+V` dans toutes les applications | Non | Oui, guetteur Win32 |
| Raccourcis globaux (`Ctrl+Alt+H`, etc.) | Non | Oui |
| Menu contextuel de l'Explorateur | Non | Oui, HKCU |
| Fenêtre toujours disponible hors navigateur | Non | Oui |
| Conversion dans le navigateur, hors ligne | Oui | Oui via WebView2 |

Le futur bureau Tauri réutilisera `apps/web/` comme interface, mais le
guetteur et les raccourcis resteront spécifiques à chaque OS. Sur macOS, la
surveillance globale exige l'autorisation Accessibilité et le Mac App Store
est probablement incompatible avec cette fonction ; ce point sera tranché
lors du spike Tauri.

## 5. Feuille de route

### M0 — cadrage (fait)

- Décisions ci-dessus, architecture de génération, invariants de vie privée.
- Aucun changement de la version stable.

### M1 — socle PWA (fait dans cette branche)

- `apps/web/`, cœur généré, tests de parité, manifeste, service worker,
  première page de conversion, thème et responsive.
- Validation en local, y compris avec le serveur coupé après installation
  du service worker.

### M2 — produit PWA

- Déploiement sous `/app/` sans remplacer `convertisseur.html` ni la page
  de confidentialité.
- i18n fr/en/he et RTL hébreu natif, panneau de réglages, historique
  IndexedDB, migration des préférences existantes.
- Design system final, audit WCAG 2.2, navigation clavier complète,
  Playwright + axe.
- Décision sur Tailwind et sur l'opportunité d'une synchronisation E2EE.

### M3 — bureau

- Spike Tauri 2 avec le même frontend, WebView2, hotkeys et guetteur.
- Comparaison MSIX/Tauri avec l'installeur Inno actuel ; conservation de la
  version Windows tant que la parité n'est pas démontrée.
- Étude des stores macOS/Linux, sans promettre une fonctionnalité que la
  plateforme ne permet pas.

## 6. Distribution

- La page publique actuelle (`convertisseur.html`) et son `index.html` de
  redirection ne changent pas pendant M1.
- La PWA sera publiée plus tard à côté, par exemple
  `https://28-create.github.io/convertisseur-clavier/app/`.
- L'extension Chrome/Edge reste un paquet séparé, construit par
  `build_extension.py`.
- Le Setup Windows reste construit par Inno Setup jusqu'à la décision
  Tauri/MSIX.

## 7. Vie privée et sécurité

- Aucun appel réseau au chargement de la PWA : le service worker met en
  cache l'application, les polices sont celles du système.
- Aucun cookie, aucune analytique, aucun identifiant.
- Le texte reste dans le navigateur. M1 utilise `localStorage` pour les
  préférences et le dernier texte ; M2 remplacera l'historique par
  IndexedDB, avec effacement explicite.
- La future sync, si elle existe, sera chiffrée de bout en bout et
  optionnelle. Elle ne fera pas partie du socle « zéro serveur ».

## 8. Commandes

Depuis la racine du dépôt :

```sh
python tools/gen_web_core.py          # régénère apps/web/src/core/generated.ts
python tools/gen_web_core.py --check  # vérifie la synchronisation
python test_web.py                    # contrôles PWA sans npm
python test_maps.py                   # parité HTML/Python/extension
```

Pour la PWA :

```sh
cd apps/web
npm ci
npm run typecheck
npm test
npm run build
npm run preview
```

La CI exécute aussi `npm ci`, le type-check, Vitest et le build dans un job
Node séparé, en plus des suites Python existantes.

## 9. Critères avant remplacement du HTML

La page `convertisseur.html` ne sera retirée ou redirigée qu'après :

1. parité des tables et de `convertSmart`/`detectDir` prouvée par les tests ;
2. parité des réglages et de l'historique ;
3. audit accessibilité et tests E2E sur les parcours principaux ;
4. validation utilisateur sur les trois langues et le RTL ;
5. décision explicite sur la version de bureau et la distribution.
