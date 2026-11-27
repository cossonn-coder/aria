# Sprint 70 — tronçon 02 : affichage de la sortie de répertoire ratée (router échecs)

À lire avant : `CLAUDE.md`, `docs/sprint70/00_etat.md`, `docs/sprint70/audit_sortie_repertoire.md`,
`docs/sprint70/01_calcul.md` (champs livrés au tronçon 01 : `RepertoireFacts.nico_exit`,
`.missed`, `.exit_explosive_san`, sorte `"r"`, `CriticalPosition.hunt`, suites prolongées de la
fiche de sortie).

## Objectif

Dans `execution/routers/chess_router.py` seulement :

1. ligne 📚 du bilan : le meilleur coup (et l'explosif) quand la sortie est ratée ;
2. fiche de la position de sortie : suite prolongée du meilleur coup + pointe, en sorte r neuve ou
   en sorte d enrichie ;
3. pointe « chasse au roi » écrite par le code.

## Comportement attendu

### Ligne 📚 (`_repertoire_lines`, `chess_router.py:676`)

Seulement si `rep.missed` ; sinon la ligne reste exactement celle du sprint 69.
`e = rep.nico_exit` ; meilleur = `_move_label(e.move_number, e.color, e.best_san)`.

- Sortie par Nico : ajouter à la fin `" ; meilleur 6.Bxf7+"` quand `e.uci != e.best_uci`.
- Sortie par l'adversaire : ajouter `" ; tu as répondu 4.Nc3, meilleur 4.exd5"` (coup joué =
  `e.san`) quand `e.uci != e.best_uci`.
- Puis, si `rep.exit_explosive_san` : `" ; explosif 6.Nxc3!?"` (même libellé de coup, `!?` comme la
  ligne 🔎).
- Exemple cible (partie contre jaypril17) :
  `📚 Répertoire suivi jusqu'à 5...h6 (4 parties) ; tu en sors au coup 6 : 6.O-O au lieu de 6.Qb3 (joué 3 fois) ; meilleur 6.Bxf7+ ; explosif 6.Nxc3!?`

### Sorte r

- `_KIND_FR` (l. 61) : `"r": "sortie du répertoire ratée"` (si le tronçon 01 ne l'a pas déjà ajouté).
- `_caption` (l. 906) : branche r, même forme que la branche par défaut précédée de
  « sortie du répertoire, » :
  `Position 1 — coup 6 (blancs) : sortie du répertoire, joué ⚪ 6.O-O, meilleur 🟢 6.Bxf7+, évaluation : 65 % → 57 % (−8 pts)`.
- `_variant_line`, `_critical_mini`, `_build_enriched` : la sorte r a `best_line_san` et passe par
  les branches existantes (suites comparées, pointe) sans code nouveau. Flèche du coup joué :
  `PLAYED_ARROW` (pas a/b), déjà le cas.

### Sorte d avec suite prolongée (fiche de sortie seulement, `best_line_san` rempli)

Aujourd'hui `_variant_line` (l. 538) et `_critical_mini` (l. 958) testent `best_line_san` en
premier et s'arrêtent : la variante de l'explosif et le piège disparaîtraient. Pour une sorte d
avec `best_line_san` :

- `_variant_line` : « Variante : » de l'explosif et « Piège : » éventuel comme aujourd'hui, puis,
  **au lieu de** « Variante du meilleur coup : » (`p.pv_san`), les suites comparées
  (`_compared_lines`) et la ligne « Pointe : » si `_point_text` en rend une.
- `_critical_mini` : lignes « Coup explosif », « Piège » éventuel, puis « Meilleur coup »
  (`best_line_san`) et « Ton coup » (`played_line_san`) au lieu de « Meilleur coup » (`p.pv_san`).
- Une sorte d sans `best_line_san` (toutes les autres) ne change pas.

### Pointe chasse au roi (`_point_text`, l. 503)

Quand la pointe matérielle manque (`point` vide ou `prep` à `None`) et que `critical.hunt` existe,
rendre `(texte, [])` avec le texte écrit par le code à partir de `hunt` et de `best_line_san` :

`6.Bxf7+, 7.Ne5+, 8.Qf3+ et 10.f4+ chassent le roi noir de e8 à d4 (fou et cavalier sacrifiés).`

- coups : libellés `_line_move_label(p, i, line[i])` des échecs de Nico, joints par « , » et « et » ;
- « roi noir » / « roi blanc » : camp adverse à Nico ;
- parenthèse omise si aucune pièce sacrifiée ; « fou sacrifié » au singulier.

`_point_text` est appelée par `_variant_line` et `_build_enriched` (« pointe (données) ») : les deux
reçoivent ainsi la chasse au roi, et la consigne LLM sur la pointe (l. ~1715) s'applique telle
quelle. Ne pas modifier les consignes LLM.

## Tests à ajouter (cas nominal), `tests/chess_coach/test_chess_coach.py` ou fichier router existant

- `_repertoire_lines` : sortie par Nico ratée avec explosif → texte exact de l'exemple ci-dessus ;
  sortie par l'adversaire ratée → « ; tu as répondu …, meilleur … » ; `missed` faux → ligne du sprint 69.
- `_variant_line` d'une sorte d avec `best_line_san` et `hunt` : contient « Variante : 6.Nxc3 »,
  « Meilleur coup : 🟢 6.Bxf7+ », « Pointe : 6.Bxf7+, 7.Ne5+ » et pas « Variante du meilleur coup ».
- `_caption` sorte r : commence par « Position 1 — coup 6 (blancs) : sortie du répertoire, joué ».

## Vérification sur VM (obligatoire, à consigner dans le livrable)

Script dans le scratchpad (pas dans le repo), lecture seule du palace par le bridge comme
`scripts/feedback_report.py` (`MempalaceBridge(store=search, get_by_metadata=get_by_metadata)`,
`load_chess_games()`) :

- partie : fiche `chess_game_d1e2d95dc66f7830` (`plies_json` → coups UCI → PGN) ;
- `past_games` : les autres fiches `(nico_color, ucis)`, la fiche elle-même exclue ;
- `analyze(pgn, pgn, config.stockfish_path, config.maia_models_dir, past_games)` (`from config import config`) puis
  `_repertoire_lines`, `_caption` + `_variant_line` de la position au coup 6.

Attendu : ligne 📚 terminée par « ; meilleur 6.Bxf7+ » (« ; explosif 6.Nxc3!? » si l'explosif est
retrouvé) ; fiche au coup 6 dont la variante contient
« 6.Bxf7+ … 7.Ne5+ … 8.Qf3+ … 9.Qf7 » et une ligne « Pointe : … chassent le roi noir de e8 à … ».
Ne rien écrire dans le palace (pas d'appel à `ChessRouter.execute`).

## Hors scope (ne PAS faire)

- Consignes et prompts LLM, `_line_end` (le « % de gain » de fin de suite reste l'éval racine).
- Autres sortes d (sans suite prolongée), c, e.
- Page de l'échiquier (`interfaces/board/`) : la miniature garde sa forme (`kind` libre).

## Critère de fin

`pytest tests/ -q` vert ; sortie du script de vérification VM recopiée dans le livrable.
