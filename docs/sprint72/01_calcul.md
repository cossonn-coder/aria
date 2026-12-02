# Sprint 72 — tronçon 01 : suite explosive prolongée et sa pointe (calcul, `chess_coach`)

À lire avant : `CLAUDE.md`, `docs/sprint72/00_etat.md`, `docs/sprint72/audit_pointe_explosive.md`
(§1 chemin actuel, §2 cas réels).

## Objectif

Pour chaque fiche de sorte d (coup explosif manqué), calculer une suite **forcée** du coup
explosif à partir de la ligne de la réponse humaine la plus probable, la garder si elle est plus
longue que la variante actuelle (jamais raccourcir), puis chercher sa pointe (gain matériel, sinon
chasse au roi) et les défenses réfutées de cette pointe. Calcul seulement : aucun affichage (tronçon 02).

## Fichiers

- `chess_coach/explosive.py` : `ExplosiveMove` (l. ~60) et `_deepen` (l. ~267).
- `chess_coach/analysis.py` : `CriticalPosition` (l. ~120-150), `assign_forcing_lines` (l. ~793),
  `assign_defenses` (l. ~872). `analyze` (l. ~930) n'a normalement pas à changer : les deux
  fonctions y sont déjà appelées dans le bon ordre (forcing → human lines → defenses).
- Tests : `tests/chess_coach/test_chess_coach.py` (ou `test_combination.py`, au choix du plus proche).

## Comportement attendu

1. `ExplosiveMove` : nouveau champ `logical_pv_uci: list` (défaut vide) = `logical["pv"]` en UCI,
   la PV de la réponse humaine la plus probable **depuis la position après le coup explosif**
   (celle passée à `clear_advantage`, après l'éventuelle réanalyse). Rempli dans `_deepen`.
2. `CriticalPosition` : quatre champs neufs, commentés en français comme leurs voisins :
   - `explosive_line_san: list` — suite du coup explosif, **coup explosif en tête** ;
   - `explosive_point: dict | None` — `point_of` sur cette suite ;
   - `explosive_hunt: dict | None` — `king_hunt_of` sur cette suite, cherchée quand
     `explosive_point` est None ou sans coup préparatoire (même règle que `point` / `hunt`) ;
   - `explosive_defenses: list` — défenses réfutées de `explosive_point`, même forme que `defenses`.
3. `assign_forcing_lines` : pour chaque fiche `kind == "d"` dont `explosive.evidence is not None`
   (sans critère, il n'y a pas de variante aujourd'hui : rien ne change), un item de plus dans le
   **même** `run_on_engines` : `forcing_line(engine, ply.fen_before, [explosive.uci] + explosive.logical_pv_uci)`.
   Règle : `actuelle = [explosive.san] + explosive.trap_line_san` ;
   `explosive_line_san = forcée si len(forcée) > len(actuelle) sinon actuelle`.
   La fiche d de sortie du répertoire (sprint 70) garde ses `best_line_san` / `played_line_san` ;
   ses deux items existants et le nouveau coexistent (attention aux index dans la liste des résultats).
4. `assign_defenses` : en plus de la boucle actuelle sur `best_line_san` (inchangée), pour chaque
   fiche à `explosive_line_san` non vide : `explosive_point = point_of(fen_before, explosive_line_san,
   ply.color)`, `explosive_hunt` selon la règle ci-dessus, et si la pointe a un coup préparatoire,
   les défenses Maia (Elo adverse) après ce coup, hors coup de la ligne, 3 au plus, réfutées par
   `_refute` → `explosive_defenses`. Même passe Maia batchée et même `run_on_engines` que les
   défenses a/b (une fiche d de sortie peut avoir les deux pointes : deux entrées distinctes).
   Même tolérance qu'aujourd'hui (sans Maia : pointe remplie, défenses vides).

## Tests (cas nominal)

- Un test de `assign_forcing_lines` + `assign_defenses` sur une fiche d synthétique (ou la
  position 2 de putrapansi, `audit §2.1`, FEN avant 12.Bb5 si elle se reconstruit simplement) :
  `explosive_line_san` plus longue que `[san] + trap_line_san`, et `explosive_point` trouvé
  (gain 15.Nxa8 / prep 14.Nxc7+ pour putrapansi). Stockfish est disponible sur la VM (tests
  existants de `forcing_line`) ; Maia peut être absente (`models_dir=None`) : défenses vides.
- Un test « jamais raccourcir » : forcée plus courte → `explosive_line_san == [san] + trap_line_san`.

## Ne PAS faire

- Toucher `clear_advantage`, `trap_line_san`, `trap_end_fen`, `trap_end_win` (lus ailleurs, dont
  `chess_coach/live.py`).
- Toucher le router, le writer, la mémoire (tronçon 02 pour l'affichage).
- Écrire « fourchette » dans `_point_text` (reste de la dette 68-4, hors sprint).

## Critère de fin

`./venv/bin/pytest tests/ -q` vert ; les 2 tests ci-dessus passent ; `00_etat.md` : tronçon 01 ✅.
