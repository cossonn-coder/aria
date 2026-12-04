# tests/chess_coach/test_calibrage_precision.py
#
# Sprint 75, tronçon 01 : calibrage de la précision sur le bilan chess.com.
# Fixture : les 79 demi-coups de la partie du 2026-12-04 analysés à 0,15 s
# (chess.com : précision 64,1 blancs / 63,3 noirs, 3 coups de théorie par camp ; la table
# d'ouvertures d'ARIA s'arrête à 3...a6, d'où 2 coups de théorie noirs).

import json
from pathlib import Path
from types import SimpleNamespace

from chess_coach.analysis import _quality
from chess_coach.summary import _game_accuracy, move_counts

_FIXTURE = Path(__file__).parent / "data" / "partie_calibrage_plies.json"


def _plies() -> list:
    # La qualité stockée suit les anciens seuils : on la recalcule.
    raw = json.loads(_FIXTURE.read_text())
    return [SimpleNamespace(**{**d, "quality": _quality(d["uci"], d["best_uci"], d["loss"])})
            for d in raw]


def test_calibrage_chesscom():
    plies = _plies()
    for color in ("white", "black"):
        assert 63 <= _game_accuracy(plies, color) <= 68
        counts = move_counts(plies, color)
        assert counts["book"] == {"white": 3, "black": 2}[color]
        assert counts["inaccuracy"] + counts["mistake"] + counts["missed"] + counts["blunder"] >= 8
