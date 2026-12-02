# Sprint 71 — audit : variante explosive jusqu'à la pointe (toutes les sortes d)

Date : 2026-12-02. Code lu sur `feat/sprint70-sortie-repertoire` (`dac4ad2`, sprint 70 non mergé).
Rien modifié. Entrées : `docs/amelioration/2026-11-25.md` (axe 1, dette 67-2),
`docs/amelioration/2026-12-02.md` (axe 3).

## 1. Chemin actuel de la variante d'une sorte d

1. `chess_coach/explosive.py` `_deepen` (`:258-309`) : pour le candidat explosif, réponse humaine
   la plus probable (Maia, Elo adverse) = `infos[0]`. Sa PV (réanalysée 0,6 s si trop courte) est
   coupée par `clear_advantage` (`chess_coach/analysis.py:476`) au **premier** demi-coup ≥ 2 où un
   critère statique est vrai (matériel +1, développement, activité, position écrasante).
   Résultat : `ExplosiveMove.trap_line_san` (sans le coup explosif), `trap_end_fen`, `evidence`.
2. Router, légende : `_variant_line` (`execution/routers/chess_router.py:563-588`), branche d :
   `moves = [explosive.san] + explosive.trap_line_san` → « Variante : … », puis « Piège : » si
   réponse piégeante, puis « Variante du meilleur coup : » (`p.pv_san`) ou, pour la d de sortie
   du répertoire (sprint 70), les suites comparées + pointe du **meilleur coup**.
3. Miniature : `_critical_mini` (`chess_router.py:1007-1016`), « Coup explosif » = même suite.
4. Faits LLM : `_explosive_lines` (`chess_router.py:878-914`) : « variante : … (critère) »,
   « faits », « fin de variante » (`trap_end_fen`, `trap_end_win`), pièces attaquées.
5. Pointe : `assign_defenses` (`analysis.py:872`) ne regarde que `best_line_san` (suite du
   **meilleur coup**). Le coup explosif n'a jamais de pointe.

Autres lecteurs de `trap_line_san` : `chess_coach/live.py:70` (échiquier, analyse live), hors sujet.

## 2. Cas réels rejoués (VM, palace en lecture seule, script scratchpad `measure71.py`)

`analyze` sur la fiche, `past_games` = les autres fiches. Puis, hors code de prod :
`forcing_line(engine, fen_before, [explosif] + ligne de la réponse humaine la plus probable)`
(`analysis.py:749`, celle des sortes a/b), et `point_of` / `king_hunt_of` sur le résultat.

### 2.1 putrapansi, 2026-11-25 (Göring, Nico blancs), dette 67-2

Position 2, coup 12, explosif 12.Bb5!? (réponse la plus probable 12...axb5, 67 % [Maia]) :

| | Suite |
|---|---|
| Légende actuelle | 12.Bb5 axb5 13.Qxa8 (arrêt : critère « material ») |
| Suite forcée | 12.Bb5 axb5 13.Qxa8 Qxa8 14.Nxc7+ Kd8 15.Nxa8 Nf6 16.Nb6 Nxe4 |
| `point_of` | gain = 15.Nxa8 (gagne Qa8), prep = 14.Nxc7+ |

C'est exactement la ligne de Nico (« après dame prend tour et dame prend dame cavalier c7
fourchette roi dame »). Phrase actuelle de `_point_text` : « 14.Nxc7+ prépare 15.Nxa8, qui gagne
Qa8. » Le mot « fourchette » n'est pas écrit (reste de 68-4).

Positions 1, 3 et 4 de la même partie : la suite forcée n'ajoute rien, ou s'arrête **avant** la
variante actuelle (position 1 : forcée = 11.Bb5 Nf6, actuelle = 11.Bb5 Nf6 12.Re1 Qd8) →
la règle doit être « prolonger, jamais raccourcir ».

### 2.2 tonnax_28, 2026-11-26 (Sicilienne, Nico noirs)

Les fiches ne sont plus celles du 26/11 (le sprint 70 ajoute une sorte r au coup 4) : 17...b4!?
n'est plus retenu. Position 3, coup 19, explosif 19...Bd8!? :

| | Suite |
|---|---|
| Légende actuelle | 19...Bd8 20.Qxe6+ Qxe6 ; Piège : … 21.Rxe6 Rxf4 22.Rce1 Rxf3, 71 % |
| Suite forcée | 19...Bd8 20.Qxe6+ Qxe6 21.Rxe6 Rxf4 22.Rce1 Rxf3 23.gxf3 Kf7 |
| `point_of` / chasse | aucun (bilan matériel égal à la fin) |

La prolongation rejoint la ligne « Piège : » déjà affichée. Pas de pointe, et pas de ligne
« Pointe : » inventée.

## 3. Coût

Une `forcing_line` par fiche d (≤ 4 par partie), ≤ 10 demi-coups, réanalyse 0,15 s seulement
quand la PV est épuisée. Dans le même `run_on_engines` que les sortes a/b. Surcoût ≈ ≤ 4 × 1,5 s
[borne, non mesurée], en parallèle.

## 4. Règles d'architecture

Calcul pur dans `chess_coach` (moteur + plateau), affichage dans le router. Aucune lecture ni
écriture mémoire nouvelle. `minis_json` garde sa forme (une suite plus longue dans « Coup
explosif »). Palace prod non touché : calibrage faible.

## 5. Ce que le run live doit démontrer

Sur une vraie partie avec une fiche explosive dont la suite continue en coups forcés :
« Variante : » plus longue que la coupure « avantage clair », une ligne « Pointe : » quand la
suite gagne du matériel ou chasse le roi, et une miniature « Coup explosif » qui se rejoue en
entier. Cas de référence VM : putrapansi (§2.1), PGN rejouable depuis la fiche
`chess_game_6023dc723255ce10`.
