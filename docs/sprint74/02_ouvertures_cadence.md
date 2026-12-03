# Sprint 74 — tronçon 02 : `/ouvertures` avec précision, cadence longue via `/issue`

## Objectif

1. `/ouvertures` (sans nom) affiche, pour **chaque** ouverture (groupe, couleur), son bilan V/N/D
   existant et une seconde ligne de précision calculée par `chess_coach/player_stats.py`
   (tronçon 01).
2. Cadence **longue** reconnue par les filtres, et corrigeable à la main par
   `/issue <adversaire> longue|rapide|blitz`.

Lire avant : `CLAUDE.md`, `docs/sprint74/00_etat.md`, ce kickoff, puis `chess_coach/player_stats.py`.

## Partie A — `/ouvertures`

Code actuel (`interfaces/meta_commands.py`) : `openings_text(games, period, today)` →
`_opening_stat_lines(games)[::-1]` (une ligne par (groupe, couleur), triée par parties puis % de
victoires puis nulles, inversée : **la plus jouée en bas**, choix Nico sprint 64), puis la ligne
« Issue inconnue », puis `_performance_line`. `_opening_stat_lines` sert aussi à
`parties_text(details=True)` : ne pas changer sa sortie ; ajouter la ligne de précision dans
`openings_text` seulement.

Format validé par Nico (deux lignes par ouverture, toutes les ouvertures, aucun masquage) :

```
Dutch Defense (noirs) : 30 V, 6 N, 42 D — 38 % [78 parties]
  🎯 80,6 % (−2,1 vs ta moyenne) · adv. 83,1 % · ouv 90 · milieu 88 · finale 90 · 0,44 erreur et 6,1 coups de théorie par partie · 🔵
```

- 🎯 = précision de partie moyenne de Nico sur l'ouverture ; écart signé à sa moyenne toutes
  ouvertures de la période, une décimale, virgule ; adv. = précision de partie moyenne des
  adversaires ; ouv / milieu / finale = précision moyenne par coup de Nico, entiers, segment omis
  si la phase n'a aucun coup ; erreurs et coups de théorie moyens par partie ; note = icône de la
  catégorie (`grade`) de la précision 🎯. Icônes (identiques au sprint 73,
  `chess_router._COUNT_LINES`) : best 🔵, excellent ✳️, good ⚪, inaccuracy 🩷, mistake 🔴,
  blunder ⚫ — dict local dans `meta_commands` (ne pas importer le router depuis l'interface).
- L'effectif est déjà sur la première ligne ([78 parties]) ; une précision adverse calculée sur
  moins de parties que l'effectif garde son effectif entre crochets.
- `/ouvertures <nom>` (`opening_report_text`) : inchangé.

## Partie B — cadence longue et `/issue`

Code actuel : `meta_commands._CADENCE_WORDS = ("rapide", "blitz")` ; `game_cadence(time_control)`
rend blitz si base + 40 × incrément < 600 s, sinon rapide ; `filter_cadence(games, cadence)` lit
`game.get("time_control")`. `/issue` : `parse_issue_args` (exactement 2 args : adversaire +
victoire|nulle|défaite), `latest_game_against`, handler `_cmd_issue`
(`interfaces/telegram_interface.py:576`) qui écrit via `memory.writer.update_chess_game_result`.

À faire :
- `game_cadence` : blitz < 600 s, rapide de 600 à 1 499 s, **longue ≥ 1 500 s**. Ajouter « longue »
  à `_CADENCE_WORDS` ; mettre à jour les libellés `COMMANDS["parties"]` / `COMMANDS["ouvertures"]`
  (`[rapide|blitz|longue]`).
- `filter_cadence` : la cadence d'une fiche = son champ `cadence` s'il existe, sinon
  `game_cadence(time_control)`.
- `memory/writer.py` : nouvelle fonction `update_chess_game_cadence(doc_id, cadence)` sur le modèle
  exact de `update_chess_game_result` (`col.update` avec la seule clé `cadence` ; ChromaDB fusionne).
  Seul nouveau point d'écriture du sprint (règle 1).
- `/issue <adversaire> <mot>` : le mot est une issue (victoire|nulle|défaite, comportement actuel)
  **ou** une cadence (rapide|blitz|longue). Cadence → `update_chess_game_cadence` sur la fiche la
  plus récente contre l'adversaire, réponse « ✅ Cadence corrigée : contre Jonathan (2026-12-02) →
  longue. », log `meta_issue doc_id=%s cadence=%s`. Mettre à jour `ISSUE_USAGE` et
  `COMMANDS["issue"]`.

## Tests

- `tests/interfaces/test_meta_commands.py` : `openings_text` sur 2-3 fiches fixture contient la
  ligne 🎯 avec l'écart à la moyenne ; `game_cadence("1800")` = longue ; `filter_cadence` préfère
  le champ `cadence` ; `parse_issue_args` reconnaît une cadence.
- `tests/memory/test_writer.py` : `update_chess_game_cadence` ne passe que `cadence`
  (calque de `test_update_chess_game_result_passes_only_result_and_outcome`).

## Hors-scope

- `/precision` (tronçon 03) ; `/ouvertures <nom>` ; `level._cadence` (catégories du rang de
  précision du coach, sprint 57) n'est pas touché — à noter en dette s'il diverge.
- Aucun regroupement d'ouvertures (sprint 75).

## Critère de fin

`pytest tests/ -q` vert.
