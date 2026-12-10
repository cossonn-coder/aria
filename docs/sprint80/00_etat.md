# Sprint 80

**Phase** : B figée — prête pour `/sprint-auto sprint 80`.
**Branche** : `feat/sprint80-coups-lents`.

## Carte des tronçons
| # | Tronçon | État |
|---|---|---|
| 01 | `01_legende_coups_lents.md` : ligne ⏱️ des coups lents dans la légende Telegram | ✅ |
| 02 | `02_echiquier_coups_lents.md` : repère ⏱️ cliquable dans la liste des coups de l'échiquier | ✅ |
| 03 | `03_run_live.txt` : run live (Nico) | ⏳ |

## Sujet (Nico, 2026-12-10)
Bilan d'une partie avec horloges : nombre de coups lents (⏱️). Échiquier : citer les coups de plus de 20 s.
Motif : du mal à trouver un coup potable sous pression du temps et de l'avantage, à accepter de ne pas jouer le meilleur.

## Décisions arrêtées
- Q1 (Nico) : ligne de légende qui identifie les coups lents d'un regard → liste complète des coups ≥ 20 s avec temps.
- Q2 (Nico) : sur l'échiquier, cliquer un coup lent amène à la position → repère ⏱️ sur ces coups dans la liste
  des coups (déjà cliquable, `goTo`), temps envoyé par `stored_game`.
- Clic sur le repère ⏱️ → position avant le coup (où Nico a réfléchi) ; clic sur le coup inchangé (Nico, 2026-12-10).
- Découpage 01 / 02 / run live, OK Nico (2026-12-10).
- Run live (Nico, 2026-12-10) : temps affiché AVANT le coup, légende (« 30 s 6.Bg5 ») et échiquier (« 6. ⏱️30 Bg5 »).

## Questions ouvertes
(aucune)

## §REPRISE
Conception figée (OK Nico 2026-12-10).
Tronçon 01 ✅ (2026-12-10) : `slow_line` dans `chess_coach/clock.py`, appelée par `_curve_caption` après les
lignes 🎯 ; temps via `summary.get("time_control")`. pytest 733 verts.
Tronçon 02 ✅ (2026-12-10) : clé `slow` de `stored_game` (`interfaces/board_interface.py`, `move_times`,
coups de Nico ≥ `_LONG_MIN`, int, None ailleurs) ; `game.slow` côté page, repère `⏱️35` cliquable après le coup
dans `renderMoves` (clic → `goTo(i)`, position avant le coup). pytest 734 verts.
Prochaine étape : tronçon 03 (run live, Nico).

## Dettes ouvertes par le sprint 79

| # | Dette | Constat | Piste |
|---|---|---|---|
| 79-1 | Pluriel « 1 parties » | Bloc ⏱️ de `/parties temps` : « [1 parties avec pendule sur 5] » | Accorder au singulier dans `meta_commands` |
| 79-2 | LLM généraliste invente des coups | Run live 13:33 : la réponse LLM avoue avoir « inventé des lignes, des coups et des mats » dans ses deux réponses précédentes (questions d'échecs hors analyse Stockfish) | Auditer les échanges `jeux echecs` passés au LLM : contexte fourni, consigne anti-invention |

Constat du sprint 79 (pas une dette) : sur les parties perdues au temps, 130 coups de 20 s ou plus sur 157
étaient des coups où « un coup simple suffisait » [17 parties avec pendule, lecture prod 2026-12-10].

Dette 78-1 (deux grilles de cadence) toujours ouverte, 78-2 soldée au run live 79 : `docs/sprint79/00_etat.md`.
Dettes 76-x et 77-x (76-5 et 77-3 = runs live incomplets) : `docs/sprint78/00_etat.md`.
Antérieures : `docs/sprint76/00_etat.md`, `docs/sprint75/00_etat.md`, `docs/sprint70/00_etat.md`.
Retours 👎 non traités : lancer `/amelioration`.
