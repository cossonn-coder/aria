# aria/interfaces/meta_commands.py
#
# Métacommandes Telegram (sprint 40, #131).
#
# Responsabilité : bâtir le texte des réponses aux commandes /xxx.
# Les handlers Telegram (minces) vivent dans TelegramInterface ; les
# commandes ne passent pas par le kernel et ne sont pas écrites dans
# l'historique de conversation.

import html
import json
import subprocess
import unicodedata
from datetime import date, datetime, timedelta
from pathlib import Path

from chess_coach.clock import _LONG_MIN, lost_on_time, slow_moves
from chess_coach.conversion import _WIN_MIN
from chess_coach.level import performance
from chess_coach import player_stats
from chess_coach.player_model import game_opening_group, opening_stats
from chess_coach.summary import _COLOR_FR, _OUTCOME_FR
from config import config
from intent.intent_store import STORE_PATH

# Nom → description courte. Sert à /help et à set_my_commands
# (auto-complétion Telegram). Les tronçons 02-03 y ajoutent leurs commandes.
COMMANDS = {
    "help": "Liste des commandes",
    "reboot": "Redémarre ARIA",
    "board": "Lien de l'échiquier",
    "again": "Renvoie ma dernière réponse",
}

REBOOT_TEXT = "🔄 Redémarrage… (≈ 15 s)"
BACK_TEXT = "✅ De retour."
NOTHING_TO_RESEND = "Rien à renvoyer."


def help_text() -> str:
    """Une ligne par commande : « /nom — description »."""
    return "\n".join(f"/{name} — {description}" for name, description in COMMANDS.items())


def board_text() -> str:
    """URL de l'échiquier ARIA."""
    return config.board_url


# =========================================================
# CONSULTATIONS (tronçon 02) — lecture seule
# =========================================================
# Chaque commande se coupe en deux : une lecture (sous-processus, fichier,
# bridge) et une fonction de texte pure, testée sur des entrées factices.
# Les lectures sont bloquantes et courtes : le handler les passe par
# asyncio.to_thread.

COMMANDS.update({
    "status": "État d'ARIA (uptime, commit, mémoire)",
    "logs": "Dernières lignes du journal (/logs N)",
    "errors": "Avertissements et erreurs récents",
    "llm": "Derniers appels LLM",
    "intents": "Intents actifs",
    "parties": "Bilan du jour et des 10 dernières (/parties [ouverture] [rapide|blitz|longue] [details] [temps] [week|month|year|all])",
    "ouvertures": "Statistiques par ouverture (/ouvertures [nom] [rapide|blitz|longue] [day|week|month|year|all])",
})

# Racine du projet : cwd des appels git.
PROJECT_ROOT = Path(__file__).resolve().parent.parent

# Heure de démarrage du process : ce module est importé au lancement du bot.
STARTED_AT = datetime.now()

LOGS_DEFAULT = 30
LOGS_MAX = 200
JOURNAL_SCAN = 2000
ERRORS_SHOWN = 20
LLM_SHOWN = 10
NO_ERRORS = "Aucune erreur récente."
NO_LLM = "Aucun appel LLM récent."
NO_INTENTS = "Aucun intent actif."
NO_PARTIES = "Aucune partie aujourd'hui."
NO_OPENINGS = "Aucune partie enregistrée : pas de statistiques d'ouverture."


def _run(args: list[str]) -> str:
    """Sous-processus court, sortie standard en texte."""
    result = subprocess.run(args, capture_output=True, text=True, timeout=10, cwd=PROJECT_ROOT)
    return result.stdout


def journal_lines(n: int) -> list[str]:
    """Les n dernières lignes du journal du service aria."""
    return _run(["journalctl", "-u", "aria", "-n", str(n), "-o", "cat", "--no-pager"]).splitlines()


# ── /logs ────────────────────────────────────────────────────────────────────

def logs_count(args: list[str]) -> int:
    """N de « /logs N » : 30 par défaut, plafonné à 200."""
    if args and args[0].isdigit():
        return min(int(args[0]), LOGS_MAX)
    return LOGS_DEFAULT


def logs_text(lines: list[str]) -> str:
    return "\n".join(lines) or "Journal vide."


# ── /errors, /llm ────────────────────────────────────────────────────────────

def errors_text(lines: list[str]) -> str:
    """Les 20 dernières lignes WARNING / ERROR / Traceback."""
    hits = [l for l in lines if "WARNING" in l or "ERROR" in l or "Traceback" in l]
    return "\n".join(hits[-ERRORS_SHOWN:]) or NO_ERRORS


def llm_text(lines: list[str]) -> str:
    """Les 10 dernières lignes [LLM] (réponses, providers sautés)."""
    hits = [l for l in lines if "[LLM]" in l]
    return "\n".join(hits[-LLM_SHOWN:]) or NO_LLM


# ── /intents ─────────────────────────────────────────────────────────────────

def read_intents() -> dict:
    """JSON brut des intents (sans load_intents, qui recalcule des embeddings)."""
    if not STORE_PATH.exists():
        return {}
    return json.loads(STORE_PATH.read_text())


def intents_text(data: dict) -> str:
    """« nom — prochaine action » pour chaque intent actif."""
    lines = []
    for intent in data.values():
        if intent.get("status") != "active":
            continue
        name = intent.get("name", "")
        next_action = intent.get("next_action")
        lines.append(f"{name} — {next_action}" if next_action else name)
    return "\n".join(lines) or NO_INTENTS


# ── /parties ─────────────────────────────────────────────────────────────────

def _game_day(game: dict) -> str:
    """Jour AAAA-MM-JJ d'une fiche : date du PGN (« . » ou « - »), sinon jour d'analyse."""
    return (game.get("date") or game.get("timestamp") or "")[:10].replace(".", "-")


# Période (sprint 53) : mot accepté (sans accent ni casse) → clé canonique.
_PERIOD_WORDS = {
    "day": "day", "jour": "day", "week": "week", "semaine": "week", "month": "month",
    "mois": "month", "year": "year", "annee": "year", "all": "all", "tout": "all",
}
# Fenêtre glissante finissant aujourd'hui, en jours (aujourd'hui compris) ; None = tout.
_PERIOD_DAYS = {"day": 1, "week": 7, "month": 30, "year": 365, "all": None}
# Taille des listes 🏆 / 📉 du classement par précision.
RANKED_GAMES = 5
_PERIOD_LABELS = {"week": "7 derniers jours", "month": "30 derniers jours", "year": "365 derniers jours"}


# Nombre de fiches du bilan « N dernières » de /parties sans details (sprint 64).
LAST_GAMES = 10
# Cadences reconnues en argument (sprint 64, « longue » sprint 74) ; bullet absent des fiches.
_CADENCE_WORDS = ("rapide", "blitz", "longue")


