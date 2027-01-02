# Journal des modifications

## v2.4.0 - 2 janv. 2027
- **Refonte visuelle moderne et professionnelle unifiée (Cobalt & Slate)** :
  - Nouvelle identité graphique cohérente et sobre (**porcelaine clair / ardoise nocturne sombre + bleu cobalt WCAG AA/AAA**, sans violet) déployée sur **toutes** les interfaces : page web / application desktop (`convertisseur.html`), popup d'extension Chrome/Edge (`extension/popup.*`), politique de confidentialité (`confidentialite.html`), popup & toast Windows (`paste_watch.py`), écran de lancement natif (`win32_splash.py` avec bandeau cobalt et coins arrondis Windows 11 DWM) et PWA (`apps/web/src/styles.css`).
  - En-tête fixe translucide (*glassmorphism* léger), carte double-panneau à élévation subtile au focus, bouton d'inversion animé, indicateur de copie confirmée (passage en vert + icône coche `✓`), placeholder dans la zone résultat vide, boutons `Effacer`/`Copier` désactivés automatiquement lorsque le champ est vide, icône thème dynamique Lune/Soleil (`toggleAttribute('hidden')` compatible `SVGElement`) et texte d'aide contextuel par mode.
- **Correction de 16 bugs d'affichage, responsive mobile, RTL et accessibilité (audit visuel complet)** :
  - **Mobile 390 px (LTR & RTL)** : suppression du débordement horizontal de `+166 px` dans `.bottom-grid` / historique (`min-width: 0; overflow: hidden`), confinement propre de `#smartBadge` avec troncature en ellipse (`inline-block`), ajustement de `.mode-tabs` sans barre de défilement native et sans coupure, et boutons d'en-tête uniformisés en `36×36 px` avec `aria-label` localisés.
  - **Alignement & états** : alignement au pixel près (`52 px`) des deux en-têtes `.pane-head` (fin du décalage de `6 px`), suppression définitive de la bannière `#layoutSuggest` obsolète lors d'un changement de mode ou d'exemple, suppression du décalage fantôme de `#packPills:empty`, blocage du défilement arrière-plan (`body.modal-open`) éliminant la double barre de défilement sur les modales et réglages, icône vectorielle `Tt` nette sans rognage, pastilles `Non installé` sur une seule ligne + unité localisée (`Ko`/`KB`), et boutons `✕` des raccourcis localisés (`data-i18n-aria="clear"`).
  - **RTL hébreu** : séparation en flexbox `.hist-head` avec heure 24 h (fin de la collision bidi `AZERTY07:29 PM`), isolation `<bdi>` sur les exemples et puces de diff, deux-points localisés (`:` en EN/HE, ` :` en FR), bouton `#layoutBtn` fixé `dir="ltr"` (`AZERTY ▾`) et interrupteurs inversés en miroir sous `html[dir="rtl"]`.
  - **Extension Chrome/Edge & page `confidentialite.html`** : popup responsive `100 %`, en-tête aligné, anneau de focus cobalt doux, chevrons CSS purs (zéro URL distante), bouton `Copier` désactivé à vide ; tableaux responsives `.table-wrap` supprimant le débordement mobile de `+179 px` sur `confidentialite.html` + pied de page bilingue FR/EN.

## v2.3.0 - 1er janv. 2027
- **Correction majeure de la sélection automatique multi-lignes (`Pause` / `Ctrl+Alt+Espace`)** :
  - Remontée arrière progressive ligne par ligne (`LShift+Home` puis `LShift+Up` + `LShift+Home` via `expand_backward_lines` / `should_expand_backward`) : lorsqu'un texte mal tapé déborde sur 2, 3 ou plusieurs lignes (retours à la ligne automatiques ou `Entrée`, y compris listes numérotées `1.`/`2.` ou curseur sur une ligne vide après `Entrée`), l'outil remonte automatiquement jusqu'à rencontrer du texte écrit dans le bon clavier (ou le début du champ) et corrige **l'intégralité du passage mal tapé** tout en préservant intact tout ce qui précède.
  - Gère correctement les mots invariants en début de ligne lors des inversions `QWERTY ⇄ AZERTY` (`LE`, `LES`, `DE`, `JE`, `VEUX`…) afin de ne pas interrompre la remontée trop tôt.
