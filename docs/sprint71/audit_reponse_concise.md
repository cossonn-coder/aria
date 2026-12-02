# Sprint 71 — audit : réponse concise, analyse dans l'échiquier

Date : 2026-12-02. Code lu sur `main` (`a217cb8`, tag `sprint-70`). Rien modifié.

## 1. Ce qu'ARIA envoie aujourd'hui après une partie

`ChessExecutionRouter._execute_game` (`execution/routers/chess_router.py:1428-1585`) :

1. Une image par position critique et par réflexion longue (`render_position`). Légende =
   `_caption` (ligne code) + `_variant_line` (suites, pointe, piège) + ⏱️, puis l'entrée LLM
   « Position N — … » collée par `_split_entries` (`:1040`).
2. Image de conversion éventuelle, puis la courbe (`render_curve`, dernière image).
3. Texte : 1re ligne du LLM (titre), déroulé (`story_line`), conversion, temps, reste du LLM
   (« Bilan : … »), ligne 📚 (`_moves_line`), bloc progression, rang de précision.
4. Les légendes finales sont recopiées dans `minis` puis écrites sur la fiche
   (`update_chess_game_minis`, `memory/writer.py:195`), si la fiche est en base.

Plusieurs parties : `_execute_many` (`:1383-1426`) concatène les images (« Partie k — ») et les textes.

Telegram (`interfaces/telegram_interface.py:739-770`, cas `images_text`) : un `send_photo` par
image (légende ≤ 1 024 car.), puis le texte. Chaque message envoyé est noté dans `aria_feedback`
(`write_sent_message`, `memory/writer.py:321`, id `tg_<chat>_<message>`), et la réaction
l'annote (`update_message_feedback`, `:349`).

LLM : consigne dans `_build_enriched` (`chess_router.py:1587-1800`). Elle demande une entrée par
position et un « Bilan » de 3 à 5 phrases.

## 2. Ce qui existe déjà côté échiquier

- Lien par fiche : `https://t.me/<bot>?startapp=<hash>` (`telegram_interface._game_url:540`,
  sprint 65), utilisé par `/parties`. Le nom du bot n'est connu que de l'interface
  (`self.app.bot.username`).
- L'échiquier (`interfaces/board/index.html`) lit `start_param` (`:1527-1530`) → `openStored` →
  `POST /stored` (`interfaces/board_interface.py:394`) → `stored_game` (`:234-265`), qui rend
  coups, % de gain, courbe et `minis` (lu dans `minis_json`).
- Onglet « Miniatures » (sprint 66, `renderMinis` `:1136-1150`) : une ligne neutre par
  miniature (« Position N — coup X (camp) »). Un toucher lance l'exercice « 2e chance » ;
  « Voir la solution » affiche la légende (texte LLM compris) et les suites cliquables
  (`showSolution` `:1192-1206`).
- PC : les onglets sont masqués ; `#minis` est une liste de 560 px sous l'échiquier. La colonne
  2 (320 px) est `#analysis` (analyse live), et `#columns` (coups sauvegardés) prend le reste
  de la largeur.
- Le serveur de l'échiquier tourne dans le processus du bot (`bot.py:57`,
  `start_board_server`) : une écriture palace depuis `/…` passe par `memory/writer.py`, dans le
  même processus que le service. Pas de risque d'écriture à deux processus.

## 3. Écarts avec la demande

| Demande | État | Manque |
|---|---|---|
| Réponse : courbe + bilan très concis | 5 à 12 messages [selon la partie] | Une seule image (courbe), légende = titre + Bilan court + lien |
| Lien qui ouvre l'échiquier sur la partie | Lien dans `/parties` seulement | Le lien dans la réponse ; nom du bot à faire connaître au router (config au démarrage) |
| Toute la finesse dans l'échiquier | Légendes des fiches dans `minis_json` ; texte du bilan (déroulé, 📚, temps, conversion, progression, rang) nulle part | Stocker ce texte sur la fiche (nouvelle mise à jour dans `writer.py`, comme `minis_json`) et le rendre dans `stored_game` |
| Mobile : onglet Miniatures | Existe ; exercice d'abord, la légende après | Bilan en tête de l'onglet ; lecture de la fiche directe (arbitrage) |
| PC : suggestion | Liste nue sous l'échiquier | Panneau « Analyse » à droite de l'échiquier (proposition, à valider par Nico) |
| 👍/👎 par fiche (sprint 67) | Par message Telegram | Boutons dans l'échiquier → `aria_feedback` via `writer.py`, lus par `scripts/feedback_report.py` (même `type`) |

Le kernel et les règles 1 à 6 sont respectés. Le router rend toujours `{"text", "images"}`, et
le lien est du texte. L'écriture passe par `writer.py`, la lecture par le bridge (fiches déjà
chargées par `load_chess_games`). Le palace prod n'est touché que par des champs ajoutés aux
fiches neuves (pas de migration).

Les questions de suivi (sprint 63) restent inchangées : elles relisent le tour d'analyse
(`CHESS_ANALYSIS_MARKER`) de l'historique, pas le message Telegram. « Position N » garde la
même numérotation dans l'échiquier.

## 4. Ce que le run live doit démontrer

Nico envoie une partie neuve :
- Telegram : une image (courbe) avec en légende le titre, un Bilan de 2 à 3 phrases et le lien.
  Rien d'autre.
- Le lien ouvre l'échiquier sur la partie :
  - téléphone : l'onglet Miniatures montre le bilan complet (📚, progression…) puis les fiches ;
  - PC : panneau « Analyse » à droite.
- Un 👎 donné sur une fiche dans l'échiquier apparaît dans `scripts/feedback_report.py`.