def parse_period_args(args: list[str]) -> tuple[str, str | None, str | None, bool, bool, bool]:
    """Arguments de /parties et /ouvertures → (requête d'ouverture, période ou None,
    cadence ou None, details, pire, temps). Les mots de période (sprint 78), de cadence, « details »,
    « pire » (sprint 74) et « temps » (sprint 79) sont retirés à n'importe quelle place (premier mot
    de période ou de cadence trouvé) ; le reste est la requête."""
    plain = [_plain(arg) for arg in args]
    cadence = next((word for word in plain if word in _CADENCE_WORDS), None)
    period = next((_PERIOD_WORDS[word] for word in plain if word in _PERIOD_WORDS), None)
    details = "details" in plain
    worst = "pire" in plain
    time_loss = "temps" in plain
    words = [arg for arg, word in zip(args, plain) if word not in _CADENCE_WORDS
             and word not in _PERIOD_WORDS and word not in ("details", "pire", "temps")]
    return " ".join(words), period, cadence, details, worst, time_loss


def game_cadence(time_control: str | None) -> str | None:
    """Cadence d'une fiche selon la règle chess.com : durée = base + 40 × incrément,
    < 600 s → blitz, de 600 à 1 499 s → rapide, ≥ 1 500 s → longue (sprint 74) ;
    None si vide ou illisible (« - », « ? »…)."""
    base, _, inc = (time_control or "").partition("+")
    if not base.isdigit() or (inc and not inc.isdigit()):
        return None
    seconds = int(base) + 40 * int(inc or 0)
    if seconds < 600:
        return "blitz"
    return "rapide" if seconds < 1500 else "longue"


def filter_cadence(games: list[dict], cadence: str | None) -> list[dict]:
    """Fiches de la cadence demandée (fiches sans cadence exclues) ; toutes si cadence None.
    Le champ `cadence` corrigé par /issue (sprint 74) prime sur le time_control."""
    if cadence is None:
        return games
    return [game for game in games
            if (game.get("cadence") or game_cadence(game.get("time_control"))) == cadence]


def _in_period(games: list[dict], period: str, today: str | None) -> list[dict]:
    """Fiches dont le jour (_game_day) tombe dans la fenêtre de la période."""
    days = _PERIOD_DAYS[period]
    if days is None:
        return games
    today = today or datetime.now().strftime("%Y-%m-%d")
    start = (date.fromisoformat(today) - timedelta(days=days - 1)).isoformat()
    return [game for game in games if start <= _game_day(game) <= today]


def _no_games_text(period: str) -> str:
    """Message d'une période sans fiche ; NO_PARTIES pour le jour."""
    if period == "day":
        return NO_PARTIES
    if period == "all":
        return "Aucune partie enregistrée."
    return f"Aucune partie sur les {_PERIOD_LABELS[period]}."


def _esc(text: str, link) -> str:
    """Texte échappé pour l'envoi HTML Telegram si link est fourni, inchangé sinon (sprint 65)."""
    return html.escape(text, quote=False) if link else text


def _game_link(text: str, game: dict, link) -> str:
    """Ligne de partie : texte brut sans link ; avec link (fiche → URL), lien HTML
    vers l'échiquier ARIA sur cette fiche, texte échappé (sprint 65, 62-3)."""
    if not link:
        return text
    return f'<a href="{link(game)}">{html.escape(text, quote=False)}</a>'


def _ranking_line(game: dict, link=None) -> str:
    """« 92 % · Göring Gambit (blancs) · contre luismota32 (1340) · victoire · 2026-11-06 »."""
    opponent = game.get("opponent") or "?"
    if game.get("elo_opponent"):
        opponent += f" ({game['elo_opponent']})"
    group = game_opening_group(game) if game.get("opening") else "ouverture inconnue"
    return _game_link(" · ".join([
        f"{game['accuracy']:.0f} %",
        f"{group} ({_COLOR_FR.get(game.get('nico_color'), '?')})",
        f"contre {opponent}",
        _OUTCOME_FR.get(game.get("outcome"), "issue inconnue"),
        _game_day(game),
    ]), game, link)


def _ranking_lines(games: list[dict], link=None) -> list[str]:
    """5 meilleures / 5 pires parties par précision (sans précision = non classée).
    5 classées ou moins : une seule liste ; les pires ne reprennent pas les meilleures."""
    ranked = sorted((g for g in games if g.get("accuracy")), key=lambda g: -g["accuracy"])
    if not ranked:
        return []
    if len(ranked) <= RANKED_GAMES:
        return ["Par précision :"] + [_ranking_line(g, link) for g in ranked]
    worst = ranked[RANKED_GAMES:][::-1][:RANKED_GAMES]
    return ([f"🏆 {RANKED_GAMES} meilleures :"] + [_ranking_line(g, link) for g in ranked[:RANKED_GAMES]]
            + [f"📉 {RANKED_GAMES} pires :"] + [_ranking_line(g, link) for g in worst])


def parties_text(games: list[dict], today: str | None = None, period: str = "day",
                 details: bool = False, link=None) -> str:
    """Sans details (sprint 64) : bilan de la période, puis celui des 10 dernières fiches
    toutes périodes. Avec details : une ligne par partie de la période, la plus ancienne
    d'abord ; puis les stats d'ouvertures, le classement par précision, et le bilan de la
    période en dernier (Telegram affiche le bas du message).
    link (fiche → URL, sprint 65) : sortie HTML, chaque ligne de partie en lien."""
    if not details:
        return _esc(_short_parties_text(games, today, period), link)
    games = _in_period(games, period, today)
    if not games:
        return _no_games_text(period)
    lines = []
    for game in sorted(games, key=_game_date_key):
        opponent = game.get("opponent") or "?"
        if game.get("elo_opponent"):
            opponent += f" ({game['elo_opponent']})"
        lines.append(_game_link(" · ".join([
            _COLOR_FR.get(game.get("nico_color"), "?"),
            f"contre {opponent}",
            _OUTCOME_FR.get(game.get("outcome"), "issue inconnue"),
            game.get("opening") or "ouverture inconnue",
        ]), game, link))
    lines.append("")
    opening_lines = [_esc(line, link) for line in _opening_stat_lines(games)]
    if opening_lines:
        lines += opening_lines + [""]
    ranking = _ranking_lines(games, link)
    if ranking:
        lines += ranking + [""]
    lines.append(_esc(_period_bilan(games, period), link))
    return "\n".join(lines)


def _period_bilan(games: list[dict], period: str) -> str:
    """« Aujourd'hui : 3 V, 1 D — 75 % · performance 1450 [4 parties] » (fiches non vides)."""
    label = {"day": "Aujourd'hui", "all": "Toutes les parties"}.get(period) or _PERIOD_LABELS[period].capitalize()
    bilan = f"{label} : {_record(games)}"
    perf = performance(games)
    if perf:
        bilan += f" · performance {perf[0]} [{perf[1]} partie{'s' if perf[1] > 1 else ''}]"
    return bilan


