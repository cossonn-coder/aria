# tests/scripts/test_recalc_chess_scores.py
#
# Recalcul sprint 75 sur une fiche factice aux anciens seuils. L'exécution réelle est
# vérifiée par le contrôle de relecture du script, pas ici.

import json

from scripts import recalc_chess_scores as recalc


def _ply(ply, color, loss, quality):
    return {"ply": ply, "move_number": ply // 2 + 1, "color": color, "san": "e4", "uci": "e2e4",
            "win_before": 50.0, "win_after": 50.0 - loss, "loss": loss, "quality": quality,
            "phase": "opening"}


def test_old_correct_with_loss_7_becomes_inaccuracy_then_plan_is_empty():
    game = {"id": "g", "nico_color": "white", "accuracy": 90.0, "nico_inaccuracy": 0,
            "plies_json": json.dumps([_ply(0, "white", 7.0, "correct"), _ply(1, "black", 0.0, "best")])}
    plan, skipped = recalc.build_plan([game])
    assert skipped == 0 and [doc_id for doc_id, _ in plan] == ["g"]
    scores = plan[0][1]
    assert json.loads(scores["plies_json"])[0]["quality"] == "inaccuracy"
    assert scores["nico_inaccuracy"] == 1
    assert scores["accuracy"] != 90.0

    # Seconde passe sur la fiche recalculée (None = clé absente, comme dans ChromaDB).
    stored = {**game, **{k: v for k, v in scores.items() if v is not None}}
    assert recalc.build_plan([stored]) == ([], 0)
