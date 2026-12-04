# Calibrage de la précision d'ARIA sur chess.com — audit (2026-12-04)

Partie : BaguetteCopter (blancs, 1888) – Udders8 (noirs, 1867), Caro-Kann B15, 1-0 au coup 40.
Cible chess.com : 64,1 / 63,3. Rien n'est modifié dans le code de prod : ce document est l'audit
qui précède le fix (sujet candidat du sprint 75).

## 1. Reproduction

Le bilan ARIA a été rejoué via `analyze_game` à 0,15 s par position (réglage de prod, ≈ 88 500 nœuds),
puis `move_counts` et `_game_accuracy`.
On retrouve exactement le message Telegram : 80,5 / 70,7, avec les mêmes catégories (1 brillant, 14 meilleurs, 11 excellents, etc.).

Un second passage à 4 s par position (≈ 2,4 M nœuds, 5 min 15 s [1 mesure, 8 moteurs]) a servi à mesurer l'effet de la profondeur.

## 2. Diagnostic

| Cause | Constat | Effet sur cette partie |
|---|---|---|
| Seuils de qualité (H1) | ARIA : imprécision ≥ 10, erreur ≥ 20, gaffe ≥ 30 pts de % de gain. Seuils publics de chess.com : ≥ 5 / ≥ 10 / ≥ 20 [hypothèse, barème « expected points » non officiel]. ARIA est **deux fois plus tolérant**. | Les 8 + 5 erreurs de chess.com tombent en « bons » ou « excellents » chez ARIA. |
| Profondeur (H2) | 0,15 s sous-estime plusieurs pertes : 23.Be2 (1,6 → 6,1), 34.Ng3 (9,1 → 17,1), 38.Kf2 (1,5 → 17,5), 23…g6 (15,5 → 25,4). | Précision ARIA 80,5 / 70,7 → 76,5 / 59,4 à 4 s. |
| Livre (H3) | ARIA n'a pas de catégorie « théorique ». Les 3 premiers coups de chaque camp vont en meilleurs ou excellents. | Effet sur les catégories seulement. Retirer les coups de livre du calcul déplace la précision de moins de 1,5 pt. |
| Formule (H4) | La formule par coup est bien celle de Lichess. Mais l'agrégat Lichess, (moyenne pondérée + moyenne harmonique) / 2, est dominé par la pire gaffe : 39…Bd7 (−58,7 pts) écrase les noirs. | Asymétrie de 10 à 17 pts entre camps, alors que chess.com les met à 0,8 pt. **Aucun réglage de k (pente cp → %) ni des seuils ne corrige cela tant que la moyenne harmonique est gardée** (meilleur écart cumulé ≥ 10 pts sur la grille testée). |

## 3. Paramètres candidats et résultats

Agrégat = **moyenne pondérée seule** (fenêtres Lichess, sans harmonique). Formule par coup
`103,1668 · exp(−c · perte) − 2,1669` avec **c = 0,12**, au lieu de 0,04354. La pente cp → % reste celle de Lichess.
Seuils 2 / 5 / 10 / 20 (excellent / bon / imprécision / erreur / gaffe). Manqué : réponse ≥ 5 pts à une erreur adverse ≥ 10 pts.
Livre = 3 coups par camp.

| | chess.com | ARIA actuel (0,15 s) | Proposé (0,15 s) | Proposé (4 s) |
|---|---|---|---|---|
| Précision toi / adv. | 64,1 / 63,3 | 80,5 / 70,7 | 65,8 / 63,8 | 61,8 / 62,2 |
| Théorique | 3 / 3 | — | 3 / 3 | 3 / 3 |
| Brillant | 0 / 0 | 1 / 0 | 1 / 0 | 1 / 0 |
| Meilleur | 13 / 10 | 14 / 9 | 12 / 9 | 12 / 10 |
| Excellent + très bien (chess.com) ↔ excellent | 5 / 3 | 11 / 16 | 8 / 9 | 7 / 8 |
| Bon | 4 / 9 | 9 / 9 | 6 / 9 | 3 / 6 |
| Imprécision | 4 / 4 | 3 / 3 | 4 / 4 | 5 / 6 |
| Erreur | 8 / 5 | 1 / 0 | 3 / 2 | 6 / 1 |
| Manqué | 3 / 3 | 0 / 1 | 3 / 3 | 3 / 4 |
| Gaffe | 0 / 2 | 1 / 1 | 0 / 0 | 0 / 1 |