- **Conversion `QWERTY → Hébreu` et `AZERTY → Hébreu` portée à 100,0 % hors ligne (80/80 exact)** :
  - Ponctuation contextuelle fidèle (`smart_hebrew_convert_token` + miroir JS) : préservation de `:` (`10:30`, `תרגום:`, `M` AZERTY → `:`), `?` (`אלוהים?`), `.` après chiffre (`2024.`), parenthèses rangée chiffres AZERTY (`à` → `(`, `ç` → `)`, `çù` → `),`), et préfixes hébreux devant marques latines (`c-WhatsApp` → `ב-WhatsApp`, `uc-Google` → `וב-Google`, `v-PDF` → `ה-PDF`).
  - Inférence de disposition au niveau du document (`_infer_doc_layout`), traversée continue des jetons neutres dans Viterbi (`1957`, `2014,`, `2019`), protection des acronymes/symboles (`PDF`, `(Cu),`, `(Ag),`, `Pedetes capensis`), translittérations avec *geresh* (`ג'ון`, `סטרג'ס`), préfixes+nombres (`ב-1979`, `ב-10:30`) et lexique hébreu haute fréquence (`he_common`).
  - Atteint **100,0 % (80/80)** sur le corpus de référence en `AZ→HE` et `QW→HE` (même avec le clavier par défaut inversé), et **99,0 %** en `HE→FR`.
- **Élimination des faux positifs sur fautes d'orthographe naturelles & durcissement sur 25 configurations utilisateurs** :
  - Garde-fou structurel anti-faux-positif sur fautes d'orthographe, argot et abréviations SMS (`beug`/`beugs` ne se convertissent plus en `נקוע`, `jsp`/`jpp`/`brb` ne se convertissent plus en pseudo-hébreu à lettre non-finale) ; normalisation finale `_TO_FINAL` restreinte aux radicaux araméens découpés.
  - Distinction fiable entre vraie sélection multi-lignes finissant par `\r\n` (Word, Chrome, WhatsApp) et copie implicite d'une ligne sans sélection dans les éditeurs de code (`VS Code`, `Cursor`, `Notepad++`).
  - Repli du curseur adapté **RTL/LTR** (`VK_LEFT` en hébreu, `VK_RIGHT` en latin) quand rien n'est à convertir, isolation complète du thread de surveillance presse-papiers pendant une conversion directe (`_live_lock`, zéro popup fantôme) et délai de restauration presse-papiers renforcé (`160 ms`) pour Electron/Office.
  - Nouvelle suite automatisée **`test_configs.py`** validant **25 configurations utilisateurs réelles** en CI (Linux + Windows).

