# Sprint 74 — audit : statistiques joueur, précision par ouverture et phase

Audit du 2026-12-03, sur `feat/sprint73-precision-telegram` (`d020a5c`). Lecture du code
et du palace prod (lecture seule, via `MempalaceBridge.load_chess_games`).

## 1. Ce qui existe

### 1.1 Stockage : une fiche `chess_game` par partie

- Écriture : `memory/writer.py:141` `write_chess_game(text, game_hash, extra=summary, room=…)`,
  appelée une seule fois par `execution/routers/chess_router.py:1558`. Wing `aria_episodic`,
  room `chess_<ouverture>`, doc_id `chess_game_<hash>` (upsert).
- Métadonnées = `chess_coach/summary.py:222` `summarize()`. Champs utiles au sujet :

| Champ | Contenu | Présent [sur 725 fiches] |
|---|---|---|
| `date`, `timestamp` | date PGN (format `.` ou `-`), date d'analyse | date : 717 |
| `nico_color`, `outcome` | blancs/noirs ; win/draw/loss | 725 |
| `eco`, `opening`, `opening_group` | en-tête ECO ou détection Lichess ; nom ; groupe du catalogue (`chess_coach/openings.py`) | 725 |
| `time_control` | cadence (filtre rapide/blitz de `/parties`, `/ouvertures`) | — |
| `accuracy`, `accuracy_opponent` | précision de partie, algorithme Lichess (`_game_accuracy`) | 725 ; adversaire 571 |
| `accuracy_opening/middlegame/endgame` | moyenne simple de la précision par coup de Nico dans la phase | 725 / 636 / 284 |
| `plies_json` | par demi-coup, **les deux camps** : `ply, move_number, color, san, uci, win_before, win_after, loss, best_san, quality, phase, tags, clock, kind, difficulty, second_gap, motifs` | 725 |

