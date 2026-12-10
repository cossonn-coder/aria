# tests/interfaces/test_meta_commands.py
#
# Sprint 40 (#131) : textes des métacommandes.

import json

from interfaces import meta_commands


def test_help_lists_every_command():
    text = meta_commands.help_text()
    for name, description in meta_commands.COMMANDS.items():
        assert f"/{name} — {description}" in text


def test_board_returns_configured_url(monkeypatch):
    monkeypatch.setattr(meta_commands.config, "board_url", "http://exemple:5002")
    assert meta_commands.board_text() == "http://exemple:5002"


# ── Tronçon 02 : consultations ───────────────────────────────────────────────

from datetime import datetime


def test_logs_count_default_and_cap():
    assert meta_commands.logs_count([]) == 30
    assert meta_commands.logs_count(["50"]) == 50
    assert meta_commands.logs_count(["500"]) == 200


def test_logs_text_joins_lines():
    assert meta_commands.logs_text(["a", "b"]) == "a\nb"


def test_errors_text_keeps_last_warnings_and_errors():
    lines = ["INFO ok", "WARNING w1", "ERROR e1", "Traceback (most recent call last):", "INFO fin"]
    assert meta_commands.errors_text(lines) == "WARNING w1\nERROR e1\nTraceback (most recent call last):"
    assert meta_commands.errors_text(["INFO ok"]) == "Aucune erreur récente."


def test_llm_text_keeps_last_ten_llm_lines():
    lines = [f"[LLM] groq (m) a répondu. {i}" for i in range(12)] + ["INFO autre"]
    text = meta_commands.llm_text(lines)
    assert text.splitlines() == lines[2:12]


def test_intents_text_lists_active_only():
    data = {
        "a": {"name": "échecs", "status": "active", "next_action": "analyser la partie"},
        "b": {"name": "lecture", "status": "active", "next_action": None},
        "c": {"name": "vieux", "status": "completed", "next_action": "x"},
    }
    assert meta_commands.intents_text(data) == "échecs — analyser la partie\nlecture"


def test_parties_text_all_games_of_the_day_with_stats():
    # 6 parties du jour (plus de 5), les deux formats de date, une fiche sans date, une d'hier.
    game = {"nico_color": "white", "outcome": "win", "opening": "Italian Game"}
    games = [{**game, "date": "2026.11.03", "opponent": "hier"}]
    games += [{**game, "date": "2026.11.04", "opponent": f"adv{i}"} for i in range(1, 5)]
    games.append({**game, "date": "", "timestamp": "2026-11-04T09:00:00+00:00", "opponent": "sans_date"})
    games.append({**game, "date": "2026-11-04", "opponent": "adv6", "elo_opponent": 1500,
                  "nico_color": "black", "outcome": "loss", "opening": "Dutch Defense"})
    assert meta_commands.parties_text(games, today="2026-11-04", details=True).splitlines() == [
        "blancs · contre adv1 · victoire · Italian Game",
        "blancs · contre adv2 · victoire · Italian Game",
        "blancs · contre adv3 · victoire · Italian Game",
        "blancs · contre adv4 · victoire · Italian Game",
        "noirs · contre adv6 (1500) · défaite · Dutch Defense",
        "blancs · contre sans_date · victoire · Italian Game",
        "",
        "Italian Game (blancs) : 5 V, 0 N, 0 D — 100 % [5 parties]",
        "Dutch Defense (noirs) : 0 V, 0 N, 1 D — 0 % [1 partie]",
        "",
        "Aujourd'hui : 5 V, 1 D — 83 % · performance 700 [1 partie]",
    ]
    assert meta_commands.parties_text(games, today="2026-11-05", details=True) == "Aucune partie aujourd'hui."


def test_parties_opening_text_report_of_the_day_only():
    game = {"nico_color": "black", "opening": "Scandinavian Defense", "opponent": "adv"}
    games = [{**game, "date": "2026.11.03", "outcome": "loss"},
             {**game, "date": "2026.11.04", "outcome": "win"},
             {**game, "date": "2026.11.04", "outcome": "loss", "opening": "Italian Game"}]
    assert meta_commands.parties_opening_text(games, "scandinavian", today="2026-11-04") == (
        "Scandinavian Defense (noirs) : 1 V — 100 % [1 partie]")
    assert meta_commands.parties_opening_text(games, "scandinavian", today="2026-11-05") == (
        "Aucune partie aujourd'hui.")


