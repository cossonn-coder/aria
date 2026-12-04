# Sprint 76 — audit : forme de la formule de précision (2026-12-04)

Jeu de mesure : les 11 parties de `docs/sprint75/mesures_chesscom.md` (22 précisions chess.com).
Demi-coups lus dans le palace (lecture seule, `load_games`), soit `plies_json` des fiches recalculées au sprint 75.
Variantes calculées hors prod, sans Stockfish, sur les pertes stockées (`_effective_loss`).

## 1. Code concerné

`chess_coach/summary.py` :

- `_ACCURACY_SLOPE = 0.12` (l. 68) : pente de l'exponentielle par coup ;
- `_accuracy(loss)` (l. 71) et `_move_accuracy(loss)` (l. 76) : précision d'un coup ;
- `_game_accuracy(plies, color)` (l. 84-104) : moyenne **pondérée** de Lichess. Fenêtre glissante de
  `len/10` demi-coups bornée 2..8, poids = écart-type des % de gain de la fenêtre, borné [0,5 ; 12].
  `statistics` ne sert qu'à cette pondération (l. 101).

Callers de `_game_accuracy` (grep exhaustif hors tests) :

| Caller | Usage |
|---|---|
| `summary._scores` l. 269-270 | `accuracy` / `accuracy_opponent` de la fiche (bilan Telegram, recalcul) |
| `player_stats._opponent_accuracy` l. 110 | précision adverse recalculée si absente de la fiche |
| `board_interface` l. 214, 323-324 | échiquier : précision de la partie, courbe cumulée par camp (`line_accuracy`) |
| `scripts/backfill_chess_accuracy.py` l. 43 | script du sprint 55, historique |

Callers de `_accuracy` / `_move_accuracy` : phases (`_scores` l. 264, moyenne **arithmétique**), notes
par axe (`axis_grades`, `_GRADE_LOSSES`), `player_stats` (`/precision`, `/ouvertures`, moyennes
**arithmétiques** par coup), échiquier (`moves`). Tous suivent la pente sans modification.

`scripts/recalc_chess_scores.py` appelle `_scores` : il suit le changement sans modification et reste idempotent.

## 2. Diagnostic

Variantes testées, chaque fois avec le c qui minimise l'écart absolu moyen (MAE), grille 0,02..0,30.
LOO = MAE quand c est ajusté sans la partie testée (validation croisée par partie).
« corr » = corrélation entre la longueur de la partie et l'erreur.

| Agrégat | c* | biais | MAE | LOO | corr |
|---|---|---|---|---|---|
| pondérée Lichess (prod, fenêtre len/10 bornée 2..8) | 0,06 | +4,6 | 10,4 | 15,9 | +0,84 |
| pondérée, sans bornes de poids | 0,06 | +4,3 | 11,2 | 15,5 | +0,84 |
| pondérée, fenêtre fixe 2 | 0,04 | −2,7 | 5,4 | 5,4 | +0,26 |
| pondérée, fenêtre fixe 4 | 0,08 | −1,5 | 5,1 | 6,0 | +0,53 |
| pondérée, fenêtre fixe 8 | 0,14 | −1,3 | 4,9 | 5,2 | +0,60 |
| (pondérée + arithmétique) / 2 | 0,15 | −3,0 | 6,9 | 10,3 | +0,80 |
| harmonique | 0,05 | +1,8 | 9,3 | 9,3 | −0,08 |
| f(perte moyenne) | 0,09 | +0,5 | 4,2 | 4,2 | +0,35 |
| **arithmétique** | **0,20** | **−0,3** | **3,9** | **3,9** | +0,34 |
| arithmétique hors positions jouées (< 10 % ou > 90 %) | 0,20 | −0,6 | 4,1 | 4,3 | +0,28 |

