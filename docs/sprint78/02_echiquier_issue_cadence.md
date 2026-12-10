# Sprint 78 — tronçon 02 : échiquier ARIA, déclarer l'issue et la cadence

À lire avant : `CLAUDE.md`, `docs/sprint78/00_etat.md`, `docs/sprint78/audit_issue_cadence_centipions.md` (§ 2).

## Objectif

Une partie saisie à la main sur l'échiquier puis « Envoyer à ARIA » arrive avec son issue et sa cadence :
la fiche a le bon `outcome` et le champ `cadence`, sans `/issue` après coup.

## 1. Page `interfaces/board/index.html`

Contrôles (l. 177-194) :
- à côté de « Blancs » et de « Noirs » (champs `name-white` / `name-black`) : une case `gagne`
  (`win-white`, `win-black`) ; plus une case `nulle` (`draw`). Les trois sont **exclusives** : en cocher une
  décoche les deux autres.
- un menu `Cadence` (`cadence`) : `—` (valeur vide), `rapide`, `blitz`, `longue`.

`exportPgn()` (l. 1135) :
- si une des trois cases est cochée, `headers.Result` = `1-0` / `0-1` / `1/2-1/2`, **prioritaire** sur la règle
  actuelle (mat → …, sinon `*`) et sur un `Result` d'en-tête chargé. Aucune case : règle actuelle inchangée.
- si le menu cadence a une valeur : `headers.Cadence = <valeur>`.

« Nouvelle partie » (`#new`) décoche les trois cases (évite d'envoyer l'issue de la partie précédente).
Pas de persistance des cases ni du menu dans les réglages sauvegardés (l. 1327).

## 2. `chess_coach/summary.py`, `summarize` (l. 263)

Lire l'en-tête `Cadence` : si sa valeur, en minuscules, est `rapide`, `blitz` ou `longue`, poser
`summary["cadence"] = valeur`. Sinon **ne pas poser la clé** (pas de `None`). La clé part dans la fiche par
`write_chess_game(..., extra=summary)` (`chess_router.py:1558`, règle 1 respectée) ; c'est le même champ que
`/issue` (`writer.update_chess_game_cadence`), déjà prioritaire dans `meta_commands.filter_cadence`.

## Tests (cas nominal)

- `tests/chess_coach/test_summary.py` : PGN avec `[Cadence "longue"]` → `summary["cadence"] == "longue"` ;
  sans l'en-tête → clé absente.
- `tests/interfaces/test_board_interface.py` : la page servie contient `win-white`, `win-black`, `draw` et
  `id="cadence"` (style des assertions existantes l. 156-175).

## Hors scope

- Pas de JS testé en navigateur (le run live le couvre).
- Ne pas faire lire le champ `cadence` par `level.category` (ligne de rang) : dette 78-1.
- Ne pas toucher à la détection de couleur (`Je joue`).

## Critère de fin

`pytest tests/ -q` vert.
