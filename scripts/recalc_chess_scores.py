#!/usr/bin/env python3
# scripts/recalc_chess_scores.py
#
# Recalcul sprint 75 des métriques des fiches `chess_game` avec la formule et les seuils
# du tronçon 01, depuis plies_json et sans Stockfish :
#   - qualité de chaque demi-coup (« best » conservée, sinon seuils de _quality sur la perte) ;
#   - compteurs nico_* / opponent_*, first_error_*, accuracy_<phase>, accuracy(_opponent).
# Relançable à chaque ajustement du coefficient c : une fiche déjà à jour ne produit rien.
# Le texte indexé, brilliant_moves, worst_move, minis_json et report_text ne sont pas touchés.
#
# Lecture via le bridge (règle 2), écriture via le writer (règle 1).
#
# Usage :
#   python scripts/recalc_chess_scores.py            # essai à blanc
#   python scripts/recalc_chess_scores.py --apply    # exécution réelle (service arrêté)

import argparse
import json
import os
import shutil
import sys
from datetime import datetime
from types import SimpleNamespace

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from chess_coach.analysis import _quality
from chess_coach.summary import _scores
from config import config
from logger import get_logger
from memory.writer import update_chess_game_scores
from scripts.migrate_chess_rooms import load_games, service_blocks

log = get_logger(__name__)


def recalc(game: dict) -> dict:
    """Métriques recalculées d'une fiche (plies_json compris)."""
    plies = json.loads(game["plies_json"])
    for p in plies:
        # Le meilleur coup du moteur n'est pas stocké : « best » est gardé tel quel, et
        # pour les autres un best_uci vide (≠ uci) fait appliquer les seuils de perte.
        if p["quality"] != "best":
            p["quality"] = _quality(p["uci"], "", p["loss"])
    scores = _scores([SimpleNamespace(**p) for p in plies], game["nico_color"])
    scores["plies_json"] = json.dumps(plies, ensure_ascii=False, separators=(",", ":"))
    return scores


def _changed(game: dict, scores: dict) -> bool:
    # plies_json comparé décodé : un ancien format d'écriture ne compte pas comme un changement.
    if json.loads(game["plies_json"]) != json.loads(scores["plies_json"]):
        return True
    return any(game.get(key) != value for key, value in scores.items() if key != "plies_json")


def build_plan(games: list) -> tuple[list, int]:
    """([(doc_id, scores)] des fiches dont une valeur change, nombre de fiches sans coups)."""
    plan, skipped = [], 0
    for game in games:
        if not json.loads(game.get("plies_json") or "[]"):
            skipped += 1
            continue
        scores = recalc(game)
        if _changed(game, scores):
            plan.append((game["id"], scores))
    return plan, skipped


def main(argv: list | None = None) -> int:
    parser = argparse.ArgumentParser(description="Recalcul sprint 75 des métriques des fiches.")
    parser.add_argument("--apply", action="store_true")
    args = parser.parse_args(argv)

    games = load_games()
    plan, skipped = build_plan(games)
    by_id = {g["id"]: g for g in games}
    print(f"\n  Fiches lues : {len(games)}")
    print(f"  Sans coups (ignorées) : {skipped}")
    print(f"  À modifier : {len(plan)}")
    for doc_id, scores in plan:
        g = by_id[doc_id]
        print(f"    {doc_id}  {g.get('date')}  {g.get('opponent')}  "
              f"{g.get('accuracy')} → {scores['accuracy']} %")

    if not args.apply:
        print("\n  Essai à blanc terminé. Relancer avec --apply pour écrire.\n")
        return 0
    if service_blocks(config.mempalace_path, config.mempalace_path):
        print("\n  REFUS : aria.service est actif. L'arrêter d'abord.\n")
        return 1
    if not plan:
        print("\n  Rien à faire.\n")
        return 0

    backup = f"{config.mempalace_path}.pre-sprint75-{datetime.now().strftime('%Y%m%d-%H%M%S')}"
    shutil.copytree(config.mempalace_path, backup)
    print(f"\n  Sauvegarde : {backup}")
    log.info("recalc_chess_scores backup=%s", backup)

    for doc_id, scores in plan:
        update_chess_game_scores(doc_id, scores)
    log.info("recalc_chess_scores updated=%d", len(plan))

    # Contrôle : relire, plus rien à faire, et le même nombre de fiches.
    after = load_games()
    left, _ = build_plan(after)
    if len(after) != len(games) or left:
        print(f"\n  ÉCART : {len(after)} fiches, reste {[doc_id for doc_id, _ in left]}\n")
        log.error("recalc_chess_scores gaps")
        return 1
    print(f"\n  Conforme : {len(plan)} fiches recalculées, {len(after)} fiches.\n")
    return 0


if __name__ == "__main__":
    sys.exit(main())