## v2.2.0 - 31 déc. 2026
- **Dictionnaire hors ligne complet Français / Hébreu / Araméen / Anglais (`lexicon.bin` + `lexicon.py` + filtres de Bloom JS)** :
  - Plus de **938 000 formes fléchies exactes** embarquées hors ligne (~607 Ko compressés, 0 % de faux positifs) : 351 000 formes françaises (élisions `j'ai`/`qu'il`/`c'est`, accents, traits d'union), 468 000 formes hébraïques, 118 000 formes anglaises et un lexique dédié **araméen, biblique, mishnique, talmudique et rabbinique**.
  - Support natif du **niqqud** et des **ta'amim**, du **maqaf** (`אֶת־הַשָּׁמַיִם`), du *vav* inversif biblique (`ויאמר`, `ויהי`), des préfixes hébreux/araméens (`ו/ה/ב/כ/ל/מ/ש/ד` et combinaisons), des suffixes araméens (`-א`, `-ין`, `-ייא`, `-ותא`, `-יה`, `-יהו`, `-ינן`…) et des **abréviations rabbiniques** (*rashei tevot* : `רש"י`, `רמב"ם`, `קמ"ל`, `ד"ה`, `בס"ד`, `שו"ע`, `וכו'`…).
  - Miroir JS synchrone par filtres de Bloom intégré dans `convertisseur.html` (parité 20/20 vérifiée sous Node.js).
- **Sélection automatique exacte par programmation dynamique de Viterbi (`smart_engine.py` + `convertisseur.html`)** :
  - Isole avec précision uniquement les mots mal tapés sur texte court, moyen, long ou multi-lignes, dans les deux sens (`FR ⇄ HE`, `EN ⇄ HE`, `QWERTY ⇄ AZERTY`), que le passage précédent soit dans la **même langue** ou dans **une autre langue** : `[bon]+[mauvais]`, `[mauvais]+[bon]`, `[bon]+[mauvais]+[bon]` (ex. `שלום לכולם, נםמחםור אםוא ךק ףםמגק` → `שלום לכולם, bonjour tout le monde`, sans toucher à l'hébreu valide).
  - Remplacement intelligent en saisie directe (`Pause` / `Ctrl+Alt+Espace`) : ne corrompt jamais un mot court déjà valide en mode sélection automatique, préserve les retours à la ligne et tous les formats du presse-papiers (images, fichiers, HTML, RTF via `win32_clip_snapshot`).
- **Reconnaissance QWERTY ⇄ AZERTY boostée à 100 % (raccourcis + surveillance `Ctrl+V` + page)** :
  - Détecte désormais les phrases complètes, courtes, partielles ou en MAJUSCULES — y compris l'apostrophe `4` → `'` (`AU4IL` → `QU'IL`, `C4EST` → `C'EST`, `J4QI` → `J'AI`), les apostrophes déjà présentes (`je t'qime` → `je t'aime`, `j'qi` → `j'ai` sans jamais produire `jùai`), les chiffres accentués (`d2j0 tr7s frqn9qis` → `déjà très français`) et les fautes courtes (`qvec`, `cq vq` → `ca va`), tout en préservant les mots valides comme `QWERTY`, `AZERTY` ou `rashi`.
  - Évalué sur le corpus de référence (280 phrases, 6 directions) : **100 %** sur QWERTY→AZERTY et AZERTY→QWERTY, **96–99 %** sur Hébreu ⇄ Latin, **0 faux positif**.
- **Apprentissage automatique du clavier par défaut selon l'utilisation (`record_layout_usage`)** :
  - Mémorise et ajuste automatiquement votre clavier physique par défaut (**AZERTY** ou **QWERTY**) à partir de vos conversions réelles Hébreu ⇄ Latin, **sans jamais l'écraser lorsqu'une inversion classique QWERTY ⇄ AZERTY est détectée**.
- **Durcissement sécurité, confidentialité, Windows, Extension MV3 et CI/CD** :
  - Extension Chrome/Edge migrée vers `activeTab` + `scripting` à la demande (suppression de `<all_urls>` permanent), internationalisation `_locales/{fr,en,he}`, support Shadow DOM + React/Vue et visuels Chrome Web Store générés (`store/assets/`).
  - Pont local `127.0.0.1` durci (validation stricte `Origin` + rejet `Sec-Fetch-Site: cross-site`, `/packs` limité au catalogue SHA-256), crochet clavier `WH_KEYBOARD_LL` non-bloquant, exclusions terminaux et gestionnaires de mots de passe, DPI Awareness V2, journal de diagnostic local (`--diagnostics`) et workflow automatisé de release Windows + SLSA.

## v2.1.0 - 24 déc. 2026
- **Correctif majeur du raccourci de conversion directe (`Ctrl+Alt+Espace` / `Pause`)** :
  - Correction de l'injection clavier Win32 (`SendInput`) : codes matériels `wScan` via `MapVirtualKeyW`, drapeau `KEYEVENTF_EXTENDEDKEY` (`0x0001`) sur `VK_HOME` / `VK_RIGHT`, utilisation explicite de `VK_LSHIFT` et `VK_LCONTROL`, attente étendue et relâchement garanti de `Ctrl`/`Alt`/`Shift`/`Win` après le raccourci, espacement fiable entre événements clavier et délai presse-papiers adapté à Word, Chrome, Edge et Electron (WhatsApp/Discord).
- **Mode « Sélection uniquement » + raccourci dédié (`Ctrl+Alt+S`)** :
  - Possibilité de désactiver la sélection automatique de la ligne en cours (`auto_select`), depuis la fenêtre **Raccourcis** de l'application ou directement depuis le menu de la zone de notification Windows.
  - Nouveau raccourci dédié **Convertir uniquement la sélection** (`Ctrl+Alt+S` par défaut) : convertit uniquement le texte sélectionné à la main sans jamais déplacer le curseur, en conservant les retours à la ligne Word et le presse-papiers d'origine.
- **Raccourcis clavier entièrement personnalisables à chaud** :
  - Nouvelle modale **Raccourcis clavier globaux** avec enregistreur de touches direct (cliquez puis appuyez sur la combinaison souhaitée : `Ctrl`/`Alt`/`Shift`/`Win` + touche, `Pause`, `F1`–`F12`, ou désactivation via `✕`).
  - Synchronisation instantanée à chaud avec le guetteur Windows via un pont local authentifié strictement limité à `127.0.0.1` (`X-Conv-Token`, ré-enregistrement `RegisterHotKey` sans redémarrage et synchronisation des packs de langues téléchargés).
- **Refonte visuelle pro et épurée (`convertisseur.html`)** :
  - Interface clarifiée façon application desktop native (DeepL / Linear) : en-tête minimaliste sur une seule ligne, barre de modes sobre (`Auto (Intelligent)`, `Latin ⇄ Hébreu`, `QWERTY ⇄ AZERTY`), carte éditeur double-panneau unifiée avec bouton d'inversion centré, aperçu concis des segments conservés vs corrigés et pied de page discret.

## v2.0.0 - 24 déc. 2026
- **Raccourci universel de conversion en cours de frappe (`Pause` ou `Ctrl+Alt+Espace`)** :
  - Fonctionne dans n'importe quelle application Windows (Word, Chrome, Edge, WhatsApp, Discord, Bloc-notes, Outlook…) **sans avoir à sélectionner le texte**.
  - Si un passage est déjà sélectionné, convertit la sélection ; sinon, analyse la ligne en cours jusqu'au curseur, ne remplace que ce qui est mal tapé, restaure silencieusement le presse-papiers d'origine et affiche un mini toast flottant sans voler le focus.
  - Protégé contre les champs mots de passe (`ES_PASSWORD`).
- **Moteur de détection intelligente sans sélection (`smart_engine.py` + miroir JS)** :
  - Sépare automatiquement les segments déjà bien écrits des segments mal tapés, y compris dans un texte mixte ou au sein d'un même alphabet (ex. `Bonjour tout le monde, חק ה/ןד נןקמ` → `Bonjour tout le monde, je vais bien`, ou `שלום לכולם, nv qkunl vhuo` → `שלום לכולם, מה שלומך היום`).
  - Reconnaissance automatique du clavier physique **AZERTY / QWERTY**, y compris les fautes de clavier **QWERTY ⇄ AZERTY** en latin pur (ex. `sqlut co;;ent cq vq` → `salut comment ca va`, `zhqt qre you doing` → `what are you doing`), avec préservation des passages bilingues valides, URL et chemins.
  - Également activé sur `Ctrl+Alt+H` (conversion presse-papiers).
- **Langues additionnelles téléchargeables à la demande (`lang-packs/` + `lang_packs.py`)** :
  - Aucune langue optionnelle n'est préinstallée dans l'application ni dans le Setup : 6 packs légers (~3–6 Ko chacun) téléchargeables au clic depuis l'application, le menu de la zone de notification ou la CLI (`--list-langs`, `--install-lang`, `--remove-lang`) : **Russe (JCUKEN)**, **Arabe (101)**, **Grec**, **Ukrainien**, **Allemand (QWERTZ)** et **Espagnol**.
  - Vérification cryptographique **SHA-256** (en Python et en pur JS), stockage local hors ligne, désinstallation en un clic et import de fichier `.json` hors ligne.
- **Refonte complète de l'interface (`convertisseur.html`)** :
  - Nouvelle barre d'application moderne avec sélecteur de modes en pilules (`✦ Intelligent`, `Latin ⇄ Hébreu`, `QWERTY ⇄ AZERTY` + onglets dynamiques des packs installés), bascule thème clair/sombre en un clic et bouton **Langues** avec compteur.
  - Bandeau des raccourcis système, atelier split-view pro avec bouton **Coller**, badge de diagnostic intelligent, barre visuelle de diff (segments conservés vs corrigés) et modale **Boutique de langues**.

## v1.16.1 - 1 déc. 2026
- Ouverture de l'application ×20 à ×500 plus rapide :
  - Si la fenêtre Convertisseur Clavier est déjà ouverte, elle revient au
    premier plan en < 5 ms sans lancer de nouveau processus.
  - Ouverture directe en mode fenêtre d'application Edge/Chrome
    (`--app=file:///...`, ~150–300 ms au lieu de 5–11 s de `.NET CLR` +
    `pywebview`), avec support du fragment `#text=` pour précharger les
    fichiers jusqu'à 8 Ko et repli automatique `pywebview` (URI `file:///`
    corrigée dans `LoadingFlow`).
  - Chemins rapides CLI dans `app.py` sans importer `argparse`.
