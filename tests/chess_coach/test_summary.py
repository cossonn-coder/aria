# tests/chess_coach/test_summary.py
#
# Tests de chess_coach.summary (sprint 26, tronçon 03) — GameAnalysis
# construit à la main, pas de Stockfish.

import json

import pytest

import chess_coach.summary as summary_mod
from chess_coach.analysis import CriticalPosition, GameAnalysis, PlyAnalysis
from chess_coach.summary import axis_grades, move_counts, story_line, story_plies, summarize, summary_text


@pytest.fixture
def no_detection(monkeypatch):
    # Coups factices, non rejouables depuis la position initiale.
    monkeypatch.setattr(summary_mod, "detect_opening", lambda ucis: None)


def _ply(ply, move_number, color, san, uci, quality, loss, win_before, clock):
    return PlyAnalysis(
        ply=ply, move_number=move_number, color=color, san=san, uci=uci,
        fen_before="8/8/8/8/8/8/8/8 w - - 0 1", win_before=win_before,
        win_after=win_before - loss, loss=loss, best_san=san, best_uci=uci,
        pv_san=[san], second_gap=None, quality=quality, phase="opening",
        tags=[], clock=clock, eval_before_cp=0, eval_after_cp=0,
    )


def test_summarize_nominal():
    plies = [
        _ply(0, 1, "white", "e4", "e2e4", "best", 0.0, 50.0, 600.0),
        # Bruit moteur : perte légèrement positive sur un « meilleur » coup.
        _ply(1, 1, "black", "f5", "f7f5", "best", 1.5, 50.0, 600.0),
        _ply(2, 2, "white", "Qh5+", "d1h5", "mistake", 25.0, 55.0, 590.0),
        _ply(3, 2, "black", "g6", "g7g6", "blunder", 35.0, 75.0, 50.0),
    ]
    plies[3].difficulty, plies[3].second_gap = 1523.4, 17.26
    analysis = GameAnalysis(
        headers={"White": "Ami", "Black": "staroflexeur", "BlackElo": "1307",
                 "WhiteElo": "1272", "Result": "0-1", "Date": "2026.10.19",
                 "ECO": "A80", "ECOUrl": "https://www.chess.com/openings/Dutch-Defense"},
        nico_color="black", color_source="header", plies=plies,
        critical=[CriticalPosition(kind="b", ply=plies[3], score=35.0)],
    )

    s = summarize(analysis)

    assert all(v is None or isinstance(v, (str, int, float, bool)) for v in s.values())
    assert s["outcome"] == "win"
    assert s["opponent"] == "Ami" and s["elo_nico"] == 1307 and s["elo_opponent"] == 1272
    # Nom détecté à partir des coups (1.e4 f5), prioritaire sur le slug ; ECO d'en-tête prioritaire.
    assert s["opening"] == "Duras Gambit" and s["opening_group"] == "Duras Gambit"
    assert s["eco"] == "A80"
    assert s["opening_line"] == "e4 f5 Qh5+ g6"
    assert (s["nico_best"], s["nico_blunder"], s["nico_mistake"]) == (1, 1, 0)
    assert (s["opponent_best"], s["opponent_mistake"], s["opponent_moves"]) == (1, 1, 2)
    assert s["first_error_nico"] == 2 and s["first_error_opponent"] == 2
    assert s["accuracy_middlegame"] is None
    assert s["opponent_errors"] == 1 and s["opponent_errors_punished"] == 0
    assert s["errors_low_clock"] == 1
    assert s["unconverted"] is False and s["saved"] is False
    plies_back = json.loads(s["plies_json"])
    assert len(plies_back) == 4 and plies_back[3]["kind"] == "b" and plies_back[0]["kind"] is None
    # Sprint 28 : difficulté (Elo entier) et écart au 2e coup, None par défaut.
    assert plies_back[0]["difficulty"] is None and plies_back[0]["second_gap"] is None
    assert plies_back[3]["difficulty"] == 1523 and plies_back[3]["second_gap"] == 17.3

    text = summary_text(analysis, s)
    assert "Nico (noirs, 1307) contre Ami (1272)" in text and "victoire" in text


def test_position_setup_keeps_header_opening_without_detection():
    # En-tête FEN : les coups ne partent pas de la position initiale, pas de détection.
    plies = [_ply(0, 1, "white", "Ke2", "e1e2", "best", 0.0, 50.0, None)]
    analysis = GameAnalysis(
        headers={"FEN": "4k3/8/8/8/8/8/8/4K3 w - - 0 1", "Result": "1/2-1/2",
                 "ECOUrl": "https://www.chess.com/openings/Dutch-Defense"},
        nico_color="white", color_source="header", plies=plies, critical=[],
    )

    s = summarize(analysis)

    assert s["opening"] == "Dutch-Defense" and s["opening_group"] is None and s["eco"] == ""


