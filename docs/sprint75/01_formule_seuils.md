# Sprint 75 — tronçon 01 : formule de précision, seuils, théorie

À lire avant : `CLAUDE.md`, `docs/sprint75/00_etat.md`, `docs/sprint75/audit_precision.md` (§1 à §3, §5).
Mesures de référence : `docs/sprint75/calibrage_precision.md`.

## Objectif

Rapprocher la précision et les catégories d'ARIA du bilan chess.com. Sur la partie de calibrage, la précision des deux camps doit passer de 80,5 / 70,7 à environ 66 / 64, pour une cible chess.com de 64,1 / 63,3.

## Changements

1. **`chess_coach/analysis.py`, `_quality`** : nouveaux seuils gaffe ≥ 20, erreur ≥ 10, imprécision ≥ 5. Le test « best » (coup joué = meilleur coup) reste en premier. Mettre à jour le commentaire de `_BAD_HABIT_LOSS`, qui dit « seuil d'imprécision de _quality » : ce n'est plus vrai. **Ne pas changer sa valeur.**
2. **`chess_coach/summary.py`** :
   - **Coefficient c.** Créer une constante nommée (par exemple `_ACCURACY_SLOPE = 0.12`), avec un commentaire : calibrée sur chess.com, provisoire, ajustée au fil des parties de calibrage (voir `calibrage_precision.md`). Elle remplace le coefficient d'exponentielle dans `_accuracy` **et** dans `_move_accuracy`. Les autres constantes de ces deux formules restent inchangées.
   - **`_game_accuracy`** : renvoie la **moyenne pondérée seule**, arrondie à 0,1. Supprimer la moyenne harmonique, son plancher et son commentaire. Mettre la docstring à jour : ce n'est plus l'algorithme Lichess complet.
   - **`move_counts`** :
     - excellent si perte < 2 (au lieu de 3) ;
     - « manqué » si l'erreur adverse est ≥ 10 et la réponse ≥ 5 (au lieu de 20 et 10) ;
     - nouvelle catégorie `"book"`, en tête de `MOVE_CATEGORIES`. Un coup est de théorie tant que la position *après* le coup est dans `chess_coach.openings._table()` (clé `board.epd()`), en partant du début de la partie : dès qu'une position sort de la table, plus aucun coup suivant n'est de théorie (même règle que `player_stats._theory_moves`). La position s'obtient depuis `p.fen_before` + `p.uci`. La théorie est testée **avant** brillant, manqué et qualité ;
     - les coups de théorie restent comptés dans la précision : `_game_accuracy` n'est pas touchée pour cela.
   - **`_GRADE_LOSSES`** devient `((1, "best"), (2, "excellent"), (5, "good"), (10, "inaccuracy"), (20, "mistake"))`.
3. **`execution/routers/chess_router.py`, `_COUNT_LINES`** : ajouter `("book", "📖 Théorie")` en tête. `_GRADE_MARK` se construit dessus : vérifier qu'il reste correct.

## Tests

- **Copier la fixture.** `docs/sprint75/partie_calibrage_plies.json` va dans `tests/chess_coach/data/`. Ce sont les 79 demi-coups de la partie du 2026-12-04 analysée à 0,15 s, au format dict avec `fen_before`, `best_uci`, `quality` (ancienne), `motifs`.
  - Pour les tests, reconstruire des `SimpleNamespace`.
  - Recalculer `quality` avec `_quality(uci, best_uci, loss)`.
- **Test de calibrage.**
  - `_game_accuracy` blancs et noirs entre 63 et 68 (valeurs attendues ≈ 65,8 / 63,8).
  - `move_counts` : `book` = 3 pour chaque camp.
  - Total imprécisions + erreurs + manqués + gaffes ≥ 8 pour chaque camp.
- **Tests existants.** Adapter ceux qui figent les anciens seuils ou l'ancienne formule, dans `tests/chess_coach/test_summary.py`, `test_player_stats.py`, `test_chess_coach.py` et ailleurs au grep. On change les valeurs attendues, pas l'intention du test.
- `pytest tests/ -q` vert.

## Hors scope

- Ne pas toucher `_EXIT_MISS_LOSS`, `_DECISIVE_LOSS`, `_WORST_MOVE_MIN`, le seuil 10 du pire coup dans `summarize`, `second_gap >= 15`, les seuils 10 de `interfaces/board/index.html` ou de `render.py` (arbitrage : seuils voisins inchangés).
- Ne pas toucher la profondeur d'analyse (0,15 s) ni la conversion cp → % (`_win`).
- Aucune écriture mémoire, aucun script : c'est le tronçon 02.

## Critère de fin

Tests verts, test de calibrage présent. Diff limité à `analysis.py`, `summary.py`, `chess_router.py`, aux tests et à la fixture.