- Conversion presse-papiers instantanée :
  - Raccourcis globaux `Ctrl+Alt+H` (conversion presse-papiers en ~2–5 ms au
    lieu de 2,5–8,5 s) et `Ctrl+Alt+K` (ouverture rapide) enregistrés en
    mémoire via `RegisterHotKey` dans le guetteur résident (zéro délai `.lnk`,
    zéro spawn de processus).
- Surveillance `Ctrl+V` accélérée :
  - Scoring des trigrammes ×15 plus rapide (index pré-calculés + boucle
    déroulée : `detect_text` ×100 en 13,7 ms au lieu de 215,3 ms).
  - Popup pré-chauffée une seule fois au démarrage et réutilisée
    (`withdraw`/`deiconify`, logo PNG mis en cache), boucle `poll()` ramenée à
    10–20 ms et pauses inutiles supprimées avant le collage.
- Build PyInstaller allégé (`--optimize 2`, `--specpath build` et exclusion de
  19 modules stdlib inutilisés).

## v1.16.0 - 26 nov. 2026
- Moteur de conversion : passage en balayage linéaire unique (`\S+`, zéro
  backtracking) pour éliminer les gels `O(N²)` sur les longs blocs sans espace,
  correction du double-swap AZERTY+hébreu (`Qצ` → `A,`, `Aת` → `Q;`, `Wץ` → `Z:`)
  et prise en compte des minuscules accentuées (`Aé` préservé).
