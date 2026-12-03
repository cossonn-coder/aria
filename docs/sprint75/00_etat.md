# Sprint 75 — état du sprint

**Phase** : à ouvrir par `/conception` (sujet à choisir par Nico).
**Branche** : à créer depuis `main` (tag `sprint-74`).

## Contexte hérité

- Sprints 73 et 74 clos le 2026-12-03 sur run live (légende Telegram chiffrée ; statistiques
  joueur `/precision`, `/ouvertures` avec précision, option « pire »).
- Tableau des dettes antérieures : `docs/sprint70/00_etat.md`.

## Candidats (annoncés au sprint 74, non arbitrés)

- Extension du tagueur tactique et motifs adverses (dettes 74-1, 74-2).
- Regroupement d'ouvertures voisines (74-3, reprend 61-9).
- Sous-catégories de stratégie (74-4).
- Étape 9 : texte du coach.

## Dettes ouvertes par le sprint 74

| # | Dette | Constat | Piste |
|---|---|---|---|
| 74-1 | Tactiques autorisées | Motifs sur les coups adverses absents (PV longue non stockée) ; pas de pairs pour les tactiques trouvées (« adv. — ») | Stocker / recalculer la PV adverse |
| 74-2 | Thèmes Lichess non détectés | Promotion, sous-promotion, prise en passant, roque, coup tranquille, coup défensif, attaque côté roi / dame, zugzwang affichés « non suivi » | Étendre `motifs.py` ; anciennes fiches seulement par réanalyse |
| 74-3 | Regroupement d'ouvertures | Portsmouth + Delayed Wing = gambit de l'aile ; Philidor à découper (Bird gambit / partie de l'Opéra) | Table de regroupement |
| 74-4 | Sous-catégories de stratégie | Espace, structure de pions, pièces actives, attaque, défense : aucune définition | Conception |
| 74-5 | Pair Maia | Précision attendue à l'Elo de Nico : écarté | — |
| 74-6 | `level._cadence` | Garde ses propres seuils, sans « longue » | Aligner sur `game_cadence` |
| 74-7 | Découpe Telegram | Longs messages coupés en plein mot (`/ouvertures` : « 0,43 e » / « rreur ») | Couper aux fins de ligne |
| 74-8 | Effectifs incohérents | `/ouvertures` (issue connue) vs `/precision ouverture` (toutes fiches) : von Hennig 23 vs 24 | Même filtre |
| 74-9 | Moyenne sous filtre | `/ouvertures <filtre>` : « vs ta moyenne » sur les seules fiches filtrées (« +0,0 ») | Moyenne globale |
| 74-10 | Affichage tactique | Colonne « adv. — » sur toutes les lignes ; casse « mat du couloir » | Cosmétique |
| 74-11 | `/help` | Ne mentionne pas l'option `pire` | Une ligne |

## §REPRISE

Lire `CLAUDE.md`, ce fichier. Prochaine étape : Nico choisit le sujet, puis `/conception sprint 75`.
