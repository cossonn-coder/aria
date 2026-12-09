# Sprint 78 — tronçon 03 : centipions par phase (`/precision centipions` et bilan Telegram)

À lire avant : `CLAUDE.md`, `docs/sprint78/00_etat.md`, `docs/sprint78/audit_issue_cadence_centipions.md` (§ 5).

## Données

Les fiches n'ont pas de centipions : on les reconstitue depuis `win_before` / `win_after` de `plies_json`.
- `win_before` et `win_after` d'un demi-coup sont du point de vue **du camp qui joue ce coup**
  (`analysis.py:395-398`). Point de vue Nico : `w` si `p.color == nico_color`, sinon `100 - w`.
- Inverse de `analysis._win` (l. 252) : `x = (w - 50) / 50`, `cp = ln((1 + x) / (1 - x)) / 0.00368208`,
  borné à ±1000 (`_CP_CLAMP`, pour les `w` arrondis aux extrêmes). Fonction `_cp(win) -> float`.
- Phase : `p.phase` (`opening` / `middlegame` / `endgame`).

## 1. `chess_coach/player_stats.py` (module pur)

`game_cp(plies, nico_color) -> dict` : prend des objets à attributs (`win_before`, `win_after`, `phase`, `color`,
`move_number`), donc à la fois les `PlyAnalysis` du routeur et les `SimpleNamespace` de `_plies(game)`.
Toutes les valeurs du point de vue de Nico, en cp :
- `"opening"` : cp avant le 1er demi-coup hors ouverture − cp avant le demi-coup 0. `None` si la partie ne
  sort jamais de l'ouverture.
- `"middlegame"` : parmi les demi-coups de milieu, la variation `cp après − cp avant` de **plus grande valeur
  absolue**, signée (+ = gain pour Nico). Rendre aussi son `move_number` et son camp : `(valeur, move_number)`.
  `None` sans demi-coup de milieu.
- `"endgame"` : cp après le dernier demi-coup − cp avant le 1er demi-coup de finale. `None` sans finale.

`cp_stats(games) -> dict` : `{"opening", "middlegame", "endgame"}` → `Mean` (moyenne sur les parties où la
valeur existe ; pour le milieu, moyenne des valeurs signées).

## 2. `/precision centipions` (alias `cp`)

`interfaces/meta_commands.py` :
- `PRECISION_AXES` (l. 773) : ajouter `centipions` ; `parse_precision_args` traduit `cp` → `centipions`.
- `precision_text` (l. 908) : branche `axis == "centipions"` → trois lignes, Nico seul (pas d'adv., pas d'écart, pas de note) :
  ```
  Sortie d'ouverture : +12 cp [48 parties]
  Plus gros swing du milieu : −180 cp [45 parties]
  Variation en finale : −30 cp [20 parties]
  ```
  Signe toujours affiché, arrondi à l'entier. Ligne de moins de `PRECISION_MIN_N` parties masquée et comptée
  (`_masked_line`). « pire » avec cet axe : ignoré (même sortie).
- `COMMANDS["precision"]` et la doc `CLAUDE.md` § Statistiques d'échecs : ajouter `centipions`.
- Handler inchangé (`asyncio.to_thread` déjà en place).

## 3. Ligne 📊 dans le bilan Telegram

`execution/routers/chess_router.py`, `_curve_caption` (l. 1099) : ligne après les lignes 🎯 de précision :
```
📊 cp : ouverture +35 (moy. +12) · milieu −420 au coup 24 (moy. −180) · finale +80 (moy. −30)
```
- Valeurs de la partie : `game_cp(analysis.plies, analysis.nico_color)`. Phase absente (`None`) : segment omis.
- Moyennes : `cp_stats(games)` sur toutes les fiches (`games` est chargé en `chess_router.py:1575`, courante
  incluse) ; passer `games` à `_curve_caption`. `games` à `None` (lecture en échec) ou moyenne `None` : sans
  « (moy. …) ».
- Aucune valeur : pas de ligne.

## Tests (cas nominal)

- `tests/chess_coach/test_player_stats.py` : `game_cp` sur une petite liste de `SimpleNamespace` construite à la
  main (ouverture, milieu avec un swing négatif de Nico, finale) → trois valeurs attendues ; `_cp(50) == 0`.
- `tests/interfaces/test_meta_commands.py` : `precision_text(..., axis="centipions")` → trois lignes ;
  `parse_precision_args(["cp"])` → axe `centipions`.
- Bilan : la légende contient `📊 cp :`.

## Hors scope

- Pas de stockage des cp dans la fiche, pas de réanalyse moteur.
- Pas de colonne adversaire ni de classement « pire ».

## Critère de fin

`pytest tests/ -q` vert.