- Guetteur `Ctrl+V` et couche Win32 :
  - Fin du polling presse-papiers toutes les 500 ms et de la spin-loop CPU.
  - Exclusion des formats presse-papiers de gestionnaires de mots de passe
    (`ExcludeClipboardContentFromMonitorProcessing`, `CanIncludeInClipboardHistory`,
    `Clipboard Viewer Ignore`) et des champs `ES_PASSWORD`.
  - Protection anti-blocage clavier global en cas d'exception dans `poll()`,
    déport des actions bloquantes hors du thread du hook, attente du relâchement
    des modificateurs avant `Ctrl+V`, et attente réelle de fin de processus dans
    `--paste-stop`.
  - Détection des phrases françaises/anglaises capitalisées tapées en clavier
    hébreu Windows (`Bםמחםור` → `Bonjour`, `Hקךךם 'םרךג` → `Hello world`),
    et préservation des mots étrangers (`iOS`, `macOS`) au changement de clavier
    dans la popup.
  - Écran de lancement (`win32_splash.py`) : dispatcher `WNDPROC` de durée de
    vie module (fin de l'Use-After-Free) et libération GDI systématique
    (`DeleteObject`) ; presse-papiers borné via `GlobalSize` et allocation avant
    `EmptyClipboard()`.
- Application Windows (`app.py`) : fermeture du splash avant les boîtes
  d'erreur, garde taille max avant préchargement, écriture atomique pour
  `--convert-file`, support UTF-16 BOM et correction du décodage `cp1252` sur
  les textes français courts accentués (`été`, `à côté`, `âgé`).
- Page web (`convertisseur.html`) : bouton **Convertir** lorsque la conversion
  en direct est désactivée, durcissement contre un `localStorage` corrompu,
  `Flèche Bas` respectant la navigation/sélection multiligne, restauration du
  focus dans le repli copie, nettoyage de `?text=` dans l'URL et seuil absolu
  sur la suggestion de lecture.
- Extension navigateur : propagation de `frameId` dans les iframes, forçage
  `mode: 'hebrew'` sur « Convertir en hébreu / en latin », correction de
  l'auto-empoisonnement `lastEditable`, toast en Shadow DOM fermé et tronqué,
  respect de `readOnly`/`disabled`, et contraste WCAG AA renforcé dans le popup.
- Installeurs, scripts et CI : `-LiteralPath` et création littérale des clés
  registre dans `installer.ps1`/`desinstaller.ps1`, commandes Explorer durcies
  (`-- "%1"`, `--convert-file="%1"`), `CloseApplications=force` et
  `skipifdoesntexist` dans `installer.iss`, durcissement de
  `fix-presse-papiers.bat` et `release.py`, actions GitHub épinglées par SHA.

## v1.15.1 - 9 nov. 2026
- Robustesse de la suggestion de lecture : un modèle base64 corrompu ne fait
  plus planter la page (score nul, aucune suggestion), les textes de plus de
  10 000 caractères ne sont plus évalués (coût du scoring borné), et l'aperçu
  reste inséré en texte brut, sans HTML.
- Normalisation factorisée entre latin et hébreu : une seule fonction applique
  le remplacement des caractères hors alphabet et la fusion des espaces, sans
  changer les scores.
- Seuils de suggestion documentés (marges, plancher de 6 lettres, veto hébreu)
  et couverture de test renforcée : base64 corrompu, texte trop long et
  aperçu sans HTML.

## v1.15.0 - 9 nov. 2026
- Suggestion de lecture (hébreu → latin) : un veto compare désormais la
  lecture latine au score du texte hébreu source sous un petit modèle hébreu
  (bigrammes, 1,2 Ko). Les textes déjà hébreux ne sont plus proposés :
  aucune fausse suggestion sur le Tanakh (vocalisé ou non), le Talmud,
  l'aggada, la Mishna, le Rambam et Rachi, contre 15 à 80 % auparavant.
- Le plancher de suggestion passe de 11 à 6 lettres hébraïques : les phrases
  courtes sont couvertes (17/30 en français et 17/30 en anglais, contre 4/30
  et 6/30), toujours sans faux positif.
- Modèle français corrigé : la source `pg2600` (*War and Peace*, en anglais)
  servait de corpus français. Remplacée par *Le Comte de Monte-Cristo* et
  *Du côté de chez Swann* ; la marge médiane française passe de 0,87 à 0,98.
- Ouverture instantanée : une page de chargement locale s'affiche tout de
  suite pendant l'initialisation de WebView2, puis l'interface réelle prend
  le relais (séquence robuste, page intermédiaire ignorée).
- Le champ de texte reçoit le focus automatiquement à l'ouverture.
- Nouveau bouton **Clavier** dans la barre d'outils pour changer de clavier
  physique (AZERTY / QWERTY) sans passer par les réglages.

## v1.14.1 - 4 nov. 2026
- Démarrage de l'application nettement plus rapide : le Setup installe la
  version en dossier (PyInstaller `--onedir`) au lieu d'un exécutable
  auto-extractible. Plus rien n'est décompressé dans `%TEMP%` à chaque
  lancement (environ 2 s de gagnées, et plus de premier démarrage bloqué
  par l'antivirus). Le `.exe` portable, lui, reste disponible.
- Un petit écran de lancement s'affiche immédiatement pendant que la fenêtre
  WebView2 se prépare, puis laisse place à la fenêtre réelle.
- « Convertir et coller » ne rapetisse plus la fenêtre cible : le guetteur ne
  restaure une fenêtre que si elle est minimisée, au lieu de la restaurer à
  chaque collage.

## v1.14.0 - 3 nov. 2026
- Détection `Ctrl+V` : les artefacts de ponctuation des tables (par exemple
  `:` rendu en lettre finale `ף`) ne bloquent plus une lecture correcte. Deux
  lettres finales de suite sont ignorées et le poids d'un sofit isolé est
  réduit, sans retirer la surveillance des sofits au milieu d'un mot.
- Corpus de référence : la détection correcte latin → hébreu passe de 93,8 %
  à 97,5 % (AZERTY) et 98,8 % (QWERTY), avec 0 faux positif et 0 KEEPS.

## v1.13.0 - 22 oct. 2026
- Détection des dispositions beaucoup plus fiable : modèles de **trigrammes**
  (au lieu de bigrammes) pour le français, l'anglais et l'hébreu, avec un
  corpus hébreu élargi (Torah et Talmud, domaine public).
- Moins de refus à tort : les pénalités de disposition trop sévères sont
  retirées ; les symboles naturels (`%`, `&`, `+`, `_`, `*`), les guillemets
  et les mots étrangers intégrés (`iOS`, `macOS`, `Berklee`) ne bloquent plus
  une proposition justifiée.
- Les lettres finales hébraïques (sofit) restent surveillées : une conversion
  qui en produit au milieu d'un mot n'est pas proposée.
- Résultats mesurés sur un corpus de 280 textes : la détection correcte passe
  de 56 à 94 % (français → hébreu), de 63 à 94 % (anglais → hébreu), de 65 à
  100 % (hébreu → français) et de 92 à 100 % (hébreu → anglais), sans aucun
  faux positif.
- Tests : nouveau harnais `test_ngrams.py` et cas de non-régression ajoutés
  à `test_paste.py` (mots étrangers, symboles, guillemets hébreux, sofits).

## v1.12.5 - 21 oct. 2026
- Interface principale modernisée : en-tête compact, espace de travail en
  deux panneaux (saisie / résultat), palette indigo-violet, cartes historique
  et exemples, et réglages en tiroir avec sélecteurs et interrupteurs.
- Fenêtre de proposition `Ctrl+V` harmonisée avec la page : mêmes couleurs,
  aperçu avec barre d'accent, boutons et espacements revus, coins arrondis
  fiabilisés (DWM Windows 11 + découpe GDI) et logo net.
- Comportement inchangé : conversion locale, thèmes clair/sombre, RTL,
  traductions fr/en/he et choix explicite avant chaque collage.
- Tests : contrôles de contraste, de structure et de rendu des deux fenêtres.

## v1.12.4 - 20 oct. 2026
- Fenêtre de proposition avant `Ctrl+V` : thème clair haute lisibilité
  (fond blanc, texte presque noir, accents bleu foncé), avec des contrastes
  WCAG AA vérifiés par les tests.
- Coins arrondis au niveau de la fenêtre et vrai logo de l'application
  (icône 128 px) à la place du badge dessiné, pour un rendu net.
- Boutons et menu avec anneaux de focus visibles, tailles de texte
  légèrement augmentées pour l'accessibilité.

## v1.12.3 - 20 oct. 2026
- Surveillance avant `Ctrl+V` : fenêtre de proposition agrandie et
  redessinée (aperçu, badge, boutons et aide clavier plus lisibles).
- La fenêtre ne se ferme plus toute seule après 12 secondes : elle reste
  ouverte jusqu'à un choix ou un clic ailleurs.
- Un clic ailleurs la ferme sans rien coller ; si aucun choix n'a été fait,
  la proposition réapparaît au `Ctrl+V` suivant. `Annuler`/`Échap` la
  consomme pour le presse-papiers courant.
- Test de la surveillance : état de la proposition après clic ailleurs ou
  annulation, et absence de minuterie de fermeture.

## v1.12.2 — 19 oct. 2026
- Installateur : logo haute résolution (rendu 1024 px de `logo.svg`) pour
  l'assistant, le Setup et le désinstalleur ; `app.ico` est régénérée à
  partir du même logo vectoriel.
- Installateur : les cases **menu clic droit** et **surveillance du
  presse-papiers** sont cochées par défaut à chaque installation.
- Installateur : ajout de l'**hébreu** aux langues (français, anglais,
  hébreu), avec traduction des tâches, raccourcis, commentaires et entrées
  du menu clic droit.

## v1.12.1 — 19 oct. 2026
- Installateur : le Setup, le désinstalleur et l'assistant utilisent
  maintenant le logo **Aא** de l'application (`SetupIconFile`,
  `UninstallDisplayIcon`, `WizardSmallImageFile`).