def test_openings_text_format_order_and_unknown_line():
    goring = {"opening": "x", "opening_group": "Göring Gambit", "nico_color": "white", "accuracy": 80.0}
    games = [{**goring, "outcome": o} for o in ["win"] * 5 + ["loss"] * 3]
    games += [{"opening": "x", "opening_group": "Dutch Defense", "nico_color": "black", "outcome": "draw",
               "accuracy": 89.0},
              {**goring, "outcome": "unknown"}]

    # Sprint 74 : seconde ligne de précision ; moyenne toutes ouvertures (8 × 80 + 89) / 9 = 81.
    assert meta_commands.openings_text(games).splitlines() == [
        "Dutch Defense (noirs) : 0 V, 1 N, 0 D — 0 % [1 partie]",
        "  🎯 89,0 % (+8,0 vs ta moyenne) · 0,00 erreur et 0,0 coups de théorie par partie · 🔵",
        "Göring Gambit (blancs) : 5 V, 0 N, 3 D — 62 % [8 parties]",
        "  🎯 80,0 % (−1,0 vs ta moyenne) · 0,00 erreur et 0,0 coups de théorie par partie · ✳️",
        "Issue inconnue, non comptée : 1 fiche(s)",
    ]
    assert meta_commands.openings_text([]) == meta_commands.NO_OPENINGS


def _opening_game(outcome, color="white", group="Göring Gambit", **extra):
    return {"opening": "x", "opening_group": group, "nico_color": color, "outcome": outcome, **extra}


def _plies(color, **win_by_move):
    """plies_json : un coup de chaque couleur par numéro ; l'adversaire porte un leurre."""
    other = "black" if color == "white" else "white"
    plies = []
    for key, win in win_by_move.items():
        number = int(key[1:])
        plies += [{"color": color, "move_number": number, "win_before": win},
                  {"color": other, "move_number": number, "win_before": 1.0}]
    return json.dumps(plies)


def test_opening_report_full_text():
    games = [
        _opening_game("win", n_plies=40, elo_opponent=1500, plies_json=_plies("white", m10=70.0, m20=90.0)),
        _opening_game("win", n_plies=50, elo_opponent=1601, plies_json=_plies("white", m10=60.0, m20=80.5)),
        _opening_game("draw", n_plies=60, plies_json=_plies("white", m10=50.0)),
        _opening_game("loss", n_plies=30, elo_opponent=1400, plies_json=_plies("white", m10=40.0, m20=30.0)),
        _opening_game("unknown", n_plies=999, elo_opponent=9999),
    ]
    assert meta_commands.opening_report_text(games, "Göring Gambit").splitlines() == [
        "Coups par partie en moyenne : 22,5",
        "Elo adverse moyen : victoires 1550, défaites 1400",
        "% de gain au coup 10 : victoires 65,0, nulles 50,0, défaites 40,0",
        "% de gain au coup 20 : victoires 85,2, défaites 30,0",
        "Göring Gambit (blancs) : 2 V, 1 N, 1 D — 50 % [4 parties]",
        "Performance : 1621 [3 parties]",
    ]


def test_opening_report_recent_games_only_above_five_sorted_by_date():
    # Chargées dans l'ordre d'analyse : la seule défaite a la date de partie la plus ancienne.
    games = [_opening_game("win", date=f"2026.10.0{i}", timestamp=f"2026-11-0{i}") for i in range(2, 6)]
    games.append(_opening_game("loss", date="2026.10.01", timestamp="2026-11-09"))
    assert "dernières" not in meta_commands.opening_report_text(games, "goring")

    games.append(_opening_game("win", timestamp="2026-10-06T10:00:00"))  # sans date : timestamp[:10]
    lines = meta_commands.opening_report_text(games, "goring").splitlines()
    assert lines[-1].endswith("[6 parties]")
    assert lines[-2] == "5 dernières : 5 V — 100 %"


def test_opening_report_no_game_at_move_20_omits_line():
    games = [_opening_game("win", plies_json=_plies("white", m10=70.0))]
    text = meta_commands.opening_report_text(games, "goring")
    assert "coup 10" in text
    assert "coup 20" not in text
    # Fiche sans aucune donnée de détail : le bilan seul, au singulier.
    assert meta_commands.opening_report_text([_opening_game("win")], "goring") == (
        "Göring Gambit (blancs) : 1 V — 100 % [1 partie]"
    )


