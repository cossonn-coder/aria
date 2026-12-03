# Sprint 72 — état du sprint

**Phase** : clos le 2026-12-03 sur run live (Nico : « les tests sont ok »). Tag `sprint-72`. Dette 67-2 fermée.
**Sujet** : variante explosive jusqu'à la pointe, pour toutes les fiches de sorte d (dette 67-2,
axe 3 de `docs/amelioration/2026-12-02.md`, axe 1 de `docs/amelioration/2026-11-25.md`).
**Branche** : `feat/sprint72-pointe-explosive`, créée depuis `feat/sprint71-analyse-echiquier`
(`dabd7ab`) : le sprint 71 attend son run live et n'est pas mergé ; le 72 s'empile dessus parce
que les légendes vivent désormais dans l'échiquier (sprint 71). Clôture : merger le 71 d'abord.

## Contexte hérité

- Sprint 70 clos le 2026-12-02 sur vérif VM (dette 70-1 : sortie ratée jamais vue en live). Le sprint 72 réutilise son code (suites
  prolongées, `king_hunt_of`).
- Tableau des dettes : `docs/sprint70/00_etat.md`.

## Audit

`audit_pointe_explosive.md`. En bref : la variante d est coupée par `clear_advantage` dès le
premier critère statique ; `forcing_line` + `point_of` existants retrouvent la pointe de Nico
sur 12.Bb5!? (14.Nxc7+ prépare 15.Nxa8, qui gagne Qa8), sans calcul nouveau.

## Proposition (validée, figée)

- Calcul (`chess_coach/analysis.py`, `assign_forcing_lines`) : pour chaque fiche d, suite forcée
  du coup explosif à partir de la ligne de la réponse humaine la plus probable ; gardée si elle
  est plus longue que la variante actuelle (jamais raccourcir). Pointe (`point_of`, sinon
  `king_hunt_of`) sur cette suite.
- Affichage (`chess_router.py`) : « Variante : » = suite prolongée, puis « Pointe : » si
  trouvée ; miniature « Coup explosif » = même suite ; faits LLM sur la suite prolongée.

## Décisions arrêtées

- 2026-12-02 (Nico) : sprint 70 clos sur vérif VM, dette 70-1.
- 2026-12-02 (Nico) : défenses réfutées « Si … » sous la pointe explosive, comme a/b (`assign_defenses` réutilisé).
- 2026-12-02 (Nico) : faits LLM de la sorte d sur la suite prolongée + pointe (variante, fin de variante, pointe).
- 2026-12-02 (Nico, « fige direct ») : options recommandées retenues :
  - branche empilée sur le sprint 71 (voir en-tête) ;
  - stockage : `ExplosiveMove.logical_pv_uci` (PV de la réponse humaine la plus probable) et, sur
    `CriticalPosition`, `explosive_line_san` / `explosive_point` / `explosive_hunt` /
    `explosive_defenses` (séparés de `best_line_san` / `point` : la d de sortie du répertoire a
    les deux pointes) ;
  - prolongation seulement si `explosive.evidence` n'est pas None (sans critère, pas de variante
    aujourd'hui) ; forcée gardée si strictement plus longue, sinon la variante actuelle ;
  - légende : Variante → Pointe (+ Si …) → Piège → meilleur coup ;
  - faits LLM, suite prolongée : « (suite forcée) » au lieu du critère, fin de variante sans % de
    gain ; la consigne « Pourquoi » des pointes reste réservée à la pointe du meilleur coup.

## Questions ouvertes

- Aucune.

## Tronçons

| # | Tronçon | Kickoff | État |
|---|---|---|---|
| 01 | Calcul : suite explosive forcée prolongée, pointe / chasse / défenses (`chess_coach`) | `01_calcul.md` | ✅ (675 verts ; `logical_pv_uci`, `explosive_line_san/point/hunt/defenses`, `assign_defenses` généralisé à deux pointes par fiche) |
| 02 | Affichage : légende, miniature, faits LLM (router) + vérif VM putrapansi | `02_affichage.md` | ✅ (676 verts ; `_point_text`/`_hunt_text` param. `explosive` ; vérif VM : 12.Bb5!? → Variante jusqu'à 16...b4, « Pointe : 14.Nxc7+ prépare 15.Nxa8, qui gagne Qa8. », `verif_vm_putrapansi.txt`) |
| 03 | Run live (Nico, prochaine vraie partie, avec celui du sprint 71) | `03_run_live.txt` | ✅ |

Dettes : tableau dans `docs/sprint70/00_etat.md`, inchangé ; le sprint vise 67-2. Palace prod non
touché (aucun champ neuf stocké).

## §REPRISE

Sprint clos le 2026-12-03 ; suite au sprint 73 (`docs/sprint73/00_etat.md`). Historique :

Lire : `CLAUDE.md`, ce fichier, puis le kickoff du premier tronçon ⏳. Tronçons 01 (calcul) et 02
(affichage) faits ; vérif VM putrapansi conforme (`verif_vm_putrapansi.txt`). Prochaine étape :
tronçon 03, run live par Nico (avec celui du sprint 71).