- `build_setup.py --check` vérifie la présence des logos et leur présence
  dans `installer.iss`.

## v1.12.0 — 19 oct. 2026
- Page : icône **Réglages** redessinée en engrenage à 6 dents, plus lisible en
  petit.
- Fenêtre de proposition `Ctrl+V` affinée : la disposition détectée est un
  petit menu **AZERTY ▾** qui permet de choisir manuellement AZERTY/QWERTY ;
  l'aperçu et le collage suivent immédiatement le choix.
- Le même menu propose **« Défaut si ambigu : AZERTY / QWERTY »** : quand les
  deux dispositions restent plausibles sur un texte court, le guetteur utilise
  ce choix par défaut. Le réglage est mémorisé localement et se change aussi
  depuis le menu de l'icône de notification.
- Détection des dispositions améliorée : une sortie qui laisse des lettres de
  l'écriture source ou des symboles de code (`/`, `\`, etc.) est pénalisée,
  pour éviter de choisir une disposition manifestement fausse.
- Tests : disposition par défaut, conversion imposée, lecture/écriture des
  réglages et présence des contrôles dans la fenêtre.

## v1.11.0 — 19 oct. 2026
- Nouvelle **surveillance avant `Ctrl+V`** (Windows, 100 % local) : quand le
  texte copié se lit nettement mieux avec l'autre clavier, une fenêtre
  propose la conversion avant l'insertion. `Entrée` convertit et colle,
  `Maj+Entrée` colle l'original, `Échap` annule ; fermeture automatique
  après 12 secondes.