def test_opening_report_query_matching():
    games = [_opening_game("win"), _opening_game("win", group="Danish Gambit"),
             _opening_game("win", group="Gambit"), _opening_game("win", group="Dutch Defense")]
    assert meta_commands.opening_report_text(games, "GORING").startswith("Göring Gambit (blancs)")
    # Égalité exacte : ce groupe seul, même si d'autres le contiennent.
    assert meta_commands.opening_report_text(games, "gambit").startswith("Gambit (blancs)")
    assert meta_commands.opening_report_text(games, "gamb") == (
        "Plusieurs ouvertures correspondent : Danish Gambit, Gambit, Göring Gambit."
    )
    assert meta_commands.opening_report_text(games, "najdorf") == (
        "Aucune ouverture ne correspond à « najdorf ». Liste : /ouvertures"
    )


def test_opening_report_two_colors_two_sections_most_played_last():
    games = [_opening_game("win"), _opening_game("loss", color="black"), _opening_game("draw", color="black")]
    assert meta_commands.opening_report_text(games, "goring") == (
        "Göring Gambit (blancs) : 1 V — 100 % [1 partie]\n\nGöring Gambit (noirs) : 1 N, 1 D — 0 % [2 parties]"
    )


def test_performance_line_with_last_five():
    # 6 parties à Elo adverse 1500 : la plus ancienne (date) est la seule défaite.
    games = [_opening_game("win", elo_opponent=1500, date=f"2026.10.0{i}", accuracy=80.0) for i in range(2, 7)]
    games.append(_opening_game("loss", elo_opponent=1500, date="2026.10.01", accuracy=80.0))
    lines = meta_commands.opening_report_text(games, "goring").splitlines()
    assert lines[-1] == "Performance : 1780 [6 parties] · 5 dernières : 2300"
    assert meta_commands.openings_text(games).splitlines()[-1] == lines[-1]


# ── Sprint 53 : périodes et classement par précision ─────────────────────────

def test_parse_period_args():
    assert meta_commands.parse_period_args(["goring", "week"]) == ("goring", "week", None, False, False, False)
    assert meta_commands.parse_period_args(["month"]) == ("", "month", None, False, False, False)
    assert meta_commands.parse_period_args(["goring"]) == ("goring", None, None, False, False, False)
    assert meta_commands.parse_period_args(["Année"]) == ("", "year", None, False, False, False)
    # Sprint 64 : cadence et details à n'importe quelle place.
    assert meta_commands.parse_period_args(["evans", "blitz", "week"]) == ("evans", "week", "blitz", False, False, False)
    assert meta_commands.parse_period_args(["Détails", "rapide"]) == ("", None, "rapide", True, False, False)


def test_parties_text_week_stats_only_and_period_bilan():
    game = {"nico_color": "white", "outcome": "win", "opening": "Italian Game", "opponent": "adv"}
    games = [{**game, "date": "2026.10.28"},  # hors fenêtre (8 jours avant)
             {**game, "date": "2026.10.29"}, {**game, "date": "2026.11.04", "outcome": "loss"}]
    assert meta_commands.parties_text(games, today="2026-11-04", period="week", details=True).splitlines() == [
        "blancs · contre adv · victoire · Italian Game",
        "blancs · contre adv · défaite · Italian Game",
        "",
        "Italian Game (blancs) : 1 V, 0 N, 1 D — 50 % [2 parties]",
        "",
        "7 derniers jours : 1 V, 1 D — 50 %",
    ]
    assert meta_commands.parties_text(games, today="2026-12-31", period="week", details=True) == (
        "Aucune partie sur les 7 derniers jours.")


def test_ranking_seven_games_best_five_then_worst_two_above_bilan():
    games = [_opening_game("win", accuracy=float(a), opponent=f"adv{a}", date="2026.11.04")
             for a in (70, 95, 60, 80, 90, 85, 75)]
    games.append(_opening_game("loss", opponent="sans_precision", date="2026.11.04"))
    lines = meta_commands.parties_text(games, today="2026-11-04", period="week", details=True).splitlines()
    start = lines.index("🏆 5 meilleures :")
    assert lines[start:] == [
        "🏆 5 meilleures :",
        "95 % · Göring Gambit (blancs) · contre adv95 · victoire · 2026-11-04",
        "90 % · Göring Gambit (blancs) · contre adv90 · victoire · 2026-11-04",
        "85 % · Göring Gambit (blancs) · contre adv85 · victoire · 2026-11-04",
        "80 % · Göring Gambit (blancs) · contre adv80 · victoire · 2026-11-04",
        "75 % · Göring Gambit (blancs) · contre adv75 · victoire · 2026-11-04",
        "📉 5 pires :",
        "60 % · Göring Gambit (blancs) · contre adv60 · victoire · 2026-11-04",
        "70 % · Göring Gambit (blancs) · contre adv70 · victoire · 2026-11-04",
        "",
        "7 derniers jours : 7 V, 1 D — 88 %",
    ]


