# ARIA — Contexte projet pour Claude Code

## Vision
Kernel cognitif personnel local. Single-user (Nico).
Pas un chatbot — un runtime cognitif avec mémoire persistante,
intents, et routing dynamique vers des effecteurs spécialisés.

## Stack
- Python 3.13, venv dans `./venv`
- ChromaDB (MemPalace) pour la mémoire vectorielle
- Telegram Bot comme interface principale
- systemd service `aria.service` sur Debian
- Pas de GPU pour l'instant

## Acteurs

Depuis 2026-10-15, plus de relais Claude.ai : tout se fait dans
Claude Code.

- **Nico** : arbitre les décisions de conception, valide, fait
  tourner les runs live (Telegram, `journalctl`, `systemctl`).
- **Conception** (skill `/conception`, session principale) : audite
  le code, challenge, remonte les arbitrages, fige le sprint en
  kickoffs autosuffisants (`docs/sprintN/00_etat.md` + `0N_*.md`).
  Ne touche pas au code de prod.
- **Implémentation** (skill `/sprint-auto`) : un sous-agent frais
  par tronçon, l'orchestrateur vérifie (pytest) et commite en local.
  Pas d'accès à Telegram ni à `journalctl` : tout run live passe par Nico.

## Workflow par sprint
`/conception <sujet>` → arbitrages avec Nico → OK → kickoffs commités →
`/clear` → `/sprint-auto sprint N` → run live par Nico → clôture
(merge, tag, push sur OK explicite). Un tronçon = un objectif atomique,
pas de fusion de tronçons, pas de travail hors-kickoff.

## Audit avant fix
Sujet non-trivial : premier tour = audit documenté, pas fix ; fix dans
tour séparé. Sur audit, complétude prime sur concision (code intégral,
callers, chemins). Le diagnostic posé noir sur blanc fait partie du
livrable. Protocole DeepSeek suspendu.

## Calibrage du niveau d'exigence
ARIA = outil perso mono-utilisateur. Niveau d'exigence par défaut faible.

- Fix qui marche + 1 test de non-régression sur le cas nominal.
- Pas de `try/except` défensifs « au cas où ».
- Pas de fixtures exhaustives ni d'assertions de cohérence « tant qu'on y est ».
- Pas de mesure empirique sur dettes adjacentes pendant un sprint.

Entre deux niveaux de soin, prends le moins exigeant. Exception : sprint
touchant le palace prod (Nico le signale explicitement).

## Surgical changes
- Toucher uniquement ce qui sert le brief, ne pas refactorer ce qui marche.
- Conserver le style existant.
- Dead code hors-sujet : mentionner en fin de livrable, ne pas supprimer.

## Résiste au scope creep
Bugs adjacents = « dettes à arbitrer » en fin de livrable. Rester sur
le brief en cours.

## Garde-fous comportementaux
Lus à la lumière du calibrage ci-dessus (qui prime en conflit).

- **Think before coding** : expliciter assumptions, demander si ambigu,
  pas de choix silencieux entre interprétations.
- **Simplicity first** : minimum de code, pas d'abstraction spéculative,
  pas de configurabilité non demandée.
- **Goal-driven** : critères de succès vérifiables énoncés avant code.

## Livrables synthétiques par défaut
- Diffs restreints aux fichiers touchés.
- Extraits `grep` avec ~3 lignes de contexte.
- Tableaux before/after quand pertinent.
- Pas de full dump.

Exception : tours d'audit pré-fix.

## Tests verts ≠ objectif atteint
Tests = balise nécessaire, pas suffisante. Validation finale d'un fix
de fond = run live (Telegram + `journalctl`) via Nico. Livrables :
distinguer vérifié-VM (tests, scripts, sandbox) vs à-valider-live (Nico).
Ne jamais déclarer un fix « validé » sur tests seuls si le sujet touche
le runtime.

## Pas de push sans validation
Aucun `git push origin` sans validation explicite de Nico. Commits locaux
par défaut. Push = clôture d'item ou de sprint, jamais en cours de tour.
Si tu hésites, tu ne pushes pas.

## Règles d'architecture INVIOLABLES

