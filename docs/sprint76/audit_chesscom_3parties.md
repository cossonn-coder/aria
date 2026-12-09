# Sprint 76 — audit : ARIA contre chess.com sur 3 parties (2026-12-09)

Brief de Nico : parties Udders8 (04/12), Danya_1012 (07/12), Skecek (09/12), précisions et comptes
par catégorie chess.com contre ARIA. Audit seul, aucun code touché.
Tableau coup par coup : `coups_3parties.md`. Fiches lues dans le palace en lecture seule ;
parties rejouées hors prod avec `analyze_game` à 0,15 s (prod), 1 s et 3 s par position.

## 1. Les chiffres ARIA du brief pour Udders8 sont périmés

Le bilan Udders8 (80 / 71, sans ligne théorie) a été envoyé le 04/12 à 06:56, avant le déploiement des
sprints 75 et 76 (service redémarré le 04/12 à 12:31). La fiche a ensuite été recalculée
(`recalc_chess_scores.py --apply`). Elle porte 66,6 / 63,6. Le message Telegram, lui, n'est jamais réécrit.
L'écart « +15,9 » du brief n'existe plus.

## 2. Précision : déjà dans la cible du sprint 76

| Partie | chess.com toi / adv. | ARIA prod 0,15 s (Δ) | ARIA 1 s (Δ) | ARIA 3 s (Δ) |
|---|---|---|---|---|
| Udders8 | 64,1 / 63,3 | 66,6 / 63,6 (+2,5 / +0,3) | 64,7 / 62,1 (+0,6 / −1,2) | 62,1 / 60,7 (−2,0 / −2,6) |
| Danya_1012 | 86,7 / 76,1 | 83,9 / 68,8 (−2,8 / −7,3) | 85,9 / 74,1 (−0,8 / −2,0) | 86,3 / 69,7 (−0,4 / −6,4) |
| Skecek | 93,8 / 85,0 | 90,6 / 82,3 (−3,2 / −2,7) | 91,6 / 82,7 (−2,2 / −2,3) | 91,6 / 81,1 (−2,2 / −3,9) |
| Écart absolu moyen | | 3,1 [n=3 parties] | 1,5 [n=3 parties] | 2,9 [n=3 parties] |

- Sur les 13 parties mesurées (les 11 du sprint 75, plus Danya et Skecek), la formule en prod
  (moyenne arithmétique, c = 0,20) donne un écart absolu moyen de 3,9 et un biais de −0,9 [n=13 parties]. Le c optimal reste 0,20.
- H2 (formule Lichess `103,1668·exp(−0,04354·x) − 3,1669`) : c'est déjà la forme utilisée, avec une pente de 0,20 au lieu de 0,04354.
  La pente Lichess donne un biais de +10,7 [n=11 parties, sprint 75].
- H3 (profondeur) : passer à 1 s par position fait mieux, mais 3 s ne confirme pas (2,9). Rien n'est
  démontré à n = 3. Coût : analyse environ 4 fois plus longue (Udders8 : 14 s → 55 s).
- Partie Skecek : jouée après le déploiement, elle compte comme le point 2 du run live (`02_run_live.txt`).
  Les deux camps sont à moins de 5 pts. Partie Danya : l'adversaire est à −7,3.

## 3. Catégories : correspondance corrigée

Erreur dans le brief : en français, le « Excellent » de chess.com traduit *Great move* (« ! », coup unique).
C'est un meilleur coup. L'« Excellent » d'ARIA (perte < 2, pas le coup du moteur) correspond au
« Très bien » de chess.com (*Excellent* en anglais). Totaux corrigés, 6 camps :

| Catégorie | chess.com | ARIA prod (fiches) |
|---|---|---|
| Théorie | 17 | 14 |
| Brillant | 1 | 3 |
| Meilleur (+ Great chez chess.com) | 99 | 89 |
| Excellent (« Très bien » chez chess.com) | 36 | 56 |
| Bon | 24 | 33 |
| Imprécision | 17 | 15 |
| Erreur | 22 | 8 |
| Manqué | 8 | 9 |
| Gaffe | 3 | 0 |

Le brief comptait 4 erreurs ARIA. C'étaient les anciens bilans (avant le sprint 75 pour Udders8).

## 4. Les NAG de la partie 2 sont la classification chess.com

Les comptes tirés des NAG sont identiques à ceux de chess.com pour les deux camps : $1 = Great, $2 = erreur,
$6 = imprécision, $9 = manqué. Comparaison coup par coup, ARIA prod (perte en pts) :

