# Sprint 78 — tronçon 01 : vainqueur dans le bilan, `/issue` multi-mots, période n'importe où

À lire avant : `CLAUDE.md`, `docs/sprint78/00_etat.md`, `docs/sprint78/audit_issue_cadence_centipions.md` (§ 1, 3, 4).

## 1. Ligne 🏁 dans le bilan Telegram

`execution/routers/chess_router.py`, `_curve_caption` (l. 1099) : juste après la ligne de titre
(`f"{title} — N coups"`), ajouter une ligne d'issue, point de vue Nico :

- `🏁 Victoire (1-0)`, `🏁 Défaite (0-1)`, `🏁 Nulle (1/2-1/2)` ;
- issue inconnue : `🏁 Issue inconnue` (sans parenthèse si `result` vide ou `*`).

Source : `summary["outcome"]` et `summary["result"]`. `_OUTCOME_FR` (l. 88) existe déjà (minuscules) :
capitaliser à l'affichage, ne pas dupliquer la table.

## 2. `/issue` : plusieurs mots-clés, n'importe quel ordre

`interfaces/meta_commands.py`, `parse_issue_args` (l. 645) devient :
`parse_issue_args(args) -> tuple[str, str | None, str | None] | None` = `(adversaire, outcome, cadence)`.

- Chaque argument dont `_plain` est un mot d'issue (`_ISSUE_WORDS`) ou de cadence (`_CADENCE_WORDS`) est
  retiré ; les arguments restants, joints par une espace, forment l'adversaire (noms à espaces permis).
- `None` (rappel de syntaxe) si : adversaire vide, aucun mot-clé, deux issues différentes ou deux
  cadences différentes.
- Exemples : `GianLuca longue défaite` → `("GianLuca", "loss", "longue")` ; `défaite GianLuca` →
  `("GianLuca", "loss", None)` ; `GianLuca` → `None`.
- `is_cadence` n'a plus d'appelant après le changement du handler : le supprimer s'il devient orphelin.

`interfaces/telegram_interface.py`, `_cmd_issue` (l. 620) : une seule fiche (`latest_game_against`), puis
**les deux corrections si présentes** : cadence (`update_chess_game_cadence`) puis issue
(`result_for` + `update_chess_game_result`). Un seul message de réponse : les lignes `cadence_text` et
`issue_text` concernées, jointes par `\n`. Un log par écriture, comme aujourd'hui.

`COMMANDS["issue"]` et `ISSUE_USAGE` : `/issue <adversaire> [victoire|nulle|défaite] [rapide|blitz|longue]`.

## 3. Période reconnue n'importe où

`parse_period_args` (l. 168) : la période (`_PERIOD_WORDS`) est retirée à n'importe quelle place, comme la
cadence (premier mot de période trouvé), au lieu du seul dernier mot. Docstring à jour.
`/parties`, `/ouvertures`, `/precision` en héritent (`parse_precision_args` appelle `parse_period_args`).
Exemple : `/parties semaine sicilienne` → requête « sicilienne », période « week ».

## Tests (cas nominal)

- `tests/interfaces/test_meta_commands.py` : adapter `test_issue_*` (l. 280, 294, 380) au nouveau retour ;
  ajouter `GianLuca longue défaite` → les deux valeurs ; `parse_period_args(["semaine", "sicilienne"])`.
- `tests/interfaces/test_telegram_interface.py` : un test `/issue X longue défaite` → les deux writers appelés
  sur la même fiche (suivre le style des tests de handler existants).
- Un test de `_curve_caption` (ou du bilan existant, `tests/execution/test_chess_router.py`) : ligne `🏁 Victoire (1-0)`.

## Hors scope

- Ne pas unifier les deux grilles de cadence (`level._cadence` vs `game_cadence`) : dette 78-1.
- Ne pas toucher au texte LLM ni à `_level_line`.

## Critère de fin

`pytest tests/ -q` vert ; les 3 comportements ci-dessus couverts par un test chacun.