def _short_parties_text(games: list[dict], today: str | None, period: str) -> str:
    """Bilan de la période (ou message sans partie), puis « 10 dernières » sur toutes les
    fiches reçues (tri _game_date_key) ; « N dernières » sous 10, ligne omise sans fiche."""
    in_period = _in_period(games, period, today)
    lines = [_period_bilan(in_period, period) if in_period else _no_games_text(period)]
    if games:
        last = sorted(games, key=_game_date_key)[-LAST_GAMES:]
        lines.append(f"{len(last)} dernières : {_record(last)}")
    return "\n".join(lines)


def parties_opening_text(games: list[dict], query: str, today: str | None = None, period: str = "day",
                         link=None) -> str:
    """/parties <ouverture> [période] et /ouvertures <nom> <période> : rapport de
    /ouvertures <nom>, limité aux parties de la période (sprint 50, période sprint 53)."""
    games = _in_period(games, period, today)
    return opening_report_text(games, query, link) if games else _no_games_text(period)


# ── /ouvertures ──────────────────────────────────────────────────────────────

def _sorted_openings(games: list[dict]) -> list:
    """(clé (groupe, couleur), OpeningStats) triés : nombre de parties, puis % de victoires,
    puis nombre de nulles, chacun du plus grand au plus petit (sprint 64, 62-4)."""
    return sorted(opening_stats(games).items(), key=lambda item: (-item[1].games, -item[1].win_rate, -item[1].draws))


def _opening_stat_line(key: tuple, s) -> str:
    """« Dutch Defense (noirs) : 33 V, 2 N, 42 D — 43 % [77 parties] »."""
    group, color = key
    return (f"{group} ({_COLOR_FR[color]}) : {s.wins} V, {s.draws} N, {s.losses} D — "
            f"{s.win_rate * 100:.0f} % [{s.games} partie{'s' if s.games > 1 else ''}]")


def _opening_stat_lines(games: list[dict]) -> list[str]:
    """Une ligne par (groupe, couleur), dans l'ordre de _sorted_openings."""
    return [_opening_stat_line(key, s) for key, s in _sorted_openings(games)]


# Icône de la note de précision (catégorie de coup, comme chess_router._COUNT_LINES, sprint 73).
_GRADE_ICONS = {"best": "🔵", "excellent": "✳️", "good": "⚪", "inaccuracy": "🩷",
                "mistake": "🔴", "blunder": "⚫"}
_PHASE_SHORT = {"opening": "ouv", "middlegame": "milieu", "endgame": "finale"}


def _signed(value: float) -> str:
    """Écart signé, une décimale, virgule, vrai signe moins : « +1,2 », « −2,1 »."""
    return ("+" if value >= 0 else "−") + _decimal(abs(value))


def _precision_line(stats: dict, overall: float, games: int) -> str:
    """Seconde ligne d'une ouverture dans /ouvertures (sprint 74) : précision de Nico et écart
    à sa moyenne, adversaires, phases, erreurs et théorie par partie, note."""
    accuracy = stats["accuracy"].value
    parts = [f"🎯 {_decimal(accuracy)} % ({_signed(accuracy - overall)} vs ta moyenne)"]
    opponent = stats["accuracy_opponent"]
    if opponent.value is not None:
        count = f" [{opponent.n} partie{'s' if opponent.n > 1 else ''}]" if opponent.n < games else ""
        parts.append(f"adv. {_decimal(opponent.value)} %{count}")
    for phase, label in _PHASE_SHORT.items():
        mean = stats["phases"][phase]["you"].value
        if mean is not None:
            parts.append(f"{label} {mean:.0f}")
    errors = stats["opening_errors"].value
    detail = f"{errors:.2f}".replace(".", ",") + (" erreurs" if errors >= 2 else " erreur")
    if stats["theory_moves"].value is not None:
        detail += f" et {_decimal(stats['theory_moves'].value)} coups de théorie"
    parts.append(f"{detail} par partie")
    parts.append(_GRADE_ICONS[player_stats.grade(accuracy)])
    return "  " + " · ".join(parts)


def openings_text(games: list[dict], period: str = "all", today: str | None = None) -> str:
    """Stats d'ouvertures des fiches de la période, de la moins jouée à la plus jouée,
    puis les issues inconnues, et la performance en dernier. Plus de classement par
    précision (Nico, sprint 64) : il reste dans /parties details."""
    games = _in_period(games, period, today)
    if not games:
        return NO_OPENINGS if period == "all" else _no_games_text(period)
    # Précision calculée sur les seules fiches à issue connue : même effectif que le bilan.
    known = [g for g in games if g.get("outcome") in ("win", "draw", "loss")]
    precision = player_stats.opening_stats(known)
    lines = []
    for (key, s), line in reversed(list(zip(_sorted_openings(games), _opening_stat_lines(games)))):
        lines += [line, _precision_line(precision["openings"][key], precision["overall"].value, s.games)]
    unknown = sum(1 for g in games if g.get("outcome") not in ("win", "draw", "loss"))
    lines.append(f"Issue inconnue, non comptée : {unknown} fiche(s)")
    lines += _performance_line(games)
    return "\n".join(lines)


# ── « pire » : /ouvertures pire, /parties pire (sprint 74) ───────────────────

# Lignes par bloc de /ouvertures pire et parties de /parties pire (Nico, lot 5).
WORST_OPENINGS = 5
WORST_GAMES = 10


def _parties(n: int) -> str:
    return f"[{n} partie{'s' if n > 1 else ''}]"


def worst_openings_text(games: list[dict], period: str = "all", today: str | None = None) -> str:
    """/ouvertures pire : trois blocs (% de victoires, précision vs ta moyenne, écart vs adv.)
    des WORST_OPENINGS pires ouvertures d'au moins PRECISION_MIN_N parties à issue connue,
    la pire en bas de chaque bloc. Précision sur les fiches à issue connue, comme openings_text."""
    games = _in_period(games, period, today)
    if not games:
        return NO_OPENINGS if period == "all" else _no_games_text(period)
    openings = [(key, s) for key, s in _sorted_openings(games) if s.games >= PRECISION_MIN_N]
    if not openings:
        return f"Aucune ouverture d'au moins {PRECISION_MIN_N} parties."
    known = [g for g in games if g.get("outcome") in ("win", "draw", "loss")]
    precision = player_stats.opening_stats(known)
    overall = precision["overall"].value

    def block(title: str, rows: list) -> list[str]:
        """rows = (clé de tri, ligne) ; tri décroissant, les WORST_OPENINGS dernières gardées."""
        rows = sorted(rows, key=lambda r: -r[0])[-WORST_OPENINGS:]
        return [title] + [line for _, line in rows]

    wins = [(s.win_rate, _opening_stat_line(key, s)) for key, s in openings]
    vs_mean, vs_peers = [], []
    for (group, color), s in openings:
        stats = precision["openings"][(group, color)]
        you, peers = stats["accuracy"].value, stats["accuracy_opponent"].value
        label = f"{group} ({_COLOR_FR[color]}) : 🎯 {_decimal(you)} %"
        vs_mean.append((you - overall, f"{label} ({_signed(you - overall)} vs ta moyenne) {_parties(s.games)}"))
        if peers is not None:
            vs_peers.append((you - peers, f"{label} · adv. {_decimal(peers)} % · écart {_signed(you - peers)} "
                                          f"{_parties(s.games)}"))
    lines = block("📉 % de victoires :", wins) + [""] + block("📉 Précision vs ta moyenne :", vs_mean)
    if vs_peers:
        lines += [""] + block("📉 Écart vs adversaires :", vs_peers)
    return "\n".join(lines)


