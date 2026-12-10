# Sprint 80 — tronçon 02 : repère ⏱️ des coups lents sur l'échiquier ARIA

## Objectif
Dans la liste des coups de l'échiquier (`interfaces/board/index.html`, `renderMoves`), chaque coup de Nico de
20 s ou plus porte un repère `⏱️35` ; un clic sur ce repère amène à la position où Nico a réfléchi (avant le coup).
Lire d'abord `audit_coups_lents.md`.

## Données (vérifié au code)
- `interfaces/board_interface.py` `stored_game(fiche, games)` (l. 236) : seule source des parties en fiche, servie
  par `/stored` ET par `/game` quand le PGN est déjà en fiche (`_game`, l. 386-394). Y ajouter la clé
  `slow` : liste de même longueur que les plies, secondes arrondies (int) pour les coups de Nico
  (`fiche["nico_color"]`) à ≥ `_LONG_MIN` s, `null` sinon ; calcul `move_times(plies, fiche.get("time_control"))`
  de `chess_coach/clock.py` (les plies de `plies_json` ont `clock` ; fiches anciennes sans `clock` → tout `null` :
  utiliser `SimpleNamespace(**{"clock": None, **p})` comme `slow_moves` dans clock.py).
- Partie hors fiche (`/game` avec analyse moteur) : pas de `slow` (pas d'horloge exploitée) → aucun repère.

## Front (`interfaces/board/index.html`)
- Objet `game` construit ~l. 1407 (`minis`, `report`, `id` depuis `curve`) et mis à jour ~l. 1426 après `/game` :
  y porter `slow` de la même façon (`(curve && curve.slow) || []`).
- `renderMoves` (~l. 840), boucle `game.sans.forEach((san, i) => …)` : si `game.slow[i]`, afficher juste après
  le coup un repère ` ⏱️35`, élément cliquable **distinct** du span du coup. Deux clics (décision Nico) :
  - clic sur le coup : inchangé, `goTo(i + 1)` (position après le coup) ;
  - clic sur le repère ⏱️ : `goTo(i)` (position **avant** le coup, celle où Nico a réfléchi).
  Rien dans les variantes ni en jeu libre.

## Tests (cas nominal)
- `tests/interfaces/test_board_interface.py` : `stored_game` sur une fiche avec `clock` et `time_control`
  → `slow` a le temps du coup lent de Nico et `None` ailleurs (s'inspirer de `test_stored_game_serves_minis`, l. 365).
- Pas de test JS (aucune infra) : le run live valide l'affichage.

## Hors scope
Légende Telegram (tronçon 01). Pas de nouvelle miniature, pas de changement des `think`. Pas d'écriture mémoire.

## Critère de fin
pytest vert, `00_etat.md` : 02 ✅.