def test_ranking_three_games_single_list_above_color_sections():
    games = [_opening_game("win", accuracy=91.6, opponent="a", elo_opponent=1340, date="2026.11.06"),
             _opening_game("loss", accuracy=55.0, opponent="b", date="2026.11.05"),
             _opening_game("draw", color="black", accuracy=70.0, opponent="c", date="2026.11.05")]
    blocks = meta_commands.opening_report_text(games, "goring").split("\n\n")
    assert blocks[0].splitlines() == [
        "Par précision :",
        "92 % · Göring Gambit (blancs) · contre a (1340) · victoire · 2026-11-06",
        "70 % · Göring Gambit (noirs) · contre c · nulle · 2026-11-05",
        "55 % · Göring Gambit (blancs) · contre b · défaite · 2026-11-05",
    ]
    assert blocks[1].startswith("Göring Gambit (noirs)")
    assert "Göring Gambit (blancs) : 1 V, 1 D" in blocks[-1]


def test_status_text():
    status = {
        "started_at": datetime(2026, 10, 29, 8, 0),
        "now": datetime(2026, 10, 29, 10, 5),
        "commit": "ca132e1",
        "branch": "feat/sprint40-metacommandes",
        "rss_mb": 812,
        "counts": {"aria_episodic": 120, "aria_conversation": 40},
        "quarantine": 3,
    }
    text = meta_commands.status_text(status)
    assert "29/10 08:00 (2 h 05)" in text
    assert "Commit ca132e1 sur feat/sprint40-metacommandes" in text
    assert "812 Mo" in text
    assert "aria_episodic : 120" in text
    assert "Quarantaine : 3 dossier(s)" in text


# ── Sprint 56, tronçon 02 : /issue ───────────────────────────────────────────

def test_issue_picks_latest_game_and_computes_result():
    games = [
        {"id": "a", "opponent": "Tailor4321", "date": "2026.11.10", "nico_color": "white"},
        {"id": "b", "opponent": "tailor4321", "date": "2026.11.11", "nico_color": "black"},
        {"id": "c", "opponent": "Autre", "date": "2026.11.12", "nico_color": "white"},
    ]
    opponent, outcome, _ = meta_commands.parse_issue_args(["TAILOR4321", "Victoire"])
    game = meta_commands.latest_game_against(games, opponent)
    assert game["id"] == "b"
    assert (outcome, meta_commands.result_for(outcome, game["nico_color"])) == ("win", "0-1")
    assert meta_commands.parse_issue_args(["x", "Défaite"])[1] == "loss"
    assert meta_commands.issue_text(game, outcome) == "✅ Issue corrigée : contre tailor4321 (2026-11-11) → victoire."


def test_issue_no_game_and_bad_args():
    assert meta_commands.latest_game_against([], "Inconnu") is None
    assert meta_commands.no_game_against_text("Inconnu") == "Aucune partie contre Inconnu."
    assert meta_commands.parse_issue_args(["Tailor4321"]) is None
    assert meta_commands.parse_issue_args(["Tailor4321", "gain"]) is None
    assert meta_commands.parse_issue_args(["victoire", "defaite", "x"]) is None


def test_issue_several_keywords_any_order():
    """Sprint 78 : issue et cadence ensemble, à n'importe quelle place."""
    assert meta_commands.parse_issue_args(["GianLuca", "longue", "défaite"]) == ("GianLuca", "loss", "longue")
    assert meta_commands.parse_issue_args(["défaite", "GianLuca"]) == ("GianLuca", "loss", None)
    assert meta_commands.parse_issue_args(["GianLuca"]) is None


def test_parse_period_args_period_anywhere():
    """Sprint 78 : la période est reconnue à n'importe quelle place."""
    assert meta_commands.parse_period_args(["semaine", "sicilienne"]) == ("sicilienne", "week", None, False, False, False)


# ── /consigne, /consignes (sprint 56, tronçon 04) ────────────────────────────

