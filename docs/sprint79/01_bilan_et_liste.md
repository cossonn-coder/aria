# Sprint 79 — tronçon 01 : « Défaite au temps » dans le bilan, liste `/parties temps`

Lire d'abord : `CLAUDE.md`, `docs/sprint79/00_etat.md`, `docs/sprint79/audit_perdu_au_temps.md`.

## Objectif
1. Le bilan Telegram d'une partie perdue au temps dit `🏁 Défaite au temps (1-0)`.
2. `/parties temps` liste les parties perdues au temps, avec un bilan.

## Existant (vérifié)
- `chess_coach/clock.py:74` `lost_on_time(outcome, termination)` : seule règle de détection, à réutiliser
  telle quelle (« on time » / « au temps » dans `Termination`, `outcome == "loss"`). Déjà importée dans
  `execution/routers/chess_router.py:33`.
- `chess_router._outcome_line(summary)` (l. 1100) : `summary` contient `outcome`, `result`, `termination`.
- Fiches : champs `termination`, `outcome`, `nico_color`, `opponent`, `elo_opponent`, `accuracy` (peut être
  absent ou None), `opening` / `game_opening_group(game)`, `time_control`, `cadence`, `plies_json`
  (demi-coups : `color`, `move_number`, `win_before`, `win_after` en % du camp qui joue, `clock`…).
- `player_stats.game_cp(plies)` (plies = objets à attributs, cf. `player_stats._plies(game)`) → clé `"final"` =
  centipions après le dernier demi-coup, + blancs / − noirs ; `player_stats.signed_cp(cp)` → `+4.45`.
- `meta_commands.parse_period_args(args)` (l. 168) → 5-uplet `(query, period, cadence, details, worst)` ;
  callers : `telegram_interface.py:538` (`_cmd_parties`), `:556` (`_cmd_ouvertures`), `meta_commands.py:800`
  (`parse_precision_args`).
- `telegram_interface._cmd_parties` (l. 535) : la branche `worst` (période par défaut « tout »,
  `_deliver_html`, `link=self._game_url`) est le modèle à suivre.
- Helpers de `meta_commands` : `_game_link(text, game, link)`, `_esc`, `_COLOR_FR`, `_game_date_key`,
  `_game_day`, `_in_period`, `filter_cadence` (appelé avant par le handler).

## Comportement attendu
- `_outcome_line` : `🏁 Défaite au temps (1-0)` si `lost_on_time(summary["outcome"], summary.get("termination"))`,
  sinon inchangé (y compris sans résultat : `🏁 Défaite au temps`).
- `parse_period_args` reconnaît le mot `temps` n'importe où (comme `pire`), retiré de la requête ; ajouter
  un 6e élément `time_loss: bool` au tuple et mettre à jour les 3 callers (ignoré par `/ouvertures` et `/precision`).
- `_cmd_parties` : si `time_loss` → `meta_commands.time_losses_text(games, period=period or "all", link=self._game_url)`,
  envoyé en HTML ; prioritaire sur `pire` ; la requête d'ouverture est ignorée.
- `time_losses_text(games, period="all", today=None, link=None) -> str` dans `interfaces/meta_commands.py` :
  - fiches de la période dont `lost_on_time(...)` est vrai ; aucune → `Aucune partie perdue au temps.` ;
  - une ligne par partie, la plus ancienne d'abord (`_game_date_key`), cliquable via `_game_link` :
    `Italian Game (noirs) · contre ibrahim854 (1308) · 38 coups · 🎯 69 % · fin +4.45 · 2026-12-10`
    (groupe d'ouverture ou « ouverture inconnue » ; Elo omis si absent ; coups = `move_number` du dernier
    demi-coup ; précision `—` si absente ; `fin` = `signed_cp(game_cp(plies)["final"])`, signe échiquéen) ;
  - ligne vide, puis le bloc du tronçon 02 (pas dans ce tronçon), puis le bilan en dernier :
    `Perdues au temps : 35 · gagnantes 12 · équilibrées 15 · perdantes 8` où l'état est le % de gain **de Nico**
    après le dernier demi-coup (`win_after` si le dernier demi-coup est de Nico, sinon `100 − win_after`) :
    ≥ 80 gagnante, ≤ 20 perdante, sinon équilibrée (seuil 80 = `conversion._WIN_MIN`, sprint 51) ;
    puis `Ouvertures les plus touchées : Italian Game (noirs) 6, Dutch Defense (blancs) 4, …` (3 premières,
    tri par nombre décroissant puis nom ; fiches sans ouverture exclues de cette ligne).
  - textes passés par `_esc(…, link)` hors lignes de partie (sortie HTML).
- `COMMANDS["parties"]` : ajouter `temps` dans l'aide.

## Tests (cas nominal)
- `_outcome_line` avec `termination="Ibrahim Tharwat won on time"`, outcome loss → `🏁 Défaite au temps (1-0)`.
- `parse_period_args(["temps", "blitz"])` → `time_loss` vrai, cadence blitz, requête vide.
- `time_losses_text` sur 2 fiches perdues au temps + 1 défaite par abandon : 2 lignes, bilan correct
  (une gagnante, une perdante).

## Hors scope
- Analyse des coups lents (tronçon 02). Lien vers un demi-coup précis de l'échiquier. Dette 78-1 (cadences).
- Aucune écriture mémoire, aucune modification de `lost_on_time`.

## Critère de fin
`pytest tests/ -q` vert ; les 3 tests ci-dessus présents.
