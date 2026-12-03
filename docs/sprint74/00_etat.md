# Sprint 74 — état du sprint

**Phase** : **clos** le 2026-12-03 (runs live 04 et 06 validés par Nico, tag `sprint-74`). Ouvert le 2026-12-03 par `/conception refonte des
statistiques joueur`.
**Sujet** : statistiques joueur par ouverture × phase × situation/thème de finale, comparées
aux pairs ; nouvelle commande `/precision` ; refonte de `/ouvertures`.
**Branche** : `feat/sprint74-stats-joueur`, créée depuis `feat/sprint73-precision-telegram` (`d020a5c`) :
le sprint 73 n'est pas clos (run live ⏳), son merge dans `main` précède ou accompagne celui du 74.

## Audit

`docs/sprint74/audit_stats_joueur.md`. Constats clés :
- tout est déjà dans les fiches `chess_game` (725) : calcul à la lecture, aucun stockage ;
- aucune donnée « Pairs » dans ARIA ; le gabarit vient probablement de chess.com Insights
  (méthode de précision différente) ;
- `/précision` impossible dans Telegram → `/precision` ;
- `/ouvertures` affiche la plus jouée en bas (choix sprint 64), le brief demande l'inverse.

## Décisions arrêtées

- 2026-12-03 (Nico) : périmètre du sprint 74 = finales, ouvertures, tactiques trouvées, structure
  ouvert / semi-ouvert / fermé, `/precision`. Tactiques autorisées et sous-catégories de stratégie
  → sprint 75 ; la liste des reports n'est pas exhaustive.