def test_consigne_args_and_texts():
    assert meta_commands.parse_consigne_args(["retire", "2"]) == ("remove", "2")
    assert meta_commands.parse_consigne_args(["réponds", "court"]) == ("add", "réponds court")
    assert meta_commands.parse_consigne_args([]) is None
    assert meta_commands.consigne_added_text(3, "réponds court") == "📌 Consigne 3 enregistrée : réponds court"
    assert meta_commands.consigne_removed_text(2, "x") == "🗑️ Consigne 2 retirée : x"
    assert meta_commands.no_consigne_text("9") == "Pas de consigne 9. Liste : /consignes"
    assert meta_commands.consignes_text([{"text": "a"}, {"text": "b"}]) == "1. a\n2. b"
    assert meta_commands.consignes_text([]) == "Aucune consigne."


# ── Sprint 64 : tri, cadence, /parties court ─────────────────────────────────

def test_opening_stat_lines_tie_broken_by_win_rate_then_draws():
    games = [_opening_game(o, group="A") for o in ("win", "loss", "loss")]
    games += [_opening_game(o, group="B") for o in ("win", "draw", "loss")]
    games += [_opening_game(o, group="C") for o in ("win", "win", "loss")]
    assert [line.split(" (")[0] for line in meta_commands._opening_stat_lines(games)] == ["C", "B", "A"]


def test_game_cadence_chess_com_rule():
    assert [meta_commands.game_cadence(tc) for tc in ("600", "180+2", "300+3", "")] == [
        "rapide", "blitz", "blitz", None]


def test_filter_cadence_excludes_unknown():
    games = [{"time_control": "600"}, {"time_control": "300"}, {"time_control": ""}]
    assert meta_commands.filter_cadence(games, "blitz") == [{"time_control": "300"}]
    assert meta_commands.filter_cadence(games, None) == games


def test_parties_text_short_default():
    games = [_opening_game("win", date="2026.11.04", elo_opponent=1500)]
    games += [_opening_game(o, date=f"2026.10.{d:02d}") for o, d in zip(["loss"] * 3 + ["win"] * 8, range(1, 12))]
    assert meta_commands.parties_text(games, today="2026-11-04").splitlines() == [
        "Aujourd'hui : 1 V — 100 % · performance 2300 [1 partie]",
        "10 dernières : 9 V, 1 D — 90 %",
    ]
    assert meta_commands.parties_text(games[1:3], today="2026-11-04").splitlines() == [
        "Aucune partie aujourd'hui.",
        "2 dernières : 2 D — 0 %",
    ]


def test_openings_text_without_ranking():
    games = [_opening_game("win", accuracy=float(a), opponent=f"adv{a}") for a in (70, 95, 60, 80, 90, 85, 75)]
    text = meta_commands.openings_text(games)
    assert "meilleures" not in text and "pires" not in text and "Par précision" not in text


def test_parties_text_details_with_link_html_lines():
    # Sprint 65 (62-3) : avec link, lignes de partie et classement en liens, texte échappé.
    link = lambda g: f"https://t.me/bot?startapp={g['id'].removeprefix('chess_game_')}"
    games = [_opening_game("win", accuracy=90.0, opponent="a&b", date="2026.11.04", id="chess_game_0123456789abcdef")]
    lines = meta_commands.parties_text(games, today="2026-11-04", details=True, link=link).splitlines()
    url = "https://t.me/bot?startapp=0123456789abcdef"
    assert lines[0] == f'<a href="{url}">blancs · contre a&amp;b · victoire · x</a>'
    assert f'<a href="{url}">90 % · Göring Gambit (blancs) · contre a&amp;b · victoire · 2026-11-04</a>' in lines
    blocks = meta_commands.opening_report_text(games, "goring", link=link).split("\n\n")
    assert blocks[0].splitlines()[1].startswith(f'<a href="{url}">90 %')


# ── Sprint 74 : précision dans /ouvertures, cadence longue, /issue cadence ───

def test_openings_text_opponent_accuracy_keeps_its_count():
    games = [_opening_game("win", accuracy=90.0, accuracy_opponent=70.0), _opening_game("loss", accuracy=90.0)]
    line = meta_commands.openings_text(games).splitlines()[1]
    assert line.startswith("  🎯 90,0 % (+0,0 vs ta moyenne) · adv. 70,0 % [1 partie] · ")