- Détection prudente dans les deux sens (latin → hébreu et hébreu → latin),
  AZERTY et QWERTY, avec marge de confiance ; textes courts, mixtes, URL,
  chemins et code ne déclenchent rien.
- Icône dans la zone de notification : suspendre/reprendre, ouvrir
  l'application, quitter ; `--paste-watch` / `--paste-stop` pour le piloter.
- Démarrage automatique avec Windows (valeur `Run` HKCU) dans le Setup et
  `installer.ps1` ; `desinstaller.ps1` et l'UninstallRun arrêtent le guetteur
  avant de supprimer l'exe.
- Modèle de bigrammes hébreu généré depuis un texte Gutenberg du domaine
  public (`python gen_ngrams.py --hebrew`), séparé des modèles latins de la
  page.
- Nouveau `win32_clip.py` (presse-papiers Unicode Win32 partagé) et
  `test_paste.py` (détection, modèle, parité page, démarrage automatique),
  ajouté à la CI. L'exe embarque `app.ico` pour la zone de notification.

## v1.10.0 — 18 oct. 2026
- Nouvelle extension navigateur (Chrome/Edge, Manifest V3) dans `extension/` :
  clic droit sur une sélection → conversion dans le champ actif (input,
  textarea, contenteditable) ou copie du résultat ; raccourci `Ctrl+Maj+H` ;
  popup de conversion avec réglages mémorisés localement.
- Les tables et le cœur de conversion (`convertSmart`, `detectDir`) de
  l'extension sont **générés** depuis `convertisseur.html` par `gen_maps.py` :
  une seule implémentation, aucune dérive possible (vérifié par les tests).
- `gen_version.py` synchronise aussi la version du manifeste de l'extension.
- Nouveau `test_extension.py` (manifeste, icônes, CSP, syntaxe JS, câblage du
  clic droit et conversions), ajouté à la CI et à `test_maps.py`.

## v1.9.1 — 18 oct. 2026
- Correctif menu clic droit : le contenu du fichier est injecté dans la page
  après chargement (`app.preload_js`) — WebView2 refuse une URL
  `file://…?text=…` et affichait une page d'erreur.
- Lecture des fichiers `.txt` : décodage cp1255 (hébreu ANSI Windows) en plus
  d'UTF-8 et cp1252, sans confondre un fichier français accentué.
- Nouveau `test_app.py` (encodages, injection, verbes CLI), ajouté à la CI.
- Exe Windows à jour.

## v1.9.0 — 16 oct. 2026
- Vrai Setup Windows : `Setup_ConvertisseurClavier-X.Y.Z.exe` (Inno Setup,
  sans admin) avec menu Démarrer, `Ctrl+Alt+K`, `Ctrl+Alt+H` et case
  « menu clic droit » (`installer.iss`, `build_setup.py`).
- Menu clic droit de l'Explorateur : ouvrir un fichier (contenu
  pré-chargé), convertir un `.txt` (`--convert-file`), ouvrir depuis un
  dossier ; aussi via `installer.ps1` (désactivable), ménage complet à la
  désinstallation.
- L'exe convertit sans fenêtre ni Python : `--convert-clipboard`
  (texte sélectionné partout : `Ctrl+C`, `Ctrl+Alt+H`, `Ctrl+V` —
  Word, navigateur, recherche Windows, dont le clic droit appartient à
  chaque appli) et `--convert-file`.