def worst_games_text(games: list[dict], query: str = "", period: str = "all", today: str | None = None,
                     link=None) -> str:
    """/parties pire [ouverture] (et /ouvertures pire <nom>) : les WORST_GAMES parties les moins
    précises de la période, restreintes au groupe désigné, la pire en bas ; fiches sans
    précision ignorées. link (fiche → URL) : sortie HTML, chaque ligne en lien."""
    games = _in_period(games, period, today)
    if games and query:
        group, error = _match_group(games, query)
        if error:
            return _esc(error, link)
        games = [g for g in games if g.get("opening") and game_opening_group(g) == group]
    ranked = sorted((g for g in games if g.get("accuracy")), key=lambda g: -g["accuracy"])[-WORST_GAMES:]
    if not ranked:
        return _no_games_text(period)
    return "\n".join([f"📉 {len(ranked)} parties les moins précises :"] + [_ranking_line(g, link) for g in ranked])


# ── /parties temps (sprint 79) ───────────────────────────────────────────────

# Nombre d'ouvertures citées dans « Ouvertures les plus touchées ».
TIME_LOSS_OPENINGS = 3


def _time_loss_line(game: dict, plies: list, link=None) -> str:
    """« Italian Game (noirs) · contre ibrahim854 (1308) · 38 coups · 🎯 69 % · fin +4.45 · 2026-12-10 »."""
    opponent = game.get("opponent") or "?"
    if game.get("elo_opponent"):
        opponent += f" ({game['elo_opponent']})"
    group = game_opening_group(game) if game.get("opening") else "ouverture inconnue"
    accuracy = f"{game['accuracy']:.0f} %" if game.get("accuracy") is not None else "—"
    return _game_link(" · ".join([
        f"{group} ({_COLOR_FR.get(game.get('nico_color'), '?')})",
        f"contre {opponent}",
        f"{plies[-1].move_number} coups",
        f"🎯 {accuracy}",
        f"fin {player_stats.signed_cp(player_stats.game_cp(plies)['final'])}",
        _game_day(game),
    ]), game, link)


def _final_state(game: dict, plies: list) -> str:
    """État à la chute selon le % de gain de Nico après le dernier demi-coup :
    ≥ _WIN_MIN gagnante, ≤ 100 − _WIN_MIN perdante, sinon équilibrée."""
    last = plies[-1]
    win = last.win_after if last.color == game["nico_color"] else 100 - last.win_after
    if win >= _WIN_MIN:
        return "gagnantes"
    return "perdantes" if win <= 100 - _WIN_MIN else "équilibrées"


_PHASE_FR = {"opening": "ouverture", "middlegame": "milieu", "endgame": "finale"}


def _slow_moves_lines(games: list[dict]) -> list[str]:
    """Bloc ⏱️ : coups de Nico à ≥ _LONG_MIN s sur les parties perdues au temps avec pendule."""
    s = slow_moves(games)
    if not s["games"]:
        return ["⏱️ Pendule absente : colle le PGN avec %clk pour voir les coups lents."]
    if not s["count"]:
        return [f"⏱️ Aucun coup de {_LONG_MIN} s ou plus [{s['games']} parties avec pendule]"]
    phases = " · ".join(f"{label} {s['phases'][phase][0]} ({s['phases'][phase][1]:.0f} s)"
                        for phase, label in _PHASE_FR.items() if phase in s["phases"])
    return [
        f"⏱️ Coups de {_LONG_MIN} s ou plus : {s['count']} [{s['games']} parties avec pendule sur {len(games)}]",
        f"Par phase : {phases}",
        f"Un seul coup tenait {s['one']} · très bon coup {s['good']} · plusieurs coups {s['several']} · "
        f"inconnu {s['no_gap']}",
        f"Maia : à ta portée {s['easy']} · difficile {s['hard']} · autre {s['other']}",
        f"Un coup simple suffisait : {s['simple']} sur {s['count']}",
    ]


def time_losses_text(games: list[dict], period: str = "all", today: str | None = None, link=None) -> str:
    """/parties temps : parties perdues au temps de la période, la plus ancienne d'abord (lignes
    cliquables avec link), puis le bloc ⏱️ des coups lents, puis le bilan en dernier : états à la chute et ouvertures les plus touchées."""
    games = [g for g in _in_period(games, period, today)
             if lost_on_time(g.get("outcome"), g.get("termination"))]
    if not games:
        return "Aucune partie perdue au temps."
    games = sorted(games, key=_game_date_key)
    plies = [player_stats._plies(g) for g in games]
    lines = [_time_loss_line(g, p, link) for g, p in zip(games, plies)]
    states = [_final_state(g, p) for g, p in zip(games, plies)]
    lines.append("")
    lines += [_esc(line, link) for line in _slow_moves_lines(games)]
    lines.append("")
    lines.append(_esc(f"Perdues au temps : {len(games)} · " + " · ".join(
        f"{state} {states.count(state)}" for state in ("gagnantes", "équilibrées", "perdantes")), link))
    counts = {}
    for g in games:
        if g.get("opening"):
            key = f"{game_opening_group(g)} ({_COLOR_FR.get(g.get('nico_color'), '?')})"
            counts[key] = counts.get(key, 0) + 1
    if counts:
        top = sorted(counts.items(), key=lambda item: (-item[1], item[0]))[:TIME_LOSS_OPENINGS]
        lines.append(_esc("Ouvertures les plus touchées : " + ", ".join(f"{k} {n}" for k, n in top), link))
    return "\n".join(lines)


# ── /ouvertures <nom> ────────────────────────────────────────────────────────

RECENT_GAMES = 5
# Issue → libellé des lignes de détail, dans l'ordre d'affichage.
_OUTCOME_LABELS = {"win": "victoires", "draw": "nulles", "loss": "défaites"}
_OUTCOME_LETTERS = {"win": "V", "draw": "N", "loss": "D"}


