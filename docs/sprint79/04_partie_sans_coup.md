# Sprint 79 — tronçon 04 : une partie sans aucun coup n'est pas enregistrée

## Décision (Nico, 2026-12-10)
Une partie dont la ligne principale ne contient aucun demi-coup n'a aucun intérêt : ni analyse, ni fiche
`chess_game`, ni appel LLM.

## Constats (audit orchestrateur)
- `ChessRouter.execute` (`execution/routers/chess_router.py` ~l. 1374) : une partie → `analyze(...)` puis
  `_execute_game` qui écrit la fiche (`write_chess_game`, ~l. 1604) même si `analysis.plies` est vide.
- `_execute_many` (~l. 1515) : même chemin par partie, réponse groupée `Partie k — …`.
- `_pgn_length(text)` (~l. 1238) compte déjà les demi-coups de la ligne principale ; elle suppose un PGN lisible
  (`parse_pgn` non None).

## À faire
- Partie unique : si le PGN est lisible et `_pgn_length(message) == 0`, retourner
  `{"text": "Partie sans aucun coup : rien à analyser, non enregistrée."}` avant le hash / la recherche de doublon,
  log `chess_router empty game`. Un PGN illisible garde son chemin actuel (« PGN illisible »).
- Plusieurs parties : même test par partie → `texts.append(f"Partie {k} — sans aucun coup, ignorée")` et `continue`.
- Rien sur les fiches déjà en base (pas de suppression dans le palace prod).

## Tests (cas nominal)
- Une partie à en-têtes seuls (ex. `[Result "1-0"]` puis `1-0`) → texte ci-dessus, `write_chess_game` non appelé,
  `analyze` non appelé.
- (Optionnel si trivial) Deux parties dont une vide → ligne « Partie k — sans aucun coup, ignorée ».

## Hors scope
Nettoyage d'éventuelles fiches vides existantes (palace prod) : dette à documenter si constatée.