- Exe Windows à jour.

## v1.8.1 — 16 oct. 2026
- Suggestion de lecture : touche `↓` dans le champ pour appliquer la lecture
  proposée quand le bandeau est visible (bouton « Afficher cette lecture (↓) »).
- Exe Windows à jour.

## v1.8.0 — 15 oct. 2026
- Suggestion de lecture AZERTY/QWERTY : si un texte hébreu (≥ 11 lettres,
  marge renforcée entre 11 et 14) se lit nettement mieux avec l'autre
  disposition, un bandeau en propose un aperçu (« Afficher cette lecture »),
  jamais appliqué automatiquement.
- Moteur de bigrammes embarqué (fr/en, ~2,4 Ko/langue, 100 % hors-ligne),
  généré par `gen_ngrams.py` (sources Gutenberg vérifiées par SHA-256).
- Exe Windows à jour.

## v1.7.3 — 15 oct. 2026
- Cohérence : badge « converti vers Français/Anglais » (fini « vers AZERTY »).
- Accessibilité Lighthouse 1.0 : repère `<main>`, titres h1→h2 sans saut.
- Mobile <560px : barre centrale et sélecteur en retour à la ligne.

## v1.7.2 — 15 oct. 2026
- Performance : conversion ~6x plus rapide (tables C, court-circuit et
  substitutions sans segmentation), sémantique prouvée identique
  (batterie + 1200 comparaisons fuzz).

## v1.7.1 — 14 oct. 2026
- Parité de détection auto page/script (accents), `.bat` avec message
  guidé si Python absent, CI en Python 3.14, installation documentée.
- Tests : diagnostics CI de l'installeur, noms courts 8.3.

## v1.7.0 — 7 oct. 2026
- Vrai programme installable : menu Démarrer (recherche), touche globale
  `Ctrl+Alt+K`, entrée de désinstallation (`installer.ps1`).
- Exe nommé avec sa version (`build_exe.py`).

## v1.6.0 — 7 oct. 2026
- Historique local des conversions (copies explicites), restauration
  au clic, désactivable.
- Véritable logo « touche bilingue Aא » : marque, favicon, README.
- Exe Windows à jour.

## v1.5.4 — 7 oct. 2026
- Version intégrée à l'exécutable (`gen_version.py` + `version_info.txt`,
  Propriétés > Détails) et exe à jour.

## v1.5.3 — 7 oct. 2026
- Icones SVG dessinées + mini-drapeaux FR/GB/IL (plus d'emoji).
- Exe Windows à jour.

## v1.5.2 — 7 oct. 2026
- Texte mixte : en sens hébreu→français, seuls les segments contenant de
  l'hébreu sont convertis ; le reste est préservé (mots, chiffres,
  ponctuation, `M`). Capitales Q/A/W/Z traitées (AZERTY).

## v1.5.1 — 6 oct. 2026
- « Latin » remplacé par « Français » / « Anglais » selon le clavier,
  dans les 3 langues (page, script, docs).

## v1.5.0 — 6 oct. 2026
- Application Windows `ConvertisseurClavier.exe` : la page dans une
  fenêtre native (`app.py`, PyInstaller, runtime WebView2 requis).

## v1.4.2 — 6 oct. 2026
- Bouton Copier déplacé après la zone de résultat.
- Pages : `index.html` de redirection + lien démo dans le README.

## v1.4.1 — 6 oct. 2026
- Contraste AA en thème sombre : texte sombre sur boutons primaires et
  marque (mesuré 2,98 → ≥ 6), test de contraste intégré à `test_page.py`.
- CI GitHub Actions (Ubuntu + Windows), release GitHub, déploiement Pages.

## v1.4.0 — 6 oct. 2026
- Mode QWERTY ⇄ AZERTY : choix du mode dans les réglages, mini-sélecteur
  de sens dans la page, exemples adaptés, ⇄ bascule le sens
  (tables exactement inverses, prouvé par test).
- Pro : favicon, métas traduits + theme-color synchronisé, copie
  infaillible (repli execCommand), version affichée v1.4.0.
- Page épurée : boutons de sens manuel supprimés, 100 % automatique.
- En-tête centré, refonte visuelle (marque, cartes, puces, pied de page).
- RTL hébreu cohérent : paires en LTR, tooltips traduits, isolates bidi,
  panneau réglages ouvrable (fix spécificité CSS).
- Langue d'interface auto (navigateur) par défaut, réglable.
- Accessibilité : focus trap, fieldset/legend, titre traduit, noscript.
- Quotidien : script presse-papiers + `.bat` + installeur de raccourci
  global (`Ctrl+Alt+H`), message console ASCII sur Windows.
- Qualité : source de vérité unique (HTML), `gen_maps.py`,
  `test_maps.py`, `test_page.py`, README, repo git tagué.
