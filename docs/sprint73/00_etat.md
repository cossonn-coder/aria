# Sprint 73 — état du sprint

**Phase** : en cours (demande de Nico, 2026-12-03). Petit sprint sans kickoff séparé.
**Sujet** : la précision de Nico et de l'adversaire toujours visible sur Telegram. Depuis le sprint 71,
la ligne « 🎯 Précision » n'apparaît plus que dans l'échiquier.
**Branche** : `feat/sprint73-precision-telegram` (depuis `main`, tag `sprint-72`).

## Contexte hérité

- Sprints 71 et 72 clos le 2026-12-03 sur run live. Tableau des dettes : `docs/sprint70/00_etat.md`.

## Décisions arrêtées

- 2026-12-03 (Nico) : la ligne « 🎯 Précision : toi X % (Elo) · adversaire Y % (Elo) » va juste sous
  le titre de la légende de la courbe, avant le Bilan, avec l'alerte ⚠️ quand la précision adverse est
  suspecte. Si la légende est trop longue, c'est le Bilan qui est raccourci, jamais la précision.

## Tronçons

| # | Tronçon | État |
|---|---|---|
| 01 | Précision dans la légende de la courbe (`chess_router.py`) | ✅ |
| 02 | Run live (Nico, prochaine vraie partie) | ⏳ |

## §REPRISE

Lire : `CLAUDE.md`, ce fichier. Tronçon 01 fait (676 tests verts) : `_accuracy_lines` partagée par le bilan
et `_curve_caption`. Reste le run live : à la prochaine partie, la légende de la courbe montre
« 🎯 Précision » sous le titre.
