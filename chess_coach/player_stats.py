# chess_coach/player_stats.py
#
# Statistiques joueur « vous / pairs » (sprint 74, tronçon 01) : par ouverture, par phase,
# par structure de pions, par thème tactique et en finale. Pairs = les adversaires de Nico
# dans les mêmes parties. Tout se recalcule à la lecture depuis les fiches `chess_game`
# (dicts de métadonnées) : rien n'est stocké. Le filtrage (période, cadence, couleur,
# ouverture) est fait par l'appelant ; l'affichage vit dans les tronçons 02 et 03.
#
# Module pur : aucun import mémoire / LLM / exécution.

import json
import math
from dataclasses import dataclass
from types import SimpleNamespace

import chess

from chess_coach.analysis import _CP_CLAMP
from chess_coach.openings import _table
from chess_coach.player_model import LABELS, MATE_LABELS, game_opening_group
from chess_coach.summary import _GRADE_LOSSES, _accuracy, _effective_loss, _game_accuracy

_PHASES = ("opening", "middlegame", "endgame")
_ERROR_QUALITIES = ("inaccuracy", "mistake", "blunder")
_OUTCOMES = ("win", "draw", "loss")

# Structure : seuls les coups après le coup 10 sont classés.
_STRUCTURE_MIN_MOVE = 10
STRUCTURES = ("open", "semi_open", "closed")

# Tactique : un motif est « trouvé » si le coup joué perd moins de 10 pts de % de gain.
_FOUND_MAX_LOSS = 10
# Thèmes Lichess détectés par le tagueur (chess_coach.motifs), dans l'ordre d'affichage.
_TRACKED_MOTIFS = (
    "fork", "pin", "skewer", "discoveredAttack", "doubleCheck", "sacrifice", "trappedPiece",
    "advancedPawn", "attackingF2F7", "capturingDefender", "exposedKing", "attraction",
    "clearance", "collinearMove", "deflection", "interference", "intermezzo", "xRayAttack",
)
# Thèmes Lichess que le tagueur ne détecte pas (dette 74-2) : affichés « non suivi ».
_UNTRACKED = (
    ("promotion", "Promotion"), ("underPromotion", "Sous-promotion"),
    ("enPassant", "Prise en passant"), ("castling", "Roque"), ("quietMove", "Coup tranquille"),
    ("defensiveMove", "Coup défensif"), ("kingsideAttack", "Attaque côté roi"),
    ("queensideAttack", "Attaque côté dame"), ("zugzwang", "Zugzwang"),
)

# Finale : situation à l'entrée selon le % de gain (décision Nico, lot 2).
_BETTER_MIN = 65
_WORSE_MAX = 35
SITUATIONS = ("better", "equal", "worse")
ENDGAME_THEMES = ("queen", "rook_pawn", "king_pawn", "other")


@dataclass
class Mean:
    """Moyenne et son effectif (parties ou coups) ; value None si l'effectif est nul."""
    value: float | None
    n: int


def _mean(values: list) -> Mean:
    return Mean(sum(values) / len(values) if values else None, len(values))


def grade(mean: float | None) -> str | None:
    """Note d'une précision moyenne en catégorie de coup (best … blunder), barème sprint 73."""
    if mean is None:
        return None
    return next((q for loss, q in _GRADE_LOSSES if mean >= _accuracy(loss)), "blunder")


def _plies(game: dict) -> list:
    return [SimpleNamespace(**p) for p in json.loads(game.get("plies_json") or "[]")]


def _move_accuracy(p) -> float:
    return _accuracy(_effective_loss(p))


def _opponent(color: str) -> str:
    return "black" if color == "white" else "white"


def _boards(plies: list) -> list | None:
    """Positions avant chaque demi-coup puis position finale (N+1), depuis la position
    initiale ; None si un coup ne se rejoue pas (position de départ imposée)."""
    board = chess.Board()
    boards = [board.copy(stack=False)]
    for p in plies:
        try:
            board.push_uci(p.uci)
        except ValueError:
            return None
        boards.append(board.copy(stack=False))
    return boards


def _you_peers(games: list, keep) -> dict:
    """Précision moyenne par coup de Nico et de l'adversaire, sur les coups où keep(p) est vrai."""
    you, peers = [], []
    for game in games:
        for p in _plies(game):
            if keep(p):
                (you if p.color == game["nico_color"] else peers).append(_move_accuracy(p))
    return {"you": _mean(you), "peers": _mean(peers)}


def _opponent_accuracy(game: dict, plies: list) -> float | None:
    """Précision de partie de l'adversaire : celle de la fiche, sinon recalculée."""
    if game.get("accuracy_opponent") is not None:
        return game["accuracy_opponent"]
    return _game_accuracy(plies, _opponent(game["nico_color"])) if plies else None


def _theory_moves(game: dict, plies: list) -> int | None:
    """Coups de Nico joués tant que la position reste dans la table d'ouvertures."""
    boards = _boards(plies)
    if boards is None:
        return None
    table = _table()
    count = 0
    for p, after in zip(plies, boards[1:]):
        if after.epd() not in table:
            break
        if p.color == game["nico_color"]:
            count += 1
    return count