- ~~Filtre répertoire~~ annulé le même jour par Nico : **toutes les ouvertures restent listées**
  (voir ce qu'il connaît bien et ce qui demande du travail). Regroupement d'ouvertures voisines
  souhaité (Portsmouth + Delayed Wing = gambit de l'aile sur Sicilienne ; Philidor → souvent
  Bird gambit ou ligne de la partie de l'Opéra après Bg4) : calendrier à trancher (lot 3).
- 2026-12-03 (Nico, « je te fais confiance ») : calcul à la lecture depuis les fiches, aucune
  écriture palace ; clé = groupe d'ouverture ; phases actuelles (`analysis._phase`).
- Pairs : Nico entend « adversaires du même Elo » et cite Maia. Mesure palace : écart d'Elo
  Nico − adversaire médian 35, 90e centile 111 [n=721 parties]. **Pairs = adversaires de Nico**
  (Nico, lot 2 : « plus simple, stats utilisables »). Maia écarté pour ce sprint.
- 2026-12-03 (Nico, lot 2) : situation de finale meilleure ≥ 65 % de gain, moins bonne ≤ 35 % ;
  seuil d'effectif 5 parties (masquage dans `/precision` avec compteur) ; `/ouvertures` garde la
  plus jouée en bas ; Note = icône de coup du sprint 73 (🔵 → ⚫) sur la précision.
- 2026-12-03 (Nico) : `/ouvertures` affiche pour chaque ouverture sa précision moyenne, comparée
  à la précision moyenne de Nico toutes ouvertures confondues (savoir ce qu'il connaît bien).
- 2026-12-03 (Nico, lot 3) : format `/ouvertures` (2 lignes par ouverture) et syntaxe `/precision`
  validés. Ajouter la cadence **longue** aux filtres (en plus de rapide, blitz).
- 2026-12-03 (Nico) : définitions de structure (point de vue du camp qui joue) — ouverte : au
  moins un échange de pions et des colonnes / diagonales sans pion ; semi-ouverte : colonne où mon
  pion a disparu mais où le pion adverse est encore là (tension, poussées possibles) ; fermée :
  aucune colonne ouverte, pions difficiles à avancer. Traduction calculable : lot 4.
- 2026-12-03 (Nico) : axe tactique = **liste exhaustive des thèmes tactiques Lichess** comme
  référence. Le tagueur (`motifs.py`, portage de lichess-puzzler `cook.py`) en produit 20 + mats ;
  absents : promotion, sous-promotion, prise en passant, roque, coup tranquille, coup défensif,
  attaque à l'aile roi / dame, zugzwang (demande un moteur).
- 2026-12-03 (Nico, lot 4.1) : la cadence d'une partie se corrige par `/issue <adversaire> longue`
  (comme l'issue, sprint 56). Proposition Claude : mots rapide / blitz / longue acceptés, champ
  `cadence` posé sur la fiche la plus récente contre l'adversaire par une nouvelle fonction de
  `memory/writer.py` (fusion de métadonnées, comme `update_chess_game_result`) ; le filtre de
  cadence lit `cadence` avant `time_control`. Longue = base + 40 × incrément ≥ 1500 s.
- 2026-12-03 (Nico, « ok » au lot 4) : structure = variante B (ouverte : échange de pions + une
  colonne sans pion ; semi-ouverte : colonne sans mon pion mais avec un pion adverse ; fermée : le
  reste, « non classée » fusionnée) ; diagonales écartées (classent ~94 % des coups en ouverte).
  Tactique : liste Lichess exhaustive, thèmes non détectés affichés « non suivi ».
  Sprint 75 : extension du tagueur, motifs adverses, regroupement d'ouvertures.

- 2026-12-03 (Nico, après le run live 04) : run live 04 ✅ (5 critères, aucune Traceback).
  Nouvelle demande : option « pire » sur `/ouvertures`, `/parties`, `/precision` (voir ses plus
  grandes faiblesses), **à faire maintenant en tronçon 05 du sprint 74** (avant clôture). Pour
  `/ouvertures pire` : « les 3 » critères (% de victoires, précision vs ta moyenne, écart vs adv.).

- 2026-12-03 (Nico, lot 5) : `/ouvertures pire` = 3 sections de 5 (% de victoires, précision vs
  ta moyenne, écart vs adv.), ouvertures ≥ 5 parties, pire en bas de chaque bloc. `/precision pire`
  sans axe = 10 lignes à l'écart vs adv. le plus négatif, tous axes (ouvertures, phases,
  structures, thèmes de finale), ≥ 5 ; avec axe = cet axe trié du pire au meilleur ; tactique triée
  par % trouvée. `/parties pire` = 10 parties les moins précises, période par défaut « tout », liens.

- 2026-12-03 (Nico) : `/parties pire <ouverture>` doit marcher (« /parties pire dutch ») ; ensuite
  clôture. Proposition Claude retenue : `/ouvertures pire <nom>` = `/parties pire <nom>`.
  Kickoff 05 figé sur cet accord.

## Questions ouvertes

Aucune.


Aucune (lots 1 à 4 tranchés le 2026-12-03).

## Tronçons

| # | Tronçon | Kickoff | État |
|---|---|---|---|
| 01 | Module de calcul `chess_coach/player_stats.py` | `01_calculs.md` | ✅ |
| 02 | `/ouvertures` avec précision + cadence longue via `/issue` | `02_ouvertures_cadence.md` | ✅ |
| 03 | Commande `/precision` + section `CLAUDE.md` | `03_precision.md` | ✅ |
| 04 | Run live (Nico) | `04_run_live.txt` | ✅ 2026-12-03 |
| 05 | Option « pire » (`/ouvertures`, `/parties`, `/precision`) | `05_pire.md` | ✅ |
| 06 | Run live « pire » (Nico) | `06_run_live.txt` | ✅ 2026-12-03 |

## Dettes

Ouvertes par le sprint (sprint 75, liste non exhaustive selon Nico) :
- 74-1 Tactiques autorisées : motifs sur les coups adverses (PV longue non stockée) ; pairs des
  tactiques trouvées.
- 74-2 Thèmes Lichess non détectés par le tagueur (promotion, sous-promotion, prise en passant,
  roque, coup tranquille, coup défensif, attaque côté roi / dame, zugzwang) ; anciennes fiches
  seulement par réanalyse.
- 74-3 Regroupement d'ouvertures voisines (Portsmouth + Delayed Wing = gambit de l'aile ;
  Philidor découpée selon la ligne de Nico : Bird gambit / partie de l'Opéra) — reprend 61-9.
- 74-4 Sous-catégories de stratégie (espace, structure de pions, pièces actives, attaque, défense) :
  aucune définition dans ARIA.
- 74-5 Pair simulé par Maia (précision attendue à l'Elo de Nico) : écarté pour ce sprint.
- 74-7 Découpe des longs messages Telegram en plein mot (`/ouvertures` : « 0,43 e » / « rreur »).
- 74-8 Effectifs différents entre `/ouvertures` (issue connue) et `/precision ouverture` (toutes
  fiches) : von Hennig 23 vs 24, Göring 92 vs 93 (run live 04).
- 74-9 `/ouvertures <filtre>` : « vs ta moyenne » calculé sur les seules fiches filtrées
  (« +0,0 » avec une seule ouverture).
- 74-10 `/precision tactique` : colonne « adv. — » sur toutes les lignes ; casse « mat du couloir ».
- 74-6 `level._cadence` (rang de précision du coach) garde ses propres seuils, sans « longue ».

## Démonstration (2026-12-03, Nico demande si les parties d'ARIA suffisent)

Onglet finales recalculé en lecture seule depuis le palace (script jetable, pairs = adversaires,
seuils de situation 65/35, thème = matériel avant chaque coup de finale) :
- A. victoire par situation : meilleure vous 68,1 % [n=116] · pairs 84,8 % [n=79] ; moins bonne
  11,4 % [n=79] · 26,7 % [n=116] ; égale 39,1 % [n=87] · 54,0 % [n=87].
- B. précision par thème [moyenne par coup] : dame 96,7 % [175 coups] · 97,4 % ; tour et pion
  87,7 % [515] · 90,0 % ; roi et pion 92,9 % [238] · 95,1 % ; autres 90,0 % [4 114] · 90,1 % ;
  générale 90,1 % [5 042] · 90,6 %.
- Limite : avec pairs = adversaires, le bloc A des pairs est le miroir des parties de Nico.

## §REPRISE

Tronçon 01 fait : `chess_coach/player_stats.py` (API : `opening_stats`, `phase_stats`,
`structure_stats`, `tactic_stats`, `endgame_stats`, `grade` ; valeurs = `Mean(value, n)`,
côtés `"you"` / `"peers"`). Contrôle lecture seule sur le palace [728 fiches] : finale générale
90,2 % Nico [5 083 coups], structure ouverte 10 558 coups de Nico, conformes à la démonstration.
Calcul de tous les blocs ≈ 14 s [une mesure, table d'ouvertures chargée au premier appel],
surtout le rejeu des parties : à garder en tête pour l'affichage (02, 03).
Tronçon 02 fait : `/ouvertures` affiche sous chaque bilan la ligne 🎯 (`_precision_line`,
`interfaces/meta_commands.py`), précision calculée sur les fiches à issue connue (même effectif
que le bilan) ; `openings_text` passe en `asyncio.to_thread` dans le handler, ≈ 5 à 6,5 s
[deux mesures, 728 fiches]. Cadence longue (≥ 1 500 s), champ `cadence` prioritaire dans
`filter_cadence`, `/issue <adversaire> rapide|blitz|longue` → `memory.writer.update_chess_game_cadence`.
Tronçon 03 fait : `/precision` (`parse_precision_args`, `precision_text` dans
`interfaces/meta_commands.py`, `_cmd_precision` dans `telegram_interface.py`, calcul en
`asyncio.to_thread`). Mesure lecture seule [729 fiches, une mesure par axe] : ouverture 11,2 s
(table d'ouvertures chargée au premier appel), structure 4,3 s, finale 1,7 s, phase 1,3 s,
tactique 0,4 s. L'axe ouverture compte aussi les fiches à issue inconnue (l'axe finale les ignore,
comme `endgame_stats`). Section « Statistiques d'échecs » ajoutée à `CLAUDE.md`.
Run live 04 ✅ (2026-12-03).
Tronçon 05 fait : `parse_period_args` rend un 5e élément `pire`, `parse_precision_args` un 6e
(axe None = `/precision pire` sans axe). Nouveaux `worst_openings_text`, `worst_games_text`,
`_worst_rows_text`, `_match_group` (correspondance d'ouverture partagée) dans
`interfaces/meta_commands.py` ; `precision_text(..., worst=)` ; handlers `_cmd_parties`,
`_cmd_ouvertures`, `_cmd_precision`. Mesure lecture seule [732 fiches, deux mesures] :
`/precision pire` 13,1 s puis 11,3 s ; `/ouvertures pire` 4,9 s [une mesure] ; `/parties pire dutch`
< 0,1 s. Choix non tranchés par le kickoff : ligne sans pairs (écart inconnu) placée en tête
du tri par écart ; bloc « Écart vs adversaires » omis si aucune ouverture n'a de précision
adverse ; en-tête « 📉 N parties les moins précises : » sur `/parties pire` ; `/help` inchangé.
Suite : run live 06 par Nico, puis clôture (sprints 73 et 74, accord de Nico).

Clôture (2026-12-03) : run live 06 ✅ (6 commandes conformes, aucune Traceback). Sprint 73 fermé
dans le même merge (sa légende validée sur la partie Fortgamer7 du 2026-12-03). Suite :
`docs/sprint75/00_etat.md`.
