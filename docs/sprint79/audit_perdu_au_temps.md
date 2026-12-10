# Sprint 79 — audit : parties perdues au temps

Date : 2026-12-10. Sujet (Nico) : reconnaître `[Termination "X won on time"]` (chess.com, X = nom réel de
l'adversaire, pas son pseudo) et sélectionner les parties perdues au temps (ouverture, position à la chute,
précision, avantage) pour savoir quel genre de coups trouver plus vite.

## 1. Ce qui existe déjà (vérifié au code)

- **Détection** : `chess_coach/clock.py:74` `lost_on_time(outcome, termination)` = `outcome == "loss"` et
  `"on time"` ou `"au temps"` dans `Termination` (minuscules). Le nom de l'adversaire est ignoré : le format
  `"Ibrahim Tharwat won on time"` est **déjà reconnu** (depuis le sprint 51, commit `ed8923e`).
- **Stockage** : `summary["termination"]` (`chess_coach/summary.py:292`) est écrit dans la fiche via
  `write_chess_game(..., extra=summary)` (`execution/routers/chess_router.py:1602`). Les horloges sont par
  demi-coup dans `plies_json` (`"clock"`, `summary.py:366`), `None` sans `%clk`.
- **Usages actuels** de `lost_on_time` : ligne ⏱️ « Perdu au temps. » (`clock.time_line`, seulement si la
  partie a des horloges) et consigne LLM « perdu au temps, pendule non fournie » (`chess_router.py:1904`).
- **Bilan Telegram** : la ligne 🏁 (`chess_router._outcome_line`, sprint 78) dit « Défaite (1-0) » sans
  « au temps » : la cause de la défaite n'est **visible nulle part** quand le PGN est sans `%clk` (cas de
  l'exemple de Nico).
- **Réflexions longues** (`clock.long_thinks`, ≥ 20 s, top 3) et `verdict` (écart au 2e coup `second_gap`,
  difficulté Maia, « un coup simple suffisait » / « réflexion justifiée ») : calculés par partie, texte
  stocké dans `summary["long_thinks"]`. Aucune agrégation sur plusieurs parties.
- **Sélection** : `/parties` (`interfaces/meta_commands.py:265`), mots-clés reconnus n'importe où par
  `parse_period_args` (période, cadence, `details`, `pire`). Aucun filtre sur l'issue ou la terminaison.
- **Échiquier** : lien `startapp=<hash>` par fiche (`telegram_interface.py:587`), sans choix de demi-coup.

## 2. Données en prod (lecture seule, 2026-12-10)

| Mesure | Valeur |
|---|---|
| Fiches avec coups | 929 |
| Fiches avec `termination` | 416 |
| Défaites | 399 |
| Perdues au temps (`lost_on_time`) | 35 |
| … dont avec horloges `%clk` | 17 |
| … cadence (champ `cadence` ou `game_cadence`) | rapide 28, blitz 7 |
| Toutes fiches avec horloges | 65 |

## 3. Constats

1. La reconnaissance demandée est faite ; le manque est **l'affichage** (🏁) et **la sélection**.
2. L'exemple collé n'a pas de `%clk` : sans horloge, on sait *que* la partie est perdue au temps, et la
   position finale, l'avantage final, la précision, l'ouverture ; on ne sait **pas** quels coups ont coûté
   du temps. « Quel genre de coups trouver plus vite » n'est mesurable que sur les parties avec horloges
   (17 perdues au temps [n=17], 65 au total).
3. Les ingrédients d'une analyse « coups lents » existent par coup (temps via `move_times`, `quality`,
   `phase`, `kind`, `second_gap`, `difficulty`, `motifs`) : une agrégation à la lecture (comme
   `player_stats`) suffit, aucun nouveau stockage.
4. Cadence : 28 des 35 sont classées « rapide » par `game_cadence` (règle base + 40 × incrément) ; à ne pas
   confondre avec la dette 78-1.

## 4. Règles d'architecture

Lecture seule des fiches via `bridge.load_chess_games` (règle 2), calcul pur dans `chess_coach/`, rendu dans
`interfaces/meta_commands.py`. Aucune écriture mémoire. Palace prod non touché.