def opening_stats(games: list) -> dict:
    """Bloc 1. {"overall": précision de partie moyenne de Nico toutes ouvertures confondues,
    "openings": {(groupe, couleur de Nico): statistiques}} sur les fiches à ouverture connue."""
    by_key = {}
    for game in games:
        if game.get("opening"):
            by_key.setdefault((game_opening_group(game), game["nico_color"]), []).append(game)
    openings = {}
    for key, group in by_key.items():
        outcomes = [g.get("outcome") for g in group]
        accuracies, opponent, errors, theory = [], [], [], []
        for game in group:
            plies = _plies(game)
            nico = game["nico_color"]
            accuracies.append(game["accuracy"])
            value = _opponent_accuracy(game, plies)
            if value is not None:
                opponent.append(value)
            errors.append(sum(1 for p in plies if p.color == nico and p.phase == "opening"
                              and p.quality in _ERROR_QUALITIES))
            moves = _theory_moves(game, plies)
            if moves is not None:
                theory.append(moves)
        openings[key] = {
            "games": len(group),
            "wins": outcomes.count("win"),
            "draws": outcomes.count("draw"),
            "losses": outcomes.count("loss"),
            "accuracy": _mean(accuracies),
            "accuracy_opponent": _mean(opponent),
            "phases": phase_stats(group),
            "opening_errors": _mean(errors),
            "theory_moves": _mean(theory),
        }
    overall = _mean([g["accuracy"] for group in by_key.values() for g in group])
    return {"overall": overall, "openings": openings}


def phase_stats(games: list) -> dict:
    """Bloc 2. {phase: {"you", "peers"}} : précision moyenne par coup en ouverture, milieu, finale."""
    return {phase: _you_peers(games, lambda p, phase=phase: p.phase == phase) for phase in _PHASES}


def _structure(board: chess.Board) -> str:
    """Structure de la position, du point de vue du camp au trait (variante B, lot 4)."""
    me, them = board.turn, not board.turn
    files = [chess.SquareSet(chess.BB_FILES[f]) for f in range(8)]
    mine = [bool(board.pieces(chess.PAWN, me) & f) for f in files]
    theirs = [bool(board.pieces(chess.PAWN, them) & f) for f in files]
    exchanged = len(board.pieces(chess.PAWN, me)) < 8 and len(board.pieces(chess.PAWN, them)) < 8
    if exchanged and any(not m and not t for m, t in zip(mine, theirs)):
        return "open"
    if any(not m and t for m, t in zip(mine, theirs)):
        return "semi_open"
    return "closed"


def structure_stats(games: list) -> dict:
    """Bloc 3. {structure: {"you", "peers"}} : précision moyenne par coup après le coup 10,
    structure de la position avant le coup. Fiches non rejouables ignorées."""
    values = {s: {"you": [], "peers": []} for s in STRUCTURES}
    for game in games:
        plies = _plies(game)
        boards = _boards(plies)
        if boards is None:
            continue
        for p, board in zip(plies, boards):
            if p.move_number > _STRUCTURE_MIN_MOVE:
                side = "you" if p.color == game["nico_color"] else "peers"
                values[_structure(board)][side].append(_move_accuracy(p))
    return {s: {side: _mean(v) for side, v in sides.items()} for s, sides in values.items()}


def _tactic_labels() -> list:
    """(clé, libellé) des thèmes suivis : motifs, pièce en prise, puis chaque mat nommé."""
    labels = [(key, LABELS[key]) for key in _TRACKED_MOTIFS]
    labels.append(("hangingPiece", "Pièce en prise"))
    labels += [(key, "mat (autre)" if key == "mate" else label) for key, label in MATE_LABELS.items()]
    return labels


def tactic_stats(games: list) -> list:
    """Bloc 4. Liste ordonnée des thèmes tactiques Lichess : pour chaque thème suivi, taux
    trouvé (%, perte < 10) et précision moyenne sur les coups de Nico dont le meilleur coup
    porte le motif ; thèmes non suivis marqués tracked=False. Pas de pairs (None)."""
    moves = {key: [] for key, _ in _tactic_labels()}
    for game in games:
        for p in _plies(game):
            if p.color != game["nico_color"]:
                continue
            for motif in getattr(p, "motifs", None) or []:
                if motif in moves:
                    moves[motif].append(p)
    themes = []
    for key, label in _tactic_labels():
        found = [100.0 if _effective_loss(p) < _FOUND_MAX_LOSS else 0.0 for p in moves[key]]
        themes.append({
            "key": key, "label": label, "tracked": True,
            "found": _mean(found),
            "accuracy": _mean([_move_accuracy(p) for p in moves[key]]),
            "peers": None,
        })
    for key, label in _UNTRACKED:
        themes.append({"key": key, "label": label, "tracked": False,
                       "found": None, "accuracy": None, "peers": None})
    return themes


