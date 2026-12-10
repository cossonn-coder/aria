# Sprint 78

**Phase** : close le 2026-12-10 (tag `sprint-78`).
**Branche** : `feat/sprint78-issue-cadence`.

## Sujet (Nico, 2026-12-09)
1. Vainqueur visible sur le bilan de partie.
2. Échiquier ARIA, saisie manuelle : déclarer le gain (blancs/noirs/nulle) et la cadence (rapide/blitz/longue).
3. `/issue` multi-paramètres (`/issue GianLuca longue défaite`) ; vérifier `/parties`, `/ouvertures`.
4. Centipions moyens par phase sur toute la base, et valeurs de la partie dans le bilan Telegram.

## Carte des tronçons
| # | Tronçon | État |
|---|---|---|
| 01 | `01_bilan_issue.md` : ligne 🏁 du bilan, `/issue` multi-mots, période n'importe où | ✅ |
| 02 | `02_echiquier_issue_cadence.md` : cases gagne/nulle + menu cadence → `Result` / `[Cadence]` → champ `cadence` | ✅ |
| 03 | `03_centipions.md` : `game_cp` / `cp_stats`, `/precision centipions` (alias `cp`), ligne 📊 du bilan | ✅ |
| 04 | `04_run_live.txt` : run live (Nico) | ✅ validé ; retour : pions et signe échiquéen (commit `edde6d1`) |

## Décisions arrêtées
- Bilan : ligne fixe `🏁 Victoire (1-0)` sous le titre de la légende de courbe (le résultat n'y figurait pas).
- Échiquier : case « gagne » à côté de chaque nom + case « nulle », exclusives ; rien coché → règle actuelle (mat/pat, sinon `*`).
- Cadence échiquier : en-tête PGN `[Cadence "…"]` → `summarize` → champ `cadence` (même champ que `/issue`). Pas de TimeControl fictif.
- `/issue` : mots-clés à n'importe quelle place, reste = adversaire ; les deux corrections en un appel.
- Période reconnue n'importe où dans `/parties` `/ouvertures` `/precision` (OK Nico).
- Centipions, point de vue Nico, reconstitués depuis le % (inverse de `_win`, borné ±1000) : ouverture = cp sortie − cp départ ;
  milieu = plus grosse variation sur un demi-coup, signée ; finale = cp dernier coup − cp entrée finale (variation pendant la finale).
  Moyenne sur les parties. Nouvel axe `/precision centipions` (alias `cp`), Nico seul.
- Bilan Telegram : ligne `📊 cp : ouverture +35 (moy. +12) · milieu −420 au coup 24 (moy. −180) · finale +80 (moy. −30)`.
- **Révisé après le run live (Nico, 2026-12-10)** : affichage en pions à 2 décimales (`+3.41`), signe échiquéen
  (+ avantage blancs, − avantage noirs) au lieu du point de vue de Nico ; moyennes par (ouverture, couleur de Nico)
  pour comparer des positions comparables. Ligne `📊 pions : …`, « moy. » = fiches de même ouverture et couleur
  (omis sans ouverture) ; `/precision cp` = une ligne par ouverture et couleur, ≥ 5 parties.

## §REPRISE
Tronçon 01 fait (ligne 🏁 `_outcome_line`, `parse_issue_args` → `(adversaire, outcome, cadence)`, `is_cadence`
supprimé, période n'importe où). Tronçon 02 fait (cases `win-white` / `win-black` / `draw` exclusives et menu
`cadence` sur l'échiquier, `exportPgn` → `Result` prioritaire + `[Cadence]`, `summarize` → `summary["cadence"]`).
Tronçon 03 fait (`player_stats._cp` / `game_cp` / `cp_stats` / `signed_cp`, axe `centipions` alias `cp` dans
`/precision`, ligne 📊 `chess_router._cp_line` après les lignes 🎯, `_curve_caption(..., games)`). Ouverture `None`
si le 1er demi-coup n'est pas d'ouverture. Reste : run live 04 par Nico.

## Dettes ouvertes par le sprint 78
| # | Dette | Constat | Piste |
|---|---|---|---|
| 78-1 | Deux grilles de cadence | `level._cadence` (ligne de rang) ignore le champ `cadence` et dit « classique » ; filtres = `game_cadence` (« longue ») | Faire lire `cadence` par `level.category`, unifier les seuils |
| 78-2 | Révision pions non rejouée en live | Pions, signe échiquéen et moyennes par ouverture/couleur validés par tests seuls | Envoyer une partie et `/precision cp` |

## Dettes ouvertes par les sprints 76 et 77

| # | Dette | Constat | Piste |
|---|---|---|---|
| 76-1 | « Meilleur » si perte ≤ 0,5 | Rapproche les excellents de chess.com ; +0,3 pt de précision au plus [n=3 parties] | Arbitrage § 8.2 de `docs/sprint76/audit_chesscom_3parties.md` |
| 76-2 | Échelle des erreurs | Pas de correction fiable [n=3 parties] | Parties annotées NAG (export chess.com) pour recaler |
| 76-3 | Nom d'ouverture | La table s'arrête parfois avant l'ECO de l'en-tête | Préférer l'ECO de l'en-tête, ou garder la règle |
| 76-4 | Durée d'analyse | 1 s par position, piste non mesurée | Remesurer sur plus de parties |
| 76-5 | Run live 76 incomplet | Points 3 (`/precision`, `/ouvertures`) et 4 (logs) non joués | `docs/sprint76/02_run_live.txt` |
| 77-1 | Doublon faits / consignes | Injectés en entier et aussi remontés dans le top 5 « [Profil utilisateur stable] » (`context_builder.py:74`) | Filtrer `retrieve_semantic` ou retirer l'appel |
| 77-2 | Lien implicite | « code de Jonas » → échiquier grenoblois impossible sans que Nico l'ait dit | Hors scope |
| 77-3 | Run live 77 non joué | « retiens X », `/faits`, `/oublie N`, room `sans_intent` validés par tests seuls | `docs/sprint77/03_run_live.txt` |

Dettes 75-1 à 75-7 (75-4 fermée, 75-7 = théorie incomplète) : `docs/sprint76/00_etat.md`. 74-x : `docs/sprint75/00_etat.md`.
Antérieures : `docs/sprint70/00_etat.md`. Retours 👎 non traités (4 depuis le 2026-12-02) : lancer `/amelioration`.