def test_game_cadence_long_and_filter_prefers_field():
    assert [meta_commands.game_cadence(tc) for tc in ("1800", "900+10", "900+15")] == ["longue", "rapide", "longue"]
    games = [{"time_control": "600", "cadence": "longue"}, {"time_control": "1800"}, {"time_control": "600"}]
    assert meta_commands.filter_cadence(games, "longue") == games[:2]
    assert meta_commands.parse_period_args(["longue"])[2] == "longue"


def test_issue_cadence_word():
    assert meta_commands.parse_issue_args(["Jonathan", "Longue"]) == ("Jonathan", None, "longue")
    assert meta_commands.parse_issue_args(["x", "nulle"]) == ("x", "draw", None)
    game = {"opponent": "Jonathan", "date": "2026.12.02"}
    assert meta_commands.cadence_text(game, "longue") == "✅ Cadence corrigée : contre Jonathan (2026-12-02) → longue."


# ── Sprint 74 : /precision ───────────────────────────────────────────────────

def _precision_game(group="Dutch Defense", color="black", accuracy=80.0, opponent=85.0, outcome="win",
                    phase="opening", n_moves=3, motifs=None, win_before=50.0):
    """Fiche sans rejeu nécessaire : n_moves coups par camp, tous de la phase donnée."""
    plies = []
    for i in range(n_moves):
        for side in ("white", "black"):
            plies.append({"color": side, "move_number": i + 1, "uci": "0000", "phase": phase,
                          "win_before": win_before if side == color else 100 - win_before,
                          "win_after": 50.0, "loss": 0.0, "quality": "best",
                          "motifs": motifs if side == color else []})
    return {"opening": "x", "opening_group": group, "nico_color": color, "outcome": outcome,
            "accuracy": accuracy, "accuracy_opponent": opponent, "plies_json": json.dumps(plies)}


def test_parse_precision_args_mixed():
    assert meta_commands.parse_precision_args(["Phase", "noirs", "dutch", "blitz", "defense", "mois"]) == (
        "phase", "dutch defense", "black", "month", "blitz", False)
    assert meta_commands.parse_precision_args([]) == ("ouverture", "", None, "all", None, False)
    assert meta_commands.parse_precision_args(["dutch", "blancs"]) == ("ouverture", "dutch", "white", "all", None, False)


def test_precision_opening_axis_gap_sort_and_mask():
    games = [_precision_game(accuracy=80.0, opponent=82.5) for _ in range(5)]
    games += [_precision_game(group="Göring Gambit", color="white", accuracy=90.0, opponent=None) for _ in range(5)]
    games += [_precision_game(group="Philidor Defense", accuracy=70.0)]
    assert meta_commands.precision_text(games).splitlines() == [
        "Göring Gambit (blancs) : 🎯 90,0 % [5 parties] · adv. 100,0 % · écart −10,0 · 🔵",
        "Dutch Defense (noirs) : 🎯 80,0 % [5 parties] · adv. 82,5 % · écart −2,5 · ✳️",
        "1 ligne masquée (moins de 5)",
    ]
    assert meta_commands.precision_text(games, color="white", query="goring").startswith("Göring Gambit (blancs)")
    assert meta_commands.precision_text(games, period="day", today="2000-01-01") == meta_commands.NO_PRECISION_GAMES


def test_precision_tactic_axis_without_peers():
    lines = meta_commands.precision_text([_precision_game(n_moves=5, motifs=["fork"])], axis="tactique").splitlines()
    assert lines[0] == "Fourchette : trouvée 100 % [5 coups] · précision 100 % · adv. —"
    assert "Roque : non suivi" in lines
    assert lines[-1].endswith("masquées (moins de 5)")


def test_precision_endgame_axis():
    games = [_precision_game(phase="endgame", win_before=80.0) for _ in range(5)]
    lines = meta_commands.precision_text(games, axis="finale").splitlines()
    assert lines[:3] == [
        "Victoire en finale :",
        "Meilleure : 100,0 % [5 parties] · adv. —",
        "2 lignes masquées (moins de 5)",
    ]
    assert lines[3:5] == ["", "Précision en finale :"]
    # Coups nuls « 0000 » : la position initiale reste, matériel avec dames → thème Dame.
    assert lines[-3:] == ["Dame : 🎯 100,0 % [15 coups] · adv. 100,0 % · écart +0,0 · 🔵",
                          "Générale : 🎯 100,0 % [15 coups] · adv. 100,0 % · écart +0,0 · 🔵",
                          "3 lignes masquées (moins de 5)"]