def _plain(text: str) -> str:
    """Texte sans accents ni casse, pour comparer un nom d'ouverture à une requête."""
    decomposed = unicodedata.normalize("NFKD", text)
    return "".join(c for c in decomposed if not unicodedata.combining(c)).casefold()


def _decimal(value: float) -> str:
    """Une décimale, avec une virgule."""
    return f"{value:.1f}".replace(".", ",")


def _record(games: list[dict]) -> str:
    """« 8 V, 3 D — 73 % » : les catégories à zéro sont omises."""
    outcomes = [game["outcome"] for game in games]
    parts = ", ".join(
        f"{outcomes.count(outcome)} {letter}" for outcome, letter in _OUTCOME_LETTERS.items() if outcome in outcomes
    )
    return f"{parts} — {outcomes.count('win') / len(games) * 100:.0f} %"


def _per_outcome_line(title: str, games: list[dict], value, fmt) -> list[str]:
    """Ligne « titre : victoires x, défaites y » ; value(fiche) rend None si pas de donnée.
    Une issue sans donnée est omise ; sans aucune donnée, pas de ligne du tout."""
    parts = []
    for outcome, label in _OUTCOME_LABELS.items():
        values = [value(g) for g in games if g["outcome"] == outcome]
        values = [v for v in values if v is not None]
        if values:
            parts.append(f"{label} {fmt(sum(values) / len(values))}")
    return [f"{title} : {', '.join(parts)}"] if parts else []


def _win_at_move(game: dict, move_number: int) -> float | None:
    """win_before du coup de Nico au numéro donné ; None si la partie ne l'atteint pas."""
    for ply in json.loads(game.get("plies_json") or "[]"):
        if ply["color"] == game["nico_color"] and ply["move_number"] == move_number:
            return ply["win_before"]
    return None


def _game_date_key(game: dict) -> tuple[str, str]:
    """Clé de tri chronologique : date de partie, à défaut d'analyse ; puis timestamp."""
    timestamp = game.get("timestamp") or ""
    return (game.get("date") or timestamp[:10]).replace(".", "-"), timestamp


def _performance_line(games: list[dict]) -> list[str]:
    """« Performance : 1420 [12 parties] · 5 dernières : 1510 » ; aucune ligne si pas de
    performance, segment des 5 dernières (tri _game_date_key) seulement au-delà de 5 parties."""
    perf = performance(games)
    if not perf:
        return []
    line = f"Performance : {perf[0]} [{perf[1]} partie{'s' if perf[1] > 1 else ''}]"
    recent = performance(sorted(games, key=_game_date_key)[-RECENT_GAMES:])
    if len(games) > RECENT_GAMES and recent:
        line += f" · {RECENT_GAMES} dernières : {recent[0]}"
    return [line]


def _color_section(group: str, color: str, games: list[dict]) -> str:
    """Rapport d'une ouverture pour une couleur : le détail d'abord, puis le bilan et la
    performance en bas ; une ligne absente si pas de donnée."""
    count = len(games)
    lines = []
    plies = [g["n_plies"] / 2 for g in games if g.get("n_plies")]
    if plies:
        lines.append(f"Coups par partie en moyenne : {_decimal(sum(plies) / len(plies))}")
    lines += _per_outcome_line("Elo adverse moyen", games, lambda g: g.get("elo_opponent") or None, lambda v: f"{v:.0f}")
    for move_number in (10, 20):
        lines += _per_outcome_line(
            f"% de gain au coup {move_number}", games, lambda g: _win_at_move(g, move_number), _decimal,
        )
    if count > RECENT_GAMES:
        recent = sorted(games, key=_game_date_key)[-RECENT_GAMES:]
        lines.append(f"{RECENT_GAMES} dernières : {_record(recent)}")
    lines.append(f"{group} ({_COLOR_FR[color]}) : {_record(games)} [{count} partie{'s' if count > 1 else ''}]")
    lines += _performance_line(games)
    return "\n".join(lines)


def opening_report_text(games: list[dict], query: str, link=None) -> str:
    """Statistiques de l'ouverture désignée par query, une section par couleur, la plus jouée en bas.
    link (fiche → URL, sprint 65) : sortie HTML, lignes du classement en liens."""
    by_group: dict[str, list[dict]] = {}
    for game in games:
        if game.get("opening") and game.get("outcome") in _OUTCOME_LABELS:
            by_group.setdefault(game_opening_group(game), []).append(game)

    wanted = _plain(query)
    matches = [g for g in by_group if _plain(g) == wanted] or [g for g in by_group if wanted in _plain(g)]
    if not matches:
        return _esc(f"Aucune ouverture ne correspond à « {query} ». Liste : /ouvertures", link)
    if len(matches) > 1:
        return _esc(f"Plusieurs ouvertures correspondent : {', '.join(sorted(matches))}.", link)

    by_color: dict[str, list[dict]] = {}
    for game in by_group[matches[0]]:
        by_color.setdefault(game["nico_color"], []).append(game)
    sections = sorted(by_color.items(), key=lambda item: len(item[1]))
    # Classement au-dessus des sections : le bas du message reste la couleur la plus jouée.
    blocks = ["\n".join(_ranking_lines(by_group[matches[0]], link))]
    blocks += [_esc(_color_section(matches[0], color, g), link) for color, g in sections]
    return "\n\n".join(b for b in blocks if b)


# ── /status ──────────────────────────────────────────────────────────────────

def _rss_mb() -> int:
    """VmRSS du process, en Mo."""
    for line in Path("/proc/self/status").read_text().splitlines():
        if line.startswith("VmRSS:"):
            return int(line.split()[1]) // 1024
    return 0


def _quarantine_count() -> int:
    """Dossiers de quarantaine .drift-* / .corrupt-* du palace."""
    palace = Path(config.mempalace_path)
    return len(list(palace.glob("*.drift-*"))) + len(list(palace.glob("*.corrupt-*")))


def read_status(bridge) -> dict:
    """Rassemble les données de /status (git, mémoire, palace)."""
    return {
        "started_at": STARTED_AT,
        "now": datetime.now(),
        "commit": _run(["git", "rev-parse", "--short", "HEAD"]).strip(),
        "branch": _run(["git", "branch", "--show-current"]).strip(),
        "rss_mb": _rss_mb(),
        "counts": bridge.count_by_wing(),
        "quarantine": _quarantine_count(),
    }


def status_text(status: dict) -> str:
    uptime = status["now"] - status["started_at"]
    hours, rest = divmod(int(uptime.total_seconds()), 3600)
    lines = [
        f"En ligne depuis {status['started_at']:%d/%m %H:%M} ({hours} h {rest // 60:02d})",
        f"Commit {status['commit']} sur {status['branch']}",
        f"Mémoire du process : {status['rss_mb']} Mo",
    ]
    lines += [f"{wing} : {count}" for wing, count in status["counts"].items()]
    lines.append(f"Quarantaine : {status['quarantine']} dossier(s)")
    return "\n".join(lines)


