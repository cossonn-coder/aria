# Sprint 76 — forme de la formule de précision

**Phase** : à concevoir (`/conception sprint 76`).
**Branche** : à créer à l'ouverture.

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
