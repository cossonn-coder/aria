# Sprint 74 — tronçon 05 : option « pire » (`/ouvertures`, `/precision`, `/parties`)

## Objectif

Nico veut voir ses plus grandes faiblesses : un mot `pire` ajouté à `/ouvertures`, `/precision`
et `/parties` remplace la sortie habituelle par un classement du pire au meilleur. Calcul à la
lecture (aucune écriture palace), mêmes fonctions que les tronçons 01 à 03.

Lire avant : `CLAUDE.md`, `docs/sprint74/00_etat.md` (décisions lot 5), ce kickoff, et dans
`interfaces/meta_commands.py` : `parse_period_args`, `parse_precision_args`, `precision_text`
(correspondance d'ouverture, `_rows_text`, `_tactic_lines`), `openings_text`, `_precision_line`,
`_sorted_openings`, `_ranking_line`, `parties_opening_text` ; dans `interfaces/telegram_interface.py` :
`_cmd_parties`, `_cmd_ouvertures`, `_cmd_precision`.

## Analyse des arguments (vérifié au code)

`parse_period_args` retire déjà `details` et les mots de cadence à n'importe quelle place ; y
retirer aussi `pire` (sans accent ni casse) et le rendre au caller (forme du retour au choix de
l'implémenteur ; callers : `_cmd_parties`, `_cmd_ouvertures`, `parse_precision_args`, tests
`tests/interfaces/test_meta_commands.py::test_parse_period_args` à adapter). `parse_precision_args`
propage `pire`.

## Comportement

Seuil d'effectif : `PRECISION_MIN_N` (5) partout.

### `/ouvertures pire [période] [cadence]`

Trois blocs, chacun de 5 lignes au plus, **la pire en bas de chaque bloc** (Telegram affiche le
bas), ouvertures (groupe, couleur) d'au moins 5 parties à issue connue :
1. `📉 % de victoires :` — tri par `win_rate` de `_sorted_openings` ; ligne = la ligne bilan
   actuelle (`Dutch Defense (noirs) : 33 V, 2 N, 42 D — 43 % [77 parties]`).
2. `📉 Précision vs ta moyenne :` — tri par précision − moyenne générale (mêmes données que
   `_precision_line`, fiches à issue connue) ; ligne `von Popiel Gambit (blancs) : 🎯 76,9 % (−5,8 vs ta moyenne) [13 parties]`.
3. `📉 Écart vs adversaires :` — tri par précision − précision adverse ; ligne
   `Bishop's Opening (noirs) : 🎯 75,8 % · adv. 81,7 % · écart −6,0 [8 parties]`.
Aucune ouverture ≥ 5 → message court le disant. Calcul en `asyncio.to_thread` comme `openings_text`.

`/ouvertures pire <nom>` : se comporte comme `/parties pire <nom>` (ci-dessous).

### `/precision pire [axe] [nom] [blancs|noirs] [période] [cadence]`

- **Sans axe** : les 10 lignes à l'écart vous − adv. le plus négatif, toutes sources confondues :
  ouvertures (groupe, couleur), phases, structures, thèmes de finale **sauf « Générale »**
  (doublon de la phase Finale). Exclus : tactique (pas de pairs) et victoires de finale (% de gain).
  Lignes sous le seuil écartées avant classement. Chaque ligne préfixée de son axe
  (`Ouverture · Dutch Defense (noirs) : …`, `Phase · Milieu de partie : …`, `Finale · Tour et pion : …`),
  format `_you_peers_line`, le pire **en bas**. Temps attendu ≈ 18 s [estimation, somme des mesures par axe du tronçon 03].
- **Avec axe** : la sortie actuelle de l'axe, triée par écart croissant (pire en bas), mêmes
  masquages. Finale : victoires et thèmes triés chacun dans leur bloc. Tactique : thèmes suivis
  triés par % trouvée (pire en bas) ; les « non suivi » restent listés après, non triés.
- Filtres couleur / ouverture / période / cadence : inchangés, appliqués avant.

### `/parties pire [nom d'ouverture] [période] [cadence]`

Les 10 parties à la précision (`accuracy`) la plus basse, **période par défaut « tout »** (et non
« jour » comme `/parties`), pire en bas, une ligne `_ranking_line` (lien échiquier, sortie HTML
via `_deliver_html`). Fiches sans précision ignorées. Avec un nom d'ouverture : restreint au groupe
avec la même correspondance que `precision_text` (égalité sans accents, sinon sous-chaîne ; aucune
→ « Aucune ouverture ne correspond… », plusieurs → « Plusieurs ouvertures correspondent… ») ;
factoriser cette correspondance en une fonction partagée est permis. Aucune partie → message
de période existant (`_no_games_text`).

## Tests (cas nominal, `tests/interfaces/test_meta_commands.py`)

- `parse_period_args` reconnaît `pire` à n'importe quelle place.
- `/ouvertures pire` : 3 blocs, ouverture < 5 parties absente, pire en dernière ligne d'un bloc.
- `/precision pire` sans axe : au plus 10 lignes, triées, pas de ligne tactique ni « Générale ».
- `/parties pire dutch` : seulement des parties du groupe, la moins précise en bas.

## Hors scope

- Les dettes du run live 04 (découpe des messages en plein mot, effectifs différents entre
  `/ouvertures` et `/precision`, « +0,0 vs ta moyenne » sous filtre) : ne pas corriger.
- Pas de nouvelle commande, pas de changement des sorties sans `pire`.
- Pas de cache des calculs.

## Critère de fin

`pytest tests/ -q` vert ; `00_etat.md` : tronçon 05 ✅ et §REPRISE à jour ; `CLAUDE.md` section
« Statistiques d'échecs » complétée d'une ligne sur `pire`. Pas de commit.
