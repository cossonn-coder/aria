# Sprint 71 — état du sprint

**Phase** : clos le 2026-12-03 sur run live (Nico : « les tests sont ok »). Tag `sprint-71`.
**Sujet** : réponse concise après une partie (courbe + bilan très concis + lien), toute la finesse
de l'analyse dans l'échiquier (demande de Nico, 2026-12-02).
**Branche** : `feat/sprint71-analyse-echiquier` (depuis `main`, tag `sprint-70`).

## Contexte hérité

- Sprint 70 clos le 2026-12-02 sur vérif VM (dette 70-1). Tableau des dettes : `docs/sprint70/00_etat.md`.
- Sprint 72 (variante explosive jusqu'à la pointe) conçu en phase A, passé après celui-ci à la
  demande de Nico : `docs/sprint72/00_etat.md`.

Demande de Nico (2026-12-02) : « quand je poste une partie je veux juste avoir en réponse la courbe
et le bilan de la partie en très concis. je veux que les miniatures et toute la finesse de l'analyse
soient consultables dans un second temps quand on cliquera le lien de la partie qui ouvrira
l'échiquier et dans lequel seront toutes les finesses. sur mobile ça sera dans un onglet miniatures,
sur pc j'attends une suggestion de ta part ».

## Audit

`audit_reponse_concise.md`.

## Décisions arrêtées

- 2026-12-02 (Nico) : ce sujet passe avant la pointe explosive (renumérotée sprint 72).
- 2026-12-02 (Nico) : Telegram = une image, la courbe ; légende = titre + Bilan de 2 à 3 phrases
  + lien vers l'échiquier. Tout le reste (fiches, 📚, temps, conversion, progression, rang) passe
  dans l'échiquier.
- 2026-12-02 (Nico) : 👍/👎 (+ commentaire) sur chaque fiche dans l'échiquier, enregistrés dans
  `aria_feedback`, lus par `/amelioration`.
- 2026-12-02 (Nico) : PC = panneau « Analyse » à droite de l'échiquier (bilan complet, puis une carte
  par fiche : légende, suites cliquables, 👍 👎, 🎯) ; carte → position ; carte courante surlignée.
  Mobile : onglet « Miniatures », même contenu.
- 2026-12-02 (Nico) : toucher une fiche = lecture directe (position + légende + suites) ; 🎯 lance
  l'exercice « 2e chance » (change le comportement du sprint 66).
- 2026-12-02 (Nico) : bouton « ♟ Voir l'analyse » sous la courbe. Règle 4 tenue : le router écrit
  le lien en texte, l'interface Telegram le transforme en bouton.

## Conception (validée par Nico le 2026-12-02 : « ok »)

- PC : panneau « Analyse » à droite de l'échiquier, toujours visible quand une partie stockée est
  ouverte : bilan complet en tête, puis une carte par fiche (légende complète, suites cliquables,
  👍 👎, 🎯 exercice). Clic sur une carte → échiquier à la position ; la carte de la position
  affichée est surlignée.
- Mobile : onglet « Miniatures » = même contenu en colonne.
- Tronçons : 01 réponse concise + texte du bilan stocké sur la fiche (router, writer) ; 02 panneau
  Analyse / onglet Miniatures (échiquier) ; 03 👍/👎 dans l'échiquier (writer, serveur, page) ;
  04 run live.

## Questions ouvertes

- Aucune.

## Tronçons

| # | Tronçon | Kickoff | État |
|---|---|---|---|
| 01 | Réponse concise : courbe + titre + Bilan 2-3 phrases + bouton ; `report_text` sur la fiche (router, writer, interface Telegram, config) | `01_reponse_concise.md` | ✅ |
| 02 | Panneau « Analyse » (PC) / onglet Miniatures (mobile) : bilan complet + cartes, lecture directe, 🎯 exercice (`board_interface`, `index.html`) | `02_panneau_analyse.md` | ✅ |
| 03 | 👍/👎 + commentaire par fiche dans l'échiquier → `aria_feedback` (writer, `/feedback`, page) | `03_retours_echiquier.md` | ✅ |
| 04 | Run live (Nico, prochaine vraie partie) | `04_run_live.txt` | ✅ |

Dettes : tableau dans `docs/sprint70/00_etat.md`, inchangé. Aucune fermée d'avance. Palace prod :
seulement des champs ajoutés (`report_text` sur les fiches neuves, retours `board_*`), sans migration.

## Notes du tronçon 01 (2026-12-02)

