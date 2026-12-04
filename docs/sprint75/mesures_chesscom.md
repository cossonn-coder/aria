# Sprint 75 — précisions chess.com relevées par Nico (2026-12-04)

Jeu de mesure du calibrage (dette 75-4). Écart = ARIA − chess.com. « dc » = demi-coups.
ARIA à c = 0,12 : valeur des fiches après recalcul. Colonne c = 0,06 : recalcul hors palace, lecture seule.

| Adversaire | Nico | dc | chess.com toi / adv. | ARIA c=0,12 | ARIA c=0,06 (écart) |
|---|---|---|---|---|---|
| Dhiyush_64 | blancs | 14 | 82,8 / 52,4 | 55,4 / 31,1 | 72,6 / 44,3 (−10 / −8) |
| Rameshtpj | blancs | 26 | 68,5 / 81,6 | 31,9 / 51,6 | 51,0 / 69,1 (−18 / −13) |
| BiTay103 | blancs | 35 | 85,3 / 67,4 | 74,8 / 51,8 | 83,7 / 67,9 (−2 / +1) |
| thenewlamalama0 | blancs | 54 | 73,5 / 78,0 | 60,7 / 74,2 | 69,8 / 81,6 (−4 / +4) |
| admiralsohayle | noirs | 55 | 63,1 / 67,1 | 45,5 / 53,6 | 57,0 / 63,2 (−6 / −4) |
| GM_ADAADA | blancs | 74 | 63,3 / 75,6 | 69,9 / 79,5 | 79,5 / 87,2 (+16 / +12) |
| hatuanchi | blancs | 74 | 59,8 / 61,6 | 61,1 / 66,5 | 69,9 / 75,9 (+10 / +14) |
| Udders8 | blancs | 79 | 64,0 / 63,2 | 65,8 / 63,8 | 77,3 / 74,6 (+13 / +11) |
| EltitoRuiz | noirs | 67 | 63,9 / 61,6 | 71,3 / 69,4 | 79,3 / 79,0 (+15 / +17) |
| Nikderoberboss | noirs | 80 | 70,0 / 68,6 | 75,3 / 69,6 | 84,0 / 78,7 (+14 / +10) |
| nonong0405 | noirs | 108 | 67,9 / 69,5 | 74,0 / 73,3 | 83,5 / 80,9 (+16 / +11) |

EltitoRuiz et Nikderoberboss envoyées à ARIA pendant le live (analyse neuve, c = 0,12).
Udders8, bilan complet chess.com (toi · adv.) : théorie 3·3, meilleurs 13·10, excellents 1·1,
très bien 4·2, bons 4·9, imprécisions 4·4, erreurs 8·5, manqués 3·3, gaffes 0·2 ;
classement de la partie 1450 · 1400.

Synthèse sur les 11 parties (22 précisions) :

| c | biais moyen | écart absolu moyen |
|---|---|---|
| 0,04 | +10,7 | 11,8 |
| 0,06 | +4,6 | 10,4 |
| 0,08 | +0,1 | 10,5 |
| 0,10 | −3,5 | 10,8 |
| 0,12 (en prod) | −6,3 | 10,9 |

c règle le biais, pas la dispersion : l'écart absolu reste ≈ 10 pts [n=11 parties] quel que soit c.
Les deux camps d'une même partie s'écartent dans le même sens : sous-estimation sur les parties
courtes, surestimation sur les longues. Udders8 suit la règle : c = 0,12 a été réglé sur elle seule.
Piste pour la conception : la pondération (fenêtre de len/10 demi-coups bornée 2..8, écart-type)
ou un poids des coups faciles différent de celui de chess.com, plutôt que le coefficient c.