def _cp_game():
    """Nico blancs, ouverture 50 → 75 %, milieu chute 75 → 25 % au coup 2, finale 25 → 50 %."""
    rows = [("white", "opening", 50, 50), ("black", "opening", 50, 50),
            ("white", "middlegame", 75, 25), ("black", "middlegame", 75, 75),
            ("white", "endgame", 25, 50), ("black", "endgame", 50, 50)]
    plies = [{"color": c, "move_number": i // 2 + 1, "uci": "0000", "phase": ph, "win_before": wb,
              "win_after": wa, "loss": 0.0, "quality": "best"} for i, (c, ph, wb, wa) in enumerate(rows)]
    return {"opening": "x", "opening_group": "Dutch Defense", "nico_color": "white", "outcome": "win",
            "accuracy": 80.0, "plies_json": json.dumps(plies)}


def test_precision_centipions_axis():
    """Sprint 78 : axe centipions (alias cp), une ligne par ouverture et couleur, en pions, + blancs / − noirs."""
    assert meta_commands.parse_precision_args(["cp"])[0] == "centipions"
    lines = meta_commands.precision_text([_cp_game() for _ in range(5)], axis="centipions").splitlines()
    assert lines == ["Dutch Defense (blancs) : fin +0.00 · ouverture +2.98 · milieu −5.97 · finale +2.98 [5 parties]"]


def test_precision_centipions_sorted_by_nico_advantage():
    """Tri décroissant sur l'avantage de Nico (valeur inversée avec les noirs) : fin à égalité (0),
    départage par l'ouverture, +2.98 pour Nico blancs devant −2.98 pour Nico noirs, malgré l'ordre alphabétique."""
    black = {**_cp_game(), "opening_group": "Caro-Kann Defense", "nico_color": "black"}
    games = [_cp_game() for _ in range(5)] + [dict(black) for _ in range(5)]
    lines = meta_commands.precision_text(games, axis="centipions").splitlines()
    assert [line.split(" : ")[0] for line in lines] == ["Dutch Defense (blancs)", "Caro-Kann Defense (noirs)"]


def test_precision_centipions_sort_word():
    """/precision cp milieu : tri sur le milieu (−5.97 pour Nico blancs, +5.97 donc avantage noirs pour Nico
    noirs) : la ligne noirs passe devant ; le mot n'est pas pris pour un nom d'ouverture."""
    black = {**_cp_game(), "opening_group": "Caro-Kann Defense", "nico_color": "black"}
    games = [_cp_game() for _ in range(5)] + [dict(black) for _ in range(5)]
    axis, query, color, period, _, worst = meta_commands.parse_precision_args(["cp", "milieu"])
    lines = meta_commands.precision_text(games, axis, query, color, period, worst=worst).splitlines()
    assert [line.split(" : ")[0] for line in lines] == ["Caro-Kann Defense (noirs)", "Dutch Defense (blancs)"]


# ── Sprint 74 : option « pire » ──────────────────────────────────────────────

def test_parse_pire_anywhere():
    assert meta_commands.parse_period_args(["dutch", "Pire", "blitz"]) == ("dutch", None, "blitz", False, True, False)
    assert meta_commands.parse_period_args(["pire"]) == ("", None, None, False, True, False)
    assert meta_commands.parse_precision_args(["pire"]) == (None, "", None, "all", None, True)
    assert meta_commands.parse_precision_args(["phase", "pire", "noirs"]) == ("phase", "", "black", "all", None, True)


def test_worst_openings_three_blocks():
    games = [_precision_game(group="Dutch Defense", accuracy=70.0, opponent=80.0, outcome="loss") for _ in range(5)]
    games += [_precision_game(group="Göring Gambit", color="white", accuracy=90.0, opponent=85.0) for _ in range(5)]
    games += [_precision_game(group="Philidor Defense", accuracy=50.0, outcome="loss")]
    blocks = meta_commands.worst_openings_text(games).split("\n\n")
    assert [b.splitlines()[0] for b in blocks] == [
        "📉 % de victoires :", "📉 Précision vs ta moyenne :", "📉 Écart vs adversaires :"]
    assert "Philidor" not in "\n".join(blocks)
    assert blocks[0].splitlines()[-1] == "Dutch Defense (noirs) : 0 V, 0 N, 5 D — 0 % [5 parties]"
    # Moyenne générale (5 × 70 + 5 × 90 + 50) / 11 ≈ 77,3.
    assert blocks[1].splitlines()[-1] == "Dutch Defense (noirs) : 🎯 70,0 % (−7,3 vs ta moyenne) [5 parties]"
    assert blocks[2].splitlines()[-1] == (
        "Dutch Defense (noirs) : 🎯 70,0 % · adv. 80,0 % · écart −10,0 [5 parties]")