- Pas de FEN dans `plies_json`, mais l'`uci` de chaque coup : la position se rejoue avec
  python-chess (partie depuis la position initiale ; les parties à en-tête FEN n'ont pas
  de détection d'ouverture).

### 1.2 Calcul de la précision (déjà documenté dans le code)

- Moteur : Stockfish, nœuds fixes (`FixedNodesEngine`, `analysis.py:326`), multipv 2,
  `time_per_position=0.15` converti en nœuds. 8 moteurs en parallèle.
- % de gain : `_win(cp)` (formule Lichess) ; `loss = max(0, win_before − win_after)`.
- Précision d'un coup : `summary._accuracy(loss)` = formule Lichess
  `103.1668·e^(−0.04354·loss) − 3.1669`, bornée [0, 100] ; perte ramenée à 0 sur le meilleur
  coup (`_effective_loss`).
- Précision de partie : `_game_accuracy`, algorithme Lichess `AccuracyPercent.scala`
  (moyenne pondérée par volatilité + moyenne harmonique).

### 1.3 Phases (fixées depuis le sprint 2x)

`analysis.py:272` `_phase(board, move_number)` :
- `opening` : coups 1 à 10 ;
- `endgame` : plus aucune dame, ou matériel ≤ 13 (cavalier/fou 3, tour 5, dame 9, deux camps,
  pions et rois exclus) ;
- `middlegame` : le reste.

Mêmes phases pour les notes par axe du sprint 73 (`summary.axis_grades`).

### 1.4 `/ouvertures` aujourd'hui

- Handler : `interfaces/telegram_interface.py:545` `_cmd_ouvertures` → `bridge.load_chess_games`,
  `meta_commands.parse_period_args` (requête, période, cadence), `filter_cadence`.
- Sans argument : `meta_commands.openings_text` (`:331`) → une ligne par (groupe, couleur) :
  `Göring Gambit (blancs) : 40 V, 5 N, 47 D — 43 % [92 parties]`, **la plus jouée en bas**
  (Telegram montre le bas du message ; choix Nico sprint 64), puis issues inconnues et
  performance Elo.
- Avec nom : `opening_report_text` (`:433`) → classement 🏆/📉 par précision, puis par couleur :
  coups moyens, Elo adverse, % de gain aux coups 10 et 20 par issue, 5 dernières, bilan,
  performance.
- Agrégat : `player_model.opening_stats` (V/N/D par (groupe, couleur)).
- `/parties details` montre déjà un classement par précision de partie.

### 1.5 Données réelles (palace prod, 2026-12-03, lecture seule)

- 725 fiches, du 2026-10-19 au 2026-12-03 [≈ 45 jours].
- 54 groupes d'ouvertures, 59 codes ECO distincts. Les plus joués : Sicilian Defense 100,
  Göring Gambit 92, Dutch Defense 79, Scandinavian 44, Portsmouth Gambit 38, Philidor 25,
  von Hennig 24, Ruy Lopez 20, Alapin Gambit 20, Scotch Game 19.
- 287 parties atteignent la finale [définition `_phase`].
  Situation à l'entrée en finale, % de gain de Nico au 1er demi-coup de finale
  [seuils d'essai 65 / 35, à arbitrer] : meilleure 116, égale 91, moins bonne 80.
  Thème de la position à l'entrée en finale [classement d'essai] : autres 251, tour 22,
  dame 14, roi et pions 0 — les finales de pions arrivent plus tard dans la finale, d'où
  l'idée de classer **chaque coup** par le matériel de sa position (voir §3).

## 2. Ce qui manque

| Besoin du brief | État |
|---|---|
| Précision par phase × ouverture | Données présentes (`plies_json`, `accuracy_<phase>`), aucun agrégat ni affichage |
| Situation de finale (meilleure / égale / moins bonne) | Absente ; calculable depuis `win_before` du 1er coup de finale |
| Thème de finale (dame, tour et pions, roi et pions, autres) | Absent ; calculable en rejouant les `uci` |
| % de victoire par situation de finale | Absent ; calculable (`outcome`) |
| Valeurs « Pairs » | **Aucune** dans ARIA. Voir §3.2 |
| `/precision` | Absente |
| `/ouvertures` avec précision | Absente (V/N/D seulement) |
| Effectifs | Déjà la convention ARIA (`[92 parties]`) |

## 3. Écarts entre le brief et le code

### 3.1 Aucun nouveau stockage n'est nécessaire

Le brief propose un modèle « partie + coups + étiquettes » à écrire. Tout est déjà dans la fiche :
couleur, issue, ECO, groupe, date, et pour chaque coup des deux camps la phase, la perte, le % de
gain et l'`uci`. Les agrégats se calculent à la lecture, comme `player_model.build_profile`
(« rien n'est stocké, le profil est recalculé »). Conséquences :
- aucune écriture palace, aucune migration, pas de question « historique » : les 725 fiches
  sont recalculées à chaque commande ;
- règle 1 (point d'écriture unique) et règle 2 (lecture par le bridge) respectées sans effort ;
- calibrage faible (palace prod non touché).

Coût de lecture : `load_chess_games` charge déjà toutes les fiches pour `/ouvertures`. Le
rejeu python-chess des 287 parties à finale reste de l'ordre de la seconde [non mesuré à part].

### 3.2 « Pairs » : le gabarit vient d'un autre outil

Le fichier `chess_stats_template - finales.csv` n'est pas sur la machine. Ses libellés
(« en meilleure position / moins bonne / égale », « finales de dame / tour et pion / roi et
pion / autres ») sont ceux de **chess.com Insights** [hypothèse, à confirmer par Nico]. Si
c'est bien ça :
- la précision chess.com (CAPS) n'est pas la précision ARIA (formule Lichess, Stockfish à
  nœuds fixes) : comparer un « Vous » ARIA à un « Pairs » chess.com mélange deux méthodes,
  ce que la règle §7 du brief interdit ;
- chess.com n'a pas d'API publique pour Insights : les « Pairs » seraient une saisie manuelle,
  globale (pas par ouverture), datée.

Alternative disponible sans nouvelle donnée : les **adversaires de Nico** dans ses propres
parties. Appariés par chess.com à un Elo voisin, ils sont des pairs ; leurs coups sont déjà
analysés par le même moteur et la même formule, par ouverture, par phase, avec effectif.

### 3.3 `/précision` n'est pas un nom de commande Telegram valide

Telegram n'accepte que `[a-z0-9_]{1,32}`. La commande sera `/precision`.

### 3.4 Tri de `/ouvertures`

Le brief demande « nombre de parties décroissant ». Le code actuel affiche la plus jouée
**en bas**, choix de Nico au sprint 64 (Telegram montre le bas du message). À confirmer.

### 3.5 Taille des messages

54 groupes × 2 couleurs × plusieurs colonnes dépassent 4 096 caractères. `_deliver` découpe déjà
par lignes ; mais une ligne par combinaison ouverture × (3 phases + 3 situations + 4 thèmes)
donnerait des centaines de lignes. Le seuil d'effectif (masquage) et un axe par appel sont
nécessaires pour garder une réponse lisible.

## 4. Fichiers concernés (pressentis)

- Nouveau module pur `chess_coach/player_stats.py` (agrégats ; aucun import mémoire / LLM).
- `interfaces/meta_commands.py` : `COMMANDS["precision"]`, texte de `/precision`, refonte de
  `openings_text`.
- `interfaces/telegram_interface.py` : handler `_cmd_precision` (même forme que `_cmd_ouvertures`).
- Tests : `tests/chess_coach/test_player_stats.py`, `tests/interfaces/test_meta_commands.py`.
- `CLAUDE.md` : format des commandes.

Rien dans `memory/`, le kernel, les agents, ni `chess_router.py`.

## 5. Complément : brief révisé (classeur à quatre onglets)

Brief révisé reçu le 2026-12-03 : `chess_stats_template.xlsx`, onglets ouvertures, exercices
tactiques, stratégie, finales. **Le classeur n'est pas sur la machine** (recherche `find /`
sans résultat) : rien n'en est vérifié ici, les constats ci-dessous portent sur le code et le palace.

### 5.1 Tactiques (onglet « exercices tactiques »)

- Stocké : `plies_json[].motifs` = motifs de la PV du meilleur coup (`analysis.assign_motifs`,
  `chess_coach/motifs.py`), **sur les coups de Nico seulement** (`p.color != nico_color → continue`),
  et seulement quand la PV mène à un avantage clair.
- Palace : 704 fiches ont la clé `motifs` [21 anciennes sans] ; 2 116 coups de Nico à motif, dont
  1 916 joués avec une perte < 10 pts [« trouvée » au sens du sprint 28 `_FOUND_MAX_LOSS`].
  Coups adverses à motif : 0.
- Motifs les plus fréquents [coups de Nico] : mate 401, hangingPiece 398, clearance 297, pin 294,
  advancedPawn 198, discoveredAttack 183, sacrifice 169, fork 153. Les catégories du classeur
  (autres, clouages, découvertes, mat, élimine le défenseur, fourchettes, pièces enfermées, pièces
  gratuites, sacrifices brillants) se projettent sur ces clés (pin, discoveredAttack, mates,
  capturingDefender, fork, trappedPiece, hangingPiece, sacrifice, reste).
- **« Tactiques trouvées »** : calculable sans nouvelle donnée.
- **« Tactiques autorisées »** (tactique offerte à l'adversaire) et le volet « pairs » des tactiques
  trouvées : il faut les motifs des coups **adverses**, donc la PV longue (`pv_uci`), qui n'est pas
  stockée. Deux voies : (a) poser les motifs adverses à l'analyse des nouvelles parties
  (`assign_motifs` étendu, `plies_json` enrichi, sans migration) ; (b) réanalyser les 725 fiches
  au moteur et réécrire le palace (exception au calibrage, palace prod).

### 5.2 Stratégie (onglet « stratégie »)

- Type de structure ouvert / semi-ouvert / fermé : absent ; calculable en rejouant les `uci`
  (colonnes sans pion, colonnes à pion d'un seul camp), règle à fixer.
  `chess_coach/structure.py` donne déjà colonnes, pions isolés/doublés/passés, mais pas ce classement.
- « Précision stratégique » : existe au sens du sprint 73 (`axis_grades` : coups après l'ouverture
  dont le meilleur coup n'a pas de motif).
- Sous-catégories avantage spatial, structure de pions, pièces actives, attaque, défense : **aucune
  donnée ni définition** dans ARIA ; ce sont des catégories propriétaires de l'outil source. Les
  reproduire = inventer cinq classificateurs heuristiques.

### 5.3 Ouvertures (onglet « ouvertures »)

- « Erreurs moyennes dans l'ouverture » : calculable (`quality` des coups de phase `opening`).
- « Coups théoriques moyens » : calculable — nombre de coups de Nico dont la position d'arrivée est
  dans la table Lichess (`openings._table`, 3 865 positions), comme `detect_opening`.
- Précision dans l'ouverture : `accuracy_opening` (725 fiches) ou recalcul depuis `plies_json`.
