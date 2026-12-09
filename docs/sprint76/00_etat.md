# Sprint 76 — forme de la formule de précision

**Phase** : clos le 2026-12-09 sur demande de Nico (tag `sprint-76`). Run live : points 1 et 2 faits, points 3 et 4 non joués.
**Branche** : `feat/sprint76-forme-precision`.
**Docs** : `audit_formule.md` (diagnostic et mesures).

## Constat de l'audit

La fenêtre de pondération Lichess varie avec la longueur de partie : c'est elle qui crée le biais de longueur.
Moyenne arithmétique des précisions par coup, c = 0,20 : écart absolu moyen 3,9 pts contre 10,9 en prod
[n=11 parties, validation croisée par partie 3,9]. Détail : `audit_formule.md`.

## Décisions arrêtées

- Précision de partie = moyenne arithmétique des précisions par coup, `_ACCURACY_SLOPE` = 0,20. Raison : meilleure forme mesurée, un seul paramètre, cohérente avec `/precision`, `/ouvertures` et les phases.
- Recalcul des fiches par `scripts/recalc_chess_scores.py --apply` (inchangé), service arrêté, au run live. Palace prod touché : sauvegarde et contrôle déjà dans le script.
- Baisse des précisions par coup acceptée (perte 5 : 56 → 39).
- Un tronçon de code + run live.

## Tronçons

| # | Kickoff | Contenu | État |
|---|---|---|---|
| 01 | `01_moyenne_arithmetique.md` | `_game_accuracy` arithmétique, c = 0,20, test nominal | ✅ |
| 02 | `02_run_live.txt` | Nico : recalcul des fiches, nouvelle partie vs chess.com, `/precision`, `/ouvertures` | ◐ points 1-2 faits (Δ ≤ 7,3 pts [n=2 parties]), 3-4 non joués |

Dette fermée par le sprint (si le run live confirme) : 75-4.

## Clôture (2026-12-09)

Sprint clos sur demande de Nico. Dette 75-4 fermée : écart par partie ramené dans la cible [n=13 parties, `audit_chesscom_3parties.md`].
Arbitrages ouverts du § 8 de l'audit reportés en dettes 76-1 à 76-4 (`docs/sprint78/00_etat.md`).

## §REPRISE

Tronçon 01 fait (`chess_coach/summary.py` : moyenne arithmétique, c = 0,20, `import statistics` retiré ;
test renommé `test_accuracy_arithmetic_and_worst_move` ; `tests/execution/test_chess_router.py` : précision figée 7 % → 0 %).
Reste : run live par Nico (`02_run_live.txt`).
Run live, point 1 fait (fiches recalculées : Udders8 66,6 / 63,6). Point 2 : Skecek (09/12) Δ −3,2 / −2,7, Danya (07/12) Δ −2,8 / −7,3.
Audit du brief chess.com sur 3 parties (2026-12-09) : `audit_chesscom_3parties.md`, arbitrages en § 8.
Hors kickoff, validé en live le 2026-12-04 : échiquier en plein écran sur Telegram Desktop (disposition PC), fiche conservée au rechargement (commits `e9690d4`, `28844db`).

## Sujet proposé

Rapprocher la précision d'ARIA de celle de chess.com au niveau de chaque partie, pas seulement en moyenne.
Constat du sprint 75 (`docs/sprint75/mesures_chesscom.md`) : le coefficient c règle le biais, mais
l'écart absolu reste ≈ 10 pts [n=11 parties] quel que soit c. L'erreur suit la longueur de la partie,
dans le même sens pour les deux camps (courtes sous-estimées, longues surestimées).

Pistes à auditer : fenêtre et poids de la moyenne pondérée (`chess_coach/summary.py:_game_accuracy`),
poids des coups faciles, retour d'une moyenne harmonique partielle. Jeu de mesure : les 11 parties
du tableau, plus les bilans que Nico poste chaque jour. Le script `scripts/recalc_chess_scores.py`
est idempotent : il suffit de le relancer (service arrêté) après le changement.

En prod : c = 0,12 (biais −6 pts [n=11 parties]) ; c = 0,08 annule le biais sans réduire la dispersion.

## Dettes ouvertes par le sprint 75

| # | Dette | Constat | Piste |
|---|---|---|---|
| 75-1 | Seuils voisins | ❗ 10, tournants 20, pire coup 10, flèches 10 calibrés sur l'ancien barème | Réévaluer après calibrage |
| 75-2 | Texte indexé des fiches | Le document des anciennes fiches cite les anciens compteurs | Ré-embedding si gênant |
| 75-3 | Théorie sur anciennes fiches | `fen_before` non stocké : pas de catégorie théorie rétroactive (« 0,0 coups de théorie ») | Rejeu depuis les uci si besoin |
| 75-4 | Forme de la formule | Voir ci-dessus | Sujet proposé du sprint 76 |
| 75-5 | Formats de date | Fiches en `2026.10.19` et `2026-10-19` mélangés | Normaliser à l'écriture + migration |
| 75-6 | Arrêt du service | `systemctl stop` pendant une analyse : SIGKILL après délai, partie en cours perdue | Arrêt propre ou avertissement |
| 75-7 | Théorie incomplète | Table d'ouvertures : 2 coups de théorie aux noirs après 3...a6 là où chess.com en compte 3 | Compléter la table |

Dettes du sprint 74 (74-1 à 74-11) : `docs/sprint75/00_etat.md`. Antérieures : `docs/sprint70/00_etat.md`.
Retours 👎 non traités : lancer `/amelioration`.
