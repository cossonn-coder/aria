# Sprint 73 — état du sprint

**Phase** : **clos** le 2026-12-03 (run live validé, tag `sprint-73` sur `d020a5c`, fusionné dans `main` avec le sprint 74). Petit sprint sans kickoff séparé.
**Sujet** : la précision de Nico et de l'adversaire toujours visible sur Telegram. Depuis le sprint 71,
la ligne « 🎯 Précision » n'apparaît plus que dans l'échiquier.
**Branche** : `feat/sprint73-precision-telegram` (depuis `main`, tag `sprint-72`).

## Contexte hérité

- Sprints 71 et 72 clos le 2026-12-03 sur run live. Tableau des dettes : `docs/sprint70/00_etat.md`.

## Décisions arrêtées

- 2026-12-03 (Nico) : la ligne « 🎯 Précision : toi X % (Elo) · adversaire Y % (Elo) » va juste sous
  le titre de la légende de la courbe, avant le Bilan, avec l'alerte ⚠️ quand la précision adverse est
  suspecte. Si la légende est trop longue, c'est le Bilan qui est raccourci, jamais la précision.

- 2026-12-03 (Nico, après le live du tronçon 01) : la légende Telegram ne garde que des chiffres,
  le reste va dans l'échiquier. Le Bilan du LLM sort de la légende. Contenu : nombre de coups,
  précision, puis une ligne par catégorie « toi · adversaire » : brillants, meilleurs, excellents,
  bons, imprécisions, erreurs, manqués, gaffes ; puis une note de 1 à 5 en ouverture, tactique et
  stratégie (Nico seul).
  - excellent = coup correct qui perd moins de 3 pts, bon = 3 à 10 pts ;
  - manqué = réponse qui perd ≥ 10 pts à une erreur adverse ≥ 20 pts (règle de la ligne 🔎, sans
    les explosifs) ;
  - un coup tombe dans une seule catégorie : brillant, sinon manqué, sinon sa qualité ;
  - axes : ouverture = coups 1 à 10 (phase existante) ; tactique = après, quand le meilleur coup a
    un motif tactique (`motifs`) ; stratégie = le reste. Note = moyenne de la précision Lichess
    par coup ; ★ à partir de 60 %, une de plus par tranche de 10 points (≥ 90 % → 5) — barème
    choisi par Claude Code, à corriger si Nico le veut ; « — » sans coup.
- 2026-12-03 (Nico) : pas d'étoiles. Chaque axe est noté par une icône de coup, de 🔵 meilleur à
  ⚫ gaffe (6 niveaux ; brillant et manqué restent des compteurs). Cinq axes : ouverture, tactique,
  stratégie, milieu, finale. Note = icône du coup dont la perte donnerait la précision moyenne de
  l'axe : seuils de perte 1 / 3 / 10 / 20 / 30 pts, soit ≈ 96 / 87 / 64 / 40 / 25 % [formule
  Lichess]. Tactique et stratégie = coups après l'ouverture. Ensuite : `/conception` de la refonte
  des statistiques de joueur.

## Tronçons

| # | Tronçon | État |
|---|---|---|
| 01 | Précision dans la légende de la courbe (`chess_router.py`) | ✅ |
| 02 | Légende chiffrée sans Bilan (`summary.py`, `chess_router.py`) | ✅ |
| 03 | Run live (Nico, prochaine vraie partie) | ✅ partie Fortgamer7, 2026-12-03 |

## §REPRISE

Lire : `CLAUDE.md`, ce fichier. Tronçon 01 validé en live (partie serg1234565 du 2026-12-03).
Tronçon 02 fait (677 tests verts) : `move_counts` / `axis_stars` (`chess_coach/summary.py`),
`_curve_caption` sans Bilan. Vérif VM sur serg1234565 : 18 coups, toi 13 meilleurs · 3 excellents
· 1 bon · 1 imprécision ; adversaire 9 · 2 · 4 · 2 ; notes : Ouverture ✳️ · Tactique 🔵 · Stratégie 🔵 · Milieu 🔵 · Finale —. Reste le run live
(tronçon 03), puis `/conception` refonte des statistiques de joueur.

Clôture (2026-12-03) : légende de la partie contre Fortgamer7 conforme — 52 coups, précision des
deux camps (70 % · 59 %), 8 catégories « toi · adversaire », notes des 5 axes en icônes de coup.