# =========================================================
# /oublie (tronçon 03) — marqueur de coupure de la conversation
# =========================================================
# L'écriture passe par memory.writer.write_conversation_reset (appelée par
# le handler) ; rien n'est supprimé, la coupure se fait à la lecture.

COMMANDS["oublie"] = "Repartir d'une conversation vierge (/oublie N : retire le fait N de /faits)"

FORGET_TEXT = "🧹 Conversation oubliée. Les souvenirs restent."


# =========================================================
# /issue (sprint 56, tronçon 02) — corrige l'issue d'une partie
# =========================================================
# Le handler lit les fiches via bridge.load_chess_games et écrit via
# memory.writer.update_chess_game_result ; ce module ne fait que les
# calculs et les textes, sans LLM.

COMMANDS["issue"] = ("Corrige l'issue et/ou la cadence d'une partie "
                     "(/issue <adversaire> [victoire|nulle|défaite] [rapide|blitz|longue])")

ISSUE_USAGE = "Syntaxe : /issue <adversaire> [victoire|nulle|défaite] [rapide|blitz|longue]"

# Mot accepté (sans accent ni casse, cf. _plain) → outcome de la fiche.
_ISSUE_WORDS = {"victoire": "win", "nulle": "draw", "defaite": "loss"}


def parse_issue_args(args: list[str]) -> tuple[str, str | None, str | None] | None:
    """Arguments de /issue → (adversaire, outcome ou None, cadence ou None) ; None si la
    syntaxe est invalide. Sprint 78 : mots d'issue et de cadence à n'importe quelle place,
    les autres arguments joints forment l'adversaire (noms à espaces permis). Invalide si
    adversaire vide, aucun mot-clé, ou deux issues (ou deux cadences) différentes."""
    plain = [_plain(arg) for arg in args]
    outcomes = {_ISSUE_WORDS[word] for word in plain if word in _ISSUE_WORDS}
    cadences = {word for word in plain if word in _CADENCE_WORDS}
    opponent = " ".join(arg for arg, word in zip(args, plain)
                        if word not in _ISSUE_WORDS and word not in _CADENCE_WORDS)
    if not opponent or not (outcomes or cadences) or len(outcomes) > 1 or len(cadences) > 1:
        return None
    return opponent, next(iter(outcomes), None), next(iter(cadences), None)


def latest_game_against(games: list[dict], opponent: str) -> dict | None:
    """Fiche la plus récente (tri _game_date_key) contre cet adversaire, sans casse."""
    matching = [g for g in games if (g.get("opponent") or "").casefold() == opponent.casefold()]
    return max(matching, key=_game_date_key) if matching else None


def result_for(outcome: str, nico_color: str) -> str:
    """Résultat PGN déduit de l'issue côté Nico (inverse de summary._outcome)."""
    if outcome == "draw":
        return "1/2-1/2"
    white_won = (outcome == "win") == (nico_color == "white")
    return "1-0" if white_won else "0-1"


def issue_text(game: dict, outcome: str) -> str:
    """« ✅ Issue corrigée : contre Tailor4321 (2026-11-11) → victoire. »"""
    return f"✅ Issue corrigée : contre {game['opponent']} ({_game_day(game)}) → {_OUTCOME_FR[outcome]}."


def cadence_text(game: dict, cadence: str) -> str:
    """« ✅ Cadence corrigée : contre Jonathan (2026-12-02) → longue. »"""
    return f"✅ Cadence corrigée : contre {game['opponent']} ({_game_day(game)}) → {cadence}."


def no_game_against_text(opponent: str) -> str:
    return f"Aucune partie contre {opponent}."


# =========================================================
# /consigne, /consignes (sprint 56, tronçon 04) — consignes durables
# =========================================================
# Le handler lit via bridge.load_consignes et écrit via memory.writer
# (write_consigne / delete_consigne) ; ce module analyse les arguments et
# bâtit les textes. Les consignes sont injectées dans chaque prompt par
# llm_router.

COMMANDS["consigne"] = "Enregistre une consigne durable (/consigne <texte>, /consigne retire N)"
COMMANDS["consignes"] = "Liste des consignes durables"

CONSIGNE_USAGE = "Syntaxe : /consigne <texte> · /consigne retire <N> · liste : /consignes"
NO_CONSIGNES = "Aucune consigne."


def parse_consigne_args(args: list[str]) -> tuple[str, str] | None:
    """Arguments de /consigne → ("add", texte) ou ("remove", "N") ; None = rappel de syntaxe.
    « retire » suivi d'autre chose qu'un seul nombre reste une consigne à enregistrer."""
    if not args:
        return None
    if len(args) == 2 and _plain(args[0]) == "retire" and args[1].isdigit():
        return "remove", args[1]
    return "add", " ".join(args)


def consigne_added_text(number: int, text: str) -> str:
    return f"📌 Consigne {number} enregistrée : {text}"


def consigne_removed_text(number: int, text: str) -> str:
    return f"🗑️ Consigne {number} retirée : {text}"


def no_consigne_text(number: str) -> str:
    return f"Pas de consigne {number}. Liste : /consignes"


def consignes_text(consignes: list[dict]) -> str:
    """Liste numérotée dans l'ordre d'enregistrement."""
    return "\n".join(f"{i}. {c['text']}" for i, c in enumerate(consignes, start=1)) or NO_CONSIGNES


# =========================================================
# /faits (sprint 77) — faits retenus par « retiens X »
# =========================================================
# Le handler lit via bridge.load_facts ; l'écriture passe par « retiens X »
# (opération FACT_STORE, llm_router), qui injecte aussi les faits dans chaque prompt.

COMMANDS["faits"] = "Liste des faits retenus (« retiens X »)"

NO_FACTS = "Aucun fait retenu."
OUBLIE_USAGE = "Syntaxe : /oublie (conversation vierge) · /oublie <N> (retire le fait N, liste : /faits)"


def parse_oublie_args(args: list[str]) -> int | None:
    """Arguments de /oublie N → numéro du fait ; None = autre chose qu'un seul entier."""
    if len(args) == 1 and args[0].isdigit():
        return int(args[0])
    return None


def facts_text(facts: list[dict]) -> str:
    """Liste numérotée et datée, dans l'ordre d'enregistrement."""
    return "\n".join(
        f"{i}. ({f['timestamp'][:10]}) {f['text']}" for i, f in enumerate(facts, start=1)
    ) or NO_FACTS


def fact_forgotten_text(number: int, text: str) -> str:
    return f"🗑️ Fait {number} oublié : « {text} »"


