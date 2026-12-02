# Sprint 71 — état du sprint

**Phase** : A (audit fait, arbitrages en cours).
**Sujet** : variante explosive jusqu'à la pointe, pour toutes les fiches de sorte d (dette 67-2,
axe 3 de `docs/amelioration/2026-12-02.md`, axe 1 de `docs/amelioration/2026-11-25.md`).
**Branche** : `feat/sprint71-pointe-explosive` (depuis `main`, tag `sprint-70`).

## Contexte hérité

- Sprint 70 clos le 2026-12-02 sur vérif VM (dette 70-1 : sortie ratée jamais vue en live). Le sprint 71 réutilise son code (suites
  prolongées, `king_hunt_of`).
- Tableau des dettes : `docs/sprint70/00_etat.md`.

## Audit

`audit_pointe_explosive.md`. En bref : la variante d est coupée par `clear_advantage` dès le
premier critère statique ; `forcing_line` + `point_of` existants retrouvent la pointe de Nico
sur 12.Bb5!? (14.Nxc7+ prépare 15.Nxa8, qui gagne Qa8), sans calcul nouveau.

## Proposition (à valider)

- Calcul (`chess_coach/analysis.py`, `assign_forcing_lines`) : pour chaque fiche d, suite forcée
  du coup explosif à partir de la ligne de la réponse humaine la plus probable ; gardée si elle
  est plus longue que la variante actuelle (jamais raccourcir). Pointe (`point_of`, sinon
  `king_hunt_of`) sur cette suite.
- Affichage (`chess_router.py`) : « Variante : » = suite prolongée, puis « Pointe : » si
  trouvée ; miniature « Coup explosif » = même suite ; faits LLM sur la suite prolongée.

## Décisions arrêtées

- 2026-12-02 (Nico) : sprint 70 clos sur vérif VM, dette 70-1 ; sprint 71 part de `main`.
- 2026-12-02 (Nico) : défenses réfutées « Si … » sous la pointe explosive, comme a/b (`assign_defenses` réutilisé).
- 2026-12-02 (Nico) : faits LLM de la sorte d sur la suite prolongée + pointe (variante, fin de variante, pointe).

## Questions ouvertes

- Aucune : proposition complète à valider par Nico.

## §REPRISE

Lire : ce fichier, `audit_pointe_explosive.md`. Prochaine étape : OK de Nico sur la
proposition et le découpage, puis kickoffs (phase B).