def test_cadence_header_sets_cadence_field(no_detection):
    # Sprint 78 : en-tête [Cadence] de l'échiquier ARIA → champ `cadence` ; absent sinon.
    plies = [_ply(0, 1, "white", "e4", "e2e4", "best", 0.0, 50.0, None)]
    headers = {"White": "Nico", "Black": "Ami", "Result": "1-0"}
    with_cadence = GameAnalysis(headers={**headers, "Cadence": "longue"}, nico_color="white",
                                color_source="header", plies=plies, critical=[])
    without = GameAnalysis(headers=headers, nico_color="white", color_source="header",
                           plies=plies, critical=[])

    assert summarize(with_cadence)["cadence"] == "longue"
    assert "cadence" not in summarize(without)


def test_accuracy_arithmetic_and_worst_move(no_detection):
    # Nico (blancs) : 9 coups propres (perte 2) et une gaffe de 80 pts au coup 9.
    plies = []
    for i in range(20):
        white, blunder = i % 2 == 0, i == 16
        loss = 80.0 if blunder else 2.0
        win_before = 90.0 if blunder else (50.0 if white else 52.0)
        plies.append(_ply(i, i // 2 + 1, "white" if white else "black", "Bb2" if blunder else "a3",
                          "a2a3", "blunder" if blunder else "correct", loss, win_before, None))
    analysis = GameAnalysis(headers={}, nico_color="white", color_source="header", plies=plies)

    s = summarize(analysis)

    # Sprint 76 : précision = moyenne arithmétique des précisions par coup de Nico.
    white = [summary_mod._move_accuracy(summary_mod._effective_loss(p)) for p in plies if p.color == "white"]
    assert s["accuracy"] == round(sum(white) / len(white), 1)
    assert s["worst_move"] == "9.Bb2"
    assert (s["worst_win_before"], s["worst_win_after"]) == (90.0, 10.0)
    assert s["best_move"] is None and s["best_move_p"] is None


def test_best_move_is_rarest_played_move(no_detection):
    # Trois coups de Nico : banal (p 0,6), rare et bon (p 0,1, perte 1), plus rare mais perdant (p 0,05, perte 8).
    plies = []
    for i, (played_p, loss) in enumerate([(0.6, 0.0), (0.1, 1.0), (0.05, 8.0)]):
        nico = _ply(2 * i, 11 + i, "white", f"N{'abc'[i]}3", "b1c3", "correct", loss, 50.0, None)
        nico.played_p = played_p
        plies += [nico, _ply(2 * i + 1, 11 + i, "black", "a6", "a7a6", "correct", 0.0, 50.0, None)]
    analysis = GameAnalysis(headers={}, nico_color="white", color_source="header", plies=plies)

    s = summarize(analysis)

    assert s["best_move"] == "12.Nb3"
    assert s["best_move_p"] == 0.1


def _story_plies(*losses):
    """Coups de Nico (blancs) ; (coup, san, % avant, perte), un coup adverse neutre derrière chacun."""
    plies = []
    for number, san, before, loss in losses:
        plies.append(_ply(len(plies), number, "white", san, "a2a3", "correct", loss, before, None))
        plies.append(_ply(len(plies), number, "black", "a6", "a7a6", "best", 0.0, 100 - before + loss, None))
    return plies


def test_story_line_loss_by_erosion():
    plies = _story_plies((17, "Bd3", 68.0, 4.0), (18, "Nc5", 64.0, 10.0), (33, "Kh1", 10.0, 4.0))
    assert story_line(plies, "white", "loss") == (
        "📉 Défaite sans coup décisif : de 68 % au coup 17 à 6 % au coup 33. Pire coup 18.Nc5 (−10 pts)."
    )


def test_story_line_loss_with_turning_point():
    plies = _story_plies((10, "Nf3", 60.0, 0.0), (11, "Qd2", 60.0, 35.0), (20, "Kh1", 25.0, 15.0))
    assert story_line(plies, "white", "loss") == (
        "📉 Défaite : de 60 % au coup 10 à 10 % au coup 20. Tournant : coup 11.Qd2 (−35 pts)."
    )


def test_story_line_cites_near_drops_in_game_order():
    # 37 pts dépasse 3/4 de 39 : cité. 21 pts est décisif mais loin du maximum : non cité.
    plies = _story_plies((14, "e5", 77.0, 21.0), (32, "Kg1", 84.0, 37.0), (34, "b6", 49.0, 39.0))
    assert story_line(plies, "white", "loss").endswith("Tournants : coups 32.Kg1 (−37 pts) et 34.b6 (−39 pts).")


