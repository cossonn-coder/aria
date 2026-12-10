# Sprint 80 — audit : coups lents dans le bilan et sur l'échiquier (2026-12-10)

## Demande (Nico)
1. Bilan d'une partie collée avec horloges : nombre de coups lents (icône pendule).
2. Échiquier ARIA : citer les coups de plus de 20 s pour pouvoir les regarder.

## Chemin actuel (`ChessExecutionRouter._execute_game`, `execution/routers/chess_router.py`)
- `times = move_times(analysis.plies, TimeControl)` (~l. 1588) ; `long_thinks` = 3 plus longs ≥ 20 s
  (`chess_coach/clock.py`, `_LONG_MIN = 20`, `_LONG_MAX = 3`), avec `verdict`.
- Les 3 réflexions longues hors positions critiques deviennent des miniatures `think`
  (« Position N — coup 15 (noirs) : joué 🔵 15...Ne4 en 35 s … Verdict : … ») ; une réflexion déjà
  critique reçoit une ligne `⏱️ réfléchi N s` dans sa légende.
- `time_line` (~l. 1658) écrit « ⏱️ Temps : toi …, adversaire …. Réflexions de 20 s ou plus : <TOUS les coups
  ≥ 20 s>. Perdu au temps. » → placé sous le titre du **texte complet** (`report_text` de la fiche).
- Telegram ne reçoit QUE la courbe, légende `_curve_caption` (~l. 1141) : titre, 🏁, 🎯, 📊, compteurs,
  notes par axe, lien. **Aucune ligne ⏱️** → c'est le manque du point 1.

## Échiquier (`interfaces/board_interface.py` + `interfaces/board/index.html`)
- `stored_game` renvoie `report` (= texte complet, avec la ligne ⏱️ citant tous les coups ≥ 20 s) et `minis`
  (dont les 3 `think`). Panneau « Miniatures » : `report` en tête (`.report`, l. 1176), puis les cartes.
- Constat sur la partie sunilg14 (fiche 1f13359e9483e524, lecture prod) : report = « Réflexions de 20 s ou plus :
  15...Ne4 35 s, 19...Bc4 31 s, 20...Qe4 21 s » ; miniatures Positions 5-7 = ces trois coups avec verdict.
- Donc le point 2 existe déjà en texte (tous les coups) et en miniatures (3 au plus). Manque possible : aucun
  repère dans la **liste des coups** de l'échiquier ; `stored_game` n'envoie pas les temps par coup
  (`plies_json` a `clock`, la fiche a `time_control` → `move_times` calculable sans moteur).