1. Une opération = un handler = un seul point d'écriture mémoire.
   Toute écriture passe par memory/writer.py (write_interaction,
   write_image_artifact, write_semantic_fact, write_classifier_cache,
   write_chess_game).
   Wing/room/type sont structurels, posés APRÈS le spread de `extra`,
   jamais surchargeables via metadata. C'est l'anti-régression du
   bug W4 (sprint 3.1 / dette #11).
2. Toute lecture mémoire passe par memory/mempalace_bridge.py (un seul
   point d'accès en lecture). Aucun fichier prod n'importe
   mempalace_store directement.
3. Les agents reçoivent un AgentContext pré-assemblé — ils ne font
   AUCUNE requête mémoire eux-mêmes. Le kernel assemble tout.
4. Les routers retournent {"text": str}, {"path": str, "caption": str} ou
   {"text": str, "images": [{"path": str, "caption": str}, …]} — jamais
   {"status": ...} (c'est le rôle du dispatcher).
5. Le kernel ne décide rien, n'exécute rien, ne stocke rien.
   Il séquence : classify → dispatch → normalize.
6. CognitiveEngine peut tenir des dépendances injectées (llm_router,
   bridge) mais ne fait pas elle-même de retrieval ni de stockage.
   Elle transmet ses dépendances aux composants stateless qui en
   ont besoin (classify_operation, etc.).

## Couches mémoire

État post-sprint-4 (détail, compteurs et dettes :
voir `docs/architecture/memory_layers.md`) :

- `aria_episodic` : interactions, images et fiches de parties d'échecs
  (`type=chess_game`, une room `chess_<ouverture>` par ouverture). Actif.
- `aria_semantic` : faits stables utilisateur. Callers prod : consignes `/consigne` (room `consignes`, sprint 56) et faits « retiens X » (room `faits`, sprint 77, `/faits`, `/oublie N`), injectés en tête de contexte.
- `aria_classifier` : cache classifier d'opérations. Actif (réparé sprint 5).
- `aria_conversation` : historique user/assistant par `chat_id`. Actif (sprint 17).
- `aria_feedback` : un message envoyé par ARIA par fiche, réaction 👍 / 👎 et commentaire (sprint 67).
  Lu par `scripts/feedback_report.py` (lecture seule depuis Claude Code).
- `aria_documents` : texte intégral des documents lus, lu par source (relecture). Actif (sprint 43) ;
  la fiche du document est dans `aria_episodic`, room `documents`.
- `aria_intentual` : intents sérialisés. Pas implémenté.
- `aria` (legacy) : `mempalace_drawers` vide, 32 entrées résiduelles en `mempalace_closets`.

Layout filesystem, backend chromadb-rust, quarantine
(`.drift-*` / `.corrupt-*`) : voir `docs/architecture/chromadb_palace.md`.

## Statistiques d'échecs (sprint 74)
Calcul à la lecture depuis les fiches `chess_game` (`chess_coach/player_stats.py`, aucun
stockage) ; pairs = adversaires de Nico dans les mêmes parties. Rejeu des parties : plusieurs
secondes, les handlers passent par `asyncio.to_thread`.
- `/precision [ouverture|phase|structure|tactique|finale|centipions] [nom d'ouverture] [blancs|noirs]
  [jour|semaine|mois|année|tout] [rapide|blitz|longue]` : vous / adv. / écart / note par ligne,
  lignes de moins de 5 (parties ou coups) masquées et comptées. Axe `centipions` (alias `cp`, sprint 78) :
  Nico seul, une ligne par (ouverture, couleur), pions moyens par phase reconstitués depuis le % (sortie
  d'ouverture, plus gros swing du milieu, finale) précédés de l'éval de fin de partie, signe échiquéen
  (+ blancs, − noirs), affichés `+3.41` ; tri décroissant sur l'avantage de Nico (fin, puis ouverture, milieu, finale),
  `/precision cp milieu|ouverture|finale|fin` met la valeur choisie en premier.
- `/ouvertures` : sous chaque bilan, ligne 🎯 (précision, écart à la moyenne de Nico, adv., phases,
  erreurs et coups de théorie par partie, note).
- `/issue <adversaire> longue|rapide|blitz` : corrige la cadence de la dernière fiche (champ
  `cadence`, prioritaire sur `time_control`).
- Mot `temps` (n'importe où, sprint 79) : `/parties temps [période] [cadence]` liste les parties perdues au
  temps (période « tout » par défaut), bloc ⏱️ des coups de Nico ≥ 20 s (écart au 2e coup : un seul coup ≥ 15,
  très bon coup 5-15, plusieurs < 5), bilan gagnantes / équilibrées / perdantes et ouvertures les plus touchées.
- Mot `pire` (n'importe où) : `/ouvertures pire` (3 blocs de 5, ≥ 5 parties), `/precision pire`
  (10 pires écarts vs adv. tous axes ; avec axe, tri par écart), `/parties pire [ouverture]`
  (10 parties les moins précises, période « tout » par défaut) ; le pire toujours en bas.

## Style de code
- Commentaires en français, professionnels et pédagogiques, code en anglais
- Logging via `from logger import get_logger; log = get_logger(__name__)`
- Jamais `print()` en prod — toujours `log.info/warning/error`
- Tests : `pytest tests/ -q` doit toujours passer

## Commandes utiles
- Service : `sudo systemctl restart aria.service`
- Logs : `sudo journalctl -u aria -f -o cat`
- Tests : `cd ~/Nextcloud/projects/aria && pytest tests/ -q`
- Sandbox : `python test/kernel_sandbox.py`

## Convention de tagging git

Un tag `sprint-N` est posé sur le commit de clôture documentaire du
sprint (mise à jour CLAUDE.md + création context_sprint_N+1_kickoff.md),
PAS sur le dernier commit technique. Cela garantit que le tag pointe
sur un état de repo cohérent entre code et documentation. Les commits
techniques se lisent via `git log <tag>~..<tag>` ou `git log
<tag_précédent>..<tag>`.

## Backlog en cours
Sprints 76-77 clos le 2026-12-09 (tags `sprint-76`, `sprint-77`) : précision de partie = moyenne arithmétique,
c = 0,20 ; « retiens X » → fait retenu (`aria_semantic`, room `faits`), échanges sans intent écrits en épisodique
(room `sans_intent`). Runs live incomplets : dettes 76-5 et 77-3.
Sprint 78 clos le 2026-12-10 (tag `sprint-78`) : ligne 🏁 d'issue, `/issue` multi-mots, gain et cadence sur
l'échiquier, pions par phase (ligne 📊 du bilan, `/precision cp`). Dettes 78-1, 78-2.
Sprint 63 : live `docs/sprint63/02_run_live.txt` à jouer. Sprint 60 suspendu : `docs/sprint60/00_etat.md`.
Sprint 79 clos le 2026-12-10 (tag `sprint-79`) : 🏁 « Défaite au temps », `/parties temps` (liste, coups lents ⏱️,
bilan), partie sans aucun coup ni analysée ni enregistrée. Dettes 79-1, 79-2.
Sprint 80 clos le 2026-12-10 (tag `sprint-80`) : ligne ⏱️ des coups lents (≥ 20 s, temps avant le coup) dans la
légende, repère ⏱️ cliquable sur l'échiquier (clic → position avant le coup). Aucune dette nouvelle.
Prochain : **sprint 81**, sujet à choisir, dettes dans `docs/sprint81/00_etat.md`.
État vivant du sprint : `docs/sprintN/00_etat.md` (dès qu'il existe),
sinon le dernier kickoff. Tableau des dettes : dernier kickoff en date.

## Ne JAMAIS faire
- Modifier `soul.md` sans demander explicitement à Nico
- Bypasser le kernel pour appeler un router directement
- Faire écrire la mémoire par un agent ou un client LLM
- Utiliser `print()` à la place du logger
- Lancer `git push origin` sans validation explicite de Nico
- Modifier le prompt AnalystAgent sans faire passer le test garde-fou
  tests/agents/test_analyst_prompt_guard.py
- Refactorer du code adjacent au brief « tant qu'on y est »
- Traiter une dette hors-scope au prétexte qu'elle bloque ton chemin
  (la documenter et passer)
- Déclarer un fix de fond « validé » sur la seule base des tests
  unitaires (le run live passe par Nico)
- Créer une nouvelle branche sans demande explicite

## Protocole de délégation DeepSeek

Trois outils dans `/home/nico/.local/bin/` :

- `write-deepseek` : génère du boilerplate (tests pytest, docstrings, scaffolding).
- `ask-deepseek` : lit et analyse plusieurs fichiers, retourne une synthèse.
- `extract-chat` : extrait un transcript `.jsonl` en texte lisible.

Spec complète, déclencheurs automatiques, syntaxe, exemples,
répartition des responsabilités et interdictions :
voir `docs/agent/deepseek_protocol.md`. À lire AVANT tout tour
impliquant ≥ 3 fichiers, du boilerplate, ou une mise à jour de doc.

Suspendu sur les tours d'audit pré-fix : Claude Code lit lui-même.
