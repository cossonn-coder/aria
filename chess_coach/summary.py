# aria/chess_coach/summary.py
#
# Fiche structurée d'une partie analysée (sprint 26, tronçon 03).
#
# summarize() produit les métadonnées de la fiche `chess_game` écrite en
# mémoire épisodique par le router : valeurs scalaires uniquement
# (str, int, float, bool, None — contrainte ChromaDB). Les faits bruts par
# demi-coup sont sérialisés en JSON (`plies_json`) pour permettre un
# recalcul futur sans Stockfish (bilan joueur, sprint 27).
#
# summary_text() produit le document indexé : 2-3 phrases françaises.
# Module pur : aucun import mémoire / LLM / exécution.

import json
import math
import statistics

import chess

from chess_coach.analysis import GameAnalysis
from chess_coach.clock import long_thinks, long_thinks_text, move_times
from chess_coach.conversion import ideas_text, repeated_ideas, winning_period
from chess_coach.explosive import is_brilliant
from chess_coach.level import performance
from chess_coach.openings import _table, detect_opening, opening_group
from chess_coach.player_model import opening_stats

_OPENING_PLIES = 12
_ERROR_QUALITIES = ("mistake", "blunder")
_QUALITIES = ("best", "correct", "inaccuracy", "mistake", "blunder")
_PHASES = ("opening", "middlegame", "endgame")

_COLOR_FR = {"white": "blancs", "black": "noirs"}
_OUTCOME_FR = {"win": "victoire", "loss": "défaite", "draw": "nulle", "unknown": "issue inconnue"}
_PHASE_FR = {"opening": "ouverture", "middlegame": "milieu", "endgame": "finale"}
_STORY_HEAD = {"win": "📈 Victoire", "loss": "📉 Défaite", "draw": "➖ Nulle", "unknown": "➖ Issue inconnue"}

# Pire coup de Nico : décisif à partir de 20 pts de perte, cité à partir de 10 (sprint 50).
_DECISIVE_LOSS = 20
_WORST_MOVE_MIN = 10
# Chute proche : un autre coup décisif d'au moins 3/4 de la perte maximale est cité aussi.
_NEAR_DROP_RATIO = 0.75


def _header(headers: dict, key: str) -> str:
    """Valeur d'en-tête, "" si absente ou inconnue (« ? », « ????.??.?? »)."""
    value = headers.get(key, "")
    return "" if value in ("?", "????.??.??") else value


def _elo(headers: dict, key: str) -> int | None:
    value = _header(headers, key)
    return int(value) if value.isdigit() else None


def _outcome(result: str, nico_color: str) -> str:
    if result == "1/2-1/2":
        return "draw"
    if result in ("1-0", "0-1"):
        nico_won = (result == "1-0") == (nico_color == "white")
        return "win" if nico_won else "loss"
    return "unknown"


# Pente de l'exponentielle des précisions par coup (Lichess : 0,04354). Calibrée sur le bilan
# chess.com (sprint 75), provisoire [n=1 partie] : ajustée au fil des parties de calibrage,
# voir docs/sprint75/calibrage_precision.md (dette 75-4).
_ACCURACY_SLOPE = 0.12


def _accuracy(loss: float) -> float:
    """Précision d'un coup (forme Lichess, pente _ACCURACY_SLOPE), bornée à [0, 100]."""
    return max(0.0, min(100.0, 103.1668 * math.exp(-_ACCURACY_SLOPE * loss) - 3.1669))


def _move_accuracy(loss: float) -> float:
    """Précision d'un coup, forme Lichess complète (bonus +1, pente _ACCURACY_SLOPE), bornée à [0, 100]."""
    if loss <= 0:
        return 100.0
    return max(0.0, min(100.0, 103.1668100711649 * math.exp(-_ACCURACY_SLOPE * loss)
                        - 3.166924740191411 + 1))


