# Sprint 70 — audit : meilleur coup à la sortie du répertoire

Date : 2026-11-27. Code lu sur `main` = tag `sprint-69` (`1c14dcf`). Rien modifié.
Entrée : `docs/sprint69/03_retour_run_live.md` (pistes A et B).

## 1. Cas réel (partie du run live, fiche `chess_game_d1e2d95dc66f7830`)

`1.e4 e5 2.Nf3 d6 3.d4 exd4 4.c3 dxc3 5.Bc4 h6 6.O-O cxb2 …` (Nico blancs, Philidor, Bird Gambit).
Ply 10 (6.O-O) lu dans `plies_json` de la fiche :

| Champ | Valeur |
|---|---|
| `best_san` | `Bxf7+` (le moteur de l'analyse de partie le trouve bien) |
| `win_before` / `loss` | 65,0 % / 8,3 pts (< 10 : pas une erreur a/b) |
| `second_gap` | 2,5 pts (à 0,15 s, Bxf7+ à peine devant le 2e coup) |
| fiche retenue | sorte d, explosif 6.Nxc3!? |

Légende envoyée :
```
Position 1 — coup 6 (blancs) : joué ⚪ 6.O-O, explosif 🟠 6.Nxc3!? (meilleur 🟢 6.Bxf7+)
Variante : 6.Nxc3 prend pion c3 ; 6...Nf6.
Variante du meilleur coup : 6.Bxf7+ prend pion f7, échec ; 6...Kxf7 reprend.
Plan : prends le pion c3 avec Nxc3 …   ← texte LLM, centré sur l'explosif
```

Correction du retour de run live : le diagnostic 1 disait « à 0,3 s Stockfish donne 6.Qb3 premier ».
L'analyse de partie (`analyze_game`, moteurs stables à nœuds fixes, 0,15 s) donne bien `Bxf7+`,
de façon reproductible (3 runs identiques). Le meilleur coup du bilan est donc fiable sur ce cas ;
seule la PV est courte : `pv_san = ['Bxf7+', 'Kxf7']`, `pv_uci` de 2 demi-coups.

## 2. Mesure : la suite forcée existante retrouve la ligne de Nico

Script scratchpad (lecture seule) : `analyze_game` sur la partie, puis
`forcing_line(engine, p.fen_before, p.pv_uci)` (`chess_coach/analysis.py:717`), déjà utilisé pour
les sortes a/b via `assign_forcing_lines` (`analysis.py:761`).

```
0 Bxf7+ 65.0 8.3 ['Bxf7+', 'Kxf7'] 2
  forcing: ['Bxf7+', 'Kxf7', 'Ne5+', 'Kf6', 'Qf3+', 'Kxe5', 'Qf7', 'Nf6', 'f4+', 'Kd4']
  point: None
(runs 1 et 2 identiques)
```

`forcing_line` relance le moteur quand la PV est épuisée (`_FORCING_TIME` 0,15 s, ≤ `_FORCING_MAX`
10 demi-coups) : on obtient exactement la ligne attendue par Nico (6.Bxf7+ Kxf7 7.Ne5+ Kf6
8.Qf3+ Kxe5 9.Qf7 Nf6 10.f4+ Kd4). Aucun nouveau calcul moteur à inventer : il suffit d'appeler
la machinerie a/b sur la position de sortie. Coût : une suite forcée ≈ ≤ 10 × 0,15 s [borne,
non mesuré] par position.

## 3. La pointe : `point_of` ne reconnaît pas une chasse au roi (dette 68-4)

`chess_coach/combination.py:29` `point_of` (code intégral lu, 76 lignes) :
- renvoie `None` si le solde matériel final de la ligne n'est pas meilleur qu'au départ
  (`balances[-1] <= initial`) ;
- sinon cherche la prise qui fixe le gain, le coup préparatoire (2 demi-coups avant), un clouage
  absolu éventuel, le roi amené, le défenseur éliminé.

Ici la ligne sacrifie fou et cavalier pour deux pions : solde final négatif → `None`. Le
mécanisme (roi tiré de e8 jusqu'en e5/d4 par trois échecs) est hors du concept actuel de pointe :
c'est exactement la dette 68-4 (« pointe qui mate, qui ne prend rien tout de suite »).

Conséquence : avec le seul code existant, la fiche montrerait la ligne prolongée (« Meilleur
coup : … ») mais aucune ligne « Pointe : ». Pour la phrase « le roi noir est ramené au centre »,
il faut un détecteur nouveau dans `combination.py` (fonction pure, sans moteur).

Faits disponibles sans moteur sur la ligne : échecs de Nico (6.Bxf7+, 7.Ne5+, 8.Qf3+, 10.f4+),
coups du roi adverse (Kxf7, Kf6, Kxe5, Kd4), case de départ/arrivée du roi (e8 → d4), pièces
sacrifiées (solde matériel), pièces prises par le roi (fou f7, cavalier e5).

## 4. Chemins de code concernés

### 4.1 Ligne 📚 (piste A)

`execution/routers/chess_router.py:676` `_repertoire_lines(rep, nico_color)` : construit
« 📚 Répertoire suivi jusqu'à … ; tu en sors au coup N : X au lieu de Y (joué K fois) ». Le
meilleur coup est déjà dans `rep.exit.best_san` (`RepertoireFacts.exit` est un `PlyAnalysis`,
`analysis.py:160`). Seul caller : `_moves_line` (`chess_router.py:725`). Changement local, une
ligne.

Sortie par l'adversaire : `rep.exit` est le coup adverse ; le coup de Nico suivant est
`plies[rep.exit.ply + 1]`, pas dans `RepertoireFacts` aujourd'hui.

### 4.2 Fiche de la position de sortie (piste B)

`analyze` (`analysis.py:875`) séquence : `first_shown_move` → `find_explosive` →
`select_critical` → `assign_forcing_lines` (sortes a/b seulement) → `assign_human_lines` →
`assign_defenses` (sortes a/b seulement, appelle `point_of`) ; `repertoire_facts` est calculé en
dernier, dans le `return`.

- `select_critical` (`analysis.py:630`) : budget 4, priorités mats → pire erreur → b → d sûr → a
  → d pari → e → c. Aucune notion de sortie de répertoire. La sortie peut ne pas avoir de fiche
  (coup juste à < 10 pts, pas d'explosif, pas de coup unique).
- `first_shown_move` (`analysis.py:534`) ≈ coup de sortie quand Nico sort lui-même (ici
  `first_move=6`) : la position de sortie est éligible.
- Router, quand `critical.best_line_san` est rempli :
  - `_variant_line` (`chess_router.py:538`) : renvoie les suites comparées + « Pointe : » et
    **s'arrête là** : pour une sorte d, la variante de l'explosif et la ligne « Piège : »
    disparaîtraient. Il faut une branche d qui garde l'explosif et remplace seulement
    « Variante du meilleur coup : » (`p.pv_san` court) par la suite prolongée.
  - `_critical_mini` (`chess_router.py:958`) : même ordre de tests → la miniature d perdrait
    « Coup explosif » / « Piège ». Même correction.
  - `_build_enriched` (`chess_router.py:1604`) : donne au LLM les faits de la suite du meilleur
    coup et la pointe dès que `best_line_san` est rempli, quelle que soit la sorte ; la sorte d
    ajoute ensuite `_explosive_lines`. Pas de branche à toucher.
  - `_caption` (`chess_router.py:906`) : branche par sorte ; la branche par défaut (a/b) écrit
    « joué X, meilleur Y, évaluation : … » et conviendrait à une fiche de sortie neuve.
  - `_line_end` (`chess_router.py:470`) : fin de suite = matériel + `p.win_before` (65 % ici,
    éval à 0,15 s de la racine, alors que Stockfish 3 s dit +2,06). Imprécis, hors sujet.
- Flèches (`chess_router.py:1415`) : `best_line_uci=critical.ply.pv_uci[:3]`, PV courte → une
  seule flèche bleue pour Bxf7+ ; acceptable.

## 5. Règles d'architecture

Aucune écriture ni lecture mémoire nouvelle : tout se calcule dans `chess_coach` sur la partie
courante et les `past_games` déjà passés à `analyze`. Router : toujours `{"text", "images"}`.
Palace prod non touché (calibrage faible). `minis_json` garde sa forme.

## 6. Ce que le run live devra démontrer

Sur une vraie partie où Nico sort du répertoire avec un coup moins bon que le meilleur :
- ligne 📚 terminée par « ; meilleur <coup> » ;
- une fiche « Position N — coup <sortie> » dont la légende contient « Meilleur coup : » avec la
  suite prolongée au-delà de la PV courte, et une ligne « Pointe : » quand la ligne chasse le roi
  ou gagne du matériel ;
- miniature rejouable de la suite dans l'échiquier ;
- journalctl : `chess_analysis OK … critical=[…]` contient la position de sortie, aucun Traceback.

Cette partie-ci (6.O-O) sert de cas de test reproductible (PGN dans §1) : vérifiable sur VM sans
attendre une nouvelle partie.
