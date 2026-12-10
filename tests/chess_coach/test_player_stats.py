# tests/chess_coach/test_player_stats.py
#
# Statistiques joueur « vous / pairs » (sprint 74, tronçon 01) : fiches factices en dicts.

import json
from types import SimpleNamespace

import pytest

from chess_coach.player_stats import (
    _cp, endgame_stats, game_cp, grade, opening_stats, phase_stats, structure_stats, tactic_stats,
)

_UCIS = ["e2e4", "e7e5", "g1f3", "b8c6"]


def _game(*, outcome="win", color="white", win_before=50.0, phase="opening", motifs=None,
          loss=0.0, accuracy=80.0, accuracy_opponent=None, group="Italienne"):
    """Partie de 4 demi-coups légaux ; le premier coup de Nico porte loss et motifs."""
    plies = []
    for i, uci in enumerate(_UCIS):
        side = "white" if i % 2 == 0 else "black"
        p = {"ply": i, "move_number": i // 2 + 1, "color": side, "uci": uci,
             "win_before": win_before if i == 0 else 50.0, "win_after": 50.0,
             "loss": 0.0, "quality": "best", "phase": phase}
        if side == color:
            p["motifs"] = []
        plies.append(p)
    first = next(p for p in plies if p["color"] == color)
    first.update(loss=loss, quality="blunder" if loss >= 30 else "best", motifs=motifs or [])
    game = {"nico_color": color, "outcome": outcome, "opening": "Italian Game",
            "opening_group": group, "accuracy": accuracy, "plies_json": json.dumps(plies)}
    if accuracy_opponent is not None:
        game["accuracy_opponent"] = accuracy_opponent
    return game


def test_opening_aggregate_counts_and_recomputes_opponent_accuracy():
    games = [_game(outcome="win", accuracy=90.0, accuracy_opponent=70.0),
             _game(outcome="loss", accuracy=70.0),
             _game(outcome="draw", accuracy=80.0, accuracy_opponent=60.0)]
    stats = opening_stats(games)
    entry = stats["openings"][("Italienne", "white")]
    assert (entry["games"], entry["wins"], entry["draws"], entry["losses"]) == (3, 1, 1, 1)
    assert entry["accuracy"].value == pytest.approx(80.0)
    # Deuxième fiche sans accuracy_opponent : recalculée (coups adverses parfaits → ~100).
    assert entry["accuracy_opponent"].n == 3
    assert entry["accuracy_opponent"].value > (70.0 + 60.0) / 2
    assert entry["theory_moves"].value == 2  # e4, Nf3 : les 4 positions sont dans la table
    assert stats["overall"].value == pytest.approx(80.0)


def test_endgame_situation_thresholds_and_peer_mirror():
    games = [_game(phase="endgame", win_before=65.0, outcome="win"),
             _game(phase="endgame", win_before=35.0, outcome="loss"),
             _game(phase="endgame", win_before=50.0, outcome="draw")]
    situations = endgame_stats(games)["situations"]
    assert situations["better"]["you"].value == 100.0
    assert situations["worse"]["you"].value == 0.0
    assert situations["equal"]["you"].value == 0.0
    # Miroir : la partie perdue par Nico est une victoire en situation meilleure pour l'adversaire.
    assert situations["better"]["peers"].value == 100.0
    assert situations["worse"]["peers"].value == 0.0


def test_tactic_tracked_theme_counted_and_untracked_marked():
    games = [_game(motifs=["fork"]), _game(motifs=["fork"], loss=40.0)]
    themes = {t["key"]: t for t in tactic_stats(games)}
    assert themes["fork"]["found"].n == 2
    assert themes["fork"]["found"].value == 50.0
    assert themes["fork"]["peers"] is None
    assert themes["zugzwang"]["tracked"] is False
    assert themes["mate"]["label"] == "mat (autre)"


def test_empty_list_gives_none():
    assert opening_stats([])["overall"].value is None
    assert phase_stats([])["opening"]["you"].value is None
    assert structure_stats([])["open"]["you"].value is None
    assert tactic_stats([])[0]["accuracy"].value is None
    assert endgame_stats([])["themes"]["all"]["you"].value is None
    assert grade(None) is None


# ── Sprint 78 : centipions par phase ─────────────────────────────────────────

def test_game_cp_three_phases():
    """Nico blancs : ouverture 50 → 75 %, milieu chute 75 → 25 % au coup 2, finale 25 → 50 %."""
    rows = [("white", 1, "opening", 50, 50), ("black", 1, "opening", 50, 50),
            ("white", 2, "middlegame", 75, 25), ("black", 2, "middlegame", 75, 75),
            ("white", 3, "endgame", 25, 50), ("black", 3, "endgame", 50, 50)]
    plies = [SimpleNamespace(color=c, move_number=m, phase=ph, win_before=wb, win_after=wa)
             for c, m, ph, wb, wa in rows]
    cp = game_cp(plies)
    assert _cp(50) == 0
    assert cp["opening"] == pytest.approx(_cp(75))
    assert cp["middlegame"] == (pytest.approx(-2 * _cp(75)), 2)
    assert cp["endgame"] == pytest.approx(_cp(75))
    assert cp["final"] == pytest.approx(0)