def _game_accuracy(plies: list, color: str) -> float | None:
    """Précision de la partie pour color : moyenne pondérée de Lichess (AccuracyPercent.scala),
    sans sa moyenne harmonique (sprint 75, calibrage sur chess.com).

    Série des % de gain point de vue blancs sur les N+1 positions ; une
    fenêtre glissante par coup (le début répète la première fenêtre) ; poids
    d'un coup = écart-type (population) de sa fenêtre, borné [0,5 ; 12].
    Précision = moyenne pondérée des précisions par coup de color.
    """
    if not any(p.color == color for p in plies):
        return None
    series = [p.win_before if p.color == "white" else 100 - p.win_before for p in plies]
    last = plies[-1]
    series.append(last.win_after if last.color == "white" else 100 - last.win_after)
    window = max(2, min(8, (len(series) - 1) // 10))
    windows = [series[:window]] * max(0, min(window, len(series)) - 2)
    windows += [series[i:i + window] for i in range(len(series) - window + 1)]
    weights = [max(0.5, min(12.0, statistics.pstdev(w))) for w in windows]

    pairs = [(_move_accuracy(_effective_loss(p)), w) for p, w in zip(plies, weights) if p.color == color]
    return round(sum(a * w for a, w in pairs) / sum(w for _, w in pairs), 1)


def _label(p) -> str:
    """« 39.Bb2 » pour les blancs, « 39...Bb2 » pour les noirs."""
    return f"{p.move_number}{'.' if p.color == 'white' else '...'}{p.san}"


def _effective_loss(p) -> float:
    # Bruit moteur (écart tronçon 01) : le meilleur coup peut afficher une
    # perte légèrement positive d'une position à l'autre. On la ramène à 0
    # pour ne pas pénaliser la précision d'un coup jugé « meilleur ».
    return 0.0 if p.quality == "best" else p.loss


def nico_wins(plies: list, nico_color: str) -> list:
    """% de gain de Nico à chaque position : N+1 valeurs, du point de vue de Nico."""
    wins = [p.win_before if p.color == nico_color else 100 - p.win_before for p in plies]
    last = plies[-1]
    wins.append(last.win_after if last.color == nico_color else 100 - last.win_after)
    return wins


def story_plies(plies: list, nico_color: str) -> list:
    """Coups de Nico cités par le déroulé (sprint 53, extrait de story_line) :
    tournants (perte décisive, et chutes proches d'au moins 3/4 de la perte maximale),
    sinon pire coup s'il perd au moins _WORST_MOVE_MIN pts, sinon aucun."""
    nico = [p for p in plies if p.color == nico_color]
    worst = max(nico, key=lambda p: p.loss, default=None)
    loss = worst.loss if worst else 0
    if loss >= _DECISIVE_LOSS:
        floor = max(_DECISIVE_LOSS, loss * _NEAR_DROP_RATIO)
        return [p for p in nico if p.loss >= floor]
    if loss >= _WORST_MOVE_MIN:
        return [worst]
    return []


def story_line(plies: list, nico_color: str, outcome: str) -> str:
    """Déroulé de la partie en une ligne, écrit par le code (sprint 50)."""
    wins = nico_wins(plies, nico_color)

    def at(index: int) -> str:
        # La position N+1 (après le dernier coup) porte le numéro du dernier coup.
        return f"{wins[index]:.0f} % au coup {plies[min(index, len(plies) - 1)].move_number}"

    peak = at(wins.index(max(wins)))
    trough = at(wins.index(min(wins)))
    last = at(len(wins) - 1)
    span = {"loss": f"de {peak} à {last}", "win": f"de {trough} à {last}"}.get(
        outcome, f"creux {trough}, pic {peak}")

    cited = story_plies(plies, nico_color)
    # Perte maximale de Nico parmi les coups cités (0 si aucun : pas de coup décisif).
    loss = max((p.loss for p in cited), default=0)
    head = _STORY_HEAD[outcome] + ("" if loss >= _DECISIVE_LOSS else " sans coup décisif")
    line = f"{head} : {span}."
    if loss >= _DECISIVE_LOSS:
        drops = [f"{_label(p)} (−{p.loss:.0f} pts)" for p in cited]
        if len(drops) == 1:
            line += f" Tournant : coup {drops[0]}."
        else:
            line += f" Tournants : coups {', '.join(drops[:-1])} et {drops[-1]}."
    elif cited:
        line += f" Pire coup {_label(cited[0])} (−{loss:.0f} pts)."
    return line


# Sprint 73 : bilan chiffré de la légende Telegram (décisions de Nico du 2026-12-03).
# Sprint 75 : seuils recalibrés sur chess.com, catégorie théorie en tête.
_EXCELLENT_MAX = 2  # perte (pts) sous laquelle un coup correct est « excellent »
_MISSED_OPPONENT_MIN, _MISSED_REPLY_MIN = 10, 5  # règle de la ligne 🔎 (erreur non punie)
MOVE_CATEGORIES = ("book", "brilliant", "best", "excellent", "good", "inaccuracy", "mistake", "missed", "blunder")
# Note d'un axe : icône du coup dont la perte donnerait la précision moyenne de l'axe ;
# seuils de perte (pts) des catégories de coup, convertis en précision par _accuracy.
_GRADE_LOSSES = ((1, "best"), (2, "excellent"), (5, "good"), (10, "inaccuracy"), (20, "mistake"))
AXES = ("opening", "tactics", "strategy", "middlegame", "endgame")


def _book_plies(plies: list) -> int:
    """Nombre de demi-coups de théorie en tête de partie : coups joués tant que la position
    qui en résulte est dans la table d'ouvertures (même règle que player_stats._theory_moves)."""
    table = _table()
    for i, p in enumerate(plies):
        board = chess.Board(p.fen_before)
        board.push_uci(p.uci)
        if board.epd() not in table:
            return i
    return len(plies)


def move_counts(plies: list, color: str) -> dict:
    """Nombre de coups de color par catégorie, chaque coup dans une seule : théorie, sinon
    brillant, sinon manqué (réponse qui perd ≥ 5 pts à une erreur adverse ≥ 10 pts), sinon
    sa qualité, « correct » coupé en excellent (< 2 pts) et bon."""
    book = _book_plies(plies)
    counts = dict.fromkeys(MOVE_CATEGORIES, 0)
    for i, p in enumerate(plies):
        if p.color != color:
            continue
        prev = plies[i - 1] if i > 0 else None
        if i < book:
            category = "book"
        elif is_brilliant(p.fen_before, p.uci, p.win_before, p.loss):
            category = "brilliant"
        elif prev is not None and prev.loss >= _MISSED_OPPONENT_MIN and p.loss >= _MISSED_REPLY_MIN:
            category = "missed"
        elif p.quality == "correct":
            category = "excellent" if p.loss < _EXCELLENT_MAX else "good"
        else:
            category = p.quality
        counts[category] += 1
    return counts


def axis_grades(plies: list, color: str) -> dict:
    """Note de color par axe, en catégorie de coup (best … blunder). Axes : ouverture, milieu
    et finale (phase du coup) ; tactique (après l'ouverture, le meilleur coup a un motif
    tactique) et stratégie (après l'ouverture, sans motif). Note = première catégorie dont la
    précision au seuil de perte (_GRADE_LOSSES) est atteinte par la précision moyenne par coup,
    sinon « blunder » ; None si l'axe n'a aucun coup."""
    groups = {axis: [] for axis in AXES}
    for p in plies:
        if p.color != color:
            continue
        accuracy = _accuracy(_effective_loss(p))
        groups[p.phase].append(accuracy)
        if p.phase != "opening":
            groups["tactics" if p.motifs else "strategy"].append(accuracy)
    grades = {}
    for axis, values in groups.items():
        if not values:
            grades[axis] = None
            continue
        mean = sum(values) / len(values)
        grades[axis] = next((q for loss, q in _GRADE_LOSSES if mean >= _accuracy(loss)), "blunder")
    return grades


def _scores(plies: list, color: str) -> dict:
    """Métriques de la fiche qui dépendent des qualités et des pertes des coups : compteurs
    par qualité, premier coup d'erreur, précisions par phase et de la partie. Extrait de
    summarize (sprint 75) pour le recalcul des fiches stockées (scripts/recalc_chess_scores.py)."""
    nico = [p for p in plies if p.color == color]
    opponent = [p for p in plies if p.color != color]
    scores = {}
    for quality in _QUALITIES:
        scores[f"nico_{quality}"] = sum(1 for p in nico if p.quality == quality)
        # Sprint 50 : mêmes comptes pour l'adversaire (bilan des deux camps).
        scores[f"opponent_{quality}"] = sum(1 for p in opponent if p.quality == quality)

    def first_error(side):
        return next((p.move_number for p in side if p.quality in _ERROR_QUALITIES), None)

    scores["first_error_nico"] = first_error(nico)
    scores["first_error_opponent"] = first_error(opponent)

    for phase in _PHASES:
        losses = [_effective_loss(p) for p in nico if p.phase == phase]
        scores[f"accuracy_{phase}"] = (
            round(sum(_accuracy(loss) for loss in losses) / len(losses), 1) if losses else None
        )

    # Sprint 29 : précision unique de la partie (Lichess) ; accuracy_{phase}
    # gardées pour la compatibilité des fiches, plus affichées.
    scores["accuracy"] = _game_accuracy(plies, color)
    scores["accuracy_opponent"] = _game_accuracy(plies, "black" if color == "white" else "white")
    return scores


def summarize(analysis: GameAnalysis) -> dict:
    """GameAnalysis → métadonnées scalaires de la fiche `chess_game`."""
    headers = analysis.headers
    color = analysis.nico_color
    plies = analysis.plies
    nico = [p for p in plies if p.color == color]
    opponent = [p for p in plies if p.color != color]
    kinds = {c.ply.ply: c.kind for c in analysis.critical}

    result = _header(headers, "Result")
    outcome = _outcome(result, color)
    opponent_key = "Black" if color == "white" else "White"
    nico_key = "White" if color == "white" else "Black"
    eco_url = _header(headers, "ECOUrl")
    opening = _header(headers, "Opening") or (eco_url.rstrip("/").rsplit("/", 1)[-1] if eco_url else "")
    # Partie à position de départ imposée (en-tête FEN, Chess960) : ses coups ne se
    # rejouent pas depuis la position initiale, donc pas de détection.
    detected = None if "FEN" in headers else detect_opening([p.uci for p in plies])
    detected_eco, detected_name = detected or ("", "")

    summary = {
        "date": _header(headers, "Date") or _header(headers, "UTCDate"),
        "nico_color": color,
        "color_source": analysis.color_source,
        "opponent": _header(headers, opponent_key),
        "elo_nico": _elo(headers, nico_key + "Elo"),
        "elo_opponent": _elo(headers, opponent_key + "Elo"),
        "result": result,
        "outcome": outcome,
        "termination": _header(headers, "Termination"),
        "time_control": _header(headers, "TimeControl"),
        "eco": _header(headers, "ECO") or detected_eco,
        "opening": detected_name or opening,
        "opening_group": opening_group(detected_name) if detected_name else None,
        "opening_line": " ".join(p.san for p in plies[:_OPENING_PLIES]),
        "n_plies": len(plies),
    }

    summary.update(_scores(plies, color))
    summary["nico_moves"] = len(nico)
    summary["opponent_moves"] = len(opponent)

    # Sprint 50 : coups brillants de Nico (sacrifice de pièce sain), « 21.Nxf7!!, … ».
    brilliant = [f"{_label(p)}!!" for p in nico if is_brilliant(p.fen_before, p.uci, p.win_before, p.loss)]
    summary["brilliant_moves"] = ", ".join(brilliant) or None

    # Pire coup de Nico : plus forte perte, seulement à partir de 10 pts.
    worst = max(nico, key=lambda p: p.loss, default=None)
    if worst is None or worst.loss < 10:
        worst = None
    summary["worst_move"] = _label(worst) if worst else None
    summary["worst_win_before"] = round(worst.win_before, 1) if worst else None
    summary["worst_win_after"] = round(worst.win_after, 1) if worst else None

    # Meilleur coup = coup le plus rare (sprint 29, tronçon 12) : parmi les coups
    # de Nico de perte ≤ 2 dotés d'une probabilité Maia, le moins probable.
    rare = [p for p in nico if p.played_p is not None and p.loss <= 2]
    best = min(rare, key=lambda p: p.played_p, default=None)
    summary["best_move"] = _label(best) if best else None
    summary["best_move_p"] = round(best.played_p, 3) if best else None

    # % de gain de Nico avant chacun de ses coups.
    wins = [p.win_before for p in nico]
    summary["max_win_nico"] = round(max(wins), 1) if wins else None
    summary["min_win_nico"] = round(min(wins), 1) if wins else None
    summary["unconverted"] = bool(wins) and max(wins) >= 80 and outcome != "win"
    summary["saved"] = bool(wins) and min(wins) <= 20 and outcome != "loss"

    # Sprint 51 : période gagnante non convertie et idées du moteur répétées non jouées.
    period = winning_period(plies, color, outcome)
    summary["conversion_moves"] = len(period) if period else None
    summary["conversion_ideas"] = ideas_text(repeated_ideas(period, plies)) if period else None

    # Erreurs adverses (perte ≥ 20) et réponse de Nico au demi-coup suivant.
    punished = 0
    errors = [p for p in opponent if p.loss >= 20]
    for p in errors:
        reply = plies[p.ply + 1] if p.ply + 1 < len(plies) else None
        if reply is not None and reply.loss < 10:
            punished += 1
    summary["opponent_errors"] = len(errors)
    summary["opponent_errors_punished"] = punished

    has_clock = any(p.clock is not None for p in nico)
    summary["errors_low_clock"] = (
        sum(1 for p in nico if p.quality in _ERROR_QUALITIES and p.clock is not None and p.clock < 60)
        if has_clock else None
    )
    # Sprint 51 : les 3 réflexions de Nico les plus longues (≥ 20 s), « 14.Rxb4 54 s, … ».
    times = move_times(plies, summary["time_control"])
    summary["long_thinks"] = long_thinks_text(long_thinks(plies, times, color))

    summary["plies_json"] = json.dumps([
        {
            "ply": p.ply, "move_number": p.move_number, "color": p.color,
            "san": p.san, "uci": p.uci,
            "win_before": round(p.win_before, 1), "win_after": round(p.win_after, 1),
            "loss": round(p.loss, 1), "best_san": p.best_san, "quality": p.quality,
            "phase": p.phase, "tags": p.tags, "clock": p.clock,
            "kind": kinds.get(p.ply),
            # Sprint 28 : la clé difficulty marque une fiche de la saison 1.
            "difficulty": None if p.difficulty is None else round(p.difficulty),
            "second_gap": None if p.second_gap is None else round(p.second_gap, 1),
            # Sprint 29 : motifs du meilleur coup (absents des fiches antérieures).
            "motifs": p.motifs,
        }
        for p in plies
    ], ensure_ascii=False, separators=(",", ":"))
    return summary


def summary_text(analysis: GameAnalysis, summary: dict) -> str:
    """Document indexé de la fiche : 2-3 phrases françaises."""
    def player(name, elo):
        return f"{name}, {elo}" if elo is not None else name

    nico = player(_COLOR_FR[summary["nico_color"]], summary["elo_nico"])
    opponent = summary["opponent"] or "adversaire inconnu"
    if summary["elo_opponent"] is not None:
        opponent += f" ({summary['elo_opponent']})"
    date = f" du {summary['date']}" if summary["date"] else ""
    opening = " ".join(v for v in (summary["eco"], summary["opening"]) if v) or "inconnue"
    result = summary["result"] or "?"

    sentences = [
        f"Partie d'échecs{date} : Nico ({nico}) contre {opponent}, ouverture {opening}, "
        f"résultat {result} ({_OUTCOME_FR[summary['outcome']]})."
    ]
    accuracies = [
        f"{_PHASE_FR[phase]} {summary[f'accuracy_{phase}']:.0f} %"
        for phase in _PHASES if summary[f"accuracy_{phase}"] is not None
    ]
    if accuracies:
        sentences.append("Précision " + ", ".join(accuracies) + ".")
    errors = (f"{summary['nico_inaccuracy']} imprécision(s), {summary['nico_mistake']} erreur(s), "
              f"{summary['nico_blunder']} gaffe(s)")
    if summary["first_error_nico"] is not None:
        errors += f" ; 1re erreur au coup {summary['first_error_nico']}"
    sentences.append(errors + ".")
    return " ".join(sentences)


def game_context_line(game: dict) -> str:
    """Ligne d'une fiche pour le contexte LLM (sprint 56) :
    « 2026-11-11 · blancs · contre X (1729) · victoire · French Defense · précision 88 % ».
    Jour : même règle que _game_day de /parties (date du PGN, sinon jour d'analyse)."""
    day = (game.get("date") or game.get("timestamp") or "")[:10].replace(".", "-")
    opponent = game.get("opponent") or "?"
    if game.get("elo_opponent"):
        opponent += f" ({game['elo_opponent']})"
    parts = [
        day,
        _COLOR_FR.get(game.get("nico_color"), "?"),
        f"contre {opponent}",
        _OUTCOME_FR.get(game.get("outcome"), "issue inconnue"),
        game.get("opening") or "ouverture inconnue",
    ]
    if game.get("accuracy") is not None:
        parts.append(f"précision {game['accuracy']:.0f} %")
    return " · ".join(parts)


def games_context_section(games: list[dict], n: int | None) -> str:
    """Section « Parties de Nico » : les n fiches les plus récentes (toutes si n est None),
    du plus récent au plus ancien. games est trié par timestamp croissant (load_chess_games)."""
    recent = games[::-1] if n is None else games[::-1][:n]
    header = f"[Parties de Nico — {len(recent)} plus récentes sur {len(games)}, fiches du palace]"
    return "\n".join([header] + [game_context_line(g) for g in recent])


# Seuil d'affichage des ouvertures dans le contexte LLM (sprint 57, #209).
_STATS_MIN_GAMES = 3


def games_stats_section(games: list[dict]) -> str:
    """Section « Statistiques d'échecs » (sprint 57, #209) sur toutes les fiches :
    performance Elo (omise si incalculable) puis V/N/D des ouvertures jouées au moins
    3 fois, de la plus jouée à la moins jouée. Même ligne que /ouvertures, réécrite ici
    pour ne pas importer interfaces/ (#204)."""
    lines = [f"[Statistiques d'échecs — calculées par le code sur {len(games)} fiches]"]
    perf = performance(games)
    if perf:
        lines.append(f"Performance Elo : {perf[0]} ({perf[1]} parties à issue et Elo adverse connus)")
    lines.append("Ouvertures jouées au moins 3 fois (groupe, couleur : V / N / D — % de victoires [parties]) :")
    lines += [
        f"{group} ({_COLOR_FR[color]}) : {s.wins} V, {s.draws} N, {s.losses} D — "
        f"{s.win_rate * 100:.0f} % [{s.games} parties]"
        for (group, color), s in sorted(opening_stats(games).items(), key=lambda item: -item[1].games)
        if s.games >= _STATS_MIN_GAMES
    ]
    return "\n".join(lines)