| Coup | chess.com | ARIA 0,15 s | ARIA 1 s |
|---|---|---|---|
| 4.cxd4 | erreur | imprécision (8,4) | imprécision (6,8) |
| 6...Bb4 | imprécision | bon (3,9) | bon (3,0) |
| 8.Bb5 | imprécision | manqué (13,5) | bon (2,6) |
| 10.d5 | erreur | imprécision (5,4) | bon (2,4) |
| 11.Bxd7+ | erreur | erreur (11,6) | erreur (10,4) |
| 11...Nexd7 | manqué | manqué (11,7) | manqué (11,6) |
| 13...Qe7 | erreur | imprécision (5,5) | bon (3,9) |
| 14.Rfe1 | erreur | imprécision (6,5) | bon (4,9) |
| 16.Rad1 | imprécision | excellent (1,3) | excellent (1,4) |
| 16...Qc6 | erreur | erreur (10,4) | imprécision (9,0) |
| 17.Qd4 | manqué | manqué (18,0) | gaffe (21,4) |
| 7...Nc6, 10...Ne5, 12...O-O | Great | meilleur | meilleur |

**Diagnostic** : les « erreurs » chess.com valent 4 à 8 pts chez ARIA, soit la moitié du seuil (10).
Une analyse plus profonde ne referme pas l'écart. Elle le creuse plutôt : la position paraît plus calme à 1 s.
chess.com mesure donc les pertes sur une autre échelle. Son modèle de % de gain dépend du classement et il est
propriétaire. Ce n'est pas un problème de profondeur.

## 5. Seuils et échelle testés (H1)

Grille sur les 13 parties : pente de la courbe win % multipliée par 1 à 2,5, seuils (bon, imprécision,
erreur, gaffe) de (2, 5, 10, 20) à (1, 3, 6, 12). Mesures : écart absolu moyen des précisions [n=13 parties]
et somme des écarts de comptes [n=3 parties, 6 camps].

- La précision ne bouge presque pas : écart absolu moyen de 3,7 à 4,0, pour un c optimal de 0,15 à 0,20.
- La somme des écarts de comptes passe de 72 (prod) à 60 au mieux (pente × 1,75, mêmes seuils), avec toujours
  −8 erreurs. Baisser les seuils fait basculer les coups en « manqué » (la règle de ligne 🔎 partage les seuils)
  et crée des gaffes en trop.
- Coup « meilleur » si perte ≤ 0,5 (au lieu de « coup du moteur seulement ») : 72 → 66,
  meilleurs 89 → 112 contre 99 (l'écart change de sens), excellents 56 → 33 contre 36. Gain réel
  sur les excellents seulement [n=3 parties] ; un seuil entre 0 et 0,5 serait à mesurer.

Avec 3 parties de référence complète, aucun jeu de seuils ne se distingue du bruit d'un coup à l'autre.

## 6. Ouverture de la partie 3 (Caro-Kann contre Pirc)

La table Lichess (`chess_coach/data/openings.tsv`) n'a pas de position pour 1.e4 c6 2.d4 d6. `detect_opening`
garde la dernière position connue, 2.d4, B12 « Caro-Kann Defense ». L'ECO B07 de la fiche vient de
l'en-tête du PGN chess.com. Ce n'est pas un bug du code : c'est une limite de la table et de la règle
« dernière position connue ». Corriger revient à choisir une règle, ce qui est un arbitrage.

## 7. Théorie

Écarts : Udders8 adversaire 2 contre 3, Skecek 2 / 1 contre 3 / 2. Même cause que la dette 75-7 : la table
s'arrête avant le livre de chess.com, et ARIA arrête la théorie dès la première position inconnue.
L'absence de ligne théorie dans le brief (partie 1) vient du bilan périmé (§ 1).

## 8. Arbitrages pour Nico

1. **Précision** : ne rien changer (recommandé). Cible atteinte [n=13 parties]. Le passage à 1 s par
   position reste une piste à remesurer sur plus de parties.
2. **« Meilleur » si perte ≤ 0,5** : petit changement, rapproche surtout les excellents de chess.com.
   Effet sur la précision : +0,3 pt au plus [n=3 parties].
3. **Erreurs** : pas de correction fiable possible à n = 3. Il faut des parties avec NAG (export chess.com
   annoté, comme la partie 2) pour recaler l'échelle coup par coup.
4. **Ouverture** : préférer le nom de l'ECO de l'en-tête quand la table s'arrête avant l'en-tête, ou garder
   la règle actuelle.
5. **Théorie** : dette 75-7, inchangée.