Le c optimal dépend de la profondeur : 0,128 à 0,15 s, 0,108 à 4 s [n=1 partie, 2 cibles, 2 à 3 paramètres libres : ajusté, pas validé].

## 4. Limites

- **Une seule partie.** Avec 2 cibles et 2 ou 3 paramètres, on peut toujours trouver un ajustement. Seule la structure du constat tient : enlever l'harmonique et durcir les seuils. La valeur de c n'est pas établie.
- **CAPS2, l'algorithme de chess.com, est propriétaire.** La forme exacte (pente dépendante de l'Elo, poids, traitement du livre) reste inconnue. Les seuils 5 / 10 / 20 sont ceux décrits publiquement, pas une spécification.
- **Pas de détail coup par coup chess.com.** La page d'analyse demande une connexion et un rendu JS. La comparaison se fait sur les totaux seulement.
- **« Très bien » (👍) de chess.com n'a pas d'équivalent ARIA.** Il est ici fusionné avec « excellent ».
- **Effets de bord d'un fix.** La précision alimente aussi `/precision`, `/ouvertures` (ligne 🎯), `/parties pire`, les notes d'axes (`_GRADE_LOSSES`), le rang de précision (`level.accuracy_rank`) et les fiches déjà stockées : leur champ `accuracy` est figé. Il faut un recalcul à la lecture ou une reprise des fiches. Les seuils de `_quality` servent aussi à `_BAD_HABIT_LOSS`, `_DECISIVE_LOSS` et à la ligne 🔎.

## 5. Données demandées

Il faut 10 à 15 parties supplémentaires avec leur bilan chess.com : précision des deux camps et décompte des catégories, idéalement de cadences variées et avec au moins une défaite. Le PGN plus une capture du bilan suffisent.

## 6. Décisions de Nico (2026-12-04)

- Les parties de calibrage arrivent au rythme d'une par jour : PGN et capture du bilan chess.com.
- L'analyse reste rapide, à 0,15 s par position. Le réglage se cale donc sur cette profondeur (c ≈ 0,12 à 0,13), pas sur 4 s.
- Toutes les fiches `chess_game` en mémoire seront recalculées par un script.
  Le recalcul part de `plies_json` (win_before / win_after / loss / quality), sans relancer Stockfish.
  Le précédent est `scripts/backfill_chess_accuracy.py` (sprint 55) : lecture via le bridge, écriture via le writer.
- L'impact sur les autres outils est accepté : les outils ne changent pas, seules leurs valeurs bougent.

## Annexe : coup par coup

Évaluations en centipions, point de vue des blancs. Perte en points de % de gain (camp qui joue).
La catégorie proposée ne tient pas compte ici du livre ni des « manqués ».

