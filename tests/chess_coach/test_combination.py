# tests/chess_coach/test_combination.py
#
# Pointe d'une combinaison et défenses réfutées (sprint 61, tronçon 01).

from types import SimpleNamespace

import chess

from chess_coach import analysis, difficulty
from chess_coach.analysis import CriticalPosition
from chess_coach.combination import king_hunt_of, point_of

# Cas de référence (audit sprint 61 §1) : Nico blancs, 12.Qxe7+ … 14.Ba3 cloue Nb4 sur Ke7.
FEN = "r1b1k2r/1pq1bppp/p4n2/3p4/1n1P4/3B1N2/2P1QPPP/RNB1R1K1 w kq - 0 12"
LINE = ["Qxe7+", "Qxe7", "Rxe7+", "Kxe7", "Ba3", "Be6", "Bxb4+", "Kd7"]


def test_point_of_reference_case():
    assert point_of(FEN, LINE, "white") == {
        "gain": 6, "won": "Nb4", "prep": 4, "pin": ("Nb4", "Ke7"), "brought": 3, "defender": (0, "Be7"),
    }


class _FakeEngine:
    """Réfutation de ...a5 par Bxb4+ Kd8 ; après la reprise axb4, Nico répond Rxa8."""

    def analyse(self, board, limit, root_moves=None, multipv=None):
        if root_moves:
            return [{"pv": [chess.Move.from_uci(u) for u in ("a6a5", "a3b4", "e7d8")]}]
        return {"pv": [chess.Move.from_uci("a1a8")]}


def test_assign_defenses_records_refutation_and_recapture(monkeypatch):
    # Maia simulé : a5 retenu, Be6 (coup de la ligne moteur) écarté.
    monkeypatch.setattr(difficulty, "reply_distribution",
                        lambda fens, elo, models_dir: [[("a6a5", 0.93), ("c8e6", 0.03)]])
    monkeypatch.setattr(analysis, "run_on_engines",
                        lambda path, work, items: [work(_FakeEngine(), item) for item in items])
    ply = SimpleNamespace(fen_before=FEN, color="white")
    error = CriticalPosition(kind="a", ply=ply, score=20.0, best_line_san=LINE)

    analysis.assign_defenses([error], "unused", 1711, "unused")

    assert error.point["prep"] == 4
    assert error.defenses == [{"san": "a5", "p": 0.93, "line_san": ["a5", "Bxb4+", "Kd8"],
                               "recapture": ("axb4", "Rxa8")}]


def test_point_of_piece_arriving_after_prep():
    """Run live sprint 68 : la pièce prise arrive sur la case après la préparation
    (interposition sur l'échec) ; case vide au moment du clouage → pas de plantage."""
    point = point_of("4k3/7p/2n5/8/8/8/8/R6K w - - 0 1", ["Re1+", "Ne5", "Rxe5+"], "white")
    assert point["won"] == "Ne5" and point["pin"] is None


# Sprint 70 (audit §2) : partie contre jaypril17, après 5...h6 ; ligne du meilleur coup 6.Bxf7+.
HUNT_MOVES = "e4 e5 Nf3 d6 d4 exd4 c3 dxc3 Bc4 h6"
HUNT_LINE = ["Bxf7+", "Kxf7", "Ne5+", "Kf6", "Qf3+", "Kxe5", "Qf7", "Nf6", "f4+", "Kd4"]


def _hunt_fen() -> str:
    board = chess.Board()
    for san in HUNT_MOVES.split():
        board.push_san(san)
    return board.fen()


def test_king_hunt_of_reference_case():
    hunt = king_hunt_of(_hunt_fen(), HUNT_LINE, "white")
    assert (hunt["from"], hunt["to"], hunt["sacrificed"]) == ("e8", "d4", ["fou", "cavalier"])
    assert {0, 2, 4} <= set(hunt["checks"])


def test_king_hunt_of_quiet_line_none():
    assert king_hunt_of(chess.STARTING_FEN, ["e4", "e5", "Nf3", "Nc6"], "white") is None


# Sprint 72 : suite explosive prolongée, position synthétique sur le modèle de putrapansi
# (audit §2.1) : 12.Bb5+ axb5 13.Qxa8 Qxa8 14.Nxc7+ Kd8 15.Nxa8 gagne la dame.
EXPLOSIVE_FEN = "r2qk2r/2p2ppp/p7/3N4/Q7/3B4/5PPP/6K1 w kq - 0 12"


def _explosive_fiche(logical_pv_uci: list, trap_line_san: list) -> CriticalPosition:
    from chess_coach.explosive import ExplosiveMove
    explosive = ExplosiveMove(san="Bb5+", uci="d3b5", loss=5.0, win_after=60.0, pv_san=["Bb5+"],
                              sacrifice=3, forcing=["check"], trap_reply_san="axb5", score=10.0,
                              trap_line_san=trap_line_san, evidence="material",
                              logical_pv_uci=logical_pv_uci)
    ply = SimpleNamespace(fen_before=EXPLOSIVE_FEN, color="white", ply=22)
    return CriticalPosition(kind="d", ply=ply, score=10.0, explosive=explosive)


def test_explosive_line_extended_to_point(monkeypatch):
    # PV complète : forcing_line n'interroge jamais le moteur (None).
    monkeypatch.setattr(analysis, "run_on_engines",
                        lambda path, work, items: [work(None, item) for item in items])
    fiche = _explosive_fiche(["a6b5", "a4a8", "d8a8", "d5c7", "e8d8", "c7a8", "h7h6", "h2h3"],
                             ["axb5", "Qxa8"])

    analysis.assign_forcing_lines([fiche], [], "unused")
    analysis.assign_defenses([fiche], "unused", 1500, None)

    assert fiche.explosive_line_san == ["Bb5+", "axb5", "Qxa8", "Qxa8", "Nxc7+", "Kd8", "Nxa8", "h6"]
    assert (fiche.explosive_point["gain"], fiche.explosive_point["prep"], fiche.explosive_point["won"]) == (6, 4, "Qa8")
    assert fiche.explosive_defenses == [] and fiche.best_line_san == []


def test_explosive_line_never_shortened(monkeypatch):
    monkeypatch.setattr(analysis, "run_on_engines",
                        lambda path, work, items: [work(None, item) for item in items])
    current = ["axb5", "Qxa8", "Qxa8", "h3"]
    fiche = _explosive_fiche(["a6b5", "h2h3", "h7h6"], current)

    analysis.assign_forcing_lines([fiche], [], "unused")

    assert fiche.explosive_line_san == ["Bb5+", *current]