Valeurs [n=11 parties, 22 précisions, une seule profondeur d'analyse 0,15 s].

**Cause** : la fenêtre de pondération varie avec la longueur (2 demi-coups à 14 dc, 8 à 108 dc).
Chaque taille de fenêtre a son propre c optimal (0,04 pour 2, 0,14 pour 8) : à c unique, les parties
courtes sont jugées trop sévèrement et les longues trop gentiment. C'est le biais de longueur constaté au
sprint 75. Aucune fenêtre fixe ne fait mieux que la moyenne arithmétique simple.

**Meilleure forme** : moyenne arithmétique des précisions par coup, c = 0,20. Un seul paramètre, et la LOO
est égale à la MAE : pas de signe de surajustement [n=11 parties].

## 3. Détail par partie (erreur = ARIA − chess.com)

| Partie | dc | camp | chess.com | prod c=0,12 | arithmétique c=0,20 |
|---|---|---|---|---|---|
| Dhiyush_64 | 14 | Nico | 82,8 | 55,4 (−27,4) | 73,2 (−9,6) |
| Dhiyush_64 | 14 | adv. | 52,4 | 31,1 (−21,3) | 60,5 (+8,1) |
| Rameshtpj | 26 | Nico | 68,5 | 31,9 (−36,6) | 63,0 (−5,5) |
| Rameshtpj | 26 | adv. | 81,6 | 51,6 (−30,0) | 72,1 (−9,5) |
| BiTay103 | 35 | Nico | 85,3 | 74,8 (−10,5) | 83,4 (−1,9) |
| BiTay103 | 35 | adv. | 67,4 | 51,8 (−15,6) | 71,2 (+3,8) |
| thenewlamalama0 | 54 | Nico | 73,5 | 60,7 (−12,8) | 68,6 (−4,9) |
| thenewlamalama0 | 54 | adv. | 78,0 | 74,2 (−3,8) | 72,7 (−5,3) |
| admiralsohayle | 55 | Nico | 63,1 | 45,5 (−17,6) | 58,6 (−4,5) |
| admiralsohayle | 55 | adv. | 67,1 | 53,6 (−13,5) | 68,8 (+1,7) |
| GM_ADAADA | 74 | Nico | 63,3 | 69,9 (+6,6) | 69,1 (+5,8) |
| GM_ADAADA | 74 | adv. | 75,6 | 79,5 (+3,9) | 70,2 (−5,4) |
| hatuanchi | 74 | Nico | 59,8 | 61,1 (+1,3) | 65,4 (+5,6) |
| hatuanchi | 74 | adv. | 61,6 | 66,5 (+4,9) | 62,0 (+0,4) |
| Udders8 | 79 | Nico | 64,0 | 65,8 (+1,8) | 66,6 (+2,6) |
| Udders8 | 79 | adv. | 63,2 | 63,8 (+0,6) | 63,6 (+0,4) |
| EltitoRuiz | 67 | Nico | 63,9 | 71,2 (+7,3) | 67,9 (+4,0) |
| EltitoRuiz | 67 | adv. | 61,6 | 69,4 (+7,8) | 66,2 (+4,6) |
| Nikderoberboss | 80 | Nico | 70,0 | 75,3 (+5,3) | 70,3 (+0,3) |
| Nikderoberboss | 80 | adv. | 68,6 | 69,6 (+1,0) | 69,6 (+1,0) |
| nonong0405 | 108 | Nico | 67,9 | 74,0 (+6,1) | 68,8 (+0,9) |
| nonong0405 | 108 | adv. | 69,5 | 73,3 (+3,8) | 70,3 (+0,8) |

Erreurs résiduelles les plus fortes : parties de 14 et 26 dc (7 à 13 coups par camp). Avec si peu de
coups, un coup mal évalué à 0,15 s déplace la moyenne de plusieurs points. C'est un plancher de bruit,
pas un défaut de forme.

## 4. Effets d'un passage à « arithmétique, c = 0,20 »

- La précision de la partie devient la moyenne des précisions par coup. Elle est alors **cohérente** avec
  les moyennes de `/precision`, de `/ouvertures` et des phases, qui sont déjà arithmétiques.
- Les précisions par coup baissent : une perte de 5 donne 39 au lieu de 56. Les moyennes de `/precision` et
  des phases baissent aussi. Les notes par axe (`_GRADE_LOSSES`) restent définies en perte : le barème
  suit la pente sans réglage.
- Le test de calibrage (`test_calibrage_precision.py`, fourchette 63..68) passe toujours : Udders8 donne
  66,6 / 63,6.
- Les tests de l'échiquier et de `player_stats` n'affirment aucune valeur pondérée (vérifié au grep).
- **Palace prod** : il faut relancer `scripts/recalc_chess_scores.py --apply`, service arrêté
  (champs `accuracy*` des 743 fiches). C'est l'exception au calibrage faible : sauvegarde et contrôle sont déjà
  dans le script.

## 5. Limites

- 11 parties, une seule cadence d'analyse (0,15 s), un seul joueur côté Nico. Sur des parties courtes, le
  bruit reste d'environ ±10 pts [n=2 parties courtes].
- CAPS2 est propriétaire : « arithmétique » est la forme qui colle le mieux, pas celle de chess.com.
- Le flux quotidien de bilans permettra de revérifier c. Le script de recalcul est idempotent.