| Coup | Éval av→ap (cp, blancs) 0,15 s | Perte 0,15 s | Qualité ARIA | Préc. ARIA | Éval av→ap 4 s | Perte 4 s | Catégorie proposée (4 s) | Préc. proposée |
|---|---|---|---|---|---|---|---|---|
| 1. e4 | 34→32 | 0.2 | best | 100 | 27→26 | 0.1 | meilleur | 100 |
| 1… c6 | 32→44 | 1.1 | correct | 96 | 26→43 | 1.6 | excellent | 83 |
| 2. d4 | 44→72 | 0.0 | best | 100 | 43→28 | 1.4 | meilleur | 100 |
| 2… d5 | 72→42 | 0.0 | correct | 100 | 28→44 | 1.5 | meilleur | 100 |
| 3. Nc3 | 42→24 | 1.7 | correct | 94 | 44→27 | 1.6 | excellent | 83 |
| 3… a6 | 24→72 | 4.4 | correct | 83 | 27→67 | 3.7 | bon | 64 |
| 4. f3 | 72→48 | 2.2 | correct | 92 | 67→40 | 2.5 | bon | 75 |
| 4… e6 | 48→56 | 0.7 | best | 100 | 40→39 | 0.0 | meilleur | 100 |
| 5. Be3 | 56→46 | 0.9 | best | 100 | 39→34 | 0.5 | meilleur | 100 |
| 5… Bb4 | 46→62 | 1.5 | correct | 95 | 34→53 | 1.7 | excellent | 82 |
| 6. Bd3 | 62→54 | 0.7 | correct | 98 | 53→45 | 0.7 | excellent | 92 |
| 6… Ne7 | 54→60 | 0.5 | correct | 99 | 45→45 | 0.0 | meilleur | 100 |
| 7. Ne2 | 60→59 | 0.1 | best | 100 | 45→45 | 0.0 | meilleur | 100 |
| 7… O-O | 59→46 | 0.0 | best | 100 | 45→55 | 0.9 | excellent | 90 |
| 8. O-O | 46→51 | 0.0 | correct | 100 | 55→35 | 1.8 | excellent | 81 |
| 8… h6 | 51→76 | 2.3 | correct | 91 | 35→100 | 5.9 | imprécision | 49 |
| 9. a3 | 76→97 | 0.0 | correct | 100 | 100→93 | 0.6 | meilleur | 100 |
| 9… Bd6 | 97→122 | 2.2 | correct | 92 | 93→124 | 2.7 | bon | 72 |
| 10. e5 | 122→117 | 0.4 | best | 100 | 124→120 | 0.4 | meilleur | 100 |
| 10… Bc7 | 117→115 | 0.0 | best | 100 | 120→129 | 0.8 | meilleur | 100 |
| 11. Ng3 | 115→1 | 10.3 | inaccuracy | 64 | 129→0 | 11.7 | erreur | 23 |
| 11… f6 | 1→147 | 13.1 | inaccuracy | 56 | 0→134 | 12.1 | erreur | 22 |
| 12. f4 | 147→128 | 1.6 | best | 100 | 134→135 | 0.0 | meilleur | 100 |
| 12… Nd7 | 128→156 | 2.4 | correct | 91 | 135→151 | 1.4 | excellent | 85 |
| 13. Nce2 | 156→136 | 1.7 | best | 100 | 151→142 | 0.8 | excellent | 92 |
| 13… b5 | 136→161 | 2.1 | correct | 92 | 142→157 | 1.3 | excellent | 86 |
| 14. b3 | 161→98 | 5.5 | correct | 79 | 157→92 | 5.7 | imprécision | 50 |
| 14… Bb7 | 98→137 | 3.4 | correct | 87 | 92→142 | 4.4 | bon | 59 |
| 15. c4 | 137→40 | 8.7 | correct | 69 | 142→21 | 10.8 | erreur | 26 |
| 15… Bb6 | 40→247 | 17.6 | inaccuracy | 46 | 21→258 | 20.2 | gaffe | 7 |
| 16. Qd2 | 247→8 | 20.6 | mistake | 40 | 258→-10 | 23.0 | gaffe | 4 |
| 16… f5 | 8→230 | 19.3 | inaccuracy | 42 | -10→239 | 21.6 | gaffe | 6 |
| 17. cxb5 | 230→113 | 9.7 | correct | 65 | 239→115 | 10.3 | erreur | 28 |
| 17… cxb5 | 113→124 | 1.0 | correct | 97 | 115→111 | 0.0 | excellent | 100 |
| 18. Rfc1 | 124→103 | 1.9 | correct | 93 | 111→102 | 0.8 | excellent | 92 |
| 18… Ba5 | 103→119 | 1.4 | correct | 95 | 102→99 | 0.0 | meilleur | 100 |
| 19. b4 | 119→74 | 4.0 | correct | 84 | 99→87 | 1.1 | excellent | 89 |
| 19… Bb6 | 74→79 | 0.5 | correct | 99 | 87→88 | 0.1 | meilleur | 100 |
| 20. Rc3 | 79→45 | 3.1 | correct | 88 | 88→61 | 2.4 | bon | 75 |
| 20… Ng6 | 45→102 | 5.1 | correct | 80 | 61→119 | 5.2 | imprécision | 53 |
| 21. Nh5 | 102→69 | 3.0 | correct | 89 | 119→35 | 7.6 | imprécision | 39 |
| 21… Qh4 | 69→67 | 0.0 | best | 100 | 35→52 | 1.6 | excellent | 83 |
| 22. Neg3 | 67→61 | 0.5 | correct | 99 | 52→50 | 0.2 | meilleur | 100 |
| 22… Ne7 | 61→130 | 6.2 | correct | 77 | 50→96 | 4.2 | bon | 60 |
| 23. Be2 | 130→112 | 1.6 | best | 100 | 96→29 | 6.1 | imprécision | 48 |
| 23… g6 | 112→308 | 15.5 | inaccuracy | 50 | 29→345 | 25.4 | gaffe | 3 |
| 24. Nf6+ | 308→-90 | 33.9 | blunder | 21 | 345→-75 | 34.9 | gaffe | 0 |
| 24… Nxf6 | -90→-108 | 0.0 | best | 100 | -75→-87 | 0.0 | meilleur | 100 |
| 25. exf6 | -108→-191 | 7.1 | correct | 74 | -87→-184 | 8.4 | imprécision | 36 |
| 25… Qxf6 | -191→-145 | 3.9 | correct | 85 | -184→-159 | 2.1 | bon | 78 |
| 26. Nf1 | -145→-167 | 1.9 | correct | 93 | -159→-192 | 2.7 | bon | 72 |
| 26… Rac8 | -167→-139 | 2.4 | correct | 91 | -192→-135 | 4.8 | bon | 56 |
| 27. Rac1 | -139→-179 | 3.4 | correct | 87 | -135→-152 | 1.5 | excellent | 84 |
| 27… Rxc3 | -179→-168 | 0.9 | best | 100 | -152→-178 | 0.0 | meilleur | 100 |
| 28. Rxc3 | -168→-149 | 0.0 | best | 100 | -178→-180 | 0.2 | meilleur | 100 |
| 28… Rc8 | -149→-100 | 4.3 | correct | 83 | -180→-101 | 6.8 | imprécision | 43 |
| 29. g4 | -100→-259 | 13.1 | inaccuracy | 56 | -101→-275 | 14.2 | erreur | 17 |
| 29… fxg4 | -259→-236 | 1.7 | correct | 94 | -275→-252 | 1.7 | excellent | 82 |
| 30. Bxg4 | -236→-260 | 1.8 | correct | 93 | -252→-252 | 0.0 | meilleur | 100 |
| 30… Nf5 | -260→-143 | 9.4 | correct | 66 | -252→-110 | 11.7 | erreur | 23 |
| 31. Bxf5 | -143→-139 | 0.0 | best | 100 | -110→-125 | 1.3 | excellent | 86 |
| 31… gxf5 | -139→-40 | 8.8 | correct | 68 | -125→-16 | 9.8 | imprécision | 30 |
| 32. Qg2+ | -40→-82 | 3.8 | correct | 85 | -16→-71 | 5.0 | imprécision | 54 |
| 32… Qg7 | -82→-38 | 4.0 | correct | 85 | -71→-9 | 5.7 | imprécision | 50 |
| 33. Rxc8+ | -38→-35 | 0.0 | best | 100 | -9→-13 | 0.4 | meilleur | 100 |
| 33… Bxc8 | -35→-33 | 0.2 | best | 100 | -13→-6 | 0.6 | meilleur | 100 |
| 34. Ng3 | -33→-135 | 9.1 | correct | 67 | -6→-200 | 17.1 | erreur | 11 |
| 34… Bxd4 | -135→-148 | 0.0 | best | 100 | -200→-181 | 1.6 | meilleur | 100 |
| 35. Nxf5 | -148→-156 | 0.7 | best | 100 | -181→-245 | 5.1 | meilleur | 100 |
| 35… Bxe3+ | -156→-168 | 0.0 | correct | 100 | -245→-215 | 2.3 | bon | 76 |
| 36. Nxe3 | -168→-156 | 0.0 | best | 100 | -215→-255 | 3.1 | meilleur | 100 |
| 36… Qxg2+ | -156→-158 | 0.0 | best | 100 | -255→-250 | 0.4 | meilleur | 100 |
| 37. Kxg2 | -158→-136 | 0.0 | best | 100 | -250→-162 | 0.0 | meilleur | 100 |
| 37… Kg7 | -136→-119 | 1.5 | correct | 95 | -162→-58 | 9.2 | imprécision | 32 |
| 38. Kf2 | -119→-136 | 1.5 | correct | 95 | -58→-267 | 17.5 | erreur | 11 |
| 38… Kg6 | -136→-159 | 0.0 | correct | 100 | -267→-244 | 1.7 | excellent | 82 |
| 39. Ng4 | -159→-329 | 12.8 | inaccuracy | 57 | -244→-473 | 14.0 | erreur | 17 |
| 39… Bd7 | -329→405 | 58.7 | blunder | 6 | -473→535 | 72.8 | gaffe | 0 |
| 40. Ne5+ | 405→393 | 0.7 | best | 100 | 535→529 | 0.2 | meilleur | 100 |
