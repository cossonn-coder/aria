# Sprint 76 — tronçon 01 : précision de partie = moyenne arithmétique, c = 0,20

À lire avant : `CLAUDE.md`, `docs/sprint76/00_etat.md`, `docs/sprint76/audit_formule.md` (§1, §2, §4).

## Objectif

Supprimer le biais de longueur de partie. La précision d'une partie devient la **moyenne arithmétique**
des précisions par coup du camp, et la pente passe de 0,12 à 0,20. Mesuré sur 11 parties :
écart à chess.com 3,9 pts au lieu de 10,9 [n=11 parties].

## Changements (seul fichier de prod : `chess_coach/summary.py`)

1. **`_ACCURACY_SLOPE`** (l. 68) : `0.20`. Mettre le commentaire au-dessus à jour : calibrée sur 11 parties
   chess.com au sprint 76 avec la moyenne arithmétique (voir `docs/sprint76/audit_formule.md`), à
   revérifier au fil des bilans quotidiens.
2. **`_game_accuracy(plies, color)`** (l. 84-104) :
   - renvoie `None` si `color` n'a joué aucun coup (comportement inchangé) ;
   - sinon, renvoie la moyenne arithmétique de `_move_accuracy(_effective_loss(p))` sur les demi-coups
     de `color`, arrondie à 0,1 ;
   - supprimer la série, les fenêtres et les poids ;
   - réécrire la docstring : moyenne arithmétique, plus de pondération Lichess (sprint 76, biais de
     longueur dû à la fenêtre variable).
3. **`import statistics`** (l. 16) : il ne sert qu'à la pondération. Le supprimer s'il devient inutilisé (vérifier au grep).

Signature, nom et callers inchangés. `_accuracy`, `_move_accuracy`, `_effective_loss`, `_scores` ne
changent pas, hormis la pente. `board_interface`, `player_stats` et `scripts/recalc_chess_scores.py`
suivent sans modification.

## Tests

- **`tests/chess_coach/test_summary.py::test_accuracy_lichess_and_worst_move`** : il vérifie que la gaffe
  pèse plus que dans la moyenne arithmétique. Cette intention disparaît avec le sprint. Le transformer en test
  nominal du sprint : `s["accuracy"]` égale la moyenne arithmétique de `_move_accuracy(_effective_loss(p))`
  sur les coups blancs, arrondie à 0,1. Garder les assertions sur `worst_move`, `worst_win_*` et `best_move`.
  Le renommer en conséquence, par exemple `test_accuracy_arithmetic_and_worst_move`.
- **`tests/chess_coach/test_calibrage_precision.py`** : la fourchette 63..68 doit rester verte (valeurs
  attendues ≈ 66,6 / 63,6). Ne pas l'élargir. Si elle casse, s'arrêter et le signaler.
- Autres tests qui figent une valeur issue de la pente 0,12 ou de la pondération : adapter la valeur attendue,
  pas l'intention.
- `pytest tests/ -q` vert.

## Hors scope

- Ne pas toucher les seuils de `_quality`, `move_counts`, `_GRADE_LOSSES`, ni les seuils voisins (dette 75-1).
- Ne pas toucher `scripts/recalc_chess_scores.py` (il appelle `_scores`, donc il suit le changement) ni
  `scripts/backfill_chess_accuracy.py`.
- Aucune écriture mémoire. Le recalcul des fiches se fait au run live (tronçon 02, Nico).
- Ne pas toucher la profondeur d'analyse ni `_win`.

## Critère de fin

`_game_accuracy` est une moyenne arithmétique, `_ACCURACY_SLOPE = 0.20`, le test nominal la vérifie, le
test de calibrage passe sans changement et `pytest tests/ -q` est vert. Commit local.
