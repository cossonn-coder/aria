# Sprint 75 — tronçon 02 : script de recalcul des fiches `chess_game`

À lire avant : `CLAUDE.md` (règles 1 et 2), `docs/sprint75/00_etat.md`, `docs/sprint75/audit_precision.md` §4.
Prérequis : le tronçon 01 est livré (nouvelles `_quality`, `_game_accuracy`, `_accuracy`).
Modèle à suivre : `scripts/backfill_chess_accuracy.py` et son test `tests/scripts/test_backfill_chess_accuracy.py`.

## Objectif

Recalculer les métriques de toutes les fiches `chess_game` du palace avec les formules du tronçon 01, à partir de `plies_json` et sans Stockfish. Le script doit être relançable autant de fois qu'on veut : il sera relancé à chaque ajustement du coefficient c.

## Changements

1. **`memory/writer.py`** : ajouter `update_chess_game_scores(doc_id: str, scores: dict) -> None`, même mécanique que `update_chess_game_accuracy` (`col.update`, ChromaDB fusionne).
   - Clés acceptées, liste fermée en constante : `plies_json`, `accuracy`, `accuracy_opponent`, `accuracy_opening`, `accuracy_middlegame`, `accuracy_endgame`, `nico_<q>` et `opponent_<q>` pour q dans best / correct / inaccuracy / mistake / blunder, `first_error_nico`, `first_error_opponent`.
   - Une clé hors liste lève `ValueError`, ce qui protège wing, room et type (règle 1).
   - Une valeur `None` doit être acceptée par ChromaDB : vérifier comment les fiches existantes stockent `None`. Si ChromaDB refuse, omettre la clé et le commenter.
2. **`scripts/recalc_chess_scores.py`** (nouveau) :
   - **Lecture** : `load_games()` de `scripts/migrate_chess_rooms.py`, qui passe par le bridge (règle 2).
   - **Calcul de chaque fiche** :
     - pour chaque demi-coup de `plies_json`, `quality` = « best » si l'ancienne qualité était « best », sinon `_quality` appliquée sur `loss` (passer un `best_uci` différent de `uci`, ou extraire la logique de seuil). Garder toutes les autres clés intactes et réécrire `plies_json` au même format compact (`ensure_ascii=False, separators=(",", ":")`) ;
     - compteurs `nico_*` / `opponent_*` et `first_error_*` : même définition que dans `summarize` (summary.py) ;
     - `accuracy_<phase>` : même définition que dans `summarize` (moyenne de `_accuracy(_effective_loss)` sur les coups de Nico de la phase) ;
     - `accuracy` / `accuracy_opponent` = `_game_accuracy`.
     Réutiliser les fonctions de `summary.py` / `analysis.py`, pas de copie de formule. Si une définition n'existe qu'en ligne dans `summarize`, l'extraire en petite fonction privée réutilisée par les deux : c'est le seul refactor autorisé.
   - **Plan** : `[(doc_id, scores)]` des fiches dont au moins une valeur change. Le script est idempotent : une seconde passe donne un plan vide.
   - **Essai à blanc par défaut** : nombre de fiches lues, nombre à modifier, et pour chacune doc_id, date, adversaire, ancienne et nouvelle précision.
   - **`--apply`** :
     - refus si `aria.service` est actif (`service_blocks`) ;
     - sauvegarde du palace `…pre-sprint75-<horodatage>` ;
     - écriture via `update_chess_game_scores` ;
     - relecture de contrôle (plan vide, même nombre de fiches) ;
     - logs `log.info`, sorties console en `print`, comme le modèle (script hors prod).
   - Fiche sans `plies_json` ou avec un `plies_json` vide : l'ignorer et la compter dans la sortie.

## Tests

- `tests/memory/test_writer.py` : `update_chess_game_scores` écrit une clé autorisée et lève `ValueError` sur `room`.
- `tests/scripts/test_recalc_chess_scores.py` : une fiche factice aux anciens seuils (un coup avec perte 7, ancien « correct ») donne une qualité « inaccuracy », `nico_inaccuracy` à 1 et une nouvelle `accuracy`. Une seconde passe sur la fiche recalculée donne un plan vide.
- `pytest tests/ -q` vert.

## Hors scope

- Ne pas réécrire le texte indexé (document) des fiches : pas de ré-embedding.
- Ne pas toucher `brilliant_moves`, `worst_move`, `minis_json`, `report_text`.
- Ne pas exécuter `--apply` sur le palace prod : c'est Nico qui le fait au tronçon 03.

## Critère de fin

Tests verts. L'essai à blanc lancé sur le palace prod (lecture seule, sans risque même service actif) s'exécute sans erreur. Coller son résumé (nombres) dans le message de fin.