def test_precision_worst_all_axes():
    games = [_precision_game(accuracy=70.0, opponent=80.0, n_moves=5) for _ in range(5)]
    games += [_precision_game(group="Göring Gambit", color="white", phase="endgame", win_before=80.0, n_moves=5)
              for _ in range(5)]
    lines = meta_commands.precision_text(games, axis=None).splitlines()
    assert 0 < len(lines) <= 10
    assert not any("Générale" in line or "trouvée" in line for line in lines)
    assert lines[-1].startswith("Ouverture · Dutch Defense (noirs) : 🎯 70,0 % [5 parties] · adv. 80,0 % · écart −10,0")
    gaps = [float(line.split("écart ")[1].split(" ")[0].replace(",", ".").replace("−", "-")) for line in lines]
    assert gaps == sorted(gaps, reverse=True)


def test_worst_games_restricted_to_opening():
    games = [{**_precision_game(accuracy=float(a)), "id": f"chess_game_{a}", "date": "2026.11.04"}
             for a in (60, 90, 75)]
    games += [{**_precision_game(group="Göring Gambit", color="white", accuracy=40.0), "date": "2026.11.04"}]
    lines = meta_commands.worst_games_text(games, "dutch").splitlines()
    assert lines[0] == "📉 3 parties les moins précises :"
    assert all("Dutch Defense" in line for line in lines[1:])
    assert lines[-1].startswith("60 % · Dutch Defense (noirs)")


# ── /faits (sprint 77, tronçon 02) ───────────────────────────────────────────

def test_faits_text():
    facts = [{"text": "code 8426", "timestamp": "2026-12-09T10:00:00+00:00"}]
    assert meta_commands.facts_text(facts) == "1. (2026-12-09) code 8426"
    assert meta_commands.facts_text([]) == "Aucun fait retenu."


# ── Sprint 79 : parties perdues au temps ─────────────────────────────────────

def test_parse_temps_anywhere():
    assert meta_commands.parse_period_args(["temps", "blitz"]) == ("", None, "blitz", False, False, True)


def _time_game(termination: str, win_after: float, opening: str = "Italian Game") -> dict:
    """Fiche perdue par Nico (noirs) ; dernier demi-coup de Nico à win_after % de gain."""
    plies = [{"color": "white", "move_number": 38, "phase": "endgame", "win_before": 50.0, "win_after": 50.0},
             {"color": "black", "move_number": 38, "phase": "endgame", "win_before": 50.0, "win_after": win_after}]
    return {"outcome": "loss", "termination": termination, "nico_color": "black", "opponent": "ibrahim854",
            "elo_opponent": 1308, "accuracy": 69.4, "opening": opening, "opening_group": opening,
            "date": "2026.12.10", "plies_json": json.dumps(plies)}


def test_time_losses_text():
    games = [_time_game("Ibrahim Tharwat won on time", 90.0),
             _time_game("ibrahim854 won on time", 10.0),
             _time_game("ibrahim854 won by resignation", 10.0)]
    lines = meta_commands.time_losses_text(games).splitlines()
    assert len(lines) == 7 and lines[2] == "" and lines[4] == ""
    assert lines[3].startswith("⏱️ Pendule absente")
    assert lines[0].startswith("Italian Game (noirs) · contre ibrahim854 (1308) · 38 coups · 🎯 69 % · fin −")
    assert lines[-2] == "Perdues au temps : 2 · gagnantes 1 · équilibrées 0 · perdantes 1"
    assert lines[-1] == "Ouvertures les plus touchées : Italian Game (noirs) 2"


def test_time_losses_text_slow_moves_block():
    game = _time_game("ibrahim854 won on time", 10.0)
    plies = json.loads(game["plies_json"])
    plies[0]["clock"], plies[1]["clock"] = 170, 150
    game.update(plies_json=json.dumps(plies), time_control="180")
    lines = meta_commands.time_losses_text([game]).splitlines()
    assert lines[2] == "⏱️ Coups de 20 s ou plus : 1 [1 parties avec pendule sur 1]"
    assert lines[3] == "Par phase : finale 1 (30 s)"
    assert lines[4] == "Un seul coup tenait 0 · très bon coup 0 · plusieurs coups 0 · inconnu 1"
