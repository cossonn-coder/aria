# Sprint 70 — tronçon 01 : calcul de la sortie de répertoire ratée (chess_coach)

À lire avant : `CLAUDE.md`, `docs/sprint70/00_etat.md` (décisions), `docs/sprint70/audit_sortie_repertoire.md`
(code actuel, mesures sur la partie contre jaypril17).

## Objectif

Côté calcul uniquement (`chess_coach/analysis.py`, `chess_coach/combination.py`) :

1. savoir quelle est la **position de sortie** du répertoire et si Nico y a **raté** quelque chose ;
2. garantir à cette position une fiche (position critique) dans le budget de 4 ;
3. lui calculer la suite prolongée du meilleur coup et du coup joué (comme les sortes a/b) ;
4. reconnaître une **chasse au roi** comme pointe quand `point_of` ne trouve rien.

L'affichage (router, ligne 📚, légendes, miniatures) est le tronçon 02 : ne pas toucher
`execution/routers/chess_router.py` ici, sauf si un test existant casse à cause d'une nouvelle
sorte (voir « Sorte r »).

## Définitions

- **Coup de sortie de Nico** (`nico_exit`, un `PlyAnalysis` ou `None`) :
  - sortie par Nico (`rep.exit.color == nico_color`) : `rep.exit` lui-même ;
  - sortie par l'adversaire : le demi-coup suivant `plies[rep.exit.ply + 1]` s'il existe, sinon `None` ;
  - partie entièrement dans le répertoire (`rep.exit is None`) : `None`.
- **Raté** (`missed`, booléen) : `nico_exit` existe et
  - soit `nico_exit.loss >= 5` et `nico_exit.uci != nico_exit.best_uci` ;
  - soit la liste `explosive` passée à `analyze` (sortie de `find_explosive`, sûrs et paris
    confondus) contient une occasion à ce demi-coup (`d.ply.ply == nico_exit.ply`).
  Constante de module pour le seuil 5 (nom libre, ex. `_EXIT_MISS_LOSS = 5`).
  Raison (Nico, 2026-11-27) : rater, c'est aussi rater l'occasion de mettre l'adversaire dans une
  position difficile à son Elo, ce que mesure la recherche explosive.
- **Explosif à la sortie** : le SAN de cette occasion (`explosive.san`), `None` sinon.

## Comportement attendu

### `RepertoireFacts` / `repertoire_facts` (`analysis.py:160`, `:571`)

- Trois champs nouveaux, avec valeurs par défaut (les constructions existantes ne changent pas) :
  `nico_exit: PlyAnalysis | None = None`, `missed: bool = False`, `exit_explosive_san: str | None = None`.
- `repertoire_facts` reçoit un paramètre `explosive=()` (défaut vide, les tests existants passent
  tels quels) et remplit ces champs.
- Dans `analyze` (`analysis.py:875`), `repertoire_facts` est aujourd'hui appelé dans le `return`.
  L'appeler **après** `find_explosive` et **avant** `select_critical`, avec `explosive`, et ranger le
  résultat dans `GameAnalysis.repertoire` comme avant. `explosive = []` quand
  `_explosive_skipped` est vrai : c'est normal, seule la perte compte alors.

### Fiche garantie (`select_critical`, `analysis.py:630`)

- Nouveau paramètre `exit_ply: int | None = None` (indice de demi-coup du coup de sortie de Nico,
  passé par `analyze` seulement si `missed`).
- Groupe de priorité inséré **juste après `mates` et `worst`** :
  - si une candidate existe déjà à ce demi-coup (erreur a/b, ou occasion d `explosives`), c'est elle
    qui prend la place (sorte inchangée) ;
  - sinon, nouvelle `CriticalPosition(kind="r", ply=p, score=p.loss)`.
- Le filtre `first_move` vaut aussi pour elle (en pratique le coup de sortie de Nico est
  `first_move`, voir audit §4.2). La docstring de `select_critical` décrit la sorte r et sa place.

### Sorte r

« Sortie du répertoire ratée ». Le coup joué perd < 10 (sinon ce serait a/b) ou un explosif existe.
Recherche des usages de `kind` : `_KIND_FR` (`chess_router.py:61`) devra connaître `"r"` au
tronçon 02 ; si un test du router passe une sorte r avant le tronçon 02, ajouter seulement l'entrée
`"r": "sortie du répertoire ratée"` à `_KIND_FR`. `summary.py:174` recopie `kind` dans
`plies_json` sans le lire : rien à faire.

