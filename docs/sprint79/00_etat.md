# Sprint 79 — parties perdues au temps

**Phase** : B figée — prête pour `/sprint-auto sprint 79`.
**Branche** : `feat/sprint79-perdu-au-temps`.

## Carte des tronçons
| # | Tronçon | État |
|---|---|---|
| 01 | `01_bilan_et_liste.md` : 🏁 « Défaite au temps », `/parties temps` (liste + bilan) | ✅ |
| 02 | `02_coups_lents.md` : `clock.slow_moves`, bloc ⏱️ sous la liste | ✅ |
| 04 | `04_partie_sans_coup.md` : partie sans aucun coup refusée à l'import (avant le run live) | ✅ |
| 03 | `03_run_live.txt` : run live (Nico) | ⏳ |

## Sujet (Nico, 2026-12-10)
`[Termination "X won on time"]` (X = nom de l'adversaire) fréquent en blitz ; sélectionner les parties perdues
au temps : ouvertures, position à la chute, précision, avantage → quel genre de coups trouver plus vite.

## Constats d'audit
- Détection déjà en place (`clock.lost_on_time`, sprint 51), `termination` stocké dans la fiche.
- Non visible dans le bilan sans `%clk` (ligne 🏁 = « Défaite ») ; aucun filtre de sélection.
- 35 parties perdues au temps en base, dont 17 avec horloges [lecture prod 2026-12-10].

## Décisions arrêtées (Nico, 2026-12-10)
- 🏁 : « Défaite au temps (1-0) » quand `lost_on_time` ; autres issues inchangées.
- Sélection : mot `temps` n'importe où dans `/parties` (période « tout » par défaut, combinable période/cadence) :
  une ligne par partie cliquable (ouverture (couleur), adversaire, nombre de coups, précision, avantage final en
  pions), puis bilan (nombre, ouvertures les plus touchées, perdues au temps en position gagnante).
- Coups lents : sous la liste, agrégat des coups de Nico ≥ 20 s sur les parties perdues au temps avec horloge
  (phase, un seul coup / plusieurs via `second_gap`, difficulté Maia, temps moyen, « un coup simple suffisait »).

- Position à la chute : % de gain de Nico après le dernier demi-coup, ≥ 80 gagnante, ≤ 20 perdante (seuil de la
  période gagnante, sprint 51).
- Avantage final affiché en pions, signe échiquéen (+ blancs, − noirs), comme `/precision cp`.
- Découpage 01 / 02 / run live, OK Nico pour figer (2026-12-10).

- Écart au 2e coup entre 5 et 15 : 4e libellé « très bon coup » (Nico, 2026-12-10), ajouté au bloc ⏱️.
- Partie sans aucun coup : non enregistrée (Nico, 2026-12-10) → tronçon 04, traité avant le run live.
- Run live 13:32 : la partie vide partait au LLM (`detect_pgn` exigeait `1.`) → `detect_pgn` accepte en-têtes + résultat seul (Nico, option A).
- Run live 13:33-13:35 : `/parties temps`, `/parties temps semaine blitz`, `/precision cp milieu` conformes (dette 78-2 soldée). Restent : étape 1, étape 5 à rejouer.

## Questions ouvertes
(aucune)

## §REPRISE
Tronçon 01 fait (726 tests verts) : `_outcome_line` dit « au temps », `parse_period_args` rend un 6-uplet (`time_loss`), `meta_commands.time_losses_text` (bilan en dernier, ligne vide où insérer le bloc ⏱️ du 02), branche `temps` de `_cmd_parties` avant `pire`. 
Tronçon 02 fait (728 tests verts) : `clock.slow_moves(games)` (clés absentes des fiches anciennes = None),
bloc ⏱️ de `time_losses_text` entre la liste et le bilan, encadré de lignes vides. Écart de comptage à arbitrer :
`second_gap` entre 5 et 15 n'est compté ni « un seul coup » ni « plusieurs » ni « inconnu » (kickoff suivi à la
lettre), la ligne ne somme donc pas au total (réglé ensuite par le 4e libellé « très bon coup »).
Tronçon 04 fait (730 tests verts) : `_empty_game(text)` dans `chess_router` (lignes = en-têtes `[…]` + résultat
seulement), testé avant le hash dans `execute` (texte « Partie sans aucun coup : rien à analyser, non enregistrée. »)
et par partie dans `_execute_many` (« Partie k — sans aucun coup, ignorée »). Écart au kickoff : `parse_pgn` rend
None sans coup, `_pgn_length` == 0 n'était donc jamais atteignable (la partie vide partait en « PGN illisible » + LLM).
Prochaine étape : run live par Nico (`03_run_live.txt`).

## Dettes ouvertes par le sprint 78

| # | Dette | Constat | Piste |
|---|---|---|---|
| 78-1 | Deux grilles de cadence | `level._cadence` (ligne de rang) ignore le champ `cadence` et dit « classique » ; filtres = `game_cadence` (« longue ») | Faire lire `cadence` par `level.category`, unifier les seuils |
| 78-2 | Révision pions non rejouée en live | Pions, signe échiquéen et moyennes par ouverture/couleur validés par tests seuls | Envoyer une partie et `/precision cp` |

Dettes 76-x et 77-x (76-5 et 77-3 = runs live incomplets) : `docs/sprint78/00_etat.md`.
Antérieures : `docs/sprint76/00_etat.md`, `docs/sprint75/00_etat.md`, `docs/sprint70/00_etat.md`.
Retours 👎 non traités : lancer `/amelioration`.
