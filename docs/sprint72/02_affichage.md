# Sprint 72 — tronçon 02 : affichage de la suite explosive prolongée et de sa pointe (router)

À lire avant : `CLAUDE.md`, `docs/sprint72/00_etat.md`, `docs/sprint72/audit_pointe_explosive.md`,
`docs/sprint72/01_calcul.md` (champs livrés au tronçon 01 : `CriticalPosition.explosive_line_san`,
`.explosive_point`, `.explosive_hunt`, `.explosive_defenses`).

Depuis le sprint 71, la légende d'une fiche ne part plus sur Telegram : elle est dans `minis_json`
et s'affiche dans l'échiquier (panneau Analyse / onglet Miniatures). Rien à changer de ce côté.

## Objectif

Dans `execution/routers/chess_router.py` seulement, pour une fiche d dont
`explosive_line_san` est non vide :

1. légende : « Variante : » = `explosive_line_san`, puis « Pointe : » (+ lignes « Si … ») si une
   pointe ou une chasse au roi est trouvée ;
2. miniature : « Coup explosif » = `explosive_line_san`, plus une suite par défense réfutée ;
3. faits LLM : sur la suite prolongée, avec la pointe.

`explosive_line_san` vide (sorte d sans critère, ou autres sortes) : sortie strictement identique
à aujourd'hui.

## Comportement attendu

### Pointe : réutiliser `_point_text` / `_hunt_text` (l. ~504 et ~539)

Elles lisent aujourd'hui `critical.point`, `.hunt`, `.defenses` et `.best_line_san`. Les rendre
utilisables pour la pointe explosive (ex. paramètre de ligne, pointe, chasse et défenses, avec les
valeurs actuelles par défaut), sans changer leur sortie pour les appels existants. Les libellés
de coups se calculent depuis `critical.ply` comme aujourd'hui (la suite commence au coup de Nico,
comme `best_line_san`). Les appels existants (`_compared_with_point`, l. ~1657 « pointe (données) »
des erreurs, l. ~1757 consigne du Pourquoi) restent sur la pointe du **meilleur coup** : la
consigne de la l. ~1757 ne doit pas se déclencher pour une pointe explosive seule.

### Légende (`_variant_line`, l. ~563), branche d

Ordre : `Variante : <explosive_line_san>` → `Pointe : <texte>` + lignes `Si …` (si pointe) →
`Piège : …` (inchangé) → partie « meilleur coup » (inchangée : suites comparées + pointe du
meilleur coup pour la d de sortie du répertoire, sinon « Variante du meilleur coup »).
Pas de ligne « Pointe : » inventée quand ni pointe ni chasse (cas tonnax_28, audit §2.2).

### Miniature (`_critical_mini`, l. ~995), branche d

`("Coup explosif", explosive_line_san)` ; si `explosive_point` a des `explosive_defenses` :
une suite `(f"Si {d['san']}", explosive_line_san[:prep + 1] + d["line_san"])` par défense, comme
pour a/b ; puis Piège et meilleur coup inchangés.

### Faits LLM (`_explosive_lines`, l. ~878)

`_explosive_lines` reçoit aujourd'hui `(p, e, nico_color)` ; lui passer ce qu'il faut de la fiche
(au choix : la fiche elle-même, ou la suite et la pointe en plus). Quand la suite est prolongée
(`explosive_line_san` plus longue que `[e.san] + e.trap_line_san`) :
- « variante : » = suite prolongée **sans** le coup explosif (comme aujourd'hui), suffixe
  `(suite forcée)` au lieu du critère ;
- « faits : » sur la suite prolongée ;
- « fin de variante : » matériel et pièces attaquées sur la position au bout de la suite
  prolongée ; **sans** « % de gain » (l'évaluation `trap_end_win` est celle du point de coupure) ;
- puis `  pointe (données) : <texte>` et `  défenses réfutées (données) : …` si pointe.
Suite non prolongée : lignes actuelles inchangées, plus la ligne « pointe (données) » si pointe.

## Vérification VM (obligatoire, sans Telegram)

Comme au sprint 70 (`docs/sprint70/verif_vm_jaypril17.txt`) : script dans le scratchpad, palace
en **lecture seule** via `MempalaceBridge` (charger la fiche `chess_game_6023dc723255ce10`,
putrapansi 2026-11-25, et `past_games` = les autres fiches), `analyze`, puis afficher
`_variant_line` et `_critical_mini` de chaque fiche. Aucun appel à `ChessRouter.execute`, aucune
écriture. Résultat recopié dans `docs/sprint72/verif_vm_putrapansi.txt`. Attendu pour la position
de 12.Bb5!? : Variante jusqu'à 15.Nxa8 au moins, « Pointe : 14.Nxc7+ prépare 15.Nxa8, qui gagne Qa8. ».
Si les fiches ont changé (comme tonnax_28 à l'audit), le noter tel quel, ne pas forcer.

## Tests (cas nominal)

Un test de `_variant_line` + `_critical_mini` sur une fiche d synthétique à `explosive_line_san`
et `explosive_point` remplis : « Variante » prolongée, ligne « Pointe : », miniature « Coup
explosif » = la suite prolongée. Adapter les tests existants qui cassent seulement si leur
attente change légitimement.

## Ne PAS faire

- Toucher `chess_coach` (tronçon 01), le writer, la mémoire, `index.html`, `chess_coach/live.py`.
- Écrire « fourchette » (dette 68-4).
- Modifier le prompt AnalystAgent ou d'autres consignes LLM que l'ajout des lignes de faits.

## Critère de fin

`./venv/bin/pytest tests/ -q` vert ; `verif_vm_putrapansi.txt` écrit ; `00_etat.md` : tronçon 02 ✅.