### Suites prolongées (`assign_forcing_lines`, `analysis.py:761`)

- Aujourd'hui : sortes a et b seulement. Ajouter : la sorte r, et la position critique de sorte d
  **située au coup de sortie de Nico** (nouveau paramètre `exit_ply=None`, passé par `analyze`).
  Les autres sortes d, c, e ne changent pas (hors scope : coût et textes des autres fiches).
- Même calcul que pour a/b : `best_line_san` (suite forcée depuis `p.pv_uci`, relance du moteur
  quand la PV est épuisée) et `played_line_san`. Mesure de l'audit : sur 6.O-O de la partie contre
  jaypril17, `best_line_san = ['Bxf7+', 'Kxf7', 'Ne5+', 'Kf6', 'Qf3+', 'Kxe5', 'Qf7', 'Nf6', 'f4+', 'Kd4']`.

### Pointe (`assign_defenses`, `analysis.py:838`)

- La condition `c.kind not in ("a", "b") or not c.best_line_san` devient « pas de
  `best_line_san` » : toute fiche qui a une suite prolongée reçoit `point`. Les défenses Maia
  restent calculées seulement quand `point["prep"]` existe (inchangé).
- Nouveau champ `CriticalPosition.hunt: dict | None = None`, rempli par la nouvelle fonction de
  `combination.py` quand `point` est `None` ou que `point["prep"]` est `None`.

### Chasse au roi (`chess_coach/combination.py`, fonction pure, sans moteur)

Nouvelle fonction (nom au choix, ex. `king_hunt_of(fen, line_san, nico_color)`) → `dict | None`.

- Rejoue `line_san` depuis `fen` (coup de Nico en tête, coups de Nico aux indices pairs).
- Chasse au roi si **les trois** conditions tiennent :
  - au moins 2 coups de Nico donnent échec ;
  - le roi adverse bouge au moins 2 fois dans la ligne ;
  - la case finale du roi adverse est à distance ≥ 2 de sa case de départ
    (`chess.square_distance`).
- Contenu du dict (à l'appréciation de l'implémenteur, de quoi écrire la phrase du tronçon 02) :
  indices des coups de Nico qui donnent échec, case de départ et case d'arrivée du roi adverse
  (`chess.square_name`), noms des pièces de Nico (hors pions) prises par l'adversaire dans la ligne,
  dans l'ordre (ex. `["fou", "cavalier"]`).
- Phrase visée au tronçon 02 :
  « 6.Bxf7+, 7.Ne5+, 8.Qf3+ et 10.f4+ chassent le roi noir de e8 à d4 (fou et cavalier sacrifiés) ».

## Tests à ajouter (cas nominal)

- `tests/chess_coach/test_combination.py` : chasse au roi sur la ligne de l'audit, depuis la
  position après `1.e4 e5 2.Nf3 d6 3.d4 exd4 4.c3 dxc3 5.Bc4 h6` (blancs au trait) →
  case de départ `e8`, arrivée `d4`, au moins les échecs 6.Bxf7+ 7.Ne5+ 8.Qf3+, sacrifiés
  `["fou", "cavalier"]` ; et un cas sans chasse (ligne sans échec) → `None`.
- `tests/chess_coach/test_chess_coach.py` (helpers existants `_line_plies`, `_ucis` près de
  `test_repertoire_facts_*`, l. 272-296) :
  - `repertoire_facts` : sortie par Nico avec perte ≥ 5 → `missed`, `nico_exit` = ce coup ;
    sortie par l'adversaire → `nico_exit` = le demi-coup suivant ;
  - `select_critical` avec `exit_ply` : la position de sortie est retenue en sorte r même quand
    4 autres erreurs a remplissent le budget sans elle (elle passe devant les a, pas devant la
    pire erreur ni un mat raté).

Pas de test moteur nouveau : `assign_forcing_lines` est déjà couvert pour a/b.

## Hors scope (ne PAS faire)

- Router, légendes, ligne 📚, miniatures, consignes LLM : tronçon 02.
- Suites prolongées pour les autres sortes d / c / e.
- Autres formes de pointe (mat, fourchette, déviation, clouage relatif) : dette 68-4.
- `first_shown_move`, `find_explosive`, durées moteur : inchangés.
- Aucune lecture ni écriture palace nouvelle.

## Critère de fin

- `pytest tests/ -q` vert, tests ci-dessus compris.
- Le cas réel (partie contre jaypril17) est vérifié sur VM au tronçon 02.