- Fait : Telegram reçoit la courbe seule (`{"text": "", "images": [courbe]}`), légende = titre +
  paragraphe Bilan (`_curve_caption`, ≤ 1 024 car., Bilan coupé, jamais le lien) + ligne
  `♟ Voir l'analyse : https://t.me/<bot>?startapp=<hash>` (fiche en base et `config.bot_username`
  posé par `_post_init`). L'interface en fait un bouton `url` (`_split_analysis_link`).
  `update_chess_game_minis(doc_id, minis_json, report_text)` : une seule mise à jour, déplacée en
  fin de pipeline (le texte complet n'existe qu'après 📚 / progression / rang). Consigne Bilan :
  2 à 3 phrases.
- PNG des fiches, de la conversion et des réflexions longues : plus dessinés (aucun lecteur au
  grep) ; `images` ne porte plus que les légendes. Tests des flèches de ces PNG retirés (2 tests
  supprimés, assertions `render` retirées de 2 autres).
- `_execute_many` : plus de bloc de texte par partie analysée (seules les lignes « déjà envoyée »
  / « PGN illisible » restent en texte).
- Non mis à jour : `docs/sprint68/mesure_ecritures.py` appelle encore
  `update_chess_game_minis` à 2 arguments (script de mesure passé, hors prod).
- pytest : 669 verts (670 − 2 supprimés + 1 ajouté).

## Notes du tronçon 02 (2026-12-02)

- Fait : `stored_game` rend `report` (`report_text` de la fiche, `""` sinon) ; vaut aussi pour
  `/game` sur un PGN déjà en fiche. Page : `renderMinis` rend le bilan (pre-line) puis une carte
  par miniature (en-tête, légende, suites → `playLine`, 🎯 → `startExercise`, rangée de boutons
  où iront les 👍 👎) ; carte → `goTo(mini.ply)` ; `markCurrentCard` (appelé par `refreshGame`)
  surligne la carte de la position affichée (hors variante). Vide : « Pas d'analyse pour cette
  partie. »
- `#minis` sorti de la colonne de gauche, placé après `#columns` dans `main`. PC : classe
  `body.has-analysis` (minis ou report) → `#minis` affiché à la place de `#columns`, défilement
  propre ; sans analyse, `#columns` revient. Téléphone : inchangé (onglet Miniatures, ordre 4).
- Décision prise hors kickoff : le panneau est masqué pendant l'exercice (`body.exercise #minis`),
  comme les colonnes, sinon la légende de la carte donne la réponse. Il revient à la solution.
- Vérifié VM : pytest 670 verts (+1), syntaxe du script de la page (`node --check`). **Non
  vérifié** : rendu en navigateur (aucun navigateur sur la VM) → à faire au run live (tronçon 04)
  ou à la main : PC et < 700 px, `?tgWebAppStartParam=<hash>`.

## Notes du tronçon 03 (2026-12-02)

- Fait : `write_board_feedback(game_id, ply, text, request, reaction, comment)` (writer) : doc_id
  `board_<hash>_<ply>` (upsert = remplace), `kind="board"`, `timestamp` = `reacted_at` = instant de
  l'envoi, `wing="aria_feedback"` / `room="board"` / `type="sent_message"` en dernier. Pas de
  `chat_id` / `message_id` (`_validate` ne les exige pas, aucun lecteur). `load_feedback` le rend
  tel quel (bridge inchangé). `POST /feedback` (`_feedback`) : fiche via `load_games`, miniature
  du `ply`, `request` = « Partie contre <adversaire> <date>, <en-tête> » (en-tête recalculé côté
  serveur comme la page : Position N / Conversion, coup `ply//2+1`, camp) ; 404 sinon.
  Page : 👍 👎 dans la rangée de la carte (seulement si `game.id`), clic → bouton marqué +
  commentaire + « Envoyer » → « ✔ Retour enregistré ».
- Écart au kickoff : la page ne connaissait pas le hash de la fiche quand la partie arrive par
  `/game` (PGN déjà en fiche, sprint 68). `stored_game` rend donc aussi `id` (hash sans
  `chess_game_`), repris dans `game.id`. `board_interface` importe `memory.writer` directement
  (comme `telegram_interface`), commentaire d'en-tête du module mis à jour.
- Vérifié VM : pytest 673 verts (+3) ; `node --check` du script ; `/feedback` sur un palace de
  test (scratchpad) → `build_report` liste le retour avec légende, demande et commentaire.
  **Non vérifié** : rendu et clics en navigateur / webview Telegram.

## §REPRISE

Sprint clos le 2026-12-03 (run live OK, joué avec celui du sprint 72) ; suite au sprint 72
(`docs/sprint72/00_etat.md`). Historique :

Lire : `CLAUDE.md`, ce fichier, puis `04_run_live.txt` (tronçon 04, run live par Nico). Tronçons
01 à 03 faits. Rendu du panneau (02) et 👍 👎 (03) jamais vus en navigateur : à regarder en
premier au run live, puis vérifier le retour via `scripts/feedback_report.py`.
