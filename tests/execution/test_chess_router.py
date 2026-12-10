# tests/execution/test_chess_router.py
#
# Tests du ChessExecutionRouter (sprint 26, tronçon 02) — analyse et rendu
# monkeypatchés : pas de Stockfish, pas de Pillow.

import dataclasses
import hashlib
import json
from types import SimpleNamespace
from unittest.mock import MagicMock

import chess
import pytest

import execution.routers.chess_router as chess_router_mod
from chess_coach.analysis import CriticalPosition, GameAnalysis, PlyAnalysis
from chess_coach.explosive import ExplosiveMove
from chess_coach.player_model import GameDelta, Profile, Rating, Trial
from chess_coach.render import (ALT_ARROW, CURVE_BEST, CURVE_CORRECT, CURVE_NEUTRAL, PLAYED_ARROW, TRAP_ARROW, error_arrow)
from execution.routers.chess_router import ChessExecutionRouter, _caption, _intent_line, _move_facts, _rank_line, _variant_line


def _ply(ply, move_number, san, best_san, best_uci):
    return PlyAnalysis(
        ply=ply, move_number=move_number, color="black", san=san, uci="a7a6",
        fen_before="rnbqkbnr/pppppppp/8/8/4P3/8/PPPP1PPP/RNBQKBNR b KQkq - 0 1",
        win_before=50.0, win_after=30.0, loss=20.0, best_san=best_san, best_uci=best_uci,
        pv_san=[best_san, "Nf3"], second_gap=None, quality="mistake",
        phase="middlegame", tags=["check"], clock=None, eval_before_cp=0, eval_after_cp=80,
    )


@pytest.fixture(autouse=True)
def no_opening_detection(monkeypatch):
    # Coups factices (a7a6 répété), non rejouables depuis la position initiale.
    monkeypatch.setattr("chess_coach.summary.detect_opening", lambda ucis: None)
    # Ni théorie (sprint 75) : les positions ne se rejouent pas.
    monkeypatch.setattr("chess_coach.summary._book_plies", lambda plies: 0)


_REAL_PLAYED_FACTS = chess_router_mod._played_facts


@pytest.fixture(autouse=True)
def no_played_facts(monkeypatch):
    # Coups joués factices (17...Ng4+ illégal dans le FEN de _ply) : la ligne « suite
    # jouée » ne rejoue rien ; les tests qui la vérifient remettent _REAL_PLAYED_FACTS.
    monkeypatch.setattr(chess_router_mod, "_played_facts", lambda analysis, p: p.san)


@pytest.fixture(autouse=True)
def saved(monkeypatch):
    # Sprint 71 : légendes des positions et texte complet ne partent plus sur Telegram,
    # ils sont posés sur la fiche (miniatures + report_text) : on les lit ici.
    write = MagicMock()
    monkeypatch.setattr(chess_router_mod, "update_chess_game_minis", write)
    return write


def _captions(saved) -> list:
    """Légendes des positions, telles que posées sur la fiche (miniatures)."""
    return [m["caption"] for m in json.loads(saved.call_args.args[1])]


def _report(saved) -> str:
    """Texte complet de l'analyse, tel que posé sur la fiche (report_text)."""
    return saved.call_args.args[2]


def _season_game(doc_id):
    """Fiche saison 1 minimale (clé difficulty, 20 demi-coups)."""
    plies = [{"color": "black", "move_number": 20, "san": "Nf6", "loss": 0.0, "win_before": 50.0, "win_after": 50.0,
              "second_gap": 20.0, "difficulty": 1500.0, "tags": [], "best_san": "Nf6",
              "phase": "middlegame"}]
    return {"id": doc_id, "n_plies": 20, "plies_json": json.dumps(plies), "nico_color": "black",
            "elo_nico": 1307, "elo_opponent": 1300, "outcome": "win", "opening": "Scotch-Game"}


def test_execute_returns_text_and_images_and_delegates_reasoning(monkeypatch, tmp_path):
    plies = [_ply(1, 17, "Ng4+", "d6", "d7d6"), _ply(3, 19, "a6", "Nf6", "g8f6")]
    analysis = GameAnalysis(
        headers={"White": "Ami", "Black": "staroflexeur", "BlackElo": "1307"},
        nico_color="black", color_source="header", plies=plies,
        critical=[CriticalPosition(kind="a", ply=p, score=p.loss) for p in plies],
    )
    monkeypatch.setattr(chess_router_mod, "analyze", lambda *a: analysis)
    monkeypatch.setattr(chess_router_mod, "render_position", lambda *a, **k: a[3])
    monkeypatch.setattr(chess_router_mod.config, "image_output_dir", str(tmp_path))
    write_game = MagicMock()
    monkeypatch.setattr(chess_router_mod, "write_chess_game", write_game)
    write_minis = MagicMock()
    monkeypatch.setattr(chess_router_mod, "update_chess_game_minis", write_minis)
    llm_exec = MagicMock()
    llm_exec.execute.return_value = {"text": "explication"}
    # Deux fiches saison 1 : une ancienne, puis la partie courante (même doc_id).
    current = "chess_game_" + hashlib.sha256(b"a7a6a7a6").hexdigest()[:16]
    bridge = MagicMock()
    # Sprint 52 : précisions des fiches (ancienne 50 %, courante 0 %) pour la ligne 🏅.
    bridge.load_chess_games.return_value = [{**_season_game("chess_game_old"), "accuracy": 50.0},
                                            {**_season_game(current), "accuracy": 0.0}]

    result = ChessExecutionRouter(llm_execution_router=llm_exec, mempalace_bridge=bridge).execute(
        {"op_type": "chess_analysis", "content": "[White \"Ami\"] 1. e4", "metadata": {"chat_id": 42}}
    )

    delegated = llm_exec.execute.call_args.args[0]
    doc_id, minis_json, report = write_minis.call_args.args
    # Ligne déterministe (tronçon 08) entre le texte LLM et le bloc Progression.
    assert report.startswith(
        "explication\n➖ Issue inconnue : creux 30 % au coup 19, pic 50 % au coup 17. "
        "Tournants : coups 17...Ng4+ (−20 pts) et 19...a6 (−20 pts).\n\n🎯 Précision : toi 0 % (1307)\n"
        "Meilleurs coups : toi 0/2 · adversaire 0/0\nErreurs : toi 2 erreurs · adversaire aucune\n"
        "Pire coup 17...Ng4+ (50 % → 30 %)\n"
        "🔵 meilleur 0 / 0 · ⚪ correct 0 / 0 · 🩷 imprécision 0 / 0 · 🔴 erreur 2 / 0 · ⚫ gaffe 0 / 0 · "
        "🟠 explosif / brillant 0 · 🩵 piège 0 · 🟢 meilleur coup du moteur\n\n"
        "🎮 Progression — saison 1, partie 2")
    # Sprint 52 : le rang de la précision est la dernière ligne du message.
    assert report.endswith(
        "\n\n🏅 Précision 0 % : 2e sur 2 en cadence inconnue, partie courte (≤ 25 coups)")
    assert "précision Nico : 0 %" in delegated["content"]
    assert "Historique (données) : 2 parties saison 1, classement global" in delegated["content"]
    # Sprint 71 : seule la courbe part, sans texte ; LLM sans Bilan → légende = titre.
    assert result["text"] == ""
    assert result["images"][0]["caption"].startswith("explication — 19 coups\n🏁 Issue inconnue\n🎯 Précision : toi 0 % (1307)\n")
    assert len(result["images"]) == 1
    minis = json.loads(minis_json)
    assert minis[0]["caption"].startswith("Position 1 — coup 17 (noirs) : joué 🔴 17...Ng4+")
    assert delegated["op_type"] == "reasoning"
    assert "skip_intent" not in delegated["metadata"]
    assert "Position 1" in delegated["content"]
    assert delegated["metadata"]["forced_intent_name"] == "jeux echecs"
    assert delegated["content"].startswith("Partie contre Ami\n[Analyse Stockfish")
    assert "1re ligne exacte « Partie contre Ami »" in delegated["content"]
    assert "Niveau (données)" in delegated["content"]
    assert "une ligne « Bilan : » de 2 à 3 phrases" in delegated["content"]
    # Sprint 46 : l'entrée est un plan, nombre exact d'entrées, sans historique.
    assert "commence par « Plan : »" in delegated["content"]
    assert "  structure : " in delegated["content"]
    assert "1 à 3 phrases" in delegated["content"]
    assert "de Position 1 à Position 2, aucune omise" in delegated["content"]
    assert delegated["metadata"]["skip_history"] is True
    assert delegated["metadata"]["skip_memory"] is True
    assert minis[0]["caption"].endswith("\nVariante : 17...d6 ; 18.Nf3.")
    assert "axes de travail" not in delegated["content"]
    # Faits calculés depuis le FEN (après 1.e4) : matériel égal, rien d'attaqué.
    assert "  matériel : égal\n  attaquées : aucune" in delegated["content"]
    # Tronçon 13 : faits coup par coup du meilleur coup et état de la position.
    assert "  faits : 17...d6 18.Nf3" in delegated["content"]
    assert "  évaluation : équilibre (50 %)" in delegated["content"]
    assert "matériel / attaquées / structure / faits. Ne recopie ni ne paraphrase" in delegated["content"]
    assert "idées classiques de cette ouverture" not in delegated["content"]
    write_game.assert_called_once()
    assert write_game.call_args.kwargs["extra"]["nico_color"] == "black"
    # Sprint 66 : miniatures posées sur la fiche, une par position.
    assert doc_id == current
    assert len(minis) == 2
    assert (minis[0]["ply"], minis[0]["best"]) == (1, "d6")
    assert minis[0]["lines"] == [{"label": "Meilleur coup", "sans": ["d6", "Nf3"]}]


