# Sprint 75 — calibrage de la précision sur chess.com

**Phase** : implémentation, tronçons 01 et 02 faits (2026-12-04).
**Branche** : `feat/sprint75-calibrage-precision`.
**Docs** : `calibrage_precision.md` (mesures sur la partie du 2026-12-04), `audit_precision.md` (code touché).

## Décisions arrêtées

- Sujet du sprint 75 : rapprocher la précision et les catégories d'ARIA du bilan chess.com. Raison : la valeur actuelle (80 contre 64) n'est pas utilisable pour la progression.
- Analyse moteur gardée à 0,15 s par position. Raison : Nico veut une analyse rapide.
- Supprimer la moyenne harmonique ; formule par coup plus raide, avec le coefficient c en constante nommée, provisoirement à 0,12 ; seuils 2 / 5 / 10 / 20. Raison : l'audit de calibrage.
- Toutes les fiches `chess_game` seront recalculées par un script depuis `plies_json`, sans Stockfish.
- L'impact sur `/precision`, `/ouvertures`, les notes par axe et l'échiquier est accepté : les outils restent, leurs valeurs bougent.
- Calibrage continu : Nico poste une partie par jour avec son bilan chess.com ; c est ajusté après 5 à 10 parties, puis le script est relancé (il est idempotent).

- Les seuils voisins sont inchangés : ❗ habitude 10, tournants 20, pire coup 10, flèches de l'échiquier 10, sortie de répertoire 5, coup unique 15. Raison : ils signalent, ils ne classent pas, et les changer élargirait le scope (dette 75-1).
- Les notes par axe s'alignent sur les nouveaux seuils, `_GRADE_LOSSES` = 1 / 2 / 5 / 10 / 20. Raison : avec l'ancien barème et la formule plus raide, tout tomberait en 🩷.
- La catégorie « 📖 Théorie » prime sur les autres catégories ; les coups de théorie restent dans la précision. Raison : effet < 1,5 pt [n=1], et c'est probablement le comportement de chess.com.

## Tronçons

| # | Kickoff | Contenu | État |
|---|---|---|---|
| 01 | `01_formule_seuils.md` | c, moyenne pondérée seule, seuils 5/10/20, catégorie théorie, `_GRADE_LOSSES`, test de calibrage (fixture `partie_calibrage_plies.json`) | ✅ |
| 02 | `02_recalcul_fiches.md` | `update_chess_game_scores` (writer) + `scripts/recalc_chess_scores.py` idempotent | ✅ |
| 03 | `03_run_live.txt` | Nico : recalcul (service arrêté), nouvelle partie, `/precision`, `/ouvertures` | ⏳ |

## Dettes ouvertes par le sprint 75

| # | Dette | Constat | Piste |
|---|---|---|---|
| 75-1 | Seuils voisins | ❗ 10, tournants 20, pire coup 10, flèches 10 calibrés sur l'ancien barème | Réévaluer après calibrage |
| 75-2 | Texte indexé des fiches | Le document des anciennes fiches cite les anciens compteurs | Ré-embedding si gênant |
| 75-3 | Théorie sur anciennes fiches | `fen_before` non stocké : pas de catégorie théorie rétroactive | Rejeu depuis les uci si besoin |
| 75-4 | Coefficient c | Provisoire, 0,12 [n=1 partie] | Ajuster après 5 à 10 parties, relancer le script |

## Contexte hérité

- Sprints 73 et 74 clos le 2026-12-03. Tableau des dettes antérieures : `docs/sprint70/00_etat.md`.
## Dettes ouvertes par le sprint 74

| # | Dette | Constat | Piste |
|---|---|---|---|
| 74-1 | Tactiques autorisées | Motifs sur les coups adverses absents (PV longue non stockée) ; pas de pairs pour les tactiques trouvées (« adv. — ») | Stocker / recalculer la PV adverse |
| 74-2 | Thèmes Lichess non détectés | Promotion, sous-promotion, prise en passant, roque, coup tranquille, coup défensif, attaque côté roi / dame, zugzwang affichés « non suivi » | Étendre `motifs.py` ; anciennes fiches seulement par réanalyse |
| 74-3 | Regroupement d'ouvertures | Portsmouth + Delayed Wing = gambit de l'aile ; Philidor à découper (Bird gambit / partie de l'Opéra) | Table de regroupement |
| 74-4 | Sous-catégories de stratégie | Espace, structure de pions, pièces actives, attaque, défense : aucune définition | Conception |
| 74-5 | Pair Maia | Précision attendue à l'Elo de Nico : écarté | — |
| 74-6 | `level._cadence` | Garde ses propres seuils, sans « longue » | Aligner sur `game_cadence` |
| 74-7 | Découpe Telegram | Longs messages coupés en plein mot (`/ouvertures` : « 0,43 e » / « rreur ») | Couper aux fins de ligne |
| 74-8 | Effectifs incohérents | `/ouvertures` (issue connue) vs `/precision ouverture` (toutes fiches) : von Hennig 23 vs 24 | Même filtre |
| 74-9 | Moyenne sous filtre | `/ouvertures <filtre>` : « vs ta moyenne » sur les seules fiches filtrées (« +0,0 ») | Moyenne globale |
| 74-10 | Affichage tactique | Colonne « adv. — » sur toutes les lignes ; casse « mat du couloir » | Cosmétique |
| 74-11 | `/help` | Ne mentionne pas l'option `pire` | Une ligne |

Candidats non retenus pour ce sprint : tagueur tactique (74-1, 74-2), regroupement d'ouvertures (74-3), stratégie (74-4), texte du coach.

## §REPRISE

Lire `CLAUDE.md`, ce fichier, `audit_precision.md`. Prochaine étape : tronçon 03 (`03_run_live.txt`, Nico).

2026-12-04 : premier `/sprint-auto sprint 75` arrêté en préconditions, aucun tronçon commencé, aucun code touché. Baseline rouge (39 échecs, 654 verts) attribuée à `/tmp` (tmpfs) plein à 100 %. Après redémarrage de la VM (`/tmp` sur disque) : `./venv/bin/pytest tests/ -q` doit être vert, puis relancer `/sprint-auto sprint 75`.

2026-12-04 : tronçon 01 fait (pytest : 694 verts). Sur la partie de calibrage : précision 65,8 / 63,8. Écart au kickoff : la règle de la table d'ouvertures donne 3 coups de théorie blancs mais **2 noirs** (3...a6 hors table ; chess.com en compte 3). Règle gardée, test aligné sur 3 / 2. Tests du router et de `_summary` : `_book_plies` neutralisé (positions factices non rejouables).

2026-12-04 : tronçon 02 fait. `update_chess_game_scores` (writer, liste fermée de clés, `ValueError` sinon) et `scripts/recalc_chess_scores.py` (essai à blanc par défaut, `--apply` service arrêté, sauvegarde `.pre-sprint75-*`, relecture de contrôle). Seul refactor : `_scores(plies, color)` extrait de `summarize`. ChromaDB 1.5.5 : un `None` en `update` retire la clé, ce qui équivaut à une fiche écrite avec `None` (clé absente). Essai à blanc sur le palace prod : 742 fiches lues, 0 sans coups, 742 à modifier (attendu : la formule change toutes les précisions). Le recalcul part des pertes arrondies à 0,1 de `plies_json` : une fiche neuve peut différer de 0,1 pt de son recalcul.
