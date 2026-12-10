# Sprint 80 — tronçon 01 : ligne ⏱️ des coups lents dans la légende Telegram

## Objectif
Le bilan Telegram (légende de la courbe, `_curve_caption`) d'une partie collée avec horloges `%clk` liste
d'un regard tous les coups de Nico de 20 s ou plus. Lire d'abord `audit_coups_lents.md`.

## Comportement attendu
- Nouvelle ligne juste après les lignes 🎯 (`_accuracy_lines`), avant la ligne 📊 :
  `⏱️ 3 coups lents (≥ 20 s) : 15...Ne4 35 s, 19...Bc4 31 s, 20...Qe4 21 s`
  (ordre chronologique, tous les coups ≥ `_LONG_MIN`, pas seulement les 3 de `long_thinks` ; « 1 coup lent » au singulier).
- Partie sans horloge (aucun `clock`) → pas de ligne. Horloges mais aucun coup ≥ 20 s → pas de ligne.

## Fichiers (vérifiés au code)
- `chess_coach/clock.py` : petite fonction pure (ex. `slow_line(plies, times, nico_color) -> str | None`) qui
  réutilise `_label` et `_LONG_MIN` (même filtre que la liste « Réflexions de 20 s ou plus » de `time_line`).
- `execution/routers/chess_router.py` : `_curve_caption(title, url, summary, analysis, games)` (~l. 1141) ;
  temps via `move_times(analysis.plies, summary.get("time_control"))` (`summary["time_control"]` = en-tête
  TimeControl, `chess_coach/summary.py` l. 293 ; `.get` car les tests passent des summary réduits).
  `move_times` est déjà importé dans le router.

## Tests (cas nominal)
- `tests/chess_coach/test_clock.py` : la fonction rend la ligne attendue sur 2 coups lents de Nico (+ un coup
  lent adverse ignoré) ; None sans horloge.
- `tests/execution/test_chess_router.py` : `_curve_caption` contient la ligne ⏱️ après 🎯 quand les plies ont
  des horloges (s'inspirer de `test_curve_caption_outcome_line`, l. 1353).

## Hors scope
Échiquier (tronçon 02). Pas de troncature spéciale pour la limite Telegram de 1024 car. (déjà tronquée par
`telegram_interface`). Ne pas toucher `time_line` ni les miniatures `think`.

## Critère de fin
pytest vert, `00_etat.md` : 01 ✅.