def test_explosive_position_caption_and_enriched(monkeypatch, tmp_path, saved):
    # Sorte d construite à la main : 4...Nf6 joué, 4...Qh4!? explosif.
    ply = _ply(7, 4, "Nf6", "Nc6", "b8c6")
    # Position où 4...Qh4 et 5.Nxh4 sont légaux (les faits rejouent la ligne).
    ply.fen_before = "rnbqkbnr/pppp1ppp/4p3/8/4P3/5N2/PPPP1PPP/RNBQKB1R b KQkq - 1 2"
    ply.pv_san = ["Nc6", "Bb5"]
    explosive = ExplosiveMove(
        san="Qh4", uci="d8h4", loss=4.0, win_after=46.0, pv_san=["Qh4", "Nxh4"],
        sacrifice=9, forcing=["threat"], trap_reply_san="Nxh4",
        score=12.0, offered=9, trap_line_san=["Nxh4", "e5"],
        replies=[{"san": "Nxh4", "p": 0.62, "line_san": ["Nxh4"], "win": 62.0},
                 {"san": "d3", "p": 0.2, "line_san": ["d3", "Nc6"], "win": 47.0}],
        trap_end_fen="rnb1kbnr/pppp1ppp/8/4p3/4P2N/8/PPPP1PPP/RNBQKB1R w KQkq - 0 6",
        trap_end_win=75.0, evidence="development", expected=58.0, best_expected=46.0,
    )
    analysis = GameAnalysis(
        headers={"Opening": "Scotch Gambit"}, nico_color="black", color_source="header", plies=[ply],
        critical=[CriticalPosition(kind="d", ply=ply, score=12.0, explosive=explosive)],
    )
    monkeypatch.setattr(chess_router_mod, "analyze", lambda *a: analysis)
    monkeypatch.setattr(chess_router_mod.config, "image_output_dir", str(tmp_path))
    monkeypatch.setattr(chess_router_mod, "write_chess_game", MagicMock())
    llm_exec = MagicMock()
    llm_exec.execute.return_value = {"text": "explication"}
    bridge = MagicMock()
    bridge.load_chess_games.return_value = []

    ChessExecutionRouter(llm_execution_router=llm_exec, mempalace_bridge=bridge).execute(
        {"op_type": "chess_analysis", "content": "1. e4", "metadata": {}}
    )

    content = llm_exec.execute.call_args.args[0]["content"]
    assert _captions(saved)[0] == (
        "Position 1 — coup 4 (noirs) : joué 🔴 4...Nf6, explosif 🟠 4...Qh4!? (meilleur 🟢 4...Nc6)\n"
        "Variante : 4...Qh4 attaque pion e4, cloue pion f2 sur Ke1 ; 5.Nxh4 prend Qh4, décloue pion f2 ; 5...e5.\n"
        "Variante du meilleur coup : 4...Nc6 ; 5.Bb5."
    )
    assert "Position 1 (occasion explosive)" in content
    assert "offre la dame (9) ; forçant : menace" in content
    assert "réponse humaine la plus probable : Nxh4 (62 %)" in content
    assert "espérance face à un humain : Nico 58 % (meilleur coup : 46 %)" in content
    assert "variante : 5.Nxh4 e5 (avance de développement)" in content
    assert "faits : 5.Nxh4 (prend Qh4, décloue pion f2) 5...e5" in content
    assert "fin de variante : matériel : Nico Q de moins, % de gain Nico 75 %" in content
    assert "coût" not in content.split("[Consigne")[0]
    assert "si Nxh4 (62 %) : 5.Nxh4, 62 % pour Nico" in content
    assert "si d3 (20 %) : 5.d3 Nc6, 47 % pour Nico" in content
    assert ("pièces : blancs Ke1 Qd1 Ra1 Rh1 Bc1 Bf1 Nb1 Nf3, pions a2 b2 c2 d2 f2 g2 h2 e4 ; "
            "noirs Ke8 Qd8") in content
    assert "Notation anglaise : N, B, R, Q, K" in content
    assert "ouverture jouée : Scotch Gambit." in content
    assert "volatilité" not in content
    assert "ne le présente jamais comme le meilleur coup" in content


def test_explosive_without_clear_advantage_renders(monkeypatch, tmp_path):
    # Sprint 36 : explosif admis par sacrifice accepté avec échec, sans avantage clair.
    ply = _ply(7, 4, "Nf6", "Nc6", "b8c6")
    ply.fen_before = "rnbqkbnr/pppp1ppp/4p3/8/4P3/5N2/PPPP1PPP/RNBQKB1R b KQkq - 1 2"
    ply.pv_san = ["Nc6", "Bb5"]
    explosive = ExplosiveMove(
        san="Qh4", uci="d8h4", loss=4.0, win_after=46.0, pv_san=["Qh4", "Nxh4"],
        sacrifice=0, forcing=["threat"], trap_reply_san="Nxh4", score=0.0, accepted=2,
        replies=[{"san": "Nxh4", "p": 0.62, "line_san": ["Nxh4"], "win": 62.0}],
        trap_end_win=50.0, expected=46.0, best_expected=46.0,
    )
    analysis = GameAnalysis(
        headers={}, nico_color="black", color_source="header", plies=[ply],
        critical=[CriticalPosition(kind="d", ply=ply, score=0.0, explosive=explosive)],
    )
    monkeypatch.setattr(chess_router_mod, "analyze", lambda *a: analysis)
    monkeypatch.setattr(chess_router_mod, "render_position", MagicMock(side_effect=lambda *a, **k: a[3]))
    monkeypatch.setattr(chess_router_mod.config, "image_output_dir", str(tmp_path))
    monkeypatch.setattr(chess_router_mod, "write_chess_game", MagicMock())
    llm_exec = MagicMock()
    llm_exec.execute.return_value = {"text": "explication"}
    bridge = MagicMock()
    bridge.load_chess_games.return_value = []

    ChessExecutionRouter(llm_execution_router=llm_exec, mempalace_bridge=bridge).execute(
        {"op_type": "chess_analysis", "content": "1. e4", "metadata": {}}
    )

    content = llm_exec.execute.call_args.args[0]["content"]
    assert "sacrifie 2 pion(s) sur la ligne" in content
    assert "  variante :" not in content.split("[Consigne")[0]


def test_turning_point_caption_and_enriched(monkeypatch, tmp_path, saved):
    # Sorte e : 7...h6? (erreur adverse) puni par 8.e5 (Nico blancs).
    error = PlyAnalysis(
        ply=0, move_number=7, color="black", san="h6", uci="h7h6",
        fen_before="rnbqkbnr/pppppppp/8/8/4P3/8/PPPP1PPP/RNBQKBNR b KQkq - 0 1",
        win_before=50.0, win_after=32.0, loss=18.0, best_san="Be7", best_uci="f8e7",
        pv_san=["Be7"], second_gap=None, quality="mistake", phase="opening", tags=[],
        clock=None, eval_before_cp=0, eval_after_cp=0,
    )
    punish = PlyAnalysis(
        ply=1, move_number=8, color="white", san="e5", uci="e4e5",
        fen_before="rnbqkbnr/ppppppp1/7p/8/4P3/8/PPPP1PPP/RNBQKBNR w KQkq - 0 2",
        win_before=68.0, win_after=68.0, loss=0.0, best_san="e5", best_uci="e4e5",
        pv_san=["e5", "d5"], second_gap=None, quality="best", phase="opening", tags=[],
        clock=None, eval_before_cp=0, eval_after_cp=0,
    )
    analysis = GameAnalysis(
        headers={}, nico_color="white", color_source="header", plies=[error, punish],
        critical=[CriticalPosition(kind="e", ply=punish, score=18.0,
                                   evidence="material", line_san=["e5", "d5", "exd6"])],
    )
    monkeypatch.setattr(chess_router_mod, "analyze", lambda *a: analysis)
    monkeypatch.setattr(chess_router_mod, "render_position", lambda *a, **k: a[3])
    monkeypatch.setattr(chess_router_mod.config, "image_output_dir", str(tmp_path))
    monkeypatch.setattr(chess_router_mod, "write_chess_game", MagicMock())
    llm_exec = MagicMock()
    llm_exec.execute.return_value = {"text": "2.Dh5 Cxe5 Tae1 Fe7, Cela"}
    bridge = MagicMock()
    bridge.load_chess_games.side_effect = RuntimeError("palace indisponible")

    ChessExecutionRouter(llm_execution_router=llm_exec, mempalace_bridge=bridge).execute(
        {"op_type": "chess_analysis", "content": "1. e4", "metadata": {}}
    )

    content = llm_exec.execute.call_args.args[0]["content"]
    assert _captions(saved)[0] == (
        "Position 1 — coup 8 (blancs) : tournant après 🔴 7...h6?, joué 🔵 8.e5 (meilleur 🟢 8.e5)\n"
        "Variante : 8.e5 ; 8...d5 ; 9.exd6 prend pion d5."
    )
    assert "Position 1 (tournant (erreur adverse punie))" in content
    assert "erreur adverse 7...h6 : perte 18 pts (meilleur 7...Be7)" in content
    assert "variante : 8.e5 d5 9.exd6 (gain matériel)" in content
    assert "montre la variante qui la punit" in content
    # Conversion de la notation française résiduelle en sortie ; bridge en échec → pas de bloc.
    assert _report(saved).startswith("2.Qh5 Nxe5 Rae1 Be7, Cela\n➖ Issue inconnue ")
    assert "\n\n🎯 Précision" in _report(saved)
    assert "Historique (données) :" not in content


def _replayed_plies(sans: list) -> list:
    """Demi-coups réels rejoués depuis la position initiale (FEN exacts), sans perte."""
    board, plies = chess.Board(), []
    for i, san in enumerate(sans):
        move = board.parse_san(san)
        plies.append(PlyAnalysis(
            ply=i, move_number=board.fullmove_number, color="white" if board.turn else "black",
            san=san, uci=move.uci(), fen_before=board.fen(), win_before=50.0, win_after=50.0,
            loss=0.0, best_san=san, best_uci=move.uci(), pv_san=[san], second_gap=None,
            quality="best", phase="opening", tags=[], clock=None, eval_before_cp=0, eval_after_cp=0,
        ))
        board.push(move)
    return plies


def test_enriched_gives_played_reply_opponent_error_and_story_facts(monkeypatch, tmp_path):
    # Sprint 53 : 3...Nd4? (erreur adverse) puis 4.Nxe5 (tournant, prend sans reprise), 4...Qg5.
    monkeypatch.setattr(chess_router_mod, "_played_facts", _REAL_PLAYED_FACTS)
    plies = _replayed_plies(["e4", "e5", "Nf3", "Nc6", "Bc4", "Nd4", "Nxe5", "Qg5"])
    plies[5].loss, plies[5].quality, plies[5].best_san = 20.0, "mistake", "Nf6"
    # Nxe5 cité par le déroulé comme pire coup de Nico (perte décisive).
    plies[6].loss, plies[6].win_after = 25.0, 25.0
    analysis = GameAnalysis(
        headers={}, nico_color="white", color_source="header", plies=plies,
        critical=[CriticalPosition(kind="e", ply=plies[6], score=20.0,
                                   evidence="material", line_san=["Nxe5", "Qg5"])],
    )
    monkeypatch.setattr(chess_router_mod, "analyze", lambda *a: analysis)
    monkeypatch.setattr(chess_router_mod, "render_position", lambda *a, **k: a[3])
    monkeypatch.setattr(chess_router_mod.config, "image_output_dir", str(tmp_path))
    monkeypatch.setattr(chess_router_mod, "write_chess_game", MagicMock())
    llm_exec = MagicMock()
    llm_exec.execute.return_value = {"text": "explication"}
    bridge = MagicMock()
    bridge.load_chess_games.return_value = []

    ChessExecutionRouter(llm_execution_router=llm_exec, mempalace_bridge=bridge).execute(
        {"op_type": "chess_analysis", "content": "1. e4", "metadata": {}}
    )

    content = llm_exec.execute.call_args.args[0]["content"]
    played = "4.Nxe5 (prend pion e5) 4...Qg5 (attaque pion g2, Ne5)"
    assert f"  suite jouée, faits : {played}\n" in content
    assert "  erreur adverse, faits : 3...Nd4\n" in content
    assert f"Coups du déroulé, faits : {played}\n" in content
    assert "Partout, entrées et Bilan : ne dis qu'une pièce est prise, échangée, reprise" in content


