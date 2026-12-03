# Sprint 71 — tronçon 02 : panneau « Analyse » de l'échiquier (PC) et onglet Miniatures (mobile)

À lire avant : `CLAUDE.md`, `docs/sprint71/00_etat.md`, `docs/sprint71/audit_reponse_concise.md`,
`docs/sprint71/01_reponse_concise.md` (champ `report_text` livré sur la fiche).

## Objectif

Quand l'échiquier ouvre une partie stockée (lien `startapp`, `/stored`, ou PGN déjà en fiche via
`/game`), toute l'analyse se lit dedans : le texte complet du bilan, puis une carte par miniature.
Toucher une carte = lecture directe ; 🎯 = exercice « 2e chance » (sprint 66).

## Fichiers

- `interfaces/board_interface.py` : `stored_game` (l. 234-265).
- `interfaces/board/index.html` : `renderMinis` (l. 1136-1150), `startExercise`, `showSolution`
  (l. 1192-1206), `playLine`, mise en page PC (l. 18-60) et téléphone (`@media (max-width: 700px)`,
  l. 75-127), onglets (`#tabs`, l. 141-148), `#columns` (l. 187-191).

## Comportement attendu

### Serveur

`stored_game` ajoute `"report": fiche.get("report_text") or ""`. Fiche ancienne : `""`.

### Contenu du panneau (commun PC / téléphone)

Un seul rendu, qui remplace la liste neutre de `renderMinis` :

1. Le texte `report` en tête, retours à la ligne conservés (`white-space: pre-line`). Absent :
   rien.
2. Une carte par miniature, dans l'ordre de `game.minis` :
   - en-tête comme aujourd'hui : « Position N — coup X (camp) » (« Conversion » pour
     `kind === "conversion"`) ;
   - la légende `mini.caption` en entier (pre-line) ;
   - une ligne cliquable par suite (`mini.lines`, « label : coups ») → `playLine(mini.ply, sans)` ;
   - un bouton 🎯 → `startExercise(mini)`. La place des 👍 👎 est réservée pour le tronçon 03,
     sans les coder ici.
3. Toucher ou cliquer une carte (hors suites et boutons) → `goTo(mini.ply)` : l'échiquier
   affiche la position, avec les flèches et calques habituels.
4. La carte dont `mini.ply` est la position affichée est surlignée (même style que
   `#moves .current`). Elle se met à jour à chaque navigation.
5. Sans miniatures ni report : « Pas d'analyse pour cette partie. »

L'exercice garde son fonctionnement (consigne, jugement, « Voir la solution », glissement
gauche / droite entre miniatures).

### PC

Le panneau « Analyse » s'affiche à droite de l'échiquier, à la place de `#columns` (coups
sauvegardés), quand une partie stockée est ouverte avec des miniatures ou un report. Sinon
`#columns` revient (nouvelle partie, PGN analysé à la volée). Le panneau a sa propre barre de
défilement (hauteur ≈ fenêtre, comme `.column`) ; l'échiquier reste fixe. `#minis` sous
l'échiquier disparaît sur PC (son contenu est dans le panneau).

### Téléphone

L'onglet « Miniatures » affiche ce même contenu, en colonne. Pas d'autre changement de
disposition.

## Tests (cas nominal)

- `tests/interfaces/test_board_interface.py` : `stored_game` rend `report` = `report_text` de
  la fiche, et `""` sans ce champ.
- La page n'a pas de tests JS : vérification à la main sur la VM, en ouvrant l'échiquier sur une
  fiche qui a des `minis_json` (voir critère de fin).
- `pytest tests/ -q` vert.

## Ne pas faire

- Pas de 👍/👎 (tronçon 03).
- Ne pas toucher à l'analyse live (`#analysis`, `poll`) ni aux colonnes de coups sauvegardés
  hors partie stockée.
- Pas de nouvel appel moteur : tout vient de `/stored`.

## Critère de fin

Tests verts. Sur la VM, serveur de l'échiquier lancé en local, page ouverte en navigateur
(largeur PC puis < 700 px) avec `?tgWebAppStartParam=<hash d'une fiche avec minis_json>` : le
panneau (PC) ou l'onglet Miniatures (étroit) montre les cartes, une carte place l'échiquier, 🎯
lance l'exercice. Noter ce qui a été vérifié dans `00_etat.md` (§REPRISE).