def no_fact_text(number: int) -> str:
    return f"Pas de fait {number}. Liste : /faits"


# =========================================================
# /precision (sprint 74, tronçon 03) — statistiques joueur par axe
# =========================================================
# Calcul à la lecture par chess_coach.player_stats (rejeu des parties : quelques
# secondes, le handler appelle precision_text via asyncio.to_thread).

COMMANDS["precision"] = ("Précision vous / adversaires (/precision [ouverture|phase|structure|tactique|finale|centipions] "
                         "[fin|ouverture|milieu|finale (tri de cp)] [nom] [blancs|noirs] [jour|semaine|mois|année|tout] [rapide|blitz|longue])")

PRECISION_AXES = ("ouverture", "phase", "structure", "tactique", "finale", "centipions")
# Alias d'axe (sprint 78) : « cp » = « centipions ».
_AXIS_ALIASES = {"cp": "centipions"}
_COLOR_WORDS = {"blancs": "white", "noirs": "black"}
# Seuil d'effectif (Nico, lot 2) : en dessous, la ligne est masquée et comptée.
PRECISION_MIN_N = 5
NO_PRECISION_GAMES = "Aucune partie pour ces filtres."
_PHASE_LABELS = {"opening": "Ouverture", "middlegame": "Milieu de partie", "endgame": "Finale"}
_STRUCTURE_LABELS = {"open": "Ouverte", "semi_open": "Semi-ouverte", "closed": "Fermée"}
# Ordre d'affichage du kickoff : meilleure, moins bonne, égale.
_SITUATION_LABELS = {"better": "Meilleure", "worse": "Moins bonne", "equal": "Égale"}
_THEME_LABELS = {"queen": "Dame", "rook_pawn": "Tour et pion", "king_pawn": "Roi et pion",
                 "other": "Autres", "all": "Générale"}


def parse_precision_args(args: list[str]) -> tuple[str | None, str, str | None, str, str | None, bool]:
    """Arguments de /precision → (axe, requête d'ouverture, couleur ou None, période, cadence, pire).
    Axe = premier mot s'il en est un (« pire » d'abord retiré), défaut « ouverture », ou None avec
    « pire » (classement tous axes, sprint 74) ; couleur retirée à n'importe quelle place ;
    période, cadence et pire lus par parse_period_args (période par défaut « all »)."""
    worst = any(_plain(a) == "pire" for a in args)
    args = [a for a in args if _plain(a) != "pire"]
    axis = None if worst else "ouverture"
    if args and _AXIS_ALIASES.get(_plain(args[0]), _plain(args[0])) in PRECISION_AXES:
        axis, args = _AXIS_ALIASES.get(_plain(args[0]), _plain(args[0])), args[1:]
    color = next((_COLOR_WORDS[_plain(a)] for a in args if _plain(a) in _COLOR_WORDS), None)
    args = [a for a in args if _plain(a) not in _COLOR_WORDS]
    query, period, cadence, _, _, _ = parse_period_args(args)
    return axis, query, color, period or "all", cadence, worst


def _count(n: int, unit: str) -> str:
    return f"[{n} {unit}{'s' if n > 1 else ''}]"


def _you_peers_line(label: str, you, peers, unit: str, precision: bool = True) -> str:
    """« Label : 🎯 80,6 % [78 parties] · adv. 83,1 % · écart −2,5 · 🔵 » ; effectif adverse
    affiché s'il diffère ; « adv. — » sans pairs. precision=False (% de victoires) : ni 🎯 ni note."""
    parts = [f"{label} : {'🎯 ' if precision else ''}{_decimal(you.value)} % {_count(you.n, unit)}"]
    if peers is None or peers.value is None:
        parts.append("adv. —")
    else:
        count = f" {_count(peers.n, unit)}" if peers.n != you.n else ""
        parts += [f"adv. {_decimal(peers.value)} %{count}", f"écart {_signed(you.value - peers.value)}"]
    if precision:
        parts.append(_GRADE_ICONS[player_stats.grade(you.value)])
    return " · ".join(parts)


def _masked_line(masked: int) -> list[str]:
    return [f"{masked} ligne{'s' if masked > 1 else ''} masquée{'s' if masked > 1 else ''} "
            f"(moins de {PRECISION_MIN_N})"] if masked else []


def _rows_text(rows: list, unit: str, precision: bool = True) -> list[str]:
    """rows = (libellé, Mean vous, Mean pairs) ; lignes sous le seuil masquées et comptées."""
    shown = [r for r in rows if r[1].n >= PRECISION_MIN_N]
    lines = [_you_peers_line(label, you, peers, unit, precision) for label, you, peers in shown]
    return lines + _masked_line(len(rows) - len(shown))


# Libellés de l'axe centipions (sprint 78) : fin de partie puis phases, ordre d'affichage et de tri.
_CP_LABELS = {"final": "fin", "opening": "ouverture", "middlegame": "milieu", "endgame": "finale"}
# Mot de tri de /precision cp (Nico, 2026-12-10) → clé de _CP_LABELS, triée en premier.
_CP_SORT_WORDS = {"fin": "final", "ouverture": "opening", "ouvertures": "opening", "milieu": "middlegame",
                  "finale": "endgame"}


def _cp_lines(games: list[dict], sort_key: str = "final") -> list[str]:
    """/precision centipions : une ligne par (ouverture, couleur de Nico), pions moyens par phase
    (+ blancs, − noirs ; ni adv., ni écart, ni note) ; lignes de moins de PRECISION_MIN_N parties
    masquées et comptées, fiches sans ouverture ignorées. Tri décroissant sur l'avantage de Nico
    (valeur inversée avec les noirs, pour classer les deux couleurs ensemble) : sort_key d'abord, puis
    les autres valeurs dans l'ordre fin, ouverture, milieu, finale en cas d'égalité ; valeur absente en bas."""
    by_key = {}
    for game in games:
        if game.get("opening"):
            by_key.setdefault((game_opening_group(game), game["nico_color"]), []).append(game)
    shown, masked = [], 0
    for (group, color), rows in by_key.items():
        if len(rows) < PRECISION_MIN_N:
            masked += 1
            continue
        stats = player_stats.cp_stats(rows)
        sign = 1 if color == "white" else -1
        order = [sort_key] + [k for k in _CP_LABELS if k != sort_key]
        key = tuple(sign * stats[k].value if stats[k].value is not None else float("-inf") for k in order)
        phases = " · ".join(f"{label} {player_stats.signed_cp(stats[k].value) if stats[k].value is not None else '—'}"
                            for k, label in _CP_LABELS.items())
        shown.append((key, f"{group} ({_COLOR_FR[color]}) : {phases} {_count(len(rows), 'partie')}"))
    lines = [line for _, line in sorted(shown, key=lambda s: s[0], reverse=True)]
    return (lines + _masked_line(masked)) or [NO_PRECISION_GAMES]