def test_progression_block_level_up_and_new_badge():
    before = Profile(n_games=3, ratings={k: Rating(1290.0) for k in chess_router_mod.LABELS},
                     badges={"Série": "x"})
    after = Profile(
        n_games=4, ratings={**{k: Rating(1290.0) for k in chess_router_mod.LABELS},
                            "punish": Rating(1315.0)},
        last_game={**{k: GameDelta() for k in chess_router_mod.LABELS},
                   "punish": GameDelta(25.0, Trial("17.Qb3", 1950.0, 1.0, 25.0))},
        badges={"Série": "x", "Tueur de géant": "y"},
    )
    summary = {"elo_opponent": 1452, "elo_nico": 1345, "opening": "", "nico_color": "white"}

    block = chess_router_mod._progression_block(before, after, summary)

    assert block.startswith("🎮 Progression — saison 1, partie 4\nGlobal 1290 (+0) · niveau 12")
    assert ("⬆️ Punir les erreurs 1315 (+25) · niveau 13 atteint : "
            "17.Qb3 trouvé (difficulté ≈1950)") in block
    assert "🏆 Badge débloqué : Tueur de géant — victoire contre un adversaire à 1452 (+107)" in block
    assert "Série" not in block


def test_progression_block_phases_fixed_line_not_merged():
    keys = chess_router_mod.LABELS
    before = Profile(n_games=3, ratings={k: Rating(1400.0) for k in keys})
    after = Profile(
        n_games=4, ratings={**{k: Rating(1400.0) for k in keys}, "opening": Rating(1652.0),
                            "middlegame": Rating(1412.0), "endgame": Rating(1380.0)},
        last_game={**{k: GameDelta() for k in keys},
                   "opening": GameDelta(5.0, Trial("coups 1-10", 1400.0, 1.0, 5.0)),
                   "middlegame": GameDelta(-3.0, Trial("19.Bg5", 1240.0, 0.0, -3.0))},
    )

    block = chess_router_mod._progression_block(before, after, {"opening": "", "nico_color": "white"})

    lines = block.splitlines()
    assert lines[2] == "Ouverture 1652 (+5) · Milieu de jeu 1412 (−3) · Finale 1380 (+0)"
    assert "19.Bg5" not in block and "coups 1-10" not in block
    assert sum("Ouverture" in line for line in lines) == 1


def test_game_written_in_opening_room(monkeypatch, tmp_path):
    p = _ply(1, 17, "Ng4+", "d6", "d7d6")
    analysis = GameAnalysis(headers={"White": "Ami", "Black": "staroflexeur"}, nico_color="black",
                            color_source="header", plies=[p],
                            critical=[CriticalPosition(kind="a", ply=p, score=p.loss)])
    monkeypatch.setattr("chess_coach.summary.detect_opening",
                        lambda ucis: ("C44", "Scotch Game: Göring Gambit"))
    monkeypatch.setattr(chess_router_mod, "analyze", lambda *a: analysis)
    monkeypatch.setattr(chess_router_mod, "render_position", lambda *a, **k: a[3])
    monkeypatch.setattr(chess_router_mod.config, "image_output_dir", str(tmp_path))
    write_game = MagicMock()
    monkeypatch.setattr(chess_router_mod, "write_chess_game", write_game)
    llm_exec = MagicMock()
    llm_exec.execute.return_value = {"text": "explication"}
    bridge = MagicMock()
    bridge.load_chess_games.return_value = []

    ChessExecutionRouter(llm_execution_router=llm_exec, mempalace_bridge=bridge).execute(
        {"op_type": "chess_analysis", "content": "1. e4", "metadata": {"chat_id": 42}}
    )

    assert write_game.call_args.kwargs["room"] == "chess_goring-gambit"
    assert write_game.call_args.kwargs["extra"]["opening_group"] == "Göring Gambit"


def test_progression_block_merges_themes_on_same_move():
    keys = chess_router_mod.LABELS
    before = Profile(n_games=3, ratings={k: Rating(1335.0) for k in keys})
    after = Profile(
        n_games=4, ratings={**{k: Rating(1335.0) for k in keys},
                            "hanging": Rating(1325.0), "convert": Rating(1348.0)},
        last_game={**{k: GameDelta() for k in keys},
                   "hanging": GameDelta(-10.0, Trial("19.Bg5", 1240.0, 0.0, -10.0)),
                   "convert": GameDelta(-11.0, Trial("19.Bg5", 1240.0, 0.0, -11.0))},
    )
    summary = {"opening": "", "nico_color": "white"}

    block = chess_router_mod._progression_block(before, after, summary)

    assert ("\nGain de matériel 1325 (−10) · Convertir l'avantage 1348 (−11) : "
            "19.Bg5 raté (difficulté ≈1240)") in block
    assert block.count("19.Bg5") == 1


def test_progression_block_mate_with_name():
    keys = chess_router_mod.LABELS
    before = Profile(n_games=3, ratings={k: Rating(1335.0) for k in keys})
    after = Profile(
        n_games=4, ratings={**{k: Rating(1335.0) for k in keys}, "mates": Rating(1355.0)},
        last_game={**{k: GameDelta() for k in keys},
                   "mates": GameDelta(20.0, Trial("31.Qh7#", 1650.0, 1.0, 20.0, "mat d'Anastasia"))},
    )

    block = chess_router_mod._progression_block(before, after, {"opening": "", "nico_color": "white"})

    assert "\nMats 1355 (+20) : 31.Qh7# trouvé (difficulté ≈1650), mat d'Anastasia" in block


def test_normalize_images_result_is_images_text():
    from core.kernel import AriaKernel
    # _normalize n'utilise pas l'état du kernel : pas de construction complète.
    kernel = AriaKernel.__new__(AriaKernel)
    images = [{"path": "/tmp/p1.png", "caption": "Position 1"}]

    out = kernel._normalize({"status": "success", "data": {"text": "t", "images": images}})

    assert out == {"type": "images_text", "images": images, "text": "t"}


# Déroulé des deux coups factices de _run_with_llm_text (Nico noir, 50 % puis 30 % à chaque coup).
_STORY = "➖ Issue inconnue : creux 30 % au coup 19, pic 50 % au coup 17. Tournants : coups 17...Ng4+ (−20 pts) et 19...a6 (−20 pts)."


def _run_with_llm_text(monkeypatch, tmp_path, llm_text):
    """Deux positions critiques, LLM factice rendant llm_text ; deux fiches → bloc Progression."""
    plies = [_ply(1, 17, "Ng4+", "d6", "d7d6"), _ply(3, 19, "a6", "Nf6", "g8f6")]
    analysis = GameAnalysis(
        headers={"White": "Ami", "Black": "staroflexeur", "BlackElo": "1307"},
        nico_color="black", color_source="header", plies=plies,
        critical=[CriticalPosition(kind="a", ply=p, score=p.loss) for p in plies],
    )
    monkeypatch.setattr(chess_router_mod, "analyze", lambda *a: analysis)
    monkeypatch.setattr(chess_router_mod, "render_position", lambda *a, **k: a[3])
    monkeypatch.setattr(chess_router_mod.config, "image_output_dir", str(tmp_path))
    monkeypatch.setattr(chess_router_mod, "write_chess_game", MagicMock())
    llm_exec = MagicMock()
    llm_exec.execute.return_value = {"text": llm_text}
    bridge = MagicMock()
    current = "chess_game_" + hashlib.sha256(b"a7a6a7a6").hexdigest()[:16]
    bridge.load_chess_games.return_value = [_season_game("chess_game_old"), _season_game(current)]
    return ChessExecutionRouter(llm_execution_router=llm_exec, mempalace_bridge=bridge).execute(
        {"op_type": "chess_analysis", "content": "[White \"Ami\"] 1. e4", "metadata": {}}
    )


def test_entries_move_to_captions(monkeypatch, tmp_path, saved):
    monkeypatch.setattr(chess_router_mod.config, "bot_username", "aria_bot")
    llm = ("Partie contre Ami\n\nPosition 1 — Le fou devait parer l'échec.\n\n"
           "Position 2 — Nf6 développait avec tempo.\n\nBilan : solide. Peu d'erreurs.")
    result = _run_with_llm_text(monkeypatch, tmp_path, llm)

    caps = _captions(saved)
    assert caps[0].startswith("Position 1 — coup 17 (noirs) : joué 🔴 17...Ng4+")
    assert caps[0].endswith("\nLe fou devait parer l'échec.")
    assert caps[1].endswith("\nNf6 développait avec tempo.")
    report = _report(saved)
    assert "Position 1 —" not in report and "Position 2 —" not in report
    assert report.startswith(
        f"Partie contre Ami\n{_STORY}\n\nBilan : solide. Peu d'erreurs.\n\n🎯 ")
    assert "\n\n🎮 Progression" in report
    # Sprint 71 : Telegram reçoit la courbe seule, légende = titre + Bilan + lien vers l'échiquier.
    # Sprint 73 : que des chiffres (précision, coups par catégorie, notes par axe), sans Bilan.
    game_hash = hashlib.sha256(b"a7a6a7a6").hexdigest()[:16]
    assert result["text"] == ""
    assert len(result["images"]) == 1 and result["images"][0]["path"].endswith("_curve.png")
    assert result["images"][0]["caption"] == (
        "Partie contre Ami — 19 coups\n🏁 Issue inconnue\n🎯 Précision : toi 0 % (1307)\n"
        "📊 pions : milieu +2.30 au coup 17\ntoi · adversaire\n"
        "📖 Théorie 0 · 0\n💥 Brillants 0 · 0\n🔵 Meilleurs 0 · 0\n✳️ Excellents 0 · 0\n⚪ Bons 0 · 0\n"
        "🩷 Imprécisions 0 · 0\n🔴 Erreurs 1 · 0\n❓ Manqués 1 · 0\n⚫ Gaffes 0 · 0\n"
        "Ouverture — · Tactique — · Stratégie 🔴\nMilieu 🔴 · Finale —\n"
        f"♟ Voir l'analyse : https://t.me/aria_bot?startapp={game_hash}")


def test_missing_entry_keeps_current_behavior(monkeypatch, tmp_path, saved):
    llm = "Partie contre Ami\n\nPosition 1 — Le fou devait parer l'échec.\n\nBilan : solide."
    result = _run_with_llm_text(monkeypatch, tmp_path, llm)

    # Sprint 71 : le Bilan reste en légende de la courbe même en repli.
    assert result["images"][0]["caption"].startswith("Partie contre Ami — 19 coups\n🏁 Issue inconnue\n🎯 Précision : toi 0 % (1307)\n")
    assert _report(saved).startswith(llm.replace("\n", f"\n{_STORY}\n", 1) + "\n\n🎯 ")
    # Repli : légende = ligne factuelle + ligne « Variante : » du code, rien d'autre.
    assert _captions(saved)[0].count("\n") == 1
    assert _captions(saved)[1].endswith("\nVariante : 19...Nf6 attaque pion e4 ; 20.Nf3.")


def test_long_entry_cut_at_last_sentence(monkeypatch, tmp_path, saved):
    long_entry = "Une phrase d'explication assez longue pour remplir. " * 30  # ~1500 car.
    llm = f"Partie contre Ami\nPosition 1 — {long_entry}\nPosition 2 — Court.\nBilan : solide."
    _run_with_llm_text(monkeypatch, tmp_path, llm)

    caption = _captions(saved)[0]
    assert len(caption) <= 1024
    assert caption.endswith("remplir. …")


