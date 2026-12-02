# Sprint 71 — tronçon 01 : réponse concise (courbe + bilan + bouton), texte complet sur la fiche

À lire avant : `CLAUDE.md`, `docs/sprint71/00_etat.md`, `docs/sprint71/audit_reponse_concise.md`.

## Objectif

Après une partie envoyée, Telegram reçoit **un seul message** : l'image de la courbe, avec pour
légende le titre, un Bilan de 2 à 3 phrases et un bouton « ♟ Voir l'analyse » qui ouvre
l'échiquier sur la fiche. Tout ce qui partait avant est stocké sur la fiche pour l'échiquier
(tronçon 02) : le texte complet (champ neuf `report_text`) et les miniatures (`minis_json`, déjà là).

## Fichiers

- `execution/routers/chess_router.py` : `_execute_game` (l. 1428-1585), `_execute_many`
  (l. 1383-1426), consigne du Bilan dans `_build_enriched` (l. 1716-1718, « Bilan : de 3 à 5 phrases »).
- `memory/writer.py` : `update_chess_game_minis` (l. 195), ou une fonction sœur.
- `interfaces/telegram_interface.py` : `_post_init` (l. 211), cas `images_text` de `_deliver`
  (l. 739-765).
- `config.py` : un champ pour le nom du bot.

## Comportement attendu

### Router (`_execute_game`)

- Légendes des fiches, entrées LLM (`_split_entries`) et `minis` : calculées **comme
  aujourd'hui**, car les légendes finales vont dans `minis_json`. Les PNG des fiches, de la
  conversion et des réflexions longues ne partent plus sur Telegram. Ne plus les dessiner si
  aucun lecteur n'en a besoin (vérifier au grep) ; sinon les laisser.
- Texte complet = exactement le `text` envoyé aujourd'hui (titre, déroulé, conversion, temps,
  reste du LLM dont le Bilan, 📚, progression, rang). Il est écrit sur la fiche dans un champ
  `report_text`, par `memory/writer.py`, dans la même mise à jour que `minis_json` si c'est
  simple. Même tolérance qu'aujourd'hui : seulement si la fiche est en base (`written`), un échec
  est journalisé et non bloquant.
- Retour du router : `{"text": "", "images": [courbe]}`. Légende de la courbe :
  1. 1re ligne du texte du LLM (titre, `_anchor`) ;
  2. le paragraphe « Bilan : … » du LLM (repéré par `_LEVEL_RE`, l. 1036). Il est présent même
     en cas de repli `chess_caption_split FALLBACK` ;
  3. une dernière ligne `♟ Voir l'analyse : https://t.me/<bot>?startapp=<hash>`, au même format
     que `telegram_interface._game_url` (l. 540-543), avec `<hash>` = `game_hash` de la fiche.
     Seulement si la fiche est en base et le nom du bot connu ; sinon pas de ligne.
  Le tout tient dans 1 024 caractères : tronquer le Bilan avec `_fit_entry` (l. 1031) si besoin,
  jamais la ligne du lien.
- Consigne LLM : « Bilan : de 3 à 5 phrases » devient « de 2 à 3 phrases » (le reste de la
  consigne ne change pas, ni les entrées « Position N »).
- Kernel inchangé : `{"text": "", "images": [...]}` donne déjà `images_text` (`core/kernel.py:225`),
  et un texte vide n'envoie aucun message (`_deliver`, découpage d'une chaîne vide).

### Plusieurs parties (`_execute_many`)

Chaque partie lisible rend sa courbe et sa légende (préfixe « Partie k — » comme aujourd'hui).
Les lignes « Partie k — déjà envoyée » / « PGN illisible » restent dans le texte.

### Nom du bot

`config` reçoit un champ (ex. `bot_username`, vide par défaut), rempli au démarrage par
`TelegramInterface._post_init` avec `application.bot.username`. Le router le lit dans `config`.
Ne pas faire dépendre le router de l'interface.

### Bouton (interface Telegram)

Dans le cas `images_text` de `_deliver` : si la légende d'une photo a une ligne qui commence par
`♟ Voir l'analyse : `, cette ligne est retirée de la légende, et la photo part avec
`reply_markup=InlineKeyboardMarkup([[InlineKeyboardButton("♟ Voir l'analyse", url=<url>)]])`.
C'est un bouton `url`, pas `web_app` : le lien `t.me/…?startapp=` ouvre la Mini App. Mettre la
reconnaissance dans une petite fonction pure, testable. Les autres photos sont inchangées.

## Tests (cas nominal)

- `tests/execution/test_chess_router.py` : une partie analysée (fixtures existantes) rend une
  seule image, la courbe. Sa légende contient le titre, « Bilan », et la ligne
  `♟ Voir l'analyse : https://t.me/<bot>?startapp=<hash>` quand `config.bot_username` est posé.
  `report_text` est écrit avec le texte complet (📚 / progression présents si la fixture les
  produit). Adapter les tests existants qui comptaient les images de fiches.
- `tests/interfaces/test_telegram_interface.py` : légende avec la ligne du lien → légende sans
  la ligne + bouton dont l'`url` est le lien.
- `pytest tests/ -q` vert.

## Ne pas faire

- Pas de changement de l'échiquier (tronçon 02), ni des 👍/👎 (tronçon 03).
- Ne pas toucher les entrées « Position N » ni la forme de `minis_json`.
- Pas de migration des anciennes fiches (`report_text` absent = l'échiquier fera sans).
- Pas de nouvelle forme de retour du router (règle 4) : le lien est du texte.
- Ne pas toucher au suivi (`_execute_followup`) : il relit le tour d'analyse de l'historique.

## Critère de fin

Tests verts. Sur la VM, `ChessExecutionRouter._execute_game` sur une fixture rend une image
(courbe), une légende ≤ 1 024 caractères avec titre + Bilan + lien, et `report_text` est passé
au writer.