def _situation(win: float) -> str:
    if win >= _BETTER_MIN:
        return "better"
    if win <= _WORSE_MAX:
        return "worse"
    return "equal"


def _endgame_theme(board: chess.Board) -> str:
    """Thème de finale d'après le matériel de la position."""
    if board.queens:
        return "queen"
    if board.rooks and not board.knights and not board.bishops:
        return "rook_pawn"
    if not board.rooks and not board.knights and not board.bishops:
        return "king_pawn"
    return "other"


def endgame_stats(games: list) -> dict:
    """Bloc 5, parties à issue connue avec au moins un coup de finale.
    "situations" : {situation: {"you", "peers"}} = % de victoires selon la situation à
    l'entrée en finale (pairs : miroir du point de vue de l'adversaire).
    "themes" : {thème ou "all": {"you", "peers"}} = précision moyenne par coup de finale,
    thème d'après la position avant le coup (fiches non rejouables comptées dans "all" seulement)."""
    wins = {s: {"you": [], "peers": []} for s in SITUATIONS}
    themes = {t: {"you": [], "peers": []} for t in (*ENDGAME_THEMES, "all")}
    for game in games:
        outcome = game.get("outcome")
        plies = _plies(game)
        endgame = [i for i, p in enumerate(plies) if p.phase == "endgame"]
        if outcome not in _OUTCOMES or not endgame:
            continue
        nico = game["nico_color"]
        first = plies[endgame[0]]
        win = first.win_before if first.color == nico else 100 - first.win_before
        wins[_situation(win)]["you"].append(100.0 if outcome == "win" else 0.0)
        wins[_situation(100 - win)]["peers"].append(100.0 if outcome == "loss" else 0.0)
        boards = _boards(plies)
        for i in endgame:
            p = plies[i]
            side = "you" if p.color == nico else "peers"
            accuracy = _move_accuracy(p)
            themes["all"][side].append(accuracy)
            if boards is not None:
                themes[_endgame_theme(boards[i])][side].append(accuracy)
    return {
        "situations": {s: {side: _mean(v) for side, v in sides.items()} for s, sides in wins.items()},
        "themes": {t: {side: _mean(v) for side, v in sides.items()} for t, sides in themes.items()},
    }


def _cp(win: float) -> float:
    """% de gain → centipions (inverse de analysis._win), borné à ±_CP_CLAMP : les % arrondis
    aux extrêmes (0 ou 100) donneraient l'infini."""
    x = (win - 50) / 50
    if abs(x) >= 1:
        return math.copysign(_CP_CLAMP, x)
    cp = math.log((1 + x) / (1 - x)) / 0.00368208
    return max(-_CP_CLAMP, min(_CP_CLAMP, cp))


def game_cp(plies: list) -> dict:
    """Centipions d'une partie par phase, convention échiquéenne : + avantage blancs, − avantage noirs
    (sprint 78) :
    "opening" = cp à la sortie d'ouverture − cp de départ (None sans demi-coup d'ouverture) ;
    "middlegame" = (variation signée de plus grande valeur absolue sur un demi-coup de milieu, move_number) ;
    "endgame" = cp après le dernier demi-coup − cp à l'entrée en finale. None si la phase manque ;
    "final" = cp après le dernier demi-coup (None sans demi-coup)."""
    def before(p):
        return _cp(p.win_before if p.color == "white" else 100 - p.win_before)

    def after(p):
        return _cp(p.win_after if p.color == "white" else 100 - p.win_after)

    exit_ply = next((p for p in plies if p.phase != "opening"), None)
    started = bool(plies) and plies[0].phase == "opening"
    opening = before(exit_ply) - before(plies[0]) if started and exit_ply is not None else None
    swings = [(after(p) - before(p), p.move_number) for p in plies if p.phase == "middlegame"]
    middlegame = max(swings, key=lambda s: abs(s[0])) if swings else None
    first_end = next((p for p in plies if p.phase == "endgame"), None)
    endgame = after(plies[-1]) - before(first_end) if first_end is not None else None
    final = after(plies[-1]) if plies else None
    return {"opening": opening, "middlegame": middlegame, "endgame": endgame, "final": final}


def cp_stats(games: list) -> dict:
    """{phase ou "final": Mean} des centipions de game_cp sur les fiches où la valeur existe
    (milieu : moyenne des variations signées). Les appelants passent des fiches d'une même
    ouverture et d'une même couleur de Nico : sinon les signes blancs/noirs s'annulent."""
    keys = _PHASES + ("final",)
    values = {phase: [] for phase in keys}
    for game in games:
        cp = game_cp(_plies(game))
        for phase in keys:
            if cp[phase] is not None:
                values[phase].append(cp[phase][0] if phase == "middlegame" else cp[phase])
    return {phase: _mean(v) for phase, v in values.items()}


def signed_cp(value: float) -> str:
    """Centipions affichés en pions à 2 décimales, signe toujours affiché, vrai signe moins :
    « +0.35 », « −4.20 »."""
    pawns = round(value / 100, 2)
    return ("+" if pawns >= 0 else "−") + f"{abs(pawns):.2f}"