def test_move_facts_names_unpinned_piece():
    # Partie du run live : le roi quitte la colonne d et libère le fou cloué par la tour.
    fen = "4r3/3k2pp/1ppb1p1n/p7/P1B2PP1/2P4P/1P3K2/2BR4 b - - 0 24"
    assert _move_facts(fen, ["Kc7"], 24, "black") == "24...Kc7 (décloue Bd6)"
    assert "décloue" not in _move_facts(fen, ["g5"], 24, "black")


def test_intent_line_threat_idea_and_self_pin():
    # Partie de référence (sprint 54) : 9.Ba3 chasse Qd6, 9...Qd7 décloue Nc6 mais se met
    # derrière lui sur la diagonale de Bb5 : Nc6 devient cloué sur la dame.
    board = chess.Board()
    plies = []
    for i, san in enumerate("e4 d5 exd5 Qxd5 Nc3 Qd6 Nf3 Nf6 b3 Nc6 Bb5 Bg4 h3 Bh5 O-O e6 Ba3 Qd7".split()):
        color = "white" if i % 2 == 0 else "black"
        plies.append(SimpleNamespace(ply=i, move_number=i // 2 + 1, color=color, san=san, fen_before=board.fen()))
        board.push_san(san)
    p = plies[17]

    line = _intent_line(plies, p)

    assert "9.Ba3 (attaque Qd6)" in line
    assert "met à l'abri Qd6" in line
    assert "décloue Nc6" in line
    assert "défend Nc6" not in line
    assert "Nc6 cloué sur Qd7 (par Bb5)" in line
    assert "temps" not in line
    assert "temps : 3 s" in _intent_line(plies, p, 3.2)



def test_intent_line_broadened_intents_and_maia_trace():
    # Tronçon 01b : intentions élargies sur des coups simples, puis trace Maia après le coup 10.
    def ply(san, move_number=1, played_p=None):
        return SimpleNamespace(ply=0, move_number=move_number, color="white", san=san,
                               fen_before=chess.STARTING_FEN, played_p=played_p)

    assert "développe Nf3" in _intent_line([ply("Nf3")], ply("Nf3"))
    assert "libère Qd1, Bf1" in _intent_line([ply("e4")], ply("e4"))
    # Tronçon 01c : le roque est une intention (run live : 10...O-O-O sans aucun fait).
    castle = SimpleNamespace(ply=0, move_number=4, color="white", san="O-O", played_p=None,
                             fen_before="r1bqk1nr/pppp1ppp/2n5/2b1p3/2B1P3/5N2/PPPP1PPP/RNBQK2R w KQkq - 4 4")
    assert "ton coup : roque" in _intent_line([castle], castle)

    p = ply("e4", move_number=14, played_p=0.123)
    line = _intent_line([p], p, human_line=["e4", "e5", "Nf3"])
    assert "Maia : coup choisi par 12 % des joueurs de ton niveau" in line
    assert "suite probable : 14...e5 15.Nf3 (attaque pion e5)" in line
    early = ply("e4", move_number=10, played_p=0.123)
    assert "Maia" not in _intent_line([early], early, human_line=["e4", "e5", "Nf3"])

def test_move_facts_capture_and_numbering():
    text = _move_facts(chess.STARTING_FEN, ["e4", "e5", "Nf3", "Nc6", "Bb5", "a6", "Bxc6"], 1, "white")

    assert text.startswith("1.e4")
    assert "4.Bxc6 (prend Nc6, cloue pion d7 sur Ke8)" in text


def test_variant_line_capture_and_check():
    """Tronçon 15 : ligne « Variante : » racontée par le code (sorte a, pv_san)."""
    ply = _ply(7, 4, "Bg4", "Bxf7+", "c4f7")
    ply.color = "white"
    ply.fen_before = "rn1qkbnr/ppp2ppp/3p4/4p3/2B1P1b1/5N2/PPPP1PPP/RNBQK2R w KQkq - 2 4"
    ply.pv_san = ["Bxf7+", "Kxf7", "Ng5+"]

    line = _variant_line(CriticalPosition(kind="a", ply=ply, score=20.0))

    assert line == "Variante : 4.Bxf7+ prend pion f7, échec ; 4...Kxf7 reprend ; 5.Ng5+ échec."


def test_caption_error_shows_eval_drop():
    ply = _ply(7, 4, "Bg4", "Bxf7+", "c4f7")
    ply.win_before, ply.win_after, ply.loss = 62.0, 41.0, 21.0
    caption = _caption(1, CriticalPosition(kind="a", ply=ply, score=21.0), [ply])
    assert caption.endswith("évaluation : 62 % → 41 % (−21 pts)")


def test_caption_missed_mate():
    # Sprint 62 : mat raté → « mat en N manqué » à la place de la perte en pts.
    ply = _ply(7, 4, "Bg4", "Bxf7+", "c4f7")
    ply.missed_mate = 2
    caption = _caption(1, CriticalPosition(kind="a", ply=ply, score=20.0), [ply])
    assert caption.endswith("meilleur 🟢 4...Bxf7+, mat en 2 manqué")
    assert "pts" not in caption


def test_caption_only_move_shows_second_best_gap():
    ply = _ply(7, 4, "Bg4", "Bg4", "c8g4")
    ply.win_before, ply.second_gap = 72.0, 24.0
    caption = _caption(1, CriticalPosition(kind="c", ply=ply, score=24.0), [ply])
    assert caption.endswith("2e meilleur coup : 72 % → 48 % (−24 pts)")


def test_multi_games_grouped_answer(monkeypatch, tmp_path):
    def _analysis(white, uci):
        p = _ply(1, 17, "Ng4+", "d6", "d7d6")
        p.uci = uci
        return GameAnalysis(headers={"White": white, "Black": "staroflexeur", "Result": "0-1"},
                            nico_color="black", color_source="header", plies=[p],
                            critical=[CriticalPosition(kind="a", ply=p, score=p.loss)])
    by_white = {"A": _analysis("A", "a7a6"), "B": _analysis("B", "b7b6")}
    monkeypatch.setattr(chess_router_mod, "analyze",
                        lambda text, *a: by_white["A" if '"A"' in text else "B"])
    monkeypatch.setattr(chess_router_mod, "render_position", lambda *a, **k: a[3])
    monkeypatch.setattr(chess_router_mod.config, "image_output_dir", str(tmp_path))
    write_game = MagicMock()
    monkeypatch.setattr(chess_router_mod, "write_chess_game", write_game)
    llm_exec = MagicMock()
    llm_exec.execute.return_value = {"text": "explication"}
    bridge = MagicMock()
    bridge.load_chess_games.return_value = []
    pgn = '[White "A"]\n\n1. e4 e5 0-1\n\n[White "B"]\n\n1. d4 d5 0-1'

    result = ChessExecutionRouter(llm_execution_router=llm_exec, mempalace_bridge=bridge).execute(
        {"op_type": "chess_analysis", "content": pgn, "metadata": {"chat_id": 42}}
    )

    # Sprint 71 : une courbe par partie, légende préfixée ; plus de bloc de texte par partie.
    assert [i["caption"].split("\n")[:2] for i in result["images"]] == [
        ["Partie 1 — explication — 17 coups", "🏁 Victoire (0-1)"],
        ["Partie 2 — explication — 17 coups", "🏁 Victoire (0-1)"]]
    assert result["text"] == ""
    assert write_game.call_count == 2


_GAME_A = '[White "A"]\n\n1. e4 e5 0-1'
_GAME_B = '[White "B"]\n\n1. d4 d5 0-1'
_HASH_A = hashlib.sha256(b"e2e4e7e5").hexdigest()[:16]


def _duplicate_router(monkeypatch, tmp_path, games):
    """Router dont le palace contient `games` ; retourne (router, analyze, write, llm)."""
    def _analysis(text, *a):
        p = _ply(1, 17, "Ng4+", "d6", "d7d6")
        return GameAnalysis(headers={"White": "A" if '"A"' in text else "B", "Black": "staroflexeur"},
                            nico_color="black", color_source="header", plies=[p],
                            critical=[CriticalPosition(kind="a", ply=p, score=p.loss)])
    analyze = MagicMock(side_effect=_analysis)
    write_game = MagicMock()
    monkeypatch.setattr(chess_router_mod, "analyze", analyze)
    monkeypatch.setattr(chess_router_mod, "render_position", lambda *a, **k: a[3])
    monkeypatch.setattr(chess_router_mod.config, "image_output_dir", str(tmp_path))
    monkeypatch.setattr(chess_router_mod, "write_chess_game", write_game)
    # Fiches réduites à la détection de doublon : pas de moyennes de centipions (sprint 78).
    monkeypatch.setattr(chess_router_mod, "cp_stats", lambda games: {})
    llm_exec = MagicMock()
    llm_exec.execute.return_value = {"text": "explication"}
    bridge = MagicMock()
    # Sprint 57 : toute fiche réelle porte `n_plies` (catégorie de la ligne 🏅).
    bridge.load_chess_games.return_value = [{"n_plies": 1, **g} for g in games]
    router = ChessExecutionRouter(llm_execution_router=llm_exec, mempalace_bridge=bridge)
    return router, analyze, write_game, llm_exec


def test_known_game_answers_without_analysis(monkeypatch, tmp_path):
    fiche = {"id": f"chess_game_{_HASH_A}", "opponent": "X", "timestamp": "2026-10-31T08:00:00+00:00"}
    router, analyze, write_game, llm_exec = _duplicate_router(monkeypatch, tmp_path, [fiche])

    # En-têtes différents, mêmes coups : même partie.
    result = router.execute({"content": '[White "Autre"]\n\n1. e4 e5 1-0', "metadata": {}})

    assert result == {"text": "Cette partie contre X a déjà été envoyée le 2026-10-31."}
    analyze.assert_not_called()
    write_game.assert_not_called()
    llm_exec.execute.assert_not_called()


def test_new_game_keeps_pipeline(monkeypatch, tmp_path):
    fiche = {"id": "chess_game_autre", "opponent": "X", "timestamp": "2026-10-31T08:00:00+00:00"}
    router, analyze, write_game, llm_exec = _duplicate_router(monkeypatch, tmp_path, [fiche])

    result = router.execute({"content": _GAME_A, "metadata": {}})

    analyze.assert_called_once()
    write_game.assert_called_once()
    assert len(result["images"]) == 1


def test_multi_games_known_and_repeated(monkeypatch, tmp_path):
    fiche = {"id": f"chess_game_{_HASH_A}"}
    router, analyze, write_game, _ = _duplicate_router(monkeypatch, tmp_path, [fiche])

    # Partie 1 connue, partie 2 nouvelle, partie 3 = partie 2.
    result = router.execute({"content": f"{_GAME_A}\n\n{_GAME_B}\n\n{_GAME_B}", "metadata": {}})

    assert analyze.call_count == 1
    assert write_game.call_count == 1
    assert result["text"] == "Partie 1 — déjà envoyée\n\nPartie 3 — déjà envoyée"
    assert [i["caption"].split("\n")[:2] for i in result["images"]] == [
        ["Partie 2 — explication — 17 coups", "🏁 Issue inconnue"]]


def test_multi_games_all_known_text_only(monkeypatch, tmp_path):
    fiche = {"id": f"chess_game_{_HASH_A}"}
    router, analyze, _, llm_exec = _duplicate_router(monkeypatch, tmp_path, [fiche])

    result = router.execute({"content": f"{_GAME_A}\n\n{_GAME_A}", "metadata": {}})

    assert result["text"] == "Partie 1 — déjà envoyée\n\nPartie 2 — déjà envoyée"
    assert result["images"] == []
    analyze.assert_not_called()
    llm_exec.execute.assert_not_called()


def test_known_game_without_clock_reanalyzed_when_pgn_has_clock(monkeypatch, tmp_path):
    # Sprint 51 : fiche sans horloge + PGN avec %clk → réanalyse, date d'origine gardée.
    fiche = {"id": f"chess_game_{_HASH_A}", "opponent": "X", "timestamp": "2026-10-31T08:00:00+00:00",
             "plies_json": json.dumps([{"uci": "e2e4", "clock": None}, {"uci": "e7e5"}])}
    router, analyze, write_game, _ = _duplicate_router(monkeypatch, tmp_path, [fiche])

    router.execute({"content": '[White "A"]\n\n1. e4 { [%clk 0:09:58] } e5 { [%clk 0:09:57] } 0-1',
                    "metadata": {}})
    analyze.assert_called_once()
    assert write_game.call_args.kwargs["timestamp"] == "2026-10-31T08:00:00+00:00"

    # Même fiche, PGN sans horloge : toujours un doublon.
    analyze.reset_mock()
    result = router.execute({"content": _GAME_A, "metadata": {}})
    assert result == {"text": "Cette partie contre X a déjà été envoyée le 2026-10-31."}
    analyze.assert_not_called()


def test_same_game_prefix_and_opponent():
    # Sprint 56 : début exact des coups + adversaire de la fiche parmi les joueurs.
    fiche = {"opponent": "Amateurspoeler", "plies_json": json.dumps([{"uci": "e2e4"}, {"uci": "e7e5"}])}
    assert chess_router_mod._same_game(fiche, ["e2e4", "e7e5", "g1f3"], {"amateurspoeler", "staroflexeur"})
    assert not chess_router_mod._same_game(fiche, ["e2e4", "e7e5", "g1f3"], {"autre", "staroflexeur"})


_LONG_FICHE = {"id": "chess_game_long", "opponent": "A", "timestamp": "2026-10-31T08:00:00+00:00",
               "plies_json": json.dumps([{"uci": "e2e4"}, {"uci": "e7e5"}, {"uci": "g1f3"}])}


def test_truncated_game_is_duplicate(monkeypatch, tmp_path):
    # PGN coupé plus tôt qu'une fiche connue du même adversaire : doublon, pas d'analyse.
    router, analyze, write_game, llm_exec = _duplicate_router(monkeypatch, tmp_path, [_LONG_FICHE])

    result = router.execute({"content": _GAME_A, "metadata": {}})

    assert result == {"text": "Cette partie contre A a déjà été envoyée le 2026-10-31."}
    analyze.assert_not_called()
    write_game.assert_not_called()


def test_completed_game_replaces_truncated_fiche(monkeypatch, tmp_path):
    # PGN plus long qu'une fiche connue : analyse, date d'origine gardée, ancienne fiche supprimée.
    short = {**_LONG_FICHE, "id": "chess_game_short", "plies_json": json.dumps([{"uci": "e2e4"}])}
    router, analyze, write_game, _ = _duplicate_router(monkeypatch, tmp_path, [short])
    delete = MagicMock()
    monkeypatch.setattr(chess_router_mod, "delete_chess_games", delete)

    router.execute({"content": _GAME_A, "metadata": {}})

    analyze.assert_called_once()
    assert write_game.call_args.kwargs["timestamp"] == "2026-10-31T08:00:00+00:00"
    delete.assert_called_once_with(["chess_game_short"])


def test_goring_consigne_gives_the_gambit_idea(monkeypatch, tmp_path):
    # Le plan d'un Göring vient de l'idée du gambit, pas de la reprise du pion (Scotch).
    plies = [_ply(1, 17, "Ng4+", "d6", "d7d6")]
    analysis = GameAnalysis(headers={"White": "staroflexeur", "Black": "Ami"}, nico_color="white",
                            color_source="header", plies=plies, critical=[])
    real_summarize = chess_router_mod.summarize
    monkeypatch.setattr(chess_router_mod, "summarize",
                        lambda a: {**real_summarize(a), "opening_group": "Göring Gambit"})
    monkeypatch.setattr(chess_router_mod, "analyze", lambda *a: analysis)
    monkeypatch.setattr(chess_router_mod, "write_chess_game", MagicMock())
    monkeypatch.setattr(chess_router_mod.config, "image_output_dir", str(tmp_path))
    llm_exec = MagicMock()
    llm_exec.execute.return_value = {"text": "explication"}
    bridge = MagicMock()
    bridge.load_chess_games.return_value = []

    ChessExecutionRouter(llm_execution_router=llm_exec, mempalace_bridge=bridge).execute(
        {"op_type": "chess_analysis", "content": "[White \"staroflexeur\"] 1. e4", "metadata": {}}
    )

    content = llm_exec.execute.call_args.args[0]["content"]
    assert "colonnes c et d et les diagonales a1-h8 et a2-g8" in content
    assert "c'est la Scotch normale" in content


# Position avant 20.Bd8 (La_Bagouze – Mama_dor_de_pene, 2026-11-05).
_TRAP_FEN = "r1b2k1r/4bppp/p1p1p1q1/B1N2n2/4N3/7P/2P2PP1/R2Q1RK1 w - - 9 20"


def _trap_critical(replies):
    ply = _ply(39, 20, "Nd3", "Bb6", "a5b6")
    ply.color = "white"
    ply.fen_before = _TRAP_FEN
    ply.win_before = 60.0
    ply.pv_san = []
    explosive = ExplosiveMove(
        san="Bd8", uci="a5d8", loss=5.0, win_after=55.0, pv_san=["Bd8"], sacrifice=3, forcing=[],
        trap_reply_san="Bxd8", score=10.0, trap_line_san=["Bxd8", "Qxd8#"], replies=replies,
        evidence="mate", trap_end_fen=_TRAP_FEN, trap_end_win=100.0, expected=70.0, best_expected=60.0,
    )
    return CriticalPosition(kind="d", ply=ply, score=10.0, explosive=explosive)


_BXD8_MATE = {"san": "Bxd8", "p": 0.36, "line_san": ["Bxd8", "Qxd8#"], "win": 100.0}
_KG8_CALM = {"san": "Kg8", "p": 0.30, "line_san": ["Kg8", "Nd3", "e5"], "win": 55.0}


def test_trap_line_with_mate():
    line = _variant_line(_trap_critical([_BXD8_MATE, _KG8_CALM]))
    assert "\nPiège : 20.Bd8!? Si 20...Bxd8 (36 %), 21.Qxd8#. Sinon, pas de mat." in line


def test_trap_line_other_mate_drops_otherwise():
    other = {**_KG8_CALM, "line_san": ["Kg8", "Qd8#"]}
    assert "21.Qxd8#.\n" in _variant_line(_trap_critical([_BXD8_MATE, other])) + "\n"


def test_trap_line_without_mate():
    reply = {"san": "Kg8", "p": 0.40, "line_san": ["Kg8", "Nd3", "e5"], "win": 80.0}
    line = _variant_line(_trap_critical([reply]))
    assert "\nPiège : 20.Bd8!? Si 20...Kg8 (40 %), 21.Nd3 e5, 80 % pour toi." in line


def test_trap_position_llm_writes_plan_only(monkeypatch, tmp_path):
    critical = _trap_critical([_BXD8_MATE, _KG8_CALM])
    analysis = GameAnalysis(headers={}, nico_color="white", color_source="header",
                            plies=[critical.ply], critical=[critical])
    monkeypatch.setattr(chess_router_mod, "analyze", lambda *a: analysis)
    monkeypatch.setattr(chess_router_mod.config, "image_output_dir", str(tmp_path))
    monkeypatch.setattr(chess_router_mod, "write_chess_game", MagicMock())
    llm_exec = MagicMock()
    llm_exec.execute.return_value = {"text": "explication"}
    bridge = MagicMock()
    bridge.load_chess_games.return_value = []

    ChessExecutionRouter(llm_execution_router=llm_exec, mempalace_bridge=bridge).execute(
        {"op_type": "chess_analysis", "content": "1. e4", "metadata": {}}
    )

    content = llm_exec.execute.call_args.args[0]["content"]
    assert "Position 1 (piège affiché)" in content
    assert "sans parler du piège ni de mat" in content
    assert "explosif 20.Bd8" not in content
    assert "pour chaque occasion explosive" not in content


def _run_lost_game(monkeypatch, tmp_path):
    """Une position critique, partie perdue dans une ouverture connue ; renvoie (résultat, appel LLM)."""
    plies = [_ply(1, 17, "Ng4+", "d6", "d7d6")]
    analysis = GameAnalysis(
        headers={"White": "Ami", "Black": "staroflexeur", "Result": "1-0", "Opening": "Dutch Defense"},
        nico_color="black", color_source="header", plies=plies,
        critical=[CriticalPosition(kind="a", ply=plies[0], score=20.0)],
    )
    monkeypatch.setattr(chess_router_mod, "analyze", lambda *a: analysis)
    monkeypatch.setattr(chess_router_mod, "render_position", lambda *a, **k: a[3])
    monkeypatch.setattr(chess_router_mod.config, "image_output_dir", str(tmp_path))
    monkeypatch.setattr(chess_router_mod, "write_chess_game", MagicMock())
    llm_exec = MagicMock()
    llm_exec.execute.return_value = {"text": "Partie contre Ami\nPosition 1 — Plan : viser e4.\nBilan : à travailler."}
    bridge = MagicMock()
    current = "chess_game_" + hashlib.sha256(b"a7a6").hexdigest()[:16]
    bridge.load_chess_games.return_value = [_season_game("chess_game_old"), _season_game(current)]
    result = ChessExecutionRouter(llm_execution_router=llm_exec, mempalace_bridge=bridge).execute(
        {"op_type": "chess_analysis", "content": "[White \"Ami\"] 1. e4", "metadata": {}}
    )
    return result, llm_exec.execute.call_args[0][0]


def test_story_goes_to_llm_and_above_the_bilan(monkeypatch, tmp_path, saved):
    _, delegated = _run_lost_game(monkeypatch, tmp_path)

    assert "Déroulé (données) : 📉 Défaite : " in delegated["content"]
    # Ordre : titre, déroulé, bilan, 🎯, Progression.
    text = _report(saved)
    assert text.startswith("Partie contre Ami\n📉 Défaite : ")
    assert text.index("Bilan :") < text.index("🎯") < text.index("🎮 Progression")


def test_material_line_names_pieces_and_pawns():
    # Position du coup 35 de la partie du run live : tour contre cavalier, 3 pions contre 4.
    fen = "5r1k/1P4pp/8/2Pp4/8/6P1/5q1P/3Q1N1K b - - 1 35"
    assert chess_router_mod._material_line(fen, "black") == "matériel : Nico R contre N, 3 pions contre 4"
    assert chess_router_mod._material_line(fen, "white") == "matériel : Nico N contre R, 4 pions contre 3"
    # Une pièce sans contrepartie ; pions égaux : rien à leur sujet.
    fen = "4k3/8/8/8/8/8/8/3QK3 w - - 0 1"
    assert chess_router_mod._material_line(fen, "white") == "matériel : Nico Q de plus"
    assert chess_router_mod._material_line(fen, "black") == "matériel : Nico Q de moins"


def test_error_caption_compares_both_lines():
    """Sprint 50 : une erreur montre les deux suites et où chacune mène, écrit par le code."""
    # Position du coup 35 de la partie du run live : la dame prend le cavalier, puis les dames partent.
    ply = _ply(0, 35, "Qxf1+", "Qxc5", "f2c5")
    ply.fen_before = "5r1k/1P4pp/8/2Pp4/8/6P1/5q1P/3Q1N1K b - - 1 35"
    ply.win_before, ply.win_after = 82.0, 11.0
    critical = CriticalPosition(kind="a", ply=ply, score=71.0,
                                best_line_san=["Qxc5", "h4"],
                                played_line_san=["Qxf1+", "Qxf1", "Rxf1+", "Kg2"])
    assert chess_router_mod._variant_line(critical) == (
        "Meilleur coup : 🟢 35...Qxc5 prend pion c5 ; 36.h4.\n"
        "  → matériel : Nico R contre N, 82 % de gain\n"
        "Ton coup : 🔴 35...Qxf1+ prend Nf1, échec, attaque Qd1 ; 36.Qxf1 reprend, attaque Rf8 ; "
        "36...Rxf1+ reprend, échec ; 37.Kg2 attaque Rf1.\n"
        "  → matériel : Nico R de plus, 3 pions contre 4, 11 % de gain"
    )


def _colors_analysis():
    """Erreur, piège, explosif, coup meilleur, coup correct, coup « good »."""
    plies = [_ply(i, 10 + i, "Nf3", "d6", "d7d6") for i in range(6)]
    for p, (loss, quality) in zip(plies, [(30.0, "mistake"), (0.0, "best"), (0.0, "best"),
                                          (0.0, "best"), (1.0, "correct"), (3.0, "good")]):
        p.loss, p.quality, p.win_before = loss, quality, 50.0
    def explosive(replies):
        return ExplosiveMove(san="Bd8", uci="a5d8", loss=5.0, win_after=55.0, pv_san=["Bd8"], sacrifice=3,
                             forcing=[], trap_reply_san="Bxd8", score=1.0, replies=replies)

    trap = explosive([{"san": "Bxd8", "p": 0.5, "line_san": ["Bxd8"], "win": 99.0}])
    analysis = GameAnalysis(headers={}, nico_color="black", color_source="header", plies=plies, explosive=[
        CriticalPosition(kind="d", ply=plies[1], score=1.0, explosive=trap),
        CriticalPosition(kind="d", ply=plies[2], score=1.0, explosive=explosive([])),
    ])
    return analysis


def test_point_colors_follow_each_move():
    """Sprint 50 : erreur en dégradé, piège en cyan, explosif en orange ; sprint 51 : meilleur
    coup en bleu (flèche du coup joué), correct en blanc, sinon neutre."""
    assert CURVE_BEST == PLAYED_ARROW[:3] and CURVE_CORRECT == (255, 255, 255)
    assert chess_router_mod._point_colors(_colors_analysis()) == [
        error_arrow(30.0)[:3], TRAP_ARROW[:3], ALT_ARROW[:3], CURVE_BEST, CURVE_CORRECT, CURVE_NEUTRAL,
        CURVE_NEUTRAL,
    ]


def test_marks_key_counts_both_sides():
    """Sprint 51 : clé des pastilles avec comptes toi / adversaire ; explosif et piège pour Nico seul."""
    summary = {"nico_best": 23, "opponent_best": 22, "nico_correct": 31, "opponent_correct": 32,
               "nico_inaccuracy": 1, "opponent_inaccuracy": 0, "nico_mistake": 0, "opponent_mistake": 1,
               "nico_blunder": 0, "opponent_blunder": 0}
    assert chess_router_mod._marks_key(summary, _colors_analysis()) == (
        "🔵 meilleur 23 / 22 · ⚪ correct 31 / 32 · 🩷 imprécision 1 / 0 · 🔴 erreur 0 / 1 · "
        "⚫ gaffe 0 / 0 · 🟠 explosif / brillant 1 · 🩵 piège 1 · 🟢 meilleur coup du moteur")


def test_conversion_line_and_miniature_before_curve(monkeypatch, tmp_path, saved):
    """Sprint 51 : partie perdue après 12 coups à 85 % : ligne Conversion sous le déroulé,
    miniature de l'idée principale juste avant la courbe."""
    from tests.chess_coach.test_conversion import conversion_plies
    plies = conversion_plies()
    analysis = GameAnalysis(headers={"White": "staroflexeur", "Black": "Ami", "Result": "0-1"},
                            nico_color="white", color_source="header", plies=plies, critical=[])
    monkeypatch.setattr(chess_router_mod, "analyze", lambda *a: analysis)
    monkeypatch.setattr(chess_router_mod, "render_position", lambda *a, **k: a[3])
    monkeypatch.setattr(chess_router_mod.config, "image_output_dir", str(tmp_path))
    monkeypatch.setattr(chess_router_mod, "write_chess_game", MagicMock())
    llm_exec = MagicMock()
    llm_exec.execute.return_value = {"text": "Partie contre Ami\nBilan : à travailler."}
    bridge = MagicMock()
    bridge.load_chess_games.return_value = []

    result = ChessExecutionRouter(llm_execution_router=llm_exec, mempalace_bridge=bridge).execute(
        {"op_type": "chess_analysis", "content": "1. e4", "metadata": {}})

    lines = _report(saved).split("\n")
    assert lines[1].startswith("📉 Défaite")
    assert lines[2].startswith("🔄 Conversion : 12 coups à 80 % ou plus")
    assert "Conversion (données) : 🔄 Conversion" in llm_exec.execute.call_args.args[0]["content"]
    assert _captions(saved) == [
        "Conversion — coup 3 : idée répétée 🟢 3.Kd2 (activer le roi), proposée 3 fois ; joué ⚪ 3.b3"]
    assert len(result["images"]) == 1
    assert result["images"][0]["caption"].startswith("Partie contre Ami — 12 coups\n🏁 Défaite (0-1)\n🎯 Précision : toi 100 % · adversaire 100 %\n")


def test_game_without_clock_forbids_time_talk(monkeypatch, tmp_path, saved):
    """Sprint 51 : sans horloge, pas de ligne Temps et consigne interdisant la cause « temps »."""
    _, delegated = _run_lost_game(monkeypatch, tmp_path)

    assert "aucune donnée de pendule : ne parle pas de gestion du temps" in delegated["content"]
    assert "Temps (données)" not in delegated["content"]
    assert "⏱️" not in _report(saved)


def test_long_think_outside_critical_gets_image_and_caption(monkeypatch, tmp_path, saved):
    """Sprint 51 : réflexion de 54 s hors position critique → Position 2 numérotée à la suite,
    légende « en 54 s », entrée LLM « Pour jouer vite : »."""
    plies = [_ply(1, 17, "Ng4+", "d6", "d7d6"), _ply(3, 18, "a6", "Nf6", "g8f6")]
    plies[0].clock, plies[1].clock = 590.0, 536.0
    analysis = GameAnalysis(
        headers={"White": "Ami", "Black": "staroflexeur", "TimeControl": "600"},
        nico_color="black", color_source="header", plies=plies,
        critical=[CriticalPosition(kind="a", ply=plies[0], score=20.0)],
    )
    monkeypatch.setattr(chess_router_mod, "analyze", lambda *a: analysis)
    monkeypatch.setattr(chess_router_mod, "render_position", lambda *a, **k: a[3])
    monkeypatch.setattr(chess_router_mod.config, "image_output_dir", str(tmp_path))
    monkeypatch.setattr(chess_router_mod, "write_chess_game", MagicMock())
    llm_exec = MagicMock()
    llm_exec.execute.return_value = {"text": "Partie contre Ami\nPosition 1 — Plan : viser e4.\n"
                                             "Position 2 — Pour jouer vite : jouer Nf6.\nBilan : ok."}
    bridge = MagicMock()
    bridge.load_chess_games.return_value = []

    ChessExecutionRouter(llm_execution_router=llm_exec, mempalace_bridge=bridge).execute(
        {"op_type": "chess_analysis", "content": "1. e4", "metadata": {}})

    content = llm_exec.execute.call_args.args[0]["content"]
    assert "Position 2 (réflexion longue de 54 s) — coup 18 :" in content
    assert "de Position 1 à Position 2, aucune omise" in content
    assert "« Pour jouer vite : »" in content
    assert "Temps (données) : ⏱️ Temps : toi 32,0 s par coup." in content
    captions = _captions(saved)
    assert len(captions) == 2
    assert captions[1].startswith("Position 2 — coup 18 (noirs) : joué 🔴 18...a6 en 54 s, meilleur 🟢 18...Nf6")
    assert captions[1].endswith("Pour jouer vite : jouer Nf6.")
    assert "⏱️ Temps : toi 32,0 s par coup. Réflexions de 20 s ou plus : 18...a6 54 s." in _report(saved)


def test_moves_line_shows_both_official_elo():
    """Sprint 52 : Elo officiel de chaque camp entre parenthèses sur la ligne 🎯."""
    summary = {"accuracy": 84.2, "accuracy_opponent": 79.0, "elo_nico": 1354, "elo_opponent": 1332,
               "nico_best": 23, "opponent_best": 22, "nico_correct": 31, "opponent_correct": 32,
               "nico_inaccuracy": 1, "opponent_inaccuracy": 0, "nico_mistake": 0, "opponent_mistake": 1,
               "nico_blunder": 0, "opponent_blunder": 0, "nico_moves": 55, "opponent_moves": 55,
               "brilliant_moves": None, "best_move": None, "worst_move": None}
    line = chess_router_mod._moves_line(summary, _colors_analysis())
    assert line.startswith("🎯 Précision : toi 84 % (1354) · adversaire 79 % (1332)\n")


def test_moves_line_shows_repertoire_and_bad_habit():
    """Sprint 69 : ligne 📚 (Nico sort de son répertoire) puis ligne ❗ (coup habituel qui perd)."""
    from chess_coach.analysis import RepertoireFacts
    summary = {"accuracy": None, "nico_best": 1, "opponent_best": 1, "nico_correct": 0, "opponent_correct": 0,
               "nico_inaccuracy": 0, "opponent_inaccuracy": 0, "nico_mistake": 0, "opponent_mistake": 0,
               "nico_blunder": 0, "opponent_blunder": 0, "nico_moves": 5, "opponent_moves": 5,
               "brilliant_moves": None, "best_move": None, "worst_move": None}
    analysis = _colors_analysis()
    last, exit_ply, bad = _ply(6, 4, "c3", "c3", "c2c3"), _ply(8, 5, "Bc4", "Nxc3", "b1c3"), _ply(8, 5, "d5", "a3", "a2a3")
    for p in (last, exit_ply, bad):
        p.color = "white"
    bad.loss = 16.4
    analysis.nico_color = "white"
    analysis.repertoire = RepertoireFacts(last=last, last_games=77, exit=exit_ply, exit_games=1,
                                          usual_san="Nxc3", usual_games=40, bad=[(bad, 9)])
    lines = chess_router_mod._moves_line(summary, analysis).split("\n")
    assert ("📚 Répertoire suivi jusqu'à 4.c3 (77 parties) ; tu en sors au coup 5 : 5.Bc4 au lieu de 5.Nxc3 "
            "(joué 40 fois)") in lines
    assert "❗ 5.d5, ton coup habituel ici (9 parties), perd 16 pts ; meilleur 5.a3" in lines


def test_missed_line_lists_unpunished_errors_and_explosives():
    """Sprint 57 : ligne 🔎 = erreurs adverses non punies puis explosifs ; absente sans occasion."""
    analysis = _colors_analysis()
    plies = analysis.plies
    for p in plies:
        p.loss = 0.0
    # Erreur adverse (blancs) au demi-coup 2, réponse de Nico à perte ≥ 10 : non punie.
    plies[2].color, plies[2].move_number, plies[2].san, plies[2].loss = "white", 13, "Bg4", 25.0
    plies[3].move_number, plies[3].san, plies[3].best_san, plies[3].loss = 13, "a6", "Qb6", 12.0
    plies[1].move_number, plies[1].san = 12, "Nc6"
    analysis.explosive = analysis.explosive[:1]
    analysis.explosive[0].explosive.expected = 10.0  # gain 10 ≥ 5 : pas un pari
    assert chess_router_mod._missed_line(analysis) == (
        "🔎 Occasions manquées : erreur adverse non punie 13.Bg4? (joué 13...a6, meilleur 13...Qb6)"
        " · explosif 12...Bd8!? (joué 12...Nc6)")
    # Tronçon 05 : un explosif pari (gain < 5) est exclu de la ligne.
    analysis.explosive[0].explosive.expected = 2.0
    assert chess_router_mod._missed_line(analysis) == (
        "🔎 Occasions manquées : erreur adverse non punie 13.Bg4? (joué 13...a6, meilleur 13...Qb6)")
    plies[3].loss = 5.0
    analysis.explosive = []
    assert chess_router_mod._missed_line(analysis) is None


def test_rank_line_gives_category_day_and_opening_ranks():
    """Sprint 55 / 57 : rang dans la catégorie (cadence × longueur), du jour et de l'ouverture
    (groupe + couleur) ; un segment jour ou ouverture qui porte sur 1 partie est omis."""
    caro = {"opening": "Caro-Kann Defense", "opening_group": "Caro-Kann Defense", "nico_color": "white",
            "time_control": "600", "n_plies": 60}
    games = [
        {**caro, "accuracy": 95.0, "date": "2026.11.08"},
        {**caro, "accuracy": 80.0, "date": "2026.11.09"},
        {**caro, "accuracy": 85.0, "timestamp": "2026-11-09T10:00:00"},
        {**caro, "nico_color": "black", "accuracy": 99.0, "date": "2026.11.09", "n_plies": 90},
        {"opening": "Scotch Game", "nico_color": "white", "accuracy": 70.0, "date": "2026.11.07",
         "time_control": "180+2", "n_plies": 30},
    ]
    summary = {**caro, "accuracy": 85.0, "date": "2026.11.09"}
    # La partie longue (99 %) et la Scotch en blitz sont hors catégorie : 2e sur 3, pas 3e sur 5.
    assert _rank_line(summary, games) == (
        "🏅 Précision 85 % : 2e sur 3 en rapide, partie moyenne (26-40 coups) · 2e sur 3 aujourd'hui"
        " · 2e sur 3 en Caro-Kann Defense (blancs)")
    # Seule de sa catégorie, du jour et des Scotch Game en blancs : le segment catégorie reste.
    scotch = games[-1]
    assert _rank_line(scotch, games) == "🏅 Précision 70 % : 1re sur 1 en blitz, partie courte (≤ 25 coups)"


def test_moves_line_flags_suspect_opponent_accuracy():
    """Sprint 56 : ligne ⚠️ si précision adverse ≥ 95 % sur ≥ 20 coups adverses, sinon rien."""
    base = {"accuracy": 84.2, "accuracy_opponent": 99.0, "elo_nico": 1354, "elo_opponent": 1698,
            "nico_best": 20, "opponent_best": 25, "nico_correct": 5, "opponent_correct": 2,
            "nico_inaccuracy": 1, "opponent_inaccuracy": 0, "nico_mistake": 0, "opponent_mistake": 0,
            "nico_blunder": 0, "opponent_blunder": 0, "nico_moves": 27, "opponent_moves": 27,
            "brilliant_moves": None, "best_move": None, "worst_move": None}
    line = chess_router_mod._moves_line(base, _colors_analysis())
    assert line.split("\n")[1] == "⚠️ Précision adverse 99 % sur 27 coups (1698 Elo) : à surveiller"
    for change in ({"opponent_moves": 15}, {"accuracy_opponent": 90.0}):
        assert "⚠️" not in chess_router_mod._moves_line({**base, **change}, _colors_analysis())


# Sprint 61, tronçon 02 : cas de référence (BaguetteChaussette – miguel_tomazii, après 11...Nxb4).
_POINT_FEN = "r1b1k2r/1pq1bppp/p4n2/3p4/1n1P4/3B1N2/2P1QPPP/RNB1R1K1 w kq - 0 12"
_POINT_LINE = ["Qxe7+", "Qxe7", "Rxe7+", "Kxe7", "Ba3", "a5", "Bxb4+"]


def _point_critical():
    """Erreur de Nico au coup 12 avec pointe 14.Ba3 et une défense a5 réfutée."""
    from chess_coach.combination import point_of
    ply = _ply(0, 12, "Bd2", "Qxe7+", "e2e7")
    ply.color, ply.fen_before, ply.uci, ply.pv_san = "white", _POINT_FEN, "c1d2", list(_POINT_LINE)
    critical = CriticalPosition(kind="a", ply=ply, score=30.0, best_line_san=list(_POINT_LINE),
                                played_line_san=["Bd2", "Nxd3"])
    critical.point = point_of(_POINT_FEN, _POINT_LINE, "white")
    critical.defenses = [{"san": "a5", "p": 0.93, "line_san": ["a5", "Bxb4+", "Kd7", "Ne5+", "Ke6"],
                          "recapture": ("axb4", "Rxa8")}]
    return critical


def test_move_facts_names_new_absolute_pin():
    text = _move_facts(_POINT_FEN, _POINT_LINE[:5], 12, "white")

    assert "14.Ba3 (attaque Nb4, cloue Nb4 sur Ke7)" in text


def test_variant_line_gives_point_and_refuted_defense():
    line = _variant_line(_point_critical())

    assert ("Pointe : 14.Ba3 cloue Nb4 sur Ke7 (roi amené par 13...Kxe7 ; 12.Qxe7+ a pris Be7, "
            "défenseur de Nb4), 15.Bxb4+ gagne Nb4.") in line
    assert "Si 14...a5 (93 %) : 15.Bxb4+ Kd7 16.Ne5+ Ke6 ; si 15...axb4, 16.Rxa8." in line


def test_enriched_gives_point_data_and_consigne(monkeypatch, tmp_path, saved):
    critical = _point_critical()
    analysis = GameAnalysis(headers={"White": "staroflexeur"}, nico_color="white", color_source="header",
                            plies=[critical.ply], critical=[critical])
    monkeypatch.setattr(chess_router_mod, "analyze", lambda *a: analysis)
    monkeypatch.setattr(chess_router_mod, "render_position", lambda *a, **k: a[3])
    monkeypatch.setattr(chess_router_mod.config, "image_output_dir", str(tmp_path))
    monkeypatch.setattr(chess_router_mod, "write_chess_game", MagicMock())
    llm_exec = MagicMock()
    llm_exec.execute.return_value = {"text": "explication"}
    bridge = MagicMock()
    bridge.load_chess_games.return_value = []

    result = ChessExecutionRouter(llm_execution_router=llm_exec, mempalace_bridge=bridge).execute(
        {"op_type": "chess_analysis", "content": "1. e4", "metadata": {}}
    )

    content = llm_exec.execute.call_args.args[0]["content"]
    assert "  pointe (données) : 14.Ba3 cloue Nb4 sur Ke7" in content
    assert "  défenses réfutées (données) : Si 14...a5 (93 %)" in content
    assert "[Consigne : pour chaque position qui a la ligne « pointe (données) »" in content
    caption = _captions(saved)[0]
    assert "Pointe : 14.Ba3 cloue Nb4 sur Ke7" in caption and len(caption) <= 1024


# ── Sprint 63 : question de suivi avec moteur (Stockfish réel) ───────────────

from pathlib import Path

from cognition.cognitive_context import CHESS_ANALYSIS_MARKER
from config import config

STOCKFISH = Path(config.stockfish_path)

_FOLLOWUP_PGN = (
    '[White "staroflexeur"]\n[Black "X"]\n\n1.e4 g6 2.d4 Bg7 3.Nc3 d6 4.Bf4 Nf6 5.e5 dxe5 '
    '6.dxe5 Qxd1+ 7.Rxd1 Nh5 8.Nd5 Kd7 9.e6+ fxe6 10.Nxc7+ *'
)
_FOLLOWUP_TURN = (
    f"Partie contre X\n{CHESS_ANALYSIS_MARKER} — Nico joue les blancs (pseudo dans l'en-tête) :\n"
    "Position 1 (erreur de Nico) — coup 10 :\n  joué 10.Nxc7+, perte 40 pts\n"
    "[Consigne : …]\n\n" + _FOLLOWUP_PGN
)


def _followup(monkeypatch, tmp_path, message):
    monkeypatch.setattr(chess_router_mod.config, "image_output_dir", str(tmp_path))
    monkeypatch.setattr(chess_router_mod, "render_position", lambda *a, **k: a[3])
    bridge = MagicMock()
    bridge.load_conversation_history.return_value = [
        {"role": "user", "content": _FOLLOWUP_TURN}, {"role": "assistant", "content": "analyse"},
    ]
    llm_exec = MagicMock()
    llm_exec.execute.return_value = {"text": "réponse LLM"}
    result = ChessExecutionRouter(llm_execution_router=llm_exec, mempalace_bridge=bridge).execute(
        {"op_type": "chess_followup", "content": message, "metadata": {"chat_id": 42}})
    return result, llm_exec


@pytest.mark.skipif(not STOCKFISH.exists(), reason="Stockfish absent")
def test_followup_move_and_proposed_mate(monkeypatch, tmp_path):
    message = "au coup 10 j'avais mat avec Bb5+ ?"
    result, llm_exec = _followup(monkeypatch, tmp_path, message)
    assert result["text"].startswith("Coup 10 (blancs) : joué 10.Nxc7+")
    assert "10.Bb5+" in result["text"] and "mat en 2" in result["text"]
    assert len(result["images"]) == 1
    content = llm_exec.execute.call_args[0][0]["content"]
    assert message in content and "pièces :" in content
    assert CHESS_ANALYSIS_MARKER not in content


@pytest.mark.skipif(not STOCKFISH.exists(), reason="Stockfish absent")
def test_followup_position_n_same_position(monkeypatch, tmp_path):
    result, _ = _followup(monkeypatch, tmp_path, "position 1 ?")
    assert result["text"].startswith("Coup 10 (blancs) : joué 10.Nxc7+")


def test_followup_unknown_move_without_engine_nor_llm(monkeypatch, tmp_path):
    monkeypatch.setattr(chess_router_mod, "solve", MagicMock(side_effect=AssertionError))
    result, llm_exec = _followup(monkeypatch, tmp_path, "et au coup 40 ?")
    assert result["text"].startswith("Je ne trouve pas cette position dans la partie contre X.")
    llm_exec.execute.assert_not_called()


# Sprint 70 : sortie du répertoire ratée (partie BaguetteCopter – jaypril17, position avant 6.O-O).
_EXIT_FEN = "rnbqkbnr/ppp2pp1/3p3p/8/2B1P3/2p2N2/PP3PPP/RNBQK2R w KQkq - 0 6"


def _exit_ply():
    ply = _ply(10, 6, "O-O", "Bxf7+", "c4f7")
    ply.color, ply.uci, ply.fen_before = "white", "e1g1", _EXIT_FEN
    ply.win_before, ply.win_after, ply.loss = 65.0, 57.0, 8.0
    return ply


def _exit_rep(exit_ply, nico_exit, explosive_san=None):
    from chess_coach.analysis import RepertoireFacts
    last = _ply(9, 5, "h6", "h6", "h7h6")
    return RepertoireFacts(last=last, last_games=4, exit=exit_ply, exit_games=0, usual_san="Qb3", usual_games=3,
                           nico_exit=nico_exit, missed=True, exit_explosive_san=explosive_san)


def test_repertoire_line_nico_exit_missed_with_explosive():
    ply = _exit_ply()
    line = chess_router_mod._repertoire_lines(_exit_rep(ply, ply, "Nxc3"), "white")[0]
    assert line == ("📚 Répertoire suivi jusqu'à 5...h6 (4 parties) ; tu en sors au coup 6 : 6.O-O au lieu de "
                    "6.Qb3 (joué 3 fois) ; meilleur 6.Bxf7+ ; explosif 6.Nxc3!?")


def test_repertoire_line_opponent_exit_missed_reply():
    opp = _ply(5, 3, "Nc6", "Nc6", "b8c6")
    reply = _ply(6, 4, "Nc3", "exd5", "e4d5")
    reply.color, reply.uci = "white", "b1c3"
    rep = _exit_rep(opp, reply)
    rep.usual_san = None
    line = chess_router_mod._repertoire_lines(rep, "white")[0]
    assert line.endswith("(jamais vu) ; tu as répondu 4.Nc3, meilleur 4.exd5")


def test_repertoire_line_not_missed_unchanged():
    ply = _exit_ply()
    rep = _exit_rep(ply, ply, "Nxc3")
    rep.missed = False
    assert chess_router_mod._repertoire_lines(rep, "white")[0].endswith("6.O-O au lieu de 6.Qb3 (joué 3 fois)")


def test_variant_line_exit_explosive_with_king_hunt():
    explosive = ExplosiveMove(
        san="Nxc3", uci="b1c3", loss=2.0, win_after=63.0, pv_san=["Nxc3"], sacrifice=0, forcing=[],
        trap_reply_san="Nf6", score=5.0, trap_line_san=["Nf6"], replies=[],
        evidence="material", trap_end_fen=_EXIT_FEN, trap_end_win=63.0, expected=63.0, best_expected=60.0,
    )
    critical = CriticalPosition(
        kind="d", ply=_exit_ply(), score=8.0, explosive=explosive,
        best_line_san=["Bxf7+", "Kxf7", "Ne5+", "Kf6", "Qf3+", "Kxe5", "Qf7", "Nf6", "f4+", "Kd4"],
        played_line_san=["O-O", "Nc6", "Nxc3", "Nf6"],
        hunt={"checks": [0, 2, 4, 8], "from": "e8", "to": "d4", "sacrificed": ["fou", "cavalier"]},
    )
    line = _variant_line(critical)
    assert "Variante : 6.Nxc3" in line
    assert "Meilleur coup : 🟢 6.Bxf7+" in line
    assert ("Pointe : 6.Bxf7+, 7.Ne5+, 8.Qf3+ et 10.f4+ chassent le roi noir de e8 à d4 "
            "(fou et cavalier sacrifiés).") in line
    assert "Variante du meilleur coup" not in line


def test_caption_repertoire_exit():
    caption = _caption(1, CriticalPosition(kind="r", ply=_exit_ply(), score=8.0), [])
    assert caption.startswith("Position 1 — coup 6 (blancs) : sortie du répertoire, joué")


def test_explosive_variant_prolonged_with_point():
    """Sprint 72 : sorte d, suite explosive prolongée jusqu'à la pointe, défense réfutée."""
    from chess_coach.combination import point_of
    ply = _ply(0, 12, "Bd2", "Bd2", "c1d2")
    ply.color, ply.fen_before, ply.pv_san = "white", _POINT_FEN, ["Bd2"]
    explosive = ExplosiveMove(
        san="Qxe7+", uci="e2e7", loss=2.0, win_after=60.0, pv_san=["Qxe7+"], sacrifice=0, forcing=[],
        trap_reply_san="Qxe7", score=5.0, trap_line_san=["Qxe7"],
        replies=[{"san": "Qxe7", "p": 0.9, "line_san": ["Qxe7"], "win": 60.0}],
        evidence="material", trap_end_fen=_POINT_FEN, trap_end_win=60.0, expected=60.0, best_expected=58.0,
    )
    critical = CriticalPosition(kind="d", ply=ply, score=5.0, explosive=explosive,
                                explosive_line_san=list(_POINT_LINE))
    critical.explosive_point = point_of(_POINT_FEN, _POINT_LINE, "white")
    defense = {"san": "a5", "p": 0.93, "line_san": ["a5", "Bxb4+", "Kd7"], "recapture": None}
    critical.explosive_defenses = [defense]

    line = _variant_line(critical)
    assert line.startswith("Variante : 12.Qxe7+")
    assert "15.Bxb4+" in line.split("\n")[0]
    assert line.split("\n")[1].startswith("Pointe : 14.Ba3 cloue Nb4 sur Ke7")
    assert "Si 14...a5 (93 %)" in line
    mini = chess_router_mod._critical_mini(critical)
    assert mini["lines"][0] == {"label": "Coup explosif", "sans": list(_POINT_LINE)}
    assert mini["lines"][1] == {"label": "Si a5", "sans": _POINT_LINE[:5] + ["a5", "Bxb4+", "Kd7"]}
    facts = "\n".join(chess_router_mod._explosive_lines(critical, "white"))
    assert "15.Bxb4+ (suite forcée)" in facts
    assert "% de gain Nico" not in facts
    assert "  pointe (données) : 14.Ba3 cloue Nb4 sur Ke7" in facts


def test_curve_caption_outcome_line():
    """Sprint 78 : ligne 🏁 d'issue (point de vue Nico) sous le titre de la légende."""
    summary = {"outcome": "win", "result": "1-0", "accuracy": None}
    analysis = GameAnalysis(headers={}, nico_color="black", color_source="header",
                            plies=[_ply(1, 17, "Ng4+", "d6", "d7d6")], critical=[])
    caption = chess_router_mod._curve_caption("Partie contre Ami", None, summary, analysis)
    assert caption.split("\n")[:2] == ["Partie contre Ami — 17 coups", "🏁 Victoire (1-0)"]


def test_curve_caption_slow_line():
    """Sprint 80 : ligne ⏱️ des coups lents de Nico juste après la ligne 🎯."""
    summary = {"outcome": "win", "result": "0-1", "accuracy": 80.0, "accuracy_opponent": None,
               "elo_nico": None, "time_control": "600"}
    first = dataclasses.replace(_ply(1, 1, "a6", "a6", "a7a6"), clock=570.0)
    second = dataclasses.replace(_ply(3, 2, "a5", "a5", "a7a6"), clock=560.0)
    analysis = GameAnalysis(headers={}, nico_color="black", color_source="header",
                            plies=[first, second], critical=[])
    lines = chess_router_mod._curve_caption("Partie contre Ami", None, summary, analysis).split("\n")
    assert lines[2].startswith("🎯 Précision : toi 80 %")
    assert lines[3] == "⏱️ 1 coup lent (≥ 20 s) : 30 s 1...a6"


def test_outcome_line_lost_on_time():
    """Sprint 79 : défaite au temps précisée dans la ligne 🏁."""
    summary = {"outcome": "loss", "result": "1-0", "termination": "Ibrahim Tharwat won on time"}
    assert chess_router_mod._outcome_line(summary) == "🏁 Défaite au temps (1-0)"


def test_curve_caption_cp_line():
    """Sprint 78 : ligne 📊 en pions (+ blancs, − noirs), moyenne sur les fiches de même ouverture et couleur."""
    summary = {"outcome": "win", "result": "1-0", "accuracy": None, "opening": "x",
               "opening_group": "Dutch Defense", "nico_color": "black"}
    analysis = GameAnalysis(headers={}, nico_color="black", color_source="header",
                            plies=[_ply(1, 17, "Ng4+", "d6", "d7d6")], critical=[])
    games = [{"opening": "x", "opening_group": "Dutch Defense", "nico_color": color, "plies_json": json.dumps(
        [{"color": color, "move_number": 17, "phase": "middlegame", "win_before": 50.0, "win_after": 30.0}])}
        for color in ("black", "white")]
    caption = chess_router_mod._curve_caption("Partie contre Ami", None, summary, analysis, games)
    # Nico noirs perd 20 % : avantage blancs ; la fiche où Nico a les blancs est exclue de la moyenne.
    assert "📊 pions : milieu +2.30 au coup 17 (moy. +2.30)" in caption


def test_empty_game_is_not_recorded(monkeypatch, tmp_path):
    # Sprint 79 : en-têtes seuls, aucun coup → ni analyse, ni fiche, ni appel LLM.
    router, analyze, write_game, llm_exec = _duplicate_router(monkeypatch, tmp_path, [])

    result = router.execute({"content": '[White "A"]\n[Result "1-0"]\n\n1-0', "metadata": {}})

    assert result == {"text": "Partie sans aucun coup : rien à analyser, non enregistrée."}
    analyze.assert_not_called()
    write_game.assert_not_called()
    llm_exec.execute.assert_not_called()


def test_empty_game_among_many_is_skipped(monkeypatch, tmp_path):
    # Deux parties dont la première vide : ligne « ignorée », la seconde analysée.
    router, analyze, write_game, _ = _duplicate_router(monkeypatch, tmp_path, [])

    result = router.execute({"content": '[White "A"]\n[Result "1-0"]\n\n1-0\n\n' + _GAME_B, "metadata": {}})

    assert "Partie 1 — sans aucun coup, ignorée" in result["text"]
    analyze.assert_called_once()
    write_game.assert_called_once()
