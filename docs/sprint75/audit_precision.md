# Sprint 75 — audit : calibrage de la précision (2026-12-04)

Mesures et réglage candidat : `calibrage_precision.md`. Ce fichier recense ce que le changement touche dans le code.

## 1. Points de calcul

| Élément | Lieu | Aujourd'hui | Cible |
|---|---|---|---|
| Qualité d'un coup | `chess_coach/analysis.py:312` `_quality` | best si coup = meilleur coup moteur ; sinon gaffe ≥ 30, erreur ≥ 20, imprécision ≥ 10, correct | gaffe ≥ 20, erreur ≥ 10, imprécision ≥ 5 |
| Précision par coup (sans +1) | `summary.py:63` `_accuracy` | `103,1668·exp(−0,04354·x) − 3,1669` | même forme, c = 0,12 (constante nommée) |
| Précision par coup (Lichess complète, +1) | `summary.py:68` `_move_accuracy` | c = 0,04354… | c = 0,12 |
| Précision de partie | `summary.py:76` `_game_accuracy` | (moyenne pondérée + harmonique) / 2 | moyenne pondérée seule |
| Catégories de la légende | `summary.py:177` `move_counts` | excellent < 3 ; manqué : adverse ≥ 20 et réponse ≥ 10 | excellent < 2, bon < 5 ; manqué : adverse ≥ 10 et réponse ≥ 5 ; catégorie théorie |
| Notes par axe | `summary.py:173` `_GRADE_LOSSES` | (1, 3, 10, 20, 30) | à arbitrer |

`_effective_loss` (perte ramenée à 0 pour un coup « best ») est inchangé.

## 2. Consommateurs (vérifiés au grep)

Ils suivent sans modification, car ils lisent la fiche ou appellent les fonctions ci-dessus :

- Légende Telegram `chess_router.py`, à savoir :
  - `_COUNT_LINES` (l. 1090) : une ligne à ajouter pour la théorie ;
  - `_MARKS_KEY` / `_ERRORS_FR` / `_QUALITY_FR` : sur `p.quality` ou sur les compteurs `nico_*` / `opponent_*`.
- `player_stats.py` (`/precision`, `/ouvertures`, `pire`) : `_accuracy`, `_game_accuracy` et `p.quality` relus depuis `plies_json`. Le champ `accuracy` de la fiche est lu tel quel (l. 142) : il **doit** être recalculé.
- `level.accuracy_rank` : lit `accuracy` des fiches.
- Échiquier : `board_interface.line_accuracy` et `game_history` appellent `_game_accuracy` / `_move_accuracy` côté serveur, donc aucun calcul à dupliquer en JS.
- `player_model.py:325` : `nico_blunder == 0`, un champ recalculé.

## 3. Seuils voisins, indépendants de `_quality` (valeurs en dur)

| Constante | Lieu | Valeur | Rôle |
|---|---|---|---|
| `_BAD_HABIT_LOSS` | `analysis.py:78` | 10 | ligne ❗ (commentaire : « seuil d'imprécision de _quality ») |
| `_EXIT_MISS_LOSS` | `analysis.py:80` | 5 | sortie de répertoire ratée |
| `_DECISIVE_LOSS` / `_WORST_MOVE_MIN` | `summary.py:37` | 20 / 10 | déroulé (tournants, pire coup) |
| pire coup de la fiche | `summary.py` (summarize) | 10 | `worst_move` |
| flèche et point d'erreur | `interfaces/board/index.html:925, 1054` + échelle `render.py` | 10 | erreurs dessinées |
| `second_gap >= 15` | `analysis.py:693` | 15 | coup unique |

## 4. Fiches stockées (palace prod)

Les champs à recalculer depuis `plies_json` (`win_before`, `win_after`, `loss`, `quality` présents) sont les suivants :

- `quality` de chaque demi-coup (la valeur « best » est conservée) ;
- `nico_{best, correct, inaccuracy, mistake, blunder}` et `opponent_*` ;
- `first_error_nico` / `first_error_opponent` ;
- `accuracy_{opening, middlegame, endgame}` ;
- `accuracy` et `accuracy_opponent`.

Restent inchangés :
- `brilliant_moves`, faute de `fen_before` stocké, et de toute façon insensible aux seuils (perte < 2) ;
- `worst_move` (seuil 10 inchangé) ;
- le texte indexé (`summary_text`), qui cite les compteurs. Il ne sera pas réécrit (pas de ré-embedding).

Pour l'écriture, `memory/writer.py` n'a que des `update_chess_game_*` champ par champ. Il faut ajouter un `update_chess_game_scores(doc_id, …)`, avec la même mécanique que `update_chess_game_accuracy` (ChromaDB fusionne les métadonnées).

Précédent : `scripts/backfill_chess_accuracy.py` (sprint 55). Il fait un essai à blanc, refuse d'écrire si `aria.service` est actif, sauvegarde le palace, puis relit pour contrôle.

**Palace prod touché : c'est l'exception au calibrage faible.**

## 5. Livre

`chess_coach/openings._table()` (EPD → ouverture) est déjà utilisé par `player_stats._theory_moves`, qui s'arrête au premier coup hors table.

Un coup de théorie est un coup joué tant que la position qui en résulte est dans la table.

- Sur la partie de calibrage : 3 coups par camp, comme chess.com.
- Le replay demande `fen` : `move_counts` reçoit des `PlyAnalysis` (avec `fen_before`) en live, mais les fiches stockées ne l'ont pas. Le comptage se fait donc à l'analyse, sans recalcul sur les fiches.
