# Sprint 71 — tronçon 03 : 👍 / 👎 et commentaire sur chaque fiche, dans l'échiquier

À lire avant : `CLAUDE.md`, `docs/sprint71/00_etat.md`, `docs/sprint71/02_panneau_analyse.md`
(cartes du panneau Analyse livrées).

## Objectif

Nico réagit à une fiche dans l'échiquier comme il le faisait sur Telegram (sprint 67). Le retour
va dans `aria_feedback` avec le même `type`, donc `scripts/feedback_report.py` et `/amelioration`
le lisent sans changement.

## Fichiers

- `memory/writer.py` : nouvelle fonction à côté de `write_sent_message` / `update_message_feedback`
  (l. 321-366).
- `interfaces/board_interface.py` : `do_POST` (l. 343-366), nouvelle route `/feedback`.
- `interfaces/board/index.html` : cartes du panneau (tronçon 02).

## Comportement attendu

### Writer

`write_board_feedback(game_id, ply, text, request, reaction, comment)` (nom libre) :
- `doc_id = f"board_{game_id}_{ply}"` (`game_id` = hash de la fiche, sans `chess_game_`) ;
  réécrire le même id remplace le retour précédent (`upsert`).
- Document = `text` (la légende de la miniature).
- Métadonnées : celles de `write_sent_message` (`kind="board"`, `request`, `reaction`, `comment`,
  `timestamp`, `reacted_at`, `chat_id` / `message_id` à des valeurs neutres si `_validate` les
  exige), puis `wing="aria_feedback"`, `room="board"`, `type="sent_message"` posés **en dernier**
  (invariant W4, règle 1).
- Vérifier que `MempalaceBridge.load_feedback` (`memory/mempalace_bridge.py:393`) rend bien ce
  retour, y compris avec `since` (via `timestamp` / `reacted_at`). Sinon, ajuster le writer, pas
  le bridge.

### Serveur

`POST /feedback` `{"id", "ply", "reaction", "comment"}` : retrouve la fiche (comme `_stored`) et
la miniature de ce `ply` dans `minis_json`. `request` = « Partie contre <adversaire> <date>,
<en-tête de la carte> ». Appelle le writer, répond `{"ok": true}` ; fiche ou miniature absente →
404. Le serveur tourne dans le processus du bot (`bot.py:57`) : écrire depuis ce thread est sûr.

### Page

Sur chaque carte : boutons 👍 et 👎. Un clic marque le bouton choisi et ouvre sous la carte un
champ « Commentaire (facultatif) » avec un bouton « Envoyer ». Envoyer → `POST /feedback`, puis
« ✔ Retour enregistré ». Pas de `prompt()` (la webview Telegram le gère mal). Réactions :
exactement `"👍"` / `"👎"`, comme `scripts/feedback_report.py:29`.

## Tests (cas nominal)

- `tests/memory/test_writer.py` : le retour écrit a `wing` / `room` / `type` structurels, même si
  on tente de les surcharger, et `doc_id` `board_<hash>_<ply>`.
- `tests/memory/test_mempalace_bridge_feedback.py` : `load_feedback` rend un retour d'échiquier.
- `tests/interfaces/test_board_interface.py` : `/feedback` appelle le writer avec la légende de
  la bonne miniature.
- `pytest tests/ -q` vert.

## Ne pas faire

- Ne pas modifier `scripts/feedback_report.py` ni le skill `/amelioration` (même `type`, même
  lecture).
- Pas de lecture palace directe depuis `board_interface` (passer par `load_games` déjà injecté).
- Pas de retour sur le texte du bilan dans l'échiquier : le bilan se note sur le message Telegram.

## Critère de fin

Tests verts. Sur la VM, `/feedback` sur une fiche de test (palace de test, pas le palace prod)
écrit le retour, et `build_report` de `scripts/feedback_report.py` le liste avec sa légende et son
commentaire.