def test_story_plies_are_the_moves_cited_by_story_line():
    # Sprint 53 : les coups cités par le déroulé (tournants) sont ceux rendus, dans l'ordre.
    plies = _story_plies((14, "e5", 77.0, 21.0), (32, "Kg1", 84.0, 37.0), (34, "b6", 49.0, 39.0))
    assert [p.san for p in story_plies(plies, "white")] == ["Kg1", "b6"]
    # Sans coup décisif : le pire coup seul.
    plies = _story_plies((5, "Nf3", 40.0, 12.0), (30, "Kh1", 70.0, 4.0))
    assert [p.san for p in story_plies(plies, "white")] == ["Nf3"]


def test_story_line_win_without_worst_move():
    plies = _story_plies((5, "Nf3", 30.0, 2.0), (30, "Qh7", 97.0, 0.0))
    assert story_line(plies, "white", "win") == "📈 Victoire sans coup décisif : de 28 % au coup 5 à 97 % au coup 30."


def test_story_line_draw_gives_trough_and_peak():
    plies = _story_plies((5, "Nf3", 40.0, 12.0), (30, "Kh1", 70.0, 20.0))
    assert story_line(plies, "white", "draw") == (
        "➖ Nulle : creux 28 % au coup 5, pic 70 % au coup 30. Tournant : coup 30.Kh1 (−20 pts)."
    )


def test_game_context_line():
    from chess_coach.summary import game_context_line
    game = {"date": "2026.11.11", "nico_color": "white", "opponent": "Amateurspoeler",
            "elo_opponent": 1729, "outcome": "win", "opening": "French Defense: Alapin Gambit",
            "accuracy": 88.2}
    assert game_context_line(game) == ("2026-11-11 · blancs · contre Amateurspoeler (1729) · "
                                       "victoire · French Defense: Alapin Gambit · précision 88 %")


# ── Statistiques au LLM (sprint 57, #209) ────────────────────────────────────

def test_games_stats_section_keeps_openings_with_three_games():
    from chess_coach.summary import games_stats_section
    games = (
        [{"opening": "Italian Game", "opening_group": "Italian Game", "nico_color": "white",
          "outcome": o, "elo_opponent": 1500} for o in ("win", "win", "loss")]
        + [{"opening": "French Defense", "opening_group": "French Defense", "nico_color": "black",
            "outcome": "draw", "elo_opponent": 1500}] * 2
    )
    text = games_stats_section(games)
    assert text.startswith("[Statistiques d'échecs — calculées par le code sur 5 fiches]")
    assert "Performance Elo : " in text and "(5 parties à issue et Elo adverse connus)" in text
    assert "Italian Game (blancs) : 2 V, 0 N, 1 D — 67 % [3 parties]" in text
    assert "French Defense" not in text


def test_move_counts_and_axis_stars(monkeypatch):
    """Sprint 73 : une catégorie par coup (correct coupé en excellent / bon, manqué = réponse
    ≥ 5 pts à une erreur adverse ≥ 10 pts, seuils du sprint 75) ; une note par axe en
    catégorie de coup."""
    monkeypatch.setattr(summary_mod, "is_brilliant", lambda *a: False)
    # Positions factices : pas de théorie (couverte par le test de calibrage).
    monkeypatch.setattr(summary_mod, "_book_plies", lambda plies: 0)
    plies = [
        _ply(0, 1, "white", "e4", "e2e4", "correct", 1.0, 50.0, None),
        _ply(1, 1, "black", "f5", "f7f5", "mistake", 25.0, 50.0, None),
        _ply(2, 2, "white", "a3", "a2a3", "inaccuracy", 12.0, 75.0, None),
        _ply(3, 2, "black", "g6", "g7g6", "correct", 4.0, 37.0, None),
        _ply(4, 11, "white", "Nf3", "g1f3", "best", 0.0, 40.0, None),
        _ply(5, 11, "black", "Nf6", "g8f6", "correct", 3.0, 60.0, None),
    ]
    plies[4].phase = "middlegame"
    plies[4].motifs = ["fork"]

    assert move_counts(plies, "white") == {
        "book": 0, "brilliant": 0, "best": 1, "excellent": 1, "good": 0, "inaccuracy": 0,
        "mistake": 0, "missed": 1, "blunder": 0}
    assert move_counts(plies, "black") == {
        "book": 0, "brilliant": 0, "best": 0, "excellent": 0, "good": 2, "inaccuracy": 0,
        "mistake": 1, "missed": 0, "blunder": 0}
    # Ouverture : pertes 1 et 12 → précision moyenne ≈ 55 % → bon ; Nf3 meilleur, motif tactique.
    assert axis_grades(plies, "white") == {"opening": "good", "tactics": "best", "strategy": None,
                                           "middlegame": "best", "endgame": None}
