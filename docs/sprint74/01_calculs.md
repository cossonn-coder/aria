# Sprint 74 — tronçon 01 : module de calcul des statistiques joueur

## Objectif

Un module pur `chess_coach/player_stats.py` qui calcule, à partir des fiches `chess_game`
(dicts de métadonnées rendus par `bridge.load_chess_games()`), toutes les statistiques
« vous / pairs » du sprint. **Pairs = les adversaires de Nico dans les mêmes parties.**
Rien n'est stocké : tout se recalcule à chaque appel (comme `player_model.build_profile`).
Aucun affichage dans ce tronçon (tronçons 02 et 03).

Lire avant : `CLAUDE.md`, `docs/sprint74/00_etat.md`, `docs/sprint74/audit_stats_joueur.md`.

## Données d'entrée (vérifiées au code)

Fiche = dict avec `nico_color` (white/black), `outcome` (win/draw/loss/autre), `opening_group`,
`opening`, `accuracy` (précision de partie de Nico, toujours présente), `accuracy_opponent`
(absente sur ~150 anciennes fiches), `plies_json` (JSON). Chaque ply de `plies_json` :
`ply, move_number, color, uci, win_before, win_after, loss, quality, phase, motifs` (`motifs`
présent sur les coups de Nico seulement, absent des fiches les plus anciennes ; jamais sur les coups
adverses). `win_before` est du point de vue du camp qui joue le coup. Partie rejouable depuis la
position initiale avec `chess.Board().push_uci(...)` (les fiches dont un `uci` ne se rejoue pas
— position de départ imposée — sont ignorées pour ce qui demande le plateau).

À réutiliser, ne pas recopier :
- `chess_coach.summary._accuracy(loss)` : précision d'un coup (formule Lichess). Perte effective
  = 0 si `quality == "best"`, sinon `loss` (même règle que `summary._effective_loss`).
- `chess_coach.summary._game_accuracy(plies, color)` : précision de partie ; prend des objets à
  attributs (`color, win_before, win_after, quality, loss`) → lui passer des
  `types.SimpleNamespace(**ply)`. Sert à recalculer la précision adverse quand
  `accuracy_opponent` manque.
- `chess_coach.summary._GRADE_LOSSES` : barème de la note (icône) du sprint 73 ; note d'une
  moyenne = `next((q for loss, q in _GRADE_LOSSES if mean >= _accuracy(loss)), "blunder")`
  (copie exacte de `axis_grades`) — en faire une petite fonction `grade(mean)` dans le module.
- `chess_coach.player_model.game_opening_group(game)` : clé d'ouverture (groupe).
- `chess_coach.openings._table()` : dict position EPD → (eco, nom), en cache.
- `chess_coach.player_model.LABELS` et `MATE_LABELS` : noms français des motifs et des mats.

## Ce qu'il faut calculer

Chaque valeur est rendue avec son **effectif** (parties ou coups). Moyenne sur liste vide → None.

