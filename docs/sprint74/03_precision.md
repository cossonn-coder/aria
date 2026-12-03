# Sprint 74 — tronçon 03 : commande `/precision`

## Objectif

Nouvelle métacommande Telegram `/precision` (sans accent : Telegram n'accepte que `[a-z0-9_]`),
qui affiche les statistiques du module `chess_coach/player_stats.py` (tronçon 01) selon un axe,
avec filtres. Documenter le format dans `CLAUDE.md`.

Lire avant : `CLAUDE.md`, `docs/sprint74/00_etat.md`, ce kickoff, `chess_coach/player_stats.py`,
et dans `interfaces/meta_commands.py` : `parse_period_args`, `filter_cadence`, `_in_period`,
`openings_text` (forme de la ligne 🎯 et dict d'icônes du tronçon 02).

## Branchement (vérifié au code)

- `meta_commands.COMMANDS` : ajouter `"precision"` (description avec la syntaxe). La boucle
  `TelegramInterface._add_handlers` enregistre automatiquement `_cmd_<nom>` pour chaque entrée.
- `TelegramInterface._cmd_precision` : même forme que `_cmd_ouvertures` (log
  `meta_command name=precision`, `bridge.load_chess_games` dans `asyncio.to_thread`, filtres,
  texte bâti par `meta_commands`, envoi par `_deliver` — texte brut, découpe déjà gérée).

## Syntaxe

```
/precision [ouverture|phase|structure|tactique|finale] [nom d'ouverture] [blancs|noirs] [jour|semaine|mois|année|tout] [rapide|blitz|longue]
```

- Axe = premier mot s'il en est un (sans accent ni casse), défaut `ouverture`.
- Couleur (`blancs`/`noirs`) : retirée à n'importe quelle place ; filtre `nico_color`.
- Période et cadence : `parse_period_args` (mêmes mots que `/ouvertures`), période par défaut `all`.
- Ce qui reste = nom d'ouverture : restreint les fiches à ce groupe, même règle de correspondance
  que `opening_report_text` (égalité sans accents, sinon sous-chaîne ; 0 ou plusieurs → message).

## Sortie par axe

Seuil d'effectif **5** : une ligne dont l'effectif (parties pour l'axe ouverture, coups pour les
autres) est < 5 est masquée, et une ligne finale « N lignes masquées (moins de 5) » le dit.
Chaque pourcentage porte son effectif `[n parties]` / `[n coups]` ; l'écart vous − pairs est
calculé à l'affichage. Pas de pairs → « adv. — ».

- `ouverture` : une ligne par (groupe, couleur) : `Dutch Defense (noirs) : 🎯 80,6 % [78 parties]
  · adv. 83,1 % · écart −2,5 · 🔵`, triées par précision décroissante (la plus faible **en bas**).
- `phase` : ouverture, milieu, finale : précision par coup Nico / adversaire, écart, note.
- `structure` : ouverte, semi-ouverte, fermée, même forme.
- `tactique` : liste exhaustive Lichess du tronçon 01, dans son ordre : `Fourchette : trouvée
  82 % [153 coups] · précision 91 % · adv. —` ; thème non suivi : `Roque : non suivi`
  (jamais masqué).
- `finale` : bloc « Victoire en finale » (meilleure / moins bonne / égale, % de victoires Nico et
  adversaire [n parties]) puis bloc « Précision en finale » (dame, tour et pion, roi et pion,
  autres, générale [n coups]).
- Aucune fiche après filtrage → message court (« Aucune partie pour ces filtres. »).

## CLAUDE.md

Ajouter une courte section « Statistiques d'échecs (sprint 74) » : calcul à la lecture depuis les
fiches `chess_game` (`chess_coach/player_stats.py`, aucun stockage), pairs = adversaires, syntaxe de
`/precision`, ligne de précision de `/ouvertures`, `/issue <adversaire> longue|rapide|blitz`.

## Tests (`tests/interfaces/test_meta_commands.py`)

- parsing : axe, couleur, ouverture, période, cadence mélangés ;
- seuil : une ligne < 5 masquée et comptée ;
- écart vous − pairs affiché ; cas sans pairs (`adv. —`) sur l'axe tactique ;
- axe finale sur fixture minimale.

## Hors-scope

- Pas de modification de `player_stats.py` au-delà d'un correctif de bug bloquant (le signaler).
- Pas de tri configurable, pas de plage de dates libre (les mots de période suffisent).
- Pas de regroupement d'ouvertures ni de motifs adverses (sprint 75).

## Critère de fin

`pytest tests/ -q` vert ; `CLAUDE.md` à jour.
