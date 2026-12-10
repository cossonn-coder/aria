# Sprint 79 — tronçon 02 : coups lents des parties perdues au temps

Lire d'abord : `CLAUDE.md`, `docs/sprint79/00_etat.md`, `docs/sprint79/01_bilan_et_liste.md` (fait).

## Objectif
Sous la liste de `/parties temps`, un bloc qui dit quel genre de coups a coûté du temps à Nico, sur les
parties perdues au temps qui ont une pendule (`%clk`).

## Existant (vérifié)
- `chess_coach/clock.py` (module pur) : `move_times(plies, time_control)` → temps par demi-coup (s) ou None ;
  `_LONG_MIN = 20` ; `_EASY_MARGIN = 100`, `_HARD_MARGIN = 300` (difficulté Maia relative à l'Elo) ;
  `verdict` : `second_gap < 5` = plusieurs coups gardaient l'avantage, `≥ 15` = un seul coup tenait ;
  « un coup simple suffisait » = `second_gap < 5 and loss < 10`.
- Demi-coups de fiche (`plies_json`) : `color`, `phase` (`opening`/`middlegame`/`endgame`), `clock`, `loss`,
  `second_gap`, `difficulty` (Maia, None sur fiches anciennes). Fiche : `elo_nico`, `time_control`.
  `move_times` lit `p.color` / `p.clock` : passer des `SimpleNamespace` (cf. `player_stats._plies`).
- `time_losses_text` (tronçon 01) : emplacement réservé entre la liste et le bilan.

## Comportement attendu
- Fonction pure `slow_moves(games) -> dict` dans `chess_coach/clock.py` : sur les fiches reçues, coups de Nico
  à temps ≥ `_LONG_MIN` ; retourne effectifs et temps moyen par phase, nombre « un seul coup tenait » /
  « plusieurs coups » / sans `second_gap`, nombre « à ta portée » / « difficile » / autre ou inconnu (Maia vs
  `elo_nico`, mêmes marges que `verdict`), nombre « un coup simple suffisait », et nombre de parties avec pendule.
- Bloc dans `time_losses_text`, seulement les fiches perdues au temps de la période :
  ```
  ⏱️ Coups de 20 s ou plus : 41 [17 parties avec pendule sur 35]
  Par phase : ouverture 3 (31 s) · milieu 30 (38 s) · finale 8 (27 s)
  Un seul coup tenait 12 · plusieurs coups 20 · inconnu 9
  Maia : à ta portée 25 · difficile 6 · autre 10
  Un coup simple suffisait : 15 sur 41
  ```
  phase sans coup : segment omis ; aucune partie avec pendule → une ligne
  `⏱️ Pendule absente : colle le PGN avec %clk pour voir les coups lents.` ; parties avec pendule mais aucun
  coup ≥ 20 s → `⏱️ Aucun coup de 20 s ou plus [k parties avec pendule]`.

## Tests (cas nominal)
- `slow_moves` sur une fiche avec pendule (2 coups de Nico ≥ 20 s, un en milieu « simple suffisait », un en
  finale « un seul coup ») + une fiche sans pendule : effectifs attendus.
- `time_losses_text` contient la ligne `⏱️ Coups de 20 s ou plus` quand une fiche a une pendule.

## Hors scope
- Coups de l'adversaire, parties non perdues au temps, modification de `verdict` / `long_thinks`, stockage.

## Critère de fin
`pytest tests/ -q` vert ; tests ci-dessus présents.