1. **Par ouverture** : clé (groupe, couleur de Nico), fiches à ouverture connue (`opening` non
   vide). Pour chaque clé : nombre de parties ; V/N/D (issue connue seulement) ; précision de
   partie moyenne de Nico ; précision de partie moyenne de l'adversaire (fiche ou recalcul) ;
   précision moyenne par coup de Nico et de l'adversaire en ouverture, milieu, finale (champ
   `phase` des plies) ; erreurs moyennes de Nico dans l'ouverture par partie (plies de Nico,
   `phase == "opening"`, `quality` ∈ inaccuracy/mistake/blunder) ; coups théoriques moyens par
   partie = nombre de coups de Nico joués tant que la position après chaque demi-coup est dans
   `_table()` (on s'arrête à la première position hors table). Plus la précision de partie
   moyenne de Nico toutes ouvertures confondues (référence « ta moyenne »).
2. **Par phase** (opening, middlegame, endgame) : précision moyenne par coup, Nico et adversaire.
3. **Par structure**, coups après le coup 10 (`move_number > 10`), position AVANT le coup, du point
   de vue du camp qui joue (« mon » = camp au trait) :
   - colonne ouverte = aucun pion (des deux camps) dessus ;
   - **ouverte** : chaque camp a moins de 8 pions (au moins un échange) ET au moins une colonne
     ouverte ;
   - **semi-ouverte** : sinon, s'il existe une colonne sans pion du camp au trait mais avec un pion
     adverse ;
   - **fermée** : tout le reste.
   Précision moyenne par coup, Nico et adversaire (chacun de son point de vue).
4. **Tactique** : référence = liste exhaustive des thèmes tactiques Lichess, dans cet ordre :
   les 20 motifs de `player_model.LABELS` qui viennent du tagueur (fork, pin, skewer,
   discoveredAttack, doubleCheck, sacrifice, trappedPiece, advancedPawn, attackingF2F7,
   capturingDefender, exposedKing, attraction, clearance, collinearMove, deflection, interference,
   intermezzo, xRayAttack, hangingPiece → libellé « Pièce en prise »), chaque mat nommé de
   `MATE_LABELS` (« mate » = « mat (autre) »), puis les thèmes **non suivis** par le tagueur :
   promotion « Promotion », underPromotion « Sous-promotion », enPassant « Prise en passant »,
   castling « Roque », quietMove « Coup tranquille », defensiveMove « Coup défensif »,
   kingsideAttack « Attaque côté roi », queensideAttack « Attaque côté dame », zugzwang
   « Zugzwang ». Pour chaque thème suivi : coups de Nico dont `motifs` contient la clé ;
   **trouvée** = perte < 10 ; taux trouvé et précision moyenne, avec effectif. Les thèmes non suivis
   sont rendus avec un marqueur explicite (ex. `tracked=False`). Pas de pairs (pas de motifs sur
   les coups adverses) : valeur pairs None.
5. **Finales** (parties à issue connue ayant au moins un ply `phase == "endgame"`) :
   - A. situation à l'entrée en finale = % de gain de Nico au premier ply de finale (`win_before`
     si c'est son coup, sinon `100 − win_before`) : **meilleure ≥ 65**, **moins bonne ≤ 35**, égale
     sinon ; % de victoires de Nico par situation [n parties]. Pairs : même calcul du point de vue
     de l'adversaire (situation et issue inversées) — c'est le miroir, assumé (00_etat).
   - B. thème de chaque coup de finale, d'après la position AVANT le coup : dame si une dame est
     sur l'échiquier ; tour et pion si tours mais ni cavalier ni fou ; roi et pion s'il ne reste
     que rois et pions ; autres sinon. Précision moyenne par coup par thème + précision générale en
     finale, Nico et adversaire [n coups].
6. **Note** : `grade(mean)` appliqué à une précision moyenne (clé de catégorie best … blunder).

Forme de l'API libre (fonctions ou dataclasses), mais une fonction par bloc, toutes acceptant la
liste de fiches déjà filtrée (période, cadence, couleur, ouverture : filtrage fait par l'appelant).

Ordre de grandeur attendu sur le palace [démonstration du 2026-12-03, 00_etat] : précision
générale en finale ≈ 90 % Nico [5 042 coups] ; structure ouverte ≈ 10 500 coups de Nico.

## Tests (`tests/chess_coach/test_player_stats.py`)

Fixture : 3-4 fiches construites à la main (plies_json court, coups légaux depuis la position
initiale ; pour la finale, une partie courte suffit si les plies portent `phase: "endgame"` — le
plateau n'est rejoué que pour structure et thème). Cas nominaux :
- agrégat par ouverture : V/N/D, effectif, précision moyenne Nico ; précision adverse recalculée
  quand `accuracy_opponent` manque ;
- situation de finale (seuils 65 / 35) et miroir des pairs ;
- tactique : un thème suivi compté, un thème non suivi présent et marqué ;
- liste vide → None, sans exception.

## Hors-scope (ne pas faire)

- Aucun affichage, aucune commande, aucun changement de `meta_commands` / `telegram_interface`.
- Aucune écriture mémoire ; ne pas modifier `summary.py`, `analysis.py`, `motifs.py`, `player_model.py`.
- Pas de seuil d'effectif ici (c'est de l'affichage, tronçon 03).
- Pas de regroupement d'ouvertures, pas de motifs adverses (sprint 75).

## Critère de fin

`pytest tests/ -q` vert ; le module n'importe ni `memory`, ni `execution`, ni `interfaces`.
