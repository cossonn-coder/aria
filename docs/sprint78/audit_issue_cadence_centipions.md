# Sprint 78 — audit : vainqueur, saisie échiquier, /issue multi-mots, centipions par phase

Audit du 2026-12-09, code à `570053b`.

## 1. « Qui a gagné » sur le bilan de partie

- Le bilan envoyé sur Telegram est la **légende de la courbe** : `_curve_caption`
  (`execution/routers/chess_router.py:1099`), appelée en `:1651`. Lignes : titre LLM + « — N coups »,
  🎯 précision (`_accuracy_lines`, `:752`), compteurs toi · adversaire, notes par axe, lien.
  **Aucune ligne de résultat.**
- Le résultat n'existe qu'à deux endroits : `_level_line` (`:621`, « résultat : 1-0 (victoire) »),
  injecté dans le prompt LLM via `_build_enriched` (`:1670`) — le LLM le cite ou non ; et
  `summary_text` (`chess_coach/summary.py:374`), document indexé de la fiche, jamais affiché.
- Donnée disponible : `summary["result"]` (en-tête PGN) et `summary["outcome"]`
  (`win|loss|draw|unknown`, `summary._outcome`, `:55`), point de vue Nico.
- Le panneau « Analyse » de l'échiquier affiche `report_text` (texte LLM + `_moves_line` + rang),
  posé par `update_chess_game_minis` (`:1641`) : pas de résultat explicite non plus.

## 2. Saisie manuelle sur l'échiquier ARIA

- Page : `interfaces/board/index.html`. Contrôles `:177-194` : Elo blancs/noirs, « Je joue »,
  noms Blancs/Noirs, « Exporter PGN », « Envoyer à ARIA ».
- `exportPgn()` (`:1135`) : pour une partie saisie (pas chargée), en-têtes = `Event "Échiquier ARIA"`,
  `Result` = mat → 1-0/0-1, fin de partie (pat…) → 1/2-1/2, **sinon `*`**. Pas de `TimeControl`.
- « Envoyer à ARIA » → `POST /send` (`:1572`) → `board_interface._send_to_aria` (`:449`) → remis
  à ARIA comme un message de Nico → `chess_router` → `summarize`.
- Conséquences : une longue saisie à la main qui se termine par abandon a `Result "*"` →
  `outcome = "unknown"` ; et aucune cadence → `filter_cadence` l'exclut de tout filtre
  `rapide|blitz|longue`. Seul recours aujourd'hui : deux `/issue` après coup.
- La cadence d'une fiche est lue ainsi (`meta_commands.filter_cadence`, `:196`) : champ `cadence`
  (posé par `/issue`, `writer.update_chess_game_cadence`, `:246`) prioritaire, sinon
  `game_cadence(time_control)`.
- `write_chess_game(..., extra=summary)` (`chess_router.py:1558`) : toute clé ajoutée à `summary`
  par `summarize` arrive dans les métadonnées de la fiche (règle 1 respectée, même point d'écriture).

## 3. /issue multi-paramètres

- `parse_issue_args` (`interfaces/meta_commands.py:645`) : **exactement 2 arguments**,
  `(adversaire, victoire|nulle|défaite|rapide|blitz|longue)`. `/issue GianLuca longue défaite` → `None`
  → rappel de syntaxe.
- Handler `_cmd_issue` (`interfaces/telegram_interface.py:620`) : une seule branche, cadence
  (`update_chess_game_cadence`) **ou** issue (`update_chess_game_result`).
- Tests : `tests/interfaces/test_meta_commands.py:280,294,380`.

## 4. /parties et /ouvertures

- `parse_period_args` (`meta_commands.py:168`) accepte **déjà plusieurs paramètres** :
  cadence, `details`, `pire` retirés à n'importe quelle place ; puis le **dernier mot restant** est
  la période s'il en est une ; le reste = requête d'ouverture.
- Seule contrainte d'ordre : la période doit venir après le nom d'ouverture.
  `/parties semaine sicilienne` → requête « semaine sicilienne », aucune partie trouvée.
  `/parties sicilienne semaine longue` fonctionne.
- `/precision` (`parse_precision_args`, `:786`) : axe en premier, couleur n'importe où, puis la même
  règle → même contrainte.

## 5. Centipions moyens par phase

- Les fiches ne stockent **pas** les centipions : `plies_json` (`summary.py:349`) garde
  `win_before`/`win_after` (% de gain côté du trait, arrondi 0,1) et `phase`
  (`opening|middlegame|endgame`, `analysis._phase`, `:273` : ouverture = coups ≤ 10 ; finale = plus
  de dames ou matériel ≤ 13).
- `PlyAnalysis.eval_before_cp` existe à l'analyse mais n'est pas sérialisé.
- Le % est réversible : `win = 50 + 50·(2/(1+e^(−0,00368208·cp)) − 1)` (`analysis._win`, `:252`),
  cp borné à ±1000 (`_CP_CLAMP`). Inverse : `cp = ln((1+x)/(1−x)) / 0,00368208`, `x = (win−50)/50`.
  Arrondi 0,1 % → ~1 cp près de l'égalité, quelques cp vers ±500 [calcul de pente, non mesuré].
  Mats et positions au-delà de ±1000 cp écrasés à ±1000.
- Rejeu existant : `chess_coach/player_stats.py` (sprint 74), module pur, lit `plies_json`,
  `_you_peers`, `phase_stats`… ; affiché par `/precision` (`meta_commands.precision_text`),
  handler en `asyncio.to_thread`.

## 6. Dettes adjacentes constatées (hors sprint)

- Deux grilles de cadence : `level._cadence` (`chess_coach/level.py:46`, blitz < 480 s,
  « classique » ≥ 1500 s, **ignore le champ `cadence`**) pour la ligne de rang, contre
  `meta_commands.game_cadence` (blitz < 600 s, « longue ») pour les filtres.