def _tactic_lines(themes: list) -> list[str]:
    """Liste Lichess dans son ordre ; thème non suivi jamais masqué."""
    lines, masked = [], 0
    for theme in themes:
        if not theme["tracked"]:
            lines.append(f"{theme['label']} : non suivi")
        elif theme["found"].n < PRECISION_MIN_N:
            masked += 1
        else:
            lines.append(f"{theme['label']} : trouvée {theme['found'].value:.0f} % "
                         f"{_count(theme['found'].n, 'coup')} · précision {theme['accuracy'].value:.0f} % · adv. —")
    return lines + _masked_line(masked)


def _match_group(games: list[dict], query: str) -> tuple[str | None, str | None]:
    """Groupe d'ouverture désigné par la requête → (groupe, None), ou (None, message d'erreur) :
    égalité sans accents ni casse, sinon sous-chaîne (partagé par /precision et « pire »)."""
    groups = {game_opening_group(g) for g in games if g.get("opening")}
    wanted = _plain(query)
    matches = [g for g in groups if _plain(g) == wanted] or [g for g in groups if wanted in _plain(g)]
    if not matches:
        return None, f"Aucune ouverture ne correspond à « {query} ». Liste : /ouvertures"
    if len(matches) > 1:
        return None, f"Plusieurs ouvertures correspondent : {', '.join(sorted(matches))}."
    return matches[0], None


def _gap_key(row) -> float:
    """Clé de tri « pire en bas » (sprint 74) : écart vous − adv. décroissant ; ligne sans écart
    calculable (pas de pairs, ou vide donc masquée) en tête."""
    _, you, peers = row
    if you.value is None or peers is None or peers.value is None:
        return float("-inf")
    return -(you.value - peers.value)


def _opening_rows(games: list[dict]) -> list:
    openings = player_stats.opening_stats(games)["openings"]
    return [(f"{group} ({_COLOR_FR[side]})", s["accuracy"], s["accuracy_opponent"])
            for (group, side), s in openings.items()]


def _phase_rows(games: list[dict]) -> list:
    stats = player_stats.phase_stats(games)
    return [(label, stats[k]["you"], stats[k]["peers"]) for k, label in _PHASE_LABELS.items()]


def _structure_rows(games: list[dict]) -> list:
    stats = player_stats.structure_stats(games)
    return [(label, stats[k]["you"], stats[k]["peers"]) for k, label in _STRUCTURE_LABELS.items()]


# Nombre de lignes de /precision pire sans axe (Nico, lot 5).
WORST_ROWS = 10


def _worst_rows_text(games: list[dict]) -> str:
    """/precision pire sans axe : les WORST_ROWS lignes à l'écart vous − adv. le plus négatif,
    toutes sources (ouvertures, phases, structures, thèmes de finale sauf « Générale »),
    lignes sous le seuil ou sans pairs écartées ; le pire en bas."""
    themes = player_stats.endgame_stats(games)["themes"]
    sources = [
        ("Ouverture", "partie", _opening_rows(games)),
        ("Phase", "coup", _phase_rows(games)),
        ("Structure", "coup", _structure_rows(games)),
        ("Finale", "coup", [(label, themes[k]["you"], themes[k]["peers"])
                            for k, label in _THEME_LABELS.items() if k != "all"]),
    ]
    rows = [(f"{axis} · {label}", you, peers, unit) for axis, unit, rows in sources
            for label, you, peers in rows
            if you.n >= PRECISION_MIN_N and peers is not None and peers.value is not None]
    worst = sorted(rows, key=lambda r: r[1].value - r[2].value)[:WORST_ROWS][::-1]
    return "\n".join(_you_peers_line(label, you, peers, unit) for label, you, peers, unit in worst) or (
        NO_PRECISION_GAMES)


def precision_text(games: list[dict], axis: str | None = "ouverture", query: str = "", color: str | None = None,
                   period: str = "all", today: str | None = None, worst: bool = False) -> str:
    """Texte de /precision : fiches filtrées par période, couleur et ouverture, puis l'axe demandé.
    worst (« pire », sprint 74) : lignes triées par écart vous − adv., le pire en bas ; sans axe
    (axis None), classement tous axes confondus (_worst_rows_text)."""
    games = _in_period(games, period, today)
    if color:
        games = [g for g in games if g.get("nico_color") == color]
    sort_key = "final"
    if axis == "centipions":
        # Mot de tri (fin|ouverture|milieu|finale) retiré de la requête d'ouverture.
        words = query.split()
        found = next((w for w in words if _plain(w) in _CP_SORT_WORDS), None)
        if found:
            sort_key = _CP_SORT_WORDS[_plain(found)]
            words.remove(found)
            query = " ".join(words)
    if query:
        group, error = _match_group(games, query)
        if error:
            return error
        games = [g for g in games if g.get("opening") and game_opening_group(g) == group]
    if not games:
        return NO_PRECISION_GAMES
    if axis is None:
        return _worst_rows_text(games)

    def ordered(rows: list) -> list:
        return sorted(rows, key=_gap_key) if worst else rows

    if axis == "ouverture":
        rows = _opening_rows(games)
        # Plus précise en haut, plus faible en bas ; effectif = parties (n de la moyenne de Nico).
        rows.sort(key=lambda r: -r[1].value)
        return "\n".join(_rows_text(ordered(rows), "partie")) or NO_PRECISION_GAMES
    if axis == "phase":
        return "\n".join(_rows_text(ordered(_phase_rows(games)), "coup")) or NO_PRECISION_GAMES
    if axis == "structure":
        return "\n".join(_rows_text(ordered(_structure_rows(games)), "coup")) or NO_PRECISION_GAMES
    if axis == "centipions":
        # « pire » ignoré : même sortie (kickoff sprint 78).
        return "\n".join(_cp_lines(games, sort_key))
    if axis == "tactique":
        themes = player_stats.tactic_stats(games)
        if worst:
            # Thèmes suivis triés par % trouvée (pire en bas), « non suivi » ensuite dans leur ordre.
            tracked = sorted((t for t in themes if t["tracked"]), key=lambda t: -(t["found"].value or 0))
            themes = tracked + [t for t in themes if not t["tracked"]]
        return "\n".join(_tactic_lines(themes))
    stats = player_stats.endgame_stats(games)
    wins = [(label, stats["situations"][k]["you"], stats["situations"][k]["peers"])
            for k, label in _SITUATION_LABELS.items()]
    themes = [(label, stats["themes"][k]["you"], stats["themes"][k]["peers"]) for k, label in _THEME_LABELS.items()]
    lines = ["Victoire en finale :"] + _rows_text(ordered(wins), "partie", precision=False)
    lines += ["", "Précision en finale :"] + _rows_text(ordered(themes), "coup")
    return "\n".join(lines)
